# Chọn kiểu dữ liệu cho định danh, tiền tệ, số lượng và thời điểm

> **Chương:** Thực hành tổng hợp  
> **Phạm vi:** DATABASE_FUNDAMENTALS — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Bài toán tổng hợp

Một cửa hàng trực tuyến bán cả sản phẩm tính theo chiếc và hàng hóa cân theo khối lượng. Hệ thống cần tạo đơn, lưu dòng hàng, nhận kết quả thanh toán từ nhà cung cấp, cập nhật tồn kho và lập báo cáo theo ngày.

Một đơn hàng có các dữ liệu sau:

- Mã đơn nội bộ và mã đơn hiển thị cho khách.
- Khách hàng và các sản phẩm được đặt.
- Số lượng có thể là 2 chiếc hoặc 1,25 kg (một phẩy hai năm kg).
- Đơn giá, thành tiền, thuế, giảm giá và tổng tiền.
- Mã tiền tệ của đơn.
- Ngày nghiệp vụ và thời điểm đơn được tạo.
- Một hoặc nhiều lần thử thanh toán, capture hoặc refund.
- Mã giao dịch do cổng thanh toán cấp.
- Thời điểm sự kiện thanh toán xảy ra và thời điểm hệ thống nhận được sự kiện.

Nếu chọn kiểu dữ liệu chỉ dựa vào hình thức của giá trị, hệ thống dễ gặp lỗi:

- Dùng tên đơn hàng làm ID khiến đổi tên làm hỏng tham chiếu.
- Dùng JavaScript Number cho BIGINT có thể làm mất chính xác số nguyên lớn.
- Dùng DOUBLE PRECISION cho tiền có thể tạo sai số khi cộng và đối soát.
- Dùng INTEGER cho khối lượng khiến không lưu được phần lẻ.
- Dùng FLOAT cho số lượng làm phát sinh sai số đo.
- Lưu ngày giao hàng dưới dạng timestamp UTC có thể làm ngày lịch bị lệch.
- Lưu thời điểm thanh toán bằng timestamp không timezone khiến không xác định được instant.
- Dùng số thứ tự dòng hàng làm định danh khiến thao tác sắp xếp lại làm sai liên kết.
- Coi mã giao dịch bên ngoài là số nguyên có thể làm mất số 0 đầu hoặc ký tự trong mã.

Bài thực hành này kết hợp các kiến thức về kiểu dữ liệu, khóa, ràng buộc toàn vẹn, giao dịch, truy cập ứng dụng và vận hành database. Ta sẽ đi từ yêu cầu nghiệp vụ đến schema, mapping ứng dụng, câu lệnh SQL và bộ kiểm thử.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn kiểu định danh nội bộ, mã nghiệp vụ và external ID phù hợp.
2. Phân biệt số tiền chính xác với số dấu phẩy động gần đúng.
3. Chọn precision/scale và quy tắc làm tròn cho tiền nhiều currency.
4. Phân biệt số lượng đếm được với số lượng đo lường.
5. Chọn DATE, TIME và TIMESTAMPTZ theo ý nghĩa thời gian.
6. Ánh xạ các kiểu SQL sang kiểu ứng dụng mà không mất dữ liệu.
7. Dùng primary key, foreign key, unique và check constraint để bảo vệ dữ liệu.
8. Viết thao tác parameterized SQL và transaction an toàn.
9. Kiểm thử các trường hợp biên và round-trip qua driver.
10. Giải thích trade-off của mỗi lựa chọn kiểu dữ liệu.

## 2. Đọc yêu cầu trước khi chọn kiểu

Trước khi thiết kế, hãy biến mô tả nghiệp vụ thành các câu hỏi có thể kiểm chứng.

| Trường dữ liệu | Câu hỏi nghiệp vụ | Hệ quả thiết kế |
|---|---|---|
| Order ID | ID do một database tạo hay nhiều service có thể tạo độc lập? | BIGINT identity hoặc UUID |
| Order number | Có phải mã khách nhìn thấy? Có thể đổi định dạng? | Tách khỏi primary key |
| Provider transaction ID | Có chữ cái, số 0 đầu hoặc namespace provider/account không? | Lưu dạng chuỗi, unique theo đúng namespace nguồn |
| Amount | Có cần đối soát chính xác? Hỗ trợ nhiều currency? | NUMERIC/DECIMAL hoặc integer minor units |
| Currency | Mỗi đơn có một currency hay nhiều currency? | Lưu currency code và quy tắc scale |
| Quantity | Đếm chiếc hay cân/đo có phần lẻ? | Kiểu nguyên hoặc NUMERIC |
| Unit of measure | kg, lít, mét, chiếc có được trộn không? | Lưu đơn vị và kiểm tra tính tương thích |
| Order date | Là ngày nghiệp vụ hay một thời điểm chính xác? | DATE hoặc TIMESTAMPTZ |
| Created at | Cần so sánh instant giữa các vùng? | TIMESTAMPTZ |
| Delivery slot | Giờ giao theo lịch địa phương hay instant đã xác nhận? | TIME + timezone vùng, hoặc TIMESTAMPTZ |

### 2.1. Tách các khái niệm có tên gần giống nhau

Một đơn hàng có thể có:

- **order_id:** định danh nội bộ, không đổi khi sửa thông tin hiển thị.
- **order_number:** mã nghiệp vụ để nhân viên/khách tra cứu.
- **order_date:** ngày nghiệp vụ tính theo lịch cửa hàng.
- **created_at:** instant hệ thống ghi nhận đơn.
- **quantity:** số lượng theo đơn vị đo.
- **unit_price:** đơn giá cho một đơn vị đo.
- **line_total:** thành tiền của dòng hàng sau quy tắc tính/rounding.
- **order_total:** tổng tiền đã được xác nhận theo currency.
- **provider_transaction_id:** mã do cổng thanh toán cấp.
- **idempotency_key:** khóa nhận diện yêu cầu để tránh xử lý lặp.

Không gộp các khái niệm này vào một trường chỉ vì chúng đều là chuỗi số hoặc đều chứa ngày giờ.

## 3. Chọn kiểu cho định danh

Định danh phải nhận diện cùng một thực thể qua đổi tên, sắp xếp, dịch thuật và thay đổi nghiệp vụ. Giá trị hiển thị cho con người không nên tự động trở thành khóa.

### 3.1. BIGINT identity cho ID nội bộ

Nếu một database trung tâm tạo ID, BIGINT identity là lựa chọn đơn giản:

~~~sql
CREATE TABLE order_identity_example (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
);
~~~

Ưu điểm:
- 8 byte trong PostgreSQL.
- Index và foreign key tương đối gọn so với UUID dạng 16 byte.
- Dễ đọc trong log nội bộ hơn UUID.
- Database quản lý cấp ID.

Giới hạn và lưu ý:
- BIGINT có miền số nguyên 64-bit có dấu.
- Sequence có thể có khoảng trống; không bảo đảm liên tục.
- ID tăng dần không biểu diễn thứ tự commit hoặc thứ tự hiển thị.
- Khi tạo ID ở nhiều service/database độc lập, cần cơ chế cấp ID phân tán hoặc chọn UUID.
- Không dùng ID tuần tự làm bí mật hoặc cơ chế authorization.

