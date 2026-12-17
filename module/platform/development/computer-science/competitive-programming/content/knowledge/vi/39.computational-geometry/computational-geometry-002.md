# Sử dụng tích vô hướng, tích có hướng và kiểm tra hướng quay

Trong hình học thi đấu, nhiều bài toán nhìn như cần góc, độ dài hoặc hình vẽ thực ra chỉ cần trả lời một câu hỏi về **dấu**: góc nhọn hay tù, điểm ở bên trái hay bên phải một đường thẳng có hướng, ba điểm có thẳng hàng hay không. Tích vô hướng và tích có hướng giúp trả lời các câu hỏi đó bằng phép cộng, trừ, nhân, thường không cần căn bậc hai hay lượng giác.

Bài này xây dựng hai phép toán từ tọa độ, dùng chúng để kiểm tra hướng quay và vị trí trên đoạn thẳng, rồi cài đặt một lời giải C++17 hoàn chỉnh. Trọng tâm là chọn đúng vectơ, giữ phép tính chính xác và tự tạo được ca kiểm thử trước khi nộp bài.

## 1. Từ điểm đến vectơ

Một điểm A = (xₐ, yₐ) biểu diễn vị trí. Vectơ AB biểu diễn sự dịch chuyển từ A đến B:

~~~text
AB = B − A = (xᵦ − xₐ, yᵦ − yₐ)
~~~

Với u = (uₓ, uᵧ), v = (vₓ, vᵧ):

- u + v = (uₓ + vₓ, uᵧ + vᵧ).
- u − v = (uₓ − vₓ, uᵧ − vᵧ).
- k·u = (k·uₓ, k·uᵧ).
- Bình phương độ dài: |u|² = uₓ² + uᵧ².

Không cần lấy căn nếu chỉ so sánh hai độ dài không âm: |u| < |v| tương đương |u|² < |v|². Việc bỏ căn vừa tiết kiệm phép tính vừa giữ được tính chính xác khi đầu vào nguyên.

**Quy ước tọa độ của bài:** trục x hướng sang phải, trục y hướng lên trên. Nếu đề dùng tọa độ màn hình với y tăng từ trên xuống, ý nghĩa trực quan “trái/phải” hay “thuận/ngược chiều kim đồng hồ” sẽ đảo lại so với quy ước này.

## 2. Tích vô hướng: đo mức độ cùng hướng

### 2.1. Công thức và dấu

Tích vô hướng của hai vectơ là một số:

~~~text
dot(u, v) = uₓ·vₓ + uᵧ·vᵧ
~~~

Nếu cả hai vectơ đều khác vectơ không, gọi θ là góc không vượt quá 180° giữa chúng:

~~~text
dot(u, v) = |u|·|v|·cos(θ)
~~~

Vì |u|·|v| > 0, dấu của tích vô hướng cho biết:

| Điều kiện | Góc giữa hai vectơ khác không |
|---|---|
| dot(u, v) > 0 | Góc nhỏ hơn 90°, có thể bằng 0° |
| dot(u, v) = 0 | Góc vuông, bằng 90° |
| dot(u, v) < 0 | Góc tù hoặc góc bẹt, lớn hơn 90° |

Nếu một vectơ bằng (0, 0), tích vô hướng vẫn bằng 0 nhưng **không thể kết luận có góc vuông**: góc với vectơ không không được xác định.

Ví dụ:

~~~text
u = (3, 1), v = (2, −1): dot = 3·2 + 1·(−1) = 5 > 0
u = (2, 1), v = (1, −2): dot = 2·1 + 1·(−2) = 0
u = (2, 0), v = (−3, 1): dot = −6 < 0
~~~

### 2.2. Muốn xét góc ABC, phải đặt gốc tại B

Góc ABC có đỉnh B, nên hai vectơ phải là BA và BC:

~~~text
u = A − B
v = C − B
~~~

Sau khi loại A = B hoặc C = B, xét dấu dot(u, v) để phân loại góc ABC.

