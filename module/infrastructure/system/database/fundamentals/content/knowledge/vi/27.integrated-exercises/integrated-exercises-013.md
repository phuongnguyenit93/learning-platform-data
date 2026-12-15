# Hoàn thiện từ điển dữ liệu và giải trình các quyết định thiết kế

Một nhóm phát triển đã có yêu cầu nghiệp vụ và sơ đồ thực thể–quan hệ cho hệ thống bán hàng trực tuyến. Nhóm cần chuyển mô hình đó thành tài liệu đủ rõ để developer viết SQL, tester tạo dữ liệu kiểm thử, analyst hiểu ý nghĩa trường dữ liệu và người vận hành biết cách bảo vệ dữ liệu.

Nếu chỉ có sơ đồ ER, nhiều câu hỏi vẫn chưa được trả lời: cột nào cho phép NULL, tiền dùng kiểu dữ liệu gì, mã đơn hàng có duy nhất không, trạng thái nào hợp lệ, xóa khách hàng có xóa lịch sử đơn hàng không, index nào phục vụ truy vấn thường xuyên và vì sao lưu địa chỉ giao hàng ngay trong đơn?

**Từ điển dữ liệu (data dictionary)** trả lời các câu hỏi đó bằng cách mô tả có hệ thống từng bảng, cột, kiểu dữ liệu, ý nghĩa, quy tắc, quan hệ và cách sử dụng. Phần giải trình quyết định thiết kế ghi lại lý do chọn mô hình, khóa, kiểu dữ liệu, constraint, index và chính sách vòng đời dữ liệu.

Bài học thuộc chương **Thực hành tổng hợp** của mô-đun **DATABASE_FUNDAMENTALS**. Mô-đun xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu.

Sau bài này, người học có thể:

1. Chuyển yêu cầu nghiệp vụ thành mô hình dữ liệu và từ điển dữ liệu có thể triển khai.
2. Mô tả đầy đủ bảng, cột, kiểu, nullability, default, khóa, constraint, index và độ nhạy dữ liệu.
3. Đối chiếu từ điển dữ liệu với DDL để phát hiện thiếu hoặc mâu thuẫn.
4. Giải trình các quyết định về chuẩn hóa, khóa, kiểu tiền tệ, snapshot lịch sử, xóa dữ liệu và index.
5. Trình bày trade-off và điều kiện cần đánh giá lại khi workload hoặc nghiệp vụ thay đổi.

Các ví dụ SQL chính dùng PostgreSQL; phần giải trình nêu rõ những chỗ có thể khác giữa các DBMS. DDL là một mô hình tham khảo có phạm vi xác định, không phải schema hoàn chỉnh cho mọi cửa hàng trực tuyến.

## 1. Từ yêu cầu nghiệp vụ đến từ điển dữ liệu

Từ điển dữ liệu không phải danh sách tên cột được xuất tự động từ database. Nó là tài liệu mô tả ý nghĩa và hợp đồng dữ liệu, liên kết yêu cầu nghiệp vụ với cấu trúc triển khai.

Một bộ tài liệu thiết kế thường có nhiều lớp:

| Tài liệu | Trả lời câu hỏi |
| --- | --- |
| Business glossary | Thuật ngữ nghiệp vụ có nghĩa gì? Ví dụ “đơn đã thanh toán” khác “đơn đã xác nhận” ra sao? |
| ER model | Có những thực thể nào và chúng liên kết thế nào? |
| Logical data model | Thuộc tính, khóa và cardinality của quan hệ là gì? |
| Data dictionary | Mỗi bảng/cột có ý nghĩa, kiểu, quy tắc, nullability và nguồn nào? |
| Physical schema/DDL | DBMS sẽ tạo table, index, constraint và kiểu lưu trữ nào? |
| Architecture Decision Record (ADR) | Vì sao nhóm chọn thiết kế này và trade-off nào đã chấp nhận? |

Các tài liệu phải nhất quán. Ví dụ, business glossary nói mã email khách hàng là duy nhất thì data dictionary và DDL cần thể hiện quy tắc đó bằng UNIQUE hoặc cơ chế tương đương.

### 1.1. Phân biệt data dictionary với schema

- **Schema** là cấu trúc được DBMS thực thi: bảng, cột, kiểu, khóa, constraint, view, index và đối tượng liên quan.
- **Data dictionary** mô tả cấu trúc đó cùng ý nghĩa nghiệp vụ, quy tắc sử dụng, độ nhạy, ví dụ và trách nhiệm quản lý.
- **System catalog** là metadata do DBMS lưu để mô tả chính database; nó không nhất thiết chứa đủ ý nghĩa nghiệp vụ.

Schema có thể thay đổi theo migration. Data dictionary cần được cập nhật đồng thời để tài liệu không trở thành bản mô tả lỗi thời.

## 2. Case study: hệ thống bán hàng trực tuyến

Ta dùng một hệ thống giả định để hoàn thiện từ điển dữ liệu. Phạm vi gồm khách hàng, địa chỉ, sản phẩm, tồn kho, đơn hàng, dòng đơn hàng và lần thanh toán.

### 2.1. Yêu cầu nghiệp vụ

1. Khách hàng có thể tạo tài khoản và lưu nhiều địa chỉ giao hàng.
2. Email đăng nhập của khách hàng là duy nhất sau khi chuẩn hóa.
3. Sản phẩm có SKU duy nhất, tên, giá hiện tại, tiền tệ và trạng thái kinh doanh.
4. Mỗi sản phẩm có một bản ghi tồn kho theo dõi số lượng hiện có và số lượng đã giữ.
5. Khách hàng có thể tạo nhiều đơn hàng.
6. Một đơn hàng có một hoặc nhiều dòng; mỗi dòng tham chiếu sản phẩm và lưu snapshot tên, SKU, số lượng, đơn giá tại thời điểm mua.
7. Đơn hàng lưu snapshot địa chỉ giao hàng để thay đổi địa chỉ hồ sơ không làm đổi lịch sử.
8. Một đơn hàng có thể có nhiều lần thử thanh toán; mỗi lần thử có mã idempotency riêng.
9. Không cho phép số lượng hoặc số tiền âm; không cho phép giữ tồn kho vượt số lượng hiện có.
10. Đơn hàng và thanh toán lịch sử phải được giữ để đối soát; sản phẩm ngừng kinh doanh được đánh dấu inactive thay vì xóa tùy tiện.

### 2.2. Quy tắc nghiệp vụ cần thống nhất

| Mã | Quy tắc | Cách kiểm soát dự kiến |
| --- | --- | --- |
| BR-01 | Email khách hàng không trùng sau chuẩn hóa. | Canonicalize email ở ứng dụng và UNIQUE trong database. |
| BR-02 | SKU sản phẩm là duy nhất. | UNIQUE constraint. |
| BR-03 | Giá, phí giao hàng, giảm giá và số lượng không âm. | CHECK constraint. |
| BR-04 | Mỗi dòng đơn thuộc đúng một đơn hàng và một sản phẩm. | NOT NULL + FK. |
| BR-05 | Đơn hàng giữ snapshot thông tin giao hàng và sản phẩm tại thời điểm đặt. | Lưu snapshot trong orders/order_items. |
| BR-06 | Tồn kho đã giữ không vượt tồn kho hiện có. | CHECK và UPDATE có điều kiện trong transaction. |
| BR-07 | Một khách hàng chỉ có tối đa một địa chỉ mặc định tại một thời điểm. | Partial unique index. |
| BR-08 | Một request thanh toán được nhận diện bằng idempotency key duy nhất. | UNIQUE constraint và xử lý retry ở ứng dụng. |
| BR-09 | Lịch sử đơn hàng không bị xóa theo việc xóa hồ sơ khách hàng/sản phẩm. | FK RESTRICT; vô hiệu hóa thay vì xóa cứng. |
| BR-10 | Tổng tiền đơn bằng tổng tiền hàng cộng phí giao hàng trừ giảm giá. | Generated column cho total; ứng dụng tính subtotal từ các dòng trong transaction. |

Các quy tắc liên bảng như tổng subtotal bằng tổng các dòng đơn không thể được bảo vệ bằng một CHECK constraint thông thường trên một hàng. Cần tính và xác nhận trong transaction, hoặc dùng cơ chế DBMS phù hợp nếu thiết kế yêu cầu.

### 2.3. Phạm vi và giả định

- DBMS đích của ví dụ là PostgreSQL.
- Mỗi khách hàng có thể có nhiều địa chỉ, nhưng tối đa một địa chỉ được đánh dấu mặc định.
- Mỗi sản phẩm có một dòng tồn kho trong phạm vi một kho hàng. Nếu hệ thống có nhiều kho, mô hình inventory phải thêm warehouse/location key.
- Một order có nhiều order item; một order có thể có nhiều payment attempt.
- Giá tiền dùng đơn vị tiền tệ ISO 4217 dạng mã ba ký tự; ví dụ tiền Việt Nam dùng VND.
- Mẫu này chưa bao gồm thuế theo địa bàn, coupon phức tạp, hoàn tiền từng phần, nhiều kho, vận chuyển nhiều kiện và sổ cái kế toán. Nếu các nghiệp vụ đó xuất hiện, phải mở rộng mô hình và từ điển.

