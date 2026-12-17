# Áp dụng sweep line cho bài toán hình học phù hợp

## 1. Mục tiêu và kiến thức cần có

Sweep line, hay đường quét, là cách biến một bài toán hình học hai chiều thành một dãy sự kiện một chiều. Thay vì kiểm tra mọi cặp đối tượng, ta đi theo thứ tự tọa độ và duy trì đúng những đối tượng còn ảnh hưởng đến kết quả.

Sau bài này, bạn cần làm được bốn việc:

- Nhận ra khi nào trạng thái hình học chỉ thay đổi tại một số tọa độ hữu hạn.
- Xác định sự kiện, tập đang hoạt động và truy vấn cần trả lời.
- Chọn đúng cấu trúc dữ liệu: Fenwick tree để đếm, segment tree để duy trì độ dài hợp.
- Xử lý tọa độ trùng nhau, quy ước biên, nén tọa độ và tràn số trước khi nộp bài.

Bạn nên biết sắp xếp, tìm kiếm nhị phân, tổng tiền tố, Fenwick tree và segment tree cơ bản. Phần tính diện tích hợp hình chữ nhật sẽ giải thích riêng bất biến của cây để bạn có thể tự cài đặt.

## 2. Từ đường quét đến mô hình sự kiện

Tưởng tượng một đường thẳng đứng di chuyển từ trái sang phải. Tọa độ hiện tại của đường quét là `x`.

Nếu các đối tượng có biên thẳng đứng tại các tọa độ đã biết, trạng thái không đổi trong khoảng giữa hai tọa độ sự kiện liên tiếp. Ta không cần mô phỏng từng vị trí thực của đường quét; chỉ cần xử lý những chỗ có thay đổi.

Một lời giải đường quét thường gồm:

1. **Sự kiện:** điều gì xuất hiện, biến mất hoặc cần được hỏi tại một tọa độ?
2. **Trạng thái hoạt động:** những đối tượng nào hiện còn tác dụng?
3. **Cấu trúc dữ liệu:** hỗ trợ cập nhật và truy vấn gì trên trạng thái đó?
4. **Quy tắc cùng tọa độ:** sự kiện nào phải được nhìn thấy trước truy vấn?
5. **Bất biến:** sau mỗi nhóm sự kiện, trạng thái có ý nghĩa chính xác là gì?

Khung xử lý theo nhóm:

```text
sắp xếp sự kiện theo x
khởi tạo trạng thái rỗng
với mỗi nhóm sự kiện có cùng x:
    thu kết quả của dải nằm trước x nếu bài toán cần tích lũy
    xử lý cập nhật và truy vấn tại x theo đúng quy ước biên
```

Không có một thứ tự cập nhật dùng được cho mọi bài. Đếm giao điểm có tính đầu mút và tính diện tích hợp dùng hai cách diễn giải biên khác nhau.

### Khi nào nên nghĩ đến sweep line?

| Dấu hiệu trong đề | Trạng thái một chiều phù hợp |
|---|---|
| Đếm giao giữa đoạn ngang và đoạn dọc | Số đoạn ngang đang hoạt động theo tung độ |
| Tính diện tích hợp các hình chữ nhật song song trục | Độ dài hợp các khoảng trên trục `y` |
| Đếm điểm trong các hình chữ nhật truy vấn ngoại tuyến | Số điểm đã đi qua, được lập chỉ mục theo `y` |

Ví dụ, với `n = 200000`, duyệt mọi cặp đối tượng có thể tạo gần `2 × 10^10` cặp. Mô hình sự kiện kết hợp cập nhật `O(log n)` thường giảm tổng thời gian xuống `O(n log n)`. Tuy nhiên, chỉ sắp xếp theo `x` chưa đủ: truy vấn trạng thái cũng phải nhanh.

## 3. Mô hình thứ nhất: đếm giao giữa đoạn ngang và đoạn dọc

### 3.1. Phát biểu chính xác trước khi chọn sự kiện

Cho các đoạn ngang và đoạn dọc có độ dài dương. Mỗi đoạn là một đối tượng riêng, kể cả khi hai đoạn trùng nhau. Hãy đếm số **cặp gồm một đoạn ngang và một đoạn dọc có giao nhau**, có tính giao tại đầu mút.

