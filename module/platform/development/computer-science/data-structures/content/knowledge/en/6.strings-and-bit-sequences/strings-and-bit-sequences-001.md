# Chuỗi như dãy ký hiệu và các lựa chọn biểu diễn

**Chuỗi** (*string*) là một dãy ký hiệu có thứ tự. Ta có thể xem chuỗi là dãy chữ cái trong một tên người, dãy điểm mã Unicode của một câu, dãy byte trong gói tin hoặc dãy bit mô tả các trạng thái bật/tắt. Những trường hợp ấy có chung bản chất **thứ tự và vị trí của ký hiệu quan trọng**, nhưng khác nhau ở việc **một ký hiệu là gì**, **được mã hóa thế nào** và **được đặt trong bộ nhớ ra sao**.

Trong chương **Chuỗi và dãy bit** của mô-đun cấu trúc dữ liệu, mục tiêu không chỉ là dùng kiểu chuỗi có sẵn. Ta cần phân biệt các lựa chọn biểu diễn, bất biến và chi phí thời gian/bộ nhớ của chúng để chọn phù hợp với thao tác duyệt, tìm kiếm, nối, cắt, chèn, xóa hoặc so sánh. Đây cũng là cách tư duy dùng khi học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị: xác định đặc tả trước, đánh giá thao tác và độ phức tạp sau.

Sau bài này, bạn có thể:

1. Mô tả chuỗi như một dãy ký hiệu trên bảng ký hiệu (*alphabet*).
2. Phân biệt **byte**, **đơn vị mã hóa** (*code unit*), **điểm mã Unicode** (*code point*) và **cụm ký tự hiển thị** (*grapheme cluster*).
3. Giải thích các cách lưu chuỗi: bộ đệm liên tiếp, ký hiệu kết thúc, độ dài lưu riêng, bộ đệm động, lát cắt, rope và gap buffer.
4. So sánh thời gian truy cập, duyệt, nối, chèn, xóa, tìm kiếm và bộ nhớ của những biểu diễn.
5. Chọn biểu diễn chuỗi hoặc dãy bit từ yêu cầu thực tế và giữ đúng các bất biến dữ liệu.

## 1. Chuỗi là dãy ký hiệu có thứ tự

Gọi **Σ** là bảng ký hiệu gồm các ký hiệu được phép xuất hiện. Một chuỗi độ dài **n** là:

\[
S=(s_0,s_1,\ldots,s_{n-1}),\qquad s_i\in\Sigma.
\]

Nếu **Σ = {A, B, C}**, chuỗi **ABCA** có độ dài 4, ký hiệu ở vị trí 2 là C khi đánh chỉ số từ 0. Chuỗi rỗng **ε** có độ dài 0. Hai chuỗi **AB** và **BA** khác nhau vì thứ tự ký hiệu khác nhau; **AA** là chuỗi hợp lệ vì một ký hiệu có thể xuất hiện nhiều lần.

| Phép toán logic | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **length(S)** | Đếm số ký hiệu theo đơn vị đã quy định | length(ABC) = 3 |
| **S[i]** | Lấy ký hiệu thứ i | ABC[1] = B |
| **concat(S, T)** | Ghép T vào sau S | AB + CA = ABCA |
| **slice(S, l, r)** | Lấy đoạn từ l đến trước r | slice(ABCA, 1, 3) = BC |
| **equal(S, T)** | Kiểm tra các ký hiệu tương ứng có bằng nhau | AB khác BA |
| **find(S, P)** | Tìm mẫu P trong S | find(ABCA, BC) = 1 |
| **insert/delete** | Thêm hoặc loại bỏ một đoạn | Chèn X vào AB tạo AXB |

**Câu hỏi bắt buộc trước khi cài đặt:** độ dài và chỉ số đang tính theo ký hiệu nào? Nếu một ký hiệu là *byte*, chuỗi UTF-8 tiếng Việt có thể dài hơn số điểm mã Unicode. Nếu ký hiệu là *cụm người dùng nhìn thấy*, lại cần quy tắc phân đoạn văn bản phức tạp hơn.

## 2. Byte, code unit, code point và grapheme cluster

Khi xử lý văn bản, bốn khái niệm dưới đây thường bị gọi chung là “ký tự”, nhưng không tương đương:

| Khái niệm | Đơn vị | Ví dụ và hệ quả |
| --- | --- | --- |
| **Byte** | 8 bit dữ liệu | UTF-8 dùng từ 1 đến 4 byte để biểu diễn một code point Unicode. |
| **Code unit** | Đơn vị của dạng mã hóa, như byte trong UTF-8 hoặc nhóm 16 bit trong UTF-16 | Điểm mã ngoài BMP trong UTF-16 cần hai code unit (*surrogate pair*). |
| **Code point** | Giá trị số Unicode, ví dụ U+00E1 | Chữ **á** có dạng điểm mã dựng sẵn U+00E1. |
| **Grapheme cluster** | Cụm các điểm mã thường được người đọc nhìn như một ký tự | Chữ a cộng dấu sắc kết hợp có thể hiển thị thành một chữ á. |

