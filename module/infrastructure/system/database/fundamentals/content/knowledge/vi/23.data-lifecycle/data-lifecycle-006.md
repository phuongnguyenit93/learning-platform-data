# Nhập và xuất dữ liệu: định dạng, bộ mã và chuyển đổi kiểu

Một nhà cung cấp gửi danh sách khách hàng dưới dạng CSV. File mở được trong bảng tính, nhưng tên tiếng Việt hiển thị thành ký tự lạ; cột số tiền dùng dấu phẩy thập phân; ngày tháng theo định dạng ngày/tháng/năm; một số ô để trống nhưng không rõ là chuỗi rỗng hay giá trị thiếu. Nếu nạp trực tiếp vào bảng nghiệp vụ, dữ liệu có thể sai kiểu, sai ngày, mất số 0 ở đầu mã khách hàng hoặc vi phạm ràng buộc.

**Nhập dữ liệu (data import)** và **xuất dữ liệu (data export)** là quá trình chuyển dữ liệu giữa cơ sở dữ liệu và các nguồn hoặc đích khác. Đây không chỉ là đọc hoặc ghi một file. Quy trình cần xác định định dạng, bộ mã ký tự, quy tắc biểu diễn giá trị, kiểu dữ liệu, cách xử lý lỗi và cách bảo đảm dữ liệu sau chuyển đổi vẫn giữ đúng ý nghĩa.

Một quy trình đáng tin cậy thường đi qua các bước: **xác định hợp đồng dữ liệu → đọc và giải mã → phân tích định dạng → nạp vùng staging → kiểm tra và chuyển đổi kiểu → áp dụng ràng buộc → đối soát → công bố kết quả**. Khi xuất, cần làm ngược lại có kiểm soát: chọn đúng phạm vi, chuyển kiểu sang định dạng trao đổi rõ ràng, mã hóa đúng và kiểm tra file đầu ra.

Bài thuộc chương **Vòng đời dữ liệu** của module **DATABASE_FUNDAMENTALS**. Các ví dụ sử dụng PostgreSQL, CSV, JSON và công cụ psql; nguyên tắc cũng áp dụng cho các hệ quản trị quan hệ, ứng dụng tích hợp và quy trình ETL/ELT.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt các định dạng trao đổi phổ biến như CSV, TSV, JSON, JSON Lines, XML và định dạng dump của database.
2. Giải thích vai trò của encoding, Unicode, UTF-8 và dấu BOM.
3. Xử lý đúng delimiter, quote, escape, header, NULL và chuỗi rỗng trong CSV.
4. Chuẩn hóa biểu diễn ngày giờ, múi giờ, số thập phân, boolean và mã định danh.
5. Phân biệt dữ liệu thô, dữ liệu đã chuẩn hóa và kiểu dữ liệu đích.
6. Dùng staging table để nhập dữ liệu, kiểm tra và cách ly bản ghi lỗi.
7. Sử dụng COPY và \copy trong PostgreSQL, hiểu khác biệt giữa đường dẫn phía server và phía client.
8. Chuyển đổi dữ liệu tường minh, tránh mất độ chính xác hoặc sai ngữ nghĩa.
9. Xuất CSV/JSON an toàn, kiểm soát phạm vi dữ liệu và bảo vệ thông tin nhạy cảm.
10. Đối soát số lượng, checksum, lỗi và khả năng chạy lại một quy trình import/export.

## 2. Quy trình tổng quát của import và export

### 2.1. Luồng nhập dữ liệu

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Xác định hợp đồng và định dạng"]
    B --> C["Giải mã ký tự và phân tích file"]
    C --> D["Staging: giữ dữ liệu thô"]
    D --> E["Kiểm tra và chuẩn hóa"]
    E --> F{"Bản ghi hợp lệ?"}
    F -->|Có| G["Chuyển kiểu và nạp bảng đích"]
    F -->|Không| H["Quarantine / báo lỗi"]
    G --> I["Đối soát số lượng và kết quả"]
    H --> I
    I --> J["Hoàn tất batch và lưu audit"]
