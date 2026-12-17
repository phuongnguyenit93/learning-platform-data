# Áp dụng meet in the middle cho không gian tìm kiếm lớn

Một bài chọn hoặc không chọn từng phần tử có `2^n` khả năng. Với `n` khoảng 40, việc liệt kê mọi tập con thường đã quá lớn, dù chưa đến mức phù hợp với một thuật toán đa thức đơn giản. **Meet in the middle**, thường viết MITM, khai thác khoảng giữa đó bằng cách chia các quyết định thành hai phần, liệt kê mỗi phần rồi ghép kết quả bằng một điều kiện có thể kiểm tra hiệu quả.

Điểm quyết định không chỉ là chia đôi dữ liệu. Nếu sau khi chia vẫn thử mọi cặp kết quả của hai nửa, số phép ghép lại có thể bằng `2^n`. Lợi ích xuất hiện khi có thể dùng sắp xếp, tìm kiếm nhị phân, hai con trỏ hoặc một cấu trúc khác để tránh tích Descartes đầy đủ.

Bài học trình bày cách nhận biết điều kiện áp dụng, chứng minh phép ghép, tính thời gian và bộ nhớ, rồi cài một ví dụ tìm tập con có tổng đúng mục tiêu. Các ví dụ là bài tự chứa dùng để luyện kỹ thuật, không giả định giới hạn hay định dạng của một hệ thống chấm cụ thể.

## 1. Vì sao chia đôi tạo khác biệt lớn?

Giả sử mỗi trong `n` phần tử có hai trạng thái chọn hoặc không chọn.

```text
n = 20: 2^20 = 1048576 tập con.
n = 40: 2^40 = 1099511627776 tập con.
```

Tăng số phần tử từ 20 lên 40 làm số tập con tăng hơn một triệu lần. Nhưng nếu chia 40 phần tử thành hai nửa, mỗi nửa 20 phần tử, tổng số cấu hình cần liệt kê ban đầu là:

```text
2^20 + 2^20 = 2097152
```

Hai triệu cấu hình và hơn một nghìn tỉ cấu hình khác nhau rõ rệt về quy mô. Tuy nhiên, phải tính thêm cách ghép, bộ nhớ và chi phí mỗi cấu hình.

Nếu duyệt mọi tổng bên trái với mọi tổng bên phải, số cặp lại là:

```text
2^20 × 2^20 = 2^40
```

Như vậy, chia đôi nhưng ghép ngây thơ không giải quyết được vấn đề chính.

## 2. Điều kiện để áp dụng meet in the middle

MITM phù hợp khi có thể trả lời các câu hỏi sau:

1. Các quyết định có thể chia thành hai nhóm mà vẫn liệt kê độc lập được không?
2. Một cấu hình cục bộ cần lưu thông tin gì để kiểm tra khả năng kết hợp?
3. Từ hai bản tóm tắt cục bộ, có xác định đúng tính hợp lệ và mục tiêu toàn cục không?
4. Có cách tìm đối tác phù hợp nhanh hơn thử mọi cặp không?
5. Hai miền cấu hình sau chia có vừa thời gian và bộ nhớ không?

Với tổng tập con, mỗi nửa chỉ cần biết tổng và, nếu cần in phương án, các vị trí đã chọn. Hai tổng `L`, `R` tạo tổng toàn bộ `L + R`.

Với bài có thêm số lượng phần tử, tổng đơn lẻ không đủ: cần lưu cả số phần tử đã chọn hoặc chia danh sách theo số lượng. Với bài mà tính hợp lệ phụ thuộc các quan hệ chéo giữa hai nửa, có thể cần nhiều thông tin biên hơn.

Không phải mọi bài vét cạn đều có một bản tóm tắt gọn và một phép ghép nhanh. Khi phần tương tác giữa hai nửa quá phức tạp, chia đôi có thể chỉ dời khó khăn sang bước ghép.

## 3. Cân bằng hai nửa theo số cấu hình

Với một lựa chọn nhị phân cho mỗi phần tử, chia `k` và `n - k` phần tử cho số cấu hình:

```text
2^k và 2^(n − k)
```

Thông thường nên chọn hai kích thước chênh nhau nhiều nhất một. Nửa quá lớn sẽ chi phối thời gian hoặc bộ nhớ. Chia 40 thành 10 và 30 tạo một phía có hơn một tỉ cấu hình, kém cân bằng hơn 20 và 20.

Nhưng cân bằng số phần tử không phải quy tắc duy nhất cho mọi bài. Nếu đối tượng có số lựa chọn khác nhau, cần cân bằng theo số cấu hình thực hoặc chi phí sinh và ghép. Nếu chỉ một nửa cần lưu còn nửa kia có thể xử lý trực tuyến, có thể cân nhắc đánh đổi khác dựa trên giới hạn bộ nhớ.

Hãy viết số cấu hình dự kiến trước khi cài. Một con số cỡ `2^(n/2)` vẫn tăng rất nhanh: tăng `n` thêm 20 làm quy mô mỗi nửa tăng khoảng một nghìn lần. Không suy từ việc MITM hợp với 40 rằng nó cũng hợp với 80.

