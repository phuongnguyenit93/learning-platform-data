# Thiết kế test suy biến, tiếp xúc và tọa độ cực trị

Trong hình học tính toán, một lời giải có thể đúng trên hàng nghìn hình vẽ “bình thường” nhưng sai khi hai đoạn chỉ chạm nhau, ba điểm thẳng hàng hoặc phép nhân vượt miền biểu diễn. Các ca này thường rất nhỏ, nên tăng số điểm ngẫu nhiên chưa chắc giúp tìm lỗi.

Mục tiêu của bài học là xây dựng bộ kiểm thử có chủ đích cho lời giải thi đấu: xác định đúng kết quả trên biên, tạo dữ liệu làm lộ lỗi số học, đối chiếu với cách giải độc lập và giữ lại ca sai nhỏ nhất. Trọng tâm là **thiết kế test**, không phải học thêm một thuật toán hình học riêng lẻ.

## 1. Chốt quy ước trước khi tạo dữ liệu

Một test chỉ có ý nghĩa khi biết đầu vào có hợp lệ không và đáp án phải được hiểu thế nào.

### 1.1. “Suy biến” không đồng nghĩa với “đầu vào sai”

Một cấu hình suy biến làm đối tượng mất một phần tính chất thông thường:

- Đoạn thẳng có hai đầu mút trùng nhau trở thành một điểm.
- Ba đỉnh thẳng hàng tạo tam giác diện tích bằng 0.
- Nhiều điểm đầu vào trùng nhau.
- Toàn bộ tập điểm nằm trên một đường thẳng.
- Hai đường tròn có cùng tâm; hai đường thẳng trùng nhau.

Nếu đề cho phép các cấu hình đó, lời giải phải xử lý chúng. Nếu đề bảo đảm ba điểm không thẳng hàng hoặc đa giác có diện tích dương, hãy dùng đúng bảo đảm ấy. Đừng kết luận chương trình sai chỉ vì nó không hỗ trợ dữ liệu nằm ngoài miền đề bài.

### 1.2. Các câu hỏi cần ghi vào đặc tả kiểm thử

| Đối tượng hoặc kết quả | Quy ước cần xác nhận |
|---|---|
| Giao hai đoạn | Chạm đầu mút có được coi là giao không? Hai đoạn chồng lên nhau trả về gì? |
| Điểm trong đa giác | Cần phân biệt `INSIDE`, `BOUNDARY`, `OUTSIDE` hay chỉ trả lời có/không? |
| Bao lồi | Giữ mọi điểm trên cạnh hay chỉ giữ các đỉnh cực biên? Có loại điểm trùng không? |
| Đa giác | Đơn hay có thể tự cắt? Có lặp lại đỉnh đầu ở cuối? Thứ tự đỉnh có được bảo đảm? |
| Đường tròn | Bán kính có thể bằng 0 không? Hai đường tròn trùng nhau được biểu diễn ra sao? |
| Số thực | Đáp án được chấp nhận theo sai số tuyệt đối, tương đối hay cả hai? |
| Tọa độ | Là số nguyên hay thập phân? Miền giá trị lớn nhất là bao nhiêu? |

Chẳng hạn, hai đoạn `(0,0)-(4,0)` và `(4,0)-(7,2)` có giao nếu tính cả đầu mút, nhưng không cắt nhau tại phần trong của cả hai đoạn. Cả hai cách trả lời đều có thể đúng dưới hai đặc tả khác nhau.

Trong các ví dụ giao đoạn dưới đây, dùng **đoạn đóng**: tính cả đầu mút; chỉ cần có ít nhất một điểm chung là giao.

## 2. Xây bộ test theo lớp hình học

Thay vì gom nhiều ví dụ giống nhau, chia miền đầu vào thành các lớp có khả năng đi qua những nhánh xử lý khác nhau.

Với bài giao hai đoạn, các lớp quan trọng là:

1. Hai đoạn không song song và cắt thực sự.
2. Hai đoạn không song song nhưng phần kéo dài mới cắt nhau.
3. Hai đoạn song song, khác đường thẳng.
4. Hai đoạn thẳng hàng nhưng rời nhau.
5. Hai đoạn thẳng hàng và chỉ chung một đầu mút.
6. Hai đoạn chồng lên nhau trên một khoảng có độ dài dương.
7. Một đoạn là điểm.
8. Cả hai đoạn đều là điểm.

Sau đó thêm các chiều kiểm thử độc lập:

- Ngang, dọc, xiên; tọa độ âm và dương.
- Đổi thứ tự hai đoạn, đảo đầu mút.
- Tọa độ nhỏ, sát giới hạn, gần thẳng hàng.
- Số đối tượng nhỏ nhất và lớn nhất theo đề.

