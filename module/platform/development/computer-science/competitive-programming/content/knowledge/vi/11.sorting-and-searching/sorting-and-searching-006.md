# Thiết kế hàm kiểm tra có tính đơn điệu

Tìm kiếm nhị phân trên đáp án thường được viết bằng vài dòng, nhưng phần quyết định tính đúng là hàm kiểm tra. Nếu `can(x)` hiểu sai tính khả thi, có trạng thái còn sót giữa các lần gọi hoặc không có tính đơn điệu theo tham số đang tìm, khung nhị phân đúng vẫn trả kết quả sai.

Cách thiết kế vững bắt đầu từ một câu hỏi có nghĩa rõ ràng: với ngưỡng `x`, có tồn tại một nghiệm thỏa mọi ràng buộc không? Sau đó phải chứng minh riêng tính đơn điệu của câu hỏi và tính đúng của thuật toán trả lời câu hỏi ấy.

Sau bài học, bạn cần có khả năng:

- Chuyển một mục tiêu tối ưu thành bài toán quyết định đúng ý nghĩa.
- Xác định hướng đúng–sai của hàm kiểm tra trên miền tìm kiếm.
- Chứng minh hàm cài đặt trả đúng tính khả thi, không chỉ có vẻ đơn điệu.
- Chọn cận và khung tìm kiếm khớp với hướng đơn điệu.
- Kiểm tra predicate trên miền nhỏ bằng vét cạn độc lập.

## 1. Từ tối ưu hóa sang câu hỏi quyết định

Giả sử bài yêu cầu tìm giá trị nhỏ nhất của một đại lượng giới hạn tài nguyên. Có thể định nghĩa:

```text
P(x): Có tồn tại một nghiệm hợp lệ dùng không quá x tài nguyên không?
```

Nếu một nghiệm dùng không quá `x` tài nguyên, nó cũng dùng không quá `y` với mọi `y ≥ x`. Khi các ràng buộc khác giữ nguyên, ta có:

```text
P(x) đúng và y ≥ x  ⇒  P(y) đúng
```

Dãy kết quả có dạng:

```text
sai sai ... sai đúng đúng ... đúng
                  ↑
             điểm đúng đầu tiên
```

Đáp án tối ưu là điểm đúng đầu tiên.

Một bài khác có thể hỏi tối đa hóa một ngưỡng chất lượng. Nếu ngưỡng càng cao càng khó đạt, tính khả thi có dạng đúng rồi sai. Khi đó cần điểm đúng cuối cùng, không được chép nguyên hướng cập nhật của bài trước.

### Ví dụ hướng đơn điệu

| Câu hỏi quyết định | Khi tham số tăng | Dạng thường gặp |
|---|---|---|
| Có thể hoàn thành trong thời gian không quá `T`? | Thêm thời gian thường không khó hơn | Sai rồi đúng |
| Có thể chứa mọi phần trong sức chứa `C`? | Sức chứa lớn hơn thường không khó hơn | Sai rồi đúng |
| Có thể chọn các vị trí cách nhau ít nhất `d`? | Khoảng cách bắt buộc lớn hơn thường khó hơn | Đúng rồi sai |
| Cắt ở độ cao `h` còn thu được đủ nguyên liệu? | Độ cao lớn hơn thường thu được ít hơn | Đúng rồi sai |

Từ “thường” nhắc rằng phải đọc chính xác ràng buộc. Nếu thay “không quá” thành “đúng bằng”, hoặc thay đổi thêm một điều kiện theo tham số, quan hệ bao hàm giữa các tập nghiệm cần được chứng minh lại.

## 2. Hai chứng minh không được gộp làm một

Gọi `P(x)` là tính khả thi theo toán học, `can(x)` là hàm đã cài đặt.

Cần hai điều:

1. **Đúng câu hỏi:** `can(x)` trả đúng khi và chỉ khi `P(x)` đúng.
2. **Đơn điệu:** `P(x)` có hướng đơn điệu cần cho phép tìm kiếm.

