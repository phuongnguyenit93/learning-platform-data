# Thiết kế dữ liệu tham chiếu, trạng thái và đơn vị đo

> **Chương:** Thiết kế quan hệ  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một hệ thống bán hàng lưu đơn hàng với trạng thái `CONFIRMED`, sản phẩm gạo với số lượng `1.250` và giá `20.000`. Nếu không biết `CONFIRMED` có nghĩa gì, `1.250` được đo bằng **kg** hay **g**, và `20.000` là **VND/kg** hay **VND/chiếc**, những con số và mã này chưa đủ để xử lý đơn hàng chính xác.

Ba nhóm dữ liệu tưởng nhỏ nhưng quyết định chất lượng của thiết kế quan hệ là:

1. **Dữ liệu tham chiếu (reference data):** các danh mục giá trị có kiểm soát mà nhiều bản ghi sử dụng chung, chẳng hạn mã trạng thái đơn hàng, nhóm đơn vị đo và mã đơn vị.
2. **Trạng thái nghiệp vụ (business state):** tình trạng hiện hành của một thực thể trong vòng đời, chẳng hạn `DRAFT`, `CONFIRMED` hoặc `SHIPPED`, cùng quy tắc chuyển từ trạng thái này sang trạng thái khác.
3. **Đơn vị đo (unit of measure):** ý nghĩa định lượng của một số, chẳng hạn `kg`, `g`, `L`, `mL` hay `pcs`, cùng quy tắc chuyển đổi và độ chính xác.

Thiết kế tốt phải vừa giúp người dùng hiểu giá trị, vừa cho DBMS thực thi các ràng buộc có thể kiểm tra, hỗ trợ SQL, giao dịch, truy cập đồng thời, chỉ mục, tích hợp dịch vụ và dữ liệu phân tích. Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, kết nối trực tiếp với mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, chuẩn hóa, SQL cơ bản và vận hành dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dữ liệu tham chiếu**, **dữ liệu chủ**, **dữ liệu giao dịch** và **dữ liệu sự kiện/lịch sử**.
2. Chọn cách biểu diễn danh mục có kiểm soát bằng **khóa ngoại**, `CHECK`, kiểu liệt kê hoặc giải pháp khác theo yêu cầu.
3. Thiết kế các **mã ổn định**, tên hiển thị, trạng thái hiệu lực và chính sách thay đổi mã tham chiếu.
4. Mô hình hóa **trạng thái hiện tại**, **chuyển trạng thái hợp lệ** và **lịch sử chuyển trạng thái** mà không nhầm chúng với nhau.
5. Lưu số lượng, đơn vị đo, loại đại lượng và đơn giá theo một hợp đồng rõ ràng; kiểm soát việc quy đổi.
6. Sử dụng **khóa chính, khóa ngoại ghép, `UNIQUE`, `NOT NULL`, `CHECK`** và giao dịch để bảo vệ tính toàn vẹn.
7. Phân tích những lỗi thường gặp về chuẩn hóa, dữ liệu thiếu, mã ngừng sử dụng, đồng thời và báo cáo.

## 1. Phân biệt các loại dữ liệu trước khi thiết kế bảng

Trong một ứng dụng bán hàng, không phải bảng nào cũng có cùng vai trò.

| Loại dữ liệu | Đặc điểm | Ví dụ |
|---|---|---|
| **Dữ liệu tham chiếu** | Danh mục giá trị được chấp nhận, thường tương đối nhỏ, được kiểm soát và tái sử dụng | `order_statuses`, `measurement_units` |
| **Dữ liệu chủ (master data)** | Hồ sơ những đối tượng nghiệp vụ tồn tại tương đối lâu | `products`, `customers` |
| **Dữ liệu giao dịch** | Phát sinh khi nghiệp vụ được thực hiện | `orders`, `order_lines`, `payments` |
| **Dữ liệu sự kiện/lịch sử** | Ghi lại việc gì đã xảy ra và thời điểm/nguồn thay đổi | `order_status_history`, nhật ký điều chỉnh số lượng |

Ví dụ, hàng `('CONFIRMED', 'Đã xác nhận')` trong bảng trạng thái là **dữ liệu tham chiếu**. Đơn `DH-DEMO-001` có trạng thái `CONFIRMED` là **dữ liệu giao dịch**. Việc đơn chuyển từ `DRAFT` sang `CONFIRMED` lúc 10 giờ là **sự kiện nghiệp vụ** nếu được ghi nhận.

Không nên nhầm “tham chiếu” với “không bao giờ thay đổi”. Tên hiển thị, tính khả dụng, quy định hoặc phiên bản danh mục có thể thay đổi theo thời gian. Cũng không nên nhầm “dữ liệu chủ” với “dữ liệu tham chiếu”: sản phẩm `GAO-001` là thực thể kinh doanh được quản lý riêng, không chỉ là một giá trị liệt kê dùng chung.

### Vì sao không viết mã và nhãn lặp trong từng dòng?

Thiết kế đơn hàng như sau có vẻ đơn giản:

| order_code | status_code | status_label |
|---|---|---|
| DH001 | DRAFT | Nháp |
| DH002 | DRAFT | Bản nháp |
| DH003 | CONFIRMED | Xác nhận |

Nếu `status_label` phải được xác định bởi `status_code`, lưu lặp cả hai trong từng đơn tạo nguy cơ **bất thường cập nhật**: cùng mã `DRAFT` nhưng nhãn khác nhau.

Có thể chuẩn hóa thành hai bảng:

```text
order_statuses(status_code PK, display_name, ...)
orders(order_id PK, status_code FK -> order_statuses.status_code, ...)
```

Mỗi đơn lưu **mã**, còn nhãn được đọc từ danh mục bằng `JOIN`. Nếu cần giữ **nhãn tại thời điểm phát hành chứng từ**, ta có thể lưu ảnh chụp riêng với ý nghĩa lịch sử rõ ràng; đó là chủ ý nghiệp vụ khác với sao chép nhãn để hiển thị hiện tại.

## 2. Thiết kế bảng dữ liệu tham chiếu

### 2.1. Mã, nhãn và thuộc tính kiểm soát

Một bảng trạng thái đơn hàng có thể có:

| Cột | Ý nghĩa |
|---|---|
| `status_code` | Mã ổn định để các bảng và dịch vụ tham chiếu |
| `display_name` | Tên hiển thị cho người dùng |
| `is_terminal` | Cho biết trạng thái được xem là kết thúc theo quy trình hiện tại |
| `is_selectable` | Cho phép chọn trạng thái trong một số thao tác tương lai |
| `description` | Diễn giải quy tắc nghiệp vụ nếu cần |

Mã nên có **ngữ nghĩa nhất quán**, không dùng tên hiển thị làm định danh nếu tên có thể dịch hoặc đổi. Ví dụ `CONFIRMED` giữ nguyên dù giao diện hiển thị “Đã xác nhận” hoặc một bản dịch ngôn ngữ khác.

Đối với một danh mục do nhiều hệ thống sử dụng, nên ghi:

