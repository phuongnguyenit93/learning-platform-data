# Lưu số, ngày giờ hoặc giá trị phân loại bằng kiểu không phù hợp

Một hệ thống bán hàng lưu giá sản phẩm bằng FLOAT, số điện thoại bằng BIGINT, ngày sinh bằng chuỗi VARCHAR và trạng thái đơn hàng bằng văn bản tự do. Ban đầu ứng dụng vẫn hoạt động. Nhưng sau một thời gian, tổng tiền xuất hiện sai số nhỏ, số điện thoại mất số 0 đầu, truy vấn ngày tháng phải chuyển đổi chuỗi, còn báo cáo trạng thái có các nhóm như paid, Paid, PAID và payed.

Đây là lỗi thiết kế dữ liệu phổ biến: **chọn kiểu dữ liệu theo hình thức hiển thị thay vì ý nghĩa và cách sử dụng của giá trị**. Kiểu dữ liệu quyết định miền giá trị hợp lệ, độ chính xác, phép toán, cách so sánh, lưu trữ, index và khả năng bảo đảm tính nhất quán.

Bài học thuộc chương **Lỗi thiết kế thường gặp** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức bảng, kiểu dữ liệu, khóa, ràng buộc, SQL, chỉ mục và vận hành DBMS. Ví dụ kỹ thuật dùng PostgreSQL; tên kiểu và hành vi cụ thể có thể khác giữa các hệ quản trị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn kiểu số nguyên, số thập phân chính xác hoặc số dấu phẩy động theo ý nghĩa dữ liệu.
2. Phân biệt số dùng để tính toán với mã định danh, số điện thoại và mã bưu chính.
3. Chọn kiểu tiền tệ, precision và scale để tránh sai số hoặc tràn số.
4. Phân biệt DATE, TIME, TIMESTAMP và TIMESTAMPTZ.
5. Lưu thời điểm, múi giờ và thời lượng theo đúng ngữ nghĩa.
6. Chọn giữa ENUM, CHECK và bảng danh mục có khóa ngoại.
7. Xử lý NULL, giá trị mặc định và sentinel một cách nhất quán.
8. Nhận diện implicit cast và biểu thức có thể làm truy vấn khó sử dụng index.
9. Lập kế hoạch chuyển đổi kiểu dữ liệu sai mà không làm mất dữ liệu.

## 2. Nguyên tắc chọn kiểu dữ liệu

Trước khi khai báo một cột, hãy trả lời bốn câu hỏi:

- **Ý nghĩa:** giá trị này đại diện cho số lượng, số đo, tiền, thời điểm, thời lượng hay một mã phân loại?
- **Miền giá trị:** giá trị nhỏ nhất/lớn nhất là bao nhiêu? Có số âm, phần thập phân hoặc giá trị chưa biết không?
- **Độ chính xác:** cần kết quả chính xác tuyệt đối theo chữ số thập phân hay chấp nhận sai số gần đúng?
- **Cách sử dụng:** có cộng/trừ, so sánh, sắp xếp, lọc theo khoảng, JOIN, tính thời gian hoặc áp dụng quy tắc nghiệp vụ không?

Một giá trị trông giống số không nhất thiết là số để tính toán. Số điện thoại, mã bưu chính, mã sản phẩm và số tài khoản thường là **chuỗi định danh**: không cộng chúng, có thể có số 0 đầu, dấu cộng hoặc ký tự phân tách.

### 2.1. Bản đồ chọn kiểu nhanh

| Ý nghĩa | Kiểu thường phù hợp | Lưu ý |
|---|---|---|
| Số lượng nhỏ, đếm hàng | INTEGER | Chọn miền đủ rộng |
| Bộ đếm hoặc ID có thể rất lớn | BIGINT | Kiểm tra giới hạn và chiến lược tăng |
| Giá trị thập phân cần chính xác | NUMERIC(p,s) / DECIMAL(p,s) | Chọn precision và scale theo nghiệp vụ |
| Số đo khoa học, cảm biến gần đúng | REAL / DOUBLE PRECISION | Chấp nhận sai số dấu phẩy động |
| Tiền tệ | NUMERIC hoặc số nguyên đơn vị nhỏ nhất | Lưu currency và quy tắc làm tròn |
| Ngày lịch | DATE | Không gắn thời điểm trong ngày |
| Thời điểm xảy ra trên dòng thời gian | TIMESTAMPTZ | Lưu instant; hiển thị theo múi giờ phiên |
| Giờ địa phương trong ngày | TIME hoặc TIMETZ theo ngữ nghĩa | Không thay thế một thời điểm tuyệt đối |
| Khoảng thời gian | INTERVAL hoặc số nguyên đơn vị thời gian | Phân biệt thời lượng với khoảng lịch |
| Trạng thái cố định ít thay đổi | ENUM hoặc CHECK | Phù hợp tập giá trị ổn định |
| Danh mục do quản trị viên thay đổi | Bảng danh mục + foreign key | Có thể thêm mô tả, thứ tự, trạng thái |
| Số điện thoại, mã bưu chính | VARCHAR / TEXT | Không dùng phép toán số học |

