# Giá trị Boolean và tập giá trị phân loại

Trong hệ thống hỗ trợ khách hàng, một yêu cầu có thể được đánh dấu **khẩn cấp hay không khẩn cấp**, thuộc **nhóm thanh toán, kỹ thuật hoặc tài khoản**, và ở trạng thái **mới tạo, đang xử lý hoặc đã giải quyết**. Ba thông tin này đều dùng để phân loại yêu cầu, nhưng chúng **không nên được thiết kế bằng cùng một kiểu dữ liệu**:

- `is_urgent` trả lời một câu hỏi có hai giá trị logic: **đúng** hoặc **sai** — phù hợp với kiểu **Boolean**.
- `category` chỉ nhận **một giá trị trong tập nhãn được phép**, chẳng hạn `billing`, `technical`, `account`.
- `status` biểu diễn **một trạng thái trong vòng đời xử lý**; số lượng trạng thái có thể lớn hơn hai và có quy tắc chuyển trạng thái.

Bài học thuộc chương **Kiểu dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Việc chọn kiểu phù hợp giúp lược đồ phản ánh đúng nghiệp vụ, hỗ trợ SQL cơ bản, kiểm soát `NULL`, đặt ràng buộc toàn vẹn và viết truy vấn chính xác. Những lựa chọn này cũng ảnh hưởng tới chỉ mục, giao dịch, cập nhật đồng thời và cách kết nối dữ liệu ứng dụng với các hệ lưu trữ hoặc kho phân tích.

## 1. Phân biệt Boolean với dữ liệu phân loại

| Khái niệm | Nội dung biểu diễn | Ví dụ | Điều cần chú ý |
| --- | --- | --- | --- |
| **Boolean (logic)** | Giá trị đúng/sai cho một mệnh đề. | `is_urgent = TRUE` | Trong SQL, cột Boolean cho phép `NULL` có thể tạo ra trạng thái “chưa biết/chưa có giá trị”; đây không phải một giá trị Boolean mới. |
| **Phân loại nhị phân (binary category)** | Một trong đúng hai nhãn nghiệp vụ. | `delivery_method ∈ {pickup, shipping}` | Có hai nhãn chưa chắc nên dùng Boolean; tên hai lựa chọn có thể rõ nghĩa hơn dưới dạng mã. |
| **Phân loại danh nghĩa (nominal)** | Một nhãn trong nhiều nhãn, không có thứ bậc tự nhiên. | `category ∈ {billing, technical, account}` | Không nên suy ra phép lớn hơn/nhỏ hơn giữa các nhãn. |
| **Phân loại thứ bậc (ordinal)** | Một mức trong các mức có thứ tự nghiệp vụ. | `priority ∈ {low, normal, high}` | Cần xác định thứ tự bằng quy tắc rõ ràng, không dựa vào thứ tự chữ cái. |
| **Nhiều nhãn (multi-label)** | Một đối tượng có thể thuộc nhiều loại cùng lúc. | Vé hỗ trợ có cả nhãn `refund` và `vip`. | Một cột chỉ chứa một mã loại thường không đủ; nên cân nhắc bảng liên kết hoặc cấu trúc phù hợp. |

Một **tập giá trị hợp lệ (domain)** quy định các giá trị mà một thuộc tính được phép nhận. Ví dụ, domain của `status` có thể là `{'new', 'in_progress', 'resolved'}`; domain của một Boolean không cho `NULL` là `{TRUE, FALSE}`.

**Câu hỏi thiết kế đầu tiên:** thuộc tính diễn đạt một mệnh đề đúng/sai, một lựa chọn trong tập nhãn, một mức có thứ tự, hay nhiều lựa chọn đồng thời?

## 2. Boolean: biểu diễn một mệnh đề đúng hoặc sai

Boolean phù hợp khi tên thuộc tính có thể diễn đạt bằng câu hỏi **có/không** mà mỗi giá trị mang ý nghĩa nhất quán:

| Thuộc tính | `TRUE` có nghĩa | `FALSE` có nghĩa |
| --- | --- | --- |
| `is_urgent` | Cần ưu tiên xử lý. | Không được đánh dấu khẩn cấp. |
| `email_opt_in` | Người dùng đã đồng ý nhận email theo quy tắc xác định. | Người dùng không đồng ý hoặc đã từ chối theo định nghĩa nghiệp vụ. |
| `is_active` | Tài khoản đang được phép hoạt động. | Tài khoản hiện không được phép hoạt động. |
| `requires_review` | Phải qua bước kiểm duyệt. | Không cần bước kiểm duyệt. |

Tên cột nên thể hiện rõ **mệnh đề** được xác nhận. Những tên như `flag`, `type`, `value` làm giảm khả năng đọc hiểu và có thể che giấu việc phải bổ sung trạng thái thứ ba trong tương lai.

Ví dụ SQL minh họa với DBMS hỗ trợ kiểu `BOOLEAN`:

```sql
CREATE TABLE customer_preferences (
    customer_id BIGINT PRIMARY KEY,
    email_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO customer_preferences (customer_id, email_opt_in)
VALUES
    (42, TRUE),
    (77, FALSE);

SELECT customer_id
FROM customer_preferences
WHERE email_opt_in = TRUE;
```