Không đếm giao giữa hai đoạn ngang hoặc giữa hai đoạn dọc. Đây cũng không phải bài đếm số tọa độ giao điểm phân biệt: nhiều cặp có thể gặp nhau tại cùng một điểm.

Với đoạn ngang từ `(xL, y)` đến `(xR, y)`, chuẩn hóa `xL < xR` và tạo:

- `ADD(xL, y)`: thêm một đoạn tại tung độ `y`.
- `REMOVE(xR, y)`: xóa một đoạn tại tung độ `y`.

Với đoạn dọc có hoành độ `x`, tung độ từ `yL` đến `yR`, chuẩn hóa `yL < yR` và tạo:

- `QUERY(x, yL, yR)`: đếm đoạn ngang đang hoạt động có tung độ trong `[yL, yR]`.

### 3.2. Vì sao Fenwick tree phù hợp?

Tại một thời điểm, mỗi đoạn ngang đóng góp `1` vào một tung độ. Truy vấn của đoạn dọc là tổng số đóng góp trong một khoảng tung độ. Đây là cập nhật điểm và truy vấn tổng đoạn, đúng với khả năng của Fenwick tree.

Tung độ có thể âm hoặc rất lớn, nên nén các tung độ của đoạn ngang:

```text
Y = danh sách tung độ các đoạn ngang
sắp xếp Y và loại phần tử trùng
```

Không bắt buộc đưa hai đầu mút của đoạn dọc vào `Y`. Với một truy vấn `[yL, yR]`, đặt:

```text
l = lower_bound(Y, yL)   // số phần tử trong Y nhỏ hơn yL
r = upper_bound(Y, yR)   // số phần tử trong Y không lớn hơn yR
đáp án truy vấn = prefix(r) - prefix(l)
```

Ở đây `prefix(k)` là tổng trên `k` vị trí đầu tiên của mảng nén, tức các chỉ số `0..k-1`. Khi cài Fenwick đánh số từ `1`, tung độ ở vị trí `p` của `Y` được cập nhật tại chỉ số `p+1`.

Nếu `l == r`, đoạn dọc không chứa tung độ nào đã nén và kết quả bằng `0`. Nếu không có đoạn ngang nào, mọi truy vấn đều trả về `0`.

### 3.3. Thứ tự cùng hoành độ là một phần của lời giải

Vì có tính đầu mút, tại cùng `x` phải xử lý:

```text
ADD → QUERY → REMOVE
```

- Đoạn ngang bắt đầu ở `x` phải được đếm.
- Đoạn ngang kết thúc ở `x` cũng phải được đếm.

Có thể gán loại sự kiện lần lượt `0, 1, 2`, rồi sắp xếp theo cặp `(x, loại)`.

Đừng dùng thứ tự này một cách máy móc nếu đề đổi sang giao trong phần trong của cả hai đoạn. Khi loại hai đầu mút của đoạn ngang, cần `REMOVE → QUERY → ADD`; đồng thời khoảng truy vấn tung độ cũng phải là khoảng mở. Cả hai chiều đều ảnh hưởng đến định nghĩa giao.

### 3.4. Ví dụ truy vết

Có ba đoạn ngang:

- `H1`: `(0,1)` đến `(5,1)`.
- `H2`: `(2,3)` đến `(7,3)`.
- `H3`: `(5,1)` đến `(8,1)`.

Và ba đoạn dọc:

- `V1`: `x = 5`, từ `y = 0` đến `y = 3`.
- `V2`: `x = 2`, từ `y = 2` đến `y = 4`.
- `V3`: `x = 9`, từ `y = 0` đến `y = 4`.

Danh sách nén là `Y = [1,3]`.

| Hoành độ truy vấn | Trạng thái lúc QUERY | Kết quả |
|---|---|---:|
| `2` | `H1`, `H2` | `V2` gặp `H2`: `1` |
| `5` | `H1`, `H2`, `H3` | `V1` gặp cả ba: `3` |
| `9` | Rỗng | `V3`: `0` |

Tổng là `4` cặp. Tại `(5,1)`, `V1` gặp cả `H1` và `H3`. Vì đang đếm cặp, hai giao này đóng góp `2`, dù cùng một tọa độ.

### 3.5. Mã giả và chứng minh ngắn

