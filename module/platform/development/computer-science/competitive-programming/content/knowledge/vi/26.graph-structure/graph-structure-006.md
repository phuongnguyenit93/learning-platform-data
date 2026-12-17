# Mô hình hóa ràng buộc logic bằng 2-SAT

## 1. Từ lựa chọn nhị phân đến một hệ ràng buộc

Nhiều bài lập trình thi đấu có hình thức:

- Mỗi đối tượng phải chọn một trong hai phương án.
- Một số cặp lựa chọn không được xuất hiện cùng nhau.
- Chọn phương án này thì bắt buộc chọn phương án kia.
- Hai đối tượng phải chọn giống nhau hoặc khác nhau.
- Cần tìm một cấu hình hợp lệ, hoặc kết luận không tồn tại.

Nếu mỗi ràng buộc có thể viết thành một mệnh đề “ít nhất một trong hai điều kiện phải đúng”, bài toán có thể thuộc **2-SAT**.

2-SAT không tối ưu chi phí hay đếm số cấu hình. Nó trả lời:

> Có cách gán đúng/sai cho các biến để tất cả các mệnh đề đồng thời đúng không?

Khi có, thuật toán cũng tìm được một cách gán.

Điểm quan trọng nhất thường nằm ở mô hình hóa:

1. Một biến biểu diễn điều gì?
2. Một literal đúng tương ứng lựa chọn cụ thể nào?
3. Một ràng buộc của đề chuyển thành mệnh đề nào?
4. Mã đỉnh, phép phủ định và cách lấy đáp án có nhất quán không?

Sau khi mô hình đúng, ta xây đồ thị kéo theo và tìm thành phần liên thông mạnh, viết tắt là SCC. Với \(n\) biến và \(m\) mệnh đề hai literal, phần giải có thể chạy trong \(O(n+m)\).

## 2. Biến, literal và mệnh đề hai literal

### 2.1. Biến Boolean

Một biến Boolean \(x\) nhận một trong hai giá trị:

\[
x\in\{\text{false},\text{true}\}.
\]

Trong một bài chọn hai phương án, có thể quy ước:

- \(x_i=\text{false}\): đối tượng \(i\) chọn phương án \(0\).
- \(x_i=\text{true}\): đối tượng \(i\) chọn phương án \(1\).

Quy ước có thể đổi, nhưng phải dùng nhất quán từ công thức đến lúc in.

Nếu một đối tượng có ba lựa chọn độc lập, không thể chỉ đặt một biến Boolean rồi xem như đã biểu diễn đủ ba khả năng. Cần phân tích lại cấu trúc đề.

### 2.2. Literal

Một literal là một biến hoặc phủ định của biến đó:

\[
x,\qquad \neg x.
\]

Ví dụ:

- Literal \(x\) đúng khi biến \(x\) nhận `true`.
- Literal \(\neg x\) đúng khi biến \(x\) nhận `false`.

Phủ định của literal \(\neg x\) là \(x\). Khi làm việc với literal tổng quát \(a\), ta viết \(\neg a\) mà không cần phân biệt \(a\) vốn là biến hay biến đã phủ định.

### 2.3. Mệnh đề OR

Một mệnh đề:

\[
(a\lor b)
\]

đúng khi ít nhất một trong hai literal đúng. Nó chỉ sai khi cả \(a\) và \(b\) đều sai.

| \(a\) | \(b\) | \(a\lor b\) |
|---|---|---|
| false | false | false |
| false | true | true |
| true | false | true |
| true | true | true |

Một hệ 2-SAT là phép AND của các mệnh đề có không quá hai literal:

\[
(a_1\lor b_1)
\land
(a_2\lor b_2)
\land\cdots\land
(a_m\lor b_m).
\]

Tất cả mệnh đề phải đúng cùng lúc. “Mỗi mệnh đề có hai literal” không có nghĩa chỉ có hai biến trong toàn bài.

### 2.4. Mệnh đề một literal vẫn thuộc 2-SAT

Yêu cầu \(a\) phải đúng có thể viết:

\[
(a\lor a).
\]

Tương tự, bắt buộc \(x=\text{false}\) là:

\[
(\neg x\lor\neg x).
\]

Lặp literal trong một mệnh đề không tạo thêm biến, và vẫn có thể dùng cùng một công thức xây cạnh.

## 3. Bảng chuyển ràng buộc thường gặp

Trong bảng này, \(a,b\) là các literal bất kỳ, không bắt buộc là biến dương.

| Ràng buộc | Công thức 2-SAT |
|---|---|
| Ít nhất một trong \(a,b\) đúng | \(a\lor b\) |
| Không được để \(a,b\) cùng đúng | \(\neg a\lor\neg b\) |
| Nếu \(a\) đúng thì \(b\) đúng | \(\neg a\lor b\) |
| \(a,b\) phải khác nhau | \((a\lor b)\land(\neg a\lor\neg b)\) |
| \(a,b\) phải giống nhau | \((\neg a\lor b)\land(a\lor\neg b)\) |
| Bắt buộc \(a\) đúng | \(a\lor a\) |
| Bắt buộc \(a\) sai | \(\neg a\lor\neg a\) |

### 3.1. “Không đồng thời” khác “phải khác nhau”

Không được cùng chọn \(a,b\) chỉ cấm cặp:

~~~text
a = true, b = true
~~~

Cặp cả hai sai vẫn được phép.

Nếu yêu cầu đúng một trong hai literal đúng, cần cấm cả hai sai lẫn cả hai đúng:

\[
(a\lor b)\land(\neg a\lor\neg b).
\]

Nhầm hai câu này là một lỗi mô hình rất phổ biến. Thuật toán SCC vẫn chạy đúng trên công thức đã xây, nhưng công thức không còn diễn tả đề.

### 3.2. Cấm một tổ hợp giá trị của hai biến

Giả sử không được phép có đồng thời:

\[
x_i=p,\qquad x_j=q,
\]

với \(p,q\in\{0,1\}\).

Đặt literal \(A\) nghĩa là “\(x_i=p\)” và \(B\) nghĩa là “\(x_j=q\)”. Ràng buộc là:

\[
\neg(A\land B)
\iff
\neg A\lor\neg B.
\]

Ví dụ cấm \(x_i=1,\ x_j=0\):

- \(A=x_i\).
- \(B=\neg x_j\).
- Mệnh đề cần thêm:
  \[
  \neg x_i\lor x_j.
  \]

Không được đảo dấu theo cảm giác. Hãy viết tổ hợp bị cấm trước rồi phủ định nó bằng quy tắc De Morgan.

### 3.3. Một chiều kéo theo khác hai chiều tương đương

Yêu cầu:

\[
a\Rightarrow b
\]

không bắt buộc \(b\Rightarrow a\).

Cấu hình \(a=\text{false}, b=\text{true}\) vẫn hợp lệ. Nếu thêm cả hai chiều, ta đã áp ràng buộc mạnh hơn là \(a=b\).

Mỗi lần thêm một mệnh đề, cần kiểm tra nó cấm đúng những cấu hình nào trong bốn cấu hình của hai biến.

## 4. Đồ thị kéo theo của 2-SAT

### 4.1. Mỗi biến tạo hai đỉnh

Với \(n\) biến, đồ thị có \(2n\) đỉnh, tương ứng:

\[
x_0,\neg x_0,\ x_1,\neg x_1,\ldots.
\]

Một cạnh:

\[
a\to b
\]

có ý nghĩa: nếu literal \(a\) đúng thì literal \(b\) phải đúng.

Đây là quan hệ logic, không phải một quyết định rằng \(a\) thực tế sẽ được gán đúng. Thuật toán xét đồng thời các khả năng đúng và sai.

### 4.2. Một mệnh đề tạo hai cạnh

Ta có tương đương:

\[
(a\lor b)
\iff
(\neg a\Rightarrow b)\land(\neg b\Rightarrow a).
\]

Vì vậy, thêm hai cạnh:

\[
\neg a\to b,\qquad
\neg b\to a.
\]

Giải thích:

- Nếu \(a\) sai, mệnh đề buộc \(b\) đúng.
- Nếu \(b\) sai, mệnh đề buộc \(a\) đúng.
- Nếu cả hai đúng, không có vấn đề.
- Cặp cả hai sai vi phạm cả ý nghĩa mệnh đề và quan hệ kéo theo.

Ví dụ:

\[
(\neg x\lor y)
\]

