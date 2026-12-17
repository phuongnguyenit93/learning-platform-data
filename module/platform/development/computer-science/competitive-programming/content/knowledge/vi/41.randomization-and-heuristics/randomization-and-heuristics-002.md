# Sử dụng sampling, shuffle và thứ tự ngẫu nhiên có mục đích

Trong lập trình thi đấu, ngẫu nhiên chỉ có ích khi ta biết **đang ngẫu nhiên hóa điều gì, lợi ích mong đợi là gì và điều gì vẫn phải đúng ở mọi lần chạy**. Lấy mẫu có thể giảm số ứng viên cần kiểm tra; xáo trộn có thể phá thứ tự đầu vào bất lợi; đổi thứ tự chạy một thuật toán tham lam có thể tìm được lời giải tốt hơn. Ba thao tác này không có cùng bảo đảm.

Bài học tập trung vào cách chọn và cài đặt chúng trong giới hạn thời gian, bộ nhớ, đồng thời phân biệt lỗi thuật toán với biến động do seed.

## 1. Chọn đúng vai trò cho ngẫu nhiên

| Nhu cầu | Thao tác phù hợp | Phải kiểm soát |
|---|---|---|
| Thử một số ứng viên thay vì duyệt tất cả | Sampling, tức lấy mẫu | Xác suất bỏ sót, phân bố lấy mẫu |
| Duyệt toàn bộ phần tử nhưng không muốn theo thứ tự đầu vào | Shuffle, tức xáo trộn | Mỗi hoán vị có được chọn đều hay không |
| Tìm nhiều lời giải tham lam khác nhau | Shuffle thứ tự xử lý rồi chạy lại | Tính hợp lệ, hàm mục tiêu, ngân sách số lần chạy |
| Chọn ngẫu nhiên trong một nhóm đồng hạng | Xáo trộn rồi sắp xếp ổn định theo khóa chính | Không phá thứ tự bắt buộc của khóa chính |

Cần phân biệt ba kiểu kết quả:

- **Đúng chắc chắn, thời gian ngẫu nhiên:** ví dụ chọn pivot ngẫu nhiên trong quicksort được cài đặt đúng. Mảng cuối cùng vẫn được sắp xếp đúng; số phép toán thay đổi.
- **Có xác suất trả lời sai:** ví dụ lấy vài ứng viên, không gặp ứng viên đúng rồi kết luận không tồn tại. Phải có giới hạn xác suất sai phù hợp.
- **Heuristic:** luôn tạo lời giải hợp lệ nhưng chất lượng thay đổi theo thứ tự. Nếu chưa có chứng minh, không được gọi kết quả là tối ưu hay gán cho nó một tỷ lệ xấp xỉ.

Shuffle một thuật toán sai không làm thuật toán ấy đúng. Chạy nhiều lần mà chưa thấy lỗi cũng không thay thế chứng minh.

## 2. Bộ sinh số và cách tái lập một lần chạy

Trong C++17, có thể dùng một bộ sinh chung rồi truyền nó vào các hàm:

```cpp
#include <bits/stdc++.h>
using namespace std;

mt19937_64 rng(123456789ULL);  // Seed cố định khi phát triển.

// Sinh số nguyên đều trong đoạn đóng [lo, hi], cần lo <= hi.
int random_int(int lo, int hi) {
    return uniform_int_distribution<int>(lo, hi)(rng);
}
```

Điểm cần nhớ:

1. `uniform_int_distribution<int>(lo, hi)` bao gồm cả hai đầu mút. Chọn chỉ số của mảng dài `n > 0` phải dùng `[0, n - 1]`, không phải `[0, n]`.
2. Không khởi tạo lại bộ sinh trong từng vòng lặp. Việc đặt lại cùng seed khiến chương trình lặp lại cùng dãy, không tạo các thử nghiệm mới.
3. Tránh dùng `rng() % n` để lấy chỉ số khi cần phân bố đều. Nếu số lượng đầu ra khả dĩ của bộ sinh không chia hết cho `n`, một số phần dư xuất hiện nhiều hơn các phần dư khác. Đây là thiên lệch modulo.
4. Khi cần đổi seed giữa các lần chạy, có thể lấy seed từ đồng hồ rồi ghi seed đó vào nhật ký cục bộ. Không in thông tin gỡ lỗi vào `stdout` của bài chấm tự động.

