# Phân rã căn bậc hai cho cập nhật và truy vấn đoạn

Phân rã căn bậc hai, thường gọi là sqrt decomposition, chia một mảng thành các khối liên tiếp. Mỗi khối giữ thông tin tổng hợp để xử lý nhanh khi một thao tác phủ trọn khối. Những phần nằm lẻ ở hai đầu đoạn được xử lý trực tiếp trên từng phần tử.

Ý tưởng này tạo một điểm cân bằng: khối quá ngắn làm phải đi qua nhiều khối; khối quá dài làm phần xử lý trực tiếp ở hai đầu tốn nhiều công việc. Với những chi phí đối xứng đơn giản, chọn độ dài khối cỡ căn bậc hai của n cho thời gian O(sqrt(n)) mỗi truy vấn đoạn.

Bài này dùng hai bài tổng động để trình bày cách đánh chỉ số, duy trì dữ liệu khối và dùng tag cộng cho cập nhật đoạn. Các chương trình dùng C++17, đoạn đóng `[l,r]` và chỉ số mảng từ 0. Các ví dụ đầu ra là giá trị đối chiếu từ dữ liệu, không phải báo cáo đã chạy mã hoặc được hệ thống chấm chấp nhận.

## 1. Bắt đầu từ loại thao tác của bài toán

Trước khi chia khối, cần biết một truy vấn hỏi gì và một cập nhật thay đổi gì.

| Cập nhật | Truy vấn | Thông tin khối đáng cân nhắc |
|---|---|---|
| Gán một điểm | Tổng đoạn | Tổng các phần tử của khối |
| Cộng cả đoạn | Tổng đoạn | Tổng hiện hành và tag cộng chung của khối |
| Gán một điểm | Min/max đoạn | Min/max khối, có thể phải tính lại khi sửa điểm |
| Gán một điểm | Đếm giá trị không vượt x trong đoạn | Bản sao đã sắp xếp của từng khối |
| Đảo các bit 0/1 trên đoạn | Số bit 1 trong đoạn | Số bit 1 và tag đảo của khối |

Một cách chia khối không tự tạo một công thức tổng hợp cho mọi bài. Cần trả lời hai câu hỏi riêng:

1. Khi truy vấn phủ trọn một khối, dữ liệu đã lưu có đủ trả lời phần ấy không?
2. Sau mỗi loại cập nhật, duy trì dữ liệu đó tốn bao nhiêu thời gian?

Ví dụ tổng khối sửa theo chênh lệch của một điểm trong O(1). Min khối không có một phép “trừ giá trị cũ” tương tự: nếu sửa phần tử đang nhỏ nhất, phải tìm giá trị nhỏ nhất mới hoặc dùng thêm cấu trúc.

## 2. Chia khối bằng chỉ số nguyên

Chọn B là số phần tử tối đa trong một khối, với B ít nhất 1. Mảng có n phần tử và n dương. Số khối:

```text
blockCount = ceil(n/B) = (n + B - 1)/B.
```

Mọi phép chia ở đây là chia nguyên. Vị trí i thuộc khối:

```text
block(i) = i/B.
```

Với khối b:

```text
start(b) = b*B.
end(b) = min(n - 1, (b + 1)*B - 1).
length(b) = end(b) - start(b) + 1.
```

Khối cuối có thể ngắn hơn B. Không xử lý các vị trí từ n trở đi như phần tử thật, và không dùng B làm độ dài mọi khối khi cập nhật một tổng theo số phần tử.

### 2.1. Ví dụ n bằng 10, B bằng 3

| Khối b | Các chỉ số thật | Độ dài |
|---:|---|---:|
| 0 | `[0,2]` | 3 |
| 1 | `[3,5]` | 3 |
| 2 | `[6,8]` | 3 |
| 3 | `[9,9]` | 1 |

Chỉ số 5 thuộc khối 1, chỉ số 6 thuộc khối 2. Khối 3 chỉ có một phần tử; cộng 7 toàn khối này làm tổng tăng 7, không phải 21.

Chọn B từ một công thức gần căn bậc hai là quyết định hiệu năng. Tính đúng của cách đánh chỉ số chỉ cần B dương và các biên được tính nhất quán; B không cần bằng chính xác sqrt(n).

### 2.2. Đoạn đóng khác đoạn nửa mở

Bài này dùng `[l,r]`, bao gồm cả hai đầu. Số phần tử là r - l + 1. Nếu dùng `[l,r)` ở một cài đặt khác, độ dài là r - l và các điều kiện vòng lặp thay đổi.

Không ghép công thức `r/B` của đoạn đóng với một biên phải loại trừ mà chưa xét r - 1. Một đoạn nửa mở rỗng cũng cần xử lý trước khi lấy khối của phần tử cuối.

Các chương trình dưới đây quy định `0 <= l <= r < n`, không có đoạn rỗng hoặc biên ngoài mảng ở đầu vào.

## 3. Tách một truy vấn thành phần lẻ và các khối đầy đủ

Với đoạn `[l,r]`, gọi:

```text
first = l/B.
last = r/B.
```

Nếu first bằng last, toàn bộ truy vấn nằm trong cùng một khối. Có thể quét trực tiếp từ l đến r, không xử lý hai đầu riêng làm cùng phần tử bị cộng hai lần.

Nếu first khác last:

1. Quét từ l đến end(first).
2. Dùng dữ liệu tổng hợp của các khối từ first + 1 đến last - 1.
3. Quét từ start(last) đến r.

Ba phần rời nhau và hợp thành đúng `[l,r]`, nên không thiếu và không đếm trùng phần tử.

### 3.1. Ví dụ trên bốn khối

Với n bằng 10, B bằng 3, hỏi `[1,9]`:

```text
Phần lẻ trái: chỉ số 1,2.
Khối đầy đủ: [3,5] và [6,8].
Phần phải: chỉ số 9.
```

Có hai khối giữa trả lời bằng thông tin có sẵn. Không cần quét lại sáu phần tử của chúng.

Một cài đặt khác có thể nhận ra khối cuối `[9,9]` được phủ toàn bộ và dùng dữ liệu tổng hợp thay vì đọc một phần tử. Hai cách đều đúng; quan trọng là mỗi vị trí chỉ đóng góp một lần và độ dài khối được hiểu đúng.

### 3.2. Đoạn rất ngắn không cần đi qua mọi khối

Hỏi `[4,4]` chỉ cần một phần tử. Không quét danh sách mọi khối từ 0 rồi kiểm tra giao nếu có thể bắt đầu tại `l/B` và dừng tại `r/B`.

Cận xấu nhất thường viết O(B + n/B), nhưng thời gian thực tế còn theo độ dài truy vấn và số khối nó đi qua. Phân rã tận dụng được cả truy vấn ngắn lẫn các khối đầy đủ ở truy vấn dài.

## 4. Gán điểm và truy vấn tổng

Lưu:

```text
a[i] = giá trị hiện hành của vị trí i.
blockSum[b] = tổng a[i] trong khối b.
```

Khởi tạo mọi blockSum bằng 0 rồi quét mỗi phần tử để cộng vào `blockSum[i/B]`. Thời gian xây O(n), bộ nhớ bổ sung O(n/B) ngoài mảng a.

### 4.1. Gán một vị trí

Khi gán a[p] thành x:

```text
delta = x - a[p].
blockSum[p/B] += delta.
a[p] = x.
```

Chỉ khối chứa p thay đổi, và tổng của nó tăng đúng phần chênh lệch. Thao tác O(1), không phải O(B) trong bài tổng này.

