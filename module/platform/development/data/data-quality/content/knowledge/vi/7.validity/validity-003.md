# Kiểm tra mẫu ký tự và giới hạn của biểu thức chính quy

**Chương:** Tính hợp lệ  
**Module:** `DATA_QUALITY`

Giả sử hệ thống nhận mã tham chiếu đơn hàng `ORD-12345678`. Một biểu thức chính quy (*regular expression*, thường gọi là **regex**) có thể phát hiện mã này đúng cấu trúc `ORD-` theo sau bởi tám chữ số. Nhưng nếu mã `ORD-12345678` không tồn tại trong hệ thống nguồn, regex vẫn trả về **khớp mẫu**. Tương tự, chuỗi `2026-02-31` có hình dạng `YYYY-MM-DD` mà không phải ngày có thật.

Đó là ranh giới quan trọng khi đánh giá **tính hợp lệ (validity)**: regex kiểm tra một phần hợp đồng dữ liệu về **ký tự, cấu trúc và độ dài**; nó **không tự chứng minh** giá trị đúng về nghiệp vụ, tồn tại ở nguồn, nhất quán với bản ghi khác hoặc được cập nhật đúng hạn. Trong module `DATA_QUALITY`, regex hữu ích để xây dựng quy tắc và chỉ số profiling, nhưng phải đi cùng quy tắc domain, parser chuyên dụng, đối soát nguồn và kiểm soát pipeline.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc và thiết kế regex cho **tập ký tự cho phép, vị trí, số lượng ký tự và cấu trúc toàn chuỗi**.
2. Phân biệt kiểm tra **không rỗng**, **khớp mẫu**, **miền giá trị**, **ngữ nghĩa** và **đối chiếu với nguồn có thẩm quyền**.
3. Sử dụng regex có điều kiện áp dụng, xử lý riêng `MISSING`, `NOT_APPLICABLE` và `UNKNOWN_CONTEXT`.
4. Viết SQL (PostgreSQL) và Java để đo tỷ lệ khớp mẫu, có mẫu số rõ ràng và truy vết vi phạm.
5. Nhận diện rủi ro do **độ dài đầu vào, Unicode, khác biệt regex engine, chuẩn hóa dữ liệu và biểu thức có chi phí khớp lớn**.
6. Thiết kế các ca kiểm thử ranh giới và kế hoạch giám sát khi một quy tắc mẫu ký tự được đưa vào pipeline.

## 1. Regex giải quyết phần nào của tính hợp lệ?

**Tính hợp lệ** hỏi: *giá trị có tuân thủ các quy tắc biểu diễn và miền giá trị được quy định cho mục đích sử dụng hay không?* Trong thực tế, các quy tắc validity thường thuộc nhiều loại:

| Loại quy tắc | Ví dụ | Regex phù hợp đến đâu? |
| --- | --- | --- |
| **Tập ký tự** | Mã chỉ chứa chữ hoa ASCII và chữ số. | **Phù hợp:** mô tả bằng lớp ký tự. |
| **Cấu trúc/độ dài** | Mã đơn hàng dạng `ORD-` + đúng 8 chữ số. | **Phù hợp:** kiểm tra prefix và lượng ký tự. |
| **Danh mục được phép** | `currency` chỉ nhận VND, USD theo nguồn hỗ trợ. | Có thể dùng phép liệt kê, nhưng **danh mục/lookup** dễ quản lý và chính xác nghiệp vụ hơn. |
| **Khoảng số** | `amount > 0` hoặc nằm trong hạn mức đã duyệt. | **Không nên dùng regex** trên chuỗi số; dùng kiểu số và phép so sánh. |
| **Ngày lịch hợp lệ** | `2026-02-28` đúng, `2026-02-31` sai. | Regex có thể kiểm tra **hình dạng**, cần parser kiểm tra ngày thực. |
| **Quan hệ giữa các trường** | `end_at >= start_at`. | Dùng so sánh thời gian đã parse, không dùng regex. |
| **Tồn tại/khớp nguồn** | Mã khách hàng tồn tại và thuộc đúng tenant. | Cần tra cứu khóa tham chiếu và dữ liệu nguồn. |
| **Đúng với sự thật/đủ/kịp thời** | Tiền đã thu khớp sổ cái; sự kiện đã đến đầy đủ và đúng hạn. | Cần kiểm tra accuracy, completeness, timeliness hoặc consistency khác. |

Regex **khớp** không đồng nghĩa một bản ghi `PASS` tất cả quy tắc validity. Nếu hợp đồng chỉ nói “mã phải có tám chữ số”, regex chứng minh **cấu trúc**; muốn chứng minh mã có thật hoặc gắn với đúng đơn hàng phải có rule khác.

### Quy tắc mẫu phải được viết từ hợp đồng, không suy từ vài giá trị mẫu

Trước khi viết biểu thức, ghi rõ:

- **Trường nào?** Ví dụ `order_ref`, `customer_code`, `phone_e164`.
- **Ai phải có trường?** Tất cả đơn, chỉ đơn khách đăng ký, hay chỉ thông báo qua SMS?
- **Tập ký tự?** Chữ hoa ASCII, chữ Unicode, chữ số ASCII, dấu gạch nối ASCII, dấu cộng?
- **Cấu trúc?** Tiền tố, nhóm ký tự, dấu phân cách, độ dài tối thiểu/tối đa.
- **Có cho phép khoảng trắng hay chữ thường không?** Kiểm trên dữ liệu gốc hay sau chuẩn hóa được phê duyệt?
- **Quy tắc có phân biệt nguồn/phiên bản không?** Mã legacy có thể có mẫu khác mã mới.
- **Ai phê duyệt?** Chủ sở hữu dữ liệu/ứng dụng cần xác nhận ràng buộc để tránh gắn nhãn sai cho dữ liệu hợp lệ.

## 2. Thành phần cơ bản của regex

Xét quy tắc minh họa:

~~~regex
^ORD-[0-9]{8}$
~~~

Mẫu này mô tả chuỗi **bắt đầu bằng `ORD-`, tiếp theo đúng tám chữ số ASCII và kết thúc ngay sau đó**.

| Ký hiệu | Ý nghĩa trong ví dụ | Lưu ý |
| --- | --- | --- |
| `^` | Bắt đầu chuỗi ở chế độ thông thường. | Phải hiểu tùy chọn multiline của từng engine; dùng API full-match khi có thể. |
| `ORD-` | Chuỗi chữ và dấu gạch nối cố định. | Chữ hoa/thường phân biệt theo cấu hình engine. |
| `[0-9]` | Một chữ số ASCII từ 0 đến 9. | Rõ ràng hơn `\d` khi hợp đồng yêu cầu đúng ASCII. |
| `{8}` | Lặp chính xác 8 lần. | Có thể viết `{m,n}` cho khoảng m đến n lần. |
| `$` | Kết thúc chuỗi theo cách engine định nghĩa. | Một số chế độ xử lý dòng có ngữ nghĩa khác; kiểm thử input có newline. |
| `[A-Z]` | Một chữ hoa ASCII A–Z. | Không tự bao gồm mọi chữ cái có dấu tiếng Việt. |
| `[A-Za-z0-9]` | Chữ Latin ASCII và chữ số ASCII. | Không có nghĩa mọi mã định danh đều được phép dùng tập này. |
| `\+` | Dấu cộng `+` theo nghĩa ký tự thực. | Nếu không escape, `+` là toán tử lặp. |
| `.` | Một ký tự bất kỳ theo quy tắc của engine/flags. | Thường quá rộng cho mã định danh; hạn chế `.*`. |
| `(A\|B)` | Một trong hai nhánh A hoặc B. | Phải đặt nhóm đúng để toàn bộ mẫu được neo chặt. |
| `?`, `*`, `+` | Không/1, không/nhiều, một/nhiều lần lặp. | `*` có thể chấp nhận chuỗi rỗng nếu không có ràng buộc khác. |

