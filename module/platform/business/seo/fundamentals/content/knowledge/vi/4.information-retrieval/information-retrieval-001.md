# Minh họa cách tách từ và lập chỉ mục đảo trên một tập tài liệu tiếng Việt

Khi công cụ tìm kiếm nhận một truy vấn, hệ thống cần xác định những tài liệu nào có khả năng trả lời truy vấn đó. Nếu phải đọc lại toàn bộ nội dung của mọi trang cho mỗi lần tìm kiếm, việc truy xuất sẽ tốn nhiều thời gian. Một cách tổ chức dữ liệu phổ biến là **lập chỉ mục đảo** (inverted index): thay vì lưu tài liệu rồi tìm từ trong từng tài liệu, hệ thống lưu mỗi thuật ngữ và danh sách tài liệu có chứa thuật ngữ đó.

Để xây dựng chỉ mục có ích, hệ thống phải tách và chuẩn hóa văn bản thành các đơn vị có thể tìm kiếm. Với tiếng Việt, bước này cần chú ý rằng khoảng trắng thường ngăn cách âm tiết, trong khi một từ có thể gồm nhiều âm tiết. Bài học này minh họa cách tách từ, lập danh sách posting và dùng chỉ mục để tìm tài liệu trên một tập văn bản nhỏ.

## 1. Từ văn bản đến đơn vị tìm kiếm

Trong tiếng Việt, khoảng trắng thường xuất hiện giữa các âm tiết. Một cụm như “công cụ tìm kiếm” có ba âm tiết cách nhau bằng dấu cách, nhưng về nghĩa có thể được phân tích thành hai đơn vị từ vựng: “công cụ” và “tìm kiếm”. Tương tự, “người dùng”, “nhu cầu”, “nội dung” và “từ khóa” thường được xem là các từ nhiều âm tiết.

Vì vậy, tách văn bản tại mọi dấu cách chưa chắc tạo ra các từ phù hợp cho truy xuất thông tin. Nếu chỉ tách theo khoảng trắng, truy vấn “tìm kiếm” có thể trở thành hai token `tìm` và `kiếm`, trong khi nội dung được lập chỉ mục theo một đơn vị `tìm_kiếm`. Sự khác biệt này làm giảm khả năng khớp truy vấn và tài liệu.

Một hệ thống xử lý văn bản tiếng Việt thường cần thực hiện các bước sau:

1. **Chuẩn hóa văn bản:** thống nhất dạng Unicode, chữ hoa/chữ thường và một số cách biểu diễn tương đương.
2. **Tách câu và token:** nhận diện ranh giới câu, dấu câu, số, từ viết tắt và các đơn vị từ vựng.
3. **Phân đoạn từ tiếng Việt:** xác định nhóm âm tiết tạo thành một từ, chẳng hạn `công_cụ`, `tìm_kiếm` hoặc `người_dùng`.
4. **Xử lý từ dừng và biến thể:** quyết định có loại bỏ những từ rất phổ biến hay giữ lại; xử lý đồng nghĩa, lỗi chính tả hoặc biến thể truy vấn nếu cần.
5. **Tạo chỉ mục:** ghi nhận tài liệu chứa token nào, tần suất xuất hiện và vị trí của token.

Các bước trên là một pipeline khái quát. Thứ tự và cách triển khai thực tế phụ thuộc bộ phân tích ngôn ngữ, loại nội dung và mục tiêu tìm kiếm.

### Vì sao cần phân đoạn từ tiếng Việt?

Hãy xem hai câu:

```text
Tài liệu A: Công cụ tìm kiếm thu thập dữ liệu.
Tài liệu B: Người dùng tìm kiếm thông tin hữu ích.
```

Nếu chỉ tách theo dấu cách, ta thu được:

```text
A: Công | cụ | tìm | kiếm | thu | thập | dữ | liệu
B: Người | dùng | tìm | kiếm | thông | tin | hữu | ích
```

Kết quả này chia các cụm từ nhiều âm tiết thành những mảnh riêng. Một bộ phân đoạn từ có từ điển hoặc mô hình ngôn ngữ có thể tạo ra biểu diễn phù hợp hơn:

```text
A: công_cụ | tìm_kiếm | thu_thập | dữ_liệu
B: người_dùng | tìm_kiếm | thông_tin | hữu_ích
```

Dấu gạch dưới trong ví dụ chỉ là quy ước trình bày để thể hiện một token gồm nhiều âm tiết. Một hệ thống khác có thể lưu token dưới dạng chuỗi có dấu cách, mã nội bộ hoặc cấu trúc riêng.

Phân đoạn từ không phải lúc nào cũng có một đáp án duy nhất. Cùng một chuỗi âm tiết có thể được phân tích khác nhau tùy ngữ cảnh. Tên riêng, tên sản phẩm, thuật ngữ mới, từ viết tắt và từ mượn cũng gây khó khăn cho bộ phân đoạn. Vì vậy, dữ liệu từ điển và mô hình cần phù hợp với lĩnh vực của website, đồng thời được kiểm tra bằng truy vấn và tài liệu thực tế.

## 2. Chuẩn hóa văn bản trước khi lập chỉ mục

Hai văn bản có thể mang cùng nội dung nhưng khác cách biểu diễn. Nếu không chuẩn hóa, chúng có thể được lưu thành các token khác nhau và làm phân tán kết quả tìm kiếm.

### Chuẩn hóa Unicode

Một ký tự tiếng Việt có dấu có thể được biểu diễn bằng một mã dựng sẵn hoặc bằng chữ cái cơ sở kết hợp với dấu phụ. Hai dạng có thể hiển thị giống nhau nhưng chuỗi mã khác nhau. Chuẩn hóa Unicode về NFC giúp đưa các dạng tương đương về một biểu diễn thống nhất trước khi tạo token.

Ví dụ, khi lập chỉ mục nội dung chứa chữ “ế”, hệ thống nên bảo đảm văn bản được chuẩn hóa nhất quán trước khi so sánh, lưu trữ hoặc mã hóa token. Việc chuẩn hóa này giúp giảm khác biệt kỹ thuật; nó không đồng nghĩa với việc bỏ dấu tiếng Việt.

### Chữ hoa và chữ thường

Với tìm kiếm thông thường, `SEO`, `Seo` và `seo` thường nên được chuẩn hóa về cùng một dạng, chẳng hạn chữ thường. Tuy nhiên, tên sản phẩm, mã hàng hoặc chuỗi định danh có thể phân biệt hoa thường theo quy tắc riêng. Hệ thống cần xác định chính sách theo loại dữ liệu thay vì chuyển mọi chuỗi một cách máy móc.

### Giữ dấu hay bỏ dấu tiếng Việt?

Thông thường, nên giữ dấu trong trường tìm kiếm chính để phân biệt các từ có nghĩa khác nhau. Ví dụ, `ma`, `má`, `mà`, `mả`, `mã` và `mạ` không phải một từ. Nếu bỏ dấu toàn bộ, hệ thống có thể trả về nhiều kết quả không liên quan.

Một số website có thể xây dựng thêm trường tìm kiếm không dấu để hỗ trợ người dùng gõ không dấu. Khi đó, trường không dấu nên được xem là một tín hiệu mở rộng, có trọng số hoặc quy tắc riêng; không nên thay thế hoàn toàn nội dung có dấu. Cần kiểm tra các trường hợp đồng âm sau khi bỏ dấu để tránh tăng quá nhiều kết quả nhiễu.

### Dấu câu, số và từ dừng

Dấu câu thường được loại khỏi token từ vựng, nhưng ranh giới câu và vị trí từ có thể cần được giữ lại. Số, dấu gạch nối, ký hiệu tiền tệ và mã sản phẩm cần được xử lý theo ngữ cảnh. Chẳng hạn, `iPhone 15 Pro`, `Wi-Fi 6` hoặc `SEO 2026` có thông tin quan trọng; xóa tất cả chữ số hoặc dấu nối sẽ làm mất một phần ý nghĩa.

