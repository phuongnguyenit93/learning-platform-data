# Đặt trước dung lượng khi biết quy mô dữ liệu

## 1. Bài toán: biết trước sẽ thêm nhiều phần tử

Giả sử một chương trình cần đọc **100.000 sự kiện** từ một tệp đã có metadata ghi số lượng bản ghi. Chương trình thêm lần lượt từng sự kiện vào một **mảng động**. Nếu cứ thêm từ một mảng rỗng, tại một số thời điểm mảng sẽ hết chỗ, phải cấp phát vùng lưu trữ lớn hơn và chuyển các phần tử đang có sang vùng mới. Khi đã biết quy mô dự kiến, ta có thể **đặt trước dung lượng** (*reserve capacity*) để giảm số lần cấp phát và di chuyển phần tử.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, đồng thời phân tích **bất biến, thao tác và độ phức tạp thời gian, bộ nhớ** để chọn cấu trúc phù hợp. Bài thuộc chương **Mảng động** này tập trung vào một quyết định triển khai cụ thể: **khi nào nên cấp sẵn sức chứa cho mảng động, cách thực hiện và những đánh đổi đi kèm**.

Sau bài học, bạn có thể:

1. Phân biệt chính xác **size/length** với **capacity** và **reserve** với **resize**.
2. Giải thích được chi phí cấp phát, sao chép/di chuyển phần tử và ý nghĩa **O(1) khấu hao** khi thêm cuối.
3. Sử dụng các API đặt trước dung lượng thích hợp của C++, Java và Rust; nhận biết giới hạn của Python.
4. Ước lượng dung lượng cần đặt trước, tính cả tác động tới bộ nhớ và trường hợp dự báo sai.
5. Kiểm tra đúng đắn, đo số lần tăng sức chứa và tránh những cách dùng **reserve** làm hiệu năng tệ hơn.

## 2. Hai con số khác nhau: size và capacity

Mảng động thường quản lý hai đại lượng:

- **Size (length):** số phần tử **đang tồn tại**, có thể đọc và xử lý như phần tử hợp lệ.
- **Capacity:** số phần tử tối đa có thể chứa trong vùng lưu trữ hiện tại **trước khi cần cấp phát lại** để tăng số phần tử. Dung lượng này có thể lớn hơn size.

Với một mảng động có **size = 3, capacity = 8**, mô hình khái niệm là:

~~~text
Chỉ số:      0     1     2     3     4     5     6     7
            +-----+-----+-----+-----+-----+-----+-----+-----+
Vùng chứa:  |  A  |  B  |  C  |     |     |     |     |     |
            +-----+-----+-----+-----+-----+-----+-----+-----+
              <--- size = 3 ---> 
              <-------------- capacity = 8 ------------->
~~~

**Bất biến cơ bản:** \(0 \le \text{size} \le \text{capacity}\). Chỉ những vị trí thuộc miền phần tử hợp lệ mới có thể truy cập như đối tượng đang tồn tại. Phần sức chứa dự phòng **chưa phải các phần tử đã thêm**; ở các ngôn ngữ có quản lý bộ nhớ trực tiếp như C++, vùng này có thể chưa chứa đối tượng được khởi tạo.

| Tình huống | Size | Capacity | Ý nghĩa |
| --- | ---: | ---: | --- |
| Mảng mới, chưa thêm phần tử | 0 | Tùy cài đặt | Chưa có phần tử hợp lệ |
| Đã reserve ít nhất 8 chỗ, chưa thêm | 0 | Ít nhất 8 | Có chỗ dự phòng, chưa có 8 phần tử |
| Thêm ba phần tử | 3 | Ít nhất 8 | Ba phần tử hợp lệ |
| Tiếp tục thêm đến đúng sức chứa | 8 | Ít nhất 8 | Có thể chưa cần tăng vùng lưu trữ |
| Thêm tiếp khi size bằng capacity | 9 | Dung lượng mới lớn hơn trước | Phải có thêm chỗ; thường xảy ra cấp phát lại |

Các con số dung lượng cụ thể sau khi mở rộng phụ thuộc thư viện và chính sách cấp phát. **Không được mặc định rằng gọi reserve(8) sẽ khiến capacity bằng đúng 8**; API thường chỉ bảo đảm sức chứa **ít nhất** là 8.

## 3. Vì sao mảng động cần mở rộng?

Phần lớn mảng động lưu các phần tử hoặc tham chiếu phần tử trong một vùng liên tiếp để cho phép **truy cập theo chỉ số O(1)**. Nếu vùng hiện tại hết sức chứa, thư viện cần tìm một vùng đủ lớn hơn, chuyển các phần tử hiện có sang đó và giải phóng vùng cũ khi phù hợp.

