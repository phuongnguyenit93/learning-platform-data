# Chuẩn hóa khoảng trắng, ký tự điều khiển và ký tự vô hình

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **khoảng trắng hiển thị**, **ký tự điều khiển**, **ký tự định dạng vô hình** và **dấu kết hợp** trong Unicode; không đánh đồng mọi ký tự “không nhìn thấy” với dữ liệu rác.
2. Giải thích vì sao các chuỗi trông giống nhau nhưng khác mã Unicode gây lỗi **khớp khóa, tìm kiếm, phân nhóm, duy nhất, đối soát và hiển thị**.
3. Thiết kế **chính sách chuẩn hóa theo từng trường**: khi nào trim, gộp khoảng trắng, đổi loại dấu cách, chuẩn hóa NFC, giữ xuống dòng, loại bỏ hoặc cách ly ký tự đáng ngờ.
4. Phát hiện byte/Unicode code point bất thường, xử lý **UTF-8 không hợp lệ** và ký tự không được cơ sở dữ liệu cho phép mà vẫn bảo toàn bằng chứng gốc.
5. Thực hiện data profiling và chuẩn hóa có kiểm soát bằng **PostgreSQL** và **Java 17+**, tránh áp dụng sai regex, `trim()` hoặc Unicode normalization.
6. Đo tỷ lệ thay đổi, tỷ lệ cần xem xét, **canonical-key collision**, tác động tới các chiều chất lượng dữ liệu; triển khai **versioning, audit, rollback, monitoring** và bài tập kiểm thử.

**Bối cảnh:** Bài thuộc chương **Chuẩn hóa dữ liệu** của module **DATA_QUALITY**. Module đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng SQL/Java.

**Ý chính:** Chuẩn hóa không có nghĩa “xóa hết những gì mắt không nhìn thấy”. Một ký tự không hiển thị có thể là **nhiễu nhập liệu**, nhưng cũng có thể mang **ý nghĩa ngôn ngữ**, tạo một emoji hợp lệ, hoặc điều khiển hướng trình bày. Cần định nghĩa **mục đích của trường, chính sách được phê duyệt, khả năng truy vết và các tình huống phải cách ly** trước khi biến đổi.

## 1. Vấn đề thật: hai chuỗi trông giống nhưng không bằng nhau

Giả sử bảng danh bạ có các nhãn:

```text
R1: "  Trần Văn An  "
R2: "Trần Văn An"
R3: "Trần\u00A0Văn An"
R4: "Trần\u200BVăn An"
R5: "Trần Văn\tAn"
```

**Quy ước trong ví dụ:** Chuỗi `\uXXXX` biểu diễn **một Unicode code point** theo cách viết escape, không phải sáu ký tự dấu gạch chéo và chữ cái trong dữ liệu gốc. `\t` là tab. Với R3, `\u00A0` là **NO-BREAK SPACE (NBSP)**; với R4, `\u200B` là **ZERO WIDTH SPACE (ZWSP)**.

Trong giao diện, R1–R5 có thể trông rất gần nhau. Nhưng:

- R1 chứa khoảng trắng ở đầu/cuối; R2 không.
- R3 dùng NBSP thay cho khoảng trắng thường giữa hai từ.
- R4 có ký tự ngắt dòng không hiển thị giữa `Trần` và `Văn`; nó **không phải** dấu cách thông thường.
- R5 có tab, thường được render như khoảng cách dài hoặc khác nhau tùy môi trường.

Nếu dùng phép so chuỗi chính xác, nhóm theo `GROUP BY` hoặc tìm kiếm bằng khóa văn bản nguyên trạng, các giá trị có thể được xem là khác nhau. Một báo cáo `COUNT(DISTINCT label)` có thể đếm nhiều nhãn khác nhau cho một cách hiển thị. Ngược lại, **cố gộp tất cả thành một giá trị** cũng nguy hiểm: đó có thể là **các đối tượng khác nhau** vô tình có cùng tên sau chuẩn hóa.

### 1.1. Ví dụ lỗi điển hình

| Triệu chứng | Dữ liệu hoặc nguyên nhân | Hậu quả |
| --- | --- | --- |
| Tìm một tên không thấy kết quả | Khoảng trắng thường khác NBSP | Search/filter/lookup bỏ lọt |
| Hai mã trông giống nhưng JOIN không ra | Khóa chứa U+200B hoặc U+FEFF | Thiếu đối soát/foreign key giả |
| Dữ liệu tăng đột biến số giá trị phân biệt | Nhiều ký tự dấu cách Unicode lẫn lộn | Cardinality, profiling sai |
| Một trường bị xuống dòng bất ngờ trong log | Tab, CR, LF được nhúng vào dữ liệu | Khó đọc, có thể giả mạo dòng log |
| Một chuỗi hiển thị bị đảo hướng | Ký tự điều khiển bidi | Người đọc có thể hiểu sai thứ tự trình bày |
| Mã sản phẩm `00123` và `123` bị gộp | Ép kiểu số hay trim sai phạm vi | Mất định danh khác nhau hợp lệ |
| Emoji bị “vỡ” thành nhiều hình | Xóa ZERO WIDTH JOINER | Thay đổi biểu diễn/ý nghĩa |
| Chữ có dấu bị biến dạng | Xóa dấu kết hợp hoặc ép NFKC bừa bãi | Mất thông tin ngôn ngữ |

**Không được suy từ “khác byte” thành “lỗi dữ liệu”**, cũng không được suy từ “giống hình” thành “cùng định danh”. Nhiệm vụ trước tiên là *nhận diện*, sau đó mới là *quyết định chính sách*.

## 2. Nền tảng Unicode: ký tự, code point và byte

Một chuỗi Unicode có nhiều lớp biểu diễn:

1. **Code point:** giá trị như `U+0020`, `U+00A0`, `U+200B`.
2. **Encoding:** cách lưu code point thành byte, thường là UTF-8.
3. **Grapheme cluster:** đơn vị người dùng thường nhìn là “một ký tự”, có thể gồm **nhiều code point**.
4. **Rendering:** font, trình duyệt, ứng dụng, quy tắc bidi/line-break quyết định hình ảnh trên màn hình.

Ví dụ chữ `á` có thể được biểu diễn bằng:

```text
U+00E1                LATIN SMALL LETTER A WITH ACUTE
U+0061 U+0301         LATIN SMALL LETTER A + COMBINING ACUTE ACCENT
```

Hai chuỗi có thể **tương đương về Unicode canonical** nhưng có byte và độ dài code point khác nhau. **NFC** có thể chuẩn hóa chúng về cùng dạng; không có nghĩa dấu kết hợp `U+0301` là dữ liệu rác phải xóa. Tiếng Việt và nhiều ngôn ngữ khác sử dụng dấu kết hợp một cách hợp lệ.

**Ba phép đếm có thể khác:** số byte UTF-8, số Unicode code point, số grapheme cluster mà người dùng thấy. PostgreSQL `length(text)`/`char_length(text)` đếm ký tự theo biểu diễn cơ sở dữ liệu, `octet_length(text)` đếm byte. Java `String.length()` đếm **UTF-16 code units**; `codePointCount` mới đếm code point, và vẫn không đồng nghĩa số grapheme cluster.

### 2.1. Danh mục ký tự cần nhận diện

| Ký tự | Mã | Nhóm/chức năng | Điều cần lưu ý |
| --- | --- | --- | --- |
| SPACE | `U+0020` | Khoảng trắng thường | Thường được trim/gộp trong **nhãn một dòng** |
| HORIZONTAL TAB | `U+0009` | Điều khiển khoảng cách | Có thể là dấu phân cách hợp lệ trong TSV |
| LINE FEED | `U+000A` | Điều khiển xuống dòng | Cần giữ với văn bản nhiều dòng |
| CARRIAGE RETURN | `U+000D` | Điều khiển về đầu dòng | Cặp `CRLF` phổ biến trong file Windows |
| NO-BREAK SPACE | `U+00A0` | Dấu cách không ngắt dòng | Có thể dùng hợp lệ trong ngôn ngữ/kiểu trình bày |
| FIGURE SPACE | `U+2007` | Dấu cách giữ độ rộng | Hữu ích trong một số trình bày số |
| NARROW NO-BREAK SPACE | `U+202F` | Khoảng trắng hẹp không ngắt | Có ý nghĩa trong typography của một số ngôn ngữ |
| IDEOGRAPHIC SPACE | `U+3000` | Dấu cách toàn chiều rộng | Có thể hợp lệ trong dữ liệu Đông Á |
| ZERO WIDTH SPACE | `U+200B` | Cơ hội ngắt dòng vô hình | Không mặc nhiên tương đương SPACE hay chuỗi rỗng |
| ZERO WIDTH NON-JOINER | `U+200C` | Tác động cách nối chữ | Có ý nghĩa chính tả trong một số hệ chữ |
| ZERO WIDTH JOINER | `U+200D` | Điều khiển ghép ký tự | Quan trọng trong nhiều chuỗi emoji và hệ chữ |
| WORD JOINER | `U+2060` | Ngăn ngắt dòng vô hình | Không phải dấu cách; không tự loại toàn cục |
| ZERO WIDTH NO-BREAK SPACE/BOM | `U+FEFF` | Thường thấy ở đầu file dưới vai trò BOM | Ở giữa chuỗi phải xem nguồn gốc, không xóa mù |
| SOFT HYPHEN | `U+00AD` | Gợi ý ngắt dòng có điều kiện | Có thể ảnh hưởng cách trình bày; cần policy |
| LEFT-TO-RIGHT MARK / RIGHT-TO-LEFT MARK | `U+200E`/`U+200F` | Điều khiển hướng | Có thể cần thiết trong văn bản đa hướng |
| Bidi embedding/override/isolate | `U+202A–U+202E`, `U+2066–U+2069` | Điều khiển thứ tự hiển thị | Có thể bị lạm dụng che nội dung; cần xem xét |
| COMBINING ACUTE ACCENT | `U+0301` | Dấu kết hợp | **Không** coi là “ký tự vô hình cần xóa” |