Ví dụ tạo và lưu seed:

```cpp
uint64_t seed =
    chrono::steady_clock::now().time_since_epoch().count();
mt19937_64 rng(seed);
cerr << "seed=" << seed << '\n';
```

Với cùng chương trình, cùng đầu vào và cùng môi trường thư viện, seed cố định giúp tái lập dãy lựa chọn. Không nên dựa vào việc `std::shuffle` hay các distribution cho cùng kết quả giữa mọi phiên bản thư viện chuẩn.

Các phân tích xác suất trong bài giả định những lựa chọn ngẫu nhiên đều và độc lập theo mô hình thuật toán. `mt19937_64` là bộ sinh giả ngẫu nhiên phục vụ tính toán, không phải công cụ bảo mật. Seed thay đổi không tự tạo ra một chứng minh chống mọi đầu vào bất lợi.

## 3. Lấy mẫu: trước hết phải xác định “đều trên cái gì”

### 3.1. Lấy mẫu theo vị trí khác lấy mẫu theo giá trị

Xét mảng:

```text
[7, 7, 7, 7, 2, 9]
```

- Chọn đều một **vị trí**: xác suất nhận giá trị `7` là `4/6`.
- Chọn đều một **giá trị phân biệt** trong `{2, 7, 9}`: xác suất nhận `7` chỉ là `1/3`.

Nếu mục tiêu là phát hiện một giá trị xuất hiện thường xuyên, chọn vị trí thường phù hợp hơn vì tần suất trong mảng được phản ánh vào xác suất trúng. Nếu mục tiêu là đại diện công bằng cho từng giá trị phân biệt, cách ấy lại không phù hợp.

Trước khi viết code, hãy mô tả một lần thử bằng câu cụ thể: “chọn đều một chỉ số trong mảng ban đầu”, “chọn đều một đỉnh chưa xử lý”, hay “chọn đều một phần tử trong dòng dữ liệu đã đọc”. Những phân bố này không thể thay thế tùy ý cho nhau.

### 3.2. Lấy mẫu có hoàn lại

Chọn chỉ số độc lập `k` lần trong `[0, n - 1]`. Một vị trí có thể xuất hiện nhiều lần.

Giả sử có `g` vị trí tốt trong tổng số `n` vị trí và đặt `p = g/n`. Khi các lần chọn độc lập:

```text
P(không gặp vị trí tốt sau k lần) = (1 - p)^k.
P(gặp ít nhất một vị trí tốt)     = 1 - (1 - p)^k.
```

Nếu biết `p >= rho > 0`, xác suất bỏ sót không quá `(1 - rho)^k`. Với `0 < rho < 1` và sai số mục tiêu `0 < epsilon < 1`, chọn:

```text
k >= ceil(ln(epsilon) / ln(1 - rho)).
```

Ví dụ:

| Tỷ lệ vị trí tốt tối thiểu | Số lần lấy mẫu | Giới hạn xác suất bỏ sót |
|---|---:|---:|
| `1/2` | 30 | `2^(-30) < 10^(-9)` |
| `1/10` | 132 | `0.9^132 < 10^(-6)` |
| `1/n` | `k` | `(1 - 1/n)^k` |

Dòng cuối giải thích vì sao lấy một số ít mẫu không phù hợp khi chỉ có đúng một đáp án ẩn trong mảng rất lớn. Không thể dùng công thức với `rho = 1/2` nếu đề không bảo đảm ít nhất nửa số vị trí là tốt.

Nếu `p = 1`, một lần chọn đã đủ. Nếu `g = 0`, không lượng mẫu hữu hạn nào tạo ra một vị trí tốt.

### 3.3. Lấy mẫu không hoàn lại

