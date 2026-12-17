# Làm quen với giao nửa mặt phẳng và các bài toán miền khả thi

## 1. Bài toán nhìn từ các ràng buộc

Giả sử cần chọn hai đại lượng thực \(x,y\). Mỗi điều kiện tuyến tính như

\[
2x+y\le 10
\]

giữ lại một phía của đường thẳng \(2x+y=10\). Phía được giữ, kể cả đường biên, là một **nửa mặt phẳng đóng**. Tập điểm thỏa đồng thời mọi điều kiện là **miền khả thi**:

\[
F=\{(x,y)\mid a_i x+b_i y\le c_i,\quad 1\le i\le n\}.
\]

Bài toán **giao nửa mặt phẳng** (half-plane intersection, HPI) yêu cầu xác định \(F\), hoặc một đại lượng suy ra từ \(F\): có nghiệm hay không, các đỉnh, diện tích, hay giá trị tốt nhất của một biểu thức.

Trong lập trình thi đấu, bước khó thường nằm trước khi cài thuật toán:

- Dịch đúng điều kiện của đề sang dấu bất đẳng thức.
- Phân biệt miền rỗng, miền không bị chặn và miền có diện tích bằng \(0\).
- Nhìn vào giới hạn \(n\) để chọn cách cắt đa giác hay thuật toán HPI nhanh hơn.
- Xử lý đường song song, điểm nằm trên biên và sai số số thực.

Bài này dùng cách **cắt dần một đa giác lồi** để xây dựng trực giác và một lời giải hoàn chỉnh khi đề cho sẵn miền bao hữu hạn. Thuật toán HPI dùng sắp xếp và deque được giới thiệu ở mức ý tưởng để biết khi nào cần chuyển hướng.

## 2. Các tính chất giúp giảm độ khó

### 2.1. Vì sao kết quả luôn lồi?

Một tập \(S\) là lồi nếu đoạn nối hai điểm bất kỳ trong \(S\) cũng nằm trong \(S\). Với hai điểm \(P,Q\) cùng thỏa \(ax+by\le c\), mọi điểm

\[
R=(1-t)P+tQ,\qquad 0\le t\le 1
\]

cũng thỏa, do:

\[
aR_x+bR_y
=(1-t)(aP_x+bP_y)+t(aQ_x+bQ_y)\le c.
\]

Mỗi nửa mặt phẳng đều lồi, nên giao của chúng cũng lồi. Vì thế kết quả không có hai thành phần rời nhau và không có lỗ.

Khi đã bị chặn và có diện tích dương, giao là một đa giác lồi. Các đỉnh của nó xuất hiện tại giao điểm của những đường biên đang thực sự giới hạn miền.

### 2.2. Không chỉ có “một đa giác hoặc rỗng”

| Các ràng buộc ví dụ | Miền khả thi |
|---|---|
| \(x\le 0,\ x\ge 1\) | Rỗng |
| \(x\ge 0\) | Không bị chặn |
| \(0\le x\le 1\) | Dải không bị chặn |
| \(x=0,\ 0\le y\le 1\) | Một đoạn thẳng |
| \(x=0,\ y=0\) | Một điểm |
| \(x\ge0,\ y\ge0,\ x+y\le1\) | Tam giác bị chặn, diện tích dương |

Đẳng thức \(x=0\) có thể viết thành hai nửa mặt phẳng \(x\le0\) và \(-x\le0\).

**Diện tích bằng \(0\) không đồng nghĩa không có nghiệm.** Nếu đề hỏi “có ít nhất một điểm thỏa mãn không?”, không được chỉ kiểm tra diện tích. Nếu đề hỏi diện tích và miền đã được bảo đảm bị chặn, cả miền rỗng lẫn đoạn/điểm đều có diện tích \(0\).

## 3. Hai cách biểu diễn một nửa mặt phẳng

### 3.1. Dạng bất phương trình

Dùng:

\[
ax+by\le c,\qquad (a,b)\ne(0,0).
\]

Với điểm \(P\), đặt:

\[
f(P)=aP_x+bP_y-c.
\]

- \(f(P)<0\): nằm trong phía được giữ.
- \(f(P)=0\): nằm trên đường biên.
- \(f(P)>0\): bị loại.

Muốn đổi \(ax+by\ge c\) sang quy ước trên, phải nhân **cả ba hệ số** với \(-1\).

Ví dụ, \(x\ge0\) được lưu là \(-x\le0\), không phải \(x\le0\).

Nếu dữ liệu có \(a=b=0\), phải xử lý riêng trước khi chuẩn hóa:

- \(c\ge0\): điều kiện luôn đúng.
- \(c<0\): toàn bộ hệ vô nghiệm.

Mã minh họa phía dưới giả sử đề đã loại trường hợp này.

### 3.2. Đường thẳng có hướng và phía bên trái

Một biểu diễn khác là điểm \(P\) trên đường và vectơ hướng \(v\ne(0,0)\). Giữ điểm \(X\) khi:

\[
\operatorname{cross}(v,X-P)\ge0,
\]

trong đó:

\[
\operatorname{cross}((u_x,u_y),(w_x,w_y))=u_xw_y-u_yw_x.
\]

Đây là “giữ phía bên trái khi đi theo hướng \(v\)”. Biểu diễn này thuận tiện khi sắp xếp đường theo góc.

Từ \(ax+by\le c\), chọn \(P\) bất kỳ trên đường biên và:

\[
v=(-b,a).
\]

Khi đó:

\[
\operatorname{cross}(v,X-P)=c-aX_x-bX_y,
\]

nên quy ước phía trái khớp với dấu \(\le\).

Ví dụ, với \(x\le3\), chọn \(P=(3,0)\), \(v=(0,1)\). Khi đi lên theo đường \(x=3\), phần được giữ nằm về bên trái, đúng là phía \(x\le3\).

**Đảo hướng đường sẽ đảo phía được giữ.** Khi chuyển đổi biểu diễn, hãy thử một điểm biết chắc thuộc miền thay vì chỉ nhìn hình.

## 4. Cắt đa giác lồi bằng một nửa mặt phẳng

### 4.1. Khi nào được khởi tạo một hình chữ nhật?

Nếu đề bài quy định:

\[
0\le x\le W,\qquad 0\le y\le H,
\]

ta bắt đầu từ hình chữ nhật:

\[
(0,0),(W,0),(W,H),(0,H)
\]

theo thứ tự ngược chiều kim đồng hồ. Sau đó cắt nó bằng từng điều kiện bổ sung.

Đây là một miền bao **có ý nghĩa trong đề**. Không được tùy tiện thay một bài HPI tổng quát bằng hình vuông \([-B,B]^2\):

- Một nghiệm hợp lệ có thể ở ngoài hình vuông đã chọn.
- Miền không bị chặn có thể biến thành một đa giác hữu hạn giả tạo.
- Diện tích thu được là diện tích sau khi cắt bởi hình vuông, không phải diện tích miền gốc.
- \(B\) quá lớn còn làm phép tính kém ổn định.

Có thể dùng miền bao phụ khi đã chứng minh được giới hạn tọa độ cần thiết cho đúng mục tiêu của bài. Chỉ thấy tọa độ đầu vào nhỏ chưa đủ: hai đường gần song song có thể cắt nhau rất xa.

### 4.2. Xử lý từng cạnh

Giả sử đa giác hiện tại có các đỉnh theo thứ tự vòng quanh. Với mỗi cạnh có hướng \(S\to T\), xét hai đầu mút đối với nửa mặt phẳng mới:

| \(S\) | \(T\) | Thêm vào kết quả |
|---|---|---|
| Trong | Trong | \(T\) |
| Trong | Ngoài | Giao điểm \(I\) của cạnh với đường biên |
| Ngoài | Trong | \(I\), rồi \(T\) |
| Ngoài | Ngoài | Không thêm gì |

“Trong” ở đây bao gồm điểm trên biên.

