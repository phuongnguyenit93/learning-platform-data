# Sử dụng binary lifting để tìm tổ tiên và LCA

## 1. Khi đi từng cạnh lên cha không còn đủ nhanh

Cho một cây có \(n\) đỉnh và một gốc \(r\). Các truy vấn thường gặp là:

- Tổ tiên cách đỉnh \(v\) đúng \(k\) cạnh là ai?
- Tổ tiên chung thấp nhất của hai đỉnh \(u,v\) là ai?
- Đường đi giữa \(u,v\) có bao nhiêu cạnh?
- Đỉnh thứ \(k\), đếm từ \(0\), trên đường từ \(u\) tới \(v\) là đỉnh nào?

Nếu đã có mảng cha, một truy vấn tổ tiên có thể được trả lời bằng cách đi lên từng bước. Tổ tiên chung cũng có thể tìm bằng cách đưa hai đỉnh lên dần cho tới khi gặp nhau.

Nhưng độ sâu cây có thể bằng \(n-1\). Với \(n,q\) cỡ \(200\,000\), làm \(O(n)\) cho mỗi truy vấn có thể dẫn tới hàng chục tỷ bước.

**Binary lifting — nhảy nhị phân — lưu trước các bước nhảy lên cha có độ dài là lũy thừa của hai.** Nhờ phân tích một số nguyên thành các bit, ta thay nhiều bước đơn bằng \(O(\log n)\) bước nhảy.

Đây là một phương pháp tiền xử lý cây tĩnh:

\[
O(n\log n)\text{ thời gian và bộ nhớ},
\]

sau đó trả lời truy vấn tổ tiên hoặc LCA trong:

\[
O(\log n).
\]

Mấu chốt không chỉ là một công thức bảng. Cần định nghĩa rõ gốc, độ sâu, tổ tiên của chính đỉnh đó và trường hợp đi lên quá gốc.

## 2. Gốc, cha, độ sâu và tổ tiên

### 2.1. Cây vô hướng được định hướng bằng một gốc

Một cây vô hướng liên thông có đúng một đường đơn giữa mọi cặp đỉnh.

Khi chọn gốc \(r\):

- Mỗi đỉnh \(v\ne r\) có một cha là đỉnh đứng trước nó trên đường từ \(r\) đến \(v\).
- Gốc không có cha thật.
- Độ sâu `depth[v]` là số cạnh từ gốc tới \(v\).
- `depth[r] = 0`.

Chọn gốc khác có thể làm thay đổi quan hệ cha và LCA. Nó không thay đổi đường vô hướng giữa hai đỉnh hoặc số cạnh trên đường đó.

Trong bài học, đầu vào được bảo đảm là một cây. Chỉ có \(n-1\) cạnh chưa tự đủ nếu không có điều kiện liên thông: một đồ thị có chu trình ở một phần và đỉnh cô lập ở phần khác cũng có thể có \(n-1\) cạnh.

### 2.2. Định nghĩa tổ tiên thứ \(k\)

Với \(k\ge0\), tổ tiên thứ \(k\) của \(v\) là đỉnh nhận được sau khi đi từ \(v\) lên cha đúng \(k\) cạnh.

Quy ước:

- Tổ tiên thứ \(0\) của \(v\) là chính \(v\).
- Tổ tiên thứ `depth[v]` là gốc.
- Nếu \(k>\operatorname{depth}[v]\), không có tổ tiên như vậy.

Trong đầu ra mẫu, trường hợp không có được biểu diễn bằng \(-1\).

Không đếm số đỉnh thay cho số cạnh. Đường \(v\to parent[v]\) có hai đỉnh nhưng chỉ là một bước lên tổ tiên.

### 2.3. Tổ tiên chung thấp nhất

Tổ tiên chung thấp nhất của \(u,v\), viết là:

\[
\operatorname{LCA}(u,v),
\]

là tổ tiên chung có độ sâu lớn nhất theo gốc đã chọn.

Ở đây, một đỉnh được xem là tổ tiên của chính nó. Do đó:

\[
\operatorname{LCA}(u,u)=u.
\]

Nếu \(u\) là tổ tiên của \(v\):

\[
\operatorname{LCA}(u,v)=u.
\]

Từ “thấp nhất” nói về vị trí gần hai đỉnh hơn trong cây có gốc, không nói về mã đỉnh nhỏ nhất, trọng số nhỏ nhất hay thứ tự duyệt.

### 2.4. Vì sao LCA tồn tại và duy nhất?

Đường từ mỗi đỉnh về gốc là duy nhất. Hai đường về gốc có phần chung kết thúc tại gốc. Đỉnh đầu tiên chúng gặp khi đi từ phía hai đỉnh lên là điểm chung sâu nhất.

Nếu có hai tổ tiên chung khác nhau, chúng cùng nằm trên một đường từ gốc xuống, nên một đỉnh sâu hơn đỉnh kia. Chỉ đỉnh sâu nhất có thể là LCA.

Với cây liên thông, mọi cặp đều có LCA. Với một rừng, hai đỉnh khác thành phần không có LCA chung; cần xử lý bằng mã thành phần thay vì dùng nguyên giả thiết cây liên thông.

## 3. Ví dụ xuyên suốt

Chọn gốc \(0\), các cạnh:

~~~text
0 -- 1
0 -- 2
1 -- 3
1 -- 4
2 -- 5
5 -- 6
5 -- 7
7 -- 8
~~~

Hình cây:

~~~text
        0
       / \
      1   2
     / \   \
    3   4   5
           / \
          6   7
               \
                8
~~~

Độ sâu và cha:

| Đỉnh \(v\) | Cha thật | `depth[v]` |
|---:|---:|---:|
| \(0\) | Không có | \(0\) |
| \(1\) | \(0\) | \(1\) |
| \(2\) | \(0\) | \(1\) |
| \(3\) | \(1\) | \(2\) |
| \(4\) | \(1\) | \(2\) |
| \(5\) | \(2\) | \(2\) |
| \(6\) | \(5\) | \(3\) |
| \(7\) | \(5\) | \(3\) |
| \(8\) | \(7\) | \(4\) |

Một số kết quả:

\[
\operatorname{LCA}(3,4)=1,
\]

\[
\operatorname{LCA}(6,8)=5,
\]

\[
\operatorname{LCA}(4,8)=0,
\]

\[
\operatorname{LCA}(5,8)=5.
\]

Từ đỉnh \(8\), các tổ tiên theo số bước là:

~~~text
0 bước: 8
1 bước: 7
2 bước: 5
3 bước: 2
4 bước: 0
5 bước: không có
~~~

Một cài đặt trả \(0\) cho mọi số bước lớn hơn \(4\) đã dùng quy ước kỹ thuật của bảng thay cho định nghĩa truy vấn. Ta sẽ tách hai điều đó rõ ràng.

## 4. Bảng nhảy lũy thừa hai

### 4.1. Hàm cha quy ước tại gốc

Để tránh chỉ số không hợp lệ khi xây bảng, cài đặt trong bài đặt:

\[
p(r)=r,
\]

còn với \(v\ne r\), \(p(v)\) là cha thật.

Sau đó lưu:

\[
\operatorname{up}[j][v]=p^{\,2^j}(v).
\]

Nghĩa là đi theo hàm cha quy ước \(2^j\) lần. Nếu số bước vượt độ sâu, kết quả kỹ thuật giữ ở gốc.

Khi số bước không vượt độ sâu, giá trị này đúng là tổ tiên toán học tương ứng.

Để trả lời truy vấn tổ tiên thật, vẫn phải kiểm tra \(k\le\operatorname{depth}[v]\). Quy ước gốc tự trỏ chỉ làm bảng an toàn, không tạo thêm tổ tiên thật phía trên gốc.

### 4.2. Cơ sở và công thức nhân đôi

Mức \(0\) ứng với \(2^0=1\) bước:

\[
\operatorname{up}[0][v]=p(v).
\]

Với \(j>0\), đi \(2^j\) bước bằng hai lần đi \(2^{j-1}\) bước:

\[
\operatorname{up}[j][v]
=
\operatorname{up}[j-1]
\left[
\operatorname{up}[j-1][v]
\right].
\]

Cài đặt theo hướng bảng `up[level][vertex]`:

~~~cpp
for (int j = 1; j < LOG; ++j) {
    for (int v = 0; v < n; ++v) {
        up[j][v] = up[j - 1][up[j - 1][v]];
    }
}
~~~

Phải thống nhất hướng chỉ số. Nếu một đoạn dùng `up[v][j]`, đoạn khác dùng `up[j][v]`, chương trình có thể truy cập sai hoặc trả giá trị không có nghĩa.

### 4.3. Ví dụ bảng của cây chín đỉnh

Theo quy ước gốc tự trỏ:

~~~text
Đỉnh v:   0 1 2 3 4 5 6 7 8
up[0][v]: 0 0 0 1 1 2 5 5 7
up[1][v]: 0 0 0 0 0 0 2 2 5
up[2][v]: 0 0 0 0 0 0 0 0 0
up[3][v]: 0 0 0 0 0 0 0 0 0
~~~

Mức \(1\) là hai bước, nên `up[1][8] = 5`. Mức \(2\) là bốn bước, nên `up[2][8] = 0`.

