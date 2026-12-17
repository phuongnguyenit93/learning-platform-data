# Đếm tần suất và xây dựng tiền xử lý theo miền giá trị

Nhiều bài không hỏi phần tử nằm ở vị trí nào mà hỏi một giá trị xuất hiện bao nhiêu lần, có bao nhiêu phần tử nhỏ hơn một ngưỡng hoặc nằm trong một khoảng giá trị. Nếu miền giá trị đủ nhỏ, có thể chuyển dữ liệu từ một dãy theo vị trí thành một bảng tần suất theo giá trị.

Sau đó, tổng tiền tố trên bảng tần suất cho phép trả lời các câu hỏi đếm theo ngưỡng rất nhanh. Khi miền quá lớn hoặc thưa, nén tọa độ giúp giữ thứ tự giá trị mà tránh cấp phát một mảng khổng lồ.

Bài học tập trung vào lựa chọn miền lưu trữ, ý nghĩa các chỉ số và cách xây tiền xử lý phù hợp với giới hạn thời gian, bộ nhớ.

## 1. Tần suất là số lần xuất hiện của một giá trị

Cho dãy:

```text
a = [3,1,3,0,5,1]
```

Các giá trị nằm trong `0..5`. Định nghĩa:

```text
frequency[v] = số vị trí i có a[i] = v
```

Bảng:

| Giá trị `v` | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| `frequency[v]` | 1 | 2 | 0 | 2 | 0 | 1 |

Chỉ số `v` của bảng là **giá trị phần tử**, không phải vị trí trong mảng gốc.

Hai miền cần phân biệt:

- Mảng gốc có `n` vị trí, từ `0` đến `n - 1` trong cách lưu không gốc.
- Bảng tần suất có một ô cho mỗi giá trị hợp lệ trong miền đã chọn.

Một dãy chỉ có hai phần tử nhưng chứa giá trị `500000` vẫn có thể cần đọc ô `frequency[500000]` nếu dùng bảng trực tiếp. Cấp bảng theo `n` chỉ đúng khi đề bảo đảm giá trị cũng nằm trong một miền tương ứng.

## 2. Khi nào dùng mảng tần suất trực tiếp?

Nếu đề bảo đảm:

```text
0 ≤ a[i] ≤ U
```

cần `U + 1` ô:

```cpp
vector<int> frequency(U + 1, 0);
for (int value : values) {
    ++frequency[value];
}
```

Thời gian gồm khởi tạo bảng và đọc dữ liệu là `O(U + n)`, bộ nhớ `O(U + 1)`. Không bỏ chi phí theo `U` khi `n` nhỏ nhưng miền lớn.

### Điều kiện để chọn bảng trực tiếp

1. Mọi giá trị dùng làm chỉ số thuộc miền đã cấp phát.
2. Số ô của miền phù hợp bộ nhớ.
3. Chi phí khởi tạo và duyệt miền phù hợp thời gian, kể cả nhiều bộ test.
4. Kiểu bộ đếm chứa được số lần xuất hiện lớn nhất.

Nếu `n ≤ 200000`, một tần suất không vượt `n`, nên `int` 32 bit đủ theo miền đó. Nhưng các đại lượng suy ra như số cặp có thể vượt 32 bit, cần phân tích riêng.

### Không dùng cực đại quan sát được như một cận đã biết trước một cách sai

Nếu chỉ cấp bảng sau khi đọc biết cực đại, cần lưu dữ liệu hoặc có một cách xây phù hợp. Không được lấy cực đại của một tiền tố rồi truy cập trực tiếp một giá trị lớn hơn xuất hiện về sau mà chưa mở rộng bảng.

Trong bài có miền `U` cố định nhỏ, dùng chính cận của đề thường đơn giản hơn.

## 3. Tiền tố trên miền giá trị

Định nghĩa:

> `count_prefix[k]` là tổng tần suất của các giá trị trong `[0,k)`.

Với miền giá trị `0..U`, ta có:

```text
count_prefix[0] = 0
count_prefix[v + 1] = count_prefix[v] + frequency[v]
```

Cần `U + 2` ô tiền tố, từ `0` đến `U + 1`.

Ý nghĩa tương đương:

```text
count_prefix[v + 1] = số phần tử có giá trị ≤ v
count_prefix[v]     = số phần tử có giá trị < v
```

Với dãy ví dụ:

| `k` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `count_prefix[k]` | 0 | 1 | 3 | 3 | 5 | 5 | 6 |

