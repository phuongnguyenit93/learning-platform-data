# Xác định thực thể, quan hệ, khóa và ràng buộc

Một mô hình dữ liệu giúp hệ thống phân biệt những đối tượng nào tồn tại, chúng liên quan ra sao và điều kiện nào làm dữ liệu hợp lệ. Nếu chỉ chọn tên cột rồi nạp dữ liệu, nhóm có thể gặp đơn bị đếm trùng, thanh toán không xác định được đơn hoặc thuộc tính khách hàng bị cập nhật vào sai thực thể.

Bốn quyết định nền tảng là **thực thể, quan hệ, khóa và ràng buộc**. Chúng phải xuất phát từ ý nghĩa dữ liệu và yêu cầu sử dụng, sau đó mới được hiện thực hóa thành bảng, cột, khai báo SQL và kiểm tra pipeline. Quy tắc này áp dụng cho cơ sở dữ liệu quan hệ, kho dữ liệu và các bảng trên lakehouse, dù khả năng thực thi ràng buộc của từng nền tảng khác nhau.

Sau bài học, bạn có thể:

- Nhận diện thực thể và xác định grain của các tập dữ liệu.
- Mô tả quan hệ bằng lực lượng và tính bắt buộc.
- Chọn khóa tự nhiên, khóa thay thế và khóa ghép theo phạm vi duy nhất.
- Đặt ràng buộc miền giá trị, duy nhất, tham chiếu và quy tắc nghiệp vụ.
- Phân biệt ràng buộc được khai báo với điều kiện thực sự được kiểm soát.
- Xây kiểm tra cho những quy tắc không thể diễn đạt bằng một khai báo đơn giản.

## 1. Từ câu hỏi nghiệp vụ đến mô hình

Giả sử một hệ thống bán hàng cần trả lời:

- Đơn hàng thuộc khách hàng nào, nếu khách đã được nhận diện?
- Mỗi đơn gồm những dòng sản phẩm nào và giá bán tại lúc đặt là bao nhiêu?
- Một đơn có thể được thanh toán bằng nhiều khoản không?
- Những chương trình khuyến mại nào được gắn với đơn?

Các danh từ gợi ý thực thể, nhưng không phải danh từ nào cũng cần thành bảng. Cần hiểu vòng đời, định danh và quan hệ của chúng.

Một trình tự thực hành:

```mermaid
flowchart LR
    A[Nhu cầu và quy tắc nghiệp vụ] --> B[Thực thể và grain]
    B --> C[Quan hệ và tính bắt buộc]
    C --> D[Khóa và phạm vi duy nhất]
    D --> E[Ràng buộc và kiểm tra]
    E --> F[Mô hình bảng và triển khai]
    F --> G[Đối soát với tình huống thực tế]
    G --> B
```

Mô hình cần được kiểm tra bằng tình huống cụ thể: khách chưa biết, một sản phẩm xuất hiện hai lần trong đơn, thanh toán nhiều đợt, khóa nguồn chỉ duy nhất trong một hệ thống hoặc dữ liệu tham chiếu đến muộn.

## 2. Thực thể và thuộc tính

Một thực thể là đối tượng hoặc khái niệm được mô hình hóa với định danh và những đặc điểm cần quản lý. Trong tình huống bán hàng, có thể có:

| Thực thể | Ý nghĩa | Thuộc tính ví dụ |
| --- | --- | --- |
| Khách hàng | Hồ sơ khách được nguồn nhận diện | Khóa nguồn, tên hiển thị |
| Đơn hàng | Một giao dịch đặt hàng | Khóa nguồn, thời điểm tạo, trạng thái |
| Sản phẩm | Đối tượng được bán | Mã nguồn, tên, đơn vị |
| Dòng hàng | Một chi tiết cụ thể trong đơn | Số dòng, sản phẩm, số lượng, đơn giá đã chốt |
| Khoản thanh toán | Một khoản được theo dõi riêng cho đơn | Mã nguồn, số tiền, trạng thái |
| Khuyến mại | Một chương trình có thể được gắn với đơn | Mã, tên, điều kiện sử dụng |

### 2.1. Khi nào cần một thực thể riêng?

Một đối tượng thường đáng được tách khi có định danh, vòng đời, thuộc tính hoặc quan hệ cần quản lý riêng. Ví dụ, gộp nhiều khoản thanh toán thành các cột `payment_1`, `payment_2`, `payment_3` sẽ đặt một giới hạn tùy ý và làm khó tổng hợp. Bảng khoản thanh toán với một dòng mỗi khoản thể hiện quan hệ rõ hơn.

