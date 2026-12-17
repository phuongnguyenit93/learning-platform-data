# Phân tích đồ thị hàm và chu trình kèm cây đi vào

## 1. Một cạnh đi ra trên mỗi đỉnh tạo ra cấu trúc đặc biệt

Cho một tập \(n\) đỉnh và một hàm:

\[
f:\{0,\ldots,n-1\}\to\{0,\ldots,n-1\}.
\]

Từ mỗi đỉnh \(u\), vẽ đúng một cạnh có hướng:

\[
u\to f(u).
\]

Đồ thị thu được gọi là **đồ thị hàm**, thường được gọi bằng thuật ngữ functional graph. Mỗi đỉnh có bậc ra đúng bằng \(1\); bậc vào có thể bằng \(0\), \(1\) hoặc lớn hơn.

Một ví dụ quen thuộc trong lập trình thi đấu:

- Mỗi thành phố có đúng một chuyến dịch chuyển tự động đi ra.
- Mỗi trạng thái có đúng một trạng thái kế tiếp.
- Mỗi người trỏ tới đúng một người khác.
- Lặp một phép biến đổi \(x\leftarrow f(x)\).
- Một dãy được sinh bằng một công thức có số trạng thái hữu hạn.

Đầu vào thường chỉ là mảng `to[u]`. Không cần một danh sách nhiều hàng xóm đi ra, vì đỉnh kế tiếp đã được xác định duy nhất.

Tính xác định này giúp trả lời các câu hỏi như:

- Đi \(k\) bước từ \(u\) thì tới đâu?
- Đỉnh nào nằm trên chu trình?
- Cần bao nhiêu bước để chạm chu trình?
- Chu trình cuối cùng có độ dài bao nhiêu?
- Có đi được từ \(u\) tới \(v\) không, và ít nhất bao nhiêu bước?
- Trước khi gặp lại một đỉnh, đã đi qua bao nhiêu đỉnh khác nhau?

Muốn giải hiệu quả, trước hết cần nhận ra rằng mỗi thành phần có cấu trúc **một chu trình có hướng, kèm các cây hướng vào chu trình**.

## 2. Theo một quỹ đạo thì chắc chắn gặp chu trình

### 2.1. Dãy trạng thái từ một điểm bắt đầu

Bắt đầu tại \(s\), ta có dãy:

\[
x_0=s,\qquad x_{i+1}=f(x_i).
\]

Do chỉ có \(n\) đỉnh, trong \(n+1\) phần tử đầu chắc chắn có hai phần tử bằng nhau.

Giả sử đỉnh lặp đầu tiên cho ta:

\[
x_\mu=x_{\mu+\lambda},
\qquad \lambda\ge1.
\]

Quỹ đạo gồm:

- Một đoạn đi vào chu trình dài \(\mu\) cạnh.
- Một chu trình dài \(\lambda\) cạnh.

Ký hiệu thường dùng:

\[
\mu=\text{số bước trước khi chạm chu trình},
\qquad
\lambda=\text{độ dài chu trình}.
\]

Các phần tử:

\[
x_0,x_1,\ldots,x_{\mu+\lambda-1}
\]

đều khác nhau. Phần tử \(x_{\mu+\lambda}\) là lần đầu một đỉnh bị gặp lại, chính là \(x_\mu\).

### 2.2. Một khi đã vào chu trình thì không đi ra được

Với một đỉnh trên chu trình, cạnh đi ra duy nhất là cạnh dẫn tới đỉnh kế tiếp của chính chu trình đó.

Muốn có thêm một cạnh đi ra ngoài sẽ vi phạm điều kiện bậc ra bằng \(1\). Do đó:

- Từ một cây đi vào, có thể tới chu trình.
- Từ chu trình, không thể đi ngược ra các đỉnh của cây theo cạnh gốc.
- Khi đã ở chu trình, mọi bước tiếp theo đều ở trên chu trình đó.

Điều này quyết định hướng của các phép duyệt và nhiều điều kiện khả năng tới.

### 2.3. Vì sao một thành phần yếu chỉ có một chu trình?

Thành phần liên thông yếu là thành phần thu được khi tạm bỏ chiều cạnh.

Mỗi đỉnh có một chu trình cuối cùng xác định, vì đường đi tiếp không có lựa chọn. Với cạnh \(u\to v\), quỹ đạo từ \(u\) sau một bước trùng với quỹ đạo từ \(v\), nên hai đỉnh có cùng chu trình cuối cùng.

Vì vậy, hai đầu của mọi cạnh đều có cùng chu trình cuối cùng. Đi qua một chuỗi cạnh khi bỏ chiều không thể chuyển sang một chu trình cuối cùng khác.

Do đó, mỗi thành phần liên thông yếu có đúng một chu trình có hướng. Không thể có hai chu trình riêng cùng được nối trong một thành phần yếu của đồ thị hàm.

Kết luận này phụ thuộc vào việc **mọi đỉnh có đúng một cạnh đi ra**. Nó không đúng cho đồ thị có hướng tổng quát.

## 3. “Cây đi vào” cần được hiểu theo đúng chiều

### 3.1. Cạnh từ con hướng về cha

Bỏ các cạnh nối những đỉnh chu trình với nhau. Những đỉnh còn lại tạo các cây có gốc là từng đỉnh chu trình, với cạnh hướng:

~~~text
con -> cha -> ... -> gốc trên chu trình
~~~

Một gốc chu trình có thể không có đỉnh ngoài chu trình nào đi vào. Khi ấy, cây gắn với gốc chỉ gồm chính gốc.

Nếu vẽ cây theo thói quen từ trên xuống, dễ nhầm rằng có thể đi từ gốc ra mọi lá. Trong đồ thị gốc, chiều đi là từ lá về gốc, không phải ngược lại.

Ví dụ:

~~~text
4 -> 2 -> 0 -> 1
          ^    |
          |----|

5 -> 3 -> 1
~~~

Ở đây \(0\to1\to0\) là chu trình. Các nhánh \(4\to2\to0\) và \(5\to3\to1\) hướng vào nó.

Từ \(4\) đi được tới \(2,0,1\), nhưng không đi được tới \(3\) hay \(5\). Dù tất cả các đỉnh cùng một thành phần yếu, khả năng tới theo hướng vẫn khác nhau.

### 3.2. Các thông tin tiền xử lý hữu ích

Với mỗi đỉnh \(u\), ta muốn biết:

| Thông tin | Ý nghĩa |
|---|---|
| `cycleId[u]` | Mã chu trình cuối cùng, đồng thời là mã thành phần yếu |
| `depth[u]` | Số bước từ `u` tới đỉnh chu trình đầu tiên |
| `entry[u]` | Đỉnh chu trình đầu tiên quỹ đạo từ `u` chạm tới |
| `pos[u]` | Vị trí của `u` trong chu trình nếu `u` nằm trên chu trình |
| `cycles[c]` | Danh sách đỉnh của chu trình `c` theo đúng chiều `f` |
| `length[c]` | Độ dài chu trình `c` |

Quy ước:

- `depth[u] == 0` khi và chỉ khi `u` nằm trên chu trình.
- Với đỉnh chu trình, `entry[u] = u`.
- Với đỉnh ngoài chu trình, `pos[u] = -1` vì nó không có vị trí trên vòng.
- `cycleId` không phải mã của từng cây gắn vào một đỉnh chu trình; mọi cây đi vào cùng một chu trình dùng chung mã thành phần.

Có thể dùng `entry` để phân biệt các gốc cây trong cùng thành phần khi cần.

## 4. Ví dụ xuyên suốt

Có chín đỉnh từ \(0\) đến \(8\), mảng đỉnh kế tiếp:

~~~text
Đỉnh u: 0 1 2 3 4 5 6 7 8
to[u]:  1 2 0 1 3 2 7 6 7
~~~

Các cạnh chính:

~~~text
0 -> 1 -> 2 -> 0
     ^    ^
     |    |
     3    5
     ^
     |
     4

6 -> 7 -> 6
     ^
     |
     8
~~~

Hai chu trình:

\[
C_0=(0,1,2),\qquad C_1=(6,7).
\]

Với cách đánh số chu trình theo thứ tự đỉnh tăng dần:

| \(u\) | `cycleId[u]` | `depth[u]` | `entry[u]` | `pos[u]` |
|---:|---:|---:|---:|---:|
| \(0\) | \(0\) | \(0\) | \(0\) | \(0\) |
| \(1\) | \(0\) | \(0\) | \(1\) | \(1\) |
| \(2\) | \(0\) | \(0\) | \(2\) | \(2\) |
| \(3\) | \(0\) | \(1\) | \(1\) | \(-1\) |
| \(4\) | \(0\) | \(2\) | \(1\) | \(-1\) |
| \(5\) | \(0\) | \(1\) | \(2\) | \(-1\) |
| \(6\) | \(1\) | \(0\) | \(6\) | \(0\) |
| \(7\) | \(1\) | \(0\) | \(7\) | \(1\) |
| \(8\) | \(1\) | \(1\) | \(7\) | \(-1\) |

