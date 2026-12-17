# Tìm phần tử theo thứ tự bằng thông tin tích lũy

Một cấu trúc lưu tổng không chỉ trả lời “có bao nhiêu phần tử ở bên trái?”. Khi các số lượng không âm, nó còn có thể trả lời câu hỏi ngược: “phần tử thứ k nằm ở vị trí nào?”. Đây là nền tảng để tìm phần tử nhỏ thứ k trong một đa tập, trung vị, vị trí trống thứ k hoặc phần tử còn sống thứ k sau nhiều lần xóa.

Fenwick tree và segment tree đều có thể giải câu hỏi này trong O(log n) mỗi lần, nhưng cần dùng đúng ý nghĩa thông tin lưu ở nút. Nếu chỉ tìm kiếm nhị phân bên ngoài rồi gọi tổng tiền tố ở mỗi bước, thời gian thường thành O(log^2 n). Nếu cho phép tần suất âm, phép tìm theo tổng tích lũy có thể trả sai dù các truy vấn tổng vẫn đúng.

Bài này dùng chỉ số 1 trong các công thức tần suất, hạng k bắt đầu từ 1 và quy ước lấy vị trí đầu tiên có tổng tiền tố ít nhất k. Hai chương trình C++17 minh họa đa tập theo giá trị và danh sách còn sống theo vị trí. Các kết quả ví dụ là đối chiếu suy ra từ dữ liệu, không phải báo cáo đã chạy chương trình hoặc được hệ thống chấm chấp nhận.

## 1. Chốt thứ tự đang được hỏi

“Phần tử thứ k” cần một thứ tự cụ thể.

### 1.1. Thứ tự theo giá trị

Một đa tập có các phần tử:

```text
7, 2, 7, -3
```

Khi xếp tăng dần theo giá trị:

```text
Hạng 1: -3
Hạng 2: 2
Hạng 3: 7
Hạng 4: 7
```

Các bản sao được tính riêng. Phần tử nhỏ thứ 3 và thứ 4 có cùng giá trị 7. Nếu chỉ lưu một cờ cho mỗi giá trị phân biệt, chương trình sẽ giải bài thứ k trong tập giá trị khác nhau, không phải thứ k trong đa tập.

### 1.2. Thứ tự theo vị trí gốc

Một danh sách theo thứ tự gốc có giá trị:

```text
[8, 3, 8, -2, 5].
```

Nếu các vị trí 0, 2, 4 còn sống, danh sách hiện hành theo vị trí là `[8, 8, 5]`. Phần tử thứ 2 là giá trị 8 ở vị trí 2, không phải phần tử nhỏ thứ 2 theo giá trị.

Muốn chọn theo vị trí, mỗi lá lưu số phần tử còn sống tại một vị trí. Muốn chọn theo giá trị, mỗi lá lưu tần suất của một giá trị trong thứ tự tăng. Cách đi tìm giống nhau về số đếm, nhưng ý nghĩa chỉ số trả về khác nhau.

### 1.3. Ba câu hỏi có quan hệ nhưng không đồng nhất

| Câu hỏi | Thông tin cần có |
|---|---|
| Có bao nhiêu phần tử không lớn hơn x? | Tổng tần suất trên các giá trị <= x |
| Giá trị nhỏ thứ k là gì? | Vị trí đầu tiên có tổng tần suất đạt k |
| Phần tử ở vị trí p đang có hạng nào? | Số phần tử đứng trước p, rồi xét quy tắc phần tử trùng |

Một hàm trả chỉ số nén không tự trả giá trị gốc. Một hạng 1 không tự tương ứng chỉ số 0 trong mọi lớp cấu trúc. Nên đặt rõ quy ước trước khi viết các phép cộng hoặc trừ một đơn vị.

## 2. Biến thứ tự thành một bài toán tổng tiền tố

Giả sử có các vị trí đã được sắp theo đúng thứ tự cần xét, đánh số 1 đến M. Lưu:

```text
freq[p] = số phần tử hiện có tại vị trí p, với freq[p] >= 0.
P(0) = 0.
P(p) = freq[1] + ... + freq[p].
```

Tổng phần tử N bằng P(M). Với một hạng hợp lệ:

```text
1 <= k <= N,
```

vị trí của phần tử thứ k là:

```text
p nhỏ nhất sao cho P(p) >= k.
```

Tương đương:

```text
P(p - 1) < k <= P(p).
```

Những phần tử của vị trí p chiếm các hạng từ `P(p - 1) + 1` đến `P(p)`. Nếu freq[p] bằng 0, vị trí ấy không chiếm hạng nào.

### 2.1. Ví dụ có tần suất bằng 0 và nhiều bản sao

```text
p        1 2 3 4 5 6 7 8
freq[p]  0 2 0 1 3 0 1 1
P(p)     0 2 2 3 6 6 7 8
```

Các kết quả:

| k | Vị trí trả về | Lý do |
|---:|---:|---|
| 1 | 2 | Hai hạng đầu nằm ở vị trí 2 |
| 2 | 2 | Chưa vượt số bản sao tại vị trí 2 |
| 3 | 4 | P(3) bằng 2, P(4) bằng 3 |
| 4 | 5 | Vị trí 5 chiếm các hạng 4, 5, 6 |
| 5 | 5 | Vẫn là vị trí 5 |
| 6 | 5 | Vẫn là vị trí 5 |
| 7 | 7 | Bỏ qua vị trí 6 có tần suất 0 |
| 8 | 8 | Phần tử cuối |

k bằng 0 hoặc 9 không có phần tử tương ứng. Phải xử lý ngoài miền trước khi tìm, không dùng một chỉ số tùy ý như thể có đáp án.

### 2.2. Vì sao cần không âm?

Từ freq không âm, ta có:

```text
P(0) <= P(1) <= ... <= P(M).
```

Mệnh đề `P(p) >= k` chuyển từ false sang true, có thể có các đoạn bằng nhau do tần suất 0. Vị trí đầu tiên đạt ngưỡng vì thế có ý nghĩa rõ ràng.

Một cập nhật xóa dùng delta bằng -1 vẫn hợp lệ nếu tần suất sau cập nhật không âm. Điều bị cấm cho mô hình tìm thứ k là để **giá trị tần suất hiện hành** âm, không phải cấm mọi cập nhật có dấu âm.

### 2.3. Giá trị nhãn âm không làm tần suất âm

Các giá trị có thể là -100, 5, 1000000000000. Sau khi sắp, mỗi giá trị có một vị trí và một số lần xuất hiện không âm.

Dấu của nhãn không ảnh hưởng tính đơn điệu của tổng số lượng. Không nhầm giữa “giá trị phần tử có thể âm” với “khối lượng dùng để tìm theo tích lũy có thể âm”.

## 3. Cách cơ bản: tìm kiếm nhị phân trên chỉ số

Nếu có một cấu trúc trả P(p) trong O(log M), có thể tìm p đầu tiên có P(p) ít nhất k bằng tìm kiếm nhị phân:

```text
low = 1, high = M
Trong khi low < high:
    mid = low + (high - low)/2
    Nếu P(mid) >= k: high = mid
    Ngược lại: low = mid + 1
```

