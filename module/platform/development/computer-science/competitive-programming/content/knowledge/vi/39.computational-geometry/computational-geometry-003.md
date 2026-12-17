# Kiểm tra giao đoạn, thẳng hàng và điểm nằm trên đoạn

## 1. Bài toán và quy ước cần chốt

Trong lập trình thi đấu, hai đoạn thẳng có thể cắt nhau ở giữa, chạm đầu mút, chồng lên nhau hoặc không có điểm chung. Một hình vẽ trông đơn giản vẫn có thể làm lời giải sai nếu bỏ quên trường hợp thẳng hàng hoặc đoạn có độ dài bằng 0.

Bài này xây dựng ba phép kiểm tra trên mặt phẳng:

1. Ba điểm có thẳng hàng không?
2. Điểm \(P\) có thuộc đoạn \(AB\) không?
3. Hai đoạn \(AB\) và \(CD\) có ít nhất một điểm chung không?

**Quy ước xuyên suốt:** đoạn là **đoạn đóng**, có chứa cả hai đầu mút. Chạm đầu mút và chồng nhau đều được tính là giao nhau. Hai đầu mút của một đoạn được phép trùng nhau; lúc đó đoạn chỉ còn là một điểm.

Ta tập trung vào tọa độ nguyên để ra quyết định chính xác, không dùng hệ số góc, phép chia hay căn bậc hai. Sau khi học, bạn có thể xử lý mỗi truy vấn giao đoạn trong \(O(1)\) thời gian và tự tạo các ca kiểm thử dễ gây Wrong Answer.

## 2. Phép định hướng bằng tích có hướng

### 2.1. Công thức

Với \(A=(a_x,a_y)\), \(B=(b_x,b_y)\), \(C=(c_x,c_y)\), đặt:

\[
\operatorname{cross}(A,B,C)
=(b_x-a_x)(c_y-a_y)-(b_y-a_y)(c_x-a_x).
\]

Đây là tích có hướng của hai vectơ \(\overrightarrow{AB}\) và \(\overrightarrow{AC}\). Trong hệ tọa độ Descartes thông thường, trục \(y\) hướng lên:

| Giá trị | Vị trí của \(C\) so với hướng \(A\to B\), khi \(A\ne B\) |
|---|---|
| \(>0\) | Bên trái, tạo một lần rẽ ngược chiều kim đồng hồ |
| \(<0\) | Bên phải, tạo một lần rẽ cùng chiều kim đồng hồ |
| \(=0\) | Nằm trên đường thẳng đi qua \(A,B\) |

Ví dụ với \(A=(0,0)\), \(B=(4,0)\):

- \(C=(2,3)\): tích có hướng bằng \(4\cdot3-0\cdot2=12\).
- \(D=(2,-1)\): tích có hướng bằng \(-4\).
- \(E=(7,0)\): tích có hướng bằng \(0\).

Điểm \(E\) thẳng hàng với \(A,B\), nhưng nằm ngoài đoạn \(AB\). Vì vậy, **thẳng hàng chưa đủ để kết luận thuộc đoạn**.

### 2.2. Thẳng hàng và điểm trùng nhau

Ba điểm thẳng hàng khi tích có hướng bằng 0. Nếu có hai điểm trùng nhau, vẫn tồn tại một đường thẳng chứa cả ba điểm, nên kết luận thẳng hàng vẫn phù hợp.

Tuy nhiên, nếu \(A=B\), vectơ \(\overrightarrow{AB}\) bằng 0 và `cross(A, B, P)` bằng 0 với mọi \(P\). Khi đó không tồn tại một hướng \(A\to B\) để phân loại trái/phải, cũng không có một đường thẳng duy nhất do \(A,B\) xác định. Đây là lý do phải xử lý phép kiểm tra **thuộc đoạn** bằng cả tích có hướng và giới hạn tọa độ.

### 2.3. Chỉ cần dấu, không cần trị tuyệt đối

Đối với bài toán này, ta chỉ cần chuẩn hóa kết quả thành \(-1,0,1\):

```cpp
int sign(__int128 value) {
    return (value > 0) - (value < 0);
}
```

Hai giá trị khác 0 trái dấu biểu thị hai điểm nằm ở hai phía khác nhau của một đường thẳng. Không cần lấy góc, tính diện tích thực hay chuyển sang số thực.

