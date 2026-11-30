# Chuỗi con được sao chép hay chia sẻ vùng lưu trữ

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Chuỗi và dãy bit

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuỗi con sở hữu bản sao (copy)** với **lát nhìn chia sẻ vùng lưu trữ (view/slice)**, từ đó xác định chi phí thời gian và bộ nhớ của thao tác lấy chuỗi con.
2. Giải thích **quyền sở hữu (ownership)**, **thời gian sống (lifetime)**, **aliasing** và hiện tượng giữ một bộ đệm lớn chỉ vì một chuỗi con nhỏ.
3. Đọc được ví dụ thực tế của **Python str/bytes/memoryview**, **C++ std::string/std::string_view**, và hiểu vì sao ngữ nghĩa khác nhau giữa các ngôn ngữ.
4. Phân biệt **vị trí byte, code point, UTF-16 code unit và ký tự người dùng nhìn thấy**, tránh cắt sai ranh giới Unicode.
5. Áp dụng cùng cách suy nghĩ cho **dãy bit được đóng gói**, kể cả các lát cắt bắt đầu giữa một byte, và chọn chiến lược lưu trữ phù hợp với bài toán.

## 1. Một chuỗi con dài 20 byte có thể giữ lại bộ đệm 10 MiB

Giả sử hệ thống đọc một tệp nhật ký dài 10 MiB, chỉ cần giữ lại mã phiên dài 20 byte ở giữa tệp. Có ít nhất hai cách biểu diễn kết quả:

- **Sao chép:** Tạo một vùng lưu trữ mới chứa 20 byte; mã phiên có thể tồn tại độc lập sau khi tệp gốc được giải phóng.
- **Chia sẻ:** Lưu thông tin mô tả vùng con của bộ đệm gốc (ví dụ tham chiếu, offset và độ dài); không cần chép 20 byte, nhưng vùng dữ liệu gốc phải tiếp tục hợp lệ trong suốt thời gian dùng view.

~~~text
                     BỘ ĐỆM GỐC 10 MiB
              +------------------------------------+
              |  ...  | mã phiên 20 B |  ...       |
              +------------------------------------+
                        /             \
                       /               \
                 SAO CHÉP             CHIA SẺ
                       |                 |
                       v                 v
             +----------------+   +--------------------+
             | 20 byte riêng  |   | source, offset,    |
             |                |   | length = 20        |
             +----------------+   +--------------------+
               sở hữu dữ liệu      tham chiếu bộ đệm gốc
~~~

Nếu giữ rất nhiều chuỗi con để tra cứu nhanh, việc **copy** có thể tốn thời gian và bộ nhớ. Ngược lại, nếu chỉ giữ vài chuỗi con rất nhỏ trong thời gian dài, một **view** có thể khiến bộ đệm lớn không được thu hồi. Cùng một kết quả logic nhưng cách biểu diễn quyết định chi phí và rủi ro khác nhau.

**Câu hỏi trọng tâm:** Khi viết **substring**, **slice** hoặc **subview**, kết quả có thực sự **sở hữu các byte mới**, hay chỉ **trỏ vào dữ liệu đang tồn tại**?

## 2. Hai mô hình: bản sao và view

### 2.1. Chuỗi con được sao chép

Giả sử chuỗi nguồn gồm n đơn vị lưu trữ và chuỗi con dài k đơn vị.

~~~text
Nguồn: [ A B C D E F G H ]
            |-----|
          đoạn [2, 5)

Bản sao:    [ C D E ]
~~~

Trong mô hình sao chép:

- Kết quả có **vùng lưu trữ độc lập** cho các đơn vị được trích ra, trừ những tối ưu đặc biệt mà API cho phép.
- Chi phí tạo bản sao thường **O(k) thời gian** để chép k đơn vị và **O(k) bộ nhớ** cho dữ liệu kết quả.
- Giải phóng hoặc thay đổi cách quản lý nguồn sau đó không tự làm dữ liệu đã sao chép mất hiệu lực.
- Đổi lại, tạo nhiều bản sao có thể tốn bộ nhớ và băng thông sao chép; với đối tượng nhỏ, chi phí cấp phát cũng đáng lưu ý.

Nếu dữ liệu được sao chép là **tham chiếu đến đối tượng** thay vì byte thuần, sao chép container không đồng nghĩa sao chép sâu các đối tượng bên trong. Bài này tập trung vào chuỗi và bộ đệm byte.

### 2.2. Chuỗi con là một view

Một view có thể được mô hình hóa bằng bộ ba **(source, start, length)** hoặc **(pointer, length)**, tùy môi trường:

~~~text
source: [ A B C D E F G H ]
                ^     ^
view:      start=2, length=3

Đọc view[0] -> source[2] -> C
Đọc view[1] -> source[3] -> D
Đọc view[2] -> source[4] -> E
~~~

Nếu đã biết offset và length theo đúng đơn vị chỉ số của API, việc tạo view thường có thể thực hiện bằng **O(1) thời gian** và **O(1) metadata**, không phụ thuộc k. Dữ liệu k đơn vị vẫn tồn tại trong nguồn; view **không sở hữu một bản sao của chúng**.

