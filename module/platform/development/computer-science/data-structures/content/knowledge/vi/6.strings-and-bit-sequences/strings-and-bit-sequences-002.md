# Phân biệt byte, đơn vị mã, điểm mã Unicode và ký tự hiển thị

Khi hỏi “chuỗi `"😀"` dài bao nhiêu?”, câu trả lời có thể là **4 byte**, **2 đơn vị mã UTF-16**, **1 điểm mã Unicode** hoặc **1 cụm ký tự hiển thị**. Không có mâu thuẫn: mỗi số đang đo một lớp biểu diễn khác nhau. Với tiếng Việt, ký tự có dấu còn có thể được biểu diễn bằng một điểm mã dựng sẵn hoặc bằng nhiều điểm mã kết hợp, dù nhìn giống nhau trên màn hình.

Bài thuộc chương **Chuỗi và dãy bit** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong quá trình học các cấu trúc như mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, việc hiểu **bất biến, thao tác và chi phí thời gian/bộ nhớ** đòi hỏi phải xác định đúng đơn vị của dữ liệu. Một “phần tử chuỗi” có thể là byte, code unit, code point hoặc grapheme cluster; chọn nhầm đơn vị dẫn đến cắt hỏng Unicode, đếm độ dài sai, tạo khóa băm không nhất quán hoặc đánh giá sai độ phức tạp.

## 1. Bốn lớp cần tách biệt

Hãy theo dõi chuỗi từ ý nghĩa đến lưu trữ:

```text
Văn bản người dùng nhìn thấy
    │ phân đoạn theo Unicode
    ▼
Cụm ký tự hiển thị (grapheme cluster)
    │ gồm một hoặc nhiều
    ▼
Điểm mã Unicode (code point, U+....)
    │ được mã hóa thành một hoặc nhiều
    ▼
Đơn vị mã (code unit của UTF-8 / UTF-16 / UTF-32)
    │ được lưu dưới dạng bit/byte cụ thể
    ▼
Dãy byte trong tệp, bộ đệm hoặc gói mạng
```

| Khái niệm | Đơn vị là gì? | Ví dụ với `"😀"` | Cần dùng khi |
| --- | --- | --- | --- |
| **Byte** | Thông thường 8 bit (*octet*) trong định dạng văn bản hiện đại | UTF-8 cần **4 byte**: `F0 9F 98 80` | Kích thước tệp, truyền mạng, buffer, giới hạn byte |
| **Đơn vị mã** (*code unit*) | Đơn vị cơ bản của **một dạng mã hóa**: UTF-8 là 8 bit, UTF-16 là 16 bit, UTF-32 là 32 bit | UTF-16 cần **2 code unit**: `D83D DE00` | API lưu/đánh chỉ số theo UTF-16 hoặc UTF-8 |
| **Điểm mã Unicode** (*code point*) | Một vị trí trong không gian mã Unicode, viết `U+...` | **1 điểm mã**: `U+1F600` | Phân tích mã ký tự, chuẩn hóa, phép biến đổi Unicode |
| **Cụm ký tự hiển thị** (*grapheme cluster*) | Nhóm một hoặc nhiều điểm mã được xem là một đơn vị phân đoạn văn bản người dùng cảm nhận | **1 cụm** | Di chuyển con trỏ, xóa một “ký tự”, giới hạn độ dài giao diện |

Không nên đồng nhất **grapheme cluster** với **glyph**. Grapheme cluster là một đơn vị phân đoạn chuỗi theo quy tắc Unicode; glyph là hình dạng mà hệ thống chữ và phông chữ vẽ lên. Một cụm có thể tạo nhiều glyph; nhiều ký tự cũng có thể được vẽ thành một ligature. Hình dáng, chiều rộng và số glyph còn phụ thuộc phông chữ, ngôn ngữ và bộ dựng chữ.

### 1.1. Byte và bit

Một bit có giá trị `0` hoặc `1`. Trong các định dạng UTF phổ biến, một byte được hiểu là **8 bit**; ví dụ `0x41` có biểu diễn nhị phân `0100 0001`. **Byte là đơn vị lưu trữ, không tự nói lên ký tự nào** nếu chưa biết encoding.

Các byte `C3 A9` sẽ được giải mã thành `é` nếu dùng UTF-8 hợp lệ; việc áp dụng một encoding khác có thể tạo văn bản khác hoặc lỗi. Một file chứa “text” thực chất vẫn là dãy byte cộng với quy ước cách diễn giải chúng.

### 1.2. Unicode code point và Unicode scalar value

Unicode gán số trong khoảng `U+0000` đến `U+10FFFF` cho không gian điểm mã. Một số điểm mã là chữ, số, biểu tượng, dấu kết hợp hoặc ký tự điều khiển; một số chưa được gán hoặc dành riêng. **Điểm mã không nhất thiết là một chữ cái hoàn chỉnh**, càng không phải lúc nào cũng là một ký tự hiển thị.

Các điểm mã `U+D800` đến `U+DFFF` được dành cho **surrogate** của UTF-16. Chúng không phải **Unicode scalar values** hợp lệ đứng một mình. Khi nói một chuỗi Unicode hợp lệ ở mức scalar, ta loại các điểm mã surrogate này.

### 1.3. Code unit phụ thuộc encoding

