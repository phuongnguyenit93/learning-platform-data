# Đếm phương án, tìm tối ưu và kiểm tra khả năng đạt trạng thái

Một bài toán có thể dùng cùng tập trạng thái và cùng những phép chuyển, nhưng hỏi ba câu khác nhau: có phương án hợp lệ không, có bao nhiêu phương án và phương án tốt nhất có giá trị bao nhiêu. Ba câu hỏi đó cần những giá trị khởi tạo và phép tổng hợp khác nhau.

Nếu chỉ đổi tên mảng `dp`, ta dễ dùng phép OR cho bài đếm, lấy một phương án tối ưu rồi làm mất những phương án còn lại, hoặc dùng số cách sau modulo để kết luận sai về tính khả thi. Cách làm chắc chắn hơn là xác định đối tượng cần mô tả tại mỗi trạng thái và ý nghĩa của việc gộp các nguồn chuyển.

Bài học dùng một bài toán bước đi để xây dựng cả ba loại DP, sau đó phân tích thứ tự vòng lặp, đếm không trùng, số cách tối ưu và cách thiết kế kiểm thử.

## 1. Ba mục tiêu trên cùng một trạng thái

Giả sử trạng thái `s` có nghĩa là đã đạt tổng độ dài đúng bằng `s`.

| Mục tiêu | Giá trị cần lưu tại `s` | Gộp nhiều nguồn bằng gì? |
|---|---|---|
| Khả năng đạt | Có ít nhất một chuỗi bước hợp lệ hay không | OR |
| Đếm phương án | Số chuỗi bước hợp lệ | Cộng số cách, nếu các nhóm không trùng |
| Tối thiểu hóa | Số bước nhỏ nhất của một chuỗi hợp lệ | Lấy nhỏ nhất sau khi cộng chi phí chuyển |
| Tối đa hóa | Điểm lớn nhất của một chuỗi hợp lệ | Lấy lớn nhất sau khi cộng phần thưởng chuyển |

Khóa trạng thái có thể giống nhau, nhưng nội dung của mỗi ô khác nhau. Một mảng Boolean không giữ số phương án; một giá trị tối ưu không tự giữ những phương án kém hơn; một số đếm không tự cho biết chi phí nhỏ nhất.

Để chuyển đổi đúng giữa các mục tiêu, phải xem lại cả khởi tạo, trạng thái không khả thi, công thức, điều kiện lấy đáp án và cách xử lý hòa.

## 2. Bài toán mẫu: các chuỗi bước có tổng đúng bằng đích

### Đề bài

Có `k` độ dài bước phân biệt, đều là số nguyên dương. Mỗi độ dài có thể được dùng nhiều lần. Một phương án là một **chuỗi có thứ tự** các độ dài bước, có tổng đúng bằng `T`.

Hai chuỗi khác nhau về thứ tự được coi là hai phương án khác nhau. Ví dụ, `[1, 3]` và `[3, 1]` là hai phương án.

Hãy trả lời ba câu hỏi:

1. Có phương án đạt đúng `T` hay không?
2. Có bao nhiêu phương án, lấy modulo `1000000007`?
3. Số bước nhỏ nhất để đạt đúng `T` là bao nhiêu? Nếu không thể đạt, trả `-1`.

Chuỗi rỗng được phép và có tổng bằng `0`, số bước bằng `0`. Có đúng một chuỗi rỗng.

Ràng buộc:

```text
0 ≤ k ≤ 30
0 ≤ T ≤ 200000
1 ≤ step[i] ≤ 10^9
Các độ dài step[i] đôi một khác nhau.
```

Đầu vào:

```text
k T
step[0] step[1] ... step[k - 1]
```

Khi `k = 0`, không có số độ dài nào cần đọc sau dòng đầu.

Đầu ra gồm ba dòng:

```text
YES hoặc NO
Số phương án modulo 1000000007
Số bước nhỏ nhất hoặc -1
```

Ví dụ:

```text
Input
3 6
1 3 4

Output
YES
9
2
```

Có chín chuỗi đạt tổng `6`:

- Một chuỗi gồm sáu bước `1`.
- Bốn chuỗi có một bước `3` và ba bước `1`, tương ứng bốn vị trí đặt bước `3`.
- Một chuỗi `[3, 3]`.
- Ba chuỗi có một bước `4` và hai bước `1`.

Chuỗi `[3, 3]` chỉ có hai bước nên số bước nhỏ nhất là `2`.

### Vì sao yêu cầu độ dài bước dương?

Khi bỏ bước cuối có độ dài `w`, trạng thái trước là `s - w`, luôn nhỏ hơn `s`. Vì vậy có thể tính các trạng thái theo tổng tăng dần.

