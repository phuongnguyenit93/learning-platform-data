# Chuẩn hóa văn bản tiếng Việt và cân nhắc tách từ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao văn bản tiếng Việt cần được chuẩn hóa Unicode, khoảng trắng, chữ hoa/chữ thường và dấu câu theo mục tiêu xử lý.
2. Phân biệt **âm tiết**, **token theo khoảng trắng** và **từ từ vựng**; hiểu vì sao tách theo dấu cách chưa chắc đã là tách từ tiếng Việt.
3. Chọn cách chuẩn hóa và tách từ phù hợp với bài toán phân loại, tìm kiếm, trích xuất thực thể hoặc mô hình chuỗi.
4. Sử dụng công cụ tách từ tiếng Việt, kiểm tra lỗi phân đoạn, từ ngoài từ điển và các cụm từ chuyên ngành.
5. Kết hợp word n-gram, character n-gram và TF-IDF; biết khi nào nên giữ dấu, dấu câu, số, tên riêng và từ phủ định.
6. Đưa tiền xử lý và vector hóa vào pipeline huấn luyện để tránh rò rỉ dữ liệu, đồng thời đánh giá tác động của từng lựa chọn trên tập kiểm thử phù hợp.

Bài thuộc chương **Đặc trưng theo miền** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, văn bản tiếng Việt cần được chuyển thành biểu diễn nhất quán. Chuẩn hóa giúp giảm khác biệt hình thức không cần thiết; tách từ giúp mô hình nhận diện đơn vị ngôn ngữ có ý nghĩa. Tuy nhiên, xử lý quá mạnh có thể xóa dấu hiệu quan trọng hoặc làm đổi nghĩa câu.

## 1. Vì sao cần chuẩn hóa văn bản tiếng Việt?

Văn bản thu thập từ website, biểu mẫu, ứng dụng, email và hệ thống hỗ trợ có thể khác nhau dù người viết muốn diễn đạt cùng một nội dung:

- Chữ hoa/chữ thường khác nhau: `Học Máy`, `học máy`, `HỌC MÁY`.
- Khoảng trắng thừa hoặc ký tự khoảng trắng không ngắt dòng (non-breaking space).
- Một ký tự tiếng Việt được lưu bằng mã Unicode dựng sẵn hoặc bằng ký tự cơ sở kết hợp dấu.
- HTML entity như `&amp;`, dấu câu lặp, xuống dòng và ký tự điều khiển.
- Tên riêng, mã khóa học, số liệu và viết tắt có nhiều cách viết.
- Người dùng viết tắt, gõ thiếu dấu hoặc dùng từ chuyên ngành chưa có trong từ điển.

Nếu không chuẩn hóa, cùng một nội dung có thể bị xem như nhiều token khác nhau. Ví dụ, chuỗi có dấu `ế` có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng `e` cộng các dấu kết hợp. Hai chuỗi nhìn giống nhau nhưng so sánh nhị phân có thể cho kết quả khác.

Mục tiêu của chuẩn hóa là **đưa những khác biệt không quan trọng về cùng một biểu diễn**, đồng thời giữ lại khác biệt có ý nghĩa với bài toán.

## 2. Chuẩn hóa Unicode: NFC, NFD và NFKC

Unicode quy định nhiều cách biểu diễn ký tự. Với tiếng Việt, một ký tự có thể được lưu ở dạng:

- **Dạng dựng sẵn (precomposed):** chữ cái và dấu được biểu diễn bằng một code point.
- **Dạng tổ hợp (decomposed):** chữ cái cơ sở đi cùng một hoặc nhiều dấu kết hợp.

Hai dạng có thể hiển thị giống nhau nhưng khác chuỗi code point. Python cung cấp module chuẩn `unicodedata` để chuẩn hóa:

~~~python
import unicodedata

composed = "\u1EBF"          # ế: một code point dựng sẵn
decomposed = "e\u0302\u0301" # e + dấu mũ + dấu sắc

print(composed == decomposed)  # False
print(unicodedata.normalize("NFC", composed)
      == unicodedata.normalize("NFC", decomposed))  # True
~~~

### Nên chọn dạng nào?

| Dạng | Ý nghĩa | Cách dùng thường gặp |
|---|---|---|
| **NFC** | Kết hợp các chuỗi tương đương về dạng dựng sẵn khi có thể | Lựa chọn mặc định phù hợp cho phần lớn pipeline văn bản tiếng Việt |
| **NFD** | Phân rã ký tự thành ký tự cơ sở và dấu kết hợp | Phân tích code point hoặc một số tác vụ xử lý dấu |
| **NFKC** | Chuẩn hóa tương thích, có thể gộp thêm một số dạng ký tự tương đương về mặt trình bày | Chỉ dùng khi đã đánh giá tác động lên mã, ký hiệu và văn bản |

