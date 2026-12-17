# Tối ưu nhập xuất khi khối lượng dữ liệu lớn

Một lời giải có thuật toán phù hợp vẫn có thể mất nhiều thời gian để đọc hàng triệu số hoặc in hàng trăm nghìn dòng. Chi phí đến từ việc chuyển dữ liệu giữa chương trình và hệ thống, phân tích văn bản thành giá trị, tạo đối tượng trung gian và đẩy bộ đệm quá thường xuyên.

Tối ưu nhập xuất có ý nghĩa khi lượng dữ liệu lớn và phần xử lý chính đã đủ tốt. Nó không thay thế việc cải thiện một thuật toán có lượng công việc vượt xa giới hạn. Mục tiêu là chọn cách đọc, phân tích và xuất **đúng định dạng, đủ nhanh, không vượt bộ nhớ**, đồng thời vẫn giữ mã dễ kiểm tra.

## 1. Tách ba công việc thường bị gọi chung là nhập xuất

Khi chương trình đọc một số nguyên từ đầu vào văn bản, có ít nhất ba loại công việc:

1. Nhận các byte hoặc ký tự từ nguồn dữ liệu vào vùng đệm.
2. Tìm ranh giới token, xử lý dấu và chuyển chữ số thành giá trị số.
3. Lưu hoặc chuyển giá trị đó cho thuật toán.

Khi in kết quả, quá trình đi theo chiều ngược lại: chuyển giá trị thành văn bản, gom văn bản vào bộ đệm rồi gửi đi.

Do đó, đọc cả tệp một lần chưa có nghĩa toàn bộ công việc chỉ tốn một thao tác. Việc tách thành hàng triệu token và chuyển chúng thành số vẫn cần thời gian và có thể tạo nhiều vùng nhớ.

Có thể dùng một mô hình phân tích:

```text
Thời gian toàn chương trình
= thời gian đọc và phân tích đầu vào
+ thời gian xử lý thuật toán
+ thời gian tạo và xuất kết quả
```

Các phần có thể được thư viện thực hiện xen kẽ, nhưng việc tách ý nghĩa giúp bạn xác định đúng nơi cần cải thiện.

## 2. Khi nào nên tập trung tối ưu nhập xuất?

Nên chú ý sớm khi đề có một hoặc nhiều đặc điểm:

- Tổng số token rất lớn, đặc biệt qua nhiều bộ kiểm thử.
- Thuật toán chỉ thực hiện ít công việc trên mỗi phần tử.
- Cần in một kết quả cho mỗi truy vấn hoặc mỗi phần tử.
- Thời gian chạy sát giới hạn dù độ phức tạp và cấu trúc dữ liệu đã phù hợp.
- Cách đọc hiện tại tạo nhiều đối tượng hoặc lặp nhiều lần qua cùng văn bản.

Ngược lại, nếu chương trình duyệt gần hai mươi tỉ cặp với `n = 200000`, một bộ đọc nhanh hơn không loại bỏ được số cặp đó. Trước hết cần xem lại thuật toán.

Một thứ tự chẩn đoán hợp lý là:

1. Kiểm tra chương trình có đang chờ thêm dữ liệu hoặc có vòng lặp không dừng không.
2. Tính chi phí thuật toán theo toàn bộ dữ liệu và các thao tác ẩn.
3. Xem chi phí đọc, phân tích, sao chép và xuất có đáng kể không.
4. Thay cách nhập xuất có mục tiêu rồi đo lại cùng dữ liệu.

Không nên viết ngay một bộ đọc tùy biến phức tạp cho mọi bài nhỏ. Một cấu hình thư viện chuẩn phù hợp thường là điểm bắt đầu tốt.

## 3. Đọc đúng định dạng trước khi đọc nhanh

### 3.1. Token và dòng là hai mô hình khác nhau

Nếu đề cho các số được phân cách bằng khoảng trắng, một bộ đọc token có thể chấp nhận chúng ở nhiều cách xuống dòng khác nhau, miễn đúng đặc tả.

```text
5
1 2 3 4 5
```

và:

```text
5 1 2
3 4 5
```

có thể biểu diễn cùng một dãy trong mô hình token.

Nhưng với bài xử lý các dòng văn bản, khoảng trắng có thể là dữ liệu. Tự gọi `split()` rồi ghép lại sẽ làm mất số khoảng trắng, dòng rỗng hoặc ranh giới cần thiết.

Trước khi tối ưu, xác nhận:

| Câu hỏi | Ảnh hưởng |
| --- | --- |
| Dữ liệu gồm token hay dòng nguyên vẹn? | Chọn bộ đọc phù hợp, không xóa dữ liệu có ý nghĩa |
| Có số âm hoặc dấu cộng không? | Bộ phân tích số phải nhận đúng cú pháp |
| Có ký tự ngoài ASCII không? | Bộ đọc byte đơn giản chưa chắc thay thế được xử lý ký tự |
| Số lượng phần tử đã biết hay đọc đến EOF? | Điều kiện dừng khác nhau |
| Có nhiều test không? | Phải đọc đủ và đặt lại trạng thái đúng |
| Đầu vào có thể rỗng không? | Giao diện cần biểu diễn không có token |

### 3.2. Không dùng một giá trị hợp lệ làm dấu hiệu hết dữ liệu

Nếu số `0` được phép xuất hiện, không thể dùng “đọc được `0` thì dừng” trừ khi đề quy định đó là dấu kết thúc.

Một giao diện bộ đọc số nên phân biệt:

```text
Có đọc được token không? → giá trị trạng thái.
Token có giá trị bao nhiêu? → tham số kết quả hoặc giá trị trả riêng.
```

Điều này đặc biệt quan trọng khi đọc đến hết tệp. EOF là trạng thái nguồn dữ liệu, không phải một số trong miền đáp án.

## 4. C++: bắt đầu bằng cấu hình luồng chuẩn

Một cấu hình thường dùng cho bài vào/ra thông thường:

```cpp
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    // Doc va ghi bang cin, cout.
    return 0;
}
```

### 4.1. Tắt đồng bộ với các luồng C

`sync_with_stdio(false)` thay đổi cơ chế đồng bộ giữa các luồng C++ và các luồng C tương ứng. Nó có thể giảm chi phí trong cách dùng phù hợp.

Gọi cấu hình trước khi thực hiện nhập xuất. Không dùng nó như một phép sửa được chèn giữa chương trình sau khi đã đọc một phần dữ liệu rồi kỳ vọng mọi môi trường đều hoạt động giống nhau.

Sau khi tắt đồng bộ, nên dùng nhất quán một họ giao diện cho từng luồng. Tránh trộn `cin` với `scanf` hoặc `getchar` để đọc cùng đầu vào mà không có thiết kế rõ; chúng có thể có các bộ đệm không còn được phối hợp theo cách bạn đang giả định. Tương tự, trộn các cách xuất có thể làm thứ tự quan sát được khác mong đợi.

### 4.2. Bỏ ràng buộc tự đẩy đầu ra trước khi đọc

Theo cách cấu hình quen thuộc, `cin` có liên kết với `cout` để đầu ra được đẩy trước thao tác đọc. `cin.tie(nullptr)` bỏ liên kết đó.

Trong bài chấm dữ liệu có sẵn, không cần in lời nhắc trước mỗi số. Bỏ việc đẩy tự động có thể có lợi khi chương trình đọc và ghi xen kẽ nhiều lần.

Trong bài tương tác hoặc chương trình có người dùng chờ lời nhắc, bạn phải chủ động đẩy những câu hỏi cần được thấy trước khi chờ phản hồi. Tối ưu không được làm mất bước đồng bộ mà giao thức cần.

### 4.3. Dùng xuống dòng mà không buộc đẩy mỗi lần

```cpp
std::cout << answer << '\n';
```

`std::endl` vừa thêm xuống dòng vừa đẩy luồng. Nếu dùng nó cho hàng trăm nghìn đáp án trong bài thông thường, việc đẩy nhiều lần có thể tốn thời gian không cần thiết.

```cpp
// Chi dung khi that su can day du lieu ngay tai day.
std::cout << question << std::endl;
```

Thay `endl` bằng `\n` không có nghĩa dữ liệu không bao giờ được xuất. Luồng vẫn có bộ đệm và được xử lý theo cơ chế của nó. Khi dùng bộ đệm tự quản lý, bạn cần bảo đảm phần còn lại được ghi ở cuối.

## 5. Ví dụ cơ sở bằng C++: đọc và in theo dòng dữ liệu

