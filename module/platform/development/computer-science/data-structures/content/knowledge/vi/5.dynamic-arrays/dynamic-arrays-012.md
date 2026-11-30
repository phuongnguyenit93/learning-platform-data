# So sánh mảng động với mảng cố định và danh sách liên kết

> **Chương:** Mảng động  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Khi cần lưu một dãy phần tử, ba lựa chọn thường được cân nhắc là **mảng cố định** (*fixed-size array*), **mảng động** (*dynamic array*) và **danh sách liên kết** (*linked list*). Cả ba đều có thể biểu diễn thứ tự `[A, B, C]`, nhưng chúng khác nhau ở cách tổ chức bộ nhớ, giới hạn kích thước, chi phí thêm/xóa, khả năng truy cập theo chỉ số và độ ổn định của tham chiếu tới phần tử.

Trong học phần cấu trúc dữ liệu, hiểu các khác biệt này tạo nền tảng để lựa chọn biểu diễn cho **stack, queue, bảng băm, cây, heap và đồ thị**. Bài học so sánh ba cách lưu dãy với các giả định rõ ràng, giải thích tại sao cùng là `O(n)` vẫn có thể chạy rất khác trong thực tế, và hướng dẫn quyết định dựa trên dạng thao tác của bài toán.

## 1. Xác định đúng ba đối tượng so sánh

### 1.1. Mảng cố định: độ dài hoặc dung lượng đã được ấn định

**Mảng có độ dài cố định** có số slot được xác định khi tạo và không tự đổi số slot trong suốt vòng đời. Ví dụ `std::array<int, 4>` trong C++ luôn có đúng bốn phần tử; không hỗ trợ thao tác thêm phần tử thứ năm.

Một biến thể thường gặp là **dãy có dung lượng cố định**: cấp trước `C` slot nhưng chỉ sử dụng `n` slot đầu, với bất biến `0 ≤ n ≤ C`. Dãy này có thể thêm/xóa *phần tử logic* đến giới hạn `C`, dù không thể tự cấp thêm slot. Cần phân biệt rõ hai cách dùng từ “cố định”:

| Kiểu sử dụng | Miền phần tử logic | Điều gì cố định? |
|---|---|---|
| Mảng độ dài cố định như `std::array<T, C>` | Đúng `C` phần tử thuộc mảng | Độ dài bằng `C`, không có `append` cho phần tử mới |
| Dãy tự quản lý trong bộ đệm cố định `C` slot | `n` phần tử, `0 ≤ n ≤ C` | Dung lượng tối đa `C`; `n` có thể tăng/giảm |

Trong các bảng chi phí tiếp theo, cột **mảng cố định** nói về *dãy có dung lượng cố định và có biến đếm `n`*, để có thể so sánh các thao tác thêm/xóa với hai lựa chọn còn lại. Nếu dùng đúng một `std::array<T, C>` độc lập thì thao tác thay đổi độ dài không có trong API của nó.

### 1.2. Mảng động: vùng lưu liên tiếp có thể mở rộng

Mảng động giữ các phần tử logic theo thứ tự trong **một bộ đệm slot liên tiếp**, với:

- `size = n`: số phần tử đang có;
- `capacity = C`: số slot hiện đã dành chỗ, thỏa `0 ≤ n ≤ C`;
- các chỉ số logic hợp lệ từ `0` đến `n-1`.

Khi còn chỗ, thêm cuối chỉ cần ghi vào slot `n`. Khi đầy, cấu trúc có thể cấp bộ đệm lớn hơn rồi sao chép/chuyển những phần tử hiện có. Nhờ đó độ dài không bị ràng buộc bởi một giới hạn `C` được chọn cố định từ đầu, dù trên thực tế vẫn chịu giới hạn bộ nhớ và API.

Ví dụ điển hình: `std::vector<T>` trong C++, `ArrayList` trong Java, hoặc `list` của **CPython** ở cấp độ cấu trúc dữ liệu (mảng các tham chiếu có khả năng tăng dung lượng).

### 1.3. Danh sách liên kết: dãy nút nối nhau bằng liên kết

Danh sách liên kết lưu thông tin trong các **nút** (*nodes*). Mỗi nút chứa một giá trị và liên kết đến nút tiếp theo; danh sách liên kết kép còn có liên kết tới nút trước.

```text
Danh sách liên kết đơn:
head ──▶ [A | next] ──▶ [B | next] ──▶ [C | null]

Danh sách liên kết kép:
head ──▶ [A | prev,next] ⇄ [B | prev,next] ⇄ [C | prev,next] ◀── tail
```

Các nút không cần nằm sát nhau trong bộ nhớ. Việc lấy nút theo **vị trí thứ `i`** thường phải duyệt qua liên kết, nhưng nếu đã có tham chiếu đến vị trí cần sửa, thay vài liên kết có thể đủ để chèn hoặc xóa trong `O(1)`.

