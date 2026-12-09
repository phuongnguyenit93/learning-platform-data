# Chọn mô hình dữ liệu phù hợp cho miền bài toán

## Mục tiêu

Sau bài này, bạn có thể:

- Mô tả miền nghiệp vụ bằng entity, value object, quan hệ và invariant trước khi chọn công nghệ lưu trữ.
- Phân biệt mô hình quan hệ, tài liệu, key-value, đồ thị, wide-column, time-series và columnar analytics.
- Chọn mô hình dựa trên truy vấn, mẫu ghi, tính nhất quán, quy mô và cách dữ liệu thay đổi.
- Hiểu vai trò của kiểu dữ liệu, schema và constraint trong việc biến quy tắc miền thành hợp đồng có thể kiểm tra.
- Phân biệt schema-on-write và schema-on-read.
- Cân nhắc normalization, denormalization, aggregate boundary và dữ liệu dẫn xuất.
- Thiết kế schema có thể tiến hóa mà vẫn tương thích với ứng dụng đang chạy.
- Nhận diện chi phí của polyglot persistence và việc nhân bản dữ liệu.
- Kiểm thử schema, migration, invariant và các truy vấn quan trọng bằng dữ liệu thực tế.

## 1. Bắt đầu từ miền bài toán, không bắt đầu từ tên database

Khi thiết kế dữ liệu, câu hỏi đầu tiên không nên là "nên dùng SQL hay NoSQL?". Trước hết cần hiểu hệ thống đang mô tả những khái niệm nào, các khái niệm liên hệ ra sao và nghiệp vụ cần bảo vệ điều gì.

Ví dụ một hệ thống bán hàng có các khái niệm:

- Khách hàng.
- Đơn hàng.
- Dòng hàng trong đơn.
- Sản phẩm.
- Kho hàng.
- Thanh toán.
- Giao vận.

Các khái niệm đó có quan hệ và quy tắc:

- Một đơn hàng thuộc về một khách hàng.
- Một đơn hàng có một hoặc nhiều dòng hàng.
- Mỗi dòng hàng tham chiếu một sản phẩm và lưu số lượng, giá tại thời điểm đặt.
- Một đơn hàng không được xác nhận nếu thiếu thông tin bắt buộc.
- Tổng tiền phải nhất quán với các dòng hàng và chính sách giảm giá.
- Một khoản thanh toán không được ghi nhận hai lần cho cùng một yêu cầu thanh toán.

Đây là mô hình miền (*domain model*). Nó mô tả ý nghĩa dữ liệu và quy tắc nghiệp vụ, độc lập với cách lưu trữ.

Một mô hình dữ liệu tốt giúp trả lời:

1. Hệ thống cần nhớ những sự kiện và trạng thái nào?
2. Đối tượng nào có định danh ổn định?
3. Giá trị nào chỉ có ý nghĩa khi nằm trong một đối tượng khác?
4. Quan hệ nào phải được bảo vệ bằng constraint?
5. Những thao tác nào phải nhất quán trong cùng một transaction?
6. Các truy vấn thường xuyên cần đọc dữ liệu theo cách nào?
7. Dữ liệu nào được cập nhật cùng nhau và dữ liệu nào có vòng đời riêng?

Chỉ sau khi trả lời các câu hỏi này, ta mới có cơ sở chọn mô hình lưu trữ và schema.

## 2. Mô hình dữ liệu và schema là hai khái niệm liên quan nhưng khác nhau

**Mô hình dữ liệu** (*data model*) mô tả cách biểu diễn thông tin và quan hệ giữa các phần dữ liệu.

Ví dụ mô hình quan hệ biểu diễn dữ liệu bằng bảng, hàng, cột và khóa. Mô hình đồ thị biểu diễn node và edge. Mô hình tài liệu biểu diễn dữ liệu thành các document có cấu trúc lồng nhau.

**Schema** là tập quy tắc mô tả cấu trúc và ràng buộc của dữ liệu theo một hệ thống cụ thể.

Schema có thể quy định:

- Tên trường và kiểu dữ liệu.
- Trường bắt buộc hoặc tùy chọn.
- Khóa chính và khóa ngoại.
- Giá trị mặc định.
- Miền giá trị.
- Tính duy nhất.
- Quan hệ giữa các trường.
- Phiên bản hoặc quy tắc tương thích.

Ví dụ cùng một mô hình đơn hàng có thể được biểu diễn bằng schema SQL, JSON Schema, Avro schema hoặc kiểu dữ liệu trong Java. Mỗi schema diễn đạt một phần hợp đồng theo khả năng của công cụ tương ứng.

### 2.1. Mô hình miền không phải bản sao của schema lưu trữ

Một domain object có thể có nhiều dạng biểu diễn:

~~~text
Domain model
    |
    +--> Relational tables
    |
    +--> JSON API contract
    |
    +--> Event message schema
    |
    +--> Search index document
~~~

Ví dụ Order trong ứng dụng có thể được lưu qua nhiều bảng quan hệ, gửi ra API dưới dạng JSON và phát thành OrderPlaced event cho hệ thống khác.

Các biểu diễn này có mục đích khác nhau. Không nhất thiết phải ép chúng có cùng cấu trúc vật lý.

### 2.2. Schema là hợp đồng

Schema tạo ra hợp đồng giữa các thành phần:

- Ứng dụng và database.
- Producer và consumer của message.
- API server và client.
- Dữ liệu đầu vào và bộ xử lý.
- Dịch vụ hiện tại và phiên bản tương lai.

Nếu producer đổi kiểu trường hoặc xóa trường mà consumer chưa cập nhật, hệ thống có thể lỗi dù từng thành phần vẫn biên dịch riêng lẻ.

Vì vậy, chọn mô hình dữ liệu cũng là chọn cách quản lý hợp đồng qua thời gian.

## 3. Phân loại khái niệm miền: entity, value object và quan hệ

Trước khi chọn bảng hay document, hãy xác định bản chất của từng khái niệm.

### 3.1. Entity

Entity là đối tượng có định danh ổn định qua thời gian. Hai entity có thể có cùng thuộc tính nhưng vẫn là hai đối tượng khác nhau vì ID khác nhau.

