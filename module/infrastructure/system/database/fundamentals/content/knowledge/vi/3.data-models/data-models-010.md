# Dữ liệu có cấu trúc, bán cấu trúc và phi cấu trúc

Một hệ thống thương mại điện tử có thể lưu **đơn hàng** trong bảng cơ sở dữ liệu, nhận **sự kiện giao hàng** dưới dạng JSON và tiếp nhận **ảnh sản phẩm bị hỏng** từ khách hàng. Cả ba đều là dữ liệu, nhưng cách biểu diễn, kiểm tra chất lượng, tìm kiếm và phân tích rất khác nhau. Đó là lý do cần phân biệt **dữ liệu có cấu trúc (structured data)**, **dữ liệu bán cấu trúc (semi-structured data)** và **dữ liệu phi cấu trúc (unstructured data)**.

Bài học thuộc chương **Các mô hình dữ liệu** trong học phần **DATABASE_FUNDAMENTALS**. Việc hiểu ba nhóm dữ liệu giúp người học thiết kế bảng, chọn kiểu dữ liệu và ràng buộc, đánh giá mô hình quan hệ hoặc phi quan hệ, viết truy vấn, xây dựng chỉ mục và quyết định cách kết nối, lưu trữ, vận hành kho dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tiêu chí phân loại dữ liệu dựa trên **mức độ rõ ràng, ổn định và khả năng áp dụng của lược đồ (schema)**.
2. Nhận diện đặc điểm, ưu điểm, hạn chế và ví dụ thực tế của từng nhóm.
3. Phân biệt **dữ liệu**, **định dạng tệp**, **mô hình dữ liệu** và **loại hệ quản trị cơ sở dữ liệu**; tránh đồng nhất JSON với NoSQL hoặc SQL với mọi dữ liệu có cấu trúc.
4. Mô tả cách kiểm tra hợp lệ, truy vấn, lập chỉ mục và xử lý thay đổi lược đồ đối với từng nhóm.
5. Đề xuất cách lưu trữ và kết hợp bảng quan hệ, tài liệu JSON và tệp ảnh/âm thanh trong một hệ thống cụ thể.

## 2. Căn cứ phân loại: lược đồ mô tả dữ liệu rõ đến đâu?

**Lược đồ (schema)** là mô tả các trường, kiểu giá trị, quan hệ và quy tắc hợp lệ của dữ liệu. Một lược đồ có thể được DBMS thực thi, định nghĩa trong tài liệu giao tiếp API, mô tả bằng JSON Schema/XSD, hoặc được quy ước tại ứng dụng.

Ví dụ, định nghĩa “mỗi đơn hàng có mã đơn duy nhất, mã khách hàng, thời điểm tạo và tổng tiền không âm” là một lược đồ. Nhờ lược đồ, hệ thống biết dữ liệu nào hợp lệ, cách liên kết các bản ghi và cách truy vấn.

Ba nhóm được phân biệt theo **hình thức tổ chức dữ liệu và mức độ tường minh của schema**:

- **Có cấu trúc:** các bản ghi tuân theo một schema được xác định tương đối rõ và ổn định; trường, kiểu dữ liệu và quy tắc thường có thể được kiểm tra trực tiếp.
- **Bán cấu trúc:** có các dấu hiệu tổ chức như khóa, thẻ, thuộc tính, cây hoặc mảng lồng nhau, nhưng hình dạng có thể thay đổi giữa các bản ghi hoặc phần quy tắc chỉ được khai báo bên ngoài.
- **Phi cấu trúc:** nội dung chính không được biểu diễn sẵn thành các trường nghiệp vụ nhất quán để truy vấn trực tiếp; cần giải mã, xử lý tín hiệu hoặc trích xuất thông tin mới tìm được các khái niệm như “khách đang phàn nàn” hay “vùng ảnh có sản phẩm bị vỡ”.

Đây là **phổ đặc điểm**, không phải ba ngăn tuyệt đối. Một thông điệp JSON được ràng buộc bằng JSON Schema chặt chẽ có thể rất gần dữ liệu có cấu trúc; một bảng SQL có cột ảnh hoặc JSON có thể chứa nhiều dạng dữ liệu cùng lúc.

### So sánh nhanh

