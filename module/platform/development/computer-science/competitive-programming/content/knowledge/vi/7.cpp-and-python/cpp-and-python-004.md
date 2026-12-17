# Dùng tổng tiền tố để kiểm tra tràn số trong C++ và chi phí số nguyên lớn trong Python

Tổng tiền tố là một ví dụ ngắn nhưng đủ để thấy hai đặc điểm quan trọng của lập trình thi đấu: **kết quả trung gian có thể lớn hơn từng phần tử đầu vào**, và **mô hình số nguyên của ngôn ngữ ảnh hưởng tới cả tính đúng lẫn tài nguyên**.

Trong C++, dùng một kiểu máy không đủ miền có thể làm phép cộng sai trước khi bạn kịp in kết quả. Trong Python, int không bị giới hạn cố định ở 32 hoặc 64 bit theo cách ấy, nhưng giá trị càng dài có thể cần nhiều công việc và bộ nhớ hơn.

Bài học dùng nhánh truy vấn tĩnh của tình huống `luyen-de-theo-ma`. Bạn sẽ xây tổng tiền tố cho cùng một đầu vào bằng C++ và Python, tự xác nhận kết quả, phân tích giá trị lớn nhất và thiết kế phép kiểm tra phân biệt tràn số với chi phí của số nguyên lớn.

## 1. Bài toán chung và ca thực hành

### 1.1. Truy vấn tổng đoạn tĩnh

Cho n số nguyên và q truy vấn. Mỗi truy vấn `(l,r)` cần tổng các phần tử từ l đến r, **đánh số từ 1 và tính cả hai đầu**. Dãy không thay đổi trong suốt các truy vấn.