**NFC không phải bộ sửa chính tả.** Nó không tự thống nhất mọi biến thể chính tả, cách đặt dấu theo thói quen gõ hoặc lỗi đánh máy. NFKC còn có thể biến đổi ký tự trình bày, chữ số khoanh tròn hoặc dạng tương thích; không nên áp dụng vô điều kiện cho mã định danh và văn bản cần bảo toàn chính xác.

### Không xóa dấu tiếng Việt một cách mặc định

Các từ như `ma`, `má`, `mà`, `mả`, `mã`, `mạ` có thể mang nghĩa khác nhau. Xóa dấu sẽ gộp các từ đó thành cùng một chuỗi và làm mất thông tin.

Giữ dấu là lựa chọn mặc định cho phân loại văn bản, tìm kiếm có dấu, trích xuất thực thể và phân tích ngữ nghĩa. Nếu sản phẩm cần tìm kiếm không dấu, có thể tạo **một trường phụ trợ không dấu** cho truy hồi hoặc matching gần đúng, trong khi giữ nguyên văn bản gốc và trường chuẩn hóa có dấu. Không dùng bản không dấu làm nguồn duy nhất.

## 3. Chuẩn hóa chữ hoa, khoảng trắng và dấu câu

### Chữ hoa/chữ thường

Với phân loại chủ đề thông thường, chuyển về chữ thường giúp giảm số biến thể:

`HỌC MÁY`, `Học Máy` → `học máy`.

Python có `lower()` và `casefold()`. `casefold()` mạnh hơn cho so sánh không phân biệt hoa/thường trên Unicode. Với phần lớn văn bản tiếng Việt, cả hai đều có thể hữu ích; lựa chọn phải phù hợp với mục tiêu.

Không nên luôn chuyển chữ thường:

- Nhận diện tên riêng và tổ chức có thể cần thông tin viết hoa.
- Mã sản phẩm, mã khóa học hoặc định danh có thể phân biệt chữ hoa/chữ thường.
- Một số tác vụ phân tích phong cách hoặc cấu trúc tài liệu cần giữ nguyên định dạng.

### Khoảng trắng

Có thể:

- Thay non-breaking space bằng dấu cách thông thường.
- Xóa hoặc xử lý zero-width space theo quy tắc nguồn.
- Gộp nhiều khoảng trắng liên tiếp thành một.
- Cắt khoảng trắng ở đầu/cuối.
- Giữ ranh giới câu và đoạn nếu mô hình cần thông tin cấu trúc.

Không nên xóa mọi ký tự Unicode không phải chữ cái bằng một biểu thức chính quy đơn giản. Cách đó có thể làm mất dấu câu, chữ số, ký hiệu toán học, emoji hoặc ranh giới có ích.

### Dấu câu

Việc giữ hay chuẩn hóa dấu câu phụ thuộc bài toán:

| Bài toán | Cách xử lý gợi ý |
|---|---|
| Phân loại chủ đề | Có thể chuẩn hóa dấu câu lặp; giữ dấu câu có ý nghĩa nếu giúp phân loại |
| Phân tích cảm xúc | Giữ `!`, `?`, emoji hoặc số lần lặp nếu đó là tín hiệu |
| Tìm kiếm | Có thể chuẩn hóa một số dấu phân cách, nhưng giữ dấu trong mã và tên riêng |
| Trích xuất thực thể | Cần giữ cấu trúc tên, dấu gạch nối, dấu chấm trong viết tắt |
| Nhận dạng tiếng nói/văn bản | Cần quy tắc dấu câu phù hợp với dữ liệu và đầu ra |

Ví dụ `!!!` có thể được rút gọn thành `!` để giảm biến thể, nhưng trong phân tích cảm xúc, số dấu chấm than cũng có thể mang tín hiệu cường độ. Hãy thử nghiệm thay vì xóa theo thói quen.

## 4. Làm sạch HTML, URL, số và nội dung đặc biệt

Văn bản thực tế có thể chứa:

- HTML tag và HTML entity.
- URL, email, số điện thoại hoặc mã định danh.
- Mốc thời gian, số tiền, điểm số và mã khóa học.
- Hashtag, emoji, ký hiệu và đoạn trích dẫn.

### HTML

Nếu đầu vào là HTML, nên dùng parser HTML để lấy nội dung văn bản; không nên xóa tag bằng một regex đơn giản vì HTML có cấu trúc lồng nhau và ký tự đặc biệt. Nếu đầu vào chỉ có entity đã escape, `html.unescape()` có thể giải mã entity.

### URL, email và số

Có thể thay URL bằng token như `<URL>`, email bằng `<EMAIL>` hoặc số điện thoại bằng `<PHONE>` nếu danh tính cụ thể không cần cho mục tiêu. Nhưng với bài toán phân loại giao dịch, hỗ trợ kỹ thuật hoặc phát hiện gian lận, cấu trúc số/mã có thể quan trọng; cần giữ một dạng đặc trưng phù hợp.

