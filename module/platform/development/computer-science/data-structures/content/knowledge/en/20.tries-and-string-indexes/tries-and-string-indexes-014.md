# Quy ước chuẩn hóa Unicode và so sánh khóa chuỗi khi lập chỉ mục

Khi dùng chuỗi làm khóa trong trie, hash map, bảng chỉ mục hoặc cơ sở dữ liệu, ta cần định nghĩa rõ khi nào hai chuỗi được xem là **giống nhau** và chuỗi nào đứng trước chuỗi nào. Hai chuỗi có thể hiển thị giống nhau nhưng chứa dãy code point khác nhau; ngược lại, hai chuỗi có thể khác cách viết nhưng ứng dụng muốn xem chúng tương đương khi tìm kiếm.

**Unicode normalization** chuẩn hóa những cách biểu diễn Unicode tương đương theo các quy tắc xác định. Tuy nhiên, normalization không tự quyết định mọi chính sách so sánh: phân biệt hoa thường, dấu, thứ tự từ điển theo ngôn ngữ, khoảng trắng và ký tự nhìn giống nhau là các quyết định riêng của ứng dụng.

Một chỉ mục chuỗi đáng tin cậy cần áp dụng cùng quy ước ở lúc ghi và lúc truy vấn. Nếu khóa lúc chèn được chuẩn hóa NFC nhưng truy vấn dùng nguyên chuỗi đầu vào, hai dạng Unicode tương đương có thể không tìm thấy nhau. Với hash map, quy tắc equality còn phải nhất quán với hash; với chỉ mục có thứ tự, quy tắc sort cũng phải được xác định và duy trì ổn định.

Sau bài học, bạn có thể:

1. Phân biệt byte, code point và grapheme cluster.
2. Giải thích NFC, NFD, NFKC và NFKD.
3. Phân biệt normalization, case folding, accent folding và collation.
4. Chọn quy tắc equality và ordering phù hợp cho khóa chuỗi.
5. Giữ nhất quán giữa chuẩn hóa, so sánh và hash trong chỉ mục.
6. Xử lý prefix search, vị trí hiển thị và Unicode trong trie.
7. Nhận biết rủi ro khi chuẩn hóa định danh và dữ liệu nhạy cảm.

## 1. Một chuỗi Unicode có thể có nhiều cách biểu diễn

Máy tính không lưu trực tiếp hình dạng chữ mà lưu các đơn vị mã. Trong Unicode, một ký tự mà người đọc nhìn thấy có thể được biểu diễn bởi một code point hoặc một chuỗi nhiều code point.

Ví dụ chữ é có thể có hai cách biểu diễn:

- Dạng dựng sẵn: U+00E9, LATIN SMALL LETTER E WITH ACUTE.
- Dạng phân rã: U+0065 (e) theo sau bởi U+0301 (COMBINING ACUTE ACCENT).

Hai chuỗi có thể trông giống nhau nhưng dãy code point khác nhau:

~~~text
Dạng A: U+00E9
        é

Dạng B: U+0065 U+0301
        e + ◌́
~~~

So sánh chuỗi theo code point sẽ coi hai dãy trên khác nhau nếu chưa chuẩn hóa. Điều này có thể gây bất ngờ khi dùng chuỗi làm khóa:

- Chèn dạng A vào hash map.
- Truy vấn bằng dạng B.
- Nếu equality là so sánh code point chính xác, truy vấn không tìm thấy khóa đã chèn.

Normalization giúp đưa các dạng tương đương về một dạng chuẩn theo quy tắc Unicode.

### Ví dụ trong Python

~~~python
composed = "\u00e9"
decomposed = "e\u0301"

print(composed == decomposed)
# False

print(len(composed), len(decomposed))
# 1 2
~~~

Kết quả minh họa equality theo code point và độ dài chuỗi trong Python. Hai chuỗi hiển thị gần như giống nhau nhưng số code point khác nhau.

## 2. Byte, code point và grapheme cluster

