# Viết hàm so sánh đúng và sử dụng thư viện chuẩn

Sắp xếp, tìm kiếm nhị phân, hàng đợi ưu tiên và tập hợp có thứ tự đều dựa vào một quan hệ so sánh. Nếu quan hệ đó sai, chương trình có thể cho thứ tự bất ngờ, bỏ mất đối tượng hoặc vi phạm tiền điều kiện của thư viện. Việc mã biên dịch thành công không chứng minh hàm so sánh hợp lệ.

Trong lập trình thi đấu, bạn cần làm rõ hai việc trước khi dùng công cụ: **thứ tự mà bài yêu cầu** và **ý nghĩa mà thư viện gán cho hàm so sánh**. Sau đó, kiểm tra các trường hợp hòa, kiểu số, trạng thái dữ liệu và điều kiện áp dụng của thao tác tiếp theo.

Các ví dụ chính trong bài dùng C++17. Một số ví dụ Python giúp đối chiếu cách dùng khóa sắp xếp; không nên sao chép nguyên một giao diện giữa hai ngôn ngữ.

## 1. Hàm so sánh không phải hàm kiểm tra nhỏ hơn hoặc bằng

Với `std::sort`, hàm:

```cpp
bool comp(const Item& a, const Item& b);
```

trả `true` khi `a` phải đứng **trước** `b` theo quan hệ đang định nghĩa.

Ví dụ:

```cpp
return a.value < b.value;  // Tang dan theo value.
return a.value > b.value;  // Giam dan theo value.
```

Nếu hai đối tượng tương đương theo mọi khóa đang dùng, hàm phải trả `false` cho cả hai chiều.

```text
comp(a, b) = false
comp(b, a) = false
```

Điều này không bắt buộc `a` và `b` giống nhau ở mọi trường. Nó chỉ nói quan hệ sắp xếp hiện tại không phân biệt chúng.

Hàm dùng `<=` là lỗi điển hình:

```cpp
// Sai cho vai tro comparator cua std::sort.
return a.value <= b.value;
```

Với `a` so với chính nó, hàm trả `true`, trong khi một đối tượng không thể phải đứng trước chính nó theo thứ tự nghiêm ngặt.

## 2. Thứ tự yếu nghiêm ngặt là gì?

Các thao tác có thứ tự của thư viện C++ thường yêu cầu quan hệ đáp ứng **thứ tự yếu nghiêm ngặt**. Có thể hiểu qua bốn yêu cầu:

1. **Không tự đứng trước:** `comp(a, a)` luôn `false`.
2. **Không đứng trước lẫn nhau:** nếu `comp(a, b)` là `true`, `comp(b, a)` phải là `false`.
3. **Bắc cầu của quan hệ trước:** nếu `a` trước `b` và `b` trước `c`, thì `a` phải trước `c`.
4. **Bắc cầu của quan hệ tương đương:** nếu hai chiều đều `false` được xem là tương đương, các lớp tương đương ấy phải nhất quán.

Yêu cầu thứ hai là một hệ quả của các điều kiện thích hợp nhưng vẫn rất hữu ích để tự kiểm tra mã.

Đặt:

```text
a ~ b khi không comp(a, b) và cũng không comp(b, a).
```

Nếu `a ~ b` và `b ~ c`, cần có `a ~ c`. Bên trong một lớp tương đương, các đối tượng có thể khác nhau về thông tin không được dùng làm khóa.

Không cần chứng minh lại toàn bộ lý thuyết cho mỗi bộ so sánh nhiều khóa. Nếu từng khóa có một thứ tự hợp lệ và bạn so theo thứ tự từ khóa chính đến khóa phụ một cách nhất quán, cách so từ điển thường là một cấu trúc dễ kiểm tra.

Nếu vi phạm hợp đồng so sánh, không nên kỳ vọng thư viện chỉ trả một thứ tự hơi khác mong muốn. Chương trình đã không đáp ứng điều kiện sử dụng thuật toán; hành vi và kết quả không còn được bảo đảm theo cách bạn cần.

## 3. So sánh nhiều khóa: quyết định lần lượt