Một hàm luôn trả `true` là đơn điệu nhưng có thể sai đặc tả. Một thuật toán tham lam có thể trả một dãy sai rồi đúng rất đẹp nhưng vẫn tìm một ngưỡng lớn hơn tối ưu vì bỏ sót nghiệm khả thi.

Ngược lại, một hàm trả đúng cho một câu hỏi không đơn điệu cũng không đủ để dùng tìm kiếm nhị phân.

### Hai chiều của tính đúng checker

- Nếu `can(x)` trả `true`, cần có một nghiệm hợp lệ: tránh chấp nhận sai.
- Nếu có nghiệm hợp lệ, `can(x)` phải trả `true`: tránh bỏ sót do cách thử chưa đủ mạnh.

Một bản chỉ thử vài cách rồi không thấy nghiệm chưa được phép trả `false` cho câu hỏi tồn tại, trừ khi có chứng minh những cách thử đó bao phủ hoặc đại diện đủ.

## 3. Bài toán minh họa: chia dãy thành các nhóm liên tiếp

Cho dãy trọng lượng nguyên dương:

```text
w[0], w[1], ..., w[n - 1]
```

Cần chia toàn bộ dãy thành **không quá `D` nhóm không rỗng, liên tiếp**, giữ nguyên thứ tự. Mỗi phần tử thuộc đúng một nhóm. Chi phí một nhóm là tổng trọng lượng của nó.

Tìm sức chứa nguyên nhỏ nhất `C` sao cho tổng của mỗi nhóm không vượt `C`.

Giới hạn minh họa:

```text
1 ≤ n ≤ 200000
1 ≤ D ≤ n
1 ≤ w[i] ≤ 10⁹
```

Ví dụ:

```text
weights = [7,2,5,10,8]
D = 2
```

Một cách chia có chi phí lớn nhất `18` là:

```text
[7,2,5] có tổng 14
[10,8]  có tổng 18
```

Cần chứng minh không thể dùng sức chứa nhỏ hơn `18`, không chỉ tìm một cách chia đạt nó.

## 4. Phát biểu predicate và chứng minh đơn điệu

Đặt:

> `P(C)`: tồn tại cách chia đúng thứ tự thành không quá `D` nhóm không rỗng, mỗi nhóm có tổng không vượt `C`.

Nếu `P(C)` đúng, giữ nguyên cách chia đó khi đổi sang sức chứa `C' ≥ C`. Mọi tổng nhóm vẫn không vượt `C'`, số nhóm và thứ tự không đổi. Vì vậy `P(C')` cũng đúng.

Đây là chứng minh đơn điệu dựa trên việc tập nghiệm khả thi chỉ mở rộng khi sức chứa tăng. Nó chưa sử dụng hoặc chứng minh một thuật toán tham lam cụ thể nào.

Với ví dụ:

| `C` | Cách quét tham lam có bao nhiêu nhóm? | Khả thi với `D = 2`? |
|---:|---:|---|
| 10 | 4 | Không |
| 14 | 3 | Không |
| 17 | 3 | Không |
| 18 | 2 | Có |
| 20 | 2 | Có |
| 32 | 1 | Có |

Phần tiếp theo sẽ chứng minh cách quét này tính được số nhóm ít nhất cho mỗi sức chứa. Sau đó bảng mới được dùng như minh họa kết luận tính khả thi, không phải một chứng minh bằng vài ví dụ.

## 5. Xây checker tham lam cho một sức chứa cố định

Với `C` đã cho:

1. Bắt đầu nhóm đầu tiên với tổng `0`.
2. Xét phần tử theo thứ tự.
3. Nếu thêm phần tử hiện tại vẫn không vượt `C`, thêm vào nhóm.
4. Nếu sẽ vượt `C`, kết thúc nhóm hiện tại và mở nhóm mới chứa phần tử đó.
5. Nếu một phần tử riêng đã lớn hơn `C`, không thể xếp nó vào nhóm nào.
6. Nếu số nhóm đã vượt `D`, trả `false`; nếu xử lý hết mà không vượt, trả `true`.

