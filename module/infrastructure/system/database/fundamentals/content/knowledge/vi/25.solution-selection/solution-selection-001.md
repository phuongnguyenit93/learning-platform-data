# Xác định yêu cầu từ hình dạng dữ liệu và quan hệ nghiệp vụ

> **Chương:** Lựa chọn giải pháp  
> **Phạm vi:** DATABASE_FUNDAMENTALS — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Bắt đầu từ nghiệp vụ trước khi chọn database

Khi xây dựng hệ thống mới, câu hỏi thường xuất hiện sớm là nên dùng PostgreSQL, MySQL, MongoDB, Redis, Elasticsearch hay một nền tảng dữ liệu khác. Nếu trả lời câu hỏi đó trước khi hiểu dữ liệu và cách hệ thống sử dụng dữ liệu, nhóm phát triển dễ chọn công nghệ theo thói quen hoặc xu hướng.

Một ứng dụng bán hàng có thể lưu khách hàng, sản phẩm, đơn hàng, dòng hàng, thanh toán, vận chuyển, lịch sử trạng thái và dữ liệu báo cáo. Các dữ liệu này có hình dạng và quan hệ khác nhau:

- Một đơn hàng có nhiều dòng hàng.
- Một sản phẩm có thể xuất hiện trong nhiều đơn hàng.
- Một đơn có thể được thanh toán nhiều lần hoặc hoàn tiền một phần.
- Một khách hàng có thể có nhiều địa chỉ, nhưng địa chỉ dùng tại thời điểm đặt hàng cần được lưu thành snapshot.
- Một giao dịch thanh toán phải được ghi nhận chính xác, tránh thu tiền hai lần khi webhook được gửi lại.
- Tìm kiếm sản phẩm cần truy vấn văn bản, xếp hạng và lọc theo thuộc tính.
- Báo cáo doanh thu cần tổng hợp lượng dữ liệu lớn theo ngày, cửa hàng và loại sản phẩm.
- Ảnh sản phẩm là dữ liệu nhị phân lớn, có vòng đời và cách truy cập khác với dòng đơn hàng.

Không có một kiểu lưu trữ đơn giản nào tự động tối ưu mọi nhu cầu trên. Việc lựa chọn cần dựa trên các câu hỏi:

1. Hệ thống cần lưu những thực thể và sự kiện nào?
2. Dữ liệu có cấu trúc ổn định, bán cấu trúc hay phi cấu trúc?
3. Các thực thể liên hệ với nhau theo cardinality và quy tắc nào?
4. Ứng dụng đọc, ghi, lọc, join, tìm kiếm và tổng hợp dữ liệu ra sao?
5. Những bất biến nghiệp vụ nào phải được bảo vệ trong một giao dịch?
6. Dữ liệu tăng trưởng, thay đổi schema, lưu trữ và xóa theo vòng đời nào?
7. Hệ thống cần mức độ sẵn sàng, độ trễ, khả năng phục hồi và bảo mật nào?

**Nguyên tắc chính:** mô tả yêu cầu dữ liệu và quan hệ nghiệp vụ trước; sau đó đánh giá mô hình lưu trữ và sản phẩm phù hợp với workload.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thu thập yêu cầu dữ liệu từ quy trình, người dùng và quy tắc nghiệp vụ.
2. Nhận diện các dạng dữ liệu: quan hệ, tài liệu, key-value, đồ thị, chuỗi thời gian, sự kiện và tệp.
3. Xác định thực thể, thuộc tính, định danh và quan hệ giữa các thực thể.
4. Mô tả cardinality, optionality, ownership và vòng đời của quan hệ.
5. Chuyển yêu cầu thành access patterns và workload có thể kiểm chứng.
6. Xác định yêu cầu về transaction, consistency, concurrency và idempotency.
7. Đánh giá quy mô, tăng trưởng, retention, latency, availability và recovery.
8. So sánh relational, document, key-value, wide-column, graph, search, time-series và object storage.
9. Chọn một hoặc nhiều mô hình lưu trữ có ranh giới và source of truth rõ ràng.
10. Ghi nhận quyết định, giả định, trade-off và điều kiện cần xem xét lại.

## 2. Thu thập yêu cầu từ quy trình nghiệp vụ

Yêu cầu dữ liệu thường nằm rải rác trong quy trình làm việc, biểu mẫu, API, báo cáo, quy định và trao đổi với người dùng. Một tên trường trong giao diện chưa đủ để xác định mô hình dữ liệu.

Ví dụ, biểu mẫu có trường customer_name chưa cho biết:
- Đây là tên cá nhân hay tên tổ chức?
- Có cần lưu tên pháp lý và tên hiển thị riêng không?
- Tên có thay đổi theo thời gian không?
- Có cần lưu tên tại thời điểm phát hành hóa đơn không?
- Có cho phép thiếu tên không?
- Có cần tìm kiếm không phân biệt dấu/hoa thường không?

### 2.1. Xác định vai trò và quyết định của người dùng

Với mỗi quy trình, xác định:
- Ai tạo dữ liệu?
- Ai xem hoặc cập nhật?
- Ai phê duyệt?
- Ai chịu trách nhiệm khi dữ liệu sai?
- Dữ liệu được dùng cho quyết định nào?
- Hệ thống bên ngoài nào gửi hoặc nhận dữ liệu?

Một trường hợp sử dụng cần nêu rõ actor, hành động, điều kiện trước, kết quả và ngoại lệ. Ví dụ “nhân viên tạo đơn” cần làm rõ liệu đơn được lưu ở trạng thái nháp, khi nào giữ tồn kho, khi nào tạo payment intent và khi nào được xem là đã xác nhận.

### 2.2. Đặt câu hỏi theo vòng đời dữ liệu

| Giai đoạn | Câu hỏi cần hỏi |
|---|---|
| Tạo | Ai tạo? Tạo bằng tay, API, import hay event? |
| Kiểm tra | Giá trị hợp lệ theo danh mục, miền và quy tắc nào? |
| Liên kết | Bản ghi tham chiếu đến thực thể nào? |
| Sử dụng | Màn hình, API, báo cáo hoặc job nào đọc dữ liệu? |
| Cập nhật | Ai được sửa? Có cần lịch sử thay đổi không? |
| Chia sẻ | Dữ liệu được gửi sang hệ thống nào? |
| Lưu trữ | Bao lâu còn cần truy cập thường xuyên? |
| Xóa | Khi nào được xóa, ẩn danh hoặc giữ theo nghĩa vụ? |

### 2.3. Thu thập ví dụ dữ liệu thực tế

Hãy yêu cầu các ví dụ đại diện:
- Bản ghi thông thường.
- Bản ghi có nhiều quan hệ.
- Bản ghi thiếu trường tùy chọn.
- Bản ghi ở trạng thái ngoại lệ.
- Bản ghi lớn nhất hoặc có nhiều phần tử nhất.
- Bản ghi cũ theo schema trước đây.
- Dữ liệu đến từ tích hợp bên ngoài.

Ví dụ thực tế thường bộc lộ các trường hợp mà mô tả yêu cầu bỏ sót. Khi dùng dữ liệu thật để phân tích, phải tuân thủ quyền truy cập, masking và chính sách bảo vệ thông tin.

### 2.4. Tách yêu cầu đã xác nhận khỏi giả định

Dùng bảng theo dõi:

| Nội dung | Loại | Bằng chứng | Cách xác minh |
|---|---|---|---|
| Một đơn có nhiều dòng hàng | Đã xác nhận | Quy trình bán hàng | Kiểm tra schema và API |
| Một khách có nhiều địa chỉ | Giả định | Màn hình hiện tại chỉ có một địa chỉ | Phỏng vấn nghiệp vụ |
| Thanh toán có thể capture nhiều lần | Cần xác minh | Tài liệu provider | Kiểm tra API provider và luồng refund |
| Ảnh lưu riêng khỏi database | Giả định thiết kế | Kích thước file dự kiến | So sánh phương án lưu trữ |

Không biến giả định thành constraint hoặc kiến trúc khó thay đổi trước khi có bằng chứng.

