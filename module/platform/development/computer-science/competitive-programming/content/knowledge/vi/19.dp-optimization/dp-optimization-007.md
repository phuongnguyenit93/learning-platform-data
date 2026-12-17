# Sử dụng Li Chao tree khi tập đường thẳng không có thứ tự thuận lợi

Một số công thức DP có thể biến đổi thành việc lấy giá trị nhỏ nhất của nhiều đường thẳng tại một điểm. Khi hệ số góc và điểm truy vấn đều có thứ tự đơn điệu, bao lồi với deque có thể đủ. Khi hai thứ tự đó tùy ý, **Li Chao tree** là một lựa chọn phù hợp.

Li Chao tree duy trì các đường thẳng trên một miền tọa độ. Mỗi nút giữ đường tốt hơn tại điểm giữa; đường còn lại chỉ được đẩy xuống phía mà nó có thể thắng. Cách làm này không cần hệ số góc được thêm theo thứ tự và cũng không cần điểm hỏi tăng dần.

Bài học xây dựng cấu trúc cho truy vấn cực tiểu trên tọa độ nén, sau đó áp dụng vào DP dạng:

\[
dp[i]=\min_{j<i}(dp[j]+b_j a_i).
\]

Mỗi trạng thái trước tạo một đường `f_j(x)=b_jx+dp[j]`, còn `a_i` là tọa độ cần hỏi.

## 1. Tách công thức DP thành đường và điểm hỏi

Với một `j` đã hoàn thành, đặt:

\[
f_j(x)=b_jx+dp[j].
\]

Khi đó:

\[
dp[i]=\min_{j<i} f_j(a_i).
\]

Có hai thao tác riêng:

1. Thêm đường của trạng thái đã biết `dp[j]`.
2. Hỏi giá trị nhỏ nhất tại điểm của trạng thái mới.

Nếu duyệt mọi `j<i`, tổng thời gian là `O(n²)`. Li Chao giảm mỗi lần thêm và hỏi xuống `O(log M)`, với `M` là số tọa độ truy vấn phân biệt.

Đường của `j` chỉ được thêm **sau** khi hỏi `dp[j]`. Đọc toàn bộ đầu vào trước không cho phép đưa đường tương lai vào cây, vì điều kiện `j<i` là một phần của công thức.

## 2. Vì sao một deque đơn điệu có thể không áp dụng?

Các bao lồi đơn giản thường cần hệ số góc được thêm tăng hoặc giảm, hoặc điểm truy vấn đi một chiều. Nếu `a_i` và `b_i` xuất hiện tùy ý, một đường thua ở điểm hiện tại vẫn có thể thắng tại điểm khác.

Hai đường:

\[
f(x)=x,\qquad g(x)=-x
\]

cho `f` tốt hơn ở `x=-5`, còn `g` tốt hơn ở `x=5`. Không thể xóa đường chỉ vì nó thua một truy vấn trước.

Li Chao dùng tính chất khác: hiệu của hai đường là một hàm tuyến tính, nên hai đường cắt nhau nhiều nhất một lần. Sau khi chọn đường tốt hơn ở giữa, đường còn lại chỉ có thể cần ở một phía.

Đây là điều kiện riêng của hàm tuyến tính. Không thay bằng hàm có nhiều giao điểm rồi giữ nguyên phép đẩy một nhánh.

## 3. Nén miền tọa độ

Bài biết trước mọi điểm `a_i`. Tạo:

\[
xs[0]<xs[1]<\cdots<xs[M-1]
\]

bằng cách sắp xếp và loại trùng.

Cây chia theo chỉ số của `xs`, không theo khoảng cách số học. Khi đánh giá đường, vẫn phải dùng tọa độ thật:

\[
f(xs[p])=m\cdot xs[p]+c,
\]

không dùng `m·p+c`.

Nén chỉ bảo toàn thứ tự. Các điểm `-1000000,-2,17` có thể là ba lá liên tiếp dù khoảng cách không đều.

Mỗi truy vấn trong DP nằm trong `xs`, vì tất cả `a_i` đã được đọc trước. Nếu bài phát sinh điểm chưa biết trước, cần một biến thể trên miền số học hoặc một cách mở rộng tọa độ khác; không dùng vị trí gần nhất như thể đó là cùng điểm.

## 4. Bất biến của một nút Li Chao

Một nút quản lý đoạn chỉ số `[left,right]` của `xs`. Với mỗi điểm trong đoạn, cực tiểu của toàn bộ đường đã thêm phải bằng cực tiểu các đường nằm trên đường đi từ gốc tới lá của điểm đó.