Trường hợp hai đầu đều ngoài có thể bỏ cả cạnh: với một hàm tuyến tính, nếu \(f(S)>0\) và \(f(T)>0\), mọi điểm trên đoạn cũng có \(f>0\). Đoạn không thể đi vào rồi lại đi ra khỏi cùng một nửa mặt phẳng.

Các đỉnh phát sinh vẫn có thứ tự vòng quanh, nên không cần sắp xếp lại sau mỗi lần cắt.

### 4.3. Công thức giao điểm

Tham số hóa đoạn:

\[
I=S+t(T-S),\qquad 0\le t\le1.
\]

Do \(f\) tuyến tính:

\[
f(I)=f(S)+t(f(T)-f(S)).
\]

Cho \(f(I)=0\), được:

\[
t=\frac{f(S)}{f(S)-f(T)}.
\]

Chỉ dùng công thức này khi cạnh chuyển giữa trong và ngoài. Với phân loại dấu nhất quán, mẫu khác \(0\) và \(t\) nằm trong \([0,1]\).

Không cần chia để tìm giao điểm của mọi cặp đường; chỉ các cạnh đang cắt đường biên mới cần tính giao điểm.

### 4.4. Bất biến và chứng minh đúng

Sau khi xử lý \(k\) điều kiện, đa giác lưu đúng:

\[
P_k=P_0\cap H_1\cap H_2\cap\cdots\cap H_k.
\]

- Ban đầu điều này đúng với \(P_0\).
- Ở bước kế tiếp, quy tắc bốn trường hợp giữ đúng các phần cạnh thuộc nửa mặt phẳng mới và chèn điểm nối tại nơi đi qua đường biên.
- Do đa giác và nửa mặt phẳng đều lồi, phần còn lại cũng lồi; các đỉnh thu được mô tả đúng giao.

Suy ra sau điều kiện cuối, ta có miền khả thi trong miền bao ban đầu. Chứng minh này nói về số học chính xác; cài đặt số thực là một xấp xỉ của phép cắt đó.

### 4.5. Độ phức tạp

Cắt một đa giác có \(m\) đỉnh mất \(O(m)\) thời gian và \(O(m)\) bộ nhớ phụ.

Với miền ban đầu là hình chữ nhật, sau \(i\) lần cắt, số đỉnh không vượt quá \(4+i\): mỗi nửa mặt phẳng thêm nhiều nhất một cạnh biên mới. Tổng thời gian xấu nhất là:

\[
O(4+5+\cdots+(n+3))=O(n^2),
\]

bộ nhớ \(O(n)\). Thực tế đa giác có thể nhỏ hơn nhiều, nhưng không được dùng điều đó để bỏ qua giới hạn xấu nhất.

## 5. Ví dụ đầy đủ: diện tích miền thỏa các giới hạn

### 5.1. Đề mẫu

Cho hình chữ nhật \(0\le x\le W,\ 0\le y\le H\), cùng \(n\) điều kiện:

\[
a_i x+b_i y\le c_i.
\]

Tính diện tích tập điểm trong hình chữ nhật thỏa tất cả điều kiện. Các bất đẳng thức đều không nghiêm ngặt.

**Định dạng đầu vào**

- Dòng đầu: \(W,H,n\).
- \(n\) dòng tiếp theo: \(a_i,b_i,c_i\).

**Giới hạn dùng cho lời giải minh họa**

- \(0<W,H\le10^6\).
- \(0\le n\le2000\).
- \(a_i,b_i,c_i\) là số thực hữu hạn, \((a_i,b_i)\ne(0,0)\).
- Bài chấp nhận sai số số thực; dữ liệu không yêu cầu phân biệt chính xác các đặc trưng hình học nhỏ hơn ngưỡng tính toán.

Mục cuối là giả định của ví dụ học tập, không phải một bảo đảm tự có ở mọi hệ thống chấm. Khi giải đề thật, phải đọc điều kiện sai số và đánh giá lại độ ổn định của lời giải.

**Đầu ra:** diện tích với 10 chữ số sau dấu thập phân.