Tính dương cũng bảo đảm mỗi chuỗi có tổng `T` dùng không quá `T` bước. Không có việc thêm tùy ý bước dài `0` để tạo vô hạn chuỗi khác nhau nhưng vẫn giữ cùng tổng.

Nếu cho bước âm, một chuỗi có thể vượt đích rồi quay lại. Miền `0..T` và thứ tự tăng dần không còn đủ cơ sở; phải phân tích lại bài toán thay vì giữ nguyên công thức và mở rộng dấu của dữ liệu.

## 3. Tách theo bước cuối

Mọi chuỗi không rỗng có tổng `s` kết thúc bằng một độ dài `w` trong danh sách, với `w ≤ s`. Bỏ bước đó, phần còn lại là một chuỗi có tổng `s - w`.

Ngược lại, từ một chuỗi có tổng `s - w`, nối bước `w` vào cuối sẽ tạo một chuỗi có tổng `s`.

Như vậy, nguồn chuyển của cả ba mục tiêu là:

```text
s - w → s với mọi độ dài w được phép và w ≤ s.
```

Điểm khác nhau nằm ở thông tin được giữ và cách gộp các nguồn.

Đối với bài đếm, việc tách theo bước cuối có thêm một tính chất cần thiết: các nhóm tương ứng những độ dài cuối khác nhau không giao nhau. Một chuỗi cụ thể không thể có hai độ dài cuối khác nhau. Trong từng nhóm, thao tác bỏ hoặc thêm bước cuối tạo một tương ứng một-một với các chuỗi của trạng thái nguồn.

Điều này vừa chứng minh không bỏ sót, vừa chứng minh không đếm trùng.

## 4. DP kiểm tra khả năng đạt

Đặt:

```text
reachable[s] = true nếu có ít nhất một chuỗi hợp lệ có tổng đúng bằng s.
```

Khởi tạo:

```text
reachable[0] = true
reachable[s] = false với s > 0
```

Chuyển:

```text
reachable[s] = OR của reachable[s - w]
               với mọi w được phép, w ≤ s.
```

Chỉ cần một nguồn đạt được là đủ để bật trạng thái đích. Có thể dừng xét các nguồn còn lại nếu chỉ giải riêng bài khả thi. Nếu đang đồng thời đếm hoặc tìm tối ưu, vẫn cần xét đủ nguồn cho những mục tiêu đó.

Ví dụ với các độ dài `2`, `4`:

```text
Tổng 0: đạt được bằng chuỗi rỗng.
Tổng 1: không đạt được.
Tổng 2: đạt được từ 0 bằng bước 2.
Tổng 3: không có nguồn đạt được.
Tổng 4: đạt được từ 2 bằng bước 2 hoặc từ 0 bằng bước 4.
```

Mặc dù tổng `4` có nhiều cách, ô Boolean chỉ lưu `true`. Đó là đủ cho câu hỏi tồn tại.

## 5. DP đếm số phương án

Đặt:

```text
ways[s] = số chuỗi có thứ tự đạt tổng đúng bằng s.
```

Khởi tạo:

```text
ways[0] = 1
ways[s] = 0 với s > 0
```

Giá trị `1` tại tổng `0` biểu diễn chuỗi rỗng. Nó là nguồn tạo ra chuỗi một bước. Nếu đặt `ways[0] = 0`, mọi phép cộng sau đó có thể tiếp tục cho `0` và không tạo được phương án đầu tiên.

Chuyển:

```text
ways[s] = tổng ways[s - w]
          với mọi w được phép, w ≤ s.
```

Vì mỗi nhóm được phân biệt bởi bước cuối, phép cộng không đếm lại cùng một chuỗi.

### Theo dõi bộ độ dài `1, 3, 4`

| Tổng `s` | Số chuỗi chính xác |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 4 |
| 5 | 6 |
| 6 | 9 |

Chẳng hạn:

```text
ways[6] = ways[5] + ways[3] + ways[2]
        = 6 + 2 + 1
        = 9.
```

Ba nhóm lần lượt có bước cuối là `1`, `3`, `4`.

### Modulo thay đổi thông tin được giữ

Số chuỗi có thể tăng rất nhanh, vượt khả năng biểu diễn của số nguyên cố định. Vì đề yêu cầu modulo `M = 1000000007`, ta có thể lấy modulo sau từng phép cộng:

```text
ways[s] = (ways[s] + ways[s - w]) modulo M.
```

Kết quả được giữ là phần dư, không phải số phương án đầy đủ. Một số dương có thể có phần dư bằng `0`.

