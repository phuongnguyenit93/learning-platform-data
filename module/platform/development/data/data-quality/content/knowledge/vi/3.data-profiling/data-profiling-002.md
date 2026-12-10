# Khảo sát cấu trúc, kiểu dữ liệu và quy ước biểu diễn

## Mục tiêu và vị trí trong đánh giá chất lượng dữ liệu

Trong chương **Khảo sát dữ liệu** của module **DATA_QUALITY**, bước đầu tiên của data profiling là nhận biết chính xác dữ liệu đang được lưu và trao đổi dưới hình dạng nào: bảng có những cột gì, kiểu vật lý ra sao, giá trị có theo một quy ước thống nhất không, và cấu trúc thực tế có khớp điều mà hệ thống sử dụng dữ liệu mong đợi không.

Một trường có kiểu **TEXT** có thể chứa mã khách hàng, ngày, số tiền hoặc dữ liệu tự do. Việc tất cả các giá trị “đọc được” không đồng nghĩa chúng có thể được cộng, sắp xếp thời gian, liên kết khóa hay đối soát an toàn. Tương tự, một trường được khai báo **TIMESTAMP** không tự bảo đảm đã thống nhất múi giờ hoặc phản ánh đúng thời điểm nghiệp vụ.

Sau bài này, người học có thể:

1. Thu thập **metadata cấu trúc**: tên, số lượng, thứ tự cột, kiểu vật lý, khả năng NULL, độ dài/độ chính xác, ràng buộc và khóa.
2. Phân biệt **kiểu lưu trữ**, **kiểu ngữ nghĩa nghiệp vụ** và **quy ước biểu diễn**; xác định độ lệch giữa ba lớp.
3. Khảo sát giá trị thực tế để tìm kiểu pha trộn, định dạng bất nhất, token thiếu dữ liệu, thay đổi kiểu/schema, dấu thời gian mơ hồ và giá trị khó chuyển đổi.
4. Viết truy vấn **PostgreSQL** profiling với tử số/mẫu số rõ ràng và dùng **Java** kiểm tra định dạng theo hợp đồng dữ liệu.
5. Ghi nhận phát hiện, đề xuất quy tắc chất lượng, lựa chọn cách xử lý bản ghi lỗi và theo dõi thay đổi trong pipeline.

Phạm vi bài này tập trung vào **cấu trúc, kiểu và biểu diễn**. Các chiều chất lượng của DATA_QUALITY gồm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**; khảo sát cấu trúc là đầu vào để thiết kế phép đo cho các chiều đó, nhưng bản thân kiểm tra định dạng không chứng minh được toàn bộ chất lượng dữ liệu.

## 1. Ba lớp cần quan sát riêng biệt

| Lớp | Câu hỏi | Ví dụ trên trường số tiền |
|---|---|---|
| **Kiểu lưu trữ (physical type)** | Hệ quản trị hoặc file đang lưu giá trị dưới dạng nào? | PostgreSQL: **text**, **numeric(18,2)**; CSV: chuỗi ký tự |
| **Kiểu logic/nghiệp vụ (logical type)** | Giá trị có ý nghĩa gì và phép toán nào được phép? | Số tiền giao dịch, đơn vị VND, có/không được âm |
| **Quy ước biểu diễn (representation)** | Chuỗi hay bit được chuẩn hóa theo quy tắc nào? | Dấu thập phân là dấu chấm, không dùng phân cách hàng nghìn, ví dụ **1250.50** |

Một cột **varchar(20)** có thể đủ dài nhưng vẫn không đúng loại dữ liệu mong muốn. Chẳng hạn, mã bưu chính hoặc mã đơn hàng có thể gồm chữ số nhưng **không phải số để tính toán**: phép chuyển sang integer có thể làm mất số 0 đầu, thay đổi khóa hoặc tạo va chạm giữa hai định danh.

Tương tự, **2026-11-05**, **05/11/2026** và **11/05/2026** có thể đại diện cho cùng một hoặc các ngày khác nhau tùy quy ước. Nếu không có thỏa thuận nguồn/đích, việc tự đoán theo locale là không an toàn.

### Ví dụ ba hệ thống nói về cùng một giao dịch

| Thuộc tính | File CSV từ đối tác | Bảng staging | Kỳ vọng trong bảng phân tích |
|---|---|---|---|
| Mã đơn | **"000124"** | text **"000124"** | string sáu chữ số, giữ số 0 đầu |
| Ngày giao dịch | **"05/11/2026"** | text | date, nguồn xác nhận ngày/tháng/năm |
| Giá trị tiền | **"1.250,50"** | text | numeric(18,2) = 1250.50 sau khi xác nhận quy tắc thập phân |
| Trạng thái | **"paid"** | text | một trong **PAID**, **PENDING**, **FAILED** |
| Thời điểm cập nhật | **"2026-11-05 08:30:00"** | text | thời điểm có offset hoặc timezone được nguồn xác nhận |

Không nên chuyển đổi ngay lúc khảo sát. Nên lưu bằng chứng giá trị gốc, đo mức phổ biến của từng biến thể và hỏi bên phát sinh dữ liệu về quy ước trước khi biến đổi.

## 2. Khảo sát metadata cấu trúc

### 2.1. Những thông tin cần lập danh mục

Với mỗi nguồn dữ liệu, ghi ít nhất:

| Nhóm | Thuộc tính cần kiểm tra | Tại sao quan trọng? |
|---|---|---|
| Định danh sản phẩm dữ liệu | Cơ sở dữ liệu/schema/bảng, file/path, topic/API, phiên bản | Biết chính xác đối tượng đang được so sánh |
| Hình dạng | Số cột, tên cột, thứ tự (quan trọng với file theo vị trí), kiểu lồng nhau | Phát hiện thiếu/thêm/đổi tên, thay đổi JSON/Avro |
| Kiểu lưu trữ | Integer, bigint, decimal, floating point, text, date, timestamp, boolean, array/JSON | Xác định phép kiểm tra và nguy cơ ép kiểu |
| Ràng buộc | NOT NULL, khóa chính, unique, foreign key, CHECK, default | Phân biệt ý định khai báo với chất lượng dữ liệu thực |
| Kích thước và độ chính xác | Độ dài chuỗi, precision/scale, khả năng tràn | Tránh cắt chuỗi, làm tròn hoặc overflow |
| Đơn vị/grain | Một dòng là đơn hàng, sự kiện hay mục hàng? Tiền tệ/đơn vị đo? | Xác định khóa, phép cộng và kiểm tra trùng |
| Giao thức và biểu diễn | Charset, BOM, delimiter, quoting, locale, timezone, format version | Đọc đúng byte và ý nghĩa |
| Ngữ cảnh vòng đời | Ngày quan sát, môi trường, số hàng, lần cập nhật, chủ nguồn | Phân biệt schema chính thức và snapshot thực tế |

**Không chỉ dựa vào schema đã khai báo.** Một bảng có thể có ràng buộc NOT NULL nhưng nguồn upstream vẫn gửi token **"N/A"** thay vì NULL. Một cột numeric có thể đã bị làm tròn hoặc loại các bản ghi không ép kiểu được trước khi vào bảng. Cần khảo sát cả **raw landing/staging** và **bảng tiêu thụ** nếu có quyền và dữ liệu.

### 2.2. Truy vấn metadata trên PostgreSQL

Ví dụ sau giả định một bảng thật **public.orders**. Thay tên schema/bảng cho nguồn đang đánh giá; truy vấn chỉ đọc metadata.

~~~sql
SELECT
    ordinal_position,
    column_name,
    data_type,
    udt_name,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

Ví dụ: **numeric_precision = 18**, **numeric_scale = 2** cho biết cách hệ quản trị lưu số thập phân; nó **không chứng minh** số tiền đúng với giao dịch nguồn. **is_nullable = YES** cho biết cột cho phép NULL; không cho biết tỷ lệ giá trị thiếu thực tế.

Liệt kê khóa và ràng buộc được mô tả trong information schema:

~~~sql
SELECT
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    kcu.ordinal_position AS position_in_constraint
FROM information_schema.table_constraints AS tc
LEFT JOIN information_schema.key_column_usage AS kcu
       ON kcu.constraint_catalog = tc.constraint_catalog
      AND kcu.constraint_schema = tc.constraint_schema
      AND kcu.constraint_name = tc.constraint_name
      AND kcu.table_schema = tc.table_schema
      AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'orders'
ORDER BY tc.constraint_name, kcu.ordinal_position;
~~~

Lưu ý: kết quả cột có thể NULL đối với một số loại ràng buộc không gắn trực tiếp danh sách cột. **CHECK**, expression index, partial index, partitioning hay định nghĩa chi tiết của kiểu tùy hệ quản trị có thể cần xem thêm DDL hoặc catalog riêng. Khả năng NOT NULL có thể được thể hiện ở metadata cột; danh sách ràng buộc trên không thay cho kiểm tra **is_nullable**.

Với file CSV/JSON/API, metadata có thể đến từ tài liệu schema, JSON Schema, OpenAPI, Avro/Protobuf hoặc bản thân payload. Cần ghi rõ **cấu trúc kỳ vọng** (hợp đồng) và **cấu trúc quan sát** (kết quả profiling), nhất là khi nguồn không áp ràng buộc ở nơi tiếp nhận.

### 2.3. Kiểu dữ liệu thường gây hiểu nhầm

| Kiểu | Rủi ro khảo sát | Câu hỏi cần xác nhận |
|---|---|---|
| **TEXT/VARCHAR** | Chứa ngày/tiền/số dưới nhiều locale, khoảng trắng, ký tự vô hình | Đây là chuỗi tự do hay miền giá trị có định nghĩa? |
| **INTEGER/BIGINT** | Mất số 0 đầu; có thể tràn khi ép từ chuỗi; NULL có thể bị thay bằng 0 | Là đại lượng hay mã định danh? |
| **NUMERIC(p,s)** | Làm tròn/cắt khi chuyển đổi; đơn vị, dấu âm chưa rõ | Precision/scale và quy tắc làm tròn nào được duyệt? |
| **REAL/DOUBLE PRECISION** | Lỗi biểu diễn nhị phân trong so sánh chính xác tiền tệ | Có nên dùng decimal cho giá trị cần đối soát? |
| **DATE** | Mất thông tin giờ; ngày theo lịch địa phương | Ngày nghiệp vụ dựa trên timezone nào? |
| **TIMESTAMP WITHOUT TIME ZONE** | Không biểu thị một thời điểm UTC duy nhất | Nguồn có quy ước timezone ngoài băng hay không? |
| **TIMESTAMPTZ** | PostgreSQL lưu một thời điểm tuyệt đối; cách hiển thị tùy timezone phiên | Khi xuất file/API có bao gồm offset và format thống nhất không? |
| **BOOLEAN** | Nguồn có thể gửi **Y/N**, **0/1**, **true/false**, **unknown** | Giá trị chưa biết khác false như thế nào? |
| **JSON/ARRAY** | Các bản ghi cùng cột nhưng khác shape, thiếu key, kiểu key đổi | Đường dẫn nested nào là bắt buộc, version nào có hiệu lực? |

## 3. Khảo sát quy ước biểu diễn