Nêu rõ giả định giúp reviewer biết đâu là quyết định có chủ đích, đâu là phạm vi chưa được mô hình hóa.

## 3. Từ yêu cầu đến mô hình dữ liệu

### 3.1. Xác định thực thể

| Thực thể | Vai trò | Khóa định danh |
| --- | --- | --- |
| Customer | Người mua và thông tin tài khoản. | customer_id |
| CustomerAddress | Địa chỉ được khách hàng lưu để chọn khi đặt hàng. | address_id |
| Product | Danh mục sản phẩm hiện tại. | product_id |
| Inventory | Số lượng tồn kho của sản phẩm trong phạm vi một kho. | product_id |
| Order | Giao dịch đặt hàng và snapshot giao hàng. | order_id |
| OrderItem | Một dòng sản phẩm trong đơn. | order_item_id |
| Payment | Một lần thử hoặc ghi nhận thanh toán. | payment_id |

### 3.2. Quan hệ và cardinality

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : saves
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PRODUCTS ||--|| INVENTORY : has
    ORDERS ||--o{ PAYMENTS : attempts
```

Đọc sơ đồ:

- Một customer có thể lưu không hoặc nhiều address; mỗi address thuộc một customer.
- Một customer có thể tạo nhiều order; mỗi order thuộc một customer.
- Một order có ít nhất một order item theo quy tắc nghiệp vụ; mỗi item thuộc đúng một order.
- Một product có thể xuất hiện trong nhiều order item.
- Mỗi product trong phạm vi case study có một inventory record.
- Một order có thể có nhiều payment attempt.

Địa chỉ giao hàng trong orders là snapshot, không phải FK tới customer_addresses. Điều này có chủ đích: khách hàng sửa địa chỉ hồ sơ sau khi mua không được làm thay đổi địa chỉ của đơn đã tạo.

Cardinality một order phải có ít nhất một order_item là quy tắc nghiệp vụ. FK từ order_items tới orders chỉ bảo đảm mỗi item có order hợp lệ; nó không bảo đảm chiều ngược lại rằng mọi order đều có item. Use case tạo đơn phải tạo header và ít nhất một item trong cùng transaction, hoặc dùng constraint trigger/deferred validation nếu muốn DBMS kiểm tra quy tắc này.

Quan hệ product–inventory trong sơ đồ cũng thể hiện một inventory record cho mỗi product theo giả định case study. FK trong inventory bảo đảm không có inventory mồ côi, nhưng không tự bảo đảm mỗi product đều có inventory. Luồng tạo product phải tạo inventory record trong cùng transaction.

### 3.3. Chọn ranh giới aggregate và transaction

Một đơn hàng là aggregate nghiệp vụ quan trọng: header, items, tổng tiền và thao tác giữ tồn kho cần được xử lý nhất quán trong quy trình đặt hàng. Trong relational schema, dữ liệu được tách thành nhiều bảng để chuẩn hóa, nhưng thao tác tạo đơn vẫn có thể nằm trong một database transaction.

Gọi cổng thanh toán là side effect bên ngoài. Không giữ transaction database mở trong lúc chờ HTTP; tạo payment attempt ở trạng thái pending, commit, gọi nhà cung cấp bằng idempotency key, rồi ghi kết quả bằng transaction khác.

## 4. Quy ước đặt tên và kiểu dữ liệu

Trước khi lập từ điển, nhóm cần thống nhất quy ước:

| Hạng mục | Quy ước ví dụ | Lý do |
| --- | --- | --- |
| Tên bảng | snake_case, danh từ số nhiều hoặc quy ước thống nhất | Dễ đọc và tránh nhiều cách đặt tên. |
| Tên cột | snake_case, diễn đạt đúng ý nghĩa | Tránh viết tắt khó hiểu. |
| Primary key | entity_id | Nhận diện rõ thực thể. |
| Foreign key | Dùng đúng tên PK được tham chiếu | Dễ lần theo quan hệ. |
| Thời gian | created_at, updated_at | Nhất quán giữa bảng. |
| Tiền | NUMERIC(14,2) + currency | Tránh sai số nhị phân của FLOAT. |
| Boolean | Tên mang nghĩa khẳng định như is_active | Dễ hiểu điều kiện true/false. |
| Trạng thái | status với tập giá trị được định nghĩa | Kiểm soát vòng đời. |
| Mã bên ngoài | Có prefix/ngữ nghĩa rõ, không dùng làm PK mặc định | Tách ID nội bộ khỏi mã công khai. |

### 4.1. Chọn kiểu dữ liệu

- BIGINT: ID số tăng dần hoặc số đếm có phạm vi lớn.
- VARCHAR(n): chuỗi có giới hạn độ dài nghiệp vụ.
- TEXT: nội dung có độ dài linh hoạt, không cần giới hạn nhỏ.
- NUMERIC(p,s): tiền và giá trị cần độ chính xác thập phân.
- INTEGER: số lượng trong phạm vi phù hợp; không dùng số thực cho số món.
- BOOLEAN: trạng thái đúng/sai.
- TIMESTAMPTZ: thời điểm tuyệt đối có xử lý timezone; lưu và hiển thị theo quy ước UTC ở tầng ứng dụng.
- CHAR(3): mã tiền tệ ba ký tự.
- UUID: ID hoặc idempotency key khi cần định danh phân tán/không đoán được.

Không chọn kiểu chỉ theo ví dụ dữ liệu hiện tại. Cần xét miền giá trị, độ dài tối đa, precision, quy tắc so sánh, index và tương thích ứng dụng.

### 4.2. NULL, default và giá trị không biết

- NOT NULL nghĩa là thuộc tính bắt buộc có giá trị.
- NULL nghĩa là chưa có/không áp dụng/không biết theo quy ước của cột; phải định nghĩa rõ ý nghĩa.
- DEFAULT được áp dụng khi INSERT không cung cấp giá trị; nó không thay thế validation.
- Chuỗi rỗng '', số 0 và NULL là ba trạng thái khác nhau.

Ví dụ phone có thể NULL nếu khách hàng chưa cung cấp; không nên lưu chuỗi rỗng để biểu diễn thiếu số điện thoại. discount_amount mặc định 0 vì đơn không giảm giá vẫn có giá trị xác định.

## 5. Cấu trúc một mục từ điển dữ liệu

Một data dictionary tốt cần ít nhất:

| Thuộc tính tài liệu | Ý nghĩa |
| --- | --- |
| Table | Tên bảng trong database. |
| Column | Tên cột chính xác trong schema. |
| Business definition | Ý nghĩa nghiệp vụ, tránh chỉ lặp lại tên cột. |
| Data type | Kiểu và precision/length. |
| Nullable | Có cho phép NULL không? |
| Default | Giá trị mặc định hoặc biểu thức mặc định. |
| Key/constraint | PK, FK, UNIQUE, CHECK, generated hoặc rule. |
| Example | Giá trị minh họa không chứa dữ liệu thật. |
| Sensitivity | Public, Internal, Confidential hoặc Restricted. |
| Owner/source | Hệ thống hoặc vai trò chịu trách nhiệm dữ liệu. |

Không phải mọi tổ chức cần cùng một mẫu. Có thể thêm format, unit, code list, retention, lineage, quality rule, API exposure, classification, migration version và data steward.

### 5.1. Owner và nguồn chuẩn theo bảng

| Bảng | Business owner | Source of truth | Phân loại mặc định |
| --- | --- | --- | --- |
| customers | Customer operations | Customer service | Confidential |
| customer_addresses | Customer operations | Customer service | Confidential |
| products | Catalog team | Catalog service | Internal/Public theo field |
| inventory | Inventory operations | Inventory service | Internal |
| orders | Commerce operations | Order service | Confidential |
| order_items | Commerce operations | Order service | Internal/Confidential do snapshot |
| payments | Finance/Payment operations | Payment service/provider reference | Confidential |

Owner chịu trách nhiệm định nghĩa nghiệp vụ và chất lượng dữ liệu; source of truth là nơi có thẩm quyền ghi nhận giá trị chuẩn. Quyền quản trị database không tự động biến DBA thành owner nghiệp vụ.

### 5.2. Business glossary cho case study

| Thuật ngữ | Định nghĩa |
| --- | --- |
| Customer | Cá nhân hoặc tổ chức có tài khoản mua hàng. |
| Product | Sản phẩm đang được quản lý trong catalog. |
| Available quantity | Số lượng có thể được giữ để bán, bằng on_hand_quantity trừ reserved_quantity. |
| Order | Cam kết mua hàng được tạo tại một thời điểm. |
| Order item | Một dòng sản phẩm, số lượng và giá chốt trong đơn. |
| Payment attempt | Một lần yêu cầu nhà cung cấp xử lý khoản thanh toán cho đơn. |
| Snapshot | Bản sao giá trị tại thời điểm nghiệp vụ xảy ra, giữ nguyên khi dữ liệu nguồn thay đổi. |
| Idempotency key | Khóa nhận diện một thao tác logic để retry không tạo hiệu ứng trùng. |

### 5.3. Phân loại độ nhạy

| Nhãn | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Public | Tên sản phẩm công khai, SKU công khai. | Có thể hiển thị theo chính sách sản phẩm. |
| Internal | Trạng thái xử lý, số lượng tồn kho nội bộ. | Chỉ dùng trong phạm vi hệ thống/nhân viên được phép. |
| Confidential | Email, số điện thoại, địa chỉ giao hàng. | Giới hạn quyền, mã hóa khi truyền/lưu theo chính sách, audit truy cập. |
| Restricted | Token thanh toán, secret, thông tin xác thực. | Không lưu nếu không cần; dùng vault/tokenization và quyền tối thiểu. |

Ví dụ này không lưu PAN/CVV thẻ thanh toán. Ứng dụng nên dùng token hoặc reference do nhà cung cấp thanh toán cấp; không đưa dữ liệu thẻ nhạy cảm vào bảng payments.

## 6. Từ điển dữ liệu: customers và customer_addresses

### 6.1. Bảng customers

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| customer_id | BIGINT | Không | Identity | PK | ID nội bộ; ví dụ 10001. |
| email | VARCHAR(320) | Không | — | UNIQUE | Email canonical của tài khoản; Confidential. |
| full_name | VARCHAR(150) | Không | — | CHECK length > 0 ở ứng dụng/DB | Tên hiển thị; Confidential. |
| phone | VARCHAR(32) | Có | NULL | Validation format ở ứng dụng | Số liên hệ; Confidential. |
| created_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | — | Thời điểm tạo hồ sơ. |
| updated_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | Ứng dụng/trigger cập nhật khi sửa | Thời điểm cập nhật gần nhất. |
| is_active | BOOLEAN | Không | TRUE | — | Tài khoản còn được phép sử dụng hay không. |

**Quy tắc bổ sung:** ứng dụng chuẩn hóa email trước khi lưu, ví dụ trim khoảng trắng và chuyển về dạng canonical theo chính sách đăng nhập. UNIQUE ngăn trùng giá trị đã chuẩn hóa. Nếu cần semantics case-insensitive ở DBMS, có thể dùng kiểu/collation hoặc unique expression index phù hợp thay cho constraint hiện tại.

### 6.2. Bảng customer_addresses

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| address_id | BIGINT | Không | Identity | PK | ID địa chỉ; 30001. |
| customer_id | BIGINT | Không | — | FK → customers.customer_id | Chủ sở hữu địa chỉ. |
| recipient_name | VARCHAR(150) | Không | — | — | Người nhận hàng. |
| recipient_phone | VARCHAR(32) | Không | — | Validation format | Số điện thoại người nhận; Confidential. |
| address_line1 | VARCHAR(200) | Không | — | — | Địa chỉ chính. |
| address_line2 | VARCHAR(200) | Có | NULL | — | Căn hộ/tầng/chỉ dẫn bổ sung. |
| ward | VARCHAR(120) | Có | NULL | — | Phường/xã theo dữ liệu địa chỉ. |
| district | VARCHAR(120) | Có | NULL | — | Quận/huyện hoặc đơn vị tương ứng. |
| city | VARCHAR(120) | Không | — | — | Tỉnh/thành phố. |
| postal_code | VARCHAR(20) | Có | NULL | — | Mã bưu chính. |
| country_code | CHAR(2) | Không | — | Mã quốc gia ISO 3166-1 alpha-2 | Ví dụ VN. |
| is_default | BOOLEAN | Không | FALSE | Tối đa một địa chỉ mặc định/khách hàng | Địa chỉ được chọn mặc định. |
| created_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | — | Thời điểm lưu địa chỉ. |

Địa chỉ là dữ liệu cá nhân. Quyền đọc cần giới hạn theo vai trò nghiệp vụ; log không nên ghi nguyên văn địa chỉ hoặc số điện thoại nếu không cần.

## 7. Từ điển dữ liệu: products và inventory

### 7.1. Bảng products

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| product_id | BIGINT | Không | Identity | PK | ID sản phẩm nội bộ. |
| sku | VARCHAR(64) | Không | — | UNIQUE | Mã SKU; Public/Internal tùy chính sách. |
| product_name | VARCHAR(200) | Không | — | — | Tên sản phẩm hiện tại. |
| description | TEXT | Có | NULL | — | Mô tả sản phẩm. |
| unit_price | NUMERIC(14,2) | Không | — | CHECK >= 0 | Giá bán hiện tại theo currency. |
| currency | CHAR(3) | Không | — | Mã ISO 4217 | Ví dụ VND. |
| is_active | BOOLEAN | Không | TRUE | — | Sản phẩm còn được bán hay không. |
| created_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | — | Thời điểm tạo sản phẩm. |
| updated_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | App/trigger cập nhật | Thời điểm sửa gần nhất. |

unit_price là giá hiện tại trong catalog. Khi tạo đơn, giá được sao chép vào order_items để bảo toàn giá đã chốt. Không dùng giá hiện tại để tính lại hóa đơn cũ.

### 7.2. Bảng inventory

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| product_id | BIGINT | Không | — | PK và FK → products.product_id | Một dòng tồn kho cho mỗi sản phẩm trong phạm vi mô hình. |
| on_hand_quantity | BIGINT | Không | 0 | CHECK >= 0 | Số lượng thực tế đang có. |
| reserved_quantity | BIGINT | Không | 0 | CHECK 0 <= reserved <= on_hand | Số lượng đã giữ cho đơn chưa hoàn tất. |
| updated_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | App/trigger cập nhật | Thời điểm điều chỉnh tồn kho. |

Available quantity là giá trị suy ra:

\[
\text{available} = \text{on\_hand\_quantity} - \text{reserved\_quantity}
\]

Không lưu thêm available_quantity nếu có thể tính nhất quán từ hai cột trên; lưu cả ba giá trị sẽ tạo nguy cơ lệch. Nếu workload cần cache/denormalize giá trị available, phải xác định cơ chế cập nhật và kiểm tra.

**Giới hạn phạm vi:** một dòng inventory cho mỗi product chỉ đủ khi hệ thống có một kho logic. Với nhiều kho, cần bảng warehouses và khóa ghép (warehouse_id, product_id); dictionary phải được cập nhật cùng ER model.

## 8. Từ điển dữ liệu: orders và order_items

### 8.1. Bảng orders

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| order_id | BIGINT | Không | Identity | PK | ID nội bộ. |
| order_number | VARCHAR(32) | Không | — | UNIQUE | Mã đơn công khai, ví dụ ORD-2026-001001. |
| customer_id | BIGINT | Không | — | FK → customers.customer_id | Khách hàng đặt đơn. |
| status | VARCHAR(24) | Không | PENDING_PAYMENT | CHECK code list | Trạng thái vòng đời đơn. |
| currency | CHAR(3) | Không | — | ISO 4217 | Tiền tệ áp dụng cho toàn đơn. |
| subtotal_amount | NUMERIC(14,2) | Không | 0 | CHECK >= 0 | Tổng line_total của các dòng; ứng dụng tính trong transaction. |
| shipping_fee | NUMERIC(14,2) | Không | 0 | CHECK >= 0 | Phí giao hàng đã chốt. |
| discount_amount | NUMERIC(14,2) | Không | 0 | CHECK 0 <= discount <= subtotal | Tổng giảm giá của đơn. |
| total_amount | NUMERIC(14,2) | Không | Generated | Generated = subtotal + shipping - discount | Tổng tiền đơn trước/không gồm các khoản ngoài phạm vi mô hình. |
| recipient_name | VARCHAR(150) | Không | — | Snapshot | Người nhận tại thời điểm đặt hàng; Confidential. |
| recipient_phone | VARCHAR(32) | Không | — | Snapshot | Số liên hệ giao hàng; Confidential. |
| shipping_address_line1 | VARCHAR(200) | Không | — | Snapshot | Địa chỉ chính đã chốt. |
| shipping_address_line2 | VARCHAR(200) | Có | NULL | Snapshot | Địa chỉ bổ sung. |
| shipping_ward | VARCHAR(120) | Có | NULL | Snapshot | Phường/xã đã chốt. |
| shipping_district | VARCHAR(120) | Có | NULL | Snapshot | Quận/huyện đã chốt. |
| shipping_city | VARCHAR(120) | Không | — | Snapshot | Tỉnh/thành phố đã chốt. |
| shipping_postal_code | VARCHAR(20) | Có | NULL | Snapshot | Mã bưu chính tại thời điểm đặt. |
| shipping_country_code | CHAR(2) | Không | — | ISO 3166-1 alpha-2 | Quốc gia giao hàng. |
| created_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | — | Thời điểm tạo đơn. |
| updated_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | App/trigger cập nhật | Thời điểm thay đổi gần nhất. |

Trạng thái ví dụ:

| Code | Ý nghĩa |
| --- | --- |
| PENDING_PAYMENT | Đã tạo đơn, đang chờ thanh toán. |
| PAID | Đã xác nhận thanh toán. |
| PROCESSING | Đang chuẩn bị hàng. |
| SHIPPED | Đã bàn giao vận chuyển. |
| COMPLETED | Hoàn tất theo quy trình. |
| CANCELLED | Đã hủy. |
| REFUNDED | Đã hoàn tiền toàn bộ theo phạm vi đơn giản của case study. |

Trạng thái không chỉ là chuỗi tùy ý. Ứng dụng phải kiểm soát transition hợp lệ, ví dụ không chuyển một đơn CANCELLED trở lại SHIPPED nếu không có quy trình nghiệp vụ rõ ràng. CHECK chỉ giới hạn tập giá trị, không tự kiểm soát mọi transition.

### 8.2. Bảng order_items

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| order_item_id | BIGINT | Không | Identity | PK | ID dòng đơn. |
| order_id | BIGINT | Không | — | FK → orders.order_id | Đơn chứa dòng này. |
| line_no | SMALLINT | Không | — | UNIQUE cùng order_id; CHECK > 0 | Số thứ tự dòng trong đơn. |
| product_id | BIGINT | Không | — | FK → products.product_id | Sản phẩm nguồn. |
| sku_snapshot | VARCHAR(64) | Không | — | Snapshot | SKU lúc mua. |
| product_name_snapshot | VARCHAR(200) | Không | — | Snapshot | Tên sản phẩm lúc mua. |
| quantity | INTEGER | Không | — | CHECK > 0 | Số lượng mua. |
| unit_price | NUMERIC(14,2) | Không | — | CHECK >= 0 | Đơn giá đã chốt trong đơn. |
| line_total | NUMERIC(14,2) | Không | Generated | quantity × unit_price | Thành tiền dòng, tính tự động. |

product_id giữ liên kết về catalog để tra cứu nguồn; sku_snapshot, product_name_snapshot và unit_price giữ nội dung lịch sử. Nếu sản phẩm đổi tên/giá sau đó, hóa đơn cũ không thay đổi.

line_total được sinh từ quantity và unit_price nên không cần ứng dụng ghi thêm một giá trị có thể lệch. subtotal_amount ở order là tổng các line_total; vì đó là phép tổng hợp nhiều hàng, ứng dụng phải tính/kiểm tra trong transaction.

## 9. Từ điển dữ liệu: payments

### 9.1. Bảng payments

| Cột | Kiểu | NULL | Default | Khóa/quy tắc | Ý nghĩa và ví dụ |
| --- | --- | --- | --- | --- | --- |
| payment_id | BIGINT | Không | Identity | PK | ID lần thử thanh toán. |
| order_id | BIGINT | Không | — | FK → orders.order_id | Đơn được thanh toán. |
| provider | VARCHAR(40) | Không | — | Code list do hệ thống quản lý | Nhà cung cấp thanh toán. |
| provider_reference | VARCHAR(120) | Có | NULL | UNIQUE cùng provider khi có giá trị | Mã giao dịch do nhà cung cấp trả về. |
| idempotency_key | UUID | Không | — | UNIQUE | Khóa nhận diện một yêu cầu logic. |
| amount | NUMERIC(14,2) | Không | — | CHECK > 0 | Số tiền yêu cầu thanh toán. |
| currency | CHAR(3) | Không | — | ISO 4217 | Tiền tệ của khoản thanh toán. |
| status | VARCHAR(20) | Không | PENDING | CHECK code list | Trạng thái lần thử. |
| created_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | — | Thời điểm tạo payment attempt. |
| updated_at | TIMESTAMPTZ | Không | CURRENT_TIMESTAMP | App/trigger cập nhật | Thời điểm cập nhật gần nhất. |

Trạng thái payment ví dụ: PENDING, AUTHORIZED, CAPTURED, FAILED, CANCELLED, REFUNDED. Một đơn có thể có nhiều lần thử; không đặt UNIQUE trên order_id.

provider_reference có thể NULL trước khi nhà cung cấp trả mã. Trong PostgreSQL, UNIQUE constraint mặc định cho phép nhiều NULL; các DBMS có semantics NULL trong unique index khác nhau nên cần xác minh khi chuyển hệ.

Không lưu số thẻ đầy đủ, CVV hoặc secret nhà cung cấp trong bảng này. Dùng token/reference an toàn và quản lý secret ngoài database theo chính sách.

## 10. PostgreSQL DDL cho mô hình đã mô tả

DDL là hợp đồng thực thi. Mọi PK, FK, CHECK, UNIQUE, generated column và index cần khớp với từ điển dữ liệu.

### 10.1. Tạo bảng khách hàng và địa chỉ

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT chk_customers_name
        CHECK (length(trim(full_name)) > 0)
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(32) NOT NULL,
    address_line1 VARCHAR(200) NOT NULL,
    address_line2 VARCHAR(200),
    ward VARCHAR(120),
    district VARCHAR(120),
    city VARCHAR(120) NOT NULL,
    postal_code VARCHAR(20),
    country_code CHAR(2) NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_customer_addresses_customer
ON customer_addresses (customer_id);

CREATE UNIQUE INDEX uq_customer_default_address
ON customer_addresses (customer_id)
WHERE is_default = TRUE;
```

Unique partial index bảo đảm một customer có tối đa một địa chỉ mặc định trong các hàng hiện có. Để đổi địa chỉ mặc định, ứng dụng cần thực hiện bỏ cờ địa chỉ cũ và bật cờ địa chỉ mới trong transaction; xử lý xung đột đồng thời theo lỗi unique.

### 10.2. Tạo bảng sản phẩm và tồn kho

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    description TEXT,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id) ON DELETE RESTRICT,
    on_hand_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (on_hand_quantity >= 0),
    reserved_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (
            reserved_quantity >= 0
            AND reserved_quantity <= on_hand_quantity
        ),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