Trước khi chuẩn hóa, cần xác định ứng dụng đang xử lý đơn vị nào.

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Byte | Đơn vị lưu trữ trong encoding như UTF-8 | Một code point có thể chiếm 1–4 byte |
| Code point | Một giá trị mã Unicode | U+00E9 hoặc U+0065 |
| Grapheme cluster | Một đơn vị văn bản mà người dùng thường cảm nhận là một ký tự | e + dấu sắc có thể là một grapheme gồm hai code point |

Trong Python 3, phép lặp qua string và hàm len() làm việc theo code point, không theo byte UTF-8 và cũng không nhất thiết theo grapheme cluster.

~~~python
text = "e\u0301"
print(len(text))
# 2 code point
print(len(text.encode("utf-8")))
# 3 byte
~~~

Một emoji có thể gồm nhiều code point kết hợp bằng variation selector, skin-tone modifier hoặc zero-width joiner. Vì vậy, độ dài theo code point không nhất thiết bằng số ký tự nhìn thấy.

### Vì sao điều này quan trọng với chỉ mục?

- Trie theo code point tạo một cạnh cho mỗi code point.
- Trie theo byte tạo cạnh cho mỗi byte của encoding; prefix phải được xử lý nhất quán theo byte.
- Nếu giao diện cần di chuyển con trỏ hoặc tô sáng theo ký tự người dùng nhìn thấy, cần ánh xạ code point về grapheme cluster.

Unicode normalization không biến mọi grapheme cluster thành một code point. Nó chỉ áp dụng các quy tắc phân rã, sắp thứ tự và kết hợp được Unicode quy định.

## 3. Bốn dạng Unicode normalization

Unicode định nghĩa bốn dạng chuẩn hóa chính:

| Dạng | Phân rã | Kết hợp lại | Mục tiêu |
| --- | --- | --- | --- |
| NFD | Canonical decomposition | Không | Dạng phân rã chuẩn tắc |
| NFC | Canonical decomposition | Có | Dạng kết hợp chuẩn tắc |
| NFKD | Compatibility decomposition | Không | Dạng phân rã tương thích |
| NFKC | Compatibility decomposition | Có | Dạng kết hợp tương thích |

### Canonical decomposition

Canonical decomposition phân rã một ký tự thành chuỗi code point tương đương về mặt chuẩn tắc. Ví dụ chữ é dựng sẵn có thể phân rã thành e và dấu sắc kết hợp.

NFD giữ dạng phân rã. NFC phân rã trước, sắp thứ tự các dấu kết hợp theo quy tắc Unicode, rồi kết hợp lại những chuỗi có thể kết hợp.

### Compatibility decomposition

Compatibility decomposition xử lý thêm những ký tự có quan hệ tương thích về hình thức hoặc cách dùng, dù chúng không phải canonical equivalent. Ví dụ:

- Chữ số fullwidth có thể được ánh xạ về chữ số ASCII tương ứng.
- Một số ligature có thể được phân rã thành nhiều chữ cái.
- Một số ký tự dạng superscript có thể được ánh xạ về dạng chữ số thông thường.

NFKD giữ dạng phân rã tương thích; NFKC kết hợp lại khi có thể.

### Nên dùng dạng nào?

- **NFC:** lựa chọn phổ biến cho văn bản lưu trữ và so sánh canonical-equivalent.
- **NFD:** hữu ích khi cần làm việc với dạng phân rã, chẳng hạn xử lý dấu kết hợp theo một pipeline đã định nghĩa.
- **NFKC/NFKD:** phù hợp với một số loại định danh hoặc tìm kiếm cần gộp các khác biệt tương thích, nhưng có thể làm mất phân biệt có ý nghĩa.

Không nên mặc định NFKC cho mọi nội dung. Ví dụ, trong văn bản học thuật, ký hiệu superscript có thể mang ý nghĩa; tự động đổi chúng thành chữ số thường có thể làm thay đổi nội dung.

## 4. Chuẩn hóa có tính chất gì?

Một số tính chất hữu ích:

1. **Idempotent:** chuẩn hóa một chuỗi đã ở dạng chuẩn theo cùng dạng sẽ không làm thay đổi kết quả.
2. **Canonical equivalence:** các chuỗi tương đương chuẩn tắc sẽ có cùng dạng NFC và cùng dạng NFD.
3. **Compatibility equivalence:** NFKC/NFKD có thể gộp thêm các dạng tương thích.
4. **Không phải transliteration:** normalization không chuyển chữ Việt thành không dấu, không chuyển Cyrillic thành Latin và không dịch chữ.
5. **Không phải collation:** normalization không quyết định thứ tự từ điển theo ngôn ngữ.

Ví dụ kiểm tra idempotence:

~~~python
import unicodedata

value = "e\u0301"
once = unicodedata.normalize("NFC", value)
twice = unicodedata.normalize("NFC", once)

assert once == twice
~~~

Một pipeline chuẩn hóa nên được áp dụng nhất quán. Không nên chuẩn hóa khóa khi ghi nhưng bỏ qua khi tìm kiếm, hoặc dùng NFC ở một dịch vụ và NFKC ở dịch vụ khác mà không có chủ đích.

## 5. NFC và NFD: canonical equivalence

NFC và NFD đưa các chuỗi canonical-equivalent về dạng chuẩn tắc tương ứng, nhưng không gộp những khác biệt chỉ tương thích:

~~~python
import unicodedata

precomposed = "\u00e9"
decomposed = "e\u0301"

assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)

assert unicodedata.normalize("NFD", precomposed) == \
       unicodedata.normalize("NFD", decomposed)
~~~

Nếu một chỉ mục cần xem hai dạng này là cùng khóa, có thể chọn NFC hoặc NFD làm dạng lưu chuẩn. NFC thường thuận tiện cho văn bản hiển thị và lưu trữ; NFD hữu ích trong một số quy trình phân tích dấu.

### NFC không có nghĩa mọi chữ có dấu đều thành một code point

Không phải mọi tổ hợp ký tự đều có dạng dựng sẵn. Có những chuỗi vẫn gồm ký tự cơ sở và dấu kết hợp sau khi chuẩn hóa NFC. Vì vậy, không được giả định mỗi ký tự hiển thị tương ứng đúng một code point sau NFC.

### Chuẩn hóa không tự xóa dấu

NFD phân rã dấu kết hợp ra thành code point riêng, nhưng **không xóa dấu**. Nếu ứng dụng muốn tìm không phân biệt dấu, cần một bước accent folding riêng và phải đánh giá tác động ngôn ngữ.

## 6. NFKC và NFKD: tương đương tương thích

NFKC/NFKD có thể gộp các ký tự mà NFC/NFD giữ tách biệt:

~~~python
import unicodedata

fullwidth = "\uff21"   # FULLWIDTH LATIN CAPITAL LETTER A
ascii_a = "A"

assert fullwidth != ascii_a
assert unicodedata.normalize("NFC", fullwidth) != \
       unicodedata.normalize("NFC", ascii_a)
assert unicodedata.normalize("NFKC", fullwidth) == \
       unicodedata.normalize("NFKC", ascii_a)
~~~

Một số ký tự ligature, số mũ hoặc dạng trình bày cũng có thể được ánh xạ về chuỗi tương thích.

### Khi nào NFKC hữu ích?

- Chuẩn hóa một số identifier mà hệ thống muốn gộp fullwidth và dạng ASCII.
- Tìm kiếm văn bản mà các dạng compatibility được coi tương đương theo yêu cầu sản phẩm.
- Làm sạch một tập dữ liệu đầu vào có quy ước rõ về các ký tự tương thích.

### Khi nào cần tránh?

- Nội dung pháp lý, học thuật hoặc kỹ thuật nơi kiểu chữ/ký hiệu có ý nghĩa.
- Mật khẩu hoặc dữ liệu xác thực nếu giao thức không quy định normalization.
- Định danh mà các ký tự tương thích phải được giữ phân biệt.

NFKC là một lựa chọn chính sách, không phải bước “làm sạch đúng” cho mọi chuỗi.

## 7. Case folding: so sánh không phân biệt hoa thường

Normalization không tự chuyển chữ hoa thành chữ thường. Nếu chỉ mục cần so sánh không phân biệt hoa thường, phải chọn một quy tắc case mapping riêng.

