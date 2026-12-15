# Chất lượng dữ liệu: tính hợp lệ, đầy đủ, nhất quán và trùng lặp

Một hệ thống bán hàng báo doanh thu tháng là 12 tỷ đồng. Báo cáo vận hành lại cho kết quả 11,6 tỷ. Khi kiểm tra, nhóm phát hiện một số đơn hàng có mã trạng thái không hợp lệ, một số đơn thiếu mã khách hàng, địa chỉ khách hàng khác nhau giữa các bảng và nhiều hồ sơ trùng do cùng một người đăng ký bằng hai email.

Các lỗi này không giống nhau. Giá trị trạng thái không thuộc tập cho phép là vấn đề **tính hợp lệ**. Thiếu mã khách hàng là vấn đề **tính đầy đủ**. Một đơn hàng tham chiếu khách hàng không tồn tại hoặc tổng tiền khác giữa hai hệ thống là vấn đề **tính nhất quán**. Nhiều hồ sơ cùng mô tả một người là vấn đề **trùng lặp**.

Nếu chỉ kiểm tra câu SQL chạy thành công, hệ thống vẫn có thể lưu và báo cáo dữ liệu sai. Chất lượng dữ liệu cần được xác định bằng các quy tắc có thể đo, theo dõi và xử lý xuyên suốt vòng đời dữ liệu.

Bài học thuộc chương **Vòng đời dữ liệu** của module DATABASE_FUNDAMENTALS. Nội dung tập trung vào bốn chiều chất lượng chính: hợp lệ, đầy đủ, nhất quán và không trùng lặp; cách thiết kế quy tắc trong schema, constraint và pipeline; cách profiling bằng SQL; cùng quy trình phát hiện, sửa, ngăn lỗi tái diễn và giám sát chất lượng theo thời gian.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích chất lượng dữ liệu và phân biệt bốn chiều hợp lệ, đầy đủ, nhất quán và trùng lặp.
- Phân biệt dữ liệu hợp lệ về định dạng với dữ liệu chính xác về thực tế.
- Xác định quy tắc chất lượng theo trường, bản ghi, quan hệ và tập dữ liệu.
- Dùng kiểu dữ liệu, NOT NULL, CHECK, UNIQUE, PRIMARY KEY và FOREIGN KEY để ngăn một số lỗi ngay tại database.
- Hiểu giới hạn của constraint, đặc biệt với dữ liệu liên hệ nhiều bảng hoặc nhiều hệ thống.
- Dùng SQL để profiling NULL, miền giá trị, khoảng giá trị, khóa tham chiếu, bản ghi trùng và sai lệch tổng hợp.
- Phân biệt duplicate chính xác với duplicate gần đúng và hiểu rủi ro khi tự động gộp hồ sơ.
- Thiết kế kiểm tra chất lượng ở các bước ingest, transform, load và phục vụ báo cáo.
- Xây dựng chỉ số, ngưỡng cảnh báo, quy trình sửa lỗi và trách nhiệm sở hữu dữ liệu.
- Kiểm thử chất lượng để bảo đảm thay đổi schema, ứng dụng hoặc pipeline không làm lỗi quay lại.

## 2. Chất lượng dữ liệu là gì?

**Chất lượng dữ liệu (data quality)** là mức độ dữ liệu phù hợp với mục đích sử dụng đã xác định. Một tập dữ liệu có chất lượng tốt phải đáp ứng các quy tắc nghiệp vụ, kỹ thuật và ngữ cảnh mà người dùng cần.

Chất lượng không phải một thuộc tính tuyệt đối. Một trường địa chỉ có thể không cần thiết cho báo cáo tổng doanh thu, nhưng lại rất quan trọng cho giao hàng. Mã bưu chính có thể không bắt buộc ở một thị trường nhưng bắt buộc ở thị trường khác. Quy tắc phải gắn với mục đích, không nên áp dụng máy móc cho mọi cột.

### 2.1. Bốn chiều trọng tâm

| Chiều chất lượng | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| **Validity – Tính hợp lệ** | Giá trị có tuân theo kiểu, miền, định dạng và quy tắc đã định không? | Trạng thái PAID bị ghi thành PAYED; ngày sinh là chuỗi không thể chuyển thành ngày. |
| **Completeness – Tính đầy đủ** | Các trường/bản ghi cần thiết có hiện diện không? | Đơn hàng thiếu customer_id; hồ sơ bắt buộc có email nhưng để NULL. |
| **Consistency – Tính nhất quán** | Các giá trị và quan hệ có thống nhất trong cùng tập dữ liệu và giữa các hệ thống không? | Tổng tiền đơn hàng khác tổng chi tiết; khóa ngoại trỏ tới khách hàng không tồn tại. |
| **Uniqueness – Tính không trùng lặp** | Một thực thể có bị biểu diễn nhiều lần ngoài ý muốn không? | Một khách hàng có ba hồ sơ do khác cách viết tên/email. |

Bốn chiều có liên quan nhưng không thay thế nhau. Một giá trị có thể hợp lệ về định dạng nhưng không đầy đủ, hoặc đầy đủ nhưng không chính xác.

### 2.2. Một số chiều bổ sung

Trong thực tế, chương trình data quality còn theo dõi:

- **Accuracy – Tính chính xác:** giá trị phản ánh đúng thực tế hoặc nguồn có thẩm quyền hay không.
- **Timeliness – Tính kịp thời:** dữ liệu được cập nhật đủ nhanh cho mục đích sử dụng không.
- **Freshness – Độ mới:** dữ liệu có được làm mới trong khoảng thời gian mong muốn không.
- **Integrity – Tính toàn vẹn:** quan hệ, khóa và các quy tắc cấu trúc được bảo vệ không.
- **Validity of relationships – Tính hợp lệ của quan hệ:** liên kết giữa các thực thể có đúng không.
- **Traceability – Khả năng truy vết:** biết dữ liệu đến từ đâu, đã biến đổi thế nào và ai chịu trách nhiệm không.

Bài này tập trung vào bốn chiều trong đề mục; các chiều bổ sung giúp giải thích vì sao một giá trị hợp lệ vẫn có thể không dùng được.

## 3. Phân biệt hợp lệ, chính xác và đầy đủ

### 3.1. Hợp lệ không đồng nghĩa chính xác

Giả sử trường birth_date nhận giá trị 1990-05-12. Giá trị này có định dạng ngày hợp lệ và có thể nằm trong khoảng ngày cho phép. Nhưng nếu ngày sinh thực tế là 1991-05-12, dữ liệu vẫn sai.

Tương tự, số điện thoại có đủ chữ số và đúng định dạng quốc gia chưa chắc là số đang hoạt động hoặc thuộc đúng người.

- **Validity** kiểm tra giá trị có tuân thủ quy tắc đã định.
- **Accuracy** kiểm tra giá trị có phản ánh đúng thực tế hoặc nguồn đáng tin cậy.
- **Completeness** kiểm tra thông tin cần thiết có bị thiếu không.

DBMS có thể kiểm tra nhiều quy tắc validity và integrity. Accuracy thường cần đối chiếu với nguồn có thẩm quyền, xác nhận người dùng, quy trình nghiệp vụ hoặc dữ liệu tham chiếu.

### 3.2. Đầy đủ phụ thuộc ngữ cảnh