**Cần tách hai khái niệm:**

- Các code point mang thuộc tính Unicode **`White_Space`** không nhất thiết trùng với danh sách mà thư viện gọi “whitespace”.
- Nhóm **format character (`Cf`)** như ZWJ, ZWNJ, ZWSP, bidi controls không tương đương một tập “ký tự xấu”. Tính hợp lệ tùy **ngôn ngữ và mục đích của trường**.

### 2.2. Ký tự điều khiển không chỉ là xuống dòng

Nhóm Unicode control bao gồm nhiều ký tự **C0** (ví dụ `U+0000–U+001F`), `DEL U+007F` và nhóm **C1 `U+0080–U+009F`**. Những ký tự này có thể xuất hiện từ giao thức, tệp cũ, thiết bị, lỗi copy/paste hoặc quá trình giải mã sai.

Ví dụ:

```text
"Alice\u000AADMIN=true"     -- chèn LF vào dữ liệu được ghi log
"code\u0000suffix"        -- có NUL trong dữ liệu đầu vào trước khi ghi DB
"A\u0009B"                -- tab, có thể là delimiter trong TSV
```

Khi đọc từ tệp hay mạng, cần phân biệt **ký tự cho phép bởi định dạng gốc** với **ký tự cho phép của trường đích**. Tab là delimiter có nghĩa trong TSV nhưng thường không nên nằm trong một mã giao dịch. LF cần giữ trong ghi chú nhiều dòng nhưng có thể bị cấm trong `customer_code`.

**Lưu ý PostgreSQL:** kiểu `text` không chấp nhận ký tự NUL (code point U+0000). Không thể “chứa rồi SQL thay thế” U+0000 bằng truy vấn thông thường; phải phát hiện và xử lý ở **tầng bytes/decoder/ingestion trước khi ghi**. PostgreSQL với encoding UTF8 cũng từ chối các chuỗi byte UTF-8 không hợp lệ khi đưa vào `text`.

### 2.3. Ký tự “vô hình” có thể thay đổi ngữ nghĩa

Một số emoji gia đình/nghề nghiệp sử dụng `U+200D ZERO WIDTH JOINER` để tạo **một grapheme hiển thị** từ nhiều emoji. Xóa ZWJ bừa bãi có thể đổi một hình thành nhiều hình và có thể thay đổi cách hiểu.

Trong các hệ chữ viết nối, ZWNJ/ZWJ có thể điều khiển hình thái chữ hoặc ranh giới từ. Đối với dữ liệu tên người quốc tế, **xóa `U+200C` hay `U+200D` toàn cục là một biến đổi có nguy cơ làm sai tên**.

Bidi controls có thể hợp lệ trong nội dung pha tiếng Ả Rập/Do Thái và chữ Latin, nhưng cũng có thể làm người đọc **nhìn nhầm** thứ tự ký tự. Với **mã máy, định danh và chuỗi hiển thị ở log**, nên nhận diện và kiểm soát nghiêm ngặt; với **văn bản đa ngôn ngữ**, cần chính sách phù hợp thay vì cấm toàn cục.

## 3. Vì sao `trim()` và `\s` không đủ?

Các runtime có nhiều định nghĩa khác nhau:

| Cách xử lý | Phạm vi điển hình | Hạn chế |
| --- | --- | --- |
| Java `String.trim()` | Loại bỏ các code unit có giá trị `<= U+0020` ở hai đầu | Không xử lý NBSP/ZWSP; có thể loại cả điều khiển C0 ở biên |
| Java `String.strip()` | Dựa vào `Character.isWhitespace` ở hai đầu | Không coi một số NBSP (`U+00A0`, `U+2007`, `U+202F`) là whitespace |
| Java `Character.isSpaceChar` | Nhận diện các loại dấu cách theo category Unicode | Không giống `isWhitespace`; không thay thế policy cụ thể |
| Java regex `\s` mặc định | Tùy cờ Unicode và định nghĩa Java regex | Không tự nhận biết hết format character; có thể khác SQL |
| PostgreSQL `btrim(text)` | Loại khoảng trắng thường ở hai đầu theo mặc định | Không tự xử lý mọi NBSP/ZWSP |
| PostgreSQL `[[:space:]]` trong regex | Lớp ký tự whitespace theo engine/collation | Không nên giả định giống Java hay nhận diện mọi ký tự vô hình |
| `Unicode NFC` | Chuẩn hóa canonical equivalence | **Không** thay NBSP bằng SPACE, không xóa ZWSP |
| `Unicode NFKC` | Chuẩn hóa compatibility | Có thể làm biến đổi ký hiệu/định danh không được nghiệp vụ cho phép |

**Không viết một dòng `TRIM(UPPER(...))` rồi gọi đó là chuẩn hóa Unicode toàn diện.** Kết quả phụ thuộc engine và tác động tới thông tin gốc. Trước khi dùng regex, cần chỉ rõ **tập code point** được xem là khoảng trắng có thể chuẩn hóa cho trường đó, và cách ứng xử với từng nhóm còn lại.

### 3.1. NFC và NFKC khác nhau ở đâu?

- **NFC:** chuẩn hóa tổ hợp ký tự theo quy tắc canonical Unicode. Thích hợp làm một bước **theo hợp đồng** cho nhiều văn bản tiếng Việt để so các cách gõ có dấu.
- **NFD:** tách về dạng phân rã canonical; có thể cần trong một số quy trình xử lý ký tự nhưng không nên tự loại các dấu tách ra.
- **NFKC/NFKD:** áp dụng compatibility normalization; ví dụ có thể chuyển một số ký tự tương thích như chữ/số fullwidth hoặc số được khoanh thành dạng cơ bản.

NFKC có thể hữu ích nếu contract quy định đồng nhất các biến thể tương thích, nhưng **không phải phép biến đổi không mất thông tin theo ngữ nghĩa nghiệp vụ**. Không dùng NFKC mặc định cho **mã pháp lý, mật khẩu, token xác thực, chữ ký số, chuỗi kiểm toán hoặc sản phẩm cần giữ biểu diễn gốc**.

**Cảnh báo:** Unicode normalization không tự giải quyết **ký tự giống hình (confusables)**. Chữ `A` Latin và ký tự giống hình thuộc hệ chữ khác có thể vẫn là hai code point khác nhau. Vấn đề chống giả mạo tên/ID cần cơ chế riêng, không được xử lý bằng cách xóa ngẫu nhiên mọi ký tự ngoài ASCII.

## 4. Chính sách chuẩn hóa phải theo loại trường

Một bảng policy có thể giúp thống nhất giữa ingestion, SQL, Java, dashboard và validation:

| Trường | Có thể làm theo policy | Không nên tự làm |
| --- | --- | --- |
| **Nhãn một dòng tiếng Việt** (`display_label_vi`) | NFC; trim SPACE; đổi tab/NBSP đã liệt kê thành SPACE; gộp nhiều SPACE | Xóa ZWJ/ZWNJ, bỏ dấu tiếng Việt, chọn tên chuẩn bằng cảm tính |
| **Tên người quốc tế** | NFC nếu được chấp thuận; kiểm tra code point và giữ bản gốc | Loại toàn bộ ký tự `Cf`, xóa ZWNJ, xóa khoảng trắng ngôn ngữ đặc thù |
| **Ghi chú nhiều dòng** | Thống nhất CRLF/CR thành LF theo contract; NFC tùy nhu cầu | Gộp mọi newline thành SPACE; xóa mọi định dạng |
| **Mã đơn/transaction ID** | Cấm/đánh dấu ký tự ngoài whitelist đã duyệt; có thể trim ASCII nếu nguồn quy định | Ép kiểu số làm mất leading zero; xóa ký tự vô hình rồi merge ID |
| **SKU/part number** | Chuẩn hóa chính xác theo specification định danh | Tự uppercase/loại dấu gạch/vạch; gộp SKU khác nhau |
| **Mã quốc gia/đơn vị chuẩn** | Ánh xạ bằng danh mục có version; kiểm tra miền | Coi uppercase là toàn bộ chuẩn hóa |
| **Địa chỉ** | Chuẩn hóa có nguồn địa chỉ và giữ raw; có thể sửa các dấu cách kỹ thuật rõ ràng | Xóa dấu, ghép các địa chỉ gần giống thành một địa điểm |
| **Email** | Kiểm tra/sanitize theo contract, giữ giá trị gốc | Toàn bộ lowercase hoặc xóa dấu vô hình mà không xét chuẩn/nhà cung cấp |
| **CSV/TSV raw** | Bảo toàn byte/tệp, parse theo định dạng, validate encoding | Xóa tab/newline trước khi parser tách cột |
| **Password, API token, chữ ký** | Kiểm tra yêu cầu riêng mà không biến đổi tùy tiện | Trim, NFC, NFKC hoặc thay whitespace âm thầm nếu giao thức không yêu cầu |

Một policy đầy đủ nên trả lời:

1. **Trường và mục đích:** `display_label_vi` hiển thị, `external_id` ghép khóa, hay `free_text` đa ngôn ngữ?
2. **Những code point được phép:** định nghĩa bằng whitelist hoặc quy tắc Unicode có version.
3. **Phép biến đổi được chấp thuận:** trim, thay thế, collapse, NFC, newline normalization.
4. **Ký tự phải giữ:** dấu kết hợp, ZWJ trong emoji, ngữ cảnh chữ nối, dấu cách đặc thù.
5. **Tình huống phải review/quarantine:** NUL, control ngoài phạm vi, bidi override, ký tự lạ trong khóa.
6. **Version, chủ sở hữu và ngày hiệu lực** của policy.
7. **Dữ liệu gốc, bằng chứng thay đổi, khả năng rollback** và cách xử lý khi canonical key bị trùng.

### 4.1. Không có “một hàm sạch chuỗi” dùng cho mọi cột

Ví dụ:

```text
raw_name:       "  Trần\u00A0Văn   An  "
canonical_name: "Trần Văn An"      -- có thể chấp nhận với display_label_vi

raw_sku:        "00123"
canonical_sku:  "123"              -- KHÔNG chấp nhận nếu số 0 đầu là phần ID

raw_note:       "Dòng 1\r\nDòng 2"
canonical_note: "Dòng 1\nDòng 2"  -- có thể chấp nhận nếu newline policy là LF

raw_name:       "👩\u200D💻"
canonical_name: "👩💻"             -- có thể đổi ý nghĩa hình ảnh, KHÔNG tự làm
```

Ngay cả khi hai chuỗi `canonical_name` bằng nhau, đó **không chứng minh hai khách hàng là một người**. Chuẩn hóa chỉ tạo một *dạng biểu diễn phục vụ so sánh/hiển thị*, còn quyết định merge thực thể cần khóa/bằng chứng riêng.

## 5. Pipeline chuẩn hóa an toàn, có thể truy vết

Một kiến trúc kiểm soát được:

```mermaid
flowchart TD
    A["Nguồn bytes/JSON/CSV"] --> B["Kiểm tra encoding & decoder"]
    B -->|Invalid UTF-8 / NUL policy| C["Quarantine nguồn + evidence"]
    B -->|Hợp lệ| D["Lưu raw_text + source_ref"]
    D --> E["Profiling code points"]
    E --> F{"Policy theo field + version"}
    F -->|Bị cấm / rủi ro| G["REVIEW / REJECT, không publish canonical"]
    F -->|Được phép| H["NFC / mapping / collapse / trim"]
    H --> I["Kiểm thử invariants & collisions"]
    I -->|Collision / mất ý nghĩa| G
    I -->|Đạt| J["Publish canonical + lineage + metrics"]
    J --> K["Downstream join/search/report"]
    G --> L["Owner xác minh / correction có audit"]
    L --> I
```

### 5.1. Bước 1: decode đúng, không sửa ngầm byte lỗi

Một tệp UTF-8 lỗi có thể chứa byte không tạo thành code point hợp lệ. Nếu hệ thống decoder **tự thay lỗi bằng U+FFFD REPLACEMENT CHARACTER**, người dùng có thể nhìn thấy ký tự `�` trong dữ liệu đã load. Điều đó là một **dấu hiệu cần điều tra**, nhưng ký tự U+FFFD hợp lệ được chủ động gửi cũng có thể tồn tại; chỉ thấy `�` trong DB không chứng minh chắc chắn byte gốc sai.

Trong pipeline nghiêm ngặt:

- Xác minh encoding của nguồn và decoder mode.
- Dùng chế độ **báo lỗi** thay vì tự thay thế nếu dữ liệu yêu cầu bảo toàn.
- Với byte lỗi, ghi **file/offset, source ID, error code, raw byte evidence** trong kho có phân quyền.
- Không ép dữ liệu gốc sang một encoding khác rồi sửa một cách không truy vết.
- Xử lý BOM ở **đầu tệp** theo định dạng tệp, không giả định mọi `U+FEFF` trong mọi field là BOM hợp lệ.

### 5.2. Bước 2: profiling trước khi thay đổi

Phân loại riêng:

```text
ASCII_SPACE / HORIZONTAL_TAB / CR / LF
UNICODE_SPACE_NBSP / NARROW_NBSP / FIGURE_SPACE / IDEOGRAPHIC_SPACE
ZERO_WIDTH_SPACE / JOINER / NON_JOINER / WORD_JOINER
BIDI_CONTROL / BOM_MID_FIELD / SOFT_HYPHEN
OTHER_C0_C1_CONTROL / INVALID_ENCODING
COMBINING_MARK (thống kê nếu cần, không mặc định là lỗi)
```

Lưu phân bố theo `source_system`, `field_name`, `producer_version`, `partition` và `snapshot_id`. Mẫu đầu vào có thể thay đổi sau khi upstream đổi thư viện nhập liệu hoặc xuất CSV.

### 5.3. Bước 3: chuẩn hóa chỉ những phép đã duyệt

Với một **nhãn tiếng Việt chỉ một dòng** giả định chính sách:

1. Chấp nhận giá trị là Unicode hợp lệ sau decoder.
2. Áp dụng **NFC** để chuẩn hóa biểu diễn dấu.
3. Đổi **các dấu cách được phê duyệt** thành SPACE: tab, CR, LF, NBSP, FIGURE SPACE, NARROW NBSP, IDEOGRAPHIC SPACE. Việc map CR/LF thành SPACE **chỉ phù hợp** với trường một dòng này.
4. Gộp một dãy SPACE thành một SPACE.
5. Trim SPACE ở đầu và cuối.
6. Nếu gặp ZWSP, ZWJ, ZWNJ, WORD JOINER, BOM ở vị trí bất thường, bidi controls hoặc control còn lại: **đánh dấu cần xem xét**, không tự công bố canonical.
7. Giữ **raw**, **canonical candidate**, `normalization_version` và danh sách thay đổi.

Một chính sách khác cho **ghi chú nhiều dòng** có thể giữ LF thay vì đổi sang SPACE. Một chính sách cho **machine identifier** có thể chọn `REJECT` khi gặp tab/NBSP thay vì thay thế.

### 5.4. Bước 4: kiểm tra bất biến

Một hàm chuẩn hóa có kiểm soát nên thỏa:

- **Idempotence:** `normalize(normalize(x)) = normalize(x)` đối với đầu vào mà policy chấp nhận.
- **Determinism:** cùng raw, field, policy version và môi trường Unicode → cùng canonical.
- **Không làm mất raw:** canonical là bản dẫn xuất, raw có thể được kiểm tra lại.
- **Không tự merge định danh:** một chuẩn hóa làm hai khóa khác raw thành cùng canonical phải được kiểm tra collision.
- **Phân loại rõ:** `UNCHANGED`, `NORMALIZED`, `REVIEW`, `REJECT` hoặc `MISSING_INPUT`.
- **Policy đúng thời điểm:** khi đổi Unicode version, mapping hoặc case rules, có thể thay kết quả và phải version.

Không nên coi `changed=true` là lỗi chất lượng nghiêm trọng như `REJECT`. Một dấu cách thừa có thể sửa an toàn theo contract; một ký tự bidi override trong transaction ID có thể cần ngừng xuất bản ngay.

## 6. Những tình huống nên xử lý khác nhau

| Input | Trường | Chính sách minh họa | Kết quả |
| --- | --- | --- | --- |
| `"  Trần  Văn An  "` | `display_label_vi` | Gộp SPACE, trim | `NORMALIZED` thành `"Trần Văn An"` |
| `"Trần\u00A0Văn An"` | `display_label_vi` | Đổi NBSP được duyệt → SPACE | `NORMALIZED` |
| `"Trần\u200BVăn An"` | `display_label_vi` | ZWSP không thuộc phép sửa tự động | `REVIEW` |
| `"A\tB"` | `external_id` | ID không được có tab | `REJECT/REVIEW`, không ghép `"A B"` |
| `"Dòng 1\r\nDòng 2"` | `multi_line_note` | CRLF → LF, giữ xuống dòng | `NORMALIZED` theo policy riêng |
| `"👩\u200D💻"` | `display_name` quốc tế | ZWJ có thể có ý nghĩa emoji | Giữ hoặc review theo ngữ cảnh |
| `"Nguyê\u0303n"` | Tên có dấu | NFC được duyệt | Có thể đổi dạng code points mà giữ ý nghĩa |
| `"00123"` | SKU | Bảo toàn chính xác | `UNCHANGED` |
| `"123\u202E4"` | `transaction_id` | Bidi override không được phép | `REJECT/REVIEW` với evidence an toàn |
| U+0000 trong input bytes | Trường sẽ nạp PostgreSQL `text` | Phát hiện ở ingestion | `REJECT` trước khi ghi DB |

**Một ký tự có thể đổi chính sách theo trường.** Không thiết kế hàm `removeInvisibleChars(input)` áp vào mọi cột mà không biết loại dữ liệu. Việc “làm sạch” bừa bãi có thể khiến kết quả trông đẹp hơn nhưng **mất chính xác và tính duy nhất**.

## 7. PostgreSQL: dựng dữ liệu thử Unicode có thể tái hiện

Các ví dụ sau sử dụng PostgreSQL với **database encoding UTF8**. Không tạo bảng ngoài phạm vi bài học; các `WITH ... VALUES` chỉ là dữ liệu minh họa để chạy truy vấn.