- **Không gian tên:** mã duy nhất trong toàn hệ thống, trong một tenant hay theo một nguồn?
- **Bên quản lý:** đội/hệ thống nào có quyền cấp, sửa hoặc vô hiệu hóa mã?
- **Hợp đồng mã:** mã có được đổi hoặc tái sử dụng không?
- **Hiệu lực:** mã có thể dùng để tạo dữ liệu mới từ thời điểm nào?
- **Khả năng tương thích:** một mã mới có được hệ thống cũ nhận biết không?
- **Quy tắc xóa:** dữ liệu giao dịch cũ tham chiếu mã đã ngừng sử dụng sẽ ra sao?

### 2.2. Tạo danh mục trạng thái bằng PostgreSQL

Các câu lệnh trong bài dùng **PostgreSQL**. Cú pháp và hỗ trợ tính năng có thể khác ở hệ quản trị khác.

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(16) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE,
    is_selectable BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT,
    CONSTRAINT ck_status_code_nonblank
        CHECK (BTRIM(status_code) <> '')
);

INSERT INTO order_statuses
    (status_code, display_name, is_terminal, is_selectable)
VALUES
    ('DRAFT',     'Nháp',          FALSE, TRUE),
    ('CONFIRMED', 'Đã xác nhận',   FALSE, TRUE),
    ('SHIPPED',   'Đã giao hàng',  TRUE,  TRUE),
    ('CANCELLED', 'Đã hủy',        TRUE,  TRUE);
```

Ở ví dụ này:

- `PRIMARY KEY(status_code)` bảo đảm mã không trùng và không `NULL`.
- `display_name` không phải khóa: nó có thể đổi theo cách trình bày.
- `is_terminal` ghi ý nghĩa trạng thái trong quy trình; **không tự ngăn chuyển trạng thái**.
- `is_selectable` có thể giúp ứng dụng không đề xuất một mã khi tạo mới, nhưng **khóa ngoại không tự từ chối** tham chiếu đến mã có `is_selectable = FALSE`.
- `description` có thể `NULL`; nếu bắt buộc phải có giải thích, thêm `NOT NULL` và quy tắc nội dung.

**Lưu ý:** đánh dấu `is_selectable = FALSE` không phải là thao tác xóa bản ghi. Một trạng thái ngừng sử dụng vẫn có thể cần được giữ để đọc các đơn lịch sử.

### 2.3. Khóa ngoại bảo vệ danh mục hợp lệ

Giả sử bảng đơn hàng lưu `status_code` tham chiếu `order_statuses`. Khi đó:

```sql
status_code VARCHAR(16) NOT NULL
            REFERENCES order_statuses(status_code)
```

DBMS có thể từ chối một mã chưa tồn tại như `'IN_TRANSIT_UNKNOWN'`. Tuy nhiên, điều kiện này chỉ kiểm tra **mã tồn tại trong danh mục**, không kiểm tra **chuyển từ DRAFT sang SHIPPED có được phép không**. Hai việc là hai quy tắc riêng.

### 2.4. Bảng tham chiếu, CHECK và kiểu ENUM: chọn thế nào?

| Cách biểu diễn | Ví dụ | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Bảng tham chiếu + FK** | `orders.status_code` tham chiếu `order_statuses` | Có thể lưu tên, mô tả, quyền sử dụng, hiệu lực; nhiều bảng dùng chung | Phải quản lý dữ liệu danh mục, JOIN và quy trình thay đổi |
| **CHECK với danh sách giá trị** | `CHECK (status IN ('DRAFT','CONFIRMED'))` | Gọn nếu tập giá trị rất nhỏ, ít thay đổi | Thêm mã thường phải thay đổi lược đồ; khó lưu metadata |
| **ENUM theo DBMS** | Kiểu ENUM PostgreSQL | Kiểu dữ liệu giới hạn tập giá trị; câu lệnh gọn | Cách sửa tập giá trị, tích hợp, khả năng di chuyển phụ thuộc DBMS |
| **Văn bản tự do** | `status TEXT` không kiểm tra | Dễ chèn giá trị mới | Dễ xuất hiện lỗi chính tả, mã không thống nhất và báo cáo sai |

Không có quy tắc “mọi giá trị liệt kê đều phải là bảng riêng”. Nếu tập giá trị cực nhỏ, cố định theo hợp đồng của phần mềm, `CHECK` hoặc ENUM có thể phù hợp. Nếu cần **metadata, nhiều ứng dụng cùng dùng, dịch thuật, hiệu lực hoặc quản trị danh mục**, bảng tham chiếu thường linh hoạt hơn.

### 2.5. Mã nghiệp vụ hay khóa kỹ thuật cho bảng tham chiếu?

Một danh mục trạng thái rất nhỏ có thể dùng `status_code` làm khóa chính vì mã ngắn, ổn định và có ý nghĩa với hệ thống.

Nếu danh mục lấy từ nhiều nhà cung cấp, mã có thể đổi hoặc trùng giữa nguồn, một định danh kỹ thuật `status_id` có thể hợp lý. Khi đó vẫn cần ràng buộc duy nhất cho **(source_system, status_code)** theo phạm vi quy định.

**Khóa thay thế không tự ngăn mã tham chiếu trùng.** Luôn thiết kế tính duy nhất của mã nghiệp vụ dù khóa chính là số tự sinh hay UUID.

## 3. Trạng thái hiện tại khác với quy tắc chuyển trạng thái

Một đơn hàng có thể mang trạng thái hiện hành `CONFIRMED`. Nhưng liệu có thể chuyển trực tiếp từ `DRAFT` sang `SHIPPED`? Chỉ nhìn cột `status_code` sẽ không biết.

Trong ví dụ này, quy trình được quy định:

```mermaid
flowchart LR
    D["DRAFT\nNháp"]
    C["CONFIRMED\nĐã xác nhận"]
    S["SHIPPED\nĐã giao"]
    X["CANCELLED\nĐã hủy"]
    D --> C
    D --> X
    C --> S
    C --> X
```

Sơ đồ này có nghĩa:

- `DRAFT → CONFIRMED`: được phép.
- `DRAFT → CANCELLED`: được phép.
- `CONFIRMED → SHIPPED`: được phép.
- `CONFIRMED → CANCELLED`: được phép.
- Chuyển trực tiếp `DRAFT → SHIPPED`: **không được phép** trong mô hình giả định.
- `SHIPPED` và `CANCELLED` là **trạng thái kết thúc**, chưa có chuyển tiếp được định nghĩa.

Đây là **quy tắc nghiệp vụ minh họa**, không phải quy trình duy nhất đúng cho mọi đơn hàng. Hệ thống thực tế có thể có hoàn trả, giao thất bại, hủy sau giao hoặc nhiều trạng thái trung gian.

### 3.1. Lưu danh sách chuyển trạng thái được phép

Một bảng tham chiếu thứ hai có thể khai báo các cạnh của sơ đồ:

```sql
CREATE TABLE order_status_transitions (
    from_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    to_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    PRIMARY KEY (from_status_code, to_status_code),
    CONSTRAINT ck_distinct_order_statuses
        CHECK (from_status_code <> to_status_code)
);

