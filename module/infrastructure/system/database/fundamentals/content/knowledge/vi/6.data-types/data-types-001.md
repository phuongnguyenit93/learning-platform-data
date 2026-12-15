# Chọn kiểu dữ liệu từ ý nghĩa nghiệp vụ, miền giá trị và cách sử dụng

> **Chương:** Kiểu dữ liệu · **Module:** `DATABASE_FUNDAMENTALS`  
> **Phạm vi:** Thiết kế kiểu dữ liệu cho các bảng và thuộc tính trong hệ quản trị cơ sở dữ liệu, gắn với mô hình quan hệ, khóa, ràng buộc toàn vẹn, SQL, giao dịch, chỉ mục và vận hành dữ liệu.  
> **Ví dụ xuyên suốt:** Hệ thống quản lý khách hàng, sản phẩm, đơn hàng và thanh toán của một cửa hàng tại Việt Nam. Các câu lệnh thực hành dùng **PostgreSQL**; cách đặt tên và giới hạn cụ thể cần điều chỉnh theo nghiệp vụ.

Một trường chứa chuỗi chữ số chưa chắc phải là kiểu số. Một cột tên “giá” chưa chắc nên dùng `FLOAT`. Hai trường trông giống ngày giờ có thể cần hai kiểu dữ liệu hoàn toàn khác nhau. Chọn kiểu dữ liệu chỉ theo hình thức dữ liệu dễ tạo ra sai sót ở phép tính, tìm kiếm, sắp xếp, ràng buộc và tích hợp.

**Nguyên tắc chủ đạo:** Chọn kiểu dữ liệu dựa trên **ý nghĩa nghiệp vụ (semantics)**, **miền giá trị hợp lệ (domain)** và **những thao tác ứng dụng sẽ thực hiện (usage)**. Kích thước lưu trữ và hiệu năng cũng quan trọng, nhưng là bước cân nhắc sau khi đã xác định đúng ý nghĩa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kiểu vật lý** (`INTEGER`, `TEXT`, `DATE`...) với **miền giá trị nghiệp vụ** (số lượng dương, SKU không trùng, thời điểm đặt hàng có múi giờ).
2. Chọn kiểu phù hợp cho ID, mã sản phẩm, số điện thoại, số tiền, số lượng, tỷ lệ, văn bản, ngày giờ, trạng thái và dữ liệu linh hoạt.
3. Giải thích khác biệt giữa **số nguyên, số thập phân chính xác và số dấu phẩy động**, cũng như tác động của làm tròn.
4. Thiết kế cách lưu **thời điểm, ngày lịch, thời gian địa phương và múi giờ**.
5. Kết hợp kiểu dữ liệu với `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, giá trị mặc định và quy tắc chuyển đổi dữ liệu.
6. Nhận ra những rủi ro do `NULL`, chuyển kiểu ngầm, mất số 0 đầu, tràn miền giá trị và đổi kiểu trong hệ thống đang vận hành.
7. Đưa ra quyết định có thể giải thích, kiểm tra và thay đổi khi yêu cầu phát triển.

## 2. Ba câu hỏi quyết định kiểu dữ liệu

Giả sử một form đăng ký có các trường sau:

| Trường | Dữ liệu mẫu | Nếu nhìn bằng mắt | Điều cần hỏi trước khi chọn kiểu |
|---|---|---|---|
| Mã khách hàng | `000123` | Toàn chữ số | Đây là **định danh** hay số dùng để tính toán? Có giữ số 0 đầu không? |
| Số điện thoại | `+84901234567` | Có dấu `+` và chữ số | Có cần cộng trừ? Có ký tự định dạng? |
| Số lượng mua | `3` | Số nguyên | Có thể âm, bằng 0 hoặc vượt vài tỷ không? |
| Giá bán | `299000` | Số nguyên | Đơn vị là VND hay đơn vị tiền nhỏ nhất khác? Có phần lẻ không? |
| Tỷ lệ giảm giá | `0.1250` | Số thập phân | Có cần chính xác 4 chữ số sau dấu phẩy? |
| Ngày sinh | `1997-06-15` | Ngày | Có cần giờ và múi giờ không? |
| Thời điểm đặt hàng | `2026-12-15T09:30:00+07:00` | Ngày và giờ | Đây là **một thời điểm tuyệt đối** hay lịch hẹn địa phương? |
| Trạng thái đơn | `confirmed` | Chuỗi | Tập trạng thái nào được phép, có thay đổi trong tương lai không? |

Ba câu hỏi cốt lõi:

**(1) Giá trị này biểu diễn điều gì?** Số điện thoại là **chuỗi định danh liên lạc**, không phải một đại lượng toán học. Giá tiền là **đại lượng tài chính** cần tính chính xác theo quy tắc làm tròn. Ngày sinh là **ngày lịch**, không đại diện cho một thời điểm duy nhất.

**(2) Miền hợp lệ gồm những giá trị nào?** Chọn `INTEGER` chưa đủ nếu số lượng phải > 0; chọn `TEXT` chưa đủ nếu mã sản phẩm phải duy nhất và không được rỗng; chọn `NUMERIC` chưa đủ nếu tiền không được âm.

**(3) Hệ thống thao tác với giá trị đó ra sao?** Có cần cộng/trừ/nhân, sắp xếp số học, tra cứu chính xác, tìm kiếm văn bản, nhóm theo ngày, lọc theo khoảng thời gian, hay gửi qua API? Cách truy cập ảnh hưởng đến lựa chọn kiểu, chỉ mục và cách chuẩn hóa dữ liệu.

Thêm một câu hỏi thực dụng: **Giá trị có thể phát triển đến đâu?** Tồn kho hiện tại là 10 chưa có nghĩa miền dữ liệu sẽ luôn dưới 256; mã quốc gia có thể cần danh mục mã; hệ thống có thể mở rộng sang nhiều tiền tệ hoặc thị trường.

## 3. Quy trình lựa chọn có thể lặp lại

Áp dụng theo thứ tự sau cho **mỗi cột**:

1. **Gọi tên khái niệm nghiệp vụ:** `customer_id` là khóa định danh; `stock_on_hand` là số lượng hiện có; `ordered_at` là thời điểm xảy ra sự kiện.
2. **Ghi ví dụ và phản ví dụ:** `sku = '0007-A'` hợp lệ; `quantity = -2` bất hợp lệ; `birth_date = 'không rõ'` không phải giá trị `DATE` hợp lệ.
3. **Chốt miền:** kiểu cơ sở, phạm vi min/max, độ chính xác, cách xử lý thiếu/không biết, quy tắc duy nhất, bộ mã hoặc trạng thái được phép.
4. **Liệt kê thao tác:** lọc bằng `=`/`<`/`>`, tính tổng, so khớp không phân biệt chữ hoa, sắp theo thời gian, truy vấn JSON, join theo khóa ngoại.
5. **Chọn kiểu SQL và ràng buộc:** cân bằng tính đúng, độ đơn giản, mức hỗ trợ của DBMS, chỉ mục và chi phí.
6. **Kiểm thử giá trị biên:** 0, âm, rất lớn, rỗng, `NULL`, ký tự Unicode, năm nhuận, múi giờ, giá có nhiều chữ số.
7. **Ghi nhận lý do và kế hoạch thay đổi:** ví dụ “`unit_price_vnd` dùng `NUMERIC(14,0)` vì tiền VND nguyên, cần phép tính chính xác; nếu thêm ngoại tệ sẽ mở rộng mô hình”.

Một **bảng quyết định** nhỏ đáng giá hơn một quy tắc cứng như “mọi ID dùng số nguyên” hay “mọi chuỗi dùng `VARCHAR(255)`”.

## 4. Số nguyên: số lượng, thứ tự và định danh

### 4.1. Khi nào dùng kiểu số nguyên?

Số nguyên phù hợp khi giá trị là **số đếm hoặc đại lượng nguyên**: số lượng sản phẩm, số lần truy cập, vị trí sắp xếp, số ngày giữ hàng.

| Kiểu PostgreSQL | Kích thước điển hình | Miền giá trị có dấu | Cách dùng |
|---|---:|---|---|
| `SMALLINT` | 2 byte | −32.768 đến 32.767 | Đại lượng có miền nhỏ và được bảo đảm ổn định |
| `INTEGER` / `INT` | 4 byte | −2.147.483.648 đến 2.147.483.647 | Số lượng và bộ đếm thông thường |
| `BIGINT` | 8 byte | Khoảng ±9,22 × 10¹⁸ | Bộ đếm lớn, khóa số tăng dần, tổng đơn vị tiền nhỏ nhất nếu được chọn |
 
Chọn kiểu vừa đủ cho miền **dự kiến dài hạn**. `BIGINT` dùng nhiều không gian hơn `INTEGER` trong một số cấu trúc; nhưng dùng `SMALLINT` để tiết kiệm vài byte mà dễ vượt miền lại làm tăng chi phí thay đổi sau này.

Ví dụ cột tồn kho:

```sql
stock_on_hand INTEGER NOT NULL DEFAULT 0
    CHECK (stock_on_hand >= 0)
