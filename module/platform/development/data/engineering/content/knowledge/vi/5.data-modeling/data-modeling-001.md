# Xây dựng mô hình khái niệm, logic và vật lý

Một sơ đồ có nhiều bảng chưa chắc đã giải thích được dữ liệu đại diện cho điều gì. Một bộ DDL chạy thành công cũng chưa bảo đảm khóa đúng, lịch sử được giữ đúng hoặc chỉ số không bị nhân khi join. Thiết kế mô hình dữ liệu cần nối nghĩa nghiệp vụ với cấu trúc và cách triển khai.

Ba mức khái niệm, logic và vật lý giúp thảo luận những quyết định khác nhau mà vẫn giữ được liên hệ giữa chúng. Trong Data Engineering, các mô hình định hướng luồng thu thập và biến đổi, cấu trúc kho dữ liệu hoặc lakehouse, kiểm tra chất lượng, lineage và cách vận hành. dbt, Spark cùng các thực hành DataOps hỗ trợ triển khai và duy trì mô hình; chúng không thay thế việc xác định đúng thực thể, mức chi tiết và ngữ nghĩa.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt câu hỏi mà mô hình khái niệm, logic và vật lý cần trả lời.
- Xây thực thể, quan hệ, cardinality và tính tùy chọn từ nhu cầu nghiệp vụ.
- Xác định mức chi tiết, khóa, thuộc tính và quy tắc toàn vẹn ở mức logic.
- Chuyển mô hình logic sang bảng, kiểu dữ liệu và cấu trúc lưu trữ phù hợp nền tảng.
- Giữ tính nhất quán giữa mô hình nguồn, mô hình tích hợp và mô hình phục vụ phân tích.
- Kiểm chứng mô hình bằng ví dụ dữ liệu, truy vấn sử dụng và tình huống thay đổi.

## 2. Ba mức mô hình và những câu hỏi khác nhau

| Mức | Câu hỏi chính | Nội dung điển hình | Người cần tham gia |
|---|---|---|---|
| Khái niệm | Nghiệp vụ có những đối tượng nào và chúng liên quan thế nào? | Thực thể, quan hệ, khái niệm, cardinality và quy tắc cốt lõi | Chủ sở hữu nghiệp vụ, chuyên gia miền, nhóm dữ liệu |
| Logic | Dữ liệu cần được tổ chức chính xác ra sao để biểu diễn nghiệp vụ? | Thuộc tính, mức chi tiết, khóa, quan hệ, miền giá trị, lịch sử và ràng buộc | Data Engineer, người mô hình hóa và người sử dụng dữ liệu |
| Vật lý | Triển khai mô hình đó trên hệ thống cụ thể như thế nào? | Bảng, cột, kiểu, chỉ mục, phân vùng, tổ chức tệp, quyền và kiểm soát thực thi | Nhóm dữ liệu, nền tảng và vận hành |

Đây là ba góc nhìn liên kết, không phải ba tài liệu làm một lần rồi bỏ. Khi phát hiện một quan hệ sai ở mức vật lý, có thể phải quay lại logic hoặc khái niệm. Khi nghiệp vụ đổi cách định nghĩa đơn hàng, các mức phía sau phải được xem xét lại.

Mô hình logic có thể là quan hệ chuẩn hóa, mô hình chiều hoặc một cách biểu diễn khác phù hợp mục tiêu. “Logic” không có nghĩa bắt buộc chuẩn hóa; “vật lý” cũng không có nghĩa được tự đổi nghĩa nghiệp vụ để tối ưu.

## 3. Bối cảnh xuyên suốt: phân tích đơn hàng

Một doanh nghiệp cần dữ liệu để trả lời:

- Có bao nhiêu đơn được tạo theo ngày và kênh bán?
- Sản phẩm nào xuất hiện trong các đơn hợp lệ?
- Giá trị đặt hàng và giá trị thanh toán thành công khác nhau bao nhiêu?
- Một đơn có bao nhiêu lần thử thanh toán?

Phạm vi học tập được thống nhất:

1. Một đơn thuộc một hệ thống nguồn và có mã đơn duy nhất trong nguồn đó.
2. Đơn có thể không gắn với khách hàng đã đăng ký, chẳng hạn mua không đăng nhập.
3. Một đơn hoàn chỉnh có ít nhất một dòng hàng; mỗi dòng tham chiếu một sản phẩm.
4. Một sản phẩm có thể xuất hiện nhiều lần trong cùng đơn nếu thuộc các dòng khác nhau.
5. Một đơn có thể chưa có lần thử thanh toán hoặc có nhiều lần thử. Mỗi lần thử trong mô hình này chỉ thuộc một đơn.
6. Giá và giảm giá trên dòng hàng là giá trị được ghi nhận khi đặt, không lấy lại từ giá hiện tại của sản phẩm.
7. Ví dụ chỉ dùng VND. Giá trị dòng bằng số lượng nhân đơn giá trừ giảm giá dòng; chưa xét thuế, phí giao hàng và hoàn trả.
8. Trạng thái đầu đơn và trạng thái thanh toán là hai khái niệm khác nhau.

Các quy tắc trên giới hạn ví dụ. Nếu một khoản thanh toán có thể được phân bổ cho nhiều đơn hoặc có hoàn trả, cần mở rộng mô hình; không ép chúng vào quan hệ đã giả định.

## 4. Xây dựng mô hình khái niệm

### 4.1. Tìm thực thể từ câu hỏi và sự kiện nghiệp vụ

Các đối tượng cần phân biệt trong ví dụ:

- **Khách hàng:** đối tượng mua đã được định danh trong phạm vi nguồn.
- **Đơn hàng:** một lần đặt hàng.
- **Dòng hàng:** một dòng sản phẩm với số lượng và giá được ghi nhận trong đơn.
- **Sản phẩm:** đối tượng được bán và có thông tin mô tả.
- **Lần thử thanh toán:** một lần yêu cầu thanh toán, có thể thành công hoặc thất bại.

Không phải mọi danh từ đều phải thành thực thể. Kênh bán có thể bắt đầu là thuộc tính với miền giá trị kiểm soát; nếu cần chủ sở hữu, lịch sử và nhiều thuộc tính riêng, có thể trở thành thực thể tham chiếu.

Cũng không nên gộp “đơn” và “lần thanh toán” chỉ vì hiện tại mỗi đơn thường thanh toán một lần. Quy tắc đã cho phép thử lại, nên đây là hai đối tượng khác nhau.

### 4.2. Cardinality và tính tùy chọn

```mermaid
erDiagram
    CUSTOMER o|--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : appears_in
    SALES_ORDER ||--o{ PAYMENT_ATTEMPT : has
```

Đọc sơ đồ theo quy tắc:

- Một khách hàng có thể có không hoặc nhiều đơn; một đơn có không hoặc một khách hàng đã đăng ký.
- Một đơn hoàn chỉnh có một hoặc nhiều dòng; mỗi dòng thuộc đúng một đơn.
- Một sản phẩm có thể chưa có dòng bán nào hoặc có nhiều dòng; mỗi dòng tham chiếu đúng một sản phẩm.
- Một đơn có không hoặc nhiều lần thử thanh toán; mỗi lần thử thuộc đúng một đơn.

Tính tùy chọn cần được xác định ở cả hai chiều. “Một khách hàng có nhiều đơn” chưa nói rõ khách hàng chưa mua có được tồn tại không hoặc đơn khách vãng lai được biểu diễn thế nào.

### 4.3. Ghi quy tắc cùng sơ đồ

Sơ đồ quan hệ không thể hiện đầy đủ mọi điều. Cần mô tả riêng:

- Phạm vi duy nhất của mã đơn là theo nguồn.
- Một đơn hoàn chỉnh phải có ít nhất một dòng hàng.
- Giá dòng được giữ theo thời điểm đặt.
- Thanh toán thất bại không đóng góp vào tiền đã thanh toán thành công.
- Dữ liệu có thể đến không theo thứ tự; lớp gốc có thể tạm có đầu đơn mà chưa có chi tiết.

