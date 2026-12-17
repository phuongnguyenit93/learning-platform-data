# So sánh đọc theo dòng với bộ đệm trong C++ và Python trên cùng dữ liệu nhiều truy vấn

Khi một bài có hàng trăm nghìn truy vấn, cách đọc dữ liệu có thể ảnh hưởng đáng kể đến thời gian và bộ nhớ. Tuy nhiên, “đọc theo dòng” và “đọc có bộ đệm” không phải hai khái niệm đối lập: một hàm đọc từng dòng vẫn có thể sử dụng bộ đệm ở tầng dưới.

Muốn so sánh C++ và Python có ý nghĩa, cần giữ nguyên dữ liệu, thuật toán, kiểu truy vấn và nội dung kết quả. Nếu một bản dùng tổng tiền tố còn bản kia cộng lại từng đoạn, phép đo chủ yếu phản ánh khác biệt thuật toán, không trả lời câu hỏi về nhập dữ liệu.

Bài học dùng nhánh **Truy vấn tĩnh và động** của tình huống thực hành `luyen-de-theo-ma`: bắt đầu với CSES 1646, sau đó chuyển sang CSES 1648. Các ca trong bài là dữ liệu tự kiểm tra, không phải báo cáo đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 1. Làm rõ các cách đọc trước khi đo

Có thể phân biệt ba quyết định độc lập:

1. Đọc dữ liệu từ nguồn theo khối hay lấy từng đơn vị qua một giao diện thư viện?
2. Chia nội dung theo dòng hay theo token khoảng trắng?
3. Giữ toàn bộ dữ liệu trong bộ nhớ hay xử lý lần lượt rồi bỏ phần đã dùng?

Ví dụ:

| Cách đọc | Giao diện nhìn từ chương trình | Phần dữ liệu giữ lại |
|---|---|---|
| C++ `cin >> x` | Đọc token có định dạng | Luồng có bộ đệm; không cần giữ mọi token |
| C++ `getline` rồi `istringstream` | Đọc dòng, phân tích token trong dòng | Dòng hiện tại và dữ liệu thuật toán |
| Python `input()` | Đọc một dòng văn bản | Dòng hiện tại và dữ liệu đã lưu |
| Python `sys.stdin.buffer.readline()` | Đọc một dòng dạng byte | Dòng hiện tại và dữ liệu đã lưu |
| Python `sys.stdin.buffer.read().split()` | Đọc toàn bộ, tách mọi token | Danh sách token của toàn đầu vào |

Không thể suy ra rằng mỗi lần gọi `input()`, `readline()` hoặc `cin >> x` đều gây đúng một lần đọc hệ điều hành. Cần đo chương trình thực tế, không đánh giá chỉ bằng số lần xuất hiện tên hàm trong mã.

## 2. Cùng một bài toán để so sánh: truy vấn tổng đoạn tĩnh