```text
Input
6 5 2
1 1 7
2 1 10

Output
18.5000000000
```

### 5.2. Tự dựng miền trước khi xem kết quả

Hai điều kiện bổ sung là:

\[
x+y\le7,\qquad 2x+y\le10.
\]

- Trên trục \(Ox\), điều kiện chặt hơn cho \(x\le5\), tạo đỉnh \((5,0)\).
- Giao hai đường \(x+y=7\) và \(2x+y=10\) là \((3,4)\).
- Trên cạnh \(y=5\), điều kiện chặt hơn cho \(x\le2\), tạo đỉnh \((2,5)\).

Miền cuối có các đỉnh:

\[
(0,0),(5,0),(3,4),(2,5),(0,5).
\]

Mỗi đỉnh phải thỏa **tất cả** điều kiện, không chỉ hai đường đã dùng để sinh nó.

Công thức dây giày cho đa giác \(P_0,\ldots,P_{m-1}\) là:

\[
A=\frac12\left|\sum_{i=0}^{m-1}
\operatorname{cross}(P_i,P_{(i+1)\bmod m})\right|.
\]

Ở đây, hai tổng tích chéo là \(45\) và \(8\), nên:

\[
A=\frac{45-8}{2}=18.5.
\]

### 5.3. Cài đặt C++17

Mã dùng `long double`, chuẩn hóa \((a,b)\) về độ dài \(1\) để giá trị \(f(P)\) có đơn vị khoảng cách. Điều này tránh việc nhân toàn bộ bất đẳng thức với một hằng số lớn làm thay đổi ý nghĩa của cùng một `EPS`.

Các giá trị có độ lớn không vượt `EPS` được coi là \(0\). Cùng giá trị đã làm tròn này được dùng cho cả phân loại và tính giao điểm, tránh trường hợp một đầu mút được coi là trong nhưng công thức lại kéo giao điểm ra ngoài đoạn vì hai giá trị thô vẫn cùng dấu.

```cpp
#include <bits/stdc++.h>
using namespace std;

using Real = long double;
constexpr Real EPS = 1e-10L;

struct Point {
    Real x, y;

    Point operator+(const Point& p) const {
        return {x + p.x, y + p.y};
    }

    Point operator-(const Point& p) const {
        return {x - p.x, y - p.y};
    }

    Point operator*(Real t) const {
        return {x * t, y * t};
    }
};

struct HalfPlane {
    Real a, b, c; // a*x + b*y <= c, hypot(a, b) = 1
};

Real cross(Point u, Point v) {
    return u.x * v.y - u.y * v.x;
}

Real value(const HalfPlane& h, Point p) {
    Real z = h.a * p.x + h.b * p.y - h.c;
    return fabsl(z) <= EPS ? 0.0L : z;
}

bool samePoint(Point p, Point q) {
    return hypotl(p.x - q.x, p.y - q.y) <= EPS;
}

void appendUnique(vector<Point>& out, Point p) {
    if (out.empty() || !samePoint(out.back(), p)) {
        out.push_back(p);
    }
}

vector<Point> clip(const vector<Point>& poly,
                   const HalfPlane& h) {
    if (poly.empty()) return {};

    vector<Point> out;
    int m = (int)poly.size();
    out.reserve(m + 1);

    for (int i = 0; i < m; ++i) {
        Point s = poly[i];
        Point t = poly[(i + 1) % m];
        Real fs = value(h, s);
        Real ft = value(h, t);
        bool inS = (fs <= 0);
        bool inT = (ft <= 0);

        if (inS != inT) {
            Real ratio = fs / (fs - ft);
            Point intersection = s + (t - s) * ratio;
            appendUnique(out, intersection);
        }
        if (inT) appendUnique(out, t);
    }

    // Danh sách vòng không lưu lại đỉnh đầu ở cuối.
    if (out.size() > 1 && samePoint(out.front(), out.back())) {
        out.pop_back();
    }
    return out;
}

Real polygonArea(const vector<Point>& poly) {
    if (poly.size() < 3) return 0;

    // Tịnh tiến về poly[0] để giảm triệt tiêu khi tọa độ lớn.
    Real twiceArea = 0;
    for (size_t i = 1; i + 1 < poly.size(); ++i) {
        twiceArea += cross(poly[i] - poly[0],
                           poly[i + 1] - poly[0]);
    }
    return fabsl(twiceArea) / 2;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    Real W, H;
    int n;
    cin >> W >> H >> n;

    vector<Point> poly = {{0, 0}, {W, 0}, {W, H}, {0, H}};

    for (int i = 0; i < n; ++i) {
        Real a, b, c;
        cin >> a >> b >> c;
        Real len = hypotl(a, b); // Đề bảo đảm len > 0.
        HalfPlane h = {a / len, b / len, c / len};

        // Vẫn đọc hết input kể cả khi miền đã rỗng.
        if (!poly.empty()) poly = clip(poly, h);
    }

    cout << fixed << setprecision(10) << polygonArea(poly) << '\n';
    return 0;
}
```

