# Giải bài truy vấn bằng offline, nén tọa độ và Fenwick tree

Trong phần thực hành tổng hợp này, ta giải một bài đếm trên đoạn: với mỗi truy vấn, đếm các phần tử vừa nằm trong đoạn chỉ số được hỏi, vừa có giá trị nằm trong một khoảng cho trước. Bài toán kết hợp ba kỹ thuật, mỗi kỹ thuật có một vai trò riêng:

- **Offline:** đổi thứ tự xử lý truy vấn để chỉ phải duyệt mảng một lần từ trái sang phải.
- **Nén tọa độ:** biến các giá trị lớn, âm hoặc thưa thành chỉ số liên tiếp nhưng vẫn giữ quan hệ thứ tự.
- **Fenwick tree:** duy trì tần suất các giá trị đã đi qua và trả lời tổng tần suất theo khoảng.

Mục tiêu không chỉ là có mã nguồn chạy được. Người học cần giải thích được trạng thái cấu trúc dữ liệu ở từng thời điểm, các công thức trừ tiền tố và những ca kiểm thử có thể phát hiện lỗi lệch biên.

## 1. Đề bài thực hành

Cho mảng số nguyên `a[1..n]` không thay đổi trong suốt quá trình xử lý. Có `q` truy vấn độc lập. Mỗi truy vấn gồm bốn số `l, r, x, y`.

Hãy đếm số chỉ số `i` thỏa mãn đồng thời:

```text
l <= i <= r
x <= a[i] <= y
```

Hai đầu mút của cả hai khoảng đều được tính. Các phần tử có giá trị bằng nhau nhưng nằm tại các vị trí khác nhau được đếm riêng.

### Ràng buộc

- `1 <= n, q <= 200000`.
- `1 <= l <= r <= n`.
- `-10^9 <= a[i], x, y <= 10^9`.
- `x <= y`.
- Tất cả truy vấn có sẵn trong đầu vào; đáp án của truy vấn trước không tham gia giải mã truy vấn sau.
- Không có thao tác sửa mảng.
- Bộ nhớ cho phép: 256 MiB.

Hướng giải cần tránh duyệt lại từng đoạn truy vấn. Với quy mô này, ta hướng đến thời gian `O((n + q) log(n + q))` và bộ nhớ `O(n + q)`.

### Dữ liệu vào

- Dòng đầu chứa `n q`.
- Dòng thứ hai chứa `n` phần tử của mảng.
- Mỗi dòng trong `q` dòng tiếp theo chứa `l r x y`.

### Dữ liệu ra

In `q` dòng, mỗi dòng là đáp án của truy vấn tương ứng **theo thứ tự ban đầu**.

### Ví dụ

```text
Input
7 5
5 -2 5 10 0 -2 7
1 7 -2 5
2 5 1 9
3 6 -2 -2
4 4 10 10
1 3 6 8

Output
5
1
1
1
0
```

Ở truy vấn đầu, các vị trí hợp lệ là `1, 2, 3, 5, 6`. Ở truy vấn thứ hai, đoạn chỉ số `[2,5]` chứa `-2, 5, 10, 0`, nhưng chỉ có giá trị `5` nằm trong `[1,9]`.

> Hãy thử tự xây dựng công thức đưa một truy vấn đoạn về hai truy vấn tiền tố trước khi đọc phần lời giải dưới đây.

## 2. Vì sao cách trực tiếp không đủ?

Nếu duyệt mọi phần tử trong `[l,r]` để kiểm tra điều kiện giá trị, một truy vấn tốn `O(n)` trong trường hợp xấu nhất. Tổng cộng có thể lên đến `4 × 10^10` lần kiểm tra khi `n = q = 200000`.

Sắp xếp toàn bộ mảng theo giá trị cũng không tự giải quyết được bài toán: sau khi sắp xếp, các phần tử thuộc đoạn chỉ số ban đầu `[l,r]` không còn nằm cạnh nhau.

