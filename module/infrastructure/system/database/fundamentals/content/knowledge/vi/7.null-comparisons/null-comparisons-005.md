# NULL trong biểu thức số học và phép nối chuỗi

Trong ứng dụng bán hàng, giá của một sản phẩm là **125.000 đồng**, số lượng là **2**, nhưng nhân viên chưa nhập khoản giảm giá. Nếu cột `discount_amount` đang là `NULL`, phép tính `2 * 125000 - discount_amount` sẽ trả về gì? Trong một hệ thống quản lý khách hàng, nếu `middle_name` bằng `NULL`, biểu thức ghép `first_name || ' ' || middle_name || ' ' || last_name` có tạo được họ tên hoàn chỉnh không?

Cả hai tình huống dẫn đến một quy tắc quan trọng: **`NULL` biểu thị sự thiếu hoặc không xác định giá trị; nhiều toán tử SQL truyền trạng thái đó sang kết quả**. Đặc biệt, trong các phép toán số học và phép nối chuỗi, việc thay `NULL` bằng `0` hay chuỗi rỗng không chỉ là vấn đề cú pháp; đó còn là một **quyết định về ý nghĩa dữ liệu**.

Bài học thuộc chương **NULL và phép so sánh** của **DATABASE_FUNDAMENTALS**. Hiểu cách `NULL` vận hành là nền tảng để thiết kế kiểu dữ liệu, ràng buộc toàn vẹn, viết SQL, kết hợp bảng, xây dựng báo cáo và xử lý kết quả nhất quán qua nhiều hệ quản trị cơ sở dữ liệu (DBMS).

Sau bài học, bạn có thể:

- Giải thích vì sao các biểu thức như `NULL + 10`, `0 * NULL` và phép nối chuỗi với `NULL` có thể cho kết quả ngoài dự đoán.
- Phân biệt **không có dữ liệu**, **giá trị bằng 0**, **chuỗi rỗng** và **giá trị được đặt mặc định**.
- Dùng `COALESCE`, `NULLIF`, `CASE`, `IS NULL` và các hàm ghép chuỗi đúng theo nghiệp vụ.
- Phân biệt các cách nối chuỗi trong PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite.
- Tránh lỗi tổng hợp `SUM`/`AVG`, ghép họ tên, tính giảm giá và phân loại dữ liệu thiếu.

## 1. `NULL` là gì, và `NULL` không phải là gì?

Trong SQL, `NULL` là **dấu hiệu giá trị không hiện diện hoặc chưa được xác định**. Nó không tự nói *vì sao* dữ liệu thiếu: chưa thu thập, không áp dụng, bị ẩn, không biết hay đang chờ xử lý đều có thể được biểu diễn bằng `NULL` nếu mô hình thiết kế như vậy.

| Giá trị | Ý nghĩa có thể có | Có bằng `NULL` không? |
| --- | --- | --- |
| `NULL` | Giá trị chưa có, chưa biết hoặc không áp dụng; cần quy tắc nghiệp vụ để hiểu. | Chính là dấu hiệu thiếu giá trị. |
| `0` | Một số đã biết có giá trị bằng không. | Không. |
| `''` | Chuỗi có độ dài bằng 0, theo quy tắc của DBMS. | Trong nhiều DBMS là khác `NULL`; Oracle xử lý chuỗi rỗng khác biệt. |
| `'NULL'` | Chuỗi bốn ký tự `N`, `U`, `L`, `L`. | Không. |
| `'0'` | Chuỗi chứa chữ số `0`. | Không; có thể được chuyển thành số trong một số ngữ cảnh. |
| `DEFAULT` | Chỉ thị lấy giá trị mặc định của cột khi áp dụng đúng cú pháp ghi dữ liệu. | Không phải một giá trị độc lập; mặc định **có thể** được định nghĩa là `NULL`. |

Ví dụ: cột `discount_amount` bằng `0` có thể có nghĩa **đã xác nhận không giảm giá**; bằng `NULL` có thể có nghĩa **chưa xác nhận mức giảm**. Nếu thay mọi `NULL` thành `0`, ứng dụng đánh mất khả năng phân biệt hai trường hợp đó.

Tương tự, tên đệm là `''` có thể thể hiện một chuỗi được nhập rỗng, còn `NULL` có thể là chưa thu thập dữ liệu. Một số hệ thống chủ động chuẩn hóa cả hai về cùng một trạng thái, nhưng việc đó phải được quyết định theo yêu cầu nghiệp vụ.

**Lưu ý về Oracle:** Với các kiểu chuỗi ký tự như `VARCHAR2`, Oracle Database hiện xem chuỗi có độ dài bằng 0 là `NULL`. Do đó, không được suy ra rằng `''` và `NULL` luôn tách biệt ở mọi DBMS.

## 2. Quy tắc cơ bản: `NULL` lan truyền qua phần lớn phép số học

Các toán tử số học thông thường gồm cộng (`+`), trừ (`-`), nhân (`*`) và chia (`/`). Trong cách tính SQL phổ biến, **nếu một toán hạng là `NULL` thì kết quả của phép số học đó là `NULL`**.

| Biểu thức | Kết quả SQL thường gặp | Giải thích |
| --- | --- | --- |
| `10 + 5` | `15` | Cả hai số đều đã biết. |
| `10 + NULL` | `NULL` | Không thể xác định chính xác số cần cộng. |
| `100 - NULL` | `NULL` | Khoản trừ chưa biết. |
| `NULL * 3` | `NULL` | Một thừa số chưa biết. |
| `0 * NULL` | `NULL` | SQL **không tự thay giá trị thiếu thành một số**, kể cả khi toán học số thực gợi ý kết quả bằng 0. |
| `NULL / 2` | `NULL` | Không biết số bị chia. |
| `(10 + NULL) * 2` | `NULL` | `NULL` phát sinh ở phép cộng rồi tiếp tục lan truyền. |
| `10 + COALESCE(NULL, 0)` | `10` | `COALESCE` thay giá trị thiếu bằng 0 trước khi cộng. |

Ví dụ (có thể thử trong PostgreSQL):