Ta sẽ ghi rõ khi bảng dùng **danh sách liên kết kép có `head`, `tail` và số nút `n`**. Danh sách liên kết đơn có vài khác biệt quan trọng, nhất là khi xóa nút cuối.

## 2. Ba cách biểu diễn cùng một dãy

Giả sử dãy logic đều là `[A, B, C]`:

```text
(1) Bộ đệm cố định C = 5, n = 3
chỉ số      0     1     2     3     4
           [A]   [B]   [C]   [·]   [·]
            └ phần tử ┘     └ dự trữ ┘
Không tự tăng được quá 5 slot

(2) Mảng động n = 3, capacity = 5
chỉ số      0     1     2     3     4
           [A]   [B]   [C]   [·]   [·]
Có thể cấp một bộ đệm mới lớn hơn khi đầy

(3) Danh sách liên kết kép n = 3
           [A] ⇄ [B] ⇄ [C]
           head          tail
Mỗi nút có dữ liệu và liên kết, không cần chung một bộ đệm
```

**Giống nhau:** người dùng nhìn thấy dãy có thứ tự `A, B, C`. Các thao tác công khai phải giữ đúng ý nghĩa phần tử đầu, phần tử cuối và thứ tự các phần tử, dù biểu diễn nội bộ khác nhau.

**Khác nhau:** mảng tính vị trí từ chỉ số, còn danh sách liên kết phải theo đường nối giữa các nút. Mảng động có thể thay đổi kích thước bộ đệm; dãy dùng bộ đệm cố định không thể làm vậy. Danh sách liên kết thường cấp phát hoặc tái sử dụng một nút khi thêm phần tử thay vì tăng bộ đệm cho cả dãy.

## 3. Bảng so sánh thao tác và độ phức tạp

Đặt `n` là số phần tử logic hiện tại. Bảng giả định:

- Dãy có **thứ tự cần được giữ nguyên** khi chèn/xóa.
- Mảng cố định có bộ đệm `C` slot và biến `n`; mọi thao tác thêm phải thỏa `n < C`.
- Mảng động tăng dung lượng theo **cấp số nhân** khi cần mở rộng.
- Danh sách liên kết là loại **kép**, có `head` và `tail`. Cấp phát một nút được xem có chi phí hằng số trong mô hình phân tích.
- Không tính chi phí sao chép một giá trị có kích thước lớn hay chi phí của hàm so sánh tùy biến nếu chúng không hằng số.

| Thao tác | Mảng cố định (còn chỗ) | Mảng động | Liên kết kép | Giải thích |
|---|---|---|---|---|
| Lấy phần tử ở chỉ số `i` | `O(1)` | `O(1)` | `O(n)` xấu nhất | Mảng định vị trực tiếp; list duyệt liên kết |
| Thay phần tử tại vị trí đã tìm | `O(1)` | `O(1)` | `O(1)` nếu đã có nút | Không phải dịch các phần tử khác |
| Duyệt toàn bộ `n` phần tử | `O(n)` | `O(n)` | `O(n)` | Cùng số phần tử nhưng locality khác |
| Tìm giá trị trong dãy chưa sắp xếp | `O(n)` | `O(n)` | `O(n)` | Có thể phải kiểm tra mọi phần tử |
| Thêm vào đầu | `O(n)` | `O(n)` | `O(1)` | Mảng dịch dãy; list đổi liên kết đầu |
| Thêm vào cuối | `O(1)` | `O(1)` **khấu hao** | `O(1)` | Mảng động đôi lúc phải mở rộng |
| Chèn **tại chỉ số `k`** | `O(n)` xấu nhất | `O(n)` xấu nhất | `O(n)` xấu nhất | List phải tìm nút theo chỉ số trước |
| Chèn **tại nút đã biết** | `O(n)` xấu nhất | `O(n)` xấu nhất | `O(1)` | List chỉ sửa vài liên kết |
| Xóa đầu, giữ thứ tự | `O(n)` | `O(n)` | `O(1)` | Mảng dịch trái, list dời `head` |
| Xóa cuối | `O(1)` | `O(1)` nếu không thu nhỏ | `O(1)` | Danh sách kép có `tail.prev` |
| Xóa **nút đã biết** | `O(n)` xấu nhất | `O(n)` xấu nhất | `O(1)` | Với list kép có `prev` và `next` |
| Dung lượng khi đầy | Không thể thêm nếu không thay biểu diễn | Mở rộng được nếu đủ bộ nhớ | Cấp nút mới nếu đủ bộ nhớ | Mức linh hoạt khác nhau |

Bảng không nói rằng **mọi** linked list đều xóa cuối trong `O(1)`. Với **danh sách liên kết đơn** chỉ có `head` và `tail`, xóa cuối thường cần tìm nút ngay trước `tail`, tốn `O(n)`. Danh sách kép có thể đi tới `tail.prev` trong `O(1)`.

Tương tự, chèn “tại chỉ số `k`” của linked list không tự là `O(1)`: nếu chưa có nút cần chèn trước/sau, việc đi tới nút đó có thể chi phối toàn bộ thời gian.

