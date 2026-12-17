# Liên hệ ghép cặp với phủ đỉnh và các bài toán chọn tập

## 1. Một bài ghép cặp có thể giải một bài chọn tập

Cho một đồ thị mô tả các cặp đối tượng không được chọn đồng thời. Ta muốn chọn nhiều đối tượng nhất mà không có xung đột.

Hoặc ngược lại, ta muốn loại ít đối tượng nhất để mọi xung đột đều bị loại ít nhất một đầu.

Hai cách diễn đạt này lần lượt dẫn tới:

- **Tập độc lập lớn nhất:** chọn nhiều đỉnh, không có cạnh nằm trọn trong tập.
- **Phủ đỉnh nhỏ nhất:** chọn ít đỉnh sao cho mỗi cạnh có ít nhất một đầu được chọn.

Trên đồ thị tổng quát, chúng không tự trở thành bài ghép cặp đơn giản. Nhưng nếu đồ thị là **hai phía**, một liên hệ mạnh xuất hiện:

> Kích thước ghép cặp lớn nhất bằng kích thước phủ đỉnh nhỏ nhất.

Đây là định lý Kőnig. Nó không chỉ cho một công thức về số lượng. Sau khi có ghép cặp lớn nhất, ta còn dựng được một phủ đỉnh nhỏ nhất bằng một lần duyệt theo các cạnh luân phiên.

Lấy phần bù của phủ đó cho tập độc lập lớn nhất.

Trong lập trình thi đấu, quy trình thường là:

1. Nhận ra cấu trúc hai phía của quan hệ xung đột.
2. Tìm ghép cặp lớn nhất.
3. Dựng phủ đỉnh bằng đường luân phiên.
4. Chuyển phủ hoặc phần bù về những đối tượng cần chọn của đề gốc.

Bài học trình bày cả giá trị lẫn cách khôi phục tập, phân biệt trường hợp không trọng số với có trọng số, và nêu các điều kiện cần giữ khi áp dụng sang phủ cạnh hoặc phủ đường đi.

## 2. Đồ thị hai phía và quy ước đầu vào

### 2.1. Hai tập đỉnh rời nhau

Đồ thị hai phía:

\[
G=(L\cup R,E),
\qquad L\cap R=\varnothing,
\]

với mỗi cạnh nối một đỉnh trong L tới một đỉnh trong R.

Dùng:

- \(n_L=|L|\), các mã trái từ \(0\) tới \(n_L-1\).
- \(n_R=|R|\), các mã phải từ \(0\) tới \(n_R-1\).

Mã \(2\) ở phía trái và mã \(2\) ở phía phải là **hai đỉnh khác nhau**. Khi in nghiệm hoặc chuyển sang một mạng luồng, phải giữ rõ phía hoặc dùng một phép đánh số toàn cục không trùng.

Một cạnh đầu vào được ghi dưới dạng cặp \((u,v)\), với \(u\in L,v\in R\). Trong bài ghép cặp, nó là quan hệ kề giữa hai phía. Việc cài đặt đường luân phiên tạo hướng đi tạm không biến bài gốc thành bài ghép cặp có hướng.

### 2.2. Không phải mọi đồ thị xung đột đều hai phía

Tam giác có ba cạnh:

~~~text
a -- b
 \  /
   c
~~~

không chia được thành hai phía. Nếu ép tùy ý a,b vào trái, c vào phải rồi bỏ cạnh a-b, ta đã làm mất một xung đột của đề.

Nếu đầu vào chưa cho hai phía, có thể tô hai màu trên mọi thành phần để kiểm tra tính hai phía. Nếu gặp cạnh nối hai đỉnh cùng màu, không dùng định lý Kőnig như thể điều kiện vẫn đúng.

Nếu đề bảo đảm hai phía bằng bản chất đối tượng, chẳng hạn người-công việc, học sinh-chủ đề hoặc ô bàn cờ chia theo parity, hãy giải thích vì sao mọi cạnh đều đi giữa hai loại đó.

### 2.3. Đỉnh cô lập và cạnh song song

Đỉnh cô lập:

- Không thể tham gia ghép cặp.
- Không cần có trong một phủ đỉnh nhỏ nhất.
- Có thể và nên có trong một tập độc lập lớn nhất theo số lượng.

Cạnh song song giữa cùng cặp đầu mút không thay đổi kích thước các bài không trọng số trong phần chính. Có thể giữ các bản ghi lặp hoặc loại trùng đúng cách.

Khuyên không thuộc đồ thị hai phía theo định nghĩa thông thường, vì nó nối một đỉnh với chính nó. Nếu đề có khuyên, cần xử lý mô hình riêng; không đưa nó vào cặp chỉ số trái-phải rồi coi đó vẫn là cùng một đỉnh.

## 3. Bốn khái niệm chọn cạnh, chọn đỉnh cần tách biệt

### 3.1. Ghép cặp

Một **ghép cặp** \(M\subseteq E\) là tập cạnh không có hai cạnh nào chung đầu mút.

Mỗi đỉnh tham gia nhiều nhất một cạnh của M.

Ghép cặp lớn nhất là ghép cặp có **nhiều cạnh nhất**, ký hiệu kích thước:

\[
\nu(G).
\]

Nếu có trọng số và cần tổng trọng số tối ưu, đó là một mục tiêu khác. Bộ giải tối đa số cạnh không tự tối đa lợi ích.

### 3.2. Phủ đỉnh

Một **phủ đỉnh** \(C\subseteq V\) thỏa:

\[
\forall\{u,v\}\in E:\quad u\in C\ \text{hoặc}\ v\in C.
\]

Chọn cả hai đầu một cạnh vẫn hợp lệ.

Phủ đỉnh nhỏ nhất theo số đỉnh có kích thước:

\[
\tau(G).
\]

Phủ đỉnh là chọn **đỉnh để phủ các cạnh**, không phải chọn đỉnh để mọi đỉnh khác đều có hàng xóm được chọn. Điều kiện sau là một bài thống trị khác.

### 3.3. Tập độc lập

Một **tập độc lập** \(I\subseteq V\) không chứa hai đầu của bất kỳ cạnh nào:

\[
\forall\{u,v\}\in E:\quad
\text{không có đồng thời }u,v\in I.
\]

Kích thước lớn nhất:

\[
\alpha(G).
\]

Đây là cách mô hình hóa “chọn nhiều đối tượng nhất, không có cặp xung đột”.

Không nhầm với một tập độc lập cực đại theo bao hàm: không thêm được đỉnh nào nữa chưa chắc đã có nhiều đỉnh nhất.

### 3.4. Phủ cạnh

Một **phủ cạnh** là tập cạnh sao cho mỗi đỉnh là đầu mút của ít nhất một cạnh được chọn.

Đây là chọn cạnh để phủ **đỉnh**, khác với phủ đỉnh.

Nếu có đỉnh cô lập, không tồn tại phủ cạnh toàn bộ đỉnh theo định nghĩa này. Trong khi đó, phủ đỉnh luôn tồn tại, chẳng hạn chọn tất cả đỉnh.

Bảng tóm tắt:

| Bài toán | Chọn gì? | Điều kiện chính |
|---|---|---|
| Ghép cặp | Cạnh | Không chung đầu mút |
| Phủ đỉnh | Đỉnh | Mỗi cạnh được chọn ít nhất một đầu |
| Tập độc lập | Đỉnh | Không cạnh nào có cả hai đầu trong tập |
| Phủ cạnh | Cạnh | Mỗi đỉnh kề ít nhất một cạnh được chọn |

## 4. Hai liên hệ đúng trên mọi đồ thị vô hướng

### 4.1. Mọi phủ đỉnh có ít nhất số cạnh của một ghép cặp

Lấy một ghép cặp M và một phủ đỉnh C.

Mỗi cạnh trong M phải có một đầu được chọn vào C. Các cạnh M không chung đỉnh, nên một đỉnh của C không thể cùng lúc làm đầu của hai cạnh ghép khác nhau.

Do đó:

\[
|C|\ge|M|.
\]

Đặc biệt:

\[
\tau(G)\ge\nu(G).
\]

Đây là một cận dưới cho phủ đỉnh trên mọi đồ thị, chưa cần giả thiết hai phía.

### 4.2. Phần bù phủ đỉnh là tập độc lập

Với \(C\subseteq V\), đặt:

\[
I=V\setminus C.
\]

Nếu C phủ mọi cạnh, không cạnh nào có cả hai đầu ngoài C, nên I độc lập.

Ngược lại, nếu I độc lập, mỗi cạnh có ít nhất một đầu ngoài I, nên phần bù là phủ đỉnh.

Vì hai tập bù có tổng kích thước \(|V|\):

\[
\alpha(G)+\tau(G)=|V|.
\]

Quan hệ này đúng trên mọi đồ thị vô hướng. Chỗ cần giả thiết hai phía là bước tính \(\tau\) từ \(\nu\).

### 4.3. Tam giác cho thấy không được bỏ điều kiện hai phía

Tam giác có:

\[
\nu(G)=1,\qquad \tau(G)=2,\qquad \alpha(G)=1.
\]

Bất đẳng thức \(\tau\ge\nu\) và đẳng thức \(\alpha+\tau=3\) đều đúng.

Nhưng \(\tau=\nu\) sai. Nếu dùng công thức \(|V|-\nu\) để tìm tập độc lập trên tam giác, sẽ báo \(2\), trong khi chọn bất kỳ hai đỉnh đều có xung đột.

## 5. Ghép cặp lớn nhất và đường tăng luân phiên

### 5.1. Cạnh đang ghép và chưa ghép

Giữ:

- `matchL[u]` là đỉnh phải đang ghép với u, hoặc \(-1\).
- `matchR[v]` là đỉnh trái đang ghép với v, hoặc \(-1\).

Hai mảng phải nhất quán:

\[
matchL[u]=v\iff matchR[v]=u.
\]

Một cạnh thuộc matching nếu đúng cặp hai đầu đang ghép.

### 5.2. Hướng luân phiên dùng để tìm đường tăng

Từ một đỉnh trái chưa ghép:

- Đi từ trái sang phải bằng cạnh **chưa thuộc matching**.
- Từ một đỉnh phải đã ghép, đi về trái theo **cạnh đang ghép duy nhất**.

Nếu tới một đỉnh phải chưa ghép, có đường tăng.

Đường bắt đầu và kết thúc ở đỉnh chưa ghép, các cạnh xen kẽ:

~~~text
chưa ghép, đang ghép, chưa ghép, ..., chưa ghép
~~~

Đổi trạng thái mọi cạnh trên đường:

