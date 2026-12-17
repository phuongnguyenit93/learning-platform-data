# Tìm kiếm nhị phân trên miền chỉ số và miền đáp án

Tìm kiếm nhị phân không chỉ dùng để tìm một giá trị trong dãy đã sắp xếp. Bản chất của nó là tìm một điểm chuyển trong một miền có thứ tự, nơi một điều kiện thay đổi theo một chiều đã biết. Miền đó có thể là chỉ số phần tử, thời gian, sức chứa hoặc một giá trị đáp án cần tối ưu.

Muốn áp dụng đúng, bạn phải xác định **miền đang tìm**, **điều kiện kiểm tra**, **tính đơn điệu** và **ý nghĩa của hai biên**. Có một khoảng số chưa đủ để dùng nhị phân; một hàm kiểm tra nhanh nhưng không đơn điệu cũng không cho phép loại nửa miền một cách an toàn.

Bài học bắt đầu bằng tìm biên trên dãy, rồi chuyển sang tìm thời gian tối thiểu để sản xuất đủ sản phẩm. Cả hai đều được chứng minh bằng việc các phần bị loại không thể chứa đáp án cần tìm. Các ví dụ dùng C++17 và có định dạng tự chứa.

## 1. Mô hình chung: tìm vị trí đầu tiên điều kiện đúng

Giả sử một điều kiện `P(x)` trên miền có thứ tự có dạng:

```text
false false false ... false true true ... true
```

Điều kiện đơn điệu theo hướng này khi:

> Nếu `P(x)` đúng, thì `P(y)` cũng đúng với mọi `y ≥ x` trong miền.

Tìm kiếm nhị phân có thể tìm điểm đúng đầu tiên. Mỗi lần xét trung điểm:

- Nếu điều kiện sai, điểm đúng đầu tiên không nằm ở trung điểm hoặc phía trước nó.
- Nếu điều kiện đúng, trung điểm có thể là đáp án, nhưng vẫn cần tìm xem có điểm đúng sớm hơn không.

Vì vậy, cập nhật hai nhánh không nhất thiết đối xứng về việc giữ hay bỏ trung điểm. Nó phụ thuộc trung điểm đã bị chứng minh không phải đáp án hay vẫn là một ứng viên.

Miền có thể toàn đúng hoặc toàn sai. Cách biểu diễn trường hợp không có điểm chuyển cần được quy định rõ: trả một chỉ số ngoài dãy làm dấu hiệu, kiểm tra trước rằng có nghiệm hoặc có một nhánh vô nghiệm riêng.

## 2. So sánh hai miền thường gặp

| Thành phần | Miền chỉ số | Miền đáp án |
| --- | --- | --- |
| Đối tượng được xét | Vị trí trong dãy hoặc danh sách | Một giá trị có thể làm đáp án |
| Nguồn thứ tự | Dữ liệu đã được sắp hoặc phân hoạch | Quan hệ lớn, nhỏ của giá trị ứng viên |
| Ví dụ điều kiện | `a[i] ≥ x` | Trong thời gian `t`, có làm được ít nhất `K` sản phẩm không? |
| Chi phí một lần kiểm tra | Thường `O(1)` với truy cập mảng | Có thể là `O(n)`, duyệt đồ thị hoặc một thuật toán khác |
| Cần chứng minh | Thứ tự dãy tạo điều kiện đơn điệu | Tăng hoặc giảm đáp án ứng viên ảnh hưởng khả thi thế nào |
| Thời gian tổng | Thường logarithm sau khi đã có dữ liệu phù hợp | Số lần kiểm tra nhân chi phí kiểm tra |

Sự khác biệt về chi phí kiểm tra rất quan trọng. Tìm kiếm trên miền đáp án không tự có tổng thời gian `O(log U)` nếu mỗi lần kiểm tra còn duyệt `n` phần tử.

## 3. Miền chỉ số: lower bound trên dãy không giảm

### 3.1. Đặc tả

Cho dãy `a` sắp xếp không giảm, có `n` phần tử. Với giá trị `x`, tìm vị trí đầu tiên `p` có `a[p] ≥ x`. Nếu không có, trả `n`. Chỉ số từ `0`; cho phép dãy rỗng.

Ví dụ:

```text
a = [1, 3, 3, 3, 8]
x = 3 → p = 1
x = 4 → p = 4
x = 9 → p = 5, không có phần tử phù hợp
```

Dãy không giảm làm điều kiện `a[i] ≥ x` có dạng sai rồi đúng. Giá trị trùng không phá đơn điệu, nhưng khiến việc trả ngay một vị trí bất kỳ bằng `x` chưa giải đúng yêu cầu tìm vị trí đầu.

### 3.2. Quy ước đoạn nửa mở

Dùng `left = 0`, `right = n` và đoạn chưa phân loại `[left, right)`.

Bất biến tại đầu lượt:

```text
0 ≤ left ≤ right ≤ n.
Mọi vị trí trước left có a[i] < x.
Mọi vị trí từ right trở đi trong dãy có a[i] ≥ x.
```