### 3.1. Khi chỉ quan tâm truy cập theo chỉ số

Mảng cố định và mảng động dùng công thức định vị slot:
 
```text
address(A[i]) = base + i × sizeof(slot)
```

Với giả định slot có kích thước cố định và truy cập vùng nhớ cơ bản là hằng số, `A[i]` có chi phí `O(1)`.

Danh sách liên kết thường không có công thức địa chỉ cho “nút thứ `i`”. Để lấy nút thứ `i` phải theo `next` từ đầu (hoặc `prev` từ cuối nếu là danh sách kép); trong trường hợp xấu nhất tốn `O(n)`.

Đối với tác vụ đọc `A[k]` hàng triệu lần với `k` thay đổi, **mảng** thường phù hợp hơn cả về Big-O và tính cục bộ bộ nhớ.

### 3.2. Khi thường xuyên thay đổi giữa dãy

Giả sử cần chèn `X` vào giữa:

```text
Mảng:
[A | B | C | D | ·]
        ↑ chèn X tại chỉ số 2
[A | B | X | C | D]   // C, D bị dời

Danh sách liên kết:
[A] ⇄ [B] ⇄ [C] ⇄ [D]
           ↑ chèn trước nút C đã biết
[A] ⇄ [B] ⇄ [X] ⇄ [C] ⇄ [D]
```

Với danh sách liên kết kép, nếu đã có **iterator hoặc tham chiếu hợp lệ** đến nút `C`, chèn trước nó chỉ cần sửa một số lượng hữu hạn liên kết, `O(1)`. Nếu API yêu cầu “chèn tại chỉ số 2”, phải tìm nút ở chỉ số đó; toàn thao tác vẫn có thể là `O(n)`.

Trong mảng, tìm chỉ số là `O(1)` nhưng **dịch những phần tử đứng sau** có thể tốn `O(n)`. Mảng động còn có thể cần cấp lại nếu đã đầy.

## 4. Mảng cố định và mảng động: khác biệt lớn nhất là chính sách dung lượng

Hai cách biểu diễn này đều có thể lưu slot liên tiếp, nên tính chất truy cập chỉ số và quét tuần tự khá giống nhau. Khác biệt nằm ở khả năng tăng độ dài và chi phí quản lý bộ đệm.

### 4.1. Mảng cố định: chi phí dễ dự đoán, giới hạn rõ

Một dãy dùng bộ đệm cố định `C` slot có thể cấp dung lượng ngay từ lúc khởi tạo. Khi `n < C`, thêm cuối có thể là `O(1)` mà không phát sinh **lần cấp lại bộ đệm**. Khi `n = C`, thao tác thêm phải báo đầy, từ chối hoặc chuyển sang một cấu trúc khác theo hợp đồng.

Ưu điểm:

- Không phải mở rộng và sao chép toàn bộ bộ đệm trong quá trình sử dụng bình thường.
- Có thể đặt giới hạn bộ nhớ dễ kiểm soát khi số phần tử tối đa biết trước.
- Dữ liệu liên tiếp, thuận tiện cho quét tuần tự và truy cập theo chỉ số.

Nhược điểm:

- Chọn `C` quá thấp sẽ không chứa đủ dữ liệu.
- Chọn `C` quá cao có thể giữ nhiều dung lượng không dùng đến.
- Không tự xử lý được tình huống số phần tử vượt quá giới hạn.

**“Cố định” không đồng nghĩa “nằm trên stack”.** Một đối tượng `std::array` có thể là biến cục bộ, thành viên của đối tượng được cấp trên heap hoặc đối tượng có thời hạn lưu trữ tĩnh; điều cần quan tâm là **độ dài cố định**, không phải vị trí cấp phát cụ thể.

### 4.2. Mảng động: tăng kích thước linh hoạt với chi phí không đều

Mảng động có thể dành chỗ thêm theo một chính sách như nhân đôi dung lượng:

```text
Lúc đầu:
size = 3, capacity = 4
[A | B | C | ·]

append(D):
size = 4, capacity = 4
[A | B | C | D]

append(E): bộ đệm đã đầy
cấp lại, ví dụ capacity = 8
size = 5, capacity = 8
[A | B | C | D | E | · | · | ·]
```

Nếu mỗi khi đầy mảng tăng capacity theo cấp số nhân, tổng số phần tử sao chép khi thực hiện `n` lần thêm cuối từ trạng thái rỗng là `O(n)`. Do đó thời gian **khấu hao** của `append` là `O(1)`, nhưng **một lần riêng lẻ** đúng lúc mở rộng có thể tốn `O(n)`.

Điểm đánh đổi là bộ nhớ dự trữ `capacity - size` slot và khả năng cấp lại vùng lưu. Nếu biết trước cần lưu khoảng `k` phần tử, một API như `std::vector::reserve(k)` có thể giúp giảm số lần cấp lại; thao tác `reserve` không tự làm tăng số phần tử logic.