Một hướng khác là lưu bảng tiền tố cho từng giá trị. Nhưng số giá trị phân biệt có thể bằng `n`, nên bảng hai chiều cần `O(n^2)` ô. Ta cần giữ thông tin về cả **chỉ số** lẫn **giá trị** mà không lưu toàn bộ bảng đó.

Ý tưởng chính là quét theo một chiều, còn cấu trúc dữ liệu xử lý chiều còn lại.

## 3. Đưa đoạn chỉ số về hai tiền tố

Đặt:

```text
C(p, x, y) = số phần tử trong a[1..p] có giá trị thuộc [x,y]
C(0, x, y) = 0
```

Khi đó:

```text
answer(l, r, x, y) = C(r, x, y) - C(l-1, x, y)
```

Các vị trí từ `1` đến `l-1` xuất hiện trong cả hai tiền tố nên bị triệt tiêu; chỉ còn các vị trí `l..r`.

Thay mỗi truy vấn bằng hai **sự kiện**:

| Vị trí tiền tố p | Dấu cộng vào đáp án | Ý nghĩa |
|---|---:|---|
| r | +1 | Cộng số phần tử hợp lệ trong a[1..r] |
| l-1 | -1 | Trừ số phần tử hợp lệ trước l |

Mỗi sự kiện giữ thêm mã truy vấn `id` để cộng kết quả về đúng đáp án.

Vì mọi truy vấn đã biết trước, ta được phép sắp xếp các sự kiện theo `p` tăng dần. Với con trỏ `cur`, ta lần lượt thêm `a[cur+1]` vào cấu trúc dữ liệu cho đến khi `cur = p`. Sau đó mới trả lời sự kiện.

Đây là chỗ kỹ thuật offline giúp tiết kiệm: `cur` không bao giờ lùi, nên mỗi phần tử chỉ được thêm **một lần**, dù có nhiều truy vấn chồng lấn.

### Offline không có nghĩa là đổi thứ tự kết quả

Ta chỉ đổi thứ tự **tính toán**. Sau khi hoàn thành tất cả sự kiện, vẫn in `answer[0], answer[1], ...` theo mã truy vấn gốc.

Nếu đề buộc phải trả lời ngay trước khi đọc truy vấn tiếp theo, hoặc dùng đáp án cũ để giải mã truy vấn mới, ta không thể tùy ý áp dụng cách sắp xếp này.

## 4. Nén tọa độ theo giá trị

Giá trị `a[i]` có thể âm hoặc lớn đến `10^9`; không thể dùng trực tiếp làm chỉ số Fenwick.

Tạo mảng `values` gồm các giá trị **phân biệt** trong mảng gốc, sắp xếp tăng dần. Hạng của một phần tử là vị trí của nó trong `values` cộng một:

```text
rank(a[i]) = lower_bound(values, a[i]) - values.begin() + 1
```

Với ví dụ:

| Hạng Fenwick | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Giá trị gốc | -2 | 0 | 5 | 7 | 10 |

Mảng hạng tương ứng là `3, 1, 3, 5, 2, 1, 4`.

Nén tọa độ giữ quan hệ `<, <=, =`, không giữ khoảng cách số học. Điều đó đủ cho bài đếm theo khoảng giá trị. Các bản sao của cùng một giá trị có cùng hạng, nhưng mỗi bản sao vẫn tạo một lần tăng tần suất.

### Có cần đưa x và y vào tập nén không?

Không. Fenwick chỉ lưu những giá trị có thể được thêm vào, tức là các giá trị xuất hiện trong mảng. Biên truy vấn có thể không nằm trong `values`; ta tìm **số hạng cần lấy** bằng tìm kiếm nhị phân.

Đặt:

```text
lowCount  = lower_bound(values, x) - values.begin()
highCount = upper_bound(values, y) - values.begin()
```

- `lowCount` là số giá trị phân biệt nhỏ hơn `x`.
- `highCount` là số giá trị phân biệt nhỏ hơn hoặc bằng `y`.

Nếu `S(k)` là tổng tần suất ở các hạng từ `1` đến `k`, thì số phần tử có giá trị thuộc `[x,y]` là:

```text
S(highCount) - S(lowCount)
```

