# Tính tổng tiền tố và truy vấn đoạn một chiều

Khi phải trả lời nhiều câu hỏi về tổng của các đoạn trên cùng một mảng, cộng lại từng phần tử cho mỗi truy vấn có thể lặp rất nhiều công việc. **Tổng tiền tố** lưu trước tổng của từng phần đầu mảng, để một tổng đoạn được tính bằng hiệu của hai giá trị đã biết.

Kỹ thuật này đặc biệt phù hợp khi mảng không thay đổi giữa các truy vấn. Phần khó trong cài đặt thường là ý nghĩa chỉ số, phần tử đầu, đầu mút đoạn và kiểu số của tổng, thay vì chính phép cộng.

Sau bài học, bạn cần có khả năng:

- Định nghĩa tổng tiền tố theo số phần tử đã lấy.
- Chứng minh công thức tổng đoạn và dùng đúng quy ước chỉ số.
- Cài đặt xử lý nhiều truy vấn trong `O(n + q)` thời gian.
- Kiểm tra tổng và phép cộng trung gian có nằm trong kiểu số không.
- Mở rộng sang đếm hoặc các đại lượng cộng dồn khác.
- Nhận ra khi nào dữ liệu cập nhật làm bảng tiền tố cũ không còn đúng.

## 1. Từ cộng trực tiếp đến tiền xử lý

Cho mảng `a` có `n` phần tử. Một truy vấn hỏi tổng trên đoạn liên tiếp từ vị trí `L` đến `R`, tính cả hai đầu.

Nếu dùng chỉ số từ `1`, cách trực tiếp làm:

```text
answer = 0
for i = L..R:
    answer += a[i]
```

Một truy vấn mất `O(R - L + 1)`, trong trường hợp xấu nhất là `O(n)`. Với `q` truy vấn dài, tổng công việc có thể là `O(nq)`.

Ví dụ `n = q = 200000`, nếu mọi truy vấn đều hỏi toàn mảng, mô hình trực tiếp phải cộng `40000000000` phần tử qua các truy vấn. Đây là số lượt cộng theo cấu trúc vòng lặp, không phải một số đo thời gian cụ thể.

Nếu mảng giữ nguyên, có thể dành `O(n)` công việc một lần để mọi truy vấn sau chỉ cần hai lần đọc bảng và một phép trừ.

## 2. Định nghĩa tiền tố theo số phần tử

Trong mã, lưu mảng theo chỉ số không gốc:

```text
a[0], a[1], ..., a[n - 1]
```

Định nghĩa:

> `prefix[k]` là tổng của đúng `k` phần tử đầu mảng.

Cụ thể:

```text
prefix[0] = 0
prefix[1] = a[0]
prefix[2] = a[0] + a[1]
...
prefix[n] = a[0] + ... + a[n - 1]
```

Công thức xây:

```text
prefix[i + 1] = prefix[i] + a[i], với 0 ≤ i < n
```

Cần `n + 1` ô, có chỉ số hợp lệ từ `0` đến `n`. Ô `prefix[0]` biểu diễn tiền tố rỗng, giúp các truy vấn bắt đầu ở phần tử đầu dùng cùng một công thức.

`prefix[n]` hợp lệ vì mảng tiền tố có `n + 1` phần tử. Điều đó không làm `a[n]` hợp lệ nếu mảng dữ liệu chỉ có `n` phần tử.

### Ví dụ

```text
a = [6,-4,3,0,-2,5]
```

| Số phần tử đã lấy `k` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Phần tử vừa thêm | — | 6 | -4 | 3 | 0 | -2 | 5 |
| `prefix[k]` | 0 | 6 | 2 | 5 | 5 | 3 | 8 |

Tổng tiền tố không nhất thiết tăng. Thêm một số âm làm tổng giảm; thêm `0` có thể giữ tổng không đổi. Tính đúng của công thức không cần các phần tử dương.

## 3. Tổng đoạn không gốc, nửa mở

Nếu hàm nhận đoạn `[left,right)` theo chỉ số từ `0`, nó chứa:

```text
a[left], a[left + 1], ..., a[right - 1]
```

Tiền điều kiện:

```text
0 ≤ left ≤ right ≤ n
```

Ta có:

```text
sum(left,right) = prefix[right] - prefix[left]
```

### Chứng minh bằng tách tiền tố

`prefix[right]` gồm hai phần rời nhau:

```text
Tổng trên [0,left)
+
Tổng trên [left,right)
```

Phần đầu chính là `prefix[left]`. Lấy hiệu loại đúng phần trước đoạn cần hỏi, giữ nguyên mọi phần tử trong đoạn.

Công thức đúng cả với số âm vì phép trừ hủy phần đã cộng theo đẳng thức đại số, không dựa vào thứ tự lớn nhỏ.

### Các đầu mút đặc biệt

- `[0,n)` là toàn mảng: `prefix[n] - prefix[0]`.
- `[i,i + 1)` là một phần tử: `prefix[i + 1] - prefix[i]`.
- `[i,i)` là đoạn rỗng: kết quả `0`.

Đoạn rỗng chỉ được dùng khi giao diện hoặc đề cho phép. Nếu đề chỉ có truy vấn không rỗng, không cần tự thêm một kiểu đầu vào khác cho bản nộp.

## 4. Chuyển truy vấn một gốc, đóng hai đầu

Nhiều đề nhập vị trí từ `1` đến `n`, truy vấn `[L,R]` chứa cả hai đầu:

```text
1 ≤ L ≤ R ≤ n
```

Các vị trí này tương ứng khoảng không gốc nửa mở:

```text
[L - 1, R)
```

Vì vậy:

```text
answer(L,R) = prefix[R] - prefix[L - 1]
```

Trong công thức này, `prefix[R]` là tổng `R` phần tử đầu, không phải “tổng đến chỉ số không gốc R”. Ý nghĩa theo số phần tử giúp tránh nhầm một đơn vị.

Với mảng ví dụ:

| Truy vấn một gốc | Phần tử thuộc đoạn | Phép tính | Kết quả |
|---|---|---|---:|
| `[1,1]` | `6` | `prefix[1] - prefix[0]` | 6 |
| `[2,5]` | `-4,3,0,-2` | `prefix[5] - prefix[1] = 3 - 6` | -3 |
| `[6,6]` | `5` | `prefix[6] - prefix[5] = 8 - 3` | 5 |
| `[1,6]` | Toàn mảng | `prefix[6] - prefix[0]` | 8 |

### Một lỗi phổ biến

Dùng:

```text
prefix[R] - prefix[L]
```

cho truy vấn một gốc `[L,R]` sẽ bỏ cả phần tử ở vị trí `L`. Truy vấn một phần tử `[L,L]` khi đó luôn trả `0`, thường là ca nhỏ nhất làm lỗi rõ ràng.

Nếu bạn chọn định nghĩa tiền tố khác, công thức có thể khác. Không lấy công thức từ một định nghĩa rồi dùng với một bảng được xây theo định nghĩa khác.

## 5. Cài đặt C++17 hoàn chỉnh

### 5.1. Đặc tả minh họa

Đầu vào:

```text
n q
n giá trị của mảng
q cặp L R
```

Các truy vấn dùng vị trí từ `1`, đoạn đóng hai đầu. Giới hạn:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
|a[i]| ≤ 10⁹
1 ≤ L ≤ R ≤ n
```

In một tổng nguyên cho mỗi truy vấn.

### 5.2. Mã nguồn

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
    for (int i = 0; i < n; ++i) {
        long long value;
        cin >> value;
        prefix[i + 1] = prefix[i] + value;
    }

    for (int query = 0; query < q; ++query) {
        int L, R;
        cin >> L >> R;
        cout << prefix[R] - prefix[L - 1] << '\n';
    }
}
```

Không cần lưu mảng gốc nếu các bước sau chỉ hỏi tổng đoạn. Mỗi giá trị được đọc rồi cộng ngay vào tiền tố; bảng tiền tố giữ đủ thông tin cho các truy vấn.

