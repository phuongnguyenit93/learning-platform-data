# Sequence và cơ chế cấp giá trị định danh

> **Chương:** Đối tượng lược đồ  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao cần cơ chế cấp giá trị định danh?

Một bảng `customers` cần một mã ổn định cho mỗi khách hàng. Một bảng `orders` cần mã đơn hàng riêng. Nếu ứng dụng tự tính mã tiếp theo bằng cách đọc số lớn nhất hiện có rồi cộng một:

```sql
SELECT MAX(order_id) + 1
FROM orders;
```

thì hai request chạy gần như đồng thời có thể cùng đọc một giá trị lớn nhất và cùng tính ra một ID mới giống nhau. Một request có thể thất bại vì trùng khóa chính; nếu thiếu ràng buộc duy nhất, dữ liệu có thể bị sai.

Cơ sở dữ liệu cung cấp **sequence** (bộ sinh dãy) để cấp các giá trị theo một quy tắc xác định. Nhiều phiên làm việc có thể yêu cầu giá trị tiếp theo mà không cần tự phối hợp bằng cách đọc bảng rồi cộng một.

Ví dụ, một sequence tăng dần có thể cấp:

```text
1000, 1001, 1002, 1003, 1004, ...
```

Một bảng có thể dùng các giá trị này làm **khóa thay thế** (*surrogate key*), chẳng hạn `order_id` hoặc `invoice_id`. Sequence giúp cấp giá trị; **PRIMARY KEY/UNIQUE mới là ràng buộc bảo vệ tính duy nhất của dữ liệu**.

Cần phân biệt ba khái niệm:

- **Định danh (identifier):** giá trị dùng để nhận diện một bản ghi hoặc đối tượng.
- **Sequence:** đối tượng lược đồ chuyên cấp giá trị theo dãy.
- **Ràng buộc khóa:** quy tắc DBMS áp dụng trên cột/tổ hợp cột để bảo vệ tính duy nhất và định danh hàng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sequence là gì và vì sao không nên dùng `MAX(id) + 1` để cấp ID trong ứng dụng đồng thời.
2. Tạo, cấu hình, gọi và quản lý sequence bằng SQL.
3. Phân biệt `nextval`, `currval`, `lastval` và `setval` trong PostgreSQL.
4. Phân biệt sequence độc lập, `SERIAL` và cột `IDENTITY`.
5. Lấy ID vừa sinh một cách an toàn theo kết quả của lệnh ghi.
6. Giải thích vì sao sequence có thể có khoảng trống, không bảo đảm số thứ tự commit hoặc dãy liên tục.
7. Hiểu ảnh hưởng của `CACHE`, `CYCLE`, giới hạn dãy, quyền truy cập và đồng thời.
8. Chọn cơ chế định danh phù hợp, xử lý import dữ liệu và vận hành sequence khi hệ thống phát triển.

## 2. Sequence là đối tượng lược đồ

**Sequence** là một đối tượng cơ sở dữ liệu có trạng thái riêng, lưu thông tin về giá trị hiện tại và quy tắc tạo giá trị kế tiếp. Trong PostgreSQL, sequence có thể được tạo độc lập với bảng và được gọi bằng các hàm như `nextval()`.

Một sequence thường có các thuộc tính:

| Thuộc tính | Ý nghĩa |
|---|---|
| Tên và schema | Định danh đối tượng sequence trong cơ sở dữ liệu |
| Kiểu số | Ví dụ `smallint`, `integer` hoặc `bigint` |
| `START WITH` | Giá trị khởi đầu |
| `INCREMENT BY` | Bước tăng hoặc giảm |
| `MINVALUE` | Giá trị nhỏ nhất được phép |
| `MAXVALUE` | Giá trị lớn nhất được phép |
| `CACHE` | Số giá trị có thể được cấp phát trước để giảm chi phí truy cập |
| `CYCLE` / `NO CYCLE` | Có quay lại đầu dãy khi vượt giới hạn hay không |
| Trạng thái đã gọi | Phân biệt giá trị bắt đầu với giá trị đã được cấp |

Sequence là một **đối tượng lược đồ**, không phải một hàng dữ liệu thông thường. Gọi sequence không cần tạo một bản ghi tạm trong bảng ứng dụng. Nó có thể được dùng trong `DEFAULT` của cột, câu lệnh SQL, stored procedure hoặc một quy trình cấp mã riêng.

### 2.1. Sequence và cột chứa ID là hai thứ khác nhau

Ví dụ:

- `public.order_id_seq` là sequence.
- `public.orders.order_id` là cột lưu ID của từng đơn.
- `PRIMARY KEY (order_id)` là ràng buộc khóa chính.
- `DEFAULT nextval('public.order_id_seq')` là cơ chế lấy giá trị sequence khi không truyền ID.

Một sequence có thể cấp giá trị cho một hoặc nhiều cột, nhưng nếu dùng chung cho nhiều bảng, các bảng sẽ chia sẻ một dãy số. Điều đó có thể phù hợp với mã toàn hệ thống, nhưng thường không cần thiết nếu mỗi bảng có định danh riêng.

### 2.2. Sequence không tự tạo ràng buộc duy nhất

Giả sử sequence đã cấp 100, 101, 102. Nếu ứng dụng sau đó ghi thủ công `order_id = 101` lần nữa, sequence không tự ngăn cột nhận giá trị trùng. Nếu cột có `PRIMARY KEY` hoặc `UNIQUE`, DBMS từ chối hàng trùng; nếu không có, dữ liệu có thể trùng.

**Sequence sinh giá trị; constraint bảo vệ dữ liệu.** Hai cơ chế bổ sung nhau, không thay thế nhau.

## 3. Tạo và sử dụng sequence trong PostgreSQL

Bài học dùng cú pháp **PostgreSQL** để minh họa. Các hệ quản trị khác có cách tạo và gọi sequence riêng.

### 3.1. Tạo sequence tăng dần

```sql
CREATE SEQUENCE public.order_id_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1
    MINVALUE 1000
    NO MAXVALUE
    CACHE 20
    NO CYCLE;
```

Giải thích:

- Sequence dùng kiểu `BIGINT`.
- Giá trị đầu tiên được cấp là 1000.
- Mỗi lần lấy giá trị tiếp theo tăng 1.
- Giá trị không thấp hơn 1000.
- `NO MAXVALUE` dùng giới hạn tối đa mặc định theo kiểu số.
- `CACHE 20` cho phép DBMS dự trữ trước một nhóm giá trị nhằm giảm chi phí cấp phát.
- `NO CYCLE` không quay lại đầu dãy khi hết giới hạn.

Với một sequence tăng dần, nếu chạm giới hạn tối đa mà không có `CYCLE`, lần gọi tiếp theo sẽ báo lỗi thay vì tự quay về đầu.

### 3.2. Lấy giá trị tiếp theo bằng nextval

```sql
SELECT nextval('public.order_id_seq');
```