Trong Python:

- lower() chuyển sang dạng chữ thường theo phép ánh xạ lowercase.
- casefold() dành cho so sánh không phân biệt hoa thường và có thể mở rộng một ký tự thành nhiều ký tự.

Ví dụ:

~~~python
print("Straße".lower())
# straße

print("Straße".casefold())
# strasse
~~~

Vì vậy, casefold có thể gộp những chuỗi mà lower() chưa gộp.

### Canonical caseless matching

Nếu cần so sánh không phân biệt hoa thường nhưng vẫn tôn trọng canonical equivalence, có thể dùng pipeline canonical caseless matching theo dạng NFD + casefold + NFD:

~~~python
import unicodedata

def canonical_caseless_key(text):
    decomposed = unicodedata.normalize("NFD", text)
    folded = decomposed.casefold()
    return unicodedata.normalize("NFD", folded)
~~~

Đây là khóa so sánh, không nhất thiết là dạng chuỗi nên hiển thị cho người dùng. Hãy giữ chuỗi gốc hoặc chuỗi hiển thị riêng.

### Quy tắc mặc định và quy tắc theo ngôn ngữ

Casefold mặc định không phải là quy tắc lowercase riêng cho mọi locale. Chẳng hạn chữ I trong tiếng Thổ Nhĩ Kỳ có các quy ước hoa/thường riêng. Nếu sản phẩm cần hành vi theo ngôn ngữ, phải chọn locale và thư viện xử lý tương ứng thay vì giả định casefold mặc định đáp ứng mọi yêu cầu.

### NFKC_Casefold cho identifier

Unicode còn định nghĩa phép biến đổi NFKC_Casefold dành cho một số trường hợp so khớp identifier không phân biệt hoa thường. Nó kết hợp xử lý compatibility, case folding và quy tắc đối với default-ignorable code points. Không nên mặc định rằng gọi NFKC rồi casefold trong mọi thư viện sẽ tái tạo chính xác toàn bộ phép biến đổi chuẩn này. Nếu cần NFKC_Casefold đúng đặc tả, hãy dùng thư viện triển khai Unicode identifier processing phù hợp và cố định phiên bản dữ liệu.

## 8. Accent folding, khoảng trắng và dấu câu là chính sách riêng

Một số tìm kiếm muốn bỏ dấu để người dùng gõ không dấu vẫn tìm thấy văn bản có dấu. Có thể tạo khóa phụ bằng cách:

1. Chuẩn hóa NFD.
2. Loại bỏ các code point thuộc nhóm combining mark theo chính sách đã chọn.
3. Chuẩn hóa lại nếu cần.

Ví dụ minh họa đơn giản trong Python:

~~~python
import unicodedata

def remove_combining_marks(text):
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(
        char for char in decomposed
        if not unicodedata.category(char).startswith("M")
    )
    return unicodedata.normalize("NFC", without_marks)
~~~

Đây chỉ là ví dụ accent folding tổng quát, không phải quy tắc chuyển tiếng Việt không dấu hoàn hảo cho mọi ngôn ngữ. Một số dấu có vai trò phân biệt từ hoặc ý nghĩa; bỏ chúng có thể tạo va chạm khóa.

Riêng chữ đ trong tiếng Việt không được tạo từ d cộng combining mark theo cách mà hàm trên xử lý, nên nó vẫn khác d sau bước này. Nếu sản phẩm muốn chuyển đ thành d, đó là quy tắc transliteration bổ sung và phải được định nghĩa riêng.

Các chính sách sau cũng cần được định nghĩa riêng:

- Có trim khoảng trắng đầu/cuối hay không?
- Có gộp nhiều khoảng trắng liên tiếp hay không?
- Có bỏ dấu câu hay không?
- Có coi dấu gạch nối và dấu gạch dưới tương đương không?
- Có chuyển chữ số fullwidth sang ASCII không?

Unicode normalization không tự động trim, gộp khoảng trắng, bỏ dấu câu hoặc transliterate. Không nên âm thầm thêm những bước này vào hàm chuẩn hóa chung.

