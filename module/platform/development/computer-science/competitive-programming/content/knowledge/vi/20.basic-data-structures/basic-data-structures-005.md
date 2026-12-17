# Sử dụng set, multiset, map và cấu trúc băm

Khi một đề yêu cầu thêm, xóa hoặc tìm phần tử, lựa chọn cấu trúc dữ liệu phụ thuộc vào nhiều hơn tên thao tác. Cần biết phần tử trùng có ý nghĩa không, mỗi khóa có dữ liệu đi kèm không và có cần hỏi theo thứ tự lớn nhỏ hay chỉ tìm một khóa chính xác.

Bốn nhóm thường gặp trong C++ là:

- `set`: tập khóa phân biệt, có thứ tự.
- `multiset`: giữ nhiều lần xuất hiện của cùng khóa, có thứ tự.
- `map`: mỗi khóa phân biệt gắn với một giá trị, các khóa có thứ tự.
- Các cấu trúc `unordered_*`: tổ chức bằng băm, hỗ trợ tra khóa chính xác mà không duy trì thứ tự tăng giảm.

Bài học dùng C++17 để so sánh ý nghĩa và chi phí các thao tác, rồi triển khai bài quản lý một túi số có tần suất cùng truy vấn kế cận. Phần cuối đối chiếu với bảng băm cho những bài chỉ cần đếm hoặc kiểm tra khóa.

## 1. Ba câu hỏi để chọn cấu trúc

### Có giữ các lần xuất hiện trùng nhau không?

Dữ liệu `[5,2,5]` có:

- Hai giá trị phân biệt: `2,5`.
- Ba lần xuất hiện.
- Giá trị `5` có tần suất `2`.

Nếu chỉ cần kiểm tra từng giá trị có xuất hiện, `set` có thể đủ. Nếu cần lấy một bản sao ra trong khi giữ bản sao còn lại, phải lưu các lần xuất hiện hoặc tần suất của chúng.

### Có dữ liệu gắn với mỗi khóa không?

Một khóa có thể gắn với tần suất, vị trí đầu tiên, chi phí tốt nhất hoặc một thông tin khác. `map<Key,Value>` và `unordered_map<Key,Value>` lưu trực tiếp quan hệ đó.

Một `map` không tự có nhiều khóa bằng nhau. Muốn đếm hai lần xuất hiện của `5`, có thể lưu đúng một cặp `(5,2)`, trong đó số `2` là dữ liệu tần suất do chương trình quản lý.

### Có cần thứ tự không?

Các truy vấn sau cần quan hệ lớn nhỏ giữa nhiều khóa:

- Giá trị nhỏ nhất không nhỏ hơn `x`.
- Giá trị lớn nhất không lớn hơn `x`.
- Phần tử nhỏ nhất hoặc lớn nhất hiện có.
- Duyệt các khóa theo thứ tự.

Các cấu trúc có thứ tự đáp ứng trực tiếp. Một bảng băm biết tìm `x` không có nghĩa nó cũng biết tìm khóa gần `x` nhất theo giá trị.

## 2. Bảng đối chiếu nhanh

| Cấu trúc | Dữ liệu được lưu | Trùng khóa | Thứ tự theo khóa | Ví dụ nhu cầu |
|---|---|---|---|---|
| `set<T>` | Các khóa | Chỉ giữ một | Có | Tập giá trị phân biệt, tìm kế cận |
| `multiset<T>` | Các lần xuất hiện | Giữ nhiều | Có | Túi giá trị, xóa một bản sao, lấy cực trị |
| `map<K,V>` | Cặp khóa–dữ liệu | Một dữ liệu cho mỗi khóa | Có | Tần suất và kế cận của khóa |
| `unordered_set<T>` | Các khóa | Chỉ giữ một | Không bảo đảm | Kiểm tra khóa có mặt |
| `unordered_multiset<T>` | Các lần xuất hiện | Giữ nhiều | Không bảo đảm | Nhiều bản sao, chỉ tìm khóa chính xác |
| `unordered_map<K,V>` | Cặp khóa–dữ liệu | Một dữ liệu cho mỗi khóa | Không bảo đảm | Tần suất, tra thông tin theo khóa |

Header tương ứng là `<set>`, `<map>`, `<unordered_set>` và `<unordered_map>`. Các đoạn mã ngắn dưới đây dùng tên có tiền tố `std::` hoặc giả định đã khai báo `using namespace std;` cùng các header cần thiết.

`unordered` có nghĩa là cấu trúc không cung cấp thứ tự khóa để thuật toán dựa vào. Không hiểu nó như một lời hứa rằng mỗi lần duyệt đều được xáo trộn ngẫu nhiên.

## 3. set: giữ các khóa phân biệt có thứ tự

```cpp
std::set<long long> values;
values.insert(5);
values.insert(2);
values.insert(5);
```

Sau các thao tác, tập có đúng hai phần tử. Duyệt:

```cpp
for (long long x : values) {
    std::cout << x << ' ';
}
```

cho thứ tự `2 5` với bộ so sánh mặc định.

### Tìm một khóa

```cpp
auto it = values.find(5);
if (it != values.end()) {
    // *it la gia tri 5.
}
```

`end()` là vị trí sau phần tử cuối, không phải một khóa. Không được đọc `*values.end()`.

Trong C++17, cách tìm có hay không thường dùng `find` hoặc `count`. Hàm thành viên `contains` thuộc C++20, không dùng như một tên được bảo đảm sẵn trong mã đang biên dịch theo C++17.

Với `set`, `values.count(x)` chỉ có thể bằng `0` hoặc `1`.

### Xóa

```cpp
values.erase(5);
```

