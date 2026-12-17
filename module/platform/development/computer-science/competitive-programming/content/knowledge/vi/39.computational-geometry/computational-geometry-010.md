# Kiểm soát tràn số nguyên, epsilon và sai số hình học

Trong hình học tính toán, một phép tính sai dấu có thể làm hỏng toàn bộ thuật toán: bao lồi loại nhầm điểm, hai đoạn thẳng bị kết luận không giao nhau, hoặc phép chia tạo ra tọa độ giao điểm rất lớn. Chọn đúng thuật toán chưa đủ; ta còn phải chọn đúng cách biểu diễn số và cách đưa ra quyết định.

Bài này tập trung vào ba việc trong lập trình thi đấu:

- Chứng minh các phép tính trung gian không tràn số.
- Phân biệt quyết định hình học chính xác với so sánh có dung sai.
- Thiết kế và kiểm thử lời giải phù hợp với giới hạn thời gian, bộ nhớ và quy tắc sai số của hệ thống chấm.

## 1. Tách “quyết định” khỏi “tính tọa độ”

Một **phép kiểm tra hình học** (predicate) thường chỉ trả về một trong vài khả năng:

- Ba điểm rẽ trái, rẽ phải hay thẳng hàng?
- Hai đoạn thẳng có giao nhau không?
- Điểm nằm trong, ngoài hay trên đường tròn?

Một **phép dựng hình** (construction) tạo ra giá trị mới, chẳng hạn tọa độ giao điểm hoặc tâm đường tròn.

Sự phân biệt này quyết định cách dùng số:

| Nhiệm vụ | Cách ưu tiên |
|---|---|
| Kiểm tra hướng với tọa độ nguyên | Tích có hướng bằng kiểu nguyên đủ rộng |
| Kiểm tra điểm nguyên nằm trong đường tròn nguyên | So sánh khoảng cách bình phương và bán kính bình phương |
| Kiểm tra hai đoạn nguyên có giao nhau | Dùng dấu hướng và hộp bao; không cần dựng giao điểm |
| Tính độ dài hoặc tọa độ giao điểm thực | Dùng số thực, phân tích sai số và trường hợp suy biến |
| Dữ liệu thập phân có số chữ số cố định | Cân nhắc đổi chính xác sang số nguyên theo đơn vị nhỏ nhất |

Nguyên tắc quan trọng: **đừng đưa số thực vào một quyết định có thể thực hiện chính xác bằng số nguyên**. Việc in kết quả có số thập phân không có nghĩa mọi bước trước đó đều phải dùng số thực.

## 2. Tính cận trước khi chọn kiểu số

### 2.1. Tích có hướng của ba điểm

Với ba điểm A, B, C, đặt:

- u = B − A;
- v = C − A;
- D = u.x × v.y − u.y × v.x.

Khi dùng hệ tọa độ Descartes thông thường, trục y hướng lên:

- D > 0: A → B → C rẽ trái;
- D < 0: rẽ phải;
- D = 0: ba điểm thẳng hàng.

Giả sử mọi tọa độ có trị tuyệt đối không quá M. Khi đó:

| Biểu thức | Cận trị tuyệt đối bảo thủ |
|---|---:|
| Một tọa độ | M |
| Hiệu hai tọa độ | 2M |
| Tích của hai hiệu | 4M² |
| Hiệu hai tích trong D | 8M² |
| Bình phương khoảng cách giữa hai điểm | 8M² |

Cận 8M² đủ để chọn kiểu, không nhất thiết là cận chặt nhất của từng cấu hình.

Các kiểu số có dấu thường gặp:

- Số nguyên 32 bit: tối đa khoảng 2,147 × 10⁹.
- Số nguyên 64 bit: tối đa khoảng 9,223 × 10¹⁸.
- `__int128` có dấu: tối đa khoảng 1,701 × 10³⁸, trên trình biên dịch hỗ trợ kiểu mở rộng này.

Ví dụ:

- M = 10⁹: cận 8 × 10¹⁸ còn nằm trong số nguyên 64 bit có dấu, nhưng không còn nhiều khoảng dự phòng.
- M = 10¹²: cận 8 × 10²⁴ vượt 64 bit; `__int128` phù hợp cho các biểu thức bậc hai nói trên.
- Tọa độ thuộc toàn bộ miền 64 bit: không được kết luận ngay rằng `__int128` luôn đủ. Hiệu tọa độ và các tích có thể lớn hơn nhiều.

Mỗi lần công thức thay đổi, phải tính lại cận. Chứng minh “tích có hướng vừa 128 bit” không tự động chứng minh “bình phương tích có hướng cũng vừa 128 bit”.

### 2.2. Cận của tổng cũng quan trọng

Diện tích có hướng gấp đôi của đa giác được tính bởi:

S₂ = tổng của (xᵢ × yᵢ₊₁ − yᵢ × xᵢ₊₁), với chỉ số vòng tròn.

Nếu có n đỉnh và |xᵢ|, |yᵢ| ≤ M, một cận đơn giản cho tổng trị tuyệt đối các hạng là 2nM².

Với n = 200 000 và M = 10⁹, cận này là 4 × 10²³. Vì vậy, chỉ kiểm tra từng tích vừa 64 bit là chưa đủ để chọn kiểu cho biến cộng dồn. Ngay cả khi có một cận hình học chặt hơn cho kết quả cuối, vẫn phải bảo đảm mọi tổng trung gian của cách cài đặt cũng an toàn.

### 2.3. Ép kiểu trước phép toán có thể tràn

Đoạn sau không an toàn nếu `x` và `y` là `int` lớn:

```cpp
long long p = x * y;  // Nhân trong kiểu int, rồi mới gán.
```

Cách đúng:

```cpp
long long p = 1LL * x * y;
```

Tương tự, nếu tọa độ là `long long`:

```cpp
using i128 = __int128;

i128 dx = (i128)b.x - a.x;       // Ép kiểu trước phép trừ.
i128 dy = (i128)c.y - a.y;
i128 product = dx * dy;
```

Không viết `(i128)(b.x - a.x)` khi chính phép trừ có nguy cơ tràn. Đến lúc ép kiểu thì giá trị đã sai.

Trong C++, tràn số nguyên có dấu là hành vi không được định nghĩa. Không dựa vào giả định “nó chỉ quay vòng rồi vẫn so sánh được”. Cũng không đổi tùy tiện sang `unsigned`: dấu âm có ý nghĩa thiết yếu trong phép kiểm tra hướng.

### 2.4. Chỉ cần dấu, đừng nhân hai định thức lớn

Một kiểm tra giao đoạn thường cần biết hai điểm có nằm khác phía một đường thẳng không. Nếu `d1` và `d2` là hai tích có hướng, cách này nguy hiểm:

```cpp
// Có thể tràn dù d1 và d2 riêng lẻ đều biểu diễn được.
bool opposite = d1 * d2 < 0;
```

Hãy đổi từng định thức thành −1, 0 hoặc 1, rồi so sánh dấu. Như vậy không phát sinh một phép nhân có độ lớn bậc bốn theo tọa độ.

## 3. Một mẫu quyết định chính xác: hai đoạn thẳng giao nhau

### 3.1. Bài toán và quy ước

Cho hai đoạn đóng AB và CD có tọa độ nguyên. Hãy xác định chúng có ít nhất một điểm chung hay không.

Trong bài này:

- Chạm đầu mút được tính là giao.
- Chồng lên nhau một phần được tính là giao.
- Một đoạn có thể suy biến thành một điểm.
- Mọi tọa độ có trị tuyệt đối không quá 10⁹.

Với quy ước khác, chẳng hạn chỉ tính giao tại phần trong của cả hai đoạn, không được dùng nguyên điều kiện này.

### 3.2. Điều kiện

Tính bốn hướng:

- o₁ = hướng(A, B, C);
- o₂ = hướng(A, B, D);
- o₃ = hướng(C, D, A);
- o₄ = hướng(C, D, B).

