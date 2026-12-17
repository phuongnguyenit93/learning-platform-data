# Sắp xếp theo nhiều khóa và thiết kế thứ tự so sánh

Trong nhiều bài thi đấu, một trường dữ liệu không đủ quyết định thứ tự. Thí sinh có cùng số bài giải cần xét thời gian phạt; các khoảng có cùng điểm kết thúc cần một quy tắc phụ; các bản ghi cùng chi phí có thể phải ưu tiên mã nhỏ hơn. Sắp xếp theo nhiều khóa biến những yêu cầu ấy thành một quan hệ nhất quán mà thuật toán thư viện có thể sử dụng.

Điểm cần làm rõ trước khi viết mã là **khóa nào có quyền ưu tiên**, **mỗi khóa tăng hay giảm** và **hai bản ghi bằng mọi khóa được xử lý ra sao**. Sau đó mới chọn comparator, tuple hoặc khóa đã tính trước. Một biểu thức nhìn ngắn không có giá trị nếu nó trộn các tiêu chí thành một quan hệ khác với đề.

Bài học dùng thứ tự từ điển theo các khóa làm mô hình chính, với ví dụ C++17 và Python. Những quy tắc xếp kết quả trong bài là đặc tả minh họa tự chứa, không đại diện cho thể lệ của một kỳ thi hoặc nền tảng cụ thể.

## 1. Chuyển yêu cầu bằng lời thành bảng khóa

Giả sử yêu cầu xếp các bản ghi theo:

1. Số bài giải giảm dần.
2. Nếu số bài bằng nhau, thời gian phạt tăng dần.
3. Nếu cả hai bằng nhau, mã tăng dần.

Viết lại thành:

| Mức ưu tiên | Khóa | Hướng | Khi nào được dùng? |
| --- | --- | --- | --- |
| 1 | `solved` | Giảm | Luôn xét trước |
| 2 | `penalty` | Tăng | Chỉ khi `solved` bằng nhau |
| 3 | `id` | Tăng | Chỉ khi hai khóa trước bằng nhau |

Bảng này giúp tránh việc vô tình cho phạt nhỏ thắng số bài lớn. Mỗi khóa phụ chỉ được dùng khi mọi khóa trước đó hòa.

Ví dụ, A giải 5 bài với phạt 200, B giải 4 bài với phạt 10. A vẫn đứng trước B theo đặc tả, vì khóa đầu đã quyết định. Không cộng hai đại lượng hoặc cân nhắc bù trừ nếu đề không quy định một hàm điểm chung.

### Khóa không nhất thiết là trường lưu sẵn

Một khóa có thể là độ dài chuỗi, tổng chi phí đã tính, số phần tử được chọn hoặc một tỉ lệ. Cần xác định đúng ý nghĩa, kiểu dữ liệu và chi phí tính khóa. Nếu giá trị được tính từ đầu vào mà không đổi, có thể lưu trước để tránh tính lại trong mọi lần so sánh.

## 2. Thứ tự từ điển: khóa đầu tiên khác nhau quyết định

So hai bản ghi A, B theo các khóa đã xếp ưu tiên:

```text
Xét khóa 1.
Nếu khác nhau, trả kết quả theo hướng của khóa 1.
Nếu bằng nhau, xét khóa 2.
...
Nếu mọi khóa đều bằng nhau, hai bản ghi tương đương theo thứ tự này.
```

Tên “từ điển” diễn tả cách xét vị trí đầu tiên khác nhau, không bắt buộc dữ liệu phải là chuỗi ký tự.

Ví dụ:

| Mã | Số bài | Phạt |
| --- | --- | --- |
| 8 | 5 | 90 |
| 3 | 6 | 200 |
| 9 | 5 | 40 |
| 2 | 5 | 40 |

Thứ tự mã là:

```text
3 2 9 8
```

Mã 3 có nhiều bài nhất nên đứng đầu. Trong nhóm 5 bài, phạt 40 đứng trước 90. Hai bản ghi phạt 40 được phân biệt bằng mã 2 trước 9.

Một cách kiểm tra thủ công hữu ích là tìm khóa đầu tiên khác nhau của từng cặp đang nghi ngờ. Nếu mã đang trả kết quả theo một khóa sau trong khi khóa trước đã khác, comparator không thực hiện đúng mô hình.

## 3. Comparator C++ trả lời một câu hỏi cụ thể

Với `std::sort`, comparator trả `true` khi đối tượng thứ nhất phải đứng **trước** đối tượng thứ hai.

```cpp
struct Result {
    int solved;
    long long penalty;
    int id;
};

bool before(const Result& a, const Result& b) {
    if (a.solved != b.solved) {
        return a.solved > b.solved;
    }
    if (a.penalty != b.penalty) {
        return a.penalty < b.penalty;
    }
    return a.id < b.id;
}
```

