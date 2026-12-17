# Làm sạch văn bản, Unicode và dữ liệu tiếng Việt

## 1. Vì sao một câu tiếng Việt nhìn giống nhau lại không khớp trong phân tích?

Một nhóm phân tích sản phẩm muốn xem khách hàng phàn nàn nhiều về **giao xe trễ**, **phí phát sinh** hay **quá trình đặt thuê**. Họ nhận phản hồi từ app, biểu mẫu web và ticket hỗ trợ. Trên màn hình, hai câu có vẻ giống nhau:

- “Giao xe đúng giờ, rất hài lòng!”
- “  Giao  xe đúng giờ, rất hài lòng!  ”

Câu thứ hai có **khoảng trắng thừa** và một số **dấu Unicode dạng tổ hợp**. Hai chuỗi có thể khác byte, khác dãy code point, dù người đọc hiểu cùng một nội dung. Nếu nhóm đếm từ khóa hoặc phát hiện phản hồi trùng bằng so sánh chuỗi thô, số liệu có thể bị chia tách.

Ngược lại, một pipeline xóa mọi dấu, dấu câu và stopwords có thể biến **“không hài lòng”** thành **“hài lòng”**, đảo ngược tín hiệu cảm xúc. Với tiếng Việt, làm sạch **không có nghĩa xóa càng nhiều càng tốt**.

Trong chương **Phân tích văn bản** của mô-đun **DATA_ANALYTICS**, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch xử lý dữ liệu, dùng Python hoặc R để khám phá, kiểm định, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Chủ đề này xây một nền tảng văn bản **đúng mã hóa, đúng nghĩa và có thể kiểm toán** trước khi trích xuất từ khóa, gắn nhãn chủ đề, tìm kiếm, mô hình cảm xúc hay phân tích xu hướng.

**Toàn bộ phản hồi, ID, thời điểm, địa chỉ ví dụ và nhãn dưới đây đều là dữ liệu tổng hợp giả định để học tập, không phải dữ liệu của khách hàng hoặc thông tin công ty thật.**

## 2. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **bytes**, **encoding**, **Unicode code point**, **combining marks**, **grapheme cluster** và từ tiếng Việt.
2. Đọc UTF-8 an toàn, phát hiện **BOM**, lỗi decode, chuỗi thay thế U+FFFD và nguồn dữ liệu sai bảng mã.
3. Chọn giữa **NFC**, **NFD**, **NFKC/NFKD** theo mục đích, tránh mất dấu và hỏng định danh.
4. Xử lý khoảng trắng lạ, **non-breaking space**, zero-width characters và control characters có chọn lọc.
5. Thiết kế các biểu diễn **raw / canonical / privacy-safe / feature-specific**, giữ nguồn gốc và khả năng đối soát.
6. Phân biệt **âm tiết cách nhau bằng khoảng trắng** với **từ nhiều âm tiết** trong tiếng Việt.
7. Bảo vệ phủ định, emoji, mã đơn, URL, số tiền, phần trăm, thời gian và tín hiệu miền nghiệp vụ.
8. Khử trùng lặp có giới hạn, nhận biết **exact duplicates** khác **near duplicates** và khách gửi phản hồi lặp hợp lệ.
9. Che thông tin cá nhân trước khi xuất dữ liệu sang bên ngoài và hiểu giới hạn của regex masking.
10. Thực hiện một pipeline Python có test, SQL cho quality gates và R cho kiểm tra UTF-8/Unicode.
11. Đánh giá chất lượng làm sạch theo **downstream task**, quy trình chia train/test và rủi ro dữ liệu.
12. Giải bài tập độc lập có đáp án và viết báo cáo vận hành rõ ràng, không nhầm “sạch kỹ thuật” với “đúng ngữ nghĩa”.

## 3. Bắt đầu từ câu hỏi phân tích, không bắt đầu từ regex

Một corpus văn bản có thể phục vụ nhiều mục tiêu, và một phiên bản cleaned duy nhất thường không đủ.

| Mục đích | Điều cần giữ | Điều có thể chuẩn hóa |
| --- | --- | --- |
| **Tìm kiếm phản hồi trùng chính xác về hình thức** | Từ ngữ, dấu, mã tham chiếu | NFC và khoảng trắng không có nghĩa |
| **Phát hiện chủ đề phàn nàn** | “phí”, “trễ”, “không”, nội dung đa từ | Word segmentation, từ đồng nghĩa có kiểm soát |
| **Phân tích cảm xúc** | Phủ định, cường độ, emoji, dấu chấm than | Unicode/whitespace; chỉ chuẩn hóa dấu câu có cân nhắc |
| **Tìm mã booking** | “#AB-1024”, gạch nối, chữ số 0 đầu | Quy tắc mã độc lập với text |
| **So sánh số tiền** | Đơn vị tiền, dấu thập phân/nghìn, dấu âm | Parse theo locale rồi lưu dạng số |
| **Bảo vệ dữ liệu cá nhân** | Ngữ cảnh phục vụ mục đích cho phép | Redaction/tokenization trước khi chia sẻ |
| **Tìm kiếm full-text tiếng Việt** | Dấu, biến thể nhập liệu, cụm từ | Normalization/segmentation theo index contract |
| **Huấn luyện phân loại** | Bản gốc, nhãn, thời gian, leakage groups | Versioned preprocessing theo fold |

**Không mặc định chuyển tất cả chữ có dấu thành không dấu.** “ma”, “má”, “mà”, “mã” khác nhau; “bàn”, “bán” khác nhau. Việc bỏ dấu là một **biến đổi có mất thông tin**, chỉ nên triển khai cho mục đích rõ và kiểm tra rủi ro phân biệt nghĩa.

## 4. Hợp đồng dữ liệu ví dụ: mười hai dòng phản hồi

| Trường | Quy định |
| --- | --- |
| **record_id** | R01–R12, mỗi ID là một dòng nguồn, không coi là user ID |
| **raw_text** | Phản hồi gốc, có thể thiếu/nhập sai; chỉ lưu vùng có kiểm soát quyền |
| **source** | App/web/support theo hệ thống tạo; ví dụ tập trung vào nội dung |
| **created_at** | Event time đủ timezone, dùng cho trend nếu có |
| **language** | Giả định phần lớn tiếng Việt; vẫn có thuật ngữ tiếng Anh/emoji |
| **label** | Nhãn tay giả định: positive, negative, mixed, neutral hoặc missing |
| **canonical_text** | NFC + quy tắc khoảng trắng được version; không phải bản gốc |
| **safe_text** | Phiên bản được phép dùng cho analytics, redacted email/URL theo mục đích |
| **duplicate_key** | Khóa exact-match từ canonical form; không tự coi là cùng một sự kiện |
| **population** | 12 dòng nguồn, 11 có nội dung sau trim; không đại diện cho tỷ lệ thực |

Đây là **bộ dữ liệu học tập tự chứa**. Các nhãn chỉ để kiểm tra bài toán; không có bằng chứng về sentiment thật ngoài 12 ví dụ. Đặc biệt, không suy tỷ lệ complaint của mọi khách từ số mẫu này.

## 5. Dữ liệu thô và những bẫy được cài vào ví dụ

| ID | Văn bản đọc được | Nhãn minh họa | Điểm cần lưu ý |
| --- | --- | --- | --- |
| R01 | Giao xe đúng giờ, rất hài lòng! | positive | Câu chuẩn |
| R02 | Giao  xe đúng giờ, rất hài lòng! | positive | Khoảng trắng thừa, dấu tổ hợp |
| R03 | Không hài lòng: xe đến muộn 45 phút. | negative | **Phủ định** và thời lượng |
| R04 | Phí phát sinh 150.000đ!!! | negative | Dấu phân cách nghìn, cảm xúc mạnh |
| R05 | Phí phát sinh 150 000 đ !!! | negative | Có thể cùng số tiền nhưng không là exact text duplicate |
| R06 | Nhân viên hỗ trợ tốt 👍 nhưng PHÍ cao. | mixed | Emoji, tương phản, chữ hoa |
| R07 | Nhận xe ở Q.1, cách 2 km. | neutral | Địa danh viết tắt, khoảng cách |
| R08 | Đặt lịch tại https://example.com/xe?id=12 | neutral | URL và query string |
| R09 | Liên hệ minh@example.com khi cần. | neutral | **Email giả định ở miền dành cho ví dụ** |
| R10 | Mã đặt #AB-1024 bị lỗi. | negative | Mã có #, gạch nối, số 0 |
| R11 | Check-in nhanh 😊, không tệ. | positive | Cụm phủ định làm đổi sắc thái |
| R12 | [Chỉ có khoảng trắng] | missing | Cần giữ audit/status, không coi sentiment neutral |

Trong code, R02 sử dụng chuỗi escape **\u0301** gắn với nguyên âm, ví dụ chữ “đúng” có dấu sắc ở dạng combining mark. R12 thật sự là ba khoảng trắng, không phải chuỗi ký tự “Chỉ có khoảng trắng”.

**Không xóa bản gốc khi cần khả năng kiểm toán và có cơ sở pháp lý để lưu.** Nếu chính sách riêng tư yêu cầu xóa nội dung gốc sau xử lý, phải tuân thủ retention thay vì giữ raw vô hạn. Audit có thể dùng metadata không nhạy cảm và version của phép biến đổi.

## 6. Byte, UTF-8 và Unicode code point là ba lớp khác nhau

Máy lưu **bytes**; một encoding như **UTF-8** ánh xạ dãy bytes thành **Unicode code points**. Ví dụ chữ “đ” là U+0111 và trong UTF-8 được mã hóa bằng nhiều byte. Một chuỗi Unicode gồm code points lại chưa chắc khớp với **ký tự mà mắt người coi là một**.

| Lớp | Ví dụ | Rủi ro |
| --- | --- | --- |
| Byte sequence | File UTF-8 ghi ở đĩa | Đọc nhầm Windows-1258/Latin-1 gây mojibake |
| Code point | “á” có thể là U+00E1 hoặc “a” U+0061 + U+0301 | So chuỗi/thống kê token có thể lệch |
| Grapheme cluster | Người đọc nhìn “á” như một chữ | Đếm độ dài bằng code points không bằng số chữ hiển thị |
| Word/token | “học sinh” gồm hai âm tiết cách trắng, có thể là một từ | Split theo khoảng trắng sai ngữ nghĩa |
| Document | Một phản hồi/đánh giá | Dòng văn bản không luôn bằng một người hay một ý kiến |

**Hãy giữ đơn vị của từng phép đo.** “Số code points”, “số grapheme”, “số tokens”, “số từ”, “số câu” và “số records” không phải các đơn vị hoán đổi.

## 7. Đọc UTF-8: nghiêm ngặt trước, sửa lỗi sau

Nguồn UTF-8 đúng thường dùng:

~~~python
from pathlib import Path

# Minh họa đọc file thực hành do người học cung cấp,
# không phải lệnh yêu cầu Worker chạy trong hệ thống.
text = Path("feedback.txt").read_text(encoding="utf-8")
~~~

Nếu file xuất từ một số hệ thống chứa **UTF-8 BOM** ở đầu, có thể dùng **utf-8-sig** để bỏ BOM khi decode. Nhưng phải biết nguồn thật sự là UTF-8; không dùng cách này để “chữa” một file Windows-1258/UTF-16.

- **strict decoding:** báo lỗi khi bytes không hợp lệ; cần log lineage và xử lý nguồn.
- **errors="replace":** thay phần hỏng bằng U+FFFD “�”, **làm mất thông tin**; chỉ dùng khi quy trình cho phép và có quality flag.
- **errors="ignore":** xóa bytes hỏng âm thầm; thường không thích hợp để dựng dữ liệu tin cậy.
- **Mojibake:** chữ “Tiếng Việt” thành các ký tự vô nghĩa khi decode sai bảng mã; nhiều lúc vẫn là một chuỗi Unicode hợp lệ, nên **kiểm tra UTF-8 hợp lệ không đủ để nhận biết nội dung đúng**.