Cho `n` số nguyên. Sau khi đọc mỗi số, in tổng của các số đã đọc đến thời điểm đó. Giả sử:

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10^9
```

Đầu vào:

```text
4
3 -1 5 2
```

Đầu ra:

```text
3
2
7
9
```

Chương trình dùng luồng chuẩn:

```cpp
#include <cstdint>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::int64_t prefix = 0;
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        prefix += value;
        std::cout << prefix << '\n';
    }

    return 0;
}
```

Đây là bài vào/ra thông thường với dữ liệu đã được cung cấp, không phải đối thoại: chương trình không cần đẩy từng tổng ra trước khi hệ thống cung cấp số tiếp theo.

Thời gian theo số phần tử và số ký tự phải đọc, ghi. Dưới các cận kiểu số cố định này, có thể mô tả gọn là `O(n)`. Bộ nhớ phụ của thuật toán chỉ là vài biến, ngoài các bộ đệm của thư viện.

Tổng có trị tuyệt đối không vượt `2 × 10^14`, nên kiểu 64 bit có dấu đủ. Bộ đọc nhanh cũng phải giữ đúng kiểu này; tối ưu nhập xuất không được làm hẹp dữ liệu hoặc đáp án.

## 6. Đọc theo khối bằng byte trong C++

Khi đã có bằng chứng rằng luồng chuẩn còn là phần đáng kể của thời gian, có thể dùng bộ đệm với `fread` hoặc một giao diện đọc khối phù hợp.

Ý tưởng:

1. Đọc một khối byte vào mảng.
2. Lấy lần lượt các byte từ mảng.
3. Chỉ gọi nguồn dữ liệu khi khối hiện tại đã hết.
4. Tách token và chuyển chữ số trực tiếp thành giá trị.

### 6.1. Giao diện minh họa có miền áp dụng rõ

Bộ đọc C++17 sau dành cho đầu vào hợp lệ gồm số nguyên thập phân, có thể có dấu `-`, được phân cách bằng các khoảng trắng ASCII thông thường. Nó không hỗ trợ mọi cú pháp số hay văn bản Unicode. Mỗi số đọc vào được giả sử nằm trong `[-10^18, 10^18]`.

```cpp
#include <cstddef>
#include <cstdint>
#include <cstdio>

class FastInput {
    static constexpr std::size_t BUFFER_SIZE = 1u << 16;
    unsigned char buffer[BUFFER_SIZE];
    std::size_t position = 0;
    std::size_t length = 0;

    int next_byte() {
        if (position == length) {
            length = std::fread(buffer, 1, BUFFER_SIZE, stdin);
            position = 0;
            if (length == 0) {
                return EOF;
            }
        }
        return buffer[position++];
    }

public:
    bool read_integer(std::int64_t& result) {
        int c;
        do {
            c = next_byte();
        } while (c != EOF && c <= ' ');

        if (c == EOF) {
            return false;
        }

        bool negative = false;
        if (c == '-') {
            negative = true;
            c = next_byte();
        }

        std::int64_t value = 0;
        while (c >= '0' && c <= '9') {
            value = value * 10 + (c - '0');
            c = next_byte();
        }

        result = negative ? -value : value;
        return true;
    }
};
```

### 6.2. Những điều cần hiểu trước khi dùng

Giá trị trả từ `next_byte()` là `int`, giúp biểu diễn được các byte và dấu hiệu `EOF` riêng. Không dùng một biến `char` rồi giả định nó luôn giữ đúng `EOF` trên mọi môi trường.

Hàm tích lũy trị tuyệt đối bằng `value * 10 + digit`, sau đó đổi dấu nếu cần. Miền `[-10^18, 10^18]` được chọn để cả độ lớn đang tích lũy và phép đổi dấu đều vừa kiểu 64 bit có dấu. Hàm không phải một bộ đọc tổng quát cho toàn bộ miền số nguyên 64 bit, đặc biệt biên nhỏ nhất có trị tuyệt đối không vừa cùng kiểu có dấu.

Hàm cũng giả định token đúng cú pháp. Nó không phân biệt chi tiết dữ liệu sai định dạng với dữ liệu hợp lệ theo mọi cách. Trong bài thi cấp đầu vào hợp lệ, điều đó có thể phù hợp với giao diện đã chọn. Nếu cần nhận dấu `+`, ký tự phân cách khác hoặc báo lỗi định dạng, phải bổ sung thiết kế và kiểm thử.

Bộ đệm là thành viên của đối tượng. Vị trí tạo đối tượng và kích thước bộ đệm phải phù hợp với bộ nhớ và ngăn xếp của chương trình; không tăng kích thước tùy ý chỉ vì muốn ít lần đọc hơn.

### 6.3. Ranh giới khối không phải ranh giới token

Một số có thể bắt đầu ở cuối khối và tiếp tục trong khối sau. Bộ đọc phải xem việc nạp lại khối là một bước lấy byte bình thường, không xem đó là hết số.

Các ca cần thử gồm:

- Token đầu và cuối của tệp.
- Số âm có dấu ở sát ranh giới khối.
- Tệp không có xuống dòng ở cuối.
- Nhiều khoảng trắng, tab và xuống dòng giữa token.
- Kết thúc ngay sau chữ số cuối.

Một bộ đọc nhanh sai ở ranh giới bộ đệm có thể chỉ thất bại trên dữ liệu lớn, dù toàn bộ ý tưởng thuật toán đúng.

## 7. Xuất theo khối trong C++

Luồng chuẩn đã có bộ đệm; không phải mọi lệnh `cout` đều tương ứng một lần ghi xuống nguồn bên ngoài. Nếu muốn tự gom dữ liệu, có thể tích lũy một lượng vừa phải vào chuỗi rồi ghi theo khối.

Ví dụ minh họa dùng cùng họ giao diện C như bộ đọc ở mục 6:

```cpp
#include <cstdint>
#include <cstdio>
#include <string>

