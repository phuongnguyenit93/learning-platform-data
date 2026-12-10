# Kiểm tra độ dài theo ký tự, mã Unicode và byte

Trong **DATA_QUALITY**, một chuỗi trông như “một ký tự” trên màn hình chưa chắc được lưu bằng **một đơn vị độ dài**. Ví dụ, chữ **é** có thể là một mã Unicode `U+00E9` hoặc là hai mã `U+0065 U+0301` (chữ e và dấu sắc kết hợp). Chúng có thể hiển thị giống nhau nhưng có số **code point** và byte UTF-8 khác nhau. Tương tự, emoji **😀** thường chiếm một mã Unicode nhưng hai đơn vị UTF-16 của Java và bốn byte UTF-8; cờ **🇻🇳** là một hình hiển thị được tạo từ hai code point.

Nếu không nói rõ “độ dài” là **ký tự hiển thị, Unicode code point, đơn vị UTF-16 hay byte theo encoding**, một quy tắc hợp lệ có thể từ chối dữ liệu đúng, chấp nhận dữ liệu vượt giới hạn lưu trữ hoặc cho kết quả khác nhau giữa PostgreSQL và Java.

Bài học thuộc chương **Tính hợp lệ** của module **DATA_QUALITY** hướng dẫn thiết kế và thực thi quy tắc độ dài theo mục đích nghiệp vụ: giao diện người dùng, giao thức trao đổi, cột cơ sở dữ liệu và hệ thống downstream. Nội dung kết hợp data profiling, kiểm tra độ đầy đủ và hợp lệ, nhận diện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng **SQL/Java**, đồng thời chỉ rõ những giới hạn mà phép đếm ký tự không thể chứng minh về tính chính xác hoặc tính duy nhất.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **byte**, **UTF-16 code unit**, **Unicode code point** và **grapheme cluster** (cụm ký tự người dùng cảm nhận).
2. Tính và giải thích độ dài của ASCII, chữ có dấu, emoji, cờ và chuỗi chứa dấu kết hợp.
3. Chọn đúng phép đo cho quy tắc “tối đa N ký tự” hoặc “tối đa M byte UTF-8”, kèm đơn vị, normalization và chính sách NULL.
4. Dùng **PostgreSQL** với `char_length`, `octet_length` để profiling và kiểm tra giới hạn byte của chuỗi.
5. Dùng **Java 17** với `String.length()`, `codePointCount()`, `Pattern("\\X")` và bộ mã hóa UTF-8 để đo các đại lượng khác nhau.
6. Giải thích hệ quả của **Unicode normalization**, khoảng trắng, surrogate lỗi, cắt chuỗi và thay đổi cách biểu diễn đối với các chiều chất lượng dữ liệu.

## 2. Bốn khái niệm thường bị gọi chung là “ký tự”

| Đơn vị | Định nghĩa | Ví dụ công cụ | Dùng khi nào |
|---|---|---|---|
| **Byte** | Đơn vị lưu trữ/truyền tải 8 bit; số byte phụ thuộc encoding | PostgreSQL `octet_length(text)` trong DB UTF-8; Java UTF-8 encoder | Giới hạn message, cột/field tính theo byte, API, lưu trữ |
| **UTF-16 code unit** | Đơn vị 16 bit trong biểu diễn UTF-16; một code point ngoài BMP thường dùng **hai** code unit | Java `String.length()` | Làm việc với API/chỉ số chuỗi UTF-16, không dùng thay số ký tự hiển thị |
| **Unicode code point** | Một giá trị mã Unicode, ví dụ U+00E9 hoặc U+1F600 | Java `codePointCount`; PostgreSQL `char_length` trên UTF-8 (đếm ký tự mã hóa) | Giới hạn độ dài theo code point, phân tích nội dung đã giải mã |
| **Extended grapheme cluster** | Cụm code point mà người dùng thường cảm nhận như một đơn vị, theo quy tắc phân đoạn Unicode | Java regex `\\X`; thư viện hỗ trợ Unicode grapheme segmentation | Giới hạn tên hiển thị, bộ đếm chữ trong UI, thao tác theo cụm |

**Không có một hàm “length” chung áp dụng được cho mọi yêu cầu.** Một chuỗi gồm ba code point có thể hiển thị như một emoji duy nhất, và một chữ có dấu cũng có thể được biểu diễn bằng nhiều code point. Grapheme cluster gần với cách đếm ký tự người dùng hơn, nhưng **không đồng nghĩa số ô màn hình, số glyph hay chiều rộng hiển thị**; font, hệ điều hành và công cụ dựng chữ còn ảnh hưởng cách trình bày.

### 2.1. Unicode code point khác UTF-16 code unit

Unicode phân biệt giữa **mã trừu tượng** của ký tự và **cách mã hóa thành đơn vị lưu trữ**. Trong UTF-8, một code point có thể dùng từ một đến bốn byte. Trong UTF-16, code point thuộc **Basic Multilingual Plane (BMP)** thường dùng một code unit, còn code point ngoài BMP dùng **surrogate pair** gồm hai code unit.

Vì vậy:

- Java `"A".length()` = **1** và số code point = **1**.
- Java `"😀".length()` = **2** nhưng số code point = **1**.
- Chuỗi `"e" + dấu sắc kết hợp` có **2 code point**, có thể hình thành **1 grapheme cluster**.

Điều này cũng có nghĩa **chỉ số mảng ký tự trong Java** có thể nằm giữa hai code unit của một surrogate pair. Không nên cắt `substring(0, n)` rồi mặc nhiên cho rằng đã giữ nguyên n ký tự người dùng.