Quy tắc “đơn hoàn chỉnh có dòng hàng” áp dụng cho sản phẩm đã được công bố là hoàn chỉnh. Lớp thu thập có thể giữ trạng thái tạm thời để chờ dữ liệu, nhưng phải theo dõi và không được trình bày nó như đầu ra đã đạt quy tắc này.

## 5. Xây dựng mô hình logic

### 5.1. Bắt đầu bằng mức chi tiết — grain

Mức chi tiết trả lời “một dòng đại diện cho điều gì?”. Với ví dụ:

| Quan hệ logic | Mức chi tiết |
|---|---|
| Customer | Một khách hàng trong một nguồn |
| Product | Một sản phẩm trong một nguồn |
| SalesOrder | Một đơn trong một nguồn, theo trạng thái công bố hiện tại |
| OrderLine | Một dòng có số thứ tự trong một đơn |
| PaymentAttempt | Một lần thử thanh toán trong một nguồn |

Câu “bảng chứa đơn hàng” chưa đủ nếu có thể chứa nhiều phiên bản của một đơn. Mô hình hiện tại ở đây là trạng thái hiện tại. Nếu cần lịch sử, phải quy định cách giữ phiên bản hoặc sự kiện, cùng khóa và thời điểm hiệu lực.

### 5.2. Xác định khóa theo phạm vi thật

Vì mã có thể trùng giữa các nguồn, khóa logic phù hợp là:

| Quan hệ | Khóa ứng viên được chọn |
|---|---|
| Customer | `(source_system, customer_id)` |
| Product | `(source_system, product_id)` |
| SalesOrder | `(source_system, order_id)` |
| OrderLine | `(source_system, order_id, line_no)` |
| PaymentAttempt | `(source_system, payment_attempt_id)` |

`product_id` không phải khóa dòng hàng: cùng sản phẩm có thể xuất hiện ở hai dòng của một đơn. Mã lần thử thanh toán phải có phạm vi duy nhất được xác nhận; nếu nguồn chỉ bảo đảm duy nhất trong đơn, khóa phải bổ sung `order_id`.

Có thể thêm khóa thay thế — surrogate key — để thuận tiện liên kết hoặc quản lý lịch sử. Nó không loại bỏ nhu cầu kiểm soát khóa nghiệp vụ. Hai dòng trùng khóa nghiệp vụ vẫn có thể được cấp hai khóa thay thế khác nhau nếu không có kiểm tra.

Việc nhận diện cùng một người giữa hai nguồn là một bài toán riêng. `(source_system, customer_id)` phân biệt bản ghi nguồn, chưa chứng minh đã hợp nhất danh tính khách hàng trên toàn doanh nghiệp.

### 5.3. Thuộc tính và miền giá trị

| Quan hệ | Thuộc tính chính | Quy tắc đáng chú ý |
|---|---|---|
| Customer | Khóa, tên hiển thị và thông tin được phép dùng | Trường nhạy cảm cần phân loại và giới hạn truy cập |
| Product | Khóa, tên, nhóm sản phẩm hiện tại | Giá hiện tại không thay thế giá trong giao dịch |
| SalesOrder | Khóa, khách hàng tùy chọn, thời điểm tạo, kênh, trạng thái | Thời điểm là instant; ngày nghiệp vụ theo quy tắc múi giờ |
| OrderLine | Khóa, sản phẩm, số lượng, đơn giá VND, giảm giá VND | Số lượng dương trong phạm vi chưa có hoàn trả |
| PaymentAttempt | Khóa, đơn, thời điểm thử, trạng thái, số tiền VND | Không đồng nhất trạng thái lần thử với trạng thái đơn |

Miền giá trị gồm kiểu ý nghĩa và giới hạn: số lượng nguyên dương, tiền không âm, trạng thái thuộc tập đã thống nhất. `VARCHAR(20)` chỉ giới hạn kỹ thuật độ dài, chưa mô tả nghĩa của `paid` hoặc `canceled`.

Các trường thời gian cần phân biệt thời điểm nghiệp vụ, thời điểm nguồn cập nhật và thời điểm nền tảng tiếp nhận. Đừng dùng một cột `date` để thay cho mọi mốc này.