### 4.3. Mảng động không thay được mọi vai trò của mảng cố định

Nếu hệ thống có giới hạn nghiêm ngặt về thời gian tối đa của một thao tác, một lần `append` buộc phải mở rộng bộ đệm có thể gây độ trễ không mong muốn. Khi số phần tử tối đa biết trước và hữu hạn, bộ đệm cố định thường dễ kiểm soát giới hạn bộ nhớ/cấp phát hơn.

Ngược lại, nếu dữ liệu có thể tăng không lường trước và lượng sử dụng biến động mạnh, mảng động tiện dụng hơn việc đoán trước một `C` quá lớn hoặc quá nhỏ. Nhưng “động” vẫn không có nghĩa vô hạn: cấp phát có thể thất bại, và container có giới hạn kích thước của riêng nó.

## 5. So sánh bộ nhớ và tốc độ chạy thực tế

### 5.1. Chi phí bộ nhớ

Gọi `w` là số byte cho một slot giá trị hoặc tham chiếu, `C` là capacity và `n` là số phần tử logic.

| Cách biểu diễn | Bộ nhớ lưu phần tử (mô hình đơn giản) | Phần phát sinh đáng lưu ý |
|---|---|---|
| Bộ đệm cố định | `C × w` byte | Có thể giữ slot chưa dùng khi `n < C` |
| Mảng động | `capacity × w` byte | Dung lượng dự phòng; metadata `size/capacity`; thời điểm cấp lại có thể cần đồng thời vùng cũ và mới |
| Liên kết đơn | Xấp xỉ `n × (w + 1 liên kết)` | Overhead mỗi nút, căn chỉnh và bộ cấp phát |
| Liên kết kép | Xấp xỉ `n × (w + 2 liên kết)` | Hai liên kết mỗi nút và overhead cấp phát |

Đây là **mô hình để so sánh**, không phải cách đo chính xác byte dùng bởi mọi ngôn ngữ. Kích thước một liên kết tùy kiến trúc, và mỗi nút có thể có padding/metadata. Nếu slot của mảng chứa **tham chiếu**, các đối tượng được tham chiếu còn có bộ nhớ riêng; một mảng tham chiếu liên tiếp không bảo đảm đối tượng đích cũng nằm liên tiếp.

Theo ký hiệu tiệm cận, cả ba biểu diễn đều có thể dùng `O(n)` bộ nhớ khi capacity tỷ lệ với `n`. Tuy nhiên, hệ số ẩn có thể khác lớn: linked list thường trả chi phí thêm cho các con trỏ và việc cấp phát từng nút; mảng động trả chi phí cho vùng dự trữ.

### 5.2. Tính cục bộ bộ nhớ và CPU cache

Khi duyệt mảng, các slot nằm liên tiếp nên một lần tải **cache line** có thể mang về nhiều slot cạnh nhau. Bộ tiền nạp (*prefetcher*) của CPU cũng thường thuận lợi hơn với mẫu duyệt tuần tự.

Khi duyệt linked list, phải đọc liên kết `next` để biết địa chỉ nút kế tiếp. Nếu các nút phân tán, chương trình có thể gặp nhiều cache miss hơn. Vì thế dù cùng duyệt `O(n)`, mảng thường nhanh hơn đáng kể khi xử lý số lượng lớn phần tử nhỏ.

Đây là nhận định phụ thuộc tải công việc, cách cấp phát và phần cứng; không có định lý rằng mọi ứng dụng dùng mảng đều nhanh hơn linked list. Một pool cấp phát nút tập trung có thể giúp tính cục bộ, và một mảng chứa các tham chiếu tới đối tượng rời rạc cũng có chi phí truy cập đối tượng.

### 5.3. Chi phí cấp phát và giải phóng

- **Mảng cố định:** thường không phải cấp lại vùng lưu sau khi đã tạo, nhưng có thể phải trả giá lưu dung lượng chưa dùng.
- **Mảng động:** cấp lại từng đợt khi cần; tạo độ trễ tại thời điểm mở rộng và có thể cần vùng cũ/mới cùng tồn tại tạm thời.
- **Linked list:** thường cấp thêm một nút mỗi lần chèn, và loại bỏ/giải phóng nút mỗi lần xóa; có thể tăng áp lực lên bộ cấp phát và gây phân mảnh.

Khi phân tích `O(1)` của thao tác chèn một nút, ta thường **giả định** cấp phát nút có chi phí hằng số. Đó là giả định mô hình; hệ thống thật có thể có độ trễ cấp phát không đều hoặc hết bộ nhớ.

## 6. Tính ổn định của con trỏ, tham chiếu và iterator

Một yếu tố hay bị bỏ quên khi chọn cấu trúc là: sau thao tác thêm/xóa, **tham chiếu đang giữ đến phần tử còn dùng được không?**