### 2.2. Một cụm hiển thị có thể gồm nhiều mã

Một lá cờ như **🇻🇳** thường gồm **hai regional indicator code point**. Emoji **👩‍💻** gồm **người phụ nữ (U+1F469)**, **zero-width joiner (U+200D)** và **máy tính xách tay (U+1F4BB)**. Các chuỗi này chứa nhiều code point nhưng thường được hiển thị như **một cụm grapheme**.

Trình duyệt, terminal hoặc font không hỗ trợ tổ hợp có thể hiển thị thành nhiều hình. Vì vậy hợp đồng dữ liệu cần định nghĩa **đơn vị đo theo thuật toán Unicode**, không dựa duy nhất vào số hình nhìn thấy trên một máy.

## 3. Bảng đo: cùng nội dung, những độ dài khác nhau

Giả sử dữ liệu được lưu dưới dạng **UTF-8 hợp lệ**, không có byte lỗi, và dùng quy tắc phân đoạn **extended grapheme cluster**. Bảng dưới mô tả các chuỗi mẫu:

| Dữ liệu | Các code point chính | Java UTF-16 units | Code points | Grapheme clusters | Byte UTF-8 |
|---|---|---:|---:|---:|---:|
| `ABC` | U+0041 U+0042 U+0043 | 3 | 3 | 3 | 3 |
| **é** (dạng dựng sẵn, NFC) | U+00E9 | 1 | 1 | 1 | 2 |
| **é** (e + dấu kết hợp) | U+0065 U+0301 | 2 | 2 | 1 | 3 |
| **😀** | U+1F600 | 2 | 1 | 1 | 4 |
| **🇻🇳** | U+1F1FB U+1F1F3 | 4 | 2 | 1 | 8 |
| **👩‍💻** | U+1F469 U+200D U+1F4BB | 5 | 3 | 1 | 11 |
| Chuỗi rỗng `""` | Không có | 0 | 0 | 0 | 0 |

Dòng **é** được tạo từ chữ **e** cộng mã dấu kết hợp; nó **khác chuỗi byte** với ký tự **é** dựng sẵn. Hai chuỗi có thể trông giống hệt trên giao diện. Nếu một ứng dụng giới hạn **2 byte UTF-8**, é dạng NFC (2 byte) đạt, nhưng e + dấu kết hợp (3 byte) không đạt nếu dữ liệu **chưa được chuẩn hóa**.

**Bài học từ bảng:** đừng suy số byte bằng cách nhân số ký tự với một hằng số như 1, 2 hoặc 4. Đối với UTF-8, độ dài thực tế là **tổng byte được tạo sau khi encode đúng chuỗi đầu vào**, không phải số ký tự hiển thị.

## 4. Định nghĩa quy tắc độ dài trước khi viết code

Giả sử một trường `short_label` có hợp đồng minh họa như sau:

| Thuộc tính | Ví dụ |
|---|---|
| **Đối tượng** | `short_label` của một dòng danh mục đã nhập |
| **Kiểu dữ liệu** | Unicode text được giải mã hợp lệ từ UTF-8 |
| **Bắt buộc có giá trị?** | Có: `NULL` và chuỗi trống được coi là thiếu |
| **Độ dài hợp lệ** | **1–3 Unicode code point** |
| **Giới hạn truyền tải** | Tối đa **4 byte UTF-8** |
| **Normalization** | Trước mắt đánh giá **raw decoded value**; chưa tự sửa NFC |
| **Grain của chỉ số** | Một dòng vật lý trong snapshot đã định |
| **Đơn vị và điều kiện** | `1 <= codepoints <= 3 AND utf8_bytes <= 4` |
| **Xử lý kết quả** | NULL → UNKNOWN đối với phép đo độ dài; chuỗi rỗng → FAIL vì không đạt tối thiểu 1 |

Ngưỡng **3 code point và 4 byte** chỉ để minh họa khác biệt phép đo, **không phải giới hạn được khuyến nghị cho tên người hoặc chuỗi người dùng nhập**.

Theo hợp đồng này, trên bảy chuỗi không NULL của bảng trên:

- `ABC`, **é**, **e + dấu kết hợp**, **😀** đạt hai giới hạn.
- **🇻🇳** và **👩‍💻** đạt giới hạn **code point** nhưng **không đạt giới hạn byte**.
- Chuỗi rỗng không đạt giới hạn nhỏ nhất.
- NULL chưa thể đo số code point/byte; vẫn được tính là **thiếu dữ liệu** của trường bắt buộc.

Kết quả phép đo độ dài: **4 PASS, 3 FAIL, 1 UNKNOWN** trên **8 bản ghi**. Trong nhóm **7 bản ghi không NULL**, tỷ lệ PASS = **4/7 ≈ 57,14%**. Nếu kiểm tra “vừa hiện diện, vừa đạt độ dài” trên toàn bộ 8 bản ghi, phải đặt **tên chỉ số và mẫu số khác**; không được tự gọi 4/7 là “57,14% tất cả bản ghi hợp lệ”.

### 4.1. Khi nào phải đo grapheme cluster?

Nếu yêu cầu kinh doanh là **“người dùng có thể nhập tối đa 20 ký tự nhìn thấy”**, code point có thể không phản ánh mong đợi của người dùng: một emoji ghép hoặc một chữ gồm base + dấu kết hợp có thể chiếm nhiều code point nhưng vẫn được người dùng nhận thức là một cụm.