Đối với điểm số hoặc thời gian, thay mọi số bằng một token chung có thể xóa tín hiệu. Ví dụ `điểm 4` và `điểm 10` khác nhau về ý nghĩa. Có thể chuẩn hóa định dạng số nhưng vẫn giữ giá trị hoặc tạo đặc trưng số riêng.

### Dữ liệu nhạy cảm

Trước khi tạo đặc trưng, xác định có cần giữ tên, email, số điện thoại hoặc thông tin định danh hay không. Nếu không cần, hãy loại hoặc thay thế bằng token theo chính sách dữ liệu. Không đưa định danh cá nhân vào vocabulary chỉ vì chúng xuất hiện trong văn bản.

## 5. Âm tiết và từ tiếng Việt: vì sao tách theo dấu cách chưa đủ?

Tiếng Việt viết các **âm tiết** cách nhau bằng khoảng trắng. Tuy nhiên, một từ từ vựng có thể gồm nhiều âm tiết:

- `học sinh` thường được xem là một từ ghép.
- `sinh viên` là một đơn vị từ vựng gồm hai âm tiết.
- `công nghệ thông tin` gồm các đơn vị từ vựng `công nghệ` và `thông tin`.
- `thành phố Hồ Chí Minh` có các ranh giới từ và tên riêng cần được xử lý phù hợp.

Do đó, phép `text.split()` chỉ tách theo khoảng trắng, thường tạo ra **token âm tiết**, chưa chắc tạo ra token từ vựng.

Ví dụ:

~~~text
Văn bản: "Sinh viên học máy tại thành phố Hồ Chí Minh"

Tách khoảng trắng:
["Sinh", "viên", "học", "máy", "tại", "thành", "phố", "Hồ", "Chí", "Minh"]

Một kết quả phân đoạn từ có thể có dạng:
["Sinh_viên", "học_máy", "tại", "thành_phố", "Hồ_Chí_Minh"]
~~~

Kết quả cụ thể phụ thuộc bộ tách từ, từ điển, ngữ cảnh và phiên bản công cụ. Không có một phân đoạn duy nhất đúng cho mọi mục tiêu hoặc mọi bộ dữ liệu.

### Token âm tiết và token từ

| Cách biểu diễn | Ví dụ | Ưu điểm | Hạn chế |
|---|---|---|---|
| Theo khoảng trắng/âm tiết | `học`, `sinh`, `viên` | Đơn giản, không cần mô hình tách từ | Có thể chia nhỏ từ nhiều âm tiết |
| Theo từ đã phân đoạn | `học_sinh`, `sinh_viên` | Giữ được một số đơn vị từ vựng | Phụ thuộc chất lượng bộ tách từ |
| Theo ký tự | Các n-gram ký tự | Hữu ích với lỗi gõ và từ ngoài từ điển | Không trực tiếp biểu diễn ranh giới từ |

## 6. Tách từ tiếng Việt (word segmentation)

**Word segmentation** là quá trình dự đoán ranh giới từ trong chuỗi âm tiết. Bộ tách từ sử dụng từ điển, luật hoặc mô hình học từ ngữ cảnh để quyết định các âm tiết nào tạo thành một từ.

Một số công cụ thường gặp trong hệ sinh thái Python:

- **Underthesea:** cung cấp các tiện ích NLP tiếng Việt, trong đó có tách từ.
- **PyVi:** cung cấp bộ tách từ và một số tiện ích xử lý tiếng Việt.
- **VnCoreNLP:** bộ công cụ NLP tiếng Việt có thành phần word segmentation, POS tagging, NER và các tác vụ khác; cách cài đặt/vận hành khác với thư viện Python thuần.

Khi chọn công cụ, cần kiểm tra:

1. Phiên bản, giấy phép và yêu cầu môi trường.
2. Chất lượng trên dữ liệu thuộc miền của mình, không chỉ trên ví dụ chung.
3. Cách xử lý tên riêng, từ viết tắt, thuật ngữ và từ mới.
4. Tính ổn định giữa các phiên bản.
5. Tốc độ, bộ nhớ và khả năng triển khai batch/online.

### Tách câu trước hay tách từ trước?

Thông thường, pipeline văn bản dài nên xác định ranh giới câu/đoạn phù hợp trước hoặc trong bước tách từ. Nếu nối nhiều câu thành một chuỗi mà không giữ ranh giới, mô hình n-gram có thể tạo cụm giả giữa từ cuối câu trước và từ đầu câu sau.

Với văn bản ngắn đã là một câu, có thể chuẩn hóa rồi đưa trực tiếp vào word segmenter.

### Từ ngoài từ điển và thuật ngữ chuyên ngành

Bộ tách từ có thể:

- Chia một thuật ngữ nhiều âm tiết thành các phần riêng.
- Ghép nhầm hai âm tiết thành một từ.
- Xử lý tên riêng hoặc mã khóa học không nhất quán.
- Không nhận ra từ mới, tiếng lóng hoặc cách viết tắt.