Một trình tự minh họa với chính sách **tăng gấp đôi** sức chứa:

~~~text
Thêm phần tử đầu:     size 1, capacity 1
Thêm phần tử thứ 2:   size 2, capacity 2   -> cần vùng mới
Thêm phần tử thứ 3:   size 3, capacity 4   -> cần vùng mới
Thêm phần tử thứ 4:   size 4, capacity 4   -> không cần vùng mới
Thêm phần tử thứ 5:   size 5, capacity 8   -> cần vùng mới
...
~~~

**Đây chỉ là mô hình minh họa.** C++ vector, Java ArrayList, Rust Vec và các runtime khác có thể chọn hệ số tăng, dung lượng ban đầu và cách cấp phát khác nhau. Không viết logic ứng dụng phụ thuộc vào dãy sức chứa chính xác.

### 3.1. Chi phí của một lần append

Nếu size còn nhỏ hơn capacity, thêm cuối thường cần tạo/ghi một phần tử và tăng size: **O(1)** với chi phí xây dựng phần tử được coi là hằng số. Nếu size đã bằng capacity, một lần thêm có thể phải di chuyển hoặc sao chép \(n\) phần tử: **O(n)** trong trường hợp đó.

Tuy nhiên, với chính sách tăng sức chứa **theo hệ số lớn hơn 1**, tổng số phần tử phải di chuyển qua một chuỗi \(n\) lần thêm là **O(n)**. Chẳng hạn, với chính sách nhân đôi, tổng số phần tử di chuyển trong những lần mở rộng có dạng:

\[
1 + 2 + 4 + 8 + \dots + 2^k < 2^{k+1} = O(n).
\]

Cộng thêm \(n\) công việc tạo phần tử mới, toàn bộ chuỗi là **O(n)**; trung bình phân bổ mỗi lần thêm là **O(1) khấu hao (amortized)**.

**Quan trọng:** O(1) khấu hao **không nói rằng từng lần append luôn O(1)**. Một lần mở rộng riêng lẻ vẫn có thể đắt do cấp phát và di chuyển dữ liệu.

### 3.2. Reserve thay đổi điều gì?

Nếu biết sẽ có tối đa \(N\) phần tử và đặt trước **ít nhất N chỗ** khi mảng còn rỗng, ta có thể thực hiện tối đa N lần thêm cuối **mà không cần mở rộng vùng lưu trữ do hết capacity trong chuỗi thêm**. Phần tử vẫn được tạo và thêm lần lượt; reserve không làm biến mất chi phí tạo phần tử.

Nói cách khác, reserve chủ yếu **loại bỏ hoặc giảm công việc tăng vùng chứa trong giai đoạn thêm**, chứ không tự biến tất cả thao tác của mảng thành O(1). Chèn giữa và xóa giữa vẫn có thể phải dời O(n) phần tử để giữ thứ tự.

## 4. Đặt trước dung lượng: thao tác, điều kiện và độ phức tạp

Với API kiểu **reserve(N)**, mục tiêu thường là bảo đảm **capacity ≥ N**, nhưng **không đổi size**.

1. **Trước reserve:** size = n, capacity = c.
2. **Nếu \(N \le c\):** thường không cần cấp phát lại; size không đổi.
3. **Nếu \(N > c\):** thư viện có thể cấp vùng lớn hơn và chuyển n phần tử đã tồn tại; size vẫn là n.
4. **Sau reserve thành công:** capacity ít nhất N; thêm cuối sẽ không cần mở rộng khi size vẫn nhỏ hơn capacity.

Do đó, **reserve trên mảng đã có n phần tử** có thể mất **O(n)** thời gian nếu phải chuyển các phần tử. Với mảng còn rỗng, nó không cần sao chép phần tử hiện hữu, nhưng vẫn có chi phí xin cấp vùng nhớ. Phân tích O(n) ở đây là cho phần công việc xử lý các phần tử đang có; chi phí thực tế của allocator và hệ điều hành có thể khác.

| Lệnh/ý tưởng | Có đổi size? | Có thể đổi capacity? | Có tạo phần tử mới? |
| --- | --- | --- | --- |
| **reserve(N)** | Không | Có, nếu chưa đủ chỗ | Không |
| **resize(N)** | Có thể tăng/giảm đến N | Có thể tăng nếu vượt capacity | Có, khi tăng size |
| **append/push_back(x)** | Tăng 1 | Có thể, nếu hết chỗ | Có, cho phần tử x |
| **clear()** | Đưa về 0 | Thường không giảm capacity trong vector | Hủy/bỏ các phần tử hiện có |
| **shrink_to_fit()** (nếu được hỗ trợ) | Không | Có thể yêu cầu giảm dự phòng | Không phải lời hứa chắc chắn thu hồi toàn bộ |