```sql
WITH sample(id, source_system, raw_label) AS (
    VALUES
        (1, 'crm',
            '  Trần' || chr(160) || 'Văn   An  '),
        (2, 'crm', 'Trần Văn An'),
        (3, 'crm',
            'Trần' || chr(8203) || 'Văn An'),
        (4, 'import',
            'Công' || chr(9) || 'ty A'),
        (5, 'import',
            'Nhóm' || chr(8239) || 'B')
)
SELECT
    id,
    source_system,
    raw_label,
    char_length(raw_label) AS codepoint_length_in_utf8_database,
    octet_length(raw_label) AS utf8_bytes,
    encode(convert_to(raw_label, 'UTF8'), 'hex') AS utf8_hex
FROM sample
ORDER BY id;
```

**Giải thích:**

- `chr(160)` là NBSP `U+00A0`; `chr(8203)` là ZWSP `U+200B`; `chr(9)` là TAB; `chr(8239)` là NARROW NBSP.
- `octet_length` thường lớn hơn `char_length` khi có ký tự tiếng Việt hoặc Unicode nhiều byte.
- `encode(convert_to(...,'UTF8'),'hex')` cung cấp biểu diễn byte có thể đối chiếu. Không dựa duy nhất vào giao diện hiển thị để phán đoán chuỗi.
- Nếu `text` đã nạp vào PostgreSQL, nó đã vượt qua ràng buộc encoding của database; để chẩn đoán byte **không hợp lệ trước khi nhập**, phải làm ở tầng file/decoder. Không thể giả lập U+0000 trong PostgreSQL `text` bằng `chr(0)` rồi mong làm sạch sau.

### 7.1. Phân tích code point theo từng vị trí

Trong PostgreSQL dùng UTF8, `ascii` của một ký tự Unicode cho mã code point; `substr(text, position, 1)` lấy một ký tự theo vị trí. Ta có thể phát hiện ký tự cần chú ý:

```sql
WITH sample(id, raw_label) AS (
    VALUES
      (1, 'Trần' || chr(160) || 'Văn'),
      (2, 'Trần' || chr(8203) || 'Văn'),
      (3, 'A' || chr(9) || 'B' || chr(10) || 'C'),
      (4, 'X' || chr(8239) || 'Y'),
      (5, 'R' || chr(8205) || 'S')
),
codepoints AS (
    SELECT
        s.id,
        g.pos,
        ascii(substr(s.raw_label, g.pos, 1)) AS cp
    FROM sample AS s
    CROSS JOIN LATERAL
        generate_series(1, char_length(s.raw_label)) AS g(pos)
)
SELECT
    id,
    pos,
    'U+' || lpad(upper(to_hex(cp)), 4, '0') AS codepoint,
    CASE
      WHEN cp IN (9, 10, 13)
        THEN 'TAB_CR_LF'
      WHEN cp IN (160, 8199, 8239, 12288)
        THEN 'UNICODE_SPACE'
      WHEN cp IN (8203, 8204, 8205, 8288, 65279)
        THEN 'INVISIBLE_FORMAT_NEEDS_POLICY'
      WHEN cp BETWEEN 0 AND 31
        OR cp BETWEEN 127 AND 159
        THEN 'CONTROL_REVIEW'
      ELSE 'OTHER'
    END AS character_class
FROM codepoints
WHERE cp IN (
        9, 10, 13, 160, 8199, 8239, 12288,
        8203, 8204, 8205, 8288, 65279
    )
   OR cp BETWEEN 0 AND 31
   OR cp BETWEEN 127 AND 159
ORDER BY id, pos;
```

**Lưu ý:** Đây là **danh mục chẩn đoán minh họa**, chưa bao quát toàn bộ thuộc tính Unicode. Nó không phát hiện mọi format/bidi control trong bảng Unicode. Trong hệ thống thật, nên duy trì danh mục code point được duyệt và test version theo nhu cầu (ví dụ thêm `U+202A–U+202E` và `U+2066–U+2069` khi kiểm soát bidi).

Nếu bảng rất lớn, việc tạo một hàng trên **mỗi code point của mỗi dòng** có thể tốn CPU/RAM. Hãy profiling theo mẫu có lý do, partition hoặc luồng kiểm tra để xác định phạm vi, sau đó dùng quy tắc hiệu quả ở ingress; không mặc định chạy character expansion trên toàn kho dữ liệu mỗi phút.

## 8. PostgreSQL: chuẩn hóa một nhãn tiếng Việt một dòng

Giả định **policy `LABEL_VI_SINGLE_LINE_V1`**:

- Chuẩn hóa NFC.
- TAB, CR, LF, NBSP, FIGURE SPACE, NARROW NBSP, IDEOGRAPHIC SPACE → SPACE.
- Gộp nhiều SPACE liên tiếp thành một SPACE và trim đầu/cuối.
- Với ký tự điều khiển **không thuộc** tab/CR/LF, ký tự định dạng vô hình không được policy xử lý hoặc bidi controls → **REVIEW**. Không phát hành canonical từ dữ liệu cần review.
- Không sửa raw, không đổi chữ hoa/chữ thường, không bỏ dấu, không NFKC.

### 8.1. Biến đổi tường minh thay vì tin regex `\s`

```sql
WITH sample(id, raw_label) AS (
    VALUES
      (1, '  Trần' || chr(160) || 'Văn   An  '),
      (2, 'Trần Văn An'),
      (3, 'Trần' || chr(8203) || 'Văn An'),
      (4, 'Công' || chr(9) || 'ty A'),
      (5, 'Nhóm' || chr(8239) || 'B')
),
diagnostic AS (
    SELECT
        s.id,
        COUNT(*) FILTER (
            WHERE c.cp IN (
                8203, 8204, 8205, 8288, 65279,
                8206, 8207, 8234, 8235, 8236, 8237,
                8238, 8294, 8295, 8296, 8297
            )
        ) AS invisible_or_bidi_count,
        COUNT(*) FILTER (
            WHERE (c.cp BETWEEN 0 AND 31
                    AND c.cp NOT IN (9, 10, 13))
               OR c.cp BETWEEN 127 AND 159
        ) AS disallowed_control_count
    FROM sample AS s
    LEFT JOIN LATERAL (
        SELECT ascii(substr(
            s.raw_label, g.pos, 1
        )) AS cp
        FROM generate_series(
            1, char_length(s.raw_label)
        ) AS g(pos)
    ) AS c ON true
    GROUP BY s.id
),
mapped AS (
    SELECT
        s.id, s.raw_label,
        translate(
            s.raw_label,
            chr(9) || chr(10) || chr(13)
            || chr(160) || chr(8199)
            || chr(8239) || chr(12288),
            repeat(' ', 7)
        ) AS mapped_whitespace
    FROM sample AS s
),
normalized AS (
    SELECT
        m.id, m.raw_label,
        normalize(
            btrim(regexp_replace(
                m.mapped_whitespace, ' +', ' ', 'g'
            )),
            NFC
        ) AS canonical_candidate
    FROM mapped AS m
)
SELECT
    n.id,
    n.raw_label,
    CASE
        WHEN d.invisible_or_bidi_count > 0
          OR d.disallowed_control_count > 0
            THEN NULL
        ELSE n.canonical_candidate
    END AS publishable_label,
    CASE
        WHEN d.invisible_or_bidi_count > 0
          OR d.disallowed_control_count > 0
            THEN 'REVIEW'
        WHEN n.canonical_candidate IS DISTINCT FROM n.raw_label
            THEN 'NORMALIZED'
        ELSE 'UNCHANGED'
    END AS normalization_outcome,
    d.invisible_or_bidi_count,
    d.disallowed_control_count,
    'LABEL_VI_SINGLE_LINE_V1' AS normalization_version
FROM normalized AS n
JOIN diagnostic AS d USING (id)
ORDER BY n.id;
```

**Kết quả kỳ vọng:**

- R1: `"  Trần Văn   An  "` → `"Trần Văn An"`, `NORMALIZED`.
- R2: giữ `"Trần Văn An"`, `UNCHANGED`.
- R3: chứa `U+200B`, `REVIEW`, `publishable_label=NULL`; không tự đoán ZWSP phải thành SPACE hay bị xóa.
- R4: TAB được policy cho phép đổi thành SPACE, `"Công ty A"`.
- R5: NARROW NBSP được policy cho phép đổi thành SPACE, `"Nhóm B"`.

**Điểm cần lưu ý:**

1. `translate` ánh xạ từng ký tự trong tham số thứ hai sang ký tự cùng vị trí ở tham số thứ ba. Ở đây có **bảy** ký tự được ánh xạ thành **bảy dấu cách**.
2. `regexp_replace(...,' +',' ','g')` chỉ gộp **ASCII SPACE** sau khi những dấu cách được duyệt đã được chuyển về SPACE. Ta **không** phụ thuộc vào phạm vi Unicode của `[[:space:]]`.
3. `normalize(..., NFC)` cần PostgreSQL hỗ trợ Unicode normalization và database encoding UTF8. Nếu môi trường không hỗ trợ, thực hiện NFC có version ở tầng application/ETL thay vì giả định hàm tồn tại.
4. Danh sách kiểm tra rủi ro **chưa đầy đủ toàn Unicode**; nên mở rộng theo chính sách bảo mật, script/ngôn ngữ và version dữ liệu.
5. Chuỗi đã có trong PostgreSQL `text` không thể chứa NUL; NUL và UTF-8 lỗi phải được phát hiện **trước ingestion**.
6. Cột `publishable_label=NULL` trong ví dụ chỉ là **tín hiệu chặn xuất bản canonical**. Không có nghĩa phải sửa raw thành NULL hay xóa bản ghi. Giữ raw và evidence để điều tra.

### 8.2. Không dùng trực tiếp `UPDATE` trên raw

Một kiểu xử lý dễ gây hại:

```sql
-- KHÔNG chạy kiểu cập nhật này lên dữ liệu gốc.
-- UPDATE raw_contacts
-- SET external_id = btrim(external_id);
```

Vấn đề là ta không còn biết `external_id` gốc chứa ký tự nào và có bao nhiêu ID khác nhau trước khi trim. Đặc biệt nếu cột là khóa tham chiếu của bảng khác, cập nhật có thể tạo **collision**, sai foreign key hoặc thay đổi sự thật về định danh.

Nên có tầng dẫn xuất:

```text
raw_value       -- bất biến hoặc có version đầy đủ
canonical_value -- chỉ publish khi outcome cho phép
policy_version
outcome
reason_codes
source_snapshot_id
run_id
evaluated_at
evidence_ref
```

## 9. Phát hiện collision sau chuẩn hóa khóa

Đối với ID/SKU, **hai raw key khác nhau có thể thành cùng một canonical key**. Đây là rủi ro về **tính duy nhất và toàn vẹn liên kết** lớn hơn lỗi hiển thị.

Ví dụ một hệ thống **có chính sách đã phê duyệt** rằng SPACE ASCII ở hai đầu `external_ref` chỉ là nhiễu đầu vào:

```text
raw_ref = "A-001"
raw_ref = " A-001 "
=> canonical_ref = "A-001"
```

Đó có thể là cùng một mã bị ghi hai lần, hoặc hai hàng của các thực thể khác nhau bị ghi nhầm. **Phép chuẩn hóa không thể quyết định merge hay chọn dòng giữ lại.**

### 9.1. SQL phát hiện nhiều raw key cùng canonical

```sql
WITH sample(id, raw_ref) AS (
    VALUES
      (1, 'A-001'),
      (2, ' A-001 '),
      (3, 'B-002'),
      (4, 'B-002'),
      (5, '00123'),
      (6, '123')
),
standardized AS (
    SELECT
        id,
        raw_ref,
        btrim(raw_ref, ' ') AS canonical_ref
    FROM sample
    -- Chỉ minh họa policy được duyệt: trim ASCII SPACE hai đầu.
),
groups AS (
    SELECT
        canonical_ref,
        COUNT(*) AS row_count,
        COUNT(DISTINCT raw_ref) AS raw_variant_count,
        ARRAY_AGG(id ORDER BY id) AS evidence_row_ids
    FROM standardized
    GROUP BY canonical_ref
)
SELECT
    canonical_ref,
    row_count,
    raw_variant_count,
    evidence_row_ids,
    CASE
      WHEN row_count > 1 AND raw_variant_count > 1
        THEN 'CANONICAL_COLLISION_DIFFERENT_RAW'
      WHEN row_count > 1
        THEN 'DUPLICATE_CANONICAL_KEY'
      ELSE 'UNIQUE_CANONICAL_KEY'
    END AS collision_class
FROM groups
ORDER BY canonical_ref;
```

Kết quả:

- `A-001` có hai raw khác nhau và một canonical → `CANONICAL_COLLISION_DIFFERENT_RAW`.
- `B-002` có hai dòng raw giống nhau → `DUPLICATE_CANONICAL_KEY`, không nhất thiết do phép trim.
- `00123` và `123` phải **còn hai canonical key khác nhau** vì policy không được xóa số 0 đầu.

Nếu khóa chỉ duy nhất **trong tenant/source**, phải nhóm theo `(tenant_id, canonical_ref)` chứ không nhóm toàn hệ thống. Nếu tên trường là nhãn khách, collision tên **không tự chứng minh một thực thể trùng**; cần business ID và entity-resolution contract riêng.

### 9.2. Collision khác thay đổi định dạng vô hại

Một chuỗi có thay đổi `raw != canonical` là **change**, không có nghĩa trùng. `collision` chỉ tồn tại khi **nhiều bản ghi hoặc nhiều raw value** ánh xạ tới cùng canonical trong **phạm vi khóa**. Nên công bố:

| Chỉ số | Diễn giải |
| --- | --- |
| `normalization_changed_rows` | Dòng có canonical khác raw theo policy |
| `canonical_collision_groups` | Số nhóm khóa canonical có nhiều raw variant hoặc nhiều dòng theo định nghĩa |
| `rows_in_collision_groups` | Số dòng thuộc những nhóm rủi ro |
| `incomplete_key_rows` | Dòng thiếu ID nên không thể tham gia kiểm tra |
| `review_required_rows` | Dòng có ký tự/biến đổi cần quyết định |
| `published_canonical_rows` | Dòng đã qua rule, sẵn sàng dùng downstream |

**Quy tắc an toàn:** Không cập nhật khóa chính, foreign key hay unique index dựa trên canonical hóa mà chưa tính **tập khóa bị va chạm**, thứ tự rollout, khả năng rollback và tác động đến người dùng downstream.

## 10. Java 17+: triển khai chuẩn hóa theo policy và phân loại kết quả

Đoạn mã minh họa một **nhãn một dòng tiếng Việt**. Nó:

- Giữ nguyên raw.
- Áp dụng **NFC** và chỉ map nhóm whitespace được liệt kê.
- Phân biệt `UNCHANGED`, `NORMALIZED`, `REVIEW`, `MISSING_INPUT`.
- Khi gặp control/format character không được duyệt, **không xuất bản canonical**, giữ evidence ở mức **code point**, không log trực tiếp raw nhạy cảm.
- Không dùng `String.trim()` hoặc `replaceAll("\\s+", " ")` như một chính sách phổ quát.

```java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class UnicodeLabelStandardizer {
    enum Outcome {
        UNCHANGED, NORMALIZED, REVIEW, MISSING_INPUT
    }

    record Result(
        String raw,
        String publishableCanonical,
        Outcome outcome,
        List<String> reasonCodes,
        String policyVersion
    ) {}

    private static final String POLICY =
        "LABEL_VI_SINGLE_LINE_V1";

    // Chỉ map những khoảng trắng đã được duyệt cho label một dòng.
    static boolean toOrdinarySpace(int cp) {
        return cp == 0x0020
            || cp == 0x0009   // TAB
            || cp == 0x000A   // LF
            || cp == 0x000D   // CR
            || cp == 0x00A0   // NBSP
            || cp == 0x2007   // FIGURE SPACE
            || cp == 0x202F   // NARROW NBSP
            || cp == 0x3000;  // IDEOGRAPHIC SPACE
    }

    static boolean needsManualReview(int cp) {
        if (Character.getType(cp) == Character.FORMAT) {
            // Bao gồm nhiều format chars như ZWSP/ZWJ/ZWNJ/bidi.
            // Không xóa: cần quyết định theo ngữ cảnh ngôn ngữ.
            return true;
        }
        // Điều khiển C0/C1 ngoại trừ các TAB/LF/CR được map.
        if (Character.getType(cp) == Character.CONTROL
                && !toOrdinarySpace(cp)) {
            return true;
        }
        return false;
    }

    static String hexCodePoint(int cp) {
        return String.format("U+%04X", cp);
    }

    static Result standardize(String raw) {
        if (raw == null) {
            return new Result(
                null, null, Outcome.MISSING_INPUT,
                List.of("NULL_VALUE"), POLICY
            );
        }

        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC
        );
        Set<String> reasons = new LinkedHashSet<>();

        // Scan trước: không cho xuất bản nếu có ký tự cần xem xét.
        for (int i = 0; i < nfc.length();) {
            int cp = nfc.codePointAt(i);
            i += Character.charCount(cp);
            if (needsManualReview(cp)) {
                reasons.add(
                    "REVIEW_CODEPOINT_" + hexCodePoint(cp)
                );
            }
        }
        if (!reasons.isEmpty()) {
            return new Result(
                raw, null, Outcome.REVIEW,
                List.copyOf(reasons), POLICY
            );
        }

        StringBuilder canonical = new StringBuilder();
        boolean pendingSpace = false;
        for (int i = 0; i < nfc.length();) {
            int cp = nfc.codePointAt(i);
            i += Character.charCount(cp);
            if (toOrdinarySpace(cp)) {
                // Space đầu/cuối không thêm vào.
                if (canonical.length() > 0) {
                    pendingSpace = true;
                }
                continue;
            }
            if (pendingSpace) {
                canonical.append(' ');
                pendingSpace = false;
            }
            canonical.appendCodePoint(cp);
        }

        String value = canonical.toString();
        Outcome outcome = value.equals(raw)
            ? Outcome.UNCHANGED : Outcome.NORMALIZED;
        if (value.isEmpty()) {
            // Trường chỉ có khoảng trắng cần rule completeness riêng.
            reasons.add("BLANK_AFTER_NORMALIZATION");
        }
        return new Result(
            raw, value, outcome, List.copyOf(reasons), POLICY
        );
    }

    public static void main(String[] args) {
        String nbsp = new String(Character.toChars(0x00A0));
        String zwsp = new String(Character.toChars(0x200B));

        Result first = standardize(
            "  Trần" + nbsp + "Văn   An  "
        );
        System.out.println(first.publishableCanonical());
        // Trần Văn An
        System.out.println(first.outcome());
        // NORMALIZED

        Result suspicious = standardize(
            "Trần" + zwsp + "Văn An"
        );
        System.out.println(suspicious.outcome());
        // REVIEW
        System.out.println(suspicious.publishableCanonical());
        // null: chưa được xuất bản

        // "a" + COMBINING ACUTE ACCENT được NFC thành "á".
        Result accent = standardize("a" + (char) 0x0301);
        System.out.println(accent.publishableCanonical());
        // á
    }
}
```