Không phải mọi NULL đều là lỗi. Một khách hàng chưa cung cấp tên công ty có thể hợp lệ nếu họ là cá nhân. Một trường delivered_at có thể NULL khi đơn chưa giao. Ngược lại, customer_id của đơn hàng có thể bắt buộc.

Cần phân biệt:

- Trường bắt buộc tại thời điểm tạo.
- Trường chỉ bắt buộc khi trạng thái đạt một giai đoạn nhất định.
- Trường tùy chọn.
- Trường chưa biết.
- Trường không áp dụng.
- Trường đã bị xóa hoặc được ẩn danh theo chính sách.

Không biến mọi NULL thành chuỗi rỗng, số 0 hoặc một ngày giả chỉ để báo cáo “đầy đủ”. Làm vậy có thể che mất ý nghĩa thực của dữ liệu.

### 3.3. Một bảng ví dụ

| Bản ghi | Hợp lệ? | Đầy đủ? | Nhất quán? | Ghi chú |
|---|---|---|---|---|
| Đơn có status PAID, customer_id tồn tại, tổng tiền đúng | Có | Có | Có | Bản ghi phù hợp quy tắc mẫu. |
| Đơn có status PAYED không nằm trong miền cho phép | Không | Có | Có thể | Lỗi validity. |
| Đơn thiếu customer_id dù trường bắt buộc | Không theo quy tắc | Không | Có thể | Lỗi completeness và integrity. |
| Đơn có customer_id không tồn tại | Có thể hợp lệ về kiểu | Có thể | Không | Lỗi quan hệ/FK. |
| Hai hồ sơ cùng một khách hàng | Từng hàng có thể hợp lệ | Có | Không theo quy tắc uniqueness | Duplicate thực thể. |
| Đơn có tổng tiền hợp lệ nhưng khác tổng chi tiết | Có về kiểu/miền | Có | Không | Lỗi consistency hoặc nghiệp vụ. |

Một hàng có thể đồng thời vi phạm nhiều chiều. Khi đo chất lượng, không nên ép mỗi bản ghi chỉ có một nhãn lỗi.

## 4. Xác định quy tắc chất lượng trước khi viết SQL

### 4.1. Mỗi quy tắc cần có định nghĩa rõ

Một quy tắc chất lượng nên ghi:

1. Tên và mã quy tắc.
2. Chiều chất lượng liên quan.
3. Bảng/cột hoặc tập dữ liệu áp dụng.
4. Mục đích nghiệp vụ.
5. Điều kiện được xem là đạt.
6. Ngoại lệ hợp lệ.
7. Mức nghiêm trọng.
8. Chủ sở hữu dữ liệu.
9. Tần suất kiểm tra.
10. Hành động khi vi phạm.

Ví dụ:

| Rule ID | Đối tượng | Quy tắc | Chiều | Mức xử lý |
|---|---|---|---|---|
| ORD-001 | orders.status | Chỉ nhận trạng thái trong danh mục được duyệt | Validity | Chặn ghi |
| ORD-002 | orders.customer_id | Đơn đã xác nhận phải có khách hàng hợp lệ | Completeness/Integrity | Chặn chuyển trạng thái |
| ORD-003 | orders.total_amount | Tổng tiền bằng tổng dòng hàng, thuế và phí theo quy tắc làm tròn | Consistency | Cảnh báo/đối soát |
| CUS-001 | customers.email | Email chuẩn hóa không trùng trong nhóm tài khoản hoạt động | Uniqueness | Chặn hoặc xử lý conflict |
| INV-001 | inventory.available | Tồn kho không âm | Validity/Consistency | Chặn ghi |

### 4.2. Quy tắc phải có phạm vi và ngoại lệ

Ví dụ, delivered_at bắt buộc khi status = DELIVERED, nhưng được phép NULL ở trạng thái PENDING. Quy tắc đúng là có điều kiện, không phải NOT NULL cho mọi hàng.

Một quy tắc quá chặt có thể từ chối dữ liệu hợp lệ. Một quy tắc quá lỏng có thể cho dữ liệu lỗi đi qua. Cần có chủ sở hữu nghiệp vụ xác nhận điều kiện và ngoại lệ.

### 4.3. Phân biệt rule ở database, ứng dụng và pipeline

- Database constraint bảo vệ dữ liệu tại điểm ghi và trước concurrency.
- Application validation giúp phản hồi sớm, diễn giải theo nghiệp vụ.
- Pipeline checks phát hiện lỗi do nguồn, mapping, biến đổi hoặc tải dữ liệu.
- Reconciliation checks so sánh kết quả giữa các bảng/hệ thống.
- Monitoring theo dõi xu hướng và cảnh báo khi chất lượng suy giảm.

Không một lớp nào thay thế hoàn toàn các lớp khác.

## 5. Tính hợp lệ: kiểu dữ liệu, miền giá trị và định dạng

### 5.1. Dùng kiểu dữ liệu đúng

Kiểu dữ liệu là hàng rào đầu tiên:

- Ngày dùng kiểu ngày/giờ thay vì chuỗi tự do nếu cần tính toán ngày.
- Số lượng và giá tiền dùng kiểu số phù hợp, tránh lưu tiền bằng floating point khi cần độ chính xác thập phân.
- Mã định danh có định dạng và độ dài phù hợp.
- Trạng thái có thể dùng enum/domain/check hoặc bảng danh mục.
- Boolean dùng kiểu boolean thay vì nhiều chuỗi như yes, Y, 1, true.

Kiểu dữ liệu có thể từ chối một số giá trị không hợp lệ, nhưng không thể xác nhận ý nghĩa nghiệp vụ của mọi giá trị.

### 5.2. CHECK constraint

Ví dụ:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

CHECK giúp ngăn giá âm hoặc tồn kho âm. Nếu cột được phép NULL, cần nhớ rằng logic SQL có ba giá trị TRUE/FALSE/UNKNOWN; biểu thức CHECK thường không thay thế NOT NULL. Khi muốn bắt buộc có giá trị, khai báo NOT NULL riêng.

### 5.3. Miền giá trị và danh mục tham chiếu

Nếu trạng thái đơn chỉ nhận PENDING, PAID, SHIPPED, CANCELLED, có thể dùng CHECK:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
        ))
);
```

Nếu danh mục thay đổi thường xuyên hoặc có metadata, bảng tham chiếu thường phù hợp hơn:

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(20) PRIMARY KEY,
    display_name VARCHAR(80) NOT NULL,
    is_terminal BOOLEAN NOT NULL
);
```

Sau đó orders.status có thể tham chiếu order_statuses.status_code bằng foreign key. Danh mục trung tâm giúp nhiều ứng dụng dùng cùng một tập giá trị.

### 5.4. Định dạng không phải lúc nào cũng nên ép trong database

Email, số điện thoại, địa chỉ và mã bưu chính có quy tắc theo quốc gia và thay đổi theo thời gian. Regex quá chặt có thể từ chối giá trị hợp lệ. Nên xác định rõ chuẩn, vùng áp dụng và cách xử lý giá trị chưa xác minh.

Ví dụ, kiểm tra chuỗi có ký tự @ không chứng minh email tồn tại. Định dạng hợp lệ chỉ là bước sơ bộ; xác minh email cần quy trình xác nhận riêng.