### 3.1. Tên cột, mã định danh và tập giá trị

Kiểm tra các dạng **snake_case / camelCase**, chữ hoa/chữ thường, alias, cách đặt tên suffix như **_id**, **_at**, **_amount**; xác nhận có phiên bản và chủ sở hữu hay không. Sự khác nhau giữa **customer_id** và **clientId** có thể chỉ là tên, nhưng cũng có thể là định nghĩa nghiệp vụ khác. Không tự gộp nếu chưa xác minh.

Với mã định danh cần quan sát:

- Giá trị có phân biệt chữ hoa/chữ thường không? **ab12** và **AB12** là một hay hai khóa?
- Số 0 đầu có ý nghĩa không? **000124** và **124** có phải cùng đơn không?
- Có dấu cách đầu/cuối hoặc ký tự Unicode nhìn giống ASCII không?
- Mã có độ dài cố định, regex, checksum hoặc namespace/prefix không?
- Giá trị rỗng, **NULL**, **unknown**, **-** có đang được dùng như sentinel cho thiếu dữ liệu không?

**Nguyên tắc:** Không áp dụng trim, upper, lpad, chuyển integer hoặc Unicode NFKC lên khóa một cách mặc định. Chuẩn hóa định danh có thể hợp nhất hai bản ghi vốn khác nhau; chỉ chuẩn hóa theo **quy tắc do nguồn và chủ dữ liệu xác nhận**. Lưu cả giá trị gốc để có thể đối soát.

### 3.2. Văn bản, Unicode và mã hóa

Khi nhận file, xem charset (thường là UTF-8), BOM, dấu phân cách, cách escape dấu nháy và newline trong trường có trích dẫn. Một file CSV dùng dấu phẩy để ngăn cột có thể đồng thời chứa số tiền **1,250.50**; dấu phẩy trong giá trị phải được quote đúng. Nếu parser chia sai cột, lỗi xuất hiện như **schema drift** giả.

Các chuỗi tiếng Việt như **“Hòa”** có thể nhìn giống nhau nhưng gồm chuỗi mã Unicode khác nhau (ký tự dựng sẵn và dấu kết hợp). Kiểm tra độ dài byte, số ký tự, chuẩn NFC/NFD và ký tự điều khiển khi phát hiện hiện tượng join hoặc so sánh thất thường. NFC có thể hữu ích cho văn bản hiển thị **nếu được thống nhất**; nó không phải một quy tắc an toàn mặc định cho khóa, chữ ký số, mật khẩu hay dữ liệu cần đối chiếu byte.

Phân biệt:

- **NULL thực**: thiếu giá trị ở tầng lưu trữ.
- **Chuỗi rỗng**: có giá trị chuỗi nhưng dài bằng 0.
- **Khoảng trắng**: chuỗi chỉ gồm dấu cách/tab hoặc khoảng trắng Unicode; **btrim** mặc định không bao quát mọi loại.
- **Sentinel**: chuỗi **"NULL"**, **"N/A"**, **"unknown"**, **"-"**; chỉ coi là thiếu khi hợp đồng nguồn quy định.
- **Số 0 / false**: thường là giá trị hợp lệ, không được tự coi là thiếu.

Trong profiling, nên ghi riêng tỷ lệ cho các nhóm trên, sau đó mới xây dựng chỉ số **completeness theo ý nghĩa nghiệp vụ**.

### 3.3. Ngày, giờ và múi giờ

| Giá trị nguồn | Đánh giá ban đầu | Cần hỏi/kiểm tra |
|---|---|---|
| **2026-11-05** | Dạng ISO ngày, không có giờ | Là ngày nghiệp vụ tại địa phương nào? |
| **05/11/2026** | Có thể là 5 tháng 11 hoặc 11 tháng 5 | Hợp đồng có xác định dd/MM/yyyy? |
| **2026-11-05T08:30:00+07:00** | Có offset, đủ để định vị thời điểm | Có đúng event time hay chỉ là thời điểm xuất dữ liệu? |
| **2026-11-05T01:30:00Z** | Cùng thời điểm với dòng +07:00 ở trên | Có thống nhất so sánh theo UTC? |
| **2026-11-05 08:30:00** | Thiếu offset/timezone | Không thể tự suy timezone chỉ từ chuỗi |
| **2026-02-30** | Dạng ký tự ISO nhưng ngày không tồn tại | Regex không chứng minh calendar validity |

Cần tách **event time** (khi sự kiện xảy ra), **ingestion time** (khi hệ thống nhận), **processing time** (khi pipeline xử lý) và **reporting date** (ngày chốt báo cáo). Thời điểm trong ngày và ngày dùng cho tổng hợp có thể khác nhau khi quy đổi múi giờ.

### 3.4. Số, tiền tệ và đơn vị đo

Đối với số, khảo sát dấu thập phân, dấu phân tách nghìn, dấu âm, scale, số mũ, ký tự tiền tệ, đơn vị và quy tắc làm tròn:

| Chuỗi | Có thể hiểu là | Rủi ro |
|---|---|---|
| **1250.50** | Một nghìn hai trăm năm mươi phẩy năm mươi, định dạng thập phân dấu chấm | Cần xác nhận đơn vị |
| **1,250.50** | Phân cách nghìn kiểu en-US | Parser chỉ nhận decimal dấu chấm có thể từ chối |
| **1.250,50** | Phân cách nghìn kiểu nhiều locale châu Âu | Chuyển trực tiếp có thể thất bại hoặc đọc sai |
| **1,250** | Một phẩy hai năm hoặc một nghìn hai trăm năm mươi | **Mơ hồ** nếu chưa biết locale |
| **-12.00** | Giá trị âm | Có hợp lệ hay là hoàn tiền/điều chỉnh? |
| **N/A** | Sentinel | Không nên tự chuyển thành 0 |
| **1e3** | Ký pháp số mũ | Có được phép trong hợp đồng dữ liệu không? |