Nếu lệnh là cộng vào một điểm, có thể tăng cả a[p] và blockSum bằng cùng delta. Gán và cộng có ngữ nghĩa khác nhau; việc cả hai đều cập nhật một điểm không làm chúng tương đương.

### 4.2. Tổng đoạn

Dùng cách tách ở mục 3. Các phần lẻ đọc a trực tiếp, các khối đầy đủ đọc blockSum. Nhờ bất biến tổng của từng khối, kết quả bằng tổng mọi phần tử truy vấn đúng một lần.

Giá trị âm không gây vấn đề cho phép cộng đoạn. Thuật toán không dùng giả thiết tổng tiền tố đơn điệu hoặc một phép chọn thứ k theo số lượng.

### 4.3. Vì sao có căn bậc hai?

Có tối đa hai phần lẻ, mỗi phần dài không quá B; số khối đầy đủ không vượt n/B. Vì vậy truy vấn có cận:

```text
O(B + n/B).
```

Nếu B cỡ sqrt(n), cả hai phần có cùng bậc sqrt(n). Chọn B bằng 1 làm rất nhiều khối; chọn B bằng n làm một truy vấn nhỏ bên trong khối có thể phải quét gần toàn mảng.

Gán điểm vẫn O(1) với mọi B. Không suy rằng mọi thao tác của mọi cấu trúc phân rã căn bậc hai đều có cùng thời gian sqrt(n); phải xét loại cập nhật và dữ liệu được giữ.

## 5. C++17: SET điểm và SUM đoạn

### 5.1. Quy định

Đầu vào:

```text
n q
n giá trị ban đầu
q lệnh:
    SET p x
    SUM l r
```

Giới hạn:

```text
1 <= n <= 100000
0 <= q <= 100000
|a[i]|, |x| <= 10^9
0 <= p < n; 0 <= l <= r < n.
```

SET không in gì; SUM in một tổng chính xác. Dùng long long vì tổng có thể tới `10^14` về trị tuyệt đối. Giới hạn minh họa xác định miền dữ liệu, không phải một khẳng định về số giây chạy trên mọi hệ thống chấm.

### 5.2. Chương trình

```cpp
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class SqrtSum {
    int n;
    int width;
    vector<long long> a;
    vector<long long> blockSum;

public:
    explicit SqrtSum(const vector<long long> &initial)
        : n(int(initial.size())),
          width(max(1, int(sqrt(n)))), a(initial),
          blockSum((n + width - 1) / width, 0) {
        for (int i = 0; i < n; ++i) blockSum[i / width] += a[i];
    }

    void pointSet(int position, long long value) {
        int block = position / width;
        blockSum[block] += value - a[position];
        a[position] = value;
    }

    long long rangeSum(int left, int right) const {
        int first = left / width;
        int last = right / width;
        long long answer = 0;

        if (first == last) {
            for (int i = left; i <= right; ++i) answer += a[i];
            return answer;
        }

        int firstEnd = min(n - 1, (first + 1) * width - 1);
        for (int i = left; i <= firstEnd; ++i) answer += a[i];
        for (int block = first + 1; block < last; ++block) {
            answer += blockSum[block];
        }
        for (int i = last * width; i <= right; ++i) answer += a[i];
        return answer;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;
    SqrtSum data(a);

    for (int step = 0; step < q; ++step) {
        string type;
        cin >> type;
        if (type == "SET") {
            int position;
            long long value;
            cin >> position >> value;
            data.pointSet(position, value);
        } else {
            // Dau vao bao dam lenh con lai la SUM.
            int left, right;
            cin >> left >> right;
            cout << data.rangeSum(left, right) << '\n';
        }
    }
}
```

Constructor yêu cầu n dương theo miền đầu vào. width ít nhất 1, nên không có chia cho 0. Dùng sqrt để chọn một kích thước gần căn; cách đánh chỉ số và tính đúng không đòi kết quả căn số thực phải là một số nguyên chính xác.

### 5.3. Ví dụ

Đầu vào:

```text
8 7
3 -1 4 1 5 -9 2 6
SUM 0 7
SUM 2 5
SET 5 9
SUM 3 6
SET 0 -3
SUM 0 2
SUM 0 7
```

Đầu ra cần có:

```text
11
1
17
0
23
```

SET vị trí 5 từ -9 lên 9 làm tổng toàn mảng tăng 18. SET vị trí 0 từ 3 xuống -3 làm tổng giảm 6. Truy vấn `[0,2]` sau đó là `-3-1+4 = 0`.

### 5.4. Chứng minh và chi phí toàn chương trình

Khởi tạo cộng mỗi phần tử vào đúng một khối. Mỗi SET cập nhật đúng tổng khối chứa vị trí, nên bất biến blockSum luôn đúng.

SUM trong cùng khối cộng trực tiếp các phần tử được hỏi. SUM qua nhiều khối tách thành ba phần không giao nhau và dùng tổng đúng cho mỗi phần. Vì vậy kết quả là tổng đoạn.

Với U lần SET và Q lần SUM, phần xử lý có cận:

```text
O(n + U + Q*(B + n/B)).
```

Bộ nhớ của lớp là O(n + n/B), thường viết O(n). Chương trình còn giữ vector đầu vào trong main và bản a của lớp, nên có hai bản mảng giá trị; bậc vẫn O(n), nhưng cần cộng cả hai khi tính byte thực.

Có thể chuyển quyền sở hữu mảng vào lớp để tránh bản sao nếu cần. Đó là một thay đổi tổ chức dữ liệu, không làm thời gian truy vấn giảm từ sqrt(n) xuống log n.
## 6. Cộng trên đoạn: không sửa từng phần tử của khối đầy đủ

Nếu dùng trực tiếp a[i] và blockSum rồi ADD trên `[l,r]`, sửa từng a[i] vẫn mất O(r - l + 1). Chỉ chia khối mà không thay cách cập nhật chưa tạo lợi ích cho một cập nhật dài.

Với cộng đoạn, có thể để mỗi khối một lượng cộng chung, gọi là lazy hoặc tag. Cập nhật phủ toàn khối chỉ thay tag và tổng của khối; các phần tử bên trong chưa cần được viết lại.

### 6.1. Chọn một bất biến rõ ràng

Trong phần này, lưu:

```text
raw[i] = giá trị cơ sở đang lưu tại vị trí i.
lazy[b] = lượng cộng chung của khối b chưa đưa vào raw.
Giá trị logic tại i = raw[i] + lazy[i/B].
blockSum[b] = tổng giá trị logic của mọi phần tử trong khối b.
```

Do đó:

```text
blockSum[b] = tổng raw[i] trong khối b + length(b)*lazy[b].
```

blockSum **đã** bao gồm tag. Khi query phủ toàn khối, trả blockSum trực tiếp, không cộng `length*lazy` lần nữa.

Có thể thiết kế một kiểu khác lưu tổng raw thay vì tổng logic, nhưng công thức query và update phải đổi theo. Không dùng apply của kiểu này với query của kiểu kia.

### 6.2. ADD phủ toàn một khối

Cộng d cho mọi phần tử trong khối b:

```text
lazy[b] += d.
blockSum[b] += length(b)*d.
```

raw giữ nguyên. Mỗi giá trị logic tăng d vì tag tăng d; tổng logic tăng đúng số phần tử nhân d. Thời gian O(1) cho cả khối.

Ở khối cuối, length(b) có thể nhỏ hơn B. Phải dùng độ dài thật, không dùng kích thước khối danh nghĩa.