Nếu thuật toán còn cần truy cập từng giá trị ban đầu, có thể lưu riêng hoặc khôi phục qua hiệu hai tiền tố liền nhau. Quyết định đó phụ thuộc công việc tiếp theo, không phải yêu cầu bắt buộc của kỹ thuật.

Đọc theo token chấp nhận các số được phân cách bằng khoảng trắng theo định dạng. Không cần tự phân tích từng dòng nếu xuống dòng không mang thêm ý nghĩa.

### 5.3. Ca tự chạy

Đầu vào:

```text
6 4
6 -4 3 0 -2 5
1 1
2 5
6 6
1 6
```

Đầu ra:

```text
6
-3
5
8
```

Các kết quả được suy ra trong bảng trước; đây là ca minh họa để tự kiểm tra, không phải một báo cáo đã chạy hoặc chấm trực tuyến.

## 6. Chứng minh cả xây bảng và trả lời truy vấn

### 6.1. Bất biến xây bảng

Sau khi đã xử lý đúng `k` phần tử đầu:

```text
prefix[j] bằng tổng j phần tử đầu,
với mọi 0 ≤ j ≤ k
```

**Khởi tạo.** Chưa xử lý phần tử nào, `prefix[0] = 0` đúng với tổng rỗng.

**Duy trì.** Giả sử các giá trị tới `prefix[k]` đúng. Phần tử mới là `a[k]`. Gán:

```text
prefix[k + 1] = prefix[k] + a[k]
```

tạo đúng tổng `k + 1` phần tử đầu; các ô trước không đổi.

**Kết thúc.** Sau `n` bước, mọi ô `0..n` đều đúng.

### 6.2. Truy vấn

Một đoạn một gốc `[L,R]` là phần còn lại của `R` phần tử đầu sau khi bỏ `L - 1` phần tử đầu. Vì bảng đúng, hiệu `prefix[R] - prefix[L - 1]` đúng tổng cần hỏi.

Hai vòng lặp có số lần hữu hạn theo `n`, `q`, nên chương trình dừng. Chứng minh về số nguyên chính xác áp dụng cho mã khi kiểu dữ liệu chứa được mọi phép tính liên quan.

## 7. Kiểu số: kiểm tra cả giá trị trung gian

Theo giới hạn:

```text
|Tổng một tiền tố hoặc một đoạn|
    ≤ n · 10⁹
    ≤ 200000000000000
```

Số này vượt miền số nguyên có dấu 32 bit, nên `int` không đủ cho mọi tổng. Mã dùng `long long` cho `prefix` và giá trị đang cộng.

Ví dụ ba phần tử đều bằng `1000000000` có tổng `3000000000`. Chỉ ba phần tử đã đủ làm lộ lỗi 32 bit; không cần một ca rất dài.

### Biến đích rộng không làm biểu thức cũ rộng lên

```cpp
int x = 1000000000;
int y = 1000000000;
int z = 1000000000;
long long total = x + y + z;
```

Phép cộng theo các toán hạng `int` có thể tràn trước khi gán. Có thể làm biểu thức rộng ngay từ đầu:

```cpp
long long total = 1LL * x + y + z;
```

Trong mã tiền tố, toán hạng `prefix[i]` và `value` đã là `long long`, phù hợp với cận đã chứng minh.

Khi thay giới hạn, xem lại cả tổng, hiệu và những đại lượng biến đổi trước khi cộng. Chẳng hạn tiền tố của bình phương cần cận theo `n · max(a[i]²)`, có thể lớn hơn rất nhiều tổng thường. Không tự dùng cùng kiểu chỉ vì cả hai đều gọi là tiền tố.

## 8. Thời gian và bộ nhớ

- Xây `n + 1` giá trị tiền tố: `O(n)`.
- Một truy vấn: `O(1)`.
- `q` truy vấn: `O(q)`.
- Tổng: `O(n + q)` thời gian và `O(n)` bộ nhớ cho bảng.