Nhánh thực hành dùng [CSES 1646 — Static Range Sum Queries](https://cses.fi/problemset/task/1646). Trang đề cho n, q tối đa 200 000, phần tử dương không vượt `10⁹` và yêu cầu in một kết quả cho mỗi truy vấn. Đọc lại định dạng, giới hạn và lựa chọn ngôn ngữ ở trang đề trước khi nộp; không dùng giới hạn của một bài khác chỉ vì cùng có truy vấn tổng. [Nguồn: CSES 1646](https://cses.fi/problemset/task/1646).

Ca dưới đây do tình huống học tập cung cấp để kiểm tra cục bộ, không phải ví dụ mẫu của trang đề:

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Đầu vào có đúng một bộ. Dòng đầu là n và q, không có số lượng test ở đầu.

### 1.2. Đề nghị tự làm trước khi xem đối chiếu

Với mỗi truy vấn:

1. Viết các vị trí được lấy.
2. Cộng trực tiếp các phần tử.
3. Xây bảng tổng tiền tố và tính lại bằng hiệu hai tiền tố.
4. Đánh dấu giá trị đầu tiên không vừa số nguyên có dấu 32 bit.

Phần đối chiếu bên dưới tách khỏi đầu vào để bạn có thể tự tính trước. Không dùng chính một chương trình đang bị nghi tràn làm nguồn duy nhất của đáp án mong đợi.

### 1.3. Bảng tự đối chiếu

Đặt `prefix[0] = 0`. Các tiền tố là:

| i | a[i] nếu có | prefix[i] |
|---:|---:|---:|
| 0 | Không có phần tử | 0 |
| 1 | 1.000.000.000 | 1.000.000.000 |
| 2 | 1.000.000.000 | 2.000.000.000 |
| 3 | 1.000.000.000 | 3.000.000.000 |
| 4 | 7 | 3.000.000.007 |
| 5 | 2 | 3.000.000.009 |

Đầu ra chính xác cần in, không có dấu phân cách hàng nghìn:

```text
1000000000
2
3000000000
2000000009
```

Hai truy vấn một phần tử kiểm tra đầu và cuối dãy. Truy vấn `[1,3]` kiểm tra tổng lớn. Truy vấn `[2,5]` kiểm tra phép trừ một tiền tố khác 0.

Các dòng là bốn câu trả lời độc lập theo thứ tự truy vấn; không cộng chúng thành một tổng cuối.

## 2. Tổng tiền tố tính đúng điều gì?

Định nghĩa:

```text
prefix[0] = 0
prefix[i] = a[1] + a[2] + ... + a[i].
```

Công thức xây dựng:

```text
prefix[i] = prefix[i−1] + a[i].
```

Với `1 ≤ l ≤ r ≤ n`:

```text
sum(l,r) = prefix[r] − prefix[l−1].
```

Tiền tố bên phải chứa mọi phần tử từ 1 đến r. Trừ tổng từ 1 đến l−1 loại đúng những phần tử trước l, để lại đoạn cần hỏi.

Bất biến xây bảng là: sau khi xử lý i phần tử, prefix[i] bằng tổng đúng i phần tử đầu. Nó đúng tại i = 0 và được giữ bởi phép cộng thêm phần tử thứ i.

Lập luận toán học giả định các phép cộng và trừ là chính xác. Chuyển nó sang chương trình đòi hỏi kiểu và phép tính thực tế bảo toàn các giá trị ấy.

## 3. C++: từng phần tử vừa int nhưng tiền tố không vừa

### 3.1. Tính cận trước khi chọn kiểu

Nếu n không vượt 200 000 và mỗi phần tử không vượt `10⁹`, tiền tố lớn nhất không vượt:

```text
200 000 × 1 000 000 000 = 200 000 000 000 000 = 2 × 10¹⁴.
```

Trong môi trường int 32 bit thông dụng, số nguyên có dấu lớn nhất là `2 147 483 647`. Vì vậy:

- Mỗi phần tử của ca thực hành vừa kiểu này.
- Tiền tố hai phần tử đầu là hai tỷ, vẫn vừa.
- Tiền tố thứ ba là ba tỷ, không vừa.

Đó là vị trí đầu tiên làm lộ lỗi dùng int cho bảng tiền tố trong ca đã giao. Không cần dữ liệu n tối đa để phát hiện vấn đề.

`long long` có miền đủ để chứa cận `2 × 10¹⁴`. Với môi trường 64 bit có dấu thông dụng, cận dương của nó khoảng `9,22 × 10¹⁸`.

### 3.2. Kiểu của biến cuối không sửa dữ liệu đã tính sai

```cpp
vector<int> prefix(n + 1, 0);
// ... cộng dữ liệu vào prefix ...
long long answer = prefix[right] - prefix[left - 1];
```

Đổi answer thành long long là quá muộn. Các tiền tố đã được lưu bằng kiểu nhỏ; phép toán xây chúng không bảo toàn giá trị cần có.

Ngay cả khi bảng đích rộng, cần xem kiểu toán hạng:

```cpp
int first = 1000000000;
int second = 1000000000;
int third = 1000000000;
long long sum = first + second + third;  // Phép cộng int có thể vượt miền.
```

Có thể chuyển kiểu trước:

```cpp
long long sum = 1LL * first + second + third;
```

hoặc dùng các biến đầu vào và biến tổng kiểu long long. Điểm quyết định là kiểu của biểu thức trước khi gán, không chỉ kiểu biến nhận.

Một ép kiểu bên ngoài như `static_cast<long long>(first+second+third)` vẫn yêu cầu tính tổng bên trong trước; nó không khôi phục một phép tính đã vượt miền.

### 3.3. Không dự đoán tràn có dấu như một đáp án cố định

Trong C++, tràn số nguyên có dấu là hành vi không xác định. Không viết một bảng “kết quả sai chắc chắn sẽ là số âm X” rồi coi đó là quy luật chung.

Một lần chạy có thể cho biểu hiện dễ thấy, nhưng công cụ biên dịch và tùy chọn tối ưu có thể ảnh hưởng biểu hiện khi chương trình đã có hành vi không được bảo đảm. Cách sửa là chọn miền biểu diễn đủ hoặc kiểm tra trước phép toán, không tìm cấu hình tình cờ cho kết quả mong muốn.

Đổi sang số không dấu cũng không tự giải quyết bài: miền vẫn hữu hạn và phép toán theo mô-đun của kiểu không nhất thiết bằng tổng chính xác đề yêu cầu.

### 3.4. Cộng dồn bằng thư viện cũng cần kiểu khởi tạo đúng

Nếu dùng `std::accumulate`, giá trị khởi tạo tham gia quyết định kiểu của tổng:

```cpp
long long total = accumulate(values.begin(), values.end(), 0);
```

Với tổng cần long long, dùng:

```cpp
long long total = accumulate(values.begin(), values.end(), 0LL);
```

Bài tổng tiền tố không bắt buộc dùng accumulate. Ví dụ này nhắc rằng kiểm tra kiểu phải bao gồm hàm thư viện, không chỉ biểu thức cộng viết trực tiếp.

## 4. Cài đặt C++17 bảo toàn cận số học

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

    for (int query = 0; query < q; ++query) {
        int left, right;
        cin >> left >> right;
        long long answer = prefix[right] - prefix[left - 1];
        cout << answer << '\n';
    }
    return 0;
}
```

Cả tiền tố lẫn giá trị đọc vào được cộng bằng kiểu đủ rộng. Chỉ số và số truy vấn có cận nhỏ, nên dùng int trên môi trường đã nêu.

Với dãy dương của đề, các tiền tố không giảm và đều trong `[0,2 × 10¹⁴]`. Hiệu đúng thứ tự cũng nằm trong miền đó. Không có phép cộng hoặc trừ trung gian nào cần lớn hơn cận đã chứng minh trong mã này.

Nếu một bài khác có số âm, công thức tiền tố vẫn đúng nhưng cần tính lại cận theo trị tuyệt đối, không dựa vào tính tăng của tiền tố. Nếu bài có cập nhật phần tử, bảng tĩnh phải được duy trì lại hoặc thay bằng cấu trúc phù hợp; đó là thay đổi thuật toán, không chỉ thay kiểu số.

## 5. Python: chính xác với số nguyên, nhưng không có chi phí vô hạn miễn phí

### 5.1. int không có một cận 64 bit cố định

Python mô tả số nguyên int có độ chính xác không giới hạn cố định theo kiểu máy. Do đó, khi các toán hạng đều là int, tổng ba số một tỷ được giữ chính xác mà không cần một tên kiểu long long riêng. Giới hạn thực tế vẫn đến từ tài nguyên và các thao tác được yêu cầu. [Nguồn: Python — Numeric Types](https://docs.python.org/3/library/stdtypes.html#numeric-types-int-float-complex).

Không nên nói “Python không thể có vấn đề số học” từ đặc điểm này. Chuyển dữ liệu sang float, dùng một container số cố định của thư viện khác hoặc dùng phép chia không phù hợp có thể thay đổi mô hình tính toán.

Trong bài này, chỉ dùng cộng và trừ int nên không cần đổi sang float. Đổi sang float để “chạy nhanh hơn” cần một chứng minh khác về tính chính xác và hiệu năng, không phải một thay thế tự động.

### 5.2. Giá trị số khác với độ dài biểu diễn

Số bit cần biểu diễn độ lớn v tăng cỡ `log₂(v+1)`. Cận tổng `2 × 10¹⁴` cần không quá 48 bit cho độ lớn; giá trị ba tỷ trong ca nhỏ cần 32 bit cho độ lớn.

`bit_length()` cho biết số bit của độ lớn, không tính dấu hay các số 0 đầu. Nó không phải số byte thật của một đối tượng Python và cũng không trực tiếp là miền của một kiểu có dấu. [Nguồn: Python — int.bit_length](https://docs.python.org/3/library/stdtypes.html#int.bit_length).

Vì số nguyên có dấu 32 bit còn cần phân biệt dấu, một độ lớn cần 32 bit như ba tỷ không vừa miền dương của kiểu có dấu 32 bit. Không dùng số bit độ lớn để suy nhầm rằng “32 bit là vừa int có dấu”.

### 5.3. Chi phí tăng khi có nhiều khối biểu diễn

Một mô hình hữu ích cho số nguyên nhiều bit là chia nó thành các khối có số bit cố định. Cộng hoặc trừ có thể phải xử lý nhiều khối để tạo kết quả và truyền nhớ, thay vì luôn là một lệnh máy duy nhất.

Nếu các toán hạng có tối đa B bit, có thể dùng một cận theo B cho chi phí số học. Không khẳng định cùng một số nanô giây cho mọi phép cộng Python, cũng không cần gọi mọi tổng trong đề này là một số cực lớn về mặt tài nguyên.

Trong giới hạn của CSES 1646, các tiền tố chỉ dài tối đa 48 bit. Số khối cần thiết được chặn ở mức nhỏ; overhead của đối tượng, vòng lặp, đọc và xuất có thể quan trọng. Không thể kết luận TLE chỉ vì Python dùng số nguyên nhiều độ chính xác.

Nếu mở rộng thành đầu vào mỗi số có hàng nghìn hoặc hàng triệu bit, giả thiết “mỗi phép cộng là hằng” không còn mô tả đầy đủ bài toán theo độ dài bit.

### 5.4. Một mô hình chi phí rõ ràng hơn

Có n phép cộng để xây tiền tố và q phép trừ để trả lời. Nếu coi các số đều nằm trong một miền bit nhỏ đã chặn, mô tả thuật toán `O(n+q)` là hữu ích trong thực hành bài này.

Nếu giữ B là tham số biến thiên, phần số học có thể được mô tả bằng cận `O((n+q)B)` trong mô hình xử lý bit tuyến tính cho cộng và trừ. Bộ nhớ chứa độ lớn các tiền tố có cận `O(nB)` bit, chưa kể tham chiếu, đối tượng, input và output.

Đây là cách nêu rõ giả thiết phân tích, không phải cam kết về từng thuật toán nội bộ hay thời gian đo của mọi interpreter. Chuyển số từ và sang biểu diễn thập phân cũng là công việc riêng, chưa được tính chỉ bằng số phép cộng và trừ.

## 6. Cài đặt Python 3 cho cùng đầu vào

Dưới đây là bản đọc dãy trên dòng thứ hai và mỗi truy vấn trên một dòng như định dạng đề:

```python
import sys