INSERT INTO order_status_transitions
    (from_status_code, to_status_code)
VALUES
    ('DRAFT', 'CONFIRMED'),
    ('DRAFT', 'CANCELLED'),
    ('CONFIRMED', 'SHIPPED'),
    ('CONFIRMED', 'CANCELLED');
```

Tập chuyển trạng thái là **dữ liệu tham chiếu về quy trình**. Tuy nhiên, chỉ tạo bảng `order_status_transitions` **chưa buộc** mọi câu `UPDATE orders SET status_code = ...` phải tuân theo bảng đó. Ứng dụng hoặc cơ chế thực thi ở DBMS phải **thật sự kiểm tra và áp dụng** quy tắc chuyển.

Một bảng chuyển trạng thái có thể thêm vai trò được phép thực hiện, điều kiện nghiệp vụ hoặc số thứ tự hiển thị. Không nên biến nó thành bảng có hàng chục cờ không rõ quan hệ; mỗi điều kiện cần định nghĩa và kiểm thử.

## 4. Thiết kế đơn hàng có khóa ngoại trạng thái và phiên bản

Tạo bảng `orders` có **mã đơn**, **trạng thái hiện tại** và **số phiên bản** hỗ trợ cập nhật an toàn:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    status_code VARCHAR(16) NOT NULL DEFAULT 'DRAFT'
        REFERENCES order_statuses(status_code),
    status_version BIGINT NOT NULL DEFAULT 0
        CHECK (status_version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO orders (order_code)
VALUES ('DH-DEMO-001');
```

Các quy tắc:

- `status_code` luôn thuộc danh mục `order_statuses`.
- `DEFAULT 'DRAFT'` là trạng thái khởi tạo theo giả định của bài.
- `status_version` giúp phát hiện một số trường hợp hai tiến trình cùng sửa trạng thái.
- `order_code` là mã nghiệp vụ để tìm đơn; `order_id` là khóa kỹ thuật để liên kết bảng khác.

**Không nên dùng `status_version` thay cho lịch sử.** Nếu hiện tại phiên bản là 5, nó không cho biết những trạng thái trước đó là gì hoặc ai đã thay đổi.

### 4.1. Cập nhật có điều kiện và kiểm tra cạnh chuyển

Trong PostgreSQL, có thể thử chuyển đơn từ `DRAFT` sang `CONFIRMED` bằng một câu lệnh:

```sql
UPDATE orders AS o
SET
    status_code = 'CONFIRMED',
    status_version = o.status_version + 1
WHERE o.order_code = 'DH-DEMO-001'
  AND o.status_version = 0
  AND EXISTS (
      SELECT 1
      FROM order_status_transitions AS t
      WHERE t.from_status_code = o.status_code
        AND t.to_status_code = 'CONFIRMED'
  )
RETURNING o.order_id, o.order_code, o.status_code, o.status_version;
```

Với bộ dữ liệu mẫu mới tạo, kết quả sau khi thực hiện thành công có `status_code = 'CONFIRMED'` và `status_version = 1`.

Câu lệnh này kết hợp:

1. **Tra cứu đúng đơn** qua mã nghiệp vụ.
2. **Kiểm tra phiên bản mong đợi** để tránh âm thầm ghi đè khi trạng thái đã bị tiến trình khác sửa.
3. **Kiểm tra cạnh chuyển hợp lệ** dựa trên trạng thái thực tế đang lưu.
4. **Cập nhật trạng thái và phiên bản trong một câu lệnh**; trả về bản ghi nếu cập nhật thành công.

Nếu `RETURNING` trả **0 hàng**, có thể do **không tìm thấy đơn**, **phiên bản đã đổi** hoặc **chuyển trạng thái không hợp lệ**. Ứng dụng phải kiểm tra nguyên nhân và trả thông báo phù hợp; không được mặc định “không lỗi SQL” nghĩa là chuyển thành công.

**Phạm vi bảo vệ:** đây là cách viết an toàn cho **đường ghi sử dụng câu lệnh này**. Bảng `order_status_transitions` không tự được tham chiếu bởi ràng buộc trên cột `orders.status_code`, nên một câu `UPDATE` trực tiếp khác vẫn có thể bỏ qua quy tắc. Nếu mọi đường ghi phải tuyệt đối tuân theo sơ đồ chuyển trạng thái, cần kiểm soát quyền cập nhật hoặc đặt cơ chế kiểm tra tại DBMS, chẳng hạn một thủ tục/trigger thiết kế và kiểm thử đồng thời phù hợp.

### 4.2. Đồng thời và quy tắc nghiệp vụ bổ sung

Giả sử hai tiến trình cùng đọc `status_version = 0`:

- Tiến trình A chuyển `DRAFT → CONFIRMED` và tăng phiên bản lên 1.
- Tiến trình B vẫn muốn chuyển trạng thái dựa trên phiên bản 0.

Điều kiện `status_version = 0` giúp B **không âm thầm dùng thông tin đã cũ** nếu A đã cập nhật trước. B cần đọc lại trạng thái và quyết định có thử lại hay không.

Tuy nhiên, điều kiện trạng thái chưa phải toàn bộ quy tắc nghiệp vụ. Ví dụ **chỉ được xác nhận đơn khi có ít nhất một dòng hàng**, hoặc **chỉ được giao hàng khi đã thanh toán**. Những điều kiện liên bảng cần thêm kiểm soát giao dịch, khóa hoặc cơ chế thực thi khác. Việc kiểm tra `SELECT` rồi cập nhật rời rạc không luôn an toàn trước thao tác đồng thời của kết nối khác.

## 5. Lịch sử trạng thái là dữ liệu sự kiện, không phải danh mục

Giả sử cần biết **ai** xác nhận đơn và **khi nào**. Không nên chỉ thêm một loạt cột `status_1`, `status_2`, `status_3` vào bảng đơn.

Một bảng lịch sử có thể có:

```sql
CREATE TABLE order_status_history (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    from_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    to_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by VARCHAR(100) NOT NULL,
    reason TEXT
);
```

Mỗi hàng mô tả một **lần chuyển trạng thái**, không phải một lựa chọn trong danh mục. Nếu quy tắc yêu cầu mọi lần chuyển đều được ghi lịch sử, phải ghi **cập nhật `orders` và bản ghi lịch sử trong cùng giao dịch**, hoặc sử dụng cơ chế tại DBMS đảm bảo hai thao tác nhất quán.

Một mẫu xử lý ứng dụng an toàn có thể là:

1. Bắt đầu giao dịch; khóa hàng đơn liên quan hoặc dùng điều kiện phiên bản phù hợp.
2. Đọc trạng thái trước, kiểm tra cạnh chuyển và những điều kiện nghiệp vụ khác.
3. Cập nhật trạng thái, tăng phiên bản và chèn lịch sử phản ánh chính xác **trạng thái trước/sau**.
4. Commit khi mọi bước thành công; rollback nếu có lỗi.

