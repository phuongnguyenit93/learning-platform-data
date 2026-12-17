# Chuẩn bị chế độ chạy cục bộ và chế độ nộp bài

Một lời giải có thể chạy đúng trên máy của bạn nhưng thất bại khi nộp vì vẫn đọc từ tệp riêng, in thông tin gỡ lỗi vào đáp án, gọi một phiên bản mã cũ hoặc dùng cấu hình không có trên hệ thống chấm. Những lỗi này không làm thay đổi ý tưởng thuật toán, nhưng vẫn ngăn chương trình thực hiện đúng giao diện mà đề yêu cầu.

Mục tiêu là xây dựng một quy trình có thể tái tạo: cùng phần giải thuật nhận đúng dữ liệu, tạo đúng đáp án ở cả lúc kiểm tra lẫn lúc nộp. Chế độ cục bộ giúp quan sát và tìm lỗi; chế độ nộp tuân thủ giao diện của bài. Hai chế độ cần khác ở các công cụ hỗ trợ, còn ý nghĩa của trạng thái và các bước tính đáp án phải nhất quán.

Bài học tập trung vào bài vào/ra thông thường, với các ví dụ C++17 và một trình chạy kiểm thử nhỏ bằng Python. Bài tương tác, bài chỉ cài hàm và bài đọc ghi tệp được nêu riêng ở những điểm có yêu cầu khác.

## 1. Hiểu giao diện nộp trước khi cấu hình môi trường

Không phải mọi bài đều chạy bằng một chương trình đọc từ đầu vào chuẩn rồi in ra đầu ra chuẩn. Trước hết, xác nhận những thông tin sau:

| Loại bài | Giao diện cần tuân thủ |
| --- | --- |
| Chương trình vào/ra thông thường | Đọc `stdin`, in kết quả ra `stdout` theo đặc tả |
| Bài yêu cầu tệp cố định | Dùng đúng tên tệp và cách mở mà đề quy định |
| Bài chỉ cài hàm hoặc lớp | Giữ đúng tên, kiểu tham số và giá trị trả; có thể không tự viết `main` |
| Bài tương tác | Trao đổi theo từng lượt, đẩy dữ liệu và dừng đúng giao thức |
| Bài chỉ nộp kết quả | Chuẩn bị đúng tệp đáp án thay vì nộp mã nguồn |

Trong bài thông thường, tên tệp như `input.txt` chỉ là công cụ cục bộ nếu đề không yêu cầu nó. Hệ thống chấm không có nghĩa vụ tạo cùng tệp và thư mục như máy của bạn.

Ngoài giao diện dữ liệu, kiểm tra ngôn ngữ, phiên bản, trình biên dịch hoặc môi trường chạy, số tệp được phép và thư viện được hỗ trợ. Một cấu hình dùng được trong trình soạn thảo chưa phải bằng chứng nó trùng môi trường nộp.

## 2. Xác định rõ hai chế độ

### Chế độ chạy cục bộ

Chế độ này có thể hỗ trợ:

- Đọc dữ liệu từ tệp kiểm thử đã chuẩn bị.
- Chạy nhiều ca và so kết quả tự động.
- In trạng thái trung gian vào luồng chẩn đoán.
- Bật cảnh báo, kiểm tra biên hoặc công cụ tìm lỗi.
- Dừng bằng trình gỡ lỗi và xem biến.
- Đo thời gian hoặc bộ nhớ trong một cấu hình riêng.

### Chế độ nộp bài

Chế độ này cần:

- Nhận đúng đầu vào theo giao diện được chấm.
- Chỉ tạo nội dung đầu ra theo đề.
- Không phụ thuộc tệp, đường dẫn, gói hoặc thiết lập riêng chưa được hệ thống cung cấp.
- Chạy bằng phiên bản ngôn ngữ đã chọn khi nộp.
- Giữ đầy đủ thuật toán, khởi tạo và kiểm tra điều kiện cần để đáp án đúng.

Điểm cuối rất quan trọng: không đặt công việc thiết yếu trong mã chỉ bật lúc gỡ lỗi. Nếu một phép cập nhật trạng thái bị loại khỏi bản nộp, hai chế độ không còn thực hiện cùng thuật toán.