[CSES 1646 — Static Range Sum Queries](https://cses.fi/problemset/task/1646) cho một mảng và các truy vấn tổng trên đoạn đóng `[L, R]`, dùng vị trí từ `1`. Trang đề quy định `n, q ≤ 200000`, giá trị ban đầu không quá `10⁹`; tại thời điểm đối chiếu, trang hiển thị giới hạn `1.00 s` và `512 MB`. Trước khi nộp thực tế, đọc lại trang đề và lựa chọn ngôn ngữ của hệ thống chấm. [Nguồn đề chính thức](https://cses.fi/problemset/task/1646).

Dùng tổng tiền tố:

```text
prefix[0] = 0
prefix[i] = prefix[i - 1] + a[i]
answer(L, R) = prefix[R] - prefix[L - 1]
```

Xây dựng mất `O(n)`, mỗi truy vấn mất `O(1)`, tổng thời gian thuật toán là `O(n + q)`. Đây là phần phải giữ giống nhau trong các phiên bản đọc khác nhau.

Với giá trị dương và giới hạn trên, tổng lớn nhất không vượt:

```text
200000 × 1000000000 = 200000000000000
```

C++ cần một kiểu đủ chứa tổng, chẳng hạn `long long`. Python dùng số nguyên có độ chính xác tùy độ lớn, nhưng vẫn có chi phí lưu đối tượng và thực hiện phép toán; không nên từ đó suy ra mọi cách đọc của Python đều có cùng bộ nhớ.

## 3. Ca thực hành bắt buộc: chỉ số và tổng vượt 32 bit

Dùng đúng đầu vào sau cho mọi phiên bản:

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Tự tính từng đáp án trước khi chạy. Đầu ra phải là:

```text
1000000000
2
3000000000
2000000009
```

Dấu chấm phân nhóm như `3.000.000.000` có thể dùng trong diễn giải, nhưng đầu ra của bài là chữ số liên tiếp như `3000000000`, không thêm dấu phân nhóm.

Bốn truy vấn kiểm tra các điểm khác nhau:

| Truy vấn | Điều muốn kiểm tra |
|---|---|
| `[1, 1]` | Cơ sở đầu mảng và `prefix[0]` |
| `[5, 5]` | Phần tử cuối, đoạn một phần tử |
| `[1, 3]` | Tổng vượt miền số nguyên có dấu 32 bit |
| `[2, 5]` | Phép trừ tiền tố với cả hai đầu đoạn |

### 3.1. Biến nhận rộng chưa chắc làm phép cộng rộng

Trong C++:

```cpp
int x = 1000000000;
int y = 1000000000;
int z = 1000000000;
long long sum = x + y + z; // Phep cong duoc tinh theo int.
```

Đích nhận là `long long` không thay đổi kiểu của biểu thức bên phải. Phép cộng ở miền `int` có thể tràn trước khi gán.

Có thể đưa phép tính sang kiểu rộng ngay từ đầu:

```cpp
long long sum = 1LL * x + y + z;
```

Hoặc lưu giá trị đang cộng và tổng tiền tố bằng `long long`. Với công thức `prefix[i - 1] + value`, nếu `prefix` đã là `long long`, phép tính được thực hiện ở kiểu phù hợp theo các toán hạng đó.

Để đối chiếu ca nhỏ, tính lại mỗi truy vấn bằng một vòng cộng trực tiếp vào biến `long long`; trong Python có thể dùng phép cộng các phần tử của đoạn. Bản trực tiếp chỉ là đối chứng cho miền nhỏ, không thay bản `O(n + q)` trong phép đo lớn.

## 4. Phiên bản C++ đọc token qua luồng có bộ đệm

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
        int L, R;
        cin >> L >> R;
        cout << prefix[R] - prefix[L - 1] << '\n';
    }
}
```

Các quyết định liên quan nhập xuất:

- Tắt đồng bộ với hệ nhập xuất C trước khi bắt đầu đọc.
- Bỏ liên kết tự flush từ `cin` sang `cout`, phù hợp bài chấm theo lô này.
- Đọc token nên số dấu cách và việc xuống dòng giữa các số không ảnh hưởng cách tách trường.
- Dùng `'\n'`, tránh yêu cầu flush riêng sau mỗi kết quả.

Đây không phải một bộ đọc ký tự tự viết. Nó tận dụng luồng chuẩn với cấu hình phù hợp và giữ mã ngắn để kiểm tra.

## 5. Phiên bản C++ đọc từng dòng truy vấn

Để tạo một phép so sánh tập trung, có thể giữ nguyên phần đọc mảng và xây tổng tiền tố, chỉ thay phần đọc truy vấn bằng `getline` kết hợp `istringstream`.

Với định dạng mỗi truy vấn nằm trên một dòng và dòng mảng không chứa truy vấn đầu tiên:

```cpp
#include <limits>
#include <sstream>
#include <string>

// Sau khi da doc du n gia tri va xay prefix:
cin.ignore(numeric_limits<streamsize>::max(), '\n');