Cách trực tiếp tốn theo tổng độ dài các đoạn hỏi, có thể là `O(nq)`. Cách tiền tố dành một lượng bộ nhớ tuyến tính để loại công việc cộng lặp.

Một truy vấn sau khi bảng đã có có thể trả lời ngay, không cần biết các truy vấn phía sau. Vì vậy, “mảng tĩnh” không có nghĩa bắt buộc biết toàn bộ truy vấn trước khi xử lý. Tĩnh ở đây nói rằng giá trị mảng không đổi giữa các câu hỏi.

Nếu chỉ có một truy vấn và không cần dùng lại dữ liệu, cộng trực tiếp có thể đã đủ. Chọn kỹ thuật theo số truy vấn và các yêu cầu liên quan, thay vì luôn tạo thêm bảng không cần thiết.

## 9. Một giao diện Python rõ quy ước

```python
def build_prefix(values):
    prefix = [0] * (len(values) + 1)
    for index, value in enumerate(values):
        prefix[index + 1] = prefix[index] + value
    return prefix


def sum_half_open(prefix, left, right):
    n = len(prefix) - 1
    if not (0 <= left <= right <= n):
        raise IndexError("invalid half-open range")
    return prefix[right] - prefix[left]


def sum_one_based_closed(prefix, left, right):
    n = len(prefix) - 1
    if not (1 <= left <= right <= n):
        raise IndexError("invalid one-based closed range")
    return prefix[right] - prefix[left - 1]
```

Ví dụ sử dụng:

```python
values = [6, -4, 3, 0, -2, 5]
prefix = build_prefix(values)

print(sum_half_open(prefix, 1, 5))          # -3
print(sum_one_based_closed(prefix, 2, 5))   # -3
```

Hai hàm có tên thể hiện hợp đồng khác nhau. Không truyền cùng một cặp đầu mút vào cả hai rồi mong luôn nhận cùng một đoạn.

Python lưu số nguyên theo độ lớn, nên không có cùng giới hạn `int` 32 bit cho các tổng này. Nhưng bộ nhớ và thời gian thực tế vẫn phụ thuộc đối tượng số, danh sách và cách đọc xuất. `O(n)` phần tử trong Python không mặc nhiên dùng đúng bằng số byte của `vector<long long>` trong C++.

Hàm `build_prefix` cũng dùng được với dãy rỗng, tạo `[0]`, còn giao diện truy vấn đóng một gốc không có truy vấn không rỗng hợp lệ trong trường hợp đó. Đặc tả chương trình C++ minh họa vẫn yêu cầu `n ≥ 1`.

## 10. Ứng dụng đếm bằng tiền tố của chỉ báo

Muốn đếm số phần tử thỏa một tính chất trong đoạn, chuyển mỗi phần tử thành:

```text
1 nếu thỏa
0 nếu không thỏa
```

Ví dụ đếm số âm:

```text
negative_prefix[0] = 0
negative_prefix[i + 1]
    = negative_prefix[i] + (a[i] < 0 ? 1 : 0)
```

Số âm trên `[left,right)` là:

```text
negative_prefix[right] - negative_prefix[left]
```

Với dãy `[6,-4,3,0,-2,5]`, đoạn một gốc `[2,5]` có hai số âm là `-4`, `-2`.

Ý nghĩa của ô tiền tố lúc này là số phần tử thỏa tính chất trong tiền tố, không còn là tổng các giá trị gốc. Phép trừ vẫn đúng vì đại lượng đang cộng là các chỉ báo.

Một tính chất cố định có thể được đánh giá trước cho mỗi vị trí. Nếu ngưỡng thay đổi theo từng truy vấn, chẳng hạn đếm số phần tử lớn hơn `x` với `x` khác nhau, một bảng chỉ báo theo một ngưỡng cố định không tự trả lời được mọi `x`.

## 11. Ứng dụng nhiều đại lượng trên cùng đoạn

Có thể xây các bảng độc lập:

- Tổng giá trị.
- Số phần tử thỏa một điều kiện.
- Tổng trọng số hoặc tổng đóng góp đã tính trước ở mỗi vị trí.