Lần gọi đầu tiên trên sequence mới trả 1000. Các lần gọi tiếp theo cấp 1001, 1002, 1003... nếu không có phiên khác hoặc thao tác quản trị làm thay đổi trạng thái sequence.

Mỗi lần gọi `nextval()` là một lần **lấy giá trị mới**. Nếu chỉ muốn xem giá trị đã được lấy trong phiên hiện tại mà không tăng sequence, dùng `currval()`.

### 3.3. Dùng sequence làm DEFAULT cho cột

```sql
CREATE TABLE public.orders (
    order_id BIGINT NOT NULL
        DEFAULT nextval('public.order_id_seq'),
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (order_id)
);
```

Khi thêm đơn mà không truyền `order_id`:

```sql
INSERT INTO public.orders (customer_id)
VALUES (42);
```

DBMS gọi `nextval('public.order_id_seq')` theo biểu thức mặc định và lưu giá trị vào cột `order_id`.

Nếu muốn truy xuất ID vừa tạo, nên dùng:

```sql
INSERT INTO public.orders (customer_id)
VALUES (42)
RETURNING order_id;
```

`RETURNING` trả ID của chính hàng vừa được chèn trong cùng thao tác. Đây là cách rõ ràng và đáng tin cậy trong PostgreSQL.

### 3.4. Gắn vòng đời sequence với cột

Sequence tạo riêng như ví dụ trên chưa mặc nhiên được quản lý theo vòng đời của cột. Có thể khai báo quan hệ sở hữu:

```sql
ALTER SEQUENCE public.order_id_seq
    OWNED BY public.orders.order_id;
```

Khi sequence được sở hữu bởi cột, quan hệ phụ thuộc lược đồ được DBMS ghi nhận. Ví dụ, khi cột hoặc bảng bị xóa theo thao tác phù hợp, sequence được sở hữu có thể được xử lý cùng vòng đời phụ thuộc đó. Cần hiểu quan hệ này trước khi dùng `DROP TABLE` hoặc `DROP SEQUENCE`.

**Lưu ý:** tên sequence trong biểu thức `DEFAULT` và đối tượng sequence được liên kết cần nhất quán. Không nên xóa sequence đang được cột dùng làm mặc định nếu chưa thay đổi schema hoặc xử lý dependency.

## 4. Các hàm sequence quan trọng trong PostgreSQL

PostgreSQL cung cấp một số hàm thường gặp để cấp và quan sát giá trị.

### 4.1. nextval: cấp giá trị mới

```sql
SELECT nextval('public.order_id_seq');
```

- Lấy giá trị kế tiếp theo cấu hình.
- Cập nhật trạng thái sequence.
- Có thể được nhiều session gọi đồng thời; DBMS bảo đảm mỗi lần gọi cấp một giá trị riêng theo cơ chế sequence.
- Việc gọi không chờ một hàng bảng ứng dụng được commit.

`nextval` là thao tác chính để sinh giá trị mới.

### 4.2. currval: xem giá trị gần nhất của một sequence trong session

```sql
SELECT currval('public.order_id_seq');
```

`currval` trả giá trị gần nhất mà **session hiện tại** đã lấy từ sequence chỉ định bằng `nextval`. Nếu session chưa gọi `nextval` cho sequence đó, PostgreSQL báo lỗi vì chưa có giá trị hiện tại trong session.

Một session có thể đang dùng sequence ở giá trị 1002 trong khi session khác đã cấp 1003 hoặc 1004. `currval` của session đầu vẫn phản ánh giá trị mà chính session đó đã lấy gần nhất, không phải giá trị mới nhất toàn hệ thống.

### 4.3. lastval: sequence được gọi gần nhất trong session

```sql
SELECT lastval();
```

`lastval()` trả giá trị của sequence mà session hiện tại **gọi `nextval` gần nhất**. Hàm này không yêu cầu tên sequence.

Điều đó có thể gây nhầm nếu một câu lệnh, trigger hoặc thao tác khác đã gọi sequence khác sau khi ID chính được cấp. Khi cần biết giá trị của một sequence cụ thể, `currval('tên_sequence')` rõ ràng hơn; trong lệnh chèn PostgreSQL, `RETURNING` thường còn tốt hơn.

### 4.4. setval: điều chỉnh trạng thái sequence

`setval` dùng để đặt lại trạng thái sequence, thường trong bảo trì hoặc đồng bộ dữ liệu sau import. Cú pháp:

```sql
SELECT setval('public.order_id_seq', 1500);
```

Với dạng hai tham số, sequence được đánh dấu là đã gọi tại 1500; lần `nextval` tiếp theo sẽ cấp giá trị kế tiếp theo bước tăng, ví dụ 1501 nếu `INCREMENT BY 1`.

Dạng ba tham số cho phép chỉ rõ trạng thái đã gọi:

```sql
-- Đặt trạng thái về 1500 và đánh dấu chưa gọi:
SELECT setval('public.order_id_seq', 1500, false);
```

Khi `is_called = false`, lần `nextval` tiếp theo trả chính giá trị đã đặt, tức 1500 trong ví dụ. Đây là khác biệt quan trọng khi khởi tạo hoặc đồng bộ dãy.

**Cảnh báo vận hành:** `setval` thay đổi trạng thái sequence ngay lập tức và thay đổi đó không được hoàn tác như một cập nhật bảng thông thường khi transaction rollback. Chỉ người có quyền và hiểu rõ dữ liệu hiện tại mới nên điều chỉnh sequence; không chạy tùy tiện trên hệ thống đang có ghi đồng thời.

### 4.5. So sánh các hàm

| Hàm | Mục đích | Có cấp giá trị mới? | Phạm vi trạng thái |
|---|---|---:|---|
| `nextval(seq)` | Lấy giá trị kế tiếp | Có | Toàn sequence |
| `currval(seq)` | Xem giá trị session lấy gần nhất từ sequence đó | Không | Session hiện tại |
| `lastval()` | Xem giá trị từ sequence được gọi gần nhất trong session | Không | Session hiện tại |
| `setval(seq, value)` | Đặt giá trị trạng thái sequence | Không phải thao tác cấp thông thường | Toàn sequence |
| `setval(seq, value, false)` | Đặt trạng thái để lần tiếp theo trả đúng value | Không phải thao tác cấp thông thường | Toàn sequence |

## 5. Sequence trong giao dịch: vì sao có khoảng trống?

Một hiểu lầm phổ biến là nghĩ rằng ID đã lấy sẽ được trả lại nếu transaction rollback. Với PostgreSQL, **các giá trị đã cấp bởi `nextval` không được hoàn lại khi transaction rollback**.

### 5.1. Ví dụ rollback vẫn tiêu thụ số

```sql
BEGIN;

SELECT nextval('public.order_id_seq');

ROLLBACK;
```

Giả sử câu `nextval` trả 1005. Dù transaction rollback, sequence vẫn đã tiến. Lần gọi tiếp theo có thể cấp 1006 (bỏ qua ảnh hưởng của session khác/cache trong ví dụ đơn giản).