Có hai nhóm trường hợp:

1. Một hướng bằng 0 và điểm tương ứng nằm trong hộp bao của đoạn kia: hai đoạn giao nhau.
2. Không thuộc trường hợp trên, o₁ và o₂ trái dấu, đồng thời o₃ và o₄ trái dấu: hai đoạn cắt nhau tại phần trong.

Điểm P nằm trên đoạn AB khi đồng thời:

- A, B, P thẳng hàng;
- min(A.x, B.x) ≤ P.x ≤ max(A.x, B.x);
- min(A.y, B.y) ≤ P.y ≤ max(A.y, B.y).

Chỉ kiểm tra thẳng hàng là chưa đủ vì P có thể nằm trên đường thẳng nhưng ngoài đoạn.

### 3.3. Cài đặt hoàn chỉnh GNU C++17

Đầu vào gồm t, sau đó mỗi dòng có tám số nguyên: Ax Ay Bx By Cx Cy Dx Dy. In `YES` hoặc `NO` cho từng trường hợp.

```cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using i128 = __int128;  // Kiểu mở rộng được GNU C++ hỗ trợ.

struct Point {
    i64 x, y;
};

i128 cross(const Point& a, const Point& b, const Point& c) {
    i128 ux = (i128)b.x - a.x;
    i128 uy = (i128)b.y - a.y;
    i128 vx = (i128)c.x - a.x;
    i128 vy = (i128)c.y - a.y;
    return ux * vy - uy * vx;
}

int orientation(const Point& a, const Point& b, const Point& c) {
    i128 value = cross(a, b, c);
    return (value > 0) - (value < 0);
}

bool onSegment(const Point& a, const Point& b, const Point& p) {
    return orientation(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}

bool intersects(const Point& a, const Point& b,
                const Point& c, const Point& d) {
    int o1 = orientation(a, b, c);
    int o2 = orientation(a, b, d);
    int o3 = orientation(c, d, a);
    int o4 = orientation(c, d, b);

    if (o1 == 0 && onSegment(a, b, c)) return true;
    if (o2 == 0 && onSegment(a, b, d)) return true;
    if (o3 == 0 && onSegment(c, d, a)) return true;
    if (o4 == 0 && onSegment(c, d, b)) return true;

    return o1 * o2 < 0 && o3 * o4 < 0;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int t;
    cin >> t;

    while (t--) {
        Point a, b, c, d;
        cin >> a.x >> a.y >> b.x >> b.y
            >> c.x >> c.y >> d.x >> d.y;
        cout << (intersects(a, b, c, d) ? "YES\n" : "NO\n");
    }
}
```

Ở dòng cuối của `intersects`, phép nhân chỉ diễn ra trên các giá trị thuộc {−1, 0, 1}, không phải trên hai định thức lớn.

**Vì sao đúng?** Nếu một đầu mút nằm trên đoạn kia thì chắc chắn có điểm chung. Sau khi loại các trường hợp đó, giao nhau chỉ có thể là một giao cắt thực sự: mỗi đoạn đi từ một phía sang phía đối diện của đường thẳng chứa đoạn kia. Hai cặp hướng trái dấu biểu diễn đúng điều kiện này. Nếu các đoạn thẳng hàng, mọi hướng bằng 0; kiểm tra nằm trên đoạn xử lý phần chồng nhau, còn hai đoạn tách rời sẽ trả về `false`. Hộp bao cũng xử lý đúng đoạn dài bằng 0.

Mỗi trường hợp dùng số lượng phép tính cố định: O(1) thời gian và O(1) bộ nhớ phụ. Với t trường hợp, tổng thời gian là O(t). Không có phép chia, căn bậc hai hay epsilon.

## 4. Vì sao số thực vẫn có thể sai dù không tràn?

Số thực dấu phẩy động biểu diễn một tập hữu hạn giá trị. Với `double` IEEE 754 thông dụng, độ chính xác tương đối vào khoảng 15–16 chữ số thập phân, không phải một số chữ số cố định sau dấu phẩy.