Kết quả là khách hàng `42`. Khai báo `DEFAULT FALSE` giúp tạo giá trị mặc định **khi câu lệnh chèn bỏ qua cột**; nó không tự động chứng minh rằng `FALSE` là lựa chọn nghiệp vụ đúng trong mọi tình huống. Ví dụ, với việc đồng ý nhận thông báo tiếp thị, còn cần cách thu thập và ghi nhận sự đồng ý đúng theo yêu cầu của ứng dụng.

### 2.1. Boolean có phải số 0 và 1 không?

Về mặt ngữ nghĩa, **Boolean là giá trị logic**, không phải một phép đo số. Một số hệ quản trị lưu hoặc biểu diễn `TRUE`/`FALSE` bằng `1`/`0`, nhưng không nên suy ra mọi DBMS cho phép dùng tùy ý các biểu thức như `is_urgent = 1` thay cho `is_urgent = TRUE`.

Một số khác biệt thường gặp:

- **PostgreSQL:** có kiểu `boolean` và literal `TRUE`, `FALSE`, `NULL`.
- **MySQL:** `BOOLEAN`/`BOOL` là tên tương đương `TINYINT(1)`; kiểu này không tự loại trừ mọi giá trị nguyên khác `0`, `1`. Cần thêm quy tắc kiểm tra nếu yêu cầu miền nghiêm ngặt.
- **SQL Server:** thường dùng kiểu `bit`, cho phép `0`, `1` và `NULL`.
- **SQLite:** không có lớp lưu trữ Boolean riêng; `TRUE` và `FALSE` được biểu diễn tương ứng bằng giá trị số nguyên `1` và `0`.

Vì vậy, **quyết định logic là chung**, nhưng **DDL, kiểu cột, cách chuyển đổi và ràng buộc** cần kiểm chứng trên DBMS cụ thể. Các ví dụ `BOOLEAN` trong bài minh họa ngữ nghĩa SQL theo hệ có kiểu Boolean thực sự, điển hình là PostgreSQL.

### 2.2. Boolean chỉ hợp lý khi thực sự có hai trạng thái nghiệp vụ

Một đơn hàng thường có thể ở trạng thái `draft`, `pending_payment`, `paid`, `shipped`, `cancelled` hoặc `refunded`. Dùng các cờ `is_paid`, `is_shipped`, `is_cancelled` dễ tạo những tổ hợp mâu thuẫn, ví dụ “đã gửi và đồng thời bị hủy trước khi thanh toán”, nếu nghiệp vụ không cho phép.

Nếu đối tượng ở **đúng một trong nhiều trạng thái loại trừ nhau**, một cột `status` có tập mã hợp lệ thường rõ ràng hơn. Tuy nhiên, một số đặc tính có thể **độc lập** với trạng thái: đơn đã thanh toán vẫn có thể mang cờ `requires_manual_review`. Cách thiết kế phải bắt đầu từ **quy tắc nghiệp vụ**, không phải số lượng cột càng ít càng tốt.

## 3. NULL trong cột Boolean và logic ba giá trị của SQL

Đây là phần dễ gây lỗi nhất khi dùng Boolean trong SQL.

Một cột `BOOLEAN NOT NULL` có miền logic chỉ gồm `TRUE` và `FALSE`. Khi cột **cho phép `NULL`**, dữ liệu có thể ở một trong ba tình huống:

| Giá trị cột | Diễn giải có thể có |
| --- | --- |
| `TRUE` | Mệnh đề đã được xác nhận đúng. |
| `FALSE` | Mệnh đề đã được xác nhận sai. |
| `NULL` | Chưa có giá trị xác định, chưa đánh giá, thiếu dữ liệu hoặc không áp dụng — cần định nghĩa theo nghiệp vụ. |

**`NULL` không phải một Boolean thứ ba giống `TRUE`/`FALSE`.** Trong SQL, khi so sánh với `NULL`, kết quả có thể là giá trị chân lý **UNKNOWN (không xác định)**. Điều này tạo nên **logic ba giá trị** của SQL: `TRUE`, `FALSE` và `UNKNOWN`.

Ví dụ: một hệ thống chỉ chấm bài kiểm tra danh tính sau khi có đủ tài liệu. Thuộc tính `verification_passed` có thể được định nghĩa:

- `TRUE`: đã kiểm tra và đạt.
- `FALSE`: đã kiểm tra và không đạt.
- `NULL`: chưa có kết quả kiểm tra.

Nếu nghiệp vụ còn cần phân biệt “chưa bắt đầu”, “đang kiểm tra”, “hủy kiểm tra” và “không áp dụng”, một cột Boolean nullable **không đủ giàu ngữ nghĩa**; nên tạo cột trạng thái phân loại rõ ràng.

### 3.1. Bảng chân trị của NOT, AND, OR

**Phủ định `NOT`:**

| `p` | `NOT p` |
| --- | --- |
| `TRUE` | `FALSE` |
| `FALSE` | `TRUE` |
| `UNKNOWN` | `UNKNOWN` |

**Kết hợp `AND`:**