Chú ý: `lowCount` và `highCount` là **số lượng hạng**, có thể bằng `0` hoặc `m = values.size()`. Không cộng một khi dùng chúng làm tham số truy vấn tiền tố.

Ví dụ với `[x,y] = [1,9]`:

- Có hai giá trị phân biệt nhỏ hơn `1`: `-2,0`, nên `lowCount = 2`.
- Có bốn giá trị phân biệt không lớn hơn `9`: `-2,0,5,7`, nên `highCount = 4`.
- Cần lấy `S(4) - S(2)`, tức tần suất của `5` và `7`.

Cách dùng `lower_bound(x)` và `upper_bound(y)` còn tránh phải tính `x-1`. Điều này hữu ích khi mở rộng dữ liệu đến sát giới hạn kiểu số nguyên.

## 5. Fenwick tree giữ gì?

Ở thời điểm đã quét đến vị trí `cur`, ta muốn lưu:

```text
freq[k] = số phần tử trong a[1..cur] có hạng bằng k
```

Fenwick tree hỗ trợ hai phép:

1. `add(k, 1)`: thêm một phần tử có hạng `k`.
2. `sumPrefix(k)`: tổng tần suất các hạng `1..k`.

Cả hai phép đều tốn `O(log m)`. Khi `k = 0`, tổng tiền tố bằng `0`.

Cấu trúc bên trong sử dụng:

```text
lowbit(i) = i & (-i)
```

Ô `bit[i]` giữ tổng trên đoạn hạng `[i-lowbit(i)+1, i]`. Vì vậy:

- Khi cập nhật tại hạng `i`, đi lên bằng `i += lowbit(i)`.
- Khi lấy tổng tiền tố, đi xuống bằng `i -= lowbit(i)`.

Các hạng cập nhật phải bắt đầu từ `1`. Gọi `add(0, ...)` sẽ khiến bước nhảy bằng không và tạo vòng lặp không kết thúc.

### Hai loại chỉ số cần phân biệt

| Ký hiệu | Miền | Dùng vào đâu? |
|---|---|---|
| p hoặc cur | 0..n | Tiến độ quét trên vị trí của mảng gốc |
| rank(a[i]) | 1..m | Vị trí cập nhật trong Fenwick |
| lowCount, highCount | 0..m | Độ dài tiền tố hạng cần truy vấn |

Trong lời giải này, Fenwick được đánh chỉ số theo **giá trị đã nén**, không phải theo vị trí trong mảng.

## 6. Thuật toán hoàn chỉnh

1. Đọc mảng, sao chép các giá trị vào `values`, sắp xếp và loại trùng.
2. Tính hạng một-based của mỗi `a[i]`.
3. Với mỗi truy vấn:
   - Tính `lowCount`, `highCount`.
   - Tạo sự kiện `(r, id, +1, lowCount, highCount)`.
   - Tạo sự kiện `(l-1, id, -1, lowCount, highCount)`.
4. Sắp xếp sự kiện theo `p` tăng dần.
5. Khởi tạo Fenwick rỗng, `cur = 0`, mọi đáp án bằng `0`.
6. Với từng sự kiện:
   - Trong khi `cur < p`, tăng `cur` rồi thêm hạng của `a[cur]`.
   - Tính `count = sumPrefix(highCount) - sumPrefix(lowCount)`.
   - Cộng `sign × count` vào `answer[id]`.
7. In các đáp án theo `id`.

Các sự kiện có cùng `p` không làm thay đổi trạng thái Fenwick, nên thứ tự giữa chúng không quan trọng.

### Lần theo truy vấn thứ hai của ví dụ

Truy vấn `[l,r] = [2,5]`, `[x,y] = [1,9]` có hai sự kiện tại `p = 1` và `p = 5`.

| Sự kiện | Các phần tử đã quét | S(4) | S(2) | count | Đóng góp |
|---|---|---:|---:|---:|---:|
| p=1, dấu -1 | 5 | 1 | 0 | 1 | -1 |
| p=5, dấu +1 | 5, -2, 5, 10, 0 | 4 | 2 | 2 | +2 |

