# Lựa chọn ngôn ngữ, môi trường và bộ công cụ luyện tập

Bộ công cụ luyện tập tốt phải giúp bạn thực hiện đều đặn một chu trình: đọc đề, phân tích ràng buộc, cài đặt, chạy thử, tìm lỗi và nộp lên hệ thống chấm. Giá trị của công cụ nằm ở khả năng làm chu trình đó rõ ràng và tin cậy, không phải ở số lượng tiện ích đã cài.

Khi mới học lập trình thi đấu, hãy chọn một ngôn ngữ chính đủ phù hợp với mục tiêu, thiết lập cách biên dịch hoặc chạy ổn định, rồi dùng lại quy trình đó trên nhiều bài. Bạn vẫn cần hiểu giới hạn của ngôn ngữ để biết khi nào phải thay thuật toán, đổi cách biểu diễn dữ liệu hoặc cân nhắc một ngôn ngữ khác được kỳ thi cho phép.

## 1. Bắt đầu từ yêu cầu của hệ thống chấm

Đừng chọn ngôn ngữ chỉ từ cảm giác “ngôn ngữ này nhanh” hoặc “ngôn ngữ kia dễ viết”. Trước hết, kiểm tra những thông tin sau của kỳ thi hoặc bài luyện cụ thể:

| Thông tin cần xác nhận | Vì sao cần biết |
| --- | --- |
| Ngôn ngữ và phiên bản được hỗ trợ | Mã dùng tính năng mới có thể không biên dịch hoặc không chạy được |
| Trình biên dịch hoặc trình thông dịch | Những cách triển khai khác nhau có thể có hành vi, thư viện và hiệu năng khác nhau |
| Giới hạn thời gian theo ngôn ngữ | Không nên tự giả định mọi ngôn ngữ được cùng thời gian hoặc cùng hệ số |
| Giới hạn bộ nhớ | Đối tượng, vùng nhớ phụ và môi trường chạy đều có thể ảnh hưởng mức sử dụng |
| Giao diện nộp bài | Có nơi nhận chương trình hoàn chỉnh, có nơi yêu cầu cài một hàm hoặc lớp |
| Thư viện và số lượng tệp được phép | Gói ngoài hoặc cách chia nhiều tệp có thể không được hỗ trợ |
| Quy định sử dụng tài liệu và công cụ | Cấu hình luyện tập cần được điều chỉnh khi mô phỏng kỳ thi |

Các lựa chọn hỗ trợ của nền tảng có thể thay đổi. Khi chuẩn bị tham gia một kỳ thi, lấy danh sách ngôn ngữ, phiên bản và quy định từ chính giao diện hoặc tài liệu của kỳ thi đó. Không suy ra từ một lần nộp trên nền tảng khác.

Một lỗi môi trường thường gặp là viết và chạy tốt bằng một phiên bản cục bộ, nhưng chọn nhầm phiên bản ngôn ngữ khi nộp. Vì vậy, hãy coi **tên ngôn ngữ, phiên bản và cấu hình chạy** là một phần của lời giải có thể tái tạo.

## 2. Tiêu chí chọn ngôn ngữ chính

### 2.1. Khả năng biểu đạt thuật toán

Bạn cần cài đặt được các thao tác thường gặp: đọc dữ liệu, dùng mảng, sắp xếp, tìm kiếm, quản lý hàng đợi, hàng đợi ưu tiên, tập hợp và bảng ánh xạ. Thư viện chuẩn đầy đủ giúp giảm lượng mã phải tự viết, nhưng vẫn phải hiểu độ phức tạp và điều kiện dùng của từng thao tác.

Ví dụ, một cấu trúc có tên “danh sách” chưa cho biết truy cập phần tử ở vị trí bất kỳ có tốn thời gian hằng số hay không. Chọn đúng cấu trúc dữ liệu quan trọng hơn việc thuộc tên kiểu dữ liệu.

### 2.2. Chi phí thực thi và bộ nhớ

Với cùng ý tưởng, ngôn ngữ và cách cài đặt có thể tạo ra chênh lệch đáng kể về thời gian và bộ nhớ. Tuy nhiên, một thuật toán `O(n²)` thường không được cứu chỉ bằng việc chuyển sang một ngôn ngữ có chi phí thực thi thấp hơn khi `n` tăng rất lớn.

Đánh giá theo thứ tự:

1. Thuật toán có phù hợp với ràng buộc không?
2. Kiểu dữ liệu và cấu trúc lưu trữ có làm tăng bộ nhớ quá mức không?
3. Có thao tác lặp lại không cần thiết, sao chép lớn hoặc cách đọc/ghi tốn kém không?
4. Sau các bước trên, môi trường chạy và ngôn ngữ còn tạo ra rủi ro hiệu năng nào?

Không dùng một mốc như “mỗi giây chạy được một trăm triệu phép tính” làm bảo đảm. Phép toán, thiết bị, trình biên dịch, bộ nhớ đệm và dữ liệu có thể khác nhau rất nhiều.

### 2.3. Mức độ thành thạo và chi phí sửa lỗi

Một ngôn ngữ bạn biết rõ có thể giúp hoàn thành bài nhanh hơn ngôn ngữ có hiệu năng tốt nhưng bạn thường xuyên dùng sai. Hãy đánh giá khả năng thực tế: bạn có thể tự đọc dữ liệu nhiều test, viết tìm kiếm nhị phân, dùng hàng đợi ưu tiên và xử lý số lớn mà không phải đoán cú pháp hay không?

Đồng thời, cần biết các lỗi đặc trưng: tràn số, chia nguyên, độ sâu đệ quy, sao chép đối tượng, tham chiếu dùng chung, thay đổi tập hợp khi đang duyệt và khác biệt giữa so sánh giá trị với so sánh đối tượng.

### 2.4. Sự phù hợp với mục tiêu luyện tập

Nếu mục tiêu trước mắt là học tư duy thuật toán, việc viết ngắn và chạy thử nhanh có giá trị lớn. Nếu mục tiêu là những kỳ thi có nhiều bài sát giới hạn tài nguyên, khả năng kiểm soát chi phí thực thi và bộ nhớ trở nên quan trọng hơn.

Bạn không cần học đồng thời nhiều ngôn ngữ ngay từ đầu. Chọn một ngôn ngữ chính, hoàn thiện quy trình làm bài, rồi bổ sung ngôn ngữ thứ hai khi có nhu cầu cụ thể và hệ thống chấm hỗ trợ.

## 3. Đặc điểm của một số lựa chọn thường gặp

Bảng dưới đây giúp định hướng, không thay thế việc kiểm tra giới hạn và môi trường của từng bài.

| Ngôn ngữ | Điểm thuận lợi trong luyện tập | Điều cần chủ động quản lý |
| --- | --- | --- |
| C++ | Thư viện cấu trúc dữ liệu và thuật toán phong phú; có thể kiểm soát biểu diễn dữ liệu và chi phí thực thi | Tràn số nguyên có dấu, chỉ số ngoài mảng, vòng đời dữ liệu, tham chiếu và trình lặp không còn hợp lệ |
| Python | Cú pháp gọn; thuận tiện thử ý tưởng, xử lý số nguyên lớn và tạo dữ liệu | Chi phí vòng lặp và đối tượng, bộ nhớ khi đọc toàn bộ dữ liệu, độ sâu đệ quy |
| Java | Kiểu dữ liệu rõ ràng; thư viện chuẩn có nhiều cấu trúc cần thiết | Chi phí đối tượng và đóng hộp số, thao tác đọc dữ liệu, giới hạn đệ quy và cấu hình bộ nhớ |
| Ngôn ngữ khác được hệ thống hỗ trợ | Có thể phù hợp với nền tảng kiến thức sẵn có hoặc nhóm bài riêng | Cần kiểm tra thư viện, kiểu số, trình biên dịch, môi trường chạy và quy ước nộp bài |

### 3.1. Khi dùng C++

Hãy tập trung vào một tập con ổn định của ngôn ngữ trước: kiểu số nguyên, `vector`, `string`, `pair`, `sort`, `lower_bound`, `queue`, `priority_queue`, `set`, `map` và các cấu trúc băm khi phù hợp.

Không phải mọi số nguyên đều vừa kiểu `int`. Nếu mỗi phần tử có trị tuyệt đối không quá `10^9` và có đến `200000` phần tử, tổng có thể đạt trị tuyệt đối `2 × 10^14`; cần kiểu số đủ rộng. Cũng phải kiểm tra kiểu dùng cho phép nhân trung gian, không chỉ kiểu nhận kết quả.