Lý do: sequence được thiết kế để cấp giá trị đồng thời với chi phí thấp, không phải để tham gia rollback như một hàng dữ liệu thông thường. Việc hoàn lại một số đã cấp có thể tạo xung đột nếu một session khác đã lấy và dùng giá trị tiếp theo.

### 5.2. Các nguyên nhân thường gặp tạo khoảng trống

- Một transaction lấy ID rồi rollback.
- Một thao tác insert thất bại sau khi giá trị mặc định đã được gọi.
- `INSERT ... ON CONFLICT DO NOTHING` vẫn có thể đã tiêu thụ giá trị sequence trước khi phát hiện xung đột.
- Một hàng đã được tạo rồi sau đó bị xóa.
- Sequence dùng `CACHE` và DBMS dừng bất thường, một số giá trị đã dự trữ nhưng chưa dùng có thể bị bỏ qua khi khởi động lại.
- Người quản trị dùng `setval` hoặc thay đổi cấu hình dãy.
- Một ứng dụng lấy giá trị trước nhưng không bao giờ dùng để ghi bản ghi.

**Khoảng trống không tự chứng minh dữ liệu bị mất.** Nó là đặc tính bình thường của sequence.

### 5.3. Không dùng sequence cho số chứng từ bắt buộc liên tục

Sequence phù hợp với khóa kỹ thuật cần duy nhất, nhưng **không bảo đảm một dãy liên tục không có số thiếu**. Nếu nghiệp vụ pháp lý hoặc kiểm toán yêu cầu số chứng từ liên tục theo một quy tắc cụ thể, cần phân tích yêu cầu chuyên biệt, phạm vi đánh số, xử lý hủy và giao dịch tuần tự hóa. Không nên dùng một sequence thông thường rồi giả định nó bảo đảm không có khoảng trống.

Cũng cần phân biệt:
- **ID kỹ thuật:** dùng để tham chiếu bản ghi; có thể có khoảng trống.
- **Số chứng từ nghiệp vụ:** có thể phải theo quy tắc phát hành, hủy, lưu vết riêng.
- **Thứ tự thời gian:** sequence không phải đồng hồ và không đảm bảo thứ tự commit.

## 6. Sequence và truy cập đồng thời

Một lý do quan trọng để dùng sequence là nhiều transaction có thể cần ID cùng lúc.

### 6.1. Hai session yêu cầu giá trị

Giả sử sequence đang ở gần 2000:

```text
Session A                 Sequence                  Session B
    |                         |                         |
    |---- nextval() --------->|                         |
    |<------- 2000 -----------|                         |
    |                         |<-------- nextval() -----|
    |                         |--------- 2001 --------->|
    |                         |                         |
    |---- INSERT order 2000   |   INSERT order 2001 ----|
```

Mỗi lời gọi `nextval` cấp một giá trị khác nhau mà không yêu cầu hai session cùng đọc `MAX(id)` rồi tự tính. Đây là cơ chế cấp phát đồng thời an toàn của sequence.

### 6.2. Cấp số khác thứ tự commit

Giả sử:

1. Transaction A lấy ID 2002 rồi thực hiện thêm công việc.
2. Transaction B lấy ID 2003 và commit trước.
3. Transaction A commit sau.

Kết quả có thể có hàng ID 2003 được commit trước hàng ID 2002. Vì vậy:

> **ID tăng dần không đồng nghĩa với thứ tự commit hoặc thứ tự nghiệp vụ.**

Không dùng `ORDER BY id` như bằng chứng tuyệt đối về thời điểm tạo hoặc thời điểm thanh toán. Nếu cần thứ tự nghiệp vụ, lưu timestamp/sự kiện phù hợp và định nghĩa quy tắc sắp xếp rõ ràng; timestamp cũng cần xem xét nguồn đồng hồ và độ chính xác.

### 6.3. Sequence không loại bỏ nhu cầu về khóa chính

Dù sequence có cấp các giá trị khác nhau, cột ID vẫn nên có:

```sql
PRIMARY KEY (order_id)
```

Ràng buộc này bảo vệ dữ liệu khi:
- Import dữ liệu thủ công có ID đã tồn tại.
- Một chương trình ghi trực tiếp ID.
- Sequence bị đặt sai hoặc đồng bộ không đúng.
- Một migration chuyển dữ liệu từ hệ thống khác.

Sequence giúp cấp phát; khóa chính bảo vệ tính toàn vẹn.

## 7. CACHE, CYCLE và giới hạn dãy

Các tham số sequence ảnh hưởng hiệu năng, độ rộng dãy và hành vi khi đạt giới hạn.

### 7.1. CACHE: dự trữ trước giá trị

```sql
CREATE SEQUENCE public.event_id_seq
    AS BIGINT
    START WITH 1
    INCREMENT BY 1
    CACHE 50
    NO CYCLE;
```

Với `CACHE 50`, DBMS có thể dự trữ trước một nhóm giá trị cho sequence thay vì phải cập nhật trạng thái bền vững cho từng lần lấy. Điều này có thể giảm chi phí khi nhiều session cấp ID liên tục.

Nhưng cache cũng có hệ quả:

- Khi DBMS dừng bất thường, các giá trị đã dự trữ nhưng chưa dùng có thể bị bỏ qua.
- Quan sát giá trị sequence có thể không phản ánh chính xác giá trị đã được một session cụ thể dùng gần nhất.
- Việc cấp phát giữa nhiều session không tạo ra một thứ tự commit toàn cục.
- Giá trị cache càng lớn, việc bỏ qua một đoạn giá trị chưa dùng khi khởi động lại có thể càng rõ.

`CACHE 1` giảm lượng giá trị dự trữ trước, nhưng **không làm sequence gapless** vì rollback, lỗi insert và xóa hàng vẫn tạo khoảng trống.

### 7.2. CYCLE: quay lại đầu dãy

```sql
CREATE SEQUENCE public.temporary_slot_seq
    START WITH 1
    INCREMENT BY 1
    MINVALUE 1
    MAXVALUE 5
    CYCLE;
```

Khi vượt quá 5, sequence có thể quay về đầu dãy theo cấu hình. Điều này chỉ phù hợp khi **giá trị được tái sử dụng là chủ ý**, chẳng hạn một vòng số tạm trong quy trình không yêu cầu duy nhất vĩnh viễn.

Không nên dùng `CYCLE` cho khóa chính của bảng lưu lâu dài nếu các ID cũ vẫn tồn tại. Khi sequence quay lại 1, DBMS có thể cấp lại giá trị đã dùng; `PRIMARY KEY` sẽ từ chối insert trùng. Nếu không có khóa duy nhất, dữ liệu có thể bị nhập nhằng.

### 7.3. MINVALUE, MAXVALUE và kiểu số

Sequence có thể dùng kiểu `SMALLINT`, `INTEGER` hoặc `BIGINT` trong PostgreSQL. Phạm vi kiểu số và giá trị min/max cần đủ lớn cho vòng đời dự kiến.