Khi đó nên đặt quy tắc theo **extended grapheme clusters** và ghi rõ **phiên bản chuẩn Unicode / thư viện thực hiện**. Có thể đồng thời đặt giới hạn **byte** riêng để bảo vệ hệ thống downstream. Chỉ giới hạn grapheme không đảm bảo giới hạn byte, vì một cụm có thể chứa nhiều code point và byte.

Không nên áp dụng cùng logic “ký tự người dùng” cho một **mã giao dịch ASCII**, nơi hợp đồng có thể cần chính xác mẫu `[A-Z0-9]{n}` và giới hạn byte. Ngữ cảnh quyết định đơn vị, không phải cách gọi trường.

## 5. Ba bẫy thường gặp khi đo độ dài

### 5.1. NULL, rỗng và toàn khoảng trắng

Ba giá trị khác nhau:

- **NULL:** không có giá trị để đo; đối với validity-by-length có thể là **UNKNOWN**, với completeness của trường bắt buộc là **FAIL**.
- **Chuỗi rỗng `""`:** giá trị tồn tại với độ dài **0**; nếu min = 1 thì **FAIL** ở quy tắc độ dài.
- **Chuỗi gồm dấu cách `"   "`:** có **3 code point và 3 byte UTF-8**, có thể vượt qua kiểm tra độ dài đơn thuần dù không có nội dung hữu ích.

Vì vậy một hợp đồng thường phải có **quy tắc hiện diện/nội dung** riêng, ví dụ “không được chỉ toàn khoảng trắng Unicode”, và quy tắc độ dài theo đơn vị định nghĩa rõ. PostgreSQL `BTRIM(text)` mặc định loại bỏ **dấu cách thông thường** ở đầu/cuối, không phải tất cả ký tự khoảng trắng Unicode. Java `isBlank()` cũng có ngữ nghĩa riêng. Nếu cần chấp nhận hoặc loại cụ thể NBSP, zero-width space hay các dấu phân cách khác, hãy nêu tập ký tự được xử lý, không giả định hai hệ thống có cùng chính sách mặc định.

### 5.2. Unicode normalization: NFC khác NFD

Unicode cho phép một số văn bản có **các biểu diễn tương đương theo chuẩn tắc** (*canonically equivalent*). Ví dụ:

- **NFC:** é thường là một code point U+00E9, có **2 byte UTF-8**.
- **NFD:** e + U+0301 là hai code point, có **3 byte UTF-8**.

Nếu hợp đồng yêu cầu **normalize NFC rồi lưu và kiểm tra**, cả hai đầu vào có thể cho cùng chuỗi chuẩn hóa trước khi đo. Nếu hợp đồng yêu cầu **giữ nguyên dữ liệu gốc**, kết quả độ dài có thể khác nhau dù hình hiển thị tương tự.

Quy trình an toàn là lưu (hoặc tham chiếu có kiểm soát tới) **raw_value**, áp dụng normalization **theo chính sách đã được phê duyệt**, lưu **normalization_form/version** và đo trên **giá trị sẽ thực sự được lưu hoặc gửi**. Không tự động đổi sang dạng tương thích như **NFKC** nếu nghiệp vụ chưa đồng ý: một số biến đổi tương thích có thể thay đổi ký hiệu, cách biểu diễn và ảnh hưởng đến định danh.

**Lưu ý về tính duy nhất:** sau normalization, hai chuỗi từng khác byte có thể bằng nhau. Nếu normalization là một phần định nghĩa khóa, phải kiểm tra uniqueness trên **giá trị đã chuẩn hóa theo cùng chính sách**, đồng thời tránh hợp nhất hai thực thể khác nhau chỉ vì hiển thị tương tự.

### 5.3. Cắt chuỗi có thể làm hỏng dữ liệu

Cắt thô theo byte có thể **cắt giữa chuỗi byte UTF-8 của một code point**, khiến đầu ra không còn UTF-8 hợp lệ. Cắt theo UTF-16 code unit có thể chia đôi một surrogate pair; cắt theo code point có thể tách dấu kết hợp khỏi chữ cái hoặc tách một emoji ZWJ thành nhiều phần.

Nguyên tắc xử lý:

1. Xác định **đơn vị cắt được phép**: grapheme cluster nếu giữ nguyên ký tự người dùng; code point nếu hợp đồng yêu cầu và chấp nhận tác động hiển thị.
2. Cắt ở **ranh giới hợp lệ**, sau đó **encode UTF-8 và đo lại byte**.
3. Không tự ý cắt số điện thoại, mã giao dịch, số định danh hoặc dữ liệu tài chính: cắt có thể làm **đổi nghĩa**, gây trùng khóa hoặc đối soát sai.
4. Nếu không thể đáp ứng giới hạn mà không làm mất ý nghĩa, **từ chối có lý do hoặc chuyển sang quy trình sửa dữ liệu** thay vì “sửa” âm thầm.

Độ dài không phải bằng chứng về **độ chính xác**: một chuỗi có đúng 10 ký tự vẫn có thể là mã khách hàng sai.

## 6. Data profiling trước khi đặt ngưỡng

Trước khi thiết lập quy tắc, nên khảo sát trên **tập dữ liệu có phạm vi và thời điểm quan sát rõ ràng**:

- Tổng bản ghi `total_rows`, số NULL và số chuỗi rỗng.
- Phân bố `char_length`/code point: min, max, P50, P95, P99.
- Phân bố `octet_length` trong encoding đích: min, max, các phân vị.
- Tỷ lệ vi phạm `min_codepoints`, `max_codepoints` hoặc `max_utf8_bytes`.
- Số chuỗi **không ở normalization form** đã chọn.
- Sự khác nhau theo **nguồn, phiên bản ứng dụng, ngôn ngữ, trường và cửa sổ thời gian**.