Đây là hướng dẫn khởi đầu, không thay thế việc đọc giới hạn và hành vi của DBMS đang dùng.

### 2.2. Luồng quyết định

```mermaid
flowchart TD
    A["Xác định ý nghĩa của giá trị"] --> B{"Có dùng phép toán số học?"}
    B -->|"Có"| C{"Cần thập phân chính xác?"}
    C -->|"Có"| D["NUMERIC / DECIMAL"]
    C -->|"Không"| E["INTEGER / BIGINT hoặc FLOAT phù hợp"]
    B -->|"Không"| F{"Là ngày, giờ hay thời điểm?"}
    F -->|"Có"| G["DATE / TIME / TIMESTAMPTZ"]
    F -->|"Không"| H{"Là tập phân loại có kiểm soát?"}
    H -->|"Có"| I["CHECK / ENUM / Lookup + FK"]
    H -->|"Không"| J["TEXT / VARCHAR phù hợp"]
```

Sơ đồ giúp chọn nhóm kiểu ban đầu. Sau đó vẫn phải xác định miền giá trị, độ chính xác, timezone, ràng buộc và cách truy vấn cụ thể.

## 3. Chọn kiểu số phù hợp

### 3.1. Số nguyên và nguy cơ tràn số

Trong PostgreSQL, các kiểu số nguyên phổ biến:

| Kiểu | Dung lượng | Miền giá trị |
|---|---:|---:|
| SMALLINT | 2 byte | -32.768 đến 32.767 |
| INTEGER / INT | 4 byte | -2.147.483.648 đến 2.147.483.647 |
| BIGINT | 8 byte | -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 |

Chọn kiểu nhỏ nhất vẫn bao phủ được miền giá trị dự kiến và tốc độ tăng trưởng. Không chọn SMALLINT chỉ để tiết kiệm vài byte nếu bộ đếm có thể vượt giới hạn.

Ví dụ sai:

```sql
CREATE TABLE page_views (
    view_count SMALLINT NOT NULL DEFAULT 0
);
```

Nếu bộ đếm vượt 32.767, phép cập nhật sẽ thất bại do tràn số. Với số lượt xem tích lũy lớn, BIGINT thường phù hợp hơn:

```sql
CREATE TABLE page_views (
    page_id BIGINT PRIMARY KEY,
    view_count BIGINT NOT NULL DEFAULT 0
        CHECK (view_count >= 0)
);
```

Ràng buộc CHECK bảo vệ miền giá trị ở DBMS, kể cả khi dữ liệu được ghi từ nhiều ứng dụng. Cần thiết kế thêm cách tăng bộ đếm an toàn khi có nhiều transaction đồng thời.

### 3.2. NUMERIC chính xác và FLOAT gần đúng

Hai nhóm kiểu số thập phân có mục đích khác nhau:

- NUMERIC / DECIMAL: lưu số thập phân với độ chính xác được xác định; phù hợp khi chữ số thập phân là một phần của quy tắc nghiệp vụ.
- REAL / DOUBLE PRECISION: lưu số dấu phẩy động nhị phân; phù hợp với tính toán khoa học, đo lường và các phép toán chấp nhận sai số gần đúng.

Ví dụ, số thập phân 0,1 không có biểu diễn nhị phân hữu hạn chính xác trong floating point. Vì vậy phép cộng nhiều số dấu phẩy động có thể tạo kết quả như 0,30000000000000004 thay vì đúng bằng 0,3.

```sql
SELECT
    0.1::double precision + 0.2::double precision AS approximate_sum,
    0.1::numeric + 0.2::numeric AS exact_decimal_sum;
```

Kết quả minh họa cho thấy kiểu floating point có thể tạo sai số biểu diễn, còn NUMERIC giữ phép tính thập phân chính xác trong phạm vi precision đã chọn.

Không dùng DOUBLE PRECISION cho tiền, số dư hoặc giá trị mà quy tắc nghiệp vụ yêu cầu tổng phải khớp chính xác tới đơn vị nhỏ nhất.

### 3.3. Precision và scale của NUMERIC

Với NUMERIC(p,s):

- p (precision) là tổng số chữ số được phép.
- s (scale) là số chữ số ở bên phải dấu thập phân.
- Số chữ số phần nguyên tối đa là p - s.

Ví dụ:

```sql
CREATE TABLE invoice_lines (
    quantity NUMERIC(12, 3) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    line_total NUMERIC(18, 2) NOT NULL
);
```

NUMERIC(14,2) có tối đa 12 chữ số phần nguyên và 2 chữ số phần thập phân. Giá trị vượt miền phần nguyên sẽ gây lỗi. Giá trị có nhiều chữ số thập phân hơn scale có thể bị làm tròn khi gán; vì vậy phải xác định quy tắc làm tròn nghiệp vụ thay vì để việc ép kiểu quyết định âm thầm.

Một ví dụ về ràng buộc:

```sql
ALTER TABLE invoice_lines
ADD CONSTRAINT invoice_quantity_positive
CHECK (quantity > 0);
```

