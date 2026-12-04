# Phân biệt byte, ký tự và chuỗi hiển thị

> **Chương:** Ngôn ngữ và mã hóa  
> **Ngữ cảnh:** Trong môi trường dòng lệnh, một chương trình có thể đọc **byte**, giải mã thành **ký tự Unicode**, ghép thành những đơn vị người dùng cảm nhận như một ký tự, rồi đưa chúng lên màn hình bằng **glyph** và các ô hiển thị của terminal. Bài học thuộc nền tảng shell và environment nói chung, đối chiếu POSIX shell/Bash với PowerShell, không phụ thuộc riêng một ngôn ngữ lập trình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bit**, **byte**, **điểm mã Unicode (code point)**, **đơn vị mã (code unit)**, **cụm ký tự (grapheme cluster)**, **glyph** và **cột terminal**.
2. Giải thích vì sao một ký tự tiếng Việt hay emoji có thể chiếm nhiều byte trong UTF-8.
3. Hiểu hai chuỗi có vẻ ngoài giống nhau nhưng có số code point hoặc byte khác nhau, ví dụ `é` và `e + dấu sắc kết hợp`.
4. Phân biệt UTF-8, UTF-16LE và mã hóa legacy, đồng thời nhận ra BOM, LF và CRLF ở mức byte.
5. Biết ý nghĩa thực tế của `LC_CTYPE`, `LANG`, `LC_ALL`, `locale charmap` đối với xử lý văn bản trên Unix.
6. Dùng `printf`, `wc -c`, `wc -m`, `od` và `iconv` để điều tra mà không làm hỏng dữ liệu gốc.
7. Tránh nhầm `$` + expansion đếm ký tự trong Bash với độ rộng hiển thị của terminal.
8. Phân biệt `.Length` của PowerShell/.NET (UTF-16 code units) với số byte UTF-8 và số grapheme clusters.
9. Hiểu vì sao `chcp`, font, terminal, file encoding và PowerShell output encoding là những lớp khác nhau.
10. Viết script tự động hóa xử lý tên file, output, log và dữ liệu Unicode an toàn, có kiểm tra lỗi giải mã.

**Phạm vi:** Ví dụ trong shell là để quan sát hành vi, không chỉnh locale toàn máy, không thay encoding của file thật và không thực hiện chuyển mã trên dữ liệu duy nhất chưa sao lưu. Kết quả độ rộng chữ/emoji có thể khác giữa terminal và phiên bản thư viện Unicode.

## 2. Sáu tầng của văn bản: từ byte tới hình ảnh

Hình dung dòng chữ trong file đi qua các lớp:

~~~text
File / pipe / network:
  [E1] [BA] [AF]                     <-- các byte UTF-8
        |
        | decode UTF-8
        v
  U+1EAF                              <-- Unicode code point "ắ"
        |
        | segmentation / composition
        v
  grapheme cluster "ắ"                <-- một đơn vị người đọc cảm nhận
        |
        | text shaping / font
        v
  glyph được vẽ                     <-- hình dạng trên màn hình
        |
        | terminal layout
        v
  các ô/cột hiển thị                 <-- phụ thuộc renderer/terminal
~~~

Không phải trường hợp nào cũng đi một-một qua từng tầng. Một grapheme có thể gồm **nhiều code points**, có thể được font vẽ bằng **một hoặc nhiều glyphs**, và chiếm **số cột terminal** không bằng số byte.

### 2.1. Bit và byte

- **Bit** là đơn vị 0 hoặc 1.
- Một **byte** trên hệ thống phổ biến ngày nay gồm 8 bit, biểu diễn giá trị từ 0 đến 255.
- File, pipe, socket và nhiều API I/O vận chuyển một **dãy byte**. Tự các byte không chỉ ra “đây là tiếng Việt” hay “đây là emoji”.
- Một byte `0xE1` chỉ có ý nghĩa khi được giải mã trong đúng encoding và đúng vị trí của chuỗi byte.

### 2.2. Character, code point và code unit

Từ “ký tự” (*character*) thường được dùng theo nhiều nghĩa. Trong lập trình, cần nói cụ thể:

| Khái niệm | Ý nghĩa chính | Ví dụ |
|---|---|---|
| **Unicode code point** | Vị trí trong không gian mã Unicode, viết `U+...`. | `U+1EAF` là chữ `ắ` dựng sẵn. |
| **Unicode scalar value** | Code point hợp lệ để mã hóa UTF-8; không gồm dải surrogate U+D800–U+DFFF. | `U+1F600`. |
| **Code unit** | Đơn vị lưu một encoding cụ thể. | UTF-16 dùng code unit 16 bit; emoji ngoài BMP thường cần hai unit. |
| **Grapheme cluster** | Đơn vị người đọc thường cảm nhận là một ký tự. | `e` cùng dấu sắc kết hợp được cảm nhận là `é`. |
| **Glyph** | Hình dáng được font/text renderer vẽ. | Dấu, ligature hoặc emoji được render. |
| **Terminal display cell** | Ô hiển thị trong layout dạng lưới của terminal. | Chữ Latin thường 1 ô; nhiều emoji thường 2 ô. |

**Không có một phép `length` chung** chính xác cho tất cả khái niệm này. Khi thấy “độ dài chuỗi = 5”, hãy hỏi: 5 **byte**, 5 **UTF-16 code units**, 5 **code points**, 5 **grapheme clusters** hay 5 **display columns**?

### 2.3. Unicode không phải một encoding cụ thể

**Unicode** là hệ thống mã hóa ký tự theo code points và các quy tắc liên quan. **UTF-8** và **UTF-16** là những cách biểu diễn văn bản Unicode thành code units/bytes.

Đối với cùng code point `U+1EAF`, UTF-8 ghi ba byte `E1 BA AF`, còn UTF-16LE ghi hai byte `AF 1E` (không tính BOM). Cả hai có thể được giải mã thành **cùng một ký tự Unicode**, nhưng dữ liệu byte **không giống nhau**.

### 2.4. Ký tự người dùng nhìn thấy không đồng nghĩa code point

Chuỗi `e` theo sau bởi **combining acute accent** `U+0301` có hai code points:

~~~text
U+0065  LATIN SMALL LETTER E
U+0301  COMBINING ACUTE ACCENT
                    |
                    v
                   é       (thường hiển thị thành một chữ có dấu)
~~~

Trong khi đó chữ `é` dựng sẵn là **một** code point `U+00E9`. Cả hai thường hiển thị giống nhau, nhưng dãy byte, số code points và so sánh bằng byte **khác**.

### 2.5. Glyph không phải đơn vị có thể dùng để cắt chuỗi

Font có thể kết hợp hai ký tự thành một ligature, đặt dấu ở vị trí đặc biệt hoặc thay các emoji thành hình được thiết kế riêng. Một code point cũng có thể cần font fallback mới có hình để vẽ.

**Không đếm glyph bằng số code point**, và **không cắt chuỗi theo glyph**: glyph là kết quả của quá trình render, không phải một cấu trúc cố định của byte stream.

## 3. UTF-8 biểu diễn code point thành một đến bốn byte

Trong UTF-8 hợp lệ, mỗi Unicode scalar value được biểu diễn bằng **1–4 byte**:

| Phạm vi code point | Độ dài UTF-8 | Ví dụ |
|---|---:|---|
| U+0000–U+007F (ASCII) | 1 byte | `A`, số 7, space, LF. |
| U+0080–U+07FF | 2 byte | `é` (U+00E9). |
| U+0800–U+FFFF, trừ surrogate | 3 byte | `ắ` (U+1EAF), nhiều ký tự châu Á. |
| U+10000–U+10FFFF | 4 byte | `😀` (U+1F600). |

### 3.1. Ví dụ chính xác ở mức byte

| Chuỗi | Code points | UTF-8 bytes (hex) | Tổng byte |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| `é` dựng sẵn | U+00E9 | `C3 A9` | 2 |
| `e` + U+0301 | U+0065, U+0301 | `65 CC 81` | 3 |
| `ắ` dựng sẵn | U+1EAF | `E1 BA AF` | 3 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |
| `👩‍💻` | U+1F469, U+200D, U+1F4BB | `F0 9F 91 A9 E2 80 8D F0 9F 92 BB` | 11 |

**Quan sát:** Emoji `👩‍💻` thường được người dùng nhìn như một biểu tượng, nhưng gồm ba code points, năm UTF-16 code units và **11 byte** trong UTF-8.

### 3.2. Vì sao UTF-8 không phải “mỗi ký tự đúng một byte”?

UTF-8 giữ các ký tự ASCII cơ bản ở một byte để tương thích với nhiều công cụ cũ, nhưng mở rộng dần đến bốn byte để biểu diễn toàn bộ Unicode scalar values. Vì vậy file văn bản tiếng Việt có thể nhiều byte hơn số chữ người đọc nhìn thấy.

Độ dài byte không đủ để ước lượng số từ, số chữ, kích thước cột hay số ký tự để nhập liệu.

### 3.3. UTF-8, UTF-16 và UTF-16LE khác nhau

| Encoding | Đơn vị chính | Đặc tính quan trọng |
|---|---|---|
| UTF-8 | Byte 8 bit | ASCII dùng 1 byte; scalar value dùng 1–4 byte; không phụ thuộc byte order. |
| UTF-16 | Code unit 16 bit | Code point ngoài BMP dùng **surrogate pair** gồm 2 units; byte order phải được xác định. |
| UTF-16LE | UTF-16 lưu byte thấp trước | `A` thành `41 00` nếu không có BOM. |
| UTF-16BE | UTF-16 lưu byte cao trước | `A` thành `00 41` nếu không có BOM. |
| Windows legacy code pages | Tùy code page | Không đảm bảo biểu diễn mọi ký tự Unicode, dễ mất dữ liệu khi chuyển mã. |

**UTF-16 không có nghĩa mọi code point dài đúng hai byte**: ký tự ngoài BMP cần bốn byte (hai UTF-16 code units). Và **UTF-16 code unit không nhất thiết là một ký tự hiển thị**.

## 4. Grapheme cluster: ký tự mà người dùng thường cảm nhận

### 4.1. Một grapheme có thể gồm nhiều code points

Unicode quy định cách **phân đoạn grapheme** (grapheme cluster boundaries). Trong nhiều giao diện, khi người dùng nhấn Backspace hoặc di chuyển con trỏ theo ký tự, ứng dụng hướng tới đơn vị **grapheme**, không phải từng byte.

| Nội dung | Code points | Số grapheme *thường gặp* | Giải thích |
|---|---:|---:|---|
| `A` | 1 | 1 | Chữ ASCII. |
| `é` dựng sẵn | 1 | 1 | U+00E9. |
| `e` + U+0301 | 2 | 1 | Chữ cơ sở và dấu kết hợp. |
| `🇻🇳` | 2 | 1 | Hai regional indicator code points tạo cờ. |
| `👩‍💻` | 3 | 1 | Chuỗi emoji có zero width joiner (ZWJ). |