### 10.1. Vì sao chọn quét code point, không quét từng `char`?

Java `String` dùng UTF-16; một code point ngoài Basic Multilingual Plane (nhiều emoji) sử dụng **hai `char`**, gọi là surrogate pair. Duyệt `charAt(i)` rồi xóa ký tự theo từng code unit có thể **cắt hỏng một code point hợp lệ**. Dùng `codePointAt(i)` và tăng chỉ số bằng `Character.charCount(cp)` để không tách surrogate pair hợp lệ.

**Giới hạn:** Một code point vẫn chưa chắc là **một grapheme cluster**. Các dấu kết hợp/variation selector và emoji ZWJ sequence có thể trải nhiều code point. Đoạn mã **không can thiệp cấu trúc grapheme**; nó cố tình giữ nguyên các ký tự không thuộc mapping đã duyệt, hoặc trả REVIEW với nhóm format.

### 10.2. Tại sao không dùng `Character.isWhitespace` như toàn bộ policy?

Một số NBSP (`U+00A0`, `U+2007`, `U+202F`) thường **không** được `Character.isWhitespace` xem như whitespace. Trong khi đó `String.trim()` chỉ dựa vào ngưỡng ký tự cũ. Vì vậy ta dùng **tập code point tường minh** đã được duyệt cho trường `LABEL_VI_SINGLE_LINE_V1`, không để version thư viện âm thầm quyết định.

**Cần thống nhất SQL và Java:** SQL dùng `translate` với cùng các mã, Java dùng `toOrdinarySpace` cùng danh sách. Nếu bản cập nhật policy thêm một dấu cách khác, đổi **policy version**, cập nhật cả hai engine và chạy lại bộ test. Nếu Java trả REVIEW còn SQL trả NORMALIZED, phải xem đó là **sự không nhất quán của rule implementation**, không tự lấy một kết quả đúng.

### 10.3. Mở rộng cho khóa định danh

Đối với `external_id` hoặc `transaction_id`, **không tái sử dụng** hàm nhãn bên trên. Một ví dụ contract khác:

```text
EXTERNAL_ID_V1:
- chỉ nhận [A-Z0-9_-] (tập ký tự tùy domain được phê duyệt)
- cho phép hoặc không cho phép SPACE đầu/cuối: phải ghi rõ
- không tự chuyển lowercase/uppercase nếu namespace phân biệt case
- không xóa ZWSP/ZWNJ/ZWJ/BOM để biến ID không hợp lệ thành ID khác
- mọi phép chuẩn hóa có thể gây collision phải qua uniqueness/owner gate
```

Nếu nguồn hợp lệ chỉ sinh ID từ ASCII whitelist, gặp `U+200B` trong ID thường là dấu hiệu **vi phạm hợp đồng nhập liệu**, không phải lý do tự xóa nó rồi JOIN sang một giao dịch khác.

## 11. Chỉ số data quality cho chuẩn hóa ký tự

Một job chuẩn hóa nên ghi ít nhất:

| Chỉ số | Công thức/minh họa | Ý nghĩa |
| --- | --- | --- |
| `target_rows` | Tổng dòng thuộc snapshot và scope | Mẫu số ban đầu |
| `non_null_input_rows` | Dòng có raw field không null | Phân biệt completeness với formatting |
| `profiled_rows` | Dòng đã kiểm tra được codepoint/encoding | Độ bao phủ kiểm tra |
| `normalization_changed_rows` | Dòng được phép chuẩn hóa và canonical khác raw | Phạm vi biến đổi |
| `unchanged_rows` | Dòng qua policy và không cần thay đổi | Không đồng nghĩa accuracy |
| `review_rows` | Dòng có ký tự/biến đổi cần người xác minh | Không xuất bản canonical trước duyệt |
| `reject_rows` | Dòng vi phạm chính sách bắt buộc hoặc decode lỗi | Cần xử lý/quarantine |
| `blank_after_normalization_rows` | Raw khác null nhưng canonical rỗng | Có thể là lỗi completeness sau trim |
| `ascii_space_trim_count` | Dòng có SPACE đầu/cuối và được trim | Nhận diện lỗi nhập liệu |
| `unicode_space_conversion_count` | Dòng chứa dấu cách Unicode được map | Phân tích nguồn lỗi |
| `unexpected_control_count` | Dòng chứa control ngoài policy | Rủi ro dữ liệu/log |
| `invisible_format_review_count` | Dòng chứa ký tự format cần review | Phát hiện nguồn chứa ZWSP/ZWJ/bidi |
| `canonical_collision_groups` | Số nhóm khóa canonical có va chạm trong scope | Rủi ro uniqueness/reference |
| `normalization_error_rows` | Engine/decoder lỗi | Không tính như “unchanged” |

Các tỷ lệ nên ghi rõ **mẫu số**:

\[
\text{Changed share}=
\frac{\text{normalization\_changed\_rows}}
{\text{profiled\_non\_null\_rows}},
\]

\[
\text{Review share}=
\frac{\text{review\_rows}}
{\text{profiled\_non\_null\_rows}},
\]

\[
\text{Profile coverage}=
\frac{\text{profiled\_rows}}
{\text{target\_rows}}.
\]

Nếu mẫu số bằng 0, tỷ lệ là **`NULL`/không thể đánh giá**, không tự gọi 0% lỗi hay 100% sạch. Các outcome nên **loại trừ nhau ở cấp dòng** để có thể kiểm tra tổng, còn các reason code như `HAS_NBSP`, `HAS_TAB`, `HAS_BIDI` **có thể đồng thời xuất hiện**; không cộng các reason-count rồi gọi đó là số dòng lỗi duy nhất.

### 11.1. SQL tổng hợp theo trạng thái chuẩn hóa

Giả sử đầu ra kiểm tra được ghi vào:

```text
dq_string_normalization_results(
    run_id TEXT,
    snapshot_id TEXT,
    field_name TEXT,
    source_system TEXT,
    row_ref TEXT,
    normalization_version TEXT,
    outcome TEXT,      -- UNCHANGED/NORMALIZED/REVIEW/REJECT/MISSING_INPUT/ERROR
    raw_fingerprint TEXT,
    canonical_fingerprint TEXT,
    reason_codes TEXT[]
)
```

```sql
SELECT
    source_system,
    field_name,
    normalization_version,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'UNCHANGED'
    ) AS unchanged_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'NORMALIZED'
    ) AS normalized_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'REVIEW'
    ) AS review_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'REJECT'
    ) AS rejected_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'MISSING_INPUT'
    ) AS missing_input_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'ERROR'
    ) AS evaluation_error_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'NORMALIZED'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN (
                    'UNCHANGED', 'NORMALIZED', 'REVIEW', 'REJECT'
                )
            ), 0
        ), 2
    ) AS normalization_changed_pct_on_profiled_nonnull,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'REVIEW'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN (
                    'UNCHANGED', 'NORMALIZED', 'REVIEW', 'REJECT'
                )
            ), 0
        ), 2
    ) AS review_pct_on_profiled_nonnull
FROM dq_string_normalization_results
WHERE run_id = 'dq-normalize-20261210-01'
  AND snapshot_id = 'contacts-20261210-v1'
GROUP BY source_system, field_name, normalization_version
ORDER BY source_system, field_name, normalization_version;
```

**Lưu ý về mẫu số:** Trong ví dụ, các bản ghi `ERROR` và `MISSING_INPUT` được loại khỏi mẫu số `profiled_nonnull`; cần công bố cả số đó và tỷ lệ profile coverage để không che phần dữ liệu không thể đánh giá. `REVIEW` và `REJECT` có dữ liệu đầu vào nhưng bị policy giữ lại, nên vẫn ở mẫu số khi đo tỷ lệ changed/review trên dữ liệu đã kiểm tra.

Nếu các `normalization_results` bị ghi trùng do retry, `COUNT(*)` sẽ phóng đại kết quả. Phải có một outcome có hiệu lực cho mỗi `(run_id,snapshot_id,field_name,row_ref,normalization_version)` hoặc cơ chế chọn revision đúng.

## 12. Chuẩn hóa có thể thay đổi các chiều chất lượng khác

### 12.1. Uniqueness — tính duy nhất

Nếu sau `BTRIM` nhiều khóa cùng thành `A-001`, `COUNT(DISTINCT canonical_key)` giảm. Điều đó có thể lộ lỗi dữ liệu đầu vào hoặc tạo collision do chính quy tắc chuẩn hóa. Cần báo **cả số khóa raw, số khóa canonical, số nhóm va chạm và dòng ảnh hưởng**.

**Không** suy ra “canonical-key collision có nghĩa có thể dedup”. Một chuỗi định danh phải tuân thủ namespace và bằng chứng nguồn; hai raw ID khác nhau có thể là hai thực thể khác nhau dù xuất hiện giống sau transform.

### 12.2. Referential integrity — toàn vẹn liên kết

Một khóa con chứa NBSP không JOIN được tới khóa cha có SPACE. Nếu canonicalization được phép và giống nhau ở cả hai phía, phép JOIN có thể thành công. Nhưng:

- Có thể có **nhiều parent canonical keys** do collision.
- Con và cha có thể dùng **policy version khác nhau**.
- Sửa khóa ở một bên nhưng không cập nhật quan hệ có thể tạo orphan hoặc nối nhầm.

Quy trình đúng là đối soát **mapping khóa**, kiểm tra uniqueness/coverage và version của hai phía; không chỉ thay whitespace ở một bảng rồi kết luận đã sửa liên kết.

### 12.3. Accuracy — tính chính xác