## 3. Kiểm tra điểm nằm trên đoạn

Điểm \(P\) thuộc đoạn đóng \(AB\) khi và chỉ khi cả hai điều kiện sau đúng:

\[
\operatorname{cross}(A,B,P)=0
\]

và

\[
\min(a_x,b_x)\le p_x\le\max(a_x,b_x),
\qquad
\min(a_y,b_y)\le p_y\le\max(a_y,b_y).
\]

Điều kiện thứ hai nói rằng \(P\) nằm trong hình chữ nhật bao đoạn, kể cả biên.

### Vì sao cần cả hai?

- **Chỉ kiểm tra hình chữ nhật:** với \(A=(0,0),B=(4,4),P=(1,3)\), điểm nằm trong hình chữ nhật nhưng không nằm trên đường chéo \(AB\).
- **Chỉ kiểm tra thẳng hàng:** với \(A=(0,0),B=(4,4),P=(5,5)\), điểm nằm trên đường thẳng nhưng ngoài đoạn.
- **Kết hợp:** nếu đã thẳng hàng và không vượt ra ngoài hai đầu mút theo cả hai tọa độ, điểm nằm trên đoạn.

Công thức không cần chia theo đoạn ngang, đoạn dọc hay thứ tự của hai đầu mút. Nếu \(A=B\), cả hai khoảng tọa độ đều chỉ chứa một giá trị, nên chỉ điểm \(P=A\) được chấp nhận.

```cpp
bool onSegment(Point a, Point b, Point p) {
    return cross(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}
```

`Point` và `cross` sẽ được định nghĩa đầy đủ trong chương trình ở mục 7.

## 4. Hai đoạn giao nhau: tách chạm biên và cắt thực sự

Đặt bốn dấu định hướng:

\[
\begin{aligned}
s_1&=\operatorname{sign}(\operatorname{cross}(A,B,C)),\\
s_2&=\operatorname{sign}(\operatorname{cross}(A,B,D)),\\
s_3&=\operatorname{sign}(\operatorname{cross}(C,D,A)),\\
s_4&=\operatorname{sign}(\operatorname{cross}(C,D,B)).
\end{aligned}
\]

### 4.1. Có đầu mút nằm trên đoạn còn lại

Trả về đúng nếu một trong bốn điều sau xảy ra:

- \(s_1=0\) và \(C\in AB\).
- \(s_2=0\) và \(D\in AB\).
- \(s_3=0\) và \(A\in CD\).
- \(s_4=0\) và \(B\in CD\).

Nhánh này bao phủ:

- Hai đoạn có chung đầu mút.
- Đầu mút của một đoạn chạm vào giữa đoạn kia, tạo hình chữ T.
- Hai đoạn thẳng hàng và chồng nhau một phần hoặc hoàn toàn.
- Một hoặc cả hai đoạn suy biến thành điểm.

**Vì sao chồng nhau thẳng hàng cũng được bao phủ?** Khi biểu diễn các điểm trên cùng một đường thẳng như một trục một chiều, hai đoạn trở thành hai khoảng đóng. Nếu hai khoảng có giao, đầu trái của phần giao là đầu mút của một trong hai khoảng và nằm trong khoảng còn lại. Do đó phải có ít nhất một đầu mút thuộc đoạn kia.

### 4.2. Cắt thực sự ở phía trong cả hai đoạn

Nếu chưa tìm thấy đầu mút nằm trên đoạn kia, hai đoạn giao nhau khi:

- \(s_1,s_2\) trái dấu và đều khác 0.
- \(s_3,s_4\) trái dấu và đều khác 0.

Nói cách khác, mỗi đoạn phải có hai đầu mút nằm ở hai phía đối nhau của đường thẳng chứa đoạn còn lại.

Không được chỉ kiểm tra cặp \(s_1,s_2\). Ví dụ:

\[
A=(0,0),\ B=(1,0),\ C=(2,-1),\ D=(2,1).
\]

\(C,D\) nằm ở hai phía của đường thẳng \(AB\), nhưng \(CD\) chỉ cắt **phần kéo dài** của \(AB\) tại \((2,0)\). Cả \(A,B\) cùng nằm bên trái đường thẳng có hướng \(CD\), nên cặp kiểm tra thứ hai loại đúng trường hợp này.

### 4.3. Giả mã

