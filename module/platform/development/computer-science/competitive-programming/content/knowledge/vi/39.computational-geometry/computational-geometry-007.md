# Sử dụng rotating calipers cho các bài toán trên bao lồi

## 1. Mục tiêu và bài toán mở đầu

Cho một tập điểm trên mặt phẳng, hãy tìm hai điểm có khoảng cách lớn nhất. Nếu thử mọi cặp, ta cần `O(n²)` phép tính. Với `n = 200 000`, cách này không phù hợp với giới hạn thời gian thường gặp trong lập trình thi đấu.

Sau bài học, bạn có thể:

- Chuẩn hóa tập điểm thành bao lồi ngược chiều kim đồng hồ.
- Dùng **rotating calipers** để tìm đường kính bao lồi trong `O(h)`, với `h` là số đỉnh bao lồi.
- Hiểu vì sao các con trỏ chỉ tiến, không phải tìm lại từ đầu ở mỗi cạnh.
- Vận dụng cùng mô hình cho bề rộng nhỏ nhất và hình chữ nhật bao nhỏ nhất.
- Xử lý điểm trùng, thẳng hàng, trường hợp suy biến, hòa giá trị và tràn số.

**Rotating calipers**, thường gọi là kỹ thuật thước kẹp quay, không phải một đoạn mã duy nhất. Đây là cách khai thác tính lồi để duy trì các điểm tiếp xúc với những đường đỡ khi hướng của chúng quay dần.

## 2. Chuẩn bị: bao lồi, đường đỡ và tích có hướng

### 2.1. Quy ước đầu vào cho phần calipers

Trong phần chính, bao lồi được biểu diễn bởi:

```text
p[0], p[1], ..., p[h - 1]
```

và thỏa mãn:

1. Các đỉnh đi theo thứ tự **ngược chiều kim đồng hồ**, viết tắt là CCW.
2. Không có hai đỉnh trùng nhau.
3. Không giữ các điểm nằm giữa một cạnh thẳng.
4. Không lặp lại `p[0]` ở cuối mảng.
5. Chỉ số nối vòng: đỉnh sau `p[h - 1]` là `p[0]`.

Với ít nhất ba đỉnh, đây là một đa giác lồi không suy biến. Nếu toàn bộ điểm thẳng hàng, bao lồi chuẩn hóa chỉ còn hai đầu mút.

Việc bỏ các điểm thẳng hàng trung gian không làm thay đổi đường kính, bề rộng hoặc hình chữ nhật bao. Nó giúp một cạnh đối diện chỉ có tối đa hai đỉnh cùng đạt cực trị, thay vì một dãy dài các điểm thẳng hàng.

### 2.2. Đường đỡ

Một **đường đỡ** của đa giác lồi là đường thẳng đi qua ít nhất một điểm của đa giác và để toàn bộ đa giác trong cùng một nửa mặt phẳng đóng.

Hai đường đỡ song song có thể kẹp đa giác ở giữa. Khi quay chúng, điểm tiếp xúc thay đổi theo thứ tự trên biên bao lồi. Các cặp đỉnh có thể tiếp xúc với một cặp đường đỡ song song ở hai phía được gọi là **cặp đối cực**.

Trực giác của rotating calipers nằm ở đây: khi hướng quay liên tục, điểm tiếp xúc không nhảy tùy ý qua lại trên danh sách đỉnh.

### 2.3. Các phép toán cần dùng

Với cạnh có hướng từ `a` đến `b`, đặt:

```text
cross(a, b, c)
    = (b.x - a.x) * (c.y - a.y)
    - (b.y - a.y) * (c.x - a.x)
```

Giá trị này bằng hai lần diện tích có dấu của tam giác `abc`.

- Dương: `c` nằm bên trái đường thẳng có hướng `a → b`.
- Âm: `c` nằm bên phải.
- Bằng không: ba điểm thẳng hàng.

Do bao lồi là CCW, mọi đỉnh đều nằm bên trái hoặc trên từng cạnh có hướng của nó. Vì thế, với cạnh `p[i] → p[i+1]`, ta có:

```text
cross(p[i], p[i+1], p[j]) >= 0
```

Không cần lấy trị tuyệt đối trong thuật toán dưới đây.