Các đoạn bằng nhau trong bảng là bình thường: một giá trị không xuất hiện làm tiền tố không tăng ở bước đó.

Tần suất không âm nên bảng đếm tiền tố không giảm, dù các giá trị gốc của một phiên bản mở rộng có thể là số âm. Điều làm đếm tích lũy đơn điệu là các **số lần xuất hiện**, không phải dấu của nhãn giá trị.

## 4. Đếm số phần tử trong một khoảng giá trị

Cho `0 ≤ L ≤ R ≤ U`, số phần tử của toàn dãy có giá trị trong đoạn đóng `[L,R]` là:

```text
count_prefix[R + 1] - count_prefix[L]
```

`count_prefix[R + 1]` đếm mọi giá trị không lớn hơn `R`; trừ các giá trị nhỏ hơn `L` thì còn đúng đoạn cần hỏi.

Với `[3,1,3,0,5,1]`:

| Khoảng giá trị | Số phần tử | Những giá trị đóng góp |
|---|---:|---|
| `[1,3]` | 4 | Hai số `1`, hai số `3` |
| `[0,0]` | 1 | Một số `0` |
| `[2,4]` | 2 | Hai số `3` |
| `[0,5]` | 6 | Toàn bộ dữ liệu |
| `[4,4]` | 0 | Không có số `4` |

### Khoảng giá trị khác đoạn vị trí

Truy vấn “có bao nhiêu phần tử có giá trị từ `1` đến `3` trong toàn dãy” khác truy vấn “có bao nhiêu phần tử nào đó trong các vị trí từ `1` đến `3`”.

Bảng tần suất toàn cục đã bỏ thứ tự vị trí. Nó không tự trả lời câu hỏi phụ thuộc vị trí như số giá trị thuộc `[L,R]` chỉ trong một đoạn con của mảng gốc.

Nếu bài hỏi đồng thời khoảng vị trí và khoảng giá trị, cần thêm cấu trúc hoặc cách tiền xử lý khác. Không dùng hai đầu của miền này làm chỉ số cho bảng của miền kia.

## 5. Cài đặt C++17 cho nhiều truy vấn theo giá trị

### 5.1. Đặc tả minh họa

Đầu vào:

```text
n q U
n giá trị
q dòng L R
```

Yêu cầu in số phần tử trong toàn dãy có giá trị thuộc mỗi đoạn đóng `[L,R]`.

Giới hạn:

```text
0 ≤ n ≤ 200000
0 ≤ q ≤ 200000
0 ≤ U ≤ 1000000
0 ≤ a[i] ≤ U
0 ≤ L ≤ R ≤ U
```

