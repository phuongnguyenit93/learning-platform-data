# Chuẩn hóa văn bản, Unicode và xử lý ngôn ngữ tiếng Việt

Văn bản nhìn giống nhau trên màn hình chưa chắc có cùng biểu diễn bên trong máy tính. Một chữ tiếng Việt có dấu có thể được lưu bằng một mã Unicode dựng sẵn hoặc bằng chữ cái cơ sở kết hợp với các dấu phụ. Hai chuỗi có thể hiển thị giống hệt nhưng khác dãy code point, khác byte UTF-8 và không so sánh bằng nhau nếu chưa chuẩn hóa.

Trong xử lý ngôn ngữ tự nhiên (NLP), sự khác biệt này ảnh hưởng đến so khớp từ, loại bỏ trùng lặp, đếm tần suất, xây vocabulary, tokenization và khả năng tái lập kết quả. Tiền xử lý tiếng Việt còn có một đặc thù quan trọng: **khoảng trắng thường phân tách âm tiết, không luôn phân tách từ có nghĩa**. Vì vậy, chuẩn hóa Unicode và tách từ tiếng Việt là hai công việc khác nhau, đều cần được thiết kế rõ ràng.

Bài học thuộc chương **Biểu diễn văn bản** của mô-đun **AI_DEEP_LEARNING**. Nội dung giúp xây dựng dữ liệu văn bản nhất quán để huấn luyện và đánh giá mạng nơ-ron cho văn bản, đồng thời áp dụng các nguyên tắc tương tự khi chuẩn bị văn bản đi kèm ảnh, âm thanh, chuỗi thời gian hoặc dữ liệu đa phương thức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt byte, Unicode code point và grapheme cluster.
2. Giải thích vì sao hai chuỗi tiếng Việt nhìn giống nhau vẫn có thể khác nhau trong bộ nhớ.
3. Phân biệt chuẩn hóa Unicode NFC, NFD, NFKC và NFKD.
4. Lựa chọn NFC cho văn bản tiếng Việt thông thường và nhận biết rủi ro khi dùng NFKC.
5. Thiết kế quy trình chuẩn hóa chữ hoa/thường, dấu câu, khoảng trắng, ký tự điều khiển và HTML.
6. Giải thích vì sao tách từ tiếng Việt khác với tách theo khoảng trắng.
7. Phân biệt sentence splitting, word segmentation, subword tokenization và character tokenization.
8. Viết hàm tiền xử lý văn bản tiếng Việt có tính xác định và idempotent.
9. Bảo toàn dấu tiếng Việt, vị trí ký tự và dữ liệu gốc khi tác vụ yêu cầu.
10. Thiết kế kiểm tra chất lượng, loại bỏ trùng lặp và tránh rò rỉ dữ liệu trong pipeline NLP.

## 2. Văn bản trong máy tính: byte, code point và ký tự hiển thị

### 2.1. Byte và UTF-8

Máy tính lưu dữ liệu dưới dạng byte. Văn bản Unicode cần một cách mã hóa để chuyển code point thành byte; UTF-8 là cách mã hóa phổ biến trên web, hệ thống dữ liệu và các pipeline NLP.

UTF-8 có độ dài biến đổi: một code point có thể chiếm từ 1 đến 4 byte. Chữ cái Latin cơ bản thường dùng 1 byte, còn nhiều chữ tiếng Việt có dấu dùng nhiều byte.

Ví dụ:

~~~python
text = "Việt Nam"

print(len(text))                  # số code point trong chuỗi Python
print(len(text.encode("utf-8")))   # số byte UTF-8
print(text.encode("utf-8"))
~~~

Không nên dùng số byte làm số ký tự hiển thị hoặc số token. Byte length hữu ích khi kiểm tra kích thước lưu trữ, giới hạn payload và giao tiếp hệ thống; còn các tác vụ NLP thường thao tác trên chuỗi Unicode hoặc token.

### 2.2. Unicode code point

Unicode gán một mã số cho mỗi code point. Ví dụ, chữ ắ có thể được biểu diễn bằng code point dựng sẵn U+1EAF. Nhưng cùng chữ hiển thị đó cũng có thể được biểu diễn bằng chữ a cộng với dấu breve và dấu sắc ở dạng combining marks.

~~~python
import unicodedata

composed = "\u1eaf"          # ắ: một code point dựng sẵn
decomposed = "a\u0306\u0301" # a + breve + acute

print(composed == decomposed)  # False trước chuẩn hóa
print([hex(ord(ch)) for ch in composed])
print([hex(ord(ch)) for ch in decomposed])
print(unicodedata.normalize("NFC", decomposed) == composed)  # True
~~~

Hai chuỗi có thể được trình duyệt hoặc terminal hiển thị giống nhau, nhưng phép so sánh chuỗi trực tiếp vẫn trả về False nếu dãy code point khác nhau.

### 2.3. Grapheme cluster

Một grapheme cluster là đơn vị gần với điều người dùng cảm nhận là một ký tự hiển thị. Nó có thể gồm nhiều code point: một chữ cơ sở và một hoặc nhiều dấu kết hợp.

Vì vậy:

- Byte không đồng nghĩa với code point.
- Code point không luôn đồng nghĩa với ký tự hiển thị.
- Một từ có thể gồm nhiều grapheme cluster.
- Tokenization của NLP có thể gom nhiều từ hoặc chia nhỏ một từ thành subword.

Hàm len(text) trong Python đếm code point, không đếm byte UTF-8 và cũng không phải lúc nào đếm đúng số ký tự mà người dùng nhìn thấy. Nếu cần thao tác chính xác theo grapheme cluster, cần thư viện hỗ trợ Unicode grapheme segmentation; không nên tự giả định mỗi code point là một ký tự hiển thị.

## 3. Vì sao cần chuẩn hóa Unicode?

### 3.1. Vấn đề tương đương chuẩn tắc

Unicode cho phép một số ký tự được biểu diễn theo nhiều dãy code point tương đương về mặt chuẩn tắc (*canonical equivalence*). Hai cách viết có thể hiển thị như nhau nhưng khác cách mã hóa.