Từ dừng (stop words) là những từ xuất hiện rất thường xuyên, đôi khi ít giúp phân biệt tài liệu, ví dụ “và”, “là”, “của”. Một số hệ thống loại bỏ một phần từ dừng để giảm kích thước chỉ mục; hệ thống khác giữ lại để hỗ trợ truy vấn chính xác và tìm cụm từ. Không nên xóa từ dừng theo một danh sách cứng mà không xét ngữ cảnh. Nếu loại bỏ từ dừng, cần giữ thông tin vị trí hoặc khoảng cách thích hợp để xử lý truy vấn cụm từ.

Tiếng Việt cũng không thể áp dụng trực tiếp mọi kỹ thuật stemming được thiết kế cho tiếng Anh. Hệ thống nên ưu tiên phân đoạn từ và chuẩn hóa phù hợp ngôn ngữ; việc mở rộng từ đồng nghĩa, biến thể và lỗi gõ nên có quy tắc riêng.

## 3. Tập tài liệu minh họa

Giả sử một website có ba tài liệu ngắn về SEO và tìm kiếm. Ta gán cho mỗi tài liệu một mã định danh ổn định (document ID):

| Mã tài liệu | Nội dung |
|---|---|
| D1 | SEO giúp website tiếp cận nhu cầu tìm kiếm. Nội dung hữu ích trả lời câu hỏi của người dùng. |
| D2 | Công cụ tìm kiếm thu thập dữ liệu và lập chỉ mục trang web. |
| D3 | Nghiên cứu từ khóa giúp doanh nghiệp hiểu nhu cầu khách hàng và tối ưu nội dung SEO. |

Để minh họa, giả sử bộ phân đoạn nhận diện các cụm từ nhiều âm tiết sau:

`tiếp cận`, `nhu cầu`, `tìm kiếm`, `nội dung`, `hữu ích`, `trả lời`, `câu hỏi`, `người dùng`, `công cụ`, `thu thập`, `dữ liệu`, `chỉ mục`, `trang web`, `nghiên cứu`, `từ khóa`, `doanh nghiệp`, `khách hàng`, `tối ưu`.

Đây là từ điển nhỏ được chọn trước để minh họa. Bộ phân đoạn sản xuất cần có từ điển rộng hơn hoặc mô hình phù hợp, và có thể cho kết quả khác tùy ngữ cảnh.

Sau chuẩn hóa và phân đoạn, ba tài liệu có thể được biểu diễn như sau:

| Tài liệu | Chuỗi token theo thứ tự |
|---|---|
| D1 | `seo`, `giúp`, `website`, `tiếp_cận`, `nhu_cầu`, `tìm_kiếm`, `nội_dung`, `hữu_ích`, `trả_lời`, `câu_hỏi`, `của`, `người_dùng` |
| D2 | `công_cụ`, `tìm_kiếm`, `thu_thập`, `dữ_liệu`, `và`, `lập`, `chỉ_mục`, `trang_web` |
| D3 | `nghiên_cứu`, `từ_khóa`, `giúp`, `doanh_nghiệp`, `hiểu`, `khách_hàng`, `nhu_cầu`, `và`, `tối_ưu`, `nội_dung`, `seo` |

Vị trí token được đánh số từ 1 trong từng tài liệu. Ở bước minh họa này, ta giữ lại cả các từ phổ biến như `và`, `của` để việc trình bày vị trí và truy vấn cụm từ dễ theo dõi.

## 4. Lập chỉ mục đảo là gì?

Chỉ mục thuận (forward index) mô tả các token có trong từng tài liệu. Ví dụ:

```text
D1 -> seo, giúp, website, tiếp_cận, nhu_cầu, tìm_kiếm, ...
D2 -> công_cụ, tìm_kiếm, thu_thập, dữ_liệu, và, lập, ...
D3 -> nghiên_cứu, từ_khóa, giúp, doanh_nghiệp, hiểu, ...
```

Chỉ mục đảo đổi hướng tra cứu: mỗi token trỏ đến danh sách tài liệu chứa token đó. Danh sách này gọi là **posting list**; mỗi phần tử là một **posting**. Một posting cơ bản chứa document ID. Trong hệ thống thực tế, posting thường có thêm tần suất xuất hiện (term frequency, TF), vị trí token, trường xuất hiện như title hoặc body, và các thông tin phục vụ xếp hạng.

Ví dụ rút gọn:

```text
seo       -> D1, D3
nhu_cầu   -> D1, D3
tìm_kiếm  -> D1, D2
nội_dung  -> D1, D3
công_cụ   -> D2
```

Khi người dùng tìm `tìm kiếm`, hệ thống tra token `tìm_kiếm` trong từ điển chỉ mục và lấy ngay D1, D2 làm tập tài liệu ứng viên. Hệ thống không cần quét từng câu trong toàn bộ tập tài liệu để xác định tài liệu nào có token đó.

### Cấu trúc đầy đủ hơn của một posting

Với mỗi token, posting list có thể chứa các bản ghi dạng:

```text
term: tìm_kiếm
postings:
  - doc_id: D1
    tf: 1
    positions: [6]
  - doc_id: D2
    tf: 1
    positions: [2]
```

- `term`: token trong từ điển chỉ mục.
- `doc_id`: mã tài liệu chứa token.
- `tf`: số lần token xuất hiện trong tài liệu.
- `positions`: các vị trí token trong tài liệu.

Nếu token xuất hiện nhiều lần, `tf` lớn hơn 1 và `positions` có nhiều phần tử. Nếu chỉ lưu document ID, hệ thống có thể tìm tài liệu chứa từ nhưng khó xử lý truy vấn cụm từ hoặc xác định vị trí xuất hiện chính xác.

Một thống kê khác là **tần suất tài liệu** (document frequency, DF): số tài liệu khác nhau có chứa token. Trong tập ví dụ có ba tài liệu, `df(tìm_kiếm) = 2`, còn `df(công_cụ) = 1`. DF giúp ước lượng mức độ phổ biến của thuật ngữ trong toàn bộ tập tài liệu; các công thức IDF thường dùng DF cùng tổng số tài liệu, có thể kèm hệ số làm trơn để xử lý trường hợp đặc biệt.

## 5. Tạo chỉ mục đảo từ tập tài liệu minh họa

Ta duyệt từng tài liệu, phân đoạn thành token, rồi thêm posting cho từng lần xuất hiện. Bảng dưới đây dùng dạng `D1(tf=1, vị trí=[...])` để thể hiện document ID, tần suất và vị trí.

| Token | Posting list |
|---|---|
| `seo` | D1(tf=1, [1]); D3(tf=1, [11]) |
| `giúp` | D1(tf=1, [2]); D3(tf=1, [3]) |
| `website` | D1(tf=1, [3]) |
| `tiếp_cận` | D1(tf=1, [4]) |
| `nhu_cầu` | D1(tf=1, [5]); D3(tf=1, [7]) |
| `tìm_kiếm` | D1(tf=1, [6]); D2(tf=1, [2]) |
| `nội_dung` | D1(tf=1, [7]); D3(tf=1, [10]) |
| `hữu_ích` | D1(tf=1, [8]) |
| `trả_lời` | D1(tf=1, [9]) |
| `câu_hỏi` | D1(tf=1, [10]) |
| `của` | D1(tf=1, [11]) |
| `người_dùng` | D1(tf=1, [12]) |
| `công_cụ` | D2(tf=1, [1]) |
| `thu_thập` | D2(tf=1, [3]) |
| `dữ_liệu` | D2(tf=1, [4]) |
| `và` | D2(tf=1, [5]); D3(tf=1, [8]) |
| `lập` | D2(tf=1, [6]) |
| `chỉ_mục` | D2(tf=1, [7]) |
| `trang_web` | D2(tf=1, [8]) |
| `nghiên_cứu` | D3(tf=1, [1]) |
| `từ_khóa` | D3(tf=1, [2]) |
| `doanh_nghiệp` | D3(tf=1, [4]) |
| `hiểu` | D3(tf=1, [5]) |
| `khách_hàng` | D3(tf=1, [6]) |
| `tối_ưu` | D3(tf=1, [9]) |

Từ điển chỉ mục chứa 25 token phân biệt trong ví dụ. Mỗi posting list được sắp theo mã tài liệu để thuận tiện cho thao tác giao, hợp và duyệt danh sách. Trong hệ thống lớn, danh sách posting thường được nén để giảm dung lượng lưu trữ và tăng tốc độ đọc.

### Quy trình xây dựng chỉ mục