Nếu dữ liệu nguồn có encoding hỗn hợp, hãy phân loại theo **source encoding metadata và kiểm tra mẫu**, không cưỡng bức decode bằng một bảng mã tùy ý cho toàn bộ corpus.

## 8. BOM, ký tự thay thế và control characters

Các trường hợp cần nhận diện:

| Ký tự | Code point | Cách xử lý điển hình |
| --- | --- | --- |
| UTF-8 BOM | U+FEFF ở đầu tài liệu | Bỏ ở bước decode utf-8-sig nếu thực sự là BOM |
| Replacement character � | U+FFFD | Gắn cờ dữ liệu decode không chắc chắn |
| Newline | U+000A | Có thể giữ để phân đoạn/cấu trúc |
| Tab | U+0009 | Có thể đổi thành một khoảng trắng trong text view |
| Null byte | U+0000 | Đánh dấu dữ liệu lỗi hoặc xử lý theo source contract |
| Zero-width space | U+200B | Có thể bỏ nếu chỉ là nhiễu chèn trong từ, nhưng audit |
| Zero-width joiner | U+200D | **Không xóa toàn bộ**: dùng trong một số emoji sequence |
| Variation selector | U+FE0F | Có thể ảnh hưởng cách hiển thị emoji |
| Non-breaking space | U+00A0 | Thường đổi về khoảng trắng thông thường trong text view |

**Không có quy tắc “bỏ tất cả category C/M” an toàn cho mọi corpus.** Nhiều combining marks thuộc nhóm **Mn** chính là dấu tiếng Việt; xóa chúng tương đương bỏ dấu. Zero-width joiner, directional controls và variation selectors cũng có ngữ nghĩa hoặc rủi ro hiển thị riêng.

## 9. NFC và NFD: hai biểu diễn có thể tương đương về ký tự

Unicode cho phép một số ký tự có dấu biểu diễn bằng:

- **Precomposed**: “á” U+00E1.
- **Decomposed**: “a” U+0061 kết hợp U+0301 (dấu sắc).

Các chuỗi có thể khác nhau ở mức byte/code point nhưng tương đương chuẩn tắc. Unicode normalization:

\[
\boxed{\mathrm{NFC}(s)=\text{canonical decomposition rồi composition}.}
\]

\[
\boxed{\mathrm{NFD}(s)=\text{canonical decomposition}.}
\]

**NFC** thường phù hợp làm chuẩn lưu cho các cột văn bản tiếng Việt cần hiển thị/so khớp. **NFD** hữu ích để phân tích thành phần dấu khi nghiên cứu orthography, nhưng không tự là văn bản “sạch hơn”.

Ví dụ Python:

~~~python
import unicodedata as ud

composed = "đúng"
decomposed = "đu\u0301ng"

assert composed != decomposed
assert ud.normalize("NFC", composed) == ud.normalize(
    "NFC", decomposed
)
assert ud.normalize("NFD", composed) == ud.normalize(
    "NFD", decomposed
)

print([f"U+{ord(c):04X}" for c in composed])
print([f"U+{ord(c):04X}" for c in decomposed])
~~~

**NFC không bỏ dấu, không tự sửa chính tả và không chuyển tiếng Việt thành ASCII.** Nó chỉ chuẩn hóa những chuỗi tương đương theo định nghĩa Unicode.

## 10. NFKC/NFKD: chuẩn hóa tương thích có thể làm thay đổi ý nghĩa

**NFKC** xử lý cả **compatibility equivalence**, rộng hơn NFC. Ví dụ những ký tự trình bày dạng fullwidth, số khoanh tròn hoặc một số ligatures có thể được đổi sang dạng thường.

Ví dụ:

~~~python
import unicodedata as ud

assert ud.normalize("NFKC", "①") == "1"
assert ud.normalize("NFKC", "ＡＢＣ") == "ABC"
assert ud.normalize("NFKC", "ﬀ") == "ff"
~~~

Trong một **identifier** hay nhãn sản phẩm, “①” và “1” có thể là hai mã có nghĩa khác nhau. Vì vậy không áp NFKC/NFKD lên **mọi trường**, nhất là:

- Booking/order IDs và tracking codes.
- Serial numbers, tên sản phẩm pháp lý hoặc nhãn bảo hộ.
- Văn bản cần giữ đúng glyph/định dạng.
- Số liệu Unicode được dùng như đơn vị (ví dụ symbol khoa học).

Lựa chọn mặc định cho **canonical Vietnamese free text** trong bài này là **NFC**. NFKC có thể làm **search-only alternate field** nếu đã kiểm tra compatibility và không được overwrite raw.

## 11. Thứ tự dấu thanh và dấu phụ tiếng Việt

Nguyên âm tiếng Việt có thể gồm **dấu mũ/móc/breve** và **dấu thanh**. Trong Unicode, một chuỗi decomposed có thể mang nhiều combining marks; các dấu có **canonical combining class** và thứ tự được normalization chuẩn hóa khi tương đương.

Các ví dụ hình thức có thể gây nhầm:

- “hòa”, “hoà”: có thể là **hai cách đặt dấu khác nhau theo chính tả/quy ước**, không nhất thiết là cùng chuỗi canonical hoặc cùng từ theo chính sách.
- “rất” dạng composed và “rất” dạng combining: **có thể canonical-equivalent**.
- “đ” (U+0111) và “d” (U+0064) **không phải cùng chữ**; không có phép normalization NFC nào biến chúng thành nhau.

**Đừng gọi mọi biến thể dấu là lỗi Unicode.** Một số vấn đề là **quy tắc chính tả, văn phong hoặc gõ tiếng Việt**; muốn gom “hòa/hoà” cần chính sách biên tập/từ điển riêng, kiểm thử false matches, không nhầm với NFC.

## 12. Dấu tổ hợp, độ dài và grapheme clusters

Trong Python:

~~~python
import unicodedata as ud

s1 = "á"              # một code point, U+00E1
s2 = "a\u0301"        # a + combining acute
assert len(s1) == 1
assert len(s2) == 2
assert ud.normalize("NFC", s1) == ud.normalize("NFC", s2)
~~~

**len(s)** trong Python đo số **Unicode code points**, không phải số grapheme clusters hay từ. Grapheme segmentation theo **Unicode UAX #29** có các quy tắc phức tạp cho emoji, skin tone modifiers, ZWJ sequences và dấu tổ hợp. Python standard library **không có sẵn một hàm grapheme-cluster đầy đủ**; nếu cần đếm ký tự hiển thị, chọn thư viện hỗ trợ grapheme với Unicode version được cố định và kiểm thử.

**Không cắt chuỗi “lấy 20 ký tự hiển thị” bằng slicing 20 code points** nếu muốn tránh tách dở một grapheme trong UI. Với pipeline phân tích nội dung, phân biệt rõ các loại độ dài và đơn vị.

## 13. Khoảng trắng Unicode và khoảng trắng vô hình

Một feedback có thể chứa:

- Space U+0020, tab, newline hoặc CRLF.
- Non-breaking space U+00A0 (ví dụ copy từ HTML).
- Zero-width space U+200B, nhìn như không có gì nhưng có thể ảnh hưởng exact match.
- Nhiều khoảng trắng liên tiếp hoặc space đầu/cuối.

Trong **search/canonical matching view**, có thể collapse các whitespace Unicode được Python định nghĩa qua **\s** về một dấu cách, đồng thời **xử lý U+200B có chọn lọc** khi biết nó là nhiễu. Nhưng trong địa chỉ, thơ, transcript hoặc code block của khách hàng, xuống dòng/khoảng trắng có thể có nghĩa.

Mẫu chính sách:

\[
\boxed{
canonical(s)
=\mathrm{collapse\_whitespace}
(\mathrm{remove\_known\_noise}(\mathrm{NFC}(s))).
}
\]

**Không xóa U+200D hay toàn bộ ký tự zero-width theo một regex chung**, vì có thể làm hỏng emoji sequences và văn bản nhiều ngôn ngữ. Nếu xử lý văn bản đa ngôn ngữ, hãy kiểm tra lại policy cho các hệ chữ khác.

## 14. Chữ hoa/thường: lowercase, casefold và tiếng Việt

Đối với text dùng để đếm từ khóa, lowercase thường hợp lý:

~~~python
assert "PHÍ".lower() == "phí"
assert "ĐẶT XE".lower() == "đặt xe"
~~~

**casefold()** được thiết kế cho so sánh không phân biệt hoa/thường rộng hơn lower(), ví dụ trong một số ngôn ngữ ngoài tiếng Việt một chữ có thể thành nhiều code points. Nhưng **casefold không phải Unicode normalization**, và không phải mọi trường đều được phép chuyển thành chữ thường.

- **Free text keyword matching**: NFC + casefold có thể là một canonical form hữu ích.
- **Mã đặt thuê #AB-1024**: có thể case-sensitive theo contract; đừng sửa mã để “chuẩn hóa nội dung”.
- **Tên riêng/tên thương hiệu**: casefold làm mất cách viết gốc, nên chỉ dùng trong một **derived field**, không overwrite raw.
- **Phân loại cảm xúc**: chữ hoa “PHÍ CAO!” có thể mang tín hiệu nhấn mạnh; giữ features hoặc raw để kiểm tra.

Nếu cần so chuỗi đa ngôn ngữ có dấu, không mặc định casefold là đủ: locale-specific comparison, normalization và security/confusable review có thể cần các bước riêng.

## 15. Thiết kế bốn lớp dữ liệu để không làm mất thông tin

| Lớp | Ví dụ trường | Được phép làm gì? |
| --- | --- | --- |
| **Raw, restricted** | raw_text | Lưu có kiểm soát, theo retention/consent; không ghi vào logs công khai |
| **Canonical text** | canonical_text, canonical_version | NFC, quy tắc whitespace, **giữ nội dung và dấu** |
| **Privacy-safe view** | safe_text, pii_flags | Che PII/URL phù hợp mục đích; chỉ xuất bản/analytics theo policy |
| **Task-specific features** | tokens, word_ngrams, keyword_flags, amounts | Casefold, tokenize, numeric parsing theo từng downstream task |

Một pipeline đáng tin phải cho biết từ **record_id và phiên bản transform** đã tạo ra safe_text và features nào; khi xử lý PII, lineage không được làm lộ lại nội dung riêng tư cho người không có quyền. Cũng cần lưu **trạng thái EMPTY / INVALID_ENCODING / PII_PRESENT / CLEANED / REVIEW_REQUIRED**, thay vì chỉ giữ một chuỗi sạch không kèm quality flags.

Không đồng nhất:

\[
\text{raw} \longrightarrow \text{canonical}
\longrightarrow \text{safe}
\longrightarrow \text{features}
\]

với một chuỗi “đã thay toàn bộ” ở mọi bước. Các bước có thể có nhánh, ví dụ tokenizer cần giữ emoji nhưng hệ thống gửi bên ngoài cần redaction, trong khi parser mã đơn dùng **trường identifier gốc** thay vì free-text canonical.

## 16. Pipeline đề xuất theo đúng thứ tự vận hành

1. **Nhận bytes và metadata** (source, event time, encoding, record_id, consent).
2. **Decode đúng charset** bằng strict policy; cách ly lỗi encoding, không silent drop.
3. **Kiểm tra source/type/null**; không gộp null, empty và literal text “null”.
4. **Giữ restricted raw khi được phép**; áp access control, retention và audit.
5. **Làm sạch định dạng nguồn** nếu là HTML/Markdown được khai báo, không tự coi toàn bộ văn bản là HTML.
6. **Chuẩn hóa Unicode NFC** cho free text, không thay đổi identifier fields.
7. **Xử lý whitespace và ký tự điều khiển đã biết** có chọn lọc, lưu QA flags.
8. **Tạo exact-duplicate key trong môi trường hạn chế quyền** bằng một phép biến đổi được versioned.
9. **Redact PII/URL trước khi xuất ra vùng phân tích hoặc model bên ngoài**; kiểm tra false negatives bằng hệ thống DLP phù hợp.
10. **Tạo task-specific view** (casefold, sentence/word segmentation, phrase features, số tiền) sau khi chốt mục đích.
11. **Đối soát row count, empty rate, PII flags, duplicates, token changes** và review mẫu có nhãn.
12. **Chia train/test theo thời gian/group và fit preprocessing đúng trên train** nếu huấn luyện mô hình.

