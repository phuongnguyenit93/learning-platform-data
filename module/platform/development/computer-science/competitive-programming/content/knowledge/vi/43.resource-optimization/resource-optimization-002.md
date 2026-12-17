# Loại bỏ công việc lặp, cấp phát dư thừa và sao chép dữ liệu

## 1. Mục tiêu và phạm vi

Trong lập trình thi đấu, một lời giải có thể đúng về ý tưởng nhưng vẫn vượt giới hạn thời gian hoặc bộ nhớ vì làm cùng một việc quá nhiều lần. Ba nguồn lãng phí thường gặp là:

- **Tính toán lại** một kết quả không đổi giữa các vòng lặp hoặc truy vấn.
- **Cấp phát lại** vùng nhớ tạm dù vùng nhớ cũ có thể dùng tiếp.
- **Sao chép dữ liệu** khi chỉ cần đọc, duyệt một đoạn hoặc thay đổi quyền sở hữu.

Bài này tập trung vào việc loại bỏ những chi phí đó mà vẫn giữ nguyên ý nghĩa lời giải. Ví dụ dùng C++17; nguyên tắc áp dụng được cho các ngôn ngữ khác, nhưng chi phí sao chép và cách quản lý bộ nhớ có thể khác.

Sau bài học, bạn cần làm được bốn việc:

1. Chỉ ra dữ liệu nào thay đổi và kết quả nào có thể dùng lại.
2. Ước lượng tổng công việc trên toàn bộ đầu vào, không chỉ trong một lời gọi hàm.
3. Chọn giữa truyền tham chiếu, tái sử dụng bộ đệm và tiền xử lý.
4. Kiểm tra rằng tối ưu không để sót trạng thái cũ hoặc làm thay đổi dữ liệu còn cần dùng.

> Ưu tiên loại bỏ công việc không cần thiết trước khi tìm cách thực hiện cùng công việc nhanh hơn.

## 2. Nhìn chi phí theo tổng số lần thực hiện

Giả sử có `q` truy vấn trên một mảng `n` phần tử. Một thao tác tốn `O(n)` trong mỗi truy vấn trở thành `O(qn)` trên toàn bộ bài toán.

Có thể dùng mô hình gần đúng:

\[
T \approx T_{\text{tiền xử lý}} + q \cdot T_{\text{mỗi truy vấn}}.
\]

Bên trong mỗi phần lại có chi phí đọc dữ liệu, tính toán, cấp phát, sao chép và khởi tạo. Ký hiệu độ phức tạp giúp nhận ra tăng trưởng, còn số lần thao tác giúp phát hiện các hằng số lớn.

Ví dụ với `n = q = 200 000`:

- Duyệt toàn bộ mảng mỗi truy vấn tạo ra khoảng `4 × 10^10` lượt thăm phần tử.
- Sao chép mảng mỗi truy vấn cũng sao chép `4 × 10^10` phần tử.
- Nếu mỗi phần tử chiếm 4 byte, tổng kích thước dữ liệu được sao chép là khoảng 160 GB, chưa tính việc xử lý tiếp theo. Đây **không phải** 160 GB bộ nhớ tồn tại đồng thời.

Sự phân biệt cuối rất quan trọng: cấp phát rồi giải phóng lặp lại có thể làm chương trình chậm dù bộ nhớ đỉnh vẫn nhỏ. Ngược lại, giữ mọi bộ đệm để tránh cấp phát có thể làm vượt giới hạn bộ nhớ.

### Ba câu hỏi khi đọc một vòng lặp nóng

1. Biểu thức nào có cùng kết quả ở mọi lần lặp?
2. Đối tượng nào được tạo mới rồi bỏ đi ngay?
3. Tham số, biến vòng lặp hoặc đoạn dữ liệu nào đang bị sao chép?

Một thao tác nhỏ nhưng lặp hàng triệu lần đáng chú ý hơn một thao tác tương đối đắt chỉ chạy một lần.

## 3. Loại bỏ tính toán lặp bằng dữ kiện bất biến

### 3.1. Đưa tính toán không đổi ra ngoài vòng lặp

Đoạn mã sau tính tổng `weights` lại cho mỗi ứng viên:

```cpp
// Giả sử cost có cùng số phần tử với candidates.
for (int i = 0; i < (int)candidates.size(); ++i) {
    long long total = 0;
    for (int w : weights) total += w;
    cost[i] = total + candidates[i];
}
```

Nếu `weights` không thay đổi trong vòng lặp, tính tổng một lần là đủ:

```cpp
long long total = 0;
for (int w : weights) total += w;

for (int i = 0; i < (int)candidates.size(); ++i) {
    cost[i] = total + candidates[i];
}
```

Với `n` ứng viên và `m` trọng số, chi phí giảm từ `O(nm)` xuống `O(n + m)`. Chọn `long long` cho tổng nếu ràng buộc cho phép tổng vượt miền `int`, đồng thời vẫn phải kiểm tra tổng lớn nhất có nằm trong miền `long long` hay không.

**Điều kiện đúng:** cả nội dung `weights` và ý nghĩa của tổng đều không đổi giữa các ứng viên. Nếu mỗi vòng lặp cập nhật trọng số, không được giữ nguyên tổng mà không cập nhật nó tương ứng.

### 3.2. Tiền xử lý thay vì giải lại từ đầu

Các mẫu quen thuộc:

| Công việc đang lặp | Dữ liệu có thể chuẩn bị một lần | Điều kiện áp dụng |
|---|---|---|
| Tính tổng một đoạn bằng cách duyệt đoạn | Mảng tổng tiền tố | Mảng không đổi, hoặc có cơ chế xử lý cập nhật phù hợp |
| Sắp xếp cùng một tập dữ liệu trước mỗi truy vấn | Một bản đã sắp xếp | Truy vấn không làm thay đổi tập dữ liệu |
| Tính lại cùng một trạng thái quy hoạch động | Bảng kết quả trạng thái | Kết quả được xác định đầy đủ bởi khóa trạng thái |
| Duyệt lại dữ liệu để dựng cùng một cấu trúc | Cấu trúc dùng chung giữa các truy vấn | Cấu trúc còn hợp lệ sau mỗi truy vấn |

Tiền xử lý có đánh đổi: nó tốn thời gian ban đầu và thường tốn bộ nhớ. Không cần dựng một bảng kích thước rất lớn chỉ để tiết kiệm vài phép tính khi chỉ có một truy vấn.

Với dữ liệu có cập nhật, hãy hỏi rõ: cập nhật nào làm kết quả đã lưu trở nên lỗi thời? Nếu không trả lời được, việc dùng lại kết quả chưa an toàn.

## 4. Nhận diện và tránh sao chép vô ý

### 4.1. Tham số truyền theo giá trị

```cpp
long long sum_values(std::vector<int> a) {
    long long result = 0;
    for (int x : a) result += x;
    return result;
}
```

Lời gọi `sum_values(a)` với một `vector` đang có sẵn sẽ tạo một bản sao cho tham số. Hàm chỉ đọc nên có thể viết:

```cpp
long long sum_values(const std::vector<int>& a) {
    long long result = 0;
    for (int x : a) result += x;
    return result;
}
```

`const &` vừa tránh sao chép toàn bộ mảng, vừa thể hiện rằng hàm không sửa dữ liệu qua tham số này. Tuy nhiên, hàm vẫn phải duyệt `n` phần tử để tính tổng. Nếu gọi nó `q` lần trên cùng mảng không đổi, thời gian vẫn là `O(qn)`; cần lưu tổng một lần để bỏ luôn công việc lặp.

Phân biệt ba mục đích:

| Cách nhận | Ý nghĩa thường dùng |
|---|---|
| `const vector<int>& a` | Mượn dữ liệu để đọc, không tạo bản sao tại lời gọi thông thường |
| `vector<int>& a` | Mượn dữ liệu và có thể sửa trực tiếp đối tượng của bên gọi |
| `vector<int> a` | Nhận một đối tượng riêng; có thể sao chép hoặc di chuyển tùy đối số |