## 4. Bài toán xuyên suốt: tìm tập con có tổng đúng T

### 4.1. Đặc tả

Cho `n` số nguyên, mỗi vị trí được chọn nhiều nhất một lần. Tìm bất kỳ tập con vị trí có tổng đúng `T`. Cho phép tập rỗng.

Ràng buộc minh họa:

```text
1 ≤ n ≤ 40
|a[i]| ≤ 10^12
|T| ≤ 10^13
```

Nếu có nghiệm, in số phần tử được chọn, sau đó các chỉ số gốc bắt đầu từ `1`. Nếu không có nghiệm, in `-1`. Với tập rỗng, in số lượng `0` và một dòng chỉ số rỗng.

Ví dụ:

```text
Đầu vào:
6 9
7 -2 5 11 -4 3

Một đầu ra hợp lệ:
2
2 4
```

Vị trí 2 và 4 có tổng `-2 + 11 = 9`. Bài chấp nhận bất kỳ tập vị trí nào thỏa tổng, không yêu cầu ít phần tử nhất hoặc nhỏ nhất từ điển.

### 4.2. Chia quyết định

Chia dãy thành:

```text
Nửa trái: các vị trí 1, 2, 3 → [7, -2, 5].
Nửa phải: các vị trí 4, 5, 6 → [11, -4, 3].
```

Mọi tập con toàn dãy tách duy nhất thành phần chọn trong nửa trái và phần chọn trong nửa phải. Tổng của nó bằng tổng hai phần.

Một số tổng bên trái:

```text
0: tập rỗng.
7: chọn vị trí 1.
-2: chọn vị trí 2.
5: chọn vị trí 3 hoặc chọn vị trí 1, 2.
```

Một số tổng bên phải gồm `0`, `11`, `-4`, `3`, `7`, `14`, `-1`, `10`. Với tổng trái `L = -2`, cần tổng phải:

```text
T − L = 9 − (−2) = 11
```

Bên phải có tổng `11` từ vị trí 4, nên ghép được nghiệm.

### 4.3. Số âm không làm hỏng phép tách tổng

Đẳng thức `L + R = T` đúng cho mọi số nguyên. MITM tổng tập con không cần các phần tử dương.

Nhưng số âm làm mất một số cắt nhánh của bài dương. Nếu tổng tạm đã lớn hơn `T`, một số âm chưa chọn vẫn có thể kéo tổng về đúng `T`. Do đó, không tự bỏ mọi tổng vượt mục tiêu trong ví dụ này.

Với `a = [10, -1]`, `T = 9`, việc bỏ tổng `10` trước khi gặp `-1` có thể làm mất nghiệm. Tính đúng của liệt kê đầy đủ phải được giữ trước khi thêm cắt nhánh theo miền dấu.

## 5. Phép ghép bằng tìm kiếm nhị phân

Liệt kê tất cả tổng tập con bên phải và sắp xếp tăng dần. Với mỗi tổng `L` bên trái, tìm xem danh sách phải có giá trị `T - L` không.

```text
right_sums = mọi tổng tập con bên phải.
Sắp xếp right_sums.

Với mỗi cấu hình bên trái có tổng L:
    Tìm T − L trong right_sums.
    Nếu có, ghép hai cấu hình và trả nghiệm.
```

Một tìm kiếm nhị phân kiểm tra đối tác trong thời gian logarithm theo số tổng phải, thay vì quét toàn bộ phía phải cho mỗi `L`.

Nếu có nhiều cấu hình bên phải cùng tổng, bài chỉ cần một nghiệm nên bất kỳ cấu hình đại diện phù hợp đều dùng được. Tuy nhiên, muốn in vị trí, không được chỉ giữ số tổng rồi làm mất toàn bộ cách tạo ra nó.

Để tránh dùng lại một phần tử, hai tập vị trí đã được chia rời nhau. Mỗi cấu hình cục bộ dùng mỗi vị trí tối đa một lần; ghép hai cấu hình không tạo trùng vị trí giữa hai nửa.

## 6. Sinh mọi tổng mà không cộng lại toàn bộ từng tập

Một cách cơ bản duyệt từng mặt nạ rồi quét `k` bit để tính tổng có thời gian `O(k2^k)`. Có thể sinh tổng bằng mở rộng danh sách:

```text
Ban đầu có một cấu hình: tổng 0, không chọn gì.
Với từng phần tử x:
    Lấy các cấu hình đã có trước lượt này.
    Với mỗi cấu hình đó, tạo một cấu hình mới bằng cách thêm x.
```

Nếu trước lượt có `M` cấu hình, tạo đúng `M` cấu hình mới. Tổng số lượt tạo qua `k` phần tử là:

```text
1 + 2 + 4 + ... + 2^(k − 1) = 2^k − 1
```