Một sequence tăng dần có thể chạm `MAXVALUE`; sequence giảm dần có thể chạm `MINVALUE`. Với `NO CYCLE`, DBMS báo lỗi khi không còn giá trị hợp lệ.

Trước khi thiết kế, hãy ước tính:
- Số ID cần cấp mỗi giây/ngày/năm.
- Thời gian lưu dữ liệu.
- Có nhiều tenant hoặc hệ thống dùng chung dãy không.
- Có import ID từ hệ khác không.
- Có cần khả năng mở rộng kiểu từ `INTEGER` lên `BIGINT` không.

Đừng chờ đến khi sequence gần cạn mới lập kế hoạch chuyển kiểu.

## 8. SERIAL và BIGSERIAL: cách viết rút gọn kiểu cũ trong PostgreSQL

PostgreSQL có các pseudo-type:

- `SMALLSERIAL`
- `SERIAL`
- `BIGSERIAL`

Ví dụ:

```sql
CREATE TABLE legacy_orders (
    order_id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`BIGSERIAL` không phải một kiểu số hoàn toàn riêng biệt được lưu trong mỗi hàng. Nó là cách viết rút gọn để PostgreSQL tạo cột số nguyên lớn, sequence liên quan và giá trị mặc định gọi sequence đó.

Về khái niệm, cấu trúc tương đương gần như:

```sql
CREATE SEQUENCE legacy_orders_order_id_seq AS BIGINT;

CREATE TABLE legacy_orders (
    order_id BIGINT NOT NULL
        DEFAULT nextval('legacy_orders_order_id_seq'),
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (order_id)
);

ALTER SEQUENCE legacy_orders_order_id_seq
    OWNED BY legacy_orders.order_id;
```

Đây là diễn giải cấu trúc để học, không phải lời khuyên tạo đồng thời cả hai cách trên cùng một bảng. Dùng `BIGSERIAL` thì PostgreSQL đã tạo các thành phần liên quan.

### 8.1. SERIAL có tự động tạo PRIMARY KEY không?

Không. `SERIAL`/`BIGSERIAL` tạo cơ chế cấp giá trị mặc định và cột tương ứng, nhưng **không tự biến cột thành khóa chính**. Cần khai báo `PRIMARY KEY` hoặc `UNIQUE` khi thiết kế yêu cầu.

Ví dụ:

```sql
CREATE TABLE sample_records (
    record_id BIGSERIAL,
    description TEXT
);
```

Cột `record_id` có giá trị mặc định lấy từ sequence, nhưng schema trên chưa khai báo khóa chính. Nếu cần định danh duy nhất, phải sửa thiết kế.

### 8.2. Khi nào dùng SERIAL?

`SERIAL` xuất hiện nhiều trong schema PostgreSQL cũ và vẫn có thể gặp trong dự án hiện hữu. Khi đọc mã, hiểu rằng đằng sau là sequence là đủ để quản lý và điều tra.

Với schema mới, có thể cân nhắc cột `IDENTITY` theo chuẩn SQL được PostgreSQL hỗ trợ; phần sau giải thích sự khác nhau. Không cần đổi schema đang ổn định chỉ vì thấy pseudo-type cũ, nếu không có mục tiêu migration rõ ràng.

## 9. Cột IDENTITY: cơ chế định danh tích hợp vào cột

PostgreSQL hỗ trợ **identity column** theo chuẩn SQL. Cột được đánh dấu là identity sẽ tự lấy giá trị từ một sequence nội bộ do DBMS quản lý.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);
```

Khi chèn khách hàng không truyền ID:

```sql
INSERT INTO customers (customer_name)
VALUES ('Mai Anh')
RETURNING customer_id;
```

DBMS tự cấp ID.

### 9.1. GENERATED ALWAYS AS IDENTITY

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`GENERATED ALWAYS` có nghĩa thông thường DBMS tự sinh giá trị. Nếu cố truyền một giá trị `order_id` tường minh, PostgreSQL từ chối trừ khi câu lệnh dùng cơ chế ghi đè được cho phép, chẳng hạn `OVERRIDING SYSTEM VALUE` trong thao tác import có chủ đích.

Ví dụ cú pháp:

```sql
INSERT INTO orders (order_id, customer_id)
OVERRIDING SYSTEM VALUE
VALUES (9000, 42);
```

Đây là thao tác đặc biệt; phải kiểm soát quyền, dữ liệu trùng và trạng thái sequence sau import.

### 9.2. GENERATED BY DEFAULT AS IDENTITY

```sql
CREATE TABLE imported_orders (
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`GENERATED BY DEFAULT` cho phép DBMS sinh ID nếu không truyền, nhưng cũng chấp nhận ID tường minh được cung cấp trong lệnh insert. Cách này hữu ích khi nạp dữ liệu có ID đã có từ nguồn khác, nhưng phải tránh trùng và đồng bộ sequence với các ID đã nhập.

### 9.3. So sánh ALWAYS và BY DEFAULT

| Đặc điểm | `GENERATED ALWAYS` | `GENERATED BY DEFAULT` |
|---|---|---|
| Không truyền ID | DBMS tự sinh | DBMS tự sinh |
| Truyền ID tường minh | Thông thường bị từ chối | Được chấp nhận |
| Phù hợp | Muốn DBMS kiểm soát việc cấp ID thường ngày | Có quy trình nhập ID thủ công/di chuyển dữ liệu |
| Rủi ro cần quản lý | Cần cú pháp override cho import đặc biệt | ID thủ công có thể trùng hoặc vượt sequence |

Trong cả hai trường hợp, cột identity **không tự thay thế** ràng buộc `PRIMARY KEY`/`UNIQUE`. Ví dụ DDL có `PRIMARY KEY` vì yêu cầu định danh hàng.

### 9.4. Identity có phải sequence không?

Trong PostgreSQL, identity column được triển khai dựa trên một sequence gắn với cột. Tuy nhiên, người dùng thao tác identity thông qua cú pháp `GENERATED ... AS IDENTITY` và DBMS quản lý quan hệ nội bộ. Nó khác cách tự tạo sequence độc lập rồi tự đặt `DEFAULT nextval(...)`.

Khi quản trị, có thể tra sequence liên quan bằng:

```sql
SELECT pg_get_serial_sequence('public.customers', 'customer_id');
```

Tên hàm có chữ “serial” nhưng PostgreSQL dùng nó để tìm sequence gắn với cột serial hoặc identity.

## 10. Lấy ID vừa sinh đúng cách

Một lỗi thiết kế phổ biến là thêm một hàng xong truy vấn:

```sql
SELECT MAX(order_id)
FROM orders;
```

Cách này **không an toàn** để lấy ID vừa sinh của session hiện tại. Một session khác có thể đã thêm đơn mới sau thao tác insert của bạn; giá trị MAX khi đó có thể thuộc về người khác.

### 10.1. PostgreSQL: INSERT ... RETURNING

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id;
```

Đây thường là lựa chọn tốt nhất trong PostgreSQL: kết quả trả về gắn với chính hàng vừa được insert.