Giả định k đã được kiểm tra hợp lệ nên có đáp án trong `[1,M]`. Giữ mid khi tổng đủ vì đáp án có thể chính là mid; bỏ cả tiền tố tới mid khi tổng chưa đủ.

Có O(log M) lần tính P, mỗi lần O(log M), nên tổng O(log^2 M). Đây là một lời giải đúng dưới giả thiết không âm, có thể phù hợp nếu dữ liệu nhỏ hoặc giới hạn rộng.

Muốn O(log M), phải dùng trực tiếp cấu trúc các khối đã lưu trong cây. Không gọi lại một phép tính tiền tố đầy đủ ở mỗi mức rồi vẫn báo thời gian chỉ có một log.

## 4. Fenwick lưu những khối nào?

Với chỉ số từ 1, đặt:

```text
lowbit(p) = p & (-p), với kiểu chỉ số và miền phù hợp.
bit[p] = tổng freq trên [p - lowbit(p) + 1, p].
```

Ví dụ M bằng 8:

| Ô Fenwick | Miền mà ô chứa tổng |
|---:|---|
| bit[1] | `[1,1]` |
| bit[2] | `[1,2]` |
| bit[3] | `[3,3]` |
| bit[4] | `[1,4]` |
| bit[5] | `[5,5]` |
| bit[6] | `[5,6]` |
| bit[7] | `[7,7]` |
| bit[8] | `[1,8]` |

bit[p] không luôn là P(p). Chẳng hạn bit[6] chỉ là tổng hai vị trí 5 và 6, còn P(6) cần kết hợp thêm khối `[1,4]`.

Điều này cũng giải thích vì sao tìm thứ k bằng Fenwick cần một thứ tự thử khối đặc biệt. Không thể chọn một chỉ số tùy ý, xem bit[p] là tổng tiền tố rồi tìm kiếm như trên một mảng prefix đã có sẵn.

### 4.1. Cập nhật và tổng tiền tố

Mã khung với `1 <= p <= M`:

```cpp
void add(int p, long long delta) {
    for (; p <= M; p += p & -p) bit[p] += delta;
}

long long prefix(int p) const {
    long long sum = 0;
    for (; p > 0; p -= p & -p) sum += bit[p];
    return sum;
}
```

Giới hạn M trong các chương trình đủ nhỏ để các phép chỉ số không vượt int. Không gọi add ở p bằng 0: lowbit của 0 bằng 0, nên vòng lặp không tiến.

Prefix(0) trả 0, phù hợp cơ sở toán học. Prefix(p) yêu cầu p không vượt M nếu mã không kiểm tra lại cận trước khi đọc mảng.

## 5. Tìm trực tiếp trên Fenwick bằng các lũy thừa của 2

Ta tìm chỉ số lớn nhất idx có:

```text
P(idx) < k ban đầu.
```

Kết quả là idx + 1. Trong lúc đi, có thể giữ k còn lại sau khi trừ những khối đã chấp nhận.

Khởi tạo idx bằng 0. Thử các bước là lũy thừa của 2 từ lớn xuống nhỏ. Với mỗi step:

```text
next = idx + step.
Nếu next <= M và bit[next] < k còn lại:
    Chấp nhận khối ấy.
    idx = next.
    k -= bit[next].
```

Nếu tổng khối bằng k còn lại, không được bỏ qua: phần tử cần tìm nằm trong khối ấy. Đây là lý do dùng `<`, không dùng `<=`.

### 5.1. Vì sao bit[next] đúng là khối tiếp theo?

Trước lượt step, idx được ghép từ những bước lớn hơn đã thử, nên idx là bội của `2*step`. Vì thế next bằng idx + step có lowbit đúng bằng step.

Ô bit[next] chứa đoạn:

```text
[idx + 1, idx + step].
```

Đó chính là phần mới cần xét ngoài tiền tố đã chấp nhận. Khi quyết định đi tới next, tổng tiền tố tăng thêm bit[next], nên có thể trừ lượng ấy khỏi k còn lại.

Sau lượt này, idx là bội của step, đúng điều kiện cần trước bước tiếp theo bằng step/2. Cấu trúc căn chỉnh theo lũy thừa của 2 bảo đảm ta không cộng chồng các khối hoặc bỏ khoảng trống.

### 5.2. Bất biến ngưỡng

Gọi K là hạng ban đầu. Sau mỗi khối được chấp nhận:

```text
P(idx) < K.
k còn lại = K - P(idx), nên vẫn dương.
```

Nhờ prefix không giảm, có thể tìm lần lượt từng bit của chỉ số lớn nhất thỏa điều kiện. Sau bước 1 cuối cùng, không còn vị trí lớn hơn idx nào giữ tiền tố dưới K; vị trí đầu tiên đạt ngưỡng là idx + 1.

k hợp lệ bảo đảm idx + 1 không vượt M và vị trí ấy có tần suất dương. Những ô tần suất 0 được bỏ qua tự nhiên khi chúng không làm tổng chạm ngưỡng.

### 5.3. Theo dõi k bằng 5 trong ví dụ tám vị trí

Với freq là `[0,2,0,1,3,0,1,1]`:

| step | idx trước | next | bit[next] | k còn lại trước | Quyết định |
|---:|---:|---:|---:|---:|---|
| 8 | 0 | 8 | 8 | 5 | Không đi, khối đã đủ |
| 4 | 0 | 4 | 3 | 5 | Đi tới 4, k còn 2 |
| 2 | 4 | 6 | 3 | 2 | Không đi |
| 1 | 4 | 5 | 3 | 2 | Không đi |

Cuối cùng idx bằng 4, trả 5. P(4) bằng 3 và P(5) bằng 6, nên hạng 5 nằm đúng tại vị trí 5.

### 5.4. Chọn bước đầu khi M không là lũy thừa của 2

Chọn lũy thừa của 2 lớn nhất không vượt M. Mỗi next vượt M bị bỏ qua, nên không cần padding bảng Fenwick tới một lũy thừa.

Với M dương, có thể tính bước đầu mà tránh nhân đôi quá miền bằng:

```cpp
int step = 1;
while (step <= M / 2) step *= 2;
```

Khi M bằng 0, không có hạng hợp lệ; kiểm tra phải trả không có đáp án trước khi chạy phần tìm. Không dùng một hàm tìm bit cao nhất trên 0 nếu hàm ấy không định nghĩa cho đối số 0.
## 6. Nén tọa độ cho thứ tự theo giá trị

Nếu giá trị phần tử có thể lớn hoặc âm, không cấp phát một ô theo từng số nguyên trong toàn miền. Với dữ liệu đã biết trước, gom mọi giá trị có thể được INSERT, sắp tăng và loại trùng thành:

```text
coordinate[0] < coordinate[1] < ... < coordinate[M - 1].
```

Giá trị coordinate[p - 1] được gắn với vị trí Fenwick p. Tần suất tại p là số bản sao hiện hành của giá trị ấy.

Nén tọa độ bảo toàn thứ tự so sánh, không bảo toàn khoảng cách số học. Với bài thứ k chỉ cần thứ tự và số lượng, nên điều đó đủ.