Một nút có thể rỗng hoặc chứa một đường. Đường mặc định `y=0` không được coi là đường thật, vì nó có thể tạo cực tiểu giả.

Một truy vấn tại `xs[pos]` tính đường ở nút hiện tại, rồi đi đúng một con tới lá. Kết quả là min của mọi giá trị đã gặp trên đường đi.

Không đúng khi nói mỗi nút phải lưu đường tốt nhất trên toàn đoạn. Đường tốt ở một phần đoạn có thể nằm sâu hơn; đường ở tổ tiên vẫn được xét cùng với đường ở nút con.

## 5. Phép thêm đường

Giả sử nút đang quản lý `[left,right]`, `mid=(left+right)/2`, có đường `old` và cần thêm `incoming`.

1. Nếu nút rỗng, lưu `incoming` và kết thúc.
2. So sánh hai đường tại `xs[mid]`. Nếu `incoming` nhỏ hơn, đổi chỗ để đường giữ ở nút không lớn hơn đường còn lại tại giữa.
3. Nếu đã là lá, đường còn lại không thể cải thiện điểm duy nhất.
4. Nếu đường còn lại nhỏ hơn ở `xs[left]`, đẩy nó vào con trái; nếu không nhưng nhỏ hơn ở `xs[right]`, đẩy vào con phải; nếu không, loại nó trong nút này.

Sau bước đổi, hai đường không thể thua nhau ở cả hai đầu của đoạn. Nếu hiệu tuyến tính âm ở cả hai đầu thì cũng âm tại giữa, trái với việc đường đang giữ tốt hơn tại giữa. Vì vậy chỉ một nhánh có thể cần xử lý.

Hòa ở giữa được giữ đường cũ trong mã. Quy tắc này trả đúng giá trị cực tiểu; nếu cần mã đường nhỏ nhất khi hòa, phép so sánh phải được mở rộng nhất quán ở cả thêm và hỏi.

## 6. Chứng minh cập nhật không làm mất đường cần thiết

Nếu nút rỗng, đường mới xuất hiện trên mọi truy vấn đi qua đoạn.

Nếu nút đã có đường, phép đổi chỉ thay thứ tự hai ứng viên. Ở phía mà đường còn lại không thể thắng, đường đang giữ che phủ nó. Ở phía mà nó có thể thắng, phép đẩy xuống giữ lại đường đó cùng mọi đường con cũ. Nếu nó không thắng ở cả hai đầu, nó không nhỏ hơn đường giữ ở mọi điểm trong đoạn và có thể bỏ.

Quy nạp theo độ sâu cho thấy sau mỗi phép thêm, với mọi tọa độ, cây trả min của toàn bộ đường đã chèn. Tính chất này không phụ thuộc tọa độ cách đều, chỉ phụ thuộc thứ tự và việc hai đường có nhiều nhất một giao điểm.

## 7. Bài toán DP mẫu

Có `n` trạng thái, đánh số từ `1`. Trạng thái `i` có `a_i,b_i`. Bắt đầu ở `1`, chi phí ban đầu `0`. Từ `j` đi tới mọi `i>j`, chi phí cạnh là `b_j·a_i`. Tìm chi phí nhỏ nhất tới `n`.

Giới hạn:

- `1≤n≤200000`.
- `-10^6≤a_i,b_i≤10^6`.
- Hệ số góc và điểm hỏi không có thứ tự thuận lợi.
- `n=1` có đáp án `0`.

Công thức:

\[
dp[1]=0,
\qquad dp[i]=\min_{j<i}(dp[j]+b_ja_i).
\]

Với ví dụ:

```text
5
3 2
-2 -1
4 3
1 0
-3 -2
```

một đường tối ưu là `1->2->3->5`, có chi phí `-4-4-9=-17`.

Các tọa độ đầu vào là `3,-2,4,1,-3`, còn hệ số góc là `2,-1,3,0,-2`; cả hai đều đổi chiều.
## 8. Cài đặt C++17 trên tọa độ nén

```cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

struct Line {
    long long slope = 0;
    long long intercept = 0;
    long long valueAt(long long x) const {
        return slope * x + intercept;
    }
};

class LiChaoMin {
private:
    static constexpr long long INF = 4000000000000000000LL;
    vector<long long> xs;
    vector<Line> tree;
    vector<unsigned char> hasLine;

    void addLine(int node, int left, int right, Line incoming) {
        if (!hasLine[node]) {
            tree[node] = incoming;
            hasLine[node] = 1;
            return;
        }

        int mid = left + (right - left) / 2;
        if (incoming.valueAt(xs[mid]) < tree[node].valueAt(xs[mid])) {
            swap(incoming, tree[node]);
        }

        if (left == right) {
            return;
        }

        if (incoming.valueAt(xs[left]) < tree[node].valueAt(xs[left])) {
            addLine(node * 2, left, mid, incoming);
        } else if (incoming.valueAt(xs[right])
                   < tree[node].valueAt(xs[right])) {
            addLine(node * 2 + 1, mid + 1, right, incoming);
        }
    }

    long long queryAt(int node, int left, int right,
                      int position) const {
        if (!hasLine[node]) {
            return INF;
        }

        long long answer = tree[node].valueAt(xs[position]);
        if (left == right) {
            return answer;
        }

        int mid = left + (right - left) / 2;
        if (position <= mid) {
            return min(answer, queryAt(node * 2, left, mid, position));
        }
        return min(answer,
                   queryAt(node * 2 + 1, mid + 1, right, position));
    }

public:
    explicit LiChaoMin(vector<long long> coordinates)
        : xs(move(coordinates)) {
        sort(xs.begin(), xs.end());
        xs.erase(unique(xs.begin(), xs.end()), xs.end());
        assert(!xs.empty());
        tree.resize(4 * xs.size());
        hasLine.assign(4 * xs.size(), 0);
    }

    void add(long long slope, long long intercept) {
        addLine(1, 0, static_cast<int>(xs.size()) - 1,
                Line{slope, intercept});
    }

    long long query(long long x) const {
        auto it = lower_bound(xs.begin(), xs.end(), x);
        assert(it != xs.end() && *it == x);
        int position = static_cast<int>(it - xs.begin());
        return queryAt(1, 0, static_cast<int>(xs.size()) - 1, position);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> a(n), b(n);
    for (int i = 0; i < n; ++i) {
        cin >> a[i] >> b[i];
    }

    LiChaoMin hull(a);
    vector<long long> dp(n, 0);
    hull.add(b[0], dp[0]);

    for (int i = 1; i < n; ++i) {
        dp[i] = hull.query(a[i]);
        hull.add(b[i], dp[i]);
    }

    cout << dp[n - 1] << '\n';
    return 0;
}
```

`hasLine` tách nút rỗng khỏi đường thật `y=0`. `lower_bound` chỉ dùng để tìm lá; phép đánh giá vẫn nhận `xs[position]`. Lệnh `assert` phản ánh hợp đồng mọi điểm hỏi đã được đưa vào miền nén.

Thứ tự trong `main` là hỏi trước rồi thêm. Vì vậy cây tại thời điểm `i` chứa đúng các đường của `j<i`.

## 9. Kiểu số và sentinel

Theo giới hạn:

\[
|b_ja_i|\le10^{12},
\qquad
|dp[i]|<2\cdot10^{17}.
\]

Mọi phép nhân, cộng và so sánh trong cây đều nằm trong `long long`. `INF=4·10^18` lớn hơn giá trị thật và không được đem cộng như một đường.

Phải kiểm tra **mọi** đường tại **mọi** tọa độ có thể được hỏi, không chỉ đường đạt đáp án cuối. Một đường không bao giờ tối ưu vẫn phải được đánh giá an toàn để quyết định nó có thể bị loại hay cần đẩy xuống.

Nếu mở rộng giới hạn hệ số hoặc tọa độ, hãy tính lại cận tích và tổng. Không thay giá trị lớn bằng `INF` tùy ý, vì việc kẹp có thể đổi thứ tự giữa hai đường.

## 10. Độ phức tạp

Gọi `M` là số tọa độ phân biệt. Sắp xếp nén tốn `O(n log n)`. Một lần thêm đi xuống nhiều nhất một nhánh của cây sâu `O(log(M+1))`; một lần hỏi đi theo một đường gốc–lá và cũng tốn `O(log(M+1))`.

Có `n` lần thêm và `n-1` lần hỏi:

\[
T(n)=O(n\log(n+1)).
\]

Cây dùng `O(M)` đường và cờ; các mảng dữ liệu dùng `O(n)`, nên tổng bộ nhớ là `O(n)`. Ngăn xếp đệ quy của phép thêm và hỏi sâu `O(log M)`.

Đây là cận của bản tọa độ nén. Nếu dùng Li Chao trên miền số học rộng, độ sâu và bộ nhớ phải đánh giá theo miền mới.

## 11. Liên hệ với công thức bình phương

Một truy hồi:

\[
dp[i]=\min_{j<i}\left(dp[j]+(h_i-h_j)^2+C\right)
\]

được khai triển thành:

\[
dp[i]=h_i^2+C+
\min_{j<i}\left((-2h_j)h_i+dp[j]+h_j^2\right).
\]