def solve():
    read = sys.stdin.buffer.readline
    n, q = map(int, read().split())

    prefix = [0] * (n + 1)
    running = 0
    for i, value in enumerate(map(int, read().split()), start=1):
        running += value
        prefix[i] = running

    output = []
    for _ in range(q):
        left, right = map(int, read().split())
        output.append(str(prefix[right] - prefix[left - 1]))

    sys.stdout.write("\n".join(output) + "\n")


if __name__ == "__main__":
    solve()
```

Đề bảo đảm dòng dãy chứa đúng n số. Nếu dùng một bộ sinh cục bộ thay đổi cách xuống dòng, phải bảo đảm nó vẫn đúng hợp đồng hoặc dùng bộ đọc token phù hợp; không để lỗi đọc bị quy nhầm thành lỗi số nguyên lớn.

Bản này chỉ lưu tiền tố, không giữ thêm danh sách int của dãy. Tuy nhiên, thao tác split tạo các token tạm của dòng và output giữ các chuỗi kết quả. Chương trình còn có bộ nhớ ngoài danh sách prefix.

Không có dòng gỡ lỗi, thông tin interpreter hay số đo được ghi vào stdout của lời giải. Các phép đo và thông tin môi trường cần được thu riêng ở cấu hình cục bộ.

## 7. Bộ nhớ C++ và Python không thể tính bằng cùng một hệ số

### 7.1. Mảng số cố định trong C++

Nếu long long chiếm 8 byte, `n+1` phần tử ở n = 200 000 cần:

```text
200001 × 8 = 1 600 008 byte
```

cho vùng phần tử tiền tố. Đó chưa phải bộ nhớ tổng của cả quá trình chạy, nhưng là một dự toán trực tiếp cho cấu trúc chính.

Với vector, còn phải xét dung lượng được giữ và đối tượng quản lý. Bản tạo đúng kích thước trong ví dụ không tạo thêm một mảng gốc cùng n giá trị.

### 7.2. Danh sách và đối tượng số trong Python

Một list thông thường giữ các tham chiếu tới đối tượng; các số nguyên không phải đơn giản là mỗi giá trị chiếm đúng 8 byte liên tiếp như vector long long. Các giá trị mới của running được lưu lại trong prefix, nên nhiều đối tượng số cùng tồn tại.

Độ lớn số, thông tin quản lý đối tượng, vùng chứa tham chiếu và các cấu trúc tạm đều có thể ảnh hưởng bộ nhớ. Số byte cụ thể phụ thuộc implementation và phiên bản; không dùng một con số cố định đo trên CPython để khẳng định cho mọi PyPy hoặc mọi nền tảng.

`prefix = [0] * (n+1)` ban đầu tạo nhiều vị trí tham chiếu tới giá trị 0; các phép gán sau thay từng vị trí bằng tiền tố cần có. Không suy rằng mọi vị trí đã có ngay một đối tượng số độc lập cùng kích thước như tiền tố cuối.

### 7.3. Đo kích thước đối tượng không đồng nghĩa đo bộ nhớ đỉnh

Trong môi trường hỗ trợ, `sys.getsizeof(x)` trả kích thước trực tiếp được tính cho đối tượng x; với một list, nó không tự cộng đệ quy các đối tượng được tham chiếu. Thông tin biểu diễn số có thể xem qua `sys.int_info`; các số đo cụ thể cần gắn với interpreter đang dùng. [Nguồn: Python — sys.getsizeof](https://docs.python.org/3/library/sys.html#sys.getsizeof), [sys.int_info](https://docs.python.org/3/library/sys.html#sys.int_info).

Một chương trình chẩn đoán riêng có thể quan sát:

```python
import sys