### 3.2. UUID khi cần tạo ID độc lập

UUID phù hợp khi nhiều service cần tạo ID mà không hỏi một sequence trung tâm, hoặc dữ liệu được tạo offline rồi đồng bộ.

~~~sql
CREATE TABLE imported_events (
    event_id UUID PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

UUID có kích thước và đặc tính index khác BIGINT. UUID ngẫu nhiên có thể làm index locality kém hơn ID tăng dần; các phiên bản UUID có tính sắp xếp theo thời gian có thể có đặc tính khác. Chọn theo hệ sinh thái và DBMS, không chỉ vì UUID có vẻ hiện đại.

### 3.3. Mã nghiệp vụ và mã hiển thị là trường riêng

Ví dụ:

~~~sql
CREATE TABLE order_number_example (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_number TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Order number có thể theo quy tắc như `WEB-2026-000123`. Nó giúp con người tra cứu nhưng không cần thay thế order_id. Nếu mã đơn chỉ duy nhất theo cửa hàng hoặc tenant, unique constraint cần gồm phạm vi đó.

### 3.4. External ID phải giữ nguyên định dạng nguồn

Mã giao dịch từ provider có thể là `00001234`, `TX-A91` hoặc một chuỗi chỉ có chữ số. Lưu TEXT để giữ nguyên định dạng và namespace:

~~~sql
CREATE TABLE provider_transactions (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    provider_code TEXT NOT NULL,
    provider_account_id TEXT NOT NULL,
    provider_transaction_id TEXT NOT NULL,
    UNIQUE (provider_code, provider_account_id, provider_transaction_id)
);
~~~

Không ép external ID thành INTEGER/BIGINT nếu nó là mã định danh, không phải đại lượng để tính toán. Cùng một chuỗi có thể được hai provider cấp độc lập, vì vậy uniqueness thường cần bao gồm provider/account/environment theo hợp đồng nguồn.

### 3.5. BIGINT và JavaScript

JavaScript Number chỉ biểu diễn chính xác mọi số nguyên trong phạm vi an toàn đến 9.007.199.254.740.991. BIGINT SQL có miền rộng hơn.

Nếu driver chuyển BIGINT lớn thành Number, ID có thể bị làm tròn. Dùng BigInt hoặc chuỗi decimal theo cấu hình driver/API. JSON không serialize BigInt trực tiếp theo mặc định; API thường trả ID lớn dưới dạng chuỗi.

## 4. Chọn kiểu cho tiền tệ và số tiền

Tiền là dữ liệu cần tính toán và đối soát chính xác. Không nên dùng kiểu dấu phẩy động nhị phân cho giá trị tài chính cần khớp từng đơn vị nhỏ nhất.

### 4.1. NUMERIC/DECIMAL thay cho FLOAT/DOUBLE

Trong PostgreSQL, NUMERIC(p,s) lưu số thập phân chính xác theo precision và scale được khai báo.

Ví dụ:

~~~sql
CREATE TABLE price_examples (
    unit_price NUMERIC(20, 6) NOT NULL,
    final_amount NUMERIC(20, 4) NOT NULL
);
~~~

- NUMERIC(20,6) cho phép tổng cộng 20 chữ số, 6 chữ số sau dấu thập phân.
- NUMERIC(20,4) cho phép tổng cộng 20 chữ số, 4 chữ số sau dấu thập phân.
- Precision/scale phải đủ cho miền nghiệp vụ và phép tính trung gian.
- Giá trị vượt scale có thể được làm tròn theo semantics của DBMS khi gán vào cột; phải xác minh và không dựa vào hành vi ngầm.

FLOAT/REAL/DOUBLE phù hợp với số đo gần đúng hoặc tính toán khoa học chấp nhận sai số. Chúng không phải lựa chọn mặc định cho tiền cần đối soát.

### 4.2. Không chỉ chọn scale theo số chữ số hiển thị

Một currency có thể hiển thị 0, 2 hoặc 3 chữ số thập phân theo quy ước đơn vị nhỏ nhất. Nhưng đơn giá, thuế suất và phép tính trung gian có thể cần nhiều chữ số hơn.

Ví dụ:
- Đơn giá theo kg có thể là 12.345678.
- Số lượng là 0.125 kg.
- Thành tiền chưa làm tròn là 1.54320975.
- Số tiền cuối cùng phải tuân theo minor unit và chính sách làm tròn của currency.

Do đó, cần phân biệt:
1. Precision của dữ liệu đầu vào.
2. Precision của phép tính trung gian.
3. Scale của số tiền cuối cùng được ghi nhận/thanh toán.
4. Scale hiển thị trên giao diện.

### 4.3. Lưu currency code cùng số tiền

Số 100.00 không cho biết đó là VND, USD hay EUR. Mỗi amount cần đi cùng currency code:

~~~sql
CREATE TABLE currency_metadata_example (
    currency_code TEXT PRIMARY KEY
        CHECK (currency_code ~ '^[A-Z]{3}$'),
    minor_unit SMALLINT NOT NULL
        CHECK (minor_unit BETWEEN 0 AND 4)
);
~~~

Ví dụ bảng quy tắc currency có thể khai báo:
- VND: minor_unit = 0.
- USD: minor_unit = 2.
- KWD: minor_unit = 3.

Các giá trị trên minh họa currency scale phổ biến; hệ thống phải lấy danh mục được quản lý và cập nhật theo chính sách nghiệp vụ/chuẩn đang sử dụng. Không suy ra currency chỉ từ locale hoặc vị trí người dùng.

### 4.4. Lưu amount bằng NUMERIC

Một thiết kế tổng quát cho hệ thống hỗ trợ nhiều currency:

~~~sql
CREATE TABLE payment_amounts (
    payment_amount_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    currency_code TEXT NOT NULL REFERENCES currency_metadata_example(currency_code),
    amount NUMERIC(20, 4) NOT NULL CHECK (amount >= 0)
);
~~~

Ở đây NUMERIC(20,4) giữ độ chính xác thập phân và cho phép lưu giá trị trung gian với tối đa bốn chữ số phần lẻ. Quy tắc nghiệp vụ vẫn phải xác minh rằng số tiền cuối cùng tuân theo minor_unit của currency.

Không thể viết một CHECK constraint thông thường tham chiếu trực tiếp sang hàng currencies để đọc minor_unit. Có thể kiểm tra trong transaction/application, hoặc dùng trigger/thiết kế bảng phù hợp nếu muốn DBMS cưỡng chế quy tắc này.

### 4.5. Lựa chọn khác: integer minor units

Có thể lưu số tiền đã chốt dưới dạng số nguyên của đơn vị nhỏ nhất:
- 12.34 USD → 1234 cents.
- 500 VND → 500 đơn vị VND.
- 1.234 KWD → 1234 fils.

Ví dụ:

~~~sql
CREATE TABLE settled_payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    currency_code TEXT NOT NULL REFERENCES currency_metadata_example(currency_code),
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0)
);
~~~

Ưu điểm:
- Số nguyên chính xác.
- Không có sai số binary floating point.
- Hợp với khoản tiền đã chốt theo minor unit.