| Cấu trúc trong C++ | Điều gì có thể làm mất hiệu lực tham chiếu/iterator? | Ý nghĩa thiết kế |
|---|---|---|
| `std::array` | Không tự cấp lại khi sửa giá trị; đối tượng hoặc phần tử bị hủy/di chuyển thì tham chiếu có thể hết hiệu lực | Vị trí slot ổn định trong vòng đời đối tượng nếu không có thay đổi ngoài hợp đồng |
| `std::vector` | Cấp lại bộ đệm làm mất hiệu lực các iterator, con trỏ và tham chiếu đến phần tử; chèn/xóa còn có quy tắc vô hiệu hóa ở vị trí liên quan ngay cả khi không cấp lại | Không giữ địa chỉ phần tử qua thao tác sửa cấu trúc nếu chưa kiểm tra quy tắc cụ thể |
| `std::list` | Chèn nút thường giữ iterator/tham chiếu tới các nút cũ; xóa nút làm mất hiệu lực iterator/tham chiếu tới chính nút bị xóa | Phù hợp khi cần giữ handle đến các nút tồn tại qua nhiều lần chèn/xóa khác |

Ví dụ với `std::vector`:

```cpp
#include <vector>

std::vector<int> numbers{10, 20};
int* old_address = &numbers[0];
numbers.reserve(100);      // Có thể cấp lại vùng đệm
// Không dùng old_address sau lời gọi nếu reserve thực sự cấp lại.
```

Ngược lại, việc chèn một nút mới vào `std::list` không buộc di chuyển giá trị của các nút hiện có. Tuy vậy, **iterator của nút đã bị xóa** không còn hợp lệ. Quy tắc cụ thể còn phụ thuộc ngôn ngữ/container; không được suy từ sơ đồ con trỏ rằng mọi iterator luôn ổn định.

## 7. Ví dụ C++: ba biểu diễn, cùng một mục tiêu

Ví dụ sau minh họa **độ dài cố định**, **mảng động** và **danh sách liên kết kép**. Mã dùng C++11 trở lên.

```cpp
#include <array>
#include <cassert>
#include <iterator>
#include <list>
#include <vector>

int main() {
    // 1. Mảng có độ dài cố định: đúng 4 phần tử.
    std::array<int, 4> fixed{10, 20, 30, 40};
    assert(fixed.size() == 4);
    assert(fixed[2] == 30);
    fixed[2] = 99;                  // cập nhật theo chỉ số O(1)
    // fixed.push_back(50);        // không tồn tại API này

    // 2. Mảng động: số phần tử và capacity tách biệt.
    std::vector<int> dynamic{10, 20, 30};
    dynamic.reserve(8);
    assert(dynamic.size() == 3);
    assert(dynamic.capacity() >= 8);

    // Chèn vào giữa vẫn phải dịch phần tử dù đã reserve.
    dynamic.insert(dynamic.begin() + 1, 15);
    assert((dynamic == std::vector<int>{10, 15, 20, 30}));

    // 3. Danh sách liên kết kép: chèn trước iterator đã biết.
    std::list<int> linked{10, 20, 30};
    auto at_twenty = std::next(linked.begin());  // một bước từ đầu
    linked.insert(at_twenty, 15);  // O(1) khi iterator đã có
    assert(linked.size() == 4);
    assert(*at_twenty == 20);       // iterator tới nút 20 vẫn hợp lệ

    // std::list không có linked[2]; phải duyệt đến nút.
    return 0;
}
```

Với một dãy **có dung lượng cố định nhưng số phần tử logic thay đổi**, ta có thể dùng thêm biến `used`. `std::array::size()` lúc này vẫn là **số slot**, không phải `used`:

```cpp
#include <array>
#include <cassert>
#include <cstddef>

int main() {
    std::array<int, 5> slots{10, 20, 30}; // mọi slot đã khởi tạo
    std::size_t used = 3;                   // chỉ 3 slot đầu là dữ liệu logic

    if (used < slots.size()) {
        slots[used++] = 40;
    }
    assert(used == 4);
    assert(slots.size() == 5);              // capacity cố định
    assert(slots[3] == 40);
}
```

**Điểm khác nhau cốt lõi:** trong ví dụ đầu, mảng cố định luôn có bốn phần tử; trong ví dụ thứ hai, *một lớp dãy tự quản lý* quyết định chỉ có `used` phần tử logic dù `std::array` vẫn có năm slot vật lý.

## 8. Xác định cấu trúc bằng tải công việc thực tế

Thay vì chọn cấu trúc chỉ dựa trên “thao tác thêm nhanh”, hãy hỏi: ứng dụng thực sự làm việc nào thường xuyên, dữ liệu lớn đến đâu, và đã có địa chỉ/nút cần cập nhật hay chưa?

### 8.1. Bảng định hướng lựa chọn