```

`INTEGER` nói “đây là số nguyên”; `CHECK` nói “không cho tồn âm”. Hai phần cùng cần thiết. Với một dòng đơn, yêu cầu có thể là:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Không đặt `quantity` thành `TEXT` chỉ vì dữ liệu đi vào API ở dạng chuỗi. Ứng dụng phải **kiểm tra và chuyển đổi có kiểm soát** từ request trước khi gửi tham số số nguyên tới DB.

### 4.2. Số lượng có thể vượt miền và phép tính có thể tràn

Nếu một bộ đếm có thể tích lũy hàng tỷ lượt, `INTEGER` có nguy cơ vượt giới hạn. Khi cộng/tính tổng, nên xem cả kiểu kết quả của biểu thức. PostgreSQL trả `BIGINT` cho `SUM(integer)`, nhưng điều đó **không ngăn cột `INTEGER` vượt giới hạn khi cập nhật giá trị của chính cột**.

Không thể sửa mọi lỗi tràn chỉ bằng việc đổi kiểu sau khi đã phát sinh dữ liệu sai. Cần đánh giá miền giá trị theo tăng trưởng, tính đúng phép toán và áp lực cập nhật.

### 4.3. Định danh có số vẫn không phải số để tính toán

Cùng “toàn chữ số” nhưng khác bản chất:

| Trường | Ý nghĩa | Lựa chọn |
|---|---|---|
| `inventory_count = 12` | Số lượng dùng cộng/trừ | `INTEGER` với `CHECK` |
| `customer_code = '000012'` | Mã được cấp, giữ số 0 đầu | `TEXT` hoặc `VARCHAR(n)` |
| `postal_code = '07000'` | Mã vùng/bưu chính | `TEXT` |
| `phone = '+84901234567'` | Chuỗi liên hệ | `TEXT` |
| `order_id = 1024` | ID nội bộ sinh từ hệ thống | `BIGINT` hoặc `UUID` tùy chiến lược |
| `external_transaction_id = '000045'` | Mã từ đối tác | `TEXT` để giữ đúng biểu diễn |

Nếu ép `'000012'` thành số `12`, hệ thống **mất số 0 đầu**. Với định danh bên ngoài, các ký tự như chữ cái, dấu gạch và cách viết hoa có thể là thành phần hợp lệ.

## 5. Tiền tệ, tỷ lệ và phép toán chính xác

### 5.1. Vì sao `FLOAT` không phù hợp để chốt tiền?

Kiểu dấu phẩy động nhị phân như `REAL` và `DOUBLE PRECISION` lưu **giá trị xấp xỉ**. Nhiều số thập phân quen thuộc, chẳng hạn 0,1, không có biểu diễn hữu hạn trong hệ nhị phân. Vì vậy một số phép cộng/so sánh có thể có sai số nhỏ.

Ngược lại, `NUMERIC(p, s)` / `DECIMAL(p, s)` cho phép lưu số **thập phân chính xác trong phạm vi precision/scale đã định**, thích hợp với số tiền và những tỷ lệ cần tính chính xác. Trong PostgreSQL, `p` là **tổng số chữ số có nghĩa**, `s` là số chữ số sau dấu thập phân; ví dụ `NUMERIC(12,2)` cho tối đa 10 chữ số phần nguyên và 2 chữ số phần thập phân.

| Ý nghĩa | Kiểu gợi ý | Lý do |
|---|---|---|
| Giá hàng trong VND, nghiệp vụ chỉ dùng VND nguyên | `NUMERIC(14,0)` hoặc `BIGINT` đơn vị VND | Không dùng dấu phẩy động; tính toán chính xác |
| Đơn giá có hai chữ số lẻ theo quy tắc nghiệp vụ | `NUMERIC(14,2)` | Độ chính xác thập phân được giới hạn rõ |
| Tỷ lệ chiết khấu 0 đến 1, cần bốn chữ số lẻ | `NUMERIC(5,4)` với `CHECK` | Dễ kiểm soát miền và quy tắc làm tròn |
| Đo nhiệt độ/cảm biến nhiều số thực | `DOUBLE PRECISION` nếu cho phép sai số | Tính toán số học gần đúng, nhanh và có miền rộng |
| Tồn kho theo chiếc | `INTEGER` | Không có phần lẻ |

Đoạn SQL minh họa:

```sql
CREATE TABLE pricing_example (
    product_code TEXT PRIMARY KEY,
    unit_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    discount_ratio NUMERIC(5, 4) NOT NULL DEFAULT 0
        CHECK (discount_ratio BETWEEN 0 AND 1)
);