Ưu tiên các header chuẩn cần thiết khi muốn mã dễ chuyển môi trường. Những header hoặc phần mở rộng riêng của một họ trình biên dịch chỉ nên dùng khi biết hệ thống chấm hỗ trợ. Tương tự, không mặc định mọi môi trường đều nhận cùng mức chuẩn C++.

### 3.2. Khi dùng Python

Python thuận tiện cho cả lời giải và công cụ hỗ trợ. Các mô-đun chuẩn như `collections`, `heapq`, `bisect`, `math` có nhiều chức năng hữu ích. Số nguyên có độ lớn tùy ý trong giới hạn tài nguyên giúp tránh một số lỗi tràn số của kiểu có độ rộng cố định, nhưng phép toán với số rất lớn vẫn có chi phí.

Một số thói quen cần luyện:

- Dùng đúng cấu trúc cho thao tác cần làm; lấy phần tử đầu khỏi `list` nhiều lần có thể gây dịch chuyển dữ liệu, trong khi hàng đợi hai đầu thích hợp hơn cho nhiều tình huống hàng đợi.
- Tránh tạo quá nhiều danh sách hoặc chuỗi trung gian trên dữ liệu lớn.
- Cân nhắc bộ nhớ trước khi đọc toàn bộ đầu vào và tách thành nhiều đối tượng.
- Với đồ thị hoặc cây rất sâu, xem xét cách duyệt dùng ngăn xếp tường minh thay vì chỉ tăng giới hạn đệ quy.

Tăng giới hạn đệ quy không bảo đảm đủ ngăn xếp và không sửa một thuật toán đệ quy sai điều kiện dừng.

### 3.3. Khi dùng Java

Cần làm chủ kiểu `int`, `long`, mảng kiểu nguyên thủy và các cấu trúc trong thư viện chuẩn. Khi lưu lượng lớn số nguyên, mảng nguyên thủy và tập hợp chứa đối tượng số có thể có mức sử dụng bộ nhớ khác nhau đáng kể.

Với đầu vào lớn, lựa chọn cách đọc có đệm và phân tích dữ liệu phù hợp là điều cần kiểm tra bằng đo đạc. Không cần viết bộ đọc phức tạp cho mọi bài nhỏ, nhưng nên có một cách đọc đã hiểu và đã kiểm thử để dùng khi cần.

Tên lớp, điểm vào và cách đặt tệp phải theo yêu cầu của hệ thống chấm. Không nên mặc định mọi nơi đều yêu cầu cùng tên lớp. Phép toán bằng `long` cũng có giới hạn; nếu tích hoặc tổng có thể vượt phạm vi, cần phân tích lại hoặc dùng kiểu lớn hơn theo yêu cầu bài.

## 4. Phân biệt các thành phần của môi trường

Một trình soạn thảo chỉ là một phần của bộ công cụ. Khi có lỗi, hãy biết thành phần nào đang làm việc.

| Thành phần | Nhiệm vụ |
| --- | --- |
| Trình soạn thảo hoặc IDE | Viết mã, điều hướng, hiển thị lỗi và gọi công cụ khác |
| Trình biên dịch | Chuyển mã nguồn sang chương trình hoặc dạng trung gian được thực thi |
| Trình thông dịch hoặc môi trường chạy | Thực thi chương trình theo cách triển khai của ngôn ngữ |
| Terminal và shell | Nhận lệnh, truyền tham số, quản lý thư mục và luồng dữ liệu |
| Trình gỡ lỗi | Dừng chương trình, xem biến, ngăn xếp lời gọi và đường đi thực thi |
| Công cụ kiểm tra cục bộ | Chạy nhiều bộ dữ liệu, so sánh đầu ra, ghi lại ca thất bại |
| Hệ thống chấm | Biên dịch hoặc chạy bài trong môi trường và dữ liệu của kỳ thi |

IDE có thể chạy chương trình thành công bằng cấu hình đã lưu, trong khi lệnh terminal thất bại do gọi sai đường dẫn. Ngược lại, một chương trình chạy đúng trong terminal có thể bị IDE chạy nhầm tệp cũ. Việc hiểu chuỗi công cụ giúp bạn sửa đúng vị trí.

## 5. Thiết lập một môi trường tối thiểu có thể tái tạo

### 5.1. Kiểm tra đúng chương trình thực thi