Một nguồn chỉ có ASCII có thể cho byte = code point trong mọi bản ghi. Khi nguồn mới bắt đầu gửi tiếng Việt hoặc emoji, phân bố byte thay đổi đáng kể dù độ dài hiển thị không đổi. Không được lập tức coi đó là dữ liệu sai: phải xác định giới hạn **có phải yêu cầu thật** hay chỉ là giả định sai của hệ thống cũ.

Với tên người, địa chỉ và nội dung tự do, thường nên ưu tiên **quy tắc giới hạn có lý do nghiệp vụ hoặc kỹ thuật**, không dùng phân vị lịch sử làm chuẩn cứng. Ví dụ “hầu hết tên dưới 30 code point” **không chứng minh** tên 31 code point là không hợp lệ.

## 7. Thực hành PostgreSQL: đo code point và byte UTF-8

Trong cơ sở dữ liệu PostgreSQL dùng `server_encoding = 'UTF8'`:

- `char_length(text)` (hay `character_length`) đếm **ký tự của chuỗi text đã giải mã**, trong ví dụ Unicode UTF-8 tương ứng số code point, **không đếm grapheme cluster**.
- `octet_length(text)` đếm **số byte của biểu diễn text trong encoding của database**, ở đây là UTF-8.
- `length(text)` là phép đo độ dài theo ký tự; **không dùng thay `octet_length`** khi giới hạn thuộc giao thức byte.
- `octet_length(bytea)` đếm byte nhị phân của dữ liệu gốc. Dữ liệu byte không mã hóa hợp lệ cần được kiểm tra/giải mã trước khi xử lý như text.

Có thể xác nhận encoding bằng:

~~~sql
SHOW server_encoding;
-- Bài minh họa yêu cầu kết quả UTF8.
~~~

### 7.1. Tạo dữ liệu mẫu không phụ thuộc font/việc copy emoji

PostgreSQL hỗ trợ cú pháp chuỗi Unicode escape `U&'...'`. Với code point ngoài BMP, dạng `\+XXXXXX` sử dụng **sáu chữ số hex** sau dấu cộng. Ví dụ sau tự chứa các giá trị trong bảng ở mục 3.

~~~sql
WITH samples (row_id, raw_value) AS (
    VALUES
        ('R1', 'ABC'::text),
        ('R2', U&'\00E9'),                      -- é dựng sẵn
        ('R3', U&'e\0301'),                    -- e + combining acute
        ('R4', U&'\+01F600'),                  -- 😀
        ('R5', U&'\+01F1FB\+01F1F3'),         -- 🇻🇳
        ('R6', U&'\+01F469\200D\+01F4BB'),    -- 👩‍💻
        ('R7', ''::text),
        ('R8', NULL::text)
),
profile AS (
    SELECT
        row_id, raw_value,
        char_length(raw_value) AS codepoints,
        octet_length(raw_value) AS utf8_bytes
    FROM samples
),
checks AS (
    SELECT *,
        CASE
            WHEN raw_value IS NULL THEN 'UNKNOWN'
            WHEN codepoints BETWEEN 1 AND 3
              AND utf8_bytes <= 4 THEN 'PASS'
            ELSE 'FAIL'
        END AS length_result
    FROM profile
)
SELECT
    row_id, codepoints, utf8_bytes, length_result
FROM checks
ORDER BY row_id;
~~~

Kết quả mong đợi:

| row_id | codepoints | utf8_bytes | length_result |
|---|---:|---:|---|
| R1 | 3 | 3 | PASS |
| R2 | 1 | 2 | PASS |
| R3 | 2 | 3 | PASS |
| R4 | 1 | 4 | PASS |
| R5 | 2 | 8 | FAIL |
| R6 | 3 | 11 | FAIL |
| R7 | 0 | 0 | FAIL |
| R8 | NULL | NULL | UNKNOWN |

**Điểm quan trọng:** R5 và R6 **không vượt quá ba code point** nhưng vượt giới hạn byte. Nếu thay `octet_length` bằng `char_length`, ta sẽ bỏ lọt lỗi. R3 cho thấy một ký tự có dấu ở dạng phân rã có thể chiếm **hai code point**.

Hàm PostgreSQL trong ví dụ **không đo grapheme cluster**. Nếu nghiệp vụ cần số cụm grapheme, cần thư viện hoặc dịch vụ có thuật toán Unicode segmentation được phiên bản hóa; không suy đoán grapheme count từ `char_length`.

### 7.2. Tỷ lệ hợp lệ và độ phủ

Giữ nguyên ba CTE `samples`, `profile`, `checks` ở trên, thay SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE raw_value IS NULL) AS null_rows,
    COUNT(*) FILTER (WHERE raw_value = '') AS empty_rows,
    COUNT(*) FILTER (WHERE length_result = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE length_result = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE length_result = 'UNKNOWN') AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE length_result = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE length_result IN ('PASS', 'FAIL')),
            0
        ), 2
    ) AS length_pass_pct
FROM checks;
~~~

Kết quả: **total_rows = 8, null_rows = 1, empty_rows = 1, passed = 4, failed = 3, unknown = 1, length_pass_pct = 57,14**.

Đây là **tỷ lệ PASS trong các giá trị đủ điều kiện chấm độ dài**. Với trường bắt buộc, còn phải đo **completeness** (NULL, chuỗi rỗng và giá trị chỉ toàn khoảng trắng theo chính sách). Nếu muốn KPI “dòng vừa có giá trị vừa đạt độ dài”, định nghĩa lại rõ tử số/mẫu số thay vì đổi tên một cách mơ hồ.