Không cần lấy tích Descartes của mọi chiều ngay từ đầu. Bắt đầu bằng một ca đại diện cho từng lớp, rồi bổ sung tổ hợp dễ có lỗi, chẳng hạn “đoạn điểm ở tọa độ cực lớn”.

## 3. Bộ test lõi cho giao hai đoạn

Gọi hai đoạn là `AB` và `CD`. Mỗi dòng dưới đây là một ca độc lập.

| Mã | A; B | C; D | Có giao? | Lỗi nhắm tới |
|---|---|---|---|---|
| S01 | (0,0); (4,4) | (0,4); (4,0) | Có | Cắt thực sự |
| S02 | (0,0); (4,0) | (0,1); (4,1) | Không | Song song khác đường |
| S03 | (0,0); (4,0) | (4,0); (7,2) | Có | Chung đầu mút |
| S04 | (0,0); (4,0) | (2,0); (2,3) | Có | Đầu mút nằm trong đoạn kia |
| S05 | (0,0); (4,0) | (2,0); (6,0) | Có | Chồng lên một khoảng |
| S06 | (0,0); (4,0) | (5,0); (8,0) | Không | Thẳng hàng nhưng rời nhau |
| S07 | (0,0); (4,0) | (4,0); (0,0) | Có | Hai đoạn trùng, ngược chiều |
| S08 | (2,0); (2,0) | (0,0); (4,0) | Có | Đoạn điểm nằm trên đoạn |
| S09 | (5,0); (5,0) | (0,0); (4,0) | Không | Đoạn điểm trên đường nhưng ngoài đoạn |
| S10 | (2,0); (2,0) | (2,0); (2,0) | Có | Hai điểm trùng |
| S11 | (2,0); (2,0) | (2,1); (2,1) | Không | Hai điểm khác nhau |
| S12 | (1,0); (1,4) | (0,2); (3,2) | Có | Đoạn dọc và đoạn ngang |
| S13 | (-M,-M); (M,M) | (-M,M); (M,-M) | Có | Tích có hướng lớn, với M = 10^12 |

Chỉ dùng S13 khi miền tọa độ của đề cho phép `10^12`. Nếu đề chỉ cho đến `10^9`, phải giữ tọa độ trong giới hạn đó; vẫn cần kiểm tra kiểu của các phép tính trung gian.

Một test nhỏ bổ sung để phân biệt đường thẳng với đoạn thẳng:

- `AB = (0,0)-(1,0)`.
- `CD = (2,-1)-(2,1)`.
- Hai đường thẳng cắt nhau tại `(2,0)`, nhưng hai đoạn **không giao**.

### 3.1. Vì sao chỉ kiểm tra dấu tích có hướng là thiếu?

Đặt:

```text
orient(A,B,C) = (Bx-Ax)(Cy-Ay) - (By-Ay)(Cx-Ax)
```

- Dương: C nằm bên trái hướng A đến B.
- Âm: C nằm bên phải.
- Bằng 0: A, B, C thẳng hàng, kể cả trường hợp một số điểm trùng nhau.

Nếu cả bốn giá trị định hướng đều bằng 0, điều đó chỉ nói hai đoạn cùng nằm trên một đường hoặc có cấu hình suy biến. Nó chưa chứng minh hai đoạn có điểm chung. S06 và S11 giúp bắt lỗi này.

Nếu dùng điều kiện nghiêm ngặt để tìm cắt thực sự, các ca S03, S04, S05 lại bị loại. Bởi vậy, kiểm thử phải bao phủ cả nhánh “định hướng khác 0” lẫn nhánh “bằng 0”.

### 3.2. Chương trình kiểm thử mẫu tự chứa

Đoạn mã sau dùng số nguyên, không cần EPS. Nó minh họa một bộ kiểm thử hồi quy nhỏ và cách tránh tràn khi tính định hướng.

Mã dùng `__int128_t`, phần mở rộng được hỗ trợ trong môi trường GNU++17 thường gặp ở thi đấu. Nếu môi trường chấm không hỗ trợ, cần chọn kiểu số chính xác phù hợp khác. Miền tọa độ của chương trình mẫu là `|x|, |y| <= 10^12`, không phải mọi giá trị có thể lưu trong `long long`.

```cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using i128 = __int128_t;

struct Point {
    i64 x, y;
};

i128 orient(Point a, Point b, Point c) {
    // Ep kieu truoc phep tru va phep nhan.
    i128 ux = (i128)b.x - a.x;
    i128 uy = (i128)b.y - a.y;
    i128 vx = (i128)c.x - a.x;
    i128 vy = (i128)c.y - a.y;
    return ux * vy - uy * vx;
}

int signOf(i128 value) {
    return (value > 0) - (value < 0);
}

bool onSegment(Point a, Point b, Point p) {
    return orient(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}

bool intersectClosed(Point a, Point b, Point c, Point d) {
    i128 o1 = orient(a, b, c);
    i128 o2 = orient(a, b, d);
    i128 o3 = orient(c, d, a);
    i128 o4 = orient(c, d, b);

    if (o1 == 0 && onSegment(a, b, c)) return true;
    if (o2 == 0 && onSegment(a, b, d)) return true;
    if (o3 == 0 && onSegment(c, d, a)) return true;
    if (o4 == 0 && onSegment(c, d, b)) return true;

    // Chi nhan cac dau -1, 0, 1, khong nhan hai dinh thuc lon.
    return signOf(o1) * signOf(o2) < 0
        && signOf(o3) * signOf(o4) < 0;
}

struct Test {
    string id;
    Point a, b, c, d;
    bool expected;
};

int main() {
    const i64 M = 1000000000000LL;
    vector<Test> tests = {
        {"S01", {0,0}, {4,4}, {0,4}, {4,0}, true},
        {"S02", {0,0}, {4,0}, {0,1}, {4,1}, false},
        {"S03", {0,0}, {4,0}, {4,0}, {7,2}, true},
        {"S04", {0,0}, {4,0}, {2,0}, {2,3}, true},
        {"S05", {0,0}, {4,0}, {2,0}, {6,0}, true},
        {"S06", {0,0}, {4,0}, {5,0}, {8,0}, false},
        {"S07", {0,0}, {4,0}, {4,0}, {0,0}, true},
        {"S08", {2,0}, {2,0}, {0,0}, {4,0}, true},
        {"S09", {5,0}, {5,0}, {0,0}, {4,0}, false},
        {"S10", {2,0}, {2,0}, {2,0}, {2,0}, true},
        {"S11", {2,0}, {2,0}, {2,1}, {2,1}, false},
        {"S12", {1,0}, {1,4}, {0,2}, {3,2}, true},
        {"S13", {-M,-M}, {M,M}, {-M,M}, {M,-M}, true}
    };

    for (const auto& t : tests) {
        bool got = intersectClosed(t.a, t.b, t.c, t.d);
        if (got != t.expected) {
            cerr << t.id << ": expected " << t.expected
                 << ", got " << got << '\n';
            return 1;
        }
    }

    // Gan thang hang, nhung dinh thuc chinh xac bang -1.
    if (orient({0,0}, {M,M-1}, {M-1,M-2}) != -1) {
        cerr << "Near-collinear orientation failed\n";
        return 1;
    }

    cout << "PASS " << tests.size()
         << " segment tests; orientation test passed\n";
}
```

Kết quả dự kiến khi các kiểm tra đều đạt:

```text
PASS 13 segment tests; orientation test passed
```

Đây là mẫu test cho một phép kiểm tra hình học cơ sở. Chương trình giải bài thật còn cần được kiểm thử phần đọc dữ liệu, ghép các phép kiểm tra, độ phức tạp và định dạng đầu ra.

## 4. Thiết kế test tọa độ cực trị

### 4.1. Xét miền của biểu thức, không chỉ miền của biến

Giả sử mọi tọa độ là số nguyên trong `[-M, M]`.

| Đại lượng | Cận tuyệt đối bảo thủ |
|---|---|
| Hiệu hai tọa độ | 2M |
| Một tích của hai hiệu tọa độ | 4M² |
| Tích có hướng của hai vectơ hiệu | 8M² |
| Bình phương khoảng cách hai điểm | 8M² |

Các cận này dễ dùng để kiểm tra an toàn kiểu số, không nhất thiết đều là cận chặt nhất.

Với `M = 10^9`, cận `8M² = 8 × 10^18` còn nằm trong số nguyên có dấu 64 bit, nhưng không nằm trong 32 bit. Với `M = 10^12`, các đại lượng trên cần kiểu rộng hơn 64 bit.

Không suy ra rằng mọi phép tính hình học với `M = 10^9` đều an toàn trong 64 bit:

- Tổng shoelace của đa giác có nhiều số hạng, nên phải xét cả số đỉnh.
- Nhân hai định thức còn tạo ra đại lượng bậc bốn theo tọa độ.
- Bình phương một tích có hướng có thể vượt cả kiểu đang dùng cho tích có hướng.
- Khoảng cách giữa hai đường tròn còn có tổng hoặc hiệu bán kính trước khi bình phương.

Hãy phân tích từng biểu thức theo ràng buộc đầy đủ. `__int128` cũng có giới hạn; nó không phải số nguyên độ dài tùy ý.