Ví dụ, nếu cần trung bình đoạn không rỗng:

```text
average = sum_segment / length_segment
```

Tổng lấy từ tiền tố, độ dài của đoạn đóng một gốc là `R - L + 1`. Nếu cần số thực, thực hiện phép chia đúng kiểu; trong C++, chia hai số nguyên có thể làm mất phần lẻ trước khi gán sang `double`.

Nếu chỉ so hai trung bình, có thể đôi khi dùng phép nhân chéo để tránh chia, nhưng phải kiểm tra dấu mẫu số và cận phép nhân. Hai tổng vốn vừa kiểu không có nghĩa tích với độ dài vẫn vừa cùng kiểu.

Với tiền tố của đóng góp `contribution[i]`, trọng số dùng cho đóng góp phải được xác định theo bài. Nếu đổi gốc chỉ số khi đọc, một công thức như `i·a[i]` có thể đổi ý nghĩa nếu `i` trong đề tính từ `1`.

Mỗi bảng bổ sung dùng thêm bộ nhớ và cần cận riêng cho tổng của nó. Chỉ xây những đại lượng thực sự cần cho truy vấn.

## 12. Vì sao không thể trừ mọi loại tiền tố?

Tổng đoạn dùng hiệu vì có thể hủy phần đầu đã cộng. Không phải mọi phép gộp đều có một phép hủy tương ứng.

### Cực đại tiền tố không cho cực đại đoạn bằng phép trừ

Với:

```text
a = [5,1,4]
```

cực đại của tiền tố dài `1` và dài `3` đều là `5`. Nhưng cực đại đoạn một gốc `[2,3]` là `4`.

Lấy hiệu hai cực đại cho `0`, không phải đáp án. Hai giá trị cực đại tiền tố đã không giữ đủ thông tin để bỏ ảnh hưởng của phần tử `5` nằm trước đoạn.

### Tích tiền tố cần điều kiện khác

Chia hai tích tiền tố có thể gặp số `0`, tràn số hoặc phép chia không phù hợp khi làm theo modulo. Không được chép công thức hiệu tổng sang tích mà không phân tích đại lượng và miền.

### XOR tiền tố có một phép hủy phù hợp

Với XOR trên số nguyên trong miền đã chọn:

```text
xor_prefix[right] XOR xor_prefix[left]
```

có thể loại phần đầu vì mỗi giá trị XOR với chính nó bằng `0`. Đây là một lập luận riêng theo tính chất phép XOR, không phải bằng chứng rằng mọi phép kết hợp đều truy vấn được bằng hai tiền tố.

Khi cần min, max hoặc các phép gộp khác, hãy chọn cấu trúc phù hợp với tính chất và cập nhật của bài, thay vì cố trừ những giá trị không thể hủy.

## 13. Giới hạn của bảng tĩnh khi có cập nhật

Sau khi xây bảng, nếu gán một vị trí mới, các tiền tố có chứa vị trí đó đều thay đổi.

Ví dụ:

```text
Mảng đầu: [2,3,4]
Tiền tố:  [0,2,5,9]
Gán phần tử thứ 2 thành 10
Mảng mới: [2,10,4]
```

Tổng đúng toàn mảng trở thành `16`, nhưng bảng cũ vẫn trả `9`.

Có thể cập nhật lại các ô tiền tố bị ảnh hưởng trong `O(n)` trường hợp xấu nhất. Nếu có nhiều phép gán xen kẽ truy vấn, lợi thế mỗi truy vấn `O(1)` chưa đủ; tổng thời gian cập nhật có thể quá lớn.

Các hướng khác tùy bài:

- Fenwick hoặc cây đoạn cho một số kiểu cập nhật và truy vấn động.
- Mảng hiệu khi nhiều phép cộng đoạn được thực hiện trước rồi mới cần khôi phục kết quả.
- Xây lại tiền tố theo các giai đoạn nếu cấu trúc đề cho phép.

Đây là ranh giới lựa chọn công cụ. Bảng tiền tố đúng cho dữ liệu đã dùng để xây nó, không tự nhận biết mảng gốc đã đổi.