Đừng dùng AB thay BA một cách vô thức. Hai vectơ AB và BA đối nhau, nên đổi AB thành BA sẽ đổi dấu tích vô hướng. Góc giữa hướng di chuyển AB và BC không phải góc trong ABC, dù cùng xuất hiện ở một bộ ba điểm.

### 2.3. Hình chiếu và điểm gần nhất trên đoạn thẳng

Cho đường thẳng đi qua A, B với A ≠ B và điểm P. Đặt:

~~~text
u = B − A
v = P − A
t = dot(v, u) / dot(u, u)
Q = A + t·u
~~~

Q là hình chiếu vuông góc của P lên đường thẳng AB. Mẫu số dot(u, u) chính là |AB|² và dương vì A ≠ B.

Tham số t còn xác định vị trí hình chiếu:

- t < 0: hình chiếu nằm phía ngoài đầu A.
- 0 ≤ t ≤ 1: hình chiếu nằm trên đoạn AB.
- t > 1: hình chiếu nằm phía ngoài đầu B.

Điểm gần P nhất **trên đoạn AB** nhận được bằng cách chặn t về [0, 1]. Nếu A = B, đoạn chỉ có một điểm; trả về A thay vì chia cho 0.

Ví dụ A = (0, 0), B = (4, 0), P = (2, 3):

~~~text
u = (4, 0), v = (2, 3)
dot(v, u) = 8
dot(u, u) = 16
t = 1/2
Q = (2, 0)
~~~

Nếu chỉ cần biết hình chiếu có nằm trong đoạn hay không, chưa cần chia:

~~~text
0 ≤ dot(v, u) ≤ dot(u, u)
~~~

Điều kiện này nói về **hình chiếu** của P. Nó không khẳng định P nằm trên đoạn; ví dụ P = (2, 3) ở trên vẫn không thuộc AB.

Khi thực sự tính t bằng C++, hãy chuyển sang `long double` trước phép chia. Chia hai số nguyên trước rồi mới ép kiểu sẽ làm mất phần thập phân.

## 3. Tích có hướng trong mặt phẳng: đo phía và diện tích

### 3.1. Công thức

Trong mặt phẳng, ta thường gọi đại lượng vô hướng sau là tích có hướng:

~~~text
cross(u, v) = uₓ·vᵧ − uᵧ·vₓ
~~~

Nó là thành phần theo trục z của tích có hướng khi coi u, v là vectơ ba chiều có tọa độ z bằng 0.

Với quy ước trục y hướng lên:

| Điều kiện | Ý nghĩa |
|---|---|
| cross(u, v) > 0 | v nằm về phía ngược chiều kim đồng hồ so với u, xét góc có hướng nhỏ hơn 180° |
| cross(u, v) < 0 | v nằm về phía thuận chiều kim đồng hồ so với u, xét góc có hướng nhỏ hơn 180° |
| cross(u, v) = 0 | u, v song song, đối hướng hoặc có ít nhất một vectơ không |

Các tính chất hữu ích:

~~~text
cross(u, v) = −cross(v, u)
cross(u, u) = 0
cross(u, v + w) = cross(u, v) + cross(u, w)
~~~

Thứ tự hai đối số rất quan trọng. Đổi chỗ chúng làm đổi dấu, không giống tích vô hướng: dot(u, v) = dot(v, u).

### 3.2. Liên hệ với diện tích

Độ lớn |cross(u, v)| bằng diện tích hình bình hành tạo bởi u, v. Do đó với ba điểm A, B, C:

~~~text
Diện tích tam giác ABC = |cross(B − A, C − A)| / 2
~~~

Nếu tọa độ nguyên, tích có hướng nguyên, nhưng diện tích có thể kết thúc bằng 0,5. Khi đề chỉ yêu cầu so sánh diện tích, kiểm tra tam giác suy biến hoặc tìm tam giác lớn nhất, có thể giữ **hai lần diện tích** để khỏi dùng số thực.

