# Tính diện tích và xác định vị trí điểm với đa giác

## 1. Bài toán và mục tiêu

Trong lập trình thi đấu, hai câu hỏi thường xuất hiện cùng một dữ liệu đa giác:

- Miền đa giác có diện tích bao nhiêu?
- Với điểm truy vấn `P`, điểm nằm **trong**, **ngoài** hay **trên biên** đa giác?

Ví dụ, đề có thể mô tả ranh giới một vùng trên mặt phẳng rồi yêu cầu tính diện tích và phân loại các vị trí. Khó khăn không chỉ nằm ở công thức: các đỉnh có thể được liệt kê theo chiều bất kỳ, đa giác có thể lõm, điểm có thể trùng đỉnh và phép nhân tọa độ có thể tràn số.

Sau bài này, bạn có thể:

1. Tính diện tích đa giác đơn bằng công thức dây giày.
2. Phân biệt diện tích có hướng với diện tích hình học.
3. Phân loại điểm bằng quy tắc chẵn lẻ, không dùng phép chia số thực khi tọa độ nguyên.
4. Chọn kiểu số và đánh giá thời gian từ ràng buộc của đề.
5. Tạo các ca kiểm thử đánh vào lỗi biên trước khi nộp hệ thống chấm.

## 2. Làm rõ mô hình trước khi chọn thuật toán

Bài học xét một **đa giác đơn**, không có lỗ:

- Có ít nhất ba đỉnh phân biệt và diện tích khác 0.
- Các cạnh chỉ gặp nhau tại đầu mút chung của hai cạnh kề nhau.
- Các đỉnh được cho theo thứ tự đi quanh biên, theo chiều kim đồng hồ hoặc ngược chiều kim đồng hồ.
- Đỉnh đầu không được lặp lại ở cuối danh sách đầu vào.

Ký hiệu các đỉnh là `V[0], V[1], ..., V[n-1]`. Cạnh cuối nối `V[n-1]` về `V[0]`; có thể biểu diễn mọi cạnh bằng:

```text
a = V[i]
b = V[(i + 1) mod n]
```

Đa giác đơn **có thể lõm**. Hai thuật toán chính của bài không yêu cầu tính lồi.

> Nếu đề chỉ cho một tập điểm không có thứ tự quanh biên, không được áp dụng công thức diện tích trực tiếp và cũng không được tự sắp xếp theo tọa độ để “tạo đa giác”. Tập điểm chưa xác định duy nhất đường biên cần tính.

Với đường gấp khúc tự cắt, công thức có hướng vẫn cho một giá trị đại số, nhưng giá trị tuyệt đối của nó không nhất thiết là diện tích miền mà đề muốn. Với đa giác có lỗ hoặc nhiều vòng biên, cần đọc riêng quy ước của đề. Không ngầm coi chúng là trường hợp đa giác đơn của bài này.

## 3. Công cụ cơ bản: tích có hướng

### 3.1. Tích có hướng của hai vectơ

Với hai vectơ `u = (ux, uy)` và `v = (vx, vy)`, đặt:

```text
cross(u, v) = ux * vy - uy * vx
```

Kết quả là một số:

- Dương nếu quay từ `u` sang `v` theo góc nhỏ có hướng ngược chiều kim đồng hồ.
- Âm nếu quay theo chiều kim đồng hồ.
- Bằng 0 nếu hai vectơ cùng phương.

Trị tuyệt đối của kết quả là diện tích hình bình hành do hai vectơ tạo nên.

### 3.2. Hướng của bộ ba điểm

Để xét điểm `P` so với đường thẳng có hướng `A → B`, dùng:

```text
orient(A, B, P)
    = cross(B - A, P - A)
    = (Bx - Ax) * (Py - Ay) - (By - Ay) * (Px - Ax)
```

- `orient > 0`: `P` nằm bên trái hướng `A → B`.
- `orient < 0`: `P` nằm bên phải.
- `orient = 0`: ba điểm thẳng hàng.