```sql
SELECT
    10 + NULL             AS addition_unknown,
    100 - NULL            AS subtraction_unknown,
    0 * NULL              AS zero_times_unknown,
    (10 + NULL) * 2       AS propagated_unknown,
    10 + COALESCE(NULL, 0) AS addition_with_default;
```

Bốn cột đầu nhận `NULL`; cột cuối nhận `10`.

Điều này không có nghĩa SQL không thể làm số học với dữ liệu thiếu. Nó có nghĩa **bạn phải chọn rõ cách xử lý dữ liệu thiếu**: giữ kết quả chưa biết, dùng mặc định hợp lý, hoặc loại bản ghi theo chính sách nghiệp vụ.

### Tại sao `0 * NULL` vẫn là `NULL`?

Trong đại số thông thường, `0 × x = 0` với một số `x` xác định. Nhưng `NULL` **không phải một biến số thông thường đã có giá trị**. SQL áp dụng quy tắc xử lý giá trị thiếu cho phép số học, không tự suy luận mọi đẳng thức đại số để đổi `NULL` thành một số đã biết. Đây là một ví dụ điển hình cho thấy **ngữ nghĩa SQL khác thao tác tính toán thuần túy trong toán học**.

## 3. Minh họa bằng bảng dữ liệu: tính tiền khi giảm giá chưa rõ

Giả sử bảng bán hàng lưu `quantity`, `unit_price` và `discount_amount`. Chính sách của ví dụ:

- `discount_amount = 0`: đã xác nhận đơn **không được giảm giá**.
- `discount_amount > 0`: đã xác nhận mức giảm.
- `discount_amount IS NULL`: **chưa xác nhận** mức giảm; tổng tiền cuối cùng chưa xác định.

Bảng thử bằng cú pháp PostgreSQL:

```sql
CREATE TABLE order_lines (
    line_id         INTEGER PRIMARY KEY,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount NUMERIC(12, 2)
        CHECK (discount_amount >= 0)
);

INSERT INTO order_lines (line_id, quantity, unit_price, discount_amount)
VALUES
    (1, 2, 125.00, NULL),  -- Chưa biết giảm giá
    (2, 1, 200.00, 20.00), -- Giảm 20
    (3, 3,  50.00,  0.00); -- Đã xác nhận không giảm
```

Bảng kết quả dự kiến:

| line_id | quantity | unit_price | discount_amount | Thành tiền trước giảm | Thành tiền sau giảm |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 125.00 | `NULL` | 250.00 | `NULL` |
| 2 | 1 | 200.00 | 20.00 | 200.00 | 180.00 |
| 3 | 3 | 50.00 | 0.00 | 150.00 | 150.00 |

Câu truy vấn:

```sql
SELECT
    line_id,
    quantity * unit_price AS gross_amount,
    quantity * unit_price - discount_amount AS net_amount
FROM order_lines
ORDER BY line_id;
```

Ở dòng 1, `250 - NULL` trả `NULL`. Giá trị này mang một thông tin quan trọng: **chưa biết số tiền sau giảm**.

Ràng buộc `CHECK (discount_amount >= 0)` **không cấm `NULL`**: phép so sánh với `NULL` có kết quả `UNKNOWN`, và ràng buộc `CHECK` SQL thường chỉ từ chối điều kiện **FALSE**. Muốn buộc trường có giá trị, cần `NOT NULL` và thiết kế quy trình nghiệp vụ tương ứng.

**Ghi nhớ:** `NULL` trong dữ liệu nguồn thường lan sang **cột tính toán**. Nếu báo cáo bất ngờ có ô thành tiền rỗng, hãy kiểm tra toàn bộ toán hạng trong biểu thức, trước khi sửa lớp hiển thị.

## 4. `COALESCE`: thay giá trị thiếu bằng giá trị dự phòng

Hàm `COALESCE(a, b, ...)` trả về **đối số đầu tiên khác `NULL`**, theo quy tắc kiểu dữ liệu của DBMS. Nếu tất cả đối số đều là `NULL`, kết quả là `NULL`.

```sql
SELECT
    COALESCE(NULL, 0)           AS fallback_number,
    COALESCE(NULL, NULL, 25)    AS first_present_number,
    COALESCE(NULL, NULL)        AS all_missing;
```

Kết quả tương ứng là `0`, `25` và `NULL`.

Trong bài toán tính tiền, **nếu nghiệp vụ quy định `NULL` có nghĩa không có giảm giá**, bạn *có thể* viết:

```sql
SELECT
    line_id,
    quantity * unit_price
        - COALESCE(discount_amount, 0) AS net_amount
FROM order_lines
ORDER BY line_id;
```

Kết quả sẽ lần lượt là **250.00**, **180.00**, **150.00**.

Nhưng theo **chính sách dữ liệu đã đặt ở mục 3**, `NULL` có nghĩa **chưa biết giảm giá**, nên thay bằng 0 sẽ biến một dòng *chưa xác định* thành *đã xác định*. Khi đó cách tính với `COALESCE` là **sai nghiệp vụ dù đúng cú pháp**.

Có hai hướng thiết kế hợp lý, tùy bối cảnh:

1. **Không có giảm giá được biểu diễn bằng 0:** khai báo `discount_amount NUMERIC(...) NOT NULL DEFAULT 0`, đồng thời bảo đảm dữ liệu từ ứng dụng tuân thủ định nghĩa đó.
2. **Mức giảm có thể chưa xác định:** giữ cột nullable và chỉ trả thành tiền cuối khi biết được giảm giá; dùng một cột trạng thái khác nếu cần phân biệt *chưa biết*, *không áp dụng* và *đang chờ duyệt*.

### `COALESCE` không phải phép “sửa mọi `NULL`”

`COALESCE` là **quy tắc chọn giá trị**, không có khả năng tự biết giá trị thay thế có đúng hay không. Hãy tự hỏi: **“Nếu dữ liệu thiếu, giá trị thay thế có được bảo đảm đúng theo nghiệp vụ không?”**

Ví dụ:

- Điểm số chưa chấm **không nhất thiết** bằng 0 điểm.
- Số tiền hoàn chưa tính xong **không nhất thiết** bằng 0 đồng.
- Số lượt đăng nhập không có dữ liệu trong một khoảng thời gian **có thể** bằng 0, nếu mô hình và quy trình thu thập bảo đảm “không có hàng” đúng là “không phát sinh lượt”.