PK của inventory đồng thời là FK tới products, thể hiện quan hệ một-một trong phạm vi case study. Nếu cần nhiều kho, thay PK này bằng khóa ghép hoặc inventory_id cùng UNIQUE(warehouse_id, product_id).

### 10.3. Tạo bảng đơn hàng và dòng đơn

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(32) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING_PAYMENT'
        CHECK (status IN (
            'PENDING_PAYMENT', 'PAID', 'PROCESSING',
            'SHIPPED', 'COMPLETED', 'CANCELLED', 'REFUNDED'
        )),
    currency CHAR(3) NOT NULL,
    subtotal_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (subtotal_amount >= 0),
    shipping_fee NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (shipping_fee >= 0),
    discount_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (
            discount_amount >= 0
            AND discount_amount <= subtotal_amount
        ),
    total_amount NUMERIC(14, 2) GENERATED ALWAYS AS (
        subtotal_amount + shipping_fee - discount_amount
    ) STORED NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(32) NOT NULL,
    shipping_address_line1 VARCHAR(200) NOT NULL,
    shipping_address_line2 VARCHAR(200),
    shipping_ward VARCHAR(120),
    shipping_district VARCHAR(120),
    shipping_city VARCHAR(120) NOT NULL,
    shipping_postal_code VARCHAR(20),
    shipping_country_code CHAR(2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no SMALLINT NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    sku_snapshot VARCHAR(64) NOT NULL,
    product_name_snapshot VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(14, 2) GENERATED ALWAYS AS (
        quantity * unit_price
    ) STORED NOT NULL,
    CONSTRAINT uq_order_item_line UNIQUE (order_id, line_no)
);
```

DDL không tự bảo đảm subtotal_amount bằng SUM(line_total) của các dòng đơn. Use case tạo đơn phải ghi các dòng và tổng tiền trong cùng transaction, tính subtotal từ dữ liệu đã chốt và kiểm tra số hàng/giá. Có thể dùng trigger hoặc mô hình khác nếu muốn DBMS tự duy trì tổng, nhưng cần cân nhắc độ phức tạp và tính minh bạch.

### 10.4. Tạo bảng thanh toán

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    provider VARCHAR(40) NOT NULL,
    provider_reference VARCHAR(120),
    idempotency_key UUID NOT NULL UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN (
            'PENDING', 'AUTHORIZED', 'CAPTURED',
            'FAILED', 'CANCELLED', 'REFUNDED'
        )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_payment_provider_reference
        UNIQUE (provider, provider_reference)
);
```