Ví dụ A = (0, 0), B = (4, 0), C = (2, 3):

~~~text
AB = (4, 0)
AC = (2, 3)
cross(AB, AC) = 4·3 − 0·2 = 12
Diện tích = 12 / 2 = 6
~~~

Tích có hướng bằng 0 có nghĩa diện tích bằng 0: ba điểm thẳng hàng hoặc có điểm trùng nhau.

## 4. Kiểm tra hướng quay của ba điểm

Định nghĩa giá trị hướng quay:

~~~text
orientValue(A, B, C) = cross(B − A, C − A)
~~~

Dấu của giá trị này quyết định:

| Dấu | Vị trí C so với đường thẳng có hướng A → B | Khi đi A → B → C |
|---|---|---|
| Dương | Bên trái | Rẽ trái |
| Âm | Bên phải | Rẽ phải |
| Bằng 0 | Thẳng hàng, nếu A ≠ B | Không có hướng quay trái/phải rõ ràng |

Khi A = B, đường thẳng có hướng A → B không xác định. Công thức vẫn trả về 0, nhưng đó là trường hợp suy biến, không phải một đường thẳng hợp lệ để phân chia hai phía.

### 4.1. Vì sao có thể dùng chung gốc A?

Hướng chuyển động tại B được biểu diễn bằng AB và BC. Tuy nhiên:

~~~text
BC = AC − AB

cross(AB, BC)
= cross(AB, AC − AB)
= cross(AB, AC) − cross(AB, AB)
= cross(AB, AC)
~~~

Vì vậy `cross(B − A, C − B)` và `cross(B − A, C − A)` cho cùng kết quả. Dạng thứ hai thường được dùng vì thể hiện rõ hai vectơ chung gốc A.

Ví dụ với A = (0, 0), B = (4, 0):

| C | orientValue(A, B, C) | Kết luận |
|---|---:|---|
| (2, 3) | 12 | Bên trái, rẽ trái |
| (2, −3) | −12 | Bên phải, rẽ phải |
| (7, 0) | 0 | Thẳng hàng |
| (2, 0) | 0 | Thẳng hàng |
| (4, 0) | 0 | C trùng B |

Hai dòng (7, 0) và (2, 0) cho thấy: **thẳng hàng không có nghĩa nằm trên đoạn thẳng**.

### 4.2. Những phép đổi thứ tự nên tự kiểm tra

Với D = orientValue(A, B, C):

~~~text
orientValue(B, A, C) = −D
orientValue(A, C, B) = −D
orientValue(B, C, A) = D
orientValue(C, A, B) = D
~~~

Đổi chỗ hai điểm đảo dấu; dịch vòng ba điểm giữ dấu. Đây là các tính chất rất tốt để phát hiện lỗi thứ tự đối số khi viết thư viện hình học.

## 5. Kết hợp hai phép toán để kiểm tra điểm thuộc đoạn

Điểm P thuộc đoạn đóng AB khi thỏa cả hai điều kiện:

1. A, B, P thẳng hàng.
2. P không nằm ngoài hai đầu đoạn.

Điều kiện thứ nhất dùng tích có hướng:

~~~text
cross(B − A, P − A) = 0
~~~

Điều kiện thứ hai có thể dùng tích vô hướng:

~~~text
dot(P − A, P − B) ≤ 0
~~~

Nếu A ≠ B và P đã thẳng hàng với AB, viết P = A + t·(B − A). Khi đó:

~~~text
P − A = t·(B − A)
P − B = (t − 1)·(B − A)

dot(P − A, P − B) = t·(t − 1)·|B − A|²
~~~

Vì |B − A|² > 0, tích này không dương đúng khi 0 ≤ t ≤ 1. Đó chính là đoạn đóng AB, bao gồm cả hai đầu.