### Kiểu trả về của `COALESCE`

Các đối số phải tương thích theo quy tắc chuyển kiểu của DBMS. Chẳng hạn `COALESCE(discount_amount, 0)` hợp lý khi cột là số, nhưng `COALESCE(discount_amount, 'chưa biết')` có thể bị lỗi chuyển kiểu. Nếu muốn hiển thị văn bản “chưa biết”, nên tách phần **tính toán số** khỏi phần **định dạng giao diện**, hoặc dùng `CASE` và ép kiểu có chủ đích.

## 5. Dùng `CASE` để giữ thông tin “chưa biết”

Nếu đơn giá và số lượng đã biết nhưng giảm giá chưa được xác nhận, ta có thể tính tổng tiền có điều kiện:

```sql
SELECT
    line_id,
    quantity * unit_price AS gross_amount,
    CASE
        WHEN discount_amount IS NULL THEN NULL
        ELSE quantity * unit_price - discount_amount
    END AS net_amount,
    CASE
        WHEN discount_amount IS NULL THEN 'pending_discount'
        ELSE 'confirmed'
    END AS calculation_status
FROM order_lines
ORDER BY line_id;
```

`CASE` thể hiện **nhánh nghiệp vụ** một cách tường minh. Trong ví dụ, kết quả `net_amount` vẫn là `NULL` khi giảm giá chưa biết, đồng thời ứng dụng nhận được `calculation_status` để hiển thị trạng thái phù hợp.

Một cách khác là không cần `CASE` cho `net_amount` vì phép trừ đã tự trả `NULL`; tuy nhiên thêm cột trạng thái làm rõ **vì sao** số tiền chưa có. Với yêu cầu phức tạp (đang chờ phê duyệt, bị lỗi tính toán, thiếu thông tin sản phẩm), nên có thiết kế trạng thái rõ ràng, không gộp mọi nguyên nhân vào cùng một `NULL`.

## 6. Phép nối chuỗi: dấu cách, tên đệm và dữ liệu thiếu

Trong SQL chuẩn và nhiều hệ quan hệ, toán tử `||` dùng để **nối chuỗi**. Với những DBMS mà toán tử này tuân theo quy tắc truyền `NULL`, nếu **một toán hạng là `NULL`**, cả biểu thức nối có thể trả `NULL`.

Ví dụ PostgreSQL:

```sql
SELECT
    'Xin chào ' || 'An'        AS message_ok,
    'Xin chào ' || NULL        AS message_missing,
    'A' || '' || 'B'            AS empty_between,
    'A' || NULL || 'B'          AS missing_between;
```

Kết quả:

| Biểu thức | Kết quả trong PostgreSQL |
| --- | --- |
| `'Xin chào ' || 'An'` | `'Xin chào An'` |
| `'Xin chào ' || NULL` | `NULL` |
| `'A' || '' || 'B'` | `'AB'` |
| `'A' || NULL || 'B'` | `NULL` |

Điểm đáng chú ý: **chuỗi rỗng `''` vẫn là một chuỗi hợp lệ trong PostgreSQL**; nó khác với `NULL`.

### Ví dụ lỗi thường gặp khi ghép họ tên

Giả sử bảng `people` có cột tên đệm tùy chọn:

```sql
CREATE TABLE people (
    person_id   INTEGER PRIMARY KEY,
    first_name  VARCHAR(60) NOT NULL,
    middle_name VARCHAR(60),
    last_name   VARCHAR(60) NOT NULL
);

INSERT INTO people (person_id, first_name, middle_name, last_name)
VALUES
    (1, 'An', NULL, 'Nguyễn'),
    (2, 'Bình', 'Văn', 'Trần'),
    (3, 'Chi', '', 'Lê');
```

Trong ví dụ, để minh họa thứ tự hiển thị, ta chọn định dạng **tên gọi – tên đệm – họ** theo thứ tự các cột `first_name`, `middle_name`, `last_name`; ứng dụng thực tế cần chọn thứ tự phù hợp với quy ước của người dùng.

```sql
SELECT
    person_id,
    first_name || ' ' || middle_name || ' ' || last_name
        AS display_name
FROM people
ORDER BY person_id;
```

Kết quả:

- Người 1: **`NULL`**, vì `middle_name` là `NULL` và toàn bộ phép nối `||` truyền `NULL`.
- Người 2: **`Bình Văn Trần`**.
- Người 3: **`Chi  Lê`** — có **hai dấu cách liên tiếp**, vì `middle_name` là chuỗi rỗng.

Có hai lỗi riêng cần giải quyết: **truyền `NULL`** và **dấu phân cách thừa**. Chỉ thay `NULL` bằng chuỗi rỗng không tự loại được dấu cách thừa.

## 7. `COALESCE` trong phép nối chuỗi: dùng đúng chỗ

Cách sửa trực tiếp với `COALESCE`:

```sql
SELECT
    person_id,
    first_name || ' ' || COALESCE(middle_name, '') || ' ' || last_name
        AS display_name
FROM people
ORDER BY person_id;
```

Biểu thức không còn trả `NULL` khi chỉ thiếu tên đệm, nhưng người 1 và người 3 đều có thể nhận **hai dấu cách** giữa tên và họ.

Bạn có thể viết điều kiện:

```sql
SELECT
    person_id,
    first_name
      || CASE
            WHEN middle_name IS NULL OR TRIM(middle_name) = ''
              THEN ''
            ELSE ' ' || TRIM(middle_name)
         END
      || ' ' || last_name AS display_name
FROM people
ORDER BY person_id;
```

Trong PostgreSQL, kết quả sẽ là:

| person_id | display_name |
| ---: | --- |
| 1 | `An Nguyễn` |
| 2 | `Bình Văn Trần` |
| 3 | `Chi Lê` |

Phương án này **giữ cách định dạng dấu cách** dưới sự kiểm soát của chúng ta. Nó cũng xử lý được trường hợp `middle_name` chỉ có khoảng trắng (vì `TRIM` loại khoảng trắng ở đầu/cuối).

Nếu chuỗi có quy tắc định dạng phức tạp (tên đa ngôn ngữ, tiền tố chức danh, địa chỉ theo từng quốc gia), có thể phù hợp hơn khi thực hiện **định dạng hiển thị ở lớp ứng dụng**, còn SQL lưu từng thuộc tính theo cấu trúc rõ ràng.