| `p` | `q = TRUE` | `q = FALSE` | `q = UNKNOWN` |
| --- | --- | --- | --- |
| `p = TRUE` | TRUE | FALSE | UNKNOWN |
| `p = FALSE` | FALSE | FALSE | FALSE |
| `p = UNKNOWN` | UNKNOWN | FALSE | UNKNOWN |

**Kết hợp `OR`:**

| `p` | `q = TRUE` | `q = FALSE` | `q = UNKNOWN` |
| --- | --- | --- | --- |
| `p = TRUE` | TRUE | TRUE | TRUE |
| `p = FALSE` | TRUE | FALSE | UNKNOWN |
| `p = UNKNOWN` | TRUE | UNKNOWN | UNKNOWN |

Ví dụ, khi một điều kiện đã là `FALSE`, `FALSE AND UNKNOWN` vẫn là `FALSE`. Khi một điều kiện đã là `TRUE`, `TRUE OR UNKNOWN` vẫn là `TRUE`. Không thể tùy tiện thay `UNKNOWN` bằng `FALSE` trong tất cả biểu thức vì sẽ thay đổi kết quả.

### 3.2. WHERE chỉ giữ hàng có điều kiện là TRUE

Nếu truy vấn:

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE;
```

thì những hàng có `verification_passed = NULL` **không xuất hiện**. Biểu thức `NULL = FALSE` cho kết quả `UNKNOWN`, và `WHERE` loại cả hàng có điều kiện là `FALSE` lẫn `UNKNOWN`.

Để tìm hàng **chưa có kết quả xác minh**, dùng:

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed IS NULL;
```

Để tìm tất cả những hàng **chưa có kết quả đạt**, với yêu cầu nghiệp vụ chấp nhận gộp “không đạt” và “chưa kiểm tra”:

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE
   OR verification_passed IS NULL;
```

Cần phân biệt rõ hai nhóm trong hiển thị và báo cáo nếu chúng có hành động xử lý khác nhau.

### 3.3. Không so sánh NULL bằng dấu =

Hai biểu thức:

```sql
verification_passed = NULL
verification_passed <> NULL
```

đều **không** cho kết quả Boolean đúng/sai thông thường trong logic SQL chuẩn khi toán hạng là `NULL`. Muốn kiểm tra:

```sql
verification_passed IS NULL
verification_passed IS NOT NULL
```

Trong một số DBMS có thêm cú pháp so sánh an toàn khi có `NULL`, nhưng cần phân biệt với phép `=` thông thường.

### 3.4. CHECK có thể cho UNKNOWN đi qua

Ràng buộc:

```sql
CHECK (verification_passed IN (TRUE, FALSE))
```

**chưa bắt buộc giá trị khác `NULL`** trong nhiều hệ SQL chuẩn: điều kiện `CHECK` không vi phạm khi biểu thức trả `UNKNOWN`. Nếu dữ liệu bắt buộc chỉ có hai trạng thái, hãy khai báo rõ:

```sql
verification_passed BOOLEAN NOT NULL
```

Nếu “chưa được đánh giá” là trường hợp hợp lệ, giữ `NULL` nhưng phải quy định chính xác ý nghĩa và cách truy vấn nó.

## 4. Tập giá trị phân loại: biểu diễn các nhãn hợp lệ

Một **thuộc tính phân loại** chọn một hoặc nhiều nhãn từ một tập giá trị có định nghĩa. Khác với văn bản tự do, các nhãn này phải có **bộ mã ổn định**, ví dụ:

```text
category = {billing, technical, account}
status   = {new, in_progress, resolved}
priority = {low, normal, high}
```

Ở đây:

- `category` là loại danh nghĩa: không có chuyện `billing` lớn hơn `technical`.
- `status` là trạng thái trong quy trình: có thể có **quy tắc chuyển trạng thái**, chứ không đơn thuần là thứ bậc tuyến tính.
- `priority` có thứ bậc nghiệp vụ: `high` cao hơn `normal`, `normal` cao hơn `low`.

**Không nên dùng thứ tự từ điển của mã để thay thế thứ tự nghiệp vụ.** Với `ORDER BY priority ASC`, kết quả sẽ phụ thuộc cách so sánh chuỗi, ví dụ `high` có thể đứng trước `low`, nhưng đó không phải “ưu tiên thấp trước”.

Muốn thứ tự nghiệp vụ rõ ràng, có thể dùng:

```sql
SELECT ticket_id, priority
FROM service_tickets
ORDER BY CASE priority
    WHEN 'low' THEN 1
    WHEN 'normal' THEN 2
    WHEN 'high' THEN 3
    ELSE 99
