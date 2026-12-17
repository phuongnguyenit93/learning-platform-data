# Kết hợp Fenwick tree hoặc segment tree để truy vấn trạng thái tốt nhất

Một công thức quy hoạch động có thể đúng nhưng quá chậm vì mỗi trạng thái phải xét lại nhiều trạng thái trước. Nếu những nguồn hợp lệ được xác định bằng một tiền tố hoặc một khoảng giá trị, ta có thể lưu kết quả tổng hợp trong cấu trúc dữ liệu để truy vấn nhanh.

Fenwick tree và segment tree không thay việc định nghĩa trạng thái hay chứng minh chuyển trạng thái. Chúng thay cách tìm giá trị tốt nhất trong một tập nguồn đã được xác định đúng. Trước khi dùng cây, cần biết đang truy vấn theo chỉ số đầu vào hay theo giá trị, điều kiện nguồn có nghiêm ngặt không và những trạng thái nào đã được đưa vào cây.

Bài học xây dựng lời giải cho dãy con tăng có trọng số, rồi mở rộng sang nguồn nằm trong một khoảng giá trị. Các ví dụ dùng C++17, nén tọa độ và phép lấy lớn nhất, đồng thời chỉ rõ giới hạn của Fenwick tree khi phép tổng hợp không có phép nghịch đảo.

## 1. Bắt đầu từ công thức chậm

Xét một dãy có giá trị `a[i]` và trọng số `weight[i]`. Chọn một dãy con theo đúng thứ tự chỉ số, có giá trị tăng nghiêm ngặt, để tổng trọng số lớn nhất.

Đặt:

```text
dp[i] = tổng trọng số lớn nhất của một dãy con tăng không rỗng
        bắt buộc kết thúc tại phần tử i.
```

Phần tử ngay trước i, nếu có, phải là j thỏa:

```text
j < i và a[j] < a[i].
```

Vì cũng được bắt đầu dãy con mới tại i:

```text
dp[i] = weight[i] + max(0,
                       dp[j] với mọi j < i và a[j] < a[i]).
```

Bản trực tiếp duyệt từng i rồi xét mọi j trước nó có thời gian `O(n²)`.

Công thức cho thấy hai điều kiện nguồn độc lập:

- `j < i` nói về thứ tự xuất hiện trong đầu vào.
- `a[j] < a[i]` nói về giá trị.

Ta sẽ bảo đảm điều kiện thứ nhất bằng thứ tự xử lý, và điều kiện thứ hai bằng phạm vi truy vấn trên cây.