Nếu mọi khóa bằng nhau, nhánh cuối trả `false`. So một bản ghi với chính nó cũng trả `false`.

Dùng các nhánh theo khóa giúp thể hiện rõ mức ưu tiên và hướng tăng, giảm khác nhau. Không cần đổi dấu giá trị để đảo chiều một trường có thể mang giá trị sát biên kiểu.

### `false` không luôn có nghĩa “đứng sau”

Nếu `before(a, b)` là `false`, A có thể đứng sau B hoặc tương đương với B theo toàn bộ khóa. Hai bản ghi tương đương khi:

```text
before(a, b) = false và before(b, a) = false.
```

Nếu chỉ so số bài và phạt, hai người khác mã nhưng cùng hai giá trị ấy là tương đương theo comparator. Nếu thêm mã làm khóa phụ, họ có thể không còn tương đương.

Khái niệm này ảnh hưởng trực tiếp đến sắp xếp ổn định, cách gán hạng và cách lưu trong cấu trúc có thứ tự.

## 4. Vì sao không dùng `<=`, phép trừ hoặc OR tùy ý?

### 4.1. Dấu bằng phá tính nghiêm ngặt

```cpp
// Sai cho comparator cua std::sort.
return a.penalty <= b.penalty;
```

Khi hai phạt bằng nhau, cả hai chiều đều `true`; một bản ghi cũng đứng trước chính nó. Thuật toán sắp xếp cần một quan hệ nghiêm ngặt phù hợp, không phải phép hỏi “nhỏ hơn hoặc bằng”.

### 4.2. Hiệu số không phải kết quả `bool` theo ba trạng thái

```cpp
// Sai: hieu am va duong deu thanh true neu khac 0.
return a.penalty - b.penalty;
```

`std::sort` không dùng giao diện trả số âm, 0, dương như một số API khác. Nó nhận `bool`. Ngoài sai ý nghĩa, phép trừ hai số lớn có thể vượt kiểu.

Dùng trực tiếp quan hệ `<` hoặc `>` theo khóa.

### 4.3. OR giữa các tiêu chí không thể hiện ưu tiên

```cpp
// Sai voi yeu cau solved truoc penalty.
return a.solved > b.solved || a.penalty < b.penalty;
```

Lấy A có 5 bài, phạt 200; B có 4 bài, phạt 10:

```text
A trước B nhờ số bài.
B trước A nhờ phạt.
```

Cả hai chiều cùng `true`, quan hệ mâu thuẫn. Khóa phạt chỉ được quyền quyết định khi số bài bằng nhau, nên cần điều kiện hòa hoặc các nhánh tách rõ.

### 4.4. AND cũng không phải thứ tự nhiều khóa thông thường

Điều kiện “A nhỏ hơn B ở mọi trường” mô tả một kiểu so trội, không phải ưu tiên từ điển. Nhiều cặp sẽ không so được theo cả hai chiều, và các lớp tương đương tạo ra có thể không nhất quán cho thư viện sắp xếp.

Ví dụ dùng hai khóa tăng và quan hệ `a.x < b.x && a.y < b.y`:

```text
A = (0, 2)
B = (3, 0)
C = (2, 3)
```

A và B không trước nhau; B và C cũng không trước nhau; nhưng A trước C. Quan hệ “hai chiều đều false” không bắc cầu. Không dùng quan hệ trội này như một comparator sắp xếp chung mà chưa có một cấu trúc thứ tự phù hợp khác.

## 5. Hợp đồng thứ tự yếu nghiêm ngặt

Một comparator cho những thuật toán có yêu cầu tương ứng cần thỏa các tính chất:

- Không bản ghi nào đứng trước chính nó.
- Nếu A trước B, B không được trước A.
- Nếu A trước B và B trước C, A phải trước C.
- Quan hệ tương đương theo hai chiều đều `false` phải bắc cầu.

So các khóa số nguyên theo thứ tự từ điển bằng những quan hệ hợp lệ là một cách xây dựng dễ kiểm chứng. Tại khóa đầu tiên khác nhau, hướng của khóa ấy quyết định nhất quán; nếu mọi khóa bằng nhau, hai bản ghi nằm trong cùng lớp tương đương.

Không để kết quả comparator phụ thuộc một số ngẫu nhiên mới, thời điểm gọi hay một biến bên ngoài thay đổi trong quá trình sắp. Thuật toán có thể so cùng hai phần tử nhiều lần và không có nghĩa vụ gọi theo thứ tự bạn dự đoán.