| Tiêu chí | Có cấu trúc | Bán cấu trúc | Phi cấu trúc |
|---|---|---|---|
| **Tổ chức** | Bảng/cột hoặc bản ghi có trường và kiểu được xác định | Khóa–giá trị, thẻ, cây, mảng lồng nhau; các bản ghi có thể khác hình dạng | Văn bản tự do, hình ảnh, âm thanh, video và nội dung phức tạp |
| **Schema** | Thường khai báo trước, có thể kiểm tra ở mức lưu trữ | Có cấu trúc cục bộ; schema linh hoạt, có thể khai báo hoặc suy ra | Không có schema trường nghiệp vụ chung cho toàn bộ nội dung |
| **Truy vấn điển hình** | Lọc, nối bảng, tổng hợp theo cột | Tìm trường theo đường dẫn, lọc thuộc tính, giải nén/làm phẳng | Tìm kiếm toàn văn, OCR, nhận dạng tiếng nói/ảnh, truy hồi ngữ nghĩa |
| **Ví dụ** | Bảng đơn hàng, dữ liệu thanh toán chuẩn hóa | JSON từ API, XML sự kiện, log có trường linh hoạt | Ảnh khiếu nại, bản ghi âm cuộc gọi, video, tài liệu văn bản tự do |
| **Ưu điểm** | Dễ kiểm tra ràng buộc và phân tích nhất quán | Phản ánh dữ liệu đa dạng, dễ bổ sung thuộc tính | Giữ được nội dung giàu ngữ cảnh và biểu đạt tự nhiên |
| **Thách thức** | Thay đổi schema có thể cần di trú dữ liệu | Khác biệt phiên bản, trường thiếu, kiểu không nhất quán | Khó tìm kiếm và trích thông tin chính xác nếu chưa xử lý |

> **Điểm cốt lõi:** “có cấu trúc” nói về cách dữ liệu được mô tả, **không** đồng nghĩa với “được lưu trong SQL”; “phi cấu trúc” **không** có nghĩa là tệp chỉ gồm những byte ngẫu nhiên hoặc không thể phân tích.

## 3. Dữ liệu có cấu trúc (structured data)

### 3.1. Đặc điểm và ví dụ

Dữ liệu có cấu trúc thường gồm nhiều bản ghi tuân theo cùng một tập trường. Mỗi trường có ý nghĩa và kiểu giá trị rõ ràng, ví dụ:

| order_id | customer_id | created_at | total_amount | status |
|---:|---:|---|---:|---|
| 1042 | 27 | 2026-12-01 09:30:00+07 | 450000.00 | PAID |
| 1043 | 31 | 2026-12-01 10:02:00+07 | 120000.00 | PENDING |
| 1044 | 27 | 2026-12-02 14:15:00+07 | 89000.00 | PAID |

Các cột `order_id`, `customer_id`, `created_at`, `total_amount` và `status` biểu đạt một schema có thể dùng chung cho mọi dòng. Cơ sở dữ liệu quan hệ thường lưu dạng này và hỗ trợ **khóa chính**, **khóa ngoại**, **NOT NULL**, **CHECK**, **UNIQUE**, chỉ mục và giao dịch.

Ví dụ định nghĩa một phần bảng bằng **PostgreSQL**:

~~~sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);

INSERT INTO orders
    (order_id, customer_id, created_at, total_amount, status)
VALUES
    (1042, 27, '2026-12-01 09:30:00+07', 450000, 'PAID'),
    (1043, 31, '2026-12-01 10:02:00+07', 120000, 'PENDING'),
    (1044, 27, '2026-12-02 14:15:00+07', 89000, 'PAID');
~~~

Một câu SQL có thể lọc, nhóm và tính tổng dựa trên các cột đã định nghĩa:

~~~sql
SELECT customer_id, COUNT(*) AS paid_orders,
       SUM(total_amount) AS paid_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_amount DESC;
~~~

Trong ví dụ, khách `27` có **2** đơn đã thanh toán, tổng **539.000** đơn vị tiền tệ. Đối với hệ thống thật, cần xác định và lưu cả **đơn vị tiền tệ** nếu hỗ trợ nhiều loại tiền; không được cộng trộn các loại tiền khác nhau một cách tùy ý.

### 3.2. Vì sao dữ liệu có cấu trúc thuận lợi cho DBMS?

- **Kiểm tra sớm:** DBMS có thể từ chối tổng tiền âm hoặc trạng thái nằm ngoài danh sách hợp lệ trước khi lưu dữ liệu.
- **Quan hệ rõ:** khóa giúp nối đơn hàng với khách hàng, sản phẩm và thanh toán mà vẫn duy trì tính toàn vẹn tham chiếu.
- **Truy vấn hiệu quả:** chỉ mục B-tree trên các cột phù hợp có thể hỗ trợ tìm kiếm, lọc và sắp xếp; bộ tối ưu truy vấn có thống kê để lựa chọn kế hoạch.
- **Báo cáo đáng tin cậy:** nếu cách định nghĩa cột và quy tắc nhập liệu thống nhất, kết quả tổng hợp dễ so sánh qua các giai đoạn.