Độ phức tạp: \(O(n^2)\) thời gian xấu nhất, \(O(n)\) bộ nhớ. Không cần lưu toàn bộ các điều kiện vì có thể cắt ngay sau khi đọc.

Hàm diện tích trả \(0\) cho danh sách rỗng, một điểm hoặc một đoạn. Đây là đúng yêu cầu đề mẫu, nhưng không thay thế một lời giải kiểm tra tính khả thi chính xác.

## 6. Số học và các trường hợp dễ sai

### 6.1. EPS không phải một hằng số đúng cho mọi đề

Chuẩn hóa hệ số giúp thống nhất thang đo của phép kiểm tra điểm, nhưng không loại hết sai số. Các tình huống khó vẫn gồm:

- Hai đường gần song song tạo giao điểm rất nhạy với sai số.
- Miền có chiều rộng rất nhỏ so với độ lớn tọa độ.
- Nhiều điều kiện gần như đi qua cùng một đỉnh.
- Diện tích rất nhỏ được tính từ những tọa độ lớn.

`EPS = 1e-10L` trong mã là một lựa chọn minh họa. Ngưỡng gộp điểm cũng có thể làm mất một cạnh rất ngắn. Nếu đề đòi quyết định chính xác miền rỗng hay không, dùng số nguyên cho các phép kiểm tra hướng khi có thể, hoặc số học hữu tỉ/chính xác phù hợp với giới hạn.

Với tọa độ nguyên, tích chéo có thể vượt phạm vi 64 bit. Cần suy ra cận từ giới hạn đề và dùng kiểu đủ rộng như `__int128` khi cận đó phù hợp; không chỉ đổi kiểu sau khi phép nhân đã bị tràn.

### 6.2. Các đường song song không nhất thiết gây lỗi chia

Trong cách cắt đa giác, nếu hai đầu cạnh có cùng giá trị \(f\) thì chúng ở cùng phía và không cần tính giao điểm. Công thức giao chỉ được gọi ở nhánh đổi trạng thái trong/ngoài.

Các ràng buộc song song vẫn có thể mang ý nghĩa rất khác:

- \(x\le5\) và \(x\le3\): chỉ điều kiện thứ hai chặt hơn.
- \(x\le3\) và \(x\ge1\): tạo một dải hợp lệ.
- \(x\le1\) và \(x\ge3\): mâu thuẫn, miền rỗng.
- \(x\le1\) và \(x\ge1\): ép miền xuống một đường thẳng, không phải rỗng.

Không được coi mọi cặp đường song song là “không có nghiệm”.

### 6.3. Biên đóng khác biên mở

Bài này dùng dấu \(\le\), nên điểm trên biên được giữ. Nếu đề dùng dấu \(<\), tính khả thi có thể đổi: \(x<1\) và \(x\ge1\) là vô nghiệm, trong khi thay \(<\) bằng \(\le\) sẽ giữ lại đường \(x=1\).