Kết quả cuối là `-1 + 2 = 1`. Đáp án tạm thời có thể âm khi sự kiện trừ được xử lý trước; không được chặn nó về `0`.

## 7. Chứng minh tính đúng đắn

### Bất biến của phép quét

Ngay trước khi trả lời một sự kiện tại `p`, Fenwick chứa đúng tần suất của các phần tử trong `a[1..p]`.

Ban đầu, `cur = 0` và Fenwick rỗng, nên bất biến đúng cho tiền tố rỗng. Khi cần tăng `cur` lên một, thuật toán thêm đúng một lần hạng của phần tử mới. Các sự kiện được sắp theo `p` tăng dần nên không cần xóa phần tử đã thêm. Khi vòng lặp dừng tại `cur = p`, bất biến tiếp tục đúng.

### Tính đúng của một sự kiện

Nén tọa độ bảo toàn thứ tự giá trị. Các hạng không vượt quá `highCount` tương ứng chính xác với giá trị `<= y`. Các hạng không vượt quá `lowCount` tương ứng chính xác với giá trị `< x`.

Theo bất biến, lấy hiệu hai tổng tần suất này đếm đúng số phần tử trong `a[1..p]` có giá trị thuộc `[x,y]`, tức `C(p,x,y)`.

### Tính đúng của một truy vấn

Hai sự kiện cộng vào đáp án lần lượt là `C(r,x,y)` và `-C(l-1,x,y)`. Hiệu của chúng loại đúng các vị trí trước `l`, giữ lại đúng các vị trí từ `l` đến `r`. Mỗi vị trí còn lại chỉ được đếm khi giá trị thuộc `[x,y]`.

Vì mỗi truy vấn được gắn mã riêng, các đóng góp không lẫn nhau. Thuật toán trả về đúng mọi đáp án.

## 8. Cài đặt C++17

```cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;

struct Fenwick {
    int n;
    vector<int64> bit;

    explicit Fenwick(int size) : n(size), bit(size + 1, 0) {}

    void add(int index, int64 delta) {
        for (int i = index; i <= n; i += i & -i) {
            bit[i] += delta;
        }
    }

    int64 sumPrefix(int index) const {
        int64 result = 0;
        for (int i = index; i > 0; i -= i & -i) {
            result += bit[i];
        }
        return result;
    }
};

struct Event {
    int p;
    int id;
    int sign;
    int lowCount;
    int highCount;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<int64> a(n + 1);
    vector<int64> values;
    values.reserve(n);

    for (int i = 1; i <= n; ++i) {
        cin >> a[i];
        values.push_back(a[i]);
    }

    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    int m = static_cast<int>(values.size());
    vector<int> rankOf(n + 1);

    for (int i = 1; i <= n; ++i) {
        rankOf[i] = static_cast<int>(
            lower_bound(values.begin(), values.end(), a[i])
            - values.begin()
        ) + 1;
    }

    vector<Event> events;
    events.reserve(2 * q);
    vector<int64> answer(q, 0);

    for (int id = 0; id < q; ++id) {
        int l, r;
        int64 x, y;
        cin >> l >> r >> x >> y;

        int lowCount = static_cast<int>(
            lower_bound(values.begin(), values.end(), x)
            - values.begin()
        );
        int highCount = static_cast<int>(
            upper_bound(values.begin(), values.end(), y)
            - values.begin()
        );

        events.push_back({r, id, +1, lowCount, highCount});
        events.push_back({l - 1, id, -1, lowCount, highCount});
    }

    sort(events.begin(), events.end(),
         [](const Event& left, const Event& right) {
             return left.p < right.p;
         });

    Fenwick fw(m);
    int cur = 0;

    for (const Event& event : events) {
        while (cur < event.p) {
            ++cur;
            fw.add(rankOf[cur], 1);
        }

        int64 count = fw.sumPrefix(event.highCount)
                    - fw.sumPrefix(event.lowCount);
        answer[event.id] += static_cast<int64>(event.sign) * count;
    }

    for (int id = 0; id < q; ++id) {
        cout << answer[id] << '\n';
    }

    return 0;
}
```