xóa khóa `5` nếu có; nếu không có thì tập giữ nguyên. Với `set`, khóa chỉ có tối đa một bản sao.

`insert` vào `set` trả một cặp gồm iterator và cờ cho biết có thêm khóa mới không:

```cpp
auto result = values.insert(2);
if (!result.second) {
    // Khoa 2 da co; khong tao them mot ban sao.
}
```

Nếu cần tổng số phần tử đầu vào, `set.size()` không thay được độ dài mảng gốc vì các giá trị trùng đã bị gộp.

## 4. multiset: các bản sao bằng nhau vẫn là những phần tử riêng

```cpp
std::multiset<long long> bag;
bag.insert(5);
bag.insert(2);
bag.insert(5);
```

Duyệt theo thứ tự sẽ thấy `2 5 5`, và `bag.size()` bằng `3`.

`bag.find(5)` trả iterator tới một lần xuất hiện phù hợp nếu có. Khi chỉ cần xóa một bản sao:

```cpp
auto it = bag.find(5);
if (it != bag.end()) {
    bag.erase(it);
}
```

Sau đó còn một số `5`.

### erase bằng khóa và bằng iterator khác nhau

```cpp
bag.erase(5);
```

xóa **mọi** lần xuất hiện của khóa `5`. Nó không có nghĩa “xóa một số 5”.

Hai cách gọi có hợp đồng khác nhau:

| Lệnh | Ý nghĩa |
|---|---|
| `bag.erase(x)` | Xóa mọi phần tử tương đương khóa x |
| `bag.erase(it)` | Xóa đúng phần tử mà iterator hợp lệ trỏ tới |

Không truyền `end()` vào cách xóa một phần tử bằng iterator. Nếu dùng `find`, kiểm tra kết quả trước.

### Đếm số bản sao có thể không rẻ nếu lặp nhiều lần

`bag.count(x)` trả số lần xuất hiện của `x`, nhưng chi phí có cận `O(log N+r)`, với `N` là số phần tử đang giữ và `r` là số bản sao phù hợp.

Không mặc nhiên ghi mọi lời gọi `multiset.count` là `O(log N)`. Một giá trị xuất hiện rất nhiều và bị hỏi tần suất nhiều lần có thể tạo nhiều công việc lặp.

Nếu nhiệm vụ chủ yếu là đếm, một `map<T,long long>` hoặc `unordered_map<T,long long>` lưu tần suất thường biểu diễn trực tiếp hơn. `multiset` phù hợp khi muốn thao tác trên các bản sao như những phần tử riêng.

## 5. map: mỗi khóa gắn với một dữ liệu

Dùng map tần suất:

```cpp
std::map<long long, long long> frequency;
++frequency[5];
++frequency[2];
++frequency[5];
```

Dữ liệu là hai cặp `(2,1)` và `(5,2)` theo thứ tự khóa.

- `frequency.size()` là số **khóa phân biệt**, bằng `2`.
- Tổng tần suất là số lần xuất hiện, bằng `3`.
- `frequency.count(5)` bằng `1`, không phải `2`.
- Tần suất thật nằm ở dữ liệu `it->second` hoặc `frequency[5]` khi khóa đã có.

Với iterator `it` của map:

```cpp
it->first   // khoa
it->second  // du lieu gan voi khoa
```

### operator[] có thể thêm một khóa mới

Nếu chưa có khóa, `frequency[x]` tạo một cặp với dữ liệu được khởi tạo theo kiểu `Value`. Với kiểu số nguyên, giá trị ban đầu là `0`.

Vì vậy `++frequency[x]` rất thuận tiện để thêm một lần xuất hiện. Nhưng một phép đọc tưởng như không thay đổi dữ liệu cũng có thể tạo khóa:

```cpp
std::cout << frequency[100] << '\n';
```

Nếu `100` chưa có, dòng này in `0` rồi để lại khóa `100` trong map. Khi map đại diện các giá trị đang tồn tại, khóa có tần suất `0` có thể làm truy vấn kế cận sai.

Để đọc mà không thêm:

```cpp
auto it = frequency.find(100);
long long count = (it == frequency.end() ? 0 : it->second);
```

`at(x)` cũng không tạo khóa nhưng sẽ báo ngoại lệ nếu khóa không tồn tại; chỉ dùng khi hợp đồng bảo đảm khóa có hoặc có cách xử lý phù hợp.

### Thêm cặp không tự ghi đè dữ liệu khóa cũ

```cpp
frequency.insert({5, 99});
```

nếu khóa `5` đã có sẽ không thay tần suất cũ bằng `99`.

Khi muốn gán lại, có thể dùng `frequency[5]=99`, hoặc `insert_or_assign` trong C++17. Phân biệt thêm nếu chưa có, gán lại và tăng dữ liệu theo ý nghĩa bài toán.

## 6. Tìm kế cận bằng lower_bound và upper_bound

Với cấu trúc có thứ tự tăng mặc định:

| Hàm thành viên | Iterator trả về |
|---|---|
| `lower_bound(x)` | Phần tử đầu tiên có khóa `>=x` |
| `upper_bound(x)` | Phần tử đầu tiên có khóa `>x` |

Nếu không có phần tử thỏa, kết quả là `end()`.

Ví dụ các khóa `2,5,9`:

| x | lower_bound(x) | upper_bound(x) |
|---:|---:|---:|
| 1 | 2 | 2 |
| 5 | 5 | 9 |
| 6 | 9 | 9 |
| 9 | 9 | `end()` |
| 10 | `end()` | `end()` |