END ASC, ticket_id ASC;
```

Đây là truy vấn minh họa khi bảng có cột `priority`; ví dụ lược đồ đầy đủ ở phần sau chưa khai báo cột này. Khi danh mục được quản lý tập trung, có thể lưu thêm `sort_order` trong bảng danh mục để dùng lại ở nhiều truy vấn.

### 4.1. Mã nội bộ nên tách khỏi tên hiển thị

Lưu mã `in_progress` trong dữ liệu rồi hiển thị nhãn “Đang xử lý” trong giao diện có nhiều lợi ích:

- Đổi nhãn hiển thị không buộc sửa mọi bản ghi lịch sử.
- Có thể dịch sang nhiều ngôn ngữ mà không thay mã lưu.
- Hạn chế những biến thể chính tả như `In Progress`, `inprogress`, `đang xử lý`, `Dang xu ly`.
- Có thể nhất quán hơn khi nối dữ liệu giữa ứng dụng và kho phân tích.

Mã vẫn cần **hợp đồng ổn định và quản lý phiên bản**. Đổi ý nghĩa của một mã đã được dùng có thể làm diễn giải sai dữ liệu cũ, dù tên mã không đổi.

### 4.2. Một nhãn hay nhiều nhãn?

Nếu mỗi yêu cầu hỗ trợ chỉ thuộc **một nhóm chính**, cột `category_code` có thể phù hợp. Nhưng nếu một yêu cầu có nhiều nhãn như `vip`, `refund` và `security_review`, việc lưu `'vip,refund,security_review'` trong một cột chuỗi tạo khó khăn cho:

- Kiểm tra nhãn hợp lệ, phát hiện trùng nhãn hoặc dấu phân cách sai.
- Tìm chính xác một nhãn mà không khớp nhầm một phần chuỗi.
- Thêm/xóa một nhãn riêng hoặc nối với metadata của nhãn.

Với mô hình quan hệ, một bảng liên kết nhiều-nhiều thường rõ hơn:

```sql
CREATE TABLE ticket_tags (
    ticket_id BIGINT NOT NULL,
    tag_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (ticket_id, tag_code)
);
```

Đây chỉ là khung minh họa **cách lưu cặp (vé, nhãn)**, chưa có khóa ngoại vì chưa khai báo các bảng tương ứng trong đoạn mã này. Trong hệ thống thật, cần bảng danh mục nhãn và khóa ngoại liên kết đúng lược đồ.

## 5. Các cách ràng buộc tập giá trị trong cơ sở dữ liệu

Trong một DBMS quan hệ, ba hướng thường gặp là **`CHECK`**, **kiểu liệt kê/`ENUM`** và **bảng danh mục kèm khóa ngoại**.

| Cách biểu diễn | Cách hoạt động | Điểm mạnh | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| `VARCHAR` + `CHECK (... IN (...))` | Cột chuỗi được kiểm tra có thuộc tập mã cố định không. | Tường minh trong DDL, phù hợp tập giá trị nhỏ và ít đổi. | Thêm/bỏ giá trị cần thay ràng buộc và triển khai schema migration. |
| `ENUM` riêng của DBMS | Kiểu dữ liệu định nghĩa sẵn các giá trị được chấp nhận. | Gọn, thể hiện miền giá trị ở cấp kiểu. | Cú pháp, cách thêm giá trị, thứ tự so sánh và khả năng chuyển DBMS khác nhau. |
| **Bảng danh mục + `FOREIGN KEY`** | Mỗi mã hợp lệ có một hàng; bảng nghiệp vụ tham chiếu đến mã đó. | Dễ gắn nhãn hiển thị, thứ tự, trạng thái đang hoạt động và thông tin khác. | Thêm bảng, quan hệ và quy trình quản lý dữ liệu; việc tham chiếu tồn tại không tự hạn chế mọi chuyển trạng thái. |

Không có một cách phù hợp với mọi trường hợp. Khi danh sách chỉ có ba mã ổn định, `CHECK` có thể đủ. Khi nhóm nghiệp vụ cần quản lý danh mục qua giao diện, nhiều ngôn ngữ hoặc metadata bổ sung, **bảng danh mục** thường hữu ích.

### 5.1. Dùng CHECK cho danh mục nhỏ

Ví dụ:

```sql
CREATE TABLE support_ticket_categories_demo (
    ticket_id BIGINT PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL
        CHECK (category_code IN ('billing', 'technical', 'account'))
);
```

DBMS từ chối giá trị không thuộc tập cho phép **khi ràng buộc được hỗ trợ và thực thi**. Cần kiểm tra phiên bản/cấu hình hệ quản trị: không nên suy diễn rằng mọi phiên bản DBMS đều thực thi `CHECK` giống nhau.

`NOT NULL` cần được viết riêng nếu không được phép thiếu danh mục.

### 5.2. Bảng danh mục và khóa ngoại

Giả sử danh sách nhóm hỗ trợ có thể tăng theo nhu cầu:

```sql
CREATE TABLE support_categories (
    category_code VARCHAR(20) PRIMARY KEY,
    label_vi VARCHAR(80) NOT NULL,
    is_selectable BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO support_categories (category_code, label_vi, is_selectable)
VALUES
    ('billing', 'Thanh toán', TRUE),
    ('technical', 'Kỹ thuật', TRUE),
    ('account', 'Tài khoản', TRUE);

CREATE TABLE support_tickets_by_category (
    ticket_id BIGINT PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL,
    FOREIGN KEY (category_code)
        REFERENCES support_categories (category_code)
);
```

Khóa ngoại ngăn lưu một `category_code` không có trong bảng `support_categories`. Tuy nhiên, `is_selectable = FALSE` chỉ là metadata: **khóa ngoại không tự ngăn việc gán một danh mục đã ngừng cho phép chọn**. Ứng dụng hoặc cơ chế kiểm tra bổ sung phải áp dụng quy tắc “không dùng danh mục ngừng hoạt động cho yêu cầu mới”.

Khi ngừng dùng một mã, xóa luôn hàng danh mục có thể gây lỗi khóa ngoại với các bản ghi cũ. Thông thường cần quy định cách giữ lại mã lịch sử, ngừng cho chọn hoặc di trú dữ liệu có kiểm soát.

### 5.3. Khi nào cân nhắc ENUM?

Một số DBMS cung cấp kiểu `ENUM` trực tiếp; chẳng hạn PostgreSQL có thể khai báo một kiểu với tập nhãn và dùng nó cho nhiều cột. Nhưng `ENUM` ở các DBMS **khác nhau về chi tiết triển khai**, nên ví dụ sau chỉ mang tính *mã giả thiết kế*:

```text
DEFINE ENUM ticket_status = {new, in_progress, resolved}
status ticket_status NOT NULL
```

Không sao chép đoạn trên thành câu SQL chạy ngay. Trước khi chọn `ENUM`, hãy tìm hiểu cách thêm/xóa/đổi tên giá trị, cách sắp xếp, migration, công cụ ORM và nhu cầu chuyển hệ quản trị.

## 6. Ví dụ đầy đủ: thiết kế bảng yêu cầu hỗ trợ

Giả sử nghiệp vụ yêu cầu:

- Mỗi vé hỗ trợ có mã duy nhất và thời gian tạo.
- Có cờ `is_urgent`: **bắt buộc đúng hoặc sai**; mặc định không khẩn cấp.
- Có kết quả `verification_passed`: `TRUE` là đã kiểm tra và đạt, `FALSE` là đã kiểm tra và không đạt, `NULL` là chưa có kết quả.
- Có `category_code` chỉ một trong ba mã `billing`, `technical`, `account`.
- Có `status` chỉ một trong `new`, `in_progress`, `resolved`.
- Vé ở trạng thái `resolved` phải có `resolved_at`.

Đây là một lược đồ **minh họa theo SQL tương thích PostgreSQL**:

```sql
CREATE TABLE service_tickets (
    ticket_id BIGINT PRIMARY KEY,
    is_urgent BOOLEAN NOT NULL DEFAULT FALSE,
    verification_passed BOOLEAN,
    category_code VARCHAR(20) NOT NULL
        CHECK (category_code IN ('billing', 'technical', 'account')),
    status VARCHAR(20) NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'in_progress', 'resolved')),
    created_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)
);
```

Thêm dữ liệu minh họa:

```sql
INSERT INTO service_tickets
    (ticket_id, is_urgent, verification_passed,
     category_code, status, created_at, resolved_at)