Một điểm mã có thể cần **nhiều đơn vị mã**:

- **UTF-8:** mỗi code unit là 8 bit (một byte); mỗi Unicode scalar value dùng từ **1 đến 4 code unit**.
- **UTF-16:** mỗi code unit là 16 bit; các điểm mã từ `U+0000` đến `U+FFFF` (trừ surrogate) dùng **1 code unit**, còn điểm mã từ `U+10000` đến `U+10FFFF` dùng **2 code unit** tạo thành *surrogate pair*.
- **UTF-32:** mỗi code unit là 32 bit; một Unicode scalar value được biểu diễn bằng **1 code unit**.

UTF-8 và UTF-16 là **mã hóa có độ dài biến đổi** tính theo code unit. UTF-32 có code unit cố định nhưng dùng nhiều byte hơn cho văn bản chủ yếu chứa ký tự thuộc ASCII. Chúng mã hóa **cùng hệ điểm mã Unicode**, không phải ba bộ ký tự độc lập.

## 2. Ví dụ trực quan: chữ Việt, emoji và cờ

Đọc bảng dưới đây với giả định **byte được tính theo UTF-8 không có BOM** và **đơn vị mã được tính theo UTF-16**:

| Chuỗi hiển thị | Dãy điểm mã Unicode | Byte UTF-8 | Code unit UTF-16 | Code point | Grapheme cluster |
| --- | --- | ---: | ---: | ---: | ---: |
| `A` | `U+0041` | 1 | 1 | 1 | 1 |
| `ắ` (dạng dựng sẵn) | `U+1EAF` | 3 | 1 | 1 | 1 |
| `ắ` (a + dấu breve + dấu sắc) | `U+0061 U+0306 U+0301` | 5 | 3 | 3 | 1 |
| `😀` | `U+1F600` | 4 | 2 | 1 | 1 |
| `🇻🇳` | `U+1F1FB U+1F1F3` | 8 | 4 | 2 | 1 |

Hai cách viết `ắ` ở hàng 2 và 3 có thể hiển thị giống nhau. Nhưng **dãy điểm mã và dãy byte khác nhau**:

```text
NFC thường dùng điểm mã dựng sẵn:
"ắ"       U+1EAF                  UTF-8: E1 BA AF

Dạng phân tách:
"ắ"      U+0061 U+0306 U+0301    UTF-8: 61 CC 86 CC 81

Hai dãy có thể trông giống hệt nhau, nhưng byte không bằng nhau.
```

Một số ví dụ bổ sung:

- **`"é"`** là `U+0065` cộng `U+0301`: **2 code point**, thường **1 grapheme cluster**.
- **`"👨‍👩‍👧"`** gồm các emoji và ký tự nối `U+200D` (*Zero Width Joiner, ZWJ*); chuỗi này có **nhiều code point** nhưng thường tạo **1 cụm emoji** trong môi trường hỗ trợ biểu diễn tương ứng.
- **`"🇻🇳"`** dùng hai điểm mã *regional indicator*. Quy tắc phân đoạn Unicode nhóm cặp này thành một grapheme cluster; việc vẽ thành hình lá cờ hay ký hiệu khác phụ thuộc môi trường hiển thị.
- **`"a"`** và **`"а"`** (chữ a Cyrillic ở ví dụ sau) có thể nhìn giống nhau nhưng là **hai điểm mã khác nhau**. Việc nhìn giống nhau không phải là bằng nhau theo Unicode.

**Bất biến cần giữ:** không bao giờ suy ra số byte, số code unit hay số code point chỉ từ số hình người dùng thấy trên màn hình. Cần xác định encoding và tiêu chuẩn phân đoạn.

## 3. UTF-8: dãy byte có độ dài biến đổi

UTF-8 mã hóa các Unicode scalar values thành từ 1 tới 4 byte. Byte đầu báo một phần về độ dài chuỗi mã hóa; các byte tiếp theo thường có dạng bit `10xxxxxx`.

| Khoảng điểm mã | Số byte UTF-8 | Dạng bit sơ lược |
| --- | ---: | --- |
| `U+0000..U+007F` | 1 | `0xxxxxxx` |
| `U+0080..U+07FF` | 2 | `110xxxxx 10xxxxxx` |
| `U+0800..U+FFFF`, loại surrogate | 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| `U+10000..U+10FFFF` | 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

Ví dụ `U+00E9` được mã hóa thành `C3 A9`, còn `U+1F600` thành `F0 9F 98 80`.

### 3.1. Vì sao không thể cắt chuỗi UTF-8 ở byte tùy ý?

Giả sử chuỗi `"A😀B"` trong UTF-8 là:

```text
Ký tự logic:    A          😀               B
Byte UTF-8:     41 | F0 9F 98 80 |          42
Offset byte:     0    1  2  3  4             5
```

Nếu cắt chỉ lấy hai byte đầu `41 F0`, byte `F0` đang mở đầu một chuỗi bốn byte nhưng các byte tiếp theo chưa có: đây là dãy UTF-8 **không hoàn chỉnh**. Bộ giải mã nghiêm ngặt sẽ báo lỗi; một chế độ sửa lỗi có thể thay phần không hợp lệ bằng ký tự thay thế `U+FFFD` (hiển thị thường là `�`).