### 5.4. Quan hệ và khóa ngoại logic

- SalesOrder tham chiếu Customer trong cùng nguồn khi có `customer_id`.
- OrderLine tham chiếu SalesOrder và Product trong cùng nguồn.
- PaymentAttempt tham chiếu SalesOrder trong cùng nguồn.

Cần xác định hành vi khi tham chiếu chưa đến. Có thể chờ, cách ly hoặc dùng một trạng thái chưa xác định theo thiết kế. Tự động bỏ dòng chi tiết vì chưa thấy sản phẩm sẽ tạo thiếu dữ liệu nếu sản phẩm đến sau.

Không nên xóa đơn kéo theo xóa mọi lịch sử phân tích một cách ngầm định. Hành vi xóa phải theo yêu cầu dữ liệu, lưu giữ và quyền sử dụng; cơ chế cascade trong DDL không thay thế quyết định đó.

### 5.5. Chuẩn hóa và dữ liệu dẫn xuất

Trong mô hình logic đang chọn, thông tin sản phẩm nằm ở Product; giá tại giao dịch nằm ở OrderLine. Đây là hai nghĩa khác nhau dù có thể cùng được gọi là “giá sản phẩm”.

Có thể tính:

```text
line_amount_vnd = quantity × unit_price_vnd - line_discount_vnd
order_item_amount_vnd = tổng line_amount_vnd của một đơn
```

Nếu lưu cả tổng và thành phần, cần biết bên nào là nguồn tham chiếu, thời điểm cập nhật và cách đối soát. Dữ liệu dẫn xuất không bị cấm, nhưng tạo thêm trách nhiệm nhất quán.

Chuẩn hóa giúp hạn chế một số dạng lặp và bất nhất; nó không tự làm mô hình phù hợp mọi truy vấn phân tích. Nhu cầu BI có thể dẫn tới một mô hình chiều riêng với fact và dimension.

### 5.6. Mô hình chiều là một lựa chọn logic

Ví dụ, lớp phục vụ có thể có một fact một dòng/dòng hàng, liên kết tới dimension ngày, sản phẩm, khách hàng và kênh. Một fact khác giữ lần thử thanh toán.

Đổi từ mô hình quan hệ tích hợp sang fact/dimension là một quyết định mô hình logic có liên quan đến truy vấn và lịch sử. Nó không chỉ là đổi tên bảng hoặc thêm chỉ mục ở mức vật lý.

Cần tránh join trực tiếp hai fact có nhiều dòng/đơn rồi cộng chỉ số. Tổng hợp về cùng mức cần dùng hoặc truy vấn từng fact qua các chiều phù hợp. Một mô hình chiều vẫn phải công bố grain của từng fact.

## 6. Xây dựng mô hình vật lý trên một nền tảng cụ thể

### 6.1. Các quyết định vật lý

Từ mô hình logic, nhóm quyết định:

- Tên bảng/cột và kiểu dữ liệu cụ thể.
- Khóa, ràng buộc và cơ chế thực thi.
- Chỉ mục hoặc cách tổ chức dữ liệu phục vụ truy cập.
- Phân vùng, kích thước tệp và bảo trì nếu nền tảng cần.
- Cơ chế nạp, hợp nhất, công bố và lưu lịch sử.
- Quyền, thời hạn giữ và metadata.
- Cách đáp ứng tải đọc, ghi và đồng thời.

Phải biết nền tảng hỗ trợ và thực thi điều gì. Một số hệ phân tích có thể khai báo khóa nhưng không thực thi như cơ sở dữ liệu quan hệ; khi đó pipeline cần kiểm tra và cổng công bố phù hợp. Tài liệu logic vẫn phải giữ quy tắc dù engine không trực tiếp cưỡng chế được.

### 6.2. Ví dụ DDL PostgreSQL

DDL sau minh họa một cách triển khai mô hình trạng thái hiện tại. Ví dụ dùng tên sản phẩm và khách hàng tối thiểu; không chứa dữ liệu cá nhân thật. Quyền, lịch sử và metadata nạp cần được thiết kế thêm theo dự án.