Đổi lại, thêm trường, thay đổi kiểu hoặc tách bảng có thể cần **schema migration**, chuyển đổi dữ liệu hiện hữu và cập nhật ứng dụng. Dữ liệu vẫn có thể sai về **ý nghĩa** dù vượt qua kiểm tra kiểu: một `total_amount` không âm chưa chứng minh tiền đã tính đúng theo chiết khấu.

### 3.3. CSV và Parquet có phải dữ liệu có cấu trúc?

**CSV** là định dạng văn bản dạng hàng và cột. CSV thường **đại diện cho dữ liệu có cấu trúc** khi số cột, tiêu đề, kiểu và ý nghĩa được quy ước rõ; bản thân CSV không tự bảo đảm kiểu dữ liệu hoặc ràng buộc và thường cần schema ngoài để nhập chính xác.

**Parquet** là định dạng lưu trữ dạng cột có schema và kiểu dữ liệu, hỗ trợ cả kiểu lồng nhau. Dữ liệu được tổ chức theo schema trong Parquet thường được xem là có cấu trúc, dù một số trường có thể phức tạp hoặc chứa payload khác. Tên định dạng tệp chỉ là một manh mối, không phải tiêu chí phân loại duy nhất.

## 4. Dữ liệu bán cấu trúc (semi-structured data)

### 4.1. Cấu trúc tự mô tả và trường linh hoạt

Dữ liệu bán cấu trúc thường biểu diễn các phần tử bằng **khóa, thẻ, thuộc tính hoặc đường dẫn**, vì vậy máy có thể đọc được tổ chức cơ bản mà không yêu cầu mọi bản ghi giống hệt nhau.

Ví dụ hai thông điệp JSON từ đơn vị giao hàng:

~~~json
{
  "event_id": "evt_8001",
  "event_type": "delivery.updated",
  "order_id": 1042,
  "occurred_at": "2026-12-01T11:30:00+07:00",
  "delivery": {
    "status": "IN_TRANSIT",
    "carrier": "Express A"
  }
}
~~~

~~~json
{
  "event_id": "evt_8002",
  "event_type": "delivery.updated",
  "order_id": 1042,
  "occurred_at": "2026-12-02T08:10:00+07:00",
  "delivery": {
    "status": "DELAYED",
    "carrier": "Express A",
    "delay_reason": "weather"
  },
  "tags": ["priority", "contact_customer"]
}
~~~

Hai thông điệp có các trường chung như `event_id`, `order_id`, `delivery.status`, nhưng thông điệp thứ hai có thêm `delay_reason` và mảng `tags`. Đây là ưu điểm khi nguồn dữ liệu liên tục bổ sung thuộc tính. Tuy nhiên, hệ thống nhận dữ liệu phải biết **trường nào bắt buộc**, kiểu giá trị có thể xuất hiện, ý nghĩa của trường thiếu và quy tắc xử lý phiên bản mới.

Trong JSON, thời điểm ở dạng chuỗi ký tự theo quy ước ISO 8601; JSON cơ bản **không** có kiểu ngày giờ riêng. Ứng dụng hoặc DBMS phải phân tích chuỗi thành kiểu thời gian khi cần so sánh chính xác. Tương tự, `"1042"` là chuỗi còn `1042` là số; không nên mặc định chúng tương đương.

### 4.2. Những định dạng thường gặp

| Định dạng / nguồn | Thành phần cấu trúc | Ghi chú |
|---|---|---|
| **JSON** | Object, key, array, giá trị lồng nhau | Rất phổ biến trong REST API và sự kiện; có thể bị ràng buộc bằng JSON Schema. |
| **XML** | Thẻ, thuộc tính, cây phần tử | Có thể dùng XSD để xác định schema chặt chẽ; cũng có thể linh hoạt. |
| **NDJSON / JSON Lines** | Mỗi dòng là một đối tượng JSON độc lập | Tiện lưu và truyền luồng sự kiện; cần xử lý từng bản ghi. |
| **Log có trường** | Mức độ, timestamp, request ID, phần nội dung biến đổi | Dễ lọc theo khóa chung nếu log được chuẩn hóa; phần thông điệp tự do có thể phi cấu trúc. |
| **HTML** | Cây thẻ và thuộc tính | Có cấu trúc đánh dấu nhưng nội dung và bố cục thay đổi; để trích dữ liệu nghiệp vụ thường cần quy tắc riêng. |

