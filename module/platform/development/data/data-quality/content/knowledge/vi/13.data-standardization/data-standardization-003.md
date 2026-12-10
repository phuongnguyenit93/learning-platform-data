# Chuẩn hóa Unicode và bảo toàn ý nghĩa văn bản

## 1. Cùng chữ hiển thị nhưng khác biểu diễn mã điểm

Một pipeline bán hàng trong module **DATA_QUALITY** nhận tên sản phẩm từ hai nguồn:

| Bản ghi | Người dùng nhìn thấy | Biểu diễn bên trong |
|---|---|---|
| `p01` | **Cà phê** | Dùng chữ `à` và `ê` dựng sẵn (*precomposed*). |
| `p02` | **Cà phê** | Dùng `a` + dấu huyền kết hợp, `e` + dấu mũ kết hợp (*decomposed*). |

Hai tên có thể nhìn như nhau nhưng phép so sánh byte hoặc mã điểm cho kết quả khác nhau. Khi data profiling, JOIN, GROUP BY hoặc tìm kiếm, hệ thống có nguy cơ đếm trùng tên, chia một nhóm thành hai nhóm hoặc không khớp tham chiếu. Tuy nhiên, giải pháp **không** phải xóa toàn bộ dấu tiếng Việt, vì **Ma** khác **Má**, **ban** khác **bán**, **năm** khác **nam**.

**Chuẩn hóa Unicode** (*Unicode normalization*) đưa các cách biểu diễn được Unicode xác nhận là tương đương về dạng mã điểm về một hình thức thống nhất. **Bảo toàn ý nghĩa văn bản** nghĩa là mọi phép sửa thêm phải dựa trên ngữ cảnh trường và quy tắc nghiệp vụ: không tự bỏ dấu, gộp chữ nhìn giống nhau, sửa mã định danh hay loại mọi ký tự không nhìn thấy.

Trong chương **Chuẩn hóa dữ liệu**, kỹ thuật này hỗ trợ sáu chiều chất lượng:

- **Đầy đủ:** trường có nội dung thật hay chỉ là khoảng trắng/ký tự không hợp lệ?
- **Hợp lệ:** encoding, mã điểm, loại chữ và ký tự có thuộc contract?
- **Chính xác:** văn bản đã chuẩn hóa có phản ánh đúng tên, địa chỉ, chứng từ thực tế?
- **Nhất quán:** các biểu diễn canonical-equivalent có được xử lý đồng nhất?
- **Duy nhất:** chuẩn hóa có tạo va chạm khóa hoặc gây gộp nhầm thực thể?
- **Kịp thời:** lỗi decode, review và quarantine có làm trễ pipeline hoặc xuất bản?

Một tên chuẩn NFC **không chứng minh** tên đó đúng thực tế; hai dòng có cùng tên NFC **không chứng minh** là cùng một sản phẩm. Cần giữ các phép đo và bằng chứng riêng cho mỗi chiều chất lượng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt UTF-8, Unicode code point, dấu kết hợp, code unit và grapheme.
2. Giải thích NFC/NFD và sự khác biệt với NFKC/NFKD; hiểu nguy cơ thay nghĩa.
3. Giữ nguyên dấu tiếng Việt, emoji và nội dung đa ngôn ngữ khi chuẩn hóa.
4. Thiết kế chính sách riêng cho tên hiển thị, mã nghiệp vụ, địa chỉ, email và search key.
5. Phát hiện dấu cách NBSP, ký tự vô hình, bidi control, replacement character, invalid UTF-8 và canonical collision.
6. Thực hành PostgreSQL/Java 17, ghi lineage, kiểm tra hậu chuẩn hóa, tính metric và áp quality gate.

## 2. UTF-8, code point và grapheme: ba chuyện khác nhau

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Unicode code point** | Mã số được cấp cho một đơn vị Unicode. | `U+0061` là `a`; `U+0300` là dấu huyền kết hợp. |
| **UTF-8** | Cách encode mã điểm thành các byte để truyền/lưu. | Chữ có dấu có thể chiếm nhiều byte. |
| **Combining mark** | Mã điểm dấu kết hợp với ký tự khác. | `U+0061 U+0300` tạo chữ `à` khi hiển thị. |
| **Normalization** | Chuẩn hóa cách biểu diễn theo quan hệ tương đương của Unicode. | NFC ghép `a + U+0300` thành `à`. |
| **Grapheme cluster** | Đơn vị người dùng thường cảm nhận như một ký tự. | `à` hoặc emoji `👩‍💻`. |

```text
U+00E0                 à           một code point dựng sẵn
U+0061 U+0300          a + ◌̀      hai code points

NFC("a" + U+0300)  =  "à"
NFD("à")          =  "a" + U+0300
```

**UTF-8 không đồng nghĩa với NFC.** Hai chuỗi đều được mã hóa UTF-8 hợp lệ vẫn có thể khác dạng normalization. Đổi UTF-8 sang UTF-16 cũng không phải normalization; đó là đổi biểu diễn byte/code unit của các mã điểm.

### 2.1. Một ký tự hiển thị không nhất thiết là một mã điểm

Emoji **👩‍💻** được tạo từ nhiều mã điểm, gồm emoji người, **ZERO WIDTH JOINER U+200D** và biểu tượng máy tính. Nếu một hàm làm sạch xóa toàn bộ ký tự “zero width”, hình ảnh/ý nghĩa emoji có thể thay đổi.

Trong tiếng Việt, dấu thanh và các dấu mũ, móc, trăng có thể tạo những cụm gồm nhiều code points. Không cắt chuỗi tùy tiện theo byte hoặc từng code point nếu yêu cầu là giới hạn số **grapheme** người dùng nhìn thấy.

### 2.2. Độ dài phụ thuộc đơn vị đo

- PostgreSQL `octet_length(text)` đếm byte.
- PostgreSQL `char_length(text)` đếm ký tự theo cách biểu diễn mã điểm, **không** đếm grapheme.
- Java `String.length()` đếm UTF-16 **code units**, không phải Unicode code points.
- Java `String.codePointCount(...)` đếm code points nhưng vẫn không phải số grapheme.

Ví dụ emoji `👩‍💻` thường được người dùng xem như **một grapheme** nhưng có **ba code points** và Java `String.length()` bằng **5 UTF-16 code units**. Vì thế, yêu cầu “tối đa 30 ký tự” phải nói rõ đo bằng byte, code point, grapheme hay đơn vị UI.

## 3. Bốn dạng Unicode normalization

| Dạng | Nguyên tắc | Công dụng | Rủi ro |
|---|---|---|---|
| **NFC** | Phân rã **canonical** rồi tổ hợp lại theo Unicode. | Dạng lưu/so sánh văn bản hiển thị phổ biến. | Không sửa mọi khác biệt chính tả hoặc visual lookalikes. |
| **NFD** | Phân rã **canonical** thành ký tự cơ sở và dấu. | Xử lý chuyên biệt khi cần thành phần chữ. | Xóa dấu sau NFD sẽ làm mất nghĩa. |
| **NFKC** | Phân rã **compatibility** rồi tổ hợp lại. | Một số search/identifier policy đã phê duyệt. | Có thể đồng nhất những ký hiệu vốn có nghĩa khác. |
| **NFKD** | Phân rã **compatibility** và giữ dạng phân rã. | Phân tích chuyên biệt có kiểm soát. | Nguy cơ mất ngữ nghĩa như NFKC, thêm dấu kết hợp. |

### 3.1. Canonical equivalence

Ví dụ `Cà phê` dựng sẵn và `Ca` + dấu huyền, `phe` + dấu mũ là hai cách biểu diễn có **canonical equivalence**. Chuẩn NFC giúp có một canonical text nhất quán mà vẫn giữ nguyên **dấu huyền và dấu mũ**.