Điều đó dẫn đến hai vấn đề khác nhau.

### 4.1. Khoảng cách giữa các số biểu diễn được tăng theo độ lớn

Gần 1, rất nhiều giá trị gần nhau có thể phân biệt được. Gần 10¹⁶, khoảng cách giữa hai giá trị `double` liên tiếp vào khoảng 2. Một mức dịch chuyển nhỏ có thể biến mất ngay từ lúc đọc hoặc lưu dữ liệu.

Nếu giá trị cần phân biệt đã bị làm tròn thành cùng một số, thêm epsilon sau đó không thể khôi phục thông tin.

### 4.2. Trừ hai tích gần bằng nhau dễ làm mất dấu

Xét các điểm nguyên:

- A = (0, 0);
- B = (10⁹, 10⁹ − 1);
- C = (10⁹ − 1, 10⁹ − 2).

Tích có hướng chính xác là:

D = 10⁹ × (10⁹ − 2) − (10⁹ − 1)² = −1.

Hai tích có độ lớn gần 10¹⁸ nhưng chênh nhau đúng 1. Ở độ lớn này, `double` không phân biệt được hai tích sau khi làm tròn theo cách tính thông thường; phép trừ có thể cho 0 thay vì −1.

Đây không phải vấn đề “epsilon chưa đủ lớn”. Dữ liệu nguyên cho phép tính dấu chính xác bằng kiểu nguyên rộng, và đó mới là cách giải quyết phù hợp.

Một biểu thức có thể mất độ chính xác nghiêm trọng khi kết quả rất nhỏ so với các hạng tham gia tính toán. Trường hợp gần thẳng hàng, gần song song và gần tiếp xúc vì vậy cần được kiểm tra riêng.

## 5. Epsilon phải gắn với đại lượng và ý nghĩa bài toán

Epsilon là một ngưỡng dung sai, không phải phép chữa mọi lỗi số học.

Trước khi dùng, hãy xác định mình đang xử lý:

1. **Sai số làm tròn của phép tính**: giá trị toán học là xác định, nhưng máy biểu diễn gần đúng.
2. **Dung sai của mô hình**: đề bài hoặc ứng dụng chấp nhận xem các điểm cách nhau rất gần là trùng nhau.
3. **Sai số đầu ra của hệ thống chấm**: kết quả được chấp nhận trong một khoảng nhất định.

Ba thứ này liên quan nhưng không đồng nhất. Hệ thống chấm chấp nhận sai số 10⁻⁶ không có nghĩa mọi phép so sánh nội bộ đều được phép coi chênh lệch 10⁻⁶ là bằng nhau.

### 5.1. So sánh vô hướng: tuyệt đối và tương đối

Một kiểm tra gần bằng thường có dạng:

|a − b| ≤ epsAbs + epsRel × max(|a|, |b|).

- `epsAbs` bảo vệ vùng gần 0.
- `epsRel` làm ngưỡng thay đổi theo độ lớn.
- Các ngưỡng phải được chọn theo ràng buộc và yêu cầu chính xác, không sao chép máy móc.

```cpp
bool almostEqual(long double a, long double b,
                 long double epsAbs, long double epsRel) {
    long double scale = max(fabsl(a), fabsl(b));
    return fabsl(a - b) <= epsAbs + epsRel * scale;
}
```

Hàm này giả sử đầu vào hữu hạn và các phép tính trong nó không tràn miền số thực. Nó là một quy tắc so sánh có dung sai, **không phải chứng minh hai giá trị toán học bằng nhau** và không thay thế được một predicate chính xác.

Ví dụ, với epsAbs = 10⁻⁹ và epsRel = 10⁻¹²:

- Gần 0, ngưỡng chủ yếu là 10⁻⁹.
- Gần 10⁹, ngưỡng xấp xỉ 10⁻³.

Nếu bài toán cần phân biệt chênh lệch 10⁻⁴ ở độ lớn 10⁹, cặp ngưỡng này không phù hợp.