### 6.1. Chỉ cần nén những giá trị có thể được thêm

Một giá trị chỉ xuất hiện trong COUNT x không bắt buộc nằm trong coordinate. Có thể dùng upper_bound để biết bao nhiêu giá trị nén không vượt x, rồi lấy tổng tần suất tiền tố tương ứng.

Với ERASE x, tìm lower_bound và xác nhận giá trị tìm được bằng x. Nếu không có trong coordinate, x chưa từng là một giá trị có thể thêm trong chuỗi thao tác và việc xóa có thể được xử lý là không đổi theo quy định bài.

Tất cả coordinate được tạo trước, nhưng tần suất ban đầu vẫn bằng 0. Không đưa các INSERT tương lai vào trạng thái hiện tại chỉ vì giá trị của chúng đã được dùng để nén.

### 6.2. Đếm nhỏ hơn và không lớn hơn

```text
lower_bound(coordinate, x): số giá trị nén nhỏ hơn x.
upper_bound(coordinate, x): số giá trị nén không lớn hơn x.
```

Nếu số giá trị ấy là c, prefix(c) cho tổng tần suất của chúng. c có thể bằng 0 hoặc M, đều hợp lệ cho hàm prefix.

Cần phân biệt số **giá trị nén** c với số **phần tử đa tập** prefix(c). Với tần suất lặp, hai số không bằng nhau nói chung.

### 6.3. Hạn chế của việc đọc trước để nén

Chương trình dưới đây biết trước mọi lệnh, đọc một lần để nén rồi mô phỏng lại đúng thứ tự. Điều đó phù hợp với đầu vào tĩnh cho sẵn cả chuỗi thao tác.

Nếu thao tác tiếp theo phụ thuộc một câu trả lời phải xuất ngay trong giao thức tương tác, hoặc giá trị mới chưa thể biết trước, cách nén này không tự áp dụng. Có thể cần cấu trúc thứ tự động, cây đoạn động trên một miền đã biết hoặc cách xử lý khác theo ràng buộc.

## 7. C++17: đa tập có INSERT, ERASE, KTH và COUNT

### 7.1. Quy định

Đa tập ban đầu rỗng. Có q lệnh:

- `INSERT x`: thêm một bản sao giá trị x.
- `ERASE x`: xóa đúng một bản sao nếu có; nếu không có thì không đổi.
- `KTH k`: in giá trị nhỏ thứ k, hạng từ 1. Nếu k không hợp lệ thì in INVALID.
- `COUNT x`: in số phần tử hiện hành không lớn hơn x, tính đủ mọi bản sao.

Giới hạn:

```text
0 <= q <= 200000
|x| <= 10^12
|k| <= 10^18
```

Mỗi lệnh có đúng một đối số nguyên. Toàn bộ đầu vào đã có sẵn, không có thao tác tương tác dựa vào câu trả lời trước.

### 7.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class Fenwick {
    int n;
    vector<long long> bit;

public:
    explicit Fenwick(int size) : n(size), bit(size + 1, 0) {}

    void add(int position, long long delta) {
        // Tien dieu kien: 1 <= position <= n.
        for (int p = position; p <= n; p += p & -p) {
            bit[p] += delta;
        }
    }

    long long prefix(int position) const {
        // Tien dieu kien: 0 <= position <= n.
        long long sum = 0;
        for (int p = position; p > 0; p -= p & -p) {
            sum += bit[p];
        }
        return sum;
    }

    int kth(long long k) const {
        if (k <= 0 || k > prefix(n)) return -1;

        int index = 0;
        int step = 1;
        while (step <= n / 2) step *= 2;

        for (; step > 0; step /= 2) {
            int next = index + step;
            if (next <= n && bit[next] < k) {
                index = next;
                k -= bit[next];
            }
        }
        return index + 1;
    }
};

struct Command {
    string type;
    long long argument;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;
    vector<Command> commands(q);
    vector<long long> coordinate;
    coordinate.reserve(q);

    for (Command &command : commands) {
        cin >> command.type >> command.argument;
        if (command.type == "INSERT") {
            coordinate.push_back(command.argument);
        }
    }

    sort(coordinate.begin(), coordinate.end());
    coordinate.erase(unique(coordinate.begin(), coordinate.end()),
                     coordinate.end());
    int m = int(coordinate.size());
    Fenwick tree(m);
    vector<long long> frequency(m, 0);

    for (const Command &command : commands) {
        long long x = command.argument;

        if (command.type == "INSERT") {
            int position = int(lower_bound(coordinate.begin(),
                                           coordinate.end(), x)
                               - coordinate.begin());
            ++frequency[position];
            tree.add(position + 1, 1);
        } else if (command.type == "ERASE") {
            int position = int(lower_bound(coordinate.begin(),
                                           coordinate.end(), x)
                               - coordinate.begin());
            if (position < m && coordinate[position] == x &&
                frequency[position] > 0) {
                --frequency[position];
                tree.add(position + 1, -1);
            }
        } else if (command.type == "KTH") {
            int position = tree.kth(x);
            if (position == -1) {
                cout << "INVALID\n";
            } else {
                cout << coordinate[position - 1] << '\n';
            }
        } else {
            // Dau vao bao dam lenh con lai la COUNT.
            int countOfCoordinates = int(
                upper_bound(coordinate.begin(), coordinate.end(), x)
                - coordinate.begin()
            );
            cout << tree.prefix(countOfCoordinates) << '\n';
        }
    }
}
```

### 7.3. Những chi tiết bảo vệ bất biến

Mọi INSERT đều tìm thấy giá trị trong coordinate vì tất cả giá trị của những lệnh ấy đã được gom trước. ERASE chỉ cập nhật -1 khi tần suất dương, nên các tần suất sau mỗi thao tác đều không âm.

Hàm kth tự kiểm tra miền bằng tổng hiện hành prefix(n). Khi n của Fenwick bằng 0, tổng bằng 0 và không k nào hợp lệ; hàm trả -1 trước phần tìm. Các lệnh COUNT trên đa tập chưa có giá trị nào vẫn có thể gọi prefix(0) và nhận 0.

Hàm kth trả vị trí Fenwick từ 1. Truy cập coordinate dùng position - 1. Nếu dùng trực tiếp coordinate[position], giá trị trả về sẽ lệch hoặc vượt mảng ở phần tử cuối.

Các biến tổng và k dùng long long. Theo giới hạn q, tổng tần suất thực tế không vượt q, nhưng một k đầu vào không hợp lệ có thể lớn hơn rất nhiều và vẫn phải được đọc đúng để từ chối.

### 7.4. Ví dụ

Đầu vào:

```text
12
INSERT 7
INSERT 2
INSERT 7
INSERT -3
KTH 3
COUNT 2
ERASE 7
KTH 3
ERASE -3
KTH 1
KTH 3
COUNT 7
```

Đầu ra cần có:

```text
7
2
7
2
INVALID
2
```

Sau bốn INSERT, đa tập xếp tăng là `[-3,2,7,7]`. ERASE 7 bỏ một bản, còn `[-3,2,7]`, nên KTH 3 vẫn là 7. Sau ERASE -3 còn `[2,7]`; hạng 3 lúc này không tồn tại.

### 7.5. Chứng minh và chi phí

Tần suất ban đầu đúng cho đa tập rỗng. INSERT tăng đúng một vị trí giá trị; ERASE chỉ giảm đúng một bản sao hiện có. Fenwick duy trì tổng của cùng bảng tần suất, nên COUNT trả đúng số lượng không vượt x.

Khi KTH hợp lệ, tần suất không âm cho tổng tiền tố đơn điệu. Phép tìm theo khối trả đúng vị trí đầu tiên đạt k, và ánh xạ coordinate trả lại giá trị gốc. Không có thao tác nào thay đổi trạng thái ngoài thứ tự gốc, dù việc nén đã đọc trước các giá trị tương lai.

Sắp coordinate tốn `O(q log(q + 1))` trong trường hợp xấu nhất. Mỗi lệnh sau đó có số lượng hằng số thao tác tìm kiếm hoặc Fenwick O(log(M + 1)), với M không vượt q. Kiểm tra tổng trước kth thêm một lần prefix nhưng vẫn giữ O(log(M + 1)), không phải nhân hai log.

Tổng thời gian có cận `O(q log(q + 1))`, bộ nhớ O(q + M) cho lệnh, tọa độ, tần suất và Fenwick. Không chỉ báo O(M) nếu chương trình đang giữ toàn bộ commands để mô phỏng lại sau nén.

## 8. Segment tree: đi theo số lượng ở nhánh trái

Xây cây đoạn trên các vị trí theo đúng thứ tự cần chọn. Mỗi lá p lưu freq[p], mỗi nút lưu tổng tần suất các lá trong đoạn của nó.

Tại nút hiện tại, giả sử muốn chọn phần tử thứ k trong những phần tử của đoạn đó. Gọi leftCount là số lượng của con trái:

```text
Nếu k <= leftCount:
    Đi con trái, giữ k.
