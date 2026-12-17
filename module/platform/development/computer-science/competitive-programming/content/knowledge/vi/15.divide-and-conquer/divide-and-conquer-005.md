# Sử dụng chia để trị theo miền giá trị hoặc miền thời gian

Chia để trị không bắt buộc phải chia đôi một đoạn của mảng đầu vào. Ta còn có thể chia:

- **Miền giá trị của đáp án:** mỗi truy vấn được chuyển sang nửa chứa đáp án của nó.
- **Miền thời gian:** các sự kiện được chia thành trước và sau, rồi xử lý đóng góp từ nửa trước sang nửa sau.

Điểm chung là chọn một trục có thứ tự, phân công rõ việc gì thuộc bài toán con và việc gì phải xử lý ở nút hiện tại. Nếu phân công đúng, nhiều truy vấn có thể chia sẻ cùng một lượt xử lý thay vì được giải độc lập.

Bài học triển khai hai ví dụ tự chứa, có mã C++17 độc lập:

1. Tìm phần tử nhỏ thứ `k` trong nhiều đoạn của một mảng tĩnh bằng chia miền giá trị và Fenwick tree.
2. Đếm số lần chèn trước một truy vấn có giá trị không vượt một ngưỡng bằng chia miền thời gian và trộn theo giá trị.

Hai kỹ thuật cần xử lý ngoại tuyến: biết toàn bộ dữ liệu hoặc sự kiện trước khi tính các đáp án. Chúng không tự đáp ứng một giao thức bắt buộc trả lời ngay để giải mã truy vấn kế tiếp.

## 1. Chọn trục chia phù hợp

### Chia theo vị trí đầu vào

Một cách chia quen thuộc là tách mảng `[l,r)` thành hai nửa vị trí. Merge sort dùng cách này, rồi kết hợp hai dãy đã sắp xếp.

### Chia theo miền giá trị

Giả sử mọi đáp án nằm trong một tập giá trị có thứ tự. Tại một ngưỡng giữa, ta xác định truy vấn nào có đáp án ở nửa nhỏ, truy vấn nào ở nửa lớn.

Một truy vấn chỉ đi vào một nhánh. Dữ liệu dùng để kiểm tra nhiều truy vấn được xử lý chung tại mỗi nút.

### Chia theo miền thời gian

Các thao tác được đánh số theo thứ tự xảy ra. Ta chia dãy thao tác thành hai nửa:

- Các đóng góp nằm hoàn toàn trong mỗi nửa được xử lý đệ quy.
- Các đóng góp từ sự kiện ở nửa trái tới truy vấn ở nửa phải được xử lý ở nút hiện tại.

Điều kiện “xảy ra trước” được bảo đảm bởi vị trí của hai nửa. Ta chỉ cần xử lý các điều kiện còn lại, chẳng hạn so sánh giá trị.

| Cách chia | Câu hỏi tại một nút |
|---|---|
| Theo giá trị | Đáp án của truy vấn nằm ở phía nào của ngưỡng? |
| Theo thời gian | Sự kiện ở nửa trước đóng góp bao nhiêu cho truy vấn ở nửa sau? |

Trước khi cài đặt, hãy xác định trục đang chia và ý nghĩa của dữ liệu được truyền vào một lời gọi. Nhầm hai ý nghĩa này dễ dẫn tới đếm trùng, bỏ sót hoặc cập nhật sai thứ hạng `k`.

## 2. Ví dụ A: nhiều truy vấn phần tử nhỏ thứ k trong đoạn

Cho mảng tĩnh `a[1..n]`. Mỗi truy vấn có ba số `l,r,k`, yêu cầu tìm phần tử nhỏ thứ `k` trong đa tập:

\[
\{a_l,a_{l+1},\ldots,a_r\}.
\]

Các giá trị bằng nhau được tính theo số lần xuất hiện.

Giới hạn:

- `1 ≤ n,q ≤ 200000`.
- `-10^9 ≤ a_i ≤ 10^9`.
- `1 ≤ l ≤ r ≤ n`.
- `1 ≤ k ≤ r-l+1`.
- Mảng không thay đổi giữa các truy vấn.
- Có thể đọc toàn bộ truy vấn trước khi xuất kết quả.

### Đầu vào và đầu ra

Dòng đầu chứa `n q`. Dòng tiếp theo chứa `n` phần tử. Mỗi dòng trong `q` dòng tiếp theo chứa `l r k`. In đáp án mỗi truy vấn trên một dòng theo thứ tự đầu vào.

```text
Input
5 3
5 1 4 2 3
1 5 3
2 4 2
3 5 1

Output
3
2
2
```

Ví dụ truy vấn `(2,4,2)` xét các giá trị `1,4,2`; sau khi sắp xếp thành `1,2,4`, phần tử thứ hai là `2`.

Giải riêng bằng cách lấy và sắp xếp từng đoạn có thể phải xử lý rất nhiều dữ liệu lặp lại. Ta sẽ chia sẻ việc đếm theo ngưỡng giữa các truy vấn.

## 3. Từ tính đơn điệu tới chia miền đáp án

Với một truy vấn cố định, đặt:

\[
F(v)=\#\{i\mid l\le i\le r,\ a_i\le v\}.
\]

Khi `v` tăng, `F(v)` không giảm. Đáp án là giá trị nhỏ nhất mà `F(v) ≥ k`.

Điều này gợi ý tìm kiếm trên miền giá trị. Nếu xét một ngưỡng `v`:

- Có ít nhất `k` phần tử không vượt `v`: đáp án không lớn hơn `v`.
- Có ít hơn `k` phần tử không vượt `v`: đáp án lớn hơn `v`.

Thay vì tìm kiếm riêng cho từng truy vấn, ta gom những truy vấn đang xét cùng một miền ứng viên vào một lời gọi đệ quy.

### Nén tọa độ giá trị

Đáp án luôn là một giá trị xuất hiện trong mảng. Tạo dãy các giá trị phân biệt đã sắp xếp:

\[
values[0]<values[1]<\cdots<values[V-1].
\]

Mỗi phần tử mảng được thay bằng hạng của nó trong dãy này. Độ sâu chia miền còn `O(log V)`, không phụ thuộc khoảng cách số học giữa các giá trị.

Nén tọa độ ở đây chỉ cần bảo toàn thứ tự và dấu bằng, không cần bảo toàn khoảng cách. Những lần xuất hiện bằng nhau có cùng hạng nhưng vẫn được giữ thành các phần tử riêng theo vị trí.

## 4. Bất biến của một lời gọi chia miền giá trị

Xét lời gọi đang giải miền hạng `[low,high]`.

Nó nhận:

- Các phần tử mảng có hạng trong miền đó, mỗi phần tử giữ vị trí gốc.
- Các truy vấn có đáp án thuộc miền đó.
- Với mỗi truy vấn, `k` hiện tại là thứ hạng **trong các phần tử còn thuộc miền ứng viên của lời gọi và nằm trong đoạn truy vấn**.

Điểm cuối rất quan trọng. Sau khi bỏ nửa giá trị nhỏ, `k` không còn nhất thiết bằng `k` ban đầu.

Nếu `low = high`, mọi đáp án trong lời gọi đều bằng `values[low]`.

Nếu chưa tới lá, đặt:

\[
mid=\left\lfloor\frac{low+high}{2}\right\rfloor.
\]

Chia các phần tử ứng viên thành:

- Nửa nhỏ: hạng không vượt `mid`.
- Nửa lớn: hạng lớn hơn `mid`.

Với một truy vấn, đếm `cnt` phần tử của nửa nhỏ nằm trong `[l,r]`:

- Nếu `k ≤ cnt`, chuyển truy vấn sang nửa nhỏ và giữ nguyên `k`.
- Nếu `k > cnt`, chuyển sang nửa lớn và đổi `k ← k-cnt`.

Đây là phép phân hoạch theo thứ hạng. Các phần tử nhỏ hơn đã chiếm `cnt` vị trí đầu trong dãy ứng viên của truy vấn, nên khi tìm ở phần lớn phải bỏ qua đúng `cnt` vị trí đó.

### Không trộn hai kiểu đếm

Có thể mô tả tìm kiếm nhị phân bằng số lượng không vượt ngưỡng trên toàn mảng gốc và giữ `k` ban đầu. Nhưng thuật toán đang xây dựng lại đếm trong **miền ứng viên hiện tại** và cập nhật `k` khi đi sang phải.

Không được vừa trừ `k` theo các bước trước vừa tiếp tục dùng số lượng toàn bộ giá trị đã bị loại khỏi miền. Hai cách biểu diễn trạng thái khác nhau; trộn chúng sẽ làm sai thứ hạng.

## 5. Fenwick tree đếm theo vị trí

Tại một nút, cần đếm nhiều lần số phần tử của nửa giá trị nhỏ nằm trong các đoạn vị trí khác nhau.

Dùng Fenwick tree trên các vị trí `1..n`:

1. Khởi đầu cây rỗng.
2. Với mỗi phần tử thuộc nửa giá trị nhỏ, cộng `1` tại vị trí gốc của nó.
3. Với truy vấn `[l,r]`, tính:

\[
cnt=prefix(r)-prefix(l-1).
\]

4. Sau khi phân loại tất cả truy vấn, trừ `1` tại đúng các vị trí đã thêm.
5. Chỉ sau khi hoàn tác xong mới đi vào các lời gọi con.

Cây phải rỗng ở đầu và cuối mỗi lời gọi. Nếu để lại các đánh dấu của tổ tiên, lời gọi con có thể đếm cả những phần tử không thuộc nửa nhỏ của nó.

Mỗi lần cập nhật và truy vấn tổng tiền tố tốn `O(log n)`. Fenwick lưu số lần xuất hiện, nên nếu trong đoạn có ba phần tử cùng giá trị thì cả ba đều được tính.

Mã giả:

```text
divideValues(low, high, elements, queries):
    nếu queries rỗng: trả về
    nếu low == high:
        gán values[low] cho mọi truy vấn
        trả về

    chia elements theo mid thành small và large
    đánh dấu mọi vị trí trong small trên Fenwick

    với mỗi truy vấn:
        cnt = số vị trí được đánh dấu trong [l,r]
        nếu k <= cnt:
            chuyển truy vấn sang leftQueries
        ngược lại:
            k -= cnt
            chuyển truy vấn sang rightQueries

    gỡ mọi đánh dấu vừa thêm
    divideValues(low, mid, small, leftQueries)
    divideValues(mid+1, high, large, rightQueries)
```

Các danh sách con trong mã giả có thể được cài đặt bằng các đoạn của mảng dùng chung để tránh giữ quá nhiều bản sao ở các mức đệ quy.

## 6. Theo dõi một truy vấn qua miền giá trị

Với mảng:

```text
Vị trí:  1  2  3  4  5
Giá trị: 5  1  4  2  3
```

Xét truy vấn `(1,5,3)`. Các giá trị phân biệt là `1,2,3,4,5`.

| Miền giá trị hiện tại | Nửa nhỏ đang xét | Số phần tử của nửa nhỏ trong đoạn | k trước quyết định | Nhánh đi tới |
|---|---|---:|---:|---|
| `{1,2,3,4,5}` | `{1,2,3}` | 3 | 3 | Nửa nhỏ, giữ `k=3` |
| `{1,2,3}` | `{1,2}` | 2 | 3 | Nửa lớn, đổi `k=1` |
| `{3}` | Không cần chia | Không cần đếm | 1 | Đáp án `3` |

Ở bước thứ hai, chỉ các phần tử trong miền `{1,2,3}` còn là ứng viên. Hai phần tử `1,2` đứng trước đáp án, nên phần tử thứ ba của miền cũ là phần tử thứ nhất của miền còn lại `{3}`.

Với các truy vấn khác, miền `[l,r]` được giữ nguyên theo vị trí gốc dù danh sách phần tử ứng viên đã bị phân hoạch theo giá trị.

## 7. Cài đặt ví dụ A bằng C++17

Chương trình dùng mảng đệm chung để phân hoạch phần tử và truy vấn. Các khoảng trong mảng làm việc là nửa mở, còn đoạn truy vấn đầu vào `[l,r]` là đóng và đánh số từ `1`.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Fenwick {
    int n;
    vector<int> tree;

    void init(int size) {
        n = size;
        tree.assign(n + 1, 0);
    }

    void add(int pos, int delta) {
        for (; pos <= n; pos += pos & -pos) {
            tree[pos] += delta;
        }
    }

    int prefix(int pos) const {
        int result = 0;
        for (; pos > 0; pos -= pos & -pos) {
            result += tree[pos];
        }
        return result;
    }
};

struct Element {
    int position;
    int rank;
};

struct Query {
    int left;
    int right;
    int k;
    int id;
};

Fenwick counts;
vector<Element> elements, elementBuffer;
vector<Query> queries, queryBuffer;
vector<unsigned char> goesLeft;
vector<long long> values, answers;