## 8. `CONCAT` và `CONCAT_WS`: cùng mục đích nhưng không giống nhau giữa DBMS

Ngoài `||`, nhiều DBMS có hàm `CONCAT` để nối chuỗi, và một số hỗ trợ `CONCAT_WS` (*concatenate with separator*) để ghép bằng dấu phân cách.

**Điểm quan trọng:** Không thể giả định mọi hàm mang tên `CONCAT` xử lý `NULL` giống hệt nhau.

| DBMS | Cách nối chuỗi thường gặp | Hành vi với `NULL` cần nhớ |
| --- | --- | --- |
| **PostgreSQL** | `a || b`, `concat(a, b, ...)`, `concat_ws(sep, ...)` | `||` thường truyền `NULL`; `concat` bỏ qua các đối số `NULL`, `concat_ws` bỏ qua đối số `NULL` và thêm dấu phân cách giữa các đối số còn lại. |
| **MySQL** | `CONCAT(a, b, ...)`, `CONCAT_WS(sep, ...)` | `CONCAT` trả `NULL` nếu **bất kỳ** đối số nào là `NULL`; `CONCAT_WS` bỏ qua các đối số `NULL` nhưng **không bỏ qua chuỗi rỗng**. |
| **SQL Server** | `CONCAT(a, b, ...)`, `CONCAT_WS(sep, ...)`, nối chuỗi bằng `+` | `CONCAT` thường chuyển đối số `NULL` thành chuỗi rỗng; `+` với `NULL` truyền `NULL` trong các phiên bản SQL Server hiện đại (tùy lịch sử cấu hình/phiên bản). |
| **Oracle Database** | `a || b` và `CONCAT(a, b)` | Oracle xử lý chuỗi rỗng như `NULL` đối với kiểu ký tự thông thường; khi nối, một chuỗi thực có thể vẫn được giữ nếu phía còn lại là `NULL`. |
| **SQLite** | Toán tử `||`; các hàm chuỗi phụ thuộc phiên bản | `||` truyền `NULL`; các hàm nối chuỗi khác và cách chúng xử lý `NULL` phải đối chiếu phiên bản sử dụng. |

Bảng trên nêu **hành vi thường gặp theo sản phẩm**; hãy kiểm tra tài liệu của phiên bản DBMS và driver thực tế khi viết SQL cần chạy trên nhiều hệ.

### Cùng một biểu thức, kết quả khác nhau

Ví dụ:

```sql
-- PostgreSQL:
SELECT CONCAT('A', NULL, 'B');
-- Kết quả: 'AB'

-- MySQL:
SELECT CONCAT('A', NULL, 'B');
-- Kết quả: NULL

-- PostgreSQL và MySQL:
SELECT CONCAT_WS('-', 'A', NULL, 'B');
-- Kết quả: 'A-B'
```

Với `CONCAT_WS`, hãy chú ý **bỏ qua `NULL` không đồng nghĩa bỏ qua chuỗi rỗng**:

```sql
SELECT CONCAT_WS('-', 'A', '', 'B');
-- Ví dụ PostgreSQL/MySQL: 'A--B'
```

Do đó, nếu muốn bỏ qua cả chuỗi chỉ chứa khoảng trắng, có thể chuẩn hóa mỗi phần về `NULL` trước khi đưa vào `CONCAT_WS`:

```sql
-- PostgreSQL hoặc MySQL, sau khi kiểm tra tương thích kiểu/hàm:
SELECT CONCAT_WS(' ',
       NULLIF(TRIM(first_name), ''),
       NULLIF(TRIM(middle_name), ''),
       NULLIF(TRIM(last_name), '')
) AS display_name
FROM people;
```

Trong ví dụ này, `NULLIF(TRIM(middle_name), '')` chuyển tên đệm rỗng (hoặc chỉ có dấu cách) thành `NULL`; `CONCAT_WS` có thể bỏ qua phần đó và không tạo dấu phân cách thừa. Nếu **mọi thành phần đều trống**, hãy quyết định ứng dụng cần chuỗi rỗng, `NULL` hay thông báo lỗi thay vì mặc nhiên coi đó là một họ tên hợp lệ.

### Chọn cách viết có chủ đích

- **Cần giữ `NULL` để báo thiếu dữ liệu:** dùng phép nối có ngữ nghĩa truyền `NULL` hoặc kiểm tra `IS NULL`/`CASE` trước khi ghép.
- **Thiếu thành phần tùy chọn thì bỏ qua:** dùng `CONCAT_WS` với chuẩn hóa đầu vào nếu DBMS hỗ trợ đúng hành vi mong muốn.
- **Cần định dạng có điều kiện phức tạp:** dùng `CASE` hoặc chuyển sang tầng ứng dụng.
- **Cần tính di động giữa DBMS:** viết truy vấn riêng theo dialect hoặc kiểm thử thư viện sinh SQL; không sao chép giả định rằng tên hàm giống nhau thì ngữ nghĩa giống nhau.

## 9. `NULLIF`: biến một giá trị đặc biệt thành `NULL`

Hàm `NULLIF(a, b)` trả về `NULL` nếu `a` và `b` được so sánh là bằng nhau; nếu không, nó trả `a` (theo quy tắc biểu thức và kiểu dữ liệu của hệ quản trị).

Ví dụ:

```sql
SELECT
    NULLIF(0, 0)       AS zero_becomes_missing,
    NULLIF(15, 0)      AS unchanged_value,
    NULLIF('', '')     AS empty_becomes_missing;
```

Trong PostgreSQL, kết quả là `NULL`, `15`, `NULL` tương ứng. Ở DBMS khác, riêng chuyện **chuỗi rỗng** có thể khác, nên cần kiểm tra.

### Tránh chia cho 0

Một ứng dụng có `total_amount` và `quantity`, muốn tính giá trị trung bình trên mỗi đơn vị. Nếu `quantity = 0`, phép chia không được xác định.

```sql
SELECT
    total_amount / NULLIF(quantity, 0) AS amount_per_unit
FROM report_rows;
```