JSON/XML **không bắt buộc** phải bán cấu trúc. Nếu có schema được xác định và kiểm tra nghiêm ngặt, chúng cũng có thể biểu diễn các bản ghi có cấu trúc chặt chẽ. Điều quan trọng là **hợp đồng dữ liệu thực tế**, không chỉ phần mở rộng `.json` hay `.xml`.

### 4.3. Lưu JSON trong cơ sở dữ liệu quan hệ

DBMS quan hệ hiện đại cũng có thể lưu và truy vấn dữ liệu bán cấu trúc. Ví dụ tiếp tục bảng `orders` ở mục 3, lưu các thông tin giao hàng có thể thay đổi trong một cột `JSONB` (cú pháp PostgreSQL):

~~~sql
ALTER TABLE orders
ADD COLUMN shipping_details JSONB
NOT NULL DEFAULT '{}'::jsonb
CHECK (jsonb_typeof(shipping_details) = 'object');

UPDATE orders
SET shipping_details = '{
  "city": "Ha Noi",
  "method": "express",
  "note": "Giao sau 18 gio"
}'::jsonb
WHERE order_id = 1042;

SELECT order_id,
       shipping_details ->> 'city' AS city
FROM orders
WHERE shipping_details ->> 'method' = 'express';
~~~

Toán tử `->>` trích xuất giá trị JSON dưới dạng văn bản. Điều kiện lọc trên `shipping_details ->> 'method'` có thể cần **expression index** để hiệu quả với lượng dữ liệu lớn. Một cách khác là dùng truy vấn JSON containment cùng chỉ mục GIN:

~~~sql
CREATE INDEX idx_orders_shipping_gin
ON orders USING GIN (shipping_details);

SELECT order_id
FROM orders
WHERE shipping_details @> '{"method":"express"}'::jsonb;
~~~

Chỉ mục GIN có thể hỗ trợ toán tử `@>` trong ví dụ; bộ tối ưu vẫn quyết định có sử dụng chỉ mục hay không theo chi phí ước tính. Việc đặt một số trường trong JSONB **không** thay thế nhu cầu ràng buộc và xác thực: `method` có thể bị thiếu hoặc chứa giá trị lạ trừ khi ta kiểm tra bổ sung bằng ứng dụng, JSON Schema hoặc ràng buộc thích hợp.

**Cách phối hợp hữu ích:** đưa trường cốt lõi, thường lọc/nối và cần tính toàn vẹn cao vào cột có kiểu; dùng JSONB cho thuộc tính biến đổi, số lượng nhỏ và có mục đích rõ ràng. Khi thuộc tính JSON trở nên quan trọng đối với báo cáo hoặc quan hệ giữa thực thể, cân nhắc chuẩn hóa thành cột hoặc bảng riêng.

### 4.4. Những vấn đề thường gặp

- **Thiếu trường và trường null:** một khóa không xuất hiện khác về mặt biểu diễn với khóa có giá trị `null`; logic xử lý cần xác định ý nghĩa của từng trường hợp.
- **Kiểu không nhất quán:** cùng khóa `order_id` không nên lúc là chuỗi, lúc là số nếu dùng để liên kết.
- **Lồng nhau sâu:** truy vấn và chuyển thành bảng để phân tích (flattening) trở nên phức tạp; mảng nhiều phần tử có thể làm tăng số dòng khi bung dữ liệu.
- **Thay đổi phiên bản:** nên quy định trường bắt buộc, trường tùy chọn, `schema_version` nếu phù hợp, và chính sách tương thích ngược đối với bên nhận.

## 5. Dữ liệu phi cấu trúc (unstructured data)

### 5.1. Không có schema trường nghiệp vụ đồng nhất

Hãy tưởng tượng khách hàng gửi ảnh kiện hàng, file ghi âm khiếu nại và một đoạn mô tả:

> Hộp hàng bị móp, bên trong vỡ hai sản phẩm. Tôi muốn đổi hàng trong tuần này.

Đoạn văn có ngữ pháp, tệp ảnh có định dạng pixel và bản ghi âm có mẫu tín hiệu; **chúng đều có cấu trúc nội tại**. Điều chúng thiếu là bộ cột nghiệp vụ cố định như `product_id`, `damage_type`, `urgency`, `requested_action` để hệ quản trị lọc và tổng hợp chính xác ngay từ đầu.