Ý tưởng biến chuyển LIS thành truy vấn lớn nhất trên tiền tố giá trị cũng được trình bày tại [cp-algorithms: Longest Increasing Subsequence](https://cp-algorithms.com/dynamic_programming/longest_increasing_subsequence.html). Với trọng số, giá trị cần tổng hợp là tổng điểm tốt nhất thay vì độ dài.

## 2. Từ vòng lặp qua j đến truy vấn tiền tố

Ngay trước khi tính `dp[i]`, cây chỉ chứa đóng góp của các vị trí từ `0` đến `i - 1`.

Với mỗi giá trị x, hình dung một ô logic:

```text
bestAtValue[x] = giá trị dp lớn nhất trong các vị trí đã xử lý
                 có a[j] = x, cùng lựa chọn nền được định nghĩa riêng.
```

Khi tính i, cần lấy giá trị lớn nhất tại những x nhỏ hơn `a[i]`. Đây là truy vấn một tiền tố của miền giá trị.

Quy trình:

```text
1. Truy vấn kết quả tốt nhất trong các giá trị nhỏ hơn a[i].
2. Tính dp[i] bằng cách thêm weight[i].
3. Đưa dp[i] vào vị trí tương ứng a[i].
```

Không sắp xếp lại các phần tử của dãy để xử lý theo giá trị. Nếu làm vậy, điều kiện chỉ số `j < i` có thể bị mất. Chỉ sắp xếp một bản sao các giá trị để nén tọa độ; vòng DP vẫn đi theo thứ tự đầu vào.

Cây tổng hợp nhiều trạng thái quá khứ, nhưng không tạo thêm những phép nối ngoài công thức.

## 3. Nén tọa độ giữ thứ tự so sánh

Giá trị `a[i]` có thể âm hoặc lên đến `10^9`, nên không thể cấp một ô cho mỗi giá trị nguyên trong miền rộng ấy.

Lấy mọi giá trị xuất hiện, sắp xếp và loại trùng:

```text
Giá trị:       -100, 7, 1000000000
Hạng Fenwick:     1, 2,          3
```

Nếu hai giá trị bằng nhau, chúng nhận cùng hạng. Nếu x nhỏ hơn y, hạng của x nhỏ hơn hạng của y.

Với hạng `rank` bắt đầu từ 1:

```text
x < a[i]  tương ứng các hạng 1..rank - 1.
x ≤ a[i]  tương ứng các hạng 1..rank.
```

Đây là lý do bài tăng nghiêm ngặt truy vấn `rank - 1`. Nếu dùng `rank`, các phần tử bằng nhau ở vị trí trước có thể bị nối vào nhau.

Nén tọa độ giữ quan hệ thứ tự, nhưng không giữ độ chênh lệch. Hai giá trị cách nhau rất xa vẫn có thể có hạng kề nhau. Khi đề cho khoảng cách tối đa D, phải tính mốc `a[i] - D` trong miền giá trị thật rồi mới dùng tìm kiếm nhị phân để xác định hạng.

Không trừ D trực tiếp khỏi hạng rồi coi đó là cùng điều kiện.

## 4. Fenwick tree cho phép lấy lớn nhất trên tiền tố

Fenwick thường được giới thiệu với tổng, nhưng cũng có thể dùng lấy lớn nhất khi các cập nhật chỉ bổ sung ứng viên và không làm giá trị đã lưu giảm.

Với chỉ số bắt đầu từ 1, nút `tree[p]` tổng hợp một đoạn kết thúc ở p có độ dài `lowbit(p)`:

```text
lowbit(p) = p & -p.
```

Ví dụ, `p = 12` có `lowbit = 4`; nút tương ứng tổng hợp các chỉ số `9..12`.

Truy vấn tiền tố đi theo:

```cpp
p -= p & -p;
```

Mỗi bước gộp thêm một đoạn, các đoạn không giao nhau và phủ đúng tiền tố cần lấy.

Cập nhật điểm đi theo:

```cpp
p += p & -p;
```

để đưa ứng viên vào những nút có đoạn chứa điểm ấy.

### Giao diện cần đúng với phép toán

```text
updateMax(position, value): thêm ứng viên value tại position.
prefixMax(position): lấy lớn nhất trên các vị trí 1..position.
```

Cập nhật là:

```cpp
tree[p] = std::max(tree[p], value);
```

Nó không có nghĩa gán giá trị logic của điểm thành value bất kể tốt hay kém hơn. Nếu điểm ấy từng có ứng viên 20, đưa thêm ứng viên 7 không được làm mất 20.

Giới hạn của phép lấy min hoặc max trên Fenwick liên quan đến việc chúng không có phép nghịch đảo như tổng; biến thể cập nhật đơn điệu được giải thích trong [cp-algorithms: Fenwick Tree](https://cp-algorithms.com/data_structures/fenwick.html). Bài này dùng phiên bản prefix-max và chỉ tăng giá trị tốt nhất.

## 5. Vì sao có thể dùng nền 0 dù trọng số âm?

Trong công thức dãy con tăng có trọng số, phần tử i có thể tự bắt đầu một dãy mới. Vì vậy giá trị tiền tố được chọn là:

```text
max(0, mọi dp nguồn hợp lệ).
```

Một tiền tố có tổng trọng số âm không tốt hơn việc bỏ toàn bộ tiền tố và bắt đầu tại i. Trong bài này, không có điều kiện bắt buộc số phần tử tối thiểu hoặc bắt buộc nối từ một điểm đầu nào đó.

Ta có thể khởi tạo cây bằng `0`. Khi cập nhật một dp âm, phép max giữ nền `0`, phù hợp việc không dùng một tiền tố âm cho phần tử tương lai.

Nhưng đáp án cuối cần một dãy con **không rỗng**. Nếu mọi trọng số âm, đáp án vẫn âm. Do đó phải lấy lớn nhất trên các giá trị `dp[i]` thật sự được tính, không lấy kết quả toàn cây rồi trả `0`.

Ví dụ:

```text
a = [1, 2]
weight = [-8, -3]
dp = [-8, -3]
Đáp án không rỗng = -3.
```

Giá trị nền `0` trong cây biểu diễn quyền bắt đầu mới, không biểu diễn một dãy con không rỗng có điểm 0 ở mọi tọa độ.

Ở một DP khác, nếu không được bắt đầu lại, nền có thể phải là âm vô cùng hoặc một giá trị kèm cờ khả thi. Khi đó chỉ cộng trọng số từ nguồn khả thi. Không dùng `0` như phần tử trung hòa cho max trên mọi miền số âm: phần tử trung hòa tổng quát cần thấp hơn các giá trị hợp lệ.

## 6. Đề bài mẫu đầy đủ

Cho n phần tử. Phần tử i có giá trị `a[i]` và trọng số `weight[i]`. Chọn ít nhất một phần tử, giữ nguyên thứ tự xuất hiện, sao cho các giá trị được chọn tăng nghiêm ngặt.

Tìm tổng trọng số lớn nhất.

Ràng buộc:

```text
1 ≤ n ≤ 200000
-10^9 ≤ a[i] ≤ 10^9
-10^9 ≤ weight[i] ≤ 10^9
```

Đầu vào gồm n, tiếp theo n dòng, mỗi dòng có `a[i] weight[i]`. Đầu ra là tổng trọng số lớn nhất của dãy con hợp lệ không rỗng.

Ví dụ:

```text
Input
5
3 5
1 2
2 4
2 10
4 3

Output
15
```

Chọn các vị trí có giá trị `1`, `2`, `4` và trọng số tương ứng `2`, `10`, `3`, được tổng `15`.

Hai phần tử giá trị `2` không được cùng nằm trong một dãy tăng nghiêm ngặt. Dãy con không cần liên tiếp, nên được bỏ qua phần tử có giá trị `3` ở đầu.

## 7. Chương trình C++17 dùng Fenwick prefix-max

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

class FenwickMax {
private:
    int size;
    std::vector<long long> tree;

public:
    explicit FenwickMax(int n) : size(n), tree(n + 1, 0) {}

    void updateMax(int position, long long value) {
        for (int p = position; p <= size; p += p & -p) {
            tree[p] = std::max(tree[p], value);
        }
    }

    long long prefixMax(int position) const {
        long long result = 0;
        for (int p = position; p > 0; p -= p & -p) {
            result = std::max(result, tree[p]);
        }
        return result;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::cin >> n;

    std::vector<long long> a(n), weight(n);
    for (int i = 0; i < n; ++i) {
        std::cin >> a[i] >> weight[i];
    }

    std::vector<long long> coordinates = a;
    std::sort(coordinates.begin(), coordinates.end());
    coordinates.erase(
        std::unique(coordinates.begin(), coordinates.end()),
        coordinates.end());

    FenwickMax fenwick(static_cast<int>(coordinates.size()));
    long long answer = std::numeric_limits<long long>::lowest();

    for (int i = 0; i < n; ++i) {
        int rank = static_cast<int>(
            std::lower_bound(coordinates.begin(), coordinates.end(), a[i])
            - coordinates.begin()) + 1;

        long long bestPrevious = fenwick.prefixMax(rank - 1);
        long long current = weight[i] + bestPrevious;

        answer = std::max(answer, current);
        fenwick.updateMax(rank, current);
    }

    std::cout << answer << '\n';
    return 0;
}
```

### Những chi tiết không nên bỏ qua

- Hạng cập nhật luôn bắt đầu từ 1. Gọi cập nhật Fenwick tại 0 làm bước `p += p & -p` không tăng p, có thể tạo vòng lặp vô hạn.
- Truy vấn hạng 0 là hợp lệ trong giao diện này và trả nền 0: không có giá trị nhỏ hơn giá trị nhỏ nhất.
- Nén tọa độ gộp những giá trị bằng nhau vào cùng hạng.
- Truy vấn trước rồi mới đưa trạng thái hiện tại vào cây, giữ ý nghĩa cây chỉ chứa quá khứ.
- Cập nhật bằng max để giữ nguồn tốt nhất trong nhiều phần tử cùng giá trị.
- Đáp án được lấy từ current, giữ đúng yêu cầu dãy không rỗng khi trọng số âm.

Độ lớn tổng trọng số không vượt `n × 10^9`, tối đa `2 × 10^14`. Cần kiểu `long long`; kiểu của giá trị đầu vào vừa trong int không bảo đảm tổng cũng vừa.

## 8. Theo dõi các truy vấn trong ví dụ

Các giá trị phân biệt là `[1, 2, 3, 4]`, có hạng từ 1 đến 4.

| i | Giá trị | Trọng số | Hạng | Tiền tố cần hỏi | Kết quả nguồn | dp tại i |
|---:|---:|---:|---:|---|---:|---:|
| 0 | 3 | 5 | 3 | Hạng 1..2 | 0 | 5 |
| 1 | 1 | 2 | 1 | Rỗng | 0 | 2 |
| 2 | 2 | 4 | 2 | Hạng 1 | 2 | 6 |
| 3 | 2 | 10 | 2 | Hạng 1 | 2 | 12 |
| 4 | 4 | 3 | 4 | Hạng 1..3 | 12 | 15 |

Ở phần tử giá trị `2` thứ hai, trạng thái có điểm `6` của phần tử giá trị `2` trước đó nằm tại hạng 2. Truy vấn chỉ đến hạng 1 nên không nối hai giá trị bằng nhau.

Sau cập nhật, ô logic tại giá trị `2` giữ `12`, thay vì cộng `6 + 12` hoặc giữ giá trị từ lần xuất hiện gần nhất một cách tùy ý.

Các nút vật lý của Fenwick có thể tổng hợp nhiều hạng; chúng không phải chính mảng `bestAtValue`. Khi gỡ lỗi, cần phân biệt giá trị tại một tọa độ với giá trị của một đoạn được nút cây đại diện.

## 9. Chứng minh bất biến cây và lời giải

Ngay trước khi tính phần tử i, với mỗi tiền tố hạng r, truy vấn cây trả:

```text
max(0, dp[j] với j < i và rank(a[j]) ≤ r).
```

**Cơ sở.** Trước phần tử đầu tiên chưa có trạng thái nào. Mọi nút bằng 0, đúng với lựa chọn không dùng tiền tố.

**Tính trạng thái mới.** Truy vấn `rank(a[i]) - 1` chỉ xét các giá trị nhỏ hơn `a[i]`, và bất biến chỉ chứa các chỉ số trước i. Vì vậy nó lấy đúng phần max của công thức DP. Cộng `weight[i]` tạo đúng giá trị tốt nhất kết thúc tại i.

**Duy trì bất biến.** Cập nhật hạng của `a[i]` bằng max đưa ứng viên mới vào những đoạn Fenwick chứa hạng đó. Những ứng viên cũ tốt hơn vẫn được giữ. Mỗi truy vấn sau lấy max trên các đoạn phủ đúng tiền tố, nên có đúng tập nguồn đã xử lý.

Quy nạp cho thấy mọi dp được tính đúng. Mọi dãy con không rỗng có một vị trí kết thúc, nên lấy lớn nhất trên các dp cho đúng đáp án toàn dãy.

## 10. Độ phức tạp và phần việc đã được thay thế

Gọi M là số giá trị phân biệt, `M ≤ n`.

```text
Sắp xếp và loại trùng: O(n log n).
Tìm hạng cho mỗi phần tử: O(log M).
Một truy vấn Fenwick: O(log M).
Một cập nhật Fenwick: O(log M).
Tổng thời gian: O(n log n).
Bộ nhớ phụ: O(n + M), tức O(n).
```

Vòng xét mọi j đã được thay bằng truy vấn tổng hợp. Số trạng thái dp vẫn là n; ta không cần lưu đầy đủ mảng dp nếu chỉ cần giá trị cuối và cây đã giữ đủ thông tin cho các phần tử sau.

Chương trình vẫn lưu dãy đầu vào để có toàn bộ tọa độ trước khi xử lý. Nếu dữ liệu đến trực tuyến với những tọa độ chưa biết trước, bước nén ngoại tuyến này không áp dụng nguyên dạng; cần xem miền giá trị có sẵn, một cấu trúc động hoặc một cách tổ chức khác.

## 11. Giới hạn của Fenwick max: không lấy hiệu hai tiền tố

Với tổng, có thể tính tổng đoạn bằng hiệu hai tổng tiền tố. Phép max không có tính chất tương tự.

Ví dụ các giá trị logic tại ba vị trí là:

```text
[10, 1, 2].
```

Muốn hỏi max trên vị trí 2..3, kết quả đúng là 2. Max tiền tố 1..3 bằng 10, max tiền tố 1..1 cũng bằng 10. Lấy hiệu được 0, không phải 2.

Một giá trị cực đại ở ngoài đoạn cần hỏi có thể che khuất mọi thông tin về giá trị trong đoạn. Không có thao tác trừ nào khôi phục thông tin đã bị phép max tổng hợp mất.

Fenwick max đơn giản trong bài còn không hỗ trợ tùy ý giảm hoặc xóa ứng viên cũ. Nếu một nút đang giữ 20 do một điểm đóng góp, đưa điểm ấy xuống 7 không đủ để biết cực đại mới là 7 hay đến từ một điểm khác trong đoạn.

Vì vậy, cần phân biệt:

```text
Chỉ thêm ứng viên, giá trị tốt nhất tại điểm không giảm: phù hợp.
Gán điểm tùy ý, có thể giảm: không dùng nguyên lớp FenwickMax trên.
Xóa trạng thái ra khỏi tập đang hoạt động: không dùng nguyên lớp trên.
Truy vấn max trên khoảng bất kỳ bằng hiệu hai tiền tố: không hợp lệ.
```

Các biến thể cấu trúc dữ liệu khác có thể xử lý những yêu cầu rộng hơn, nhưng không được suy ra chúng từ giao diện của Fenwick tổng hoặc đoạn mã prefix-max này.

## 12. Khi nguồn là một khoảng: chuyển sang segment tree

Đổi điều kiện nối thành:

```text
j < i và a[i] - D ≤ a[j] < a[i], với D ≥ 0.
```

Nghĩa là dãy vẫn tăng nghiêm ngặt, nhưng mỗi lần tăng không được vượt D.

Công thức:

```text
dp[i] = weight[i] + max(0,
                       dp[j] với j < i và a[i] - D ≤ a[j] < a[i]).
```

Nguồn theo giá trị không còn là toàn bộ tiền tố. Nó là một khoảng có thể bắt đầu ở giữa miền tọa độ, nên segment tree range-max phù hợp trực tiếp hơn.

Segment tree lưu kết quả max cho các đoạn. Truy vấn khoảng gộp các nút phủ đúng khoảng cần hỏi; cập nhật tại một điểm tính lại những nút tổ tiên. Các thao tác điểm và truy vấn khoảng cơ bản có thời gian `O(log M)`, với vùng lưu tuyến tính theo số tọa độ, như trình bày tại [cp-algorithms: Segment Tree](https://cp-algorithms.com/data_structures/segment_tree.html).

Trong bài này, một lá tương ứng một giá trị đã nén; giá trị tại lá là điểm tốt nhất của các phần tử trước có đúng giá trị đó, có thêm nền 0 để cho phép bắt đầu mới.

### Xác định biên trong tọa độ thật

Dùng mảng giá trị phân biệt `coordinates` tăng dần, chỉ số từ 0:

```text
left  = lower_bound(coordinates, a[i] - D).
right = lower_bound(coordinates, a[i]).
```

Các nguồn nằm trong nửa khoảng chỉ số:

```text
[left, right).
```

Biên trái bao gồm giá trị đúng bằng `a[i] - D`. Biên phải loại giá trị đúng bằng `a[i]`.

Hai mốc truy vấn không cần xuất hiện trong đầu vào. `lower_bound` xác định đúng điểm cắt trong tập tọa độ đã có; không cần chèn mọi mốc phát sinh vào danh sách tọa độ.

Nếu D bằng 0, khoảng rỗng. Không phần tử trước nào thỏa vừa `a[j] ≥ a[i]` vừa `a[j] < a[i]`. Mỗi dãy hợp lệ chỉ có một phần tử và đáp án là trọng số lớn nhất.

## 13. Đề bài biến thể cho segment tree

Cho n phần tử, mỗi phần tử có giá trị và trọng số như bài mẫu. Chọn một dãy con không rỗng, giữ nguyên thứ tự chỉ số, sao cho hai phần tử liên tiếp được chọn thỏa:

```text
0 < giá trị sau - giá trị trước ≤ D.
```

Tìm tổng trọng số lớn nhất.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ D ≤ 10^9
-10^9 ≤ a[i], weight[i] ≤ 10^9
```

Đầu vào gồm `n D`, tiếp theo n dòng `a[i] weight[i]`.

Ví dụ:

```text
Input
4 3
1 4
3 5
10 100
12 6

Output
106
```

Dãy giá trị `10, 12` có tổng trọng số `106`. Không thể nối giá trị `3` sang `10` vì độ tăng bằng 7, vượt D bằng 3. Nếu bỏ giới hạn độ tăng, cả bốn phần tử tạo tổng `115`; đó không phải đáp án của biến thể này.

### Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

class SegmentMax {
private:
    int base;
    std::vector<long long> tree;

public:
    explicit SegmentMax(int n) {
        base = 1;
        while (base < n) {
            base *= 2;
        }
        tree.assign(2 * base, 0);
    }

    void updateMax(int position, long long value) {
        int p = position + base;
        tree[p] = std::max(tree[p], value);

        for (p /= 2; p >= 1; p /= 2) {
            tree[p] = std::max(tree[2 * p], tree[2 * p + 1]);
        }
    }

    long long rangeMax(int left, int right) const {
        long long result = 0;
        left += base;
        right += base;

        while (left < right) {
            if ((left & 1) != 0) {
                result = std::max(result, tree[left++]);
            }
            if ((right & 1) != 0) {
                result = std::max(result, tree[--right]);
            }
            left /= 2;
            right /= 2;
        }

        return result;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    long long maxDifference;
    std::cin >> n >> maxDifference;

    std::vector<long long> a(n), weight(n);
    for (int i = 0; i < n; ++i) {
        std::cin >> a[i] >> weight[i];
    }

    std::vector<long long> coordinates = a;
    std::sort(coordinates.begin(), coordinates.end());
    coordinates.erase(
        std::unique(coordinates.begin(), coordinates.end()),
        coordinates.end());

    SegmentMax segment(static_cast<int>(coordinates.size()));
    long long answer = std::numeric_limits<long long>::lowest();

    for (int i = 0; i < n; ++i) {
        long long smallestAllowed = a[i] - maxDifference;

        int left = static_cast<int>(
            std::lower_bound(coordinates.begin(), coordinates.end(),
                             smallestAllowed) - coordinates.begin());
        int right = static_cast<int>(
            std::lower_bound(coordinates.begin(), coordinates.end(), a[i])
            - coordinates.begin());

        long long current = weight[i] + segment.rangeMax(left, right);
        answer = std::max(answer, current);
        segment.updateMax(right, current);
    }

    std::cout << answer << '\n';
    return 0;
}
```

Trong mã, right cũng chính là chỉ số nén của `a[i]` vì giá trị đó chắc chắn có trong coordinates. Nó được dùng làm biên phải bị loại khi truy vấn và làm vị trí cập nhật sau khi tính dp.

Phép trừ `a[i] - maxDifference` thực hiện trên `long long`, không trên hạng nén. Với ràng buộc đang cho, các mốc và tổng điểm đều nằm trong miền kiểu này.

### Vì sao rangeMax trả 0 cho khoảng rỗng?

Giao diện trong chương trình cố ý phục vụ công thức cho phép bắt đầu tại i. Trả 0 cho khoảng rỗng và giữ nền 0 tại lá phù hợp phép `max(0, nguồn)`.

Nếu dùng cùng cây cho một DP bắt buộc có tiền nhiệm thật, cần thay nền và giá trị trả cho khoảng rỗng bằng dấu hiệu không khả thi thích hợp, rồi kiểm tra nguồn trước khi cộng. Lớp cây không tự hiểu điều kiện “được bắt đầu mới” của bài toán.

## 14. Chứng minh segment tree giữ đúng tập nguồn

Ngay trước khi tính i, mỗi lá lưu max giữa 0 và các dp của những chỉ số j nhỏ hơn i có giá trị đúng bằng tọa độ ấy.

Các nút bên trong lưu max của hai con, nên rangeMax trên `[left, right)` trả max của đúng những lá có giá trị thuộc `[a[i] - D, a[i])`.

Cây chưa chứa trạng thái i hoặc các phần tử tương lai. Vì vậy kết quả truy vấn đúng với mọi điều kiện nguồn của công thức. Cộng trọng số hiện tại rồi cập nhật max tại tọa độ hiện tại duy trì bất biến cho lượt sau.

Chứng minh DP theo phần tử cuối giống bài trước: bỏ phần tử cuối để có một nguồn hợp lệ, và nối phần tử hiện tại vào một nguồn được truy vấn để tạo dãy hợp lệ. Tối ưu cấu trúc dữ liệu không đổi tập dãy được xét.

Sau n lượt, lấy max các dp thật cho đáp án không rỗng, kể cả khi mọi trọng số âm.

Thời gian gồm nén tọa độ, tìm các biên, truy vấn và cập nhật là `O(n log n)`. Bộ nhớ phụ `O(n + M)`. Với cách dựng cây có base là lũy thừa hai không nhỏ hơn M, mảng tree có `2 × base` ô; base nhỏ hơn `2M` khi M dương.

## 15. Chọn Fenwick hay segment tree từ yêu cầu thực tế

| Nhu cầu | Fenwick prefix-max trong bài | Segment tree max |
|---|---|---|
| Hỏi lớn nhất trên tiền tố | Hỗ trợ trực tiếp | Hỗ trợ |
| Hỏi lớn nhất trên khoảng bất kỳ | Không lấy bằng hiệu hai prefix-max | Hỗ trợ trực tiếp |
| Chỉ bổ sung ứng viên bằng chmax | Phù hợp | Phù hợp |
| Giảm hoặc gán lại giá trị điểm | Không hỗ trợ bằng mã Fenwick đã cho | Có thể dùng cập nhật gán và tính lại tổ tiên |
| Xóa một ứng viên trong nhiều ứng viên cùng tọa độ | Cần thiết kế khác | Cần cả cách quản lý tập ứng viên tại lá |
| Bộ nhớ cho cây trong cách lưu mẫu | Khoảng M + 1 ô | 2 × base ô |

Hai chương trình đều dùng cập nhật điểm chmax vì trạng thái quá khứ vẫn có hiệu lực mãi. Segment tree tổng quát có thể hỗ trợ gán điểm giảm, nhưng hàm updateMax trong mã không thực hiện việc đó.

Nếu một tọa độ có nhiều trạng thái đang hoạt động, muốn xóa một trạng thái không thể đơn giản gán lá bằng 0: vẫn có thể còn các trạng thái khác tại cùng tọa độ. Cần một cấu trúc phụ, chẳng hạn tập đa hợp các điểm tại lá, hoặc cách quản lý những ứng viên hết hạn theo bài toán.

Ví dụ điều kiện nguồn thêm `i - L ≤ j < i` tạo một cửa sổ chỉ số. Khi j quá cũ, nó phải rời tập nguồn. Fenwick chỉ tăng max sẽ còn giữ điểm cũ và trả một nguồn không hợp lệ. Cần phân tích thêm thao tác xóa, không chỉ sửa biên truy vấn giá trị.

Không mặc định chọn segment tree cho mọi chuyển DP. Nếu chỉ cần prefix-max với chmax, Fenwick thường có cách lưu và mã ngắn hơn; lựa chọn cuối vẫn phải đáp ứng tất cả thao tác mà mô hình yêu cầu.

## 16. Thứ tự đưa trạng thái vào cây là một phần của lời giải

### Truy vấn trước, cập nhật sau

Trong hai bài trên, cây phải chứa đúng các chỉ số trước i. Tính dp xong mới thêm nó giúp giữ bất biến rõ ràng.

Nếu điều kiện là không giảm và truy vấn bao gồm cùng hạng, việc đưa trạng thái hiện tại vào cây trước khi hoàn tất tính toán còn có thể cho phép tự dùng chính nó. Không dựa vào việc một trường hợp tình cờ bị loại bởi biên nghiêm ngặt để bỏ lập luận về thứ tự.

### Không cần trì hoãn cả nhóm giá trị bằng nhau trong bài dãy ban đầu

Ta xử lý theo chỉ số gốc và truy vấn hạng nhỏ hơn. Những trạng thái trước có cùng giá trị được đưa vào cây ngay nhưng không xuất hiện trong truy vấn strict của nhau. Vì vậy không cần đợi đến cuối nhóm giá trị bằng nhau cho chính mô hình này.

### Có thể cần trì hoãn khi quét theo một tọa độ khác

Xét bài chuỗi điểm hai chiều với điều kiện:

```text
x trước < x sau và y trước < y sau.
```

Nếu thứ tự hợp lệ được xác định bởi hai tọa độ này, có thể sắp theo x rồi dùng cây trên y. Nhưng các điểm có cùng x không được nối nhau.

Cách bảo đảm trực tiếp:

1. Gom một nhóm cùng x.
2. Truy vấn và tính dp cho mọi điểm trong nhóm bằng cây chỉ chứa x nhỏ hơn.
3. Sau khi tính xong cả nhóm mới cập nhật các điểm đó vào cây.

Ví dụ hai điểm `(1, 1)` điểm 5 và `(1, 2)` điểm 6 không được nối do x bằng nhau. Cập nhật ngay sau điểm đầu có thể làm điểm sau nhận 11, trong khi kết quả tốt nhất trong nhóm chỉ là 6 nếu không có nguồn khác.

Như vậy điều kiện nghiêm ngặt có thể được xử lý bằng biên truy vấn hoặc bằng thời điểm cập nhật, tùy chiều nào đang được quét. Phải kiểm tra cả hai, không chỉ dấu trong một câu lệnh tìm kiếm nhị phân.

## 17. Biến đổi đại số để tìm đại lượng nên lưu

Không phải lúc nào cây cũng lưu trực tiếp dp[j]. Giả sử công thức có dạng:

```text
dp[i] = b[i] + max(dp[j] + c[j])
```

trên một tập nguồn được mô tả bởi tiền tố hoặc khoảng tọa độ. Ta có thể lưu đại lượng:

```text
valueAtSource[j] = dp[j] + c[j].
```

Cây trả max của đại lượng ấy, rồi cộng b[i] bên ngoài truy vấn.

Ví dụ:

```text
dp[i] = weight[i] + max(dp[j] + 2 × a[j])
```

với nguồn `j < i`, `a[j] < a[i]`. Sau khi tính xong dp[j], cập nhật giá trị `dp[j] + 2*a[j]` tại tọa độ a[j]. Kiểu dữ liệu phải đủ cho cả biểu thức được lưu, không chỉ đáp án cuối.

Cần xác định riêng cơ sở và khả năng bắt đầu mới; không tự chèn nền 0 nếu công thức bài mới không cho phép.

Nếu phần đóng góp là `dp[j] + a[i] × a[j]`, việc so sánh hai nguồn có thể thay đổi theo a[i]. Một nguồn có dp lớn nhất chưa chắc tốt nhất ở mọi truy vấn. Khi đó lưu một max tĩnh cho mỗi khoảng có thể không đủ; cần phân tích cấu trúc hàm hoặc kỹ thuật khác.

Điều kiện để dùng cây range-max đơn giản là mỗi nguồn có một giá trị tổng hợp phù hợp, không thay đổi cách đánh giá theo i sau khi đã tách phần chỉ phụ thuộc i ra ngoài.

## 18. Truy vết một dãy con tốt nhất

Nếu cần in dãy, mỗi nút cây có thể lưu cặp:

```text
(điểm tốt nhất, chỉ số kết thúc của nguồn tạo điểm ấy).
```

Phép gộp chọn cặp có điểm lớn hơn; khi hòa có thể chọn một chỉ số bất kỳ nếu chỉ cần một dãy.

Khi tính dp[i]:

- Nếu bắt đầu mới, đặt `parent[i] = -1`.
- Nếu nối từ nguồn được cây trả về, đặt parent bằng chỉ số nguồn.
- Cập nhật cặp `(dp[i], i)` sau khi tính xong.

Lưu chỉ số có dp lớn nhất toàn dãy, lần theo các parent rồi đảo dãy chỉ số. Trong bài strict, mỗi tiền nhiệm được lấy từ giá trị nhỏ hơn và chỉ số trước, nên dãy truy vết thỏa hai điều kiện.

Với nền 0, cần có đại diện rỗng rõ ràng, chẳng hạn chỉ số -1. Khi nguồn tốt nhất có điểm 0, chọn bắt đầu mới vẫn giữ giá trị tối ưu của bài chỉ hỏi điểm. Nếu đề có tiêu chí phụ về độ dài hoặc thứ tự từ điển, phải bổ sung cách xử lý hòa tương ứng.

Không lưu toàn bộ vector dãy con tại mỗi nút: phép sao chép và gộp có thể làm mất lợi ích thời gian và bộ nhớ dự kiến. Điểm và chỉ số tiền nhiệm thường đủ để dựng một phương án sau cùng.

## 19. Nếu cần đếm số phương án đạt tối ưu

Một giá trị max chỉ cho biết điểm tốt nhất, không cho biết có bao nhiêu dãy đạt điểm đó. Có thể cần lưu cặp `(best, count)` và thiết kế phép gộp:

```text
Hai best khác nhau: giữ cặp có best lớn hơn.
Hai best bằng nhau: giữ best và cộng count theo yêu cầu modulo.
```

Nhưng không thể chỉ thay long long bằng một cặp rồi giữ mọi chi tiết cũ:

- Hai dãy bằng điểm có thể là hai phương án khác nhau cần đếm.
- Phải xác định phần tử bằng nhau nhưng khác vị trí có được phân biệt không.
- Nguồn rỗng dùng để bắt đầu một dãy cần được đếm đúng một lần, không phải một lần cho mỗi lá chưa có trạng thái.
- Điểm tiền tố bằng 0 có thể tạo thêm phương án cùng tối ưu với việc bắt đầu mới; không được tùy ý bỏ mọi nguồn như ở bài chỉ hỏi giá trị.
- Cập nhật lặp lại cùng một đóng góp có thể cộng trùng số cách vì phép cộng số đếm không có tính chất gộp lại vẫn như cũ của max.

Với quy trình mỗi trạng thái chỉ đưa vào một lần và truy vấn chia miền thành các đoạn không giao nhau, có thể xây dựng phép tổng hợp phù hợp. Cần chứng minh ở mức phương án được đếm, ngoài chứng minh giá trị max.

Nếu lấy modulo số cách, phần dư 0 không tự nói trạng thái không tồn tại. Tính khả thi hoặc best cần được giữ độc lập theo mô hình.

## 20. Thiết kế kiểm thử cho bản Fenwick

Trong bảng, a và w là hai dãy giá trị và trọng số tương ứng:

| a | w | Đáp án | Điều cần phát hiện |
|---|---|---:|---|
| `[7]` | `[-5]` | -5 | Đáp án không rỗng khi âm |
| `[2, 2, 2]` | `[3, 5, 4]` | 5 | Không nối các giá trị bằng nhau |
| `[3, 2, 1]` | `[5, 6, 7]` | 7 | Không sắp lại dãy để tạo quan hệ nguồn sai |
| `[1, 2, 3]` | `[2, 3, 4]` | 9 | Nối nhiều trạng thái |
| `[1, 1, 2]` | `[10, 2, 1]` | 11 | Cập nhật cùng tọa độ bằng max |
| `[1, 2]` | `[-8, -3]` | -3 | Không bắt buộc nối một tiền tố âm |
| `[1, 2, 3]` | `[5, -100, 6]` | 11 | Được bỏ qua phần tử ở giữa |
| `[3, 1, 2, 2, 4]` | `[5, 2, 4, 10, 3]` | 15 | Ví dụ nhiều nguồn và trùng hạng |

Thêm giá trị a rất âm, rất lớn và nhiều giá trị trùng để kiểm tra nén tọa độ. Dùng nhiều trọng số dương lớn để kiểm tra kiểu dữ liệu tổng.

Một phép biến đổi giữ kết quả của bài Fenwick là thay a bằng hạng của nó, vì bài chỉ dùng so sánh thứ tự. Hoán đổi thứ tự phần tử đầu vào nói chung không giữ kết quả, vì điều kiện chỉ số là một phần của đề.

### Kiểm thử biến thể khoảng giá trị

- D bằng 0: đáp án phải là trọng số lớn nhất của một phần tử.
- Cặp giá trị chênh đúng D: được phép nối nếu tăng.
- Cặp chênh D + 1: không được nối trực tiếp.
- Hai giá trị bằng nhau: không nối dù D dương.
- Mốc `a[i] - D` không xuất hiện trong đầu vào: lower_bound vẫn phải tạo đúng biên.
- Khoảng không có nguồn đã xử lý: được bắt đầu mới, không đọc giá trị tương lai.
- Ví dụ `a = [1, 3, 10, 12]`, w bằng `[4, 5, 100, 6]`, D bằng 3: đáp án 106.

Trong biến thể này, thay mọi giá trị bằng hạng có thể thay đáp án do không giữ khoảng cách. Đây là một kiểm tra hữu ích để phân biệt ý nghĩa hai bài.

## 21. Đối chiếu bằng lời giải O(n²)

Với n nhỏ, dùng công thức gốc để tính mảng dp. Đối với bản Fenwick, chỉ kiểm tra `a[j] < a[i]`. Đối với biến thể segment tree, thêm điều kiện `a[j] ≥ a[i] - D`.

So sánh từng dp[i], không chỉ đáp án cuối. Nếu trạng thái đầu tiên sai ở i, liệt kê mọi j hợp lệ trong bản trực tiếp và đối chiếu với miền cây đã truy vấn.

Một quy trình thực hành:

1. Sinh dãy ngắn với nhiều giá trị trùng và trọng số gồm cả âm, 0, dương.
2. Tính tham chiếu bằng hai vòng lặp.
3. Chạy bản dùng cây với cùng dữ liệu.
4. Khi khác nhau, lưu đầu vào và hạt giống nếu có.
5. Thu nhỏ ca lỗi để thấy biên sai, nguồn tương lai hoặc cập nhật ghi đè.

Có thể kiểm tra riêng cây trước khi ghép DP: dùng một mảng nhỏ, thực hiện các cập nhật chmax và so sánh mỗi truy vấn với quét trực tiếp. Với segment tree, gồm cả khoảng rỗng và biên cuối M; với Fenwick, gồm truy vấn 0 và cập nhật hạng 1.

Các bước trên là hướng dẫn kiểm thử dành cho người học. Bài không đưa ra kết quả chạy mã, số đo hiệu năng hoặc tuyên bố đã được chấp nhận trên một hệ thống chấm cụ thể.

## 22. Đọc kết quả chấm để tìm loại lỗi

| Biểu hiện | Câu hỏi cần kiểm tra |
|---|---|
| Sai khi nhiều giá trị bằng nhau | Có hỏi rank thay vì rank - 1, hoặc cập nhật nhóm quá sớm trong bài hai chiều không? |
| Sai khi trọng số toàn âm | Có lấy nền 0 của cây làm đáp án không rỗng không? |
| Đáp án nhỏ hơn tham chiếu | Có ghi đè max cũ bằng giá trị mới kém hơn ở cùng tọa độ không? |
| Đáp án lớn hơn tham chiếu | Cây có chứa trạng thái tương lai, cùng lớp bị cấm hoặc trạng thái đã hết hạn không? |
| Sai ở khoảng giữa miền | Có lấy hiệu hai prefix-max hoặc trừ D trên hạng không? |
| Chỉ sai tại biên khoảng | Biên đóng, mở và lower_bound, upper_bound có đúng điều kiện đề không? |
| Vòng lặp không dừng | Có cập nhật Fenwick tại chỉ số 0 không? |
| Sai ở tổng điểm lớn | Có dùng int cho dp hoặc biểu thức được lưu trong cây không? |
| Time Limit Exceeded | Có tìm hạng bằng quét, cấp lại cây mỗi phần tử hoặc sao chép phương án tại nút không? |
| Memory Limit Exceeded | Có cấp theo toàn bộ miền giá trị thật hoặc giữ quá nhiều cây theo lớp không? |

Để kiểm tra cây chứa đúng thời điểm, phát biểu bất biến trước mỗi i bằng một câu: những vị trí nào đã được chèn, những vị trí nào chưa, và có nguồn nào cần xóa không? Một cấu trúc range-max được cài đúng vẫn có thể trả sai cho DP nếu tập trạng thái đang lưu sai.

## 23. Bài tập tự luyện

### Bài 1: tự tính weighted LIS

Cho `a = [2, 1, 3, 2, 4]`, trọng số `[4, 5, 1, 10, 2]`.

- Tính từng dp theo phần tử cuối.
- Viết hạng nén và biên prefix-max tại mỗi bước.
- Chỉ ra dãy đạt điểm tối ưu.

### Bài 2: chọn đúng biên

Các tọa độ phân biệt là `[1, 4, 10, 20]`. Với phần tử có a bằng 10 và D bằng 6:

- Những giá trị nguồn nào nằm trong `[a - D, a)`?
- Nửa khoảng chỉ số 0-based cần hỏi là gì?
- Vì sao không lấy hạng của 10 trừ 6 để xác định biên trái?

### Bài 3: chọn cấu trúc

Một DP cần max trên toàn bộ tiền tố giá trị và chỉ thêm trạng thái mới. Một DP khác cần max trên một khoảng và có xóa trạng thái quá cũ.

Nêu những khả năng và giới hạn cần xem xét trước khi chọn cây. Trong bài thứ hai, vì sao chỉ gán một lá về 0 khi một trạng thái rời cửa sổ có thể sai?

### Bài 4: xử lý nhóm cùng tọa độ quét

Có hai điểm `(x, y, score)` là `(1, 1, 5)`, `(1, 2, 6)`. Cần chuỗi tăng nghiêm ngặt theo cả x và y.

Giải thích kết quả sai nếu vừa tính vừa chèn từng điểm trong nhóm cùng x. Mô tả cách dùng danh sách cập nhật chờ để giữ cây chỉ chứa x nhỏ hơn.

### Gợi ý tự đối chiếu

**Bài 1.** Mảng dp là `[4, 5, 6, 15, 17]`. Giá trị 2 ở vị trí sau có thể nối từ giá trị 1 điểm 5, tạo 15; phần tử giá trị 4 nối vào được 17. Một dãy tối ưu là các giá trị `[1, 2, 4]` với trọng số `[5, 10, 2]`.

**Bài 2.** Chỉ có giá trị 4 hợp lệ. Chỉ số của nó là 1, nên hỏi `[1, 2)`. Khoảng cách giữa các tọa độ thật không bằng khoảng cách giữa các hạng.

**Bài 3.** Trường hợp đầu phù hợp Fenwick prefix-max với cập nhật chmax. Trường hợp sau cần xử lý khoảng và giảm hoặc xóa đóng góp; segment tree có thể tổng hợp max tại các lá nhưng còn cần quản lý nhiều trạng thái cùng tọa độ. Xóa một trạng thái không có nghĩa mọi ứng viên ở lá ấy đều biến mất.

**Bài 4.** Điểm sau có thể nhận nguồn điểm 5 từ cùng x để được 11, trái điều kiện x tăng nghiêm ngặt. Tính cả hai bằng cây trước nhóm, lưu các cặp hạng và dp tạm, rồi mới thực hiện các cập nhật của nhóm.

Một phép tối ưu DP bằng cây cần có ba phần khớp nhau: công thức nguồn, miền truy vấn và thời điểm cập nhật. Khi ba phần đó đúng, Fenwick hoặc segment tree thay được vòng quét các nguồn bằng một phép tổng hợp nhanh mà vẫn giữ nguyên tập lời giải hợp lệ.