for (int i = 0; i < q; ++i) {
    string line;
    getline(cin, line);
    istringstream query(line);

    int L, R;
    query >> L >> R;
    cout << prefix[R] - prefix[L - 1] << '\n';
}
```

`ignore` ở đây bỏ phần còn lại của dòng chứa phần tử mảng cuối trước khi đọc dòng truy vấn tiếp theo. Không được chép nguyên cách này sang một định dạng cho phép truy vấn đầu nằm ngay sau mảng trên cùng dòng.

Phiên bản đọc dòng tạo và phân tích một luồng chuỗi cho mỗi truy vấn. Chi phí đó có thể đáng kể, nhưng mức chênh lệch phải được đo trong môi trường cụ thể. Đổi sang đọc dòng không tự làm nhập nhanh hơn hoặc chậm hơn theo một tỉ lệ cố định.

Cũng cần phân biệt hai thí nghiệm:

- **Chỉ thay cách đọc truy vấn:** phần mảng và thuật toán giống hệt nhau, giúp khoanh vùng chi phí ở `q` truy vấn.
- **Đọc mọi dòng bằng bộ phân tích riêng:** thay cả phần đầu và dòng mảng; đó là một phiên bản khác, cần ghi rõ trong nhật ký đo.

Không so hai thí nghiệm đó rồi gộp kết quả thành một kết luận mơ hồ về “đọc dòng”.

## 6. Python đọc từng dòng dạng byte

Định dạng chuẩn của ca thực hành đặt `n` giá trị mảng trên dòng thứ hai, rồi mỗi truy vấn trên một dòng. Có thể xử lý lần lượt:

```python
import sys


def main():
    source = sys.stdin.buffer
    n, q = map(int, source.readline().split())

    prefix = [0] * (n + 1)
    for i, value in enumerate(map(int, source.readline().split()), 1):
        prefix[i] = prefix[i - 1] + value

    output = []
    for _ in range(q):
        left, right = map(int, source.readline().split())
        output.append(str(prefix[right] - prefix[left - 1]))

    sys.stdout.write("\n".join(output))
    if output:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
```

`sys.stdin.buffer.readline()` trả về byte. `split()` tách token trắng và `int()` có thể chuyển token số dạng byte trực tiếp; không cần tự giải mã từng dòng thành văn bản để đọc các số ASCII này.

Phiên bản này không giữ mọi truy vấn đầu vào. Nó vẫn có bộ nhớ cho:

- Mảng tiền tố.
- Danh sách chuỗi kết quả.
- Dòng hiện tại và các token được tạo khi tách dòng.

Dòng mảng có `n` số nên phần tạm của chính dòng đó cũng có thể lớn. “Đọc từng dòng” không đồng nghĩa bộ nhớ đầu vào luôn chỉ vài byte.

### 6.1. Nếu dùng `input()` thì đang thay gì?

Có thể viết các phép đọc tương ứng bằng:

```python
n, q = map(int, input().split())
left, right = map(int, input().split())
```

`input()` làm việc với dòng văn bản và có cách xử lý dòng ở giao diện cao hơn. Nó vẫn dựa vào hệ nhập có bộ đệm ở tầng dưới; không gọi nó là “hoàn toàn không có bộ đệm”.

Nếu muốn so `input()` với `buffer.readline()`, giữ nguyên công thức tiền tố, cấu trúc vòng lặp và cách xuất. Nếu đồng thời thay cả thuật toán hoặc chuyển từ `print` mỗi truy vấn sang `join`, bạn đã thay nhiều yếu tố cùng lúc.

### 6.2. Ranh giới dòng là một phần của hợp đồng phiên bản này

Dòng xây `prefix` đang dựa trên việc cả mảng nằm trên một dòng. Nếu bạn muốn chấp nhận dữ liệu mà `n` số bị chia trên nhiều dòng, cần một bộ sinh token từ nhiều dòng hoặc một cách đọc khác.

Điều này không làm phiên bản sai với định dạng đã chọn. Nhưng khi tạo dữ liệu để so sánh, phải bảo đảm mọi phiên bản nhận đầu vào thuộc đúng hợp đồng của chúng, hoặc nâng chúng lên cùng một hợp đồng trước khi đo.

## 7. Python đọc toàn bộ rồi tách token

Một phiên bản không phụ thuộc ranh giới dòng giữa các token:

```python
import sys