### 3.2. Compatibility equivalence có thể đổi nội dung

```text
NFKC("①")  -> "1"       vòng tròn biến mất
NFKC("²")  -> "2"       chỉ số trên thành chữ số thường
NFKC("Ａ") -> "A"       chữ Latin fullwidth thành dạng thường
```

Các phép đổi này có thể hữu ích cho một **search key dẫn xuất**, nhưng không mặc định phù hợp với câu hỏi trắc nghiệm, biểu thức hóa học, ký hiệu toán học, tên sản phẩm, chứng từ hoặc mã phiên bản. Một số khoảng trắng đặc biệt (ví dụ NBSP) cũng có compatibility mapping; không dùng NFKC làm thao tác “xóa mọi vấn đề Unicode”.

### 3.3. Tính idempotent không đồng nghĩa đảo ngược được

\[
\operatorname{NFC}(\operatorname{NFC}(s))
= \operatorname{NFC}(s)
\]

Chạy NFC lần thứ hai không tiếp tục thay đổi kết quả NFC. Đây là thuộc tính cần thiết cho replay/idempotency, nhưng không có nghĩa có thể suy ra **chuỗi mã điểm hoặc byte gốc** từ bản đã chuẩn hóa. Muốn kiểm toán, phải lưu raw (và khi cần thì tham chiếu đến byte nguồn).

**Nguyên tắc mặc định trong bài:** dùng **NFC** cho tên hiển thị khi phù hợp; mọi phép trim/case/NFKC/bỏ dấu phải là quyết định **riêng theo field**, có version, kiểm thử và owner.

## 4. Tiếng Việt: dấu là nghĩa, không phải nhiễu

### 4.1. Không tự gộp các từ khác nghĩa

| Chuỗi A | Chuỗi B | Được NFC gộp không? | Giải thích |
|---|---|---|---|
| `Ma` | `Má` | **Không** | Dấu sắc làm khác nghĩa. |
| `ban` | `bán` | **Không** | Khác dấu thanh và từ vựng. |
| `nam` | `năm` | **Không** | Khác chữ và nghĩa. |
| `Da` | `Đa` | **Không** | `D` và `Đ` là chữ khác nhau. |
| `Cà phê` dựng sẵn | `Cà phê` phân rã | **Có** | Khác biểu diễn canonical, không khác nội dung. |

Một hệ thống tìm kiếm không dấu có thể phục vụ **gợi ý** khi người dùng gõ thiếu dấu, nhưng khóa tìm kiếm đó không được âm thầm thay thế **tên người, tên pháp lý, địa chỉ gốc hoặc mã định danh**.

### 4.2. Khác vị trí dấu trong chính tả không luôn là normalization

Ví dụ `hoà` và `hòa` đôi khi được người đọc liên hệ với các quy ước đặt dấu khác nhau, nhưng **NFC không tự biến chúng thành cùng chuỗi**. Đây không phải một cặp chỉ khác vì cùng một ký tự được dựng sẵn hay phân rã. Nếu nghiệp vụ muốn thống nhất cách đặt dấu:

1. Phải có quy tắc chính tả tiếng Việt được duyệt và bộ từ/cặp test.
2. Phải xác định phạm vi: tên địa danh, nội dung tìm kiếm hay tên người do người đó tự khai?
3. Không áp dụng sửa chính tả vào trường định danh nếu chưa được ủy quyền.
4. Giữ cả `raw_text`, `nfc_text` và nếu có thì `orthography_version`.

**NFC không phải bộ sửa lỗi chính tả.** Một chuỗi chuẩn NFC vẫn có thể đánh sai tên, sai dấu thanh hoặc sai ngữ nghĩa.

### 4.3. Case conversion là bước khác

`Đà Nẵng` và `ĐÀ NẴNG` có thể nên khớp khi tìm kiếm, nhưng quy tắc hoa/thường không phải dạng NFC. `String.toLowerCase(Locale.ROOT)` của Java không hoàn toàn tương đương với Unicode full case folding; PostgreSQL `lower(...)` còn phụ thuộc các quy ước locale/collation. Không bảo đảm cách so khớp case-insensitive giống nhau ở mọi runtime nếu chưa có golden tests.

Với mã `AbC-01` và `ABC-01`, không tự chuyển chữ nếu contract **phân biệt hoa/thường**. Với một số phần của email, URL hay tên miền, quy tắc chuẩn hóa phải dựa trên **chuẩn riêng của thành phần**, không thể lowercase toàn bộ chuỗi tùy tiện.

## 5. Khoảng trắng đặc biệt, ký tự vô hình và visual confusables

| Mã điểm | Tên hoặc biểu hiện | Cách xử lý có trách nhiệm |
|---|---|---|
| `U+0020` | Space ASCII. | Có thể trim ở biên nếu field policy cho phép. |
| `U+00A0` | Non-breaking space (NBSP). | Cảnh báo hoặc giữ theo ngữ cảnh; không mặc định đổi thành space thường. |
| `U+200B` | Zero-width space. | Thường đáng review trong mã nghiệp vụ; có thể có vai trò ở một số ngôn ngữ. |
| `U+200D` | Zero-width joiner (ZWJ). | Có thể cần thiết với emoji và hệ chữ; **không xóa toàn cục**. |
| `U+FEFF` | BOM/zero-width no-break space trong ngữ cảnh. | Phân biệt BOM ở đầu dữ liệu byte với ký tự trong nội dung. |
| `U+202E` | Right-to-left override. | Có thể đổi thứ tự hiển thị; kiểm soát đặc biệt trong mã và log. |
| `U+FFFD` | Replacement character. | Có thể là dấu hiệu decode lỗi trước đó; xem raw bytes và provenance. |
| `U+0300`… | Các dấu kết hợp. | Không xóa toàn bộ combining marks; sẽ mất dấu tiếng Việt. |

### 5.1. Khóa có ký tự “không nhìn thấy”

```text
ABCD-01            Không có ký tự vô hình
AB<U+200B>CD-01    Có ZERO WIDTH SPACE sau chữ B
```

Hai chuỗi có thể giống nhau khi nhìn màn hình nhưng **không phải cùng một ID hợp lệ** nếu hợp đồng chỉ cho phép ASCII. Nếu tự xóa U+200B, hệ thống có thể biến một bản ghi không đáng tin thành `ABCD-01` thật đang thuộc bản ghi khác, gây va chạm uniqueness hoặc sửa sai referential integrity.

Đúng hơn là **FAIL ở rule identifier allowlist**, quarantine và truy lại nguồn. Muốn có chức năng sửa lỗi, cần một bước mapping được phê duyệt, lưu giá trị trước/sau, không sửa khóa âm thầm.

### 5.2. Confusables không được NFC đồng nhất

Một số ký tự ở bảng chữ khác nhau có hình dạng gần giống Latin `a`, `o` hoặc `e` nhưng code point khác. NFC không phải thuật toán phát hiện mọi **homoglyph/confusable**. Trong tên đa ngôn ngữ, những chữ này có thể hoàn toàn hợp lệ; trong SKU, tài khoản, khóa phân quyền hoặc mã tài chính, chúng có thể tạo nhầm lẫn và rủi ro bảo mật.

Sử dụng policy về **script/allowlist theo trường**, cảnh báo và đối chiếu identity có bằng chứng. Không thay thế quyết định danh tính bằng “hai chuỗi trông gần giống nhau”.

## 6. Chính sách chuẩn hóa phải theo loại trường