Các tên API và cam kết khác nhau theo ngôn ngữ. Bảng này mô tả ý tưởng chung; muốn suy ra chính xác hành vi cần xem hợp đồng của từng thư viện.

## 5. Ví dụ C++: std::vector::reserve

**std::vector** là mảng động chuẩn của C++. Phương thức **reserve** yêu cầu sức chứa tối thiểu; **size** không thay đổi sau khi reserve. Khi đã có đủ capacity, **push_back** tiếp tục thêm đối tượng vào cuối vùng phần tử hợp lệ.

~~~cpp
#include <cassert>
#include <cstddef>
#include <iostream>
#include <vector>

int main() {
    constexpr std::size_t expected_count = 100000;
    std::vector<int> samples;

    samples.reserve(expected_count);
    assert(samples.size() == 0);
    assert(samples.capacity() >= expected_count);

    for (std::size_t i = 0; i < expected_count; ++i) {
        samples.push_back(static_cast<int>(i));
    }

    assert(samples.size() == expected_count);
    assert(samples.front() == 0);
    assert(samples.back() == static_cast<int>(expected_count - 1));

    std::cout << "size=" << samples.size()
              << ", capacity=" << samples.capacity() << '\n';
}
~~~

**Những điều đoạn mã bảo đảm:**

- Reserve thành công rồi thì size vẫn 0; ta **không được truy cập samples[0] ngay lúc ấy**.
- Capacity sau reserve **ít nhất** 100.000, không nhất thiết bằng đúng 100.000.
- Trong 100.000 lần thêm sau đó, vector không phải cấp vùng chứa mới vì thiếu capacity.
- Mỗi lần push_back vẫn tạo ra một phần tử; dung lượng dự phòng không đại diện cho phần tử đã có sẵn.

### 5.1. Lỗi thường gặp: nhầm reserve với resize

~~~cpp
constexpr std::size_t count = 5;

std::vector<int> a;
a.reserve(count);
// a.size() == 0; a[0] chưa phải phần tử hợp lệ.
for (std::size_t i = 0; i < count; ++i) {
    a.push_back(static_cast<int>(i));
}
// a.size() == 5

std::vector<int> b;
b.resize(count);
// b.size() == 5; các phần tử int đã có giá trị khởi tạo.
for (std::size_t i = 0; i < count; ++i) {
    b[i] = static_cast<int>(i);
}
// b.size() == 5
~~~

Hai cách trên **đều đúng**, nhưng cho hai kiểu làm việc khác nhau:

- **Reserve + push_back:** phù hợp khi tạo phần tử **dần dần**, biết số lượng dự kiến nhưng chưa có các giá trị.
- **Resize + ghi qua chỉ số:** phù hợp khi cần **N phần tử tồn tại ngay** để điền giá trị trực tiếp bằng chỉ số.

**Không nên dùng resize(count) rồi tiếp tục push_back count lần** nếu chỉ muốn count phần tử: khi đó size cuối cùng sẽ thành **2 × count**, bởi resize đã tạo count phần tử trước khi append.

### 5.2. Đặt trước khi vector đã có phần tử

~~~cpp
std::vector<int> values = {10, 20, 30};
values.reserve(100);

// Có thể đã chuyển ba phần tử sang vùng mới.
// Nội dung và size vẫn là 3.
assert(values.size() == 3);
assert(values[1] == 20);
assert(values.capacity() >= 100);
~~~

Nếu reserve thực sự làm vector cấp phát lại, **con trỏ, tham chiếu và iterator trỏ đến phần tử cũ bị vô hiệu hóa**. Sau khi reserve hoặc thêm vượt capacity, hãy lấy lại iterator/tham chiếu từ vector. Nếu không có cấp phát lại, reserve không tự làm vô hiệu hóa chúng; các thao tác chèn/xóa khác vẫn có quy tắc vô hiệu hóa riêng.

### 5.3. Reserve không làm chèn giữa nhanh hơn

Ngay cả khi capacity đã đủ, muốn chèn vào vị trí i của vector và giữ thứ tự, các phần tử từ i trở về sau thường phải dịch sang phải. Điều này vẫn có chi phí O(n) trong trường hợp xấu nhất. Tương tự, xóa ở giữa thường phải dịch phần tử sang trái. Reserve chỉ giải quyết **khả năng cần mở rộng vùng chứa**, không thay đổi yêu cầu dịch chuyển vì thứ tự.

## 6. API tương ứng trong các ngôn ngữ khác