VALUES
    (1001, TRUE,  NULL,  'billing',   'new',
     '2026-12-10 09:00:00', NULL),
    (1002, FALSE, TRUE,  'technical', 'in_progress',
     '2026-12-11 11:00:00', NULL),
    (1003, TRUE,  FALSE, 'account',   'resolved',
     '2026-12-12 08:00:00', '2026-12-12 10:00:00'),
    (1004, FALSE, NULL,  'billing',   'new',
     '2026-12-13 14:00:00', NULL);
```

Nhìn vào dữ liệu:

| ticket_id | is_urgent | verification_passed | category_code | status |
| ---: | --- | --- | --- | --- |
| 1001 | TRUE | NULL | billing | new |
| 1002 | FALSE | TRUE | technical | in_progress |
| 1003 | TRUE | FALSE | account | resolved |
| 1004 | FALSE | NULL | billing | new |

Trong ví dụ, `ticket_id` là **khóa chính**. Các ràng buộc `NOT NULL`, `CHECK` bảo vệ miền giá trị ngay tại DBMS. Tuy nhiên, chúng **không** tự bảo đảm mọi quy tắc nghiệp vụ, ví dụ “chỉ được chuyển `new → in_progress → resolved`”; để kiểm soát **thứ tự chuyển trạng thái**, ứng dụng phải kiểm tra có phối hợp với giao dịch hoặc bổ sung cơ chế ở DBMS nếu cần.

### 6.1. Truy vấn theo Boolean

Tìm các vé khẩn cấp:

```sql
SELECT ticket_id, category_code, status
FROM service_tickets
WHERE is_urgent = TRUE
ORDER BY ticket_id;
```

Kết quả là `1001` và `1003`.

Tìm những vé vừa khẩn cấp **vừa đã xác minh đạt**:

```sql
SELECT ticket_id
FROM service_tickets
WHERE is_urgent = TRUE
  AND verification_passed = TRUE;
```

Không có hàng nào. Vé 1001 chưa có kết quả xác minh (`NULL`), còn vé 1003 đã xác minh **không đạt** (`FALSE`). Không được tự biến `NULL` của 1001 thành `TRUE`.

### 6.2. Phân biệt ba nhóm của Boolean nullable

```sql
SELECT
    ticket_id,
    CASE
        WHEN verification_passed = TRUE  THEN 'Đạt'
        WHEN verification_passed = FALSE THEN 'Không đạt'
        ELSE 'Chưa có kết quả'
    END AS verification_result