```

Vùng staging giúp tách việc đọc file khỏi việc thay đổi dữ liệu nghiệp vụ. Nếu file có lỗi, có thể sửa hoặc nạp lại mà không làm hỏng bảng chính.

### 2.2. Luồng xuất dữ liệu

1. Xác định người nhận, mục đích và phạm vi dữ liệu được phép xuất.
2. Chọn cột và hàng cần thiết bằng truy vấn có điều kiện.
3. Chuẩn hóa kiểu dữ liệu và quy tắc biểu diễn.
4. Chọn định dạng và encoding.
5. Ghi file hoặc stream theo giới hạn tài nguyên.
6. Kiểm tra số hàng, kích thước, checksum và khả năng đọc lại.
7. Bảo vệ file, đặt thời hạn lưu giữ và thu hồi quyền tải khi hết hạn.

### 2.3. Hợp đồng dữ liệu (data contract)

Trước khi chuyển dữ liệu, hai bên cần thống nhất:

- Tên và thứ tự cột hoặc tên trường.
- Kiểu dữ liệu logic và định dạng biểu diễn.
- Encoding, delimiter, quote và escape nếu dùng CSV.
- Cách biểu diễn NULL, chuỗi rỗng và giá trị mặc định.
- Định dạng ngày giờ và múi giờ.
- Độ chính xác số, đơn vị đo và quy tắc làm tròn.
- Quy tắc khóa, tính duy nhất và tham chiếu.
- Cách xử lý hàng lỗi, hàng trùng và bản ghi đã tồn tại.
- Phiên bản schema và cách tương thích khi thêm hoặc bỏ trường.

Không nên dựa vào việc file “nhìn có vẻ đúng” để suy ra hợp đồng dữ liệu.

## 3. Các định dạng dữ liệu phổ biến

| Định dạng | Đặc điểm | Trường hợp phù hợp | Điểm cần chú ý |
|---|---|---|---|
| CSV | Dạng văn bản, hàng và cột phân tách | Trao đổi bảng, import/export đơn giản | Quote, delimiter, NULL, encoding và dấu xuống dòng |
| TSV | Tương tự CSV, dùng tab | Dữ liệu bảng có nhiều dấu phẩy | Tab/newline trong giá trị vẫn cần quy tắc escape |
| JSON | Đối tượng và mảng có cấu trúc | API, trao đổi dữ liệu lồng nhau | Kiểu số, NULL, schema và kích thước tài liệu |
| JSON Lines / NDJSON | Mỗi dòng là một JSON object | Stream, log, batch lớn | Mỗi dòng phải là JSON hợp lệ độc lập |
| XML | Cấu trúc thẻ và thuộc tính | Tích hợp hệ thống cũ, chuẩn nghiệp vụ | Namespace, schema, entity và kích thước |
| SQL dump | Lệnh tạo cấu trúc và/hoặc dữ liệu | Backup, chuyển database | Phụ thuộc hệ quản trị và phiên bản |
| Parquet | Định dạng cột, có schema và nén | Analytics, data lake, xử lý batch | Cần công cụ hỗ trợ; không phải file văn bản thông thường |
| Binary/custom format | Biểu diễn nhị phân riêng | Backup hoặc tích hợp chuyên biệt | Khó đọc thủ công, phụ thuộc công cụ/phiên bản |

### 3.1. CSV

CSV phổ biến vì dễ tạo và được hỗ trợ bởi bảng tính, ngôn ngữ lập trình và database. Tuy nhiên, CSV không phải một định dạng có một quy tắc duy nhất trong mọi công cụ.

Một dòng CSV có thể chứa:

```csv
customer_id,email,credit_limit,created_at
501,an@example.com,500000.00,2026-12-15T09:30:00+07:00
502,"binh,nguyen@example.com",125000.50,2026-12-15T10:00:00+07:00
```

Dấu phẩy trong email minh họa cần được đặt trong dấu quote. Các trường có delimiter, dấu quote hoặc newline thường cần quoting/escaping theo dialect.

### 3.2. JSON

JSON hỗ trợ object, array, string, number, boolean và null. Nó phù hợp với cấu trúc lồng nhau:

```json
{
  "customer_id": 501,
  "email": "an@example.com",
  "credit_limit": 500000.00,
  "active": true,
  "tags": ["retail", "priority"]
}
```

JSON giữ cấu trúc tốt hơn CSV nhưng không tự định nghĩa đầy đủ schema nghiệp vụ. Cần quy định trường bắt buộc, kiểu, đơn vị, timezone và cách xử lý trường chưa biết.

### 3.3. JSON Lines

JSON Lines lưu mỗi object trên một dòng riêng:

```json
{"customer_id":501,"email":"an@example.com","active":true}
{"customer_id":502,"email":"binh@example.com","active":false}
```

Định dạng này thuận tiện cho streaming và xử lý theo dòng. Nếu một dòng lỗi, pipeline có thể xác định dòng nguồn và cách ly bản ghi đó. Giá trị string trong JSON phải escape newline thành chuỗi \n, không được tùy tiện xuống dòng giữa một object.

### 3.4. SQL dump và Parquet

SQL dump thường chứa schema, lệnh tạo đối tượng và dữ liệu theo định dạng của công cụ. Nó phù hợp cho backup/restore hoặc chuyển database cùng hệ sinh thái. Với PostgreSQL, pg_dump có thể tạo plain SQL hoặc custom archive; pg_restore đọc custom archive.

Parquet lưu dữ liệu theo cột, hỗ trợ nén và schema, thường phù hợp cho phân tích dữ liệu lớn. Để nhập Parquet vào PostgreSQL, thường cần công cụ ETL hoặc thư viện chuyển đổi; không nên giả định COPY có thể đọc trực tiếp mọi định dạng Parquet.

## 4. CSV: delimiter, quote, escape và header

### 4.1. Delimiter

Delimiter phân tách các trường. Dấu phẩy phổ biến nhưng một số hệ thống dùng dấu chấm phẩy vì dấu phẩy được dùng làm dấu thập phân theo locale.

Ví dụ:

```csv
customer_id;amount;currency
501;1250,50;VND
```

File này có thể hợp lệ theo hợp đồng riêng, nhưng không thể tự động xem dấu phẩy là delimiter nếu file thực tế dùng dấu chấm phẩy.

### 4.2. Quote và escape

Một giá trị có thể chứa delimiter, dấu quote hoặc newline. CSV cần quy tắc quote và escape rõ ràng.

Ví dụ:

```csv
customer_id,description
501,"Sản phẩm ""cao cấp"", màu xanh"
502,"Dòng thứ nhất
Dòng thứ hai"
```

Ở đây dấu quote bên trong được nhân đôi. Một parser CSV đúng phải hiểu newline nằm trong trường được quote là một phần của giá trị, không phải lúc nào cũng là kết thúc hàng.

Không nên dùng split(',') hoặc tách chuỗi thủ công để đọc CSV. Hãy dùng parser CSV tuân thủ dialect.

### 4.3. Header và thứ tự cột

Header giúp nhận diện tên cột nhưng không bảo đảm dữ liệu đúng schema. Cần xác minh:

- Header có đủ cột bắt buộc không?
- Có cột lạ hoặc cột bị trùng tên không?
- Thứ tự cột có khớp hợp đồng không?
- Có tên cột viết hoa/thường hoặc dấu cách khác nhau không?
- File có dòng header hay không?

Với import, nên chỉ định danh sách cột rõ ràng thay vì phụ thuộc vào thứ tự toàn bộ cột của bảng đích.

### 4.4. NULL và chuỗi rỗng

Đây là một nguồn lỗi phổ biến. Trong SQL:

- NULL biểu thị không có giá trị/giá trị chưa biết theo ngữ nghĩa SQL.
- '' là chuỗi rỗng, một giá trị text hợp lệ.
- ' ' là chuỗi chứa một dấu cách.
- '0' là chuỗi ký tự số 0, có thể chuyển thành số 0 nếu kiểu đích phù hợp.

CSV không có một quy tắc phổ quát cho NULL. Hãy thống nhất marker, ví dụ \N, và cách phân biệt với chuỗi rỗng. PostgreSQL CSV mode mặc định phân biệt trường NULL chưa quote với chuỗi rỗng được quote; có thể cấu hình marker NULL riêng để hợp đồng rõ ràng hơn.

Ví dụ file theo hợp đồng dùng \N làm NULL:

```csv
customer_id,email,phone
501,an@example.com,\N
502,"",0900000000
```

Trong ví dụ, \N chưa quote là NULL theo cấu hình tương ứng; "" là chuỗi rỗng. Các công cụ khác có thể xử lý khác, nên phải kiểm thử cả hai trường hợp.

### 4.5. CSV không tự bảo toàn kiểu dữ liệu

Trong CSV, 00125 có thể bị phần mềm bảng tính diễn giải thành số 125 và mất số 0 đầu. Chuỗi ngày có thể bị đổi định dạng theo locale. Số thập phân có thể bị hiểu sai dấu phẩy/dấu chấm.

Các mã như mã bưu chính, số tài khoản, mã nhân viên hoặc mã sản phẩm thường là **text**, dù chỉ chứa chữ số. Không chuyển chúng sang kiểu số nếu số 0 đầu hoặc định dạng là một phần của định danh.

## 5. Encoding, Unicode và UTF-8

Encoding quy định cách biểu diễn ký tự thành byte. Nếu bên xuất và bên nhập dùng encoding khác nhau mà không chuyển đổi đúng, tiếng Việt có thể bị lỗi hiển thị.

### 5.1. UTF-8

UTF-8 là lựa chọn phổ biến cho trao đổi dữ liệu hiện đại vì hỗ trợ Unicode và tương thích rộng. Nên quy định encoding rõ ràng trong hợp đồng, ví dụ:

```text
Encoding: UTF-8
Delimiter: comma
Quote: double quote
Line ending: LF
Header: present
```

Không nên đoán encoding chỉ từ phần mở rộng .csv.

### 5.2. Dấu BOM

Một số công cụ Windows tạo CSV UTF-8 kèm BOM (Byte Order Mark) ở đầu file. BOM có thể giúp một số ứng dụng nhận diện UTF-8, nhưng cũng có thể khiến tên cột đầu tiên bị đọc thành chuỗi có ký tự BOM nếu parser không xử lý.

Khi import, cần kiểm tra header đầu tiên. Khi export, thống nhất có BOM hay không theo khả năng công cụ nhận file.

### 5.3. Mojibake và chuyển đổi sai encoding

Mojibake là hiện tượng ký tự bị giải mã bằng encoding không đúng. Ví dụ byte UTF-8 của chữ tiếng Việt bị đọc như Windows-1252 hoặc encoding khác.

Cách xử lý đúng là xác định encoding gốc và giải mã đúng từ byte. Đổi font hoặc thay thế ký tự sau khi đã giải mã sai không khôi phục được dữ liệu ban đầu.

### 5.4. Unicode normalization

Một ký tự nhìn giống nhau có thể được biểu diễn bằng một code point dựng sẵn hoặc một ký tự gốc kết hợp dấu. Hai chuỗi có thể trông giống nhau nhưng khác chuỗi byte/code point.

Khi dữ liệu đến từ nhiều nguồn, cần xác định có chuẩn hóa Unicode (ví dụ NFC) ở tầng ứng dụng hay không. Không tự ý chuẩn hóa các trường mà quy tắc nghiệp vụ yêu cầu giữ nguyên biểu diễn nguồn. Collation và quy tắc so sánh của database cũng ảnh hưởng đến tìm kiếm và tính duy nhất.

### 5.5. Encoding trong PostgreSQL

Có thể xem encoding:

```sql
SHOW server_encoding;
SHOW client_encoding;
```

Thiết lập encoding client cho session:

```sql
SET client_encoding = 'UTF8';
```

Khi dùng COPY, tùy chọn ENCODING có thể chỉ định encoding của file. PostgreSQL chuyển đổi giữa encoding file và encoding database nếu chuyển đổi được hỗ trợ. Nếu byte đầu vào không hợp lệ, import có thể thất bại.

## 6. Chuẩn hóa ngày giờ, số và boolean

Đừng phụ thuộc vào locale của máy chạy import. Dữ liệu trao đổi nên có biểu diễn nhất quán.

### 6.1. Ngày

Nên ưu tiên định dạng ISO 8601 cho ngày, ví dụ 2026-12-15. Tránh chuỗi mơ hồ như 03/04/2026, vì có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy quy ước.

### 6.2. Thời điểm và múi giờ

Phân biệt:

- date: ngày lịch, không có giờ.
- timestamp without time zone: ngày và giờ không gắn múi giờ.
- timestamp with time zone (timestamptz): một thời điểm được chuẩn hóa theo quy tắc múi giờ của PostgreSQL; khi hiển thị sẽ phụ thuộc TimeZone của session.

Đối với thời điểm thực tế, nên trao đổi ISO 8601 có offset hoặc UTC, ví dụ:

```text
2026-12-15T09:30:00+07:00
2026-12-15T02:30:00Z
```

Hai chuỗi trên biểu diễn cùng một thời điểm. Nếu nguồn gửi timestamp không có offset, cần quy định múi giờ nguồn trước khi chuyển sang timestamptz. Không tự giả định mọi dữ liệu không có offset đều là UTC.

### 6.3. Số thập phân

Nên dùng dấu chấm làm dấu thập phân trong dữ liệu trao đổi máy-máy, ví dụ 1250.50. Tránh dùng dấu phân cách hàng nghìn nếu chưa thống nhất.

Với tiền tệ hoặc số cần độ chính xác thập phân, dùng NUMERIC/DECIMAL thay vì floating point. Kiểm tra precision, scale, đơn vị tiền và quy tắc làm tròn. Không được tự động chuyển VND sang đơn vị nghìn hoặc nhân/chia 100 chỉ vì file nguồn hiển thị khác.

### 6.4. Boolean

Chọn một tập giá trị chuẩn, ví dụ true/false. Nguồn có thể dùng Y/N, 1/0, yes/no hoặc Đúng/Sai; cần ánh xạ tường minh. Không coi mọi giá trị khác true là false, vì chuỗi sai hoặc thiếu có thể bị che giấu.

### 6.5. Mã định danh và số có số 0 đầu

Các trường như mã bưu chính, số điện thoại, mã nhân viên, số tài khoản và mã sản phẩm thường là định danh. Lưu bằng text nếu định dạng là một phần của giá trị. Không ép 001234 thành integer rồi mong khôi phục được số 0 đầu.

## 7. Chuyển đổi kiểu dữ liệu có kiểm soát

Chuyển đổi kiểu (type conversion/casting) là thay đổi biểu diễn hoặc kiểu lưu trữ của giá trị. Chuyển đổi có thể thất bại, mất độ chính xác hoặc làm thay đổi ý nghĩa.

### 7.1. Chuyển đổi tường minh

Trong PostgreSQL có thể dùng CAST(value AS type) hoặc cú pháp value::type.

```sql
SELECT
    '501'::BIGINT AS customer_id,
    '1250.50'::NUMERIC(12, 2) AS amount,
    '2026-12-15T09:30:00+07:00'::TIMESTAMPTZ AS occurred_at,
    'true'::BOOLEAN AS is_active;