**Cần cân nhắc kiểu cột:** PostgreSQL `varchar(n)`/ `character varying(n)` giới hạn theo **số ký tự**, không phải **số byte UTF-8** hay số grapheme. Kiểu `char(n)` còn liên quan đến padding khoảng trắng, có thể ảnh hưởng phép đo. Vì vậy không dùng khai báo `varchar(3)` như lời bảo đảm “tối đa ba byte”.

## 8. Thực hành Java 17: bốn phép đo trên cùng một chuỗi

Trong Java:

- `String.length()` trả về số **UTF-16 code unit**.
- `codePointCount(0, length())` trả về số **Unicode code point theo các cặp UTF-16**; với chuỗi chứa surrogate lỗi, cần phát hiện mã hóa không hợp lệ riêng.
- `Pattern.compile("\\X")` hỗ trợ khớp từng **extended grapheme cluster** theo dữ liệu Unicode/thuật toán của runtime Java.
- Dùng bộ mã hóa UTF-8 để đếm byte. Đối với đầu vào có UTF-16 không hợp lệ, nên cấu hình **báo lỗi** thay vì để encoder thay ký tự một cách âm thầm.

Mã Java 17 dưới đây dùng chính tám giá trị của ví dụ SQL. Lưu tệp nguồn UTF-8 và biên dịch với `javac -encoding UTF-8` nếu môi trường chưa dùng UTF-8 mặc định.

~~~java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class UnicodeLengthProfile {
    private static final Pattern GRAPHEME =
        Pattern.compile("\\X");

    record Row(String id, String value) {}
    enum Outcome { PASS, FAIL, UNKNOWN }

    static int graphemeCount(String text) {
        Matcher matcher = GRAPHEME.matcher(text);
        int count = 0;
        while (matcher.find()) {
            count++;
        }
        return count;
    }

    static int utf8ByteCount(String text)
            throws CharacterCodingException {
        // REPORT: không âm thầm thay surrogate lỗi bằng dấu ?.
        return StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text))
            .remaining();
    }

    static Outcome checkRawLength(String text)
            throws CharacterCodingException {
        if (text == null) return Outcome.UNKNOWN;
        int points = text.codePointCount(0, text.length());
        int bytes = utf8ByteCount(text);
        return points >= 1 && points <= 3 && bytes <= 4
            ? Outcome.PASS : Outcome.FAIL;
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        List<Row> rows = List.of(
            new Row("R1", "ABC"),
            new Row("R2", "é"),
            new Row("R3", "e\u0301"),
            new Row("R4", "😀"),
            new Row("R5", "🇻🇳"),
            new Row("R6", "👩‍💻"),
            new Row("R7", ""),
            new Row("R8", null)
        );

        for (Row row : rows) {
            String text = row.value();
            if (text == null) {
                System.out.println(row.id() + " value=NULL result=UNKNOWN");
                continue;
            }

            int utf16Units = text.length();
            int codePoints = text.codePointCount(0, text.length());
            int graphemes = graphemeCount(text);
            int utf8Bytes = utf8ByteCount(text);
            String nfc = Normalizer.normalize(
                text, Normalizer.Form.NFC);

            System.out.printf(Locale.ROOT,
                "%s utf16=%d points=%d graphemes=%d " +
                "utf8=%d nfc_points=%d result=%s%n",
                row.id(), utf16Units, codePoints, graphemes,
                utf8Bytes, nfc.codePointCount(0, nfc.length()),
                checkRawLength(text));
        }
    }
}
~~~

Kết quả mong đợi:

~~~text
R1 utf16=3 points=3 graphemes=3 utf8=3 nfc_points=3 result=PASS
R2 utf16=1 points=1 graphemes=1 utf8=2 nfc_points=1 result=PASS
R3 utf16=2 points=2 graphemes=1 utf8=3 nfc_points=1 result=PASS
R4 utf16=2 points=1 graphemes=1 utf8=4 nfc_points=1 result=PASS
R5 utf16=4 points=2 graphemes=1 utf8=8 nfc_points=2 result=FAIL
R6 utf16=5 points=3 graphemes=1 utf8=11 nfc_points=3 result=FAIL
R7 utf16=0 points=0 graphemes=0 utf8=0 nfc_points=0 result=FAIL
R8 value=NULL result=UNKNOWN
~~~

**Giải thích:** `R3` có **hai code point trước normalization** và **một code point sau NFC**. Chương trình vẫn **chấm trên giá trị thô** như hợp đồng ở mục 4. Nếu nghiệp vụ đổi sang kiểm tra **sau NFC**, cần tính **cả code point và byte của chuỗi NFC**, lưu phiên bản hợp đồng mới và có chính sách lưu giá trị tương ứng.

### 8.1. Tại sao không chỉ dùng getBytes?

Trong Java, `text.getBytes(StandardCharsets.UTF_8).length` trả số byte của dữ liệu sau encode, thường đủ dùng **khi biết chắc chuỗi UTF-16 hợp lệ**. Nhưng đối với surrogate không hợp lệ, các API encode mặc định có thể **thay thế dữ liệu lỗi**. Bộ `CharsetEncoder` trong ví dụ dùng `CodingErrorAction.REPORT` để tạo lỗi rõ ràng, giữ dữ liệu không hợp lệ khỏi pipeline thay vì chấm độ dài trên giá trị đã bị thay thế.

Một `CharacterCodingException` nên được phân loại là **lỗi biểu diễn/mã hóa** và chuyển sang luồng điều tra. Không gắn nó thành “quá dài” hoặc tự coi là PASS.

