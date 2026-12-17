# Biểu diễn điểm, vector và lựa chọn kiểu số

Trong một bài hình học tính toán, thuật toán đúng vẫn có thể nhận `Wrong Answer` vì phép trừ bị tràn trước khi nhân, vì so sánh hai số thực bằng `==`, hoặc vì coi hai vector gần song song là hoàn toàn song song. Trước khi nghĩ đến thuật toán phức tạp, cần xây dựng lớp biểu diễn có ý nghĩa rõ ràng và chọn kiểu số từ ràng buộc đề bài.

Bài này tập trung vào hình học phẳng trong lập trình thi đấu: điểm, vector, các phép toán cơ bản, tích vô hướng, tích có hướng và quyết định khi nào nên tính chính xác bằng số nguyên hoặc tính gần đúng bằng số thực.

## 1. Mục tiêu và kiến thức chuẩn bị

Sau bài học, bạn có thể:

- Phân biệt điểm với vector và viết đúng các phép toán giữa chúng.
- Dùng tích vô hướng để xét góc, tích có hướng để xét hướng quay.
- So sánh khoảng cách mà không cần lấy căn.
- Tính chặn trên cho giá trị trung gian để chọn kiểu số.
- Nhận ra khi nào sai số số thực có thể làm thay đổi một quyết định hình học.
- Tự xây dựng bộ ca kiểm thử cho các hàm hình học nền tảng.

Kiến thức cần có: tọa độ phẳng, định lý Pythagoras, phép nhân số nguyên và kiểu dữ liệu cơ bản trong C++.

## 2. Điểm là vị trí, vector là độ dời

### 2.1. Điểm

Một điểm `P = (x, y)` biểu diễn vị trí trong hệ tọa độ. Ví dụ:

- `A = (2, 1)`;
- `B = (5, 3)`.

Hai điểm bằng nhau khi cả hai tọa độ bằng nhau. Với tọa độ nguyên, phép kiểm tra này là chính xác nếu việc đọc dữ liệu không bị tràn.

### 2.2. Vector

Vector `u = (ux, uy)` biểu diễn một độ dời, không phải vị trí tuyệt đối. Vector từ `A` đến `B` là:

```text
AB = B - A = (Bx - Ax, By - Ay)
```

Với hai điểm trên, `AB = (3, 2)`. Vector từ `C = (-1, 4)` đến `D = (2, 6)` cũng bằng `(3, 2)`, dù nằm ở vị trí khác.

Quy ước rất dễ viết ngược:

```text
vector từ A đến B = B - A
vector từ B đến A = A - B = -AB
```

### 2.3. Những phép toán có ý nghĩa

| Phép toán | Kết quả | Ý nghĩa |
|---|---|---|
| Điểm `B - A` | Vector | Độ dời từ A đến B |
| Điểm `A + u` | Điểm | Tịnh tiến A theo u |
| Vector `u + v` | Vector | Ghép hai độ dời |
| Vector `u - v` | Vector | Hiệu hai độ dời |
| Số `k * u` | Vector | Đổi độ dài, có thể đổi hướng |
| Điểm `A + B` | Không phải phép tịnh tiến thông thường | Chỉ dùng khi biểu thức tọa độ có mục đích cụ thể |

Nếu cộng hai điểm để tính trung điểm, công thức `(A + B) / 2` là phép tính trên tọa độ. Trung điểm của hai điểm nguyên có thể không còn nguyên: trung điểm của `(0, 0)` và `(1, 1)` là `(0.5, 0.5)`.

Việc dùng một kiểu `Point` cho cả điểm lẫn vector rất phổ biến trong thư viện thi đấu. Tuy nhiên, dùng hai kiểu riêng giúp người mới tránh phép toán vô nghĩa và dễ chọn kiểu số trung gian rộng hơn.

## 3. Các phép toán nền tảng

Cho `u = (ux, uy)` và `v = (vx, vy)`.

### 3.1. Cộng, trừ, nhân vô hướng

```text
u + v = (ux + vx, uy + vy)
u - v = (ux - vx, uy - vy)
k * u = (k * ux, k * uy)
```

Khi `k < 0`, vector đổi hướng. Khi `k = 0`, kết quả là vector không `(0, 0)`.

Nhân một vector nguyên với một hệ số nguyên giữ tọa độ nguyên nếu không tràn. Chia vector nguyên cho một số nguyên có thể làm mất phần lẻ. Không dùng phép chia nguyên để biểu diễn một kết quả hình học cần giữ chính xác.