def main():
    tokens = sys.stdin.buffer.read().split()
    iterator = iter(tokens)

    n = int(next(iterator))
    q = int(next(iterator))

    prefix = [0] * (n + 1)
    for i in range(1, n + 1):
        prefix[i] = prefix[i - 1] + int(next(iterator))

    output = []
    for _ in range(q):
        left = int(next(iterator))
        right = int(next(iterator))
        output.append(str(prefix[right] - prefix[left - 1]))

    sys.stdout.write("\n".join(output))
    if output:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
```

Lợi ích thực hành là mã lấy token nhất quán và ít lời gọi đọc từ mã Python. Chi phí là danh sách token của toàn bộ đầu vào còn sống trong lúc xử lý.

`read().split()` không chỉ tạo một mảng ký tự có kích thước đúng bằng tệp. Việc tách tạo cấu trúc danh sách và các đối tượng token; khi chuyển sang số nguyên và tạo kết quả, còn có các đối tượng khác. Bộ nhớ đỉnh cũng có thể bao gồm các vùng tạm trong quá trình tạo chúng.

Không nên tạo thêm `list(map(int, ...))` chỉ theo thói quen nếu không cần giữ mọi số. Tuy vậy, việc chuyển đổi lần lượt từ token byte cũng chưa làm biến mất danh sách token đang lưu.

Một số đầu vào lớn có thể làm cách đọc toàn bộ nhanh hơn trong môi trường cụ thể, nhưng bộ nhớ cao hơn cách đọc truy vấn lần lượt. Cần đo cả hai đại lượng, không chọn chỉ từ thời gian của một ca nhỏ.

## 8. So sánh đúng những gì đã thay đổi

| Yếu tố | C++ token | C++ dòng truy vấn | Python dòng byte | Python đọc toàn bộ |
|---|---|---|---|---|
| Phân tích truy vấn | `operator >>` | `istringstream` cho mỗi dòng | `readline().split()` | Lấy từ danh sách token |
| Giữ mọi token truy vấn | Không | Không | Không | Có |
| Ranh giới dòng truy vấn | Không cần cho tách token | Có ý nghĩa với mẫu đã viết | Có ý nghĩa với mẫu đã viết | Không cần cho tách token |
| Thuật toán tổng | Tổng tiền tố | Tổng tiền tố | Tổng tiền tố | Tổng tiền tố |
| Kiểu tổng | `long long` | `long long` | `int` Python | `int` Python |
| Đầu ra | Một kết quả mỗi truy vấn | Cùng kết quả | Cùng kết quả | Cùng kết quả |

Bảng mô tả thiết kế, không khẳng định thứ hạng tốc độ. Các phiên bản cũng có khác biệt tự nhiên về cách lưu số và chuỗi trong ngôn ngữ; đó là phần cần ghi nhận khi so C++ với Python.

Nếu mục tiêu là đo riêng phương thức đọc trong cùng ngôn ngữ, hãy giữ phần xuất giống nhau giữa các phiên bản của ngôn ngữ đó. Nếu mục tiêu là so toàn bộ bài nộp giữa hai ngôn ngữ, đo đầu cuối và ghi rõ toàn bộ cách cài đặt.

## 9. Mở rộng sang truy vấn động mà không đổi ý nghĩa phép gán

[CSES 1648 — Dynamic Range Sum Queries](https://cses.fi/problemset/task/1648) bổ sung thao tác gán giá trị tại một vị trí và truy vấn tổng đoạn. Dạng thao tác là `1 k u` để gán, `2 L R` để hỏi tổng; trang đề giới hạn `n, q ≤ 200000` và các giá trị không quá `10⁹`. Khi đối chiếu, trang cũng hiển thị `1.00 s`, `512 MB`; cần đọc lại trước lần nộp thực tế. [Nguồn đề chính thức](https://cses.fi/problemset/task/1648).

Dùng cùng mảng ban đầu:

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

Đầu ra phải là:

```text
3000000000
2000000004
4
17
```

Hai lần `1 2 4` là phép **gán cùng một giá trị**, không phải hai lần cộng `4`.

Với cây Fenwick hỗ trợ cộng tại một vị trí, chuyển phép gán thành:

```text
delta = new_value - current[k]
current[k] = new_value
fenwick.add(k, delta)
```

Lần gán thứ hai có `delta = 0`, nên tổng không đổi. Cần giữ cả giá trị hiện tại, không chỉ cây tổng.

Phần đọc Python theo dòng có thể có dạng:

```python
kind, first, second = map(int, source.readline().split())
if kind == 1:
    delta = second - current[first]
    current[first] = second
    fenwick_add(first, delta)