Với dữ liệu tiền tệ cần đối soát, ưu tiên kiểu decimal phù hợp và xác định rõ **currency**, quy tắc làm tròn và scale. Float/double có thể phù hợp với phép đo khoa học nhưng không nên coi phép so sánh bằng tuyệt đối là an toàn cho số tiền.

## 4. Quy trình profiling: từ kỳ vọng đến bằng chứng

Một quy trình có thể lặp lại gồm sáu bước:

1. **Xác định phạm vi:** data product, nguồn, phiên bản, ngày giờ chụp, số bản ghi, phân vùng/kênh, grain và quyết định mà dữ liệu hỗ trợ.
2. **Trích metadata:** cột, kiểu, constraints, schema nested, charset và hợp đồng nguồn/đích.
3. **Lấy mẫu và thống kê:** tỷ lệ NULL, rỗng/sentinel, độ dài, các pattern, tần suất giá trị và nhóm giá trị hiếm. Với nguồn lớn, lấy mẫu phân tầng nhưng giữ phép đếm toàn bộ cho kiểm soát quan trọng.
4. **So sánh với hợp đồng:** đánh dấu cột thiếu/thừa, kiểu sai, token lạ, pattern pha trộn, thời gian mơ hồ, precision không đạt.
5. **Xác minh ngữ nghĩa và tác động:** hỏi owner về các trường hợp ngoại lệ; xác định sai lệch nào ảnh hưởng join, phép tính, dashboard hoặc ra quyết định.
6. **Đề xuất kiểm soát:** rule, cách đo, ngưỡng, owner, phản ứng và nơi chạy (ingestion, staging, batch, API, downstream).

Các kết quả cần phân biệt **Observed (quan sát được)**, **Expected (được mô tả trong hợp đồng)** và **Validated (đã xác nhận với chủ nguồn)**. Thấy 95% chuỗi theo ISO không có nghĩa 5% còn lại phải bị loại: có thể có phiên bản hợp lệ khác hoặc một phép biến đổi upstream chưa được tài liệu hóa.

## 5. Thực hành với dữ liệu staging không đồng nhất

Ví dụ sử dụng **PostgreSQL**. Giả định đối tác đẩy đơn hàng vào staging dưới dạng chuỗi để giữ nguyên giá trị gốc. Dữ liệu này **được tạo để luyện tập**, không phản ánh một hệ thống thật.

### 5.1. Tạo mẫu dữ liệu

~~~sql
CREATE TEMP TABLE raw_orders (
    order_id_raw     text,
    order_date_raw   text,
    amount_raw       text,
    status_raw       text,
    updated_at_raw   text
);

INSERT INTO raw_orders VALUES
('000123', '2026-11-05', '1250.50', 'PAID',    '2026-11-05T08:30:00+07:00'),
('000124', '05/11/2026', '1.250,50', 'paid',    '2026-11-05 08:30:00'),
('124',    '2026-11-05', '1250,50', 'P',       '2026-11-05T01:30:00Z'),
('000125', '2026-02-30', '-12.00',  'UNKNOWN', '2026-11-05T08:30:00+07:00'),
('000126', '',           'N/A',    'PAID',    NULL),
(NULL,     NULL,         NULL,     NULL,      NULL);
~~~

Hợp đồng **giả định để khảo sát**:

| Trường | Kiểu logic và quy ước kỳ vọng |
|---|---|
| **order_id_raw** | Mã đơn gồm chính xác 6 chữ số ASCII, bảo toàn số 0 đầu |
| **order_date_raw** | Ngày ISO **YYYY-MM-DD**, đúng lịch |
| **amount_raw** | Số tiền không âm, tối đa 18 chữ số có 2 chữ số thập phân; dạng chuỗi **digits.digits**, đúng 2 chữ số sau dấu chấm |
| **status_raw** | Chỉ nhận **PAID**, **PENDING**, **FAILED** viết hoa |
| **updated_at_raw** | ISO 8601 có dấu **T** và offset (+hh:mm hoặc Z) |
| **NULL/thiếu** | Các trường trên bắt buộc ở luồng này; token **N/A** không phải giá trị số hợp lệ |

Lưu ý: ví dụ đặt quy tắc chặt để thấy sai lệch; một pipeline thật có thể chấp nhận tên trạng thái viết thường hoặc các định dạng bổ sung khi chủ nguồn đã phê duyệt mapping.

### 5.2. Đếm NULL và khoảng trống thực tế

~~~sql
SELECT
    count(*) AS total_rows,
    count(*) FILTER (
        WHERE order_id_raw IS NULL
    ) AS null_order_id,
    count(*) FILTER (
        WHERE order_date_raw IS NULL
    ) AS null_order_date,
    count(*) FILTER (
        WHERE order_date_raw IS NOT NULL
          AND btrim(order_date_raw) = ''
    ) AS blank_order_date,
    count(*) FILTER (
        WHERE amount_raw = 'N/A'
    ) AS amount_na_token,
    count(*) FILTER (
        WHERE status_raw IS NULL
    ) AS null_status
FROM raw_orders;
~~~

**Kết quả:** 6 dòng; mã đơn NULL = 1; ngày NULL = 1 và ngày rỗng = 1; số tiền sentinel **N/A** = 1; trạng thái NULL = 1. Nếu chỉ đếm NULL mà bỏ qua chuỗi rỗng/sentinel, độ đầy đủ sẽ bị đánh giá quá cao.