Ngược lại:
    Đi con phải, thay k bằng k - leftCount.
```

Tất cả phần tử của nửa trái đứng trước mọi phần tử của nửa phải. Nếu nửa trái có đủ k phần tử thì đáp án ở đó. Nếu không, bỏ đúng leftCount phần tử của nửa trái và tìm hạng còn lại trong nửa phải.

### 8.1. Bất biến khi đi xuống

Ở mỗi node:

```text
1 <= k <= tổng số phần tử của đoạn hiện tại.
Đáp án toàn cục nằm trong đoạn này.
k là hạng của đáp án khi chỉ xét các phần tử trong đoạn.
```

Tần suất không âm bảo đảm leftCount không âm và không vượt tổng node. Nếu đi phải, k mới dương và không vượt số lượng con phải. Nếu đi trái, k nằm đúng miền của con trái.

Khi tới lá, toàn bộ các hạng trong node thuộc cùng một vị trí, nên lá ấy là vị trí cần trả. Có O(log M) mức; mỗi mức đọc một số đếm và chọn một nhánh, không gọi một truy vấn tổng đoạn đầy đủ ở mỗi mức.

### 8.2. Tổng gốc dùng để kiểm tra miền

Trước khi đi xuống:

```text
Nếu k <= 0 hoặc k > tổng ở gốc: không có đáp án.
```

Bỏ bước này có thể dẫn tới đi vào một lá tần suất 0 hoặc một lá đệm không có đối tượng thật. Một hàm lúc nào cũng trả được một lá chưa chứng minh hạng đó tồn tại.

### 8.3. Padding không tự tạo phần tử

Trong cây lặp, thường chọn base là lũy thừa của 2 không nhỏ hơn số vị trí thật. Các lá sau miền thật phải có số lượng 0.

Nếu mọi số lượng không âm và k đã được kiểm tra không vượt tổng, phép đi xuống không thể kết thúc ở lá đệm 0: bất biến k dương không cho đi tới một đoạn tổng bằng 0.

Khởi tạo các lá đệm bằng 1 sẽ thêm những phần tử giả và làm kết quả cuối sai. Đây là lỗi dễ xuất hiện nếu dùng fill cho toàn bộ mảng lá mà không tách miền thật.
## 9. C++17: lấy và xóa phần tử còn sống thứ k

### 9.1. Quy định

Cho một danh sách ban đầu gồm n giá trị theo đúng thứ tự đầu vào. Mỗi truy vấn k hỏi lấy phần tử thứ k trong danh sách hiện hành, in giá trị của nó rồi xóa chính vị trí ấy.

Nếu k không hợp lệ, in INVALID và không xóa gì. Giá trị bằng nhau ở các vị trí khác nhau vẫn là những phần tử riêng.

Đầu vào:

```text
n q
n giá trị của danh sách
q số k, mỗi số là một truy vấn
```

Giới hạn:

```text
0 <= n, q <= 200000
|value[i]| <= 10^12
|k| <= 10^18.
```

Danh sách ban đầu có thể rỗng. Phần tử thứ k được xét theo thứ tự các vị trí còn sống, không sắp lại theo giá trị.

### 9.2. Số lượng lá và giá trị được tách riêng

Lá ở vị trí i lưu 1 nếu phần tử đó còn sống, 0 nếu đã bị xóa. Mảng value giữ giá trị gốc để in sau khi tìm được vị trí.

Một giá trị -2 vẫn có số lượng lá bằng 1 khi còn sống. Không đặt value[i] vào cây tổng dùng để chọn thứ k, vì tổng các giá trị không phải số phần tử và còn có thể giảm khi thêm số âm.

### 9.3. Chương trình

```cpp
#include <iostream>
#include <vector>
using namespace std;

class AliveTree {
    int base;
    vector<int> count;

public:
    explicit AliveTree(int n) : base(1) {
        while (base < n) base *= 2;
        count.assign(2 * base, 0);
        for (int i = 0; i < n; ++i) count[base + i] = 1;
        for (int node = base - 1; node >= 1; --node) {
            count[node] = count[node * 2] + count[node * 2 + 1];
        }
    }

    int kth(long long k) const {
        if (k <= 0 || k > count[1]) return -1;

        int node = 1;
        while (node < base) {
            int left = node * 2;
            if (k <= count[left]) {
                node = left;
            } else {
                k -= count[left];
                node = left + 1;
            }
        }
        return node - base; // Vi tri goc tu 0.
    }