| Ngôn ngữ/cấu trúc | Cách đặt trước | Phân biệt cần nhớ |
| --- | --- | --- |
| **C++ std::vector** | **reserve(N)** | Capacity ít nhất N; size không đổi |
| **Java ArrayList** | **new ArrayList<>(N)** hoặc **ensureCapacity(N)** | Số phần tử theo **size()** không tăng khi chỉ đặt trước |
| **Rust Vec** | **Vec::with_capacity(N)** hoặc **reserve(additional)** | **reserve(additional)** dựa trên **len + additional**, không chỉ là một capacity tuyệt đối |
| **Python list** | Không có API **reserve** công khai | **[None] * N** tạo N phần tử thực, không phải reserve |

### 6.1. Java: ArrayList và ensureCapacity

~~~java
import java.util.ArrayList;

public class ReserveDemo {
    public static void main(String[] args) {
        int expectedCount = 100_000;

        ArrayList<String> names = new ArrayList<>(expectedCount);
        // Có thể thay bằng:
        // ArrayList<String> names = new ArrayList<>();
        // names.ensureCapacity(expectedCount);

        System.out.println(names.size()); // 0

        for (int i = 0; i < expectedCount; i++) {
            names.add("item-" + i);
        }
        System.out.println(names.size()); // 100000
    }
}
~~~

ArrayList lưu **tham chiếu** đến đối tượng; đặt trước dung lượng chủ yếu dành chỗ cho các tham chiếu, **không tạo sẵn 100.000 chuỗi**. Để truy cập phần tử qua **get(i)** hoặc sửa qua **set(i)**, phần tử tại i phải thực sự tồn tại; việc gọi ensureCapacity không khiến get(0) hợp lệ khi danh sách vẫn rỗng.

### 6.2. Rust: Vec::with_capacity và Vec::reserve

~~~rust
fn main() {
    let mut values: Vec<i32> = Vec::with_capacity(5);
    assert_eq!(values.len(), 0);
    assert!(values.capacity() >= 5);

    for value in 0..5 {
        values.push(value);
    }
    assert_eq!(values.len(), 5);

    // Từ đây muốn thêm ít nhất 10 phần tử nữa không bị
    // thiếu capacity thì yêu cầu thêm 10 chỗ so với len.
    values.reserve(10);
    assert!(values.capacity() >= values.len() + 10);
}
~~~

Ở Rust, **reserve(additional)** bảo đảm dung lượng tối thiểu bằng **len + additional** nếu chưa đủ. Nó không có nghĩa “đặt capacity đúng bằng additional”. **reserve_exact** yêu cầu tránh cố tình cấp dư theo chính sách tăng hình học, nhưng allocator vẫn có thể cấp nhiều hơn; không nên giả định capacity bằng chính xác con số yêu cầu.

### 6.3. Python: không nhầm danh sách đã điền với vùng dự phòng

Python **list** tự quản lý dung lượng khi append; không công bố API reserve trực tiếp. Tạo danh sách bằng:

~~~python
n = 5
values = [None] * n  # len(values) == 5, đã có năm phần tử None.

for i in range(n):
    values[i] = i    # Ghi đè vào các phần tử đã tồn tại.

assert values == [0, 1, 2, 3, 4]
~~~

Đây là **tạo trước N vị trí hợp lệ**, tương tự ý tưởng resize hơn là reserve. Nếu sau **[None] * n** lại append n lần thì danh sách có **2n phần tử**, không phải n. Khi số lượng phần tử đã biết và giá trị có thể tạo ngay, list comprehension có thể rõ ràng hơn:

~~~python
values = [i * i for i in range(5)]
assert len(values) == 5
~~~

Không tìm cách thao tác trực tiếp vùng capacity nội bộ của Python list bằng những cách phụ thuộc chi tiết triển khai.

## 7. Phân tích lợi ích hiệu năng

### 7.1. So sánh hai chuỗi thêm

Cho N phần tử có chi phí tạo mỗi phần tử được coi hằng số:

| Cách xây mảng động | Số lần xin vùng chứa | Số lần di chuyển phần tử cũ | Tổng thời gian thêm N phần tử |
| --- | --- | --- | --- |
| **Không reserve**, mở rộng hình học | O(log N) lần tăng vùng chứa | O(N) lần di chuyển cộng dồn | O(N), O(1) khấu hao mỗi lần |
| **Reserve ≥ N một lần khi rỗng** | Một lần cấp chỗ ban đầu (theo triển khai) | Không cần di chuyển phần tử **do mở rộng trong N lần thêm** | O(N), O(1) cho mỗi lần thêm khi vẫn còn chỗ |
| **Reserve tăng từng một đơn vị mỗi lượt** | Có thể O(N) lần cấp lại | Có thể O(N²) lần di chuyển cộng dồn | Có thể O(N²) |

