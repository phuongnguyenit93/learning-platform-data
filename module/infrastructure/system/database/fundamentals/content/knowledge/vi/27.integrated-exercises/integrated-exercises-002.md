# Vẽ mô hình ER, xác định quan hệ và tính bắt buộc

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Đọc yêu cầu nghiệp vụ và chuyển các danh từ, sự kiện, quy tắc thành thực thể, thuộc tính và quan hệ.
2. Xác định khóa chính, khóa ngoại và thực thể kết hợp cho quan hệ nhiều-nhiều.
3. Ghi rõ lực lượng quan hệ (cardinality) và tính bắt buộc (optionality/participation) ở cả hai đầu quan hệ.
4. Phân biệt quan hệ một-một, một-nhiều, nhiều-nhiều và quan hệ đệ quy.
5. Vẽ ERD bằng ký pháp Crow's Foot, kiểm tra mô hình với các quy tắc nghiệp vụ và chuyển mô hình sang cấu trúc bảng.
6. Nhận diện những giả định cần xác nhận trước khi đưa mô hình vào cơ sở dữ liệu.

Bài thuộc chương **Thực hành tổng hợp** của module DATABASE_FUNDAMENTALS. Nội dung tập trung vào cách đi từ mô tả nghiệp vụ tới mô hình ER (Entity-Relationship), đặc biệt là hai câu hỏi thường bị nhầm lẫn: **một thực thể có thể liên kết với bao nhiêu thực thể ở đầu kia** và **mối liên kết đó có bắt buộc tồn tại hay không**.

Ta sẽ sử dụng một hệ thống bán hàng trực tuyến làm tình huống xuyên suốt. Các ví dụ chuyển sang lược đồ quan hệ và SQL theo PostgreSQL để người học kiểm tra được mô hình sau khi vẽ.

## 1. Đọc yêu cầu trước khi vẽ

Một ERD tốt bắt đầu từ quy tắc nghiệp vụ rõ ràng, không bắt đầu bằng việc tự chọn hình chữ nhật và nối đường.

Tình huống:

Một cửa hàng bán sản phẩm trực tuyến cần quản lý khách hàng, đơn hàng, sản phẩm và thanh toán. Mỗi khách hàng có mã riêng, họ tên và email. Trong bài tập này, email được giả định là bắt buộc và duy nhất. Một khách hàng có thể chưa từng đặt đơn hoặc có thể đặt nhiều đơn. Mỗi đơn hàng thuộc về đúng một khách hàng. Đơn hàng có mã riêng, ngày tạo và trạng thái.

Một đơn hàng phải có ít nhất một dòng hàng. Mỗi dòng hàng ghi nhận sản phẩm được đặt, số lượng và đơn giá tại thời điểm mua. Một sản phẩm có thể chưa từng xuất hiện trong đơn hàng nào hoặc xuất hiện trong nhiều dòng hàng. Mỗi dòng hàng thuộc đúng một đơn hàng và tham chiếu đúng một sản phẩm.

Một đơn hàng có thể chưa có thanh toán hoặc có một hay nhiều lần thanh toán. Mỗi lần thanh toán thuộc đúng một đơn hàng, có mã giao dịch, thời điểm và số tiền. Cửa hàng cũng phân loại sản phẩm theo danh mục: một sản phẩm thuộc đúng một danh mục, một danh mục có thể chưa có sản phẩm hoặc có nhiều sản phẩm.

### 1.1. Tách câu mô tả thành quy tắc

| Câu trong yêu cầu | Quy tắc có thể đưa vào mô hình |
| --- | --- |
| Một khách hàng có thể chưa từng đặt đơn hoặc đặt nhiều đơn. | CUSTOMER tham gia quan hệ với ORDER với số lượng đơn từ 0 đến nhiều. |
| Mỗi đơn hàng thuộc về đúng một khách hàng. | Mỗi ORDER phải liên kết với đúng 1 CUSTOMER. |
| Một đơn hàng phải có ít nhất một dòng hàng. | Mỗi ORDER có từ 1 đến nhiều ORDER_ITEM. |
| Mỗi dòng hàng thuộc đúng một đơn hàng. | Mỗi ORDER_ITEM phải liên kết với đúng 1 ORDER. |
| Một sản phẩm có thể chưa từng được đặt. | PRODUCT có thể liên kết với 0 dòng hàng. |
| Một dòng hàng tham chiếu đúng một sản phẩm. | Mỗi ORDER_ITEM phải liên kết với đúng 1 PRODUCT. |
| Một đơn hàng có thể chưa thanh toán hoặc có nhiều lần thanh toán. | ORDER liên kết với PAYMENT theo phía đơn hàng là 0 đến nhiều. |
| Một sản phẩm thuộc đúng một danh mục. | Mỗi PRODUCT phải thuộc đúng 1 CATEGORY. |