## 9. Equality, ordering và hashing là ba quyết định khác nhau

Khi lập chỉ mục, cần phân biệt:

### Equality — hai khóa có giống nhau không?

Ví dụ chính sách:

- Exact code point equality: so sánh đúng dãy code point.
- Canonical equality: chuẩn hóa NFC hoặc NFD rồi so sánh.
- Canonical caseless equality: canonical normalization kết hợp case folding.
- Compatibility equality: dùng NFKC/NFKD nếu muốn gộp các dạng tương thích.

### Ordering — khóa nào đứng trước?

Các lựa chọn phổ biến:

- Thứ tự code point Unicode.
- Thứ tự byte theo một encoding xác định.
- Locale-aware collation theo quy tắc ngôn ngữ.
- Thứ tự tùy chỉnh của ứng dụng, ví dụ chữ số trước chữ cái.

### Hashing — khóa được phân bố vào bucket ra sao?

Hash map cần invariant:

\[
a = b \implies hash(a)=hash(b).
\]

Nếu equality dùng NFC nhưng hash tính trên chuỗi gốc, hai khóa được xem là bằng nhau có thể rơi vào bucket khác nhau. Cách an toàn là tạo canonical key trước rồi dùng chính key đó cho cả equality và hashing.

### Một pipeline chỉ mục nhất quán

~~~text
Input text
    |
    v
Normalization / case policy
    |
    v
Canonical key
    |                 \
    v                  v
Hash + equality     Sort/collation key
    |                  |
    v                  v
Hash index          Ordered index
~~~

Không nên dùng một khóa equality cho mục tiêu sorting nếu thứ tự cần phụ thuộc locale. Có thể cần hai khóa riêng: canonical equality key và collation sort key.

## 10. Code point order và locale-aware collation

So sánh từ điển theo code point thường là so sánh từ trái sang phải theo giá trị Unicode của code point đầu tiên khác nhau. Đây là quy tắc xác định và dễ tái lập, nhưng không nhất thiết giống thứ tự mà người dùng mong đợi trong một ngôn ngữ.

Ví dụ, thứ tự tiếng Việt có quy tắc chữ cái, dấu và thanh riêng; so sánh trực tiếp theo code point không tự áp dụng quy tắc từ điển tiếng Việt.

### Locale-aware collation

Collation là quy tắc sắp xếp chuỗi theo ngôn ngữ hoặc yêu cầu sản phẩm. Một collation có thể xét:

- Chữ cái cơ sở.
- Dấu phụ.
- Hoa/thường.
- Dấu câu và khoảng trắng.
- Các mức ưu tiên khi hai chuỗi gần tương đương.

Thư viện ICU và dữ liệu CLDR thường được dùng để cung cấp collation theo locale. Khi dùng collation key, nên lưu hoặc tạo key theo cấu hình locale cụ thể và phiên bản dữ liệu đã chọn.

### Python và sắp xếp

~~~python
words = ["đào", "an", "áo", "bao"]

# Sắp xếp theo thứ tự code point của Python str.
print(sorted(words))
~~~

Kết quả trên là code point order, không phải cam kết thứ tự từ điển tiếng Việt. Nếu ứng dụng cần locale collation, dùng thư viện hỗ trợ collation phù hợp, ví dụ ICU thông qua binding của runtime.

Không nên coi dict giữ thứ tự chèn là ordered index theo alphabet. Thứ tự chèn và thứ tự collation là hai khái niệm khác nhau.

## 11. Prefix search sau chuẩn hóa

Với trie, tìm tiền tố là đi theo từng đơn vị trong chuỗi query. Nếu khóa được chuẩn hóa lúc chèn, query cũng phải đi qua cùng pipeline trước khi tìm.

Ví dụ:

~~~python
import unicodedata

def index_key(text):
    return unicodedata.normalize("NFC", text)

stored = index_key("e\u0301clair")
query = index_key("\u00e9")

assert stored.startswith(query)
~~~

Ở đây cả từ và tiền tố được chuẩn hóa NFC trước khi kiểm tra.

### Prefix có thể phụ thuộc dạng chuẩn hóa