Điều cần quản lý:
- Mỗi currency có scale riêng.
- Phải biết minor_unit khi chuyển đổi để hiển thị.
- Cần kiểm soát overflow BIGINT.
- Không tiện cho các phép tính trung gian có phần lẻ như thuế phân bổ hoặc giá theo đơn vị đo.
- Phải quy định rõ rounding trước khi chuyển sang minor units.

Một hệ thống có thể dùng NUMERIC cho giá/thuế và integer minor units cho khoản thanh toán đã chốt. Quan trọng là hợp đồng và conversion rule rõ ràng.

### 4.6. Quy tắc làm tròn

Giả sử giá trị chưa làm tròn là 123.4567:
- Currency có 0 minor digits: kết quả theo chính sách làm tròn ở scale 0.
- Currency có 2 minor digits: làm tròn ở scale 2.
- Currency có 3 minor digits: làm tròn ở scale 3.

Không mặc định mọi ngôn ngữ và DBMS có cùng rounding mode. Hãy quy định:
- Rounding mode.
- Làm tròn ở cấp dòng hay cấp tổng.
- Thời điểm làm tròn.
- Quy tắc cho refund, tax và discount.
- Cách lưu giá trị gốc và giá trị đã chốt nếu cần audit.

Ví dụ PostgreSQL:

~~~sql
SELECT
    ROUND(123.4567::NUMERIC, 0) AS zero_digits,
    ROUND(123.4567::NUMERIC, 2) AS two_digits,
    ROUND(123.4567::NUMERIC, 3) AS three_digits;
~~~

Đây là minh họa phép làm tròn; chính sách tài chính của hệ thống phải xác định kết quả được chấp nhận.

### 4.7. Không cộng các currency khác nhau

Không cộng 100 USD với 100 VND như thể cùng đơn vị. Báo cáo cần GROUP BY currency hoặc quy đổi về reporting currency bằng tỷ giá có:
- Currency nguồn và đích.
- Giá trị tỷ giá.
- Thời điểm hiệu lực.
- Nguồn tỷ giá.
- Quy tắc rounding.

## 5. Chọn kiểu cho số lượng và đơn vị đo

Không phải mọi quantity đều là số nguyên. Cửa hàng có thể bán:
- 3 chiếc bàn.
- 1,25 kg táo.
- 0,75 lít dầu.
- 2,5 mét dây.

### 5.1. Số lượng đếm được

Với số lượng sản phẩm nguyên chiếc, dùng INTEGER hoặc BIGINT tùy miền tối đa:

~~~sql
CREATE TABLE stock_by_piece (
    product_id BIGINT NOT NULL,
    available_quantity BIGINT NOT NULL
        CHECK (available_quantity >= 0),
    PRIMARY KEY (product_id)
);
~~~

Không dùng FLOAT cho số lượng chiếc. Một sản phẩm không thể có 2.5 chiếc nếu nghiệp vụ không định nghĩa việc bán từng phần.

### 5.2. Số lượng đo lường

Với khối lượng/thể tích/chiều dài, dùng NUMERIC có scale theo độ chính xác cần thiết:

~~~sql
CREATE TABLE measured_stock (
    product_id BIGINT NOT NULL,
    available_quantity NUMERIC(18, 3) NOT NULL
        CHECK (available_quantity >= 0),
    unit_code TEXT NOT NULL,
    PRIMARY KEY (product_id, unit_code)
);
~~~

NUMERIC(18,3) cho tối đa 18 chữ số tổng cộng, 3 chữ số phần thập phân. Chọn scale theo độ chính xác cân/đo và nghiệp vụ; không phải mọi hàng hóa đều cần ba chữ số.

### 5.3. Số lượng và đơn vị phải đi cùng nhau

Giá trị 10 không có ý nghĩa đầy đủ nếu không biết là 10 chiếc, 10 kg hay 10 lít.

Cần:
- Lưu unit_code.
- Xác định nhóm đơn vị tương thích.
- Quy định có cho phép phần lẻ hay không.
- Quy định conversion giữa đơn vị (g ↔ kg, ml ↔ L).
- Tránh cộng số lượng khác đơn vị nếu chưa chuyển đổi.

Ví dụ, 1 kg và 500 g có thể cộng sau khi quy đổi về cùng base unit; 1 kg và 1 chiếc thì không.

### 5.4. Bảo vệ quy tắc số lượng nguyên

Trong schema tổng hợp, có thể lưu quantity dạng NUMERIC để hỗ trợ hàng cân, nhưng cần ràng buộc số nguyên với loại hàng đếm chiếc:

~~~sql
CREATE TABLE order_item_quantity_example (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    quantity_kind TEXT NOT NULL
        CHECK (quantity_kind IN ('COUNT', 'MEASURE')),
    unit_code TEXT NOT NULL,
    CHECK (
        quantity_kind <> 'COUNT'
        OR quantity = TRUNC(quantity)
    )
);
~~~

Ràng buộc này bảo vệ quy tắc số nguyên cho COUNT. Cần thêm validation để unit_code tương thích với quantity_kind; có thể dùng bảng danh mục đơn vị và trigger/logic transaction nếu quy tắc phụ thuộc bảng khác.

### 5.5. Tồn kho và số lượng đã đặt

Không dùng một cột quantity duy nhất cho mọi trạng thái. Thường cần phân biệt:
- On hand: số lượng thực tế trong kho.
- Reserved: số lượng đã giữ cho đơn.
- Available: số lượng có thể bán.
- Damaged/blocked: số lượng không thể bán.

Bất biến có thể là available = on_hand - reserved - blocked theo định nghĩa nghiệp vụ. Nếu lưu cả giá trị dẫn xuất để đọc nhanh, cần quy định transaction cập nhật và cách reconciliation khi lệch.

## 6. Chọn kiểu cho ngày và thời điểm

Từ “ngày” và “thời gian” trong nghiệp vụ có thể chỉ những khái niệm khác nhau.

| Ý nghĩa | Kiểu PostgreSQL | Ví dụ |
|---|---|---|
| Ngày nghiệp vụ | DATE | 2026-12-15 |
| Ngày giao dự kiến | DATE | 2026-12-18 |
| Giờ mở cửa địa phương | TIME | 09:00 |
| Ngày giờ tường, không timezone | TIMESTAMP | 2026-12-15 09:00 |
| Instant của sự kiện | TIMESTAMPTZ | 2026-12-15T02:00:00Z |
| Timezone vùng | TEXT/IANA zone name | Asia/Ho_Chi_Minh |

### 6.1. DATE cho ngày lịch

Order date, ngày sinh, ngày nghỉ hoặc ngày giao dự kiến thường là ngày lịch. Chúng không phải instant.

~~~sql
CREATE TABLE delivery_plans (
    order_id BIGINT PRIMARY KEY,
    delivery_date DATE NOT NULL
);
~~~

Không chuyển DATE thành midnight UTC rồi hiển thị ở timezone khác; điều đó có thể làm ngày lịch bị lùi hoặc tiến một ngày.

### 6.2. TIMESTAMPTZ cho instant

created_at, paid_at, webhook_received_at và event_occurred_at thường cần biểu diễn một thời điểm có thể so sánh giữa các hệ thống.

Trong PostgreSQL:

~~~sql
CREATE TABLE order_events_example (
    event_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ(6) NOT NULL,
    received_at TIMESTAMPTZ(6) NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

TIMESTAMPTZ lưu instant; PostgreSQL hiển thị theo timezone của session. Nó không giữ lại tên timezone vùng gốc được gửi lên. Nếu cần giữ timezone người dùng chọn, lưu riêng tên vùng như Asia/Ho_Chi_Minh.

### 6.3. TIMESTAMP không timezone cho giờ tường

TIMESTAMP WITHOUT TIME ZONE phù hợp khi giá trị là giờ trên lịch địa phương và timezone được quản lý riêng, ví dụ một lịch hẹn “09:00 tại chi nhánh”. Nó không tự xác định được instant.

Nếu cần tính thời điểm thực tế, phải có ngày và timezone vùng để chuyển đổi, xử lý DST và các giờ mơ hồ/không tồn tại.

### 6.4. Phân biệt event time và ingestion time

Một webhook thanh toán có thể xảy ra ở provider lúc 10:00 nhưng hệ thống nhận lúc 10:00:08 do mạng hoặc retry.

Lưu riêng:
- occurred_at: thời điểm provider nói sự kiện xảy ra.
- received_at: thời điểm ứng dụng nhận payload.
- processed_at: thời điểm xử lý hoàn tất nếu cần.

Không ghi đè event time bằng thời điểm nhận vì sẽ làm sai báo cáo latency, thứ tự và kỳ đối soát.

### 6.5. Timezone và giờ mùa hè

Offset như +07:00 là độ lệch tại một thời điểm; Asia/Ho_Chi_Minh là timezone vùng có quy tắc lịch sử. Với lịch lặp ở vùng có DST, chỉ lưu offset cố định có thể làm lịch bị sai sau khi quy tắc đổi.

Đối với instant, lưu TIMESTAMPTZ. Đối với lịch địa phương lặp, lưu local date/time và timezone vùng cùng quy tắc lịch. Đối với ngày lịch, dùng DATE.

### 6.6. Precision timestamp

PostgreSQL hỗ trợ timestamp precision đến microsecond. Một số kiểu ứng dụng hoặc driver chỉ giữ millisecond. Nếu đọc timestamp microsecond qua kiểu chỉ hỗ trợ millisecond rồi ghi lại, phần precision thấp hơn có thể mất.

Hãy kiểm tra round-trip với đúng driver và kiểu ứng dụng. Nếu thứ tự sự kiện phải tuyệt đối, timestamp không đủ; dùng sequence, event offset hoặc version bổ sung.

## 7. Bảng mapping từ SQL sang ứng dụng

Mapping dưới đây là gợi ý phổ biến. Driver và ORM cụ thể có thể có hành vi khác, nên phải xác minh bằng test.

| Ý nghĩa | PostgreSQL | Java | JavaScript | Python | .NET |
|---|---|---|---|---|---|
| ID 64-bit | BIGINT | long/Long | BigInt hoặc string | int | long |
| ID phân tán | UUID | UUID | string/UUID library | uuid.UUID | Guid |
| Mã ngoài | TEXT | String | string | str | string |
| Tiền chính xác | NUMERIC | BigDecimal | decimal library/string | Decimal | decimal |
| Số lượng đo | NUMERIC | BigDecimal | decimal library/string | Decimal | decimal |
| Cờ | BOOLEAN | boolean/Boolean | boolean | bool | bool |
| Ngày lịch | DATE | LocalDate | date-only string/library | date | DateOnly |
| Instant | TIMESTAMPTZ | Instant/OffsetDateTime | Date hoặc thư viện hỗ trợ precision cao | aware datetime | DateTimeOffset |

### 7.1. Java

- BIGINT ánh xạ long/Long; Long nullable nếu cột có thể NULL.
- NUMERIC ánh xạ BigDecimal.
- DATE ánh xạ LocalDate.
- TIMESTAMPTZ có thể ánh xạ OffsetDateTime theo hỗ trợ của JDBC driver.
- UUID ánh xạ UUID.

Không tạo BigDecimal từ double nếu cần giữ chính xác giá trị decimal ban đầu; dùng chuỗi hoặc nguồn decimal chính xác.

### 7.2. JavaScript

- BIGINT cần BigInt hoặc string theo driver; tránh Number nếu vượt safe integer.
- NUMERIC nên giữ string hoặc dùng decimal library; không parse mặc định sang Number khi cần chính xác.
- Date lưu instant ở millisecond, có thể mất microsecond.
- DATE nên giữ date-only representation, không tùy tiện chuyển thành Date rồi format theo local timezone.
- UUID và external ID là string.

### 7.3. Python

- BIGINT ánh xạ int có độ chính xác số nguyên tùy ý.
- NUMERIC ánh xạ Decimal.
- DATE ánh xạ datetime.date.
- TIMESTAMPTZ nên dùng datetime aware.
- Không trộn naive datetime và aware datetime khi so sánh.

### 7.4. .NET

- BIGINT ánh xạ long.
- NUMERIC thường ánh xạ decimal trong giới hạn của .NET decimal; kiểm tra precision/scale nếu schema rộng.
- DATE ánh xạ DateOnly.
- Instant/offset-aware thường dùng DateTimeOffset.
- UUID ánh xạ Guid.

## 8. Schema tích hợp cho cửa hàng trực tuyến

Ta chọn PostgreSQL để minh họa. Quyết định này dựa trên nhu cầu transaction cho đơn hàng/thanh toán, FK và constraint; nó không khẳng định PostgreSQL là lựa chọn duy nhất cho mọi cửa hàng.

### 8.1. Danh mục currency

~~~sql
CREATE TABLE currencies (
    currency_code TEXT PRIMARY KEY
        CHECK (currency_code ~ '^[A-Z]{3}$'),
    minor_unit SMALLINT NOT NULL
        CHECK (minor_unit BETWEEN 0 AND 4)
);
~~~

### 8.2. Khách hàng và sản phẩm

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    quantity_kind TEXT NOT NULL
        CHECK (quantity_kind IN ('COUNT', 'MEASURE')),
    unit_code TEXT NOT NULL
);
~~~

ID nội bộ là BIGINT. SKU là mã nghiệp vụ và được kiểm tra unique; tên sản phẩm là nhãn hiển thị có thể đổi.

### 8.3. Đơn hàng

~~~sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_number TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    currency_code TEXT NOT NULL REFERENCES currencies(currency_code),
    order_date DATE NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    order_total NUMERIC(20, 4) NOT NULL
        CHECK (order_total >= 0),
    status_code TEXT NOT NULL
);
~~~

- order_id là identity.
- order_number là mã nghiệp vụ.
- order_date là ngày lịch.
- created_at là instant.
- order_total là số tiền chính xác theo currency_code.
- status_code là mã trạng thái ổn định, không phải nhãn dịch.

### 8.4. Dòng hàng

~~~sql
CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_number INTEGER NOT NULL CHECK (line_number > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    quantity_kind TEXT NOT NULL
        CHECK (quantity_kind IN ('COUNT', 'MEASURE')),
    unit_code TEXT NOT NULL,
    unit_price NUMERIC(20, 6) NOT NULL
        CHECK (unit_price >= 0),
    line_total NUMERIC(20, 4) NOT NULL
        CHECK (line_total >= 0),
    UNIQUE (order_id, line_number),
    CHECK (
        quantity_kind <> 'COUNT'
        OR quantity = TRUNC(quantity)
    )
);
~~~