```text
Tính s1, s2, s3, s4.

Nếu s1 = 0 và C thuộc AB: trả về đúng.
Nếu s2 = 0 và D thuộc AB: trả về đúng.
Nếu s3 = 0 và A thuộc CD: trả về đúng.
Nếu s4 = 0 và B thuộc CD: trả về đúng.

Trả về:
    s1 và s2 trái dấu khác 0
    VÀ s3 và s4 trái dấu khác 0.
```

Thuật toán có số phép tính không phụ thuộc kích thước tọa độ hay số truy vấn: thời gian \(O(1)\), bộ nhớ phụ \(O(1)\) cho một cặp đoạn.

## 5. Vì sao thuật toán đúng?

Ta xét đầy đủ các kiểu giao của hai đoạn đóng.

**Nếu một đầu mút thuộc đoạn còn lại:** điểm đó là điểm chung, nên trả về đúng là chính xác.

**Nếu hai đoạn không thẳng hàng và giao tại một điểm không phải đầu mút:** giao điểm nằm bên trong cả hai đoạn. Đi qua giao điểm trên đoạn \(CD\), ta chuyển từ một phía của đường thẳng \(AB\) sang phía kia; vì vậy \(s_1,s_2\) trái dấu. Tương tự, \(s_3,s_4\) trái dấu.

**Ngược lại, nếu cả hai cặp dấu đều trái nhau:** \(CD\) cắt đường thẳng \(AB\) tại một điểm nằm trong \(CD\); \(AB\) cắt đường thẳng \(CD\) tại một điểm nằm trong \(AB\). Hai đường thẳng này không song song và có duy nhất một giao điểm, nên hai điểm nói trên là cùng một điểm. Do đó hai đoạn giao nhau.

**Nếu hai đoạn thẳng hàng và có giao:** như lập luận về hai khoảng đóng, phải có một đầu mút thuộc đoạn còn lại. Nhánh đầu đã tìm thấy nó. Nếu thẳng hàng nhưng rời nhau, cả bốn phép thuộc đoạn đều sai và không cặp dấu nào trái nhau, nên trả về sai.

**Nếu có đoạn suy biến:** nó không thể tạo giao cắt thực sự, nhưng giao của nó với đoạn kia, nếu có, chính là một đầu mút nằm trên đoạn kia. Nhánh đầu vẫn xử lý đúng.

Như vậy, thuật toán vừa không bỏ sót giao điểm, vừa không nhận nhầm hai đoạn rời nhau.

## 6. Chọn kiểu số từ ràng buộc

### 6.1. Tích có hướng có thể lớn hơn tọa độ rất nhiều

Nếu mọi tọa độ có trị tuyệt đối không quá \(M\), mỗi hiệu tọa độ có trị tuyệt đối không quá \(2M\). Một chặn trên an toàn là:

\[
|\operatorname{cross}(A,B,C)|\le 8M^2.
\]

Với \(M=10^{12}\), tọa độ và hiệu tọa độ vẫn vừa `long long`, nhưng định thức có thể vượt xa giới hạn khoảng \(9{,}22\cdot10^{18}\) của số nguyên có dấu 64 bit. Chương trình dưới đây dùng `__int128` cho phép trừ, phép nhân và kết quả tích có hướng.

Phải ép kiểu **trước khi** thực hiện phép toán cần kiểu rộng:

```cpp
// Đúng: hiệu và tích đều được tính bằng kiểu 128 bit.
i128 ux = (i128)b.x - a.x;
i128 vy = (i128)c.y - a.y;
i128 product = ux * vy;

// Không an toàn nếu phép nhân bên trong đã tràn long long.
i128 wrong = (b.x - a.x) * (c.y - a.y);
```

Gán một kết quả đã tràn vào kiểu lớn hơn không khôi phục được giá trị đúng. Tràn số nguyên có dấu trong C++ cũng không phải một cách hợp lệ để tính dấu.

`__int128` là phần mở rộng của các trình biên dịch như GCC, không phải kiểu bắt buộc trong ISO C++17. Chọn môi trường GNU++17 khi hệ thống chấm hỗ trợ. Nếu môi trường không có kiểu này, phải dựa vào ràng buộc để chứng minh kiểu nhỏ hơn đủ dùng hoặc chọn kiểu số nguyên lớn phù hợp.