Các cụm từ cần chú ý:

- **“đúng một”, “phải có”, “luôn thuộc về”** thường biểu thị min = 1 và max = 1 ở phía thực thể được mô tả.
- **“có thể chưa có”, “không bắt buộc”, “có thể không phát sinh”** thường biểu thị min = 0.
- **“nhiều”, “một hoặc nhiều”, “không giới hạn số lượng”** thường biểu thị max = N.
- **“tối đa một”** biểu thị max = 1; min có thể là 0 hoặc 1 tùy câu nghiệp vụ.

Không được suy ra tính bắt buộc chỉ từ cardinality. “Một khách hàng có nhiều đơn hàng” chưa cho biết khách hàng mới tạo có bắt buộc phải đặt đơn hay không. Cần đọc phần “có thể chưa từng đặt đơn” để xác định min = 0.

## 2. Phân biệt cardinality và optionality

Hai khái niệm trả lời hai câu hỏi khác nhau:

- **Cardinality (số lượng tối đa):** một bản ghi ở đầu này có thể liên kết với tối đa bao nhiêu bản ghi ở đầu kia? Thường biểu diễn bằng 1 hoặc N.
- **Optionality/participation (số lượng tối thiểu):** một bản ghi có bắt buộc tham gia quan hệ hay không? Thường biểu diễn bằng 0 hoặc 1.

Trong mô hình min-max, mỗi đầu quan hệ được ghi thành cặp (min, max):

| Ký hiệu | Ý nghĩa |
| --- | --- |
| (0,1) | Không có hoặc có tối đa một. |
| (1,1) | Bắt buộc có đúng một. |
| (0,N) | Có thể không có hoặc có nhiều. |
| (1,N) | Bắt buộc có ít nhất một, có thể có nhiều. |

Ví dụ, quan hệ CUSTOMER — ORDER:

- Nhìn từ một CUSTOMER: có (0,N) ORDER.
- Nhìn từ một ORDER: có (1,1) CUSTOMER.

Điều này có nghĩa khách hàng có thể chưa có đơn hàng; nhưng một đơn hàng không thể tồn tại nếu thiếu khách hàng.

### 2.1. Ký pháp Crow's Foot

Crow's Foot dùng các ký hiệu ở mỗi đầu đường quan hệ:

| Ký hiệu ở một đầu | Min-max | Ý nghĩa |
| --- | --- | --- |
| Vòng tròn + chân quạ | (0,N) | Không hoặc nhiều. |
| Thanh ngang + chân quạ | (1,N) | Một hoặc nhiều. |
| Vòng tròn + thanh ngang | (0,1) | Không hoặc một. |
| Hai thanh ngang | (1,1) | Đúng một, bắt buộc. |

Trong một ERD, ký hiệu được đặt ở đầu thực thể mô tả số bản ghi của thực thể đó có thể gắn với một bản ghi ở phía đối diện. Vì vậy cần đọc quan hệ từ cả hai phía, không chỉ nhìn đường nối có chân quạ.