```sql
CREATE TABLE customer (
    source_system VARCHAR(50) NOT NULL,
    customer_id VARCHAR(100) NOT NULL,
    customer_name VARCHAR(200),
    PRIMARY KEY (source_system, customer_id)
);

CREATE TABLE product (
    source_system VARCHAR(50) NOT NULL,
    product_id VARCHAR(100) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    PRIMARY KEY (source_system, product_id)
);

CREATE TABLE sales_order (
    source_system VARCHAR(50) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    customer_id VARCHAR(100),
    ordered_at TIMESTAMPTZ NOT NULL,
    channel_code VARCHAR(50) NOT NULL,
    order_status VARCHAR(30) NOT NULL,
    PRIMARY KEY (source_system, order_id),
    FOREIGN KEY (source_system, customer_id)
        REFERENCES customer (source_system, customer_id)
);

CREATE TABLE order_line (
    source_system VARCHAR(50) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd DECIMAL(18, 0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    line_discount_vnd DECIMAL(18, 0) NOT NULL
        CHECK (line_discount_vnd >= 0),
    PRIMARY KEY (source_system, order_id, line_no),
    FOREIGN KEY (source_system, order_id)
        REFERENCES sales_order (source_system, order_id),
    FOREIGN KEY (source_system, product_id)
        REFERENCES product (source_system, product_id),
    CHECK (line_discount_vnd <= quantity * unit_price_vnd)
);

CREATE TABLE payment_attempt (
    source_system VARCHAR(50) NOT NULL,
    payment_attempt_id VARCHAR(100) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    attempted_at TIMESTAMPTZ NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    amount_vnd DECIMAL(18, 0) NOT NULL CHECK (amount_vnd >= 0),
    PRIMARY KEY (source_system, payment_attempt_id),
    FOREIGN KEY (source_system, order_id)
        REFERENCES sales_order (source_system, order_id)
);
```

`customer_id` cho phép null để biểu diễn khách không đăng nhập theo quy tắc đã chọn. Với khóa ngoại ghép mặc định trong PostgreSQL, dòng có `customer_id` null không bị yêu cầu tìm khách hàng tương ứng; nếu có mã thì cặp nguồn/mã phải khớp.

DDL chưa cưỡng chế mọi quy tắc. Ví dụ:

- Khóa ngoại từ dòng hàng tới đơn không buộc mỗi đơn phải có ít nhất một dòng hàng.
- Chưa kiểm soát miền trạng thái và các chuyển trạng thái được phép.
- Chưa kiểm tra tín hiệu nguồn, phiên bản cập nhật hoặc đầy đủ của một đơn.
- Chưa giữ lịch sử thay đổi.

Các phần đó cần ràng buộc phù hợp, bảng tham chiếu hoặc kiểm tra pipeline. Không được ghi “đã bảo đảm toàn vẹn nghiệp vụ” chỉ vì đã tạo khóa chính và khóa ngoại.

### 6.3. Chỉ mục và cấu trúc truy cập

Nếu thường truy vấn đơn theo nguồn và khoảng thời gian, có thể đánh giá một chỉ mục:

```sql
CREATE INDEX idx_sales_order_source_time
    ON sales_order (source_system, ordered_at);
```

Chỉ mục này là ứng viên, không phải yêu cầu áp dụng mặc định. Cần xem tỷ lệ dữ liệu được chọn, mẫu truy vấn, chi phí ghi, dung lượng và kế hoạch thực thi. Một tải đọc phần lớn lịch sử có thể không hưởng lợi như truy vấn phạm vi nhỏ.

Trong warehouse hoặc lakehouse, cách tối ưu có thể là tổ chức bảng, phân vùng, sắp xếp hoặc cơ chế khác. Chọn phân vùng theo một thuộc tính có quá nhiều giá trị có thể tạo nhiều phần nhỏ. Phải dựa trên tải truy cập, tăng trưởng và khả năng bảo trì thực tế.

### 6.4. Dữ liệu gốc, tích hợp và phục vụ