Không đổi từ truyền giá trị sang tham chiếu không hằng chỉ để tăng tốc nếu bên gọi vẫn cần dữ liệu gốc. Ví dụ, `sort(a.begin(), a.end())` trong hàm nhận `vector<int>&` sẽ làm thay đổi chính mảng của bên gọi.

Truyền theo giá trị cũng có thể là chủ ý đúng: hàm cần một bản độc lập để biến đổi, hoặc nhận quyền sở hữu từ một đối tượng tạm. Mục tiêu là loại bỏ **bản sao không cần thiết**, không phải cấm mọi bản sao.

### 4.2. Biến vòng lặp cũng có thể là bản sao

```cpp
std::vector<std::vector<int>> graph;

for (auto neighbors : graph) {
    // neighbors là bản sao của từng danh sách kề.
}

for (const auto& neighbors : graph) {
    // Chỉ đọc danh sách kề, không sao chép nó.
}
```

Với phần tử nhỏ như `int`, `for (int x : a)` thường là lựa chọn tự nhiên. Với `string`, `vector` hoặc cấu trúc chứa nhiều dữ liệu, kiểm tra xem có cần bản sao hay chỉ cần `const auto&`.

Nếu cần sửa phần tử thật, dùng `auto&` và nhận thức rằng thay đổi sẽ được giữ lại trong container. Nếu cố ý sửa một bản độc lập, biến theo giá trị lại là cách đúng.

### 4.3. Một đoạn dữ liệu không nhất thiết cần một đối tượng mới

Để tính tổng đoạn `[l, r)` của một mảng, không cần tạo `vector` chứa đoạn đó:

```cpp
long long range_sum(const std::vector<int>& a, int l, int r) {
    long long result = 0;
    for (int i = l; i < r; ++i) result += a[i];
    return result;
}
```

Đoạn mã giả sử `0 <= l <= r <= a.size()`. Nó vẫn tốn `O(r - l)` thời gian nhưng không cấp phát và sao chép đoạn. Với nhiều truy vấn tổng đoạn trên mảng tĩnh, tổng tiền tố còn loại bỏ cả lần duyệt này.

Tương tự, `string::substr` tạo chuỗi mới. Nếu chỉ cần xem một đoạn chuỗi, có thể dùng chỉ số hoặc `std::string_view` trong C++17. View không sở hữu dữ liệu: chuỗi gốc phải còn tồn tại, và các thay đổi làm vô hiệu vùng nhớ của chuỗi gốc cũng có thể làm view không còn hợp lệ. Đừng đổi một bản sao an toàn thành một tham chiếu treo.

### 4.4. `std::move` không phải lệnh xóa chi phí

`std::move` cho phép chọn phép di chuyển khi kiểu và thao tác hỗ trợ nó; bản thân nó không thực hiện việc di chuyển. Nó không giúp nếu cả bên nguồn lẫn bên nhận đều cần giữ hai bản dữ liệu độc lập.

Với `vector`, sau khi chuyển dữ liệu đi, không nên giả định nguồn vẫn chứa các phần tử cũ. Nguồn vẫn là đối tượng hợp lệ, nhưng trạng thái của nó có thể khác. Chỉ dùng di chuyển khi việc chuyển quyền sở hữu phù hợp với luồng dữ liệu.

Cũng không cần thêm `std::move` vào mọi câu `return`. Với biến cục bộ trả về theo giá trị, viết `return result;` để cơ chế tối ưu trả về có thể hoạt động.

## 5. Giảm cấp phát dư thừa mà không tăng bộ nhớ vô hạn

### 5.1. Phân biệt `size` và `capacity`

- `size()` là số phần tử đang tồn tại và có thể truy cập hợp lệ bằng chỉ số.
- `capacity()` là số phần tử container có thể chứa trước khi cần cấp phát lại.
- `reserve(k)` yêu cầu sức chứa ít nhất `k`, nhưng không tạo thêm phần tử.
- `resize(k)` làm số phần tử trở thành `k`; với `vector<int>`, các phần tử mới được khởi tạo về 0 nếu không chỉ định giá trị khác.

```cpp
std::vector<int> values;
values.reserve(1000);
values.push_back(7);  // Hợp lệ: size hiện là 1.
// values[10] = 3;    // Sai: reserve không làm size thành 1000.
```