Bình phương khoảng cách là:

```text
dist2(a, b) = (a.x - b.x)² + (a.y - b.y)²
```

Muốn tìm khoảng cách lớn nhất, chỉ cần so sánh `dist2`. Căn bậc hai chỉ cần thiết khi định dạng đầu ra yêu cầu khoảng cách thực.

## 3. Tại sao bắt đầu từ bao lồi?

Đường kính của tập điểm là:

```text
D = max distance(a, b)
```

trên mọi cặp điểm trong tập.

Luôn tồn tại một cặp đỉnh bao lồi đạt giá trị này. Có thể hiểu qua việc cố định một điểm `q`: nếu `x` là tổ hợp lồi của các đỉnh, thì khoảng cách từ `x` đến `q` không vượt quá khoảng cách lớn nhất từ một trong các đỉnh đó đến `q`. Lần lượt áp dụng cho hai đầu mút, ta thu được một cặp đỉnh bao lồi không kém hơn cặp ban đầu.

Do đó:

```text
Tập n điểm
    → dựng bao lồi: O(n log n)
    → tìm đường kính trên h đỉnh: O(h)
```

Chỉ dựng bao lồi rồi thử mọi cặp đỉnh vẫn là `O(h²)`. Trong trường hợp xấu, tất cả điểm đều nằm trên bao lồi, tức `h = n`. Rotating calipers mới là bước loại bỏ nút thắt này.

## 4. Đường kính: duy trì đỉnh xa đường thẳng chứa cạnh nhất

### 4.1. Một cạnh cố định

Xét cạnh `p[i] → p[ni]`, trong đó `ni = (i + 1) % h`.

Khoảng cách từ đỉnh `p[j]` đến đường thẳng chứa cạnh là:

```text
cross(p[i], p[ni], p[j]) / length(p[ni] - p[i])
```

Khi cạnh cố định, mẫu số không đổi. Vì thế đỉnh xa đường thẳng nhất chính là đỉnh làm tích có hướng lớn nhất.

Đặt:

```text
A(i, j) = cross(p[i], p[ni], p[j])
```

Ta tăng `j` khi:

```text
A(i, next(j)) > A(i, j)
```

Trên một đa giác lồi, các giá trị khoảng cách tới đường thẳng của một cạnh tăng đến vùng cực đại rồi giảm khi đi quanh biên. Có thể có hai đỉnh kề nhau cùng cực đại nếu cạnh đối diện song song với cạnh đang xét.

### 4.2. Chuyển sang cạnh tiếp theo

Khi cạnh `i` chuyển sang cạnh `i + 1`, hướng của cạnh quay theo thứ tự của bao lồi. Đường đỡ song song ở phía đối diện cũng quay theo, và điểm tiếp xúc tương ứng chỉ tiến theo thứ tự đỉnh.

Vì thế:

- Không đặt lại `j = 0` cho mỗi cạnh.
- Giữ nguyên `j` từ bước trước rồi tiếp tục tăng nếu cần.
- Nếu trải chỉ số nối vòng thành một dãy tuyến tính, con trỏ tiếp xúc đi theo một chiều và tổng số lần tăng là `O(h)`.

Đây là lập luận độ phức tạp quan trọng nhất. Nhìn thấy hai vòng lặp lồng nhau chưa đủ để kết luận `O(h²)`; phải đếm **tổng số lần con trỏ tiến trong toàn bộ thuật toán**.

### 4.3. Vì sao tìm cực đại diện tích lại giúp tìm đường kính?

Một cặp điểm đạt đường kính có thể được kẹp bởi hai đường đỡ song song vuông góc với đoạn nối chúng. Nếu còn điểm nằm vượt quá một trong hai đường này, khoảng cách từ điểm đó đến đầu mút phía bên kia sẽ lớn hơn đường kính, gây mâu thuẫn.

Vì vậy, cặp đạt đường kính là một cặp đối cực. Khi quay các đường đỡ qua các hướng của cạnh bao lồi, phép quét sẽ gặp những cặp ứng viên cần thiết, kể cả ở các sự kiện đổi điểm tiếp xúc.

Với mỗi cạnh `(i, ni)` và đỉnh xa đường thẳng nhất `j`, ta xét:

```text
dist2(p[i],  p[j])
dist2(p[ni], p[j])
```

Nếu `next(j)` cũng có cùng diện tích cực đại, xét thêm:

```text
dist2(p[i],  p[next(j)])
dist2(p[ni], p[next(j)])
```

Lưu ý: đỉnh xa **đường thẳng chứa cạnh** không nhất thiết là đỉnh xa **đỉnh i** nhất. Không được diễn giải thuật toán thành “mỗi đỉnh tìm một đỉnh xa nó nhất bằng tích có hướng”. Tính đúng đến từ phép quét các cặp đối cực trên toàn bao lồi.

### 4.4. Xử lý hòa diện tích

Trong đa giác hình chữ nhật, hai đỉnh của cạnh đối diện đều xa cạnh hiện tại như nhau. Chỉ số cực đại không nhất thiết duy nhất.

Cách xử lý rõ ràng:

1. Dịch con trỏ bằng điều kiện **lớn hơn nghiêm ngặt**.
2. Khi dừng, xét `j`.
3. Nếu đỉnh kế tiếp có cùng giá trị, xét cả đỉnh kế tiếp.

Không đổi điều kiện thành `>=` một cách máy móc. Với dữ liệu suy biến hoặc bao lồi chưa chuẩn hóa, cách này có thể chạy vòng hoặc phá vỡ cách đếm số lần dịch con trỏ.

## 5. Lời giải hoàn chỉnh C++17: cặp điểm xa nhất

### 5.1. Đề bài mẫu

Cho `n` điểm có tọa độ nguyên:

- `1 ≤ n ≤ 200 000`.
- `|x|, |y| ≤ 10^12`.
- Có thể có điểm trùng và các điểm thẳng hàng.

In ra **bình phương khoảng cách lớn nhất** giữa hai điểm. Nếu chỉ có một vị trí phân biệt, in `0`.

Ví dụ:

```text
Input
7
0 0
4 0
4 3
0 3
2 1
1 2
4 0

Output
25
```

Bao lồi là hình chữ nhật có cạnh dài `4` và `3`; bình phương đường chéo là `4² + 3² = 25`.

### 5.2. Chọn kiểu số trước khi cài đặt

Với biên tọa độ trên, hiệu hai tọa độ có độ lớn không quá `2·10^12`, và bình phương khoảng cách có thể lên đến `8·10^24`. Kiểu `long long` không đủ cho các tích và kết quả này.

Chương trình dùng:

- `long long` để lưu từng tọa độ.
- `__int128` cho tích có hướng, bình phương khoảng cách và đáp án.
- Ép kiểu **trước khi thực hiện phép trừ hoặc phép nhân**, không phải sau khi biểu thức đã tràn.

`__int128` là phần mở rộng thường có trên hệ thống chấm dùng GCC/Clang, không phải kiểu bắt buộc của chuẩn C++17. Cần kiểm tra trình biên dịch của bài thi.

### 5.3. Mã nguồn