FROM service_tickets
ORDER BY ticket_id;
```

Kết quả:

| ticket_id | verification_result |
| ---: | --- |
| 1001 | Chưa có kết quả |
| 1002 | Đạt |
| 1003 | Không đạt |
| 1004 | Chưa có kết quả |

Trong biểu thức `CASE` dạng điều kiện, nhánh `WHEN` chỉ được chọn khi điều kiện là `TRUE`. Với `NULL`, hai so sánh đầu đều là `UNKNOWN` nên rơi vào `ELSE`.

### 6.3. Truy vấn theo tập giá trị phân loại

Đếm yêu cầu theo nhóm:

```sql
SELECT category_code, COUNT(*) AS ticket_count
FROM service_tickets
GROUP BY category_code
ORDER BY category_code;
```

Kết quả:

| category_code | ticket_count |
| --- | ---: |
| account | 1 |
| billing | 2 |
| technical | 1 |

Tìm các vé thuộc những nhóm được phép:

```sql
SELECT ticket_id, category_code, status
FROM service_tickets
WHERE category_code IN ('billing', 'account')
  AND status <> 'resolved'
ORDER BY ticket_id;
```

Kết quả chỉ có vé `1001` và `1004` vì vé `1003` đã `resolved`.

### 6.4. Định nghĩa ý nghĩa của DEFAULT, NOT NULL, CHECK

| Khai báo | Bảo vệ điều gì? | Không bảo vệ điều gì? |
| --- | --- | --- |
| `DEFAULT FALSE` | Cung cấp giá trị mặc định khi bỏ qua cột lúc chèn. | Không tự thay thế mọi giá trị `NULL` do người dùng cố tình truyền nếu cột cho phép `NULL`. |
| `NOT NULL` | Ngăn không có giá trị trong cột. | Không bảo đảm giá trị phù hợp quy tắc nghiệp vụ nếu chưa có ràng buộc khác. |
| `CHECK (status IN (...))` | Ngăn mã trạng thái ngoài tập khi biểu thức được đánh giá là `FALSE`. | Không định nghĩa mọi chuyển trạng thái hợp lệ giữa các lần cập nhật. |
| `CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)` | Ngăn trạng thái `resolved` mà thiếu thời điểm giải quyết. | Không buộc thời điểm giải quyết nằm sau thời điểm tạo; chưa cấm vé khác `resolved` chứa `resolved_at`. |

Trong lược đồ ở trên, `status` là `NOT NULL` nên điều kiện `CHECK` liên quan luôn có thể đánh giá rõ trạng thái; trong những ràng buộc phức tạp hơn, phải xét cách `NULL` khiến `CHECK` đánh giá thành `UNKNOWN`.

## 7. Khi nào một cột phân loại là chưa đủ?

Một cột `status` thể hiện **trạng thái hiện tại**, nhưng có thể không trả lời được câu hỏi “vé đã đi qua các trạng thái nào và mất bao lâu ở mỗi giai đoạn?”.

Nếu nghiệp vụ cần lịch sử, hãy cân nhắc một bảng sự kiện:

```sql
CREATE TABLE ticket_status_history (
    ticket_id BIGINT NOT NULL,
    changed_at TIMESTAMP NOT NULL,
    new_status VARCHAR(20) NOT NULL
        CHECK (new_status IN ('new', 'in_progress', 'resolved')),
    FOREIGN KEY (ticket_id) REFERENCES service_tickets(ticket_id)
);
```

Đây là **khung minh họa**, chưa có khóa chính cho lịch sử và chưa giải quyết tình huống hai thay đổi ở cùng thời điểm. Trong thiết kế thật cần định danh sự kiện hoặc số thứ tự, quy tắc chuyển trạng thái, xử lý đồng thời và cách đảm bảo bản ghi lịch sử nhất quán với trạng thái hiện tại.

Đối với tập giá trị phân loại:

- **Một lựa chọn trong nhiều loại:** một cột mã với ràng buộc có thể đủ.
- **Nhiều lựa chọn đồng thời:** bảng liên kết hoặc cấu trúc đa trị phù hợp.
- **Nhiều bước trạng thái theo thời gian:** lưu lịch sử thay đổi nếu cần kiểm tra hoặc phân tích.
- **Thêm nhãn hiển thị, thứ tự, ngừng cho chọn:** bảng danh mục thường có lợi.

## 8. Chất lượng dữ liệu, chỉ mục và thay đổi danh mục

### 8.1. Chuẩn hóa dữ liệu trước khi lưu

Từ một biểu mẫu hoặc API, cùng một trạng thái có thể được gửi thành `"In Progress"`, `"IN_PROGRESS"` hoặc `"đang xử lý"`. Tầng ứng dụng nên chuyển về **mã chuẩn** như `in_progress` trước khi lưu, đồng thời dựa vào ràng buộc DBMS làm lớp bảo vệ cuối cùng.

Chú ý: việc so sánh chuỗi có phân biệt chữ hoa/chữ thường hay không phụ thuộc **collation**, DBMS và cấu hình. Chỉ dùng `CHECK` trên chuỗi chưa đủ để suy ra mọi hệ sẽ xử lý các biến thể viết hoa giống nhau.

### 8.2. Chỉ mục trên Boolean hoặc giá trị ít phân biệt

Boolean chỉ có hai giá trị nên **độ chọn lọc** của riêng cột thường thấp khi dữ liệu phân bố tương đối đều. Tạo chỉ mục riêng cho `is_urgent` không mặc nhiên giúp mọi truy vấn nhanh hơn; lợi ích phụ thuộc kích thước bảng, phân bố giá trị, tỷ lệ được lọc và kế hoạch thực thi.

Một truy vấn thường xuyên:

```sql
SELECT ticket_id, created_at
FROM service_tickets
WHERE status = 'new'
ORDER BY created_at DESC, ticket_id DESC;
```

Có thể cân nhắc một chỉ mục phù hợp với mẫu lọc và sắp xếp:

```sql
CREATE INDEX idx_tickets_status_created
ON service_tickets(status, created_at DESC, ticket_id DESC);
```

Đây chỉ là ví dụ để **đánh giá hiệu năng**, chưa phải khuyến nghị tạo chỉ mục mặc định cho mọi ứng dụng. Cần đo bằng dữ liệu thực tế và công cụ xem kế hoạch thực thi; chỉ mục làm tăng dung lượng và chi phí ghi. Một số DBMS hỗ trợ **partial/filtered index** để tối ưu riêng các giá trị thường được tìm, nhưng cú pháp và điều kiện sử dụng khác nhau.

### 8.3. Thay đổi tập phân loại cần kế hoạch

Giả sử nhóm hỗ trợ bổ sung trạng thái `waiting_for_customer`. Trước khi triển khai, cần xác định:

1. Ý nghĩa mới và những chuyển trạng thái hợp lệ.
2. Giá trị nào được lưu ở dữ liệu cũ, có cần chuyển đổi không.
3. Cần sửa `CHECK`, `ENUM` hay bảng danh mục nào.
4. Ứng dụng, API, báo cáo, dashboard, công việc đồng bộ và kho dữ liệu có nhận biết mã mới không.
5. Trình tự triển khai các thay đổi để phiên bản cũ và mới có thể hoạt động an toàn trong giai đoạn chuyển tiếp.

Thay đổi danh mục vì thế là một ví dụ trực tiếp của **schema migration và quản trị hợp đồng dữ liệu**, không chỉ là thêm một lựa chọn vào giao diện.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Boolean luôn chỉ lưu đúng hai trạng thái kể cả khi cho `NULL`.” | Miền Boolean logic có `TRUE`/`FALSE`, nhưng một cột nullable còn có trường hợp thiếu giá trị; biểu thức SQL có thể cho `UNKNOWN`. |
| “`NULL` chính là `FALSE`.” | `NULL` là không có giá trị xác định, khác `FALSE`. |
| “`WHERE flag <> TRUE` sẽ lấy cả các hàng `NULL`.” | Với `NULL`, so sánh cho `UNKNOWN`; muốn lấy thêm hàng thiếu giá trị phải viết `IS NULL`. |
| “`CHECK (flag IN (TRUE, FALSE))` luôn cấm `NULL`.” | Trong ngữ nghĩa SQL thông thường, `CHECK` không vi phạm khi kết quả là `UNKNOWN`; cần `NOT NULL`. |
| “Có hai nhãn thì luôn nên dùng Boolean.” | Dùng Boolean khi thuộc tính biểu thị mệnh đề đúng/sai; đôi khi hai mã như `pickup`/`shipping` truyền đạt nghiệp vụ rõ hơn. |
| “Mọi trạng thái nên là một cờ `is_*`.” | Nhiều cờ có thể tạo tổ hợp trái quy tắc; một cột trạng thái phù hợp hơn khi các lựa chọn loại trừ nhau. |
| “Sắp `priority` theo bảng chữ cái là sắp đúng mức ưu tiên.” | Thứ tự nghiệp vụ phải được định nghĩa rõ, ví dụ `sort_order` hoặc `CASE`. |
| “`ENUM` giống nhau trên mọi DBMS.” | Hỗ trợ, cú pháp và thay đổi giá trị phụ thuộc sản phẩm. |
| “Khóa ngoại tới bảng danh mục bảo đảm mã đó còn được phép chọn.” | Khóa ngoại chỉ bảo đảm mã tồn tại; quy tắc ngừng cho chọn cần cơ chế khác. |
| “`CHECK` trạng thái bảo đảm mọi chuyển trạng thái hợp lệ.” | `CHECK` kiểm tra trạng thái hàng theo ràng buộc; lịch sử và luật chuyển trạng thái cần cơ chế nghiệp vụ bổ sung. |

## 10. Bài tập vận dụng

### Bài 1 — Boolean hay danh mục?

Hãy chọn cách biểu diễn phù hợp nhất cho ba thuộc tính:

1. `is_urgent`: vé có khẩn cấp không?
2. `payment_method`: `cash`, `card`, `bank_transfer`.
3. `priority`: `low`, `normal`, `high`.

**Gợi ý đáp án:** (1) Boolean; (2) phân loại danh nghĩa với tập mã được kiểm soát; (3) phân loại thứ bậc kèm quy tắc sắp xếp riêng. Một cột Boolean không biểu diễn tốt mọi mức ưu tiên.

### Bài 2 — Xử lý NULL

Có ba bản ghi `verification_passed` lần lượt là `TRUE`, `FALSE` và `NULL`. Truy vấn sau trả những bản ghi nào?

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE;
```