Một prefix theo code point có thể khác nhau giữa NFC và NFD. Ví dụ:

- NFC của é là một code point dựng sẵn.
- NFD của é bắt đầu bằng e rồi tới combining acute accent.

Vì vậy, prefix e có thể là prefix theo code point của dạng NFD nhưng không phải prefix code point của dạng NFC. Ứng dụng cần quyết định prefix được hiểu theo:

- Code point sau normalization.
- Grapheme cluster.
- Quy tắc tìm kiếm bỏ dấu hoặc không phân biệt dấu.
- Ranh giới từ/ngôn ngữ.

Không có một quy tắc prefix duy nhất đúng cho mọi sản phẩm.

### Chuẩn hóa query riêng có đủ không?

Hãy chuẩn hóa toàn bộ chuỗi lưu trữ và toàn bộ query bằng cùng một pipeline. Với các thao tác nối chuỗi hoặc cắt chuỗi tại ranh giới, normalization của hai mảnh riêng lẻ không nhất thiết ghép lại thành dạng chuẩn của chuỗi nối. Nếu tạo chuỗi mới bằng phép nối, hãy chuẩn hóa lại kết quả theo chính sách của chỉ mục.

## 12. Chỉ mục nên giữ khóa chuẩn và văn bản gốc

Một thiết kế hữu ích là tách:

- **Canonical key:** dùng equality, hashing và tra cứu.
- **Original/display text:** chuỗi cần hiển thị lại đúng như người dùng nhập hoặc theo dạng chuẩn hiển thị đã chọn.
- **Sort key:** khóa collation nếu cần sắp xếp theo locale.
- **Metadata:** locale, normalization form, case policy và phiên bản dữ liệu Unicode/collation.

Ví dụ một hash index có thể ánh xạ canonical key tới nhiều bản ghi:

~~~python
import unicodedata

def canonical_key(text):
    return unicodedata.normalize("NFC", text)


class StringIndex:
    def __init__(self):
        self.records = {}

    def add(self, display_text, value):
        key = canonical_key(display_text)
        self.records.setdefault(key, []).append(
            (display_text, value)
        )

    def find(self, query):
        return self.records.get(canonical_key(query), [])


index = StringIndex()
index.add("Caf\u00e9", 101)
index.add("Cafe\u0301", 102)

assert len(index.find("Caf\u00e9")) == 2
~~~

Trong ví dụ, hai cách viết canonical-equivalent cùng rơi vào một canonical key; chỉ mục vẫn giữ lại cả hai display text và giá trị tương ứng.

Nếu sản phẩm yêu cầu khóa duy nhất, thay vì lưu danh sách, cần quyết định khi hai chuỗi chuẩn hóa thành cùng key thì từ chối bản ghi sau, cập nhật bản ghi trước hay áp dụng quy tắc hợp nhất.

### Thay đổi chính sách chuẩn hóa

Nếu nâng phiên bản Unicode, đổi normalization form, đổi case policy hoặc collation locale, khóa đã lưu có thể thay đổi. Với chỉ mục lâu dài:

1. Ghi rõ phiên bản và cấu hình pipeline.
2. Giữ dữ liệu gốc để có thể tái tạo khóa.
3. Rebuild hoặc migrate chỉ mục khi đổi chính sách; Unicode normalization có các cam kết ổn định cho ký tự đã được gán, nhưng thay đổi phiên bản collation hoặc dữ liệu cho ký tự mới vẫn có thể làm sort key và kết quả sắp xếp thay đổi.
4. Không trộn khóa được tạo từ hai pipeline khác nhau trong cùng một namespace mà không gắn version.

Python cho biết phiên bản cơ sở dữ liệu Unicode mà module unicodedata đang dùng:

~~~python
import unicodedata

print(unicodedata.unidata_version)
~~~

Nếu nhiều dịch vụ cùng tạo canonical key, hãy bảo đảm chúng dùng các phiên bản và quy tắc tương thích, hoặc lưu phiên bản pipeline cùng dữ liệu để có thể migrate có kiểm soát.

## 13. Unicode và an toàn của định danh