Ngược lại, một cờ đơn giản chỉ mô tả đơn hàng có thể là thuộc tính nếu chưa có vòng đời hay quan hệ riêng cần dùng. Không nên tạo bảng chỉ để tăng mức độ chia nhỏ mà không có mục đích.

### 2.2. Giá trị hiện tại không luôn thay thế giá trị lúc giao dịch

Tên sản phẩm hiện tại và đơn giá bán trên dòng hàng có vai trò khác nhau. Giá hiện tại của sản phẩm không tự là giá đã áp dụng cho một đơn cũ.

Trong tình huống này, `unit_price_vnd` cần được giữ trên dòng hàng như giá của giao dịch. Nếu chỉ đọc giá hiện tại từ danh mục, báo cáo lịch sử có thể thay đổi ngoài ý muốn khi giá danh mục đổi.

Tương tự, địa chỉ giao tại lúc đặt có thể cần là dữ liệu của đơn, không chỉ là địa chỉ hiện tại của khách. Việc đặt thuộc tính phụ thuộc vào đối tượng và thời điểm mà giá trị mô tả.

## 3. Grain: ý nghĩa của một dòng

Trước khi chọn khóa, hãy hoàn thành câu “một dòng đại diện cho...”.

| Tập dữ liệu | Grain dự kiến |
| --- | --- |
| Khách hàng hiện hành | Một khách trong phạm vi nhận diện đã quy định |
| Đơn hàng hiện hành | Một đơn ở trạng thái mới nhất được hỗ trợ |
| Dòng hàng | Một dòng cụ thể của một đơn |
| Khoản thanh toán | Một khoản thanh toán được định danh riêng |
| Gán khuyến mại | Một quan hệ gán đơn-khuyến mại trong phạm vi đã xác định |
| Lịch sử trạng thái | Một trạng thái hoặc một thay đổi có thời gian hoặc phiên bản |

Hai dòng có cùng mã đơn không tự là dữ liệu trùng. Trong bảng dòng hàng, nhiều dòng cùng đơn là hợp lệ. Trong bảng phiên bản đơn, nhiều dòng cùng đơn có thể là lịch sử hợp lệ. Chỉ ở bảng grain một dòng mỗi đơn hiện hành, điều đó mới có thể vi phạm tính duy nhất.

### 3.1. Không trộn nhiều grain vào một bảng mà thiếu quy tắc

Nếu một bảng chứa cả dòng sản phẩm và dòng tổng của đơn, cộng cột số tiền có thể tính hai lần. Nếu trạng thái hiện hành được trộn với lịch sử nhưng không có cột phân biệt, người dùng khó biết phải chọn dòng nào.

Một bảng có thể được thiết kế linh hoạt theo mục đích, nhưng grain cùng cách lọc phải rõ. Đối với sản phẩm phân tích dùng lại, mô hình ổn định thường giúp người sử dụng tránh phải nhớ nhiều ngoại lệ ẩn.

## 4. Quan hệ: lực lượng và tính bắt buộc

Lực lượng cho biết số lượng đối tượng có thể liên quan. Tính bắt buộc cho biết một đối tượng có phải có quan hệ hay không.

Trong ví dụ học tập, các quy tắc được giả định:

- Một khách có thể có từ 0 đến nhiều đơn.
- Một đơn có thể không có khách được nhận diện, hoặc gắn đúng một khách.
- Một dòng hàng thuộc đúng một đơn và tham chiếu đúng một sản phẩm.
- Một đơn nháp có thể chưa có dòng hàng; đơn `PAID` phải có ít nhất một dòng.
- Một đơn có thể có nhiều khoản thanh toán; mỗi khoản gắn đúng một đơn trong mô hình này.
- Một đơn có thể gắn nhiều khuyến mại và một khuyến mại có thể gắn nhiều đơn.

| Quan hệ | Cách mô tả | Hệ quả mô hình |
| --- | --- | --- |
| Khách-đơn | Một-nhiều, phía khách của đơn là tùy chọn | Khóa khách trên đơn có thể rỗng |
| Đơn-dòng hàng | Một-nhiều | Khóa đơn bắt buộc trên dòng hàng |
| Sản phẩm-dòng hàng | Một-nhiều | Khóa sản phẩm bắt buộc trên dòng hàng |
| Đơn-thanh toán | Một-nhiều | Khóa đơn bắt buộc trên khoản thanh toán |
| Đơn-khuyến mại | Nhiều đối nhiều | Bảng liên kết có grain và khóa riêng |