Precision/scale phải xuất phát từ miền giá trị thật: số lượng có thể cần phần lẻ, đơn giá có thể cần nhiều chữ số hơn tổng dòng, và tổng hóa đơn có thể lớn hơn từng dòng.

### 3.4. Lưu tiền tệ

Hai cách thường dùng:

**Cách A — NUMERIC với quy tắc precision/scale**

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL
);
```

NUMERIC giữ phép tính thập phân chính xác trong miền đã chọn. Cần xác định scale có phù hợp với các loại tiền và nghiệp vụ hay không; không phải mọi currency đều có cùng số chữ số nhỏ nhất.

**Cách B — số nguyên theo đơn vị nhỏ nhất**

```sql
CREATE TABLE payments_minor_units (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency_code CHAR(3) NOT NULL
);
```

Ví dụ, 12.345 đơn vị nhỏ nhất có thể đại diện 123,45 với currency có 2 chữ số nhỏ nhất. Cần tra quy tắc currency để biết số chữ số nhỏ nhất; không giả định mọi loại tiền đều chia thành 100 đơn vị nhỏ.

Không cộng trực tiếp các khoản tiền khác currency. Cần lưu mã tiền, quy tắc quy đổi, tỷ giá và thời điểm áp dụng nếu nghiệp vụ cần chuyển đổi.

### 3.5. Không phải chuỗi số nào cũng là số để tính

Không phù hợp:

```sql
CREATE TABLE contacts (
    phone_number BIGINT,
    postal_code INTEGER
);
```

Ví dụ số điện thoại 0900123456 có thể mất số 0 đầu khi lưu số nguyên. Mã bưu chính có thể có số 0 đầu hoặc ký tự chữ tùy quốc gia.

Phù hợp hơn:

```sql
CREATE TABLE contacts (
    phone_number VARCHAR(32),
    postal_code VARCHAR(16)
);
```

Nếu cần chuẩn hóa số điện thoại quốc tế, hãy xác định định dạng lưu thống nhất, ví dụ dạng E.164, và kiểm tra ở tầng ứng dụng hoặc bằng constraint phù hợp. Không dùng phép cộng/trừ hoặc sắp xếp số học trên mã định danh dạng chuỗi.

## 4. Lưu ngày giờ đúng ngữ nghĩa

Lỗi ngày giờ thường khó phát hiện vì giá trị có thể trông hợp lệ nhưng biểu thị sai thời điểm. Cần phân biệt ngày lịch, giờ địa phương và instant trên dòng thời gian.

### 4.1. DATE

DATE lưu ngày lịch, không chứa giờ hoặc múi giờ.

Ví dụ phù hợp:

- Ngày sinh.
- Ngày phát hành hóa đơn.
- Ngày nghỉ phép.
- Ngày hết hạn được định nghĩa theo lịch.

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    birth_date DATE
);
```

Không lưu ngày sinh dưới dạng timestamp nếu không có ý nghĩa về thời điểm trong ngày. Việc thêm giờ giả như 00:00:00 có thể tạo nhầm lẫn khi chuyển múi giờ.

### 4.2. TIMESTAMP WITHOUT TIME ZONE

Trong PostgreSQL, TIMESTAMP mặc định là TIMESTAMP WITHOUT TIME ZONE. Nó lưu các thành phần ngày/giờ nhưng không lưu thông tin múi giờ và không tự đại diện một instant tuyệt đối.

Có thể phù hợp với:

- Giờ mở cửa hằng ngày.
- Giờ địa phương được nhập như một phần của lịch chưa gắn timezone.
- Thời điểm trên lịch nghiệp vụ khi múi giờ được quản lý riêng.

Không nên dùng kiểu này cho sự kiện toàn cầu cần biết chính xác đã xảy ra lúc nào nếu không có quy tắc timezone đi kèm.

### 4.3. TIMESTAMPTZ

TIMESTAMPTZ là cách viết ngắn của TIMESTAMP WITH TIME ZONE trong PostgreSQL. DBMS chuẩn hóa thời điểm về instant (UTC nội bộ) và hiển thị theo timezone của session.

Phù hợp với:

- Thời điểm tạo đơn hàng.
- Thời điểm thanh toán.
- Log sự kiện.
- Thời điểm nhận request từ hệ thống khác.
- Thời điểm một job thực sự bắt đầu/kết thúc.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

PostgreSQL không lưu nguyên tên timezone đầu vào trong cột TIMESTAMPTZ. Nếu cần biết người dùng đã chọn vùng giờ nào, lưu thêm tên vùng IANA, ví dụ Asia/Ho_Chi_Minh, trong một cột riêng.

### 4.4. TIME và TIMETZ

TIME biểu diễn giờ trong ngày mà không gắn với ngày cụ thể. Ví dụ giờ mở cửa lúc 08:30.

TIME WITH TIME ZONE (thường viết TIMETZ trong PostgreSQL) chứa offset nhưng thiếu ngày để diễn giải đầy đủ quy tắc thay đổi timezone theo mùa ở nhiều vùng. Vì vậy, không nên dùng TIMETZ thay cho một lịch hẹn hoặc thời điểm tuyệt đối.