UNIQUE(provider, provider_reference) cho phép nhiều NULL trong PostgreSQL theo mặc định; khi provider_reference đã có giá trị thì không được trùng trong cùng provider. Cần kiểm tra semantics khi dùng DBMS khác.

Các cột updated_at có DEFAULT chỉ tự nhận thời điểm khi INSERT không truyền giá trị. PostgreSQL không tự cập nhật chúng khi UPDATE trong DDL trên; ứng dụng phải gán updated_at = CURRENT_TIMESTAMP hoặc nhóm phải bổ sung trigger đã được tài liệu hóa.

## 11. Index và truy vấn cần hỗ trợ

Index không được thêm chỉ vì cột tồn tại. Chúng phải gắn với truy vấn cụ thể.

### 11.1. Workload truy vấn giả định

| Mã | Truy vấn nghiệp vụ | Tần suất tương đối | Index có thể hỗ trợ |
| --- | --- | --- | --- |
| Q1 | Tìm khách hàng bằng email khi đăng nhập. | Cao | UNIQUE customers(email). |
| Q2 | Liệt kê đơn gần nhất của một khách hàng. | Cao | orders(customer_id, created_at DESC). |
| Q3 | Nhân viên xem các đơn đang chờ xử lý. | Cao | Partial index trên created_at cho trạng thái mở. |
| Q4 | Mở chi tiết các dòng của một đơn. | Cao | UNIQUE(order_id, line_no) có prefix order_id. |
| Q5 | Tìm đơn có chứa một sản phẩm. | Trung bình | order_items(product_id). |
| Q6 | Xem lịch sử lần thử thanh toán của đơn. | Trung bình | payments(order_id, created_at DESC). |
| Q7 | Tìm địa chỉ của khách hàng. | Trung bình | customer_addresses(customer_id). |

