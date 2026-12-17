# Đối chiếu vector, danh sách và mảng số khi ước lượng bộ nhớ trước khi nộp

Cùng một dãy `n` số nguyên có thể chiếm lượng bộ nhớ khác nhau khi được lưu bằng `vector` C++, `list` Python hoặc một mảng số có kiểu phần tử cố định. Khác biệt đến từ cách biểu diễn phần tử, vùng tham chiếu, dung lượng dự trữ và những bản sao còn tồn tại trong lúc chạy.

Để ước lượng trước khi nộp, không chỉ đếm số phần tử hoặc nhìn kích thước tệp đầu vào. Bạn cần biết **mỗi cấu trúc lưu gì**, **những cấu trúc nào cùng tồn tại** và **hệ thống đo tổng bộ nhớ theo cách nào**. Bài học dùng ca truy vấn tĩnh và động trong tình huống `luyen-de-theo-ma` để làm rõ các bước này.

## 1. Ba cấu trúc có hình thức giống nhau nhưng cách lưu khác

| Cấu trúc | Mô hình lưu cần quan tâm | Hệ quả khi ước lượng |
| --- | --- | --- |
| `std::vector<T>` trong C++ | Vùng phần tử liên tiếp, có số phần tử và dung lượng chứa riêng | Tính theo kiểu `T` và `capacity`, cộng cấu trúc quản lý cùng vùng phụ |
| `list` Python | Dãy các tham chiếu tới đối tượng | Tính vùng tham chiếu và các đối tượng được trỏ tới, tránh đếm lặp đối tượng dùng chung |
| `array.array` Python | Mảng phần tử số theo mã kiểu có kích thước xác định ở môi trường chạy | Tính theo `itemsize`, số phần tử, dung lượng cấp phát và cấu trúc quản lý |

Ở đây “danh sách Python” nói tới `list`, không phải một danh sách liên kết. Nó hỗ trợ truy cập theo chỉ số, nhưng không lưu mọi số nguyên dưới dạng một dãy giá trị nguyên thủy liền nhau như một mảng số thuần.

`std::vector<bool>` có cách biểu diễn đặc biệt so với mô hình `vector<T>` thông thường. Vì vậy, không lấy công thức phần tử thông thường áp cho mọi kiểu chuyên biệt mà không kiểm tra.

## 2. Phân biệt phần dữ liệu, bộ nhớ phụ và bộ nhớ toàn tiến trình

Một phép tính có thể chỉ cần vài biến ngoài dãy, nhưng chương trình vẫn giữ dãy, dữ liệu đọc và môi trường chạy.

Nên phân biệt:

- **Phần dữ liệu:** các giá trị, bảng tiền tố, cạnh hoặc trạng thái cần giữ.
- **Bộ nhớ phụ của thuật toán:** cấu trúc bổ sung ngoài dữ liệu được chọn làm đầu vào, theo quy ước phân tích đã nêu.
- **Bộ nhớ đỉnh của chương trình:** lượng bộ nhớ lớn nhất cùng được giữ trong một lần chạy.
- **Số đo toàn tiến trình:** còn chịu ảnh hưởng của thư viện, môi trường chạy, bộ cấp phát, ngăn xếp và cách công cụ đo.

Nếu chỉ tính một bảng tiền tố, hãy gọi kết quả là dung lượng phần tử của bảng. Không trình bày nó như mức bộ nhớ tối đa chắc chắn của chương trình.

Một mô hình tổng quát là:

```text
Bộ nhớ đỉnh ≈ dữ liệu còn sống
             + bản sao và vùng tạm còn sống
             + bộ đệm vào/ra
             + cấu trúc quản lý và môi trường chạy
```

Các thành phần không nhất thiết dễ đo hoàn toàn bằng một hàm duy nhất. Cần kết hợp phép tính theo cấu trúc với số đo tiến trình trong môi trường đã ghi rõ.

## 3. `vector`: tính phần tử theo dung lượng, không chỉ kích thước

Với C++:

```cpp
std::vector<std::int64_t> prefix(n + 1, 0);
```

Nếu `std::int64_t` có sẵn, đây là kiểu nguyên có dấu đúng 64 bit. Trong môi trường có byte 8 bit quen thuộc, phần tử chiếm 8 byte. Có thể dùng `sizeof` để xác nhận đơn vị của môi trường:

```cpp
std::size_t element_bytes = sizeof(std::int64_t);
std::size_t reserved_bytes = prefix.capacity() * element_bytes;
```