### 8.2. Vì sao cùng văn bản có thể cho kết quả khác giữa các runtime?

Nếu PostgreSQL đếm `char_length` nhưng Java dùng `String.length()`, hai hệ thống đang dùng **hai đơn vị khác nhau**. Nếu một bên normalize NFC và bên kia không, đầu vào cũng **không còn giống về biểu diễn**. Nếu một hệ thống đếm grapheme theo Unicode phiên bản khác, kết quả có thể lệch với các chuỗi emoji mới hoặc quy tắc phân đoạn mới.

Cách xử lý là định nghĩa **metric contract dùng chung**: input representation, normalization, Unicode segmentation version, đơn vị đo, encoding và các trường hợp ngoại lệ. Sau đó tạo **golden test cases** gồm tiếng Việt có dấu, emoji, combining marks, NULL và surrogate lỗi.

## 9. Chọn kiểm tra theo từng loại dữ liệu

| Loại trường | Đơn vị kiểm tra phù hợp | Điều kiện bổ sung |
|---|---|---|
| **Mã nghiệp vụ ASCII** | Độ dài code point hoặc byte khi contract khóa ASCII | Regex ký tự được phép; uniqueness trong phạm vi nghiệp vụ |
| **Tên người/tên hiển thị** | Có thể dùng grapheme cluster cho giới hạn người dùng, kèm byte cho giao thức | Chính sách Unicode, normalization, hỗ trợ đa ngôn ngữ; không tự ý cắt |
| **Nội dung tin nhắn** | Số byte theo giao thức hoặc đơn vị kỹ thuật cụ thể | Tính đúng **encoding thực tế**, phần đóng gói và overhead nếu giới hạn là payload tổng |
| **Tên tệp trong hệ thống lưu trữ** | Giới hạn byte theo API/FS đích nếu có | Ký tự cấm, normalization và path traversal cần kiểm tra riêng |
| **Mã tham chiếu bên ngoài** | Theo contract đối tác: có thể là byte, code point hoặc ASCII | Không đo bằng trực giác; kiểm tra phương thức encode/serialize |
| **Chuỗi chứa emoji ghép** | Grapheme cluster nếu giới hạn nhập liệu mang nghĩa “ký tự người dùng” | Code point và byte vẫn cần giới hạn riêng |
| **Dữ liệu raw byte từ nguồn** | Byte length trước decode, sau đó kiểm tra encoding | Không chạy parser chuỗi trên byte lỗi mà không lưu chứng cứ |

**Giới hạn payload khác giới hạn giá trị trường.** Một chuỗi giá trị có 4 byte UTF-8 có thể chiếm **nhiều hơn 4 byte trong JSON** vì dấu ngoặc kép, escape ký tự hoặc metadata. Nếu giao thức giới hạn **toàn bộ message**, phải đo **byte của payload đã serialize**, không chỉ byte của giá trị text chưa serialize.

## 10. Chất lượng dữ liệu: chiều nào thực sự được đo?

Một quy tắc độ dài thường đóng góp trực tiếp cho **tính hợp lệ (validity)**: giá trị có nằm trong giới hạn đã thỏa thuận không? Nhưng các chiều khác cần phép đo riêng:

| Chiều chất lượng | Vai trò của phép kiểm tra độ dài | Không được kết luận sai |
|---|---|---|
| **Đầy đủ (completeness)** | NULL/rỗng hoặc chuỗi chỉ toàn khoảng trắng có thể vi phạm trường bắt buộc | Không có NULL chưa chứng minh có đủ bản ghi/phân vùng |
| **Hợp lệ (validity)** | Độ dài code point/grapheme/byte đạt quy tắc đã định | Đúng độ dài chưa chứng minh đúng định dạng, miền hay ngữ nghĩa |
| **Chính xác (accuracy)** | Có thể phát hiện dấu hiệu đáng ngờ của giá trị bị cắt hoặc lệch encoding | Độ dài đúng không chứng minh mã khớp hồ sơ thực tế |
| **Nhất quán (consistency)** | So hai hệ thống có cùng normalization/encoding/cách đo không | Hai chuỗi khác byte có thể tương đương Unicode; cũng có trường hợp tương tự hình nhưng khác nghĩa |
| **Duy nhất (uniqueness)** | Normalization/casefold có thể ảnh hưởng khóa so khớp | Không tự gộp người dùng chỉ vì chuỗi normalized giống nhau |
| **Kịp thời (timeliness)** | Dữ liệu quá dài có thể bị reject và làm nạp chậm | Độ dài bản thân không đo được SLA hay độ trễ sự kiện |

Ví dụ, hai hệ thống đều chấp nhận tên **"é"**, nhưng một hệ thống lưu NFC, một hệ thống lưu NFD. Nếu so sánh byte trực tiếp, có thể xuất hiện cảnh báo consistency giả. Cần xác định **ngữ nghĩa so sánh** trước khi kết luận có lỗi.

## 11. Đưa quy tắc vào pipeline: kiểm tra ở đúng tầng

Quy trình gợi ý:

~~~mermaid
flowchart TD
    A["Nhận raw bytes + metadata nguồn"] --> B{"Giải mã đúng encoding?"}
    B -- "Không" --> X["Quarantine lỗi biểu diễn; lưu raw/evidence"]
    B -- "Có" --> C["Xác minh cấu trúc, trường và kiểu dữ liệu"]
    C --> D{"Trường áp dụng có giá trị?"}
    D -- "Không" --> M["Completess FAIL hoặc validity UNKNOWN theo contract"]
    D -- "Có" --> E["Normalization theo chính sách có phiên bản"]
    E --> F["Đo code point / grapheme / byte đúng đơn vị"]
    F --> G{"Đạt giới hạn và quy tắc nội dung?"}
    G -- "Không" --> Q["Lưu rule failure; cách ly hoặc yêu cầu sửa"]
    G -- "Có" --> H["Tiếp tục validity, accuracy, uniqueness, consistency"]
    X --> R["Metric results + reason_code + owner"]
    M --> R
    Q --> R
    H --> R
    R --> I["Giám sát theo nguồn, phiên bản, cửa sổ; backfill có kiểm soát"]