tạo:

\[
x\to y,\qquad
\neg y\to\neg x.
\]

Đây chính là \(x\Rightarrow y\) cùng mệnh đề phản đảo của nó.

### 4.3. Mỗi cạnh có cạnh phản đảo tương ứng

Nếu đồ thị được xây từ mệnh đề hai literal, cạnh:

\[
a\to b
\]

đi cùng cạnh:

\[
\neg b\to\neg a.
\]

Hai cạnh này biểu diễn cùng một quan hệ logic theo hai cách tương đương. Cạnh phản đảo không phải cạnh ngược:

- Cạnh ngược: \(b\to a\).
- Cạnh phản đảo: \(\neg b\to\neg a\).

Đừng tự thêm cạnh ngược \(b\to a\) khi chỉ muốn ràng buộc một chiều.

### 4.4. Phân biệt cạnh đồ thị với ràng buộc logic

Một hàm mức thấp có thể chỉ thêm một cung vào danh sách kề. Nhưng nếu API công khai mang tên “thêm ràng buộc \(a\Rightarrow b\)”, nó nên thêm cả hai cung phản đảo thông qua mệnh đề:

\[
\neg a\lor b.
\]

Nếu chỉ thêm một cung tùy ý rồi dùng cách dựng đáp án dựa trên cấu trúc 2-SAT chuẩn, các bất biến của đồ thị kéo theo có thể không còn được bảo đảm.

Trong cài đặt ở bài này:

- Hàm thêm cung là chi tiết nội bộ.
- Hàm thêm mệnh đề luôn thêm đủ hai cung.
- Các ràng buộc khác được chuyển thành mệnh đề trước.

## 5. Đường đi và SCC có ý nghĩa logic gì?

### 5.1. Đường đi là kéo theo bắc cầu

Nếu có:

\[
a\to b\to c,
\]

thì \(a\) đúng buộc \(b\) đúng, rồi buộc \(c\) đúng. Vì vậy, một đường \(a\leadsto c\) có nghĩa \(a\Rightarrow c\) là hệ quả của các mệnh đề.

Không cần tạo thêm cạnh trực tiếp cho mọi quan hệ bắc cầu. Phép tìm SCC dùng các đường đi trong đồ thị sẵn có.

### 5.2. Các literal cùng SCC kéo theo nhau

Nếu \(a,b\) cùng SCC:

\[
a\leadsto b,\qquad b\leadsto a.
\]

Chúng phải có cùng giá trị đúng/sai trong mọi cách gán thỏa mãn hệ: nếu một literal đúng, literal kia cũng buộc đúng; lập luận đổi vai cũng tương tự.

Một SCC có thể chứa literal của nhiều biến khác nhau. Việc nhiều literal cùng nhóm không tự gây mâu thuẫn.

### 5.3. Một biến và phủ định cùng SCC gây vô nghiệm

Nếu:

\[
x\leadsto\neg x
\quad\text{và}\quad
\neg x\leadsto x,
\]

thì:

- Gán \(x=\text{true}\) kéo theo \(\neg x=\text{true}\), mâu thuẫn.
- Gán \(x=\text{false}\) tức \(\neg x=\text{true}\), kéo theo \(x=\text{true}\), cũng mâu thuẫn.

Không còn cách gán cho biến đó.

Điều kiện kiểm tra:

\[
\exists i:\operatorname{comp}[x_i]
=
\operatorname{comp}[\neg x_i]
\quad\Longrightarrow\quad
\text{vô nghiệm}.
\]

Điều đáng chú ý là chiều ngược cũng đúng:

> Hệ 2-SAT có nghiệm khi và chỉ khi không biến nào nằm cùng SCC với phủ định của nó.

Phần dựng đáp án và chứng minh tiếp theo sẽ giải thích vì sao điều kiện này đủ.

## 6. Mã hóa literal bằng hai đỉnh cho mỗi biến

### 6.1. Quy ước của bài học

Với biến \(x_i\), \(0\le i<n\):

\[
\operatorname{id}(x_i=\text{false})=2i,
\qquad
\operatorname{id}(x_i=\text{true})=2i+1.
\]

Nói theo literal:

- Đỉnh `2*i` biểu diễn \(\neg x_i\).
- Đỉnh `2*i+1` biểu diễn \(x_i\).

Nếu `a` là mã một literal, mã phủ định của nó là:

~~~cpp
a ^ 1
~~~

Phép XOR với \(1\) đổi hai mã kề nhau:

~~~text
0 <-> 1
2 <-> 3
4 <-> 5
...
~~~

Ví dụ:

| Biến | Literal âm | Literal dương |
|---|---:|---:|
| \(x_0\) | \(0\) | \(1\) |
| \(x_1\) | \(2\) | \(3\) |
| \(x_2\) | \(4\) | \(5\) |

Có thể chọn quy ước ngược lại, nhưng khi đó mọi công thức lấy mã phải đổi nhất quán. Không sao chép công thức lấy đáp án từ một cài đặt có quy ước khác mà không đối chiếu.

### 6.2. Hàm thêm mệnh đề

Với mã literal `a,b`:

~~~cpp
add_arc(a ^ 1, b);
add_arc(b ^ 1, a);
~~~

Nếu \(a=b\), hai cung trùng nhau nhưng vẫn đúng. Có thể giữ chúng để cài đặt đơn giản.

Nếu \(b=\neg a\), mệnh đề \(a\lor\neg a\) luôn đúng. Hai cung sinh ra là các khuyên; chúng không tạo mâu thuẫn giữa hai literal đối nhau.

### 6.3. Từ lựa chọn phương án sang literal

Nếu `choice(i,p)` là literal “đối tượng \(i\) chọn phương án \(p\)”:

~~~cpp
int choice(int i, bool p) {
    return 2 * i + static_cast<int>(p);
}
~~~

Cấm đồng thời lựa chọn \((i,p)\) và \((j,q)\):

~~~cpp
int a = choice(i, p);
int b = choice(j, q);
add_or(a ^ 1, b ^ 1);
~~~

Phủ định literal “chọn phương án \(0\)” chính là “chọn phương án \(1\)” khi đối tượng bắt buộc chọn đúng một trong hai phương án. Ta không cần thêm một mệnh đề riêng “mỗi đối tượng chọn một phương án”: bản thân một biến Boolean đã có đúng một giá trị.

Nếu dùng hai biến độc lập cho hai phương án, khi đó phải thêm ràng buộc để chúng là đúng một lựa chọn. Dùng một biến cho một đối tượng có hai lựa chọn thường đơn giản hơn.

## 7. Dựng nghiệm từ thứ tự topo của SCC

### 7.1. Phủ định biến cả một SCC thành một SCC khác

Mỗi cạnh \(a\to b\) có cạnh phản đảo \(\neg b\to\neg a\).

Nếu \(a\leadsto b\), đảo thứ tự đường và phủ định từng literal cho:

\[
\neg b\leadsto\neg a.
\]

Nếu \(a,b\) cùng SCC, hai literal phủ định \(\neg a,\neg b\) cũng cùng một SCC. Do đó, phép phủ định ghép mỗi SCC \(C\) với một SCC đối \(\overline C\).

Nếu không có biến cùng SCC với phủ định, ta có:

\[
C\ne\overline C.
\]

### 7.2. Chọn SCC đứng sau SCC đối

Co đồ thị kéo theo thành DAG và lấy một thứ tự topo. Gọi \(r(C)\) là vị trí của nhóm \(C\), theo quy ước mọi cạnh \(C\to D\) giữa các nhóm khác nhau thỏa:

\[
r(C)<r(D).
\]

Gán một literal \(a\) đúng nếu SCC của nó nằm sau SCC của phủ định:

\[
a=\text{true}
\iff
r(\operatorname{comp}[a])
>
r(\operatorname{comp}[\neg a]).
\]

Vì hai nhóm khác nhau, đúng một trong hai literal \(a,\neg a\) được gán đúng. Các literal trong cùng SCC cũng nhận cùng giá trị, vì nhóm phủ định của cả SCC đã được xác định nhất quán.

### 7.3. Vì sao không vi phạm một cạnh kéo theo?

Giả sử có cạnh \(a\to b\), nhưng cách gán cho \(a\) đúng và \(b\) sai.

Đặt:

\[
A=\operatorname{comp}[a],\quad
B=\operatorname{comp}[b].
\]

Ta có:

\[
r(A)>r(\overline A),\qquad
r(B)<r(\overline B).
\]

Cạnh \(a\to b\) cho \(r(A)\le r(B)\); dùng dấu không nghiêm ngặt để bao gồm trường hợp cùng SCC.

Cạnh phản đảo \(\neg b\to\neg a\) cho:

\[
r(\overline B)\le r(\overline A).
\]

Ghép lại:

\[
r(A)
\le r(B)
<r(\overline B)
\le r(\overline A)
<r(A),
\]

mâu thuẫn.

Vì vậy, không có cạnh nào đi từ một literal đúng đến một literal sai. Mọi quan hệ kéo theo được thỏa mãn.

Nếu một mệnh đề \(a\lor b\) sai, cả \(a,b\) sai, nên cạnh \(\neg a\to b\) đi từ đúng sang sai. Điều này không thể xảy ra. Do đó mọi mệnh đề đều đúng.

Đây là chứng minh rằng điều kiện SCC không mâu thuẫn là **đủ**, không chỉ là điều kiện cần.

### 7.4. Dấu so sánh phụ thuộc cách cấp mã SCC

Không phải mọi hàm SCC đều cấp mã theo cùng chiều topo.

Với Kosaraju trong chương trình tiếp theo:

1. Lượt đầu trên đồ thị gốc.
2. Ghi thứ tự hoàn tất.
3. Lượt hai trên đồ thị đảo, theo thứ tự giảm hoàn tất.
4. Mã tăng sau mỗi nhóm được tìm.

Mã SCC tăng theo hướng topo. Khi ấy:

~~~cpp
value[i] = comp[2 * i + 1] > comp[2 * i];
~~~

Nếu dùng Tarjan cấp mã tăng khi pop SCC, nhóm thường được cấp theo topo đảo. Không giữ nguyên dấu `>` chỉ vì mảng vẫn tên `comp`.

Hai cách tránh nhầm:

- Chứng minh chiều cấp mã của hàm SCC mình dùng.
- Hoặc xây DAG, tính topo riêng rồi so vị trí topo thay vì so mã tùy ý.

Một kiểm tra tối thiểu là công thức chỉ có mệnh đề \(x\): cách gán phải trả \(x=\text{true}\). Với mệnh đề \(\neg x\), phải trả \(x=\text{false}\).

## 8. Chương trình C++17 hoàn chỉnh

### 8.1. Định dạng bài mẫu

Đầu vào:

~~~text
n m
a1 b1
...
am bm
~~~

Mỗi dòng biểu diễn mệnh đề \(a_i\lor b_i\) bằng số nguyên có dấu:

- \(k>0\): literal \(x_{k-1}\).
- \(k<0\): literal \(\neg x_{|k|-1}\).
- Không dùng literal số \(0\).

Ràng buộc minh họa:

- \(1\le n\le100\,000\).
- \(0\le m\le300\,000\).
- \(1\le |a_i|,|b_i|\le n\).
- Đầu vào hợp lệ.

Đầu ra:

- `NO` nếu hệ vô nghiệm.
- Nếu có nghiệm, in `YES` rồi một dòng gồm \(n\) giá trị \(0/1\).

Đồ thị kéo theo có \(2n\) đỉnh và \(2m\) cung trước khi tính các cấu trúc lưu đảo.

### 8.2. Mã nguồn

~~~cpp
#include <iostream>
#include <vector>
using namespace std;

class TwoSat {
private:
    int variable_count;
    vector<vector<int>> graph;
    vector<vector<int>> reversed;

    struct Frame {
        int u;
        size_t next;
    };

    void add_arc(int from, int to) {
        graph[from].push_back(to);
        reversed[to].push_back(from);
    }

public:
    explicit TwoSat(int n)
        : variable_count(n), graph(2 * n), reversed(2 * n) {}

    // Literal "biến variable nhận giá trị value".
    static int literal(int variable, bool value) {
        return 2 * variable + static_cast<int>(value);
    }

    void add_or(int a, int b) {
        add_arc(a ^ 1, b);
        add_arc(b ^ 1, a);
    }

    void force_true(int a) {
        add_or(a, a);
    }

    void add_implication(int a, int b) {
        // a => b tương đương (!a OR b).
        add_or(a ^ 1, b);
    }

    void add_equal(int a, int b) {
        add_implication(a, b);
        add_implication(b, a);
    }

    void add_xor(int a, int b) {
        add_or(a, b);
        add_or(a ^ 1, b ^ 1);
    }

    bool solve(vector<int>& value) const {
        int N = 2 * variable_count;
        vector<char> seen(N, false);
        vector<int> order;
        vector<Frame> call;
        order.reserve(N);
        call.reserve(N);

        // Lượt 1: thứ tự hoàn tất trên graph.
        for (int start = 0; start < N; ++start) {
            if (seen[start]) {
                continue;
            }

            seen[start] = true;
            call.push_back({start, 0});

            while (!call.empty()) {
                int u = call.back().u;

                if (call.back().next == graph[u].size()) {
                    order.push_back(u);
                    call.pop_back();
                    continue;
                }

                int v = graph[u][call.back().next];
                ++call.back().next;

                if (!seen[v]) {
                    seen[v] = true;
                    call.push_back({v, 0});
                }
            }
        }

        // Lượt 2: SCC trên reversed, theo giảm thời điểm hoàn tất.
        vector<int> comp(N, -1);
        vector<int> st;
        st.reserve(N);
        int count = 0;

        for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
            int start = order[i];
            if (comp[start] != -1) {
                continue;
            }

            comp[start] = count;
            st.push_back(start);

            while (!st.empty()) {
                int u = st.back();
                st.pop_back();

                for (int v : reversed[u]) {
                    if (comp[v] == -1) {
                        comp[v] = count;
                        st.push_back(v);
                    }
                }
            }

            ++count;
        }

        value.clear();
        for (int i = 0; i < variable_count; ++i) {
            if (comp[2 * i] == comp[2 * i + 1]) {
                return false;
            }
        }

        value.assign(variable_count, 0);
        for (int i = 0; i < variable_count; ++i) {
            value[i] = (comp[2 * i + 1] > comp[2 * i]);
        }
        return true;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;
    TwoSat solver(n);

    auto decode = [](int signed_literal) {
        int index = (signed_literal > 0
                     ? signed_literal
                     : -signed_literal) - 1;
        bool value = (signed_literal > 0);
        return TwoSat::literal(index, value);
    };

    for (int i = 0; i < m; ++i) {
        int a, b;
        cin >> a >> b;
        solver.add_or(decode(a), decode(b));
    }

    vector<int> value;
    if (!solver.solve(value)) {
        cout << "NO\n";
        return 0;
    }

    cout << "YES\n";
    for (int i = 0; i < n; ++i) {
        if (i != 0) {
            cout << ' ';
        }
        cout << value[i];
    }
    cout << '\n';
    return 0;
}
~~~

Cả hai lượt đều không đệ quy. Lượt đầu dùng frame để ghi đúng thứ tự hoàn tất; lượt hai chỉ cần phủ nhóm nên stack đỉnh đơn giản đủ.

Hàm `decode` chỉ nhận literal trong miền ràng buộc. Nó không xử lý một số nguyên cực tiểu tùy ý nằm ngoài đầu vào hợp lệ. Chỉ số biến trong lớp là từ \(0\); số có dấu trong đầu vào dùng từ \(1\).

### 8.3. Một hệ có nghiệm duy nhất

~~~text
3 4
1 1
-1 2
-2 -3
2 3
~~~

Các mệnh đề:

\[
x_0,\quad
\neg x_0\lor x_1,\quad
\neg x_1\lor\neg x_2,\quad
x_1\lor x_2.
\]

Mệnh đề đầu buộc \(x_0\) đúng. Mệnh đề thứ hai buộc \(x_1\) đúng. Mệnh đề thứ ba buộc \(x_2\) sai. Mệnh đề cuối được thỏa.

Đầu ra:

~~~text
YES
1 1 0
~~~

### 8.4. Một hệ vô nghiệm

~~~text
1 2
1 1
-1 -1
~~~

Hai mệnh đề buộc cùng một biến vừa đúng vừa sai. Đồ thị có:

\[
\neg x_0\to x_0,\qquad
x_0\to\neg x_0.
\]

Hai literal cùng SCC. Đầu ra:

~~~text
NO
~~~

### 8.5. Khi có nhiều nghiệm