```text
ans = 0  // kiểu số nguyên 64 bit
for sự kiện e theo thứ tự (x, loại):
    nếu e là ADD:
        Fenwick.add(rank(e.y) + 1, +1)
    nếu e là QUERY:
        l = lower_bound(Y, e.yL)
        r = upper_bound(Y, e.yR)
        ans += Fenwick.prefix(r) - Fenwick.prefix(l)
    nếu e là REMOVE:
        Fenwick.add(rank(e.y) + 1, -1)
```

Ngay tại mỗi QUERY, một đoạn ngang có trong Fenwick khi và chỉ khi `xL <= x <= xR`. Truy vấn tổng chỉ giữ những đoạn có `yL <= y <= yR`. Hai điều kiện này tương đương với việc cặp ngang-dọc giao nhau. Mỗi đoạn dọc có đúng một QUERY, nên mỗi cặp hợp lệ được đếm đúng một lần.

Nếu có `h` đoạn ngang và `v` đoạn dọc, đáp án có thể đạt `h × v`; không dùng `int` cho tổng kết quả. Tổng thời gian là `O((h+v) log(h+v))`, bộ nhớ `O(h+v)`.

## 4. Mô hình thứ hai: diện tích hợp hình chữ nhật

Đây là bài tiêu biểu cho việc phải chọn một trạng thái mạnh hơn tổng số phần tử.

### 4.1. Bài toán thực hành

Cho `n` hình chữ nhật song song với hai trục tọa độ. Mỗi hình được mô tả bằng hai đỉnh đối diện `(x1,y1)` và `(x2,y2)`; thứ tự hai đỉnh có thể bất kỳ.

- `0 <= n <= 200000`.
- Các tọa độ là số nguyên, trị tuyệt đối không vượt quá `10^12`.
- Hình có chiều rộng hoặc chiều cao bằng `0` không đóng góp diện tích.
- Tính chính xác diện tích phần mặt phẳng được ít nhất một hình che phủ.

Định dạng đầu vào:

```text
n
x1 y1 x2 y2
... n dòng hình chữ nhật ...
```

Đầu ra là một số nguyên, không lấy modulo.

### 4.2. Dải giữa hai sự kiện

Chuẩn hóa để `x1 < x2`, `y1 < y2` và bỏ hình suy biến. Mỗi hình sinh hai sự kiện:

```text
(x1, y1, y2, +1)
(x2, y1, y2, -1)
```

Ta biểu diễn vùng của hình bằng `[x1,x2) × [y1,y2)`. Bỏ hoặc giữ các đường biên không làm thay đổi diện tích, còn quy ước nửa mở giúp mô tả việc thêm và xóa nhất quán.

Giả sử vừa xử lý xong tất cả sự kiện tại `prevX`. Độ dài hợp của các khoảng `y` đang hoạt động là `coveredY`. Nếu sự kiện kế tiếp nằm tại `x`, các hình hoạt động không đổi trên dải `[prevX,x)`. Phần diện tích của dải đó là:

```text
coveredY × (x - prevX)
```

Vì vậy, tại mỗi nhóm sự kiện ở `x`:

1. Cộng diện tích của dải **trước `x`**, dùng trạng thái hiện tại.
2. Áp dụng toàn bộ sự kiện tại `x`.
3. Gán `prevX = x`.

Không cộng diện tích sau từng sự kiện trong cùng một nhóm. Các nhóm cùng tọa độ không tạo ra dải có chiều rộng dương, nên thứ tự thêm/xóa bên trong nhóm không ảnh hưởng kết quả cuối nhóm.

### 4.3. Vì sao cộng độ dài từng hình là sai?

Nếu hai khoảng hoạt động là `[0,2)` và `[1,4)`, tổng độ dài là `2+3=5` nhưng độ dài hợp chỉ là `4`. Fenwick cộng đóng góp thông thường sẽ đếm lặp phần `[1,2)`.

Trạng thái cần duy trì là **độ dài được phủ ít nhất một lần**, không phải tổng số lần phủ hoặc tổng chiều cao các hình. Ta dùng segment tree có số lần phủ và độ dài hợp.

## 5. Nén tọa độ cho đại lượng có độ dài

Lấy toàn bộ `y1`, `y2` của những hình không suy biến, sắp xếp rồi loại trùng:

```text
Y[0] < Y[1] < ... < Y[m-1]
```

Các lá của cây không đại diện cho điểm `Y[i]`, mà cho các **khoảng cơ sở**:

```text
[Y[0],Y[1]), [Y[1],Y[2]), ..., [Y[m-2],Y[m-1])
```

Có `m-1` khoảng cơ sở. Khoảng `[y1,y2)` có hai đầu mút ở chỉ số `a`, `b` sẽ cập nhật các lá `a..b-1`.

Ví dụ `Y = [1,4,10]`:

| Lá | Khoảng thật | Độ dài |
|---:|---|---:|
| `0` | `[1,4)` | `3` |
| `1` | `[4,10)` | `6` |

Phủ cả hai lá tạo độ dài `9`, không phải `2`. Nén tọa độ giữ thứ tự nhưng không giữ khoảng cách; mọi phép tính độ dài phải quay về tọa độ gốc.

## 6. Segment tree duy trì độ dài hợp

Một nút quản lý các lá `l..r`, tương ứng khoảng thật `[Y[l],Y[r+1])`. Mỗi nút lưu:

- `cover`: số cập nhật phủ trọn nút đang có hiệu lực, được lưu trực tiếp tại nút đó.
- `len`: độ dài hợp được phủ trong khoảng của nút, xét các cập nhật lưu ở nút và cây con, chưa tính sự phủ từ tổ tiên.

`cover` không phải tổng số hình giao với nút: những hình chỉ phủ một phần được biểu diễn bên dưới cây con.

Quy tắc tính lại `len`:

```text
nếu cover > 0:
    len = Y[r+1] - Y[l]
ngược lại, nếu l == r:
    len = 0
ngược lại:
    len = len_con_trái + len_con_phải
```

Khi nút được phủ trọn ít nhất một lần, toàn bộ khoảng của nó đã thuộc hợp. Khi không có phủ trọn tại nút, phần còn được phủ chỉ có thể đến từ hai cây con. Tại gốc không có tổ tiên, nên `len` của gốc chính là `coveredY` cần tìm.

### Vì sao không cần lazy propagation thông thường?

Các lần phủ trọn được giữ bằng `cover` ngay tại nút, không cần đẩy xuống con. Các cập nhật chỉ phủ một phần vẫn đi xuống cây con, **kể cả khi nút cha đang có `cover > 0`**. Nhờ vậy, khi một lớp phủ ở cha bị xóa, thông tin còn lại ở con vẫn đúng.

Cũng không được đặt `len = 0` chỉ vì vừa xóa một hình. Một hình khác có thể vẫn phủ toàn bộ hoặc một phần cùng khoảng đó.

## 7. Cài đặt hoàn chỉnh C++17

Đoạn mã dưới đây dùng `__int128`, được GCC/Clang hỗ trợ trong môi trường thi phổ biến. Với tọa độ của đề, chiều dài tối đa là `2 × 10^12`, nằm trong `long long`, nhưng diện tích có thể đạt `4 × 10^24`, vượt quá số nguyên 64 bit.

```cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using i128 = __int128_t;

struct Event {
    i64 x, y1, y2;
    int delta;
};

class UnionLengthTree {
    int n;  // Số khoảng cơ sở, không phải số tọa độ.
    const vector<i64>& ys;
    vector<int> cover;
    vector<i64> len;

    void pull(int v, int l, int r) {
        if (cover[v] > 0) {
            len[v] = ys[r + 1] - ys[l];
        } else if (l == r) {
            len[v] = 0;
        } else {
            len[v] = len[v * 2] + len[v * 2 + 1];
        }
    }

    void update(int v, int l, int r,
                int ql, int qr, int delta) {
        if (qr < l || r < ql) return;
        if (ql <= l && r <= qr) {
            cover[v] += delta;
            pull(v, l, r);
            return;
        }
        int mid = l + (r - l) / 2;
        update(v * 2, l, mid, ql, qr, delta);
        update(v * 2 + 1, mid + 1, r, ql, qr, delta);
        pull(v, l, r);
    }

public:
    explicit UnionLengthTree(const vector<i64>& y)
        : n(static_cast<int>(y.size()) - 1), ys(y),
          cover(4 * max(1, n), 0), len(4 * max(1, n), 0) {}

    void add(int l, int r, int delta) {
        if (n <= 0 || l > r) return;
        update(1, 0, n - 1, l, r, delta);
    }

    i64 totalLength() const {
        return n > 0 ? len[1] : 0;
    }
};

void printNonNegative(i128 value) {
    if (value == 0) {
        cout << "0\n";
        return;
    }
    string s;
    while (value > 0) {
        s.push_back(char('0' + int(value % 10)));
        value /= 10;
    }
    reverse(s.begin(), s.end());
    cout << s << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;

    vector<Event> events;
    vector<i64> ys;
    events.reserve(2 * n);
    ys.reserve(2 * n);

    for (int i = 0; i < n; ++i) {
        i64 x1, y1, x2, y2;
        cin >> x1 >> y1 >> x2 >> y2;
        if (x1 > x2) swap(x1, x2);
        if (y1 > y2) swap(y1, y2);
        if (x1 == x2 || y1 == y2) continue;
        events.push_back({x1, y1, y2, +1});
        events.push_back({x2, y1, y2, -1});
        ys.push_back(y1);
        ys.push_back(y2);
    }

    if (events.empty()) {
        cout << "0\n";
        return 0;
    }

    sort(ys.begin(), ys.end());
    ys.erase(unique(ys.begin(), ys.end()), ys.end());
    sort(events.begin(), events.end(),
         [](const Event& a, const Event& b) {
             return a.x < b.x;
         });

    UnionLengthTree tree(ys);
    i128 area = 0;
    i64 prevX = events.front().x;
    size_t i = 0;

    while (i < events.size()) {
        i64 x = events[i].x;
        area += static_cast<i128>(tree.totalLength()) * (x - prevX);

        size_t j = i;
        while (j < events.size() && events[j].x == x) {
            int a = int(lower_bound(ys.begin(), ys.end(),
                                    events[j].y1) - ys.begin());
            int b = int(lower_bound(ys.begin(), ys.end(),
                                    events[j].y2) - ys.begin());
            tree.add(a, b - 1, events[j].delta);
            ++j;
        }
        prevX = x;
        i = j;
    }

    printNonNegative(area);
    return 0;
}
```

Lưu ý phép ép kiểu phải xuất hiện **trước phép nhân**. Nếu nhân bằng `long long` rồi mới gán sang `__int128`, tràn số đã xảy ra và không thể khôi phục.

Trong mã này, `ys` đã nén xong trước khi tạo cây và không bị sửa sau đó, nên tham chiếu được giữ trong cây luôn hợp lệ. Với dữ liệu đã loại suy biến, có sự kiện thì luôn có ít nhất hai tung độ phân biệt.

## 8. Ví dụ tính tay và chứng minh

### 8.1. Truy vết diện tích

Đầu vào:

```text
2
0 0 3 2
2 1 5 4
```

Gọi hai hình là `A` và `B`.

| `x` | Dải vừa đi qua | Độ dài hợp trước cập nhật | Diện tích thêm | Cập nhật tại `x` |
|---:|---|---:|---:|---|
| `0` | Rỗng | `0` | `0` | Thêm `A`, độ dài thành `2` |
| `2` | `[0,2)` | `2` | `4` | Thêm `B`, độ dài thành `4` |
| `3` | `[2,3)` | `4` | `4` | Xóa `A`, độ dài còn `3` |
| `5` | `[3,5)` | `3` | `6` | Xóa `B`, độ dài còn `0` |

Kết quả:

```text
14
```

Đối chiếu bằng công thức cho hai hình: diện tích `A` là `6`, diện tích `B` là `9`, phần giao có diện tích `1`, nên hợp có diện tích `6+9-1=14`.

### 8.2. Chứng minh đúng

**Bổ đề 1: Trạng thái không đổi trong một dải sự kiện.** Mỗi hình chỉ bắt đầu hoặc kết thúc ở hoành độ của một sự kiện. Giữa hai hoành độ sự kiện liên tiếp, không hình nào bắt đầu hay kết thúc. Vì thế, hợp các khoảng tung độ đang hoạt động là cố định trong dải.

**Bổ đề 2: Gốc segment tree lưu đúng độ dài hợp.** Nếu `cover > 0`, toàn khoảng của nút được phủ. Nếu `cover == 0`, tại lá không còn phủ nào; tại nút trong, phần được phủ là hợp của hai khoảng con không chồng lấn về độ dài. Quy tắc `pull` vì thế đúng từ lá lên gốc. Mỗi lần thêm/xóa cập nhật đúng các khoảng cơ sở của hình, nên bất biến được giữ sau cập nhật.