Reserve **không thay đổi bậc Big-O tổng** so với chính sách tăng hình học hiệu quả: cả hai vẫn O(N) để thêm N phần tử. Nó giảm chi phí không cần thiết về **cấp phát và di chuyển**, nhờ đó có thể cải thiện thời gian chạy và giảm các lần tăng độ trễ.

### 7.2. Một lần cấp phát vẫn có chi phí

Reserve không phải thao tác miễn phí: hệ thống phải dành được một vùng địa chỉ/nhớ đủ lớn, và có thể phải chuyển những phần tử đã tồn tại. Vì vậy, cần đặt trước **trước khi thêm hàng loạt**, đặc biệt khi vector còn rỗng, nếu đã biết quy mô hợp lý.

Với các phần tử đắt tiền khi sao chép hoặc di chuyển, việc tránh tái cấp phát có thể có lợi hơn so với mảng lưu số nguyên nhỏ. Nhưng mức cải thiện phụ thuộc loại phần tử, thư viện, trình biên dịch, bộ cấp phát, cache và tải thực tế; không có tỷ lệ tăng tốc cố định.

## 8. Đánh đổi bộ nhớ khi dự báo số phần tử

Giả sử cần lưu N phần tử có kích thước mỗi ô là b byte. Dung lượng dành cho các ô trong một mảng kiểu giá trị liên tiếp xấp xỉ:

\[
M_{\text{ô}} \approx \text{capacity} \times b.
\]

Với **std::vector<int>**, có thể dùng **capacity × sizeof(int)** để tính vùng chứa các phần tử, chưa tính metadata và các chi phí bộ nhớ khác. Với **std::vector<std::string>**, vùng vector chứa các đối tượng string, nhưng dữ liệu ký tự có thể dùng các cấp phát riêng. Với **Java ArrayList**, vùng capacity chứa các tham chiếu, không phải toàn bộ nội dung đối tượng.

### 8.1. Dự báo vừa đủ, thiếu và quá lớn

| Dự báo | Hậu quả |
| --- | --- |
| **Gần bằng quy mô thực tế** | Giảm tái cấp phát, ít sức chứa bỏ trống |
| **Nhỏ hơn đáng kể** | Vẫn có thể phải mở rộng khi số phần tử thực vượt capacity |
| **Lớn hơn nhiều** | Giữ vùng dự phòng không dùng đến, có thể làm tăng áp lực bộ nhớ |
| **Cực lớn hoặc không đáng tin** | Có thể xin cấp vùng nhớ thất bại; không nên cấp theo giá trị đầu vào chưa kiểm tra |

Ví dụ, dịch vụ dự kiến nhận khoảng 20.000 bản ghi nhưng lúc cao điểm có 21.000. Đặt trước 20.000 giúp tránh mở rộng trong 20.000 lượt đầu, song khi thêm bản ghi 20.001 vẫn có thể cần tăng capacity. Nếu dự báo 2 triệu nhưng thực tế chỉ 20.000, cấp phát trước có thể lãng phí đáng kể.

**Lưu ý về giới hạn:** Số ô đã reserve không đồng nghĩa hệ điều hành đã nạp toàn bộ vùng đó vào RAM vật lý; mức sử dụng bộ nhớ thực còn phụ thuộc allocator và cách hệ điều hành quản lý trang nhớ. Không đánh đồng **capacity**, số byte yêu cầu cấp phát và **resident memory** quan sát từ công cụ hệ thống.

### 8.2. Bộ nhớ đỉnh khi mở rộng

Khi mảng đã chứa nhiều phần tử phải chuyển sang vùng mới, trong một khoảng ngắn có thể tồn tại cả **vùng cũ** và **vùng mới**. Do đó **bộ nhớ đỉnh** có thể cao hơn chỉ số capacity cuối cùng. Đặt trước một lần khi cấu trúc còn rỗng có thể giảm những lần cấp phát chuyển vùng trong giai đoạn xây dựng, nhưng không bảo đảm tổng bộ nhớ luôn thấp hơn cách không reserve.

Nếu không biết chắc số lượng bản ghi, hãy ước lượng theo **giới hạn tin cậy**, hoặc giữ cách tăng hình học mặc định thay vì reserve một giá trị quá lớn.

## 9. Phản ví dụ quan trọng: reserve liên tục có thể biến O(N) thành O(N²)

Một cách tối ưu sai là gọi **reserve(size + 1)** trước **mỗi** lần thêm:

~~~cpp
std::vector<int> values;
for (int i = 0; i < 10000; ++i) {
    values.reserve(values.size() + 1); // Không nên làm.
    values.push_back(i);
}
~~~

Trong tình huống vector tăng capacity đúng bằng mức được yêu cầu, mỗi vòng lặp có thể buộc cấp vùng mới và chuyển gần như toàn bộ phần tử cũ. Tổng công việc khi đó tỷ lệ:

\[
0+1+2+\dots+(N-1)=\frac{N(N-1)}{2}=O(N^2).
\]

Điều này làm mất lợi thế **mở rộng hình học** mà thư viện thường triển khai. Cách đúng khi đã biết số lượng:

~~~cpp
std::vector<int> values;
values.reserve(10000); // Gọi một lần trước vòng lặp.
for (int i = 0; i < 10000; ++i) {
    values.push_back(i);
}
~~~

Nếu không biết trước quy mô, thường nên **để vector tự tăng capacity**; chỉ reserve lại khi có một dự báo mới đủ lớn và có cơ sở thực tế, thay vì tăng từng chỗ một. Những lần gọi reserve có tham số **nhỏ hơn hoặc bằng capacity hiện tại** không buộc cấp phát lại, nhưng việc gọi liên tục vẫn không có lợi rõ ràng.

## 10. Thực hành đo số lần tăng dung lượng

Đo thời gian đơn thuần có thể nhiễu bởi môi trường. Trước hết hãy **đếm số lần capacity tăng** khi thêm một số lượng phần tử cố định.

~~~cpp
#include <cstddef>
#include <iostream>
#include <vector>

std::size_t count_growth(std::size_t n, bool preallocate) {
    std::vector<int> data;
    if (preallocate) {
        data.reserve(n);
    }

    std::size_t grows_during_push = 0;
    std::size_t old_capacity = data.capacity();

    for (std::size_t i = 0; i < n; ++i) {
        data.push_back(static_cast<int>(i));
        if (data.capacity() != old_capacity) {
            ++grows_during_push;
            old_capacity = data.capacity();
        }
    }
    return grows_during_push;
}

int main() {
    constexpr std::size_t N = 100000;
    std::cout << "No reserve: " << count_growth(N, false) << '\n';
    std::cout << "Reserve: " << count_growth(N, true) << '\n';
}
~~~

**Kỳ vọng về mặt hợp đồng:** với preallocate = true và N được đặt trước thành công, số lần capacity tăng **trong vòng push** là 0. Với preallocate = false, số lần tăng phụ thuộc thư viện và dung lượng ban đầu; không nên đưa ra một con số cố định cho mọi nền tảng.

Chỉ số này không bao gồm lần cấp phát **trước** vòng lặp khi reserve được gọi. Nó cũng không đo trực tiếp số phần tử di chuyển, thời gian cấp phát hoặc tổng bộ nhớ đỉnh. Để đánh giá hiệu năng thực tế, cần thêm phép đo thời gian đáng tin cậy và bộ dữ liệu đại diện.

### 10.1. Quy trình đo hợp lý

1. Chọn số lượng phần tử thực tế: N nhỏ, N trung bình và N lớn.
2. Dùng **cùng loại phần tử**, **cùng dữ liệu**, **cùng chính sách xử lý** cho hai phương án.
3. Tách chi phí tạo dữ liệu, mở tệp hoặc kết nối mạng ra khỏi phép đo xây mảng nếu muốn đánh giá riêng reserve.
4. Đo cả **số lần tăng capacity**, **thời gian** và **bộ nhớ**, lặp nhiều lượt khi môi trường đo cho phép.
5. Thử trường hợp dự báo chính xác, dự báo thiếu và dự báo quá lớn.
6. Kiểm tra **số phần tử và giá trị cuối cùng** ở cả hai phương án để bảo đảm tối ưu không đổi ngữ nghĩa.

Nếu khác biệt không đáng kể và quy mô không ổn định, việc thêm logic ước lượng đôi khi không đáng với độ phức tạp triển khai.

## 11. An toàn khi giữ tham chiếu, con trỏ và iterator

Trong C++, **std::vector** dùng vùng lưu trữ liên tiếp. Khi reserve thực sự cấp phát lại, các **con trỏ**, **tham chiếu** và **iterator** vào phần tử cũ đều bị vô hiệu hóa. Một lần push_back làm tăng capacity cũng có tác động tương tự.

~~~cpp
std::vector<int> values = {10, 20};
int* old_ptr = &values[0];

values.reserve(100);  // Có thể cấp phát lại.
// Không sử dụng old_ptr sau một lần reserve đã cấp phát lại.
int* current_ptr = &values[0];
(void)old_ptr;        // Chỉ để minh họa; không dereference.
(void)current_ptr;
~~~

Không thể dùng giá trị pointer đã bị invalid để truy cập phần tử, dù nội dung logic của vector vẫn giữ nguyên. Sau thao tác có thể tái cấp phát, hãy lấy lại pointer/iterator từ vector. Trường hợp cần địa chỉ phần tử ổn định qua các lần tăng kích thước, cân nhắc cấu trúc khác hoặc giữ **chỉ số/ID ổn định theo đặc tả**, và kiểm tra cả quy tắc vô hiệu hóa khi chèn/xóa.