### 5.2. Định thức không có cùng đơn vị với khoảng cách

Với tọa độ đo bằng đơn vị độ dài, tích có hướng có đơn vị độ dài bình phương. Do đó, điều kiện:

```text
|cross(B − A, P − A)| <= 1e-9
```

không thể được hiểu là “P cách đường thẳng AB không quá 10⁻⁹ đơn vị”.

Với A khác B, khoảng cách từ P đến đường thẳng AB là:

distance = |cross(B − A, P − A)| / |B − A|.

Muốn cho phép khoảng cách tối đa epsLength, điều kiện hình học tương ứng là:

|cross(B − A, P − A)| ≤ epsLength × |B − A|.

Ví dụ với epsLength = 10⁻⁶:

- Đường tham chiếu dài 1: ngưỡng của tích có hướng là 10⁻⁶.
- Đường tham chiếu dài 10⁹: ngưỡng của tích có hướng là 10³.

Hai ngưỡng khác nhau nhưng cùng biểu diễn một dung sai khoảng cách.

Nếu A = B, không tồn tại đường thẳng AB duy nhất và không được chia cho 0. Phải chuyển sang kiểm tra khoảng cách tới điểm A hoặc xử lý đúng trường hợp suy biến mà đề yêu cầu. Chỉ coi hai điểm “gần trùng” là trùng khi quy ước dung sai của bài cho phép.

### 5.3. Kiểm tra song song phải xét độ dài vectơ

Với hai vectơ khác 0:

|cross(u, v)| / (|u| × |v|) = |sin(góc giữa u và v)|.

Nếu bài toán định nghĩa dung sai theo góc, có thể so sánh với một ngưỡng cho sin của góc. Ngưỡng tuyệt đối cố định trên tích có hướng sẽ thay đổi ý nghĩa khi phóng to một vectơ.

Đây là dung sai hình học theo góc. Sai số làm tròn khi tính tích có hướng vẫn là vấn đề riêng.

### 5.4. Sai số tính định thức phụ thuộc các tích, không chỉ kết quả

Với D = ux × vy − uy × vx, một thang độ lớn hữu ích để phân tích sai số là:

S = |ux × vy| + |uy × vx|.

Khi D rất nhỏ so với S, dấu tính bằng số thực có thể không đáng tin. Sai số làm tròn thường liên quan đến S và độ chính xác của kiểu số, nhưng cận cụ thể còn phụ thuộc các phép trừ tạo vectơ, cách đánh giá biểu thức và môi trường tính toán.

Không nên tự lấy một hằng số nhân S rồi tuyên bố đó là kiểm tra chính xác. Nếu đề đòi hỏi dấu đúng ngay cả với cấu hình gần suy biến:

- Dùng số nguyên hoặc hữu tỉ chính xác khi đầu vào cho phép.
- Hoặc dùng một predicate số học vững với cận sai số được chứng minh và cơ chế tính chính xác hơn khi chưa xác định được dấu.
- Không kết luận “thẳng hàng” chỉ vì phép tính thông thường chưa đủ tin cậy để phân biệt dấu.

## 6. Cách dùng số thực ít rủi ro hơn

### 6.1. Trì hoãn căn bậc hai

Với dữ liệu nguyên, để kiểm tra P nằm trong hoặc trên đường tròn tâm O, bán kính nguyên r ≥ 0, hãy so sánh:

(P.x − O.x)² + (P.y − O.y)² ≤ r².

Tính cận và ép kiểu trước phép toán. Không cần `sqrt`, không có sai số căn bậc hai.

Với dung sai khoảng cách epsLength ≥ 0, điều kiện ngoài tương ứng là:

distance² ≤ (r + epsLength)².

Không thay tùy tiện bằng `distance² <= r² + epsLength`, vì epsLength và bình phương khoảng cách khác đơn vị. Khi cần phân loại cả phía trong và ngoài vùng biên có dung sai, dùng thêm ngưỡng dưới max(0, r − epsLength), theo đúng quy ước của đề.