INSERT INTO pricing_example
    (product_code, unit_price_vnd, discount_ratio)
VALUES ('MOU-01', 300000, 0.1250);

SELECT
    unit_price_vnd,
    discount_ratio,
    unit_price_vnd * (1 - discount_ratio) AS discounted_amount
FROM pricing_example
WHERE product_code = 'MOU-01';
```

Kết quả toán học trong ví dụ là `300000 × (1 − 0.1250) = 262500` VND. Tính tiền thực tế còn cần quy tắc **làm tròn khi nào**, áp dụng giảm giá theo dòng hay theo đơn, thuế, phí và đối soát.

**Lưu ý:** `NUMERIC(14,0)` không tự bác bỏ một đầu vào có phần lẻ; PostgreSQL có thể **làm tròn** theo scale khi gán. Nếu quy tắc nghiệp vụ cấm nhập tiền lẻ ngay từ đầu, hãy kiểm tra đầu vào và quy tắc chuyển đổi ở lớp ứng dụng hoặc một điểm kiểm tra trước khi ép kiểu.

### 5.2. Đơn vị lưu và đa tiền tệ

Hai cách thông dụng:

- **Lưu đơn vị tiền nguyên nhỏ nhất** (`BIGINT` hoặc kiểu nguyên phù hợp): ví dụ 10,25 USD được biểu diễn thành 1025 cent. Nhưng mỗi tiền tệ có số chữ số lẻ theo quy tắc riêng; cần lưu `currency_code` và chính sách diễn giải.
- **Lưu thập phân chính xác** (`NUMERIC`): có thể phù hợp với đa tiền tệ hoặc các phép tính tỷ giá, nhưng phải quy định scale và quy tắc làm tròn cho từng trường hợp.

Không có một scale mặc định duy nhất phù hợp với tất cả tiền tệ, tỷ giá và nhu cầu kế toán. **Đơn giá**, **tỷ giá**, **thuế suất** và **số tiền đã chốt** có thể cần độ chính xác khác nhau; không nên dùng một cột `FLOAT` chung cho tất cả.

### 5.3. Đừng nhầm “giá hiện tại” với “giá đã mua”

`products.current_price_vnd` là giá hiện hành; `order_items.unit_price_vnd` là giá đã chốt của giao dịch. Cả hai có thể dùng `NUMERIC(14,0)` trong ví dụ, nhưng **ý nghĩa và quy tắc sửa đổi khác nhau**. Thiết kế đúng kiểu không thay thế việc lưu snapshot lịch sử phù hợp.

## 6. Văn bản, mã, số điện thoại và Unicode

### 6.1. `TEXT`, `VARCHAR(n)` hay `CHAR(n)`?

Trong PostgreSQL:

- `TEXT`: chuỗi ký tự với độ dài thay đổi, không áp giới hạn số ký tự ở phần khai báo.
- `VARCHAR(n)`: chuỗi có giới hạn độ dài khai báo; hữu ích nếu giới hạn là một **ràng buộc thực sự** của miền giá trị.
- `CHAR(n)`: kiểu ký tự độ dài cố định, có hành vi đệm khoảng trắng và so sánh đặc thù; thường không cần dùng cho các mã chỉ vì chúng “thường có n ký tự”.

Với PostgreSQL, không có lợi thế hiệu năng tổng quát đáng tin để mặc định dùng `VARCHAR(255)` thay `TEXT`. Hãy chọn giới hạn khi nghiệp vụ thật sự quy định; nếu miền phức tạp hơn giới hạn độ dài, dùng `CHECK`.

```sql
sku TEXT NOT NULL UNIQUE
    CHECK (char_length(sku) BETWEEN 1 AND 64)