```cpp
bool can_partition(
    const vector<long long>& weights,
    int maximum_groups,
    long long capacity
) {
    int groups = 1;
    long long load = 0;

    for (long long weight : weights) {
        if (weight > capacity) return false;

        if (load + weight > capacity) {
            ++groups;
            load = weight;
            if (groups > maximum_groups) return false;
        } else {
            load += weight;
        }
    }
    return true;
}
```

Hàm giả sử dãy không rỗng và số nhóm cho phép dương, đúng theo đặc tả. Các biến `groups`, `load` được tạo lại ở mỗi lần gọi, nên kết quả không phụ thuộc ngưỡng đã thử trước đó.

### Vì sao phải kiểm tra một phần tử quá sức chứa?

Nếu chỉ mở nhóm mới rồi đặt `load = weight`, một nhóm có thể chứa riêng một phần tử vượt sức chứa. Khi số nhóm chưa quá `D`, checker có thể chấp nhận một cấu hình không hợp lệ.

Trong toàn bộ lời giải có cận dưới là phần tử lớn nhất, nhánh này có thể không được kích hoạt, nhưng giữ nó giúp hợp đồng `can_partition(C)` đúng khi tự kiểm tra cả các ngưỡng thấp hơn.

## 6. Chứng minh checker tham lam trả đúng

### 6.1. Trả `true` thì có nghiệm

Hàm tạo các nhóm liên tiếp theo đúng thứ tự. Mỗi phần tử chỉ được thêm nếu tổng không vượt sức chứa, hoặc được đưa vào nhóm mới sau khi đã kiểm tra nó tự không vượt sức chứa.

Nếu hoàn tất với không quá `D` nhóm, chính các nhóm đó là một nghiệm hợp lệ. Đây là chiều không chấp nhận sai.

### 6.2. Tham lam không cần nhiều nhóm hơn một cách chia hợp lệ khác

Với sức chứa cố định, gọi `G_t` là vị trí cuối cùng đã phủ sau `t` nhóm tham lam. Lấy một cách chia hợp lệ bất kỳ, gọi `A_t` là vị trí cuối sau `t` nhóm của cách đó.

Ta chứng minh sau cùng số nhóm, tham lam đi được ít nhất xa bằng cách chia kia:

```text
G_t ≥ A_t
```

**Nhóm đầu.** Tham lam lấy tiền tố dài nhất có tổng không vượt `C`. Nhóm đầu của cách chia khác cũng là một tiền tố thỏa điều kiện, nên không thể kết thúc xa hơn tham lam.

**Bước tiếp theo.** Giả sử `G_(t-1) ≥ A_(t-1)`.

- Nếu tham lam đã tới ít nhất `A_t`, điều cần chứng minh hiển nhiên đúng.
- Nếu chưa tới `A_t`, đoạn từ ngay sau `G_(t-1)` đến `A_t` là một hậu tố của nhóm thứ `t` trong cách chia kia.

Mọi trọng lượng đều dương, nên bỏ bớt một phần đầu của nhóm không làm tổng tăng. Đoạn hậu tố đó vẫn có tổng không vượt `C`. Nhóm tham lam thứ `t` có thể đi ít nhất đến `A_t`, vì nó luôn lấy xa nhất có thể.

Theo quy nạp, tính chất đúng cho mọi số nhóm cần xét.

Nếu có một cách chia phủ hết dãy bằng không quá `D` nhóm, tham lam cũng phủ hết bằng không quá số nhóm đó. Vì thế khi tham lam buộc dùng hơn `D`, không tồn tại cách chia hợp lệ trong giới hạn `D`.

Đây là chiều không bỏ sót tính khả thi.

### 6.3. Vì sao trả `false` sớm khi quá số nhóm là an toàn?

Sau khi đã mở nhóm thứ `D + 1`, các phần tử còn lại không thể làm số nhóm đang cần giảm theo quy tắc và các trọng lượng dương. Kết hợp tính ít nhóm nhất vừa chứng minh, tiếp tục quét không thể biến ngưỡng đó thành khả thi.

Trả sớm dựa trên một chứng minh về phần việc còn lại, không chỉ nhằm tiết kiệm vài bước.

## 7. Điều gì xảy ra khi thay “không quá” bằng “đúng bằng”?