| Nhu cầu | Lựa chọn thường hợp lý | Giải thích |
|---|---|---|
| Số phần tử cố định, biết trước; truy cập theo chỉ số | **Mảng cố định** | Không cần thay đổi capacity, truy cập `O(1)` |
| Số phần tử biến động; chủ yếu thêm cuối và duyệt | **Mảng động** | `append` khấu hao `O(1)`, truy cập chỉ số `O(1)`, locality tốt |
| Cần cập nhật phần tử theo vị trí nhiều lần | **Mảng cố định hoặc động** | Không phải tìm nút bằng cách duyệt liên kết |
| Thường xuyên chèn/xóa giữa và **đã có iterator đến nút** | **Danh sách liên kết kép** | Thay liên kết `O(1)`, giữ iterator của nút khác |
| Biết giới hạn bộ nhớ và không chấp nhận mở rộng bộ đệm lúc chạy | **Bộ đệm cố định** | Giới hạn rõ, có thể kiểm soát việc cấp phát |
| Muốn tránh lưu `C` slot lớn trong khi số phần tử thường nhỏ | **Mảng động hoặc linked list** | Tăng theo nhu cầu; chọn tiếp theo thao tác và overhead |
| Phải đọc tuần tự hàng triệu giá trị nhỏ | **Mảng cố định/động** | Dữ liệu liên tiếp thường hiệu quả hơn cho cache |

Một ngoại lệ hữu ích: nếu cần **xóa một phần tử ở vị trí bất kỳ và không phải giữ thứ tự**, mảng có thể thay phần tử cần xóa bằng **phần tử cuối**, rồi giảm `size` trong `O(1)`. Nhưng thao tác đó thay đổi thứ tự; chỉ được dùng khi hợp đồng cho phép.

### 8.2. Trường hợp A: bộ đệm cảm biến có giới hạn cứng

Một thiết bị nhận tối đa 128 mẫu trước khi xử lý một lô, và yêu cầu không cấp phát thêm trong quá trình ghi mẫu. Chọn **dãy trên bộ đệm cố định 128 slot**, với `used ≤ 128`, thường tự nhiên hơn mảng động.

Cần định nghĩa rõ hành vi khi đủ 128 mẫu: từ chối mẫu mới, ghi đè mẫu cũ theo mô hình vòng, hoặc xử lý lô trước khi nhận tiếp. Nếu dùng vòng, số slot vẫn cố định nhưng cách ánh xạ chỉ số logic tới vật lý có thể thay đổi.

### 8.3. Trường hợp B: thu thập bản ghi không biết trước số lượng

Một chương trình ghi nhận sự kiện, cuối phiên cần quét dữ liệu nhiều lần và đôi khi lấy bản ghi thứ `k`. Dữ liệu chủ yếu được **thêm cuối**, không cần chèn/xóa giữa thường xuyên.

**Mảng động** phù hợp: truy cập thứ `k` trong `O(1)`, quét tuần tự với locality tốt, và thêm cuối `O(1)` khấu hao. Nếu biết ước lượng số lượng bản ghi, có thể dự trữ capacity phù hợp. Danh sách liên kết sẽ phải trả thêm chi phí tham chiếu và duyệt theo nút mà ít hưởng lợi từ khả năng chèn giữa.

### 8.4. Trường hợp C: danh sách LRU cache

Một bộ nhớ đệm LRU cần di chuyển mục vừa được truy cập lên đầu thứ tự sử dụng và loại bỏ mục cuối khi quá giới hạn. Nếu đã có **ánh xạ từ khóa tới nút**, có thể kết hợp **bảng băm + danh sách liên kết kép**:

- Bảng băm giúp tìm nút theo khóa với thời gian kỳ vọng `O(1)` khi đáp ứng giả định phù hợp.
- Danh sách kép tháo nút và nối lại đầu danh sách trong `O(1)` khi đã có nút.
- Xóa nút cuối thông qua `tail` cũng `O(1)`.

Nếu không có bảng băm hoặc cơ chế nắm giữ iterator, phải **tìm nút từ đầu**, tốn `O(n)`. Vì thế ưu thế của linked list ở trường hợp này gắn trực tiếp với **một cấu trúc tra cứu bổ trợ**.

### 8.5. Trường hợp D: heap và danh sách kề của đồ thị

**Binary heap** có dạng cây gần hoàn chỉnh, thường được cài bằng **mảng động**. Với chỉ số `i` bắt đầu từ 0, có thể suy ra chỉ số hai con `2i+1` và `2i+2` mà không cần lưu con trỏ ở mỗi nút. Truy cập chỉ số hiệu quả là lợi thế rõ ràng.

**Đồ thị dùng danh sách kề** không nhất thiết phải dùng linked list. Mỗi đỉnh có thể lưu láng giềng trong một mảng động để quét nhanh và tận dụng locality. Nếu đồ thị hiếm thay đổi nhưng được duyệt thường xuyên, mảng hoặc CSR có thể phù hợp hơn danh sách các nút cấp phát rời rạc. Nếu cần thêm/xóa cạnh liên tục, còn phải xem cách tìm cạnh, xử lý thứ tự và chi phí cập nhật.

## 9. Các bất biến và tiền điều kiện cần kiểm tra