## 14. Kiểm thử bằng phép cộng trực tiếp

Với một mảng nhỏ, tạo mọi cặp `1 ≤ L ≤ R ≤ n`. Với từng cặp:

1. Cộng trực tiếp các phần tử từ vị trí `L` đến `R` vào một biến đủ rộng.
2. Tính bằng tiền tố.
3. So hai giá trị.

Bản trực tiếp có cấu trúc đơn giản, giúp phát hiện lệch chỉ số của bản tối ưu. Không dùng chính cùng công thức tiền tố để tạo “đáp án tham chiếu”, vì hai bản có thể lặp cùng lỗi.

Những ca nên có:

| Ca | Điều cần kiểm tra |
|---|---|
| Một phần tử dương, âm hoặc bằng `0` | Cơ sở và truy vấn `[1,1]` |
| Truy vấn phần tử cuối | Không vượt biên ở `R = n` |
| Truy vấn toàn mảng | Dùng đúng `prefix[n]` và `prefix[0]` |
| Dãy có cả âm lẫn dương | Không giả định tiền tố tăng |
| Nhiều phần tử bằng nhau | Không nhầm truy vấn theo vị trí với theo giá trị |
| Tổng vượt 32 bit | Kiểu của phép cộng và bảng |
| `q = 0` theo miền minh họa | Không tự in một đáp án thừa |
| Nhiều bộ liên tiếp trong bộ thử cục bộ | Bảng và kích thước được tạo lại đúng |

Với ngẫu nhiên, lưu seed và chính mảng cùng truy vấn sai đầu tiên. Nếu lệch, giảm độ dài đoạn hoặc số phần tử để tìm một ca như truy vấn một phần tử, thường giúp thấy công thức sai ngay.

### Ca tải có đáp án công thức

Dãy `200000` phần tử đều bằng `10⁹` có tổng toàn mảng `200000000000000`. Đây là ca hợp lệ kiểm tra kiểu số và tài nguyên theo giới hạn minh họa.

Không cần oracle cộng mọi đoạn trên một ca cực đại. Dùng oracle ở miền nhỏ và các cấu trúc có đáp án biết trước cho kiểm tra tải lớn.

## 15. Khoanh vùng lỗi từ kết quả chấm

Nếu Wrong Answer:

- Xác nhận đề dùng chỉ số từ `0` hay `1`.
- Xác nhận đầu phải có được tính hay không.
- Thử đoạn một phần tử và toàn mảng.
- Kiểm tra tổng bị tràn hoặc chia nguyên nếu có trung bình.
- Xem mảng có cập nhật sau khi xây bảng không.

Nếu Runtime Error:

- Bảng tiền tố có đúng `n + 1` ô chưa?
- Có truy cập `prefix[L - 1]` với một `L` đã bị chuyển sai thành `0` không?
- Có đọc `a[n]` thay vì phần tử cuối `a[n - 1]` không?
- Dữ liệu đầu vào và số truy vấn có được đọc đúng không?

Nếu Time Limit Exceeded:

- Mỗi truy vấn có thực sự chỉ lấy hiệu hay vẫn cộng lại một đoạn?
- Có xây lại toàn bảng trong mỗi truy vấn không?
- Có dùng cập nhật tĩnh cho một bài động nhiều thay đổi không?
- Có flush hoặc in gỡ lỗi quá nhiều không?

Các câu hỏi này là hướng chẩn đoán, không xác định duy nhất nguyên nhân từ nhãn chấm. Cần ca tái tạo và kiểm tra trạng thái thực tế của mã.

## 16. Bài tập tự luyện

### Bài 1 — Xây bảng

Với `[3,-1,4,-2]`, viết toàn bộ mảng tiền tố, bao gồm ô tiền tố rỗng. Dùng nó để trả lời truy vấn một gốc `[2,4]`.

### Bài 2 — Chuyển quy ước

Truy vấn một gốc đóng `[3,5]` tương ứng khoảng không gốc nửa mở nào? Công thức dùng mảng tiền tố theo số phần tử là gì?