### 5.3. Đo tỷ lệ tuân thủ pattern và không có dữ liệu

~~~sql
WITH counts AS (
    SELECT
        count(*) AS total_rows,
        count(*) FILTER (
            WHERE order_id_raw ~ '^[0-9]{6}$'
        ) AS canonical_id_rows,
        count(*) FILTER (
            WHERE order_date_raw ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
        ) AS iso_date_shape_rows,
        count(*) FILTER (
            WHERE amount_raw ~ '^[0-9]+[.][0-9]{2}$'
        ) AS canonical_amount_rows,
        count(*) FILTER (
            WHERE status_raw IN ('PAID', 'PENDING', 'FAILED')
        ) AS canonical_status_rows,
        count(*) FILTER (
            WHERE updated_at_raw ~
                  '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([+-][0-9]{2}:[0-9]{2}|Z)$'
        ) AS offset_timestamp_shape_rows
    FROM raw_orders
)
SELECT
    *,
    round(100.0 * canonical_id_rows / nullif(total_rows, 0), 2)
        AS id_conformance_pct,
    round(100.0 * iso_date_shape_rows / nullif(total_rows, 0), 2)
        AS iso_date_shape_pct,
    round(100.0 * canonical_amount_rows / nullif(total_rows, 0), 2)
        AS amount_conformance_pct,
    round(100.0 * canonical_status_rows / nullif(total_rows, 0), 2)
        AS status_conformance_pct
FROM counts;
~~~

Kết quả mong đợi:

| Chỉ số | Số dòng / tổng 6 | Tỷ lệ |
|---|---:|---:|
| ID đúng 6 chữ số ASCII | 4/6 | 66,67% |
| Ngày **trông giống** ISO | 3/6 | 50,00% |
| Số tiền đúng hình thức không âm, 2 chữ số lẻ | 1/6 | 16,67% |
| Trạng thái thuộc tập chuẩn, đúng chữ hoa | 2/6 | 33,33% |
| Timestamp **trông giống** ISO có offset | 3/6 | 50,00% |

**Giới hạn quan trọng:** Regex chỉ kiểm tra **hình dạng chuỗi**. Ngày **2026-02-30** khớp pattern ISO nhưng không tồn tại; chuỗi giờ **25:99:99+07:00** cũng có thể khớp pattern dù sai. Cần thêm bước parse nghiêm ngặt để xác nhận giá trị hợp lệ. Tuyệt đối không kết luận **độ chính xác (accuracy)** từ kết quả regex.

Nếu tổng số bản ghi bằng 0, **nullif(total_rows, 0)** làm tỷ lệ thành NULL. Báo cáo nên ghi **“không có bản ghi để đánh giá”**, không tự suy ra 100% đạt.

### 5.4. Tìm biến thể trạng thái và giá trị ngoại lệ

~~~sql
SELECT
    coalesce(status_raw, '<NULL>') AS observed_status,
    count(*) AS row_count
FROM raw_orders
GROUP BY status_raw
ORDER BY row_count DESC, observed_status;
~~~

Nhờ phân bố thực tế, người thiết kế có thể hỏi chủ nguồn liệu **paid** và **P** có đúng nghĩa **PAID** hay không. Chỉ sau khi có mapping được duyệt mới tạo bước chuẩn hóa có kiểm soát.

Để phát hiện giá trị tiền không theo mẫu chuẩn:

~~~sql
SELECT order_id_raw, amount_raw
FROM raw_orders
WHERE amount_raw IS NULL
   OR amount_raw !~ '^[0-9]+[.][0-9]{2}$'
ORDER BY order_id_raw NULLS LAST;
~~~

Truy vấn nhận diện các dòng cần xem xét. **Không** tự động thay dấu phẩy thành dấu chấm: biến thể **1.250,50** và **1,250** chỉ có thể xử lý chính xác khi biết định dạng nguồn và đơn vị.

### 5.5. Khảo sát va chạm khóa khi chuẩn hóa

~~~sql
SELECT
    lpad(order_id_raw, 6, '0') AS candidate_canonical_id,
    count(*) AS row_count,
    array_agg(order_id_raw ORDER BY order_id_raw) AS original_values
FROM raw_orders
WHERE order_id_raw ~ '^[0-9]{1,6}$'
GROUP BY lpad(order_id_raw, 6, '0')
HAVING count(*) > 1;
~~~

Kết quả cho thấy **000124** và **124** **có thể** gộp thành cùng một mã nếu thực hiện left-pad. Đây là **báo cáo nguy cơ va chạm**, không phải chứng minh hai bản ghi thực sự là một đơn. Chỉ chọn chính sách chuẩn hóa sau khi xác nhận định nghĩa ID với chủ nguồn, rồi kiểm tra lại tính duy nhất và các khóa ngoại/downstream.

### 5.6. Kiểm tra tính hợp lệ theo lịch

Không nên ép kiểu toàn bộ bảng bằng cách viết trực tiếp **order_date_raw::date**: một giá trị sai có thể làm truy vấn profiling thất bại. Cũng không nên xem **to_date** như bộ kiểm tra nghiêm ngặt nếu chưa kiểm tra hành vi chuẩn hóa của DBMS.

Có thể phân loại đầu tiên bằng SQL như sau:

~~~sql
SELECT
    order_id_raw,
    order_date_raw,
    CASE
        WHEN order_date_raw IS NULL OR btrim(order_date_raw) = ''
            THEN 'MISSING'
        WHEN order_date_raw !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            THEN 'NON_CANONICAL_FORMAT'
        ELSE 'ISO_SHAPE_ONLY_REQUIRES_CALENDAR_CHECK'
    END AS profiling_bucket