Chọn `k <= n` vị trí khác nhau. Nếu có `g` vị trí tốt và `k <= n - g`, xác suất bỏ sót là:

```text
C(n - g, k) / C(n, k)
= tích với i = 0..k-1 của (n - g - i) / (n - i)
<= (1 - g/n)^k.
```

Nếu `k > n - g`, xác suất bỏ sót bằng 0. Vì không chọn lại vị trí đã thất bại, lấy mẫu không hoàn lại không kém lấy mẫu có hoàn lại về xác suất gặp ít nhất một vị trí tốt với cùng `k`.

Không cần tính các tổ hợp khổng lồ bằng số nguyên trong code. Công thức dùng để phân tích; triển khai có thể chọn một trong các cách:

- Mảng đã ở trong bộ nhớ: shuffle danh sách chỉ số rồi lấy `k` chỉ số đầu.
- Muốn tránh hoán vị toàn bộ danh sách chỉ để lấy `k` phần tử: dùng Fisher–Yates một phần.
- Dữ liệu đến lần lượt hoặc chỉ muốn lưu `O(k)` phần tử: dùng reservoir sampling.

## 4. Fisher–Yates: shuffle đều, không phải đổi chỗ tùy tiện

### 4.1. Thuật toán

Duyệt từ cuối mảng về đầu. Tại bước `i`, chọn đều `j` trong `[0, i]` rồi đổi chỗ `a[i]` với `a[j]`:

```cpp
template<class T>
void fisher_yates(vector<T>& a, mt19937_64& rng) {
    // Giả sử kích thước mảng nằm trong miền biểu diễn của int.
    for (int i = static_cast<int>(a.size()) - 1; i > 0; --i) {
        int j = uniform_int_distribution<int>(0, i)(rng);
        swap(a[i], a[j]);
    }
}
```

Mỗi bước cố định một phần tử ở cuối vùng chưa xử lý. Mọi phần tử còn lại đều có cùng cơ hội được chọn cho vị trí đó. Với các phần tử được phân biệt bằng chỉ số ban đầu, xác suất tạo ra một hoán vị cụ thể là:

```text
1/n × 1/(n - 1) × ... × 1/2 = 1/n!.
```

Nếu mảng có giá trị trùng nhau, khái niệm “đều” ở đây áp dụng cho hoán vị của các phần tử có danh tính, không phải chọn đều mọi chuỗi giá trị tùy ý.

Độ phức tạp: `O(n)` thời gian, `O(1)` bộ nhớ phụ. Trong lời giải thực tế, thường chỉ cần:

```cpp
shuffle(a.begin(), a.end(), rng);
```

### 4.2. Vì sao đổi chỗ mỗi phần tử với một vị trí bất kỳ là sai?

Cách sau không sinh hoán vị đều:

```cpp
// Không dùng khi cần hoán vị đều.
for (int i = 0; i < n; ++i) {
    int j = uniform_int_distribution<int>(0, n - 1)(rng);
    swap(a[i], a[j]);
}
```

Với `n = 3`, có `3^3 = 27` chuỗi lựa chọn `j` có cùng xác suất nhưng chỉ có `3! = 6` hoán vị. Vì 27 không chia hết cho 6, không thể phân phối đều các chuỗi lựa chọn cho 6 hoán vị.

Sai khác nằm ở miền chọn `j`: Fisher–Yates chỉ chọn trong vùng chưa được cố định.

### 4.3. Chỉ cần k mẫu: Fisher–Yates một phần

Nếu có một mảng chỉ số, chỉ thực hiện `k` bước từ trái sang phải:

```cpp
vector<int> id(n);
iota(id.begin(), id.end(), 0);

for (int i = 0; i < k; ++i) {
    int j = uniform_int_distribution<int>(i, n - 1)(rng);
    swap(id[i], id[j]);
}
// id[0..k-1] là k chỉ số khác nhau được lấy đều không hoàn lại.
```