Biên `right` có thể bằng `n`, là vị trí kết thúc chứ không phải phần tử được đọc. Ta chỉ truy cập trung điểm khi `left < right`, nên `left ≤ mid < right ≤ n`.

### 3.3. Cài đặt C++17

```cpp
#include <vector>

int lower_index(const std::vector<long long>& a, long long x) {
    int left = 0;
    int right = static_cast<int>(a.size());

    while (left < right) {
        int mid = left + (right - left) / 2;
        if (a[mid] < x) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }

    return left;
}
```

Hàm giả sử kích thước dãy vừa kiểu `int` theo ràng buộc sử dụng và dãy đã sắp không giảm. Không được gọi trên một dãy tùy ý rồi coi kết quả tìm được có ý nghĩa lower bound.

### 3.4. Vì sao cập nhật đúng?

Nếu `a[mid] < x`, mọi phần tử trước hoặc tại `mid` đều nhỏ hơn `x` do dãy không giảm. Vì vậy, có thể loại cả đoạn đến `mid` và đặt `left = mid + 1`.

Nếu `a[mid] ≥ x`, mọi phần tử từ `mid` trở đi đều không nhỏ hơn `x`. Đặt `right = mid` mở rộng vùng đã biết đúng; `mid` vẫn có thể là biên đáp án và được giữ qua giá trị của `right`.

Ban đầu hai vùng ngoài đoạn đều rỗng, nên bất biến đúng. Khi `left = right = p`, mọi vị trí trước `p` nhỏ hơn `x`, mọi vị trí từ `p` trở đi không nhỏ hơn `x`. Đây chính là yêu cầu. Nếu `p = n`, mọi phần tử thật đều nhỏ hơn `x`.

Độ dài `right - left` giảm nghiêm ngặt mỗi lượt, nên vòng dừng. Miền được thu hẹp theo tỉ lệ, cho thời gian `O(log(n + 1))`, bộ nhớ phụ `O(1)`.

## 4. Upper bound, tìm phần tử và đếm phần tử trùng

Upper bound tìm vị trí đầu tiên có giá trị **lớn hơn** `x`. Vẫn dùng cùng quy ước nhưng thay điều kiện loại bên trái:

```cpp
int upper_index(const std::vector<long long>& a, long long x) {
    int left = 0;
    int right = static_cast<int>(a.size());
    while (left < right) {
        int mid = left + (right - left) / 2;
        if (a[mid] <= x) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }
    return left;
}
```

Với `[1, 3, 3, 3, 8]`:

| `x` | Lower bound | Upper bound | Số lần xuất hiện |
| --- | --- | --- | --- |
| 0 | 0 | 0 | 0 |
| 3 | 1 | 4 | 3 |
| 4 | 4 | 4 | 0 |
| 10 | 5 | 5 | 0 |

Số lần xuất hiện là `upper - lower`. Nếu muốn xác nhận có `x`, cần kiểm tra vị trí lower khác `n` rồi mới đọc phần tử và so bằng:

```cpp
int position = lower_index(a, x);
bool exists = position < static_cast<int>(a.size())
           && a[position] == x;
```

Điều kiện bảo vệ đứng trước truy cập theo cơ chế ngắn mạch của `&&`. Kết quả lower bound không tự là bằng chứng có phần tử bằng `x`.

### Dùng thư viện

C++ có `std::lower_bound`, `std::upper_bound` trong header `algorithm` cho các thao tác tương ứng. Trên mảng hoặc `vector` có thứ tự thích hợp, chúng là công cụ thuận tiện.

Nếu sắp theo một comparator riêng, cách tìm biên phải dùng quan hệ tương thích với miền được phân hoạch. Một dãy giảm dần không đáp ứng ngay cùng điều kiện như dãy tăng mặc định.

Chi phí tìm kiếm nhị phân cũng gắn với cấu trúc dữ liệu. Truy cập trung điểm của một mảng là khác với di chuyển trên một cấu trúc không có truy cập ngẫu nhiên. Không lấy số phép so sánh logarithm làm thời gian toàn bộ cho mọi loại iterator mà không xét các thao tác di chuyển.

## 5. Không sắp xếp nếu việc đó làm thay đổi bài toán

Nếu dãy chưa sắp, có thể sắp trước rồi tìm biên khi yêu cầu chỉ phụ thuộc giá trị. Cần cộng chi phí sắp và giữ chỉ số gốc nếu phải in vị trí ban đầu.

Nhưng sắp xếp thay quan hệ kề nhau và thứ tự đầu vào. Với bài đoạn con liên tiếp, một cấu trúc của dãy đã sắp chưa chắc tương đương dãy gốc. Không dùng sắp như một thao tác chuẩn bị mặc định chỉ để có thể gọi nhị phân.

Tương tự, một dãy sắp theo nhiều khóa có thể chỉ đơn điệu theo một khóa phụ trong từng nhóm, không phải toàn dãy. Phải kiểm tra đúng điều kiện đang tìm, không dựa vào việc dữ liệu “đã được sort” nói chung.