### 6.2. Không nhân hai định thức để so dấu

Công thức toán học thường được viết dưới dạng:

\[
\operatorname{cross}(A,B,C)\cdot\operatorname{cross}(A,B,D)<0.
\]

Nhưng tích của hai định thức còn lớn hơn nhiều. Ngay cả khi từng định thức vừa kiểu đang dùng, tích của chúng vẫn có thể tràn. Hãy chuẩn hóa về dấu hoặc so sánh trực tiếp:

```cpp
bool opposite(int a, int b) {
    return (a < 0 && b > 0) || (a > 0 && b < 0);
}
```

### 6.3. Nếu đề cho số thực

Với tọa độ nguyên, không thêm `EPS`: dấu của định thức được tính chính xác khi kiểu số đủ rộng.

Với tọa độ số thực, sai số có thể khiến giá trị lý thuyết bằng 0 thành một số rất nhỏ. Khi đó cần một chính sách dung sai nhất quán cho cả định hướng và giới hạn tọa độ, phù hợp thang đo và yêu cầu của đề. Không có một hằng số `EPS` duy nhất bảo đảm đúng cho mọi cỡ tọa độ và mọi tình huống gần thẳng hàng. Mã trong bài này có hợp đồng đầu vào là **tọa độ nguyên**, không phải lời giải số thực chỉ bằng cách đổi `long long` sang `double`.

## 7. Bài toán mẫu và lời giải đầy đủ

### Đề bài

Có \(Q\) truy vấn độc lập. Mỗi truy vấn cho hai đoạn đóng \(AB\) và \(CD\). In `YES` nếu chúng có ít nhất một điểm chung, ngược lại in `NO`.

**Ràng buộc:**

- \(1\le Q\le 2\cdot10^5\).
- Mỗi tọa độ là số nguyên có trị tuyệt đối không quá \(10^{12}\).
- Đầu mút có thể trùng nhau.

**Đầu vào:** dòng đầu chứa \(Q\). Mỗi dòng tiếp theo chứa tám số `ax ay bx by cx cy dx dy`.

**Đầu ra:** một dòng `YES` hoặc `NO` cho mỗi truy vấn theo thứ tự đầu vào.

### Ví dụ

```text
Input
8
0 0 4 4 0 4 4 0
0 0 4 0 4 0 6 2
0 0 6 0 2 0 8 0
0 0 2 0 3 0 5 0
0 0 4 0 0 1 4 1
0 0 1 0 2 -1 2 1
2 2 2 2 0 0 4 4
1 1 1 1 2 2 2 2

Output
YES
YES
YES
NO
NO
NO
YES
NO
```

Lần lượt, các truy vấn mô tả: cắt thực sự, chung đầu mút, chồng nhau, thẳng hàng rời nhau, song song rời nhau, chỉ cắt đường kéo dài, điểm nằm trên đoạn và hai điểm khác nhau.

### Cài đặt GNU++17

```cpp
#include <algorithm>
#include <iostream>
using namespace std;

using i64 = long long;
using i128 = __int128;

struct Point {
    i64 x, y;
};

i128 cross(Point a, Point b, Point c) {
    i128 ux = (i128)b.x - a.x;
    i128 uy = (i128)b.y - a.y;
    i128 vx = (i128)c.x - a.x;
    i128 vy = (i128)c.y - a.y;
    return ux * vy - uy * vx;
}

int sign(i128 value) {
    return (value > 0) - (value < 0);
}

bool onSegment(Point a, Point b, Point p) {
    return cross(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}

bool opposite(int a, int b) {
    return (a < 0 && b > 0) || (a > 0 && b < 0);
}

bool intersects(Point a, Point b, Point c, Point d) {
    int s1 = sign(cross(a, b, c));
    int s2 = sign(cross(a, b, d));
    int s3 = sign(cross(c, d, a));
    int s4 = sign(cross(c, d, b));

    if (s1 == 0 && onSegment(a, b, c)) return true;
    if (s2 == 0 && onSegment(a, b, d)) return true;
    if (s3 == 0 && onSegment(c, d, a)) return true;
    if (s4 == 0 && onSegment(c, d, b)) return true;

    return opposite(s1, s2) && opposite(s3, s4);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;
    while (q--) {
        Point a, b, c, d;
        cin >> a.x >> a.y >> b.x >> b.y
            >> c.x >> c.y >> d.x >> d.y;
        cout << (intersects(a, b, c, d) ? "YES" : "NO") << '\n';
    }
    return 0;
}
```