Chuẩn hóa nhãn thường làm dữ liệu **dễ đọc và dễ so sánh** hơn, nhưng không xác nhận tên người hoặc địa chỉ **đúng thực tế**. Một nhãn có đúng một SPACE giữa các từ vẫn có thể là tên sai. Ngược lại, xóa ZWNJ khỏi tên hợp lệ sẽ làm dữ liệu **kém chính xác hơn**.

### 12.4. Completeness và validity

Chuỗi raw `"   "` không phải `NULL` về mặt lưu trữ, nhưng sau trim có thể rỗng. Nếu trường yêu cầu nội dung thực, hãy gắn `BLANK_AFTER_NORMALIZATION` và kích hoạt rule **completeness** liên quan.

Chuỗi có `U+200B` trong một machine ID có thể là **validity violation** theo whitelist, dù người dùng thấy nó như một ID bình thường.

### 12.5. Consistency và timeliness

Nếu Java và SQL dùng quy tắc whitespace khác nhau, hai pipeline sẽ sinh canonical khác nhau, gây **consistency mismatch**. Nếu một công việc chuẩn hóa nặng làm chậm publish vượt SLA, nó còn ảnh hưởng **timeliness**. Vì vậy đo cả số thay đổi và thời gian xử lý, không tối ưu một chiều mà bỏ qua các chiều còn lại.

## 13. Bảo mật: ký tự vô hình là tín hiệu, không phải toàn bộ cơ chế phòng vệ

Ký tự bidi, newline, control và confusables có thể làm:

- **Log forging:** newline hoặc CR có thể tạo cảm giác dữ liệu người dùng là một dòng log hệ thống mới.
- **Display spoofing:** ký tự điều khiển hướng có thể khiến chuỗi trông khác thứ tự thực.
- **Identifier spoofing:** các code point giống hình khiến người xem nhầm hai khóa.
- **Parser confusion:** tab/newline không được quote đúng có thể làm lệch cột CSV/TSV.
- **Search ambiguity:** canonicalization không nhất quán khiến kết quả tra cứu khác nhau giữa các hệ thống.

Biện pháp:

1. **Escape khi xuất log và UI** phù hợp ngữ cảnh; không hiển thị raw control dưới dạng lệnh hay định dạng.
2. Kiểm soát **input validation** theo schema; chuẩn hóa không thay thế query parameterization, encoding output và xác thực.
3. Với ID nhạy cảm, dùng whitelist có chủ sở hữu và kiểm soát confusables nếu cần, không sửa ID âm thầm.
4. Ghi evidence an toàn: code point, vị trí, field name, source row ID, rule version. Tránh log toàn bộ thông tin cá nhân hoặc token.
5. Bảo toàn raw ở vùng có phân quyền, hạn lưu và audit phù hợp; không dùng hash đơn thuần để khẳng định đã ẩn danh.

**Ví dụ bằng chứng không lộ toàn bộ giá trị:**

```json
{
  "run_id": "dq-normalize-20261210-01",
  "rule_id": "DQ.TEXT.LABEL_VI_UNICODE_STANDARDIZATION",
  "rule_version": "1.0.0",
  "normalization_version": "LABEL_VI_SINGLE_LINE_V1",
  "dimension": "VALIDITY",
  "scope_type": "FIELD",
  "scope_key": {
    "dataset": "customer_labels",
    "row_ref": "row-128",
    "field_name": "display_label_vi"
  },
  "snapshot_id": "labels-20261210-v1",
  "outcome": "REVIEW",
  "reason_codes": ["REVIEW_CODEPOINT_U+200B"],
  "codepoint_evidence": [
    {"codepoint": "U+200B", "position_codepoint": 5}
  ],
  "raw_evidence_ref": "restricted-evidence:label-128-v1",
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "crm-data-steward",
  "remediation_state": "OPEN"
}
```

**Định vị bằng code point:** `position_codepoint` là vị trí theo code point, không nhất thiết trùng **byte offset**, Java UTF-16 index hoặc cột hiển thị. Khi ghi bằng chứng cần nói rõ hệ tọa độ vị trí (0-based hay 1-based) và version mapping. Trong JSON trên vị trí chỉ minh họa; hệ thống thật phải tính trực tiếp từ raw, không gõ tay.

## 14. Vận hành và quy trình xử lý

```mermaid
flowchart TD
    A["Ingest + raw evidence"] --> B["UTF-8/encoding check"]
    B -->|Không đạt| C["REJECT: lỗi byte/decoder"]
    B -->|Đạt| D["Field-level codepoint profiling"]
    D --> E{"Policy áp dụng?"}
    E -->|Thiếu hoặc mơ hồ| F["POLICY_NOT_READY"]
    E -->|Có| G["Normalize allowed chars + NFC"]
    G --> H{"Disallowed / suspicious?"}
    H -->|Có| I["REVIEW/REJECT + evidence"]
    H -->|Không| J["Collision + idempotence check"]
    J -->|Collision rủi ro| I
    J -->|Đạt| K["Publish canonical có version"]
    K --> L["Metrics + monitoring + downstream"]
    C --> M["Owner xác minh và sửa nguồn"]
    F --> M
    I --> M
    M --> N["Backfill/reprocess có audit"]
    N --> D
```

### 14.1. Cách ly đúng cấp độ

- Với **display label** có NBSP theo rule đã duyệt: có thể xuất bản canonical, giữ raw và ghi `NORMALIZED`.
- Với **transaction ID** chứa ZWSP: không tự nối sang ID khác; giữ bản ghi ở trạng thái cần review, bảo vệ thao tác tài chính phụ thuộc khóa đó.
- Với **ghi chú nhiều dòng**: newline là dữ liệu; cần escape ở log và hiển thị đúng, không coi là lỗi ngữ nghĩa.
- Với **emoji hoặc tên quốc tế** chứa ZWJ/ZWNJ: cần policy được phê duyệt theo trường/ngôn ngữ trước khi thay đổi.
- Với **byte lỗi/NUL ở payload đầu vào**: cách ly ngay tầng trước database nếu target không thể biểu diễn trung thực.

Một bước downstream có thể đọc **raw** cho mục đích audit nhưng không dùng **canonical bị REVIEW** để JOIN/merge. Cần ghi rõ những tác vụ được phép tiếp tục khi canonical chưa được duyệt.

### 14.2. Giám sát theo nguồn và phiên bản

Một cảnh báo có ích có đủ:

```text
rule_id, normalization_version, dataset, field,
source_system, producer_version, partition/snapshot,
target_count, profiled_count, normalized_count,
review_count, unexpected_control_count,
canonical_collision_groups, sample_evidence_ref,
as_of, owner, severity
```

Ví dụ `review_rows` tăng mạnh ngay sau khi một ứng dụng thay thư viện export Excel là dấu hiệu đáng điều tra. Có thể do ứng dụng mới đưa thêm NBSP/ZWSP hoặc quy tắc hiển thị hợp lệ đã thay đổi. **Không** tự tăng độ mạnh của hàm “xóa invisible” để làm cảnh báo biến mất; phải xác định nguồn và tác động đến định danh.

### 14.3. Thay đổi policy cần rollout có kiểm soát

Giả sử v1 chỉ trim ASCII SPACE, v2 thêm mapping NBSP → SPACE:

1. Chạy v2 ở chế độ **shadow/dry run** trên snapshot có thể tái hiện.
2. So sánh số dòng thay đổi, collision groups, lỗi JOIN/uniqueness và nhóm cần review giữa v1/v2.
3. Xác nhận ảnh hưởng của các key đã được downstream sử dụng, cache/index và đối soát lịch sử.
4. Phê duyệt từ chủ sở hữu dữ liệu, tài liệu hóa lý do và test cases.
5. Công bố v2 có version; nếu cần backfill, giữ raw và `previous_canonical`/run metadata để rollback.
6. Giám sát sau rollout; không trộn chỉ số v1 và v2 thành một đường xu hướng không chú thích.

## 15. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ dùng `trim()` | NBSP/ZWSP còn lại, số distinct vẫn lệch | Profile code point, policy tường minh |
| Dùng `\s+` rồi tin đã xử lý mọi ký tự vô hình | Bỏ sót Cf hoặc runtime nhận tập ký tự khác | Định nghĩa danh sách code point và test SQL–Java |
| Xóa toàn bộ `Cf` | Phá ZWJ emoji, ZWNJ trong ngôn ngữ | Review theo field/script, không xóa toàn cục |
| Xóa toàn bộ dấu kết hợp | Mất dấu tiếng Việt, thay đổi tên | NFC, không xóa combining marks |
| Dùng NFKC cho mọi trường | Gộp ký hiệu/mã khác nghĩa | Chỉ dùng theo hợp đồng có kiểm thử |
| Đổi CR/LF thành SPACE trong notes | Mất cấu trúc đoạn văn | Policy multiline riêng, CRLF→LF nếu duyệt |
| Xử lý tab trong TSV trước parse | Lệch cột và mất delimiter | Parse tệp theo định dạng trước khi clean field |
| Trộn byte, code point và grapheme index | Sai vị trí bằng chứng | Ghi rõ loại offset/index |
| Coi U+FFFD luôn là bằng chứng lỗi decode | Kết luận sai khi ký tự đã có từ nguồn | Kiểm tra raw bytes/decoder logs |
| Chạy SQL xóa U+0000 trong PostgreSQL `text` | Không thể nhập chuỗi NUL vào `text` | Chặn/kiểm tra trước DB |
| Sửa raw tại chỗ | Mất bằng chứng, không rollback | Immutable raw + canonical dẫn xuất |
| Chuẩn hóa ID làm hai khóa thành một | Sai uniqueness, FK, ghép người khác | Collision gate + owner approval |
| So chuỗi bằng glyph trên UI | Bỏ qua khác biệt byte/code point | Hex/codepoint diagnostic |
| Dùng số dòng thay đổi làm số dòng lỗi | Đánh đồng phép sửa cho phép với review | Outcome và reason riêng |
| Chỉ đo các dòng được publish | Che REJECT/REVIEW khỏi mẫu số | Target/profile coverage và outcome counts |
| Không version Unicode/policy | Kết quả thay theo runtime, khó truy vết | Rule/policy/source snapshot version |
| Ghi raw control vào log | Log forging hoặc lộ dữ liệu | Escape và evidence ref bảo mật |
| Retry lưu thêm kết quả trùng | Dashboard đếm lỗi tăng giả | Khóa idempotent/revision được duyệt |