Ví dụ thường gặp:

- **Văn bản tự do:** email khách hàng, phản hồi dài, bài viết, nội dung PDF.
- **Hình ảnh:** ảnh chụp, bản scan, ảnh chẩn đoán hoặc ảnh sản phẩm.
- **Âm thanh:** cuộc gọi chăm sóc khách hàng, ghi âm cuộc họp.
- **Video:** clip camera, video hướng dẫn, video kiểm định.

Định dạng tệp như PDF hoặc video có thể chứa metadata và một số thành phần có cấu trúc; cách phân loại nên dựa vào **nội dung cần khai thác**. PDF có bảng hóa đơn máy đọc được gần dữ liệu có cấu trúc hơn PDF scan chứa ảnh chữ.

### 5.2. Lưu trữ và tìm kiếm

Khi xử lý dữ liệu phi cấu trúc, hệ thống thường tách:

1. **Nội dung gốc:** file ảnh/âm thanh/video hoặc văn bản, lưu trong object storage, file system, kho tài liệu, hoặc cột binary lớn tùy nhu cầu.
2. **Metadata có cấu trúc:** mã tài liệu, mã đơn hàng, người tải lên, MIME type, thời gian, kích thước, URI, checksum và phân quyền; lưu ở bảng hoặc chỉ mục phục vụ quản lý.
3. **Thông tin trích xuất và chỉ mục tìm kiếm:** văn bản OCR, transcript, từ khóa, nhãn hình ảnh, vector biểu diễn ngữ nghĩa (*embedding*) hoặc các kết quả đã được kiểm tra.

Ví dụ bảng metadata có thể trỏ tới ảnh lưu trên object storage:

~~~sql
CREATE TABLE order_attachments (
    attachment_id BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL REFERENCES orders(order_id),
    object_key    TEXT NOT NULL,
    mime_type     TEXT NOT NULL,
    uploaded_at   TIMESTAMPTZ NOT NULL,
    sha256_hex    CHAR(64)
);
~~~

Ở đây **bảng metadata là dữ liệu có cấu trúc**, còn **payload ảnh gốc là phi cấu trúc**. Một hệ quản trị SQL hoàn toàn có thể quản lý metadata hoặc thậm chí lưu trực tiếp tệp nhị phân; nơi lưu trữ không tự quyết định bản chất dữ liệu.

### 5.3. Chuyển nội dung thành dữ liệu có thể khai thác

| Nguồn | Xử lý điển hình | Kết quả có thể truy vấn |
|---|---|---|
| Ảnh hóa đơn / giấy tờ | OCR và kiểm tra trường | Số hóa đơn, ngày, tổng tiền, nội dung đã nhận diện |
| Ghi âm cuộc gọi | Nhận dạng tiếng nói, phân đoạn, rà soát | Transcript, thời gian, chủ đề |
| Email khiếu nại | Phân loại, trích thực thể, phân tích văn bản | Loại sự cố, mã đơn, ưu tiên, yêu cầu khách hàng |
| Ảnh hàng hỏng | Nhận dạng hoặc gán nhãn có người kiểm tra | Nhãn hư hỏng, vùng ảnh liên quan |
| Video kiểm định | Trích khung hình / sự kiện, nhận dạng | Mốc thời gian và mô tả sự kiện |

**Trích xuất không bảo đảm đúng tuyệt đối.** OCR có thể nhầm số, bản ghi âm có thể nghe sai tên riêng, mô hình nhận dạng ảnh có thể bỏ sót vật thể. Với tác vụ có hậu quả tài chính hoặc pháp lý, cần lưu dữ liệu gốc, độ tin cậy, khả năng truy vết và cơ chế xác minh của con người.

Tìm kiếm toàn văn phù hợp khi cần từ hoặc cụm từ cụ thể; tìm kiếm theo vector có thể hỗ trợ nội dung tương đồng về ngữ nghĩa nhưng cần đánh giá chất lượng kết quả, cách cập nhật chỉ mục và chính sách bảo vệ dữ liệu. Không phải mọi dữ liệu phi cấu trúc đều cần AI: quy tắc đơn giản hoặc gắn nhãn thủ công có thể phù hợp hơn.

## 6. Phân biệt dữ liệu, định dạng và hệ quản trị

Một sai lầm phổ biến là phân loại dữ liệu dựa hoàn toàn vào công nghệ đang lưu nó. Trên thực tế:

| Quan sát | Kết luận đúng |
|---|---|
| Dữ liệu nằm trong PostgreSQL hoặc MySQL | Có thể là cột có cấu trúc, JSON bán cấu trúc hoặc BLOB chứa ảnh. |
| Dữ liệu được lưu trong MongoDB | Document có thể linh hoạt hoặc có schema được kiểm tra chặt chẽ; không phải mọi collection đều “thiếu cấu trúc”. |
| Một file có đuôi `.json` | Có object và array; cần xem schema và cách dữ liệu được quản lý để đánh giá mức độ cấu trúc. |
| Một file `.csv` | Thường là dữ liệu dạng bảng, nhưng kiểu và quy tắc có thể chỉ được hiểu bên ngoài file. |
| Một file `.parquet` | Có schema và kiểu trong định dạng; vẫn cần xem trường dữ liệu bên trong và ý nghĩa của chúng. |
| Một file ảnh nằm trên cloud object storage | Payload ảnh thường phi cấu trúc; metadata có thể rất có cấu trúc. |

**Mô hình quan hệ** mô tả cách tổ chức thực thể, bảng, khóa và quan hệ; **mô hình tài liệu** tổ chức dữ liệu dạng document; **loại cấu trúc của dữ liệu** là một khía cạnh khác. Cũng không nên hiểu *NoSQL* là không có schema: nhiều hệ NoSQL có quy tắc xác thực tài liệu và kiểu dữ liệu rõ ràng.

## 7. Schema-on-write và schema-on-read

Hai chiến lược này giúp hiểu nơi và khi nào dữ liệu được kiểm tra:

| Chiến lược | Cách làm | Lợi ích | Rủi ro cần quản lý |
|---|---|---|---|
| **Schema-on-write** | Kiểm tra/chuyển đổi dữ liệu theo schema trước hoặc trong lúc ghi vào kho đích. | Chất lượng dữ liệu nhất quán, truy vấn và báo cáo dễ hơn. | Thay đổi schema có thể buộc cập nhật pipeline, ứng dụng và bản ghi hiện hữu. |
| **Schema-on-read** | Giữ dữ liệu đầu vào linh hoạt, áp dụng schema khi đọc, diễn giải hoặc phân tích. | Tiếp nhận nhanh nhiều nguồn chưa đồng nhất; giữ dữ liệu thô để xử lý lại. | Truy vấn có thể thất bại hoặc trả kết quả sai nếu thiếu trường, nhầm kiểu hay đổi định dạng. |

Đây là **chiến lược xử lý**, không phải một quy tắc “structured luôn write, semi-structured luôn read”. API JSON có thể được xác thực nghiêm ở thời điểm ghi; dữ liệu có cấu trúc dạng CSV cũng có thể được đổ vào vùng thô rồi mới áp dụng schema khi đọc.

### 7.1. Ví dụ thay đổi schema của sự kiện

Ban đầu nguồn giao vận phát:

~~~json
{ "order_id": 1042, "status": "IN_TRANSIT" }
~~~

Về sau bổ sung lý do chậm giao:

~~~json
{
  "order_id": 1042,
  "status": "DELAYED",
  "delay_reason": "weather"
}
~~~

Bên nhận phải quyết định: `delay_reason` có tùy chọn không? Có chấp nhận các bản tin cũ không? Nếu trạng thái là `DELAYED` thì trường lý do có bắt buộc không? Có cần thêm phiên bản schema để tránh nhầm ý nghĩa không?

Một quy trình vững vàng thường lưu **dữ liệu gốc**, kiểm tra **hợp đồng đầu vào**, chuẩn hóa thành mô hình đích và **cách ly bản ghi lỗi** để phân tích. Không nên âm thầm biến chuỗi không hợp lệ thành `0` hoặc `NULL` rồi coi dữ liệu đã sạch.

## 8. Thiết kế kết hợp ba loại dữ liệu trong một hệ thống

Giả sử đội chăm sóc khách hàng cần trả lời: **“Đơn hàng nào giao trễ, có ảnh sản phẩm hỏng và cần xử lý trước?”** Một hệ thống có thể kết hợp:

- **Bảng quan hệ:** `orders` và `order_attachments`, chứa mã đơn, khách hàng, trạng thái, thời gian, khóa và ràng buộc.
- **Sự kiện JSON:** trạng thái giao hàng do các bên vận chuyển gửi, có thông tin khác nhau theo từng sự kiện.
- **Ảnh/ghi âm/phản hồi:** tệp nội dung gốc, được gắn `order_id`, trích nhãn khi cần và cho phép người phụ trách xác minh.