### 4.2. Các ca làm lộ lỗi ép kiểu

Dòng sau không cứu được phép trừ hoặc phép nhân đã tràn trước đó:

```cpp
i128 value = (i128)((b.x - a.x) * (c.y - a.y)); // Nguy hiem
```

Cách an toàn hơn trong miền đã phân tích là mở rộng toán hạng trước:

```cpp
i128 value = ((i128)b.x - a.x) * ((i128)c.y - a.y);
```

Để phát hiện lỗi kiểu số, đừng chỉ dùng các điểm gần `(M,M)`. Nếu tất cả điểm đều nằm sát nhau, hiệu tọa độ nhỏ và tích vẫn nhỏ. Hãy đặt điểm ở hai phía đối nhau của miền:

```text
A = (-M,-M), B = (M,M), C = (-M,M)
orient(A,B,C) = 4M²
```

Cũng kiểm tra chiều ngược lại để có định thức âm. Nếu chỉ kiểm tra số dương, một số lỗi dấu hoặc chuyển sang kiểu không dấu có thể chưa lộ ra.

### 4.3. Tọa độ lớn nhưng kết quả gần 0

Đặt:

```text
A = (0,0)
B = (M,M-1)
C = (M-1,M-2)
```

Ta có:

```text
orient(A,B,C)
= M(M-2) - (M-1)(M-1)
= -1
```

Với `M = 10^12`, hai tích riêng lẻ rất lớn nhưng hiệu chính xác chỉ bằng `-1`. Tính trực tiếp bằng `double` có thể làm mất phần chênh lệch nhỏ này do làm tròn.

Đây là test khác với “định thức cực lớn”:

- Định thức lớn chủ yếu thử miền biểu diễn.
- Định thức nhỏ từ hai tích lớn thử khả năng phân biệt dấu chính xác.

Nếu đầu vào là số nguyên và bài chỉ cần dấu định thức, nên ưu tiên phép tính nguyên chính xác trong miền an toàn. Chuyển mọi thứ sang số thực không phải cách sửa chung cho tràn số nguyên.

## 5. Test tiếp xúc: kiểm tra hai phía của một ngưỡng

Với một điều kiện có biên, hãy tạo một bộ ba:

1. Chưa chạm.
2. Đúng tiếp xúc.
3. Đã đi qua biên.

Bộ ba này giúp phân biệt lỗi `<` với `<=`, đồng thời kiểm tra cách xử lý trường hợp bằng nhau.

### 5.1. Hai đường tròn

Xét hai **đường tròn**, tức các đường biên, không phải hai hình tròn đặc. Cho:

- Tâm thứ nhất `O1 = (0,0)`, bán kính `r1 = 5`.
- Tâm thứ hai `O2 = (d,0)`, bán kính `r2 = 3`.

| d | Vị trí tương đối | Số điểm chung |
|---|---|---|
| 9 | Rời nhau bên ngoài | 0 |
| 8 | Tiếp xúc ngoài, d = r1 + r2 | 1 |
| 5 | Cắt nhau | 2 |
| 2 | Tiếp xúc trong, d = abs(r1 - r2) | 1 |
| 1 | Đường tròn nhỏ nằm hẳn trong đường tròn lớn | 0 |
| 0 | Đồng tâm, khác bán kính | 0 |

Trong bảng trên, `abs(r1 - r2)` là độ lớn của hiệu bán kính.

Thêm một ca riêng: `O1 = O2 = (0,0)`, cả hai bán kính bằng 5. Hai đường tròn trùng nhau, có vô số điểm chung. Nếu đầu ra chỉ cho phép 0, 1, 2, cần kiểm tra đề có loại trường hợp trùng nhau hay quy định một kết quả riêng.

Nếu bán kính 0 được phép, một đường tròn trở thành một điểm. Không áp dụng máy móc nhãn “cắt tại hai điểm” cho trường hợp này. Ví dụ, điểm `(3,4)` nằm trên đường tròn tâm `(0,0)`, bán kính 5 và tạo đúng một điểm chung.

### 5.2. Đường thẳng cắt đường tròn chưa chắc đoạn thẳng cắt đường tròn

Với đường tròn tâm `(0,0)`, bán kính 5:

| Đoạn thẳng | Số điểm chung với đường tròn | Ý nghĩa |
|---|---|---|
| (-2,5)-(2,5) | 1 | Tiếp xúc tại (0,5) |
| (-4,4)-(4,4) | 2 | Chứa cả (-3,4) và (3,4) |
| (-2,6)-(2,6) | 0 | Nằm ngoài |
| (4,4)-(6,4) | 0 | Đường kéo dài cắt, đoạn không cắt |
| (3,4)-(6,4) | 1 | Một giao điểm là đầu mút |
| (3,4)-(3,4) | 1 | Đoạn điểm nằm trên đường tròn |