### 11.2. Tạo index theo workload

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC);

CREATE INDEX idx_orders_open_created
ON orders (created_at)
WHERE status IN ('PENDING_PAYMENT', 'PROCESSING');

CREATE INDEX idx_order_items_product
ON order_items (product_id);

CREATE INDEX idx_payments_order_created
ON payments (order_id, created_at DESC);
```

Không tạo index riêng trên order_items.order_id vì UNIQUE(order_id, line_no) đã tạo index có prefix order_id trong PostgreSQL. Không tạo index riêng trên orders.customer_id nếu composite index trên đã đáp ứng lookup theo customer.

### 11.3. Kiểm chứng

Sau khi nạp dữ liệu đại diện, dùng EXPLAIN (ANALYZE, BUFFERS) trên PostgreSQL để kiểm tra:

- Query có dùng index dự kiến không?
- Estimated rows có gần actual rows không?
- Có sort hoặc scan lớn không?
- Index lookup có dẫn đến quá nhiều heap fetch không?
- SELECT có nhanh hơn trong khi INSERT/UPDATE có chậm đáng kể không?

## 12. Giải trình các quyết định thiết kế

Một data dictionary hoàn chỉnh phải trả lời không chỉ “đã tạo cột gì?” mà còn “vì sao chọn như vậy?”. Bảng sau là mẫu giải trình cho case study.

| Quyết định | Lý do chọn | Trade-off/giới hạn | Khi nào cần xem xét lại? |
| --- | --- | --- | --- |
| Dùng relational database cho order và payment record | Nhiều quan hệ, khóa ngoại, ràng buộc và transaction cần phối hợp. | Join và migration cần quản lý; scale phân tán có thể phức tạp. | Khi workload/scale hoặc access pattern thay đổi đáng kể. |
| Dùng surrogate BIGINT identity làm PK nội bộ | Khóa ngắn, ổn định, tách khỏi mã nghiệp vụ có thể thay đổi. | Không mang ý nghĩa nghiệp vụ; ID có thể đoán nếu lộ ra ngoài. | Khi cần ID tạo phân tán, đồng bộ đa vùng hoặc không tuần tự. |
| Giữ UNIQUE trên email và SKU | Bảo vệ định danh nghiệp vụ ở tầng database. | Unique index tốn storage và chi phí ghi; email cần canonicalization. | Khi quy tắc uniqueness thay đổi theo tenant hoặc vùng. |
| Dùng NUMERIC cho tiền | Tránh sai số nhị phân của FLOAT/DOUBLE. | Có chi phí lưu trữ/tính toán; precision/scale phải chọn đúng. | Khi hỗ trợ tiền tệ có số chữ số thập phân khác hoặc tính toán thuế phức tạp. |
| Dùng TIMESTAMPTZ cho thời điểm | Lưu một thời điểm có semantics timezone rõ. | Hiển thị theo timezone người dùng cần xử lý ở ứng dụng. | Khi lưu ngày nghiệp vụ không phải thời điểm, ví dụ ngày sinh hoặc ngày hiệu lực. |
| Tách order_items khỏi orders | Một order có nhiều dòng; giảm lặp header và hỗ trợ truy vấn từng dòng. | Cần join và transaction khi tạo đơn. | Khi workload đọc toàn aggregate áp đảo và có giải pháp cache/read model phù hợp. |
| Snapshot tên/SKU/giá trong order_items | Bảo toàn thông tin lịch sử tại thời điểm mua. | Lặp dữ liệu catalog; phải phân biệt snapshot và nguồn hiện tại. | Khi yêu cầu pháp lý hoặc nghiệp vụ cần lưu thêm phiên bản catalog/thuế/khuyến mãi. |
| Snapshot địa chỉ trong orders | Địa chỉ hồ sơ có thể thay đổi sau khi mua. | Lặp thông tin cá nhân và tăng yêu cầu bảo vệ/retention. | Khi cần lưu lịch sử địa chỉ đầy đủ hoặc mô hình giao hàng nhiều kiện. |
| Generated line_total và total_amount | Tránh ghi giá trị tính toán có thể lệch với đầu vào. | Không thay thế kiểm tra tổng nhiều dòng; generated column phụ thuộc DBMS. | Khi công thức tính tiền thay đổi hoặc có nhiều loại thuế/phí. |
| Inventory giữ on_hand và reserved | Có thể suy ra available mà không lưu trùng. | Cần transaction và thao tác cập nhật nguyên tử; mô hình một kho. | Khi có nhiều kho, lot, serial hoặc reservation theo thời hạn. |
| FK dùng ON DELETE RESTRICT | Bảo vệ lịch sử đơn và payment khỏi xóa dây chuyền. | Cần quy trình vô hiệu hóa/ẩn dữ liệu thay vì xóa cứng. | Khi có chính sách xóa/anonymize theo yêu cầu pháp lý và đã xử lý phụ thuộc. |
| Một order có nhiều payment attempt | Retry/thất bại không ghi đè lịch sử lần thử trước. | Cần idempotency và quy tắc chọn payment thành công. | Khi hỗ trợ capture/refund nhiều lần hoặc payment split. |
| Partial index cho order đang mở | Phục vụ hàng đợi vận hành với tập con trạng thái. | Khi trạng thái thay đổi, hàng có thể vào/ra index; predicate phải khớp query. | Khi phân bố trạng thái hoặc truy vấn vận hành thay đổi. |

### 12.1. Surrogate key và natural key

Natural key là giá trị có ý nghĩa nghiệp vụ, ví dụ email, SKU hoặc order number. Surrogate key là ID kỹ thuật không mang ý nghĩa nghiệp vụ, ví dụ customer_id.

Thiết kế thường dùng cả hai:

- Surrogate key làm PK và FK nội bộ.
- Natural key có UNIQUE constraint để bảo vệ quy tắc nghiệp vụ.

Email có thể thay đổi, SKU có thể được tái cấu trúc theo chính sách catalog và order number có thể có format riêng. Nếu dùng chúng làm PK, thay đổi nghiệp vụ sẽ lan qua mọi FK.

### 12.2. Vì sao dùng NUMERIC cho tiền?

FLOAT/DOUBLE lưu số thực theo biểu diễn nhị phân, có thể không biểu diễn chính xác một số thập phân như 0,1. Với tiền, sai số cộng dồn có thể gây lệch đối soát.

NUMERIC(14,2) cho phép 12 chữ số phần nguyên và 2 chữ số thập phân. Đây là ví dụ cho một miền giá trị; hệ thống phải xác định precision/scale theo số tiền tối đa, tiền tệ và quy tắc làm tròn. Không mặc định mọi currency đều có 2 chữ số thập phân.

### 12.3. Vì sao không lưu available_quantity?

Nếu lưu cả on_hand_quantity, reserved_quantity và available_quantity, một lần cập nhật có thể quên sửa một cột, tạo ra dữ liệu mâu thuẫn. Lưu hai giá trị gốc và tính hiệu khi cần giúp giảm nguy cơ lệch.

Nếu phải tối ưu đọc với cache hoặc cột vật hóa, hãy ghi rõ cột nào là nguồn chuẩn, cơ chế cập nhật, cách kiểm tra và quy trình rebuild khi lệch.

### 12.4. Vì sao dùng snapshot lịch sử?

Catalog là dữ liệu hiện tại, còn đơn hàng là bằng chứng của một giao dịch trong quá khứ. Nếu đơn chỉ giữ product_id rồi lấy tên/giá hiện tại khi hiển thị, hóa đơn lịch sử có thể thay đổi sau khi catalog cập nhật.

Snapshot phù hợp với giá, SKU, tên sản phẩm và địa chỉ giao hàng đã chốt. Không nên snapshot mọi thuộc tính một cách máy móc; chỉ giữ những giá trị cần tái hiện nghiệp vụ, đối soát hoặc đáp ứng quy định.

## 13. Referential integrity và chính sách xóa

Foreign key đảm bảo hàng con tham chiếu đến hàng cha hợp lệ. Hành vi khi xóa/cập nhật hàng cha phải được quyết định theo vòng đời nghiệp vụ.

| Hành vi | Ý nghĩa | Trường hợp thường cân nhắc |
| --- | --- | --- |
| RESTRICT/NO ACTION | Ngăn xóa hàng cha khi còn hàng con tham chiếu. | Đơn hàng, thanh toán, dữ liệu lịch sử cần giữ. |
| CASCADE | Xóa hàng con khi xóa hàng cha. | Dữ liệu phụ thuộc hoàn toàn và không cần tồn tại độc lập. |
| SET NULL | Đặt FK ở hàng con thành NULL khi xóa hàng cha. | Quan hệ tùy chọn, lịch sử vẫn giữ nhưng không còn liên kết. |
| SET DEFAULT | Đặt FK về default nếu hợp lệ. | Ít dùng; cần có hàng đích tương ứng. |

Trong case study:

- Không xóa customer khi còn order; khóa tài khoản bằng is_active.
- Không xóa product đã xuất hiện trong order; đánh dấu is_active = false.
- Không xóa order khi có order_items hoặc payments.
- Địa chỉ lưu trong customer_addresses có thể được ẩn/ngừng dùng; snapshot trong order vẫn cần được bảo vệ theo retention.

### 13.1. Xóa mềm không phải giải pháp cho mọi dữ liệu

Soft delete dùng cột như deleted_at hoặc is_active để đánh dấu trạng thái. Nó giúp giữ lịch sử và khôi phục thao tác nhầm, nhưng:

- Query phải lọc đúng trạng thái.
- UNIQUE constraint có thể cần partial unique index nếu cho phép tái sử dụng giá trị.
- Dữ liệu cá nhân có thể vẫn cần xóa/anonymize theo chính sách.
- Bảng lớn tích lũy hàng inactive có thể cần archive/partition/retention.

Phải phân biệt ngừng kinh doanh, khóa tài khoản, xóa theo yêu cầu chủ thể dữ liệu và xóa vật lý theo retention. Chúng là các nghiệp vụ khác nhau.

### 13.2. Constraint và validation ở ứng dụng

Nên đặt quy tắc toàn vẹn cơ bản trong database khi có thể:

- NOT NULL cho trường bắt buộc.
- CHECK cho miền giá trị đơn giản.
- UNIQUE cho định danh không trùng.
- FK cho quan hệ tham chiếu.
- Generated column cho phép tính từ cùng một hàng.

Ứng dụng vẫn cần validation thân thiện với người dùng, kiểm soát transition, quy tắc liên bảng, quyền và side effect. Validation ở ứng dụng không thay thế constraint vì nhiều client/job có thể cùng ghi vào database.

Ví dụ, database có thể bảo đảm payment.amount > 0 và order_id tồn tại, nhưng quy tắc payment.currency phải khớp orders.currency và payment.amount phải khớp số tiền được yêu cầu cần được xác nhận trong use case/transaction. Tương tự, product.currency phải tương thích với currency của order trước khi chốt giá.

## 14. Truy vấn mẫu để kiểm tra mô hình

Các truy vấn dưới đây giúp kiểm tra dictionary có hỗ trợ access pattern đã nêu.

### 14.1. Tìm khách hàng bằng email

```sql
SELECT customer_id, full_name, is_active
FROM customers
WHERE email = 'buyer@example.test';
```

Email là Confidential. Không nên ghi giá trị email thật vào log truy vấn hoặc ví dụ tài liệu công khai nếu không cần.

### 14.2. Liệt kê đơn gần nhất của một khách hàng

```sql
SELECT
    order_number,
    status,
    total_amount,
    currency,
    created_at