else:
    answer = fenwick_sum(second) - fenwick_sum(first - 1)
```

Các hàm Fenwick và mảng trong đoạn này phải được xây mới đúng cho từng bộ dữ liệu. Đây là minh họa cách ba trường đầu vào dẫn tới hai hành vi khác nhau, không phải một chương trình hoàn chỉnh độc lập.

Ở C++, các trường đầu vào theo giới hạn có thể đọc bằng `int`, nhưng tổng cây phải đủ rộng. Nếu `current` là `long long`, biểu thức trừ để tạo `delta` cũng phải được lưu và truyền bằng kiểu phù hợp.

Không dùng lại bảng tiền tố tĩnh mà không cập nhật sau phép gán. Khi so cách đọc của bài động, giữ nguyên cùng một cách cài đặt Fenwick; tổng thời gian phần thuật toán là `O((n + q) log n)` nếu xây bằng các lần thêm thông thường.

## 10. Bộ đối chiếu chung: sinh một lần, hai ngôn ngữ đọc cùng tệp

Theo tình huống `luyen-de-theo-ma`, hãy tách bộ sinh khỏi hai lời giải và thực hiện:

1. Dùng seed `17` để tạo `100` bộ nhỏ.
2. Mỗi bộ có `1..30` phần tử và `60` truy vấn hoặc thao tác, tùy nhánh tĩnh hay động.
3. Chọn giá trị trong miền hợp lệ, chỉ số bắt đầu từ `1`, tổng đoạn tính cả hai đầu.
4. Lưu chính đầu vào đã sinh; mọi bản C++ và Python đọc cùng các byte của cùng tệp.
5. Chạy một bản duyệt trực tiếp để tạo kết quả tham chiếu.
6. Nếu bất đồng, lưu vị trí truy vấn đầu tiên sai rồi rút gọn ca trước khi sửa.

Chỉ đặt seed bằng nhau trong hai bộ sinh C++ và Python không bảo đảm chúng tạo cùng dữ liệu: thuật toán sinh và cách lấy số trong khoảng có thể khác. Tệp đầu vào đã lưu là căn cứ chung cho phép so sánh.

### 10.1. Nhánh tĩnh

Với mỗi truy vấn `[L, R]`, bản tham chiếu cộng trực tiếp `a[L]` đến `a[R]`. Kiểm tra trước khi đo rằng mọi phiên bản trả cùng một dãy đáp án.

Đưa vào các ca có `L = R`, `L = 1`, `R = n` và tổng lớn hơn `2³¹ - 1`. Không chỉ sinh số nhỏ rồi kết luận đã kiểm tra kiểu số.

### 10.2. Nhánh động

Bản tham chiếu giữ mảng hiện tại. Thao tác loại `1` gán trực tiếp vào một ô; thao tác loại `2` cộng trực tiếp đoạn hiện tại.

Chủ động thêm một số ca:

- Gán cùng một vị trí về cùng giá trị hai lần.
- Gán ở vị trí `1` và `n`.
- Hỏi một vị trí ngay sau khi gán nó.
- Hỏi toàn mảng sau nhiều cập nhật.

Khi lưu “truy vấn sai đầu tiên”, phân biệt số thứ tự thao tác trong toàn bộ `60` thao tác với số thứ tự dòng kết quả, vì thao tác gán không tạo dòng kết quả.

### 10.3. Rút gọn phản ví dụ

Giữ lại phần thao tác trước và tại điểm sai, thử bỏ các thao tác không cần thiết, giảm số phần tử hoặc giá trị nhưng vẫn giữ lỗi và chỉ số hợp lệ. Sau mỗi thay đổi, dùng lại bản tham chiếu để xác nhận lỗi còn tồn tại.

Không sửa thuật toán dựa trên một ca mà bản sinh, bản tham chiếu hoặc phép gán đã bị hiểu sai. Trước hết phải xác định những chương trình đang giải cùng một đặc tả.

## 11. Đo thời gian đọc, xử lý và bộ nhớ theo định nghĩa rõ ràng

Không có số đo tốc độ nào được khẳng định trong bài này. Khi thực hiện thí nghiệm, cần có hai kiểu quan sát bổ sung.

### 11.1. Đo đầu cuối bản thực sự định nộp

Đo toàn bộ lần chạy với đầu vào và đầu ra giống nhau, bao gồm đọc, phân tích, tính toán, định dạng và gửi kết quả. Điều này cho biết bản cài đặt có đáp ứng điều kiện chạy đang dùng hay không.

Nếu xuất lên terminal, chi phí hiển thị có thể ảnh hưởng mạnh. Dùng một nơi nhận phù hợp với mục tiêu đo và giữ giống nhau giữa các lần so sánh. Luôn kiểm tra kết quả, không đánh đổi tính đúng để có một số thời gian đẹp hơn.

### 11.2. Đo các pha để khoanh vùng

Một bộ đo cục bộ có thể yêu cầu mọi cách đọc tạo cùng cấu trúc trung gian:

```text
Pha đọc và phân tích:
    nhận n, mảng ban đầu và danh sách truy vấn