Giả sử cần xếp thí sinh theo:

1. Điểm giảm dần.
2. Nếu bằng điểm, thời gian phạt tăng dần.
3. Nếu vẫn bằng, mã thí sinh tăng dần.

Có thể viết:

```cpp
struct Result {
    long long score;
    long long penalty;
    int id;
};

bool comes_before(const Result& a, const Result& b) {
    if (a.score != b.score) {
        return a.score > b.score;
    }
    if (a.penalty != b.penalty) {
        return a.penalty < b.penalty;
    }
    return a.id < b.id;
}
```

Mỗi khóa phụ chỉ được xét khi mọi khóa trước đó bằng nhau. Cách viết này thể hiện rõ các hướng tăng, giảm khác nhau và không cần đổi dấu số để đảo thứ tự.

Nếu mọi khóa bằng nhau, nhánh cuối trả `false`. Nếu đổi vai hai đối tượng, kết quả được quyết định tại cùng khóa đầu tiên khác nhau và theo hướng ngược lại, nên không có tình trạng cả hai cùng đứng trước nhau.

### Một lỗi gộp điều kiện phổ biến

```cpp
// Sai voi yeu cau uu tien score truoc penalty.
return a.score > b.score || a.penalty < b.penalty;
```

Nếu A có điểm cao hơn nhưng thời gian phạt cũng lớn hơn B, so A với B đúng nhờ điểm, còn so B với A cũng có thể đúng nhờ thời gian phạt. Hai đối tượng cùng bị xem là đứng trước nhau.

Điều kiện đúng cần nói rằng chỉ dùng thời gian phạt khi điểm bằng nhau. Viết theo các nhánh thường dễ đọc và dễ kiểm tra hơn một biểu thức logic dài.

## 4. Tránh phép trừ và đổi dấu không cần thiết

### 4.1. `std::sort` cần `bool`, không cần số âm hoặc dương

Trong một số giao diện khác, hàm so sánh trả số âm, `0` hoặc số dương. `std::sort` không dùng giao diện đó.

```cpp
// Sai: gia tri am va duong deu chuyen thanh true khi khac 0.
return a.value - b.value;
```

Khi hai giá trị khác nhau, cả hiệu dương lẫn hiệu âm đều chuyển thành `true`. Ngoài ra, phép trừ còn có thể tràn kiểu số.

Dùng trực tiếp:

```cpp
return a.value < b.value;
```

### 4.2. Đảo thứ tự bằng quan hệ, không nhất thiết bằng đổi dấu

Để xếp giảm dần, dùng `>` thay vì tạo khóa `-value` trong kiểu số có dấu cố định khi chưa tính cận. Giá trị nhỏ nhất của kiểu có dấu có thể không có số đối biểu diễn được trong cùng kiểu.

Tương tự, so `abs(a)` có thể gặp vấn đề nếu `a` là số nguyên nhỏ nhất và trị tuyệt đối không vừa kiểu. Nếu đề cần thứ tự theo trị tuyệt đối, phải chọn biểu diễn và cận đủ an toàn.

### 4.3. So tỉ lệ bằng tích chéo phải tính phạm vi

Để so `a/b` và `c/d` với `b, d > 0`, có thể so `a*d` với `c*b`. Điều này tránh một số sai số chia số thực, nhưng hai tích có thể vượt kiểu dù từng đầu vào vừa kiểu.

Cần tính cận và dùng một cách biểu diễn hoặc phép so phù hợp. Không thể coi tích chéo luôn an toàn hơn chỉ vì không dùng số thực. Nếu mẫu có thể âm, hướng bất đẳng thức cũng phải được chuẩn hóa hoặc phân tích lại.

## 5. Các đối tượng bằng khóa và sắp xếp ổn định

`std::sort` không bảo đảm giữ thứ tự đầu vào giữa các đối tượng tương đương theo comparator.

Giả sử chỉ so theo điểm:

```cpp
return a.score > b.score;
```

Hai thí sinh cùng điểm có thể đổi vị trí sau sắp xếp. Điều này không làm comparator sai nếu bài cho phép mọi thứ tự trong trường hợp hòa.