Hãy tạo một tập mẫu gán nhãn thủ công từ chính miền dữ liệu để kiểm tra phân đoạn. Với thuật ngữ quan trọng, cân nhắc từ điển miền hoặc cơ chế bổ sung từ vựng được công cụ hỗ trợ. Không tự thay mọi cụm hiếm thành một token chỉ vì muốn vocabulary nhỏ hơn.

## 7. Tách từ ảnh hưởng thế nào đến đặc trưng?

Giả sử văn bản là:

`Người học cần hỗ trợ học máy cơ bản`

Nếu dùng token âm tiết:

`người`, `học`, `cần`, `hỗ`, `trợ`, `học`, `máy`, `cơ`, `bản`

Nếu dùng từ đã phân đoạn:

`người_học`, `cần`, `hỗ_trợ`, `học_máy`, `cơ_bản`

Sự khác biệt ảnh hưởng tới:

- **Vocabulary:** token từ ghép tạo đặc trưng có ý nghĩa hơn nhưng có thể tăng số token hiếm.
- **Frequency:** số lần xuất hiện của `học` có thể khác khi `học_máy` được ghép thành một token.
- **N-gram:** bigram âm tiết có thể biểu diễn cụm từ nhưng phụ thuộc vị trí; word unigram giữ cụm ổn định hơn.
- **Tính tổng quát:** token âm tiết có thể tái sử dụng thành phần trong từ mới; token ghép có thể khó xử lý từ ngoài từ điển.
- **Diễn giải:** token từ ghép thường gần đơn vị từ vựng hơn, nhưng vẫn có thể phụ thuộc cách phân đoạn.

Không có kết luận rằng word segmentation luôn tốt hơn whitespace tokenization. Cần so sánh trên validation/test của bài toán cụ thể.

## 8. N-gram từ và n-gram ký tự

### Word n-gram

Với chuỗi token \(w_1,w_2,\ldots,w_n\):

- Unigram: từng token riêng.
- Bigram: cặp token liên tiếp.
- Trigram: bộ ba token liên tiếp.

Ví dụ với `học_máy là một lĩnh_vực`:

- Unigram: `học_máy`, `là`, `một`, `lĩnh_vực`.
- Bigram: `học_máy là`, `là một`, `một lĩnh_vực`.

N-gram giúp giữ một phần ngữ cảnh cục bộ. Tuy nhiên, n-gram dài làm vocabulary tăng nhanh và tạo nhiều đặc trưng thưa.

### Character n-gram

Character n-gram cắt chuỗi theo dãy ký tự, có thể giúp:

- Nhận ra từ có lỗi gõ nhẹ.
- Xử lý tên riêng hoặc thuật ngữ chưa có trong từ điển.
- Giữ một số cấu trúc hình thái và hậu tố/tiền tố.
- Bổ sung tín hiệu khi bộ tách từ không ổn định.

Đổi lại, character n-gram tạo nhiều đặc trưng, có thể nhạy với dấu câu và biến thể chính tả. Khi dùng, nên kết hợp với giới hạn vocabulary, regularization và đánh giá theo bộ dữ liệu thực tế.

### Kết hợp word và character features

Một cách phổ biến là dùng hai nhánh:

1. Word-level TF-IDF để nắm từ và cụm từ.
2. Character-level TF-IDF để nắm mẫu ký tự, lỗi gõ và từ hiếm.

Sau đó nối vector hoặc dùng một kiến trúc kết hợp phù hợp. Cần so sánh ablation: chỉ word, chỉ character, và word + character.

## 9. Stopwords và phủ định: không xóa theo danh sách máy móc

Stopword là từ xuất hiện thường xuyên nhưng có thể ít đóng góp trong một số bài toán, ví dụ một số hư từ hoặc từ nối. Tuy nhiên, việc loại stopword phụ thuộc nhiệm vụ:

- Trong phân loại chủ đề, một số từ chức năng có thể ít hữu ích.
- Trong phân tích cảm xúc, từ phủ định và từ chỉ mức độ rất quan trọng.
- Trong tìm kiếm, từ phổ biến có thể vẫn cần để giữ cụm truy vấn.
- Trong phân tích ngữ pháp, các hư từ có thể là tín hiệu chính.

Đặc biệt, không nên loại các từ phủ định như:

`không`, `chưa`, `chẳng`, `không phải`, `chưa từng`.

So sánh:

- `dịch vụ tốt`
- `dịch vụ không tốt`

Nếu xóa `không`, hai câu có thể trở nên gần như giống nhau trong biểu diễn bag-of-words. Hãy kiểm tra stopword list trên ví dụ thực tế và giữ lại từ phủ định/cụm phủ định phù hợp.

## 10. Ví dụ chuẩn hóa văn bản bằng Python

Đoạn mã sau tạo một bước chuẩn hóa cơ bản:

~~~python
import html
import re
import unicodedata