**Redaction và normalization có thể cần nhiều vòng phụ thuộc nguồn:** có trường hợp canonicalization làm lộ một chuỗi email bị phân tách kỳ lạ, nên cần kiểm tra PII cả trước/sau normalization. Nhưng không đẩy restricted raw sang dịch vụ không được phép chỉ để dò PII.

## 17. Python chuẩn hóa văn bản tiếng Việt: hàm nhỏ, ít phá hủy

Mã sau dùng **Python 3 standard library**, tự chứa. Không đọc file hệ thống; người học có thể chạy nó độc lập trên môi trường thực hành. Worker **không thực thi Python trong bước viết bài**.

~~~python
import re
import unicodedata as ud

def canonical_text(value):
    """Conservative free-text normalization, not for identifiers."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("Expected str or None")

    # Canonical Unicode equivalence, never strip Vietnamese accents.
    text = ud.normalize("NFC", value)

    # Only remove U+200B if audited as noise for this source.
    # Keep U+200D (emoji ZWJ), U+FE0F, combining marks.
    text = text.replace("\u200b", "")

    # Includes NBSP and ordinary whitespace; single-line view only.
    text = re.sub(r"\s+", " ", text, flags=re.UNICODE)
    return text.strip()

assert canonical_text(
    "  Giao  xe đu\u0301ng giờ, râ\u0301t hài lòng!  "
) == "Giao xe đúng giờ, rất hài lòng!"
assert canonical_text("Xe\u00a0đẹp") == "Xe đẹp"
assert canonical_text("  ") == ""
assert canonical_text(None) is None
assert canonical_text("👍\u200d🔥") == "👍\u200d🔥"
~~~

Hàm **không** bỏ dấu câu, số, emoji, tiếng Anh xen kẽ hoặc từ phủ định. Nó cũng **không phải HTML sanitizer, PII filter hay spelling corrector**. Quy tắc bỏ U+200B phải được áp dụng sau khi biết nguồn; với dữ liệu đa ngôn ngữ, ký tự zero-width có thể có nghĩa.

## 18. Python tạo 12 bản ghi toy với nhãn và Unicode thực

~~~python
records = [
    {"id": "R01", "text": "Giao xe đúng giờ, rất hài lòng!",
     "label": "positive"},
    {"id": "R02",
     "text": "  Giao  xe đu\u0301ng giờ, râ\u0301t hài lòng!  ",
     "label": "positive"},
    {"id": "R03", "text": "Không hài lòng: xe đến muộn 45 phút.",
     "label": "negative"},
    {"id": "R04", "text": "Phí phát sinh 150.000đ!!!",
     "label": "negative"},
    {"id": "R05", "text": "Phí phát sinh 150 000 đ !!!",
     "label": "negative"},
    {"id": "R06", "text": "Nhân viên hỗ trợ tốt 👍 nhưng PHÍ cao.",
     "label": "mixed"},
    {"id": "R07", "text": "Nhận xe ở Q.1, cách 2 km.",
     "label": "neutral"},
    {"id": "R08",
     "text": "Đặt lịch tại https://example.com/xe?id=12",
     "label": "neutral"},
    {"id": "R09",
     "text": "Liên hệ minh@example.com khi cần.",
     "label": "neutral"},
    {"id": "R10",
     "text": "Mã đặt #AB-1024 bị lỗi.",
     "label": "negative"},
    {"id": "R11",
     "text": "Check-in nhanh 😊, không tệ.",
     "label": "positive"},
    {"id": "R12", "text": "   ",
     "label": "missing"},
]

assert len(records) == 12
assert len({r["id"] for r in records}) == 12
for row in records:
    row["canonical"] = canonical_text(row["text"])
    row["match_key"] = row["canonical"].casefold()
    row["is_empty"] = row["canonical"] == ""

assert records[0]["canonical"] == records[1]["canonical"]
assert records[0]["match_key"] == records[1]["match_key"]
assert records[11]["is_empty"]
assert sum(r["is_empty"] for r in records) == 1
assert sum(not r["is_empty"] for r in records) == 11
assert len({
    r["match_key"] for r in records if not r["is_empty"]
}) == 10
~~~

Lưu ý **casefold() của một free-text key** có thể làm mất sự khác biệt chữ hoa trong mã nhúng ở văn bản. Vì thế **key chỉ dùng để gợi ý exact duplicate text theo policy**, không dùng thay business identifier, và không trích ID chính thức từ chuỗi đã casefold.

## 19. Kết quả canonical và duplicate minh họa

Sau **NFC + collapse whitespace + trim**:

| ID | Canonical text (trích yếu) | Nhận xét |
| --- | --- | --- |
| R01 | Giao xe đúng giờ, rất hài lòng! | Chuẩn |
| R02 | Giao xe đúng giờ, rất hài lòng! | **Trùng canonical R01** |
| R03 | Không hài lòng: xe đến muộn 45 phút. | Giữ “Không” |
| R04 | Phí phát sinh 150.000đ!!! | Giữ dạng tiền |
| R05 | Phí phát sinh 150 000 đ !!! | **Không trùng exact** R04 |
| R06 | Nhân viên hỗ trợ tốt 👍 nhưng PHÍ cao. | Giữ emoji/uppercase |
| R07 | Nhận xe ở Q.1, cách 2 km. | Giữ dấu chấm trong địa danh |
| R08 | Đặt lịch tại https://example.com/xe?id=12 | URL chưa che ở restricted canonical |
| R09 | Liên hệ minh@example.com khi cần. | Email chưa che ở restricted canonical |
| R10 | Mã đặt #AB-1024 bị lỗi. | Giữ đúng mã trong restricted field |
| R11 | Check-in nhanh 😊, không tệ. | Giữ phủ định/emoji |
| R12 | *Chuỗi rỗng* | Cần status EMPTY, không phải neutral |

**Đối soát trên 12 dòng**:

| Phép kiểm | Kết quả |
| --- | ---: |
| Tổng record IDs | **12** |
| Canonical không rỗng | **11** |
| Canonical rỗng | **1** |
| Nội dung không rỗng phân biệt theo match key | **10** |
| Số dòng thêm trong nhóm trùng exact | **1** (R02 so với R01) |
| Có email literal trong raw | **1** |
| Có URL trong raw | **1** |
| Có emoji nổi bật | **2** (R06, R11) |

**12 record IDs ≠ 10 unique canonical texts.** Người dùng có thể gửi hai feedback giống nhau ở hai sự kiện khác nhau; đối với metric **số phản hồi**, bỏ một bản ghi không luôn đúng. Đối với bộ huấn luyện ML, các duplicates/near duplicates có thể gây leakage nếu rơi vào train/test khác nhau; cần grouping theo chính sách.

## 20. Làm sạch HTML/Markdown: biết định dạng đầu vào

Với nguồn biểu mẫu HTML, text có thể là:

~~~html
<p>Xe &amp; phí</p><p>Không hài lòng</p>
~~~

Nếu dùng regex đơn giản **xóa mọi thẻ HTML**, có thể làm mất nội dung khi dấu ngoặc nằm trong văn bản người dùng, bỏ mất ranh giới câu, hoặc không xử lý script/style đúng. Dùng HTML parser cho trường thực sự chứa HTML; với Markdown cần parser/phương pháp chuyển đổi riêng, không giả định chung một cú regex.

Ví dụ **chỉ trích xuất plain text**, không phải sanitizer để hiển thị HTML:

~~~python
from html.parser import HTMLParser

class PlainTextExtractor(HTMLParser):
    BLOCK = {"p", "div", "li", "br", "h1", "h2"}
    SKIP = {"script", "style"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

extractor = PlainTextExtractor()
extractor.feed(
    "<p>Xe &amp; phí</p><p>Không hài lòng</p>"
)
plain = canonical_text("".join(extractor.parts))
assert plain == "Xe & phí Không hài lòng"
~~~

**Giới hạn:** HTMLParser không thực thi DOM/JavaScript, không phải trình duyệt và không phải bộ **HTML sanitizer bảo mật**. Với rich-text có cấu trúc phức tạp, dùng library thích hợp với version/QA; tránh xuất nguyên HTML chưa sanitization cho UI.

## 21. URL, email và số điện thoại: làm sạch gắn với quyền riêng tư

PII có thể nằm trong text dù biểu mẫu không có cột “email” hoặc “phone”. Các bước:

1. Xác định **mục đích** xử lý, consent/legal basis, retention và ai được truy cập.
2. Giảm dữ liệu trước khi chia sẻ: masking **email/phone/address/ID** phù hợp.
3. **Không** log raw text, prompt bên ngoài, tracking URL có query chứa token nếu không được phép.
4. Kiểm tra PII detection bằng **bộ nhãn và sampling review có quyền**, không chỉ regex.
5. Nếu cần liên kết user giữa records, dùng **pseudonymization/tokenization có quản lý khóa**, không dùng hash trần từ email/phone rồi coi là ẩn danh tuyệt đối.
6. Giữ cờ PII_PRESENT / REDACTION_REVIEW, không coi văn bản đã che một regex là vô danh hoàn toàn.

Địa chỉ **minh@example.com** trong toy dùng miền example.com để minh họa cú pháp. Trong môi trường thật, URL có thể chứa **session token, tham số xác thực hoặc mã booking**; nên che **toàn URL** hoặc chỉ giữ hostname cho phép theo policy.

## 22. Python: ví dụ che URL/email có phạm vi được công bố

Demo sau chỉ che **một số mẫu thông dụng**; không phải bộ lọc DLP hoàn chỉnh. Để đơn giản, người học có thể thấy safe_text được tạo từ canonical text trước khi casefold:

~~~python
import re

URL_RE = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)
EMAIL_RE = re.compile(
    r"(?<![\w.+-])[\w.+-]+@(?:[\w-]+\.)+[\w-]{2,}(?![\w-])",
    re.UNICODE
)

def redact_demo(text):
    if text is None:
        return None
    # URLs first; URLs may include tokens in query strings.
    safe = URL_RE.sub("[url]", text)
    safe = EMAIL_RE.sub("[email]", safe)
    return safe

for row in records:
    s = row["canonical"]
    row["has_url"] = bool(URL_RE.search(s))
    row["has_email"] = bool(EMAIL_RE.search(s))
    row["safe_text"] = redact_demo(s).casefold()

assert sum(r["has_url"] for r in records) == 1
assert sum(r["has_email"] for r in records) == 1
assert records[7]["safe_text"] == "đặt lịch tại [url]"
assert records[8]["safe_text"] == (
    "liên hệ [email] khi cần."
)
assert "minh@example.com" not in records[8]["safe_text"]
assert "https://" not in records[7]["safe_text"]
~~~

Regex **không phát hiện đầy đủ** email bị ngắt, địa chỉ, nickname, quốc tế hóa, phone viết bằng chữ, số thẻ và ngữ cảnh nhận dạng gián tiếp. Bài không có phone literal để tránh tạo ra một số có thể trùng số thật; code sản xuất cần các bộ kiểm phát hiện PII theo locale/nguồn, kiểm thử và audit quyền.

## 23. Thứ tự xử lý PII, masking và duplicate keys

Một lỗi thường gặp là tạo **duplicate key từ safe_text đã mask**:

- “Gửi cho A@example.com” → “gửi cho [email]”.
- “Gửi cho B@example.com” → “gửi cho [email]”.

Hai phản hồi khác nhau trở thành một chuỗi giống nhau sau redaction. Nếu dùng **safe_text làm khóa duy nhất**, hệ thống có thể **gộp nhầm các sự kiện hợp lệ**.

Khuyến nghị:

| Mục đích | Khóa gợi ý | Quyền truy cập |
| --- | --- | --- |
| Dòng/sự kiện nguồn | **record_id, event_id** | Theo source contract |
| Tìm feedback trùng về nội dung | canonical match key **trong vùng tin cậy** | Hạn chế, có retention |
| Chia nhóm rò rỉ train/test | dedup cluster ID tạo trong preprocessing có kiểm soát | Không chứa raw PII |
| Phân tích từ khóa không PII | safe_text sau redaction | Theo chính sách analytics |
| Liên kết người dùng hợp lệ | keyed token / canonical user ID được cấp quyền | Hệ thống riêng tư quản lý |

**Hash của email/phone có thể bị dò ngược bằng từ điển** khi đầu vào có entropy thấp. Khi cần pseudonymization, dùng mô hình khóa bảo mật được cấp quyền, có rotation/retention và không ngộ nhận đó là anonymization.

## 24. Số tiền và dấu thập phân tiếng Việt: không chỉ bỏ mọi dấu chấm

Ví dụ trong toy:

- “**150.000đ**” thường được hiểu **150.000 đồng** (dấu chấm phân cách nghìn).
- “**150 000 đ**” cũng có thể cùng giá trị **150.000 đồng**.
- “**1,5 triệu**” có dấu phẩy thập phân, biểu diễn **1.500.000 đồng** nếu đơn vị đúng.
- “**10%**” là tỷ lệ, không phải 10 đồng.
- “**2 km**” là khoảng cách, không phải số tiền.
- “**45 phút**” là thời lượng, không phải giá trị liên quan tới tiền.

Một phép chuẩn hóa **xóa tất cả dấu chấm/phẩy/số** có thể phá số tiền, phần trăm, mã booking #AB-1024, URL/domain và biểu tượng nhấn mạnh “!!!” trong sentiment. **Trích xuất số là một nhánh có schema và đơn vị**, không phải thay thế toàn bộ văn bản gốc bằng chuỗi đã gộp số.

## 25. Python: parser tiền đơn giản có giới hạn locale

Code minh họa chỉ nhận **giá trị VND đã nhóm nghìn** và hậu tố “đ”. Nó **không** xử lý toàn bộ biến thể tiền tệ hoặc biểu thức số tiếng Việt:

~~~python
import re

# Một số nguyên có nhóm nghìn bằng dấu chấm hoặc dấu cách,
# theo ngay sau bởi "đ". Đặt rule rõ ràng trước khi dùng.
MONEY_VND_RE = re.compile(
    r"(?<!\w)(\d{1,3}(?:[.\u00a0 ]\d{3})+)\s*đ(?!\w)",
    re.IGNORECASE
)

def money_vnd_grouped(text):
    matches = []
    for m in MONEY_VND_RE.finditer(text):
        digits = re.sub(r"[.\s]", "", m.group(1))
        matches.append(int(digits))
    return matches

assert money_vnd_grouped(records[3]["canonical"]) == [150000]
assert money_vnd_grouped(records[4]["canonical"]) == [150000]
assert money_vnd_grouped(records[6]["canonical"]) == []
assert money_vnd_grouped("Giảm 10%, chờ 45 phút") == []
~~~

**Hạn chế bắt buộc ghi rõ:** pattern không bắt “150000đ” không nhóm nghìn, “150k”, “150 nghìn”, tiền có ký hiệu ₫ hoặc decimal notation quốc tế; có thể cần xử lý dấu cộng/trừ và currency khác. Khi ambiguity cao, báo **PARSE_UNKNOWN** và lưu vị trí span/đơn vị thay vì tự ép giá trị. Tất cả giá trị trong toy đều **giả định**, không dùng làm số tài chính thật.

## 26. Từ tiếng Việt thường gồm nhiều âm tiết, không tách theo dấu cách

Trong tiếng Anh, split theo khoảng trắng đôi khi tạo gần đúng danh sách từ để khám phá nhanh; trong tiếng Việt, dấu cách thường phân chia **âm tiết**, còn **từ** có thể có nhiều âm tiết:

| Cụm văn bản | Tách theo space | Cách hiểu từ vựng có thể phù hợp |
| --- | --- | --- |
| “học sinh” | học / sinh | **học_sinh** |
| “dịch vụ” | dịch / vụ | **dịch_vụ** |
| “bất động sản” | bất / động / sản | **bất_động_sản** |
| “phí phát sinh” | phí / phát / sinh | **phí** + **phát_sinh** hoặc khái niệm **phí_phát_sinh** tùy task |
| “không hài lòng” | không / hài / lòng | **không** + **hài_lòng**, quan hệ phủ định quan trọng |
| “đặt xe” | đặt / xe | Có thể hai từ hoặc một cụm nghiệp vụ |

Do đó **n_tokens_by_split ≠ n_words_vietnamese**. Không đánh giá chính xác của một word segmenter bằng việc nó tạo số token giống một split khoảng trắng.

**Từ ghép và phrase chuyên ngành cần định nghĩa theo task**: “nhận xe”, “trả xe”, “phí phát sinh”, “xác nhận đơn” có thể được xem là bigram/phrase ngay cả khi segmenter không nối chúng thành một token.

## 27. Word segmentation: công cụ nào và kỳ vọng nào?

Các lựa chọn phổ biến khi thiết kế pipeline tiếng Việt:

1. **Vietnamese word segmenter chuyên dụng**, ví dụ VnCoreNLP hoặc phương pháp dựa trên từ điển/mô hình: trả về các token như “hài_lòng”. Cần kiểm tra version, license, domain và chi phí chạy.
2. **Language-specific tokenizer trong thư viện NLP**: có thể phân đoạn khác nhau tùy model.
3. **Whitespace/syllable tokens + word n-grams**: baseline nhẹ, hữu ích cho keyword discovery, nhưng không được gọi là phân đoạn từ đầy đủ.
4. **Subword tokenizer (BPE/WordPiece/SentencePiece)**: phục vụ mô hình, token có thể là mảnh của một âm tiết/từ, **không** tương đương đơn vị ngôn ngữ học.

Đối với văn bản hỗn hợp **tiếng Việt, tiếng Anh, tên sản phẩm, mã đơn và emoji**, cần kiểm tra các trường hợp:

- “check-in”, “app”, “booking”, “OTP”, “QR”.
- “Q.1”, “TP.HCM”, “10%”, “150.000đ”.
- Hashtag, emoji ZWJ, URL đã che.
- Tên người/địa điểm có dấu, viết tắt và lỗi gõ.
- Phrase phủ định/đối lập: “không hài lòng”, “không tệ”, “tốt nhưng phí cao”.

**Không dùng kết quả của một segmenter làm “ground truth duy nhất”**; nếu muốn benchmark, tạo tập tokenization đã được chuyên gia/người gắn nhãn nhất quán theo guideline của bài toán.

## 28. Phủ định, stopwords và dấu câu có thể đổi nhãn cảm xúc

Trong toy:

- R01/R02 có “hài lòng” **mang nghĩa tích cực**.
- R03 có “**Không hài lòng**” **mang nghĩa tiêu cực**.
- R11 có “**không tệ**” thường mang nghĩa khen nhẹ/litotes.
- R06 có “**tốt ... nhưng PHÍ cao**”: **mixed sentiment**, không thể gán positive chỉ vì thấy “tốt”.

Nếu xóa “không”, “nhưng”, “chưa”, “chẳng” với một stopword list phổ quát, mô hình sentiment dễ sai. Dấu chấm than “!!!” và emoji “👍”/“😊” cũng có thể là tín hiệu.

Vì thế:

| Phép làm sạch | Cho keyword search | Cho sentiment |
| --- | --- | --- |
| NFC + whitespace | Thường an toàn | Thường an toàn |
| Lower/casefold | Thường hữu ích | Có thể mất nhấn mạnh uppercase |
| Bỏ toàn bộ dấu câu | Có thể mất URL, mã, phrase | Có thể mất cường độ/cấu trúc |
| Bỏ stopwords | Cần kiểm chứng | **Rủi ro cao** với phủ định |
| Bỏ emoji | Tùy task | Có thể mất tín hiệu |
| Bỏ dấu tiếng Việt | Có thể dùng làm search fallback | Thường nguy hiểm |
| Gộp từ đồng nghĩa/teencode | Cần từ điển và review | Phải kiểm tra nghĩa theo ngữ cảnh |

**Một mô hình transformer có tokenizer riêng** thường muốn nhận đầu vào raw/canonical (sau redaction theo policy), không phải chuỗi bị stopword-stripping. Làm sạch cho bag-of-words không mặc định phù hợp với mô hình ngôn ngữ.

## 29. Python: đếm tín hiệu cụm từ mà không xóa phủ định

Ta dùng **safe_text** ở mục 22, đã có NFC, whitespace, casefold và masking. Chỉ số sau là **phrase-occurrence flags theo record**, không phải word-segmentation thật hay mô hình sentiment.

~~~python
from collections import Counter

valid = [r for r in records if not r["is_empty"]]
labels = Counter(r["label"] for r in records)
assert labels == {
    "positive": 3, "negative": 4,
    "mixed": 1, "neutral": 3, "missing": 1,
}

def count_containing(phrase):
    return sum(phrase in r["safe_text"] for r in valid)

assert count_containing("hài lòng") == 3
assert count_containing("không hài lòng") == 1
assert count_containing("không tệ") == 1
assert count_containing("phí") == 3
assert count_containing("phí phát sinh") == 2
assert sum(
    ("👍" in r["safe_text"] or "😊" in r["safe_text"])
    for r in valid
) == 2

print("Records:", len(records))
print("Nonempty:", len(valid))
print("Labels:", dict(labels))
print("Contains 'hài lòng':", count_containing("hài lòng"))
print("Contains 'không hài lòng':",
      count_containing("không hài lòng"))
~~~

Ở R03, phrase **“hài lòng” xuất hiện như substring**, nhưng **phản hồi là negative** vì có “Không” đứng trước. Vì vậy:

\[
\boxed{
3\ \text{records chứa “hài lòng”}
\ \not\Rightarrow\
3\ \text{records hài lòng}.
}
\]

Hai records positive R01/R02 chứa “hài lòng”; record R03 negative chứa “không hài lòng”. Một phép đếm raw keyword sẽ **overcount positive** nếu không xem phạm vi phủ định. Cũng không suy hai người thật đều hài lòng, vì R01/R02 trùng nội dung có thể đến từ cùng/khác nguồn.

## 30. Baseline phân loại theo cụm từ: chỉ để kiểm tra edge cases

Một luật đơn giản có thể giúp phát hiện lỗi preprocessing, nhưng **không đủ để gắn nhãn sentiment thật**:

~~~python
def toy_phrase_rule(clean_text):
    if not clean_text:
        return "missing"
    if "không hài lòng" in clean_text:
        return "dissatisfied_phrase"
    if "không tệ" in clean_text:
        return "mild_positive_phrase"
    if "hài lòng" in clean_text:
        return "satisfied_phrase"
    if "phí phát sinh" in clean_text:
        return "fee_phrase"
    return "other"

rule_counts = Counter(
    toy_phrase_rule(r["safe_text"]) for r in records
)
assert rule_counts == {
    "satisfied_phrase": 2,
    "dissatisfied_phrase": 1,
    "fee_phrase": 2,
    "mild_positive_phrase": 1,
    "other": 5,
    "missing": 1,
}
~~~

**R06** “tốt 👍 nhưng PHÍ cao” có nhãn *mixed*, nhưng rule này trả về **other**. Đó là **giới hạn có chủ đích**: không kết luận hiệu quả phân loại chỉ dựa trên vài test tự đặt. Cần gold labels, dữ liệu đại diện và metric riêng (precision, recall, F1, confusion matrix) nếu mục tiêu là sentiment classification.

## 31. Exact duplicates và near duplicates khác nhau

| Loại | Ví dụ | Có nên xóa record? |
| --- | --- | --- |
| **Duplicate event do retry** | Một event_id gửi hai lần | Thường phải dedup theo **event_id** |
| **Exact canonical text duplicate** | R01/R02 sau NFC và trim | Chỉ group, không mặc định xóa phản hồi |
| **Near duplicate khác dấu câu** | “Xe tốt!” và “Xe tốt!!” | Xem task; cường độ cảm xúc có thể khác |
| **Near duplicate paraphrase** | “Đợi lâu quá” và “Chờ nhận xe quá lâu” | Có thể giống chủ đề, không phải cùng sự kiện |
| **Negation flip** | “Hài lòng” và “Không hài lòng” | **Tuyệt đối không** gộp vì similarity cao |
| **Chỉ khác mã đơn/địa chỉ** | “Đơn #AB-1024 lỗi” và “Đơn #AB-1025 lỗi” | Hai đơn độc lập, không gộp tự động |
| **PII masked collision** | Hai email khác nhau → [email] | Không dùng safe text để tạo event key |

Các thuật toán **edit distance, TF-IDF cosine, MinHash, embeddings** có thể giúp tìm ứng viên near-duplicate. Nhưng ngưỡng tương đồng phải đánh giá với nhãn “same event / same meaning / same topic” tùy bài toán, vì đây là **ba định nghĩa khác nhau**.

Đặc biệt, embedding có thể coi “Không giao đúng giờ” rất gần “Giao đúng giờ”. **Giống ngữ nghĩa chủ đề** không đồng nghĩa **cùng ý kiến**. Với dữ liệu nhỏ như toy, một phép review có quyền của các cặp gần nhau có thể đáng tin hơn tự động merge.

## 32. Số dòng nguồn, số khách và số ý kiến là ba mẫu số khác nhau

Trong corpus demo:

\[
N_{\mathrm{records}}=12,\quad
N_{\mathrm{nonempty}}=11,\quad
N_{\mathrm{unique\ canonical}}=10.
\]

Nhưng **không biết số người duy nhất** vì không có canonical user_id được phép dùng. Nếu R01 và R02 thực sự đến từ hai khách khác nhau, việc loại một record sẽ làm sai **số người phản hồi**; nếu chúng do một webhook retry, phải dedup ở event level.

Tỷ lệ nhãn negative trong **11 records có nội dung**:

\[
\boxed{4/11\approx36{,}36\%.}
\]

Đó là tỷ lệ của **11 dòng toy**, không phải **tỷ lệ khách không hài lòng trong sản phẩm**. Nếu chỉ lấy 10 unique text groups và mọi nhãn giữ nguyên sau grouping, nhóm negative vẫn có 4 nhóm, nên tỷ lệ theo **unique texts** sẽ là **4/10=40%**. Hai số có **mẫu số khác nhau**, không có số nào “đúng tuyệt đối” ngoài estimand đã định.

**Không chia nhãn của một nhóm văn bản thành rate người dùng** khi thiếu ID/ngữ cảnh. Cần đo khả năng **self-selection**: người bực mình có thể viết feedback nhiều hơn.

## 33. Phương pháp tách câu, mã và thông tin thời lượng

Tiếng Việt còn nhiều trường hợp khiến sentence split bằng dấu chấm không đáng tin:

- **“Q.1”**, **“TP.HCM”** hoặc **“P. Nguyễn Thị Minh Khai”** có dấu chấm trong viết tắt.
- **“150.000đ”** dùng dấu chấm làm phân cách nghìn.
- URL chứa dấu chấm, đường dẫn và query string.
- **“!!!”**, **“…”**, emoji và newline có thể là ranh câu.
- Văn bản không có dấu kết thúc hoặc có nhiều câu trong một ticket.

Nếu cần sentence segmentation, dùng một parser phù hợp ngôn ngữ/miền và có test cho **abbreviations, decimals, URLs, quoted text và emoji**. Nếu chỉ cần topic keywords, một view theo record với phrase n-grams có thể đã đủ; không thêm công đoạn sentence splitting không cần thiết.

Đối với số **“45 phút”**, nên trích xuất theo schema như **duration_value=45, duration_unit="minute"** nếu mục tiêu tìm complaints về trễ, nhưng giữ ngữ cảnh: “đến muộn 45 phút” khác “đến đúng giờ, chờ 45 phút trước khi đi chơi”. **Numeric parser không thay semantic classifier.**

## 34. Teencode, viết tắt và lỗi gõ: từ điển cần có version

Văn bản người dùng có thể viết “ko”, “kh”, “k”, “hok”, “dc”, “đc”, “nv”, “ship”, “fee”, “app lag”, hoặc bỏ dấu. Không có bản đồ thay thế một–một luôn đúng.

Ví dụ:

| Dạng | Khả năng giải nghĩa | Rủi ro |
| --- | --- | --- |
| “ko hài lòng” | “không hài lòng” | “ko” trong mã/tên riêng có thể khác |
| “dc” | “được” hoặc một abbreviation khác | Đổi sai khi không có ngữ cảnh |
| “nv” | “nhân viên” | Có thể là ký hiệu vận hành khác |
| “trễ xíu” | Lời phàn nàn mức nhẹ | Không tự gán mức độ nghiêm trọng |
| “ok” | Đồng ý, phản hồi ngắn | “OK nhưng phí cao” không thuần positive |

Thiết kế **dictionary of mappings** có source, version, confidence và ví dụ false positives; chỉ apply nếu đúng domain/context. Giữ **original_text** vì người đánh giá có thể cần xem cách viết thật.

Đừng tự thêm một thư viện sửa chính tả rồi tuyên bố đã hết lỗi đánh máy tiếng Việt. Từ điển tổng quát có thể sửa sai tên địa danh, tên sản phẩm và tiếng lóng.

## 35. Unicode security: confusables và hướng hiển thị

Văn bản có thể dùng các chữ trông giống nhau nhưng là **code points khác script**. Ví dụ chữ Latin “a” và Cyrillic “а” nhìn gần giống trong một số font. NFC **không** hợp nhất mọi ký tự trông giống nhau.

Rủi ro:

- Bỏ sót keyword/PII detection vì homoglyph substitutions.
- Đánh lừa hiển thị mã đơn/link hoặc tên miền.
- Bidi controls làm thứ tự chữ hiển thị khác thứ tự code points.
- Invisible characters chèn vào username hoặc từ khóa để tránh matching.

Biện pháp: phân biệt **text analytics** với **security validation**. Dùng policy riêng cho **identifier/url/email validation**, script-mixing alerts, Unicode confusables review, và không biến các chuỗi thành một ID mới bằng phép so khớp “nhìn giống” tùy tiện. Nếu mục tiêu là phòng chống giả mạo, cần quy tắc bảo mật chuyên biệt.

**Không viết quy tắc xóa mọi non-ASCII để giải quyết vấn đề**: nó phá tiếng Việt và vẫn không bảo đảm an toàn.

## 36. Chia train/test theo nhóm và thời gian, tránh “học thuộc phản hồi”

Nếu muốn huấn luyện một sentiment/topic model:

1. Chọn target label guideline, xác định unit **record, conversation, user hay case**.
2. Group những records từ cùng **customer/ticket/event** hoặc canonical duplicate cluster theo policy, trước khi chia dữ liệu.
3. Nếu dự báo phản hồi tương lai, có **temporal holdout** để đo drift.
4. Chỉ fit vocabulary/TF-IDF/IDF weights, feature selection và ML model trên **train** của mỗi fold.
5. Dùng validation để chọn preprocessing hyperparameters; test chỉ đánh giá cuối.
6. Không dùng raw PII hoặc booking identifiers làm đặc trưng dự báo vô tình **rò nhãn**.
7. Báo performance theo nguồn, thiết bị, độ dài, ngôn ngữ và các nhóm có thể bị thiếu dữ liệu.

**Ví dụ leakage:** nếu R01 nằm trong train và R02 (cùng canonical text) nằm trong test, mô hình có thể dự đoán đúng bằng cách nhớ cụm câu, nhưng không phản ánh khả năng tổng quát cho feedback mới. Cũng cần tránh leaky feature “ticket closed as unhappy” vốn chỉ có sau khi người xử lý gắn nhãn sentiment.

**Corpus demo 12 dòng không đủ để huấn luyện mô hình đáng tin.** Bài chỉ cung cấp pipeline và guardrails, không khẳng định chất lượng production.

## 37. Đánh giá chất lượng làm sạch: không chỉ tỷ lệ thành công của regex

Nên có **hai lớp QA**:

| Lớp | Kiểm tra | Ví dụ |
| --- | --- | --- |
| **Kỹ thuật** | Decode valid, NFC, no unexpected control, empty rate, duplicate rate | 12 records, 1 empty, 1 extra duplicate |
| **Ngữ nghĩa** | Có giữ phủ định, mã, tiền, emoji, phrase và entity? | “không hài lòng” vẫn negative |
| **Quyền riêng tư** | PII recall/false negatives trên tập được gắn nhãn có quyền | Email/phone/địa chỉ đã che đúng policy? |
| **Truy xuất nguồn** | ID, source, transform version, checksum/lineage | Có truy tìm được lý do đổi text? |
| **Downstream** | Precision/recall/F1 cho labels; search recall/precision; topic coherence + human review | Có lợi ích so baseline ít preprocessing? |
| **Độ bền** | Emoji, teencode, dialects, source drift, new app version | Corpus mới không phá pipeline |

Đừng chọn transform chỉ vì **vocabulary size giảm** hoặc “tỷ lệ token hợp lệ cao”. Một phép strip accents làm vocabulary nhỏ hơn nhưng có thể làm mất ý nghĩa. Tương tự, PII masking có thể giảm thông tin cá nhân nhưng tạo **collisions** không nên dùng làm duplicate identity.

## 38. Quality gates nên báo theo đúng mẫu số

Trên toy, chỉ một số tiêu chí có số cụ thể:

| Metric | Tử số/mẫu số | Giá trị toy |
| --- | --- | ---: |
| **Nonempty rate** | 11/12 records | **91,67%** |
| **Empty rate** | 1/12 records | **8,33%** |
| **Extra exact-canonical duplicate rate** | 1/11 nonempty records | **9,09%** theo cách tính “extra rows” |
| **URL-present rate** | 1/11 nonempty | **9,09%** |
| **Email-present rate** | 1/11 nonempty | **9,09%** |
| **Keyword “không hài lòng”** | 1/11 nonempty | **9,09%** |
| **Negative manual label rate** | 4/11 nonempty | **36,36%** |

**Một tỷ lệ URL/email được phát hiện bằng regex toy không phải PII recall** vì không có tập nhãn đầy đủ về mọi PII thật. Và 1/11 extra duplicate rate **khác** tỷ lệ **2/11 records nằm trong nhóm duplicated**. Hãy định nghĩa numerator rõ trước khi so dashboard qua kỳ.

## 39. Python: QA và xuất báo cáo không tiết lộ raw text

Mã tiếp nối **records** đã tạo và chuẩn hóa. Báo cáo chỉ gồm aggregate counts/cờ, không in raw/canonical text chứa email:

~~~python
from collections import Counter

nonempty = [r for r in records if not r["is_empty"]]
keys = [r["match_key"] for r in nonempty]
key_freq = Counter(keys)

qa = {
    "record_count": len(records),
    "nonempty_count": len(nonempty),
    "empty_count": sum(r["is_empty"] for r in records),
    "unique_nonempty_canonical": len(key_freq),
    "extra_exact_duplicate_rows":
        sum(count-1 for count in key_freq.values()),
    "records_in_duplicate_groups":
        sum(count for count in key_freq.values() if count > 1),
    "email_present_count":
        sum(r["has_email"] for r in records),
    "url_present_count":
        sum(r["has_url"] for r in records),
    "negative_label_count":
        sum(r["label"] == "negative" for r in records),
}

assert qa == {
    "record_count": 12,
    "nonempty_count": 11,
    "empty_count": 1,
    "unique_nonempty_canonical": 10,
    "extra_exact_duplicate_rows": 1,
    "records_in_duplicate_groups": 2,
    "email_present_count": 1,
    "url_present_count": 1,
    "negative_label_count": 4,
}
print(qa)  # No raw text or restricted canonical values.
~~~

**Cảnh báo về privacy:** Một dashboard phân nhóm quá nhỏ vẫn có thể làm lộ thông tin gián tiếp khi kết hợp metadata. Trên corpus thật cần **minimum cohort size, access control, suppression** và chính sách thống kê dữ liệu nhạy cảm; việc chỉ in count không tự bảo đảm anonymization.

## 40. SQL — đối soát metadata làm sạch, không tự nhận SQL đã normalize NFC

Giả sử Python đã thực hiện normalization/redaction trong vùng có quyền và xuất **metadata không chứa raw text/PII**. SQL PostgreSQL-style dưới đây kiểm tra row count, label, duplicate groups và redaction flags. **Đây là dữ liệu giả định trong câu lệnh VALUES**, không đọc hệ thống thật.

~~~sql
WITH cleaned_meta(
    record_id, sentiment_label, duplicate_group,
    is_empty, has_email, has_url
) AS (
    VALUES
      ('R01','positive','G01',FALSE,FALSE,FALSE),
      ('R02','positive','G01',FALSE,FALSE,FALSE),
      ('R03','negative','G03',FALSE,FALSE,FALSE),
      ('R04','negative','G04',FALSE,FALSE,FALSE),
      ('R05','negative','G05',FALSE,FALSE,FALSE),
      ('R06','mixed',   'G06',FALSE,FALSE,FALSE),
      ('R07','neutral', 'G07',FALSE,FALSE,FALSE),
      ('R08','neutral', 'G08',FALSE,FALSE,TRUE),
      ('R09','neutral', 'G09',FALSE,TRUE,FALSE),
      ('R10','negative','G10',FALSE,FALSE,FALSE),
      ('R11','positive','G11',FALSE,FALSE,FALSE),
      ('R12','missing', NULL, TRUE,FALSE,FALSE)
),
group_summary AS (
    SELECT
        duplicate_group,
        COUNT(*) AS group_n
    FROM cleaned_meta
    WHERE is_empty IS FALSE
    GROUP BY duplicate_group
),
qa AS (
    SELECT
        COUNT(*) AS record_n,
        COUNT(DISTINCT record_id) AS distinct_record_n,
        COUNT(*) FILTER (WHERE NOT is_empty) AS nonempty_n,
        COUNT(*) FILTER (WHERE is_empty) AS empty_n,
        COUNT(DISTINCT duplicate_group)
            FILTER (WHERE NOT is_empty) AS unique_text_n,
        COUNT(*) FILTER (WHERE has_email) AS email_n,
        COUNT(*) FILTER (WHERE has_url) AS url_n,
        COUNT(*) FILTER (
            WHERE sentiment_label='negative'
        ) AS negative_n
    FROM cleaned_meta
),
duplicate_info AS (
    SELECT
        COALESCE(SUM(group_n-1),0) AS extra_dup_n,
        COALESCE(SUM(group_n) FILTER (
            WHERE group_n>1
        ),0) AS records_in_dup_groups
    FROM group_summary
)
SELECT
    record_n,
    distinct_record_n,
    nonempty_n,
    empty_n,
    unique_text_n,
    email_n,
    url_n,
    negative_n,
    extra_dup_n,
    records_in_dup_groups,
    (record_n=12
      AND distinct_record_n=12
      AND nonempty_n=11
      AND empty_n=1
      AND unique_text_n=10
      AND extra_dup_n=1
      AND email_n=1
      AND url_n=1
    ) AS qa_toy_pass
FROM qa
CROSS JOIN duplicate_info;
~~~

Kết quả kỳ vọng: **record_n 12, nonempty_n 11, empty_n 1, unique_text_n 10, extra_dup_n 1, records_in_dup_groups 2, email_n 1, url_n 1, negative_n 4**, và **qa_toy_pass=TRUE**.

**Lưu ý:** SQL trên dùng duplicate_group đã xác định ở bước xử lý văn bản; nó không thực thi NFC. PostgreSQL lower(), collation và regex **không mặc định là một bộ Unicode Vietnamese canonicalization/word segmentation tương đương Python**. Nếu chuyển toàn bộ xử lý sang DB, phải định nghĩa cùng Unicode version, normalization method, collation, tests và QA diff.

## 41. R — chuẩn hóa NFC với thư viện được version

R base có thể làm việc với UTF-8 qua hàm như **enc2utf8** và **iconv**, nhưng **không tự cung cấp một quy trình Unicode NFC đầy đủ** tương đương thư viện normalization chuyên dụng. Ví dụ dưới sử dụng package **stringi**, cần cài đặt/cố định phiên bản trong môi trường thực hành; Worker không chạy hay cài package trong bước viết tài liệu.

~~~r
input <- c(
  "Giao xe đúng giờ, rất hài lòng!",
  "  Giao  xe đu\u0301ng giờ, râ\u0301t hài lòng!  "
)

if (!requireNamespace("stringi", quietly=TRUE)) {
  stop("Please install/version-control the stringi package")
}

clean_one <- function(x) {
  v <- stringi::stri_trans_nfc(enc2utf8(x))
  v <- stringi::stri_replace_all_fixed(v, "\u200b", "")
  v <- stringi::stri_replace_all_regex(
    v, "\\p{White_Space}+", " "
  )
  stringi::stri_trim_both(v)
}

out <- vapply(input, clean_one, character(1))
stopifnot(
  length(out)==2,
  identical(unname(out[[1]]), unname(out[[2]])),
  identical(unname(out[[1]]),
            "Giao xe đúng giờ, rất hài lòng!")
)

print(out)
~~~

**Cần phân biệt encoding và normalization:** enc2utf8 chuyển/đánh dấu text về UTF-8 khi nguồn được nhận diện đúng, nhưng không sửa mọi mojibake; **stri_trans_nfc** mới thực hiện canonical Unicode normalization. Nếu nguồn bytes lỗi, cần kiểm tra từ bước decode, không coi mọi chuỗi R hợp lệ là nội dung tiếng Việt đúng.

## 42. Kiểm tra các thuộc tính quan trọng của pipeline

Một cleaning pipeline nên có **unit tests** chứ không chỉ xem “đã chạy không báo lỗi”.

~~~python
import unicodedata as ud

# 1. Idempotence: normalize lần 2 không đổi kết quả.
samples = [
    r["text"] for r in records
] + ["a\u0301", "Xe\u00a0đẹp", "\u200b", "👍\u200d🔥"]
for sample in samples:
    one = canonical_text(sample)
    two = canonical_text(one)
    assert one == two
    assert ud.is_normalized("NFC", one)

# 2. Preserve Vietnamese accents and negation.
assert canonical_text("Không hài lòng") == "Không hài lòng"
assert canonical_text("ma") != canonical_text("má")
assert "không" in canonical_text(
    "KHÔNG HÀI LÒNG"
).casefold()

# 3. Preserve ID punctuation in canonical free text.
assert "#AB-1024" in canonical_text(
    "Mã đặt #AB-1024 bị lỗi."
)

# 4. Safe text contains no demonstration email or URL.
assert "[email]" in records[8]["safe_text"]
assert "[url]" in records[7]["safe_text"]
assert "@" not in records[8]["safe_text"]

# 5. No record loss from cleaning.
assert len(records) == 12
assert len({r["id"] for r in records}) == 12

# 6. Duplicate vs missing are separate cases.
assert records[0]["match_key"] == records[1]["match_key"]
assert records[11]["is_empty"] is True
~~~

Các asserts trên **chỉ chứng minh một số bất biến của toy**. Chúng không chứng minh khả năng detect mọi PII, accuracy của word segmentation, loại bỏ tất cả homoglyph attacks, hay đúng nhãn cảm xúc trên dữ liệu thật.

## 43. Sơ đồ xử lý văn bản có kiểm soát

~~~mermaid
flowchart TD
    A["Bytes, source metadata, record ID, consent"] --> B["Decode theo charset đã xác minh"]
    B --> C{"Decode và schema hợp lệ?"}
    C -->|"Không"| D["Quarantine, log metadata lỗi, review nguồn"]
    C -->|"Có"| E["Restricted raw + source lineage theo retention"]
    E --> F["Định dạng input: plain, HTML hay Markdown?"]
    F --> G["NFC, whitespace policy, selective controls"]
    G --> H["Canonical text + version, NULL/EMPTY flag"]
    H --> I["Duplicate candidate group trong vùng tin cậy"]
    I --> J["PII/URL detection + redaction/QA"]
    J --> K{"Đạt privacy và completeness policy?"}
    K -->|"Không"| L["REVIEW_REQUIRED, không export text"]
    K -->|"Có"| M["Safe text + task-specific features"]
    M --> N["Vietnamese segmentation / phrase / number parser"]
    N --> O["QA ngữ nghĩa, leakage, performance theo task"]
    O --> P["Dashboard/modeling/report có provenance"]
~~~

Sơ đồ mô tả **quy trình khái niệm**; dữ liệu thật có thể cần PII checks trước cả canonicalization, thêm vòng review sau output và không được lưu raw nếu policy không cho phép. Một mô hình “đã che PII” vẫn có nguy cơ lộ qua **ngữ cảnh định danh gián tiếp**.

## 44. Bài tập độc lập: làm sạch mười phản hồi từ một kênh khác

Đây là **bộ bài tập giả định độc lập** với R01–R12. Không cộng số dòng, nhãn hoặc tỷ lệ với ví dụ chính. Một kênh khác xuất 10 phản hồi E01–E10; thứ tự cột là **record_id / text / nhãn kiểm thử**. Các ID chỉ định danh dòng, không đại diện cho user; phân bố nhãn được tác giả tạo ra.

| ID | Nội dung hiển thị | Nhãn |
| --- | --- | --- |
| **E01** | Xe đến đúng giờ. | positive |
| **E02** | Xe  đến đúng giờ. | positive |
| **E03** | Không hài lòng, trả xe muộn 20 phút. | negative |
| **E04** | Phí 120.000đ và giảm 10%. | negative |
| **E05** | Phí 120 000 đ và giảm 10%. | negative |
| **E06** | Xem https://example.org/p?id=2&src=sms | neutral |
| **E07** | Email: nhan@example.org | neutral |
| **E08** | 👍 Ổn! | positive |
| **E09** | *Chỉ có U+200B zero-width space* | missing |
| **E10** | Mã #VN-002 đã xử lý. | neutral |

Trong E02, chữ **“đến”** có **ê + U+0301 combining acute**, có hai khoảng trắng giữa “Xe” và “đến”, đồng thời có space đầu/cuối. Trong E09, raw thực tế chứa **duy nhất U+200B**. Các chi tiết này được đưa vào dữ liệu Python ở phần lời giải; dạng bảng HTML/Markdown không phải biểu diễn chính xác của chuỗi byte.

### 44.1. Yêu cầu tự làm

1. Giải thích vì sao hai chuỗi **E01/E02** có thể không bằng nhau trước khi NFC/whitespace normalization.
2. Dùng pipeline **NFC → bỏ U+200B đã được nhận diện là noise → collapse whitespace → trim**, ghi canonical text của E01, E02, E09 và E10. Không xóa dấu tiếng Việt.
3. Tính số **source records**, số canonical **nonempty**, số empty và số **unique nonempty canonical** sau **casefold**.
4. Tính số dòng **extra duplicates** và số dòng **nằm trong nhóm duplicate** theo exact canonical matching. Vì sao hai con số khác nhau?
5. Tính số nhãn **positive/negative/neutral/missing**; tỷ lệ negative trên nonempty records (ghi mẫu số).
6. Chỉ ra ID có URL, ID có email, ID có emoji; minh họa safe_text sau redaction cho E06 và E07.
7. Hai cách viết **120.000đ** và **120 000 đ** có thể parse thành bao nhiêu VNĐ? Có nên gộp E04/E05 là **cùng phản hồi**?
8. Vì sao câu **“Không hài lòng”** cần giữ “Không”? Nếu chỉ tìm substring “hài lòng” sẽ gặp lỗi gì?
9. Khi dùng whitespace split, “trả xe muộn” và “đúng giờ” được chia thế nào? Nêu giới hạn so với Vietnamese word/phrase segmentation.
10. Tại sao không được xóa mọi ký tự **#** và **-** trước khi trích mã **#VN-002**? Nếu lowercasing mã có thể gây vấn đề gì?
11. Viết Python tạo bản ghi, chuẩn hóa và tính các QA metrics; thử idempotence.
12. Nếu E01/E02 là hai feedback từ **hai khách khác nhau**, việc drop E02 ảnh hưởng thế nào tới số records và positive rate?
13. Nếu muốn dựng sentiment model, đề xuất một cách **ngăn leakage** giữa E01/E02 khi chia train/test.
14. Nêu ít nhất ba rủi ro bảo mật/riêng tư khi lưu raw feedback và khi đưa safe text sang dịch vụ ngoài.
15. Viết readout 4–6 câu gửi Product/Data: quy mô corpus, số trùng, xử lý PII và giới hạn về ý nghĩa của nhãn/tỷ lệ.

**Hãy tự giải trước khi đọc đáp án.** Không gọi các string trong ví dụ này là dữ liệu khách hàng thật, và không dùng số lượng phản hồi để ước lượng sự hài lòng của toàn bộ người dùng sản phẩm.

## 45. Tự đối chiếu bài tập E01–E10

### 45.1. Canonical Unicode, khoảng trắng và trạng thái rỗng

| ID | Kết quả canonical | Ghi chú |
| --- | --- | --- |
| E01 | **Xe đến đúng giờ.** | Đã chuẩn |
| E02 | **Xe đến đúng giờ.** | Trùng E01 sau NFC/trim/collapse |
| E03 | Không hài lòng, trả xe muộn 20 phút. | Giữ phủ định và thời lượng |
| E04 | Phí 120.000đ và giảm 10%. | Giữ tiền và % |
| E05 | Phí 120 000 đ và giảm 10%. | Vẫn khác E04 về hình thức |
| E06 | Xem https://example.org/p?id=2&src=sms | URL trước masking |
| E07 | Email: nhan@example.org | Email trước masking |
| E08 | 👍 Ổn! | Giữ emoji và dấu |
| E09 | **Chuỗi rỗng** | U+200B đã xác định là noise |
| E10 | **Mã #VN-002 đã xử lý.** | Giữ #, gạch nối, số 0 |

Với **casefold canonical**, E01/E02 có cùng khóa “xe đến đúng giờ.”. E09 là một **chuỗi trống sau canonicalization**, **không** là một phản hồi trung lập.

### 45.2. Kiểm đếm và mẫu số

\[
\boxed{
N_{\mathrm{raw}}=10,\quad
N_{\mathrm{nonempty}}=9,\quad
N_{\mathrm{empty}}=1,\quad
N_{\mathrm{unique\ canonical}}=8.
}
\]

Nhóm trùng exact có E01/E02, gồm **2 records**. Số **extra rows beyond first** chỉ **1**.

| Nhãn | Records |
| --- | ---: |
| **positive** | **3** (E01, E02, E08) |
| **negative** | **3** (E03, E04, E05) |
| **neutral** | **3** (E06, E07, E10) |
| **missing** | **1** (E09) |
| **Tổng** | **10** |

Tỷ lệ negative trên những records có nội dung:

\[
\boxed{3/9=33{,}33\%}.
\]

Đây là tỷ lệ **theo records**, không theo người duy nhất hay toàn bộ khách hàng. Nếu group exact canonical và mỗi nhóm chỉ tính một, còn **8 nội dung không trống** với **3 nội dung negative**, nên tỷ lệ theo **unique canonical texts** là:

\[
\boxed{3/8=37{,}5\%}.
\]

Hai cách tính trả lời hai câu hỏi có mẫu số khác nhau.

### 45.3. Email, URL, emoji và masking

| Trường | Record | Safe text minh họa (casefold) |
| --- | --- | --- |
| URL | **E06** | **xem [url]** |
| Email | **E07** | **email: [email]** |
| Emoji | **E08** | **👍 ổn!** |

Ví dụ địa chỉ **nhan@example.org** thuộc miền reserved example.org. Redaction regex ở bài chỉ là demo; production phải kiểm tra email/phone/PII không bị phát hiện, identifier trong query string, lưu trữ raw và quyền chia sẻ.

### 45.4. Tiền và giữ ngữ nghĩa

Trong **ngữ cảnh đơn vị VNĐ và dấu nhóm nghìn**:

\[
120.000\mathrm{đ}=120\ 000\mathrm{đ}
=\boxed{120.000\ \mathrm{VNĐ}}.
\]

Nhưng E04/E05 **không phải exact canonical duplicate** theo policy bài này vì cách viết dấu câu/khoảng trắng khác nhau. Một **money extraction field** có thể cho cùng giá trị 120000 trong khi **event records và canonical text** vẫn riêng biệt. Không tự merge hai dòng vì con số trùng.

E03 chứa **“Không hài lòng”**. Nếu xóa phủ định, có thể gán nhãn sai thành tích cực; nếu dùng substring search “hài lòng”, cũng phải xem toàn bộ cụm. E10 chứa **#VN-002**: nếu bỏ #, dấu -, số 0 hoặc chuyển hoa/thường trái contract, có thể thay đổi identifier thực.

### 45.5. Tách từ và đào tạo mô hình

Whitespace split có thể tách **“trả xe muộn”** thành **trả / xe / muộn**, và **“đúng giờ”** thành **đúng / giờ**. Đây là một baseline âm tiết, chưa quyết định được cấu trúc từ ghép và quan hệ semantic. Với topic extraction nên xem cụm **“trả xe”**, **“xe muộn”**, **“đúng giờ”** cùng ngữ cảnh; với sentiment cần giữ **“không hài lòng”**.

Train/test split phải đặt E01/E02 vào **cùng nhóm leakage**, đồng thời group theo customer/conversation khi có identity được phép sử dụng. Nếu dự báo dữ liệu tương lai, tạo temporal holdout và không fit vocabulary/IDF trên tập test.

### 45.6. Python kiểm tra bài tập tự chứa

Đoạn mã này dùng **canonical_text** và **redact_demo** được định nghĩa ở phần trước; đây là **một bộ dữ liệu khác**, không nối vào **records** chính.

~~~python
from collections import Counter

exercise_rows = [
    ("E01", "Xe đến đúng giờ.", "positive"),
    ("E02", " Xe  đê\u0301n đúng giờ. ", "positive"),
    ("E03", "Không hài lòng, trả xe muộn 20 phút.",
     "negative"),
    ("E04", "Phí 120.000đ và giảm 10%.", "negative"),
    ("E05", "Phí 120 000 đ và giảm 10%.", "negative"),
    ("E06", "Xem https://example.org/p?id=2&src=sms",
     "neutral"),
    ("E07", "Email: nhan@example.org", "neutral"),
    ("E08", "👍 Ổn!", "positive"),
    ("E09", "\u200b", "missing"),
    ("E10", "Mã #VN-002 đã xử lý.", "neutral"),
]
exercise = []
for rid, raw, label in exercise_rows:
    c = canonical_text(raw)
    exercise.append({
        "id": rid,
        "label": label,
        "canonical": c,
        "match_key": c.casefold(),
        "is_empty": (c == ""),
        "safe_text": redact_demo(c).casefold(),
    })
assert len(exercise) == 10
assert exercise[0]["canonical"] == exercise[1]["canonical"]
assert exercise[8]["canonical"] == ""
assert exercise[9]["canonical"] == "Mã #VN-002 đã xử lý."

valid_e = [r for r in exercise if not r["is_empty"]]
key_count = Counter(r["match_key"] for r in valid_e)
label_count = Counter(r["label"] for r in exercise)

assert len(valid_e) == 9
assert len(key_count) == 8
assert sum(n-1 for n in key_count.values()) == 1
assert sum(n for n in key_count.values() if n > 1) == 2
assert label_count == {
    "positive": 3, "negative": 3,
    "neutral": 3, "missing": 1
}
assert exercise[5]["safe_text"] == "xem [url]"
assert exercise[6]["safe_text"] == "email: [email]"
assert exercise[7]["safe_text"] == "👍 ổn!"
assert money_vnd_grouped(exercise[3]["canonical"]) == [120000]
assert money_vnd_grouped(exercise[4]["canonical"]) == [120000]
assert sum(
    "không hài lòng" in r["match_key"] for r in valid_e
) == 1
assert all(
    canonical_text(r["canonical"]) == r["canonical"]
    for r in exercise
)
print({
    "raw_n": len(exercise),
    "nonempty_n": len(valid_e),
    "empty_n": len(exercise)-len(valid_e),
    "distinct_canonical": len(key_count),
    "extra_duplicates": sum(
        n-1 for n in key_count.values()
    ),
    "label_counts": dict(label_count)
})
~~~

**Mã này sử dụng kết quả chuẩn hóa và parser đơn giản đã định nghĩa ở các mục 17, 22 và 25.** Chúng không phải bộ thư viện production. Đặc biệt **đừng tự in raw text chứa email thật** vào stdout/CI logs nếu chuyển sang dữ liệu thực.

### 45.7. Readout mẫu cho bộ thực hành

> “Trong 10 phản hồi giả định E01–E10, có **9 phản hồi chứa nội dung** sau chuẩn hóa NFC/whitespace và **1 dòng rỗng** sau khi bỏ U+200B đã được xác định là nhiễu. Chỉ có **8 nội dung canonical phân biệt**, vì E01/E02 trùng nhau sau normalization, nhưng điều này chưa chứng minh hai records thuộc cùng người/sự kiện. Có **một URL và một email** được minh họa redaction, trong khi emoji, phủ định, mã #VN-002 và cách viết tiền 120.000đ được giữ hoặc parse theo nhánh task-specific. Nhãn negative là **3/9 = 33,33% trên nonempty records**, không phải tỷ lệ phàn nàn của quần thể khách hàng. Trước khi xây mô hình hoặc báo cáo thật, cần kiểm tra source encoding, PII recall, event IDs, segmentation quality và leakage giữa các tập dữ liệu.”

## 46. Những lỗi thường gặp khi làm sạch văn bản tiếng Việt

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| **Decode errors="ignore" rồi coi thành công** | Mất bytes và dấu mà không biết | Strict decode/quarantine và log metadata |
| **Thấy UTF-8 hợp lệ là nội dung đúng** | Mojibake vẫn có thể hợp lệ về Unicode | Nguồn charset và sample-language QA |
| **Coi NFC và NFKC giống nhau** | NFKC có thể đổi compatibility symbols/IDs | NFC mặc định cho free text; NFKC theo task |
| **Bỏ mọi ký tự category Mn** | Xóa dấu thanh/dấu phụ tiếng Việt | Giữ combining marks, NFC |
| **Chuyển tiếng Việt thành ASCII** | “ma”, “má”, “mã” trùng giả | Chỉ tạo search fallback có QA |
| **Bỏ mọi ký tự zero-width** | Có thể phá emoji ZWJ và script khác | Selective removal theo nguồn |
| **Coi U+200B và space thường giống nhau** | Exact match/trống có thể sai | Kiểm tra loại invisible char |
| **Gộp cả CR/LF của rich text** | Mất ranh câu/đoạn | Branch single-line vs multi-line |
| **Đếm len(text) là số từ** | Python len đo code points | Định nghĩa grapheme/word/token khác nhau |
| **Cắt đoạn bằng slicing code points rồi báo số ký tự hiển thị** | Có thể cắt dở grapheme | Grapheme segmentation đúng Unicode |
| **Dùng space split như bộ tách từ tiếng Việt** | “học sinh” thành hai tokens âm tiết | Word segmenter/phrases có kiểm chứng |
| **Tất cả tokenizer đều cùng “từ”** | Subword khác từ/ngữ đoạn | Ghi tokenizer/version, đúng estimand |
| **Xóa “không”, “chẳng”, “nhưng” như stopwords** | Đảo sentiment, mất lập luận | Giữ phủ định/đối lập |
| **Đếm “hài lòng” là positive không cần ngữ cảnh** | R03 negative chứa “Không hài lòng” | Context phrase/features/gold labels |
| **Bỏ emoji vì không phải chữ** | Mất cảm xúc hoặc thái độ | Giữ hoặc ánh xạ theo task |
| **Bỏ mọi dấu câu** | Mất URL, tiền, ID, nhấn mạnh | Feature-aware punctuation policy |
| **Xóa số 0, dấu - khỏi mã đơn** | Đổi business identifier | Parser riêng, preserve raw ID |
| **Lowercase mọi trường** | Mã có thể case-sensitive | Free text key khác identifier |
| **Tách câu bằng dấu chấm trần** | Q.1 và 150.000đ bị chia | Locale-aware sentence segmentation |
| **Nối mọi chữ số rồi đọc là tiền VND** | Lẫn 10%, 45 phút, 2 km | Locale + unit-aware numeric parser |
| **Gộp R04/R05 thành cùng event vì cùng 150k** | Numeric equality không là text/event identity | Giữ record ID và parse field riêng |
| **Regex HTML strip trên mọi văn bản** | Có thể làm mất text, xử lý script không đúng | Parser theo nguồn, không dùng thay sanitizer |
| **Che email rồi dedup theo safe_text** | Hai email khác nhau thành [email] | Dedup restricted canonical/event IDs |
| **Regex PII chạy không lỗi nghĩa là an toàn** | Bỏ sót address/phone/ẩn danh gián tiếp | DLP/PII QA đa nguồn, audit |
| **In raw feedback ra log để debug** | Lộ dữ liệu cá nhân | Safe aggregate logs và restricted access |
| **Hash email không khóa rồi gọi là ẩn danh** | Dễ dictionary attack/linkage | Keyed pseudonymization nếu có quyền |
| **Gộp duplicate text là cùng người** | Nhiều người có thể viết giống nhau | Dựa vào authorized identity/event keys |
| **Xóa mọi near duplicate** | “không hài lòng” gần “hài lòng” | Semantic/category-specific review |
| **Bỏ empty rows không ghi audit** | Thay đổi mẫu số ngầm | Giữ EMPTY status và count |
| **Biến NULL thành chuỗi “None”/“nan”** | Tạo keyword giả | Phân biệt null/empty/literal |
| **Coi nhãn missing là neutral** | Mô hình học nhãn sai | Missing outcome QA riêng |
| **Fit vocabulary trước khi chia train/test** | Future/test leakage | Fit transforms trên train từng fold |
| **Để R01 train, R02 test** | Memorization làm metric ảo | Group duplicates/identities |
| **Corpus có 12 dòng nhưng báo tỷ lệ quần thể** | Không có sampling representativeness | Giới hạn ở toy, cần sampling design |
| **Chỉ tối ưu giảm số tokens** | Có thể mất meaning/recall | Downstream metrics + human review |
| **Không version Unicode/tokenizer/normalization** | Khó tái lập khi library đổi | Pipeline version, unit tests, sample diff |
| **Dùng keyword model như causal evidence** | Text association không đo nguyên nhân | Thiết kế nhân quả riêng |

## 47. Checklist nghiệm thu pipeline làm sạch

### 47.1. Dữ liệu nguồn và quyền truy cập

- [ ] Có source_id, record_id, event time, ingestion time, consent/purpose và retention policy.
- [ ] Đã phân biệt bytes và Unicode text, xác minh charset trước decode.
- [ ] Decode errors được đưa vào quarantine hoặc quality flags, không silently ignore.
- [ ] UTF-8 BOM và U+FFFD được xử lý/điều tra theo nguồn.
- [ ] Có schema cho NULL/EMPTY/INVALID_ENCODING, không ép thành sentiment neutral.
- [ ] Raw text nếu được lưu thì chỉ ở vùng hạn chế quyền; nếu retention yêu cầu xóa thì phải xóa.
- [ ] Không đưa raw emails/phones/session URLs vào logs, prompts hoặc kênh ngoài không được phép.
- [ ] Có kiểm tra PII sensitivity và cấu hình export.

### 47.2. Unicode và ngữ nghĩa tiếng Việt

- [ ] Đã chọn rõ **NFC** hay NFKC/NFD theo từng trường và mục tiêu.
- [ ] Có unit tests cho **composed/decomposed Vietnamese accents**.
- [ ] Không vô ý bỏ dấu/combining marks hoặc tự chuyển tiếng Việt sang ASCII.
- [ ] Whitespace collapse đúng loại text (single-line vs rich text).
- [ ] U+200B và các invisible characters được xử lý có chọn lọc; không phá emoji ZWJ.
- [ ] Có tests cho NBSP, CRLF, tab, U+FFFD và Unicode mixed scripts.
- [ ] Không coi codepoint count bằng grapheme count hoặc word count.
- [ ] Casefold áp trên derived field, không làm hỏng mã đơn.
- [ ] Từ ghép, tiếng lóng, viết tắt, n-grams và tokenizer được kiểm tra theo domain.
- [ ] Đã giữ negation, contrast, emoji và useful punctuation cho sentiment task.
- [ ] Regex numbers có locale, currency, unit và ambiguity policy.
- [ ] HTML/Markdown được parse đúng source format; không dùng text extraction làm XSS sanitizer.

### 47.3. Duplicates, privacy và provenance

- [ ] Dedup event theo **stable event key**, không dedup user bằng text.
- [ ] Phân biệt exact canonical duplicates với near duplicates và repeated valid feedback.
- [ ] Không sinh duplicate business key từ safe_text sau masking vì collisions.
- [ ] PII detection được QA trên sample có nhãn theo quyền, không tin một regex demo.
- [ ] Có review false negatives/indirect identifiers và safe aggregate output rules.
- [ ] Có source, transform version, Unicode/tokenizer version và quality flags.
- [ ] Không để derived-text field truy xuất raw PII cho audience không có quyền.
- [ ] Empty rate, dedup rate, missing rate có numerator/denominator rõ.

### 47.4. Chất lượng downstream và sản xuất

- [ ] Chọn **business estimand**: record count, unique text, customer count hay topic occurrence.
- [ ] Đã đối soát trước–sau cleaning: record IDs, blank count và các semantic-critical examples.
- [ ] Có gold labels và review đa nguồn/đa thiết bị nếu dùng classifier.
- [ ] Train/validation/test không rò duplicate groups, customers hoặc future.
- [ ] Vocabulary/TF-IDF/feature selection chỉ fit trên train khi phù hợp.
- [ ] Có monitoring cho drift từ app version mới, region, slang và mixed languages.
- [ ] Có lưu sample diff được kiểm soát quyền, đủ khả năng rollback transform.
- [ ] Có threshold/owner xử lý spikes trong decode-error, PII exposure, empty và duplicate rates.
- [ ] Có kiểm tra fairness/coverage theo những nhóm được phép và đúng mục đích.
- [ ] Báo cáo nêu **limitations**, không coi text cleaning là chứng cứ về sentiment/cause.

## 48. Mẫu readout một trang gửi nhóm Product và Data

| Trường | Kết quả toy R01–R12 |
| --- | --- |
| **Business question** | Làm sạch phản hồi để đếm phrases/chủ đề mà không làm sai tiếng Việt |
| **Unit** | Một record_id; không có canonical user identity |
| **Nguồn** | Bộ học tập giả định, 12 dòng |
| **Input charset** | Giả định Unicode strings đã decode đúng; production cần xác nhận UTF-8 |
| **Unicode policy** | NFC cho free text; không strip dấu |
| **Whitespace policy** | Collapse/trim single-line; U+200B chỉ khi xác định là nhiễu |
| **Total source records** | **12** |
| **Nonempty/empty** | **11 / 1** |
| **Unique canonical nonempty texts** | **10** |
| **Exact duplicate group** | R01/R02; **2 trong nhóm**, **1 extra row** |
| **Nhãn tay** | Positive 3, Negative 4, Mixed 1, Neutral 3, Missing 1 |
| **Negative share (nonempty)** | **4/11 = 36,36%**, chỉ mô tả toy |
| **URL/email flags** | **1 URL**, **1 email** trước redaction |
| **Emoji** | **2 records** R06/R11 |
| **Keyword trap** | “hài lòng” có trong **3**, gồm **1 negative** “không hài lòng” |
| **Money parsing** | “150.000đ” và “150 000 đ” → **150.000 VNĐ** trong parser có giới hạn |
| **Identifier handling** | Giữ **#AB-1024** ở restricted field theo contract |
| **Safety policy** | Redaction demo, cần PII QA và retention/access controls |
| **Next steps** | Audit encoding/PII, benchmark Vietnamese tokenizer, gold labels, leakage-aware evaluation |

Một đoạn executive readout mẫu:

> “Bộ 12 phản hồi giả định được chuẩn hóa về **Unicode NFC** và xử lý whitespace có chọn lọc, không xóa dấu tiếng Việt hay từ phủ định. Sau làm sạch có **11 phản hồi chứa nội dung, 1 phản hồi trống và 10 văn bản canonical phân biệt**, với R01/R02 là một nhóm trùng hình thức nhưng chưa chắc trùng sự kiện. Có **một email, một URL và hai phản hồi chứa emoji** cần xử lý theo từng mục đích; ví dụ parser tiền thống nhất được hai cách viết 150.000đ nhưng không gộp hai feedback thành một. Phrase “hài lòng” xuất hiện trong 3 records song một record là “không hài lòng”, nên đếm keyword trần không phải đếm positive sentiment. Các tỷ lệ nhãn chỉ mô tả corpus toy, không đại diện cho khách hàng thực; trước khi xuất dữ liệu hoặc dựng mô hình cần kiểm tra encoding, PII, ID và metric theo đúng mẫu số.”

## 49. Kết luận: sạch kỹ thuật nhưng phải giữ được nghĩa và nguồn gốc

Các lớp quan trọng của một corpus tiếng Việt:

\[
\boxed{
\text{bytes có charset}
\rightarrow \text{decoded Unicode}
\rightarrow \text{NFC/canonical}
\rightarrow \text{privacy-safe view}
\rightarrow \text{task-specific features}.
}
\]

Các lớp này **không tự thay thế nhau**. NFC giải quyết canonical Unicode equivalence, không sửa mọi chính tả; word segmentation giải quyết đơn vị từ, không tự phát hiện phủ định; redaction giảm một số rủi ro PII, không chứng minh ẩn danh hoàn toàn; dedup canonical text không suy ra số người dùng.

Trong ví dụ chính:

\[
\boxed{
12\ \text{records}
\rightarrow11\ \text{nonempty}
\rightarrow10\ \text{unique canonical texts},
}
\]

nhưng **không** kết luận rằng chỉ có 10 người phản hồi hoặc rằng tất cả records chứa “hài lòng” đều positive. Với bài tập độc lập, **10→9→8** theo cùng định nghĩa xác nhận người học có thể tái lập logic mà không trộn các tình huống.

**Ghi nhớ:** **Làm sạch văn bản, Unicode và dữ liệu tiếng Việt cần bảo toàn dấu, phủ định, cấu trúc nhiều âm tiết, mã và các đơn vị số; chuẩn hóa có chủ đích, che dữ liệu nhạy cảm theo quyền, giữ lineage và kiểm tra chất lượng bằng task/labels thực tế.** Pipeline tốt không phải pipeline xóa nhiều ký tự nhất, mà là pipeline **ít làm sai ý nghĩa nhất và đo được độ tin cậy của kết quả phân tích**.