### 5.2. Mã nguồn

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q, U;
    cin >> n >> q >> U;

    vector<int> frequency(U + 1, 0);
    for (int i = 0; i < n; ++i) {
        int value;
        cin >> value;
        ++frequency[value];
    }

    vector<int> count_prefix(U + 2, 0);
    for (int value = 0; value <= U; ++value) {
        count_prefix[value + 1]
            = count_prefix[value] + frequency[value];
    }

    for (int query = 0; query < q; ++query) {
        int L, R;
        cin >> L >> R;
        cout << count_prefix[R + 1] - count_prefix[L] << '\n';
    }
}
```

Mọi tổng đếm không vượt `n ≤ 200000`, nên các bảng `int` đủ chứa theo giới hạn này. Cần `R + 1` tối đa bằng `U + 1`, hợp lệ trong mảng tiền tố có `U + 2` phần tử.

Đầu vào mẫu:

```text
6 5 5
3 1 3 0 5 1
1 3
0 0
2 4
0 5
4 4
```

Đầu ra:

```text
4
1
2
6
0
```

Thời gian `O(n + U + q)`, bộ nhớ `O(U + 1)`. Không cần lưu thứ tự mảng gốc nếu sau đó chỉ xử lý những truy vấn toàn cục theo giá trị.

## 6. Chứng minh xây bảng và trả lời đúng

### 6.1. Bất biến tần suất

Sau khi đọc `t` phần tử đầu, `frequency[v]` bằng số lần giá trị `v` xuất hiện trong `t` phần tử đó, với mọi `v` trong miền.

Ban đầu mọi tần suất bằng `0`. Mỗi lần đọc `value`, chỉ tăng đúng ô của nó, nên bất biến được duy trì. Sau `n` phần tử, toàn bộ bảng đúng.

### 6.2. Bất biến tiền tố miền

Sau khi xử lý giá trị `v`, ô `count_prefix[v + 1]` bằng tổng tần suất của `0..v`.

Khởi tạo tiền tố rỗng bằng `0`. Công thức thêm `frequency[v]` mở rộng đúng một giá trị, nên theo quy nạp bảng tích lũy đúng trên toàn miền.

### 6.3. Truy vấn

Tập phần tử có giá trị không lớn hơn `R` được chia rời thành:

```text
Giá trị nhỏ hơn L
và
Giá trị thuộc [L,R]
```

Lấy hai số đếm tiền tố tương ứng rồi trừ cho đúng nhóm thứ hai. Mỗi phần tử được tính một lần thông qua tần suất của giá trị nó mang.

Các vòng lặp hữu hạn theo kích thước đầu vào và miền, nên chương trình dừng. Tiền điều kiện về miền chỉ số cùng cận bộ đếm bảo đảm mã thực hiện đúng mô hình đã chứng minh.

## 7. Truy vấn ở ngoài miền đã lưu

Nếu API cho phép `L`, `R` ngoài miền nhưng dữ liệu vẫn nằm trong `0..U`, cần xử lý bằng giao của khoảng hỏi với miền dữ liệu:

```text
new_L = max(L,0)
new_R = min(R,U)
```

Nếu `new_L > new_R`, đáp án bằng `0`. Nếu không, dùng công thức tiền tố với hai đầu mới.

Ví dụ, với miền `0..5`, khoảng `[-10,1]` tương đương `[0,1]` về các phần tử có thể xuất hiện. Khoảng `[10,20]` không giao miền, nên có số đếm `0`.

Không truy cập `count_prefix[L]` với chỉ số âm hoặc `count_prefix[R + 1]` vượt kích thước rồi kỳ vọng nó tự biểu diễn ngoài miền bằng `0`.

Trong chương trình minh họa trước, đề đã bảo đảm `0 ≤ L ≤ R ≤ U`, nên không cần nhánh giao miền. Chỉ thêm hợp đồng mở rộng khi bài hoặc giao diện thực sự cần.

## 8. Dữ liệu âm: dịch miền nếu chiều rộng nhỏ

Nếu giá trị nằm trong `[A,B]`, trong đó `A` có thể âm, dùng ánh xạ:

```text
index(value) = value - A
```

Kích thước miền là:

```text
M = B - A + 1
```

Bảng tần suất có `M` ô, bảng tiền tố có `M + 1` ô.

Ví dụ miền `[-2,2]`:

| Giá trị | -2 | -1 | 0 | 1 | 2 |
|---:|---:|---:|---:|---:|---:|
| Chỉ số bảng | 0 | 1 | 2 | 3 | 4 |

Khoảng giá trị đóng `[L,R]` trở thành khoảng chỉ số đóng `[L - A,R - A]`. Công thức đếm là:

```text
count_prefix[R - A + 1] - count_prefix[L - A]
```

Phải tính `B - A + 1` và các hiệu ánh xạ bằng kiểu đủ rộng. Hai cận riêng lẻ vừa `int` không bảo đảm hiệu của chúng cũng vừa `int`.

Quan trọng hơn, chiều rộng miền mới là yếu tố quyết định bộ nhớ. Dữ liệu nằm trong `[-10⁹,10⁹]` có miền quá lớn cho bảng trực tiếp trong nhiều giới hạn, dù bản thân số giá trị xuất hiện chỉ vài nghìn.

## 9. Miền lớn và thưa: nén tọa độ

Giả sử giá trị có thể lớn hoặc âm, nhưng chỉ có `m` giá trị phân biệt thực sự xuất hiện. Lấy danh sách tăng dần:

```text
coordinates = các giá trị phân biệt đã sắp
```

Ánh xạ mỗi giá trị sang hạng của nó trong danh sách. Sau đó đếm theo hạng và xây tiền tố của các tần suất hạng.

Ví dụ:

```text
Dữ liệu: [1000000000,-7,1000000000,42]
coordinates = [-7,42,1000000000]
frequency theo hạng = [1,1,2]
count_prefix = [0,1,2,4]
```

Nén giữ quan hệ nhỏ hơn, bằng, lớn hơn. Nó không giữ khoảng cách số học: hai hạng kề nhau có thể tương ứng hai giá trị cách nhau rất xa.

### 9.1. Hai đầu truy vấn không cần xuất hiện trong dữ liệu

Để hỏi số giá trị thuộc `[L,R]`:

```text
left_rank = lower_bound(coordinates,L)
right_rank = upper_bound(coordinates,R)
answer = count_prefix[right_rank] - count_prefix[left_rank]
```

`left_rank` là vị trí đầu có giá trị không nhỏ hơn `L`. `right_rank` là vị trí đầu có giá trị lớn hơn `R`, tức biên loại trừ.

Ví dụ hỏi `[0,100]` trên dữ liệu vừa nêu: chỉ có giá trị `42`, dù `0` và `100` không có trong danh sách tọa độ.

Không cần tự thêm mọi đầu truy vấn vào `coordinates` chỉ để tính đếm tĩnh này, vì hai phép tìm biên đã xác định đúng khoảng hạng có dữ liệu.

### 9.2. Mẫu C++ cho bảng đếm nén

```cpp
vector<long long> coordinates = values;
sort(coordinates.begin(), coordinates.end());
coordinates.erase(
    unique(coordinates.begin(), coordinates.end()),
    coordinates.end()
);