Nếu biết cần đọc đúng `n` phần tử, có thể tạo `vector<int> a(n)` rồi ghi vào `a[i]`. Nếu số phần tử được thêm dần và có cận hợp lý, có thể `reserve` một lần rồi `push_back`.

Không gọi `reserve(size() + 1)` trước mỗi lần thêm. Điều đó có thể phá lợi ích tăng sức chứa theo cấp số nhân và gây nhiều lần cấp phát, sao chép hoặc di chuyển. `push_back` không có `reserve` trước vẫn có độ phức tạp trung bình theo khấu hao là `O(1)`; `reserve` chỉ hữu ích khi cận đã biết và đáng tin cậy.

### 5.2. Tái sử dụng bộ đệm tạm

Nếu mỗi test cần một danh sách tạm, có thể giữ cùng một `vector` ngoài vòng lặp:

```cpp
std::vector<int> temp;
// max_n là cận dung lượng đã biết và phù hợp giới hạn bộ nhớ.
temp.reserve(max_n);

for (int tc = 0; tc < test_count; ++tc) {
    temp.clear();  // size về 0; capacity được giữ để dùng lại.
    // Đọc hoặc tính các phần tử của test hiện tại bằng push_back.
    // Xử lý xong trước khi chuyển sang test sau.
}
```

Với `vector<int>`, `clear()` không ghi số 0 lên toàn bộ vùng sức chứa và không giải phóng vùng đó. Tuy nhiên, nó hủy các phần tử đang tồn tại; với kiểu phần tử có việc cần làm khi bị hủy, chi phí này vẫn có thể đáng kể.

Không gọi `shrink_to_fit()` sau mỗi test rồi lại xây danh sách lớn ở test tiếp theo. Đây là một yêu cầu giảm sức chứa không bắt buộc được thực hiện; nếu được thực hiện, nó có thể tạo thêm cấp phát và di chuyển.

Tái sử dụng cũng có giới hạn:

- Sau một test rất lớn, bộ đệm có thể giữ sức chứa lớn trong các test nhỏ tiếp theo.
- Nhiều bộ đệm lớn cùng tồn tại làm tăng bộ nhớ đỉnh.
- `clear()` không đặt lại các mảng hoặc biến trạng thái nằm ngoài container đó.

Hãy tính tổng các vùng nhớ đang sống cùng lúc, không chỉ kích thước của một mảng riêng lẻ.

### 5.3. Chỉ xóa trạng thái đã thực sự dùng

Giả sử cần đếm tần suất các số trong miền `0..U`, độc lập cho từng test. Nếu mỗi test chỉ có ít giá trị xuất hiện, đặt lại toàn bộ `U + 1` ô sau mỗi test có thể là công việc dư thừa.

Với các phép cập nhật chỉ tăng tần suất trong từng test, có thể ghi nhớ các chỉ số đã chạm:

```cpp
std::vector<int> freq(U + 1, 0);
std::vector<int> touched;

for (int tc = 0; tc < test_count; ++tc) {
    touched.clear();

    // Giả sử đã có n của test hiện tại.
    for (int i = 0; i < n; ++i) {
        int x;
        std::cin >> x;  // Đề bảo đảm 0 <= x <= U.
        if (freq[x] == 0) touched.push_back(x);
        ++freq[x];
    }

    // Dùng freq để trả lời test này trước khi đặt lại.

    for (int x : touched) freq[x] = 0;
}
```

Mỗi giá trị phân biệt chỉ được thêm vào `touched` một lần trong một test. Mảng `freq` được khởi tạo một lần, sau đó chỉ xóa các ô đã dùng. Tổng chi phí khởi tạo, cập nhật và đặt lại là `O(U + tổng n)` thay vì có thêm `O(test_count × U)` do xóa toàn bộ mỗi test.

Điều kiện cần nhớ:

- Tần suất của test cũ phải được đặt lại trước khi dùng cho test mới.
- `freq[x] == 0` chỉ dùng làm dấu lần đầu theo cách trên khi tần suất chỉ tăng trong test. Nếu có phép giảm về 0, cần cơ chế đánh dấu riêng hoặc chấp nhận xử lý việc xuất hiện lặp trong danh sách.
- Nếu hầu như mọi ô đều được dùng, `fill` toàn mảng đơn giản có thể phù hợp hơn. Không thêm cấu trúc phụ chỉ vì nó có vẻ tinh vi hơn.

