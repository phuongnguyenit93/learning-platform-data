# Độ dài và truy cập ký tự phụ thuộc vào cách mã hóa

Một chuỗi hiển thị là **“Việt 🇻🇳”** có bao nhiêu ký tự? Câu trả lời phụ thuộc vào việc “ký tự” đang có nghĩa là **byte**, **đơn vị mã hóa**, **điểm mã Unicode** hay **cụm ký tự hiển thị**. Nếu đếm nhầm, ta có thể cắt hỏng chữ, đặt con trỏ nhập liệu sai vị trí, giới hạn độ dài không đúng hoặc đánh giá sai độ phức tạp của thuật toán.

Bài học thuộc chương **Chuỗi và dãy bit** trong học phần cấu trúc dữ liệu. Khi xây dựng mảng, bảng băm, cây từ điển (*trie*), bộ đệm văn bản và các cấu trúc lưu khóa chuỗi, ta phải biết **dữ liệu được biểu diễn thế nào trong bộ nhớ** trước khi khẳng định truy cập phần tử thứ `i` mất O(1) hay O(n).

Sau bài học, bạn có thể:

- Phân biệt **byte**, **code unit**, **Unicode code point** và **grapheme cluster**.
- Giải thích cách UTF-8, UTF-16 và UTF-32 ảnh hưởng độ dài lưu trữ, đếm và truy cập ký tự.
- Phân tích chi phí của `len`, chỉ số, lát cắt, mã hóa/giải mã và chuyển đổi sang mảng chỉ mục.
- Tránh cắt chuỗi ở giữa một ký tự được mã hóa nhiều byte/đơn vị.
- Nhận biết rủi ro khi so sánh, tìm kiếm, băm, phân trang hoặc giới hạn độ dài văn bản Unicode.
- Phân biệt dãy **bit logic** với biểu diễn văn bản gồm các ký tự `0`, `1`.

## 1. Bốn mức “độ dài” của cùng một chuỗi

Để hiểu chuỗi, trước tiên cần xác định đơn vị được đếm.

| Mức | Đơn vị là gì? | Câu hỏi được trả lời |
|---|---|---|
| **Byte** | Một nhóm 8 bit | Dữ liệu chiếm bao nhiêu byte sau khi mã hóa? |
| **Code unit (đơn vị mã hóa)** | Một đơn vị của định dạng mã hóa: 8 bit ở UTF-8, 16 bit ở UTF-16, 32 bit ở UTF-32 | Bộ đệm mã hóa chứa bao nhiêu đơn vị? |
| **Code point (điểm mã)** | Một giá trị Unicode như U+0061, U+00E9, U+1F600 | Chuỗi có bao nhiêu điểm mã Unicode? |
| **Extended grapheme cluster (cụm ký tự)** | Một nhóm điểm mã thường được người dùng cảm nhận như một ký tự | Vị trí chỉnh sửa/hiển thị có bao nhiêu đơn vị ký tự theo quy tắc phân đoạn? |

Không phải lúc nào **một code point** cũng tương ứng với **một chữ người dùng thấy**. Chẳng hạn, chữ **é** có thể được biểu diễn dưới dạng một điểm mã U+00E9 hoặc dưới dạng hai điểm mã: U+0065 (e) cộng U+0301 (dấu sắc kết hợp). Hai cách có thể cho hình hiển thị rất giống nhau nhưng khác số code point và số byte.

Tương tự, biểu tượng **😀** là một điểm mã U+1F600, nhưng cần **4 byte UTF-8** hoặc **2 code unit UTF-16**. Biểu tượng cờ **🇻🇳** tạo từ **2 điểm mã regional indicator** và thường được hiển thị thành **1 cụm ký tự** theo quy tắc phân đoạn grapheme.

### Bảng đếm cụ thể

Đây là kết quả khi xem chuỗi dưới dạng Unicode hợp lệ, UTF-8, UTF-16 và phân đoạn grapheme thông dụng:

| Chuỗi hiển thị | Biểu diễn điểm mã | Byte UTF-8 | Code unit UTF-16 | Code point | Grapheme cluster |
|---|---|---:|---:|---:|---:|
| `A` | U+0041 | 1 | 1 | 1 | 1 |
| `é` (dựng sẵn, *precomposed*) | U+00E9 | 2 | 1 | 1 | 1 |
| `e\u0301` (e + dấu kết hợp) | U+0065 U+0301 | 3 | 2 | 2 | 1 |
| `😀` | U+1F600 | 4 | 2 | 1 | 1 |
| `🇻🇳` | U+1F1FB U+1F1F3 | 8 | 4 | 2 | 1 |
| `ắ` (dựng sẵn) | U+1EAF | 3 | 1 | 1 | 1 |
| `a\u0306\u0301` (a + dấu breve + dấu sắc) | U+0061 U+0306 U+0301 | 5 | 3 | 3 | 1 |

Trong bảng, biểu thức `e\u0301` và `a\u0306\u0301` sử dụng cú pháp *escape* để làm rõ các điểm mã. Khi giải thích thành chuỗi, các dấu kết hợp thường được vẽ lên ký tự trước đó. Số grapheme cluster được hiểu theo quy tắc Unicode chuẩn thường dùng; **kết quả hiển thị thực tế** còn có thể chịu ảnh hưởng của font, trình dựng chữ và môi trường.