Nếu lịch sử được ghi ở một giao dịch khác, lỗi giữa hai thao tác có thể khiến **trạng thái hiện tại và lịch sử không khớp**. Đối với sự kiện chuyển tiếp gửi ra hệ thống bên ngoài, còn cần cơ chế phát thông điệp đáng tin cậy (ví dụ mô hình outbox) và idempotency.

### Trạng thái hiện tại có thể được suy ra từ lịch sử không?

Có, nếu hệ thống lưu **đầy đủ mọi sự kiện** và có quy tắc sắp thứ tự, xử lý trùng lặp, sửa sai. Nhưng thiết kế chỉ lưu event và tính trạng thái hiện tại khi đọc có đánh đổi về độ phức tạp và hiệu năng.

Đối với nhiều ứng dụng cơ bản, giữ `orders.status_code` để đọc nhanh và `order_status_history` để kiểm toán là lựa chọn dễ hiểu hơn. Khi đó phải bảo vệ sự nhất quán giữa hai nơi.

## 6. Đơn vị đo phải gắn với loại đại lượng

Con số `1.250` có thể là **1,250 kg**, **1.250 g** hoặc **1,250 lít** tùy quy tắc ghi. Muốn tránh hiểu sai, cần thiết kế **đại lượng**, **đơn vị** và **độ phân giải**.

Một số loại đại lượng:

| Loại đại lượng | Mã ví dụ | Đơn vị thường gặp | Có thể quy đổi trong cùng loại? |
|---|---|---|---|
| **Khối lượng** | `MASS` | kg, g | Có: `1 kg = 1000 g` |
| **Thể tích** | `VOLUME` | L, mL | Có: `1 L = 1000 mL` |
| **Số chiếc** | `COUNT` | pcs | Có thể đếm nguyên chiếc; quy đổi với “hộp” cần quy tắc đóng gói theo sản phẩm |
| **Thời gian** | `DURATION` | giây, phút | Có với các khoảng thời gian cố định; “tháng” lịch không có số giây cố định |

**Không được cộng trực tiếp 3 kg với 2 lít** chỉ vì cả hai là `NUMERIC`. Hệ số quy đổi chỉ có ý nghĩa giữa những đơn vị cùng một loại đại lượng hoặc có một **quy tắc chuyển đổi vật lý/nghiệp vụ khác được định nghĩa rõ**, ví dụ chuyển khối lượng sang thể tích dựa trên khối lượng riêng của vật liệu.

### 6.1. Chuẩn hóa đơn vị: giá trị gốc, mã đơn vị và đơn vị cơ sở

Có hai phương án thường gặp:

- **Lưu bằng đơn vị cố định:** cột `weight_g BIGINT` luôn lưu gram, thuận lợi nếu tất cả dữ liệu cùng loại và cùng độ phân giải.
- **Lưu kèm mã đơn vị:** `quantity NUMERIC` và `unit_code`; phù hợp khi người dùng nhập bằng nhiều đơn vị, cần giữ đơn vị gốc hoặc có nhiều loại sản phẩm.

Khi có nhiều loại đại lượng, mã đơn vị không đủ để hiểu phép quy đổi. Ta có thể tạo bảng `measurement_kinds` và `measurement_units`, mỗi đơn vị thuộc **một loại đại lượng** và có hệ số đưa về **đơn vị cơ sở** được chọn cho loại đó.

Ví dụ chọn:

- `MASS`: đơn vị cơ sở là **kg**; hệ số `kg → kg = 1`, `g → kg = 0.001`.
- `VOLUME`: đơn vị cơ sở là **L**; hệ số `L → L = 1`, `mL → L = 0.001`.
- `COUNT`: đơn vị cơ sở là **pcs**; hệ số `pcs → pcs = 1`.

Đây là **quy ước nội bộ của ví dụ**, không nhất thiết trùng đơn vị cơ sở SI được sử dụng trong mọi lĩnh vực.

### 6.2. Tạo bảng tham chiếu đơn vị

```sql
CREATE TABLE measurement_kinds (
    kind_code VARCHAR(16) PRIMARY KEY,
    display_name VARCHAR(80) NOT NULL
);

CREATE TABLE measurement_units (
    unit_code VARCHAR(16) PRIMARY KEY,
    kind_code VARCHAR(16) NOT NULL
        REFERENCES measurement_kinds(kind_code),
    display_name VARCHAR(80) NOT NULL,
    to_base_factor NUMERIC(24,12) NOT NULL
        CHECK (to_base_factor > 0),
    CONSTRAINT uq_unit_kind_code UNIQUE (kind_code, unit_code)
);

INSERT INTO measurement_kinds (kind_code, display_name)
VALUES
    ('MASS', 'Khối lượng'),
    ('VOLUME', 'Thể tích'),
    ('COUNT', 'Số chiếc');

INSERT INTO measurement_units
    (unit_code, kind_code, display_name, to_base_factor)
VALUES
    ('kg',  'MASS',   'Kilôgam',   1.000000000000),
    ('g',   'MASS',   'Gram',      0.001000000000),
    ('L',   'VOLUME', 'Lít',       1.000000000000),
    ('mL',  'VOLUME', 'Mililít',   0.001000000000),
    ('pcs', 'COUNT',  'Chiếc',     1.000000000000);
```

Mỗi hàng trong `measurement_units` ghi **mã đơn vị**, **loại đại lượng**, **nhãn** và **hệ số về đơn vị cơ sở**. Ràng buộc `CHECK(to_base_factor > 0)` phù hợp vì ví dụ chỉ dùng **phép đổi thuần nhân với hệ số dương**.

Cột `to_base_factor` có scale 12 để minh họa độ chính xác thập phân; không có nghĩa mọi phép đổi trên thế giới đều biểu diễn chính xác bằng một hệ số với 12 chữ số thập phân.

### Không phải mọi phép quy đổi đều là phép nhân

- Đổi **°C sang K** cần thêm phần bù, không chỉ nhân một hệ số.
- Đổi **tháng lịch sang giây** cần thời điểm và quy ước lịch, không có hệ số cố định.
- Đổi **hộp sang chiếc** có thể phụ thuộc **sản phẩm, quy cách đóng gói và ngày hiệu lực**: một hộp có 6 hay 12 chiếc?
- Đổi **khối lượng sang thể tích** có thể phụ thuộc khối lượng riêng và điều kiện đo.

Các phép chuyển đổi như vậy cần **mô hình riêng** (hệ số và phần bù, quy cách đóng gói, phiên bản thời gian, v.v.). Không nên ép chúng vào cùng cột `to_base_factor` chỉ để giảm số bảng.

## 7. Kiểm soát đơn vị của sản phẩm và dòng đơn

Giả sử sản phẩm gạo được quản lý theo **khối lượng**, còn hộp đựng được quản lý theo **số chiếc**. Mỗi sản phẩm nên biết loại đại lượng hợp lệ cho số lượng của nó.