## 6. Ví dụ xuyên suốt: đếm phần tử thuộc một khoảng

### 6.1. Đề bài

Cho một mảng tĩnh gồm `n` số nguyên và `q` truy vấn. Mỗi truy vấn cho hai số `L, R`; hãy đếm số phần tử của mảng có giá trị thuộc khoảng đóng `[L, R]`. Các lần xuất hiện của cùng một giá trị được tính riêng.

**Ràng buộc:**

- `1 <= n, q <= 200 000`.
- Mọi giá trị mảng, `L` và `R` thuộc `[-10^9, 10^9]`.
- `L <= R`.
- Không có truy vấn cập nhật mảng; không cần giữ thứ tự ban đầu.

**Đầu vào:** dòng đầu chứa `n q`, dòng tiếp theo chứa `n` phần tử, sau đó là `q` dòng `L R`.

**Đầu ra:** mỗi dòng là đáp án của một truy vấn theo đúng thứ tự đầu vào.

```text
Input
7 5
5 1 5 9 -2 1 7
1 5
2 4
-2 -2
-10 10
5 7

Output
4
0
1
7
3
```

### 6.2. Lời giải đúng nhưng làm lại quá nhiều việc

```cpp
long long count_range(std::vector<int> a, int L, int R) {
    std::sort(a.begin(), a.end());
    auto first = std::lower_bound(a.begin(), a.end(), L);
    auto after = std::upper_bound(a.begin(), a.end(), R);
    return after - first;
}
```

Nếu gọi `count_range(a, L, R)` cho từng truy vấn:

1. Tham số `a` tạo một bản sao của toàn bộ mảng ở mỗi lần gọi.
2. Hàm sắp xếp lại đúng tập giá trị đó ở mỗi lần gọi.
3. Bản sao bị hủy sau khi trả kết quả, rồi truy vấn sau lại tạo bản khác.

Thời gian là `O(qn log n)`. Chỉ sửa tham số thành `vector<int>&` có thể bỏ bản sao nhưng vẫn sắp xếp lại `q` lần và còn thay đổi mảng của bên gọi. Đó chưa phải cách sửa đầy đủ.

### 6.3. Giữ dữ liệu đã chuẩn bị và chỉ làm phần thay đổi

Vì mảng không đổi, sắp xếp **một lần** trước mọi truy vấn. Với một truy vấn:

- `lower_bound(L)` trả về vị trí đầu tiên có giá trị `>= L`.
- `upper_bound(R)` trả về vị trí đầu tiên có giá trị `> R`.
- Hiệu hai vị trí là số phần tử thuộc `[L, R]`.

Sau khi sắp xếp, ví dụ có mảng:

```text
Chỉ số:  0   1   2   3   4   5   6
Giá trị: -2  1   1   5   5   7   9
```

Với `[1, 5]`, vị trí đầu là `1`, vị trí sau cùng cần tính là ranh giới `5`. Các phần tử có chỉ số trong `[1, 5)` là bốn phần tử cần đếm.

Cách dùng hai ranh giới này xử lý đúng giá trị trùng lặp. Nó cũng không cần tính `L - 1` hoặc `R + 1`, nên tránh tạo thêm nguy cơ tràn số khi áp dụng cùng mẫu với miền giá trị rộng hơn.

### 6.4. Cài đặt hoàn chỉnh C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