```mermaid
flowchart TD
    A[Thu thập tài liệu] --> B[Trích xuất nội dung và trường dữ liệu]
    B --> C[Chuẩn hóa Unicode và văn bản]
    C --> D[Phân đoạn từ tiếng Việt]
    D --> E[Token và vị trí trong tài liệu]
    E --> F[Gom posting theo token]
    F --> G[Từ điển token và posting lists]
    G --> H[Phục vụ truy vấn và xếp hạng]
```

Trong một website, tài liệu có thể là trang sản phẩm, bài hướng dẫn, danh mục, trang dịch vụ hoặc tài liệu hỗ trợ. Khi trích xuất nội dung, nên giữ các trường riêng như `title`, heading, body, anchor text và metadata. Việc token xuất hiện trong tiêu đề có thể có ý nghĩa khác với việc chỉ xuất hiện một lần trong phần nội dung dài; thông tin trường giúp hệ thống đánh giá mức độ phù hợp tốt hơn.

## 6. Mã Python minh họa cách phân đoạn và tạo posting list

Đoạn mã sau dùng từ điển cụm từ nhỏ để minh họa cách ghép các âm tiết thành token. Đây không phải bộ phân đoạn tiếng Việt dùng cho môi trường sản xuất: nó không giải quyết nhập nhằng ngữ cảnh, tên riêng, từ mới hoặc mọi trường hợp ngôn ngữ.

```python
import re
import unicodedata
from collections import defaultdict

documents = {
    "D1": "SEO giúp website tiếp cận nhu cầu tìm kiếm. "
          "Nội dung hữu ích trả lời câu hỏi của người dùng.",
    "D2": "Công cụ tìm kiếm thu thập dữ liệu và lập chỉ mục trang web.",
    "D3": "Nghiên cứu từ khóa giúp doanh nghiệp hiểu nhu cầu khách hàng "
          "và tối ưu nội dung SEO.",
}

# Từ điển minh họa: mỗi phần tử là một từ gồm nhiều âm tiết.
multi_syllable_words = {
    ("tiếp", "cận"), ("nhu", "cầu"), ("tìm", "kiếm"),
    ("nội", "dung"), ("hữu", "ích"), ("trả", "lời"),
    ("câu", "hỏi"), ("người", "dùng"), ("công", "cụ"),
    ("thu", "thập"), ("dữ", "liệu"), ("chỉ", "mục"),
    ("trang", "web"), ("nghiên", "cứu"), ("từ", "khóa"),
    ("doanh", "nghiệp"), ("khách", "hàng"), ("tối", "ưu"),
}
phrases = sorted(multi_syllable_words, key=len, reverse=True)

def segment_vietnamese(text):
    # Chuẩn hóa NFC, chuyển chữ thường và lấy các âm tiết dạng chữ.
    normalized = unicodedata.normalize("NFC", text).lower()
    syllables = re.findall(r"[^\W\d_]+", normalized, flags=re.UNICODE)

    tokens = []
    i = 0
    while i < len(syllables):
        match = None
        for phrase in phrases:
            candidate = tuple(syllables[i:i + len(phrase)])
            if candidate == phrase:
                match = phrase
                break

        if match:
            tokens.append("_".join(match))
            i += len(match)
        else:
            tokens.append(syllables[i])
            i += 1

    return tokens

# term -> doc_id -> danh sách vị trí xuất hiện (đánh số từ 1)
inverted_index = defaultdict(lambda: defaultdict(list))

for doc_id, content in documents.items():
    tokens = segment_vietnamese(content)
    print(f"{doc_id}: {' | '.join(tokens)}")

    for position, token in enumerate(tokens, start=1):
        inverted_index[token][doc_id].append(position)

# In posting list, bao gồm TF và vị trí.
for term in sorted(inverted_index):
    postings = []
    for doc_id in sorted(inverted_index[term]):
        positions = inverted_index[term][doc_id]
        postings.append({
            "doc_id": doc_id,
            "tf": len(positions),
            "positions": positions,
        })
    print(term, postings)
```