Nhưng **O(1) cho thao tác tạo view không đồng nghĩa bộ nhớ thực sự chỉ còn O(1)**. Nếu view cần nguồn còn sống, toàn bộ vùng chứa gốc có thể bị giữ lại. Trong hệ thống không tự quản lý lifetime, một view tới bộ nhớ đã bị giải phóng còn có thể trở thành tham chiếu không hợp lệ.

### 2.3. So sánh trực tiếp

| Khía cạnh | Sao chép chuỗi con | Chia sẻ vùng lưu trữ (view) |
| --- | --- | --- |
| Dữ liệu mới của đoạn dài k | Thường tạo k đơn vị mới | Không sao chép payload khi tạo view |
| Thời gian tạo | Thường **O(k)** | Thường **O(1)** nếu chỉ lập offset/length |
| Bộ nhớ bổ sung trực tiếp | **O(k)** | **O(1)** metadata |
| Phụ thuộc nguồn sau khi tạo | Thường độc lập | Nguồn phải còn hợp lệ |
| Nguồn được phép thay đổi | Kết quả byte đã sao chép không đổi theo nguồn | View vào bộ nhớ khả biến có thể quan sát thay đổi |
| Nguy cơ giữ nguồn lớn | Thường không | Có, nếu view giữ nguồn sống |
| Nguy cơ treo tham chiếu | Ít với bản sao sở hữu hợp lệ | Có trong môi trường view không sở hữu/lifetime không được bảo đảm |
| Phù hợp khi | Chỉ giữ phần nhỏ lâu dài, cần dữ liệu độc lập | Xử lý nhiều đoạn ngắn hạn, tránh copy, nguồn sống đủ lâu |

Các mức phức tạp là mô hình điển hình; một API cụ thể có thể có tối ưu như trả về cùng đối tượng cho toàn bộ chuỗi, hoặc biểu diễn đặc biệt cho chuỗi rỗng.

## 3. Các bất biến cần giữ khi biểu diễn chuỗi con

Với một lát cắt được diễn tả bằng **start** và **length** trên nguồn có n đơn vị:

~~~text
0 <= start <= n
0 <= length <= n - start
end_exclusive = start + length
0 <= start <= end_exclusive <= n
~~~

Đây là cách ghi an toàn hơn việc chỉ kiểm tra **start + length <= n**, đặc biệt trong ngôn ngữ có số nguyên kích thước cố định mà phép cộng có thể tràn trước khi so sánh.

**Bất biến về nội dung:** Đối với j trong miền **0 ≤ j < length**, phần tử thứ j của view là phần tử **source[start + j]** theo đơn vị chỉ số đã công bố.

**Bất biến về lifetime:** Nếu view trỏ trực tiếp vào bộ nhớ nguồn, mọi phép đọc qua view cần được thực hiện khi vùng nhớ đó vẫn tồn tại, được phép truy cập và chưa bị một thao tác cấp phát lại làm vô hiệu địa chỉ.

**Bất biến về khả biến:** Với view có quyền ghi, cập nhật dữ liệu cần phản ánh đúng quy tắc chia sẻ; nếu API cam kết dữ liệu không đổi, không được cho phép sửa qua một đường truy cập khác phá cam kết ấy.

**Đặc tả phải nói rõ đơn vị chỉ số:** start = 3 có thể nghĩa là **byte thứ tư**, **code point thứ tư**, **UTF-16 code unit thứ tư** hoặc **bit thứ tư**. Các giá trị này không luôn trùng nhau.

## 4. Python str: slicing cho giá trị chuỗi mới theo ngữ nghĩa bất biến

Trong Python, **str** là chuỗi Unicode bất biến. Phép cắt **text[left:right]** tạo kết quả chuỗi tương ứng với đoạn ký tự theo chỉ số Python:

~~~python
text = "cau truc du lieu"
part = text[4:8]

assert part == "truc"
assert len(part) == 4
assert text == "cau truc du lieu"
~~~

Trong CPython thông thường, cắt một đoạn thực sự ngắn hơn nguồn phải tạo dữ liệu chuỗi con nên chi phí thường là **O(k)** cho đoạn k code point. Tuy nhiên, có tối ưu đặc biệt cho một số kết quả, chẳng hạn cắt toàn bộ hoặc chuỗi rỗng. **Không dùng phép so sánh id hay toán tử is để suy ra hợp đồng sở hữu bộ nhớ của str slice.**

Vì **str bất biến**, người dùng không thể sửa một ký tự tại vị trí đã biết để kiểm tra aliasing. Mô hình giá trị của str giúp sử dụng kết quả độc lập về mặt nội dung: phép nối, thay thế hay cắt tạo những giá trị chuỗi thích hợp, không sửa trực tiếp chuỗi cũ.

### Độ dài và đơn vị chỉ số của str

Với Python **str**, **len** đếm **Unicode code point**, không trực tiếp đếm byte UTF-8 và cũng không nhất thiết đếm số ký tự người dùng cảm nhận:

~~~python
composed = "\u00e9"          # é: một code point
decomposed = "e\u0301"       # e + dấu sắc kết hợp: hai code point