line_number là vị trí dòng hàng trong đơn, không phải order_item_id. Khi sắp xếp lại cách hiển thị, identity của dòng hàng không thay đổi.

### 8.5. Giao dịch thanh toán

~~~sql
CREATE TABLE payment_transactions (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    provider_code TEXT NOT NULL,
    provider_account_id TEXT NOT NULL,
    provider_transaction_id TEXT NOT NULL,
    idempotency_key UUID NOT NULL,
    transaction_kind TEXT NOT NULL
        CHECK (transaction_kind IN ('CAPTURE', 'REFUND')),
    currency_code TEXT NOT NULL REFERENCES currencies(currency_code),
    amount NUMERIC(20, 4) NOT NULL CHECK (amount > 0),
    occurred_at TIMESTAMPTZ(6) NOT NULL,
    received_at TIMESTAMPTZ(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider_code, provider_account_id, provider_transaction_id),
    UNIQUE (provider_code, provider_account_id, idempotency_key)
);
~~~

Mỗi payment/refund event có identity nội bộ. Provider transaction ID được giữ dạng chuỗi và unique theo provider account. Ví dụ đã thêm provider_account_id vì một provider có thể phục vụ nhiều merchant account; phạm vi uniqueness thực tế phải theo hợp đồng nguồn. Refund được lưu như loại giao dịch riêng với amount dương; ý nghĩa tăng/giảm được xác định bằng transaction_kind, tránh trộn dấu âm và trạng thái.

### 8.6. Index theo truy vấn thực tế

~~~sql
CREATE INDEX ix_orders_customer_created
ON orders (customer_id, created_at DESC);

CREATE INDEX ix_order_items_order
ON order_items (order_id, line_number);

CREATE INDEX ix_payment_transactions_order_time
ON payment_transactions (order_id, occurred_at);
~~~

Index không thay thế constraint. Primary/unique key bảo vệ identity/uniqueness; index bổ sung hỗ trợ query. Mỗi index cũng có chi phí ghi và dung lượng.

### 8.7. Các quy tắc cần kiểm tra thêm

Một số quy tắc không được biểu diễn đầy đủ bởi các CHECK độc lập trong ví dụ:
- Currency của payment phải phù hợp với currency của order, trừ khi có mô hình FX rõ.
- Amount cuối cùng phải tuân minor_unit của currency.
- quantity_kind và unit_code phải tương thích với product.
- order_total phải khớp tổng dòng hàng, thuế, phí và giảm giá theo quy tắc.
- Refund không vượt số tiền được phép hoàn.
- Trạng thái order/payment phải chuyển theo state machine hợp lệ.

Các quy tắc liên bảng cần được bảo vệ bằng transaction, trigger phù hợp hoặc logic domain có kiểm soát. Không giả định một CHECK constraint có thể tham chiếu trực tiếp sang bảng khác.

## 9. Ví dụ tính tiền và số lượng

Giả sử đơn có:
- 2 chiếc sản phẩm A, đơn giá 150.00 USD/chiếc.
- 1,25 kg sản phẩm B, đơn giá 8,456789 USD/kg.
- Thuế và phí được tính theo quy tắc cửa hàng.

Trong các literal SQL bên dưới, dấu chấm là dấu phân cách thập phân; 1.250 trong SQL có cùng giá trị với 1,25 trong cách viết số tiếng Việt.

Phép tính dòng hàng:

~~~sql
SELECT
    2::NUMERIC * 150.00::NUMERIC AS item_a_total,
    1.250::NUMERIC * 8.456789::NUMERIC AS item_b_unrounded,
    ROUND(1.250::NUMERIC * 8.456789::NUMERIC, 2) AS item_b_usd_total;
~~~

Kết quả minh họa:
- A: 300.00 USD.
- B chưa làm tròn: 10.57098625 USD.
- B làm tròn hai chữ số: 10.57 USD theo chính sách ví dụ.

Hệ thống phải thống nhất làm tròn theo dòng hay sau khi cộng các dòng. Không làm tròn ở nhiều tầng mà không có quy tắc.

### 9.1. Tính số tiền cuối theo currency

Có thể đọc minor_unit từ danh mục currency rồi làm tròn:

~~~sql
SELECT ROUND(123.456789::NUMERIC, c.minor_unit)
FROM currencies AS c
WHERE c.currency_code = 'USD';
~~~

Kết quả của truy vấn phụ thuộc dữ liệu danh mục. Ở production, currency metadata cần có version/nguồn quản lý và được kiểm tra trong transaction.

### 9.2. Đối soát theo currency

~~~sql
SELECT
    currency_code,
    transaction_kind,
    SUM(amount) AS transaction_total,
    COUNT(*) AS transaction_count
FROM payment_transactions
GROUP BY currency_code, transaction_kind
ORDER BY currency_code, transaction_kind;
~~~

Không bỏ currency_code khỏi GROUP BY rồi cộng tất cả amount vào một tổng không có đơn vị.

## 10. Ghi đơn bằng transaction và parameter binding

Một thao tác tạo đơn thường bao gồm nhiều bản ghi liên quan. Nếu đơn đã được tạo nhưng một dòng hàng không ghi được, hệ thống có thể để lại dữ liệu dở dang.

Ví dụ khung transaction:

~~~sql
BEGIN;

INSERT INTO orders (
    order_number,
    customer_id,
    currency_code,
    order_date,
    order_total,
    status_code
)
VALUES (
    $1, $2, $3, $4, $5, 'PENDING_PAYMENT'
)
RETURNING order_id;

-- Dùng order_id vừa trả về để INSERT các order_items.
-- Kiểm tra quantity, UOM, price, currency và các business rules.
-- Ghi outbox event trong cùng transaction nếu hệ thống dùng outbox.

COMMIT;
~~~

Nếu bất kỳ bước bắt buộc nào thất bại, rollback toàn bộ transaction. Trong ứng dụng, hãy dùng prepared statement/parameter binding; không nối chuỗi từ input người dùng vào SQL.

### 10.1. Ghi payment event an toàn khi retry

Webhook có thể được gửi nhiều lần. Unique constraint trên (provider_code, provider_account_id, provider_transaction_id) giúp ngăn cùng một provider transaction được ghi hai lần trong đúng merchant account. Idempotency key giúp nhận diện yêu cầu lặp theo hợp đồng API.

Khi gặp conflict:
- Nếu cùng ID và cùng nội dung, xử lý như retry đã nhận.
- Nếu cùng ID nhưng amount/status/payload khác, tạo conflict để điều tra.
- Không cập nhật amount một cách mù quáng chỉ vì câu INSERT gặp conflict.

### 10.2. Kiểm tra currency và amount trước commit

Nếu payment phải cùng currency với order, hãy đọc order và kiểm tra trong cùng transaction. Nếu hỗ trợ chuyển đổi tiền:
- Lưu original amount/currency.
- Lưu settled amount/currency.
- Lưu FX rate và nguồn.
- Lưu thời điểm rate có hiệu lực.
- Quy định rounding.