Chỉ “thẳng hàng” chưa đủ để kết luận điểm nằm trên **đoạn** `AB`: nó còn có thể nằm trên phần kéo dài của đoạn.

## 4. Tính diện tích bằng công thức dây giày

### 4.1. Công thức

Với `V[i] = (xi, yi)`, quy ước `V[n] = V[0]`, đặt:

```text
S2 = Σ (xi * y(i+1) - yi * x(i+1)), với i từ 0 đến n-1
```

Khi đó:

```text
Diện tích có hướng = S2 / 2
Diện tích hình học = |S2| / 2
```

Tên `S2` nhắc rằng ta đang lưu **hai lần diện tích có hướng**, chưa chia cho 2.

Trong hệ tọa độ thông thường, trục `y` tăng lên trên:

- Thứ tự đỉnh ngược chiều kim đồng hồ cho `S2 > 0`.
- Thứ tự đỉnh theo chiều kim đồng hồ cho `S2 < 0`.

Nếu mục tiêu chỉ là diện tích, lấy trị tuyệt đối **sau khi cộng xong**. Không cần đảo lại thứ tự đỉnh.

### 4.2. Vì sao công thức đúng cả với đa giác lõm?

Mỗi số hạng `cross(V[i], V[i+1]) / 2` là diện tích có hướng của tam giác gồm gốc tọa độ và cạnh `V[i]V[i+1]`.

Khi cộng các tam giác có hướng dọc theo đường biên, những phần nằm ngoài miền cần tính được bù trừ bởi dấu. Phần bên trong đa giác còn lại đúng một lần, với dấu phụ thuộc chiều đi quanh biên. Gốc tọa độ không cần nằm trong đa giác.

Một cách nhìn tương đương là chia đa giác đơn thành các tam giác bên trong rồi cộng công thức cho từng tam giác. Các cạnh bên trong xuất hiện hai lần, ngược hướng nhau, nên triệt tiêu; chỉ các cạnh trên biên còn lại.

Điểm quan trọng là sự **bù trừ có dấu**. Nếu lấy trị tuyệt đối ở từng cạnh, bạn làm mất sự bù trừ này.

Ví dụ hình vuông `(1,1), (3,1), (3,3), (1,3)` có các số hạng:

```text
-2, 6, 6, -2
```

Cách đúng là `|-2 + 6 + 6 - 2| / 2 = 4`. Cộng trị tuyệt đối từng số hạng lại cho kết quả sai là `8`.

### 4.3. Ví dụ với đa giác lõm

Xét thứ tự đỉnh:

```text
A = (0,0)
B = (6,0)
C = (6,4)
D = (3,2)
E = (0,4)
```

Đỉnh `D` tạo một phần lõm ở phía trên.

| Cạnh | Tích có hướng của hai đầu mút |
|---|---:|
| A → B | 0 |
| B → C | 24 |
| C → D | 0 |
| D → E | 12 |
| E → A | 0 |
| Tổng S2 | 36 |

Vậy diện tích là `36 / 2 = 18`.

Có thể kiểm tra độc lập: hình chữ nhật rộng 6, cao 4 có diện tích 24; phần tam giác bị khoét ở phía trên có đáy 6, chiều cao 2, diện tích 6. Phần còn lại là `24 - 6 = 18`.

### 4.4. Giữ kết quả chính xác với tọa độ nguyên

Nếu mọi tọa độ nguyên thì `S2` nguyên. Diện tích chỉ có thể có phần thập phân là `.0` hoặc `.5`.

Không cần chuyển sang `double`:

```text
T = |S2|
phần nguyên = T / 2
phần thập phân = ".0" nếu T chẵn, ".5" nếu T lẻ
```

Chẳng hạn tam giác `(0,0), (1,0), (0,1)` có `S2 = 1`, diện tích `0.5`. Nếu chia nguyên ngay từ đầu, kết quả này sẽ bị mất.

## 5. Kiểm tra điểm nằm trên biên