Không nhất thiết đặt ràng buộc của mô hình đã công bố lên dữ liệu gốc ngay khi tiếp nhận. Lớp gốc có thể giữ bản sao, nhiều phiên bản hoặc dòng chưa tham chiếu được để truy vết trong thời hạn được phép.

Lớp tích hợp thực hiện chuẩn hóa, chọn phiên bản và xử lý tham chiếu. Lớp phục vụ cung cấp mô hình đúng với câu hỏi phân tích. Mỗi lớp phải có hợp đồng riêng; không gọi một bảng nhiều sự kiện/đơn là “một dòng/đơn” chỉ vì downstream sẽ xử lý sau.

## 7. Giữ liên kết giữa ba mức

Một bảng truy vết giúp kiểm tra quyết định có bị mất khi triển khai không:

| Quy tắc khái niệm | Biểu diễn logic | Triển khai và kiểm tra vật lý |
|---|---|---|
| Mã đơn chỉ duy nhất trong nguồn | Khóa `(source_system, order_id)` | Khóa chính hoặc kiểm tra duy nhất cùng cổng công bố |
| Đơn có thể là khách không đăng nhập | Khách hàng của đơn là tùy chọn | Cột cho phép null và trạng thái liên kết rõ |
| Một đơn có nhiều dòng hàng | Grain một dòng/mỗi số dòng trong đơn | Khóa ghép và kiểm tra số dòng của đơn hoàn chỉnh |
| Giá giao dịch được giữ theo lúc đặt | Đơn giá ở OrderLine | Cột tiền cố định, không ghi đè từ Product hiện tại |
| Nhiều lần thử thanh toán cho một đơn | Quan hệ PaymentAttempt riêng | Khóa lần thử, khóa tham chiếu và quy tắc tính tiền |
| Ngày báo cáo theo múi giờ nghiệp vụ | Instant và quy tắc tính ngày riêng | Kiểu thời gian, tham số múi giờ và kiểm tra ranh giới |

Lineage dữ liệu hỗ trợ nhìn nguồn nào tạo ra bảng nào. Truy vết mô hình còn cần nối quy tắc nghiệp vụ với cột và kiểm tra. Hai loại liên kết bổ sung nhau khi điều tra số liệu sai hoặc thay đổi yêu cầu.

## 8. Kiểm chứng mô hình bằng dữ kiện và truy vấn

### 8.1. Dùng những tình huống nhỏ nhưng có sức phân biệt

Một bộ ví dụ hữu ích gồm:

- Khách hàng chưa có đơn.
- Đơn không gắn khách hàng.
- Cùng mã đơn ở hai nguồn khác nhau.
- Cùng sản phẩm xuất hiện ở hai dòng của cùng đơn.
- Đơn có một lần thanh toán thất bại rồi một lần thành công.
- Dòng hàng đến trước thông tin sản phẩm.
- Giá sản phẩm hiện tại đổi sau khi đơn đã tạo.

Các trường hợp này giúp phát hiện khóa thiếu, quan hệ sai và dữ liệu bị ghi đè. Một bộ mẫu chỉ chứa quan hệ một-một có thể khiến mô hình sai trông có vẻ đúng.

### 8.2. Thử câu hỏi sử dụng thực tế

Muốn tính tổng giá trị dòng hàng theo đơn:

```sql
SELECT
    source_system,
    order_id,
    SUM(quantity * unit_price_vnd - line_discount_vnd)
        AS order_item_amount_vnd
FROM order_line
GROUP BY source_system, order_id;
```

Muốn tính thanh toán thành công, phải dùng miền trạng thái đã thống nhất và tổng hợp PaymentAttempt riêng. Không join trực tiếp dòng hàng với mọi lần thử rồi cộng tiền: một đơn có 2 dòng và 3 lần thử có thể tạo 6 dòng trung gian.

Thử các truy vấn giúp phát hiện thuộc tính thiếu, quan hệ không đủ và nhu cầu mô hình phục vụ. Không nên hy sinh nghĩa nghiệp vụ chỉ để một truy vấn ngắn hơn; có thể tạo lớp tổng hợp có trách nhiệm rõ.