Không so sánh trực tiếp hai amount thuộc hai currency khác nhau.

## 11. Ánh xạ và serialize dữ liệu qua API

Một hợp đồng JSON có thể biểu diễn:

~~~json
{
  "orderId": "9223372036854775000",
  "orderNumber": "WEB-2026-000123",
  "currencyCode": "USD",
  "orderTotal": "310.57",
  "orderDate": "2026-12-15",
  "createdAt": "2026-12-15T08:30:45.123456+07:00",
  "items": [
    {
      "productId": "12001",
      "quantity": "1.250",
      "unitCode": "KG",
      "unitPrice": "8.456789"
    }
  ]
}
~~~

Lưu ý:
- BIGINT được serialize thành chuỗi để tránh mất chính xác ở JavaScript.
- NUMERIC có thể serialize thành chuỗi decimal để giữ scale/precision.
- Chuỗi decimal trong hợp đồng JSON dùng dấu chấm làm dấu thập phân; ví dụ 1.250 tương ứng 1,25 theo cách viết số tiếng Việt.
- DATE dùng chuỗi YYYY-MM-DD.
- Timestamp có offset giúp xác định instant; API có thể chuẩn hóa về UTC theo hợp đồng.
- External IDs luôn giữ nguyên dạng chuỗi.
- Không serialize số tiền dưới dạng float nếu cần chính xác.

### 11.1. Parameter binding trong ứng dụng

Java JDBC:

~~~java
String sql = """
    INSERT INTO payment_transactions
    (order_id, provider_code, provider_account_id, provider_transaction_id,
     idempotency_key, transaction_kind, currency_code,
     amount, occurred_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, orderId);
    ps.setString(2, providerCode);
    ps.setString(3, providerAccountId);
    ps.setString(4, providerTransactionId);
    ps.setObject(5, idempotencyKey);
    ps.setString(6, transactionKind);
    ps.setString(7, currencyCode);
    ps.setBigDecimal(8, amount);
    ps.setObject(9, occurredAt);
    ps.executeUpdate();
}
~~~

JavaScript với driver PostgreSQL:

~~~js
await client.query(
  `INSERT INTO payment_transactions
   (order_id, provider_code, provider_account_id, provider_transaction_id,
    idempotency_key, transaction_kind, currency_code,
    amount, occurred_at)
   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)`,
  [
    orderIdString,
    providerCode,
    providerAccountId,
    providerTransactionId,
    idempotencyKey,
    transactionKind,
    currencyCode,
    amountDecimalString,
    occurredAtIso
  ]
);
~~~

Tên placeholder và kiểu trả về phụ thuộc driver. Điều quan trọng là truyền giá trị riêng qua parameter binding và xác minh driver không chuyển BIGINT/NUMERIC sang kiểu gần đúng.

## 12. Kiểm thử round-trip và trường hợp biên

Round-trip test ghi giá trị từ ứng dụng vào database, đọc lại qua đúng driver rồi xác minh giá trị theo hợp đồng.

### 12.1. Kiểm thử định danh

- BIGINT nhỏ nhất/lớn nhất trong miền ứng dụng dự kiến.
- Giá trị lớn hơn JavaScript Number.MAX_SAFE_INTEGER.
- UUID được serialize/parse không đổi.
- External ID có số 0 đầu.
- External ID có chữ cái và dấu gạch nối.
- Hai provider cấp cùng external ID nhưng không xung đột.
- Đổi order_number không làm đổi order_id.

### 12.2. Kiểm thử tiền

- Giá trị 0 và giá trị lớn nhất dự kiến.
- Decimal có 0, 2, 3 và nhiều chữ số thập phân.
- Giá trị đúng giữa hai mức rounding.
- Giá trị vượt scale cột.
- Tổng nhiều dòng so với làm tròn từng dòng.
- Refund và capture được phân biệt đúng.
- Hai currency không bị cộng chung.
- Amount qua JSON không bị chuyển thành binary float.

### 12.3. Kiểm thử quantity

- Số nguyên dương.
- Số lượng đo có phần lẻ.
- Quantity bằng 0 hoặc âm.
- COUNT với 1.5 phải bị từ chối.
- MEASURE với 1.250 được giữ đúng scale.
- Đơn vị không tương thích với sản phẩm.
- Chuyển đổi g/kg hoặc ml/L không làm sai tổng.

### 12.4. Kiểm thử thời gian

- DATE qua các timezone vẫn giữ ngày lịch.
- Timestamp có offset khác nhau nhưng cùng instant.
- Timestamp microsecond qua driver.
- Event time và received time khác nhau.
- Giờ địa phương ở vùng có DST.
- Timestamp null nếu nghiệp vụ cho phép chưa thanh toán.
- So sánh instant trong nhiều service.

### 12.5. Kiểm thử constraint và transaction

- FK trỏ đến ID không tồn tại phải thất bại.
- Unique provider transaction phải chặn duplicate.
- Check quantity và amount phải chặn giá trị ngoài miền.
- Lỗi ở một order item phải rollback đơn nếu nghiệp vụ yêu cầu atomic.
- Webhook retry không tạo payment thứ hai.
- Concurrent update tồn kho không làm số lượng âm.
- Migration backfill không tạo orphan.

### 12.6. Ma trận kiểm thử ví dụ

| Trường hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|
| BIGINT qua JavaScript | 9007199254740993 | Giữ nguyên qua BigInt/string |
| External ID | 00001234 | Giữ nguyên số 0 đầu |
| USD amount | 123.4567 | Làm tròn theo scale 2 ở điểm nghiệp vụ quy định |
| KWD amount | 123.4567 | Làm tròn theo scale 3 ở điểm nghiệp vụ quy định |
| Quantity COUNT | 1.500 | Bị từ chối |
| Quantity MEASURE | 1.250 | Được chấp nhận nếu unit hợp lệ |
| Business date | 2026-12-15 | Vẫn là ngày 15 khi đổi timezone |
| Event instant | 08:00+07 và 01:00Z | So sánh bằng nhau |
| Provider retry | Cùng provider transaction ID | Không ghi nhận hai lần |
| Invalid FK | order_id không tồn tại | INSERT thất bại |

## 13. Quy trình thiết kế kiểu dữ liệu theo yêu cầu

Khi thêm trường vào schema, thực hiện lần lượt:

1. **Xác định ý nghĩa:** identity, mã, tiền, số đếm, số đo, ngày lịch hay instant?
2. **Xác định miền:** min/max, dấu âm, độ dài, precision và scale.
3. **Xác định uniqueness:** duy nhất toàn hệ thống, theo tenant, provider, parent hay locale?
4. **Xác định khả năng thay đổi:** trường có thể đổi tên, đổi mã, tái sử dụng hoặc thay đổi theo thời gian?
5. **Chọn kiểu SQL:** BIGINT, UUID, TEXT, NUMERIC, DATE, TIMESTAMPTZ...
6. **Chọn kiểu ứng dụng:** Long/BigInt/string, BigDecimal/Decimal, LocalDate/date, Instant/aware datetime...
7. **Định nghĩa serialization:** JSON/API biểu diễn ID, decimal và timestamp thế nào?
8. **Thêm constraint:** PK, FK, UNIQUE, CHECK, NOT NULL và DEFAULT.
9. **Xác định rounding/UOM/timezone:** quy tắc nào có thẩm quyền và thực hiện ở tầng nào?
10. **Kiểm tra driver/ORM:** có cast, truncation hoặc chuyển timezone ngầm không?
11. **Viết round-trip test:** kiểm tra biên và trường hợp lỗi.
12. **Lập migration plan:** backfill, dual-read/dual-write nếu cần, compatibility và rollback.

## 14. Những lỗi thường gặp

**“ID chỉ gồm chữ số thì nên lưu INTEGER.”** Không nhất thiết. External ID là mã, có thể có số 0 đầu, chữ cái và namespace; lưu TEXT nếu không dùng để tính toán.

**“BIGINT luôn an toàn với JavaScript Number.”** Không. Number chỉ bảo đảm số nguyên chính xác đến 2^53 - 1; dùng BigInt hoặc chuỗi.

**“UUID không cần unique constraint vì xác suất trùng rất nhỏ.”** Primary key/unique constraint vẫn là lớp bảo vệ dữ liệu. Xác suất thấp không thay thế integrity enforcement.

**“Tên đơn hoặc số đơn hiển thị có thể làm primary key.”** Chúng có thể đổi định dạng, có namespace và phục vụ con người; dùng internal ID ổn định.

**“Tiền có thể dùng DOUBLE vì sai số nhỏ.”** Sai số có thể tích lũy và làm lệch đối soát. Dùng NUMERIC/DECIMAL hoặc integer minor units theo hợp đồng.

**“NUMERIC(20,4) tự biết currency scale.”** Không. Cần currency code và minor_unit; quy tắc scale phải được kiểm tra.

**“Mọi currency đều có hai chữ số thập phân.”** Không. Có currency có 0, 2 hoặc 3 minor digits; danh mục cần được quản lý.

**“Có thể cộng mọi amount trước khi group theo currency.”** Không. Mỗi amount có đơn vị tiền; phải nhóm hoặc quy đổi có tỷ giá và nguồn rõ.

**“Quantity luôn là INTEGER.”** Không. Hàng cân/đo cần kiểu decimal chính xác và đơn vị đo.

**“FLOAT phù hợp cho cân nặng vì đây là số đo.”** Chỉ khi chấp nhận sai số gần đúng. Nếu cần đối soát số lượng và giá trị thương mại chính xác, NUMERIC thường phù hợp hơn.

**“DATE là timestamp lúc nửa đêm UTC.”** Không. DATE là ngày lịch, không có timezone hay instant.

**“TIMESTAMP không timezone có thể so sánh trực tiếp giữa mọi vùng.”** Không. Cần biết timezone để xác định instant.

**“TIMESTAMPTZ giữ tên timezone gốc.”** Trong PostgreSQL, nó giữ instant; tên timezone vùng phải lưu riêng nếu cần.

**“Timestamp nhiều chữ số bảo đảm thứ tự sự kiện.”** Không. Clock skew, độ chính xác hữu hạn và sự kiện đồng thời vẫn có thể trùng; dùng sequence/version nếu cần.

**“DEFAULT tự thay mọi giá trị NULL.”** Không. DEFAULT thường áp dụng khi bỏ cột hoặc chỉ định DEFAULT; explicit NULL vẫn là NULL.

**“Một CHECK có thể đọc currency scale từ bảng currencies.”** CHECK constraint thông thường không tham chiếu bảng khác; dùng transaction/application validation, trigger hoặc thiết kế phù hợp.

**“Dùng ORM thì không cần kiểm tra kiểu driver.”** Không. Mapping BIGINT, NUMERIC, DATE và TIMESTAMPTZ vẫn có thể mất precision hoặc đổi timezone.

**“Prepared statement tự giải quyết mọi vấn đề kiểu dữ liệu.”** Parameter binding giúp truyền giá trị an toàn và tách khỏi SQL syntax, nhưng ứng dụng vẫn cần chọn đúng kiểu và validate miền.

## 15. Bài tập tổng hợp có hướng dẫn giải

### Bài 1. Chọn ID nội bộ

Một hệ thống bán hàng có một PostgreSQL primary database tạo tất cả đơn hàng. Kiểu nào phù hợp cho order_id nếu không có nhu cầu tạo ID offline?

*Đáp án gợi ý:* BIGINT identity là lựa chọn đơn giản và gọn. UUID cũng có thể dùng nhưng không bắt buộc chỉ vì hệ thống có API.

### Bài 2. ID phân tán

Ba service độc lập có thể tạo event khi mất kết nối database trung tâm. Nên cân nhắc kiểu nào?

*Đáp án gợi ý:* UUID được tạo ở service có thể phù hợp. Cần unique constraint và hợp đồng serialization.

### Bài 3. Mã provider

Provider gửi transaction ID là 00004567. Kiểu SQL nào nên dùng?

*Đáp án gợi ý:* TEXT, vì đây là mã định danh và cần giữ số 0 đầu.

### Bài 4. BIGINT qua JavaScript

ID là 9007199254740993. Vì sao Number không phù hợp?

*Đáp án gợi ý:* Giá trị vượt Number.MAX_SAFE_INTEGER; Number có thể làm tròn. Dùng BigInt hoặc chuỗi.

### Bài 5. Giá tiền

Một bảng thanh toán cần đối soát đến từng đơn vị nhỏ nhất. Nên dùng DOUBLE hay NUMERIC?

*Đáp án gợi ý:* NUMERIC/DECIMAL hoặc integer minor units. Quy định currency, scale và rounding.

### Bài 6. Currency scale

Một hệ thống hỗ trợ VND, USD và KWD. Có thể dùng một quy tắc hiển thị hai chữ số cho tất cả không?

*Đáp án gợi ý:* Không. Dùng currency metadata/minor_unit và quy tắc hiển thị tương ứng.

### Bài 7. Giá trung gian

Một sản phẩm cân theo kg có đơn giá 8.456789 USD/kg và quantity 1.250 kg. Vì sao không nên làm tròn đơn giá xuống hai chữ số trước khi nhân?

*Đáp án gợi ý:* Làm tròn quá sớm làm thay đổi kết quả. Giữ precision trung gian rồi làm tròn tại điểm nghiệp vụ quy định.

### Bài 8. Integer minor units

Khi nào lưu amount_minor BIGINT có lợi?

*Đáp án gợi ý:* Khoản tiền đã chốt theo minor unit, cần biểu diễn chính xác bằng số nguyên. Phải biết currency scale và kiểm tra overflow.

### Bài 9. Số lượng chiếc

Một đơn đặt 2.5 chiếc ghế. Constraint nào nên từ chối giá trị này nếu sản phẩm bán theo COUNT?

*Đáp án gợi ý:* CHECK quantity = TRUNC(quantity) khi quantity_kind = COUNT; đồng thời validate UOM.

### Bài 10. Số lượng đo

Một đơn mua 1.250 kg gạo. Kiểu nào phù hợp?

*Đáp án gợi ý:* NUMERIC(18,3) hoặc precision/scale theo cân đo và nghiệp vụ, kèm unit_code KG.

### Bài 11. Cộng đơn vị

Có 1 kg và 500 g. Có thể cộng trực tiếp số 1 và 500 không?

*Đáp án gợi ý:* Không. Phải quy đổi về cùng base unit trước khi cộng.

### Bài 12. Ngày nghiệp vụ

Cửa hàng ghi ngày đơn hàng theo lịch Việt Nam. Kiểu nào phù hợp nếu chỉ cần ngày, không cần giờ?

*Đáp án gợi ý:* DATE. Không chuyển thành midnight UTC.

### Bài 13. Thời điểm thanh toán

Payment provider gửi 2026-12-15T08:00:00+07:00. Kiểu PostgreSQL nào phù hợp để lưu instant?

*Đáp án gợi ý:* TIMESTAMPTZ; lưu timezone vùng riêng nếu cần giữ vùng người dùng/provider đã chọn.

### Bài 14. Event và receive time

Webhook xảy ra 10:00 nhưng server nhận 10:00:08. Nên lưu thế nào?

*Đáp án gợi ý:* Lưu occurred_at và received_at riêng để đo độ trễ và đối soát.

### Bài 15. Timestamp precision

Database giữ microsecond nhưng ứng dụng JavaScript Date chỉ giữ millisecond. Hậu quả?

*Đáp án gợi ý:* Phần microsecond có thể mất khi đọc rồi ghi lại; cần kiểu/chuỗi hỗ trợ precision cao và round-trip test.

### Bài 16. Payment retry

Cùng provider transaction ID được gửi lại hai lần. Constraint nào giúp ngăn ghi nhận duplicate?

*Đáp án gợi ý:* UNIQUE(provider_code, provider_account_id, provider_transaction_id), cùng idempotency handling và kiểm tra nội dung khi conflict.

### Bài 17. Currency mismatch

Order là USD nhưng payment là VND. Có nên so sánh amount trực tiếp?

*Đáp án gợi ý:* Không. Cần mô hình FX với original/settled currency, rate, source và thời điểm hiệu lực, hoặc từ chối theo nghiệp vụ.

### Bài 18. Transaction

Tạo order thành công nhưng insert một order_item thất bại. Hệ thống cần làm gì nếu order chỉ hợp lệ khi có đủ items?

*Đáp án gợi ý:* Rollback toàn transaction để không để lại order dở dang.

### Bài 19. Kiểu ứng dụng

PostgreSQL NUMERIC được driver Java trả về. Kiểu nào nên dùng cho tính toán decimal chính xác?

*Đáp án gợi ý:* BigDecimal, tránh chuyển sang double.

### Bài 20. Thiết kế tích hợp

Hãy đề xuất kiểu cho order_id, provider_transaction_id, amount, currency_code, quantity, order_date, created_at và paid_at.

*Đáp án gợi ý:*
- order_id: BIGINT identity hoặc UUID theo cách cấp ID.
- provider_transaction_id: TEXT.
- amount: NUMERIC(p,s) hoặc integer minor units.
- currency_code: TEXT có constraint và FK tới danh mục.
- quantity: BIGINT/INTEGER cho COUNT hoặc NUMERIC cho MEASURE.
- order_date: DATE.
- created_at/paid_at: TIMESTAMPTZ; paid_at nullable khi chưa thanh toán.
- Kiểm tra scale, UOM, currency, timezone và round-trip qua driver.

## 16. Checklist trước khi phát hành schema

- [ ] Internal ID tách khỏi tên, mã hiển thị và số thứ tự.
- [ ] BIGINT/UUID được chọn theo cách cấp ID và nhu cầu tích hợp.
- [ ] External ID giữ nguyên định dạng và namespace nguồn.
- [ ] BIGINT qua JavaScript không bị chuyển thành Number mất chính xác.
- [ ] Tiền dùng NUMERIC/DECIMAL hoặc integer minor units theo hợp đồng.
- [ ] Currency code được lưu cùng amount.
- [ ] Minor unit và rounding rule được quản lý.
- [ ] Không cộng amount khác currency nếu chưa quy đổi.
- [ ] Precision/scale đủ cho cả phép tính trung gian và giá trị cuối.
- [ ] COUNT không nhận quantity phân số.
- [ ] MEASURE dùng decimal và unit_code phù hợp.
- [ ] Quy đổi đơn vị có base unit và quy tắc rõ.
- [ ] DATE, TIME, TIMESTAMP và TIMESTAMPTZ được dùng đúng ý nghĩa.
- [ ] Event time và ingestion time được phân biệt.
- [ ] Timezone vùng được lưu riêng khi nghiệp vụ cần.
- [ ] Timestamp precision qua driver được kiểm thử.
- [ ] PK, FK, UNIQUE, CHECK và NOT NULL bảo vệ invariant.
- [ ] Cross-table rules được kiểm tra trong transaction/trigger phù hợp.
- [ ] Parameter binding được dùng cho giá trị đầu vào.
- [ ] Transaction rollback khi một phần thao tác bắt buộc thất bại.
- [ ] Retry được bảo vệ bằng idempotency và unique constraints.
- [ ] Có round-trip tests với giá trị biên.
- [ ] Migration và API serialization giữ nguyên semantics.

## 17. Ghi nhớ

- **Định danh** phải ổn định: BIGINT identity hoặc UUID cho internal ID; external transaction ID thường là TEXT để giữ nguyên định dạng nguồn.
- **Mã hiển thị** như order_number không thay thế primary key; business uniqueness cần unique constraint riêng.
- **Tiền cần chính xác:** dùng NUMERIC/DECIMAL hoặc integer minor units, luôn lưu currency code và quy tắc rounding.
- **Precision/scale** phải xét cả phép tính trung gian và số tiền cuối; không làm tròn quá sớm.
- **Currency có minor unit khác nhau**; không mặc định mọi amount có hai chữ số thập phân và không cộng các currency khác nhau.
- **Số lượng đếm** dùng kiểu nguyên; **số lượng đo** dùng NUMERIC cùng đơn vị đo.
- **DATE** biểu diễn ngày lịch; **TIMESTAMPTZ** biểu diễn instant; timezone vùng cần lưu riêng nếu phải giữ ý định lịch địa phương.
- **Event time và received time** là hai thời điểm khác nhau, nên được lưu riêng khi cần đối soát.
- Driver/ORM có thể làm mất precision hoặc chuyển kiểu; mapping phải được kiểm thử bằng hệ thống thật.
- PK, FK, UNIQUE, CHECK và transaction bảo vệ các bất biến; cross-table rules cần kiểm tra ở tầng phù hợp.
- Parameter binding, idempotency và round-trip tests giúp thao tác an toàn và phát hiện mất mát dữ liệu sớm.

Một thiết kế kiểu dữ liệu tốt không chỉ làm cho câu lệnh SQL chạy được. Nó bảo đảm ID vẫn nhận diện đúng thực thể, số tiền vẫn đối soát chính xác, số lượng giữ đúng đơn vị và thời điểm vẫn chỉ đúng sự kiện đã xảy ra. Hãy bắt đầu từ ý nghĩa nghiệp vụ, chọn kiểu ở database và ứng dụng theo cùng hợp đồng, rồi kiểm thử toàn tuyến bằng dữ liệu biên trước khi phát hành.