**Kết luận:** Theo hai bổ đề, diện tích mỗi dải đúng bằng chiều rộng nhân độ dài hợp mà cây đang lưu. Các dải có phần trong rời nhau và bao trùm toàn bộ vùng có thể được phủ. Cộng chúng cho đúng diện tích hợp, không bỏ sót và không đếm lặp.

### 8.3. Thời gian và bộ nhớ

Có không quá `2n` sự kiện và `2n` tung độ trước khi loại trùng.

- Tạo sự kiện: `O(n)`.
- Sắp xếp và nén tọa độ: `O(n log n)`.
- Mỗi sự kiện cập nhật một đoạn trong `O(log n)`; hai lần tìm kiếm nhị phân cũng `O(log n)`.
- Lấy độ dài hợp tại gốc: `O(1)`.

Tổng thời gian `O(n log n)`, bộ nhớ `O(n)`. Sau sự kiện cuối cùng, không còn hình hoạt động nên không cần thêm một dải vô hạn ở bên phải.

## 9. Các lỗi cần tìm khi hệ thống chấm báo sai

| Lỗi | Biểu hiện và cách sửa |
|---|---|
| Dùng số lượng lá làm độ dài | Tọa độ thưa cho kết quả sai; dùng `Y[r+1] - Y[l]` |
| Cập nhật `a..b` thay vì `a..b-1` | Phủ thừa một khoảng hoặc vượt biên cây |
| Cộng tổng chiều cao từng hình | Đếm lặp phần chồng lấn; cần độ dài hợp |
| Xóa hình bằng cách gán độ dài về `0` | Mất phần phủ của hình khác; cần bộ đếm `cover` |
| Bỏ qua cập nhật con vì cha đã được phủ | Khi xóa phủ của cha, trạng thái con bị thiếu |
| Cập nhật tại `x` rồi tính dải bên trái | Dùng trạng thái bên phải cho dải trước đó; cộng diện tích trước cập nhật |
| Dùng `int` cho tọa độ hoặc tổng giao | Tràn số; chọn kiểu theo cận tính được từ đề |
| Ép sang kiểu rộng sau phép nhân | Kết quả đã tràn trước khi ép kiểu |
| Không chuẩn hóa hai đỉnh | Tạo khoảng âm hoặc sự kiện xóa trước thêm |
| Không xử lý đầu vào rỗng | Truy cập `events.front()` khi không có sự kiện |
| Gán cùng quy tắc biên cho mọi bài | Sai ở tiếp xúc đầu mút; viết rõ định nghĩa giao trước |

Nếu nhận `TLE`, kiểm tra xem có đang duyệt mọi khoảng `y` sau mỗi sự kiện hoặc sắp xếp lại toàn bộ tập hoạt động hay không. Những thao tác này có thể đưa lời giải trở về `O(n²)`.

Nếu nhận `RE`, kiểm tra kích thước cây theo **số khoảng cơ sở**, trường hợp tất cả hình suy biến và chỉ số cập nhật cuối phải là `b-1`.

## 10. Tự tạo kiểm thử thay vì chỉ chạy ví dụ đề

Với bài diện tích hợp, nên có ít nhất các nhóm sau:

| Ca kiểm thử | Kết quả cần kiểm tra |
|---|---|
| `n = 0` | `0` |
| Một hình `(0,0)` và `(3,2)` | `6` |
| Hai bản sao của hình trên | Vẫn là `6` |
| Hình nhỏ nằm hoàn toàn trong hình lớn | Bằng diện tích hình lớn |
| Hai hình chỉ chạm cạnh hoặc chạm đỉnh | Bằng tổng hai diện tích |
| Nhiều hình bắt đầu và kết thúc cùng `x` | Không có dải giả tại cùng tọa độ |
| Hai đỉnh nhập ngược thứ tự, tọa độ âm | Giống kết quả sau chuẩn hóa |
| Tất cả hình có chiều rộng hoặc chiều cao bằng `0` | `0` |
| Một hình từ `(-10^12,-10^12)` đến `(10^12,10^12)` | `4 × 10^24` |