### 6.3. ADD chỉ một phần khối

Với những vị trí giao `[L,R]` trong một khối b:

```text
Với mỗi i trong [L,R]: raw[i] += d.
blockSum[b] += (R - L + 1)*d.
```

Tag chung không đổi. Vì mỗi giá trị logic là raw cộng cùng tag, tăng raw của đúng các vị trí cũng làm giá trị logic tăng đúng d.

Không cần đẩy tag xuống toàn khối trước thao tác này. Tối đa hai khối bị phủ một phần, mỗi khối chỉ có tối đa B phần tử, nên tổng công việc lẻ vẫn O(B).

### 6.4. SUM một phần khối

Đọc từng giá trị logic:

```text
answer += raw[i] + lazy[b].
```

Nếu đọc raw đơn thuần, truy vấn bỏ mất các ADD phủ toàn khối trước đó. Nếu vừa cộng lazy vào raw mà chưa xóa tag rồi tiếp tục đọc raw + lazy, cập nhật sẽ bị tính hai lần.

Cần giữ cùng một bất biến sau mọi nhánh thao tác, không dựa vào việc một vài query trước đã tình cờ đẩy dữ liệu.

## 7. Gán một điểm khi khối còn lazy

Muốn SET vị trí p thành x, gọi b bằng p/B. Giá trị cũ thật là:

```text
oldValue = raw[p] + lazy[b].
```

Đặt:

```text
raw[p] = x - lazy[b].
blockSum[b] += x - oldValue.
```

Giá trị logic mới bằng `(x - lazy[b]) + lazy[b] = x`. Những vị trí khác không đổi. Thao tác vẫn O(1), không cần duyệt B phần tử.

### 7.1. Ví dụ lỗi gán trực tiếp raw bằng x

Một khối có tag bằng 10. Muốn gán một phần tử thành -1:

```text
Đúng: raw[p] = -1 - 10 = -11.
Giá trị logic = -11 + 10 = -1.
```

Nếu viết raw[p] bằng -1, query sẽ đọc -1 + 10 = 9, không phải giá trị được gán.

raw có thể âm lớn hơn về trị tuyệt đối so với một vài giá trị logic đang thấy, do nó là phần đã trừ tag. Phân tích kiểu số phải xét cả biểu thức trung gian này, không chỉ đầu ra query.

### 7.2. Một cách khác: đẩy tag xuống toàn khối

Nếu cần một thao tác không thuận tiện trên raw còn lệch tag, có thể materialize:

```text
Với mọi i trong khối: raw[i] += lazy[b].
lazy[b] = 0.
```

Giá trị logic không đổi. Vì blockSum vốn đã chứa tag, nó cũng giữ nguyên; không tăng lại blockSum khi chỉ chuyển cách biểu diễn này.

Sau đó có thể sửa các phần tử theo giá trị thật và tính lại thông tin khối nếu cần. Đẩy toàn khối tốn O(B), nên một SET dùng cách ấy không còn O(1) như công thức trừ tag ở trên.

Hai cách đều có thể đúng. Chọn một cách trong cài đặt cụ thể và tính đúng chi phí. Chương trình sau dùng raw + lazy, không đẩy tag cho SET hoặc SUM.

## 8. C++17: ADD đoạn, SET điểm, SUM đoạn

### 8.1. Quy định

Đầu vào:

```text
n q
n giá trị ban đầu
q lệnh:
    ADD l r d
    SET p x
    SUM l r
```

Các đoạn đóng có biên hợp lệ, chỉ số từ 0. ADD cộng d vào mọi phần tử trong đoạn; SET gán một phần tử thành x; SUM in tổng đoạn.

```text
1 <= n <= 100000
0 <= q <= 100000
|a[i]|, |x|, |d| <= 10^6.
```

Mỗi tổng cần được trả chính xác, không lấy mô-đun. Các cập nhật không có đầu ra.

### 8.2. Chương trình đầy đủ

```cpp
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class SqrtRangeAddSum {
    int n;
    int width;
    int blocks;
    vector<long long> raw;
    vector<long long> blockSum;
    vector<long long> lazy;

    int start(int block) const {
        return block * width;
    }

    int finish(int block) const {
        return min(n - 1, (block + 1) * width - 1);
    }

public:
    explicit SqrtRangeAddSum(const vector<long long> &initial)
        : n(int(initial.size())), width(max(1, int(sqrt(n)))),
          blocks((n + width - 1) / width), raw(initial),
          blockSum(blocks, 0), lazy(blocks, 0) {
        for (int i = 0; i < n; ++i) blockSum[i / width] += raw[i];
    }

    void rangeAdd(int left, int right, long long delta) {
        int first = left / width;
        int last = right / width;

        for (int block = first; block <= last; ++block) {
            int blockLeft = start(block);
            int blockRight = finish(block);
            int low = max(left, blockLeft);
            int high = min(right, blockRight);

            if (low == blockLeft && high == blockRight) {
                lazy[block] += delta;
                blockSum[block] += (blockRight - blockLeft + 1LL) * delta;
            } else {
                for (int i = low; i <= high; ++i) raw[i] += delta;
                blockSum[block] += (high - low + 1LL) * delta;
            }
        }
    }

    void pointSet(int position, long long value) {
        int block = position / width;
        long long oldValue = raw[position] + lazy[block];
        raw[position] = value - lazy[block];
        blockSum[block] += value - oldValue;
    }

    long long rangeSum(int left, int right) const {
        int first = left / width;
        int last = right / width;
        long long answer = 0;

        for (int block = first; block <= last; ++block) {
            int blockLeft = start(block);
            int blockRight = finish(block);
            int low = max(left, blockLeft);
            int high = min(right, blockRight);

            if (low == blockLeft && high == blockRight) {
                answer += blockSum[block];
            } else {
                for (int i = low; i <= high; ++i) {
                    answer += raw[i] + lazy[block];
                }
            }
        }
        return answer;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;
    SqrtRangeAddSum data(a);

    for (int step = 0; step < q; ++step) {
        string type;
        cin >> type;
        if (type == "SET") {
            int position;
            long long value;
            cin >> position >> value;
            data.pointSet(position, value);
        } else if (type == "ADD") {
            int left, right;
            long long delta;
            cin >> left >> right >> delta;
            data.rangeAdd(left, right, delta);
        } else {
            // Dau vao bao dam lenh con lai la SUM.
            int left, right;
            cin >> left >> right;
            cout << data.rangeSum(left, right) << '\n';
        }
    }
}
```

Mỗi vòng block chỉ xét phần giao của một khối với đoạn. Nếu truy vấn nằm trong cùng khối, vòng chỉ thực hiện một lần nên không cần một nhánh riêng để tránh đếm hai đầu trùng nhau.

Điều kiện phủ trọn khối dùng biên thật của khối, nên nhận ra cả khối cuối ngắn. Thao tác toàn mảng có thể xử lý mọi khối bằng tag mà không quét các phần tử lẻ.

### 8.3. Ví dụ có tag cũ rồi gán điểm

Đầu vào:

```text
6 10
1 2 3 4 5 6
SUM 0 5
ADD 0 5 10
SUM 1 4
SET 2 -1
SUM 2 3
ADD 1 4 -3
SUM 0 5
SET 5 0
SUM 4 5
SUM 0 0
```

Đầu ra cần có:

```text
21
54
13
55
12
11
```

Các mảng logic sau cập nhật:

```text
Sau ADD 0 5 10: [11,12,13,14,15,16].
Sau SET 2 -1:  [11,12,-1,14,15,16].
Sau ADD 1 4 -3:[11,9,-4,11,12,16].
Sau SET 5 0:   [11,9,-4,11,12,0].
```

Với width bằng 2 như constructor chọn cho n bằng 6, ADD đầu đặt lazy bằng 10 cho mỗi khối. SET ở vị trí 2 phải đặt raw[2] bằng -11. Sau đó khối `[2,3]` có tổng logic 13, không phải tổng raw của hai ô.

### 8.4. Chứng minh các thao tác bảo toàn bất biến

Ban đầu lazy bằng 0, raw bằng giá trị đầu vào, blockSum là tổng raw nên bất biến đúng.

ADD phủ trọn khối tăng mọi giá trị logic bằng cách tăng tag và tăng tổng đúng length nhân delta. ADD một phần tăng raw ở đúng các ô được chọn, giữ tag và tăng tổng theo số ô. Cả hai bảo toàn định nghĩa raw + lazy và tổng logic.

SET dùng oldValue thật để sửa tổng, đồng thời chọn raw mới sao cho raw + lazy bằng value. Các vị trí khác không đổi.

SUM phủ toàn khối trả tổng logic đã duy trì; SUM một phần cộng trực tiếp raw + lazy. Các phần giao của các khối rời nhau và phủ đúng đoạn yêu cầu, nên tổng kết quả đúng.

### 8.5. Thời gian và cận số

ADD và SUM đi qua không quá O(n/B) khối, xử lý trực tiếp tối đa hai khối lẻ O(B). Cận mỗi thao tác đoạn là O(B + n/B); SET điểm O(1). Với B cỡ sqrt(n), cập nhật và truy vấn đoạn có cận O(sqrt(n)).

Bộ nhớ O(n + n/B), ngoài các bản mảng đầu vào còn được giữ. Không có cây đệ quy hoặc tag trên nhiều tầng; mỗi khối chỉ có một tag cộng chung.

Một giá trị logic sau tối đa q lần ADD, kể từ khởi tạo hoặc lần SET gần nhất, có trị tuyệt đối không vượt `(q+1)*10^6`, tối đa khoảng `10^11`. Tổng đoạn có trị tuyệt đối không vượt khoảng `10^16`, nằm trong long long 64 bit có dấu.

lazy có trị tuyệt đối không vượt q lần cận delta. raw sau SET bằng value trừ lazy, sau đó có thể nhận thêm các ADD lẻ. Các biểu thức này cũng có cận tuyến tính theo q, vẫn an toàn ở giới hạn trên. Nếu thay các cận giá trị hoặc thêm phép nhân, phải suy lại cận cho cả raw, tag, tổng và tích độ dài.
## 9. Chọn kích thước khối theo chi phí thật

B cỡ sqrt(n) là lựa chọn khởi đầu tự nhiên khi hai phần có chi phí tương đương. Nó không phải một hằng số bắt buộc của mọi thuật toán chia khối.

### 9.1. Cân bằng hai phần của một truy vấn

Với cận dạng:

```text
T(B) khoảng alpha*B + beta*n/B,
```

alpha thể hiện chi phí xử lý trực tiếp ở biên, beta thể hiện chi phí dùng một khối đầy đủ. B cân bằng theo mô hình liên tục ở cỡ:

```text
sqrt(beta*n/alpha).
```

Sau đó cần chọn số nguyên dương trong miền phù hợp. Các hệ số phụ thuộc phần việc thật, không chỉ số lần lặp.

Nếu một khối đầy đủ chỉ đóng góp một phép cộng, beta nhỏ. Nếu mỗi khối còn phải tìm kiếm nhị phân trong một danh sách hoặc kết hợp một trạng thái nhiều trường, chi phí đó lớn hơn. Không mặc định hai loại truy vấn có cùng B tối ưu.

### 9.2. Tỉ lệ cập nhật và truy vấn

Trong bài tổng với SET điểm O(1), thay B không làm SET thành O(B). Tổng công việc gần mô hình:

```text
U*O(1) + Q*O(B+n/B).
```

Nếu đổi sang min với một SET có thể tính lại cả khối O(B), tổng gần:

```text
U*O(B) + Q*O(B+n/B).
```

Bộ hệ số trước B phụ thuộc cả U và Q. Theo một mô hình đơn giản với cùng hằng số, khi Q dương có thể cân nhắc B cỡ `sqrt(Q*n/(U+Q))`, rồi kiểm tra theo ràng buộc và hiện thực.

Đó là một phép định hướng từ cận, không phải lời hứa về thời gian đo được. Các đoạn truy vấn ngắn, phân bố cập nhật và chi phí bộ nhớ có thể làm B thực tế phù hợp khác đi.

### 9.3. Những đầu vào đặc biệt thay điểm cân bằng

Nếu mọi cập nhật đều phủ đúng toàn mảng, dùng một tag chung có thể đã đủ cho riêng phần cập nhật. Nếu mọi truy vấn là điểm, không có lý do quét B phần tử cho một điểm chỉ vì cận tổng quát có O(B).

Hãy phân tích những thao tác thật của đề. Không dùng một cận xấu nhất quá tổng quát để bỏ qua một lời giải đơn giản hơn cho miền yêu cầu hẹp.

### 9.4. Đo hiệu năng sau khi kiểm tra đúng

Nếu cần điều chỉnh B, so cùng một bộ thao tác và cùng đầu ra giữa các bản. Tính cả xây dữ liệu, cập nhật cấu trúc phụ và các bước đẩy tag, không chỉ đo một truy vấn đã có sẵn trạng thái thuận lợi.

Dữ liệu thử nên có các đoạn cùng khối, phủ toàn khối, cắt hai biên và phủ toàn mảng; nhiều cập nhật liên tiếp trước khi truy vấn cũng quan trọng. Một B tốt trên toàn truy vấn dài có thể không là lựa chọn tốt cho một hỗn hợp nhiều truy vấn ngắn.

Không nêu một hệ số tăng tốc hay số mili giây như kết quả thật khi chưa đo. Cận O(B+n/B) giải thích cách công việc tăng, còn số đo thuộc một máy, trình biên dịch và bộ dữ liệu cụ thể.

## 10. Thay tổng bằng min/max

Với không có tag, có thể lưu min của mỗi khối và query bằng min trên các phần lẻ, các min khối. Giá trị trung hòa ngoài phần cần xét phải lớn hơn hoặc bằng mọi giá trị hợp lệ, hoặc được xử lý bằng một cờ đã có đáp án.

### 10.1. Gán điểm có thể cần dựng lại khối

Khối `[1,4,6]` có min bằng 1. Gán phần tử 1 thành 10, min mới là 4. Chỉ biết min cũ và giá trị mới không đủ biết phần tử kế tiếp nhỏ nhất.

Một cách đơn giản là sửa điểm rồi quét lại toàn bộ khối để tính min, O(B). Query đoạn vẫn O(B+n/B). Tương tự với max khi phần tử cực đại bị giảm.

Có thể giữ thêm một cấu trúc có thứ tự cho mỗi khối để cập nhật khác đi, nhưng phải cộng chi phí, bộ nhớ và cách xử lý bản sao. Không lấy thời gian SET O(1) của bài tổng gán sang mọi phép tổng hợp.

### 10.2. ADD toàn khối và min/max

Cộng cùng d vào mọi phần tử giữ thứ tự giữa chúng, nên min và max hiện hành của khối đều tăng d. Một tag cộng chung có thể dùng với các cực trị.