~~~mermaid
flowchart TD
    A["Ứng dụng đặt hàng<br/>Dòng dữ liệu có cấu trúc"] --> D["Bảng giao dịch / DB quan hệ"]
    B["Webhook giao vận<br/>JSON bán cấu trúc"] --> E["Kiểm tra schema<br/>Làm sạch & chuẩn hóa"]
    E --> F["Sự kiện chuẩn hóa<br/>Bảng / kho phân tích"]
    C["Ảnh, email, ghi âm<br/>Phi cấu trúc"] --> G["Lưu tệp gốc<br/>Object storage"]
    G --> H["OCR / transcript / nhãn<br/>Kết quả có kiểm chứng"]
    D --> I["Liên kết bằng order_id"]
    F --> I
    H --> I
    I --> J["Báo cáo, tìm kiếm<br/>Ưu tiên xử lý khiếu nại"]
~~~

### 8.1. Các quyết định thiết kế

**Khóa liên kết.** Nên có định danh ổn định (ví dụ `order_id`) trong metadata và sự kiện để ghép đúng đối tượng. Nếu hệ thống bên ngoài dùng mã riêng, cần bảng ánh xạ và xử lý bản tin trùng lặp.

**Dữ liệu gốc và dữ liệu chuẩn hóa.** Giữ bản gốc khi cần kiểm toán hoặc xử lý lại. Bản chuẩn hóa phục vụ lọc, JOIN và báo cáo; hai bản cần quan hệ truy vết rõ ràng.

**Độ tin cậy.** Xác thực kiểu dữ liệu, khóa, đơn vị, múi giờ, giá trị cho phép; phát hiện bản ghi thiếu, sự kiện gửi lại, thông điệp sai phiên bản; đặt quy tắc cho việc trích xuất bằng OCR hoặc mô hình.

**Truy vấn và chỉ mục.** Cột quan hệ thường dùng B-tree cho các bộ lọc phù hợp. JSON có thể cần chỉ mục trên biểu thức hoặc đường dẫn. Văn bản có thể dùng full-text index; ảnh/âm thanh thường cần metadata index và hệ thống truy hồi chuyên biệt. Chỉ mục nào cũng có chi phí dung lượng và cập nhật.

**Bảo mật và vòng đời.** Kiểm soát quyền truy cập theo người dùng/nhóm, mã hóa phù hợp, hạn chế dữ liệu cá nhân trong log, xác định thời gian lưu giữ, phương án sao lưu/khôi phục và khả năng xóa khi có yêu cầu hợp lệ. Việc trích xuất dữ liệu từ ảnh hoặc âm thanh có thể tạo ra thông tin nhạy cảm mới, vì vậy metadata và kết quả trích xuất cũng cần được bảo vệ.

### 8.2. Chọn nơi lưu trữ theo nhu cầu

| Nhu cầu chính | Lựa chọn thường phù hợp | Điều cần đánh giá |
|---|---|---|
| Giao dịch đơn hàng, số dư, khóa và ràng buộc mạnh | DBMS quan hệ | ACID, tính toàn vẹn, mức cô lập, khóa và chỉ mục. |
| Sự kiện API với các thuộc tính mở rộng | Document store hoặc cột JSON trong RDBMS | Xác thực schema, đường dẫn truy vấn, index và xử lý phiên bản. |
| Lưu hàng triệu ảnh/âm thanh/video | Object storage + bảng metadata | Dung lượng, băng thông, phân quyền, vòng đời, truy xuất và kiểm chứng. |
| Thống kê khối lượng lớn từ nhiều nguồn | Data warehouse/lakehouse với mô hình phân tích phù hợp | Chuẩn hóa kiểu, ETL/ELT, cấu trúc cột, chất lượng và chi phí quét dữ liệu. |
| Tìm các đoạn văn hoặc tài liệu có chủ đề gần nhau | Full-text search / hệ truy hồi ngữ nghĩa | Cập nhật chỉ mục, mức phù hợp, quyền dữ liệu, sai số và đánh giá kết quả. |

Một lựa chọn cụ thể luôn phụ thuộc vào **mẫu truy cập**, khối lượng, độ trễ chấp nhận được, nhu cầu giao dịch, mức độ kiểm soát và năng lực vận hành. Hệ thống nhỏ thường nên bắt đầu đơn giản trước khi thêm nhiều công nghệ lưu trữ.

## 9. Tình huống dễ nhầm và cách nhận diện