~~~

Cần lưu **raw_value hash hoặc tham chiếu an toàn**, độ dài theo từng đơn vị, `rule_id/version`, `normalization_form`, `encoding`, `event_at`, `evaluated_at`, kết quả PASS/FAIL/UNKNOWN và mã lỗi. Không ghi trực tiếp dữ liệu cá nhân nhạy cảm vào log kiểm tra khi không cần thiết.

Các mã lỗi có thể tách:

- **ENCODING_INVALID**: raw bytes không giải mã hợp lệ hoặc Java nhận UTF-16 lỗi.
- **VALUE_MISSING**: thiếu giá trị bắt buộc.
- **CODEPOINT_TOO_SHORT / CODEPOINT_TOO_LONG**: không đạt giới hạn code point.
- **GRAPHEME_TOO_LONG**: vượt giới hạn cụm người dùng được phép.
- **UTF8_BYTES_TOO_LONG**: vượt ngân sách byte theo encoding.
- **NORMALIZATION_POLICY_VIOLATION**: không đạt chính sách form đã định (nếu hợp đồng yêu cầu).

Việc tách mã lỗi giúp xác định trách nhiệm: **nguồn gửi encoding**, **lớp tích hợp chuẩn hóa**, **đội nghiệp vụ quy định giới hạn**, hay **hệ thống downstream áp ràng buộc byte**.

## 12. Chỉ số giám sát và ngưỡng

Một bộ chỉ số thực hành có thể bao gồm:

1. **UTF-8 byte-limit failure rate** = số giá trị hiện diện vi phạm byte limit / số giá trị hiện diện đủ điều kiện đo.
2. **Code-point-limit failure rate** = số giá trị hiện diện vi phạm min/max code point / số giá trị hiện diện đủ điều kiện đo.
3. **Missing-value rate** = số bản ghi bắt buộc thiếu giá trị / tổng bản ghi phải có giá trị.
4. **Normalization mismatch rate** = số chuỗi không đúng form quy định / số chuỗi có thể normalize và thuộc tập áp dụng.
5. **Encoding error count** = số sự kiện không thể decode hợp lệ, cần giữ raw bytes để điều tra.
6. **Length distribution** = P50/P95/P99 và max byte theo nguồn/phiên bản, để nhận diện thay đổi bất thường.

**Mẫu số quan trọng:** byte-limit failure rate không được tính trên những giá trị chưa giải mã được, còn lỗi encoding phải đo riêng ở tầng raw ingest. Với mẫu số bằng 0, hiển thị **N/A**, không tự đặt tỷ lệ lỗi bằng 0.

Các ngưỡng nên do **hợp đồng kỹ thuật và rủi ro nghiệp vụ** quyết định. Nếu API downstream chỉ nhận tối đa 64 byte UTF-8, đây là **giới hạn tuyệt đối**. Nếu P95 byte tăng bất thường qua nhiều ngày, có thể đặt **ngưỡng cảnh báo xu hướng** để phát hiện nguồn chuyển sang gửi ký tự đa byte. Không coi P95 của lịch sử là bằng chứng rằng mọi giá trị dài hơn đều sai.

Khi theo dõi xu hướng, lưu **time window, timezone, data snapshot, rule version và Unicode/runtime version**. Nếu một pipeline cập nhật JDK hoặc thay thư viện phân đoạn grapheme, kết quả có thể khác dù dữ liệu chưa đổi; cần ghi lại sự kiện thay đổi phiên bản.

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao sai? | Cách xử lý |
|---|---|---|
| `String.length() <= n` được hiểu là n ký tự hiển thị | Java đếm UTF-16 code unit | Chọn `codePointCount` hoặc grapheme theo nghiệp vụ |
| `char_length <= n` được hiểu là n byte | PostgreSQL `char_length` không đo byte | Dùng `octet_length` trên text UTF-8 nếu giới hạn là byte |
| “Một emoji luôn là một code point” | Cờ và emoji ZWJ dùng nhiều code point | Dùng ví dụ thực tế và grapheme segmentation |
| “Chữ có dấu luôn là một code point” | Dạng NFD có combining marks | Xác định normalization trước khi đếm |
| Kiểm tra độ dài trước khi decode | Không biết nội dung Unicode nào sẽ được lưu | Kiểm tra encoding rồi giải mã đúng |
| Cắt chuỗi theo byte hoặc UTF-16 unit | Có thể tạo chuỗi hỏng hoặc tách cụm ký tự | Cắt ở ranh giới hợp lệ hoặc từ chối nếu không được phép mất dữ liệu |
| Chuỗi chỉ toàn khoảng trắng được coi là có nội dung | Độ dài > 0 không chứng minh có giá trị hữu ích | Tách completeness/content rule khỏi length |
| Mặc định `varchar(n)` đảm bảo n byte | PostgreSQL đếm ký tự chứ không phải byte | Thêm rule byte/giới hạn lưu trữ tương ứng |
| Dùng `getBytes` rồi im lặng thay mã lỗi | Mất dấu vết lỗi biểu diễn | Encoder cấu hình REPORT cho chuỗi không hợp lệ |
| Kiểm tra trên raw nhưng lưu normalized | Kết quả đo không khớp dữ liệu thực lưu | Định nghĩa rõ điểm áp normalization, lưu phiên bản |
| Nhầm “không quá dài” với “chính xác” | Giá trị sai có thể vẫn vừa giới hạn | Đối chiếu nguồn tin cậy và quy tắc nghiệp vụ riêng |