Một nguyên tắc tổ chức hữu ích là: **thay nơi cung cấp dữ liệu và cách quan sát, giữ chung phần giải bài**.

## 3. Cách đơn giản nhất: để nguồn dữ liệu bên ngoài mã

Nếu bài nộp đọc từ đầu vào chuẩn, có thể giữ mã luôn đọc `stdin`, rồi dùng công cụ chạy để đưa nội dung tệp cục bộ vào đó. Khi ấy mã không cần biết nó đang chạy trên máy bạn hay hệ thống chấm.

Ví dụ trong một shell hỗ trợ chuyển hướng theo cú pháp này:

```text
./main < input.txt > actual.txt
```

Dữ liệu từ `input.txt` đi vào đầu vào chuẩn; đáp án được ghi vào `actual.txt`. Cú pháp gọi tệp thực thi và chuyển hướng khác nhau giữa Bash, Command Prompt, PowerShell và các công cụ khác. Không coi một lệnh của shell này là cú pháp chung cho mọi hệ điều hành.

Một lựa chọn dễ kiểm soát hơn khi cần chạy trên nhiều môi trường là dùng API tạo tiến trình: đọc tệp như byte, truyền vào đầu vào chuẩn và nhận riêng đầu ra, lỗi chuẩn, mã thoát. Phần sau của bài có một ví dụ Python theo hướng này.

Ưu điểm của cách giữ nguồn bên ngoài mã:

- Bản cục bộ dùng cùng đường đọc với bản nộp.
- Không cần nhớ xóa lệnh mở tệp trước khi nộp.
- Có thể dùng nhiều ca kiểm thử mà không sửa nguồn.
- Dễ lưu chính xác đầu vào gây lỗi.

Nếu nhu cầu chỉ là chạy vài tệp dữ liệu, đây thường đã là cách đủ dùng. Không bắt buộc phải có macro hoặc nhánh riêng trong mã nguồn.

## 4. Khi cần chế độ cục bộ trong mã: dùng cờ do bạn chủ động đặt

Trong C++, có thể dùng một macro như `LOCAL` để chỉ bật công cụ hỗ trợ khi biên dịch cục bộ:

```text
g++ -std=c++17 -O1 -g -Wall -Wextra -DLOCAL main.cpp -o main_local
```

Bản chuẩn bị nộp không định nghĩa macro đó:

```text
g++ -std=c++17 -O2 -Wall -Wextra main.cpp -o main_submit
```

Đây là các lệnh minh họa cho môi trường có trình biên dịch và tùy chọn phù hợp, không phải cấu hình của mọi kỳ thi. Tên tệp thực thi có thể khác theo hệ điều hành.

Không tự giả định hệ thống chấm luôn định nghĩa một macro có tên quen thuộc như `ONLINE_JUDGE`. Chỉ dựa vào macro môi trường khi tài liệu của hệ thống thật sự bảo đảm nó. Một cờ do bạn đặt khi chạy cục bộ giúp ý nghĩa bật, tắt rõ hơn.

Tên `LOCAL` cũng chỉ là quy ước. Điều quan trọng là biết cấu hình nào định nghĩa nó và kiểm tra bản không có cờ trước khi nộp.

### Hạn chế phạm vi mã có điều kiện

Nên dùng cờ cho:

```text
Mở tệp thử cục bộ.
In chẩn đoán.
Kiểm tra bổ sung tốn thời gian.
Đo hoặc ghi thông tin phục vụ phát triển.
```

Không nên dùng cờ để chọn hai công thức tính đáp án khác nhau mà chưa có lý do và kiểm tra rõ. Càng nhiều nhánh giữa hai chế độ, càng khó biết một lần chạy cục bộ đã kiểm tra đúng phần nào của bản nộp.

## 5. Ví dụ C++ dùng chung hàm giải

### 5.1. Bài minh họa

Đầu vào có `t` bộ dữ liệu. Mỗi bộ gồm `n`, sau đó là `n` số nguyên. In tổng từng bộ trên một dòng.

Giả sử:

```text
1 ≤ t ≤ 10000
0 ≤ n ≤ 200000
Tổng n qua các bộ không vượt 200000
|a[i]| ≤ 10^9
```

Một đầu vào:

```text
3
4
1 -2 3 4
0
2
1000000000 1000000000
```

Đầu ra:

```text
6
0
2000000000
```