Pha xử lý:
    xây cấu trúc tổng, tính các đáp án
Pha định dạng và xuất:
    chuyển đáp án thành dòng, ghi và hoàn tất phần xuất
```

Dùng đồng hồ phù hợp để đo khoảng thời gian, chẳng hạn `steady_clock` trong C++ hoặc `perf_counter` trong Python. Ghi rõ “thời gian đọc” ở đây gồm cả tách và chuyển token thành số, thay vì trình bày nó như chỉ là thời gian lấy byte từ tệp.

Bộ đo chia pha này giữ cả danh sách truy vấn, nên bộ nhớ khác bản xử lý dòng truy vấn ngay khi đọc. Phải ghi riêng chế độ đo; không dùng số bộ nhớ của bản chia pha để đại diện cho bản streaming nếu chúng có vòng đời dữ liệu khác nhau.

Nếu đặt đồng hồ quanh từng lần đọc hoặc từng truy vấn, chính thao tác đo có thể tạo chi phí đáng kể. Ưu tiên đo một pha lớn hoặc dùng một thiết kế kiểm soát được chi phí đo.

### 11.3. Đo bộ nhớ đỉnh của toàn tiến trình

Ghi cách đo, đơn vị và môi trường. Một bộ đo chỉ theo dõi một loại cấp phát bên trong trình thông dịch không tự bằng bộ nhớ tối đa của toàn tiến trình như hệ thống chấm quan sát.

Cần tính các phần cùng tồn tại: token đầu vào, số nguyên, mảng tiền tố hoặc Fenwick, giá trị hiện tại, danh sách đáp án và vùng đệm xuất. Với đọc toàn bộ, chi phí đối tượng token có thể quan trọng hơn kích thước tệp nhìn trên đĩa.

### 11.4. Nhật ký tối thiểu

| Mục | Nội dung cần lưu |
|---|---|
| Mã đề và nhánh | CSES 1646 hoặc CSES 1648 |
| Phiên bản | Trình biên dịch hoặc trình thông dịch thực tế |
| Lệnh | Lệnh biên dịch, tùy chọn tối ưu và lệnh chạy chính xác |
| Dữ liệu | Tệp đã lưu, seed `17` nếu là bộ sinh nhỏ, `n`, `q` |
| Cách đọc | Token, dòng văn bản, dòng byte hoặc toàn bộ token |
| Thời gian | Đầu cuối; đọc và phân tích; xử lý; xuất theo thiết kế đo |
| Bộ nhớ | Mức tối đa, cách đo và đơn vị |
| Tính đúng | Kết quả đối chiếu, vị trí sai đầu tiên nếu có |
| Hệ thống chấm | Kết quả thực tế nếu đã nộp; nếu chưa thì ghi chưa nộp |

Không điền các số chưa đo hoặc ghi Accepted khi mới chạy cục bộ. Mỗi lần sai nên ghi nguyên nhân đã xác định và quyết định cần thử lại.

## 12. Nhiều bộ liên tiếp và trạng thái còn sót

Hai đề CSES đang dùng có một bộ dữ liệu theo định dạng của mỗi lần chạy, không có `T` ở đầu. Nếu muốn kiểm tra nhiều bộ trong cùng một tiến trình cục bộ, cần một lớp thử nghiệm riêng gọi hàm giải cho từng bộ; không thêm `T` vào bản nộp mà không đổi đúng hợp đồng.

Trong lớp thử nghiệm đó, mọi lần giải phải khởi tạo lại:

- Mảng tiền tố hoặc cây Fenwick.
- Mảng giá trị hiện tại của bài động.
- Danh sách kết quả và con trỏ đọc dữ liệu của bộ tương ứng.
- Các bộ đếm hoặc trạng thái phụ trợ của bộ đo.

Chạy các chuỗi lớn–nhỏ–lớn, lặp lại cùng một bộ và đổi thứ tự các bộ. Kết quả riêng của mỗi bộ phải giữ nguyên khi các bộ được định nghĩa độc lập.

Một cây Fenwick còn dữ liệu cũ có thể làm sai tổng ngay cả khi bộ đọc hoàn toàn đúng. Nếu chỉ nhìn thời gian hoặc chỉ thử mỗi bộ bằng một tiến trình mới, lỗi vòng đời này dễ bị bỏ qua.

## 13. Những kết luận dễ vượt quá bằng chứng

### “Python chậm vì dùng `input()`”

Có thể thuật toán đang cộng trực tiếp mỗi đoạn, dùng cấu trúc dữ liệu sai hoặc định dạng đầu ra quá nhiều lần. Cần giữ thuật toán và đo từng pha trước khi quy toàn bộ chi phí cho hàm đọc.

### “Đọc cả tệp luôn tốt nhất”

Nó có thể giảm chi phí gọi hàm ở mã xử lý, nhưng giữ nhiều token và có bộ nhớ đỉnh cao. Dữ liệu, trình thông dịch và giới hạn bộ nhớ quyết định lựa chọn phù hợp.

### “C++ `cin` không có bộ đệm”

Sai về cách hiểu giao diện. Đọc một token bằng toán tử luồng không đồng nghĩa đọc từng ký tự trực tiếp từ hệ điều hành không qua bộ đệm.

### “Cùng seed là cùng đầu vào”

Không đúng khi hai bộ sinh có thuật toán hoặc cách ánh xạ khác nhau. Sinh một lần rồi lưu tệp để mọi phiên bản cùng đọc.

### “Hai bản cùng trả số âm lớn nên lỗi đọc”

Với dữ liệu chỉ có giá trị dương, đó cũng có thể là tràn số hoặc kiểu của phép cộng trung gian. Kiểm tra cả dữ liệu đã đọc và phép tính trên nó.

### “Tối ưu đọc xong thì đã đủ”

Nếu bài động vẫn cập nhật toàn bộ tiền tố sau mỗi phép gán, thời gian có thể tăng tuyến tính theo kích thước mảng cho từng cập nhật. Cần chọn cấu trúc dữ liệu phù hợp rồi mới đánh giá chi phí đọc còn lại.

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Ca tĩnh chung

Chạy hoặc chuẩn bị để chạy bốn phiên bản đọc trên ca `5 4` đã cho. Trước khi so thời gian, xác nhận bốn dòng kết quả và giải thích vì sao truy vấn `[1, 3]` kiểm tra được kiểu tổng.

**Tự đối chiếu:** các kết quả là `1000000000`, `2`, `3000000000`, `2000000009`. Tổng ba giá trị `10⁹` vượt số nguyên có dấu 32 bit; kiểu của biểu thức phải đủ rộng trước khi gán kết quả.

### Bài 2 — Giữ đúng một yếu tố thay đổi

Bạn thay `input()` bằng `buffer.read().split()`, đồng thời đổi cộng trực tiếp sang tổng tiền tố và đổi `print` từng dòng sang `join`. Có thể dùng chênh lệch thời gian để kết luận riêng về phương thức đọc không?

**Tự đối chiếu:** không. Cả thuật toán, nhập và xuất đều thay đổi. Cần một phép so sánh khác giữ những phần ngoài phương thức đọc giống nhau, hoặc báo rõ đây là so hai bản cài đặt hoàn chỉnh.

### Bài 3 — Ca gán lặp

Trên ca CSES 1648 đã cho, giải thích trạng thái vị trí `2` sau hai lần gán `4`. Viết `delta` của lần thứ hai.

**Tự đối chiếu:** vị trí `2` vẫn bằng `4`; `delta = 4 - 4 = 0`. Bốn dòng kết quả lần lượt là `3000000000`, `2000000004`, `4`, `17`.

### Bài 4 — Bộ sinh và lưu ca lỗi

Thiết kế bộ sinh riêng với seed `17`, `100` bộ nhỏ, mỗi bộ có `1..30` phần tử và `60` thao tác. Lưu đầu vào cho cả hai ngôn ngữ. Nếu một dòng kết quả lệch, cần lưu những thông tin gì?

**Tự đối chiếu:** lưu tệp thực tế, phiên bản và lệnh chạy, loại bài, chỉ số thao tác, chỉ số kết quả tương ứng, giá trị mong đợi và thực nhận. Với bài động, giữ đủ các cập nhật trước điểm sai để tái tạo trạng thái.

### Bài 5 — Bộ nhớ của cách đọc

Vì sao một tệp có kích thước vừa phải vẫn có thể làm `read().split()` dùng nhiều bộ nhớ hơn kích thước tệp? Nếu bộ nhớ vượt giới hạn, cần xem những phần nào ngoài mảng tiền tố?

**Tự đối chiếu:** danh sách token, các đối tượng byte, số nguyên đã chuyển, đáp án dạng chuỗi và vùng tạm đều có chi phí. Cần xem vòng đời của toàn bộ chúng; đọc từng dòng hoặc xuất theo khối có thể giảm một phần dữ liệu giữ cùng lúc.

### Bài 6 — Trạng thái qua nhiều bộ

Một lớp thử nghiệm cục bộ dùng lại cùng cây Fenwick cho nhiều bộ mà chỉ đổi `n`. Vì sao các phép đo có thể hoàn tất nhưng kết quả không đáng dùng để so sánh hiệu năng?

**Tự đối chiếu:** dữ liệu cây cũ có thể bị cộng vào bộ mới, nên chương trình không còn giải đúng cùng bài toán. Kiểm tra tính đúng và khởi tạo độc lập là điều kiện trước khi diễn giải số đo.

## 15. Danh sách tự kiểm tra trước khi chọn cách đọc

1. Mọi phiên bản có đọc cùng tệp và giải cùng đặc tả chỉ số từ `1`, đóng hai đầu không?
2. Bản C++ có kiểu đủ rộng cho cả phép cộng trung gian và tổng lưu không?
3. Bản đọc theo dòng có dựa vào đúng cấu trúc dòng mà bộ dữ liệu cung cấp không?
4. Thuật toán và cách xuất có được giữ giống nhau trong phép so phương thức đọc không?
5. Đã đối chiếu ca chuẩn và `100` bộ nhỏ seed `17` với bản trực tiếp chưa?
6. Bài động có chuyển phép gán thành hiệu so với giá trị hiện tại và xử lý gán lặp đúng không?
7. Nhật ký có tách số đo thật khỏi dự kiến, ghi phiên bản, lệnh và bộ nhớ tối đa không?
8. Bộ đo chia pha và bản nộp streaming có được phân biệt rõ về bộ nhớ không?
9. Chạy nhiều bộ liên tiếp có khởi tạo lại toàn bộ trạng thái không?

Lựa chọn cách đọc nên dựa trên một lời giải đã đúng, cùng dữ liệu và các số đo có phạm vi rõ ràng. Khi đó, khác biệt giữa dòng, token và đọc toàn bộ trở thành một quyết định kỹ thuật có thể kiểm tra, thay vì một quy tắc truyền miệng về ngôn ngữ nào luôn nhanh hơn.