Đây là ví dụ giả định bảng `report_rows` có các cột `total_amount`, `quantity`. Nếu `quantity = 0`, `NULLIF(quantity, 0)` trả `NULL`; với các kiểu số phù hợp, kết quả phép chia là `NULL` thay vì tìm cách chia cho 0. **Kiểu dữ liệu** có thể ảnh hưởng việc chia nguyên hay chia thập phân: kiểm tra cách DBMS tính toán khi ứng dụng cần kết quả có phần lẻ.

Có thể dùng:

```sql
SELECT
    CASE
        WHEN quantity IS NULL OR quantity = 0 THEN NULL
        ELSE total_amount / quantity
    END AS amount_per_unit
FROM report_rows;
```

Cách `CASE` làm quy tắc hiện rõ hơn. Tuy nhiên, một biểu thức trả `NULL` chỉ cho biết **không có kết quả**, chưa giải thích được nguyên nhân là số lượng bằng 0, số lượng bị thiếu hay số tiền chưa xác định. Nếu người dùng cần giải thích, hãy trả thêm cột trạng thái hoặc xử lý lỗi ở tầng ứng dụng.

## 10. `SUM` và `AVG`: tổng hợp thường bỏ qua giá trị `NULL`

Một khác biệt dễ gây ngạc nhiên:

- **Phép số học theo từng hàng** như `price - discount` thường cho `NULL` khi `discount` thiếu.
- **Hàm tổng hợp** như `SUM(expression)`, `AVG(expression)` và `COUNT(expression)` thường **bỏ qua** những hàng có giá trị biểu thức là `NULL`.

Xét ba dòng ở mục 3, thành tiền đã biết là **180.00** và **150.00**, còn dòng 1 là `NULL`.

```sql
SELECT
    COUNT(*) AS all_lines,
    COUNT(quantity * unit_price - discount_amount) AS known_net_lines,
    SUM(quantity * unit_price - discount_amount) AS sum_known_net,
    AVG(quantity * unit_price - discount_amount) AS avg_known_net
FROM order_lines;
```

Kết quả kỳ vọng:

| all_lines | known_net_lines | sum_known_net | avg_known_net |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 330.00 | 165.00 |

Nhưng **330.00 không phải tổng doanh thu chắc chắn của cả ba dòng** theo chính sách nghiệp vụ đã chọn! Đó là **tổng những thành tiền đã xác định**. Dòng 1 bị bỏ qua do kết quả biểu thức là `NULL`.

Nếu không có giá trị không `NULL` nào, `SUM` và `AVG` trả `NULL` (ngoại trừ một số xử lý đặc thù trong từng hệ/hàm). `COUNT(expression)` trả **0** khi không có giá trị không `NULL`.

### `SUM(COALESCE(x, 0))` và `COALESCE(SUM(x), 0)` khác nhau

Hai biểu thức có thể cho cùng một con số trong vài bộ dữ liệu, nhưng **khác ý nghĩa**:

```sql
SELECT
    SUM(COALESCE(discount_amount, 0)) AS total_treat_missing_as_zero,
    COALESCE(SUM(discount_amount), 0) AS total_or_default_zero
FROM order_lines;
```

- `SUM(COALESCE(x, 0))` thay **từng giá trị thiếu** bằng 0 trước khi tổng hợp. Chỉ phù hợp nếu coi thiếu bằng 0 là đúng nghiệp vụ. Nếu **không có hàng đầu vào**, `SUM` vẫn thường trả `NULL`.
- `COALESCE(SUM(x), 0)` tổng hợp các giá trị **đã biết**, rồi thay **kết quả tổng hợp `NULL`** bằng 0 nếu không có giá trị hợp lệ nào. Nó không đổi giá trị từng dòng nhưng có thể **che mất trạng thái “không có giá trị nào”**.
- `AVG(COALESCE(x, 0))` thường **khác** `AVG(x)`, vì trường hợp thiếu bị đưa vào mẫu số với giá trị 0. Không nên làm vậy nếu `NULL` có nghĩa là chưa chấm điểm hoặc chưa biết số liệu.

Ví dụ điểm hai bài kiểm tra đã biết là `8` và `10`, bài thứ ba chưa có điểm (`NULL`):

```text
AVG(score)                  = (8 + 10) / 2 = 9
AVG(COALESCE(score, 0))     = (8 + 10 + 0) / 3 = 6
```

Cả hai phép tính đều có thể đúng **cho những định nghĩa khác nhau**. Nếu chưa có điểm mà bị tính thành 0, kết quả thứ hai là sai với ý nghĩa “điểm trung bình các bài đã chấm”.

### Khi cần biết có dữ liệu thiếu trong nhóm hay không

Có thể đếm cả số hàng và số giá trị đã biết:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(discount_amount) AS known_discount_count,
    COUNT(*) - COUNT(discount_amount) AS missing_discount_count
FROM order_lines;
```

Với dữ liệu mẫu: `row_count = 3`, `known_discount_count = 2`, `missing_discount_count = 1`.

Nếu yêu cầu “chỉ cho tổng khi **mọi dòng** đã xác định”, có thể viết:

```sql
SELECT CASE
         WHEN COUNT(*) > 0
              AND COUNT(*) = COUNT(quantity * unit_price - discount_amount)
           THEN SUM(quantity * unit_price - discount_amount)
         ELSE NULL
       END AS total_net_only_if_complete
FROM order_lines;
```

Ở dữ liệu mẫu, truy vấn này cho `NULL` vì vẫn còn một thành tiền chưa xác định. Nhờ vậy báo cáo không vô tình diễn giải tổng 330 là tổng cuối cùng của cả ba dòng.

## 11. Phép so sánh `NULL` và điều kiện lọc liên quan tới số học, chuỗi

Trong SQL, các phép so sánh với `NULL` như `=`, `<>`, `>`, `<` thường trả **`UNKNOWN`** theo logic ba trị; `WHERE` chỉ giữ những hàng mà điều kiện là **`TRUE`**.

Ví dụ:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount = NULL;
-- Không tìm được dòng có NULL bằng cách này.
```

Cần dùng:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount IS NULL;
-- line_id = 1
```

Và:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount = 0;
-- line_id = 3, không gồm dòng có NULL.
```