Các quy tắc là giả định của tình huống, không áp dụng mặc định cho mọi hệ thống. Nếu một khoản thanh toán có thể trả cho nhiều đơn, cần mô hình khoản thanh toán cùng bảng phân bổ, thay vì giữ giả định mỗi khoản chỉ có một đơn.

### 4.1. Sơ đồ quan hệ minh họa

```mermaid
erDiagram
    CUSTOMER o|--o{ SALES_ORDER : associated_with
    SALES_ORDER ||--o{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    SALES_ORDER ||--o{ PAYMENT : has
    SALES_ORDER ||--o{ ORDER_PROMOTION : has
    PROMOTION ||--o{ ORDER_PROMOTION : assigned_to
```

Sơ đồ thể hiện đơn có 0 hoặc 1 khách, còn mỗi khách có thể liên quan nhiều đơn. Mỗi dòng hàng phải có một đơn và một sản phẩm. Bảng gán khuyến mại biến quan hệ nhiều đối nhiều thành hai quan hệ một-nhiều.

Sơ đồ chưa thể hiện đủ quy tắc “đơn thanh toán phải có ít nhất một dòng”; điều kiện này phụ thuộc trạng thái và cần được ghi cùng kiểm soát riêng.

## 5. Khóa: định danh trong một phạm vi cụ thể

### 5.1. Khóa ứng viên và khóa chính

Khóa ứng viên là tập thuộc tính có thể nhận diện duy nhất một dòng theo mô hình, không cần một tập con nhỏ hơn để giữ tính duy nhất đó. Khóa chính là một khóa ứng viên được chọn làm định danh chính của bảng.

Một bảng có thể có nhiều cách định danh hợp lệ. Ví dụ, `customer_key` do nền tảng cấp là khóa chính, còn cặp `(source_system, source_customer_id)` là một khóa duy nhất khác để nhận diện hồ sơ nguồn.

Chọn khóa chính không làm các quy tắc duy nhất còn lại mất đi. Nếu chỉ tạo khóa thay thế mà không kiểm soát định danh nguồn, cùng một khách nguồn có thể được nạp thành nhiều dòng với nhiều khóa thay thế khác nhau.

### 5.2. Khóa tự nhiên

Khóa tự nhiên lấy từ miền nghiệp vụ hoặc nguồn, chẳng hạn mã đơn do hệ thống bán hàng cấp.

Cần xác minh:

- Duy nhất trong một bảng, một cửa hàng, một tenant hay toàn hệ thống?
- Có thể bị tái sử dụng không?
- Có thay đổi khi chỉnh sửa hoặc chuyển hệ thống không?
- Có được cung cấp ngay khi tạo đối tượng không?
- Có chứa thông tin không phù hợp để dùng rộng rãi không?

Email hoặc số điện thoại không mặc nhiên là khóa khách hàng tốt: giá trị có thể thiếu, thay đổi hoặc được chia sẻ giữa nhiều người. Một cột có vẻ duy nhất trong mẫu dữ liệu chưa đủ để trở thành quy tắc định danh lâu dài.

### 5.3. Khóa thay thế

Khóa thay thế được hệ thống cấp để định danh bản ghi trong mô hình, thường là số hoặc một giá trị sinh theo cơ chế được chọn. Nó có thể giúp tách liên kết nội bộ khỏi những thay đổi của khóa nguồn.

Tuy nhiên, khóa thay thế không tự giải quyết nhận diện thực thể. Hai hồ sơ từ hai nguồn có thể cùng một người nhưng vẫn cần quy tắc ánh xạ hoặc hợp nhất được chấp nhận. Ngược lại, hai nguồn có cùng chuỗi ID chưa chứng minh cùng một người.

Nếu khóa được tính bằng băm, cần xác định các thành phần, biểu diễn chuẩn và cơ chế kiểm tra phù hợp. Băm một chuỗi ghép mơ hồ không tự bảo đảm không va chạm hoặc không nhầm phạm vi định danh.

### 5.4. Khóa ghép

Khóa ghép gồm nhiều thuộc tính. Ví dụ, `line_id` chỉ duy nhất trong một đơn nên khóa dòng hàng là `(order_key, line_id)`.