Với `multiset`, `lower_bound(x)` tới đầu nhóm tương đương, `upper_bound(x)` tới sau nhóm. `equal_range(x)` trả cặp hai biên đó. Nếu duyệt cả nhóm, phải tính cả số phần tử được duyệt vào độ phức tạp.

### Tìm khóa lớn nhất không vượt x

Lấy phần tử đầu tiên lớn hơn `x`, rồi lùi một bước:

```cpp
auto it = frequency.upper_bound(x);
if (it == frequency.begin()) {
    // Khong co khoa <= x.
} else {
    --it;
    // it->first la khoa lon nhat <= x.
}
```

Trường hợp map rỗng có `begin()==end()`, nên kiểm tra trên cũng nhận ra không có đáp án. Không lùi từ `begin()` và không đọc `end()` trước khi lùi hợp lệ.

Khóa lớn nhất **nhỏ hơn** `x` thì dùng `lower_bound(x)` rồi lùi nếu được. Hai truy vấn khác nhau khi chính `x` đang tồn tại.

### Dùng đúng hàm thành viên

Với `set`, `multiset`, `map`, dùng `container.lower_bound(x)` để có tìm kiếm theo cấu trúc trong `O(log N)`.

Hàm thuật toán `std::lower_bound(container.begin(),container.end(),x)` không tự biết cấu trúc cây. Trên iterator không truy cập ngẫu nhiên như của set, số phép di chuyển iterator có thể tuyến tính, dù số lần so sánh có bậc logarit. Với map còn cần đúng cách so cặp và khóa.

Đừng đổi hàm thành viên thành thuật toán chung chỉ vì hai tên gần giống nhau rồi giữ nguyên kết luận chi phí.
## 7. Bài toán mẫu: túi số có tần suất và truy vấn kế cận

Ban đầu túi rỗng. Có `Q` thao tác, mỗi thao tác gồm `type x`:

| type | Ý nghĩa |
|---:|---|
| 1 | Thêm một lần xuất hiện của x |
| 2 | Xóa một lần xuất hiện của x nếu có; nếu không có thì giữ nguyên |
| 3 | In số lần xuất hiện hiện tại của x |
| 4 | In giá trị nhỏ nhất trong túi không nhỏ hơn x; nếu không có in `NONE` |
| 5 | In giá trị lớn nhất trong túi không lớn hơn x; nếu không có in `NONE` |

Giới hạn:

- `1<=Q<=200000`.
- `-10^9<=x<=10^9`.
- Mọi lần xuất hiện được phân biệt khi thêm hoặc xóa, nhưng truy vấn loại `4,5` chỉ hỏi giá trị.

### Vì sao chọn map tần suất?

- `set` làm mất số bản sao.
- `multiset` giữ được số bản sao và tìm kế cận, nhưng hỏi `count` có thể duyệt nhiều bản sao bằng nhau.
- `unordered_map` tra tần suất thuận tiện nhưng không có tìm kế cận theo thứ tự.
- `map<x,tần suất>` đáp ứng cả tần suất và các biên theo khóa trong cận logarit.

Không cần duy trì đồng thời một multiset và một bảng tần suất cho bài này. Một map với các khóa có tần suất dương đã đủ thông tin và tránh phải đồng bộ hai cấu trúc.

### Đầu vào và đầu ra mẫu

```text
Input
15
1 5
1 2
1 5
3 5
4 3
5 3
2 5
3 5
2 5
4 3
5 2
2 9
3 9
2 2
5 100

Output
2
5
2
1
NONE
2
0
NONE
```

Sau lần xóa `5` thứ nhất, vẫn còn một bản sao. Sau lần xóa thứ hai, khóa `5` phải biến mất khỏi tập khóa đang có. Xóa `9` khi không có nó không làm thay đổi túi.

## 8. Bất biến quản lý map

Giữ:

> Map có đúng các giá trị đang xuất hiện trong túi; dữ liệu của mỗi khóa là số lần xuất hiện, luôn dương.

Thao tác thêm tăng tần suất. Thao tác xóa giảm nếu khóa có thật; khi tần suất về `0`, xóa hẳn cặp khỏi map.

Nếu giữ khóa tần suất `0`, `lower_bound` vẫn có thể trả khóa đó, dù túi không còn lần xuất hiện nào. Ví dụ chỉ thêm `5` rồi xóa hết nó, hỏi giá trị không nhỏ hơn `3` phải trả `NONE`, không phải `5`.

Các thao tác hỏi dùng `find`, `lower_bound`, `upper_bound`, không chèn khóa mới.

### Chứng minh các truy vấn

- Bất biến cho biết dữ liệu ở khóa x là đúng tần suất; nếu không có khóa, tần suất là 0.
- `lower_bound(x)` trả khóa đầu tiên `>=x`. Mọi khóa đều có tần suất dương, nên đó là giá trị cần tìm hoặc không có đáp án nếu trả `end()`.
- `upper_bound(x)` tới sau mọi khóa `<=x`. Nếu không thể lùi thì không có đáp án; nếu lùi được, khóa ngay trước là giá trị lớn nhất `<=x`.

Các phép thêm và xóa giữ bất biến, nên quy nạp theo dãy thao tác cho mọi câu trả lời đúng.