ADD một phần có thể thay đổi phần tử nào đạt cực trị. Nếu lưu raw và tag, sửa raw ở các vị trí rồi tính lại min raw của cả khối; min logic bằng minRaw + lazy. Tối đa hai khối biên cần dựng lại, nên với cách đơn giản này phần cập nhật đoạn có cận O(B+n/B).

Cần chốt lưu minRaw hay min hiện hành như đã chốt blockSum. Nếu lưu min logic, phải tính lại đúng từ raw + lazy sau một cập nhật lẻ; nếu lưu minRaw, query trọn khối còn phải cộng tag.

## 11. Khối có danh sách đã sắp xếp

Một bài khác hỏi số phần tử trong a[l..r] không lớn hơn x, có SET điểm. Tổng hoặc min đơn lẻ không đủ trả số lượng ấy cho một khối đầy đủ.

Có thể giữ:

```text
Mảng theo vị trí để xử lý các phần lẻ.
Một bản sao giá trị đã sắp cho từng khối để xử lý phần đầy đủ.
```

Với một khối đã sắp, upper_bound(x) cho số phần tử không lớn hơn x, trong O(log B) phép so sánh theo mô hình mảng.

### 11.1. Cận query và SET

Một query quét O(B) phần tử ở hai đầu và dùng O(log B) cho mỗi khối giữa:

```text
O(B + (n/B)*log(B+1)).
```

SET điểm cần xóa đúng một bản sao giá trị cũ trong danh sách khối rồi chèn giá trị mới theo thứ tự. Với vector đã sắp, việc tìm vị trí là log nhưng dịch các phần tử có thể O(B). Vì vậy SET có cận O(B), không phải chỉ O(log B).

Một cách khác là sửa mảng gốc rồi sắp lại toàn khối, O(B log(B+1)). Nó đơn giản nhưng có cận cập nhật khác. Hãy phân tích theo cách triển khai thật.

### 11.2. Phần tử trùng phải được giữ đủ

Khối chứa `[2,2,5]` có ba phần tử. COUNT không lớn hơn 2 là 2, không phải 1. Khi thay một số 2, xóa đúng một bản trong vector sắp bằng iterator tìm được; không xóa mọi phần tử bằng 2.

Nếu dùng set thay vì multiset hoặc vector có lặp, số lượng sẽ bị mất. Danh sách sắp chỉ đổi thứ tự biểu diễn trong khối phụ, không được sắp lại mảng theo vị trí gốc rồi trả lời đoạn cũ.

### 11.3. Thêm tag cộng chung

Nếu mọi giá trị của khối là raw + lazy, query trọn khối có thể đếm:

```text
raw <= x - lazy.
```

Dùng upper_bound của `x-lazy` trong danh sách raw đã sắp. ADD toàn khối chỉ đổi lazy, không cần sắp lại vì các raw giữ nguyên và mọi phần tử cùng tăng.

ADD một phần sửa các raw theo vị trí; quan hệ sắp trong bản phụ có thể thay đổi. Nếu dựng lại hai khối biên bằng sắp xếp, phần đó tốn O(B log(B+1)), còn các khối đầy đủ xử lý bằng tag O(n/B).

Một SET cũng phải đổi giá trị thật x thành raw mới `x-lazy` trước khi sửa danh sách đã sắp. Chọn kiểu cho phép trừ này theo cận của x và tag; không chỉ xét riêng cận giá trị đầu vào.

Ví dụ này cho thấy chia khối có thể kết hợp một cấu trúc cục bộ khác, nhưng cận không còn tự là O(sqrt(n)) với cùng hằng số hoặc cùng công thức B của bài tổng.

## 12. Điều kiện để tổng hợp được cả một khối

### 12.1. Số giá trị phân biệt không cộng trực tiếp

Một khối có tập giá trị `{1,2}`, khối kế có `{2,3}`. Tổng số giá trị phân biệt từng khối là 2 + 2, nhưng hợp hai khối chỉ có ba giá trị phân biệt.

Vì vậy lưu một số distinctCount cho mỗi khối rồi cộng các số ấy không trả đúng số giá trị phân biệt của truy vấn. Cần giữ thông tin về giao hoặc một cấu trúc, cách xử lý khác phù hợp, chẳng hạn khi miền giá trị nhỏ có thể giữ tập bit và hợp tập trước khi đếm.

Nếu dùng bitset, phép OR cả khối không tự là O(1) khi miền bit tăng. Chi phí theo số từ máy cũng phải được nhân vào số khối đi qua.

### 12.2. Tag ngắn chưa chắc đủ để cập nhật thống kê

Hai khối `[2,4]` và `[2,6]` có cùng gcd bằng 2 và cùng độ dài 2. Cộng 2 toàn khối:

```text
[2,4] -> [4,6], gcd mới bằng 2.
[2,6] -> [4,8], gcd mới bằng 4.
```

Chỉ gcd cũ, độ dài và lượng cộng không xác định được gcd mới. Một trường lazy cộng chưa đủ làm query gcd trọn khối trả nhanh nếu dữ liệu tổng hợp chưa được cập nhật đúng.

Tương tự, mọi thống kê có thể được duy trì cần một công thức tác động đúng từ dữ liệu đã lưu, hoặc phải trả chi phí dựng lại, bổ sung cấu trúc. Không thêm một biến lazy rồi mặc định mọi phép gộp đều cập nhật O(1) trên khối.

### 12.3. Các cập nhật không giao hoán

Nếu bổ sung SET cả đoạn cùng ADD, một tag chỉ có lượng cộng không biểu diễn được cả hai. SET sau ADD xóa ảnh hưởng cũ; ADD sau SET tăng giá trị đã gán.

Có thể thiết kế tag gồm cờ có gán, giá trị gán và lượng cộng sau đó, rồi áp dụng theo đúng thứ tự. Với một phần khối, cần biết cách đưa trạng thái chưa viết xuống raw hoặc sửa đúng trong biểu diễn mới.

Chương trình ADD/SET trong bài chỉ có **SET một điểm**, nên công thức `raw[p] = x-lazy[b]` đủ. Nó không phải cài đặt sẵn cho SET cả đoạn. Muốn mở rộng, phải viết lại bất biến, hợp thành và cách xử lý phần lẻ theo đúng tag mới.

## 13. So sánh với các phương pháp truy vấn đoạn khác

| Phương pháp | Điểm phù hợp | Cận điển hình và giới hạn |
|---|---|---|
| Mảng trực tiếp | Dữ liệu nhỏ, ít truy vấn, bộ đối chiếu | Query hoặc update đoạn có thể O(n) |
| Tổng tiền tố tĩnh | Tổng đoạn, không sửa mảng giữa các câu hỏi | Xây O(n), query O(1), cập nhật phải tổ chức lại |
| Phân rã căn bậc hai | Kết hợp quét cục bộ và thống kê từng khối | Cận phụ thuộc B và dữ liệu phụ trong khối |
| Fenwick | Tổng với cập nhật phù hợp | Thường O(log n) mỗi thao tác, bộ nhớ O(n) |
| Segment tree | Phép gộp kết hợp; cập nhật theo mô hình đã thiết kế | Thường O(log n), lazy cần điều kiện tác động và hợp thành |
| Mo cơ bản | Đọc trước truy vấn trên mảng tĩnh, thêm/bỏ một đầu thuận tiện | Sắp truy vấn để giảm dịch cửa sổ; không cùng cơ chế tổng hợp khối |