### 5.5. Chuẩn hóa giá trị có chủ đích

Các biểu diễn paid, PAID, Paid có thể cùng ý nghĩa nhưng gây khó lọc và đối soát. Có thể chuẩn hóa mã trạng thái về dạng thống nhất ở ranh giới ingest/application, đồng thời lưu giá trị gốc khi cần truy vết.

Không tự động chuẩn hóa những trường mà khác biệt chữ hoa/thường có ý nghĩa, ví dụ mã phân biệt hoa thường hoặc dữ liệu đa ngôn ngữ. Cần xác định collation và quy tắc so sánh.

## 6. Tính đầy đủ: trường bắt buộc, NULL và điều kiện nghiệp vụ

### 6.1. NOT NULL

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

NOT NULL phù hợp với trường luôn phải có. Nó bảo vệ mọi đường ghi vào database, kể cả script hoặc ứng dụng khác.

### 6.2. NULL khác chuỗi rỗng và giá trị mặc định

Các giá trị sau không giống nhau:

- NULL: chưa biết, không có hoặc không áp dụng tùy ngữ cảnh.
- Chuỗi rỗng: chuỗi có độ dài bằng 0.
- Số 0: giá trị số 0.
- UNKNOWN: một mã/chuỗi do ứng dụng quy ước.

Không dùng chúng thay thế nhau nếu không có định nghĩa rõ. Ví dụ số điện thoại NULL có thể nghĩa là chưa cung cấp; chuỗi rỗng có thể chỉ là dữ liệu nhập sai; số 0 không phải số điện thoại hợp lệ.

### 6.3. Trường bắt buộc theo trạng thái

Có thể dùng CHECK có điều kiện:

```sql
CREATE TABLE shipments (
    shipment_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    delivered_at TIMESTAMP,
    CHECK (
        status <> 'DELIVERED'
        OR delivered_at IS NOT NULL
    )
);
```

Quy tắc này bảo đảm đơn giao thành công phải có thời điểm giao. Nếu cần kiểm tra nhiều điều kiện theo workflow phức tạp, có thể cần logic ứng dụng hoặc trigger có kiểm soát.

### 6.4. Đo tỷ lệ đầy đủ

Một phép đo cơ bản:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(email) AS rows_with_email,
    COUNT(*) - COUNT(email) AS rows_without_email,
    100.0 * COUNT(email) / NULLIF(COUNT(*), 0)
        AS email_completeness_pct
FROM customers;
```

COUNT(column) bỏ qua NULL, còn COUNT(*) đếm mọi hàng. Nếu chuỗi rỗng cũng được coi là thiếu, cần tính thêm:

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(
        CASE
            WHEN email IS NULL OR TRIM(email) = '' THEN 1
            ELSE 0
        END
    ) AS missing_email_rows
FROM customers;
```

Cú pháp hàm chuỗi và ép kiểu có thể khác theo DBMS; ví dụ dùng SQL phổ biến.

### 6.5. Đầy đủ phải đo theo nhóm

Tỷ lệ email đầy đủ toàn bảng có thể là 98%, nhưng nhóm khách hàng doanh nghiệp bắt buộc có email liên hệ lại chỉ đạt 60%. Hãy phân đoạn theo loại khách hàng, trạng thái hồ sơ, quốc gia/khu vực, kênh thu thập, nguồn hệ thống và thời điểm tạo/phiên bản ứng dụng.

Một con số trung bình có thể che khuất một nhóm dữ liệu có vấn đề nghiêm trọng.

## 7. Tính nhất quán: giữa trường, bảng và hệ thống

### 7.1. Nhất quán trong một bản ghi

Ví dụ một đơn hàng có subtotal, tax_amount, shipping_fee, discount_amount và total_amount.

Có thể có quy tắc:

`total_amount = subtotal + tax_amount + shipping_fee - discount_amount`

Nhưng phải định nghĩa rõ làm tròn, tiền tệ, thuế, phí và thời điểm tính. Không nên so sánh số thập phân bằng phép bằng tuyệt đối nếu dữ liệu được tính theo quy tắc làm tròn khác nhau.

### 7.2. Nhất quán giữa các bảng

Foreign key bảo vệ quan hệ tham chiếu:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

FK ngăn một đơn hàng tham chiếu customer_id không tồn tại. Nhưng FK không chứng minh khách hàng là người thực sự đặt đơn, cũng không đảm bảo các thuộc tính khách hàng trong snapshot đơn hàng là mới nhất.

### 7.3. Đối soát tổng hợp

Ví dụ đối chiếu tổng số đơn giữa hệ thống giao dịch và kho báo cáo:

```sql
SELECT
    (SELECT COUNT(*) FROM orders) AS source_order_count,
    (SELECT COUNT(*) FROM warehouse_orders) AS warehouse_order_count;
```

Đếm bằng nhau chưa chứng minh hai tập hàng giống nhau. Cần đối chiếu thêm khóa, khoảng thời gian, trạng thái và tổng tiền:

```sql
SELECT
    order_date,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS amount_sum
FROM orders
GROUP BY order_date, status
ORDER BY order_date, status;
```

Chạy phép tổng hợp tương ứng trên bảng đích rồi so sánh theo cùng timezone, phạm vi và quy tắc lọc.

### 7.4. Nhất quán giữa các hệ thống phân tán

Trong kiến trúc có nhiều service, dữ liệu có thể cập nhật bất đồng bộ. Ví dụ hệ thống đơn hàng đã ghi PAID nhưng warehouse chưa nhận event mới. Chênh lệch tạm thời có thể là độ trễ bình thường, không nhất thiết là lỗi dữ liệu.

Cần định nghĩa:

- Nguồn nào là system of record cho từng thuộc tính.
- Mức trễ đồng bộ chấp nhận được.
- Cách xử lý event đến muộn hoặc sai thứ tự.
- Cách đối soát và phát lại.
- Quy tắc xử lý khi hai nguồn cùng cập nhật.
- Thời điểm dữ liệu được coi là đủ mới cho báo cáo.

Nhất quán cần được đánh giá theo semantics của hệ thống, không yêu cầu mọi bản sao phải giống nhau tức thời nếu kiến trúc được thiết kế bất đồng bộ.

## 8. Tính không trùng lặp: một thực thể có nhiều hồ sơ?

### 8.1. Duplicate chính xác

Duplicate chính xác là các hàng trùng theo một khóa hoặc tổ hợp thuộc tính được định nghĩa.

Ví dụ tìm email trùng sau khi loại khoảng trắng đầu/cuối và chuẩn hóa chữ hoa/thường:

```sql
SELECT
    LOWER(TRIM(email)) AS normalized_email,
    COUNT(*) AS duplicate_count
FROM customers
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
```

Chuẩn hóa ở đây là ví dụ. Cần thống nhất collation, quy tắc Unicode và quy tắc email của nghiệp vụ. Không tự ý loại dấu chấm hoặc phần +tag của email vì cách diễn giải phụ thuộc nhà cung cấp và có thể gộp nhầm hai địa chỉ khác nhau.

### 8.2. Duplicate gần đúng

Hai hồ sơ có thể cùng người dù khác nhau:

- Nguyen Van An và Nguyễn Văn An.
- Số điện thoại có/không có mã quốc gia.
- Địa chỉ viết tắt hoặc khác dấu câu.
- Email cũ và email mới.
- Tên doanh nghiệp có hậu tố pháp lý khác nhau.