## 14. Bài tập thực hành

Một API chấp nhận trường `display_tag` theo hợp đồng:

- Tối đa **2 grapheme cluster** để phù hợp giao diện.
- Tối đa **8 byte UTF-8** cho giá trị sau khi normalize **NFC**.
- `NULL` và chuỗi rỗng không được phép; API lưu giá trị **NFC**.
- Không tự cắt chuỗi; nếu vi phạm phải trả lỗi tương ứng.

Xét các đầu vào:

| Mã | Chuỗi đầu vào | Mô tả |
|---|---|---|
| A | `Hi` | Hai ký tự ASCII |
| B | `é` | U+00E9 |
| C | `e` + U+0301 | Chữ e và dấu sắc kết hợp |
| D | `😀😀` | Hai emoji riêng |
| E | `🇻🇳` | Một cờ Việt Nam |
| F | `👩‍💻` | Emoji ghép với ZWJ |
| G | `ABC` | Ba ký tự ASCII |
| H | `""` | Chuỗi rỗng |

**Câu hỏi**

1. Với A, B, C, D, E, F, G, H, hãy tính **grapheme count**; xác định giá trị nào vượt giới hạn 2 cụm.
2. Sau **NFC**, B và C có cùng chuỗi code point/byte không? Byte length của mỗi chuỗi là bao nhiêu?
3. E có bao nhiêu code point, UTF-16 code unit, grapheme cluster và byte UTF-8?
4. F có vượt giới hạn **8 byte** không? Có thể coi `String.length() == 5` là năm ký tự người dùng không?
5. D gồm hai emoji 😀. Hai emoji này có tổng số byte UTF-8 bao nhiêu? Có đạt đồng thời hai giới hạn không?
6. Vì sao không thể dùng `LEFT(display_tag, 2)` hoặc `substring(0, 2)` một cách máy móc để giữ “hai ký tự”?
7. Nếu ngày hôm nay tỷ lệ UTF-8 byte-limit FAIL tăng nhưng grapheme-limit vẫn ổn định, hãy nêu ít nhất ba giả thuyết cần kiểm tra trước khi kết luận có lỗi.

### Đáp án gợi ý

1. A = **2**, B = **1**, C = **1**, D = **2**, E = **1**, F = **1**, G = **3**, H = **0**. G vượt giới hạn grapheme; H vi phạm điều kiện không rỗng.
2. **Có**, sau NFC B và C cùng chuỗi **é** dựng sẵn, **1 code point, 2 byte UTF-8**. Trước NFC, C có **2 code point, 3 byte**.
3. E có **2 code point**, **4 UTF-16 code unit**, **1 grapheme cluster**, **8 byte UTF-8**.
4. F có **11 byte**, nên **FAIL** giới hạn 8 byte; Java `String.length() == 5` đếm UTF-16 code unit, không phải năm ký tự người dùng.
5. D có **8 byte UTF-8** (4 + 4), **2 grapheme**, nên **PASS** cả hai giới hạn.
6. Hai hàm đó dùng **đơn vị đo/cách cắt khác nhau**, có thể cắt giữa surrogate pair, code point hoặc dấu kết hợp. Cần quy tắc cắt theo grapheme và kiểm tra byte sau encode; theo hợp đồng bài này **không được tự cắt**.
7. Có thể do nguồn bắt đầu gửi nhiều emoji/chữ đa byte hơn; chính sách normalization thay đổi; thay bộ encoding/serializer; nguồn mới có locale khác; hoặc có dữ liệu bất thường/trường sai mapping. Cần xem tập áp dụng, lịch sử rule, cỡ mẫu và dữ liệu thô.

## 15. Ghi nhớ

- **Byte** đo dung lượng mã hóa, **UTF-16 code unit** đo đơn vị chuỗi Java, **code point** đo mã Unicode, còn **grapheme cluster** gần với ký tự người dùng cảm nhận.
- **Một cụm hiển thị có thể dùng nhiều code point**; **một code point có thể dùng nhiều byte**. Không hoán đổi các đơn vị này.
- Với PostgreSQL UTF-8, dùng **`char_length`** cho độ dài theo ký tự mã hóa và **`octet_length`** cho byte; Java dùng **`codePointCount`**, phân đoạn grapheme hoặc UTF-8 encoder theo đúng hợp đồng.
- **Normalization, NULL, khoảng trắng, encoding lỗi và giới hạn byte sau serialize** phải được quy định riêng.
- Chỉ số chất lượng cần lưu **tử số, mẫu số, thời điểm/cửa sổ, encoding, normalization và rule version**, không chỉ thông báo “too long”.

Trong **DATA_QUALITY**, kiểm tra độ dài đúng đơn vị là một phần của **tính hợp lệ**; nó chỉ đáng tin cậy khi phù hợp ngữ nghĩa dữ liệu và hệ thống sử dụng. Kết hợp kiểm tra biểu diễn Unicode, profiling, các quy tắc completeness, accuracy, consistency, uniqueness và timeliness, rồi lưu kết quả có chứng cứ bằng SQL/Java sẽ giúp giảm lỗi tích hợp và cải thiện chất lượng dữ liệu một cách có thể tái lập.