Điều kiện `discount_amount <> 0` **không** bao gồm `NULL`, bởi kết quả so sánh vẫn là `UNKNOWN`. Nếu muốn lọc giá trị **khác 0 hoặc chưa biết**, cần nói rõ:

```sql
SELECT line_id
FROM order_lines
WHERE discount_amount <> 0 OR discount_amount IS NULL;
```

### Ví dụ với điều kiện trên chuỗi

Giả sử cần tìm khách **chưa nhập tên đệm**, có thể có cả `NULL` và chuỗi rỗng:

```sql
SELECT person_id
FROM people
WHERE middle_name IS NULL
   OR TRIM(middle_name) = '';
```

Trong PostgreSQL, truy vấn trả người 1 (thiếu tên đệm) và người 3 (tên đệm rỗng). Nếu chỉ dùng `middle_name = ''` sẽ **bỏ qua `NULL`**. Nếu chỉ dùng `IS NULL` sẽ **không nhận ra chuỗi rỗng**.

Trong Oracle Database, quan hệ giữa chuỗi rỗng và `NULL` khác, nên logic/câu truy vấn cần được kiểm thử theo sản phẩm.

### Khi cần so sánh kể cả hai vế cùng `NULL`

Trong những DBMS hỗ trợ, `IS NOT DISTINCT FROM` dùng để so sánh hai biểu thức theo cách coi **cả hai đều `NULL` là bằng nhau**. Ví dụ PostgreSQL:

```sql
SELECT
    (NULL IS NOT DISTINCT FROM NULL) AS both_missing_equal,
    (5 IS NOT DISTINCT FROM NULL)    AS only_one_missing;
-- true, false
```

Cách này hữu ích khi kiểm tra dữ liệu thay đổi, đồng bộ hoặc đối soát. Không phải mọi DBMS/phiên bản đều hỗ trợ cùng cú pháp; cần xác minh dialect đang dùng.

## 12. `NULL` trong `LEFT JOIN`: cột thiếu có thể đến từ quan hệ không khớp

Dữ liệu `NULL` không chỉ xuất phát từ cột được lưu thiếu. `LEFT JOIN` có thể tạo **các cột phía phải bằng `NULL`** khi không có bản ghi khớp.

Giả sử có bảng `customers` và `payments`:

```sql
-- Cú pháp minh họa: số tiền thanh toán có thể có NULL tùy thiết kế.
SELECT
    c.customer_id,
    p.amount,
    p.amount * 1.10 AS amount_with_fee
FROM customers AS c
LEFT JOIN payments AS p
  ON p.customer_id = c.customer_id;
```

Với khách hàng **chưa có thanh toán**, `p.amount` là `NULL` trong kết quả do `LEFT JOIN`. Biểu thức `p.amount * 1.10` cũng trả `NULL`.

Nếu mục tiêu là **đếm số thanh toán**, không dùng `COUNT(*)` trực tiếp trên kết quả `LEFT JOIN` để suy ra khách nào cũng có ít nhất một lần thanh toán:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(p.payment_id) AS payment_count
FROM customers AS c
LEFT JOIN payments AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id;
```

`COUNT(*)` có thể bằng 1 dù không có thanh toán nào, vì `LEFT JOIN` vẫn giữ một hàng của khách. `COUNT(p.payment_id)` trả 0 nếu cột `payment_id` là khóa không `NULL` và không có bản ghi khớp.

Tương tự, đừng vội viết `COALESCE(p.amount, 0)` chỉ vì dữ liệu phía phải trống: số 0 có nghĩa là **không thanh toán** hay **thanh toán 0 đồng** cần phân biệt theo nghiệp vụ.

## 13. `NOT NULL`, `DEFAULT` và `CHECK`: bảo vệ ý nghĩa từ khâu ghi dữ liệu

Nhiều lỗi ở tầng tính toán xuất phát từ **lược đồ không diễn đạt đúng yêu cầu**.

### `NOT NULL`

Nếu một trường luôn phải được xác định trước khi lưu, dùng `NOT NULL`:

```sql
CREATE TABLE product_prices (
    product_id INTEGER PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);
```

Điều này ngăn giá chưa có xuất hiện trong `price`. Tuy nhiên, nếu quy trình nghiệp vụ cần lưu sản phẩm trước khi có giá, có thể phải **tách trạng thái công bố** hoặc thiết kế nơi lưu bản nháp; không đơn giản thêm `NOT NULL` rồi bắt ứng dụng tự điền 0.

### `DEFAULT`

`DEFAULT` xác định giá trị khi lệnh ghi **bỏ qua cột** hoặc yêu cầu dùng mặc định, theo cú pháp DBMS:

```sql
CREATE TABLE cart_items (
    item_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0)
);
```

Nếu lệnh chèn chỉ cung cấp `item_id`, `quantity` có thể nhận 1. Nhưng **truyền `NULL` tường minh** thường **không giống việc bỏ qua cột**: với `NOT NULL`, chèn `quantity = NULL` sẽ bị từ chối trong các DBMS thông thường.

Vì thế, không nên nghĩ rằng “có `DEFAULT 0` thì mọi `NULL` tự thành 0”.

### `CHECK`

`CHECK` xác nhận một điều kiện nhưng thông thường **không chặn `NULL`** nếu điều kiện trở thành `UNKNOWN`:

```sql
-- Không đủ để cấm NULL:
discount_amount NUMERIC(12, 2) CHECK (discount_amount >= 0)

-- Nếu buộc phải có giá trị:
discount_amount NUMERIC(12, 2) NOT NULL
    CHECK (discount_amount >= 0)