vector<int> frequency(coordinates.size(), 0);
for (long long value : values) {
    int rank = static_cast<int>(
        lower_bound(coordinates.begin(), coordinates.end(), value)
        - coordinates.begin()
    );
    ++frequency[rank];
}

vector<int> count_prefix(coordinates.size() + 1, 0);
for (int rank = 0; rank < static_cast<int>(coordinates.size()); ++rank) {
    count_prefix[rank + 1] = count_prefix[rank] + frequency[rank];
}

// Query [L,R], with L <= R:
int left_rank = static_cast<int>(
    lower_bound(coordinates.begin(), coordinates.end(), L)
    - coordinates.begin()
);
int right_rank = static_cast<int>(
    upper_bound(coordinates.begin(), coordinates.end(), R)
    - coordinates.begin()
);
int answer = count_prefix[right_rank] - count_prefix[left_rank];
```

Đoạn mẫu cần các khai báo và header tương ứng trong bộ gọi, giả sử kích thước và số đếm phù hợp kiểu `int`. Khi `values` rỗng, danh sách tọa độ rỗng, hai hạng bằng `0` và tiền tố `[0]` trả đúng số đếm `0`.

Chi phí cách xây này là `O(n log n)`, mỗi truy vấn `O(log m)` nếu `m > 0`, với bộ nhớ tuyến tính theo dữ liệu và số giá trị phân biệt đang giữ.

## 10. Những đại lượng suy ra từ bảng tần suất

### 10.1. Số giá trị phân biệt

Đếm các ô `frequency[v] > 0`. Trên dãy ví dụ, các giá trị là `0`, `1`, `3`, `5`, nên có `4` giá trị phân biệt.

Đây là số loại giá trị, khác số phần tử. Tần suất của từng loại vẫn có thể lớn hơn `1`.

### 10.2. Số cặp vị trí có cùng giá trị

Với tần suất `f`, số cách chọn hai vị trí khác nhau mang giá trị đó là:

```text
f(f - 1) / 2
```

Cộng trên mọi giá trị. Với `[3,1,3,0,5,1]`, có một cặp số `1` và một cặp số `3`, tổng `2` cặp.

Với `n = 200000` phần tử cùng giá trị, số cặp là `19999900000`, vượt 32 bit. Trong C++:

```cpp
long long pairs = 0;
for (int f : frequency) {
    pairs += 1LL * f * (f - 1) / 2;
}
```

Kiểu tần suất đủ chứa `n` không tự bảo đảm kiểu tích tần suất đủ chứa số cặp.

### 10.3. Tổng giá trị trong một khoảng giá trị

Có thể xây tiền tố của đóng góp:

```text
weighted_prefix[v + 1]
    = weighted_prefix[v] + v · frequency[v]