Đặt trước đủ dung lượng có thể giúp tránh việc **tái cấp phát trong một giai đoạn append**, nhưng **không** bảo đảm rằng chèn/xóa ở giữa không làm iterator bị vô hiệu hóa.

## 12. Khi nào nên dùng reserve?

| Tình huống | Gợi ý | Lý do |
| --- | --- | --- |
| Đọc tệp có metadata cho biết số bản ghi | **Reserve số lượng dự kiến** sau khi kiểm tra giới hạn | Giảm cấp phát trong vòng nạp |
| Xây vector từ bộ sưu tập đã biết độ dài | **Reserve ít nhất độ dài đó** | Dự báo gần chính xác và ít công |
| Gom kết quả từ nhiều nguồn đã biết số phần tử | **Reserve theo tổng số ước tính** nếu đủ tin cậy | Giảm cấp phát và di chuyển |
| Dữ liệu streaming không biết khi nào dừng | **Để thư viện tự mở rộng** | Mở rộng hình học đã có chi phí khấu hao tốt |
| Ước lượng có thể lớn gấp 100 lần thực tế | **Không reserve toàn bộ ước lượng thiếu tin cậy** | Tránh phí bộ nhớ |
| Cần n phần tử hợp lệ để truy cập bằng chỉ số ngay | **Resize hoặc tạo đủ phần tử**, không chỉ reserve | Reserve không làm size tăng |
| Chèn/xóa giữa dãy là chủ yếu | **Đánh giá lại cấu trúc hoặc cách thao tác** | Reserve không loại bỏ chi phí dịch chuyển |
| Giữ con trỏ lâu dài vào phần tử vector | **Thiết kế lại cơ chế tham chiếu khi cần** | Reserve không bảo đảm ổn định địa chỉ vĩnh viễn |

Một quyết định thực tế gồm **dự kiến số phần tử**, **giới hạn bộ nhớ**, **kiểu thao tác chính**, **giá trị phần tử có đắt khi di chuyển không** và **mức nhạy cảm với độ trễ**.

## 13. Bài tập vận dụng

### Bài 1 — Phân biệt size và capacity

Một vector mới có size = 0, capacity = 0. Chương trình gọi reserve(50), sau đó push_back 12 lần.

**Câu hỏi:** Sau reserve, size bằng bao nhiêu? Sau 12 lần thêm, size bằng bao nhiêu? Có thể kết luận capacity cuối cùng chính xác là 50 không?

*Gợi ý đáp án:* size lần lượt là 0 và 12; capacity cuối **ít nhất 50**, không có yêu cầu bằng đúng 50.

### Bài 2 — Reserve hay resize?

Bạn đã biết cần tính 200 giá trị từ một công thức, và muốn ghi trực tiếp kết quả vào các vị trí từ 0 đến 199 của vector C++.

**Câu hỏi:** Nên dùng reserve(200) rồi ghi qua toán tử chỉ số, hay resize(200) rồi ghi? Giải thích.

*Gợi ý đáp án:* **resize(200)** tạo đủ 200 phần tử hợp lệ để ghi theo chỉ số. Reserve(200) chỉ bảo đảm sức chứa; truy cập chỉ số khi size vẫn 0 là không hợp lệ.

### Bài 3 — Tính chi phí di chuyển

Giả sử mảng động khởi đầu rỗng, chính sách tăng dung lượng bằng cách nhân đôi từ 1. Khi thêm đủ 16 phần tử, các lần mở rộng chuyển lần lượt 1, 2, 4, 8 phần tử cũ.

**Câu hỏi:** Tổng số phần tử cũ được chuyển là bao nhiêu? Nếu đặt trước 16 chỗ ngay từ đầu, trong 16 lần push còn bao nhiêu lần chuyển do thiếu capacity?

*Gợi ý đáp án:* Tổng là **15** lượt chuyển; với reserve đủ 16, không cần chuyển do mở rộng **trong các lượt push**.

### Bài 4 — Dự báo thiếu

Dự báo 10.000 bản ghi nhưng nhận 14.000. Đặt trước 10.000 rồi append 14.000 phần tử.

**Câu hỏi:** Reserve có còn ích không? Có thể tránh mọi lần cấp phát lại không?

*Gợi ý đáp án:* Vẫn có ích vì ít nhất 10.000 lượt đầu không phải mở rộng do thiếu capacity. Khi vượt capacity, vẫn có thể phải cấp phát lại; không được khẳng định số lần tăng chính xác nếu không biết chính sách thư viện.

### Bài 5 — Anti-pattern