Bộ test này bắt lỗi chỉ xét biệt thức của phương trình đường thẳng, nhưng quên kiểm tra tham số giao điểm có nằm trong đoạn hay không. Ca cuối còn bắt lỗi chia cho bình phương độ dài của đoạn bằng 0.

### 5.3. Gần tiếp xúc với đầu vào số thực

Nếu đề cho phép đủ chữ số thập phân, dùng:

```text
Duong tron: tam (0,0), ban kinh 5
Doan: (-2,y)-(2,y)

y = 4.999999  -> 2 diem chung
y = 5.000000  -> 1 diem chung
y = 5.000001  -> 0 diem chung
```

Đừng tự thêm các chữ số mà định dạng đầu vào không cho phép. Nếu muốn kiểm tra nhiều quy mô, có thể nhân đồng thời tọa độ và bán kính với cùng hệ số dương, miễn dữ liệu vẫn hợp lệ.

Cần tách hai vấn đề:

- **Sai số đầu ra**: bộ chấm cho phép đáp án số lệch bao nhiêu.
- **Sai số trong quyết định hình học**: chương trình phân loại một điểm là trong, ngoài hay trên biên thế nào.

Một EPS dùng cho độ dài không thể tự động dùng cho định thức có đơn vị diện tích. Một hằng số EPS cũng không bảo đảm phù hợp với mọi quy mô tọa độ. Bộ test nên có nhiều quy mô để phát hiện sự phụ thuộc đó; lựa chọn cách tính phải dựa vào công thức và độ chính xác mà đề yêu cầu.

## 6. Điểm trong đa giác, diện tích và bao lồi

### 6.1. Điểm ở cạnh, đỉnh và chỗ lõm của đa giác

Xét đa giác đơn có các đỉnh theo thứ tự:

```text
(0,0), (6,0), (6,6), (3,3), (0,6)
```

Đa giác này có một chỗ lõm tại `(3,3)`. Dùng ba nhãn `INSIDE`, `BOUNDARY`, `OUTSIDE`:

| Điểm cần xét | Kết quả | Vì sao cần ca này? |
|---|---|---|
| (1,1) | INSIDE | Điểm trong thông thường |
| (3,5) | OUTSIDE | Nằm ở phần lõm, dù vẫn trong hộp bao |
| (4,4) | BOUNDARY | Nằm trên cạnh xiên |
| (3,3) | BOUNDARY | Chính là đỉnh lõm |
| (3,0) | BOUNDARY | Nằm trên cạnh ngang |
| (6,3) | BOUNDARY | Nằm trên cạnh dọc |
| (7,3) | OUTSIDE | Ngoài hộp bao |
| (1,3) | INSIDE | Tia ngang sang phải đi qua tung độ của đỉnh lõm |

Ca tia đi qua đỉnh giúp phát hiện việc đếm cùng một giao điểm hai lần. Khi dùng thuật toán bắn tia, một quy ước nửa mở nhất quán cho khoảng tung độ của cạnh thường cần thiết; kiểm tra điểm trên biên nên được tách rõ theo đặc tả.

Tiếp tục kiểm thử bằng cách đảo thứ tự các đỉnh. Phân loại trong/ngoài phải giữ nguyên nếu bài không yêu cầu một chiều duyệt cụ thể.

### 6.2. Diện tích

Đa giác trên có diện tích bằng 27, tổng shoelace có dấu bằng 54 theo thứ tự đã cho. Khi đảo thứ tự đỉnh:

- Tổng có dấu đổi thành `-54`.
- Diện tích hình học vẫn bằng 27.

Các ca bổ sung:

- Tam giác `(0,0), (2,0), (0,1)`: diện tích 1.
- Tam giác `(0,0), (1,0), (0,1)`: diện tích 0,5, giúp bắt lỗi chia nguyên mất phần lẻ.
- Ba điểm `(0,0), (1,1), (2,2)`: diện tích 0 nếu đầu vào suy biến được phép.
- Đa giác có nhiều đỉnh và tọa độ lớn: thử tràn ở **tổng tích**, không chỉ ở từng tích.

Với tọa độ nguyên, lưu diện tích gấp đôi bằng số nguyên là một cách giữ kết quả chính xác đến bước xuất. Nếu yêu cầu diện tích có dấu, không được tự lấy giá trị tuyệt đối.

### 6.3. Bao lồi

Bộ test bao lồi nên có:

- Một điểm, hai điểm, hoặc không điểm nếu đề cho phép.
- Nhiều bản sao của cùng một điểm.
- Tất cả điểm thẳng hàng: `(0,0), (1,0), (2,0), (2,0)`.
- Một hình vuông có điểm ở trong và ở giữa cạnh.
- Nhiều điểm cùng hoành độ, cùng tung độ.
- Cùng tập điểm nhưng thứ tự đầu vào bị xáo trộn.

Ví dụ:

```text
(0,0), (2,0), (2,2), (0,2), (1,0), (1,1), (0,0)
```

Nếu chỉ giữ các đỉnh cực biên và bỏ điểm trùng, bao lồi có bốn đỉnh của hình vuông. Nếu cần giữ mọi điểm biên phân biệt, phải có thêm `(1,0)`.

Khi so sánh kết quả, đừng coi hai danh sách khác nhau chỉ vì bắt đầu ở hai đỉnh khác nhau. Có thể chuẩn hóa điểm bắt đầu và chiều duyệt nếu đặc tả cho phép. Tuy nhiên, không tự chuẩn hóa để bỏ qua một thứ tự đầu ra mà đề thực sự bắt buộc.

## 7. Kết hợp test xác định với kiểm thử ngẫu nhiên

### 7.1. Ngẫu nhiên đều thường bỏ sót ca khó

Nếu chọn độc lập bốn điểm nguyên trong một miền rất lớn, khả năng xuất hiện đoạn điểm, chung đầu mút hoặc thẳng hàng thường thấp. Hàng vạn ca có thể vẫn chỉ kiểm tra những cấu hình “thông thường”.

Nên tạo dữ liệu bằng nhiều chế độ:

- **Miền nhỏ**: tọa độ trong `[-2,2]` để có nhiều điểm trùng và thẳng hàng.
- **Cùng đường**: chọn một điểm gốc, một vectơ khác 0 và nhiều tham số nguyên.
- **Chung đầu mút**: chọn A, B, D rồi đặt C = B.
- **Đoạn điểm**: đặt A = B hoặc C = D.
- **Cực trị**: chọn tọa độ từ tập `{-M, -M+1, -1, 0, 1, M-1, M}`.
- **Gần thẳng hàng**: dùng cấu trúc có định thức nhỏ đã biết.
- **Tiếp xúc có chủ đích**: dựng tiếp tuyến hoặc quan hệ bán kính rồi tạo ca hai phía.

Với chế độ cùng đường, phải kiểm tra điểm sinh ra còn trong miền cho phép. Khi phát hiện lỗi, lưu cả đầu vào cụ thể, chế độ sinh và seed để có thể lặp lại.

### 7.2. Đối chiếu với lời giải tham chiếu độc lập

Lời giải tham chiếu, còn gọi là oracle, cho biết đáp án mong đợi. Nó không cần nhanh trên dữ liệu lớn nhưng phải đáng tin trên miền nhỏ.

Ví dụ với giao đoạn:

1. Sinh mọi điểm trong lưới `[-2,2] × [-2,2]`, có 25 điểm.
2. Có `25^4 = 390625` cách chọn có thứ tự A, B, C, D.
3. Với mỗi bộ, so sánh chương trình cần kiểm tra với một cách tính tham chiếu độc lập.
4. Dừng và in nguyên đầu vào khi hai kết quả khác nhau.

Một cách tham chiếu có thể dùng giao điểm theo tham số với phân số chính xác; nhánh song song được xét bằng phép chiếu và khoảng. Với dữ liệu lớn hơn, có thể dùng số nguyên độ dài tùy ý cho phần tham chiếu.

Không sao chép nguyên hàm `orient`, cùng kiểu dữ liệu và cùng logic từ lời giải chính sang oracle rồi coi hai bên trùng nhau là bằng chứng mạnh. Chúng có thể cùng chứa một lỗi. Nên phối hợp:

- Các ca có đáp án tính tay như bảng S01–S13.
- Một cách giải tham chiếu có biểu diễn hoặc lập luận khác.
- Các tính chất bất biến không phụ thuộc đáp án cụ thể.

Việc vét cạn một lưới nhỏ cũng không kiểm tra được tràn số ở tọa độ lớn. Hai nhóm test phải bổ sung cho nhau.

## 8. Kiểm thử bằng tính chất bất biến

Có thể biến đổi một ca và suy ra quan hệ giữa hai đáp án mà không tính lại từ đầu. Cách này thường được gọi là kiểm thử biến hình.