FROM orders
WHERE customer_id = 10001
ORDER BY created_at DESC
LIMIT 20;
```

Composite index theo customer_id và created_at hỗ trợ lọc theo khách hàng rồi lấy các đơn mới nhất. Cần xác nhận bằng execution plan trên dữ liệu đại diện.

### 14.3. Xem chi tiết dòng đơn

```sql
SELECT
    line_no,
    sku_snapshot,
    product_name_snapshot,
    quantity,
    unit_price,
    line_total
FROM order_items
WHERE order_id = 50001
ORDER BY line_no;
```

UNIQUE(order_id, line_no) cung cấp index có prefix order_id, phù hợp để tìm dòng của một đơn và trả theo line_no.

### 14.4. Tính số lượng có thể bán

```sql
SELECT
    product_id,
    on_hand_quantity - reserved_quantity AS available_quantity
FROM inventory
WHERE product_id = 9001;
```

Giá trị hiển thị có thể được cache nếu chấp nhận độ trễ, nhưng quyết định giữ tồn kho phải dựa vào thao tác nguyên tử trên nguồn chuẩn.

## 15. Transaction mẫu: tạo đơn và giữ tồn kho

Một thao tác tạo đơn có thể gồm:

1. Xác thực customer, product, giá và currency.
2. Tạo order header cùng snapshot địa chỉ.
3. Giữ tồn kho cho từng product.
4. Tạo order_items với snapshot SKU/tên/đơn giá.
5. Tính subtotal từ line_total và cập nhật order.
6. Commit nếu mọi bước thành công; rollback nếu bất kỳ bước bắt buộc nào thất bại.

### 15.1. Cập nhật tồn kho có điều kiện

Ví dụ một dòng sản phẩm trong PostgreSQL:

```sql
UPDATE inventory
SET reserved_quantity = reserved_quantity + $1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = $2
  AND on_hand_quantity - reserved_quantity >= $1;
```

Ứng dụng phải kiểm tra số hàng bị tác động bằng 1. Nếu là 0, sản phẩm không tồn tại hoặc không còn đủ hàng để giữ; transaction phải rollback. Không đọc available trước rồi mới cập nhật vô điều kiện vì request khác có thể thay đổi tồn kho giữa hai thao tác.

Vòng đời reservation cần được mô tả cùng từ điển và use case:

- Khi giữ hàng: tăng reserved_quantity nếu available đủ.
- Khi hủy đơn trước khi xuất kho: giảm reserved_quantity.
- Khi xuất kho: giảm cả on_hand_quantity và reserved_quantity trong cùng transaction.
- Mỗi thao tác phải kiểm tra số hàng bị cập nhật và bảo đảm reserved_quantity không âm hoặc vượt on_hand_quantity.

Mô hình hiện tại chỉ lưu số lượng tổng hợp. Nếu cần audit từng lần nhập/xuất/điều chỉnh, hãy thêm bảng inventory_movements có movement_id, product_id, quantity_delta, movement_type, reference_id, created_at và actor; không cố dùng updated_at để thay thế lịch sử biến động.

### 15.2. Transaction pseudocode

```text
BEGIN;

INSERT INTO orders (...)
VALUES (...)
RETURNING order_id;

-- Với từng product, theo thứ tự product_id tăng dần:
UPDATE inventory
SET reserved_quantity = reserved_quantity + quantity
WHERE product_id = product_id_input
  AND on_hand_quantity - reserved_quantity >= quantity;

-- Nếu UPDATE không tác động đúng 1 hàng: ROLLBACK.

INSERT INTO order_items (...);
-- Lặp lại cho các dòng còn lại.

UPDATE orders
SET subtotal_amount = sum_of_line_totals,
    shipping_fee = agreed_shipping_fee,
    discount_amount = agreed_discount
WHERE order_id = created_order_id;