### 6.2. Đừng dựng giao điểm chỉ để kiểm tra có giao

Giao hai đường thẳng thường cần chia cho một định thức. Khi hai hướng gần song song, mẫu số rất nhỏ; một thay đổi nhỏ ở dữ liệu có thể làm giao điểm thay đổi rất lớn.

Đây là vấn đề độ nhạy của bài toán, không chỉ là số chữ số sau dấu phẩy. Trước khi chia:

- Xử lý đường hoặc đoạn suy biến.
- Phân biệt song song, trùng nhau và giao duy nhất theo mô hình dữ liệu.
- Kiểm tra xem nhiệm vụ có thực sự cần tọa độ giao điểm không.

Nếu tọa độ giao điểm cần biểu diễn chính xác dưới dạng phân số, có thể giữ tử và mẫu bằng số nguyên đủ rộng. Tuy nhiên, phép nhân chéo giữa các phân số lại tạo cận mới; “dùng phân số” không miễn trừ việc kiểm soát tràn số.

### 6.3. Chọn hàm tính và cách sửa sai số có điều kiện

- `hypotl(dx, dy)` thường thích hợp hơn việc tự tính `sqrtl(dx*dx + dy*dy)` khi cần độ dài thực và muốn giảm rủi ro ở bình phương trung gian.
- `atan2l(y, x)` tránh phải tự chia y/x và tự xử lý góc phần tư.
- Trước `acosl(value)`, nếu công thức toán học bảo đảm value thuộc [−1, 1] và chỉ lệch rất nhỏ do làm tròn, có thể chặn value vào khoảng này.
- Tương tự, chỉ chặn một số âm rất nhỏ về 0 trước căn khi biết biểu thức toán học phải không âm và độ lệch phù hợp với sai số đã phân tích.

Không dùng việc chặn để che một đầu vào không hợp lệ hoặc một lỗi công thức lớn.

`long double` có thể cung cấp nhiều độ chính xác hơn `double`, nhưng số bit thực tế phụ thuộc trình biên dịch và nền tảng. Không coi đổi kiểu là bằng chứng lời giải đã đúng. Nó không sửa được thông tin đã mất trước đó khi tính bằng kiểu hẹp hơn.

## 7. Không đưa epsilon tùy tiện vào sắp xếp

Một comparator cho `sort`, `set` hoặc `map` phải thỏa điều kiện thứ tự mà thư viện yêu cầu. Quy tắc sau rất dễ gây lỗi:

```cpp
return a < b - EPS;
```

Lấy EPS = 1 và ba giá trị:

- a = 0;
- b = 0,75;
- c = 1,5.

Theo comparator trên:

- a và b không nhỏ hơn nhau theo cả hai chiều.
- b và c cũng không nhỏ hơn nhau theo cả hai chiều.
- Nhưng a lại nhỏ hơn c.

Quan hệ “tương đương” suy ra từ comparator không có tính bắc cầu, nên không tạo thành thứ tự yếu nghiêm ngặt mà thuật toán sắp xếp yêu cầu.

Cách an toàn hơn:

- Với điểm nguyên, sắp xếp từ điển theo tọa độ chính xác.
- Với số thực hữu hạn, dùng thứ tự thông thường phù hợp với khóa của bài.
- Nếu cần gom các điểm gần nhau, thực hiện một bước riêng có quy tắc rõ ràng sau khi sắp xếp; đừng giả sử “gần nhau” là một quan hệ tương đương.

Không áp dụng comparator số thực thông thường lên tập dữ liệu có NaN mà chưa có quy tắc xử lý riêng.

## 8. Đọc quy tắc chấm và in đủ chữ số

Nếu đề cho phép sai số tuyệt đối hoặc tương đối, hãy đọc chính xác cách kết hợp hai điều kiện đó. Chẳng hạn một đề có thể chấp nhận:

|answer − correct| ≤ max(10⁻⁶, 10⁻⁶ × |correct|).