assert len(composed) == 1
assert len(decomposed) == 2
assert composed != decomposed  # Chưa chuẩn hóa Unicode

assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3
~~~

Do đó, khi nói độ dài k và chi phí sao chép O(k), phải nêu rõ đang đếm đơn vị gì; byte lưu trữ thực tế của Unicode phụ thuộc biểu diễn runtime.

## 5. Python bytes và memoryview: bản sao so với view trên byte

Với dữ liệu nhị phân, Python có hai giao diện hữu ích để thấy trực tiếp khác biệt:

- **bytes** là dãy byte bất biến. Cắt một đoạn thông thường bằng **raw[left:right]** thường tạo đối tượng bytes chứa bản sao của đoạn (một số trường hợp đặc biệt có thể được tối ưu).
- **memoryview** tạo một **lát nhìn** lên bộ đệm hỗ trợ buffer protocol; cắt một view một chiều với bước 1 thường chỉ tạo view con, không sao chép payload.

~~~python
raw = b"header=OK;tail"

owned = raw[7:9]                    # bytes của b"OK"
view = memoryview(raw)[7:9]         # View cùng hai byte từ raw

assert owned == b"OK"
assert view.tobytes() == b"OK"
assert len(view) == 2

# Tạo bản sao sở hữu dữ liệu từ view khi cần:
snapshot = view.tobytes()
assert snapshot == b"OK"
view.release()
~~~

**Điểm khác nhau:** **owned** đã chứa chuỗi byte kết quả của phép cắt; **view** còn tham chiếu đến vùng lưu trữ ban đầu. **view.tobytes()** chủ động tạo bytes chứa bản sao dữ liệu view, với thời gian và bộ nhớ O(k).

### View trên nguồn khả biến: thay đổi sẽ được quan sát

~~~python
buffer = bytearray(b"header=OK;tail")
view = memoryview(buffer)[7:9]

assert view.tobytes() == b"OK"

buffer[8] = ord("X")
assert view.tobytes() == b"OX"  # View nhìn vào cùng bộ đệm

view.release()
buffer.extend(b"!")            # Đã giải phóng view, có thể đổi kích thước
~~~

Khi **memoryview** còn xuất một vùng nhớ từ **bytearray**, thao tác thay đổi kích thước bytearray (chẳng hạn append/extend) có thể bị từ chối bằng **BufferError**. Quy tắc này giúp ngăn thay địa chỉ bộ đệm trong khi vẫn có view đang sử dụng. Không phải mọi ngôn ngữ có cơ chế bảo vệ tương tự.

**Lưu ý:** View chia sẻ một bộ đệm khả biến là một trường hợp **aliasing**: hai tên khác nhau có thể quan sát hoặc chỉnh sửa cùng dữ liệu. Một bản sao **bytes** lấy từ cùng đoạn trước khi sửa vẫn giữ các byte của bản sao.

### Lưu chuỗi con nhỏ có thể giữ cả nguồn lớn

~~~python
def retain_view(payload):
    # Trả về view của 16 byte đầu; giữ nguồn payload còn liên quan tới view.
    return memoryview(payload)[:16]


def retain_copy(payload):
    # Đối với bytes, cắt đoạn con thông thường tạo bytes kết quả.
    return payload[:16]


huge = b"x" * (10 * 1024 * 1024)
small_view = retain_view(huge)
small_copy = retain_copy(huge)
~~~

Nếu xóa tên **huge** nhưng vẫn giữ **small_view**, dữ liệu nền mà view tham chiếu vẫn cần còn sống. Đổi sang bản sao khi chỉ lưu một ít dữ liệu trong thời gian dài có thể giúp vùng nguồn được giải phóng sau khi các tham chiếu khác biến mất.

Không dùng phép đo **sys.getsizeof(small_view)** để kết luận toàn bộ chi phí bộ nhớ: phép đo đó không cộng toàn bộ vùng nguồn được giữ sống thông qua tham chiếu.

## 6. C++: std::string::substr sao chép, std::string_view::substr chia sẻ

C++ cung cấp hai API có tên gần giống nhau nhưng hợp đồng bộ nhớ khác nhau:

- **std::string::substr(pos, count)** trả một đối tượng **std::string** sở hữu nội dung chuỗi con; việc tạo nội dung có chi phí tuyến tính theo độ dài được sao chép.
- **std::string_view::substr(pos, count)** trả một **std::string_view** không sở hữu dữ liệu, thường chỉ điều chỉnh con trỏ và độ dài, có thể tạo với O(1).

~~~cpp
#include <cassert>
#include <string>
#include <string_view>

int main() {
    std::string source = "abcdef";

    std::string owned = source.substr(1, 3);
    std::string_view whole(source);
    std::string_view shared = whole.substr(1, 3);

    assert(owned == "bcd");
    assert(shared == "bcd");

    source[2] = 'X';          // Chỉ sửa một ký tự, không đổi độ dài source.
    assert(owned == "bcd"); // Bản sao không đổi.
    assert(shared == "bXd"); // View quan sát dữ liệu gốc.
}
~~~