`reserved_bytes` mô tả vùng phần tử theo dung lượng báo bởi `vector`; chưa gồm mọi chi phí của bộ cấp phát và tiến trình. Với các kích thước trong ràng buộc bài, cũng cần bảo đảm phép nhân dùng để ước lượng không vượt kiểu số của chính phép tính.

### 3.1. `size` và `capacity`

- `size()` là số phần tử đang tồn tại.
- `capacity()` là số phần tử có thể chứa trước khi cần cấp phát lại theo giao diện đó.

Khi thêm dần bằng `push_back`, container có thể giữ dung lượng lớn hơn số phần tử hiện tại. Không mặc định luôn có `capacity == size` hoặc luôn có một hệ số tăng giống nhau trên mọi triển khai.

```cpp
std::vector<std::int64_t> a;
a.reserve(n);  // Chuan bi dung luong, chua tao n phan tu.
```

Sau `reserve`, không được ghi `a[0]` nếu `size()` vẫn bằng `0`. Muốn ghi theo chỉ số, cần tạo hoặc thay đổi kích thước; muốn xây dần, dùng giao diện thêm phần tử phù hợp.

### 3.2. Cấp phát lại có thể tạo bộ nhớ đỉnh cao hơn trạng thái cuối

Một lần tăng dung lượng có thể cần vùng mới trong khi vùng cũ chưa được giải phóng hoàn toàn. Các bản sao hoặc vùng tạm trong thuật toán cũng có thể cùng tồn tại.

Dự trữ theo một cận hợp lý có thể giảm các lần cấp phát lại khi biết trước số phần tử. Nhưng dự trữ quá lớn cũng tự làm tăng nhu cầu bộ nhớ. Không dùng `reserve` như một lệnh tối ưu vô điều kiện.

`clear()` loại các phần tử nhưng không bảo đảm trả toàn bộ dung lượng dự trữ về hệ điều hành. Sau một test lớn, vùng nhớ của container có thể vẫn được giữ cho các test sau. Việc quản lý và tái sử dụng vùng nhớ phải được đánh giá theo chương trình thực tế.

## 4. `list` Python: vùng tham chiếu và đối tượng số nguyên

Một danh sách:

```python
values = [1000000000, 1000000001, 1000000002]
```

có đối tượng danh sách bên ngoài, vùng chứa các tham chiếu và các đối tượng số nguyên. Độ lớn của số nguyên cũng có thể ảnh hưởng dung lượng của từng đối tượng.

Không thể coi một triệu phần tử là đúng tám triệu byte chỉ vì các giá trị toán học đều vừa số nguyên 64 bit. Tám byte mỗi giá trị là mô hình của vùng số nguyên thủy 64 bit, không phải toàn bộ đồ thị đối tượng của `list`.

### 4.1. `sys.getsizeof` thường chỉ là phép đo nông

Trong CPython, có thể khảo sát:

```python
import sys

print(sys.getsizeof(values))
print(sys.getsizeof(values[0]))
```

Kích thước danh sách không tự bao gồm tất cả các đối tượng mà nó tham chiếu. Cộng kích thước ngoài với kích thước từng số là một cách nghĩ ban đầu, nhưng còn phải xử lý dùng chung đối tượng.

Các con số cụ thể phụ thuộc phiên bản, kiến trúc và triển khai Python. Không gán một số byte phổ quát cho một đối tượng chỉ từ một số đo trên máy khác.

### 4.2. Không đếm một đối tượng dùng chung nhiều lần

```python
values = [0] * n
```

tạo `n` ô tham chiếu. Các ô có thể trỏ đến cùng đối tượng số nguyên `0` trong cách triển khai đang xét. Khi nhiều ô được thay bằng các tổng khác nhau, đồ thị đối tượng có thể thay đổi đáng kể.

Vì vậy, đo danh sách vừa khởi tạo toàn `0` rồi dùng con số đó đại diện cho bảng tiền tố đã tính xong có thể đánh giá thấp bộ nhớ.

Tương tự, phép gán:

```python
other = values
```

không tự tạo một danh sách độc lập. Nó tạo thêm tên cho cùng đối tượng. Còn một bản sao danh sách theo kiểu nông tạo vùng tham chiếu mới nhưng có thể vẫn dùng chung các phần tử bất biến.

Điều này ảnh hưởng cả tính đúng lẫn phép đếm bộ nhớ. Để tính dung lượng dữ liệu, cần đếm những đối tượng thật sự tồn tại, không chỉ số tên biến.

### 4.3. Đo một tập danh sách số nguyên dùng chung đối tượng