void divideValues(int low, int high,
                  int elementLeft, int elementRight,
                  int queryLeft, int queryRight) {
    if (queryLeft == queryRight) {
        return;
    }

    if (low == high) {
        for (int i = queryLeft; i < queryRight; ++i) {
            answers[queries[i].id] = values[low];
        }
        return;
    }

    int mid = low + (high - low) / 2;

    int smallCount = 0;
    for (int i = elementLeft; i < elementRight; ++i) {
        if (elements[i].rank <= mid) {
            ++smallCount;
        }
    }

    int elementMid = elementLeft + smallCount;
    int writeLeft = elementLeft;
    int writeRight = elementMid;

    for (int i = elementLeft; i < elementRight; ++i) {
        if (elements[i].rank <= mid) {
            counts.add(elements[i].position, 1);
            elementBuffer[writeLeft++] = elements[i];
        } else {
            elementBuffer[writeRight++] = elements[i];
        }
    }
    for (int i = elementLeft; i < elementRight; ++i) {
        elements[i] = elementBuffer[i];
    }

    int leftQueryCount = 0;
    for (int i = queryLeft; i < queryRight; ++i) {
        Query& query = queries[i];
        int cnt = counts.prefix(query.right)
                - counts.prefix(query.left - 1);

        if (query.k <= cnt) {
            goesLeft[i] = 1;
            ++leftQueryCount;
        } else {
            goesLeft[i] = 0;
            query.k -= cnt;
        }
    }

    // Hoan tac truoc khi xu ly bat ky nhanh con nao.
    for (int i = elementLeft; i < elementMid; ++i) {
        counts.add(elements[i].position, -1);
    }

    int queryMid = queryLeft + leftQueryCount;
    writeLeft = queryLeft;
    writeRight = queryMid;
    for (int i = queryLeft; i < queryRight; ++i) {
        if (goesLeft[i]) {
            queryBuffer[writeLeft++] = queries[i];
        } else {
            queryBuffer[writeRight++] = queries[i];
        }
    }
    for (int i = queryLeft; i < queryRight; ++i) {
        queries[i] = queryBuffer[i];
    }

    divideValues(low, mid,
                 elementLeft, elementMid,
                 queryLeft, queryMid);
    divideValues(mid + 1, high,
                 elementMid, elementRight,
                 queryMid, queryRight);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> a(n);
    for (long long& value : a) {
        cin >> value;
    }

    values = a;
    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    elements.resize(n);
    elementBuffer.resize(n);
    for (int i = 0; i < n; ++i) {
        int rank = static_cast<int>(
            lower_bound(values.begin(), values.end(), a[i])
            - values.begin());
        elements[i] = {i + 1, rank};
    }

    queries.resize(q);
    queryBuffer.resize(q);
    goesLeft.resize(q);
    answers.resize(q);
    for (int i = 0; i < q; ++i) {
        cin >> queries[i].left >> queries[i].right >> queries[i].k;
        queries[i].id = i;
    }

    counts.init(n);
    divideValues(0, static_cast<int>(values.size()) - 1,
                 0, n, 0, q);

    for (long long answer : answers) {
        cout << answer << '\n';
    }
    return 0;
}
```

### Vì sao dùng chung bộ đệm được?

Ở một nút, thuật toán phân hoạch xong và sao chép kết quả về các mảng chính trước khi đệ quy. Hai nhánh con làm việc trên các đoạn không giao nhau của mảng phần tử và mảng truy vấn.

Sau khi đã tính các điểm chia, nút cha không cần giữ nội dung cũ trong bộ đệm. Một nhánh con có thể ghi lại bộ đệm trên đoạn của nó mà không làm hỏng dữ liệu cần cho nhánh còn lại.

Mã truy vấn `id` được giữ nguyên khi phân hoạch. Vì vậy, dù thứ tự làm việc thay đổi, kết quả vẫn được in theo thứ tự đầu vào.

## 8. Tính đúng đắn và độ phức tạp của ví dụ A

### Tính đúng đắn

Ở gốc, mọi phần tử đều thuộc miền ứng viên và `k` là thứ hạng ban đầu, nên bất biến đúng.

Giả sử bất biến đúng tại một nút:

- Fenwick đếm đúng số phần tử nửa nhỏ nằm trong đoạn vị trí của truy vấn.
- Nếu có ít nhất `k` phần tử nửa nhỏ, phần tử thứ `k` nằm trong nửa đó.
- Nếu có ít hơn `k`, phần tử cần tìm nằm trong nửa lớn với thứ hạng mới `k-cnt`.

Do đó bất biến đúng ở nhánh nhận truy vấn. Tại lá, miền chỉ còn một giá trị, nên gán giá trị ấy là đúng.

Mỗi truy vấn đi đúng một nhánh ở mỗi mức và cuối cùng tới một lá. Việc hoàn tác đảm bảo các lượt đếm không ảnh hưởng lẫn nhau.

### Thời gian

Gọi `V` là số giá trị phân biệt. Độ sâu chia miền là `O(log V)` khi `V ≥ 2`.

Trên cùng một mức:

- Mỗi phần tử mảng nằm trong nhiều nhất một nút.
- Mỗi truy vấn nằm trong đúng một nút còn xử lý nó.
- Tổng số lần cập nhật Fenwick và hỏi tổng tiền tố là `O(n+q)`.

Vì mỗi thao tác Fenwick tốn `O(log n)`, cận thường viết là:

\[
O((n+q)\log n\log V),
\]

ngoài chi phí nén tọa độ `O(n log n)`. Một cận gộp không gặp vấn đề khi `n` hoặc `V` bằng `1` là:

\[
O((n+q)\log(n+1)\log(V+1)).
\]

Nếu `V=1`, lời gọi gốc gán ngay đáp án, không chạy các lượt đếm Fenwick trong đệ quy.

Cận này có hai thừa số log. Khi đề có giới hạn thời gian chặt, phải so sánh với yêu cầu cụ thể; không đồng nhất nó với một lời giải chỉ có `O((n+q) log n)`.

### Bộ nhớ

Các mảng phần tử, truy vấn, đệm, kết quả và Fenwick đều có kích thước tuyến tính. Ngăn xếp có độ sâu `O(log V)`. Tổng bộ nhớ là `O(n+q)`.

Nếu cài bằng nhiều vector con và giữ lại bản sao của mọi tổ tiên, bộ nhớ có thể lớn hơn. Không suy bộ nhớ tuyến tính chỉ từ việc mỗi truy vấn đi vào một nhánh; cần xét các bản ghi còn được giữ đồng thời.

## 9. Ví dụ B: chia theo thứ tự sự kiện

Có `m` thao tác theo thứ tự đầu vào:

- `+ x`: chèn thêm một lần xuất hiện của số `x`.
- `? x`: hỏi có bao nhiêu lần chèn **trước thao tác này** có giá trị không vượt `x`.

Ban đầu chưa có số nào. Không có thao tác xóa. Nếu chèn cùng một giá trị nhiều lần, mỗi lần được đếm riêng.

Giới hạn:

- `1 ≤ m ≤ 200000`.
- `-10^9 ≤ x ≤ 10^9`.
- Có thể đọc hết các thao tác trước khi in đáp án.

### Đầu vào và đầu ra

Dòng đầu chứa `m`. Mỗi dòng tiếp theo chứa ký tự `+` hoặc `?` và giá trị `x`. In đáp án từng thao tác hỏi theo thứ tự xuất hiện.

```text
Input
8
+ 3
? 2
+ 1
? 3
+ 3
? 3
? 0
? 1