Ví dụ riêng để thấy nguyên tắc: với các bước `1`, `2` và đích `2`, có hai chuỗi `[1, 1]`, `[2]`. Nếu lấy modulo `2`, số cách được lưu là `0`, nhưng đích vẫn đạt được.

Do đó:

```text
Không có phương án        ⇒ số cách modulo M bằng 0.
Số cách modulo M bằng 0   ⇏ không có phương án.
```

Không dùng `ways[T] != 0` để trả lời câu hỏi khả thi khi `ways` đã lấy modulo.

## 6. DP tìm số bước nhỏ nhất

Đặt:

```text
minimum[s] = số bước nhỏ nhất của một chuỗi có tổng đúng bằng s.
```

Khởi tạo:

```text
minimum[0] = 0
minimum[s] = INF với s > 0
```

`INF` biểu diễn không khả thi. Nó phải lớn hơn mọi đáp án hữu hạn có thể xuất hiện.

Chuyển:

```text
minimum[s] = min(minimum[s - w] + 1)
             trên các w ≤ s có nguồn s - w khả thi.
```

Thêm bước cuối làm số bước tăng đúng `1`. Khác với bài đếm, những tiền tố có số bước nhiều hơn giá trị tốt nhất ở cùng tổng không thể cải thiện mục tiêu tối thiểu số bước về sau.

Với các độ dài `1`, `3`, `4`:

| Tổng `s` | Số bước nhỏ nhất |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 1 |
| 4 | 1 |
| 5 | 2 |
| 6 | 2 |

Tại tổng `6`:

```text
minimum[6] = min(minimum[5] + 1,
                 minimum[3] + 1,
                 minimum[2] + 1)
           = min(3, 2, 3)
           = 2.
```

### Không khởi tạo trạng thái không đến được bằng 0

Nếu mọi ô `minimum` đều bằng `0`, trạng thái không đến được có thể bị hiểu là đạt được không mất bước. Ví dụ chỉ có bước `2`, tổng `3` không đạt được, nhưng nguồn tổng `1` giả tạo bằng `0` có thể tạo đáp án sai.

Cũng không lấy modulo các giá trị tối ưu trước khi so sánh. Phép modulo không bảo toàn thứ tự: hai chi phí thật `8` và `6`, khi lấy modulo `7`, trở thành `1` và `6`. So sánh các phần dư sẽ ưu tiên sai chi phí `8`.

## 7. Chương trình C++17 tính cả ba câu trả lời