```

Lấy hiệu trả tổng giá trị của mọi phần tử có giá trị thuộc khoảng hỏi. Cần giữ nhãn giá trị gốc nếu đã nén; hạng không phải giá trị để nhân vào tần suất.

Cận phép nhân và tổng cần đủ rộng. Nếu có giá trị âm, tiền tố tổng có thể không đơn điệu, dù tiền tố đếm vẫn không giảm.

## 11. Tìm phần tử nhỏ thứ `k` bằng đếm tích lũy

Giả sử có `n > 0` phần tử và `1 ≤ k ≤ n`. Phần tử nhỏ thứ `k`, có tính các lần lặp, là giá trị nhỏ nhất `v` sao cho:

```text
Số phần tử có giá trị ≤ v ≥ k
```

Theo định nghĩa bảng:

```text
count_prefix[v + 1] ≥ k
```

Do bảng đếm không giảm, có thể tìm nhị phân ô tiền tố đầu tiên đạt `k`.

Với dãy đã sắp tương ứng:

```text
[0,1,1,3,3,5]
```

phần tử nhỏ thứ `4` là `3`.

Với bảng trực tiếp một gốc tiền tố theo số giá trị đã phủ:

```cpp
auto it = lower_bound(count_prefix.begin() + 1,
                      count_prefix.end(), k);