### 5.2. Cài đặt

Hàm `solve` nhận luồng vào và luồng ra, nên không cần biết nguồn dữ liệu là tệp cục bộ hay đầu vào chuẩn.

```cpp
#include <cstdint>
#include <fstream>
#include <iostream>

bool solve(std::istream& input, std::ostream& output) {
    int tests;
    if (!(input >> tests)) {
        return false;
    }

    for (int test = 0; test < tests; ++test) {
        int n;
        if (!(input >> n)) {
            return false;
        }

        std::int64_t total = 0;
        for (int i = 0; i < n; ++i) {
            std::int64_t value;
            if (!(input >> value)) {
                return false;
            }
            total += value;
        }

        output << total << '\n';

#ifdef LOCAL
        std::cerr << "Test " << test + 1
                  << ": n=" << n << ", total=" << total << '\n';
#endif
    }

    return true;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

#ifdef LOCAL
    std::ifstream local_input("input.txt");
    if (!local_input) {
        std::cerr << "Cannot open input.txt\n";
        return 1;
    }
    bool ok = solve(local_input, std::cout);
#else
    bool ok = solve(std::cin, std::cout);
#endif

    return ok ? 0 : 1;
}
```

### 5.3. Vì sao cách tổ chức này có thể kiểm tra được?

- Phần đọc các bộ, cộng số và in đáp án nằm trong cùng một hàm.
- Cờ chỉ thay đối tượng luồng vào và bật chẩn đoán.
- Tệp `local_input` còn sống suốt lời gọi `solve`, nên hàm không dùng tham chiếu tới một luồng đã bị hủy.
- Nếu không mở được tệp cục bộ, chương trình dừng với mã khác `0` thay vì chạy tiếp với dữ liệu chưa đọc được.
- Bản không có `LOCAL` luôn dùng `std::cin`, phù hợp bài thông thường đã mô tả.

Các kiểm tra đọc trong hàm giúp phát hiện tệp thử bị thiếu dữ liệu. Chúng không tạo một bộ xác thực toàn bộ định dạng, miền số và ràng buộc. Thuật toán vẫn dựa vào đầu vào hợp lệ như đề đã bảo đảm.

Tổng một bộ có trị tuyệt đối không vượt `2 × 10^14`, nên số nguyên 64 bit có dấu đủ. Tổng thời gian là `O(t + tổng n)`, bộ nhớ phụ `O(1)` ngoài bộ đệm. Biến `total` được khởi tạo trong từng bộ để không cộng lẫn dữ liệu.

### 5.4. Nhược điểm cần nhớ của nhánh mở tệp

Đường dẫn tương đối `input.txt` được hiểu theo **thư mục làm việc của tiến trình**, không nhất thiết theo thư mục chứa mã nguồn hay tệp thực thi. IDE có thể đặt thư mục làm việc khác terminal.

Nếu liên tục gặp lỗi tìm tệp, kiểm tra cấu hình chạy trước khi sửa thuật toán. Không nên chữa bằng cách nhúng một đường dẫn tuyệt đối riêng trên máy vào bản nộp.

Với bài nhỏ, cách truyền đầu vào từ công cụ chạy bên ngoài mã ở mục 3 còn giảm được bước chọn nhánh này. Hãy dùng mức cấu hình phù hợp nhu cầu.

## 6. Đầu ra đáp án và thông tin chẩn đoán

### 6.1. Không in lời nhắc trong bài chấm dữ liệu

Các dòng như:

```text
Enter n:
The answer is 42
Elapsed time: 0.003 seconds
```

không thuộc đầu ra nếu đề chỉ yêu cầu một số `42`. Một chương trình thân thiện khi chạy tay có thể không đáp ứng giao diện chấm.

Luồng đáp án chỉ nên có nội dung đề yêu cầu: số, chuỗi, nhãn bộ dữ liệu hoặc định dạng khác đúng đặc tả.

### 6.2. Luồng lỗi chuẩn là kênh chẩn đoán, vẫn phải quản lý

C++ thường dùng `std::cerr`, Python có `sys.stderr` cho thông tin chẩn đoán. Công cụ cục bộ có thể thu nó riêng để không trộn với đáp án.