Có thể lấy nhiều cột:

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id, created_at;
```

### 10.2. currval trong cùng session

Nếu ứng dụng đã gọi `nextval` hoặc insert vào cột mặc định dùng sequence, có thể dùng `currval('sequence_name')` trong **cùng session/connection**:

```sql
SELECT currval('public.order_id_seq');
```

Nhưng lưu ý:

- Phải có lần `nextval` trước đó trong chính session cho sequence đó.
- Một connection pool có thể cấp connection khác ở lần truy vấn kế tiếp nếu ứng dụng không giữ cùng connection.
- Trigger hoặc thao tác phụ có thể gọi sequence khác; `lastval()` khi đó có thể không phải ID bạn cần.
- `RETURNING` thường rõ ràng và tránh phải phụ thuộc một câu truy vấn tiếp theo.

### 10.3. Mỗi DBMS có cách lấy ID khác nhau

| DBMS | Cơ chế thường gặp |
|---|---|
| PostgreSQL | `INSERT ... RETURNING id`; `currval(sequence)` nếu cần |
| MySQL | `AUTO_INCREMENT` và `LAST_INSERT_ID()` trong cùng connection |
| SQL Server | `OUTPUT INSERTED.id`; cột `IDENTITY` |
| Oracle | Sequence `sequence_name.NEXTVAL`, `CURRVAL`; identity column ở phiên bản phù hợp |
| SQLite | `INTEGER PRIMARY KEY` gắn với rowid và hàm/giá trị ID vừa insert theo connection |

Không sao chép hàm lấy ID của một DBMS sang DBMS khác nếu chưa kiểm tra cú pháp và phạm vi session.

## 11. Đồng bộ sequence sau khi import hoặc nạp ID thủ công

Giả sử bảng `orders` đã có các ID 1000, 1001, 1002 được nạp từ hệ thống cũ, trong khi sequence nội bộ vẫn đang ở 1000. Nếu để ứng dụng tiếp tục insert, sequence có thể cấp một giá trị đã tồn tại và vi phạm khóa chính.

### 11.1. Kiểm tra ID lớn nhất

```sql
SELECT MAX(order_id) AS current_max_id
FROM public.orders;
```

Đây là truy vấn **chẩn đoán dữ liệu đã lưu**, không phải cách cấp ID cho insert thường ngày.

### 11.2. Đồng bộ sequence với dữ liệu hiện tại

Với cột sequence/identity trong PostgreSQL, có thể dùng hàm `pg_get_serial_sequence` và `setval` để đặt sequence theo giá trị lớn nhất đã có. Ví dụ cho bảng có cột `order_id`:

```sql
SELECT setval(
    pg_get_serial_sequence('public.orders', 'order_id'),
    COALESCE((SELECT MAX(order_id) FROM public.orders), 1),
    EXISTS (SELECT 1 FROM public.orders)
);
```

Ý nghĩa trong trường hợp sequence tăng dần bắt đầu từ 1:

- Nếu bảng có dữ liệu, đặt sequence tại ID lớn nhất và đánh dấu đã gọi; lần tiếp theo sẽ cấp số sau giá trị lớn nhất.
- Nếu bảng rỗng, đặt giá trị 1 nhưng đánh dấu chưa gọi; lần tiếp theo trả 1.

**Đây là ví dụ cho cấu hình bắt đầu từ 1, tăng 1.** Nếu sequence có start/min/increment khác, phải tính giá trị khởi tạo phù hợp. Cũng cần kiểm tra tên sequence trả về và quyền thao tác.

### 11.3. Vì sao phải bảo trì trong thời điểm có kiểm soát?

Nếu ứng dụng vẫn insert đồng thời trong lúc quản trị viên đọc MAX và đặt sequence, một request có thể lấy ID trong khoảng giữa hai bước. Điều chỉnh sai thời điểm có thể gây trùng hoặc làm bỏ qua một dải giá trị không cần thiết.

Quy trình import thực tế nên:
1. Xác định bảng và sequence/identity chính xác.
2. Ngăn hoặc điều phối đường ghi trong thời gian nạp và đồng bộ.
3. Kiểm tra trùng ID, giá trị NULL và các FK liên quan.
4. Nạp dữ liệu có chủ đích, dùng cú pháp override nếu identity `ALWAYS`.
5. Đồng bộ sequence sau khi nạp.
6. Kiểm thử một insert mới và xác nhận ID không trùng.
7. Mở lại luồng ghi và giám sát lỗi unique.

Không chạy đoạn `setval` trên một bảng đang ghi không kiểm soát chỉ vì thấy ID thủ công vừa được thêm.

## 12. Sequence và IDENTITY trong thiết kế khóa

Một cột ID tự sinh thường được dùng làm **khóa thay thế** thay vì dùng một thuộc tính nghiệp vụ có thể thay đổi.

Ví dụ:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL
);
```

- `product_id` là định danh nội bộ ổn định.
- `sku` là mã nghiệp vụ, có thể được in ra, nhập vào hoặc thay đổi theo chính sách.
- PK dùng `product_id` để tham chiếu từ bảng khác.
- `UNIQUE(sku)` bảo vệ mã SKU không trùng.

### 12.1. ID kỹ thuật không phải dữ liệu bí mật

Không nên dùng một ID sequence khó đoán làm **mã xác thực hoặc bằng chứng quyền truy cập**. Nếu API cho phép đọc `/orders/1001`, việc người dùng đoán `/orders/1002` không được phép truy cập dữ liệu đơn khác. Backend vẫn phải kiểm tra danh tính và quyền trên từng đối tượng.

Sequence tăng dần thường dễ đoán. Đây không phải lỗi của sequence; nó chỉ không được thiết kế làm cơ chế bảo mật.

### 12.2. Sequence và UUID

Hai cơ chế định danh có những đặc điểm khác nhau:

| Tiêu chí | Sequence số nguyên | UUID |
|---|---|---|
| Kích thước thường gặp | 4 hoặc 8 byte tùy kiểu | 16 byte |
| Nơi cấp | Thường do DBMS cấp từ sequence | Có thể tạo ở DB, ứng dụng hoặc dịch vụ |
| Tính duy nhất | Sequence cấp giá trị riêng; PK/UNIQUE bảo vệ cột | Xác suất va chạm rất thấp với UUID đúng chuẩn, vẫn nên có constraint |
| Khả năng cấp độc lập nhiều node | Cần cấu hình dãy/DB trung tâm hoặc phân vùng | Có thể tạo độc lập ở nhiều node |
| Tính dễ đoán | Thường dễ đoán nếu tăng dần | Khó đoán hơn với UUID ngẫu nhiên nhưng không thay thế phân quyền |
| Kích thước chỉ mục | Thường nhỏ hơn | Thường lớn hơn |
| Thứ tự vật lý | Giá trị tăng có thể hỗ trợ locality, tùy DB/index | UUID ngẫu nhiên có thể phân tán vị trí; UUIDv7 có đặc tính sắp xếp theo thời gian hơn |