Cần `0 <= k <= n`. Các bước đổi chỗ mất `O(k)`, nhưng việc tạo `id` vẫn tốn `O(n)` thời gian và bộ nhớ. Nếu xáo trực tiếp mảng sẵn có, có thể tránh mảng chỉ số nhưng phải chấp nhận thay đổi thứ tự dữ liệu. Không nên gọi toàn bộ cách trên là `O(k)` nếu vẫn khởi tạo một vector dài `n`.

## 5. Reservoir sampling: lấy k phần tử mà không lưu toàn bộ dòng

Giả sử đọc `n` phần tử lần lượt và cần chọn đều `k` vị trí khác nhau, với `0 <= k <= n`.

- Giữ ngay `k` phần tử đầu.
- Khi đọc phần tử có chỉ số `i >= k`, chọn đều `j` trong `[0, i]`.
- Nếu `j < k`, thay phần tử ở ô `j` trong mẫu bằng phần tử mới.
- Nếu `j >= k`, bỏ qua phần tử mới.

```cpp
#include <bits/stdc++.h>
using namespace std;

// Đầu vào chứa đủ n số; 0 <= k <= n.
vector<long long> reservoir_sample(
    istream& in, int n, int k, mt19937_64& rng
) {
    vector<long long> sample;
    sample.reserve(k);

    for (int i = 0; i < n; ++i) {
        long long x;
        in >> x;

        if (i < k) {
            sample.push_back(x);
        } else if (k > 0) {
            int j = uniform_int_distribution<int>(0, i)(rng);
            if (j < k) sample[j] = x;
        }
    }
    return sample;
}
```

Thời gian `O(n)`, bộ nhớ phụ `O(k)`. Với `k = 0`, hàm vẫn đọc hết dữ liệu nhưng không giữ phần tử nào. Với `k = n`, nó giữ tất cả phần tử.

### Vì sao phân bố đúng?

Xét một bước cập nhật với `i >= k > 0`, sau khi đọc `i + 1` phần tử:

- Phần tử mới được giữ với xác suất `k/(i + 1)`.
- Một phần tử cũ, nếu đang nằm trong mẫu, bị thay với xác suất `1/(i + 1)`: đúng một giá trị của `j` trỏ vào ô chứa nó.
- Theo giả thiết quy nạp, xác suất một phần tử cũ thuộc mẫu trước bước này là `k/i`. Xác suất nó còn trong mẫu sau bước này là:

```text
(k/i) × (1 - 1/(i + 1)) = k/(i + 1).
```

Như vậy mọi vị trí có cùng xác suất được giữ. Để khẳng định mạnh hơn rằng mọi tập con `k` vị trí đều có cùng xác suất, có thể quy nạp theo hai trường hợp của một tập đích:

- Không chứa phần tử mới: mẫu cũ phải là chính tập đó và bước mới không thay ô nào.
- Có chứa phần tử mới: mẫu cũ phải gồm `k - 1` vị trí còn lại và một trong các vị trí cũ ngoài tập đích; phần tử dư ấy bị thay.

Cả hai trường hợp đều cho xác suất `1/C(i + 1, k)`. Vì thế đây là mẫu đều không hoàn lại, không chỉ là thuật toán làm cho từng phần tử có cùng xác suất riêng lẻ.

Kết quả trả về không nhất thiết theo thứ tự ban đầu. Nếu cần thứ tự ấy, lưu cặp `{chỉ_số, giá_trị}` trong mẫu rồi sắp xếp theo chỉ số. Hai phần tử có cùng giá trị vẫn có thể cùng xuất hiện vì chúng đến từ hai vị trí khác nhau.

## 6. Mẫu ứng dụng: lấy ứng viên rồi kiểm chứng chính xác

Cho mảng không rỗng `a` có `n <= 200000` phần tử. Ta muốn tìm một giá trị xuất hiện ở ít nhất `10%` số vị trí. Đây là ví dụ minh họa cơ chế lấy mẫu, không phải khẳng định đây là thuật toán tốt nhất cho bài đếm tần suất.

Chiến lược:

1. Chọn độc lập 132 chỉ số có hoàn lại.
2. Thu thập các giá trị tại những chỉ số đó.
3. Bỏ ứng viên trùng nhau để không đếm lại cùng một giá trị.
4. Với mỗi ứng viên, duyệt mảng đếm số lần xuất hiện chính xác.
5. Chỉ trả ứng viên khi nó thực sự đạt điều kiện.

```cpp
optional<long long> sampled_frequent(
    const vector<long long>& a, mt19937_64& rng
) {
    const int n = static_cast<int>(a.size());
    assert(n > 0);
    const int k = 132;

    vector<long long> candidates;
    candidates.reserve(k);

    uniform_int_distribution<int> pick(0, n - 1);
    for (int t = 0; t < k; ++t) {
        candidates.push_back(a[pick(rng)]);
    }

    sort(candidates.begin(), candidates.end());
    candidates.erase(
        unique(candidates.begin(), candidates.end()),
        candidates.end()
    );

    for (long long x : candidates) {
        int count = 0;
        for (long long value : a) {
            if (value == x) ++count;
        }
        if (10LL * count >= n) return x;
    }
    return nullopt;
}
```

### Bảo đảm thực sự của hàm

- Nếu hàm trả một giá trị, giá trị ấy **chắc chắn hợp lệ**, vì đã được đếm lại.
- Nếu tồn tại một giá trị hợp lệ cố định, xác suất không lấy trúng giá trị ấy không quá `0.9^132 < 10^(-6)`. Vì thế xác suất hàm không tìm được bất kỳ giá trị hợp lệ nào cũng không lớn hơn giới hạn này.
- Nếu trả `nullopt`, chỉ biết “chưa tìm thấy trong các mẫu”, **không có chứng minh rằng không tồn tại**.
- Nếu thật sự không có giá trị hợp lệ, mọi ứng viên đều bị loại và hàm trả `nullopt`.

Ví dụ mảng gồm 10 phần tử, trong đó giá trị `42` xuất hiện 2 lần: mỗi lần chọn có xác suất `2/10` trúng `42`. Không được tính xác suất này bằng số lượng giá trị phân biệt.

Với `d <= min(k, n)` ứng viên khác nhau, thời gian là `O(k log k + dn)`, bộ nhớ phụ `O(k)`, chưa tính mảng đầu vào. Việc kiểm chứng thường mới là phần tốn thời gian; “chỉ lấy 132 mẫu” không có nghĩa cả thuật toán chỉ tốn 132 phép toán.

Nếu hệ thống chấm yêu cầu đúng tuyệt đối, có thể dùng một bước dự phòng chính xác khi hàm trả `nullopt`. Riêng bài tìm giá trị có tần suất ít nhất `10%`, sắp xếp rồi đếm nhóm đã cho lời giải xác định `O(n log n)`; các kỹ thuật đếm khác cũng có thể phù hợp hơn. Lấy mẫu đáng cân nhắc khi chi phí xét mọi ứng viên rất lớn nhưng kiểm tra một ứng viên lại rẻ, hoặc đề cho phép xác suất sai đã được phân tích.

Không được tự đổi `nullopt` thành câu trả lời “không tồn tại” mà bỏ qua bản chất xác suất của thuật toán.

## 7. Thứ tự ngẫu nhiên: khi nào giúp và khi nào phá lời giải?

### 7.1. Phá cấu trúc đầu vào bất lợi

Một thuật toán có thể đúng với mọi thứ tự nhưng chạy chậm trên một số thứ tự đặc biệt. Ngẫu nhiên hóa thứ tự hoặc lựa chọn trong thuật toán đôi khi giúp phân bố công việc cân bằng hơn.

Ví dụ, quicksort dùng pivot ngẫu nhiên có thời gian kỳ vọng `O(n log n)` với khóa phân biệt, nhưng trường hợp xấu nhất vẫn có thể là `O(n^2)`. Nếu dữ liệu có nhiều khóa trùng nhau, cách chia đoạn cũng rất quan trọng; shuffle không sửa được một cách phân hoạch luôn đẩy gần hết phần tử sang một phía khi mọi khóa bằng nhau.