COMMIT;
```

Đây là pseudocode mô tả trình tự; các dấu ba chấm và biến đầu vào phải được thay bằng prepared statement trong ứng dụng. Tất cả bước database phải dùng cùng transaction. Nếu có nhiều sản phẩm, xử lý theo thứ tự product_id ổn định để giảm nguy cơ deadlock; vẫn phải có chính sách xử lý deadlock/retry.

### 15.3. Gọi cổng thanh toán ở ngoài transaction

Không mở transaction rồi chờ HTTP response của nhà cung cấp. Có thể:

1. Tạo payment attempt trạng thái PENDING và commit.
2. Gọi provider bằng idempotency key ổn định.
3. Nhận kết quả hoặc xử lý timeout không rõ kết quả.
4. Cập nhật payment status và order status bằng transaction ngắn.
5. Nếu retry, dùng lại cùng idempotency key cho cùng thao tác logic và đối soát khi trạng thái không rõ.

Trong hệ thống production, outbox/event worker có thể bảo đảm việc phát yêu cầu thanh toán không bị mất giữa lúc commit database và gửi message. Nếu thêm outbox, phải thêm bảng đó vào ER model và data dictionary; không nên dùng một thành phần không được tài liệu hóa.

## 16. Kiểm tra chất lượng dữ liệu và tính nhất quán của tài liệu

Data dictionary cần gắn với các quy tắc có thể kiểm tra.

### 16.1. Ma trận chất lượng dữ liệu

| Quy tắc | Kiểm tra ở đâu? | Ví dụ |
| --- | --- | --- |
| Email không trùng | UNIQUE + chuẩn hóa ở ứng dụng | Không có hai customer cùng email canonical. |
| SKU không trùng | UNIQUE | Mỗi SKU chỉ thuộc một product. |
| Giá không âm | CHECK | unit_price >= 0. |
| Số lượng mua dương | CHECK | quantity > 0. |
| Tồn kho hợp lệ | CHECK + conditional UPDATE | reserved <= on_hand. |
| Dòng đơn có đơn và sản phẩm | FK + NOT NULL | Không có order_item mồ côi. |
| Payment attempt không bị tạo trùng do retry | UNIQUE idempotency_key | Cùng request key không tạo hai thao tác logic. |
| Tổng tiền đơn khớp dòng | Transaction/use case reconciliation | subtotal = SUM(line_total). |
| Currency nhất quán | Validation nghiệp vụ trong transaction | Payment currency khớp order currency theo quy tắc. |
| Status transition hợp lệ | State machine/service rule | Không chuyển từ CANCELLED sang SHIPPED ngoài quy trình. |

### 16.2. Đối chiếu từ điển với DDL

Trước khi bàn giao, kiểm tra từng chiều:

- Mỗi cột trong DDL đều có entry trong dictionary.
- Mỗi entry trong dictionary đều tồn tại trong DDL hoặc được ghi rõ là derived/business-only.
- Kiểu, precision, length và nullability khớp.
- Default trong tài liệu khớp default của DDL.
- PK, FK, UNIQUE, CHECK và generated expression được mô tả đầy đủ.
- Index có tên, cột, thứ tự và predicate được ghi lại.
- Ví dụ dữ liệu không vi phạm constraint.
- Từ điển có định nghĩa cho mọi status/code list.
- Snapshot và dữ liệu hiện tại được phân biệt rõ.

### 16.3. Đối chiếu ER model với FK

Với mỗi đường quan hệ trên ER diagram, phải có:

1. FK tương ứng hoặc ghi rõ đây là quan hệ logic ngoài database.
2. Cardinality và optionality rõ ràng.
3. Quy tắc ON DELETE/ON UPDATE.
4. Index phía bảng con nếu workload cần.
5. Lý do nếu không dùng FK vật lý, ví dụ dữ liệu tham chiếu qua service boundary.

Không nên vẽ quan hệ trên ER diagram nhưng quên FK trong DDL mà không giải thích.

## 17. Bảo mật, quyền truy cập và retention

Từ điển dữ liệu giúp nhận diện trường nhạy cảm để thiết kế quyền và vòng đời.

### 17.1. Phân quyền theo vai trò

| Vai trò | Quyền điển hình | Giới hạn |
| --- | --- | --- |
| Customer API | Đọc hồ sơ/đơn của chính customer; tạo yêu cầu mua. | Không đọc dữ liệu khách hàng khác hoặc tự sửa trạng thái thanh toán. |
| Order service | Tạo/cập nhật order và order_items theo nghiệp vụ. | Chỉ cập nhật trạng thái được phép. |
| Payment worker | Tạo/đọc payment attempt và ghi kết quả provider. | Không đọc/ghi thông tin hồ sơ không cần thiết. |
| Catalog manager | Quản lý product và giá hiện tại. | Không sửa snapshot giá trong order lịch sử. |
| Analyst | Đọc dữ liệu đã tổng hợp hoặc được masking. | Không mặc định có quyền đọc email/địa chỉ. |
| DBA/operator | Quản trị schema, backup, restore và vận hành. | Truy cập dữ liệu nhạy cảm theo quy trình và audit. |

### 17.2. Log và dữ liệu nhạy cảm

- Không log password, token thanh toán, secret hoặc CVV.
- Mask email/phone/address trong log nếu không cần giá trị đầy đủ.
- Hạn chế quyền đọc bảng customer_addresses và snapshot giao hàng.
- Mã hóa dữ liệu khi truyền và lưu theo chính sách.
- Dùng dữ liệu giả lập hoặc đã masking trong môi trường test.

### 17.3. Retention và xóa/anonymize

Retention phải xác định theo loại dữ liệu, mục đích, yêu cầu pháp lý và nhu cầu đối soát. Không áp dụng một thời hạn chung cho tất cả bảng.

Ví dụ, payment record và order có thể cần lưu theo yêu cầu kế toán; hồ sơ khách hàng có thể cần khóa hoặc anonymize khi không còn mục đích sử dụng. Nếu anonymize customer, cần đánh giá snapshot địa chỉ/tên/phone trong order có còn là dữ liệu cá nhân hay không.

Từ điển nên ghi retention class hoặc tham chiếu chính sách quản lý dữ liệu, owner và quy trình xóa. Không tự xóa dữ liệu chỉ dựa trên cột is_active.

## 18. Mẫu giải trình quyết định thiết kế (ADR)

Mỗi quyết định quan trọng nên có một bản ghi ngắn để người review hiểu bối cảnh và trade-off.

```markdown
# ADR-004: Lưu snapshot sản phẩm và địa chỉ trong đơn hàng

## Trạng thái
Accepted

## Bối cảnh
Tên, SKU, giá sản phẩm và địa chỉ khách hàng có thể thay đổi sau khi đơn được tạo.
Đơn hàng cần tái hiện chính xác thông tin đã chốt tại thời điểm mua.

## Quyết định
Lưu product_id để tham chiếu catalog, đồng thời lưu sku_snapshot,
product_name_snapshot và unit_price trong order_items.
Lưu thông tin người nhận/địa chỉ giao hàng trực tiếp trong orders.

## Lựa chọn thay thế
- Chỉ lưu ID và đọc dữ liệu hiện tại từ catalog/customer profile.
- Tạo bảng phiên bản riêng cho sản phẩm và địa chỉ.

## Hệ quả
Tăng dung lượng và có dữ liệu lặp, nhưng giữ được lịch sử giao dịch.
Snapshot phải được bảo vệ và áp dụng retention phù hợp.