Lựa chọn phụ thuộc yêu cầu: định danh nội bộ, nhiều node, kích thước chỉ mục, khả năng import, mức độ lộ ID và công nghệ đang dùng. Không có quy tắc “sequence luôn tốt hơn UUID” hoặc ngược lại.

## 13. Quyền và quản trị sequence

Sequence là đối tượng lược đồ có quyền riêng. Trong PostgreSQL, quyền thao tác sequence không hoàn toàn đồng nhất với quyền thao tác bảng.

Ví dụ cấp quyền dùng sequence cho role ứng dụng:

```sql
GRANT USAGE ON SEQUENCE public.order_id_seq TO app_writer;
```

Role cần được cấp đúng quyền theo thao tác thực tế. Một role chỉ được phép insert vào bảng nhưng không có quyền cần thiết trên sequence dùng trong biểu thức mặc định có thể gặp lỗi khi insert.

Các quyền sequence của PostgreSQL gồm những quyền như `USAGE`, `SELECT` và `UPDATE` với ý nghĩa cụ thể theo từng hàm. Hãy áp dụng nguyên tắc **least privilege**: chỉ cấp quyền cần thiết, không cấp quyền điều chỉnh sequence cho tài khoản ứng dụng thông thường nếu không có lý do.

### 13.1. Schema và search_path

Nếu dùng tên không kèm schema:

```sql
SELECT nextval('order_id_seq');
```

PostgreSQL cần phân giải tên sequence qua cơ chế tìm kiếm schema/đối tượng của session. Hai schema có thể có sequence cùng tên; điều này dễ gây nhầm hoặc rủi ro phân giải sai.

Với mã vận hành và migration quan trọng, nên dùng tên đủ schema như:

```sql
SELECT nextval('public.order_id_seq');
```

Cần quản lý quyền tạo/sửa đối tượng trong schema, `search_path` và quyền trên sequence, đặc biệt khi nhiều ứng dụng/tenant dùng chung database.

### 13.2. DROP, ALTER và dependency

Các thao tác thường gặp:

```sql
ALTER SEQUENCE public.order_id_seq
    INCREMENT BY 1
    CACHE 50
    NO CYCLE;
```

```sql
DROP SEQUENCE public.order_id_seq;
```

Không được xóa sequence đang được cột dùng làm `DEFAULT nextval(...)` hoặc được đối tượng khác tham chiếu mà chưa xử lý dependency. DBMS có thể từ chối thao tác do phụ thuộc; dùng `CASCADE` một cách thiếu kiểm soát có thể xóa thêm đối tượng liên quan.

Trước khi thay đổi:
- Xác định cột nào đang sử dụng sequence.
- Xem sequence có thuộc sở hữu của cột không.
- Xác định default/identity và các dependency.
- Lên kế hoạch migration, quyền và thời gian ảnh hưởng.
- Kiểm thử rollback/khôi phục theo môi trường.

### 13.3. Quan sát trạng thái và theo dõi cạn dãy

Người vận hành cần biết:
- Kiểu số và min/max.
- Increment, cache, cycle.
- Giá trị đã cấp/giới hạn còn lại theo metadata DBMS.
- Có import ID thủ công hoặc setval không.
- Tốc độ cấp phát và thời gian dự kiến chạm giới hạn.
- Các lỗi insert do trùng hoặc hết dãy.

Các view hệ thống PostgreSQL như `pg_sequences` cung cấp metadata sequence. Quyền hiển thị và giá trị last_value có thể phụ thuộc trạng thái/cấu hình; không nên đọc một con số rồi xem đó là số ID đã commit lớn nhất của bảng.

## 14. Sequence và SERIAL/IDENTITY trong các DBMS khác

Tên khái niệm gần nhau nhưng cú pháp và chi tiết vận hành khác nhau.

| DBMS | Cơ chế phổ biến | Cách gọi/cấp phát minh họa |
|---|---|---|
| PostgreSQL | Sequence độc lập, `SERIAL`, identity column | `nextval('seq')`; `GENERATED ... AS IDENTITY` |
| Oracle | Sequence độc lập, identity column | `seq_name.NEXTVAL`, `seq_name.CURRVAL` |
| SQL Server | Sequence độc lập, identity column | `NEXT VALUE FOR seq_name`; `IDENTITY` |
| MySQL | `AUTO_INCREMENT` cho cột | Giá trị tự tăng của cột; `LAST_INSERT_ID()` theo connection |
| SQLite | `INTEGER PRIMARY KEY` gắn với rowid; tùy chọn `AUTOINCREMENT` | Cơ chế rowid của SQLite, không tương đương đầy đủ một sequence độc lập |

### 14.1. SQL Server: CREATE SEQUENCE

Ví dụ khái niệm:

```sql
CREATE SEQUENCE dbo.order_id_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1;

SELECT NEXT VALUE FOR dbo.order_id_seq;
```

SQL Server có đối tượng sequence độc lập và cú pháp `NEXT VALUE FOR`, khác hàm `nextval()` của PostgreSQL.

### 14.2. Oracle: NEXTVAL và CURRVAL

Ví dụ:

```sql
CREATE SEQUENCE order_id_seq
    START WITH 1000
    INCREMENT BY 1
    NOCYCLE;

SELECT order_id_seq.NEXTVAL
FROM dual;
```

Oracle dùng cú pháp thuộc tính sequence như `NEXTVAL`/`CURRVAL`. Các chi tiết cache, order, quyền và identity cần xem theo phiên bản Oracle cụ thể.

### 14.3. MySQL: AUTO_INCREMENT

Ví dụ:

```sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (order_id)
);
```

MySQL thường dùng `AUTO_INCREMENT` cho cột số tự tăng thay vì một sequence object độc lập như PostgreSQL/Oracle/SQL Server. Hành vi cấp ID, reset, đồng thời và khoảng trống phụ thuộc engine, cấu hình và phiên bản.

### 14.4. SQLite: rowid và AUTOINCREMENT

Trong SQLite, `INTEGER PRIMARY KEY` thường là bí danh của `rowid`. Từ khóa `AUTOINCREMENT` có ngữ nghĩa riêng về việc không tái sử dụng một số rowid đã từng được dùng theo quy tắc SQLite, nhưng có chi phí bổ sung; nó **không phải** một lời hứa về dãy không có khoảng trống.

Không nên sao chép nguyên khái niệm sequence của PostgreSQL sang SQLite hoặc MySQL rồi kỳ vọng hành vi giống hệt.

## 15. Những hiểu lầm và lỗi thường gặp

**“Sequence là khóa chính.”** Không. Sequence là bộ cấp giá trị; khóa chính là constraint trên cột hoặc tổ hợp cột.

**“Dùng sequence thì không thể có ID trùng.”** Sequence cấp các giá trị khác nhau trong hoạt động bình thường, nhưng ID thủ công, đồng bộ sai, cycle hoặc cấu hình khác vẫn có thể tạo va chạm. Cần PK/UNIQUE.