Sau khi cài công cụ từ nguồn phù hợp, kiểm tra phiên bản bằng lệnh tương ứng. Ví dụ dưới đây chỉ minh họa các tên lệnh thông dụng; tên thực tế có thể khác theo cách cài và hệ điều hành.

```text
g++ --version
python --version
javac -version
java -version
```

Không cần cài tất cả nếu chỉ dùng một ngôn ngữ. Với Java, kiểm tra cả trình biên dịch và môi trường chạy. Với Python, xác nhận lệnh đang gọi đúng trình thông dịch bạn định dùng. Khi một máy có nhiều phiên bản, tên lệnh ngắn có thể trỏ đến phiên bản khác với cấu hình của trình soạn thảo.

### 5.2. Tổ chức thư mục bài luyện

Một cấu trúc nhỏ giúp tránh chạy hoặc nộp nhầm tệp:

```text
practice/
  contest-a/
    problem-a/
      main.cpp
      input.txt
      expected.txt
      notes.md
    problem-b/
      solution.py
      input.txt
      expected.txt
```

Đây là cấu trúc gợi ý. Điều quan trọng là nhận ra ngay mã nguồn chính, dữ liệu kiểm thử và ghi chú của bài nào. Các tệp chạy sinh ra từ biên dịch không nên bị nhầm với mã cần nộp.

Trong `notes.md`, có thể ghi ý tưởng, độ phức tạp, ca lỗi đã tìm được và nguyên nhân sửa. Không cần lưu toàn bộ đầu ra dài khi một ca nhỏ đã đủ tái hiện lỗi.

### 5.3. Biên dịch và chạy ngoài IDE ít nhất một lần

Ví dụ với một trình biên dịch GCC hỗ trợ C++17:

```text
g++ -std=c++17 -O2 -Wall -Wextra -Wshadow main.cpp -o main
```

Lệnh này chọn chuẩn ngôn ngữ, mức tối ưu và một số cảnh báo. Đây là một cấu hình minh họa, không phải cấu hình bắt buộc của mọi hệ thống chấm. Nếu phiên bản hoặc họ trình biên dịch khác, tên cờ có thể khác.

Trên hệ thống kiểu Unix, tệp chạy trong thư mục hiện tại thường được gọi bằng `./main`. Trên Windows, nếu tệp được tạo là `main.exe`, PowerShell thường chạy bằng `.\main.exe`. Bạn có thể nhập dữ liệu mẫu trực tiếp vào terminal; kết thúc dữ liệu theo cách phù hợp với shell nếu chương trình đọc đến hết đầu vào.

Với Python, ví dụ cách chạy là:

```text
python solution.py
```

Với một chương trình Java có lớp điểm vào tên `Main` và tệp tương ứng:

```text
javac Main.java
java Main
```

Khi biên dịch thất bại, không chạy tệp thực thi còn sót lại từ lần biên dịch trước rồi tưởng rằng mã mới đã được kiểm tra. Các lệnh tự động nên chỉ chạy chương trình sau khi xác nhận bước biên dịch thành công.

### 5.4. Hiểu khác biệt giữa các shell

Dấu chuyển hướng, cách trích dẫn đường dẫn, cách gọi tệp và mã hóa dữ liệu có thể khác nhau giữa Bash, Command Prompt và PowerShell. Không sao chép một lệnh có cú pháp shell đặc thù rồi quy lỗi cho chương trình khi shell không xử lý được.

Nếu dùng đường dẫn chứa khoảng trắng, cần trích dẫn đúng theo shell. Nếu muốn chạy hàng loạt test trên nhiều hệ điều hành, một chương trình điều phối nhỏ dùng API quản lý tiến trình thường dễ kiểm soát dữ liệu đầu vào hơn một chuỗi lệnh shell dài.

## 6. Một bài nhỏ để xác nhận chu trình chạy

Xét bài minh họa: đọc số nguyên `n`, tiếp theo là `n` số nguyên; in tổng của chúng. Giả sử `0 ≤ n ≤ 200000` và mỗi số có trị tuyệt đối không quá `10^9`. Đầu vào luôn hợp lệ theo đặc tả.

```text
Đầu vào:
5
1 -2 3 4 5

Đầu ra:
11
```

### C++17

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

    std::int64_t total = 0;
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        total += value;
    }

    std::cout << total << '\n';
    return 0;
}
```

Chương trình dùng kiểu 64 bit cho tổng và đọc từng giá trị nên không cần lưu cả dãy. Độ phức tạp thời gian là `O(n)`, bộ nhớ phụ `O(1)` nếu không tính bộ đệm của thư viện vào/ra.

### Python 3

```python
import sys