Công thức:

\[
x_0\lor x_1
\]

cho ba cách gán hợp lệ: \((0,1),(1,0),(1,1)\).

Chương trình trả một cách gán dựa trên thứ tự duyệt. Nó không bảo đảm:

- Ít biến đúng nhất.
- Nhỏ nhất theo thứ tự từ điển.
- Có chi phí thấp nhất.
- Cùng dãy giá trị với một đáp án mẫu khác.

Nếu đề cho phép bất kỳ nghiệm nào, kiểm tra từng mệnh đề thay vì so cứng toàn bộ dòng gán.

## 9. Mô hình hai phương án bị xung đột theo cặp

### 9.1. Ví dụ xếp lịch

Mỗi công việc \(i\) có đúng hai khoảng thời gian có thể chọn:

\[
I_{i,0},\qquad I_{i,1}.
\]

Phải chọn đúng một khoảng cho mỗi công việc. Hai công việc khác nhau không được chồng thời gian.

Đặt:

\[
x_i=0\iff\text{chọn }I_{i,0},
\qquad
x_i=1\iff\text{chọn }I_{i,1}.
\]

Nếu phương án \(p\) của công việc \(i\) chồng với phương án \(q\) của công việc \(j\), cấm:

\[
(x_i=p)\land(x_j=q).
\]

Mệnh đề cần thêm:

\[
\neg(x_i=p)\lor\neg(x_j=q).
\]

Mỗi xung đột giữa hai phương án trở thành một mệnh đề hai literal. Một biến cho mỗi công việc đã bảo đảm chọn đúng một trong hai khoảng; không cần tạo hai biến độc lập cho hai phương án.

### 9.2. Quy ước khoảng thời gian ảnh hưởng trực tiếp tới cạnh

Dùng khoảng nửa mở:

\[
[l,r),\qquad l<r.
\]

Hai khoảng \([l_1,r_1)\), \([l_2,r_2)\) chồng nhau khi:

\[
\max(l_1,l_2)<\min(r_1,r_2).
\]

Hai khoảng chỉ chạm đầu mút không chồng nhau. Nếu đề dùng khoảng đóng hoặc yêu cầu thời gian chuyển tiếp giữa hai công việc, công thức phải đổi theo đề.

Với thời gian nguyên đủ rộng, so sánh trực tiếp hai đầu mút thường tránh được việc cộng hoặc trừ không cần thiết. Nếu cần tạo thời điểm kết thúc bằng “bắt đầu + thời lượng”, vẫn phải chọn kiểu đủ cho phép cộng.

### 9.3. Một bộ dữ kiện cụ thể

Ba công việc A, B, C:

| Công việc | Phương án \(0\) | Phương án \(1\) |
|---|---|---|
| A | \([0,2)\) | \([4,6)\) |
| B | \([1,3)\) | \([6,8)\) |
| C | \([2,4)\) | \([5,7)\) |

Các xung đột giữa các công việc:

- A0 và B0: chồng nhau, thêm \(x_A\lor x_B\).
- A1 và C1: chồng nhau, thêm \(\neg x_A\lor\neg x_C\).
- B0 và C0: chồng nhau, thêm \(x_B\lor x_C\).
- B1 và C1: chồng nhau, thêm \(\neg x_B\lor\neg x_C\).

A1 kết thúc đúng lúc B1 bắt đầu nên không xung đột theo quy ước nửa mở. A0 kết thúc đúng lúc C0 bắt đầu cũng không xung đột.

Một cách chọn hợp lệ:

~~~text
A0: [0,2)
C0: [2,4)
B1: [6,8)
~~~

Tức:

\[
(x_A,x_B,x_C)=(0,1,0).
\]

Để kiểm tra mô hình, có thể thế trực tiếp bộ giá trị này vào cả bốn mệnh đề.

### 9.4. Hàm sinh ràng buộc từ các cặp khoảng

Dùng lớp `TwoSat` ở mục 8:

~~~cpp
#include <algorithm>
#include <array>
#include <vector>
using namespace std;

struct Interval {
    long long begin;
    long long end;
};

bool overlap(const Interval& a, const Interval& b) {
    return max(a.begin, b.begin) < min(a.end, b.end);
}

void add_schedule_conflicts(
    TwoSat& solver,
    const vector<array<Interval, 2>>& options) {

    int n = static_cast<int>(options.size());

    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            for (int p = 0; p < 2; ++p) {
                for (int q = 0; q < 2; ++q) {
                    if (!overlap(options[i][p], options[j][q])) {
                        continue;
                    }

                    int a = TwoSat::literal(i, p == 1);
                    int b = TwoSat::literal(j, q == 1);
                    solver.add_or(a ^ 1, b ^ 1);
                }
            }
        }
    }
}
~~~

Hàm giả sử mọi khoảng hợp lệ, có độ dài dương và dùng cùng quy ước nửa mở.

Không so hai phương án của cùng công việc với nhau: chúng không bao giờ được chọn đồng thời vì chỉ có một biến Boolean.

Nếu một phương án vi phạm một lịch cố định, cấm riêng literal của phương án đó bằng một mệnh đề đơn. Nếu cả hai phương án đều bị cấm, hệ sẽ vô nghiệm.

### 9.5. Tính cả chi phí sinh xung đột

Vòng lặp trên xét bốn cặp phương án cho mỗi cặp công việc:

\[
4\binom n2=O(n^2).
\]

Số mệnh đề tạo ra cũng có thể là \(O(n^2)\). Bộ giải 2-SAT tuyến tính theo số mệnh đề không làm toàn bộ bài tự động trở thành \(O(n)\).

Nếu \(n\) lớn tới mức không thể xét mọi cặp, cần một cách khai thác riêng cấu trúc xung đột hoặc một mô hình khác. Không chỉ viện dẫn “2-SAT chạy tuyến tính” rồi bỏ qua bước tạo đồ thị.

## 10. Các ràng buộc logic khác có thể gặp

### 10.1. Hai công tắc phải khác trạng thái

Yêu cầu \(x_i\ne x_j\) tương đương:

\[
(x_i\lor x_j)
\land
(\neg x_i\lor\neg x_j).
\]

Có thể gọi:

~~~cpp
solver.add_xor(
    TwoSat::literal(i, true),
    TwoSat::literal(j, true)
);
~~~

Một chu trình lẻ toàn các ràng buộc “hai đầu khác nhau” không thể thỏa. Đây chính là kiểm tra hai màu được viết dưới dạng 2-SAT.

Nếu bài chỉ có loại ràng buộc này, BFS tô màu có thể đơn giản hơn. 2-SAT hữu ích khi trộn thêm các ràng buộc kéo theo, cấm cặp và ép giá trị.

### 10.2. Hai công tắc phải giống trạng thái

Yêu cầu \(x_i=x_j\):

\[
(\neg x_i\lor x_j)
\land
(x_i\lor\neg x_j).
\]

Trong đồ thị kéo theo:

\[
x_i\to x_j,\quad x_j\to x_i;
\]

và hai cạnh phản đảo giữa các literal âm. Hai literal dương cùng SCC, hai literal âm cùng một SCC khác, nếu chưa có mâu thuẫn bổ sung.

Điều này không ép cả hai phải đúng. Cả hai sai cũng được.

### 10.3. Chọn một lựa chọn buộc một lựa chọn khác

“Nếu đối tượng \(i\) chọn phương án \(0\), đối tượng \(j\) phải chọn phương án \(1\)”:

\[
(\neg x_i)\Rightarrow x_j.
\]

Mệnh đề tương đương:

\[
x_i\lor x_j.
\]

Có thể viết bằng API:

~~~cpp
int a = TwoSat::literal(i, false);
int b = TwoSat::literal(j, true);
solver.add_implication(a, b);
~~~

Khi viết qua literal “đúng với lựa chọn”, ít phải tự xử lý dấu phủ định ở nhiều nơi. Tuy nhiên, vẫn cần kiểm tra ràng buộc bằng bảng giá trị nhỏ trước khi dùng hàng loạt.

### 10.4. Ngưỡng xung đột và tìm kiếm nhị phân

Một số bài cần chọn một trong hai vị trí cho mỗi đối tượng sao cho khoảng cách giữa các lựa chọn đạt ít nhất \(D\).

Với một \(D\) cố định:

- Mỗi cặp lựa chọn có khoảng cách nhỏ hơn \(D\) bị cấm đồng thời.
- Mỗi cặp bị cấm tạo một mệnh đề 2-SAT.
- Chạy bộ giải để kiểm tra tính khả thi.

Nếu tăng \(D\), tập xung đột chỉ tăng. Vì vậy:

- Nếu một ngưỡng khả thi, mọi ngưỡng nhỏ hơn cũng khả thi.
- Nếu một ngưỡng không khả thi, mọi ngưỡng lớn hơn cũng không khả thi.

Đây là tính đơn điệu cần để tìm kiếm nhị phân. Nhưng phải chứng minh theo đúng ràng buộc đề; không phải mọi tham số trong một bài 2-SAT đều tạo tính đơn điệu.

Mỗi lần kiểm tra ngưỡng phải xây đúng tập ràng buộc của ngưỡng đó. Nếu tái sử dụng bộ giải đã thêm cạnh của ngưỡng lớn hơn, rồi kiểm tra ngưỡng nhỏ mà không xóa cạnh cũ, kết quả có thể sai.

Chi phí tổng phải tính:

\[
\text{số lần kiểm tra}
\times
(\text{chi phí sinh ràng buộc}+\text{chi phí giải}).
\]

Tìm kiếm nhị phân chỉ biến bài tối ưu thành nhiều lần kiểm tra khả thi; nó không làm mất chi phí tạo các cặp xung đột.

## 11. Giới hạn của mô hình 2-SAT

### 11.1. Ba literal trong một mệnh đề không còn là 2-SAT

Yêu cầu:

\[
a\lor b\lor c
\]

không thể thay tùy ý bằng:

\[
(a\lor b)\land(b\lor c).
\]

Công thức thay thế mạnh hơn. Ví dụ \(a=0,b=0,c=1\) thỏa mệnh đề ba literal nhưng không thỏa mệnh đề \(a\lor b\).

Cũng không thể chỉ thêm một biến phụ theo cảm giác rồi cho rằng mọi mệnh đề ba literal đã biến được thành 2-SAT tương đương về tính khả thi.

Nếu đề có nhiều lựa chọn hoặc ràng buộc ba phía, cần phân tích xem có cấu trúc đặc biệt nào rút về 2-SAT hay không. Không xem 2-SAT là một bộ giải SAT tổng quát.

### 11.2. “Không quá một” và “ít nhất một” trên nhiều lựa chọn khác nhau

Với các literal \(a_1,\ldots,a_k\), điều kiện **không quá một** literal đúng có thể viết bằng các cặp:

\[
\neg a_i\lor\neg a_j,\qquad i<j.
\]

Cách trực tiếp tạo \(O(k^2)\) mệnh đề. Khi \(k\) lớn, chi phí này cần được tính; các cách mã hóa có biến phụ phải được thiết kế và chứng minh riêng.

Nhưng điều kiện **ít nhất một** trong \(k>2\) literal là:

\[
a_1\lor\cdots\lor a_k,
\]

không phải một mệnh đề 2-SAT trực tiếp.

Do đó, “chọn đúng một trong nhiều phương án” không tự giải được bằng việc cấm mọi cặp cùng chọn. Chỉ cấm cặp cho phép cấu hình không chọn phương án nào.

### 11.3. Tìm một nghiệm khác tối ưu một nghiệm

Bộ giải SCC trả một cấu hình thỏa tất cả ràng buộc. Nó không tự:

- Tối thiểu số biến đúng.
- Tối thiểu tổng chi phí gán.
- Đếm mọi nghiệm.
- Tìm nghiệm duy nhất.
- Trả nghiệm nhỏ nhất theo thứ tự từ điển.

Một số yêu cầu có thể xử lý bằng thêm cấu trúc hoặc nhiều lần kiểm tra, nhưng cần phân tích riêng về tính đúng và độ phức tạp.

Ví dụ muốn thử ép một biến theo sở thích có thể thêm một mệnh đề đơn rồi chạy lại, nhưng nếu lặp cho mọi biến thì chi phí tăng; không còn là một lần SCC tuyến tính.

### 11.4. SCC khác nhau không có nghĩa biến được tự do

Trong một hệ có nghiệm, luôn có:

\[
\operatorname{comp}[x]\ne\operatorname{comp}[\neg x].
\]

Điều đó không có nghĩa cả hai giá trị của biến đều dùng được.

Nếu có đường:

\[
x\leadsto\neg x,
\]

thì \(x\) không thể đúng; nó bị buộc sai trong mọi nghiệm.

Nếu có đường:

\[
\neg x\leadsto x,
\]

thì \(x\) bị buộc đúng.

Với một hệ đã khả thi, các điều kiện này cũng mô tả giá trị bị ép: thêm mệnh đề đơn chọn giá trị đối diện sẽ tạo chu trình kéo theo nối literal với phủ định.

Nhưng kiểm tra khả năng tới cho mọi biến có thể tốn nhiều hơn tìm SCC. Không chỉ nhìn thứ tự mã hai SCC rồi kết luận biến đó bị ép; thứ tự topo chỉ cung cấp một lựa chọn nghiệm hợp lệ.

## 12. Giải thích tính đúng của toàn bộ phép mô hình hóa

Một lời giải 2-SAT đầy đủ nên chứng minh hai lớp.

### 12.1. Cấu hình bài gốc tương đương cách gán thỏa mệnh đề

Cần nêu:

- Mỗi biến biểu diễn đúng một lựa chọn nhị phân.
- Mỗi cấu hình hợp lệ của bài gốc gán được các biến tương ứng.
- Mỗi ràng buộc đã chuyển thành một công thức đúng chính xác khi ràng buộc gốc đúng.
- Ngược lại, mỗi cách gán thỏa công thức chuyển thành một cấu hình không vi phạm đề.

Với bài lịch:

- Một biến chọn đúng một khoảng của mỗi công việc.
- Mọi cặp khoảng chồng nhau bị cấm.
- Vì mọi vi phạm xếp lịch là có ít nhất một cặp chồng nhau, công thức loại đúng mọi cấu hình vi phạm.

Nếu bài có thêm ràng buộc tổng thể không thể phát hiện bằng một cặp, chỉ thêm cấm cặp có thể chưa đủ.

### 12.2. Bộ giải 2-SAT tìm đúng tính khả thi và cách gán

Cần nêu:

- Mỗi mệnh đề tạo hai cạnh tương đương.
- Nếu một biến và phủ định cùng SCC, mọi cách gán đều mâu thuẫn.
- Nếu không có cặp mâu thuẫn, thứ tự topo của SCC cho một cách gán không vi phạm cạnh.
- Không vi phạm cạnh kéo theo đồng nghĩa thỏa mọi mệnh đề.

Một chứng minh đúng cho SCC không sửa được một mệnh đề được dịch sai. Ngược lại, mô hình đúng vẫn cần cách lấy đáp án phù hợp chiều mã SCC.

Tách hai lớp chứng minh giúp người đọc thấy rõ bài toán gốc đã được chuyển thành 2-SAT như thế nào và bộ giải xử lý nó vì sao đúng.

## 13. Phân tích thời gian và bộ nhớ

### 13.1. Theo số biến và số mệnh đề đã sinh

Gọi:

- \(n\): số biến.
- \(m\): số mệnh đề hai literal, tính cả các mệnh đề do hàm hỗ trợ sinh thêm.

Đồ thị kéo theo có:

\[
V'=2n,\qquad E'=2m.
\]

Với Kosaraju:

- Xây đồ thị gốc và đảo: \(O(n+m)\).
- DFS lấy thứ tự hoàn tất: \(O(n+m)\).
- Lượt hai tìm SCC: \(O(n+m)\).
- Kiểm tra mâu thuẫn và lấy \(n\) giá trị: \(O(n)\).

Tổng:

\[
T=O(n+m),\qquad M=O(n+m).
\]

Hàm `add_equal` thêm hai mệnh đề, `add_xor` cũng thêm hai mệnh đề. Một ràng buộc đầu vào không nhất thiết tương ứng đúng một mệnh đề. Khi tính \(m\), phải tính số mệnh đề sau chuyển đổi.

Cạnh trùng và khuyên có thể giữ nguyên; chúng không làm sai thuật toán nhưng vẫn được tính vào công việc và bộ nhớ.

### 13.2. Chi phí sinh ràng buộc có thể là phần lớn nhất

Nếu đầu vào đã là \(m\) mệnh đề, đọc và xây là tuyến tính theo \(m\).