Không nên trả `groups == D` từ checker tham lam rồi dùng như predicate sai–đúng.

Trong ví dụ `[7,2,5,10,8]`, `D = 2`:

- `C = 17`: tham lam cần ba nhóm, điều kiện bằng hai sai.
- `C = 18`: tham lam dùng hai nhóm, điều kiện đúng.
- `C = 32`: tham lam dùng một nhóm, điều kiện lại sai.

Dãy kết quả có dạng sai–đúng–sai, không phù hợp tìm điểm đúng đầu tiên.

### Nếu đề thật sự đòi đúng `D` nhóm không rỗng

Với các giả thiết hiện tại `D ≤ n` và trọng lượng dương, có cách dùng không quá `D` nhóm thì cũng có thể tách một số nhóm để được đúng `D` nhóm. Mỗi lần tách một nhóm có ít nhất hai phần tử, hai tổng mới không lớn hơn tổng cũ. Khi còn ít hơn `D` nhóm và `D ≤ n`, vẫn có một nhóm có thể tách.

Do đó, **tồn tại** cách chia đúng `D` nhóm tương đương với việc số nhóm tối thiểu không quá `D`, trong miền này. Checker `groups <= D` vẫn trả lời được tính tồn tại; checker `groups == D` đang hỏi một câu khác về chính cách chia tham lam.

Đây là ví dụ quan trọng: số nhóm của một nghiệm mà thuật toán dựng ra không đồng nhất với mọi số nhóm có thể có trong toàn không gian nghiệm.

Nếu đề bổ sung ràng buộc mỗi nhóm có số phần tử tối thiểu hoặc một luật riêng, phép tách có thể không còn hợp lệ và cần chứng minh lại.

## 8. Cận tìm kiếm và bất biến của vòng nhị phân

Với trọng lượng dương:

```text
lower = max(weights)
upper = sum(weights)
```

- Mỗi phần tử phải thuộc một nhóm, nên sức chứa nhỏ hơn phần tử lớn nhất không thể khả thi.
- Gom toàn bộ thành một nhóm có tổng `upper`, hợp lệ vì `D ≥ 1`.

Vì vậy đáp án tồn tại và nằm trong khoảng đóng `[lower,upper]`.

Dùng khung tìm điểm đúng đầu tiên:

```cpp
while (lower < upper) {
    long long middle = lower + (upper - lower) / 2;
    if (can_partition(weights, D, middle)) {
        upper = middle;
    } else {
        lower = middle + 1;
    }
}
```

Bất biến là đáp án tối ưu luôn nằm trong `[lower,upper]`, và đầu phải là một ngưỡng khả thi.

- Nếu `middle` khả thi, điểm đúng đầu tiên không lớn hơn nó; giữ nửa trái gồm cả `middle`.
- Nếu `middle` không khả thi, tính đơn điệu cho biết mọi ngưỡng không lớn hơn nó cũng không khả thi; giữ từ `middle + 1`.

Mỗi bước làm khoảng ngắn hơn. Khi hai đầu bằng nhau, vị trí duy nhất còn lại là đáp án.

Không trộn khung này với một mẫu dùng biên ảo “trái chắc sai, phải chắc đúng” rồi giữ nguyên điều kiện dừng. Các mẫu có bất biến khác nhau và cần cách cập nhật tương ứng.

## 9. Lời giải C++17 hoàn chỉnh

Đầu vào gồm `n`, `D`, sau đó là `n` trọng lượng theo giới hạn đã nêu. Đầu ra là sức chứa nhỏ nhất.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