Đây là **record linkage/entity resolution**, cần kết hợp nhiều thuộc tính và xác suất khớp. Một cặp có cùng tên không đủ để khẳng định là cùng người.

### 8.3. Các chiến lược phát hiện

- Exact match theo định danh có thẩm quyền.
- Chuẩn hóa chuỗi rồi so sánh.
- Blocking: chia dữ liệu thành nhóm ứng viên để giảm số cặp phải so.
- Fuzzy matching: edit distance, token similarity hoặc phương pháp phù hợp ngôn ngữ.
- Kết hợp nhiều thuộc tính và trọng số.
- Xác nhận thủ công với trường hợp độ tin cậy trung bình hoặc tác động cao.

### 8.4. Không gộp hồ sơ chỉ vì điểm tương đồng cao

Gộp sai có thể khiến dữ liệu hai người bị trộn, làm lộ thông tin hoặc ảnh hưởng thanh toán/hồ sơ pháp lý. Quy trình merge cần tiêu chí và ngưỡng có giải thích, bằng chứng thuộc tính hỗ trợ, người phê duyệt cho trường hợp rủi ro cao, quy tắc chọn giá trị chuẩn (survivorship), lịch sử nguồn và khả năng hoàn tác, cập nhật FK/cache/search/downstream, cùng audit về quyết định gộp.

### 8.5. Unique constraint không giải quyết mọi duplicate

UNIQUE trên email chỉ bảo đảm email duy nhất theo quy tắc so sánh của database. Một người có thể có hai email và vẫn tạo hai hàng. Ngược lại, hai người trong gia đình có thể dùng chung một email liên hệ.

Chọn khóa duy nhất theo định nghĩa thực thể và nghiệp vụ. Nếu email chỉ là thuộc tính liên hệ, không nên mặc định nó luôn là định danh cá nhân hoàn hảo.

## 9. Dùng constraint để bảo vệ chất lượng ở điểm ghi

### 9.1. PRIMARY KEY

Mỗi hàng cần một định danh ổn định. Primary key giúp phân biệt bản ghi và làm điểm tham chiếu cho các bảng liên quan.

Không dùng một thuộc tính dễ thay đổi như tên hoặc địa chỉ làm primary key nếu có mã định danh nội bộ ổn định phù hợp.

### 9.2. UNIQUE

Dùng UNIQUE cho quy tắc không trùng đã xác định. Với nhiều cột, có thể dùng composite unique key:

```sql
CREATE TABLE inventory (
    warehouse_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0),
    PRIMARY KEY (warehouse_id, product_id)
);
```

Khóa ghép bảo đảm mỗi sản phẩm chỉ có một hàng tồn kho trong mỗi kho. Nó không có nghĩa product_id phải duy nhất toàn bảng.

### 9.3. FOREIGN KEY

FK bảo vệ quan hệ cha-con. Chọn hành vi ON DELETE/ON UPDATE theo vòng đời nghiệp vụ; không dùng cascade chỉ để tránh lỗi.

### 9.4. NOT NULL và CHECK

Dùng NOT NULL cho trường bắt buộc ở mọi trạng thái; dùng CHECK cho miền giá trị và quan hệ trong cùng hàng khi DBMS hỗ trợ phù hợp.

### 9.5. Constraint và validation ứng dụng bổ sung nhau

Ứng dụng có thể báo lỗi dễ hiểu trước khi ghi, nhưng hai request đồng thời vẫn có thể cùng vượt qua bước SELECT kiểm tra. Constraint ở DBMS là hàng rào cuối cùng cho uniqueness và referential integrity.

Không vô hiệu hóa constraint trong một pipeline tải dữ liệu nếu chưa có bước kiểm tra lại và xử lý lỗi trước khi dữ liệu được công bố.

## 10. Data profiling: đo chất lượng hiện trạng

**Data profiling** là quá trình khảo sát cấu trúc, phân bố, giá trị và quan hệ của dữ liệu để tìm bất thường.

### 10.1. Profiling cấu trúc

Kiểm tra số hàng và số cột, kiểu dữ liệu thực tế so với schema, tỷ lệ NULL và chuỗi rỗng, số giá trị phân biệt, giá trị nhỏ nhất/lớn nhất, độ dài chuỗi, tần suất mã danh mục, khóa trùng và khóa không có bản ghi cha.

### 10.2. Profiling miền giá trị

```sql
SELECT
    status,
    COUNT(*) AS row_count
FROM orders
GROUP BY status
ORDER BY row_count DESC;
```

Kết quả có thể phát hiện trạng thái bất thường như PAID có dấu cách ở cuối hoặc PAYED sai chính tả.

Đếm giá trị không hợp lệ theo danh mục:

```sql
SELECT COUNT(*) AS invalid_status_rows
FROM orders
WHERE status NOT IN (
    'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
)
   OR status IS NULL;
```

Nếu cột có thể NULL hợp lệ ở một số giai đoạn, hãy viết quy tắc theo trạng thái thay vì đánh dấu mọi NULL là lỗi.

### 10.3. Profiling quan hệ

Tìm đơn hàng mồ côi nếu chưa có FK hoặc dữ liệu được nạp từ nguồn ngoài:

```sql
SELECT o.order_id, o.customer_id
FROM orders o
LEFT JOIN customers c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Kết quả cần được diễn giải theo chính sách. Nếu có bản ghi khách hàng đã được ẩn danh nhưng đơn hàng phải giữ, schema có thể cần một mô hình lưu chứng từ khác thay vì coi tất cả là lỗi.

### 10.4. Profiling trùng lặp

```sql
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM customer_profiles
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Nếu customer_id là primary key thì truy vấn này không thể trả duplicate trong bảng đó; nó hữu ích cho staging hoặc bảng nhập chưa có constraint. Với duplicate thực thể, nhóm theo khóa nghiệp vụ hoặc khóa chuẩn hóa phù hợp.

### 10.5. Profiling theo thời gian

Chất lượng có thể thay đổi sau mỗi lần deploy hoặc nạp dữ liệu. Hãy đo theo ngày/giờ, nguồn, phiên bản pipeline và nhóm dữ liệu để tìm thời điểm bắt đầu lỗi.

Ví dụ, tỷ lệ trạng thái không hợp lệ tăng mạnh ngay sau khi một service triển khai phiên bản mới có thể chỉ ra mapping sai.

## 11. Xây dựng chỉ số chất lượng

### 11.1. Tỷ lệ đạt quy tắc

Một chỉ số phổ biến:

\[
Quality\ Rate = \frac{Số\ bản\ ghi\ đạt\ quy\ tắc}{Tổng\ số\ bản\ ghi\ được\ kiểm\ tra} \times 100\%
\]

Ví dụ có 9.850 trong 10.000 hồ sơ có email đầy đủ và hợp lệ thì tỷ lệ đạt là 98,5%.

Phải định nghĩa mẫu số: loại trừ bản ghi không thuộc phạm vi, trạng thái nào, khoảng thời gian nào và ngoại lệ nào.

### 11.2. Các chỉ số nên theo dõi