### 8.3. Kiểm tra thời gian và lịch sử

Nếu người dùng hỏi “nhóm sản phẩm tại thời điểm đặt” nhưng Product chỉ giữ nhóm hiện tại, mô hình chưa đủ. Có thể cần lịch sử thuộc tính hoặc ghi nhận thông tin cần thiết tại giao dịch, tùy quy tắc.

Nếu cần theo dõi mọi lần đổi trạng thái đơn, bảng SalesOrder trạng thái hiện tại không tự đáp ứng. Cần bảng sự kiện hoặc phiên bản với grain, khóa và thời gian hiệu lực rõ. Đây là thay đổi mô hình logic trước khi chọn cách lưu vật lý.

## 9. Quản lý mô hình khi yêu cầu thay đổi

### 9.1. Đánh giá đúng mức bị ảnh hưởng

| Thay đổi | Những phần cần xem lại |
|---|---|
| Thêm một chỉ mục để lọc nhanh hơn | Chủ yếu vật lý; kiểm tra chi phí và hành vi thực thi |
| Thay kiểu tiền từ số nguyên VND sang hỗ trợ nhiều loại tiền | Logic, đơn vị, khóa chỉ số, vật lý và quy tắc chuyển đổi |
| Một thanh toán có thể phân bổ cho nhiều đơn | Khái niệm, quan hệ logic và cách ghi phân bổ |
| Mã đơn được tái sử dụng theo năm | Phạm vi khóa logic và mọi quan hệ tham chiếu |
| Cần báo cáo theo nhóm sản phẩm lịch sử | Ngữ nghĩa thời gian, mô hình lịch sử và biến đổi |
| Chuyển từ một engine sang engine khác | Vật lý và các khả năng thực thi; kiểm chứng lại logic thời gian, số và giao dịch |

Thay nền tảng có thể bắt đầu là thay đổi vật lý nhưng vẫn cần đối chiếu ngữ nghĩa. Các engine có thể khác kiểu thời gian, độ chính xác, so sánh chuỗi hoặc mức thực thi ràng buộc.

### 9.2. Phiên bản hóa và triển khai

Mô hình, DDL, mã biến đổi, kiểm tra và tài liệu nên đi cùng quy trình thay đổi. Trước khi đổi khóa hoặc grain, xác định các bảng và ứng dụng phụ thuộc; chuẩn bị chuyển đổi, nạp bù và đối soát.

Một thay đổi tên cột có thể làm downstream hỏng dù nghĩa không đổi. Một thay đổi nghĩa nhưng giữ tên có thể nguy hiểm hơn vì pipeline vẫn chạy. Hợp đồng dữ liệu và DataOps phải xem cả cấu trúc lẫn ngữ nghĩa.

Khi dùng dbt, các mô hình và kiểm tra cần phản ánh grain đã công bố. Khi dùng Spark để nạp hoặc hợp nhất, khóa và quy tắc phiên bản phải giữ cùng nghĩa. Bộ điều phối không được công bố một lớp dữ liệu chưa đạt những ràng buộc bắt buộc của mô hình.

## 10. Bài tập xây dựng và phân loại mô hình

### 10.1. Đề bài

Một doanh nghiệp nhận dữ liệu từ hai nguồn `web` và `store`. Mỗi nguồn có thể có mã đơn `A100`; đây là hai đơn khác nhau. Một đơn có thể không có mã khách hàng. Đơn `web/A100` có hai dòng cùng sản phẩm P7 vì thuộc hai cấu hình mua khác nhau, và có một lần thanh toán thất bại rồi một lần thành công.

Nhóm đang đề xuất:

- Dùng riêng `order_id` làm khóa đơn.
- Dùng `(order_id, product_id)` làm khóa dòng hàng.
- Đưa `payment_status` và một `payment_amount` duy nhất vào bảng đơn, không giữ các lần thử.
- Lấy giá hiện tại của Product để tính lại giá trị mọi đơn cũ.
- Phân vùng bảng đơn theo ngày để truy vấn nhanh hơn.