Nếu vi phạm hợp đồng, không nên kỳ vọng kết quả chỉ hơi khác thứ tự mong muốn. Chương trình đã không đáp ứng điều kiện sử dụng thư viện và không có bảo đảm hành vi cần thiết cho lời giải.

## 6. Bài minh họa hoàn chỉnh

### 6.1. Đặc tả

Có `n` bản ghi kết quả. Mỗi bản gồm mã `id`, số bài `solved` và thời gian phạt `penalty`. Mã đôi một khác nhau.

```text
1 ≤ n ≤ 200000
1 ≤ id ≤ 10^9
0 ≤ solved ≤ 1000
0 ≤ penalty ≤ 10^15
```

In các mã theo thứ tự: số bài giảm dần, phạt tăng dần, mã tăng dần. Mỗi mã trên một dòng. Bài chỉ yêu cầu thứ tự hiển thị, không yêu cầu tính hạng thi đấu.

Ví dụ:

```text
Đầu vào:
4
8 5 90
3 6 200
9 5 40
2 5 40

Đầu ra:
3
2
9
8
```

### 6.2. C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Result {
    int id;
    int solved;
    std::int64_t penalty;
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
        std::cin >> result.id >> result.solved >> result.penalty;
    }

    std::sort(results.begin(), results.end(),
              [](const Result& a, const Result& b) {
                  if (a.solved != b.solved) {
                      return a.solved > b.solved;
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

Phạt cần kiểu đủ rộng cho cận `10^15`. Comparator so trực tiếp, không lấy hiệu nên không tạo một phép trừ không cần thiết ở biên giá trị. Tham chiếu `const` tránh sao chép bản ghi trong mỗi lần so và thể hiện không sửa hai đối tượng đang xét.

### 6.3. Python

```python
import sys


def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return

    n = data[0]
    results = []
    position = 1
    for _ in range(n):
        identity, solved, penalty = data[position:position + 3]
        position += 3
        results.append((identity, solved, penalty))

    results.sort(key=lambda item: (-item[1], item[2], item[0]))
    sys.stdout.write("\n".join(str(item[0]) for item in results) + "\n")


if __name__ == "__main__":
    main()
```

Khóa Python là tuple được so từ trái sang phải. Đổi dấu số bài làm số bài lớn hơn có khóa nhỏ hơn, nên được xếp trước trong thứ tự tăng mặc định. Số nguyên Python không có cùng giới hạn độ rộng cố định như kiểu nguyên C++, nhưng vẫn dùng thời gian và bộ nhớ theo cách biểu diễn.

Cách đọc toàn bộ và giữ danh sách số trong ví dụ tạo thêm dữ liệu ngoài danh sách bản ghi. Nếu bộ nhớ chặt, có thể đọc theo từng phần phù hợp định dạng. Không suy tổng bộ nhớ Python bằng đúng số trường nhân kích thước kiểu số nguyên thuần.
## 7. Chứng minh thứ tự đầu ra đáp ứng đặc tả

Xét hai bản ghi A, B có ít nhất một khóa khác nhau.

- Nếu số bài khác, comparator chỉ xét số bài và đặt bản có nhiều bài hơn trước.
- Nếu số bài bằng mà phạt khác, nó đặt phạt nhỏ hơn trước.
- Nếu hai khóa đầu bằng, mã nhỏ hơn đứng trước.

Do đó, khóa đầu tiên khác nhau quyết định theo đúng bảng ưu tiên. Khi thuật toán sắp xếp hoàn tất theo quan hệ hợp lệ này, mọi cặp được đặt theo cùng thứ tự từ điển mà đề yêu cầu.

Mã đôi một khác nhau nên với hai bản ghi khác nhau, khóa cuối luôn phân biệt nếu hai khóa đầu hòa. Điều này làm thứ tự hiển thị xác định duy nhất trong bài minh họa. Nếu bỏ bảo đảm mã duy nhất, hai bản ghi có thể tương đương theo mọi khóa; khi ấy cần đọc đề có yêu cầu gì thêm không.

Chứng minh chỉ đúng cho thứ tự đã định nghĩa. Nếu đổi mục tiêu sang tổng điểm tự tính hoặc ưu tiên mã trước phạt, phải sửa cả comparator và lập luận. Không giữ một câu “sắp theo nhiều khóa nên đúng” cho mọi đặc tả.

## 8. Tuple và pair có thể giảm mã khi hướng phù hợp

Trong C++, các tuple hoặc pair có thể được so theo thứ tự từ điển. Khi mọi khóa tăng dần và từng thành phần có quan hệ hợp lệ, có thể dùng thứ tự có sẵn.

```cpp
// Voi cac truong so nguyen va muc tieu tang theo finish, roi start.
std::vector<std::pair<long long, long long>> intervals;
std::sort(intervals.begin(), intervals.end());
```

Trong ví dụ này, trường thứ nhất phải thật sự lưu `finish`, trường thứ hai lưu `start`. Đổi cách lưu mà quên đổi lời giải thích sẽ tạo một thứ tự khác.

Với hai trường phụ đều tăng sau khi số bài đã hòa, có thể viết một phần comparator bằng `std::tie` từ header `tuple`:

```cpp
if (a.solved != b.solved) {
    return a.solved > b.solved;
}
return std::tie(a.penalty, a.id) < std::tie(b.penalty, b.id);
```

Không nhất thiết đổi mọi trường giảm dần thành số đối để có một tuple tăng. Trong kiểu nguyên có dấu cố định, số nhỏ nhất có thể không có số đối biểu diễn được. Comparator tường minh thường rõ hơn khi hướng tăng, giảm xen kẽ.

### Tránh mã hóa nhiều khóa thành một số nếu chưa chứng minh

Công thức kiểu:

```text
key = solved × hệ_số − penalty
```

không tự tương đương ưu tiên số bài trước. Hệ số phải đủ lớn so với toàn miền phạt, dấu và chiều phải đúng, rồi tích và tổng còn phải vừa kiểu.

So từ điển trực tiếp tránh nhu cầu chọn hệ số. Chỉ dùng phép mã hóa số khi có lý do rõ và chứng minh được quan hệ thứ tự được giữ trên toàn miền.

## 9. Thứ tự toàn dãy không có nghĩa mọi cột đều đơn điệu

Sau sắp theo số bài giảm dần rồi phạt tăng dần, các phần tử cùng số bài tạo thành một đoạn liên tiếp. Trong mỗi đoạn ấy, phạt không giảm.

Nhưng phạt trên **toàn dãy** không nhất thiết tăng. Ví dụ:

```text
6 bài, phạt 200
5 bài, phạt 10
5 bài, phạt 40
```

Dãy phạt là `200, 10, 40`. Nếu tìm kiếm nhị phân theo phạt trên toàn dãy như thể nó tăng, tiền điều kiện cần thiết không được bảo đảm.

Điều này quan trọng khi sắp xếp là bước chuẩn bị cho tìm kiếm hoặc quét nhóm. Hãy xác định thao tác sau dùng toàn bộ khóa từ điển hay chỉ một khóa trên một đoạn đã được nhóm phù hợp.

Tương tự, các lần xuất hiện của cùng một bộ khóa chính tạo thành vùng liên tiếp trong thứ tự tương ứng. Muốn đếm nhóm, so đúng các trường dùng làm định nghĩa nhóm, không vô tình so luôn mã nếu mã chỉ để hiển thị.

## 10. Tính ổn định và khóa phụ là hai cách xử lý hòa khác nhau

Sắp xếp ổn định giữ thứ tự tương đối ban đầu giữa các bản ghi tương đương theo comparator hoặc khóa đang dùng.

Giả sử chỉ sắp theo số bài giảm dần, và đầu vào có:

```text
Mã 9: 5 bài
Mã 2: 5 bài
```

Sắp xếp ổn định theo riêng số bài giữ mã 9 trước mã 2. Nó không tự chuyển thành mã 2 trước mã 9. Nếu đề yêu cầu mã tăng khi hòa, phải thêm mã làm khóa hoặc thực hiện một cách sắp nhiều lượt đúng thứ tự.

| Yêu cầu khi hòa | Cách thể hiện |
| --- | --- |
| Mã nhỏ hơn đứng trước | Thêm mã làm khóa phụ |
| Giữ thứ tự xuất hiện | Dùng sắp xếp ổn định theo các khóa còn lại hoặc lưu vị trí đầu vào làm khóa cuối |
| Bất kỳ thứ tự nào | Không cần tạo quy tắc phụ vì mục tiêu, nhưng kết quả có thể không duy nhất |

`std::sort` không bảo đảm ổn định. C++ có `std::stable_sort` cho mục tiêu tương ứng. Python sắp xếp ổn định qua các giao diện thông dụng đang dùng trong bài. Tính ổn định không sửa một comparator sai và không thay thế việc đọc quy tắc hòa.

Nếu đã thêm mã duy nhất làm khóa cuối, hai bản ghi khác mã không tương đương theo toàn khóa. Tính ổn định không yêu cầu giữ thứ tự ban đầu của chúng chỉ vì số bài bằng nhau.

## 11. Sắp xếp nhiều lượt: khóa phụ trước, khóa chính sau

Có thể tạo thứ tự nhiều khóa bằng các lượt **sắp xếp ổn định** từ khóa ít ưu tiên nhất tới khóa quan trọng nhất.

Với bài minh họa:

```text
Lượt 1: mã tăng dần.
Lượt 2: phạt tăng dần, giữ ổn định.
Lượt 3: số bài giảm dần, giữ ổn định.
```

Sau lượt 2, trong mỗi nhóm cùng phạt, thứ tự mã từ lượt 1 được giữ. Sau lượt 3, trong mỗi nhóm cùng số bài, thứ tự theo phạt rồi mã được giữ. Kết quả là số bài, phạt, mã theo đúng ưu tiên.

Python minh họa:

```python
results.sort(key=lambda item: item[0])
results.sort(key=lambda item: item[2])
results.sort(key=lambda item: item[1], reverse=True)
```

Với C++, có thể dùng các lượt `std::stable_sort` cùng comparator từng khóa phù hợp. Không thay các lượt cần giữ thứ tự bằng sắp xếp không có bảo đảm ổn định rồi mong kết quả luôn giống nhau.

Sắp khóa chính trước rồi sắp toàn dãy theo khóa phụ thường làm khóa phụ trở thành ưu tiên sau cùng, trái yêu cầu. Một lựa chọn khác là sắp khóa chính rồi chỉ sắp **bên trong từng nhóm hòa**, nhưng phải giới hạn đúng các đoạn nhóm; không phải một lượt sắp toàn dãy.

Một khóa tuple hoặc comparator nhiều nhánh thường gọn và chỉ cần một lượt sắp. Nhiều lượt ổn định hữu ích khi muốn diễn giải hoặc kết hợp các xử lý riêng, nhưng có thêm công việc và vùng phụ theo cách cài.

## 12. Đừng đảo ngược cả dãy để đổi hướng một khóa

Giả sử đã có thứ tự số bài tăng, phạt tăng. Đảo ngược toàn dãy làm cả thứ tự số bài và thứ tự phạt bên trong nhóm hòa bị đảo.

Ví dụ:

```text
Trước đảo:
4 bài, phạt 10
5 bài, phạt 20
5 bài, phạt 30

Sau đảo:
5 bài, phạt 30
5 bài, phạt 20
4 bài, phạt 10
```

Nếu yêu cầu số bài giảm nhưng phạt vẫn tăng, hai bản 5 bài đã sai thứ tự. Cần đổi hướng khóa đầu trong comparator hoặc trong tuple phù hợp, không đảo toàn kết quả tùy ý.

Tương tự, `reverse=True` trên một khóa tuple Python đảo thứ tự so của cả tuple. Dùng `(-solved, penalty, id)` theo hướng tăng mặc định và dùng `(solved, penalty, id)` với đảo toàn bộ không tạo cùng thứ tự.

Cách kiểm tra nhanh là chọn hai bản ghi cùng khóa chính nhưng khác khóa phụ. Nếu thao tác đảo làm cặp đó đi ngược yêu cầu, nó không phù hợp.

## 13. Thứ tự hiển thị khác hạng thi đấu

Trong bài minh họa, mã là khóa cuối để xác định thứ tự. Nó không có nghĩa hai người cùng số bài và phạt phải có hai hạng khác nhau.

Nếu một bài khác yêu cầu xếp hạng theo chỉ số bài và phạt, có thể có các quy tắc:

```text
Hạng cạnh tranh: 1, 1, 3.
Hạng dày:       1, 1, 2.
Vị trí tuần tự: 1, 2, 3.
```

Ba cách không thể tự thay thế. Phải đọc định nghĩa hạng của đề.

Ví dụ hai người cùng kết quả chuyên môn được hiển thị theo mã tăng dần. Khi gán hạng chung, cần so số bài và phạt để nhận ra họ hòa, không so toàn tuple gồm mã duy nhất. Nếu dùng toàn tuple, mỗi người có mã khác nhau sẽ bị coi là một nhóm riêng.

Một quy trình rõ là:

1. Xác định khóa quyết định hạng.
2. Xác định khóa chỉ quyết định hiển thị trong nhóm hòa.
3. Sắp theo cả hai lớp nếu cần.
4. Gán hạng theo đúng lớp khóa và công thức đã quy định.

Sắp xếp có thể chuẩn bị thứ tự, nhưng quy tắc biến thứ tự thành hạng là một phần khác của thuật toán.

## 14. Các khóa cần chuẩn bị đặc biệt

### 14.1. Khóa tính toán đắt

Nếu khóa là tổng của một dãy con dài `L`, tính lại nó trong mỗi comparator có thể thêm chi phí `O(L)` cho mỗi lần so. Nếu khóa cố định, tính trước một lần cho mỗi bản ghi rồi so các giá trị đã lưu.

Đổi thêm bộ nhớ để giảm công việc cần có lý do theo ràng buộc. Nếu đối tượng thay đổi sau khi tính khóa, phải cập nhật lại khóa trước lần dùng tiếp; khóa cũ không còn đại diện đúng dữ liệu mới.

### 14.2. Phân số và tỉ lệ

Để xếp `a/b` với `c/d`, trong miền mẫu dương có thể so `a*d` với `c*b`. Tuy nhiên, tích cần kiểu đủ rộng. Nếu tử và mẫu đều tới `10^9`, trị tuyệt đối mỗi tích có thể tới `10^18`; nếu cận lớn hơn, phải tính lại.

Nếu mẫu có thể bằng `0` hoặc âm, cần định nghĩa rõ đối tượng, xử lý miền xác định và hướng so trước. Chuyển sang số thực rồi so không tự tránh mọi vấn đề, vì hai tỉ lệ gần nhau có thể bị làm tròn.

Không đưa một quan hệ “gần bằng theo epsilon” tùy ý vào comparator. Nó có thể tạo tương đương không bắc cầu. Tiêu chí chấm sai số số thực và thứ tự dùng cho sắp xếp là hai công việc khác nhau.

### 14.3. Chuỗi

So từ điển của chuỗi theo quy tắc kiểu dữ liệu không tự là thứ tự từ điển tự nhiên của mọi ngôn ngữ hoặc quy tắc không phân biệt hoa thường. Cần đọc đề muốn so ký tự, mã, độ dài hay một phép chuẩn hóa cụ thể.

Nếu đề quy định bỏ phân biệt hoa thường, có thể chuẩn bị khóa chuẩn hóa phù hợp miền ký tự được cho, rồi dùng khóa phụ giữ quy tắc hòa. Không tự thêm một quy tắc ngôn ngữ hoặc locale mà đề không yêu cầu.

## 15. Tính thời gian và bộ nhớ từ comparator thực tế

Với số khóa cố định và mỗi khóa số nguyên có chi phí so hằng số, một comparator mất `O(1)` trong mô hình thông thường. `std::sort` trên `n` bản ghi dùng `O(n log n)` phép so sánh theo bảo đảm của thuật toán, nên phần sắp trong ví dụ là `O(n log n)`.

Nếu có `k` khóa và phải xét đến khóa cuối ở nhiều cặp, có thể nêu chi phí một lần so là `O(k)` khi từng thành phần hằng số. Nếu khóa là chuỗi hoặc cấu trúc dài, tính thêm lượng dữ liệu có thể phải đọc.

Một cận trên kiểu `O(nL log n)` có thể phù hợp khi mỗi phép so chuỗi tốn tối đa `O(L)`. Không cần mọi cặp đều thật sự đọc đủ `L`; cận trường hợp xấu vẫn phải bao gồm tiền tố chung dài.

Dữ liệu `n` bản ghi dùng `O(n)` vùng lưu theo kích thước bản ghi và cách biểu diễn. Bộ nhớ phụ của công cụ sắp xếp và khóa đã tính trước cần được phân biệt với phần dữ liệu gốc. Ở Python, tuple khóa, đối tượng số và dữ liệu đã đọc có thể cùng tồn tại; không chuyển trực tiếp số byte của một `struct` C++ sang Python.

Với nhiều bộ kiểm thử, tổng phần sắp là `Σ O(n[i] log(n[i] + 1))`, cộng đọc, khởi tạo và xuất. Không chỉ đánh giá một bộ lớn hoặc nhân thêm số bộ vào một cận tổng đã bao gồm mọi phần tử.
## 16. Kiểm thử theo từng mức quyết định

Một bộ test nhiều khóa nên làm mỗi khóa thật sự có cơ hội quyết định.

| Nhóm ca | Mục đích |
| --- | --- |
| Một bản ghi | Không cần so cặp, vẫn đọc và in đúng |
| Mọi số bài khác nhau | Khóa chính quyết định dù khóa phụ có vẻ thuận lợi hơn |
| Số bài bằng, phạt khác | Kiểm tra hướng của khóa thứ hai |
| Số bài và phạt bằng, mã khác | Kiểm tra khóa cuối |
| Các trường sát cận | Kiểm tra kiểu số và tránh trừ, đổi dấu không an toàn |
| Dữ liệu đã đúng thứ tự | Giữ đáp án theo cùng quan hệ |
| Dữ liệu ngược thứ tự | Không dựa vào thứ tự đầu vào thuận lợi |
| Nhiều nhóm hòa xen kẽ lúc nhập | Nhóm sau sắp liên tiếp và có đúng khóa phụ |

Với ba bản ghi:

```text
Mã 7: 3 bài, phạt 10.
Mã 2: 4 bài, phạt 1000.
Mã 5: 3 bài, phạt 5.
```

thứ tự phải là `2, 5, 7`. Ca này kiểm tra số bài ưu tiên hơn phạt, rồi phạt vẫn quyết định trong nhóm hòa.

Với:

```text
Mã 9: 5 bài, phạt 40.
Mã 2: 5 bài, phạt 40.
```

bài minh họa yêu cầu `2, 9`. Nếu một bản giữ `9, 2` vì chỉ sắp ổn định theo số bài và phạt, nó chưa thực hiện yêu cầu mã tăng.

### Kiểm tra tính chất comparator trên một tập nhỏ

Có thể thử mọi đối tượng với chính nó, mọi cặp theo hai chiều và mọi bộ ba trong một tập đại diện. Kiểm tra những tính chất của thứ tự yếu nghiêm ngặt có thể phát hiện dấu bằng hoặc biểu thức logic sai.

Tuy nhiên, vượt qua một tập hữu hạn chưa chứng minh comparator đúng trên mọi giá trị. Chứng minh từ cấu trúc từ điển là căn cứ tổng quát; test xác nhận mã thực hiện đúng cấu trúc đó.

`is_sorted` hoặc một vòng kiểm tra cặp kề theo chính comparator giúp kiểm tra kết quả có theo quan hệ đã cung cấp. Nó không tự chứng minh quan hệ ấy đúng với đề hoặc thỏa hợp đồng. Nếu dùng cùng comparator sai để sắp và xác nhận, có thể tự tạo một vòng kiểm tra thiếu độc lập.

## 17. Kiểm tra tác động của comparator lên công cụ tiếp theo

Một quan hệ có thể được dùng cho nhiều cấu trúc, nhưng mỗi giao diện có vai trò riêng:

- Với `sort`, comparator xác định thứ tự phần tử.
- Với `set` hoặc `map` có thứ tự, nó còn xác định hai khóa có tương đương để lưu riêng hay không.
- Với tìm kiếm nhị phân, quan hệ cần phù hợp miền đã được sắp hoặc phân hoạch.
- Với hàng đợi ưu tiên, phải đọc đúng ý nghĩa phần tử ở đỉnh; không suy đơn giản từ phần tử đầu của dãy sắp bằng cùng comparator.

Nếu một `set` chỉ so số bài và phạt, hai bản ghi khác mã nhưng cùng hai khóa sẽ tương đương theo cấu trúc. Nó có thể không giữ cả hai như hai khóa riêng. Thêm mã, dùng cấu trúc cho phần tử tương đương hoặc giữ `vector` tĩnh là những lựa chọn tùy yêu cầu.

Không thay đổi khóa đang được container có thứ tự dùng theo cách làm quan hệ giữa các phần tử đổi mà cấu trúc không được cập nhật. Một comparator đọc một mảng bên ngoài bị thay đổi cũng có thể gây vấn đề tương tự.

Nếu chỉ cần sắp một lần rồi quét, dùng cấu trúc tĩnh rõ ràng có thể đơn giản hơn việc đưa mọi bản ghi vào một cấu trúc động. Thư viện nên được chọn theo những thao tác thật cần làm.

## 18. Quy trình thiết kế thứ tự cho bài mới

Bạn có thể viết vài dòng trước khi cài:

```text
Đối tượng được xếp:
Khóa 1 và hướng:
Khóa 2, chỉ xét khi:
Khóa tiếp theo và hướng:
Khi mọi khóa bằng nhau:
Có cần giữ thứ tự đầu vào không:
Khóa nào quyết định hạng, khóa nào chỉ hiển thị:
Thao tác sau sắp và quan hệ nó cần:
```

Sau đó kiểm tra:

1. Các khóa thể hiện đúng yêu cầu, không dùng tiêu chí tự thêm làm thay đổi mục tiêu.
2. Mọi khóa phụ chỉ quyết định khi khóa trước hòa.
3. Comparator nghiêm ngặt, nhất quán và không sửa trạng thái dùng để so.
4. Phép tính khóa không tràn hoặc mất thông tin cần thiết.
5. Chi phí mỗi lần so và bộ nhớ khóa đã được tính.
6. Ca kiểm thử có ít nhất một tình huống để từng mức khóa quyết định.

Nếu quy tắc chỉ nói “bất kỳ thứ tự” trong một nhóm, bạn có thể chọn một khóa phụ để có kết quả tái hiện, nhưng không trình bày nó như yêu cầu bắt buộc của bài. Nếu cần in lại theo thứ tự đầu vào sau xử lý, lưu chỉ số gốc trước khi sắp.

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Bảng khóa.** Cần xếp đơn hàng theo hạn giao tăng dần, hòa thì lợi ích giảm dần, vẫn hòa thì mã tăng dần. Hãy viết bảng ưu tiên và comparator bằng các nhánh, không dùng phép trừ.

**Bài 2 — OR sai.** Với A có 5 bài, phạt 200; B có 4 bài, phạt 10, xét comparator `a.solved > b.solved || a.penalty < b.penalty`. Hai chiều cho kết quả gì? Vì sao đây không phải cách xử lý khóa phụ?

**Bài 3 — Ổn định.** Đầu vào mã `9`, `2` có cùng số bài và phạt. Nếu đề yêu cầu giữ thứ tự nhập, thứ tự nào đúng? Nếu đề yêu cầu mã tăng, điều gì phải được thêm hoặc thay?

**Bài 4 — Đảo dãy.** Dãy đã sắp số bài tăng, phạt tăng. Vì sao đảo toàn bộ không luôn tạo số bài giảm, phạt tăng? Dùng hai bản ghi cùng số bài nhưng phạt 20 và 30 để giải thích.

**Bài 5 — Nhiều lượt.** Muốn số bài giảm, phạt tăng, mã tăng bằng các lượt sắp ổn định toàn dãy, thứ tự các lượt là gì? Vì sao khóa chính cần thực hiện sau các khóa phụ?

**Bài 6 — Hạng.** Hai người cùng số bài và phạt, khác mã. Mã được dùng để hiển thị tăng dần. Nếu thể lệ hạng cho họ đồng hạng, có thể so toàn tuple gồm mã để quyết định hai người có hòa hạng không?

**Bài 7 — Tìm kiếm.** Dãy được sắp theo số bài giảm, rồi phạt tăng. Vì sao không được mặc định tìm nhị phân theo phạt trên toàn dãy? Nêu một dãy phạt không đơn điệu vẫn đúng thứ tự đã yêu cầu.

**Bài 8 — Khóa đắt.** Comparator tính lại tổng một dãy con dài tối đa `L` ở mỗi lần so. Cận thời gian có thêm yếu tố nào? Khi dữ liệu không thay đổi, có thể chuẩn bị khóa theo cách nào?

**Bài 9 — Cấu trúc có thứ tự.** Một `set` chỉ so số bài và phạt. Hai bản ghi khác mã nhưng cùng hai giá trị có được coi là hai khóa phân biệt không? Cần xem lại gì nếu muốn giữ mọi người?

### Gợi ý tự đối chiếu

1. Ưu tiên hạn tăng, lợi ích giảm, mã tăng. So hạn nếu khác; nếu hòa so lợi ích bằng `>`; nếu vẫn hòa so mã bằng `<`. Các trường số cần kiểu đủ cho cận đề.
2. A trước B nhờ nhiều bài, B trước A nhờ phạt thấp. Hai chiều cùng `true`, vi phạm tính nhất quán; phạt chỉ được xét khi số bài bằng nhau.
3. Giữ nhập thì `9, 2` là đúng. Mã tăng thì cần mã làm khóa phụ hoặc một cách nhiều lượt ổn định tạo cùng thứ tự. Ổn định theo khóa cũ không tự tăng mã.
4. Trong nhóm cùng số bài, phạt cũng bị đảo thành 30 trước 20. Đổi hướng một khóa khác việc đảo thứ tự toàn tuple.
5. Mã tăng trước, phạt tăng tiếp theo, số bài giảm cuối cùng, với các lượt cần giữ ổn định. Lượt cuối gom khóa chính nhưng giữ thứ tự khóa phụ trong các nhóm hòa.
6. Không. Mã khác sẽ tách họ dù họ hòa theo tiêu chí hạng. So những trường thật sự quyết định hạng rồi áp dụng cách đánh số được thể lệ quy định.
7. Phạt chỉ tăng trong từng nhóm số bài. Ví dụ `6 bài, 200`; `5 bài, 10`; `5 bài, 40` có phạt `200, 10, 40`, không tăng toàn dãy.
8. Có thể thêm `O(L)` mỗi lần, tạo cận kiểu `O(nL log n)`. Nếu khóa cố định, tính một lần cho mỗi đối tượng rồi lưu, tính cả tiền xử lý và bộ nhớ.
9. Không, chúng tương đương theo comparator. Có thể thêm mã duy nhất, dùng cấu trúc cho nhiều phần tử tương đương hoặc dùng dãy rồi sắp, tùy thao tác bài cần.

Một thứ tự nhiều khóa đúng bắt đầu từ bảng ưu tiên rõ và kết thúc ở một quan hệ nghiêm ngặt, nhất quán. Hãy dùng khóa đầu tiên khác nhau để quyết định, xử lý trường hợp hòa theo đề và kiểm tra cách thứ tự được dùng ở bước sau. Khi lời giải thích, comparator và dữ liệu đầu ra cùng theo một quy ước, sắp xếp trở thành một bước có thể chứng minh và kiểm thử được.