So sánh **reserve(N) một lần trước vòng lặp** với **reserve(size + 1) trước mỗi lần push_back**. Trong tình huống mỗi lần reserve thêm một chỗ buộc cấp phát lại, tổng số phần tử phải chuyển sau N lần thêm có bậc bao nhiêu?

*Gợi ý đáp án:* Một lần reserve đủ N tránh chuyển do mở rộng trong giai đoạn thêm; tăng từng chỗ có thể đòi tổng O(N²) lượt chuyển.

### Bài 6 — Bộ nhớ

Một ứng dụng dự đoán sẽ chứa 1.000.000 phần tử, mỗi ô của mảng lưu trực tiếp đối tượng có kích thước b byte.

**Câu hỏi:** Ước lượng vùng lưu trữ tối thiểu cho capacity = 1.000.000. Tại sao không thể dùng con số đó làm chính xác mức RAM mà hệ điều hành báo cho toàn tiến trình?

*Gợi ý đáp án:* Vùng phần tử cỡ **1.000.000 × b byte**; tiến trình còn có metadata, vùng cấp phát khác, chính sách allocator và trang bộ nhớ của hệ điều hành.

### Bài 7 — API đa ngôn ngữ

Trong Java, gọi ensureCapacity(500) trên ArrayList rỗng. Trong Rust, gọi reserve(500) trên Vec đã có len = 100. Trong Python, tạo [None] * 500.

**Câu hỏi:** Cách nào làm size/len thay đổi? Rust bảo đảm capacity tối thiểu bao nhiêu? Vì sao Python không tương đương?

*Gợi ý đáp án:* Java ensureCapacity không đổi size; Rust reserve(500) không đổi len nhưng bảo đảm capacity **ít nhất 600**; Python tạo 500 phần tử thật.

## 14. Checklist trước khi tối ưu bằng cách đặt trước dung lượng

1. **Quy mô có biết trước tương đối tin cậy không?** Nếu có, lấy số lượng từ dữ liệu thực hoặc metadata có kiểm tra.
2. **Có đủ giới hạn bộ nhớ không?** Không cấp phát theo số lượng chưa kiểm chứng hoặc vượt khả năng hệ thống.
3. **Đang cần capacity hay cần size?** Append dần thì reserve; ghi theo chỉ số vào các phần tử đã tồn tại thì resize/tạo phần tử.
4. **Có gọi reserve quá nhiều lần không?** Ưu tiên một lần trước vòng lặp; tránh ép tăng từng chỗ.
5. **Đã hiểu cam kết của API chưa?** Thường là capacity **ít nhất N**, không phải đúng N; Rust reserve nhận số chỗ bổ sung.
6. **Có giữ con trỏ/iterator vào vùng cũ không?** Reserve hoặc append làm cấp phát lại có thể vô hiệu hóa chúng.
7. **Có đang tối ưu đúng thao tác không?** Reserve không loại chi phí chèn/xóa giữa hay chi phí xử lý giá trị.
8. **Đã so sánh kết quả và đo trên dữ liệu đại diện chưa?** Tính cả cấp phát ban đầu, bộ nhớ dự phòng và trường hợp dự báo sai.
9. **Có cần thu hồi chỗ dự phòng sau đợt xử lý không?** Kiểm tra hợp đồng của API thu nhỏ; không giả định clear luôn nhả capacity hoặc shrink_to_fit luôn thành công.
10. **Có ràng buộc ngoại lệ khi hết bộ nhớ không?** Thiết kế phản ứng hợp lý khi yêu cầu cấp vùng lớn không thành công.

## 15. Tổng kết

**Đặt trước dung lượng** là cách cho mảng động biết rằng sắp có thêm nhiều phần tử, nhằm giảm những lần cấp phát và di chuyển phần tử trong lúc xây dữ liệu. Quy tắc quan trọng nhất là **reserve chỉ tăng khả năng chứa, không tạo các phần tử hợp lệ**, còn **resize làm thay đổi số lượng phần tử**. Với số lượng phần tử đã biết tương đối chính xác, reserve một lần sớm thường là tối ưu có giá trị. Khi quy mô không chắc chắn hoặc bộ nhớ hạn chế, cơ chế mở rộng hình học mặc định vẫn có **O(1) khấu hao mỗi lần thêm cuối** và có thể là lựa chọn tốt hơn.

Tư duy này cũng thể hiện nguyên tắc xuyên suốt của **cấu trúc dữ liệu**: chỉ tối ưu khi hiểu **bất biến size–capacity, thao tác thường xuyên, loại chi phí được phân tích và đánh đổi bộ nhớ**. Nhờ vậy, bạn có thể đưa ra quyết định có căn cứ thay vì chỉ tăng một thông số capacity theo cảm tính.