Có hai yêu cầu khác cần phân biệt:

- Muốn hòa điểm thì xếp theo mã tăng dần: thêm mã làm khóa phụ.
- Muốn hòa điểm thì giữ thứ tự xuất hiện ban đầu: dùng sắp xếp ổn định theo điểm hoặc lưu vị trí đầu vào làm khóa phụ phù hợp.

`std::stable_sort` giữ thứ tự tương đối của những đối tượng tương đương theo comparator. Việc dùng nó không sửa được một comparator vi phạm thứ tự yếu nghiêm ngặt, và chi phí bộ nhớ của cách sắp xếp cũng cần được tính theo môi trường, cách triển khai.

Nếu đã thêm mã khác nhau làm khóa phụ, hai đối tượng cùng điểm nhưng khác mã không còn tương đương theo comparator. Khi đó, tính ổn định không có nghĩa giữ nguyên thứ tự của chúng theo điểm riêng lẻ.

## 6. Ví dụ hoàn chỉnh: xếp kết quả theo ba khóa

Đầu vào gồm `n`, sau đó mỗi dòng là `score penalty id`. Giả sử các điểm và thời gian phạt vừa kiểu 64 bit, mã vừa kiểu `int`, số đối tượng phù hợp giới hạn bộ nhớ. Cần in các mã theo thứ tự đã mô tả ở mục 3.

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Result {
    std::int64_t score;
    std::int64_t penalty;
    int id;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::vector<Result> results(n);
    for (auto& result : results) {
        std::cin >> result.score >> result.penalty >> result.id;
    }

    std::sort(results.begin(), results.end(),
              [](const Result& a, const Result& b) {
                  if (a.score != b.score) {
                      return a.score > b.score;
                  }
                  if (a.penalty != b.penalty) {
                      return a.penalty < b.penalty;
                  }
                  return a.id < b.id;
              });

    for (const auto& result : results) {
        std::cout << result.id << '\n';
    }

    return 0;
}
```

Ví dụ:

| Điểm | Phạt | Mã |
| --- | --- | --- |
| 100 | 50 | 8 |
| 120 | 80 | 3 |
| 100 | 20 | 9 |
| 100 | 20 | 2 |

Thứ tự mã là `3, 2, 9, 8`: điểm `120` đứng trước; trong nhóm điểm `100`, phạt `20` đứng trước `50`; hai người cùng phạt `20` theo mã tăng dần.

Comparator chỉ đọc dữ liệu và thực hiện số thao tác hằng số. `std::sort` dùng `O(n log n)` phép so sánh theo bảo đảm của thuật toán sắp xếp tương ứng, nên thời gian ở đây là `O(n log n)`. Mảng dữ liệu dùng `O(n)` bộ nhớ; bộ nhớ phụ của sắp xếp phải được phân biệt với phần lưu đầu vào.

Dùng tham chiếu `const` giúp tránh sao chép đối tượng trong mỗi lần so sánh và thể hiện rằng hàm không sửa hai phần tử đang so.

## 7. Khóa có sẵn và thứ tự từ điển

Các kiểu như `std::pair` và `std::tuple` có thứ tự từ điển phù hợp khi muốn so các thành phần theo thứ tự đã định và cùng hướng so mặc định.

Ví dụ, với cặp `(finish, start)` kiểu số nguyên, thứ tự mặc định sẽ ưu tiên `finish` tăng dần rồi `start` tăng dần.

```cpp
std::vector<std::pair<int, int>> activities;
std::sort(activities.begin(), activities.end());
```

Nếu hướng của từng trường khác nhau, một comparator tường minh có thể rõ hơn việc đổi dấu hàng loạt để tạo khóa. Phép đổi dấu còn cần xét phạm vi số.

Trong Python, có thể dùng khóa:

```python
results.sort(key=lambda item: (-item.score, item.penalty, item.id))
```

Đối với số nguyên Python, việc đổi dấu không có cùng giới hạn độ rộng cố định như C++, dù tài nguyên vẫn hữu hạn. Python sắp xếp ổn định và cách dùng khóa khác giao diện comparator hai đối số của `std::sort`.

Nếu khóa tốn công tính, có thể tính và lưu trước để tránh lặp lại công việc trong mỗi phép so sánh. Nhưng phải cập nhật khóa nếu dữ liệu gốc thay đổi trước lần sắp xếp tiếp theo.

## 8. Tìm kiếm nhị phân phải dùng thứ tự tương thích

Sắp xếp đúng chưa đủ nếu sau đó tìm kiếm với một quan hệ khác không phù hợp.

### 8.1. Dãy tăng dần

```cpp
std::sort(a.begin(), a.end());
auto it = std::lower_bound(a.begin(), a.end(), x);
```

Với dãy số tăng dần, `lower_bound` tìm vị trí đầu tiên không nhỏ hơn `x`.

Nếu muốn xác nhận `x` có xuất hiện:

```cpp
if (it != a.end() && *it == x) {
    // Tim thay x.
}
```

Kết quả tìm biên không tự là bằng chứng đã tìm thấy đúng giá trị. `end()` cũng không được giải tham chiếu.

### 8.2. Dãy giảm dần

```cpp
#include <functional>