def normalize_vietnamese(text: str, lowercase: bool = True) -> str:
    """Chuẩn hóa Unicode và khoảng trắng, không xóa dấu tiếng Việt."""
    text = html.unescape(str(text))
    text = unicodedata.normalize("NFC", text)

    # Chuẩn hóa các dạng khoảng trắng thường gặp.
    text = text.replace("\u00a0", " ")
    text = text.replace("\u200b", "")
    text = text.replace("\ufeff", "")

    if lowercase:
        text = text.casefold()

    # Gộp khoảng trắng; giữ dấu câu và chữ số.
    text = re.sub(r"\s+", " ", text).strip()
    return text


samples = [
    "  HỌC\u00a0MÁY   là   một lĩnh vực. ",
    "Tôi yêu tiếng Việt",
    "Dịch vụ này KHÔNG tốt!!!",
    "Điểm quiz: 9,5/10 &amp; hoàn thành",
]

for sample in samples:
    normalized = normalize_vietnamese(sample)
    print(normalized)
    # Chuẩn hóa nên có tính idempotent.
    assert normalize_vietnamese(normalized) == normalized
~~~

### Vì sao hàm này không làm mọi việc?

- `html.unescape()` giải mã HTML entity, không loại bỏ HTML tag. Nếu đầu vào là HTML, hãy dùng HTML parser.
- Hàm giữ dấu câu, chữ số, emoji và dấu tiếng Việt.
- Hàm chuyển chữ thường theo mặc định; tác vụ NER hoặc mã định danh có thể cần `lowercase=False`.
- Hàm không sửa chính tả, không bỏ dấu, không thay URL/email và không tự đoán thuật ngữ.
- `NFC` chuẩn hóa dạng Unicode tương đương, không đồng nhất mọi cách viết khác nhau về chính tả.

Một bước tiền xử lý tốt nên có **đầu vào/đầu ra xác định**, có kiểm thử trên các trường hợp Unicode, và không làm mất thông tin ngoài chủ đích.

## 11. Ví dụ tách từ với Underthesea

Cài đặt trong môi trường dự án:

~~~bash
pip install underthesea
~~~

Ví dụ:

~~~python
from underthesea import word_tokenize

text = "Sinh viên học máy tại thành phố Hồ Chí Minh."
normalized = normalize_vietnamese(text)

# format="text" trả về chuỗi token; dấu gạch dưới biểu diễn
# các âm tiết được ghép thành một từ theo kết quả của bộ tách.
segmented_text = word_tokenize(normalized, format="text")
tokens = segmented_text.split()

print(segmented_text)
print(tokens)
~~~

Kết quả minh họa có thể có dạng:

~~~text
sinh_viên học_máy tại thành_phố hồ_chí_minh .
~~~

Kết quả thực tế phụ thuộc phiên bản và mô hình/từ điển của công cụ. Hãy kiểm tra trên các câu thuộc miền của mình, đặc biệt là tên riêng, mã sản phẩm, thuật ngữ mới và câu có cấu trúc phức tạp.

### Tự kiểm tra phân đoạn

Tạo bảng đánh giá thủ công:

| Câu gốc | Kết quả mong đợi theo quy ước dự án | Kết quả công cụ | Ghi chú |
|---|---|---|---|
| Sinh viên học máy | `sinh_viên`, `học_máy` | Điền sau khi chạy | Kiểm tra từ ghép |
| Thành phố Hồ Chí Minh | `thành_phố`, `Hồ_Chí_Minh` | Điền sau khi chạy | Kiểm tra tên riêng |
| Công nghệ thông tin | `công_nghệ`, `thông_tin` | Điền sau khi chạy | Kiểm tra thuật ngữ |
| Không hài lòng | `không`, `hài_lòng` | Điền sau khi chạy | Giữ phủ định |

Quy ước mong đợi là lựa chọn của dự án để đánh giá, không phải khẳng định rằng mọi bộ tách từ phải trả về đúng một chuỗi duy nhất. Có thể đo precision/recall/F1 ở mức ranh giới từ nếu có tập gán nhãn chuẩn.

## 12. Tạo TF-IDF cho văn bản tiếng Việt

TF-IDF biểu diễn tài liệu bằng trọng số dựa trên tần suất token trong tài liệu và độ hiếm của token trong tập tài liệu:

\[
TFIDF(t,d)=TF(t,d)\times IDF(t).
\]

Với word segmentation, ta có thể dùng bộ tách từ làm tokenizer cho `TfidfVectorizer`. Quan trọng là **vocabulary và IDF phải được học từ train**, không fit trên toàn bộ dữ liệu trước khi chia tập.

~~~python
import unicodedata
from underthesea import word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer


def normalize_vi(text):
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("\u00a0", " ")
    text = " ".join(text.casefold().split())
    return text


def vietnamese_tokens(text):
    segmented = word_tokenize(text, format="text")
    return segmented.split()