**std::string_view** không tự kéo dài lifetime của **std::string** nguồn. Người viết mã phải bảo đảm dữ liệu nguồn còn sống và con trỏ chưa bị vô hiệu. Nếu nguồn bị hủy, hoặc một thao tác tăng dung lượng làm tái cấp phát bộ đệm, view cũ có thể trở thành **dangling view**.

### Lỗi trả view của biến cục bộ

~~~cpp
#include <string>
#include <string_view>

// SAI: source bị hủy ngay khi hàm kết thúc.
std::string_view broken() {
    std::string source = "temporary text";
    return std::string_view(source).substr(0, 9);
}

// ĐÚNG: trả một bản sao sở hữu dữ liệu.
std::string safe() {
    std::string source = "temporary text";
    return source.substr(0, 9);
}
~~~

Không được dùng kết quả của **broken()** để truy cập dữ liệu: nó trỏ đến bộ nhớ không còn thuộc một chuỗi sống hợp lệ. Các cơ chế kiểm tra lifetime trong ngôn ngữ khác, như bộ kiểm tra mượn của Rust, được thiết kế để hạn chế những lỗi tương tự.

### Khi nào sử dụng string_view?

String view hữu ích cho **tham số chỉ đọc**, bộ phân tích cú pháp xử lý dữ liệu trong phạm vi nguồn còn sống, hoặc phép tách nhiều đoạn tạm thời. Nó không tự thêm ký tự kết thúc **NUL** vào cuối đoạn; vì vậy, không được giả định **view.data()** là một C-string kết thúc đúng tại **view.size()**. Nếu một API C cần chuỗi kết thúc NUL, hãy tạo vùng lưu trữ thích hợp và kiểm tra nội dung đầu vào.

## 7. Go và Rust: ví dụ về cùng ý tưởng dưới mô hình lifetime khác nhau

### Go: lát cắt chuỗi thường dùng chung dữ liệu nền

Trong Go, **string** là một dãy byte bất biến, và chỉ số khi cắt **s[i:j]** là **chỉ số byte**, không tự động là ranh giới ký tự Unicode. Trong các triển khai Go thông dụng, chuỗi con có thể **chia sẻ bộ nhớ dữ liệu nền** với chuỗi lớn.

~~~go
package main

import (
    "fmt"
    "strings"
)

func main() {
    large := strings.Repeat("a", 1<<20) // Khoảng 1 MiB byte.
    sub := large[:10]

    // Chủ động tạo bản sao khi chỉ cần giữ chuỗi con nhỏ lâu dài.
    owned := strings.Clone(sub)
    fmt.Println(sub, owned)
}
~~~

**strings.Clone** cung cấp cách yêu cầu tạo bản sao chuỗi (với những trường hợp đặc biệt như chuỗi rỗng được xử lý theo hợp đồng của thư viện). Nếu chỉ giữ chuỗi con ngắn từ một nguồn rất lớn, bản sao có thể tránh việc dữ liệu nền lớn bị giữ lại chỉ vì đoạn nhỏ ấy.

Không nên xem mọi phép cắt chuỗi ở mọi phiên bản/runtime là một cam kết có cùng layout nội bộ. Điều cần xác định là **hợp đồng và hành vi triển khai của môi trường đang dùng**.

### Rust: &str là lát nhìn mượn

Rust phân biệt **String** sở hữu dữ liệu UTF-8 với **&str** mượn một đoạn UTF-8 hợp lệ. Bộ kiểm tra lifetime hạn chế trường hợp view sống lâu hơn dữ liệu mà nó mượn.

~~~rust
fn main() {
    let text = String::from("Xin chào");
    let first: &str = &text[0..3]; // "Xin", ranh giới byte hợp lệ.
    assert_eq!(first, "Xin");

    let owned: String = first.to_owned(); // Sao chép thành chuỗi sở hữu.
    assert_eq!(owned, "Xin");
}
~~~

Chỉ số lát cắt **&str** trong Rust được đo bằng **byte** và phải trùng ranh giới ký tự UTF-8. Cắt giữa các byte của một code point sẽ gây lỗi khi chạy; viết thuật toán xử lý Unicode cần lưu ý điều kiện này.

## 8. So sánh API: tên giống nhau không bảo đảm cùng cách lưu

| Ngôn ngữ/API | Đơn vị cắt cơ bản | Mô hình phổ biến |
| --- | --- | --- |
| **Python str[a:b]** | Unicode code point | Giá trị str bất biến; cắt đoạn thông thường tạo nội dung chuỗi con |
| **Python bytes[a:b]** | Byte | Đoạn con thông thường được sao chép thành bytes |
| **Python memoryview(buf)[a:b]** | Phần tử bộ đệm; thường là byte với B-format | View chia sẻ buffer; cần quản lý nguồn và khả biến |
| **C++ std::string::substr** | Phần tử kiểu char; thường là byte của dữ liệu UTF-8 | Tạo **std::string** sở hữu kết quả |
| **C++ std::string_view::substr** | Phần tử kiểu char | View không sở hữu; người gọi bảo đảm lifetime |
| **Go string[a:b]** | Byte | Thường chia sẻ dữ liệu nền trong runtime phổ biến; chuỗi bất biến |
| **Rust &str[a..b]** | Byte tại ranh giới UTF-8 | Lát mượn; kiểm tra lifetime và ranh giới UTF-8 |
| **Java String.substring** | UTF-16 code unit | Java hiện đại thường tạo biểu diễn chuỗi con riêng; hành vi cấp phát là chi tiết triển khai |
| **JavaScript String.slice** | UTF-16 code unit | Cách copy hay share phụ thuộc engine; không suy ra ownership từ tên slice |