**Phân biệt `\d` với `[0-9]`:** cách `\d` xử lý Unicode phụ thuộc engine và cờ. Nếu hợp đồng cho phép **chữ số ASCII**, viết `[0-9]` rõ ràng. Tương tự `\w` có thể bao gồm dấu gạch dưới hoặc ký tự Unicode theo chế độ, không nên thay cho danh sách ký tự nghiệp vụ chưa được định nghĩa.

### 2.1. Vì sao phải khớp toàn chuỗi?

Ví dụ các giá trị:

| Giá trị | Kết quả với `^ORD-[0-9]{8}$` | Lý do |
| --- | --- | --- |
| `ORD-12345678` | **Khớp** | Đúng prefix và tám chữ số. |
| `ORD-1234567` | **Không khớp** | Chỉ bảy chữ số. |
| `ORD-123456789` | **Không khớp** | Có chín chữ số. |
| `XORD-12345678` | **Không khớp** | Thừa ký tự ở đầu. |
| `ORD-12345678-X` | **Không khớp** | Thừa ký tự ở cuối. |
| `ord-12345678` | **Không khớp** | Chữ thường không được phép theo mẫu hiện tại. |
| ` ORD-12345678` | **Không khớp** | Có khoảng trắng trước mã. |
| `ORD-１２３４５６７８` | **Không khớp** | Đây là chữ số full-width, không phải ASCII `0–9`. |

Nếu chỉ tìm **một đoạn khớp** bên trong chuỗi (substring search), giá trị `XORD-12345678` có thể bị chấp nhận sai khi biểu thức không neo đầu/cuối. Dùng **full-match** trong Java hoặc regex có neo phù hợp và kiểm thử hành vi trong PostgreSQL.

## 3. Thiết kế mẫu ký tự cho các loại dữ liệu thường gặp

### 3.1. Mã tham chiếu đơn hàng và mã khách

Giả định hợp đồng nguồn quy định:

- `order_ref`: tiền tố `ORD-` + **8 chữ số ASCII**, ví dụ `ORD-12345678`.
- `customer_code`: **2 chữ cái ASCII viết hoa** + dấu gạch nối + **6 chữ số**, ví dụ `AB-123456`.

~~~regex
^ORD-[0-9]{8}$
^[A-Z]{2}-[0-9]{6}$
~~~

Các mẫu này **không** xác nhận `ORD-12345678` là đơn có thật, không xác nhận `AB-123456` thuộc đúng khách, không kiểm tra trùng mã và không kiểm tra khách có hoạt động hay không. Muốn làm những việc đó phải có đối soát hệ thống nguồn, tham chiếu hoặc uniqueness rule.

Nếu mã legacy có hình dạng khác, tránh mở rộng vô điều kiện thành `.*`. Nên gắn **phiên bản hợp đồng theo nguồn/thời điểm**, ví dụ cho phép hai mẫu được chủ sở hữu phê duyệt và báo riêng tỷ lệ mỗi phiên bản.

### 3.2. Số điện thoại ở hình thức quốc tế

Một mẫu **kiểm tra hình thức sơ bộ** với ký tự `+` và các chữ số ASCII:

~~~regex
^\+[1-9][0-9]{1,14}$
~~~

Mẫu này nhận dấu `+`, sau đó một chữ số đầu từ 1–9 và thêm 1–14 chữ số, tức **2–15 chữ số** sau dấu cộng. Mẫu là phép **sàng lọc hình thức minh họa**, không phải bộ xác minh số điện thoại thực sự có thể gọi tới hoặc đã được nhà mạng cấp phát. Trong thực tế, quy tắc E.164 và các metadata vùng/kế hoạch đánh số cần thư viện chuyên dụng được cập nhật.

Các giá trị như `+84901234567` có thể khớp hình thức nhưng chưa chứng minh số còn hoạt động, thuộc đúng người dùng hoặc đủ điều kiện nhận SMS. Một số mã quốc gia/độ dài đòi kiểm tra riêng. Không dùng regex đơn giản này để tự xác nhận tính **chính xác** của số điện thoại.

### 3.3. Ngày tháng và email: đừng cố giải quyết mọi thứ bằng một regex

Mẫu ngày tháng theo hình thức:

~~~regex
^[0-9]{4}-[0-9]{2}-[0-9]{2}$
~~~

Mẫu này cho phép `2026-02-31` và `2026-13-45` vì chỉ kiểm tra vị trí và số lượng chữ số. **Ngày hợp lệ** phải được parse bằng kiểu ngày và cơ chế kiểm tra lịch, ví dụ `LocalDate.parse` ở Java; sau đó mới kiểm tra điều kiện nghiệp vụ như “không ở tương lai” hay “sau ngày bắt đầu”.

Tương tự, email có cú pháp và các trường hợp quốc tế phức tạp. Regex đơn giản `^.+@.+\..+$` có thể dùng để **gợi ý đầu vào trông giống email**, nhưng không tương đương xác minh đầy đủ định dạng, miền nhận thư, địa chỉ tồn tại hoặc quyền sở hữu hộp thư. Nên dùng bộ phân tích phù hợp với hợp đồng hệ thống, chính sách cho email quốc tế và xác minh qua luồng nghiệp vụ nếu cần.

### 3.4. Chữ cái có dấu và Unicode

Mẫu `^[A-Z]+$` loại tên tiếng Việt như `Đặng`, trong khi `[A-Za-z ]+` cũng bỏ qua nhiều chữ có dấu. Nếu trường là **tên người**, regex ASCII không phù hợp trừ khi hợp đồng thực sự giới hạn như vậy.

Java có các lớp ký tự Unicode như `\p{L}` (chữ cái) và `\p{M}` (dấu kết hợp), nhưng không phải engine nào cũng hỗ trợ cùng cú pháp hoặc cách diễn giải. Ví dụ ở Java, mẫu `[\p{L}\p{M} ]+` cho phép chữ cái, dấu kết hợp và khoảng trắng theo Unicode, nhưng **không có nghĩa đã xác nhận một tên người hợp lệ**. Các ký tự phân cách, dấu nối, dạng ghép Unicode và chính sách tên hiển thị cần được định nghĩa riêng.