Ví dụ cùng nhìn như chữ **á** nhưng có hai dãy điểm mã:

~~~text
Dạng dựng sẵn:        "\u00E1"  = U+00E1             (1 code point)
Dạng dấu kết hợp:     "a\u0301" = U+0061 + U+0301     (2 code point)
~~~

Ở dạng dấu kết hợp, ký hiệu U+0301 là dấu sắc đặt sau chữ a. Hai dãy có thể hiển thị giống nhau nhưng **không bằng nhau khi so sánh từng code point**. Nếu ứng dụng muốn xem chúng tương đương, có thể áp dụng quy tắc **chuẩn hóa Unicode** như NFC trước khi so sánh. Không được tự mặc định mọi chuẩn hóa hoặc chuyển chữ thường đều phù hợp với mọi yêu cầu định danh, tìm kiếm hay bảo mật.

~~~python
import unicodedata

composed = "\u00E1"       # á, 1 code point
decomposed = "a\u0301"    # a + dấu sắc kết hợp, 2 code points

print(len(composed))         # 1
print(len(decomposed))       # 2
print(composed == decomposed)  # False
print(
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)  # True
~~~

Trong Python 3, **len(str)** đếm số code point trong chuỗi, không đếm số byte UTF-8 hay số grapheme cluster. Một emoji có thể được tạo từ nhiều code point và dấu nối; số lần bấm Backspace trong trình soạn thảo không nhất thiết bằng len của chuỗi.

Nếu yêu cầu là “đặt con trỏ ở ký tự thứ 5”, hệ thống phải xác định rõ vị trí thứ 5 được đếm theo **byte**, **code unit**, **code point** hay **grapheme**. Nhầm đơn vị có thể đặt con trỏ giữa một mã hóa nhiều byte hoặc tách dấu kết hợp khỏi chữ nền.

## 3. Mã hóa ký tự khác với cách tổ chức bộ nhớ

**Mã hóa** quyết định một code point được chuyển thành các đơn vị lưu trữ nào. **Cấu trúc dữ liệu** quyết định các đơn vị đó được đặt trong một vùng liên tiếp, nhiều mảnh, nút cây hay bộ đệm chia sẻ.

| Dạng mã hóa | Đơn vị lưu trữ | Đặc điểm | Rủi ro khi đánh chỉ số |
| --- | --- | --- | --- |
| **ASCII** | Một byte cho ký hiệu ASCII | Đơn giản và gọn cho dữ liệu chỉ thuộc ASCII | Không biểu diễn trực tiếp đầy đủ chữ tiếng Việt có dấu. |
| **UTF-8** | 1–4 byte/code point | Tương thích ASCII cho mã 0–127, phổ biến trong tệp và mạng | Byte thứ i không nhất thiết là code point thứ i. |
| **UTF-16** | 1–2 code unit 16 bit/code point | Dùng surrogate pair cho code point ngoài BMP | Chỉ số code unit có thể nằm giữa một cặp surrogate. |
| **UTF-32** | 1 code unit 32 bit/code point | Vị trí code point thuận tiện vì code unit cố định | Tốn nhiều byte với văn bản chủ yếu ASCII. |

~~~python
word = "Aá"
print(len(word))                   # 2 code points
print(list(word.encode("utf-8")))  # [65, 195, 161] => 3 byte
print(word.encode("utf-16-le"))    # b'A\x00\xe1\x00'
~~~

Với UTF-8, A là byte **0x41**, còn á là hai byte **0xC3 0xA1**. Cắt chỉ một byte **0xC3** rồi giải mã độc lập sẽ gây lỗi vì thiếu byte tiếp nối.

~~~python
data = "Aá".encode("utf-8")   # b'A\xc3\xa1'
print(data[:1].decode("utf-8"))  # A
print(data[1:].decode("utf-8"))  # á

# data[1:2].decode("utf-8")
# UnicodeDecodeError: cắt giữa một code point
~~~

Dùng UTF-8 **không buộc** phải dùng một buffer nguyên khối: chuỗi UTF-8 cũng có thể được lưu dưới dạng nhiều mảnh của rope hoặc view tham chiếu tới bộ đệm gốc. Cần phân biệt **quy tắc diễn giải byte** và **bố trí các byte**.

## 4. Lưu chuỗi trong vùng byte liên tiếp

Một biểu diễn phổ biến là dãy byte nằm liên tục trong bộ nhớ. Với địa chỉ gốc **B**, byte thứ **i** có địa chỉ **B + i**, với **0 ≤ i < byte_length**.