- Cạnh chưa ghép trở thành ghép.
- Cạnh đang ghép bị bỏ.

Số cạnh ghép tăng đúng \(1\), vì đường có nhiều hơn một cạnh chưa ghép so với cạnh đang ghép.

### 5.3. Ví dụ phải đổi một cặp cũ

Hai đỉnh trái a,b, hai đỉnh phải x,y. Các cạnh:

~~~text
a -- x
a -- y
b -- x
~~~

Nếu đang ghép a-x, b chưa ghép, đường tăng là:

~~~text
b -> x -> a -> y
~~~

- Thêm b-x.
- Bỏ a-x.
- Thêm a-y.

Matching từ một cạnh thành hai cạnh.

Chỉ ghép một đỉnh với hàng xóm phải đang rảnh mà không cho đổi cặp cũ có thể dừng ở một matching không lớn nhất.

### 5.4. “Không thêm trực tiếp được” khác “không có đường tăng”

Một matching cực đại theo bao hàm không còn cạnh nối hai đỉnh rảnh để thêm ngay, nhưng vẫn có thể có đường tăng dài hơn.

Định lý đường tăng cho biết matching là lớn nhất khi và chỉ khi không còn đường tăng.

Phần dựng phủ đỉnh tiếp theo cần một **matching lớn nhất**, không chỉ một matching được tạo tham lam rồi không thêm trực tiếp được.

## 6. Dựng phủ đỉnh nhỏ nhất bằng đường luân phiên

### 6.1. Bắt đầu từ mọi đỉnh trái chưa ghép

Sau khi có matching lớn nhất M:

1. Lấy tất cả đỉnh trái chưa ghép làm nguồn duyệt.
2. Đi từ trái sang phải qua cạnh không nằm trong M.
3. Đi từ phải sang trái qua cạnh nằm trong M.

Gọi:

- \(Z_L\): những đỉnh trái tới được.
- \(Z_R\): những đỉnh phải tới được.

Phép duyệt không làm thay đổi matching. Nó chỉ xác định hai tập tới được trong đồ thị luân phiên của matching cuối.

Nếu đã có một mảng visited từ lần tìm đường tăng trước, nên tạo lại dấu thăm cho phép dựng phủ. Nguồn của phép duyệt là **mọi đỉnh trái còn chưa ghép ở trạng thái cuối**, không phải một gốc cũ bất kỳ.

### 6.2. Công thức phủ đỉnh

Đặt:

\[
C=(L\setminus Z_L)\cup Z_R.
\]

Nghĩa là:

- Chọn các đỉnh trái **không tới được**.
- Chọn các đỉnh phải **tới được**.

Không lấy \(Z_L\cup Z_R\), cũng không đảo cả hai phía.

Phần bù:

\[
I=Z_L\cup(R\setminus Z_R)
\]

là tập độc lập lớn nhất mà ta sẽ chứng minh.

### 6.3. Vì sao C phủ mọi cạnh?

Giả sử có cạnh \(u-v\), \(u\in L,v\in R\), không được C phủ.

Khi đó:

\[
u\in Z_L,\qquad v\notin Z_R.
\]

Xét hai trường hợp.

**Cạnh u-v chưa nằm trong matching.**

Từ u tới được, phép duyệt được đi qua cạnh chưa ghép sang v. Vậy v phải thuộc \(Z_R\), mâu thuẫn.

**Cạnh u-v nằm trong matching.**

Nếu u là đỉnh trái được ghép, nó không thuộc các nguồn chưa ghép. Muốn tới u theo hướng luân phiên, phép duyệt phải đi từ chính đỉnh phải đang ghép với nó, tức v. Vậy v cũng phải tới được.

Không thể có u chưa ghép mà cạnh u-v lại thuộc matching.

Mọi trường hợp đều mâu thuẫn, nên không có cạnh nào không được phủ.

### 6.4. Không có đỉnh phải chưa ghép trong ZR

Nếu một đỉnh phải rảnh thuộc \(Z_R\), đã có đường luân phiên từ một đỉnh trái rảnh tới nó.

Đó chính là một đường tăng, trái với giả thiết M lớn nhất.

Vì vậy, mọi đỉnh trong \(Z_R\) đều đã được ghép.

Đây là nơi dùng tính **lớn nhất** của matching. Matching tham lam chỉ cực đại theo bao hàm chưa bảo đảm điều này.

### 6.5. Mỗi cạnh matching đóng góp đúng một đỉnh vào C

Với một cặp matching u-v:

\[
u\in Z_L\iff v\in Z_R.
\]

- Nếu v tới được, đi theo cạnh matching từ v sang u nên u tới được.
- Nếu u được ghép và tới được, lập luận ở mục 6.3 cho v tới được.

Do đó:

- Cả hai cùng tới được: C chọn v, không chọn u.
- Cả hai cùng không tới được: C chọn u, không chọn v.

Mỗi cạnh matching có đúng một đầu trong C.

Không có đỉnh chưa ghép nào nằm trong C:

- Đỉnh trái chưa ghép là nguồn duyệt, thuộc \(Z_L\), nên không được chọn vào C.
- Đỉnh phải chưa ghép không thuộc \(Z_R\), nên cũng không được chọn vào C.

Suy ra:

\[
|C|=|M|.
\]

### 6.6. Kết luận định lý Kőnig và tập độc lập

Mọi phủ đỉnh có kích thước ít nhất \(|M|\). Ta vừa dựng một phủ đạt đúng \(|M|\), nên:

\[
\tau(G)=\nu(G)
\]

trên đồ thị hai phía.

Từ quan hệ bù:

\[
\alpha(G)
=
|L|+|R|-\nu(G).
\]

Tập:

\[
I=Z_L\cup(R\setminus Z_R)
\]

đạt kích thước đó và không chứa xung đột.

Matching M và phủ C có cùng kích thước cũng là một **chứng chỉ tối ưu**: bộ kiểm tra chỉ cần xác nhận M là matching, C phủ mọi cạnh và \(|M|=|C|\), không cần chạy lại đúng mọi bước tìm đường tăng.

## 7. Ví dụ khôi phục trên một đồ thị không ghép hết phía trái

Có:

~~~text
L = {a,b,c}
R = {x,y}

Cạnh:
a -- x
b -- x
b -- y
c -- y
~~~

Một matching lớn nhất:

~~~text
a -- x
b -- y
~~~

Đỉnh c bên trái chưa ghép. Duyệt luân phiên:

~~~text
c -> y -> b -> x -> a
~~~

Trong đó:

- c-y và b-x là cạnh chưa ghép.
- y-b và x-a là cạnh đang ghép, đi từ phải về trái.

Vì vậy:

\[
Z_L=\{a,b,c\},\qquad Z_R=\{x,y\}.
\]

Phủ nhỏ nhất:

\[
C=(L\setminus Z_L)\cup Z_R=\{x,y\}.
\]

Tập độc lập lớn nhất:

\[
I=\{a,b,c\}.
\]

Kích thước:

\[
\nu=2,\quad\tau=2,\quad\alpha=5-2=3.
\]

Không thể lấy tất cả các đầu mút cạnh matching làm phủ nhỏ nhất: tập \(\{a,b,x,y\}\) có bốn đỉnh, thừa so với phủ hai đỉnh vừa dựng.

### 7.1. Khi mọi đỉnh trái đều được ghép

Không có nguồn trái rảnh, nên hai tập Z rỗng. Công thức trả:

\[
C=L.
\]

Vì matching có \(n_L\) cạnh, mọi phủ cần ít nhất \(n_L\) đỉnh. Chọn toàn bộ L đúng là một phủ nhỏ nhất.

Điều này không có nghĩa phủ nhỏ nhất duy nhất phải là L; có thể tồn tại phủ khác cùng kích thước.

### 7.2. Đỉnh cô lập được xử lý tự nhiên

Một đỉnh trái cô lập chưa ghép thuộc \(Z_L\), nên không nằm trong C và nằm trong I.

Một đỉnh phải cô lập không tới được từ nguồn luân phiên, nên không thuộc \(Z_R\), cũng không nằm trong C và nằm trong I.

Không cần thêm cạnh giả để buộc các đỉnh cô lập được ghép hoặc được phủ. Bài phủ đỉnh chỉ cần phủ các cạnh thật.

## 8. Chương trình C++17: matching, phủ đỉnh và tập độc lập

### 8.1. Thuật toán matching dùng để minh họa

Mỗi vòng:

1. BFS từ mọi đỉnh trái chưa ghép.
2. Tìm một đỉnh phải chưa ghép qua hướng luân phiên.
3. Đảo trạng thái dọc đường.
4. Lặp cho tới khi BFS không tìm được đường tăng.

Đây là cách tìm từng đường tăng, không phải Hopcroft–Karp. Nó dùng vòng lặp, không tạo chuỗi gọi DFS sâu.

Gọi \(V=n_L+n_R\), \(E=m\), matching tối đa có \(\nu\) cạnh. Mỗi lần tăng thêm một cạnh, nên có tối đa \(\nu\) lần tăng và một lượt tìm thất bại cuối.

Cận của cách viết này:

\[
O((\nu+1)(V+E)).
\]

Lượt dựng phủ sau matching là \(O(V+E)\), bộ nhớ \(O(V+E)\).

Nếu đề lớn hơn, có thể thay phần tìm matching bằng Hopcroft–Karp với cận cải thiện theo \(\sqrt V\). Phép dựng phủ từ matching lớn nhất vẫn giữ nguyên.

### 8.2. Định dạng đầu vào

~~~text
nL nR m
m dòng: u v
~~~

Ràng buộc minh họa:

- \(0\le n_L,n_R\le600\).
- \(0\le m\le40\,000\).
- Mỗi cạnh có đầu trái u và đầu phải v trong miền tương ứng.
- Có thể có cặp cạnh lặp.
- Nếu một phía rỗng thì \(m=0\).
- Đầu vào hợp lệ.

Chương trình in matching, phủ đỉnh và tập độc lập. Mỗi tập đỉnh được chia thành danh sách phía trái và phải để không nhầm hai đỉnh cùng mã.

### 8.3. Mã nguồn

~~~cpp
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

class BipartiteMatching {
private:
    int nL;
    int nR;
    vector<vector<int>> adj;