Nếu cập nhật tổng và mặt nạ có chi phí hằng số, thời gian sinh là `O(2^k)`. Phải chốt số cấu hình cũ trước khi thêm; nếu vòng lặp dùng kích thước đang tăng, nó có thể tiếp tục sử dụng các cấu hình mới chứa chính phần tử hiện tại.

Cũng có thể sinh bằng đệ quy chọn hoặc bỏ, giữ tổng và mặt nạ trên đường gọi. Hai cách đều cần phân tích số nút và công việc thực tại mỗi nút.

## 7. Giữ mặt nạ để phục hồi chỉ số

Với một nửa có không quá 20 phần tử, một mặt nạ 32 bit không dấu đủ để lưu lựa chọn cục bộ:

```text
Bit j bằng 1 → chọn phần tử thứ j trong nửa đó.
Bit j bằng 0 → không chọn.
```

Mặt nạ bên phải cần đổi về chỉ số gốc bằng độ lệch kích thước nửa trái. Không dùng trực tiếp chỉ số cục bộ cho toàn dãy.

Một bản ghi có thể là:

```cpp
struct Entry {
    std::int64_t sum;
    std::uint32_t mask;
};
```

`sizeof(Entry)` có thể lớn hơn tổng kích thước hai trường vì căn chỉnh và phần đệm. Khi tính bộ nhớ thực tế, dùng kích thước bản ghi trong môi trường đang chạy, không mặc định mỗi bản ghi luôn đúng 12 byte.

Nếu chỉ cần trả có hoặc không, có thể không giữ mặt nạ. Nếu cần đếm số tập con, có thể cần tần suất thay vì một đại diện. Dữ liệu phải giữ phụ thuộc loại đáp án, không chỉ điều kiện tổng.
## 8. Cài đặt C++17: lưu một nửa, duyệt nửa còn lại

Đầu vào và đầu ra theo bài minh họa ở mục 4. Cài đặt lưu mọi cấu hình bên phải; bên trái được duyệt bằng đệ quy và tìm đối tác ngay ở mỗi lá. Vì vậy, không cần giữ đồng thời hai danh sách lớn.

```cpp
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <vector>

struct Entry {
    std::int64_t sum;
    std::uint32_t mask;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t target;
    if (!(std::cin >> n >> target)) {
        return 0;
    }
    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    int left_size = n / 2;
    int right_size = n - left_size;

    std::vector<Entry> right;
    right.reserve(std::size_t{1} << right_size);
    right.push_back({0, 0});

    for (int bit = 0; bit < right_size; ++bit) {
        std::size_t old_size = right.size();
        std::uint32_t flag = std::uint32_t{1} << bit;
        for (std::size_t j = 0; j < old_size; ++j) {
            Entry next = {
                right[j].sum + a[left_size + bit],
                right[j].mask | flag,
            };
            right.push_back(next);
        }
    }

    std::sort(right.begin(), right.end(),
              [](const Entry& x, const Entry& y) {
                  if (x.sum != y.sum) {
                      return x.sum < y.sum;
                  }
                  return x.mask < y.mask;
              });

    std::uint32_t answer_left = 0;
    std::uint32_t answer_right = 0;

    std::function<bool(int, std::int64_t, std::uint32_t)> search_left =
        [&](int position, std::int64_t sum,
            std::uint32_t mask) -> bool {
            if (position == left_size) {
                std::int64_t needed = target - sum;
                auto it = std::lower_bound(
                    right.begin(), right.end(), needed,
                    [](const Entry& entry, std::int64_t value) {
                        return entry.sum < value;
                    }
                );
                if (it != right.end() && it->sum == needed) {
                    answer_left = mask;
                    answer_right = it->mask;
                    return true;
                }
                return false;
            }

            if (search_left(position + 1, sum, mask)) {
                return true;
            }
            return search_left(
                position + 1,
                sum + a[position],
                mask | (std::uint32_t{1} << position)
            );
        };

    if (!search_left(0, 0, 0)) {
        std::cout << -1 << '\n';
        return 0;
    }

    std::vector<int> answer;
    for (int bit = 0; bit < left_size; ++bit) {
        if ((answer_left >> bit) & std::uint32_t{1}) {
            answer.push_back(bit + 1);
        }
    }
    for (int bit = 0; bit < right_size; ++bit) {
        if ((answer_right >> bit) & std::uint32_t{1}) {
            answer.push_back(left_size + bit + 1);
        }
    }

    std::cout << answer.size() << '\n';
    for (std::size_t i = 0; i < answer.size(); ++i) {
        if (i > 0) {
            std::cout << ' ';
        }
        std::cout << answer[i];
    }
    std::cout << '\n';
    return 0;
}
```

### Những chi tiết nối mã với mô hình

Ban đầu bên phải có cấu hình rỗng `{0, 0}`. Trong mỗi lượt, `old_size` được chốt trước khi thêm các cấu hình chứa phần tử mới. Một bản ghi `next` được tạo theo giá trị trước `push_back`, tránh giữ một tham chiếu tới phần tử cũ qua thao tác có thể làm thay đổi vùng lưu.