| Chiều | Metric | Ví dụ cách đo |
|---|---|---|
| Validity | Invalid value rate | Số hàng có status ngoài danh mục / tổng hàng thuộc phạm vi. |
| Completeness | Required field completeness | Số hàng có trường bắt buộc / tổng hàng cần trường đó. |
| Consistency | Reconciliation mismatch rate | Số khóa/nhóm có chênh lệch / tổng nhóm đối soát. |
| Uniqueness | Duplicate entity rate | Số thực thể nghi trùng / tổng thực thể được đánh giá. |
| Timeliness | Freshness lag | Thời gian từ cập nhật nguồn đến khi có ở đích. |
| Accuracy | Verified mismatch rate | Số giá trị sai khi đối chiếu nguồn có thẩm quyền / số giá trị đã xác minh. |

### 11.3. Không gộp tất cả thành một điểm số mà mất ý nghĩa

Một dataset có validity 99,9% nhưng duplicate rate 15% có thể vẫn không dùng được cho thanh toán. Điểm trung bình 95% có thể che một quy tắc quan trọng chỉ đạt 60%.

Hãy báo cáo từng chiều và từng rule trọng yếu. Nếu có điểm tổng hợp, cần công bố trọng số, phạm vi và ngưỡng để người dùng hiểu.

### 11.4. Severity và ngưỡng

Không phải mọi vi phạm có cùng tác động:

- **Critical:** có thể gây thanh toán sai, vi phạm pháp lý hoặc hỏng quan hệ dữ liệu.
- **High:** ảnh hưởng quy trình chính hoặc báo cáo quan trọng.
- **Medium:** gây bất tiện hoặc cần xử lý thủ công.
- **Low:** vấn đề trình bày hoặc trường tùy chọn.

Ngưỡng cảnh báo cần dựa trên rủi ro và baseline. Ví dụ, bất kỳ đơn hàng nào tham chiếu khách hàng không tồn tại có thể là critical, trong khi tỷ lệ thiếu ảnh sản phẩm 2% có thể chỉ là medium.

## 12. Chất lượng dữ liệu trong ETL/ELT và vòng đời

### 12.1. Kiểm tra ở nhiều điểm

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Ingest / raw"]
    B --> C["Schema và format checks"]
    C --> D["Standardize / transform"]
    D --> E["Business rule checks"]
    E --> F["Deduplicate / reconcile"]
    F --> G["Curated tables"]
    G --> H["Reports / applications"]
    C -.-> X["Quarantine lỗi"]
    E -.-> X
    F -.-> X
    X --> Y["Review / correction / replay"]