**Ranh giới byte không đồng nghĩa ranh giới code point.** Ngay cả khi cắt đúng ranh giới code point, vẫn có thể cắt **giữa các code point cùng một grapheme cluster**, như `a` và dấu kết hợp. Do đó “cắt hợp lệ UTF-8” và “cắt không làm vỡ ký tự hiển thị” là hai yêu cầu khác nhau.

### 3.2. Thứ tự byte và BOM

UTF-8 có quy ước byte rõ ràng nên **không có vấn đề endianness** khi diễn giải các code unit của nó. Một số tài liệu UTF-8 có thể bắt đầu bằng BOM `EF BB BF`, nhưng BOM không cần thiết cho UTF-8. Các con số byte ở bài này **không tính BOM**.

Với UTF-16/UTF-32 khi chuyển thành byte, phải biết thứ tự byte (**little-endian** hoặc **big-endian**) hoặc có quy ước/BOM để xác định. Ví dụ code unit UTF-16 `0x0041` thành `41 00` ở UTF-16LE, và `00 41` ở UTF-16BE. **Code unit là giá trị logic; byte là cách giá trị ấy được tuần tự hóa.**

## 4. UTF-16: điểm mã ngoài BMP cần cặp surrogate

**Basic Multilingual Plane (BMP)** là phạm vi `U+0000..U+FFFF`; tuy nhiên khoảng surrogate trong phạm vi này không đại diện cho scalar value độc lập. Điểm mã `U+1F600` nằm ngoài BMP nên UTF-16 mã hóa bằng hai đơn vị 16 bit:

```text
U+1F600  ("😀")
    │
    ▼
UTF-16:  D83D DE00
          │    │
          │    └── low surrogate
          └─────── high surrogate
```

Các khoảng dành cho cặp surrogate:

- **High surrogate:** `U+D800..U+DBFF`.
- **Low surrogate:** `U+DC00..U+DFFF`.

Một high surrogate không được theo sau bởi low surrogate tương ứng (hoặc low surrogate đứng riêng) là **chuỗi đơn vị mã UTF-16 không hợp lệ** theo mô hình Unicode scalar. Một số API chuỗi vẫn có thể chứa đơn vị mã lẻ và trả chúng khi truy cập bằng chỉ số; cần biết khi nào dữ liệu được kiểm tra hoặc chuyển đổi.

Ví dụ, JavaScript biểu diễn chuỗi dựa trên các code unit UTF-16: `"😀".length === 2`. Chỉ số `[0]` và `[1]` lấy từng code unit, **không lấy toàn bộ điểm mã**. Java `String.length()` cũng đếm code unit UTF-16, không phải số grapheme cluster.

## 5. Grapheme cluster: đơn vị gần với thao tác của người dùng

Unicode định nghĩa quy tắc **extended grapheme cluster** để xác định các ranh giới văn bản mà nhiều thao tác giao diện muốn tôn trọng. Một cụm có thể bao gồm:

- Chữ cái cơ sở cùng một hoặc nhiều dấu kết hợp, như `a` + breve + dấu sắc.
- Cặp *regional indicator* biểu diễn mã cờ quốc gia.
- Emoji cùng bộ thay đổi tông da.
- Nhiều emoji được nối qua ZWJ để tạo hình tổ hợp.

Trong thực tế, cụm ký tự là **xấp xỉ kỹ thuật được chuẩn hóa** cho “một ký tự người dùng cảm nhận”. Nó không luôn trùng với chữ cái, âm tiết hoặc glyph; quy tắc của Unicode có thể được điều chỉnh theo phiên bản và ngôn ngữ cụ thể.

### 5.1. Không thể dùng `split("")` hay tách code point để chia ký tự hiển thị

Trong JavaScript:

```javascript
const text = "a\u0306\u0301"; // a + breve + sắc

console.log(text.length);           // 3 code unit UTF-16
console.log([...text].length);      // 3 code point
console.log(text.split("").length); // 3 code unit

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

console.log([...segmenter.segment(text)].length); // 1 grapheme cluster
```

`Intl.Segmenter` dùng cơ chế phân đoạn theo Unicode của môi trường JavaScript. Với văn bản người dùng nhập, các hàm `slice`, `substring` hoặc `split("")` **không tự đảm bảo** biên của grapheme cluster.

Việc chỉ nhóm ký tự có thuộc tính “combining mark” với ký tự trước cũng **chưa đủ**: cặp regional indicator và chuỗi emoji ZWJ có nhiều quy tắc phức tạp hơn. Nên dùng thư viện phân đoạn Unicode phù hợp, được cập nhật theo phiên bản chuẩn.

### 5.2. Grapheme cluster không phải độ rộng hiển thị

`"中"` thường chiếm hai cột trong nhiều terminal, `"a"` thường chiếm một cột, còn emoji có thể chiếm hai cột hoặc được hiển thị tùy phông chữ. Cả ba có thể là **một grapheme cluster**. Để căn cột terminal cần thuật toán ước lượng **display width** và chính sách xử lý emoji/ký tự kết hợp, không chỉ đếm cụm. Với giao diện đồ họa, cần hệ thống đo glyph theo font, kích thước và quy tắc dàn chữ thực tế.

## 6. Đếm chuỗi trong Python và JavaScript