### 3.2. Bình phương độ dài và khoảng cách

Theo Pythagoras:

```text
norm2(u) = ux * ux + uy * uy
dist2(A, B) = norm2(B - A)
dist(A, B) = sqrt(dist2(A, B))
```

Nếu chỉ cần tìm điểm gần nhất, sắp xếp theo khoảng cách hoặc kiểm tra khoảng cách không vượt quá một bán kính không âm, hãy so sánh bình phương:

```text
dist(A, B) <= R  <=>  dist2(A, B) <= R * R, với R >= 0
```

Lợi ích là tránh lấy căn và giữ kết quả nguyên chính xác. Tuy nhiên, `R * R` cũng phải được tính bằng kiểu đủ rộng. Không nên dùng hàm `pow(x, 2)` cho một phép bình phương số nguyên cần chính xác.

Chỉ bỏ căn trong phép so sánh phù hợp. Nếu đề hỏi tổng hai khoảng cách, không thể thay bằng tổng hai bình phương khoảng cách.

### 3.3. Tích vô hướng

```text
dot(u, v) = ux * vx + uy * vy
dot(u, v) = |u| * |v| * cos(theta)
```

Với hai vector khác không:

- `dot > 0`: góc nhỏ giữa chúng là góc nhọn.
- `dot = 0`: chúng vuông góc.
- `dot < 0`: góc nhỏ giữa chúng là góc tù.

Ví dụ `u = (3, 1)`, `v = (1, 4)`:

```text
dot(u, v) = 3 * 1 + 1 * 4 = 7 > 0
```

Nếu một vector bằng không thì góc không xác định. Dù tích vô hướng vẫn bằng 0, không được kết luận đó là một góc vuông hợp lệ.

### 3.4. Tích có hướng trong mặt phẳng

Trong hình học phẳng, ta thường gọi định thức sau là tích có hướng:

```text
cross(u, v) = ux * vy - uy * vx
```

Trong hệ tọa độ Descartes với trục `x` hướng sang phải và trục `y` hướng lên:

- `cross(u, v) > 0`: v nằm phía quay ngược chiều kim đồng hồ so với u.
- `cross(u, v) < 0`: phía quay theo chiều kim đồng hồ.
- `cross(u, v) = 0`: hai vector phụ thuộc tuyến tính; nếu cả hai khác không thì chúng song song, có thể cùng hướng hoặc ngược hướng.

Nếu dữ liệu dùng tọa độ màn hình với `y` tăng từ trên xuống, cách diễn giải trực quan trái/phải sẽ đảo. Không đổi dấu công thức một cách tùy tiện; hãy xác định hệ tọa độ mà đề sử dụng.

Với ba điểm:

```text
orient(A, B, C) = cross(B - A, C - A)
```

Khi `A != B`:

- Giá trị dương: C ở bên trái đường có hướng A đến B.
- Giá trị âm: C ở bên phải.
- Giá trị 0: A, B, C thẳng hàng.

Độ lớn `abs(orient(A, B, C))` là hai lần diện tích tam giác ABC. Có thể giữ nguyên “diện tích nhân đôi” để tránh chia cho 2, vì diện tích của tam giác có đỉnh nguyên vẫn có thể là số nửa nguyên.

Nếu `A = B`, tích có hướng bằng 0 với mọi C. Ba điểm có diện tích bằng 0, nhưng không tồn tại một đường thẳng duy nhất được xác định bởi A và B.

> Tích có hướng không cần tính hệ số góc. Cách dùng hệ số góc phải xử lý đường đứng, phép chia và sai số, trong khi định thức xử lý thống nhất nhiều trường hợp.

## 4. Chọn kiểu số từ giá trị trung gian

### 4.1. Tọa độ vừa kiểu không có nghĩa phép toán cũng vừa kiểu

Nếu `x = 50000`, bản thân x vừa số nguyên 32 bit có dấu, nhưng:

```text
x * x = 2 500 000 000
```

đã vượt giới hạn khoảng `2.147 * 10^9` của kiểu đó.

Một lỗi C++ điển hình:

```cpp
int x = 50000;
long long squared = x * x;  // Sai: phép nhân xảy ra ở kiểu int trước.
```

Cách sửa:

```cpp
long long squared = 1LL * x * x;
```