Với lịch hẹn, thường cần ngày + giờ địa phương + tên vùng timezone, sau đó mới chuyển thành instant khi cần thực thi.

### 4.5. Lưu lịch hẹn trong tương lai

Giả sử người dùng đặt lịch lúc 09:00 ngày 15 tháng 6 theo giờ địa phương. Nếu chỉ lưu TIMESTAMP mà không lưu vùng timezone, khi hệ thống chuyển máy chủ hoặc người dùng di chuyển, không rõ 09:00 thuộc múi giờ nào.

Một mô hình có thể lưu:

```sql
CREATE TABLE appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    local_start TIMESTAMP NOT NULL,
    time_zone_name TEXT NOT NULL,
    starts_at TIMESTAMPTZ
);
```

Ứng dụng dùng local_start cùng time_zone_name để xác định instant starts_at. Cách này cũng giúp xử lý các thay đổi quy tắc timezone trong tương lai theo chính sách sản phẩm. Cần định nghĩa hành vi khi giờ địa phương rơi vào khoảng không tồn tại hoặc bị lặp do quy tắc DST ở vùng có áp dụng.

### 4.6. Lưu thời lượng khác lưu thời điểm

Thời điểm trả lời “khi nào”; thời lượng trả lời “kéo dài bao lâu”.

- Thời điểm: TIMESTAMPTZ.
- Ngày lịch: DATE.
- Giờ trong ngày: TIME.
- Khoảng thời gian: INTERVAL hoặc số nguyên như milliseconds/seconds tùy hợp đồng dữ liệu.

INTERVAL trong PostgreSQL có thể chứa thành phần tháng, ngày và thời gian. Một tháng lịch không có số giây cố định; vì vậy nếu cần thời lượng vật lý chính xác, hãy lưu theo đơn vị cố định như milliseconds hoặc microseconds và xác định giới hạn.

## 5. Tránh lỗi timezone và so sánh ngày giờ

### 5.1. Không lưu instant dưới dạng chuỗi tự do

Không phù hợp:

```sql
CREATE TABLE audit_events (
    occurred_at VARCHAR(40)
);
```

Chuỗi có thể chứa nhiều định dạng khác nhau: 2026-03-04 09:00, 04/03/2026 09:00, 2026-03-04T02:00:00Z. So sánh lexicographic không luôn tương đương so sánh thời gian; dữ liệu không hợp lệ cũng có thể lọt vào.

Phù hợp:

```sql
CREATE TABLE audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

Giao diện API có thể nhận/đưa ngày giờ theo ISO 8601, nhưng tầng lưu trữ vẫn nên dùng kiểu thời gian thực, không phải text tùy ý.

### 5.2. Dùng khoảng thời gian nửa mở

Để lấy sự kiện trong một ngày địa phương, xác định đầu ngày và đầu ngày kế tiếp trong timezone nghiệp vụ, chuyển cả hai thành instant rồi lọc:

```sql
SELECT event_id, occurred_at
FROM audit_events
WHERE occurred_at >= $1
  AND occurred_at < $2;
```

Khoảng [start, end) tránh phải đoán giá trị “cuối ngày” như 23:59:59.999999 và phù hợp với timestamp có độ chính xác khác nhau.

### 5.3. Tránh bọc cột bằng hàm nếu cần dùng index thường

Truy vấn:

```sql
SELECT *
FROM audit_events
WHERE occurred_at::date = DATE '2026-06-15';
```

Phép cast trên cột có thể khiến index B-tree thông thường trên occurred_at không được dùng trực tiếp theo cách mong muốn. Thường nên tính biên đầu/cuối ngày ở phía ứng dụng hoặc truy vấn và dùng điều kiện range:

```sql
SELECT *
FROM audit_events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-15 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-06-16 00:00:00+07';
```

Nếu workload thực sự cần biểu thức ngày theo một timezone cố định, có thể cân nhắc expression index phù hợp; phải bảo đảm ngữ nghĩa timezone và tính bất biến của biểu thức theo yêu cầu PostgreSQL.

### 5.4. Không phụ thuộc định dạng ngày mơ hồ

Chuỗi 03/04/2026 có thể được hiểu là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy quy ước. Dùng định dạng ISO 8601 trong API và dữ liệu trao đổi, ví dụ 2026-04-03, kèm offset hoặc Z khi biểu diễn instant.

Không chuyển đổi ngày giờ qua chuỗi hiển thị theo locale rồi dùng lại làm dữ liệu lưu trữ.

## 6. Lưu giá trị phân loại nhất quán

Các giá trị như trạng thái đơn hàng, loại tài khoản, phương thức giao hàng hoặc cấp độ ưu tiên thường thuộc một tập giá trị có quy tắc. Lưu chúng thành text tự do dễ tạo biến thể chính tả, chữ hoa/chữ thường và nhãn không thống nhất.

### 6.1. CHECK constraint

Với tập giá trị nhỏ, ổn định và ít metadata:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'paid', 'shipped', 'cancelled'))
);
```