class FastOutput {
    static constexpr std::size_t CHUNK_SIZE = 1u << 16;
    std::string buffer;

public:
    void flush() {
        if (!buffer.empty()) {
            std::fwrite(buffer.data(), 1, buffer.size(), stdout);
            buffer.clear();
        }
    }

    void write_integer(std::int64_t value) {
        buffer += std::to_string(value);
        buffer.push_back('\n');
        if (buffer.size() >= CHUNK_SIZE) {
            flush();
        }
    }
};
```

Sau khi ghi đáp án cuối, phải gọi `flush()` để gửi phần còn lại:

```text
Tạo bộ đọc và bộ ghi.
Đọc dữ liệu, tính toán, gọi write_integer cho các kết quả.
Gọi flush khi hoàn tất.
```

Hàm trong ví dụ giả định việc ghi ra thiết bị thành công, như cách thường dùng trong bài chấm tự động. Nó không phải bộ quản lý lỗi ghi tổng quát cho mọi ứng dụng. Nếu cần bảo đảm đầy đủ khi nguồn ghi có thể lỗi hoặc chỉ nhận một phần dữ liệu, phải xử lý số byte thực sự đã ghi.

Ngưỡng khoảng 64 KiB chỉ là lựa chọn minh họa, không phải kích thước tối ưu chung. Chuỗi có thể vượt ngưỡng một chút sau khi thêm một dòng, nhưng bộ nhớ đệm vẫn bị chặn theo kích thước khối cộng độ dài một dòng. `std::to_string` vẫn có công việc chuyển số thành văn bản; gom khối không làm công việc đó biến mất.

Nếu dữ liệu đầu ra vừa phải, dùng `cout` đã cấu hình và `\n` có thể đơn giản hơn. Chỉ giữ bộ đệm tùy biến khi nó phục vụ một nhu cầu có thật và đã được kiểm tra.

## 8. Python: chọn giữa đọc toàn bộ và đọc từng phần

### 8.1. Đọc toàn bộ bằng giao diện nhị phân

Với đầu vào số nguyên phân cách bằng khoảng trắng:

```python
import sys


def main():
    tokens = sys.stdin.buffer.read().split()
    if not tokens:
        return

    n = int(tokens[0])
    total = 0
    output = []

    for i in range(1, n + 1):
        total += int(tokens[i])
        output.append(str(total))

    sys.stdout.write("\n".join(output) + "\n")


if __name__ == "__main__":
    main()
```

Chương trình giải cùng bài tổng tiền tố ở mục 5. Việc tách theo khoảng trắng không phụ thuộc mỗi dãy được đặt đúng một dòng.

Những vùng nhớ cần nghĩ đến gồm dữ liệu hoặc token đọc vào, danh sách tham chiếu, các đối tượng số được tạo trong lúc xử lý, danh sách chuỗi kết quả và chuỗi ghép cuối. Không thể chỉ tính biến `total` rồi kết luận bộ nhớ `O(1)`.

Ở đây, số token và số dòng đầu ra đều theo `n`, nên bộ nhớ tăng theo lượng dữ liệu. Việc dùng `buffer` không tự loại bỏ chi phí đối tượng hoặc chuyển đổi.

### 8.2. Đọc theo dòng khi phù hợp

Nếu không muốn giữ toàn bộ token, có thể tạo bộ sinh token theo dòng:

```python
import sys