```

Khi dựng lược đồ, hãy xác định riêng **được phép thiếu hay không** và **giá trị hợp lệ khi đã có**.

## 14. NULL ở tầng API và ứng dụng: đừng đánh mất trạng thái dữ liệu

Các dịch vụ thường trao đổi JSON với cơ sở dữ liệu. Trong JSON, ba trạng thái sau **không tương đương**:

```json
{"discountAmount": null}
{"discountAmount": 0}
{}
```

- `"discountAmount": null`: trường được gửi với giá trị **null**.
- `"discountAmount": 0`: trường được gửi với giá trị số **0**.
- Không có khóa `discountAmount`: trường **bị bỏ qua**, có thể mang ý nghĩa “không thay đổi” trong một API cập nhật một phần.

Ý nghĩa chính xác phải do **hợp đồng API** quy định. Ví dụ với endpoint `PATCH /orders/123`, thiếu khóa có thể nghĩa là giữ nguyên giá trị cũ, còn gửi `null` có thể yêu cầu xóa giá trị. Không được tự suy rằng mọi endpoint đều xử lý giống vậy.

Nếu ứng dụng tự động chuyển `null` thành `0` trước khi lưu, DBMS sẽ không còn phân biệt trạng thái chưa xác định với số 0. Ngược lại, nếu ứng dụng gửi chuỗi `"NULL"` vào cột văn bản, đó là **văn bản**, không phải SQL `NULL`.

Khi ghi SQL, truyền giá trị thiếu qua **tham số driver/ORM**, không nối chuỗi truy vấn thủ công:

```text
SQL an toàn về truyền tham số:
  UPDATE order_lines SET discount_amount = :discount WHERE line_id = :id

Tham số:
  discount = NULL (giá trị null của driver)
  id = 1
```

Tên placeholder `:discount` và `:id` là **ký hiệu minh họa**; driver PostgreSQL thường có dạng `$1`, `$2`, các driver khác có thể dùng `?` hoặc ký hiệu riêng. Việc binding đúng kiểu giúp giữ phân biệt giữa `NULL`, chuỗi rỗng và số 0, đồng thời tránh SQL injection.

## 15. Hiệu năng truy vấn khi dùng `COALESCE` và điều kiện có `NULL`

`COALESCE` hữu ích, nhưng đặt hàm trực tiếp lên cột trong `WHERE` có thể thay đổi cách DBMS sử dụng chỉ mục. Ví dụ:

```sql
-- Chỉ chọn bản ghi đã được xác nhận giảm giá bằng 0:
SELECT *
FROM order_lines
WHERE discount_amount = 0;

-- Chọn cả các dòng có giảm giá bằng 0 lẫn chưa xác định:
SELECT *
FROM order_lines
WHERE discount_amount = 0 OR discount_amount IS NULL;

-- Cũng gộp NULL thành 0 về mặt điều kiện, nhưng có thể khó tận dụng
-- chỉ mục thông thường trên discount_amount ở một số DBMS:
SELECT *
FROM order_lines
WHERE COALESCE(discount_amount, 0) = 0;
```

Hai câu cuối **cùng chọn các dòng có `discount_amount = 0` hoặc `NULL`** trong dữ liệu mẫu, nhưng **không cùng ý nghĩa** với câu đầu. Nếu `NULL` là “chưa biết giảm giá”, không nên coi các dòng này là “đơn không giảm” chỉ để viết SQL gọn hơn.

Trên dữ liệu lớn, có thể cần chỉ mục phù hợp cho các truy vấn tìm giá trị bằng 0, tìm `NULL` hoặc lọc theo trạng thái. Bộ tối ưu của DBMS có thể hỗ trợ expression index, filtered/partial index hoặc các cơ chế khác. **Chưa thể kết luận một truy vấn dùng chỉ mục hay không nếu chưa xem kế hoạch thực thi** của DBMS cụ thể.

Trong báo cáo OLAP, thay `NULL` bằng 0 **trước khi tổng hợp** còn thay đổi cách tính thống kê. Vì vậy, đánh giá hiệu năng phải đi sau bước xác nhận **truy vấn đã đúng ý nghĩa dữ liệu**.

## 16. Các lỗi thường gặp và cách phát hiện

| Dấu hiệu | Nguyên nhân có thể có | Cách xử lý đúng hướng |
| --- | --- | --- |
| `total = price * quantity - discount` ra `NULL` dù giá và số lượng có đủ. | `discount` đang là `NULL`. | Xác định “chưa biết giảm giá” hay “không giảm”; chỉ dùng `COALESCE(discount, 0)` nếu được bảo đảm đúng nghiệp vụ. |
| Họ tên bị trống hoàn toàn khi thiếu tên đệm. | Phép nối `||` truyền `NULL`. | Kiểm tra thành phần tùy chọn, dùng `CASE` hoặc `CONCAT_WS` theo DBMS. |
| Họ tên xuất hiện hai dấu cách. | Tên đệm là `''` hoặc `NULL` đã thành `''` nhưng dấu phân cách vẫn được nối. | Chuẩn hóa thành phần và chỉ chèn dấu cách cho phần có nội dung. |
| `COUNT(*)` và `COUNT(amount)` khác nhau. | `COUNT(amount)` bỏ qua giá trị `NULL`, có thể còn tác động của `JOIN`. | Kiểm tra số bản ghi và số giá trị đã biết, đối chiếu mức grain. |
| `AVG(score)` cao hơn dự kiến. | Các điểm chưa chấm (`NULL`) không nằm trong phép trung bình. | Xác nhận định nghĩa trung bình theo số bài đã chấm hay theo tổng số bài. |
| `SUM(net_amount)` trông có vẻ đủ nhưng thực ra thiếu nhiều đơn. | `SUM` bỏ qua những `net_amount` bằng `NULL`. | Báo cáo thêm số dòng thiếu, trạng thái hoàn chỉnh hoặc kiểm tra bằng `CASE`. |
| `WHERE column = NULL` không tìm thấy bản ghi thiếu. | So sánh `= NULL` cho `UNKNOWN`. | Dùng `IS NULL`. |
| SQL chạy ở PostgreSQL nhưng nối chuỗi khác kết quả trên MySQL. | `CONCAT` và toán tử nối có ngữ nghĩa `NULL` khác nhau. | Kiểm tra dialect/phiên bản, viết test hành vi ở DBMS mục tiêu. |
| `DEFAULT 0` nhưng ứng dụng chèn `NULL` vẫn lỗi. | Giá trị `NULL` được gửi tường minh, khác bỏ qua cột. | Điều chỉnh hợp đồng API và hành vi insert; không che dữ liệu thiếu. |
| Chuỗi `'NULL'` xuất hiện trong báo cáo. | Đã lưu văn bản “NULL”, không phải SQL `NULL`. | Sửa cách binding hoặc quy tắc nạp dữ liệu, tránh đổi dữ liệu tùy tiện nếu có ý nghĩa riêng. |

Một quy trình gỡ lỗi tốt:

1. **Đọc định nghĩa cột:** cho phép `NULL` không, có `DEFAULT` hoặc `CHECK` không?
2. **Xem dữ liệu nguồn:** có bao nhiêu `NULL` và chuỗi rỗng, có bao nhiêu số 0?
3. **Tính từng phần:** tách `gross_amount`, `discount_amount` và `net_amount`, hoặc các thành phần của chuỗi trước khi nối.
4. **Xác nhận dialect:** toán tử, hàm và kiểu dữ liệu đang chạy trên DBMS nào?
5. **Kiểm tra ngữ nghĩa khi tổng hợp:** `SUM`/`AVG` có loại dòng nào do `NULL` không?
6. **Thống nhất chính sách nghiệp vụ:** điều gì là “chưa biết”, điều gì mặc định bằng 0 hoặc chuỗi rỗng?
7. **Thử trường hợp biên:** tất cả giá trị đều `NULL`, chuỗi chỉ có dấu cách, bảng không có hàng, số lượng bằng 0, kết quả `LEFT JOIN` không khớp.

## 17. Bài tập dự đoán kết quả

### Bài 1. Phép cộng với `NULL`

```sql
SELECT 50 + NULL AS a,
       50 + COALESCE(NULL, 0) AS b;