Đó là ví dụ về quy tắc chấm, không phải quy tắc chung cho mọi bài.

Một số lưu ý:

- Dùng `fixed << setprecision(k)` để in k chữ số sau dấu phẩy, nếu phù hợp với độ lớn kết quả.
- Với kết quả trải trên nhiều bậc độ lớn, định dạng có đủ chữ số có nghĩa hoặc dạng khoa học có thể phù hợp hơn nếu đề cho phép.
- In nhiều chữ số không khôi phục độ chính xác đã mất trong tính toán.
- Không cộng epsilon vào mọi kết quả trước khi in; việc đó tạo ra một độ lệch có hướng.
- Nếu đề yêu cầu chuỗi chính xác, số nguyên hoặc làm tròn theo quy tắc cụ thể, phải làm đúng định dạng đó thay vì dựa vào cơ chế chấm sai số.
- Nếu muốn bỏ `-0.000000`, chỉ chuẩn hóa về 0 ở bước hiển thị theo độ chính xác in, không làm thay đổi các quyết định hình học trước đó.

## 9. Tự tạo ca kiểm thử có chủ đích

### 9.1. Bộ kiểm thử cho giao đoạn chính xác

| AB | CD | Kết quả |
|---|---|---|
| (0,0) → (4,4) | (0,4) → (4,0) | YES |
| (0,0) → (2,0) | (2,0) → (3,2) | YES |
| (0,0) → (4,0) | (2,0) → (6,0) | YES |
| (0,0) → (1,0) | (2,0) → (3,0) | NO |
| (0,0) → (4,0) | (0,1) → (4,1) | NO |
| (2,0) → (2,0) | (0,0) → (4,0) | YES |
| (5,0) → (5,0) | (0,0) → (4,0) | NO |

Bổ sung một ca có tọa độ gần ±10⁹ để kiểm tra các tích lớn. Riêng hàm hướng phải phân loại đúng bộ A, B, C có định thức −1 ở mục 4, không được trả về thẳng hàng.

### 9.2. Kiểm thử theo tính chất

Không chỉ kiểm tra một danh sách kết quả. Hãy kiểm tra các quan hệ bắt buộc:

- Đổi A với B không làm thay đổi kết quả giao đoạn.
- Đổi AB với CD không làm thay đổi kết quả giao đoạn.
- Với hàm hướng, đổi B với C làm đổi dấu định thức.
- Tịnh tiến mọi điểm bằng cùng một vectơ nguyên không đổi quan hệ giao nhau.
- Nhân mọi tọa độ với cùng một số nguyên dương không đổi dấu hướng.

Các phép biến đổi phải giữ tọa độ trong miền ràng buộc đã dùng để chứng minh không tràn. Đừng tạo bộ kiểm thử ngoài miền rồi kết luận thuật toán sai khi kiểu số không còn đủ.

Với phiên bản số thực, thử thêm:

- Gần thẳng hàng và gần song song ở nhiều thang tọa độ.
- Khoảng cách nằm ngay hai phía của ngưỡng dung sai.
- Tọa độ lớn nhưng chênh lệch nhỏ.
- Đoạn có độ dài 0, điểm trùng và cấu hình tiếp xúc.

### 9.3. Đọc kết quả hệ thống chấm

| Hiện tượng | Điều nên kiểm tra |
|---|---|
| Wrong Answer ở ca tọa độ lớn | Kiểu của phép nhân, phép trừ và biến cộng dồn |
| Wrong Answer ở cấu hình thẳng hàng | Quy ước biên, hộp bao, đoạn suy biến |
| Wrong Answer chỉ ở ca gần song song | Dấu định thức, mẫu số nhỏ, độ nhạy phép dựng |
| Runtime Error hoặc kết quả NaN | Chia 0, căn số âm, miền của acos |
| Kết quả thay đổi giữa môi trường | Hành vi tràn số có dấu, độ chính xác kiểu thực, giả định trình biên dịch |
| Time Limit Exceeded sau khi dùng số chính xác lớn | Có thể giới hạn phép tính rộng ở predicate cần thiết hay dùng kiểu cố định đã chứng minh đủ không? |