## 6. Miền đáp án: từ tối ưu hóa sang kiểm tra khả thi

Giả sử cần thời gian nhỏ nhất để hoàn tất một công việc. Thay vì tìm trực tiếp thời gian tối ưu, đặt câu hỏi quyết định:

```text
P(t): Có thể hoàn tất trong không quá t đơn vị thời gian không?
```

Nếu thêm thời gian không làm mất một phương án đã thực hiện được, điều kiện có thể đơn điệu từ sai sang đúng. Khi ấy đáp án tối ưu là thời gian nguyên đầu tiên mà `P(t)` đúng.

Cần chứng minh hai mối liên hệ:

1. `P(t)` được chương trình kiểm tra đúng, tương đương yêu cầu khả thi của bài.
2. `P(t)` có hướng đơn điệu cho phép loại miền.

Chỉ đặt tên hàm `check` hoặc `feasible` không tạo được hai bảo đảm ấy. Một kiểm tra tham lam sai có thể khiến toàn bộ nhị phân loại mất đáp án thật, dù vòng cập nhật biên hoàn toàn đúng.

## 7. Ví dụ: nhiều máy sản xuất độc lập

### 7.1. Đặc tả tự chứa

Có `n` máy độc lập, cùng bắt đầu hoạt động ở thời điểm `0`. Máy `i` cần `a[i]` đơn vị thời gian để tạo một sản phẩm và tiếp tục tạo sản phẩm theo chu kỳ đó. Không có thời gian khởi động hoặc giới hạn nguyên liệu.

Cần tìm thời gian nguyên không âm nhỏ nhất để có tổng ít nhất `K` sản phẩm.

```text
1 ≤ n ≤ 200000
1 ≤ K ≤ 10^9
1 ≤ a[i] ≤ 10^9
```

Đầu vào gồm `n K`, tiếp theo là `n` thời gian máy. Đầu ra một số nguyên: thời gian nhỏ nhất.

Ví dụ:

```text
Đầu vào:
3 7
3 2 5

Đầu ra:
8
```

Tại thời gian `7`, các máy tạo `2 + 3 + 1 = 6` sản phẩm. Tại thời gian `8`, chúng tạo `2 + 4 + 1 = 7`. Vì lượng sản phẩm không giảm theo thời gian, kiểm tra hai thời điểm này cùng lập luận đơn điệu cho thấy đáp án là `8`.

### 7.2. Công thức khả thi

Máy `i` hoàn tất `floor(t / a[i])` sản phẩm trong thời gian `t`. Vì `t ≥ 0`, `a[i] > 0`, phép chia nguyên phù hợp với floor.

```text
P(t) đúng khi tổng floor(t / a[i]) trên mọi máy ≥ K.
```

Mỗi máy hoạt động độc lập, nên cộng số lượng tạo được không vi phạm một ràng buộc chia sẻ nào trong đặc tả. Nếu bài có tài nguyên chung hoặc các máy phụ thuộc nhau, công thức này cần được xây lại.

### 7.3. Chứng minh đơn điệu

Nếu `t1 ≤ t2`, thì `floor(t1 / a[i]) ≤ floor(t2 / a[i])` với mọi máy do mẫu dương. Cộng các bất đẳng thức cho thấy tổng sản phẩm không giảm.

Vì vậy, nếu tại `t1` đã có ít nhất `K`, tại mọi thời gian lớn hơn cũng đủ. Điều kiện đúng có dạng một đoạn cuối miền.

Không dùng điều kiện “tổng sản phẩm đúng bằng K” làm predicate thay thế. Sau khi tổng vượt `K`, điều kiện bằng có thể thành sai; một số giá trị tổng còn có thể bị nhảy qua do nhiều máy hoàn tất cùng lúc. Bài cần ít nhất `K`, nên predicate phải phản ánh điều đó.
## 8. Chọn cận có căn cứ cho miền đáp án

Đặt `fastest` là thời gian của máy nhanh nhất. Chỉ máy ấy hoạt động cũng tạo đủ `K` sản phẩm sau:

```text
upper = fastest × K
```

Vì các máy còn lại chỉ bổ sung sản phẩm, `P(upper)` chắc chắn đúng. Cận dưới `0` không thể vượt đáp án vì thời gian không âm. Với `K ≥ 1` và mọi máy có thời gian dương, `P(0)` sai.

Dùng miền ứng viên đóng:

```text
[low, high] = [0, fastest × K]
```

Không nhầm với đoạn nửa mở `[left, right)` của bài tìm chỉ số. Ở đây, `high` là một giá trị thời gian khả thi, nằm trong tập ứng viên có thể trả về.

Với các cận đã cho:

```text
fastest × K ≤ 10^9 × 10^9 = 10^18
```

Giá trị này vừa số nguyên có dấu 64 bit. Phép nhân phải được thực hiện trong kiểu đủ rộng, không nhân hai `int` trước rồi gán kết quả sang kiểu rộng.

### Khi chưa biết một cận khả thi