Hai ký tự nhìn giống nhau không nhất thiết là canonical-equivalent hoặc compatibility-equivalent. Ví dụ chữ a Latin và chữ а Cyrillic có hình dạng gần giống nhưng code point khác nhau. NFC/NFD/NFKC không tự biến mọi homoglyph thành một ký tự chung.

Với username, hostname, tên tài khoản hoặc khóa dùng trong bảo mật, cần cân nhắc:

- Hạn chế hoặc kiểm soát script được phép trong một định danh.
- Phát hiện chuỗi trộn nhiều script bất thường nếu phù hợp.
- Xử lý ký tự điều khiển hướng văn bản (bidirectional controls).
- Xem xét ký tự vô hình, zero-width và variation selector theo chính sách sản phẩm.
- Dùng quy tắc IDNA phù hợp cho tên miền thay vì tự viết phép chuyển Unicode sang ASCII.

NFKC có thể giảm một số khác biệt tương thích, nhưng không phải bộ phát hiện ký tự giả mạo. Không nên xóa hoặc thay ký tự chỉ vì chúng nhìn lạ mà không có chính sách rõ ràng.

### Mật khẩu và dữ liệu xác thực

Không tự ý normalize, casefold hoặc trim mật khẩu nếu giao thức xác thực không quy định. Mọi bước biến đổi phải được thống nhất giữa lúc đăng ký, lưu trữ và xác thực; nếu thay đổi sau này có thể làm người dùng không đăng nhập được. Đây là chính sách của hệ thống xác thực, không phải quy tắc chung cho mọi khóa chuỗi.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| So sánh chuỗi gốc và giả định hình thức giống là cùng khóa | Không tìm thấy dạng composed/decomposed | Chuẩn hóa nhất quán trước equality |
| Chỉ normalize lúc insert | Query ở dạng khác không tìm thấy khóa | Dùng cùng pipeline lúc ghi và đọc |
| Dùng NFKC cho mọi văn bản | Gộp các khác biệt tương thích có ý nghĩa | Chọn normalization theo ngữ nghĩa dữ liệu |
| Nhầm NFD với bỏ dấu | Tìm kiếm sai hoặc mất phân biệt | NFD chỉ phân rã; accent folding là bước riêng |
| Dùng lower() thay casefold() mà không kiểm tra | Một số cặp không được gộp như mong muốn | Xác định yêu cầu caseless matching và kiểm thử |
| Dùng casefold mặc định cho mọi locale | Xử lý sai quy tắc chữ hoa/thường theo ngôn ngữ | Chọn locale-aware case mapping khi cần |
| Hash chuỗi gốc nhưng equality dùng canonical key | Vi phạm invariant equality/hash | Hash trên cùng canonical key |
| Dùng code point order như thứ tự từ điển ngôn ngữ | Kết quả sắp xếp không như người dùng mong đợi | Dùng collation đúng locale |
| Dùng độ dài code point như số ký tự nhìn thấy | Cắt hoặc tô sáng sai grapheme | Dùng grapheme segmentation và offset mapping |
| Chuẩn hóa từng mảnh rồi nối mà không chuẩn hóa lại | Chuỗi nối có thể không ở dạng chuẩn | Normalize chuỗi kết quả sau phép nối |
| Dùng NFKC để chống mọi homoglyph | Vẫn còn ký tự giả mạo nhìn giống nhau | Áp dụng chính sách identifier/security riêng |
| Đổi phiên bản Unicode mà không rebuild index | Khóa cũ và mới không nhất quán | Version hóa pipeline và migrate chỉ mục |

## 15. Bài tập tự kiểm tra

### Bài 1 — Canonical equivalent

Hai chuỗi é dựng sẵn và e cộng combining acute có bằng nhau khi so sánh code point nguyên bản không?

**Đáp án:** Không. Dãy code point khác nhau. Sau khi chuẩn hóa cùng dạng NFC hoặc NFD, chúng có cùng kết quả.

### Bài 2 — Phân biệt NFC và NFD

NFC và NFD khác nhau ở bước nào?