    bool augment_once() {
        vector<char> seenLeft(nL, false);
        vector<int> parentRight(nR, -1);
        queue<int> q;

        for (int u = 0; u < nL; ++u) {
            if (matchL[u] == -1) {
                seenLeft[u] = true;
                q.push(u);
            }
        }

        int lastRight = -1;

        while (!q.empty() && lastRight == -1) {
            int u = q.front();
            q.pop();

            for (int v : adj[u]) {
                // Đi trái -> phải chỉ qua cặp chưa ghép.
                if (matchL[u] == v || parentRight[v] != -1) {
                    continue;
                }

                parentRight[v] = u;

                if (matchR[v] == -1) {
                    lastRight = v;
                    break;
                }

                int nextLeft = matchR[v];
                if (!seenLeft[nextLeft]) {
                    seenLeft[nextLeft] = true;
                    q.push(nextLeft);
                }
            }
        }

        if (lastRight == -1) {
            return false;
        }

        // Đi ngược đường và đổi cặp.
        int v = lastRight;
        while (v != -1) {
            int u = parentRight[v];
            int previousRight = matchL[u];

            matchL[u] = v;
            matchR[v] = u;

            v = previousRight;
        }

        return true;
    }

public:
    vector<int> matchL;
    vector<int> matchR;

    BipartiteMatching(int leftCount, int rightCount)
        : nL(leftCount), nR(rightCount), adj(nL),
          matchL(nL, -1), matchR(nR, -1) {}

    void add_edge(int u, int v) {
        adj[u].push_back(v);
    }

    int maximum_matching() {
        int size = 0;
        for (int u = 0; u < nL; ++u) {
            size += (matchL[u] != -1);
        }

        while (augment_once()) {
            ++size;
        }
        return size;
    }

    // Gọi sau khi matching đã lớn nhất.
    void alternating_reachable(vector<char>& zL,
                               vector<char>& zR) const {
        zL.assign(nL, false);
        zR.assign(nR, false);
        queue<int> q;

        for (int u = 0; u < nL; ++u) {
            if (matchL[u] == -1) {
                zL[u] = true;
                q.push(u);
            }
        }

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int v : adj[u]) {
                if (matchL[u] == v || zR[v]) {
                    continue;
                }

                zR[v] = true;

                if (matchR[v] != -1 && !zL[matchR[v]]) {
                    zL[matchR[v]] = true;
                    q.push(matchR[v]);
                }
            }
        }
    }
};

void print_set(const char* label, const vector<int>& vertices) {
    cout << label << ' ' << vertices.size();
    for (int v : vertices) {
        cout << ' ' << v;
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int nL, nR, m;
    cin >> nL >> nR >> m;

    BipartiteMatching solver(nL, nR);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        solver.add_edge(u, v);
    }

    int matchingSize = solver.maximum_matching();

    vector<char> zL, zR;
    solver.alternating_reachable(zL, zR);

    vector<int> coverL, coverR;
    vector<int> independentL, independentR;

    for (int u = 0; u < nL; ++u) {
        if (zL[u]) {
            independentL.push_back(u);
        } else {
            coverL.push_back(u);
        }
    }

    for (int v = 0; v < nR; ++v) {
        if (zR[v]) {
            coverR.push_back(v);
        } else {
            independentR.push_back(v);
        }
    }

    cout << "MATCHING " << matchingSize << '\n';
    for (int u = 0; u < nL; ++u) {
        if (solver.matchL[u] != -1) {
            cout << u << ' ' << solver.matchL[u] << '\n';
        }
    }

    cout << "COVER " << coverL.size() + coverR.size() << '\n';
    print_set("COVER_LEFT", coverL);
    print_set("COVER_RIGHT", coverR);

    cout << "INDEPENDENT "
         << independentL.size() + independentR.size() << '\n';
    print_set("INDEPENDENT_LEFT", independentL);
    print_set("INDEPENDENT_RIGHT", independentR);

    return 0;
}
~~~

### 8.4. Vì sao parentRight đủ để khôi phục đường tăng?

Khi BFS tới một đỉnh phải v qua cạnh chưa ghép từ u, lưu `parentRight[v] = u`.

Nếu u đã được ghép trước lần tăng, cạnh matching cũ của u cho biết đỉnh phải đứng ngay trước u trên đường luân phiên. Vì vậy:

~~~text
v -> parentRight[v] -> matchL[parentRight[v]] cũ -> ...
~~~

dẫn ngược về một đỉnh trái ban đầu chưa ghép.

Trước khi đổi `matchL[u]`, mã sao chép giá trị cũ vào `previousRight`. Không đọc lại nó sau khi đã ghi đè để tìm bước trước.

Đỉnh trái đầu đường có giá trị cũ \(-1\), làm vòng lặp kết thúc.

### 8.5. Dữ liệu matching phải được dùng nhất quán

Trong vòng đổi cặp, một liên kết cũ có thể tạm thời chờ được thay ở bước ngược tiếp theo. Sau khi hoàn tất toàn đường:

\[
matchL[u]=v\iff matchR[v]=u
\]

lại đúng với mọi cặp.

Không gọi truy vấn hay kiểm tra matching giữa các phép gán của cùng một lần đảo đường như thể đó là một nghiệm đã hoàn chỉnh.

Các mảng matching được để công khai trong ví dụ để in nghiệm. Khi dùng lại lớp, không sửa chúng từ bên ngoài rồi tiếp tục gọi hàm mà không giữ các bất biến.

### 8.6. Ví dụ đầu vào và đầu ra

~~~text
3 2 4
0 0
1 0
1 1
2 1
~~~

Đầu ra theo thứ tự duyệt của chương trình:

~~~text
MATCHING 2
0 0
1 1
COVER 2
COVER_LEFT 0
COVER_RIGHT 2 0 1
INDEPENDENT 3
INDEPENDENT_LEFT 3 0 1 2
INDEPENDENT_RIGHT 0
~~~

Dòng `COVER_LEFT 0` nghĩa là không đỉnh trái nào được chọn vào phủ, không phải chọn đỉnh mã \(0\).

Matching và phủ khác có thể hợp lệ nếu cùng đạt các điều kiện của bài. Nhãn đầu ra trong ví dụ chỉ để quan sát; khi nộp bài, đổi về đúng định dạng yêu cầu.

## 9. Mô hình chọn tập không có xung đột

### 9.1. Mỗi đối tượng là một đỉnh

Giả sử có N đối tượng. Một số cặp không được đồng thời xuất hiện trong tập chọn.

Tạo một đỉnh cho mỗi đối tượng, thêm một cạnh cho mỗi cặp xung đột.

Một tập không vi phạm chính là tập độc lập. Nếu đồ thị xung đột hai phía:

\[
\text{số đối tượng chọn nhiều nhất}
=
N-\nu(G).
\]

Muốn in các đối tượng được chọn, lấy phần bù của phủ nhỏ nhất, không lấy các đỉnh chưa ghép của một matching tùy ý.

Các đỉnh đã ghép vẫn có thể nằm trong tập độc lập lớn nhất. Công thức khôi phục dựa trên Z, không chỉ trên trạng thái ghép/rảnh riêng của từng đỉnh.

### 9.2. Loại ít đối tượng nhất để xóa hết xung đột

Nếu đề hỏi loại ít đỉnh nhất sao cho không còn cạnh xung đột giữa các đỉnh giữ lại, tập loại phải phủ mọi cạnh.

Vì vậy:

- Tập loại là phủ đỉnh.
- Tập giữ là tập độc lập.
- Số loại ít nhất bằng matching lớn nhất trên đồ thị hai phía.
- Số giữ nhiều nhất bằng tổng số đỉnh trừ kích thước matching.

Không lấy mọi đỉnh xuất hiện trong một cạnh xung đột rồi loại hết. Một đỉnh có thể giải quyết nhiều cạnh cùng lúc, nên cần tối ưu tập phủ.

### 9.3. Ví dụ chọn ô trên lưới

Có một số ô được phép chọn. Không được chọn hai ô chung cạnh ngang hoặc dọc.

Tô màu ô \((r,c)\) theo:

\[
(r+c)\bmod2.
\]

Một bước ngang hoặc dọc đổi parity, nên mọi cạnh xung đột nối hai màu khác nhau. Đồ thị hai phía tự nhiên:

- L: ô parity \(0\).
- R: ô parity \(1\).
- Cạnh: hai ô được phép chọn kề ngang/dọc.

Ô bị cấm không được tạo thành một đỉnh chọn, hoặc phải được loại khỏi mô hình trước khi tính N.

Lưới đầy đủ \(3\times3\) có:

- \(9\) đỉnh ô.
- Một matching gồm \(4\) cạnh.
- Một tập độc lập gồm \(5\) ô cùng màu parity \(0\).

Cận trên từ matching là \(9-4=5\), trùng một cấu hình thật, nên chọn được nhiều nhất \(5\) ô.

Với lỗ hoặc vật cản, lấy riêng màu đông hơn của toàn lưới không luôn tối ưu. Có thể chọn phối hợp hai màu ở các vùng không xung đột. Công thức qua phủ đỉnh xử lý cấu trúc cạnh thật.

### 9.4. Không phải mọi quan hệ trên lưới đều đổi parity

Các bước chéo \((r,c)\to(r+1,c+1)\) giữ parity. Nếu đề thêm xung đột chéo, đồ thị có thể không còn hai phía theo cách tô trên.

Bước quân mã trên bàn cờ đổi tổng tọa độ một số lẻ nên đổi parity; quan hệ tấn công giữa các ô theo đúng bước mã tạo đồ thị hai phía.

Cần kiểm tra từng loại cạnh của đề. Việc dữ liệu được vẽ thành một bàn cờ chưa tự bảo đảm hai phía.

### 9.5. Chọn hàng hoặc cột để phủ các ô yêu cầu

Một mô hình khác:

- Mỗi hàng là một đỉnh trái.
- Mỗi cột là một đỉnh phải.
- Mỗi ô cần phủ tạo cạnh giữa hàng và cột của nó.

Chọn một hàng hoặc một cột sẽ phủ mọi ô yêu cầu trên đường đó.

Tập hàng/cột được chọn phải có ít nhất một đầu của mỗi cạnh ô, tức là một phủ đỉnh. Số hàng và cột ít nhất bằng matching lớn nhất.

Một matching trong mô hình này là tập ô yêu cầu không trùng hàng và không trùng cột. Nó cho cận dưới vì mỗi hàng hoặc cột được chọn chỉ có thể phủ nhiều nhất một ô trong matching đó.

Đừng nhầm hai mô hình:

- Chọn ô không kề nhau: ô là đỉnh, tập chọn là tập độc lập.
- Chọn hàng/cột phủ ô: hàng/cột là đỉnh, ô yêu cầu là cạnh.

Cùng là dữ liệu lưới nhưng vai trò đối tượng trong đồ thị khác nhau.

## 10. Định lý Kőnig qua mạng luồng và lát cắt

### 10.1. Mạng cho matching

Tạo:

- Cạnh \(s\to u\) sức chứa \(1\) cho mỗi \(u\in L\).
- Cạnh \(u\to v\) sức chứa \(1\) cho mỗi cạnh hai phía.
- Cạnh \(v\to t\) sức chứa \(1\) cho mỗi \(v\in R\).

Luồng nguyên trên các cạnh trái-phải cho một matching: capacity ở hai đầu bảo đảm mỗi đỉnh chỉ dùng một lần.

Ngược lại, matching tạo luồng bằng cách gửi một đơn vị trên đường \(s\to u\to v\to t\) cho mỗi cạnh được ghép.

Do đó max-flow bằng \(\nu(G)\).

### 10.2. Một mạng tương đương thuận tiện để đọc phủ từ cắt

Để làm cấu trúc phủ qua lát cắt rõ ràng, có thể đặt các cạnh trái-phải sức chứa lớn:

\[
M=|L|+|R|+1,
\]

trong khi các cạnh nguồn-trái và phải-đích vẫn sức chứa \(1\).

Matching và max-flow vẫn có cùng kích thước vì giới hạn một đơn vị ở mỗi đỉnh trái và phải.

Có một lát cắt năng lực không quá \(|L|+|R|\), chẳng hạn chọn mọi đỉnh làm phủ. Vì \(M\) lớn hơn cận này, một cắt nhỏ nhất không cắt bất kỳ cạnh trái-phải sức chứa M nào.

Gọi S là phía chứa nguồn của cắt. Nếu một cạnh u-v không được phủ bởi:

\[
C=(L\setminus S)\cup(R\cap S),
\]

thì u nằm trong S và v nằm ngoài S, khiến cạnh M đi ra cắt. Điều đó không xảy ra ở một cắt nhỏ nhất.

Các cạnh còn được tính vào cắt là:

- \(s\to u\) khi \(u\in L\setminus S\).
- \(v\to t\) khi \(v\in R\cap S\).

Capacity cắt chính là số đỉnh của C.

Luồng cực đại bằng lát cắt nhỏ nhất nối matching với phủ đỉnh theo một góc nhìn khác.

### 10.3. Hướng luân phiên là phần dư của các lựa chọn ghép

Trong mạng matching đơn vị:

- Từ nguồn đi tới các đỉnh trái chưa ghép vì cạnh nguồn của chúng còn dư.
- Từ trái sang phải có thể dùng cặp chưa ghép.
- Từ phải về trái có thể hủy một cặp đã ghép.
- Nếu tới một đỉnh phải chưa ghép, đi tiếp tới đích và tăng matching.

Khi matching lớn nhất, không thể tới một đỉnh phải chưa ghép theo cách này.

Phép duyệt Z là cách làm trực tiếp trên cấu trúc matching, không cần dựng toàn bộ đối tượng max-flow chỉ để lấy phủ.

Có thể cho phép các cạnh ghép xuôi trong một mạng dư với M lớn. Những bước ấy không tạo thêm đỉnh tới được chưa có: một đỉnh trái được ghép đã tới được thì đỉnh phải ghép với nó cũng đã thuộc vùng luân phiên. Vì vậy, công thức phủ vẫn tương thích với lập luận theo phần dư.

### 10.4. Không cần max-flow nếu chỉ giải bài không trọng số

Một bộ giải matching hai phía và một BFS/DFS luân phiên thường gọn hơn mạng luồng tổng quát.

Mạng luồng hữu ích khi:

- Muốn giải thích quan hệ với lát cắt.
- Mỗi đỉnh có quota lớn hơn \(1\).
- Có trọng số chọn đỉnh.
- Cần kết hợp thêm các giới hạn mà mô hình matching đơn không biểu diễn.

Chọn công cụ theo ràng buộc. Tên bài “ghép cặp” không buộc mọi lời giải phải gọi một bộ max-flow tổng quát.

## 11. Khi mỗi đỉnh có chi phí hoặc lợi ích

### 11.1. Matching lớn nhất không cho chi phí phủ nhỏ nhất bằng một phép đổi số

Giả sử một cạnh nối u và v, chi phí chọn hai đỉnh lần lượt \(5\) và \(7\).

- Matching lớn nhất có một cạnh.
- Phủ ít đỉnh nhất có một đỉnh.
- Phủ chi phí nhỏ nhất có tổng \(5\), không phải \(1\).
- Hai phủ cùng số lượng \(\{u\}\) và \(\{v\}\) có chi phí khác nhau.

Một thuật toán lấy một phủ nhỏ nhất theo số đỉnh rồi tính chi phí của nó có thể chọn đỉnh \(7\), sai mục tiêu chi phí.

Cũng không giải bài này bằng cách gán trọng số đó lên cạnh matching rồi gọi tổng trọng số ghép là chi phí phủ. Biến quyết định vẫn là các đỉnh, và một đỉnh có thể phủ nhiều cạnh.

### 11.2. Phủ đỉnh trọng số không âm bằng min-cut

Giả sử mỗi đỉnh có chi phí \(w[v]\ge0\). Gọi:

\[
W=\sum_{v\in L\cup R}w[v].
\]

Dựng mạng:

- \(s\to u\), capacity \(w[u]\), với \(u\in L\).
- \(v\to t\), capacity \(w[v]\), với \(v\in R\).
- \(u\to v\), capacity \(M=W+1\), với mỗi cạnh xung đột u-v.

Chọn tất cả đỉnh là một phủ chi phí W, nên tồn tại cắt có capacity không quá W. Vì \(M>W\), cắt nhỏ nhất không cắt cạnh xung đột.

Với S là phía nguồn của một min-cut:

\[
C=(L\setminus S)\cup(R\cap S).
\]

Capacity cắt:

\[
\sum_{u\in L\setminus S}w[u]
+
\sum_{v\in R\cap S}w[v]
=
w(C).
\]

Mọi phủ C cũng tạo một cắt như vậy: đặt các đỉnh trái ngoài C và các đỉnh phải trong C về phía nguồn. Không cạnh xung đột đi từ nguồn-side sang sink-side vì C phủ mọi cạnh.

Hai chiều bảo toàn chi phí, nên min-cut cho phủ đỉnh trọng số nhỏ nhất.

### 11.3. Tập độc lập trọng số lớn nhất từ phần bù

Với cùng bộ trọng số:

\[
w(I)+w(C)=W
\]

khi I và C bù nhau.

Do đó:

\[
\operatorname{MWIS}(G)
=
W-\operatorname{MinWeightVertexCover}(G).
\]

Lấy phần bù C để in tập độc lập. Không chỉ lấy W trừ một giá trị rồi bỏ qua việc khôi phục các đối tượng thật.

Ví dụ một cạnh với trọng số lợi ích \(5,7\): phủ tối thiểu chọn đỉnh \(5\), phần bù chọn đỉnh \(7\), đạt tập độc lập tốt nhất.

Quan hệ bù về trọng số đúng rộng hơn đồ thị hai phía. Nhưng cách giải phủ trọng số bằng mạng cắt đã nêu cần cấu trúc hai phía để định hướng mọi cạnh xung đột từ L sang R.

### 11.4. Chọn M và kiểu số có căn cứ

Với:

\[
|L|+|R|\le2\,000,\qquad0\le w[v]\le10^9,
\]

ta có:

\[
W\le2\cdot10^{12}.
\]

Dùng `long long` cho W, M, residual và max-flow. Tính:

~~~cpp
long long M = total_weight + 1;
~~~

chỉ khi tổng đã có cận và phép cộng còn trong kiểu.

Không dùng `INT_MAX` như một “vô cùng” trong khi tổng chi phí hợp lệ có thể lớn hơn nó. Cũng không cần lấy sát giới hạn 64 bit, vì một cận W+1 rõ ràng đã đủ.

Nếu tất cả trọng số bằng \(0\), \(M=1\). Tối ưu phủ có chi phí \(0\), và có thể có nhiều tập khác số lượng cùng tối ưu. Không suy ra phủ trả về có ít đỉnh nhất nếu chỉ tối ưu chi phí.

### 11.5. Trọng số âm cần tiền xử lý hoặc mô hình khác

Capacity max-flow không được âm.

Trong bài phủ đỉnh tối thiểu **không có điều kiện phụ**, mọi đỉnh có chi phí âm có thể được chọn trước: thêm một đỉnh vào phủ không phá tính phủ, và làm giảm chi phí.

Sau đó:

1. Cộng chi phí các đỉnh âm đã chọn.
2. Bỏ các cạnh đã được chúng phủ.
3. Giải phần còn lại với các chi phí không âm.
4. Ghép các đỉnh chọn trước với phủ của phần còn lại.

Không áp việc chọn trước nếu có thêm giới hạn như “chọn đúng K đỉnh” hoặc các xung đột giữa chính đỉnh phủ; khi ấy thêm đỉnh có thể vi phạm điều kiện mới.

Với bài tập độc lập có lợi ích âm và cho phép chọn một tập bất kỳ, có thể bỏ các đỉnh âm khỏi lựa chọn: không chọn chúng không làm hỏng tính độc lập và không giảm tổng. Nếu một đỉnh âm bị bắt buộc chọn, lập luận này không dùng nguyên.

### 11.6. Quota lớn hơn một là bài khác với phủ đỉnh đơn

Nếu mỗi đỉnh trái có thể nhận nhiều công việc, hoặc mỗi đỉnh phải có sức chứa nhiều đơn vị, mạng luồng vẫn có thể biểu diễn phân công.

Nhưng công thức \(\tau=\nu\) của phủ đỉnh **theo số đỉnh được chọn một lần** không tự thay đổi bằng cách tăng capacity nguồn lên quota.

Đối ngẫu hoặc bài chọn tập tương ứng có thể cần trọng số, số lần chọn hoặc một định nghĩa khác. Phải xây lại chứng minh mô hình, không lấy một số max-flow bất kỳ rồi gọi nó là số đỉnh phủ nhỏ nhất.

## 12. Phủ cạnh nhỏ nhất: công thức khác, điều kiện khác

### 12.1. Đồ thị không có đỉnh cô lập

Nếu mỗi đỉnh có ít nhất một cạnh kề, kích thước phủ cạnh nhỏ nhất là:

\[
\rho(G)=|V|-\nu(G).
\]

Đây là một quan hệ đúng trên đồ thị vô hướng không có đỉnh cô lập, không riêng hai phía. Tuy nhiên, trên đồ thị tổng quát phải có một thuật toán matching tổng quát phù hợp; bộ giải hai phía không tự dùng được cho tam giác.

Cùng biểu thức \(|V|-\nu\) có thể xuất hiện ở:

- Tập độc lập lớn nhất trong đồ thị hai phía.
- Phủ cạnh nhỏ nhất trong đồ thị không có đỉnh cô lập.

Hai đại lượng chọn hai loại đối tượng khác nhau. Không dùng một nghiệm của bài này làm danh sách đối tượng của bài kia.

### 12.2. Dựng phủ cạnh từ matching lớn nhất

Lấy mọi cạnh của matching lớn nhất M. Chúng phủ \(2|M|\) đỉnh.

Với mỗi đỉnh chưa ghép, chọn thêm một cạnh bất kỳ kề nó.

Không thể có một cạnh nối hai đỉnh cùng chưa ghép: nếu có, thêm cạnh đó vào matching sẽ tăng kích thước, trái với lớn nhất.

Vì vậy, mỗi cạnh thêm phủ một đỉnh rảnh và một đỉnh đã được phủ. Có:

\[
|V|-2|M|
\]

đỉnh rảnh, nên tổng số cạnh được chọn:

\[
|M|+(|V|-2|M|)=|V|-|M|.
\]

Các cạnh thêm cho hai đỉnh rảnh khác nhau không thể trùng cùng một cạnh, vì cạnh ấy khi đó phải nối hai đỉnh rảnh. Do đó số lượng trên là chính xác.

### 12.3. Vì sao không có phủ cạnh nhỏ hơn?

Lấy một phủ cạnh bất kỳ rồi bỏ các cạnh dư cho tới khi không bỏ thêm được.

Trong phủ tối tiểu theo bao hàm này, mỗi cạnh phải có ít nhất một đầu chỉ được phủ bởi chính cạnh đó. Nếu cả hai đầu đều còn cạnh khác trong tập phủ, bỏ cạnh này vẫn phủ được mọi đỉnh, mâu thuẫn.

Đồ thị tạo bởi các cạnh phủ tối tiểu do đó là một rừng các ngôi sao, tính cả một cạnh đơn là sao hai đỉnh.

Chọn một cạnh từ mỗi sao tạo một matching. Nếu có k sao:

\[
k\le\nu(G).
\]

Mỗi sao có số cạnh bằng số đỉnh trừ một, nên phủ đó có:

\[
|V|-k\ge|V|-\nu(G)
\]

cạnh. Phủ ban đầu không ít cạnh hơn phủ đã rút gọn, nên cùng cận dưới.

Kết hợp phép dựng ở mục 12.2 cho công thức tối ưu.

### 12.4. Đỉnh cô lập phá tính khả thi

Nếu có một đỉnh không kề cạnh nào, không thể chọn cạnh để phủ nó.

Không trả \(|V|-\nu\) như một số cạnh hợp lệ cho toàn đồ thị trong trường hợp này.

Ví dụ hai phía có một cạnh và một đỉnh cô lập:

- Phủ đỉnh nhỏ nhất vẫn có kích thước \(1\).
- Tập độc lập lớn nhất có kích thước \(|V|-1\).
- Phủ cạnh toàn đồ thị không tồn tại.

Nếu đề chỉ yêu cầu phủ những đỉnh có ít nhất một cạnh, có thể bỏ đỉnh cô lập khỏi miền phải phủ, nhưng cần nói rõ mục tiêu đã được xác định như vậy.

### 12.5. Phủ cạnh trọng số không theo công thức số lượng

Công thức \(\rho=|V|-\nu\) tối ưu **số cạnh**.

Nếu mỗi cạnh có chi phí, lấy một matching lớn nhất bất kỳ rồi thêm các cạnh kề bất kỳ không tự cho phủ cạnh có tổng chi phí nhỏ nhất.

Mục tiêu có trọng số cần một phương pháp phù hợp riêng. Không gắn chi phí vào tổng sau khi dựng một phủ ít cạnh rồi xem đó là tối ưu chi phí.

## 13. Thiếu hàng xóm và chứng chỉ không ghép hết phía trái

### 13.1. Điều kiện cần để ghép mọi đỉnh trái

Muốn mọi đỉnh trong L được ghép, với bất kỳ tập \(X\subseteq L\), các đỉnh trong X cần được ghép tới \(|X|\) đỉnh phải khác nhau.

Gọi \(N(X)\) là tập tất cả hàng xóm phải của X. Điều kiện cần:

\[
|N(X)|\ge|X|
\quad\text{với mọi }X\subseteq L.
\]

Định lý Hall nói đây cũng là điều kiện đủ cho matching phủ hết L.

Không cần kiểm tra mọi tập X bằng vét cạn để chạy thuật toán matching. Khi một matching lớn nhất không phủ hết L, phép duyệt luân phiên còn cung cấp một tập chứng minh thiếu hàng xóm.

### 13.2. Lấy X bằng vùng trái tới được

Nếu còn đỉnh trái rảnh, duyệt như mục 6 rồi lấy:

\[
X=Z_L.
\]

Mọi hàng xóm của X đều nằm trong \(Z_R\):

- Cạnh chưa ghép đi thẳng sang phải.
- Với cạnh đang ghép, một đỉnh trái được ghép và tới được cũng có đối tác phải tới được.

Ngược lại, mọi đỉnh trong \(Z_R\) được phát hiện qua một cạnh từ \(Z_L\). Do đó:

\[
N(Z_L)=Z_R.
\]

Không có đỉnh phải rảnh trong \(Z_R\). Các cặp matching ghép một-một \(Z_R\) với những đỉnh trái đã ghép thuộc \(Z_L\).

Ngoài chúng, \(Z_L\) còn chứa tất cả các nguồn trái rảnh. Suy ra:

\[
|Z_L|-|Z_R|
=
\text{số đỉnh trái chưa ghép}
=
n_L-\nu(G)>0.
\]

Vậy:

\[
|N(X)|<|X|.
\]

Đây là chứng chỉ không thể ghép hết phía trái: nhóm X có ít lựa chọn phải hơn số đối tượng cần phân.

### 13.3. Ví dụ giải thích thất bại của phân công

Ba người a,b,c chỉ được phân vào hai công việc x,y, các cạnh như mục 7.

Tập \(X=\{a,b,c\}\) có:

\[
N(X)=\{x,y\},\qquad |N(X)|=2<3.
\]

Không phải thuật toán “chọn nhầm thứ tự” khi chỉ ghép được hai. Bản thân ràng buộc không cho ba công việc khác nhau.

Với ứng dụng phân công, một tập chứng minh thiếu lựa chọn thường hữu ích hơn chỉ một con số matching chưa đủ.

### 13.4. Điều kiện tổng số lượng chưa đủ

Nếu \(n_L\le n_R\), vẫn có thể không ghép hết L.

Ví dụ \(n_L=n_R=3\), nhưng cả ba đỉnh trái chỉ kề hai đỉnh phải đầu. Đỉnh phải thứ ba không dùng được không bù được thiếu lựa chọn của nhóm ba đỉnh trái.

Đếm tổng hai phía chỉ là kiểm tra sơ bộ. Cấu trúc cạnh thật quyết định matching.

## 14. Phủ đường đi trên DAG bằng matching

### 14.1. Định nghĩa được dùng

Cho một DAG có N đỉnh. Cần chia toàn bộ đỉnh thành ít đường đi có hướng nhất sao cho:

- Mỗi đỉnh thuộc đúng một đường.
- Mỗi bước của một đường dùng một cạnh thật của DAG.
- Đường một đỉnh được phép.

Đây là phủ đường đi **rời nhau về đỉnh**. Nếu đề cho phép đường giao nhau hoặc có điều kiện khác, phải kiểm tra mô hình riêng.

### 14.2. Tách mỗi đỉnh thành hai bản sao

Tạo:

- Bản trái \(u_L\).
- Bản phải \(u_R\).

Với mỗi cạnh gốc \(u\to v\), thêm cạnh hai phía:

\[
u_L-v_R.
\]

Một cặp matching chọn quan hệ “v đứng ngay sau u trên một đường”.

Vì matching:

- Mỗi u có nhiều nhất một đỉnh kế tiếp được chọn.
- Mỗi v có nhiều nhất một đỉnh trước được chọn.

DAG không có chu trình, nên các liên kết được chọn tạo các đường rời nhau, không tạo vòng.

### 14.3. Công thức và khôi phục

Một matching có k cạnh tạo k liên kết ghép các đỉnh thành đường. Số đường:

\[
N-k.
\]

Ngược lại, một phủ gồm p đường có tổng:

\[
N-p
\]

cạnh nối liên tiếp. Các cạnh đó tạo matching trên hai bản sao vì mỗi đỉnh có nhiều nhất một trước và một sau.

Vì vậy:

\[
\text{số đường ít nhất}=N-\nu.
\]

Để khôi phục:

- `next[u] = matchL[u]` nếu u có đỉnh kế tiếp.
- Các đỉnh v với `matchR[v] == -1` là đầu đường.
- Từ mỗi đầu, đi theo next tới khi hết.

Không cần mỗi đỉnh gốc phải cùng trạng thái ghép ở hai bản sao. Một đỉnh ở giữa đường có thể vừa có người trước trên bản phải, vừa có người sau trên bản trái.

### 14.4. Vì sao cần DAG?

Chu trình:

~~~text
0 -> 1 -> 0
~~~

cho matching kích thước \(2\) khi tách hai bản sao. Công thức \(N-\nu\) sẽ bằng \(0\).

Nhưng không thể phủ hai đỉnh bằng không đường đi. Các liên kết matching lúc này tạo một vòng, không phải một tập đường.

Điều kiện không chu trình bảo đảm mọi cấu trúc bậc vào/ra tối đa một đều phân thành đường.

### 14.5. Cạnh trực tiếp khác quan hệ tới được

Để giải đúng phủ đường đi rời đỉnh theo cạnh gốc như trên, thêm các cạnh gốc u-v vào đồ thị hai phía.

Nếu thay bằng cạnh cho mọi quan hệ \(u\leadsto v\), matching đang chọn các bước của một **chuỗi theo quan hệ thứ tự**, có thể nhảy qua các đỉnh trung gian.

Không tự mở rộng các bước nhảy đó thành đường gốc rồi coi các đường vẫn rời đỉnh. Hai bước nhảy ở hai chuỗi có thể phải dùng chung một đỉnh trung gian.

Ví dụ DAG:

~~~text
a -> x
b -> x
x -> c
x -> d
~~~

Theo cạnh gốc, ít nhất ba đường rời đỉnh là cần, chẳng hạn:

~~~text
a -> x -> c
b
d
~~~

Đồ thị hai phía theo cạnh gốc có matching lớn nhất \(2\), nên \(5-2=3\).

Nếu thêm cả quan hệ tới được, có thể có matching kích thước \(3\):