Mỗi `j` tạo đường có hệ số góc `-2h_j`, tung độ gốc `dp[j]+h_j²`, và hỏi tại `h_i`. Nếu `h_i` không đơn điệu, Li Chao có thể thay cho deque.

Phần `h_i²+C` chỉ phụ thuộc trạng thái hiện tại, nên cộng sau truy vấn. Phải tính lại giới hạn của bình phương và tích; không sao chép cận số từ công thức `b_j a_i` nếu miền mới khác.

Cũng phải giữ điều kiện `j<i`: đường của trạng thái hiện tại chưa được thêm khi hỏi chính nó.

## 12. Các biến thể cần thiết kế lại

### Hỏi lớn nhất

Đổi phép so sánh để giữ đường lớn hơn tại giữa, đẩy đường còn lại về phía mà nó có thể lớn hơn, và dùng sentinel âm đủ nhỏ cho nút rỗng. Không chỉ đổi hàm hỏi trong khi phép thêm vẫn tối ưu min.

### Cần mã đường khi hòa

Lưu thêm mã trạng thái và dùng một thứ tự so sánh cặp `(giá trị,mã)` nhất quán. Nếu đề chỉ cần giá trị, mã hiện tại không cam kết đường nào được chọn khi hòa.

### Đường chỉ hiệu lực trong một khoảng

Không thêm nó trên toàn miền rồi tự loại lúc hỏi. Cần một biến thể thêm theo đoạn hoặc một cấu trúc hiệu lực theo thời gian, với bất biến và cận riêng.

### Xóa đường

Bản chỉ thêm không hỗ trợ xóa tùy ý. Đường từng bị đẩy hoặc loại có thể cần lại sau khi xóa đường khác; phải dùng thiết kế bổ sung như xử lý ngoại tuyến hoặc hoàn tác nếu bài cho phép.

### Hàm không phải đường thẳng

Nếu hai ứng viên có thể cắt nhau nhiều lần, một đường thua ở giữa có thể thắng ở cả hai phía. Khi đó phép đẩy một nhánh của Li Chao không còn được chứng minh.

## 13. Các lỗi thường gặp

- Dùng `m*index+c` thay vì `m*xs[index]+c` sau khi nén.
- Dùng `0` làm nút rỗng, khiến đường thật dương bị đánh bại bởi đường giả.
- Thêm đường của `i` trước khi hỏi `dp[i]`, vi phạm `j<i`.
- So sánh cờ trái/phải trước khi đổi đường nhưng áp dụng như thể đã đổi.
- Đẩy đường còn lại xuống cả hai con, làm mất cận thời gian và phá ý nghĩa bất biến.
- Gọi `lower_bound` cho một tọa độ không có trong `xs` rồi dùng vị trí lân cận.
- Chỉ kiểm tra đáp án cuối, bỏ qua tràn ở các đường không tối ưu.
- Dùng kiểu số hẹp cho tích hệ số góc và tọa độ.
- Xóa một đường bằng cách đặt một nút về rỗng trong bản chỉ thêm.

Phản ví dụ `y=x` và `y=-x` trên các điểm âm, 0, dương làm lộ lỗi bỏ đường tại giữa. Một ca chỉ có đường `y=5` làm lộ nút rỗng trả `0`. Hai đường cùng hệ số góc làm lộ phép chia giao điểm không xử lý mẫu số 0.

## 14. Bộ đối chiếu cấu trúc đường

Mỗi hàng là một trường hợp độc lập.

| Đường | Điểm hỏi | Kết quả nhỏ nhất |
|---|---|---|
| `y=5` | `-10,0,20` | `5,5,5` |
| `y=x`, `y=-x` | `-5,0,5` | `-5,0,-5` |
| `y=3x+7`, `y=3x-2` | `-2,4` | `-8,10` |
| `y=2x`, `y=-x-4` | `-3,-2,1,3,4` | `-6,-4,-5,-7,-8` |
| `y=-x` | `-100,7` | `100,-7` |

Bộ đối chiếu độc lập giữ danh sách mọi đường đã thêm. Với mỗi điểm hỏi, tính trực tiếp từng đường bằng kiểu đủ rộng rồi lấy min. So sau từng thao tác để tìm lần đầu cây sai, không chỉ so kết quả cuối.

Tạo hệ số góc tăng, giảm, lộn xộn, trùng nhau; tọa độ âm, 0, dương; tọa độ trùng trước khi nén; và giao điểm nằm giữa hai lá. Một cấu trúc đúng phải giữ đáp án không tăng khi chỉ thêm đường mới.

## 15. Bộ đối chiếu DP và ca biên