```

Không nên chỉ kiểm tra sau khi đã nạp vào bảng phục vụ báo cáo. Lưu raw data có kiểm soát giúp truy vết và chạy lại khi mapping được sửa, nhưng raw zone cũng cần retention, phân quyền và bảo vệ dữ liệu nhạy cảm.

### 12.2. Raw, staging và curated

- **Raw:** lưu dữ liệu gần nguồn nhất, giữ provenance và thông tin nhận dạng lô nạp.
- **Staging:** kiểm tra schema, parse, chuẩn hóa và gắn cờ lỗi.
- **Curated:** chỉ công bố dữ liệu đã đạt quy tắc cần thiết hoặc đã có trạng thái chất lượng minh bạch.
- **Serving:** mô hình phù hợp cho ứng dụng/báo cáo, có thể được tổng hợp hoặc biến đổi thêm.

Không xóa dấu vết nguồn khi biến đổi nếu cần truy vết. Ghi source system, source key, ingestion time, batch ID và transform version ở mức phù hợp.

### 12.3. Reject, quarantine hay accept with warning?

| Kết quả kiểm tra | Hành động thường phù hợp |
|---|---|
| Vi phạm khóa chính hoặc cấu trúc không thể xử lý | Reject bản ghi/lô theo chính sách. |
| Thiếu trường bắt buộc cho nghiệp vụ cốt lõi | Quarantine hoặc chặn công bố. |
| Giá trị tùy chọn sai định dạng | Có thể accept with warning nếu không ảnh hưởng mục đích. |
| Dữ liệu đến muộn nhưng hợp lệ | Accept và đánh dấu late arrival. |
| Duplicate có khóa idempotency giống hệt | Bỏ qua lần phát lại hoặc ghi nhận duplicate event. |
| Duplicate thực thể chưa chắc chắn | Đưa vào hàng chờ review, không tự merge. |

Quyết định phụ thuộc tác động nghiệp vụ. Đừng bỏ toàn bộ lô dữ liệu vì một trường tùy chọn, cũng đừng công bố dữ liệu sai chỉ để đạt đủ số lượng hàng.

### 12.4. Idempotency và dữ liệu trùng do nạp lại

Pipeline có thể chạy lại sau lỗi. Nếu không có khóa sự kiện hoặc batch ID, cùng một bản ghi có thể được nạp hai lần. Hãy dùng source key, event ID hoặc idempotency key phù hợp, và thiết kế upsert theo hợp đồng dữ liệu.

Không dùng thời gian ingest làm định danh duy nhất nếu cùng một sự kiện có thể được gửi lại ở thời điểm khác.

## 13. Nhất quán và thứ tự cập nhật trong hệ thống phân tán

### 13.1. Event đến muộn hoặc sai thứ tự

Giả sử trạng thái đơn hàng đi qua PENDING, PAID, SHIPPED. Một event cũ PENDING đến sau event SHIPPED có thể làm trạng thái bị lùi nếu consumer chỉ ghi đè giá trị mới nhất nhận được.

Cần có version, sequence number, event time hoặc quy tắc chuyển trạng thái. Thời gian máy phát event có thể lệch; dùng thứ tự đáng tin cậy theo hệ thống phát hoặc version nghiệp vụ khi có thể.

### 13.2. Source of truth

Với mỗi thuộc tính, xác định hệ thống nào là nguồn có thẩm quyền. Ví dụ:

- Inventory service sở hữu số lượng tồn.
- Order service sở hữu trạng thái đơn.
- Customer service sở hữu hồ sơ khách hàng.
- Payment provider hoặc payment service sở hữu trạng thái xác nhận thanh toán theo hợp đồng.

Nếu hai nguồn đều có quyền ghi cùng một thuộc tính mà không có quy tắc phân xử, dữ liệu dễ lệch.

### 13.3. Reconciliation

Đối soát định kỳ có thể:

1. Chọn cùng một khoảng thời gian và phạm vi.
2. So sánh số lượng theo khóa hoặc nhóm.
3. So sánh tổng tiền/số lượng theo quy tắc thống nhất.
4. Tìm khóa thiếu, khóa dư và giá trị khác nhau.
5. Phân loại chênh lệch do độ trễ, mapping hay mất event.
6. Sửa từ nguồn có thẩm quyền hoặc replay sự kiện.
7. Chạy lại kiểm tra để xác nhận đã khớp.

Không tự động ghi đè nguồn A bằng nguồn B chỉ vì B có timestamp mới hơn; trước tiên phải biết nguồn nào có quyền quyết định.

## 14. Xử lý và sửa dữ liệu lỗi

### 14.1. Sửa tại nguồn khi có thể

Nếu lỗi phát sinh từ biểu mẫu hoặc service ghi dữ liệu, sửa validation/mapping ở nguồn. Nếu chỉ sửa bản sao downstream, lỗi sẽ xuất hiện lại khi nạp batch tiếp theo.

### 14.2. Lưu bản gốc và lịch sử sửa đổi khi cần

Với dữ liệu quan trọng, có thể lưu giá trị trước và sau, lý do sửa, nguồn xác minh, người hoặc service thực hiện, thời gian, rule/policy version và batch hoặc request ID liên quan.

Không cần lưu mọi bản sao dữ liệu cho mọi trường; áp dụng theo mức rủi ro và yêu cầu truy vết.

### 14.3. Tự động sửa hay đưa vào review?

Có thể tự sửa khi phép biến đổi không mơ hồ, được phê duyệt và có thể đảo ngược, ví dụ trim khoảng trắng thừa ở mã trạng thái theo chuẩn đã định.

Nên review khi có nhiều giá trị có thể là đáp án đúng, gộp hồ sơ khách hàng, sửa số tiền/thuế/trạng thái thanh toán, thay đổi thông tin nhận dạng hoặc xóa/bỏ bản ghi có ý nghĩa pháp lý/nghiệp vụ.

Không “làm sạch” bằng cách đoán giá trị. Nếu không biết dữ liệu đúng, đánh dấu chưa xác minh hoặc yêu cầu nguồn có thẩm quyền cung cấp.

### 14.4. Quarantine và data issue queue

Một bản ghi lỗi có thể được chuyển vào vùng cách ly cùng metadata:

- Rule ID vi phạm.
- Source key và batch ID.
- Thời điểm phát hiện.
- Giá trị lỗi đã được bảo vệ.
- Trạng thái xử lý.
- Người phụ trách.
- Kết quả sửa hoặc quyết định loại bỏ.

Quarantine không phải nơi lưu dữ liệu vô thời hạn. Nó cần quyền truy cập, retention và quy trình đóng issue.

## 15. Data contract và trách nhiệm sở hữu

### 15.1. Data contract

Data contract mô tả thỏa thuận giữa producer và consumer:

- Schema, kiểu dữ liệu và nullability.
- Ý nghĩa trường và đơn vị đo.
- Tập giá trị hợp lệ.
- Khóa và tính duy nhất.
- Quy tắc cập nhật và xóa.
- Tần suất, độ trễ và SLA freshness.
- Cách biểu diễn event version.
- Quy trình thay đổi schema và tương thích ngược.
- Quy tắc chất lượng và cách xử lý vi phạm.

Một thay đổi từ amount sang đơn vị cents mà không cập nhật contract có thể làm báo cáo sai dù kiểu dữ liệu vẫn hợp lệ.

### 15.2. Data owner và data steward

- **Data owner:** chịu trách nhiệm quyết định mục đích, ý nghĩa và mức chất lượng cần đạt.
- **Data steward:** duy trì định nghĩa, danh mục, quy tắc và phối hợp xử lý vấn đề.
- **Producer team:** bảo đảm dữ liệu phát ra theo contract.
- **Consumer team:** kiểm tra dữ liệu trước khi sử dụng và báo lỗi theo kênh đã thống nhất.
- **DBA/platform:** bảo vệ constraint, quyền truy cập, backup và khả năng vận hành.
- **Analytics/BI:** xác nhận logic chỉ số, mapping và reconciliation.

Chất lượng dữ liệu không chỉ là việc của DBA. DBMS có thể bảo vệ cấu trúc, nhưng ý nghĩa và độ chính xác nghiệp vụ cần chủ sở hữu dữ liệu xác nhận.

## 16. Kiểm thử chất lượng dữ liệu

### 16.1. Unit test cho quy tắc biến đổi

Kiểm thử hàm chuẩn hóa, mapping mã trạng thái, tính tổng tiền, xử lý timezone và logic dedup với dữ liệu mẫu gồm cả trường hợp đúng/sai/biên.

### 16.2. Schema/contract test

Kiểm tra producer không bỏ trường bắt buộc, đổi kiểu ngoài tương thích hoặc phát giá trị ngoài danh mục. Consumer kiểm tra có thể đọc phiên bản schema được công bố.

### 16.3. Integration test

Nạp dữ liệu qua pipeline thực tế rồi kiểm tra constraint, FK, số hàng, tổng hợp và xử lý lỗi. Bao gồm retry, duplicate event, event đến muộn và batch chạy lại.

### 16.4. Regression test

Sau thay đổi schema, code hoặc mapping, chạy lại các quy tắc chất lượng quan trọng trên fixture hoặc snapshot dữ liệu được phép sử dụng. So sánh số liệu trước/sau để phát hiện thay đổi ngoài dự kiến.

### 16.5. Bộ ca kiểm thử ví dụ

| ID | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Q01 | Status thuộc danh mục | Giá trị ngoài miền bị từ chối hoặc quarantine. |
| Q02 | Trường bắt buộc NULL | Bị chặn ở đúng trạng thái nghiệp vụ. |
| Q03 | Trường tùy chọn NULL | Được chấp nhận nếu chính sách cho phép. |
| Q04 | Giá tiền âm | Bị CHECK hoặc rule nghiệp vụ từ chối. |
| Q05 | FK không tồn tại | Không công bố bản ghi mồ côi. |
| Q06 | Composite key trùng | Không tạo hàng trùng trong cùng phạm vi. |
| Q07 | Duplicate event replay | Không nhân đôi kết quả nghiệp vụ. |
| Q08 | Hồ sơ gần trùng | Đưa vào quy trình matching/review. |
| Q09 | Tổng đơn khác tổng chi tiết | Phát hiện mismatch và giữ dấu vết. |
| Q10 | Event cũ đến sau event mới | Không làm trạng thái lùi trái quy tắc. |
| Q11 | Pipeline chạy lại | Kết quả idempotent, không nạp trùng. |
| Q12 | Dữ liệu thiếu do source outage | Phát hiện completeness/freshness suy giảm. |
| Q13 | Thay đổi timezone | Ngày báo cáo vẫn theo quy tắc nghiệp vụ. |
| Q14 | Schema producer đổi kiểu | Contract test phát hiện trước khi consumer lỗi. |
| Q15 | Sửa bản ghi quarantine | Chạy lại rule và xác nhận issue được đóng đúng. |

## 17. Giám sát chất lượng trong production

### 17.1. Dashboard nên thể hiện điều gì?

- Tỷ lệ đạt theo từng rule và chiều chất lượng.
- Số bản ghi vi phạm theo severity.
- Xu hướng theo ngày/tuần/tháng.
- Phân bố theo source system, tenant, khu vực hoặc phiên bản producer.
- Số issue đang mở, tuổi issue và thời gian xử lý.
- Freshness lag và batch thất bại.
- Số duplicate mới và duplicate đã xác nhận.
- Tỷ lệ dữ liệu quarantine/reject.
- Reconciliation mismatch theo hệ thống.

### 17.2. Cảnh báo theo thay đổi, không chỉ theo ngưỡng tuyệt đối

Nếu bình thường có 0,1% bản ghi thiếu email nhưng đột ngột tăng lên 8%, cần cảnh báo ngay cả khi ngưỡng cứng chưa bị vượt. Có thể kết hợp ngưỡng tối đa, thay đổi so với baseline, tốc độ tăng lỗi, mức nghiêm trọng của rule và ảnh hưởng đến downstream.

### 17.3. Phân biệt lỗi dữ liệu và độ trễ hợp lệ

Warehouse có thể chậm 5 phút so với nguồn. Nếu SLA cho phép 10 phút, đây chưa phải lỗi freshness. Nhưng nếu 30 phút không có batch mới, cần cảnh báo.

Tương tự, event đến muộn có thể được chấp nhận nếu pipeline hỗ trợ late arrival. Phải có watermark, quy tắc cập nhật lại partition và cách đánh dấu dữ liệu chưa hoàn chỉnh.

### 17.4. Không chỉ nhìn tỷ lệ

Một tỷ lệ 99,99% có vẻ cao nhưng nếu 0,01% là giao dịch giá trị lớn hoặc hồ sơ nhạy cảm, vẫn có thể gây tác động đáng kể. Hãy xem số lượng tuyệt đối, severity, phân bố và nghiệp vụ bị ảnh hưởng.

## 18. Ví dụ tổng hợp: kiểm tra chất lượng bảng đơn hàng

Giả sử có bảng:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(14, 2) NOT NULL CHECK (unit_price >= 0),
    total_amount DECIMAL(14, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Các truy vấn profiling:

**Tính hợp lệ của trạng thái**

```sql
SELECT COUNT(*) AS invalid_rows
FROM orders
WHERE status NOT IN (
    'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
);
```

**Tính đầy đủ của tổng tiền**

```sql
SELECT COUNT(*) AS missing_total_rows
FROM orders
WHERE total_amount IS NULL;
```

Trong schema trên, NOT NULL đã chặn NULL; truy vấn này vẫn có ích khi profiling nguồn/staging chưa có constraint.

**Tính nhất quán giữa số lượng, đơn giá và tổng**

```sql
SELECT order_id, quantity, unit_price, total_amount
FROM orders
WHERE total_amount <> quantity * unit_price;
```

Trong hệ thống thật, cần đưa chiết khấu, thuế, phí và quy tắc làm tròn vào công thức. Ví dụ đơn giản chỉ minh họa cách tìm sai lệch.

**Tính hợp lệ của quan hệ khách hàng**

```sql
SELECT o.order_id, o.customer_id
FROM orders o
LEFT JOIN customers c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