def integers():
    for line in sys.stdin.buffer:
        for token in line.split():
            yield int(token)
```

Cách này chỉ giữ phần dữ liệu đang được xử lý và dòng hiện tại theo cơ chế lặp, thay vì một danh sách token của cả tệp. Nhưng một dòng rất dài vẫn có thể tạo nhiều token cùng lúc. Nó không có bộ nhớ hằng số độc lập với độ dài dòng.

Nếu đề không giới hạn độ dài dòng và bộ nhớ rất chặt, có thể cần bộ phân tích theo khối. Viết bộ phân tích từng byte bằng vòng lặp Python cũng có chi phí đáng kể; không mặc định cách tự viết sẽ nhanh hơn thao tác thư viện. Hãy đo đúng dữ liệu và kiểm tra ranh giới khối nếu chọn hướng đó.

### 8.3. Không đọc đến hết tệp khi giao thức chưa kết thúc

`read()` không có giới hạn thường chờ đến EOF. Trong bài tương tác, hệ thống có thể đang chờ câu hỏi từ bạn và chưa đóng đầu vào. Cố đọc toàn bộ ngay từ đầu có thể làm hai bên cùng chờ.

Đọc toàn bộ phù hợp với bài dữ liệu có sẵn, trong điều kiện bộ nhớ đủ. Bài tương tác cần đọc và ghi theo từng bước của giao thức.

## 9. Python: gom đầu ra có giới hạn

Gom mọi dòng rồi `join` thường tránh nhiều lời gọi xuất riêng, nhưng cũng giữ toàn bộ kết quả trong bộ nhớ. Có thể gom một số dòng rồi xuất, sau đó xóa danh sách.

```python
import sys


def write_in_chunks(values, chunk_lines=4096):
    pending = []
    for value in values:
        pending.append(str(value))
        if len(pending) >= chunk_lines:
            sys.stdout.write("\n".join(pending) + "\n")
            pending.clear()

    if pending:
        sys.stdout.write("\n".join(pending) + "\n")