Trước khi đếm giao điểm, xét điểm `P` có nằm trên một cạnh `AB` không.

Điều kiện cần và đủ là:

```text
orient(A, B, P) = 0

và min(Ax, Bx) ≤ Px ≤ max(Ax, Bx)
và min(Ay, By) ≤ Py ≤ max(Ay, By)
```

Hai kiểm tra khoảng đóng bao gồm cả hai đầu mút, nên điểm trùng đỉnh cũng được phân loại là `BORDER`.

Ví dụ với `A = (0,0)`, `B = (4,0)`:

| Điểm P | Thẳng hàng? | Trong hộp giới hạn? | Trên đoạn? |
|---|---|---|---|
| (2,0) | Có | Có | Có |
| (4,0) | Có | Có | Có |
| (7,0) | Có | Không | Không |
| (2,1) | Không | Không | Không |

Trả kết quả biên ngay khi tìm thấy một cạnh chứa điểm. Cách này tách hẳn câu hỏi “trên biên” khỏi câu hỏi chẵn lẻ, giúp quy tắc đếm phía sau rõ ràng hơn.

## 6. Điểm trong đa giác bằng quy tắc chẵn lẻ

### 6.1. Ý tưởng bắn tia

Giả sử `P` không nằm trên biên. Kẻ tia ngang bắt đầu tại `P`, hướng sang phải tới vô cực.

Mỗi lần tia thực sự đi qua đường biên, trạng thái đổi giữa trong và ngoài. Ở vị trí đủ xa về bên phải, ta ở ngoài đa giác. Vì vậy:

- Số lần cắt biên lẻ: `P` ở trong.
- Số lần cắt biên chẵn: `P` ở ngoài.

Không cần lưu tổng giao điểm. Một biến Boolean `inside` và thao tác đảo `inside = !inside` là đủ.

Nhưng không thể chỉ tính giao với mọi đoạn rồi đếm ngây thơ: tia có thể đi đúng qua đỉnh, và cạnh ngang có thể nằm trên đường thẳng của tia.

### 6.2. Quy tắc nửa mở để xử lý đỉnh

Chỉ xét cạnh `AB` nếu:

```cpp
(a.y > p.y) != (b.y > p.y)
```

Điều này tương đương với việc `Py` nằm trong khoảng:

```text
[min(Ay, By), max(Ay, By))
```

Khoảng bao gồm đầu thấp, loại đầu cao. Dấu `>` phải được dùng nhất quán cho cả hai đầu mút.

Quy tắc này có ba tác dụng:

1. Cạnh ngang không thỏa điều kiện nên không tham gia đếm.
2. Tại đỉnh có một cạnh đi lên và một cạnh đi xuống theo mức cao của đỉnh, đường ngang xuyên qua biên chỉ được đếm một lần.
3. Tại một cực trị địa phương, hai cạnh cùng được đếm hoặc cùng không được đếm; tính chẵn lẻ không đổi, đúng với việc tia chỉ chạm rồi rời đi ở cùng một phía.

Do đã kiểm tra biên, nếu điểm nằm trên một cạnh ngang hoặc trùng đỉnh, thuật toán kết thúc trước bước đếm này.

### 6.3. Không cần tính tọa độ giao điểm bằng số thực

Với một cạnh thỏa điều kiện nửa mở, `By - Ay` chắc chắn khác 0. Hoành độ giao với đường thẳng `y = Py` là:

```text
x_intersection = Ax + (Bx - Ax) * (Py - Ay) / (By - Ay)
```

Ta chỉ cần biết `x_intersection > Px`, không cần giá trị cụ thể.

Đặt:

```text
c = orient(A, B, P)
dy = By - Ay
```

Từ biểu thức trên:

```text
c = dy * (x_intersection - Px)
```

Suy ra:

| Hướng cạnh theo trục y | Giao điểm ở bên phải P khi |
|---|---|
| `By > Ay` | `c > 0` |
| `By < Ay` | `c < 0` |

Đây là điều kiện chỉ dùng dấu của tích có hướng:

```cpp
bool crossesRight = (b.y > a.y) ? (c > 0) : (c < 0);
```

Nếu `crossesRight` đúng, đảo `inside`.

Không được luôn kiểm tra `c > 0` mà bỏ qua hướng cạnh: khi nhân bất đẳng thức với mẫu âm, chiều bất đẳng thức phải đổi.

### 6.4. Giả mã đầy đủ

```text
inside = false

với mỗi cạnh AB:
    nếu P nằm trên đoạn AB:
        trả BORDER

    nếu (Ay > Py) khác (By > Py):
        c = orient(A, B, P)

        nếu (By > Ay và c > 0) hoặc (By < Ay và c < 0):
            inside = không inside

trả INSIDE nếu inside đúng, ngược lại OUTSIDE
```

Trong nhánh xét giao, nếu `c = 0` thì điểm thẳng hàng và có tung độ thuộc khoảng của cạnh, nên nó đã được nhánh kiểm tra biên bắt được. Không cần thêm một quy tắc chẵn lẻ riêng cho trường hợp đó.

### 6.5. Minh họa hai truy vấn trên đa giác lõm

Vẫn dùng đa giác `A(0,0), B(6,0), C(6,4), D(3,2), E(0,4)`:

- Với `P = (3,1)`, tia sang phải chỉ cắt cạnh `BC` tại `x = 6`. Một lần cắt, nên điểm ở trong.
- Với `P = (3,3)`, tia sang phải cắt `DC` tại `x = 4.5` và `BC` tại `x = 6`. Hai lần cắt, nên điểm ở ngoài, trong phần lõm bị khoét.
- Với `P = (3,2)`, điểm trùng đỉnh `D`, kết quả phải là biên, không phải trong hoặc ngoài.

Các hoành độ giao ở đây chỉ để minh họa; chương trình không cần tính `4.5`.

## 7. Kiểu số: tránh sai trước cả khi áp dụng thuật toán

Giả sử:

```text
|x|, |y| ≤ M
```

Một số hạng của công thức dây giày có trị tuyệt đối không quá `2M²`. Vì thế, một chặn an toàn cho trị tuyệt đối tổng và các tổng trung gian là `2nM²`.

Với tích có hướng từ ba điểm, mỗi hiệu tọa độ có thể lớn tới `2M`; một chặn an toàn cho độ lớn biểu thức là `8M²`.

Chặn trên có thể không chặt, nhưng đủ để quyết định kiểu số:

- `int` 32 bit dễ tràn ngay ở phép nhân tọa độ vừa phải.
- `long long` không tự động an toàn chỉ vì từng tọa độ đọc vừa vào nó.
- Với tọa độ cỡ `10^9` và số đỉnh lớn, dùng `__int128` cho các phép tính hình học trong môi trường GNU C++ hỗ trợ kiểu này là một lựa chọn phù hợp.

Phải ép kiểu **trước** khi nhân hoặc trừ:

```cpp
// Đúng: phép nhân và phép trừ được thực hiện trong kiểu rộng.
i128 term = (i128)a.x * b.y - (i128)a.y * b.x;
i128 dx = (i128)b.x - a.x;

// Sai nếu tích long long bị tràn trước rồi mới ép kiểu.
i128 wrong = (i128)(a.x * b.y);
```

Tương tự, khi dùng tọa độ có thể gần giới hạn `long long`, biểu thức `(i128)(b.x - a.x)` vẫn có thể tràn ở phép trừ trước khi ép kiểu. Hãy đưa toán hạng sang kiểu rộng trước.

Không có kiểu cố định nào “an toàn với mọi đầu vào”. Vẫn phải kiểm tra giới hạn của đề so với kiểu đã chọn. Mã minh họa dưới đây dùng giới hạn tọa độ `10^9`.

## 8. Cài đặt hoàn chỉnh bằng GNU C++17

### 8.1. Quy ước bài mẫu

Đầu vào:

- Dòng đầu gồm `n q`.
- `n` dòng tiếp theo là các đỉnh theo thứ tự quanh biên.
- `q` dòng tiếp theo là các điểm truy vấn.
- Giả sử `3 ≤ n ≤ 2000`, `1 ≤ q ≤ 2000`, tọa độ nguyên có trị tuyệt đối không quá `10^9`.
- Đầu vào bảo đảm đa giác đơn, không suy biến, không lặp lại đỉnh đầu ở cuối.

Đầu ra:

- Dòng đầu là diện tích, có đúng một chữ số sau dấu chấm.
- Mỗi truy vấn in `INSIDE`, `OUTSIDE` hoặc `BORDER`.

Giới hạn ở đây phù hợp với `O(nq)`. Đó là quy ước minh họa, không phải lời khẳng định mọi bài điểm trong đa giác đều có thể dùng thuật toán này với mọi ràng buộc.

### 8.2. Mã nguồn

```cpp
#include <bits/stdc++.h>
using namespace std;

using i128 = __int128_t;

struct Point {
    long long x, y;
};

i128 orient(const Point& a, const Point& b, const Point& p) {
    i128 dx1 = (i128)b.x - a.x;
    i128 dy1 = (i128)b.y - a.y;
    i128 dx2 = (i128)p.x - a.x;
    i128 dy2 = (i128)p.y - a.y;
    return dx1 * dy2 - dy1 * dx2;
}

bool onSegment(const Point& a, const Point& b, const Point& p) {
    return orient(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}

i128 signedDoubleArea(const vector<Point>& poly) {
    i128 s2 = 0;
    int n = (int)poly.size();

    for (int i = 0; i < n; ++i) {
        const Point& a = poly[i];
        const Point& b = poly[(i + 1) % n];
        s2 += (i128)a.x * b.y - (i128)a.y * b.x;
    }
    return s2;
}

enum class Location {
    OUTSIDE,
    BORDER,
    INSIDE
};

Location locatePoint(const vector<Point>& poly, const Point& p) {
    bool inside = false;
    int n = (int)poly.size();

    for (int i = 0; i < n; ++i) {
        const Point& a = poly[i];
        const Point& b = poly[(i + 1) % n];

        if (onSegment(a, b, p)) {
            return Location::BORDER;
        }

        // Khoảng tung độ nửa mở: [min_y, max_y).
        if ((a.y > p.y) != (b.y > p.y)) {
            i128 c = orient(a, b, p);
            bool crossesRight = (b.y > a.y) ? (c > 0) : (c < 0);

            if (crossesRight) {
                inside = !inside;
            }
        }
    }

    return inside ? Location::INSIDE : Location::OUTSIDE;
}

// Chỉ dùng với số không âm trong bài này.
string nonnegativeToString(i128 value) {
    if (value == 0) return "0";

    string result;
    while (value > 0) {
        result.push_back(char('0' + (int)(value % 10)));
        value /= 10;
    }
    reverse(result.begin(), result.end());
    return result;
}

string areaToString(i128 signedS2) {
    i128 t = signedS2 < 0 ? -signedS2 : signedS2;
    return nonnegativeToString(t / 2) + (t % 2 == 0 ? ".0" : ".5");
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<Point> poly(n);
    for (Point& v : poly) {
        cin >> v.x >> v.y;
    }

    cout << areaToString(signedDoubleArea(poly)) << '\n';

    while (q--) {
        Point p;
        cin >> p.x >> p.y;

        Location result = locatePoint(poly, p);
        if (result == Location::BORDER) {
            cout << "BORDER\n";
        } else if (result == Location::INSIDE) {
            cout << "INSIDE\n";
        } else {
            cout << "OUTSIDE\n";
        }
    }
}
```

Hàm chuyển chuỗi riêng là cần thiết vì luồng `cout` không có sẵn phép xuất trực tiếp cho `__int128` trong cách dùng thông thường. Phép đổi dấu trong `areaToString` an toàn dưới giới hạn đã nêu; bài này không sử dụng tới giá trị âm nhỏ nhất của kiểu.