`reserve` chuẩn bị dung lượng, không tạo sẵn các phần tử; `push_back` mới tăng số bản ghi. Cận mỗi nửa không vượt 20 bảo đảm các phép dịch bit dùng trong mã nằm trong phạm vi kiểu tương ứng của môi trường C++ hỗ trợ các kiểu đã dùng.

Danh sách được sắp chủ yếu theo tổng. `lower_bound` so `entry.sum` với giá trị cần tìm, nên miền vẫn được phân hoạch đúng theo khóa tổng; khóa phụ mặt nạ chỉ tạo thứ tự rõ trong nhóm bằng tổng. Kết quả tìm biên vẫn phải được kiểm tra khác `end()` và có tổng đúng bằng `needed`.

Bên trái thử bỏ phần tử trước rồi chọn. Thứ tự này chỉ ảnh hưởng nghiệm được gặp đầu, không làm thay đổi tính đầy đủ. Bài cho bất kỳ nghiệm nên có thể trả thành công ngay khi ghép được hai nửa.

## 9. Chứng minh tính đúng của lời giải

### 9.1. Sinh đủ cấu hình bên phải

Trước khi xử lý một phần tử mới, giả sử danh sách chứa đúng mọi tập con của những phần tử phải đã xử lý, kèm tổng và mặt nạ đúng.

Mỗi tập con sau khi thêm phần tử mới thuộc một trong hai loại:

- Không chứa phần tử mới: đã nằm trong danh sách cũ.
- Có chứa phần tử mới: bỏ phần tử đó ra sẽ được một tập con cũ duy nhất; mã tạo đúng bản mới bằng cộng giá trị và bật bit.

Hai loại không trùng nhau theo mặt nạ. Bắt đầu từ tập rỗng, quy nạp cho thấy mọi tập con phải được sinh đúng một lần như một cấu hình, dù nhiều cấu hình có cùng tổng.

### 9.2. Liệt kê đủ cấu hình bên trái

Mỗi vị trí có hai nhánh bỏ hoặc chọn và chỉ số tăng sau mỗi quyết định. Mọi tập con bên trái ứng với duy nhất một đường quyết định và có tổng, mặt nạ đúng tại lá.

Nếu tìm kiếm chưa dừng ở một nghiệm, mọi lá tiếp theo vẫn được xét; không có cắt nhánh dựa vào dấu của tổng trong mã.

### 9.3. Phép ghép không tạo nghiệm giả

Khi tìm được bản ghi phải có `R = T - L`, hai phần rời nhau về chỉ số và mỗi phần dùng vị trí tối đa một lần. Tổng ghép là:

```text
L + R = L + (T − L) = T
```

Do đó, mọi phương án được in đều là tập con hợp lệ đạt mục tiêu, với chỉ số được chuyển về dãy gốc đúng theo độ lệch hai nửa.

### 9.4. Không bỏ sót nếu có nghiệm

Giả sử tồn tại tập con toàn dãy có tổng `T`. Tách nó thành trái và phải, có tổng `L`, `R`. Hai phần ấy đều có trong miền được liệt kê, và `R = T - L` nằm trong danh sách phải đã sắp.

Khi tới tổng trái tương ứng, tìm kiếm nhị phân sẽ tìm được một tổng phải phù hợp. Nếu chương trình đã dừng trước đó, nó đã có một nghiệm hợp lệ khác, vẫn thỏa yêu cầu. Vì vậy, trả `-1` chỉ xảy ra khi không có nghiệm.

## 10. Tính thời gian theo kích thước hai nửa

Đặt:

```text
k = floor(n/2)
h = n − k
L = 2^k
R = 2^h
```

Chi phí của cài đặt:

| Phần việc | Cận |
| --- | --- |
| Đọc và chia theo chỉ số | `O(n)` |
| Sinh danh sách phải | `O(R)` |
| Sắp xếp danh sách phải | `O(R log R)` |
| Duyệt các nút bên trái | `O(L)` |
| Tìm đối tác cho mọi lá trái trong trường hợp xấu | `O(L log R)` |
| Phục hồi phương án | `O(n)` |

Tổng là:

```text
O(n + R log R + L log R)
```

Với hai nửa cân bằng, thường viết gọn là:

```text
O(n × 2^(ceil(n/2)))
```

vì `log R = h = O(n)`. Cách viết quen thuộc `O(n2^(n/2))` diễn tả cùng quy mô khi bỏ khác biệt làm tròn hằng số, nhưng nên dùng dạng theo `L`, `R` để kiểm tra cài đặt cụ thể.

Không ghi toàn bộ là `O(2^(n/2))` khi mã vẫn sắp xếp và tìm nhị phân mà chưa có lập luận loại yếu tố logarithm. Nếu sinh từng tổng bằng quét mọi bit, riêng bước sinh cũng có thêm yếu tố theo kích thước nửa.