Nếu x đã là `long long` nhưng bình phương không vừa kiểu đó, cần ép sang kiểu rộng hơn trước phép nhân:

```cpp
__int128 squared = (__int128)x * x;
```

Tương tự, ép kiểu sau phép trừ không cứu được một phép trừ đã tràn:

```cpp
__int128 dx = (__int128)b.x - a.x;  // Mở rộng trước khi trừ.
```

Tràn số nguyên có dấu trong C++ là hành vi không xác định. Không dựa vào giả định “nó sẽ tự quay vòng”. Đổi sang số không dấu cũng không phải lời giải cho các biểu thức cần dấu của tọa độ hay định thức.

### 4.2. Tự tính một chặn trên an toàn

Giả sử mọi tọa độ đầu vào đều thỏa mãn:

```text
|x| <= M, |y| <= M
```

Khi vector là hiệu hai điểm:

```text
|dx| <= 2M, |dy| <= 2M
```

Suy ra các chặn trên đơn giản:

| Đại lượng | Chặn trên cho độ lớn |
|---|---:|
| Một thành phần hiệu tọa độ | `2M` |
| Tích hai thành phần hiệu | `4M²` |
| Bình phương khoảng cách | `8M²` |
| Tích vô hướng của hai vector hiệu | `8M²` |
| Tích có hướng của hai vector hiệu | `8M²` |

Chặn `8M²` có thể chưa chặt trong một số cấu hình có chung gốc, nhưng đủ để chứng minh một kiểu số an toàn. Không cần tìm chặn tốt nhất nếu kiểu rộng hơn đã phù hợp giới hạn thời gian và bộ nhớ.

Trên các hệ thống thi đấu thông dụng:

- Số nguyên có dấu 32 bit có giá trị lớn nhất khoảng `2.147 * 10^9`.
- Số nguyên có dấu 64 bit có giá trị lớn nhất khoảng `9.223 * 10^18`.
- `__int128` có dấu có giá trị lớn nhất khoảng `1.701 * 10^38`.

Ví dụ:

- `M = 10^4`: chặn `8M² = 8 * 10^8`, các biểu thức trong bảng vừa số nguyên 32 bit.
- `M = 10^9`: chặn `8M² = 8 * 10^18`, các biểu thức trong bảng vừa số nguyên 64 bit.
- `M = 10^12`: chặn `8M² = 8 * 10^24`, cần kiểu rộng hơn 64 bit cho các tích và tổng tương ứng.

Kết luận chỉ áp dụng cho những biểu thức đã phân tích. Nếu cộng thêm n định thức để tính diện tích đa giác, phải phân tích cả phép cộng dồn; nếu nhân thêm hệ số, phải tính thêm hệ số đó. Nếu vector được cộng nhiều lần hoặc nhân lên, không còn được dùng tự động chặn `2M` dành cho hiệu hai điểm đầu vào.

### 4.3. Tách kiểu lưu trữ và kiểu tính toán

Không nhất thiết lưu mọi tọa độ bằng kiểu rộng nhất:

- Lưu điểm bằng `long long` nếu ràng buộc cho phép.
- Mở rộng trước phép trừ và phép nhân.
- Giữ kết quả bình phương, dot, cross trong kiểu rộng.
- Chỉ chuyển sang số thực khi thực sự cần căn, góc hoặc kết quả gần đúng.

`__int128` là phần mở rộng thường có ở GCC/Clang, không phải kiểu bắt buộc của chuẩn C++17. Cần kiểm tra trình biên dịch hệ thống chấm. Khi không có kiểu này, cân nhắc kiểu đa chính xác nếu được hỗ trợ hoặc khai thác ràng buộc để chứng minh kiểu nhỏ hơn đủ dùng.

Ngay cả `__int128` cũng có thể tràn. Nếu đầu vào được phép trải hết miền `long long`, một hiệu tọa độ có thể vừa `__int128` nhưng bình phương của hiệu đó vẫn có thể vượt `__int128` có dấu. “Đã ép kiểu rộng” không thay thế cho chứng minh giới hạn.

## 5. Khi nào dùng số thực?

### 5.1. Giữ chính xác những quyết định có thể giữ chính xác

Nếu đầu vào nguyên và câu hỏi là:

- Hai điểm có trùng nhau không?
- Ba điểm có thẳng hàng không?
- Một điểm nằm bên trái hay bên phải một đường có hướng?
- Hai khoảng cách bình phương, tích vô hướng hoặc diện tích nhân đôi có thứ tự thế nào?

thì thường nên dùng số nguyên đủ rộng.

Một số nguyên 64 bit có thể biểu diễn chính xác nhiều tọa độ mà `double` không biểu diễn chính xác. Với dạng nhị phân 64 bit phổ biến, `double` biểu diễn chính xác mọi số nguyên từ `-2^53` đến `2^53`, nhưng không bảo đảm chính xác mọi số nguyên ngoài miền này. Chuyển số lớn sang `double` có thể khiến hai giá trị khác nhau trở thành bằng nhau.

### 5.2. Dùng số thực khi kết quả thực sự cần phần lẻ

Khoảng cách, góc, tọa độ giao điểm và phép quay thường cần số thực. Trong C++, `double` phù hợp cho nhiều bài; `long double` có thể cung cấp thêm độ chính xác tùy trình biên dịch và nền tảng.

Không mặc định `long double` luôn tốt hơn `double`. Có môi trường mà hai kiểu có cùng độ chính xác. Có thể xem số bit phần định trị qua:

```cpp
std::numeric_limits<double>::digits
std::numeric_limits<long double>::digits
```

Nếu cần độ dài vector thực, `hypotl(dx, dy)` thường tiện hơn tự viết `sqrtl(dx * dx + dy * dy)`, vì hàm được thiết kế để tránh những trường hợp tràn hoặc hụt miền không cần thiết trong bước tính trung gian số thực. Điều đó không biến kết quả thành chính xác tuyệt đối.

### 5.3. EPS là quy tắc so sánh, không phải thuốc chữa mọi sai số

Không có một giá trị `EPS = 1e-9` đúng cho mọi bài.

Để so sánh hai đại lượng thực a, b có cùng đơn vị, một quy tắc thường dùng là:

```text
|a - b| <= eps_abs + eps_rel * max(|a|, |b|)
```

- `eps_abs`: dung sai tuyệt đối, có cùng đơn vị với a và b.
- `eps_rel`: dung sai tương đối, không có đơn vị.

Ví dụ minh họa cách cài đặt:

```cpp
bool almostEqual(long double a, long double b,
                 long double epsAbs, long double epsRel) {
    return fabsl(a - b)
        <= epsAbs + epsRel * std::max(fabsl(a), fabsl(b));
}
```

Bạn vẫn phải chọn dung sai theo ràng buộc và yêu cầu sai số của bài. Khoảng cách có đơn vị độ dài, còn tích có hướng có đơn vị diện tích. Dùng cùng một EPS cho cả hai mà không xem xét thang đo là một dấu hiệu nguy hiểm.

Đặc biệt, định thức có thể là hiệu của hai tích rất lớn gần bằng nhau. Sai số làm tròn khi đó có thể che lấp giá trị thật nhỏ của định thức. Dung sai đầu ra mà hệ thống chấm cho phép không tự động chứng minh rằng một phép kiểm tra hướng quay dùng EPS sẽ đúng.

Nếu bài cần quyết định hình học chính xác với dữ liệu gần suy biến, ưu tiên biến đổi để tính chính xác hoặc dùng phương pháp kiểm tra dấu vững hơn phù hợp bài toán. Không coi mọi định thức nhỏ là 0 chỉ để “chắc ăn”.

### 5.4. Không đưa EPS tùy tiện vào hàm sắp xếp

Comparator truyền vào `std::sort` phải tạo thứ tự yếu nghiêm ngặt. Cách so sánh “a nhỏ hơn b nếu `a < b - EPS`” có thể tạo quan hệ tương đương không bắc cầu.

Ví dụ `EPS = 1` và ba số `0`, `0.75`, `1.5`:

- 0 và 0.75 bị coi là tương đương.
- 0.75 và 1.5 bị coi là tương đương.
- Nhưng 0 lại nhỏ hơn 1.5.

Đó không phải quan hệ phù hợp cho `std::sort`. Với điểm nguyên, sắp xếp từ điển chính xác theo x rồi y. Với điểm thực hữu hạn, có thể sắp xếp từ điển trực tiếp rồi xử lý gom nhóm theo dung sai trong bước riêng, dựa trên định nghĩa cụ thể của bài. Không suy ra rằng quan hệ “gần bằng” tự nhiên có tính bắc cầu.