Trước khi chuẩn hóa Unicode, phải phân biệt **chuẩn hóa để hiển thị/tìm kiếm** với **thay đổi khóa định danh**. Việc đổi Unicode normalization form, đổi chữ hoa/thường hoặc chuyển chữ số full-width sang ASCII có thể làm hai giá trị trước đây khác nhau trở thành trùng nhau; cần lưu giá trị gốc và chốt chính sách cùng chủ sở hữu.

## 4. Khi nào regex không nên là công cụ chính?

Regex thích hợp để kiểm tra **một chuỗi có thuộc một ngôn ngữ ký tự có cấu trúc rõ ràng hay không**. Nhưng nhiều quy tắc data quality yêu cầu kiến thức mà regex không có:

| Câu hỏi | Vì sao regex không đủ? | Kiểm tra bổ sung |
| --- | --- | --- |
| `ORD-12345678` có tồn tại không? | Cấu trúc đúng không chứng minh đối tượng tồn tại. | Tra `orders`/nguồn có thẩm quyền theo khóa và tenant. |
| `2026-02-31` có phải ngày thật? | Hình dạng năm-tháng-ngày không đảm bảo ngày lịch. | Parse bằng kiểu `DATE`/`LocalDate`, kiểm tra strict. |
| Số tiền `000100` có đúng là 100 hay 1,00? | Cần hợp đồng đơn vị và kiểu số; biểu diễn không đủ. | Parse số, currency, scale/đơn vị và đối soát. |
| Mã `VND` có đang được nguồn cho phép không? | Mẫu ba chữ hoa chấp nhận cả mã không được hỗ trợ. | Danh mục currency theo nguồn, version và thời gian. |
| Email/điện thoại đã xác minh thuộc khách? | Mẫu không xác nhận quyền sở hữu. | Dữ liệu đã xác thực, quy trình xác minh. |
| Đơn có bị gửi lặp? | Mỗi ID có thể đúng mẫu dù xuất hiện nhiều lần. | Kiểm tra uniqueness/idempotency theo business key. |
| Bản ghi có đến đủ và kịp thời? | Không thấy bản ghi **chưa đến** và không biết SLA. | Manifest/sequence, timestamp và thời điểm sẵn sàng. |
| Hai trường có nhất quán không? | Regex từng trường không kiểm tra quan hệ giữa chúng. | Rule liên trường, join và quy tắc vòng đời nghiệp vụ. |

Một chuỗi `ORD-12345678` **khớp regex** và **không NULL**, nhưng vẫn có thể sai về accuracy, consistency hoặc uniqueness. Trong báo cáo, nên gọi đúng tên chỉ số là **tỷ lệ khớp mẫu mã tham chiếu**, không gộp thành “độ chính xác đơn hàng”.

## 5. Điều kiện áp dụng và phân loại kết quả

Tình huống minh họa: hệ thống thương mại điện tử tiếp nhận các sự kiện đơn hàng. Hợp đồng quy định:

- `order_ref` **bắt buộc cho tất cả sự kiện thuộc phạm vi** và phải khớp `^ORD-[0-9]{8}$`.
- `customer_code` chỉ **bắt buộc cho khách `REGISTERED`**, theo mẫu `^[A-Z]{2}-[0-9]{6}$`.
- Với `customer_type = GUEST`, `customer_code` **không bắt buộc**, nên riêng quy tắc này có trạng thái `NOT_APPLICABLE`.
- Nếu `customer_type` thiếu/ngoài miền, chưa biết quy tắc mã khách có áp dụng hay không: `UNKNOWN_CONTEXT`.
- `phone_e164` bắt buộc nếu `notification_channel = SMS`. Với `NONE`, phép kiểm tra số nhận SMS **không áp dụng**; nếu kênh chưa xác định, `UNKNOWN_CONTEXT`.

### Vì sao kết quả cần nhiều hơn PASS/FAIL?

| Kết quả của một quy tắc | Ý nghĩa | Có được tính là PASS không? |
| --- | --- | --- |
| `PASS` | Bản ghi thuộc diện kiểm tra và khớp toàn bộ mẫu. | **Có**, cho đúng rule đó. |
| `MISSING` | Trường bắt buộc NULL, rỗng hoặc chỉ có khoảng trắng theo hợp đồng. | Không; thường là vi phạm **completeness**. |
| `FAIL_PATTERN` | Trường có giá trị nhưng không khớp cấu trúc. | Không; vi phạm rule **validity** này. |
| `NOT_APPLICABLE` | Quy tắc không bắt buộc trong ngữ cảnh hợp lệ. | **Không**; thống kê riêng. |
| `UNKNOWN_CONTEXT` | Không đủ ngữ cảnh để chọn nhánh kiểm tra. | **Không**; cần kiểm tra ngữ cảnh. |
| `CHECK_ERROR` | Công cụ kiểm tra không chạy được hoặc hợp đồng mẫu chưa nạp. | **Không**; giữ trạng thái chưa xác minh và xử lý lỗi kiểm soát. |

Không được dùng `WHERE order_ref IS NOT NULL` rồi chỉ đo phần còn lại để công bố “100% mã hợp lệ”; những dòng thiếu giá trị đã bị loại trước khi đo. Đồng thời, không dùng `NULL ~ pattern` trong SQL như thể tự động trả `FALSE`: trong SQL, phép so khớp với `NULL` trả về **UNKNOWN/NULL**, do đó cần phân loại `MISSING` bằng nhánh `CASE` riêng.

### Khi nào nên chuẩn hóa trước khi so mẫu?

Chỉ nên áp dụng chuẩn hóa nếu **hợp đồng cho phép và có thể truy vết**:

- **Trim khoảng trắng:** nếu nguồn cam kết không bao giờ gửi khoảng trắng thừa, `" ORD-12345678"` phải là `FAIL_PATTERN` để thấy lỗi nguồn; không âm thầm `TRIM` rồi coi PASS.
- **Đổi chữ hoa:** nếu nguồn cho phép nhập mã không phân biệt hoa/thường, có thể chuyển sang dạng canonical trước khi so, nhưng phải lưu raw value và ghi nhận tỷ lệ cần chuẩn hóa.
- **Unicode normalization:** dùng chuẩn thống nhất cho trường liên quan; không tự áp dụng cho khóa định danh khi chưa xét nguy cơ gộp mã.
- **Các ký tự nhìn giống nhau:** dấu gạch ngang ASCII `-` khác một số dấu gạch Unicode; chữ số ASCII khác chữ số full-width. Regex ASCII có thể chủ ý từ chối để bảo đảm tính tương tác.

Trong bài này, **giá trị gốc được giữ nguyên** và **không trim trước khi so mẫu**. Việc dùng `BTRIM` chỉ để nhận diện trường rỗng/toàn khoảng trắng. Nếu có khoảng trắng quanh mã khác rỗng, kết quả là `FAIL_PATTERN`.

## 6. Thực hành SQL với PostgreSQL

Giả sử bảng `raw_order_events` chứa **mỗi lần tiếp nhận vật lý** (một sự kiện logic có thể được gửi lại khi retry):

~~~text
ingest_id             BIGINT        -- khóa tiếp nhận kỹ thuật, khác NULL
tenant_id             TEXT
source_system         TEXT
event_id              TEXT
order_ref             TEXT
customer_type         TEXT
customer_code         TEXT
notification_channel  TEXT
phone_e164            TEXT
ingested_at           TIMESTAMPTZ   -- được tầng tiếp nhận gắn, khác NULL
~~~