Đây là bảng định hướng lựa chọn API, **không phải cam kết về từng byte cấp phát** của tất cả phiên bản thư viện. Với bài toán bị giới hạn bộ nhớ nghiêm ngặt, hãy kiểm tra tài liệu của runtime đang triển khai và đo đường đi xử lý thực tế.

## 9. Ranh giới Unicode: một chuỗi con có thể cắt đúng byte mà sai ký tự

Với văn bản Unicode, cần phân biệt ít nhất bốn cách đo vị trí:

| Đơn vị | Định nghĩa ngắn | Hệ quả |
| --- | --- | --- |
| **Byte** | Đơn vị lưu trữ 8 bit | UTF-8 có ký tự chiếm nhiều byte; cắt tùy ý có thể làm mất tính hợp lệ |
| **UTF-16 code unit** | Đơn vị 16 bit | Một ký tự ngoài BMP thường dùng hai code unit; cắt giữa cặp surrogate làm chuỗi không hoàn chỉnh theo ý nghĩa ký tự |
| **Unicode code point** | Một giá trị mã Unicode | Một ký tự người dùng nhìn thấy có thể gồm nhiều code point |
| **Grapheme cluster** | Cụm ký tự người dùng cảm nhận | Cần quy tắc phân đoạn Unicode; không luôn trùng code point |

Ví dụ:

~~~text
Ký tự hiển thị:       é
Cách 1: U+00E9        -> 1 code point, UTF-8 dài 2 byte
Cách 2: U+0065 U+0301 -> 2 code point, UTF-8 dài 3 byte

Cả hai có thể được người dùng nhìn thấy như cùng một ký tự.
~~~

Một view tính offset bằng **byte** cần bảo đảm ranh giới không cắt ngang mã UTF-8 nếu nó được dùng dưới dạng văn bản hợp lệ. Một API tính index theo code point không thể áp thẳng các offset đó vào bộ đệm byte mà không có bước chuyển đổi.

### Ví dụ cắt sai ranh giới UTF-8 bằng Python bytes

~~~python
utf8 = "Việt".encode("utf-8")

# Lấy một byte ở giữa một ký tự nhiều byte có thể tạo UTF-8 không hợp lệ.
half = utf8[2:3]
try:
    half.decode("utf-8")
except UnicodeDecodeError:
    pass
else:
    raise AssertionError("Expected invalid UTF-8 segment")

# Khi cắt theo chỉ số của str, không chia đôi code point:
assert "Việt"[2:3] == "ệ"
~~~

Độ chính xác của **substring** không chỉ là không vượt biên: phải đúng **đơn vị chỉ số** và đúng **ngữ nghĩa văn bản** mà người dùng mong muốn.

## 10. Dãy bit: view có thể bắt đầu giữa byte

Dãy bit thường được **đóng gói**: một byte chứa 8 bit. Vì vậy, cắt đoạn bit **khác** cắt đoạn byte.

Giả sử quy ước đánh số bit **từ trái sang phải, bit cao (MSB) trước**:

~~~text
Byte nguồn:         1 0 1 1 0 0 1 0     = 0b10110010
Chỉ số bit:         0 1 2 3 4 5 6 7

Lát bit [3, 7):           1 0 0 1        = bốn bit "1001"
~~~

Kết quả **[3, 7)** có bốn bit. Điểm bắt đầu là bit số 3, **không nằm tại ranh giới byte**. Một view bit cần lưu tối thiểu:

~~~text
(buffer, start_bit, bit_length, bit_order)

Đọc bit j:
absolute_bit = start_bit + j
byte_index   = absolute_bit // 8
shift        = 7 - (absolute_bit % 8)    # Nếu MSB-first
result       = (buffer[byte_index] >> shift) & 1
~~~

Giữ cùng một view dưới dạng bit riêng biệt có thể tránh sao chép, nhưng yêu cầu nhớ **offset và thứ tự bit**. Nếu tạo bản sao đóng gói gọn thành các byte mới, có thể phải dịch/mask để chuẩn hóa bit đầu về offset 0; sao chép k bit tốn **O(k)** thao tác trong mô hình xử lý từng bit.

### Ví dụ Python: view logic cho dãy bit đóng gói

~~~python
class BitView:
    def __init__(self, data, start_bit, bit_length):
        self._bytes = memoryview(data)
        total_bits = len(self._bytes) * 8
        if not (0 <= start_bit <= total_bits
                and 0 <= bit_length <= total_bits - start_bit):
            self._bytes.release()
            raise ValueError("invalid bit range")
        self._start = start_bit
        self._length = bit_length

    def __len__(self):
        return self._length

    def bit_at(self, index):
        if not (0 <= index < self._length):
            raise IndexError("bit index out of range")
        position = self._start + index
        byte_index = position // 8
        shift = 7 - position % 8  # MSB-first.
        return (self._bytes[byte_index] >> shift) & 1

    def release(self):
        self._bytes.release()