## 16. Bài tập tình huống

Một pipeline nhập danh bạ và mã khách hàng từ ứng dụng CRM. Có hai trường:

- `display_label_vi`: nhãn **một dòng tiếng Việt**, dùng policy `LABEL_VI_SINGLE_LINE_V1` như mục 8.
- `external_ref`: **định danh có phân biệt ký tự**, gồm chữ/số/dấu gạch theo quy định nguồn. Không được tự sửa ký tự lạ; chỉ trim ASCII SPACE ở đầu/cuối **nếu** nguồn xác nhận đó là nhiễu xuất file; phải kiểm tra collision trước khi dùng làm key.

Tập đầu vào minh họa:

| Row | `display_label_vi` (escaped) | `external_ref` (escaped) |
| --- | --- | --- |
| 1 | `"  Trần  Văn An  "` | `"A-001"` |
| 2 | `"Trần\u00A0Văn An"` | `" A-001 "` |
| 3 | `"Trần\u200BVăn An"` | `"B-002"` |
| 4 | `"Nhóm\tB"` | `"00123"` |
| 5 | `"Dòng 1\nDòng 2"` | `"123"` |
| 6 | `"👩\u200D💻"` | `"C-003"` |
| 7 | `"  "` | `"D-004\u202E"` |

*Các chuỗi được biểu diễn bằng escape để hiển thị ký tự không nhìn thấy. Trong hệ thống thật, input chứa code point tương ứng.*

### Câu hỏi

1. Sau policy `LABEL_VI_SINGLE_LINE_V1`, dòng nào `NORMALIZED`, dòng nào `REVIEW`, và dòng nào có `BLANK_AFTER_NORMALIZATION`?
2. Vì sao `Trần\u00A0Văn An` và `Trần Văn An` có thể trở thành cùng canonical trong nhãn nhưng không tự có nghĩa hai khách hàng là cùng một người?
3. Với `Trần\u200BVăn An`, bạn nên **xóa ZWSP**, **đổi thành SPACE** hay **gắn REVIEW**? Điều kiện nào khiến quyết định thay đổi?
4. Nếu đổi toàn bộ newline trong ghi chú nhiều dòng thành SPACE, hậu quả gì? Hãy đề xuất một policy cho multiline note.
5. Vì sao xóa `U+200D` khỏi chuỗi emoji của dòng 6 có thể làm sai ý nghĩa? Có nên áp chính sách nhãn tiếng Việt một dòng lên mọi tên quốc tế không?
6. Hai raw key `"A-001"` và `" A-001 "` thành cùng canonical khi trim ASCII. Hãy nêu **collision group**, bằng chứng cần giữ và lý do không tự gộp hai khách hàng.
7. Vì sao `"00123"` khác `"123"` khi ID là chuỗi? Tại sao ép sang số nguyên là biến đổi không an toàn?
8. Dòng 7 có ký tự bidi override trong ID. Tại sao cần `REJECT/REVIEW` và ghi code point thay vì “xóa luôn”?
9. Viết SQL PostgreSQL để phát hiện TAB, NBSP, ZWSP theo code point và trả vị trí (1-based), không dựa vào mắt nhìn.
10. Viết Java test cho `Normalizer.Form.NFC` với chữ `a` + dấu `U+0301`; so với `NFKC` và giải thích khi nào compatibility normalization không được phép.
11. Một batch có **1.000 dòng**, gồm **900 UNCHANGED**, **60 NORMALIZED**, **25 REVIEW**, **10 REJECT**, **5 MISSING_INPUT**. Tính tỷ lệ changed và review trên tập **profiled non-null**; giải thích vì sao không tính toàn bộ 1.000 làm mẫu số mà không chú thích.
12. Nếu sau cập nhật policy v2, số nhóm canonical collision tăng từ 1 lên 40, bạn sẽ kiểm tra điều gì trước khi deploy rộng rãi? Đề xuất cơ chế rollback.

### Đáp án định hướng

- Theo policy nhãn một dòng: dòng **1, 2, 4, 5** được chuẩn hóa khi khoảng trắng/newline được thay theo quy tắc; **dòng 3 và 6 REVIEW** vì có `U+200B` hoặc `U+200D`; dòng **7** thành chuỗi rỗng sau trim và phải kích hoạt rule completeness `BLANK_AFTER_NORMALIZATION`. Với trường **ghi chú nhiều dòng**, không được dùng cùng policy làm mất LF.
- Hai nhãn cùng canonical chỉ là **chuẩn hóa biểu diễn**, không phải xác nhận identity; cần ID/bằng chứng hợp nhất.
- Với ZWSP chưa có quyền giải thích ngữ nghĩa, **REVIEW** là an toàn; khi chủ sở hữu xác nhận nó chỉ là nhiễu với field cụ thể, có thể định nghĩa mapping có version.
- Key `A-001` sau trim có **hai raw variant**, cần lưu `source_row_refs` và kiểm tra uniqueness; `00123`/`123` vẫn phải khác nếu ID phân biệt số 0 đầu.
- Bidi override có thể làm chuỗi trông khác thứ tự thực và gây nhầm khóa; không sửa âm thầm dữ liệu định danh.
- Tập đã profile non-null có `900+60+25+10=995` dòng; tỷ lệ changed `60/995≈6,03%`, review `25/995≈2,51%`. `5` dòng missing input cần báo ở completeness/coverage riêng.
- Khi tăng collision sau v2, so phạm vi khóa, loại dấu cách mới, source/tenant, uniqueness, FK, raw-vs-canonical và downstream behavior; chưa nên backfill phá khóa hiện hữu nếu chưa có owner approval/rollback.

## Checklist trước khi triển khai chuẩn hóa

- [ ] Xác định loại trường, mục đích, ngôn ngữ/script, mức bảo mật và người sở hữu policy.
- [ ] Phân biệt raw bytes, Unicode code points, UTF-16 code units và grapheme clusters.
- [ ] Kiểm tra decoding/UTF-8 ở ingress; phát hiện NUL trước khi nạp PostgreSQL `text`.
- [ ] Profile ASCII whitespace, NBSP/NARROW NBSP, tab, CRLF, ZWSP/ZWJ/ZWNJ, bidi controls và format chars.
- [ ] Không mặc định mọi ký tự vô hình đều không có ý nghĩa; giữ dấu kết hợp và emoji sequence hợp lệ.
- [ ] Định nghĩa mapping cụ thể theo field; không dùng một `trim()+regex` cho mọi cột.
- [ ] Phân biệt single-line label, multiline note, free-form international name và machine identifier.
- [ ] Chọn NFC/NFKC theo hợp đồng, ghi policy/Unicode/runtime version khi cần.
- [ ] Đánh dấu `REVIEW`/`REJECT` cho ký tự rủi ro thay vì âm thầm loại.
- [ ] Giữ raw bất biến, canonical dẫn xuất, reason codes, evidence refs và thời điểm đánh giá.
- [ ] Kiểm tra idempotence/determinism, test các trường hợp có dấu và không nhìn thấy.
- [ ] Đo va chạm canonical key trước khi join/merge và bảo vệ uniqueness/foreign key.
- [ ] Bảo vệ dữ liệu nhạy cảm trong logs, dashboard và kho evidence; escape khi hiển thị.
- [ ] Đếm outcome theo mẫu số rõ ràng, công bố profile coverage và missing input.
- [ ] Dùng cùng test fixtures cho PostgreSQL và Java để tránh canonical khác nhau.
- [ ] Triển khai theo shadow/dry run, theo dõi thay đổi, có rollout/rollback có version.
- [ ] Không xóa kết quả lỗi cũ sau remediation; lưu lịch sử và re-evaluate snapshot mới.

## Ghi nhớ

**Chuẩn hóa khoảng trắng, ký tự điều khiển và ký tự vô hình** chỉ đáng tin khi có **chính sách theo trường**, không phải một lệnh xóa ký tự không nhìn thấy. SPACE, NBSP, TAB và CRLF có thể được ánh xạ trong **nhãn một dòng** nếu nghiệp vụ cho phép; ZWSP, ZWJ, ZWNJ, bidi controls và dấu kết hợp cần được hiểu theo **ngôn ngữ và mục đích sử dụng** trước khi biến đổi. Phải **giữ raw**, kiểm soát decoder, version hóa quy tắc, đo **changed/review/collision** với mẫu số rõ ràng và cách ly trường hợp chưa đủ căn cứ. Trong **DATA_QUALITY**, SQL và Java giúp phát hiện và chuẩn hóa biểu diễn, nhưng sự đúng đắn nghiệp vụ nằm ở việc **không vô tình đổi định danh, không xóa thông tin có nghĩa và không đánh mất bằng chứng để kiểm toán hoặc phục hồi**.