int value = static_cast<int>(it - count_prefix.begin()) - 1;
```

Đoạn này dùng bảng của miền `0..U` và `k` hợp lệ. Vị trí tiền tố là `v + 1`, nên phải trừ `1` để lấy giá trị.

Nếu `k` ngoài `1..n`, không có phần tử theo thứ hạng yêu cầu. Không được giải tham chiếu `end()` hoặc coi một biên sau miền là giá trị thật.

Với tọa độ nén, kết quả nhị phân cho một hạng; trả `coordinates[rank]`, không in hạng như giá trị gốc.

Các đoạn tiền tố bằng nhau do tần suất `0` không gây vấn đề: `lower_bound` chọn điểm đầu đạt ngưỡng, tự bỏ qua những giá trị không có đủ tích lũy.

## 12. Lựa chọn cách lưu theo cấu trúc miền

| Tình huống | Hướng thường phù hợp |
|---|---|
| Miền nguyên nhỏ, nhiều truy vấn | Mảng tần suất và tiền tố toàn miền |
| Miền có cận âm nhưng chiều rộng nhỏ | Dịch chỉ số theo cận dưới |
| Miền lớn, dữ liệu tĩnh và thưa | Sắp, nén tọa độ, tần suất theo hạng |
| Chỉ cần tra tần suất đúng một giá trị | Ánh xạ có thể phù hợp nếu không cần thứ tự |
| Giá trị cập nhật động, cần đếm theo thứ tự | Cần cấu trúc cập nhật theo hạng hoặc một mô hình động thích hợp |

Một cấu trúc băm lưu đúng tần suất riêng không tự có thứ tự để lấy tổng tần suất trong mọi khoảng. Muốn làm truy vấn theo ngưỡng, cần thêm cấu trúc hoặc bước tổ chức dữ liệu theo thứ tự.

Nén tĩnh chỉ biết các giá trị đã đưa vào `coordinates`. Nếu có cập nhật sau đó tạo một giá trị mới, không được tự dùng `lower_bound` rồi tăng một ô như thể giá trị mới đã có hạng riêng.

Khi biết trước toàn bộ các giá trị có thể được gán, có thể nén cả tập giá trị liên quan trước, tùy cấu trúc đề. Nếu không biết trước, cần cách hỗ trợ thay đổi miền phù hợp.

Bảng tiền tố của tần suất cũng là dữ liệu tĩnh: tăng một tần suất làm thay đổi mọi ô tích lũy phía sau. Nếu cập nhật xen kẽ nhiều truy vấn, cần đánh giá chi phí xây lại hoặc chọn cấu trúc khác.

## 13. Nhiều bộ dữ liệu và chi phí làm sạch miền

Nếu dùng biến toàn cục, tần suất cũ phải không ảnh hưởng bộ mới. Tạo bảng cục bộ có giá trị ban đầu `0` là một cách rõ ràng. Nếu tái sử dụng, đặt lại đúng miền các giá trị có thể được đọc.

Không xóa `frequency[0..n)` chỉ vì dãy có `n` phần tử khi bảng đang đánh chỉ số bằng giá trị tới `U`.

Với nhiều test nhỏ nhưng `U` lớn, chi phí xóa và quét toàn miền mỗi test có thể áp đảo. Có thể dùng danh sách các giá trị đã chạm hoặc dấu thời gian để giảm phần làm sạch khi chỉ cần các ô xuất hiện.

Tuy nhiên, nếu sau đó vẫn xây toàn bộ tiền tố `0..U`, chi phí `O(U)` vẫn còn. Tối ưu riêng reset không tự làm toàn thuật toán chỉ còn `O(n)`. Trong trường hợp miền thưa và nhiều test, nén tọa độ từng test hoặc cách lưu theo giá trị xuất hiện có thể phù hợp hơn.

Đo tổng chi phí theo:

```text
Số phần tử đã đọc
+ phần miền phải khởi tạo và quét
+ số truy vấn và chi phí mỗi truy vấn
```

Đọc cả giới hạn mỗi test lẫn giới hạn tổng của đề trước khi quyết định một mảng lớn cố định.

## 14. Kiểm thử theo các giả thiết của miền

Trên một dãy nhỏ, tạo mỗi truy vấn rồi đếm trực tiếp:

```text
answer = số i thỏa L ≤ a[i] ≤ R
```

So với kết quả từ tiền tố. Nếu nén, giữ nguyên các giá trị gốc trong bản tham chiếu để tránh lặp cùng một lỗi ánh xạ.

Các ca nên có:

| Ca | Điều muốn kiểm tra |
|---|---|
| Dữ liệu rỗng nếu hợp lệ | Mọi số đếm bằng `0`, không tìm `k` không tồn tại |
| `U = 0` | Chỉ có giá trị `0`, bảng vẫn cần ô đầu phải |
| Giá trị đúng `0`, đúng `U` | Biên miền và chỉ số `R + 1` |
| Mọi phần tử bằng nhau | Tần suất lớn, phần tử nhỏ thứ `k`, số cặp |
| Nhiều giá trị không xuất hiện | Các ô `0` và tiền tố không tăng |
| Giá trị âm theo hợp đồng mở rộng | Dịch chỉ số đúng |
| Giá trị rất lớn nhưng ít loại | Không cấp theo cực đại khi nên nén |
| Biên truy vấn không có trong tọa độ | Dùng đúng `lower_bound` và `upper_bound` |
| Nhiều bộ liên tiếp | Không giữ tần suất hoặc metadata cũ |

Một bất biến dễ kiểm tra là:

```text
Tổng mọi frequency[v] = n
count_prefix[U + 1] = n
count_prefix[v + 1] - count_prefix[v] = frequency[v]
```

Các bất biến này hữu ích nhưng không thay toàn bộ đối chiếu theo giá trị. Một ánh xạ sai có thể vẫn giữ tổng số phần tử bằng `n`.

## 15. Khoanh vùng lỗi từ hệ thống chấm

Nếu Runtime Error, xem miền cấp phát và miền chỉ số: giá trị âm chưa dịch, giá trị bằng cận trên nhưng thiếu một ô, hoặc `k` ngoài miền tạo iterator cuối.

Nếu Wrong Answer, kiểm tra:

- Có nhầm khoảng vị trí với khoảng giá trị không?
- Có dùng `<` thay `≤` ở một đầu truy vấn không?
- Nén có trả hạng thay vì giá trị gốc không?
- Truy vấn có biên không xuất hiện được tìm đúng không?
- Số cặp hoặc tổng trọng số có tràn dù tần suất chưa tràn không?
- Dữ liệu đã cập nhật nhưng bảng tích lũy còn cũ không?

Nếu Time Limit Exceeded hoặc Memory Limit Exceeded, tính lại chiều rộng miền thay vì chỉ nhìn `n`. Bảng vài tỷ ô không trở thành phù hợp vì dãy chỉ có vài nghìn phần tử. Ngược lại, dùng nén cho một miền rất nhỏ có thể tạo chi phí không cần thiết; lựa chọn phải khớp ràng buộc.

Tên kết quả chỉ định hướng điều tra. Lưu một ca cụ thể, bảng tần suất và hạng ở truy vấn sai đầu tiên để xác định nguyên nhân.

## 16. Bài tập tự luyện

### Bài 1 — Bảng và khoảng giá trị

Với `[2,0,2,4,1,2]`, miền `0..4`, hãy viết bảng tần suất và tiền tố theo định nghĩa trong bài. Có bao nhiêu phần tử thuộc `[1,3]`?

### Bài 2 — Miền vị trí và miền giá trị

Dãy có hai phần tử đều bằng `500000`. Vì sao bảng có `n + 1 = 3` ô không đủ nếu truy cập trực tiếp theo giá trị? Nêu hai cách biểu diễn phù hợp tùy giới hạn miền.

### Bài 3 — Dịch chỉ số

Miền `[-3,2]` có bao nhiêu giá trị nguyên? Giá trị `-1` ánh xạ thành chỉ số nào? Truy vấn `[-2,1]` dùng công thức tiền tố ra sao?

### Bài 4 — Biên nén không xuất hiện

Dữ liệu `[-7,42,1000000000,1000000000]`, hỏi số phần tử trong `[0,100]`. Vì sao hai đầu truy vấn không cần có trong danh sách tọa độ? Kết quả bằng bao nhiêu?

### Bài 5 — Thứ hạng có tính lặp

Với dãy ví dụ `[3,1,3,0,5,1]`, phần tử nhỏ thứ `3`, thứ `4`, thứ `6` là gì? Có phần tử nhỏ thứ `7` không?

### Bài 6 — Kiểu số suy ra

Có `200000` phần tử cùng giá trị. Tần suất vừa kiểu 32 bit nhưng vì sao số cặp bằng nhau cần kiểu rộng hơn? Viết công thức tránh tràn ở phép nhân trung gian trong C++.

### Bài 7 — Reset chưa loại hết chi phí miền

Một chương trình chỉ xóa các ô đã chạm nhưng vẫn xây lại toàn bộ tiền tố qua `U + 1` giá trị trong mỗi test. Có thể kết luận thời gian mỗi test chỉ theo `n` không? Vì sao?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Tần suất `[1,1,3,0,1]`, tiền tố `[0,1,2,5,5,6]`. Số thuộc `[1,3]` bằng `count_prefix[4] - count_prefix[1] = 5 - 1 = 4`.

**Bài 2.** Chỉ số `500000` vượt xa miền `0..2`. Có thể cấp bảng theo miền giá trị đủ nhỏ đã biết, hoặc nén các giá trị thực sự xuất hiện nếu miền lớn và thưa.

**Bài 3.** Miền có `6` giá trị, `-1` ánh xạ thành `2`. Công thức đếm là `count_prefix[1 - (-3) + 1] - count_prefix[-2 - (-3)]`, tức `count_prefix[5] - count_prefix[1]`.

**Bài 4.** Hai phép tìm biên xác định khoảng hạng của các giá trị thực sự nằm giữa `0` và `100`; chỉ có `42`, nên kết quả `1`. Không cần cấp một hạng riêng cho mọi số có thể làm đầu truy vấn.

**Bài 5.** Dãy có thứ tự là `[0,1,1,3,3,5]`, nên các kết quả là `1`, `3`, `5`. Không có thứ `7` vì chỉ có sáu phần tử.

**Bài 6.** Có `200000·199999/2 = 19999900000` cặp. Dùng `1LL * f * (f - 1) / 2`, không chỉ gán một phép nhân `int` đã tràn sang biến rộng.

**Bài 7.** Chưa. Bước dựng tiền tố vẫn tốn `O(U + 1)` mỗi test. Cần tính cả nó khi đánh giá tổng thời gian, hoặc đổi mô hình miền nếu thích hợp.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Chỉ số bảng đang biểu diễn vị trí, giá trị đã dịch hay hạng nén?
2. Mọi giá trị có thuộc miền đã cấp phát và số ô có đủ cả cận trên không?
3. Chiều rộng miền cùng số test có phù hợp bộ nhớ, thời gian không?
4. Tiền tố đếm có đúng ý nghĩa và đủ ô biên `R + 1` không?
5. Truy vấn hỏi toàn dãy theo giá trị hay còn giới hạn vị trí?
6. Với nén, hai đầu được tìm bằng đúng biên và kết quả có trả lại giá trị gốc khi cần không?
7. Với `k` nhỏ thứ, miền `1..n` và cách tính lần lặp có đúng không?
8. Kiểu số của tần suất, số cặp và tổng trọng số đã được phân tích riêng chưa?
9. Cập nhật và nhiều bộ liên tiếp có làm bảng tích lũy cũ mất hiệu lực không?
10. Đã đối chiếu với đếm trực tiếp trên các ca rỗng, biên, trùng và miền thưa chưa?

Tiền xử lý theo miền giá trị biến các câu hỏi đếm thành phép lấy hiệu của một bảng tích lũy. Giá trị của kỹ thuật nằm ở việc chọn đúng miền: đủ nhỏ để lưu trực tiếp, hoặc đủ thưa để nén, đồng thời giữ rõ thông tin nào đã bị bỏ khi chuyển từ dãy vị trí sang bảng tần suất.