~~~text
a_L -- c_R
b_L -- x_R
x_L -- d_R
~~~

Nó mô tả hai chuỗi \((a,c)\), \((b,x,d)\). Nhưng đường gốc từ a tới c phải đi qua x, vốn đã nằm trong chuỗi kia.

Các bài phân hoạch chuỗi trong một thứ tự bộ phận và chọn phản chuỗi có liên hệ riêng với matching. Khi dùng các quan hệ đó, cần định nghĩa rõ đang chọn cạnh trực tiếp, đường thật hay chỉ quan hệ so sánh.

Không áp cùng công thức mà bỏ qua đối tượng nghiệm cần khôi phục.

## 15. Chọn bài toán đúng trước khi gọi matching

| Câu hỏi của đề | Mô hình phù hợp trong điều kiện đã nêu |
|---|---|
| Ghép nhiều cặp nhất, mỗi đối tượng tối đa một lần | Matching hai phía |
| Loại ít đối tượng nhất để mọi xung đột mất một đầu | Phủ đỉnh nhỏ nhất |
| Giữ nhiều đối tượng nhất, không có cặp xung đột | Tập độc lập lớn nhất |
| Chọn hàng/cột phủ mọi ô yêu cầu | Phủ đỉnh của đồ thị hàng-cột |
| Phủ mọi đỉnh bằng ít cạnh nhất, không có đỉnh cô lập | Phủ cạnh từ matching |
| Chia DAG thành ít đường rời đỉnh nhất | Matching giữa hai bản sao theo cạnh gốc |
| Tối thiểu chi phí chọn đỉnh phủ trong đồ thị hai phía | Min-cut với capacity theo trọng số đỉnh |

Mỗi dòng có điều kiện và loại nghiệm riêng. Một biểu thức số giống nhau như \(N-\nu\) không làm các bài toán đồng nhất.

Phần khó trong đề thường là chứng minh dữ liệu gốc tương đương mô hình. Sau đó mới là chọn thuật toán matching hoặc luồng phù hợp cận.


## 16. Những lỗi làm sai mô hình hoặc sai nghiệm khôi phục

### 16.1. Dùng công thức trước khi chứng minh đồ thị hai phía

Từ câu “các đối tượng có xung đột từng đôi” chỉ suy ra một đồ thị, chưa suy ra đồ thị hai phía.

Để dùng \(\tau=\nu\), cần chỉ ra cách chia đỉnh thành L và R sao cho mọi cạnh nối hai phía. Nếu dữ liệu chỉ cung cấp một đồ thị vô hướng, có thể tô hai màu bằng BFS/DFS và phát hiện cạnh nối hai đỉnh cùng màu.

Nếu tô màu thất bại, không dùng kích thước matching để suy ra phủ đỉnh tối ưu. Phản ví dụ tam giác ở mục 4 đủ để bác bỏ suy luận ấy.

Với đồ thị không liên thông, phải bắt đầu tô màu ở từng thành phần chưa thăm. Một thành phần có chu trình lẻ vẫn làm toàn đồ thị không hai phía, dù các thành phần khác hợp lệ.

### 16.2. Trộn hai không gian chỉ số

Trong đồ thị hàng-cột, hàng 0 và cột 0 là hai đỉnh khác nhau. Trong đồ thị tách DAG, \(u_L\) và \(u_R\) cũng là hai bản sao khác nhau.

Cách cài đặt an toàn:

- Dùng mảng riêng cho L và R như chương trình ở mục 8.
- Hoặc đánh số phải bằng một offset khi dùng cấu trúc đồ thị chung.

Nếu gộp hai đỉnh trùng số thành một đỉnh, cạnh hàng 0-cột 0 có thể bị biến nhầm thành khuyên; cấu trúc bài toán đã thay đổi.

### 16.3. Dừng ở matching không tăng thêm bằng một cạnh

Một matching mà không thể thêm trực tiếp một cạnh chỉ là matching cực đại theo bao hàm.

Ví dụ:

~~~text
a -- x
a -- y
b -- x
~~~

Chọn a-x rồi dừng cho kích thước \(1\). Đường luân phiên b-x-a-y cho phép đổi sang b-x và a-y, kích thước \(2\).

Điều kiện dừng của thuật toán đúng là **không còn đường tăng**, không phải “không còn cạnh nối hai đỉnh rảnh”.

### 16.4. Duyệt luân phiên sai chiều

Ở bước dựng phủ, không duyệt toàn bộ đồ thị như một BFS vô hướng thông thường.

Quy tắc:

| Đang đứng ở | Được đi tiếp theo |
|---|---|
| Đỉnh trái | Cạnh chưa nằm trong matching, sang phải |
| Đỉnh phải | Cạnh đang nằm trong matching, sang trái |

Nguồn là **mọi đỉnh trái chưa ghép**. Chỉ bắt đầu từ một nguồn có thể bỏ sót thành phần có thiếu hụt và tạo phủ không đúng kích thước.

Nếu dùng nguồn ở phía phải, phải đổi đồng thời vai trò hai phía và công thức khôi phục. Không giữ công thức của nguồn trái khi đã đổi hướng duyệt.

### 16.5. Chọn nhầm phần bù

Sau khi có \(Z_L,Z_R\), ghi hai công thức cạnh nhau:

\[
C=(L\setminus Z_L)\cup Z_R,
\]

\[
I=Z_L\cup(R\setminus Z_R).
\]

Tập I là phần bù của C trong **toàn bộ** \(L\cup R\). Không lấy phần bù riêng ở một phía.

Một kiểm tra nhanh là:

\[
|C|+|I|=n_L+n_R.
\]

Nhưng đẳng thức số lượng chưa đủ: vẫn phải kiểm tra C phủ mọi cạnh và I không chứa hai đầu của bất kỳ cạnh nào.

### 16.6. Suy một tập nghiệm chỉ từ số lượng

Biết \(\alpha=|V|-\nu\) cho số đối tượng giữ lại tối ưu, chưa cho danh sách đối tượng.

Nếu đề yêu cầu in danh sách, cần thực hiện phép duyệt luân phiên rồi lấy I. Không thể tùy ý bỏ một đầu của mỗi cạnh matching: các cạnh không nằm trong matching vẫn có thể nối hai đỉnh được giữ.

Tương tự, chọn một đầu bất kỳ trên mỗi cạnh matching không bảo đảm tạo phủ đỉnh.

### 16.7. Quên đỉnh cô lập hoặc đỉnh không xuất hiện trong dữ liệu cạnh

Một đỉnh cô lập:

- Không cần nằm trong phủ đỉnh nhỏ nhất.
- Có thể và nên được thêm vào tập độc lập lớn nhất theo số lượng.
- Làm phủ cạnh toàn bộ đỉnh không khả thi.

Vì vậy, tổng số đỉnh phải lấy từ miền đối tượng của đề, không chỉ từ số nhãn xuất hiện trong danh sách cạnh. Khi nén tọa độ, cần bảo toàn cả các đối tượng hợp lệ nhưng không có cạnh nếu chúng vẫn thuộc mục tiêu.

### 16.8. Dùng công thức số lượng cho trọng số

Hai tập có cùng số đỉnh có thể có tổng chi phí khác nhau. Matching lớn nhất giải bài số lượng; min-cut với capacity theo trọng số giải phủ đỉnh trọng số không âm trong mô hình mục 11.

Ngoài ra, chọn M quá nhỏ có thể làm min-cut cắt một cạnh xung đột thay vì chọn đầu mút. M phải lớn hơn một cận trên khả thi của chi phí phủ; với tổng trọng số W không âm, \(M=W+1\) đáp ứng yêu cầu.

Phép cộng W và M phải thực hiện trong kiểu số đủ lớn. Gán kết quả tràn từ kiểu nhỏ sang `long long` sau đó không sửa được giá trị đã sai.

## 17. Bộ ca kiểm thử nhắm vào các liên hệ

Không nên chỉ thử đồ thị dày hoặc một ví dụ có matching hoàn hảo. Những trường hợp biên dưới đây kiểm tra các nhánh khác nhau của mô hình.

Trong bảng, N là tổng số đỉnh hai phía, \(\nu\) là kích thước matching lớn nhất. Các giá trị \(\tau,\alpha\) thuộc bài không trọng số.

| Ca | Dữ liệu cốt lõi | Kết quả cần có |
|---|---|---|
| Không có đỉnh | \(n_L=n_R=0,m=0\) | \(\nu=\tau=\alpha=0\) |
| Một phía rỗng | \(n_L=3,n_R=0,m=0\) | \(\nu=\tau=0,\alpha=3\) |
| Không có cạnh | \(n_L=2,n_R=3,m=0\) | \(\nu=\tau=0,\alpha=5\) |
| Một cạnh | \(n_L=n_R=1,E=\{(0,0)\}\) | \(\nu=\tau=1,\alpha=1\) |
| Phải đổi ghép | \(E=\{(0,0),(0,1),(1,0)\}\) | Với hai đỉnh mỗi phía: \(\nu=\tau=2,\alpha=2\) |
| Sao nhiều lá | Một đỉnh trái nối bốn đỉnh phải | \(\nu=\tau=1,\alpha=4\) |
| Hai phía đủ ghép | \(K_{2,2}\) | \(\nu=\tau=2,\alpha=2\) |
| Đỉnh cô lập | Hai đỉnh mỗi phía, chỉ có cạnh (0,0) | \(\nu=\tau=1,\alpha=3\); phủ cạnh không tồn tại |
| Nhiều thành phần | Một \(K_{1,2}\), một cạnh đơn, một đỉnh cô lập | \(N=6,\nu=\tau=2,\alpha=4\) |
| Cạnh lặp | Một cạnh (0,0) được nhập nhiều lần | Kết quả như chỉ có một cạnh |

### 17.1. Hai ca cần quan sát vùng tới được

**Trái được ghép hết.** Với đồ thị hai phía có matching phủ hết L, không có nguồn trái rảnh:

\[
Z_L=Z_R=\varnothing.
\]

Công thức trả \(C=L\), \(I=R\). Đây là nghiệm tối ưu hợp lệ, kể cả khi tồn tại nghiệm tối ưu khác.

**Đỉnh trái cô lập.** Nó là một nguồn rảnh và nằm trong \(Z_L\), nhưng không mở rộng sang phải. Vì vậy, nó nằm trong I và không nằm trong C. Nếu chương trình bỏ đỉnh này khỏi I, thường lỗi nằm ở việc chỉ duyệt các đỉnh có danh sách kề khác rỗng.

### 17.2. Không so danh sách nghiệm theo một đáp án cố định

