# Chốt phiên bản trình biên dịch và trình thông dịch theo môi trường của hệ thống chấm

Một lời giải không chỉ là văn bản mã nguồn. Kết quả còn phụ thuộc vào cách mã được biên dịch hoặc thông dịch, phiên bản công cụ, thư viện có sẵn và giới hạn tài nguyên của lần chạy.

Cùng một tệp có thể chạy trên máy cá nhân nhưng bị Compile Error ở hệ thống chấm vì dùng tính năng chưa được hỗ trợ. Một chương trình Python có thể chạy đúng ở cả hai nơi nhưng khác thời gian hoặc bộ nhớ do implementation và môi trường. Vì vậy, trước khi luyện và nộp, cần chốt **ngôn ngữ được chọn, chuẩn hoặc phiên bản, công cụ thực thi, lệnh chạy và giới hạn của đúng bài**.

Bài học sử dụng nhánh truy vấn tĩnh trong tình huống thực hành `luyen-de-theo-ma`. Bạn sẽ chuẩn bị hai lời giải C++ và Python cho cùng một ca nhỏ, ghi nhận môi trường và phân biệt kết quả dự kiến với bằng chứng đã chạy hoặc đã được chấm.

## 1. “Chạy bằng C++” hoặc “chạy bằng Python” chưa đủ cụ thể

### 1.1. Ba lớp cần phân biệt

| Lớp | Điều cần xác định | Ví dụ mô tả |
|---|---|---|
| Ngôn ngữ và mức tính năng | Chuẩn hoặc phiên bản ngôn ngữ nào được dùng? | C++17; Python 3 với một phiên bản cụ thể |
| Công cụ thực thi | Compiler hoặc implementation nào, bản nào? | g++; CPython; PyPy |
| Cấu hình chạy | Lệnh, tùy chọn, thư viện và giới hạn | Tùy chọn chuẩn, tối ưu, cách gọi interpreter, thời gian và bộ nhớ |

C++17 là tên một chuẩn ngôn ngữ, không phải tên của một phiên bản compiler. Một compiler có thể hỗ trợ nhiều chuẩn thông qua tùy chọn. Ngược lại, chọn một compiler mới nhưng không chỉ định đúng chế độ có thể khiến mã được xử lý theo chế độ khác bạn đang kỳ vọng.

Python 3 là một họ phiên bản. CPython và PyPy là các implementation khác nhau; không chỉ tên tệp `.py` quyết định công cụ nào thực thi nó.

### 1.2. Tên lựa chọn trên trang nộp là một phần cấu hình

Một hệ thống có thể cung cấp nhiều mục gần giống nhau. Hãy đọc đầy đủ nhãn và hướng dẫn liên quan, thay vì chọn theo mục từng dùng ở một cuộc thi trước.

Thông tin cần biết gồm:

- Phiên bản hoặc chuẩn của lựa chọn.
- Cách biên dịch hoặc cách gọi trình thông dịch.
- Thư viện và gói được cung cấp.
- Giới hạn áp dụng cho lựa chọn ấy nếu có quy định riêng.
- Cách nhận đầu vào, xuất kết quả và tệp nguồn được chấp nhận.

Không suy rằng một gói có trên máy cá nhân cũng có trên máy chấm. Cũng không xem trình soạn thảo là công cụ quyết định phiên bản chạy; cấu hình của nút Run có thể khác terminal bạn vừa kiểm tra.

## 2. Lấy thông tin từ đúng nơi

### 2.1. Nguồn cho môi trường và nguồn cho bài cụ thể

Trang hướng dẫn nền tảng giúp xác định công cụ và lựa chọn ngôn ngữ. Trang đề giúp xác định thời gian, bộ nhớ, dữ liệu và định dạng riêng. Danh sách thật ở trang nộp của cuộc thi hoặc khóa học cần được đối chiếu với các thông tin ấy.