**Điểm cần nhớ:** không tồn tại một con số “độ dài chuỗi” duy nhất đúng cho mọi nhu cầu. Độ dài dùng để lưu mạng, để tìm điểm mã, để đặt caret và để giới hạn số ô hiển thị có thể khác nhau.

## 2. Unicode là tập điểm mã; UTF là cách mã hóa

**Unicode** gán giá trị điểm mã cho ký tự và nhiều loại phần tử văn bản khác. **UTF-8, UTF-16, UTF-32** là các cách **biểu diễn điểm mã thành code unit** để lưu trong bộ nhớ hoặc truyền qua đường truyền. Một điểm mã Unicode không mặc nhiên bằng một byte.

| Cách mã hóa | Kích thước một code unit | Số code unit cho một điểm mã Unicode hợp lệ | Hệ quả về truy cập |
|---|---:|---:|---|
| **UTF-8** | 8 bit = 1 byte | 1–4 | Vị trí byte thứ `i` không nhất thiết là đầu điểm mã thứ `i`. |
| **UTF-16** | 16 bit = 2 byte | 1 hoặc 2 | Vị trí code unit thứ `i` có thể là một nửa của surrogate pair. |
| **UTF-32** | 32 bit = 4 byte | 1 | Có thể truy cập điểm mã thứ `i` trực tiếp trong mảng code unit cố định. |

**UTF-8** có tính tương thích ASCII: các ký tự ASCII U+0000 đến U+007F dùng đúng một byte có giá trị tương ứng. Các ký tự ngoài ASCII dùng nhiều byte hơn. Ví dụ:

```text
Chuỗi: "A😀"
Điểm mã:       U+0041           U+1F600
UTF-8 (hex):   41               F0 9F 98 80
               |                |-----------|
             1 byte               4 byte

Tổng: 2 code point, 5 byte UTF-8.
```

Trong UTF-8 hợp lệ, byte bắt đầu của một điểm mã được phân biệt với byte **tiếp diễn** (*continuation byte*). Nhờ đó, bộ giải mã có thể lần lượt xác định biên điểm mã. Nhưng nếu chỉ có chỉ số code point `i`, ta thường phải duyệt từ đầu hoặc dùng một **bảng chỉ mục phụ** để tìm vị trí byte tương ứng.

**UTF-16** dùng một code unit cho nhiều điểm mã thuộc BMP (*Basic Multilingual Plane*, không tính các giá trị surrogate). Những điểm mã ngoài BMP, ví dụ emoji 😀, dùng **surrogate pair** gồm hai code unit. Vì vậy, đếm code unit UTF-16 có thể lớn hơn đếm code point.

**UTF-32** dùng một code unit cho mỗi điểm mã, thuận tiện cho truy cập theo điểm mã nhưng thường tốn nhiều byte hơn cho văn bản chủ yếu gồm ASCII. Ngay cả UTF-32 cũng **không** biến truy cập grapheme thứ `i` thành O(1) nếu chưa có thông tin về ranh giới cụm ký tự.

### Sơ đồ các lớp biểu diễn

```mermaid
flowchart TD
    A["Văn bản được người dùng nhìn thấy"] --> B["Các grapheme cluster"]
    B --> C["Chuỗi điểm mã Unicode"]
    C --> D["UTF-8: 1–4 byte / điểm mã"]
    C --> E["UTF-16: 1–2 đơn vị 16 bit / điểm mã"]
    C --> F["UTF-32: 1 đơn vị 32 bit / điểm mã"]
```

Sơ đồ thể hiện các lớp khái niệm. Thực tế, phân đoạn grapheme được xác định từ **dãy điểm mã** đã giải mã, theo quy tắc Unicode; một grapheme có thể chứa nhiều điểm mã, kể cả dấu kết hợp và chuỗi emoji nối bằng ký tự ZWJ.

## 3. Độ dài trong Python và JavaScript không đo cùng một đơn vị

Hai ngôn ngữ có thể trả về các số khác nhau cho cùng văn bản vì API chuỗi dùng những đơn vị đếm khác nhau.

### Python: `len(str)` đếm code point

```python
samples = ["A", "é", "e\u0301", "😀", "🇻🇳", "ắ", "a\u0306\u0301"]

for s in samples:
    print(repr(s), len(s), len(s.encode("utf-8")))

assert len("é") == 1
assert len("e\u0301") == 2
assert len("😀") == 1
assert len("🇻🇳") == 2
assert len("😀".encode("utf-8")) == 4
assert len("🇻🇳".encode("utf-8")) == 8
```

Trong Python 3, `str` là chuỗi Unicode; `len(s)` cho số **code point**, không phải số byte và không phải số grapheme. Với các triển khai phổ biến như CPython, đối tượng `str` lưu độ dài và hỗ trợ truy cập theo code point bằng chỉ số trong O(1). Đây là đặc điểm của **biểu diễn chuỗi đã được runtime quản lý**, không có nghĩa có thể truy cập trực tiếp code point thứ `i` từ một **buffer UTF-8 thô** trong O(1).

`bytes` lại đếm byte:

```python
raw = "A😀".encode("utf-8")
assert raw == b"A\xf0\x9f\x98\x80"
assert len(raw) == 5
assert raw[1] == 0xF0          # Byte đầu của emoji, chưa phải "ký tự emoji".
```

### JavaScript: `String.length` đếm code unit UTF-16

```javascript
const s = "A😀";

console.log(s.length);            // 3 code unit UTF-16: A là 1, 😀 là 2.
console.log(s[0]);                 // "A"
console.log(s[1]);                 // Nửa đầu surrogate pair.
console.log(s.codePointAt(1));     // 0x1F600

console.log([...s].length);       // 2 code point (không phải 2 grapheme).
console.log("🇻🇳".length);          // 4 code unit UTF-16.
console.log([..."🇻🇳"].length);     // 2 code point.
```

Trong JavaScript, `s[i]` truy cập theo **code unit** chứ không phải code point; `codePointAt(i)` nhận **vị trí code unit** và có thể kết hợp surrogate pair bắt đầu ở đó. Duyệt `for...of` hoặc `[...s]` đi theo code point, nhưng vẫn có thể tách các **cụm grapheme** gồm nhiều code point.

**Hệ quả cho ứng dụng:** Nếu một backend Python giới hạn `len(name) <= 20` trong khi giao diện web kiểm tra `name.length <= 20`, hai bên có thể cho kết quả khác nhau khi có emoji hoặc ký tự ngoài BMP. Cần định nghĩa đơn vị giới hạn trong hợp đồng API và dùng phép đo tương ứng ở cả hai phía.

## 4. Muốn đếm “ký tự người dùng nhìn thấy” phải phân đoạn grapheme

Một **extended grapheme cluster** xấp xỉ một đơn vị chỉnh sửa văn bản thường thấy: một chữ kèm dấu kết hợp, một emoji kèm biến thể, hoặc một số chuỗi emoji tạo từ nhiều điểm mã. Quy tắc phân đoạn Unicode được mô tả trong **Unicode Standard Annex #29 (UAX #29)**.

Ví dụ:

- `"é"` dựng sẵn: 1 điểm mã, 1 grapheme.
- `"e\u0301"`: 2 điểm mã, thường 1 grapheme.
- `"🇻🇳"`: 2 điểm mã, thường 1 grapheme.
- `"👩‍💻"`: 3 điểm mã (người phụ nữ, ZWJ, máy tính), thường 1 grapheme.

Không thể đếm grapheme bằng cách **chỉ đếm ký tự không phải dấu kết hợp**: quy tắc còn phải xử lý ZWJ, regional indicator, dấu biến thể và nhiều tình huống khác.

Trong môi trường JavaScript hỗ trợ `Intl.Segmenter`:

```javascript
const text = "e\u0301🇻🇳👩‍💻";
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

const parts = [...segmenter.segment(text)].map(item => item.segment);

console.log(parts);          // ["é", "🇻🇳", "👩‍💻"] (hiển thị có thể khác font).
console.log(parts.length);   // 3 grapheme cluster.
console.log([...text].length); // 7 code point (2 + 2 + 3).
```

`Intl.Segmenter` cung cấp phân đoạn dựa trên dữ liệu Unicode của môi trường chạy. Số cụm có thể chịu ảnh hưởng của **phiên bản quy tắc Unicode**; đừng tự suy luận một grapheme luôn có đúng một ô rộng trên màn hình. Kích thước hiển thị phụ thuộc font, cách tạo chữ, ký tự độ rộng gấp đôi, xuống dòng và môi trường terminal.

Trong **thư viện chuẩn Python**, không có hàm `len_graphemes()` tích hợp tương đương `len()`. Ứng dụng cần grapheme thực sự nên dùng thư viện phân đoạn Unicode phù hợp, thay vì tự triển khai bằng vòng lặp đơn giản.

## 5. Truy cập ngẫu nhiên: O(1) hay O(n) tùy thứ được đánh chỉ số

Giả sử muốn lấy “ký tự thứ `i`”. Trước tiên phải hỏi `i` là **chỉ số byte**, **code unit**, **code point** hay **grapheme**.

| Dữ liệu / thao tác | Chi phí điển hình | Điều kiện |
|---|---|---|
| Đọc byte thứ `i` trong buffer byte liên tiếp | **O(1)** | `i` là chỉ số byte hợp lệ. |
| Đọc code unit thứ `i` trong buffer UTF-16 | **O(1)** | `i` là chỉ số của đơn vị 16 bit, không nhất thiết là ký tự hoàn chỉnh. |
| Đọc code point thứ `i` trong UTF-32 dạng mảng liên tiếp | **O(1)** | Mỗi code point nằm trong một ô kích thước cố định. |
| Tìm code point thứ `i` trong UTF-8 thô, không có chỉ mục | **O(B)** trường hợp xấu nhất | Phải quét biên mã từ đầu; `B` là số byte. |
| Tìm code point thứ `i` trong UTF-16 thô, không có chỉ mục | **O(U)** trường hợp xấu nhất | Phải tính cả surrogate pair; `U` là số code unit. |
| `s[i]` trên `str` của CPython | **O(1)** | Runtime đã quản lý chuỗi theo biểu diễn cho truy cập code point trực tiếp. |
| Lấy grapheme thứ `i` nếu chưa có ranh giới phân đoạn | Thường cần **O(P)** để quét từ đầu trong trường hợp xấu nhất | `P` là số code point; phải dùng quy tắc phân đoạn. |
| Lấy phần tử `i` từ mảng các grapheme đã tạo | **O(1)** để đọc ô | Bước phân đoạn và tạo mảng đã trả chi phí từ trước. |