Tuy nhiên, không nên giả định mọi hệ thống chấm đều bỏ qua mọi lượng dữ liệu trên `stderr`. Một lượng log rất lớn vẫn tốn thời gian, không gian và có thể chịu giới hạn của môi trường. Cách rõ ràng là chỉ bật log khi cần tìm lỗi và kiểm tra bản nộp không còn phụ thuộc vào nó.

Trong bài tương tác, đầu ra còn là giao thức giữa hai chương trình. Không để log lẫn vào `stdout`, và không suy rằng những gì dùng được ở bài thường sẽ giữ nguyên yêu cầu đồng bộ của bài tương tác.

### 6.3. Không đặt hiệu ứng phụ quan trọng trong lệnh gỡ lỗi

Ví dụ ý tưởng sai:

```text
DEBUG(push một trạng thái mới vào hàng đợi)
```

Nếu macro `DEBUG` bị bỏ khi nộp, trạng thái không được thêm và thuật toán thay đổi. Tương tự, không dùng `assert` để thực hiện một bước thiết yếu mà cấu hình tắt kiểm tra có thể loại bỏ.

Đúng hơn:

```text
Thêm trạng thái bằng câu lệnh bình thường.
Sau đó ghi hoặc kiểm tra trạng thái nếu đang tìm lỗi.
```

Các công cụ quan sát phải quan sát một thuật toán đã thực hiện đầy đủ, không trở thành nơi giấu công việc cần cho đáp án.

## 7. Biên dịch bản tìm lỗi và bản đo hiệu năng

Có thể cần hai cấu hình cục bộ với hai câu hỏi khác nhau.

| Cấu hình | Mục tiêu | Điều cần ghi nhớ |
| --- | --- | --- |
| Bản tìm lỗi | Cảnh báo, xem biến, kiểm tra bộ nhớ và phép toán | Có thể chậm hơn và dùng nhiều bộ nhớ hơn |
| Bản gần cấu hình nộp | Đánh giá thời gian, bộ nhớ và tính tương thích | Không có công cụ bổ sung không có nghĩa đã hết lỗi |

Với một môi trường GCC hoặc Clang có hỗ trợ, lệnh tìm lỗi có thể minh họa như sau:

```text
g++ -std=c++17 -O1 -g -Wall -Wextra -Wshadow -fsanitize=address,undefined -fno-omit-frame-pointer main.cpp -o main_debug
```

Ở đây không có `-DLOCAL`, nên bản vẫn nhận dữ liệu qua đầu vào chuẩn. Bạn có thể đưa tệp thử vào bằng trình chạy bên ngoài. Các lựa chọn phát hiện lỗi phụ thuộc công cụ và thư viện đi kèm, không phải mọi bản cài đều hỗ trợ như nhau.

Không dùng thời gian của bản có công cụ kiểm tra để suy trực tiếp khả năng đạt giới hạn của bản thông thường. Ngược lại, nếu chỉ bật tối ưu làm lỗi biến mất hoặc xuất hiện, cần xem hành vi không xác định, dữ liệu chưa khởi tạo hoặc giả định môi trường; không coi đổi mức tối ưu là sửa nguyên nhân.

Bản chuẩn bị nộp cũng phải được biên dịch và chạy thử. Nếu chỉ thử bản có `LOCAL`, bạn chưa kiểm tra đường đọc thực sự được dùng khi nộp.

## 8. Không chạy tệp thực thi cũ sau lần biên dịch thất bại

Một chuỗi lỗi thường gặp:

1. Bản cũ biên dịch thành công, tạo tệp thực thi.
2. Bạn sửa mã.
3. Lần biên dịch mới thất bại.
4. Bạn chạy tệp thực thi còn từ bước 1.
5. Thấy kết quả đúng và tưởng mã mới đã được kiểm tra.

Giải pháp là công cụ chạy chỉ khởi động chương trình sau khi bước biên dịch báo thành công. Không dựa vào việc tệp thực thi đang tồn tại.

Nên dùng tên phân biệt như `main_debug`, `main_submit` hoặc cấu hình rõ trong công cụ, rồi xác nhận chính tên đang chạy. Tuy nhiên, nhiều tên cũng có thể gây nhầm nếu không biết bản nào vừa được tạo; tên chỉ hỗ trợ một quy trình đã kiểm tra mã thoát.