Tại lần đối chiếu phục vụ bài học, hướng dẫn CSES liệt kê C++ với g++ 13.3.0, có chế độ C++17; Python3 có CPython 3.12.3 và PyPy 3.9.18. Trang cũng lưu ý không phải mọi ngôn ngữ đều có trong mọi khóa học hoặc cuộc thi. Đây là ảnh chụp thông tin tham khảo, cần kiểm tra lại lựa chọn thực tế khi nộp. [Nguồn: CSES — How to use CSES](https://cses.fi/howto/).

Đừng chuyển các con số phiên bản tham khảo thành một yêu cầu bất biến cho mọi nền tảng. Điều cần chốt là cấu hình đang được dùng cho chính lượt luyện hoặc lượt nộp của bạn.

### 2.2. Nếu không tìm được một thông tin

Ghi rõ phần đã biết và phần chưa xác nhận. Ví dụ, có thể biết mục nộp là C++17 nhưng chưa biết chính xác phiên bản thư viện chuẩn, hoặc biết tên interpreter nhưng chưa có mô tả đầy đủ phần cứng.

Thiếu khả năng mô phỏng hoàn toàn máy chấm không buộc bạn dừng mọi việc. Có thể tiếp tục kiểm tra cú pháp theo chuẩn, tính đúng, độ phức tạp và ca nhỏ; giữ kết luận hiệu năng ở mức bằng chứng thực tế cho phép.

Không điền một phiên bản phỏng đoán vào nhật ký như thể đã xác nhận. Khi có kênh làm rõ chính thức cho cuộc thi, hỏi đúng phần còn thiếu nếu nó ảnh hưởng tới lựa chọn lời giải.

## 3. Kiểm tra công cụ đang được gọi trên máy cục bộ

### 3.1. Tên lệnh không phải luôn là một công cụ duy nhất

Một máy có thể có nhiều compiler hoặc nhiều Python. Lệnh `python` trong terminal, môi trường ảo của dự án và cấu hình Run của IDE có thể trỏ tới các nơi khác nhau.

Các lệnh minh họa để tự kiểm tra, **không phải kết quả đã chạy trong bài học**:

```text
g++ --version
python --version
```

Với Python, có thể hỏi thêm ngay interpreter đang được gọi:

```python
import sys

print(sys.executable)
print(sys.version)
print(sys.implementation.name)
```

Đoạn này là chương trình chẩn đoán riêng, không phải nội dung cần in trong lời giải nộp. `sys.executable` giúp biết tệp thực thi mà tiến trình đang dùng, còn thông tin version và implementation mô tả công cụ đó.

Nếu định dùng PyPy, kiểm tra đúng lệnh hoặc đường dẫn đã cài, không mặc định gọi `python` là đã chạy PyPy. Nếu dùng IDE, kiểm tra cấu hình mà IDE thực sự gọi.

### 3.2. Ghi lại đường dẫn hoặc cơ chế chọn công cụ

Một bản ghi có thể gồm đường dẫn đầy đủ, môi trường ảo hoặc tên cấu hình đã được xác nhận. Không cần đưa đường dẫn cá nhân vào stdout của bài.

Khi chia sẻ lời giải, ghi đủ thông tin để người khác biết bạn dùng công cụ nào; không yêu cầu họ có đúng thư mục cá nhân trên máy bạn.

Nếu máy cục bộ không có đúng phiên bản của hệ thống chấm, có thể dùng phiên bản tương thích để kiểm tra một phần, nhưng ghi rõ khác biệt. Kết quả trên cấu hình gần giống là bằng chứng hữu ích, chưa phải chạy thật trên cấu hình đích.

## 4. Chốt cấu hình C++

### 4.1. Ghi rõ chuẩn ngôn ngữ khi biên dịch

Một lệnh minh họa cho g++ và C++17:

```text
g++ -std=c++17 -O2 -Wall main.cpp -o main
```

Phần `-std=c++17` chọn chế độ chuẩn, `-O2` chọn mức tối ưu và `-Wall` bật một nhóm cảnh báo. Tên tệp thực thi và cách gọi nó sau đó tùy shell, hệ điều hành và công cụ đã cài.

Đây là ví dụ lệnh, không phải bằng chứng compiler đã có sẵn hoặc chương trình đã vượt giới hạn. Hãy lưu lệnh thật đã dùng thay vì chỉ ghi “biên dịch bình thường”.

Không đo một bản có kiểm tra bổ sung hoặc chế độ gỡ lỗi rồi mặc định thời gian ấy bằng bản được chấm với cấu hình khác. Ngược lại, không dùng tùy chọn chỉ có trên máy cá nhân để khẳng định chắc chắn máy chấm cũng thực hiện được.

### 4.2. Phân biệt thư viện chuẩn và phần mở rộng

Một header hoặc kiểu mở rộng của compiler có thể hoạt động cục bộ nhưng không được bảo đảm bởi chuẩn ngôn ngữ đã chọn. Nếu lời giải chỉ cần các thành phần chuẩn, include trực tiếp những thư viện ấy giúp phụ thuộc rõ ràng.

Nếu muốn dùng một phần mở rộng, phải kiểm tra môi trường và điều kiện sử dụng của bài có đáp ứng không. “Compiler của tôi chấp nhận” chưa đủ để kết luận mọi compiler cùng nhãn C++ đều chấp nhận.

Cũng không bật một chuẩn mới hơn chỉ để bỏ qua lỗi mà chưa biết hệ thống có lựa chọn đó. Tìm hiểu tính năng hoặc cú pháp gây lỗi, rồi chọn cấu hình được hỗ trợ hoặc viết lại theo chuẩn đích.

### 4.3. Phiên bản không thay thế kiểm soát kiểu số

Với n không vượt 200 000 và phần tử đến `10⁹`, tổng có thể tới `2 × 10¹⁴`. Trong môi trường thi có long long 64 bit thông dụng, dùng kiểu ấy cho tổng là phù hợp.

Một compiler mới không khiến phép cộng hai int tự có miền 64 bit. Khi dùng biểu thức cần độ rộng lớn, chuyển kiểu hoặc dùng toán hạng rộng trước phép toán; biến đích rộng ở cuối chưa đủ.

Nếu thay phiên bản compiler làm một mã có hành vi không xác định biểu hiện khác đi, đó không phải bằng chứng thuật toán cần một phiên bản “may mắn”. Cần sửa nguyên nhân như tràn số có dấu, truy cập ngoài mảng hoặc biến chưa khởi tạo.

## 5. Chốt cấu hình Python

### 5.1. Phiên bản ngôn ngữ và implementation đều có ý nghĩa

Một cú pháp, thư viện hoặc giao diện có thể có ở phiên bản này nhưng chưa có ở phiên bản cũ hơn. Việc chạy được trên Python mới nhất ở máy cá nhân không chứng minh tệp được phân tích cú pháp trên mọi lựa chọn Python của hệ thống.

Nếu định nộp bằng một interpreter cụ thể, chạy bài kiểm tra bằng chính công cụ đó khi có thể. Kiểm tra cả phần import và đường xử lý có sử dụng tính năng quan trọng; một chương trình chỉ in tên phiên bản không kiểm tra mọi phụ thuộc của lời giải.

CPython và PyPy có đặc điểm thời gian, bộ nhớ khác nhau tùy mã và dữ liệu. Không có kết luận chung rằng một lựa chọn luôn nhanh hơn hoặc luôn tiết kiệm hơn cho mọi bài. Cần phân tích thuật toán và đo phiên bản thực sự định dùng.

### 5.2. Số nguyên lớn không miễn chi phí tài nguyên

Python int hỗ trợ số nguyên có độ lớn không bị giới hạn cố định ở 32 hoặc 64 bit như các kiểu máy đang xét của C++. Tổng `3 000 000 000` không cần đổi sang một tên kiểu số khác.

Tuy nhiên, các phép toán trên số rất lớn vẫn tốn thời gian và bộ nhớ theo độ dài số. Một danh sách Python cũng không có chi phí mỗi phần tử giống một mảng long long liên tục của C++.

Do đó, khi hai chương trình dùng cùng thuật toán `O(n+q)`, vẫn phải đánh giá bộ nhớ thực tế và cách đọc, lưu dữ liệu của từng ngôn ngữ. Không lấy dung lượng của vector C++ làm dự toán trực tiếp cho list Python.

### 5.3. Giữ phụ thuộc trong phạm vi được cung cấp

Nếu lời giải chỉ cần thư viện chuẩn, tránh thêm một gói ngoài chỉ vì môi trường cá nhân có sẵn. Nếu bài cần hoặc cho phép gói riêng, ghi rõ phiên bản và kiểm tra khả dụng theo hướng dẫn hệ thống.

Không cố cài thêm gói trong lúc mã đang chạy trên máy chấm nếu cơ chế ấy không thuộc môi trường được cho phép. Chuẩn bị một lời giải có phụ thuộc cụ thể, có thể kiểm tra trước khi nộp.

Đối với input lớn, chọn cách đọc có bộ đệm và xem kích thước dữ liệu. Đọc toàn bộ tệp rồi split là một lựa chọn có chi phí bộ nhớ, không phải tối ưu miễn phí; đọc từng dòng lại cần khớp cấu trúc đầu vào.

## 6. Chạy một phép thử tương thích nhỏ trước bài chính

Một chuỗi kiểm tra ngắn có thể đi theo ba bước:

1. Xác nhận công cụ và phiên bản bằng lệnh hoặc chương trình chẩn đoán riêng.
2. Biên dịch hoặc chạy một tệp nhỏ dùng những tính năng thật sự cần của lời giải.
3. Chạy lời giải trên ca có đáp án biết trước, theo đúng lệnh dự kiến dùng.

Mỗi bước có phạm vi riêng. Biên dịch thành công chỉ xác nhận công cụ tạo được chương trình cho mã ấy. Nó không chứng minh đáp án đúng, không kiểm tra mọi ca chạy và không bảo đảm thời gian ở dữ liệu lớn.

Chương trình đúng mẫu cục bộ vẫn chưa có kết quả chấm thực tế. Nhật ký cần phân biệt rõ các mức bằng chứng, tránh ghi Accepted khi chưa nộp hoặc chưa nhận verdict ấy.

## 7. Thực hành `luyen-de-theo-ma`: cùng ca truy vấn tĩnh bằng hai ngôn ngữ

### 7.1. Đề gốc và phạm vi dữ liệu

Bài thực hành dùng [CSES 1646 — Static Range Sum Queries](https://cses.fi/problemset/task/1646). Trang đề yêu cầu tổng trên đoạn chỉ số từ 1, tính cả hai đầu; có một dãy và các truy vấn tĩnh. Khi đối chiếu, trang liệt kê n, q tối đa 200 000, giá trị đến `10⁹`, thời gian 1,00 giây và bộ nhớ 512 MB. Các giới hạn là thông tin của trang tại lần đọc, cần đối chiếu lại trước khi nộp. [Nguồn: CSES 1646](https://cses.fi/problemset/task/1646).

Dữ liệu dưới đây là **ca tự kiểm tra của tình huống học tập**, không phải ví dụ mẫu sao chép từ trang đề:

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Không có số bộ kiểm thử ở đầu. Đọc dòng đầu là n = 5, q = 4. Nếu template nhiều bộ lấy số 5 làm số test, chương trình đã đọc sai hợp đồng dù compiler và interpreter đều hoạt động.

### 7.2. Tự giải trước khi chạy

Hãy tính trực tiếp từng truy vấn, sau đó tạo tổng tiền tố:

```text
prefix[0] = 0
prefix[i] = prefix[i−1] + a[i]
sum(l,r) = prefix[r] − prefix[l−1].
```

Với ca đã cho, các tiền tố theo thứ tự là:

```text
0
1000000000
2000000000
3000000000
3000000007
3000000009
```

Dừng trước phần tự đối chiếu bên dưới nếu bạn muốn tự tính các câu trả lời.

### 7.3. Kết quả tự đối chiếu

Đầu ra dự kiến, không có dấu phân cách hàng nghìn:

```text
1000000000
2
3000000000
2000000009
```

Giải thích bằng cộng trực tiếp:

| Truy vấn | Tổng theo phần tử | Kết quả |
|---|---|---:|
| `[1,1]` | Chỉ phần tử đầu | 1.000.000.000 |
| `[5,5]` | Chỉ phần tử cuối | 2 |
| `[1,3]` | Ba phần tử, mỗi phần tử một tỷ | 3.000.000.000 |
| `[2,5]` | Một tỷ + một tỷ + 7 + 2 | 2.000.000.009 |

Dấu chấm trong bảng là phân cách hàng nghìn để đọc tài liệu, không được chèn vào output số nguyên.

Truy vấn thứ ba làm lộ kiểu tổng 32 bit không đủ. Cần kiểm tra kiểu của prefix, biến đọc dữ liệu và phép cộng trung gian, không chỉ kiểu của biến cuối cùng được in.

### 7.4. Lời giải C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long value;
        cin >> value;
        prefix[i] = prefix[i - 1] + value;
    }

    for (int i = 0; i < q; ++i) {
        int left, right;
        cin >> left >> right;
        cout << prefix[right] - prefix[left - 1] << '\n';
    }
    return 0;
}
```

Hai toán hạng của phép cộng tiền tố đều được xử lý với kiểu phù hợp. Trừ hai tiền tố cũng tạo một long long. Không thêm câu lệnh in compiler hoặc thời gian chạy vào chương trình này.

### 7.5. Lời giải Python 3

Phiên bản sau dùng đúng cấu trúc của đề: dãy nằm ở dòng thứ hai, rồi mỗi truy vấn nằm trên một dòng riêng.

```python
import sys