Các mức vượt độ sâu giữ gốc. Chúng không được dùng để trả “có tổ tiên” nếu truy vấn đi quá số cạnh thật về gốc.

## 5. Chọn số mức `LOG`

### 5.1. Cần phủ được độ sâu lớn nhất

Trong cây \(n\) đỉnh, độ sâu không vượt \(n-1\).

Chọn `LOG` sao cho:

\[
2^{\mathrm{LOG}}>n.
\]

Lưu các mức:

\[
0,1,\ldots,\mathrm{LOG}-1.
\]

Một cách tính:

~~~cpp
int LOG = 1;
while ((1LL << LOG) <= n) {
    ++LOG;
}
~~~

Với \(n=200\,000\), `LOG = 18`, các mức là \(0\) đến \(17\). Mọi số không quá \(199\,999\) đều biểu diễn được bằng các bit đó.

Với \(n=1\), `LOG = 1`, vẫn có một hàng cơ sở cho gốc.

### 5.2. Vì sao truy vấn \(k=10^{18}\) không bắt buộc có 60 mức?

Ở bài tổ tiên trên cây hữu hạn, nếu:

\[
k>\operatorname{depth}[v],
\]

ta trả \(-1\) ngay. Nếu không, \(k\le n-1\), nên bảng theo \(n\) đủ.

Không được chỉ xét vài bit thấp của \(10^{18}\) rồi bỏ các bit cao. Trước hết phải kiểm tra có tổ tiên hay không.

Điều này khác đồ thị hàm có chu trình, nơi quá trình đi tiếp không kết thúc và số bước rất lớn vẫn có một đỉnh kết quả. Trong cây với truy vấn tổ tiên thật, đi quá gốc là không tồn tại.

### 5.3. Kiểu của phép dịch

Dùng `1LL` khi tính lũy thừa hai theo giới hạn phù hợp. `1 << j` bắt đầu từ kiểu `int`, nên dịch vượt số bit của kiểu là không hợp lệ.

Với cận \(n\le200\,000\), số mức nhỏ và vòng tính trên an toàn. Nếu thay bài bằng số trạng thái cực lớn hoặc số bước 64 bit tùy ý, phải xét lại kiểu và miền dịch, không giữ một biểu thức rồi mặc định nó dùng được cho mọi cận.

## 6. Tìm tổ tiên thứ \(k\) bằng các bit

### 6.1. Phân tích số bước thành lũy thừa hai

Ví dụ:

\[
13=8+4+1=2^3+2^2+2^0.
\]

Nếu đỉnh có đủ độ sâu, có thể đi lên:

- \(8\) bước bằng mức \(3\).
- \(4\) bước bằng mức \(2\).
- \(1\) bước bằng mức \(0\).

Mỗi lần thay đỉnh hiện tại bằng giá trị bảng ở mức tương ứng.

Vì tất cả đều là các lần áp dụng cùng hàm cha, thứ tự các nhóm bước không làm thay đổi kết quả. Có thể duyệt bit từ thấp lên hoặc từ cao xuống.

### 6.2. Không dùng bảng trước khi kiểm tra quá gốc

Với biến \(k\) kiểu `long long`:

~~~cpp
if (k < 0 || k > depth[v]) {
    return -1;
}

int steps = static_cast<int>(k);
for (int j = 0; j < LOG; ++j) {
    if ((steps >> j) & 1) {
        v = up[j][v];
    }
}
return v;
~~~

Sau kiểm tra, biết \(0\le k\le n-1\), nên chuyển sang `int` an toàn theo cận bài mẫu.

Không chuyển `k` sang `int` trước rồi mới kiểm tra. Một giá trị lớn có thể bị thu hẹp và trông như một số nhỏ hợp lệ.

### 6.3. Bất biến của phép nhảy

Trong quá trình duyệt bit:

- Các bit đã xử lý biểu diễn một tổng số bước đã thực hiện.
- Đỉnh hiện tại là tổ tiên của đỉnh ban đầu sau đúng số bước đó.
- Mỗi bit bật \(j\) thêm đúng \(2^j\) bước.

Sau mọi bit, tổng số bước là \(k\), nên đỉnh cuối đúng là tổ tiên thứ \(k\).

Với \(k=0\), không bit nào bật và đỉnh giữ nguyên. Không cần một nhánh riêng để tránh tự di chuyển thêm một bước.

## 7. Tìm LCA bằng hai pha

### 7.1. Pha một: đưa về cùng độ sâu

Giả sử `depth[u] >= depth[v]`. Nâng \(u\) lên:

\[
d=\operatorname{depth}[u]-\operatorname{depth}[v]
\]

bước.

Việc này không bỏ qua LCA, vì LCA là tổ tiên của \(v\), có độ sâu không lớn hơn `depth[v]`. Phần đường của \(u\) nằm sâu hơn mức đó không thể là tổ tiên chung thấp nhất.

Sau pha này:

\[
\operatorname{depth}[u]=\operatorname{depth}[v].
\]

Nếu \(u=v\), đây chính là LCA. Trường hợp một đỉnh là tổ tiên của đỉnh kia được xử lý tại đây.

### 7.2. Pha hai: nâng cả hai nhưng chưa vượt LCA

Nếu hai đỉnh còn khác nhau, duyệt mức từ `LOG - 1` xuống \(0\):

~~~cpp
if (up[j][u] != up[j][v]) {
    u = up[j][u];
    v = up[j][v];
}
~~~

Chỉ nhảy khi hai tổ tiên ở cùng mức khác nhau.

Sau vòng lặp, \(u,v\) là hai đỉnh khác nhau ngay dưới LCA, có cùng cha. Trả:

~~~cpp
up[0][u]
~~~

Không trả chính `u` hoặc `v` ở trường hợp này.

### 7.3. Vì sao phải so khác nhau?

Hai đỉnh sau pha một có cùng độ sâu. Gọi LCA thật là \(c\).

Nếu một bước nhảy đưa cả hai tới \(c\) hoặc cao hơn \(c\), hai kết quả phải bằng nhau: phía trên \(c\), hai đường về gốc đã trùng.

Do đó:

\[
\operatorname{up}[j][u]\ne\operatorname{up}[j][v]
\]

bảo đảm hai điểm nhảy vẫn nằm dưới \(c\). Ta có thể bỏ qua đoạn đó mà chưa vượt mất đáp án.

Nếu hai giá trị bằng nhau, chưa nên nhảy theo quy tắc này. Hãy thử bước ngắn hơn để tiến sát LCA từ dưới.

### 7.4. Vì sao duyệt mức từ lớn xuống nhỏ?

Ta muốn đi lên xa nhất có thể mà vẫn giữ hai đỉnh ở dưới LCA. Sau khi một bước lớn không dùng được, các mức nhỏ hơn cho phép tinh chỉnh vị trí.

Sau khi xử lý mức \(0\):

- Hai đỉnh vẫn khác nhau, vì chỉ nhận bước có hai kết quả khác nhau.
- Cha của chúng không thể khác nhau; nếu khác, bước mức \(0\) đã được dùng thêm.
- Cha chung đó chính là \(c\).

Vì vậy, độ phức tạp là một lần nâng độ sâu và một vòng qua các mức:

\[
O(\log n).
\]

### 7.5. Không cần nhị phân trên giá trị mã đỉnh

Tên “binary lifting” nói về độ dài bước nhảy \(1,2,4,8,\ldots\), không phải thứ tự mã đỉnh.

Không dùng phép so `u < v` để quyết định đỉnh nào sâu hơn. Mã nhỏ có thể nằm ở lá, mã lớn có thể là gốc. Chỉ `depth` và bảng cha mới có ý nghĩa cấu trúc ở đây.

## 8. Khoảng cách và đỉnh thứ \(k\) trên đường

### 8.1. Số cạnh giữa hai đỉnh

Đặt:

\[
c=\operatorname{LCA}(u,v).
\]

Đường \(u\leadsto v\) gồm:

- Đi từ \(u\) lên \(c\).
- Đi từ \(c\) xuống \(v\).

Số cạnh:

\[
\operatorname{dist}(u,v)
=
\operatorname{depth}[u]+\operatorname{depth}[v]
-2\operatorname{depth}[c].
\]

Nếu \(u=v\), công thức bằng \(0\). Nếu đề hỏi số đỉnh trên đường, cộng thêm \(1\).

Đây là khoảng cách theo số cạnh của cây không trọng số. Nếu cạnh có trọng số, chỉ dùng độ sâu không đủ để tính tổng trọng số.

### 8.2. Đỉnh ở vị trí \(k\), đếm từ \(0\)

Đường bắt đầu ở \(u\), kết thúc ở \(v\). Đặt:

\[
a=\operatorname{depth}[u]-\operatorname{depth}[c],
\]

\[
b=\operatorname{depth}[v]-\operatorname{depth}[c],
\]

\[
L=a+b.
\]

Vị trí hợp lệ:

\[
0\le k\le L.
\]

- Nếu \(k\le a\), kết quả là tổ tiên thứ \(k\) của \(u\).
- Nếu \(k>a\), kết quả nằm trên đoạn đi xuống phía \(v\). Nhìn từ \(v\) đi ngược lên, nó cách \(v\):
  \[
  L-k
  \]
  cạnh, nên là tổ tiên thứ \(L-k\) của \(v\).