## 3. Phân biệt yêu cầu nghiệp vụ và yêu cầu kỹ thuật

Yêu cầu nghiệp vụ nói hệ thống phải bảo đảm điều gì. Yêu cầu kỹ thuật mô tả đặc tính vận hành cần đạt để thực hiện điều đó.

Ví dụ:

| Yêu cầu nghiệp vụ | Yêu cầu dữ liệu/kỹ thuật suy ra |
|---|---|
| Không thu tiền hai lần cho cùng yêu cầu thanh toán | Idempotency key, unique constraint, transaction và xử lý retry |
| Mỗi đơn phải giữ giá tại thời điểm đặt | Lưu snapshot giá và tiền tệ trong order item |
| Người dùng chỉ xem dữ liệu thuộc tổ chức của mình | Tenant boundary, authorization và có thể row-level security |
| Báo cáo ngày phải tái lập được | Lưu kỳ, timezone, dữ liệu nguồn và phiên bản quy tắc |
| Có thể khôi phục sau sự cố | Backup, restore test, RPO/RTO và log phục hồi |
| Tra cứu lịch sử thay đổi | Audit/event history và retention |

Một yêu cầu như “màn hình mở dưới một giây” cần được làm rõ:
- Đo ở percentile nào (p95, p99)?
- Với bao nhiêu người dùng đồng thời?
- Dữ liệu ở quy mô nào?
- Tính cả thời gian mạng hay chỉ thời gian query?
- Cache có được phép trả dữ liệu cũ không?

Yêu cầu không đo được sẽ khó dùng để so sánh phương án.

## 4. Nhận diện hình dạng dữ liệu

Hình dạng dữ liệu là cách dữ liệu được cấu trúc và liên kết. Một hệ thống có thể chứa nhiều dạng cùng lúc.

### 4.1. Dữ liệu dạng bảng (tabular/relational)

Dữ liệu được tổ chức thành hàng và cột, mỗi hàng là một bản ghi có định nghĩa tương đối rõ. Ví dụ khách hàng, đơn hàng, sản phẩm, thanh toán.

Đặc điểm thường gặp:
- Thuộc tính có kiểu dữ liệu.
- Khóa chính nhận diện bản ghi.
- Khóa ngoại biểu diễn quan hệ.
- Constraint bảo vệ tính hợp lệ.
- Có nhu cầu join và transaction giữa nhiều bảng.

Dạng này phù hợp khi các quan hệ và bất biến nghiệp vụ quan trọng, ví dụ một payment không được ghi nhận hai lần.

### 4.2. Dữ liệu tài liệu (document)

Một bản ghi thường là một document JSON/BSON có các thuộc tính lồng nhau. Ví dụ cấu hình giao diện, hồ sơ sản phẩm có thuộc tính biến đổi hoặc snapshot của một đối tượng.

~~~json
{
  "productId": "P-100",
  "name": "Bàn làm việc",
  "attributes": {
    "material": "wood",
    "widthCm": 120,
    "color": "natural"
  },
  "variants": [
    {"sku": "P-100-N", "color": "natural"},
    {"sku": "P-100-B", "color": "black"}
  ]
}
~~~

Document có thể thuận tiện khi một nhóm dữ liệu thường được đọc và ghi cùng nhau, cấu trúc có biến thể và ranh giới aggregate rõ. Nhưng lồng nhiều dữ liệu không có nghĩa mọi quan hệ đều nên nhúng.

### 4.3. Key-value

Mỗi khóa ánh xạ đến một giá trị. Mô hình phù hợp với tra cứu trực tiếp theo key, ví dụ session, cache, feature flag hoặc idempotency marker.

~~~text
session:8f3a -> serialized session value
feature:checkout:v2 -> true
idempotency:payment:req-123 -> completed
~~~

Key-value thường không thuận tiện cho truy vấn join tùy ý hoặc tìm kiếm theo nhiều thuộc tính nếu hệ thống không cung cấp index/query tương ứng.

### 4.4. Wide-column/column-family

Dữ liệu được tổ chức theo row key và nhóm cột, thường phục vụ workload phân tán với truy vấn đã biết trước, lượng ghi lớn hoặc truy cập theo partition key. Mô hình này cần thiết kế partition key và clustering theo access pattern; chọn key kém có thể tạo hotspot hoặc phân phối dữ liệu mất cân bằng.

### 4.5. Graph

Graph biểu diễn node và edge. Node đại diện thực thể; edge đại diện quan hệ có thể mang thuộc tính.

Ví dụ:
- Người dùng THEO_DÕI người dùng khác.
- Tài khoản THUỘC_VỀ tổ chức.
- Sản phẩm TƯƠNG_TỰ sản phẩm khác.
- Tài liệu THAM_CHIẾU tài liệu khác.

Graph hữu ích khi truy vấn nhiều bước quan hệ là trung tâm, ví dụ tìm đường kết nối hoặc gợi ý dựa trên mạng liên kết.

### 4.6. Time-series và event data

Time-series gồm các điểm đo gắn với thời gian: nhiệt độ, CPU usage, số lượt truy cập, số dư theo thời điểm.

Event data ghi lại sự kiện đã xảy ra: đơn được tạo, payment được capture, hàng được xuất. Event có thể bất biến và được dùng để tái dựng trạng thái hoặc audit.

Không phải mọi bảng có cột timestamp đều là time-series database requirement. Hãy xem xét tốc độ ghi, truy vấn theo time range, retention, downsampling và aggregation.

### 4.7. Dữ liệu phi cấu trúc và object

Ảnh, video, PDF, âm thanh và file đính kèm thường được lưu trong object/file storage. Database giữ metadata, quyền truy cập, checksum, phiên bản và tham chiếu đến object.

Ví dụ metadata:

~~~sql
CREATE TABLE attachments (
    attachment_id UUID PRIMARY KEY,
    owner_type TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    object_key TEXT NOT NULL UNIQUE,
    content_type TEXT NOT NULL,
    byte_size BIGINT NOT NULL,
    checksum TEXT NOT NULL,
    uploaded_at TIMESTAMPTZ NOT NULL
);
~~~

Cần bảo đảm object và metadata không bị lệch vòng đời; quy trình upload/delete nên xử lý retry, orphan object và quyền truy cập.

### 4.8. Dữ liệu phân tích

Data warehouse/lakehouse thường lưu fact, dimension, snapshot hoặc event đã chuẩn bị cho phân tích. Workload thiên về scan, aggregate, lịch sử và đọc nhiều hơn giao dịch cập nhật từng bản ghi.

Không nên mặc định database phục vụ ứng dụng giao dịch cũng là nơi tối ưu cho báo cáo nặng.

## 5. Xác định thực thể và định danh

Thực thể (entity) là đối tượng nghiệp vụ cần nhận diện và quản lý qua thời gian. Ví dụ Customer, Order, Product, Payment, Shipment, Account, Course hoặc Enrollment.

### 5.1. Phân biệt entity với attribute

Một thuộc tính thường mô tả một thực thể; một entity có danh tính và vòng đời riêng.

Ví dụ:
- customer.email có thể là thuộc tính nếu hệ thống chỉ cần một email.
- Nếu một khách có nhiều email, mỗi email có trạng thái xác minh, thời điểm hiệu lực và mục đích riêng, có thể cần entity CustomerEmail.
- order.status có thể là trạng thái hiện tại.
- Nếu cần biết mọi lần chuyển trạng thái, cần mô hình OrderStatusHistory hoặc event.

Quyết định tách entity phụ thuộc quy tắc nghiệp vụ, không chỉ số lượng cột.

### 5.2. Định danh ổn định

Một entity thường cần khóa:
- Surrogate key do hệ thống tạo.
- Natural/business key từ nghiệp vụ.
- External identifier từ hệ thống khác.

Không dùng email hoặc số điện thoại làm primary key chỉ vì chúng có vẻ duy nhất hôm nay. Chúng có thể thay đổi, được tái cấp hoặc có thể dùng chung.

Nếu cần liên kết nhiều hệ thống, lưu source system và external ID với unique constraint theo đúng phạm vi.

### 5.3. Entity yếu và entity phụ thuộc