### 7.1. Bảng sản phẩm với đơn vị tồn kho

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL,
    kind_code VARCHAR(16) NOT NULL
        REFERENCES measurement_kinds(kind_code),
    stock_unit_code VARCHAR(16) NOT NULL,
    CONSTRAINT fk_product_stock_unit_same_kind
        FOREIGN KEY (kind_code, stock_unit_code)
        REFERENCES measurement_units (kind_code, unit_code),
    CONSTRAINT uq_product_kind UNIQUE (product_id, kind_code)
);

INSERT INTO products
    (product_code, product_name, kind_code, stock_unit_code)
VALUES
    ('GAO-001', 'Gạo', 'MASS', 'kg'),
    ('HOP-001', 'Hộp đựng', 'COUNT', 'pcs');
```

Khóa ngoại ghép `(kind_code, stock_unit_code)` ngăn việc gắn `stock_unit_code = 'L'` cho một sản phẩm có `kind_code = 'MASS'`. Vì bảng `measurement_units` đã khai báo `UNIQUE(kind_code, unit_code)`, PostgreSQL có tập cột duy nhất hợp lệ để tham chiếu.

**Lưu ý:** `UNIQUE(product_id, kind_code)` ở ví dụ này tạo một đích tham chiếu ghép cho dòng đơn, dù `product_id` đã là khóa chính. Đây là một ràng buộc kỹ thuật giúp DBMS xác minh **sản phẩm và loại đại lượng đi cùng nhau**, không phải quy tắc “mỗi loại đại lượng chỉ có một sản phẩm”.

### 7.2. Bảng dòng đơn với đơn vị số lượng

```sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    kind_code VARCHAR(16) NOT NULL,
    quantity NUMERIC(18,3) NOT NULL CHECK (quantity > 0),
    quantity_unit_code VARCHAR(16) NOT NULL,
    unit_price_vnd NUMERIC(18,4) NOT NULL CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no),

    CONSTRAINT fk_line_product_same_kind
        FOREIGN KEY (product_id, kind_code)
        REFERENCES products(product_id, kind_code),

    CONSTRAINT fk_line_quantity_unit_same_kind
        FOREIGN KEY (kind_code, quantity_unit_code)
        REFERENCES measurement_units(kind_code, unit_code),

    CONSTRAINT ck_whole_pieces
        CHECK (quantity_unit_code <> 'pcs'
               OR quantity = TRUNC(quantity))
);
```

Đọc lược đồ:

- `product_id` phải tham chiếu sản phẩm **có cùng `kind_code`** với dòng đơn.
- `quantity_unit_code` phải thuộc **cùng `kind_code`**. Không thể ghi sản phẩm gạo loại `MASS` với đơn vị `mL` loại `VOLUME`.
- Số lượng phải **lớn hơn 0**.
- Với đơn vị `pcs` trong mô hình minh họa, số lượng phải nguyên; với `kg` có thể là `1.250`.
- `unit_price_vnd` được quy ước là **VND cho một đơn vị `quantity_unit_code`**. Do đó `quantity × unit_price_vnd` tạo thành tiền theo VND trước khi làm tròn.

Như vậy, dù có lặp `kind_code` ở dòng đơn, việc lặp này là **có chủ đích để hình thành hai khóa ngoại ghép**. DBMS bảo đảm nó phù hợp với cả sản phẩm và đơn vị. Nếu chỉ có hai khóa ngoại đơn `product_id` và `quantity_unit_code`, mỗi tham chiếu có thể hợp lệ riêng nhưng **không cùng loại đại lượng**.

### 7.3. Ghi dữ liệu ví dụ

```sql
INSERT INTO order_lines
    (order_id, line_no, product_id, kind_code,
     quantity, quantity_unit_code, unit_price_vnd)
SELECT
    o.order_id, 1, p.product_id, p.kind_code,
    1.250, 'kg', 20000.0000
FROM orders AS o
JOIN products AS p ON p.product_code = 'GAO-001'
WHERE o.order_code = 'DH-DEMO-001';
```

Dòng hàng này biểu diễn **1,250 kg gạo với đơn giá 20.000 VND/kg**, nên thành tiền chưa làm tròn là **25.000 VND**.

Nếu thay `'kg'` bằng `'mL'` mà giữ `kind_code = 'MASS'`, dòng ghi bị từ chối bởi khóa ngoại `fk_line_quantity_unit_same_kind`, dù `mL` là mã đơn vị **có tồn tại** trong bảng tham chiếu. Đây là lợi ích của việc bảo vệ **mối liên hệ giữa các cột**, thay vì chỉ kiểm tra từng cột độc lập.

### 7.4. Tính thành tiền và giữ đơn vị

```sql
SELECT
    o.order_code,
    l.line_no,
    p.product_name,
    l.quantity,
    l.quantity_unit_code,
    l.unit_price_vnd,
    ROUND(l.quantity * l.unit_price_vnd, 0)
        AS line_total_vnd
FROM order_lines AS l
JOIN orders AS o ON o.order_id = l.order_id
JOIN products AS p ON p.product_id = l.product_id
WHERE o.order_code = 'DH-DEMO-001'
ORDER BY l.line_no;
```

Giả sử chính sách thu tiền là **làm tròn từng dòng tới VND nguyên**. Việc dùng `NUMERIC` tránh sai số biểu diễn nhị phân trong phép tính tiền thập phân, nhưng **quy tắc làm tròn vẫn phải được xác định**. Tổng các dòng đã làm tròn có thể khác làm tròn một lần sau khi cộng tất cả giá trị trung gian.

**Cẩn trọng về đơn giá:** nếu đơn giá niêm yết theo **kg** nhưng khách nhập số lượng theo **g**, không được nhân số gram với đơn giá VND/kg. Cần quy đổi số lượng sang kg hoặc quy đổi đơn giá sang VND/g trước khi tính.

## 8. Quy đổi đơn vị đúng công thức và phạm vi

Với các hệ số về đơn vị cơ sở:

\[
q_{\text{base}} = q_{\text{source}}\times f_{\text{source}},
\qquad
q_{\text{target}} = \frac{q_{\text{base}}}{f_{\text{target}}}.
\]

Trong đó `f_source` và `f_target` là hệ số **tới cùng một đơn vị cơ sở**, và hai đơn vị phải thuộc **cùng loại đại lượng**.

Ví dụ:

\[
1250\ \text{g} \times \frac{0{,}001\ \text{kg}}{1\ \text{g}}
= 1{,}250\ \text{kg}.
\]

Trên dữ liệu tham chiếu của bài học, có thể quy đổi **1250 g → kg**:

```sql
SELECT
    1250::NUMERIC * src.to_base_factor / dst.to_base_factor
        AS quantity_kg
FROM measurement_units AS src
JOIN measurement_units AS dst
    ON dst.kind_code = src.kind_code
WHERE src.unit_code = 'g'
  AND dst.unit_code = 'kg';