CHECK bảo đảm chỉ giá trị được phép mới được ghi. Khi danh sách thay đổi, cần migration để cập nhật constraint và phối hợp triển khai ứng dụng.

### 6.2. ENUM

PostgreSQL hỗ trợ kiểu enum do người dùng định nghĩa:

```sql
CREATE TYPE order_status AS ENUM (
    'pending',
    'paid',
    'shipped',
    'cancelled'
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status order_status NOT NULL DEFAULT 'pending'
);
```

Ưu điểm:

- Tập giá trị hợp lệ được định nghĩa ở schema.
- Lưu trữ gọn và không phải lặp chuỗi dài trong mỗi hàng theo cách của text.
- Truy vấn và so sánh có kiểu rõ ràng.

Đánh đổi:

- Thêm giá trị cần migration.
- Xóa hoặc đổi tên giá trị cũ không đơn giản như sửa dữ liệu text.
- Thứ tự enum có ngữ nghĩa so sánh; không nên dựa vào thứ tự đó nếu nghiệp vụ không định nghĩa thứ tự.
- Enum không phải nơi lưu mô tả, bản dịch, thứ tự hiển thị hay metadata động.

### 6.3. Bảng danh mục và foreign key

Nếu danh mục có thể được quản trị viên thay đổi hoặc cần mô tả, thứ tự, trạng thái hoạt động và bản dịch, dùng bảng riêng:

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code)
);
```

Foreign key bảo đảm status_code tồn tại trong danh mục. Khi muốn ngừng sử dụng một trạng thái, có thể đặt is_active = FALSE thay vì xóa hàng đang được tham chiếu.

### 6.4. Chọn giữa CHECK, ENUM và lookup table

| Cách lưu | Phù hợp khi | Đánh đổi |
|---|---|---|
| TEXT không ràng buộc | Hầu như không nên dùng cho tập giá trị kiểm soát | Dễ sai chính tả và biến thể |
| TEXT + CHECK | Tập nhỏ, ổn định, cần migration đơn giản | Danh sách nằm trong schema |
| ENUM | Tập giá trị ổn định, có ý nghĩa kiểu dữ liệu | Thay đổi giá trị cần quản lý migration |
| Lookup table + FK | Danh mục có metadata hoặc thay đổi theo nghiệp vụ | Thêm JOIN và quản lý dữ liệu danh mục |

Không dùng một enum duy nhất cho mọi trạng thái trong hệ thống. Trạng thái thanh toán, trạng thái giao hàng và trạng thái tài khoản là các miền khác nhau, dù cùng chứa những từ như active hoặc pending.

### 6.5. Trạng thái và quy trình chuyển trạng thái

Ràng buộc tập giá trị chỉ kiểm tra một trạng thái có hợp lệ về mặt danh mục hay không. Nó không tự bảo đảm chuyển trạng thái đúng nghiệp vụ.

Ví dụ đơn hàng có thể cho phép:

- pending → paid.
- pending → cancelled.
- paid → shipped.
- shipped → không được quay lại pending.

Quy tắc chuyển trạng thái cần được thực thi trong transaction hoặc tầng nghiệp vụ có kiểm soát; có thể dùng conditional UPDATE, trigger hoặc bảng transition tùy yêu cầu.

## 7. NULL, giá trị mặc định và sentinel

### 7.1. NULL không phải số 0 hoặc chuỗi rỗng

NULL biểu thị giá trị chưa biết hoặc không có theo ngữ nghĩa của cột. Nó khác:

- Số 0: giá trị số thực sự bằng không.
- Chuỗi rỗng: chuỗi không có ký tự.
- FALSE: giá trị boolean sai.
- Một ngày quy ước như 1900-01-01: một ngày cụ thể.

SQL sử dụng logic ba giá trị: TRUE, FALSE và UNKNOWN. Vì vậy, viết column = NULL không kiểm tra được NULL; phải dùng IS NULL hoặc IS NOT NULL.

```sql
SELECT *
FROM employees
WHERE terminated_at IS NULL;
```

### 7.2. Tránh sentinel giả

Không nên dùng -1 để biểu thị “không biết số lượng”, 0 để biểu thị “chưa có ngày”, hoặc 1900-01-01 để biểu thị “không rõ ngày” nếu các giá trị đó có thể là dữ liệu hợp lệ.

Sentinel có thể làm sai:

- AVG, SUM, MIN, MAX.
- So sánh và lọc theo khoảng.
- Thống kê và báo cáo.
- Ràng buộc miền giá trị.
- Logic ứng dụng và tích hợp.

Dùng NULL nếu ý nghĩa thật sự là chưa có/không biết, hoặc dùng trạng thái riêng nếu cần phân biệt nhiều lý do như unknown, not_applicable, not_collected.

### 7.3. NOT NULL và DEFAULT

NOT NULL bảo đảm cột phải có giá trị. DEFAULT cung cấp giá trị khi INSERT không nêu cột đó; nó không tự thay thế mọi giá trị NULL được truyền tường minh.

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 0
        CHECK (quantity >= 0)
);
```