Vì mọi độ dài đều dương, một bước dài hơn đích không thể xuất hiện trong chuỗi đạt đúng đích. Chương trình vẫn đọc đầy đủ danh sách nhưng chỉ giữ những bước không vượt `target`.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int k, target;
    std::cin >> k >> target;

    std::vector<int> steps;
    for (int i = 0; i < k; ++i) {
        long long length;
        std::cin >> length;
        if (length <= target) {
            steps.push_back(static_cast<int>(length));
        }
    }

    const long long MOD = 1000000007LL;
    const int INF = target + 1;

    std::vector<char> reachable(target + 1, false);
    std::vector<long long> ways(target + 1, 0);
    std::vector<int> minimum(target + 1, INF);

    reachable[0] = true;
    ways[0] = 1;
    minimum[0] = 0;

    for (int sum = 1; sum <= target; ++sum) {
        for (int length : steps) {
            if (length > sum) {
                continue;
            }

            int previous = sum - length;

            if (reachable[previous]) {
                reachable[sum] = true;
            }

            ways[sum] += ways[previous];
            if (ways[sum] >= MOD) {
                ways[sum] -= MOD;
            }

            if (minimum[previous] != INF) {
                minimum[sum] = std::min(minimum[sum],
                                        minimum[previous] + 1);
            }
        }
    }

    std::cout << (reachable[target] ? "YES" : "NO") << '\n';
    std::cout << ways[target] << '\n';
    std::cout << (minimum[target] == INF ? -1 : minimum[target]) << '\n';
    return 0;
}
```

### Những chi tiết gắn với ràng buộc

- Độ dài đọc vào là số dương theo đề. Điều kiện lọc và ép kiểu trong mã dựa trên tiền điều kiện đó.
- `INF = target + 1` đủ lớn vì một chuỗi đạt đích có tối đa `target` bước khi mỗi bước dài ít nhất `1`.
- Mỗi giá trị `ways` luôn nhỏ hơn `MOD`. Sau khi cộng thêm một giá trị nhỏ hơn `MOD`, tổng nhỏ hơn `2 × MOD`, nên trừ một lần là đủ.
- Trường hợp `target = 0` không chạy vòng lặp tổng, trả `YES`, `1`, `0` theo ý nghĩa chuỗi rỗng.
- Nếu danh sách bước rỗng và đích dương, không trạng thái dương nào được cập nhật, trả `NO`, `0`, `-1`.

Chương trình lưu ba mảng để đặt ba mục tiêu cạnh nhau. Khi đề chỉ hỏi một câu, có thể chỉ giữ mảng cần thiết. Nếu đã có mảng số bước nhỏ nhất với dấu hiệu không khả thi đúng, có thể trả lời tính khả thi từ việc giá trị đó hữu hạn; không cần một mảng Boolean riêng chỉ để hỏi tồn tại.

### Độ phức tạp

Có `T + 1` trạng thái và mỗi tổng dương xét không quá `k` độ dài. Thời gian gồm đọc dữ liệu, khởi tạo mảng và chuyển trạng thái là `O(k + T(k + 1))`; với `k ≥ 1`, thường viết gọn là `O(kT + k)`.

Bộ nhớ phụ là `O(T + k)`. Bộ nhớ cho số đếm vẫn theo số trạng thái vì mỗi ô lưu một phần dư kích thước cố định, không lưu toàn bộ số nguyên đếm chính xác.

## 8. Chứng minh thống nhất cho ba mảng

Ta dùng quy nạp theo tổng `s`.

**Cơ sở `s = 0`.** Vì mọi bước dương, chỉ có chuỗi rỗng đạt tổng `0`. Nó tồn tại, có một cách và dùng không bước. Ba giá trị khởi tạo lần lượt là `true`, `1`, `0`, đều đúng.

**Bước quy nạp.** Giả sử các trạng thái có tổng nhỏ hơn `s` đều được tính đúng. Mọi chuỗi có tổng `s > 0` có bước cuối `w` với `w ≤ s`, và phần trước có tổng `s - w < s`.

- Với tính khả thi, có chuỗi đến `s` khi và chỉ khi tồn tại ít nhất một nguồn `s - w` đạt được. Phép OR đúng với điều kiện đó.
- Với số cách, các chuỗi được chia thành các nhóm không trùng theo bước cuối. Mỗi nhóm có số phần tử bằng số chuỗi tại nguồn tương ứng. Phép cộng cho đúng số cách; lấy modulo sau mỗi lần cộng giữ đúng phần dư.
- Với số bước nhỏ nhất, trong nhóm có bước cuối `w`, giá trị tốt nhất bằng số bước nhỏ nhất tại nguồn cộng `1`. Lấy nhỏ nhất trên các nhóm cho giá trị tối ưu toàn bộ.

Tất cả nguồn đều nhỏ hơn `s`, nên đã đúng trước khi xử lý `s`. Bất biến được giữ cho đến đích.

Lập luận này không nói rằng có thể tùy ý thay phép cộng bằng `min` ở mọi bài DP. Nó dựa vào việc trạng thái và cách phân chia phương án vẫn đúng cho từng mục tiêu của bài đang xét.

## 9. Đối tượng đếm quyết định thứ tự vòng lặp

Cùng các độ dài `1`, `3`, cùng đích `4`, nhưng có ít nhất ba cách hiểu khác nhau.

### Chuỗi có thứ tự, mỗi loại dùng nhiều lần

Các phương án là:

```text
[1, 1, 1, 1]
[1, 3]
[3, 1]
```

Có `3` cách. Ta tách theo bước cuối, duyệt tổng ở vòng ngoài:

```cpp
ways[0] = 1;
for (int sum = 1; sum <= target; ++sum) {
    for (int length : steps) {
        if (length <= sum) {
            ways[sum] = (ways[sum] + ways[sum - length]) % MOD;
        }
    }
}
```

### Tổ hợp số lượng, không phân biệt thứ tự, mỗi loại dùng nhiều lần

Hai cách `[1, 3]` và `[3, 1]` được coi là cùng một phương án. Khi đó chỉ có:

```text
Bốn bước dài 1.
Một bước dài 1 và một bước dài 3.
```

Có `2` cách. Có thể xử lý từng loại độ dài ở vòng ngoài và duyệt tổng tăng dần:

```cpp
ways[0] = 1;
for (int length : steps) {
    for (int sum = length; sum <= target; ++sum) {
        ways[sum] = (ways[sum] + ways[sum - length]) % MOD;
    }
}
```

Sau khi xử lý một số loại, `ways[sum]` đếm cách tạo tổng bằng chính những loại đó. Khi thêm loại mới, các tổ hợp được tạo theo một thứ tự loại cố định, không đếm lại mọi hoán vị của cùng số lượng.

### Mỗi phần tử đầu vào chỉ được dùng một lần

Nếu dữ liệu là hai phần tử riêng có trọng lượng `1` và `3`, chỉ có một tập con đạt `4`: chọn cả hai. Không có bốn bản sao của phần tử `1`.

Khi xử lý từng phần tử, cập nhật tổng giảm dần để nguồn vẫn thuộc lớp trước:

```cpp
ways[0] = 1;
for (int weight : items) {
    for (int sum = target; sum >= weight; --sum) {
        ways[sum] = (ways[sum] + ways[sum - weight]) % MOD;
    }
}
```

Đổi thứ tự vòng lặp trong những mẫu này là đổi cách xây dựng và phân loại phương án. Không xem đó chỉ là một tối ưu tốc độ.

Một lỗi đếm có thể bị che khuất nếu chỉ kiểm tra thêm tính khả thi hoặc số phần tử nhỏ nhất: với một số mô hình dùng nhiều lần, việc coi các hoán vị là một hay nhiều cách không đổi sự tồn tại và có thể không đổi số bước tối thiểu, nhưng làm sai số đếm.

## 10. Đếm không trùng bắt đầu từ việc định nghĩa “khác nhau”

Trước khi viết DP đếm, cần làm rõ:

```text
Thứ tự có quan trọng không?
Các phần tử bằng giá trị nhưng khác vị trí có được phân biệt không?
Mỗi loại hay mỗi phần tử được dùng bao nhiêu lần?
Phương án có cần không rỗng không?
Hai chuỗi quyết định có thể mô tả cùng một đối tượng cuối cùng không?
```

Ví dụ có hai phần tử phân biệt `2a`, `2b`, mỗi phần tử dùng tối đa một lần. Nếu đếm tập chỉ số có tổng `2`, có hai cách chọn. Nếu chỉ quan tâm tập giá trị xuất hiện và không phân biệt bản sao, hai lựa chọn ấy có thể được xem là một đối tượng.

Trong bài mẫu, các độ dài được bảo đảm phân biệt. Nếu danh sách vô tình chứa hai giá trị `1` nhưng hai giá trị đó vẫn chỉ là cùng một loại bước, duyệt cả hai như hai lựa chọn riêng sẽ đếm trùng. Ngược lại, nếu đề định nghĩa hai hành động khác nhau có cùng độ dài, việc gộp chúng thành một có thể làm mất số cách hợp lệ.

Một phép cộng đúng thường đi cùng một cách phân hoạch: mỗi phương án có đúng một nhánh đại diện. Tách theo phần tử cuối, đoạn cuối hoặc quyết định chọn/bỏ đều có thể hữu ích, nhưng phải kiểm tra tính bao phủ và không giao nhau của các nhánh theo đúng định nghĩa phương án.

## 11. Đếm số phương án tối ưu

Có bài vừa yêu cầu giá trị tối ưu, vừa yêu cầu có bao nhiêu phương án đạt giá trị đó. Khi ấy cần giữ hai thông tin:

```text
best[s]        = số bước nhỏ nhất để đạt s.
optimalWays[s] = số chuỗi đạt s và dùng đúng best[s] bước.
```

Khởi tạo:

```text
best[0] = 0
optimalWays[0] = 1