Một OrderItem thường không có ý nghĩa tồn tại độc lập nếu không thuộc một order. Có thể dùng khóa ghép (order_id, line_number) hoặc surrogate key kèm FK và constraint.

Nếu entity con có thể được giữ sau khi entity cha bị xóa, phải định nghĩa rõ hành vi lifecycle và retention.

## 6. Mô tả quan hệ nghiệp vụ bằng cardinality

Cardinality cho biết một thực thể có thể liên kết với bao nhiêu thực thể ở phía kia. Optionality cho biết quan hệ có bắt buộc hay không.

### 6.1. Một-một (1:1)

Ví dụ một tài khoản có tối đa một hồ sơ mở rộng. Có thể dùng:
- FK có UNIQUE ở bảng phụ.
- Gộp vào một bảng nếu vòng đời và quyền truy cập giống nhau.
- Tách bảng nếu dữ liệu nhạy cảm, tùy chọn hoặc có lifecycle riêng.

1:1 không tự động có nghĩa phải tách thành hai bảng.

### 6.2. Một-nhiều (1:N)

Ví dụ một khách hàng có nhiều đơn hàng; mỗi đơn hàng thuộc một khách hàng.

Relational mapping thường đặt FK ở phía nhiều:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL
);
~~~

FK bảo đảm order tham chiếu customer tồn tại theo constraint. NOT NULL làm quan hệ bắt buộc; nếu bỏ NOT NULL, order có thể chưa gắn customer.

### 6.3. Nhiều-nhiều (M:N)

Ví dụ sản phẩm có nhiều category và một category có nhiều sản phẩm. Trong mô hình quan hệ, dùng bảng nối:

~~~sql
CREATE TABLE product_categories (
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    category_id BIGINT NOT NULL REFERENCES categories(category_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id, category_id)
);
~~~

Nếu quan hệ có thuộc tính như vai trò, thứ tự, thời gian hiệu lực hoặc người gán, bảng nối trở thành một thực thể nghiệp vụ có ý nghĩa riêng.

### 6.4. Quan hệ đệ quy (self-reference)

Ví dụ nhân viên có quản lý là một nhân viên khác, hoặc category có category cha:

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    parent_category_id BIGINT REFERENCES categories(category_id),
    category_name TEXT NOT NULL
);
~~~

Cần quy định cách ngăn chu trình nếu nghiệp vụ không cho phép category làm tổ tiên của chính nó.

### 6.5. Optionality và giới hạn tối thiểu/tối đa

Không chỉ hỏi “một hay nhiều”, hãy hỏi:
- Có thể bằng 0 không?
- Có bắt buộc đúng một không?
- Có tối đa N không?
- Có thể thay đổi theo thời gian không?
- Có cần lịch sử quan hệ không?

Ví dụ một đơn nháp có thể chưa có payment; đơn đã xác nhận có thể cần ít nhất một payment attempt. Constraint có thể không diễn đạt được mọi quy tắc nhiều bảng; phần còn lại cần transaction và logic nghiệp vụ.

## 7. Quan hệ sở hữu, tham chiếu và snapshot

Cardinality chưa mô tả hết ý nghĩa. Cần xác định entity nào sở hữu dữ liệu và quan hệ nào chỉ là tham chiếu.

### 7.1. Composition/ownership

Nếu dòng hàng chỉ tồn tại như một phần của đơn, xóa hoặc hủy đơn có thể ảnh hưởng lifecycle của dòng hàng. Tuy nhiên, trong hệ thống tài chính, có thể phải giữ đơn và dòng hàng như hồ sơ lịch sử thay vì xóa.

### 7.2. Association/reference

Một order tham chiếu product catalog, nhưng tên sản phẩm và giá tại thời điểm đặt cần được giữ lại. Nếu chỉ join tới bảng product hiện tại, lịch sử hóa đơn có thể thay đổi khi tên/giá catalog được sửa.

Giải pháp thường là:
- Giữ FK tới product để biết sản phẩm gốc.
- Lưu snapshot tên, SKU, đơn giá và thuế trong order item.
- Quy định snapshot bất biến sau khi đơn được xác nhận, trừ adjustment có audit.

### 7.3. Temporal relationship

Quan hệ có thể thay đổi theo thời gian: nhân viên thuộc phòng ban nào, khách hàng có địa chỉ nào, tài khoản thuộc tenant nào.

Có thể cần valid_from, valid_to, recorded_at hoặc lịch sử event. Phân biệt:
- **Valid time:** thời gian thông tin đúng trong nghiệp vụ.
- **Transaction/record time:** thời gian hệ thống ghi nhận thông tin.

Nếu chỉ ghi đè giá trị hiện tại, không thể trả lời câu hỏi lịch sử như “khách hàng thuộc chi nhánh nào vào ngày ký hợp đồng?”.

## 8. Từ mô hình dữ liệu đến access pattern

Access pattern mô tả ứng dụng thực sự đọc và ghi dữ liệu. Đây là cầu nối giữa nghiệp vụ và lựa chọn công nghệ.

Với mỗi use case, ghi:
- Query/filter theo trường nào?
- Có cần join quan hệ không?
- Số hàng dự kiến trả về?
- Có sort/pagination không?
- Có aggregate không?
- Đọc một bản ghi hay truy vấn nhiều bước?
- Độ mới dữ liệu cần đến mức nào?
- Tần suất và mức đồng thời?
- Đường ghi có cần transaction nhiều thực thể không?

### 8.1. Ma trận access pattern

| Use case | Read/write | Truy vấn chính | Yêu cầu đáng chú ý |
|---|---|---|---|
| Mở trang chi tiết đơn | Read | Order + items + payment summary | Join theo ID, dữ liệu nhất quán |
| Tìm sản phẩm | Read | Text, category, price range, facets | Search/ranking |
| Cập nhật tồn kho | Write | Product/location stock | Atomic update, chống oversell |
| Ghi payment event | Write | Provider event ID | Idempotency, uniqueness |
| Xem lịch sử trạng thái | Read | Events theo order/time | Ordering, retention |
| Báo cáo doanh thu | Read/aggregate | Group theo ngày, cửa hàng, currency | Scan và aggregation lớn |
| Tải ảnh sản phẩm | Read | Object key | Throughput, CDN/cache |

### 8.2. Workload không chỉ là số lượng request

Một hệ thống 100 request/giây có thể dễ vận hành nếu mỗi request đọc một hàng theo primary key; hệ thống 10 request/giây có thể nặng nếu mỗi request scan hàng triệu dòng và join nhiều bảng.

Cần đo:
- Read/write ratio.
- Rows/documents mỗi thao tác.
- Kích thước payload.
- Query selectivity.
- Tần suất update cùng một key.
- Peak traffic và burst.
- Số connection đồng thời.
- Tỷ lệ retry.
- Kích thước index và cache working set.

### 8.3. Query pattern cần được ưu tiên sớm

Một mô hình đẹp trên sơ đồ có thể không phục vụ được query quan trọng nếu thiếu index hoặc phải thực hiện nhiều round-trip. Ngược lại, tối ưu một query bằng cách duplicate dữ liệu có thể làm tăng chi phí cập nhật.

Liệt kê top use cases và ước lượng chi phí trước khi quyết định embed, reference, denormalize hoặc tách store.

## 9. Xác định bất biến nghiệp vụ và ranh giới transaction

Một bất biến là điều kiện phải luôn đúng theo nghiệp vụ. Ví dụ:
- Không có hai payment record cùng provider transaction key.
- Số lượng tồn kho không được âm.
- Tổng các allocation không vượt số lượng được phép phân bổ.
- Một order chỉ được chuyển từ trạng thái hợp lệ sang trạng thái kế tiếp.
- Tổng tiền được ghi nhận phải theo cùng currency và quy tắc tính.

### 9.1. Gom các thay đổi cần nguyên tử

Nếu tạo order cần đồng thời:
1. Tạo order.
2. Tạo order items.
3. Ghi nhận reservation tồn kho.
4. Ghi outbox event.