| Phép biến đổi | Quan hệ mong đợi |
|---|---|
| Đổi chỗ hai đoạn | Kết quả giao không đổi |
| Đảo hai đầu mút một đoạn | Kết quả giao không đổi |
| Tịnh tiến mọi điểm cùng một vectơ | Quan hệ giao, trong/ngoài, khoảng cách không đổi |
| Phản xạ qua trục tọa độ | Quan hệ giao không đổi; dấu định hướng đảo |
| Nhân tọa độ với số nguyên dương k | Quan hệ giao không đổi; khoảng cách nhân k; diện tích nhân k² |
| Xoay 90 độ: (x,y) thành (-y,x) | Khoảng cách và quan hệ giao không đổi |
| Dịch vòng danh sách đỉnh đa giác | Diện tích có dấu và phân loại điểm không đổi |
| Đảo thứ tự đỉnh đa giác | Diện tích có dấu đổi dấu; diện tích hình học không đổi |
| Xáo trộn thứ tự điểm trước khi lấy bao lồi | Tập điểm hình học của bao không đổi |

Điều kiện áp dụng rất quan trọng:

- Biến đổi phải giữ đầu vào trong miền hợp lệ và không tự gây tràn ở bộ sinh.
- Khi nhân tọa độ của bài có đường tròn, phải nhân cả bán kính.
- Phản xạ không giữ nguyên dấu định hướng, dù giữ quan hệ giao.
- Với bài xuất số thực, dùng quy tắc so sánh số phù hợp thay vì so chuỗi ký tự tuyệt đối.
- Tránh xoay bằng góc bất kỳ rồi làm tròn tọa độ nguyên: việc làm tròn có thể đổi chính hình học cần kiểm tra.

Một công thức sai nhưng đối xứng vẫn có thể vượt qua các phép đổi đầu mút. Do đó, kiểm thử bất biến không thay thế bộ test có đáp án đã biết.

## 9. Test giới hạn thời gian và bộ nhớ

Ca suy biến không chỉ gây sai đáp án. Nó còn có thể làm thuật toán rơi vào nhánh chậm hoặc không tiến triển.

Theo ràng buộc của đề, thử:

- Số điểm hoặc số đối tượng bằng mức lớn nhất.
- Dữ liệu đã sắp xếp, ngược thứ tự, hoặc có rất nhiều khóa bằng nhau.
- Nhiều điểm trùng và thẳng hàng trong thuật toán dùng vòng lặp loại bỏ điểm.
- Nhiều sự kiện có cùng hoành độ trong thuật toán quét.
- Nhiều cặp chạm cùng một điểm, nếu bài cho phép.
- Nhiều test nhỏ để kiểm tra tổng dữ liệu và việc xóa trạng thái giữa các test.

Không dùng riêng một ca lớn có nhiều đối tượng để kết luận thời gian tốt. Một thuật toán xét mọi cặp có thể chạy ổn trên dữ liệu ít điểm nhưng vượt giới hạn khi `n` lớn. Hãy ước lượng số phép toán theo độ phức tạp, rồi đo thời gian và bộ nhớ trong môi trường phù hợp.

Nếu bài yêu cầu liệt kê các giao điểm, số lượng kết quả có thể quyết định chi phí tối thiểu. Ca “mọi cặp đều giao” phải được đánh giá theo giới hạn đầu ra của bài, không mặc định coi chi phí theo số giao điểm là lỗi thuật toán.

## 10. Từ kết quả hệ thống chấm đến ca tái hiện được

Kết quả chấm thường chỉ cho biết triệu chứng:

| Kết quả | Hướng kiểm tra ban đầu |
|---|---|
| Wrong Answer | Quy ước trên biên, tràn số, so sánh số thực, thiếu nhánh suy biến, định dạng đầu ra |
| Runtime Error | Chia cho 0, chỉ số sai với bao lồi có ít điểm, dữ liệu rỗng, lỗi số học gây hành vi không xác định |
| Time Limit Exceeded | Độ phức tạp, nhiều khóa bằng nhau, vòng lặp không tiến, xử lý nhiều test |
| Memory Limit Exceeded | Lưu mọi cặp/giao điểm, cấu trúc phụ quá lớn, không giải phóng dữ liệu giữa các test |

Không có ánh xạ một-một giữa loại lỗi và nguyên nhân. Ví dụ, tràn số nguyên có dấu có thể dẫn đến hành vi không xác định, chứ không nhất thiết tạo một đáp án sai có thể dự đoán.

Quy trình sửa lỗi hiệu quả:

1. Giữ nguyên đầu vào gây sai và đáp án tham chiếu.
2. Bỏ dần đối tượng không cần thiết nhưng vẫn giữ lỗi.
3. Thử giảm tọa độ, giữ cấu trúc “chạm”, “chồng” hoặc “gần thẳng hàng”.
4. Nếu lỗi biến mất khi tọa độ nhỏ, giữ lại một phiên bản còn vượt ngưỡng gây lỗi.
5. Xác định nhánh sai bằng giá trị trung gian có kiểu đủ rộng.
6. Sửa nguyên nhân, rồi thêm ca đó vào bộ kiểm thử hồi quy.
7. Chạy lại cả bộ test cũ, không chỉ ca vừa sửa.