Diện tích đôi khi không đổi khi thêm hoặc bỏ biên, nhưng câu hỏi tồn tại nghiệm và câu hỏi có đạt giá trị tối ưu hay không có thể đổi. Không dùng EPS để âm thầm thay ý nghĩa toán học của đề.

## 7. Khi nào cần HPI \(O(n\log n)\)?

Cắt dần phù hợp khi \(n\) vừa phải và đã có miền bao hữu hạn hợp lệ. Nếu \(n\) rất lớn, cận \(O(n^2)\) không còn phù hợp.

Thuật toán HPI thường dùng các bước:

1. Biểu diễn mỗi đường có hướng sao cho giữ phía trái.
2. Sắp xếp đường theo góc của vectơ hướng.
3. Với các đường **cùng hướng và song song**, chỉ giữ điều kiện chặt nhất.
4. Duy trì deque các đường còn có thể tạo biên của giao. Trước khi thêm đường mới, bỏ ở hai đầu những đường có giao điểm kề nằm ngoài nửa mặt phẳng mới.
5. Sau khi duyệt, xử lý điều kiện khép vòng và lấy giao điểm các đường kề.

Sau sắp xếp, mỗi đường được đưa vào rồi bỏ khỏi deque nhiều nhất một lần, nên phần xử lý deque có tổng thời gian tuyến tính. Toàn bộ thuật toán là \(O(n\log n)\).

Tuy nhiên, mô tả trên chưa phải mã HPI tổng quát có thể chép thẳng:

- Hai đường song song ngược hướng có thể tạo dải hoặc mâu thuẫn, không xử lý như nhóm cùng hướng.
- Miền không bị chặn không nhất thiết có một vòng đỉnh hữu hạn.
- Miền chỉ là đoạn/điểm cần xử lý suy biến.
- Một số mẫu cài đặt chỉ đúng khi giao bị chặn và có diện tích dương.
- Không được dùng so sánh kiểu “hai góc cách nhau dưới EPS là bằng nhau” một cách tùy tiện trong `sort`; bộ so sánh phải thỏa thứ tự yếu nghiêm ngặt.

Nếu đề chỉ hỏi có nghiệm, một phương pháp quy hoạch tuyến tính hai biến hoặc kiểm tra khả thi chuyên biệt có thể phù hợp hơn việc dựng toàn bộ đa giác. Chọn cấu trúc theo **đầu ra cần tìm**, không chỉ theo việc đề có nhiều bất đẳng thức.

## 8. Miền khả thi liên hệ thế nào với tối ưu?

Giả sử sau khi dựng được một đa giác lồi bị chặn, đề yêu cầu tối đa hóa:

\[
g(x,y)=ux+vy.
\]

Với đa giác có diện tích dương, luôn có ít nhất một đỉnh đạt tối ưu. Nếu cả một cạnh cùng đạt tối ưu, hai đầu cạnh đó cũng đạt tối ưu. Có thể duyệt mọi đỉnh và tính \(g\).

Ví dụ trên, với \(g=3x+2y\):

| Đỉnh | Giá trị \(g\) |
|---|---:|
| \((0,0)\) | \(0\) |
| \((5,0)\) | \(15\) |
| \((3,4)\) | \(17\) |
| \((2,5)\) | \(16\) |
| \((0,5)\) | \(10\) |

Giá trị lớn nhất là \(17\), đạt tại \((3,4)\).

Hai giới hạn cần nhớ:

- **Miền không bị chặn không có nghĩa mọi hàm mục tiêu đều không bị chặn.** Chẳng hạn, trên \(x\ge0,y\ge0\), giá trị nhỏ nhất của \(x+y\) vẫn là \(0\).
- **Nghiệm thực không phải nghiệm nguyên.** Nếu đề yêu cầu \(x,y\) nguyên, không được lấy một đỉnh thực rồi làm tròn tùy ý; điểm sau làm tròn có thể vi phạm ràng buộc hoặc không tối ưu.

## 9. Tự kiểm thử trước khi nộp

Thay vì chỉ thử hình cắt chéo đẹp, hãy xây dựng các nhóm ca có đáp án dễ suy ra:

| Nhóm kiểm thử trong hình chữ nhật \([0,6]\times[0,5]\) | Kết quả mong đợi |
|---|---|
| Không có điều kiện bổ sung | Diện tích \(30\) |
| Thêm \(x\le10\) | Không thay đổi miền |
| Thêm \(x\le3\) | Hình chữ nhật, diện tích \(15\) |
| Thêm \(x\le-1\) | Rỗng, diện tích \(0\) |
| Thêm \(x\le0\) | Đoạn trên trục \(Oy\), diện tích \(0\) |
| Thêm \(x+y\le0\) | Chỉ còn \((0,0)\), diện tích \(0\) |
| Lặp cùng một điều kiện nhiều lần | Không thay đổi kết quả sau lần đầu |
| Thêm \(x\le1\) và \(x\ge3\) | Rỗng dù hai đường không cắt nhau |

Các phép thử biến đổi cũng hữu ích:

- Đảo thứ tự các ràng buộc: diện tích phải gần như không đổi.
- Nhân \((a,b,c)\) của một điều kiện với cùng hằng số **dương**: miền phải không đổi.
- Thêm một điều kiện: diện tích không được tăng ngoài sai số.
- Với miền không rỗng, kiểm tra lại mọi đỉnh đầu ra trên mọi điều kiện bằng ngưỡng hợp lý.
- Kết quả phải nằm trong \([0,WH]\), cho phép sai số nhỏ.

Khi hệ thống chấm trả **WA**, kiểm tra dấu, giữ biên, ca suy biến và việc có dùng miền bao giả hay không. Khi **TLE**, so lại số đỉnh trung gian và cận \(O(n^2)\), không chỉ tối ưu thao tác nhập/xuất. Khi có **NaN** hoặc lỗi chạy, kiểm tra điều kiện chuẩn hóa và việc tính giao ở các cạnh không thực sự đổi phía.

## 10. Bài tập ngắn và tự đối chiếu

### Bài tập

1. Viết \(3x-2y\ge4\) theo dạng \(ax+by\le c\). Chọn một vectơ hướng sao cho giữ phía trái.
2. Trong hình vuông \([0,4]\times[0,4]\), thêm \(x+y\le4\). Tìm miền và diện tích.
3. Thêm tiếp \(x+y\ge4\) vào bài 2. Miền có rỗng không? Diện tích bằng bao nhiêu?
4. Vì sao lấy giao mọi cặp đường rồi giữ những giao điểm hợp lệ chưa đủ để kết luận một hệ nửa mặt phẳng tổng quát vô nghiệm?

### Tự đối chiếu

1. \(-3x+2y\le-4\), nên có thể chọn \(v=(-2,-3)\). Chẳng hạn \(P=(2,1)\) nằm trên biên.
2. Tam giác có các đỉnh \((0,0),(4,0),(0,4)\), diện tích \(8\).
3. Chỉ còn đoạn nối \((4,0)\) và \((0,4)\). Có vô số nghiệm thực nhưng diện tích bằng \(0\).
4. Hệ có thể khả thi mà không có đỉnh: ví dụ một nửa mặt phẳng hoặc một dải giữa hai đường song song. Ngoài ra, thử mọi cặp rồi kiểm tra từng giao điểm trên mọi ràng buộc có thể tốn \(O(n^3)\).

## Ghi nhớ

Giao nửa mặt phẳng là cách biến nhiều bất đẳng thức tuyến tính hai biến thành một miền hình học lồi. Khi đề có miền bao hữu hạn và số ràng buộc vừa phải, cắt đa giác là điểm bắt đầu rõ ràng: giữ phần hợp lệ của từng cạnh, sinh giao điểm khi đi qua biên, rồi tính đại lượng đề hỏi.

Trước khi viết mã, chốt ba điều: **phía nào được giữ, miền có được bảo đảm bị chặn không, và đề hỏi diện tích hay tính khả thi**. Ba câu này quyết định cả thuật toán lẫn cách xử lý những ca có diện tích bằng \(0\).