Từ \(4\):

~~~text
4, 3, 1, 2, 0, 1, 2, 0, ...
~~~

Do đó:

\[
\mu=2,\qquad \lambda=3.
\]

Đỉnh đầu tiên lặp là \(1\), gặp lại sau \(2+3=5\) bước. Trước thời điểm đó, có năm đỉnh khác nhau: \(4,3,1,2,0\).

Từ \(8\), dãy là:

~~~text
8, 7, 6, 7, 6, ...
~~~

nên \(\mu=1,\lambda=2\).

## 5. Tách chu trình bằng cách loại đỉnh có bậc vào bằng \(0\)

### 5.1. Tính bậc vào và đưa các lá vào hàng đợi

Vì mỗi đỉnh có một cạnh đi ra:

~~~cpp
vector<int> indegree(n, 0);
for (int u = 0; u < n; ++u) {
    ++indegree[to[u]];
}
~~~

Đưa mọi đỉnh có `indegree[u] == 0` vào hàng đợi. Khi lấy \(u\) ra:

1. Ghi \(u\) vào danh sách bị loại.
2. Xóa về mặt logic cạnh duy nhất \(u\to f(u)\).
3. Giảm bậc vào của \(f(u)\).
4. Nếu bậc vào đó về \(0\), đưa đỉnh kế tiếp vào hàng đợi.

~~~cpp
queue<int> q;
for (int u = 0; u < n; ++u) {
    if (indegree[u] == 0) {
        q.push(u);
    }
}

vector<int> removed;
removed.reserve(n);

while (!q.empty()) {
    int u = q.front();
    q.pop();
    removed.push_back(u);

    int v = to[u];
    --indegree[v];
    if (indegree[v] == 0) {
        q.push(v);
    }
}
~~~

Đây là một phép bóc dần phần cây bằng bậc vào, có hình thức gần với Kahn.

### 5.2. Vì sao đỉnh chu trình không bị loại?

Mỗi đỉnh trên một chu trình luôn có ít nhất một cạnh vào từ đỉnh đứng trước nó trên chính chu trình.

Không có đỉnh chu trình nào khởi đầu với bậc vào \(0\), và các cạnh vòng chưa bị xóa nên bậc vào của chúng không bao giờ giảm về \(0\).

Khuyên cũng giữ lại đỉnh của nó vì cạnh \(u\to u\) đóng góp một bậc vào.

### 5.3. Vì sao mọi đỉnh ngoài chu trình đều bị loại?

Sau khi tách các cạnh vòng, phần ngoài chu trình là các cây hữu hạn hướng vào gốc.

Trong mỗi phần cây còn lại luôn có lá không nhận cạnh vào từ đỉnh cây khác. Lá bị loại trước, rồi các đỉnh phía trên dần mất các cạnh vào từ con.

Quá trình đi từ ngoài vào trong, cuối cùng loại hết các đỉnh ngoài chu trình. Các đỉnh trên vòng giữ lại nhờ cạnh vào từ vòng.

Khi hàng đợi rỗng:

\[
\operatorname{indegree}[u]>0
\iff
u\text{ nằm trên chu trình}.
\]

Ở đây `indegree` đã bị sửa trong quá trình loại. Nó không còn là bậc vào ban đầu của đồ thị.

### 5.4. Đừng áp kết luận này cho đồ thị có hướng bất kỳ

Trong đồ thị tổng quát, Kahn có thể để lại cả các đỉnh nằm phía sau chu trình mà không nằm trên chu trình.

Nhưng trong đồ thị hàm, chu trình không có cạnh đi ra ngoài vì bậc ra mỗi đỉnh bằng \(1\). Vì vậy, các đỉnh còn lại sau phép bóc này chính xác là các đỉnh chu trình.

Cấu trúc đặc biệt là lý do phép tiền xử lý đơn giản này đủ.

## 6. Liệt kê từng chu trình theo đúng chiều

Sau khi loại xong phần cây, xét từng đỉnh còn lại chưa có mã chu trình. Đi theo `to` cho đến khi quay lại đỉnh bắt đầu:

~~~cpp
vector<int> cycleId(n, -1);
vector<int> depth(n, -1);
vector<int> entry(n, -1);
vector<int> pos(n, -1);
vector<vector<int>> cycles;

for (int start = 0; start < n; ++start) {
    if (indegree[start] == 0 || cycleId[start] != -1) {
        continue;
    }

    int id = static_cast<int>(cycles.size());
    cycles.push_back({});

    int u = start;
    do {
        cycleId[u] = id;
        depth[u] = 0;
        entry[u] = u;
        pos[u] = static_cast<int>(cycles[id].size());
        cycles[id].push_back(u);
        u = to[u];
    } while (u != start);
}
~~~

Mọi đỉnh trong vòng lặp này nằm trên chu trình, nên việc đi theo `to` không thoát ra phần cây hay sang chu trình khác. Bắt đầu từ một đỉnh của vòng thì sẽ quay lại chính nó.

Danh sách `cycles[id]` được sắp theo **chiều di chuyển**, không phải theo giá trị số của đỉnh.

Nếu một chu trình là:

~~~text
1 -> 5 -> 3 -> 1
~~~

thì có thể lưu \([1,5,3]\). Sắp danh sách thành \([1,3,5]\) để in đẹp sẽ phá công thức di chuyển theo vị trí.

Muốn vừa có thứ tự vòng vừa in thành viên tăng dần, dùng một bản sao phục vụ đầu ra; không sửa danh sách dùng cho truy vấn.

### 6.1. Vị trí bắt đầu trên vòng là tùy ý

Chu trình \([0,1,2]\), \([1,2,0]\) và \([2,0,1]\) biểu diễn cùng một vòng có hướng.

Mã chu trình cũng chỉ là nhãn. Hai cài đặt có thể đánh số vòng khác nhau nhưng vẫn cho cùng phân hoạch.

Các phép so sánh hoặc kiểm tra phải dựa vào cấu trúc:

- Hai đỉnh có cùng chu trình cuối cùng hay không.
- Độ dài chu trình.
- Cạnh `to` có nối vị trí kế tiếp trên vòng không.

Không so cứng toàn bộ mã và vị trí nếu thuật toán không hứa một quy tắc đánh số cụ thể.

## 7. Khôi phục phần cây bằng thứ tự loại đảo ngược

### 7.1. Tại sao thứ tự loại có sẵn thông tin cần thiết?

Nếu \(u\) bị loại và \(v=f(u)\) cũng nằm ngoài chu trình, cạnh \(u\to v\) phải bị xóa trước khi \(v\) có thể đạt bậc vào \(0\).

Vì vậy:

> Trong danh sách `removed`, mọi đỉnh ngoài chu trình đứng trước đỉnh kế tiếp của nó nếu đỉnh kế tiếp cũng bị loại.

Đảo thứ tự danh sách, ta luôn xử lý \(f(u)\) trước \(u\). Các đỉnh chu trình đã được gán dữ liệu từ bước trước nên cũng sẵn sàng.

### 7.2. Công thức truyền ngược

Với \(v=f(u)\), đỉnh \(u\) đi một bước để tới \(v\). Do đó:

\[
\operatorname{cycleId}[u]=\operatorname{cycleId}[v],
\]

\[
\operatorname{entry}[u]=\operatorname{entry}[v],
\]

\[
\operatorname{depth}[u]=\operatorname{depth}[v]+1.
\]

Cài đặt:

~~~cpp
for (int i = static_cast<int>(removed.size()) - 1; i >= 0; --i) {
    int u = removed[i];
    int v = to[u];

    cycleId[u] = cycleId[v];
    entry[u] = entry[v];
    depth[u] = depth[v] + 1;
}
~~~

`pos[u]` của các đỉnh này giữ \(-1\), vì chúng không nằm trên vòng.

Phép xử lý này không cần danh sách cạnh đảo. Chỉ cần:

- Mảng `to`.
- Danh sách `removed`.
- Dữ liệu đã khởi tạo trên chu trình.

Tổng các bước bóc, liệt kê vòng và truyền ngược đều là \(O(n)\), vì đồ thị hàm có đúng \(n\) cạnh đi ra.

### 7.3. Ví dụ thứ tự xử lý

Trong ví dụ chín đỉnh, một thứ tự loại theo hàng đợi có thể là:

~~~text
removed = [4, 5, 8, 3]
~~~

Đảo lại:

~~~text
3, 8, 5, 4
~~~

Ta gán:

- \(3\) từ dữ liệu của \(1\).
- \(8\) từ dữ liệu của \(7\).
- \(5\) từ dữ liệu của \(2\).
- \(4\) từ dữ liệu của \(3\), lúc này đã biết.

Nếu duyệt `removed` theo chiều thuận để gán `depth[u] = depth[to[u]] + 1`, khi tới \(4\), dữ liệu của \(3\) có thể chưa được gán. Đó là lỗi hướng xử lý.