Nếu đầu vào là \(n\) đối tượng, cần xét mọi cặp phương án để tìm xung đột:

\[
O(n^2)
\]

có thể là chi phí trước khi SCC bắt đầu. Số mệnh đề cũng có thể đạt \(O(n^2)\).

Nếu kiểm tra nhiều ngưỡng, nhiều lần ép biến hoặc nhiều bộ dữ liệu, nhân thêm số lần chạy phù hợp. Không ghi “toàn bài \(O(n+m)\)” rồi bỏ qua việc \(m\) do chính thuật toán sinh ra bằng một vòng lặp bậc hai.

### 13.3. Ước lượng dữ liệu cạnh

Với \(n=100\,000\), \(m=300\,000\):

- Có \(200\,000\) đỉnh literal.
- Có \(600\,000\) cung trong đồ thị gốc.
- Đồ thị đảo lưu thêm \(600\,000\) đầu mút.

Nếu `sizeof(int) == 4`, riêng các đầu mút của cả hai đồ thị cần khoảng:

\[
1\,200\,000\cdot4
=
4\,800\,000\text{ byte}.
\]

Đây chưa phải tổng sử dụng:

- Có đối tượng vector cho từng đỉnh trong cả hai danh sách kề.
- Vector con có thể có dung lượng dự trữ dư.
- Frame có thể có padding.
- Các mảng `seen`, `order`, `comp`, `value` cần thêm bộ nhớ.
- Hai stack có thể đạt kích thước tuyến tính.
- Nếu lưu cả các mệnh đề đầu vào để kiểm tra, đó là một bản dữ liệu thêm.

Khi giới hạn chặt, tính số byte của cấu trúc thực tế. Không chỉ tính \(2m\) cung rồi bỏ qua đồ thị đảo và overhead.

### 13.4. Độ sâu đồ thị kéo theo có thể rất lớn

Chuỗi ràng buộc:

\[
x_0\Rightarrow x_1
\Rightarrow x_2
\Rightarrow\cdots
\]

có thể tạo đường DFS dài theo số literal.

Chương trình dùng frame lặp để tránh chuỗi lời gọi đệ quy quá sâu. Stack tường minh vẫn có thể cần \(O(n)\) bộ nhớ; lợi ích là không phụ thuộc vào độ sâu ngăn xếp lời gọi.

`reserve` giúp hạn chế cấp phát lại, nhưng không cho phép giữ một tham chiếu vào vector qua lần push tùy ý. Nếu sửa mã và giữ tham chiếu, phải xét lại thời gian sống của nó.

## 14. Các lỗi mô hình và cài đặt thường gặp

### 14.1. Chỉ tạo một đỉnh cho mỗi biến

Đồ thị kéo theo cần literal đúng và literal phủ định. Một biến tạo hai đỉnh. Nếu chỉ có một đỉnh, không thể biểu diễn nhất quán các quan hệ từ \(\neg x\).

### 14.2. Thêm cạnh \(a\to b\) và \(b\to a\) cho mệnh đề \(a\lor b\)

Hai cạnh đó biểu diễn \(a=b\), không phải OR.

Công thức đúng:

\[
\neg a\to b,\qquad \neg b\to a.
\]

Kiểm tra trên bộ \(a=1,b=0\): OR cho phép, còn quan hệ tương đương không cho phép.

### 14.3. Quên phủ định cả hai lựa chọn bị cấm

Cấm \(a,b\) cùng đúng phải thêm:

\[
\neg a\lor\neg b.
\]

Nếu thêm \(a\lor b\), chương trình lại cấm cả hai sai, một điều kiện khác hẳn.

Viết rõ tổ hợp bị cấm trước khi gọi API giúp phát hiện lỗi này.

### 14.4. Một mệnh đề chỉ thêm một cung

Một mệnh đề OR cần hai cung theo cách dựng chuẩn. Nếu chỉ thêm \(\neg a\to b\), thiếu cạnh phản đảo và không còn đúng đồ thị kéo theo mà cách dựng nghiệm đã chứng minh.

Dùng một hàm `add_or` duy nhất để gom hai phép thêm cạnh, thay vì tự thêm cung ở nhiều nơi.

### 14.5. Nhầm lựa chọn \(0\) với phủ định mã số

Nếu mã literal là `2*i + value`, phủ định là `id ^ 1`, không phải:

~~~cpp
-id
~~~

và cũng không phải:

~~~cpp
id + 1
~~~

cho mọi đỉnh. `id + 1` chỉ đi từ mã chẵn sang mã lẻ, nhưng đi từ mã lẻ sẽ sang biến tiếp theo.

Chỉ số có dấu trong đầu vào là một cách viết khác với mã đỉnh nội bộ. Phải giải mã trước khi dùng phép XOR.

### 14.6. Lấy dấu so sánh mã SCC từ một cài đặt khác

Một bộ kiểm tra có thể đúng về khả thi nhưng in nghiệm vi phạm mệnh đề vì dùng dấu so sánh sai chiều.

Với đúng Kosaraju của bài:

~~~cpp
value[i] = comp[true_literal] > comp[false_literal];
~~~

Nếu đổi thuật toán SCC hoặc đổi hướng hai lượt, chứng minh lại chiều. Không sửa dấu ngẫu nhiên để qua một ví dụ mà chưa hiểu thứ tự mã.

### 14.7. Dùng thứ tự vào thay cho thứ tự hoàn tất

Lượt đầu Kosaraju cần thêm đỉnh lúc ra khỏi frame, sau khi mọi cạnh đã xét. Thứ tự vào không bảo đảm lượt hai tách đúng SCC.

Nếu phiên bản “DFS lặp” chỉ push nhiều đỉnh rồi pop chúng, nó có thể phủ đúng phần tới được nhưng chưa tạo đúng hậu thứ tự cần dùng.

### 14.8. Chỉ duyệt phần kéo theo từ một literal

Ta chưa biết literal nào sẽ đúng. Đồ thị cần được phân hoạch SCC trên toàn bộ \(2n\) đỉnh.

Chỉ DFS từ \(x_0\) không đủ: mâu thuẫn có thể nằm ở một biến hoàn toàn khác hoặc trong một thành phần không nối tới literal đó.

### 14.9. Coi không có SCC mâu thuẫn là đủ để in giá trị mặc định

Điều kiện SCC xác định có nghiệm. Để in một nghiệm, vẫn phải dựng cách gán nhất quán từ thứ tự topo hoặc một quy trình tương đương.

Gán tất cả biến bằng \(0\) hoặc theo chỉ số đỉnh tùy ý có thể vi phạm các mệnh đề dù hệ khả thi.

### 14.10. Giữ cạnh cũ khi kiểm tra một hệ mới

Nếu mỗi lần kiểm tra thêm tạm một điều kiện, cần đảm bảo lần tiếp theo không vô tình giữ điều kiện đã hết hiệu lực.

Ví dụ tìm kiếm nhị phân ngưỡng không đơn điệu theo thứ tự các lần kiểm tra: có thể thử ngưỡng cao rồi ngưỡng thấp. Bộ giải chỉ biết những cạnh hiện đang lưu, không tự rút lại xung đột của ngưỡng trước.

Tạo mới bộ giải cho mỗi lần kiểm tra là cách đơn giản khi cận cho phép. Các cơ chế tái sử dụng hoặc rollback cần thiết kế riêng.

### 14.11. Xếp lịch sai ở đầu mút

Khoảng đóng và nửa mở có cách xét chạm khác nhau. Nếu đề cho một công việc kết thúc lúc công việc khác bắt đầu, dùng so sánh `<` như ví dụ. Nếu đề cấm cả việc chạm, cần điều kiện khác.

Một lỗi ở hàm phát hiện xung đột làm công thức sai ngay trước khi 2-SAT chạy.

### 14.12. Ép một biến bằng một cạnh ngược chiều

Để buộc literal \(a\) đúng, dùng:

\[
\neg a\to a.
\]

Cạnh \(a\to\neg a\) lại cấm \(a\) đúng và buộc nó sai trong mọi nghiệm khả thi.

Gọi `force_true(a)` qua mệnh đề \(a\lor a\) tránh phải nhớ chiều cạnh ở từng chỗ.

## 15. Bộ kiểm thử tập trung vào dấu phủ định

### 15.1. Không có ràng buộc

~~~text
3 0
~~~