~~~text
Văn bản "CAT" ở ASCII hoặc UTF-8:

Địa chỉ:       B       B+1     B+2
             ┌──────┬──────┬──────┐
Byte:        │ 0x43 │ 0x41 │ 0x54 │
             └──────┴──────┴──────┘
Ký hiệu:       C       A       T
~~~

Vùng liên tiếp thuận lợi cho việc đọc byte theo chỉ số trong **O(1)**, duyệt tuần tự và tận dụng cache. Nhưng chương trình cần biết **dữ liệu kết thúc ở đâu**. Hai lựa chọn cơ bản là **ký hiệu canh gác** và **độ dài tường minh**.

### 4.1. Chuỗi kết thúc bằng byte NUL

Chuỗi kiểu C truyền thống kết thúc bằng byte **NUL** (giá trị 0, ký hiệu trong C là **'\0'**):

~~~c
char name[] = "CAT";
~~~

Mảng thực tế chứa **4 byte**: C, A, T và NUL.

~~~text
name[]      = [ 'C' ][ 'A' ][ 'T' ][ '\0' ]
chỉ số            0      1      2       3
strlen(name) = 3
sizeof(name) = 4     (ngay nơi name là mảng char)
~~~

Ưu điểm: API chỉ cần nhận con trỏ tới byte đầu và có thể quét tới NUL. Hạn chế:

- **strlen** phải quét tới NUL nên mất **O(n)** theo số byte trước NUL, nếu không có metadata độ dài.
- Một byte NUL ở giữa làm các hàm chuỗi C truyền thống xem dữ liệu kết thúc tại đó, dù các byte phía sau vẫn tồn tại.
- Nếu vùng không chứa NUL trong phạm vi có thể đọc, việc dùng hàm yêu cầu chuỗi C kết thúc hợp lệ có thể gây truy cập ngoài vùng nhớ và hành vi không xác định.
- **strlen đếm byte**, không phải số code point hay “chữ” trong tiếng Việt.

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char payload[] = {'A', '\0', 'B'};
    printf("sizeof = %zu\n", sizeof payload);   /* 3 byte */
    printf("strlen = %zu\n", strlen(payload));  /* 1 byte */
    return 0;
}
~~~

**strlen(payload)** trả 1 vì gặp NUL sau A, trong khi toàn bộ payload có 3 byte. Dữ liệu nhị phân nên dùng dãy byte kèm **độ dài tường minh**, không dùng strlen để tính kích thước.

### 4.2. Chuỗi lưu độ dài riêng (*counted string*)

Một cách biểu diễn khác ghi rõ số đơn vị dữ liệu logic:

~~~text
StringBuffer
 ├── data   ──────→ [ 'C' ][ 'A' ][ 'T' ]
 └── length = 3
~~~

Lợi ích: lấy **length** trong **O(1)** nếu metadata đã được duy trì, có thể chứa byte NUL ở giữa và thuận tiện cho API nhận cặp **(pointer, length)**. Đổi lại, sau mọi thao tác sửa, metadata phải tiếp tục phản ánh **đúng đơn vị đang đếm**.

Nếu buffer chứa UTF-8 và length tính theo byte, nó không tự động cho biết số code point hoặc grapheme. Một thư viện cũng có thể dùng **cả length riêng và NUL cuối** để tương thích với nhiều API; cần quy định rõ NUL có được tính trong length hay không.

## 5. Chuỗi động với buffer, size và capacity

Khi thường xuyên nối thêm dữ liệu, một buffer chỉ vừa đủ có thể buộc cấp phát mới ở mỗi lần nối. Chuỗi động có thể áp dụng cơ chế của **mảng động**:

~~~text
ByteString
  buffer   ─────→ [ H ][ e ][ l ][ l ][ o ][ -- ][ -- ][ -- ]
  size     = 5        số byte dữ liệu có hiệu lực
  capacity = 8        tổng số ô byte được cấp

Bất biến: 0 ≤ size ≤ capacity
~~~

Thêm một byte khi **size < capacity** thường chỉ cần ghi vào ô đang trống và tăng size, mất **O(1)**. Khi buffer đầy, hệ thống cấp phát vùng lớn hơn, sao chép dữ liệu cũ và cập nhật metadata, một lần có thể tốn **O(n)** theo số byte hiện có. Với chính sách tăng dung lượng hình học (chẳng hạn gấp đôi), thêm từng byte vào cuối có chi phí **O(1) khấu hao** qua một chuỗi thao tác.

Với chuỗi UTF-8, nối một code point có thể ghi từ 1 đến 4 byte; nối thêm chuỗi dài **m byte** cần tối thiểu **Ω(m)** để ghi các byte mới trong buffer liền khối, ngoài chi phí mở rộng nếu có. Không thể kết luận “nối hai chuỗi bất kỳ luôn O(1)” chỉ vì còn capacity.