**Giả định phạm vi:** lần tiếp nhận có `ingested_at` từ `2026-11-01 00:00:00+07` đến **trước** `2026-11-02 00:00:00+07`. Bảng lưu cả những lần gửi lại; các phép đo dưới đây có mẫu số là **lần tiếp nhận**, chưa phải số sự kiện logic hoặc số đơn hàng. Để đo chất lượng trên sự kiện logic, phải xác nhận khóa `(tenant_id, source_system, event_id)` và xử lý replay/xung đột theo hợp đồng trước.

### 6.1. Phân loại ba quy tắc độc lập

~~~sql
WITH scoped AS (
    SELECT
        ingest_id,
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__MISSING_SOURCE__') AS source_group,
        order_ref,
        customer_type,
        customer_code,
        notification_channel,
        phone_e164
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
checked AS (
    SELECT
        ingest_id,
        source_group,
        CASE
            WHEN order_ref IS NULL OR BTRIM(order_ref) = ''
                THEN 'MISSING'
            WHEN order_ref ~ '^ORD-[0-9]{8}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS order_ref_result,
        CASE
            WHEN customer_type IS NULL
              OR customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'UNKNOWN_CONTEXT'
            WHEN customer_type = 'GUEST'
                THEN 'NOT_APPLICABLE'
            WHEN customer_code IS NULL OR BTRIM(customer_code) = ''
                THEN 'MISSING'
            WHEN customer_code ~ '^[A-Z]{2}-[0-9]{6}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS customer_code_result,
        CASE
            WHEN notification_channel IS NULL
              OR notification_channel NOT IN ('SMS', 'NONE')
                THEN 'UNKNOWN_CONTEXT'
            WHEN notification_channel = 'NONE'
                THEN 'NOT_APPLICABLE'
            WHEN phone_e164 IS NULL OR BTRIM(phone_e164) = ''
                THEN 'MISSING'
            WHEN phone_e164 ~ '^\+[1-9][0-9]{1,14}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS phone_result
    FROM scoped
)
SELECT
    source_group,
    rule_name,
    result,
    COUNT(*) AS received_rows
FROM checked
CROSS JOIN LATERAL (
    VALUES
        ('VAL-ORDER-REF-01', order_ref_result),
        ('VAL-CUSTOMER-CODE-01', customer_code_result),
        ('VAL-PHONE-FORMAT-01', phone_result)
) AS per_rule(rule_name, result)
GROUP BY source_group, rule_name, result
ORDER BY source_group, rule_name, result;
~~~

Truy vấn tách ba phép kiểm tra theo **điều kiện áp dụng riêng** và nhóm theo `source_group`. Một lần tiếp nhận sinh ba kết quả (một cho mỗi rule); không được cộng `received_rows` giữa các rule rồi gọi đó là “số bản ghi lỗi phân biệt”.

**Đọc đúng kết quả:**

- `order_ref_result = MISSING` phản ánh thiếu trường bắt buộc, không phải có giá trị sai mẫu.
- `customer_code_result = NOT_APPLICABLE` là khách GUEST, không phải PASS; `UNKNOWN_CONTEXT` xảy ra khi không xác định được loại khách.
- `phone_result = FAIL_PATTERN` chỉ có nghĩa trường số điện thoại **không phù hợp hình thức minh họa**, chưa kết luận số có thật hay nhận được SMS.
- Nếu `source_system` thiếu, dữ liệu nằm trong nhóm `__MISSING_SOURCE__` thay vì biến mất. Cần rule riêng về thiếu khóa nguồn.
- Bảng chỉ có các lần tiếp nhận đã đến; truy vấn không nhận diện sự kiện **chưa bao giờ tới** và không đo được lỗi khi timestamp nạp không tồn tại ngoài giả định dữ liệu đầu vào.

### 6.2. Tính chỉ số có mẫu số đúng

Dùng lại nguyên hai CTE `scoped` và `checked` của truy vấn trên, rồi thay `SELECT` cuối bằng:

~~~sql
SELECT
    source_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'PASS'
    ) AS order_ref_pass,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'MISSING'
    ) AS order_ref_missing,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'FAIL_PATTERN'
    ) AS order_ref_bad_pattern,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE order_ref_result = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS strict_order_ref_pass_pct,
    COUNT(*) FILTER (
        WHERE customer_code_result IN
              ('PASS', 'MISSING', 'FAIL_PATTERN')
    ) AS customer_code_applicable,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'PASS'
    ) AS customer_code_pass,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'NOT_APPLICABLE'
    ) AS customer_code_not_applicable,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'UNKNOWN_CONTEXT'
    ) AS customer_code_unknown_context,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_code_result = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE customer_code_result IN
                      ('PASS', 'MISSING', 'FAIL_PATTERN')
            ), 0
        ), 2
    ) AS customer_code_pass_pct_on_applicable
FROM checked
GROUP BY source_group
ORDER BY observed_receipts DESC;
~~~

Ở đây:

- `strict_order_ref_pass_pct` có mẫu số **mọi lần tiếp nhận thuộc phạm vi** vì `order_ref` được yêu cầu cho tất cả.
- `customer_code_pass_pct_on_applicable` chỉ dùng nhóm `REGISTERED` đủ ngữ cảnh để quyết định tính bắt buộc; số `GUEST` không ở mẫu số và được báo riêng.
- Nếu `customer_code_applicable = 0`, tỷ lệ trả `NULL`, nghĩa là **không đủ đối tượng áp dụng để tính**, không phải đạt 100%.
- `MISSING` và `FAIL_PATTERN` có thể được tổng hợp thành một chỉ số **tỷ lệ không đạt quy tắc định dạng/mã bắt buộc**, nhưng phải giữ hai số tách biệt để biết nên sửa **thiếu dữ liệu** hay **sai cấu trúc**.
- Ngưỡng chấp nhận, chẳng hạn 99,5%, phải được **chủ sở hữu nghiệp vụ phê duyệt** theo mục đích sử dụng. Tỷ lệ cao toàn hệ thống có thể che nhóm nguồn nhỏ lỗi nặng, vì vậy cần bảng theo nguồn/tenant/phiên bản.

### 6.3. Test trực tiếp ranh giới regex trong SQL

Thử mẫu bằng tập input nhỏ **trước khi kiểm tra trên hàng triệu dòng**:

~~~sql
WITH cases(value, expected_match) AS (
    VALUES
        ('ORD-12345678'::text, TRUE),
        ('ORD-00000000'::text, TRUE),
        ('ORD-1234567'::text, FALSE),
        ('ORD-123456789'::text, FALSE),
        ('XORD-12345678'::text, FALSE),
        ('ORD-12345678X'::text, FALSE),
        ('ord-12345678'::text, FALSE),
        (' ORD-12345678'::text, FALSE),
        (NULL::text, FALSE)
)
SELECT
    value,
    expected_match,
    COALESCE(value ~ '^ORD-[0-9]{8}$', FALSE) AS actual_match,
    expected_match = COALESCE(
        value ~ '^ORD-[0-9]{8}$', FALSE
    ) AS test_passed