Đầu ra token của ba tài liệu tương ứng với bảng ở phần 3. Cấu trúc `inverted_index` là một từ điển lồng nhau: khóa ngoài là token; khóa bên trong là mã tài liệu; giá trị là danh sách vị trí. Từ danh sách vị trí có thể tính TF bằng độ dài danh sách.

Đoạn mã cố ý giữ cả `và` và `của`. Nếu áp dụng danh sách từ dừng, cần quyết định rõ cách giữ khoảng cách vị trí. Ví dụ, nếu loại một token nằm giữa hai từ của cụm truy vấn, chỉ số vị trí ban đầu giúp hệ thống nhận biết hai token còn lại vốn không đứng cạnh nhau.

## 7. Dùng chỉ mục đảo để xử lý truy vấn

Khi người dùng gửi truy vấn, hệ thống áp dụng quy trình phân tích tương tự lúc lập chỉ mục: chuẩn hóa Unicode, chuyển chữ thường theo chính sách, phân đoạn từ và tra token trong từ điển chỉ mục. Sau đó hệ thống kết hợp posting list để tìm tài liệu ứng viên.

### Truy vấn một token

Với truy vấn `tìm kiếm`, bộ phân đoạn tạo token `tìm_kiếm`. Posting list của token này là:

```text
tìm_kiếm -> D1, D2
```

Vì vậy D1 và D2 là hai tài liệu chứa thuật ngữ này. D3 không có token `tìm_kiếm` trong biểu diễn minh họa.

### Truy vấn nhiều token với phép AND

Với truy vấn `SEO nội dung`, bộ phân đoạn tạo hai token `seo` và `nội_dung`:

```text
seo       -> {D1, D3}
nội_dung  -> {D1, D3}
```

Nếu yêu cầu tài liệu phải chứa cả hai token (phép AND), giao hai tập tài liệu là:

```text
{D1, D3} ∩ {D1, D3} = {D1, D3}
```

Cả D1 và D3 đều là ứng viên. Nếu truy vấn dùng phép OR, hệ thống lấy hợp các tập tài liệu; cách kết hợp phụ thuộc ngữ nghĩa truy vấn và thiết kế sản phẩm tìm kiếm.

### Truy vấn cụm từ và thông tin vị trí

Với truy vấn cụm từ `nhu cầu tìm kiếm`, bộ phân đoạn tạo `nhu_cầu` và `tìm_kiếm`. Chỉ dùng phép AND sẽ tìm được tài liệu chứa cả hai token, nhưng chưa chứng minh chúng đứng cạnh nhau.

Posting list:

```text
nhu_cầu  -> D1 [5], D3 [7]
tìm_kiếm -> D1 [6], D2 [2]
```

Để khớp cụm từ theo thứ tự, hệ thống kiểm tra xem vị trí của `tìm_kiếm` có bằng vị trí của `nhu_cầu` cộng 1 hay không:

- D1: `nhu_cầu` ở vị trí 5, `tìm_kiếm` ở vị trí 6. Hai token liền nhau nên khớp cụm từ.
- D2: có `tìm_kiếm` nhưng không có `nhu_cầu`, nên không khớp.
- D3: có `nhu_cầu` nhưng không có `tìm_kiếm`, nên không khớp.

Kết quả truy vấn cụm từ là D1. Ví dụ này cho thấy vị trí token trong posting list có ích cho tìm kiếm cụm từ, truy vấn gần nhau và một số phép tính mức độ phù hợp.

## 8. Từ truy xuất ứng viên đến xếp hạng kết quả

Chỉ mục đảo giúp tìm nhanh tập tài liệu có chứa các token của truy vấn. Tuy nhiên, tìm được tài liệu ứng viên chưa đồng nghĩa đã xác định thứ tự kết quả cuối cùng. Hệ thống thường cần thêm bước đánh giá mức độ phù hợp.

Các tín hiệu có thể được sử dụng trong một hệ thống truy xuất và xếp hạng gồm:

- **Mức khớp thuật ngữ:** tài liệu có chứa những token nào trong truy vấn.
- **Tần suất thuật ngữ (TF):** thuật ngữ xuất hiện bao nhiêu lần trong tài liệu; số lần xuất hiện cần được đánh giá trong ngữ cảnh và độ dài tài liệu.
- **Tần suất tài liệu nghịch đảo (IDF):** thuật ngữ xuất hiện ở ít tài liệu thường có khả năng phân biệt cao hơn thuật ngữ xuất hiện ở hầu hết tài liệu.
- **Vị trí và trường nội dung:** thuật ngữ xuất hiện trong tiêu đề, heading, đoạn mở đầu hay phần nội dung; vị trí và trường có thể mang trọng số khác nhau.
- **Mức phù hợp ngữ nghĩa:** tài liệu có thể trả lời ý định của truy vấn dù không lặp nguyên văn tất cả từ trong truy vấn.
- **Chất lượng và trải nghiệm:** nội dung hữu ích, độ tin cậy, khả năng truy cập và trải nghiệm trang có thể được xem xét trong hệ thống tìm kiếm phù hợp.

Các thuật toán như TF-IDF hoặc BM25 là ví dụ về phương pháp chấm điểm dựa trên thống kê thuật ngữ. Hệ thống hiện đại có thể kết hợp thêm tín hiệu ngữ nghĩa và nhiều yếu tố khác. Không nên hiểu rằng chỉ mục đảo tự quyết định thứ hạng, hoặc một công thức đơn lẻ mô tả đầy đủ cách một công cụ tìm kiếm thương mại xếp hạng.

Trong bối cảnh SEO, nội dung cần được tổ chức sao cho công cụ tìm kiếm có thể khám phá, hiểu và liên kết với nhu cầu truy vấn. Việc lặp từ khóa nhiều lần không thay thế được phân đoạn đúng, cấu trúc nội dung rõ ràng và câu trả lời hữu ích.

## 9. Những quyết định thiết kế ảnh hưởng đến chất lượng chỉ mục tiếng Việt

### Giữ vị trí và trường dữ liệu

Nếu website chỉ lập chỉ mục nội dung thân bài, hệ thống có thể bỏ lỡ tín hiệu từ tiêu đề, heading, văn bản neo hoặc thông tin sản phẩm. Nên cân nhắc lưu trường riêng và vị trí trong từng trường để có thể truy vấn cụ thể và xếp hạng phù hợp.

### Đồng bộ bộ phân đoạn khi lập chỉ mục và tìm kiếm

Nếu tài liệu được phân đoạn thành `tìm_kiếm` nhưng truy vấn chỉ tách thành `tìm` và `kiếm`, hai phía có thể không khớp. Bộ phân tích truy vấn và bộ phân tích tài liệu cần dùng cùng chính sách chuẩn hóa, từ điển và phiên bản mô hình; khi thay đổi bộ phân đoạn, có thể cần xây dựng lại chỉ mục hoặc duy trì phiên bản tương thích trong thời gian chuyển đổi.

### Cập nhật chỉ mục khi nội dung thay đổi

Website liên tục thêm, sửa, xóa và chuyển hướng URL. Khi một tài liệu thay đổi, hệ thống cần cập nhật posting tương ứng, loại bỏ posting cũ và giữ mapping giữa document ID với URL hiện tại. Nếu không, chỉ mục có thể trả về trang đã xóa, nội dung cũ hoặc URL không còn hợp lệ.

### Kiểm soát nội dung trùng lặp và biến thể URL

Một nội dung có thể được truy cập qua nhiều URL do tham số, bộ lọc, phiên bản có dấu/không dấu hoặc quy tắc slash cuối. Cần xác định URL chuẩn, xử lý canonical và chuyển hướng phù hợp trước hoặc trong quá trình lập chỉ mục để tránh tạo nhiều bản ghi gần như giống nhau. Các trang thực sự khác nội dung vẫn cần được phân biệt.

### Đánh giá bằng truy vấn thực tế

Hãy xây dựng tập truy vấn đại diện gồm truy vấn có dấu, không dấu, từ nhiều âm tiết, tên riêng, mã sản phẩm, lỗi gõ phổ biến và truy vấn cụm từ. Đo tỷ lệ tìm được tài liệu phù hợp, tỷ lệ kết quả nhiễu và khả năng tìm thấy nội dung quan trọng. Với SEO, có thể đối chiếu truy vấn và trang đích từ dữ liệu hiệu suất tìm kiếm để phát hiện trường hợp người dùng tìm một khái niệm nhưng website không có trang đáp ứng phù hợp.