Hệ luôn có nghiệm. Mọi cách gán ba biến đều hợp lệ.

Ca này kiểm tra đỉnh literal cô lập, vòng ngoài SCC và việc không giả định có ít nhất một cạnh.

### 15.2. Ép một biến đúng

~~~text
1 1
1 1
~~~

Kết quả phải là:

~~~text
YES
1
~~~

Ca này kiểm tra cả chiều mệnh đề đơn và công thức lấy giá trị từ mã SCC.

### 15.3. Ép một biến sai

~~~text
1 1
-1 -1
~~~

Kết quả:

~~~text
YES
0
~~~

Nếu hai ca ép giá trị cho kết quả đảo nhau, hãy kiểm tra mã literal và chiều topo trước khi xem phần mô hình phức tạp.

### 15.4. Ép đồng thời hai giá trị

~~~text
1 2
1 1
-1 -1
~~~

Kết quả là `NO`. Đồ thị có hai literal đối nhau cùng SCC.

### 15.5. Mệnh đề luôn đúng

~~~text
1 1
1 -1
~~~

Hệ luôn có nghiệm. Hai cung là các khuyên ở literal tương ứng; chúng không nối biến với phủ định thành cùng SCC.

### 15.6. Mâu thuẫn do chuỗi kéo theo

Dùng ba biến và các mệnh đề:

\[
x_0,\quad
x_0\Rightarrow x_1,\quad
x_1\Rightarrow x_2,\quad
\neg x_2.
\]

Đầu vào:

~~~text
3 4
1 1
-1 2
-2 3
-3 -3
~~~

Kết quả `NO`. Không có một dòng riêng nào vừa chứa \(x\) và \(\neg x\) theo kiểu ép trực tiếp; mâu thuẫn xuất hiện qua các đường đi.

Ca này kiểm tra tính bắc cầu và việc dùng SCC, thay vì chỉ dò các mệnh đề đơn đối nhau.

### 15.7. Mâu thuẫn ở thành phần không nối biến đầu

~~~text
3 2
3 3
-3 -3
~~~

Kết quả `NO` dù biến \(x_0,x_1\) không có ràng buộc. Nếu chỉ duyệt từ literal của biến đầu, chương trình bỏ sót mâu thuẫn.

### 15.8. Đúng một trong hai

Công thức:

\[
(x_0\lor x_1)\land(\neg x_0\lor\neg x_1).
\]

Chỉ hai cách gán hợp lệ: \((0,1)\), \((1,0)\).

Nếu chương trình in \((1,1)\), thiếu điều kiện không đồng thời. Nếu in \((0,0)\), thiếu điều kiện ít nhất một.

### 15.9. Đầu mút lịch chạm nhau

Hai khoảng \([0,2)\) và \([2,4)\) không xung đột theo quy ước nửa mở. Thay khoảng thứ hai bằng \([1,4)\) thì có xung đột.

Kiểm tra hàm hình học hoặc thời gian riêng trước khi nghi ngờ bộ giải SCC.

### 15.10. Chuỗi kéo theo rất dài

Tạo nhiều biến với các ràng buộc:

\[
x_i\Rightarrow x_{i+1}.
\]

- Ép \(x_0\) đúng: mọi biến phía sau phải đúng.
- Ép thêm biến cuối sai: vô nghiệm.
- Không ép biến đầu: có thể còn nhiều nghiệm.

Ca lớn kiểm tra độ sâu của DFS lặp, đồng thời giúp kiểm tra công thức lấy nghiệm có thỏa mọi cạnh của chuỗi.

## 16. Đối chiếu bằng vét cạn trên dữ liệu nhỏ

### 16.1. Liệt kê mọi cách gán

Với số biến nhỏ, chẳng hạn \(n\le15\), có thể xét mọi bitmask:

\[
0\le\text{mask}<2^n.
\]

Mỗi bit là một giá trị biến. Đánh giá từng literal rồi từng mệnh đề.

Một cách gán hợp lệ nếu mọi mệnh đề đều đúng. Dùng kết quả đó để đối chiếu:

- Nếu không có mask hợp lệ, bộ giải phải trả vô nghiệm.
- Nếu có ít nhất một mask hợp lệ, bộ giải phải trả có nghiệm.
- Cách gán do bộ giải trả phải thỏa tất cả mệnh đề, không cần trùng mask tìm thấy đầu tiên.

### 16.2. Đánh giá literal theo cùng quy ước mã

Nếu dùng mã nội bộ:

\[
\operatorname{id}=2i+v,
\]

literal đúng khi giá trị biến \(i\) bằng \(v\).

~~~cpp
bool evaluate_literal(int literal_id, const vector<int>& value) {
    int variable = literal_id / 2;
    int required_value = literal_id & 1;
    return value[variable] == required_value;
}
~~~

Một mệnh đề:

~~~cpp
evaluate_literal(a, value) || evaluate_literal(b, value)
~~~

Không đánh giá literal âm bằng cách đổi dấu mã nội bộ; mã phủ định đã được biểu diễn bằng bit cuối.

### 16.3. Đối chiếu cả bài gốc, không chỉ công thức

Nếu bộ sinh mệnh đề bị sai nhưng cả bộ giải và bộ kiểm tra đều dùng cùng công thức sai, chúng vẫn có thể đồng ý.

Với bài lịch nhỏ:

1. Liệt kê mọi cách chọn hai phương án.
2. Kiểm tra trực tiếp các khoảng đã chọn có chồng nhau hay không.
3. Đối chiếu tính khả thi với 2-SAT.
4. Kiểm tra trực tiếp lịch mà bộ giải trả.

Cách này tách việc kiểm tra mô hình khỏi việc kiểm tra thuật toán SCC.

Tương tự, với bài chọn vị trí, kiểm tra trực tiếp khoảng cách của các vị trí đã chọn theo đề. Không chỉ thế vào các mệnh đề do cùng một hàm sinh ra.

### 16.4. Tính chất của một nghiệm đã dựng

Với một cách gán hợp lệ:

- Đúng một trong mỗi cặp literal \(x,\neg x\) là đúng.
- Mọi literal trong cùng SCC có cùng giá trị.
- Mọi cung \(a\to b\) không được có \(a\) đúng và \(b\) sai.
- Mọi mệnh đề OR có ít nhất một literal đúng.
- Cấu hình bài gốc nhận từ cách gán không vi phạm ràng buộc.

Chỉ kiểm tra điều kiện “không biến nào cùng SCC với phủ định” chưa đủ để xác nhận dòng giá trị đã in đúng. Đó là tiêu chuẩn tồn tại nghiệm; công thức trích nghiệm vẫn có thể được viết sai.

### 16.5. Giữ ca gây sai để tái hiện

Khi tự tạo đồ thị logic ngẫu nhiên nhỏ, nếu phát hiện khác biệt:

- Lưu đúng danh sách mệnh đề hoặc dữ liệu bài gốc.
- Giữ quy ước đánh số.
- In cách gán và mệnh đề đầu tiên bị vi phạm.
- Nếu cần, in mã SCC của hai literal liên quan.

Bắt đầu từ một mệnh đề vi phạm thường giúp tìm nhanh hơn việc đọc toàn bộ đồ thị kéo theo. Có thể rút bớt các mệnh đề không cần thiết trong ca sai để lộ một lỗi dấu hoặc lỗi thứ tự đơn giản.

## 17. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Báo có nghiệm nhưng dòng gán sai | Dấu so sánh SCC và mã literal có khớp không? |
| OR bị hiểu thành hai biến giống nhau | Có thêm nhầm cạnh \(a\leftrightarrow b\) không? |
| Cấm cặp lại buộc ít nhất một lựa chọn | Có quên phủ định cả hai literal bị cấm không? |
| Ép đúng thành ép sai | Cạnh mệnh đề đơn có đi từ phủ định đến literal cần ép không? |
| Bỏ sót mâu thuẫn dây chuyền | Có tìm SCC đầy đủ, hay chỉ kiểm tra các dòng trực tiếp không? |
| Bỏ sót ở biến xa | Có duyệt toàn bộ \(2n\) đỉnh literal không? |
| Mâu thuẫn sau nhiều lần kiểm tra | Có giữ cạnh tạm của lần trước không? |
| Runtime Error | Chỉ số âm đầu vào đã được giải mã đúng chưa? Có frame hết hiệu lực không? |
| Time Limit Exceeded | Chi phí sinh xung đột có là \(O(n^2)\) hoặc chạy lại nhiều lần không? |
| Memory Limit Exceeded | Có tính cả đồ thị đảo và số mệnh đề sinh thêm không? |
| Chỉ sai khi khoảng chạm nhau | Quy ước khoảng đóng/nửa mở có đúng đề không? |
| Khác đáp án mẫu nhưng thỏa mọi ràng buộc | Đề cho phép bất kỳ nghiệm nào hay yêu cầu ưu tiên cụ thể? |