FROM cases;
~~~

**Kiểm tra `NULL` ở đây** là kiểm tra *Boolean khớp mẫu* dành riêng cho test harness, không phải chính sách đánh giá dữ liệu. Trong rule thực, `NULL` cần kết quả `MISSING` thay vì bị gộp với `FAIL_PATTERN`.

PostgreSQL sử dụng toán tử `~` để tìm khớp regex **phân biệt hoa/thường** và `~*` cho tìm khớp không phân biệt hoa/thường. Các toán tử này có ngữ nghĩa regex riêng của PostgreSQL. **Không sao chép nguyên mẫu Java** có cú pháp đặc thù sang SQL mà không kiểm thử. Cũng không thay `~` bằng `LIKE` rồi cho rằng hai ngôn ngữ tương đương.

## 7. Java: biên dịch mẫu một lần và dùng full-match

Với Java 17+, có thể dùng `java.util.regex.Pattern` và `Matcher.matches()` để kiểm tra **toàn chuỗi**. Biên dịch `Pattern` một lần thay vì tạo lại cho từng bản ghi, nhất là trong luồng dữ liệu lớn.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

enum RuleState {
    PASS, MISSING, FAIL_PATTERN, NOT_APPLICABLE, UNKNOWN_CONTEXT
}

record OrderInput(
        String orderRef,
        String customerType,
        String customerCode,
        String notificationChannel,
        String phoneE164) {}

record RuleFinding(String ruleId, RuleState state, String reasonCode) {}

final class FormatChecks {
    // .matches() tự yêu cầu toàn bộ đầu vào khớp mẫu.
    private static final Pattern ORDER_REF =
            Pattern.compile("ORD-[0-9]{8}");
    private static final Pattern CUSTOMER_CODE =
            Pattern.compile("[A-Z]{2}-[0-9]{6}");
    private static final Pattern PHONE_E164_SHAPE =
            Pattern.compile("\\+[1-9][0-9]{1,14}");

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static RuleFinding requiredShape(
            String ruleId, String value, Pattern pattern) {
        if (blank(value)) {
            return new RuleFinding(ruleId, RuleState.MISSING, "EMPTY_VALUE");
        }
        if (!pattern.matcher(value).matches()) {
            return new RuleFinding(
                    ruleId, RuleState.FAIL_PATTERN, "WRONG_SHAPE");
        }
        return new RuleFinding(ruleId, RuleState.PASS, "MATCHED");
    }

    static List<RuleFinding> check(OrderInput row) {
        List<RuleFinding> out = new ArrayList<>();
        if (row == null) {
            out.add(new RuleFinding(
                    "INPUT-CONTEXT-01", RuleState.UNKNOWN_CONTEXT,
                    "MISSING_RECORD"));
            return List.copyOf(out);
        }

        out.add(requiredShape(
                "VAL-ORDER-REF-01", row.orderRef(), ORDER_REF));

        if ("GUEST".equals(row.customerType())) {
            out.add(new RuleFinding(
                    "VAL-CUSTOMER-CODE-01", RuleState.NOT_APPLICABLE,
                    "GUEST_HAS_NO_REQUIRED_CUSTOMER_CODE"));
        } else if ("REGISTERED".equals(row.customerType())) {
            out.add(requiredShape(
                    "VAL-CUSTOMER-CODE-01",
                    row.customerCode(), CUSTOMER_CODE));
        } else {
            out.add(new RuleFinding(
                    "VAL-CUSTOMER-CODE-01", RuleState.UNKNOWN_CONTEXT,
                    "UNKNOWN_CUSTOMER_TYPE"));
        }

        if ("NONE".equals(row.notificationChannel())) {
            out.add(new RuleFinding(
                    "VAL-PHONE-FORMAT-01", RuleState.NOT_APPLICABLE,
                    "SMS_NOT_REQUESTED"));
        } else if ("SMS".equals(row.notificationChannel())) {
            out.add(requiredShape(
                    "VAL-PHONE-FORMAT-01",
                    row.phoneE164(), PHONE_E164_SHAPE));
        } else {
            out.add(new RuleFinding(
                    "VAL-PHONE-FORMAT-01", RuleState.UNKNOWN_CONTEXT,
                    "UNKNOWN_NOTIFICATION_CHANNEL"));
        }
        return List.copyOf(out);
    }
}
~~~

**Điểm cần nhớ:**