    void removeAt(int position) {
        // Nguoi goi chi truyen vi tri con song do kth tra ve.
        int node = base + position;
        count[node] = 0;
        for (node /= 2; node >= 1; node /= 2) {
            count[node] = count[node * 2] + count[node * 2 + 1];
        }
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> value(n);
    for (long long &x : value) cin >> x;

    AliveTree tree(n);
    for (int query = 0; query < q; ++query) {
        long long k;
        cin >> k;
        int position = tree.kth(k);
        if (position == -1) {
            cout << "INVALID\n";
        } else {
            cout << value[position] << '\n';
            tree.removeAt(position);
        }
    }
}
```

Khi n bằng 0, base vẫn là 1 và count[1] bằng 0. Hàm kth từ chối mọi k nên không truy cập value của danh sách rỗng. Khi n không phải lũy thừa của 2, các lá đệm giữ 0 đúng như bất biến.

Hàm kth của lớp này trả **vị trí gốc từ 0**, khác hàm Fenwick trước trả vị trí nội bộ từ 1. Cả hai quy ước đều hợp lệ khi hợp đồng và nơi dùng nhất quán; không lấy một phép trừ 1 từ lớp khác đưa sang theo thói quen.

### 9.4. Ví dụ

Đầu vào:

```text
5 7
8 3 8 -2 5
3 1 4 3 1 1 1
```

Diễn biến:

| Truy vấn k | Danh sách trước truy vấn | Kết quả | Danh sách sau truy vấn |
|---:|---|---|---|
| 3 | `[8,3,8,-2,5]` | 8 ở vị trí gốc 2 | `[8,3,-2,5]` |
| 1 | `[8,3,-2,5]` | 8 ở vị trí gốc 0 | `[3,-2,5]` |
| 4 | `[3,-2,5]` | INVALID | `[3,-2,5]` |
| 3 | `[3,-2,5]` | 5 | `[3,-2]` |
| 1 | `[3,-2]` | 3 | `[-2]` |
| 1 | `[-2]` | -2 | `[]` |
| 1 | `[]` | INVALID | `[]` |

Đầu ra:

```text
8
8
INVALID
5
3
-2
INVALID
```

Hai số 8 được lấy ở những vị trí khác nhau. Truy vấn không hợp lệ không được làm giảm số lượng hoặc xóa một lá đệm.

### 9.5. Chứng minh và chi phí

Ban đầu có đúng một phần tử ở mỗi vị trí thật, nên các lá 1 và tổng nút đúng. Mỗi kth hợp lệ đi xuống theo bất biến hạng trong đoạn, trả đúng vị trí sống thứ k. Xóa đặt chính lá đó về 0 và tính lại tổng tổ tiên, nên cây tiếp tục biểu diễn đúng danh sách còn sống.

Các vị trí gốc không được dịch chuyển trong cây. Thứ tự hiện hành được biểu diễn bằng cách bỏ qua các lá 0, đúng với việc xóa khỏi danh sách mà giữ thứ tự các phần tử khác.

Base nhỏ hơn 2n khi n dương, và bằng 1 khi n bằng 0. Xây cây tốn O(n + 1), mỗi truy vấn và lần xóa hợp lệ tốn O(log(n + 1)), bộ nhớ O(n + 1). Khi n nhỏ, cận thống nhất cho mỗi truy vấn có thể viết O(1 + log(n + 1)).

Chương trình xử lý truy vấn ngay khi đọc và không giữ toàn bộ q truy vấn. Bộ nhớ vẫn cần mảng value để đổi vị trí trả về thành giá trị gốc.

## 10. Các biến thể dùng cùng một phép tìm tích lũy

### 10.1. Vị trí trống thứ k

Nếu một vị trí còn trống thì lưu 1, đã dùng thì lưu 0. Chọn vị trí trống thứ k là cùng phép đi xuống như chương trình trên.

Trạng thái ban đầu và thao tác cập nhật phải theo đề. Nếu có thể giải phóng một vị trí, cập nhật từ 0 lên 1 đúng một lần; không tăng thêm nếu vị trí vốn đã trống, trừ khi lá thật sự biểu diễn nhiều chỗ với sức chứa lớn hơn 1.

Mô hình này xuất hiện trong bài phục hồi thứ tự, đặt đối tượng vào vị trí theo số chỗ trống hoặc mô phỏng xóa theo hạng. Cần xác định hạng tính từ trái hay từ phải. Nếu có E chỗ trống, hạng k từ phải tương ứng `E - k + 1` từ trái, sau khi kiểm tra k hợp lệ.

### 10.2. Phần tử lớn thứ k

Nếu tần suất được lưu theo giá trị tăng và có tổng N phần tử:

```text
Lớn thứ k = nhỏ thứ (N - k + 1).
```

Kiểm tra `1 <= k <= N` trước khi đổi hạng. Với nhiều bản sao, vẫn tính mỗi bản riêng. Không đổi thành `M - k + 1` với M là số giá trị nén, vì M không bằng tổng số phần tử hiện hành.

### 10.3. Trung vị

Với N dương:

```text
Trung vị dưới có hạng (N + 1)/2 theo phép chia nguyên.
Trung vị trên có hạng N/2 + 1.
```

Khi N lẻ, hai hạng bằng nhau. Khi N chẵn, có hai phần tử giữa; đề có thể yêu cầu trung vị dưới, trên hoặc trung bình số học của hai giá trị. Không tự chọn một quy ước khi đề đã nêu khác.

Khi N bằng 0, không có trung vị. Nếu tính trung bình hai giá trị lớn, chọn cách tính và kiểu số không làm tràn phép cộng hoặc mất quy tắc đầu ra, nhất là khi có số âm hoặc kết quả nửa đơn vị.

### 10.4. Khoảng hạng của một giá trị trùng

Gọi less là số phần tử nhỏ hơn x, atMost là số phần tử không lớn hơn x. Nếu x đang tồn tại, các bản sao của nó chiếm:

```text
less + 1, less + 2, ..., atMost.
```

Nếu cần hạng riêng của một đối tượng có id trong nhóm bằng giá trị, phải thêm quy tắc phá hòa như `(value, id)` và biểu diễn đúng thứ tự cặp. Chỉ tần suất theo value không xác định id nào là bản sao thứ nhất.

### 10.5. Chọn thứ k trong một đoạn chỉ số cố định

Với cùng bảng tần suất không âm, muốn chọn phần tử thứ k chỉ trong các vị trí `[l,r]`. Tính:

```text
before = P(l - 1)
inside = P(r) - before.
```

Nếu `1 <= k <= inside`, gọi phép tìm toàn cục với hạng:

```text
before + k.
```

Đáp án nằm trong `[l,r]`: mọi tiền tố trước l có tổng không vượt before, nhỏ hơn hạng cần tìm; tiền tố tới r đã có đủ inside phần tử.

Cần cộng hạng trên kiểu đủ rộng. Nếu đoạn không có phần tử, inside bằng 0 và không k nào hợp lệ.

Công thức này dùng cùng một trục chỉ số của bảng. Nó không tự giải bài “giá trị nhỏ thứ k trong đoạn vị trí a[l..r]” khi cây đang lưu tần suất **toàn dãy theo giá trị**. Bài sau có hai trục: giới hạn vị trí và thứ tự giá trị; cần thêm cấu trúc hoặc cách xử lý phù hợp để biết tần suất của riêng đoạn được hỏi.

### 10.6. Ngưỡng khối lượng tích lũy

Có thể thay số lượng bản sao bằng những trọng số nguyên không âm. Phép tìm trả vị trí đầu tiên mà tổng trọng số đạt một ngưỡng dương k.

Nếu freq[p] bằng 5 thì vị trí p chiếm khối lượng 5, không nhất thiết có năm đối tượng thật. Ý nghĩa “phần tử thứ k” khi ấy phải được thay bằng “vị trí chứa đơn vị khối lượng thứ k” hoặc một diễn giải phù hợp.

Tổng khối lượng có thể lớn hơn số thao tác nhiều lần. Ví dụ 200000 vị trí, mỗi trọng số tới `10^9`, tổng có thể tới `2 * 10^14`; cả bit, tổng nút và k phải dùng kiểu đủ rộng.

Các chương trình trong bài dùng số đếm nguyên. Nếu bài có trọng số thực và so sánh gần ngưỡng, còn phải thiết kế quy tắc chính xác số học theo đề; không thêm một epsilon tùy ý rồi coi đó là cùng một bài thứ k nguyên.

## 11. Vì sao số âm làm tìm theo tổng thất bại?

Xét một mảng trọng số:

```text
freq = [2, -2, 3]
P = [2, 0, 3].
```

Với ngưỡng 2, vị trí đầu tiên có tiền tố đủ lớn là 1. Nhưng mệnh đề tiền tố đủ lớn không đơn điệu: đúng ở vị trí 1, sai ở vị trí 2, rồi đúng lại ở vị trí 3.

Trong Fenwick, bit[2] bằng 0. Phép tìm theo khối có thể chấp nhận cả đoạn `[1,2]` vì tổng đoạn 0 nhỏ hơn 2, rồi trả vị trí 3. Nó bỏ qua việc tiền tố đã chạm 2 ở giữa khối.

Segment tree chỉ lưu tổng cũng có thể mắc cùng vấn đề. Với hai phần đầu ở con trái, tổng con trái bằng 0 làm thuật toán đi phải dù vị trí đầu bên trái đã đạt ngưỡng.

### 11.1. Truy vấn tổng vẫn có thể đúng

Fenwick hỗ trợ cộng số âm và trả tổng tiền tố đúng. Segment tree tổng cũng có thể lưu các giá trị âm. Điều không còn được bảo đảm là **phép tìm bằng tổng khối**, vì tổng cuối khối không mô tả được mọi tiền tố bên trong.

Do đó một bộ kiểm thử chỉ so prefix(p) với tổng trực tiếp chưa đủ xác nhận kth đúng. Cần kiểm tra cả giả thiết không âm và điều kiện vị trí đầu tiên đạt ngưỡng.

### 11.2. Không sửa bằng cách cộng hằng số vào mỗi trọng số

Cộng c vào mọi vị trí làm tiền tố p tăng thêm p*c. Các tiền tố tăng khác nhau theo độ dài, nên vị trí đạt một ngưỡng cố định có thể thay đổi. Không có một phép cộng cùng hằng số vào k nói chung để bảo toàn đáp án cho mọi p.

Nếu bài thật sự cần tìm tiền tố đạt ngưỡng khi có số âm, phải lưu thông tin mạnh hơn, chẳng hạn tổng và tiền tố lớn nhất của mỗi đoạn trong một cách tìm được chứng minh phù hợp. Kiểm tra tồn tại khi ấy cũng dựa vào tiền tố lớn nhất, không chỉ tổng toàn mảng.

Đó là một bài tìm kiếm segment tree khác. Không gọi hàm kth theo tần suất nguyên không âm rồi dùng tên hàm như một bảo đảm cho mọi mảng tổng.

## 12. Khác với tìm một giá trị đơn lẻ đạt điều kiện

Một segment tree còn có thể tìm vị trí đầu tiên có `a[p] >= x` bằng thông tin max trên mỗi đoạn:

- Nếu max của cả đoạn nhỏ hơn x, đoạn ấy không có đáp án.
- Nếu con trái có max ít nhất x, ưu tiên tìm ở con trái.
- Nếu không, tìm ở con phải.

Trong bài này, không trừ số lượng bên trái khỏi x vì x là một **ngưỡng giá trị**, không phải hạng cần bỏ bớt. Max có thể gồm các giá trị âm mà phép tìm vẫn đúng với điều kiện trên, do nó trực tiếp cho biết có phần tử đạt ngưỡng hay không.

Nguyên tắc chung là thông tin của node phải đủ để quyết định có thể bỏ qua cả một đoạn và điều chỉnh trạng thái tìm kiếm đúng nghĩa. Với thứ k, thông tin ấy là số lượng không âm; với phần tử đầu tiên vượt một giá trị, thông tin có thể là max. Không dùng một quy tắc đi trái/phải chung mà bỏ ý nghĩa của đại lượng đang mang theo.
## 13. Kiểm thử và đối chiếu độc lập

### 13.1. Đa tập theo giá trị

Với q nhỏ, giữ một `multiset<long long>` hoặc vector chưa sắp xếp làm mô hình trực tiếp:

- INSERT x: thêm x.
- ERASE x: tìm một bản sao và xóa nếu có.
- COUNT x: đếm trực tiếp các giá trị không lớn hơn x.
- KTH k: sao chép và sắp vector hiện hành, lấy phần tử thứ k nếu tồn tại.

So toàn bộ đầu ra của Fenwick với mô hình này. Cách đối chiếu chậm hơn nhưng bám đúng số bản sao và không dùng phép tìm theo khối.

Các ca cần có:

| Lệnh hoặc dữ liệu | Điều được kiểm tra |
|---|---|
| KTH trước mọi INSERT | Hạng không hợp lệ, không thay đổi trạng thái |
| INSERT cùng giá trị nhiều lần | Tần suất tăng, bản sao tính riêng |
| ERASE một bản sao trong nhóm trùng | Không xóa toàn bộ giá trị |
| ERASE khi không có giá trị | No-op, không tạo tần suất âm |
| COUNT dưới min và trên max | Prefix 0 và prefix M |
| KTH 1 và KTH tổng số | Hai biên hợp lệ |
| KTH 0, KTH tổng + 1 | INVALID |
| Giá trị âm và rất lớn | Nén tọa độ bảo toàn thứ tự, kiểu nhãn đủ rộng |

Không chỉ so hạng cuối. Nếu một ERASE sai tần suất nhưng các truy vấn tiếp theo chưa chạm giá trị ấy, lỗi vẫn phải được phát hiện khi đối chiếu trạng thái mô hình nhỏ.

### 13.2. Vị trí còn sống

Với n nhỏ, giữ một vector cờ `alive[i]` và một danh sách vị trí sống:

```text
KTH k: lấy alive[k - 1] theo thứ tự, nếu có.
Sau khi lấy: alive[position] = false.
```

So giá trị và vị trí gốc của segment tree. Hai giá trị bằng nhau ở vị trí khác nhau phải được kiểm tra bằng một mảng đầu vào có lặp, chẳng hạn `[8, 3, 8]`.

Các ca quan trọng:

- n bằng 0.
- Tất cả phần tử bị xóa theo thứ tự từ trái sang phải.
- Xóa vị trí đầu, cuối và giữa xen kẽ.
- Hạng không hợp lệ giữa các lần xóa.
- Giá trị âm hoặc lớn không ảnh hưởng số lượng lá.

### 13.3. Kiểm tra từng node bằng cận trực tiếp

Với Fenwick:

```text
bit[p] phải bằng tổng freq[p - lowbit(p) + 1 .. p].
```

Sau mỗi cập nhật nhỏ, tính trực tiếp các đoạn này để đối chiếu. Với segment tree:

```text
count[node] = count[left] + count[right]
```

Đệ quy kiểm tra từ lá lên giúp phát hiện lỗi vòng cập nhật cha hoặc lá đệm trước khi nó ảnh hưởng một truy vấn kth.

### 13.4. Kiểm tra phép tìm kth bằng prefix trực tiếp

Trên một tần suất không âm nhỏ, với mỗi k hợp lệ:

1. Quét prefix từ trái sang phải.
2. Lấy vị trí đầu tiên có tổng >= k.
3. So với Fenwick.kth hoặc segment tree.kth.

Cách này kiểm tra trực tiếp định nghĩa “đầu tiên đạt ngưỡng”, không chỉ so một số kết quả mẫu. Với các tần suất bằng 0 liên tiếp, nó cũng kiểm tra việc bỏ qua đúng những vị trí không chiếm hạng.

## 14. Các ca biên và giá trị cần biết

Các giá trị sau là đối chiếu suy ra, không phải báo cáo chạy chương trình.

### 14.1. Fenwick theo giá trị

| Trạng thái tần suất theo thứ tự | Truy vấn | Kết quả |
|---|---:|---:|
| `[0,0,0]` | KTH 1 | INVALID |
| `[1]` | KTH 1 | Vị trí duy nhất |
| `[0,2,0,1]` | KTH 1,2,3 | 2,2,4 |
| `[1,0,1]` | KTH 2 | 3 |
| `[2,1]` | KTH 3 | 2 |
| `[2,1]` | KTH 0,4 | INVALID |

Nếu ánh xạ giá trị thật là `[-10^12, 5, 10^12]`, vị trí 1, 2, 3 phải trả đúng nhãn tương ứng. Không dùng chính giá trị làm chỉ số mảng Fenwick nếu chúng không nằm trong miền nhỏ liên tiếp.

### 14.2. Segment tree theo vị trí

| Danh sách ban đầu | Các k liên tiếp | Đầu ra |
|---|---|---|
| `[]` | 1 | INVALID |
| `[7]` | 1,1 | 7, INVALID |
| `[5,5,9]` | 1,2,1 | 5,5,9 |
| `[8,3,8,-2,5]` | 3,1,4,3,1,1 | 8,8,INVALID,5,3,-2 |
| `[1,2,3]` | 4 | INVALID, không xóa |

Truy vấn k không hợp lệ không thay đổi cây. Nếu sau một KTH INVALID mà truy vấn hợp lệ sau đó cho kết quả như thể đã xóa một lá, hàm kiểm tra miền hoặc nhánh caller đang sai.

### 14.3. Qua cận lũy thừa Fenwick

Với M bằng 1, 2, 3, 4, 5, 8 và 9, thử mọi tần suất nhỏ, mọi k từ 1 đến tổng. Các M không phải lũy thừa kiểm tra bước đầu lớn nhất không vượt M và các nhánh next vượt M.

Nếu step khởi tạo bằng một lũy thừa **lớn hơn** M mà không kiểm tra next, code có thể đọc bit ngoài mảng. Nếu step bằng 0 khi M bằng 0, vòng tìm có thể không tiến hoặc truy cập sai; phải từ chối k trước.

### 14.4. Đối chiếu số âm

Dùng trạng thái tổng `freq = [2,-2,3]` chỉ để kiểm tra **không** nên gọi kth theo prefix. Prefix không đơn điệu; tìm kiếm trực tiếp đầu tiên đạt ngưỡng và phép đi theo khối có thể khác nhau.

Tần suất thực tế của đa tập không được âm. Các số âm ở đây là trọng số hoặc giá trị trong một bài khác, không phải số đếm. Chúng giúp phát hiện việc tái sử dụng hàm kth ngoài miền được chứng minh.

## 15. Những lỗi phổ biến và cách đọc phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| KTH trả sai khi có bản sao | Dùng tập giá trị thay vì tần suất | Lưu số lượng từng tọa độ |
| ERASE xóa hết các bản sao | `multiset.erase(key)` | Tìm iterator rồi xóa một bản |
| KTH 1 trả vị trí có tần suất 0 | Không kiểm tra tổng hoặc đi sai nhánh | Giữ bất biến k dương và tổng node |
| Fenwick kth sai ở M không là lũy thừa | Bước đầu, next hoặc cận M sai | Chọn bit cao nhất <= M và bỏ next > M |
| KTH trả coordinate[position] sai | Trộn chỉ số Fenwick 1 với vị trí 0 | Chuyển position - 1 đúng một lần |
| COUNT không lớn hơn x sai ở giá trị trùng | Dùng lower_bound thay upper_bound | upper_bound cho <= x |
| Sắp xếp nhãn âm sai | So sánh hoặc nén kiểu không đủ rộng | Dùng long long và giữ thứ tự coordinate |
| Segment tree chọn phần tử bị xóa | Không cập nhật mọi cha về gốc | Tính lại count trên đường từ lá |
| Truy vấn INVALID vẫn làm thay đổi trạng thái | Gọi removeAt với vị trí -1 hoặc không kiểm tra k | Chỉ xóa khi kth trả vị trí hợp lệ |
| Tần suất âm sau ERASE dư | Không xác nhận bản sao đang có | Bỏ qua hoặc xử lý lỗi theo quy định |
| Tìm theo tổng sai khi có số âm | Áp dụng prefix không đơn điệu | Dùng cấu trúc lưu thông tin khác cho bài mới |
| Bộ nhớ/ thời gian lớn hơn cận mong đợi | Dùng bitset hoặc tree cố định rộng, giữ toàn bộ lệnh | Tính M, q và mọi cấu trúc cùng tồn tại |

### 15.1. Wrong Answer

Đối chiếu trước bằng vector hoặc prefix trực tiếp trên n nhỏ. Nếu Fenwick prefix đúng nhưng kth sai, lỗi nằm ở phép đi theo block, bước khởi tạo hoặc chỉ số trả về. Nếu prefix cũng sai, kiểm tra add và delta tần suất trước.

Nếu segment tree chỉ sai sau một số lần xóa, kiểm tra lá thật, lá đệm và vòng cập nhật cha. In count ở mọi node trên đường đi của kth để xác định nhánh đầu tiên có tổng không khớp mô hình.

Nếu kết quả giá trị đúng nhưng vị trí gốc sai khi có bản sao, đề hoặc chương trình có thể đang yêu cầu quy tắc phá hòa theo id. Tần suất theo giá trị không đủ để trả một bản sao cụ thể; cần lưu thứ tự cặp phù hợp.

### 15.2. Time Limit Exceeded

Tìm kiếm nhị phân ngoài với prefix O(log M) mỗi bước dẫn O(log^2 M) một KTH. Nếu cần nhiều truy vấn và M lớn, dùng kth trực tiếp của Fenwick hoặc segment tree O(log M).

Đừng gọi sort hoặc xây coordinate lại mỗi lệnh. Đọc trước, nén một lần rồi mô phỏng trạng thái. Nếu dữ liệu tương tác không cho phép, phải chọn cấu trúc động; không áp dụng tiền xử lý offline sai giao thức.

Chi phí nén q giá trị, xây tree và q lần thao tác đều cần cộng. Một Fenwick có kth nhanh không xóa thời gian sắp coordinate hoặc thời gian đọc các lệnh.

### 15.3. Memory Limit Exceeded

Fenwick cần O(M), segment tree lặp cần O(2*base), còn lưu value, commands hoặc coordinate có thể là phần đáng kể. Nếu q lớn và cần nén offline, tính các vector cùng tồn tại.

Không cấp phát theo nhãn lớn khi coordinate chỉ có M giá trị. Với segment tree, base được nâng lên lũy thừa 2 nên số lá đệm có thể gần gấp đôi n; các lá ấy cần giữ 0 nhưng vẫn chiếm bộ nhớ.

### 15.4. Runtime Error và kiểu số

Kiểm tra add không nhận position 0, prefix không nhận p ngoài [0,M], kth không truy cập khi M bằng 0, và removeAt không nhận vị trí -1. Các phép `p += p & -p` dùng kiểu chỉ số có dấu trong miền dương; nếu đổi sang kiểu không dấu, vẫn cần bảo đảm vòng lặp tiến và không vượt.

Tổng tần suất, trọng số tích lũy và k có thể khác độ rộng. Chuyển kiểu trước phép cộng hoặc nhân. Không dùng int cho một hiệu nhãn tới 2*10^12 chỉ vì số vị trí M vừa int.

## 16. Bài tập tự kiểm tra

### Câu 1

Với tần suất theo giá trị `[0,2,0,1,3,0,1,1]`, KTH 1, 2, 3, 4, 7, 8 trả vị trí nào? Vì sao vị trí có tần suất 0 không được trả?

### Câu 2

Fenwick bit[6] của M bằng 8 lưu đoạn nào? Vì sao không thể coi bit[6] là tổng tiền tố tới 6?

### Câu 3

Trong phép tìm kth Fenwick, vì sao điều kiện thử khối là `bit[next] < k` thay vì `<= k`? Điều gì xảy ra nếu tổng khối đúng bằng hạng còn lại?

### Câu 4

Nếu M bằng 5, bước đầu lớn nhất không vượt M là bao nhiêu? Những next vượt M được xử lý thế nào?

### Câu 5

Một đa tập nén tọa độ có giá trị -10^12, 0 và 10^12 với tần suất lần lượt 2, 1, 3. Giá trị nhỏ thứ 4 là gì? Tại sao nhãn âm không ảnh hưởng tính đơn điệu của Fenwick?

### Câu 6

Segment tree còn sống chứa `[8,3,8,-2,5]`. Sau khi xóa phần tử thứ 3 rồi tìm phần tử thứ 3, giá trị trả là gì? Vì sao phải lưu vị trí gốc riêng với value?

### Câu 7

Vì sao `value` có thể âm nhưng lá dùng để chọn thứ k vẫn chỉ là 0 hoặc 1? Nếu đặt lá bằng chính value, phép đi xuống có thể sai thế nào?

### Câu 8

Với freq chứa số âm, prefix vẫn có thể tính đúng bằng Fenwick. Vì sao phép kth theo khối không còn được chứng minh? Hãy cho một dãy prefix không đơn điệu.

### Câu 9

Một chương trình gọi KTH 0, nhận INVALID, nhưng sau đó trạng thái bị mất một phần tử. Cần kiểm tra điều gì ở nhánh xử lý truy vấn?

### Câu 10

Một bài yêu cầu KTH theo giá trị nhưng mỗi giá trị trùng cần trả id nhỏ nhất. Tần suất theo coordinate có đủ không? Cần thêm cấu trúc hoặc quy tắc nào?

## 17. Đáp án tự đối chiếu

### Câu 1

Các hạng theo prefix là: vị trí 2 chiếm 1,2; vị trí 4 chiếm 3; vị trí 5 chiếm 4,5,6; vị trí 7 chiếm 7; vị trí 8 chiếm 8.

Do đó KTH 1 = 2, 2 = 2, 3 = 4, 4 = 5, 7 = 7, 8 = 8. Vị trí tần suất 0 không chiếm hạng nào nên không thể là vị trí đầu tiên đạt ngưỡng hợp lệ.

### Câu 2

bit[6] lưu tổng trên đoạn `[5,6]` vì lowbit(6) bằng 2. Tổng tiền tố tới 6 cần thêm các khối `[1,4]` và `[5,6]`, nên chỉ một ô bit[6] không đủ biểu diễn P(6).

### Câu 3

Nếu tổng khối đúng bằng k còn lại, phần tử cần tìm nằm trong khối ấy. Điều kiện `<` giữ khối lại để đi sâu; dùng `<=` sẽ bỏ qua nó, làm idx vượt qua vị trí đầu tiên đạt hạng và trả đáp án quá xa.

### Câu 4

Bước đầu là 4. Khi thử next lớn hơn 5, bỏ qua vì không nằm trong miền Fenwick. Các bước tiếp theo 2 rồi 1 được thử để xây chỉ số từ những khối hợp lệ.

### Câu 5

Các hạng xếp là `-10^12, -10^12, 0, 10^12, 10^12, 10^12`, nên hạng 4 là `10^12`. Fenwick lưu tần suất 2,1,3 không âm; tổng tiền tố 2,3,6 đơn điệu dù nhãn được sắp có giá trị âm.

### Câu 6

Sau xóa vị trí gốc 2, danh sách sống là `[8,3,-2,5]`; phần tử thứ 3 là -2 ở vị trí gốc 3. Cây chỉ lưu số lượng còn sống, nên cần mảng value để đổi lá vị trí thành giá trị ban đầu khi in.

### Câu 7

Thứ k đếm số phần tử, không cộng giá trị của chúng. Lá phải là 1 nếu phần tử sống và 0 nếu không; nếu dùng value, lá âm hoặc lá lớn làm tổng node không còn là số lượng, điều kiện k <= leftCount không còn ý nghĩa.

### Câu 8

Với freq `[2,-2,3]`, prefix là `[2,0,3]`, tăng rồi giảm rồi tăng. Điều kiện “đã đạt k thì các prefix sau vẫn đạt” không đúng, nên một khối Fenwick chỉ biết tổng cuối không cho biết phần tử đầu trong khối đạt ngưỡng.

### Câu 9

Kiểm tra nhánh gọi kth có xác nhận kết quả -1 trước removeAt hoặc thao tác giảm tần suất không. INVALID phải không làm thay đổi cây, tần suất hay tổng hiện hành.

### Câu 10

Không. Tần suất chỉ biết có bao nhiêu bản sao ở coordinate, không biết thứ tự id trong nhóm bằng nhau. Cần một cấu trúc phụ lưu các id theo giá trị (chẳng hạn set id cho từng coordinate) và khi kth rơi vào nhóm phải chọn id nhỏ nhất theo quy định, hoặc nén thứ tự cặp `(value, id)` ngay từ đầu nếu mọi thao tác phù hợp với thứ tự ấy.