Gặp nghiệm sớm có thể giảm số lá trái thực sự duyệt, nhưng phía phải vẫn đã được tạo và sắp đầy đủ. Ca có nghiệm rỗng không làm toàn bộ cài đặt này thành thời gian hằng số.

## 11. Bộ nhớ và phạm vi số thường là giới hạn thực tế

### 11.1. Dữ liệu cùng tồn tại

Cài đặt giữ:

- Dãy gốc `O(n)`.
- Danh sách phải `R` bản ghi.
- Ngăn xếp duyệt trái sâu `O(k)`.
- Mặt nạ đáp án và danh sách chỉ số `O(n)`.
- Bộ nhớ phụ của sắp xếp theo triển khai.

Bỏ qua các hệ số và phần quản lý, dữ liệu chính là `O(R + n)`. Không giữ danh sách trái giúp giảm một vùng lớn so với bản lưu cả hai nửa.

Với `n = 40`, `R = 1048576`. Nếu trong môi trường cụ thể `sizeof(Entry) == 16`, vùng phần tử đang dùng cần:

```text
1048576 × 16 = 16777216 byte = 16 MiB
```

Đây là ví dụ có điều kiện theo kích thước bản ghi, chưa phải đỉnh bộ nhớ toàn tiến trình. Dung lượng dự trữ, bộ cấp phát, thư viện và vùng phụ cũng cần tính. Trong Python, một danh sách tuple chứa tổng và mặt nạ có đồ thị đối tượng khác, nên không thể lấy 16 byte này áp cho mỗi cấu hình.

Một bản đọc toàn bộ token, giữ hai danh sách tổng và tạo thêm bản sao sắp xếp có thể dùng nhiều hơn đáng kể bản chỉ lưu một phía. Hãy xét thời điểm cấp phát cùng tồn tại, không chỉ số phần tử cuối chương trình.

### 11.2. Tổng và hiệu cần kiểu đủ rộng

Mỗi nửa có tối đa 20 phần tử, mỗi giá trị có trị tuyệt đối không quá `10^12`, nên tổng nửa có trị tuyệt đối không vượt `2 × 10^13`. Với `|T| ≤ 10^13`, giá trị `needed = T - L` có trị tuyệt đối không vượt `3 × 10^13`.

Các giá trị này vừa số nguyên có dấu 64 bit. Mã đọc phần tử theo kiểu đó ngay từ đầu, nên phép cộng trung gian không bị thực hiện trong kiểu 32 bit rồi mới gán rộng.

Nếu thay ràng buộc, phải tính lại cận. Đáp án có thể là một tổng nhỏ nhưng các tổng cục bộ lớn trái dấu, nên chỉ nhìn `T` không đủ để chọn kiểu.

## 12. Biến thể đếm số tập con: phải giữ số lần xuất hiện

Nếu đổi yêu cầu thành đếm mọi tập chỉ số có tổng `T`, một tổng phải có thể xuất hiện nhiều lần. Với mỗi tổng trái `L`, cần cộng **số cấu hình** bên phải có tổng `T - L`, không chỉ cộng một vì tìm thấy giá trị ấy.

Có thể giữ danh sách tổng có trùng và dùng hai biên tìm kiếm để lấy số lần xuất hiện, hoặc gom thành các cặp `(tổng, tần suất)` sau sắp xếp.

Ví dụ dãy `[1, 1, 1, 1]`, mục tiêu `2`, chia mỗi nửa hai phần tử. Mỗi phía có:

```text
Tổng 0: 1 cấu hình.
Tổng 1: 2 cấu hình.
Tổng 2: 1 cấu hình.
```

Số cách ghép là:

```text
1 × 1 + 2 × 2 + 1 × 1 = 6
```

Sáu cách là sáu cặp chỉ số khác nhau, dù mọi phần tử cùng giá trị. Bỏ trùng tổng mà không giữ tần suất sẽ làm mất số cách.

Nếu dùng hai con trỏ trên hai danh sách đã sắp, khi gặp một cặp tổng đạt mục tiêu cần gom cả đoạn bằng nhau ở mỗi phía, rồi cộng tích hai số lượng. Chỉ tăng mỗi con trỏ một bước và cộng một có thể đếm thiếu.

Số tập con tối đa là `2^n`, nên với `n ≤ 40`, số đếm có thể vượt 32 bit nhưng nằm trong phạm vi 64 bit có dấu. Nếu bài lấy modulo, phép cộng và tích tần suất vẫn cần được thực hiện bằng cách đủ phạm vi trước khi giảm.

## 13. Biến thể tối ưu và ràng buộc bổ sung

### 13.1. Tổng lớn nhất không vượt T

Nếu mọi giá trị không âm và `T ≥ 0`, tập rỗng luôn là ứng viên. Với mỗi tổng trái `L ≤ T`, tìm tổng phải lớn nhất không vượt `T - L`, rồi cập nhật `L + R`.