Output
0
2
3
0
1
```

Một cách khác để giải bài này là Fenwick sau khi nén tọa độ. Ta dùng chia để trị để làm rõ cách tách điều kiện thời gian, cũng là cấu trúc nền cho những bài ngoại tuyến có thêm điều kiện khác.

Ở đây cần đếm các cặp:

\[
(u,v)\quad\text{thỏa}\quad
u<v,\quad u\text{ là chèn},\quad v\text{ là hỏi},\quad x_u\le x_v.
\]

Điều kiện `u<v` là điều kiện theo thời gian. Điều kiện `x_u≤x_v` là điều kiện theo giá trị.

## 10. Phân công các cặp đóng góp cho cây thời gian

Chia một đoạn sự kiện `[left,right)` tại `mid`.

Mọi cặp hợp lệ thuộc một trong ba nhóm:

1. Cả hai sự kiện ở nửa trái.
2. Cả hai sự kiện ở nửa phải.
3. Sự kiện chèn ở nửa trái, sự kiện hỏi ở nửa phải.

Hai nhóm đầu được xử lý đệ quy. Nhóm thứ ba được xử lý tại nút hiện tại.

Không có nhóm “chèn ở nửa phải đóng góp cho hỏi ở nửa trái”, vì nó vi phạm thứ tự thời gian.

Đây là ý tưởng chia để trị theo thời gian thường được gọi là CDQ trong các bài đếm đóng góp ngoại tuyến. Tên kỹ thuật không thay cho việc mô tả chính xác cặp nào được xử lý ở mỗi nút.

### Vì sao một cặp chỉ được tính một lần?

Lấy một lần chèn `u` và một truy vấn `v` với `u<v`. Trong cây chia thời gian, có một nút duy nhất là nút nhỏ nhất chứa cả hai nhưng đặt chúng ở hai nhánh khác nhau.

Tại nút đó, `u` ở trái và `v` ở phải. Cặp được xét trong bước xử lý chéo của nút.

- Ở các nút bên dưới, không nút nào chứa cả hai sự kiện.
- Ở các tổ tiên của nút đó, hai sự kiện thuộc cùng một nhánh con, nên không nằm trong phần xử lý chéo.

Do đó mỗi cặp có đúng một nơi được phân công, tránh cả đếm trùng lẫn bỏ sót.

## 11. Xử lý chéo bằng hai con trỏ theo giá trị

Giả sử hai lời gọi con trả về các sự kiện của chúng đã sắp xếp theo `x`.

Để đếm đóng góp từ nửa trái sang nửa phải:

1. Duyệt các sự kiện nửa phải theo `x` tăng dần.
2. Dùng con trỏ trên nửa trái, tiến qua mọi sự kiện có giá trị không vượt giá trị hiện tại của nửa phải.
3. Trong những sự kiện trái đã đi qua, chỉ tăng bộ đếm cho thao tác chèn.
4. Nếu sự kiện phải là thao tác hỏi, cộng bộ đếm vào đáp án của nó.

Các thao tác hỏi bên trái không đóng góp vào bộ đếm. Các thao tác chèn bên phải không nhận đáp án.

Mỗi con trỏ chỉ tiến, nên bước đếm chéo có chi phí tuyến tính theo độ dài đoạn. Sau đó trộn hai nửa theo giá trị để chuẩn bị cho nút cha.

Mã giả:

```text
divideTime(left, right):
    nếu đoạn có không quá một sự kiện: trả về
    mid = điểm giữa
    divideTime(left, mid)
    divideTime(mid, right)

    p = left
    countLeftAdds = 0
    duyệt j từ mid tới right-1 theo thứ tự giá trị:
        trong khi p < mid và value[p] <= value[j]:
            nếu sự kiện p là chèn:
                tăng countLeftAdds
            tăng p
        nếu sự kiện j là hỏi:
            answer[id[j]] += countLeftAdds

    trộn hai nửa thành một đoạn tăng theo giá trị
```

### Sắp theo giá trị có làm mất thời gian không?

Lúc bắt đầu, mảng sự kiện ở đúng thứ tự thời gian. Một lời gọi chỉ sắp lại các sự kiện **sau khi đã xử lý xong hai nửa thời gian của nó**.

Các phép trộn con không đưa sự kiện ra ngoài đoạn của nhánh con. Khi xử lý chéo tại cha, ta vẫn biết mọi sự kiện thuộc đoạn trái đều xảy ra trước mọi sự kiện thuộc đoạn phải, dù bên trong từng đoạn đã được sắp theo giá trị.

Không được sắp toàn bộ sự kiện theo giá trị trước lần gọi gốc. Khi đó vị trí trái/phải không còn biểu diễn trước/sau theo thời gian.

## 12. Cài đặt ví dụ B bằng C++17

Đây là chương trình độc lập, không ghép chung với `main` của ví dụ A.

```cpp
#include <iostream>
#include <vector>
using namespace std;