```

Nếu cần tránh khoảng trắng đầu/cuối, thêm `CHECK (sku = btrim(sku))` hoặc chuẩn hóa đầu vào theo hợp đồng API. `char_length` đo độ dài theo **ký tự** của DB, không phải byte; với Unicode, **một ký tự hiển thị** đôi khi gồm nhiều mã Unicode nên độ dài ký tự SQL không đồng nhất hoàn toàn với số ký tự mà người dùng nhìn thấy.

### 6.2. Số điện thoại và mã vùng: lưu như chuỗi

Số điện thoại có thể bắt đầu bằng `0` hoặc dấu `+`; có thể dùng mã quốc gia và dấu phân cách trong đầu vào. Không cộng/trừ hay sắp xếp số học trên số điện thoại.

```sql
phone_e164 TEXT,
postal_code TEXT
```

Ví dụ lưu `'+84901234567'`. Tên `phone_e164` hàm ý ứng dụng sẽ chuẩn hóa sang dạng E.164 trước khi lưu; cần dùng thư viện kiểm tra số điện thoại phù hợp thay vì chỉ một regex tự chế. Nếu lưu số gốc do người dùng nhập, nên đặt tên khác và xác định chính sách chuẩn hóa.

**Email** cũng là văn bản, không phải khóa định danh bất biến. Hãy cân nhắc chuẩn hóa, yêu cầu duy nhất, kiểm tra định dạng và cách xử lý so sánh hoa/thường. Trong PostgreSQL, `UNIQUE(email)` trên `TEXT` mặc định có thể phân biệt hoa/thường theo thiết lập so sánh; nếu muốn áp quy tắc so sánh không phân biệt hoa/thường, cần thiết kế chỉ mục/kiểu và chính sách dữ liệu một cách chủ ý.

### 6.3. Collation và cách sắp xếp

Chọn `TEXT` không có nghĩa phép `ORDER BY name` sẽ cho kết quả giống nhau ở mọi máy và ngôn ngữ. **Collation** ảnh hưởng tới sắp xếp và một số phép so sánh chuỗi; cách xử lý Unicode, phân biệt dấu và hoa/thường tùy cấu hình DBMS.

Khi ứng dụng phục vụ tiếng Việt, kiểm tra dữ liệu có dấu như “Ánh”, “Anh”, “Ân” bằng thiết lập collation thực tế. **Khớp chính xác ID hoặc mã kỹ thuật** và **tìm theo tên có dấu** có thể cần cách chuẩn hóa/chỉ mục khác nhau. Không tùy tiện bỏ dấu hoặc viết thường mọi chuỗi nếu làm mất ý nghĩa nghiệp vụ.

## 7. Ngày, giờ và múi giờ: ba loại ý nghĩa khác nhau

Một trong những lỗi khó phát hiện là dùng cùng một kiểu timestamp cho mọi khái niệm thời gian.

| Khái niệm | Ví dụ | Kiểu PostgreSQL thường phù hợp |
|---|---|---|
| **Ngày lịch** | Sinh nhật `1997-06-15`, ngày nghỉ lễ | `DATE` |
| **Giờ trong ngày** | Cửa hàng mở lúc `08:30` theo giờ địa phương | `TIME WITHOUT TIME ZONE` |
| **Thời điểm tuyệt đối** | Đặt hàng lúc `2026-12-15 09:30:00+07` | `TIMESTAMPTZ` |
| **Ngày giờ địa phương chưa gắn múi giờ** | Lịch hẹn `2026-12-20 09:00` tại một địa điểm | `TIMESTAMP WITHOUT TIME ZONE` **kèm thông tin múi giờ** khi cần xác định thời điểm thực |
| **Khoảng thời gian** | Thời hạn xử lý 2 ngày 3 giờ | `INTERVAL` tùy quy tắc |

### 7.1. `DATE` không phải `TIMESTAMP` đặt về 00:00

Ngày sinh chỉ mang ý nghĩa **ngày**. Nếu ép ngày sinh thành timestamp có múi giờ, việc chuyển múi giờ có thể khiến ngày hiển thị lệch. Dùng `DATE` khi bài toán không cần thời điểm.

### 7.2. `TIMESTAMPTZ` biểu diễn một thời điểm

Trong PostgreSQL, `TIMESTAMPTZ` lưu ý nghĩa **một thời điểm tuyệt đối** và khi truy vấn sẽ hiển thị theo múi giờ của phiên. Nó **không lưu lại nguyên văn tên múi giờ hoặc UTC offset đầu vào**.

```sql
SELECT
    TIMESTAMPTZ '2026-12-15 09:30:00+07'
        AT TIME ZONE 'UTC' AS utc_time,
    TIMESTAMPTZ '2026-12-15 09:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_time;
```

Trong ví dụ, `utc_time` là `2026-12-15 02:30:00` còn `local_time` là `2026-12-15 09:30:00`. Các giá trị ở kết quả `AT TIME ZONE` này là ngày giờ không kèm thông tin múi giờ; **thời điểm gốc vẫn chỉ là một**.

Đừng ghi một chuỗi ngày giờ địa phương không có offset vào `TIMESTAMPTZ` rồi mặc định các hệ thống sẽ hiểu giống nhau: kết quả có thể phụ thuộc `TimeZone` của phiên. API nên dùng định dạng ISO 8601 có offset hoặc quy tắc UTC rõ ràng.

### 7.3. Lịch hẹn tương lai cần ngữ cảnh địa phương

“Cửa hàng ở thành phố X mở cửa lúc 09:00 mỗi ngày” là **quy tắc giờ địa phương**, không chỉ một instant UTC. Nếu sự kiện diễn ra ở khu vực có thay đổi giờ mùa hè (DST), chuyển một lần sang UTC rồi tái sử dụng cho mọi ngày có thể sai.

Với lịch họp/lịch vận hành trong nhiều vùng, cần lưu **giờ địa phương và tên múi giờ IANA** (ví dụ `Asia/Ho_Chi_Minh`) hoặc mô hình lịch phù hợp. Với sự kiện đã xảy ra, `TIMESTAMPTZ` thường phù hợp để lưu mốc thực tế.

### 7.4. Lọc theo ngày mà không làm hỏng chỉ mục

Giả sử cần tìm đơn được đặt trong ngày 15/12/2026 theo giờ Việt Nam. Dùng khoảng **nửa mở [bắt đầu, kết thúc)** để không bỏ sót mili giây/vi giây cuối ngày:

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND placed_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07'
ORDER BY placed_at;
```

Mẫu so sánh cột trực tiếp với hai ranh giới cho phép chỉ mục trên `placed_at` có cơ hội được dùng hiệu quả hơn so với việc áp hàm tùy ý lên từng hàng rồi mới so sánh. Với múi giờ có DST, nên tính **hai mốc nửa đêm địa phương** theo quy tắc múi giờ thay vì giả định mọi ngày luôn đúng 24 giờ.

## 8. Boolean, trạng thái và miền giá trị hữu hạn

### 8.1. `BOOLEAN` chỉ phù hợp cho lựa chọn có/không

Ví dụ `is_active BOOLEAN NOT NULL DEFAULT TRUE` diễn đạt một thuộc tính hai trạng thái rõ ràng.