| Trường | Policy minh họa | Điều không nên làm |
|---|---|---|
| **Tên người** | Giữ raw, tạo bản NFC; kiểm tra dấu/ký tự đặc biệt theo ngữ cảnh. | Bỏ dấu, ép NFKC hoặc gộp hai người theo tên. |
| **Tên sản phẩm** | NFC; trim space ASCII hai biên nếu owner duyệt. | Xóa ký hiệu có nghĩa, gộp SKU dựa trên tên. |
| **Địa chỉ** | NFC; kiểm tra khoảng trắng có version và owner. | Thay số nhà, dấu hoặc thứ tự từ không có chứng cứ. |
| **Mô tả tự do** | Cho phép rich text, emoji, ZWJ; giữ bản gốc. | Xóa mọi ký tự zero-width hoặc dấu kết hợp. |
| **Mã nghiệp vụ ASCII** | Allowlist `[A-Z0-9_-]` theo contract; không tự sửa. | Trim, xóa ký tự vô hình, đổi case trước validation. |
| **Search key** | Cột dẫn xuất riêng từ NFC, có tùy chọn case/accent theo policy. | Dùng nó làm khóa unique hoặc giá trị pháp lý. |
| **Email/URL/tên miền** | Parse và chuẩn hóa từng thành phần đúng chuẩn lĩnh vực. | Lowercase/NFKC cả chuỗi như một trường tên tự do. |
| **Chữ ký/chứng từ** | Bảo toàn raw bytes, xác minh signature theo contract. | Chuẩn hóa trước khi so chữ ký/hash của byte gốc. |

**Ví dụ rule catalog mang tính mô tả, không phải tự chạy:**

```yaml
policy_id: catalog-product-display-name
normalization_version: "2026-12-v1"
dataset: staging_product_names
field: product_name_raw
canonical_form: NFC
trim_ascii_edges: true
case_conversion: none
remove_diacritics: false
compatibility_normalization: false
on_replacement_character: manual_review
on_zero_width_space: manual_review
on_nbsp: manual_review
on_bidi_override: quarantine
retain_raw: true
publish_requires_review_resolved: true
owner: "Đội quản trị danh mục"
approval_status: APPROVED
```

**Lưu ý:** `source_product_id` phải có **chính sách riêng**. Không sao chép policy xử lý tên sản phẩm để tự sửa mã định danh.

## 7. Pipeline bảo toàn raw và bằng chứng biến đổi

Để audit và reproducibility, lưu tách:

| Dữ liệu | Vai trò |
|---|---|
| `raw_bytes_ref` hoặc checksum có phân quyền | Kiểm tra encoding nguồn nếu phát sinh lỗi decode. |
| `raw_text` | Chuỗi sau giải mã có kiểm soát, không bị ghi đè. |
| `normalized_display_text` | Văn bản NFC/trim đã được chấp thuận theo field. |
| `search_key` | Giá trị dẫn xuất chỉ cho tìm kiếm, không phải ID. |
| `source_system`, `ingest_row_id`, `source_record_id` | Khóa truy vết dữ liệu. |
| `normalization_version`, `rule_version` | Phiên bản logic biến đổi và đánh giá. |
| `reason_code`, `review_state` | Loại rủi ro và quyết định xử lý. |
| `run_id`, `checked_at`, `approved_by` | Truy vết run, kiểm tra và phê duyệt ngoại lệ. |

```mermaid
flowchart TD
    A["Bytes nguồn + manifest"] --> B["Strict UTF-8 decode"]
    B -->|Lỗi| C["Quarantine + INVALID_ENCODING"]
    B -->|Đạt| D["Lưu raw text + checksum/provenance"]
    D --> E["Field policy / profiling / ký tự đáng ngờ"]
    E --> F["NFC + biến đổi bổ sung đã duyệt"]
    F --> G{"Cần review hoặc quarantine?"}
    G -->|Có| H["Owner review / không tự sửa mất nghĩa"]
    G -->|Không| I["Publish canonical display có version"]
    I --> J["Optional search key riêng"]
    J --> K["Post-normalization DQ: uniqueness/consistency"]
    H --> L["Metrics + quality gate + replay"]
    C --> L
    K --> L
```

### 7.1. Strict decoding trước khi normalize

Một số decoder mặc định **thay byte UTF-8 không hợp lệ bằng U+FFFD (�)**. Sau khi byte lỗi đã bị thay, NFC không thể biết mã gốc là gì. Nếu nhận bản text có U+FFFD, nó có thể là ký tự thực sự được gửi hoặc dấu lỗi do decoder upstream; cần xem byte và log nguồn.

Quy trình phù hợp:

1. Nắm encoding do nguồn cam kết, không đoán tùy tiện theo từng batch.
2. Decode theo chế độ **báo lỗi** với byte bị hỏng, không silently replace.
3. Giữ checksum/reference raw bytes được phân quyền.
4. Ghi `INVALID_UTF8` hoặc `UNMAPPABLE_INPUT` và quarantine payload không decode được.
5. Chỉ xử lý NFC khi đã có chuỗi Unicode hợp lệ, có provenance.

PostgreSQL dùng database UTF8 bảo đảm cột `text` chứa biểu diễn mà server chấp nhận; việc nhìn cột này **không chứng minh** byte gốc từ đối tác từng hợp lệ. Kiểm soát byte phải ở ingestion.

### 7.2. Đặt đúng tên các phép biến đổi

- **Canonical normalization:** NFC/NFD.
- **Compatibility normalization:** NFKC/NFKD, có thể đổi ký hiệu.
- **Whitespace normalization:** trim/gộp dấu cách, có thể đổi bố cục.
- **Case mapping:** đổi hoa/thường theo quy tắc/ngôn ngữ.
- **Transliteration/diacritic removal:** có thể làm mất thông tin và nghĩa.
- **Orthographic correction:** sửa chính tả, cần nguồn tham chiếu/owner.
- **Entity resolution:** quyết định hai tên có thuộc một người/sản phẩm, cần bằng chứng ngoài chữ.

Không gộp tất cả vào một bước `cleanText()` vì sẽ mất khả năng biết thay đổi nào gây collision hoặc hỏng dữ liệu.

## 8. Bộ dữ liệu thực hành: 12 chuỗi, bốn trường hợp cần xem xét

Giả sử `product_name_raw` là **tên hiển thị**, không phải SKU. Policy dùng NFC và cho phép trim **space ASCII ở biên**; các ký tự đặc biệt được review thay vì tự xóa.

| Dòng | Raw / biểu diễn | Vấn đề hoặc đặc điểm | Quyết định đào tạo |
|---|---|---|---|
| `p01` | `Cà phê` dựng sẵn | Đã ở NFC. | `ACCEPT_UNCHANGED`. |
| `p02` | `Ca + U+0300, phe + U+0302` | Canonically equivalent với p01. | `ACCEPT_NFC_CHANGED`. |
| `p03` | `Cà + U+00A0 + phê` | NBSP giữa hai từ. | `REVIEW_NBSP`. |
| `p04` | `Ma` | Chữ không dấu; có nghĩa khác p05. | `ACCEPT_UNCHANGED`. |
| `p05` | `Má` | Dấu sắc cần được giữ. | `ACCEPT_UNCHANGED`. |
| `p06` | `hoà` | Khác cách đặt dấu với p07. | `ACCEPT_UNCHANGED` theo NFC. |
| `p07` | `hòa` | Không tự đồng nhất với p06. | `ACCEPT_UNCHANGED` theo NFC. |
| `p08` | `AB + U+200B + CD-01` | Zero-width space giữa chuỗi có vẻ giống mã. | `REVIEW_ZWSP`. |
| `p09` | `①` | NFKC sẽ đổi thành `1`. | `REVIEW_COMPATIBILITY`. |
| `p10` | `👩‍💻` | Emoji có ZWJ có ý nghĩa. | `ACCEPT_UNCHANGED`. |
| `p11` | `Nguy + U+FFFD + n` | Replacement character đáng ngờ. | `REVIEW_REPLACEMENT`. |
| `p12` | `"  Cà phê  "` | Space ASCII ở hai biên. | `ACCEPT_ASCII_TRIM` theo policy. |