Không nên dùng `(order_key, product_key)` nếu cùng sản phẩm có thể xuất hiện ở hai dòng với giá hoặc điều kiện khác nhau. Grain là dòng hàng, không phải cặp đơn-sản phẩm.

Khóa ghép cũng thường cần cho dữ liệu nhiều nguồn hoặc nhiều tenant. Tất cả thành phần tạo phạm vi duy nhất phải được giữ trong quy tắc nối và kiểm tra, không chỉ ở tài liệu.

## 6. Khóa ngoại và toàn vẹn tham chiếu

Khóa ngoại mô tả việc một giá trị hoặc tập giá trị tham chiếu tới khóa được phép của một bảng khác. Trong ví dụ, `order_item.order_key` tham chiếu `sales_order.order_key`.

Cần phân biệt:

- Không có khóa tham chiếu do quan hệ là tùy chọn.
- Có khóa nhưng không tìm thấy thực thể đích.
- Có nhiều bản ghi đích ở khóa được kỳ vọng duy nhất.

Ba tình huống có ý nghĩa và cách xử lý khác nhau.

### 6.1. Khóa ngoại không tự làm quan hệ bắt buộc

Nếu `sales_order.customer_key` được phép `NULL`, một đơn chưa xác định khách có thể hợp lệ. Ràng buộc khóa ngoại không tự biến cột đó thành bắt buộc.

Nếu quan hệ bắt buộc, cần cả điều kiện không rỗng và tham chiếu hợp lệ. Với khóa ghép, phải hiểu cách bộ máy xử lý các thành phần rỗng; nên quy định rõ trường hợp thiếu một phần thay vì dựa vào giả định mặc định của công cụ.

### 6.2. Dữ liệu đến muộn

Trong pipeline phân tích, đơn có thể đến trước bản ghi khách. Nếu quan hệ nguồn thực sự hợp lệ, việc chưa tìm thấy tham chiếu tại lần nạp hiện tại có thể là vấn đề thứ tự giao dữ liệu.

Các lựa chọn có thể là chờ, cách ly, ghi trạng thái chưa khớp hoặc dùng một biểu diễn chưa biết được thiết kế rõ. Phải theo dõi và đối soát lại; không nên bỏ khóa gốc hoặc điền ngẫu nhiên một khách để vượt kiểm tra.

Đối với bảng chiều có lịch sử, khóa nguồn có thể khớp nhiều phiên bản. Cần chọn phiên bản theo thời gian có hiệu lực hoặc sử dụng khóa phiên bản phù hợp; chỉ nối theo ID nghiệp vụ có thể nhân dòng.

## 7. Các loại ràng buộc cần thiết kế

| Loại ràng buộc | Ví dụ | Cách kiểm soát có thể dùng |
| --- | --- | --- |
| Không rỗng | Đơn phải có khóa nguồn | `NOT NULL` hoặc kiểm tra dữ liệu |
| Duy nhất | Một dòng mỗi định danh đơn hiện hành | `PRIMARY KEY`, `UNIQUE`, kiểm tra grain |
| Miền giá trị | Số lượng nguyên dương, trạng thái thuộc tập cho phép | Kiểu, `CHECK`, kiểm tra miền |
| Tham chiếu | Dòng hàng phải gắn với đơn tồn tại | `FOREIGN KEY` hoặc đối soát quan hệ |
| Giữa các cột | Thời điểm kết thúc không trước bắt đầu | `CHECK` phù hợp hoặc kiểm tra dữ liệu |
| Giữa nhiều dòng | Mỗi đơn đã thanh toán có ít nhất một dòng hàng | Truy vấn kiểm tra, cơ chế nghiệp vụ phù hợp |
| Theo thời gian | Các khoảng hiệu lực không chồng lấn ngoài quy tắc | Kiểm tra khoảng hoặc cơ chế nền tảng hỗ trợ |
| Vòng đời | Không chuyển từ trạng thái kết thúc về trạng thái trước nếu không được phép | Xử lý chuyển trạng thái và kiểm tra lịch sử |

Không phải mọi quy tắc đều được biểu diễn tốt bằng một khai báo SQL trên một dòng. Cần phân biệt quy tắc có thể ngăn ngay lúc ghi với quy tắc được phát hiện trong pipeline và điều kiện công bố.

### 7.1. CHECK và NULL

Trong ngữ nghĩa SQL thông dụng, `CHECK` không loại dòng chỉ vì biểu thức cho `UNKNOWN`. Vì vậy:

```sql
amount_vnd DECIMAL(18, 0) CHECK (amount_vnd > 0)
```

chưa đủ để nói số tiền bắt buộc phải có. Cần thêm `NOT NULL` nếu đó là hợp đồng:

```sql
amount_vnd DECIMAL(18, 0) NOT NULL CHECK (amount_vnd > 0)
```

Đồng thời cần xác nhận nền tảng thực sự thực thi khai báo. Trong một số môi trường phân tích, một số ràng buộc có thể chỉ là metadata hoặc không được hỗ trợ theo cách tương tự cơ sở dữ liệu giao dịch.

### 7.2. UNIQUE và giá trị thiếu

Cách xử lý `NULL` trong ràng buộc duy nhất có thể khác theo nền tảng và cách khai báo. Nếu khóa nghiệp vụ bắt buộc, quy tắc phải nêu cả không rỗng lẫn duy nhất, không dựa vào việc có một chữ `UNIQUE` là đủ.

Tương tự, những quy tắc so sánh chuỗi có thể phụ thuộc phân biệt hoa thường, khoảng trắng hoặc collation. Nếu hai mã nguồn chỉ khác kiểu chữ có được coi là một hay không, phải xác định trước khi chọn biểu diễn và kiểm tra.

## 8. DDL minh họa cho mô hình bán hàng

Đoạn SQL sau dùng cú pháp quan hệ phổ biến để minh họa. Cần điều chỉnh kiểu và hỗ trợ ràng buộc theo bộ máy. Các khóa thay thế được cấp bởi cơ chế ngoài đoạn DDL; ví dụ không quy định cách sinh số.

Trong phạm vi này, tiền dùng VND với số nguyên đơn vị; số lượng là số nguyên dương. Dữ liệu hoàn tiền và những nghiệp vụ điều chỉnh khác cần mô hình riêng nếu được đưa vào phạm vi.

```sql
CREATE TABLE customer (
    customer_key BIGINT NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_customer_id VARCHAR(100) NOT NULL,
    display_name VARCHAR(200),
    PRIMARY KEY (customer_key),
    UNIQUE (source_system, source_customer_id)
);

CREATE TABLE product (
    product_key BIGINT NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_product_id VARCHAR(100) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    PRIMARY KEY (product_key),
    UNIQUE (source_system, source_product_id)
);

CREATE TABLE sales_order (
    order_key BIGINT NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_order_id VARCHAR(100) NOT NULL,
    customer_key BIGINT,
    created_at_utc TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (order_key),
    UNIQUE (source_system, source_order_id),
    FOREIGN KEY (customer_key) REFERENCES customer (customer_key),
    CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_item (
    order_key BIGINT NOT NULL,
    line_id INTEGER NOT NULL,
    product_key BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_vnd DECIMAL(18, 0) NOT NULL,
    PRIMARY KEY (order_key, line_id),
    FOREIGN KEY (order_key) REFERENCES sales_order (order_key),
    FOREIGN KEY (product_key) REFERENCES product (product_key),
    CHECK (line_id > 0),
    CHECK (quantity > 0),
    CHECK (unit_price_vnd >= 0)
);

CREATE TABLE payment (
    payment_key BIGINT NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_payment_id VARCHAR(100) NOT NULL,
    order_key BIGINT NOT NULL,
    amount_vnd DECIMAL(18, 0) NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (payment_key),
    UNIQUE (source_system, source_payment_id),
    FOREIGN KEY (order_key) REFERENCES sales_order (order_key),
    CHECK (amount_vnd > 0),
    CHECK (status IN ('PENDING', 'CAPTURED', 'FAILED'))
);
```

`created_at_utc` là timestamp được lưu theo hợp đồng UTC; tên cột không tự chuyển hoặc xác thực múi giờ. Adapter nguồn và bước chuẩn hóa phải bảo đảm quy ước đó.

DDL chưa bảo đảm mọi quy tắc nghiệp vụ. Nó chưa nói thời gian trạng thái có hợp lệ hay không, đơn `PAID` có dòng hàng chưa hoặc khoản thanh toán có được chuyển trạng thái đúng vòng đời không.

### 8.1. Bảng liên kết khuyến mại

Giả sử mỗi khuyến mại chỉ được gán một lần cho một đơn trong mô hình hiện hành:

```sql
CREATE TABLE promotion (
    promotion_key BIGINT NOT NULL,
    promotion_code VARCHAR(100) NOT NULL,
    PRIMARY KEY (promotion_key),
    UNIQUE (promotion_code)
);

CREATE TABLE order_promotion (
    order_key BIGINT NOT NULL,
    promotion_key BIGINT NOT NULL,
    PRIMARY KEY (order_key, promotion_key),
    FOREIGN KEY (order_key) REFERENCES sales_order (order_key),
    FOREIGN KEY (promotion_key) REFERENCES promotion (promotion_key)
);
```

Tính duy nhất của `promotion_code` là một giả định phạm vi cần được xác nhận. Nếu mã chỉ duy nhất theo thương hiệu hoặc thời gian, mô hình cần thành phần định danh phù hợp.

Nếu cần lưu nhiều lần gán hoặc hủy gán theo thời gian, grain của bảng liên kết thay đổi. Khi đó phải thêm định danh hoặc khoảng hiệu lực cần thiết và kiểm tra lịch sử, thay vì giữ khóa ghép hiện tại rồi làm mất những lần thay đổi hợp lệ.

## 9. Ví dụ dữ liệu để kiểm tra mô hình

Xét hai đơn có những dòng hàng sau:

| order_key | line_id | product_key | quantity | unit_price_vnd |
| --- | ---: | ---: | ---: | ---: |
| 2001 | 1 | 10 | 2 | 50.000 |
| 2001 | 2 | 20 | 1 | 30.000 |
| 2002 | 1 | 10 | 1 | 48.000 |

Giá trị dòng hàng:

- Đơn 2001: `2 × 50.000 + 1 × 30.000 = 130.000 VND`.
- Đơn 2002: `1 × 48.000 = 48.000 VND`.

Việc sản phẩm 10 có hai đơn giá khác nhau giữa các giao dịch không tự là lỗi. Đơn giá thuộc dòng hàng tại giao dịch theo mô hình.

Giả sử khoản thanh toán được ghi:

| payment_key | order_key | amount_vnd | status |
| --- | --- | ---: | --- |
| 5001 | 2001 | 80.000 | CAPTURED |
| 5002 | 2001 | 50.000 | CAPTURED |
| 5003 | 2002 | 48.000 | CAPTURED |

Một đơn có hai khoản thanh toán là hợp lệ. Nếu đặt `UNIQUE(order_key)` trên bảng `payment`, mô hình sẽ ngăn tình huống đã được nghiệp vụ cho phép.

Nếu nối dòng hàng với thanh toán trực tiếp theo đơn, đơn 2001 có hai dòng hàng và hai khoản thanh toán, tạo bốn dòng kết quả. Cộng số tiền mà không xử lý grain sẽ nhân giá trị. Quan hệ đúng trong mô hình vẫn cần được sử dụng đúng khi truy vấn.

## 10. Kiểm tra các ràng buộc trong pipeline

Khi nền tảng không thực thi một ràng buộc hoặc dữ liệu đang ở lớp tiếp nhận chưa hợp lệ, có thể dùng kiểm tra theo hợp đồng. Thời điểm kiểm tra và cách phản ứng phải được xác định.

### 10.1. Khóa nguồn bị lặp

```sql
SELECT
    source_system,
    source_order_id,
    COUNT(*) AS row_count
FROM sales_order
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;
```

Cần kiểm tra riêng trường bắt buộc bị `NULL` hoặc không hợp lệ. Một khóa rỗng chỉ xuất hiện một lần vẫn có thể vi phạm hợp đồng.

### 10.2. Có khóa khách nhưng không có tham chiếu

```sql
SELECT o.order_key, o.customer_key
FROM sales_order AS o
LEFT JOIN customer AS c
    ON o.customer_key = c.customer_key
WHERE o.customer_key IS NOT NULL
  AND c.customer_key IS NULL;
```

Truy vấn giả định `customer.customer_key` không rỗng và duy nhất. Các đơn không có khóa khách không bị đánh dấu ở đây vì quan hệ khách là tùy chọn trong mô hình. Nếu nguồn thiếu khóa ngoài phạm vi được phép, cần một quy tắc khác để phân loại.

### 10.3. Đơn PAID không có dòng hàng

```sql
SELECT o.order_key
FROM sales_order AS o
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM order_item AS i
      WHERE i.order_key = o.order_key
  );
```

Một khóa ngoại từ dòng hàng đến đơn không phát hiện được đơn không có dòng hàng: nó chỉ kiểm tra những dòng con đang tồn tại. Quy tắc tối thiểu số dòng con cần kiểm soát riêng.