```

Chuyển đổi tường minh giúp thể hiện ý định và dễ kiểm tra hơn so với để hệ quản trị tự suy đoán kiểu.

### 7.2. NULLIF và COALESCE

NULLIF(a, b) trả về NULL nếu hai giá trị bằng nhau. Nó hữu ích khi file dùng chuỗi rỗng cho trường thiếu:

```sql
SELECT NULLIF('', '')::NUMERIC;
```

COALESCE(a, b, ...) trả về giá trị khác NULL đầu tiên. Có thể dùng để đặt giá trị mặc định khi nghiệp vụ cho phép:

```sql
SELECT COALESCE(NULLIF(trim(status_text), ''), 'PENDING');
```

Không dùng COALESCE để che dữ liệu thiếu nếu trường đó bắt buộc phải có. Giá trị mặc định phải xuất phát từ quy tắc nghiệp vụ.

### 7.3. Kiểm tra trước khi ép kiểu

Nếu một dòng có amount_text = '12,50 VND', ép trực tiếp sang NUMERIC sẽ thất bại. Nếu tự thay dấu phẩy thành dấu chấm mà không hiểu locale, có thể biến 1,250 thành 1.250 hoặc 1250 sai ý nghĩa.

Quy trình an toàn:

1. Xác định locale/format nguồn.
2. Kiểm tra chuỗi có khớp quy tắc không.
3. Chuẩn hóa dấu thập phân và ký hiệu theo hợp đồng.
4. Kiểm tra giới hạn, precision, scale và đơn vị.
5. Chuyển sang kiểu đích.
6. Cách ly bản ghi không hợp lệ để xử lý.

### 7.4. Tránh mất độ chính xác

Ví dụ cột đích là NUMERIC(10,2), nhưng nguồn có nhiều hơn hai chữ số thập phân. PostgreSQL có thể làm tròn khi lưu vào scale đích. Nếu nghiệp vụ không cho phép làm tròn, cần kiểm tra và từ chối giá trị vượt scale thay vì để việc chuyển kiểu quyết định âm thầm.

Tương tự, ép một số lớn sang INTEGER có thể overflow. Chuyển text dài sang VARCHAR(n) có thể lỗi hoặc bị xử lý khác tùy biểu thức và hệ quản trị. Hãy xác định rõ chính sách từ chối, làm tròn hay cắt ngắn.

### 7.5. Chuyển đổi kiểu ngày giờ

Nếu chuỗi nguồn là ISO 8601 có offset, có thể cast sang timestamptz. Nếu nguồn dùng định dạng riêng như 15/12/2026 09:30, cần parse bằng format mask và timezone đã thống nhất. Không dựa vào DateStyle hoặc TimeZone mặc định của một session không được kiểm soát.

## 8. Staging table: vùng tiếp nhận dữ liệu thô

Staging table là vùng lưu tạm dữ liệu từ nguồn trước khi nạp vào bảng nghiệp vụ. Nó giúp tách lỗi định dạng khỏi lỗi nghiệp vụ.

### 8.1. Thiết kế bảng staging

Ví dụ file nguồn chứa mã khách, email, hạn mức và ngày tạo:

```sql
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE staging.customer_import_raw (
    import_batch_id UUID NOT NULL,
    source_row_no BIGINT NOT NULL,
    customer_code_text TEXT,
    email_text TEXT,
    credit_limit_text TEXT,
    created_at_text TEXT,
    raw_payload JSONB,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

Các cột đầu vào được giữ dưới dạng text để không làm cả batch thất bại ngay khi gặp một giá trị không parse được. import_batch_id giúp nhóm các hàng của cùng một lần nhập; source_row_no giúp tìm lại dòng nguồn.

Trong thực tế, có thể lưu thêm tên file, checksum file, nguồn gửi, phiên bản schema, người khởi chạy và trạng thái batch trong bảng quản lý import riêng.

### 8.2. Vì sao không import trực tiếp vào bảng chính?

Nếu import thẳng vào bảng nghiệp vụ:

- Một giá trị sai kiểu có thể làm hỏng cả lệnh COPY.
- Dữ liệu thiếu có thể vi phạm NOT NULL.
- Mã trùng có thể vi phạm UNIQUE.
- Tham chiếu chưa tồn tại có thể vi phạm FOREIGN KEY.
- Khó giữ lại giá trị nguồn để điều tra.
- Khó tách lỗi cú pháp khỏi lỗi nghiệp vụ.

Staging giúp kiểm tra và chuyển đổi trước khi công bố dữ liệu.

### 8.3. Kiểm tra dữ liệu trong staging

Ví dụ tìm hàng thiếu mã khách:

```sql
SELECT import_batch_id, source_row_no, customer_code_text
FROM staging.customer_import_raw
WHERE NULLIF(trim(customer_code_text), '') IS NULL;
```

Tìm giá trị hạn mức có ký tự không hợp lệ theo hợp đồng số dùng dấu chấm và tối đa hai chữ số thập phân:

```sql
SELECT import_batch_id, source_row_no, credit_limit_text
FROM staging.customer_import_raw
WHERE credit_limit_text IS NOT NULL
  AND trim(credit_limit_text) !~ '^[0-9]+([.][0-9]{1,2})?$';
```

Regex là một bước kiểm tra hình dạng chuỗi; vẫn cần kiểm tra miền giá trị, precision, scale và các quy tắc nghiệp vụ.

### 8.4. Chuyển đổi và nạp bảng đích

Sau khi đã xác minh dữ liệu, có thể chuyển kiểu tường minh:

```sql
INSERT INTO public.customers (
    customer_code,
    email,
    credit_limit,
    created_at
)
SELECT
    trim(customer_code_text),
    NULLIF(trim(email_text), ''),
    NULLIF(trim(credit_limit_text), '')::NUMERIC(12, 2),
    NULLIF(trim(created_at_text), '')::TIMESTAMPTZ
FROM staging.customer_import_raw
WHERE import_batch_id = '00000000-0000-0000-0000-000000000501';
```

Ví dụ trên giả định batch đã qua bước validation và mọi giá trị không rỗng đều có thể cast. Không chạy đoạn chuyển đổi trực tiếp trước khi xác minh dữ liệu; một giá trị lỗi vẫn có thể làm statement thất bại.

### 8.5. Cách ly bản ghi lỗi

Nên có một nơi lưu:

- Batch ID và số dòng nguồn.
- Giá trị gốc hoặc payload đã được bảo vệ.
- Mã lỗi và mô tả lỗi.
- Thời điểm phát hiện.
- Trạng thái đã xử lý hay chưa.

Không nên chỉ lưu thông báo “invalid row” mà bỏ mất khả năng truy về nguồn. Cũng không nên sao chép dữ liệu nhạy cảm vào bảng lỗi nếu không cần thiết.

## 9. Import CSV vào PostgreSQL bằng COPY và \copy

PostgreSQL hỗ trợ COPY để chuyển dữ liệu hàng loạt hiệu quả.

### 9.1. COPY đọc file từ phía database server

Ví dụ:

```sql
COPY staging.customer_import_raw (
    import_batch_id,
    source_row_no,
    customer_code_text,
    email_text,
    credit_limit_text,
    created_at_text
)
FROM '/srv/import/customers.csv'
WITH (
    FORMAT CSV,
    HEADER TRUE,
    DELIMITER ',',
    QUOTE '"',
    ESCAPE '"',
    NULL '\N',
    ENCODING 'UTF8'
);
```

Lệnh này yêu cầu PostgreSQL server đọc file ở đường dẫn trên **máy chủ database**. File phải tồn tại và tiến trình PostgreSQL phải có quyền đọc. Người chạy lệnh cần quyền phù hợp, chẳng hạn quyền đọc file phía server hoặc role đặc biệt theo phiên bản/cấu hình.

File dùng cho ví dụ này có đủ sáu cột, bao gồm cả import_batch_id và source_row_no. Nếu file nguồn chỉ có bốn cột nghiệp vụ, hãy nạp vào bảng raw có đúng bốn cột rồi bổ sung batch ID và số dòng nguồn ở bước tiếp theo.

Không dùng đường dẫn trên máy laptop của người dùng trong COPY FROM rồi kỳ vọng database server tự đọc được.

### 9.2. \copy đọc file từ phía psql client

Trong công cụ dòng lệnh psql, có thể dùng:

```text
\copy staging.customer_import_raw (import_batch_id, source_row_no, customer_code_text, email_text, credit_limit_text, created_at_text) FROM 'C:/data/customers.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',', NULL '\N', ENCODING 'UTF8')
```

\copy là meta-command của psql, không phải câu SQL gửi nguyên văn tới server. psql đọc file từ máy đang chạy client rồi truyền dữ liệu qua kết nối. Người dùng cần quyền đọc file phía client và quyền ghi bảng ở database.

Lưu ý: ví dụ bảng staging có import_batch_id và source_row_no; pipeline thực tế phải cung cấp hai giá trị này hoặc nạp file vào bảng raw riêng có cấu trúc khớp rồi bổ sung metadata batch ở bước sau. Không dùng nguyên lệnh minh họa nếu CSV không chứa các cột đó.

### 9.3. COPY FROM STDIN và driver

Nhiều driver PostgreSQL hỗ trợ giao thức COPY để ứng dụng gửi dữ liệu trực tiếp qua kết nối mà không cần file trên server. Cách này phù hợp với pipeline backend, nhưng cần quản lý transaction, lỗi, cancellation và batch size.

### 9.4. Xử lý lỗi khi COPY

Mặc định, nếu một dòng không thể parse hoặc không thể chuyển vào kiểu cột đích, câu COPY có thể thất bại. Nếu import vào staging toàn text, giảm được một phần lỗi kiểu; lỗi CSV như quote không đóng hoặc số cột không khớp vẫn có thể làm COPY thất bại.

Đừng giả định mọi phiên bản PostgreSQL có cùng tùy chọn bỏ qua lỗi. Hãy kiểm tra tài liệu phiên bản cụ thể. Một cách phổ biến là dùng parser ở tầng ETL để kiểm tra từng dòng, hoặc chia file thành batch, nạp vào staging rồi kiểm tra/cách ly.

## 10. Nhập JSON vào PostgreSQL

JSON thích hợp khi dữ liệu có cấu trúc lồng nhau hoặc trường tùy chọn. PostgreSQL có kiểu json và jsonb; jsonb lưu dạng phân tích phù hợp cho truy vấn, nhưng không giữ nguyên định dạng văn bản ban đầu.

### 10.1. Chuyển mảng JSON thành bản ghi

Ví dụ payload:

```json
[
  {
    "customer_code": "C-501",
    "email": "an@example.com",
    "credit_limit": "500000.00",
    "active": true
  },
  {
    "customer_code": "C-502",
    "email": "binh@example.com",
    "credit_limit": "125000.50",
    "active": false
  }
]
```

Có thể chuyển các object thành hàng có kiểu khai báo:

```sql
SELECT *
FROM jsonb_to_recordset(
$json$
[
  {
    "customer_code": "C-501",
    "email": "an@example.com",
    "credit_limit": "500000.00",
    "active": true
  },
  {
    "customer_code": "C-502",
    "email": "binh@example.com",
    "credit_limit": "125000.50",
    "active": false
  }
]
$json$::jsonb
) AS x(
    customer_code TEXT,
    email TEXT,
    credit_limit NUMERIC(12, 2),
    active BOOLEAN
);
```

jsonb_to_recordset biến một JSON array các object thành tập hàng theo kiểu được khai báo. Nếu trường thiếu, không đúng kiểu hoặc giá trị không chuyển được, cần có chính sách xử lý lỗi. Với dữ liệu ngoài chưa tin cậy, nên xác thực schema và kiểu trước khi nạp bảng chính.

### 10.2. Trường thiếu, null và mặc định

Trong JSON, cần phân biệt:

- Trường không xuất hiện.
- Trường xuất hiện với giá trị null.
- Trường xuất hiện với chuỗi rỗng "".
- Trường xuất hiện với số 0 hoặc boolean false.

Các trường hợp này có thể có ý nghĩa nghiệp vụ khác nhau. Không tự động đổi tất cả thành NULL hoặc giá trị mặc định.

### 10.3. JSON và số chính xác

Nếu JSON chứa số tiền, cần thống nhất cách biểu diễn và kiểu đích. JSON number không mang precision/scale như NUMERIC(12,2) trong database. Một số client JavaScript dùng số floating point nhị phân và có thể biểu diễn không chính xác mọi số thập phân. Với tiền tệ hoặc số rất lớn, có thể trao đổi dưới dạng chuỗi thập phân theo hợp đồng rồi parse sang NUMERIC ở server.

## 11. Xuất dữ liệu từ PostgreSQL

### 11.1. Xuất CSV bằng COPY

Ví dụ xuất danh sách khách hàng:

```sql
COPY (
    SELECT customer_code, email, credit_limit, created_at
    FROM public.customers
    WHERE account_status = 'ACTIVE'
    ORDER BY customer_code
)
TO STDOUT
WITH (
    FORMAT CSV,
    HEADER TRUE,
    ENCODING 'UTF8'
);
```

TO STDOUT gửi dữ liệu qua kết nối client. Trong psql, có thể lưu vào file phía client bằng:

```text
\copy (SELECT customer_code, email, credit_limit, created_at FROM public.customers WHERE account_status = 'ACTIVE' ORDER BY customer_code) TO 'C:/exports/active_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

Nếu dùng COPY ... TO '/path/file', file được tạo trên máy chủ database và cần quyền ghi file phía server. Hãy phân biệt hai vị trí này trước khi chạy.

### 11.2. Xuất JSON

Có thể tạo JSON bằng các hàm dựng JSON:

```sql
SELECT jsonb_agg(
    jsonb_build_object(
        'customer_code', customer_code,
        'email', email,
        'credit_limit', credit_limit,
        'created_at', created_at
    )
    ORDER BY customer_code
)
FROM public.customers
WHERE account_status = 'ACTIVE';
```

Cách này tiện cho tập kết quả vừa phải. Nếu tổng hợp hàng triệu object thành một JSON array lớn trong một giá trị, bộ nhớ và kích thước response có thể tăng cao. Với dữ liệu lớn, cân nhắc JSON Lines hoặc stream theo batch.

### 11.3. Xuất JSON Lines

Một hàng cho mỗi JSON object:

```sql
SELECT jsonb_build_object(
    'customer_code', customer_code,
    'email', email,
    'credit_limit', credit_limit,
    'created_at', created_at
)::TEXT
FROM public.customers
WHERE account_status = 'ACTIVE'
ORDER BY customer_code;
```

Ứng dụng hoặc ETL có thể ghi mỗi object thành một dòng. Cần xử lý encoding, newline và lỗi ghi file đúng cách.

### 11.4. Xuất chỉ các trường được phép

Không dùng SELECT * cho export. Hãy chọn cột theo mục đích và người nhận. Dữ liệu nhạy cảm như email, số điện thoại, thông tin thanh toán hoặc định danh cá nhân cần có quyền và mục đích hợp lệ.

Export là một đường đưa dữ liệu ra khỏi vùng kiểm soát của database. Cần ghi nhận ai xuất, khi nào, phạm vi, số lượng và nơi nhận nếu yêu cầu kiểm toán.

## 12. CSV injection và an toàn file xuất

Khi người dùng mở CSV bằng bảng tính, một ô bắt đầu bằng ký tự như =, +, - hoặc @ có thể bị diễn giải thành công thức tùy ứng dụng. Nếu dữ liệu do người dùng nhập được xuất nguyên dạng, file có thể gây thực thi công thức hoặc liên kết ngoài khi mở.

### 12.1. Ví dụ dữ liệu rủi ro

Một khách hàng đặt tên hiển thị:

```text
=HYPERLINK("https://example.invalid","Mở tài liệu")
```

Nếu xuất trực tiếp vào CSV rồi mở bằng spreadsheet, một số ứng dụng có thể coi giá trị là công thức.

### 12.2. Cách giảm rủi ro

- Phân biệt export để máy đọc với export để người dùng mở bằng spreadsheet.
- Với export spreadsheet, áp dụng quy tắc neutralize cho ô text không tin cậy theo công cụ nhận.
- Có thể prefix apostrophe cho các giá trị bắt đầu bằng ký tự nguy hiểm, nhưng cần kiểm thử vì cách này thay đổi biểu diễn và không đồng nhất giữa các spreadsheet.
- Quote CSV đúng chuẩn vẫn cần thiết nhưng **không tự ngăn formula injection**.
- Không áp dụng biến đổi này lên giá trị số/ngày đã được xác thực mà không cần thiết.
- Ghi rõ trong hợp đồng nếu file đã được làm an toàn cho spreadsheet và không còn là bản dữ liệu nguyên gốc.

## 13. SQL dump, backup và trao đổi dữ liệu

SQL dump thường được dùng để sao lưu hoặc chuyển database. Nó khác với file CSV/JSON dùng để trao đổi một tập dữ liệu.

### 13.1. pg_dump

PostgreSQL cung cấp pg_dump để xuất database:

```text
pg_dump -Fc -f database_backup.dump source_db
```

Tùy chọn -Fc tạo custom archive, có thể khôi phục chọn lọc bằng pg_restore. File dump có thể chứa schema, dữ liệu và các đối tượng tùy lựa chọn; không mặc định chỉ là bảng dữ liệu.

### 13.2. pg_restore

Khôi phục custom archive:

```text
pg_restore -d target_db database_backup.dump
```

Cần kiểm tra phiên bản PostgreSQL, extension, role, quyền, encoding, collation và các đối tượng phụ thuộc. Một dump không tự mang mọi cấu hình vận hành bên ngoài database.

### 13.3. Không dùng CSV làm backup duy nhất

CSV thường không bảo toàn đầy đủ:

- Schema, constraint, index và trigger.
- Sequence state và identity.
- View, function, procedure và quyền.
- Kiểu dữ liệu phức tạp.
- Quan hệ và thứ tự phục hồi.
- Một số metadata và đặc tính của database.

CSV phù hợp trao đổi bảng dữ liệu theo hợp đồng. Backup/restore cần công cụ và quy trình backup chuyên dụng, cùng kiểm thử phục hồi.

## 14. Kiểm soát lỗi, tính nguyên tử và chạy lại import

Một pipeline nhập dữ liệu cần trả lời: nếu lỗi ở dòng 90.000 thì 89.999 dòng trước đó có được giữ không? Nếu chạy lại file, dữ liệu có bị nhân đôi không?

### 14.1. Transaction

Có thể thực hiện nạp và chuyển đổi trong transaction để đảm bảo các bước liên quan cùng commit hoặc rollback. Tuy nhiên, batch rất lớn có thể giữ lock và transaction lâu. Cần cân bằng tính nguyên tử với kích thước batch.

### 14.2. Batch import

Chia file thành batch giúp:

- Giới hạn bộ nhớ và thời gian xử lý.
- Dễ retry một phần.
- Dễ xác định dòng lỗi.
- Giảm thời gian transaction.
- Theo dõi tiến độ.

Nhưng batch làm phát sinh yêu cầu idempotency và quản lý trạng thái. Phải ghi batch ID, khoảng dòng hoặc khóa nguồn và trạng thái xử lý.

### 14.3. Idempotency và duplicate

Nếu một batch có thể chạy lại, cần bảo đảm chạy lần hai không tạo dữ liệu trùng ngoài ý muốn. Có thể dùng:

- Khóa nghiệp vụ duy nhất từ nguồn.
- Import batch ID và source record ID.
- Unique constraint.
- Upsert có quy tắc.
- Bảng theo dõi batch đã hoàn tất.

Ví dụ:

```sql
INSERT INTO public.customers (
    external_customer_id,
    email,
    credit_limit
)
SELECT
    external_customer_id,
    email,
    credit_limit
FROM staging.customer_import_typed
ON CONFLICT (external_customer_id)
DO UPDATE SET
    email = EXCLUDED.email,
    credit_limit = EXCLUDED.credit_limit;
```

ON CONFLICT DO UPDATE là upsert. Cần định nghĩa rõ nguồn nào được quyền ghi đè, trường nào được cập nhật và cách xử lý bản ghi đã bị sửa ở hệ thống đích. Upsert không tự động làm cho mọi import an toàn hoặc đúng nghiệp vụ.

### 14.4. Ràng buộc và thứ tự nạp

Nếu bảng con tham chiếu bảng cha, phải bảo đảm bản ghi cha tồn tại trước hoặc có quy trình xử lý constraint phù hợp. Không tắt constraint tùy tiện để import nhanh rồi quên kiểm tra lại.

Primary key, unique, foreign key, check và not null là lớp bảo vệ dữ liệu sau chuyển đổi. Staging validation bổ sung khả năng báo lỗi thân thiện, nhưng không thay thế constraint ở bảng đích.

### 14.5. Đối soát sau import

Nên đối chiếu:

- Số dòng trong file nguồn.
- Số dòng đã đọc thành công.
- Số dòng hợp lệ.
- Số dòng bị cách ly/từ chối.
- Số dòng insert/update/skip.
- Tổng số tiền hoặc các tổng kiểm soát nếu có.
- Min/max ngày, khóa và checksum theo phạm vi phù hợp.

Một batch chỉ nên được đánh dấu hoàn tất khi số liệu đối soát khớp với chính sách.

## 15. Kiểm soát bảo mật và quyền khi import/export

### 15.1. Quyền file và quyền database

COPY phía server có thể truy cập file theo quyền của máy chủ database và role được cấp. Đây là khả năng nhạy cảm. Không cấp quyền file hoặc quyền chạy chương trình rộng cho tài khoản ứng dụng.

\copy đọc file ở phía client, nhưng dữ liệu vẫn được gửi qua kết nối tới database. Cần bảo vệ đường truyền và file nguồn.

### 15.2. Không dùng COPY PROGRAM với đầu vào không tin cậy

PostgreSQL có khả năng COPY ... PROGRAM trong các môi trường/quyền phù hợp. Nó chạy chương trình ở phía server; đây là tính năng nhạy cảm và có thể tạo rủi ro thực thi lệnh nếu ghép dữ liệu không an toàn. Không nối chuỗi do người dùng cung cấp vào command. Chỉ quản trị viên có quy trình kiểm soát mới nên sử dụng.

### 15.3. Bảo vệ file export

- Lưu ở thư mục có quyền truy cập hạn chế.
- Mã hóa khi truyền và khi lưu nếu dữ liệu yêu cầu.
- Dùng tên file an toàn, không ghép path trực tiếp từ input.
- Có thời hạn tải và xóa tự động.
- Ghi nhận người tạo và người tải.
- Không gửi file chứa dữ liệu nhạy cảm qua kênh không được phê duyệt.
- Kiểm tra file không bị thay thế hoặc sửa trong quá trình truyền nếu yêu cầu toàn vẹn cao.

### 15.4. SQL injection trong quy trình import

Nếu ứng dụng tạo SQL bằng cách nối giá trị từ file vào chuỗi truy vấn, dữ liệu nhập có thể biến thành câu lệnh. Dùng parameter binding cho giá trị. Tên bảng/cột động phải được ánh xạ từ danh sách cho phép, không nhận tùy ý từ file.

## 16. Hiệu năng khi nhập và xuất dữ liệu lớn

### 16.1. Import hàng loạt

COPY thường hiệu quả hơn gửi từng câu INSERT riêng lẻ vì giảm round trip và overhead. Với batch lớn:

- Nạp vào staging trước.
- Chọn batch size phù hợp.
- Theo dõi WAL, I/O, CPU và dung lượng.
- Đánh giá index/constraint vì chúng làm tăng chi phí ghi nhưng cũng bảo vệ dữ liệu.
- Chạy ANALYZE sau bulk load khi cần để planner có thống kê mới.
- Không vô hiệu hóa trigger hoặc constraint mà không có kế hoạch khôi phục và kiểm tra toàn vẹn.

### 16.2. Export hàng loạt

Đối với export lớn:

- Chọn projection và filter ở database.
- Tránh tạo một JSON array khổng lồ trong bộ nhớ.
- Dùng stream hoặc cursor/fetch theo batch khi phù hợp.
- Đặt statement timeout và cancellation.
- Không giữ transaction mở trong lúc người dùng tải file chậm nếu có thể tách thành job nền.
- Theo dõi byte truyền, thời gian, bộ nhớ và connection pool.

### 16.3. Compression

Nén gzip hoặc định dạng nén phù hợp có thể giảm byte truyền và lưu trữ, nhưng tiêu tốn CPU và không phải lúc nào cũng có lợi cho dữ liệu đã nén như ảnh hoặc file Parquet. Đo tỷ lệ nén và thời gian CPU trên dữ liệu thực tế.

## 17. Quy trình thực hành import CSV trong PostgreSQL

Ví dụ dưới đây minh họa cách tiếp cận có staging. Thực hiện trong database học tập riêng và thay đổi tên bảng nếu đã tồn tại.

### 17.1. Tạo bảng đích

```sql
CREATE TABLE public.import_customers_demo (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    email TEXT,
    credit_limit NUMERIC(12, 2) NOT NULL
        CHECK (credit_limit >= 0),
    created_at TIMESTAMPTZ NOT NULL
);
```

### 17.2. Tạo staging table

```sql
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE staging.import_customers_demo_raw (
    source_row_no BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code_text TEXT,
    email_text TEXT,
    credit_limit_text TEXT,
    created_at_text TEXT
);
```

Giả sử file CSV có header và các cột theo thứ tự:

```csv
customer_code,email,credit_limit,created_at
C-501,an@example.com,500000.00,2026-12-15T09:30:00+07:00
C-502,binh@example.com,125000.50,2026-12-15T10:00:00+07:00
```

### 17.3. Import file vào staging

Từ psql, chạy một lệnh \copy trên một dòng:

```text
\copy staging.import_customers_demo_raw (customer_code_text, email_text, credit_limit_text, created_at_text) FROM 'C:/data/import_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

File được đọc từ máy đang chạy psql. Nếu dùng SQL COPY FROM, đường dẫn là phía database server.

### 17.4. Kiểm tra dữ liệu

Tìm mã khách trống:

```sql
SELECT source_row_no, customer_code_text
FROM staging.import_customers_demo_raw
WHERE NULLIF(trim(customer_code_text), '') IS NULL;
```

Tìm hạn mức sai hình dạng:

```sql
SELECT source_row_no, credit_limit_text
FROM staging.import_customers_demo_raw
WHERE credit_limit_text IS NULL
   OR trim(credit_limit_text) !~ '^[0-9]+([.][0-9]{1,2})?$';
```

Tìm ngày tạo thiếu:

```sql
SELECT source_row_no, created_at_text
FROM staging.import_customers_demo_raw
WHERE NULLIF(trim(created_at_text), '') IS NULL;
```

Các kiểm tra này mới xác minh thiếu dữ liệu và hình dạng một số trường. Cần thêm kiểm tra ngày hợp lệ, giới hạn số, email theo quy tắc hệ thống, mã trùng và các quy tắc nghiệp vụ.

### 17.5. Nạp bảng đích sau validation

Khi đã xác nhận toàn bộ hàng đạt điều kiện:

```sql
BEGIN;

INSERT INTO public.import_customers_demo (
    customer_code,
    email,
    credit_limit,
    created_at
)
SELECT
    trim(customer_code_text),
    NULLIF(trim(email_text), ''),
    trim(credit_limit_text)::NUMERIC(12, 2),
    trim(created_at_text)::TIMESTAMPTZ
FROM staging.import_customers_demo_raw
ORDER BY source_row_no;

COMMIT;
```

Nếu có mã trùng hoặc giá trị cast lỗi, transaction có thể thất bại và cần xử lý. Trong pipeline production, hãy tách bước validation thành kết quả rõ ràng, lưu lỗi theo từng dòng và chỉ nạp những hàng hợp lệ theo chính sách.

### 17.6. Đối soát

```sql
SELECT COUNT(*) AS staged_rows
FROM staging.import_customers_demo_raw;

SELECT COUNT(*) AS imported_rows
FROM public.import_customers_demo;
```

Trong hệ thống thật, bảng đích có thể đã có dữ liệu trước đó, nên không so sánh tổng số bảng đích với số hàng file. Hãy đối soát theo batch ID hoặc khóa nguồn của batch hiện tại.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đoán encoding | Tiếng Việt bị lỗi hoặc mất ký tự | Quy định UTF-8 và kiểm tra byte/BOM |
| Tách CSV bằng split | Sai khi trường có delimiter, quote hoặc newline | Dùng parser CSV chuẩn |
| Không phân biệt NULL và empty string | Mất ý nghĩa dữ liệu thiếu | Quy định marker NULL và kiểm thử |
| Để spreadsheet tự suy kiểu | Mất số 0 đầu, đổi ngày hoặc độ chính xác | Định nghĩa schema và import kiểu tường minh |
| Ngày tháng mơ hồ | Đổi ngày/tháng | Dùng ISO 8601 và timezone rõ |
| Số thập phân theo locale | Sai số tiền hoặc giá trị | Quy định decimal separator và NUMERIC |
| Import trực tiếp vào bảng chính | Một lỗi có thể ảnh hưởng dữ liệu nghiệp vụ | Dùng staging và validation |
| Không có batch ID | Khó retry và đối soát | Gắn batch ID/source row |
| Chạy lại file không idempotent | Tạo dữ liệu trùng hoặc ghi đè sai | Unique key, upsert có quy tắc |
| Xuất SELECT * | Lộ cột không cần và payload lớn | Chọn cột theo mục đích |
| Dùng CSV làm backup duy nhất | Mất schema, quyền và đối tượng database | Dùng pg_dump/backup chuyên dụng |
| Tin quote CSV chống formula injection | File có thể bị spreadsheet diễn giải thành công thức | Neutralize dữ liệu text không tin cậy |
| Nhầm COPY với \copy | File path hoặc quyền không đúng máy | Phân biệt server-side và client-side |
| Bỏ qua lỗi sau import | Batch thiếu hoặc sai dữ liệu mà không biết | Đối soát row count, rejected rows và checksum |

## 19. Quy trình thiết kế import/export đáng tin cậy

### Bước 1. Xác định mục đích và chủ sở hữu dữ liệu

Ai gửi, ai nhận, dữ liệu dùng làm gì, phạm vi nào được phép chuyển và ai chịu trách nhiệm khi có lỗi?

### Bước 2. Định nghĩa hợp đồng dữ liệu

Chốt schema, encoding, format, NULL, timezone, decimal, đơn vị, khóa và version.

### Bước 3. Chọn định dạng

- CSV cho bảng đơn giản và công cụ phổ biến.
- JSON/JSONL cho object, API và dữ liệu lồng nhau.
- Parquet cho phân tích cột và batch lớn.
- SQL dump cho backup/restore PostgreSQL.
- Chọn định dạng khác khi hệ thống đích có hợp đồng riêng.

### Bước 4. Nạp hoặc xuất qua đường đi có kiểm soát

Dùng staging, COPY/\copy hoặc pipeline ETL phù hợp. Chỉ lấy cột và hàng cần thiết. Bảo vệ file và quyền truy cập.

### Bước 5. Kiểm tra encoding, định dạng và kiểu

Xác minh byte, header, số cột, quote, NULL, ngày giờ, precision, đơn vị và giá trị miền.

### Bước 6. Áp dụng ràng buộc và xử lý lỗi

Phân biệt lỗi cú pháp, lỗi kiểu, lỗi nghiệp vụ, duplicate và lỗi tham chiếu. Cách ly bản ghi lỗi, không âm thầm bỏ qua.

### Bước 7. Đối soát và ghi nhận batch

Đối chiếu số dòng, tổng kiểm soát, checksum, số insert/update/reject và trạng thái hoàn tất.

### Bước 8. Theo dõi và cải tiến

Đo thời gian, byte, I/O, WAL, memory, error rate và chi phí lưu trữ. Cập nhật hợp đồng khi schema thay đổi.

## 20. Bài tập tự kiểm tra

### Bài 1. CSV và số 0 đầu

File CSV có mã khách 000125. Một công cụ bảng tính mở file và hiển thị 125.

**Hỏi:** Nguyên nhân và cách tránh?

**Đáp án:** Công cụ tự suy kiểu và chuyển mã thành số. Mã khách là định danh nên cần giữ kiểu text; import theo schema rõ ràng và tránh mở/lưu lại qua công cụ tự động chuyển kiểu.

### Bài 2. Encoding

Tên tiếng Việt hiển thị thành ký tự lạ sau import.

**Hỏi:** Cần kiểm tra gì trước khi thay thế ký tự?

**Đáp án:** Xác định encoding thực của file, encoding client/server, BOM và bước giải mã. Phải giải mã byte bằng encoding đúng; thay font hoặc thay ký tự không sửa được mojibake.

### Bài 3. NULL và chuỗi rỗng

Trong CSV, một ô để trống có thể có hai ý nghĩa.

**Hỏi:** Cần làm gì để phân biệt?

**Đáp án:** Quy định marker NULL riêng, ví dụ \N, và cách quote chuỗi rỗng. Kiểm thử parser và database đích để xác nhận unquoted NULL marker khác quoted empty string.

### Bài 4. Ngày mơ hồ

Nguồn gửi 04/05/2026.

**Hỏi:** Có thể tự chuyển sang ngày 4 tháng 5 không?

**Đáp án:** Không nếu chưa biết locale. Cần hợp đồng xác định thứ tự ngày/tháng hoặc yêu cầu ISO 8601.

### Bài 5. Timestamp không có timezone

Nguồn gửi 2026-12-15 09:30:00 nhưng đích là timestamptz.

**Hỏi:** Điều gì cần xác định?

**Đáp án:** Múi giờ của thời điểm nguồn. Không có offset nên database phải dựa vào TimeZone session hoặc quy tắc bên ngoài; cần chỉ rõ timezone trước khi chuyển.

### Bài 6. Numeric

Nguồn gửi số tiền 1.250,50 theo locale dùng dấu chấm phân cách hàng nghìn và dấu phẩy thập phân.

**Hỏi:** Vì sao không cast trực tiếp sang NUMERIC?

**Đáp án:** Chuỗi không theo định dạng số chuẩn dùng dấu chấm thập phân của hợp đồng. Cần parse theo locale nguồn, chuẩn hóa thành 1250.50, kiểm tra đơn vị và precision rồi mới cast.

### Bài 7. COPY và \copy

Người dùng chạy COPY FROM 'C:/data/file.csv' nhưng PostgreSQL server chạy trên Linux.

**Hỏi:** Vì sao không tìm thấy file?

**Đáp án:** COPY đọc đường dẫn trên máy chủ database, không phải máy client Windows. Dùng \copy trong psql để đọc file phía client hoặc đặt file trên server đúng quyền.

### Bài 8. Staging

Một file có 100.000 dòng, trong đó một dòng có ngày không hợp lệ.

**Hỏi:** Vì sao staging dạng text có ích?

**Đáp án:** Có thể tiếp nhận dữ liệu thô mà không ép kiểu ngay, xác định dòng lỗi, giữ giá trị nguồn và cách ly bản ghi. Sau validation mới chuyển kiểu và nạp bảng chính.

### Bài 9. JSON thiếu trường

Một object không có credit_limit; object khác có credit_limit là null; object khác có 0.

**Hỏi:** Có thể coi ba trường hợp như nhau không?

**Đáp án:** Không. Trường thiếu, explicit null và số 0 có thể mang ý nghĩa khác nhau. Hợp đồng phải quy định default và tính bắt buộc.

### Bài 10. Export CSV

Một tên khách hàng bắt đầu bằng =HYPERLINK(...) được xuất CSV và mở trong spreadsheet.

**Hỏi:** Quote CSV có đủ bảo vệ không?

**Đáp án:** Không. Quote bảo vệ cấu trúc CSV nhưng không nhất thiết ngăn spreadsheet diễn giải ô thành công thức. Cần neutralize text không tin cậy theo công cụ nhận và kiểm thử.

### Bài 11. Import chạy lại

Một batch đã import thành công nhưng job bị timeout trước khi cập nhật trạng thái hoàn tất. Job chạy lại.

**Hỏi:** Cần thiết kế gì để tránh bản ghi trùng?

**Đáp án:** Idempotency qua khóa nguồn/unique constraint, batch ID, trạng thái xử lý và upsert có quy tắc. Không dựa vào việc job chỉ chạy đúng một lần.

### Bài 12. CSV và backup

Một nhóm đề xuất dùng CSV của tất cả bảng để thay thế backup PostgreSQL.

**Hỏi:** Thiếu những gì?

**Đáp án:** CSV không giữ schema đầy đủ, index, constraint, trigger, sequence, view, function, quyền và metadata. Dùng backup chuyên dụng như pg_dump/pg_restore và kiểm thử restore.

## 21. Tổng kết

Nhập và xuất dữ liệu là quá trình chuyển đổi có kiểm soát giữa các hệ thống. Để giữ đúng ý nghĩa dữ liệu, phải xác định định dạng, encoding, NULL, kiểu, đơn vị, timezone, quy tắc lỗi và phạm vi quyền ngay từ đầu.

- **CSV** thuận tiện cho bảng nhưng cần quy định delimiter, quote, escape, header và NULL; không nên tự tách chuỗi bằng dấu phẩy.
- **JSON/JSONL** giữ cấu trúc object tốt hơn, nhưng cần schema, kiểu số, trường thiếu và quy tắc null rõ ràng.
- **UTF-8 và Unicode** giúp trao đổi ký tự nhất quán; cần kiểm tra BOM, mojibake và normalization.
- **Ngày giờ, số và mã định danh** phải được chuyển theo hợp đồng; dùng ISO 8601, offset rõ ràng, NUMERIC cho số thập phân chính xác và text cho mã có số 0 đầu.
- **Staging và validation** giúp giữ dữ liệu nguồn, cách ly lỗi và chỉ nạp bản ghi hợp lệ vào bảng nghiệp vụ.
- **COPY và \copy** đều hỗ trợ import/export hiệu quả nhưng đọc/ghi file ở hai phía khác nhau.
- **Export cần bảo mật**: chọn cột được phép, giới hạn phạm vi, bảo vệ file và phòng CSV formula injection.
- **Đối soát và idempotency** giúp biết batch có đầy đủ không và có thể chạy lại an toàn.
- **Backup khác file trao đổi.** Dùng công cụ backup/restore chuyên dụng để bảo toàn schema và đối tượng database.

Một quy trình import/export tốt phải bảo đảm dữ liệu sau chuyển đổi **đúng kiểu, đúng ngữ nghĩa, đủ khả năng truy vết, có thể đối soát và được bảo vệ trong suốt quá trình chuyển**.