## 6. Tọa độ thập phân hữu hạn: cân nhắc đổi đơn vị

Giả sử đề cho tọa độ với tối đa ba chữ số sau dấu chấm, và bạn cần xét thẳng hàng chính xác theo các giá trị được nhập. Có thể nhân tất cả tọa độ với `S = 1000` để chuyển sang số nguyên:

```text
"12.3"    -> 12300
"-12.340" -> -12340
"0.007"   -> 7
```

Nên đọc chuỗi, tách dấu, phần nguyên và phần thập phân, rồi đệm phần thập phân đủ ba chữ số. Không đọc bằng số thực, nhân 1000 rồi ép sang nguyên bằng cắt phần lẻ: biểu diễn nhị phân có thể khiến kết quả thấp hơn số nguyên mong đợi.

Sau đổi đơn vị:

- Tọa độ và vector có đơn vị bằng `1/S` đơn vị gốc.
- Bình phương khoảng cách và định thức tăng theo `S²`.
- Khoảng cách tính trên tọa độ mới phải chia cho S để trở về đơn vị cũ.
- Diện tích nhân đôi tính trên tọa độ mới phải chia cho `S²` để trở về đơn vị cũ.

Phải tính lại giới hạn: nếu tọa độ ban đầu có độ lớn tối đa `10^6`, sau nhân 1000 thì M trở thành `10^9`.

Cách này phù hợp khi số chữ số thập phân tối đa đã biết và giá trị chuỗi được xem là dữ liệu chính xác. Nó không thể xóa đi sai số vốn có của dữ liệu đo đạc, cũng không áp dụng nguyên xi cho số thập phân có độ dài tùy ý.

## 7. Một bộ hàm C++17 có phạm vi an toàn rõ ràng

Chương trình sau giả sử mỗi tọa độ đầu vào là số nguyên trong `[-10^12, 10^12]`, dùng trình biên dịch hỗ trợ `__int128`.

Điểm được lưu bằng `long long`; vector hiệu và kết quả nhân dùng `__int128`. Với các lời gọi trong chương trình, thành phần vector có độ lớn không quá `2 * 10^12`, còn norm2, dot và cross có độ lớn không quá `8 * 10^24`, vừa `__int128`.

Chương trình đọc ba điểm A, B, C rồi in:

1. Dấu hướng quay của A, B, C.
2. Bình phương khoảng cách AB.
3. Tích vô hướng của AB và AC.

```cpp
#include <algorithm>
#include <iostream>
#include <string>
using namespace std;

using i64 = long long;
using i128 = __int128_t;

struct Point {
    i64 x, y;
};

struct Vec {
    i128 x, y;
};

// a - b là vector từ b đến a.
Vec operator-(const Point& a, const Point& b) {
    return {(i128)a.x - b.x, (i128)a.y - b.y};
}

bool samePoint(const Point& a, const Point& b) {
    return a.x == b.x && a.y == b.y;
}

bool lessXY(const Point& a, const Point& b) {
    if (a.x != b.x) return a.x < b.x;
    return a.y < b.y;
}

i128 dot(const Vec& u, const Vec& v) {
    return u.x * v.x + u.y * v.y;
}

i128 cross(const Vec& u, const Vec& v) {
    return u.x * v.y - u.y * v.x;
}

i128 norm2(const Vec& u) {
    return dot(u, u);
}

i128 dist2(const Point& a, const Point& b) {
    return norm2(b - a);
}

i128 orient(const Point& a, const Point& b, const Point& c) {
    return cross(b - a, c - a);
}

int sign(i128 value) {
    return (value > 0) - (value < 0);
}

// Dùng cho miền kết quả của chương trình này.
// Không dùng trực tiếp cho giá trị nhỏ nhất của i128,
// vì -value khi đó không biểu diễn được bằng i128 có dấu.
string toString(i128 value) {
    if (value == 0) return "0";

    bool negative = value < 0;
    if (negative) value = -value;

    string result;
    while (value > 0) {
        int digit = (int)(value % 10);
        result.push_back(char('0' + digit));
        value /= 10;
    }
    if (negative) result.push_back('-');
    reverse(result.begin(), result.end());
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    Point a, b, c;
    if (!(cin >> a.x >> a.y
              >> b.x >> b.y
              >> c.x >> c.y)) {
        return 0;
    }

    int direction = sign(orient(a, b, c));
    if (direction > 0) cout << "LEFT\n";
    else if (direction < 0) cout << "RIGHT\n";
    else cout << "COLLINEAR\n";

    cout << toString(dist2(a, b)) << '\n';
    cout << toString(dot(b - a, c - a)) << '\n';
}
```