Có thể dùng biên đầu tiên lớn hơn ngưỡng rồi xét phần tử ngay trước nó, sau khi kiểm tra tồn tại. `lower_bound` tìm tổng không nhỏ hơn không trực tiếp là tổng lớn nhất không vượt; dấu bằng và vị trí biên phải được xử lý đúng.

Nếu cho số âm, không được bỏ ngay mọi `L > T` vì một tổng phải âm có thể giúp ghép hợp lệ. Công thức tìm đối tác theo ngưỡng vẫn có thể dùng, nhưng điều kiện lọc và khởi tạo đáp án phải được phân tích lại. Với `T < 0`, tập rỗng không còn tự là ứng viên thỏa tổng không vượt `T`.

### 13.2. Chọn đúng K phần tử

Một bản ghi chỉ chứa tổng chưa đủ để ghép. Nếu phía trái chọn `c` phần tử, phía phải phải chọn `K - c`. Có thể chia danh sách tổng phải theo số lượng phần tử đã chọn, rồi chỉ tìm trong nhóm tương ứng.

Chứng minh cần thêm quan hệ số lượng:

```text
Số lượng trái + số lượng phải = K.
```

Nếu bỏ thông tin số lượng rồi tìm bất kỳ tổng phù hợp, chương trình có thể tạo đúng tổng nhưng sai số phần tử.

### 13.3. Hai tiêu chí như trọng lượng và giá trị

Bài tối đa hóa giá trị dưới sức chứa cần giữ ít nhất hai đại lượng cho mỗi cấu hình. Sắp theo trọng lượng và giữ giá trị tốt nhất của các ứng viên không vượt ngưỡng có thể là một hướng ghép.

Nếu loại các cấu hình bị trội, phải chứng minh cấu hình giữ lại có thể thay thế cấu hình bị bỏ với mọi đối tác cần xét. Đừng coi cùng trọng lượng hoặc cùng tổng tự đủ để bỏ những trường khác mà mục tiêu còn dùng.

MITM là khung tách và ghép; biểu diễn cụ thể và cấu trúc ghép phải thay đổi theo ràng buộc của từng bài.
## 14. So sánh với vét cạn và quy hoạch động theo tổng

Không nên chọn MITM chỉ vì `n` trông không quá lớn. Cần xem tham số nào nhỏ và yêu cầu gì được giữ.

| Hướng | Tham số chi phối | Điều kiện đáng xem xét |
| --- | --- | --- |
| Vét cạn toàn bộ | `2^n` | `n` rất nhỏ hoặc dùng làm tham chiếu |
| MITM | Khoảng `2^(n/2)` cấu hình, thêm chi phí ghép | Số phần tử vừa phải, miền giá trị lớn |
| DP theo tổng không âm | Thường theo `nW` hoặc một cận tổng | Mục tiêu hoặc tổng giá trị đủ nhỏ |
| Quay lui có cắt nhánh | Số trạng thái thực sự duyệt, có thể vẫn hàm mũ | Có cận và cấu trúc giúp loại nhánh |

Với 40 phần tử nhưng mục tiêu tới `10^12`, mảng DP theo mọi tổng có thể quá lớn. MITM không đánh chỉ số theo mục tiêu, nên có thể phù hợp hơn về miền giá trị.

Ngược lại, nếu `n` rất lớn nhưng tổng cần xét chỉ vài nghìn và các điều kiện DP phù hợp, MITM có thể hoàn toàn không khả thi vì số cấu hình mỗi nửa. Cần chọn theo toàn bộ ràng buộc.

MITM thường có chi phí bộ nhớ đáng kể. Một thuật toán quay lui ít lưu dữ liệu hơn có thể dùng bộ nhớ thấp nhưng không có cùng bảo đảm về số nút thực tế. Đánh đổi phải được phân tích, không chỉ so một nhãn độ phức tạp.

## 15. Kiểm thử từ phép tách và phép ghép

Với bài tìm một tập con, kiểm tra phương án theo tính chất:

```text
Mọi chỉ số nằm trong 1..n.
Không chỉ số nào xuất hiện hai lần.
Số chỉ số khớp số lượng đã in.
Tổng các giá trị ở chỉ số đó đúng bằng T.
```

Không yêu cầu đầu ra trùng đúng một tập mẫu nếu bài cho bất kỳ nghiệm. Nếu chương trình in `-1`, với ca nhỏ có thể đối chiếu sự tồn tại bằng liệt kê toàn bộ.

Các ca nên có:

| Ca | Điều cần kiểm tra |
| --- | --- |
| `n = 1`, giá trị bằng `T` | Một nửa có thể rỗng, phục hồi một chỉ số |
| `T = 0` | Có tập rỗng theo đặc tả |
| Nghiệm chỉ dùng phần tử bên trái | Cấu hình phải rỗng vẫn được lưu |
| Nghiệm chỉ dùng phần tử bên phải | Tổng trái rỗng vẫn được xét |
| Nghiệm cần cả hai nửa | Phép ghép và độ lệch chỉ số |
| `n` lẻ | Kích thước hai nửa khác nhau |
| `[10, -1]`, `T = 9` | Không loại tổng lớn hơn mục tiêu khi có số âm |
| `[1, 1, 1, 1]`, `T = 2` | Tổng trùng; khác biệt giữa tìm và đếm |
| `[2, 4, 6]`, `T = 5` | Vô nghiệm và kết quả tìm biên không bằng giá trị cần |
| Giá trị lớn trái dấu | Kiểu số của tổng và `T - L` |