Nhưng `is_payment_success BOOLEAN` có thể thiếu ý nghĩa: nếu `FALSE` thì đang chờ, đã thất bại hay đã hủy? Lúc đó dùng một **miền trạng thái rõ ràng** sẽ tốt hơn.

```sql
status TEXT NOT NULL
    CHECK (status IN ('pending', 'succeeded', 'failed', 'cancelled'))
```

Đừng mã hóa trạng thái thành các số `1`, `2`, `3` mà không có định nghĩa và ràng buộc: mã số có thể khó đọc, thay đổi ngữ nghĩa và làm báo cáo nhầm.

### 8.2. Chọn `CHECK`, `ENUM` hay bảng tra cứu?

| Phương án | Phù hợp khi | Lưu ý |
|---|---|---|
| `TEXT` + `CHECK (... IN (...))` | Danh sách ngắn, ít thay đổi, học SQL cơ bản | Sửa danh sách cần thay constraint |
| `ENUM` của PostgreSQL | Tập giá trị được quản lý ở DB và tương đối ổn định | Thay đổi vòng đời giá trị phụ thuộc khả năng DDL, khó di chuyển DBMS hơn |
| Bảng tham chiếu + `FOREIGN KEY` | Danh mục có metadata, mô tả, thứ tự, được quản trị như dữ liệu | Thêm bảng và phép nối, nhưng mở rộng linh hoạt |
| `BOOLEAN` | Đúng hai trạng thái có ý nghĩa rõ | Không đủ diễn đạt quy trình nhiều bước |

**Không có một kiểu tối ưu cho mọi trạng thái.** Trạng thái đơn, trạng thái thanh toán và loại sản phẩm có vòng đời thay đổi khác nhau; nên thiết kế độc lập.

## 9. `NULL`, giá trị mặc định và sự khác biệt giữa “không có” với “không biết”

`NULL` trong SQL biểu diễn **vắng mặt/không biết một giá trị**, không đồng nghĩa với số 0, chuỗi rỗng hoặc `FALSE`.

| Dữ liệu | Ý nghĩa có thể có |
|---|---|
| `phone = NULL` | Chưa có số điện thoại |
| `phone = ''` | Chuỗi rỗng được nhập/lưu; thường nên từ chối nếu không có nghĩa nghiệp vụ |
| `discount_amount_vnd = 0` | Có giá trị và mức giảm bằng 0 |
| `discount_amount_vnd = NULL` | Chưa biết/không áp dụng, tùy đặc tả |
| `is_verified = FALSE` | Biết rõ là chưa xác minh, nếu quy tắc nghiệp vụ như vậy |
| `is_verified = NULL` | Không rõ trạng thái xác minh |

Một số quy tắc SQL cần nhớ:

```sql
-- Sai ý định: toán tử "=" không kiểm tra NULL theo cách thông thường.
SELECT customer_id FROM customers WHERE phone_e164 = NULL;

-- Đúng để tìm dữ liệu chưa có:
SELECT customer_id FROM customers WHERE phone_e164 IS NULL;
```

`NULL = NULL` không trả về `TRUE` trong logic SQL ba trị. Với nhiều loại ràng buộc, `CHECK` chỉ bác bỏ khi điều kiện là **FALSE**, còn biểu thức trả `UNKNOWN` do `NULL` có thể không bị bác bỏ. Vì vậy:

```sql
-- Chưa đủ để bắt quantity phải có giá trị:
quantity INTEGER CHECK (quantity > 0)

-- Cần ghép NOT NULL và CHECK:
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Tương tự, trong PostgreSQL, `UNIQUE` mặc định cho phép nhiều giá trị `NULL` vì chúng không được coi là bằng nhau để kiểm tra duy nhất; nếu miền dữ liệu cần “mỗi người đều phải có email duy nhất”, cần cả `NOT NULL` và `UNIQUE`. PostgreSQL có cơ chế `NULLS NOT DISTINCT` trong các phiên bản hỗ trợ nếu muốn cách đối xử với `NULL` khác đi.

**DEFAULT** chỉ điền giá trị khi câu lệnh không cung cấp cột hoặc chỉ định `DEFAULT`. Nó **không** ngăn ứng dụng cố tình gửi `NULL`. Hãy chọn `NOT NULL` khi nghiệp vụ thực sự cấm vắng mặt, và chọn default đúng ý nghĩa. Ví dụ `created_at DEFAULT now()` hợp lý cho thời điểm tạo; `birth_date DEFAULT CURRENT_DATE` là sai ngữ nghĩa vì “chưa biết ngày sinh” không có nghĩa “sinh hôm nay”.

## 10. Dữ liệu bán cấu trúc, tệp nhị phân và các kiểu đặc thù

### 10.1. Khi nào dùng `JSONB`?

Một số thuộc tính sản phẩm biến thiên theo danh mục, như loại switch bàn phím, độ phân giải màn hình hoặc chuẩn kết nối. PostgreSQL có `JSONB` để lưu cấu trúc JSON và truy vấn thuộc tính bên trong.

```sql
specifications JSONB NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(specifications) = 'object')
```

Ví dụ:

```json
{
  "connection": "bluetooth",
  "battery_rechargeable": true,
  "dpi": 1600
}
```

`JSONB` thích hợp cho metadata thay đổi cấu trúc, nhưng không nên là lý do nhét **mọi dữ liệu nghiệp vụ bắt buộc** vào một trường không được kiểm soát. ID, đơn giá, trạng thái thanh toán, khóa ngoại và các thuộc tính thường xuyên tham gia giao dịch vẫn nên được mô hình hóa rõ nếu cần ràng buộc và chỉ mục mạnh. PostgreSQL có cơ chế kiểm tra và lập chỉ mục JSONB, nhưng vẫn cần thiết kế riêng cho các trường quan trọng.

### 10.2. Dùng `BYTEA`, blob hay object storage?

Dữ liệu nhị phân có thể chứa hình ảnh hoặc tài liệu. PostgreSQL hỗ trợ `BYTEA`, nhưng ảnh sản phẩm dung lượng lớn, video hoặc nhiều file tải xuống thường được đặt trong **object storage**, còn database lưu đường dẫn/khóa đối tượng, metadata, quyền và thông tin kiểm tra tính toàn vẹn.

Không lưu đường dẫn hệ thống tạm hoặc URL public như một định danh bất biến nếu nó có thể thay đổi; dùng khóa lưu trữ ổn định theo thiết kế.

### 10.3. UUID, ARRAY, dữ liệu không gian

- **`UUID`:** phù hợp khi cần sinh định danh phân tán mà không dựa vào một bộ đếm tập trung; chiếm nhiều byte hơn một `BIGINT` nhưng có ưu thế trong một số mô hình tích hợp.
- **`ARRAY`:** hữu ích với một số dữ liệu thật sự là tập giá trị có cấu trúc đơn giản; nhưng danh sách ID quan hệ nhiều–nhiều thường nên dùng bảng liên kết để bảo đảm khóa ngoại và truy vấn rõ ràng.
- **`JSONB`:** thích hợp thuộc tính linh hoạt nhưng cần xem xét schema, chi phí cập nhật và chỉ mục.
- **Dữ liệu tọa độ/không gian:** nếu cần tìm bán kính, khoảng cách địa lý và phép toán địa lý chính xác, xem các kiểu/hỗ trợ chuyên dụng như PostGIS; đừng tự giả định cặp hai số `DOUBLE PRECISION` đủ mô tả mọi quy tắc địa lý.

Mục tiêu không phải nhớ càng nhiều kiểu càng tốt. Hãy chọn dựa vào **phép toán và ràng buộc thực sự cần**.

## 11. Thiết kế lược đồ hoàn chỉnh cho cửa hàng

Dưới đây là một ví dụ nhỏ với **PostgreSQL**. Giả định cửa hàng chỉ kinh doanh bằng VND nguyên, mỗi mã sản phẩm duy nhất, giá lúc mua phải được lưu riêng, một dòng đơn không trùng cặp đơn–sản phẩm và một lần thanh toán có mã yêu cầu duy nhất.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE
        CHECK (char_length(customer_code) BETWEEN 1 AND 32),
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0),
    email TEXT NOT NULL,
    phone_e164 TEXT,
    birth_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Quy tắc minh họa: không cho email trùng nếu so sánh sau lower().
-- Chính sách xác thực và chuẩn hóa email thật cần thiết kế bổ sung.
CREATE UNIQUE INDEX uq_customers_email_lower
    ON customers (lower(email));

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE
        CHECK (char_length(sku) BETWEEN 1 AND 64),
    product_name TEXT NOT NULL
        CHECK (char_length(btrim(product_name)) > 0),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL DEFAULT 0
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    specifications JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(specifications) = 'object')
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    requested_delivery_date DATE,
    status TEXT NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    amount_vnd NUMERIC(14,0) NOT NULL
        CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_transaction_id TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### Vì sao từng kiểu được chọn?

| Cột | Kiểu | Lý do theo ngữ nghĩa, miền và thao tác |
|---|---|---|
| `customer_id`, `order_id` | `BIGINT IDENTITY` | Định danh nội bộ, có thể tăng lớn; dùng làm PK/FK, không tính số học nghiệp vụ |
| `customer_code`, `sku` | `TEXT` + `UNIQUE` + độ dài | Mã có thể chứa chữ/số 0 đầu, cần tra cứu chính xác |
| `full_name`, `product_name` | `TEXT` + `CHECK` | Văn bản Unicode, phải có nội dung; hiển thị/tìm kiếm |
| `email` | `TEXT` + chỉ mục biểu thức | Văn bản, cách so khớp cần quy tắc riêng |
| `phone_e164` | `TEXT`, cho phép `NULL` | Số liên hệ, không phải số để tính |
| `birth_date` | `DATE` | Ngày lịch, không mang thời điểm |
| `placed_at`, `created_at` | `TIMESTAMPTZ` | Thời điểm sự kiện, lọc/sắp theo thời gian |
| `requested_delivery_date` | `DATE`, có thể `NULL` | Khách chọn ngày, chưa chắc chọn |
| `current_price_vnd`, `unit_price_vnd`, `amount_vnd` | `NUMERIC(14,0)` | Tính tiền chính xác theo VND nguyên |
| `stock_on_hand`, `quantity` | `INTEGER` + `CHECK` | Số lượng nguyên, miền không âm hoặc dương |
| `is_active` | `BOOLEAN` | Cờ hai trạng thái |
| `status` | `TEXT` + `CHECK` | Miền trạng thái hữu hạn, dễ đọc |
| `idempotency_key` | `TEXT` + `UNIQUE` | Token nhận diện yêu cầu; giữ nguyên biểu diễn |
| `specifications` | `JSONB` | Metadata linh hoạt theo loại sản phẩm |

**Điều chưa được schema này tự bảo đảm:** một đơn có ít nhất một dòng hàng; tổng thanh toán thành công không vượt số tiền đơn; giá được chốt khi đặt đơn; không bán vượt tồn khi nhiều người mua đồng thời. Những quy tắc **liên bảng hoặc liên giao dịch** cần thêm kiểm soát nghiệp vụ, transaction, khóa và/hoặc các cơ chế nâng cao. Kiểu dữ liệu đúng là **điều kiện cần, không phải điều kiện đủ** để toàn bộ hệ thống đúng.

### Nạp dữ liệu mẫu có tính nhất quán về kiểu

```sql
INSERT INTO customers
    (customer_code, full_name, email, phone_e164, birth_date)
VALUES
    ('000123', 'Nguyễn An', 'an@example.test',
     '+84901234567', DATE '1997-06-15');

INSERT INTO products
    (sku, product_name, current_price_vnd, stock_on_hand, specifications)
VALUES
    ('MOU-01', 'Chuột Bluetooth', 300000, 8,
     '{"connection": "bluetooth", "battery_rechargeable": true}'::jsonb);