Từ 12 dòng:

- **8 dòng được chấp nhận** (`p01, p02, p04, p05, p06, p07, p10, p12`).
- **4 dòng cần review** (`p03, p08, p09, p11`).
- **1 dòng thay đổi do NFC thuần** (`p02`).
- **1 dòng chỉ thay đổi vì trim ASCII bổ sung** (`p12`).
- `p01`, `p02` và `p12` có thể tạo cùng tên hiển thị sau NFC+trim, nhưng **không được tự kết luận ba dòng là cùng một sản phẩm**.

Một ký tự cần review **không tự động là lỗi**. Ví dụ ký tự khoanh tròn `①` có thể là một nhãn hợp lệ trong một giáo trình; ở đây nó được review vì có nguy cơ đổi nghĩa nếu downstream dùng compatibility normalization sai mục đích.

## 9. PostgreSQL: quan sát NFC, NFKC và dấu hiệu rủi ro

PostgreSQL có hàm `normalize(text, form)` trong môi trường hỗ trợ Unicode normalization, với database encoding **UTF8**. Kiểm tra version/encoding PostgreSQL triển khai thực tế trước khi sử dụng; không giả định một môi trường DB cũ đều hỗ trợ.

### 9.1. Dữ liệu `VALUES` chạy độc lập

Cú pháp PostgreSQL `U&'...'` biểu diễn mã điểm bằng escape dạng `\0300`, `\0302`, `\00A0` v.v. Nhờ đó người đọc có thể phân biệt ký tự không hiển thị dù văn bản trên màn hình rất giống nhau.

```sql
WITH sample(row_id, raw_text) AS (
    VALUES
        ('p01', 'Cà phê'::text),
        ('p02', U&'Ca\0300 phe\0302'),
        ('p03', U&'Cà\00A0phê'),
        ('p04', 'Ma'::text),
        ('p05', 'Má'::text),
        ('p06', 'hoà'::text),
        ('p07', 'hòa'::text),
        ('p08', U&'AB\200BCD-01'),
        ('p09', U&'\2460'),
        ('p10', '👩‍💻'::text),
        ('p11', U&'Nguy\FFFDn'),
        ('p12', '  Cà phê  '::text)
),
forms AS (
    SELECT
        row_id, raw_text,
        normalize(raw_text, NFC) AS nfc_text,
        normalize(raw_text, NFKC) AS nfkc_text,
        normalize(BTRIM(raw_text), NFC) AS proposed_display_text
    FROM sample
),
profiled AS (
    SELECT f.*,
        (raw_text COLLATE "C") IS DISTINCT FROM
            (nfc_text COLLATE "C") AS nfc_changed,
        (raw_text COLLATE "C") IS DISTINCT FROM
            (BTRIM(raw_text) COLLATE "C") AS ascii_trim_changed,
        (nfc_text COLLATE "C") IS DISTINCT FROM
            (nfkc_text COLLATE "C") AS compatibility_sensitive,
        CASE
            WHEN POSITION(U&'\FFFD' IN raw_text) > 0
                THEN 'REPLACEMENT_CHARACTER'
            WHEN POSITION(U&'\202E' IN raw_text) > 0
                THEN 'BIDI_OVERRIDE'
            WHEN POSITION(U&'\FEFF' IN raw_text) > 0
                THEN 'BOM_IN_TEXT'
            WHEN POSITION(U&'\200B' IN raw_text) > 0
                THEN 'ZERO_WIDTH_SPACE'
            WHEN POSITION(U&'\00A0' IN raw_text) > 0
                THEN 'NBSP_PRESENT'
            WHEN (nfc_text COLLATE "C") IS DISTINCT FROM
                 (nfkc_text COLLATE "C")
                THEN 'COMPATIBILITY_SENSITIVE'
            ELSE 'OK'
        END AS primary_review_reason
    FROM forms AS f
)
SELECT
    row_id, raw_text, nfc_text, proposed_display_text,
    nfc_changed, ascii_trim_changed, compatibility_sensitive,
    primary_review_reason,
    CASE
        WHEN primary_review_reason <> 'OK'
            THEN 'REVIEW'
        WHEN nfc_changed OR ascii_trim_changed
            THEN 'ACCEPT_TRANSFORMED'
        ELSE 'ACCEPT_UNCHANGED'
    END AS workflow_decision
FROM profiled
ORDER BY row_id;
```

### 9.2. Đọc đúng kết quả

1. `p02` có `nfc_changed = true`, vì NFC chuyển chữ phân rã về biểu diễn dựng sẵn. `p01` và `p02` có cùng `nfc_text`.
2. `p03` có `NBSP_PRESENT`. Dù một số compatibility mapping có thể làm NBSP giống space thường, policy **không** tự áp NFKC để “sửa” chuỗi này.
3. `p08` có `ZERO_WIDTH_SPACE`, nhưng **p10** có ZWJ của emoji không bị đánh lỗi bởi điều kiện ZWSP; hai mã điểm khác nhau và có vai trò khác.
4. `p09` có `COMPATIBILITY_SENSITIVE`. Kết quả `nfkc_text` chỉ phục vụ quan sát; không thay `①` bằng `1` trong bản xuất bản.
5. `p11` có `REPLACEMENT_CHARACTER`, cần kiểm tra nguồn và byte gốc.
6. `p12` được trim ở biên theo contract, nhưng `nfc_changed = false` nếu chuỗi gốc đã là NFC. Tách chỉ số NFC transformation khỏi chỉ số trim.
7. `COLLATE "C"` được dùng trong **phép so code-level** để tránh các quy tắc collation tìm kiếm ảnh hưởng việc phát hiện biểu diễn khác nhau. Đây **không** phải một chính sách sắp xếp tiếng Việt cho giao diện.

**Không xóa mọi combining mark:** `NFD('Má')` chứa chữ cơ sở và dấu sắc; nếu loại toàn bộ dấu kết hợp sẽ được `Ma`, là **một từ khác**. NFC không làm điều đó.

### 9.3. Khác nhau giữa “biến đổi Unicode” và “tìm kiếm không dấu”

`normalize('Má', NFC)` vẫn là `Má`. Một thuật toán bỏ dấu là một bước khác, có thể tạo search key để mở rộng tìm kiếm, nhưng không được dùng trực tiếp làm khóa `UNIQUE` cho tên hoặc bằng chứng hai người/sản phẩm cùng thực thể. Nếu business yêu cầu so sánh không phân biệt dấu, lưu cả **giá trị gốc** và **khóa tra cứu dẫn xuất** kèm policy version.

## 10. PostgreSQL trên dữ liệu pipeline thật

Giả sử bảng có cấu trúc:

```text
staging_product_names(
  batch_id          text,
  ingest_row_id     text,
  source_system     text,
  source_product_id text,
  product_name_raw  text,
  ingested_at       timestamptz
)
```

**Grain đầu vào:** một receipt/record trong batch; `ingest_row_id` là ID kỹ thuật. `source_product_id` là mã từ nguồn và phải được kiểm tra theo contract riêng. Chưa được giả định các dòng có cùng tên là cùng sản phẩm hoặc các dòng cùng source ID thuộc cùng một version.

### 10.1. Sinh bản tên đề xuất và gắn kết quả quality rule