Nếu nộp mã nguồn, hệ thống thường tự biên dịch lại. Bản cục bộ chạy đúng không giúp nếu tệp mã bạn chọn khi nộp là bản khác hoặc chưa được lưu.

## 9. Một trình chạy cục bộ bằng Python

Ví dụ dưới đây chạy **một chương trình đã được biên dịch thành công** trên một tệp đầu vào, thu đầu ra và so với đáp án. Nó không thực hiện bước biên dịch; bạn phải bảo đảm bước đó hoàn thành trước khi gọi.

Các tệp giả định nằm cùng thư mục với script:

```text
run_case.py
input.txt
expected.txt
main_submit hoặc main_submit.exe
```

```python
from pathlib import Path
import os
import subprocess
import sys

base = Path(__file__).resolve().parent
executable_name = "main_submit.exe" if os.name == "nt" else "main_submit"
command = [str(base / executable_name)]

input_data = (base / "input.txt").read_bytes()
expected = (base / "expected.txt").read_bytes()

try:
    result = subprocess.run(
        command,
        input=input_data,
        capture_output=True,
        cwd=base,
        timeout=3,
        check=False,
    )
except subprocess.TimeoutExpired:
    print("Local timeout")
    sys.exit(1)

(base / "actual.txt").write_bytes(result.stdout)
(base / "diagnostic.txt").write_bytes(result.stderr)

if result.returncode != 0:
    print("Program failed with code", result.returncode)
    sys.exit(1)

if result.stdout.split() != expected.split():
    print("Output differs")
    sys.exit(1)

print("Case passed")
```

### Những điểm thiết kế cần hiểu

Dữ liệu được truyền bằng byte giúp tránh để shell tự giải thích ký tự đặc biệt của đầu vào. Danh sách `command` không cần ghép một chuỗi lệnh có chuyển hướng và trích dẫn phức tạp. Thư mục làm việc được đặt rõ để các đường dẫn tương đối trong chương trình cục bộ có ý nghĩa xác định.

Mã thoát được kiểm tra trước khi kết luận đáp án đúng. Một chương trình có thể đã in vài dòng đúng rồi gặp lỗi; không nên đánh dấu đạt chỉ vì phần đầu của kết quả giống đáp án.

`timeout=3` là giới hạn chờ cục bộ minh họa, không tái tạo chính xác giới hạn thời gian của máy chấm. Việc thu toàn bộ `stdout` và `stderr` vào bộ nhớ cũng có chi phí; nếu đầu ra rất lớn, có thể cần ghi ra tệp theo giao diện tiến trình thay vì giữ toàn bộ.

Các tệp `actual.txt` và `diagnostic.txt` là sản phẩm kiểm tra cục bộ, không phải các tệp mặc định phải nộp.

### Điều kiện so sánh trong ví dụ có phạm vi hẹp

`split()` so các token và bỏ khác biệt khoảng trắng. Nó chỉ phù hợp khi bài xem khoảng trắng là phân cách và đáp án có một cách biểu diễn token chính xác tương ứng.

Không dùng nguyên bộ so sánh này cho:

- Đầu ra cần giữ khoảng trắng, dòng rỗng hoặc hình vẽ ký tự.
- Số thực có tiêu chí sai số.
- Bài cho phép nhiều phương án đúng khác nhau.
- Bài tương tác cần một chương trình đối thoại.

Chọn bộ kiểm tra phải theo điều kiện chấm. Một trình chạy tiện lợi không được làm lỏng đặc tả đến mức chấp nhận kết quả mà hệ thống sẽ loại.

## 10. Quản lý dữ liệu kiểm thử và thư mục làm việc

Một cấu trúc gợi ý:

```text
problem-a/
  main.cpp
  cases/
    sample.in
    sample.out
    all-negative.in
    all-negative.out
    boundary.in
    boundary.out
  work/
    main_debug
    main_submit
    actual.txt
    diagnostic.txt
```

Tên và cách chia thư mục có thể khác. Điều cần giữ là nhận ra được:

- Mã nguồn nào là bản lời giải hiện tại.
- Đầu vào nào có đáp án tham chiếu tin cậy.
- Tệp nào là sản phẩm sinh ra, có thể được thay thế khi chạy lại.
- Thư mục làm việc của tiến trình là nơi nào.