-- Dùng khóa trả về từ DB trong ứng dụng, không suy đoán ID.
INSERT INTO orders (customer_id, requested_delivery_date, status)
SELECT customer_id, DATE '2026-12-20', 'created'
FROM customers
WHERE customer_code = '000123'
RETURNING order_id, placed_at;
```

Trong luồng thực tế, ứng dụng cần lấy `order_id` từ `RETURNING`, xác nhận sản phẩm và lưu dòng đơn **trong cùng transaction** với thao tác giữ hàng, thay vì tự đoán định danh sẽ bằng 1. Giá bán được lấy từ nguồn có thẩm quyền và ghi thành `unit_price_vnd` ở thời điểm chốt đơn.

## 12. Kiểu dữ liệu ảnh hưởng thế nào đến SQL và chỉ mục?

Một kiểu phù hợp giúp phép so sánh và sắp xếp mang đúng nghĩa:

- `INTEGER` hoặc `NUMERIC` sắp theo **giá trị số**: 2 < 10. Nếu lưu thành `TEXT`, thứ tự từ điển có thể xếp `'10'` trước `'2'`.
- `DATE` và `TIMESTAMPTZ` cho phép lọc/sắp theo thời gian và tính toán khoảng thời gian; chuỗi ngày viết không chuẩn dễ sai khi sắp.
- `TEXT` hỗ trợ so khớp chuỗi và tìm kiếm văn bản; collation và case-insensitive matching cần được chọn có chủ đích.
- `BOOLEAN` giúp truy vấn cờ rõ nghĩa; trạng thái nhiều mức cần kiểu/miền riêng.
- `JSONB` có toán tử và cơ chế chỉ mục riêng, nhưng chọn cách tìm phải dựa trên cấu trúc JSON thực tế.

Ví dụ chỉ mục thông dụng:

```sql
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC);

CREATE INDEX idx_products_active_price
ON products (is_active, current_price_vnd);
```

Đây chỉ là **ứng viên chỉ mục**. PostgreSQL đã tạo chỉ mục cho `PRIMARY KEY` và `UNIQUE`, nên tránh tạo chỉ mục trùng không cần thiết. Chi phí chỉ mục bao gồm dung lượng và thời gian cập nhật; hiệu quả phụ thuộc độ chọn lọc, dữ liệu và kế hoạch thực thi.

### Tránh ép kiểu trên cột khi có thể

Nếu `customer_id` là `BIGINT`, hãy truyền tham số có kiểu số nguyên phù hợp từ ứng dụng; không viết mọi khóa thành chuỗi rồi ép cột:

```sql
-- Không cần và có thể cản trở dùng index nếu ép cột sang TEXT:
SELECT * FROM customers WHERE customer_id::TEXT = '123';