Với `n` nhỏ, so với công thức chậm:

```text
dp[1] = 0
với i từ 2 tới n:
    dp[i] = INF
    với j từ 1 tới i-1:
        dp[i] = min(dp[i], dp[j] + b[j]*a[i])
```

Các ca nên có:

| Các cặp `(a,b)` | Kết quả | Mục đích |
|---|---:|---|
| `(9,-2)` | 0 | Một trạng thái |
| `(0,2),(-3,1)` | -6 | Tọa độ âm |
| `(0,0),(7,0),(-2,0)` | 0 | Hệ số bằng 0 |
| `(5,2),(5,-1),(5,7)` | 5 | Tọa độ truy vấn trùng |
| `(3,2),(-2,-1),(4,3),(1,0),(-3,-2)` | -17 | Ví dụ đầy đủ |

So mọi `dp[i]`, không chỉ `dp[n]`. Nếu cây sai ở một trạng thái trung gian, giữ các đường đã thêm tới lúc đó và chuyển thành ca kiểm tra Li Chao độc lập.

## 16. Quy trình quyết định có nên dùng Li Chao

1. Biến đổi công thức để xác định rõ hệ số góc, tung độ gốc, điểm hỏi và phần cộng ngoài.
2. Giữ đúng điều kiện thời điểm: đường nào được phép tồn tại khi hỏi.
3. Kiểm tra có thứ tự đơn điệu thuận lợi cho deque hay một bao lồi đơn giản hơn không.
4. Chọn miền tọa độ đã biết hoặc miền số học có giới hạn phù hợp.
5. Chứng minh hai ứng viên tuyến tính có thể cắt nhau nhiều nhất một lần và phép đẩy một nhánh là an toàn.
6. Tính cận của mọi tích, tổng và sentinel.
7. Tính thời gian nén, thêm, hỏi và bộ nhớ số nút.
8. So với bản chậm trên dữ liệu nhỏ, rồi thử ca hệ số và tọa độ đổi chiều.

Một Li Chao tree đúng không cứu được biến đổi đại số sai hoặc thứ tự thêm đường sai. Hãy tách ba phần: công thức DP, tập đường đang hợp lệ và cấu trúc cực trị.

## 17. Câu hỏi tự kiểm tra

### Câu 1: Tại sao đường thua ở điểm giữa vẫn có thể cần giữ?

**Gợi ý giải:** Nó có thể thắng ở một phía do hai đường có hệ số góc khác nhau. `y=x` và `y=-x` cho ví dụ trực tiếp.

### Câu 2: Vì sao không đẩy đường còn lại xuống cả hai phía?

**Gợi ý giải:** Hiệu hai đường tuyến tính. Nếu đường còn lại không tốt hơn ở giữa, nó không thể tốt hơn ở cả hai đầu; vùng có thể thắng chỉ nằm ở một phía.

### Câu 3: Sau nén tọa độ, có được dùng chỉ số lá làm x không?

**Gợi ý giải:** Không. Chỉ số chỉ tổ chức cây. Giá trị đường phải được tính tại `xs[index]` thật.

### Câu 4: Vì sao hỏi trước rồi thêm đường hiện tại?

**Gợi ý giải:** Công thức chỉ cho `j<i`. Thêm sớm sẽ cho phép trạng thái dùng chính nó hoặc một đường tương lai.

### Câu 5: Đáp án cuối nằm trong long long có đủ kiểm tra tràn không?

**Gợi ý giải:** Chưa đủ. Mọi đường, kể cả đường không tối ưu, được đánh giá tại nhiều tọa độ. Phải chặn mọi tích và tổng trung gian.

### Câu 6: Có thể xóa đường bằng cách xóa ô cây đang giữ nó không?

**Gợi ý giải:** Không trong bản chỉ thêm. Những đường đã bị đẩy hoặc loại có thể cần lại sau khi xóa; cần một thiết kế khác.

### Câu 7: Hai đường cùng hệ số góc cần xử lý thế nào?

**Gợi ý giải:** Đường có tung độ gốc nhỏ hơn không kém ở mọi tọa độ. Cách so sánh trực tiếp của Li Chao không cần chia cho hiệu hệ số.

### Câu 8: Khi nào deque đơn điệu có thể đơn giản hơn Li Chao?

**Gợi ý giải:** Khi hệ số góc và/hoặc điểm truy vấn có thứ tự đơn điệu đã được chứng minh, cho phép loại đường và di chuyển con trỏ an toàn. Nếu không có thứ tự đó, Li Chao tránh giả thiết nhưng vẫn cần miền tọa độ và chứng minh của nó.