Khi lời giải sai, kiểm tra theo hai tầng:

1. Từ dữ kiện gốc tới mệnh đề có đúng không?
2. Từ mệnh đề tới SCC và cách gán có đúng không?

Bảng chân trị hai biến, ca ép một biến và vét cạn nhỏ là ba công cụ đơn giản để tách hai tầng này.

## 18. Bài tập tự luyện

### Bài 1 — Dịch ràng buộc

Đặt \(x_i=1\) nghĩa là công việc \(i\) chọn phương án \(1\).

Viết mệnh đề cho từng yêu cầu:

1. Không được đồng thời \(x_0=0\) và \(x_1=1\).
2. Nếu \(x_1=0\) thì \(x_2=0\).
3. Đúng một trong \(x_0,x_2\) bằng \(1\).
4. Bắt buộc \(x_2=1\).

### Bài 2 — Thêm cạnh

Với mệnh đề:

\[
\neg x_0\lor x_1,
\]

1. Viết hai cạnh logic.
2. Viết mã hai cạnh theo quy ước \(2i\) là literal âm, \(2i+1\) là literal dương.
3. Vì sao không thêm cạnh \(x_1\to x_0\)?

### Bài 3 — Nhận diện vô nghiệm

Công thức:

\[
(x_0\lor x_1)
\land(\neg x_0\lor x_1)
\land(x_0\lor\neg x_1)
\land(\neg x_0\lor\neg x_1).
\]

1. Có nghiệm không?
2. Thử giải thích bằng bốn cách gán.
3. Điều kiện SCC nào phải xuất hiện?

### Bài 4 — Một biến bị ép

Công thức chỉ có mệnh đề:

\[
x_0\lor x_0.
\]

1. Hai literal có cùng SCC không?
2. Biến có được tự do chọn cả hai giá trị không?
3. Có đường kéo theo nào chứng minh giá trị bị ép?

### Bài 5 — Xếp lịch

Hai công việc:

~~~text
A0 = [0,3), A1 = [5,7)
B0 = [2,4), B1 = [3,5)
~~~

Mỗi công việc chọn đúng một khoảng, các khoảng không được chồng nhau.

1. Những cặp lựa chọn nào xung đột?
2. Viết mệnh đề tương ứng.
3. Cho một cách chọn hợp lệ.
4. A0 và B1 có xung đột không?

### Bài 6 — Chi phí toàn bài

Có \(n\) đối tượng, mỗi đối tượng hai phương án. Kiểm tra xung đột của từng cặp phương án mất \(O(1)\), sinh tối đa một mệnh đề.

1. Xét mọi cặp đối tượng tốn bao nhiêu?
2. Số mệnh đề xấu nhất là bao nhiêu theo \(n\)?
3. Vì sao “SCC tuyến tính” chưa có nghĩa toàn bài \(O(n)\)?

### Bài 7 — Mệnh đề ba literal

Yêu cầu ít nhất một trong \(a,b,c\) đúng.

1. Công thức \((a\lor b)\land(b\lor c)\) có tương đương không?
2. Cho một cách gán làm lộ khác biệt.
3. Chỉ cấm từng cặp cùng đúng có thay thế được yêu cầu ban đầu không?

## 19. Hướng dẫn tự đối chiếu bài tập

### Bài 1

1. Cấm \((\neg x_0)\land x_1\):
   \[
   x_0\lor\neg x_1.
   \]
2. \((\neg x_1)\Rightarrow(\neg x_2)\):
   \[
   x_1\lor\neg x_2.
   \]
3. Đúng một:
   \[
   (x_0\lor x_2)\land(\neg x_0\lor\neg x_2).
   \]
4. Ép đúng:
   \[
   x_2\lor x_2.
   \]

### Bài 2

Hai cạnh:

\[
x_0\to x_1,\qquad
\neg x_1\to\neg x_0.
\]

Theo mã:

~~~text
1 -> 3
2 -> 0
~~~

Cạnh \(x_1\to x_0\) là chiều kéo theo ngược, không phải phản đảo. Thêm nó sẽ thay đổi ràng buộc thành mạnh hơn.

### Bài 3

Vô nghiệm. Bốn mệnh đề lần lượt loại:

- \((0,0)\).
- \((1,0)\).
- \((0,1)\).
- \((1,1)\).

Không còn cách gán nào. Đồ thị kéo theo phải có ít nhất một biến cùng SCC với phủ định; với hệ này các quan hệ tạo mâu thuẫn cho cả hai biến.

### Bài 4

Hai literal nằm ở hai SCC khác nhau, nhưng \(x_0\) bị ép đúng.

Có cạnh:

\[
\neg x_0\to x_0.
\]

Nếu chọn \(x_0\) sai, literal \(\neg x_0\) đúng và kéo theo \(x_0\) đúng, mâu thuẫn. Điều kiện “khác SCC” chứng minh hệ có nghiệm, không chứng minh biến tự do.

### Bài 5

Chỉ A0 và B0 chồng nhau, tại khoảng \([2,3)\). Ràng buộc:

\[
x_A\lor x_B.
\]

Có thể chọn A0 và B1; chúng chạm ở thời điểm \(3\) nên không chồng theo khoảng nửa mở. Các cặp có A1 cũng không chồng với hai khoảng của B trong dữ liệu đã cho.

### Bài 6

Có bốn cặp phương án cho mỗi cặp đối tượng:

\[
4\binom n2=O(n^2).
\]

Số mệnh đề có thể \(O(n^2)\), nên đồ thị kéo theo và phép SCC cũng có thể có kích thước bậc hai theo số đối tượng gốc.

Tuyến tính ở đây là theo số biến **cộng số mệnh đề đã sinh**, không chỉ theo \(n\).

### Bài 7

Không tương đương. \(a=0,b=0,c=1\) thỏa \(a\lor b\lor c\), nhưng không thỏa \(a\lor b\).

Cấm từng cặp cùng đúng lại thể hiện “không quá một đúng”, cho phép cả ba sai và cấm nhiều cấu hình mà yêu cầu “ít nhất một” cho phép. Đây là một điều kiện khác.

## 20. Quy trình mô hình hóa và giải 2-SAT

1. **Chọn biến:** mỗi biến phải có hai giá trị diễn tả rõ hai tình huống.
2. **Định nghĩa literal:** literal đúng tương ứng một lựa chọn cụ thể, kể cả phương án \(0\).
3. **Viết ràng buộc bằng logic trước:** OR, cấm đồng thời, kéo theo, bằng nhau hoặc khác nhau.
4. **Kiểm tra bảng giá trị:** đặc biệt phân biệt “không cùng đúng” với “đúng một”.
5. **Chuyển mỗi mệnh đề thành hai cung:** \(\neg a\to b\), \(\neg b\to a\).
6. **Giữ mã phủ định nhất quán:** hai đỉnh mỗi biến và phép `^ 1`.
7. **Tính cả chi phí sinh mệnh đề:** cặp xung đột có thể làm kích thước tăng bậc hai.
8. **Tìm SCC trên toàn đồ thị:** không chỉ phần tới được từ một literal.
9. **Kiểm tra mâu thuẫn:** một biến cùng SCC với phủ định thì vô nghiệm.
10. **Dựng nghiệm theo chiều topo đã chứng minh:** không sao chép dấu so mã từ cài đặt khác.
11. **Thế nghiệm vào mọi mệnh đề và bài gốc khi tự luyện.**
12. **Không tự hứa tính chất tối ưu:** bộ giải chuẩn trả một nghiệm bất kỳ nếu có.

2-SAT hiệu quả khi các lựa chọn nhị phân và ràng buộc được biểu diễn chính xác bằng mệnh đề hai literal. Đồ thị kéo theo đưa quan hệ logic về đường đi; SCC phát hiện các mâu thuẫn hai chiều, còn thứ tự giữa các SCC cho phép dựng một cấu hình thỏa tất cả ràng buộc.