```cpp
#include <bits/stdc++.h>
using namespace std;

using i128 = __int128_t;

struct Point {
    long long x, y;

    bool operator<(const Point& other) const {
        if (x != other.x) return x < other.x;
        return y < other.y;
    }

    bool operator==(const Point& other) const {
        return x == other.x && y == other.y;
    }
};

i128 cross(const Point& a, const Point& b, const Point& c) {
    i128 ux = (i128)b.x - a.x;
    i128 uy = (i128)b.y - a.y;
    i128 vx = (i128)c.x - a.x;
    i128 vy = (i128)c.y - a.y;
    return ux * vy - uy * vx;
}

i128 dist2(const Point& a, const Point& b) {
    i128 dx = (i128)a.x - b.x;
    i128 dy = (i128)a.y - b.y;
    return dx * dx + dy * dy;
}

// Tra ve bao loi CCW, khong lap dinh dau,
// khong giu diem thang hang nam giua mot canh.
vector<Point> convexHull(vector<Point> a) {
    sort(a.begin(), a.end());
    a.erase(unique(a.begin(), a.end()), a.end());

    if (a.size() <= 1) return a;

    vector<Point> lower, upper;

    for (const Point& p : a) {
        while (lower.size() >= 2 &&
               cross(lower[lower.size() - 2], lower.back(), p) <= 0) {
            lower.pop_back();
        }
        lower.push_back(p);
    }

    for (int k = (int)a.size() - 1; k >= 0; --k) {
        const Point& p = a[k];
        while (upper.size() >= 2 &&
               cross(upper[upper.size() - 2], upper.back(), p) <= 0) {
            upper.pop_back();
        }
        upper.push_back(p);
    }

    // Hai dau mut xuat hien trong ca hai nua.
    lower.pop_back();
    upper.pop_back();

    lower.insert(lower.end(), upper.begin(), upper.end());
    return lower;
}

i128 diameterSquared(const vector<Point>& p) {
    int h = (int)p.size();

    if (h <= 1) return 0;
    if (h == 2) return dist2(p[0], p[1]);

    int j = 1;
    i128 answer = 0;

    auto relax = [&](int u, int v) {
        answer = max(answer, dist2(p[u], p[v]));
    };

    for (int i = 0; i < h; ++i) {
        int ni = (i + 1) % h;

        while (true) {
            int nj = (j + 1) % h;
            i128 current = cross(p[i], p[ni], p[j]);
            i128 nextArea = cross(p[i], p[ni], p[nj]);

            if (nextArea > current) {
                j = nj;
            } else {
                break;
            }
        }

        relax(i, j);
        relax(ni, j);

        int nj = (j + 1) % h;
        if (cross(p[i], p[ni], p[nj]) ==
            cross(p[i], p[ni], p[j])) {
            relax(i, nj);
            relax(ni, nj);
        }
    }

    return answer;
}

// Dau vao cua ham nay la so khong am.
string toDecimal(i128 value) {
    if (value == 0) return "0";

    string result;
    while (value > 0) {
        result.push_back(char('0' + int(value % 10)));
        value /= 10;
    }
    reverse(result.begin(), result.end());
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<Point> points(n);
    for (Point& p : points) cin >> p.x >> p.y;

    vector<Point> hull = convexHull(points);
    cout << toDecimal(diameterSquared(hull)) << '\n';
    return 0;
}
```

### 5.4. Các trường hợp suy biến đã được xử lý ở đâu?

- **Điểm trùng:** `sort` và `unique` loại trước khi dựng bao lồi.
- **Một vị trí phân biệt:** trả về đường kính bằng `0`.
- **Hai vị trí phân biệt:** tính trực tiếp khoảng cách giữa chúng.
- **Tất cả thẳng hàng:** điều kiện `cross <= 0` loại các điểm trung gian, chỉ giữ hai đầu mút.
- **Cạnh song song:** nhánh kiểm tra hòa diện tích xét cả hai đỉnh tiếp xúc đối diện.

Bộ phận calipers chỉ nhận đa giác có ít nhất ba đỉnh sau khi loại suy biến. Đây là lý do vòng lặp tăng diện tích nghiêm ngặt có thể dừng an toàn mà không cần thêm một vòng quét đủ `h` đỉnh cho từng cạnh.

### 5.5. Độ phức tạp

| Công đoạn | Thời gian |
|---|---:|
| Sắp xếp và loại điểm trùng | `O(n log n)` |
| Dựng hai nửa bao lồi | `O(n)` |
| Rotating calipers | `O(h)` |
| Tổng | `O(n log n)` |

Bộ nhớ tổng là `O(n)`. Riêng phép quét đường kính dùng `O(1)` bộ nhớ phụ ngoài mảng bao lồi.

Nếu đề đã cho các đỉnh một đa giác lồi đúng thứ tự và đã chuẩn hóa, có thể bỏ bước sắp xếp, dựng bao lồi. Khi đó phần giải chính là `O(h)`.

## 6. Mô phỏng trên hình chữ nhật

Đánh số các đỉnh CCW:

```text
p3 = (0,3) ---------------- p2 = (4,3)
    |                          |
    |                          |
p0 = (0,0) ---------------- p1 = (4,0)
```

Với cạnh dưới `p0 → p1`:

- Diện tích kép tại `p0`, `p1` là `0`.
- Diện tích kép tại `p2`, `p3` đều là `12`.
- Con trỏ dừng ở `p2`, rồi nhánh hòa xét thêm `p3`.
- Các cặp `(p0, p2)` và `(p1, p3)` đều cho `dist2 = 25`.