```

**Đáp án:** `a = NULL`; `b = 50`. `COALESCE` đã chọn 0 cho giá trị thiếu. Trong tình huống thực tế, chỉ dùng 0 nếu đúng quy tắc dữ liệu.

### Bài 2. Nhân với 0

```sql
SELECT 0 * NULL AS result;
```

**Đáp án:** `NULL` trong SQL thông thường. `NULL` không phải số 0 và toán tử số học thường truyền `NULL`.

### Bài 3. Tổng dòng bán hàng

Với dữ liệu `order_lines` đã tạo, giá trị `SUM(quantity * unit_price - discount_amount)` bằng bao nhiêu?

**Đáp án:** **330.00** vì hàm `SUM` bỏ qua dòng có biểu thức `NULL`. Đó **không phải** tổng thành tiền của mọi dòng đã được xác nhận.

### Bài 4. Trung bình các giá trị có một `NULL`

Một bảng `scores` có các giá trị `8`, `10`, `NULL`. `AVG(score)` và `AVG(COALESCE(score, 0))` lần lượt là bao nhiêu?

**Đáp án:** **9** và **6**. Câu thứ hai coi điểm chưa có là 0; chỉ phù hợp nếu nghiệp vụ định nghĩa như vậy.

### Bài 5. Ghép chuỗi với `NULL`

Trong PostgreSQL:

```sql
SELECT 'An' || ' ' || NULL || ' Nguyễn' AS full_name;
```

**Đáp án:** `NULL`. Nếu muốn bỏ qua phần tùy chọn, có thể dùng `CASE` hoặc `CONCAT_WS` với cách xử lý chuỗi rỗng phù hợp.

### Bài 6. `CONCAT` giữa MySQL và PostgreSQL

```sql
SELECT CONCAT('A', NULL, 'B') AS combined;
```

**Đáp án:** Trong PostgreSQL kết quả thường là `'AB'`; trong MySQL kết quả là `NULL`. Không thể chỉ nhìn tên hàm để suy ra hành vi giống nhau.

### Bài 7. `COALESCE` có phải luôn đúng?

Cột `discount_amount` là `NULL` vì mức giảm giá đang chờ duyệt. Có nên dùng `COALESCE(discount_amount, 0)` để tính số tiền phải thu cuối cùng?

**Đáp án:** **Không nên** nếu cần số tiền đã được xác nhận. `0` nghĩa là “đã biết không có giảm giá”, còn `NULL` nghĩa là “chưa biết giảm bao nhiêu”. Nên giữ trạng thái đang chờ và chỉ tính cuối cùng khi đủ dữ liệu.

### Bài 8. `IS NULL` và chuỗi rỗng

Trong PostgreSQL, bảng `people` có một người `middle_name = NULL` và một người `middle_name = ''`. Điều kiện nào tìm cả hai?

**Đáp án:**

```sql
WHERE middle_name IS NULL OR middle_name = ''
```

Có thể dùng `TRIM(middle_name) = ''` nếu còn muốn bắt các chuỗi chỉ chứa dấu cách. Quy tắc này cần xem lại khi triển khai trên Oracle Database.

### Bài 9. `SUM` với toàn bộ giá trị thiếu

Nếu một nhóm có ba hàng, nhưng `net_amount` của cả ba đều là `NULL`, `SUM(net_amount)` và `COUNT(net_amount)` thường trả gì?

**Đáp án:** `SUM(net_amount) = NULL` và `COUNT(net_amount) = 0`. `SUM` không tự trả 0 khi không có giá trị số hợp lệ nào.

### Bài 10. Ràng buộc `CHECK` có tự cấm `NULL`?

```sql
CREATE TABLE metrics (
    metric_id INTEGER PRIMARY KEY,
    measured_value INTEGER CHECK (measured_value >= 0)
);
```

Có được chèn hàng có `measured_value = NULL` không?

**Đáp án:** Với cách xử lý `CHECK` SQL phổ biến, **có**: điều kiện `NULL >= 0` cho `UNKNOWN`, không phải `FALSE`. Muốn cấm giá trị thiếu, thêm `NOT NULL`.

---

**Ghi nhớ:** `NULL` là dấu hiệu thiếu hoặc chưa xác định giá trị. **Phép số học thông thường thường truyền `NULL`**; phép nối chuỗi có thể truyền hoặc bỏ qua `NULL` **tùy toán tử và DBMS**; còn **`SUM`/`AVG` thường bỏ qua các giá trị `NULL`**. `COALESCE` và `NULLIF` giúp diễn đạt cách xử lý dữ liệu thiếu, nhưng **không có hàm nào tự quyết định thay 0 hoặc chuỗi rỗng là đúng nghiệp vụ**. Hãy giữ rõ ý nghĩa dữ liệu, dùng ràng buộc phù hợp và kiểm tra kết quả trên DBMS thực tế trước khi đưa vào hệ thống.