Chỉ nên nói “thời gian kỳ vọng tốt” khi đã có lập luận cho thuật toán cụ thể. Không có định lý tổng quát rằng shuffle đầu vào làm mọi thuật toán chạy nhanh.

### 7.2. Đổi thứ tự tham lam để tìm nghiệm khác

Xét bài toán tìm một tập đỉnh độc lập lớn trong đồ thị vô hướng: không có hai đỉnh được chọn nối bởi một cạnh. Với một thứ tự đỉnh cho trước:

1. Ban đầu chưa đỉnh nào bị chặn.
2. Duyệt theo thứ tự; nếu đỉnh chưa bị chặn thì chọn nó.
3. Chặn chính nó và mọi đỉnh kề với nó.

Kết quả luôn là một tập độc lập cực đại theo nghĩa **không thể thêm một đỉnh khác**, nhưng chưa chắc là tập độc lập **có nhiều đỉnh nhất**.

Ví dụ đồ thị có 5 đỉnh gồm một tâm và 4 lá, mỗi lá chỉ nối với tâm:

- Xử lý tâm trước: chọn được 1 đỉnh.
- Xử lý một lá trước: tâm bị chặn, sau đó chọn được cả 4 lá.

Thứ tự ảnh hưởng mạnh đến chất lượng, dù tính hợp lệ luôn giữ nguyên. Có thể shuffle thứ tự rồi chạy lại nhiều lần:

```text
best = lời giải hợp lệ ban đầu
lặp B lần:
    order = một hoán vị ngẫu nhiên của các đỉnh
    candidate = greedy(order)  // tạo trạng thái blocked mới hoàn toàn
    nếu candidate hợp lệ và tốt hơn best:
        best = candidate
trả best
```

Với danh sách kề, một lần chạy trên `n` đỉnh, `m` cạnh tốn `O(n + m)`, kể cả khởi tạo trạng thái và shuffle. Tổng ngân sách là `O(B(n + m))`; bộ nhớ `O(n + m)`.

Giữ nghiệm tốt nhất giúp chất lượng kết quả đã lưu không giảm khi chạy thêm. Tuy nhiên:

- Không có chứng minh thì không thể hứa “sau B lần sẽ tối ưu”.
- Một heuristic không tự trở thành lời giải cho bài chấm đúng/sai yêu cầu tối ưu.
- Với bài chấm điểm theo chất lượng, phải tuân theo thể thức, hàm điểm và giới hạn của chính bài đó.
- Tăng `B` có thể làm vượt thời gian; phải đo cả chi phí kiểm chứng và sao chép nghiệm.

### 7.3. Không phá thứ tự bắt buộc

Nếu chứng minh thuật toán yêu cầu xử lý theo thời điểm kết thúc tăng dần, khoảng cách tăng dần, hay một thứ tự tô pô, shuffle toàn bộ có thể làm sai lời giải.

Nếu chỉ muốn ngẫu nhiên hóa các phần tử bằng nhau theo khóa chính:

```cpp
shuffle(items.begin(), items.end(), rng);
stable_sort(items.begin(), items.end(),
    [](const Item& a, const Item& b) {
        return a.key < b.key;
    });
```

`Item` ở đây là kiểu dữ liệu của bài toán có trường `key`. `stable_sort` giữ thứ tự tương đối sau shuffle trong mỗi nhóm khóa bằng nhau, còn khóa chính vẫn được sắp đúng. Cách này chỉ hợp lệ nếu mọi thứ tự trong nhóm đồng hạng đều được chứng minh là chấp nhận được; nếu còn quy tắc phụ bắt buộc thì phải giữ cả quy tắc ấy.

Không gọi bộ sinh số ngay trong comparator:

```cpp
// Sai: kết quả so sánh cùng hai phần tử có thể thay đổi.
sort(items.begin(), items.end(),
    [&](const Item& a, const Item& b) {
        if (a.key != b.key) return a.key < b.key;
        return (rng() & 1) != 0;
    });
```