Khi đổi cạnh, các cực đại lần lượt là:

| Cạnh đang xét | Đỉnh có thể tiếp xúc đường đỡ đối diện | Khoảng cách giữa hai đường đỡ |
|---|---|---:|
| `p0 → p1` | `p2, p3` | `3` |
| `p1 → p2` | `p3, p0` | `4` |
| `p2 → p3` | `p0, p1` | `3` |
| `p3 → p0` | `p1, p2` | `4` |

Chỉ số `j` nối vòng theo thứ tự bao lồi. Nó không tìm kiếm lại toàn bộ đa giác ở mỗi dòng.

## 7. Ứng dụng thứ hai: bề rộng nhỏ nhất của bao lồi

### 7.1. Bề rộng không phải đường kính

**Bề rộng nhỏ nhất** là khoảng cách nhỏ nhất giữa hai đường thẳng song song có thể kẹp toàn bộ đa giác.

- Đường kính hỏi hai điểm nào cách xa nhau nhất.
- Bề rộng hỏi kẹp đa giác bằng hai đường song song hẹp nhất được bao nhiêu.

Với hình chữ nhật `4 × 3`, đường kính là `5`, còn bề rộng nhỏ nhất là `3`.

### 7.2. Tại sao chỉ cần thử hướng của các cạnh?

Luôn có một dải hẹp nhất mà một đường biên của nó chứa một cạnh bao lồi.

Một cách nhìn: trong một khoảng hướng mà hai điểm tiếp xúc không đổi, bề rộng là hình chiếu của đoạn nối hai điểm đó lên pháp tuyến đơn vị đang quay. Trên khoảng này, bề rộng dương có đạo hàm bậc hai bằng đối của chính nó, nên không có cực tiểu nằm trong khoảng. Cực tiểu xuất hiện ở biên của khoảng, lúc đường đỡ tiếp xúc một cạnh.

Vì vậy, với mỗi cạnh `e_i = p[ni] - p[i]`, chỉ cần tìm đỉnh xa đường thẳng chứa cạnh nhất:

```text
A_i = max_j cross(p[i], p[ni], p[j])
L_i² = dist2(p[i], p[ni])
width_i = A_i / sqrt(L_i²)

minimum_width = min_i width_i
```

Đây chính là con trỏ `j` đã dùng trong bài đường kính.

### 7.3. Khung cài đặt dùng lại các kiểu và hàm ở trên

```cpp
long double minimumWidth(const vector<Point>& p) {
    int h = (int)p.size();
    if (h <= 2) return 0.0L;

    int j = 1;
    long double answer = numeric_limits<long double>::infinity();

    for (int i = 0; i < h; ++i) {
        int ni = (i + 1) % h;

        while (cross(p[i], p[ni], p[(j + 1) % h]) >
               cross(p[i], p[ni], p[j])) {
            j = (j + 1) % h;
        }

        long double area2 =
            (long double)cross(p[i], p[ni], p[j]);
        long double length2 =
            (long double)dist2(p[i], p[ni]);

        answer = min(answer, area2 / sqrtl(length2));
    }

    return answer;
}
```

Ở đây không cần xét riêng hai đỉnh hòa vì chúng tạo ra cùng một bề rộng. Quyết định dịch con trỏ vẫn dùng số nguyên chính xác; chỉ phép chia và căn cuối cùng dùng số thực.

Nếu đề yêu cầu so sánh bề rộng hoàn toàn chính xác, có thể xét các tỷ số `A_i² / L_i²`. Tuy nhiên, nhân chéo các tỷ số tạo ra biểu thức bậc cao theo tọa độ và có thể vượt cả `__int128`. Phải phân tích biên số lại hoặc dùng số nguyên đa chính xác, không được mặc định rằng kiểu đủ cho `cross` cũng đủ cho mọi phép biến đổi.

## 8. Ứng dụng thứ ba: hình chữ nhật bao có diện tích nhỏ nhất

Hình chữ nhật cần tìm được phép quay, không nhất thiết song song với hai trục tọa độ.