-- quantity_kg = 1.250000000000... (cách hiển thị phụ thuộc phép tính)
```

Điều kiện `dst.kind_code = src.kind_code` ngăn truy vấn quy đổi từ `kg` sang `L` bằng hệ số của các đại lượng khác nhau.

### Khi phải lưu đồng thời giá trị gốc và giá trị chuẩn hóa

Dữ liệu nhập từ máy đo hoặc đối tác có thể dùng g, kg, mL và L. Nếu cần kiểm toán nguồn, một bản ghi có thể lưu:

```text
raw_quantity      = 1250
raw_unit_code     = g
canonical_qty     = 1.250
canonical_unit    = kg
conversion_rule   = "mass-to-kg / version 1"
```

Lưu hai giá trị có thể hữu ích nhưng tạo **dữ liệu dư thừa**: cần đảm bảo chúng khớp theo đúng quy tắc/phiên bản. Nếu không cần giữ nguồn, có thể chỉ lưu một giá trị chuẩn hóa và cung cấp đơn vị hiển thị khi đọc.

Một cột `canonical_qty` không nên dùng chung để cộng tổng giữa **MASS** và **VOLUME**. Phải tổng hợp **theo loại đại lượng**, hoặc mô hình dữ liệu phải tách các nhóm đo khác nhau.

### Độ chính xác không đồng nghĩa độ đúng của phép đo

`quantity NUMERIC(18,3)` có thể lưu `1.250 kg`, nhưng không chứng minh cân thực tế chính xác tới 1 gram. Độ phân giải lưu trữ, độ chính xác của thiết bị và sai số đo là các khái niệm khác nhau.

Nếu hệ số chuyển đổi có giá trị lẻ vô hạn trong hệ thập phân hoặc có quy định làm tròn riêng, việc lưu `to_base_factor NUMERIC(24,12)` có thể làm mất một phần độ chính xác. Với những miền cần độ chính xác cao, cân nhắc lưu **tử số/mẫu số nguyên**, một hàm chuyển đổi được kiểm soát hoặc quy tắc phiên bản hóa phù hợp.

## 9. Tham chiếu hiệu lực và thay đổi danh mục mà không phá dữ liệu cũ

Giả sử công ty ngừng dùng mã trạng thái `CANCELLED` để tạo mới theo một quy trình mới. Những đơn đã hủy trước đây vẫn cần được đọc đúng.

### Ba lựa chọn khi thay đổi danh mục

| Thao tác | Điều xảy ra | Rủi ro |
|---|---|---|
| **Xóa hẳn mã tham chiếu** | Hàng bị xóa khỏi bảng danh mục | Có thể bị FK từ chối hoặc làm mất khả năng giải thích dữ liệu lịch sử nếu quan hệ không còn |
| **Đổi trực tiếp mã** | Hàng tham chiếu có mã mới | Các hệ thống ngoài còn dùng mã cũ có thể mất liên kết; tùy FK có thể cần cập nhật dây chuyền |
| **Giữ mã, đánh dấu ngừng sử dụng** | Lịch sử vẫn liên kết; ứng dụng không dùng mã khi tạo mới | Phải có cơ chế thực thi quy tắc “không chọn mã ngừng sử dụng” |

Trong nhiều trường hợp, **giữ mã cũ và đánh dấu ngừng dùng** là cách bảo toàn lịch sử thuận tiện. Nhưng `is_selectable = FALSE` chỉ là metadata; **FK vẫn chấp nhận mã tồn tại**, nên phải đặt quy tắc chọn mới ở ứng dụng/thủ tục hoặc DBMS nếu cần bảo đảm tuyệt đối.

### Khi danh mục có hiệu lực theo thời gian

Một mã có thể hợp lệ từ ngày A đến ngày B. Chẳng hạn quy tắc đóng gói “1 hộp = 12 chiếc” có thể đổi theo phiên bản sản phẩm. Nếu cần tái tính giao dịch lịch sử, không được dùng hệ số hiện hành thay cho hệ số tại thời điểm ghi.

Có thể lưu **phiên bản hiệu lực** của thông tin tham chiếu:

| Thuộc tính | Vai trò |
|---|---|
| `reference_code` | Mã nghiệp vụ của danh mục |
| `valid_from`, `valid_to` | Khoảng thời gian hiệu lực theo quy ước ranh giới rõ ràng |
| `version_id` | Định danh kỹ thuật phiên bản, nếu cần |
| `conversion_factor` | Giá trị của quy tắc tại phiên bản đó |
| `source` | Nguồn ban hành hoặc phê duyệt |

Nếu một mã có nhiều phiên bản, **không thể chỉ dùng `reference_code` làm khóa duy nhất toàn bảng**; cần mô hình khóa và ràng buộc theo phiên bản. Phải kiểm soát **khoảng hiệu lực chồng lấn** nếu nghiệp vụ yêu cầu duy nhất một phiên bản có hiệu lực tại một thời điểm. PostgreSQL có những cơ chế chuyên biệt cho ràng buộc khoảng thời gian, nhưng việc thiết kế phụ thuộc kiểu dữ liệu thời gian và quy tắc nghiệp vụ.

### Dịch thuật nhãn hiển thị

Thay vì tạo `display_name_vi`, `display_name_en`, `display_name_fr` trên mỗi bảng, hệ thống nhiều ngôn ngữ có thể dùng bảng riêng:

```text
order_status_labels(
    status_code FK,
    language_code,
    display_name,
    PRIMARY KEY (status_code, language_code)
)
```

Mã `CONFIRMED` giữ nguyên, còn nhãn phụ thuộc ngôn ngữ. Trường `display_name` trong bảng trạng thái ban đầu có thể được xem là nhãn mặc định nếu áp dụng cách này. Đừng dùng nhãn dịch làm khóa join hoặc so sánh nghiệp vụ.

## 10. NULL, giá trị chưa xác định và các mã giả

Một câu hỏi thiết kế quan trọng: **“Không có giá trị”** có nghĩa là gì?

Ví dụ:

- Đơn `DRAFT` chưa có nhân viên giao hàng: `delivery_staff_id IS NULL` có thể hợp lý.
- Số lượng được đo là **0 kg** khác với **chưa cân**: giá trị `0` không đồng nghĩa `NULL`.
- Mã đơn vị `'UNKNOWN'` có thể giúp báo cáo dữ liệu nguồn thiếu đơn vị, nhưng nếu không được kiểm soát sẽ khiến các phép quy đổi hợp lệ về hình thức mà vô nghĩa về nghiệp vụ.

Không nên tạo mã `'N/A'`, `'0'` hoặc `'OTHER'` chỉ để né `NULL` mà không định nghĩa:

1. Đây là **thiếu thông tin**, **không áp dụng** hay một loại hợp lệ thực sự?
2. Dữ liệu có được phép ghi giao dịch khi thiếu đơn vị/trạng thái không?
3. Phép tính nào phải dừng hoặc trả lỗi khi gặp mã đó?
4. Có cần phân biệt dữ liệu nhập tạm với dữ liệu đã được xác nhận không?

Trong bảng `order_lines` ở bài, `quantity_unit_code NOT NULL` phản ánh quyết định: **không ghi dòng đơn có số lượng nhưng không biết đơn vị**. Ở vùng nhập liệu tạm, có thể cho phép chưa có đơn vị, nhưng phải kiểm tra trước khi đưa dữ liệu sang bảng giao dịch chính thức.

## 11. Tác động tới truy vấn, chỉ mục và kho dữ liệu

### 11.1. Truy vấn danh mục bằng JOIN

```sql
SELECT
    o.order_code,
    o.status_code,
    s.display_name AS status_name,
    o.created_at