Công thức nhánh sau không phải tổ tiên thứ \(k-a\) của \(v\). \(k-a\) là số bước tính từ LCA đi xuống, khác khoảng cách đi lên tính từ đích.

### 8.3. Ví dụ trên đường \(4\leadsto8\)

Đường là:

~~~text
4 -> 1 -> 0 -> 2 -> 5 -> 7 -> 8
~~~

Có \(6\) cạnh, \(7\) đỉnh.

| Vị trí \(k\) từ \(4\) | Đỉnh |
|---:|---:|
| \(0\) | \(4\) |
| \(1\) | \(1\) |
| \(2\) | \(0\) |
| \(3\) | \(2\) |
| \(4\) | \(5\) |
| \(5\) | \(7\) |
| \(6\) | \(8\) |

Vị trí \(7\) không hợp lệ. Tại \(k=2\), kết quả là chính LCA \(0\); điều kiện \(k\le a\) bao gồm đúng điểm nối hai nửa đường.

## 9. Chương trình C++17 hoàn chỉnh

### 9.1. Đầu vào

~~~text
n q root
n - 1 dòng cạnh u v
q dòng truy vấn
~~~

Các truy vấn:

- `K v k`: tổ tiên thứ \(k\) của \(v\); in \(-1\) nếu không có.
- `L u v`: LCA của \(u,v\) theo gốc `root`.
- `D u v`: số cạnh trên đường giữa \(u,v\).
- `P u v k`: đỉnh vị trí \(k\) từ \(u\) trên đường tới \(v\), đếm từ \(0\); in \(-1\) nếu vượt đường.

Ràng buộc minh họa:

- \(1\le n\le200\,000\).
- \(0\le q\le200\,000\).
- Đỉnh từ \(0\) đến \(n-1\), gốc hợp lệ.
- Dữ liệu là một cây vô hướng liên thông.
- \(0\le k\le10^{18}\).
- Đầu vào hợp lệ.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

class BinaryLifting {
private:
    int LOG;
    vector<int> depth;
    vector<vector<int>> up;