Một tính chất hình học cho biết: với đa giác lồi không suy biến, tồn tại hình chữ nhật bao có diện tích nhỏ nhất mà một cạnh của hình chữ nhật nằm trên đường đỡ chứa một cạnh bao lồi. Vì thế chỉ cần xét các hướng cạnh bao lồi.

### 8.1. Biểu diễn bằng hình chiếu, không cần góc quay

Với cạnh đang xét, đặt:

```text
o = p[i]
e = p[ni] - o
v = (-e.y, e.x)
L² = dot(e, e)

t(k) = dot(e, p[k] - o)
s(k) = dot(v, p[k] - o)
     = cross(p[i], p[ni], p[k])
```

Ở hướng này:

- `min s(k) = 0` vì cạnh đang xét là một đường đỡ.
- `max s(k)` là cực đại diện tích kép, duy trì bằng con trỏ `j`.
- `min t(k)` và `max t(k)` cho hai đường đỡ còn lại.

Kích thước của hình chữ nhật là:

```text
length = (t_max - t_min) / sqrt(L²)
height = s_max / sqrt(L²)

area = (t_max - t_min) * s_max / L²
```

Không cần tính `atan2`, góc tuyệt đối hoặc xoay tất cả điểm theo từng cạnh.

### 8.2. Duy trì ba điểm tiếp xúc

Ngoài `j` cho `s_max`, giữ:

- `k`: chỉ số làm `t(k)` nhỏ nhất.
- `l`: chỉ số làm `t(l)` lớn nhất.

Khởi tạo các cực trị của cạnh đầu bằng **một lần quét toàn bộ bao lồi**. Với những cạnh tiếp theo, tăng các con trỏ theo thứ tự CCW khi đỉnh kế tiếp cho giá trị tốt hơn:

```text
j tăng khi s(next(j)) > s(j)
k tăng khi t(next(k)) < t(k)
l tăng khi t(next(l)) > t(l)
```

Tất cả các đường đỡ quay cùng chiều. Mỗi điểm tiếp xúc đi theo biên một số vòng bị chặn bởi hằng số, nên tổng thời gian vẫn là `O(h)`.

Có thể giữ một trong hai đỉnh nếu cực trị hòa; ở hướng hiện tại, hình chiếu và kích thước hình chữ nhật không đổi. Đừng khởi tạo con trỏ tùy ý ở mỗi cạnh rồi coi việc leo đến một cực trị cục bộ là đã đủ. Lập luận đúng dựa trên khởi tạo cực trị hợp lệ và tiếp tục từ hướng trước.

Khi tính diện tích số thực, hãy chuyển các giá trị sang `long double` **trước khi nhân** để tránh tràn kiểu nguyên ở biểu thức trung gian. Nếu đề yêu cầu kết quả chính xác, cần chọn cách biểu diễn và so sánh phân số theo đúng biên số.

Với tập điểm thẳng hàng hoặc chỉ có một điểm, diện tích bao nhỏ nhất bằng `0` nếu cho phép hình chữ nhật suy biến.

### 8.3. Ví dụ phân biệt với hộp bao song song trục

Xét bốn đỉnh CCW:

```text
(0,0), (2,2), (1,3), (-1,1)
```

Chúng tạo thành một hình chữ nhật quay:

- Hai cạnh kề có độ dài `sqrt(8)` và `sqrt(2)`.
- Diện tích nhỏ nhất là `sqrt(8) * sqrt(2) = 4`.
- Hộp bao song song trục có diện tích `3 * 3 = 9`.

Chỉ lấy `minX, maxX, minY, maxY` không giải được bài toán hình chữ nhật bao được phép quay.

## 9. Những lỗi thường gây WA hoặc TLE