def solve():
    read = sys.stdin.buffer.readline
    n, q = map(int, read().split())

    prefix = [0]
    running = 0
    for value in map(int, read().split()):
        running += value
        prefix.append(running)

    answers = []
    for _ in range(q):
        left, right = map(int, read().split())
        answers.append(str(prefix[right] - prefix[left - 1]))

    sys.stdout.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    solve()
```

Đề bảo đảm có đúng n giá trị trên dòng dãy, nên prefix có đúng n+1 phần tử. Nếu tự đổi hợp đồng để cho dãy trải trên nhiều dòng tùy ý, phải thay cách đọc; không coi mã theo dòng là bộ đọc mọi định dạng có cùng token.

Python không cần một kiểu riêng để chứa các tổng lớn trong ca này. Bản này giữ các chuỗi câu trả lời để gộp xuất, nên bộ nhớ còn phụ thuộc q và số chữ số đầu ra. Cách lưu khác với bản C++ đang xuất lần lượt, dù công thức toán học giống nhau.

### 7.6. Chứng minh và tài nguyên chung

Sau khi đọc i phần tử, running hoặc prefix[i] bằng tổng i phần tử đầu. Trừ prefix[l−1] khỏi prefix[r] loại đúng các phần tử trước l, để lại đoạn từ l tới r.

Tiền xử lý cần `O(n)` phép cộng; mỗi truy vấn dùng số thao tác hằng đối với miền số của bài, tổng thời gian thuật toán là `O(n+q)`. Lưu tiền tố cần `O(n)` số. Python còn giữ câu trả lời dưới dạng chuỗi; C++ của ví dụ không giữ toàn bộ q kết quả.

Cộng trực tiếp từng phần tử cho mỗi truy vấn cần thời gian theo tổng độ dài các đoạn, xấu nhất `O(nq)`. Bản trực tiếp hữu ích để đối chiếu dữ liệu nhỏ, không phù hợp để thay thế tiền tố ở các giới hạn lớn.

Các mã ở đây là nội dung hướng dẫn. Bài học không tuyên bố đã chạy chúng trên hai interpreter, đã đo bộ nhớ hay đã nhận Accepted. Người học cần tạo bằng chứng thực tế theo quy trình dưới đây.

## 8. Ghi lại đúng bằng chứng môi trường và kết quả

### 8.1. Mẫu nhật ký cho mỗi lần chạy

```text
Mã đề: CSES 1646
Mã ca học tập: luyen-de-theo-ma / truy vấn tĩnh
Ngôn ngữ và lựa chọn định nộp:
Compiler hoặc interpreter thực tế:
Chuẩn C++ hoặc phiên bản Python:
Lệnh biên dịch nếu có:
Lệnh chạy thực tế:
Phiên bản mã nguồn:
Tệp đầu vào đã dùng:
Đầu ra mong đợi:
Đầu ra thực tế:
Kết quả so sánh:
Giới hạn và cách đo bộ nhớ tối đa:
Thời gian và phạm vi đo:
Verdict thực tế nếu đã nộp:
Khác biệt đã biết với môi trường chấm:
```

Một trường chưa đo thì để trạng thái chưa đo. Bộ nhớ ước lượng từ số phần tử khác với đỉnh bộ nhớ quan sát bằng công cụ. Giới hạn bộ nhớ của đề lại là một đại lượng khác; không dùng ba số này thay thế nhau.

Nếu nhận lỗi đầu tiên, ghi nguyên nhân đã xác nhận và quyết định cần thử lại. Ví dụ, “prefix dùng int nên tổng ba phần tử vượt miền 32 bit” cụ thể hơn “C++ lỗi số lớn”.

### 8.2. Chạy cùng chính dữ liệu

Lưu ca đã cho và để cả C++ lẫn Python đọc cùng dữ liệu, không tự gõ lại hai bản có thể lệch. So sánh mỗi chương trình với kết quả tự tính, rồi so sánh giữa hai chương trình.

Hai chương trình đồng ý chưa chứng minh đúng nếu cả hai dùng cùng một công thức sai. Bản cộng trực tiếp trên ca nhỏ hoặc bảng tính tay tạo một căn cứ độc lập cho tổng tiền tố.

Mỗi ca của đề này là một đầu vào độc lập. Muốn kiểm tra nhiều ca liên tiếp, công cụ cục bộ cần chạy lời giải cho từng ca theo hợp đồng; không dán nhiều bộ vào một lần chạy rồi tự cho rằng tệp nộp phải hiểu số bộ không tồn tại trong đề.

### 8.3. Kiểm tra lớn sau khi đã đúng ca nhỏ

Ở dữ liệu lớn, ghi riêng phần đọc và xử lý nếu đang điều tra hiệu năng, đồng thời biết phép đo toàn chương trình gồm những phần nào. Nếu dùng log hoặc bộ kiểm tra bổ sung, không gán thời gian của bản đó cho cấu hình nộp mà không nói rõ khác biệt.

Lưu n, q, dạng truy vấn và cách sinh dữ liệu. Các truy vấn một phần tử không tạo cùng công việc cho bản duyệt trực tiếp như các truy vấn toàn dãy.

Bộ nhớ tối đa cần đo bằng công cụ phù hợp với môi trường. Mức quan sát trên máy cá nhân là bằng chứng của máy đó, chưa bảo đảm hệ thống chấm ghi nhận đúng cùng con số.

## 9. Khi hai môi trường cho kết quả khác nhau

### 9.1. Lỗi ở biên dịch hoặc phân tích cú pháp

Kiểm tra chuẩn, phiên bản, tên ngôn ngữ được chọn, phần mở rộng compiler và thư viện. Đọc thông báo đầu tiên có ý nghĩa thay vì đổi ngẫu nhiên tùy chọn.

Nếu mã dùng một tính năng ngoài mức đích, chọn viết lại hoặc chọn đúng lựa chọn được hỗ trợ. Không sửa thuật toán số học chỉ vì một lỗi cú pháp thuộc phiên bản.

### 9.2. Cùng chạy được nhưng khác đáp án

Xác nhận đầu vào, phiên bản mã và cách thu stdout giống nhau. Sau đó kiểm tra:

- Kiểu số, biểu thức trung gian và tràn số có dấu trong C++.
- Quy tắc chia nguyên hoặc lấy dư nếu bài có số âm.
- Thứ tự duyệt của cấu trúc dữ liệu có đang bị dùng như một bảo đảm không có không.
- Dữ liệu ngoài mảng, biến chưa khởi tạo hoặc trạng thái cũ.
- Khác biệt do đọc theo dòng hay token.

Nếu đổi mức tối ưu làm kết quả thay đổi, không kết luận ngay rằng tối ưu của compiler sai. Trước hết tìm hành vi không xác định hoặc các giả thiết không được ngôn ngữ bảo đảm trong mã.

### 9.3. Cùng đúng nhưng khác tài nguyên

Xem thuật toán và thao tác thực tế trước khi đổi ngôn ngữ. Cùng `O(n+q)` vẫn có các hệ số về bộ đệm, đối tượng số, chuỗi kết quả và cấp phát khác nhau.

Nếu đang dùng `O(nq)`, đổi compiler hoặc interpreter không xóa quy mô công việc đó. Với truy vấn tĩnh, chuyển sang tổng tiền tố giải quyết nguồn chi phí chính rõ ràng hơn việc chỉ thử nhiều phiên bản công cụ.

Nếu độ phức tạp đã phù hợp và một cấu hình sát giới hạn, đo đúng bản, dữ liệu và môi trường được chọn rồi điều chỉnh phần có bằng chứng là tốn kém. Không tuyên bố một interpreter luôn tốt hơn chỉ từ một ca nhỏ.

## 10. Bài tập tự đối chiếu

1. C++17 và g++ 13.3.0 có mô tả cùng một loại thông tin không?
2. Vì sao chạy `python --version` ở terminal chưa chắc mô tả interpreter mà nút Run của IDE đang dùng?
3. Nếu một bài chỉ cho một bộ dữ liệu, việc template tự đọc số đầu là testCases gây lỗi thuộc môi trường hay hợp đồng đầu vào?
4. Với ca truy vấn tĩnh đã cho, tổng nào đầu tiên vượt số nguyên có dấu 32 bit khi xây tiền tố?
5. Khai báo answer là long long có sửa được một prefix đã lưu và cộng bằng int không?
6. Hai chương trình C++ và Python in cùng kết quả có đủ thay thế đối chiếu bằng phép cộng trực tiếp trên ca nhỏ không?
7. Khi chưa đo bộ nhớ, có nên điền giới hạn 512 MB của đề vào trường “bộ nhớ tối đa thực tế” không?
8. Vì sao một lần Accepted không nên bị ghi vào nhật ký nếu bạn mới chỉ chạy cục bộ và so được đáp án?

### Gợi ý đối chiếu

1. Không. C++17 là mức chuẩn ngôn ngữ; g++ 13.3.0 là compiler và phiên bản cụ thể.
2. IDE có thể dùng môi trường ảo hoặc đường dẫn khác. Cần kiểm tra cấu hình thực thi thật của nó.
3. Đó là lỗi đọc mô hình đầu vào. Compiler hoặc interpreter hoạt động đúng vẫn không sửa cách hiểu sai ấy.
4. Tiền tố ba phần tử đầu bằng `3 000 000 000`.
5. Không. Dữ liệu và phép cộng sai xảy ra trước khi giá trị được gán sang biến answer.
6. Không. Chúng có thể cùng chứa một lỗi công thức hoặc chỉ số; cần căn cứ độc lập.
7. Không. Hạn mức đề, ước lượng và đỉnh quan sát là ba thông tin khác nhau.
8. Accepted là verdict thực tế của hệ thống chấm; so đúng một ca cục bộ chỉ là bằng chứng ở phạm vi ca và cấu hình đã chạy.

Chốt môi trường bằng những thông tin có thể kiểm tra và lưu lại lệnh thật đã dùng. Sau đó kiểm chứng cùng dữ liệu ở cấu hình định nộp, tách rõ tính tương thích, tính đúng và hiệu năng. Nhờ vậy, khi có lỗi, bạn biết cần sửa môi trường, mô hình, thuật toán hay cài đặt thay vì đổi phiên bản công cụ theo phỏng đoán.