```sql
WITH scoped AS (
    SELECT batch_id, ingest_row_id,
           source_system, source_product_id,
           product_name_raw
    FROM staging_product_names
    WHERE batch_id = :batch_id
),
classified AS (
    SELECT s.*,
        normalize(BTRIM(product_name_raw), NFC)
            AS proposed_display_name,
        CASE
            WHEN ingest_row_id IS NULL
              OR source_system IS NULL
              OR source_product_id IS NULL
                THEN 'INVALID_RECORD_KEY'
            WHEN product_name_raw IS NULL
                THEN 'MISSING_RAW_NAME'
            WHEN BTRIM(product_name_raw) = ''
                THEN 'EMPTY_NAME_AFTER_APPROVED_TRIM'
            WHEN POSITION(U&'\FFFD' IN product_name_raw) > 0
                THEN 'REPLACEMENT_CHARACTER'
            WHEN POSITION(U&'\202E' IN product_name_raw) > 0
                THEN 'BIDI_OVERRIDE'
            WHEN POSITION(U&'\FEFF' IN product_name_raw) > 0
                THEN 'BOM_IN_TEXT'
            WHEN POSITION(U&'\200B' IN product_name_raw) > 0
                THEN 'ZERO_WIDTH_SPACE'
            WHEN POSITION(U&'\00A0' IN product_name_raw) > 0
                THEN 'NBSP_PRESENT'
            WHEN (normalize(product_name_raw, NFKC)
                    COLLATE "C") IS DISTINCT FROM
                 (normalize(product_name_raw, NFC)
                    COLLATE "C")
                THEN 'COMPATIBILITY_SENSITIVE'
            ELSE 'OK'
        END AS reason_code
    FROM scoped AS s
)
SELECT
    batch_id, ingest_row_id, source_system,
    source_product_id, product_name_raw,
    CASE
        WHEN reason_code = 'OK'
            THEN proposed_display_name
        ELSE NULL
    END AS publishable_display_name,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN (
            'MISSING_RAW_NAME',
            'EMPTY_NAME_AFTER_APPROVED_TRIM',
            'INVALID_RECORD_KEY'
        ) THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS dq_outcome,
    reason_code
FROM classified
ORDER BY ingest_row_id;
```

**Vì sao cần nhiều outcome?**

- `PASS`: bước chuẩn hóa tên đạt policy. Nó không chứng minh tên đúng thực tế hoặc sản phẩm không trùng.
- `FAIL`: vi phạm rõ điều kiện bắt buộc đã công bố, như không có tên hoặc khóa receipt cần thiết.
- `NOT_EVALUATED`: cần kiểm tra bằng chứng ngữ nghĩa/byte nguồn trước khi bảo đảm phép sửa an toàn. Nếu policy **cấm hẳn** ZWSP/bidi control cho một field, một rule validity độc lập cần trả `FAIL`.
- `NOT_APPLICABLE`: dành cho field/record không thuộc phạm vi của rule theo contract (không tự dùng cho lỗi chưa giải quyết).

Phép tính `normalize(...)` trong `classified` chỉ sinh **giá trị đề xuất**; `publishable_display_name` được để null khi chưa được phép xuất bản. Cần lưu raw, reason và review ở bảng kết quả để không biến những dòng này thành dữ liệu mất tích vô cớ.

### 10.2. Va chạm canonical không phải duplicate entity

```sql
WITH canonical AS (
    SELECT
        source_system, source_product_id,
        product_name_raw,
        normalize(BTRIM(product_name_raw), NFC) AS canonical_name
    FROM staging_product_names
    WHERE batch_id = :batch_id
      AND product_name_raw IS NOT NULL
),
variants AS (
    SELECT
        source_system,
        canonical_name COLLATE "C" AS canonical_name,
        COUNT(*) AS received_rows,
        COUNT(DISTINCT
            (product_name_raw COLLATE "C")
        ) AS raw_spelling_variants,
        COUNT(DISTINCT source_product_id)
            AS source_product_ids
    FROM canonical
    GROUP BY source_system, canonical_name COLLATE "C"
)
SELECT *
FROM variants
WHERE raw_spelling_variants > 1
ORDER BY received_rows DESC;
```

Nhóm chứa `p01`, `p02` và `p12` có thể cùng canonical display name nhưng nhiều raw variants. Đó là điểm để kiểm tra **representation consistency**, không phải lệnh xóa các dòng sản phẩm. Muốn xác định hai sản phẩm cùng thực thể cần mã sản phẩm, thuộc tính, nguồn tham chiếu và chính sách identity resolution riêng.

Đừng chọn tên “được gửi nhiều nhất” làm canonical một cách mặc định; dữ liệu sai lặp hàng nghìn lần cũng có thể áp đảo tên đúng. Nguồn ưu tiên và lineage phải được quản trị.

### 10.3. Mã ASCII không được tự “sửa cho khớp”

Giả sử `source_product_id` chỉ được gồm chữ hoa ASCII, chữ số, `_` và `-`:

```sql
SELECT
    ingest_row_id, source_product_id,
    CASE
        WHEN source_product_id IS NULL
           OR source_product_id = ''
            THEN 'MISSING_ID'
        WHEN source_product_id COLLATE "C"
             ~ '^[A-Z0-9_-]+$'
            THEN 'PASS'
        ELSE 'INVALID_ASCII_IDENTIFIER'
    END AS id_check
FROM staging_product_names
WHERE batch_id = :batch_id;
```

Mã `AB<U+200B>CD-01` phải **FAIL**. Không tự loại U+200B hay dùng NFKC để biến mã sai thành mã đã tồn tại. Nếu ID đến từ đối tác cho phép Unicode thật sự, cần chuẩn mã/cho phép script riêng, không áp allowlist ASCII của ví dụ.

## 11. Java 17: strict UTF-8, NFC và chính sách theo field

Java cung cấp `java.text.Normalizer`. Ví dụ sau:

1. Giải mã UTF-8 ở chế độ **REPORT** khi byte lỗi.
2. Phân biệt `DISPLAY_NAME` có thể NFC/trim với `BUSINESS_ID` ASCII allowlist, không tự sửa.
3. Kiểm tra surrogate lẻ khi nhận `String` không đến từ decoder chuẩn.
4. Ghi kết quả, lý do review và mức biến đổi; **không thay raw input tại chỗ**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Objects;

public final class UnicodeTextQuality {
    public enum FieldKind { DISPLAY_NAME, BUSINESS_ID }
    public enum Outcome { PASS, FAIL, NOT_EVALUATED }
    public enum Action { KEEP, NORMALIZE, REVIEW, QUARANTINE }

    public record Policy(
        String version, FieldKind fieldKind,
        boolean trimAsciiEdges
    ) {
        public Policy {
            if (version == null || version.isBlank()
                    || fieldKind == null) {
                throw new IllegalArgumentException(
                    "Missing approved text policy");
            }
        }
    }

    public record Result(
        String rowId, String policyVersion,
        String rawValue, String proposedValue,
        Outcome outcome, Action action, String reasonCode,
        boolean nfcChanged, boolean asciiTrimChanged
    ) {}