Một đồ thị có thể có nhiều matching lớn nhất, nhiều phủ đỉnh nhỏ nhất và nhiều tập độc lập lớn nhất.

Với một cạnh đơn, chọn đầu trái hoặc đầu phải đều cho phủ tối ưu kích thước \(1\). Chương trình ở mục 8 có thể cho một danh sách cụ thể do thứ tự tìm đường tăng, nhưng tính đúng đắn không phụ thuộc vào việc trùng danh sách ấy.

Khi tự kiểm tra, so:

1. Nghiệm có hợp lệ không?
2. Giá trị mục tiêu có tối ưu không?
3. Định dạng và thứ tự đầu ra có đúng yêu cầu đề không?

Chỉ so nguyên văn với một danh sách duy nhất khi đề hoặc bộ kiểm thử thực sự quy định nghiệm duy nhất ấy.

### 17.3. Ca riêng cho biến thể

Các công thức bổ sung có giả thiết riêng, nên cần ca kiểm thử riêng:

- **Phủ cạnh:** một cạnh đơn cho kết quả \(1\); sao bốn lá cho kết quả \(4\); thêm một đỉnh cô lập phải phát hiện không khả thi.
- **DAG:** N đỉnh không có cạnh cần N đường; một chuỗi qua mọi đỉnh cần một đường.
- **DAG có điểm nghẽn:** dùng ví dụ a,b cùng đi qua x tới c,d ở mục 14 để phân biệt cạnh gốc với bao đóng bắc cầu.
- **Trọng số:** một cạnh có hai đầu chi phí 5 và 7 phải có phủ tối ưu chi phí 5, không phải giá trị 1 của matching.
- **Trọng số bằng 0:** cho phép chọn đỉnh chi phí 0; min-cut vẫn hợp lệ, và nghiệm tối ưu có thể không duy nhất về số đỉnh.
- **Đồ thị không hai phía:** tam giác phải bị loại ở bước kiểm tra mô hình nếu đầu vào không bảo đảm hai phía.

Không đưa tam giác trực tiếp vào chương trình nhận hai tập đỉnh tách biệt ở mục 8 rồi chờ chương trình nhận diện nó. Giao diện đầu vào của chương trình ấy đã mô tả một đồ thị hai phía; kiểm tra tô hai màu chỉ cần khi dữ liệu gốc là một đồ thị vô hướng chưa phân phía.


## 18. Tự kiểm chứng bằng chứng chỉ và vét cạn nhỏ

### 18.1. Kiểm tra các điều kiện của nghiệm trước

Một bộ kiểm tra cục bộ có thể xác nhận nghiệm mà không cần biết thuật toán đã chạy như thế nào.

**Matching M:**

- Mỗi cặp được in phải là một cạnh hợp lệ của đồ thị.
- Không đỉnh trái nào xuất hiện trong hai cặp.
- Không đỉnh phải nào xuất hiện trong hai cặp.
- Hai mảng `matchL` và `matchR` phải nhất quán hai chiều.

**Phủ đỉnh C:**

- Mọi phần tử được chọn thuộc đúng miền đỉnh.
- Với mỗi cạnh u-v, ít nhất một trong u,v thuộc C.
- Không đếm một đỉnh nhiều lần.

**Tập độc lập I:**

- Không cạnh nào có cả hai đầu trong I.
- Nếu dựng I là phần bù của C, mỗi đỉnh thuộc đúng một trong hai tập.

Các kiểm tra này phát hiện nghiệm bất hợp lệ, nhưng chưa tự chứng minh một matching đã lớn nhất hoặc một phủ đã nhỏ nhất.

### 18.2. Dùng cặp nghiệm bằng nhau làm chứng chỉ tối ưu

Trong bất kỳ đồ thị nào, một matching hợp lệ và một phủ đỉnh hợp lệ thỏa:

\[
|M|\le\nu(G)\le\tau(G)\le|C|.
\]

Nếu bộ kiểm tra xác nhận:

\[
|M|=|C|,
\]

toàn bộ các bất đẳng thức phải là đẳng thức. Matching và phủ đều tối ưu.

Nếu I là phần bù của C, I cũng là tập độc lập lớn nhất:

\[
|I|=|V|-|C|.
\]

Điều đáng chú ý: **bản thân phép kiểm chứng bằng cận trên/cận dưới này không cần giả thiết hai phía**. Giả thiết hai phía bảo đảm có thể tìm được một cặp matching-phủ bằng nhau bằng cách đã trình bày. Với tam giác, không tồn tại cặp bằng nhau để chứng nhận theo cách này.

Khi chương trình dựng được M và C nhưng \(|M|\ne|C|\), cần kiểm tra thuật toán hoặc điều kiện mô hình. Không sửa con số đầu ra cho bằng nhau mà bỏ qua tính hợp lệ của hai tập.

### 18.3. Vét cạn tập đỉnh để có đáp án độc lập

Với tổng số đỉnh nhỏ, chẳng hạn \(N\le20\), có thể duyệt mọi tập con S bằng bitmask.

Đối với mỗi S:

- S là phủ nếu mỗi cạnh có ít nhất một đầu trong S.
- S là độc lập nếu không cạnh nào có cả hai đầu trong S.

Lưu kích thước phủ nhỏ nhất và kích thước tập độc lập lớn nhất. Thời gian trực tiếp là \(O(2^N(N+E))\) nếu tính lại số bit và kiểm tra cạnh đơn giản; đây chỉ là công cụ đối chiếu cho dữ liệu nhỏ.

Gán một bit riêng cho mỗi đỉnh của \(L\cup R\). Chỉ số bit của đỉnh phải v có thể là \(n_L+v\), tránh trùng với chỉ số trái.

Dùng phép đếm tập con này làm đối chứng sẽ độc lập hơn việc viết lại đúng công thức \(\alpha=N-\nu\). Nếu cả chương trình chính lẫn “đáp án kiểm tra” cùng dùng một công thức sai điều kiện, chúng có thể cùng sai và vẫn khớp.

### 18.4. Vét cạn matching cho đồ thị rất nhỏ

Một cách đối chứng khác là xét lần lượt từng đỉnh trái u:

1. Thử để u không ghép.
2. Thử ghép u với mỗi hàng xóm phải chưa dùng.
3. Đánh dấu đỉnh phải đó trong lời gọi đệ quy, rồi hoàn tác khi quay lui.

Lấy số cặp lớn nhất trong mọi nhánh. Nếu có cạnh lặp, loại các hàng xóm trùng trong công cụ vét cạn để tránh lặp cùng một nhánh vô ích.

Phương pháp này tăng rất nhanh theo kích thước; chỉ dùng trên đồ thị nhỏ. Nó không thay thế thuật toán đường tăng trong lời giải nộp.

Có thể sinh nhiều đồ thị hai phía nhỏ ngẫu nhiên rồi so đồng thời:

\[
|M|=\nu_{\text{vét cạn}},
\qquad
|C|=\tau_{\text{vét cạn}},
\qquad
|I|=\alpha_{\text{vét cạn}}.
\]

Mỗi lần so còn phải kiểm tra tính hợp lệ của các tập. So đúng ba số vẫn có thể bỏ lọt lỗi khôi phục danh sách.

### 18.5. Các tính chất để kiểm tra khi biến đổi đầu vào

Một số phép biến đổi có kết quả dự đoán được:

| Biến đổi | Kết quả phải giữ hoặc thay đổi |
|---|---|
| Đổi tên đỉnh hoặc đảo thứ tự cạnh | Các giá trị tối ưu không đổi |
| Thêm bản sao một cạnh đã có | \(\nu,\tau,\alpha\) không đổi |
| Thêm một đỉnh cô lập | \(\nu,\tau\) giữ nguyên; \(\alpha\) tăng 1 |
| Thêm một cạnh hợp lệ | \(\nu,\tau\) không giảm; \(\alpha\) không tăng |
| Ghép rời hai đồ thị | Mỗi giá trị \(\nu,\tau,\alpha\) bằng tổng của hai thành phần |

Với một cạnh mới và số đỉnh giữ nguyên, \(\nu\) tăng nhiều nhất \(1\), nên trong đồ thị hai phía \(\tau\) cũng tăng nhiều nhất \(1\), \(\alpha\) giảm nhiều nhất \(1\).

Đây là các quan hệ hữu ích khi không có sẵn đáp án cho mọi ca lớn. Chúng bổ sung cho đối chứng vét cạn, không thay thế hoàn toàn việc kiểm tra nghiệm.

## 19. Đọc phản hồi từ hệ thống chấm

### 19.1. Wrong Answer dù kích thước matching có vẻ đúng

Nếu số matching đúng nhưng danh sách chọn sai, tập trung vào:

- Nguồn và chiều của phép duyệt luân phiên.
- Phép lấy phần bù khi dựng I.
- Việc in chỉ số trái/phải hoặc hàng/cột.
- Các đỉnh cô lập bị bỏ khỏi miền đỉnh.
- Danh sách có phần tử lặp hoặc dùng chỉ số ngoài phạm vi.

Nếu số matching cũng sai, kiểm tra việc tìm đường tăng và cập nhật cả hai mảng ghép. Đặc biệt, khi đảo một đường, phải lưu đối tác cũ trước khi ghi đè.

Với một chương trình có matching, phủ và tập độc lập, các bất biến ở mục 18 giúp phân biệt lỗi tìm nghiệm với lỗi in hoặc khôi phục nghiệm.

### 19.2. Sai riêng trên bài chọn tập

Đọc lại ý nghĩa của cạnh:

- Nếu cạnh nghĩa là “không được cùng chọn”, cần tập độc lập.
- Nếu cạnh nghĩa là “phải chọn ít nhất một đầu”, cần phủ đỉnh.
- Nếu đề yêu cầu chọn quan hệ để mọi đối tượng được chạm tới, có thể là phủ cạnh.
- Nếu một đối tượng được ghép với nhiều đối tượng, mô hình matching một-một không còn mô tả đủ ràng buộc.

Đặc biệt, không biến điều kiện “ít nhất một đầu được chọn” thành “đúng một đầu được chọn”. Phủ đỉnh cho phép chọn cả hai đầu của một cạnh.

### 19.3. Time Limit Exceeded

Đánh giá theo cận thật của thuật toán đã cài.

Chương trình ở mục 8 tìm một đường tăng trong mỗi BFS, có cận:

\[
O((\nu+1)(V+E)).
\]

Khi ràng buộc lớn hơn phạm vi minh họa, cần cân nhắc Hopcroft–Karp cho matching hai phía hoặc thuật toán luồng phù hợp cho biến thể có capacity. Chỉ đổi tên thuật toán trong giải thích không cải thiện thời gian chạy.