print(sys.version)
print(sys.implementation.name)
print(sys.int_info)

values = [0, 10**9, 3 * 10**9, 2 * 10**14, 1 << 1024]
for value in values:
    print(value.bit_length(), sys.getsizeof(value))
```

Chỉ dùng phép đo kích thước này ở implementation có hỗ trợ phù hợp; một implementation khác có thể không cung cấp cùng ý nghĩa hoặc cách đo. Không đưa đoạn chẩn đoán vào mã nộp.

Danh sách values trên là công cụ khám phá biểu diễn, không phải một đầu vào hợp lệ của CSES 1646 vì có giá trị vượt giới hạn đề. Các kết quả kích thước phải được đo thật, không điền sẵn một bảng byte được đoán.

Bộ nhớ đỉnh toàn tiến trình còn có interpreter, cấp phát, token input, output và cấu trúc khác. Muốn ghi bộ nhớ tối đa vào nhật ký thực hành, dùng công cụ đo phù hợp và nói rõ chỉ số đang ghi, thay vì gọi kích thước nông của prefix là bộ nhớ toàn chương trình.

## 8. Đối chiếu với cộng trực tiếp trên dữ liệu nhỏ

### 8.1. Dùng một cách tính bám sát định nghĩa

Lời giải đối chứng cho một truy vấn nhỏ có thể viết:

```python
def direct_sum(values, left, right):
    total = 0
    for index in range(left - 1, right):
        total += values[index]
    return total