**“Rollback sẽ trả lại ID.”** Không với PostgreSQL sequence. Giá trị đã cấp vẫn bị tiêu thụ.

**“ID tăng dần là thứ tự commit.”** Không. Một transaction lấy ID trước có thể commit sau transaction lấy ID tiếp theo.

**“MAX(id) + 1 là cách lấy ID vừa tạo.”** Không an toàn khi nhiều session ghi đồng thời. Dùng `RETURNING`, cơ chế ID của DBMS hoặc API đúng phạm vi session.

**“currval trả số lớn nhất hiện tại của toàn DB.”** Không. Nó trả giá trị session hiện tại đã lấy gần nhất từ sequence được chỉ định.

**“lastval luôn là ID của hàng vừa insert.”** Không. Một trigger hoặc thao tác khác trong cùng session có thể đã gọi sequence khác.

**“CACHE 1 bảo đảm không có khoảng trống.”** Không. Rollback, lỗi, xóa hàng và các nguyên nhân khác vẫn tạo gap.

**“CYCLE an toàn cho khóa chính.”** Không nếu các giá trị cũ vẫn tồn tại; sequence có thể cấp lại số cũ và PK từ chối.

**“SERIAL tự tạo PRIMARY KEY.”** Không. Phải khai báo PK/UNIQUE nếu cần bảo vệ tính duy nhất.

**“IDENTITY và sequence thủ công hoàn toàn giống nhau.”** Identity tích hợp vào cột và DBMS quản lý sequence nội bộ; sequence độc lập có thể được dùng linh hoạt hơn nhưng cần quản lý quan hệ default/ownership.

**“ID khó đoán là bảo mật.”** Không. Sequence thường dự đoán được; API phải kiểm tra quyền trên từng đối tượng.

**“Đổi sequence lên MAX(id) là thao tác vô hại.”** Có thể gây race nếu vẫn có insert đồng thời; cần quy trình bảo trì và xác minh.

**“Sequence là số chứng từ liên tục.”** Không. Nếu nghiệp vụ yêu cầu số liên tục hoặc kiểm toán đặc biệt, cần thiết kế đánh số riêng theo yêu cầu đã được phê duyệt.

## 16. Quy trình thiết kế và vận hành một cột định danh

Khi thiết kế cột ID tự sinh, hãy trả lời lần lượt:

1. **Định danh gì?** Một khách hàng, đơn hàng, sự kiện hay dòng chi tiết?
2. **Phạm vi duy nhất?** Toàn bảng, tenant, tổ chức, kỳ hay một phân vùng?
3. **Loại khóa?** Khóa thay thế hay khóa nghiệp vụ tự nhiên?
4. **Cơ chế cấp?** Identity, sequence độc lập, UUID hoặc cơ chế khác?
5. **Quy tắc duy nhất?** PK/UNIQUE nào bảo vệ cột?
6. **Có cần ID thủ công?** Import, migration và dữ liệu đồng bộ có yêu cầu không?
7. **Dãy số?** Kiểu số, start, increment, min/max, cache, cycle?
8. **Đồng thời?** Nhiều ứng dụng/node có thể cấp cùng lúc không?
9. **Lấy ID?** Dùng RETURNING/OUTPUT/API của DBMS hay session function?
10. **Khoảng trống có chấp nhận?** Nếu không, có yêu cầu nghiệp vụ đặc biệt nào?
11. **Quyền và vòng đời?** Ai được gọi, đặt lại, alter hoặc drop sequence?
12. **Vận hành?** Ai theo dõi cạn dãy, import, lệch sequence và lỗi trùng?

### 16.1. Ví dụ quyết định thiết kế

Một hệ thống bán hàng dùng PostgreSQL, bảng `orders` cần ID nội bộ:
- Không cần ID liên tục.
- Có thể có rollback và retry.
- Một DB cấp ID cho nhiều transaction đồng thời.
- Đôi khi cần import dữ liệu lịch sử có ID cũ.
- Cần lấy ID mới ngay sau insert.