long long count_range(const std::vector<int>& sorted,
                      int L, int R) {
    auto first = std::lower_bound(sorted.begin(), sorted.end(), L);
    auto after = std::upper_bound(sorted.begin(), sorted.end(), R);
    return after - first;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, q;
    std::cin >> n >> q;

    std::vector<int> a(n);
    for (int& x : a) std::cin >> x;

    std::sort(a.begin(), a.end());

    for (int i = 0; i < q; ++i) {
        int L, R;
        std::cin >> L >> R;
        std::cout << count_range(a, L, R) << '\n';
    }
}
```

Ở đây:

- Mảng được tạo với đúng số phần tử cần đọc.
- Việc sắp xếp chỉ xảy ra một lần.
- Hàm truy vấn nhận tham chiếu hằng, không tạo bản sao.
- Không tạo mảng con cho từng khoảng.
- Truy vấn được đọc và trả lời ngay, không cần lưu toàn bộ `q` truy vấn hay đáp án.

### 6.5. Vì sao kết quả đúng?

Sau khi sắp xếp, mọi phần tử nhỏ hơn `L` nằm trước `first`, nên không được tính. Mọi phần tử từ `after` trở đi lớn hơn `R`, nên cũng không được tính.

Vì `L <= R`, các phần tử từ `first` đến ngay trước `after` chính xác là các phần tử vừa không nhỏ hơn `L`, vừa không lớn hơn `R`. Do đó số lượng bằng `after - first`. Sắp xếp chỉ đổi vị trí, không đổi giá trị hay số lần xuất hiện, nên đáp án cũng đúng với mảng ban đầu.

### 6.6. Chi phí sau tối ưu

| Thành phần | Trước tối ưu | Sau tối ưu |
|---|---|---|
| Sao chép mảng khi gọi hàm | `q` lần | Không có |
| Sắp xếp | `q` lần | Một lần |
| Tìm hai ranh giới | `O(log n)` mỗi truy vấn | `O(log n)` mỗi truy vấn |
| Lưu các truy vấn | Không bắt buộc | Không cần |
| Tổng thời gian | `O(qn log n)` | `O(n log n + q log n)` |

Lời giải sau dùng `O(n)` bộ nhớ tổng thể để chứa mảng; không có bộ đệm `O(n)` riêng cho mỗi truy vấn. Việc xử lý trực tiếp từng truy vấn giữ phần lưu truy vấn ở `O(1)`.

Nếu bài toán cần dùng lại thứ tự ban đầu, có thể giữ mảng gốc và tạo **một** bản sao để sắp xếp. Khi đó phải tính bộ nhớ cho cả hai mảng. Nếu có cập nhật mảng, bản sắp xếp cũ không còn tự động hợp lệ và cần một lời giải phù hợp khác.

## 7. Tối ưu phải giữ nguyên hợp đồng dữ liệu

Trước mỗi thay đổi, ghi ngắn gọn ba điều:

1. **Ai sở hữu dữ liệu?** Hàm đang mượn, nhận bản sao hay lấy quyền sở hữu?
2. **Ai còn cần dữ liệu cũ?** Được sắp xếp tại chỗ không? Được chuyển đi không?
3. **Khi nào kết quả lưu bị hết hạn?** Có cập nhật, test mới hoặc thay đổi tham số nào làm nó sai không?

Một số tối ưu dễ phản tác dụng:

| Thay đổi | Nguy cơ | Cách kiểm soát |
|---|---|---|
| Đổi tham số giá trị thành tham chiếu | Hàm sửa luôn dữ liệu của bên gọi | Dùng `const &` nếu chỉ đọc; xác nhận rõ nếu sửa |
| Giữ bộ đệm giữa các test | Test sau nhìn thấy dữ liệu cũ | Đặt lại kích thước và trạng thái cần thiết |
| Dùng iterator hoặc tham chiếu vào `vector` | Bị vô hiệu khi `vector` cấp phát lại | Không giữ qua thao tác có thể làm đổi vùng nhớ |
| Dùng view thay bản sao | Nguồn đã bị hủy hoặc thay đổi vùng nhớ | Bảo đảm vòng đời nguồn dài hơn thời gian dùng view |
| Lưu mọi kết quả từng tính | Vượt bộ nhớ hoặc dùng khóa thiếu thông tin | Chỉ lưu phần có khả năng dùng lại, khóa đủ trạng thái |
| `reserve` theo cận quá rộng | Giữ vùng nhớ không cần thiết | Đối chiếu tổng số byte với giới hạn bộ nhớ |

Đừng cho rằng một tối ưu cục bộ bảo đảm hết TLE. Bỏ bản sao nhưng vẫn giữ một vòng lặp `O(nq)` có thể không đủ. Hãy quay lại tổng số công việc theo ràng buộc lớn nhất.

## 8. Tự tạo kiểm thử và đọc phản hồi từ hệ thống chấm

### 8.1. Kiểm thử tính đúng

Với bài đếm khoảng, tối thiểu cần các nhóm sau:

| Trường hợp | Mảng và truy vấn minh họa | Đáp án |
|---|---|---:|
| Chỉ một phần tử, khớp biên | `[4]`, `[4, 4]` | 1 |
| Chỉ một phần tử, không khớp | `[4]`, `[5, 9]` | 0 |
| Tất cả bằng nhau | `[6, 6, 6]`, `[6, 6]` | 3 |
| Khoảng không chứa phần tử | `[1, 5, 9]`, `[2, 4]` | 0 |
| Khoảng bao trùm toàn bộ | `[-2, 1, 9]`, `[-10, 10]` | 3 |
| Hai biên xuất hiện nhiều lần | `[1, 1, 5, 5, 9]`, `[1, 5]` | 4 |

Nếu đang tối ưu một bài có nhiều test độc lập, thêm hai test liên tiếp mà test sau nhỏ hơn test trước. Đây là cách tốt để phát hiện trạng thái cũ trong vùng nhớ tái sử dụng.

Với đầu vào nhỏ tự sinh, có thể đối chiếu lời giải tối ưu với cách chậm nhưng dễ kiểm tra:

```cpp
long long brute_count(const std::vector<int>& a, int L, int R) {
    long long answer = 0;
    for (int x : a) {
        if (L <= x && x <= R) ++answer;
    }
    return answer;
}
```

Cách đối chiếu này kiểm tra ý nghĩa bài toán độc lập với hai phép tìm kiếm nhị phân. Nếu cần mảng gốc cho phép đối chiếu, giữ riêng nó trong chương trình kiểm thử, không nhất thiết đưa bản sao đó vào lời giải nộp.

### 8.2. Kiểm thử tài nguyên

- Dùng `n` và `q` gần giới hạn để bộc lộ chi phí bị nhân theo số truy vấn.
- Dùng nhiều truy vấn giống nhau để thấy việc chuẩn bị lại cùng dữ liệu là dư thừa.
- Với bộ đệm tái sử dụng, thử chuỗi kích thước lớn, nhỏ, lớn để kiểm tra cả trạng thái và sức chứa.
- So sánh các phiên bản trên cùng dữ liệu, cùng cấu hình biên dịch. Đo nhiều lần; không suy ra tốc độ tuyệt đối từ một lần chạy.
- Tránh in thông tin gỡ lỗi trong vùng đang đo vì chi phí xuất có thể che khuất thay đổi.

Số liệu cục bộ giúp so sánh, nhưng máy chấm có thể có tốc độ và giới hạn khác. Không dùng một phép đo nhỏ để thay thế phân tích độ phức tạp.

### 8.3. Diễn giải phản hồi

- **TLE:** kiểm tra tổng số lần duyệt, sắp xếp, sao chép và khởi tạo; đừng mặc định lỗi nằm ở nhập xuất.
- **MLE:** kiểm tra số bản dữ liệu cùng tồn tại, sức chứa các bộ đệm còn giữ và các bảng lưu kết quả.
- **WA sau khi tối ưu:** ưu tiên kiểm tra việc thay đổi dữ liệu gốc, ranh giới đoạn, điều kiện hiệu lực của kết quả lưu và trạng thái chưa được đặt lại.
- **RE hoặc hành vi bất thường:** xem lại truy cập sau `reserve` nhưng chưa `resize`, chỉ số vượt biên, iterator hoặc view đã mất hiệu lực. Các lỗi này đôi khi cũng biểu hiện thành WA.

Phản hồi của máy chấm là dấu hiệu để điều tra, không phải bằng chứng duy nhất xác định nguyên nhân.

## 9. Bài tập tự luyện

### Đề bài

**Bài 1.** Một mảng tĩnh có `n` phần tử. Chương trình trả lời `q` truy vấn tổng toàn mảng bằng cách gọi `sum_values(const vector<int>& a)` mỗi lần. Việc bỏ truyền tham số theo giá trị đã đủ chưa? Hãy nêu thời gian trước và sau cách sửa đầy đủ.

**Bài 2.** Có đoạn mã:

```cpp
std::vector<int> a;
a.reserve(n);
for (int i = 0; i < n; ++i) std::cin >> a[i];
```

Nêu lỗi và hai cách sửa hợp lệ. Cách nào dùng khi muốn đọc theo chỉ số, cách nào dùng khi muốn thêm dần?

**Bài 3.** Với `U = 1 000 000`, có 100 test, mỗi test chỉ gồm 10 số thuộc `0..U`. So sánh số ô được đặt lại nếu xóa toàn bộ bảng tần suất sau mỗi test và nếu chỉ xóa những chỉ số đã chạm. Có được bỏ qua lần khởi tạo bảng ban đầu không?

**Bài 4.** Trong ví dụ đếm khoảng, giả sử bên gọi cần mảng giữ nguyên thứ tự để dùng cho một tác vụ khác. Hãy chọn cách giữ dữ liệu đã sắp xếp mà không sao chép lại cho mỗi truy vấn. Nếu bổ sung một truy vấn thay đổi giá trị mảng, điều gì cần xem xét lại?

### Gợi ý tự đối chiếu

1. Chưa đủ. Mỗi lần tính tổng vẫn duyệt `n` phần tử, nên tổng thời gian là `O(qn)`. Tính tổng một lần rồi trả lại giá trị đã lưu giảm xuống `O(n + q)`, tính cả việc xuất `q` đáp án.
2. `reserve` không tạo phần tử nên `a[i]` chưa hợp lệ. Có thể dùng `vector<int> a(n)` rồi đọc vào `a[i]`; hoặc giữ `reserve(n)`, đọc vào biến `x` rồi `a.push_back(x)`.
3. Xóa toàn bộ chạm `100 × 1 000 001 = 100 000 100` ô. Danh sách chỉ số đã chạm đặt lại nhiều nhất `100 × 10 = 1 000` ô; giá trị trùng trong một test còn làm số này nhỏ hơn. Vẫn cần khởi tạo bảng về 0 một lần, tương ứng `1 000 001` ô, rồi duy trì việc đặt lại đúng sau từng test.
4. Tạo một bản sao đã sắp xếp trước vòng truy vấn và dùng tham chiếu hằng tới bản đó. Phải tính bộ nhớ cho cả hai mảng. Khi có cập nhật, phải duy trì tính nhất quán của dữ liệu đã chuẩn bị hoặc chọn cấu trúc khác; không thể tiếp tục tra cứu trên bản cũ như thể mảng chưa đổi.

## 10. Checklist trước khi nộp

- [ ] Mỗi kết quả không đổi chỉ được tính hoặc chuẩn bị số lần cần thiết.
- [ ] Không có `sort`, dựng bảng hoặc quét toàn bộ dữ liệu nằm nhầm trong vòng truy vấn.
- [ ] Các tham số và vòng lặp chỉ đọc đối tượng lớn không tạo bản sao vô ý.
- [ ] Không tạo mảng con nếu chỉ cần một cặp ranh giới hoặc iterator.
- [ ] `reserve`, `resize` và `clear` được dùng đúng nghĩa.
- [ ] Bộ đệm tái sử dụng không làm rò trạng thái giữa các test.
- [ ] Không giữ tham chiếu, iterator hoặc view qua thời điểm chúng có thể mất hiệu lực.
- [ ] Đã tính bộ nhớ đỉnh của tất cả dữ liệu còn sống cùng lúc.
- [ ] Đã đối chiếu tính đúng trên ca nhỏ và kiểm tra tài nguyên gần giới hạn.

**Kết luận:** tối ưu tài nguyên hiệu quả bắt đầu từ việc hiểu dữ liệu sống bao lâu, thay đổi khi nào và được dùng bao nhiêu lần. Tính một lần khi có thể, mượn dữ liệu khi chỉ cần đọc, và tái sử dụng bộ nhớ khi trạng thái được kiểm soát rõ ràng.