Nếu A = B, biểu thức dot(P − A, P − B) trở thành |P − A|². Nó không dương chỉ khi P = A. Vì vậy phép kiểm tra kết hợp này cũng xử lý được đoạn suy biến.

Ví dụ A = (0, 0), B = (4, 0):

| P | cross(AB, AP) | dot(P − A, P − B) | Thuộc đoạn? |
|---|---:|---:|---|
| (2, 0) | 0 | −4 | Có |
| (0, 0) | 0 | 0 | Có, đầu A |
| (4, 0) | 0 | 0 | Có, đầu B |
| (7, 0) | 0 | 21 | Không |
| (2, 3) | 12 | 5 | Không |

Không được dùng riêng dấu của tích vô hướng. Chẳng hạn P = (2, 1) cho dot = −3 nhưng không nằm trên đường thẳng AB.

Một cách tương đương sau khi kiểm tra thẳng hàng là kiểm tra hộp bao:

~~~text
min(A.x, B.x) ≤ P.x ≤ max(A.x, B.x)
và
min(A.y, B.y) ≤ P.y ≤ max(A.y, B.y)
~~~

Cách hộp bao tránh thêm phép nhân; cách tích vô hướng làm nổi bật mối liên hệ giữa hai công cụ hình học. Cả hai đều có độ phức tạp O(1).

## 6. Chọn kiểu số từ ràng buộc

Phép toán hình học đúng về công thức vẫn có thể sai vì tràn số. Hãy đọc giới hạn tọa độ trước khi chọn kiểu dữ liệu.

Nếu |x|, |y| ≤ M:

- Mỗi thành phần của hiệu hai điểm có độ lớn không quá 2M.
- Mỗi tích hai thành phần có độ lớn không quá 4M².
- Một chặn trên an toàn cho độ lớn của dot hoặc cross hai vectơ hiệu là 8M².

Với M = 10⁹, chặn này là 8·10¹⁸: gần giới hạn số nguyên có dấu 64 bit, khoảng 9,22·10¹⁸. `int` 32 bit rõ ràng không đủ. Khi ràng buộc tăng, `long long` cũng có thể không đủ.

Trong GNU C++17, `__int128` là lựa chọn thuận tiện cho giá trị trung gian. Đây là phần mở rộng của trình biên dịch, không phải kiểu bắt buộc của chuẩn C++17; hãy kiểm tra môi trường chấm có hỗ trợ hay không.

### 6.1. Ép kiểu trước khi phép tính có thể tràn

Cách sau không cứu được phép nhân đã tràn:

~~~cpp
__int128 d = (__int128)(ux * vy); // Sai nếu ux * vy đã tràn long long.
~~~

Phải chuyển kiểu trước phép nhân:

~~~cpp
__int128 d = (__int128)ux * vy;
~~~

Tương tự, nếu phép trừ tọa độ có thể vượt kiểu lưu trữ, hãy chuyển kiểu trước phép trừ. Bộ mã bên dưới lưu thành phần vectơ bằng `__int128`, nên phép trừ và phép nhân đều được thực hiện ở kiểu rộng.

Dùng kiểu rộng không thay thế việc phân tích giới hạn: `__int128` vẫn hữu hạn. Với ràng buộc |x|, |y| ≤ 10⁹ của bài thực hành dưới đây, nó dư an toàn.

### 6.2. Đừng nhân hai giá trị hướng quay chỉ để so dấu

Khi kiểm tra hai giá trị a, b có trái dấu hay không, viết:

~~~cpp
(a < 0 && b > 0) || (a > 0 && b < 0)
~~~

Không cần dùng `a * b < 0`. Hai giá trị riêng lẻ có thể vừa kiểu số trong khi tích của chúng lại tràn. Nếu đã rút dấu về −1, 0, 1 thì việc so sánh càng đơn giản.

### 6.3. Khi đầu vào là số thực

Với tọa độ thực, sai số làm phép so sánh trực tiếp `cross == 0` dễ không ổn định. Có thể dùng ngưỡng sai số phù hợp với đề, nhưng không có một EPS cố định đúng cho mọi thang tọa độ:

- Dot và cross có đơn vị bình phương độ dài, không cùng thang với tọa độ.
- Ngưỡng nên xét cả độ lớn dữ liệu và độ chính xác đề yêu cầu.
- `long double` có thể giảm sai số nhưng không bảo đảm dấu đúng cho mọi trường hợp gần thẳng hàng.
- Với đầu vào nguyên và phép tính nguyên còn an toàn, hãy dùng kiểm tra chính xác, không thêm EPS.

Nếu đề đòi phân loại chính xác các trường hợp gần suy biến bằng tọa độ thực, cần kỹ thuật xác định dấu bền vững hơn thay vì tùy ý tăng EPS.

## 7. Bài thực hành có lời giải C++17

### 7.1. Đề bài

Có q truy vấn. Mỗi truy vấn cho ba điểm nguyên A, B, P. Bảo đảm A ≠ B và mọi tọa độ thuộc [−10⁹, 10⁹].

Hãy in một trong bốn kết quả:

- `LEFT`: P nằm bên trái đường thẳng có hướng A → B.
- `RIGHT`: P nằm bên phải đường thẳng có hướng A → B.
- `ON_SEGMENT`: P nằm trên đoạn đóng AB.
- `ON_LINE`: P nằm trên đường thẳng AB nhưng ngoài đoạn AB.

**Đầu vào:** dòng đầu là q, với 1 ≤ q ≤ 200 000. Mỗi dòng sau chứa sáu số nguyên: Ax Ay Bx By Px Py.

**Đầu ra:** q dòng, mỗi dòng là kết quả của một truy vấn.

~~~text
Input
6
0 0 4 0 2 3
0 0 4 0 2 -3
0 0 4 0 2 0
0 0 4 0 7 0
0 0 4 0 0 0
4 0 0 0 2 3

Output
LEFT
RIGHT
ON_SEGMENT
ON_LINE
ON_SEGMENT
RIGHT
~~~

Truy vấn cuối đổi hướng đường thẳng so với truy vấn đầu nên trái/phải đổi chỗ.

### 7.2. Phân tích

Với mỗi truy vấn:

1. Tính d = cross(B − A, P − A).
2. Nếu d > 0, trả về LEFT; nếu d < 0, trả về RIGHT.
3. Nếu d = 0, dùng dot(P − A, P − B) ≤ 0 để phân biệt ON_SEGMENT và ON_LINE.

Tính đúng của hai nhánh đầu đến từ dấu của tích có hướng. Trong nhánh d = 0, ba điểm đã thẳng hàng, nên chứng minh ở mục 5 bảo đảm phép kiểm tra tích vô hướng phân biệt đúng đoạn và phần kéo dài.

Mỗi truy vấn dùng số phép toán cố định, nên thời gian O(q) và bộ nhớ phụ O(1) nếu đọc, xử lý, in lần lượt. Không cần lưu toàn bộ các điểm, không cần dựng đường thẳng theo hệ số góc và không cần hàm lượng giác.

### 7.3. Cài đặt hoàn chỉnh

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using i128 = __int128_t;

struct Point {
    i64 x, y;
};

struct Vec {
    i128 x, y;
};

// Vectơ có hướng từ a đến b.
Vec vectorFrom(Point a, Point b) {
    return {
        static_cast<i128>(b.x) - static_cast<i128>(a.x),
        static_cast<i128>(b.y) - static_cast<i128>(a.y)
    };
}

i128 dot(Vec u, Vec v) {
    return u.x * v.x + u.y * v.y;
}

i128 cross(Vec u, Vec v) {
    return u.x * v.y - u.y * v.x;
}

// +1: trái; -1: phải; 0: thẳng hàng hoặc suy biến.
int orientation(Point a, Point b, Point c) {
    i128 d = cross(vectorFrom(a, b), vectorFrom(a, c));
    if (d > 0) return 1;
    if (d < 0) return -1;
    return 0;
}