## 10. Lỗi thường gặp khi phân đoạn và lập chỉ mục

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Tách mọi âm tiết theo dấu cách | Cụm nhiều âm tiết bị chia nhỏ; truy vấn và tài liệu có thể không khớp | Dùng bộ phân đoạn từ tiếng Việt có từ điển hoặc mô hình phù hợp |
| Bộ phân đoạn tài liệu và truy vấn khác nhau | Cùng một cụm tạo token khác nhau ở hai phía | Đồng bộ phiên bản và cấu hình analyzer |
| Không chuẩn hóa Unicode | Văn bản nhìn giống nhau có thể tạo token khác nhau | Chuẩn hóa NFC nhất quán trước khi phân đoạn |
| Bỏ toàn bộ dấu tiếng Việt | Nhiều từ khác nghĩa bị gộp thành một token, tăng kết quả nhiễu | Giữ trường có dấu; chỉ bổ sung tìm kiếm không dấu có kiểm soát |
| Loại bỏ từ dừng mà không giữ vị trí | Khó xử lý truy vấn cụm từ và khoảng cách | Lưu vị trí gốc hoặc khoảng cách token phù hợp |
| Xóa mọi số và ký hiệu | Mất thông tin mã hàng, phiên bản, tên sản phẩm | Phân tích theo ngữ cảnh và giữ các mẫu định danh quan trọng |
| Không cập nhật posting khi tài liệu đổi | Kết quả tìm kiếm chứa dữ liệu cũ hoặc URL lỗi | Cập nhật, xóa và đồng bộ chỉ mục theo vòng đời tài liệu |
| Chỉ dùng TF mà bỏ qua độ dài tài liệu và ngữ cảnh | Tài liệu dài có thể được ưu tiên quá mức chỉ vì lặp từ | Kết hợp chuẩn hóa độ dài, IDF và các tín hiệu phù hợp |

## 11. Checklist kiểm tra một chỉ mục đảo tiếng Việt

- [ ] Mỗi tài liệu có document ID ổn định và mapping đến URL hiện hành.
- [ ] Nội dung được trích xuất đúng; title, heading và body được lưu phù hợp.
- [ ] Văn bản được chuẩn hóa Unicode nhất quán, thường là NFC.
- [ ] Chính sách chữ hoa/chữ thường và giữ dấu tiếng Việt được xác định rõ.
- [ ] Bộ phân đoạn nhận diện các từ nhiều âm tiết và thuật ngữ theo lĩnh vực.
- [ ] Bộ phân tích truy vấn dùng cùng chính sách với bộ phân tích tài liệu.
- [ ] Từ dừng, số, dấu câu và mã sản phẩm được xử lý theo ngữ cảnh.
- [ ] Posting list được sắp xếp và có thông tin TF; vị trí được giữ nếu cần truy vấn cụm từ.
- [ ] Chỉ mục được cập nhật khi tài liệu thêm, sửa, xóa hoặc đổi URL.
- [ ] Tập truy vấn kiểm thử bao gồm truy vấn có dấu, không dấu, cụm từ và tên riêng.
- [ ] Kết quả được đánh giá về độ phù hợp, độ bao phủ và mức nhiễu.

## Kết luận

Tách từ là bước biến văn bản thành những đơn vị có thể so khớp; với tiếng Việt, bước này cần nhận biết từ nhiều âm tiết thay vì chỉ chia theo khoảng trắng. Sau khi chuẩn hóa Unicode và phân đoạn nhất quán, hệ thống gom các token theo tài liệu để tạo chỉ mục đảo gồm từ điển và posting list. Thông tin document ID, tần suất và vị trí giúp truy xuất tài liệu nhanh, xử lý truy vấn AND và tìm cụm từ. Chất lượng chỉ mục phụ thuộc vào bộ phân đoạn, chuẩn hóa, dữ liệu trường, cập nhật nội dung và kiểm thử bằng truy vấn thực tế; chỉ mục đảo cung cấp tập ứng viên, còn việc xếp hạng cần các bước đánh giá phù hợp tiếp theo.