Khi đã có **byte offset hợp lệ của đầu một điểm mã UTF-8**, giải mã **điểm mã tiếp theo** chỉ cần tối đa 4 byte, tức O(1) theo mô hình chuẩn. Điều tốn O(B) là tìm offset của **điểm mã thứ `i` từ đầu** khi không lưu thông tin vị trí trung gian.

Bảng trên nói về mô hình biểu diễn và thao tác cụ thể. Một lớp String có thể duy trì **độ dài được lưu sẵn** hoặc **bảng offset**; khi đó API đếm hoặc truy cập có thể nhanh hơn việc quét mã hóa từ đầu, đổi lại tốn bộ nhớ để duy trì metadata.

### Lựa chọn cấu trúc cho truy cập theo ký tự

Nếu hệ thống liên tục truy cập code point bất kỳ từ dữ liệu UTF-8, một chiến lược là lập bảng offset:

```python
def utf8_codepoint_offsets(text: str) -> tuple[bytes, list[int]]:
    encoded = text.encode("utf-8")
    offsets = []
    current = 0

    for ch in text:                       # Lặp theo code point.
        offsets.append(current)
        current += len(ch.encode("utf-8"))

    assert current == len(encoded)
    return encoded, offsets


raw, starts = utf8_codepoint_offsets("A😀é")

assert starts == [0, 1, 5]
assert raw[starts[1]:starts[2]].decode("utf-8") == "😀"
```

**Đánh đổi:** xây bảng có thời gian O(B) theo tổng số byte đầu vào trong mô hình xử lý mã hóa và cần **O(P) bộ nhớ** cho `P` offset. Sau khi có bảng, lấy **byte offset** của code point thứ `i` là O(1), còn giải mã một code point UTF-8 hợp lệ từ offset đó là O(1) vì tối đa 4 byte.

Mã ví dụ tái mã hóa từng `ch` để xác định độ dài, dùng cho minh họa và dữ liệu Unicode bình thường. Với pipeline hiệu năng cao, có thể tạo bảng khi duyệt buffer UTF-8 đã xác thực một lần, tránh mã hóa lại từ đối tượng chuỗi.

Nếu cần truy cập grapheme, bảng offset code point **chưa đủ**. Phải có bảng **ranh giới grapheme** được tạo bằng thuật toán phân đoạn chuẩn.

## 6. Cắt chuỗi đúng biên: một byte bị cắt sai có thể làm hỏng dữ liệu

Xét emoji 😀, mã UTF-8 là `F0 9F 98 80`. Cắt phần đầu ở byte 1 tạo chuỗi byte **chưa đủ điểm mã**, không thể giải mã UTF-8 hợp lệ.

```python
emoji = "😀"
data = emoji.encode("utf-8")

assert len(data) == 4
assert data == b"\xf0\x9f\x98\x80"

try:
    data[:1].decode("utf-8")
except UnicodeDecodeError:
    print("Đã cắt giữa một điểm mã UTF-8")
```

Khi làm việc với dữ liệu mã hóa theo luồng (*stream*), một lần nhận từ mạng có thể kết thúc ở giữa chuỗi byte của điểm mã. Bộ giải mã **gia tăng** (*incremental decoder*) phải giữ các byte chưa hoàn chỉnh đến khi nhận thêm dữ liệu. Không nên tùy tiện giải mã mỗi gói mạng độc lập rồi nối chuỗi.

Ngay cả khi cắt **đúng ranh giới code point**, ta vẫn có thể làm hỏng một **grapheme**. Ví dụ:

```python
s = "e\u0301"          # e + combining acute accent
left = s[:1]         # Chỉ giữ e.
right = s[1:]        # Chỉ giữ dấu kết hợp.

assert left == "e"
assert len(right) == 1
assert left + right == s
```

Hai lát cắt đều hợp lệ theo code point, nhưng khi hiển thị riêng, `right` có thể trở thành dấu đứng lẻ hoặc hiển thị khác. Nếu thao tác người dùng là **xóa một ký tự đang nhìn thấy**, thuật toán chỉ dùng `s[:-1]` trên chuỗi này sẽ bỏ dấu mà giữ chữ `e`; kết quả có thể khác mong đợi. Cần xóa theo grapheme cluster để thao tác khớp với cách người dùng chỉnh sửa.

### Độ phức tạp của cắt và ghép

- Một lát cắt **sao chép** `k` code point thường cần **O(k) thời gian và O(k) bộ nhớ kết quả** theo biểu diễn thích hợp; Python `str` tạo chuỗi bất biến mới cho các lát cắt thông thường.
- Một **view** trỏ vào vùng mã hóa nền có thể chỉ tạo metadata nhỏ, nhưng phải bảo đảm **ranh giới hợp lệ**, vòng đời buffer và quyền sửa.
- Nối chuỗi bất biến liên tục trong một vòng lặp có thể tạo nhiều bản trung gian; trong mô hình **mỗi lần nối sao chép toàn bộ tiền tố**, ghép `n` mảnh nhỏ lần lượt gây tổng O(n²) ký tự bị chép. Trong Python, `"".join(parts)` là cách thông dụng để ghép một lần theo tổng độ dài đầu ra; chi tiết tối ưu cấp phát có thể khác giữa các runtime.