**Đáp án:** chỉ những hàng `FALSE`. Hàng `NULL` không thỏa `WHERE` vì phép so sánh cho `UNKNOWN`. Muốn lấy hàng chưa có kết quả phải thêm `OR verification_passed IS NULL`.

### Bài 3 — Đọc bảng chân trị

Hãy tính:

- `TRUE AND UNKNOWN`
- `FALSE AND UNKNOWN`
- `FALSE OR UNKNOWN`
- `TRUE OR UNKNOWN`

**Đáp án:** lần lượt là `UNKNOWN`, `FALSE`, `UNKNOWN` và `TRUE`.

### Bài 4 — Chọn ràng buộc

Ứng dụng yêu cầu `status` bắt buộc là `new`, `in_progress` hoặc `resolved`. Nếu khai báo:

```sql
status VARCHAR(20) CHECK (status IN ('new', 'in_progress', 'resolved'))
```

thì còn thiếu điều gì?

**Đáp án:** thiếu `NOT NULL` nếu không cho phép giá trị thiếu. Trong SQL, `CHECK` thường không từ chối `NULL` chỉ vì biểu thức rơi vào `UNKNOWN`.

### Bài 5 — Thiết kế cho nhiều nhãn

Một yêu cầu hỗ trợ có thể đồng thời mang nhãn `refund`, `vip` và `escalated`. Vì sao không nên giới hạn vào một Boolean `is_refund`?