// Đoạn đóng, bao gồm hai đầu; hoạt động cả khi a = b.
bool onSegment(Point a, Point b, Point p) {
    if (orientation(a, b, p) != 0) return false;
    return dot(vectorFrom(a, p), vectorFrom(b, p)) <= 0;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;

    while (q--) {
        Point a, b, p;
        cin >> a.x >> a.y >> b.x >> b.y >> p.x >> p.y;

        // Đề bảo đảm a khác b.
        int side = orientation(a, b, p);
        if (side > 0) {
            cout << "LEFT\n";
        } else if (side < 0) {
            cout << "RIGHT\n";
        } else if (onSegment(a, b, p)) {
            cout << "ON_SEGMENT\n";
        } else {
            cout << "ON_LINE\n";
        }
    }
}
~~~

Trong `onSegment`, hai vectơ là P − A và P − B, đúng như công thức. Nếu viết vectơ thứ hai thành B − P, dấu tích vô hướng sẽ đảo và điều kiện phải thay đổi.

Hàm `onSegment` tự kiểm tra thẳng hàng nên dùng độc lập được. Chương trình chính có tính lại orientation trong nhánh thẳng hàng, nhưng vẫn O(1) mỗi truy vấn. Khi cần giảm hằng số, có thể dùng trực tiếp phép dot trong nhánh đó.

## 8. Tự kiểm thử thay vì chỉ tin hình vẽ

### 8.1. Các nhóm ca biên

Trước khi nộp, hãy tự tạo ít nhất các nhóm sau:

| Nhóm | Ví dụ hoặc mục tiêu |
|---|---|
| Đường ngang | A = (0, 0), B = (4, 0), P ở trên và dưới |
| Đường dọc | A = (0, 0), B = (0, 4), P = (−1, 2) phải cho LEFT |
| Đường chéo | Không chỉ kiểm tra các trường hợp có thành phần bằng 0 |
| Điểm nằm giữa | A = (−3, −3), B = (3, 3), P = (0, 0) |
| Đầu mút | P = A hoặc P = B, phải thuộc đoạn đóng |
| Ngoài đoạn | Thẳng hàng nhưng nằm ngoài A hoặc ngoài B |
| Tọa độ âm | Phát hiện giả định sai rằng tọa độ luôn không âm |
| Đảo A và B | LEFT và RIGHT phải đổi chỗ; thuộc đoạn không đổi |
| Giá trị lớn | Tọa độ sát ±10⁹ để bắt lỗi kiểu số |
| Đoạn suy biến | Với hàm onSegment độc lập, A = B: chỉ nhận P = A |

Ví dụ lớn:

~~~text
A = (−10⁹, −10⁹)
B = ( 10⁹, −10⁹)
P = (−10⁹,  10⁹)

AB = (2·10⁹, 0)
AP = (0, 2·10⁹)
cross = 4·10¹⁸ > 0
~~~

Kết quả phải là LEFT. Một lời giải dùng `int` cho phép nhân sẽ sai ngay cả khi các tọa độ đầu vào vẫn đọc vừa `int`.

### 8.2. Kiểm thử bằng tính chất

Ngoài các đáp án tính tay, có thể tự sinh dữ liệu nhỏ và kiểm tra:

- dot(u, v) = dot(v, u).
- cross(u, v) = −cross(v, u).
- orient(A, B, C) = −orient(B, A, C).
- onSegment(A, B, P) = onSegment(B, A, P).
- Cộng cùng một vectơ dịch chuyển vào A, B, C không đổi hướng quay.
- Nhân mọi tọa độ với cùng số dương không đổi dấu hướng quay.
- Phản xạ mọi điểm qua trục x đảo dấu hướng quay.

Những phép biến đổi này giúp tìm lỗi mà không cần biết trước đáp án của mọi bộ điểm.

## 9. Nhận diện công cụ trong bài toán lớn hơn