### Bài 3 — Công thức lệch một đơn vị

Một bạn dùng `prefix[R] - prefix[L]` cho truy vấn một gốc. Hãy nêu ca chỉ có một phần tử khiến lỗi xuất hiện ngay và giải thích phần tử nào bị bỏ.

### Bài 4 — Kiểu số

Mảng có ba phần tử đều bằng `10⁹`. Đáp án toàn mảng bằng bao nhiêu? Vì sao biến tổng đích là `long long` chưa đủ nếu biểu thức trước khi gán vẫn tính bằng `int`?

### Bài 5 — Đếm số âm

Với `[6,-4,3,0,-2,5]`, xây tiền tố chỉ báo số âm và trả số âm trên `[2,5]` theo chỉ số từ `1`.

### Bài 6 — Dữ liệu thay đổi

Sau khi xây tiền tố của `[2,3,4]`, gán vị trí `2` thành `10`. Những ô tiền tố nào thay đổi? Tổng toàn mảng mới là bao nhiêu?

### Bài 7 — Phép gộp khác

Vì sao lấy hiệu hai cực đại tiền tố không cho cực đại đoạn trong ví dụ `[5,1,4]`, truy vấn `[2,3]`? Điều gì trong lập luận tổng không còn áp dụng?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Tiền tố là `[0,3,2,6,4]`. Tổng `[2,4]` bằng `prefix[4] - prefix[1] = 4 - 3 = 1`.

**Bài 2.** Khoảng là `[2,5)`, công thức `prefix[5] - prefix[2]`.

**Bài 3.** Mảng `[7]`, truy vấn `[1,1]`. Mã sai trả `prefix[1] - prefix[1] = 0` thay vì `7`, vì đã bỏ cả phần tử ở đầu trái.

**Bài 4.** Tổng là `3000000000`. Phép cộng có thể tràn trước bước chuyển sang kiểu rộng; cần toán hạng hoặc ép kiểu ở đúng biểu thức, không chỉ kiểu nhận kết quả.

**Bài 5.** Tiền tố đếm là `[0,0,1,1,1,2,2]`. Trên `[2,5]`, lấy `2 - 0 = 2`.

**Bài 6.** Các ô `prefix[2]`, `prefix[3]` đổi; bảng mới là `[0,2,12,16]`. Tổng toàn mảng là `16`.

**Bài 7.** Hai cực đại tiền tố liên quan đều bằng `5`, hiệu là `0`, còn cực đại đoạn là `4`. Cực đại không có phép trừ hủy phần đầu như tổng; các giá trị đã lưu không giữ đủ thông tin để bỏ ảnh hưởng phần tử ngoài đoạn.

## 18. Danh sách tự kiểm tra trước khi nộp

1. `prefix[k]` đã có ý nghĩa chính xác theo số phần tử hay một quy ước khác chưa?
2. Có tiền tố rỗng và đủ `n + 1` ô cho định nghĩa đang dùng không?
3. Truy vấn đóng hay nửa mở, một gốc hay không gốc?
4. Công thức đã được suy ra từ đúng định nghĩa bảng chưa?
5. Truy vấn một phần tử, phần tử cuối và toàn mảng có đúng không?
6. Kiểu của bảng và mọi phép cộng trung gian có đủ rộng không?
7. Có giả định sai rằng tiền tố luôn tăng khi dữ liệu có số âm không?
8. Mảng có thật sự tĩnh giữa các truy vấn không?
9. Thời gian, bộ nhớ và phần xuất có phù hợp số lượng truy vấn không?
10. Đã đối chiếu với phép cộng trực tiếp trên các ca nhỏ và ca số lớn có đáp án biết trước chưa?

Tổng tiền tố hiệu quả vì lưu đúng phần công việc có thể dùng chung giữa các truy vấn. Khi định nghĩa theo số phần tử và suy ra đầu mút rõ ràng, một kỹ thuật ngắn có thể thay hàng tỷ phép cộng lặp bằng một lần tiền xử lý tuyến tính cùng các phép lấy hiệu hằng số.