Hãy xác định bước nào phải commit cùng nhau trong một transaction. Một relational DBMS có transaction nhiều bảng là lựa chọn tự nhiên khi những bất biến này cần được bảo vệ tại cùng nơi.

### 9.2. Eventual consistency có thể chấp nhận ở đâu?

Sau khi order commit:
- Search index có thể cập nhật chậm vài giây.
- Dashboard analytics có thể trễ vài phút.
- Cache có thể được invalidated bất đồng bộ.

Nhưng:
- Không nên trả “đã thanh toán” nếu payment chưa được xác nhận theo quy tắc.
- Không nên bán vượt tồn kho nếu nghiệp vụ yêu cầu reservation chính xác.
- Không nên tạo bút toán tài chính trùng do event retry.

Hãy phân loại dữ liệu theo mức consistency cần thiết thay vì tuyên bố toàn hệ thống phải strongly consistent hoặc eventual.

### 9.3. Idempotency và retry

Mạng có thể timeout sau khi server đã commit. Client retry cùng yêu cầu. Cần idempotency key hoặc unique business key để không tạo đơn/thanh toán lần hai.

Đây là yêu cầu nghiệp vụ và tích hợp; nó không tự được giải quyết chỉ bằng cách chọn một loại database.

## 10. Quy mô, tăng trưởng và vòng đời dữ liệu

Ước lượng quy mô giúp tránh chọn kiểu lưu trữ quá nhỏ hoặc kiến trúc phân tán quá sớm.

### 10.1. Đo volume, velocity và variety

- **Volume:** số bản ghi, dung lượng hiện tại, tăng trưởng mỗi ngày/tháng.
- **Velocity:** tốc độ tạo, cập nhật, nhận và xử lý dữ liệu.
- **Variety:** số loại payload, schema và nguồn dữ liệu.

Bổ sung:
- Kích thước trung bình và p95 của record/document.
- Tỷ lệ dữ liệu nóng/lạnh.
- Số partition/tenant.
- Tốc độ tăng index.
- Số bản ghi phải giữ theo luật/nghiệp vụ.
- Chi phí lưu trữ và truyền dữ liệu.

### 10.2. Hot, warm và cold data

Dữ liệu nóng được truy cập thường xuyên và cần latency thấp. Dữ liệu lạnh ít truy cập hơn, có thể chuyển sang storage rẻ hơn nhưng thời gian khôi phục lâu hơn.

Cần xác định:
- Bao lâu dữ liệu chuyển từ hot sang warm/cold?
- Có cần query trực tiếp dữ liệu lạnh không?
- Có phải khôi phục về database trước khi đọc?
- Có giữ index và metadata không?
- Việc archive có làm mất khả năng đối soát không?

### 10.3. Retention và deletion

Mỗi loại dữ liệu cần chính sách:
- Giữ bao lâu?
- Khi nào được archive?
- Có cần xóa theo yêu cầu người dùng?
- Có cần giữ bản ghi kế toán/audit theo nghĩa vụ?
- Backup có thời hạn xóa riêng không?
- Bản sao trong cache, search index và warehouse được xử lý thế nào?

Không thể xóa dữ liệu khỏi primary database mà mặc nhiên cho rằng mọi bản sao đã biến mất.

## 11. Yêu cầu phi chức năng cho lựa chọn giải pháp

Ngoài data shape và quan hệ, cần xác định đặc tính vận hành.

| Thuộc tính | Câu hỏi |
|---|---|
| Latency | p95/p99 cần đạt bao nhiêu? |
| Throughput | Bao nhiêu read/write mỗi giây ở peak? |
| Concurrency | Có bao nhiêu request/transaction cùng lúc? |
| Availability | Mức downtime chấp nhận được? |
| Durability | Mức mất dữ liệu tối đa chấp nhận được? |
| RPO | Có thể mất tối đa bao nhiêu thời gian dữ liệu? |
| RTO | Cần khôi phục dịch vụ trong bao lâu? |
| Scalability | Tăng CPU/RAM hay cần scale ngang? |
| Operability | Nhóm có thể backup, monitor, upgrade và debug không? |
| Portability | Có cần chuyển cloud/DBMS không? |
| Cost | Chi phí license, compute, storage, network và nhân lực? |

RPO (Recovery Point Objective) mô tả lượng dữ liệu có thể mất tính theo thời gian; RTO (Recovery Time Objective) mô tả thời gian mục tiêu để khôi phục dịch vụ. Chúng cần được kiểm tra bằng diễn tập restore/failover, không chỉ ghi trong tài liệu.

## 12. Bảo mật và quản trị là yêu cầu thiết kế

Trước khi chọn nơi lưu, hãy xác định:
- Dữ liệu cá nhân, tài chính, bí mật kinh doanh hoặc dữ liệu công khai.
- Phân quyền theo tenant, tổ chức, vai trò và trường dữ liệu.
- Mã hóa khi truyền và khi lưu.
- Audit truy cập và thay đổi.
- Masking/tokenization cho môi trường thử nghiệm.
- Data residency và vị trí lưu trữ nếu có yêu cầu.
- Retention, deletion và legal hold.
- Cách quản lý secret và service identity.

Ví dụ, một kho search có thể chứa bản sao tên, email và địa chỉ để tìm kiếm. Khi người dùng yêu cầu xóa, quy trình phải xử lý cả search index, cache và analytics theo chính sách. Chỉ xóa record ở database gốc là chưa đủ.

## 13. So sánh các mô hình lưu trữ

Không có mô hình nào thắng trên mọi tiêu chí. Bảng sau mô tả xu hướng chung, không phải bảo đảm cho mọi sản phẩm.

| Mô hình | Dữ liệu/workload phù hợp | Điểm mạnh | Điều cần cân nhắc |
|---|---|---|---|
| Relational | Thực thể có quan hệ, constraint, transaction | SQL, join, FK, ACID và schema rõ | Scale ngang/denormalize cần thiết kế |
| Document | Aggregate lồng nhau, schema linh hoạt | Đọc/ghi document theo aggregate thuận tiện | Join, cross-document transaction và cập nhật dữ liệu lặp |
| Key-value | Tra cứu theo key, cache/session | Đường truy cập đơn giản, latency thấp ở workload phù hợp | Truy vấn theo thuộc tính hạn chế |
| Wide-column | Workload phân tán, partition/query pattern rõ | Throughput và phân phối theo thiết kế | Modeling theo query, partition/hotspot |
| Graph | Quan hệ nhiều bước là trọng tâm | Traversal và biểu diễn liên kết tự nhiên | Không cần thiết nếu chỉ có FK đơn giản |
| Search engine | Full-text, relevance, faceting | Phân tích văn bản và xếp hạng | Thường là projection/index, không phải source of truth giao dịch |
| Time-series | Dữ liệu đo theo thời gian, retention/aggregation | Ingest và truy vấn theo time window | Cardinality/tag design và downsampling |
| Object storage | Ảnh, video, file lớn, backup | Dung lượng lớn, chi phí theo tầng | Metadata, quyền, consistency giữa object và DB |
| Warehouse/lakehouse | Phân tích lịch sử và tổng hợp lớn | Scan/aggregate, mô hình phân tích | Không thay thế OLTP cho cập nhật từng giao dịch |

### 13.1. Relational database

Cân nhắc relational khi:
- Quan hệ và constraint quan trọng.
- Nhiều thao tác cần transaction.
- Query cần join linh hoạt.
- Dữ liệu cốt lõi có schema và quy tắc rõ.
- Đội ngũ quen SQL và có thể vận hành DBMS.

Ví dụ order, order items, payment ledger, account, inventory reservation.

### 13.2. Document database

Cân nhắc document khi:
- Dữ liệu được truy cập chủ yếu theo aggregate/document.
- Thuộc tính biến đổi giữa loại record.
- Quan hệ bên ngoài aggregate ít hoặc được xử lý rõ.
- Ứng dụng cần đọc cả cấu trúc lồng nhau trong một lần truy cập.

Không nhúng một danh sách không giới hạn vào document cha nếu nó có thể tăng vô hạn, được cập nhật độc lập hoặc cần truy vấn riêng.

### 13.3. Key-value store