Hai ngôn ngữ phổ biến cho kết quả khác nhau khi hỏi độ dài của cùng một chuỗi:

| Dữ liệu | Byte UTF-8 | `len(s)` của Python 3 | `s.length` của JavaScript | Grapheme cluster |
| --- | ---: | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 | 1 |
| `"ắ"` | 3 | 1 | 1 | 1 |
| `"ắ"` (`a\u0306\u0301`) | 5 | 3 | 3 | 1 |
| `"😀"` | 4 | 1 | 2 | 1 |
| `"🇻🇳"` | 8 | 2 | 4 | 1 |

Python 3 `str` thông thường đếm **điểm mã** qua `len(s)` (không đếm grapheme cluster). JavaScript `String.length` đếm **UTF-16 code unit**. Những giá trị này là thuộc tính của API chuỗi; không nên mặc định chúng bằng số byte trên đĩa.

### 6.1. Ví dụ Python 3

```python
import unicodedata

samples = {
    "ASCII": "A",
    "tiếng Việt NFC": "ắ",
    "tiếng Việt phân tách": "a\u0306\u0301",
    "emoji": "😀",
    "cờ": "🇻🇳",
}

for label, text in samples.items():
    encoded = text.encode("utf-8")
    codepoints = [f"U+{ord(ch):04X}" for ch in text]
    print(label, {
        "utf8_bytes": len(encoded),
        "codepoints": len(text),
        "sequence": codepoints,
    })

composed = "ắ"
decomposed = "a\u0306\u0301"
assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

Trong Python 3, `len(s.encode("utf-8"))` trả số byte của **bản UTF-8 mới tạo**, còn `len(s)` trả số điểm mã trong `str`. Python **không cung cấp trực tiếp trong thư viện chuẩn** một hàm đếm extended grapheme cluster tiện dụng tương đương `Intl.Segmenter`; có thể dùng thư viện phân đoạn Unicode phù hợp, ví dụ gói bên ngoài hỗ trợ biểu thức `\X`, sau khi kiểm tra phiên bản chuẩn mà gói hỗ trợ.

Lưu ý kỹ thuật: Python `str` có thể chứa một mã surrogate lẻ được tạo bằng đường đặc biệt; dạng đó **không phải chuỗi Unicode scalar hợp lệ**, và mã hóa UTF-8 mặc định thường báo `UnicodeEncodeError`. Các ví dụ trong bảng đều chứa chuỗi hợp lệ.

### 6.2. Ví dụ JavaScript

```javascript
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

function countUnits(s) {
  return {
    utf8Bytes: new TextEncoder().encode(s).length,
    utf16CodeUnits: s.length,
    codePoints: [...s].length,
    graphemes: [...segmenter.segment(s)].length
  };
}

console.log(countUnits("ắ"));
// { utf8Bytes: 3, utf16CodeUnits: 1, codePoints: 1, graphemes: 1 }

console.log(countUnits("a\u0306\u0301"));
// { utf8Bytes: 5, utf16CodeUnits: 3, codePoints: 3, graphemes: 1 }

console.log(countUnits("😀"));
// { utf8Bytes: 4, utf16CodeUnits: 2, codePoints: 1, graphemes: 1 }

console.log(countUnits("🇻🇳"));
// { utf8Bytes: 8, utf16CodeUnits: 4, codePoints: 2, graphemes: 1 }
```

Toán tử lặp `[...s]` dùng string iterator của JavaScript, thường gộp cặp surrogate thành một phần tử tương ứng **một code point**. Nó **không nhóm dấu kết hợp hay chuỗi ZWJ** thành grapheme cluster. `Intl.Segmenter` có trong các môi trường JavaScript hiện đại; với môi trường cũ cần kiểm tra khả năng hỗ trợ hoặc dùng thư viện tương đương.

### 6.3. Truy cập sai chỉ số của emoji

```javascript
const face = "😀";
console.log(face.length);       // 2 đơn vị mã UTF-16
console.log(face.codePointAt(0).toString(16)); // "1f600"

const half = face.slice(0, 1);  // Chỉ high surrogate, không phải emoji hợp lệ
console.log(half.length);      // 1
```

Nếu mục đích là lấy **điểm mã đầu tiên**, có thể dùng `Array.from(face)[0]` hoặc string iterator. Nếu mục đích là lấy **ký tự hiển thị đầu tiên**, phải phân đoạn grapheme cluster; `Array.from()` vẫn có thể tách một cụm chứa nhiều code point.

## 7. Chuẩn hóa Unicode: cùng hình thức nhưng khác dãy mã

Unicode hỗ trợ các **dạng chuẩn hóa** (*normalization forms*) nhằm giúp xử lý các biểu diễn tương đương.

- **NFD:** phân tách thành các thành phần tương đương chuẩn (*canonical decomposition*).
- **NFC:** phân tách rồi kết hợp lại khi có dạng ghép chuẩn, thường dùng khi lưu hoặc so sánh văn bản thông thường.
- **NFKD/NFKC:** thêm các biến đổi **tương thích** (*compatibility*), có thể làm mất phân biệt định dạng/ký hiệu vốn mang ý nghĩa với một số ứng dụng.

Ví dụ:

```python
import unicodedata

a = "ắ"                # U+1EAF
b = "a\u0306\u0301"     # U+0061 U+0306 U+0301