Nếu không chuẩn hóa, hệ thống có thể gặp các vấn đề:

- Tìm kiếm không khớp dù chữ hiển thị giống nhau.
- Từ giống nhau bị đếm thành hai mục vocabulary.
- Deduplication bỏ sót bản ghi trùng.
- So sánh tên, nhãn hoặc chuỗi kiểm thử cho kết quả sai.
- Tokenizer tạo token khác nhau tùy nguồn dữ liệu.
- Cache và thống kê văn bản bị phân mảnh.

Chuẩn hóa Unicode chuyển các chuỗi tương đương về một dạng quy ước để thao tác nhất quán.

### 3.2. NFC và NFD

NFC thực hiện chuẩn hóa tương đương chuẩn tắc và ưu tiên ghép các chuỗi ký tự cơ sở cùng dấu kết hợp thành code point dựng sẵn khi có thể. Với tiếng Việt, NFC thường là lựa chọn phù hợp cho văn bản thông thường.

~~~python
import unicodedata

text = "a\u0306\u0301"
normalized = unicodedata.normalize("NFC", text)

print(normalized)  # ắ
print([hex(ord(ch)) for ch in normalized])
~~~

NFD làm điều ngược lại ở mức chuẩn tắc: phân rã ký tự dựng sẵn thành ký tự cơ sở và dấu kết hợp.

~~~python
text = "ắ"
decomposed = unicodedata.normalize("NFD", text)

print([hex(ord(ch)) for ch in decomposed])
print(unicodedata.normalize("NFC", decomposed) == text)
~~~

NFD hữu ích khi cần phân tích dấu hoặc xử lý combining mark. Nó không làm mất dấu; dấu vẫn tồn tại dưới dạng code point kết hợp.

### 3.3. NFKC và NFKD

NFKC và NFKD ngoài tương đương chuẩn tắc còn áp dụng các phép phân rã tương thích (*compatibility decomposition*). Chúng có thể biến đổi các ký tự có hình thức trình bày đặc biệt thành ký tự thông thường.

~~~python
import unicodedata

sample = "ＡＩ ① ²"
print(unicodedata.normalize("NFC", sample))
print(unicodedata.normalize("NFKC", sample))
~~~

NFKC hữu ích trong một số tác vụ tìm kiếm hoặc chuẩn hóa dữ liệu đầu vào không đồng nhất, nhưng có thể làm mất khác biệt có ý nghĩa về hình thức. Không nên áp dụng NFKC mặc định cho mọi kho văn bản, đặc biệt khi văn bản chứa mã định danh, ký hiệu chuyên ngành, công thức, số phiên bản hoặc nội dung cần bảo toàn chính xác.

| Dạng | Nguyên tắc | Tình huống thường gặp |
|---|---|---|
| NFC | Ghép dạng tương đương chuẩn tắc khi có thể | Văn bản tiếng Việt thông thường, so khớp và lưu trữ |
| NFD | Phân rã dạng tương đương chuẩn tắc | Phân tích dấu, xử lý combining mark |
| NFKC | Chuẩn hóa tương thích và ghép | Một số tác vụ tìm kiếm/đầu vào cần quy về dạng tương thích |
| NFKD | Chuẩn hóa tương thích và phân rã | Phân tích hoặc xử lý tương thích chuyên biệt |

NFC và NFD bảo toàn tương đương chuẩn tắc. NFKC và NFKD có thể hợp nhất thêm các khác biệt tương thích, nên cần cân nhắc theo yêu cầu dữ liệu.

## 4. Dấu tiếng Việt là thông tin ngôn ngữ

### 4.1. Không xóa dấu trong pipeline mặc định

Dấu tiếng Việt có thể phân biệt từ và nghĩa. Ví dụ:

- ma, má, mà, mả, mã, mạ là các dạng khác nhau.
- ban và bạn khác nhau.
- co và có khác nhau.
- sau và sâu khác nhau.

Nếu xóa dấu, nhiều từ khác nghĩa bị nhập làm một. Điều này có thể làm giảm chất lượng phân loại, tìm kiếm, nhận dạng thực thể, dịch máy và mô hình ngôn ngữ.

Vì vậy, **không loại bỏ dấu tiếng Việt trong bước chuẩn hóa mặc định**. Chỉ tạo thêm một khóa không dấu nếu có yêu cầu riêng, chẳng hạn hỗ trợ tìm kiếm gần đúng.

### 4.2. Khóa tìm kiếm không dấu là một biểu diễn phụ

Một ứng dụng có thể cần tìm kiếm "hoa" và cho phép người dùng tìm thấy "hòa", "hóa" hoặc "hoa" theo chính sách sản phẩm. Khi đó, nên tạo một trường phụ để tìm kiếm không dấu, còn văn bản gốc có dấu vẫn được giữ lại.

~~~python
import unicodedata

def remove_vietnamese_diacritics_for_search(text):
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(
        ch for ch in decomposed
        if unicodedata.category(ch) != "Mn"
    )
    return unicodedata.normalize("NFC", without_marks)

print(remove_vietnamese_diacritics_for_search("Tiếng Việt"))
~~~

Hàm trên chỉ là khóa tìm kiếm gần đúng, không phải chuẩn hóa ngôn ngữ. Nó cũng có thể biến đổi các ngôn ngữ khác có dấu kết hợp, nên chỉ dùng khi chính sách tìm kiếm cho phép. Không nên dùng khóa không dấu làm nội dung đầu vào duy nhất cho mô hình NLP.

### 4.3. Dấu câu và chữ số cũng mang thông tin

Dấu câu có thể thay đổi ý nghĩa, ranh giới câu hoặc cấu trúc dữ liệu. Chữ số có thể là giá, ngày, mã sản phẩm, phiên bản, số đo hoặc nhãn.

Ví dụ:

- 3,14 và 3.14 có thể là cách viết số thập phân theo quy ước khác nhau.
- 01/02/2026 có thể mơ hồ nếu không biết quy ước ngày/tháng.
- AI-2026 có thể là mã định danh, không nên tự xóa dấu gạch nối.
- "không tốt" khác "tốt"; loại bỏ từ phủ định sẽ làm đổi nhãn ngữ nghĩa.

Chuẩn hóa dấu câu, số và ký hiệu phải dựa trên tác vụ và miền dữ liệu, không nên xóa hàng loạt.

## 5. Các bước trong pipeline chuẩn hóa văn bản

Một pipeline rõ ràng giúp mỗi phép biến đổi có mục đích, thứ tự và cách kiểm thử. Một quy trình tham khảo:

~~~text
Nguồn dữ liệu (bytes / file / API)
          │
          ▼
Giải mã đúng encoding (ưu tiên UTF-8)
          │
          ▼
Chuẩn hóa Unicode (thường NFC)
          │
          ▼
Chuẩn hóa line ending và ký tự khoảng trắng
          │
          ▼
Xử lý HTML / markup / ký tự ẩn theo nguồn
          │
          ▼
Quy tắc chữ hoa-thường và dấu câu theo tác vụ
          │
          ▼
Tách câu
          │
          ▼
Tách từ tiếng Việt
          │
          ▼
Subword / character tokenization
          │
          ▼
Vocabulary, token ID, attention mask
          │
          ▼
Huấn luyện và đánh giá mô hình
~~~

Không phải dự án nào cũng cần mọi bước. Tokenizer của một mô hình pretrained có thể đã tích hợp quy tắc chuẩn hóa và subword tokenization riêng. Khi dùng mô hình có sẵn, cần tuân theo tokenizer đi kèm checkpoint thay vì tự chuẩn hóa theo một quy tắc khác.

### 5.1. Giải mã byte đúng encoding

~~~python
raw = "Tiếng Việt".encode("utf-8")
text = raw.decode("utf-8", errors="strict")
~~~

Nên giải mã nghiêm ngặt để phát hiện lỗi. errors="replace" có thể giúp pipeline nhập liệu không dừng vì byte lỗi, nhưng ký tự thay thế � làm mất thông tin ban đầu. Nếu dùng, cần ghi nhận số bản ghi lỗi và giữ bản gốc để truy vết. Không nên âm thầm thử nhiều encoding rồi chấp nhận kết quả đầu tiên có vẻ đọc được.

### 5.2. Chuẩn hóa Unicode sớm

Nên chuẩn hóa về NFC sau khi đã giải mã thành chuỗi Unicode. Nếu nguồn có HTML entity, việc giải mã entity có thể tạo thêm ký tự Unicode; có thể chuẩn hóa NFC lần nữa sau bước đó.

Chuẩn hóa Unicode nên diễn ra trước so khớp, deduplication và tokenization để các bước sau nhìn thấy biểu diễn nhất quán.

### 5.3. Chuẩn hóa line ending và khoảng trắng

Các nguồn khác nhau có thể dùng CRLF, LF hoặc CR. Khoảng trắng cũng có thể gồm tab, non-breaking space và nhiều dấu cách liên tiếp.

~~~python
import re