    // Decode bytes trước khi tạo canonical String.
    public static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        Objects.requireNonNull(bytes);
        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static boolean validUtf16(String value) {
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i + 1 >= value.length()
                        || !Character.isLowSurrogate(
                            value.charAt(i + 1))) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(ch)) {
                return false;
            }
        }
        return true;
    }

    private static String trimAsciiSpaces(String value) {
        int left = 0;
        int right = value.length();
        while (left < right && value.charAt(left) == ' ') left++;
        while (right > left && value.charAt(right - 1) == ' ') right--;
        return value.substring(left, right);
    }

    private static boolean allowedAsciiId(String value) {
        if (value.isEmpty()) return false;
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (!((ch >= 'A' && ch <= 'Z')
                    || (ch >= '0' && ch <= '9')
                    || ch == '_' || ch == '-')) {
                return false;
            }
        }
        return true;
    }

    private static Result result(
        String rowId, Policy p,
        String raw, String proposed,
        Outcome status, Action action, String reason,
        boolean nfcChanged, boolean trimmed
    ) {
        return new Result(
            rowId, p.version(), raw, proposed, status,
            action, reason, nfcChanged, trimmed);
    }

    public static Result evaluate(
        String rowId, String rawValue, Policy policy
    ) {
        Objects.requireNonNull(policy);
        if (rawValue == null) {
            return result(rowId, policy, null, null,
                Outcome.FAIL, Action.QUARANTINE,
                "MISSING_VALUE", false, false);
        }
        if (!validUtf16(rawValue)) {
            return result(rowId, policy, rawValue, null,
                Outcome.NOT_EVALUATED, Action.QUARANTINE,
                "MALFORMED_UTF16", false, false);
        }

        // Mã nguồn ASCII: validation nguyên văn, không tự trim/NFC.
        if (policy.fieldKind() == FieldKind.BUSINESS_ID) {
            if (!allowedAsciiId(rawValue)) {
                return result(rowId, policy, rawValue, null,
                    Outcome.FAIL, Action.QUARANTINE,
                    "INVALID_ASCII_IDENTIFIER", false, false);
            }
            return result(rowId, policy, rawValue, rawValue,
                Outcome.PASS, Action.KEEP,
                "OK", false, false);
        }

        String nfc = Normalizer.normalize(
            rawValue, Normalizer.Form.NFC);
        String proposed = policy.trimAsciiEdges()
            ? trimAsciiSpaces(nfc) : nfc;
        boolean changedNfc = !nfc.equals(rawValue);
        boolean trimmed = !proposed.equals(nfc);

        if (proposed.isEmpty()) {
            return result(rowId, policy, rawValue, null,
                Outcome.FAIL, Action.QUARANTINE,
                "EMPTY_AFTER_APPROVED_TRIM", changedNfc, trimmed);
        }

        // Cờ review: tuyệt đối không tự xóa ký tự này.
        if (rawValue.indexOf(0xFFFD) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "REPLACEMENT_CHARACTER", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x202E) >= 0
                || rawValue.indexOf(0xFEFF) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "BIDI_OR_BOM_CHARACTER", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x200B) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "ZERO_WIDTH_SPACE", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x00A0) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "NBSP_PRESENT", changedNfc, trimmed);
        }

        // Dùng NFKC chỉ để nhận diện nguy cơ, không xuất bản kết quả.
        String nfkcForReview = Normalizer.normalize(
            nfc, Normalizer.Form.NFKC);
        if (!nfkcForReview.equals(nfc)) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "COMPATIBILITY_SENSITIVE", changedNfc, trimmed);
        }
        if (changedNfc || trimmed) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.PASS, Action.NORMALIZE,
                "APPROVED_CANONICAL_TRANSFORM", changedNfc, trimmed);
        }
        return result(rowId, policy, rawValue, rawValue,
            Outcome.PASS, Action.KEEP,
            "UNCHANGED", false, false);
    }
}
```

### 11.1. Chạy một vài golden cases

```java
class UnicodeExample {
    public static void main(String[] args) {
        var policy = new UnicodeTextQuality.Policy(
            "2026-12-v1",
            UnicodeTextQuality.FieldKind.DISPLAY_NAME,
            true);

        var decomposed = UnicodeTextQuality.evaluate(
            "p02", "Ca\u0300 phe\u0302", policy);
        System.out.println(decomposed.proposedValue());
        // Cà phê
        System.out.println(decomposed.nfcChanged());
        // true

        var accent = UnicodeTextQuality.evaluate("p05", "Má", policy);
        var noAccent = UnicodeTextQuality.evaluate("p04", "Ma", policy);
        System.out.println(
            accent.proposedValue().equals(noAccent.proposedValue()));
        // false, dấu tiếng Việt được giữ.

        var circled = UnicodeTextQuality.evaluate(
            "p09", "①", policy);
        System.out.println(circled.reasonCode());
        // COMPATIBILITY_SENSITIVE, không đổi thành "1".

        var emoji = UnicodeTextQuality.evaluate(
            "p10", "👩‍💻", policy);
        System.out.println(emoji.outcome());
        // PASS; ZWJ trong emoji được giữ.

        var idPolicy = new UnicodeTextQuality.Policy(
            "ascii-id-v1",
            UnicodeTextQuality.FieldKind.BUSINESS_ID,
            false);
        var invalidId = UnicodeTextQuality.evaluate(
            "sku01", "AB\u200BCD-01", idPolicy);
        System.out.println(invalidId.reasonCode());
        // INVALID_ASCII_IDENTIFIER.
    }
}
```

### 11.2. Giới hạn và điều kiện chạy production

1. `decodeUtf8Strict` báo lỗi decode; orchestration phải giữ raw bytes và ghi `INVALID_UTF8`, không thay byte lỗi bằng U+FFFD.
2. Java `String` có thể chứa **surrogate chưa ghép cặp** nếu được tạo sai. `validUtf16` kiểm soát trước khi chuẩn hóa; điều này khác việc chuỗi chứa mã điểm U+FFFD hợp lệ.
3. Java `String.strip()` xử lý Unicode whitespace khác với PostgreSQL `BTRIM` mặc định. Ví dụ cố ý chỉ trim **space U+0020 ở biên** để đồng nhất policy.
4. Java và PostgreSQL có thể dùng phiên bản dữ liệu Unicode khác nhau. Cần chạy **golden corpus cùng input** trên phiên bản JDK/DB thật trước khi công bố tính tương đương ở mọi ký tự.
5. Java `String.length()` không phải số grapheme; UI cần thuật toán tách grapheme nếu giới hạn số “ký tự nhìn thấy”.
6. `Action.REVIEW` là yêu cầu kiểm tra ngữ nghĩa, không phải kết luận mọi ký tự đặc biệt đều sai. Còn `Outcome.NOT_EVALUATED` phải giảm evaluation coverage.
7. Mã trên ghi raw trong `Result` để minh họa lineage; **không log PII** như tên người hoặc địa chỉ thật trên kênh metrics công khai.

## 12. Equality và collation không đồng nghĩa Unicode normalization

Một hệ thống có thể cần các loại so sánh khác nhau:

| Phép so | Câu hỏi |
|---|---|
| **Code-point/binary equality** | Hai chuỗi mã điểm hoặc byte có giống nhau đúng nghĩa kỹ thuật? |
| **Canonical Unicode equality** | Hai chuỗi có giống nhau **sau NFC** không? |
| **Search/locale equality** | Theo quy tắc tìm kiếm và ngôn ngữ, có cho chúng khớp không? |
| **Business identity** | Có đủ bằng chứng rằng hai chuỗi chỉ **cùng người/sản phẩm/địa chỉ** không? |

Hai chuỗi có thể bằng nhau theo search key nhưng không theo canonical text, và hai chuỗi canonical bằng nhau nhưng thuộc hai thực thể khác nhau. PostgreSQL collation có thể tác động tới `ORDER BY`, equality hoặc uniqueness của text tùy cấu hình. `lower(...)` ở SQL và case conversion ở Java có thể khác nhau theo locale/Unicode version; không dùng chúng làm chứng cứ bảo đảm identity nếu chưa kiểm thử.

### 12.1. Tách cột theo chức năng

| Cột | Vai trò | Có nên dùng làm unique key? |
|---|---|---|
| `source_product_id` | ID sản phẩm theo hợp đồng nguồn. | Có thể, khi grain và version xác định. |
| `product_name_raw` | Bằng chứng văn bản nguồn. | Không mặc định. |
| `product_name_nfc` | Tên hiển thị chuẩn biểu diễn. | Không mặc định; nhiều sản phẩm có thể cùng tên. |
| `product_search_key` | Tìm kiếm chịu chính sách case/diacritics. | Không. |
| `normalization_version` | Tái hiện và theo dõi thay đổi phép biến đổi. | Lưu metadata của run/policy. |

Không lấy tên đã bỏ dấu làm khóa duy nhất cho tên người, sản phẩm hay địa chỉ. Đây là phép **tìm kiếm gần đúng**, không phải phép định danh có bằng chứng.

## 13. Đo lường chất lượng và tác động chuẩn hóa

| Chỉ số | Tử số | Mẫu số | Ý nghĩa |
|---|---|---|---|
| **NFC transformation rate** | Dòng raw thay đổi biểu diễn do NFC | Dòng có raw text đủ điều kiện | Không tự gọi thay đổi là lỗi. |
| **Approved transformation rate** | Dòng thay đổi do NFC/trim theo policy | Dòng đã được kiểm tra và chấp nhận | Tác động của policy hiển thị. |
| **Unicode review rate** | Dòng có review ký tự/compatibility | Dòng đã nhận cần kiểm tra | Rủi ro chưa được quyết định. |
| **Invalid encoding rate** | Payload byte không decode theo contract | Mọi payload byte nhận được | Đo lỗi trước khi có text. |
| **Identifier violation rate** | Mã không đạt allowlist đã duyệt | Mã phải kiểm tra | Phát hiện nguy cơ join/key. |
| **Canonical collision groups** | Nhóm canonical có nhiều raw variants | Nhóm canonical thuộc phạm vi | Xác định nơi phải điều tra va chạm. |
| **Review resolution coverage** | Review có kết luận owner phê duyệt | Review bắt buộc giải quyết | Đo backlog và khả năng chứng nhận. |
| **DQ evaluation coverage** | Lượt/bản ghi có `PASS/FAIL` | Lượt/bản ghi kỳ vọng từ manifest | Có thực sự đánh giá đủ dữ liệu? |
| **Batch presence** | Batch/partition đến đủ | Batch/partition theo lịch | Phát hiện tập rỗng/loss toàn phần. |

Với dữ liệu 12 dòng mục 8:

\[
\mathrm{NFCTransformationRate}=1/12\approx8{,}33\%
\]

\[
\mathrm{UnicodeReviewRate}=4/12\approx33{,}33\%
\]

Theo policy minh họa, **8 PASS** và **4 NOT_EVALUATED**:

\[
\mathrm{EvaluationCoverage}=8/12\approx66{,}67\%
\]

**Không gọi 33,33% là tỷ lệ bản ghi sai:** bốn dòng đang được review, chưa đủ căn cứ kết luận. `p12` thay đổi do trim bổ sung nhưng **không tăng NFC transformation rate** nếu NFC thuần không đổi biểu diễn mã điểm.

### 13.1. SQL tổng hợp đúng expected population

Giả sử `dq_expected_text_rows` chứa một dòng theo `(run_id,ingest_row_id)` cho mỗi bản ghi phải kiểm tra, còn `dq_unicode_results` có một kết quả cuối theo `(run_id,ingest_row_id,rule_id,rule_version)`.

```sql
WITH expected AS (
    SELECT ingest_row_id
    FROM dq_expected_text_rows
    WHERE run_id = :run_id
),
actual AS (
    SELECT
        ingest_row_id, outcome,
        nfc_changed, ascii_trim_changed, review_reason
    FROM dq_unicode_results
    WHERE run_id = :run_id
      AND rule_id = 'DQ-UNICODE-DISPLAY'
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.ingest_row_id,
        a.outcome, a.nfc_changed,
        a.ascii_trim_changed, a.review_reason
    FROM expected AS e
    LEFT JOIN actual AS a USING (ingest_row_id)
)
SELECT
    COUNT(*) AS expected_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE nfc_changed IS TRUE
    ) AS nfc_changed_rows,
    COUNT(*) FILTER (
        WHERE ascii_trim_changed IS TRUE
    ) AS ascii_trimmed_rows,
    COUNT(*) FILTER (
        WHERE review_reason IS NOT NULL AND review_reason <> 'OK'
    ) AS review_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined;