source = bytes([0b10110010])
view = BitView(source, 3, 4)
assert [view.bit_at(i) for i in range(len(view))] == [1, 0, 0, 1]
view.release()
~~~

Đây là **view logic** có chi phí tạo **O(1)** ngoài metadata và vùng memoryview; nó không sao chép các bit. Mỗi phép **bit_at** mất **O(1)**. Nếu nguồn là bytearray và được chỉnh sửa trong lúc view còn hợp lệ, kết quả đọc qua view có thể thay đổi theo nguồn.

**Trong thực tế**, thư viện dãy bit có thể chọn LSB-first, lưu bit vào từ máy 32/64-bit, nén dữ liệu hoặc hỗ trợ phép toán trên nhiều bit cùng lúc. Khi thiết kế giao diện phải ghi rõ thứ tự bit, quy tắc đệm cuối byte, quyền sửa đổi và đời sống của bộ đệm.

## 11. Rủi ro khi dùng chung vùng lưu trữ

### 11.1. Giữ nguồn lớn ngoài ý muốn

Nếu một đối tượng view giữ tham chiếu nguồn thì việc chỉ giữ chuỗi con nhỏ có thể **giữ toàn bộ vùng nguồn**. Đây là một dạng **memory retention**, không nhất thiết là rò rỉ theo nghĩa “mất khả năng giải phóng”: vùng nhớ vẫn có đường tham chiếu hợp lệ nhưng lâu hơn dự kiến.

**Cách xử lý:** Khi kết quả nhỏ cần sống lâu hơn nguồn, hãy chủ động sao chép đúng đoạn cần thiết, sau đó bỏ các tham chiếu không còn dùng. Phải phân biệt việc tạo bản sao với việc xóa tên biến: nguồn chỉ được thu hồi khi không còn tham chiếu hoặc quyền sở hữu nào giữ nó.

### 11.2. View treo (dangling) và bộ đệm bị cấp phát lại

Một **non-owning view** như std::string_view không bảo đảm dữ liệu nguồn còn sống. Trả view của biến cục bộ hoặc giữ view qua lần tái cấp phát là lỗi lifetime. Trong C++, đọc view đã treo có thể là **undefined behavior**.

**Cách xử lý:** Làm rõ ai sở hữu nguồn, giới hạn phạm vi sử dụng view và không giữ view qua thao tác làm vô hiệu bộ đệm. Nếu lifetime phức tạp, cân nhắc trả bản sao sở hữu.

### 11.3. Aliasing khi nguồn khả biến

Hai view trỏ đến cùng một bytearray có thể thấy thay đổi của nhau. Nếu một phần xử lý giả định dữ liệu đầu vào không đổi, một phần khác sửa nguồn sẽ khiến kết quả phụ thuộc vào thời điểm truy cập.

**Cách xử lý:** Công bố rõ read-only hay writable, dùng bản sao khi cần snapshot ổn định, đồng bộ truy cập khi nhiều luồng cùng sửa dữ liệu.

### 11.4. Thông tin nhạy cảm lưu lâu hơn dự kiến

Giữ một view nhỏ trỏ vào bộ đệm lớn có thể khiến các byte **không thuộc lát cắt** tiếp tục tồn tại trong bộ nhớ. Trong ứng dụng xử lý thông tin nhạy cảm, cần xem xét vòng đời cả **bộ đệm gốc**, không chỉ phần chuỗi con được đưa vào kết quả.

### 11.5. Bản sao không phải lúc nào cũng là snapshot của đối tượng phức tạp

Với byte bất biến, bản sao byte thường độc lập về nội dung. Nhưng với container chứa **tham chiếu đến các đối tượng khả biến**, cắt danh sách có thể sao chép container mà các đối tượng phần tử vẫn được chia sẻ. Không được chuyển kết luận “byte slice độc lập” sang mọi kiểu dữ liệu có tên slice.

## 12. Chọn copy hay view theo workload

| Tình huống | Lựa chọn nên cân nhắc | Lý do |
| --- | --- | --- |
| Phân tích một gói tin trong một hàm, nguồn còn sống suốt hàm | **View** | Giảm cấp phát và sao chép nhiều đoạn tạm |
| Lưu ID 20 byte được tách từ tệp 10 MiB trong nhiều giờ | **Copy** | Tránh giữ bộ đệm lớn chỉ vì ID nhỏ |
| Trả kết quả ra khỏi phạm vi sở hữu bộ đệm C++ cục bộ | **Copy** hoặc giao diện chuyển ownership | View không sở hữu có thể treo |
| Đọc một vùng byte và muốn quan sát thay đổi nguồn có kiểm soát | **Writable view** | Cần aliasing có chủ đích và quy tắc đồng bộ |
| Xử lý bản ghi bất biến, có nhiều đoạn con nhưng tất cả cùng sống theo bản ghi | **View** | Chia sẻ nguồn an toàn nếu lifetime được bảo đảm |
| Lưu nhiều đoạn từ dữ liệu Unicode | Tùy đơn vị chỉ số và lifetime | Phải tránh cắt giữa code point/grapheme ngoài yêu cầu |
| Dãy bit đóng gói cần đọc vùng không trùng byte | **Bit view** hoặc copy có bit-shift/mask | Byte slice trực tiếp không mô tả đủ offset bit |