## 9. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
#include <map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    cin >> queryCount;
    map<long long, long long> frequency;

    for (int query = 0; query < queryCount; ++query) {
        int type;
        long long x;
        cin >> type >> x;

        if (type == 1) {
            ++frequency[x];
        } else if (type == 2) {
            auto it = frequency.find(x);
            if (it != frequency.end()) {
                --it->second;
                if (it->second == 0) {
                    frequency.erase(it);
                }
            }
        } else if (type == 3) {
            auto it = frequency.find(x);
            cout << (it == frequency.end() ? 0LL : it->second)
                 << '\n';
        } else if (type == 4) {
            auto it = frequency.lower_bound(x);
            if (it == frequency.end()) {
                cout << "NONE\n";
            } else {
                cout << it->first << '\n';
            }
        } else if (type == 5) {
            auto it = frequency.upper_bound(x);
            if (it == frequency.begin()) {
                cout << "NONE\n";
            } else {
                --it;
                cout << it->first << '\n';
            }
        }
    }
    return 0;
}
```

Mã dựa trên hợp đồng loại thao tác thuộc `1..5`. Trong thao tác xóa, sau `frequency.erase(it)` không đọc lại `it`. Trong thao tác tìm trước, chỉ giảm iterator sau khi kiểm tra nó không phải `begin()`.

Không in thêm kết quả cho thao tác thêm hoặc xóa, vì đề chỉ yêu cầu đầu ra cho các loại `3,4,5`.

### Độ phức tạp

Gọi `D` là số khóa phân biệt hiện có, `D<=Q`. Mỗi thao tác thực hiện một số hằng số lần tìm hoặc sửa dữ liệu có chi phí `O(log(D+1))` theo cận gộp.

- Tổng thời gian: `O(Q log(Q+1))`.
- Bộ nhớ: `O(D)`, tối đa `O(Q)`.

Mỗi lần xuất hiện tăng một bộ đếm, không tạo một nút riêng nếu khóa đã có. Tuy nhiên, map có phần quản lý cho từng khóa; không xem một nút map chỉ tốn đúng số byte của hai số nguyên rồi coi đó là bộ nhớ tiến trình chính xác.

Chương trình dùng `long long` cho khóa và tần suất. Theo giới hạn, một tần suất không vượt `Q`; dùng kiểu này cũng phù hợp khi sau đó tính tổng hoặc số cặp từ các tần suất.

## 10. Cấu trúc băm khi chỉ cần tra khóa chính xác

Giả sử chỉ còn các thao tác thêm, xóa một bản sao và hỏi tần suất, không có loại `4,5`. Có thể thay map bằng:

```cpp
std::unordered_map<long long, long long> frequency;
```

Ý nghĩa `find`, `operator[]`, `erase` tương tự về khóa và dữ liệu. Nhưng cấu trúc không duy trì thứ tự và không có `lower_bound`, `upper_bound` theo giá trị khóa.

Duyệt từ `begin()` không cho khóa nhỏ nhất. Muốn tìm min bằng cách quét mọi khóa vẫn tốn `O(D)` mỗi lần; dùng băm không làm thao tác đó thành hằng số.

### Chi phí trung bình và trường hợp xấu nhất

Các thao tác tìm, thêm hoặc xóa theo khóa của bảng băm có chi phí trung bình hằng số theo đặc tính băm phù hợp. Trường hợp xấu nhất có thể tuyến tính theo số phần tử nếu nhiều khóa tập trung vào cùng nhóm và phải kiểm tra nhiều phần tử.

Vì vậy:

- Thuật toán dùng Q thao tác băm thường được mô tả có thời gian trung bình `O(Q)` khi mỗi thao tác trung bình hằng số.
- Không có bảo đảm xấu nhất `O(Q)` chỉ từ tên `unordered_map`.
- Với map có thứ tự, cận tìm khóa theo logarit không cần giả thiết phân bố băm.

Điều này không làm bảng băm thành một lựa chọn sai. Nó xác định đúng loại bảo đảm và nhu cầu truy vấn mà ta đang dùng.

### reserve và hệ số tải

Khi dự kiến số khóa có thể đạt gần Q, có thể chuẩn bị:

```cpp
std::unordered_map<long long, long long> frequency;
frequency.max_load_factor(0.7f);
frequency.reserve(static_cast<std::size_t>(queryCount));
```

Cần header `<unordered_map>` cùng các khai báo kiểu phù hợp. `reserve` chuẩn bị số bucket theo số phần tử dự kiến và hệ số tải, giúp giảm việc thay đổi kích thước bảng khi chèn.

Nó không tạo sẵn Q khóa, không tăng `size()` thành Q, và không chứng minh mọi khóa đã được phân bố tốt. Hệ số tải nhỏ hơn có thể tăng bộ nhớ; không coi một giá trị cố định là tối ưu cho mọi môi trường.

Nếu chỉ có ít khóa phân biệt nhưng rất nhiều lần xuất hiện, việc dự trữ theo Q có thể nhiều hơn cần thiết. Ước lượng theo số khóa sẽ lưu, không chỉ tổng số lần xuất hiện đầu vào.

## 11. Ví dụ ứng dụng băm: đếm cặp có tổng bằng T

Cho dãy, cần đếm các cặp chỉ số `i<j` sao cho `a[i]+a[j]=T`.

Với mỗi phần tử hiện tại `x`, đối tác phải là `T-x`. Giữ tần suất những phần tử đã đi qua:

```cpp
long long answer = 0;
std::unordered_map<long long, long long> frequency;