**Gợi ý đáp án:** một Boolean chỉ biểu thị một mệnh đề, không biểu diễn được tập nhãn linh hoạt. Trong mô hình quan hệ, có thể thiết kế `ticket_tags(ticket_id, tag_code)` với khóa chính ghép, danh mục nhãn và khóa ngoại phù hợp.

### Bài 6 — Lựa chọn CHECK hay bảng danh mục

Nhóm hỗ trợ quản lý nhiều loại yêu cầu, thường xuyên thêm loại mới, thay đổi tên hiển thị tiếng Việt/tiếng Anh và ngừng một số loại cho lựa chọn mới.

**Gợi ý đáp án:** bảng danh mục với mã ổn định, nhãn đa ngôn ngữ, trường trạng thái cho phép chọn và khóa ngoại là một phương án đáng cân nhắc. Quy tắc ngừng cho chọn phải được thực thi ở tầng phù hợp; khóa ngoại chỉ kiểm tra mã có tồn tại.

### Bài 7 — Thêm trạng thái mới

Ứng dụng bổ sung trạng thái `waiting_for_customer`. Ngoài thay đổi form nhập liệu, cần kiểm tra những gì?

**Gợi ý đáp án:** thay đổi domain trong `CHECK`/`ENUM`/bảng danh mục, chuyển trạng thái hợp lệ, dữ liệu cũ, API, ứng dụng các phiên bản, báo cáo, đường ống phân tích và kế hoạch triển khai tương thích.

### Bài 8 — Chọn kiểu đúng cho một đại lượng

`priority` có mã `low`, `normal`, `high`. Nếu cần tính “mức ưu tiên trung bình” của các vé hỗ trợ, có thể lấy trung bình của chính các chuỗi nhãn không?

**Đáp án:** không. Nếu mục tiêu nghiệp vụ thật sự cần điểm mức ưu tiên, phải định nghĩa phép ánh xạ `low → 1`, `normal → 2`, `high → 3` (hoặc thang điểm phù hợp) và làm rõ ý nghĩa của phép trung bình. Với dữ liệu thứ bậc, khoảng cách giữa các mức **không tự động bằng nhau**; phép trung bình điểm quy ước không phải một thuộc tính vốn có của nhãn.

## Ghi nhớ

**Boolean** mô tả mệnh đề đúng/sai. **Tập giá trị phân loại** mô tả những mã được phép và có thể mang ý nghĩa danh nghĩa, thứ bậc hoặc vòng đời trạng thái. **`NULL`** phải có ngữ nghĩa nghiệp vụ rõ ràng; trong SQL, biểu thức liên quan `NULL` có thể tạo ra `UNKNOWN`, vì vậy `WHERE`, `CHECK` và phép so sánh cần được viết cẩn thận.

Khi thiết kế lược đồ, hãy chọn kiểu theo **ý nghĩa nghiệp vụ**, dùng `NOT NULL`, `CHECK`, `ENUM` hoặc **bảng danh mục và khóa ngoại** ở mức phù hợp, và tách **mã lưu trữ** khỏi **nhãn hiển thị**. Những quyết định đơn giản này giúp dữ liệu dễ kiểm soát, truy vấn đúng và thuận lợi hơn khi ứng dụng phát triển.