### 2.2. Ví dụ trực quan

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    CATEGORY ||--o{ PRODUCT : classifies
    SALES_ORDER ||--o{ PAYMENT : receives
```

Đọc từng quan hệ:

- CUSTOMER ||--o{ SALES_ORDER: mỗi đơn hàng có đúng một khách hàng; khách hàng có thể có không hoặc nhiều đơn.
- SALES_ORDER ||--|{ ORDER_ITEM: mỗi dòng hàng thuộc đúng một đơn; mỗi đơn có ít nhất một dòng hàng.
- PRODUCT ||--o{ ORDER_ITEM: mỗi dòng hàng tham chiếu đúng một sản phẩm; sản phẩm có thể chưa xuất hiện trong đơn hoặc xuất hiện nhiều lần.
- CATEGORY ||--o{ PRODUCT: mỗi sản phẩm thuộc một danh mục; danh mục có thể chưa có sản phẩm.
- SALES_ORDER ||--o{ PAYMENT: mỗi thanh toán thuộc một đơn; đơn có thể chưa có hoặc có nhiều lần thanh toán.

Sơ đồ thể hiện quy tắc ở cấp mô hình. Khi triển khai bằng khóa ngoại, một số quy tắc như “mỗi đơn phải có ít nhất một dòng hàng” cần cơ chế bổ sung, không được bảo đảm chỉ bằng khóa ngoại thông thường.

## 3. Tìm thực thể và thuộc tính

**Thực thể (entity)** là đối tượng hoặc khái niệm cần lưu dữ liệu riêng, có thể nhận diện và có vòng đời trong phạm vi nghiệp vụ.

Trong tình huống bán hàng:

| Thực thể | Thuộc tính ví dụ | Khóa định danh |
| --- | --- | --- |
| CUSTOMER | customer_id, full_name, email | customer_id |
| SALES_ORDER | order_id, customer_id, created_at, status | order_id |
| PRODUCT | product_id, category_id, product_name, current_price | product_id |
| CATEGORY | category_id, category_name | category_id |
| ORDER_ITEM | order_id, line_no, product_id, quantity, unit_price | order_id + line_no |
| PAYMENT | payment_id, order_id, transaction_ref, paid_at, amount | payment_id |

### 3.1. Cách nhận diện thực thể

Khi đọc yêu cầu, hãy tự hỏi:

1. Đối tượng này có nhiều thuộc tính cần lưu không?
2. Nó có thể tồn tại độc lập với một sự kiện cụ thể không?
3. Có cần tra cứu, cập nhật hoặc tham chiếu nó từ nhiều nơi không?
4. Nó có mã định danh hoặc quy tắc nhận diện riêng không?

Ví dụ:

- Khách hàng và sản phẩm là thực thể rõ ràng.
- Đơn hàng là thực thể vì có trạng thái, thời gian tạo và vòng đời xử lý.
- Dòng hàng là thực thể kết hợp vì ghi nhận quan hệ giữa đơn hàng và sản phẩm, đồng thời có thuộc tính riêng như số lượng và đơn giá.
- “Địa chỉ giao hàng tại thời điểm đặt đơn” có thể cần lưu thành snapshot trong đơn hàng, ngay cả khi khách hàng cũng có bảng địa chỉ hiện tại.

Không phải mọi danh từ trong yêu cầu đều phải trở thành bảng. Một thuộc tính đơn giản như full_name thường là cột; một khái niệm có vòng đời, nhiều thuộc tính và quan hệ riêng có thể là thực thể.

### 3.2. Thuộc tính bắt buộc và tùy chọn

Ngoài tính bắt buộc của quan hệ, thuộc tính cũng có thể bắt buộc hoặc tùy chọn:

- NOT NULL: giá trị phải có trong mỗi hàng.
- Cho phép NULL: giá trị chưa biết, không áp dụng hoặc chưa được cung cấp tùy ý nghĩa dữ liệu.

Ví dụ:

- CUSTOMER.full_name có thể là NOT NULL.
- CUSTOMER.email có thể là NOT NULL nếu nghiệp vụ yêu cầu email cho mọi khách hàng; nếu khách có thể đăng ký bằng phương thức khác thì có thể tùy chọn.
- PAYMENT.paid_at có thể chưa có khi bản ghi thanh toán đang ở trạng thái khởi tạo, tùy mô hình trạng thái.

NOT NULL của cột và optionality của quan hệ là hai mức ràng buộc khác nhau. Một khóa ngoại NOT NULL thường biểu thị bản ghi con phải tham chiếu bản ghi cha; một cột thuộc tính NOT NULL chỉ biểu thị giá trị của thuộc tính phải có.

## 4. Xác định khóa và thực thể kết hợp

### 4.1. Khóa chính

Mỗi thực thể cần cách định danh một bản ghi:

- Dùng khóa tự nhiên nếu giá trị có tính duy nhất, ổn định và phù hợp nghiệp vụ.
- Dùng khóa thay thế (surrogate key) như số nguyên hoặc UUID khi khóa tự nhiên có thể thay đổi, dài hoặc chứa ý nghĩa không nên gắn vào quan hệ.
- Khóa chính phải duy nhất và không NULL.

Trong ví dụ, customer_id, order_id, product_id và payment_id là các khóa thay thế.

### 4.2. Quan hệ nhiều-nhiều cần thực thể kết hợp

Một đơn hàng có nhiều sản phẩm; một sản phẩm có thể xuất hiện trong nhiều đơn hàng. Đây là quan hệ N:N giữa SALES_ORDER và PRODUCT.

Trong mô hình quan hệ, không lưu một danh sách product_id lặp lại trong một cột của đơn hàng. Hãy tạo thực thể kết hợp ORDER_ITEM:

```mermaid
erDiagram
    SALES_ORDER ||--|{ ORDER_ITEM : has
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    SALES_ORDER {
        bigint order_id PK
    }
    PRODUCT {
        bigint product_id PK
    }
    ORDER_ITEM {
        bigint order_id PK, FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price
    }
```

ORDER_ITEM có thể dùng khóa ghép (order_id, line_no) vì số thứ tự dòng chỉ cần duy nhất trong một đơn hàng. product_id là khóa ngoại tham chiếu PRODUCT.

Đơn giá tại thời điểm mua cần được lưu trong ORDER_ITEM. Nếu chỉ tham chiếu PRODUCT.current_price, khi giá sản phẩm thay đổi thì lịch sử giá trị đơn hàng cũ cũng có thể thay đổi theo, làm sai lịch sử giao dịch.

### 4.3. Chọn khóa cho thực thể kết hợp

| Cách | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Khóa ghép từ hai khóa ngoại | (order_id, product_id) | Một sản phẩm chỉ xuất hiện tối đa một lần trong mỗi đơn. |
| Khóa ghép có số dòng | (order_id, line_no) và thêm product_id | Một sản phẩm có thể xuất hiện nhiều dòng trong cùng đơn hoặc cần giữ thứ tự dòng. |

Không nên chọn khóa ghép chỉ theo thói quen. Hãy đọc quy tắc nghiệp vụ về dòng hàng, gộp sản phẩm, khuyến mãi và lịch sử chỉnh sửa.

## 5. Bài tập 1 — Xác định quan hệ và tính bắt buộc

Với mỗi quan hệ, điền min-max cho cả hai đầu:

| Quan hệ | Từ đầu thứ nhất | Từ đầu thứ hai |
| --- | --- | --- |
| CUSTOMER — SALES_ORDER | Một CUSTOMER có (0,N) SALES_ORDER. | Một SALES_ORDER có (1,1) CUSTOMER. |
| SALES_ORDER — ORDER_ITEM | Một SALES_ORDER có (1,N) ORDER_ITEM. | Một ORDER_ITEM có (1,1) SALES_ORDER. |
| PRODUCT — ORDER_ITEM | Một PRODUCT có (0,N) ORDER_ITEM. | Một ORDER_ITEM có (1,1) PRODUCT. |
| CATEGORY — PRODUCT | Một CATEGORY có (0,N) PRODUCT. | Một PRODUCT có (1,1) CATEGORY. |
| SALES_ORDER — PAYMENT | Một SALES_ORDER có (0,N) PAYMENT. | Một PAYMENT có (1,1) SALES_ORDER. |

### 5.1. Tự kiểm tra bằng câu hỏi

Với mỗi quan hệ, hãy trả lời:

1. Một bản ghi ở đầu A có thể tồn tại mà không liên kết với đầu B không?
2. Một bản ghi ở đầu B có thể tồn tại mà không liên kết với đầu A không?
3. Tối đa có bao nhiêu bản ghi ở đầu bên kia?
4. Quy tắc này là quy tắc nghiệp vụ hay đã được triển khai bằng constraint?

Ví dụ với CUSTOMER — SALES_ORDER:

- Khách hàng mới có thể chưa đặt đơn: CUSTOMER tham gia tùy chọn.
- Đơn hàng phải có khách hàng: SALES_ORDER tham gia bắt buộc.
- Một khách hàng có thể đặt nhiều đơn: phía ORDER là nhiều.
- Một đơn chỉ thuộc một khách hàng: phía CUSTOMER là một.

## 6. Chuyển ERD thành lược đồ quan hệ

Quy tắc chuyển đổi cơ bản:

1. Mỗi thực thể mạnh thường trở thành một bảng.
2. Thuộc tính đơn giản trở thành cột.
3. Khóa định danh trở thành PRIMARY KEY.
4. Quan hệ 1:N thường đặt khóa ngoại ở phía N.
5. Quan hệ 1:1 có thể đặt khóa ngoại ở một phía và thêm UNIQUE; chọn phía phụ thuộc tính bắt buộc và vòng đời.
6. Quan hệ N:N trở thành bảng kết hợp chứa khóa ngoại của hai phía.
7. Tính bắt buộc của tham chiếu thường được thể hiện bằng NOT NULL trên khóa ngoại.

### 6.1. Ví dụ DDL PostgreSQL

```sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE category (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name TEXT NOT NULL UNIQUE
);

CREATE TABLE product (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id BIGINT NOT NULL
        REFERENCES category(category_id),
    product_name TEXT NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customer(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL
);

CREATE TABLE order_item (
    order_id BIGINT NOT NULL
        REFERENCES sales_order(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES product(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE payment (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES sales_order(order_id),
    transaction_ref TEXT UNIQUE,
    paid_at TIMESTAMPTZ,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
);
```

Các constraint trên bảo đảm nhiều quy tắc:

- Một sản phẩm phải tham chiếu một danh mục tồn tại.
- Một đơn hàng phải tham chiếu một khách hàng tồn tại.
- Mỗi dòng hàng phải tham chiếu đơn hàng và sản phẩm tồn tại.
- Số lượng phải dương; đơn giá và giá hiện tại không âm.
- Mỗi dòng trong một đơn có số thứ tự duy nhất.
- Một mã email hoặc mã giao dịch không bị trùng khi có giá trị.

Lược đồ trên chưa bảo đảm mỗi SALES_ORDER có ít nhất một ORDER_ITEM. Khóa ngoại từ ORDER_ITEM tới SALES_ORDER chỉ bảo đảm dòng hàng không tham chiếu đơn hàng không tồn tại; nó không buộc mỗi đơn hàng phải có con. Một CHECK constraint thông thường cũng không thể đếm hàng ở bảng khác. Quy tắc tối thiểu một dòng hàng cần được kiểm soát ở transaction tạo đơn, constraint trigger có thiết kế phù hợp hoặc quy trình nghiệp vụ có kiểm tra trước khi đơn chuyển sang trạng thái hợp lệ.

## 7. Quan hệ một-một và tính bắt buộc

Quan hệ 1:1 xảy ra khi mỗi bản ghi ở mỗi phía liên kết với tối đa một bản ghi phía kia. Ví dụ, một tài khoản đăng nhập có thể có một hồ sơ cài đặt riêng; một hồ sơ cài đặt thuộc đúng một tài khoản.

Tuy nhiên, cần xác định min-max:

- Một ACCOUNT có thể có 0 hoặc 1 PROFILE: (0,1) ở phía PROFILE.
- Mỗi PROFILE phải thuộc đúng 1 ACCOUNT: (1,1) ở phía ACCOUNT.

Có thể triển khai bằng khóa ngoại UNIQUE:

```sql
CREATE TABLE account (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL UNIQUE
);

CREATE TABLE account_profile (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE
        REFERENCES account(account_id),
    display_name TEXT
);
```

UNIQUE(account_id) bảo đảm một tài khoản không có nhiều hơn một hồ sơ. NOT NULL bảo đảm hồ sơ luôn thuộc một tài khoản. Nhưng cấu trúc này vẫn cho phép tài khoản không có hồ sơ; đó chính là tính tùy chọn ở phía account.

Nếu nghiệp vụ yêu cầu mọi account phải có profile, khóa ngoại đặt ở profile không đủ để bảo đảm chiều ngược lại. Có thể tạo cả hai trong cùng transaction và kiểm tra ở tầng nghiệp vụ hoặc dùng constraint/trigger phù hợp với mô hình.

## 8. Quan hệ đệ quy (self-referencing)

Một thực thể có thể liên kết với chính nó. Ví dụ, nhân viên có thể báo cáo cho một nhân viên quản lý khác:

```mermaid
erDiagram
    EMPLOYEE o|--o{ EMPLOYEE : manages
```

Diễn giải:

- Một nhân viên có thể không có quản lý trực tiếp (ví dụ giám đốc) hoặc có đúng một quản lý.
- Một quản lý có thể có không hoặc nhiều nhân viên báo cáo trực tiếp.

Triển khai bằng khóa ngoại tự tham chiếu:

```sql
CREATE TABLE employee (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employee(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

manager_id cho phép NULL nên một nhân viên có thể không có quản lý. Khóa ngoại bảo đảm người quản lý được tham chiếu tồn tại. CHECK ngăn nhân viên tự làm quản lý của chính mình, nhưng chưa ngăn chu trình dài hơn như A quản lý B, B quản lý C, C lại quản lý A. Nếu nghiệp vụ cấm mọi chu trình, cần kiểm tra bổ sung khi cập nhật.

## 9. Bài tập 2 — Vẽ ERD cho hệ thống thư viện

Yêu cầu:

- Một thành viên có thể mượn nhiều lượt sách hoặc chưa mượn lần nào.
- Mỗi lượt mượn thuộc đúng một thành viên.
- Một lượt mượn phải có ít nhất một cuốn sách.
- Một đầu sách có thể chưa được mượn hoặc xuất hiện trong nhiều lượt mượn.
- Một lượt mượn có thể trả sách vào các ngày khác nhau; mỗi dòng mượn ghi nhận ngày mượn và ngày trả dự kiến/thực tế.

Hãy xác định:

1. Các thực thể chính.
2. Thực thể kết hợp nào cần có?
3. Cardinality và optionality ở cả hai đầu.
4. Khóa chính và khóa ngoại của từng bảng.
5. Ràng buộc nào có thể biểu diễn bằng NOT NULL, UNIQUE, CHECK, FOREIGN KEY?

### 9.1. Gợi ý phân tích

Các thực thể có thể gồm:

- MEMBER: thành viên thư viện.
- LOAN: một lượt mượn.
- BOOK: đầu sách.
- LOAN_ITEM: từng đầu sách thuộc một lượt mượn.

Quan hệ:

| Quan hệ | Min-max |
| --- | --- |
| MEMBER — LOAN | Một MEMBER có (0,N) LOAN; một LOAN có (1,1) MEMBER. |
| LOAN — LOAN_ITEM | Một LOAN có (1,N) LOAN_ITEM; một LOAN_ITEM có (1,1) LOAN. |
| BOOK — LOAN_ITEM | Một BOOK có (0,N) LOAN_ITEM; một LOAN_ITEM có (1,1) BOOK. |

### 9.2. ERD tham khảo

```mermaid
erDiagram
    MEMBER ||--o{ LOAN : makes
    LOAN ||--|{ LOAN_ITEM : includes
    BOOK ||--o{ LOAN_ITEM : borrowed_as
    MEMBER {
        bigint member_id PK
        text full_name
    }
    LOAN {
        bigint loan_id PK
        bigint member_id FK
        timestamptz borrowed_at
    }
    BOOK {
        bigint book_id PK
        text title
    }
    LOAN_ITEM {
        bigint loan_id PK, FK
        integer line_no PK
        bigint book_id FK
        date due_date
        date returned_at
    }
```

Mô hình này quản lý đầu sách, không quản lý từng bản sao vật lý. Nếu thư viện có nhiều bản copy của cùng một đầu sách và cần biết chính xác cuốn nào đang được mượn, cần thêm thực thể BOOK_COPY với mã bản sao riêng; LOAN_ITEM sẽ tham chiếu BOOK_COPY thay vì chỉ tham chiếu BOOK.

## 10. Bài tập 3 — Kiểm tra mô hình bằng tình huống biên

Một ERD có thể trông hợp lý nhưng vẫn mâu thuẫn với nghiệp vụ. Hãy kiểm tra các tình huống sau:

| Tình huống | Câu hỏi cần đặt ra |
| --- | --- |
| Khách hàng mới đăng ký, chưa mua hàng | Mô hình có cho phép CUSTOMER không có ORDER không? |
| Đơn hàng vừa tạo, chưa thêm dòng hàng | Đây là trạng thái tạm thời hợp lệ hay đơn hàng không được phép tồn tại? |
| Sản phẩm mới tạo, chưa được bán | Mô hình có cho phép PRODUCT không có ORDER_ITEM không? |
| Một đơn được thanh toán nhiều lần | PAYMENT có cho phép nhiều hàng cùng order_id không? |
| Một sản phẩm xuất hiện hai lần trong cùng đơn | Khóa của ORDER_ITEM có cho phép hai dòng cùng product_id không? |
| Danh mục chưa có sản phẩm | CATEGORY có được tồn tại độc lập không? |
| Nhân viên cấp cao không có quản lý | manager_id có cho phép NULL không? |

Nếu câu trả lời của mô hình khác câu trả lời nghiệp vụ, cần sửa cardinality, optionality hoặc constraint.

### 10.1. Quy tắc không thể hiện chỉ bằng một đường quan hệ

Một số quy tắc phức tạp cần constraint hoặc logic bổ sung:

- Mỗi đơn hàng đã xác nhận phải có ít nhất một dòng hàng.
- Tổng tiền thanh toán không vượt số tiền phải trả, trừ khi nghiệp vụ cho phép hoàn tiền/điều chỉnh.
- Một sản phẩm chỉ được bán nếu còn hiệu lực.
- Một nhân viên không thể là cấp dưới của chính hậu duệ của mình.
- Ngày trả thực tế không thể sớm hơn ngày mượn.

ERD mô tả cấu trúc và quan hệ, nhưng không tự biểu diễn đầy đủ mọi quy tắc thời gian, trạng thái và điều kiện liên hàng. Hãy ghi riêng các business rule để triển khai bằng CHECK, FK, UNIQUE, trigger, transaction hoặc logic ứng dụng phù hợp.

## 11. Quy trình tự vẽ một ERD

Có thể dùng quy trình sau cho một bài toán mới:

1. **Đọc yêu cầu:** đánh dấu danh từ, động từ, từ chỉ số lượng và từ chỉ bắt buộc.
2. **Liệt kê thực thể:** xác định đối tượng có định danh và vòng đời riêng.
3. **Liệt kê thuộc tính:** xác định thuộc tính mô tả, thuộc tính tùy chọn và thuộc tính có thể tách thành thực thể.
4. **Chọn khóa:** tìm khóa tự nhiên ổn định hoặc khóa thay thế; xác định khóa ghép khi cần.
5. **Xác định quan hệ:** dùng động từ nghiệp vụ để đặt tên quan hệ.
6. **Ghi min-max ở cả hai đầu:** trả lời riêng câu hỏi tối thiểu và tối đa.
7. **Giải quyết N:N:** tạo thực thể kết hợp và chuyển thuộc tính của quan hệ vào đó.
8. **Vẽ ERD:** chọn một ký pháp thống nhất, ghi rõ PK/FK và tên quan hệ.
9. **Kiểm tra tình huống biên:** đối chiếu dữ liệu có thể tồn tại độc lập, dữ liệu chưa phát sinh và trạng thái trung gian.
10. **Chuyển sang lược đồ quan hệ:** đặt FK ở phía N, thêm UNIQUE cho 1:1, NOT NULL cho tham chiếu bắt buộc và CHECK cho miền giá trị.
11. **Đối chiếu lại yêu cầu:** bảo đảm mỗi câu nghiệp vụ quan trọng có một quy tắc hoặc constraint tương ứng.

### 11.1. Checklist trước khi nộp ERD

- [ ] Mỗi thực thể có khóa chính rõ ràng.
- [ ] Thuộc tính được đặt ở đúng thực thể.
- [ ] Mỗi quan hệ có tên và được đọc được từ hai phía.
- [ ] Cardinality được xác định cho cả hai đầu.
- [ ] Optionality được xác định cho cả hai đầu.
- [ ] Quan hệ N:N đã có thực thể kết hợp.
- [ ] Quan hệ 1:1 đã có quy tắc duy nhất phù hợp.
- [ ] Khóa ngoại đặt ở đúng phía.
- [ ] Quy tắc bắt buộc đã được phân biệt với thuộc tính NOT NULL.
- [ ] Những business rule không biểu diễn được trực tiếp trong ERD đã được ghi riêng.
- [ ] Mô hình đã được thử với các trường hợp không có dữ liệu liên quan, có nhiều dữ liệu và dữ liệu biên.

## 12. Những lỗi thiết kế thường gặp

**Lỗi 1 — Chỉ ghi 1:N mà không ghi optionality.**  
Hai mô hình (0,N) và (1,N) có ý nghĩa nghiệp vụ khác nhau. Cần xác định min ở mỗi đầu.

**Lỗi 2 — Nghĩ rằng quan hệ 1:N có nghĩa phía N luôn bắt buộc.**  
Cardinality tối đa N không cho biết min. Một bản ghi phía N có thể cần hoặc không cần tham chiếu phía 1 tùy nghiệp vụ.

**Lỗi 3 — Đặt khóa ngoại ở phía 1 cho quan hệ 1:N.**  
Thông thường FK nằm ở phía N để mỗi bản ghi phía N tham chiếu một bản ghi phía 1.

**Lỗi 4 — Lưu danh sách ID trong một cột để biểu diễn N:N.**  
Điều này làm khó kiểm tra FK, truy vấn, cập nhật và bảo đảm tính toàn vẹn. Hãy dùng bảng kết hợp.

**Lỗi 5 — Bỏ thuộc tính của quan hệ khi tạo bảng kết hợp.**  
Số lượng, đơn giá tại thời điểm mua hoặc ngày bắt đầu/kết thúc có thể thuộc về chính quan hệ, vì vậy cần đặt trong thực thể kết hợp.

**Lỗi 6 — Cho rằng NOT NULL bảo đảm mọi thực thể cha phải có con.**  
NOT NULL trên FK bảo đảm bản ghi con phải tham chiếu cha; nó không buộc mỗi bản ghi cha phải có ít nhất một con.

**Lỗi 7 — Dùng UNIQUE mà không xét NULL.**  
Trong PostgreSQL, UNIQUE mặc định cho phép nhiều hàng có giá trị NULL ở cột khóa duy nhất; nếu nghiệp vụ yêu cầu có giá trị và duy nhất, thường cần cả NOT NULL và UNIQUE.

**Lỗi 8 — Chọn khóa ghép không phản ánh quy tắc dòng hàng.**  
Nếu một sản phẩm có thể xuất hiện nhiều lần trong cùng đơn, (order_id, product_id) không đủ; có thể cần line_no.

**Lỗi 9 — Để dữ liệu lịch sử phụ thuộc vào thuộc tính hiện tại.**  
Đơn giá tại thời điểm đặt hàng cần được lưu ở dòng đơn; không suy ra từ giá hiện tại của sản phẩm.

**Lỗi 10 — Cho rằng ERD thể hiện được mọi quy tắc nghiệp vụ.**  
Các quy tắc liên hàng, theo thời gian hoặc theo trạng thái cần constraint và logic bổ sung.

## 13. Bài tập tự kiểm tra

**Câu 1.** Một khách hàng có thể chưa đặt đơn nhưng mỗi đơn phải thuộc đúng một khách hàng. Min-max của CUSTOMER và SALES_ORDER là gì?

*Gợi ý đáp án:* CUSTOMER có (0,N) SALES_ORDER; SALES_ORDER có (1,1) CUSTOMER.

**Câu 2.** Cardinality và optionality khác nhau như thế nào?

*Gợi ý đáp án:* Cardinality mô tả số lượng tối đa; optionality mô tả số lượng tối thiểu và việc tham gia có bắt buộc hay không.

**Câu 3.** Quan hệ N:N giữa đơn hàng và sản phẩm được chuyển thành bảng như thế nào?

*Gợi ý đáp án:* Tạo bảng kết hợp ORDER_ITEM chứa FK tới SALES_ORDER và PRODUCT, đồng thời lưu thuộc tính của quan hệ như số lượng và đơn giá.

**Câu 4.** Vì sao NOT NULL trên order_item.order_id không bảo đảm mọi đơn hàng có ít nhất một dòng hàng?

*Gợi ý đáp án:* Nó chỉ buộc mỗi dòng hàng tham chiếu một đơn; không buộc mỗi đơn có ít nhất một dòng hàng.

**Câu 5.** Một danh mục có thể chưa có sản phẩm. Min-max của CATEGORY đối với PRODUCT là gì?

*Gợi ý đáp án:* Một CATEGORY có (0,N) PRODUCT; mỗi PRODUCT thuộc (1,1) CATEGORY nếu yêu cầu nói sản phẩm phải thuộc đúng một danh mục.

**Câu 6.** Khi nào nên dùng khóa ghép (order_id, line_no) cho ORDER_ITEM?

*Gợi ý đáp án:* Khi số dòng chỉ duy nhất trong từng đơn và cùng một sản phẩm có thể xuất hiện ở nhiều dòng.

**Câu 7.** Làm thế nào biểu diễn quan hệ 1:1 trong mô hình quan hệ?

*Gợi ý đáp án:* Đặt FK ở một phía, thêm UNIQUE để giới hạn tối đa một bản ghi liên kết; thêm NOT NULL nếu tham chiếu ở phía đó là bắt buộc.

**Câu 8.** Vì sao một đường quan hệ trong ERD chưa đủ để biểu diễn quy tắc “đơn đã xác nhận phải có ít nhất một dòng hàng”?

*Gợi ý đáp án:* FK bảo đảm chiều tham chiếu từ dòng hàng tới đơn, không bảo đảm chiều ngược lại; cần transaction, trigger hoặc logic kiểm tra trạng thái.

**Câu 9.** Quan hệ nhân viên báo cáo cho nhân viên khác được mô hình hóa ra sao?

*Gợi ý đáp án:* Quan hệ đệ quy/self-referencing, thường dùng manager_id là FK tự tham chiếu tới employee.employee_id.

**Câu 10.** Trước khi chốt ERD, cần kiểm tra những tình huống nào?

*Gợi ý đáp án:* Thực thể tồn tại độc lập, không có quan hệ, có nhiều quan hệ, trạng thái chưa hoàn tất, dữ liệu NULL, trường hợp biên và các quy tắc nghiệp vụ chưa thể hiện bằng ERD.

## Tổng kết

Vẽ ERD là quá trình chuyển yêu cầu nghiệp vụ thành thực thể, thuộc tính, khóa và quan hệ có thể kiểm tra. Với mỗi quan hệ, hãy xác định riêng **min-max ở cả hai đầu**: cardinality trả lời có thể có tối đa bao nhiêu bản ghi liên kết; optionality trả lời có bắt buộc phải có liên kết hay không. Crow's Foot giúp biểu diễn hai thông tin này trực quan.

Khi chuyển sang mô hình quan hệ, quan hệ 1:N thường đặt FK ở phía N, quan hệ 1:1 cần UNIQUE và quan hệ N:N cần bảng kết hợp. NOT NULL trên FK bảo đảm bản ghi con có cha, nhưng không buộc mọi bản ghi cha phải có con. Luôn đối chiếu ERD với tình huống biên và ghi riêng các quy tắc nghiệp vụ cần constraint hoặc logic bổ sung.