Chèn **XY** vào giữa buffer đang chứa **ABCD**:

~~~text
Trước: [ A ][ B ][ C ][ D ][ -- ][ -- ]
Sau:   [ A ][ B ][ X ][ Y ][ C ][ D ]
~~~

Phải dịch phần đuôi **CD** sang phải. Với n byte và vị trí chèn i, có thể phải dịch **n-i** byte, nên chèn đầu mảng có chi phí **Θ(n)** trong trường hợp xấu. Xóa giữa cũng có thể phải dịch phần đuôi để giữ thứ tự. Với văn bản UTF-8, vị trí chèn/xóa phải ở **ranh giới code point hợp lệ**, hoặc phải chấp nhận dữ liệu không còn là văn bản UTF-8 hợp lệ.

Các bất biến quan trọng gồm **0 ≤ size ≤ capacity**, chỉ vùng **[0,size)** chứa dữ liệu logic và, nếu ứng dụng yêu cầu chuỗi UTF-8 hợp lệ, không được tạo trạng thái công khai chứa byte cắt dở một code point.

## 6. Chuỗi bất biến, lát cắt và chia sẻ bộ nhớ

Một **chuỗi bất biến** (*immutable string*) không cho phép thay đổi nội dung của giá trị chuỗi sau khi tạo. Nhiều ngôn ngữ cấp cao dùng mô hình này để dễ chia sẻ, tránh sửa ngoài ý muốn và hỗ trợ các API chỉ đọc.

~~~python
s = "HELLO"
t = s
s = s + "!"

print(t)  # HELLO
print(s)  # HELLO!
~~~

Theo ngữ nghĩa Python, phép nối tạo **giá trị chuỗi mới**; biến t vẫn giữ giá trị cũ. Chi tiết tối ưu bên trong phụ thuộc triển khai, nhưng với biểu diễn chuỗi nguyên khối, tạo chuỗi mới từ hai chuỗi dài n và m đơn vị thường phải sao chép **Θ(n+m)** đơn vị.

### Lát cắt sao chép và lát cắt dạng view

Giả sử ta cần đoạn từ chỉ số l đến trước r của chuỗi S, độ dài k = r-l. Có hai nhóm biểu diễn kết quả:

| Lựa chọn | Cách lưu | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Copy** | Vùng nhớ mới chứa đúng đoạn được chọn | Sở hữu dữ liệu riêng, không phụ thuộc tuổi thọ nguồn | Thời gian và bộ nhớ dữ liệu **Θ(k)**. |
| **View chia sẻ** | Giữ tham chiếu đến nguồn, offset và length | Có thể tạo bằng **O(1)** metadata | Phải bảo đảm nguồn còn sống; có thể giữ cả bộ đệm lớn trong bộ nhớ; không bảo đảm có NUL cuối view. |

~~~text
Bộ đệm gốc:  [ A ][ B ][ C ][ D ][ E ][ F ]
                  └───────┬───────┘
View "BCD":       offset = 1, length = 3
                  dùng chung vùng dữ liệu gốc
~~~

View có thể chỉ chứa vài trường metadata nhưng vẫn khiến **toàn bộ bộ đệm gốc** hàng chục megabyte được giữ lại nếu view tiếp tục tham chiếu nó. Khi nguồn có thể sửa hoặc cấp phát lại, cần hợp đồng rõ ràng: cấm sửa trong thời gian view tồn tại, sao chép dữ liệu, dùng cơ chế quản lý vòng đời, hoặc cung cấp snapshot bất biến.

**String interning** là kỹ thuật dùng chung một bản lưu cho nhiều chuỗi bằng nhau (chẳng hạn tên trường hoặc định danh lặp lại). Nó tiết kiệm dữ liệu trùng nhưng cần bảng quản lý, có thể làm tăng thời gian sống của các đối tượng và không tự động giúp mọi phép xử lý chuỗi nhanh hơn.

## 7. Cấu trúc phù hợp khi sửa văn bản dài

Buffer liền nhau có lợi khi duyệt, tìm kiếm hoặc đọc byte ngẫu nhiên; nhưng nếu liên tục chèn/xóa ở giữa văn bản dài, việc dịch phần đuôi có thể tốn kém. Một số biểu diễn khác chấp nhận thêm metadata để giảm việc di chuyển dữ liệu.

### 7.1. Gap buffer: giữ vùng trống ở vị trí đang chỉnh sửa

**Gap buffer** duy trì một khoảng trống ở giữa bộ đệm. Nội dung logic là phần trước gap **ghép với** phần sau gap:

~~~text
Nội dung logic ban đầu: "HELLOWORLD"

buffer: [ H ][ E ][ L ][ L ][ O ][ -- ][ -- ][ -- ][ W ][ O ][ R ][ L ][ D ]
                                khoảng trống (gap)