bool can_partition(
    const vector<long long>& weights,
    int maximum_groups,
    long long capacity
) {
    int groups = 1;
    long long load = 0;

    for (long long weight : weights) {
        if (weight > capacity) return false;
        if (load + weight > capacity) {
            ++groups;
            load = weight;
            if (groups > maximum_groups) return false;
        } else {
            load += weight;
        }
    }
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, D;
    cin >> n >> D;
    vector<long long> weights(n);

    long long lower = 0;
    long long upper = 0;
    for (long long& weight : weights) {
        cin >> weight;
        lower = max(lower, weight);
        upper += weight;
    }

    while (lower < upper) {
        long long middle = lower + (upper - lower) / 2;
        if (can_partition(weights, D, middle)) {
            upper = middle;
        } else {
            lower = middle + 1;
        }
    }

    cout << lower << '\n';
}
```

Ví dụ:

```text
5 2
7 2 5 10 8
```

Đầu ra:

```text
18
```

Mỗi lần kiểm tra mất `O(n)` trong trường hợp xấu nhất và bộ nhớ phụ hằng số. Số lần kiểm tra tăng logarithm theo độ rộng khoảng số nguyên. Một cận biểu diễn tổng thời gian là:

```text
O(n · (1 + log(sum(weights) + 1)))
```

Mảng đầu vào cần `O(n)` bộ nhớ. Không cần sao chép mảng ở mỗi lần gọi checker.

Theo giới hạn, tổng không vượt `2 · 10¹⁴`, nên `long long` đủ chứa tổng, cận, điểm giữa và `load + weight`. Nếu đổi giới hạn, phải kiểm tra lại các phép cộng đó. Công thức điểm giữa tránh cộng trực tiếp hai cận, với các giả thiết miền đã nêu.

## 10. Vì sao giả thiết trọng lượng dương quan trọng?

Tính đơn điệu theo sức chứa của câu hỏi tồn tại vẫn có một lập luận bao hàm rộng: một cách chia có các tổng không vượt `C` vẫn thỏa ngưỡng lớn hơn. Nhưng **checker tham lam và các cận cụ thể** còn dựa vào dấu trọng lượng.

Nếu cho giá trị âm và chỉ kiểm tra tổng cả nhóm, ví dụ:

```text
weights = [6,-1]
D = 1
C = 5
```

Một nhóm chứa cả hai có tổng `5`, nên khả thi theo phiên bản đã mở rộng. Checker cũ thấy phần tử `6 > 5` rồi từ chối. Cận dưới `max(weights) = 6` cũng không còn đúng cho mô hình tổng nhóm này.

Điều đó không bác bỏ lời giải cho trọng lượng dương; ca có số âm nằm ngoài miền đã chứng minh. Nó chỉ ra phần nào phải thiết kế lại nếu đặc tả thay đổi.

Đừng sửa checker bằng cách bỏ điều kiện phần tử quá lớn rồi giữ nguyên mọi chứng minh. Việc mở nhóm khi tổng tạm vượt ngưỡng cũng có thể sai khi phần sau được phép kéo tổng xuống. Cần một thuật toán kiểm tra phù hợp với miền mới.

## 11. Những mẫu predicate khác và chiều tìm kiếm

### 11.1. Tối đa khoảng cách tối thiểu

Cho các vị trí đã sắp, cần chọn một số điểm sao cho khoảng cách giữa các điểm được chọn liên tiếp ít nhất `d`.

Nếu chọn được với `d`, cùng tập điểm cũng thỏa mọi `d' ≤ d`. Tính khả thi có dạng đúng rồi sai. Muốn tối đa `d`, tìm điểm đúng cuối cùng.

Checker tham lam thường chọn điểm sớm nhất có thể sau điểm đã chọn trước. Tính đúng của cách chọn vẫn cần một lập luận riêng, chẳng hạn nó không đẩy vị trí đã chọn thứ `k` về bên phải hơn một lời giải khả thi khác. Không suy ra tính đúng chỉ từ tính đơn điệu của câu hỏi.

### 11.2. Chiều cao cắt nguyên liệu

Với độ dài không âm `length[i]`, lượng thu được ở ngưỡng `h` là:

```text
collected(h) = tổng max(0, length[i] - h)
```

Khi `h` tăng, từng số hạng không tăng, nên tổng không tăng. Predicate `collected(h) >= required` có dạng đúng rồi sai nếu miền và yêu cầu bảo đảm phù hợp.

Có thể trả `true` sớm khi tổng đã đủ nếu mọi phần đóng góp chưa xét đều không âm. Nếu các số hạng được phép âm trong một công thức khác, cùng cách trả sớm chưa chắc an toàn.