FROM raw_orders
ORDER BY order_id_raw NULLS LAST;
~~~

Sau đó dùng một parser ngày **strict** trong code hoặc chức năng chuyển đổi có cơ chế bắt lỗi được kiểm soát. Dòng **2026-02-30** phải bị phát hiện tại bước calendar validation dù đã qua regex.

## 6. Kiểm tra kiểu logic nghiêm ngặt bằng Java

Ví dụ sau dùng **Java 17** để kiểm tra một bản ghi raw theo hợp đồng giả định mục 5. Java chỉ đánh dấu lỗi; nó không âm thầm sửa dữ liệu đầu vào. Đặc biệt, **ISO_LOCAL_DATE** yêu cầu ngày hợp lệ, còn **ISO_OFFSET_DATE_TIME** yêu cầu offset.

~~~java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class RawOrderInspector {
    public record RawOrder(
            String orderId,
            String orderDate,
            String amount,
            String status,
            String updatedAt) {}

    public static List<String> inspect(RawOrder row) {
        List<String> issues = new ArrayList<>();

        if (row.orderId() == null || !row.orderId().matches("[0-9]{6}")) {
            issues.add("ORDER_ID_NOT_SIX_ASCII_DIGITS");
        }

        if (row.orderDate() == null) {
            issues.add("MISSING_ORDER_DATE");
        } else {
            try {
                LocalDate.parse(row.orderDate(), DateTimeFormatter.ISO_LOCAL_DATE);
            } catch (DateTimeParseException ex) {
                issues.add("INVALID_ISO_CALENDAR_DATE");
            }
        }

        if (row.amount() == null ||
                !row.amount().matches("[0-9]+\\.[0-9]{2}")) {
            issues.add("NON_CANONICAL_AMOUNT");
        } else {
            BigDecimal amount = new BigDecimal(row.amount());
            if (amount.precision() > 18 || amount.signum() < 0) {
                issues.add("AMOUNT_OUT_OF_CONTRACT_RANGE");
            }
        }

        if (row.status() == null ||
                !Set.of("PAID", "PENDING", "FAILED").contains(row.status())) {
            issues.add("UNKNOWN_OR_NON_CANONICAL_STATUS");
        }

        if (row.updatedAt() == null) {
            issues.add("MISSING_UPDATED_AT");
        } else {
            try {
                OffsetDateTime.parse(
                        row.updatedAt(), DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            } catch (DateTimeParseException ex) {
                issues.add("INVALID_TIMESTAMP_OR_MISSING_OFFSET");
            }
        }

        return issues;
    }

    // Chỉ dùng cho trường văn bản khi hợp đồng cho phép NFC.
    public static String normalizeDisplayText(String text) {
        return text == null ? null : Normalizer.normalize(text, Normalizer.Form.NFC);
    }
}
~~~

**Ví dụ kết quả:**

- Dòng **000123**: không có lỗi theo các quy tắc ví dụ, nhưng vẫn **chưa được chứng minh chính xác** so với đơn hàng/nguồn thanh toán.
- Dòng **000124**: ngày dùng format khác, số tiền dùng dấu phân cách khác, trạng thái khác chữ hoa và timestamp thiếu offset.
- Dòng **124**: ID không đủ 6 ký tự, số tiền không theo chuẩn và trạng thái **P** không có trong tập cho phép.
- Dòng **000125**: ngày **2026-02-30** bị parser từ chối, số tiền âm không theo định dạng mẫu, trạng thái **UNKNOWN** chưa được hỗ trợ.
- Dòng **000126**: ngày rỗng, số tiền **N/A**, timestamp thiếu; status **PAID** vẫn hợp lệ về format.
- Dòng hoàn toàn NULL: thiếu hoặc sai ở tất cả trường bắt buộc.

**Phân biệt hai việc:** phát hiện định dạng sai là một bước kiểm tra hợp lệ; quyết định ánh xạ **paid → PAID**, **P → PAID**, hoặc **1.250,50 → 1250.50** là **quy tắc biến đổi nghiệp vụ** phải được chủ nguồn phê duyệt. Cần lưu raw, phiên bản quy tắc và kết quả đã chuyển đổi; dữ liệu không thể diễn giải nên chuyển luồng quarantine để xử lý.

## 7. Biến phát hiện thành quy tắc Data Quality

Profiling sinh ra các giả thuyết về dữ liệu. Không nên tự lấy **mode** hoặc **kiểu chiếm đa số** làm hợp đồng mới; hợp đồng cần dựa trên mục đích sử dụng, thiết kế nguồn và xác nhận của owner.

| Phát hiện profiling | Quy tắc có thể thiết kế | Chiều DQ liên quan | Hành động khi không đạt |
|---|---|---|---|
| Có cột thiết yếu bị thiếu | Schema phải có đủ trường và đúng version | Đầy đủ / hợp lệ | Chặn ingestion của phiên bản không tương thích, báo owner |
| ID có độ dài khác nhau | ID phải theo format được duyệt; kiểm tra xung đột sau mapping | Hợp lệ / duy nhất | Quarantine trường hợp mơ hồ, giữ raw ID |
| Token **N/A** trong số tiền | Amount bắt buộc có số đúng format sau mapping cho phép | Đầy đủ / hợp lệ | Không ép thành 0; chuyển xử lý lỗi |
| Ngày theo hai format | Mỗi nguồn/version dùng một quy ước ngày xác định | Hợp lệ / nhất quán | Ánh xạ có điều kiện hoặc trả lỗi |
| Timestamp không có timezone | Sự kiện dùng timestamp có offset | Hợp lệ / kịp thời | Không tự gán timezone; yêu cầu nguồn bổ sung |
| Currency/scale không rõ | Có currency code, precision/scale phù hợp | Nhất quán / chính xác (cần đối soát) | Không tính tổng các đơn vị chưa đồng nhất |
| Trạng thái viết khác nhau | Domain và mapping từ nguồn sang chuẩn có phiên bản | Hợp lệ / nhất quán | Lưu giá trị gốc, báo unmapped value |

Một định nghĩa chỉ số cần có **phạm vi**, **tử số**, **mẫu số**, **thời gian**, **ngưỡng**, **owner** và **hành động**. Ví dụ:

> Tỷ lệ giá trị amount chuẩn = số dòng thuộc batch có amount parse thành công theo quy ước đã phê duyệt / tổng số dòng phải có amount trong batch. Ngưỡng cảnh báo và ngưỡng chặn phải được quyết định theo rủi ro nghiệp vụ; không mặc định mọi luồng đều cần 100%.

Nếu có bản ghi đã bị parser từ chối trước staging, mẫu số ở staging sẽ bị nhỏ đi. Cần đối soát **số dòng nguồn, số dòng nhận, số dòng parse được, số dòng bị quarantine và số dòng hợp lệ cuối cùng**. Mặt khác, tập dữ liệu không có bản ghi phải báo **không có dữ liệu đánh giá** thay vì ngụy tạo tỷ lệ hoàn hảo.

## 8. Giám sát drift và xử lý bản ghi lỗi trong pipeline

**Schema drift** là sự thay đổi trong cấu trúc được quan sát: thêm/bỏ/đổi cột, thay kiểu, nested field, nullability hoặc version. **Representation drift** là cấu trúc vẫn như cũ nhưng giá trị đổi cách biểu diễn, ví dụ trạng thái từ **PAID** thành **paid**, ngày từ ISO sang dd/MM/yyyy, hoặc số tiền chuyển locale.

~~~mermaid
flowchart LR
    A["Nguồn: file, API, DB"] --> B["Raw landing<br/>giữ dữ liệu gốc"]
    B --> C["Khảo sát schema + pattern"]
    C --> D{"Khớp hợp đồng?"}
    D -->|Có| E["Parse/chuẩn hóa theo quy tắc duyệt"]
    D -->|Không| F["Quarantine + mã lỗi"]
    E --> G["Kiểm tra DQ nghiệp vụ"]
    G --> H["Bảng/API cho consumer"]
    C --> M["Chỉ số drift và cảnh báo"]
    F --> M
    G --> M
~~~

### 8.1. Chỉ số giám sát nên có

- **Số schema mismatch** theo nguồn và version: thiếu cột, cột thừa, sai kiểu, nested key thay đổi.
- **Tỷ lệ không parse được** từng trường theo batch/cửa sổ; các pattern phổ biến mới xuất hiện.
- **Tỷ lệ NULL, rỗng và sentinel** từng trường, theo kênh/phân vùng; số dòng chưa đến đích.
- **Phân phối độ dài, precision/scale và domain value**; chú ý sự tăng đột ngột của mã/trạng thái chưa biết.
- **Số bản ghi bị giữ, thời gian xử lý, tỷ lệ replay thành công**; đối soát đầu vào/đầu ra và tình trạng dữ liệu stale nếu pipeline ngừng chạy.

Thiết lập baseline có xét giờ/ngày, phân khúc và mùa vụ. Một tỷ lệ trung bình ổn định có thể che việc toàn bộ bản ghi của một đối tác đổi schema. Cảnh báo nên kèm **nguồn, thời điểm, version, quy tắc, lượng lỗi và đầu mối xử lý**.

### 8.2. Xử lý lỗi đúng nguyên nhân

| Tình huống | Hướng xử lý có kiểm soát |
|---|---|
| Cột bắt buộc bị bỏ trong payload | Không giả lập giá trị; xác minh thay đổi API/schema và tương thích |
| Dữ liệu có thêm cột không gây ảnh hưởng | Ghi nhận drift, xem xét chấp nhận qua version/hợp đồng |
| Ngày có format mới đã được chủ nguồn xác nhận | Thêm parser theo version, giữ raw và test mẫu ranh giới |
| Amount mơ hồ như **1,250** | Không tự đoán locale; chờ thông tin hoặc quarantine |
| Mã đơn chuẩn hóa gây va chạm | Kiểm tra nguồn và khóa nghiệp vụ trước khi merge/dedup |
| Sự kiện trễ hoặc thiếu offset | Xác định timestamp chuẩn, tính lại độ trễ sau xác minh |

Quarantine nên lưu **record ID**, thời gian, nguồn, phiên bản, **mã lỗi**, đường dẫn tham chiếu tới dữ liệu gốc và trạng thái xử lý. Hạn chế đưa dữ liệu cá nhân vào log; quản lý quyền truy cập và thời hạn lưu theo chính sách tổ chức. Khi sửa nguồn hoặc mapping, replay phải có tính idempotent để tránh ghi nhận trùng.

## 9. Ghi chép kết quả profiling thành tài liệu có thể hành động

Mẫu bảng dưới đây giúp người nhận báo cáo biết **điều đã quan sát**, **điều còn chưa chắc chắn** và **việc phải làm**.

| Trường/nguồn | Kỳ vọng | Quan sát (mẫu 6 dòng) | Mức ảnh hưởng | Xử lý/owner |
|---|---|---|---|---|
| **order_id_raw** | 6 chữ số ASCII | 4/6 đúng hình dạng; **124** có thể va chạm **000124** | Cao nếu dùng join/giao dịch | Xác minh cách sinh ID, owner nguồn |
| **order_date_raw** | Ngày ISO hợp lịch | 3/6 khớp regex; **2026-02-30** không hợp lệ | Cao với báo cáo theo ngày | Xác định version định dạng, owner nguồn |
| **amount_raw** | Decimal 2 chữ số lẻ, không âm | 1/6 đúng pattern; có **N/A**, dấu phẩy, dấu âm | Cao với tính tổng và đối soát | Xác nhận currency/locale, owner nghiệp vụ |
| **status_raw** | PAID/PENDING/FAILED | 2/6 đúng domain và kiểu chữ | Trung bình đến cao tùy hành động | Duyệt mapping, chủ luồng nghiệp vụ |
| **updated_at_raw** | ISO có offset | 3/6 đúng pattern, một giá trị không offset | Cao với xử lý theo thời gian | Xác định nguồn thời gian và timezone |

Phần **mức ảnh hưởng** là giả định ban đầu. Cần điều chỉnh theo consumer và quyết định cụ thể: cùng một lỗi định dạng có thể chỉ khiến dashboard hiển thị cảnh báo nhưng có thể khiến hệ thống tự động giao hàng ra quyết định sai.

Một “profiling report” nên có: **nguồn và thời điểm chạy, định nghĩa scope, số lượng bản ghi, metadata kỳ vọng/quan sát, các phép đo với mẫu số, ví dụ lỗi không chứa dữ liệu nhạy cảm, điểm chưa chắc chắn, quyết định chuẩn hóa, ticket/owner và thời hạn kiểm tra lại**.

## 10. Bài tập tự luyện và đáp án gợi ý

**Bài tập 1 – Phân biệt ba lớp.** Bảng lưu **postal_code** kiểu INTEGER, trong đó bưu chính **01234** được nạp thành **1234**. Hãy xác định kiểu vật lý, kiểu logic và quy ước biểu diễn đúng.

**Bài tập 2 – Chỉ số.** Dùng 6 dòng ở mục 5. Tính tỷ lệ số tiền tuân thủ format và tỷ lệ ngày trông như ISO. Vì sao không thể khẳng định có 3 ngày hợp lệ chỉ nhờ regex?

**Bài tập 3 – Thay đổi nguồn.** Hôm qua đối tác gửi **2026-11-05**, hôm nay gửi **05/11/2026**. Schema vẫn là TEXT. Đây là drift loại nào và những bước nào cần làm trước khi cho pipeline tự parse?

**Bài tập 4 – Phương án kiểm soát.** Một job đọc CSV cứ gặp số tiền **"1,250"** thì tự bỏ dấu phẩy và chuyển thành **1250**. Hãy nêu hai cách chuỗi có thể được hiểu và đề xuất cách phòng sai số tiền.

**Đáp án/gợi ý:**

1. Kiểu vật lý đang là **INTEGER**; kiểu logic là **mã bưu chính/định danh**, nên thường cần chuỗi. Quy ước phải xác định độ dài, ký tự và ý nghĩa số 0 đầu. Giá trị 0 đã mất cần đối soát nguồn; không tự thêm nếu độ dài thực tế chưa được xác nhận.
2. Amount đúng pattern = **1/6 = 16,67%**; ngày theo mẫu ISO = **3/6 = 50%**. Ngày **2026-02-30** khớp regex nhưng sai lịch, cần parse strict; số lượng ngày thực sự hợp lệ theo contract trong mẫu = **2/6**.
3. Đây là **representation drift** dù không đổi kiểu cột; xác định nguồn/version, locale, ngày tháng mơ hồ, kiểm thử parser nghiêm ngặt, xác nhận với owner, ghi rõ mapping và giám sát sau triển khai.
4. **1,250** có thể là **1250** theo phân cách nghìn hoặc **1,25** theo dấu thập phân. Đề nghị hợp đồng khai báo locale và quy ước canonical, kiểm tra trước chuyển đổi, giữ raw và quarantine khi mơ hồ.

## 11. Checklist trước khi hoàn tất khảo sát cấu trúc

- [ ] Đã xác định **data product, version, grain, cửa sổ quan sát và consumer**.
- [ ] Đã đối chiếu **schema kỳ vọng với thực tế**, gồm tên cột, kiểu, NULL, precision/scale, keys và nested fields.
- [ ] Đã đo **NULL, rỗng, sentinel, pattern, độ dài, miền giá trị** với tử số/mẫu số rõ ràng.
- [ ] Đã xác định quy tắc cho **ID, Unicode/encoding, ngày giờ/timezone, tiền tệ, đơn vị và decimal**.
- [ ] Đã dùng **parse/validate đúng ngữ nghĩa**, tránh xem regex là kiểm chứng lịch, số tiền hoặc accuracy.
- [ ] Đã ghi lại **raw value và biến đổi đã được duyệt**, kiểm tra nguy cơ va chạm/đổi nghĩa.
- [ ] Đã có **owner, mức ảnh hưởng, quy tắc DQ, hành động khi lỗi và giám sát schema/representation drift**.
- [ ] Đã xác định phương pháp xử lý **bản ghi sai và dữ liệu thiếu**, có bằng chứng để replay và đối soát pipeline.

**Kết luận:** Khảo sát cấu trúc, kiểu dữ liệu và quy ước biểu diễn giúp phát hiện rủi ro ngay từ cách dữ liệu được hình thành, lưu trữ và truyền qua hệ thống. Đó là nền tảng để thiết lập kiểm tra chất lượng thực tế bằng SQL/Java, phát hiện bất thường, kiểm soát dữ liệu lỗi và bảo vệ quyết định của người sử dụng. Tuy nhiên, dữ liệu đúng cấu trúc vẫn phải được kiểm tra tiếp về **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** theo mục đích sử dụng.