### Ví dụ

Đầu vào:

```text
0 0
3 1
1 4
```

Đầu ra:

```text
LEFT
10
7
```

Tự tính:

```text
AB = (3, 1)
AC = (1, 4)

cross(AB, AC) = 3 * 4 - 1 * 1 = 11
dist2(A, B)   = 3 * 3 + 1 * 1 = 10
dot(AB, AC)   = 3 * 1 + 1 * 4 = 7
```

Định thức dương nên điểm C nằm bên trái đường có hướng A đến B. Diện tích tam giác là `11/2 = 5.5`.

Mỗi hàm dùng số lượng phép toán cố định, nên có thời gian `O(1)` và bộ nhớ phụ `O(1)` trong mô hình số nguyên độ rộng cố định. Hàm chuyển kết quả sang chuỗi chạy theo số chữ số, nhưng số chữ số cũng bị chặn bởi kiểu dữ liệu đã chọn.

## 8. Tự tạo ca kiểm thử trước khi nộp

Không chỉ thử các điểm nhỏ nằm ở góc phần tư thứ nhất.

| Tình huống | Dữ liệu | Kết quả cần kiểm tra |
|---|---|---|
| Điểm trùng | A = B = (2, -3) | `dist2(A, B) = 0`; hướng quay với mọi C bằng 0 |
| Đường đứng | A = (1, 1), B = (1, 5), C = (0, 2) | `orient = 4 > 0` |
| Thẳng hàng | A = (0, 0), B = (2, 2), C = (5, 5) | `orient = 0` |
| Quay phải | A = (0, 0), B = (1, 0), C = (0, -1) | `orient = -1` |
| Vuông góc | u = (2, 0), v = (0, -3) | `dot = 0`, `cross = -6` |
| Ngược hướng | u = (2, 2), v = (-1, -1) | `cross = 0`, `dot = -4` |
| Cực trị tọa độ | A = (-M, -M), B = (M, M) | `dist2 = 8M²` |
| Gần thẳng hàng nhưng không thẳng hàng | A = (0, 0), B = (10^12, 10^12 - 1), C = (10^12 - 1, 10^12 - 2) | `orient = -1`, không được làm tròn thành 0 |

Ca cuối quan trọng vì:

```text
N * (N - 2) - (N - 1) * (N - 1) = -1
```

Hai tích đều rất lớn khi `N = 10^12`, nhưng hiệu chỉ bằng -1. Đây là tình huống dễ mất dấu khi chuyển sang số thực. Số nguyên đủ rộng giữ kết quả chính xác.

Có thể kiểm tra thêm các tính chất, không chỉ một đầu ra cụ thể:

- `dist2(A, B) = dist2(B, A)`.
- `dot(u, v) = dot(v, u)`.
- `cross(u, v) = -cross(v, u)`.
- `orient(A, B, C) = -orient(A, C, B)`.
- Tịnh tiến cả ba điểm bởi cùng một vector không đổi làm giữ nguyên hướng quay.
- Nhân tất cả tọa độ với cùng một số dương k làm dot, cross và dist2 tăng theo `k²`, nếu các phép tính vẫn nằm trong miền an toàn.

## 9. Lỗi thường gặp và cách đọc dấu hiệu từ hệ thống chấm

| Lỗi | Dấu hiệu thường thấy | Cách xử lý |
|---|---|---|
| Viết `A - B` thay cho vector AB | Mọi kết luận trái/phải bị đảo | Cố định quy ước AB = B - A |
| Dùng kiểu tọa độ cho cả tích | Đúng ca nhỏ, sai ca cực trị | Tính chặn trên, mở rộng trước phép nhân |
| Ép kiểu sau phép trừ | Vẫn sai dù kết quả lưu bằng kiểu rộng | Ép một toán hạng trước khi trừ |
| Lấy căn rồi so sánh bằng `==` | Sai ở ranh giới hoặc khoảng cách bằng nhau | So sánh bình phương nếu đầu vào phù hợp |
| Thêm EPS vào mọi phép so sánh | Ca gần thẳng hàng hoặc sắp xếp sai khó đoán | Tách tính chính xác, dung sai và thứ tự sắp xếp |
| Chia nguyên khi tính trung điểm | Mất tọa độ .5 | Giữ tử/mẫu, tọa độ nhân đôi hoặc dùng số thực |
| Chỉ thử điểm phân biệt | Lỗi với vector không hoặc đường suy biến | Thêm điểm trùng và đoạn có độ dài 0 |
| Dùng `long double` để né tràn số nguyên | Mất chính xác trong hiệu của hai tích lớn | Dùng số nguyên đủ rộng cho phép kiểm tra dấu |