Comparator phải thỏa thứ tự yếu nghiêm ngặt. So sánh bằng tung đồng xu phá tính nhất quán và không đáp ứng yêu cầu của `sort`, chứ không phải một cách xáo trộn hợp lệ.

## 8. Lập ngân sách xác suất và thời gian cho toàn bài

### Nhiều truy vấn làm rủi ro cộng dồn

Nếu mỗi truy vấn có xác suất lỗi không quá `epsilon` và có `Q` truy vấn, xác suất có ít nhất một truy vấn lỗi không quá `Q × epsilon` theo chặn hợp. Chặn này không cần giả định độc lập giữa các truy vấn.

Ví dụ `Q = 100000`, mỗi truy vấn sai không quá `10^(-6)`: giới hạn cho toàn bộ lượt chạy chỉ là `0.1`, không còn nhỏ như con số cho một truy vấn. Muốn toàn bài sai không quá `delta`, có thể đặt mục tiêu mỗi truy vấn không quá `delta/Q`, rồi tính lại số mẫu và độ phức tạp.

### Chạy lại chỉ có ý nghĩa nếu lựa chọn thay đổi

- Đặt lại cùng seed trước mỗi lần thử sẽ lặp lại cùng lựa chọn.
- Lấy mẫu độc lập có hoàn lại và lấy mẫu từ cùng một hoán vị là hai mô hình khác nhau.
- Dùng chung một bộ sinh không phải lỗi; điều cần tránh là giả định độc lập cho những lựa chọn bị cố tình ràng buộc hoặc lặp lại.
- Thử nhiều seed có thể tăng độ tin cậy thực nghiệm, nhưng không cung cấp giới hạn sai số nếu chưa biết xác suất thành công một lần.

### Chọn ngân sách cố định trước khi chọn ngân sách theo đồng hồ

Số vòng `B` cố định dễ tái lập và phân tích hơn. Với heuristic chạy đến gần giới hạn thời gian, phải chừa thời gian đọc dữ liệu, ghi đáp án và hoàn thành một vòng xử lý. Không bắt đầu một vòng đắt tiền khi thời gian còn lại không đủ. Thời gian đo trên máy cá nhân không phải bảo đảm cho máy chấm.

Đối với bài yêu cầu đúng tuyệt đối và có lời giải xác định đủ nhanh, nên ưu tiên lời giải ấy thay vì đổi tính chắc chắn lấy vài phép toán chưa chắc cần tiết kiệm.

## 9. Kiểm thử có mục tiêu

Không chỉ kiểm tra “kết quả trông có vẻ ngẫu nhiên”. Cần tách hai nhóm:

### Kiểm tra tính đúng và bất biến

- Shuffle không làm mất hoặc thêm phần tử; multiset trước và sau phải giống nhau.
- Mẫu không hoàn lại không lặp **chỉ số**; giá trị trùng nhau vẫn hợp lệ.
- Reservoir trả đúng `k` phần tử khi `0 <= k <= n`.
- Mọi ứng viên được trả về đều qua bộ kiểm chứng chính xác.
- Mỗi lần heuristic bắt đầu với trạng thái mới, không mang `blocked`, điểm số hay các lựa chọn từ vòng trước.
- Giữ nghiệm ban đầu hợp lệ và không ghi đè nó bằng nghiệm kém hơn.

### Kiểm tra chất lượng và phân bố

Dùng seed cố định để tái lập lỗi, sau đó thử thêm nhiều seed trên các nhóm đầu vào:

| Nhóm dữ liệu | Mục tiêu kiểm tra |
|---|---|
| `n = 1`, `k = 0`, `k = n` khi được phép | Biên chỉ số và kích thước mẫu |
| Mọi giá trị bằng nhau | Phần tử trùng, phân hoạch, ứng viên lặp |
| Tất cả giá trị phân biệt | Trường hợp không có ứng viên thường xuyên khi n đủ lớn |
| Tỷ lệ vị trí tốt sát ngưỡng `rho` | Tình huống khó nhất trong chặn xác suất đã dùng |
| Dữ liệu tăng, giảm, chia thành khối | Kiểm tra giả định về thứ tự đầu vào |
| Đồ thị hình sao nhỏ | Quan sát tác động thứ tự lên greedy |
| Nhiều truy vấn liên tiếp | Tổng thời gian và rủi ro cộng dồn |

Với `n = 3`, có thể thống kê 6 hoán vị qua nhiều lần shuffle; với reservoir, thống kê tần suất mỗi tập chỉ số khi `n` và `k` nhỏ. Tần suất gần nhau là phép kiểm tra triển khai hữu ích, không phải chứng minh phân bố đều.

Nếu gặp Wrong Answer, lưu cả đầu vào và seed. Nếu gặp Time Limit Exceeded, đo phần lấy mẫu, kiểm chứng ứng viên, shuffle và chạy lại riêng biệt. Không tăng số lần thử một cách mù quáng: có thể lỗi nằm ở bộ kiểm chứng hoặc công thức độ phức tạp, không phải “chưa đủ may”.

## 10. Bài tập tự đối chiếu

### Đề bài

1. Một mảng có ít nhất `1/4` số vị trí tốt. Lấy mẫu độc lập có hoàn lại. Chọn số lần thử sao cho xác suất bỏ sót dưới `10^(-6)`.
2. Có 10 vị trí, trong đó 2 vị trí tốt. Lấy 3 vị trí khác nhau. Tính xác suất không gặp vị trí tốt và so với lấy 3 lần có hoàn lại.
3. Mảng `[5, 5, 5, 8]`: giải thích xác suất lấy được `5` khi chọn đều một vị trí và khi chọn đều một giá trị phân biệt.
4. Vì sao shuffle rồi chạy greedy 1000 lần vẫn chưa đủ để kết luận đã tìm được nghiệm tối ưu?
5. Một hàm lấy mẫu trả `nullopt` sau khi mọi ứng viên được lấy đều không hợp lệ. Cần thêm điều gì để có thể kết luận chắc chắn “không tồn tại”?

### Tự đối chiếu

1. Cần `(3/4)^k < 10^(-6)`. Giá trị `k = 49` đáp ứng; `k = 48` chưa đáp ứng.
2. Không hoàn lại: `C(8, 3)/C(10, 3) = 56/120 = 7/15`. Có hoàn lại: `(8/10)^3 = 0.512`. Mẫu không hoàn lại có xác suất bỏ sót thấp hơn.
3. Theo vị trí là `3/4`; theo hai giá trị phân biệt là `1/2`.
4. Có thể cả 1000 thứ tự đều dẫn đến nghiệm chưa tối ưu. Cần chứng minh, một tiêu chuẩn tối ưu có thể kiểm tra, hoặc một thuật toán chính xác; chỉ số lần chạy không đủ.
5. Cần bước dự phòng chính xác, duyệt hết một tập ứng viên đầy đủ đã được chứng minh, hoặc một chứng minh khác loại trừ mọi đáp án. Không được dùng riêng sự thất bại của một mẫu hữu hạn làm chứng minh không tồn tại.

## Kết luận

Trước khi dùng ngẫu nhiên, hãy trả lời bốn câu hỏi:

1. Ta chọn đều trên vị trí, giá trị, tập con hay hoán vị?
2. Ngẫu nhiên ảnh hưởng đến thời gian, xác suất đúng hay chất lượng nghiệm?
3. Có kiểm chứng chính xác hoặc bước dự phòng nào không?
4. Tổng số lần thử có vừa giới hạn thời gian, bộ nhớ và mức rủi ro của toàn bài không?

Lấy mẫu đúng phân bố, shuffle đúng Fisher–Yates và ngẫu nhiên hóa đúng phần thứ tự được phép mới là kỹ thuật. Chỉ thêm seed hoặc chạy lại nhiều lần thì chưa đủ.