Những ví dụ này cho thấy phải viết câu hỏi trước rồi mới chọn khung nhị phân, không chọn khung trước và cố ép một hàm vào đó.

## 12. Giữ checker nhất quán qua các lần gọi

Tìm kiếm nhị phân không gọi các ngưỡng theo thứ tự tăng dần. Vì vậy `can(x)` cần trả đúng cho `x` bất kể ngưỡng trước đó là gì, trừ khi bạn có một cơ chế tái sử dụng trạng thái đã chứng minh riêng.

Các lỗi thường gặp:

- Bộ đếm số nhóm là biến toàn cục nhưng không đặt lại.
- Mảng đánh dấu của một lần thử còn ảnh hưởng lần sau.
- Sắp hoặc xóa dữ liệu đầu vào trong checker mà các lần sau vẫn cần trạng thái gốc.
- Giữ một con trỏ chỉ tiến qua nhiều lần gọi dù ngưỡng sau có thể nhỏ hơn.
- Bộ nhớ đệm dùng khóa chưa chứa đủ thông tin như ngưỡng và dữ liệu hiện tại.

Một cách kiểm tra đơn giản là gọi trên cùng dữ liệu:

```text
can(18), can(17), can(18), can(32), can(17)
```

Với ví dụ đang dùng, phải nhận:

```text
true, false, true, true, false
```

Lặp một ngưỡng sau những ngưỡng khác phải giữ kết quả. Nếu không, checker đang phụ thuộc lịch sử không thuộc ý nghĩa của bài toán.

## 13. Kiểm thử đơn điệu và tính đúng bằng vét cạn

Hai loại kiểm tra cần được thực hiện riêng.

### 13.1. Kiểm tra dạng đơn điệu

Trên một ca nhỏ, gọi mọi sức chứa trong một khoảng đủ bao đáp án. Sau khi đã thấy `true`, không được gặp lại `false` cho predicate sai–đúng.

Kiểm tra này phát hiện lỗi `groups == D` hoặc một số lỗi trạng thái. Nhưng hàm luôn sai hoặc luôn đúng vẫn có thể vượt qua, nên chưa xác nhận tính khả thi.

### 13.2. Oracle duyệt mọi điểm cắt

Với `n` nhỏ, có `n - 1` khe giữa hai phần tử. Mỗi mặt nạ khe xác định một cách chia thành các nhóm liên tiếp không rỗng.

Oracle sau lấy chi phí nhóm lớn nhất nhỏ nhất trong những cách chia có không quá `D` nhóm:

```python
def minimum_capacity_bruteforce(weights, maximum_groups):
    n = len(weights)
    best = sum(weights)

    for cut_mask in range(1 << (n - 1)):
        groups = 1
        current_sum = weights[0]
        largest_sum = 0

        for index in range(n - 1):
            if cut_mask & (1 << index):
                largest_sum = max(largest_sum, current_sum)
                groups += 1
                current_sum = 0
            current_sum += weights[index + 1]

        largest_sum = max(largest_sum, current_sum)
        if groups <= maximum_groups:
            best = min(best, largest_sum)
    return best
```

Hàm giả sử đúng miền `n ≥ 1`, trọng lượng dương và `D ≥ 1`. Thời gian `O(n·2ⁿ)` theo một cận thuận tiện, phù hợp `n` nhỏ, không phải bản để chạy ở `200000`.

Sau khi có `optimal` từ oracle, với mỗi ngưỡng nguyên `C` trong miền kiểm tra:

```text
can(C) phải bằng (C >= optimal)
```

Đẳng thức này kiểm tra cả hướng đơn điệu lẫn đúng điểm chuyển. Chạy thêm bản tìm kiếm nhị phân rồi so kết quả cuối với `optimal` để kiểm tra khung tìm kiếm.

### 13.3. Các ca biên cần có