def normalize_whitespace(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ")  # non-breaking space
    text = text.replace("\u200b", " ")  # zero-width space: coi như ranh giới
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
~~~

Không nên xóa mọi ký tự thuộc Unicode category Cf một cách mù quáng. Một số ký tự định dạng có vai trò trong emoji, chữ viết phức tạp hoặc văn bản đa ngôn ngữ. Cần xác định nguồn và chính sách cụ thể cho ký tự không nhìn thấy.

### 5.4. Xử lý HTML và markup

Nếu dữ liệu lấy từ HTML, cần phân biệt:

- Giải mã entity, ví dụ &amp; thành &.
- Loại bỏ tag HTML.
- Giữ cấu trúc cần thiết như tiêu đề, danh sách, bảng và đoạn văn.
- Bỏ script/style hoặc nội dung không liên quan nếu chính sách dữ liệu yêu cầu.

Hàm html.unescape() chỉ giải mã entity; nó **không** loại bỏ tag. Không nên dùng một regex đơn giản để parse HTML tùy ý vì HTML có cấu trúc lồng nhau và cú pháp phức tạp. Hãy dùng HTML parser phù hợp khi nguồn thực sự là HTML.

### 5.5. Chữ hoa và chữ thường

Có ba lựa chọn thường gặp:

- Giữ nguyên chữ hoa/thường: phù hợp khi chữ hoa có thông tin như tên riêng, mã định danh hoặc tác vụ nhận dạng.
- Dùng lower(): chuẩn hóa chữ thường đơn giản, thường dùng cho baseline phân loại không phân biệt hoa/thường.
- Dùng casefold(): phép chuyển đổi phục vụ so khớp không phân biệt hoa/thường theo Unicode, có thể biến đổi một số chữ cái mạnh hơn lower().

Không có quy tắc nào đúng cho mọi bài toán. Với tiếng Việt, lower() thường đáp ứng các nhu cầu chuẩn hóa chữ hoa/thường cơ bản. Nếu dùng pretrained tokenizer, cần tuân theo chính sách của tokenizer đó.

### 5.6. Chuẩn hóa dấu câu và ký tự đặc biệt

Có thể quy đổi một số biến thể dấu nháy hoặc dấu gạch ngang nếu dữ liệu đến từ nhiều nguồn. Nhưng cần giữ dấu câu có ý nghĩa:

- Dấu chấm, phẩy, hỏi, chấm than giúp xác định cấu trúc câu.
- Dấu gạch nối có thể thuộc tên riêng, mã hoặc thuật ngữ.
- Dấu ngoặc có thể bao quanh biểu thức, chú thích hoặc nội dung trích dẫn.
- Dấu cộng, gạch chéo, phần trăm và thăng có thể là một phần của dữ liệu kỹ thuật.

Nên có bảng quy tắc theo nguồn dữ liệu và kiểm thử trên ví dụ thực tế thay vì xóa toàn bộ ký tự không phải chữ/số.

## 6. Tách câu và tách từ tiếng Việt

### 6.1. Khoảng trắng không luôn là ranh giới từ

Trong tiếng Anh, tách theo khoảng trắng thường gần với tách từ ở mức cơ bản. Trong tiếng Việt, nhiều từ đa âm tiết được viết cách nhau bằng khoảng trắng.

Ví dụ:

- "học sinh" là một đơn vị từ vựng trong nhiều ngữ cảnh.
- "sinh học" cũng là một đơn vị từ vựng.
- "công nghệ thông tin" gồm nhiều âm tiết tạo thành một thuật ngữ.
- "thành phố Hồ Chí Minh" có nhiều thành phần tên riêng.
- "máy học sâu" có thể được phân đoạn khác nhau tùy mô hình và quy ước thuật ngữ.

Vì vậy, text.split() chỉ tách chuỗi thành các mảnh theo khoảng trắng; nó không giải quyết bài toán word segmentation tiếng Việt.

### 6.2. Âm tiết và từ

Cần phân biệt:

- **Âm tiết (syllable):** đơn vị phát âm thường được viết cách nhau trong văn bản tiếng Việt.
- **Từ (word):** đơn vị từ vựng/ngữ pháp, có thể gồm một hoặc nhiều âm tiết.
- **Token:** đơn vị mà một tokenizer cụ thể tạo ra; có thể là từ, subword, ký tự hoặc mảnh byte.

Một từ tiếng Việt có thể gồm nhiều âm tiết viết cách nhau. Ngược lại, một token subword có thể chỉ là một phần của từ.

Từ đó, cần nói rõ "tách từ" đang dùng theo chuẩn ngôn ngữ học, quy ước annotation của corpus hay tokenizer của mô hình.

### 6.3. Word segmentation tiếng Việt

Word segmentation (tách từ) xác định nhóm âm tiết tạo thành một từ. Một số công cụ phổ biến trong hệ sinh thái tiếng Việt gồm PyVi, VnCoreNLP và Underthesea. Mỗi công cụ có mô hình, phiên bản, quy ước token và khả năng xử lý khác nhau.

Ví dụ với PyVi:

~~~python
# Cài đặt trong môi trường dự án nếu cần:
# pip install pyvi

from pyvi import ViTokenizer

sentence = "Sinh viên học xử lý ngôn ngữ tự nhiên."
segmented = ViTokenizer.tokenize(sentence)
print(segmented)
~~~

Một số công cụ biểu diễn từ nhiều âm tiết bằng dấu gạch dưới, ví dụ một cụm có thể được xuất thành một token có dạng sinh_viên. Kết quả cụ thể phụ thuộc công cụ và phiên bản; không nên hard-code giả định nếu chưa kiểm tra output.

### 6.4. Tách câu

Tách câu (*sentence segmentation*) xác định ranh giới câu, khác với tách từ. Dấu chấm có thể kết thúc câu, nhưng cũng xuất hiện trong chữ viết tắt, số thập phân, tên miền hoặc mã phiên bản.

Ví dụ:

- "TS. Nguyễn trình bày lúc 9.30." có dấu chấm trong chữ viết tắt và thời gian.
- "Phiên bản 2.1.0 đã phát hành." chứa dấu chấm trong số phiên bản.
- "Đây là câu thứ nhất. Đây là câu thứ hai!" có hai ranh giới câu rõ ràng.

Với dữ liệu hội thoại, mạng xã hội hoặc văn bản thiếu chuẩn, dấu câu có thể không đầy đủ. Nên dùng sentence splitter phù hợp hoặc kiểm tra thủ công một tập mẫu đã gán nhãn.

### 6.5. Tách từ và tokenization không giống nhau

| Bước | Đầu vào | Đầu ra | Mục đích |
|---|---|---|---|
| Sentence segmentation | Văn bản | Danh sách câu | Xác định ranh giới câu |
| Word segmentation | Câu tiếng Việt | Danh sách từ | Gom âm tiết thành đơn vị từ |
| Subword tokenization | Từ/chuỗi | Mảnh subword | Xử lý từ hiếm và vocabulary mở |
| Character tokenization | Chuỗi | Ký tự/code point | Biểu diễn ở mức ký tự |
| Byte tokenization | Chuỗi đã mã hóa | Byte/token byte | Phủ mọi chuỗi ký tự |

Một pipeline có thể bỏ qua word segmentation nếu tokenizer subword được huấn luyện trực tiếp trên văn bản tiếng Việt chưa tách từ. Quan trọng là phải dùng đúng tiền xử lý mà tokenizer/model đã được huấn luyện cùng.

## 7. Subword tokenization và biểu diễn văn bản

### 7.1. Vì sao cần subword?

Nếu vocabulary chỉ chứa từ hoàn chỉnh, số lượng từ khác nhau có thể rất lớn. Tên riêng, từ mới, lỗi chính tả và thuật ngữ chuyên ngành có thể không xuất hiện trong vocabulary.

Subword tokenizer chia từ thành các đơn vị nhỏ hơn để có thể biểu diễn từ chưa từng gặp bằng các mảnh đã biết. Một số phương pháp phổ biến:

- **BPE (Byte Pair Encoding):** lặp lại việc ghép các cặp đơn vị thường xuất hiện.
- **WordPiece:** học vocabulary subword theo mục tiêu mô hình hóa, thường gặp trong họ BERT.
- **Unigram language model:** chọn vocabulary subword theo mô hình xác suất và tìm phân đoạn phù hợp.
- **Byte-level tokenization:** dùng biểu diễn byte để bao phủ văn bản đa dạng, đổi lại chuỗi token có thể dài hơn với một số ngôn ngữ.

### 7.2. Tác động với tiếng Việt

Với tiếng Việt, lựa chọn tokenizer cần xét:

- Tokenizer được huấn luyện trên văn bản có dấu hay không dấu?
- Corpus đã word-segment hay giữ nguyên khoảng trắng giữa âm tiết?
- Dữ liệu có nhiều tên riêng, địa danh, thuật ngữ và từ viết tắt không?
- Tokenizer có xử lý tốt dấu thanh và combining marks không?
- Độ dài chuỗi token có phù hợp giới hạn context không?
- Có giữ được cách khôi phục văn bản gốc (decode) theo quy ước tokenizer không?

Không nên tự tách từ bằng PyVi rồi đưa vào một pretrained tokenizer vốn được huấn luyện trên văn bản chưa tách từ, trừ khi mô hình yêu cầu đúng quy trình đó. Thay đổi cách tách từ làm thay đổi token sequence và có thể khiến embedding/vocabulary pretrained không còn khớp.

### 7.3. Token ID, attention mask và padding

Sau tokenization, mô hình thường nhận token ID:

\[
\text{input\_ids}\in\mathbb N^{B\times L}.
\]

Nếu các chuỗi có độ dài khác nhau, batch cần padding đến một chiều dài chung. Attention mask thường phân biệt token thật với padding:

\[
m_{b,t}=
\begin{cases}
1,&\text{token hợp lệ}\\
0,&\text{padding}
\end{cases}
\]

Quy ước mask phụ thuộc API; trong nhiều tokenizer NLP, giá trị 1 biểu thị token thật. Không nên nhầm attention mask của tokenizer với boolean attention mask của một API attention cụ thể.

### 7.4. Ví dụ dùng tokenizer pretrained

Nếu dùng Hugging Face Transformers, cần nạp tokenizer đúng checkpoint và dùng các quy tắc đi kèm:

~~~python
# Ví dụ khung tổng quát; thay MODEL_NAME bằng checkpoint phù hợp tiếng Việt.
from transformers import AutoTokenizer

MODEL_NAME = "checkpoint-phu-hop-voi-du-an"
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

sentences = [
    "Mạng nơ-ron học biểu diễn từ dữ liệu.",
    "Chuẩn hóa Unicode giúp văn bản nhất quán.",
]

batch = tokenizer(
    sentences,
    padding=True,
    truncation=True,
    return_tensors="pt",
)

print(batch["input_ids"].shape)
print(batch["attention_mask"].shape)
~~~

Đây là ví dụ cấu trúc; tên checkpoint là placeholder cần được thay bằng model thật đã chọn. Không nên xem một checkpoint bất kỳ là phù hợp tiếng Việt nếu chưa kiểm tra ngôn ngữ huấn luyện, license, tokenizer và chất lượng.

## 8. Viết hàm chuẩn hóa tiếng Việt có thể tái sử dụng

### 8.1. Yêu cầu của một hàm chuẩn hóa

Một hàm chuẩn hóa dùng trong pipeline nên có các đặc điểm:

- Nhận chuỗi Unicode và trả về chuỗi Unicode.
- Quy định rõ dạng Unicode mục tiêu, ví dụ NFC.
- Xử lý line ending và khoảng trắng nhất quán.
- Không xóa dấu tiếng Việt.
- Không tự ý xóa dấu câu hoặc chữ số.
- Không loại bỏ toàn bộ ký tự định dạng Unicode một cách mù quáng.
- Có thể gọi lặp lại mà kết quả không đổi (idempotent).
- Có test cho trường hợp composed/decomposed và input rỗng.

### 8.2. Hàm chuẩn hóa cơ bản

~~~python
import re
import unicodedata


def normalize_vietnamese_text(text, lowercase=False):
    """
    Chuẩn hóa văn bản tiếng Việt ở mức cơ bản.
    - Không xóa dấu.
    - Giữ dấu câu và chữ số.
    - Giữ ranh giới đoạn văn.
    - Không tự loại bỏ mọi ký tự Unicode dạng Cf.
    """
    if not isinstance(text, str):
        raise TypeError("text phải là str Unicode")

    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # BOM ở đầu nội dung có thể xuất hiện khi đọc file.
    text = text.lstrip("\ufeff")

    # Một số ký tự khoảng trắng đặc biệt.
    text = text.replace("\u00a0", " ")
    text = text.replace("\u200b", " ")

    # Thu gọn khoảng trắng ngang, nhưng giữ ranh giới dòng/đoạn.
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    if lowercase:
        text = text.lower()

    return text.strip()


sample = "  A\u0306\u0301I\u00a0  và\r\nmạng   nơ-ron  "
cleaned = normalize_vietnamese_text(sample, lowercase=True)

print(cleaned)
assert cleaned == normalize_vietnamese_text(cleaned, lowercase=True)
~~~

Hàm này không giải mã HTML entity, không parse HTML tag, không tách câu và không tách từ. Nếu đầu vào là HTML, hãy dùng parser để lấy text và giải mã entity đúng một lần theo cấu trúc nguồn, sau đó truyền văn bản thu được qua hàm chuẩn hóa này.

### 8.3. Vì sao hàm cần idempotent?

Một phép chuẩn hóa idempotent thỏa:

\[
N(N(x))=N(x).
\]

Nếu chạy pipeline nhiều lần mà văn bản tiếp tục thay đổi, có thể quy tắc chuẩn hóa chưa nhất quán hoặc đang áp dụng nhiều phép biến đổi chồng chéo.

Idempotence giúp:

- Tái xử lý dữ liệu không làm thay đổi kết quả ngoài dự kiến.
- Deduplication ổn định.
- Cache key nhất quán.
- Kiểm thử pipeline dễ hơn.
- So sánh dữ liệu giữa các phiên bản tiền xử lý.

Không phải mọi bước NLP đều idempotent. Ví dụ, một số tokenizer hoặc phép thay thế placeholder có thể không nên chạy lặp. Cần tách riêng bước chuẩn hóa xác định với bước segmentation/tokenization.

## 9. Kiểm thử chuẩn hóa Unicode và văn bản

### 9.1. Kiểm thử tương đương NFC

~~~python
import unicodedata

composed = "\u1eaf"
decomposed = "a\u0306\u0301"

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == unicodedata.normalize("NFC", decomposed)
~~~

### 9.2. Kiểm thử bảo toàn dấu

~~~python
text = "Tiếng Việt có dấu: ă â ê ô ơ ư đ."
normalized = normalize_vietnamese_text(text)

assert "Tiếng Việt" in normalized
assert "đ" in normalized
assert "ă" in normalized
~~~

### 9.3. Kiểm thử khoảng trắng và idempotence

~~~python
text = "  Xin\tchào\r\n\r\n  Việt Nam   "
once = normalize_vietnamese_text(text)
twice = normalize_vietnamese_text(once)

assert once == "Xin chào\n\nViệt Nam"
assert once == twice
~~~

### 9.4. Kiểm thử không tự xóa dấu câu/chữ số

~~~python
text = "Phiên bản 2.1.0 đạt 99,5%!"
normalized = normalize_vietnamese_text(text)

assert "2.1.0" in normalized
assert "99,5%" in normalized
assert "!" in normalized
~~~

Các assertion trên là ví dụ kiểm thử đơn vị. Khi áp dụng cho corpus thực tế, cần bổ sung dữ liệu đại diện cho nguồn đầu vào: email, HTML, OCR, hội thoại, văn bản khoa học, mã kỹ thuật và lỗi encoding.

## 10. Lưu dữ liệu gốc, dữ liệu chuẩn hóa và metadata

Không nên ghi đè dữ liệu gốc ngay khi chuẩn hóa. Nên lưu riêng:

| Trường | Nội dung | Mục đích |
|---|---|---|
| raw_text | Văn bản lấy từ nguồn | Truy vết và tái xử lý |
| normalized_text | Văn bản sau chuẩn hóa xác định | Đầu vào cho segmentation/tokenizer |
| normalization_version | Phiên bản quy tắc chuẩn hóa | Tái lập thực nghiệm |
| source_id | Định danh nguồn/bản ghi | Truy nguyên dữ liệu |
| language | Ngôn ngữ hoặc nhãn ngôn ngữ | Lọc và phân tích corpus |
| encoding | Encoding nguồn đã giải mã | Điều tra lỗi nhập liệu |
| tokenizer_name | Tên tokenizer | Tái lập token sequence |
| tokenizer_revision | Phiên bản/checkpoint/tokenizer revision | Đảm bảo kết quả nhất quán |

Nếu cần đánh dấu vị trí thực thể, từ khóa hoặc đoạn trích trong văn bản, cần lưu ý normalization có thể thay đổi số code point và offset. Hãy xác định offset tính theo byte, code point, grapheme cluster hay token; lưu mapping giữa raw và normalized text nếu cần khôi phục vị trí chính xác.

## 11. Deduplication, vocabulary và chống rò rỉ dữ liệu

### 11.1. Deduplication sau chuẩn hóa

Hai bản ghi có thể khác line ending, dạng Unicode hoặc khoảng trắng nhưng cùng nội dung. Chuẩn hóa xác định trước khi tạo hash giúp phát hiện trùng lặp tốt hơn.

~~~python
import hashlib
import unicodedata

def normalized_text_hash(text):
    normalized = normalize_vietnamese_text(text, lowercase=False)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


a = "Tiếng Việt"
b = unicodedata.normalize("NFD", a)

print(normalized_text_hash(a))
print(normalized_text_hash(b))
~~~

Ví dụ cho thấy hai chuỗi Unicode tương đương sau NFC có cùng hash chuẩn hóa. Nếu mục tiêu là loại bỏ bản ghi trùng không phân biệt hoa/thường hoặc dấu câu, phải đưa chính sách đó vào khóa dedup riêng và ghi lại. Không nên âm thầm thay đổi nội dung chuẩn hóa chính.

### 11.2. Vocabulary và tokenizer phải fit trên train

Nếu tự xây vocabulary, học subword vocabulary hoặc fit một bộ biến đổi từ dữ liệu, chỉ dùng tập train. Sau đó áp dụng đúng vocabulary/tokenizer đã fit cho validation và test.

Nếu dùng tokenizer pretrained cố định, ghi lại checkpoint và revision. Không thay tokenizer hoặc normalization sau khi đã huấn luyện mà không đánh giá lại vì token ID và phân phối đầu vào có thể thay đổi.

### 11.3. Chia tập dữ liệu đúng cách

Với văn bản có nhiều bản sao hoặc gần trùng lặp, nếu chia ngẫu nhiên trước khi deduplicate, một nội dung gần như giống nhau có thể xuất hiện ở cả train và test. Khi đó, metric đánh giá có thể cao giả tạo.

Quy trình gợi ý:

1. Xác định nhóm dữ liệu cùng nguồn/tác giả/thực thể nếu cần.
2. Chuẩn hóa xác định để phát hiện bản sao kỹ thuật.
3. Deduplicate hoặc group split theo chính sách nghiên cứu.
4. Chia train/validation/test phù hợp mục tiêu.
5. Fit vocabulary và mọi thống kê học được trên train.
6. Đánh giá trên validation/test chưa tham gia bước fit.

Đối với chuỗi thời gian hoặc dữ liệu có timestamp, cần split theo thời gian để tránh thông tin tương lai đi vào train.

## 12. Chuẩn hóa theo tác vụ: không có một cấu hình cho mọi bài toán

| Tác vụ | Quy tắc nên cân nhắc | Thông tin cần giữ |
|---|---|---|
| Phân loại chủ đề | NFC, whitespace, có thể lowercase | Từ khóa, dấu tiếng Việt, phủ định |
| Phân tích cảm xúc | NFC, giữ dấu câu và emoji nếu hữu ích | Phủ định, cường độ, biểu cảm |
| NER/trích xuất thực thể | NFC, giữ chữ hoa và offset | Tên riêng, chữ viết tắt, vị trí ký tự |
| Tìm kiếm | Tạo khóa chuẩn hóa phụ; có thể thêm khóa không dấu | Văn bản gốc có dấu và dấu câu quan trọng |
| Dịch máy | Dùng tokenizer/normalizer đúng checkpoint | Dấu, thứ tự, dấu câu và căn chỉnh |
| Nhận dạng tiếng nói | Đồng bộ quy tắc transcript và tokenizer | Dấu, chuẩn viết số, ký hiệu và thời gian |
| OCR | NFC, xử lý lỗi OCR theo quy tắc riêng | Bản gốc để đối chiếu và confidence OCR |
| Văn bản khoa học | NFC, bảo toàn markup/công thức | Ký hiệu, số, đơn vị và định danh |

Ví dụ, lowercase có thể phù hợp với phân loại chủ đề nhưng làm mất tín hiệu tên riêng cho NER. Xóa dấu câu có thể làm giảm nhiễu trong một baseline nhưng gây hại cho phân tích cảm xúc hoặc trích xuất cấu trúc.

## 13. Đánh giá chất lượng pipeline tiền xử lý

### 13.1. Các chỉ số kỹ thuật

Có thể theo dõi:

- Tỷ lệ bản ghi giải mã UTF-8 thành công.
- Số bản ghi có ký tự thay thế �.
- Số lượng chuỗi thay đổi sau NFC.
- Tỷ lệ chuỗi rỗng sau xử lý.
- Số lượng bản ghi trùng trước và sau chuẩn hóa.
- Độ dài trung bình theo code point, grapheme hoặc token.
- Tỷ lệ token UNK nếu tokenizer có dùng token unknown.
- Phân phối số token trên mỗi câu.
- Tỷ lệ văn bản có ký tự điều khiển hoặc ký tự ẩn cần xử lý.
- Tỷ lệ bản ghi có dấu tiếng Việt bất thường hoặc lỗi OCR.

### 13.2. Đánh giá ngôn ngữ

Chọn một tập mẫu đại diện và kiểm tra:

- Dấu thanh/dấu phụ có được giữ đúng không?
- Các cụm nhiều âm tiết có được tách từ hợp lý không?
- Tên người, địa danh, tổ chức có bị biến dạng không?
- Dấu câu, số, đơn vị và mã có còn đúng không?
- Văn bản sau chuẩn hóa có còn đọc được và giữ nghĩa không?
- Tokenizer có phân đoạn ổn định trên cùng input không?

### 13.3. Đánh giá ảnh hưởng tới mô hình

Tiền xử lý là một phần của cấu hình mô hình. Nên chạy ablation có kiểm soát khi lựa chọn giữa:

- NFC so với không chuẩn hóa.
- Giữ hoa/thường so với lowercase.
- Có word segmentation so với không word segmentation.
- Các tokenizer subword khác nhau.
- Giữ dấu câu/emoji so với loại bỏ theo chính sách.

Giữ cố định dữ liệu split, kiến trúc, seed, optimizer, ngân sách tuning và protocol huấn luyện khi so sánh. Đánh giá bằng metric phù hợp với tác vụ như accuracy, macro-F1, precision/recall, BLEU/chrF hoặc metric trích xuất thực thể.

## 14. Các lỗi thường gặp

**Hai chuỗi hiển thị giống nhau thì chắc chắn bằng nhau.** Không. Dãy code point có thể khác do composed/decomposed representation.

**NFC và NFKC giống nhau.** Không. NFKC còn áp dụng compatibility decomposition và có thể hợp nhất các khác biệt về hình thức.

**NFD làm mất dấu tiếng Việt.** Không. NFD phân rã ký tự thành chữ cơ sở và combining marks; dấu vẫn còn trong chuỗi.

**Nên bỏ dấu để mô hình dễ học.** Không phải mặc định. Dấu có thể phân biệt nghĩa; chỉ tạo khóa không dấu phụ cho tác vụ tìm kiếm phù hợp.

**Tách theo khoảng trắng là tách từ tiếng Việt.** Không. Khoảng trắng thường phân tách âm tiết; một từ có thể gồm nhiều âm tiết.

**HTML unescape sẽ xóa HTML tag.** Không. Nó chỉ giải mã entity; muốn loại bỏ tag cần parser hoặc bước xử lý markup riêng.

**Có thể xóa mọi ký tự không phải chữ và số.** Không. Dấu câu, chữ số, ký hiệu, emoji và ký tự định dạng có thể mang thông tin.

**Xóa tất cả Unicode category Cf luôn an toàn.** Không. Một số ký tự định dạng có ý nghĩa trong emoji và chữ viết phức tạp. Cần quy tắc theo nguồn.

**Dùng tokenizer khác với tokenizer pretrained không ảnh hưởng mô hình.** Sai. Token sequence và token ID có thể thay đổi, làm đầu vào không còn tương thích với embedding đã học.

**Chuẩn hóa sau khi đã tạo vocabulary vẫn giữ kết quả cũ.** Không. Thay đổi normalization có thể làm đổi token, tần suất và ID; cần tạo lại vocabulary hoặc dùng đúng pipeline cũ.

**Deduplicate trước chuẩn hóa luôn đủ.** Không. Bản sao có thể khác encoding Unicode hoặc khoảng trắng. Nên xác định khóa chuẩn hóa phù hợp trước khi so trùng.

**Causal/attention mask có thể sửa mọi lỗi dữ liệu văn bản.** Không. Mask không sửa được lỗi encoding, target alignment, split dữ liệu hoặc feature leakage từ preprocessing.

## 15. Bài tập thực hành

### Bài 1. Phân tích biểu diễn Unicode

Hai chuỗi sau hiển thị cùng chữ ắ:

~~~python
a = "\u1eaf"
b = "a\u0306\u0301"
~~~

1. Trước chuẩn hóa, phép so sánh a == b cho kết quả gì?
2. len(a) và len(b) có giống nhau không?
3. Dùng NFC, hai chuỗi có còn khác nhau không?
4. Vì sao không nên đồng nhất code point với ký tự hiển thị?

### Bài 2. Chọn dạng chuẩn hóa

Một hệ thống nhận văn bản tiếng Việt từ nhiều website, cần so khớp chuỗi, deduplicate và huấn luyện classifier. Nên chọn NFC hay NFKC làm chuẩn mặc định? Nêu trường hợp nào có thể cần NFKC và vì sao phải đánh giá tác động.

### Bài 3. Phân biệt âm tiết và từ

Với câu "Sinh viên học xử lý ngôn ngữ tự nhiên", giải thích vì sao split() không nhất thiết tạo ra danh sách từ đúng. Đề xuất một cách tách từ tiếng Việt và nêu thông tin cần ghi để tái lập kết quả.

### Bài 4. Thiết kế pipeline

Bạn nhận một file văn bản UTF-8 có CRLF, non-breaking spaces, HTML entity, một số dòng trống thừa và tiếng Việt ở cả dạng composed lẫn decomposed. Hãy đề xuất thứ tự các bước tiền xử lý. Nêu những thông tin cần giữ lại để truy vết dữ liệu.

### Bài 5. Không xóa dấu mặc định

Giải thích vì sao xóa dấu tiếng Việt có thể làm giảm chất lượng phân loại và NER. Đề xuất cách hỗ trợ tìm kiếm không dấu mà vẫn giữ văn bản gốc.

### Bài 6. Phát hiện leakage qua preprocessing

Một nhóm nghiên cứu xây vocabulary và chọn quy tắc chuẩn hóa bằng cách xem cả train, validation và test. Phân tích rủi ro và đề xuất quy trình đánh giá đúng.

### Gợi ý tự đối chiếu

**Bài 1.**

1. False, vì hai chuỗi có dãy code point khác nhau.
2. Thông thường len(a)=1, còn len(b)=3 vì b gồm chữ cơ sở và hai combining marks.
3. Có. NFC đưa hai chuỗi về cùng dạng chuẩn tắc nên kết quả so sánh là True.
4. Một grapheme hiển thị có thể gồm nhiều code point; byte, code point và grapheme là ba mức khác nhau.

**Bài 2.**

NFC là lựa chọn mặc định phù hợp cho văn bản tiếng Việt thông thường vì chuẩn hóa tương đương chuẩn tắc mà vẫn bảo toàn khác biệt ngôn ngữ. NFKC có thể phù hợp khi cần hợp nhất các ký tự tương thích như full-width hoặc số khoanh tròn, nhưng có thể làm mất khác biệt hình thức có ý nghĩa. Cần kiểm tra trên corpus và tác vụ thật.

**Bài 3.**

split() tách theo khoảng trắng nên có thể tách một từ nhiều âm tiết thành nhiều mảnh. Có thể dùng một word segmenter tiếng Việt như PyVi, VnCoreNLP hoặc Underthesea. Ghi tên công cụ, phiên bản, model, cấu hình và quy ước output để tái lập.

**Bài 4.**

Giải mã UTF-8 nghiêm ngặt; giữ bản gốc; chuẩn hóa NFC; giải mã HTML entity hoặc parse HTML theo nguồn; chuẩn hóa line ending; chuyển non-breaking/zero-width space theo chính sách; thu gọn khoảng trắng nhưng giữ đoạn văn; sau đó mới áp dụng lowercase hoặc segmentation theo tác vụ. Lưu source ID, encoding, raw text, normalized text, phiên bản quy tắc và tokenizer.

**Bài 5.**

Dấu phân biệt các từ khác nghĩa và có thể ảnh hưởng nhãn thực thể. Giữ văn bản có dấu làm nội dung mô hình; tạo thêm search key không dấu để tra cứu gần đúng, không thay thế raw/normalized text.

**Bài 6.**

Xem validation/test khi thiết kế vocabulary hoặc chọn quy tắc có thể khiến quyết định mô hình thích nghi với tập đánh giá, làm kết quả lạc quan. Chốt quy tắc theo train hoặc nguồn kiến thức độc lập, fit vocabulary trên train, đóng băng tokenizer và chỉ dùng validation cho lựa chọn có kiểm soát; test chỉ dùng đánh giá cuối.

## 16. Checklist xây dựng pipeline văn bản tiếng Việt

- **Giữ dữ liệu gốc:** lưu raw text để có thể truy vết và tái xử lý.
- **Giải mã có kiểm soát:** xác định encoding và ghi nhận lỗi decode.
- **Chuẩn hóa Unicode:** dùng NFC nếu phù hợp, trước so khớp và tokenization.
- **Bảo toàn dấu:** không xóa dấu tiếng Việt trong pipeline mặc định.
- **Quản lý ký tự ẩn:** xử lý từng loại theo nguồn, không xóa hàng loạt category Cf.
- **Giữ cấu trúc:** quyết định rõ cách xử lý đoạn, xuống dòng, dấu câu, số và markup.
- **Chọn case policy:** giữ nguyên, lowercase hay casefold theo tác vụ.
- **Tách câu và tách từ riêng:** không nhầm whitespace split với word segmentation tiếng Việt.
- **Khớp tokenizer:** dùng đúng tokenizer và normalization đi cùng pretrained checkpoint.
- **Mask đúng:** phân biệt token thật, padding và target không hợp lệ.
- **Tái lập:** ghi phiên bản normalization, segmenter, tokenizer và cấu hình.
- **Tránh leakage:** fit vocabulary/thống kê trên train và split dữ liệu phù hợp.
- **Kiểm thử:** composed/decomposed, idempotence, dấu tiếng Việt, HTML, whitespace và ký hiệu.
- **Đánh giá:** đo cả chất lượng văn bản sau xử lý lẫn metric mô hình downstream.

**Ghi nhớ:** Chuẩn hóa Unicode giúp các cách mã hóa tương đương của cùng văn bản được xử lý nhất quán. NFC thường phù hợp cho tiếng Việt thông thường; NFKC chỉ nên dùng khi chủ đích hợp nhất khác biệt tương thích. Dấu tiếng Việt mang thông tin nghĩa nên không được xóa mặc định. Vì khoảng trắng thường phân tách âm tiết chứ không luôn phân tách từ, word segmentation cần công cụ và quy ước riêng. Hãy giữ văn bản gốc, ghi phiên bản pipeline, kiểm thử tính idempotent và bảo đảm tokenizer/normalization nhất quán giữa train, validation và inference.