Một thiết kế hợp lý:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Luồng thông thường:

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id;
```

Luồng import đặc biệt cần quyền và quy trình được kiểm soát:

```sql
INSERT INTO orders (order_id, customer_id)
OVERRIDING SYSTEM VALUE
VALUES (9000, 42);
```

Sau khi import, đồng bộ sequence nội bộ với dữ liệu đã nạp theo quy trình maintenance thích hợp; không tiếp tục insert bình thường cho tới khi đã kiểm tra không có nguy cơ trùng ID.

## 17. Tự luyện tập

### Bài 1. Phân biệt ba đối tượng

Một bảng có cột `order_id` dùng `nextval('order_seq')` và khai báo `PRIMARY KEY`. **Đâu là sequence, đâu là cột dữ liệu và đâu là constraint?**

*Đáp án:* `order_seq` là sequence; `orders.order_id` là cột lưu giá trị; `PRIMARY KEY(order_id)` là constraint.

### Bài 2. Vì sao MAX + 1 nguy hiểm?

Hai session cùng đọc `MAX(order_id)=50` rồi tính ID 51. Điều gì có thể xảy ra?

*Đáp án:* Cả hai có thể cố insert ID 51. Một insert bị PK/UNIQUE từ chối hoặc dữ liệu trùng nếu không có constraint. Sequence cấp giá trị đồng thời tránh kiểu phối hợp thủ công này.

### Bài 3. nextval và rollback

Transaction gọi `nextval` được 100 rồi rollback. Lần gọi tiếp theo có nhất thiết trả lại 100 không?

*Đáp án:* Không. Giá trị đã cấp không được hoàn lại; với sequence tăng 1, ví dụ đơn giản lần tiếp theo sẽ là 101 nếu không có session khác hoặc thao tác thay đổi trạng thái.

### Bài 4. currval

Một session chưa từng gọi `nextval('order_seq')`. Gọi `currval('order_seq')` có kết quả gì?

*Đáp án:* PostgreSQL báo lỗi vì session chưa có giá trị hiện tại cho sequence đó.

### Bài 5. lastval

Một trigger gọi sequence `audit_id_seq` sau khi lệnh insert chính đã gọi `order_id_seq`. `lastval()` có thể trả sequence nào?

*Đáp án:* Sequence được gọi `nextval` gần nhất trong session, có thể là `audit_id_seq`. Dùng `RETURNING order_id` để lấy ID của hàng chính xác.

### Bài 6. SERIAL có tự tạo PK không?

DDL `id BIGSERIAL` có bảo đảm giá trị duy nhất ở cấp constraint không?

*Đáp án:* Không. Nó tạo cơ chế cấp giá trị từ sequence; cần `PRIMARY KEY` hoặc `UNIQUE` để bảo vệ tính duy nhất.

### Bài 7. Identity ALWAYS và BY DEFAULT

Khi import ID tường minh, hai chế độ khác nhau thế nào?

*Đáp án:* `GENERATED ALWAYS` thường từ chối giá trị tường minh nếu không dùng cơ chế override phù hợp; `GENERATED BY DEFAULT` cho phép giá trị được cung cấp. Cả hai cần kiểm tra trùng và đồng bộ sequence sau import.

### Bài 8. CACHE 1

Nếu cấu hình `CACHE 1`, sequence có bảo đảm không gap không?

*Đáp án:* Không. Rollback, lỗi insert, xóa hàng, conflict và thao tác quản trị vẫn có thể tạo khoảng trống.

### Bài 9. CYCLE với PK

Sequence `MINVALUE 1 MAXVALUE 5 CYCLE` đang cấp ID cho bảng lưu lâu dài. Sau khi đã dùng ID 1–5, điều gì có thể xảy ra?

*Đáp án:* Sequence có thể quay về 1. Nếu hàng cũ vẫn còn, PK từ chối insert trùng. Không dùng cycle cho khóa chính lâu dài trừ khi có mô hình tái sử dụng được thiết kế rõ.

### Bài 10. Lấy ID sau INSERT

Vì sao `SELECT MAX(order_id) FROM orders` không phù hợp để lấy ID của request hiện tại? Cách tốt hơn trong PostgreSQL là gì?

*Đáp án:* Một session khác có thể đã insert ID lớn hơn giữa hai lệnh. Dùng `INSERT ... RETURNING order_id` để nhận ID của đúng hàng vừa tạo.

### Bài 11. Sequence và thứ tự commit

Transaction A lấy ID 10, transaction B lấy ID 11 và commit trước A. Có thể thấy hàng 11 đã commit trước hàng 10 không?

*Đáp án:* Có. Sequence cấp số, không sắp xếp thứ tự commit. Không dùng ID làm bằng chứng tuyệt đối về thứ tự nghiệp vụ.

### Bài 12. Import dữ liệu

Bảng có ID lớn nhất 9000 nhưng sequence nội bộ chỉ mới cấp đến 100. Rủi ro khi tiếp tục insert là gì?

*Đáp án:* Sequence có thể cấp ID đã tồn tại trong bảng. Cần đồng bộ sequence sau import trong thời điểm có kiểm soát, rồi thử insert và xác minh.

### Bài 13. Identity có phải khóa chính?

Cột `GENERATED ALWAYS AS IDENTITY` có tự đảm bảo không trùng khi người quản trị import thủ công không?

*Đáp án:* Identity tự sinh giá trị; constraint PK/UNIQUE mới bảo vệ tính duy nhất, nhất là khi có giá trị tường minh hoặc import.

### Bài 14. Chọn Sequence hay UUID

Một ứng dụng nhiều node cần tạo ID khi tạm thời không kết nối database trung tâm. Vì sao UUID có thể phù hợp hơn sequence tập trung?

*Đáp án:* Mỗi node có thể tạo UUID độc lập mà không cần xin giá trị từ một sequence chung. Đánh đổi là kích thước, chỉ mục, khả năng sắp xếp và quản trị định danh; cần chọn theo yêu cầu hệ thống.

### Bài 15. Sequence có phải bảo mật?

API nhận `/orders/1001` và người dùng đoán `/orders/1002`. Có thể chỉ dựa vào ID khó đoán để bảo vệ đơn không?

*Đáp án:* Không. Sequence dễ đoán và ngay cả UUID cũng không thay thế phân quyền. Backend phải kiểm tra người dùng có quyền truy cập từng đơn.

## 18. Checklist trước khi phát hành

- [ ] Định nghĩa rõ đối tượng mà ID định danh và phạm vi duy nhất.
- [ ] Chọn sequence/identity/UUID theo yêu cầu, không chỉ theo thói quen.
- [ ] Có `PRIMARY KEY` hoặc `UNIQUE` bảo vệ cột ID.
- [ ] Kiểu số và giới hạn dãy đủ cho vòng đời dự kiến.
- [ ] Đã quyết định `START`, `INCREMENT`, `MINVALUE`, `MAXVALUE`, `CACHE` và `CYCLE`.
- [ ] Đã xác định sequence độc lập hay identity gắn cột; dependency/ownership rõ ràng.
- [ ] Ứng dụng lấy ID bằng cơ chế đúng DBMS, ưu tiên kết quả trực tiếp như `RETURNING`.
- [ ] Không dùng `MAX(id) + 1` trong luồng ghi đồng thời.
- [ ] Chấp nhận khoảng trống do rollback, lỗi, xóa và cache; không nhầm ID với số chứng từ liên tục.
- [ ] Import ID thủ công có quy trình đồng bộ sequence và kiểm tra trùng.
- [ ] Quyền sequence theo nguyên tắc least privilege.
- [ ] Không dùng ID làm bí mật hoặc thay thế kiểm tra quyền.
- [ ] Có kế hoạch theo dõi giới hạn, cache, lỗi cấp phát và thay đổi schema.
- [ ] Migration/drop/alter đã xem dependency và có phương án khôi phục.

## 19. Ghi nhớ

- **Sequence** là đối tượng lược đồ cấp giá trị theo dãy; nó tách việc cấp ID khỏi việc đọc số lớn nhất trong bảng.
- **Sequence không phải khóa chính.** Dùng `PRIMARY KEY` hoặc `UNIQUE` để bảo vệ tính duy nhất của dữ liệu.
- Trong PostgreSQL, `nextval` cấp số mới; `currval` xem số session đã lấy gần nhất từ một sequence; `lastval` xem sequence được gọi gần nhất; `setval` điều chỉnh trạng thái.
- **Giá trị sequence không được hoàn lại khi transaction rollback**; khoảng trống là đặc tính bình thường.
- Sequence **không bảo đảm thứ tự commit, thứ tự thời gian hoặc dãy liên tục**. Không dùng khóa kỹ thuật làm số chứng từ bắt buộc gapless.
- `CACHE` có thể tăng hiệu năng cấp phát nhưng giá trị đã dự trữ chưa dùng có thể bị bỏ qua sau sự cố; `CYCLE` có thể tái sử dụng số và nguy hiểm với PK.
- `SERIAL`/`BIGSERIAL` là cách viết rút gọn kiểu PostgreSQL dựa trên sequence; cột `IDENTITY` tích hợp cơ chế sinh giá trị vào định nghĩa cột.
- **Lấy ID của hàng vừa insert bằng kết quả của lệnh ghi** như `INSERT ... RETURNING` trong PostgreSQL; tránh `SELECT MAX(id)`.
- Sau import ID thủ công, cần đồng bộ sequence trong quy trình bảo trì có kiểm soát.
- **ID không phải cơ chế phân quyền hoặc bí mật**; luôn kiểm tra quyền truy cập đối tượng ở ứng dụng/DBMS.

Khi hiểu đúng sequence và cơ chế cấp định danh, bạn có thể xây dựng khóa kỹ thuật ổn định, xử lý nhiều giao dịch đồng thời và vận hành việc nạp dữ liệu an toàn. Quan trọng nhất là biết rõ **sequence bảo đảm điều gì, không bảo đảm điều gì, và constraint nào vẫn cần có để dữ liệu luôn toàn vẹn**.