Ở bài đếm này, một đáp án cuối không vượt quá `n`; mã dùng `long long` cho giá trị và tổng để tránh vô tình thu hẹp kiểu khi mở rộng bài toán. Chỉ số vẫn dùng `int` vì chỉ chạy đến `n` hoặc `2q`.

Mã không cần xử lý riêng `p = 0`: vòng thêm phần tử không chạy và mọi tổng tần suất đều bằng không.

## 9. Phân tích tài nguyên

Gọi `m` là số giá trị phân biệt, `1 <= m <= n`.

| Công việc | Thời gian |
|---|---|
| Sắp xếp và loại trùng giá trị | O(n log n) |
| Tìm hạng của n phần tử | O(n log m) |
| Tìm hai biên cho q truy vấn | O(q log m) |
| Sắp xếp 2q sự kiện | O(q log q) |
| n lần cập nhật Fenwick và 4q lần lấy tổng | O((n+q) log m) |

Tổng thời gian là `O(n log n + q log q + (n+q) log m)`, có thể viết gọn là `O((n+q) log(n+q))`. Với miền chỉ có một giá trị, các thao tác Fenwick thực hiện trong thời gian hằng số; có thể hiểu các biểu thức logarithm trong bảng là ít nhất một bước.

Bộ nhớ gồm mảng đầu vào, mảng nén, hạng, Fenwick, `2q` sự kiện và `q` đáp án: `O(n+q)`. Không có bảng kích thước `n × m`.

Không nên cam kết thời gian chạy thực tế chỉ từ ký hiệu độ phức tạp: giới hạn thời gian và tốc độ máy chấm còn ảnh hưởng. Tuy nhiên, lời giải đã loại bỏ nút thắt `O(nq)`, dùng vùng nhớ tuyến tính và I/O có bộ đệm.

## 10. Tự tạo ca kiểm thử

Không chỉ kiểm tra ví dụ. Những ca sau nhắm vào các lỗi thường gặp của chính thuật toán này.

| Mảng | Truy vấn l r x y | Kết quả | Điều được kiểm tra |
|---|---|---:|---|
| [5] | 1 1 5 5 | 1 | n=1, hai biên bằng nhau |
| [5] | 1 1 6 9 | 0 | highCount=lowCount=m |
| [4,4,4] | 2 3 4 4 | 2 | Đếm số lần xuất hiện, không phải số giá trị khác nhau |
| [-5,0,8] | 1 3 -10 100 | 3 | Biên ngoài miền nén, lowCount=0 và highCount=m |
| [-5,0,8] | 1 3 1 7 | 0 | Biên không tồn tại trong tập nén |
| [-2,5] | 1 2 -2 5 | 2 | Tính cả hai đầu mút giá trị |
| [9,1,9] | 2 2 1 1 | 1 | Trừ đúng tiền tố l-1 |
| [2,7] | 1 2 -9 -1 | 0 | highCount=0 |
| [5,1,5] | 3 3 5 5 | 1 | Không lấy nhầm l thay cho l-1 |

Để kiểm tra việc khôi phục thứ tự, dùng mảng `[3,1,3]` và ba truy vấn theo thứ tự sau:

```text
1 3 3 3   -> 2
1 1 1 3   -> 1
2 2 3 3   -> 0
```

Các sự kiện sẽ bị sắp lại, nhưng đầu ra vẫn phải là `2, 1, 0`.

### Đối chiếu với lời giải vét cạn

Khi tự luyện, viết thêm một hàm đơn giản cho dữ liệu nhỏ:

```text
brute(l, r, x, y):
    result = 0
    for i = l .. r:
        if x <= a[i] and a[i] <= y:
            result += 1
    return result
```

Sinh nhiều mảng nhỏ, chẳng hạn `n <= 20`, với giá trị trong `[-3,3]` để thường xuyên có phần tử trùng. Sinh `l <= r`, `x <= y`, rồi so sánh từng đáp án của thuật toán offline với vét cạn.