Với đúng hai bài tổng của chương trình, Fenwick hoặc lazy segment tree có thể cho cận log tốt hơn căn. Phân rã khối vẫn có giá trị học thuật và thực hành vì mô hình đơn giản, dễ sửa dữ liệu cục bộ và kết hợp các cấu trúc trong từng khối.

Không kết luận căn bậc hai luôn nhanh hơn một cây vì ít tầng, hoặc luôn chậm hơn trên mọi dữ liệu chỉ từ bậc tiệm cận. Cận giúp chọn phương án có khả năng đáp ứng giới hạn; hiện thực và hỗn hợp thao tác ảnh hưởng hằng số.

### 13.1. Phân rã khối khác thuật toán Mo

Cả hai có thể chọn tham số cỡ sqrt(n), nhưng cơ chế khác nhau. Phân rã khối trong bài giữ dữ liệu cho nhiều khối, mỗi query ghép các phần đã tổng hợp và phần lẻ; có thể xử lý thao tác theo thứ tự đầu vào.

Mo cơ bản đọc trước các query, đổi thứ tự chúng rồi duy trì một cửa sổ hiện hành bằng các thao tác thêm/bỏ hai đầu. Nó phù hợp khi có thể cập nhật đáp án cửa sổ hiệu quả dù không có phép gộp thống kê khối đơn giản.

Một cài đặt chia block vị trí không tự giải được mọi bài Mo, và sắp query theo block không tự làm các cập nhật xen kẽ được hỗ trợ. Nếu thêm cập nhật vào Mo, đó là một biến thể có trạng thái thời gian và phân tích khác.
## 14. Quy trình thiết kế lời giải bằng khối

### Bước 1: Viết mô hình chưa tối ưu

Một mảng trực tiếp trả SUM bằng quét và thực hiện ADD bằng sửa từng phần tử là lời giải đối chiếu rõ nghĩa. Xác định chính xác SET, ADD và loại query trước khi thay bằng dữ liệu khối.

Nếu đề hỏi min, số lượng hoặc số giá trị phân biệt, không gọi một trường blockAnswer rồi mặc định mọi trường hợp đều ghép bằng cộng.

### Bước 2: Chọn chỉ số và biên khối

Chốt B dương, số khối, hàm start/finish và độ dài thật. Giải tay n không chia hết B, đoạn một điểm và đoạn băng qua đúng ranh giới hai khối.

Trường hợp first bằng last phải được tính đúng một lần. Có thể dùng nhánh riêng như chương trình thứ nhất hoặc vòng đi qua từng khối giao như chương trình thứ hai.

### Bước 3: Định nghĩa mọi trường có ý nghĩa logic hay cơ sở

Ví dụ:

```text
raw chưa chứa tag.
Giá trị thật chứa tag.
blockSum đã chứa tag.
```

Ghi đẳng thức liên hệ ba loại ấy. Sau mỗi nhánh update, kiểm tra đẳng thức còn đúng không. Đây là cách tránh các lỗi cộng tag hai lần hoặc quên tag ở query lẻ.

### Bước 4: Thiết kế riêng phủ toàn khối và phủ một phần

Phủ toàn khối cần một công thức tác động nhanh lên dữ liệu tổng hợp. Phủ một phần có thể sửa từng phần tử và dựng lại dữ liệu khối nếu cần.

Chứng minh tại sao chỉ tối đa hai khối bị phủ một phần. Nếu thuật toán đi vào nhiều khối mà mỗi khối lại quét toàn bộ phần tử dù đã phủ đủ, chi phí có thể quay về tuyến tính theo độ dài đoạn.

### Bước 5: Tính cận mọi thao tác

Với tổng: gán điểm O(1), cộng/query đoạn O(B+n/B) trong các mô hình đã viết. Với min: gán điểm có thể O(B). Với danh sách sắp: query có thêm log B, sửa vector có thể O(B) do dịch phần tử.

Không gán cùng một cận sqrt(n) cho mọi mở rộng chỉ vì đều chia mảng thành các khối.

### Bước 6: Chọn B và đánh giá giới hạn

Dùng sqrt(n) làm lựa chọn khởi đầu nếu có hai phần cân bằng. Nếu loại thao tác hoặc cấu trúc khối khác đi, viết lại công thức tổng chi phí trước khi điều chỉnh B.

Cộng chi phí build, khởi tạo lại giữa nhiều bộ dữ liệu, sắp lại khối và bộ nhớ dữ liệu phụ. Nếu q lớn và cần cận log, cân nhắc Fenwick hoặc segment tree theo đúng thao tác.

### Bước 7: Đối chiếu bằng mảng trực tiếp

Giữ một bản dữ liệu nhỏ mô phỏng mọi thao tác đúng thứ tự. So kết quả ở từng query và, khi cần, giá trị thật của từng vị trí sau mỗi cập nhật.

Đối chiếu nhỏ phát hiện lỗi hiện thực; chứng minh bất biến và cận tài nguyên quyết định lời giải có đúng và phù hợp cho toàn miền dữ liệu hay không.

## 15. Bộ kiểm thử có chủ đích

Các giá trị trong phần này là đối chiếu từ phép tính và quy định thao tác, không phải khẳng định đã chạy chương trình.

### 15.1. Hình dạng truy vấn theo khối

Với n bằng 10, B bằng 3, các khối là `[0,2]`, `[3,5]`, `[6,8]`, `[9,9]`.

| Đoạn | Ý nghĩa cần kiểm tra |
|---|---|
| `[4,4]` | Một phần tử, không cộng trùng hai phần biên |
| `[3,5]` | Đúng một khối đầy đủ |
| `[2,3]` | Hai phần tử ở hai khối kề nhau |
| `[1,7]` | Hai phần lẻ và một khối giữa |
| `[0,8]` | Ba khối đầu đầy đủ, biên phải nằm trước khối cuối |
| `[9,9]` | Khối cuối ngắn, độ dài thật bằng 1 |
| `[0,9]` | Toàn mảng và tất cả khối |

Cùng một thuật toán nên đúng với B bằng 1, B bằng n và một vài B không chia hết n trên miền nhỏ. Những B đó có thể không tối ưu thời gian nhưng kiểm tra được cách chia đoạn độc lập với giả định “căn đẹp”.

### 15.2. Các chuỗi cập nhật độc lập

Mỗi hàng bắt đầu lại từ `[1,2,3,4,5]`. Constructor của chương trình chọn B bằng 2, nên khối cuối chỉ có vị trí 4.

| Chuỗi cập nhật | Mảng logic cần có | Tổng toàn mảng |
|---|---|---:|
| SET 2 -1 | `[1,2,-1,4,5]` | 11 |
| ADD 0 4 10; SET 2 -1 | `[11,12,-1,14,15]` | 51 |
| SET 2 -1; ADD 0 4 10 | `[11,12,9,14,15]` | 61 |
| ADD 1 3 -2 | `[1,0,1,2,5]` | 9 |
| ADD 2 3 4 | `[1,2,7,8,5]` | 23 |
| ADD 1 2 4 | `[1,6,7,4,5]` | 23 |
| ADD 4 4 7 | `[1,2,3,4,12]` | 22 |

Hai hàng ADD rồi SET và SET rồi ADD phân biệt thứ tự thời gian. Hai hàng tổng bằng 23 nhưng cập nhật các vị trí khác nhau cần được hỏi thêm từng điểm; chỉ tổng toàn mảng có thể che lỗi đoạn.

Hàng cuối kiểm tra độ dài khối thật. Nếu dùng B bằng 2 thay length bằng 1 để cập nhật blockSum, query trọn khối cuối có thể nhận 19 thay vì giá trị đúng 12.