Một biểu diễn *rope* hoặc *piece table* có thể giảm chi phí chèn/xóa vào văn bản lớn bằng cách giữ các mảnh, nhưng phải xử lý thêm vấn đề **biên mã hóa**, chỉ mục và chuyển từ vị trí giao diện người dùng sang vị trí trong cấu trúc.

## 7. Chuẩn hóa Unicode: nhìn giống nhau chưa chắc chuỗi bằng nhau

Một số chuỗi có **biểu diễn canonically equivalent** dù khác dãy điểm mã. Chữ `ắ` có thể là U+1EAF hoặc chuỗi `a` + U+0306 + U+0301. Nếu dùng so sánh từng code point/byte mà không chuẩn hóa, các chuỗi có thể khác nhau dù hiển thị tương tự.

```python
import unicodedata

precomposed = "ắ"               # U+1EAF
decomposed = "a\u0306\u0301"      # a + breve + acute

assert precomposed != decomposed
assert len(precomposed) == 1
assert len(decomposed) == 3

assert unicodedata.normalize("NFC", decomposed) == precomposed
assert unicodedata.normalize("NFD", precomposed) == decomposed
```

Hai dạng thường gặp:

- **NFC:** chuẩn hóa theo dạng dựng sẵn khi có thể.
- **NFD:** tách theo phân rã chuẩn (*canonical decomposition*).

Chuẩn hóa có thể **đổi số code point, số byte hoặc vị trí offset**, dù nội dung văn bản theo quan hệ tương đương chuẩn không đổi. Vì thế, nếu có các offset đã lưu trong database hoặc editor, không được chuẩn hóa lại dữ liệu rồi dùng nguyên offset cũ mà không ánh xạ lại.

**Không đồng nhất chuẩn hóa với so sánh không phân biệt hoa thường.** Nếu cần tra cứu không phân biệt chữ hoa/chữ thường, phải định nghĩa thêm phép *case folding* hoặc quy tắc ngôn ngữ. Và ngay cả NFC/casefold cũng **không tự thay thế** bộ so sánh theo quy tắc sắp xếp ngôn ngữ (*collation*).

### Ảnh hưởng đến hash map, set và trie

- Với **Map/Set** dùng chuỗi làm khóa, `"ắ"` và `"a\u0306\u0301"` là hai khóa khác nhau trong so sánh code point thông thường nếu không chuẩn hóa. Hãy chuẩn hóa **nhất quán** trước lúc thêm và tra cứu nếu nghiệp vụ coi chúng tương đương.
- Tính hash của một chuỗi từ nội dung thường cần đọc các đơn vị dữ liệu; không nên mặc định hash của chuỗi dài là O(1) ngay lần đầu. Một số runtime có cache hash hoặc lưu metadata, nên chi phí của các lần sau phụ thuộc triển khai.
- Với **trie**, độ sâu đường đi phụ thuộc **đơn vị của cạnh**: byte, code unit hay code point. Nếu thiết kế trie theo byte UTF-8, chuỗi 5 code point có thể dùng nhiều hơn 5 cạnh. Nếu muốn thao tác theo grapheme, cần phân đoạn trước hoặc hỗ trợ đơn vị phức hợp khác.
- Khi giới hạn khóa tối đa theo **số byte lưu trữ**, kiểm tra sau khi mã hóa; khi giới hạn theo **số ký tự hiển thị**, cần phép đo grapheme phù hợp. Hai ràng buộc giải quyết hai nhu cầu khác nhau.

## 8. Độ phức tạp: đếm theo đúng đại lượng đầu vào

Đặt:

- `B` là số **byte** của biểu diễn UTF-8.
- `U` là số **code unit UTF-16**.
- `P` là số **code point Unicode**.
- `G` là số **grapheme cluster**.

Với văn bản Unicode hợp lệ trong UTF-8, ta có \(P \le B \le 4P\). Với UTF-16, \(P \le U \le 2P\). Các bất đẳng thức chỉ nói về số đơn vị; không tự xác định giao diện API có lưu trước độ dài hay không.