Cũng cần tính cả chi phí dựng đồ thị. Với bài xung đột trên N đối tượng, kiểm tra mọi cặp đã tốn \(O(N^2)\), có thể vượt giới hạn trước khi bắt đầu matching. Khi cấu trúc dữ liệu gốc cho phép tìm hàng xóm trực tiếp, nên sinh đúng các cạnh cần thiết.

### 19.4. Runtime Error hoặc Memory Limit Exceeded

Các điểm cần đối chiếu với ràng buộc:

- Mảng có đủ chỗ cho hai miền chỉ số không?
- Đỉnh chưa ghép dùng giá trị -1 có bị truy cập như chỉ số không?
- Có vô tình xây ma trận \(N\times N\) khi chỉ cần danh sách kề không?
- Mã đệ quy có độ sâu phụ thuộc kích thước đường luân phiên không?
- Tổng capacity và phép cộng M có vừa kiểu số không?

Chương trình BFS ở mục 8 tránh đệ quy sâu trong tìm đường tăng. Nếu thay bằng DFS đệ quy, phải đánh giá lại giới hạn ngăn xếp của cách cài đó.

## 20. Bài tập tự thực hành

Hãy tự giải và chỉ đọc phần đối chiếu sau khi đã ghi rõ đồ thị, giá trị tối ưu và một tập nghiệm.

### 20.1. Đề bài

**Bài 1 — Giữ nhiều đối tượng nhất.**

Cho:

\[
L=\{a,b,c\},\qquad R=\{x,y,z\},
\]

\[
E=\{a\text{-}x,\ a\text{-}y,\ b\text{-}x,\ c\text{-}y\}.
\]

Hai đối tượng nối bằng cạnh không được cùng giữ.

1. Tìm một matching lớn nhất.
2. Tìm số đối tượng ít nhất cần loại và một danh sách loại.
3. Tìm một tập giữ lại lớn nhất.
4. Chỉ ra một tập trái X vi phạm điều kiện Hall khi muốn ghép hết L.

**Bài 2 — Chọn hàng và cột.**

Có bảng 3 hàng, 4 cột. Các ô cần phủ là:

~~~text
(1,1), (1,2), (2,2), (3,2), (3,4)
~~~

Chọn ít hàng/cột nhất sao cho mỗi ô trên thuộc ít nhất một hàng hoặc cột được chọn. Tìm đáp án và một chứng chỉ rằng không thể dùng ít hơn.

**Bài 3 — Chi phí loại bỏ.**

Đồ thị hai phía có các cạnh a-x, a-y, b-y. Chi phí chọn vào phủ:

~~~text
a: 4
b: 6
x: 3
y: 8
~~~

1. Tìm phủ đỉnh có tổng chi phí nhỏ nhất.
2. Tìm tổng trọng số lớn nhất của tập độc lập.
3. Giải thích tại sao kích thước matching không trực tiếp cho chi phí tối ưu.

**Bài 4 — Đổi đối tượng cần chọn.**

Cho \(L=\{a,b,c\}\), \(R=\{x,y\}\) và các cạnh a-x, b-x, b-y, c-y.

1. Chọn ít đỉnh nhất để phủ mọi cạnh.
2. Chọn ít cạnh nhất để phủ mọi đỉnh.
3. Thêm một đỉnh cô lập q. Hai bài toán thay đổi thế nào?

**Bài 5 — Kiểm tra điều kiện của phép biến đổi.**

Với mỗi phát biểu, xác định đúng hay sai và giải thích:

1. Đồ thị bất kỳ có matching lớn nhất kích thước k thì có phủ đỉnh kích thước k.
2. Phần bù của một phủ đỉnh luôn là tập độc lập.
3. Một matching hợp lệ và một phủ đỉnh hợp lệ cùng kích thước đủ chứng minh cả hai tối ưu.
4. Trên DAG, dùng cạnh tới được thay cạnh gốc luôn khôi phục được các đường rời đỉnh trong đồ thị gốc.
5. Một đỉnh cô lập không ảnh hưởng số đỉnh cần loại để hết xung đột.

### 20.2. Gợi ý trước khi xem lời giải

- Bài 1: z không có cạnh nhưng vẫn là một đối tượng được phép giữ.
- Bài 2: ba ô không chung hàng và không chung cột sẽ cho ba cạnh matching.
- Bài 3: xét hai trường hợp có chọn a và không chọn a.
- Bài 4: “phủ cạnh” và “phủ đỉnh” khác nhau ở loại phần tử của tập nghiệm.
- Bài 5: thử tam giác, phép lấy phần bù và điểm nghẽn x trong ví dụ DAG.

### 20.3. Lời giải đối chiếu

**Bài 1.**

Một matching là \(\{b\text{-}x,c\text{-}y\}\), kích thước \(2\). Không thể có ba cặp vì chỉ x,y có cạnh.

Phủ đỉnh \(\{x,y\}\) có kích thước \(2\), bằng matching nên tối ưu. Cần loại ít nhất hai đối tượng.

Phần bù là:

\[
I=\{a,b,c,z\},
\]

có bốn đỉnh và không có cạnh nội bộ. Đây là tập giữ lại lớn nhất.

Với \(X=\{a,b,c\}\):

\[
N(X)=\{x,y\},\qquad |N(X)|=2<3=|X|.
\]

Đỉnh z tồn tại nhưng không giúp ghép nhóm X vì không phải hàng xóm của bất kỳ đỉnh nào trong nhóm.

**Bài 2.**

Các ô \((1,1),(2,2),(3,4)\) tạo matching kích thước \(3\) trong đồ thị hàng-cột.

Bất kỳ một hàng hoặc cột nào cũng chỉ phủ được nhiều nhất một trong ba ô này. Vì thế cần ít nhất ba lựa chọn.

Chọn cả ba hàng phủ mọi ô, dùng đúng ba lựa chọn. Đáp án là \(3\).

Không cần thử mọi tập hàng/cột vì matching đã cung cấp cận dưới bằng nghiệm dựng được.

**Bài 3.**

Nếu chọn a với chi phí 4, các cạnh a-x và a-y đã được phủ. Cạnh b-y còn lại cần chọn b hoặc y; chọn b rẻ hơn, tổng:

\[
4+\min(6,8)=10.
\]

Nếu không chọn a, buộc chọn cả x và y để phủ hai cạnh kề a, tổng:

\[
3+8=11.
\]

Vì thế phủ tối ưu là \(\{a,b\}\), chi phí \(10\).

Tổng trọng số mọi đỉnh là:

\[
W=4+6+3+8=21.
\]

Tập độc lập lớn nhất theo trọng số có giá trị:

\[
21-10=11,
\]

đạt được bởi \(\{x,y\}\).

Matching lớn nhất có hai cạnh, chẳng hạn a-x và b-y. Con số \(2\) chứng nhận số đỉnh ít nhất của phủ không trọng số, không phải tổng chi phí \(10\).

**Bài 4.**

Matching lớn nhất có kích thước \(2\), chẳng hạn a-x và b-y.

- Phủ đỉnh nhỏ nhất có hai đỉnh, ví dụ \(\{x,y\}\).
- Không có đỉnh cô lập, nên phủ cạnh nhỏ nhất có \(5-2=3\) cạnh, ví dụ \(\{a\text{-}x,b\text{-}y,c\text{-}y\}\).

Khi thêm q cô lập, phủ đỉnh nhỏ nhất vẫn là \(2\): q không giúp phủ cạnh nào và không cần được chọn.

Phủ cạnh mọi đỉnh trở thành không khả thi vì không có cạnh kề q. Không áp dụng \(6-2=4\) như một nghiệm phủ cạnh.

**Bài 5.**

1. **Sai.** Tam giác có matching lớn nhất \(1\), nhưng phủ đỉnh nhỏ nhất \(2\). Cần giả thiết hai phía để dùng đẳng thức König.
2. **Đúng.** Nếu phần bù chứa cả hai đầu một cạnh, cạnh ấy không được phủ.
3. **Đúng.** Mọi matching có kích thước không vượt mọi phủ đỉnh; hai nghiệm hợp lệ bằng nhau chặn tối ưu ở cả hai phía.
4. **Sai.** Các bước nhảy theo quan hệ tới được có thể phải dùng chung đỉnh trung gian khi mở rộng thành đường gốc.
5. **Đúng.** Đỉnh cô lập không tham gia xung đột; giữ nó không tạo cạnh vi phạm và không cần loại nó.

## 21. Quy trình giải một bài chọn tập trong phòng thi

1. **Gọi tên đối tượng được chọn.** Đỉnh, cạnh, cặp ghép, hàng/cột hay đường đi? Viết điều kiện hợp lệ của một nghiệm trước khi chọn công thức.
2. **Xác định ý nghĩa của quan hệ.** Một cạnh biểu thị xung đột, khả năng ghép hay yêu cầu phải phủ? Chứng minh quan hệ này tương ứng với ràng buộc của đề.
3. **Kiểm tra giả thiết.** Có chia được hai phía không? Có trọng số không? Có đỉnh cô lập không? Đồ thị đường đi có là DAG không?
4. **Chứng minh hai chiều của phép biến đổi.** Nghiệm gốc sinh nghiệm đồ thị và nghiệm đồ thị khôi phục được nghiệm gốc, đồng thời bảo toàn mục tiêu.
5. **Chọn thuật toán theo giới hạn.** Ước lượng số đỉnh, số cạnh, thời gian dựng đồ thị và thời gian matching hoặc luồng.
6. **Khôi phục đúng loại nghiệm.** Dùng vùng tới được cho phủ/tập độc lập; thêm cạnh kề cho phủ cạnh; dùng liên kết trước/sau cho phủ đường đi trên DAG.
7. **Kiểm tra bằng chứng chỉ.** Đối chiếu tính hợp lệ, kích thước matching và phủ; trên ca nhỏ, dùng vét cạn độc lập.
8. **In theo đối tượng gốc.** Chuyển chỉ số đồ thị về nhãn người, công việc, ô, hàng/cột hoặc đỉnh gốc mà đề yêu cầu.

Khi đã nhận diện một đồ thị xung đột hai phía không trọng số, ba giá trị cốt lõi là:

\[
\boxed{\tau(G)=\nu(G)}
\]

và:

\[
\boxed{\alpha(G)=|V|-\nu(G)}.
\]

Phép duyệt luân phiên biến các đẳng thức đó thành danh sách nghiệm cụ thể. Phần quyết định tính đúng của lời giải vẫn là mô hình: cạnh nào tồn tại, đối tượng nào được chọn và những giả thiết nào cho phép dùng quan hệ tương ứng.