**Tình huống A — Một bảng SQL có cột `image` kiểu BLOB.** Bảng và metadata có cấu trúc, nhưng nội dung ảnh không tự biến thành các cột như “màu sắc” hoặc “tình trạng sản phẩm”; payload vẫn là dữ liệu phi cấu trúc theo mục tiêu phân tích.

**Tình huống B — Log JSON mỗi bản tin có bộ trường cố định.** Log có thể đủ cấu trúc để được xác thực và phân tích như các bản ghi bảng. Đuôi JSON không bắt buộc phải được xếp vào một nhóm duy nhất.

**Tình huống C — File PDF xuất từ hệ thống hóa đơn.** Nếu trường hóa đơn có thể đọc bằng máy và được quy định rõ, có thể trích thành dữ liệu có cấu trúc. Nếu là ảnh scan, cần OCR và kiểm tra mới có thể phân tích đáng tin.

**Tình huống D — Bảng SQL chứa trường `attributes JSONB`.** Mỗi dòng vừa có phần cấu trúc cố định (khóa, thời gian) vừa có thuộc tính linh hoạt. Nên mô tả cụ thể **phần nào** của đối tượng thuộc loại nào.

**Tình huống E — Dữ liệu dạng bảng nhưng mỗi dòng đảo vị trí cột.** Hình thức trình bày thành bảng không bảo đảm dữ liệu có cấu trúc đủ tốt; cần schema, quy ước và kiểm tra tính nhất quán.

## 10. Tự kiểm tra

**Câu 1.** Hệ thống có bảng `payments(payment_id, order_id, amount, paid_at)`, sự kiện thanh toán JSON và ảnh chứng từ. Hãy phân loại từng thành phần và giải thích vì sao.

*Gợi ý:* bảng có trường và kiểu rõ; JSON có thể chứa trường tùy chọn; payload ảnh cần trích xuất để lấy số tiền, ngày hoặc mã giao dịch. Hãy xét schema thực tế của JSON trước khi kết luận dứt khoát.

**Câu 2.** Một API chuyển `order_id` từ số sang chuỗi và thêm `schema_version`. Bên nhận nên làm gì?

*Gợi ý:* kiểm tra hợp đồng API, xác định quy tắc chuyển kiểu, kiểm thử tương thích và xử lý bản tin của cả phiên bản cũ lẫn mới; tránh tự động ép kiểu mà không kiểm tra.

**Câu 3.** Vì sao lưu ảnh trong bảng quan hệ không có nghĩa toàn bộ nội dung ảnh là dữ liệu có cấu trúc?

*Gợi ý:* cần phân biệt các trường metadata với nội dung pixel và những khái niệm nghiệp vụ chưa được trích xuất.

**Câu 4.** Nhu cầu thường xuyên tìm tất cả đơn hàng có trạng thái `PAID`, rồi nhóm tổng tiền theo khách hàng. Nên ưu tiên mô hình nào, và vì sao?

*Gợi ý:* các trường được định nghĩa rõ, kiểm tra nhất quán và có thể lập chỉ mục/tổng hợp bằng SQL. Không nên chuyển hết thành JSON tự do chỉ vì muốn linh hoạt.

**Câu 5.** Một hệ thống cần lọc ảnh sản phẩm hỏng theo mã đơn hàng và tìm những trường hợp “hộp bị móp”. Cần lưu và lập chỉ mục những gì?

*Gợi ý:* giữ tệp gốc, metadata với mã đơn hàng, kết quả gắn nhãn hoặc trích xuất có thể truy vấn; lưu khả năng kiểm chứng và đánh giá sai số.

## 11. Ghi nhớ

1. **Có cấu trúc:** schema rõ, trường và kiểu có thể kiểm tra, phù hợp các giao dịch và báo cáo cần tính nhất quán.
2. **Bán cấu trúc:** có khóa, thẻ và dữ liệu lồng nhau nhưng schema có thể linh hoạt; cần quản lý phiên bản và chất lượng trường.
3. **Phi cấu trúc:** nội dung như văn bản tự do, ảnh, âm thanh hoặc video chưa được tách thành các trường nghiệp vụ ổn định; cần metadata và bước trích xuất/tìm kiếm phù hợp.
4. **SQL/NoSQL, JSON/CSV/Parquet, database/object storage** là các công nghệ hoặc định dạng; không đồng nhất chúng với ba nhóm dữ liệu.
5. Hệ thống thực tế thường **kết hợp cả ba**: giữ dữ liệu gốc, chuẩn hóa phần cần truy vấn, liên kết bằng định danh ổn định, kiểm tra ràng buộc và bảo vệ dữ liệu xuyên suốt vòng đời.