Đoạn sau minh họa phép cộng nông cộng các đối tượng số nguyên phân biệt cho hai danh sách phẳng trong CPython:

```python
import sys


def estimate_integer_lists(*lists):
    seen_containers = set()
    seen_numbers = set()
    total = 0

    for values in lists:
        identity = id(values)
        if identity not in seen_containers:
            total += sys.getsizeof(values)
            seen_containers.add(identity)

        for value in values:
            identity = id(value)
            if identity not in seen_numbers:
                total += sys.getsizeof(value)
                seen_numbers.add(identity)

    return total
```

Giao diện giả định các phần tử đều là số nguyên, không phải một cấu trúc lồng tùy ý. Kết quả là ước lượng của các đối tượng đang khảo sát tại thời điểm gọi, không phải bộ nhớ đỉnh toàn tiến trình. Các tập `seen` phục vụ đo cũng tự dùng bộ nhớ; không để công cụ đo làm sai diễn giải về chương trình gốc.

## 5. `array.array`: số có kiểu cố định trong Python

Thư viện chuẩn Python có `array`, phù hợp một số nhu cầu lưu dãy số có cùng kiểu:

```python
from array import array

prefix = array("q", [0]) * (n + 1)
print(prefix.itemsize)
```

Mã kiểu `q` biểu diễn một kiểu số nguyên có dấu theo quy định của mô-đun. Kiểm tra `itemsize` trong môi trường chạy để biết kích thước phần tử thực tế. Nếu `itemsize == 8`, vùng phần tử đang dùng có kích thước:

```text
(n + 1) × 8 byte
```

Còn có đối tượng mảng và khả năng dung lượng cấp phát phụ theo triển khai. Không lấy phép nhân đó làm toàn bộ số đo của tiến trình.

### 5.1. Đánh đổi so với `list`

Mảng số gọn hơn trong nhiều tình huống lưu giá trị kiểu cố định, nhưng:

- Mọi giá trị lưu phải nằm trong phạm vi mã kiểu.
- Truy cập hoặc tính toán ở Python vẫn có cơ chế chuyển giá trị sang đối tượng cần cho biểu thức.
- Thao tác thêm, chèn, cắt và chuyển kiểu có chi phí riêng.
- Không mặc định nó luôn nhanh hơn `list` cho mọi vòng lặp.

Nếu đáp án hoặc tổng vượt kiểu của mảng, việc Python `int` có độ lớn tùy ý không làm ô mảng tự mở rộng để chứa số đó. Cần phân tích cận trước khi lưu.

### 5.2. Tránh tạo bản trung gian lớn chỉ để chuyển đổi

```python
# Co the giu dong thoi danh sach lon va mang moi trong luc chuyen.
packed = array("q", large_list)
```

Sau khi tạo xong, nếu `large_list` vẫn còn tham chiếu, hai biểu diễn vẫn cùng tồn tại. Ngay cả khi bỏ tên danh sách sau đó, bộ nhớ đỉnh trong lúc chuyển đã có thể cao hơn trạng thái cuối.

Nếu biết kích thước hoặc có thể xây mảng trực tiếp từ luồng dữ liệu, hãy cân nhắc tránh bản danh sách đầy đủ không cần thiết. Tuy nhiên, phải giữ cách đọc đủ nhanh và đúng định dạng.

`numpy` không thuộc thư viện chuẩn Python. Không chọn một giải pháp phụ thuộc gói ngoài mà chưa xác nhận hệ thống chấm cung cấp và thể lệ cho phép. Với bài học này, `array` giúp khảo sát mảng số mà không cần một gói bên ngoài.

## 6. Ca thực hành truy vấn tĩnh: chỉ số từ 1 và tính cả hai đầu