for (long long x : a) {
    auto it = frequency.find(target - x);
    if (it != frequency.end()) {
        answer += it->second;
    }
    ++frequency[x];
}
```

Đoạn mã giả định `a`, `target` đã được cung cấp, có header và miền số làm `target-x` cùng đáp án nằm trong `long long`.

Tra đối tác **trước khi tăng** tần suất x, nên chỉ ghép với chỉ số trước, không tự ghép một phần tử với chính nó. Mỗi cặp được đếm khi gặp chỉ số lớn hơn, không đếm lại theo chiều ngược.

Với `[2,2,2]`, `T=4`, ba bước lần lượt cộng `0,1,2`, tổng bằng `3`. Một `unordered_set` chỉ ghi sự tồn tại của `2` sẽ làm mất số đối tác.

Có thể dùng map thay bảng băm để giữ cùng công thức với thời gian `O(n log(n+1))`. Tập thao tác ở đây không cần thứ tự; băm là một lựa chọn để giảm chi phí trung bình, không phải một thay đổi về cách đếm.

Nếu mỗi phần tử và mục tiêu trong `[-10^9,10^9]`, hiệu `target-x` nằm trong `[-2*10^9,2*10^9]`, được chứa an toàn bằng `long long`. Với `n=200000`, số cặp tối đa `n(n-1)/2=19999900000` cũng cần kiểu lớn hơn int 32 bit.

## 12. Bộ so sánh quyết định khóa tương đương trong cấu trúc có thứ tự

`set` và `map` dùng bộ so sánh để xác định cả thứ tự lẫn việc hai khóa có được coi là tương đương hay không.

Hai khóa `a,b` tương đương theo comparator `comp` khi:

\[
!comp(a,b)\quad\text{và}\quad!comp(b,a).
\]

Với so sánh số học `<`, điều này trùng bằng nhau. Với comparator tùy chỉnh, nó có thể khác phép `==` của kiểu dữ liệu.

Ví dụ chỉ so chuỗi theo độ dài:

```cpp
struct ByLength {
    bool operator()(const std::string& a,
                    const std::string& b) const {
        return a.size() < b.size();
    }
};
```

Trong `set<string,ByLength>`, hai chuỗi `"ab"` và `"cd"` tương đương, nên chỉ giữ tối đa một chuỗi độ dài `2`. Nếu muốn giữ cả hai, cần phá hòa theo nội dung hoặc lưu khóa như cặp `(độ dài,chuỗi)`.

Một `set<pair<long long,int>>` với so sánh mặc định sắp theo giá trị đầu, rồi mã chỉ số khi giá trị bằng nhau. Nó có thể phân biệt các lần xuất hiện bằng mã riêng, nhưng khi đó thao tác tìm kiếm cũng phải tôn trọng kiểu khóa cặp.

### Comparator phải là quan hệ thứ tự nghiêm ngặt phù hợp

Không dùng `<=` thay `<` trong comparator của set hoặc map. Một khóa không được đứng trước chính nó; các quan hệ so sánh phải nhất quán và bắc cầu theo yêu cầu thứ tự của container.

Không sửa dữ liệu bên ngoài mà comparator dựa vào khi các khóa vẫn còn trong cấu trúc, làm thứ tự giữa chúng thay đổi âm thầm. Container không tự sắp xếp lại mọi nút khi một tiêu chí bên ngoài bị đổi.

Khóa trong set và khóa của map cũng không được tùy ý sửa qua iterator. Muốn đổi khóa bằng cách đơn giản, xóa bản ghi cũ rồi thêm khóa mới; với map cần giữ dữ liệu đi kèm trước khi xóa nếu còn dùng.

### Băm và bằng nhau phải tương thích

Với khóa tùy chỉnh trong `unordered_*`, hàm kiểm tra bằng nhau và hàm hash phải nhất quán: hai khóa được coi là bằng nhau cần cho cùng mã hash.

Hai khóa khác nhau có thể có cùng hash; đó là va chạm, không có nghĩa chúng là một khóa. Container còn dùng phép kiểm tra tương đương để phân biệt.

Nếu dùng một kiểu khóa ghép, không giả định mọi kiểu đó đã có hash mặc định theo chuẩn C++17. Chọn một cách biểu diễn có hỗ trợ hoặc cung cấp hàm hash và equality phù hợp trước khi dùng.
## 13. Iterator và vòng đời của phần tử

Iterator là cách chỉ tới một phần tử của container, không phải một bản sao vĩnh viễn của phần tử đó. Sau khi thay đổi container, cần biết iterator nào còn dùng được.

### Với set, multiset và map

Việc thêm một phần tử không làm các iterator đang trỏ tới những phần tử cũ mất hiệu lực. Xóa một phần tử làm iterator tới chính phần tử đó mất hiệu lực; iterator tới những phần tử khác vẫn được giữ.

Điều này không cho phép đọc một iterator sau khi đã xóa phần tử của nó:

```cpp
auto it = frequency.find(x);
if (it != frequency.end()) {
    frequency.erase(it);
    // Khong doc it->first hoac it->second o day.
}
```

Nếu cần xóa trong lúc duyệt một map có thứ tự, có thể dùng iterator trả về sau xóa:

```cpp
for (auto it = frequency.begin(); it != frequency.end(); ) {
    if (it->second == 0) {
        it = frequency.erase(it);
    } else {
        ++it;
    }
}
```

Đây là mẫu thao tác riêng để minh họa cách duyệt an toàn. Bài túi số đã xóa khóa ngay khi tần suất về 0 nên không cần một lượt dọn bảng bổ sung.

Không tăng iterator đã bị xóa bằng một lệnh `++it` sau `erase(it)`. Cũng không xóa khóa của phần tử đang duyệt trong một vòng range-for rồi tiếp tục như thể iterator nội bộ chưa đổi.

### Với bảng băm

Một lần thêm có thể làm bảng băm đổi số bucket, thường gọi là rehash. Rehash có thể làm mọi iterator của bảng mất hiệu lực. `reserve` hoặc `rehash` cũng cần được xét theo quy tắc đó.

Đối với các container unordered ở đây, rehash không làm tham chiếu hoặc con trỏ tới những phần tử vẫn tồn tại mất hiệu lực; nhưng sự khác nhau đó không cứu một iterator đã không còn hợp lệ.

Một mẫu nên tránh là giữ iterator từ trước, chèn thêm nhiều khóa rồi dùng lại iterator mà không biết có rehash hay không. Nếu cần tra lại, dùng khóa để `find` sau khi hoàn tất các phép thêm liên quan.

Xóa một phần tử trong unordered container làm iterator tới phần tử bị xóa mất hiệu lực. Không dùng đặc tính của cấu trúc có thứ tự để suy ra mọi thao tác băm đều có cùng quy tắc iterator.

## 14. Có thứ tự không có nghĩa truy cập được theo thứ hạng trong O(log N)

Iterator của set, multiset và map không phải iterator truy cập ngẫu nhiên. Không viết:

```cpp
auto it = values.begin() + k;
```

như với vector.

Có thể đi `k` bước bằng `std::advance`, nhưng số bước di chuyển là tuyến tính theo khoảng cách. Tương tự:

```cpp
std::distance(values.begin(), values.lower_bound(x))
```

có thể tốn thời gian tuyến tính do phải đi qua các phần tử, dù `lower_bound` thành viên đã tìm được biên trong thời gian logarit.

Vì vậy một bài cần liên tục hỏi số khóa nhỏ hơn x hoặc phần tử thứ k không tự có lời giải logarit chỉ bằng cách dùng set rồi gọi distance.

Tùy miền dữ liệu và luồng thao tác, có thể cần cấu trúc đếm theo tọa độ như Fenwick tree, segment tree hoặc một cây hỗ trợ thứ hạng phù hợp với môi trường. Phải phân tích thao tác thật sự của cấu trúc đã chọn, không gán mọi truy vấn có thứ tự cùng cận logarit.

### Khi dữ liệu không thay đổi, vector đã sắp có thể đơn giản hơn

Nếu chỉ cần đọc dữ liệu một lần, sắp rồi hỏi có khóa hoặc tìm biên:

- Sắp vector tốn `O(N log N)`.
- `lower_bound`, `upper_bound` trên vector dùng truy cập ngẫu nhiên, tìm trong `O(log N)`.
- Số lần xuất hiện của x có thể tính bằng hiệu hai chỉ số biên trong `O(log N)`.

Không cần một container động nếu đề không có thêm hoặc xóa giữa các truy vấn. Ngược lại, chèn hoặc xóa giữa vector có thể dịch chuyển nhiều phần tử và tốn `O(N)`.

### Khi miền khóa nhỏ

Nếu mọi khóa nằm trong `0..U` với U nhỏ, một vector tần suất có thể tra hoặc cập nhật từng khóa trong `O(1)` và không cần hash.

Nhưng tìm kế cận bằng cách quét từ x có thể tốn `O(U)` mỗi lần. Bảng tần suất trực tiếp giải tốt thao tác theo khóa, chưa tự giải mọi truy vấn có thứ tự.

Nếu khóa lên tới `10^9`, không tạo một mảng theo toàn miền chỉ vì các thao tác tăng tần suất trông đơn giản. Hãy chọn cấu trúc lưu những khóa thật sự xuất hiện, hoặc nén tọa độ khi bài cho phép đọc trước và giữ đủ các thông tin cần thiết.

## 15. Cách đọc độ phức tạp mà không bỏ số phần tử được trả ra

Gọi N là số phần tử trong container, D là số khóa phân biệt và r là số bản ghi tương đương với khóa đang hỏi.

| Thao tác | Cận cần nhớ |
|---|---|
| `set/map.find`, `lower_bound`, `upper_bound` | `O(log(N+1))` theo cận gộp |
| Thêm một phần tử vào cấu trúc có thứ tự | `O(log(N+1))` theo cận gộp |
| `multiset.count(x)` | `O(log(N+1)+r)` |
| Xóa mọi bản sao x trong multiset | `O(log(N+1)+r)` |
| Duyệt mọi phần tử của một set/map | `O(N)` |
| Tra khóa chính xác trong unordered container | Trung bình hằng số, xấu nhất tuyến tính |
| Duyệt r phần tử trả về | Ít nhất theo số r phần tử thực sự duyệt |

Xóa một phần tử bằng iterator của các container có thứ tự có bảo đảm khấu hao hằng số cho thao tác xóa đó. Tuy nhiên, nếu trước đó cần `find(x)` để lấy iterator, cả quá trình tìm rồi xóa vẫn có chi phí logarit theo lần tìm.

Cận cộng r không phải một chi tiết nhỏ nếu một khóa có rất nhiều bản sao. Ví dụ multiset có N lần xuất hiện của cùng giá trị và được hỏi `count` N lần có thể tạo công việc bậc hai theo số bản sao được đi qua. Map tần suất giữ một số đếm cho khóa đó nên việc đọc dữ liệu sau khi tìm không phải duyệt từng bản sao.

Phải dùng đúng đại lượng khi báo cáo: map tần suất có D nút, còn multiset lưu từng lần xuất hiện có N phần tử. D có thể nhỏ hơn N rất nhiều, nhưng vẫn có thể bằng N khi mọi giá trị khác nhau.

## 16. Những lỗi thường gặp khi giải đề

### Chọn set dù phần tử trùng ảnh hưởng đáp án

Với `[5,5]`, set chỉ giữ một khóa. Nếu đề yêu cầu xóa một bản sao rồi hỏi còn 5 không, việc mất tần suất từ đầu làm không thể xử lý đúng hai lần xóa.

### Xóa hết bằng erase(x) khi chỉ muốn xóa một bản sao

Trong multiset, `erase(x)` xóa cả nhóm tương đương. Dùng `find` rồi `erase(iterator)` nếu cần đúng một lần xuất hiện.

### Tạo khóa rỗng khi hỏi tần suất

`frequency[x]` có thể thêm khóa. Nếu map đại diện các giá trị đang tồn tại và còn được dùng cho lower_bound, một khóa có tần suất 0 làm sai truy vấn kế cận.

Dùng `find` khi mục tiêu là đọc mà không thêm. Thao tác thêm mới dùng operator[] có chủ ý.

### Giảm tần suất của khóa không có

`--frequency[x]` khi x chưa xuất hiện tạo khóa với dữ liệu 0 rồi giảm thành -1. Điều này phá ý nghĩa túi số và bất biến mọi tần suất dương.

Kiểm tra `find` trước khi xóa một lần xuất hiện.

### Nhầm map.count(x) với số lần xuất hiện

Map chỉ có tối đa một khóa x, nên `count` chỉ trả 0 hoặc 1. Tần suất nằm trong `second` do chương trình lưu.

### Trừ 1 khỏi begin hoặc đọc end

Tìm predecessor phải kiểm tra có phần tử để lùi. Tìm successor phải kiểm tra iterator khác end trước khi đọc. Các ca túi rỗng và x nằm ngoài mọi khóa kiểm tra trực tiếp những biên này.

### Cho rằng unordered giữ thứ tự nhỏ nhất tới lớn nhất

Thứ tự duyệt không phải thứ tự khóa. Đọc begin của unordered_map không tìm được khóa nhỏ nhất; lower_bound theo giá trị cũng không phải thao tác mà cấu trúc đó cung cấp.

### Dùng thuật toán lower_bound chung rồi báo thời gian cây

Tìm kiếm bằng iterator của set không có truy cập ngẫu nhiên. Dùng hàm thành viên để khai thác cấu trúc theo thứ tự thay vì duyệt iterator tuyến tính.

### Dùng comparator không phân biệt những khóa cần giữ riêng

Chỉ so một thuộc tính có thể khiến hai đối tượng khác nhau được coi là cùng khóa. Thêm mã hoặc thuộc tính phá hòa nếu chúng phải được lưu riêng.

### Quên đặt lại dữ liệu giữa các test

Một map hoặc set khai báo ngoài vòng test không tự rỗng khi đọc test mới. Khởi tạo cấu trúc riêng hoặc clear đúng phạm vi theo mô hình bài; không để khóa của dữ liệu trước tham gia truy vấn mới.

## 17. Ca kiểm tra cho bài túi số

Mỗi hàng mô tả một chuỗi thao tác độc lập bắt đầu từ túi rỗng. Dấu chấm phẩy chỉ ngăn cách thao tác; đầu vào thực tế ghi mỗi thao tác trên một dòng.

| Chuỗi thao tác | Các kết quả theo thứ tự hỏi | Điều cần kiểm tra |
|---|---|---|
| `3 5; 4 5; 5 5` | `0, NONE, NONE` | Túi rỗng và hỏi không tạo khóa |
| `1 5; 1 5; 2 5; 3 5` | `1` | Xóa đúng một bản sao |
| `1 5; 2 5; 4 3` | `NONE` | Xóa khóa khi tần suất về 0 |
| `2 9; 3 9; 4 0` | `0, NONE` | Xóa một khóa chưa có |
| `1 2; 1 5; 1 9; 4 5; 5 5` | `5, 5` | Cả hai truy vấn đều bao gồm dấu bằng |
| `1 2; 1 5; 1 9; 4 6; 5 6` | `9, 5` | Tìm hai phía khi khóa hỏi không tồn tại |
| `1 2; 4 3; 5 1` | `NONE, NONE` | Không có successor hoặc predecessor |
| `1 -5; 1 0; 1 -5; 3 -5; 4 -4; 5 -4` | `2, 0, -5` | Số âm, 0 và tần suất trùng |
| `3 100; 5 200` | `0, NONE` | Không để operator[] của một phép hỏi tạo khóa ma |

Có thể thêm nhiều lần cùng một khóa để phân biệt số phần tử với số khóa. Một họ dữ liệu khác chèn toàn khóa khác nhau kiểm tra kích thước D tăng tới gần Q.

### Đối chiếu với vector nhỏ

Một cách làm đơn giản cho dữ liệu nhỏ là giữ vector mọi lần xuất hiện:

- Thêm: `push_back(x)`.
- Xóa: tìm một vị trí bằng x rồi xóa đúng vị trí đó nếu có.
- Tần suất: quét và đếm.
- Successor: quét mọi phần tử, giữ giá trị nhỏ nhất `>=x`.
- Predecessor: quét mọi phần tử, giữ giá trị lớn nhất `<=x`.

Mỗi thao tác có thể tốn tuyến tính nhưng logic trực tiếp. Dùng cờ có đáp án cho hai truy vấn kế cận, tránh chọn sentinel 0 vì khóa có thể âm hoặc dương.

Sinh các chuỗi ngắn trên miền khóa nhỏ như `[-3,3]` để tạo nhiều trùng và nhiều thao tác xóa khóa không tồn tại. So kết quả sau từng truy vấn và có thể so tổng tần suất với độ dài vector sau mỗi cập nhật.

Bộ đối chiếu nên thao tác trực tiếp trên các lần xuất hiện, không sao chép lại cùng map tần suất với cùng cách tìm biên; như vậy các lỗi xóa một hay xóa hết dễ được phát hiện hơn.

## 18. Tính chất giúp kiểm tra trạng thái cấu trúc

Với map quản lý túi theo bất biến đã nêu:

- Mọi dữ liệu tần suất đều dương.
- Tổng dữ liệu bằng số lần thêm đã thành công trừ số lần xóa một bản sao đã thật sự thực hiện.
- Thêm x rồi xóa một bản sao x đưa túi về trạng thái cũ.
- Xóa một khóa không có không làm thay đổi dữ liệu.
- Truy vấn loại 3,4,5 không thay đổi số khóa hoặc tổng tần suất.
- Nếu successor tồn tại, giá trị đó không nhỏ hơn x và có tần suất dương.
- Nếu predecessor tồn tại, giá trị đó không lớn hơn x và có tần suất dương.
- Nếu x đang có, cả successor `>=x` và predecessor `<=x` tại x đều trả x.

Các tính chất kiểm tra điều kiện cần. Một successor hợp lệ nhưng không phải nhỏ nhất vẫn có thể qua phần kiểm tra chỉ xét dấu >=; cần đối chiếu thêm với mọi khóa hoặc bản vector nhỏ.

Đối với bài đếm cặp, dùng các họ có đáp án suy được: không có đối tác thì 0; N phần tử cùng bằng x với mục tiêu `2*x` thì có `N(N-1)/2` cặp. Kiểm tra tràn của `2*x` và phép nhân đếm cặp theo giới hạn thật trước khi viết chúng trong bộ kiểm tra.

Các ca và phương pháp trong bài được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 19. Quy trình chọn và kiểm tra cấu trúc

1. Liệt kê chính xác thao tác cần hỗ trợ, gồm cả xóa một hay xóa mọi bản sao.
2. Xác định khóa là giá trị hay một đối tượng có mã riêng; chốt ý nghĩa của trùng khóa.
3. Xác định dữ liệu đi kèm như tần suất hoặc chi phí tốt nhất.
4. Kiểm tra có cần thứ tự, kế cận hoặc chỉ tra khóa chính xác.
5. Chọn cấu trúc và đánh giá cận theo số khóa hoặc số lần xuất hiện phù hợp.
6. Viết bất biến: khóa nào được phép tồn tại, dữ liệu có thể bằng 0 không, hỏi có được thay đổi cấu trúc không.
7. Kiểm tra iterator rỗng, đầu, cuối và vòng đời sau thêm hoặc xóa.
8. Đối chiếu chuỗi thao tác nhỏ, đặc biệt giá trị trùng và khóa không có.
9. Kiểm tra kiểu số của khóa, tần suất, tổng hoặc số cặp được tính từ dữ liệu.

Nếu bị WA trên thao tác xóa, kiểm tra overload erase và việc xóa khóa tần suất 0. Nếu RE ở truy vấn kế cận, kiểm tra end, begin và iterator đã bị xóa. Nếu TLE, kiểm tra count của multiset, distance tuyến tính hoặc một lượt quét toàn bảng băm cho mỗi câu hỏi theo thứ tự.

Nhận diện nhu cầu chính xác giúp tránh việc dùng một cấu trúc phức tạp hơn cần thiết, đồng thời tránh gán cho cấu trúc đơn giản những thao tác mà nó không hỗ trợ hiệu quả.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Dữ liệu [5,2,5] làm set.size(), multiset.size() và map tần suất.size() khác nhau thế nào?

**Gợi ý giải:** Set có 2 khóa, multiset có 3 lần xuất hiện, map tần suất có 2 khóa với dữ liệu lần lượt là 1 và 2. Tổng tần suất bằng 3.

### Câu 2: Muốn xóa một lần xuất hiện x khỏi multiset thì gọi erase(x) có đúng không?

**Gợi ý giải:** Không trong trường hợp có nhiều bản sao. `erase(x)` xóa cả nhóm tương đương. Tìm một iterator bằng find, kiểm tra khác end rồi erase iterator đó.

### Câu 3: Vì sao frequency[x] có thể gây sai khi chỉ muốn hỏi số lần xuất hiện?

**Gợi ý giải:** Nó tạo khóa chưa có với dữ liệu 0. Nếu map còn dùng cho truy vấn kế cận, khóa không có phần tử thật vẫn có thể được trả về. Dùng find để đọc không chèn.

### Câu 4: map.count(x) có cho tần suất của x trong túi không?

**Gợi ý giải:** Không. Nó chỉ nói khóa x có trong map hay không, nên trả 0 hoặc 1. Tần suất được lưu trong mapped value, tức second.

### Câu 5: Tìm khóa lớn nhất không vượt x bằng hàm nào?

**Gợi ý giải:** Lấy upper_bound(x), kiểm tra có thể lùi khỏi vị trí đó hay không, rồi giảm một bước. Nếu iterator bằng begin thì không có khóa phù hợp.

### Câu 6: unordered_map có phù hợp khi cần lower_bound theo giá trị khóa không?

**Gợi ý giải:** Không trực tiếp. Nó hỗ trợ tra khóa chính xác nhưng không duy trì thứ tự lớn nhỏ. Dùng map hoặc một cấu trúc khác phù hợp với các thao tác của đề.

### Câu 7: reserve cho bảng băm có chứng minh mọi thao tác xấu nhất là O(1) không?

**Gợi ý giải:** Không. Nó giúp chuẩn bị bucket và giảm rehash khi thêm, nhưng không loại mọi khả năng phân bố hash xấu. Phải phân biệt chi phí trung bình với cận trường hợp xấu nhất.

### Câu 8: Set có thứ tự thì distance(begin,lower_bound(x)) có luôn O(log N) không?

**Gợi ý giải:** Không. Tìm biên bằng hàm thành viên có cận logarit, nhưng đi iterator từ đầu tới biên có thể tuyến tính. Bài hỏi thứ hạng cần một cấu trúc hỗ trợ đếm hoặc truy cập thứ hạng phù hợp.