struct Event {
    long long value;
    bool isAdd;
    int queryId;
};

vector<Event> events, eventBuffer;
vector<long long> answers;

void divideTime(int left, int right) {
    if (right - left <= 1) {
        return;
    }

    int mid = left + (right - left) / 2;
    divideTime(left, mid);
    divideTime(mid, right);

    int p = left;
    long long leftAdds = 0;

    for (int j = mid; j < right; ++j) {
        while (p < mid && events[p].value <= events[j].value) {
            if (events[p].isAdd) {
                ++leftAdds;
            }
            ++p;
        }

        if (!events[j].isAdd) {
            answers[events[j].queryId] += leftAdds;
        }
    }

    int i = left;
    int j = mid;
    int k = left;

    while (i < mid && j < right) {
        if (events[i].value <= events[j].value) {
            eventBuffer[k++] = events[i++];
        } else {
            eventBuffer[k++] = events[j++];
        }
    }
    while (i < mid) {
        eventBuffer[k++] = events[i++];
    }
    while (j < right) {
        eventBuffer[k++] = events[j++];
    }
    for (int pos = left; pos < right; ++pos) {
        events[pos] = eventBuffer[pos];
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int m;
    cin >> m;

    events.resize(m);
    eventBuffer.resize(m);
    int queryCount = 0;

    for (int i = 0; i < m; ++i) {
        char type;
        long long value;
        cin >> type >> value;

        if (type == '+') {
            events[i] = {value, true, -1};
        } else {
            events[i] = {value, false, queryCount++};
        }
    }

    answers.assign(queryCount, 0);
    divideTime(0, m);

    for (long long answer : answers) {
        cout << answer << '\n';
    }
    return 0;
}
```

Đáp án của một truy vấn không vượt số thao tác chèn, nhưng dùng `long long` giúp giữ kiểu tổng nhất quán nếu sau này bài toán được mở rộng thành cộng trọng số. Chương trình hiện tại chỉ đếm lần xuất hiện, không có trọng số hay xóa.

Việc giữ `queryId` đảm bảo đáp án in theo thứ tự truy vấn ban đầu sau khi mảng sự kiện bị trộn theo giá trị.

### Dấu bằng thuộc điều kiện bài toán

Vì hỏi số giá trị không vượt `x`, vòng tiến con trỏ dùng `<=`. Nếu đề hỏi số giá trị nhỏ hơn `x`, điều kiện đếm phải đổi thành `<`.

Không chỉ dựa vào thứ tự phá hòa của bước trộn để quyết định điều kiện đếm. Trong chương trình, bước đếm chéo và bước trộn là hai công việc riêng; dấu so sánh của phép đếm phải thể hiện đúng yêu cầu.

## 13. Chứng minh và chi phí của ví dụ B

### Tính đúng đắn

Quy nạp theo độ dài đoạn sự kiện:

- Đoạn có một sự kiện không có cặp chèn–hỏi nội bộ, nên không cần cộng gì.
- Hai lời gọi con tính đúng mọi cặp nằm hoàn toàn trong mỗi nửa.
- Ở bước chéo, con trỏ trái đi qua đúng các sự kiện có giá trị không vượt ngưỡng hiện tại của nửa phải. Bộ đếm chỉ nhận thao tác chèn, nên mỗi truy vấn phải nhận đúng số lần chèn trái thỏa điều kiện.
- Các sự kiện trái đều xảy ra trước sự kiện phải theo cách chia thời gian.

Ba nhóm cặp không giao nhau và bao phủ mọi cặp hợp lệ. Vì vậy đoạn cha được xử lý đúng.

Bước trộn không làm thay đổi các đáp án đã tính; nó chỉ chuẩn bị thứ tự giá trị cho cha.

### Thời gian và bộ nhớ

Với đoạn dài `s`, bước đếm chéo và trộn đều tốn `O(s)`. Hai phần con gần bằng nhau, nên:

\[
T(m)=T(\lfloor m/2\rfloor)+T(\lceil m/2\rceil)+O(m)
=O(m\log m).
\]

Các mảng sự kiện, bộ đệm và đáp án có kích thước `O(m)`. Ngăn xếp có độ sâu `O(log m)`. Tổng bộ nhớ là `O(m)`.

Không có Fenwick trong ví dụ B vì điều kiện ngoài thời gian chỉ là một phép so sánh giá trị một chiều. Nếu thêm nhiều chiều điều kiện, bước xử lý chéo có thể cần cấu trúc khác và độ phức tạp phải tính lại.

## 14. Những lỗi thường gặp ở hai kiểu chia

| Lỗi | Hậu quả | Điều cần giữ |
|---|---|---|
| Đi sang nửa giá trị lớn mà không trừ `cnt` | Tìm sai thứ hạng trong miền còn lại | `k` là thứ hạng tương đối theo miền ứng viên |
| Đếm toàn bộ phần tử nửa nhỏ thay vì chỉ trong `[l,r]` | Dùng dữ liệu ngoài truy vấn | Vị trí gốc phải được giữ |
| Không hoàn tác Fenwick | Đếm lẫn phần tử của các nút khác | Cây rỗng trước và sau mỗi lời gọi |
| Loại các phần tử mảng trùng giá trị | Mất số lần xuất hiện | Nén giá trị phân biệt, không xóa bản ghi vị trí |
| Sắp toàn bộ sự kiện theo giá trị từ đầu | Mất ý nghĩa thời gian | Mảng gốc phải ở thứ tự sự kiện |
| Tính cả cập nhật phải cho truy vấn trái | Cho tương lai tác động quá khứ | Chỉ đếm chéo từ trái sang phải |
| Cộng cặp cùng một nửa ở cả cha và con | Đếm trùng | Cha chỉ xử lý cặp tách qua hai nhánh |
| Quên mã truy vấn khi phân hoạch hoặc trộn | In sai thứ tự | Đáp án lưu bằng `id` ban đầu |
| Dùng `top`, `rank` hay ngưỡng như chỉ số vị trí | Truy cập sai miền dữ liệu | Phân biệt giá trị, hạng và vị trí |

Một kiểm tra hữu ích khi tự gỡ lỗi ví dụ A là theo dõi tổng Fenwick ở đầu và cuối lời gọi: phải bằng `0`. Nhưng tổng bằng `0` chỉ là điều kiện cần; vẫn phải hoàn tác đúng từng vị trí, không phải cộng và trừ nhầm chỗ rồi thấy tổng cân bằng.

Với ví dụ B, hãy thử truy vấn xuất hiện trước mọi lần chèn nhưng có ngưỡng rất lớn. Đáp án vẫn phải bằng `0`; nếu khác `0`, khả năng cao bước chia hoặc đếm đã cho dữ liệu tương lai tham gia.

## 15. Thời gian thực và thứ tự đầu vào không phải lúc nào cũng giống nhau

Trong ví dụ B, “thời gian” là chỉ số thao tác, nên không có hai sự kiện cùng vị trí thời gian.

Nếu đề cho timestamp thực, phải xác định rõ:

- Cập nhật ở cùng timestamp có được tính cho truy vấn hay không?
- Các thao tác cùng timestamp có thứ tự riêng theo đầu vào không?
- Truy vấn hỏi trạng thái trước hay sau nhóm cập nhật tại thời điểm đó?

Chỉ sau khi trả lời mới xác lập thứ tự sự kiện và áp dụng chia thời gian. Không tự chọn phá hòa theo loại thao tác chỉ vì một bài khác đã làm như vậy.

Tương tự, chia theo giá trị dựa vào miền **đáp án**, không phải cứ thấy một số lớn là chia đôi khoảng số học. Nếu đáp án không có quan hệ đơn điệu theo ngưỡng, bước phân loại truy vấn có thể không tồn tại.

## 16. Khi nào nên cân nhắc các kỹ thuật này?

### Chia theo giá trị đáng thử khi

- Đáp án thuộc một miền có thứ tự.
- Có thể xác định truy vấn đi trái hay phải bằng một phép đếm hoặc kiểm tra ngưỡng.
- Nhiều truy vấn đang xét cùng miền có thể dùng chung một lượt xử lý dữ liệu.
- Biết trước toàn bộ truy vấn và có thể sắp xếp lại công việc mà vẫn lưu được mã trả lời.

Không được mặc nhiên dùng mã ví dụ A khi mảng có cập nhật. Khi giá trị tại một vị trí thay đổi theo thời gian, cần biểu diễn cả thêm và bỏ ảnh hưởng đúng thời điểm; đó là một mô hình mở rộng cần chứng minh riêng.

### Chia theo thời gian đáng thử khi

- Truy vấn nhận tổng đóng góp của các sự kiện xảy ra trước nó.
- Đóng góp có thể cộng dồn độc lập theo cặp hoặc theo trọng số phù hợp.
- Các đóng góp chéo giữa hai nửa có thể xử lý nhanh hơn thử mọi cặp.
- Kết quả của truy vấn không quyết định việc có thể đọc các truy vấn sau hay không.

Không phải mọi bài chia thời gian đều dùng đúng bước trộn của ví dụ B. Có những bài đối tượng có hiệu lực trên một khoảng thời gian, được gán vào các nút phủ khoảng rồi áp dụng và hoàn tác trạng thái khi duyệt cây. Khi đó phải quản lý vòng đời đối tượng và cơ chế hoàn tác, thay vì cộng các cặp chèn–hỏi như ở đây.

Chọn kỹ thuật dựa trên loại đóng góp và bất biến, không chỉ dựa trên việc đề có chữ “thời gian”.

## 17. Ca kiểm tra để tự đối chiếu

### Với truy vấn phần tử thứ k

Mỗi hàng là một trường hợp độc lập.

| Mảng | Truy vấn `(l,r,k)` | Đáp án | Điều cần kiểm tra |
|---|---|---:|---|
| `[7]` | `(1,1,1)` | 7 | Miền giá trị chỉ có một phần tử |
| `[5,5,5,5]` | `(1,4,3)` | 5 | Giá trị trùng vẫn tính đủ số lần |
| `[5,1,4,2,3]` | `(1,5,3)` | 3 | Nhiều lần chuyển miền |
| `[5,1,4,2,3]` | `(2,4,2)` | 2 | Đếm trong đoạn vị trí |
| `[-4,0,-4,9]` | `(1,4,2)` | -4 | Số âm và trùng giá trị |
| `[-4,0,-4,9]` | `(2,4,3)` | 9 | `k` bằng độ dài đoạn |
| `[8,2,6,4]` | `(2,3,1)` | 2 | Chọn phần tử nhỏ nhất trong đoạn hẹp |

Khi tự viết bộ đối chiếu nhỏ, có thể sao chép đoạn truy vấn, sắp xếp rồi lấy phần tử tại chỉ số `k-1`. Nên tạo nhiều truy vấn cùng đoạn nhưng có `k` khác nhau để phát hiện lỗi cập nhật thứ hạng hoặc dùng chung trạng thái sai.

### Với dãy sự kiện

| Dãy thao tác | Các đáp án theo thứ tự hỏi | Điều cần kiểm tra |
|---|---|---|
| `? 100; + 1; ? 100` | `0, 1` | Không nhận ảnh hưởng từ tương lai |
| `+ 3; ? 3; + 3; ? 3` | `1, 2` | Dấu bằng và số lần chèn trùng |
| `+ -2; + 4; ? -3; ? -2; ? 4` | `0, 1, 2` | Ngưỡng âm và các biên giá trị |
| `? 0; ? 1; ? 2` | `0, 0, 0` | Không có cập nhật |
| `+ 1; + 2; + 3` | Không có dòng đáp án | Không có truy vấn |

Trong bảng, dấu chấm phẩy chỉ ngăn cách các thao tác; đầu vào thực tế vẫn ghi mỗi thao tác trên một dòng.

Bộ đối chiếu đơn giản cho ví dụ B là lưu mọi lần chèn đã gặp, rồi ở mỗi truy vấn duyệt chúng và đếm giá trị không vượt ngưỡng. Chi phí bậc hai chấp nhận được khi chỉ dùng dữ liệu nhỏ để đối chiếu.

Các ca trong bài được đưa ra để kiểm tra bằng lập luận. Bài không khẳng định đã chạy các chương trình, đo thời gian hoặc có một verdict AC từ hệ thống chấm.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Trong ví dụ A, vì sao dùng Fenwick theo vị trí mà không theo hạng giá trị?

**Trả lời:** Việc chia đệ quy đã xác định nửa miền giá trị cần xét. Câu hỏi còn lại là bao nhiêu phần tử của nửa đó nằm trong đoạn vị trí `[l,r]`, nên Fenwick đánh dấu vị trí gốc và hỏi tổng đoạn.

### Câu 2: Đi sang phải với `k-cnt` có làm thay đổi yêu cầu gốc không?

**Trả lời:** Không. Ta đang biểu diễn cùng một phần tử cần tìm bằng thứ hạng trong tập ứng viên nhỏ hơn. Bỏ `cnt` phần tử chắc chắn đứng trước nó thì thứ hạng còn lại giảm đúng `cnt`.

### Câu 3: Có thể chỉ xóa Fenwick sau khi xử lý cả hai nhánh con không?

**Trả lời:** Không với bất biến cây rỗng của mã đã cho. Nhánh con sẽ nhận các đánh dấu từ cha và đếm sai tập nửa nhỏ của nó. Mọi cập nhật tạm của nút phải được hoàn tác trước khi đệ quy.

### Câu 4: Trong ví dụ B, vì sao đếm cập nhật trái cho truy vấn phải là đủ?

**Trả lời:** Cặp cùng một nửa đã được lời gọi con xử lý. Cặp chèn phải–hỏi trái không hợp lệ theo thời gian. Chỉ còn cặp chèn trái–hỏi phải cần xử lý tại nút.

### Câu 5: Nếu hai sự kiện có cùng giá trị, làm sao biết có tính đóng góp không?

**Trả lời:** Theo yêu cầu “không vượt”, một lần chèn trước truy vấn có cùng giá trị phải được tính. Điều kiện tiến con trỏ là `<=`. Thứ tự thời gian vẫn do cách chia, không do phép so sánh giá trị.

### Câu 6: Tại sao không sắp toàn bộ sự kiện theo giá trị ngay từ đầu cho tiện?

**Trả lời:** Khi đó hai nửa vị trí không còn là trước và sau theo thời gian. Một lần chèn xảy ra sau truy vấn có thể bị đặt sang nửa trái và được tính sai. Chỉ trộn theo giá trị sau khi đã phân công các nửa thời gian của lời gọi.

### Câu 7: Hai kỹ thuật có luôn chạy trực tuyến được không?

**Trả lời:** Không. Các chương trình đều cần đọc trước dữ liệu rồi sắp xếp lại công việc. Nếu truy vấn sau được mã hóa bằng đáp án trước hoặc đề yêu cầu tương tác trả lời ngay, phải chọn cách xử lý phù hợp với ràng buộc đó.