**Đáp án:** Cả hai dùng canonical decomposition và sắp thứ tự dấu; NFD giữ dạng phân rã, còn NFC kết hợp lại những chuỗi có thể kết hợp.

### Bài 3 — Compatibility normalization

Vì sao NFKC có thể biến chữ fullwidth A thành A ASCII trong khi NFC không làm vậy?

**Đáp án:** Fullwidth A có quan hệ compatibility với A ASCII, không phải canonical equivalence. NFKC xử lý compatibility decomposition; NFC chỉ xử lý canonical equivalence.

### Bài 4 — NFD có xóa dấu không?

Sau khi chuẩn hóa NFD, dấu sắc trong chữ é có biến mất không?

**Đáp án:** Không. Nó trở thành combining acute accent riêng. Muốn bỏ dấu cần bước accent folding riêng.

### Bài 5 — Case folding

Vì sao casefold có thể phù hợp hơn lower cho caseless matching?

**Đáp án:** Casefold được thiết kế cho so sánh không phân biệt hoa thường và có thể mở rộng một ký tự thành nhiều ký tự, ví dụ ß thành ss.

### Bài 6 — Hash invariant

Nếu equality coi hai chuỗi NFC-equivalent là bằng nhau, hash function phải thỏa điều kiện gì?

**Đáp án:** Hai chuỗi được coi bằng nhau phải có cùng hash. Hãy normalize trước rồi dùng canonical key cho cả equality và hashing.

### Bài 7 — Prefix

Một trie lưu từ đã chuẩn hóa NFC. Query prefix có nên được chuẩn hóa bằng NFD trước khi tìm không?

**Đáp án:** Không nếu index dùng NFC. Query phải đi qua cùng pipeline NFC để so sánh trên cùng biểu diễn.

### Bài 8 — Code point và grapheme

Vì sao len() trong Python có thể trả 2 cho một chữ hiển thị gồm chữ e và dấu sắc?

**Đáp án:** Python đếm code point; chuỗi đó có một code point e và một combining mark. Người dùng thường nhìn chúng như một grapheme cluster.

### Bài 9 — Ordering

Python sorted() trên chuỗi có tự áp dụng thứ tự từ điển tiếng Việt không?

**Đáp án:** Không. Nó dùng thứ tự so sánh chuỗi theo code point. Muốn locale-aware collation cần thư viện và quy tắc locale thích hợp.

### Bài 10 — Accent folding

Có nên bỏ toàn bộ combining marks trong mọi hệ thống tìm kiếm không?

**Đáp án:** Không. Việc bỏ dấu có thể gộp những từ khác nghĩa hoặc khác chính tả. Chỉ làm khi yêu cầu sản phẩm cho phép và phải kiểm thử theo ngôn ngữ.

### Bài 11 — Lưu khóa và hiển thị

Vì sao chỉ mục nên giữ cả canonical key và display text?

**Đáp án:** Canonical key giúp equality/hash nhất quán; display text giữ cách viết cần hiển thị. Chuẩn hóa có thể đổi số lượng hoặc thứ tự code point nên không phải lúc nào cũng dùng được làm văn bản hiển thị gốc.

### Bài 12 — Thay đổi phiên bản

Khi đổi normalization/collation policy, vì sao có thể cần rebuild chỉ mục?

**Đáp án:** Khóa chuẩn hoặc sort key có thể thay đổi theo policy/phiên bản. Cần tạo lại khóa từ dữ liệu gốc để tránh trộn các quy tắc cũ và mới.

---

**Ghi nhớ:** Trước khi lập chỉ mục chuỗi, hãy xác định equality, ordering và hashing riêng biệt. NFC/NFD xử lý canonical equivalence; NFKC/NFKD còn gộp compatibility distinctions; casefold, accent folding và locale collation là các chính sách bổ sung. Dùng cùng pipeline khi ghi và truy vấn, hash trên chính canonical key, giữ display text riêng và version hóa quy tắc. Với trie, prefix phải được chuẩn hóa theo cùng quy ước; với giao diện Unicode, phân biệt code point với grapheme cluster và giữ ánh xạ vị trí nếu cần tô sáng văn bản gốc.