| Việc cần làm | Phân tích phù hợp | Ghi chú |
|---|---|---|
| Đọc độ dài buffer byte đã lưu `size` | O(1) | `size` là metadata, không phải tự đếm code point. |
| Quét UTF-8 hợp lệ để đếm code point | O(B) | Mỗi byte cần được xét theo quy tắc giải mã, trừ khi đã có thông tin khác. |
| Giải mã toàn bộ UTF-8 | O(B) | Tạo kết quả theo số code point; bộ nhớ kết quả tùy biểu diễn. |
| Mã hóa chuỗi điểm mã sang UTF-8 | O(P + B) | Phải duyệt đầu vào và xuất B byte; các hệ số cố định có thể rút gọn. |
| Tìm code point thứ `i` trong buffer UTF-8 từ đầu | O(B) xấu nhất | Chỉ số code point không tự là byte offset. |
| Truy cập code unit `i` từ mảng UTF-16 | O(1) | Chưa chắc là cả một code point hoặc grapheme. |
| Đếm/duyệt grapheme bằng thuật toán phân đoạn | Thường tuyến tính theo số điểm mã được duyệt | Phụ thuộc quy tắc Unicode và API; không được coi là O(1) nếu chưa lưu ranh giới. |
| Tạo mảng `P` offset code point | O(B) thời gian, O(P) bộ nhớ phụ | Sau đó tra offset thứ `i` là O(1). |
| So sánh hai chuỗi theo thứ tự code point | O(min(P₁,P₂)) trường hợp xấu nhất trước khi xét chi phí từng phép so | Có thể dừng sớm nếu khác từ đầu. |
| Tạo bản sao buffer chứa B byte | Θ(B) thời gian và Θ(B) byte kết quả | Không phải chỉ sao chép một tham chiếu. |

**Cẩn trọng với ký hiệu O(1) của `len`:** Với `str` trong CPython, `len(s)` là O(1) vì độ dài code point được quản lý sẵn; với buffer UTF-8 tự xây chưa có metadata, muốn đếm code point có thể phải O(B). Vì vậy, câu “đếm độ dài chuỗi luôn O(1)” thiếu điều kiện biểu diễn.

### Bộ nhớ: UTF-8, UTF-16 và UTF-32 có đánh đổi

Với cùng `P` điểm mã:

- UTF-8 cần từ `P` đến `4P` byte để mã hóa các điểm mã hợp lệ. Văn bản ASCII tiết kiệm nhất.
- UTF-16 cần từ `2P` đến `4P` byte, chưa kể metadata và quy ước byte order nếu lưu thành byte stream.
- UTF-32 cần `4P` byte, chưa kể metadata.

Các con số này là **chi phí dữ liệu mã hóa lý thuyết**. Object `str`, `String`, `bytes` hoặc danh sách các ký tự còn có metadata, buffer dự trữ, reference và tối ưu hóa nội bộ. Không được suy ra mọi `str` Python luôn lưu đúng một bộ đệm UTF-8 hoặc mọi JavaScript engine luôn lưu hai byte cho mọi code unit.

## 9. Dãy bit không phải chuỗi ký tự `0` và `1`

Trong chương này, cần tránh nhầm **bit sequence** với **text string biểu diễn bit**.

Ví dụ, dãy bit logic `101101` có 6 bit. Nếu ghi thành chuỗi văn bản ASCII/UTF-8 `"101101"` thì cần **6 byte = 48 bit** cho phần dữ liệu ký tự (chưa tính metadata). Nếu **đóng gói bit** (*bit packing*), 6 bit có thể nằm trong **1 byte**, với 2 bit không dùng.

| Biểu diễn | Dữ liệu gồm | Chi phí lưu 6 bit logic |
|---|---|---|
| Chuỗi `"101101"` mã hóa ASCII/UTF-8 | 6 ký tự, mỗi ký tự một byte | 6 byte dữ liệu |
| Byte đóng gói | 6 bit trong một byte | 1 byte dữ liệu, cộng quy ước về độ dài |
| Mảng các Boolean trong runtime | 6 giá trị logic | Phụ thuộc kiểu mảng/runtime; không mặc định chỉ 6 bit |

Với buffer byte và quy ước **bit thứ 0 là bit thấp nhất của byte đầu**, có thể truy cập bit thứ `i` bằng phép chia và lấy dư:

```python
def get_bit(data: bytearray, index: int) -> int:
    if not 0 <= index < len(data) * 8:
        raise IndexError("bit index out of range")
    byte_index, bit_index = divmod(index, 8)
    return (data[byte_index] >> bit_index) & 1


def set_bit(data: bytearray, index: int) -> None:
    if not 0 <= index < len(data) * 8:
        raise IndexError("bit index out of range")
    byte_index, bit_index = divmod(index, 8)
    data[byte_index] |= 1 << bit_index


packed = bytearray(2)
set_bit(packed, 0)
set_bit(packed, 9)

assert get_bit(packed, 0) == 1
assert get_bit(packed, 1) == 0
assert get_bit(packed, 9) == 1
assert packed == bytearray([0b00000001, 0b00000010])
```

Nếu `data` là `bytearray`, việc lấy byte theo chỉ số, dịch bit và mask cho số lượng bit cố định là **O(1)** thời gian và O(1) bộ nhớ phụ trợ trong mô hình chi phí đơn vị. Cần lưu thêm **độ dài bit logic** nếu số bit hợp lệ không chia hết cho 8, vì bản thân buffer không phân biệt được bit đệm với dữ liệu.

Bit packing hữu ích cho **bitset**, bộ lọc đánh dấu, trạng thái đã thăm hoặc ma trận kề đồ thị đóng gói bit. Với ma trận kề `V × V`, dùng bitset có thể giảm số byte so với mảng Boolean byte-per-entry, nhưng về bậc tăng bộ nhớ vẫn **Θ(V²) bit**, và thao tác còn phụ thuộc vào cách thiết kế chỉ số/bitset. Đây là một ví dụ của đánh đổi **biểu diễn bộ nhớ** trong cấu trúc dữ liệu.