Dùng nhánh truy vấn tĩnh trong tình huống `luyen-de-theo-ma`, gắn với [CSES 1646](https://cses.fi/problemset/task/1646). Dữ liệu dưới đây là ca tự kiểm tra được cung cấp cho bài học; trước khi nộp, cần đọc định dạng và giới hạn chuẩn trên trang đề.

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Các truy vấn dùng chỉ số bắt đầu từ `1` và tính cả hai đầu đoạn. Đầu ra, viết bằng các chữ số nguyên không có dấu phân cách hàng nghìn:

```text
1000000000
2
3000000000
2000000009
```

Định nghĩa:

```text
prefix[0] = 0
prefix[i] = tổng i phần tử đầu
Tổng đoạn [l, r] = prefix[r] − prefix[l − 1]
```

Ba phần tử đầu có tổng `3000000000`, vượt phạm vi số nguyên có dấu 32 bit. Chọn biến nhận 64 bit chưa đủ nếu một phép cộng trung gian vẫn được thực hiện trong kiểu hẹp trước khi gán.

So với cộng trực tiếp mỗi đoạn, tổng tiền tố trả chi phí tiền xử lý và thêm bảng để mỗi truy vấn chỉ cần một phép trừ. Đây là một đánh đổi giữa thời gian và dữ liệu cần giữ.

## 7. C++: xây bảng tiền tố mà không giữ thêm dãy gốc

Ví dụ C++17 dưới đây giải mô hình truy vấn tĩnh của ca đã cho:

```cpp
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, q;
    if (!(std::cin >> n >> q)) {
        return 0;
    }

    std::vector<std::int64_t> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        std::int64_t value;
        std::cin >> value;
        prefix[i] = prefix[i - 1] + value;
    }

    for (int i = 0; i < q; ++i) {
        int left, right;
        std::cin >> left >> right;
        std::cout << prefix[right] - prefix[left - 1] << '\n';
    }

    return 0;
}
```

Các phép cộng dùng toán hạng 64 bit ngay từ đầu. Để dùng cho dữ liệu khác, vẫn phải tính cận tổng từ giới hạn chuẩn của bài và xác nhận kiểu đó đủ.

Phần dữ liệu chính chỉ có bảng `n + 1` tổng, không cần một mảng `a` nữa vì sau khi cộng vào tiền tố, giá trị vừa đọc không còn được dùng riêng. Thời gian `O(n + q)`, bộ nhớ dữ liệu `O(n)`.

Với một kích thước minh họa `n = 200000`, nếu phần tử dài 8 byte, `200001` phần tử đang dùng cần `1600008` byte, xấp xỉ `1.526` MiB. Đây là số cho phần tử đang dùng. Nếu tính vùng dự trữ, dùng `capacity`; nếu tính toàn tiến trình, cộng các thành phần khác.

Giữ cả `a` và `prefix` sẽ thêm một vùng theo `n` phần tử. Điều đó có thể phù hợp nếu cần dữ liệu gốc cho việc khác, nhưng không cần thiết cho các truy vấn tĩnh này.

## 8. Python: đối chiếu `list` và mảng số cho cùng công thức

### 8.1. Bản `list`

Phần lõi thường có dạng:

```python
prefix = [0] * (n + 1)
for i in range(1, n + 1):
    prefix[i] = prefix[i - 1] + next_value()
```

`next_value()` ở đây đại diện cho cách lấy số tiếp theo, chưa phải một hàm thư viện có sẵn. Độ phức tạp theo số phép toán vẫn tuyến tính với kiểu và cận số phù hợp, nhưng cách lưu là các tham chiếu tới số nguyên Python.

### 8.2. Bản mảng số dùng thư viện chuẩn

Ví dụ sau đọc token theo từng dòng, dùng `array` cho tổng tiền tố và gom đầu ra theo khối:

```python
from array import array
import sys


def integers():
    for line in sys.stdin.buffer:
        for token in line.split():
            yield int(token)


def main():
    tokens = integers()
    try:
        n = next(tokens)
    except StopIteration:
        return
    q = next(tokens)

    prefix = array("q", [0]) * (n + 1)
    total = 0
    for i in range(1, n + 1):
        total += next(tokens)
        prefix[i] = total

    pending = []
    for _ in range(q):
        left = next(tokens)
        right = next(tokens)
        pending.append(str(prefix[right] - prefix[left - 1]))
        if len(pending) >= 4096:
            sys.stdout.write("\n".join(pending) + "\n")
            pending.clear()

    if pending:
        sys.stdout.write("\n".join(pending) + "\n")


if __name__ == "__main__":
    main()
```

Mã dựa vào đầu vào hợp lệ, chỉ số từ `1` và mỗi tổng vừa mã kiểu `q`. Python thực hiện phép cộng trong `int`, nhưng bước gán vào mảng vẫn bị giới hạn bởi kiểu phần tử của mảng.

Không giữ cả tệp token giúp giảm một nguồn bộ nhớ, nhưng cách đọc theo dòng vẫn giữ dòng hiện tại và danh sách token của dòng ấy. Một dòng chứa toàn bộ dãy rất lớn có thể đáng kể. Vì vậy, không được kết luận bộ nhớ đỉnh chỉ bằng dung lượng bảng `prefix`.

Ngưỡng `4096` dòng là lựa chọn minh họa. Nó giới hạn lượng kết quả tích lũy theo số dòng; số byte còn phụ thuộc độ dài mỗi kết quả. Các số trong ca thực hành có độ dài hữu hạn nhỏ, nhưng ở bài in chuỗi dài cần phân tích riêng.

### 8.3. Những gì cần so trước khi kết luận mảng số tốt hơn

Đo trên cùng đầu vào và ghi:

```text
Triển khai, phiên bản Python.
Mã kiểu và itemsize.
Cách đọc dữ liệu, lượng token cùng giữ.
Thời gian đọc và xử lý theo phạm vi đã chọn.
Bộ nhớ đỉnh toàn tiến trình.
Đầu ra có đúng cùng tiêu chí không.
```

`array` có thể giảm phần lưu bảng nhưng không bảo đảm toàn bộ chương trình nhanh hơn. Một bản `list` với cách đọc phù hợp có thể đủ tài nguyên và dễ dùng hơn; một bản mảng số có thể là lựa chọn cần thiết khi bảng lớn sát giới hạn. Quyết định cần dựa vào giới hạn và bằng chứng của chính chương trình.

## 9. Đọc toàn bộ đầu vào có thể lấn át khoản tiết kiệm của bảng

Cách đọc:

```python
tokens = sys.stdin.buffer.read().split()
```

thuận tiện và có thể phù hợp với nhiều bài, nhưng tạo một danh sách token cho cả tệp. Nếu sau đó giữ thêm danh sách số và mảng tiền tố, có thể có nhiều biểu diễn cùng tồn tại.

Ví dụ về các giai đoạn:

| Giai đoạn | Dữ liệu có thể còn sống |
| --- | --- |
| Sau `read().split()` | Danh sách tham chiếu và các token byte |
| Chuyển mọi token thành số rồi giữ lại | Các token, danh sách số và đối tượng số |
| Xây bảng tiền tố | Dữ liệu đã đọc cùng bảng và các giá trị của nó |
| Gom toàn bộ kết quả | Các vùng trước đó cùng danh sách chuỗi đáp án |

Vòng đời cụ thể phụ thuộc cách viết và triển khai. Không phải mọi vùng đều bắt buộc cùng tồn tại mãi, nhưng phải xem biến nào còn giữ tham chiếu và bước nào tạo bản sao.

Giải phóng một tên không bảo đảm mức bộ nhớ do hệ điều hành đo giảm ngay theo cùng số byte. Bộ cấp phát có thể giữ vùng nhớ cho lần dùng sau. Điều cần tránh trước tiên là tạo nhu cầu đỉnh không cần thiết.

Khi đo, tách bài toán: tiết kiệm bao nhiêu ở bảng, còn bao nhiêu ở token, và toàn tiến trình có giảm đủ để đạt giới hạn không. Không suy từ một thành phần nhỏ sang tổng kết quả.

## 10. Sang truy vấn động: dữ liệu cũ trở thành thông tin cần thiết

Nhánh tiếp theo trong tình huống `luyen-de-theo-ma` gắn với [CSES 1648](https://cses.fi/problemset/task/1648), dùng cùng mảng ban đầu và thêm phép gán tại một vị trí:

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Trong ca này:

```text
1 k u: gan gia tri tai vi tri k thanh u.
2 l r: hoi tong doan dong [l, r].
```

Các kết quả truy vấn tổng là:

```text
3000000000
2000000004
4
17
```

Hai phép gán liên tiếp `1 2 4` không được làm tổng thay đổi lần thứ hai.

### 10.1. Ảnh hưởng tới thiết kế lưu trữ

Tổng tiền tố tĩnh không còn cập nhật nhanh khi một phần tử đổi. Cây Fenwick là một lựa chọn có thể xem xét để cập nhật và hỏi tổng trong thời gian logarithm theo số phần tử.

Nếu giao diện Fenwick thêm một độ chênh, để thực hiện phép gán cần:

```text
delta = gia_tri_moi − gia_tri_hien_tai
Fenwick.add(k, delta)
a[k] = gia_tri_moi
```

Giữ mảng giá trị hiện tại cùng cây là một cách cài đơn giản và dễ kiểm tra. Với hai mảng `n + 1` phần tử 64 bit thuần, vùng phần tử đang dùng khoảng:

```text
2 × (n + 1) × 8 byte
```

Nếu `n = 200000` trong ví dụ dung lượng, con số là `3200016` byte, xấp xỉ `3.052` MiB, chưa tính phần quản lý và các vùng khác.

Mảng `a` có vai trò thật trong bản thiết kế này: biết giá trị cũ để tính phép gán. Không được bỏ nó chỉ vì trong bài tĩnh đã bỏ được dãy gốc, rồi nhầm phép gán thành phép cộng.

Có thể thiết kế lấy giá trị cũ từ cấu trúc khác thay vì giữ mảng riêng, nhưng cần tính thêm chi phí và mức rõ của cài đặt. Mỗi khoản tiết kiệm phải giữ đủ thông tin cho các thao tác tiếp theo.

### 10.2. Đối chiếu cấu trúc trước khi tối ưu bộ nhớ

Với ca nhỏ, giữ một bản duyệt trực tiếp: khi gán thì thay phần tử; khi hỏi thì cộng từng giá trị từ `l` đến `r`. So nó với bản Fenwick sau từng truy vấn tổng.

Đặc biệt kiểm tra phép gán lặp cùng giá trị. Nếu tổng vẫn đổi, rất có thể chương trình dùng `u` làm lượng cộng thay vì dùng `delta`.

Bản trực tiếp dùng để kiểm tra tính đúng trên dữ liệu nhỏ; không suy rằng nó đủ nhanh cho toàn bộ giới hạn chuẩn của bài. Trước khi nộp cần đối chiếu lại giới hạn và thời gian của từng ngôn ngữ.

## 11. Tách bộ sinh khỏi lời giải để so hai ngôn ngữ công bằng

Theo nhánh thực hành đã cho, dùng **seed 17** để sinh **100 bộ nhỏ**; mỗi bộ có từ **1 đến 30 phần tử** và **60 thao tác**. Lưu chính các đầu vào đã sinh để C++ và Python đọc cùng dữ liệu.

Seed chỉ đủ tái tạo nếu còn biết thuật toán sinh, môi trường và các quy tắc chọn giá trị, thao tác. Tệp đầu vào đã lưu là bằng chứng trực tiếp giúp tránh việc hai lời giải vô tình chạy trên hai chuỗi ngẫu nhiên khác nhau.

Một quy trình đối chiếu:

1. Bộ sinh tạo dữ liệu hợp lệ theo miền đã chọn và ghi thành các tệp ca độc lập.
2. Bản duyệt trực tiếp tạo kết quả tham chiếu cho từng ca.
3. Bản C++ và bản Python đọc cùng từng tệp ấy.
4. So kết quả theo từng truy vấn tổng.
5. Nếu lệch, lưu chỉ số truy vấn sai đầu tiên và thu nhỏ ca trước khi sửa.

Đề thực tế có thể chỉ nhận một ca trong một lần chạy. Không tự nối 100 ca vào một tệp rồi nộp theo một định dạng mới. Công cụ cục bộ có thể chạy lần lượt 100 tệp hoặc gọi các hàm giải qua một bộ điều phối riêng.

Để kiểm tra dữ liệu cũ, cũng nên gọi liên tiếp nhiều ca trong môi trường kiểm thử có tái sử dụng đối tượng hoặc cấu trúc. Nếu mỗi ca chạy bằng một tiến trình mới, lỗi không đặt lại cấu trúc giữa các lời gọi có thể bị che.

Bài học này quy định công việc thực hành, không ghi nhận rằng các lượt sinh, đo hoặc nộp đã được thực hiện. Người học cần lưu kết quả thực tế của mình cùng phiên bản công cụ và lệnh chạy.

## 12. Đo phần dữ liệu và đo bộ nhớ đỉnh là hai phép kiểm khác nhau

### 12.1. Khảo sát cấu trúc

Với C++:

```text
size, capacity, sizeof(T).
Số mảng, số bản sao và thời điểm cấp phát lại.
```

Với Python:

```text
getsizeof của container trong môi trường cụ thể.
Đối tượng tham chiếu và các đối tượng dùng chung.
itemsize của array.
Token, dòng đang đọc và đầu ra còn giữ.
```

Các phép khảo sát này giải thích sự khác biệt. Chúng chưa thay thế số đo tiến trình.

### 12.2. Đo toàn chương trình

Dùng công cụ phù hợp hệ điều hành để ghi bộ nhớ tối đa, phiên bản trình biên dịch hoặc trình thông dịch và lệnh chạy. Cần biết số đo là bộ nhớ cư trú, bộ nhớ ảo, vùng cấp phát theo một công cụ hay đại lượng khác. Không so hai loại số đo như thể cùng một đại lượng.

Công cụ theo dõi cấp phát Python có thể giúp xác định nơi tạo đối tượng, nhưng không mặc định bao phủ mọi vùng mà hệ điều hành hoặc hệ thống chấm tính vào tiến trình. Cấu hình tìm lỗi C++ cũng có thể thêm bộ nhớ đáng kể; không dùng nó làm số đo đại diện cho bản nộp thông thường.

### 12.3. Ghi riêng các giai đoạn theo phạm vi rõ

Tình huống thực hành yêu cầu với dữ liệu lớn ghi riêng thời gian đọc, thời gian xử lý và bộ nhớ. Hãy định nghĩa ranh giới đo:

- Nếu đọc rồi chuyển thành mọi số trước, có thể tách giai đoạn dễ hơn nhưng chính cách lưu ấy tăng bộ nhớ.
- Nếu vừa đọc vừa xử lý, hai phần xen kẽ; muốn khảo sát riêng có thể cần một phép đo có kiểm soát hoặc một bản thử riêng.
- Số đo của một bản tách giai đoạn không tự là thời gian và bộ nhớ của bản chạy trực tuyến cuối cùng.

Ghi cả tổng thời gian toàn chương trình khi cần đối chiếu giới hạn thi. Không vì phần xử lý nhanh mà bỏ qua chi phí đọc và tạo đầu ra.

## 13. Từ ước lượng đến quyết định trước khi nộp

Có thể dùng một bảng cho từng phương án:

| Thành phần | Số lượng cực đại | Cách biểu diễn | Thời điểm còn sống |
| --- | --- | --- | --- |
| Dữ liệu gốc | Theo `n` hoặc có thể bỏ | `vector`, `list`, `array` | Đến khi thao tác cuối cần nó |
| Bảng tiền tố hoặc Fenwick | `n + 1` ô | Kiểu đủ rộng cho tổng | Suốt phần truy vấn |
| Token đọc vào | Theo dòng hoặc cả tệp | Byte, chuỗi, danh sách | Phụ thuộc cách đọc |
| Truy vấn | Một truy vấn hoặc toàn bộ `q` | Biến hoặc cấu trúc lưu | Phụ thuộc cần xử lý ngoại tuyến không |
| Đầu ra tích lũy | Một khối hoặc toàn bộ | Chuỗi và danh sách | Đến khi ghi xong |
| Vùng tạm | Theo thao tác | Bản sao, sắp xếp, chuyển kiểu | Khi thao tác đang thực hiện |

Sau đó tìm giai đoạn có tổng lớn nhất. Không cộng tất cả vùng từ đầu đến cuối nếu chúng không cùng tồn tại, nhưng cũng không bỏ bản trung gian chỉ vì nó tồn tại ngắn.

Nếu ước lượng sát giới hạn, ưu tiên bỏ dữ liệu không còn cần, giảm bản sao và chọn biểu diễn phù hợp. Thay `list` bằng mảng số chỉ là một công cụ trong số đó.

Nếu giới hạn thoải mái và bản hiện tại rõ ràng, không bắt buộc thay mọi cấu trúc bằng cách lưu khó dùng hơn. Mục tiêu cuối là lời giải đúng, đủ tài nguyên và có thể kiểm chứng.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần sửa |
| --- | --- |
| Mọi dãy một triệu số đều có cùng bộ nhớ | Phân biệt giá trị thuần, tham chiếu và đối tượng |
| `sizeof(vector)` đã tính toàn bộ phần tử | Nó không phải dung lượng vùng phần tử được cấp riêng |
| `getsizeof(list)` đã tính mọi số bên trong | Phải xét đối tượng được tham chiếu và dùng chung |
| Danh sách toàn `0` đại diện mọi trạng thái | Các số sau cập nhật có thể tạo đồ thị đối tượng khác |
| Python `int` lớn tùy ý nên `array` cũng vậy | Mảng số vẫn có giới hạn theo mã kiểu |
| `reserve(n)` cho phép ghi `n` phần tử bằng chỉ số | Dung lượng và số phần tử là hai điều khác nhau |
| Giảm bảng là giảm đúng bằng ấy ở bộ nhớ tối đa | Token, bản sao và môi trường có thể còn chi phối |
| Xóa tên biến làm số đo hệ điều hành giảm ngay | Bộ cấp phát và vòng đời các tham chiếu khác cần được xét |
| Bỏ được dãy ở bài tĩnh thì bài động cũng bỏ tương tự | Phép gán cần biết giá trị cũ hoặc có cách lấy lại đúng |

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Phần tử và tổng tiến trình.** Một bảng có `200001` phần tử nguyên 64 bit, mỗi phần tử 8 byte. Phần dữ liệu đang dùng là bao nhiêu byte? Vì sao chưa được gọi đó là bộ nhớ tối đa của chương trình?

**Bài 2 — Bộ nhớ nông.** Bạn đo một `list` bằng `sys.getsizeof` rồi kết luận không khác mảng số bao nhiêu. Những đối tượng nào có thể chưa được tính? Vì sao cần xử lý trường hợp nhiều ô dùng chung một số nguyên?

**Bài 3 — Tạo mảng.** Sau `vector<long long> a; a.reserve(n);`, có thể ghi ngay `a[n - 1]` không? Muốn tạo đúng `n` phần tử để ghi theo chỉ số, cần thay đổi gì?

**Bài 4 — Ca tĩnh.** Tính lại truy vấn `[2, 5]` của mảng `1000000000, 1000000000, 1000000000, 7, 2`. Nếu chỉ cần các tổng tĩnh, có bắt buộc giữ cả dãy gốc và bảng tiền tố không?

**Bài 5 — Ca động.** Sau khi gán vị trí `2` thành `4`, thực hiện lại cùng phép gán. `delta` lần thứ hai là bao nhiêu? Vì sao cộng thêm `4` vào Fenwick là sai ý nghĩa?

**Bài 6 — Bộ nhớ đỉnh.** Bạn giữ danh sách token, danh sách số, rồi tạo `array` từ danh sách số. Sau khi tạo xong mới xóa hai danh sách. Vì sao bộ nhớ cuối nhỏ hơn không chứng minh chương trình chưa từng vượt giới hạn?

**Bài 7 — Thực hành đối chiếu.** Với seed `17`, tạo 100 ca nhỏ đúng quy tắc của mục 11 và lưu các tệp đầu vào. Nếu hai bản sai khác, cần lưu thông tin nào trước khi sửa? Kết quả sinh giống nhau chỉ theo tên seed có đủ nếu hai bộ sinh khác thuật toán không?

**Bài 8 — Chọn biểu diễn.** `array` giảm phần lưu tổng nhưng bản đo chậm hơn `list`. Có thể kết luận phải bỏ nó trong mọi bài không? Cần đối chiếu thêm những giới hạn và mục tiêu nào?

### Gợi ý tự đối chiếu

1. `1600008` byte, xấp xỉ `1.526` MiB. Chưa có phần quản lý, dung lượng dư, bộ đệm, vùng tạm, thư viện và môi trường chạy.
2. Có thể còn mọi đối tượng số nguyên hoặc đối tượng khác được tham chiếu. Một đối tượng dùng chung không nên bị cộng dung lượng như nhiều đối tượng độc lập, nhưng các ô tham chiếu vẫn tồn tại riêng.
3. Không, `size()` vẫn bằng `0`. Tạo `vector<long long> a(n)` hoặc thay đổi kích thước qua giao diện phù hợp; `reserve` chỉ chuẩn bị dung lượng.
4. Tổng là `2000000009`. Có thể xây tiền tố trực tiếp khi đọc rồi bỏ từng giá trị riêng, vì bài tĩnh này chỉ cần bảng tổng cho các truy vấn.
5. `delta = 4 - 4 = 0`. Phép gán giữ nguyên giá trị không phải phép cộng; cộng thêm `4` sẽ làm tổng tăng sai.
6. Trong lúc chuyển, các biểu diễn có thể cùng sống. Hệ thống tính đỉnh của lần chạy theo cách đo của nó, không chỉ trạng thái cuối sau khi xóa tên.
7. Lưu đầu vào, chỉ số truy vấn sai đầu tiên, các đầu ra và phiên bản công cụ; thu nhỏ ca trước khi sửa. Cùng số seed không bảo đảm cùng tệp nếu quy tắc hoặc thuật toán sinh khác; dùng chính tệp đã lưu cho hai bản.
8. Không. Cần xem bản nào đáp ứng bộ nhớ và thời gian của bài, mức rõ của cài đặt và sự nhất quán phép đo. Một phương án chậm hơn một chút nhưng đủ nhanh và tránh hết bộ nhớ có thể là lựa chọn phù hợp.

Ước lượng bộ nhớ đáng tin cậy cần đi từ cách lưu từng cấu trúc đến thời điểm các cấu trúc cùng tồn tại. Hãy dùng ca truy vấn để xác nhận kiểu số và tính đúng, dùng số đo trong môi trường đã ghi rõ để đối chiếu dung lượng, rồi chọn biểu diễn đáp ứng cả thời gian lẫn bộ nhớ trước khi nộp.