Số grapheme có thể khác khi dùng thư viện Unicode cũ hoặc không hỗ trợ đầy đủ các quy tắc emoji mới. Một “grapheme” cũng không đồng nghĩa một **ô terminal**.

### 4.2. Dấu tiếng Việt dạng dựng sẵn và dạng kết hợp

Một từ tiếng Việt có thể được tạo bằng các cách mã hóa Unicode khác nhau:

~~~text
ắ dựng sẵn:
   U+1EAF

a + dấu breve + dấu sắc:
   U+0061 U+0306 U+0301

Người đọc thường nhìn thấy:
   "ắ" và "ắ"

Nhưng byte sequence, số code points và length theo code units khác nhau.
~~~

Đây là lý do không nên dùng **đếm byte** để cắt tối đa “10 chữ” trong form nhập tên hoặc text UI. Một giới hạn hợp lý phải ghi rõ đang giới hạn **dung lượng byte truyền tải** hay **số ký tự người dùng cảm nhận**.

### 4.3. ZWJ và emoji sequence

U+200D (ZERO WIDTH JOINER) có thể nối những emoji thành một sequence. Ví dụ `👩‍💻` chứa:

~~~text
U+1F469  WOMAN
U+200D   ZERO WIDTH JOINER
U+1F4BB  PERSONAL COMPUTER
~~~

Trong terminal có hỗ trợ, nó thường trông như một emoji duy nhất. Trên renderer không hỗ trợ, có thể hiện thành hai hình rời hoặc glyph thay thế. **Byte không thay đổi chỉ vì cách render khác.**

### 4.4. Phân đoạn Unicode không bất biến theo phiên bản

Quy tắc grapheme cluster, dữ liệu emoji, text shaping và font support thay đổi theo phiên bản Unicode/OS/runtime. Nếu sản phẩm cần giới hạn grapheme chính xác, kiểm thử bằng thư viện segmentation có **phiên bản được xác định** thay vì tự đếm dấu kết hợp hoặc ZWJ bằng vài câu `if`.

## 5. Unicode normalization: nhìn giống nhau chưa chắc byte giống nhau

### 5.1. NFC và NFD

Unicode có các dạng chuẩn hóa như:

- **NFC:** Chuẩn hóa theo dạng canonical composition khi có thể; `e` + U+0301 thường trở thành `é`.
- **NFD:** Canonical decomposition; `é` thường tách thành `e` + U+0301.
- **NFKC/NFKD:** Có thêm **compatibility equivalence**, có thể thay đổi cách biểu diễn mang ý nghĩa định dạng; không tự dùng để thay đổi dữ liệu người dùng nếu chưa có hợp đồng rõ.

Ví dụ với đúng cùng nội dung “é”:

~~~text
NFC:    U+00E9               UTF-8: C3 A9
NFD:    U+0065 U+0301        UTF-8: 65 CC 81
~~~

Hai dãy byte khác nhau, và so sánh ordinal raw string có thể trả khác nhau. Một số hệ thống có cơ chế so sánh chuẩn hóa riêng, nhưng **không thể giả định mọi API, filesystem hoặc database tự chuẩn hóa**.

### 5.2. Encoding không tự động normalization

**Encode sang UTF-8 không tự động đưa chuỗi về NFC.** UTF-8 chỉ quy định cách biến mỗi Unicode scalar value thành byte. Nếu dữ liệu trước khi encode là dãy `U+0065 U+0301`, UTF-8 vẫn lưu hai code points đó trừ khi chương trình thực hiện normalization riêng.

Điều này quan trọng khi:

1. So sánh tên file có dấu.
2. Tìm kiếm text trong file.
3. Tính hash từ nội dung.
4. Tạo key trong database/cache.
5. Kiểm tra chữ ký dữ liệu và giao thức có canonicalization.

Không tự normalize nội dung làm đầu vào cho **chữ ký số, hash đã công bố hoặc giao thức byte-exact**: thay đổi byte sẽ làm thay đổi kết quả. Khi cần canonicalization, phải thống nhất ở **ranh giới dữ liệu**, có kiểm thử và không phá bản gốc.

### 5.3. Locale-sensitive comparison là một câu chuyện khác

Chuẩn hóa Unicode (NFC/NFD), so sánh ordinal byte/codepoint, và sắp xếp theo **locale** là **ba tầng khác nhau**. Hai tên nhìn giống nhau có thể bằng nhau theo một cách so sánh ngôn ngữ nhưng khác nhau theo byte. Ngược lại, hai chuỗi cùng dạng normalization vẫn có thể được sort khác nhau trong các locale khác nhau.

## 6. Số cột terminal không phải độ dài chuỗi

### 6.1. Mô hình terminal dạng lưới

Nhiều terminal bố trí màn hình theo **cột ký tự**. Một ký tự Latin đơn giản thường rộng một ô, nhiều ký tự East Asian wide hoặc emoji thường rộng hai ô. Combining mark thường không thêm cột, nhưng điều này phụ thuộc terminal, font và Unicode width table.

~~~text
Cột:   1 2 3 4 5 6 7 8 ...
        A B C                       ba ô (thường)
        [漢]                        hai ô (thường)
        [😀]                        hai ô (thường)
~~~

**Không có công thức phổ quát:** số cột = số Unicode code points. Terminal có thể xử lý emoji ZWJ, East Asian ambiguous width, ký tự điều khiển và font fallback theo cách khác nhau.

### 6.2. Dấu kết hợp thường có width 0, nhưng cả cụm không width 0

Với `e` + U+0301, glyph cơ sở chiếm cột, dấu sắc được vẽ thêm ở trên chữ cơ sở. Nếu lấy tổng width từng code point một cách sơ sài, bạn vẫn có thể sai với emoji ZWJ hoặc các quy tắc cụm.

**Grapheme count cũng không phải display width:** một grapheme emoji có thể chiếm hai cột; một grapheme Latin thường một cột.

### 6.3. Tab không có width cố định

Byte `09` là TAB. Nó thường di chuyển con trỏ tới **tab stop tiếp theo**, nên số cột nó “chiếm” phụ thuộc **vị trí hiện tại** và cách terminal cấu hình tab stops. `\t` không có nghĩa lúc nào cũng bằng bốn hoặc tám dấu cách.

Tương tự `\r` (carriage return), `\b` (backspace) và control sequences có thể **di chuyển con trỏ**. Khi gặp chúng, khái niệm “độ dài hiển thị” không thể tính chỉ từ codepoint count.

### 6.4. ANSI escape sequences mang byte nhưng thường không vẽ chữ

Một chương trình có thể in mã màu:

~~~text
ESC [ 3 1 m   RED   ESC [ 0 m
^^^^^^^^^^^         ^^^^^^^^^
đổi màu              đặt lại style
~~~

Các ký tự ESC, dấu ngoặc, chữ số và `m` có trong byte stream, nhưng terminal hỗ trợ ANSI sẽ dùng chúng để **đổi màu**, không hiển thị thành cột chữ. Vì vậy kết quả đếm byte/character có thể lớn hơn nhiều so với số chữ `RED` nhìn thấy.

### 6.5. Font và glyph fallback

Không thấy một emoji đẹp không có nghĩa dữ liệu đã mất: terminal có thể dùng font thiếu glyph hoặc thiếu shaping. Ngược lại, thấy ký hiệu “�” có thể do **giải mã đã thay byte lỗi**, khác với việc thiếu font hiển thị một code point hợp lệ.

Khi debug, kiểm tra **byte nguồn** trước; tiếp theo là encoding, Unicode code points, cuối cùng mới tới renderer/font.

## 7. Locale trên Unix: encoding không nằm riêng trong file

### 7.1. Environment locale ảnh hưởng cách chương trình diễn giải text

Trên POSIX/Unix, locale là tập thiết lập ngôn ngữ và khu vực. Các biến thường gặp:

| Biến | Vai trò |
|---|---|
| `LANG` | Giá trị locale mặc định cho những nhóm chưa được override. |
| `LC_CTYPE` | Phân loại ký tự và xử lý ký tự nhiều byte; liên quan số ký tự được tiện ích nhận diện. |
| `LC_COLLATE` | Thứ tự sắp xếp, range/pattern tùy tiện ích. |
| `LC_MESSAGES` | Ngôn ngữ thông báo chẩn đoán trên các công cụ hỗ trợ. |
| `LC_NUMERIC` | Cách biểu diễn số (ví dụ dấu thập phân) trong các API/tiện ích thích hợp. |
| `LC_TIME` | Định dạng ngày, tháng trong chương trình có hỗ trợ. |
| `LC_ALL` | Override toàn bộ các nhóm locale cho process. |

Ưu tiên tổng quát cho một nhóm như `LC_CTYPE` thường là:

~~~text
LC_ALL (nếu đặt)
   > LC_CTYPE (nếu đặt)
       > LANG
           > locale mặc định của chương trình/hệ thống
~~~

Không cần thay locale toàn máy để thử bài. Dùng **environment assignment chỉ cho một command** hoặc subshell riêng.

### 7.2. Quan sát locale trong terminal hiện tại

~~~sh
locale
locale charmap
printf 'LANG=<%s> LC_CTYPE=<%s> LC_ALL=<%s>\n' \
    "${LANG-}" "${LC_CTYPE-}" "${LC_ALL-}"
~~~

`locale charmap` báo tên character encoding của locale đang áp dụng, ví dụ `UTF-8` hoặc một tên tương đương. Nếu hệ không cài tiện ích `locale`, hai lệnh đầu có thể không chạy; đừng coi đó là bằng chứng file không chứa Unicode.

### 7.3. Locale C/POSIX thường hướng byte/ASCII

~~~sh
LC_ALL=C locale charmap
~~~

Ở nhiều hệ Unix, lệnh cho kết quả kiểu `ANSI_X3.4-1968` hoặc `US-ASCII`. Nó cho biết môi trường C locale dùng bảng ký tự hạn chế, không có nghĩa byte UTF-8 trong file đã tự biến mất.

Sử dụng `LC_ALL=C` để yêu cầu xử lý xác định theo byte trong nhiều tiện ích, ví dụ so sánh dữ liệu giao thức chỉ dùng ASCII; không dùng nó khi thực sự muốn đếm **Unicode characters** của tiếng Việt.

### 7.4. Không giả định C.UTF-8 có mặt ở mọi máy

Một số môi trường Linux có locale `C.UTF-8` hoặc `en_US.UTF-8`, nhưng tên và danh sách locale đã cài đặt **khác nhau giữa OS/image**. Trước khi đặt một locale cụ thể trong CI:

~~~sh
locale -a
~~~

Nếu image tối giản không có tên locale muốn dùng, lệnh có thể báo warning, và các phép đếm chữ có dấu cho kết quả khác. Hãy xác định locale được môi trường thật hỗ trợ, thay vì đặt tên locale theo suy đoán.

### 7.5. LC_CTYPE và LANG không phải quy tắc giải mã mọi chương trình

Ứng dụng có thể tự quy định input encoding là UTF-8 **không phụ thuộc locale**, hoặc có option `--encoding` riêng. Ngược lại, một số tiện ích Unix dùng locale để quyết định byte sequence nào là “ký tự”.

Do đó:

- **File encoding** là cách dữ liệu được ghi ra byte.
- **Locale** là chính sách môi trường mà chương trình có thể tham khảo.
- **Terminal encoding** là cách terminal giao tiếp text bytes, cũng cần nhất quán.
- **Font/rendering** quyết định cách code points hiện trên màn hình.

Chỉnh một trong bốn lớp không tự sửa tất cả những lớp còn lại.

## 8. POSIX shell: đếm byte và ký tự bằng wc

### 8.1. wc -c đếm byte

~~~sh
printf '%s' 'é' | wc -c
~~~

Trong môi trường đã nhập lệnh bằng UTF-8, kết quả về số là:

~~~text
2
~~~

`printf '%s'` tránh tự thêm newline. Nếu dùng `echo`, newline cuối dòng thường cộng **một byte** (LF) hoặc nhiều hơn tùy ngữ cảnh, khiến phép đo không còn chỉ dành cho phần text cần đếm.

### 8.2. wc -m đếm ký tự theo locale

~~~sh
printf '%s' 'é' | wc -m
~~~

Trong locale hỗ trợ UTF-8 và dữ liệu hợp lệ, kết quả thông thường:

~~~text
1
~~~

`wc -m` đếm những **characters được nhận diện theo locale** — với input UTF-8 hợp lệ, thường tương ứng Unicode code points. Nó **không đếm grapheme clusters**.

### 8.3. Cùng byte, đổi locale, số ký tự có thể đổi

~~~sh
printf '%s' 'é' | LC_ALL=C wc -m
~~~

Trong C locale byte-oriented thông thường, số ký tự có thể thành:

~~~text
2
~~~

Điểm mấu chốt là **byte không đổi**: lệnh `printf` vẫn phát hai byte UTF-8, nhưng `wc -m` diễn giải chúng theo `LC_CTYPE` của chính process `wc`. Nếu dữ liệu chứa byte không hợp lệ theo locale, tiện ích có thể bỏ qua hoặc xử lý khác; **không suy máy móc rằng wc -m luôn bằng wc -c ở mọi implementation**.

### 8.4. wc -l đếm newline, không phải số dòng trực giác

~~~sh
printf '%s' 'hello' | wc -l
printf 'hello\n' | wc -l
~~~

Output theo thứ tự:

~~~text
0
1
~~~

`wc -l` thường đếm **số ký tự newline**; file có một dòng cuối không kết thúc bằng LF vẫn có thể được người đọc coi là một dòng, nhưng `wc -l` trả `0`. Không dùng `wc -l` làm phép đếm ký tự.

### 8.5. Độ dài parameter expansion của Bash khác byte count

Trong Bash:

~~~bash
text='é'
printf 'bash-length=%s\n' "${#text}"
printf '%s' "$text" | wc -c
printf '%s' "$text" | wc -m
~~~

Với Bash và locale UTF-8, cú pháp `$` + `{#text}` thường trả `1` cho một Unicode code point, trong khi `wc -c` trả `2`. Với `LC_ALL=C`, phép đo của Bash có thể dựa trên byte thay vì Unicode character.

**Cẩn trọng về phiên khởi động:** Locale ảnh hưởng cách Bash và utility phân tích ký tự; cách chắc chắn là chạy một Bash **con** với locale được set **trước khi khởi chạy**, thay vì chỉnh `LC_ALL` tùy ý giữa một script phức tạp đang chạy.

### 8.6. printf phù hợp hơn echo cho thí nghiệm

`echo` có những khác biệt lịch sử về `-n`, backslash escape, newline, giữa shell và môi trường. Khi cần byte chính xác, hãy dùng:

~~~sh
printf '%s' "$text"
printf '%s\n' "$text"
~~~

Lệnh đầu **không thêm newline**; lệnh sau thêm `\n`. Nếu muốn tạo byte NUL để khảo sát bằng pipe, có thể dùng `printf '\000'`, nhưng **không cố lưu byte NUL vào shell variable**: shell variables thông thường không biểu diễn an toàn chuỗi chứa NUL.

## 9. Đọc byte thô bằng od: không đoán từ màn hình

### 9.1. od -An -tx1 cho byte hex

~~~sh
printf '%s' 'é' | od -An -tx1
~~~

Output điển hình (khoảng trắng do `od` định dạng):

~~~text
 c3 a9
~~~

`od` quan sát các **byte**, không tự giải mã thành Unicode. Nó hữu ích khi terminal hiển thị ký tự thay thế, dấu hỏi hoặc chuỗi chữ bị lỗi.

### 9.2. So sánh hai cách biểu diễn é

~~~sh
# Chữ dựng sẵn:
printf '%s' 'é' | od -An -tx1

# Chữ e và dấu sắc kết hợp:
printf 'e\0314\0201' | od -An -tx1
~~~

Kết quả dự kiến khi chuỗi chữ dựng sẵn được truyền dưới dạng UTF-8:

~~~text
 c3 a9
 65 cc 81
~~~

Lệnh `printf 'e\0314\0201'` dùng escape POSIX `\0ddd` để phát hai byte octal `314` = `CC`, `201` = `81`; do đó không phụ thuộc một ký tự dấu kết hợp vô hình trong editor.

### 9.3. od không tự nói byte thuộc encoding nào

Dãy `C3 A9` là UTF-8 hợp lệ cho `é`. Nếu đọc chúng bằng Windows-1252 hoặc Latin-1, màn hình có thể thành `Ã©`. `od` cho biết byte gốc, còn encoding đúng phải đến từ **giao thức, metadata, cấu hình hoặc hợp đồng nguồn dữ liệu**, không chỉ từ cách một lần hiển thị.

Không thử ngẫu nhiên nhiều encoding rồi ghi đè file nguồn khi chưa rõ nguồn gốc byte.

## 10. wc -L và độ rộng terminal: dùng đúng giới hạn

### 10.1. wc -L là một tiện ích mở rộng GNU

GNU Coreutils hỗ trợ:

~~~sh
printf '%s\n' 'abc' | wc -L
~~~

Kết quả thông thường:

~~~text
3
~~~

GNU `wc -L` trả **độ rộng hiển thị lớn nhất theo cột** của các dòng, dựa vào locale và các giả định của chính GNU wc (chẳng hạn tab stops cách nhau tám cột). Đây **không phải tùy chọn portable POSIX**, và không có cam kết khớp renderer của mọi terminal.

### 10.2. Vì sao không dùng wc -L để đếm graphemes?

Với ký tự East Asian wide, combining marks, emoji ZWJ, ANSI escapes và version Unicode khác nhau, thuật toán width của `wc` không nhất thiết đồng nhất với terminal thật. Nó còn phải xử lý tab, CR và backspace ở mức cột.

Nếu cần căn bảng text đơn giản trên môi trường GNU có locale đã được pin, `wc -L` có thể là một chỉ báo. Nếu cần layout giao diện Unicode chính xác, phải dùng thư viện width/grapheme phù hợp với **terminal đích**, không chỉ gọi `wc -L`.

### 10.3. Thí nghiệm với ANSI color

~~~sh
printf '\033[31mRED\033[0m' | wc -c
~~~

Kết quả dự kiến là `12` byte (mã mở màu 5 byte + `RED` 3 byte + mã reset 4 byte), trong khi terminal hỗ trợ escape sequence thường chỉ vẽ ba chữ `RED`.

Không coi output `wc -L` của chuỗi có ANSI sequences là chuẩn kiểm chứng màu/width của renderer. Nếu log được parse bằng máy, nên **tắt ANSI color từ chương trình xuất** thay vì tự xóa byte ESC bằng regex không an toàn.

### 10.4. Tab, ký tự điều khiển và terminal wrapping

| Thành phần | Có byte trong stream? | Có code point? | Tác động tới terminal |
|---|---|---|---|
| ASCII `A` | Có: `41` | Có: U+0041 | Thường một ô. |
| TAB | Có: `09` | Có: U+0009 | Nhảy tới tab stop. |
| LF | Có: `0A` | Có: U+000A | Xuống dòng. |
| CR | Có: `0D` | Có: U+000D | Trở về đầu dòng ở nhiều terminal. |
| ANSI `ESC[31m` | Có nhiều byte | Có các ký tự escape/control | Đổi màu/thuộc tính, thường không vẽ chữ. |
| Combining mark | Có byte trong UTF-8 | Có code point | Thường vẽ chồng lên ký tự cơ sở. |

Khi terminal tự **wrap** vì hết chiều ngang, số dòng hiển thị có thể lớn hơn số newline trong byte stream. Do đó `wc -l` cũng không đo “số dòng trên màn hình”.

## 11. Byte-order mark, LF/CRLF và những byte không nhìn thấy

### 11.1. BOM có thể xuất hiện trước ký tự đầu tiên

Một số file Unicode có **byte-order mark (BOM)**:

| Dạng | Bytes đầu file |
|---|---|
| UTF-8 có BOM | `EF BB BF`. |
| UTF-16LE có BOM | `FF FE`. |
| UTF-16BE có BOM | `FE FF`. |

UTF-8 không cần byte order, vì vậy BOM không có tác dụng chọn endian cho UTF-8. Trong một số môi trường BOM UTF-8 được dùng như signature; trong những môi trường Unix khác, nó có thể bị coi là ký tự U+FEFF tại đầu input và gây lỗi parse shebang, CSV header hoặc key.

### 11.2. LF và CRLF không giống nhau ở mức byte

~~~text
Text: "A" + line break

Unix LF:
  41 0A               (2 bytes)

Windows CRLF:
  41 0D 0A            (3 bytes)

Text UTF-8 BOM + A + LF:
  EF BB BF 41 0A      (5 bytes)
~~~

Cả ba có thể được editor hiển thị thành **một dòng chữ A rồi xuống dòng**, nhưng số byte khác. Các công cụ đếm byte, checksum và diff nhị phân nhận ra sự khác biệt.

### 11.3. NUL không phải ký tự rỗng

Byte `00` là NUL. Nó **không giống một chuỗi độ dài 0**:

~~~text
empty byte sequence:   (không có byte nào)
one NUL byte:          00
empty string:          dữ liệu có thể được lưu độ dài = 0
NUL character:         dữ liệu có byte 00 trong UTF-8/ASCII
~~~

Trong nhiều Unix shell, biến shell không thể giữ NUL như một ký tự bình thường. Trong một số C API, NUL là ký hiệu **kết thúc chuỗi**. Cần phân biệt data bytes, chuỗi trong runtime và quy tắc truyền command-line arguments.

### 11.4. Không suy rằng file trông như text chắc chắn là UTF-8

Các byte `FF FE` ở đầu file có thể gợi ý UTF-16LE với BOM, nhưng không phải bằng chứng tuyệt đối trong dữ liệu không rõ định dạng. Với file **không BOM**, việc xác định encoding có thể bất định; hãy dùng nguồn dữ liệu hoặc metadata.

### 11.5. Line ending là thuộc tính byte, không phải địa lý

Một file trên Windows có thể dùng LF, và một file trên Unix có thể chứa CRLF. Editor, Git, formatter, network protocol hoặc thư viện có thể đổi newline khi ghi. Đừng tự suy từ **hệ điều hành đang mở file** rằng file chắc chắn có newline tương ứng.

Không sửa line endings trên file dùng cho **chữ ký số, kiểm tra hash, protocol binary hoặc script nhạy với byte** nếu chưa hiểu hợp đồng.

## 12. Đọc, giải mã và chuyển mã không phải cùng một thao tác

### 12.1. Ba việc khác nhau

~~~text
read raw bytes     ->  0xC3 0xA9                 (không cần biết encoding)
decode UTF-8       ->  code point U+00E9        (cần encoding đúng)
encode UTF-16LE    ->  0xE9 0x00                 (tạo byte output mới)
~~~

Nếu chọn sai encoding khi decode, chương trình có thể hiện ký tự lạ dù **byte gốc hoàn toàn đúng**. Nếu decoder dùng replacement fallback, byte không hợp lệ có thể bị thay bằng `U+FFFD` — ký hiệu thay thế `�` — và thông tin ban đầu mất đi trong chuỗi đã giải mã.

### 12.2. Chuyển mã bằng iconv

Trên Unix, `iconv` hỗ trợ chuyển giữa một số encodings:

~~~sh
# Ví dụ cú pháp, CHƯA yêu cầu chạy trên file có thật:
# iconv -f UTF-16LE -t UTF-8 source.txt > converted.txt
~~~

`-f` là **from encoding**; `-t` là **to encoding**. Chỉ chuyển khi xác định encoding nguồn, đích và có kế hoạch kiểm tra output. Một số tiện ích có option `//TRANSLIT` hay `//IGNORE` nhưng không portable và có thể làm mất hoặc thay chữ.

### 12.3. Thí nghiệm không tạo file

Nếu `iconv` đã có sẵn, thử với dữ liệu UTF-8 hợp lệ:

~~~sh
printf '%s' 'é' |
    iconv -f UTF-8 -t UTF-16LE |
    od -An -tx1
~~~

Kết quả thường là:

~~~text
 e9 00
~~~

Thao tác chuyển mã **không thay code point Unicode**, nhưng thay byte biểu diễn. Nếu công cụ `iconv` không có trong image tối giản, có thể bỏ qua lab tùy chọn; đừng cài/chạy thêm phần mềm quản trị chỉ vì bài học này.

### 12.4. Khi nào nên báo lỗi thay vì thay ký tự?

Nếu chương trình xử lý cấu hình, đường dẫn, mã định danh, JSON hoặc dữ liệu dùng cho hash/chữ ký, gặp byte invalid UTF-8 nên **báo lỗi và giữ byte gốc** thay vì lặng lẽ thay bằng `�`. Với UI hiển thị, replacement có thể chấp nhận được theo hợp đồng, nhưng cần biết dữ liệu đã mất thông tin.

### 12.5. Double encoding và mojibake

Một lần giải mã sai có thể tạo chuỗi `Ã©` từ byte UTF-8 `C3 A9`. Nếu chuỗi sai ấy được encode UTF-8 thêm lần nữa, byte output lại thay đổi. Đây không phải lỗi font đơn giản.

Quy trình điều tra:

1. Xác định byte đang lưu/được truyền **thật sự**.
2. Xác định encoding mà chương trình nguồn **đã dùng**.
3. Xác định decoder mà chương trình đích **đã dùng**.
4. Đọc xem có bước ghi/encode lại chuỗi đã bị sai hay không.
5. Kiểm tra trên dữ liệu mẫu; không ghi đè file duy nhất.

## 13. PowerShell và .NET: String.Length không phải byte count

### 13.1. String trong .NET dựa trên UTF-16 code units

PowerShell dùng `System.String` của .NET cho chuỗi text. `$text.Length` trả số **UTF-16 code units**, không phải số byte UTF-8.

~~~powershell
$ascii = 'A'
$accented = [string][char]0x00E9
$emoji = [char]::ConvertFromUtf32(0x1F600)

Write-Output ('A length={0}' -f $ascii.Length)
Write-Output ('é length={0}' -f $accented.Length)
Write-Output ('emoji length={0}' -f $emoji.Length)
~~~

Kết quả:

~~~text
A length=1
é length=1
emoji length=2
~~~

`U+1F600` là code point ngoài BMP, được UTF-16 biểu diễn bằng **surrogate pair** nên `.Length` là 2, dù người dùng thường nhìn thấy **một emoji**.

### 13.2. Đếm số byte UTF-8 bằng Encoding

~~~powershell
$text = [char]::ConvertFromUtf32(0x1F600)
$byteCount = [System.Text.Encoding]::UTF8.GetByteCount($text)

Write-Output ('utf16-units={0}' -f $text.Length)
Write-Output ('utf8-bytes={0}' -f $byteCount)
~~~

Kết quả:

~~~text
utf16-units=2
utf8-bytes=4
~~~

`GetByteCount()` **mô phỏng encoding UTF-8 từ chuỗi hiện có**; nó không đo số byte gốc của file nếu file dùng encoding khác hoặc dữ liệu đã bị decode sai.

### 13.3. Xem byte hex trong PowerShell

~~~powershell
$s = [string][char]0x00E9
$bytes = [System.Text.Encoding]::UTF8.GetBytes($s)

$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
Write-Output $hex
~~~

Output:

~~~text
C3 A9
~~~

Ở đây byte được tạo trong bộ nhớ từ string `é`, không sửa file. Nếu cần xem file **đang lưu thật**, phải dùng API đọc raw bytes, không chỉ lấy text bằng `Get-Content` rồi encode lại.

### 13.4. Hai chuỗi nhìn giống nhau trong .NET

~~~powershell
$nfc = [string][char]0x00E9
$nfd = 'e' + [char]0x0301

Write-Output ('nfc utf16-units={0} utf8-bytes={1}' -f
    $nfc.Length, [Text.Encoding]::UTF8.GetByteCount($nfc))

Write-Output ('nfd utf16-units={0} utf8-bytes={1}' -f
    $nfd.Length, [Text.Encoding]::UTF8.GetByteCount($nfd))

Write-Output ('ordinal-equal={0}' -f
    [string]::Equals($nfc, $nfd, [StringComparison]::Ordinal))
~~~

Kết quả:

~~~text
nfc utf16-units=1 utf8-bytes=2
nfd utf16-units=2 utf8-bytes=3
ordinal-equal=False
~~~

Mặc dù hai chuỗi thường hiển thị như `é`, dãy code units khác nhau nên ordinal comparison cho kết quả `False`.

### 13.5. Normalize trước khi so sánh khi hợp đồng cho phép

~~~powershell
$nfc = [string][char]0x00E9
$nfd = 'e' + [char]0x0301

$normalizedA = $nfc.Normalize([Text.NormalizationForm]::FormC)
$normalizedB = $nfd.Normalize([Text.NormalizationForm]::FormC)

Write-Output ('equal-after-NFC={0}' -f
    [string]::Equals($normalizedA, $normalizedB, [StringComparison]::Ordinal))
~~~

Kết quả:

~~~text
equal-after-NFC=True
~~~

Không tự normalize dữ liệu đang dùng làm hash, chữ ký, khóa giao thức hay input được định nghĩa **byte-exact**.

## 14. Đếm text elements: StringInfo không phải độ rộng màn hình

### 14.1. .NET StringInfo phân đoạn text elements

`[System.Globalization.StringInfo]` có API để duyệt các **text elements** gần với grapheme clusters:

~~~powershell
function Get-TextElementCount {
    param([Parameter(Mandatory = $true)][string]$Text)

    $enumerator = [Globalization.StringInfo]::GetTextElementEnumerator($Text)
    $count = 0

    while ($enumerator.MoveNext()) {
        $count++
    }

    return $count
}

$precomposed = [string][char]0x00E9
$decomposed = 'e' + [char]0x0301

Write-Output (Get-TextElementCount -Text $precomposed)
Write-Output (Get-TextElementCount -Text $decomposed)
~~~

Kết quả với hai biểu diễn của `é`:

~~~text
1
1
~~~

**Chú ý:** Trước .NET 5, `StringInfo` có những hạn chế về phân đoạn grapheme cluster phức tạp. Với emoji ZWJ, không khẳng định số text elements giống nhau trên Windows PowerShell 5.1 và PowerShell 7 mới. Đây là **phụ thuộc phiên bản runtime/Unicode data**, không phải byte bị thay đổi.

### 14.2. Đếm Unicode scalar values cần một API khác

Ở những .NET runtime hỗ trợ `System.Text.Rune`, bạn có thể lặp qua Unicode scalar values thay vì từng UTF-16 code unit. Ví dụ khái niệm trên .NET 5+:

~~~csharp
string text = "😀";

int codePoints = 0;
foreach (System.Text.Rune rune in text.EnumerateRunes())
{
    codePoints++;
}

Console.WriteLine(text.Length); // 2 UTF-16 code units
Console.WriteLine(codePoints);   // 1 Unicode scalar value
~~~

Đây là ví dụ **C#**, không phải lệnh chạy trực tiếp trong PowerShell console. Windows PowerShell 5.1 sử dụng .NET Framework và không có `Rune` API tương tự theo mặc định.

### 14.3. Không dùng Substring một cách mù quáng cho emoji

Với .NET:

~~~powershell
$emoji = [char]::ConvertFromUtf32(0x1F600)

# Chỉ lấy một UTF-16 code unit trong surrogate pair:
$broken = $emoji.Substring(0, 1)
Write-Output ('fragment length={0}' -f $broken.Length)
~~~

`$broken` có thể chứa **một surrogate lẻ**, không còn là Unicode scalar value hợp lệ. Nếu encode bằng UTF-8, encoder có thể thay bằng ký tự replacement hoặc báo lỗi tùy fallback. **Không làm điều này để cắt chữ hiển thị**; cần segmentation theo grapheme và API phù hợp.

### 14.4. Text element count vẫn không suy ra columns

`StringInfo` trả các đơn vị text, không biết terminal đang dùng font nào, emoji width rule nào, tab stops ra sao. Nếu muốn căn bảng CLI, cần một cơ chế **display-width** phù hợp terminal, xử lý ANSI escapes và test trên nhiều OS/font.

## 15. PowerShell đọc và ghi file: xác định encoding rõ ràng

### 15.1. PowerShell 5.1 và 7+ có mặc định khác nhau

| Thao tác | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| `Out-File`, `>` | Thường dùng UTF-16LE kèm BOM theo mặc định. | Mặc định UTF-8 không BOM trong các phiên bản hiện đại. |
| `Set-Content` tạo file mới không có BOM/encoding chỉ định | Mặc định có thể dùng active ANSI code page của Windows. | Thường mặc định UTF-8 không BOM. |
| `-Encoding utf8` | Khi ghi thường tạo UTF-8 **có BOM**. | Từ PowerShell 7 thường ghi UTF-8 **không BOM**. |
| `-Encoding utf8BOM` | Không phải tên option portable của PS 5.1. | Chọn UTF-8 có BOM. |
| `-Encoding utf8NoBOM` | Không phải tên option portable của PS 5.1. | Chọn UTF-8 không BOM. |
| `Get-Content` với file không BOM | Có thể dựa vào ANSI code page. | Thường giả định UTF-8 nếu không có BOM. |

Đừng chỉ ghi “PowerShell sử dụng Unicode” rồi suy rằng mọi file output là UTF-8. **Chuỗi ở trong bộ nhớ** và **byte được ghi ra file** là hai vấn đề khác nhau.

### 15.2. Nêu rõ encoding khi có hợp đồng trao đổi

Với PowerShell 7+:

~~~powershell
# Mẫu cú pháp (KHÔNG tự chạy trên file có sẵn):
# Set-Content -LiteralPath './sample.txt' -Value 'Xin chào' -Encoding utf8NoBOM
~~~

Với Windows PowerShell 5.1, `-Encoding UTF8` thường thêm BOM; nếu hệ nhận file yêu cầu **UTF-8 không BOM**, có thể dùng API .NET với `UTF8Encoding(false)` khi ghi vào file mới do script sở hữu.

### 15.3. API .NET giúp chọn UTF-8 BOM/no BOM tường minh

~~~powershell
# Ví dụ đối tượng encoding trong bộ nhớ, chưa ghi file:
$utf8NoBom = [Text.UTF8Encoding]::new($false)
$utf8WithBom = [Text.UTF8Encoding]::new($true)

$utf8NoBom.GetPreamble().Length   # 0 bytes
$utf8WithBom.GetPreamble().Length # 3 bytes
~~~

`GetPreamble()` là **BOM bytes** mà encoding object có thể đưa vào file. `GetBytes()` trên một string **chỉ mã hóa nội dung**, không tự thêm BOM:

~~~powershell
$encoding = [Text.UTF8Encoding]::new($true)
$payload = $encoding.GetBytes('A')
Write-Output ('payload-bytes={0}' -f $payload.Length)       # 1
Write-Output ('preamble-bytes={0}' -f $encoding.GetPreamble().Length) # 3
~~~

Vì vậy nếu cần đo byte của một file có BOM, không thể chỉ gọi `GetByteCount('A')` rồi cho rằng đó là dung lượng file.

### 15.4. Get-Content đã decode dữ liệu

~~~powershell
# Với file do người dùng chỉ định:
# $text = Get-Content -LiteralPath './sample.txt' -Raw -Encoding UTF8
# [Text.Encoding]::UTF8.GetByteCount($text)
~~~

Thao tác trên đo số byte **khi tái encode chuỗi đã decode**, không nhất thiết bằng file gốc: khác encoding, BOM, newline conversions hoặc decoder replacement có thể tạo khác biệt.

Nếu muốn biết byte gốc:

~~~powershell
# Mẫu chỉ đọc, dùng trên file được phép truy cập:
# $raw = [System.IO.File]::ReadAllBytes((Resolve-Path -LiteralPath './sample.txt').Path)
# Write-Output ('actual-bytes={0}' -f $raw.Length)
~~~

Đừng dùng `Get-Content` làm công cụ khẳng định byte-for-byte identity của file binary/text lẫn lộn.

### 15.5. Decoder nghiêm ngặt phát hiện UTF-8 không hợp lệ

~~~powershell
& {
    # C3 phải theo sau bởi một continuation byte hợp lệ.
    $invalidBytes = [byte[]](0xC3, 0x28)
    $strictUtf8 = [Text.UTF8Encoding]::new($false, $true)

    try {
        $strictUtf8.GetString($invalidBytes) | Out-Null
        Write-Output 'unexpected: valid'
    }
    catch [Text.DecoderFallbackException] {
        Write-Output 'invalid UTF-8 rejected'
    }
}
~~~

Kết quả:

~~~text
invalid UTF-8 rejected
~~~

Tham số `throwOnInvalidBytes = true` của `UTF8Encoding` ngăn việc **thay byte lỗi bằng ký tự thay thế âm thầm** trong thí nghiệm. Trong workflow xử lý dữ liệu nhạy, ưu tiên hợp đồng “đầu vào phải là UTF-8 hợp lệ” nếu giao thức yêu cầu.

## 16. Windows Console, code page và $OutputEncoding

### 16.1. Một chuỗi hiển thị sai có thể hỏng ở nhiều tầng

~~~text
File UTF-8 bytes
       |
       v
PowerShell decode đúng chưa?
       |
       v
.NET string có đúng Unicode không?
       |
       v
PowerShell -> native executable encode bằng gì?
       |
       v
Native executable decode stdin/stdout bằng gì?
       |
       v
Console/terminal có font và renderer phù hợp không?
~~~

Nếu terminal hiển thị `???` hoặc `Ã©`, cần xác định **tầng hỏng đầu tiên**, không chỉ đổi một code page rồi coi xong.

### 16.2. chcp không sửa bytes của file

Trên Windows, `chcp` có thể hiển thị hoặc đổi **console code page** trong môi trường CMD/console tương ứng:

~~~bat
chcp
~~~

`chcp 65001` được dùng để chọn UTF-8 code page trong một số tình huống, nhưng **không tự chuyển mã file**, không sửa string đang lưu trong ứng dụng và không bảo đảm mọi native executable dùng UTF-8.

Không thay code page hệ thống hoặc phiên terminal đang làm việc chỉ để thử; nếu cần kiểm thử thực tế, dùng process/console riêng.

### 16.3. $OutputEncoding không phải -Encoding của file

Trong PowerShell, `$OutputEncoding` ảnh hưởng cách PowerShell **mã hóa text truyền qua pipeline tới native commands**. Nó khác `-Encoding` của `Set-Content` hay `Out-File`, và không tự chọn encoding của mọi file.

~~~powershell
# Quan sát, không thay đổi:
$OutputEncoding.WebName
[Console]::OutputEncoding.WebName
~~~

`[Console]::OutputEncoding` điều khiển encoding liên quan tới giao tiếp console output trong các ngữ cảnh .NET/console; cả hai đều không thay thế việc xác định **encoding thực** của một file.

### 16.4. Windows PowerShell 5.1 và PowerShell 7 có default khác

Windows PowerShell 5.1 từng dùng các mặc định khác nhau giữa cmdlet file, redirection và việc gửi input tới native executable (có tình huống `$OutputEncoding` mặc định ASCII). PowerShell 7 đã chuyển nhiều mặc định sang **UTF-8 không BOM**, giúp cross-platform dễ hơn.

**Không suy** rằng chuyển từ `powershell.exe` sang `pwsh` sẽ tự sửa mọi native tool cũ: nếu tool vẫn đọc code page legacy, cần cấu hình đúng ở **cả hai đầu** của pipe.

### 16.5. Terminal hỗ trợ Unicode không đồng nghĩa có glyph

Terminal có thể nhận Unicode đúng nhưng font thiếu ký tự nên hiện ô vuông. Ngược lại, font đầy đủ không sửa được byte đã decode sai. Đối với SSH/WSL/Git Bash, còn phải xét shell process và terminal thực tế nằm trên OS nào.

## 17. File names, command arguments và environment cũng chứa text

### 17.1. File name không chỉ là dòng text in ra

Trên nhiều filesystem Unix, tên file được biểu diễn như byte sequence với các quy tắc cấm riêng (điển hình là NUL và dấu `/`). Trên Windows, API file name thường dựa trên Unicode/UTF-16 và có các quy tắc tên/path riêng.

Không dựa vào việc `ls` hoặc `Get-ChildItem` hiển thị chữ có dấu đúng để kết luận **byte encoding của đường dẫn** trên OS khác giống hệt.

### 17.2. Unicode normalization có thể ảnh hưởng lookup

Hai tên nhìn giống nhau như `é.txt` và `é.txt` có thể trùng hoặc khác khi qua filesystem, chương trình hoặc API có quy tắc normalization/case riêng. Đừng tự normalize tên file rồi cố truy cập path mới nếu OS/filesystem chưa quy định điều đó.

### 17.3. Quote đường dẫn để tránh lỗi tách token

POSIX shell:

~~~sh
file='./báo cáo 2026.txt'
# Ví dụ chỉ đọc khi file thật sự tồn tại:
# wc -c < "$file"
~~~

PowerShell:

~~~powershell
$path = '.\báo cáo 2026.txt'
# Nếu file tồn tại và được phép đọc:
# Get-Item -LiteralPath $path
~~~

Quoting giải quyết **tách đối số và wildcard**, không tự giải quyết encoding sai. Nếu byte file name không giải mã được, đặt thêm dấu nháy không thể làm chúng trở thành Unicode đúng.

### 17.4. Length của command-line argument không bằng byte trên dây

Một ứng dụng Unix nhận arguments từ OS qua chuỗi byte, còn Windows native có các API command line/argv dựa trên UTF-16 và quy tắc parse riêng. Khi truyền giữa shell/OS/runtime, cách đếm byte có thể khác với cách đếm code units trong ngôn ngữ đang dùng.

Nếu một API giới hạn **bytes**, cần đo encoding cụ thể của giao thức. Nếu một UI giới hạn **graphemes**, phải phân đoạn theo Unicode. Đừng dùng `String.Length` làm đáp án cho cả hai.

## 18. Những hệ quả vận hành và cách tránh mất dữ liệu

### 18.1. Giới hạn dung lượng byte khác giới hạn số chữ

Giả sử một API giới hạn chuỗi sau UTF-8 encoding tối đa **100 byte**, còn giao diện cho phép **50 graphemes**. Hai kiểm tra là độc lập:

~~~text
"é" dựng sẵn:  2 byte UTF-8, 1 code point, 1 grapheme.
"é" kết hợp:   3 byte UTF-8, 2 code points, 1 grapheme.
"👩‍💻":          11 byte UTF-8, 3 code points, 1 grapheme.
~~~

Không dùng `$text.Length` trong PowerShell hoặc `wc -m` trên Unix làm giới hạn byte nếu hợp đồng yêu cầu UTF-8 byte count.

### 18.2. Truncate theo byte có thể cắt giữa UTF-8 sequence

~~~text
"é" -> C3 A9
chỉ lấy byte đầu -> C3         (invalid UTF-8)
~~~

Nếu cần cắt text để không quá N byte, phải xác định encoding đích, duyệt theo đơn vị phù hợp (ít nhất không cắt scalar; với UI thường không cắt grapheme), cộng byte count của mỗi cụm rồi dừng **trước khi vượt giới hạn**.

### 18.3. Truncate theo UTF-16 code unit có thể tạo surrogate lẻ

Với emoji ngoài BMP trong .NET, `Substring(0, 1)` có thể chỉ giữ một nửa surrogate pair. Kết quả không còn là Unicode scalar value hợp lệ. Đừng tự dùng `.Length` + `Substring` như thuật toán cắt grapheme an toàn.

### 18.4. Sort, search và regex chịu ảnh hưởng locale/normalization

- `sort` và các tiện ích có thể so sánh text theo locale.
- `LC_ALL=C` giúp byte order ổn định cho một số dữ liệu giao thức ASCII, nhưng không phải thứ tự chữ cái tiếng Việt tự nhiên.
- Regex, character classes, case mapping và word boundaries tùy Unicode engine/locale.
- Chuỗi composed/decomposed có thể không bằng nhau nếu so theo raw bytes/ordinal.

Khi thiết kế bộ lọc, chỉ định collation, normalization và encoding ở đúng tầng; đổi locale không tự normalize dữ liệu.

### 18.5. Terminal control sequences có thể làm log nguy hiểm

Nếu log chứa escape/control sequences, trình xem log có thể đổi màu, di chuyển con trỏ hoặc ẩn một phần text. Với text người dùng cung cấp, còn có nguy cơ **terminal control injection**.

Trong hệ thống log quan trọng, escape hoặc lọc control sequences theo parser tin cậy và giữ bản dữ liệu gốc cho điều tra; không tin regex đơn giản xóa mọi kiểu terminal control.

### 18.6. “Copy/paste nhìn giống” không chứng minh byte bằng nhau

Copy/paste có thể đổi newline, normalization hoặc mất ký tự không hiển thị. Khi debug, ghi nhận hex bytes, encoding, code points và version tool từ dữ liệu giả; không đưa nguyên token hay thông tin nhạy cảm vào log.

### 18.7. Shell text variable không phải binary container

Bash/shell variables không chứa NUL an toàn; command substitution bỏ newline cuối output. Muốn vận chuyển file binary hoặc byte-exact, dùng **pipe, file descriptor, byte array hoặc stream**, không ép toàn bộ qua shell variable.

PowerShell string cũng là text Unicode; khi cần raw bytes, dùng `[byte[]]` hoặc stream chứ không dựa vào encoding ngầm của `Write-Output`.

### 18.8. Lỗi encoding có thể xảy ra trước khi script chạy

Shell script có BOM trước `#!` có thể không được kernel nhận diện như shebang ở byte đầu. Script CRLF trên Unix có thể khiến interpreter path bị kèm `\r`. Đây là lỗi **byte format**, không phải lỗi PATH hoặc quyền thực thi.

Trước khi chmod hay sửa profile, hãy kiểm tra byte đầu file và line endings bằng công cụ **chỉ đọc**.

## 19. Lab POSIX shell: so sánh wc -c, wc -m và od

**Mục tiêu:** Với đúng một UTF-8 byte sequence, quan sát cách byte count cố định nhưng số ký tự được nhận diện theo locale có thể khác. Lab không ghi file và không sửa environment shell cha.

### 19.1. Chạy trong subshell

~~~sh
(
    # UTF-8 của é: C3 A9, viết dưới dạng octal POSIX.
    sample=$(printf '\0303\0251')

    printf 'raw hex: '
    printf '%s' "$sample" | od -An -tx1

    printf 'bytes: '
    printf '%s' "$sample" | wc -c

    printf 'current-locale chars: '
    printf '%s' "$sample" | wc -m

    printf 'C-locale chars: '
    printf '%s' "$sample" | LC_ALL=C wc -m
)
~~~

### 19.2. Kết quả dự kiến

Trong môi trường có **UTF-8 locale** mà `wc` nhận diện:

~~~text
raw hex:  c3 a9
bytes: 2
current-locale chars: 1
C-locale chars: 2
~~~

`wc` có thể thêm khoảng trắng trước số. Nếu current locale là C/ASCII, dòng thứ ba có thể khác ví dụ; không coi đó là thất bại vì bài đang minh họa **đúng sự phụ thuộc locale**.

### 19.3. Giải thích

1. `printf '\0303\0251'` phát hai byte UTF-8 `C3 A9`.
2. `$(...)` đưa dữ liệu mẫu vào shell variable; trong trường hợp này không có NUL hoặc newline cuối.
3. `wc -c` đếm 2 **byte**.
4. `wc -m` đếm ký tự theo locale. Với locale UTF-8, `é` là 1 Unicode code point.
5. `LC_ALL=C wc -m` áp C locale **chỉ cho command wc đó**, không sửa terminal cha.

### 19.4. Bài tập có đáp án

1. **Đổi sample thành ASCII `A`.** Byte count và char count là bao nhiêu? **1** và **1**.
2. **Đổi sang UTF-8 emoji `😀`.** Số byte bao nhiêu? **4**, nếu dãy UTF-8 hợp lệ.
3. **Dùng `echo` thay `printf '%s'`.** Vì sao byte count có thể tăng? Vì `echo` thường thêm newline.
4. **Chỉ đặt `LC_ALL=C` ở `wc -m`.** Raw hex có đổi không? **Không**, byte nguồn vẫn giữ nguyên.
5. **So sánh composed/decomposed `é`.** Dung lượng byte bắt buộc bằng nhau không? **Không**, UTF-8 2 so với 3 byte.

**Tiêu chí đạt:** Giải thích đúng byte count, char count, tác động locale và sự khác biệt với grapheme count.

## 20. Lab PowerShell: UTF-16 units, UTF-8 bytes và text elements

**Mục tiêu:** Quan sát ba đơn vị đo khác nhau trên **cùng một string**. Lab chạy trong bộ nhớ với dữ liệu giả, không sửa biến môi trường hoặc file người dùng.

### 20.1. Chạy script block

~~~powershell
& {
    function Count-TextElements {
        param([string]$Value)

        $e = [Globalization.StringInfo]::GetTextElementEnumerator($Value)
        $count = 0
        while ($e.MoveNext()) {
            $count++
        }
        return $count
    }

    $values = @(
        [pscustomobject]@{ Name = 'ASCII'; Text = 'A' },
        [pscustomobject]@{ Name = 'composed'; Text = [string][char]0x00E9 },
        [pscustomobject]@{ Name = 'decomposed'; Text = ('e' + [char]0x0301) },
        [pscustomobject]@{ Name = 'emoji'; Text = [char]::ConvertFromUtf32(0x1F600) }
    )

    foreach ($item in $values) {
        $bytes = [Text.Encoding]::UTF8.GetBytes($item.Text)
        $graphemes = Count-TextElements -Value $item.Text

        Write-Output ('{0}: utf16={1}, utf8={2}, elements={3}' -f
            $item.Name, $item.Text.Length, $bytes.Length, $graphemes)
    }
}
~~~

### 20.2. Kết quả dự kiến với các chuỗi đơn giản

~~~text
ASCII: utf16=1, utf8=1, elements=1
composed: utf16=1, utf8=2, elements=1
decomposed: utf16=2, utf8=3, elements=1
emoji: utf16=2, utf8=4, elements=1
~~~

Với bốn mẫu trên, số text elements thường ổn định. **Không suy rộng** rằng những emoji tổ hợp ZWJ phức tạp sẽ được `StringInfo` phân đoạn y hệt giữa .NET Framework cũ và .NET mới.

### 20.3. Cách đọc kết quả

1. ASCII `A` chiếm một code unit UTF-16 và một byte UTF-8.
2. `é` dựng sẵn chiếm một UTF-16 unit nhưng hai byte UTF-8.
3. `e` + dấu sắc chiếm hai UTF-16 units nhưng thường vẫn là một text element.
4. Emoji ngoài BMP có một code point nhưng hai UTF-16 units và bốn byte UTF-8.
5. Cả ba số đều **không phải số cột terminal được bảo đảm**.

### 20.4. Bài tập nhỏ

1. Đổi `'A'` thành `'Xin chào'`. Hãy so byte count và `.Length`. Phần ký tự có dấu đóng góp bao nhiêu byte?
2. Thêm một `[char]0x0301` sau chữ `e`. Vì sao utf16 tăng nhưng elements không tăng?
3. Tạo `👩‍💻` bằng ba code points. Có nên coi `.Length` là số emoji hiển thị không? **Không**.
4. Normalize chuỗi decomposed về FormC. Độ dài UTF-16 và số byte UTF-8 có thể thay đổi không? **Có**; text element count vẫn là một trong ví dụ này.

**Tiêu chí đạt:** Đọc đúng ý nghĩa ba cột và không dùng bất kỳ cột nào thay cho display-width.

## 21. Lab PowerShell: BOM, CRLF và kiểm tra UTF-8 lỗi

**Mục tiêu:** Xem byte đầu ra của chuỗi trong bộ nhớ và xử lý dãy UTF-8 không hợp lệ. Lab **không tạo/ghi/xóa file**.

### 21.1. Tạo các byte array khác nhau

~~~powershell
& {
    $utf8NoBom = [Text.UTF8Encoding]::new($false)
    $utf8WithBom = [Text.UTF8Encoding]::new($true)

    $lfText = 'A' + [char]10
    $crlfText = 'A' + [char]13 + [char]10

    [byte[]]$lfBytes = $utf8NoBom.GetBytes($lfText)
    [byte[]]$crlfBytes = $utf8NoBom.GetBytes($crlfText)
    [byte[]]$bomLfBytes = $utf8WithBom.GetPreamble() + $utf8WithBom.GetBytes($lfText)

    function Format-HexBytes {
        param([byte[]]$Bytes)
        return (($Bytes | ForEach-Object { $_.ToString('X2') }) -join ' ')
    }

    Write-Output ('LF={0}' -f (Format-HexBytes $lfBytes))
    Write-Output ('CRLF={0}' -f (Format-HexBytes $crlfBytes))
    Write-Output ('BOM+LF={0}' -f (Format-HexBytes $bomLfBytes))
}
~~~

### 21.2. Kết quả dự kiến

~~~text
LF=41 0A
CRLF=41 0D 0A
BOM+LF=EF BB BF 41 0A
~~~

Hãy lưu ý cả ba đầu ra có **nội dung chữ A** và có thể được editor hiển thị trông giống nhau, nhưng số byte lần lượt là **2, 3 và 5**.

### 21.3. Test decoder nghiêm ngặt

~~~powershell
& {
    $bytes = [byte[]](0xC3, 0x28)
    $strict = [Text.UTF8Encoding]::new($false, $true)

    try {
        $text = $strict.GetString($bytes)
        Write-Output ('decoded={0}' -f $text)
    }
    catch [Text.DecoderFallbackException] {
        Write-Output 'invalid UTF-8 detected'
    }
}
~~~

Kết quả:

~~~text
invalid UTF-8 detected
~~~

### 21.4. Bài tập suy luận

1. Nếu file có `EF BB BF` ở đầu rồi `A`, `GetByteCount('A')` có tự trả 4 không? **Không**, vì BOM không nằm trong string `A`.
2. Nếu bỏ `$utf8WithBom.GetPreamble()` khi tạo `$bomLfBytes`, nó còn có BOM không? **Không**.
3. Nếu đổi `[char]10` thành `[char]13 + [char]10`, độ dài byte tăng bao nhiêu? **Một**.
4. Vì sao đoạn strict decoder dùng `throwOnInvalidBytes = true`? Để phát hiện invalid input thay vì thay âm thầm bằng `�`.

**Tiêu chí đạt:** Chỉ ra đúng ba byte sequences, hiểu BOM không thuộc payload mặc định của `GetBytes()` và biết khi nào decoder phải báo lỗi.

## 22. Những lỗi thường gặp và cách chẩn đoán

### 22.1. “Một chữ tiếng Việt làm byte count tăng hơn một”

**Nguyên nhân:** UTF-8 dùng 1–4 byte cho mỗi Unicode scalar value. **Cách sửa:** Đo bằng `wc -c` hoặc `Encoding.UTF8.GetByteCount`; đừng suy số byte từ số chữ nhìn thấy.

### 22.2. “wc -m trả khác giữa máy cá nhân và container”

**Nguyên nhân:** `LC_CTYPE` và locale hiện hành khác; container có thể không cài UTF-8 locale. **Cách sửa:** Kiểm tra `locale charmap`, `locale -a`, xác định môi trường thật.

### 22.3. “wc -m khác wc -c với tiếng Việt”

**Nguyên nhân:** `-c` đếm byte, `-m` đếm character theo locale. **Cách sửa:** Chọn phép đo khớp hợp đồng dữ liệu.

### 22.4. “wc -l trả 0 dù file có một dòng”

**Nguyên nhân:** Dòng cuối không kết thúc bằng LF; `wc -l` đếm newline. **Cách sửa:** Phân biệt số newline và số dòng trực giác.

### 22.5. “wc -L không khớp số cột emoji trên terminal”

**Nguyên nhân:** Width table/segmentation/font/terminal khác nhau; `-L` không phải Unicode grapheme count. **Cách sửa:** Dùng display-width library phù hợp terminal và kiểm thử thực tế.

### 22.6. “Bash parameter length khác PowerShell $text.Length”

**Nguyên nhân:** Bash length theo ký tự/locale ở ngữ cảnh thích hợp, trong khi .NET `.Length` đo UTF-16 code units. **Cách sửa:** Nêu rõ unit cần đếm, dùng API phù hợp.

### 22.7. “Gõ é và paste é nhưng so sánh raw không bằng”

**Nguyên nhân:** Một chuỗi composed, chuỗi kia decomposed. **Cách sửa:** Inspect code points/bytes, cân nhắc NFC/NFD nếu hợp đồng cho phép.

### 22.8. “Đổi encoding sang UTF-8 nhưng dữ liệu vẫn NFD”

**Nguyên nhân:** Encoding không thực hiện Unicode normalization. **Cách sửa:** Normalize riêng khi cần và khi không phá dữ liệu byte-exact.

### 22.9. “Cắt chuỗi giữa emoji và thấy ký tự �”

**Nguyên nhân:** Cắt giữa UTF-8 sequence hoặc surrogate pair. **Cách sửa:** Cắt theo grapheme/Unicode scalar và giới hạn byte sau encode.

### 22.10. “Emoji ZWJ có .Length rất lớn dù hiển thị một hình”

**Nguyên nhân:** Nhiều code points và surrogate pairs. **Cách sửa:** Dùng Unicode segmentation phù hợp, không coi `.Length` là grapheme count.

### 22.11. “Emoji không hiển thị dù UTF-8 bytes đúng”

**Nguyên nhân:** Font, terminal hoặc renderer thiếu glyph/shaping. **Cách sửa:** Xác minh code points đúng, rồi kiểm tra font/rendering.

### 22.12. “Chữ Việt thành Ã© hoặc chuỗi ký tự tương tự”

**Nguyên nhân:** UTF-8 được decode bằng code page khác, hoặc đã xảy ra double encoding. **Cách sửa:** Theo dấu byte nguồn và decoder đầu tiên gây sai, không chỉ đổi font.

### 22.13. “Thấy � ở giữa tên file”

**Nguyên nhân có thể:** Decoder gặp byte invalid theo encoding nó chọn. **Cách sửa:** Giữ raw bytes nếu có thể, xác minh đúng encoding và kiểm tra strict decoder.

### 22.14. “PowerShell 5.1 và PowerShell 7 ghi file khác byte”

**Nguyên nhân:** Default encoding và cách xử lý BOM khác nhau. **Cách sửa:** Chỉ định encoding rõ và kiểm tra raw bytes.

### 22.15. “-Encoding utf8 mà một máy thêm BOM, máy khác không”

**Nguyên nhân:** Tên `utf8` có ngữ nghĩa khác giữa Windows PowerShell 5.1 và PowerShell 7 mới. **Cách sửa:** Dùng API byte-level hoặc utf8BOM/utf8NoBOM ở phiên bản hỗ trợ.

### 22.16. “File có NUL xen kẽ khi mở bằng chương trình khác”

**Nguyên nhân có thể:** File UTF-16LE được đọc như ASCII/UTF-8; byte cao `00` của nhiều chữ ASCII xuất hiện xen kẽ. **Cách sửa:** Xác nhận BOM, encoding và byte sequence.

### 22.17. “BOM khiến shebang #! không hoạt động”

**Nguyên nhân:** BOM đứng trước byte `23 21` của `#!`. **Cách sửa:** Lưu script theo encoding/shebang contract, thường UTF-8 không BOM cho Unix script.

### 22.18. “Script LF chạy được, CRLF lỗi interpreter”

**Nguyên nhân:** Byte `0D` có thể lọt vào interpreter path. **Cách sửa:** Xác minh raw newline và chuyển đổi trên bản sao được phép.

### 22.19. “chcp 65001 không sửa text bị lỗi”

**Nguyên nhân:** Code page console chỉ là một lớp; dữ liệu có thể đã decode sai hoặc native tool dùng code page khác. **Cách sửa:** Xác định encoding ở từng ranh giới.

### 22.20. “$OutputEncoding đổi nhưng Out-File vẫn ghi encoding cũ”

**Nguyên nhân:** `$OutputEncoding` liên quan text gửi tới native program, không thay `-Encoding` của `Out-File`. **Cách sửa:** Cấu hình đúng API file.

### 22.21. “iconv làm mất chữ”

**Nguyên nhân:** Chọn sai source encoding hoặc dùng chuyển mã có mất dữ liệu. **Cách sửa:** Giữ file gốc, kiểm tra exit status và hậu điều kiện, tránh `//IGNORE` tùy tiện.

### 22.22. “Hash hai tên nhìn giống nhau không bằng”

**Nguyên nhân:** Normalization, BOM, newline hoặc encoding bytes khác. **Cách sửa:** So raw bytes và áp canonicalization **chỉ khi hợp đồng cho phép**.

### 22.23. “Tab được tính như tám dấu cách nhưng đôi khi chỉ chiếm một cột”

**Nguyên nhân:** Tab tiến tới tab stop kế tiếp, phụ thuộc vị trí. **Cách sửa:** Không gán tab width cố định cho mọi vị trí.

### 22.24. “ANSI color làm byte count lớn hơn text nhìn thấy”

**Nguyên nhân:** Escape sequences có byte nhưng không vẽ chữ thường. **Cách sửa:** Tắt màu khi tạo output cho parser, không dựa byte count để căn cột.

### 22.25. “Shell variable không giữ được NUL”

**Nguyên nhân:** Text shell variables không phải binary container. **Cách sửa:** Dùng pipe, stream, file descriptor hoặc byte array.

### 22.26. “Quét log dưới dạng hex mà làm lộ secret”

**Nguyên nhân:** Hex là cách biểu diễn byte, không phải cơ chế bảo mật. **Cách sửa:** Chỉ dùng dữ liệu giả, redact và kiểm soát quyền truy cập log.

## 23. Câu hỏi tự kiểm tra

1. Một byte trên hệ thống phổ biến gồm mấy bit?
2. Byte sequence có tự mang nhãn “đây là UTF-8” không?
3. Unicode code point khác code unit ở đâu?
4. Unicode scalar value có gồm surrogate code points không?
5. UTF-8 hợp lệ dùng mấy byte cho một scalar value?
6. UTF-8 của ASCII `A` dài mấy byte?
7. UTF-8 của `é` (U+00E9) dài mấy byte?
8. UTF-8 của `ắ` (U+1EAF) dài mấy byte?
9. UTF-8 của `😀` (U+1F600) dài mấy byte?
10. Chuỗi `e` + U+0301 có bao nhiêu code points và thường bao nhiêu grapheme?
11. Vì sao `👩‍💻` nhìn như một emoji nhưng có nhiều code points?
12. Grapheme cluster có nhất thiết chiếm đúng một cột terminal không?
13. Glyph là gì, và tại sao không dùng số glyph để đếm byte?
14. NFC và NFD khác nhau ra sao?
15. Chuyển dữ liệu sang UTF-8 có tự động normalize NFC không?
16. Hai chuỗi nhìn giống nhau có bắt buộc bằng nhau theo ordinal comparison không?
17. `LC_CTYPE` điều khiển nhóm hành vi nào của locale?
18. `LC_ALL` và `LANG` biến nào có ưu tiên cao hơn khi có giá trị?
19. Vì sao không nên giả định mọi container có `C.UTF-8`?
20. `wc -c` đếm gì?
21. `wc -m` đếm gì, có phải grapheme count không?
22. Vì sao `wc -m` có thể đổi số dù raw bytes không đổi?
23. `wc -l` đếm số newline hay số dòng nhìn thấy trên terminal?
24. `wc -L` của GNU đo gì, có portable POSIX không?
25. Vì sao `printf '%s'` đáng tin hơn `echo` khi muốn đo byte?
26. `od -An -tx1` hữu ích khi nào?
27. Byte sequence `C3 A9` được UTF-8 decode thành gì?
28. Nếu `C3 A9` bị đọc bằng một code page sai, điều gì có thể xảy ra?
29. NUL `00` có giống empty byte sequence không?
30. Byte prefix của UTF-8 BOM là gì?
31. LF và CRLF khác nhau ở mức byte như thế nào?
32. Vì sao một Unix script có BOM đầu file có thể lỗi shebang?
33. Một file có CRLF có chắc đang nằm trên Windows không?
34. `String.Length` trong .NET đo đơn vị gì?
35. Vì sao `😀` có `String.Length = 2` nhưng chỉ một Unicode code point?
36. `StringInfo` dùng để làm gì, và giới hạn quan trọng là gì?
37. PowerShell 5.1 và PowerShell 7 có mặc định ghi text giống hệt không?
38. `$OutputEncoding` có thay trực tiếp `Out-File -Encoding` không?
39. `chcp 65001` có chuyển mã mọi file đã lưu thành UTF-8 không?
40. Khi API giới hạn UTF-8 bytes nhưng UI giới hạn graphemes, nên kiểm tra như thế nào?

## 24. Đáp án gợi ý

1. Thường 8 bit.
2. Không; encoding cần được biết từ nguồn/giao thức/metadata hoặc suy có kiểm chứng.
3. Code point là vị trí Unicode, code unit là đơn vị biểu diễn của encoding như UTF-16.
4. Không; scalar values loại trừ U+D800–U+DFFF.
5. Từ 1 đến 4 byte.
6. Một byte: `41`.
7. Hai byte: `C3 A9`.
8. Ba byte: `E1 BA AF`.
9. Bốn byte: `F0 9F 98 80`.
10. Hai code points, thường một grapheme cluster.
11. Vì có các emoji code points nối qua U+200D (ZWJ).
12. Không; một grapheme emoji thường chiếm hai cột, tùy terminal/renderer.
13. Glyph là hình được font/text renderer vẽ; không ánh xạ một-một tới byte hay code point.
14. NFC hướng canonical composition; NFD hướng canonical decomposition.
15. Không. Encode chỉ biến scalar values thành bytes; normalization là bước khác.
16. Không; composed và decomposed có thể khác raw string.
17. Phân loại ký tự và xử lý nhiều byte trong tiện ích tham khảo locale.
18. `LC_ALL`, khi được thiết lập.
19. Vì danh sách locale được cài đặt khác giữa distro/image.
20. Số byte.
21. Số characters theo locale; không phải grapheme count.
22. Vì cùng bytes được giải mã/nhận diện theo `LC_CTYPE` khác nhau.
23. Số newline trong stream, không phải số dòng do terminal wrap.
24. Max display-width theo giả định GNU wc; `-L` không portable POSIX.
25. `printf '%s'` không tự thêm newline và ít khác biệt lịch sử hơn `echo`.
26. Khi cần xem raw hex bytes để điều tra encoding/BOM/line endings.
27. `é` (U+00E9).
28. Có thể hiện chuỗi mojibake như `Ã©`.
29. Không; NUL là một byte `00` còn empty sequence không có byte.
30. `EF BB BF`.
31. LF là `0A`; CRLF là `0D 0A`.
32. Vì BOM đứng trước hai byte `#!` cần có ở đầu file.
33. Không; line ending là thuộc tính nội dung, không quyết định bởi OS đang mở.
34. Số UTF-16 code units.
35. Vì code point ngoài BMP được biểu diễn bằng surrogate pair gồm hai UTF-16 units.
36. Duyệt/count text elements gần grapheme clusters; dữ liệu/quy tắc phiên bản runtime cũ có hạn chế với emoji tổ hợp.
37. Không; một số default/BOM khác giữa Windows PowerShell 5.1 và PowerShell 7+.
38. Không; `$OutputEncoding` dùng khi gửi text tới native program qua pipeline, còn file encoding do API/cmdlet ghi file quyết định.
39. Không; `chcp` chỉ tác động một lớp console code page trong các ngữ cảnh phù hợp.
40. Dùng **hai phép kiểm tra độc lập**: byte count sau khi encode đúng UTF-8 và grapheme segmentation theo phiên bản Unicode phù hợp; không cắt giữa cụm.

## 25. Checklist kiểm tra byte, text và hiển thị

| Câu hỏi | Cách làm phù hợp |
|---|---|
| **Tôi đang đếm cái gì?** | Xác định bytes, code units, code points, graphemes hay terminal columns. |
| **Dữ liệu gốc được encode thế nào?** | Đọc hợp đồng/giao thức/metadata; kiểm tra raw bytes khi được phép. |
| **Có UTF-8 BOM không?** | Xem ba byte đầu `EF BB BF`; đừng đoán từ phần chữ hiển thị. |
| **File là LF hay CRLF?** | Kiểm tra byte `0A` so với `0D 0A`. |
| **Có newline cuối file không?** | Phân biệt `wc -l` và số dòng logic. |
| **Locale của wc là gì?** | `locale charmap`, `LC_CTYPE` và `LC_ALL`. |
| **Có thể dùng C.UTF-8?** | Kiểm tra `locale -a` trước khi chọn tên locale. |
| **Muốn đếm bytes trong shell?** | `printf '%s' ... | wc -c`. |
| **Muốn đếm characters theo locale?** | `wc -m`; nhớ nó không đếm graphemes. |
| **Muốn xem bytes dưới dạng hex?** | `od -An -tx1` hoặc byte-array tooling tin cậy. |
| **Đang dùng Bash length?** | Đảm bảo hiểu locale và không nhầm với grapheme count. |
| **Đang dùng .NET string.Length?** | Nhớ đó là UTF-16 code-unit count. |
| **Muốn đếm bytes UTF-8 trong PowerShell?** | `[Text.Encoding]::UTF8.GetByteCount($text)`. |
| **Muốn phân đoạn text elements?** | `StringInfo`/thư viện Unicode; xác nhận phiên bản nếu có emoji ZWJ. |
| **Có cần width theo terminal?** | Kiểm tra renderer, tab, ANSI, wide chars; không suy từ bytes. |
| **Có composed/decomposed text?** | Xác minh normalization, chỉ normalize khi hợp đồng cho phép. |
| **Có cắt chuỗi theo byte?** | Tránh cắt giữa UTF-8 sequence hoặc grapheme. |
| **Có surrogate pair trong .NET?** | Không dùng `Substring` tùy tiện ở UTF-16 index. |
| **Có dữ liệu invalid encoding?** | Ưu tiên strict decoder nếu giao thức yêu cầu, đừng thay dấu hỏi âm thầm. |
| **PowerShell 5.1 hay 7+?** | Chỉ định encoding output tường minh và kiểm tra BOM. |
| **Có native process trong pipeline?** | Xác định `$OutputEncoding`, code page/decoder của chương trình nhận. |
| **Đang thử chcp?** | Không coi đổi console code page là chuyển mã file. |
| **Dữ liệu có secret?** | Không đưa raw byte dump hoặc string vào log chia sẻ. |
| **Cần tái lập ở CI/container?** | Pin locale/encoding/tool version và kiểm thử trên image đích. |

### 25.1. Cây quyết định nhanh

~~~text
         Người dùng báo "chuỗi dài sai" / "chữ bị lỗi"
                            |
                            v
                  Dữ liệu gốc là byte hay text?
                       /                  \
                    Byte                  Text
                     |                      |
                     v                      v
             Xác minh encoding       Chọn unit cần đo
             và raw byte bytes       /      |       \
                     |             Byte    Code     Hiển thị
                     v                      points/     |
                Decode đúng                   graphemes |
                     |                              v
                     v                     Terminal/font/ANSI
              Unicode code points           /layout rules
                     |
                     v
              Normalize nếu hợp đồng cho phép
                     |
                     v
             Kiểm thử output trên đích thật
~~~

### 25.2. Năm nguyên tắc chốt

1. **Byte là dữ liệu được vận chuyển**, không phải chữ người dùng nhìn thấy.
2. **Code point khác grapheme**, còn UTF-16 code unit lại là đơn vị riêng.
3. **Display width phụ thuộc terminal**, không thể suy từ một số đếm chung.
4. **Locale, file encoding và console code page khác nhau**, chỉ thống nhất chúng tại ranh giới thực tế.
5. **Không chuyển mã/truncate/normalize dữ liệu thật một cách mù quáng**; luôn biết hợp đồng và giữ dữ liệu gốc khi điều tra.

## 26. Tài liệu tham khảo chính thức

Những nguồn sau giúp xác minh định nghĩa và hành vi theo đúng phiên bản:

- [Unicode — UAX #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters, emoji ZWJ và regional indicators.
- [Unicode — UAX #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): các dạng NFC, NFD, NFKC, NFKD.
- [Unicode FAQ — UTF-8/UTF-16/BOM](https://www.unicode.org/faq/utf_bom.html): encoding và byte-order mark.
- [GNU Coreutils — wc](https://www.gnu.org/software/coreutils/manual/coreutils.html#wc-invocation): `-c` đếm byte, `-m` đếm character theo locale, `-L` đo độ rộng theo giả định của GNU.
- [POSIX printf Utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): cú pháp `printf` và octal escape `\0ddd`.
- [Microsoft Learn — Character encoding in PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): khác biệt Windows PowerShell 5.1/PowerShell 7, UTF-8 BOM/no BOM và `$OutputEncoding`.
- [Microsoft Learn — Introduction to character encoding in .NET](https://learn.microsoft.com/en-us/dotnet/standard/base-types/character-encoding-introduction): UTF-16 code units, Unicode scalar values, `Rune` và `StringInfo`.

**Lưu ý phiên bản:** Unicode segmentation, font và terminal support có thể phát triển. Cùng một chuỗi emoji, runtime cũ có thể đếm text elements khác runtime mới. Đọc tài liệu của OS, shell và ứng dụng đích để xác định hợp đồng thực tế.

## 27. Tổng kết

Một chuỗi không có duy nhất một “độ dài”:

| Câu hỏi thực tế | Đơn vị đúng cần đo |
|---|---|
| File/payload chứa bao nhiêu dữ liệu? | **Byte** của encoding đang lưu hoặc truyền. |
| Văn bản đã decode chứa bao nhiêu Unicode scalar values? | **Code points**. |
| Giá trị `String.Length` trong .NET? | **UTF-16 code units**. |
| Người dùng cảm nhận có bao nhiêu ký tự? | **Grapheme clusters**, theo thư viện/phiên bản Unicode. |
| Terminal cần bao nhiêu cột? | **Display cells**, phụ thuộc renderer, font, ANSI và tab. |

UTF-8 biểu diễn Unicode thành byte, còn Unicode normalization xử lý tính tương đương của một số chuỗi code points; đây là **hai quy trình khác nhau**. Trong Unix, `wc -c` và `wc -m` khác nhau, và locale ảnh hưởng việc nhận diện ký tự của tiện ích. GNU `wc -L` đo cột theo giả định riêng, không phải grapheme count. Trong PowerShell, `String.Length` đếm UTF-16 code units; muốn đo byte UTF-8 phải dùng `Encoding.UTF8`.

Khi gặp lỗi tiếng Việt hoặc emoji, hãy đi theo thứ tự **raw bytes → encoding/decoding → Unicode code points → grapheme segmentation → rendering**. Không tự sửa locale, code page, font hay chuyển mã file để “thử cho đúng” mà chưa xác định tầng gây lỗi. Với script/CI, chọn encoding/locale tường minh và kiểm thử ở **đầu nhận thật**.

**Ghi nhớ cuối bài:** Đếm byte để hiểu dữ liệu truyền tải, đếm code points/graphemes để xử lý text Unicode, và tính display width riêng để bố trí terminal. Ba công việc này liên quan nhưng không thể thay thế cho nhau.