| Ca | Đáp án hoặc điều cần kiểm tra |
|---|---|
| Một phần tử | Đáp án bằng trọng lượng đó |
| `D = 1` | Đáp án bằng tổng toàn dãy |
| `D = n` | Đáp án bằng phần tử lớn nhất |
| Mọi trọng lượng bằng nhau | Số phần tử mỗi nhóm và dấu bằng sức chứa |
| Tổng nhóm đúng bằng `C` | Không mở nhóm sớm với điều kiện `>=` sai |
| `C` nhỏ hơn phần tử lớn nhất | Checker trả `false` |
| Trọng lượng lớn | Tổng và `load + weight` dùng kiểu đủ rộng |
| Gọi ngưỡng theo thứ tự lộn xộn | Không rò rỉ trạng thái giữa các lần thử |

Nếu có bất đồng, lưu dãy, `D`, ngưỡng đầu tiên sai, kết quả oracle và cách chia làm nhân chứng. Một ngưỡng cụ thể giúp phân biệt lỗi checker với lỗi cập nhật cận.

## 14. Những giả định và phép sửa dễ gây sai

### “Tôi thử một cách chia và thất bại nên không có nghiệm”

Đây là bỏ sót tính khả thi trừ khi chứng minh cách chia thử đại diện đủ. Với checker tham lam, lập luận đi xa nhất ở mỗi nhóm là phần bảo đảm này.

### “Có `max` hoặc `min` nên chắc là đơn điệu”

Công thức có các toán tử đó chưa đủ. Phải kiểm tra toàn bộ sự phụ thuộc vào tham số và mọi ràng buộc khác.

### “Mọi giá trị từ `0` đến `10¹⁸` đều là cận tìm kiếm hợp lệ”

Một cận lớn tùy ý có thể làm phép tính trung gian tràn, hoặc chưa bảo đảm có nghiệm trong miền. Nên suy ra cận từ dữ liệu và chứng minh đầu cần biết là khả thi.

### “Tìm kiếm nhị phân sẽ tự xử lý trường hợp không có đáp án”

Nếu khung giả sử đầu phải khả thi nhưng thực tế không có ngưỡng nào thỏa, nó có thể trả một giá trị mà không báo vô nghiệm. Cần kiểm tra tồn tại hoặc có cách xử lý riêng khi bài cho phép không có nghiệm.

### “Đếm đúng số nhóm tham lam là đúng câu hỏi đúng `D` nhóm”

Một cách chia tham lam dùng ít nhóm hơn không loại trừ cách chia khác dùng nhiều hơn bằng tách nhóm. Phải phân biệt trạng thái của một nghiệm với tính tồn tại của mọi nghiệm.

### “Chỉ thêm epsilon là giải quyết số thực”

Nếu tham số và checker dùng số thực, còn có sai số, cách dừng và miền chính xác mà đề yêu cầu. Một ngưỡng tùy ý thêm vào so sánh có thể đổi câu hỏi; cần phân tích riêng thay vì chép điều kiện của bài số nguyên.

## 15. Bài tập tự luyện

### Bài 1 — Đơn điệu theo bao hàm nghiệm

Hãy chứng minh nếu chia được với sức chứa `C` thì chia được với mọi sức chứa lớn hơn, mà không nhắc tới mã tham lam.

### Bài 2 — Lần theo checker

Với `[7,2,5,10,8]`, `D = 2`, hãy viết các nhóm tham lam ở `C = 17` và `C = 18`. Vì sao một ca bị từ chối và ca kia được chấp nhận?

### Bài 3 — Dấu bằng trong tổng nhóm

Với `[2,3]`, sức chứa `5`, điều kiện mở nhóm là `load + weight > capacity` hay `>= capacity`? Điều kiện sai làm gì với một nhóm có tổng đúng sức chứa?

### Bài 4 — Predicate sai câu hỏi

Vì sao trả `groups == D` có thể tạo sai–đúng–sai? Dùng ba ngưỡng `17`, `18`, `32` của ví dụ. Nếu thật sự cần đúng `D` nhóm trong miền đã nêu, tại sao `groups <= D` vẫn kiểm tra được tồn tại?

### Bài 5 — Trạng thái không độc lập

Một checker giữ `groups` là biến toàn cục và chỉ khởi tạo một lần trước vòng nhị phân. Vì sao gọi ngưỡng `18` hai lần có thể cho kết quả khác? Hợp đồng nào đã bị vi phạm?