## 8. Nhảy nhị phân cho các đoạn trên cây

### 8.1. Định nghĩa bảng

Đặt:

\[
\operatorname{up}[j][u]=f^{2^j}(u),
\]

trong đó \(f^k(u)\) là đỉnh sau \(k\) lần áp dụng hàm.

Cơ sở:

\[
\operatorname{up}[0][u]=f(u).
\]

Chuyển:

\[
\operatorname{up}[j][u]
=
\operatorname{up}[j-1]
\left[
\operatorname{up}[j-1][u]
\right].
\]

Hai lần nhảy \(2^{j-1}\) bước tạo một lần nhảy \(2^j\) bước.

Một số bước \(k\) được phân tích theo bit. Với mỗi bit \(j\) bật, thay đỉnh hiện tại bằng `up[j][u]`.

### 8.2. Hai cách chọn số cột

**Cách A: nhảy trực tiếp mọi giá trị \(k\).**

Nếu \(0\le k\le10^{18}\), cần các bit từ \(0\) tới \(59\), vì:

\[
2^{59}\le10^{18}<2^{60}.
\]

Một bảng \(60\) mức xử lý trực tiếp mọi truy vấn đó, với chi phí:

\[
O(n\log K_{\max})\text{ tiền xử lý và bộ nhớ},
\]

\[
O(\log K_{\max})\text{ cho mỗi truy vấn}.
\]

Cách này đơn giản nếu chỉ cần truy vấn đỉnh kế tiếp.

**Cách B: tách cây và chu trình.**

Nếu đã biết `depth`, `entry` và thứ tự vòng:

- Trước chu trình chỉ cần nhảy ít hơn \(n\) bước.
- Trên chu trình dùng phép modulo, không cần nhảy theo mọi bit của \(k\).

Khi ấy, bảng chỉ cần \(O(\log n)\) mức, dù truy vấn có \(k=10^{18}\) hoặc lớn hơn trong miền kiểu số.

Chương trình trong bài dùng cách B để khai thác đầy đủ cấu trúc đã tiền xử lý.

### 8.3. Số mức trong chương trình

Chọn `LOG` sao cho:

\[
2^{\mathrm{LOG}}>n.
\]

~~~cpp
int LOG = 1;
while ((1LL << LOG) <= n) {
    ++LOG;
}
~~~

Lưu các mức \(0,\ldots,\mathrm{LOG}-1\). Chúng đủ biểu diễn mọi số bước từ \(0\) đến \(n-1\).

Với \(n=200\,000\):

- \(2^{17}=131\,072\).
- \(2^{18}=262\,144\).
- `LOG = 18`, lưu mức từ \(0\) tới \(17\).

Với \(n=1\), `LOG = 1` vẫn có một mức cơ sở hợp lệ.

Biểu thức dùng `1LL` trước khi dịch. Giới hạn \(n\le200\,000\) bảo đảm vòng lặp không tiến đến số bit gây vấn đề cho kiểu số.

## 9. Trả lời “đi \(k\) bước từ \(u\)”

Gọi:

\[
d=\operatorname{depth}[u],\quad
r=\operatorname{entry}[u],\quad
L=|\operatorname{cycles}[\operatorname{cycleId}[u]]|.
\]

Có hai trường hợp.

### 9.1. \(k<d\): chưa chạm vòng

Đỉnh cần tìm vẫn nằm trong phần cây hướng vào. Dùng bảng nhảy để tính:

\[
f^k(u)
\]

trong \(O(\log n)\).

Lúc này \(k<d\le n-1\), nên có thể chuyển \(k\) sang `int` theo ràng buộc ví dụ. Không thu hẹp một số \(k\) rất lớn trước khi phân loại trường hợp.

### 9.2. \(k\ge d\): dùng độ dời trên vòng

Đi \(d\) bước tới \(r\). Còn:

\[
k-d
\]

bước trên chu trình. Mỗi \(L\) bước quay về cùng một đỉnh, nên độ dời cần thiết là:

\[
\Delta=(k-d)\bmod L.
\]

Vị trí kết quả:

\[
p=
\bigl(\operatorname{pos}[r]+\Delta\bigr)\bmod L.
\]

Đỉnh trả về là:

\[
\operatorname{cycles}[\operatorname{cycleId}[u]][p].
\]

Trường hợp này là \(O(1)\) sau tiền xử lý.

Với \(k=d\), \(\Delta=0\), kết quả là đúng `entry[u]`. Với \(k=0\) và \(u\) nằm trên vòng, công thức cũng trả lại chính \(u\).

### 9.3. Ví dụ số bước rất lớn

Trong ví dụ chín đỉnh, \(u=4\):

\[
d=2,\qquad r=1,\qquad L=3.
\]

Với \(k=10^{18}\):

\[
(k-2)\bmod3=2.
\]

Chu trình lưu \([0,1,2]\), `pos[1] = 1`, nên vị trí:

\[
(1+2)\bmod3=0.
\]

Kết quả là đỉnh \(0\), không cần mô phỏng \(10^{18}\) lần.

Các biến lưu \(k\) và phép trừ phải đủ rộng, chẳng hạn `long long` với \(0\le k\le10^{18}\). Độ dài vòng và vị trí vẫn có thể dùng `int` theo giới hạn \(n\).

## 10. Trả lời khoảng cách có hướng từ \(u\) đến \(v\)

Ở đây khoảng cách là số cạnh nhỏ nhất khi liên tục đi theo \(f\). Từ mỗi đỉnh chỉ có một quỹ đạo, nên không phải chọn giữa nhiều nhánh đi ra.

Nếu không tới được, dùng kết quả \(-1\).

### 10.1. Khác chu trình cuối cùng: không tới được

Nếu:

\[
\operatorname{cycleId}[u]\ne\operatorname{cycleId}[v],
\]

hai đỉnh ở hai thành phần yếu khác nhau. Không thể đi từ \(u\) tới \(v\).

Cùng mã thành phần là điều kiện cần, nhưng chưa đủ. Hai nhánh cây khác nhau cùng đi vào một chu trình vẫn có thể không đi tới nhau được.

### 10.2. Đích \(v\) nằm trên chu trình

Nếu `depth[v] == 0` và cùng `cycleId`, từ \(u\) chắc chắn tới được \(v\):

1. Đi `depth[u]` bước tới `entry[u]`.
2. Đi theo chiều vòng tới \(v\).

Độ dời ngắn nhất trên vòng:

\[
\Delta=
\bigl(
\operatorname{pos}[v]
-\operatorname{pos}[\operatorname{entry}[u]]
+L
\bigr)\bmod L.
\]

Khoảng cách:

\[
\operatorname{depth}[u]+\Delta.
\]

Không dùng trị tuyệt đối của hiệu vị trí. Vòng có hướng chỉ cho đi theo một chiều; từ vị trí \(2\) tới vị trí \(0\) trên vòng ba đỉnh chỉ cần một bước, không phải hai.

### 10.3. Đích \(v\) nằm ngoài chu trình

Nếu `depth[v] > 0`, muốn tới \(v\) thì phải gặp nó trước khi vào vòng.

Mỗi bước ngoài vòng làm độ sâu giảm đúng một. Vì vậy:

- Nếu `depth[u] < depth[v]`: không thể đi ngược ra chỗ sâu hơn.
- Nếu không, số bước duy nhất có thể là:
  \[
  d=\operatorname{depth}[u]-\operatorname{depth}[v].
  \]
- Tính \(f^d(u)\). Nếu bằng \(v\), khoảng cách là \(d\); nếu khác, không tới được.

Việc kiểm tra đỉnh sau khi nhảy là cần thiết. Hai đỉnh có thể cùng độ sâu và cùng điểm vào vòng nhưng ở hai nhánh khác nhau.

Ví dụ hai đỉnh \(a,b\) đều trỏ tới \(r\). Chúng có cùng `depth = 1`, cùng `entry = r`, nhưng \(a\) không đi tới \(b\) theo cạnh gốc.

### 10.4. Một số kết quả trong ví dụ

| Truy vấn | Kết quả | Lý do |
|---|---:|---|
| \(4\to3\) | \(1\) | Một bước trong cây |
| \(4\to2\) | \(3\) | \(4\to3\to1\to2\) |
| \(4\to5\) | \(-1\) | Không đi từ nhánh này sang nhánh khác |
| \(0\to4\) | \(-1\) | Từ vòng không đi ra cây |
| \(8\to6\) | \(2\) | \(8\to7\to6\) |
| \(4\to8\) | \(-1\) | Khác thành phần |
| \(4\to4\) | \(0\) | Hành trình rỗng |

Trong đồ thị hàm, nếu một đỉnh tới được một đỉnh khác, lần gặp đầu tiên cho khoảng cách nhỏ nhất. Đi thêm các vòng chỉ làm số cạnh lớn hơn.

## 11. Chương trình C++17 xử lý hai loại truy vấn

### 11.1. Đầu vào và giới hạn

~~~text
n q
to[0] to[1] ... to[n-1]
q dòng truy vấn
~~~