Khác biệt biểu diễn không thay đổi nghĩa vụ **giữ trạng thái hợp lệ** sau thao tác. Tuy nhiên mỗi cách lưu cần một bộ bất biến khác nhau.

| Biểu diễn | Ví dụ bất biến | Tiền điều kiện thường gặp |
|---|---|---|
| Dãy với bộ đệm cố định `C` | `0 ≤ n ≤ C`; `n` slot đầu là phần tử logic hợp lệ | Thêm phần tử cần `n < C` |
| Mảng động | `0 ≤ size ≤ capacity`; bộ đệm có đủ `capacity` slot; miền logic là `[0,size)` | Đọc `A[i]` cần `0 ≤ i < size` |
| Liên kết kép | `head/tail` nhất quán; đúng `n` nút có thể đi tới; `next/prev` tương ứng; không có chu trình ngoài quy định | Xóa nút cần node thuộc danh sách, iterator còn hiệu lực |

Ví dụ, hợp đồng của **thêm cuối** khi thành công đối với cả ba biểu diễn có thể viết:
 
```text
Trước:   A = [a0, a1, ..., a(n-1)]
Sau:     A' = [a0, a1, ..., a(n-1), x]

Điều kiện bổ sung:
- Bộ đệm cố định: n < C
- Mảng động: nếu đầy phải mở rộng thành công
- Linked list: phải tạo/liên kết nút thành công
```

Mỗi cách cài đặt phải làm đúng hậu điều kiện “giữ nguyên thứ tự các phần tử cũ, thêm đúng `x` vào cuối”, bất kể nó thay chỉ số, cấp lại bộ đệm hay đổi con trỏ.

### 9.1. Sai lầm hay gặp ở thao tác chèn/xóa

- **Mảng:** dịch sai chiều khiến phần tử bị ghi đè trước khi kịp chuyển; quên tăng/giảm `size`; đọc phần tử ở slot đã dự trữ nhưng chưa thuộc dãy.
- **Mảng động:** nhầm `capacity` là số phần tử; giữ con trỏ vào bộ đệm sau lần cấp lại; giả định `append` luôn có thời gian xấu nhất `O(1)`.
- **Linked list:** cập nhật `next` trước khi lưu nút kế tiếp làm mất phần danh sách; không đồng bộ `prev/next`; quên sửa `head/tail` khi danh sách chuyển giữa rỗng và một phần tử; dùng iterator tới nút đã bị xóa.

Lỗi “không đồng bộ `prev/next`” có thể tạo chu trình hoặc chuỗi bị đứt. Một danh sách vẫn báo `size = 4` nhưng chỉ duyệt được ba nút là trạng thái biểu diễn không hợp lệ.

## 10. Những khẳng định cần xem lại

| Khẳng định | Cách hiểu chính xác |
|---|---|
| “Mảng cố định luôn ở stack; mảng động luôn ở heap.” | Vị trí cấp phát phụ thuộc ngôn ngữ, đối tượng chứa và runtime; tên cấu trúc chủ yếu nói về cách quản lý dung lượng. |
| “Mảng động chèn ở giữa nhanh vì đã dự trữ nhiều chỗ.” | Dự trữ tránh **cấp lại**, không tránh **dịch các phần tử** phía sau. |
| “Linked list chèn đâu cũng `O(1)`.” | Chỉ khi đã có nút/iterator phù hợp; tìm vị trí từ chỉ số hoặc giá trị thường tốn `O(n)`. |
| “Linked list luôn tiết kiệm bộ nhớ hơn vì cấp đúng số nút.” | Mỗi nút còn có con trỏ, căn chỉnh và overhead; mảng động có slot dư nhưng thường có hằng số nhỏ hơn. |
| “Mảng và linked list cùng duyệt `O(n)` nên tốc độ bằng nhau.” | Big-O bỏ qua locality, cache miss và chi phí cấp phát. |
| “Danh sách liên kết đơn có `tail` nên xóa cuối `O(1)`.” | Thường vẫn phải tìm nút trước `tail`; cần liên kết ngược hoặc cơ chế khác để xóa cuối trực tiếp. |
| “Nếu dùng mảng, không thể xóa giữa trong `O(1)`.” | Có thể đổi với phần tử cuối nếu **thứ tự không cần giữ**; với dãy có thứ tự, xóa giữa thường `O(n)`. |
| “`std::vector::reserve(k)` tạo ra `k` phần tử.” | Nó chỉ bảo đảm dung lượng ít nhất `k`; `size` giữ nguyên. |
| “Linked list luôn nhanh hơn khi thường xuyên chèn.” | Nếu phải duyệt để tìm vị trí, hoặc nút rải rác gây cache miss, lợi thế có thể biến mất. |

## 11. Câu hỏi tự luyện và gợi ý đáp án

**Bài 1 — Định nghĩa chính xác.** Một `std::array<int, 10>` có bao nhiêu phần tử? Nếu tự quản lý biến `used = 4` trên cùng 10 slot thì “số phần tử logic của dãy tự cài đặt” là bao nhiêu?