print(a == b)          # False: dãy code point khác
print(
    unicodedata.normalize("NFC", a)
    == unicodedata.normalize("NFC", b)
)                       # True: tương đương chuẩn
```

**NFC không biến mọi chữ nhìn giống nhau thành cùng một chữ**, cũng không thay thế so sánh theo ngôn ngữ. Ví dụ chữ Latin `a` và chữ Cyrillic `а` vẫn là hai điểm mã khác nhau. Phép so sánh không phân biệt hoa/thường, sắp xếp từ điển và kiểm tra chữ “giống nhau” là các bài toán riêng.

### 7.1. Tại sao chuẩn hóa quan trọng với bảng băm và cây tìm kiếm?

Giả sử một từ điển sử dụng chuỗi làm khóa:

```text
key 1 = "ắ"                 [U+1EAF]
key 2 = "a\u0306\u0301"       [U+0061 U+0306 U+0301]
```

Nếu so sánh theo dãy điểm mã/byte nguyên bản, hai khóa khác nhau và có thể có hash khác nhau. Nếu yêu cầu nghiệp vụ coi chúng tương đương, cần thống nhất **quy tắc chuẩn hóa trước cả khi chèn và khi tra cứu**:

```python
import unicodedata

def canonical_key(s: str) -> str:
    return unicodedata.normalize("NFC", s)

index = {}
index[canonical_key("ắ")] = "bài học"
assert index[canonical_key("a\u0306\u0301")] == "bài học"
```

**Bất biến của khóa:** mọi khóa trong bảng băm hoặc cây phải được tạo và truy vấn theo **cùng hàm chuẩn hóa và so sánh**. Nếu sắp xếp cây bằng một quy tắc nhưng tìm kiếm bằng quy tắc khác, bất biến thứ tự có thể bị phá.

Với bộ nhớ cache, cơ sở dữ liệu hoặc ID công khai, còn cần quyết định dữ liệu hiển thị gốc có được giữ riêng không. Nếu đổi chính sách chuẩn hóa sau khi đã lưu dữ liệu, có thể phải tái lập chỉ mục và xử lý các khóa trước đó khác nhau nhưng nay trở thành trùng.

**Không tự động dùng NFKC hoặc bỏ dấu cho mọi trường**: các phép biến đổi tương thích và bỏ dấu có thể gộp những chuỗi cần phân biệt trong bài toán cụ thể. Với username, identifier và dữ liệu có yếu tố bảo mật, phải thiết kế chính sách Unicode và xử lý ký tự dễ gây nhầm lẫn một cách riêng biệt; normalization không tự ngăn giả mạo bằng ký tự đồng hình.

## 8. Độ phức tạp thao tác tùy đơn vị được chọn

Ký hiệu:

- `B`: số **byte** của chuỗi trong UTF-8.
- `U`: số **code unit** trong UTF-16.
- `P`: số **Unicode scalar value / code point hợp lệ**.
- `G`: số **extended grapheme cluster** theo một bộ quy tắc phân đoạn.

Các đại lượng có thể khác nhau; thông thường `G <= P`, `P <= U <= 2P` với chuỗi scalar mã hóa UTF-16 hợp lệ, và `P <= B <= 4P` với UTF-8 hợp lệ. Trong một chuỗi gồm các dấu kết hợp kéo dài, `P` có thể lớn hơn `G` rất nhiều.

### 8.1. Truy cập theo chỉ số

| Biểu diễn / thao tác | Chi phí điển hình | Giả định |
| --- | --- | --- |
| Truy cập byte thứ `i` trong mảng byte liên tiếp | `O(1)` | Chỉ số byte hợp lệ |
| Truy cập code unit UTF-16 thứ `i` trong mảng UTF-16 liên tiếp | `O(1)` | Chỉ số code unit hợp lệ; có thể rơi giữa surrogate pair |
| Giải mã lần lượt mọi code point của UTF-8 | `O(B)` | UTF-8 hợp lệ hoặc có quy tắc xử lý lỗi rõ ràng |
| Tìm code point thứ `i` trong UTF-8 chỉ có byte array | `O(B)` trường hợp xấu nhất | Phải đi qua phần đầu chuỗi; có thể tạo chỉ mục phụ |
| Tìm code point thứ `i` trong UTF-16 chỉ có code unit array | `O(U)` trường hợp xấu nhất | Phải xác định cặp surrogate trước điểm thứ `i` |
| Đếm/tách các grapheme cluster của toàn chuỗi | Thường `O(P)` thời gian | Dùng thuật toán phân đoạn Unicode hợp lệ; không tự suy ra có `O(1)` cho mỗi cụm |
| Lấy grapheme cluster thứ `i` khi chưa có chỉ mục cụm | `O(P)` trường hợp xấu nhất | Cần quét ranh giới trước đó |
| Lấy phần tử theo bảng offset cụm đã xây sẵn | `O(1)` để đọc offset | Chưa tính chi phí xây và duy trì bảng offset |

Đọc từng code point kế tiếp của UTF-8/UTF-16 hợp lệ cần xử lý **số code unit bị chặn bởi hằng số**, nên duyệt tuần tự có hiệu quả. Ngược lại, một grapheme cluster có thể gồm **rất nhiều** code point (chẳng hạn một chữ cái rồi nhiều dấu kết hợp); không thể mặc định thao tác tìm ranh giới cụm tiếp theo luôn `O(1)` cho mọi dữ liệu.

Các ngôn ngữ có **biểu diễn nội bộ khác nhau**. Ví dụ Python 3 hiện đại có cơ chế lưu `str` cho phép `s[i]` và `len(s)` hoạt động `O(1)` theo số điểm mã trong cách cài đặt thông dụng; JavaScript truy cập `s[i]` theo UTF-16 code unit. Bảng trên mô tả chi phí theo **biểu diễn mảng mã hóa thô**, không khẳng định mọi ngôn ngữ đều lưu chuỗi giống hệt nhau.

### 8.2. Đổi thời gian lấy bộ nhớ bằng chỉ mục phụ

Nếu ứng dụng thường xuyên cần “ký tự hiển thị thứ `i`” trong văn bản lớn, có thể duyệt một lần để xây mảng `offsets` ghi lại **vị trí bắt đầu của từng grapheme cluster**:

```text
Chuỗi UTF-8:     A | 😀       | B
Byte offsets:    0   1          5   6
                 └──────────────┘
              ranh giới cụm: [0, 1, 5, 6]