### Bài 6 — Ngoài giả thiết về dấu

Với `[6,-1]`, `D = 1`, sức chứa `5`, nếu cho phép trọng lượng âm và chỉ xét tổng cả nhóm, cách chia nào hợp lệ? Hai phần nào của lời giải trọng lượng dương không còn đúng?

### Bài 7 — Kiểm tra đơn điệu chưa đủ

Một hàm luôn trả `true` vượt qua phép kiểm tra không có lần `false` sau `true`. Vì sao vẫn sai? Cần thêm loại đối chiếu nào để xác định điểm chuyển đúng?

## 16. Gợi ý tự đối chiếu

**Bài 1.** Giữ nguyên cách chia. Mọi tổng nhóm không vượt `C` cũng không vượt ngưỡng lớn hơn; các ràng buộc khác không đổi.

**Bài 2.** Với `17`, nhóm là `[7,2,5]`, `[10]`, `[8]`, cần ba nhóm. Với `18`, nhóm là `[7,2,5]`, `[10,8]`, chỉ cần hai. Tính ít nhóm nhất của tham lam cho phép dùng các kết quả này làm quyết định tồn tại.

**Bài 3.** Dùng `>`. Tổng đúng `5` vẫn hợp lệ và không cần mở nhóm mới. Dùng `>=` mở nhóm quá sớm, có thể làm checker bỏ sót một ngưỡng khả thi.

**Bài 4.** Số nhóm lần lượt là `3`, `2`, `1`, nên so bằng `2` cho sai–đúng–sai. Với trọng lượng dương và `D ≤ n`, một cách dùng ít hơn `D` nhóm có thể được tách thêm tới đúng `D` mà không tăng tổng nhóm lớn nhất.

**Bài 5.** Các lần gọi cộng tiếp số nhóm của lần trước thay vì bắt đầu từ trạng thái của cùng một bài kiểm tra độc lập. `can(C)` không còn là hàm của dữ liệu và ngưỡng hiện tại như đặc tả.

**Bài 6.** Gom cả hai có tổng `5`. Cận dưới bằng phần tử lớn nhất và điều kiện loại ngay một phần tử vượt sức chứa không còn hợp lệ cho mô hình mở rộng. Chứng minh tham lam dựa vào tổng không giảm khi mở rộng cũng cần thiết kế lại.

**Bài 7.** Một hàm hằng đúng là đơn điệu nhưng có thể chấp nhận ngưỡng bất khả thi. Cần đối chiếu tính khả thi hoặc đáp án tối ưu với oracle vét cạn trên miền nhỏ, đồng thời chứng minh hai chiều của checker.

## 17. Danh sách tự kiểm tra trước khi dùng tìm kiếm nhị phân trên đáp án

1. Predicate đã là một câu hỏi tồn tại hoặc một khẳng định có ý nghĩa chính xác chưa?
2. Hướng đơn điệu đã được chứng minh từ ràng buộc, không chỉ từ vài ca thử chưa?
3. Checker có cả chứng minh không chấp nhận sai và không bỏ sót không?
4. Những giả thiết về dấu, thứ tự, số nhóm và khả năng tách có được phát biểu rõ không?
5. Mọi lần gọi có trạng thái khởi tạo độc lập theo hợp đồng không?
6. Cận tìm kiếm có bao đáp án và đầu cần biết có thực sự khả thi không?
7. Khung cập nhật khớp điểm đúng đầu tiên hoặc cuối cùng đang tìm không?
8. Kiểu số chứa được cận, điểm giữa và mọi phép tính trong checker không?
9. Đã kiểm tra ngưỡng sát điểm chuyển, dấu bằng và oracle trên miền nhỏ chưa?
10. Tổng chi phí mỗi lần kiểm tra nhân số lần kiểm tra có phù hợp giới hạn không?

Thiết kế predicate đúng cần nhiều hơn một hàm có dạng trả `bool`. Khi câu hỏi, tính đơn điệu và thuật toán trả lời được chứng minh riêng rồi ghép lại bằng bất biến tìm kiếm, lời giải trở nên dễ kiểm tra và dễ khoanh vùng lỗi hơn.