Chỉ dùng DEFAULT khi giá trị mặc định có ý nghĩa nghiệp vụ rõ ràng. Không tự gán 0, CURRENT_TIMESTAMP hoặc một category mặc định để che giấu việc ứng dụng thiếu dữ liệu.

## 8. Kiểu dữ liệu và hiệu năng truy vấn

Chọn đúng kiểu giúp DBMS so sánh, lưu trữ và lập kế hoạch hiệu quả hơn.

### 8.1. Tránh implicit cast ở phía cột

Giả sử customer_id là BIGINT, nhưng ứng dụng gửi một chuỗi hoặc query chuyển cột sang text:

```sql
SELECT *
FROM customers
WHERE customer_id::text = '12345';
```

Index B-tree thông thường trên customer_id không nhất thiết được dùng cho biểu thức customer_id::text. Hãy truyền parameter đúng kiểu:

```sql
SELECT *
FROM customers
WHERE customer_id = $1;
```

Driver nên bind tham số thành kiểu tương ứng với cột. Không chuyển cột sang text chỉ để so sánh với input dạng chuỗi nếu có thể parse và kiểm tra input trước.

### 8.2. Không lưu ngày giờ dạng text rồi parse trong mọi truy vấn

Nếu lưu created_at thành text, mỗi truy vấn phải chuyển đổi chuỗi và có thể gặp dữ liệu sai định dạng. Việc so sánh chuỗi cũng không đảm bảo đúng thứ tự thời gian nếu định dạng không chuẩn hóa.

Lưu kiểu ngày giờ phù hợp ngay từ đầu để tận dụng so sánh, range scan và index của DBMS.

### 8.3. Độ rộng kiểu dữ liệu ảnh hưởng lưu trữ và index

Kiểu quá rộng hoặc khóa index dài có thể tăng kích thước heap/index, giảm cache efficiency và tăng I/O. Kiểu quá hẹp gây overflow hoặc buộc migration sớm.

Chọn kiểu theo miền giá trị thực tế và dự báo tăng trưởng, không tối ưu vài byte mà bỏ qua giới hạn nghiệp vụ.

### 8.4. Kiểm tra kế hoạch truy vấn

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, occurred_at
FROM audit_events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-15 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-06-16 00:00:00+07';
```

Kiểm tra loại scan, estimated rows, actual rows, buffer và thời gian. EXPLAIN ANALYZE thực thi truy vấn; dùng cẩn thận với câu lệnh ghi và dữ liệu production.

## 9. Các ví dụ thiết kế sai và sửa lại

| Thiết kế sai | Vấn đề | Thiết kế phù hợp hơn |
|---|---|---|
| Tiền lưu FLOAT | Sai số biểu diễn thập phân | NUMERIC hoặc integer minor units |
| Bộ đếm lưu SMALLINT | Tràn khi vượt miền | INTEGER hoặc BIGINT |
| Số điện thoại lưu BIGINT | Mất số 0 đầu, không giữ dấu + | VARCHAR |
| Mã bưu chính lưu INTEGER | Mất số 0 đầu hoặc không hỗ trợ chữ | VARCHAR |
| Ngày sinh lưu TIMESTAMPTZ | Gắn instant không cần thiết | DATE |
| Thời điểm thanh toán lưu TIMESTAMP không timezone | Mơ hồ khi chuyển môi trường/múi giờ | TIMESTAMPTZ |
| Giờ mở cửa lưu TIMESTAMPTZ | Không phải một instant cụ thể | TIME hoặc mô hình lịch theo timezone |
| Thời gian sự kiện lưu VARCHAR | Khó kiểm tra và so sánh theo thời gian | TIMESTAMPTZ |
| Trạng thái lưu text tự do | Sai chính tả, biến thể | CHECK, ENUM hoặc lookup table |
| Không biết ngày lưu 1900-01-01 | Sentinel bị hiểu là ngày thật | NULL hoặc trạng thái riêng |

## 10. Ví dụ schema tổng hợp

Schema sau minh họa cách chọn kiểu theo ý nghĩa dữ liệu trong một hệ thống bán hàng:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    stock_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (stock_quantity >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    order_total NUMERIC(19, 4) NOT NULL CHECK (order_total >= 0),
    currency_code CHAR(3) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    promised_delivery_date DATE
);
```

Các lựa chọn có chủ đích:

- BIGINT cho khóa và bộ đếm có thể tăng lớn.
- VARCHAR cho SKU vì đây là mã, không phải số để tính.
- NUMERIC cho giá trị tiền theo precision/scale đã định nghĩa.
- DATE cho ngày giao dự kiến nếu nghiệp vụ chỉ quan tâm ngày lịch.
- TIMESTAMPTZ cho thời điểm đặt đơn.
- Bảng danh mục và foreign key cho trạng thái có thể cần metadata.
- CHECK và NOT NULL để bảo vệ miền dữ liệu ở DBMS.

Schema thực tế còn cần xác định chính sách currency, scale, rounding, quan hệ customer, order lines, trạng thái chuyển tiếp và index theo workload.