word_tfidf = TfidfVectorizer(
    preprocessor=normalize_vi,
    tokenizer=vietnamese_tokens,
    token_pattern=None,
    lowercase=False,
    strip_accents=None,
    ngram_range=(1, 2),
    min_df=2,
    max_df=0.98,
    sublinear_tf=True,
)

# Chỉ fit trên văn bản train.
X_train_tfidf = word_tfidf.fit_transform(texts_train)

# Validation/test chỉ được transform bằng vocabulary và IDF đã fit.
X_valid_tfidf = word_tfidf.transform(texts_valid)
X_test_tfidf = word_tfidf.transform(texts_test)
~~~

Trong ví dụ, `texts_train`, `texts_valid`, `texts_test` là các danh sách văn bản đã được chia theo thiết kế phù hợp; `min_df=2` chỉ là tham số minh họa và cần điều chỉnh theo quy mô dữ liệu. Nếu chỉ có một tập nhỏ, `min_df=1` có thể phù hợp hơn.

### Kết hợp word n-gram và character n-gram

~~~python
from sklearn.pipeline import FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer

word_branch = TfidfVectorizer(
    preprocessor=normalize_vi,
    tokenizer=vietnamese_tokens,
    token_pattern=None,
    lowercase=False,
    ngram_range=(1, 2),
    min_df=2,
)

char_branch = TfidfVectorizer(
    preprocessor=normalize_vi,
    analyzer="char_wb",
    lowercase=False,
    strip_accents=None,
    ngram_range=(3, 5),
    min_df=2,
)

combined_features = FeatureUnion([
    ("word", word_branch),
    ("char", char_branch),
])

# Fit trên train, transform các tập còn lại.
X_train = combined_features.fit_transform(texts_train)
X_valid = combined_features.transform(texts_valid)
X_test = combined_features.transform(texts_test)
~~~

Hai nhánh sử dụng cùng bước chuẩn hóa nhưng biểu diễn ở hai mức khác nhau. Word branch nhận token từ bộ tách từ; char branch dùng chuỗi ký tự đã chuẩn hóa. Không áp dụng `strip_accents="unicode"` mặc định cho văn bản tiếng Việt nếu dấu mang ý nghĩa phân biệt từ.

## 13. Đưa tiền xử lý vào pipeline huấn luyện

Trong sản phẩm, nên gói vectorizer và mô hình vào cùng pipeline để cross-validation chỉ fit vocabulary/IDF trên phần train của từng fold:

~~~python
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

# texts và labels là dữ liệu đã kiểm tra nhãn.
texts_train, texts_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.2,
    random_state=42,
    stratify=labels,
)

classifier = Pipeline([
    ("features", combined_features),
    ("model", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
    )),
])

classifier.fit(texts_train, y_train)
predictions = classifier.predict(texts_test)
print(classification_report(y_test, predictions))
~~~

`combined_features` là FeatureUnion ở phần trước. Pipeline giúp mọi bước fit được gọi đúng trên dữ liệu train trong mỗi fold khi dùng cross-validation. Nếu nhiều văn bản thuộc cùng một người dùng, bài đăng hoặc cuộc hội thoại, cần chia theo **group** để nội dung gần trùng của cùng một nguồn không rơi vào cả train và test. Nếu mục tiêu là dự đoán tương lai, nên cân nhắc chia theo thời gian.

## 14. Chọn chiến lược theo bài toán

| Bài toán | Chuẩn hóa/tách từ nên xem xét | Rủi ro cần tránh |
|---|---|---|
| Phân loại chủ đề | NFC, casefold, word segmentation, word n-gram | Xóa thuật ngữ hiếm, dùng vocabulary từ test |
| Phân tích cảm xúc | Giữ phủ định, dấu câu/emoji có ích; word + char n-gram | Xóa `không`, chuẩn hóa mất cường độ |
| Tìm kiếm văn bản | Giữ bản gốc, chuẩn hóa Unicode, có thể tạo trường không dấu phụ trợ | Gộp các từ khác nghĩa khi xóa dấu |
| Nhận diện thực thể | Giữ chữ hoa, dấu, cấu trúc tên và mã | Chuyển hết chữ thường hoặc xóa dấu gạch nối |
| Phân loại văn bản chuyên ngành | Từ điển miền, kiểm tra OOV, word + char features | Bộ tách từ không nhận ra thuật ngữ mới |
| Phân tích câu/chuỗi | Giữ thứ tự, ranh giới câu và token nhất quán | Nối câu hoặc xóa dấu câu làm mất cấu trúc |

### Có nên bỏ dấu, bỏ stopword hoặc stemming?