**Quy tắc lựa chọn theo trình tự:**

1. **Xác định hợp đồng của API:** Copy hay view? Đơn vị chỉ số là gì? Có bảo đảm tính bất biến không?
2. **Xác định thời gian sống:** Nguồn có còn hợp lệ trong toàn bộ thời gian kết quả được giữ không?
3. **Ước lượng tỷ lệ độ dài:** Kích thước nguồn n so với chuỗi con k và thời gian giữ kết quả. Nếu k rất nhỏ, n rất lớn, giữ view lâu có thể đắt.
4. **Xem xét khả biến và aliasing:** Có cần snapshot? Có thể có ghi đồng thời? Có thao tác làm cấp phát lại nguồn không?
5. **Đánh giá chi phí thực tế:** Nhiều bản sao O(k) có thể tạo áp lực cấp phát; nhiều view O(1) có thể giữ sống nguồn lớn và gây áp lực bộ nhớ.

### Hai chi phí không nên đánh đồng

Đối với một chuỗi con dài k từ nguồn n:

~~~text
Copy:
  thời gian tạo: thường O(k)
  dữ liệu bổ sung: thường O(k)
  nguồn lớn: có thể được giải phóng khi hết tham chiếu khác

View:
  thời gian tạo: thường O(1)
  metadata: thường O(1)
  vùng nguồn cần tiếp tục sống: có thể là O(n)
~~~

**Chữ O(1) của view mô tả công việc tạo mô tả lát cắt**, không bảo đảm tổng lượng bộ nhớ đang được giữ bởi cả đồ thị tham chiếu chỉ là hằng số.

## 13. Ví dụ thiết kế API: tách một trường trong bản ghi

Xét bản ghi nhị phân có phần ASCII **user=linh;status=ok**. Ta muốn lấy giá trị **linh** giữa **user=** và dấu **;**.

~~~python
def user_range(record):
    prefix = b"user="
    start = record.find(prefix)
    if start < 0:
        raise ValueError("missing user field")

    left = start + len(prefix)
    right = record.find(b";", left)
    if right < 0:
        raise ValueError("missing field delimiter")
    return left, right


def extract_user_view(record):
    left, right = user_range(record)
    return memoryview(record)[left:right]


def extract_user_copy(record):
    left, right = user_range(record)
    return bytes(memoryview(record)[left:right])


record = b"user=linh;status=ok"
shared = extract_user_view(record)
owned = extract_user_copy(record)

assert shared.tobytes() == b"linh"
assert owned == b"linh"
shared.release()
~~~

Cả hai hàm trả về cùng **nội dung byte** nhưng khác hợp đồng:

- **extract_user_view** trả một view; người gọi phải hiểu nguồn cần sống đủ lâu và việc sửa nguồn (nếu khả biến) có thể ảnh hưởng kết quả.
- **extract_user_copy** tạo bytes sở hữu giá trị kết quả; hữu ích khi cần giữ lại chuỗi ngắn sau khi bỏ bản ghi gốc.

Việc **tìm vị trí dấu phân cách** bằng find có thể phải quét dữ liệu, nên tổng thời gian trích trường **không tự nhiên là O(1)** chỉ vì kết quả là view. Nếu chiều dài bản ghi n, bước xác định vị trí có thể **O(n)**; phần **tạo view** sau khi có hai ranh giới mới thường là **O(1)**. Bản sao thêm chi phí **O(k)** cho k byte kết quả.

Đây là điểm quan trọng khi phân tích cấu trúc dữ liệu: **tách chi phí tìm ranh giới khỏi chi phí tạo biểu diễn chuỗi con**.

## 14. Những ngộ nhận thường gặp

1. **“Hễ có tên substring thì phải sao chép.”** Không. API có thể trả copy, view hoặc có tối ưu riêng; phải đọc hợp đồng.
2. **“Slice luôn là O(1).”** Không. Python list/bytes slice thông thường sao chép; C++ string_view slice là view.
3. **“View O(1) nên chắc chắn tiết kiệm RAM.”** Không. View nhỏ có thể giữ lại bộ đệm nguồn rất lớn.
4. **“Chuỗi bất biến nghĩa là chuỗi con chắc chắn được sao chép.”** Không. Một số runtime có thể chia sẻ vùng lưu trữ bất biến.
5. **“Hai view có cùng nội dung thì độc lập.”** Không nhất thiết. Nếu cùng trỏ tới một bộ đệm khả biến, sửa nguồn có thể làm cả hai đổi kết quả.
6. **“View luôn an toàn vì có độ dài.”** Không. Độ dài không tự bảo đảm lifetime hoặc tính hợp lệ của con trỏ.
7. **“Vị trí ký tự và vị trí byte là một.”** Chỉ đúng với một số phạm vi dữ liệu; UTF-8 có code point nhiều byte, UTF-16 có surrogate pair.
8. **“Cắt dãy bit giống cắt mảng byte.”** Không nếu đoạn bắt đầu hoặc kết thúc giữa một byte; cần thêm offset và quy tắc bit order.
9. **“Dùng bộ đệm chung luôn tốt hơn copy.”** Không. Đổi ít thao tác chép dữ liệu lấy thêm ràng buộc lifetime, aliasing và memory retention.