def main():
    tokens = sys.stdin.buffer.read().split()
    if not tokens:
        return

    n = int(tokens[0])
    total = 0
    for i in range(1, n + 1):
        total += int(tokens[i])
    print(total)


if __name__ == "__main__":
    main()
```

Bản này chấp nhận các số được phân cách bằng khoảng trắng trên nhiều dòng, nhưng đọc toàn bộ dữ liệu và tạo danh sách token. Vì vậy, bộ nhớ phụ tăng theo kích thước đầu vào. Nếu dữ liệu quá lớn so với giới hạn, cần cân nhắc cách đọc theo dòng hoặc theo khối phù hợp thay vì coi cách đọc toàn bộ là mặc định cho mọi bài.

Bài nhỏ này nên được dùng để xác nhận:

- Công cụ chạy đúng tệp và đúng phiên bản.
- Đầu vào đi vào luồng mà chương trình đang đọc.
- Đầu ra chỉ chứa đáp án, không có lời nhắc như “hãy nhập n”.
- Ca `n = 0` cho kết quả `0` theo đặc tả đã cho.
- Tổng lớn vượt phạm vi số nguyên 32 bit vẫn được xử lý đúng.

Nó kiểm tra sự sẵn sàng của quy trình, chưa đại diện cho hiệu năng của những bài có thuật toán phức tạp.

## 7. Bộ công cụ kiểm thử cục bộ

### 7.1. Dữ liệu mẫu, dữ liệu biên và ca đối chiếu

Ít nhất nên có ba nhóm dữ liệu:

1. **Dữ liệu mẫu:** xác nhận hiểu đúng định dạng và chạy được chương trình.
2. **Dữ liệu biên tự tạo:** kích thước nhỏ nhất, giá trị cực trị, phần tử trùng nhau, cấu trúc rỗng nếu được phép và trường hợp đặc biệt của thuật toán.
3. **Dữ liệu đối chiếu:** dữ liệu nhỏ mà bạn có thể tính tay hoặc dùng lời giải chậm, đơn giản để xác nhận kết quả.

Với bài tính tổng, ví dụ mẫu không phát hiện hết lỗi tràn số. Với bài đồ thị, một đồ thị liên thông nhỏ không kiểm tra được xử lý thành phần rời rạc. Bộ kiểm thử phải xuất phát từ giả thuyết lỗi của bài cụ thể.

### 7.2. Trình chạy nhiều test

Một công cụ chạy test cần biết lệnh thực thi, dữ liệu đầu vào, đầu ra mong đợi, mã thoát và giới hạn chờ. Dưới đây là ví dụ Python dùng để chạy một lời giải Python khác trong cùng thư mục:

```python
import subprocess
import sys

command = [sys.executable, "solution.py"]
cases = [
    ("0\n", "0"),
    ("5\n1 -2 3 4 5\n", "11"),
    ("3\n1000000000 1000000000 1000000000\n", "3000000000"),
]

for index, (input_data, expected) in enumerate(cases, start=1):
    try:
        result = subprocess.run(
            command,
            input=input_data,
            text=True,
            capture_output=True,
            timeout=2,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"Test {index}: timeout")
        continue

    if result.returncode != 0:
        print(f"Test {index}: runtime error")
        print(result.stderr)
    elif result.stdout.split() != expected.split():
        print(f"Test {index}: wrong answer")
        print("Expected:", repr(expected))
        print("Received:", repr(result.stdout))
    else:
        print(f"Test {index}: passed")