FROM orders AS o
JOIN order_statuses AS s
    ON s.status_code = o.status_code
ORDER BY o.created_at DESC;
```

Nếu ứng dụng đổi nhãn `'Đã xác nhận'` thành `'Xác nhận thành công'`, các đơn cũ vẫn giữ `status_code = 'CONFIRMED'` và truy vấn hiển thị nhãn mới mà không cập nhật từng đơn.

### 11.2. Chỉ mục theo mẫu truy vấn

Bảng tham chiếu nhỏ thường có chỉ mục từ `PRIMARY KEY` là đủ. Bảng `orders` có thể tăng rất lớn; nếu thường lọc theo trạng thái và sắp theo thời điểm tạo, có thể **thử**:

```sql
CREATE INDEX idx_orders_status_created
ON orders (status_code, created_at DESC);
```

Chỉ mục có thể giúp một số truy vấn nhưng cũng chiếm dung lượng và tăng chi phí ghi. Cần đo với dữ liệu thực, kiểm tra chỉ mục đã tồn tại và dùng `EXPLAIN`/`EXPLAIN ANALYZE` phù hợp; không tạo chỉ mục cho mọi cột khóa ngoại hay mã tham chiếu một cách máy móc.

### 11.3. Kho dữ liệu: giữ ý nghĩa lịch sử

Trong kho dữ liệu, cần quyết định báo cáo theo:

- **Trạng thái đơn tại thời điểm hiện tại**.
- **Trạng thái đơn tại thời điểm cuối ngày/kỳ báo cáo**.
- **Những sự kiện chuyển trạng thái** trong kỳ.
- **Số lượng bán theo cùng loại đại lượng và đơn vị chuẩn**.
- **Số tiền theo cùng mã tiền**, hoặc quy đổi có tỷ giá, nguồn và thời điểm rõ ràng.

Một bảng sự kiện `order_status_history` có thể hỗ trợ tính thời gian xử lý và số đơn chuyển trạng thái; một bảng đơn hiện hành chỉ cho biết **trạng thái mới nhất**, không tự chứa mọi biến động đã qua.

Đối với đơn vị đo, nếu đổi quy tắc quy đổi hoặc quy cách đóng gói theo thời gian, phép tính lại báo cáo lịch sử phải biết **quy tắc nào đã được dùng**. Tách **dữ liệu giao dịch**, **tham chiếu hiện hành** và **tham chiếu có phiên bản** giúp báo cáo có khả năng đối soát.

## 12. Quy trình thực hành thiết kế

Khi thêm một trường trạng thái hoặc đơn vị đo vào hệ thống, nhóm phát triển có thể làm theo các bước sau.

| Bước | Câu hỏi phải trả lời | Đầu ra |
|---|---|---|
| **1. Xác định ý nghĩa** | Trạng thái nói về vòng đời nào? Số lượng đo đại lượng nào? | Định nghĩa bằng lời |
| **2. Liệt kê mã hợp lệ** | Ai cấp mã? Mã duy nhất trong phạm vi nào? | Danh mục mã và chủ sở hữu |
| **3. Xác định quy tắc** | Chuyển trạng thái nào được phép? Đơn vị nào tương thích? | Bảng chuyển trạng thái, ma trận đơn vị |
| **4. Chọn mô hình lưu** | `CHECK`, ENUM hay bảng tham chiếu? Cần phiên bản không? | Lược đồ logic và ràng buộc |
| **5. Xác định giao dịch** | Hai thao tác đồng thời có thể phá quy tắc không? | Ranh giới giao dịch và cách kiểm soát |
| **6. Chọn độ chính xác** | Số lượng/đơn giá cần bao nhiêu chữ số? Làm tròn ở đâu? | Kiểu `NUMERIC` và hợp đồng tính toán |
| **7. Kiểm tra tương thích** | API, dữ liệu cũ, báo cáo, công cụ nhập có hiểu cùng mã không? | Kế hoạch chuyển đổi và đối soát |
| **8. Kiểm thử biên** | Mã không tồn tại, sai loại đơn vị, sai chuyển trạng thái, phiên bản cũ? | Trường hợp đúng/sai và đồng thời |
| **9. Vận hành** | Ai được cập nhật danh mục? Cần lưu hiệu lực, lịch sử và theo dõi lỗi không? | Quy trình quản trị danh mục |

Một bảng tham chiếu được thiết kế đúng không chỉ “là một bảng nhỏ”. Nó là một phần của **hợp đồng dữ liệu**, có chủ sở hữu, quy tắc thay đổi và ảnh hưởng tới nhiều bảng hoặc dịch vụ.

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| “Dữ liệu tham chiếu là dữ liệu không bao giờ đổi.” | Danh mục có thể thay nhãn, thêm mã, ngừng dùng hoặc có nhiều phiên bản hiệu lực. |
| “Mã và nhãn trạng thái có thể thay thế nhau.” | Mã là định danh; nhãn để hiển thị và có thể dịch/đổi. |
| “Khóa ngoại tới trạng thái đảm bảo mọi chuyển trạng thái hợp lệ.” | FK chỉ xác minh **mã đích tồn tại**; quy tắc chuyển cần cơ chế riêng. |
| “Một trạng thái terminal tự ngăn cập nhật.” | Cờ `is_terminal` chỉ là dữ liệu; phải có cơ chế thực thi lệnh cấm. |
| “Trạng thái hiện tại đã chứa đầy đủ lịch sử.” | Cần sự kiện/chuyển trạng thái hoặc cơ chế ghi lịch sử có chủ đích. |
| “Có `status_version` nghĩa là không cần giao dịch.” | Phiên bản chỉ giúp phát hiện xung đột theo cách cập nhật; các bất biến nhiều bước vẫn cần giao dịch. |
| “Số lượng cùng kiểu `NUMERIC` thì có thể cộng.” | Phải kiểm tra **loại đại lượng và đơn vị**. |
| “Mã đơn vị có trong bảng tham chiếu nghĩa là dùng được cho mọi sản phẩm.” | Cần bảo vệ **đơn vị tương thích với loại đại lượng của sản phẩm**. |
| “Đơn giá VND có thể nhân với bất kỳ đơn vị nào.” | Đơn giá có đơn vị **VND/đơn vị số lượng**, phải quy đổi cho khớp. |
| “Hệ số quy đổi luôn là một phép nhân cố định.” | Một số phép đổi cần phần bù, lịch, quy cách sản phẩm hoặc điều kiện đo. |
| “Đánh dấu mã tham chiếu là không còn chọn được thì FK sẽ từ chối nó.” | FK vẫn chấp nhận mã tồn tại; hạn chế sử dụng phải thực thi bổ sung. |
| “Xóa mã cũ khỏi danh mục giúp dữ liệu sạch hơn.” | Có thể phá tham chiếu lịch sử; nên xét ngừng dùng và chính sách lưu lịch sử. |
| “Có bảng danh mục thì không cần chuẩn hóa dữ liệu nhập.” | Mã đầu vào vẫn cần được chuẩn hóa theo hợp đồng và kiểm tra phạm vi/nguồn. |
| “Các hệ thống đọc cùng bảng trạng thái luôn thấy cùng nghĩa theo thời gian.” | Quy tắc có thể đổi; báo cáo lịch sử đôi khi cần phiên bản và thời điểm hiệu lực. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Phân biệt `order_statuses`, `orders` và `order_status_history` theo loại dữ liệu. Vì sao không thể dùng một bảng thay thế tất cả chức năng của ba bảng?

**Câu 2.** Hai đơn đều có `status_code = 'DRAFT'` nhưng một đơn hiển thị “Nháp”, đơn kia hiển thị “Bản nháp”. Hãy đề xuất cách thiết kế tránh bất thường cập nhật.

**Câu 3.** `FOREIGN KEY (status_code) REFERENCES order_statuses(status_code)` có tự cấm chuyển thẳng từ `DRAFT` sang `SHIPPED` không?

**Câu 4.** Trong sơ đồ chuyển trạng thái của bài, từ `CONFIRMED` được phép sang các trạng thái nào? `SHIPPED` có phải trạng thái terminal không?

**Câu 5.** Khi câu `UPDATE` có kiểm tra `status_version` trả 0 hàng, có thể kết luận điều gì và không thể kết luận điều gì?

**Câu 6.** Vì sao cần ghi thay đổi trạng thái và lịch sử trong cùng giao dịch nếu quy tắc yêu cầu lịch sử đầy đủ?

**Câu 7.** Một sản phẩm được đánh dấu loại `MASS` nhưng dòng đơn ghi đơn vị `mL`. Hai khóa ngoại ghép trong ví dụ giúp phát hiện lỗi này thế nào?

**Câu 8.** Quy đổi `1250 g` sang `kg` nếu `g.to_base_factor = 0.001` và `kg.to_base_factor = 1`. Có thể dùng cùng công thức để quy đổi kg sang L không?

**Câu 9.** `quantity = 2` và `unit_price_vnd = 10000`. Cần biết thông tin gì trước khi kết luận thành tiền là 20.000 VND?

**Câu 10.** Một mã đơn vị còn xuất hiện trong dữ liệu lịch sử nhưng không nên dùng cho giao dịch mới. Vì sao xóa mã khỏi bảng tham chiếu có thể không thích hợp? Cần cơ chế gì để không chọn mã khi tạo mới?

**Câu 11.** “Một hộp có 12 chiếc” có nên được ghi thành hệ số toàn cục `box → pcs = 12` cho mọi sản phẩm không?

**Câu 12.** Khi tổng hợp số lượng từ nhiều đơn, có thể cộng trực tiếp `10 kg + 500 g + 2 L` không? Hãy đề xuất cách tổng hợp.

### Đáp án gợi ý

1. `order_statuses` là **dữ liệu tham chiếu**; `orders` là **dữ liệu giao dịch**; `order_status_history` là **dữ liệu sự kiện/lịch sử**. Chúng lưu các loại thông tin và quy tắc khác nhau.
2. Lưu nhãn chuẩn trong **bảng trạng thái**, chỉ lưu mã ở đơn rồi `JOIN` để hiển thị; nếu cần nhãn lịch sử trên chứng từ thì lưu ảnh chụp có mục đích riêng.
3. **Không.** Khóa ngoại chỉ kiểm tra mã tồn tại; cần thêm cơ chế thực thi quy tắc chuyển.
4. `CONFIRMED → SHIPPED` hoặc `CONFIRMED → CANCELLED`; `SHIPPED` là terminal trong ví dụ.
5. Lệnh **không cập nhật hàng nào**; có thể do mã không tồn tại, phiên bản không khớp hoặc cạnh chuyển không hợp lệ. Không thể tự kết luận nguyên nhân chỉ từ 0 hàng.
6. Tránh trạng thái đã đổi nhưng lịch sử chưa ghi (hoặc lịch sử có sự kiện mà trạng thái chưa đổi), bảo đảm hai thay đổi cùng thành công/thất bại.
7. Một FK bảo vệ `(product_id, kind_code)`, FK còn lại bảo vệ `(kind_code, quantity_unit_code)`; `mL` thuộc `VOLUME`, không khớp `MASS`.
8. `1250 × 0.001 / 1 = 1.25 kg`. **Không** quy đổi kg sang L bằng cùng bảng hệ số vì chúng thuộc hai loại đại lượng khác nhau.
9. Phải biết `quantity` dùng **đơn vị nào**, `unit_price_vnd` có nghĩa **VND trên đơn vị đó** hay trên đơn vị khác, và chính sách làm tròn.
10. Xóa có thể bị FK từ chối hoặc mất khả năng giải thích lịch sử; giữ mã và đánh dấu ngừng dùng, thực thi quy tắc không chọn mới ở luồng ghi hoặc DBMS.
11. **Không mặc định.** Quy cách đóng gói có thể khác theo sản phẩm, phiên bản và thời gian; cần mô hình riêng phù hợp.
12. Đổi `500 g = 0.5 kg` rồi có thể tổng khối lượng thành `10.5 kg`; `2 L` phải được tổng hợp **riêng theo thể tích**, trừ khi có quy tắc chuyển đổi đại lượng phù hợp.

## Ghi nhớ

- **Dữ liệu tham chiếu** xác định tập mã/đơn vị có kiểm soát; **dữ liệu giao dịch** sử dụng các mã đó; **lịch sử** ghi lại các thay đổi đã xảy ra.
- **FK đến danh mục** đảm bảo mã tồn tại, nhưng không tự thực thi **quy tắc chuyển trạng thái** hoặc **quy tắc ngừng sử dụng**.
- Cần phân biệt **trạng thái hiện tại, chuyển trạng thái hợp lệ, số phiên bản và nhật ký lịch sử**; mỗi phần giải quyết một vấn đề khác nhau.
- **Số lượng có ý nghĩa khi đi kèm loại đại lượng và đơn vị**; đơn giá cũng phải khớp đơn vị số lượng, và phép quy đổi phải tuân theo quy tắc được xác nhận.
- **Khóa ngoại ghép** có thể bảo vệ tính nhất quán giữa sản phẩm và đơn vị, trong khi **giao dịch và kiểm soát đồng thời** bảo vệ những bất biến nhiều bước.
- Thiết kế tốt phải tính tới **thay đổi danh mục, hiệu lực thời gian, dữ liệu lịch sử, ranh giới API và kho dữ liệu**, chứ không chỉ những hàng mẫu ban đầu.