Khi có sai khác, lưu toàn bộ đầu vào, mã truy vấn sai và hai đáp án. Thu nhỏ dữ liệu giúp nhìn ra lỗi biên nhanh hơn việc đọc một ca ngẫu nhiên rất lớn. Dùng ca lớn riêng để đo hiệu năng; vét cạn không dùng cho ca đó.

## 11. Đọc phản hồi hệ thống chấm

| Phản hồi | Điểm cần kiểm tra trước |
|---|---|
| Wrong Answer | Công thức r trừ l-1; lower_bound cho x và upper_bound cho y; cộng đúng dấu; in theo id |
| Time Limit Exceeded | Có duyệt lại đoạn từng truy vấn không; có sort trong vòng lặp truy vấn không; có gọi add(0,...) không |
| Memory Limit Exceeded | Có vô tình tạo bảng hai chiều hoặc cấp Fenwick theo giá trị gốc không |
| Runtime Error | Chỉ số hạng có nằm trong 1..m; vector có đủ m+1 ô; p có vượt n không |
| Compilation Error | Trình chấm có chọn C++17 và mã có đủ khai báo, kiểu và dấu ngoặc không |

Với Wrong Answer, hai lỗi trông rất giống nhau nhưng cần tách biệt:

- **Sai biên giá trị:** dùng `lower_bound(y)` sẽ bỏ các phần tử bằng `y`.
- **Sai biên vị trí:** trừ tiền tố `l` thay vì `l-1` sẽ loại mất phần tử tại `l`.

Đừng chỉ đổi công thức cho đến khi ví dụ đúng. Hãy xác nhận lại ý nghĩa của từng hàm tiền tố rồi dùng ca kiểm thử nhỏ nhắm đúng vào lỗi đó.

## 12. Phạm vi áp dụng và hướng mở rộng

Cách giải phù hợp khi mảng tĩnh, mọi truy vấn đã biết, và phép gộp dữ liệu hỗ trợ tính bằng hiệu các tiền tố.

- Nếu mỗi phần tử có trọng số `w[i]` và cần tổng trọng số, cập nhật `w[i]` thay vì `1`. Cần tính lại giới hạn tổng và chọn kiểu đủ rộng; nếu có trọng số âm, các tổng không còn là tần suất không âm.
- Nếu có cập nhật mảng xen kẽ truy vấn, lời giải hiện tại **không áp dụng nguyên trạng**. Đưa mọi truy vấn về một mảng cuối cùng sẽ làm mất trạng thái tại thời điểm truy vấn.
- Nếu hỏi giá trị nhỏ nhất trong khoảng, không thể thay tổng bằng min rồi vẫn dùng phép trừ hai tiền tố: min không có phép nghịch đảo tương ứng.
- Có thể nhìn mỗi phần tử như điểm `(i,a[i])`. Truy vấn là đếm điểm trong hình chữ nhật `[l,r] × [x,y]`. Phép quét xử lý trục chỉ số, Fenwick xử lý trục giá trị. Góc nhìn này giúp nhận diện các bài đếm điểm offline tương tự.

### Tự kiểm tra trước khi nộp

1. Vì sao tại sự kiện `p`, Fenwick không được chứa `a[p+1]`?
2. Vì sao cập nhật cần `rank + 1` từ vị trí zero-based, nhưng biên truy vấn lại không cộng một?
3. Nếu `x` nhỏ hơn mọi phần tử và `y` lớn hơn mọi phần tử, hiệu hai tổng Fenwick bằng bao nhiêu ở tiền tố `p`?
4. Vì sao không cần ưu tiên sự kiện dấu cộng trước dấu trừ khi chúng có cùng `p`?
5. Đâu là giả định bị phá vỡ nếu truy vấn sau được giải mã bằng đáp án truy vấn trước?

**Điểm cốt lõi:** tách hai chiều của bài toán. Dùng phép trừ tiền tố để loại biên trái theo vị trí, dùng offline để quét mỗi vị trí một lần, rồi dùng nén tọa độ và Fenwick để đếm đúng khoảng giá trị.