- **Bỏ dấu:** chỉ dùng như một biểu diễn phụ cho mục tiêu tìm kiếm/matching cụ thể; giữ văn bản gốc và có đánh giá collision.
- **Stopword removal:** dùng danh sách theo miền và bài toán; giữ phủ định, từ chỉ mức độ và từ có ý nghĩa trong câu.
- **Stemming:** không nên áp dụng máy móc như với một số ngôn ngữ biến hình mạnh; tiếng Việt có cấu trúc và cách ghép từ riêng. Nếu dùng lemmatization hoặc chuẩn hóa hình thái, phải chọn công cụ có hỗ trợ tiếng Việt và đánh giá.
- **Sửa chính tả tự động:** có thể hữu ích, nhưng cần tránh đổi tên riêng, thuật ngữ, mã và cách viết người dùng cố ý. Giữ bản gốc để đối chiếu.

## 15. Đánh giá chất lượng chuẩn hóa và tách từ

Không nên đánh giá một pipeline chỉ bằng cách xem vài câu có vẻ đẹp. Có thể xây dựng bộ kiểm tra gồm:

### A. Kiểm thử chuẩn hóa

- Chuỗi Unicode NFC và NFD tương đương phải trở thành cùng dạng chuẩn.
- Chuẩn hóa lặp lại không làm thay đổi kết quả: \(N(N(x))=N(x)\) (idempotence).
- Dấu tiếng Việt được giữ đúng.
- Không vô tình xóa phủ định, chữ số hoặc mã định danh cần thiết.
- Khoảng trắng và HTML entity được xử lý theo quy tắc đã định.

### B. Kiểm thử tách từ

- Tập câu có ranh giới từ được gán nhãn.
- Đo precision, recall và F1 của ranh giới từ hoặc metric phù hợp với bộ công cụ.
- Kiểm tra riêng tên riêng, thuật ngữ, viết tắt, từ mới và câu dài.
- Kiểm tra tốc độ, bộ nhớ và sự ổn định phiên bản.

### C. Đánh giá theo mục tiêu mô hình

So sánh các cấu hình trên cùng split:

1. Token âm tiết theo khoảng trắng.
2. Word segmentation.
3. Character n-gram.
4. Word + character features.
5. Các lựa chọn chuẩn hóa/stopword khác nhau.

Dùng metric phù hợp như macro-F1, weighted-F1, precision/recall theo lớp, PR-AUC hoặc metric truy hồi như Recall@k/MRR cho tìm kiếm. Nếu dữ liệu mất cân bằng, accuracy đơn lẻ có thể che khuất chất lượng lớp hiếm.

### D. Phân tích lỗi

Đọc các trường hợp:

- Hai câu khác nghĩa nhưng sau chuẩn hóa trở thành giống nhau.
- Thuật ngữ bị tách sai hoặc tách không nhất quán.
- Tên riêng bị đổi dạng.
- Từ phủ định bị bỏ.
- Từ hiếm bị loại bởi `min_df`.
- Từ mới xuất hiện ở test/production không có trong vocabulary train.

Kết quả mô hình tăng không tự chứng minh mọi bước tiền xử lý đều đúng; cần xem cả chất lượng, khả năng tổng quát hóa và tính phù hợp ngôn ngữ.

## 16. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không chuẩn hóa Unicode | Chuỗi nhìn giống nhưng thành token khác nhau | Dùng NFC nhất quán |
| Xóa toàn bộ dấu tiếng Việt | Gộp từ khác nghĩa | Giữ dấu; nếu cần tìm không dấu, tạo trường phụ |
| Chỉ dùng `split()` rồi gọi đó là word segmentation | Từ nhiều âm tiết bị chia nhỏ | So sánh token âm tiết và kết quả word segmenter |
| Xóa tất cả dấu câu | Mất tín hiệu cảm xúc, tên riêng hoặc cấu trúc | Quyết định theo tác vụ |
| Xóa stopword không kiểm tra | Mất từ phủ định và quan hệ ngữ nghĩa | Xây danh sách theo miền, kiểm tra ví dụ |
| Dùng bộ tách từ không đánh giá trên miền | Thuật ngữ và tên riêng bị phân đoạn sai | Tạo bộ kiểm tra thủ công, bổ sung từ vựng phù hợp |
| Fit TF-IDF trên toàn bộ dữ liệu | Vocabulary/IDF đã thấy validation/test | Fit vectorizer trong train/CV pipeline |
| Chia ngẫu nhiên văn bản gần trùng | Test quá giống train, metric lạc quan | Deduplicate và chia theo group/thời gian |
| Chuẩn hóa mã số như từ thông thường | Mất ý nghĩa định danh/số liệu | Định nghĩa placeholder và feature số riêng |
| Thay phiên bản segmenter không kiểm soát | Token và feature thay đổi giữa train/serving | Pin version, lưu cấu hình và kiểm tra regression |

## 17. Bài tập tự kiểm tra

Hãy tự làm trước khi xem gợi ý.

### Bài 1 — Unicode

Hai chuỗi sau nhìn giống nhau nhưng so sánh bằng Python cho kết quả `False`:

~~~python
a = "\u1EBF"
b = "e\u0302\u0301"
~~~