Không để đầu ra ghi đè chính tệp đầu vào hoặc đáp án tham chiếu. Nếu công cụ dùng chuyển hướng xuất tới một tệp, tệp đích có thể bị tạo mới hoặc cắt ngắn trước khi chương trình bắt đầu ghi. Kiểm tra các đường dẫn nguồn và đích là khác nhau.

Khi tìm được ca lỗi, giữ một bản nhỏ tái hiện được. Nếu dùng bộ sinh ngẫu nhiên, lưu đầu vào thất bại hoặc hạt giống cùng quy tắc sinh để chạy lại. Tệp lớn nhưng không biết lỗi bắt đầu ở đâu thường khó dùng hơn một ca đã được thu nhỏ.

## 11. Kiểm tra nhiều test và trạng thái chạy lại

Chương trình nhận `t` bộ trong một lần chạy phải đặt lại trạng thái cần thiết cho từng bộ. Chạy mỗi bộ bằng một tiến trình riêng có thể che lỗi dữ liệu cũ còn sót.

Nên thử cả:

```text
Một bộ chạy riêng.
Cùng bộ đó sau một bộ lớn, có trạng thái rất khác.
Nhiều bộ nhỏ trong cùng một đầu vào.
Một bộ gần cận lớn nhất.
```

Nếu hệ thống gọi cùng một đối tượng hoặc hàm nhiều lần trong bài chỉ cài hàm, biến thành viên hoặc trạng thái tĩnh cũng có thể tồn tại qua các lần gọi. Phải tuân thủ mô hình gọi thực tế của nền tảng, không mặc định mỗi ca luôn tạo một tiến trình hoàn toàn mới.

Ngược lại, không nên dựa vào dữ liệu còn giữ từ một lần chạy chương trình trước để làm bài. Khi nộp, mỗi lần thực thi cần tự đọc đủ dữ liệu và tạo trạng thái theo đúng giao diện được chấm.

Cũng phải tính chi phí tổng nhiều test. Một bản tìm lỗi cục bộ chỉ chạy các test nhỏ có thể không lộ việc chương trình xóa một mảng miền lớn trước mỗi test hoặc tích lũy toàn bộ đầu ra đến vượt bộ nhớ.

## 12. Điều chỉnh quy trình cho các loại bài khác

### 12.1. Bài chỉ cài hàm hoặc lớp

Giữ phần giao diện mà hệ thống yêu cầu. Bạn có thể dùng một chương trình kiểm thử riêng để gọi hàm với dữ liệu cục bộ, nhưng không thêm `main` vào bản nộp nếu nền tảng đã cung cấp điểm vào và không cho phép điều đó.

Kiểm tra đúng kiểu số, kiểu trả về, tên phương thức, phạm vi truy cập và việc trạng thái có cần đặt lại qua nhiều lời gọi không. Đáp án có thể được kiểm tra qua giá trị trả thay vì nội dung in ra.

### 12.2. Bài đọc ghi tệp theo đề

Nếu đề yêu cầu tên tệp cố định, dùng đúng tên và cách đọc ghi. Khi đó, mở tệp không còn là hỗ trợ riêng cục bộ mà là một phần giao diện nộp.

Không tự thay bằng tên quen thuộc từ bài khác. Cũng không giữ đường dẫn tuyệt đối của máy bạn; tên mà đề cung cấp thường được hiểu trong môi trường làm việc của lần chạy theo quy định.

### 12.3. Bài tương tác

Trình chạy đưa toàn bộ `input.txt` vào rồi chờ chương trình kết thúc thường không đủ để kiểm tra giao thức. Cần chương trình đối thoại hoặc công cụ kiểm thử được cung cấp để trao đổi theo từng bước.

Cấu hình bỏ tự đẩy luồng phải đi kèm các lần đẩy chủ động theo giao thức. Không đọc toàn bộ đến EOF ngay từ đầu nếu phía chấm đang chờ câu hỏi của bạn. Khi nhận tín hiệu kết thúc hoặc lỗi, dừng theo quy định.

Log cục bộ phải được tách khỏi luồng giao thức và không làm phát sinh câu hỏi hoặc đáp án bổ sung ngoài đặc tả.

## 13. Chuẩn bị bản nộp có thể đối chiếu

Một quy trình cuối có thể thực hiện như sau:

1. Lưu đúng tệp mã hiện tại.
2. Biên dịch hoặc chạy kiểm tra cú pháp với phiên bản tương thích môi trường nộp.
3. Xác nhận bước biên dịch thành công trước khi thực thi.
4. Chạy bản không có cờ cục bộ bằng đầu vào chuẩn hoặc đúng giao diện nộp.
5. Kiểm tra mẫu, ca biên đã có và ca từng làm chương trình sai.
6. Kiểm tra đầu ra chỉ có dữ liệu đề yêu cầu.
7. Xác nhận thời gian và bộ nhớ ở cấu hình phù hợp trên dữ liệu lớn nếu còn rủi ro.
8. Chọn đúng ngôn ngữ, phiên bản và tệp khi nộp.

Các bước này không đòi hỏi chạy lại mọi kiểm thử vô hạn. Khi một thay đổi chỉ liên quan cấu hình đọc tệp, tập trung xác nhận đường đọc bản nộp; khi thay thuật toán, cần kiểm tra tính đúng và tài nguyên rộng hơn theo thay đổi.

Một cách kiểm tra rất có giá trị là chạy thử **đúng mã sẽ nộp** trong một tiến trình mới, không phụ thuộc những gì IDE đã làm trước đó. Nếu thành công của chương trình còn đòi một thao tác riêng chưa được ghi lại, hãy xác định và đưa nó vào cấu hình hoặc loại bỏ sự phụ thuộc ấy.

## 14. Chẩn đoán khác biệt giữa cục bộ và hệ thống chấm

| Biểu hiện | Điều cần kiểm tra trước |
| --- | --- |
| Hệ thống không nhận dữ liệu | Còn mở `input.txt`, sai giao diện hoặc chờ dữ liệu không có |
| Đáp án có thêm dòng | Lời nhắc, log hoặc đo thời gian vẫn in ra `stdout` |
| Biên dịch cục bộ được, nộp không được | Phiên bản, header, thư viện, điểm vào hoặc tệp đã chọn |
| Sửa mã nhưng kết quả không đổi | Chạy tệp cũ, chưa lưu hoặc cấu hình trỏ sai đường dẫn |
| Chạy trong IDE được, terminal không được | Khác thư mục làm việc, tham số hoặc phiên bản thực thi |
| Chỉ sai khi gộp nhiều test | Trạng thái chưa đặt lại hoặc đọc sai số lượng dữ liệu |
| Chỉ sai khi tắt công cụ gỡ lỗi | Công việc thiết yếu đặt trong macro hoặc `assert`; có thể còn UB |
| Bản tìm lỗi chậm hơn rất nhiều | Chi phí công cụ bổ sung; cần đo bản hiệu năng riêng |
| Chỉ khác trên dữ liệu lớn | Tràn số, tài nguyên, lỗi bộ đệm hoặc độ phức tạp chưa tính đủ |

Không nên kết luận hệ thống chấm sai chỉ từ một lần chạy cục bộ. Trước hết thu hẹp khác biệt: cùng mã hay chưa, cùng dữ liệu hay chưa, cùng giao diện hay chưa, và chương trình có dựa vào hành vi không được bảo đảm không.

Nếu có phản hồi WA, hãy tạo ca lỗi và kiểm tra ý nghĩa đáp án. Nếu CE, tập trung phiên bản và giao diện. Nếu TLE hoặc MLE, xem cả cấu hình, dữ liệu tổng và những công cụ cục bộ còn bật. Phản hồi giúp chọn hướng tìm hiểu, chưa tự chỉ ra nguyên nhân cuối cùng.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đường đọc dữ liệu.** Một chương trình luôn mở `input.txt` và bỏ qua đầu vào chuẩn. Đề không yêu cầu tệp. Vì sao chạy đúng trên máy chưa bảo đảm nộp đúng? Hãy nêu hai cách tổ chức để bản nộp nhận đúng dữ liệu.

**Bài 2 — Macro môi trường.** Bạn dùng `#ifndef ONLINE_JUDGE` để mở tệp vì thấy một mẫu mã trên mạng. Nếu hệ thống không định nghĩa macro đó, điều gì xảy ra? Cách dùng cờ cục bộ chủ động khác ở đâu?