```

Tra một phần tử bằng offset đã có thì nhanh hơn, nhưng phải trả phí tạo chỉ mục `O(B)` theo thao tác giải mã/phân đoạn và lưu đến `O(G)` mốc. **Chèn/xóa trước một vị trí** có thể làm thay đổi các byte offset phía sau; vì thế chỉ mục cần được cập nhật hoặc xây lại. Tùy cấu trúc dữ liệu, cập nhật một mảng offset đơn giản có thể mất `O(G)`.

Nếu văn bản thường xuyên chỉnh sửa ở giữa, các cấu trúc như **rope, piece table hoặc gap buffer** có thể giảm chi phí di chuyển byte so với việc tạo bản sao cả chuỗi sau mỗi lần sửa. Nhưng dù chọn cấu trúc nào, phải giữ **bất biến ranh giới Unicode** và quy tắc ánh xạ chỉ số phù hợp với API.

### 8.3. Bộ nhớ payload khác bộ nhớ đối tượng chuỗi

UTF-8 cần từ 1 đến 4 byte cho mỗi Unicode scalar; UTF-16 cần từ 2 đến 4 byte; UTF-32 dùng 4 byte cho mỗi scalar. Đó là kích thước **payload mã hóa**, chưa gồm header đối tượng, capacity, metadata, BOM, căn chỉnh, con trỏ hoặc chi phí allocator.

Vì vậy không thể kết luận `len(s) * 2` luôn là số byte JavaScript string chiếm trong RAM, hoặc `len(s) * 4` luôn là chi phí bộ nhớ Python `str`. Runtime có thể dùng biểu diễn riêng, tối ưu chuỗi ASCII, lưu chuỗi bên ngoài hoặc chia sẻ dữ liệu.

## 9. Thiết kế API: phải nêu rõ “độ dài” và “vị trí”

Khi một API trả về `length`, `offset` hay `index`, nếu không ghi đơn vị, người dùng rất dễ sử dụng sai.

| Yêu cầu | Đơn vị nên cân nhắc | Vì sao |
| --- | --- | --- |
| Giới hạn kích thước gói tin/tệp, buffer mạng | **Byte** theo encoding truyền | Hạ tầng có giới hạn byte thực |
| Chỉ số của JavaScript `String` hoặc Java `String` | **UTF-16 code unit** khi gọi API nền tảng | Đúng định nghĩa `length`/index của API |
| Duyệt ký hiệu Unicode hoặc kiểm tra từng scalar | **Code point / Unicode scalar value** | Không cắt surrogate pair |
| Di chuyển con trỏ một ký tự, Backspace, tô chọn ký tự | **Grapheme cluster** | Tránh để lại dấu hoặc nửa emoji |
| Hiển thị đúng `N` cột terminal | **Độ rộng hiển thị** theo terminal/font | Một grapheme không nhất thiết chiếm một cột |
| Sắp tên theo ngôn ngữ | **Collation** phù hợp locale | Thứ tự từ điển không đồng nghĩa thứ tự byte/code point |
| Khóa tra cứu văn bản | **Chính sách chuẩn hóa và so sánh thống nhất** | Tránh những khóa tương đương bị coi là khác |

Ví dụ, nếu biểu mẫu cho phép “tối đa 20 ký tự người dùng nhìn thấy”, giới hạn theo `String.length` của JavaScript sẽ có thể tính một emoji ngoài BMP là hai, và vẫn không xử lý đúng chuỗi có dấu kết hợp. Đếm grapheme cluster gần với mục đích hơn. Tuy nhiên **nên áp thêm giới hạn byte/code point hợp lý** để tránh trường hợp một grapheme cluster chứa rất nhiều dấu hoặc chuỗi dữ liệu cực dài.

### 9.1. Tránh cắt trực tiếp vào giới hạn byte

Giả sử kênh truyền chỉ cho phép `10` byte UTF-8. Không nên mã hóa xong rồi lấy `bytes[:10]` mà coi kết quả chắc chắn là chuỗi hợp lệ: byte cuối có thể nằm giữa một chuỗi UTF-8 nhiều byte.

Một cách tiếp cận an toàn là **duyệt theo code point hoặc grapheme cluster**, mã hóa dần và dừng **trước** khi thêm phần tiếp theo khiến tổng byte vượt giới hạn. Nếu yêu cầu hiển thị không được cắt giữa cụm, chọn ranh giới grapheme cluster. Nếu xử lý giao thức nhị phân định nghĩa khung byte độc lập, giữ nguyên cấu trúc giao thức và chỉ giải mã phần dữ liệu văn bản khi đã có đủ byte.

### 9.2. Dữ liệu lỗi và chính sách giải mã

Một dãy byte không hợp lệ trong UTF-8 không phải một “ký tự Unicode lạ”. Bộ giải mã có thể:

1. **Báo lỗi** và từ chối dữ liệu.
2. **Thay thế** phần không hợp lệ bằng `U+FFFD`.
3. Dùng cơ chế **bảo toàn byte đặc biệt** dành cho ứng dụng cụ thể, nếu cần round-trip dãy byte không hợp lệ.

Không nên tự ý thay đổi giữa các chính sách ở những bước khác nhau của pipeline; việc một thành phần báo lỗi còn thành phần khác âm thầm thay thế có thể gây ra sai lệch trong xác thực, lưu trữ hoặc đồng bộ dữ liệu.

## 10. Ứng dụng trong các cấu trúc dữ liệu

### 10.1. Mảng và danh sách liên kết

Mảng byte cho truy cập byte theo chỉ số `O(1)`, nhưng byte thứ `i` không tương đương ký tự thứ `i`. Một danh sách liên kết có thể lưu một nút cho mỗi code point hoặc mỗi cụm; việc thêm/xóa nút tại vị trí đã có tham chiếu có thể nhanh, nhưng tìm nút thứ `i` vẫn cần duyệt danh sách. **Chọn đơn vị phần tử ảnh hưởng trực tiếp đến bất biến và hiệu năng.**

### 10.2. Stack và queue

Stack hỗ trợ undo khi soạn thảo văn bản có thể lưu các **thao tác sửa đổi** thay vì mỗi byte thành một thao tác. Nếu mỗi lần Backspace trên giao diện chỉ xóa một grapheme cluster, dữ liệu undo cần khôi phục đầy đủ chuỗi điểm mã của cụm đó. Một queue nhận các đoạn byte từ mạng phải xử lý trường hợp một code point UTF-8 bị chia qua **nhiều gói tin**: bộ giải mã dạng luồng cần giữ trạng thái của chuỗi byte chưa hoàn chỉnh.

### 10.3. Bảng băm và cây

Hash map thường so sánh chuỗi theo quy tắc equality của ngôn ngữ hoặc quy tắc mà ứng dụng chọn. **Hai chuỗi nhìn giống** có thể có dãy code point khác nhau; nếu ứng dụng cần xem chúng là cùng khóa, phải chuẩn hóa thống nhất. Trong cây tìm kiếm có thứ tự, cần giữ **cùng comparator** cho cả chèn, tìm và xóa. Thứ tự byte UTF-8, thứ tự code point và thứ tự từ điển tiếng Việt là các khái niệm khác nhau.

### 10.4. Trie và đồ thị từ vựng

Trie có thể đi theo **byte**, **code point** hoặc **grapheme cluster** ở mỗi cạnh:

- **Trie theo byte UTF-8:** đơn vị cạnh nhỏ, phù hợp thao tác với byte; đường đi cho một ký hiệu có thể dài nhiều cạnh.
- **Trie theo code point:** mỗi cạnh gắn một code point; trực quan hơn cho Unicode, nhưng dấu kết hợp là các cạnh riêng.
- **Trie theo grapheme cluster:** gần với đơn vị hiển thị hơn, nhưng phải phân đoạn Unicode và có thể tốn chi phí lưu/so sánh nhãn cạnh.

Một trie theo byte vẫn có thể tra khóa UTF-8 đúng **nếu mọi khóa được mã hóa và chuẩn hóa nhất quán**. Trên cả ba cách, độ phức tạp tra khóa phụ thuộc **số đơn vị được duyệt** và chi phí tìm cạnh ở mỗi nút; phát biểu “`O(L)`” chỉ có ý nghĩa khi đã định nghĩa `L` đo theo byte, code point hay grapheme cluster.

## 11. Những hiểu nhầm thường gặp

1. **“Một ký tự luôn là một byte.”** Sai. UTF-8 dùng 1–4 byte cho một Unicode scalar, và một grapheme cluster có thể gồm nhiều scalar.
2. **“Unicode là UTF-8.”** Sai. Unicode định nghĩa không gian ký tự và nhiều quy tắc xử lý; UTF-8 là một dạng mã hóa của Unicode.
3. **“Một code point luôn là một grapheme cluster.”** Sai. Dấu kết hợp, cặp cờ và emoji ZWJ có thể tạo cụm nhiều code point.
4. **“JavaScript `length` là số ký tự hiển thị.”** Sai. Nó đếm đơn vị mã UTF-16; `"😀".length` bằng 2.
5. **“Python `len(s)` là số grapheme cluster.”** Sai. Với Python 3 `str` thông thường, nó đếm code point; `"a\u0306\u0301"` có `len` bằng 3 nhưng chỉ một cụm.
6. **“`Array.from(s)` của JavaScript tách mọi ký tự người dùng nhìn thấy.”** Sai. Nó lặp theo code point, không tách grapheme cluster.
7. **“Cắt đúng biên UTF-8 là đã cắt đúng ký tự.”** Sai. Vẫn có thể cắt giữa điểm mã cơ sở và dấu kết hợp.
8. **“NFC giải quyết mọi khác biệt ký tự nhìn giống.”** Sai. Nó xử lý tương đương chuẩn, không giải quyết ký tự đồng hình, collation hoặc ý nghĩa nghiệp vụ.
9. **“Một grapheme cluster luôn rộng một cột.”** Sai. Display width và shaping là bài toán khác.
10. **“UTF-16 có đúng hai byte cho mỗi ký tự.”** Sai. Nhiều điểm mã ngoài BMP cần **hai** code unit, tương đương **bốn byte payload**.

## 12. Bài tập tự luyện có gợi ý

**Bài 1.** Với `"A😀B"`, hãy tính số byte UTF-8, code unit UTF-16, code point và grapheme cluster.

*Gợi ý:* `A` và `B` mỗi chữ có 1 byte UTF-8, 1 code unit, 1 code point, 1 grapheme; `😀` có 4 byte, 2 code unit, 1 code point, 1 grapheme. Tổng là **6 byte, 4 code unit UTF-16, 3 code point và 3 grapheme cluster**.

**Bài 2.** Vì sao `"ắ"` và `"a\u0306\u0301"` có thể hiển thị giống nhau nhưng khi so sánh trực tiếp trong Python hoặc JavaScript lại không bằng nhau?

*Gợi ý:* Chuỗi thứ nhất là một code point dựng sẵn, chuỗi thứ hai gồm ba code point; sự khác nhau nằm ở dãy điểm mã. Chuyển cả hai sang NFC sẽ cho cùng chuỗi trong trường hợp này.

**Bài 3.** Một ứng dụng JavaScript cắt `"🇻🇳"` bằng `slice(0, 2)`. Kết quả có phải nguyên lá cờ không?

*Gợi ý:* Cờ gồm hai regional indicator, mỗi điểm mã dùng hai code unit UTF-16; `slice(0, 2)` chỉ lấy điểm mã đầu, không giữ được toàn bộ grapheme cluster.

**Bài 4.** Một ô nhập liệu giới hạn “20 ký tự” nhưng cần giới hạn tệp lưu ở 60 byte UTF-8. Có nên kiểm tra bằng một `length` duy nhất không?

*Gợi ý:* Không. Quy định rõ 20 đơn vị là grapheme cluster hay code point, đồng thời kiểm tra riêng **số byte sau khi mã hóa UTF-8**. Nếu cần cắt, hãy cắt ở ranh giới grapheme và kiểm tra giới hạn byte sau đó.

**Bài 5.** Một trie tra tên theo các cạnh code point; cùng một từ tiếng Việt được nhập lúc thì ở NFC, lúc ở dạng phân tách. Vì sao có thể sinh hai đường đi khác nhau?

*Gợi ý:* Hai dãy code point khác nhau dẫn đến các cạnh khác nhau. Nếu ứng dụng muốn coi chúng là một từ, hãy chuẩn hóa theo cùng quy tắc trước mọi thao tác thêm và tra.

**Bài 6.** Một chương trình cần lấy grapheme cluster thứ 10.000 liên tục từ chuỗi UTF-8 dài. So sánh cách duyệt từ đầu mỗi lần và cách lưu mảng offset ranh giới.

*Gợi ý:* Không có chỉ mục, mỗi lần cần phân đoạn qua phần đầu chuỗi (có thể `O(P)`). Dùng offset giúp truy cập mốc đã biết nhanh hơn, đổi lại thời gian xây/chỉnh sửa chỉ mục và bộ nhớ bổ sung.

## 13. Ghi nhớ trọng tâm

- **Byte** trả lời “dữ liệu mã hóa chiếm bao nhiêu đơn vị 8 bit?”; kích thước phụ thuộc encoding.
- **Code unit** là đơn vị của một dạng mã hóa cụ thể: UTF-8 8 bit, UTF-16 16 bit, UTF-32 32 bit.
- **Unicode code point** là vị trí `U+...` trong không gian Unicode; một điểm mã không nhất thiết là một ký tự hiển thị.
- **Grapheme cluster** là đơn vị phân đoạn gần với thao tác người dùng; có thể gồm nhiều code point, và không đồng nghĩa display width hay glyph.
- **Python 3 `len(str)`** thường đếm code point; **JavaScript `String.length`** đếm UTF-16 code unit.
- **Độ phức tạp và bất biến của cấu trúc chuỗi** chỉ rõ ràng khi nói đơn vị của chỉ số, chính sách mã hóa, ranh giới cắt và quy tắc chuẩn hóa.

Khi xử lý văn bản, luôn hỏi: **mình đang đếm hoặc cắt byte, code unit, code point hay grapheme cluster?** Trả lời câu hỏi này ngay từ thiết kế API giúp thao tác trên mảng, bảng băm, trie và các cấu trúc lưu chuỗi đúng với Unicode, giữ dữ liệu nhất quán và ước lượng chính xác chi phí thời gian, bộ nhớ.