### 10.4. Vi phạm miền giá trị có thể bị che bởi NULL

```sql
SELECT order_key, line_id
FROM order_item
WHERE quantity IS NULL
   OR quantity <= 0
   OR unit_price_vnd IS NULL
   OR unit_price_vnd < 0;
```

Nếu chỉ viết `quantity <= 0`, giá trị `NULL` không qua điều kiện `WHERE` theo logic ba giá trị. Kiểm tra phải thể hiện đầy đủ điều kiện bắt buộc và miền cho phép.

### 10.5. Kết quả kiểm tra cần có chủ sở hữu

Dòng không khớp tham chiếu có thể được chờ hoặc cách ly; trạng thái ngoài tập có thể cần dừng công bố; một vấn đề không nghiêm trọng có thể cho phép công bố kèm trạng thái theo quy tắc đã thống nhất.

Không nên chỉ đếm lỗi rồi bỏ qua. Cần biết sản phẩm nào bị ảnh hưởng, ai xử lý, khi nào đối soát lại và dữ liệu đã công bố có cần sửa không.

## 11. Phạm vi duy nhất trong dữ liệu nhiều nguồn và nhiều tenant

Giả sử hệ thống A và hệ thống B đều có `source_order_id = '1001'`. Nếu mô hình gộp nguồn mà chỉ dùng chuỗi ID này để nối, hai đơn khác nhau có thể bị coi là một.

Có thể cần khóa nghiệp vụ:

```text
(source_system, source_order_id)
```

Nếu trong một hệ thống, ID lại được cấp riêng cho từng tenant:

```text
(source_system, tenant_id, source_order_id)
```

Khi dùng khóa thay thế toàn nền tảng, ánh xạ từ khóa nguồn đầy đủ sang khóa thay thế vẫn phải duy nhất và có thể truy vết. Không được bỏ `tenant_id` ở bước nối chỉ vì phía đích đã có một ID số trông giống nhau.

### 11.1. Tham chiếu ghép phải giữ đủ phạm vi

Một bảng con lưu khóa nguồn cần tham chiếu bằng toàn bộ tập thành phần cần nhận diện đối tượng. Nếu nguồn cha duy nhất theo tenant nhưng bảng con chỉ giữ ID đơn, có thể không còn đủ thông tin để xác định đúng đơn.

Đây là vấn đề hợp đồng nguồn và thiết kế mô hình. Việc chọn một dòng bằng `ROW_NUMBER` không sửa được thông tin định danh đã thiếu.

### 11.2. Hợp nhất thực thể là quyết định riêng

Việc hai hồ sơ khách có cùng email không tự cho phép gộp thành một khách. Cần quy tắc nhận diện, nguồn có thẩm quyền, cách xử lý xung đột và lịch sử ánh xạ khi yêu cầu cần đến.

Khóa kỹ thuật giúp nhận diện dòng; nó không tự giải quyết mọi câu hỏi về một người hoặc một tổ chức trong thế giới thực.

## 12. Thay đổi theo thời gian và mô hình phiên bản

Nếu chỉ cần trạng thái hiện hành, khóa `order_key` có thể duy nhất trong bảng đó. Nếu giữ nhiều phiên bản, phải xác định grain mới, chẳng hạn một dòng mỗi đơn và phiên bản nguồn.

Có thể có cả:

- Bảng lịch sử thay đổi với khóa phiên bản phù hợp.
- Bảng hiện hành với một dòng mỗi đơn.
- Snapshot ở những mốc công bố khi sản phẩm cần tái hiện quá khứ.

Không nên vô hiệu hóa kiểm tra duy nhất của bảng hiện hành để cho phép nạp lịch sử mà chưa đổi hợp đồng. Điều đó khiến người dùng không biết bảng đang đại diện cho một thực thể hay nhiều trạng thái.

Tương tự, bảng khách có nhiều phiên bản thuộc tính cần phân biệt khóa thực thể với khóa phiên bản. Một đơn có thể cần tham chiếu phiên bản tại ngày giao dịch hoặc dùng quan hệ hiệu lực được kiểm soát; lựa chọn phụ thuộc câu hỏi phân tích.

## 13. Mô hình logic và triển khai trên kho dữ liệu, lakehouse

Mô hình logic xác định ý nghĩa, grain, khóa và ràng buộc. Triển khai vật lý bổ sung cách lưu, phân vùng, sắp xếp, tính toán và cơ chế cập nhật.