```

Ví dụ dùng đúng trình thông dịch đang chạy công cụ và không cần ghép chuỗi lệnh qua shell. Các tệp phải ở vị trí phù hợp với thư mục làm việc của tiến trình. Nếu dùng để chạy chương trình đã biên dịch, thay danh sách `command` bằng đường dẫn thực thi và các tham số tương ứng.

Cách so sánh bằng `split()` chỉ phù hợp với những bài coi khoảng trắng là dấu phân cách không mang ý nghĩa. Nó không dùng chung cho bài yêu cầu giữ khoảng trắng, bài số thực cần sai số, bài có nhiều đáp án hợp lệ hoặc bài tương tác. Thời gian chờ `2` giây trong công cụ này cũng chỉ là lựa chọn minh họa cục bộ, không tái tạo chính xác giới hạn của hệ thống chấm.

### 7.3. Sinh dữ liệu và kiểm thử đối chiếu

Với thuật toán mới, có thể viết một lời giải chậm cho kích thước nhỏ rồi so sánh với lời giải tối ưu trên nhiều dữ liệu tự sinh. Khi tìm được ca khác nhau, lưu chính đầu vào đó và thu nhỏ nó để dễ phân tích.

Nếu dùng ngẫu nhiên, lưu hạt giống hoặc lưu nguyên ca lỗi để tái hiện. Cũng cần bảo đảm bộ sinh tạo dữ liệu hợp lệ: chẳng hạn, nếu đề yêu cầu cây thì không được vô tình sinh đồ thị có chu trình rồi kết luận lời giải sai.

Kiểm thử đối chiếu có thể tìm lỗi rất hiệu quả nhưng không thay thế lập luận về tính đúng. Cả hai lời giải cũng có thể cùng hiểu sai đề.

## 8. Công cụ tìm lỗi và đo tài nguyên

### 8.1. Cảnh báo của trình biên dịch

Cảnh báo có thể phát hiện biến chưa dùng, chuyển kiểu đáng ngờ, so sánh không mong muốn hoặc lỗi che khuất tên biến. Nên đọc và xử lý những cảnh báo bạn tạo ra thay vì tắt chúng chỉ để màn hình sạch hơn.

Không có cảnh báo không có nghĩa chương trình đúng. Một thuật toán sai vẫn có thể biên dịch hoàn toàn bình thường.

### 8.2. Trình gỡ lỗi và thông tin chẩn đoán

Trình gỡ lỗi hữu ích khi cần xem trạng thái tại một vị trí: chỉ số hiện tại, nội dung hàng đợi, giá trị quy hoạch động hoặc ngăn xếp đệ quy. Với lỗi logic có ca tái hiện nhỏ, một điểm dừng đúng chỗ có thể hiệu quả hơn việc in hàng nghìn dòng.

Nếu dùng lệnh in để tìm lỗi, tách thông tin chẩn đoán khỏi đầu ra đáp án khi môi trường hỗ trợ. Trước khi nộp, kiểm tra lại quy định của hệ thống và loại bỏ thông tin không cần thiết, đặc biệt với bài tương tác.

### 8.3. Công cụ phát hiện lỗi bộ nhớ và hành vi không xác định

Một số công cụ biên dịch hỗ trợ cơ chế kiểm tra bổ sung. Ví dụ, trong một môi trường GCC hoặc Clang có hỗ trợ các tùy chọn tương ứng, có thể tạo bản kiểm tra C++ theo cách sau:

```text
g++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer main.cpp -o main_debug
```

Khả năng sử dụng phụ thuộc bản phân phối trình biên dịch và thư viện đi kèm. Bản kiểm tra có thể chạy chậm và dùng nhiều bộ nhớ hơn; không dùng số đo từ bản này để kết luận lời giải sẽ đạt giới hạn thi. Những công cụ này cũng không tìm được mọi lỗi và không chứng minh thuật toán đúng.

Tách rõ bản dùng tìm lỗi và bản dùng đánh giá hiệu năng. Khi báo lỗi, hãy đọc vị trí trong mã của mình và tìm nguyên nhân tạo ra trạng thái sai, thay vì chỉ sửa dòng nơi chương trình cuối cùng bị dừng.

### 8.4. Đo thời gian và bộ nhớ

Đo trên dữ liệu đủ lớn và cấu trúc có khả năng gây chậm cho thuật toán. Giữ nhất quán phiên bản, cấu hình biên dịch và dữ liệu khi so hai cách cài đặt.

Một phép đo cục bộ chỉ là bằng chứng trên máy và cấu hình đó. Máy chấm có thể khác, nên hãy để khoảng dự phòng hợp lý và ưu tiên giải thích bằng độ phức tạp. Số đo tốt trên dữ liệu ngẫu nhiên không bác bỏ một trường hợp xấu có độ phức tạp cao hơn.

Khi đo bộ nhớ, nhớ tính các bản sao, vùng lưu truy vấn, cấu trúc phụ, đối tượng và độ sâu lời gọi. Dung lượng tệp mã nguồn gần như không nói lên bộ nhớ của chương trình lúc chạy.

## 9. Mẫu mã nguồn và thư viện cá nhân

Một mẫu mã nguồn ngắn có thể chứa cấu hình vào/ra, các kiểu dữ liệu quen thuộc và khung hàm giải. Mục tiêu là giảm thao tác lặp lại, không che giấu điều bạn chưa hiểu.

Chỉ đưa một đoạn mã vào thư viện khi bạn biết:

- Nó giải quyết việc gì và yêu cầu điều kiện đầu vào nào.
- Độ phức tạp thời gian và bộ nhớ là gì.
- Quy ước chỉ số, đoạn đóng hay nửa mở, giá trị không tồn tại và kiểu số được dùng.
- Các ca kiểm thử quan trọng nào đã được kiểm tra.

Một mẫu quá lớn dễ tạo xung đột tên, kéo theo giả định sai hoặc làm bạn quên cập nhật trạng thái giữa các test. Đặc biệt, macro hoặc viết tắt thay đổi ý nghĩa kiểu dữ liệu có thể làm mã khó đọc và khó kiểm soát.

Trong luyện tập, hãy tự giải thích lại những thành phần dùng thường xuyên. Khi thi mô phỏng, sử dụng tài liệu và thư viện theo đúng thể lệ bạn đang mô phỏng. Công cụ hỗ trợ viết mã hoặc tạo lời giải cũng cần được dùng phù hợp với mục tiêu buổi luyện: nếu đang đánh giá khả năng tự giải, phần hỗ trợ đó sẽ làm thay đổi ý nghĩa kết quả.

## 10. Các lỗi môi trường thường bị nhầm thành lỗi thuật toán

| Hiện tượng | Khả năng cần kiểm tra |
| --- | --- |
| Sửa mã nhưng kết quả không đổi | Chạy nhầm tệp, chưa lưu, biên dịch lỗi nhưng chạy tệp cũ |
| Chạy được trong IDE nhưng không chạy được ở terminal | Khác thư mục làm việc, đường dẫn, phiên bản hoặc tham số |
| Cục bộ đúng nhưng hệ thống báo lỗi biên dịch | Chọn sai phiên bản, dùng phần mở rộng hoặc thư viện không có |
| Hệ thống chờ lâu dù dữ liệu rất nhỏ | Chương trình chờ thêm đầu vào, đọc sai số test, giao thức tương tác bị kẹt |
| Kết quả có thêm dòng không mong muốn | Lời nhắc nhập dữ liệu hoặc thông tin gỡ lỗi lẫn vào đầu ra |
| Chỉ sai khi chạy nhiều test | Trạng thái toàn cục chưa được đặt lại, dữ liệu cũ còn sót |
| Chỉ sai trên máy khác | Hành vi không xác định, phụ thuộc kiểu số, phiên bản hoặc giả định môi trường |
| Chạy ổn trên ví dụ nhưng hết bộ nhớ ở test lớn | Đọc toàn bộ dữ liệu, sao chép cấu trúc hoặc tạo quá nhiều đối tượng |

Mỗi lần sửa, cố gắng giữ một ca tái hiện cụ thể. Khi chưa biết vấn đề nằm ở môi trường hay thuật toán, hãy thu nhỏ xuống một chương trình hoặc một dữ liệu đơn giản để tách hai khả năng.

## 11. Xây dựng một buổi luyện tập có thể lặp lại

Một buổi luyện không cần nhiều công cụ mới. Bạn có thể dùng quy trình sau:

1. Chọn bài phù hợp và ghi rõ thời lượng dự kiến.
2. Đọc định dạng vào/ra, ràng buộc và kiểu nộp bài.
3. Viết ý tưởng, độ phức tạp và những trường hợp dễ sai trước khi cài đặt.
4. Biên dịch hoặc kiểm tra chạy; xác nhận không dùng tệp thực thi cũ.
5. Chạy mẫu, dữ liệu biên và kiểm thử đối chiếu khi hữu ích.
6. Nộp đúng tệp, đúng ngôn ngữ và phiên bản.
7. Đọc phản hồi; ghi nguyên nhân lỗi và bổ sung ca tái hiện.
8. Sau buổi luyện, giữ lại lời giải đã hiểu và một ghi chú ngắn về điều cần cải thiện.

Không nhất thiết phải tự động hóa toàn bộ từ ngày đầu. Khi thao tác nào lặp lại và dễ gây nhầm, hãy tự động hóa thao tác đó sau khi đã hiểu cách chạy thủ công.

## 12. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Chọn ngôn ngữ theo hoàn cảnh.** Bạn đã biết Python và mới học C++. Một bài có `n ≤ 2000`, nhưng bạn đang định viết hai vòng lặp lồng nhau; một bài khác có `n ≤ 200000` với cùng ý tưởng. Vì sao không thể chỉ chọn C++ để kết luận cả hai đều đạt thời gian?

**Bài 2 — Phạm vi số.** Với `n ≤ 200000` và `|a[i]| ≤ 10^9`, trị tuyệt đối của tổng có thể đạt bao nhiêu? Một kiểu số nguyên có dấu 32 bit có đủ không?

**Bài 3 — Lỗi chạy tệp cũ.** Bạn sửa `main.cpp`, biên dịch báo lỗi, sau đó chạy `main` và thấy đầu ra cũ vẫn đúng. Bạn đã kiểm tra được phiên bản mã nào? Cần thay đổi quy trình thế nào?

**Bài 4 — Bộ nhớ của cách đọc.** Hai chương trình Python cùng tính tổng: một chương trình đọc toàn bộ đầu vào rồi `split()`, chương trình kia xử lý từng dòng và không lưu lại các giá trị đã dùng. Vì sao không thể khẳng định cả hai đều có bộ nhớ phụ `O(1)` theo kích thước đầu vào?

**Bài 5 — Giới hạn của so sánh đầu ra.** Công cụ kiểm thử dùng `stdout.split()` có phù hợp để kiểm tra bản vẽ bằng ký tự hoặc đáp án số thực có sai số cho phép không? Cần thay đổi gì?

**Bài 6 — Hoàn thành môi trường tối thiểu.** Chọn một ngôn ngữ được nền tảng luyện của bạn hỗ trợ. Tự viết bài tính tổng ở mục 6, chạy bằng terminal, kiểm tra ba ca dữ liệu và ghi lại phiên bản công cụ. Mục tiêu là tự mô tả được toàn bộ đường đi từ mã nguồn đến kết quả.

### Gợi ý tự đối chiếu

1. Hai vòng lặp có thể tạo số thao tác tăng bậc hai. Với `n = 200000`, riêng số cặp đã rất lớn; đổi ngôn ngữ không thay đổi bậc tăng trưởng. Cần phân tích số thao tác thực tế, giới hạn thời gian và tìm thuật toán tốt hơn khi cần.
2. Trị tuyệt đối lớn nhất là `200000 × 10^9 = 2 × 10^14`. Số nguyên có dấu 32 bit không đủ; kiểu 64 bit có dấu đủ cho tổng trong ràng buộc này.
3. Bạn có thể đã chạy tệp thực thi được tạo từ mã cũ, chưa kiểm tra bản vừa sửa. Chỉ chạy sau khi biên dịch thành công và xác nhận đúng đường dẫn tệp chạy.
4. Cách đọc toàn bộ lưu dữ liệu và danh sách token có kích thước tăng theo đầu vào. Cách theo dòng vẫn cần bộ nhớ cho dòng hiện tại và các token của nó; nếu một dòng rất dài, mức bộ nhớ cũng tăng theo độ dài dòng. Cần nêu rõ cách dữ liệu được bố trí và cấu trúc được lưu, không chỉ đếm biến tổng.
5. Không phù hợp một cách tổng quát. Bản vẽ có thể cần giữ nguyên khoảng trắng và xuống dòng; số thực cần bộ so sánh theo tiêu chí sai số của đề. Bài có nhiều đáp án hợp lệ cần kiểm tra tính hợp lệ thay vì đối chiếu một chuỗi duy nhất.
6. Bạn nên xác nhận được tên lệnh, phiên bản, thư mục làm việc, tệp đang chạy, cách cung cấp đầu vào và nơi đọc kết quả. Nếu một bước chỉ hoạt động khi bấm nút trong IDE mà chưa giải thích được, hãy kiểm tra cấu hình của nút đó.

Một bộ công cụ vừa đủ và được hiểu rõ sẽ giúp bạn dành phần lớn thời gian cho việc quan trọng của lập trình thi đấu: tìm thuật toán phù hợp ràng buộc, cài đặt chính xác và dùng kiểm thử để phát hiện những giả định sai trong lời giải.