Một số bài có thể dùng tăng gấp đôi cận rồi kiểm tra cho tới khi khả thi. Cách đó chỉ hợp lý nếu đã biết bài có nghiệm hữu hạn hoặc có cơ chế kết luận vô nghiệm, và các phép tăng cận được bảo vệ khỏi tràn.

Không lặp `high *= 2` mãi với kiểu cố định rồi mong gặp nghiệm. Nếu bài vô nghiệm hoặc cận vượt kiểu, vòng có thể sai hoặc không dừng đúng. Trong ví dụ máy, cận công thức đã rõ nên không cần tìm bằng tăng đôi.

## 9. Kiểm tra khả thi mà không cộng tràn tổng sản phẩm

Tại `t` rất lớn, tổng `t / a[i]` qua nhiều máy có thể vượt kiểu ngay cả khi `t`, từng thương và `K` đều vừa kiểu. Với `n = 200000`, `t = 10^18`, mọi `a[i] = 1`, tổng toán học có thể tới `2 × 10^23`.

Ta không cần biết tổng chính xác sau khi nó đã đạt `K`. Có thể dừng sớm và giữ biến cộng dồn luôn nhỏ hơn `K`:

```cpp
bool enough(std::int64_t time,
            const std::vector<std::int64_t>& machine,
            std::int64_t target) {
    std::int64_t produced = 0;
    for (std::int64_t duration : machine) {
        std::int64_t amount = time / duration;
        if (amount >= target - produced) {
            return true;
        }
        produced += amount;
    }
    return false;
}
```

Giao diện giả sử `time ≥ 0`, `target ≥ 1`, mọi `duration > 0` và các giá trị trong phạm vi kiểu. Trong mỗi lượt đang tiếp tục, `produced < target`, nên `target - produced` dương và an toàn theo cận đã chọn.

Nếu `amount` đủ bù phần còn thiếu, trả `true` trước khi cộng. Nếu chưa đủ, tổng mới vẫn nhỏ hơn `target`, nên không tăng tới tổng khổng lồ không cần thiết.

Đây là dừng sớm có chứng minh: các máy sau không tạo số lượng âm, nên khi đã đủ không thể trở lại thiếu. Nó giữ đúng kết quả của predicate mà không tính toàn bộ tổng.

Một công thức như `min(target, produced + amount)` chỉ an toàn nếu phép cộng bên trong đã được chứng minh không tràn. Lấy min sau một phép toán không hợp lệ không khôi phục tính đúng.

## 10. Vòng nhị phân trên đoạn đóng đáp án

Duy trì bất biến:

```text
Đáp án tối ưu nằm trong [low, high].
high là một giá trị khả thi.
```

Trong khi `low < high`, chọn trung điểm thấp:

```text
mid = low + floor((high − low)/2)
```

- Nếu `P(mid)` đúng, đáp án nhỏ nhất không vượt `mid`, nên đặt `high = mid`.
- Nếu `P(mid)` sai, mọi giá trị không lớn hơn `mid` cũng sai theo đơn điệu, nên đặt `low = mid + 1`.

Ở nhánh đúng, vẫn giữ `mid` vì nó có thể là đáp án. Ở nhánh sai, loại `mid` vì đã chứng minh không khả thi.

Khi `low < high`, có `low ≤ mid < high`. Nhánh đúng giảm `high`, nhánh sai tăng `low`, nên độ dài miền nguyên giảm nghiêm ngặt. Khi dừng, hai biên trùng nhau và chỉ còn đúng một ứng viên; bất biến cho biết đó là đáp án.

### Không giữ bất biến sai sau một cập nhật

Ban đầu `low = 0` là một điểm sai, nhưng sau nhánh `low = mid + 1`, giá trị mới có thể đã đúng. Vì vậy, không được mô tả vòng này như đang luôn giữ “low sai, high đúng”. Nó giữ đáp án trong một đoạn đóng và high khả thi.

Một khuôn khác có thể thật sự dùng hai mốc sai, đúng và dừng khi khoảng cách bằng 1. Khuôn đó có cập nhật và cách trả kết quả riêng. Cả hai đều dùng được nếu được chứng minh nhất quán; không trộn bất biến của khuôn này với câu lệnh của khuôn kia.

## 11. Chương trình hoàn chỉnh cho bài máy sản xuất

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