| Lỗi | Hệ quả và cách sửa |
|---|---|
| Đưa các điểm chưa sắp theo biên vào calipers | Không có tính đơn điệu của điểm tiếp xúc. Hãy dựng bao lồi trước. |
| Bao lồi theo chiều kim đồng hồ nhưng vẫn tối đa hóa tích có hướng như trên | Giá trị có dấu không còn đúng quy ước. Chuẩn hóa sang CCW. |
| Lặp lại đỉnh đầu ở cuối mảng | Có cạnh độ dài bằng không, đặc biệt nguy hiểm khi chia để tính bề rộng. |
| Giữ nhiều điểm trùng hoặc thẳng hàng trên một cạnh | Tạo dãy hòa dài; nhánh xét một đỉnh kế tiếp không còn khớp giả thiết. |
| Đặt lại `j` ở mỗi cạnh | Có thể biến phần quét thành `O(h²)` và bị TLE khi mọi điểm đều trên bao. |
| Chỉ cập nhật khoảng cách từ một đầu cạnh | Không đúng với tập ứng viên đã trình bày. Xét cả hai đầu cạnh. |
| Bỏ qua hòa diện tích | Có thể bỏ sót các cặp tiếp xúc ở sự kiện cạnh song song. |
| Dùng `double` cho tích có hướng của tọa độ nguyên lớn | Có thể quyết định sai chiều rẽ hoặc sai việc dịch con trỏ. Dùng số nguyên đủ rộng. |
| Ép kiểu sau phép nhân | Giá trị có thể đã tràn trước khi được đưa vào kiểu rộng. |
| Dùng cùng một công thức đáp án cho đường kính và bề rộng | Một bài tối đa hóa khoảng cách giữa điểm, bài kia tối thiểu hóa độ dày của dải. |

Với tọa độ thực, việc kiểm tra dấu và hòa cần một chính sách sai số phù hợp với độ lớn dữ liệu và yêu cầu đề. Không có một hằng số `EPS` duy nhất bảo đảm đúng cho mọi biên tọa độ. Đừng đưa `EPS` vào phiên bản số nguyên vốn có thể tính chính xác.

## 10. Tự tạo kiểm thử và đọc kết quả chấm

### 10.1. Bộ ca nhỏ có đáp án biết trước

| Dữ liệu | Bình phương đường kính | Điều cần kiểm tra |
|---|---:|---|
| Một điểm `(7,-2)` | `0` | Trường hợp một đỉnh |
| Nhiều bản sao của `(7,-2)` | `0` | Loại điểm trùng |
| Hai điểm `(-1,2), (2,6)` | `25` | Trường hợp hai đỉnh |
| `(0,0), (2,0), (5,0)` | `25` | Bỏ điểm thẳng hàng trung gian |
| Bốn đỉnh hình vuông đơn vị | `2` | Hòa diện tích |
| Bốn đỉnh hình chữ nhật `4 × 3` cùng nhiều điểm trong nó | `25` | Điểm trong không ảnh hưởng |
| `(-10^12,-10^12), (10^12,10^12)` | `8·10^24` | Kiểu số và hàm in số lớn |

Hoán vị thứ tự đầu vào của cùng một tập điểm phải cho cùng đáp án.

### 10.2. Đối chiếu với lời giải chậm

Để kiểm tra phiên bản tìm đường kính:

1. Sinh các tập nhỏ, chẳng hạn `1 ≤ n ≤ 80`, tọa độ nguyên trong `[-10,10]`.
2. Tính đáp án chuẩn bằng cách duyệt mọi cặp **trên tập điểm gốc** trong `O(n²)`.
3. Tính đáp án bằng dựng bao lồi và rotating calipers.
4. So sánh chính xác hai bình phương khoảng cách.
5. Nếu khác, lưu nguyên tập điểm gây lỗi để truy vết.

Miền tọa độ nhỏ cố ý tạo nhiều điểm trùng, thẳng hàng và các cạnh song song. Đây là những ca mà một bộ sinh số lớn ngẫu nhiên có thể ít chạm tới.

Ngoài đáp án, có thể kiểm tra các điều kiện sau khi dựng bao:

- Không có hai đỉnh liên tiếp trùng nhau.
- Nếu có ít nhất ba đỉnh, mọi bộ ba đỉnh liên tiếp đều có `cross > 0`.
- Các điểm gốc đều nằm trong hoặc trên bao lồi.
- Khi vòng lặp của một cạnh dừng, diện tích tại đỉnh kế tiếp không lớn hơn diện tích hiện tại.

Đối với bề rộng, một lời giải đối chiếu đơn giản là duyệt mọi cạnh bao lồi và quét lại mọi đỉnh để tìm khoảng cách lớn nhất đến đường thẳng chứa cạnh, tổng `O(h²)`. Với hình chữ nhật bao, cũng có thể quét toàn bộ đỉnh để lấy các cực trị hình chiếu cho từng cạnh. Các bản chậm này phù hợp để kiểm thử dữ liệu nhỏ, không phải để nộp khi `h` lớn.