Hãy trả lời:

1. Nêu thực thể và các quan hệ chính ở mức khái niệm.
2. Chỉ ra những đề xuất không phù hợp dữ kiện và sửa khóa hoặc cấu trúc logic tương ứng.
3. Phân biệt thay đổi logic với quyết định vật lý trong danh sách.
4. Nêu ba kiểm tra cần có trước khi công bố mô hình phân tích.
5. Nếu chỉ giữ trạng thái đơn hiện tại, có thể trả lời mọi câu hỏi về lịch sử trạng thái không?

### 10.2. Phần tự đối chiếu

**Câu 1:** Có Khách hàng, Đơn, Dòng hàng, Sản phẩm và Lần thử thanh toán. Khách hàng của đơn là tùy chọn; một đơn có nhiều dòng; một sản phẩm có thể xuất hiện trong nhiều dòng; một đơn có nhiều lần thử thanh toán.

**Câu 2:** Khóa đơn cần có `source_system` cùng `order_id`. Khóa dòng cần định danh dòng trong đơn, chẳng hạn `(source_system, order_id, line_no)`, vì cùng sản phẩm có thể lặp ở nhiều dòng. Lần thử thanh toán cần quan hệ riêng nếu yêu cầu giữ các lần thất bại và thành công. Giá giao dịch phải lấy từ dữ kiện đã ghi tại thời điểm đặt hoặc nguồn lịch sử phù hợp, không mặc định từ giá Product hiện tại.

Một bảng đơn vẫn có thể chứa trạng thái thanh toán tổng hợp phục vụ sử dụng, nhưng đó là dữ liệu dẫn xuất có quy tắc rõ; nó không thay thế lịch sử lần thử nếu lịch sử là yêu cầu.

**Câu 3:** Chọn khóa, grain và tách lần thử thanh toán là quyết định logic gắn với nghĩa nghiệp vụ. Phân vùng theo ngày là quyết định vật lý, phải được đánh giá theo tải, quy mô và nền tảng. Nó không sửa được khóa đơn đang thiếu nguồn.

**Câu 4:** Kiểm tra khóa duy nhất đúng phạm vi; tham chiếu đơn/sản phẩm và quy tắc xử lý dữ liệu đến lệch thứ tự; đối soát giá trị dòng và đầu ra theo cùng quy tắc; giữ đúng số lần thử thanh toán; kiểm tra không nhân tổng khi join. Có thể chọn ba hoặc nhiều hơn tùy sản phẩm, nhưng phải gắn với lỗi có thể xảy ra trong đề.

**Câu 5:** Không. Trạng thái hiện tại không chứa đầy đủ các lần chuyển trạng thái đã bị ghi đè. Cần dữ liệu sự kiện hoặc phiên bản và quy tắc thời gian tương ứng. Không thể dùng một truy vấn nhanh hơn để tái tạo thông tin chưa được giữ.

## 11. Câu hỏi tự kiểm tra

- Vì sao một khóa thay thế không tự bảo đảm không trùng thực thể nghiệp vụ?
- Khi nào một quan hệ tùy chọn là đúng nghiệp vụ, và khi nào null là lỗi dữ liệu?
- Một khóa ngoại từ dòng hàng tới đơn đã bảo đảm mỗi đơn có ít nhất một dòng chưa?
- Tại sao mô hình chiều không chỉ là một cách đặt chỉ mục cho mô hình quan hệ?
- Nếu nền tảng không cưỡng chế khóa, nhóm cần giữ quy tắc đó ở đâu và kiểm chứng thế nào?
- Khi người dùng đổi yêu cầu từ trạng thái hiện tại sang lịch sử, mức mô hình nào cần được xem lại?

Mô hình khái niệm giúp thống nhất nghĩa, mô hình logic xác định cấu trúc và quy tắc, còn mô hình vật lý biến chúng thành một hệ thống có thể vận hành. Giữ liên hệ giữa ba mức giúp Data Engineer xây dữ liệu đúng phạm vi, kiểm chứng được và thích nghi khi nguồn hoặc nhu cầu thay đổi.