1. Vì sao chúng khác nhau?
2. Dùng hàm nào để đưa chúng về dạng chuẩn tương đương?
3. Vì sao không nên dùng NFKC cho mọi trường dữ liệu?

### Bài 2 — Âm tiết và từ

Với câu `Sinh viên học máy tại thành phố Hồ Chí Minh`, hãy:

1. Tách theo khoảng trắng.
2. Đề xuất một cách phân đoạn từ.
3. Nêu hai trường hợp bộ tách từ có thể sai.

### Bài 3 — Phủ định

So sánh `dịch vụ tốt` và `dịch vụ không tốt`. Nếu xóa stopword `không`, mô hình có thể gặp vấn đề gì? Hãy đề xuất cách xử lý.

### Bài 4 — Chọn đặc trưng

Một bộ dữ liệu hỗ trợ người học có nhiều lỗi gõ và thuật ngữ mới. Hãy đề xuất cấu hình word/character n-gram, cách chuẩn hóa dấu và cách đánh giá.

### Bài 5 — Tránh leakage

Một nhóm chạy `TfidfVectorizer.fit_transform()` trên toàn bộ văn bản trước khi chia train/test. Sai ở đâu? Hãy viết lại trình tự đúng và nêu cách dùng Pipeline trong cross-validation.

### Gợi ý tự đối chiếu

1. Một chuỗi dùng code point dựng sẵn, chuỗi kia dùng ký tự cơ sở và dấu kết hợp. `unicodedata.normalize("NFC", text)` đưa chúng về dạng chuẩn tương đương. NFKC có thể biến đổi một số ký tự tương thích và ký hiệu, nên cần đánh giá theo trường dữ liệu.
2. Tách khoảng trắng cho ra các âm tiết `Sinh`, `viên`, `học`, `máy`, `tại`, `thành`, `phố`, `Hồ`, `Chí`, `Minh`. Một phân đoạn từ có thể là `sinh_viên`, `học_máy`, `tại`, `thành_phố`, `Hồ_Chí_Minh`. Bộ tách có thể sai với tên riêng, thuật ngữ mới, viết tắt hoặc câu mơ hồ.
3. Xóa `không` làm câu phủ định gần giống câu khẳng định, khiến phân tích cảm xúc sai. Giữ phủ định và kiểm tra stopword list theo tác vụ.
4. Giữ dấu tiếng Việt, chuẩn hóa NFC/khoảng trắng; dùng word n-gram từ segmenter và character n-gram để chịu lỗi gõ/OOV; đánh giá word-only, char-only và kết hợp bằng macro-F1/PR-AUC cùng phân tích lỗi theo thuật ngữ.
5. Vectorizer đã học vocabulary và IDF từ cả test, làm rò rỉ thông tin phân phối. Chia trước, fit vectorizer trên train, transform validation/test. Đặt vectorizer trong Pipeline để mỗi fold chỉ fit trên phần train của fold.

## 18. Checklist trước khi đưa văn bản tiếng Việt vào mô hình

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Unicode | Có chuẩn hóa NFC nhất quán không? |
| Dấu | Có giữ dấu tiếng Việt và tránh gộp từ khác nghĩa không? |
| Chữ hoa | Có cần giữ thông tin tên riêng/mã định danh không? |
| Khoảng trắng | Có chuẩn hóa NBSP, zero-width space và whitespace không? |
| Dấu câu | Có giữ dấu câu/emoji khi bài toán cần không? |
| HTML và URL | Có parser và quy tắc placeholder phù hợp không? |
| Tách từ | Đã phân biệt âm tiết với từ và đánh giá segmenter trên miền chưa? |
| Thuật ngữ | Có xử lý tên riêng, viết tắt và OOV không? |
| Stopwords | Có giữ từ phủ định và các từ mang ý nghĩa theo tác vụ không? |
| N-gram | Đã so sánh word, character và kết hợp chưa? |
| Leakage | Vocabulary/IDF và lựa chọn tiền xử lý chỉ fit trên train/fold chưa? |
| Triển khai | Phiên bản segmenter, từ điển và quy tắc chuẩn hóa có được cố định không? |
| Đánh giá | Có metric phù hợp, test theo group/thời gian và phân tích lỗi không? |

**Ghi nhớ:** Chuẩn hóa văn bản tiếng Việt cần thống nhất **Unicode, khoảng trắng và quy tắc biểu diễn**, nhưng phải giữ dấu và các tín hiệu có ý nghĩa. Tách theo khoảng trắng chỉ tạo token âm tiết; word segmentation có thể khôi phục một số từ nhiều âm tiết nhưng phụ thuộc công cụ và miền dữ liệu. Hãy so sánh token âm tiết, token từ và character n-gram trên cùng quy trình đánh giá; fit vocabulary/IDF trong train, giữ phiên bản tiền xử lý nhất quán và chỉ loại thông tin khi có lý do rõ ràng.