Gõ "!" ngay tại gap:
buffer: [ H ][ E ][ L ][ L ][ O ][ ! ][ -- ][ -- ][ W ][ O ][ R ][ L ][ D ]
logic:  "HELLO!WORLD"
~~~

Khi con trỏ vẫn gần gap và gap còn chỗ, chèn/xóa có thể rất nhanh. Muốn chỉnh sửa tại vị trí xa, hệ thống phải **di chuyển gap** bằng cách dịch các phần tử, tốn thời gian theo khoảng cách di chuyển. Khi hết gap cần mở rộng bộ đệm. Bất biến quan trọng: **byte trong gap không phải dữ liệu logic**; các thao tác truy cập phải ánh xạ chỉ số logic qua gap đúng cách.

### 7.2. Rope: biểu diễn chuỗi bằng cây các mảnh

**Rope** tổ chức chuỗi qua một cây, mỗi lá thường lưu một đoạn văn bản. Các nút chứa thông tin độ dài hoặc trọng số để định vị phần tử dựa trên vị trí:

~~~text
                  [ tổng 11 đơn vị ]
                    /           \
               [ "HELLO" ]   [ " WORLD" ]
                  5                6
~~~

Thay vì sao chép cả hai chuỗi khi nối, rope có thể tạo một nút mới nối hai cây con. Việc tạo nút có thể **O(1)** nếu tạm bỏ qua cân bằng, nhưng giữ cây có chiều cao hợp lý và cập nhật metadata có thể cần thêm công việc. Trên rope cân bằng, thao tác định vị theo chỉ số thường là **O(log n)**, so với **O(1)** để lấy byte theo chỉ số trong mảng liên tiếp. Rope phù hợp khi văn bản lớn cần nối, chia, chèn, xóa nhiều.

Rope cũng phải chọn đơn vị trọng số: **byte, code unit hay code point**. Nếu từng nút chỉ lưu số byte mà API lại yêu cầu tìm grapheme thứ k, dữ liệu metadata đó chưa đủ để thực hiện trực tiếp yêu cầu.

### 7.3. Piece table: kết hợp những đoạn dữ liệu bất biến

**Piece table** thường có một buffer chứa văn bản ban đầu, một buffer chứa văn bản mới được thêm, cùng danh sách hoặc cây các “mảnh” tham chiếu đến những đoạn của hai buffer:

~~~text
original = "HELLOWORLD"
add      = "!"

pieces:
 (original, start=0, length=5) -> "HELLO"
 (add,      start=0, length=1) -> "!"
 (original, start=5, length=5) -> "WORLD"

Chuỗi logic = "HELLO!WORLD"
~~~

Khi chèn thêm, hệ thống có thể chỉ thêm dữ liệu vào buffer add và chỉnh danh sách mảnh, thay vì chép lại toàn bộ original. Việc tìm mảnh chứa một vị trí, gộp mảnh, hoàn tác và duy trì chỉ mục vẫn có chi phí. Nếu dùng danh sách mảnh đơn giản, truy cập vị trí xa có thể phải duyệt nhiều mảnh; dùng cây với tổng độ dài lưu ở nút có thể giảm chi phí định vị nhưng phức tạp hơn.

| Biểu diễn | Thao tác thường thuận lợi | Chi phí cần cân nhắc |
| --- | --- | --- |
| **Buffer liên tiếp** | Duyệt nhanh; lấy byte tại chỉ số | Chèn/xóa giữa dịch nhiều phần tử; cấp phát lại khi tăng dung lượng. |
| **Gap buffer** | Chèn/xóa gần con trỏ hiện tại | Di chuyển gap xa có thể tốn O(n). |
| **Rope** | Nối/chia/sửa chuỗi dài bằng mảnh | Quản lý cây, cân bằng, metadata; truy cập vị trí không còn đơn giản O(1). |
| **Piece table** | Chỉnh sửa, giữ tham chiếu văn bản gốc, phục vụ undo | Tìm vị trí và quản lý nhiều mảnh; xuất chuỗi hoàn chỉnh phải ghép dữ liệu. |

Không có biểu diễn nào luôn tốt hơn các biểu diễn khác. Số lượng mảnh, chiến lược cân bằng, kiểu mã hóa, kích thước văn bản và tần suất thao tác thực tế đều ảnh hưởng đến hiệu năng.

## 8. Dãy bit là một kiểu chuỗi đặc biệt

Nếu bảng ký hiệu chỉ có **Σ = {0, 1}**, ta có **chuỗi nhị phân** (*bit string*), chẳng hạn **10110010**. Một sự khác biệt lớn nằm ở việc chọn biểu diễn:

- **Văn bản** gồm ký tự '0' và '1': với ASCII/UTF-8, tám ký hiệu chiếm tám byte dữ liệu.
- **Dãy bit đóng gói** (*packed bit sequence*): mỗi ký hiệu là một bit thực, nên tám bit logic có thể chứa trong một byte.