bool enough(std::int64_t time,
            const std::vector<std::int64_t>& machine,
            std::int64_t target) {
    std::int64_t produced = 0;
    for (std::int64_t duration : machine) {
        std::int64_t amount = time / duration;
        if (amount >= target - produced) {
            return true;
        }
        produced += amount;
    }
    return false;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t target;
    if (!(std::cin >> n >> target)) {
        return 0;
    }

    std::vector<std::int64_t> machine(n);
    for (auto& duration : machine) {
        std::cin >> duration;
    }

    std::int64_t fastest = *std::min_element(machine.begin(), machine.end());
    std::int64_t low = 0;
    std::int64_t high = fastest * target;

    while (low < high) {
        std::int64_t mid = low + (high - low) / 2;
        if (enough(mid, machine, target)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    std::cout << low << '\n';
    return 0;
}
```

Chương trình dựa vào đúng các cận và bảo đảm ở mục 7. Không cần sắp thời gian máy: tìm máy nhanh nhất là một lượt tuyến tính. Đổi thứ tự máy có thể làm dừng sớm trong `enough` xảy ra khác nhau, nhưng không thay kết quả và không làm mất cận xấu `O(n)` mỗi lần kiểm tra.

Độ lớn đáp án không được ép xuống `int`. Cả thời gian máy và mục tiêu có kiểu 64 bit trước phép nhân tạo cận, nên phép nhân không thực hiện theo kiểu hẹp.

Công thức trung điểm an toàn dưới miền `0 ≤ low ≤ high ≤ 10^18` đã nêu. Nó không phải bảo đảm cho mọi cặp đầu mút có dấu tùy ý: nếu hai biên có thể trải gần toàn miền số nguyên có dấu, chính `high - low` có thể vượt kiểu và cần một cách tính khác phù hợp.

## 12. Tính thời gian và bộ nhớ đúng theo hàm kiểm tra

Đặt `U = fastest × K`, là cận trên đang dùng. Số lần chia đôi miền có cỡ `O(log(U + 1))`. Mỗi lần kiểm tra duyệt tối đa `n` máy, mỗi bước có một số phép toán nguyên cố định.

Tổng thời gian:

```text
O(n + n log(U + 1))
```

Thường viết `O(n log(U + 1))` trong miền không tầm thường. Bộ nhớ lưu thời gian máy là `O(n)`, bộ nhớ phụ cho vòng tìm kiếm là `O(1)`.

Với `U ≤ 10^18`, số lần kiểm tra nằm ở quy mô khoảng 60, nhưng số bước cụ thể tùy cách chia và kích thước miền. Đây là số lần kiểm tra, không phải toàn bộ số phép toán: mỗi lần còn có thể duyệt đến 200000 máy.

Dừng sớm trong `enough` có thể giảm thời gian thực, nhưng không được dùng giả định “luôn chỉ đọc vài máy” làm cận trường hợp xấu. Một thời gian chưa đủ có thể buộc xem toàn bộ máy.

Nếu một bài khác dùng hàm kiểm tra `O(n log n)`, tổng sẽ có thêm yếu tố đó. Có tiền xử lý chỉ cần làm một lần thì đặt nó ngoài vòng, miễn dữ liệu được chuẩn bị không phụ thuộc ứng viên đang thử theo cách bạn đã bỏ qua.

## 13. Chọn đúng hướng: nhỏ nhất khả thi hay lớn nhất khả thi

Một số bài có điều kiện dạng đúng rồi sai:

```text
true true ... true false false ... false
```

Ví dụ, thử một độ dài cắt: có cắt đủ ít nhất `K` đoạn có độ dài ấy không? Trong một mô hình phù hợp, tăng độ dài có thể làm số đoạn tạo được không tăng. Khi đó cần tìm giá trị khả thi lớn nhất.

Có hai hướng tổ chức:

- Tìm điểm sai đầu tiên rồi chuyển về điểm đúng cuối, với mốc và trường hợp không có được định nghĩa rõ.
- Dùng vòng trực tiếp giữ ứng viên lớn nhất trong đoạn, chọn trung điểm phù hợp để tránh không tiến triển.

Không chỉ đảo nhánh `if` của khuôn nhỏ nhất mà giữ mọi công thức còn lại. Nếu dùng trung điểm thấp và cập nhật `low = mid` ở nhánh đúng, khi miền chỉ còn hai giá trị có thể giữ nguyên `low` mãi.

Điều cần làm trước mã là viết một hàng giá trị predicate theo thứ tự miền, khoanh điểm cần trả và xác định cập nhật nào chắc chắn loại ít nhất một giá trị mà không loại mất đáp án.

### Tối đa hóa không tự quyết định hướng đơn điệu

Tên “tối đa hóa” chưa đủ cho biết `P(x)` đúng rồi sai hay sai rồi đúng. Cách đặt câu hỏi quyết định mới tạo hướng. Phải chứng minh từ định nghĩa của `P`, không học thuộc hướng theo tên mục tiêu.

## 14. Một số điều kiện không đơn điệu dù có vẻ dễ nhị phân

### 14.1. Kiểm tra bằng đúng thay vì đạt ngưỡng

Trong bài máy, `produced(t) == K` có thể đúng rồi sai khi sản lượng vượt `K`, hoặc không bao giờ đúng vì các máy hoàn tất cùng thời điểm. Nó không phải một đoạn cuối đúng như `produced(t) >= K`.

### 14.2. Phần tử chưa được sắp

Dãy `[1, 8, 3, 9]` với điều kiện `a[i] ≥ 5` cho sai, đúng, sai, đúng. Một nhánh loại nửa dãy dựa vào giá trị trung điểm không có đủ căn cứ.

### 14.3. Tính khả thi có chi phí hoặc phần thưởng gián đoạn

Một ứng viên lớn hơn có thể vừa nới một điều kiện, vừa siết một điều kiện khác. Khi đó, chưa thể suy toàn bộ tính khả thi theo một chiều. Cần mô hình hóa và chứng minh, không chỉ thử vài điểm thấy hợp lý.

### 14.4. Hàm kiểm tra là một heuristic

Nếu `check(x)` chỉ thử một phương án mà có thể bỏ sót phương án khả thi khác, giá trị false chưa chứng minh `x` thật sự không khả thi. Nhị phân có thể loại cả miền chứa đáp án dù bài toán thật có tính đơn điệu.

Tìm kiếm nhị phân cần một hàm quyết định đúng theo yêu cầu, không chỉ một công cụ thường tìm được nghiệm.

## 15. Các lỗi biên và số học cần tự kiểm tra

| Lỗi | Biểu hiện có thể có | Cách kiểm tra |
| --- | --- | --- |
| `left = mid` trong khuôn nửa mở đang cần bỏ mid | Vòng không dừng ở miền một phần tử | Ca nhỏ và đại lượng độ dài |
| Loại `mid` ở nhánh nó vẫn có thể là đáp án | Lệch một đơn vị | Ca điểm chuyển đúng tại mid |
| Dùng `a[n]` để kiểm tra kết quả | Truy cập ngoài phần tử | Kiểm tra chỉ số khác n trước |
| Cận trên chưa chắc khả thi | Trả một giá trị không đạt | Chứng minh hoặc kiểm tra cận trước tìm |
| Cộng sản lượng vượt kiểu | Predicate sai ở thời gian lớn | Dừng khi đủ và tránh cộng tràn |
| Nhân hai kiểu hẹp để tạo cận | Cận bị sai trước khi gán rộng | Kiểu toán hạng và cận tích |
| Trộn đoạn đóng, nửa mở và hai mốc | Sai cập nhật hoặc trả nhầm biên | Ghi bất biến trước mã |
| Bỏ trường hợp toàn đúng, toàn sai | Không có kết quả hợp lệ hoặc đọc sai | Sentinel hoặc nhánh vô nghiệm rõ |

Một thông báo TLE có thể do vòng không thu hẹp chứ không phải logarithm còn quá chậm. Một WA có thể do predicate sai hoặc tràn chứ không phải công thức trung điểm. Phản hồi giúp chọn hướng điều tra, chưa tự chỉ ra nguyên nhân.
## 16. Kiểm thử quanh điểm chuyển

### 16.1. Miền chỉ số

Với lower bound, nên có:

```text
Dãy rỗng.
Một phần tử nhỏ hơn x.
Một phần tử bằng x.
Một phần tử lớn hơn x.
Mọi phần tử nhỏ hơn x.
Mọi phần tử không nhỏ hơn x.
Nhiều phần tử bằng x ở đầu, giữa hoặc cuối.
```

Sau khi hàm trả `p`, trên dữ liệu nhỏ có thể xác nhận trực tiếp:

```text
0 ≤ p ≤ n.
Mọi i < p có a[i] < x.
Mọi i ≥ p trong dãy có a[i] ≥ x.
```

Đây là kiểm tra theo hậu điều kiện, không phụ thuộc vào việc một vị trí cụ thể tình cờ giống một kết quả mẫu. Có thể so thêm với một vòng quét từ đầu để tìm phần tử đầu phù hợp.

### 16.2. Miền đáp án

Sau khi bài máy trả thời gian `answer`, kiểm tra:

```text
enough(answer) là true.
Nếu answer > 0, enough(answer − 1) là false.
```

Với đơn điệu đã chứng minh, hai điều kiện xác nhận đúng điểm khả thi đầu tiên. Tuy nhiên, nếu dùng chính predicate bị lỗi ở cả tìm kiếm lẫn kiểm tra, chúng có thể cùng sai. Trên ca nhỏ, tính số sản phẩm độc lập hoặc duyệt từng thời gian để đối chiếu.

Các ca tính tay:

| Máy | Mục tiêu K | Đáp án | Lý do |
| --- | --- | --- | --- |
| `[5]` | 3 | 15 | Một máy hoàn tất ở 5, 10, 15 |
| `[2, 2]` | 3 | 4 | Thời gian 2 có 2 sản phẩm; thời gian 4 có 4 |
| `[3, 2, 5]` | 7 | 8 | Thời gian 7 có 6; thời gian 8 có 7 |
| `[1, 1000000000]` | 1 | 1 | Một máy rất nhanh đủ cho mục tiêu nhỏ |
| `[1000000000]` | 1000000000 | 1000000000000000000 | Đáp án và cận vượt 32 bit |

Ca `[2, 2]`, `K = 3` đặc biệt hữu ích: số sản phẩm nhảy từ 2 lên 4, không có thời gian nào cho đúng 3. Hàm kiểm tra phải hỏi ít nhất 3, không hỏi bằng 3.

Nếu bộ sinh tạo miền máy hoặc mục tiêu khác đặc tả, chẳng hạn thời gian máy bằng `0`, phép chia có thể không xác định. Đó là lỗi dữ liệu kiểm thử hoặc thay đổi bài toán, không phải một ca hợp lệ để bác bỏ mã trong miền đã cho.

## 17. Đối chiếu với lời giải chậm trên miền nhỏ

Với bài máy, nếu thời gian và mục tiêu nhỏ, có thể tăng thời gian từ `0` lên cho tới khi tổng sản phẩm đủ. Đây là cách tham chiếu đơn giản:

```python
def slow_time(machine, target):
    assert machine and target >= 1
    assert all(duration >= 1 for duration in machine)

    time = 0
    while True:
        produced = 0
        for duration in machine:
            produced += time // duration
        if produced >= target:
            return time
        time += 1
```

Hàm chỉ dùng cho miền nhỏ có cận trên đủ thấp. Không đưa mục tiêu `10^9`, thời gian máy `10^9` vào rồi kỳ vọng cách tăng từng đơn vị hoàn tất kịp.

Sinh nhiều bộ nhỏ, dùng cùng dữ liệu cho hai bản, dừng khi khác nhau và lưu ca đầu tiên. Khi rút gọn, giữ mọi thời gian máy dương và mục tiêu ít nhất 1.

Có thể kiểm tra thêm tính đơn điệu của predicate cài đặt trên một khoảng nhỏ. Nếu phát hiện `enough(t)` đúng nhưng `enough(t + 1)` sai, mã đang không phản ánh công thức đã chứng minh hoặc có lỗi số học. Nếu không phát hiện, đó vẫn chỉ là kiểm tra hữu hạn; chứng minh từ floor và mẫu dương mới cho bảo đảm toàn miền toán học.

Với lower bound, bản chậm quét dãy cần tạo hoặc nhận cùng dãy đã sắp. Không để một bản tự sắp còn bản khác đọc dãy chưa sắp rồi quy sai khác cho vòng nhị phân.

## 18. Biến thể số thực cần một phân tích khác

Miền chỉ số và thời gian của các ví dụ đều là số nguyên. Tính rời rạc giúp mỗi bước loại ít nhất một giá trị và dừng khi hai biên bằng nhau.

Nếu chuyển sang miền số thực, không thể mặc định cùng điều kiện `low < high` sẽ tiến triển mãi theo mong muốn. Đến một độ chính xác nào đó, trung điểm tính được có thể trùng một biên do giới hạn biểu diễn.

Khi bài cho sai số, cần phân tích:

- Khoảng ban đầu và độ chính xác đầu ra.
- Sai số do số lượt chia hữu hạn.
- Độ tin cậy của hàm kiểm tra gần biên.
- Sai số phép toán và định dạng khi in.
- Biên nào phải được trả để giữ một điều kiện khả thi nếu có.

Một số lượt cố định có thể được chọn từ cận độ dài khoảng, nhưng không có một hằng số dùng được như bảo đảm cho mọi quy mô bài. Không dùng số thực để giải một bài đáp án nguyên lớn chỉ nhằm tránh phân tích kiểu số, vì có thể mất chính xác các đơn vị nguyên quan trọng.

Bài học này giữ hai ví dụ nguyên để tập trung vào điểm chuyển và bất biến. Khi mở rộng sang số thực, hãy xây lại điều kiện dừng theo tiêu chí của bài.

## 19. Quy trình thiết kế trước khi viết vòng lặp

Một ghi chú ngắn có thể gồm:

```text
Miền: chỉ số hay giá trị đáp án; số nguyên hay số thực?
Predicate: câu hỏi chính xác cho một ứng viên là gì?
Tính đúng predicate: vì sao true/false tương đương khả thi?
Đơn điệu: sai→đúng hay đúng→sai; chứng minh từ giả thiết nào?
Kết quả: điểm đúng đầu, đúng cuối hay một vị trí bất kỳ?
Cận: mọi đáp án hợp lệ nằm ở đâu; có bảo đảm nghiệm không?
Quy ước: đoạn đóng, nửa mở hay hai mốc?
Duy trì: mỗi nhánh giữ bất biến và loại ít nhất một ứng viên thế nào?
Tài nguyên: số lượt nhân chi phí check, cộng tiền xử lý và bộ nhớ.
Số học: cận, trung điểm, tổng và tích có nằm trong kiểu không?
```

Nếu không chứng minh được đơn điệu, tạm dừng việc chọn khuôn và xem lại mô hình. Nếu predicate chỉ là một thử nghiệm chưa đầy đủ, hoàn thiện nó trước. Nếu cận chưa có căn cứ, xác định cách bảo đảm chứa nghiệm hoặc phát hiện vô nghiệm.

Viết lời giải thích gắn với từng cập nhật thường hiệu quả hơn thuộc nhiều đoạn mã tương tự. Khi biết vì sao `mid` bị loại hoặc được giữ, bạn có thể kiểm tra dấu bằng và cách trả biên trong từng bài mới.

## 20. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Miền chỉ số.** Với `[1, 3, 3, 3, 8]`, hãy tìm lower bound và upper bound của `3`, `4`, `10`. Từ hai biên, tính số lần xuất hiện từng giá trị.

**Bài 2 — Bất biến.** Trong lower bound nửa mở, vì sao nhánh `a[mid] < x` được đặt `left = mid + 1`? Nếu viết `left = mid`, trường hợp nào khiến vòng không thu hẹp?

**Bài 3 — Không tìm thấy.** Hàm trả `n`. Có thể đọc `a[n]` để kiểm tra bằng `x` không? Điều kiện bảo vệ đúng phải đặt ở đâu?

**Bài 4 — Đơn điệu.** Với bài máy, chứng minh tổng số sản phẩm không giảm khi thời gian tăng. Vì sao điều kiện “bằng đúng K” không thể thay cho “ít nhất K”?

**Bài 5 — Cận.** Một máy nhanh nhất cần `fastest` cho một sản phẩm. Vì sao `fastest × K` là thời gian khả thi trong mô hình máy độc lập? Kiểu số nào cần được xét trước phép nhân?

**Bài 6 — Chống tràn.** Mỗi thương `t / a[i]` vừa 64 bit, nhưng tổng qua nhiều máy có thể vượt. Vì sao kiểm tra `amount >= target - produced` trước khi cộng giữ đúng predicate? `min(target, produced + amount)` có tự an toàn không?

**Bài 7 — Quy ước.** Vòng miền đáp án dùng `low = mid + 1` khi check sai. Sau cập nhật, `low` có luôn là một giá trị sai không? Hãy nêu bất biến thực mà vòng đang giữ.

**Bài 8 — Tính tay.** Có hai máy cùng thời gian `2`, cần ít nhất `3` sản phẩm. Đáp án là bao nhiêu? Có thời điểm nào tổng sản phẩm đúng bằng `3` không?

**Bài 9 — Chi phí.** Miền đáp án có khoảng `U`, mỗi check cần `O(n log n)`. Tổng có thể viết chỉ `O(log U)` không? Nếu dữ liệu được sắp giống nhau ở mọi check, điều gì nên được cân nhắc?

**Bài 10 — Điều kiện không đủ.** Hàm check tham lam có thể trả false dù tồn tại phương án. Bài toán thật vẫn đơn điệu. Nhị phân bọc ngoài có sửa được tính thiếu đầy đủ của check không?

### Gợi ý tự đối chiếu

1. Với `3`: lower 1, upper 4, có 3 lần. Với `4`: hai biên 4, không xuất hiện. Với `10`: hai biên 5, không xuất hiện.
2. Mọi vị trí tới `mid` đều nhỏ hơn `x`, nên loại được cả `mid`. Khi `left = 0`, `right = 1`, `mid = 0`, cập nhật `left = mid` không thay đổi trạng thái.
3. Không. Kiểm tra `position < n` trước khi giải tham chiếu hoặc truy cập, sau đó mới so giá trị. Với dãy rỗng cũng cần giữ cùng bảo vệ.
4. Mỗi `floor(t/a[i])` không giảm vì mẫu dương; tổng cũng không giảm. Điều kiện bằng đúng có thể chuyển từ đúng sang sai hoặc không đạt giá trị K khi tổng nhảy qua nó.
5. Chỉ máy nhanh nhất đã tạo đủ K ở thời gian đó; các máy khác không làm giảm lượng sản phẩm. Cần kiểu toán hạng đủ rộng cho tích theo cận, không chỉ biến nhận rộng.
6. Nếu lượng mới bù đủ phần còn thiếu, đã đủ sản phẩm và không cần tổng chính xác lớn hơn. Nếu chưa đủ, biến cộng dồn vẫn nhỏ hơn target. `min` không cứu một phép cộng đã tràn trước khi được so.
7. Không nhất thiết. Bất biến là đáp án tối ưu nằm trong đoạn đóng `[low, high]` và high khả thi. Đừng gán cho low một ý nghĩa mà cập nhật không giữ.
8. Đáp án `4`; tổng tạo được là 2 ở thời gian 2 và 4 ở thời gian 4, không có tổng đúng 3. Điều kiện ít nhất vẫn có điểm chuyển.
9. Không; cận thường có dạng `O(n log n log(U + 1))` cùng chi phí khác. Nếu sắp chỉ phụ thuộc dữ liệu cố định, có thể tiền xử lý một lần ngoài vòng rồi kiểm tra trên cấu trúc đã có, sau khi xác nhận tính đúng.
10. Không. Một false sai có thể loại miền chứa đáp án thật. Cần một hàm quyết định đúng hoặc một lập luận khác, không chỉ vòng nhị phân đúng hình thức.

Tìm kiếm nhị phân hiệu quả khi bạn chứng minh được điểm chuyển và giữ nhất quán ý nghĩa hai biên. Trên dãy, thứ tự dữ liệu cung cấp tính đơn điệu; trên miền đáp án, bạn phải xây dựng và chứng minh hàm khả thi. Hãy nối mỗi lần loại miền với một lý do đúng, kiểm tra số học và tính đủ chi phí của hàm kiểm tra để có một lời giải hoàn chỉnh.