Với giới hạn tọa độ đã nêu, các đại lượng trung gian đều nằm trong kiểu 128 bit có dấu. Không cần tính tọa độ giao điểm để trả lời `YES` hoặc `NO`.

**Độ phức tạp:** mỗi truy vấn \(O(1)\); tổng thời gian \(O(Q)\). Chương trình đọc và xử lý từng truy vấn ngay nên dùng \(O(1)\) bộ nhớ phụ, không lưu cả danh sách truy vấn.

## 8. Đọc đúng yêu cầu về kiểu giao

Cùng một dữ liệu hình học có thể cần những câu trả lời khác nhau tùy đề bài:

| Yêu cầu | Cách hiểu |
|---|---|
| Có điểm chung bất kỳ | Dùng trực tiếp `intersects` ở trên |
| Cắt thực sự, không thẳng hàng, không chạm đầu mút | Chỉ chấp nhận hai cặp dấu trái nhau khác 0 |
| Phân biệt không giao, một điểm, một đoạn | Cần phân loại thêm trường hợp thẳng hàng |
| Tính tọa độ giao điểm | Cần bước dựng giao điểm sau khi kiểm tra; đây là bài toán khác |

Không được hiểu “bỏ trường hợp chạm đầu mút” thành “luôn dùng hai cặp dấu trái nhau” nếu đề vẫn tính phần chồng bên trong của hai đoạn thẳng hàng.

Để phân loại khi cả bốn dấu bằng 0, có thể sắp hai đầu mút mỗi đoạn theo thứ tự từ điển `(x, y)`: so `x` trước, nếu bằng mới so `y`. Trên cùng một đường thẳng, thứ tự này đi dọc theo đường thẳng, kể cả đường thẳng đứng. Gọi \(L\) là đầu nhỏ lớn hơn của hai đoạn, \(R\) là đầu lớn nhỏ hơn của hai đoạn:

- \(L>R\): không giao.
- \(L=R\): giao tại đúng một điểm.
- \(L<R\): giao là đoạn \(LR\) có độ dài dương.

Chỉ áp dụng bước khoảng một chiều này sau khi đã xác nhận trường hợp thẳng hàng; không dùng riêng thứ tự từ điển để kiểm tra giao của các đoạn bất kỳ.

## 9. Tự kiểm thử trước khi nộp

### 9.1. Các nhóm ca bắt buộc

| Nhóm | Hai đoạn mẫu | Kết quả |
|---|---|---|
| Đoạn đứng cắt đoạn ngang | \((2,-3)\)–\((2,3)\), \((0,1)\)–\((4,1)\) | `YES` |
| Chạm hình chữ T | \((0,0)\)–\((4,0)\), \((2,0)\)–\((2,3)\) | `YES` |
| Đoạn này nằm hoàn toàn trong đoạn kia | \((0,0)\)–\((8,0)\), \((2,0)\)–\((3,0)\) | `YES` |
| Hai đoạn trùng nhau nhưng đảo đầu mút | \((0,0)\)–\((4,4)\), \((4,4)\)–\((0,0)\) | `YES` |
| Một điểm nằm trên đường kéo dài | \((5,5)\)–\((5,5)\), \((0,0)\)–\((4,4)\) | `NO` |
| Hai đoạn đều là cùng một điểm | \((1,2)\)–\((1,2)\), \((1,2)\)–\((1,2)\) | `YES` |
| Hai đoạn đứng thẳng hàng nhưng rời | \((2,0)\)–\((2,1)\), \((2,3)\)–\((2,4)\) | `NO` |
| Tích có hướng lớn | \((-10^{12},0)\)–\((10^{12},0)\), \((0,-10^{12})\)–\((0,10^{12})\) | `YES` |

Thêm tọa độ âm và các thứ tự đầu mút đảo ngược để tránh vô tình dựa vào giả định `a.x <= b.x` hoặc `a.y <= b.y`.

### 9.2. Kiểm tra tính bất biến

Với cùng một bộ điểm, kết quả phải giữ nguyên khi:

- Đổi chỗ \(A,B\).
- Đổi chỗ \(C,D\).
- Đổi thứ tự hai đoạn.
- Tịnh tiến tất cả điểm cùng một vectơ, miễn tọa độ mới vẫn trong giới hạn kiểu số và ràng buộc đang kiểm thử.

Nếu đổi hướng một đoạn làm câu trả lời thay đổi, thường bạn đã so dấu sai hoặc chỉ kiểm tra một chiều.

### 9.3. Dùng phản hồi của hệ thống chấm

- **Wrong Answer ở ca biên:** kiểm tra dấu `<=` của hình chữ nhật, các nhánh bằng 0, điểm trùng và đoạn chồng nhau.
- **Sai ở tọa độ lớn:** rà kiểu của từng phép trừ và nhân, không chỉ kiểu của biến nhận kết quả.
- **Sai khi có đoạn đứng:** tìm phép chia cho `bx - ax` hoặc cách dùng hệ số góc không cần thiết.
- **Time Limit Exceeded với nhiều đoạn:** phân biệt bài hỏi một cặp/truy vấn với bài tìm giao trong mọi cặp của \(N\) đoạn. Phép kiểm tra này là \(O(1)\), nhưng gọi cho mọi cặp vẫn tốn \(O(N^2)\); bản thân nó không giải quyết yêu cầu tìm mọi giao điểm trên tập lớn.

## 10. Bài tập tự kiểm tra

### Câu hỏi

1. Với \(A=(1,1),B=(5,3),P=(3,2)\), hãy tính tích có hướng và kết luận \(P\) có thuộc \(AB\) không. Thay \(P\) bằng \((7,4)\) thì điều gì thay đổi?
2. Hai đoạn \((0,0)\)–\((4,4)\) và \((2,2)\)–\((6,6)\) có giao cắt thực sự không? Có giao theo quy ước đoạn đóng của bài không?
3. Vì sao điều kiện `s1 != s2 && s3 != s4` không thay thế được hàm `opposite`? Xét \(A=(0,0),B=(1,0),C=(2,0),D=(0,1)\).
4. Muốn kiểm tra \(P\) nằm **bên trong** đoạn \(AB\), không tính hai đầu mút, có thể sửa hàm `onSegment` như thế nào để vẫn đúng với đoạn đứng?

### Tự đối chiếu

1. Với \(P=(3,2)\), tích có hướng bằng \(4\cdot1-2\cdot2=0\), và \(P\) nằm trong cả hai khoảng tọa độ nên thuộc đoạn. Với \((7,4)\), tích vẫn bằng 0 nhưng tọa độ vượt quá giới hạn của đoạn, nên không thuộc đoạn.
2. Không cắt thực sự vì thẳng hàng, nhưng có giao là đoạn \((2,2)\)–\((4,4)\), nên `intersects` trả `YES`.
3. Các dấu lần lượt là \(0,+1,+1,-1\). Hai cặp đều khác nhau, nhưng \(C\) nằm ngoài \(AB\); đường thẳng \(CD\) chạm đường thẳng \(AB\) ở \(C\), ngoài đoạn \(AB\). Điều kiện sai trên sẽ nhận nhầm là giao. Hàm `opposite` bắt buộc hai dấu khác 0 nên loại được.
4. Kiểm tra `onSegment(a, b, p)` và đồng thời `p` khác `a`, khác `b`. Không thay cả bốn so sánh tọa độ bằng bất đẳng thức nghiêm ngặt: với đoạn đứng, mọi điểm trên đoạn đều có cùng hoành độ. Nếu \(A=B\), phần bên trong không chứa điểm nào và điều kiện loại đầu mút cũng cho kết quả đúng.

## 11. Checklist ghi nhớ

- Chốt rõ đoạn đóng, giao cắt thực sự hay kiểu giao khác mà đề yêu cầu.
- Dùng tích có hướng để kiểm tra thẳng hàng và hai phía, không dùng hệ số góc.
- Điểm thuộc đoạn cần thẳng hàng **và** nằm trong hình chữ nhật bao, kể cả biên.
- Xử lý các đầu mút nằm trên đoạn kia trước, sau đó mới kiểm tra hai cặp dấu trái nhau.
- Không nhân hai định thức để so dấu; không để phép toán tràn trước khi ép kiểu.
- Kiểm thử đoạn suy biến, thẳng hàng chồng/rời, đầu mút đảo chiều và tọa độ lớn.