~~~text
8 ký hiệu logic:  1 0 1 1 0 0 1 0

Dạng ASCII:  [ '1' ][ '0' ][ '1' ][ '1' ][ '0' ][ '0' ][ '1' ][ '0' ]
                          8 byte

Dạng bit:    [ 1 0 1 1 0 0 1 0 ]
                    1 byte
~~~

**Quy ước thứ tự bit phải được nói rõ.** Nếu bit logic thứ 0 được xếp ở **bit cao nhất (MSB)**, dãy 10110010 tạo byte 0xB2. Nếu bit logic thứ 0 xếp vào **bit thấp nhất (LSB)**, cùng một dãy theo thứ tự chỉ số cho byte có giá trị khác.

### Ví dụ: đóng gói dãy bit theo thứ tự LSB trước

Quy ước ở ví dụ: bit logic tại chỉ số i nằm trong byte thứ **i // 8**, tại vị trí **i % 8** đếm từ bit thấp nhất.

~~~python
def pack_bits(bits):
    """Đóng gói bit logic thứ 0 vào bit thấp nhất của byte đầu."""
    data = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        if bit not in (0, 1):
            raise ValueError("Mỗi phần tử phải là 0 hoặc 1")
        if bit:
            data[i // 8] |= 1 << (i % 8)
    return bytes(data), len(bits)


def get_bit(data, bit_length, i):
    if not (0 <= i < bit_length):
        raise IndexError(i)
    return (data[i // 8] >> (i % 8)) & 1


bits = [1, 0, 1, 1, 0, 0, 1, 0, 1]
packed, length = pack_bits(bits)
print(packed.hex())                  # 4d01
print(length)                        # 9 bit logic
print(get_bit(packed, length, 8))    # 1
~~~

Dãy 9 bit cần **2 byte**, có tổng cộng 16 vị trí bit; bảy vị trí cuối là **bit đệm**, không phải dữ liệu. Bởi vậy cần lưu **bit_length** riêng hoặc truyền độ dài logic qua giao thức. Bất biến: chỉ số hợp lệ là **0 ≤ i < bit_length**, thao tác đọc không được xem các bit đệm là phần tử thực.

Đóng gói tiết kiệm gần tám lần phần bộ nhớ **dữ liệu ký hiệu** so với chuỗi ASCII '0'/'1' cho dãy lớn. Bù lại, đọc/ghi bit cần mặt nạ và dịch bit; chèn giữa có thể buộc dịch nhiều bit. Các phép AND, OR, XOR và đếm bit 1 có thể tận dụng thao tác trên từ máy, thích hợp cho tập cờ trạng thái, bitmap và một số chỉ mục.

## 9. Chi phí thao tác phụ thuộc vào đơn vị và biểu diễn

Gọi **n** là độ dài chuỗi theo **đơn vị được phân tích**, **m** là độ dài chuỗi nối vào hoặc mẫu cần tìm, **k** là độ dài đoạn cắt. Trong cột mảng liên tiếp, đơn vị được xem là có kích thước cố định; với UTF-8, **byte** là đơn vị cố định nhưng **code point** có độ dài từ 1 đến 4 byte.

| Phép toán | Buffer các đơn vị cố định | Cấu trúc nhiều mảnh hoặc mã hóa biến độ dài |
| --- | --- | --- |
| Lấy đơn vị tại chỉ số i | **O(1)** sau kiểm tra biên | Rope cân bằng định vị thường **O(log n)**; tìm code point thứ i trong UTF-8 có thể cần quét nếu thiếu chỉ mục. |
| Lấy length đã lưu riêng | **O(1)** | Cũng có thể **O(1)** nếu metadata luôn đúng; không có nghĩa số grapheme tính ra miễn phí. |
| Duyệt toàn bộ n đơn vị | **Θ(n)** | Phải xem n đơn vị, có thêm chi phí đi qua nút/mảnh. |
| Nối để tạo buffer mới | **Θ(n+m)** khi phải chép dữ liệu | Rope có thể chỉ tạo nút kết nối, nhưng còn chi phí cân bằng/cập nhật. |
| Thêm m đơn vị vào cuối buffer còn chỗ | **Θ(m)** để ghi dữ liệu | Có thể nối mảnh mới tùy cấu trúc. |
| Chèn/xóa ở giữa buffer | **O(n+m)** trong trường hợp xấu | Gap buffer rẻ khi gần gap; rope/piece table tránh dịch toàn bộ nhưng phải tìm vị trí. |
| Cắt và **sao chép** k đơn vị | **Θ(k)** | View chia sẻ có thể tạo bằng **O(1)** metadata; vật liệu hóa lại tốn Θ(k). |
| Tìm mẫu bằng thử mọi vị trí và so sánh tuần tự | Có thể **O(nm)** ở trường hợp xấu | KMP có thể tìm trong **O(n+m)** theo số ký hiệu; chi phí giải mã/chỉ mục phụ tính riêng. |

Với mảng phần tử cố định kích thước w, địa chỉ phần tử là:

\[
\operatorname{ADDR}(A[i])=B+i\,w.
\]

Trong UTF-8, code point thứ i có thể chiếm từ 1 đến 4 byte: **không thể dùng một w cố định cho mọi code point**. Muốn lấy code point thứ i, có thể duyệt qua các ranh giới mã hóa từ đầu, hoặc duy trì bảng offset/chỉ mục phụ (đổi lấy bộ nhớ và chi phí cập nhật). Truy cập **byte thứ i** và truy cập **grapheme thứ i** là hai phép toán khác nhau.

**Một tên hàm không xác định đủ ngữ nghĩa.** Chẳng hạn substring(start, count) có thể đếm start theo byte, UTF-16 code unit, code point hoặc grapheme. Khi thiết kế API, nên dùng tên/kiểu rõ ràng như **byte_offset**, **code_point_index**, **grapheme_range** để tránh dịch sai vị trí giữa các hệ thống.

## 10. Bất biến cấu trúc và an toàn khi xử lý chuỗi

Một biểu diễn đúng cần giữ **bất biến về bộ nhớ**, **ngữ nghĩa chuỗi** và **mã hóa** (nếu dữ liệu được công bố là văn bản).

| Bất biến | Ví dụ | Hậu quả khi vi phạm |
| --- | --- | --- |
| Phạm vi lưu trữ | **0 ≤ length ≤ capacity**; vùng [0,length) hợp lệ | Đọc/ghi vượt vùng cấp phát. |
| Quy ước kết thúc | Chuỗi C có NUL trong phạm vi cấp phát | Hàm strlen quét vượt biên. |
| Metadata độ dài | length đúng theo số byte/code unit được chọn | Cắt thiếu hoặc xử lý thừa dữ liệu. |
| Mã hóa hợp lệ | Dữ liệu công bố UTF-8 phải tạo thành dãy byte UTF-8 hợp lệ | Cắt giữa code point tạo lỗi giải mã. |
| Ranh giới sửa văn bản | Vị trí thao tác phù hợp đơn vị chỉnh sửa đã quy định | Xóa nửa grapheme, tách dấu kết hợp. |
| Chia sẻ và vòng đời | View không tham chiếu vùng đã giải phóng | Con trỏ treo hoặc giá trị bị sửa ngoài ý muốn. |
| Rope/gap buffer | Độ dài nút con đúng; gap bị bỏ qua khi dựng chuỗi logic | Sai vị trí hoặc mất đoạn văn bản. |
| Dãy bit | bit_length đúng, thứ tự bit nhất quán | Đọc bit đệm hoặc đảo sai bit. |

**Xử lý dữ liệu không hợp lệ:** khi nhận byte từ mạng/tệp, hệ thống cần chính sách rõ ràng: báo lỗi, từ chối, hoặc thay ký tự lỗi theo mục đích. Việc tự sửa văn bản trước khi dùng làm định danh có thể tạo ra các trường hợp không mong muốn.

**Chuẩn hóa và so sánh:** với tìm kiếm, có thể cần NFC, NFD, casefold hoặc quy tắc ngôn ngữ cụ thể. Chuyển hoa/thường không luôn có ánh xạ một-một; so sánh theo thứ tự từ điển tự nhiên không đồng nghĩa với so sánh byte. Hãy tách rõ **so sánh dữ liệu chính xác** và **so sánh văn bản dành cho người dùng**.

## 11. Lựa chọn biểu diễn theo ứng dụng

| Tình huống | Thao tác và yêu cầu | Biểu diễn nên cân nhắc |
| --- | --- | --- |
| **Gói dữ liệu mạng** | Giữ nguyên byte 0x00, đọc/ghi theo byte offset, biết kích thước gói | Byte buffer kèm length; có thể có capacity nếu ghép gói. |
| **Tên người dùng, tên sản phẩm** | Hiển thị Unicode, tìm kiếm, so sánh có chính sách chuẩn hóa | Kiểu chuỗi Unicode thư viện; quy định rõ code point/grapheme và normalization. |
| **Trình biên tập văn bản** | Chèn/xóa tại con trỏ, undo/redo, tài liệu dài | Gap buffer, rope hoặc piece table. |
| **Tập cờ trạng thái lớn** | Truy cập bit, AND/OR, đếm bit 1 | Dãy bit đóng gói với bit_length tường minh. |
| **Từ khóa trùng lặp nhiều lần** | Lưu nhiều bản giống hệt, thường so sánh theo khóa | Cân nhắc interning hoặc chia sẻ chuỗi bất biến. |

Quy trình chọn:

1. **Định nghĩa ký hiệu:** byte, code unit, code point, grapheme hay bit? Length tính đơn vị gì?
2. **Xác định phép toán chủ đạo:** đọc ngẫu nhiên, duyệt, tìm kiếm, nối, chèn/xóa, tạo view hay thao tác bit?
3. **Chọn quy tắc mã hóa:** UTF-8/UTF-16/UTF-32, ASCII hoặc nhị phân; có cần byte NUL ở giữa không?
4. **Chọn cách giữ bộ nhớ và bất biến:** buffer liên tiếp, length/capacity, view, rope, gap buffer hay piece table?
5. **So sánh chi phí:** thời gian đọc/ghi, chuyển dữ liệu, bộ nhớ bổ sung, chỉ mục phụ và chi phí giải mã/chuẩn hóa.
6. **Thử các ca biên:** chuỗi rỗng, rất dài, dấu kết hợp, emoji nhiều điểm mã, NUL ở giữa, chuỗi lỗi mã hóa và thất bại cấp phát.

Không có một kiểu chuỗi luôn tối ưu. Buffer liền nhau có thể đơn giản và nhanh cho chuỗi nhỏ chủ yếu để đọc; với tài liệu lớn thường xuyên sửa giữa, cấu trúc chia mảnh có thể phù hợp hơn. **Ngữ nghĩa của đơn vị chỉ số và tính đúng đắn** cần được làm rõ trước khi đo hiệu năng.

## 12. Bài tập tự kiểm tra

**Bài 1 — Thứ tự ký hiệu.** Với **Σ={0,1}**, có bao nhiêu chuỗi độ dài 3? Chuỗi 010 có giống 100 không?

*Đáp án:* Có **2³ = 8** chuỗi. Hai chuỗi khác nhau vì các vị trí ký hiệu khác nhau.

**Bài 2 — Byte và Unicode.** Trong Python, len("Aá") và len("Aá".encode("utf-8")) bằng bao nhiêu?

*Đáp án:* Lần lượt **2 điểm mã** và **3 byte**; A chiếm 1 byte và á chiếm 2 byte trong UTF-8.

**Bài 3 — NUL ở giữa.** Vùng byte **['X', 0x00, 'Y']** có 3 byte. Hàm strlen của C sẽ trả bao nhiêu? Có nên dùng nó để tính kích thước gói?

*Đáp án:* Trả **1**, vì gặp NUL sau X. Muốn tính đủ ba byte phải lưu hoặc truyền độ dài riêng.

**Bài 4 — Chèn giữa.** Buffer đang có 100.000 byte và muốn chèn 10 byte ngay đầu. Một mảng liên tiếp giữ thứ tự có thể phải dịch bao nhiêu byte? Cấu trúc nào giảm chi phí nếu thường sửa ở gần con trỏ?

*Đáp án:* Có thể phải dịch gần **100.000 byte**, ngoài ghi 10 byte mới. **Gap buffer** giúp sửa gần gap hiệu quả; rope/piece table phù hợp trong các trường hợp khác.

**Bài 5 — View chia sẻ.** Vì sao một view dài 10 byte vẫn có thể khiến chương trình giữ hàng chục MB dữ liệu?

*Đáp án:* View có thể giữ tham chiếu tới buffer nguồn lớn, khiến toàn bộ buffer chưa được giải phóng.

**Bài 6 — Dãy bit.** Dãy 9 bit đóng gói cần ít nhất bao nhiêu byte? Vì sao cần bit_length?

*Đáp án:* Cần **ceil(9/8) = 2 byte**. Hai byte có 16 vị trí bit, nên phải biết 9 bit nào là dữ liệu logic và 7 bit nào là đệm.

**Bài 7 — Chuẩn hóa.** Vì sao hai chuỗi gồm **U+00E1** và **U+0061 U+0301** có thể nhìn giống nhau nhưng không bằng nhau khi so sánh code point?

*Đáp án:* Một chuỗi gồm một điểm mã, chuỗi kia gồm hai điểm mã. Nếu ứng dụng cần xem chúng tương đương theo chuẩn Unicode, có thể chuẩn hóa cả hai về **NFC** trước khi so sánh.

---

**Ghi nhớ:** Chuỗi là **dãy ký hiệu có thứ tự**; biểu diễn vật lý có thể là **byte liên tiếp, chuỗi có độ dài, buffer động, view chia sẻ, rope, gap buffer, piece table hoặc dãy bit đóng gói**. Khi phân tích, luôn xác định **đơn vị ký hiệu và chỉ số**, **mã hóa**, **bất biến** và **phép toán chủ đạo**. Chính những lựa chọn đó quyết định chi phí thời gian, bộ nhớ và tính đúng đắn của giải pháp.