`Wrong Answer` không tự chỉ ra đó là lỗi số học. Hãy tạo một ca nhỏ mà bạn tính tay được, một ca cực trị và một ca gần suy biến để phân loại nguyên nhân.

Các hàm nền tảng ở đây có chi phí cố định. Nếu chương trình bị `Time Limit Exceeded`, đừng vội bỏ kiểu rộng hay thay kiểm tra chính xác bằng số thực; trước hết xem số lượng lần gọi và độ phức tạp của thuật toán bao quanh chúng.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Với `A = (-2, 3)`, `B = (4, -1)`, hãy tính AB và `dist2(A, B)`.
2. Với `u = (2, 3)`, `v = (-3, 2)`, hãy tính dot và cross, rồi diễn giải.
3. Mọi tọa độ có độ lớn không quá `10^12`. Có thể lưu tọa độ bằng số nguyên 64 bit không? Có thể tính trực tiếp mọi bình phương khoảng cách bằng kiểu đó không?
4. Tọa độ có tối đa hai chữ số thập phân và độ lớn không quá `10^7`. Sau khi đổi sang đơn vị phần trăm, chặn M mới bằng bao nhiêu? Bình phương khoảng cách lớn nhất theo chặn đã học có vừa số nguyên 64 bit không?
5. Ba điểm nguyên có định thức bằng 1 nhưng mỗi tích trong công thức định thức cỡ `10^24`. Có nên chuyển sang `double` chỉ vì định thức cuối nhỏ không?
6. Vì sao `cross(u, v) = 0` chưa đủ kết luận hai vector khác không cùng hướng?

### Tự đối chiếu

1. `AB = (6, -4)`, `dist2 = 36 + 16 = 52`.
2. `dot = 2*(-3) + 3*2 = 0`; `cross = 2*2 - 3*(-3) = 13`. Hai vector khác không vuông góc, hướng từ u đến v là ngược chiều kim đồng hồ.
3. Tọa độ vừa 64 bit. Chặn bình phương khoảng cách là `8 * 10^24`, không vừa 64 bit có dấu; cần mở rộng trước các phép tính.
4. Nhân với 100 nên `M = 10^9`; chặn `8 * 10^18` vừa 64 bit có dấu. Kết luận này dành cho bình phương khoảng cách, không tự áp dụng cho mọi phép cộng dồn khác.
5. Không. Phải lưu các tích trung gian đủ chính xác; hai tích gần nhau có thể bị làm tròn về cùng một giá trị.
6. Hai vector có thể ngược hướng. Khi cross bằng 0 và cả hai khác không, dấu dương của dot chỉ cùng hướng, dấu âm chỉ ngược hướng.

## 11. Checklist trước khi xây thuật toán hình học

- Đã ghi rõ hệ tọa độ và quy ước `AB = B - A`.
- Đã biết đầu vào là số nguyên chính xác, thập phân hữu hạn hay số thực gần đúng.
- Đã tính chặn của hiệu, tích và tổng trung gian, không chỉ của tọa độ.
- Đã ép kiểu trước phép toán có nguy cơ tràn.
- Đã tách các quyết định hình học chính xác khỏi bước tính kết quả gần đúng.
- Đã xử lý điểm trùng, vector không và cấu hình thẳng hàng.
- Đã giữ comparator sắp xếp đúng yêu cầu, không tùy tiện cài EPS vào đó.
- Đã có ca biên lớn và ca gần suy biến để kiểm tra.

Một biểu diễn tốt không làm thuật toán hình học tự nhiên trở nên đúng, nhưng loại bỏ được nhiều lỗi nền tảng trước khi chúng lan sang lời giải. Trong thi đấu, vài phút chứng minh miền giá trị thường tiết kiệm hơn rất nhiều phút sửa một lỗi chỉ xuất hiện ở ca ẩn.