Ví dụ:

- Customer có customerId.
- Order có orderId.
- Product có productId.

Tên khách hàng có thể đổi, địa chỉ có thể đổi, nhưng customerId vẫn định danh cùng một khách hàng.

### 3.2. Value object

Value object được xác định bởi giá trị của nó thay vì một định danh riêng.

Ví dụ:

- Money gồm amount và currency.
- Address gồm street, city, postal code.
- DateRange gồm start và end.
- Percentage gồm một giá trị trong miền hợp lệ.

Hai Money có cùng amount và currency thường được xem là bằng nhau theo giá trị.

Value object phù hợp để gom các trường có ý nghĩa cùng nhau và bảo vệ invariant tại một nơi.

~~~java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("Money fields are required");
        }
        if (amount.scale() > currency.getDefaultFractionDigits()) {
            throw new IllegalArgumentException("Unsupported precision");
        }
    }
}
~~~

Ví dụ này minh họa việc đặt quy tắc vào kiểu miền. Quy tắc làm tròn và precision thực tế cần phù hợp với loại tiền và chính sách kế toán của hệ thống.

### 3.3. Quan hệ

Quan hệ mô tả cách các khái niệm liên kết:

- Một khách hàng có nhiều đơn hàng.
- Một đơn hàng có nhiều dòng hàng.
- Một sản phẩm có thể xuất hiện trong nhiều dòng hàng.
- Một người dùng có thể theo dõi nhiều người dùng khác.

Quan hệ có thể được biểu diễn bằng foreign key, embedded object, reference ID hoặc edge trong graph tùy mô hình.

### 3.4. Aggregate và ranh giới nhất quán

Trong Domain-Driven Design, aggregate là một nhóm đối tượng được quản lý qua một aggregate root. Các thay đổi cần bảo vệ invariant bên trong aggregate thường được điều phối qua root.

Ví dụ Order có thể là aggregate root, còn OrderLine thuộc vòng đời của Order. Việc thêm dòng hàng, thay đổi số lượng hoặc xác nhận đơn hàng được thực hiện qua Order.

Ranh giới aggregate giúp xác định dữ liệu nào cần được cập nhật nhất quán cùng nhau. Nó cũng giúp tránh thiết kế một transaction khổng lồ cập nhật quá nhiều đối tượng không liên quan.

Aggregate boundary là quyết định mô hình miền, không đồng nghĩa bắt buộc phải dùng một document hoặc một bảng. Cách lưu trữ cần được chọn sao cho bảo vệ được invariant với chi phí hợp lý.

## 4. Những tiêu chí chọn mô hình dữ liệu

Không có một mô hình lưu trữ tối ưu cho mọi workload. Hãy đánh giá ít nhất các tiêu chí sau.

### 4.1. Mẫu truy vấn và access pattern

Hãy liệt kê các truy vấn quan trọng:

- Tìm một đơn hàng theo ID.
- Liệt kê đơn hàng của khách hàng theo thời gian.
- Tìm các sản phẩm còn hàng trong một kho.
- Tính tổng doanh thu theo tháng.
- Tìm đường kết nối giữa hai người dùng.
- Đọc toàn bộ sự kiện của một thiết bị theo thời gian.

Mỗi mô hình có thế mạnh khác nhau. Mô hình phù hợp với access pattern thường xuyên sẽ giảm số lần join, scan hoặc fan-out không cần thiết.

### 4.2. Mẫu ghi và mức độ cập nhật

Cần biết:

- Dữ liệu được ghi từng bản ghi hay theo lô?
- Nhiều writer có thể cập nhật cùng một thực thể không?
- Có cần cập nhật nhiều bảng trong một transaction không?
- Dữ liệu chủ yếu append hay thường xuyên update?
- Có yêu cầu ghi thông lượng rất cao không?

Mô hình tối ưu cho đọc có thể gây chi phí ghi lớn, và ngược lại.

### 4.3. Quan hệ và invariant

Nếu dữ liệu có nhiều quan hệ chặt và cần bảo đảm referential integrity, mô hình quan hệ thường là lựa chọn tự nhiên.

Nếu dữ liệu có cấu trúc lồng nhau, được đọc theo aggregate và ít cần join chéo, document model có thể phù hợp.

Nếu truy vấn chủ yếu đi theo các mối quan hệ nhiều bước, graph model có thể phù hợp hơn.

### 4.4. Consistency và transaction

Xác định các thao tác cần atomicity:

- Cập nhật số dư và ghi ledger.
- Trừ tồn kho và tạo reservation.
- Tạo đơn hàng và ghi outbox event.
- Cập nhật nhiều thành phần thuộc cùng một invariant.

Nếu cần transaction ACID trên nhiều hàng hoặc bảng, cần xem database có hỗ trợ và mô hình có thể tận dụng hay không.

Với nhiều dịch vụ hoặc nhiều storage riêng, có thể phải dùng eventual consistency, outbox hoặc saga thay vì một transaction toàn cục.

### 4.5. Quy mô và hình dạng tải

Cần ước lượng:

- Số bản ghi hiện tại và tốc độ tăng.
- Kích thước mỗi record/document.
- Tỷ lệ đọc/ghi.
- Độ lệch phân phối truy cập (hot key).
- Độ trễ chấp nhận được.
- Số vùng triển khai và yêu cầu availability.
- Chi phí index, storage và replication.

Không nên chọn mô hình phân tán phức tạp chỉ dựa trên giả định hệ thống sẽ có quy mô rất lớn. Đo workload và dự báo tăng trưởng thực tế trước khi tối ưu sớm.

### 4.6. Schema evolution

Dữ liệu có thể sống lâu hơn phiên bản ứng dụng đã tạo ra nó. Mô hình cần hỗ trợ:

- Thêm trường.
- Đổi tên hoặc thay kiểu trường.
- Thay đổi quan hệ.
- Migrate dữ liệu cũ.
- Duy trì consumer cũ trong thời gian chuyển tiếp.
- Đọc được dữ liệu do phiên bản trước tạo.