### 8.3. Ví dụ chạy tay

Đầu vào:

```text
5 6
0 0
6 0
6 4
3 2
0 4
3 1
3 3
3 2
0 2
6 3
7 1
```

Đầu ra:

```text
18.0
INSIDE
OUTSIDE
BORDER
BORDER
BORDER
OUTSIDE
```

Ba điểm biên lần lượt là một đỉnh lõm, một điểm trên cạnh trái và một điểm trên cạnh phải. Không có điểm nào trong số này được đẩy sang nhánh chẵn lẻ.

## 9. Độ phức tạp và chọn phương án từ ràng buộc

| Công việc | Thời gian | Bộ nhớ phụ ngoài mảng đỉnh |
|---|---:|---:|
| Tính diện tích một lần | O(n) | O(1) |
| Phân loại một điểm | O(n) | O(1) |
| Phân loại q điểm độc lập | O(nq) | O(1) |

Chương trình mẫu lưu mảng đỉnh nên tổng bộ nhớ là `O(n)`, không lưu toàn bộ truy vấn.

Một số tình huống:

- `n = 200000, q = 1`: một lượt duyệt tuyến tính là hướng tự nhiên.
- `n = q = 2000`: khoảng bốn triệu lần xét cạnh; có thể dùng cách này rồi đánh giá theo thời gian và môi trường chấm.
- `n = q = 200000`: khoảng bốn mươi tỷ lần xét cạnh; không phù hợp với giới hạn thời gian thi đấu thông thường.

Nếu đa giác được bảo đảm **lồi** và có rất nhiều truy vấn, có thể tiền xử lý rồi dùng tìm kiếm nhị phân theo các tam giác quạt để đạt `O(log n)` mỗi truy vấn. Phương án đó cần tận dụng tính lồi; không áp dụng nguyên xi cho đa giác lõm.

Với đa giác đơn tổng quát và rất nhiều truy vấn, cần xem thêm cấu trúc dữ liệu hoặc tính chất đặc biệt của đề. Chỉ tính diện tích nhanh hơn không làm cho phần phân loại điểm hết `O(nq)`.

## 10. Những biến thể dễ làm chọn sai thuật toán

### 10.1. Chỉ kiểm tra “cùng phía mọi cạnh” cho đa giác lồi

Với đa giác lồi có các đỉnh được sắp theo biên, điểm bên trong nằm về cùng một phía đối với tất cả cạnh có hướng. Sau khi xử lý biên, có thể dùng dấu tích có hướng để kiểm tra.

Với đa giác lõm, miền bên trong không phải giao của các nửa mặt phẳng bên trong từng cạnh. Một điểm hợp lệ có thể không thỏa kiểm tra cùng phía. Vì vậy không thay quy tắc chẵn lẻ bằng cách này nếu đề không bảo đảm lồi.

### 10.2. Tọa độ thực

Mã trên thiết kế cho tọa độ nguyên. Với tọa độ thực:

- Phép so sánh `orient == 0` không còn là phép kiểm tra chính xác trong số học máy.
- `long double` có thể giảm sai số nhưng không biến tính toán thành chính xác.
- Ngưỡng sai số phải phù hợp với thang tọa độ và đại lượng đang so sánh: tích có hướng có đơn vị bình phương độ dài.
- Không rải `EPS` tùy tiện vào mọi dấu so sánh; điều đó có thể phá tính nhất quán của quy tắc nửa mở tại đỉnh.

Nếu đề cho số thập phân với số chữ số hữu hạn cố định và giới hạn phù hợp, có thể cân nhắc nhân tọa độ với một lũy thừa của 10 rồi dùng số nguyên. Khi đó phải phân tích lại tràn số và đổi đơn vị diện tích về hệ ban đầu.

### 10.3. Đa giác có lỗ

Đừng nối các vòng biên rời nhau bằng cạnh tự tạo rồi áp dụng mù quáng một danh sách đỉnh.