### 15.3. Giá trị và giới hạn

| Trường hợp | Kết quả cần kiểm tra |
|---|---|
| n bằng 1, a[0] bằng -3; SET 0 0; ADD 0 0 -5 | SUM 0 0 bằng -5 |
| q bằng 0 | Không có dòng đầu ra |
| Mọi giá trị bằng 0, chỉ query | Mọi tổng bằng 0 |
| ADD d rồi ADD -d trên cùng đoạn | Trở lại cùng mảng logic |
| SET p bằng giá trị hiện hành | Tổng không đổi |
| Nhiều ADD toàn mảng trước một SET điểm | SET dùng giá trị logic có đủ tag |
| Nhiều giá trị lớn cùng dấu | Tổng phải dùng kiểu đủ rộng |

Nhãn 0 không phải một trạng thái “chưa có dữ liệu”. Giá trị âm không bị loại khỏi tổng. Các chương trình quy định mọi vị trí đã tồn tại ngay từ đầu, không có một cờ active riêng.

### 15.4. Hỏi điểm không nên sửa biểu diễn trong cài đặt này

Hai hàm rangeSum được khai báo const và không đẩy tag. Gọi SUM nhiều lần không làm raw, lazy hoặc blockSum đổi.

Một hiện thực khác có thể đẩy tag trong query mà vẫn đúng giá trị logic, nhưng khi đó phải chứng minh việc đẩy giữ tổng và tính chi phí O(B) khi nó xảy ra. Không dùng một kiểm tra “mảng nội bộ phải giữ nguyên” cho một cài đặt vốn đã quy định query có thể thay biểu diễn.

Ở hai chương trình đã cho, không có thay đổi nội bộ khi query nên có thể dùng tính bất biến ấy để tìm một phép gán viết nhầm trong hàm đọc.

## 16. Đối chiếu độc lập và kiểm tra bất biến

### 16.1. Mảng trực tiếp theo thời gian thuận

Với n nhỏ, giữ vector expected. Mỗi SET gán đúng một vị trí, mỗi ADD quét mọi vị trí của đoạn, mỗi SUM cộng trực tiếp. So từng kết quả với cấu trúc chia khối.

Không dùng cùng công thức blockSum + lazy làm bộ đối chiếu duy nhất, vì hai bản có thể cùng hiểu nhầm tổng khối đã chứa tag hay chưa. Mảng trực tiếp giữ giá trị thật ở mỗi ô, không có trạng thái trì hoãn.

### 16.2. Kiểm tra tất cả đoạn trên dữ liệu rất nhỏ

Sau mỗi cập nhật, hỏi mọi `[l,r]` hợp lệ và so với tổng trực tiếp. Có O(n^2) đoạn, phù hợp cho n rất nhỏ, không phải công việc của chương trình nộp trên n lớn.

Cách này phát hiện trường hợp tổng toàn mảng đúng nhưng dữ liệu trong một khối sai. Nó cũng kiểm tra các đoạn bắt đầu hoặc kết thúc đúng tại ranh giới khối, không cần chờ bộ query ngẫu nhiên tình cờ hỏi tới.

Vì query không sửa biểu diễn trong hai cài đặt, hỏi dày như vậy không làm mọi lazy bị đẩy xuống và che đi một trạng thái chờ cần thử. Dù vậy vẫn cần những chuỗi ADD liên tiếp trước SET để kiểm tra quan hệ raw với tag.

### 16.3. Kiểm tra dữ liệu từng khối

Với chương trình thứ nhất:

```text
blockSum[b] phải bằng tổng a[i] trên khối b.
```

Với chương trình có tag:

```text
raw[i] + lazy[i/B] phải bằng expected[i].
blockSum[b] phải bằng tổng expected[i] trên khối b.
blockSum[b] phải bằng tổng raw[i] + length(b)*lazy[b].
```

Ba đẳng thức giúp khoanh vùng: nếu giá trị điểm đúng nhưng blockSum sai, kiểm tra phép sửa tổng; nếu blockSum đúng nhưng điểm sai sau SET, kiểm tra việc trừ lazy; nếu chỉ khối cuối sai, kiểm tra length thật.

Không đòi raw phải bằng expected khi lazy khác 0. Raw là một thành phần của cách biểu diễn, không phải mảng logic đầy đủ trong bất biến đã chọn.

### 16.4. Quan hệ biến đổi giúp tạo thêm ca

Với tổng chính xác và kiểu không tràn:

- SUM `[l,r]` bằng SUM `[l,m]` cộng SUM `[m+1,r]` khi l không vượt m và m nhỏ hơn r.
- ADD d trên `[l,r]` làm tổng chính đoạn ấy tăng `(r-l+1)*d`.
- Hai ADD trên cùng đoạn hợp thành bằng cộng hai lượng.
- Hai cập nhật trên những đoạn không giao nhau có thể đổi thứ tự mà giữ cùng mảng cuối.
- Thêm c vào mọi giá trị đầu vào, đồng thời thêm c vào mọi giá trị SET, làm mỗi giá trị logic tăng c và mỗi SUM đoạn tăng `length*c`; các lượng ADD giữ nguyên.

Tính chất cuối cần đổi cả các lệnh gán. Nếu chỉ tăng đầu vào mà giữ nguyên các SET về giá trị cũ, mảng hai phép mô phỏng không còn lệch nhau một hằng số ở mọi nơi.

Không áp dụng tính đơn điệu của tổng theo độ dài đoạn khi có số âm. Thêm một phần tử âm có thể làm tổng nhỏ đi dù công thức cộng vẫn hoàn toàn đúng.

## 17. Những lỗi phổ biến và phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng sửa |
|---|---|---|
| Query cùng khối bị gấp đôi một phần | Xử lý cả biên trái và phải trên cùng miền | Có nhánh cùng khối hoặc duyệt mỗi khối giao đúng một lần |
| Chỉ sai ở khối cuối | Dùng B làm độ dài thật hoặc đi tới chỉ số >= n | Tính end và length theo n |
| SET sau ADD trả giá trị x + tag | Gán raw trực tiếp bằng x | Đặt raw bằng x-lazy theo bất biến |
| Query trọn khối đúng, query lẻ sai | Đọc raw mà bỏ tag | Dùng raw + lazy cho từng điểm |
| Query lẻ đúng, query trọn khối sai | Tổng khối chưa sửa hoặc cộng tag hai lần | Chốt blockSum có chứa lazy hay chưa |
| ADD toàn mảng vẫn quét mọi phần tử | Không dùng tag cho khối phủ trọn | Xử lý khối đầy đủ trong O(1) khi công thức cho phép |
| Min sau SET sai | Coi min giống tổng có thể sửa bằng delta | Dựng lại hoặc giữ cấu trúc đủ thông tin |
| Đếm <= x sai khi có giá trị bằng nhau | Dùng lower_bound hoặc mất số bản sao | Dùng upper_bound và dữ liệu có đủ lần xuất hiện |
| Sắp khối làm query theo vị trí sai | Sắp ngay mảng gốc thay vì bản phụ | Giữ riêng thứ tự gốc và danh sách sắp |
| Tổng lớn đổi dấu bất thường | Tràn số ở tổng, chênh lệch hoặc tích length*delta | Dùng toán hạng đủ rộng và suy cận trung gian |
| Lỗi chia cho 0 khi n nhỏ | B bằng 0 | B ít nhất 1, đồng thời chốt n dương hoặc xử lý rỗng riêng |

### 17.1. Wrong Answer