Để kiểm thử ngẫu nhiên ở miền nhỏ, có thể viết lời giải đối chiếu riêng: sinh các tọa độ nguyên trong `[-5,5]`, duyệt từng ô đơn vị `[x,x+1) × [y,y+1)` trong miền đó, đánh dấu ô nếu được ít nhất một hình phủ và đếm số ô. Vì mọi biên đều nguyên, số ô được phủ đúng bằng diện tích. Cách này chậm trên tọa độ lớn nhưng đủ đơn giản để đối chiếu hàng nghìn trường hợp nhỏ.

Với bài đếm giao ngang-dọc, lời giải đối chiếu là duyệt mọi cặp ngang-dọc và kiểm tra hai bất đẳng thức chứa tọa độ. Đặc biệt kiểm thử nhiều đoạn trùng tung độ và nhiều giao cùng tọa độ để phát hiện nhầm giữa đếm cặp và đếm điểm phân biệt.

## 11. Giới hạn của kỹ thuật và cách chọn đúng bài

Sweep line không đồng nghĩa với việc đưa mọi đoạn thẳng vào một `set` là xong. Với các đoạn có hướng bất kỳ, thứ tự theo tung độ tại đường quét có thể thay đổi khi chúng cắt nhau. Bài toán còn cần xét giao điểm như sự kiện, thứ tự láng giềng và các trường hợp suy biến.

Đặc biệt, một bộ so sánh cho `std::set` phụ thuộc vào biến `currentX` có thể làm thứ tự của các phần tử đang nằm trong cây không còn khớp bộ so sánh khi `currentX` đổi. Không được áp dụng nguyên mẫu đoạn ngang-dọc cho trường hợp này mà thiếu một thuật toán và bất biến đầy đủ.

Hãy bắt đầu bằng ba câu hỏi:

1. Giữa hai sự kiện, trạng thái nào thực sự không đổi?
2. Truy vấn cần **đếm số đối tượng**, **độ dài hợp**, hay một đại lượng khác?
3. Cấu trúc dữ liệu có duy trì đúng đại lượng đó trong giới hạn thời gian và bộ nhớ không?

Fenwick của mô hình thứ nhất không thay được segment tree của mô hình thứ hai. Cũng không thể suy chu vi hợp hình chữ nhật chỉ từ tổng diện tích các dải; chu vi cần thêm thông tin về biên và thành phần phủ.

## 12. Bài tập tự kiểm tra

### Đề bài

1. Có `H1: (0,0) → (2,0)`, `H2: (2,0) → (4,0)` và một đoạn dọc `x=2`, `y` từ `-1` đến `1`. Đếm cặp giao khi có tính đầu mút. Nếu chỉ tính giao thuộc phần trong của cả hai đoạn thì đáp án đổi ra sao?
2. Tính diện tích hợp của ba hình có các khoảng tọa độ: `[0,2] × [0,2]`, `[2,4] × [0,2]`, `[1,3] × [1,3]`.
3. Với `Y = [-2,1,7,9]`, khoảng `[-2,7)` cập nhật các lá nào? Độ dài khi chỉ khoảng này được phủ là bao nhiêu?
4. Nếu một nút có `cover = 1` và một cây con vẫn đang giữ độ dài dương, có được xóa thông tin cây con để tiết kiệm xử lý không? Giải thích bằng một trường hợp thêm/xóa hình.

### Tự đối chiếu

1. Có tính đầu mút: `2` cặp tại cùng một tọa độ. Chỉ tính phần trong: `0`, vì giao nằm ở đầu mút của cả hai đoạn ngang.
2. Hai hình đầu ghép thành hình `[0,4] × [0,2]` diện tích `8`. Hình thứ ba có diện tích `4`, phần giao với vùng cũ là `2`, nên hợp có diện tích `10`.
3. Cập nhật lá `0..1`; độ dài là `7 - (-2) = 9`, không phải `2`.
4. Không. Một hình lớn có thể phủ trọn nút cha và một hình nhỏ chỉ phủ một phần bên trong. Khi xóa hình lớn, phần phủ của hình nhỏ vẫn phải hiện ra từ cây con.

## Ghi nhớ

Đường quét hiệu quả khi bạn tìm được số sự kiện hữu hạn và một trạng thái một chiều có thể cập nhật nhanh. Chất lượng lời giải nằm ở bất biến và cách xử lý biên: **đếm đúng đối tượng đang hoạt động, đo đúng độ dài thật và tích lũy đúng dải trước khi đổi trạng thái**.