## 10. Chọn phép đo theo nghiệp vụ

| Nhu cầu | Nên đo / lưu thứ gì? | Sai lầm thường gặp |
|---|---|---|
| Giới hạn kích thước gói mạng hoặc cột lưu byte | **Số byte sau mã hóa** theo giao thức, thường UTF-8 | Dùng số code point để ước lượng dung lượng byte. |
| Đánh chỉ số vào mảng byte nén | **Byte offset** | Coi byte thứ `i` là ký tự thứ `i`. |
| Phân tích thuật toán trên code point | **Số code point `P`** hoặc đơn vị quét thực tế | Dùng `String.length` của JavaScript và tưởng là số code point. |
| Chức năng backspace/caret ở văn bản Unicode | **Grapheme cluster** và vị trí do bộ soạn thảo quản lý | Xóa một code unit và để lại nửa surrogate pair. |
| So sánh tên hoặc khóa Unicode tương đương chuẩn | **Quy tắc chuẩn hóa được định nghĩa rõ** | Chỉ so byte mà quên NFC/NFD. |
| Trie cho đường đi theo đơn vị ký tự | Quy định cạnh chứa **byte, code unit hay code point** | Công bố độ sâu là số “ký tự” mà không nói đơn vị. |
| Bitset cho hàng triệu cờ Boolean | **Số bit logic** và cách đóng gói trong byte | Lưu văn bản `"0"/"1"` và tưởng dùng đúng một bit mỗi cờ. |
| Tìm, lọc và ghép nhiều chuỗi | Tổng **số code unit/byte được xử lý** và chi phí tạo bản sao | Coi mỗi lần ghép là O(1) dù sao chép cả tiền tố. |

### Quy trình thiết kế API xử lý chuỗi

1. **Chọn đơn vị:** byte, code unit, code point hay grapheme? Ghi rõ trong tên trường/chú thích API; ví dụ `byte_offset`, `codepoint_index`, `grapheme_count`.
2. **Chọn mã hóa:** UTF-8 cho dữ liệu truyền/lưu, hay kiểu chuỗi nội bộ do ngôn ngữ cung cấp? Không áp đặt mọi runtime cùng một biểu diễn bộ nhớ.
3. **Nêu điều kiện hợp lệ:** Có chấp nhận dữ liệu mã hóa lỗi không? Nếu có, chính sách báo lỗi, bỏ qua hoặc thay bằng ký tự thay thế là gì?
4. **Định nghĩa chuẩn hóa:** Nếu so sánh hoặc băm khóa, quy định NFC/NFD/casefold khi cần; không thay đổi âm thầm nếu offset có ý nghĩa.
5. **Tính tổng chi phí:** Có giải mã, quét, dựng mảng offset, phân đoạn grapheme, tạo bản sao hay ghép lặp không?
6. **Kiểm tra trường hợp khó:** ký tự có dấu kết hợp, emoji ngoài BMP, cờ, chuỗi ZWJ, dữ liệu cắt tại ranh giới byte và chuỗi rất dài.

Nếu ứng dụng cần vừa **lưu gọn UTF-8** vừa **tìm vị trí ký tự nhanh**, có thể chấp nhận O(B) để dựng một chỉ mục phụ, rồi đánh đổi O(P) bộ nhớ cho truy cập theo offset. Nếu ứng dụng chỉ quét tuần tự một lần, tạo chỉ mục thường không cần thiết.

## 11. Những hiểu nhầm cần tránh

- **“Unicode là UTF-8.”** Unicode định nghĩa các điểm mã và quy tắc; UTF-8 là một cách mã hóa các điểm mã đó.
- **“Một ký tự luôn bằng một byte.”** Chỉ đúng trong các phạm vi có biểu diễn một byte phù hợp, ví dụ ASCII trên UTF-8.
- **“Một điểm mã luôn bằng một ký tự người dùng nhìn thấy.”** Dấu kết hợp, cờ và chuỗi emoji có thể làm nhiều điểm mã thành một grapheme.
- **“UTF-16 luôn có đúng hai byte cho mỗi ký tự.”** UTF-16 có một hoặc hai đơn vị 16 bit cho mỗi code point hợp lệ.
- **“UTF-32 giải quyết mọi vấn đề truy cập ký tự O(1).”** UTF-32 cho truy cập **code point** trực tiếp, nhưng grapheme vẫn có thể gồm nhiều code point.
- **“`len()` luôn bằng số byte trên mạng.”** `len(str)` Python đếm code point; để đo byte UTF-8 cần mã hóa rồi tính độ dài.
- **“`String.length` JavaScript đếm Unicode code point.”** Nó đếm code unit UTF-16.
- **“Cắt đúng code point là chắc chắn cắt đúng một chữ.”** Có thể cắt giữa grapheme cluster.
- **“Hai chuỗi hiển thị giống nhau chắc chắn bằng nhau khi so code point.”** Dạng Unicode dựng sẵn và dạng tách dấu có thể khác nhau.
- **“Số bit bằng số ký tự 0/1 trong RAM.”** Chuỗi văn bản và dãy bit đóng gói có cách biểu diễn, kích thước khác nhau.
- **“Độ dài O(1) nghĩa là lấy ký tự thứ i của mọi kiểu chuỗi đều O(1).”** API có thể lưu sẵn length nhưng vẫn phải quét khi chuyển từ chỉ số code point/grapheme sang byte offset.