Không chữa Wrong Answer bằng cách đổi epsilon liên tục mà không có ca phản ví dụ. Mỗi lần sửa phải trả lời được: phép so sánh nào sai, vì sao sai và ngưỡng mới có ý nghĩa gì.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Mọi tọa độ có trị tuyệt đối không quá 10¹². Vì sao lưu tọa độ bằng `long long` không có nghĩa tích có hướng cũng dùng được `long long`?
2. Với tọa độ `long long`, hai cách `(i128)(b.x - a.x)` và `(i128)b.x - a.x` khác nhau ở đâu?
3. Vì sao không nên kiểm tra hai định thức trái dấu bằng tích của chúng?
4. Một đường tham chiếu dài 10⁶. Nếu dung sai khoảng cách là 10⁻⁵, ngưỡng tương ứng cho trị tuyệt đối tích có hướng là bao nhiêu?
5. Với bộ ba điểm ở mục 4, thay `double` bằng epsilon nhỏ hơn có bảo đảm lấy lại dấu −1 không?
6. Có thể dùng `a < b - EPS` làm comparator rồi coi hai phần tử không nhỏ hơn nhau là gần bằng không?
7. Khi kiểm tra điểm trong đường tròn nguyên, lợi ích của so sánh bình phương là gì? Cần kiểm tra thêm điều gì?

### Tự đối chiếu

1. Tọa độ chỉ cỡ 10¹², nhưng tích các hiệu có thể cỡ 10²⁴; phải tính cận biểu thức trung gian và dùng kiểu rộng hơn.
2. Cách thứ nhất trừ bằng kiểu tọa độ trước; cách thứ hai nâng kiểu trước phép trừ, tránh tràn ở bước đó nếu kiểu mới đủ rộng.
3. Tích có thể tràn dù từng định thức đều vừa kiểu. Đổi chúng thành dấu rồi so sánh.
4. 10⁶ × 10⁻⁵ = 10. Đây là ngưỡng theo đơn vị độ dài bình phương, chưa bao gồm một phân tích sai số làm tròn riêng.
5. Không. Khi hai tích đã bị làm tròn như nhau, thay ngưỡng không khôi phục thông tin. Với dữ liệu nguyên, hãy tính chính xác.
6. Không nói chung. Quan hệ tương đương do comparator đó tạo ra có thể không bắc cầu.
7. Tránh căn bậc hai và giữ quyết định chính xác. Vẫn phải chứng minh các phép trừ, bình phương và phép cộng không tràn.

## 11. Checklist trước khi nộp

- [ ] Đã xác định đầu vào nguyên, thập phân cố định hay thực tổng quát.
- [ ] Đã tính cận cho hiệu, tích và tổng, không chỉ cho đáp án.
- [ ] Đã ép kiểu trước phép toán nguy hiểm.
- [ ] Không nhân hai định thức lớn chỉ để kiểm tra trái dấu.
- [ ] Ưu tiên predicate chính xác; không dựng tọa độ nếu không cần.
- [ ] Mọi epsilon đều có đại lượng, đơn vị và ý nghĩa rõ ràng.
- [ ] Đã tách sai số làm tròn, dung sai hình học và sai số đầu ra.
- [ ] Đã xử lý điểm trùng, đoạn suy biến, thẳng hàng và song song.
- [ ] Comparator không dùng quy tắc gần bằng phá vỡ thứ tự.
- [ ] Đã thử ca nhỏ, ca biên, ca gần suy biến và ca tọa độ lớn.
- [ ] Định dạng in đúng đề và số phép tính đáp ứng giới hạn thời gian.

Một lời giải hình học vững không bắt đầu bằng câu “chọn EPS = 10⁻⁹”, mà bắt đầu bằng câu: **quyết định này cần chính xác đến đâu, biểu thức lớn nhất là gì và thông tin nào có thể bị mất trong phép tính?**