Hai loại truy vấn:

- `K u k`: in đỉnh sau \(k\) bước từ \(u\).
- `D u v`: in số bước ít nhất từ \(u\) tới \(v\), hoặc \(-1\) nếu không tới được.

Ràng buộc minh họa:

- \(1\le n\le200\,000\).
- \(0\le q\le200\,000\).
- \(0\le to[u]<n\).
- Mọi đỉnh truy vấn hợp lệ.
- \(0\le k\le10^{18}\).
- Đầu vào đã đánh số từ \(0\).
- Mỗi đỉnh có đúng một đỉnh kế tiếp; khuyên được phép.

### 11.2. Mã nguồn

~~~cpp
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

class FunctionalGraph {
private:
    int n;
    int LOG;

    vector<int> to;
    vector<int> cycleId;
    vector<int> depth;
    vector<int> entry;
    vector<int> position;
    vector<vector<int>> cycles;
    vector<vector<int>> up;

    void build() {
        vector<int> indegree(n, 0);
        for (int u = 0; u < n; ++u) {
            ++indegree[to[u]];
        }

        queue<int> q;
        for (int u = 0; u < n; ++u) {
            if (indegree[u] == 0) {
                q.push(u);
            }
        }

        vector<int> removed;
        removed.reserve(n);

        while (!q.empty()) {
            int u = q.front();
            q.pop();
            removed.push_back(u);

            int v = to[u];
            --indegree[v];
            if (indegree[v] == 0) {
                q.push(v);
            }
        }

        cycleId.assign(n, -1);
        depth.assign(n, -1);
        entry.assign(n, -1);
        position.assign(n, -1);
        cycles.clear();

        // Các đỉnh chưa bị loại nằm chính xác trên các chu trình.
        for (int start = 0; start < n; ++start) {
            if (indegree[start] == 0 || cycleId[start] != -1) {
                continue;
            }

            int id = static_cast<int>(cycles.size());
            cycles.push_back({});

            int u = start;
            do {
                cycleId[u] = id;
                depth[u] = 0;
                entry[u] = u;
                position[u] = static_cast<int>(cycles[id].size());
                cycles[id].push_back(u);
                u = to[u];
            } while (u != start);
        }

        // to[u] đã có dữ liệu trước u khi duyệt đảo thứ tự loại.
        for (int i = static_cast<int>(removed.size()) - 1; i >= 0; --i) {
            int u = removed[i];
            int v = to[u];
            cycleId[u] = cycleId[v];
            depth[u] = depth[v] + 1;
            entry[u] = entry[v];
        }

        // Chỉ cần nhảy các đoạn có độ dài nhỏ hơn n.
        LOG = 1;
        while ((1LL << LOG) <= n) {
            ++LOG;
        }

        up.assign(LOG, vector<int>(n));
        up[0] = to;

        for (int j = 1; j < LOG; ++j) {
            for (int u = 0; u < n; ++u) {
                up[j][u] = up[j - 1][up[j - 1][u]];
            }
        }
    }

    // Điều kiện gọi: 0 <= steps <= n - 1.
    int jump_small(int u, int steps) const {
        for (int j = 0; j < LOG; ++j) {
            if ((steps >> j) & 1) {
                u = up[j][u];
            }
        }
        return u;
    }

public:
    explicit FunctionalGraph(const vector<int>& next)
        : n(static_cast<int>(next.size())), to(next) {
        build();
    }

    int kth_successor(int u, long long k) const {
        if (k < depth[u]) {
            return jump_small(u, static_cast<int>(k));
        }

        int id = cycleId[u];
        int length = static_cast<int>(cycles[id].size());
        int offset = static_cast<int>((k - depth[u]) % length);
        int index = (position[entry[u]] + offset) % length;

        return cycles[id][index];
    }