std::sort(a.begin(), a.end(), std::greater<int>());
auto it = std::lower_bound(a.begin(), a.end(), x, std::greater<int>());
```

Lúc này, `lower_bound` tìm vị trí đầu tiên mà quan hệ `element > x` không còn đúng, tức phần tử đầu tiên không lớn hơn `x` trong dãy đã sắp giảm.

Ví dụ:

```text
Dãy: 9, 7, 7, 3
x = 7
lower_bound theo greater → vị trí 1.
upper_bound theo greater → vị trí 3.
```

Nếu sau khi sắp giảm bạn gọi tìm kiếm nhị phân mặc định dành cho quan hệ tăng mà chưa có điều kiện phân hoạch phù hợp, thao tác không còn đáp ứng tiền điều kiện cần thiết.

### 8.3. Tìm theo một khóa của đối tượng

Khi tìm theo điểm trong một dãy đối tượng đã sắp nhiều khóa, cần xác định quan hệ so giữa đối tượng với khóa tìm. Với các giao diện nhận kiểu khác nhau, chiều tham số của phép so cũng quan trọng: không được giả định mọi thuật toán gọi comparator theo cùng thứ tự.

Nếu chưa cần tìm kiếm dị kiểu, có thể dùng một mảng khóa riêng hoặc viết hàm tìm biên với ý nghĩa rõ. Dù dùng cách nào, điều cần chứng minh vẫn là miền dữ liệu được phân hoạch đúng theo điều kiện tìm kiếm.

## 9. Comparator trong `set` và `map` còn quyết định tính tương đương của khóa

Trong cấu trúc có thứ tự, hai khóa được xem là tương đương nếu:

```text
!comp(a, b) và !comp(b, a)
```

Điều đó không nhất thiết trùng với `operator==` hoặc việc mọi trường bằng nhau.

Giả sử `std::set<Result, CompareScore>` chỉ so theo `score`. Hai thí sinh khác mã nhưng cùng điểm sẽ được xem là cùng một lớp khóa, nên tập hợp không lưu cả hai như hai khóa phân biệt.

Nếu cần giữ nhiều người cùng điểm, có thể:

- Thêm mã duy nhất làm khóa phụ nếu danh tính theo mã cần được giữ.
- Dùng `multiset` nếu cấu trúc và thao tác mong muốn phù hợp việc cho phép nhiều phần tử tương đương.
- Dùng mảng hoặc `vector` rồi sắp xếp nếu chỉ cần xử lý tĩnh.

Chọn cấu trúc phải theo yêu cầu thao tác, không chỉ theo việc “nó tự sắp xếp”.

Không thay đổi các trường làm khóa của phần tử đang nằm trong cấu trúc có thứ tự theo cách làm quan hệ giữa các phần tử thay đổi mà cấu trúc không được cập nhật phù hợp. Cách thông thường là xóa đối tượng cũ theo giao diện hợp lệ, thay đổi rồi chèn lại.

Nếu comparator đọc một mảng bên ngoài và mảng đó thay đổi, thứ tự trong cấu trúc cũng có thể bị phá dù bản thân khóa không bị sửa trực tiếp.

## 10. Comparator của hàng đợi ưu tiên có cách đọc dễ nhầm

Với `std::priority_queue`, phần tử ở đỉnh không phải phần tử đứng đầu dãy nếu dùng chính comparator để gọi `std::sort`.

Các cấu hình quen thuộc:

```cpp
std::priority_queue<int> largest_first;
```

Mặc định, phần tử lớn nhất nằm ở đỉnh.

```cpp
std::priority_queue<int, std::vector<int>, std::greater<int>> smallest_first;
```

Với `std::greater<int>`, phần tử nhỏ nhất nằm ở đỉnh.

Có thể hiểu comparator cho biết một phần tử đứng trước phần tử khác trong thứ tự mà heap sử dụng, còn đỉnh là phần tử thuộc lớp lớn nhất theo thứ tự đó. Vì vậy, `greater` đảo thành ưu tiên giá trị nhỏ.

Với cấu trúc trạng thái:

```cpp
struct State {
    long long distance;
    int vertex;
};