**Bài 3 — Tệp thực thi cũ.** Sau khi sửa nguồn, bước biên dịch thất bại nhưng công cụ vẫn chạy tệp tồn tại. Kết quả đó kiểm tra bản nào? Trình chạy phải kiểm tra điều kiện gì trước khi khởi động chương trình?

**Bài 4 — Hiệu ứng phụ.** Một thao tác thêm đỉnh vào hàng đợi được viết bên trong macro chỉ bật lúc gỡ lỗi. Vì sao tắt log có thể làm thay đổi thuật toán? Nên tách hai công việc thế nào?

**Bài 5 — So đầu ra.** Trình chạy dùng `actual.split() == expected.split()`. Nó có phù hợp để kiểm tra hình vẽ có khoảng trắng hoặc số thực có sai số không? Cần điều chỉnh theo điều gì?

**Bài 6 — Nhiều test.** Mỗi test chạy riêng đều đúng, nhưng hai test nối trong một đầu vào cho kết quả sai. Nêu hai nhóm nguyên nhân cần kiểm tra và một cách tạo dữ liệu tái hiện có ích.

**Bài 7 — Tương tác.** Vì sao chế độ cục bộ chỉ truyền toàn bộ tệp đầu vào rồi chờ kết thúc chưa đủ cho bài tương tác? Sau khi bỏ liên kết tự đẩy giữa luồng vào và ra, chương trình phải giữ nghĩa vụ gì theo giao thức?

**Bài 8 — Bản nộp cuối.** Bạn chỉ chạy bản có `LOCAL`, đọc từ tệp và in log. Trước khi nộp, cần thêm một lần kiểm tra trọng tâm nào để biết đường thực thi của bản không có cờ đã được kiểm chứng?

### Gợi ý tự đối chiếu

1. Hệ thống có thể không có tệp và sẽ truyền dữ liệu qua `stdin`. Có thể luôn đọc đầu vào chuẩn rồi dùng công cụ cục bộ cấp tệp vào đó; hoặc dùng một cờ cục bộ rõ để chỉ mở tệp khi cờ được định nghĩa, đồng thời thử bản không có cờ.
2. Nhánh mở tệp vẫn được biên dịch, khiến bản nộp có thể tìm tệp riêng. Cờ cục bộ chủ động chỉ được bạn bật trong cấu hình phát triển; không cần suy rằng hệ thống có một macro cụ thể.
3. Có thể là bản mã cũ đã tạo tệp từ trước. Cần yêu cầu biên dịch thành công và xác nhận đúng đường dẫn thực thi trước khi chạy.
4. Bỏ macro làm thao tác thêm trạng thái cũng biến mất. Thực hiện cập nhật bằng câu lệnh thường; log chỉ đọc và mô tả trạng thái sau đó.
5. Không một cách tổng quát. Hình vẽ có thể cần so chính xác ký tự và dòng; số thực cần tiêu chí sai số; đáp án có nhiều phương án đúng cần bộ kiểm tra tính hợp lệ.
6. Có thể là trạng thái cũ còn sót hoặc đọc sai cấu trúc nhiều bộ. Ghép một test lớn tạo nhiều trạng thái với một test nhỏ, rồi đối chiếu test nhỏ khi chạy riêng và khi chạy sau test lớn.
7. Hai chương trình phải trao đổi câu hỏi và phản hồi theo lượt, có thể phụ thuộc nhau. Chương trình phải đẩy câu hỏi hoặc đáp án đúng thời điểm cần thiết trước khi chờ phản hồi, đồng thời đọc và dừng theo giao thức.
8. Biên dịch và chạy đúng mã không có cờ cục bộ, cấp dữ liệu theo giao diện nộp, kiểm tra mã thoát cùng toàn bộ đầu ra. Điều này xác nhận đường đọc và phần mã thực sự có mặt trong bản sẽ nộp.

Một quy trình cục bộ tốt giúp bạn quan sát lỗi mà vẫn kiểm tra đúng chương trình sẽ được chấm. Hãy giữ phần giải thuật chung, làm rõ nguồn dữ liệu và đầu ra, kiểm tra biên dịch trước khi chạy rồi thử bản nộp theo đúng giao diện. Những bước đó giúp kết quả cục bộ trở thành bằng chứng có thể tin cậy hơn về lời giải hoàn chỉnh.