    // Điều kiện: số bước không vượt độ sâu của v.
    int lift_small(int v, int steps) const {
        for (int j = 0; j < LOG; ++j) {
            if ((steps >> j) & 1) {
                v = up[j][v];
            }
        }
        return v;
    }

public:
    BinaryLifting(const vector<vector<int>>& adj, int root) {
        int n = static_cast<int>(adj.size());

        LOG = 1;
        while ((1LL << LOG) <= n) {
            ++LOG;
        }

        depth.assign(n, -1);
        up.assign(LOG, vector<int>(n, root));

        queue<int> q;
        depth[root] = 0;
        up[0][root] = root;
        q.push(root);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int v : adj[u]) {
                if (depth[v] != -1) {
                    continue;
                }

                depth[v] = depth[u] + 1;
                up[0][v] = u;
                q.push(v);
            }
        }

        for (int j = 1; j < LOG; ++j) {
            for (int v = 0; v < n; ++v) {
                up[j][v] = up[j - 1][up[j - 1][v]];
            }
        }
    }

    int depth_of(int v) const {
        return depth[v];
    }

    int kth_ancestor(int v, long long k) const {
        if (k < 0 || k > depth[v]) {
            return -1;
        }
        return lift_small(v, static_cast<int>(k));
    }

    int lca(int a, int b) const {
        if (depth[a] < depth[b]) {
            swap(a, b);
        }

        a = lift_small(a, depth[a] - depth[b]);
        if (a == b) {
            return a;
        }

        for (int j = LOG - 1; j >= 0; --j) {
            if (up[j][a] != up[j][b]) {
                a = up[j][a];
                b = up[j][b];
            }
        }

        return up[0][a];
    }

    int distance_edges(int u, int v) const {
        int c = lca(u, v);
        return depth[u] + depth[v] - 2 * depth[c];
    }

    int kth_on_path(int u, int v, long long k) const {
        int c = lca(u, v);
        int first_part = depth[u] - depth[c];
        int second_part = depth[v] - depth[c];
        int length = first_part + second_part;

        if (k < 0 || k > length) {
            return -1;
        }

        if (k <= first_part) {
            return kth_ancestor(u, k);
        }
        return kth_ancestor(v, static_cast<long long>(length) - k);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q, root;
    cin >> n >> q >> root;

    vector<vector<int>> adj(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    BinaryLifting table(adj, root);

    while (q--) {
        char type;
        cin >> type;

        if (type == 'K') {
            int v;
            long long k;
            cin >> v >> k;
            cout << table.kth_ancestor(v, k) << '\n';
        } else if (type == 'L') {
            int u, v;
            cin >> u >> v;
            cout << table.lca(u, v) << '\n';
        } else if (type == 'D') {
            int u, v;
            cin >> u >> v;
            cout << table.distance_edges(u, v) << '\n';
        } else if (type == 'P') {
            int u, v;
            long long k;
            cin >> u >> v >> k;
            cout << table.kth_on_path(u, v, k) << '\n';
        }
    }

    return 0;
}
~~~

Mã dùng BFS để tìm cha và độ sâu. Vì đầu vào là cây liên thông, mọi đỉnh đều được phát hiện, và bảng mức \(0\) được gán đầy đủ trước khi xây các mức cao.

Chương trình không cần thứ tự hoàn tất của DFS, nên BFS là lựa chọn trực tiếp. Một DFS lặp cũng dùng được nếu nó tạo đúng cha và độ sâu. Không cần DFS đệ quy có thể sâu \(n\).

### 9.3. Đầu vào mẫu

~~~text
9 12 0
0 1
0 2
1 3
1 4
2 5
5 6
5 7
7 8
K 8 0
K 8 2
K 8 4
K 8 1000000000000000000
L 3 4
L 6 8
L 4 8
D 4 8
P 4 8 3
P 4 8 6
P 4 8 7
L 5 8
~~~

Đầu ra:

~~~text
8
5
0
-1
1
5
0
6
2
8
-1
5
~~~

### 9.4. Nếu đầu vào đánh số từ \(1\)

Trừ \(1\) khi đọc:

- Hai đầu mỗi cạnh.
- Gốc.
- Các đỉnh truy vấn.

Khi in:

- Kết quả là mã đỉnh và khác \(-1\): cộng \(1\).
- Kết quả không tồn tại: giữ \(-1\).
- Kết quả là số cạnh của `D`: không cộng \(1\).

Đừng đổi một số bước thành số đỉnh chỉ vì đang dùng chỉ số đỉnh từ \(1\). Hai quy ước độc lập với nhau.

## 10. Các truy vấn khác dùng cùng bảng

### 10.1. Kiểm tra một đỉnh có là tổ tiên của đỉnh khác không

Theo gốc cố định:

\[
u\text{ là tổ tiên của }v
\iff
\operatorname{LCA}(u,v)=u.
\]

Đây là phép kiểm tra \(O(\log n)\) bằng lớp hiện có:

~~~cpp
bool is_ancestor(const BinaryLifting& table, int u, int v) {
    return table.lca(u, v) == u;
}
~~~

Quan hệ này tính cả \(u=v\). Nếu đề yêu cầu tổ tiên nghiêm ngặt, thêm điều kiện \(u\ne v\).

Không suy ra tổ tiên từ điều kiện `depth[u] <= depth[v]`. Hai đỉnh khác nhánh vẫn có thể thỏa so độ sâu đó.

### 10.2. Khoảng cách trên cây có trọng số

Giả sử cạnh có trọng số và đã lưu:

\[
\operatorname{rootDistance}[v]
=
\text{tổng trọng số trên đường từ gốc tới }v.
\]

Với \(c=\operatorname{LCA}(u,v)\), tổng trọng số trên đường đơn \(u\leadsto v\):

\[
\operatorname{rootDistance}[u]
+
\operatorname{rootDistance}[v]
-
2\operatorname{rootDistance}[c].
\]

Công thức giống theo độ sâu vì phần từ gốc tới \(c\) bị tính hai lần và cần bỏ đi.

Bảng LCA vẫn dựa vào số cạnh và quan hệ cha, không dựa vào trọng số. Không dùng tổng trọng số từ gốc để thay `depth` trong pha cân bằng: cạnh trọng số \(0\), âm hoặc khác nhau không cho biết cần đi lên bao nhiêu cạnh.

Với \(|w|\le10^9\), \(n\le200\,000\), tổng đường có thể cỡ \(2\cdot10^{14}\), nên dùng `long long`.

Nếu có trọng số âm, công thức vẫn cho tổng trên đường đơn duy nhất của cây. Không diễn giải nó như bài hành trình ngắn nhất cho phép đi lại cạnh âm tùy ý; việc lặp cạnh âm là một mô hình khác.

### 10.3. Đổi gốc LCA mà không đổi cạnh

Giả sử bảng được xây theo một gốc cố định \(r_0\), nhưng truy vấn hỏi LCA khi coi \(r\) là gốc mới.

Tính bằng bảng cũ:

\[
a=\operatorname{LCA}_{r_0}(u,v),
\]

\[
b=\operatorname{LCA}_{r_0}(u,r),
\]

\[
c=\operatorname{LCA}_{r_0}(v,r).
\]

Đáp án theo gốc mới là đỉnh có độ sâu lớn nhất theo \(r_0\) trong ba đỉnh \(a,b,c\).

~~~cpp
int lca_with_root(const BinaryLifting& table, int u, int v, int root) {
    int answer = table.lca(u, v);
    int b = table.lca(u, root);
    int c = table.lca(v, root);

    if (table.depth_of(b) > table.depth_of(answer)) {
        answer = b;
    }
    if (table.depth_of(c) > table.depth_of(answer)) {
        answer = c;
    }

    return answer;
}
~~~

Hàm dùng ba LCA nên vẫn là \(O(\log n)\), không cần dựng lại bảng cho mỗi gốc hỏi.

### 10.4. Vì sao quy tắc ba LCA đúng?

Ba đường vô hướng:

\[
P(u,v),\qquad P(u,r),\qquad P(v,r)
\]

có một điểm phân nhánh chung duy nhất, có thể trùng với một trong ba đỉnh. Khi lấy \(r\) làm gốc, điểm đó chính là LCA của \(u,v\): hai đường từ \(r\) đi tới \(u,v\) trùng nhau tới điểm ấy rồi tách ra.

Khi nhìn theo gốc cố định \(r_0\), trong ba LCA cặp \(a,b,c\), điểm phân nhánh là giá trị sâu nhất. Hai giá trị còn lại trùng nhau, hoặc cả ba cùng trùng một đỉnh.

Do đó, chọn theo độ sâu cố định trả đúng điểm phân nhánh, tức LCA với gốc mới.

Ví dụ cây xuyên suốt, đổi gốc thành \(5\), hỏi \(u=4,v=8\):

\[
a=0,\quad b=0,\quad c=5.
\]

Đỉnh sâu nhất trong bảng cũ là \(5\), đúng là LCA theo gốc mới.

### 10.5. Tổ tiên theo một gốc truy vấn mới

Nếu coi \(r\) là gốc, các tổ tiên của \(v\) nằm trên đường \(v\leadsto r\).

Vì vậy:

~~~cpp
table.kth_on_path(v, root, k)
~~~

trả tổ tiên thứ \(k\) theo gốc mới, với \(-1\) khi đi vượt hết đường tới gốc đó.

Cùng một bảng theo gốc cố định vẫn xử lý được nhờ truy vấn đỉnh trên đường vô hướng. Không chỉ sửa `up[0][root]` rồi coi toàn bộ bảng đã chuyển sang gốc mới.

Độ sâu theo gốc mới có thể tính bằng:

\[
\operatorname{depth}_r(v)=\operatorname{dist}(r,v).
\]

Khoảng cách giữa hai đỉnh không đổi khi đổi gốc, vì cạnh của cây không đổi.

## 11. Dùng thời điểm DFS để kiểm tra tổ tiên nhanh hơn

### 11.1. Một lựa chọn bổ sung

Nếu cần rất nhiều phép kiểm tra tổ tiên, có thể chạy DFS lấy khoảng cây con:

- `tin[u]` là vị trí preorder khi vào \(u\).
- Tăng đồng hồ một lần khi phát hiện mỗi đỉnh.
- `tout[u]` là giá trị đồng hồ sau khi hoàn tất toàn bộ cây con của \(u\).

Theo quy ước này, cây con của \(u\) chiếm một khoảng nửa mở:

\[
[\operatorname{tin}[u],\operatorname{tout}[u]).
\]

Khi ấy:

\[
u\text{ là tổ tiên của }v
\iff
\operatorname{tin}[u]\le\operatorname{tin}[v]
<
\operatorname{tout}[u].
\]

Mỗi phép kiểm tra là \(O(1)\).

Đây là dữ liệu bổ sung, không phải một mảng đã có sẵn trong chương trình BFS ở mục 9. Muốn dùng công thức phải thực sự tạo các thời điểm bằng một DFS đúng thứ tự vào và ra.

### 11.2. Không trộn hai quy ước đồng hồ

Có một cách khác tăng đồng hồ cả lúc vào lẫn lúc ra. Khi đó, các khoảng thời điểm cũng dùng được để xét bao nhau, nhưng giá trị `tout` không còn là đầu phải của đoạn preorder có số phần tử bằng kích thước cây con theo quy ước vừa nêu.

Không ghép:

- `tin` từ một lần duyệt.
- `tout` theo một cách đếm khác.
- Một công thức cây con lấy từ cài đặt thứ ba.

Chọn một quy ước và ghi rõ ý nghĩa. Tên biến giống nhau không bảo đảm cách tính tương đương.

### 11.3. Một phiên bản LCA khác dựa trên kiểm tra tổ tiên

Nếu có `isAncestor` thời gian hằng số:

1. Nếu \(u\) là tổ tiên của \(v\), trả \(u\).
2. Nếu \(v\) là tổ tiên của \(u\), trả \(v\).
3. Từ mức lớn xuống nhỏ, nếu `up[j][u]` chưa là tổ tiên của \(v\), nhảy \(u\) lên đó.
4. Trả cha của \(u\).

Bất biến: giữ \(u\) ở dưới LCA và chưa trở thành tổ tiên của \(v\). Bước nhảy chỉ được nhận nếu chưa chạm hoặc vượt điểm chung.

Cách này cũng \(O(\log n)\). Nó cần các khoảng DFS, còn cách cân bằng độ sâu của chương trình mẫu chỉ cần độ sâu và bảng cha.

Không có yêu cầu phải dùng cả hai. Chọn một phiên bản dễ kiểm tra theo dữ liệu đã tiền xử lý.

## 12. Mở rộng mỗi bước nhảy bằng một giá trị tổng hợp

### 12.1. Bảng cha chỉ cho biết đích, chưa cho mọi thông tin đường

Có thể cần biết:

- Tổng trọng số \(k\) cạnh đi lên.
- Cạnh lớn nhất hoặc nhỏ nhất trên một đường.
- Phép gộp dữ liệu các cạnh khi đi tới tổ tiên.

Cùng với `up[j][v]`, lưu thông tin của đoạn dài \(2^j\) bắt đầu tại \(v\) đi lên.

Ví dụ tổng:

\[
\operatorname{sum}[0][v]
=
\text{trọng số cạnh từ }v\text{ tới cha},
\]

\[
\operatorname{sum}[j][v]
=
\operatorname{sum}[j-1][v]
+
\operatorname{sum}[j-1][\operatorname{up}[j-1][v]].
\]

Khi nhảy một bit, cộng giá trị của đoạn tương ứng trước khi thay đỉnh.

### 12.2. Phép gộp phải phù hợp và có phần tử rỗng

Để ghép các đoạn, phép gộp cần có tính kết hợp. Ví dụ:

- Tổng: phần tử rỗng là \(0\).
- Max: cần một giá trị nhỏ hơn mọi trọng số hợp lệ hoặc trạng thái rỗng riêng.
- Min: cần một giá trị lớn hơn mọi trọng số hợp lệ hoặc trạng thái rỗng riêng.

Với trọng số âm, không dùng \(0\) làm max của đoạn rỗng rồi coi đó là một cạnh thật.

Gốc tự trỏ trong bảng cha cần đi kèm giá trị rỗng cho phần cạnh giả. Không tự gán một trọng số cạnh thật cho phép “đứng yên tại gốc”.

### 12.3. Đường hai chiều cần giữ hướng khi phép gộp không giao hoán

Với tổng, min hoặc max, gộp đoạn từ \(u\) lên LCA và từ \(v\) lên LCA thường không phụ thuộc thứ tự.

Nhưng nếu dữ liệu là:

- Chuỗi ký tự trên đường.
- Phép nhân ma trận theo thứ tự.
- Một phép biến đổi không giao hoán.

thì đoạn từ LCA xuống \(v\) có hướng ngược với đoạn từ \(v\) lên LCA. Có thể cần lưu hai hướng hoặc đảo cách ghép.

LCA tách đường đúng về cấu trúc, nhưng không tự làm phép gộp có thứ tự trở nên giao hoán.

### 12.4. Tính lại bộ nhớ

Mỗi trường bổ sung có \(O(n\log n)\) ô. Thêm một mảng `long long` vào bảng có thể tốn nhiều byte hơn chính bảng cha `int`.

Nếu chỉ cần tổng trọng số đường, công thức `rootDistance` với một mảng \(O(n)\) đã đủ, không nhất thiết phải lưu tổng ở mọi mức nhảy.

Chọn dữ liệu nhỏ nhất đáp ứng truy vấn:

- Tổ tiên và LCA: bảng cha.
- Tổng trọng số đường tĩnh: thêm tổng từ gốc.
- Max hoặc min trên đường: thường cần cấu trúc gộp phù hợp, bảng nhảy là một lựa chọn.

## 13. Độ phức tạp và lựa chọn cách cài đặt

### 13.1. Chi phí tiền xử lý

Với danh sách kề của cây:

- Đọc \(n-1\) cạnh và lưu hai chiều: \(O(n)\).
- BFS tìm cha và độ sâu: \(O(n)\).
- Xây `LOG` hàng, mỗi hàng \(n\) đỉnh: \(O(n\log n)\).

Tổng:

\[
O(n\log n).
\]

Bộ nhớ của danh sách kề và hàng đợi là \(O(n)\), bảng nhảy chiếm \(O(n\log n)\).

### 13.2. Chi phí mỗi truy vấn

| Truy vấn | Các thao tác chính | Thời gian |
|---|---|---:|
| Tổ tiên thứ \(k\) hợp lệ | Tối đa `LOG` bit | \(O(\log n)\) |
| Tổ tiên vượt độ sâu | Một phép so | \(O(1)\) |
| LCA | Nâng độ sâu, rồi vòng mức giảm | \(O(\log n)\) |
| Khoảng cách | Một LCA và công thức | \(O(\log n)\) |
| Đỉnh thứ \(k\) trên đường | Một LCA và một lần tìm tổ tiên | \(O(\log n)\) |
| LCA đổi gốc truy vấn | Ba LCA | \(O(\log n)\) |

Với \(q\) truy vấn:

\[
O(n\log n+q\log n)
\]

là cận xấu nhất theo chương trình mẫu.

### 13.3. Ước tính bộ nhớ bảng

Với \(n=200\,000\), `LOG=18`:

\[
18\cdot200\,000=3\,600\,000
\]

ô cha.

Nếu mỗi `int` chiếm \(4\) byte, dữ liệu thô:

\[
3\,600\,000\cdot4
=
14\,400\,000\text{ byte},
\]

khoảng \(14{,}4\) MB theo đơn vị thập phân.

Ngoài bảng còn có:

- Độ sâu.
- Danh sách kề với hai bản ghi mỗi cạnh.
- Hàng đợi BFS.
- Các đối tượng vector và capacity dư.
- Mảng bổ sung nếu lưu trọng số, thời điểm DFS hoặc tổng hợp đường.

Không lấy riêng số byte bảng cha làm tổng bộ nhớ.

Cách lưu `up[level][vertex]` chỉ tạo khoảng `LOG` vector hàng. Cách lưu một vector động cho mỗi đỉnh có nhiều đối tượng vector hơn. Cả hai cùng bậc \(O(n\log n)\), nhưng overhead và cách truy cập có thể khác.

### 13.4. Vì sao không dùng một hàm đi cha đơn giản cho mọi truy vấn?

Đi từng cha có chi phí \(O(h)\), với \(h\) là độ sâu phải đi. Trên cây đường \(n\) đỉnh, \(h\) có thể cỡ \(n\).

Nếu \(q\) cũng cỡ \(n\), cận có thể là \(O(nq)\). Binary lifting dùng thêm bộ nhớ và tiền xử lý để giảm mỗi truy vấn xuống logarit.

Nếu chỉ có một vài truy vấn và giới hạn nhỏ, cách đi từng cha có thể đủ và đơn giản. Không cần xây bảng lớn khi bài không có nhu cầu, nhưng quyết định phải dựa vào cận xấu nhất thay vì hình cây trông cân bằng trong ví dụ.

### 13.5. Các phương án LCA khác

Nếu đề chỉ cần LCA, có thể xem xét:

- Euler tour và RMQ.
- Một thuật toán LCA offline khi biết trước toàn bộ truy vấn.

Chúng có cách tiền xử lý, bộ nhớ và loại truy vấn hỗ trợ khác nhau. Binary lifting đặc biệt thuận tiện khi cần thêm tổ tiên thứ \(k\) hoặc đỉnh theo vị trí trên đường.

Một mảng preorder mỗi đỉnh xuất hiện một lần không tự là Euler tour RMQ đầy đủ cho LCA. Không thay một bảng nhảy bằng một mảng duyệt bất kỳ rồi lấy đỉnh có độ sâu nhỏ nhất trong khoảng mà thiếu cấu trúc tương ứng.

## 14. Rừng, gốc thay đổi và cạnh thay đổi

### 14.1. Mở rộng sang rừng

Muốn xử lý nhiều cây rời nhau:

1. Chạy BFS hoặc DFS từ từng đỉnh chưa thăm.
2. Gán mã thành phần.
3. Mỗi gốc thành phần tự trỏ trong bảng cha.
4. Với truy vấn LCA, nếu hai mã thành phần khác nhau, trả không tồn tại trước khi nhảy.

Không áp công thức khoảng cách với LCA bằng \(-1\), vì đó không phải chỉ số đỉnh hợp lệ.

Có thể thêm một siêu gốc để nối các cây về mặt kỹ thuật, nhưng LCA là siêu gốc không đồng nghĩa hai đỉnh có đường trong rừng gốc. Cần diễn giải và xử lý riêng các truy vấn khác thành phần.

### 14.2. Đổi gốc không phải đổi cấu trúc cạnh

Các công thức ba LCA và đỉnh trên đường giải quyết việc thay gốc logic trong một cây tĩnh.

Chúng không hỗ trợ việc xóa một cạnh, gắn lại một cây con ở chỗ khác hoặc nối hai cây rồi tách ra. Các thao tác đó thay đổi nhiều quan hệ tổ tiên.

Sửa riêng `up[0][v]` không đủ: các đỉnh con và nhiều mức bảng có thể phụ thuộc vào liên kết vừa đổi.

### 14.3. Thêm một lá là một trường hợp đặc biệt

Nếu chỉ thêm một đỉnh mới làm lá dưới một cha đã có:

- Cha, độ sâu của các đỉnh cũ giữ nguyên.
- Có thể xây các mức nhảy cho lá mới từ dữ liệu của cha trong \(O(\log N_{\max})\).
- Nếu biết trước số đỉnh tối đa, có thể chọn số mức theo cận đó.

Đây là khả năng cập nhật có cấu trúc đơn giản. Không suy ra bảng nhảy hỗ trợ mọi dạng cây động.

Chương trình mẫu xây một lần cho cây cố định, không cấp phát và cập nhật theo các thao tác thêm lá.

## 15. Những lỗi thường gặp

### 15.1. Trả gốc cho mọi \(k\) quá lớn

Bảng dùng gốc tự trỏ để tránh chỉ số sai. Nếu truy vấn đi quá độ sâu, đó vẫn là không có tổ tiên thật.

Cần kiểm tra trước:

~~~cpp
k > depth[v]
~~~

Không dựa vào giá trị bảng đã bão hòa tại gốc để kết luận truy vấn có đáp án.

### 15.2. Thu hẹp \(k\) trước khi kiểm tra

Lỗi:

~~~cpp
int steps = static_cast<int>(k);
if (steps > depth[v]) {
    return -1;
}
~~~

Với \(k\) rất lớn, `steps` không còn biểu diễn đúng số bước. Phải so `k` kiểu đủ rộng với độ sâu trước, rồi mới chuyển khi đã biết nó nhỏ.

Tương tự, không chỉ chạy vòng qua `LOG` bit thấp của một \(k\) lớn mà không kiểm tra các bit cao.

### 15.3. Chọn số mức thiếu ở biên lũy thừa hai

Một cây đường có độ sâu \(16\) cần xử lý được bit \(4\), tương ứng bước nhảy \(2^4\).

Nếu chỉ cấp các mức \(0,1,2,3\), truy vấn \(16\) bước bị bỏ mất bit cao.

Tính số mức từ cận \(n\) hoặc từ độ sâu tối đa đã biết; thử cả các trường hợp gần \(2^j\). Không lấy một giá trị cố định nhỏ chỉ vì các ví dụ chưa cần mức lớn.

### 15.4. Dùng cha gốc bằng \(-1\) rồi truy cập trực tiếp

Nếu `up[0][root] = -1` mà vẫn xây:

~~~cpp
up[j][v] = up[j - 1][up[j - 1][v]];
~~~

có thể truy cập `up[j - 1][-1]`.

Có hai thiết kế hợp lệ:

- Gốc tự trỏ, như chương trình mẫu, rồi kiểm tra độ sâu khi trả tổ tiên thật.
- Dùng sentinel không tồn tại, nhưng phải kiểm tra nó trước mỗi lần lấy chỉ số hoặc có một hàng sentinel an toàn được thiết kế rõ.

Không trộn cách khởi tạo của thiết kế này với công thức không kiểm tra của thiết kế kia.

### 15.5. Xây bảng khi dữ liệu mức trước chưa đầy đủ

Công thức ở mức \(j\) cần dữ liệu mức \(j-1\) của một đỉnh khác.

Vòng ngoài theo mức bảo đảm cả hàng trước đã sẵn sàng:

~~~cpp
for (int j = 1; j < LOG; ++j) {
    for (int v = 0; v < n; ++v) {
        // ...
    }
}
~~~

Nếu đổi vòng ngoài theo mã đỉnh, không chắc tổ tiên có mã nhỏ hơn đỉnh con. Cách xây theo từng đỉnh vẫn có thể đúng nếu đỉnh được xử lý theo một thứ tự cha-trước-con và các mức của cha đã có, nhưng cần bảo đảm đó.

Thứ tự số đỉnh từ \(0\) tới \(n-1\) không phải tự nhiên là thứ tự cha-trước-con.

### 15.6. Quên cân bằng độ sâu trước LCA

Quy tắc nâng cả hai cùng \(2^j\) dựa vào việc chúng đang cùng độ sâu. Nếu chưa cân bằng, hai tổ tiên bằng hoặc khác nhau không cho cùng lập luận về việc có vượt LCA không.

Đưa đỉnh sâu hơn lên bằng chênh lệch độ sâu trước.

### 15.7. Không trả sớm khi hai đỉnh đã gặp

Sau cân bằng, nếu `a == b`, đó là LCA.

Nếu vẫn chạy tới cuối rồi trả `up[0][a]`, chương trình trả cha của đáp án, sai khi một đỉnh là tổ tiên của đỉnh kia.

Các ca `L u u` và `L ancestor descendant` bắt được lỗi này.

### 15.8. Nhảy khi hai tổ tiên bằng nhau

Trong pha hai của cách cân bằng độ sâu, chỉ nhảy khi:

~~~cpp
up[j][a] != up[j][b]
~~~

Hai tổ tiên bằng nhau có thể nằm tại LCA hoặc phía trên. Nhảy theo điều kiện bằng nhau làm mất điểm cần tìm.

Không lấy điều kiện từ phiên bản LCA khác dùng `isAncestor` rồi thay tên biến mà thiếu chứng minh tương ứng.

### 15.9. Trả một trong hai đỉnh sau pha hai

Khi pha hai kết thúc trong trường hợp hai đỉnh chưa gặp, chúng ở ngay dưới LCA. Cần trả cha chung:

~~~cpp
up[0][a]
~~~

Không trả `a` hoặc `b`. Trường hợp đã gặp được xử lý bằng nhánh trả sớm riêng.

### 15.10. Nhầm mã đỉnh với độ sâu

Không dùng `max(u,v)` hoặc so `u<v` để quyết định đỉnh nào cần nâng. Đỉnh mang mã lớn có thể là gốc.

Gốc không nhất thiết là \(0\) hoặc \(1\). Phần đọc và tiền xử lý phải dùng đúng gốc của đề.

### 15.11. Tính sai vị trí trên nửa đường đi xuống

Nếu vị trí \(k\) nằm sau LCA khi đi từ \(u\), khoảng cách đi ngược từ \(v\) là:

\[
\operatorname{dist}(u,v)-k.
\]

Không phải \(k\), cũng không phải \(k-a\) với \(a\) là khoảng từ \(u\) tới LCA.

Kiểm tra cả hai đầu đường và vị trí LCA giúp phát hiện lỗi đảo chiều này.

### 15.12. Dùng một chiều cạnh cho cây vô hướng

Khi đầu vào là cạnh \(u-v\), thêm cả hai chiều. Nếu chỉ thêm chiều được viết trong dòng, BFS từ gốc có thể không tới được mọi đỉnh.

Một cây hợp lệ không bảo đảm các cạnh đầu vào được viết từ cha xuống con.

### 15.13. Dùng DFS đệ quy trên đường rất sâu

Độ phức tạp \(O(n)\) của bước duyệt không bảo đảm stack lời gọi đủ cho độ sâu \(n\).

Dùng BFS như chương trình mẫu hoặc một DFS lặp phù hợp. Bảng nhảy vẫn cần \(O(n\log n)\) bộ nhớ, nhưng tiền xử lý không phải dùng chuỗi lời gọi sâu.

### 15.14. Sửa gốc nhưng giữ cách truy vấn cũ

Thay một biến `root` trong chương trình không thay được các giá trị cha đã tiền xử lý.

Nếu chỉ đổi gốc truy vấn trên cùng cây, dùng công thức ba LCA hoặc đỉnh trên đường. Nếu muốn mọi truy vấn sau dùng một bảng cha theo gốc mới, phải dựng lại đúng cấu trúc hoặc dùng một cách xử lý tương đương.

### 15.15. Áp dụng cho đồ thị có chu trình như thể là cây

BFS hoặc DFS trên một đồ thị tổng quát cũng tạo một cây duyệt. LCA của cây duyệt không nhất thiết giải câu hỏi quan hệ tổ tiên hoặc đường đi của đồ thị gốc.

Ví dụ đồ thị có nhiều đường giữa hai đỉnh: đường trong cây duyệt chỉ là một lựa chọn, không phải mọi đường và chưa chắc ngắn nhất.

Binary lifting giải đúng trên quan hệ cha đã chọn; cần bảo đảm quan hệ đó thật sự là đối tượng đề hỏi.

## 16. Bộ kiểm thử có chủ đích

### 16.1. Một đỉnh

~~~text
1 6 0
K 0 0
K 0 1
L 0 0
D 0 0
P 0 0 0
P 0 0 1
~~~

Đầu ra:

~~~text
0
-1
0
0
0
-1
~~~

Ca này kiểm tra gốc tự trỏ nhưng không có tổ tiên thật phía trên, đường rỗng và số mức tối thiểu.

### 16.2. Cây đường

Cây:

~~~text
0 -- 1 -- 2 -- 3 -- 4
~~~

gốc \(0\).

Kết quả:

~~~text
K(4,0) = 4
K(4,1) = 3
K(4,2) = 2
K(4,4) = 0
K(4,5) = -1
L(2,4) = 2
D(0,4) = 4
~~~

Cây đường là trường hợp xấu cho việc đi cha từng bước và cho DFS đệ quy sâu.

### 16.3. Cây sao

Gốc \(0\), các đỉnh khác đều kề trực tiếp với \(0\).

Với hai lá khác nhau \(a,b\):

\[
\operatorname{LCA}(a,b)=0,\qquad
\operatorname{dist}(a,b)=2.
\]

Mỗi lá có tổ tiên thứ \(1\) là \(0\), nhưng không có tổ tiên thứ \(2\).

Ca này kiểm tra hai nhánh ngắn và việc nhiều đỉnh có cùng cha.

### 16.4. Một đỉnh là tổ tiên của đỉnh kia

Trong ví dụ xuyên suốt:

~~~text
L(5,8) = 5
L(2,6) = 2
L(0,8) = 0
~~~

Đây là các truy vấn phải kết thúc sau pha cân bằng khi hai đỉnh đã trùng. Nếu kết quả trở thành cha của đỉnh cần trả, thiếu nhánh trả sớm.

### 16.5. Hai nhánh sâu khác nhau

Trong ví dụ:

~~~text
L(6,8) = 5
L(4,8) = 0
L(3,4) = 1
~~~

Chúng kiểm tra LCA ở một đỉnh trong, ở gốc và ở cha chung trực tiếp.

Không chỉ thử một cây đường, vì trên cây đường mọi cặp luôn có quan hệ tổ tiên và không kiểm tra được đầy đủ pha nhảy đồng thời.

### 16.6. Biên lũy thừa hai

Tạo cây đường có ít nhất \(17\) đỉnh, gốc \(0\), đỉnh \(i\) có cha \(i-1\).

~~~text
K(16,13) = 3
K(16,16) = 0
K(16,17) = -1
~~~

Thử số bước quanh các mốc:

\[
2^j-1,\quad2^j,\quad2^j+1
\]

khi còn trong độ sâu cho phép. Thử số đỉnh \(n\) ngay trước, đúng và ngay sau một lũy thừa hai để kiểm tra cách tính `LOG`.

### 16.7. Gốc có mã lớn

Cũng cây đường \(0-1-2-3-4\), nhưng gốc là \(4\).

Khi ấy:

~~~text
K(0,2) = 2
L(0,1) = 1
L(0,3) = 3
D(0,4) = 4
~~~

Độ sâu và LCA đổi theo gốc; khoảng cách không đổi.

Ca này phát hiện giả định mã cha luôn nhỏ hơn mã con hoặc gốc luôn bằng \(0\).

### 16.8. Vị trí trên đường

Với đường từ \(4\) tới \(8\) trong ví dụ, thử:

- Vị trí \(0\): đỉnh \(4\).
- Vị trí \(2\): LCA \(0\).
- Vị trí \(3\): đỉnh \(2\).
- Vị trí \(6\): đỉnh \(8\).
- Vị trí \(7\): \(-1\).

Thử thêm chiều ngược từ \(8\) tới \(4\). Cùng một đường có thứ tự đỉnh đảo lại; công thức cần dựa trên đầu nguồn của truy vấn.

### 16.9. Số bước rất lớn

Với đỉnh bất kỳ của cây có \(n\le200\,000\), truy vấn tổ tiên \(10^{18}\) bước phải trả \(-1\).

Kết quả không phụ thuộc các bit thấp của số đó. Nếu chương trình vẫn trả một đỉnh, hãy kiểm tra điều kiện độ sâu trước khi nhảy.

### 16.10. Thứ tự cạnh và hướng viết cạnh thay đổi

Đảo thứ tự các dòng cạnh hoặc viết \(v\ u\) thay cho \(u\ v\), giữ nguyên cây vô hướng và gốc.

Cha, độ sâu, LCA và khoảng cách phải giữ nguyên vì đường từ gốc tới mỗi đỉnh là duy nhất.

Thứ tự BFS có thể khác, nhưng kết quả cấu trúc không phụ thuộc thứ tự hàng xóm trong một cây hợp lệ.

## 17. Đối chiếu bằng lời giải chậm trên cây nhỏ

### 17.1. Tổ tiên bằng cách đi từng cha

Với dữ liệu nhỏ:

1. Nếu \(k>\operatorname{depth}[v]\), trả không có.
2. Nếu hợp lệ, đi lên cha đúng \(k\) lần.
3. So với binary lifting.

Không mô phỏng \(10^{18}\) lần. Điều kiện độ sâu giải ngay các truy vấn quá lớn; phần mô phỏng hợp lệ chỉ cần tối đa \(n-1\) bước.

### 17.2. LCA bằng hai con trỏ đi lên

Một bộ đối chiếu đơn giản:

~~~cpp
int slow_lca(int u, int v,
             const vector<int>& parent, const vector<int>& depth) {
    while (depth[u] > depth[v]) {
        u = parent[u];
    }
    while (depth[v] > depth[u]) {
        v = parent[v];
    }
    while (u != v) {
        u = parent[u];
        v = parent[v];
    }
    return u;
}
~~~

Hàm giả sử hai đỉnh trong cùng cây, cha và độ sâu đã đúng. Chi phí \(O(h)\), phù hợp để so trên cây nhỏ.

Cách đối chiếu này không dùng bảng nhảy, nên có thể phát hiện lỗi công thức bảng, số mức hoặc vòng nhảy LCA.

### 17.3. Đường giữa hai đỉnh bằng BFS trực tiếp

Để kiểm tra `D` và `P` độc lập với công thức LCA:

1. Chạy BFS từ \(u\) trên cây nhỏ.
2. Lưu cha trong lần BFS đó.
3. Truy vết đường tới \(v\).
4. Đảo đường để có thứ tự từ \(u\).
5. So số cạnh và từng vị trí với kết quả chương trình.

Vì cây có một đường đơn duy nhất, đường thu được đúng là đường cần hỏi. Cách này giúp phát hiện sai công thức nửa đi xuống ngay cả khi LCA đã đúng.

### 17.4. Một số tính chất phải giữ

Với mọi đỉnh hợp lệ:

\[
\operatorname{LCA}(u,u)=u,
\]

\[
\operatorname{LCA}(u,v)=\operatorname{LCA}(v,u),
\]

\[
\operatorname{depth}[\operatorname{LCA}(u,v)]
\le
\min(\operatorname{depth}[u],\operatorname{depth}[v]).
\]

LCA phải thật sự nằm trên đường cha của cả hai đỉnh. Chỉ có độ sâu nhỏ hơn chưa đủ xác nhận điều đó.

Khoảng cách có:

\[
\operatorname{dist}(u,u)=0,\qquad
\operatorname{dist}(u,v)=\operatorname{dist}(v,u).
\]

Với \(L=\operatorname{dist}(u,v)\) và \(0\le k\le L\):

\[
P(u,v,k)=P(v,u,L-k).
\]

Với hai số bước \(a,b\ge0\), nếu \(a+b\le\operatorname{depth}[v]\):

\[
A(A(v,a),b)=A(v,a+b).
\]

Không áp biểu thức tổ tiên lồng nhau khi lần gọi đầu đã trả \(-1\).

### 17.5. Kiểm tra bảng riêng

Với mỗi ô có \(2^j\le\operatorname{depth}[v]\), có thể đi cha đúng \(2^j\) lần trên cây nhỏ và so với `up[j][v]`.

Với ô vượt độ sâu, kiểm tra đúng quy ước gốc tự trỏ của cài đặt, nhưng không dùng các ô đó như một câu trả lời tổ tiên tồn tại.

Một lỗi ở một hàng thấp sẽ lan lên nhiều hàng cao. Nếu truy vấn sai, kiểm tra mức cơ sở và công thức từng hàng giúp tìm nguyên nhân sớm hơn việc đọc một truy vấn LCA rất dài.

### 17.6. Sinh cây ngẫu nhiên và đổi nhãn

Một cách sinh cây nhỏ là với mỗi đỉnh mới \(v\), nối nó với một đỉnh đã có. Sau đó:

- Hoán vị nhãn đỉnh.
- Chọn gốc ngẫu nhiên.
- Trộn thứ tự cạnh và hướng viết hai đầu.
- So mọi cặp LCA và một tập truy vấn tổ tiên, đường đi.

Hoán vị nhãn giúp tránh bộ kiểm tra chỉ có cây mà cha luôn mang mã nhỏ hơn con. Một cài đặt vô tình dựa vào thứ tự mã có thể qua toàn bộ các cây sinh theo thứ tự thêm nếu không làm bước này.

Khi có khác biệt, giữ đầu vào nhỏ và truy vấn đầu tiên sai để tái hiện. Đối chiếu theo định nghĩa và quy ước gốc trước khi đổi các điều kiện nhảy.

## 18. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Truy vấn đi quá gốc vẫn trả gốc | Có kiểm tra `k > depth[v]` trước khi nhảy không? |
| Chỉ sai khi \(k\) rất lớn | Có thu hẹp kiểu hoặc chỉ xét các bit thấp trước khi kiểm tra độ sâu không? |
| Sai ở số bước là lũy thừa hai | Có thiếu một mức `LOG` hoặc sai giới hạn vòng bit không? |
| Sai khi gốc không phải \(0\) | Có dùng đúng gốc lúc BFS và đặt cha gốc tự trỏ không? |
| Cây đổi nhãn thì kết quả sai | Có xây bảng theo thứ tự mã mà thiếu dữ liệu tổ tiên không? |
| LCA của một đỉnh với chính nó bị trả cha | Có nhánh trả sớm sau cân bằng không? |
| LCA ở hai nhánh sâu bị trả quá cao | Có nhảy khi hai tổ tiên bằng nhau thay vì khác nhau không? |
| LCA trả một đỉnh ngay dưới đáp án | Có quên lấy cha sau pha hai không? |
| Khoảng cách lệch một | Có nhầm số đỉnh với số cạnh hoặc độ sâu gốc bằng \(1\) nhưng công thức không nhất quán không? |
| `P` đúng trước LCA, sai sau LCA | Có dùng số bước đi lên từ đích là `length - k` không? |
| Tổng trọng số đường sai nhưng LCA đúng | Có dùng độ sâu thay tổng trọng số từ gốc, hoặc kiểu số không đủ không? |
| Runtime Error ở gốc | Cha gốc có bằng \(-1\) trong một công thức truy cập không kiểm tra không? |
| Runtime Error trên cây đường dài | Có DFS đệ quy quá sâu hoặc cấp bảng thiếu không? |
| Sai giữa hai thành phần | Đầu vào là rừng và chưa kiểm tra mã thành phần trước LCA không? |
| Memory Limit Exceeded | Có dùng \(60\) mức dù truy vấn tổ tiên có thể chặn theo độ sâu, hoặc lưu dư bảng tổng hợp không? |
| Time Limit Exceeded | Có đi từng cha cho mỗi truy vấn lớn, hoặc dựng lại bảng cho mỗi gốc hỏi không? |

Một trình tự kiểm tra hợp lý:

1. Kiểm tra cha và độ sâu của một cây rất nhỏ.
2. Kiểm tra hàng `up[0]` và công thức từng mức.
3. Kiểm tra tổ tiên trước khi kiểm tra LCA.
4. Kiểm tra LCA trước khi kiểm tra khoảng cách và vị trí trên đường.
5. Cuối cùng kiểm tra đổi gốc hoặc các dữ liệu tổng hợp bổ sung.

Mỗi bước sau dùng kết quả của bước trước. Nếu hàng cơ sở sai, sửa công thức khoảng cách ở cuối chỉ che được một vài ví dụ.

## 19. Bài tập tự luyện

### Bài 1 — Quy ước gốc và tổ tiên thật

Một đỉnh \(v\) có độ sâu \(4\), gốc tự trỏ trong bảng.

1. Tổ tiên thứ \(0\) của \(v\) là gì?
2. Tổ tiên thứ \(4\) là gì?
3. Tổ tiên thứ \(5\) có tồn tại không?
4. Vì sao bảng có thể trả gốc cho bước \(8\), nhưng truy vấn tổ tiên thật vẫn phải trả \(-1\)?

### Bài 2 — Đọc bảng nhảy

Dùng cây ở mục 3, gốc \(0\).

1. `up[0][8]`, `up[1][8]`, `up[2][8]` bằng bao nhiêu?
2. Tìm tổ tiên thứ \(3\) của \(8\) bằng các bước nhảy.
3. Nếu đổi thứ tự đi \(1+2\) thành \(2+1\), kết quả có đổi không?
4. Tại sao không thể thay công thức bảng bằng `up[j][v] = up[j-1][v] + up[j-1][v]`?

### Bài 3 — Cân bằng và LCA

Dùng cây ở mục 3:

1. Tính \(\operatorname{LCA}(3,4)\).
2. Tính \(\operatorname{LCA}(6,8)\), nêu bước cân bằng độ sâu.
3. Tính \(\operatorname{LCA}(4,8)\).
4. Tính \(\operatorname{LCA}(5,8)\), giải thích vì sao cần trả sớm khi hai đỉnh gặp.

### Bài 4 — Đỉnh thứ \(k\) trên đường

Trên đường từ \(4\) tới \(8\):

1. Có bao nhiêu cạnh, bao nhiêu đỉnh?
2. Đỉnh tại các vị trí \(0,2,3,6\) là gì?
3. Vị trí \(7\) có hợp lệ không?
4. Nếu xét từ \(8\) tới \(4\), vị trí \(2\) là đỉnh nào?
5. Vì sao ở nửa đi xuống phải dùng `length - k` tính từ đích?

### Bài 5 — Đổi gốc

Bảng cũ xây theo gốc \(0\) của cây ví dụ. Truy vấn mới coi \(5\) là gốc.

1. Ba giá trị LCA cũ cần tính cho cặp \(4,8\) là gì?
2. LCA mới là đỉnh nào?
3. Các tổ tiên thứ \(1,2,3\) của \(8\) theo gốc mới là gì?
4. Có cần dựng lại toàn bộ bảng chỉ để trả các truy vấn đó không?

### Bài 6 — Trọng số và độ sâu

Cây có các cạnh:

~~~text
0 -- 1, trọng số 7
0 -- 2, trọng số 4
1 -- 3, trọng số -2
1 -- 4, trọng số 3
~~~

Gốc \(0\).

1. LCA của \(3,4\) là gì?
2. Đường \(3\leadsto4\) có bao nhiêu cạnh?
3. Tổng trọng số từ gốc tới \(3\) và \(4\) là bao nhiêu?
4. Tổng trọng số đường \(3\leadsto4\) là bao nhiêu?
5. Vì sao không dùng tổng trọng số làm độ sâu để cân bằng LCA?

### Bài 7 — Số mức và bộ nhớ

Một cây có \(n=200\,000\), mỗi ô cha là `int` 4 byte.

1. Cách tính `LOG` trong bài cho bao nhiêu mức?
2. Bảng cha có bao nhiêu ô và bao nhiêu byte dữ liệu thô?
3. Có cần \(60\) mức chỉ vì đầu vào cho \(k\le10^{18}\) không?
4. Nếu cộng khoảng cách của \(200\,000\) truy vấn, có nên mặc định biến tổng là `int` không?

### Bài 8 — Rừng và cập nhật

1. Trong một rừng có hai cây rời nhau, LCA của hai đỉnh thuộc hai cây có tồn tại không?
2. Nếu thêm một siêu gốc, có được coi đường đi qua siêu gốc là đường thật của rừng gốc không?
3. Nếu chỉ đổi gốc logic trên cùng cây, có thể dùng công thức ba LCA không?
4. Nếu xóa một cạnh rồi gắn cây con sang nơi khác, sửa một ô `up[0]` có đủ không?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Tổ tiên thứ \(0\) là chính \(v\). Tổ tiên thứ \(4\) là gốc. Tổ tiên thứ \(5\) không tồn tại.

Hàm cha kỹ thuật được quy ước giữ nguyên tại gốc để mọi ô bảng có chỉ số hợp lệ. Đó không phải định nghĩa thêm vô hạn tổ tiên cho một cây hữu hạn.

Truy vấn thật phải kiểm tra số bước so với độ sâu trước khi dùng bảng.

### Bài 2

\[
\operatorname{up}[0][8]=7,\qquad
\operatorname{up}[1][8]=5,\qquad
\operatorname{up}[2][8]=0.
\]

Ba bước:

- Đi hai bước từ \(8\) tới \(5\), rồi một bước tới \(2\); hoặc
- Đi một bước tới \(7\), rồi hai bước tới \(2\).

Kết quả đều là \(2\).

Mã đỉnh không phải một số đo có thể cộng để tạo tổ tiên. Công thức cần hợp thành hai lần áp dụng hàm đi lên, tức dùng giá trị lần đầu làm chỉ số đầu vào cho lần tiếp theo.

### Bài 3

\[
\operatorname{LCA}(3,4)=1.
\]

Với \(6,8\), độ sâu lần lượt là \(3,4\). Nâng \(8\) một bước tới \(7\), rồi tìm cha chung thấp nhất của \(6,7\), được \(5\).

\[
\operatorname{LCA}(4,8)=0.
\]

Với \(5,8\), nâng \(8\) hai bước tới \(5\). Hai đỉnh đã gặp, nên trả \(5\). Nếu trả cha sau đó, sẽ thành \(2\), sai.

### Bài 4

Đường:

~~~text
4, 1, 0, 2, 5, 7, 8
~~~

Có \(6\) cạnh, \(7\) đỉnh. Vị trí \(0,2,3,6\) lần lượt là:

~~~text
4, 0, 2, 8
~~~

Vị trí \(7\) vượt đường.

Chiều ngược:

~~~text
8, 7, 5, 2, 0, 1, 4
~~~

nên vị trí \(2\) là \(5\).

Đỉnh ở vị trí \(k\) tính từ đầu nguồn cách đích \(L-k\) cạnh. Trên nửa sau, đỉnh đó là một tổ tiên của đích với đúng khoảng cách này.

### Bài 5

Theo gốc cũ:

\[
\operatorname{LCA}(4,8)=0,\quad
\operatorname{LCA}(4,5)=0,\quad
\operatorname{LCA}(8,5)=5.
\]

Đỉnh sâu nhất là \(5\), nên LCA mới bằng \(5\).

Đường từ \(8\) tới gốc mới:

~~~text
8 -> 7 -> 5
~~~

Tổ tiên thứ \(1\) là \(7\), thứ \(2\) là \(5\), thứ \(3\) không tồn tại.

Dùng ba LCA và truy vấn vị trí trên đường bằng bảng cũ; không cần dựng lại.

### Bài 6

LCA là \(1\). Đường \(3\to1\to4\) có \(2\) cạnh.

Tổng từ gốc:

\[
\operatorname{rootDistance}[3]=7-2=5,
\]

\[
\operatorname{rootDistance}[4]=7+3=10.
\]

Tổng trên đường:

\[
5+10-2\cdot7=1.
\]

Tổng trọng số không cho biết số cạnh lên cha. Một cạnh có trọng số âm còn có thể làm tổng từ gốc giảm khi đi sâu hơn, nên không phù hợp làm độ sâu trong thuật toán LCA.

### Bài 7

`LOG=18`, lưu mức \(0\) tới \(17\).

Số ô:

\[
18\cdot200\,000=3\,600\,000.
\]

Số byte dữ liệu thô:

\[
3\,600\,000\cdot4=14\,400\,000.
\]

Không cần \(60\) mức cho tổ tiên thật: \(k\) vượt độ sâu trả \(-1\), còn số bước hợp lệ nhỏ hơn \(n\).

Mỗi khoảng cách có thể vừa `int`, nhưng tổng nhiều truy vấn có thể cỡ:

\[
200\,000\cdot199\,999
=
39\,999\,800\,000.
\]

Nên chọn kiểu tổng theo cận đó, chẳng hạn `long long`. Phép nhân tính cận cũng cần được thực hiện bằng kiểu đủ rộng.

### Bài 8

Hai đỉnh khác cây không có LCA trong rừng gốc. Siêu gốc là một bổ sung kỹ thuật, không tạo một đường thật vốn có của đầu vào.

Đổi gốc logic trong cùng cây tĩnh có thể dùng công thức ba LCA.

Xóa và gắn lại cây con thay đổi nhiều quan hệ tổ tiên. Sửa một ô mức cơ sở không cập nhật các bảng và độ sâu của những đỉnh phụ thuộc, nên chưa đủ.

## 21. Quy trình áp dụng binary lifting

1. **Xác nhận cấu trúc:** một cây liên thông, một rừng hay một quan hệ cha khác?
2. **Chốt gốc và quy ước tổ tiên:** bản thân là tổ tiên thứ \(0\); đi quá gốc có tồn tại hay không?
3. **Định nghĩa độ sâu bằng số cạnh:** không nhầm trọng số hoặc mã đỉnh.
4. **Tìm cha và độ sâu:** BFS hoặc DFS lặp khi có nguy cơ đường sâu.
5. **Chọn số mức theo cận thật:** cây hữu hạn chỉ cần phủ độ sâu nếu truy vấn quá gốc được loại.
6. **Xây mức cơ sở và nhân đôi:** giữ cùng hướng chỉ số và bảo đảm dữ liệu mức trước đã có.
7. **Trả lời tổ tiên bằng bit:** kiểm tra \(k\) trong kiểu đủ rộng trước khi thu hẹp.
8. **Trả lời LCA bằng hai pha:** cân bằng, trả sớm nếu gặp, rồi nâng đồng thời từ mức lớn xuống.
9. **Lấy cha sau pha hai:** khi hai đỉnh còn khác nhau ngay dưới LCA.
10. **Suy ra đường đi đúng đơn vị:** số cạnh, số đỉnh, vị trí đếm từ \(0\) hay từ \(1\).
11. **Chỉ lưu dữ liệu bổ sung cần thiết:** tổng từ gốc có thể đủ thay cho một bảng tổng ở mọi mức.
12. **Phân biệt đổi gốc với đổi cạnh:** các công thức trên cây tĩnh không tự hỗ trợ mọi cập nhật cấu trúc.
13. **Thử các ca biên và đối chiếu chậm:** gốc, cùng đỉnh, quan hệ tổ tiên, hai nhánh, lũy thừa hai và số bước lớn.
14. **Đọc lỗi theo tầng:** cha-độ sâu, bảng nhảy, tổ tiên, LCA, rồi các truy vấn suy ra.

Binary lifting thay việc đi lên từng cha bằng các bước lũy thừa hai. Khi bảng cha, số mức và quy ước gốc được thiết kế nhất quán, cùng một tiền xử lý hỗ trợ tìm tổ tiên, LCA và nhiều truy vấn đường đi trong thời gian logarit.