*Gợi ý:* Bản thân `std::array` luôn có 10 phần tử; dãy tự quản lý chỉ xem 4 slot đầu là dữ liệu logic. Không được dùng `std::array::size()` thay cho `used`.

**Bài 2 — Đọc bảng độ phức tạp.** Với một danh sách liên kết kép gồm `100000` nút, thao tác chèn vào trước một **iterator đã có** có thể là `O(1)`. Nếu chỉ được cung cấp “chèn vào chỉ số `50000`”, vì sao tổng thao tác không còn `O(1)`?

*Gợi ý:* Cần đi qua liên kết để tìm nút ở chỉ số đó: `O(n)` trong trường hợp xấu nhất, trước khi sửa liên kết `O(1)`.

**Bài 3 — Chọn cấu trúc.** Một chương trình luôn lưu đúng 12 số đo trong tháng, mỗi ngày lấy số đo thứ `i` để phân tích; không cần thêm tháng thứ 13. Nên ưu tiên biểu diễn nào, và vì sao?

*Gợi ý:* Mảng độ dài cố định phù hợp nhờ số phần tử xác định, truy cập `O(1)`, không cần cấp lại.

**Bài 4 — Phân tích mảng động.** Mảng động ban đầu có `size = capacity = 4`. Sau một lần `append`, thư viện chọn tăng capacity lên 8. Số phần tử logic và số slot trống là bao nhiêu? Vì sao lần `append` này có thể tốn `O(n)`?

*Gợi ý:* `size = 5`, `capacity = 8`, còn 3 slot trống. Có thể phải cấp bộ đệm mới và sao chép/chuyển 4 phần tử cũ.

**Bài 5 — Cache.** Hai cấu trúc đều có thể duyệt `n` phần tử trong `O(n)`. Tại sao mảng số nguyên liên tiếp thường có lợi hơn khi `n` rất lớn?

*Gợi ý:* CPU có thể tận dụng cache line và prefetch với truy cập tuần tự; linked list rải rác có thể gặp nhiều cache miss và phụ thuộc lần theo con trỏ.

**Bài 6 — Độ ổn định tham chiếu.** Một cache lưu con trỏ trực tiếp đến phần tử bên trong `std::vector`, sau đó gọi `reserve` khiến vector cấp lại bộ đệm. Con trỏ cũ còn an toàn để giải tham chiếu không? Có cấu trúc nào thường phù hợp hơn nếu cần giữ iterator đến từng nút qua nhiều lần chèn?

*Gợi ý:* Con trỏ cũ bị vô hiệu hóa sau lần cấp lại; danh sách liên kết kép như `std::list` giữ iterator tới nút khác khi chèn, miễn không xóa chính nút đó.

**Bài 7 — FIFO có giới hạn.** Một queue chỉ được chứa tối đa 256 phần tử và cần thêm cuối/lấy đầu thường xuyên. Có cần dùng linked list vì xóa đầu mảng tốn `O(n)` không?

*Gợi ý:* Không. Queue trên **mảng vòng dung lượng cố định** có thể dời chỉ số đầu/cuối thay vì dịch phần tử; `enqueue/dequeue` đạt `O(1)` trong mô hình chuẩn.

**Bài 8 — LRU cache.** Vì sao danh sách liên kết kép **một mình** chưa đủ để đảm bảo tìm và di chuyển mục theo khóa trong thời gian kỳ vọng `O(1)`?

*Gợi ý:* Nếu chỉ có khóa, cần tìm nút; linked list tìm tuyến tính `O(n)`. Bảng băm ánh xạ khóa đến nút giúp tìm nhanh khi có các giả định băm thích hợp.

**Bài 9 — Xóa không giữ thứ tự.** Dãy `[A, B, C, D]` lưu trong mảng động. Cần loại `B`, nhưng thứ tự còn lại không quan trọng. Mô tả cách xóa `O(1)` khi đã biết chỉ số `1`.

*Gợi ý:* Ghi `D` đè vào slot `1`, rồi giảm size: kết quả `[A, D, C]`. Không áp dụng nếu hợp đồng đòi giữ thứ tự ban đầu.

---

**Điểm cần nắm:** **Mảng cố định** phù hợp với giới hạn số phần tử rõ và nhu cầu kiểm soát cấp phát; **mảng động** kết hợp truy cập chỉ số `O(1)` với khả năng tăng độ dài, đổi lại chi phí dự trữ và những lần mở rộng `O(n)`; **danh sách liên kết** cho phép thay liên kết `O(1)` khi đã có nút thích hợp, nhưng truy cập theo chỉ số thường `O(n)` và mỗi nút có thêm chi phí bộ nhớ. Lựa chọn dựa trên thao tác chiếm ưu thế, yêu cầu giữ thứ tự, giới hạn dung lượng, tính ổn định tham chiếu và hiệu năng bộ nhớ thực tế.