### 10.3. Khi hệ thống chấm báo lỗi

- **WA ở ca nhỏ:** ưu tiên kiểm tra suy biến, chiều bao lồi, nhánh hòa và các cặp được cập nhật.
- **WA chỉ ở tọa độ lớn:** xem lại biên số, vị trí ép kiểu và cách in `__int128`.
- **TLE:** kiểm tra con trỏ có bị đặt lại hoặc đang duyệt mọi cặp trên bao lồi hay không.
- **Lỗi chia cho không hoặc số không hợp lệ khi tính bề rộng:** kiểm tra điểm trùng, cạnh độ dài bằng không và trường hợp `h ≤ 2`.
- **Sai số đầu ra số thực:** đọc kỹ đề yêu cầu sai số tuyệt đối hay tương đối; giữ quyết định hình học chính xác nếu tọa độ nguyên, chỉ chuyển sang số thực ở công thức cuối.

## 11. Bài tập tự luyện

### Đề tự giải

1. Với các điểm `(0,0), (4,0), (4,3), (0,3), (2,1)`, tìm bình phương đường kính, bề rộng nhỏ nhất và diện tích hình chữ nhật bao nhỏ nhất.
2. Với các điểm `(0,0), (2,2), (1,3), (-1,1)`, tính ba đại lượng trên. Giải thích tại sao hộp bao song song trục không tối ưu về diện tích.
3. Sửa hàm tìm đường kính để trả về một cặp điểm đạt đáp án. Nếu cần chỉ số đầu vào, bạn phải lưu thêm thông tin nào trước khi loại điểm trùng?
4. Viết bộ đối chiếu giữa `O(n²)` và `O(n log n)`. Chủ động thêm các bộ điểm thẳng hàng, nhiều điểm trùng và hình chữ nhật quay.
5. Phác thảo hàm `minimumBoundingRectangleArea` duy trì ba cực trị hình chiếu. Chỉ ra phần nào được tính bằng số nguyên và phần nào dùng số thực.

### Tự đối chiếu

- Bài 1: bình phương đường kính `25`, bề rộng `3`, diện tích `12`.
- Bài 2: bình phương đường kính `10`, bề rộng `sqrt(2)`, diện tích `4`; hộp bao song song trục có diện tích `9`.
- Bài 3: ghi lại hai đầu mút mỗi lần `relax` cải thiện đáp án. Nếu cần chỉ số gốc, giữ một chỉ số đại diện cho mỗi tọa độ phân biệt; nếu đề có quy tắc chọn cặp khi hòa, phải áp dụng quy tắc đó riêng.
- Bài 5: dấu của `cross`, so sánh hình chiếu và việc dịch con trỏ có thể dùng số nguyên đủ rộng. Phép tính diện tích cuối dùng số thực hoặc phân số chính xác tùy yêu cầu.

## 12. Checklist trước khi nộp bài

- [ ] Đã đọc rõ yêu cầu: đường kính, bề rộng hay hình chữ nhật bao?
- [ ] Đã đánh giá `n`, biên tọa độ, giới hạn thời gian và bộ nhớ?
- [ ] Bao lồi CCW, không trùng đỉnh, không lặp đỉnh đầu, không giữ điểm thẳng hàng trung gian?
- [ ] Đã xử lý riêng `h = 1` và `h = 2`?
- [ ] Con trỏ không bị đặt lại ở mỗi cạnh?
- [ ] Các trường hợp hòa được xử lý đúng với mục tiêu cần tính?
- [ ] Mọi phép trừ, nhân và so sánh đều dùng kiểu số đủ rộng?
- [ ] Đã đối chiếu với lời giải vét cạn trên các tập nhỏ?
- [ ] Định dạng đầu ra đúng, đặc biệt là bình phương khoảng cách hay khoảng cách thực?

Điểm cốt lõi cần nhớ: **bao lồi biến bài toán thành các cực trị trên biên có thứ tự; rotating calipers tận dụng thứ tự ấy để mỗi điểm tiếp xúc chỉ tiến, thay vì quét lại toàn bộ bao lồi cho từng hướng.**