| Dấu hiệu trong đề | Công cụ nên nghĩ tới |
|---|---|
| Góc nhọn, vuông, tù | Dấu dot của hai vectơ khác vectơ không, đặt chung gốc; xét riêng góc 0° và 180° nếu cần |
| Góc tại đỉnh B | Tạo BA và BC trước khi tính dot |
| Hình chiếu, vị trí gần đầu đoạn nào | Dot và tham số t |
| Điểm ở trái/phải đường có hướng | Dấu cross(B − A, P − A) |
| Ba điểm thẳng hàng | Cross bằng 0, có xét suy biến |
| Diện tích tam giác | Trị tuyệt đối cross chia 2 |
| Điểm nằm trên đoạn | Cross bằng 0 và dot không dương, hoặc kiểm tra hộp bao |
| Duy trì các lượt rẽ trong bao lồi | Dấu orientation; quy tắc giữ/bỏ điểm thẳng hàng tùy yêu cầu |

Với giao hai đoạn thẳng, dấu hướng quay là thành phần quan trọng nhưng không phải toàn bộ lời giải. Trường hợp giao ở đầu mút hoặc chồng lên nhau cần xử lý thẳng hàng và thuộc đoạn; chỉ kiểm tra hai cặp dấu trái nhau sẽ bỏ sót các trường hợp đó.

## 10. Bài tập tự luyện và phần tự đối chiếu

### Đề tự luyện

1. Cho A = (1, 1), B = (5, 2), C = (3, 5). Tính AB, AC, dot(AB, AC), cross(AB, AC), hướng quay và diện tích tam giác.
2. Cho A = (0, 0), B = (4, 0), C = (2, 3). So sánh dấu dot(AB, BC) với dot(BA, BC). Dấu nào dùng để xét góc ABC?
3. Cho A = (1, 1), B = (5, 3), P = (3, 4). Tính tham số hình chiếu t và tọa độ Q trên đường thẳng AB. Q có thuộc đoạn không?
4. Cho A = (2, 2), B = (2, 2). Hàm onSegment phải trả về gì với P = (2, 2) và P = (2, 3)?
5. Với A = (−2, 1), B = (2, 3), xét P = (0, 2), R = (4, 4), S = (0, 3). Phân loại mỗi điểm theo bốn nhãn của bài thực hành.

### Tự đối chiếu sau khi làm

1. AB = (4, 1), AC = (2, 4). Dot = 12; cross = 14 > 0, rẽ trái; diện tích bằng 7.
2. BC = (−2, 3). Dot(AB, BC) = −8, còn dot(BA, BC) = 8. Góc ABC dùng BA và BC, nên là góc nhọn.
3. AB = (4, 2), AP = (2, 3). Tử số bằng 14, mẫu số bằng 20, t = 0,7. Q = (3,8; 2,4), thuộc đoạn vì 0 ≤ t ≤ 1. Dấu chấm phẩy trong cặp này phân tách hai tọa độ có phần thập phân.
4. Lần lượt true và false. Với A = B, điều kiện dot trở thành bình phương khoảng cách từ P đến A không dương.
5. P: ON_SEGMENT. R: ON_LINE vì R = A + 1,5·AB. S: LEFT vì cross(AB, AS) = 4 > 0.

## Ghi nhớ khi thi đấu

- Chọn vectơ theo **đỉnh góc** hoặc **hướng đường thẳng**, không theo thói quen viết tên điểm.
- Dot trả lời về góc và hình chiếu; cross trả lời về phía, hướng quay và diện tích.
- Cross bằng 0 chưa đủ để kết luận một điểm thuộc đoạn.
- Loại hoặc định nghĩa rõ trường hợp vectơ không, điểm trùng và đoạn suy biến.
- Phân tích giới hạn trước phép trừ, phép nhân và phép cộng trung gian.
- Khi chỉ cần dấu hoặc so sánh, đừng tính góc, căn hay phép chia không cần thiết.