    long long directed_distance(int u, int v) const {
        if (cycleId[u] != cycleId[v]) {
            return -1;
        }

        if (depth[v] == 0) {
            int length = static_cast<int>(cycles[cycleId[u]].size());
            int offset = (position[v] - position[entry[u]] + length)
                         % length;
            return static_cast<long long>(depth[u]) + offset;
        }

        if (depth[u] < depth[v]) {
            return -1;
        }

        int steps = depth[u] - depth[v];
        if (jump_small(u, steps) == v) {
            return steps;
        }
        return -1;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<int> to(n);
    for (int u = 0; u < n; ++u) {
        cin >> to[u];
    }

    FunctionalGraph graph(to);

    while (q--) {
        char type;
        cin >> type;

        if (type == 'K') {
            int u;
            long long k;
            cin >> u >> k;
            cout << graph.kth_successor(u, k) << '\n';
        } else {
            // Theo quy ước đầu vào, loại còn lại là D.
            int u, v;
            cin >> u >> v;
            cout << graph.directed_distance(u, v) << '\n';
        }
    }

    return 0;
}
~~~

Lớp giữ một bản mảng `to` của riêng nó. Nếu muốn giảm một bản sao đầu vào khi bộ nhớ chặt, có thể thiết kế hàm nhận chuyển quyền sở hữu vector; khi đó cần giữ rõ thời gian sống và quyền dùng dữ liệu. Bản sao trong ví dụ này có chi phí \(O(n)\), đã nằm trong tổng bộ nhớ tiền xử lý.

Chương trình không dùng DFS đệ quy, nên một nhánh đi vào chu trình dài gần \(n\) không tạo chuỗi lời gọi sâu.

### 11.3. Đầu vào mẫu

~~~text
9 8
1 2 0 1 3 2 7 6 7
K 4 0
K 4 5
K 4 1000000000000000000
D 4 2
D 4 5
D 8 6
D 0 4
D 4 8
~~~

Đầu ra:

~~~text
4
1
0
3
-1
2
-1
-1
~~~

Ba dòng đầu kiểm tra số bước \(0\), số bước qua chu trình và số bước rất lớn. Các dòng sau kiểm tra đích trên vòng, đích ở nhánh khác, chiều đi từ vòng ra cây và hai thành phần khác nhau.

### 11.4. Nếu đề dùng chỉ số từ \(1\)

Khi đọc mảng đỉnh kế tiếp, trừ \(1\). Khi đọc đỉnh trong truy vấn, cũng trừ \(1\).

- Kết quả loại `K` là mã đỉnh nên cộng \(1\) khi in.
- Kết quả loại `D` là số bước, không cộng \(1\).
- Giá trị \(-1\) không tới được phải giữ nguyên.

Phân biệt mã đỉnh và số cạnh giúp tránh lỗi lệch đơn vị ở bước chuyển đổi đầu ra.

## 12. Một số đại lượng suy ra ngay từ phân rã

### 12.1. Thời điểm đầu tiên chạm chu trình

Từ \(u\), số bước đầu tiên để tới một đỉnh trên vòng là:

\[
\operatorname{depth}[u].
\]

Đỉnh chạm tới là `entry[u]`. Với đỉnh đã trên vòng, số bước là \(0\), không phải một vòng đầy đủ.

### 12.2. Số đỉnh khác nhau gặp trước khi lặp

Đặt \(L\) là độ dài vòng cuối cùng. Các đỉnh được thăm gồm:

- `depth[u]` đỉnh ngoài vòng trên đường đi.
- \(L\) đỉnh trên vòng.

Do đó:

\[
\operatorname{distinctCount}[u]
=
\operatorname{depth}[u]+L.
\]

Đây cũng là số bước tới thời điểm xuất hiện một đỉnh đã từng gặp, khi đếm đỉnh bắt đầu ở thời điểm \(0\).

Nếu \(u\) là khuyên:

- Độ sâu \(0\).
- Vòng dài \(1\).
- Có một đỉnh khác nhau.
- Sau một bước đã gặp lại chính \(u\).

Cần đọc cách đếm của đề: “số bước trước lần lặp” và “số đỉnh khác nhau” có thể dùng cùng công thức trong quy ước này, nhưng “số lần ghi nhận kể cả lần lặp cuối” sẽ lớn hơn một.

### 12.3. Số đỉnh thuộc chu trình và số thành phần

Sau bước bóc:

- Số đỉnh chu trình là số đỉnh có bậc vào còn dương.
- Số chu trình là `cycles.size()`.
- Số thành phần liên thông yếu cũng bằng số chu trình.

Nếu chỉ cần các đại lượng này, không cần xây bảng nhảy nhị phân.

### 12.4. Liên hệ với SCC

Trong đồ thị hàm:

- Mỗi chu trình có hướng là một SCC.
- Mỗi đỉnh ngoài chu trình là một SCC đơn.

Một đỉnh ngoài vòng không thể quay về chính nó sau một số bước dương; nếu quay về được, nó đã nằm trên chu trình. Hai đỉnh ngoài vòng cũng không thể đi tới nhau theo cả hai chiều.

Vì vậy:

\[
\#\mathrm{SCC}
=
\#\{\text{đỉnh ngoài chu trình}\}
+
\#\{\text{chu trình}\}.
\]

Có thể dùng Tarjan hoặc Kosaraju trên đồ thị này, nhưng phân rã theo bậc vào tận dụng cấu trúc bậc ra \(1\) để lấy thêm độ sâu, điểm vào và thứ tự chu trình một cách trực tiếp.

### 12.5. Tổng số đỉnh khác nhau cho mọi điểm bắt đầu

Nếu đề hỏi tổng:

\[
\sum_{u=0}^{n-1}
\left(
\operatorname{depth}[u]
+
|\operatorname{cycles}[\operatorname{cycleId}[u]]|
\right),
\]

mỗi hạng không quá \(n\), nhưng tổng có thể cỡ \(n^2\).

Với \(n=200\,000\), cận thô là:

\[
n^2=40\,000\,000\,000,
\]

vượt số nguyên có dấu 32 bit. Dùng `long long` cho biến tổng, dù từng `depth` và độ dài vòng vẫn vừa `int`.

## 13. Tính kích thước các cây đi vào mà không cần DFS

### 13.1. Truyền từ lá vào gốc theo thứ tự loại thuận

Khởi tạo:

\[
\operatorname{size}[u]=1.
\]

Với mỗi đỉnh bị loại \(u\), theo **thứ tự thuận** của `removed`:

\[
\operatorname{size}[f(u)]
\mathrel{+}=
\operatorname{size}[u].
\]

~~~cpp
vector<long long> size(n, 1);
for (int u : removed) {
    size[to[u]] += size[u];
}
~~~

Khi \(u\) bị loại, mọi đỉnh con ngoài vòng có cạnh đi vào \(u\) đã bị loại trước nó. Vì vậy, `size[u]` đã nhận đủ đóng góp của cây con.

Sau quá trình:

- Với đỉnh ngoài vòng, `size[u]` là số đỉnh trong cây con hướng vào \(u\), tính cả \(u\).
- Với đỉnh trên vòng, `size[u]` là số đỉnh có điểm vào đầu tiên trên vòng là \(u\), tính cả chính \(u\).

Không tiếp tục cộng quanh chu trình. Làm vậy sẽ truyền lặp các số qua vòng và mất ý nghĩa cây gắn tại từng đỉnh.

### 13.2. Hai chiều xử lý có hai mục tiêu khác nhau

| Thứ tự của `removed` | Dữ liệu đã sẵn sàng | Công việc phù hợp |
|---|---|---|
| Thuận, từ lá vào vòng | Các cây con đã gom xong | Cộng kích thước hoặc tổng trọng số lên `to[u]` |
| Đảo, từ gần vòng ra lá | Đỉnh kế tiếp đã có thông tin | Gán độ sâu, chu trình cuối cùng và điểm vào |

Không chọn hướng theo thói quen “xử lý topo ngược” mà chưa nêu dữ liệu nào phụ thuộc dữ liệu nào.

### 13.3. Ví dụ kích thước cây gắn vào vòng

Với ví dụ chín đỉnh:

- Gốc chu trình \(0\) nhận riêng chính nó: kích thước \(1\).
- Gốc \(1\) nhận \(1,3,4\): kích thước \(3\).
- Gốc \(2\) nhận \(2,5\): kích thước \(2\).
- Gốc \(6\) nhận riêng \(6\): kích thước \(1\).
- Gốc \(7\) nhận \(7,8\): kích thước \(2\).

Tổng kích thước trên vòng thứ nhất là \(1+3+2=6\), bằng số đỉnh của thành phần đó. Vòng thứ hai có \(1+2=3\) đỉnh trong thành phần.

Trong một thành phần, mọi điểm bắt đầu cuối cùng đi qua mọi đỉnh trên chu trình. Nhưng `size[r]` ở đây chỉ đếm các đỉnh **vào vòng lần đầu tại \(r\)**, không phải tất cả đỉnh có thể tới \(r\) sau khi đi thêm quanh vòng.

Phân biệt này quan trọng nếu đề hỏi số điểm bắt đầu có thể tới một đỉnh chu trình: khi đó câu trả lời là kích thước toàn thành phần, không chỉ kích thước cây gắn tại đỉnh ấy.

## 14. Khi chỉ cần một quỹ đạo: thuật toán Floyd

### 14.1. Không phải bài nào cũng cần phân rã toàn đồ thị

Nếu chỉ có một điểm bắt đầu và mục tiêu là tìm độ dài đoạn trước chu trình \(\mu\), độ dài vòng \(\lambda\), thuật toán hai con trỏ của Floyd là một lựa chọn.

Một con trỏ đi một bước mỗi lần, con trỏ kia đi hai bước. Sau khi cả hai vào cùng chu trình, chênh lệch vị trí theo modulo độ dài vòng thay đổi một đơn vị mỗi lượt, nên chúng sẽ gặp nhau.

Floyd dùng \(O(1)\) bộ nhớ phụ nếu phép tính \(f(x)\) có thể thực hiện trực tiếp, và thời gian:

\[
O(\mu+\lambda).
\]

Nếu đầu vào đã lưu toàn bộ mảng `to`, bản thân đầu vào vẫn chiếm \(O(n)\). “Bộ nhớ phụ \(O(1)\)” không có nghĩa mọi dữ liệu của bài đều biến mất.

### 14.2. Ba pha tìm \(\mu,\lambda\)

**Pha 1: tìm điểm gặp.**

~~~text
slow = f(start)
fast = f(f(start))
Trong khi slow != fast:
    slow = f(slow)
    fast = f(f(fast))
~~~

**Pha 2: tìm điểm vào và \(\mu\).**

Đưa `slow` về nguồn, giữ `fast` ở điểm gặp. Cho cả hai đi một bước mỗi lần. Điểm gặp tiếp theo là điểm vào chu trình; số bước vừa đi là \(\mu\).

Tại lần gặp đầu, nếu con trỏ chậm đã đi \(t\) bước thì con trỏ nhanh đi \(2t\) bước. Hai con trỏ cùng vị trí trên vòng nên \(t\) chia hết cho \(\lambda\). Từ đó, đi thêm \(\mu\) bước từ vị trí gặp tương đương quay về điểm vào vòng, trong khi con trỏ đặt lại ở nguồn cũng vừa tới điểm vào.

**Pha 3: đo \(\lambda\).**

Giữ một con trỏ ở điểm vào, cho con trỏ còn lại đi quanh cho đến khi quay về; số bước là \(\lambda\).

### 14.3. Hàm C++17

Giả sử mảng `to` không rỗng, mọi chỉ số hợp lệ, và `start` nằm trong đồ thị:

~~~cpp
#include <utility>
#include <vector>
using namespace std;

pair<int, int> orbit_shape(const vector<int>& to, int start) {
    int slow = to[start];
    int fast = to[to[start]];

    while (slow != fast) {
        slow = to[slow];
        fast = to[to[fast]];
    }

    int mu = 0;
    slow = start;
    while (slow != fast) {
        slow = to[slow];
        fast = to[fast];
        ++mu;
    }

    int lambda = 1;
    fast = to[slow];
    while (slow != fast) {
        fast = to[fast];
        ++lambda;
    }

    return {mu, lambda};
}
~~~

Với điểm bắt đầu \(4\) trong ví dụ xuyên suốt, hàm trả \((2,3)\). Với một khuyên tại nguồn, trả \((0,1)\).

Không chạy Floyd độc lập từ mọi đỉnh rồi coi tổng chi phí là tuyến tính. Trên một nhánh dài đi vào khuyên, nhiều lần chạy sẽ đi lại cùng các đoạn, có thể dẫn tới \(O(n^2)\).

### 14.4. Chọn phương án theo số truy vấn

| Mục tiêu | Phương án thường phù hợp |
|---|---|
| Mô phỏng một số bước nhỏ | Lặp trực tiếp theo `to` |
| Tìm \(\mu,\lambda\) từ một nguồn, ít bộ nhớ phụ | Floyd |
| Nhiều truy vấn đỉnh sau \(k\) bước, chưa cần cấu trúc cây-vòng | Nhảy nhị phân trực tiếp theo bit của \(k\) |
| Cần thông tin vòng và cây cho mọi đỉnh | Bóc bậc vào, liệt kê vòng, truyền ngược |
| Nhiều truy vấn hỗn hợp khả năng tới và số bước lớn | Phân rã kết hợp bảng nhảy \(O(\log n)\) mức |

Không cần xây mọi mảng và mọi cấu trúc chỉ vì chúng có thể hữu ích. Chọn phần tiền xử lý theo đầu ra thật sự của đề.

## 15. Độ phức tạp và bộ nhớ

### 15.1. Phân rã cây-vòng là tuyến tính

Đồ thị hàm có đúng \(n\) cung, tính cả khuyên và các cặp cung ngược chiều.

- Đếm bậc vào: \(O(n)\).
- Mỗi đỉnh ngoài vòng vào và ra hàng đợi đúng một lần: \(O(n)\).
- Mỗi đỉnh vòng được liệt kê đúng một lần: \(O(n)\).
- Duyệt danh sách loại đảo ngược: \(O(n)\).

Chỉ để có `cycleId`, `entry`, `depth` và thứ tự vòng:

\[
T=O(n),\qquad M=O(n).
\]

Cách tính kích thước cây bằng thứ tự loại cũng thêm \(O(n)\).

### 15.2. Bảng nhảy và các truy vấn

Với `LOG = O(log n)`:

\[
T_{\text{tiền xử lý}}=O(n\log n),\qquad
M=O(n\log n).
\]

Truy vấn `K`:

- Trước vòng: \(O(\log n)\).
- Tới vòng hoặc đã trên vòng: \(O(1)\).

Truy vấn `D`:

- Kiểm tra khác thành phần: \(O(1)\).
- Đích nằm trên vòng: \(O(1)\).
- Đích nằm trong cây: \(O(\log n)\).

Với \(q\) truy vấn, cận tổng:

\[
O(n\log n+q\log n).
\]

Nếu chỉ cần độ sâu, độ dài vòng hoặc số đỉnh trước lần lặp, bỏ bảng nhảy để giữ tiền xử lý và bộ nhớ \(O(n)\).

### 15.3. So sánh hai kích thước bảng nhảy

Với \(n=200\,000\), giả sử mỗi `int` chiếm \(4\) byte:

- Bảng \(18\) mức: \(3\,600\,000\) ô, khoảng \(14{,}4\) MB dữ liệu thô.
- Bảng \(60\) mức: \(12\,000\,000\) ô, khoảng \(48\) MB dữ liệu thô.

Tách cây và chu trình giúp giảm số mức khi \(k\) rất lớn nhưng \(n\) nhỏ hơn nhiều.

Ngoài bảng còn có:

- Mảng `to` và bản lưu đầu vào nếu giữ cả hai.
- Mã vòng, độ sâu, điểm vào, vị trí vòng.
- Bậc vào và danh sách đỉnh bị loại trong lúc xây.
- Hàng đợi.
- Danh sách các vòng.
- Dung lượng dự trữ và overhead của vector.

`vector<vector<int>> cycles` có thể có tới \(n\) vector con nếu mọi đỉnh đều là một khuyên. Tổng số đỉnh vòng vẫn là \(n\), nhưng overhead mỗi vector không bằng \(0\).

Nếu giới hạn chặt, có thể lưu các vòng trong một vector phẳng với mảng bắt đầu và độ dài; cần điều chỉnh công thức truy cập nhưng không đổi ý tưởng thuật toán.

### 15.4. Kiểu số và phép tính modulo

Theo ràng buộc chương trình:

- Chỉ số, độ sâu, độ dài vòng: `int` đủ.
- \(k\) tới \(10^{18}\): dùng `long long`.
- Tổng nhiều đáp án: kiểm tra cận riêng, có thể cần `long long`.

Tránh:

~~~cpp
int steps = k; // Thu hẹp trước khi biết k nhỏ.
~~~

Chỉ thu hẹp sau khi đã biết `k < depth[u] <= n - 1`, hoặc sau phép modulo cho kết quả nhỏ hơn độ dài vòng.

Trong C++, phần dư của một số âm có thể âm. Để tính độ dời theo chiều vòng:

~~~cpp
(position[v] - position[entry[u]] + length) % length
~~~

Hai vị trí nằm từ \(0\) đến `length - 1`, nên cộng một lần `length` đủ làm tử số không âm.

Trong truy vấn `K`, biểu thức `k - depth[u]` chỉ được tính ở nhánh `k >= depth[u]`, nên không có vấn đề phần dư âm.

## 16. Các lỗi mô hình và cài đặt thường gặp

### 16.1. Tìm một chu trình rồi bỏ qua các thành phần khác

Một đồ thị hàm có thể có nhiều thành phần, mỗi thành phần một vòng riêng. Sau bước bóc, vòng ngoài phải xét mọi đỉnh còn lại chưa có mã.

Các đỉnh ở vòng khác không được mặc định gán chung mã \(0\).

### 16.2. Cho rằng bậc vào ban đầu dương thì nằm trên vòng

Một đỉnh ngoài vòng có thể nhận nhiều cạnh từ con nên có bậc vào ban đầu dương.

Chỉ **bậc vào còn lại sau toàn bộ quá trình bóc** mới phân biệt chính xác đỉnh vòng. Không dùng mảng bậc vào gốc để kết luận.

Ví dụ `4 -> 3 -> 1`: đỉnh \(3\) ban đầu có bậc vào \(1\), nhưng vẫn nằm ngoài vòng.

### 16.3. Truyền độ sâu theo thứ tự loại thuận

Dữ liệu của đỉnh kế tiếp có thể chưa biết. Duyệt đảo `removed` khi gán độ sâu, điểm vào và mã vòng.

Ngược lại, cộng kích thước cây con lên cha dùng chiều thuận. Hai bài phụ thuộc dữ liệu theo hai hướng khác nhau.

### 16.4. Dùng `pos[u]` với đỉnh ngoài vòng

`pos[u]` bằng \(-1\) cho các đỉnh ngoài chu trình. Khi tính bước trên vòng từ \(u\), phải dùng:

~~~cpp
position[entry[u]]
~~~

Không dùng trực tiếp `position[u]` nếu chưa chứng minh \(u\) nằm trên vòng.

### 16.5. Lấy `k % length` trước khi đi hết đoạn cây

Từ \(u\) ngoài vòng, phải đi hết `depth[u]` bước trước. Công thức đúng dùng:

\[
(k-\operatorname{depth}[u])\bmod L
\]

ở nhánh đã tới vòng.

Dùng \(k\bmod L\) từ ngay nguồn sẽ bỏ qua đoạn cây và có thể trả sai cả điểm vào lẫn pha di chuyển.

### 16.6. Nhảy \(k\) rất lớn với bảng chỉ có \(O(\log n)\) mức

Nếu bảng chỉ lưu các bước nhỏ hơn \(n\), không được chạy qua vài bit thấp của \(k\) rồi bỏ qua các bit cao.

Phải:

- Hoặc xây đủ mức theo \(K_{\max}\).
- Hoặc xử lý phần cây bằng bảng nhỏ và phần vòng bằng modulo.

Hai cách đều đúng, nhưng không ghép bảng của cách thứ hai với truy vấn trực tiếp của cách thứ nhất.

### 16.7. Cùng vòng cuối cùng thì coi như đi tới nhau được

Các đỉnh ngoài vòng trong hai nhánh có thể cùng `cycleId` và cùng `entry` nhưng không đi tới nhau.

Muốn tới một đích ngoài vòng, phải kiểm tra nó có thật sự nằm trên quỹ đạo đi lên của nguồn bằng nhảy đúng chênh lệch độ sâu, hoặc một phép kiểm tra tổ tiên tương đương trên cây đã xây.

### 16.8. Từ vòng đi ngược ra cây

Trong đồ thị gốc, mọi cạnh của đỉnh vòng đều ở trên vòng. Không thể từ vòng bước ra một đỉnh ngoài vòng.

Cạnh đảo có ích để lan thông tin từ vòng ra phần cây trong tiền xử lý. Nhưng nếu dùng cạnh đảo để trả lời khả năng tới của đồ thị gốc, chiều bài toán đã bị đổi.

### 16.9. Sắp xếp các đỉnh của chu trình theo chỉ số

Danh sách vòng cần theo chiều `to`. Thứ tự số học không thay thế thứ tự vòng.

Nếu phải chuẩn hóa cách in, có thể quay vòng danh sách để bắt đầu ở đỉnh nhỏ nhất mà vẫn giữ thứ tự tương đối; không sắp xếp tất cả thành viên.

### 16.10. Cộng kích thước liên tục quanh vòng

Chỉ truyền các đỉnh trong `removed`. Đỉnh vòng không phải một đỉnh cây có thể cộng lên cha một lần theo topo.

Muốn kích thước toàn thành phần, cộng các kích thước cây gắn tại mọi đỉnh của vòng. Không lặp phép `size[to[u]] += size[u]` trên các cạnh vòng.

### 16.11. Khởi tạo Floyd với hai con trỏ bằng nguồn rồi dừng ngay

Nếu đặt `slow = fast = start` rồi dùng điều kiện `while (slow != fast)` trước khi di chuyển, vòng tìm điểm gặp không chạy dù chưa tìm được chu trình.

Cách khởi tạo ở mục 14 cho hai con trỏ đi trước một và hai bước, hoặc dùng một vòng `do-while` có ý nghĩa tương đương.

### 16.12. Đầu vào có đỉnh không có cạnh đi ra

Đồ thị hàm trong bài yêu cầu mọi `to[u]` hợp lệ. Nếu đề cho phép dừng, chẳng hạn `to[u] = -1`, ta đang có một đồ thị hàm bộ phận, không phải đúng mô hình đã giả định.

Có thể thêm một trạng thái kết thúc giả có khuyên rồi cho các đỉnh dừng trỏ tới nó để hỗ trợ truy vấn bước tiếp theo. Nhưng:

- Khuyên ở trạng thái giả không phải chu trình thật của đề gốc.
- Kết quả “số chu trình”, “độ dài vòng” hoặc “đã chạm chu trình” phải diễn giải lại.
- Không truy cập `to[-1]` trong Floyd hay bảng nhảy.

Mở rộng mô hình phải giữ rõ ý nghĩa của trạng thái thêm, thay vì xem mọi dữ liệu có một mảng kế tiếp đều dùng nguyên cùng công thức.

## 17. Bộ kiểm thử có chủ đích

### 17.1. Một đỉnh có khuyên

~~~text
1 3
0
K 0 0
K 0 1000000000000000000
D 0 0
~~~

Đầu ra:

~~~text
0
0
0
~~~

Độ sâu bằng \(0\), vòng dài \(1\), số đỉnh khác nhau trước lặp bằng \(1\). Ca này kiểm tra bảng mức cơ sở, modulo \(1\) và truy vấn không bước.

### 17.2. Chuỗi dài đi vào khuyên

~~~text
to = [1,2,3,3]
~~~

Cấu trúc là \(0\to1\to2\to3\), với \(3\to3\).

Kết quả mong đợi:

~~~text
depth = [3,2,1,0]
entry = [3,3,3,3]
Độ dài vòng cuối cùng của mọi đỉnh = 1
~~~

Từ \(0\):

- \(0\) bước: \(0\).
- \(2\) bước: \(2\).
- \(3\) bước hoặc hơn: \(3\).

Khoảng cách \(3\to0\) là \(-1\); khoảng cách \(0\to3\) là \(3\).

### 17.3. Toàn bộ đỉnh nằm trên một vòng

~~~text
to = [1,2,3,0]
~~~

Mọi độ sâu bằng \(0\), mọi điểm vào là chính đỉnh đó. Từ \(3\) tới \(1\) cần hai bước:

~~~text
3 -> 0 -> 1
~~~

Ca này kiểm tra việc đi qua cuối danh sách vòng trở lại đầu và việc `removed` có thể rỗng.

### 17.4. Hai nhánh có cùng gốc

~~~text
to = [0,0,0,1]
~~~

Có khuyên tại \(0\), nhánh \(3\to1\to0\), nhánh \(2\to0\).

Đỉnh \(1\) và \(2\) có cùng độ sâu \(1\), cùng điểm vào \(0\), nhưng không đi tới nhau.

- \(3\to1\): \(1\) bước.
- \(3\to2\): không tới được.
- \(1\to2\): không tới được.
- \(2\to0\): \(1\) bước.

Ca này phát hiện lời giải chỉ so `entry` và `depth` mà không kiểm tra đỉnh sau khi nhảy.

### 17.5. Nhiều chu trình và nhiều cây

Dùng ví dụ chín đỉnh của bài. Kiểm tra:

- Từ thành phần vòng \((0,1,2)\) không tới được thành phần \((6,7)\).
- Các đỉnh chu trình có độ sâu \(0\).
- Đỉnh \(4\) có độ sâu \(2\), điểm vào \(1\).
- Đỉnh \(8\) có độ sâu \(1\), điểm vào \(7\).

Mã vòng có thể đổi giữa các cài đặt; quan hệ cùng thành phần và câu trả lời phải giữ nguyên.

### 17.6. Ngay trước, đúng lúc và ngay sau khi chạm vòng

Với một đỉnh độ sâu \(d>0\), thử:

\[
k=d-1,\quad k=d,\quad k=d+1.
\]

Ba ca lần lượt nằm:

- Ở đỉnh cây cuối trước vòng.
- Ở đúng điểm vào.
- Ở đỉnh tiếp theo trên vòng.

Đây là bộ kiểm tra trực tiếp cho điều kiện `k < depth[u]` và phép trừ độ sâu trước modulo.

### 17.7. Bội và phần dư của độ dài vòng

Với nguồn trên vòng dài \(L\), thử:

\[
k=0,\quad L,\quad L+1,\quad 2L.
\]

Kết quả tương ứng là nguồn, nguồn, đỉnh kế tiếp, nguồn.

Với nguồn ngoài vòng, thử các mốc \(d,d+L,d+L+1\) để kiểm tra đoạn cây không bị tính vào chu kỳ.

### 17.8. Đường rất sâu và giới hạn bộ nhớ

Tạo đường từ \(0\) tới \(n-1\), với đỉnh cuối có khuyên.

- Bước bóc loại \(n-1\) đỉnh.
- Độ sâu của \(0\) bằng \(n-1\).
- Có đúng một chu trình dài \(1\).
- Không cần DFS đệ quy.

Ca đối lập là mọi đỉnh đều tự trỏ về chính nó. Khi ấy có \(n\) chu trình ngắn và \(n\) vector vòng nếu dùng cấu trúc chương trình mẫu. Hai kiểu dữ liệu kiểm tra những phần bộ nhớ khác nhau.

## 18. Đối chiếu kết quả và đọc kết quả chấm

### 18.1. Các bất biến sau tiền xử lý

Với mọi đỉnh \(u\), đặt \(v=to[u]\):

1. `cycleId[u]` đã được gán và nằm trong miền số vòng.
2. `cycleId[u] == cycleId[v]`.
3. `depth[u] >= 0`.
4. `entry[u]` là một đỉnh có độ sâu \(0\), cùng mã vòng với \(u\).
5. Nếu `depth[u] > 0`:
   \[
   \operatorname{depth}[v]=\operatorname{depth}[u]-1,
   \quad
   \operatorname{entry}[u]=\operatorname{entry}[v].
   \]
6. Nếu `depth[u] == 0`:
   - `entry[u] == u`.
   - `depth[v] == 0`.
   - Vị trí của \(v\) bằng vị trí của \(u\) cộng \(1\), theo modulo độ dài vòng.
7. Mỗi đỉnh xuất hiện đúng một lần: hoặc trong `removed`, hoặc trong đúng một danh sách chu trình.
8. Tổng số đỉnh bị loại và số đỉnh vòng bằng \(n\).

Các điều kiện này giúp phát hiện dữ liệu chưa được gán hoặc nhầm chiều xử lý trước khi kiểm tra các truy vấn phức tạp.

### 18.2. Mô phỏng chậm cho đồ thị nhỏ

Để kiểm tra truy vấn khoảng cách:

1. Bắt đầu ở \(u\), bước \(0\).
2. Nếu đỉnh hiện tại bằng \(v\), ghi nhận số bước.
3. Nếu đỉnh đã từng thấy, dừng vì quỹ đạo sau đó chỉ lặp lại.
4. Nếu chưa, đánh dấu rồi đi theo `to` và tăng bước.

Quá trình xét tối đa \(n\) đỉnh khác nhau. Nó cho kết quả trực tiếp để đối chiếu với `directed_distance`.

Để kiểm tra truy vấn \(k\) nhỏ, mô phỏng đúng \(k\) bước. Với \(k\) lớn, có thể ghi một quỹ đạo từ nguồn, đánh dấu thời điểm đầu của từng đỉnh, rồi xác định đoạn đuôi và vòng riêng cho nguồn đó. Đây là một cách đối chiếu khác với phân rã toàn cục.

Không chạy mô phỏng \(10^{18}\) lần chỉ để kiểm tra một công thức.

### 18.3. Đối chiếu trên mọi hàm nhỏ

Với \(n\) rất nhỏ, có thể liệt kê mọi mảng `to` có phần tử trong \([0,n-1]\). Có:

\[
n^n
\]

hàm, nên cách này chỉ dùng cho kiểm tra nhỏ.

Với mỗi hàm, so:

- Số vòng và các đỉnh trên vòng.
- Độ sâu, điểm vào và độ dài vòng từ từng nguồn.
- Mọi truy vấn khoảng cách giữa hai đỉnh.
- Một tập số bước nhỏ và lớn.

Việc kiểm tra nhỏ là công cụ phát triển lời giải; không làm thay đổi độ phức tạp của thuật toán nộp.

### 18.4. Bảng khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Đỉnh cây bị coi là đỉnh vòng | Có dùng bậc vào ban đầu thay cho bậc còn lại sau bóc không? |
| Một số đỉnh có mã \(-1\) | Có liệt kê mọi vòng và truyền ngược hết `removed` không? |
| Độ sâu của lá sai | Có duyệt thứ tự loại thuận để gán từ cha chưa biết không? |
| \(k\) nhỏ đúng, \(k\) lớn sai | Số mức bảng có đủ không, hay thiếu modulo trên vòng? |
| Sai đúng lúc chạm vòng | Có dùng `k < depth[u]` và trừ độ sâu đúng không? |
| Khoảng cách vòng sai một chiều | Có lấy trị tuyệt đối hoặc tính phần dư âm không? |
| Hai nhánh bị coi là đi tới nhau | Có kiểm tra kết quả nhảy đúng chênh lệch độ sâu không? |
| Từ vòng đi được ra lá | Có dùng nhầm cạnh đảo cho truy vấn đồ thị gốc không? |
| Tổng kích thước tăng vô lý | Có tiếp tục truyền cộng qua các cạnh chu trình không? |
| Runtime Error khi có đỉnh dừng | Đầu vào có thật sự là hàm toàn phần, mọi `to[u]` hợp lệ không? |
| Memory Limit Exceeded | Có xây đủ \(60\) mức dù đã dùng modulo, hoặc giữ cấu trúc không cần không? |
| Time Limit Exceeded | Có mô phỏng từng bước lớn hoặc chạy lại toàn bộ quỹ đạo cho mỗi nguồn không? |

## 19. Bài tập tự luyện

### Bài 1 — Đọc cấu trúc từ mảng

Cho:

~~~text
to = [1,2,0,2,3,6,5,6]
~~~

1. Liệt kê các chu trình theo chiều đi.
2. Tính độ sâu và điểm vào của đỉnh \(4\).
3. Đỉnh \(7\) thuộc thành phần nào?
4. Có bao nhiêu SCC?

### Bài 2 — Truy vấn bước lớn

Dùng đồ thị của Bài 1.

1. Từ \(4\), đi \(0,1,2,3\) bước thì ở đâu?
2. Từ \(4\), đi \(10^{18}\) bước thì ở đâu?
3. Có thể lấy ngay \(k\bmod3\) rồi nhảy từ \(4\) không? Vì sao?

### Bài 3 — Khả năng tới

Cho:

~~~text
to = [0,0,0,1,1]
~~~

1. Khoảng cách \(3\to1\), \(3\to0\)?
2. Có đi từ \(3\) tới \(4\) không?
3. Có đi từ \(0\) tới \(1\) không?
4. Vì sao cùng điểm vào chu trình chưa đủ?

### Bài 4 — Hai hướng của thứ tự loại

Giả sử thứ tự loại là:

~~~text
[4,5,8,3]
~~~

trong ví dụ xuyên suốt.

1. Gán độ sâu theo thứ tự nào?
2. Gom kích thước cây theo thứ tự nào?
3. Giải thích dữ liệu phụ thuộc của mỗi phép xử lý.

### Bài 5 — Bộ nhớ bảng nhảy

Có \(n=200\,000\), \(k_{\max}=10^{18}\), `int` chiếm \(4\) byte.

1. Bảng nhảy trực tiếp cần bao nhiêu mức để xử lý \(k_{\max}\)?
2. Bảng chỉ phục vụ bước nhỏ hơn \(n\) cần bao nhiêu mức theo cách chọn `LOG` của bài?
3. Dữ liệu thô của hai bảng chiếm bao nhiêu byte?
4. Vì sao đó chưa phải tổng bộ nhớ?

### Bài 6 — Số đỉnh trước lần lặp

Một đỉnh có độ sâu \(7\), vòng cuối cùng dài \(4\).

1. Có bao nhiêu đỉnh khác nhau trước lần lặp đầu?
2. Sau bao nhiêu bước gặp lại một đỉnh đã thấy?
3. Đỉnh lặp đầu tiên là đỉnh nào theo ý nghĩa cấu trúc?
4. Nếu cộng đại lượng này cho \(200\,000\) nguồn, có nên mặc định dùng `int` cho tổng không?

### Bài 7 — Đỉnh không có cạnh đi ra

Một đề cho phép `to[u] = -1` để biểu diễn kết thúc.

1. Vì sao không thể truy cập trực tiếp như chương trình trong bài?
2. Thêm một trạng thái giả có khuyên giúp việc nhảy tiếp như thế nào?
3. Có nên đếm khuyên giả là chu trình thật của bài gốc không?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Các chu trình:

~~~text
0 -> 1 -> 2 -> 0
5 -> 6 -> 5
~~~

Đỉnh \(4\) đi \(4\to3\to2\), nên độ sâu \(2\), điểm vào \(2\). Đỉnh \(7\) đi vào vòng \(\{5,6\}\) tại \(6\).

Có ba đỉnh ngoài chu trình: \(3,4,7\). Hai vòng tạo hai SCC, mỗi đỉnh ngoài vòng tạo một SCC đơn, nên tổng \(3+2=5\) SCC.

### Bài 2

Từ \(4\):

~~~text
0 bước: 4
1 bước: 3
2 bước: 2
3 bước: 0
~~~

Với \(k=10^{18}\), trừ độ sâu \(2\), phần dư trên vòng là \(2\). Từ điểm vào \(2\), đi thêm hai bước được \(1\).

Không lấy modulo ngay trên toàn bộ số bước rồi nhảy từ \(4\), vì hai bước đầu thuộc đoạn cây và không có tính chu kỳ.

### Bài 3

- \(3\to1\): một bước.
- \(3\to0\): hai bước.
- \(3\to4\): không tới được.
- \(0\to1\): không tới được.

Các đỉnh \(3,4\) cùng đi về \(1\), nhưng không có cạnh đi từ nhánh \(3\) ra nhánh \(4\). Cùng điểm vào chỉ mô tả chung đích cuối, không mô tả toàn bộ đường tổ tiên.

### Bài 4

Gán độ sâu theo:

~~~text
[3,8,5,4]
~~~

vì mỗi đỉnh cần dữ liệu của `to[u]` đã biết.

Gom kích thước cây theo:

~~~text
[4,5,8,3]
~~~

vì mỗi đỉnh cần nhận xong đóng góp của các đỉnh con trước khi chuyển tổng lên `to[u]`.

### Bài 5

- Bảng trực tiếp: \(60\) mức, từ bit \(0\) đến \(59\).
- Bảng theo \(n\): \(18\) mức, từ \(0\) đến \(17\).
- Dữ liệu thô:
  \[
  60\cdot200\,000\cdot4=48\,000\,000\text{ byte},
  \]
  \[
  18\cdot200\,000\cdot4=14\,400\,000\text{ byte}.
  \]

Còn các mảng phân rã, danh sách vòng, hàng đợi, bản sao đầu vào, đối tượng vector và dung lượng cấp phát dư.

### Bài 6

Có \(7+4=11\) đỉnh khác nhau. Sau \(11\) bước, gặp lại điểm vào chu trình, là đỉnh đã xuất hiện lần đầu ở bước \(7\).

Tổng cho nhiều nguồn có thể vượt \(2^{31}-1\). Cần tính cận và thường dùng `long long` với giới hạn cỡ \(200\,000\).

### Bài 7

`-1` không phải chỉ số hợp lệ của vector. Bảng nhảy và Floyd đều giả sử có thể áp hàm tại mọi trạng thái, nên truy cập trực tiếp gây lỗi.

Một trạng thái kết thúc giả tự trỏ về nó giúp quá trình nhảy luôn có trạng thái kế tiếp. Nhưng nó là quy ước mô hình hóa việc kết thúc, không phải một chu trình thật vốn có trong đề. Các câu hỏi về vòng cần diễn giải lại để không tính nhầm.

## 21. Quy trình giải bài đồ thị hàm

1. **Kiểm tra bậc ra:** mỗi đỉnh có đúng một trạng thái kế tiếp hay có thể kết thúc?
2. **Xác định câu hỏi:** một quỹ đạo, mọi đỉnh, bước lớn, khả năng tới hay tổng trên cây?
3. **Chọn phần tiền xử lý cần thiết:** Floyd cho một quỹ đạo; bảng nhảy cho bước lớn; phân rã nếu cần thông tin cây-vòng.
4. **Bóc bậc vào \(0\):** lưu thứ tự đỉnh bị loại.
5. **Liệt kê các vòng còn lại:** giữ đúng thứ tự theo `to`.
6. **Truyền ngược thông tin cây:** mã vòng, điểm vào và độ sâu.
7. **Nếu cần gom cây con:** dùng thứ tự loại thuận, không truyền qua cạnh vòng.
8. **Chọn số mức nhảy:** theo \(k_{\max}\), hoặc theo \(n\) khi phần chu trình đã dùng modulo.
9. **Phân loại truy vấn trước khi tính:** đang ở cây hay trên vòng, đích ngoài vòng hay trên vòng.
10. **Giữ đủ độ rộng của \(k\) và tổng:** chỉ thu hẹp sau khi có cận.
11. **Thử các ca biên:** khuyên, chuỗi dài, vòng thuần, hai nhánh cùng gốc, nhiều thành phần và số bước \(0\).
12. **Đối chiếu nhỏ bằng mô phỏng:** kiểm tra tập đỉnh, thời điểm lặp và mọi khoảng cách hướng cần thiết.

Đồ thị hàm có nhiều cạnh đi vào nhưng chỉ một lựa chọn đi ra. Tách đoạn cây với phần chu kỳ giúp thay những mô phỏng rất dài bằng tiền xử lý tuyến tính, nhảy nhị phân và phép modulo, đồng thời giữ rõ hướng đi để trả lời đúng khả năng tới giữa các đỉnh.