Ví dụ `[10, -1]` có nghiệm cả hai vị trí. Với `[2, 4, 6]`, mọi tổng là số chẵn, nên mục tiêu `5` không thể đạt. Đây là đáp án tham chiếu suy ra được, không cần tin đầu ra của một chương trình thứ hai.

### Đối chiếu trên miền nhỏ

Có thể sinh nhiều dãy ngắn có số âm, số `0` và giá trị trùng, rồi so MITM với liệt kê toàn bộ. Khi lệch:

1. Lưu chính đầu vào và hai kết quả.
2. Xác nhận bộ sinh tạo dữ liệu hợp lệ.
3. Nếu MITM in phương án, tính lại tổng và chỉ số trực tiếp.
4. Nếu nó nói vô nghiệm, kiểm tra tập mà vét cạn tìm được.
5. Rút gọn ca nhưng giữ lỗi, rồi sửa nguyên nhân đã xác nhận.

Một bộ test nhỏ không kiểm tra hết bộ nhớ của hàng triệu bản ghi. Sau khi đúng, cần ca gần cận `n` cho tài nguyên và ca giá trị lớn cho số học. Đừng dùng một ca đã biết vô nghiệm do tính chẵn lẻ để kỳ vọng chương trình tự cắt sớm nếu mã không có điều kiện đó; nó vẫn có thể chạy toàn tìm kiếm theo thiết kế.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chia đôi rồi thử mọi cặp tổng | Quay lại `2^n` phép ghép | Sắp xếp và tìm đối tác hoặc một phép ghép nhanh có chứng minh |
| Loại mọi tổng vượt `T` | Mất nghiệm nếu có số âm | Dùng đúng miền dấu khi cắt |
| Bỏ trùng tổng trong bài đếm | Mất số tập chỉ số | Giữ tần suất và nhân số cách hai phía |
| Chỉ lưu tổng trong bài phải in chỉ số | Không phục hồi được phương án | Giữ mặt nạ hoặc một đại diện phù hợp |
| Quên cấu hình rỗng | Mất nghiệm nằm trọn một phía | Sinh tổng `0` với mặt nạ rỗng |
| Thêm cấu hình trong vòng có kích thước thay đổi | Có thể dùng phần tử nhiều lần hoặc không dừng như dự kiến | Chốt kích thước cũ trước khi mở rộng |
| Dùng kiểu hẹp rồi gán tổng sang kiểu rộng | Biểu thức trung gian đã sai | Chọn kiểu đủ rộng cho toán hạng |
| `lower_bound` luôn được coi là tìm thấy | Có thể là `end()` hoặc tổng lớn hơn | Kiểm tra cả tồn tại và bằng nhau |
| Dùng chỉ số phải như chỉ số toàn dãy | In sai vị trí | Cộng độ lệch nửa trái và chuyển về chỉ số từ 1 |
| Tính bộ nhớ theo mỗi tổng 8 byte dù giữ cả mask | Đánh giá thiếu vùng dữ liệu | Tính kích thước bản ghi và vùng cùng tồn tại |

Một lỗi cài đặt không phải lý do để bỏ kỹ thuật nếu mô hình và cận vẫn phù hợp. Ngược lại, một ca chạy đúng không làm bước ghép bậc hai trở nên khả thi ở cận lớn.

## 17. Quy trình tự thiết kế MITM cho bài mới

Bạn có thể ghi lại các bước:

1. **Đối tượng toàn cục:** một phương án gồm những quyết định nào?
2. **Phép chia:** mỗi quyết định thuộc một nửa nào và có bị dùng lặp không?
3. **Bản tóm tắt:** tổng, số lượng, trọng lượng, giá trị hoặc trạng thái biên nào cần giữ?
4. **Tương ứng:** mỗi phương án gốc tách và ghép lại thế nào?
5. **Phép ghép nhanh:** tìm bằng nhau, tìm không vượt ngưỡng hay tối ưu theo nhiều khóa?
6. **Thông tin đầu ra:** chỉ cần giá trị, đếm số cách hay phục hồi chỉ số?
7. **Tài nguyên:** số cấu hình hai phía, thời gian sinh, sắp và tìm, bộ nhớ đỉnh.
8. **Biên:** phần rỗng, tổng trùng, số âm, nửa lệch và số lớn.

Nếu chưa trả lời được bước ghép nhanh, đừng mặc định chia đôi đã đủ. Nếu bản tóm tắt bỏ thông tin mà tính hợp lệ còn cần, bổ sung trạng thái trước khi cài.