Một nền tảng có thể không cưỡng chế khóa chính hoặc khóa ngoại như cơ sở dữ liệu giao dịch. Khi đó cần kiểm tra ở lớp xử lý và điều kiện công bố, cùng metadata để người dùng hiểu hợp đồng. Ngược lại, nếu một bộ máy dùng khai báo ràng buộc để tối ưu, khai báo không đúng thực tế còn có thể gây hành vi ngoài mong đợi theo cách sử dụng của bộ máy.

Trong dbt, các kiểm tra không rỗng, duy nhất, quan hệ và quy tắc bổ sung có thể hỗ trợ xác minh mô hình theo khả năng môi trường. Với Spark, những kiểm tra tương đương có thể được đặt trong luồng xử lý và đối soát đầu ra.

DataOps giúp quản lý phiên bản mô hình, kiểm tra thay đổi và quan sát sau triển khai. Khi đổi khóa hoặc grain, cần phân tích lineage để biết phép nối, chỉ số và bên sử dụng nào bị ảnh hưởng. Đây có thể là thay đổi hợp đồng cần kế hoạch chuyển đổi, không chỉ là đổi tên cột.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Có cột ID là đã có khóa tốt | Phải xác minh grain, phạm vi duy nhất và vòng đời |
| Khóa thay thế loại bỏ nhu cầu khóa nguồn | Vẫn cần ánh xạ, chống nạp trùng và truy vết |
| Email luôn xác định duy nhất một khách | Có thể thiếu, đổi hoặc được chia sẻ |
| Khóa ngoại khiến quan hệ bắt buộc | Cần kiểm soát không rỗng nếu quan hệ bắt buộc |
| Một đơn chỉ được có một sản phẩm cùng mã | Có thể có nhiều dòng hợp lệ theo giá hoặc điều kiện |
| Quan hệ nhiều đối nhiều chỉ cần đặt một khóa ngoại | Thường cần bảng liên kết và grain rõ |
| CHECK số dương tự loại NULL | Cần hiểu logic SQL và thêm điều kiện không rỗng |
| Khai báo ràng buộc nghĩa là dữ liệu đã được kiểm soát | Phải xác minh nền tảng có thực thi và pipeline có kiểm tra |
| Dữ liệu hiện hành thay thế mọi lịch sử | Câu hỏi theo thời điểm có thể cần phiên bản hoặc snapshot riêng |

## 15. Bài tập tự đánh giá

Một nền tảng nhận đơn từ hai ứng dụng A và B. Mỗi ứng dụng cấp ID đơn riêng cho từng cửa hàng. Một đơn có thể có nhiều dòng cùng sản phẩm; một khoản thanh toán có thể được phân bổ cho nhiều đơn. Khách có thể chưa được nhận diện khi đặt hàng. Nhóm hiện đề xuất dùng `order_id` làm khóa chung, `(order_id, product_id)` làm khóa dòng và một cột `order_id` trong bảng thanh toán.

Hãy thực hiện:

1. Xác định grain của đơn, dòng hàng, khoản thanh toán và quan hệ phân bổ.
2. Đề xuất phạm vi khóa nghiệp vụ của đơn và cách dùng khóa thay thế nếu cần.
3. Giải thích vì sao khóa dòng hàng được đề xuất có thể sai.
4. Mô tả quan hệ khách-đơn và thanh toán-đơn.
5. Nêu ràng buộc cho bảng phân bổ thanh toán và một quy tắc cần kiểm tra giữa nhiều dòng.
6. Viết một kiểm tra để phát hiện tham chiếu không hợp lệ hoặc khóa trùng.

**Gợi ý tự đối chiếu:** khóa đơn phải xét cả ứng dụng, cửa hàng và ID theo phạm vi nguồn đã nêu; cần xác minh các thành phần này có đủ và ổn định không. Dòng hàng cần định danh dòng trong đơn, không chỉ mã sản phẩm. Quan hệ khách là tùy chọn trong tình huống. Thanh toán-đơn là nhiều đối nhiều nên cần bảng phân bổ có grain, khóa và số tiền hoặc trọng số phù hợp. Quy tắc tổng phân bổ không vượt hoặc bằng số được phép phải được xác định theo nghiệp vụ và kiểm tra trên nhiều dòng; không tự cho rằng một khóa ngoại là đủ. Mọi khóa nguồn, khóa thay thế và quan hệ phải giữ đủ phạm vi khi đọc, nối và đối soát.