## 15. Tự kiểm tra

**Câu 1.** Tệp nguồn 10 MiB, chuỗi con cần giữ 20 byte trong thời gian dài. Tạo view có lợi và hại gì so với copy?

**Câu 2.** Với source = b"abcdefgh" và view = memoryview(source)[2:5], nội dung view là gì? View giữ lại quan hệ gì với source?

**Câu 3.** Vì sao std::string_view trả từ std::string cục bộ trong một hàm là nguy hiểm?

**Câu 4.** Với bytearray đang có memoryview hợp lệ, vì sao một số thao tác thay đổi kích thước bytearray có thể bị từ chối?

**Câu 5.** Một thuật toán tìm ranh giới tốn O(n) rồi tạo view O(1). Có thể nói toàn bộ thuật toán tốn O(1) không?

**Câu 6.** Trong UTF-8, vì sao cắt theo offset byte tùy ý có thể tạo văn bản không hợp lệ? Chỉ số Python str và Rust &str có cùng đơn vị không?

**Câu 7.** Với byte 0b10110010, đánh số bit MSB-first từ 0 đến 7, đoạn [3, 7) chứa những bit nào?

**Câu 8.** Nêu một tình huống phải chủ động sao chép dữ liệu từ view dù thao tác này tốn O(k).

**Câu 9.** Trong C++, std::string::substr và std::string_view::substr khác nhau ở quyền sở hữu như thế nào?

**Câu 10.** Giả sử hai view cùng trỏ vào bytearray và một tác vụ thay đổi byte thứ ba. Điều gì xảy ra nếu byte đó thuộc cả hai view? Làm thế nào để một tác vụ cần snapshot ổn định tránh ảnh hưởng?

<details>
<summary>Gợi ý đáp án</summary>

1. View tránh chép 20 byte, thường O(1) để tạo; nhưng có thể giữ cả 10 MiB nguồn sống. Copy cần O(20) thao tác dữ liệu và vùng byte riêng, cho phép nguồn được giải phóng khi không còn tham chiếu khác.
2. Nội dung là **b"cde"**. View tham chiếu vùng byte của source, nên nguồn phải tiếp tục hợp lệ trong thời gian sử dụng view.
3. Chuỗi cục bộ bị hủy khi hàm kết thúc; view không sở hữu nên có thể trỏ đến bộ nhớ đã vô hiệu.
4. View còn sử dụng vùng nhớ hiện tại; thay đổi kích thước có thể làm địa chỉ vùng nhớ thay đổi, nên Python có cơ chế từ chối thao tác.
5. Không. Chi phí tổng vẫn có thể O(n) vì bước tìm ranh giới; O(1) chỉ áp dụng riêng cho thao tác tạo view sau khi biết ranh giới.
6. Một code point UTF-8 có thể chiếm nhiều byte; cắt giữa mã tạo dãy byte không hợp lệ. Python str đánh chỉ số theo **code point**, còn Rust &str dùng **offset byte tại ranh giới UTF-8**.
7. Các bit tại chỉ số 3, 4, 5, 6 là **1, 0, 0, 1**.
8. Khi lưu ID rất nhỏ từ bộ đệm cực lớn lâu dài, hoặc cần dữ liệu độc lập trước khi nguồn khả biến bị sửa/thu hồi.
9. std::string::substr trả string sở hữu nội dung chuỗi con; std::string_view::substr trả view không sở hữu và phụ thuộc lifetime nguồn.
10. Cả hai có thể quan sát byte đã đổi nếu cùng phủ vị trí đó. Tạo bản sao bytes hoặc dùng cơ chế bảo đảm bất biến/đồng bộ để có snapshot ổn định.

</details>

## Ghi nhớ

**Chuỗi con có cùng nội dung nhưng có thể được biểu diễn bằng bản sao độc lập hoặc một view chia sẻ dữ liệu.** Copy thường tốn **O(k)** thời gian và bộ nhớ cho k đơn vị được trích; view thường tạo trong **O(1)** nhưng phải duy trì nguồn hợp lệ và có thể giữ sống cả vùng n đơn vị.

Khi chọn cách biểu diễn chuỗi và dãy bit, hãy xác định rõ **đơn vị chỉ số**, **bất biến ranh giới**, **quyền sở hữu**, **lifetime**, **aliasing** và **memory retention**. Những yếu tố ấy quyết định chi phí thời gian, bộ nhớ và tính đúng của chương trình, tương tự các đánh đổi khi lựa chọn mảng, danh sách liên kết, bảng băm, cây, heap và đồ thị.