-- Biểu thức rõ kiểu, phù hợp với cột:
SELECT * FROM customers WHERE customer_id = 123;
```

Một số DBMS có thể tối ưu được một số phép chuyển kiểu, nhưng không nên dựa vào chuyển kiểu ngầm một cách mơ hồ. Cố gắng thống nhất kiểu giữa **PK và FK**, giữa tham số ứng dụng và cột, và trong luồng ETL.

## 13. Chuyển kiểu và mở rộng schema an toàn

Thiết kế dữ liệu thường thay đổi. Ví dụ ban đầu `stock_on_hand` là `SMALLINT` nhưng nhu cầu tăng lên; hoặc cột `price` cũ là `TEXT` với dữ liệu `'300000'`, `'300.000'`, `'N/A'` trộn lẫn.

### 13.1. Chuyển chuỗi sang số không đơn giản là `ALTER COLUMN`

Cần xử lý:

1. **Khảo sát miền dữ liệu thật:** có `NULL`, chuỗi rỗng, số âm, dấu phân cách, ký hiệu tiền và giá trị vượt miền không?
2. **Định nghĩa chuyển đổi:** `'300.000'` là ba trăm nghìn hay ba trăm phẩy không? Quy tắc phân cách phụ thuộc locale; không tự suy đoán.
3. **Làm sạch và kiểm tra:** chuẩn hóa đầu vào, tách bản ghi lỗi và xác nhận trước khi ghi dữ liệu mới.
4. **Lập kế hoạch migration:** khi bảng lớn hoặc hệ thống cần hoạt động liên tục, cân nhắc thêm cột mới, backfill theo lô, viết/đọc song song có kiểm soát, chuyển ứng dụng rồi bỏ cột cũ.
5. **Xác minh sau thay đổi:** đếm bản ghi, so sánh tổng tiền, kiểm tra ràng buộc và index, quan sát truy vấn thực tế.

`ALTER TABLE` thay kiểu trực tiếp có thể cần khóa và viết lại bảng tùy phép đổi kiểu/DBMS; không giả định mọi thay đổi đều tức thì hoặc không gián đoạn.

### 13.2. Rủi ro từ hệ thống ngoài

API, message queue, ứng dụng di động và data warehouse có thể có kiểu số khác nhau. Trong JavaScript, kiểu `Number` không biểu diễn chính xác mọi số nguyên trên `2^53 − 1`; vì vậy ID `BIGINT` lớn có thể bị mất chính xác nếu đưa qua JSON dưới dạng số thông thường trong một số client. Cần quy ước rõ cho ID trên API, chẳng hạn biểu diễn `BIGINT` ID bằng chuỗi khi client không hỗ trợ số nguyên lớn an toàn.

Dữ liệu ngày giờ cũng cần **định dạng và múi giờ có hợp đồng**; đừng dùng chuỗi `'15/12/26'` khi hệ thống khác có thể đọc thành tháng/ngày/năm.

## 14. Bài tập thực hành và đáp án

### Bài 1 — Mã có số 0 đầu

Cửa hàng có mã đối tác `'000043'`. Có nên chọn `INTEGER` vì toàn chữ số không?

**Đáp án:** Không. Đây là mã định danh có biểu diễn quan trọng, nên dùng `TEXT`/`VARCHAR` và ràng buộc độ dài/định dạng, giữ nguyên số 0 đầu.

### Bài 2 — Giá tiền và số thực

Giá một sản phẩm là 12,50 USD và cần tính thuế. Nên lưu bằng `REAL` hay `NUMERIC`?

**Đáp án:** Ưu tiên `NUMERIC` có precision/scale phù hợp hoặc số nguyên theo đơn vị tiền nhỏ nhất kèm mã tiền tệ. `REAL` là gần đúng, không phù hợp làm nguồn chốt tiền cần đối soát chính xác.

### Bài 3 — Cờ hay trạng thái

Một khoản thanh toán có thể `pending`, `succeeded` hoặc `failed`. Có nên chỉ dùng `is_paid BOOLEAN`?

**Đáp án:** Không đủ để thể hiện ba trạng thái. Dùng một trường trạng thái có miền hữu hạn; có thể suy ra “đã thanh toán?” từ dữ liệu trạng thái và quy tắc đối soát.

### Bài 4 — Ngày sinh và thời điểm

Hai trường `birth_date` và `ordered_at` nên chọn kiểu nào?

**Đáp án:** `birth_date DATE` vì chỉ là ngày lịch; `ordered_at TIMESTAMPTZ` vì cần mốc thời gian tuyệt đối và có thể đổi hiển thị theo múi giờ.

### Bài 5 — `NULL` có vượt được `CHECK`?

Trường `quantity INTEGER CHECK (quantity > 0)` có thể nhận `NULL` không?

**Đáp án:** Có. Với `NULL`, phép so sánh trả `UNKNOWN`, và `CHECK` không loại bỏ. Muốn cấm thiếu dữ liệu phải có `NOT NULL`.

### Bài 6 — Sắp xếp chuỗi số

Bảng lưu `quantity` là `TEXT`, gồm `'2'`, `'10'`, `'9'`. Sắp tăng bằng `ORDER BY quantity` có đúng thứ tự số không?

**Đáp án:** Không bảo đảm. Thứ tự chuỗi có thể là `'10'`, `'2'`, `'9'` theo so sánh từ điển. Dùng kiểu số và kiểm tra miền nếu dữ liệu mang ý nghĩa số lượng.

### Bài 7 — Hai kiểu giá

Vì sao `products.current_price_vnd` và `order_items.unit_price_vnd` dù cùng kiểu `NUMERIC(14,0)` vẫn phải là hai cột?

**Đáp án:** Một cột là giá **hiện tại** có thể thay đổi; cột kia là giá **lịch sử đã chốt** để bảo vệ tổng tiền và khả năng kiểm tra đơn hàng. Kiểu giống nhau nhưng sự thật nghiệp vụ khác nhau.

### Bài 8 — ID lớn qua API

Ứng dụng dùng `BIGINT` ID, phía web dùng JavaScript `Number`. Nguy cơ xuất hiện khi ID vượt giới hạn số nguyên an toàn?

**Đáp án:** JavaScript `Number` có thể làm tròn và mất độ chính xác. Hợp đồng API nên truyền ID dưới dạng chuỗi hoặc dùng cách biểu diễn nguyên lớn phù hợp và nhất quán.

### Bài 9 — Metadata linh hoạt

Sản phẩm bàn phím cần lưu `switch_type`, màn hình cần `refresh_rate`. Có nên đưa `product_id`, `price` và `stock` vào cùng một trường `JSONB` cho đơn giản?

**Đáp án:** Có thể dùng `JSONB` cho thuộc tính linh hoạt theo danh mục, nhưng các trường khóa, giá và tồn kho tham gia giao dịch/ràng buộc thường nên có cột rõ ràng. Hạn chế sử dụng `JSONB` như nơi thay thế toàn bộ mô hình nghiệp vụ.

## 15. Checklist khi đánh giá một cột dữ liệu

| Câu hỏi | Ví dụ quyết định |
|---|---|
| Đó là **đại lượng** hay **định danh**? | `quantity INTEGER`, `phone_e164 TEXT` |
| Có cần giữ biểu diễn (số 0 đầu, ký tự `+`, dấu gạch)? | `sku TEXT` |
| Min/max và số chữ số lẻ là gì? | `NUMERIC(14,0)` + `CHECK` cho VND |
| Giá trị có thể thiếu không? Thiếu nghĩa là gì? | `birth_date DATE NULL`, `created_at TIMESTAMPTZ NOT NULL` |
| Có quy tắc duy nhất hay tham chiếu không? | `UNIQUE(sku)`, `FOREIGN KEY(customer_id)` |
| Người dùng cần tính toán/sắp/lọc kiểu gì? | `TIMESTAMPTZ` cho dải thời gian; `INTEGER` cho số lượng |
| Có yêu cầu so sánh Unicode/hoa thường không? | Email và tên cần chính sách riêng |
| Giá trị có thể tăng hoặc thay đổi định dạng không? | `BIGINT` cho bộ đếm rất lớn; plan migration |
| Dữ liệu cần liên thông API, queue hay warehouse không? | Chuẩn hóa kiểu ID, tiền, ngày giờ |
| Cột có cần chỉ mục không? | Dựa vào truy vấn thực tế, độ chọn lọc và chi phí ghi |

## 16. Ghi nhớ cốt lõi

**Chọn kiểu dữ liệu là một quyết định về mô hình nghiệp vụ, không chỉ là tối ưu dung lượng.** Một cột tốt phải truyền tải đúng ý nghĩa, biểu diễn đủ miền giá trị, hỗ trợ thao tác cần thiết và đi kèm ràng buộc toàn vẹn.

- **Số lượng** dùng số nguyên với miền hợp lệ; **mã và số điện thoại** là văn bản dù có nhiều chữ số.
- **Tiền và tỷ lệ tài chính** cần biểu diễn thập phân chính xác hoặc đơn vị tiền nguyên với quy tắc làm tròn rõ ràng; hạn chế dùng `FLOAT` để chốt tiền.
- **Ngày sinh** là `DATE`; **thời điểm sự kiện** thường là `TIMESTAMPTZ`; lịch hẹn địa phương cần bối cảnh múi giờ.
- **`NULL` khác 0, rỗng và false**; `NOT NULL`, `CHECK`, `UNIQUE` và `FOREIGN KEY` bảo vệ các quy tắc khác nhau.
- **Kiểu dữ liệu, truy vấn, chỉ mục, giao dịch và định dạng trao đổi** cần được thiết kế đồng bộ.

Trong **DATABASE_FUNDAMENTALS**, việc chọn đúng kiểu dữ liệu là nền tảng để các phần tiếp theo về SQL, chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục và kho dữ liệu hoạt động chính xác, dễ kiểm thử và dễ bảo trì.