Cân nhắc khi key đã biết và truy vấn chính là lấy/ghi giá trị:
- Session.
- Cache.
- Rate limit counter.
- Idempotency state.
- Temporary coordination.

Nếu cần tìm mọi session theo nhiều thuộc tính hoặc join với user, cần index/query model khác.

### 13.4. Graph database

Cân nhắc khi câu hỏi thường xuyên là “liên kết qua nhiều bước thế nào?”:
- Phát hiện đường đi.
- Quan hệ phụ thuộc.
- Mạng xã hội.
- Phân tích fraud theo network.
- Knowledge graph.

Nếu chỉ cần lấy order theo customer_id, relational FK/index thường đơn giản hơn.

### 13.5. Search engine

Search engine phù hợp với full-text, typo tolerance, relevance ranking và faceted search. Dữ liệu thường được đồng bộ từ nguồn chính sang index. Index có thể trễ hoặc phải rebuild; vì vậy cần xác định source of truth và quy trình cập nhật/xóa.

### 13.6. Time-series database

Cân nhắc khi dữ liệu chủ yếu là điểm đo theo thời gian với ingest cao, truy vấn theo time range, retention và aggregation. Nếu chỉ lưu một vài timestamp trên đơn hàng, relational database có thể đã đủ.

### 13.7. Object storage

Cân nhắc cho file lớn và nội dung nhị phân. Database lưu metadata và quan hệ tới object. Cần thiết kế:
- Upload tạm và finalize.
- Checksum.
- Versioning.
- Access policy.
- Lifecycle/archive.
- Orphan cleanup.
- Xóa theo retention.

### 13.8. Data warehouse/lakehouse

Cân nhắc khi cần:
- Báo cáo trên nhiều năm dữ liệu.
- Join/aggregate nhiều nguồn.
- Lịch sử và snapshot.
- BI/ad hoc analytics.
- Tách tải phân tích khỏi OLTP.

Mô hình fact/dimension có mục tiêu khác mô hình giao dịch chuẩn hóa; không nên áp dụng một schema cho cả hai workload mà không đánh giá.

## 14. Chọn mô hình quan hệ hay tài liệu từ cardinality

Một quy tắc thực hành: chọn cách lưu theo ranh giới dữ liệu thường được đọc/ghi cùng nhau, nhưng vẫn tôn trọng quan hệ và lifecycle.

### 14.1. Khi nên embed trong document?

Có thể embed khi:
- Thành phần con thuộc aggregate cha.
- Được đọc gần như luôn cùng cha.
- Số lượng có giới hạn hợp lý.
- Không cần cập nhật độc lập thường xuyên.
- Không cần chia sẻ giữa nhiều cha.
- Cần atomic update trong phạm vi document theo khả năng DBMS.

Ví dụ một địa chỉ giao hàng snapshot bên trong order có thể hợp lý vì nó mô tả địa chỉ tại thời điểm đặt.

### 14.2. Khi nên reference?

Nên reference khi:
- Entity con có danh tính và lifecycle riêng.
- Có nhiều cha cùng tham chiếu.
- Số lượng con không giới hạn.
- Cần query độc lập.
- Cần constraint quan hệ.
- Thường xuyên cập nhật riêng.

Ví dụ product catalog được nhiều order item tham chiếu; order item vẫn giữ snapshot tên và giá tại thời điểm mua.

### 14.3. So sánh nhúng và tham chiếu

| Tiêu chí | Embed | Reference |
|---|---|---|
| Đọc aggregate | Thường ít round-trip | Có thể cần nhiều query |
| Cập nhật độc lập | Có thể bất tiện | Tự nhiên hơn |
| Chia sẻ giữa cha | Dễ nhân bản | Tái sử dụng qua ID |
| Cardinality tăng không giới hạn | Có nguy cơ document lớn | Phù hợp hơn |
| Consistency | Cập nhật trong một document thuận tiện | Cần quản lý nhiều record |
| Snapshot lịch sử | Phù hợp khi cần giữ bản sao tại thời điểm | Có thể cần snapshot riêng |

Không có lựa chọn luôn đúng; quyết định phải dựa trên truy vấn và lifecycle cụ thể.

## 15. Mô hình hóa quan hệ nhiều-nhiều và thuộc tính của quan hệ

Khi một quan hệ có dữ liệu riêng, không nên xem nó chỉ là một đường nối.

Ví dụ nhân viên được phân công vào dự án:
- Một nhân viên tham gia nhiều dự án.
- Một dự án có nhiều nhân viên.
- Mỗi lần phân công có vai trò, ngày bắt đầu, ngày kết thúc và tỷ lệ phân bổ.

Bảng nối:

~~~sql
CREATE TABLE project_assignments (
    employee_id BIGINT NOT NULL REFERENCES employees(employee_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    role_name TEXT NOT NULL,
    allocation_percent NUMERIC(5, 2) NOT NULL
        CHECK (allocation_percent BETWEEN 0 AND 100),
    valid_from DATE NOT NULL,
    valid_to DATE,
    PRIMARY KEY (employee_id, project_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
~~~

Ở đây ProjectAssignment là entity quan hệ có thuộc tính và thời gian hiệu lực. Khóa chính cần phản ánh việc một nhân viên có thể quay lại cùng dự án ở giai đoạn khác.

## 16. Thiết kế cho nhiều tenant và ranh giới dữ liệu

Nếu hệ thống phục vụ nhiều tổ chức/tenant, cần xác định:
- Tenant ID có nằm trong khóa chính/unique key không?
- Mọi quan hệ có cùng tenant không?
- Có cần cách ly vật lý hay chỉ logic?
- Có tenant lớn tạo hotspot không?
- Có cần region/data residency riêng?
- Tenant có schema tùy biến không?

Ví dụ khóa duy nhất có thể cần theo tenant:

~~~sql
UNIQUE (tenant_id, external_customer_id)
~~~

Nếu chỉ đặt unique trên external_customer_id, hai tenant có thể vô tình xung đột dù mã chỉ duy nhất trong từng tenant.

Foreign key ghép có thể bảo đảm quan hệ không vượt tenant boundary nếu schema được thiết kế phù hợp. Row-level security có thể bổ sung lớp kiểm soát, nhưng không thay thế việc kiểm tra quyền ở ứng dụng và thiết kế khóa.

## 17. Chuẩn hóa, phi chuẩn hóa và mô hình đọc

Chuẩn hóa giảm lặp dữ liệu và giúp bảo đảm cập nhật nhất quán. Phi chuẩn hóa có thể cải thiện read performance hoặc phù hợp aggregate, nhưng tạo thêm trách nhiệm đồng bộ.

Ví dụ:
- products giữ tên và giá hiện tại.
- order_items giữ snapshot tên và đơn giá lúc mua.
- order_summary có thể giữ tổng tiền để đọc nhanh.
- Search index có thể giữ document đã denormalize cho tìm kiếm.

Cần xác định bản nào là source of truth, bản nào là projection/cache và cách rebuild projection.

### 17.1. CQRS ở mức khái niệm

Command model bảo vệ quy tắc ghi; read model được tối ưu cho truy vấn. Chúng có thể dùng cùng DBMS hoặc khác DBMS.

CQRS có thể hữu ích khi workload đọc và ghi rất khác nhau, nhưng làm tăng độ phức tạp đồng bộ và eventual consistency. Không cần áp dụng chỉ vì ứng dụng có cả SELECT và UPDATE.

### 17.2. Materialized view và read replica

Trước khi thêm database mới, cân nhắc:
- Index phù hợp.
- Query tuning.
- Materialized view.
- Read replica.
- Cache có TTL/invalidation.
- Partitioning.

Chọn giải pháp ít phức tạp nhất vẫn đáp ứng SLO đã xác nhận.

## 18. Chọn một database hay nhiều database?

Polyglot persistence là dùng nhiều loại storage trong cùng hệ thống khi các workload có nhu cầu khác nhau.

Ví dụ:
- Relational database giữ order/payment/inventory là nguồn giao dịch.
- Object storage giữ ảnh và file.
- Search engine phục vụ tìm kiếm sản phẩm.
- Cache/key-value giữ session và dữ liệu đọc thường xuyên.
- Warehouse phục vụ báo cáo lịch sử.

~~~mermaid
flowchart LR
    A[Application services] --> B[(Relational OLTP)]
    B --> C[Outbox / change events]
    C --> D[Search index]
    C --> E[Analytics warehouse]
    A --> F[(Cache / key-value)]
    A --> G[Object storage]
    B --> H[Operational reports]
~~~

### 18.1. Lợi ích

- Chọn storage phù hợp cho từng workload.
- Tách tải tìm kiếm/phân tích khỏi transaction chính.
- Tối ưu cách lưu file lớn.
- Có thể scale từng thành phần theo nhu cầu.

### 18.2. Chi phí và rủi ro

- Nhiều hệ thống cần backup, monitor, upgrade và incident response.
- Dữ liệu bị nhân bản và có độ trễ đồng bộ.
- Khó thực hiện transaction xuyên nhiều database.
- Cần xử lý retry, ordering, duplicate event và schema evolution.
- Nhóm cần kỹ năng vận hành nhiều công nghệ.
- Chi phí network, storage, license và observability tăng.

Mỗi storage mới cần một lý do đo được và một người chịu trách nhiệm vận hành.

### 18.3. Source of truth và projection

Ghi rõ:
- Nơi nào có quyền tạo/cập nhật dữ liệu gốc?
- Store nào là bản sao phục vụ query?
- Projection có thể rebuild từ nguồn nào?
- Bao lâu projection phải cập nhật?
- Xóa/sửa dữ liệu ở nguồn được truyền đi thế nào?
- Nếu consumer ngừng hoạt động, làm sao replay?

Không để hai database cùng được xem là nơi có thẩm quyền ghi cho cùng một trường nếu không có quy tắc conflict resolution rõ.

## 19. Xác định tiêu chí và ra quyết định có thể giải thích

Không nên chấm điểm công nghệ bằng cảm giác. Trước hết xác định tiêu chí bắt buộc, sau đó mới so sánh trade-off.

### 19.1. Hard constraints

Ví dụ:
- Phải bảo đảm transaction cho order/payment state.
- Phải hỗ trợ unique constraint theo khóa nghiệp vụ.
- Phải chạy trong hạ tầng được phép.
- Phải đáp ứng yêu cầu encryption và audit.
- Nhóm phải có khả năng vận hành.
- Phải có backup/restore đáp ứng RPO/RTO.

Phương án không đạt điều kiện bắt buộc cần được loại hoặc ghi rõ cách khắc phục.

### 19.2. Weighted criteria

Sau hard constraints, có thể chấm điểm các tiêu chí như:
- Fit với query pattern.
- Latency và throughput.
- Consistency semantics.
- Scale và growth.
- Chi phí tổng sở hữu (TCO).
- Kỹ năng đội ngũ.
- Công cụ migration/observability.
- Portability và lock-in.
- Backup/restore và vận hành.

Điểm số chỉ hỗ trợ thảo luận. Trọng số cần được thống nhất; không dùng một con số tổng để che khuất rủi ro nghiêm trọng.

### 19.3. Ma trận quyết định ví dụ

| Tiêu chí | Relational OLTP | Document store | Search index | Object storage |
|---|---|---|---|---|
| Transaction nhiều thực thể | Mạnh | Tùy sản phẩm/phạm vi | Không phải mục tiêu chính | Không |
| Join linh hoạt | Mạnh | Thường hạn chế hơn | Qua document/index | Không |
| Full-text ranking | Cơ bản đến mở rộng | Tùy sản phẩm | Mạnh | Không |
| File lớn | Không phù hợp làm mặc định | Không phù hợp làm mặc định | Chỉ index metadata/text | Phù hợp |
| Schema linh hoạt | Có thể qua JSON/JSONB nhưng vẫn có schema cốt lõi | Thường linh hoạt | Mapping/index cần quản lý | Metadata riêng |
| Nguồn giao dịch | Phù hợp | Có thể phù hợp theo aggregate | Thường không | Không |

Bảng so sánh xu hướng; phải đánh giá sản phẩm cụ thể và phiên bản cụ thể.

## 20. Ví dụ thực hành: thiết kế hệ thống đăng ký khóa học

Một nền tảng học tập có:
- Learner.
- Course.
- Module.
- Lesson.
- Enrollment.
- Progress.
- Assessment.
- Attempt.
- Certificate.
- Activity event.
- Video/PDF tài liệu.
- Báo cáo tiến độ.

### 20.1. Xác định thực thể và quan hệ

- Một learner có nhiều enrollment.
- Một course có nhiều learner thông qua enrollment.
- Một course có nhiều module; module có nhiều lesson.
- Một learner có nhiều attempt cho assessment.
- Một lesson có nhiều activity event.
- Một certificate được cấp cho enrollment khi đạt điều kiện hoàn thành.

Quan hệ Learner–Course là M:N và cần entity Enrollment vì có ngày đăng ký, trạng thái, tiến độ, thời điểm hoàn tất và nguồn thanh toán.

~~~mermaid
erDiagram
    LEARNER ||--o{ ENROLLMENT : has
    COURSE ||--o{ ENROLLMENT : receives
    COURSE ||--o{ MODULE : contains
    MODULE ||--o{ LESSON : contains
    LESSON ||--o{ ACTIVITY_EVENT : records
    LEARNER ||--o{ ASSESSMENT_ATTEMPT : makes
    ASSESSMENT ||--o{ ASSESSMENT_ATTEMPT : receives
    ENROLLMENT ||--o| CERTIFICATE : may_issue
~~~

### 20.2. Chọn mô hình lưu trữ

| Dữ liệu | Mô hình đề xuất | Lý do |
|---|---|---|
| Learner, Course, Enrollment | Relational | Quan hệ, uniqueness và transaction |
| Module, Lesson metadata | Relational hoặc document theo cách biên tập | Có cấu trúc và thứ tự rõ |
| Progress hiện tại | Relational hoặc key-value tùy truy vấn | Cần cập nhật và tra cứu theo learner/lesson |
| Activity events | Event/time-series hoặc partitioned relational | Ghi nhiều, truy vấn theo thời gian |
| Video/PDF | Object storage | File lớn và lifecycle riêng |
| Tìm kiếm khóa học | Search index | Full-text, ranking và filter |
| Báo cáo hoàn thành | Warehouse/materialized projection | Aggregate nhiều learner và kỳ |

Đây là phương án ban đầu để thảo luận, không phải kiến trúc bắt buộc. Nếu lượng event nhỏ, relational database có thể đáp ứng tốt mà không cần thêm time-series store.

### 20.3. Xác định bất biến

- Một learner không có hai enrollment đang hiệu lực cho cùng course nếu nghiệp vụ không cho phép.
- Mỗi attempt thuộc một learner và một assessment.
- Certificate chỉ được cấp khi enrollment thỏa điều kiện hoàn thành.
- Event retry không được cộng tiến độ hai lần.
- Lesson bị ẩn không được xuất hiện trong danh sách học mới, nhưng lịch sử đã hoàn thành có thể vẫn cần hiển thị.

### 20.4. Xác định access pattern

- Learner mở dashboard: lấy enrollment và progress.
- Learner mở lesson: lấy nội dung và trạng thái quyền truy cập.
- Hệ thống ghi progress: cập nhật trạng thái và ghi event idempotently.
- Giảng viên xem lớp: lọc enrollment theo course và tổng hợp tiến độ.
- Người học tìm course: query search index.
- Báo cáo quản trị: aggregate theo thời gian, course và cohort.

Từ đó mới xác định index, partition, cache, projection và storage.

## 21. Từ yêu cầu đến schema: một quy trình từng bước

### Bước 1: Viết use case và quyết định nghiệp vụ

Dùng câu mô tả có actor, trigger, kết quả và ngoại lệ. Ví dụ “khi learner gửi bài lần thứ hai, hệ thống lưu một attempt mới và không ghi đè attempt trước”.

### Bước 2: Lập data inventory

Với mỗi đối tượng, ghi:
- Tên và định nghĩa.
- Thuộc tính.
- Kiểu và miền giá trị.
- Định danh.
- Nguồn.
- Chủ sở hữu.
- Sensitivity.
- Retention.

### Bước 3: Vẽ entity relationship

Ghi rõ:
- Cardinality.
- Optionality.
- PK/FK.
- Unique constraint.
- Quan hệ temporal.
- Entity con và ownership.
- Quy tắc delete/update.

### Bước 4: Liệt kê access patterns

Đừng chỉ ghi “cần tìm kiếm nhanh”. Ghi truy vấn, filter, sort, pagination, số dòng, tần suất và latency mục tiêu.

### Bước 5: Xác định consistency boundary

Ghi những thay đổi phải atomic, những dữ liệu được phép eventual, cách xử lý retry và conflict.

### Bước 6: Ước lượng scale và lifecycle

Volume, velocity, variety, payload size, growth, retention, archive và deletion.

### Bước 7: Chọn mô hình lưu trữ

So sánh phương án tối thiểu đáp ứng yêu cầu. Có thể bắt đầu với một relational DBMS và bổ sung store chuyên dụng khi có bằng chứng workload.

### Bước 8: Thiết kế schema và index

Chọn kiểu, constraint, khóa, index và partition dựa trên query và integrity requirements.

### Bước 9: Kiểm thử bằng workload đại diện

Dùng dữ liệu gần thực tế và test concurrency, query plans, failure, retry, backup/restore, migration.

### Bước 10: Ghi ADR và điều kiện xem xét lại

Lưu quyết định, lựa chọn thay thế, trade-off, rủi ro, giả định và tín hiệu buộc phải đánh giá lại.

## 22. Mẫu tài liệu yêu cầu dữ liệu

Có thể dùng bảng sau khi bắt đầu một tính năng:

| Mục | Nội dung cần điền |
|---|---|
| Business capability | Quy trình hoặc năng lực nghiệp vụ |
| Actors | Ai tạo/đọc/sửa/phê duyệt |
| Entities | Các thực thể và định nghĩa |
| Attributes | Thuộc tính, kiểu, miền, nullable |
| Relationships | 1:1, 1:N, M:N, optionality |
| Identity | Primary/business/external keys |
| Invariants | Điều kiện luôn phải đúng |
| Access patterns | Query/read/write cụ thể |
| Workload | RPS, concurrency, payload, growth |
| Consistency | Strong/eventual, transaction boundary |
| Lifecycle | Retention, archive, deletion |
| Security | Classification, tenant, access policy |
| Operations | SLO, backup, RPO/RTO, monitoring |
| Alternatives | Các mô hình lưu trữ đã xem xét |
| Decision | Lựa chọn và lý do |
| Revisit triggers | Tín hiệu cần đánh giá lại |

## 23. Những sai lầm thường gặp

**“Chọn database trước rồi ép dữ liệu vào.”** Điều này có thể khiến mô hình không phù hợp với quan hệ, query và bất biến nghiệp vụ. Bắt đầu từ use case và data requirements.

**“Dữ liệu JSON thì phải dùng document database.”** Không. JSON có thể lưu trong relational database nếu phù hợp. Câu hỏi là cách truy vấn, constraint, lifecycle và transaction.

**“Có quan hệ là phải dùng graph database.”** Không. FK và join trong relational database phù hợp với nhiều quan hệ thông thường. Graph hữu ích khi traversal nhiều bước là workload trọng tâm.

**“Nhiều-nhiều chỉ là hai danh sách ID.”** Không. Quan hệ có thể có thuộc tính và lifecycle riêng; relational model thường cần junction entity/table.

**“Một-một luôn phải tách bảng.”** Không. Tách khi có lý do về optionality, bảo mật, lifecycle hoặc access pattern.

**“Document càng lồng sâu càng tốt.”** Không. Embed dữ liệu tăng không giới hạn hoặc được cập nhật độc lập có thể tạo document lớn và contention.

**“Một schema linh hoạt nghĩa là không cần validation.”** Không. Dữ liệu linh hoạt vẫn cần contract, version, validation và quy tắc tương thích.

**“Tất cả dữ liệu phải nhất quán mạnh.”** Không. Có dữ liệu cần atomicity nghiêm ngặt; search index/cache/analytics có thể chấp nhận eventual consistency nếu yêu cầu cho phép.

**“Eventual consistency nghĩa là không cần kiểm soát.”** Không. Cần quy định độ trễ chấp nhận, retry, replay, duplicate handling và cách hiển thị trạng thái đang đồng bộ.

**“Thêm database chuyên dụng luôn tăng hiệu năng.”** Không. Nó thêm replication, monitoring, backup, vận hành và consistency cost. Chỉ thêm khi workload chứng minh nhu cầu.

**“Một hệ thống chỉ có một source of truth cho mọi dữ liệu.”** Không nhất thiết. Thẩm quyền có thể theo trường và quy trình; phải ghi rõ ai có quyền cập nhật giá trị nào.

**“Denormalize là sao chép dữ liệu rồi xong.”** Không. Cần xác định source of truth, cách cập nhật, xử lý lỗi và khả năng rebuild projection.

**“Dữ liệu mới nhất luôn thắng.”** Không. Cần xét authority, effective time, verification và lịch sử.

**“Tổng request/giây đủ để chọn database.”** Không. Query shape, payload, selectivity, concurrency, write amplification và latency percentile đều quan trọng.

**“Backup có nghĩa là đã có khả năng phục hồi.”** Không. Phải diễn tập restore và đo RPO/RTO thực tế.

## 24. Bài tập thực hành

### Bài 1. Xác định entity

Một cửa hàng lưu khách hàng và địa chỉ giao hàng. Một khách có thể có nhiều địa chỉ và mỗi đơn cần giữ địa chỉ tại thời điểm đặt. Nên mô hình hóa ra sao?

*Đáp án gợi ý:* Customer và CustomerAddress là các thực thể riêng nếu địa chỉ được quản lý/tái sử dụng. Order nên giữ snapshot địa chỉ giao hàng tại thời điểm đặt để lịch sử không đổi khi địa chỉ khách được cập nhật.

### Bài 2. Cardinality

Một course có nhiều learner và learner tham gia nhiều course. Quan hệ là gì? Cần entity trung gian khi nào?

*Đáp án:* M:N. Dùng Enrollment khi quan hệ có trạng thái, ngày đăng ký, tiến độ, thanh toán hoặc thuộc tính riêng.

### Bài 3. Quan hệ 1:N

Một customer có nhiều orders. FK nên nằm ở bảng nào?

*Đáp án:* Thường đặt customer_id ở phía nhiều là orders, tham chiếu customers.

### Bài 4. Quan hệ có thuộc tính

Nhân viên tham gia dự án với vai trò và tỷ lệ phân bổ. Vì sao junction table là entity nghiệp vụ?

*Đáp án:* Quan hệ Employee–Project có role, allocation và thời gian hiệu lực; nó có dữ liệu và lifecycle riêng.

### Bài 5. Chọn document hay relational

Một hồ sơ cấu hình có nhiều thuộc tính tùy loại và thường đọc/ghi cùng một lần. Cần đánh giá điều gì trước khi chọn document?

*Đáp án:* Ranh giới aggregate, kích thước/tăng trưởng, truy vấn theo thuộc tính, quan hệ chia sẻ, validation, transaction và khả năng cập nhật độc lập.

### Bài 6. Chọn graph

Một ứng dụng chủ yếu lấy đơn hàng theo customer_id, chỉ join một vài bảng. Có cần graph database không?

*Đáp án:* Thường không. Relational FK/index đáp ứng tự nhiên; graph chỉ đáng cân nhắc khi traversal nhiều bước là truy vấn cốt lõi.

### Bài 7. Key-value

Session được truy cập bằng session ID đã biết, không cần join hoặc lọc theo thuộc tính. Mô hình nào có thể phù hợp?

*Đáp án:* Key-value store hoặc cơ chế session storage tương đương, với TTL, durability và bảo mật theo yêu cầu.

### Bài 8. Time-series

Bảng có cột created_at nhưng chỉ lưu vài nghìn đơn mỗi ngày. Có đủ lý do dùng time-series database không?

*Đáp án:* Không. Có timestamp không tự tạo workload time-series. Xem volume, ingest, time-range queries, retention và aggregation trước.

### Bài 9. Object storage

Một ứng dụng lưu video bài giảng. Nên lưu video trực tiếp trong bảng order/course hay dùng object storage?

*Đáp án:* Thường dùng object storage cho nội dung lớn và database lưu metadata, object key, checksum, quyền và lifecycle.

### Bài 10. Access pattern

Dashboard cần lấy 20 đơn mới nhất của một customer. Những thông tin nào cần ghi trước khi chọn index?

*Đáp án:* Filter customer_id, sort created_at, page size, tần suất, cardinality, selectivity và yêu cầu latency; index ghép có thể phù hợp sau khi kiểm tra query plan.

### Bài 11. Transaction boundary

Tạo order phải đồng thời lưu order và order items. Nếu một dòng hàng lỗi, hệ thống nên xử lý thế nào?

*Đáp án:* Nếu nghiệp vụ yêu cầu order chỉ tồn tại khi toàn bộ dòng hàng hợp lệ, ghi trong một transaction và rollback toàn bộ khi lỗi.

### Bài 12. Eventual consistency

Search index cập nhật chậm vài giây sau khi sản phẩm được tạo. Khi nào điều này chấp nhận được?

*Đáp án:* Khi tìm kiếm cho phép độ trễ đó và giao diện có thể xử lý trạng thái chưa index; dữ liệu giao dịch gốc vẫn được ghi ở source of truth.

### Bài 13. Embed hay reference

Một order có 5–20 line items cố định sau khi xác nhận. Một product có thể xuất hiện trong hàng triệu orders. Nên embed gì?

*Đáp án gợi ý:* Order item có thể thuộc aggregate order; lưu product reference và snapshot tên/SKU/giá trong item. Không nhúng toàn bộ product catalog vào mỗi order.

### Bài 14. Tenant key

Mã khách hàng chỉ duy nhất trong từng tenant. Unique constraint nên có phạm vi nào?

*Đáp án:* Thường là UNIQUE(tenant_id, external_customer_id), không unique trên external_customer_id toàn hệ thống.

### Bài 15. Lifecycle

Ảnh đã bị xóa khỏi product nhưng object storage vẫn còn file. Cần quản lý điều gì?

*Đáp án:* Lifecycle giữa metadata và object, soft delete/retention, asynchronous cleanup, retry, orphan detection và audit.

### Bài 16. Source of truth

Giá sản phẩm thay đổi sau khi khách đã đặt hàng. Hóa đơn cũ nên đọc giá hiện tại hay snapshot?

*Đáp án:* Snapshot giá/thuế tại thời điểm đặt hoặc xác nhận đơn; catalog hiện tại là nguồn cho giao dịch mới.

### Bài 17. Polyglot persistence

Hệ thống đã có relational database, muốn thêm search engine. Cần xác định những điểm nào?

*Đáp án:* Source of truth, projection schema, event/change capture, consistency lag, retry/replay, deletion propagation, rebuild và vận hành index.

### Bài 18. Chỉ số phi chức năng

Nhóm yêu cầu “database nhanh”. Hãy nêu các câu hỏi để biến yêu cầu này thành tiêu chí đo được.

*Đáp án gợi ý:* p95/p99 latency cho use case cụ thể, peak throughput, concurrency, data volume, query shape, payload size, consistency và điều kiện đo.

### Bài 19. RPO và RTO

Một hệ thống chấp nhận mất tối đa 5 phút dữ liệu và cần khôi phục trong 30 phút. Hai con số này mô tả điều gì?

*Đáp án:* RPO là 5 phút; RTO là 30 phút. Cần xác minh qua backup/restore/failover drill.

### Bài 20. Quyết định có thể giải thích

Một nhóm chọn document database vì schema “linh hoạt”. Hãy nêu ít nhất bốn thông tin cần có trong ADR để đánh giá quyết định.

*Đáp án gợi ý:* Data shape/aggregate, access patterns, quan hệ và consistency, transaction scope, volume/growth, alternatives, trade-offs, operational skills, security, backup/restore và revisit triggers.

## 25. Checklist xác định yêu cầu trước khi chọn giải pháp

- [ ] Use case và actor đã được mô tả.
- [ ] Có ví dụ dữ liệu bình thường, ngoại lệ và dữ liệu lịch sử.
- [ ] Giả định được tách khỏi yêu cầu đã xác nhận.
- [ ] Entity, attribute và identity đã được xác định.
- [ ] Cardinality, optionality và lifecycle của quan hệ đã rõ.
- [ ] Business key và phạm vi uniqueness đã rõ.
- [ ] Có danh sách access pattern đọc/ghi/query/aggregate.
- [ ] Đã xác định query shape, sort, filter, pagination và join.
- [ ] Bất biến và transaction boundary đã được ghi.
- [ ] Consistency và eventual lag chấp nhận được đã được định nghĩa.
- [ ] Retry, idempotency và conflict handling đã được xem xét.
- [ ] Volume, velocity, variety, growth và payload size đã được ước lượng.
- [ ] Retention, archive, deletion và data residency đã được xác định.
- [ ] Latency, throughput, concurrency và availability có mục tiêu đo được.
- [ ] RPO/RTO và quy trình backup/restore đã được xác định.
- [ ] Security, privacy, tenant isolation và audit đã được xem xét.
- [ ] Các mô hình lưu trữ được so sánh theo workload thực tế.
- [ ] Source of truth và projection/read model đã được xác định.
- [ ] Chi phí vận hành và kỹ năng đội ngũ đã được tính.
- [ ] Có ADR ghi quyết định, alternatives, trade-offs và điều kiện xem xét lại.

## 26. Ghi nhớ

- **Bắt đầu từ quy trình và quyết định nghiệp vụ**, không chọn công nghệ trước khi hiểu dữ liệu.
- Xác định **hình dạng dữ liệu**: bảng, document, key-value, wide-column, graph, time-series, event, file hoặc dữ liệu phân tích.
- Mô hình hóa **entity, identity, cardinality, optionality và lifecycle**; một quan hệ có thể có thuộc tính riêng và cần entity trung gian.
- Access pattern mô tả query thật: filter, join, sort, pagination, aggregate, payload, tần suất và concurrency.
- Xác định **invariant và transaction boundary**; chỉ dùng eventual consistency ở nơi nghiệp vụ chấp nhận được.
- Ước lượng volume, velocity, variety, growth, retention và hot/cold data.
- Đưa latency, throughput, availability, durability, RPO/RTO, security và operability thành tiêu chí đo được.
- Relational phù hợp với quan hệ, constraint và transaction; document phù hợp với aggregate có cấu trúc linh hoạt; key-value phù hợp truy cập theo key; graph phù hợp traversal; search, time-series, object storage và warehouse phục vụ workload chuyên biệt.
- Embed khi dữ liệu thuộc cùng aggregate và được dùng cùng nhau; reference khi entity có lifecycle, chia sẻ hoặc truy vấn độc lập.
- Polyglot persistence có thể tối ưu workload nhưng thêm chi phí đồng bộ, consistency, backup, monitoring và kỹ năng vận hành.
- Ghi rõ source of truth, projection, alternatives, trade-offs và điều kiện xem xét lại trong ADR.
- Chỉ chọn giải pháp sau khi yêu cầu, mô hình và workload đã đủ rõ; kiểm thử bằng dữ liệu và tải đại diện trước khi đưa vào vận hành.

Một lựa chọn dữ liệu tốt bắt đầu bằng việc hiểu hệ thống cần bảo vệ sự thật nghiệp vụ nào, dữ liệu có hình dạng gì, các thực thể liên hệ ra sao và ứng dụng sử dụng chúng theo cách nào. Khi những yêu cầu đó được mô tả rõ, việc chọn relational hay non-relational, một database hay nhiều storage sẽ trở thành quyết định có căn cứ, có thể giải thích và có thể thay đổi khi workload thực tế phát triển.