best[s] = INF với s > 0
optimalWays[s] = 0 với s > 0
```

Từ nguồn `previous = s - w`, ứng viên có số bước:

```text
candidate = best[previous] + 1.
```

Có ba trường hợp:

| So sánh | Cập nhật |
|---|---|
| `candidate < best[s]` | Có giá trị tốt hơn: thay `best[s]` và thay số cách bằng số cách của nguồn |
| `candidate == best[s]` | Có thêm phương án cùng tối ưu: cộng số cách của nguồn |
| `candidate > best[s]` | Không đóng góp vào số phương án tối ưu |

Mã minh họa, với `steps`, `target`, `MOD` và `INF` có cùng ý nghĩa như bài mẫu:

```cpp
std::vector<int> best(target + 1, INF);
std::vector<long long> optimalWays(target + 1, 0);
best[0] = 0;
optimalWays[0] = 1;

for (int sum = 1; sum <= target; ++sum) {
    for (int length : steps) {
        if (length > sum) {
            continue;
        }

        int previous = sum - length;
        if (best[previous] == INF) {
            continue;
        }

        int candidate = best[previous] + 1;
        if (candidate < best[sum]) {
            best[sum] = candidate;
            optimalWays[sum] = optimalWays[previous];
        } else if (candidate == best[sum]) {
            optimalWays[sum] += optimalWays[previous];
            if (optimalWays[sum] >= MOD) {
                optimalWays[sum] -= MOD;
            }
        }
    }
}
```

Khi xuất hiện giá trị tốt hơn, phải **thay** số cách cũ. Những cách cũ đạt một giá trị kém hơn và không còn là phương án tối ưu.

Với các độ dài `1`, `3`, `4` và đích `6`, tổng số chuỗi là `9`, nhưng chỉ có một chuỗi dùng số bước nhỏ nhất: `[3, 3]`. Với đích `5`, có hai chuỗi tối ưu `[1, 4]`, `[4, 1]`, cùng dùng hai bước.

Số cách tối ưu sau modulo có thể bằng `0` ngay cả khi giá trị tối ưu hữu hạn. Trong mã này, khả năng đạt được xác định bằng `best`, không dựa vào phần dư số cách.

## 12. Nếu chi phí chuyển không còn bằng 1

Giả sử dùng bước loại `w` phải trả `price[w]`. Để tối thiểu hóa tổng giá, công thức trở thành:

```text
minCost[s] = min(minCost[s - w] + price[w]).
```

Số bước ít nhất và tổng giá nhỏ nhất là hai mục tiêu khác nhau. Một chuỗi nhiều bước giá rẻ có thể tốt hơn chuỗi một bước giá đắt.

Nếu mỗi bước còn có phần thưởng và cần tối đa hóa tổng thưởng, dùng phép lấy lớn nhất. Trạng thái không khả thi thường cần một dấu hiệu thấp hơn mọi giá trị hợp lệ, thay vì khởi tạo tất cả bằng `0`. Nếu mọi phương án đến một tổng đều có điểm âm, `0` có thể giả tạo một phương án không tồn tại.

Các độ dài dương vẫn tạo thứ tự tiến theo tổng. Ngay cả khi phần thưởng hoặc chi phí có dấu âm, số bước của một chuỗi đạt đích vẫn bị chặn bởi đích trong mô hình này. Tuy nhiên, nếu đồng thời cho phép chuyển không tăng tổng hoặc cho phép chu trình, các vấn đề hữu hạn, thứ tự tính và giá trị tối ưu cần được phân tích lại.

## 13. Khi nào có thể dùng thông tin này để suy ra thông tin khác?

Với cùng một tập phương án hợp lệ:

- Giá trị tối ưu hữu hạn cho biết tồn tại ít nhất một phương án.
- Số cách **chính xác**, không lấy modulo, lớn hơn `0` cho biết có phương án.
- Giá trị Boolean `true` không cho biết số cách hoặc giá trị tối ưu.
- Số cách modulo khác `0` cho biết có phương án, nhưng bằng `0` chưa kết luận được.
- Một phương án tối ưu được truy vết không cho biết có bao nhiêu phương án tối ưu khác.

Chữ “cùng” ở đây quan trọng. Nếu mảng đếm dùng mô hình mỗi phần tử một lần, còn mảng tối ưu cho phép dùng nhiều lần, không thể so sánh chúng như các cách mô tả cùng bài toán.

### Có thể bỏ qua nguồn có số cách modulo bằng 0 không?

Nếu chỉ tính số cách modulo và phép chuyển là cộng các đóng góp như trong bài mẫu, một nguồn có giá trị `0` đóng góp phần dư `0`; bỏ riêng phép cộng ấy không đổi kết quả modulo.

Nhưng không được vì thế bỏ mọi cập nhật từ nguồn ấy khi đang đồng thời tính khả thi hoặc tối ưu. Nó có thể đại diện cho nhiều phương án thật, chỉ là số lượng chia hết cho `MOD`. Dùng phần dư làm dấu hiệu không đến được sẽ làm mất những cập nhật cần thiết.

## 14. Truy vết một phương án và đếm tất cả phương án

Nếu chỉ cần in một chuỗi có số bước ít nhất, có thể lưu bước cuối khi tìm được ứng viên tốt hơn:

```text
chosenStep[s] = w khi minimum[s - w] + 1 cải thiện minimum[s].
```

Từ `T`, liên tục lấy `chosenStep[current]` rồi trừ độ dài đó cho đến `0`. Vì các bước dương, tổng còn lại giảm sau mỗi lần và quá trình dừng.

Nếu lưu từ đích về đầu, cần đảo chuỗi để trả về thứ tự đi ban đầu. Khi có nhiều lựa chọn cùng tối ưu, chọn tùy ý chỉ đáp ứng yêu cầu in một phương án. Nếu đề đòi chuỗi nhỏ nhất theo thứ tự từ điển hoặc một tiêu chí phụ khác, cần quy tắc chọn và chứng minh tương ứng.

Không truy vết từ trạng thái không khả thi. Giá trị mặc định trong mảng cha không tự tạo thành một bước hợp lệ.

Việc in tất cả phương án khác hoàn toàn với việc tính số lượng. Số phương án có thể rất lớn, nên một DP đếm chạy nhanh không đồng nghĩa có thể liệt kê toàn bộ trong cùng giới hạn.

## 15. Kiểm thử có chủ đích

### Các ca cho chương trình ba câu trả lời

Trong bảng sau, số cách đều nhỏ hơn modulo:

| Danh sách bước | Đích | Khả thi | Số chuỗi | Số bước nhỏ nhất |
|---|---:|---|---:|---:|
| Rỗng | 0 | YES | 1 | 0 |
| Rỗng | 3 | NO | 0 | -1 |
| `[2, 4]` | 3 | NO | 0 | -1 |
| `[2, 4]` | 4 | YES | 2 | 1 |
| `[1, 3]` | 4 | YES | 3 | 2 |
| `[3]` | 6 | YES | 1 | 2 |
| `[1, 3, 4]` | 6 | YES | 9 | 2 |
| `[1, 1000000000]` | 2 | YES | 1 | 2 |
| `[2, 3]` | 0 | YES | 1 | 0 |

Ca `[3]`, đích `6`, có đáp án đạt được vì bài mẫu cho dùng mỗi loại nhiều lần. Nếu đề đổi thành một phần tử `3` dùng tối đa một lần, cùng dữ liệu giá trị sẽ có đáp án khác.

### Đối chiếu bằng vét cạn nhỏ

Với đích nhỏ và các bước dương, có thể đệ quy xây mọi chuỗi:

1. Nếu tổng hiện tại bằng đích, ghi nhận một phương án và số bước.
2. Nếu thêm một bước làm vượt đích, không đi nhánh đó.
3. Với mỗi bước còn hợp lệ, thêm nó vào cuối chuỗi rồi đệ quy.

Từ danh sách phương án nhỏ đó, tính trực tiếp khả thi, số chuỗi, số bước nhỏ nhất và số chuỗi đạt số bước nhỏ nhất. So sánh với các mảng DP.

Giới hạn bộ sinh ở dữ liệu nhỏ vì số chuỗi tăng nhanh. Khi có khác biệt, lưu đầu vào và hạt giống nếu dùng sinh ngẫu nhiên để tái hiện lỗi.

### Những quan hệ có thể kiểm tra

Trong đúng mô hình bước dương của bài mẫu:

```text
reachable[s] tương đương minimum[s] != INF.
Không đạt được s thì ways[s] phải bằng 0.
Với s = 0: reachable đúng, ways bằng 1, minimum bằng 0.
Với s > 0 đạt được: 1 ≤ minimum[s] ≤ s.
```

Không thêm quan hệ “`ways[s] == 0` thì không đạt được” khi đã lấy modulo.

Để kiểm tra riêng logic modulo, có thể dùng một modulo nhỏ trong chương trình thử nghiệm của người học, rồi đối chiếu phần dư từ số đếm chính xác trên dữ liệu nhỏ. Đây là cách làm lộ tình huống số phương án dương nhưng phần dư bằng `0`.

Các đề xuất kiểm thử trong bài là hướng dẫn thực hành; tài liệu không tuyên bố các đoạn mã đã được chạy hoặc chấp nhận trên một hệ thống chấm cụ thể.

## 16. Đọc kết quả hệ thống chấm để khoanh vùng lỗi

| Kết quả hoặc biểu hiện | Những câu hỏi nên kiểm tra |
|---|---|
| Khả thi đúng nhưng số cách sai | Có đếm chuỗi thay vì tổ hợp, dùng trùng loại bằng giá trị hoặc phân nhánh giao nhau không? |
| Mọi số đếm đều bằng 0 | Đã đặt số cách của trạng thái rỗng bằng 1 chưa? |
| Đích không đạt được nhưng có giá trị tối ưu nhỏ | Có khởi tạo nguồn không khả thi bằng 0 hoặc cộng vào dấu hiệu INF không? |
| Sai khi số cách lớn | Có tràn số trước khi lấy modulo hoặc dùng số đếm modulo để kiểm tra khả thi không? |
| Số cách tối ưu quá lớn | Khi có giá trị tốt hơn, có quên thay số cách cũ không? |
| Số cách tối ưu quá nhỏ | Khi gặp ứng viên hòa tốt nhất, có quên cộng số cách không? |
| Sai sau khi đổi vòng lặp | Mô hình mỗi loại nhiều lần, mỗi phần tử một lần và phân biệt thứ tự có còn đúng không? |
| Time Limit Exceeded | Đã ước lượng số trạng thái nhân số chuyển chưa? Có liệt kê phương án thay vì tổng hợp giá trị không? |

Khi bài vừa hỏi tối ưu vừa hỏi số cách, nên kiểm tra riêng giá trị tối ưu trước, rồi kiểm tra đếm trên các ứng viên đạt giá trị đó. Một lỗi ở giá trị tối ưu có thể kéo theo số cách sai, dù quy tắc cộng khi hòa được viết đúng.

## 17. Bài tập tự luyện

### Bài 1: cùng trạng thái, ba mục tiêu

Với các độ dài `2`, `3` và đích `7`:

- Xác định tính khả thi.
- Liệt kê các chuỗi có thứ tự để tìm số cách.
- Tìm số bước nhỏ nhất và số chuỗi đạt số bước đó.
- Nếu không phân biệt thứ tự, số phương án thay đổi thế nào?

### Bài 2: phương án không tối ưu vẫn cần cho bài đếm

Với các độ dài `1`, `2` và đích `4`, hãy liệt kê mọi chuỗi. Chỉ ra những chuỗi sẽ bị mất nếu tại mỗi tổng chỉ giữ các tiền tố có số bước ít nhất rồi dùng chúng để đếm tất cả phương án.

### Bài 3: dấu hiệu không khả thi

Một bài tối đa hóa điểm bắt buộc đạt đúng tổng `T`. Một phương án duy nhất đạt một trạng thái có điểm `-5`. Giải thích vì sao khởi tạo trạng thái ấy bằng `0` rồi dùng phép lấy lớn nhất có thể tạo kết quả sai. Đề xuất cách biểu diễn trạng thái không khả thi.

### Bài 4: số cách tối ưu

Với các độ dài `1`, `3`, `4` và đích `5`, theo dõi cặp `(best[s], optimalWays[s])`. Nêu rõ khi nào thay số cách, khi nào cộng và khi nào bỏ qua ứng viên.

### Gợi ý tự đối chiếu

**Bài 1.** Các chuỗi là `[2, 2, 3]`, `[2, 3, 2]`, `[3, 2, 2]`. Đích đạt được, có `3` chuỗi, số bước nhỏ nhất là `3` và cả ba đều tối ưu. Nếu chỉ đếm số lượng mỗi loại, có một phương án gồm hai bước `2` và một bước `3`.

**Bài 2.** Có năm chuỗi: `[1, 1, 1, 1]`, `[1, 1, 2]`, `[1, 2, 1]`, `[2, 1, 1]`, `[2, 2]`. Chỉ giữ các tiền tố có số bước ít nhất làm mất những tiền tố dài hơn nhưng vẫn thuộc các chuỗi hợp lệ cần đếm. Đếm toàn bộ và đếm tối ưu có mục tiêu khác nhau.

**Bài 3.** Giá trị `0` có thể lớn hơn mọi phương án hợp lệ nhưng không đại diện cho phương án nào. Có thể dùng một dấu hiệu âm đủ nhỏ và kiểm tra khả thi trước phép cộng, hoặc dùng thêm cờ khả thi tách khỏi giá trị điểm. Dấu hiệu phải nằm ngoài miền giá trị hợp lệ theo ràng buộc.

**Bài 4.** Đích `5` có số bước ít nhất `2`. Hai chuỗi tối ưu là `[1, 4]`, `[4, 1]`. Một nguồn tạo giá trị nhỏ hơn thì thay cặp hiện tại; nguồn tạo cùng giá trị nhỏ nhất thì cộng số cách; nguồn tạo nhiều bước hơn không đóng góp vào số cách tối ưu.

Có thể luyện riêng các mục tiêu qua [CSES: Minimizing Coins](https://cses.fi/problemset/task/1634/), [Coin Combinations I](https://cses.fi/problemset/task/1635/) và [Coin Combinations II](https://cses.fi/problemset/task/1636/). Khi chuyển giữa các đề, đọc kỹ ví dụ để xác định những hoán vị nào được coi là cùng một phương án, cùng điều kiện số lần dùng và định dạng đáp án.

Trước khi viết phép cập nhật, hãy phát biểu điều mà một ô DP đang khẳng định: tồn tại một phương án, có một số phương án hay đạt một giá trị tốt nhất. Khi ý nghĩa đó rõ, lựa chọn OR, cộng, min hoặc max sẽ đi cùng một lập luận về các phương án mà phép chuyển đang tổng hợp.