```

Hàm nhận left, right theo chỉ số từ 1 và tính cả hai đầu. Nó không dùng công thức hiệu tiền tố, nên giúp tìm một số lỗi chỉ số trong bản nhanh.

Thời gian cho mỗi truy vấn theo độ dài đoạn. Khi n và q lớn, tổng có thể là `O(nq)`. Chỉ dùng nó để đối chiếu ca nhỏ, không tạo thêm hàng chục tỷ phép cộng ở dữ liệu lớn.

### 8.2. Mỗi nguồn đối chiếu có giới hạn

Python int là công cụ thuận tiện để tính kết quả nguyên chính xác cho ca nhỏ, nhưng bản đối chứng vẫn có thể dùng sai đoạn. Tính tay một vài ca để xác nhận chính hàm đối chứng.

C++ và Python cùng trả một đáp án không tự chứng minh đúng nếu cả hai dùng `prefix[left]` thay vì `prefix[left−1]`. Vì vậy, ca đã giao gồm truy vấn ở đầu, cuối, một phần tử và đoạn dài để phân biệt nhiều lỗi.

Khi lệch, lưu chỉ số truy vấn sai đầu tiên, phạm vi truy vấn, hai tiền tố liên quan và tổng trực tiếp. Nếu phần tử thứ ba đã làm prefix C++ sai, hãy sửa kiểu trước khi xem phần truy vấn sau.

### 8.3. Không tạo lỗi có dấu để dựa vào một biểu hiện cụ thể

Bạn có thể nhận diện từ cận rằng một phiên bản dùng int không đủ. Không cần khẳng định chương trình sai ấy sẽ in đúng một chuỗi số cố định.

Nếu chạy công cụ kiểm tra hành vi không xác định ở môi trường cục bộ, kết quả có thể giúp phát hiện ca tràn đã thực thi. Nó không thay thế chứng minh miền số, và thời gian của bản có kiểm tra không tự là thời gian bản nộp.

## 9. Tách kiểm tra tính đúng khỏi đo chi phí số lớn

### 9.1. Thí nghiệm trong miền của đề

Với dữ liệu hợp lệ, thay đổi n, q, quy mô giá trị và dạng truy vấn, rồi ghi:

- Compiler hoặc interpreter và phiên bản.
- Lệnh biên dịch, lệnh chạy thực tế.
- Tệp đầu vào dùng chung giữa hai ngôn ngữ.
- Kết quả mong đợi và kết quả quan sát.
- Thời gian đọc, thời gian xử lý nếu được đo riêng.
- Thời gian toàn chương trình và bộ nhớ tối đa nếu công cụ có cung cấp.

Ở miền tối đa, dãy toàn `10⁹` tạo tiền tố n phần tử bằng `n × 10⁹`. Các truy vấn `[1,n]`, `[1,1]`, `[n,n]` có kết quả tính trực tiếp bằng công thức. Không cần chạy bản duyệt trực tiếp cho mọi truy vấn lớn để có căn cứ ở các ca ấy.

Tính đúng đạt ở ca nhỏ không tự bảo đảm tài nguyên. Ngược lại, chạy rất nhanh nhưng trả ba tỷ thành một giá trị khác vẫn là sai.

### 9.2. Thí nghiệm riêng với số có rất nhiều bit

Nếu muốn quan sát chi phí số nguyên lớn, có thể tạo một bài đo riêng với cùng n, q và cùng danh sách chỉ số, nhưng thay đổi số bit B của các giá trị.

Một thiết kế có chủ đích:

1. Chọn các mức B vừa sức máy và tăng dần.
2. Tạo các số cỡ `2ᴮ`, không tạo dữ liệu quá lớn không cần thiết.
3. Chuẩn bị dữ liệu trước khoảng đo phần cộng, trừ.
4. Tính tổng tiền tố và các truy vấn cố định.
5. Sử dụng và kiểm tra kết quả; không chỉ tạo một vòng lặp không biết đã làm gì.
6. Ghi riêng chi phí tạo dữ liệu, tính toán và chuyển kết quả sang văn bản nếu đang đo chúng.

Đây là thí nghiệm ngoài miền của đề, không phải bộ kiểm thử hợp lệ để bác bỏ lời giải chỉ cam kết phần tử đến `10⁹`. Nó giúp tìm hiểu mô hình chi phí khi B thật sự tăng.

### 9.3. Không lẫn thời gian in số lớn với thời gian cộng

Chuyển một số rất dài sang chữ số thập phân và ghi nó ra thiết bị có thể tốn đáng kể. Một số interpreter còn có cơ chế giới hạn hoặc kiểm soát việc chuyển những chuỗi số quá dài; cần đọc cấu hình môi trường khi thí nghiệm tới mức ấy.

Không tắt các kiểm soát một cách tùy tiện chỉ để làm một benchmark không rõ mục tiêu. Nếu muốn đo cộng và trừ, tránh in mọi tiền tố khổng lồ trong vùng đo, nhưng vẫn kiểm tra kết quả ở một bước phù hợp.

Nếu đo toàn chương trình xử lý số thập phân lớn, cần tính cả đọc và xuất. Hai phạm vi đo trả lời hai câu hỏi khác nhau.

### 9.4. Diễn giải kết quả đúng mức

Một phép đo cho thấy thời gian tăng theo B hỗ trợ nhận xét rằng phép toán không có chi phí hằng trên mọi độ lớn. Nó không xác định chính xác thuật toán nội bộ của mọi phiên bản Python.

Trong CSES 1646, B đã nhỏ và có cận rõ; khác biệt giữa C++ và Python còn đến từ mô hình thực thi, container và input/output. Không quy toàn bộ chênh lệch cho số nguyên lớn khi chưa có phép đo tách các phần liên quan.

Bài học không cung cấp benchmark đã chạy. Người học phải ghi kết quả thật, không thay dữ liệu quan sát bằng các con số dự đoán rồi gọi là số đo.

## 10. Nhật ký và quyết định sau mỗi lần sai

Một bản ghi ngắn cho ca thực hành:

```text
Mã: luyen-de-theo-ma / CSES 1646 / tổng tiền tố
Phiên bản mã:
Môi trường và lệnh chạy:
Ca đầu vào đã lưu:
Truy vấn sai đầu tiên, nếu có:
Tiền tố mong đợi tại vị trí liên quan:
Tiền tố quan sát:
Nguyên nhân đã xác nhận:
Thay đổi cần thực hiện:
Kết quả chạy lại:
Thời gian đọc, xử lý và bộ nhớ nếu đã đo:
Verdict thật nếu đã nộp:
```

Ví dụ quyết định có căn cứ: “Đổi bảng prefix và phép cộng sang long long vì tiền tố thứ ba vượt int 32 bit; chạy lại bốn truy vấn và các ca biên”. Quyết định “đổi mọi kiểu vì C++ hay sai” không nêu được nguyên nhân và có thể làm bộ nhớ tăng không cần thiết.

Trong Python, nếu kết quả đúng nhưng bộ nhớ cao, kiểm tra bản sao dữ liệu, list token, prefix và chuỗi output trước khi kết luận phải đổi thuật toán. Nếu thời gian quá lớn, xem cả số truy vấn và công thức đang dùng; tổng trực tiếp lặp lại không biến thành tuyến tính nhờ số nguyên chính xác.

Chạy nhiều ca độc lập liên tiếp bằng công cụ cục bộ hoặc hàm giải thích hợp giúp phát hiện trạng thái cũ. Tuy nhiên, tệp nộp CSES 1646 vẫn đọc một bộ theo định dạng chính thức, không tự thêm số test vào dữ liệu.

## 11. Bài tập tự đối chiếu

1. Vì sao ca chỉ có ba phần tử một tỷ đã đủ để phát hiện việc dùng int 32 bit cho tiền tố?
2. Với bốn truy vấn đã giao, vì sao cần kiểm tra cả `[1,3]` và `[2,5]` thay vì chỉ một truy vấn toàn dãy?
3. Viết lại tổng ba biến int sao cho phép cộng được thực hiện bằng long long ngay từ đầu.
4. Python int chính xác với tổng lớn có nghĩa mỗi phép cộng luôn là một thao tác hằng theo số bit không?
5. `value.bit_length()` có phải số byte đối tượng Python chiếm trong bộ nhớ không?
6. `sys.getsizeof(prefix)` có tự bao gồm mọi đối tượng số mà list tham chiếu tới không?
7. Vì sao thí nghiệm với số có 10 000 bit không thể dùng làm phản ví dụ tài nguyên cho đề chỉ cho phần tử đến `10⁹`?
8. Nếu C++ và Python cùng in sai truy vấn `[2,5]` theo cùng một cách, cần đối chiếu gì trước khi đổ lỗi cho môi trường?

### Gợi ý đối chiếu

1. Ba tỷ vượt `2 147 483 647`, còn từng phần tử một tỷ vẫn vừa. Nó tách rõ miền phần tử và miền tổng.
2. `[1,3]` cho thấy tổng lớn và prefix[0]; `[2,5]` còn kiểm tra trừ prefix trước một đầu trái lớn hơn 1.
3. Chẳng hạn `long long sum = 1LL * first + second + third;`, với cận tổng vừa long long.
4. Không. Chi phí xử lý có thể tăng theo số khối hoặc số bit của toán hạng. Trong đề này, độ dài lại có cận nhỏ rõ ràng.
5. Không. Nó chỉ đo số bit của độ lớn số nguyên, không gồm cấu trúc đối tượng hay phần quản lý.
6. Không. Đó là kích thước trực tiếp của đối tượng list theo công cụ, không phải phép đo bộ nhớ đỉnh toàn chương trình.
7. Dữ liệu ấy ngoài miền bài. Nó là thí nghiệm riêng về số nguyên lớn, không bác bỏ bảo đảm chỉ áp dụng cho miền nhỏ hơn.
8. Dùng cộng trực tiếp theo vị trí để xác nhận công thức và quy ước chỉ số, rồi xem các tiền tố liên quan. Hai chương trình có thể cùng chứa một lỗi mô hình.

Từ cùng một bảng tổng tiền tố, hãy rút ra hai kết luận riêng: C++ cần miền biểu diễn đủ cho mọi phép tính, còn Python cần một mô hình chi phí phù hợp với độ dài số và cách lưu. Giữ cả hai kết luận trong kế hoạch giúp lời giải vừa đúng giá trị vừa có cơ sở về thời gian, bộ nhớ.