Một lỗi tràn ở `M = 10^12` có thể biến mất khi mọi tọa độ bị giảm về `[-2,2]`. Ca nhỏ nhất cần giữ **đặc tính gây lỗi**, không chỉ có số nhìn đơn giản nhất.

## 11. Bài tập tự kiểm tra

Làm trước khi đọc phần đối chiếu.

### Bài 1: Đúng trên đường nhưng sai trên đoạn

Cho `AB = (0,0)-(3,0)` và `CD = (4,0)-(4,0)`.

1. Bốn giá trị định hướng có thể đều bằng 0 không?
2. Hai đoạn đóng có giao không?
3. Điều kiện nào còn thiếu nếu chương trình trả về “Có” chỉ vì thẳng hàng?

### Bài 2: Gần thẳng hàng

Cho `M = 10^9`, `A = (0,0)`, `B = (M,M-1)`, `C = (M-1,M-2)`.

1. Tính chính xác `orient(A,B,C)`.
2. Đảo B và C thì kết quả là gì?
3. Vì sao test này có ích dù tọa độ đều là số nguyên?

### Bài 3: Hai phía tiếp xúc trong

Hai đường tròn có bán kính 7 và 2, khoảng cách tâm lần lượt là 4, 5, 6. Với mỗi khoảng cách, có bao nhiêu điểm chung?

### Bài 4: Tự bổ sung một test còn thiếu

Một bộ kiểm thử điểm trong đa giác mới chỉ có điểm trong và điểm ngoài, không có điểm biên. Với hình chữ nhật `(0,0), (4,0), (4,3), (0,3)`, hãy thêm:

- Một điểm trên cạnh nhưng không ở đỉnh.
- Một điểm là đỉnh.
- Một điểm ngoài gần cạnh.

Ghi nhãn ba trạng thái cho từng điểm.

### Đối chiếu

**Bài 1.** Cả bốn định hướng đều bằng 0. Hai đoạn không giao vì điểm `(4,0)` nằm ngoài khoảng hoành độ `[0,3]`. Cần kiểm tra điểm thuộc hộp bao của đoạn, hoặc kiểm tra hai khoảng chiếu có phần chung khi xử lý thẳng hàng.

**Bài 2.** Định thức bằng `-1`; đảo B và C cho `+1`. Hai tích lớn gần triệt tiêu nhau, nên test phát hiện việc chuyển sang số thực làm mất chênh lệch nhỏ hoặc tính định thức bằng kiểu không phù hợp.

**Bài 3.** Hiệu hai bán kính là 5, tổng là 9. Khoảng cách 4 cho 0 điểm chung, khoảng cách 5 cho 1 điểm tiếp xúc trong, khoảng cách 6 cho 2 điểm chung.

**Bài 4.** Một lựa chọn là `(2,0): BOUNDARY`, `(4,3): BOUNDARY`, `(5,1): OUTSIDE`. Nếu đề cho số thực, có thể thêm một điểm ngoài sát cạnh hơn, nhưng phải tuân theo độ chính xác đầu vào.

## 12. Checklist trước khi nộp

- [ ] Mỗi test đều hợp lệ theo ràng buộc và bảo đảm của đề.
- [ ] Đã xác định rõ chạm biên có được tính hay không.
- [ ] Có ca điểm trùng, đoạn điểm, thẳng hàng và chồng nhau nếu được phép.
- [ ] Có ca ngay dưới, đúng tại và ngay trên ngưỡng tiếp xúc.
- [ ] Có tọa độ âm, hai phía cực trị và định thức nhỏ từ các tích lớn.
- [ ] Kiểu số đủ cho phép trừ, tích, tổng và các phép bình phương tiếp theo.
- [ ] Bộ test có đáp án tính tay, đối chiếu độc lập và kiểm tra bất biến.
- [ ] So sánh số thực đúng quy tắc của đề; không dùng EPS như một cách sửa mọi lỗi.
- [ ] Đã thử số lượng dữ liệu lớn nhất và nhiều test liên tiếp.
- [ ] Mọi ca từng gây sai đã được giữ lại để kiểm tra hồi quy.

Một bộ test tốt không cần bắt đầu bằng hàng triệu ca. Nó cần những ca khiến mỗi giả định của lời giải được kiểm tra: đối tượng có thể co lại thành điểm không, biên có được tính không, các phép tính có giữ được dấu không, và chương trình còn chạy trong giới hạn khi dữ liệu đạt mức lớn nhất không.