struct LargerDistance {
    bool operator()(const State& a, const State& b) const {
        if (a.distance != b.distance) {
            return a.distance > b.distance;
        }
        return a.vertex > b.vertex;
    }
};

std::priority_queue<State, std::vector<State>, LargerDistance> pending;
```

Đỉnh có khoảng cách nhỏ nhất, hòa thì đỉnh có nhãn nhỏ nhất. Cần các header `queue` và `vector` phù hợp trong chương trình đầy đủ.

Không đổi một mảng khoảng cách bên ngoài rồi mong heap tự sắp xếp lại nếu comparator đọc mảng đó. Cấu trúc không tự biết khóa đã thay đổi. Một cách thiết kế thường dùng là lưu ảnh chụp giá trị ưu tiên trong mỗi phần tử và xử lý những phần tử cũ theo logic thuật toán, hoặc dùng cấu trúc có thao tác cập nhật phù hợp.

## 11. Comparator phải nhất quán trong suốt thao tác

Không viết comparator dựa vào một kết quả ngẫu nhiên, thời điểm gọi hoặc một biến thay đổi sau mỗi lần so.

```text
Lần 1: a đứng trước b.
Lần 2, dữ liệu không đổi: b đứng trước a.
```

Một thuật toán sắp xếp có thể gọi so sánh nhiều lần theo thứ tự mà bạn không điều khiển. Nếu kết quả thay đổi không theo dữ liệu cố định, các suy luận của thuật toán không còn đúng.

Có thể ghi log để tìm lỗi nếu không làm thay đổi kết quả so sánh và dữ liệu dùng làm khóa, nhưng không nên dựa vào số lần gọi comparator như một phần logic chính.

Comparator cũng không nên sửa các đối tượng đang được so hoặc một dữ liệu bên ngoài làm thay đổi quan hệ của các phần tử. Với chi phí đắt, hãy tính khóa trước hoặc dùng bộ nhớ đệm được thiết kế cẩn thận, giữ cho ý nghĩa so sánh không đổi.

## 12. Số thực, epsilon và quan hệ tương đương

Một cách viết hay gặp là xem hai số “gần nhau” khi hiệu không vượt một sai số, rồi dùng điều đó trực tiếp để tạo comparator.

Ví dụ:

```text
comp(a, b) = a + epsilon < b
```

Với `epsilon > 0`, xét:

```text
a = 0
b = 0.75 × epsilon
c = 1.5 × epsilon
```

Theo comparator này:

- `a` và `b` tương đương vì không chiều nào đứng trước chiều kia.
- `b` và `c` cũng tương đương.
- Nhưng `a` đứng trước `c`.

Quan hệ tương đương không bắc cầu, nên không đáp ứng yêu cầu của thứ tự yếu nghiêm ngặt.

Sai số khi chấm số thực và quan hệ để sắp xếp là hai việc khác nhau. Với các giá trị hữu hạn thông thường, có thể sắp theo thứ tự số thực trực tiếp rồi áp dụng tiêu chí gần nhau riêng trong một thuật toán đã được định nghĩa rõ. Nếu dữ liệu cần chia nhóm, phải xác định quy tắc nhóm thật sự có tính nhất quán thay vì chỉ ghép mọi cặp gần nhau bằng một comparator.

Các giá trị đặc biệt như NaN cũng cần chính sách riêng nếu miền dữ liệu cho phép. Quan hệ `<` thông thường với NaN không tạo ra các lớp tương đương phù hợp khi trộn tùy ý với nhiều giá trị số. Trong nhiều bài thi, đề chỉ cho số hữu hạn; hãy dùng đúng bảo đảm ấy và tránh tự tạo NaN qua phép tính không hợp lệ.

## 13. Chi phí so sánh là một phần của độ phức tạp

Nếu comparator chỉ so vài số nguyên cố định, có thể xem một lần gọi là `O(1)` trong mô hình thông thường.

Nếu comparator:

- So chuỗi có tiền tố dài giống nhau.
- Tính lại tổng một dãy con.
- Dựng một chuỗi khóa mới.
- Tra cứu hoặc duyệt một cấu trúc lớn.

thì mỗi lần gọi có thể đắt hơn nhiều.

Một thuật toán có `O(n log n)` phép so sánh, mỗi phép có cận `O(L)`, cho cận `O(nL log n)` với các giả định phù hợp. Không thể chỉ ghi thời gian `O(n log n)` mà bỏ kích thước khóa biến đổi.

Nếu khóa phụ có thể tính trước trong `O(nL)` rồi lưu lại, tổng có thể giảm đáng kể. Cần tính thêm bộ nhớ và bảo đảm khóa đã lưu phản ánh đúng dữ liệu.

Tham chiếu `const` tránh một loại sao chép đối tượng khi truyền vào comparator, nhưng không tự giảm chi phí của một phép so sánh chuỗi hoặc tính khóa bên trong.

## 14. Cách tự kiểm tra comparator và việc dùng thư viện

Với một tập nhỏ gồm các đối tượng đại diện, kiểm tra:

1. Mỗi đối tượng so với chính nó phải trả `false`.
2. Không có cặp nào cùng `true` ở cả hai chiều.
3. Mọi bộ ba thỏa `a < b`, `b < c` phải có `a < c` theo comparator.
4. Các lớp tương đương theo hai chiều `false` phải nhất quán.
5. Thứ tự ra khớp yêu cầu chính, phụ và các trường hợp hòa.

Các dữ liệu nên có:

- Mọi khóa bằng nhau.
- Chỉ khóa chính khác.
- Khóa chính bằng nhưng khóa phụ trái hướng.
- Giá trị âm và giá trị sát cận kiểu nếu đề cho phép.
- Nhiều đối tượng khác danh tính nhưng cùng khóa sắp xếp.

Kiểm tra trên tập nhỏ có thể tìm lỗi nhưng không chứng minh cho mọi đối tượng. Với comparator theo nhiều khóa, lập luận cấu trúc từ điển là căn cứ tổng quát; test xác nhận mã khớp lập luận.

Sau đó kiểm tra riêng công cụ đang dùng:

```text
sort: comparator định nghĩa đúng thứ tự và phần hòa chưa?
search: miền có được sắp hoặc phân hoạch theo đúng quan hệ không?
set/map: các khóa tương đương có đúng là các khóa muốn gộp không?
priority_queue: phần tử ở đỉnh có đúng loại ưu tiên không?
```

`std::is_sorted` có thể kiểm tra kết quả theo comparator, nhưng nếu comparator vốn sai thì kết quả kiểm tra đó không chứng minh quan hệ hợp lệ. Không dùng chính một quan hệ lỗi làm bằng chứng duy nhất rằng nó đã được sửa.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Dấu bằng.** Vì sao `return a <= b;` không phải comparator hợp lệ cho `std::sort` trên số nguyên? Nêu điều kiện bị vi phạm ngay khi hai toán hạng giống nhau.

**Bài 2 — Nhiều khóa.** Cần xếp điểm giảm dần, hòa thì phạt tăng dần. Vì sao biểu thức `a.score > b.score || a.penalty < b.penalty` sai? Tạo hai đối tượng khiến hai chiều đều trả `true`.

**Bài 3 — Khóa tương đương.** Một `set` chỉ so đối tượng theo điểm. Hai người có mã khác nhau nhưng cùng điểm có được giữ như hai khóa phân biệt không? Nếu bài cần giữ cả hai, có những lựa chọn nào?

**Bài 4 — Heap.** Với `priority_queue<int, vector<int>, greater<int>>`, sau khi thêm `8`, `2`, `5`, giá trị ở đỉnh là gì? Vì sao không nên dùng trực giác thứ tự của `sort` để đoán mà không kiểm tra hợp đồng của heap?

**Bài 5 — Tìm biên.** Dãy `[9, 7, 7, 3]` được sắp giảm. Khi tìm biên cho `7` theo `greater`, chỉ số `lower_bound` và `upper_bound` là bao nhiêu? Sau khi tìm `lower_bound` cho `6`, có được kết luận đã tìm thấy `6` không?

**Bài 6 — Epsilon.** Với comparator `a + epsilon < b`, dùng ba số `0`, `0.75 epsilon`, `1.5 epsilon` để chỉ ra vì sao các lớp tương đương không bắc cầu.

**Bài 7 — Chi phí khóa.** Comparator sắp `n` đối tượng nhưng mỗi lần đều tính lại tổng của một dãy dài tối đa `L` nằm trong đối tượng. Cận thời gian so sánh có thêm yếu tố nào? Có thể cải thiện bằng cách nào nếu dữ liệu không đổi?

### Gợi ý tự đối chiếu

1. `comp(a, a)` trả `true`, vi phạm tính không tự đứng trước. Dùng thứ tự nghiêm ngặt `<` hoặc `>` phù hợp yêu cầu.
2. Ví dụ A có điểm `100`, phạt `50`; B có điểm `90`, phạt `10`. A trước B theo điểm, B trước A theo phạt. Phải chỉ xét phạt khi điểm bằng nhau.
3. Không, chúng tương đương theo comparator. Có thể thêm mã duy nhất làm khóa phụ, dùng `multiset` theo nhu cầu hoặc dùng `vector` rồi sắp nếu bài chỉ cần xử lý tĩnh.
4. Đỉnh là `2`. Comparator trong hàng đợi ưu tiên xác định thứ tự heap theo cách khiến phần tử thuộc lớp lớn nhất theo quan hệ đó ở đỉnh; `greater` tạo ưu tiên giá trị nhỏ.
5. Lần lượt là `1` và `3`. Với `6`, vị trí đầu không lớn hơn `6` là phần tử `3`, nên phải kiểm tra giá trị thực và `end()` trước khi kết luận có bằng `6` hay không.
6. Hai số đầu tương đương, hai số cuối tương đương, nhưng số đầu đứng trước số cuối. Quan hệ tương đương không bắc cầu nên comparator không hợp lệ cho yêu cầu này.
7. Mỗi lần có thể tốn `O(L)`, tạo cận `O(nL log n)` theo số lần so sánh của cách sắp. Nếu tổng là khóa cố định, có thể tính một lần cho mỗi đối tượng rồi so khóa đã lưu, đồng thời tính thêm chi phí tiền xử lý và bộ nhớ.

Một comparator tốt phải vừa thể hiện đúng thứ tự của bài, vừa thỏa hợp đồng của cấu trúc đang dùng. Hãy định nghĩa khóa chính, khóa phụ và trường hợp tương đương trước; sau đó kiểm tra kiểu số, sự ổn định của dữ liệu và các thao tác tìm kiếm hoặc lấy ưu tiên liên quan. Cách dùng thư viện đúng bắt đầu từ việc hiểu rõ quan hệ mà thư viện đang dựa vào.