## 11. Chuyển đổi cột đang dùng sai kiểu

Đổi kiểu trực tiếp có thể làm mất dữ liệu hoặc khiến migration khóa bảng lâu. Trước khi thay đổi:

1. Kiểm kê định dạng và giá trị hiện có.
2. Tìm giá trị không parse được, vượt miền hoặc mất precision.
3. Xác định quy tắc chuyển đổi và xử lý dữ liệu lỗi.
4. Ước lượng kích thước bảng, thời gian khóa, WAL và replication lag.
5. Thử migration trên bản sao dữ liệu đại diện.
6. Có backup và kế hoạch rollback/forward.
7. Xác minh kết quả bằng so sánh số hàng, tổng số, min/max và các trường hợp biên.

### 11.1. Kiểm tra dữ liệu trước khi đổi kiểu

Nếu cột đang lưu số tiền dạng text:

```sql
SELECT payment_id, amount_text
FROM legacy_payments
WHERE amount_text !~ '^[0-9]+([.][0-9]+)?$'
LIMIT 100;
```

Đây chỉ là kiểm tra định dạng số dương đơn giản. Nếu dữ liệu cho phép dấu âm, dấu phân cách hoặc locale khác, biểu thức cần được điều chỉnh theo định dạng nguồn.

### 11.2. Tạo cột mới và backfill

Với bảng lớn, có thể triển khai theo nhiều bước:

1. Thêm cột mới với kiểu đích, ban đầu cho phép NULL.
2. Backfill theo batch, chuyển đổi và ghi nhận các hàng lỗi.
3. Đồng bộ ghi mới vào cả cột cũ và cột mới trong giai đoạn chuyển tiếp nếu ứng dụng vẫn đang chạy.
4. So sánh kết quả giữa hai cột.
5. Chuyển ứng dụng đọc sang cột mới.
6. Áp dụng NOT NULL, CHECK và index sau khi dữ liệu đạt yêu cầu.
7. Ngừng ghi cột cũ và xóa nó trong một migration riêng khi đã xác nhận an toàn.

Không dùng CAST một cách mù quáng trên toàn bảng nếu có giá trị lỗi. Có thể dùng NULLIF, CASE hoặc quy trình staging để phân loại dữ liệu, nhưng phải lưu lại các trường hợp không chuyển đổi được để xử lý có chủ đích.

### 11.3. Xác minh sau migration

- Số hàng trước và sau có khớp không?
- Giá trị min/max có thay đổi ngoài dự kiến không?
- Tổng tiền và tổng số lượng có khớp theo quy tắc làm tròn không?
- Timestamp có bị dịch do timezone không?
- Có giá trị phân loại nào bị loại hoặc đổi tên không?
- Index và constraint đã được tạo và được planner sử dụng khi phù hợp chưa?
- Ứng dụng, báo cáo, ETL và API có đọc đúng kiểu mới không?

## 12. Checklist chọn kiểu dữ liệu

Trước khi chốt schema, hãy kiểm tra:

- [ ] Giá trị là số để tính toán hay chỉ là mã định danh?
- [ ] Miền nhỏ nhất/lớn nhất và tốc độ tăng đã được xác định?
- [ ] Cần số thập phân chính xác hay chấp nhận floating-point approximation?
- [ ] Precision/scale có đủ cho cả dữ liệu đầu vào và kết quả tính toán?
- [ ] Tiền tệ có lưu mã currency và quy tắc rounding không?
- [ ] Giá trị là ngày lịch, giờ địa phương, instant hay duration?
- [ ] Timezone được lưu hoặc chuyển đổi theo quy tắc rõ ràng?
- [ ] Giá trị phân loại có tập hợp hợp lệ và quy trình thay đổi?
- [ ] NULL, NOT NULL, DEFAULT và sentinel có ngữ nghĩa rõ ràng?
- [ ] Kiểu parameter của ứng dụng có khớp kiểu cột?
- [ ] Predicate có tránh cast/hàm không cần thiết trên cột được index?
- [ ] Dữ liệu biên, migration và truy vấn đã được kiểm thử?

## 13. Bài tập vận dụng

### Bài 1. Giá trị tiền

Một ứng dụng lưu giá sản phẩm bằng DOUBLE PRECISION. Khi cộng nhiều dòng hóa đơn, tổng có sai số rất nhỏ.

1. Vì sao sai số có thể xuất hiện?
2. Đề xuất kiểu dữ liệu và cách lưu currency.
3. Cần xác định quy tắc nào khi tính thuế và làm tròn?

### Bài 2. Mã định danh

Một hệ thống lưu số điện thoại và mã bưu chính bằng kiểu số nguyên. Một số giá trị mất số 0 đầu.

Giải thích vì sao đây không phải dữ liệu số học và đề xuất kiểu lưu phù hợp.

### Bài 3. Ngày giờ

Một hệ thống lưu thời điểm thanh toán bằng TIMESTAMP WITHOUT TIME ZONE. Máy chủ chạy ở một timezone, người dùng xem ở timezone khác.