## Điều kiện đánh giá lại
Khi có nhiều loại thuế, nhiều kiện giao hàng hoặc yêu cầu audit phiên bản đầy đủ.
```

ADR không thay thế data dictionary. ADR giải thích lý do và hệ quả; dictionary mô tả cấu trúc, ý nghĩa và quy tắc cụ thể.

## 19. Quy trình hoàn thiện bài thực hành

Một nhóm có thể hoàn thiện từ điển dữ liệu theo trình tự:

1. Đọc yêu cầu và đánh dấu danh từ nghiệp vụ thành candidate entity.
2. Ghi động từ/quan hệ và cardinality.
3. Xác định business key, surrogate key và các quy tắc uniqueness.
4. Chọn thuộc tính, kiểu dữ liệu, precision/length và nullability.
5. Xác định PK, FK, UNIQUE, CHECK, default và generated fields.
6. Phân biệt dữ liệu hiện tại với snapshot lịch sử.
7. Xác định access pattern và đề xuất index.
8. Viết DDL trên một DBMS đích cụ thể.
9. Đối chiếu từng field giữa dictionary và DDL.
10. Viết ADR cho quyết định có trade-off đáng kể.
11. Kiểm tra transaction, concurrency và các quy tắc liên bảng.
12. Rà soát security, retention, backup và owner.
13. Nhờ reviewer nghiệp vụ xác nhận thuật ngữ và reviewer kỹ thuật xác nhận triển khai.
14. Cập nhật version của dictionary cùng migration schema.

### 19.1. Template rút gọn cho bảng mới

| Table | Column | Business meaning | Type | Nullable | Default | PK/FK/Unique/Check | Example | Sensitivity | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |  |  |  |  |

### 19.2. Template giải trình quyết định

| Trường | Nội dung cần ghi |
| --- | --- |
| ID và tiêu đề | Mã ADR và tên quyết định. |
| Trạng thái | Proposed, Accepted, Deprecated hoặc Superseded. |
| Bối cảnh | Vấn đề, yêu cầu và giả định. |
| Quyết định | Thiết kế được chọn, đủ cụ thể để triển khai. |
| Lựa chọn thay thế | Các phương án đã cân nhắc. |
| Lý do | Tiêu chí và bằng chứng hỗ trợ. |
| Hệ quả | Lợi ích, chi phí, rủi ro và giới hạn. |
| Điều kiện đánh giá lại | Workload hoặc yêu cầu nào sẽ khiến nhóm xem xét lại. |

### 19.3. Tiêu chí đánh giá bài nộp

| Tiêu chí | Tỷ trọng gợi ý | Dấu hiệu đạt |
| --- | ---: | --- |
| Đúng nghiệp vụ | 20% | Thực thể, quan hệ, trạng thái và snapshot phản ánh yêu cầu. |
| Đầy đủ data dictionary | 25% | Có type, null, default, key, constraint, meaning và sensitivity. |
| Nhất quán ER/DDL | 20% | FK, cardinality, kiểu và constraint khớp tài liệu. |
| Giải trình quyết định | 20% | Nêu lý do, phương án thay thế, trade-off và điều kiện xem lại. |
| Vận hành và chất lượng | 15% | Có index theo workload, security, retention và kiểm tra dữ liệu. |

Điểm số chỉ là gợi ý cho giảng viên. Một bài có thể dùng mô hình khác case study nếu chứng minh được lựa chọn và đáp ứng yêu cầu nghiệp vụ.

## 20. Những lỗi thường gặp khi lập từ điển dữ liệu

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên cột và kiểu | Người đọc không biết ý nghĩa hoặc quy tắc nghiệp vụ. | Thêm business definition, example, owner và sensitivity. |
| Không ghi NULL/default | Developer và tester hiểu khác nhau về dữ liệu thiếu. | Ghi rõ nullable, default và ý nghĩa NULL. |
| Dùng FLOAT cho tiền | Có thể phát sinh sai số thập phân. | Dùng NUMERIC/DECIMAL với precision phù hợp. |
| Dùng ngày giờ không rõ timezone | Báo cáo và sắp xếp thời gian có thể sai. | Phân biệt date và timestamp; quy định timezone. |
| Không phân biệt ID nội bộ và mã nghiệp vụ | Khóa dễ đổi theo quy tắc kinh doanh. | Dùng surrogate PK và unique natural key khi cần. |
| Chỉ giữ product_id trong order item | Giá/tên lịch sử thay đổi theo catalog. | Lưu snapshot trường cần tái hiện giao dịch. |
| Lưu nhiều cột tính toán không có nguồn chuẩn | Các giá trị tổng hợp có thể lệch nhau. | Generated column hoặc xác định quy trình cập nhật/đối soát. |
| Không định nghĩa code list/status transition | Mỗi service có thể dùng status khác nhau. | Ghi glossary, CHECK và state transition rule. |
| Vẽ FK trên ER nhưng không có trong DDL | Database không bảo vệ quan hệ như tài liệu mô tả. | Đối chiếu ER, dictionary và DDL. |
| Thêm index mọi cột | Tăng chi phí ghi, dung lượng và maintenance. | Gắn index với query workload và đo plan. |
| Không ghi ON DELETE | Có thể xóa dây chuyền hoặc bị chặn ngoài dự kiến. | Chọn RESTRICT/CASCADE/SET NULL có lý do. |
| Không ghi dữ liệu nhạy cảm | Có thể cấp quyền/log/backup không phù hợp. | Phân loại sensitivity và retention. |
| Không cập nhật dictionary sau migration | Tài liệu và database lệch nhau. | Cập nhật dictionary trong cùng change review. |

## 21. Bài tập vận dụng có lời giải

### Bài 1 — Chọn khóa chính

Một khách hàng có email có thể thay đổi. Có nên dùng email làm PK của customers không?

**Đáp án:** Thường không. Dùng customer_id làm surrogate PK ổn định và UNIQUE trên email canonical để bảo vệ quy tắc không trùng.

### Bài 2 — Kiểu tiền

Giá sản phẩm cần chính xác đến đơn vị tiền tệ nhỏ nhất. Nên dùng FLOAT hay NUMERIC?

**Đáp án:** NUMERIC/DECIMAL với precision và scale được chọn theo miền giá trị. FLOAT có biểu diễn nhị phân nên không phù hợp mặc định cho số tiền cần thập phân chính xác.

### Bài 3 — NULL và default

Số điện thoại khách hàng chưa được cung cấp nên lưu 0, chuỗi rỗng hay NULL?

**Đáp án:** NULL nếu quy ước là chưa có số điện thoại. 0 và chuỗi rỗng không biểu diễn đúng trạng thái thiếu dữ liệu.

### Bài 4 — Snapshot giá

Catalog đổi giá sau khi khách mua. Vì sao order_items vẫn cần unit_price?

**Đáp án:** unit_price là giá đã chốt tại thời điểm mua; giá hiện tại trong products có thể thay đổi. Snapshot bảo toàn lịch sử và hỗ trợ đối soát.

### Bài 5 — Quan hệ địa chỉ

Khách hàng sửa địa chỉ mặc định sau khi đã đặt đơn. Có nên để orders chỉ tham chiếu address_id?

**Đáp án:** Không nếu cần tái hiện địa chỉ lúc mua. Lưu snapshot địa chỉ trong orders; address_id có thể được lưu thêm để truy vết nguồn nếu nghiệp vụ cần, nhưng không thay thế snapshot.

### Bài 6 — Tồn kho

Một request đọc available = 2, request khác cũng đọc 2, cả hai cùng bán 2. Làm sao ngăn bán vượt tồn?

**Đáp án:** Dùng UPDATE có điều kiện trong transaction, chỉ tăng reserved khi on_hand - reserved >= quantity và kiểm tra số hàng cập nhật. Không dựa vào giá trị đọc trước đó.

### Bài 7 — Unique địa chỉ mặc định

Mỗi khách hàng chỉ được có một địa chỉ mặc định. Có thể dùng UNIQUE(customer_id, is_default) không?

**Đáp án:** Không phù hợp nếu khách hàng có nhiều địa chỉ is_default = false, vì unique sẽ chỉ cho phép một hàng false. Partial unique index trên customer_id với predicate is_default = true phù hợp hơn trong PostgreSQL.

### Bài 8 — Payment attempt

Một đơn thanh toán thất bại rồi thử lại. Có nên UPDATE đè dòng payment cũ thành PENDING không?

**Đáp án:** Không nếu cần lịch sử đối soát. Tạo payment attempt mới với payment_id và idempotency key riêng; giữ attempt cũ ở trạng thái FAILED.

### Bài 9 — Idempotency

Client timeout sau khi gửi yêu cầu thanh toán. Vì sao cần idempotency key?

**Đáp án:** Không biết provider đã xử lý hay chưa. Retry cùng key giúp provider nhận diện cùng một thao tác logic, tránh tạo hiệu ứng thanh toán trùng theo semantics hỗ trợ của provider.

### Bài 10 — Generated column

line_total luôn bằng quantity nhân unit_price. Vì sao generated column có thể phù hợp?

**Đáp án:** Giá trị được tính từ các cột cùng hàng, tránh việc ứng dụng ghi quantity/unit_price mới nhưng quên cập nhật line_total. Cần kiểm tra hỗ trợ generated column của DBMS.

### Bài 11 — Tổng đơn

Vì sao CHECK(total_amount = SUM(order_items.line_total)) không thể đặt trực tiếp trên một hàng orders theo cách thông thường?

**Đáp án:** CHECK constraint thông thường kiểm tra biểu thức trên hàng hiện tại, không thực thi phép tổng hợp qua nhiều hàng/bảng. Cần tính trong transaction, trigger hoặc cơ chế phù hợp khác.

### Bài 12 — ON DELETE

Có nên dùng ON DELETE CASCADE từ customers xuống orders không?

**Đáp án:** Không nếu phải giữ lịch sử đơn và đối soát. RESTRICT kết hợp khóa/anonymize hồ sơ theo chính sách giúp tránh xóa dây chuyền dữ liệu giao dịch.

### Bài 13 — Index

Truy vấn liệt kê đơn mới nhất theo customer_id rất thường xuyên. Index nào đáng thử?

**Đáp án:** Composite B-tree trên (customer_id, created_at DESC). Phải kiểm tra execution plan và đo chi phí ghi/storage trước khi giữ.

### Bài 14 — Từ điển và DDL lệch nhau

Dictionary ghi phone NOT NULL nhưng DDL cho phép NULL. Đây là lỗi gì?

**Đáp án:** Hai tài liệu không nhất quán. Nhóm phải xác định quy tắc nghiệp vụ đúng rồi sửa dictionary hoặc DDL qua migration được review.

### Bài 15 — Giải trình quyết định

Nhóm chọn lưu snapshot tên sản phẩm, giá và địa chỉ trong đơn. Nêu hai lợi ích và hai trade-off.

**Đáp án gợi ý:** Lợi ích: tái hiện nội dung giao dịch tại thời điểm mua; không bị ảnh hưởng khi hồ sơ/catalog đổi. Trade-off: dữ liệu lặp và tăng dung lượng; snapshot có thể chứa dữ liệu cá nhân cần bảo vệ/retention. Ghi rõ nguồn chuẩn và chính sách vòng đời.

## Ghi nhớ

**Từ điển dữ liệu là hợp đồng giữa nghiệp vụ, thiết kế logic và schema thực thi.** Một mục từ điển cần giải thích bảng/cột có nghĩa gì, kiểu dữ liệu nào, có cho NULL không, default là gì, khóa/constraint nào bảo vệ dữ liệu, ví dụ hợp lệ và độ nhạy ra sao.

Để hoàn thiện tài liệu, bắt đầu từ yêu cầu và access pattern; xác định thực thể, quan hệ, khóa và quy tắc; sau đó lập dictionary, viết DDL và đối chiếu hai chiều. Mỗi quyết định quan trọng cần nêu lý do, phương án thay thế, trade-off và điều kiện đánh giá lại.

Trong case study, relational model bảo vệ quan hệ và transaction; snapshot giữ lịch sử đơn; NUMERIC lưu tiền chính xác; CHECK/UNIQUE/FK bảo vệ invariant; index được chọn theo truy vấn. **Một thiết kế tốt không chỉ chạy được hôm nay mà còn giải thích được dữ liệu, bảo vệ được quy tắc và có thể được vận hành, kiểm thử, thay đổi trong suốt vòng đời hệ thống.**