Một mô hình thông dụng là một vòng ngoài và các vòng lỗ không giao nhau. Diện tích miền là diện tích vòng ngoài trừ tổng diện tích các lỗ. Điểm hợp lệ phải nằm trong vòng ngoài và ngoài các lỗ; biên cần phân loại theo yêu cầu đề.

Đây là mô hình khác đầu vào của chương trình mẫu. Nếu dùng diện tích có hướng để cộng các vòng, phải bảo đảm quy ước hướng các vòng nhất quán.

## 11. Kiểm thử để tìm lỗi trước khi nộp

### 11.1. Bộ ca nhỏ có thể kiểm tra bằng tay

| Nhóm kiểm thử | Dữ kiện gợi ý | Điều cần quan sát |
|---|---|---|
| Diện tích lẻ nửa đơn vị | Tam giác (0,0), (1,0), (0,1) | In 0.5, không in 0.0 |
| Đảo chiều đỉnh | Đảo thứ tự đỉnh hình bất kỳ | S2 đổi dấu, diện tích và vị trí điểm không đổi |
| Cạnh đóng cuối danh sách | Tam giác (1,1), (4,1), (1,3), điểm (1,2) | Diện tích 3.0; điểm trên cạnh cuối |
| Đỉnh và cạnh ngang | Hình vuông (0,0), (4,0), (4,4), (0,4) | (0,0), (2,0), (4,4) đều là biên |
| Phần kéo dài cạnh | Cùng hình vuông, điểm (7,0) | Ngoài, không phải biên |
| Điểm trong/ngoài cơ bản | Cùng hình vuông, điểm (2,2), (5,2) | Trong và ngoài |
| Đa giác lõm | Đa giác năm đỉnh ở ví dụ | (3,1) trong, (3,3) ngoài |
| Tia qua đỉnh | Cùng đa giác lõm, điểm (1,2), (7,2) | Trong và ngoài; không đếm đỉnh tùy tiện |
| Tọa độ âm | Tịnh tiến ví dụ sang trái và xuống dưới | Quan hệ hình học không đổi |
| Số lớn | Hình vuông từ (-10^9,-10^9) đến (10^9,10^9) | S2 = 8000000000000000000; diện tích = 4000000000000000000.0 |

Ca số lớn cuối vẫn chưa tự nó vượt `long long` ở giá trị `S2`, nhưng đã đủ làm lộ lỗi dùng `int` và ép kiểu muộn. Không lấy việc vượt qua riêng ca này làm bằng chứng mọi tổng trung gian đều an toàn.

### 11.2. Các tính chất dùng để tự đối chiếu

Không cần biết đáp án của từng điểm mới kiểm tra được chương trình:

- **Đảo thứ tự đỉnh:** dấu diện tích có hướng đổi, diện tích hình học và nhãn vị trí không đổi.
- **Đổi đỉnh bắt đầu:** xoay vòng danh sách đỉnh không làm thay đổi kết quả.
- **Tịnh tiến:** cộng cùng một vectơ vào mọi đỉnh và điểm truy vấn không làm thay đổi diện tích hoặc nhãn vị trí.
- **Phóng to k lần với k nguyên dương:** diện tích nhân `k²`, nhãn vị trí không đổi nếu phóng to cả điểm truy vấn.
- **Điểm trên cạnh:** các đầu mút luôn là biên; với trung điểm có tọa độ nguyên, kết quả cũng phải là biên.

Khi tạo dữ liệu ngẫu nhiên, không nối các điểm theo thứ tự ngẫu nhiên rồi mặc định đó là đa giác đơn. Dữ liệu tự cắt sẽ vi phạm tiền đề và làm việc đối chiếu mất ý nghĩa.

## 12. Đọc kết quả hệ thống chấm để khoanh vùng lỗi

### Wrong Answer

Ưu tiên kiểm tra:

1. Có quên cạnh cuối nối về đỉnh đầu không?
2. Có lấy trị tuyệt đối từng số hạng hoặc chia 2 quá sớm không?
3. Có phân biệt đúng điểm biên với điểm trong không?
4. Có dùng quy tắc nửa mở nhất quán không?
5. Có đảo dấu so sánh khi cạnh đi xuống không?
6. Có xảy ra tràn số trước khi ép kiểu không?
7. Đề yêu cầu nhãn, chữ hoa/thường, số chữ số sau dấu chấm như thế nào?

Một lời giải đúng với hình vuông vẫn có thể sai hoàn toàn với đa giác lõm. Luôn giữ ít nhất một ca lõm trong bộ kiểm thử riêng.

### Time Limit Exceeded

Tính lại `n × q` trước khi chỉnh sửa các chi tiết nhỏ. Nếu số phép xét cạnh quá lớn, cần đổi thuật toán theo cấu trúc bài, không chỉ tắt đồng bộ nhập xuất.

### Runtime Error

Kiểm tra truy cập `poly[i+1]` ở đỉnh cuối, kích thước dữ liệu và định dạng đọc. Cách dùng `(i+1) % n` yêu cầu `n > 0`; đầu vào bài mẫu bảo đảm `n ≥ 3`.

## 13. Bài tập tự thực hành

### Đề bài

Cho đa giác theo thứ tự:

```text
(0,0), (5,0), (5,3), (2,3), (2,5), (0,5)
```

1. Tính `S2` và diện tích.
2. Phân loại các điểm `(1,4)`, `(4,4)`, `(2,4)`, `(5,3)`, `(6,0)`.
3. Đảo thứ tự đỉnh và dự đoán những kết quả nào thay đổi.
4. Tịnh tiến mọi tọa độ thêm `(-10,-10)`, bao gồm cả các điểm truy vấn, rồi dự đoán lại.
5. Giải thích tại sao `(6,0)` không nằm trên biên dù thẳng hàng với cạnh đáy.

Hãy tự lập bảng các số hạng dây giày và vẽ vị trí các điểm trước khi xem đáp án.

### Tự đối chiếu

Các số hạng dây giày lần lượt là:

```text
0, 15, 9, 4, 10, 0
```

Do đó `S2 = 38`, diện tích là `19`. Có thể tính lại bằng hình chữ nhật `5 × 5` trừ ô khuyết `3 × 2`.

Nhãn của năm điểm theo thứ tự là:

```text
INSIDE
OUTSIDE
BORDER
BORDER
OUTSIDE
```

Đảo chiều làm `S2 = -38`, nhưng diện tích vẫn 19 và mọi nhãn giữ nguyên. Tịnh tiến không thay đổi các kết quả hình học. Điểm `(6,0)` nằm ngoài khoảng hoành độ `[0,5]` của cạnh đáy nên không nằm trên đoạn.

## 14. Checklist trước khi nộp

- [ ] Đã xác nhận đỉnh theo thứ tự quanh biên và đa giác đáp ứng giả thiết.
- [ ] Đã đưa cạnh cuối về đỉnh đầu.
- [ ] Đã cộng có dấu rồi mới lấy trị tuyệt đối.
- [ ] Đã giữ hai lần diện tích để không mất phần 0.5.
- [ ] Đã kiểm tra biên bằng thẳng hàng và hộp giới hạn.
- [ ] Đã dùng khoảng tung độ nửa mở và xử lý đúng hướng cạnh.
- [ ] Đã ép kiểu trước phép tính có nguy cơ tràn.
- [ ] Đã so sánh O(nq) với giới hạn thật của đề.
- [ ] Đã thử đa giác lõm, điểm trùng đỉnh, cạnh ngang và tọa độ lớn.
- [ ] Đã khớp chính xác định dạng đầu ra của hệ thống chấm.

Hai ý chính cần nhớ: **diện tích cần cộng có dấu**, còn **vị trí điểm cần xử lý biên trước rồi mới đếm chẵn lẻ**. Làm đúng hai quy ước này sẽ tránh được phần lớn lỗi khó thấy trong các bài đa giác cơ bản.