Một phép quy tốt cần chỉ rõ chiều đi và chiều về giữa phương án gốc với cặp cấu hình. Với bài đếm, cần thêm số lần biểu diễn; với tối ưu, cần bảo toàn mục tiêu hoặc có công thức chuyển đúng.

## 18. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Quy mô.** Với `n = 40`, có bao nhiêu tập con toàn bộ? Nếu chia đều, mỗi nửa có bao nhiêu cấu hình? Vì sao thử mọi cặp sau chia vẫn không tạo lợi ích mong muốn?

**Bài 2 — Điều kiện ghép.** Trong ví dụ `T = 9`, tổng trái là `-2`. Cần tìm tổng phải bao nhiêu? Vì sao dùng `T + L` thay vì `T - L` sẽ sai ý nghĩa?

**Bài 3 — Số âm.** Với `[10, -1]` và mục tiêu `9`, vì sao loại tổng `10` làm mất nghiệm? Điều kiện dấu nào có thể cho phép một số cắt nhánh mà ví dụ số âm không dùng được?

**Bài 4 — Sinh tăng dần.** Danh sách có `M` cấu hình trước khi thêm phần tử mới. Vì sao phải chỉ mở rộng đúng `M` cấu hình cũ? Tổng số cấu hình cuối sau `k` phần tử là bao nhiêu?

**Bài 5 — Đếm.** Dãy `[1, 1, 1, 1]`, mục tiêu `2`, chia hai và hai. Hãy dùng tần suất tổng mỗi phía tính số cặp cấu hình. Nếu chỉ giữ tập hợp tổng phân biệt, thông tin nào bị mất?

**Bài 6 — Phục hồi.** Nửa trái có 3 phần tử. Bit cục bộ `1` của mặt nạ phải được bật thì đó là chỉ số gốc nào theo cách đánh từ `1`? Vì sao không in trực tiếp `1`?

**Bài 7 — Bộ nhớ.** Có `2^20` bản ghi và `sizeof(Entry) = 16` ở máy đang dùng. Phần tử đang dùng chiếm bao nhiêu MiB? Vì sao số này chưa bằng bộ nhớ tối đa toàn chương trình?

**Bài 8 — Chọn thuật toán.** Một bài có rất nhiều phần tử nhưng tổng không âm chỉ vài nghìn; bài khác có 40 phần tử với giá trị đến `10^12`. Vì sao hai bài có thể cần chọn hướng khác nhau dù đều là tổng tập con?

**Bài 9 — Biến thể.** Đề yêu cầu chọn đúng 5 phần tử có tổng `T`. Một bản chỉ lưu tổng và tìm bất kỳ đối tác bằng nhau có đủ không? Cần thêm trường hoặc nhóm trạng thái nào?

### Gợi ý tự đối chiếu

1. Toàn bộ có `1099511627776` tập. Mỗi nửa có `1048576`; tích hai số cấu hình vẫn là `2^40`. Cần giảm chi phí ghép bằng cấu trúc phù hợp.
2. Cần `9 - (-2) = 11`. Điều kiện là `L + R = T`, nên `R = T - L`, không phải tổng tùy ý với `L`.
3. `10 + (-1) = 9` là nghiệm. Với số không âm, thêm phần tử không làm tổng giảm; nhưng mọi cắt nhánh vẫn phải xét trạng thái và yêu cầu cụ thể, không chuyển sang bài có âm.
4. Nếu mở rộng cả cấu hình mới, có thể thêm lại cùng phần tử. Sau `k` phần tử có `2^k` cấu hình, gồm tập rỗng.
5. Có `1×1 + 2×2 + 1×1 = 6` cách. Tập tổng phân biệt bỏ số cấu hình cùng tổng, làm mất danh tính các lần chọn vị trí.
6. Chỉ số là `3 + 1 + 1 = 5`. Bit là chỉ số cục bộ từ `0`, còn đầu ra cần vị trí toàn dãy từ `1`.
7. `16777216` byte, bằng `16 MiB`. Chưa gồm dữ liệu gốc, bộ nhớ phụ, dung lượng dư, bộ cấp phát, thư viện và môi trường.
8. DP theo tổng có thể phù hợp khi miền tổng nhỏ; MITM phụ thuộc số quyết định và phù hợp hơn với số phần tử vừa phải nhưng giá trị lớn. Phải tính đủ tài nguyên và điều kiện áp dụng.
9. Chưa đủ vì đúng tổng chưa bảo đảm đúng số phần tử. Giữ số lượng chọn và ghép nhóm trái có `c` với nhóm phải có `5 - c`.

Meet in the middle giảm không gian liệt kê bằng cách tách quyết định và tìm đối tác có tổ chức. Hãy chứng minh bản tóm tắt giữ đủ thông tin, dùng phép ghép nhanh thay cho thử mọi cặp và tính cả bộ nhớ của các cấu hình. Khi các phần đó rõ ràng, kỹ thuật trở thành một lựa chọn có căn cứ giữa vét cạn toàn bộ và những hướng dựa trên tham số khác.