Tìm thao tác đầu tiên lệch mô hình mảng. Nếu là một query, hỏi các điểm và tổng mỗi khối trong đoạn ấy để biết raw, lazy hay blockSum đang sai.

Đặc biệt thử SET ngay sau nhiều ADD phủ toàn khối. Một chương trình chỉ cộng dồn có thể đúng lâu dài rồi mới lộ lỗi khi gán một điểm trong miền đang có tag.

Nếu chỉ sai ở ranh giới, viết rõ khoảng chỉ số được từng vòng lặp xử lý. Ba phần phải rời nhau và hợp đúng `[l,r]`. Không sửa dấu <= hoặc < chỉ theo kết quả mẫu mà chưa xác định phần tử nào bị bỏ hoặc tính hai lần.

### 17.2. Time Limit Exceeded

Đếm số phần tử thực sự được quét và số khối được đọc. Nếu mỗi khối đầy đủ vẫn bị quét B ô, toàn bộ đoạn có thể mất O(n), không còn O(B+n/B).

Nếu một SET gọi sắp lại cả khối, thời gian là O(B log B) cho bước ấy, không phải O(1) như bài tổng. Nếu có nhiều bộ dữ liệu, cộng chi phí build, làm mới và toàn bộ thao tác theo giới hạn cộng dồn của đề.

Khi cận sqrt(n) không đủ cho n, q và giới hạn chấm, chọn một thuật toán phù hợp hơn với loại truy vấn, thay vì chỉ điều chỉnh B rồi mặc định đã giảm được bậc. Các chương trình trong bài không công bố thời gian chạy đo được trên một hệ thống cụ thể.

### 17.3. Memory Limit Exceeded và Runtime Error

Phân rã khối thường dùng bộ nhớ tuyến tính, nhưng bản sao đã sắp, các bảng bitset hoặc danh sách tương thích có thể làm hệ số lớn. Cộng những cấu trúc thực sự đang tồn tại, gồm cả bản đầu vào còn giữ trong main.

Kiểm tra n dương theo constructor, số khối làm tròn lên và mọi vòng phần tử dừng ở n - 1. Nếu đề dùng chỉ số 1, chuyển đúng một lần hoặc thiết kế lại các công thức; `i/B` với chỉ số 1 không cho cùng nhóm như quy ước 0 đã dùng.

Các phép nhân chỉ số như `(block+1)*B` nằm an toàn trong giới hạn minh họa. Khi đổi miền lớn hơn nhiều, xét cận biểu thức trước khi gán vào một biến rộng. Tương tự, kiểu rộng của biến kết quả không sửa được một tích đã tràn trước đó.

## 18. Bài tập tự kiểm tra

### Câu 1

Với n bằng 10, B bằng 3, hãy ghi các khối và tách query `[1,7]` thành các phần lẻ, khối đầy đủ. Nếu query `[4,5]` chỉ nằm trong một khối, vì sao không xử lý nó thành hai biên độc lập?

### Câu 2

Trong mô hình tổng không có tag, a[p] đổi từ -9 thành 9. Tổng khối tăng bao nhiêu? Vì sao không cần quét cả khối để cập nhật?

### Câu 3

Một khối có raw là `[1,2,3]`, lazy bằng 10. Tổng logic bằng bao nhiêu? Nếu blockSum đã lưu tổng logic, query phủ toàn khối có được cộng thêm `3*lazy` không?

### Câu 4

Vẫn khối trên, gán phần tử giữa thành -1. Raw ở vị trí ấy phải thành bao nhiêu, và blockSum mới là bao nhiêu?

### Câu 5

Khối cuối chỉ có một phần tử nhưng B bằng 3. ADD 7 phủ khối ấy làm tổng tăng bao nhiêu? Điều gì sai nếu dùng độ dài B?

### Câu 6

Vì sao O(B+n/B) được cân bằng khi B cỡ sqrt(n)? Nếu mỗi SET cần sắp lại khối, có thể tiếp tục báo mọi SET O(1) như bài tổng không?

### Câu 7

Một khối có danh sách raw sắp xếp `[1,3,3,8]`, tag cộng bằng 5. Có bao nhiêu giá trị logic không lớn hơn 8? Cần dùng lower_bound hay upper_bound của ngưỡng nào?

### Câu 8

Vì sao cộng số giá trị phân biệt của từng khối không cho số giá trị phân biệt của một đoạn gồm nhiều khối? Hãy dùng hai khối `{1,2}` và `{2,3}`.

### Câu 9

Hai khối `[2,4]`, `[2,6]` có cùng gcd và độ dài. Sau ADD 2, gcd mới của chúng là gì? Điều đó nói gì về việc chỉ thêm một tag cộng cho thống kê gcd?

## 19. Đáp án tự đối chiếu

### Câu 1

Các khối là `[0,2]`, `[3,5]`, `[6,8]`, `[9,9]`. Query `[1,7]` quét 1,2; dùng tổng khối `[3,5]`; quét 6,7.

Query `[4,5]` chỉ có hai phần tử trong cùng khối. Nếu vòng biên trái và phải đều đi qua miền ấy mà không có nhánh riêng, các phần tử có thể được tính hai lần. Duyệt từng khối giao một lần hoặc xử lý riêng cùng khối đều tránh lỗi.

### Câu 2

Chênh lệch là `9-(-9) = 18`, nên tổng khối tăng 18. Mọi phần tử khác giữ nguyên và tổng có tính cộng, nên sửa bằng delta là đủ, O(1).

### Câu 3

Giá trị logic là `[11,12,13]`, tổng 36. blockSum đã bằng 36 nên query trả thẳng 36. Cộng thêm 30 sẽ tính tag hai lần và trả 66 sai.

### Câu 4

Raw giữa phải bằng `-1-10 = -11`. Giá trị cũ thật là 12, nên blockSum giảm 13, từ 36 xuống 23. Mảng logic mới là `[11,-1,13]`.

### Câu 5

Tổng tăng 7. Dùng B bằng 3 sẽ tăng 21, coi như có thêm hai phần tử giả ở ngoài mảng. Độ dài khối cuối phải được lấy từ các biên thật.

### Câu 6

Hai phần B và n/B có cùng bậc khi B cỡ sqrt(n), làm cận xấu nhất cỡ sqrt(n). Nếu SET sắp lại B phần tử, riêng thao tác ấy có cận O(B log(B+1)), không phải O(1). Cần tính lại tổng công việc và cách chọn B theo loại thao tác thật.

### Câu 7

Điều kiện raw + 5 không lớn hơn 8 tương đương raw không lớn hơn 3. Có ba phần tử 1,3,3. Dùng upper_bound của 3 để nhận số phần tử <=3; lower_bound chỉ đếm phần tử <3 và sẽ bỏ hai số 3.

### Câu 8

Hai khối có mỗi khối hai giá trị phân biệt, nhưng giá trị 2 xuất hiện ở cả hai. Tổng 2+2 bằng 4 đếm nó hai lần, trong khi hợp chỉ có `{1,2,3}`, tức 3 giá trị. Một số distinctCount không chứa đủ thông tin giao để ghép bằng phép cộng.

### Câu 9

Sau cộng, hai khối thành `[4,6]` với gcd 2 và `[4,8]` với gcd 4. Cùng gcd cũ bằng 2, cùng độ dài 2, cùng lượng cộng 2 nhưng thống kê mới khác nhau. Chỉ gcd và độ dài chưa đủ để cập nhật nhanh gcd trọn khối bằng một công thức; phải bổ sung cấu trúc hoặc dùng cách khác phù hợp.