```

`values` ở đây là một nguồn giá trị để xuất, có thể là bộ sinh tạo kết quả. Gom `4096` dòng chỉ là ví dụ. Nếu độ dài dòng không bị chặn, giới hạn số dòng chưa đồng nghĩa một giới hạn byte cố định; cần chọn tiêu chí theo độ dài khi đầu ra có chuỗi rất lớn.

Không gọi `flush=True` ở mọi dòng trong bài thông thường nếu không có nhu cầu đẩy dữ liệu ngay. Với bài tương tác, ngược lại, phải dùng thao tác đẩy đúng lúc trước khi chờ phản hồi.

Khi xử lý nhiều test, có thể xuất theo từng test hoặc theo khối chung. Nếu một test có đầu ra rất lớn, gom toàn bộ riêng test đó vẫn có thể tốn nhiều bộ nhớ; cần xem kích thước lớn nhất thực sự được giữ.

## 10. Java: đọc có đệm và tránh đối tượng trung gian không cần thiết

Trong Java, cách dùng công cụ phân tích tổng quát rất thuận tiện nhưng có thể tạo chi phí đáng kể trên đầu vào số lượng lớn. Khi phần đọc là điểm nghẽn, có thể cân nhắc:

- `BufferedReader` cùng cách tách token phù hợp.
- `BufferedInputStream` cùng bộ phân tích số đã hiểu và kiểm thử.
- Giữ số trong kiểu nguyên thủy phù hợp thay vì tạo nhiều đối tượng không cần thiết.

Một bộ đọc theo dòng chỉ lấy token của dòng đầu không đủ nếu đề cho phép dữ liệu trải qua nhiều dòng. Nếu dùng bộ đọc token trên các dòng, phải nạp dòng tiếp khi đã hết token và xử lý EOF đúng.

Nếu tự phân tích byte, những câu hỏi giống C++ vẫn tồn tại: dấu âm, khoảng trắng, token qua ranh giới khối, số lớn và cách biểu diễn không còn token. Java có hành vi số học được quy định theo kiểu của nó, nhưng kết quả sau tràn vẫn có thể sai bài.

Với đầu ra, có thể dùng `StringBuilder` để gom văn bản và một giao diện ghi có đệm. Chỉ giữ lượng dữ liệu vừa phải nếu tổng kết quả lớn. Đặt giới hạn theo ký tự hoặc cấu trúc khối phù hợp, rồi ghi và xóa phần đã dùng.

Không cần thay mọi chương trình Java bằng một mẫu đọc byte dài ngay từ đầu. Hãy có một cách đọc rõ ràng cho bài thường và một cách đã kiểm chứng cho dữ liệu lớn; chọn theo giới hạn và bằng chứng thực tế.

## 11. Tối ưu mà không tăng bộ nhớ ngoài dự kiến

| Cách làm | Lợi ích có thể có | Chi phí hoặc rủi ro cần tính |
| --- | --- | --- |
| Đọc toàn bộ tệp | Ít lần gọi đọc ở mức chương trình | Giữ nhiều byte và token cùng lúc |
| Tách toàn bộ thành số | Thuận tiện truy cập lại | Danh sách số cùng các đối tượng hoặc bản dữ liệu có thể cùng tồn tại |
| Đọc theo dòng | Dễ viết, không giữ cả tệp | Dòng lớn vẫn tốn bộ nhớ; nhiều lần phân tích |
| Đọc theo khối | Kiểm soát vùng đệm | Phức tạp ở token qua biên khối và EOF |
| Gom mọi đầu ra | Ít lần gọi ghi | Bộ nhớ theo tổng độ dài kết quả |
| Gom khối đầu ra | Giữ mức đệm có giới hạn | Phải ghi phần cuối và chọn ngưỡng phù hợp |

Khi thuật toán chỉ cần xử lý từng giá trị rồi bỏ, không nên mặc định phải lưu mọi giá trị đã đọc. Nhưng nếu bước sau cần truy cập ngẫu nhiên hoặc sắp xếp, đầu vào có thể phải được giữ theo cấu trúc phù hợp.

Tương tự, bỏ danh sách token để đọc trực tuyến không làm bộ nhớ của một bảng DP lớn biến mất. Phân tích bộ nhớ phải cộng những vùng còn tồn tại cùng lúc, không chỉ một thành phần được tối ưu.

## 12. Lượng ký tự mới là kích thước sát với việc nhập xuất

Hai tệp có cùng số lượng số nguyên có thể khác kích thước byte. Một triệu số một chữ số khác với một triệu số có mười tám chữ số.

Nếu gọi `B_in` là số byte đầu vào và `B_out` là số byte đầu ra, việc đọc, phân tích và ghi tường minh có chi phí ít nhất theo lượng dữ liệu cần đi qua chương trình trong mô hình thông thường.

Với số nguyên độ rộng cố định, số chữ số của mỗi số có một cận hằng, nên thường rút gọn theo số token. Nếu bài xử lý số nguyên rất dài hoặc chuỗi lớn, cần giữ tham số tổng độ dài.

Một cận tổng thể có thể viết:

```text
O(B_in + T_algorithm + B_out)
```

với điều kiện việc phân tích và xây đầu ra được cài tuyến tính theo số byte. Nếu nối chuỗi theo cách sao chép nhiều lần hoặc phân tích cùng một token lặp lại, chi phí có thể cao hơn cận này.

Tối ưu bộ đệm chủ yếu giảm chi phí cố định của nhiều lần gọi và cải thiện cách xử lý dữ liệu. Nó không giúp bỏ qua những byte mà đáp án bắt buộc phải in.

## 13. Đo hiệu năng có mục tiêu

Trước khi thay công cụ, hãy nêu rõ giả thuyết:

```text
Thuật toán đã gần tuyến tính; chương trình có rất nhiều token và ít tính toán.
Giả thuyết: phần phân tích đầu vào chiếm phần đáng kể của thời gian.
Thay đổi: dùng một cách đọc có đệm phù hợp hơn.
Kiểm tra: cùng đầu vào, cùng thuật toán, cùng đầu ra và cấu hình tương ứng.
```

Các điểm cần giữ khi đo:

1. Xác nhận đầu ra đúng trên mẫu, ca nhỏ và biên trước khi so thời gian.
2. Dùng cùng tệp dữ liệu cho các phiên bản.
3. Đo toàn chương trình nếu muốn đánh giá khả năng đạt giới hạn thi.
4. Nếu đo riêng một giai đoạn, không trình bày nó như thời gian toàn bộ.
5. Dùng dữ liệu lớn thật sự, gồm số âm và số nhiều chữ số nếu đề cho phép.
6. Theo dõi bộ nhớ nếu cách đọc hoặc ghi mới tích lũy nhiều dữ liệu.

Không dùng thời gian in lượng văn bản lớn trực tiếp lên cửa sổ terminal để suy ra chính xác thời gian ghi đầu ra trong hệ thống chấm. Việc hiển thị và cuộn cửa sổ có thể tạo chi phí khác. Khi kiểm tra hiệu năng cục bộ, đầu ra nên được xử lý nhất quán giữa các bản, chẳng hạn cùng ghi đến tệp kiểm tra hoặc cùng đích phù hợp phép đo.

Cũng không tắt hẳn đầu ra ở một bản rồi so với bản vẫn tạo và ghi đầy đủ kết quả. Nếu muốn đo riêng thuật toán, phải gọi đúng tên phạm vi đo đó.

Số đo cục bộ có thể dao động và không tái tạo hoàn toàn máy chấm. Kết hợp phân tích, vài lần đo có kiểm soát và khoảng dự phòng hợp lý; tránh khẳng định một hệ số nhanh hơn cố định cho mọi đầu vào.

## 14. Các lỗi dễ xuất hiện sau khi tối ưu

| Biểu hiện | Nguyên nhân cần kiểm tra |
| --- | --- |
| Chương trình dừng ở số `0` | Dùng giá trị hợp lệ thay cho EOF |
| Chỉ sai với số âm | Bỏ dấu hoặc tích lũy theo miền kiểu không phù hợp |
| Chỉ sai khi tệp lớn | Token qua ranh giới bộ đệm bị tách sai |
| Mất vài dòng cuối | Quên ghi phần còn lại của bộ đệm |
| Chạy mãi khi hết dữ liệu | Không kiểm tra EOF trong vòng bỏ khoảng trắng hoặc vòng đọc |
| Đúng cục bộ nhưng MLE | Giữ dữ liệu thô, token, số và đầu ra cùng lúc |
| Sai dòng có khoảng trắng | Dùng bộ đọc token cho bài cần giữ nguyên dòng |
| Bài tương tác bị chờ | Đọc toàn bộ đến EOF hoặc không đẩy câu hỏi trước khi đọc phản hồi |
| Thứ tự đầu ra lạ | Trộn các họ giao diện và giả định bộ đệm tự phối hợp |
| Chuyển số nhanh nhưng đáp án sai | Thu hẹp kiểu hoặc gây tràn trong phép tích lũy |

Sau mỗi thay đổi, hãy chạy lại các ca đúng định dạng nhưng khác cách bố trí khoảng trắng, thêm tệp không có xuống dòng cuối và kiểm tra đầu ra đầy đủ. Một bộ đọc viết riêng nên có giao diện nhỏ và miền áp dụng được ghi rõ để không bị dùng nhầm ở bài khác.

## 15. Một quy trình lựa chọn vừa đủ

Bạn có thể áp dụng theo mức độ tăng dần:

1. Dùng giao diện chuẩn đúng định dạng và cấu hình có đệm phù hợp.
2. Tránh lời nhắc, gỡ lỗi hoặc đẩy luồng không cần thiết trong đầu ra chấm.
3. Tránh phân tích lặp, sao chép và cấp phát dữ liệu không cần giữ.
4. Gom đầu ra theo lượng có kiểm soát nếu số kết quả lớn.
5. Chỉ chuyển sang bộ đọc hoặc ghi tùy biến khi cách đơn giản chưa đủ hoặc có bằng chứng rõ về lợi ích.
6. Kiểm thử những biên mới do bộ đệm và bộ phân tích tạo ra.
7. Đo lại toàn chương trình và kiểm tra bộ nhớ trước khi chốt bản nộp.

Giữ bản cũ làm đối chứng nếu nó đúng trên dữ liệu nhỏ. Khi bản mới cho kết quả khác, so token đã đọc hoặc dòng đã ghi tại vị trí đầu tiên khác nhau. Cách này thường giúp tách lỗi nhập xuất khỏi lỗi thuật toán.

Trong thời gian thi còn ít, một bộ đọc ngắn đã hiểu và được kiểm tra có thể đáng tin cậy hơn việc chép một mẫu phức tạp chưa biết miền áp dụng. Nhanh hơn chỉ có ích khi vẫn đọc đúng dữ liệu và xuất đúng đáp án.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Xác định điểm nghẽn.** Chương trình duyệt mọi cặp của `200000` phần tử và bị TLE. Vì sao chưa có căn cứ để ưu tiên viết bộ đọc byte? Hãy tính số cặp và nêu bước phân tích cần làm trước.

**Bài 2 — Bộ đệm C++.** Khác biệt quan trọng giữa `cout << answer << '\n'` và `cout << answer << endl` là gì? Trong bài tương tác, vì sao thay mọi thao tác đẩy bằng xuống dòng thông thường có thể làm chương trình chờ?

**Bài 3 — EOF.** Một bộ đọc trả `0` khi hết tệp, trong khi dữ liệu hợp lệ cũng có số `0`. Thiết kế này gây nhầm lẫn gì? Nêu một giao diện phân biệt trạng thái đọc với giá trị.

**Bài 4 — Ranh giới khối.** Bộ đệm còn đúng một vị trí trống nhưng token tiếp theo là `-12345`. Những trường hợp nào ở dấu và chữ số phải được xử lý? Vì sao khối hết không đồng nghĩa token kết thúc?

**Bài 5 — Bộ nhớ Python.** Chương trình đọc toàn bộ tệp, gọi `split()`, chuyển mọi token thành số, rồi giữ mọi dòng đáp án trước khi ghép. Có thể kết luận bộ nhớ phụ hằng số vì thuật toán chỉ dùng một biến tổng không? Những vùng nào có thể cùng tồn tại?

**Bài 6 — Giữ dòng.** Đề yêu cầu xử lý từng dòng văn bản và khoảng trắng là dữ liệu. Có thể thay đọc dòng bằng một bộ đọc token để tăng tốc mà không đổi bài không? Thông tin nào có thể bị mất?

**Bài 7 — Xuất theo khối.** Tại sao bộ ghi có ngưỡng phải có bước ghi phần còn lại sau vòng lặp? Nếu giới hạn theo số dòng, điều gì cần xem thêm khi mỗi dòng có thể rất dài?

**Bài 8 — Đo lường.** Bản A in trực tiếp lên cửa sổ terminal, bản B không in kết quả và chỉ đo phần tính toán. Có đủ cơ sở kết luận bộ nhập xuất của B nhanh hơn không? Cần thống nhất những gì?

### Gợi ý tự đối chiếu

1. Có `19999900000` cặp, gần hai mươi tỉ lượt. Cần kiểm tra thuật toán và tìm cách giảm lượng công việc; tối ưu đọc không làm số cặp biến mất.
2. `endl` thêm xuống dòng và đẩy luồng; `\n` chỉ biểu diễn xuống dòng. Bài tương tác có thể cần đẩy câu hỏi trước khi phía chấm gửi phản hồi, nên phải giữ các lần đẩy theo giao thức.
3. Không phân biệt token có giá trị `0` với không còn token. Có thể trả `bool` cho biết thành công và ghi số vào tham số kết quả, hoặc một giao diện tùy chọn có ý nghĩa tương tự.
4. Dấu có thể ở cuối khối, các chữ số có thể nằm ở khối sau, token cũng có thể qua nhiều khối nếu giao diện cho phép. Bộ đọc phải nạp lại dữ liệu mà giữ trạng thái phân tích token hiện tại.
5. Không. Phải tính dữ liệu đầu vào hoặc token, danh sách số nếu giữ, các chuỗi kết quả, danh sách tham chiếu và chuỗi ghép. Các vùng sống cùng lúc mới quyết định bộ nhớ đỉnh.
6. Không một cách tổng quát. Tách token có thể bỏ khoảng trắng, dòng rỗng và ranh giới dòng mà bài cần giữ. Phải chọn cách đọc giữ đúng thông tin của đặc tả.
7. Lần ghi cuối có thể chưa đạt ngưỡng nên chưa được xuất trong vòng lặp. Giới hạn số dòng không chặn byte nếu độ dài dòng không bị chặn; cần tính độ dài hoặc chia khối theo lượng văn bản.
8. Chưa đủ. Dùng cùng dữ liệu, cùng phạm vi đo và cùng cách xử lý đầu ra; kiểm tra kết quả đúng và mô tả rõ đang đo toàn chương trình hay riêng thuật toán.

Tối ưu nhập xuất hiệu quả dựa trên một định dạng đã hiểu, một điểm nghẽn có bằng chứng và một mức bộ nhớ được kiểm soát. Hãy bắt đầu bằng cách chuẩn rõ ràng, loại những chi phí không cần thiết rồi mới tăng độ phức tạp của bộ đọc, ghi khi cần. Mọi thay đổi phải giữ nguyên dữ liệu được hiểu và đáp án được xuất.