**Tính duy nhất của khóa nghiệp vụ ở staging**

```sql
SELECT source_system, source_order_id, COUNT(*) AS copies
FROM staging_orders
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;
```

Các truy vấn này là phép đo phát hiện. Sau khi tìm thấy lỗi, cần xác định nguồn, phân loại, sửa theo quy tắc và chạy lại kiểm tra; không xóa hàng chỉ để làm số liệu đạt 100%.

## 19. Quy trình xử lý một vấn đề chất lượng dữ liệu

1. **Phát hiện:** rule, profiling hoặc người dùng báo vấn đề.
2. **Ghi nhận:** lưu issue ID, rule ID, source, thời điểm và mức độ.
3. **Khoanh vùng:** xác định bảng, cột, partition, batch, tenant và phiên bản producer.
4. **Đánh giá tác động:** báo cáo, giao dịch hoặc người dùng nào bị ảnh hưởng.
5. **Tìm nguyên nhân gốc:** schema, validation, mapping, source, event order, retry hay thao tác thủ công.
6. **Quyết định xử lý:** reject, quarantine, sửa, merge có phê duyệt hoặc chấp nhận ngoại lệ.
7. **Sửa ở nguồn:** ngăn dữ liệu lỗi tiếp tục phát sinh.
8. **Sửa dữ liệu hiện hữu:** dùng script có kiểm soát, audit và khả năng đối soát.
9. **Chạy lại pipeline/rule:** xác nhận kết quả.
10. **Theo dõi tái diễn:** đo metric sau khi triển khai.
11. **Đóng issue:** lưu nguyên nhân, thay đổi và bằng chứng xác nhận.

```mermaid
flowchart TD
    A["Rule / profiling phát hiện lỗi"] --> B["Tạo data quality issue"]
    B --> C["Khoanh vùng và đánh giá tác động"]
    C --> D["Tìm nguyên nhân gốc"]
    D --> E{"Có thể sửa tự động an toàn?"}
    E -->|"Có"| F["Sửa theo rule đã duyệt"]
    E -->|"Không"| G["Quarantine / review owner"]
    G --> H["Quyết định sửa, merge hoặc loại bỏ"]
    H --> F
    F --> I["Chạy lại quality checks"]
    I --> J{"Đạt tiêu chí?"}
    J -->|"Không"| D
    J -->|"Có"| K["Theo dõi và đóng issue"]
```

## 20. Những lỗi thường gặp khi quản lý chất lượng

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “Có kiểu dữ liệu là dữ liệu chính xác.” | Kiểu chỉ kiểm tra biểu diễn, không xác nhận thực tế. | Validity và accuracy là hai chiều khác nhau. |
| “NULL luôn là dữ liệu lỗi.” | NULL có thể biểu thị chưa biết hoặc không áp dụng. | Xác định completeness theo ngữ cảnh và trạng thái. |
| “Không có NULL nghĩa là đầy đủ.” | Có thể dùng chuỗi rỗng, số giả hoặc giá trị placeholder. | Kiểm tra cả giá trị rỗng và placeholder. |
| “UNIQUE email bảo đảm không có khách trùng.” | Một người có thể có nhiều email; nhiều người có thể dùng chung email. | Định nghĩa thực thể và khóa nghiệp vụ phù hợp. |
| “Hai tên giống nhau là cùng người.” | Tên không đủ phân biệt thực thể. | Matching nhiều thuộc tính và review. |
| “FK bảo đảm mọi dữ liệu nghiệp vụ nhất quán.” | FK chỉ bảo vệ quan hệ tham chiếu. | Bổ sung business rules và reconciliation. |
| “Đếm hàng bằng nhau nghĩa hai hệ thống khớp.” | Hai tập có thể chứa các hàng khác nhau nhưng cùng số lượng. | So khóa, giá trị và tổng hợp theo cùng phạm vi. |
| “Sửa dữ liệu ở warehouse là đủ.” | Nguồn vẫn phát lại dữ liệu lỗi. | Sửa nguyên nhân tại producer/source. |
| “Tự động merge mọi duplicate gần đúng.” | False positive có thể trộn hai thực thể khác nhau. | Dùng ngưỡng, bằng chứng và phê duyệt. |
| “Một điểm chất lượng tổng hợp là đủ.” | Điểm trung bình che lỗi nghiêm trọng ở một chiều. | Theo dõi từng rule và severity. |
| “Pipeline chạy thành công nghĩa dữ liệu tốt.” | Job có thể load đủ hàng nhưng sai mapping hoặc sai logic. | Kiểm tra chất lượng sau transform và đối soát. |
| “Constraint có thể tắt để load nhanh rồi quên bật lại.” | Dữ liệu sai có thể đi vào serving layer. | Có quy trình kiểm tra, bật lại và xác minh trước khi công bố. |

## 21. Checklist thiết kế và vận hành

Trước khi đưa một dataset vào sử dụng:

- Đã xác định mục đích và người dùng dữ liệu chưa?
- Có định nghĩa schema, kiểu, đơn vị và timezone không?
- Trường nào bắt buộc, tùy chọn hoặc chỉ bắt buộc theo trạng thái?
- Có miền giá trị và danh mục tham chiếu không?
- Primary key, unique key và foreign key đã đúng với nghiệp vụ chưa?
- Có quy tắc consistency giữa các trường/bảng/hệ thống không?
- Đã xác định duplicate exact và fuzzy chưa?
- Có source of truth cho từng thuộc tính không?
- Có data contract và versioning không?
- Pipeline có raw/staging/quarantine/curated phù hợp không?
- Có metric, baseline, severity và cảnh báo không?
- Có người sở hữu và quy trình xử lý issue không?
- Có kiểm thử retry, replay, late event và schema change không?
- Có lưu lineage, batch ID và transform version để truy vết không?
- Có retention và phân quyền phù hợp cho raw/quarantine data không?

## 22. Bài tập tình huống

**Tình huống 1 — Hợp lệ nhưng không chính xác.** Trường ngày sinh có giá trị 1990-05-12, đúng định dạng và nằm trong khoảng cho phép. Người dùng xác nhận ngày sinh là 1991-05-12. Đây là lỗi chiều nào?

**Gợi ý:** validity đạt nhưng accuracy không đạt. Cần đối chiếu nguồn có thẩm quyền và sửa theo quy trình.

**Tình huống 2 — NULL có hợp lệ không?** delivered_at là NULL với đơn đang ở trạng thái PENDING. Có phải dữ liệu thiếu?

**Gợi ý:** không nhất thiết. Quy tắc đầy đủ phải phụ thuộc trạng thái; trường này chỉ bắt buộc khi đơn đã giao.

**Tình huống 3 — Chuỗi rỗng.** Tỷ lệ COUNT(email) cho thấy 100% hàng có email, nhưng một số hàng chứa chuỗi rỗng. Vì sao metric sai?

**Gợi ý:** COUNT(column) chỉ bỏ qua NULL, không bỏ chuỗi rỗng. Cần đo cả NULL, TRIM(email) = '' và placeholder theo quy tắc.

**Tình huống 4 — Trạng thái sai.** Bảng có status PAYED ngoài danh mục. Nên xử lý thế nào?

**Gợi ý:** xác định giá trị đúng từ nguồn/workflow, sửa mapping tại producer, đưa hàng hiện tại vào quy trình correction và thêm constraint/check.

**Tình huống 5 — FK orphan.** Một đơn hàng có customer_id không tồn tại. Có thể tự xóa đơn không?

**Gợi ý:** không trước khi xác định nguyên nhân và ý nghĩa nghiệp vụ. Có thể khách bị xóa sai, event đến trước parent hoặc nguồn mapping sai. Quarantine/repair theo nguồn có thẩm quyền.

**Tình huống 6 — Tổng tiền lệch.** total_amount khác quantity nhân unit_price. Có thể kết luận hàng sai không?

**Gợi ý:** chưa. Cần tính chiết khấu, thuế, phí, tiền tệ và làm tròn. Viết business rule đầy đủ trước khi đánh dấu.

**Tình huống 7 — Email trùng.** Hai hồ sơ có cùng email nhưng tên khác nhau. Có nên gộp không?

**Gợi ý:** chưa. Có thể dùng email chung; cần thêm thuộc tính xác minh, lịch sử và quy trình review.

**Tình huống 8 — Fuzzy match.** Hai khách có tên gần giống, cùng thành phố nhưng số điện thoại khác nhau. Điểm tương đồng cao có đủ để merge không?

**Gợi ý:** không. Cần đánh giá độ tin cậy, bằng chứng xung đột và tác động; trường hợp không chắc chắn đưa vào review.

**Tình huống 9 — Duplicate event.** Consumer nhận cùng event hai lần sau retry. Bảng đơn hàng có hai bản ghi. Cần sửa ở đâu?

**Gợi ý:** dùng event ID/idempotency key và unique constraint phù hợp; consumer phải xử lý idempotent.

**Tình huống 10 — Warehouse chậm.** Dữ liệu nguồn mới hơn warehouse 3 phút, SLA freshness cho phép 10 phút. Đây có phải inconsistency?

**Gợi ý:** có chênh lệch tạm thời nhưng vẫn trong SLA. Cần phân biệt eventual consistency được chấp nhận với mismatch kéo dài.

**Tình huống 11 — Hai nguồn cùng sửa địa chỉ.** CRM và hệ thống giao hàng có địa chỉ khác nhau. Nguồn nào đúng?

**Gợi ý:** phải có source of truth theo thuộc tính/mục đích. Không chọn đơn giản theo timestamp nếu không có quy tắc quyền sở hữu.

**Tình huống 12 — Tỷ lệ đạt trung bình cao.** Dataset có completeness 99,8% nhưng 20% hồ sơ doanh nghiệp thiếu mã số thuế bắt buộc. Dashboard nên thể hiện thế nào?

**Gợi ý:** phân đoạn theo loại khách và severity. Trung bình toàn bảng che một nhóm vi phạm quan trọng.

**Tình huống 13 — Chuẩn hóa email.** Nhóm bỏ dấu chấm và phần +tag để gộp email. Rủi ro?

**Gợi ý:** không phải mọi nhà cung cấp xử lý email giống nhau. Có thể gộp nhầm địa chỉ khác; chỉ chuẩn hóa theo quy tắc được xác minh.

**Tình huống 14 — Constraint tắt khi bulk load.** Một pipeline tắt FK để nạp nhanh nhưng quên kiểm tra lại trước khi công bố. Hậu quả?

**Gợi ý:** dữ liệu mồ côi có thể vào serving layer. Cần bước validate/reconcile, bật lại constraint theo cách DBMS hỗ trợ và xác minh trước khi publish.

**Tình huống 15 — Sửa downstream.** Nhóm sửa trực tiếp 500 hàng sai trong warehouse nhưng không sửa service nguồn. Điều gì có thể xảy ra?

**Gợi ý:** batch tiếp theo có thể ghi đè và tạo lại lỗi. Cần sửa producer/mapping, sau đó backfill hoặc replay dữ liệu theo quy trình.

## Tổng kết

**Chất lượng dữ liệu cần được định nghĩa và đo theo mục đích sử dụng.** Tính hợp lệ kiểm tra giá trị có tuân thủ kiểu và quy tắc; tính đầy đủ kiểm tra thông tin cần thiết có hiện diện; tính nhất quán kiểm tra các trường, quan hệ và hệ thống có khớp theo quy tắc; tính không trùng lặp kiểm tra một thực thể có bị biểu diễn nhiều lần ngoài ý muốn hay không.

Database constraint như PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL và CHECK bảo vệ nhiều quy tắc tại điểm ghi. Data profiling, SQL checks, reconciliation, data contract và pipeline validation giúp phát hiện các lỗi mà constraint không thể bao quát, đặc biệt là accuracy, fuzzy duplicates và sai lệch giữa nhiều hệ thống.

Hãy bắt đầu từ quy tắc rõ ràng, đo baseline, phân loại lỗi theo mức độ, sửa tại nguồn khi có thể, quarantine trường hợp chưa chắc chắn và chạy lại kiểm tra sau khi sửa. **Chất lượng dữ liệu là một hoạt động liên tục trong toàn bộ vòng đời dữ liệu**, không phải một bước làm sạch duy nhất trước khi tạo báo cáo.