- `Matcher.matches()` kiểm tra **toàn bộ** giá trị; `Matcher.find()` chỉ tìm một đoạn khớp, dễ cho qua mã có ký tự thừa nếu sử dụng sai.
- Java cần escape dấu `\` trong **chuỗi Java**: `Pattern.compile("\\+[1-9][0-9]{1,14}")` tạo regex bắt đầu bằng dấu cộng thực. PostgreSQL và Java không dùng cùng cú pháp string literal trong mọi trường hợp.
- `String.isBlank()` dùng để xác định chuỗi rỗng hoặc chỉ có khoảng trắng. Giá trị khác rỗng vẫn được kiểm tra **nguyên trạng** bằng `Pattern`, không tự trim rồi PASS.
- Kết quả mã chỉ đánh giá **hình thức của ba trường minh họa** và trạng thái áp dụng; chưa đối soát mã có thật, chưa kiểm tra số điện thoại đã cấp phát, chưa kiểm tra trùng ID giữa các bản ghi.
- Nếu nguồn `SMS` yêu cầu số điện thoại, `MISSING` có thể dẫn tới cách ly/không gửi tin; `FAIL_PATTERN` cần xử lý khác theo quy định. Không cho phép bản ghi `UNKNOWN_CONTEXT` tự động đi tiếp như PASS.

### 7.1. Kiểm tra ngày tháng bằng parser, không chỉ regex

Ngay cả sau khi chuỗi ngày khớp `^[0-9]{4}-[0-9]{2}-[0-9]{2}$`, phải parse để xác minh tính đúng của lịch:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.regex.Pattern;

final class DateTextRule {
    private static final Pattern SHAPE =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static final DateTimeFormatter STRICT_ISO_DATE =
            DateTimeFormatter.ISO_LOCAL_DATE
                    .withResolverStyle(ResolverStyle.STRICT);

    static boolean isRealIsoDate(String raw) {
        if (raw == null || !SHAPE.matcher(raw).matches()) return false;
        try {
            LocalDate.parse(raw, STRICT_ISO_DATE);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }
}
~~~

Ví dụ `2026-02-28` trả **true**, `2026-02-31` trả **false**. `2024-02-29` là ngày nhuận hợp lệ; `2025-02-29` không hợp lệ. Nếu ứng dụng cần kiểm tra ngày không lớn hơn hiện tại, hãy thêm **quy tắc nghiệp vụ** riêng và xác định múi giờ/thời điểm chốt; parser không tự biết yêu cầu đó.

## 8. Giới hạn kỹ thuật và rủi ro của regex

### 8.1. Regex engine không phải ngôn ngữ chung tuyệt đối

Không thể giả định mẫu viết cho Java sẽ chạy y hệt trên PostgreSQL, Python, JavaScript hay một công cụ ETL. Những khác biệt cần xác minh gồm:

- **Cú pháp lớp Unicode**, POSIX character class, shorthand như `\d`, `\w`.
- **Anchors** và tác động của chế độ multiline / newline.
- **Look-ahead, look-behind, backreference** và mức độ được hỗ trợ.
- **Escaping** trong regex, trong chuỗi chương trình và trong SQL literal.
- **Case-insensitive matching**, Unicode case folding và locale.
- **Cách API khớp toàn chuỗi hay tìm một phần chuỗi**.

Ví dụ `ORDER_REF.matcher(value).matches()` trong Java đã là full-match, còn PostgreSQL `value ~ 'ORD-[0-9]{8}'` có thể khớp **một đoạn** trong chuỗi dài hơn; nên dùng `^...$` với `~` và kiểm thử ranh giới. Hãy đặt **bộ test chung** cho cả hai engine thay vì chỉ so sánh biểu thức bằng mắt.

### 8.2. Hiệu năng và biểu thức có chi phí khớp quá lớn

Regex không phải lúc nào cũng chạy tuyến tính theo chiều dài đầu vào. Một số mẫu có nhiều nhánh và lượng lặp lồng nhau dễ gây **backtracking rất tốn CPU** khi đầu vào dài và gần khớp, ví dụ mẫu dạng `(a+)+$` áp vào một chuỗi rất nhiều `a` rồi kết thúc bằng ký tự không phù hợp.

Các biện pháp thực tế:

1. **Giới hạn độ dài đầu vào trước khi chạy regex** theo hợp đồng: ví dụ mã tham chiếu đơn có độ dài kỳ vọng 12 ký tự thì không cần chạy regex trên chuỗi hàng megabyte.
2. **Ưu tiên mẫu đơn giản, giới hạn rõ**: `ORD-[0-9]{8}` dễ kiểm tra hơn mẫu với nhiều nhóm `.*`.
3. **Không ghép trực tiếp regex từ input không tin cậy**. Nếu người dùng nhập ký tự tìm kiếm, cần phân biệt đó là **literal** hay **một regex được quản trị**; Java có `Pattern.quote(...)` cho chuỗi literal.
4. **Biên dịch/cấu hình pattern một lần**, gắn phiên bản và kiểm thử trên input cực ngắn, cực dài, không khớp ở cuối.
5. **Thiết lập giới hạn thời gian và tài nguyên tại tầng thực thi** nếu nền tảng hỗ trợ; tránh cho một regex phức tạp làm tắc toàn pipeline.
6. **Theo dõi CPU, thời gian đánh giá, tỷ lệ timeout và `CHECK_ERROR`** bên cạnh tỷ lệ `FAIL_PATTERN`.

Nếu cần parser ngày, JSON, địa chỉ hoặc cú pháp có nhiều luật phụ thuộc, ưu tiên **parser/thư viện chuyên dụng** thay vì tạo regex khổng lồ khó kiểm thử và bảo trì.

### 8.3. Chuẩn hóa có thể che dữ liệu sai nguồn

Chuỗi `"ord-12345678"` có thể được chuyển thành `"ORD-12345678"` và vượt regex, nhưng điều đó chỉ hợp lý nếu hợp đồng **cho phép mã không phân biệt hoa/thường**. Nếu nguồn bắt buộc gửi chữ hoa, tự chuyển sẽ che lỗi. Tốt nhất lưu:

| Trường ghi nhận | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `raw_value` | `ord-12345678` | Bằng chứng nguồn thực gửi. |
| `normalized_value` | `ORD-12345678` | Chỉ được tạo theo phép chuẩn hóa đã phê duyệt. |
| `normalization_rule_version` | `NORM-ORDER-REF-v2` | Theo dõi thay đổi cách biến đổi. |
| `raw_shape_result` | `FAIL_PATTERN` | Phân biệt lỗi nguồn với dữ liệu đã sửa. |
| `canonical_shape_result` | `PASS` | Cho biết giá trị sau chuẩn hóa có thể sử dụng theo hợp đồng. |

Không đưa các giá trị chứa dữ liệu cá nhân vào log rộng rãi; mã lỗi, nguồn, tham chiếu an toàn, kết quả và phiên bản rule thường đủ để điều tra. Đặc biệt số điện thoại/email cần xử lý theo chính sách bảo vệ dữ liệu.

## 9. Đo chất lượng và đưa quy tắc vào pipeline

### 9.1. Chỉ số nên được đặt tên chính xác

Giả sử đã nhận **10.000 lần tiếp nhận** và áp dụng các quy tắc minh họa:

| Quy tắc | PASS | MISSING | FAIL_PATTERN | NOT_APPLICABLE | UNKNOWN_CONTEXT |
| --- | ---: | ---: | ---: | ---: | ---: |
| `VAL-ORDER-REF-01` | 9.650 | 220 | 130 | 0 | 0 |
| `VAL-CUSTOMER-CODE-01` | 7.700 | 180 | 120 | 1.900 | 100 |

Với `order_ref` bắt buộc cho tất cả:

\[
\text{Tỷ lệ PASS trên toàn tập}
=\frac{9\,650}{10\,000}\times100\%=96{,}50\%.
\]

Trong những giá trị **không rỗng** của trường này:

\[
\text{Tỷ lệ khớp mẫu trên giá trị hiện diện}
=\frac{9\,650}{9\,650+130}\times100\%
\approx98{,}67\%.
\]

Hai chỉ số không mâu thuẫn: một phép đo cả **tính đầy đủ + cấu trúc**, phép còn lại chỉ đo **cấu trúc trên giá trị đã hiện diện**. Phải đặt tên và giữ mẫu số rõ ràng.

Với `customer_code`, chỉ **7.700 + 180 + 120 = 8.000** lần tiếp nhận thuộc `REGISTERED` đã biết ngữ cảnh và phải có mã:

\[
\text{Tỷ lệ PASS của nhóm áp dụng}
=\frac{7\,700}{8\,000}\times100\%
=96{,}25\%.
\]

**1.900** bản ghi `GUEST` là `NOT_APPLICABLE`, còn **100** bản ghi thiếu/nghi vấn loại khách là `UNKNOWN_CONTEXT`. Không được tính hai nhóm này thành PASS, cũng không giấu đi khi báo cáo toàn bộ tập.

**Quan trọng:** số liệu chỉ cho biết **các lần tiếp nhận được kiểm tra**, không chứng minh số sự kiện logic duy nhất, độ đầy đủ của sự kiện chưa đến hoặc tính chính xác của mã. Một sự kiện retry có thể tạo nhiều lần tiếp nhận và làm chỉ số lệch nếu mục tiêu thực là chất lượng **một sự kiện logic**.

### 9.2. Mẫu rule registry và hành động

| Thuộc tính | Ví dụ `VAL-ORDER-REF-01` |
| --- | --- |
| `rule_id / version` | `VAL-ORDER-REF-01 / v1.0` |
| `scope / grain` | Tất cả lần tiếp nhận đơn hàng thuộc cửa sổ; khi báo cáo logic-event phải khử lặp riêng. |
| `applicability` | Mọi sự kiện có nghĩa vụ chứa `order_ref`. |
| `missing condition` | `NULL`, chuỗi rỗng, chỉ có khoảng trắng. |
| `pattern / engine` | PostgreSQL `^ORD-[0-9]{8}$`; Java `ORD-[0-9]{8}` + `matches()`. |
| `normalization` | Không sửa dữ liệu gốc trước kiểm tra; chỉ báo riêng nếu có canonicalization được duyệt. |
| `success condition` | Giá trị hiện diện, khớp toàn bộ mẫu. |
| `severity` | Theo tác động của trường với điểm dùng; ví dụ `HIGH` nếu là khóa đối soát. |
| `on failure` | Gắn mã vi phạm, cách ly hoặc cảnh báo phù hợp; không tự động xóa. |
| `owner / review` | Data Owner duyệt quy tắc; Data Engineering triển khai và theo dõi. |
| `evidence` | `run_id`, phiên bản rule, nguồn, ingest ID, thời điểm, mã trạng thái. |

Không đặt mức nghiêm trọng chỉ dựa vào việc “regex không khớp”. Sai mẫu cho trường mô tả phụ có thể nhẹ, nhưng sai mẫu cho định danh thanh toán có thể rất nghiêm trọng. Đánh giá theo **khả năng ảnh hưởng quyết định hoặc giao dịch**.

### 9.3. Luồng kiểm tra đề xuất

~~~mermaid
flowchart TD
    A[Nhận dữ liệu, bảo toàn giá trị gốc] --> B[Kiểm tra ngữ cảnh và điều kiện áp dụng]
    B --> C{Đã biết ngữ cảnh?}
    C -->|Không| D[UNKNOWN_CONTEXT: xác minh/cách ly]
    C -->|Có| E{Quy tắc có áp dụng?}
    E -->|Không| F[NOT_APPLICABLE: theo dõi số lượng]
    E -->|Có| G{Trường bắt buộc có giá trị?}
    G -->|Không| H[MISSING: xử lý completeness]
    G -->|Có| I[Kiểm tra full-match bằng regex]
    I -->|Không khớp| J[FAIL_PATTERN: ghi bằng chứng]
    I -->|Khớp| K[PASS về cấu trúc]
    K --> L[Kiểm tra domain/parser/tham chiếu khi cần]
    L --> M[Chỉ công bố dữ liệu theo chính sách chất lượng]
    D --> N[Quản lý lỗi và giám sát pipeline]
    H --> N
    J --> N
    F --> N
    M --> N
~~~

Khi một bản ghi `FAIL_PATTERN`, hệ thống có thể **cách ly, cảnh báo, sửa ở nguồn hoặc chạy lại** sau khi sửa. Khi regex timeout hoặc dịch vụ rule registry không sẵn sàng, đó là `CHECK_ERROR` — **không được giả lập PASS**. Khi nguồn mở thêm schema/phiên bản mới, cần cập nhật quy tắc đã phê duyệt và kiểm tra hồi quy trên dữ liệu cũ, thay vì nới thành `.*`.

Theo dõi kết quả theo **nguồn, tenant, phiên bản schema, loại giao dịch và cửa sổ thời gian**. Một nguồn có tỷ lệ mã sai 30% có thể bị che bởi tỷ lệ 99% của toàn hệ thống. Luôn hiển thị **số lượng và tỷ lệ**, cũng như số bản ghi không đủ ngữ cảnh.

## 10. Bộ kiểm thử ranh giới và những sai lầm thường gặp

### 10.1. Ma trận ca kiểm thử khuyến nghị

| Nhóm thử nghiệm | Input ví dụ | Kỳ vọng |
| --- | --- | --- |
| Khớp cơ bản | `ORD-12345678` | PASS `VAL-ORDER-REF-01`. |
| Độ dài thấp hơn giới hạn | `ORD-1234567` | FAIL_PATTERN. |
| Độ dài cao hơn giới hạn | `ORD-123456789` | FAIL_PATTERN. |
| Chữ thay cho số | `ORD-1234A678` | FAIL_PATTERN. |
| Ký tự thừa đầu/cuối | `XORD-12345678`, `ORD-12345678-X` | FAIL_PATTERN. |
| Khoảng trắng | ` ORD-12345678`, `ORD-12345678 ` | FAIL_PATTERN theo hợp đồng không trim. |
| Hoa/thường | `ord-12345678` | FAIL_PATTERN nếu chỉ chấp nhận chữ hoa. |
| Dấu gạch Unicode | `ORD‐12345678` với dấu gạch Unicode khác ASCII | FAIL_PATTERN. |
| Chữ số không ASCII | `ORD-１２３４５６７８` | FAIL_PATTERN. |
| NULL/rỗng/space | `NULL`, `''`, `'   '` | MISSING, không phải FAIL_PATTERN. |
| Dòng mới, ký tự điều khiển | `ORD-12345678\n` theo input có ký tự xuống dòng | Không được chấp nhận nếu hợp đồng cấm ký tự thừa; kiểm thử engine/flags. |
| Trường không áp dụng | GUEST thiếu customer_code | NOT_APPLICABLE. |
| Thiếu ngữ cảnh | customer_type không xác định | UNKNOWN_CONTEXT. |
| Input cực dài | 1 triệu ký tự lạ | Từ chối theo giới hạn độ dài đầu vào; không chạy regex tốn tài nguyên. |
| Ngày hình thức đúng nhưng vô thực | `2026-02-31` | Regex hình dạng khớp; parser ngày trả FAIL. |
| Số điện thoại đúng hình thức nhưng không xác thực | `+84901234567` | Chỉ PASS về hình thức sơ bộ, chưa xác nhận số có thật. |

### 10.2. Những lỗi thiết kế dễ mắc

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng regex không neo hoặc `find()` để xác nhận mã. | Chấp nhận chuỗi có ký tự thừa. | `matches()` hoặc regex neo toàn chuỗi; test ranh giới. |
| Viết `.*` ở chỗ chưa rõ định dạng. | Gần như mọi chuỗi đều khớp, vô hiệu hóa quy tắc. | Chốt hợp đồng; nếu chưa biết, trạng thái rule `PENDING_APPROVAL`. |
| Dùng `\d` rồi giả định luôn chỉ có ASCII. | Kết quả có thể khác theo engine/flags. | Viết `[0-9]` nếu hợp đồng yêu cầu ASCII. |
| Dùng `[A-Z]` cho tên người Việt. | Loại sai chữ có dấu hợp lệ. | Chọn xử lý Unicode theo mục đích, dùng test dữ liệu thực tế. |
| Regex ngày tháng được coi là parser lịch. | `2026-02-31` qua kiểm tra hình thức. | Dùng date parser với kiểm tra strict. |
| Tên currency đúng ba chữ hoa được coi là hợp lệ. | Chuỗi bất kỳ như `XYZ` cũng có ba chữ hoa. | Lookup danh mục được hỗ trợ và rule theo thời điểm. |
| Kết luận mã đúng mẫu là mã đúng nghiệp vụ. | Không kiểm tra tồn tại, ownership hay tính nhất quán. | Đối chiếu nguồn có thẩm quyền/quan hệ dữ liệu. |
| Bỏ `NULL` trước khi tính tỷ lệ. | Làm mẫu số nhỏ đi, chất lượng tăng giả. | Báo riêng MISSING, FAIL_PATTERN, PASS. |
| Tự trim/uppercase mọi input trước khi đo. | Che lỗi dữ liệu nguồn và thay đổi định danh. | Chỉ chuẩn hóa theo hợp đồng, giữ raw và version logic. |
| Copy regex Java nguyên sang PostgreSQL. | Escape, syntax, anchor hoặc Unicode khác nhau. | Bộ test chung và kiểm thử đúng engine triển khai. |
| Mẫu có nhánh lặp lồng nhau và input không giới hạn. | Nguy cơ tiêu tốn CPU, tắc pipeline. | Mẫu đơn giản, giới hạn input, theo dõi thời gian chạy. |
| Gộp `CHECK_ERROR` vào `PASS` khi quá hạn. | Dữ liệu chưa được kiểm chứng trở thành “hợp lệ”. | Ghi lỗi kiểm soát riêng, thử lại/cách ly theo rủi ro. |

## 11. Bài tập thực hành

Nguồn `WEB` và `POS` gửi các lần tiếp nhận đơn hàng. Trong kỳ có **5.000 lần tiếp nhận** thuộc phạm vi (giả định hệ thống đã đo riêng độ đầy đủ của nguồn):

- `order_ref`: **4.750** lần tiếp nhận có mã khớp `^ORD-[0-9]{8}$`, **100** thiếu mã và **150** có giá trị nhưng không khớp mẫu.
- `customer_type`: **3.800** lần tiếp nhận là `REGISTERED`, **1.100** là `GUEST` và **100** thiếu hoặc không hợp lệ.
- Trong **3.800** lần tiếp nhận `REGISTERED`: **3.600** customer_code khớp `^[A-Z]{2}-[0-9]{6}$`, **120** thiếu và **80** sai mẫu.
- Trong **150** order_ref sai mẫu có **40** giá trị `ord-12345678` được đề xuất sửa thành chữ hoa; chưa có phê duyệt cho phép chuẩn hóa.
- Một trường ngày được gửi dưới dạng chuỗi `2026-02-31` và khớp `^[0-9]{4}-[0-9]{2}-[0-9]{2}$`.

**Câu hỏi:**

1. Tính tỷ lệ **PASS order_ref** trên toàn bộ 5.000 lần tiếp nhận và **tỷ lệ khớp mẫu chỉ trên giá trị order_ref hiện diện**.
2. Tính tỷ lệ `customer_code` PASS trên **tập bắt buộc có mã**; nêu vì sao không cộng 1.100 `GUEST` vào mẫu số đó.
3. Phân biệt kết luận về **40 mã viết thường** trước và sau khi có chính sách cho phép chuẩn hóa. Nếu chưa được duyệt, có nên coi là PASS không?
4. Chuỗi ngày `2026-02-31` có được coi là hợp lệ không? Hãy chỉ ra hai lớp kiểm tra cần có.
5. Một số `+84901234567` khớp regex sơ bộ; có thể khẳng định đó là số điện thoại đã đăng ký với khách hàng không?
6. Đề xuất **một bộ ca kiểm thử chung** cho regex giữa SQL và Java và một cách giám sát để tránh nguồn nhỏ bị che khuất trong tỷ lệ toàn hệ thống.
7. Trong pipeline, nếu vì quá tải mà regex timeout với một số input cực dài, trạng thái đánh giá và hành động an toàn nên là gì?

### Gợi ý đáp án

1. Tỷ lệ PASS trên toàn bộ: \(4.750/5.000=\mathbf{95\%}\). Tỷ lệ khớp trên giá trị hiện diện: \(4.750/(4.750+150)\approx\mathbf{96{,}94\%}\). Hai chỉ số khác mẫu số; 100 giá trị thiếu không được lặng lẽ bỏ khỏi chỉ số PASS tổng.
2. Tỷ lệ PASS trên tập áp dụng: \(3.600/3.800\approx\mathbf{94{,}74\%}\). **1.100 GUEST** là NOT_APPLICABLE, **100 trường hợp** loại khách không rõ là UNKNOWN_CONTEXT. Không tính các nhóm đó là PASS hoặc đưa vào mẫu số áp dụng của `customer_code`.
3. Nếu hợp đồng hiện tại bắt buộc chữ hoa, **40 mã đó FAIL_PATTERN**. Chỉ sau khi chính sách đổi hoa/thường được duyệt mới có thể tạo giá trị canonical, **giữ raw value** và báo riêng tỷ lệ được chuẩn hóa. Không sửa âm thầm để nâng PASS.
4. Regex chỉ xác nhận **hình thức**, còn parser lịch phải bác `2026-02-31`. Sau đó, nếu cần, kiểm tra thêm khoảng ngày nghiệp vụ, ví dụ không ở tương lai so với thời điểm chốt.
5. **Không.** Regex hình thức không xác minh nhà mạng cấp phát, khả năng liên lạc hoặc quyền sở hữu số. Cần công cụ/nguồn xác minh phù hợp.
6. Tập test gồm chuỗi đúng, thiếu/thừa độ dài, ký tự đầu/cuối, chữ thường, Unicode, khoảng trắng, `NULL`, newline và input cực dài. Cùng expected result được chạy trên SQL và Java; dashboard chia theo nguồn, có tử số/mẫu số và số MISSING/FAIL_PATTERN riêng.
7. Dùng **CHECK_ERROR**, không PASS. Áp dụng giới hạn input, ghi lỗi/metric và retry có kiểm soát hoặc cách ly theo severity/điểm dùng; sửa mẫu hoặc cấu hình trước khi mở chặn dữ liệu chưa kiểm chứng.

## Ghi nhớ

- Regex là công cụ tốt để kiểm tra **tập ký tự, độ dài và cấu trúc**, nhưng chỉ là **một phần** của tính hợp lệ.
- Phải kiểm tra **toàn chuỗi**, phân biệt `MISSING`, `FAIL_PATTERN`, `NOT_APPLICABLE`, `UNKNOWN_CONTEXT` và `CHECK_ERROR`; không đẩy thiếu dữ liệu vào nhóm hợp lệ.
- Chuỗi đúng mẫu không chứng minh **ngày có thật, mã tồn tại, số điện thoại/email thuộc người dùng, số tiền chính xác** hoặc dữ liệu đủ và kịp thời.
- Regex Java và PostgreSQL có khác biệt về **engine, escape, Unicode, flags và hành vi khớp**; sử dụng bộ test chung và rule version.
- Giới hạn độ dài đầu vào, tránh mẫu backtracking phức tạp, không xây regex trực tiếp từ input không tin cậy, và giữ dữ liệu gốc khi chuẩn hóa.
- Trong `DATA_QUALITY`, gắn regex với **hợp đồng nguồn, điều kiện áp dụng, chỉ số SQL/Java, cảnh báo, xử lý bản ghi lỗi và giám sát pipeline** để có kết luận chất lượng dữ liệu có căn cứ.