Rủi ro là gì? Khi nào nên dùng TIMESTAMPTZ, khi nào cần lưu thêm tên timezone?

### Bài 4. Phân loại trạng thái

Một cột status VARCHAR(30) chứa các giá trị paid, Paid, payed, pending và complete.

Đề xuất cách chuẩn hóa dữ liệu và so sánh CHECK, ENUM với lookup table.

### Bài 5. NULL và sentinel

Một cột delivery_date dùng 1900-01-01 để biểu thị “chưa có ngày giao”.

Vì sao cách này gây lỗi báo cáo? Đề xuất mô hình thể hiện ngày chưa xác định và trường hợp không áp dụng.

### Bài 6. Kiểu dữ liệu và index

Một cột customer_id BIGINT có B-tree index. Truy vấn luôn dùng WHERE customer_id::text = $1.

Giải thích vì sao index hiện tại có thể không được sử dụng hiệu quả và viết lại predicate phù hợp.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Floating point dùng biểu diễn nhị phân gần đúng nên một số phân số thập phân không thể biểu diễn chính xác. Có thể dùng NUMERIC(p,s) với precision/scale phù hợp hoặc số nguyên theo đơn vị nhỏ nhất kèm currency code. Cần xác định scale của từng currency, cách tính thuế, thứ tự làm tròn, làm tròn từng dòng hay tổng hóa đơn và cách xử lý tỷ giá.

**Bài 2.** Số điện thoại và mã bưu chính là định danh, không dùng cộng/trừ. Chúng có thể có số 0 đầu, dấu cộng hoặc chữ. Dùng VARCHAR/TEXT, chuẩn hóa định dạng và xác thực theo quy tắc của quốc gia hoặc hệ thống.

**Bài 3.** Timestamp không timezone không cho biết instant tuyệt đối; khi diễn giải ở timezone khác có thể lệch giờ hoặc mơ hồ. Dùng TIMESTAMPTZ cho thời điểm thanh toán. Nếu cần giữ vùng giờ người dùng chọn hoặc lịch hẹn tương lai theo giờ địa phương, lưu thêm tên timezone IANA và thành phần local date/time theo chính sách.

**Bài 4.** Chuẩn hóa các biến thể về mã canonical, ví dụ paid, pending, completed, sau khi xác minh ý nghĩa từng giá trị. CHECK phù hợp tập nhỏ, ổn định; ENUM tạo kiểu rõ nhưng thay đổi giá trị cần migration; lookup table phù hợp danh mục có metadata hoặc thay đổi bởi quản trị viên.

**Bài 5.** Ngày giả có thể bị tính như ngày giao thật trong MIN/MAX, lọc khoảng và báo cáo. Dùng NULL cho ngày chưa biết nếu đúng ngữ nghĩa; nếu cần phân biệt không áp dụng với chưa xác định, thêm cột trạng thái hoặc reason code riêng.

**Bài 6.** Cast cột thành text làm predicate thành biểu thức trên cột, không khớp trực tiếp với B-tree index của customer_id. Parse input thành BIGINT ở ứng dụng/driver rồi dùng WHERE customer_id = $1; kiểm tra kế hoạch bằng EXPLAIN (ANALYZE, BUFFERS).

</details>

## 14. Tổng kết

- Chọn kiểu theo ý nghĩa, miền giá trị, độ chính xác và cách truy vấn; không chọn chỉ vì giá trị nhìn giống số hoặc ngày.
- Dùng số nguyên cho số đếm và định danh số học có miền rõ; dùng NUMERIC cho số thập phân cần chính xác; dùng floating point cho phép đo gần đúng.
- Tiền cần precision/scale, currency code và quy tắc rounding được xác định; không dùng FLOAT cho số dư cần chính xác.
- Số điện thoại và mã bưu chính là chuỗi định danh, thường nên lưu bằng VARCHAR.
- Dùng DATE cho ngày lịch, TIME cho giờ trong ngày, TIMESTAMPTZ cho instant và INTERVAL/đơn vị cố định cho thời lượng.
- Lưu timezone theo ngữ nghĩa: TIMESTAMPTZ giữ instant, còn tên vùng timezone cần cột riêng khi nghiệp vụ cần.
- Dùng CHECK, ENUM hoặc lookup table để giới hạn giá trị phân loại; chọn theo độ ổn định và nhu cầu metadata.
- Phân biệt NULL với 0, chuỗi rỗng và sentinel; dùng NOT NULL/DEFAULT theo quy tắc nghiệp vụ.
- Tránh ép kiểu cột không cần thiết trong predicate; truyền parameter đúng kiểu để planner có thể sử dụng index phù hợp.
- Khi sửa schema, kiểm kê, backfill, đối soát và kiểm thử dữ liệu trước khi loại bỏ cột cũ.

Một schema tốt giúp DBMS từ chối dữ liệu sai ngay tại ranh giới lưu trữ. Trước khi tạo cột, hãy xác định rõ **giá trị này thực sự đại diện cho điều gì và những phép toán nào phải đúng**; câu trả lời đó mới quyết định kiểu dữ liệu phù hợp.