Khả năng tiến hóa schema là một tiêu chí thiết kế ngay từ đầu, không phải công việc chỉ làm khi production gặp lỗi.

## 5. Mô hình quan hệ (relational model)

Mô hình quan hệ tổ chức dữ liệu thành các relation, thường được triển khai bằng bảng gồm hàng và cột.

Ví dụ:

~~~sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(customer_id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_line (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Các bảng dùng primary key, foreign key và CHECK để biểu diễn một phần invariant.

### 5.1. Ưu điểm

- Schema và kiểu cột rõ ràng.
- Hỗ trợ constraint và transaction mạnh.
- JOIN giúp truy vấn quan hệ linh hoạt.
- SQL là ngôn ngữ khai báo để mô tả tập kết quả.
- Công cụ migration, backup và quan sát trưởng thành.
- Phù hợp với dữ liệu nghiệp vụ có quan hệ và invariant quan trọng.

### 5.2. Hạn chế và chi phí

- Cần thiết kế schema và migration có chủ đích.
- JOIN nhiều bảng có thể tốn chi phí nếu truy vấn không được index phù hợp.
- Thay đổi cấu trúc lớn có thể cần migration dữ liệu.
- Scale-out và sharding có thể phức tạp tùy database.
- Denormalization có thể cần thiết cho một số read pattern.

Mô hình quan hệ không có nghĩa mọi dữ liệu phải chuẩn hóa tuyệt đối hoặc mọi truy vấn đều join nhiều bảng. Cần chọn mức chuẩn hóa phù hợp với invariant và workload.

### 5.3. Khi nào phù hợp?

- Hệ thống giao dịch như đơn hàng, tài chính, kho.
- Quan hệ và ràng buộc dữ liệu quan trọng.
- Nhiều truy vấn cần lọc, join và aggregate.
- Cần transaction ACID trong một database.
- Cần báo cáo ad hoc hoặc truy vấn linh hoạt.

## 6. Mô hình tài liệu (document model)

Document database lưu dữ liệu thành document, thường có cấu trúc JSON/BSON hoặc tương tự.

Ví dụ một đơn hàng:

~~~json
{
  "orderId": "ORD-1042",
  "customerId": "CUS-19",
  "createdAt": "2026-10-02T09:30:00Z",
  "status": "PENDING",
  "lines": [
    {
      "productId": "P-7",
      "productName": "Keyboard",
      "quantity": 2,
      "unitPrice": 45.00
    },
    {
      "productId": "P-9",
      "productName": "Mouse",
      "quantity": 1,
      "unitPrice": 18.00
    }
  ],
  "currency": "USD"
}
~~~

Các dòng hàng được nhúng trong document vì thường được đọc cùng đơn hàng và thuộc vòng đời của đơn hàng.

### 6.1. Ưu điểm

- Biểu diễn cấu trúc lồng nhau tự nhiên.
- Đọc một aggregate có thể chỉ cần một lần truy vấn.
- Có thể cho phép document khác nhau có một số trường tùy chọn.
- Phù hợp với dữ liệu có cấu trúc thay đổi theo loại record.
- Có thể scale theo partition/shard key phù hợp.

### 6.2. Hạn chế và chi phí

- Dữ liệu nhúng có thể bị lặp lại.
- Cập nhật dữ liệu dùng chung ở nhiều document có thể khó nhất quán.
- Truy vấn quan hệ phức tạp có thể cần nhiều bước hoặc denormalization.
- Document lớn có thể làm tăng chi phí đọc/ghi.
- Schema linh hoạt không có nghĩa dữ liệu không cần validation.

### 6.3. Nhúng hay tham chiếu?

Nên nhúng khi:

- Dữ liệu con thuộc vòng đời của document cha.
- Thường được đọc cùng nhau.
- Kích thước và số lượng con có giới hạn hợp lý.
- Cập nhật cùng nhau là phổ biến.

Nên tham chiếu khi:

- Dữ liệu con được dùng độc lập ở nhiều nơi.
- Quan hệ có số lượng lớn hoặc tăng không giới hạn.
- Cần cập nhật dữ liệu dùng chung ở một nơi.
- Có truy vấn cần truy cập độc lập vào đối tượng con.

Ví dụ đơn hàng lưu productName và unitPrice tại thời điểm đặt là một dạng snapshot nghiệp vụ có chủ đích. Đơn hàng lịch sử không nên tự đổi giá khi catalog cập nhật. Đây là duplication có ý nghĩa, khác với duplication vô tình.

## 7. Mô hình key-value

Key-value store biểu diễn dữ liệu dưới dạng cặp khóa và giá trị. Khóa thường là định danh để truy cập trực tiếp.

~~~text
"session:8f2a" -> serialized session data
"rate-limit:user:42" -> counter and expiry
"feature:checkout" -> enabled
~~~

### 7.1. Ưu điểm

- Tra cứu theo key đơn giản và nhanh.
- Mô hình vận hành dễ hiểu cho cache, session và counter.
- Có thể hỗ trợ TTL.
- Phù hợp với dữ liệu có access pattern rõ ràng theo key.
- Một số hệ thống hỗ trợ atomic operation trên key.

### 7.2. Hạn chế

- Truy vấn theo nhiều thuộc tính có thể bị giới hạn.
- Quan hệ giữa các key thường do ứng dụng quản lý.
- Khó biểu diễn truy vấn ad hoc nếu không có index hoặc cấu trúc bổ sung.
- Invariant xuyên nhiều key có thể khó bảo vệ.
- Schema của value vẫn cần được quản lý dù store không áp đặt schema mạnh.

### 7.3. Khi nào phù hợp?

- Cache kết quả truy vấn.
- Session.
- Rate limiting.
- Token hoặc trạng thái ngắn hạn.
- Lookup theo định danh.
- Dữ liệu ephemeral có TTL.

Không nên dùng key-value store làm nguồn chân lý cho dữ liệu quan hệ phức tạp nếu ứng dụng phải tự xây lại transaction, constraint và truy vấn mà database quan hệ đã cung cấp.

## 8. Mô hình đồ thị (graph model)

Graph database biểu diễn dữ liệu bằng node và edge. Node đại diện thực thể, edge đại diện quan hệ có hướng hoặc không hướng; cả hai có thể mang thuộc tính.

Ví dụ mạng xã hội:

~~~text
(Alice) -[FOLLOWS]-> (Bob)
   |
   +----[LIKES]----> (Post 17)

(Bob) -[WORKS_AT]-> (Company X)
~~~

### 8.1. Ưu điểm

- Quan hệ là thành phần hạng nhất của mô hình.
- Truy vấn nhiều bước theo cạnh tự nhiên.
- Phù hợp với path finding, recommendation và phân tích mạng lưới.
- Có thể biểu diễn quan hệ có thuộc tính và nhiều loại edge.

### 8.2. Hạn chế

- Truy vấn tổng hợp dạng bảng có thể không phải thế mạnh.
- Cần thiết kế index và hướng traversal phù hợp.
- Chi phí phân tán và partition graph có thể phức tạp.
- Không phải graph database nào cũng cung cấp cùng semantics transaction hoặc query language.

### 8.3. Khi nào phù hợp?

- Mạng xã hội và quan hệ theo dõi.
- Fraud detection qua mạng lưới tài khoản/giao dịch.
- Knowledge graph.
- Quản lý phụ thuộc phần mềm.
- Truy vấn đường đi, láng giềng và quan hệ nhiều bước.

Nếu ứng dụng chủ yếu tìm một hồ sơ theo ID và cập nhật vài thuộc tính, graph model có thể không mang lại lợi ích tương xứng.

## 9. Wide-column và mô hình dữ liệu phân tán theo partition

Wide-column store tổ chức dữ liệu theo partition key và các cột hoặc nhóm cột, thường tối ưu cho truy cập phân tán với workload đã xác định.

Ví dụ khái niệm:

~~~text
Partition key: device_id = sensor-42

Rows ordered by event_time:
  10:00:01 -> temperature = 23.1
  10:00:02 -> temperature = 23.2
  10:00:03 -> temperature = 23.4
~~~

### 9.1. Ưu điểm

- Có thể hỗ trợ thông lượng ghi lớn.
- Phân phối dữ liệu theo partition key.
- Tối ưu cho truy vấn đã được thiết kế trước.
- Có thể scale ngang theo kiến trúc của hệ thống.

### 9.2. Hạn chế

- Cần thiết kế bảng theo truy vấn cụ thể.
- Truy vấn tùy ý có thể bị hạn chế.
- Partition key lệch có thể tạo hot partition.
- Quan hệ và transaction nhiều partition có thể có giới hạn.
- Denormalization thường được dùng để phục vụ nhiều access pattern.

Mô hình này phù hợp khi workload lớn và ổn định, đồng thời nhóm phát triển hiểu rõ cách partition, replication và consistency hoạt động.

## 10. Time-series và dữ liệu sự kiện theo thời gian

Time-series database hoặc time-series model tập trung vào dữ liệu có timestamp và thường được ghi liên tục.

Ví dụ:

- Nhiệt độ cảm biến.
- CPU utilization.
- Giá thị trường theo thời gian.
- Số request mỗi phút.
- Trạng thái thiết bị.

Một record thường có:

- Timestamp.
- Measurement hoặc metric.
- Tags/labels để phân nhóm.
- Numeric hoặc structured fields.

### 10.1. Các access pattern phổ biến

- Lấy dữ liệu trong khoảng thời gian.
- Tổng hợp theo phút, giờ hoặc ngày.
- Tính trung bình, min/max hoặc percentile.
- Downsample dữ liệu cũ.
- Phát hiện bất thường theo chuỗi thời gian.

### 10.2. Chiến lược lưu trữ

Time-series system thường hỗ trợ retention policy, compression, partition theo thời gian và aggregate. Dữ liệu chi tiết cũ có thể được downsample hoặc xóa theo chính sách.

Cần phân biệt time-series metrics với event log. Metric thường là phép đo theo chu kỳ hoặc aggregate; event log ghi lại sự kiện có ý nghĩa nghiệp vụ. Chúng có thể có schema và retention khác nhau.

## 11. Columnar và analytical model

Columnar storage lưu dữ liệu theo cột thay vì theo hàng, phù hợp với truy vấn phân tích đọc một số cột trên lượng bản ghi lớn.

Ví dụ một truy vấn doanh thu chỉ cần:

- created_at.
- region.
- total_amount.

Columnar engine có thể đọc các cột liên quan mà không cần tải toàn bộ trường của mỗi record.

### 11.1. Khi nào phù hợp?

- Data warehouse.
- BI và báo cáo.
- Scan dữ liệu lớn.
- Aggregate và group by.
- Workload đọc nhiều, ghi theo batch hoặc stream ingestion.

### 11.2. Không thay thế transactional model

Columnar analytics thường tối ưu cho truy vấn phân tích, không nhất thiết phù hợp làm database giao dịch chính cho các cập nhật nhỏ, thường xuyên và cần constraint liên hàng.

Một kiến trúc phổ biến có operational database làm nguồn chân lý, sau đó đưa dữ liệu qua pipeline vào analytical store. Khi đó cần quản lý độ trễ, lineage và schema giữa hai nơi.

## 12. Bảng so sánh các mô hình

| Mô hình | Cấu trúc chính | Truy vấn mạnh | Điểm cần cân nhắc |
|---|---|---|---|
| Relational | Bảng, hàng, cột, khóa | JOIN, filter, aggregate, transaction | Schema và migration cần quản lý |
| Document | Document lồng nhau | Đọc/ghi aggregate theo key | Duplication, document growth, quan hệ chéo |
| Key-value | Key và value | Lookup theo key | Query và invariant nhiều key hạn chế |
| Graph | Node và edge | Traversal quan hệ nhiều bước | Partition và analytical query có thể khó |
| Wide-column | Partition và column family | Truy vấn theo partition/access pattern | Thiết kế query-first, tránh hot partition |
| Time-series | Timestamp, measurement, tags | Range và time aggregation | Retention, cardinality, downsampling |
| Columnar analytics | Dữ liệu theo cột | Scan, group, aggregate | Không tối ưu cho mọi OLTP update |

Bảng này là định hướng, không phải phân loại tuyệt đối. Nhiều database hiện đại hỗ trợ nhiều kiểu dữ liệu và query capability. Hãy đánh giá tính năng cụ thể, consistency model, transaction boundary và chi phí vận hành của sản phẩm định chọn.

## 13. Kiểu dữ liệu và schema giúp bảo vệ ý nghĩa miền

Chọn mô hình lưu trữ mới chỉ là một phần. Các trường cần có kiểu dữ liệu phản ánh đúng ý nghĩa.

Ví dụ không nên biểu diễn mọi thứ bằng string:

~~~java
class Order {
    String id;
    String status;
    String total;
    String createdAt;
}
~~~

Cách này khiến mã ứng dụng phải tự parse và kiểm tra ở nhiều nơi. Giá trị sai định dạng có thể đi sâu vào hệ thống.

Có thể dùng kiểu rõ hơn:

~~~java
record OrderId(UUID value) {}

enum OrderStatus {
    DRAFT,
    PENDING,
    CONFIRMED,
    CANCELLED
}

record OrderTotal(BigDecimal amount, Currency currency) {}

record Order(
    OrderId id,
    OrderStatus status,
    OrderTotal total,
    Instant createdAt
) {}
~~~

Kiểu dữ liệu thể hiện miền giá trị hợp lệ tốt hơn và giúp compiler phát hiện một số lỗi trước runtime.

### 13.1. Primitive obsession

Primitive obsession xảy ra khi các khái niệm miền khác nhau đều được biểu diễn bằng cùng kiểu nguyên thủy.

Ví dụ:

~~~java
void transfer(String fromAccount, String toAccount, long amount);
~~~

Các tham số đều là String hoặc long, nên có thể truyền nhầm vị trí hoặc đơn vị.

Dùng kiểu riêng giúp diễn đạt hợp đồng:

~~~java
record AccountId(String value) {}
record Money(long minorUnits, Currency currency) {}

void transfer(AccountId from, AccountId to, Money amount);
~~~

Money cần quy ước đơn vị rõ ràng, chẳng hạn minor units theo currency, hoặc dùng BigDecimal với scale và rounding policy được kiểm soát. Không nên dùng float/double cho số tiền cần chính xác thập phân.

### 13.2. Nullability và optionality

Cần phân biệt:

- Trường bắt buộc.
- Trường có thể thiếu.
- Trường có thể tồn tại nhưng mang giá trị null.
- Trường chưa biết vì chưa được tải.
- Trường đã bị xóa.

Các trạng thái này không luôn đồng nghĩa. Trong JSON API, absent và null có thể có semantics khác nhau. Trong SQL, NULL có logic ba giá trị và không tương đương chuỗi rỗng.

Schema nên định nghĩa rõ semantics của từng trường thay vì để consumer tự đoán.

### 13.3. Đơn vị và miền giá trị

Kiểu số không đủ diễn tả mọi quy tắc:

- 10 có thể là giây, phút hoặc byte.
- 100 có thể là phần trăm hay basis points.
- 1.5 có thể là kilogram hoặc meter.
- Một timestamp có thể là UTC instant hay local date-time.

Nên dùng tên trường, kiểu miền và validation để thể hiện đơn vị, miền hợp lệ và timezone semantics.

## 14. Schema-on-write và schema-on-read

Hai cách tiếp cận phổ biến để áp dụng schema.

### 14.1. Schema-on-write

Dữ liệu được kiểm tra theo schema khi ghi vào hệ thống.

~~~text
Incoming data
     |
     v
Validate against schema
     |
  +--+--+
  |     |
Valid  Invalid
  |     |
  v     v
Store  Reject / report error
~~~

Ưu điểm:

- Dữ liệu lưu trữ có cấu trúc được kiểm soát.
- Lỗi phát hiện gần nơi ghi.
- Consumer dễ dự đoán kiểu và trường.
- Constraint có thể bảo vệ tính toàn vẹn.

Chi phí:

- Schema thay đổi cần migration hoặc compatibility plan.
- Dữ liệu bán cấu trúc cần quy tắc mở rộng.
- Nhiều producer phải phối hợp version.

Relational database thường áp dụng schema-on-write mạnh qua kiểu cột và constraint, dù vẫn có thể lưu JSON hoặc dữ liệu bán cấu trúc.

### 14.2. Schema-on-read

Dữ liệu được lưu với ít ràng buộc cấu trúc hơn và được diễn giải hoặc validate khi đọc.

~~~text
Stored raw data
      |
      v
Consumer selects schema / parser
      |
      v
Validate and interpret
      |
      v
Application result
~~~

Ưu điểm:

- Linh hoạt khi ingest dữ liệu đa dạng.
- Có thể lưu dữ liệu thô để phân tích lại.
- Producer không cần đồng bộ schema chặt ở mọi thời điểm.

Chi phí:

- Lỗi có thể xuất hiện muộn khi consumer đọc.
- Mỗi consumer có thể diễn giải khác nhau.
- Dữ liệu bẩn tích lũy lâu dài.
- Truy vấn và phân tích có thể cần xử lý chuẩn hóa lặp lại.

Data lake thường có các vùng raw và curated với mức schema khác nhau. Schema-on-read không có nghĩa bỏ validation; nó chuyển thời điểm và trách nhiệm validation sang consumer hoặc pipeline xử lý.

### 14.3. Kết hợp hai cách

Nhiều hệ thống dùng mô hình lai:

- Ingest dữ liệu thô với kiểm tra tối thiểu.
- Lưu raw record để giữ bằng chứng ban đầu.
- Chuẩn hóa và validate trong pipeline.
- Đưa dữ liệu đã kiểm tra vào vùng curated hoặc operational model.
- Consumer chỉ đọc contract đã được công bố.

Điều này cho phép tiếp nhận dữ liệu linh hoạt mà vẫn có lớp dữ liệu đáng tin cậy cho nghiệp vụ.

## 15. Normalization và denormalization

### 15.1. Normalization

Normalization tổ chức dữ liệu để giảm lặp và tránh bất thường khi insert, update hoặc delete.

Ví dụ nếu lưu tên khách hàng trong mọi dòng đơn hàng, đổi tên khách hàng có thể cần cập nhật nhiều hàng. Nếu chỉ cập nhật một phần, dữ liệu trở nên không nhất quán.

Tách customer và orders giúp quản lý dữ liệu khách hàng ở một nơi, dùng khóa ngoại để liên kết.

Lợi ích:

- Giảm duplication không cần thiết.
- Bảo vệ tính nhất quán.
- Hạn chế update anomaly.
- Dễ quản lý quan hệ và constraint.

Chi phí:

- Truy vấn có thể cần JOIN.
- Một số read pattern cần nhiều lần truy cập.
- Cần thiết kế index và transaction phù hợp.

### 15.2. Denormalization

Denormalization cố ý lặp hoặc biến đổi dữ liệu để phục vụ truy vấn cụ thể.

Ví dụ Order lưu snapshot productName và unitPrice tại thời điểm đặt hàng. Một read model có thể lưu customerDisplayName cùng dữ liệu đơn hàng để hiển thị danh sách nhanh.

Lợi ích:

- Giảm join hoặc fan-out.
- Tối ưu truy vấn thường xuyên.
- Phù hợp với read model hoặc document aggregate.
- Có thể giảm độ trễ đọc.

Chi phí:

- Nhiều bản sao cần đồng bộ.
- Update có thể cần phát event hoặc chạy pipeline.
- Có thể xuất hiện stale data.
- Cần xác định nguồn chân lý và chính sách repair.

Denormalization có chủ đích khác với duplication không kiểm soát. Mỗi bản sao cần có lý do, chủ sở hữu và cách cập nhật.

### 15.3. CQRS và read model

Command Query Responsibility Segregation (CQRS) tách mô hình xử lý lệnh ghi khỏi mô hình phục vụ truy vấn đọc.

~~~text
Command
   |
   v
Write model
   |
   v
Database transaction
   |
   v
Domain event / outbox
   |
   v
Projection
   |
   v
Read model
   |
   v
Query
~~~

Write model bảo vệ invariant và quy tắc nghiệp vụ. Read model được tổ chức theo truy vấn, có thể denormalized.

CQRS không bắt buộc dùng hai database. Có thể dùng hai schema hoặc hai projection trong cùng một hệ thống. Đổi lại, read model có thể cập nhật trễ và cần xử lý replay, duplicate event, projection rebuild.

Chỉ nên áp dụng CQRS khi access pattern hoặc quy mô phức tạp đủ để biện minh cho chi phí vận hành.

## 16. Schema evolution và compatibility

Schema sống lâu hơn một phiên bản ứng dụng. Producer và consumer có thể được deploy ở thời điểm khác nhau, do đó thay đổi schema cần có chiến lược tương thích.

### 16.1. Thay đổi thường có tính tương thích

Tùy contract và consumer:

- Thêm trường optional có default phù hợp thường dễ tương thích.
- Thêm enum value có thể phá consumer dùng exhaustive switch.
- Đổi tên trường thường là breaking change nếu không có giai đoạn chuyển tiếp.
- Xóa trường có thể phá consumer cũ.
- Thu hẹp miền giá trị có thể làm dữ liệu cũ không hợp lệ.
- Đổi kiểu số sang chuỗi hoặc ngược lại thường phá tương thích.

Không có quy tắc tương thích phổ quát cho mọi format. Cần xác định consumer cũ có bỏ qua field lạ không, có yêu cầu mọi field không, và enum được xử lý như thế nào.

### 16.2. Expand-and-contract migration

Một cách triển khai thay đổi an toàn là chia thành nhiều pha:

~~~text
Phase 1: Expand
  Add new column / field
  Keep old representation

Phase 2: Dual compatibility
  Application can read old and new
  Write new representation (possibly both)

Phase 3: Backfill
  Migrate historical data

Phase 4: Switch
  Consumers read new representation

Phase 5: Contract
  Remove old field after all consumers move
~~~

Cách này tránh yêu cầu tất cả instance ứng dụng và consumer đổi cùng một thời điểm.

### 16.3. Versioning API và message schema

Với API hoặc event message, cần xác định chiến lược version:

- Thay đổi additive nếu consumer có thể bỏ qua trường mới.
- Version endpoint hoặc media type khi thay đổi lớn.
- Schema registry và compatibility policy cho event stream.
- Consumer-driven contract test để kiểm tra producer không phá consumer.
- Ghi schema version hoặc event type version khi cần.

Không nên tăng version chỉ để che một thay đổi nhỏ, cũng không nên giả định mọi thay đổi nhỏ đều tương thích.

### 16.4. Migration dữ liệu và migration ứng dụng

Schema migration cần phối hợp với application release:

- Migration có chạy trước hay sau deploy?
- Có thể rollback migration không?
- Dữ liệu mới có được ứng dụng cũ đọc không?
- Backfill có thể chạy theo batch không?
- Index hoặc constraint có gây lock lâu không?
- Có cần deploy code tương thích hai schema trong giai đoạn chuyển tiếp?

Một migration SQL thành công không tự bảo đảm ứng dụng đang chạy tương thích với schema mới.

## 17. Schema contract giữa producer và consumer

Trong hệ thống phân tán, producer và consumer có thể dùng ngôn ngữ, runtime hoặc release cadence khác nhau.

Ví dụ producer gửi event:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 2,
  "eventId": "evt-901",
  "orderId": "ord-1042",
  "total": {
    "amount": "108.00",
    "currency": "USD"
  }
}
~~~

Consumer cần biết:

- Field nào bắt buộc?
- Có thể bỏ qua field không nhận diện không?
- Event có thể xuất hiện lặp không?
- Thứ tự event có được bảo đảm không?
- Decimal được biểu diễn bằng string hay number?
- Timestamp dùng UTC hay timezone nào?
- Version 1 và 2 có cùng semantics không?

### 17.1. Contract test

Contract test có thể xác minh:

- Producer phát đúng schema.
- Consumer chấp nhận message hợp lệ.
- Consumer xử lý field optional hoặc field mới.
- Giá trị sai kiểu bị từ chối hoặc đưa vào dead-letter path.
- Version cũ vẫn được hỗ trợ trong thời gian chuyển tiếp.

Contract test không thay thế integration test nhưng giúp phát hiện incompatibility trước khi hai dịch vụ được triển khai độc lập.

### 17.2. Schema registry

Một schema registry có thể quản lý schema version cho Avro, Protobuf, JSON Schema hoặc format khác. Registry có thể áp dụng compatibility rule như backward, forward hoặc full compatibility.

Cần hiểu cách định nghĩa của từng registry:

- Backward compatibility thường hỏi consumer mới có đọc dữ liệu cũ không.
- Forward compatibility thường hỏi consumer cũ có đọc dữ liệu mới không.
- Full compatibility yêu cầu cả hai hướng trong phạm vi quy tắc của registry.

Tên gọi và chi tiết kiểm tra phụ thuộc công cụ. Không nên giả định registry kiểm tra được mọi invariant nghiệp vụ.

## 18. Kiểu dữ liệu có thể diễn đạt lựa chọn hợp lệ

Một schema hoặc type system tốt giúp giảm trạng thái không hợp lệ.

Ví dụ mô hình thanh toán bằng nhiều Boolean:

~~~java
class Payment {
    boolean pending;
    boolean approved;
    boolean rejected;
    boolean refunded;
}
~~~

Có thể tạo tổ hợp vô nghĩa như approved và rejected cùng true.

Dùng enum hoặc algebraic data type làm trạng thái rõ hơn:

~~~java
enum PaymentStatus {
    PENDING,
    APPROVED,
    REJECTED,
    REFUNDED
}
~~~

Nếu mỗi trạng thái mang dữ liệu khác nhau, có thể dùng sealed interface:

~~~java
sealed interface PaymentState
    permits Pending, Approved, Rejected, Refunded {}

record Pending(Instant createdAt) implements PaymentState {}
record Approved(String authorizationId) implements PaymentState {}
record Rejected(String reason) implements PaymentState {}
record Refunded(String refundId, Money amount) implements PaymentState {}
~~~

Kiểu này làm rõ dữ liệu nào cần có ở mỗi trạng thái. Nó không thay thế validation tại boundary vì dữ liệu deserialize từ JSON, database hoặc message vẫn có thể sai.

### 18.1. Sum type và product type

- Product type kết hợp nhiều thành phần: ví dụ Address gồm street, city, postalCode.
- Sum type biểu diễn một trong nhiều biến thể: ví dụ PaymentState là Pending hoặc Approved hoặc Rejected.

Các ngôn ngữ khác nhau biểu diễn hai ý tưởng này bằng record, struct, tuple, union, sealed class hoặc tagged union.

Chọn kiểu theo miền giá trị thực tế giúp compiler và validator loại bỏ nhiều tổ hợp sai.

## 19. Định nghĩa constraint ở đúng nơi

Một invariant có thể được bảo vệ ở nhiều lớp, nhưng mỗi lớp có phạm vi khác nhau.

Ví dụ số lượng dòng hàng phải lớn hơn 0:

- Type/domain constructor kiểm tra đầu vào trong ứng dụng.
- API schema kiểm tra request trước khi gọi nghiệp vụ.
- Database CHECK constraint bảo vệ dữ liệu bất kể writer nào.
- Consumer validation kiểm tra message đến từ dịch vụ khác.

Nên đặt bảo vệ ở nơi có thể bảo đảm invariant trước mọi đường ghi quan trọng.

Không nên chỉ dựa vào frontend validation vì request có thể đến từ client khác hoặc bị sửa. Cũng không nên dồn mọi quy tắc vào database nếu ứng dụng cần thông báo lỗi miền rõ ràng và kiểm soát hành vi trước khi ghi.

### 19.1. Constraint ở database

Ví dụ:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

CHECK bảo vệ quantity không âm cho các thao tác ghi mà database thực hiện. Nhưng một invariant liên quan tổng nhiều hàng có thể không được bảo vệ bằng CHECK đơn giản; cần transaction, trigger, unique constraint hoặc concurrency control phù hợp.

### 19.2. Validation ở boundary

Dữ liệu từ bên ngoài cần được parse và validate trước khi đưa vào domain model:

~~~text
External payload
      |
      v
Parse syntax
      |
      v
Validate schema and types
      |
      v
Validate domain invariants
      |
      v
Create domain object
      |
      v
Execute business operation
~~~

Phân biệt lỗi cú pháp, lỗi schema và lỗi nghiệp vụ giúp trả thông báo chính xác và tránh dữ liệu sai đi sâu vào hệ thống.

## 20. Polyglot persistence và cái giá của nhiều mô hình

Một hệ thống có thể dùng nhiều mô hình lưu trữ:

- Relational database cho giao dịch chính.
- Key-value store cho cache/session.
- Search index cho tìm kiếm văn bản.
- Graph database cho quan hệ nhiều bước.
- Columnar warehouse cho analytics.

Đây là polyglot persistence. Nó cho phép mỗi workload dùng mô hình phù hợp, nhưng tăng chi phí:

- Nhiều hệ thống cần vận hành và backup.
- Dữ liệu phải đồng bộ.
- Cần xử lý eventual consistency.
- Có nhiều schema và migration.
- Debug một nghiệp vụ xuyên nhiều store khó hơn.
- Cần xác định nguồn chân lý cho từng loại dữ liệu.

Chỉ thêm một database khi có lợi ích cụ thể và đo được. Một relational database với index, materialized view hoặc partitioning phù hợp có thể đáp ứng tốt hơn một kiến trúc nhiều store quá sớm.

### 20.1. Nguồn chân lý và dữ liệu dẫn xuất

Với mỗi dữ liệu, hãy xác định:

- Store nào là nguồn chân lý?
- Bản sao nào chỉ phục vụ đọc?
- Cách đồng bộ là synchronous hay asynchronous?
- Khi bản sao lệch, làm sao phát hiện và rebuild?
- Consumer có chấp nhận stale data không?

Search index và analytics warehouse thường là dữ liệu dẫn xuất. Chúng có thể được xây lại từ nguồn hoặc event log nếu pipeline và retention được thiết kế đầy đủ.

## 21. Bảo mật và quyền riêng tư trong mô hình dữ liệu

Schema không chỉ mô tả cấu trúc; nó cũng ảnh hưởng cách dữ liệu nhạy cảm được thu thập, lưu và truy cập.

Khi thiết kế, cần xác định:

- Trường nào là PII hoặc dữ liệu nhạy cảm?
- Có thực sự cần lưu trường đó không?
- Ai được đọc hoặc cập nhật?
- Có cần mã hóa ở trạng thái lưu trữ và truyền tải không?
- Thời gian retention là bao lâu?
- Yêu cầu xóa dữ liệu ảnh hưởng đến bản sao, cache, search index và backup thế nào?
- Log hoặc event có vô tình chứa dữ liệu nhạy cảm không?

Không nên đưa secret, password dạng rõ hoặc thông tin thanh toán nhạy cảm vào schema sự kiện nếu consumer không cần. Schema cần phản ánh nguyên tắc tối thiểu hóa dữ liệu.

## 22. Kiểm thử mô hình dữ liệu và schema

Kiểm thử không chỉ xác nhận ứng dụng có thể serialize hoặc lưu một object. Nó cần xác minh schema bảo vệ được contract và workload.

### 22.1. Domain model test

Kiểm tra:

- Entity identity ổn định.
- Value object không thể tạo với giá trị ngoài miền.
- Aggregate giữ invariant.
- State transition hợp lệ.
- Equality và ordering theo semantics miền.

### 22.2. Schema validation test

Tạo các payload:

- Hợp lệ tối thiểu.
- Thiếu field bắt buộc.
- Sai kiểu.
- Null ở trường không nullable.
- Enum không nhận diện.
- Giá trị ngoài miền.
- Field mới hoặc field lạ.
- Phiên bản schema cũ.

Xác minh kết quả parse, validation và thông báo lỗi.

### 22.3. Migration test

Chạy migration trên:

- Database rỗng.
- Bản snapshot gần dữ liệu thật.
- Dữ liệu có giá trị null hoặc edge case.
- Phiên bản schema cũ.
- Khối lượng đủ lớn để phát hiện migration chậm hoặc lock kéo dài.

Xác minh cả upgrade và khả năng rollback nếu chính sách hỗ trợ rollback.

### 22.4. Query workload test

Dùng truy vấn thực tế và dữ liệu có phân bố gần production:

- Kiểm tra index usage.
- Đo latency và rows scanned.
- Kiểm tra query plan.
- Kiểm tra hot key hoặc hot partition.
- Đo chi phí join, aggregation và document size.
- Kiểm tra transaction contention.

Không chọn mô hình chỉ dựa trên microbenchmark tổng quát. Workload và phân bố dữ liệu của ứng dụng mới là cơ sở đánh giá.

### 22.5. Compatibility test

Kiểm thử producer và consumer ở các version khác nhau:

- Producer mới với consumer cũ.
- Producer cũ với consumer mới.
- Event replay từ dữ liệu lịch sử.
- Field optional được thêm.
- Enum hoặc tagged union có biến thể mới.
- Consumer bỏ qua hoặc xử lý field chưa biết theo contract.

## 23. Quy trình chọn mô hình dữ liệu

Khi bắt đầu một miền nghiệp vụ mới, hãy đi theo các bước:

1. **Mô tả khái niệm miền**: entity, value object, relation, event và invariant.
2. **Xác định ranh giới nhất quán**: thao tác nào phải commit cùng nhau?
3. **Liệt kê access pattern**: query nào thường xuyên, query nào quan trọng về độ trễ?
4. **Liệt kê write pattern**: cập nhật, append, batch hay stream?
5. **Đánh giá quan hệ**: cần JOIN, nested aggregate, traversal hay lookup theo key?
6. **Chọn mô hình ứng viên**: relational, document, key-value, graph, wide-column, time-series hoặc analytical.
7. **Định nghĩa type và schema**: kiểu, nullability, constraint, version và serialization format.
8. **Quyết định normalization**: xác định nguồn chân lý và duplication có chủ đích.
9. **Thiết kế schema evolution**: expand-and-contract, compatibility và migration.
10. **Xác định boundary validation**: parse, schema validation và domain invariant.
11. **Đánh giá consistency**: transaction, replica, cache và read model.
12. **Kiểm thử workload**: query plan, concurrency, migration và compatibility.
13. **Đánh giá vận hành**: backup, restore, observability, retention và quyền truy cập.
14. **Chỉ bổ sung storage khác khi có lý do**: đo lợi ích và tính cả chi phí đồng bộ.

## Kết luận

Chọn mô hình dữ liệu phù hợp bắt đầu từ ý nghĩa của miền nghiệp vụ, invariant và access pattern. Relational model mạnh về quan hệ, constraint và transaction; document model phù hợp với aggregate lồng nhau; key-value tối ưu lookup theo key; graph làm nổi bật quan hệ nhiều bước; wide-column và time-series phục vụ workload phân tán hoặc theo thời gian; columnar phù hợp phân tích dữ liệu lớn.

Schema và type system biến mô hình thành hợp đồng có thể kiểm tra. Chúng xác định cấu trúc, kiểu, nullability, miền giá trị và quan hệ giữa các thành phần. Normalization giảm duplication không cần thiết; denormalization có chủ đích tối ưu read model nhưng cần nguồn chân lý và cơ chế đồng bộ. Schema evolution phải tính đến producer, consumer và dữ liệu lịch sử đang tồn tại.

Không có mô hình nào tốt nhất trong mọi trường hợp. Hãy chọn từ các truy vấn, mẫu ghi, invariant, consistency và chi phí vận hành thực tế; sau đó kiểm thử schema, migration và workload. Một mô hình dữ liệu tốt giúp mô tả đúng miền bài toán, bảo vệ trạng thái hợp lệ và cho phép hệ thống tiến hóa mà không làm các consumer mất khả năng hiểu dữ liệu.