```

**Điều kiện quan trọng:** `actual` phải có một kết quả **cuối** trên mỗi key/rule; retries không được nhân mẫu số. Trường hợp byte nguồn **không decode được** vẫn phải có receipt trong expected population để số lỗi encoding và coverage không biến mất khỏi báo cáo.

Với batch không có dòng expected, tỉ lệ trả `NULL/N/A`; phải đối chiếu manifest/batch presence, không tự ghi “100% đạt”. Cần anti-join riêng để tìm các kết quả không có key trong expected.

## 14. Quality gate, điều tra bất thường và khôi phục

| Tín hiệu | Khả năng nguyên nhân | Phản ứng gợi ý |
|---|---|---|
| NFC transformation tăng sau thay SDK đối tác. | Serializer đổi cách lưu ký tự dấu kết hợp. | So raw, runtime, producer version; không coi mặc định là sai tên. |
| `U+FFFD` tăng trong tên người/địa chỉ. | Decode replace lỗi hoặc nguồn gửi ký tự đó thật. | Kiểm tra byte gốc, decoder và upstream; không đoán chữ bị mất. |
| NBSP/ZWSP tăng trong tên sản phẩm. | Sao chép từ web/rich text, format khác. | Review policy theo field; lưu reason và source. |
| SKU chứa ký tự giống ASCII nhưng bị allowlist từ chối. | Homoglyph/zero-width hoặc sai mapping. | Quarantine, bảo vệ join/uniqueness; không tự xóa ký tự. |
| Search key trùng hàng loạt. | Case folding hoặc bỏ dấu quá rộng. | Tách key tìm kiếm khỏi ID; kiểm tra collision. |
| Emoji bị mất ZWJ sau ETL. | Bộ lọc vô hình quá mạnh. | So với raw, sửa pipeline và thêm golden case. |
| Nhiều tên đổi sau khi nâng JDK/DB. | Unicode library hoặc normalization policy đổi. | Shadow-run, diff, phê duyệt migration, lưu version. |
| Batch rỗng, số lỗi = 0. | Dữ liệu chưa đến, lọc sai hoặc thiếu partition. | Kiểm tra manifest/freshness thay vì báo đạt. |

### 14.1. Quy trình xử lý

1. **Ghi nhận bytes và lineage** tại ingestion; đếm payload lỗi strict decode.
2. **Chạy profiling** trên các trường text: mã điểm, NFC change, compatibility risk, NBSP/ZWSP/U+FFFD, phân bố độ dài.
3. **Áp policy theo field**: transform an toàn, review, quarantine hoặc báo lỗi trực tiếp.
4. **Giữ reason và raw** với phân quyền; không ghi đè bản gốc hay tự sửa tên người.
5. **Kiểm tra hậu chuẩn hóa**: khóa, collision, uniqueness, referential integrity, consistency và accuracy theo các rule độc lập.
6. **Quality gate** theo mức quan trọng của consumer; trường khóa bảo mật cần quy tắc nghiêm hơn mô tả sản phẩm.
7. **Replay idempotent** sau khi fix decoder/policy, tạo run/version mới để so sánh trước/sau khi cần.
8. **Giám sát** review backlog, rate theo nguồn, số record ảnh hưởng, batch presence và timeliness công bố.

Một sửa đổi chỉ được ghi là “đã khắc phục” nếu **đúng hợp đồng và có bằng chứng**, không phải chỉ vì tỷ lệ FAIL giảm. Nếu `NOT_EVALUATED` tăng khi bộ lọc tự drop nhiều dòng, dashboard có thể đẹp hơn nhưng chất lượng thực giảm.

### 14.2. Reproduce khác re-evaluate

- **Reproduce:** cùng raw, nguồn, policy, `normalization_version`, phiên bản runtime cần thiết và rule version để tái tạo kết quả đã báo.
- **Re-evaluate:** thay chính sách hay Unicode runtime, phê duyệt sửa lỗi, hoặc nhận byte/source đã chỉnh; ghi **kết quả mới có version khác**, so số collision và diff nội dung.

Với dữ liệu cá nhân, phải đồng thời tuân thủ retention, phân quyền truy cập và yêu cầu xóa; “giữ raw phục vụ kiểm toán” không có nghĩa lưu vô thời hạn hoặc phát tán bản gốc.

## 15. Bài thực hành: chuẩn hóa nhưng không làm mất nghĩa

### Bài 1 — Unicode và tiếng Việt

1. Chỉ ra dòng thay đổi dưới NFC, dòng thay đổi dưới trim ASCII bổ sung và bốn dòng review trong bộ 12 dòng.
2. Vì sao p01/p02 có thể cùng normalized text nhưng không được tự hợp nhất hai `source_product_id`?
3. Giải thích tại sao `Ma` khác `Má` và `hoà` không tự thành `hòa` qua NFC.
4. Phân tích nguy cơ khi NFKC đổi `①` thành `1` hoặc NBSP thành space thường.
5. Vì sao không được xóa mọi `U+200D` khỏi mô tả có emoji `👩‍💻`?

### Bài 2 — PostgreSQL

1. Dùng `normalize(U&'Ca\0300 phe\0302', NFC)` và `normalize('Cà phê', NFC)` để kiểm tra canonical equivalence.
2. Viết query đếm riêng các dòng chứa `U+00A0`, `U+200B` và `U+FFFD` mà **không thay đổi dữ liệu**.
3. Giải thích vì sao `normalize(text,NFC)` không phải thao tác bỏ dấu và không tự kiểm tra accuracy.
4. Tạo hai mã sản phẩm khác nhau có cùng tên NFC; kiểm tra collision mà không xóa dòng nào.
5. Kiểm tra `AB<U+200B>CD-01` bằng allowlist ASCII của mục 10.3.

### Bài 3 — Java

1. Chạy `UnicodeTextQuality.evaluate` với `"Ca\u0300 phe\u0302"`; kết quả canonical và `nfcChanged` là gì?
2. Dùng `Normalizer.normalize` lần thứ hai, kiểm tra idempotency.
3. Với `👩‍💻`, so `length()`, `codePointCount(...)` và số grapheme hiển thị.
4. Đưa bytes UTF-8 bị cắt dở vào `decodeUtf8Strict`: nên ném lỗi hay tự sinh U+FFFD?
5. Thử mã ASCII chứa U+200B, và hai từ `Ma/Má`; không được để phép normalize tự gộp chúng.

### Bài 4 — KPI, bảo mật và vận hành

1. Tính NFC transformation rate, review rate và DQ evaluation coverage trên 12 dòng.
2. Nếu manifest kỳ vọng 20 dòng nhưng thực tế chỉ nhận 12 dòng trên, tính evaluation coverage trên **đúng population 20**.
3. Nêu ba nguy cơ khi lấy `NFKC + lowercase + bỏ dấu` làm khóa unique của tên người.
4. Nếu policy v2 đổi cách xử lý NBSP, phải lưu metadata nào và chạy shadow-run/rollback thế nào?
5. Thiết kế dashboard tách encoding failures, identifier violations, NFC changes, collision groups, review backlog và data freshness.

### Đáp án đối chiếu

| Câu hỏi | Kết quả |
|---|---|
| Biến đổi NFC thuần | **p02**. |
| Biến đổi trim ASCII theo policy | **p12**. |
| Dòng cần review | **p03**, **p08**, **p09**, **p11**. |
| Không được gộp | `Ma ≠ Má`; `hoà` và `hòa` khác sau NFC. |
| Emoji `👩‍💻` | Giữ ZWJ; không áp bộ lọc vô hình toàn cục. |
| ID có U+200B | `FAIL / INVALID_ASCII_IDENTIFIER` theo policy ASCII. |
| NFC transformation rate | `1/12 ≈ 8,33%`. |
| Review rate | `4/12 ≈ 33,33%`. |
| Evaluation coverage | `8/12 ≈ 66,67%` trong tập 12 raw. |

Nếu manifest kỳ vọng **20** giá trị mà 8 dòng chưa hề đến, với 8 dòng `PASS` trong 12 dòng nhận được, **coverage trên expected population = 8/20 = 40%**. Bốn review và tám dòng vắng mặt không được tính là PASS. Tỷ lệ Unicode review 4/12 vẫn mô tả **tập raw nhận được**, không được đổi nhãn thành tỷ lệ lỗi thực của toàn bộ 20 dòng.

NFKC có thể gộp ký tự compatibility, lowercase có thể làm mất phân biệt mã, còn bỏ dấu làm `Ma/Má` thành cùng một khóa. Không dùng một khóa tìm kiếm như bằng chứng identity/uniqueness có thẩm quyền.

## 16. Checklist chuẩn hóa Unicode an toàn

1. **Xác minh encoding:** strict decode UTF-8 theo hợp đồng, lưu raw bytes reference; không silently replace byte lỗi.
2. **Phân biệt đơn vị độ dài:** byte, code point, UTF-16 code unit và grapheme.
3. **Chọn đúng dạng Unicode:** NFC/NFD cho canonical equivalence; NFKC/NFKD cần kiểm thử nguy cơ đổi nghĩa.
4. **Giữ nghĩa tiếng Việt:** không tự bỏ dấu, không tự sửa chính tả/đổi quy tắc đặt dấu ở tên người/địa chỉ.
5. **Phân policy theo field:** tên, mô tả, ID, email, địa chỉ và search key không dùng cùng một hàm làm sạch.
6. **Xử lý ký tự đáng ngờ theo ngữ cảnh:** NBSP, ZWSP, ZWJ, BOM, bidi control, replacement character và confusables.
7. **Không tự sửa mã nghiệp vụ:** dùng allowlist, kiểm tra uniqueness và quarantine khi có ký tự không hợp lệ.
8. **Lưu raw và lineage:** canonical/display/search là dữ liệu dẫn xuất, có policy/normalization/rule version.
9. **Theo dõi collision:** chuỗi canonical trùng không có nghĩa business entity trùng; cần chứng cứ định danh riêng.
10. **Metric đúng mẫu số:** transform count, review, encoding failures, identifier errors, evaluation coverage và batch presence.
11. **Kiểm thử SQL/Java:** dùng cùng golden dataset Unicode tiếng Việt, combining marks, emoji và byte UTF-8 lỗi trên môi trường thực tế.
12. **Vận hành có kiểm soát:** owner, quality gate, quarantine, review, audit, replay idempotent và so sánh version.

**Ghi nhớ:** Chuẩn hóa Unicode không phải làm cho **mọi chuỗi trông giống nhau** thành một chuỗi. Mục tiêu là đưa những biểu diễn **tương đương theo Unicode** về dạng nhất quán mà không phá dấu tiếng Việt, ý nghĩa văn bản hoặc khóa nghiệp vụ. Hãy dùng NFC khi phù hợp, tách các phép đổi mạnh sang policy riêng, giữ raw và lineage, rồi kiểm tra bằng PostgreSQL/Java. Đó là cách DATA_QUALITY cải thiện tính hợp lệ và nhất quán mà vẫn **bảo toàn ý nghĩa văn bản**.