## 12. Tự kiểm tra

**Câu 1.** Hai chuỗi `"é"` và `"e\u0301"` khác nhau thế nào về số byte UTF-8, code point và grapheme? Vì sao so sánh từng code point có thể trả về khác nhau?

**Câu 2.** Một ứng dụng JavaScript đo `"A😀".length`. Kết quả là bao nhiêu? `[..."A😀"].length` là bao nhiêu? Vì sao?

**Câu 3.** Nếu một mảng byte chứa văn bản UTF-8 dài `B` byte, không có bảng chỉ mục và cần lấy code point thứ `i`, vì sao không thể đơn giản đọc `bytes[i]`? Chi phí xấu nhất để tìm vị trí bắt đầu của code point là gì?

**Câu 4.** Một trình soạn thảo muốn xóa một “ký tự” bằng Backspace khi con trỏ sau `"a\u0306\u0301"`. Vì sao xóa một code point cuối có thể không phù hợp? Cần thao tác trên đơn vị nào?

**Câu 5.** Phân tích thời gian và bộ nhớ bổ sung khi tạo mảng các byte offset cho tất cả `P` code point của một chuỗi UTF-8 dài `B` byte. Việc tra offset thứ `i` sau đó tốn bao nhiêu?

**Câu 6.** Biểu diễn 13 cờ Boolean bằng chuỗi ASCII `"0101010101010"` và bằng dãy bit đóng gói cần bao nhiêu byte dữ liệu tối thiểu cho mỗi cách (bỏ qua metadata)?

**Câu 7.** Một bảng băm dùng tên làm khóa. Vì sao chuẩn hóa NFC nhất quán có thể quan trọng? Nếu sau chuẩn hóa chiều dài code point thay đổi thì offset cũ còn dùng nguyên được không?

**Câu 8.** Tại sao một trie dựa trên byte UTF-8 có thể có đường đi dài hơn số code point của khóa? Điều này thay đổi ý nghĩa của ký hiệu `L` trong phân tích O(L) thế nào?

### Gợi ý đáp án

1. `"é"` dựng sẵn: **2 byte UTF-8, 1 code point, 1 grapheme**. `"e\u0301"`: **3 byte UTF-8, 2 code point, 1 grapheme**. Dãy code point khác nhau nên so sánh trực tiếp có thể không bằng; NFC có thể đưa về dạng tương đương chuẩn.
2. `"A😀".length` là **3** code unit UTF-16; `[..."A😀"].length` là **2** code point. Emoji dùng hai code unit nhưng là một code point.
3. Byte thứ `i` có thể nằm giữa chuỗi UTF-8 của một điểm mã. Không có index bổ sung, phải quét điểm mã từ đầu; thời gian xấu nhất **O(B)**.
4. Chuỗi gồm **3 code point** nhưng thường chỉ **1 grapheme**. Xóa mỗi lần một code point có thể để lại chữ/dấu không như mong đợi. Nên xác định ranh giới grapheme để xử lý Backspace.
5. Dựng bảng cần **O(B) thời gian** và **O(P) bộ nhớ** cho offset. Sau đó truy cập `offsets[i]` mất **O(1)**; giải mã một code point từ byte offset hợp lệ cũng O(1) vì UTF-8 có tối đa 4 byte/điểm mã.
6. Chuỗi ASCII dài 13 ký tự cần **13 byte**. Dãy 13 bit đóng gói cần **ceil(13/8) = 2 byte**, với 3 bit đệm không dùng.
7. Các biểu diễn Unicode khác nhau có thể tạo khóa băm khác nhau dù nghiệp vụ xem là cùng tên. Chuẩn hóa trước khi thêm và truy vấn giúp duy trì quy tắc khóa nhất quán. Offset dựa trên biểu diễn cũ có thể **không còn hợp lệ** sau chuẩn hóa.
8. Điểm mã ngoài ASCII có thể cần 2–4 byte UTF-8; trie lưu một cạnh cho mỗi byte có độ sâu theo **số byte B**, không phải số code point P. Khi nói O(L), phải xác định `L` là số byte hay số điểm mã.

## Ghi nhớ

Độ dài và chi phí truy cập chuỗi chỉ có nghĩa khi **xác định rõ đơn vị được đánh chỉ số**:

- **Byte / code unit** là đơn vị lưu trữ theo mã hóa.
- **Code point** là phần tử của dãy Unicode sau giải mã.
- **Grapheme cluster** là đơn vị gần với hành vi người dùng thao tác trên văn bản.

UTF-8 tiết kiệm với ASCII nhưng **byte offset không tự bằng code point index**; UTF-16 có **surrogate pair**; UTF-32 có code point kích thước cố định nhưng **không làm grapheme có độ dài cố định**. Khi chọn cấu trúc lưu trữ và thuật toán, hãy cân nhắc **chi phí quét, metadata chỉ mục, chuẩn hóa, bộ nhớ và yêu cầu chỉnh sửa**, thay vì gộp mọi thứ dưới tên gọi mơ hồ “ký tự”.
