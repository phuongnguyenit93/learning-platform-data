# Sử dụng centroid decomposition để chia bài toán theo tâm tách

## 1. Chia cây sao cho mỗi phần còn nhiều nhất một nửa

Nhiều bài trên cây có truy vấn liên quan tới khoảng cách hoặc đường đi giữa các đỉnh:

- Đỉnh được đánh dấu gần nhất cách một đỉnh hỏi bao nhiêu cạnh?
- Có bao nhiêu cặp đỉnh cách nhau đúng \(K\) cạnh?
- Làm sao xử lý các đường đi mà không xét trực tiếp mọi cặp \(O(n^2)\)?

**Centroid decomposition — phân rã theo tâm tách — chọn một đỉnh để chia cây thành các phần cân bằng, rồi tiếp tục chia từng phần.**

Đỉnh được chọn gọi là **centroid**, hay tâm tách. Khi bỏ một centroid khỏi một thành phần có \(S\) đỉnh, mỗi phần còn lại có không quá \(S/2\) đỉnh.

Nhờ tính cân bằng:

- Một đỉnh chỉ xuất hiện trong \(O(\log n)\) thành phần trên đường phân rã.
- Một đường đi có thể được gắn với một centroid phù hợp.
- Nếu công việc ở mỗi mức là tuyến tính theo kích thước các thành phần, tổng thường là \(O(n\log n)\).

Tính cân bằng không tự giải mọi bài. Phần quan trọng tiếp theo là xác định:

1. Những đường đi nào được xử lý tại centroid hiện tại?
2. Dữ liệu nào cần được lưu hoặc gộp?
3. Những trường hợp nào được để lại cho các thành phần con?
4. Làm sao tránh đếm trùng hoặc dùng khoảng cách của sai cây?

Bài học dùng cây vô hướng liên thông, đỉnh từ \(0\) đến \(n-1\). Các ví dụ chính có cạnh không trọng số, khoảng cách là số cạnh.

## 2. Định nghĩa centroid và những khái niệm dễ nhầm

### 2.1. Centroid của một thành phần hiện tại

Cho một thành phần cây \(C\) có \(S\ge1\) đỉnh. Một đỉnh \(c\in C\) là centroid nếu khi bỏ \(c\) cùng các cạnh kề nó trong \(C\), mọi thành phần còn lại có số đỉnh không vượt:

\[
\left\lfloor\frac S2\right\rfloor.
\]

Điều kiện phải tính theo **thành phần đang xử lý**, không phải luôn theo toàn bộ \(n\) đỉnh ban đầu.

Với một đỉnh duy nhất, chính nó là centroid. Sau khi bỏ nó không còn thành phần nào.

### 2.2. Centroid không nhất thiết duy nhất

Một cây có một hoặc hai centroid. Nếu có hai, chúng kề nhau.

Ví dụ đường bốn đỉnh:

~~~text
0 -- 1 -- 2 -- 3
~~~

cả \(1\) và \(2\) đều là centroid:

- Bỏ \(1\): hai phần có kích thước \(1\) và \(2\).
- Bỏ \(2\): hai phần có kích thước \(2\) và \(1\).

Có thể chọn một trong hai để phân rã. Cây phân rã thu được có thể khác, nhưng thuật toán đúng phải trả cùng kết quả bài gốc.

Không cần tìm cả hai nếu chỉ muốn chọn một đỉnh chia cân bằng.

### 2.3. Centroid khác tâm theo khoảng cách

Tâm theo khoảng cách của cây là đỉnh hoặc các đỉnh tối thiểu hóa khoảng cách xa nhất tới mọi đỉnh. Centroid cân bằng **số lượng đỉnh của các phần sau khi bỏ**, là tiêu chí khác.

Ví dụ các cạnh:

~~~text
0 -- 1 -- 2 -- 3
|
+-- 4
|
+-- 5
|
+-- 6
~~~

Cây có \(7\) đỉnh.

- Bỏ \(0\): phần đường \(\{1,2,3\}\) có \(3\) đỉnh, các đỉnh \(4,5,6\) thành các phần đơn. Vì \(3\le7/2\), đỉnh \(0\) là centroid.
- Tâm theo khoảng cách là \(1\): khoảng cách xa nhất từ \(1\) tới các đỉnh chỉ bằng \(2\).

Không lấy điểm giữa đường kính rồi mặc nhiên xem đó là centroid cho phân rã theo kích thước.

### 2.4. Trọng số cạnh không đổi tiêu chí kích thước

Nếu cạnh có trọng số, centroid theo số đỉnh vẫn được xác định bằng số đỉnh các phần, không phải tổng trọng số cạnh.

Có các biến thể cân bằng theo trọng số đỉnh, nhưng cần định nghĩa và giả thiết riêng. Bài học dùng tiêu chí kích thước thông thường.

## 3. Vì sao luôn có centroid?

Bắt đầu ở một đỉnh bất kỳ của thành phần có \(S\) đỉnh.

Nếu sau khi bỏ đỉnh hiện tại có một phần lớn hơn \(S/2\), đi sang đỉnh kề nằm trong phần đó.

Chỉ có nhiều nhất một phần lớn hơn \(S/2\). Khi đi sang nó:

- Phần quay ngược về vị trí cũ có kích thước nhỏ hơn \(S/2\).
- Nếu còn phần quá lớn, nó nằm tiếp ở phía khác.
- Không cần quay lại theo cạnh vừa đi.

Cây hữu hạn và không có chu trình, nên quá trình không thể đi mãi. Nó dừng ở một đỉnh không có phần nào lớn hơn \(S/2\), chính là centroid.

Lập luận này giải thích tính tồn tại và cũng gợi một cách tìm bằng cách đi vào cây con quá lớn sau khi biết kích thước.

Một cách cài đặt khác là tính kích thước phần lớn nhất khi bỏ mỗi đỉnh, rồi lấy đỉnh có giá trị nhỏ nhất. Vì centroid tồn tại, giá trị nhỏ nhất đó không vượt \(S/2\).

## 4. Tìm centroid bằng kích thước cây con

### 4.1. Chọn một gốc tạm trong thành phần

Trong một bước phân rã, đã có một số centroid trước đó bị đánh dấu loại. Chỉ duyệt các đỉnh chưa bị loại trong thành phần chứa một đỉnh bắt đầu `start`.

Gốc tạm chỉ dùng để tính:

- Cha trong lần duyệt.
- Kích thước cây con `subtree[u]`.

Gốc tạm không bắt buộc là centroid và không trở thành gốc cố định cho mọi bước sau.

### 4.2. Các phần sau khi bỏ một đỉnh

Với một đỉnh \(u\), các phần nhận được có kích thước:

- `subtree[v]` cho mỗi con \(v\) của \(u\) trong cây gốc tạm.
- \(S-\operatorname{subtree}[u]\) cho phần phía cha, nếu có.

Do đó:

\[
\operatorname{largestPart}(u)
=
\max\left(
S-\operatorname{subtree}[u],
\ \max_{\text{con }v\text{ của }u}\operatorname{subtree}[v]
\right).
\]

Điều kiện centroid:

\[
\operatorname{largestPart}(u)\le S/2.
\]

Không được chỉ kiểm tra các cây con mà bỏ phần phía cha. Một đỉnh lá có các cây con rỗng nhưng phần còn lại có thể chứa gần toàn bộ thành phần.

### 4.3. Cách làm không đệ quy trên cây gốc

Có thể tạo một danh sách `order` sao cho cha xuất hiện trước con bằng stack đỉnh, rồi:

1. Đặt kích thước mỗi đỉnh trong `order` bằng \(1\).
2. Duyệt `order` đảo ngược.
3. Cộng kích thước của mỗi đỉnh lên cha tạm.

Sau đó quét các đỉnh trong `order` để tính `largestPart` và chọn centroid.

Công việc là \(O(S)\) theo kích thước thành phần, ngoài việc xét các bản ghi kề liên quan.

Đây là một bài tính từ con lên cha, không cần thời điểm vào/ra đầy đủ của DFS. Chỉ cần thứ tự cha-trước-con và xử lý ngược.

### 4.4. Dùng cờ loại, không phá danh sách kề

Giữ:

~~~cpp
vector<char> removed(n, false);
~~~

Khi một centroid đã xử lý, đặt `removed[c] = true`. Mọi phép duyệt thành phần sau bỏ qua đỉnh này.

Không cần xóa cạnh khỏi các vector kề. Xóa trong lúc đang duyệt dễ làm mất phần tử, thay đổi iterator và tốn thêm công việc.

Danh sách kề vẫn là cây gốc; cờ `removed` xác định các thành phần hiện tại.

## 5. Xây cây phân rã centroid

### 5.1. Một bước phân rã

Với thành phần đang xét:

1. Tìm centroid \(c\).
2. Xử lý phần dữ liệu hoặc đường đi gắn với \(c\).
3. Đánh dấu \(c\) đã bị loại.
4. Mỗi thành phần còn lại được xử lý đệ quy.
5. Centroid được chọn ở mỗi thành phần con có cha trong cây phân rã là \(c\).

Mọi đỉnh của cây gốc cuối cùng được chọn làm centroid đúng một lần ở một thành phần nào đó.

### 5.2. Cây phân rã không phải cây gốc

Cạnh cha-con trong cây phân rã có nghĩa:

> Centroid con được chọn trong một phần sinh ra sau khi loại centroid cha.

Hai đỉnh đó không nhất thiết kề nhau trong cây gốc.

Vì vậy:

- Độ sâu trong cây phân rã không phải khoảng cách trong cây gốc.
- Một bước lên cha centroid có thể đi qua nhiều cạnh gốc.
- Muốn trả lời khoảng cách, phải lưu hoặc tính khoảng cách theo cây gốc.

### 5.3. Chiều cao là \(O(\log n)\)

Sau mỗi lần chọn centroid, thành phần chứa một đỉnh còn lại có kích thước nhiều nhất bằng một nửa trước đó:

\[
n,\quad n/2,\quad n/4,\quad\ldots.
\]

Sau \(O(\log n)\) mức, thành phần chỉ còn một đỉnh.

Do đó, mỗi đỉnh có \(O(\log n)\) tổ tiên trong cây centroid, tính cả chính nó.

Cây gốc có thể là một đường rất sâu, nhưng cây centroid vẫn có chiều cao logarit. Đây là nguồn lợi chính của phương pháp.

### 5.4. Công việc tuyến tính mỗi mức cho tổng \(O(n\log n)\)

Ở một mức phân rã, các thành phần chưa bị loại là rời nhau. Nếu xử lý mỗi thành phần trong thời gian tuyến tính theo số đỉnh của nó, tổng công việc mức đó là \(O(n)\).

Có \(O(\log n)\) mức, nên tổng \(O(n\log n)\).

Tuy nhiên, nếu trong mỗi thành phần lại xét mọi cặp đỉnh, hoặc khởi tạo một mảng dài \(n\) cho từng centroid, cận này không còn được bảo đảm. Cần tính cả công việc phụ, không chỉ số bước đệ quy.

## 6. Ứng dụng: đỉnh được đánh dấu gần nhất

### 6.1. Bài toán

Cây cố định, ban đầu chưa có đỉnh nào được đánh dấu. Có hai thao tác:

- `A v`: đánh dấu đỉnh \(v\); nếu đã đánh dấu thì giữ nguyên.
- `Q v`: hỏi khoảng cách từ \(v\) tới đỉnh được đánh dấu gần nhất, hoặc \(-1\) nếu chưa có đỉnh nào.

Đánh dấu trong ví dụ này chỉ thêm, không bỏ. Ta sẽ phân tích riêng việc bỏ đánh dấu ở phần sau.

Nếu mỗi truy vấn chạy BFS trên toàn cây, chi phí có thể là \(O(nq)\). Centroid decomposition giảm mỗi thao tác xuống \(O(\log n)\) sau tiền xử lý.

### 6.2. Lưu các centroid tổ tiên và khoảng cách thật

Với mỗi đỉnh \(u\), giữ danh sách:

\[
\operatorname{paths}[u]
=
\{(c,\operatorname{dist}_T(u,c)):
c\text{ là tổ tiên centroid của }u\},
\]

tính cả chính \(u\).

\(\operatorname{dist}_T\) là khoảng cách trong **cây gốc**, không phải số cạnh trong cây centroid.

Khi chọn centroid \(c\) của một thành phần, duyệt toàn bộ thành phần hiện tại từ \(c\), tính khoảng cách và thêm cặp \((c,d)\) vào danh sách của từng đỉnh vừa tới.

Mỗi đỉnh nhận một bản ghi ở mỗi mức phân rã, nên tổng có \(O(n\log n)\) bản ghi.

### 6.3. Giá trị tốt nhất tại một centroid

Đặt:

\[
\operatorname{best}[c]
=
\min_{\substack{x\text{ đã đánh dấu}\\
c\text{ là tổ tiên centroid của }x}}
\operatorname{dist}_T(c,x).
\]

Nếu chưa có đỉnh phù hợp, giữ `INF`.

Đây là min trên các đỉnh được đánh dấu trong thành phần gốc của bước chọn \(c\), tức các đỉnh thuộc cây con của \(c\) trong cây centroid. Không mặc định `best[c]` là khoảng cách tới mọi đỉnh được đánh dấu trong toàn cây.

Khi đánh dấu \(x\), với mọi \((c,d)\in paths[x]\):

\[
\operatorname{best}[c]
\leftarrow
\min(\operatorname{best}[c],d).
\]

Có \(O(\log n)\) tổ tiên, nên cập nhật \(O(\log n)\).

### 6.4. Công thức truy vấn

Với \(u\), lấy:

\[
\operatorname{answer}(u)
=
\min_{(c,d)\in paths[u]}
\bigl(d+\operatorname{best}[c]\bigr),
\]

chỉ xét centroid có giá trị best hữu hạn.

Mỗi truy vấn xem \(O(\log n)\) bản ghi.

Một ứng viên có thể là tổng của hai đoạn đi qua \(c\), dù đường ngắn nhất giữa \(u\) và đỉnh đánh dấu tương ứng không qua \(c\). Nó có thể lớn hơn khoảng cách thật. Điều cần chứng minh là không ứng viên nào nhỏ hơn đáp án, và có ít nhất một centroid cho ứng viên đúng.

## 7. Vì sao công thức đỉnh gần nhất đúng?

### 7.1. Mỗi ứng viên là một cận trên hợp lệ

Giả sử `best[c]` được tạo bởi một đỉnh đã đánh dấu \(x\). Ứng viên là:

\[
\operatorname{dist}_T(u,c)
+
\operatorname{dist}_T(c,x).
\]

Trong cây không trọng số, đi từ \(u\) tới \(c\) rồi tới \(x\) là một hành trình, có thể đi lặp một đoạn. Đường đơn từ \(u\) tới \(x\) không dài hơn hành trình đó:

\[
\operatorname{dist}_T(u,x)
\le
\operatorname{dist}_T(u,c)+\operatorname{dist}_T(c,x).
\]

Vì \(x\) là một đỉnh đã đánh dấu, ứng viên không thể nhỏ hơn khoảng cách tới đỉnh đánh dấu gần nhất.

Do đó, lấy min các ứng viên không tạo một đáp án thấp giả.

### 7.2. Có một centroid làm đường đi qua nó

Lấy một đỉnh đã đánh dấu \(x\) gần \(u\) nhất.

Đi từ gốc cây centroid xuống phần chứa cả \(u,x\), cho tới centroid \(c\) đầu tiên mà:

- \(c=u\) hoặc \(c=x\); hoặc
- Sau khi bỏ \(c\), hai đỉnh nằm trong hai thành phần khác nhau.

Đó là tổ tiên chung thấp nhất của \(u,x\) trong cây centroid.

Vì hai đỉnh bị tách khi bỏ \(c\), đường đơn của chúng trong cây gốc phải đi qua \(c\). Do đó:

\[
\operatorname{dist}_T(u,x)
=
\operatorname{dist}_T(u,c)
+
\operatorname{dist}_T(c,x).
\]

Centroid \(c\) có mặt trong cả `paths[u]` và `paths[x]`. Khi \(x\) được đánh dấu:

\[
\operatorname{best}[c]\le\operatorname{dist}_T(c,x).
\]

Truy vấn của \(u\) vì thế có một ứng viên không lớn hơn khoảng cách tối ưu thật.

Kết hợp hai chiều, min của các ứng viên chính xác bằng đáp án.

### 7.3. Không cần dựng LCA của cây centroid cho mỗi truy vấn

Tổ tiên chung thấp nhất trong lập luận là để chứng minh **tồn tại** một centroid cho đường đi đúng.

Chương trình không cần biết đỉnh đánh dấu gần nhất là ai trước, cũng không cần chạy LCA centroid. Nó chỉ xét toàn bộ tổ tiên centroid của đỉnh hỏi, và min tự chọn ứng viên phù hợp.

## 8. Ví dụ cây cân bằng bảy đỉnh

Cây gốc:

~~~text
        0
       / \
      1   2
     / \ / \
    3  4 5  6
~~~

Có thể chọn centroid đầu là \(0\), rồi các centroid con là \(1,2\), tiếp theo là các lá.

Một số danh sách khoảng cách:

~~~text
paths[3] = [(0,2), (1,1), (3,0)]
paths[4] = [(0,2), (1,1), (4,0)]
paths[5] = [(0,2), (2,1), (5,0)]
paths[6] = [(0,2), (2,1), (6,0)]
~~~

Đánh dấu \(4\):

~~~text
best[0] = 2
best[1] = 1
best[4] = 0
~~~

Hỏi ở \(3\):

- Qua centroid \(0\): \(2+2=4\).
- Qua centroid \(1\): \(1+1=2\).
- Tại centroid \(3\): chưa có giá trị hữu hạn.

Đáp án là \(2\), theo đường \(3\to1\to4\). Ứng viên qua \(0\) lớn hơn thật vì đi vòng, nhưng không làm sai phép lấy min.

Hỏi ở \(5\), centroid chung thích hợp với đỉnh \(4\) là \(0\), ứng viên \(2+2=4\), đúng với đường \(5\to2\to0\to1\to4\).

Đánh dấu thêm \(6\) làm `best[2] = 1`. Khi hỏi lại ở \(5\), ứng viên qua \(2\) bằng \(1+1=2\).

## 9. Chương trình C++17 hoàn chỉnh

### 9.1. Đầu vào và đầu ra

~~~text
n q
n - 1 dòng cạnh u v
q dòng thao tác A v hoặc Q v
~~~

Ràng buộc minh họa:

- \(1\le n\le200\,000\).
- \(0\le q\le200\,000\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đầu vào là cây vô hướng liên thông, không trọng số.
- Ban đầu không đỉnh nào được đánh dấu.
- Đánh dấu nhiều lần cùng đỉnh được phép.
- Đầu vào hợp lệ.

Mỗi `Q` in một khoảng cách hoặc \(-1\).

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

class CentroidNearest {
private:
    static constexpr int INF = 1'000'000'000;

    const vector<vector<int>>& adj;
    vector<char> removed;
    vector<int> parentScratch;
    vector<int> subtree;
    vector<int> centroidParent;
    vector<vector<pair<int, int>>> paths;
    vector<int> best;

    int find_centroid(int start) {
        vector<int> order;
        vector<int> st;
        st.push_back(start);
        parentScratch[start] = -1;

        while (!st.empty()) {
            int u = st.back();
            st.pop_back();
            order.push_back(u);

            for (int v : adj[u]) {
                if (removed[v] || v == parentScratch[u]) {
                    continue;
                }
                parentScratch[v] = u;
                st.push_back(v);
            }
        }

        for (int u : order) {
            subtree[u] = 1;
        }

        for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
            int u = order[i];
            if (parentScratch[u] != -1) {
                subtree[parentScratch[u]] += subtree[u];
            }
        }

        int total = static_cast<int>(order.size());
        int centroid = start;
        int best_balance = total;

        for (int u : order) {
            int largest = total - subtree[u];

            for (int v : adj[u]) {
                if (!removed[v] && parentScratch[v] == u) {
                    largest = max(largest, subtree[v]);
                }
            }

            if (largest < best_balance) {
                best_balance = largest;
                centroid = u;
            }
        }

        return centroid;
    }

    void record_distances(int centroid) {
        struct Walk {
            int u;
            int parent;
            int distance;
        };

        vector<Walk> st;
        st.push_back({centroid, -1, 0});

        while (!st.empty()) {
            Walk cur = st.back();
            st.pop_back();

            paths[cur.u].push_back({centroid, cur.distance});

            for (int v : adj[cur.u]) {
                if (removed[v] || v == cur.parent) {
                    continue;
                }
                st.push_back({v, cur.u, cur.distance + 1});
            }
        }
    }

    void decompose(int start, int parent_centroid) {
        int c = find_centroid(start);
        centroidParent[c] = parent_centroid;

        // c chưa bị loại nên duyệt đủ thành phần hiện tại.
        record_distances(c);

        removed[c] = true;

        for (int v : adj[c]) {
            if (!removed[v]) {
                decompose(v, c);
            }
        }
    }

public:
    explicit CentroidNearest(const vector<vector<int>>& graph)
        : adj(graph),
          removed(graph.size(), false),
          parentScratch(graph.size(), -1),
          subtree(graph.size(), 0),
          centroidParent(graph.size(), -1),
          paths(graph.size()),
          best(graph.size(), INF) {
        decompose(0, -1);
    }

    void activate(int u) {
        for (auto [c, distance] : paths[u]) {
            best[c] = min(best[c], distance);
        }
    }

    int nearest(int u) const {
        int answer = INF;

        for (auto [c, distance] : paths[u]) {
            if (best[c] != INF) {
                answer = min(answer, best[c] + distance);
            }
        }

        return answer == INF ? -1 : answer;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<vector<int>> adj(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    CentroidNearest solver(adj);

    while (q--) {
        char type;
        int v;
        cin >> type >> v;

        if (type == 'A') {
            solver.activate(v);
        } else if (type == 'Q') {
            cout << solver.nearest(v) << '\n';
        }
    }

    return 0;
}
~~~

### 9.3. Hai loại độ sâu được xử lý khác nhau

Các lượt duyệt thành phần trong `find_centroid` và `record_distances` dùng stack tường minh. Chúng có thể đi qua một đường cây dài \(n\) đỉnh mà không tạo chuỗi lời gọi sâu.

Hàm `decompose` vẫn đệ quy, nhưng thành phần giảm ít nhất một nửa mỗi mức. Độ sâu lời gọi chỉ \(O(\log n)\).

Đệ quy trên cây phân rã cân bằng khác với DFS đệ quy theo cây gốc có thể sâu \(n\).

### 9.4. Dữ liệu tạm có vòng đời ngắn

Danh sách `order` và stack tìm centroid thuộc hàm `find_centroid`. Chúng đã được hủy khi hàm trả về, trước khi đệ quy các thành phần con.

Tương tự, stack tính khoảng cách kết thúc trước khi gọi `decompose` cho các nhánh con.

Không giữ các vector thành phần lớn ở mọi frame đệ quy nếu không cần. Bộ nhớ tạm không cần nhân theo chiều cao cây centroid trong cách viết này.

Các mảng `parentScratch`, `subtree` dùng chung. Mỗi lần tìm centroid chỉ ghi và dùng dữ liệu của thành phần hiện tại; gốc tạm được gán cha \(-1\) để không cộng kích thước ra ngoài thành phần.

### 9.5. Cờ loại chỉ phục vụ tiền xử lý

Sau khi phân rã xong, mọi đỉnh đã được chọn làm centroid, nên cờ `removed` của mọi đỉnh là đúng.

Cây gốc không bị xóa khỏi danh sách kề. Các truy vấn dùng `paths` và `best`, không dựa vào cờ này để quyết định đỉnh đang hoạt động.

Đừng nhầm `removed` của quá trình phân rã với cờ “đỉnh được đánh dấu” của bài truy vấn.

### 9.6. Đầu vào mẫu

~~~text
7 10
0 1
0 2
1 3
1 4
2 5
2 6
Q 3
A 4
Q 3
Q 5
A 6
Q 5
Q 0
A 0
Q 3
Q 6
~~~

Đầu ra:

~~~text
-1
2
4
2
2
2
0
~~~

Khoảng cách từ một đỉnh được đánh dấu tới chính nó bằng \(0\). Đánh dấu lại một đỉnh chỉ thực hiện các phép min giống trước, nên không làm sai trạng thái.

### 9.7. Nếu tính khoảng cách qua LCA thay vì lưu sẵn

Một cách khác là giữ cha centroid, rồi khi cập nhật hoặc hỏi, đi lên các tổ tiên centroid và tính khoảng cách tới từng centroid bằng LCA trên cây gốc.

Nếu mỗi khoảng cách tốn \(O(\log n)\) và có \(O(\log n)\) tổ tiên, mỗi thao tác có thể thành \(O(\log^2 n)\).

Lưu sẵn `paths` tốn \(O(n\log n)\) bộ nhớ nhưng giúp mỗi khoảng cách được đọc trong \(O(1)\), giữ cập nhật và hỏi ở \(O(\log n)\).

Đây là một đánh đổi giữa bộ nhớ tiền xử lý và công việc truy vấn; không gọi cả hai cách đều \(O(\log n)\) nếu cách thứ hai vẫn tính từng khoảng cách bằng LCA logarit.

## 10. Nếu cần bỏ đánh dấu

### 10.1. Một số min không đủ để xóa

Trong bài chỉ thêm, `best[c]` chỉ giảm nên lưu một số nguyên là đủ.

Nếu bỏ đánh dấu một đỉnh \(x\) đang tạo best tại \(c\), ta cần biết khoảng cách tốt thứ hai còn lại. Một số min không giữ thông tin đó.

Không đặt lại mọi `best[c]` bằng `INF` khi xóa \(x\), vì nhiều đỉnh khác có thể vẫn đóng góp tới cùng centroid.

### 10.2. Dùng multiset tại mỗi centroid

Giữ một multiset `bag[c]` gồm các khoảng cách:

\[
\operatorname{dist}_T(c,x)
\]

của mọi đỉnh đang được đánh dấu \(x\) có \(c\) là tổ tiên centroid.

Khi bật \(x\), thêm khoảng cách vào mọi bag của `paths[x]`.

Khi tắt \(x\), tìm và xóa **một bản sao** khoảng cách trong từng bag.

Khi hỏi, nếu bag không rỗng, dùng:

~~~text
dist(u,c) + phần tử nhỏ nhất trong bag[c]
~~~

Cần cờ `active[x]` để phân biệt trạng thái hiện tại. Nếu thao tác “đánh dấu” là idempotent, không chèn thêm nhiều bản sao cho một đỉnh đã hoạt động.

### 10.3. Xóa một bản sao khác xóa mọi giá trị bằng nhau

Nhiều đỉnh có thể cùng cách centroid một khoảng như nhau.

Với `multiset`:

~~~cpp
auto it = bag[c].find(distance);
if (it != bag[c].end()) {
    bag[c].erase(it);
}
~~~

xóa một bản sao.

Lệnh:

~~~cpp
bag[c].erase(distance);
~~~

xóa mọi phần tử bằng giá trị đó. Nếu các phần tử thuộc nhiều đỉnh đang bật, lệnh này sẽ làm mất đóng góp hợp lệ.

Việc không tìm thấy bản sao khi tắt một đỉnh đang bật là dấu hiệu trạng thái cập nhật không nhất quán; không nên dùng một nhánh bỏ qua để che lỗi mô hình.

### 10.4. Chi phí

Mỗi đỉnh có \(O(\log n)\) tổ tiên centroid. Mỗi thao tác thêm hoặc xóa trong multiset mất \(O(\log n)\) theo cận số phần tử.

Vì vậy:

- Bật hoặc tắt: \(O(\log^2 n)\).
- Hỏi gần nhất: \(O(\log n)\), vì đọc `begin()` của mỗi bag.
- Số bản ghi khoảng cách đang hoạt động: \(O(n\log n)\) trong trường hợp mọi đỉnh bật.

Multiset có overhead cho mỗi node cấp phát. Cùng bậc bộ nhớ không có nghĩa cùng số byte với một vector cặp số nguyên.

Chương trình ở mục 9 chỉ xử lý bật, dùng best dạng số để giữ cài đặt và chi phí nhỏ hơn.

### 10.5. Khi cạnh có trọng số

Với trọng số cạnh không âm, có thể lưu tổng trọng số thật trong `paths` và dùng kiểu đủ rộng. Lập luận khoảng cách qua centroid là cận trên vẫn giữ được.

Không tự áp cùng phép min cho trọng số âm. Một hành trình đi vòng qua centroid có thể đi lại đoạn âm và cho tổng nhỏ hơn đường đơn thật, làm hỏng chiều “ứng viên không nhỏ hơn đáp án”.

Centroid theo kích thước vẫn xây được, nhưng dữ liệu và chứng minh của ứng dụng khoảng cách phải phù hợp với mô hình trọng số.

## 11. Ứng dụng thứ hai: đếm cặp cách nhau đúng \(K\)

### 11.1. Định nghĩa bài toán

Cho cây không trọng số và số nguyên \(K\). Cần đếm các cặp **đỉnh phân biệt, không thứ tự** \(\{u,v\}\) sao cho:

\[
\operatorname{dist}_T(u,v)=K.
\]

Với \(K=0\), đáp án bằng \(0\) theo yêu cầu hai đỉnh phân biệt. Với \(K>n-1\), cũng bằng \(0\).

Không cần xét mọi cặp. Ta chia các cặp theo centroid nơi đường của chúng lần đầu bị tách.

### 11.2. Đường nào được xử lý tại centroid \(c\)?

Bỏ \(c\), thành phần hiện tại tách thành các nhánh \(B_1,\ldots,B_t\).

Một đường đi qua \(c\) có:

- Một đầu là \(c\); hoặc
- Hai đầu ở hai nhánh khác nhau.

Với các đầu như vậy:

\[
\operatorname{dist}_T(u,v)
=
\operatorname{dist}_T(u,c)+\operatorname{dist}_T(c,v).
\]

Nếu hai đầu cùng một nhánh, đường không đi qua \(c\). Để cặp đó cho bước phân rã trong nhánh, không đếm tại \(c\).

### 11.3. Bảng tần suất khoảng cách

Giữ:

\[
\operatorname{freq}[d]
=
\text{số đỉnh đã xét ở các nhánh trước, cách }c\text{ đúng }d.
\]

Ban đầu:

\[
\operatorname{freq}[0]=1,
\]

đại diện cho centroid \(c\).

Với một nhánh, thu danh sách độ sâu \(d\) từ \(c\). Với mỗi \(d\le K\), số đầu còn lại phù hợp ở phần đã xét là:

\[
\operatorname{freq}[K-d].
\]

Cộng các giá trị này vào đáp án.

### 11.4. Hỏi cả nhánh trước, rồi mới chèn cả nhánh

Thứ tự bắt buộc:

1. Thu các khoảng cách của nhánh hiện tại.
2. Dùng freq của **các nhánh trước** để đếm.
3. Sau khi hỏi hết nhánh, thêm mọi khoảng cách của nhánh vào freq.

Nếu vừa đọc một đỉnh trong nhánh vừa chèn ngay, các đỉnh còn lại của cùng nhánh có thể bị đếm như thể đường giữa chúng đi qua \(c\).

Ví dụ \(c\) có một nhánh \(c\to a\to b\). Khoảng cách từ \(c\) tới \(a,b\) là \(1,2\), nhưng khoảng cách \(a\to b\) chỉ bằng \(1\), không phải \(1+2=3\).

Hỏi trước rồi gộp là cách giữ đúng ranh giới các nhánh.

### 11.5. Vì sao không đếm hai lần?

Khi xử lý nhánh \(B_i\), freq chỉ có các nhánh trước nó và centroid.

Vì thế, một cặp hai nhánh được đếm khi nhánh đứng sau được hỏi. Nó không xuất hiện lần thứ hai theo chiều đảo.

Cặp có một đầu \(c\) được đếm nhờ `freq[0]`. Cặp trong cùng nhánh không được đếm tại \(c\).

Trong toàn bộ phân rã, mỗi cặp được xử lý ở centroid đầu tiên nằm trên đường của nó và tách hai đầu vào hai phía, hoặc trùng một đầu. Sau đó hai đầu không còn nằm chung trong một thành phần con cần xét lại.

Đáp án đã là số cặp không thứ tự; không chia thêm cho \(2\) ở cuối.

## 12. Mã lõi đếm các cặp đi qua một centroid

Hàm dưới đây dùng trong một lượt phân rã riêng:

- `c` là centroid của thành phần hiện tại.
- `removed` chỉ đánh dấu các centroid đã xử lý trước đó; `c` chưa bị loại.
- \(0\le K\le n-1\).
- `freq` có \(K+1\) ô và mọi ô bằng \(0\) khi vào hàm.
- Cây không trọng số, chỉ số hợp lệ.

~~~cpp
#include <vector>
using namespace std;

long long count_through_centroid(
    int c, int K,
    const vector<vector<int>>& adj,
    const vector<char>& removed,
    vector<int>& freq) {

    struct Walk {
        int u;
        int parent;
        int depth;
    };

    long long result = 0;
    vector<int> touched;

    freq[0] = 1;
    touched.push_back(0);

    for (int start : adj[c]) {
        if (removed[start]) {
            continue;
        }

        vector<int> depths;
        vector<Walk> st;
        st.push_back({start, c, 1});

        while (!st.empty()) {
            Walk cur = st.back();
            st.pop_back();

            if (cur.depth > K) {
                continue;
            }

            depths.push_back(cur.depth);

            for (int v : adj[cur.u]) {
                if (removed[v] || v == cur.parent) {
                    continue;
                }
                st.push_back({v, cur.u, cur.depth + 1});
            }
        }

        // Chưa đưa nhánh hiện tại vào freq.
        for (int d : depths) {
            result += freq[K - d];
        }

        // Chỉ sau khi hỏi hết mới gộp nhánh.
        for (int d : depths) {
            if (freq[d] == 0) {
                touched.push_back(d);
            }
            ++freq[d];
        }
    }

    for (int d : touched) {
        freq[d] = 0;
    }

    return result;
}
~~~

### 12.1. Cách ghép vào phân rã

Khung xử lý:

~~~text
solve(start):
    c = centroid của thành phần chưa loại chứa start
    answer += count_through_centroid(c, K, ...)
    đánh dấu c đã loại
    với mỗi thành phần con còn lại:
        solve(đỉnh bắt đầu của thành phần)
~~~

Tìm centroid dùng lại cách tính kích thước ở phần đầu bài. Không cần lưu `paths` hoặc `best` cho bài đếm cặp tĩnh này.

Đây là một thuật toán thứ hai, với `removed` ban đầu đều sai. Không gọi trực tiếp mã lõi trên trạng thái sau khi constructor của `CentroidNearest` đã phân rã xong và đánh dấu mọi đỉnh bị loại.

### 12.2. Vì sao dừng khi độ sâu vượt \(K\)?

Trong cây không trọng số, đi thêm một cạnh luôn tăng độ sâu từ \(c\) lên \(1\).

Nếu đã có \(d>K\), mọi hậu duệ trên nhánh đó cũng quá xa. Với khoảng cách không âm của đầu còn lại, tổng không thể bằng \(K\).

Cắt nhánh này hợp lệ theo mô hình hiện tại. Nếu đổi sang tổng trọng số có cạnh âm, đi tiếp có thể làm tổng giảm; không áp cùng quy tắc cắt mà thiếu chứng minh mới.

### 12.3. Chỉ xóa các ô tần suất đã dùng

Nếu mỗi centroid đặt lại cả mảng dài \(K+1\), tổng có thể thành \(O(nK)\).

Hàm giữ `touched` là các chỉ số freq thực sự được chuyển từ \(0\) sang dương. Sau khi xử lý centroid, chỉ những ô đó được đặt lại.

Vì số chỉ số đã dùng không lớn hơn số bản ghi độ sâu đã thu cộng một, công việc xóa đi cùng công việc duyệt. Mảng freq được cấp một lần, không cấp hoặc xóa toàn bộ ở mọi centroid.

### 12.4. Ví dụ bảy đỉnh, \(K=2\)

Với cây cân bằng ở mục 8, tại centroid \(0\):

- Các cặp có một đầu là \(0\), đầu kia ở độ sâu \(2\): \((0,3),(0,4),(0,5),(0,6)\).
- Một cặp giữa hai nhánh ở độ sâu \(1\): \((1,2)\).

Có \(5\) cặp được đếm tại \(0\).

Trong thành phần \(\{1,3,4\}\), đếm thêm \((3,4)\). Trong thành phần \(\{2,5,6\}\), đếm thêm \((5,6)\).

Tổng \(7\) cặp.

Các cặp lá trong cùng nhánh không bị bỏ quên; chúng được dời xuống đúng thành phần con.

### 12.5. Độ phức tạp và kiểu đáp án

Với freq truy cập \(O(1)\), mỗi mức phân rã duyệt các đỉnh theo các thành phần rời nhau. Tổng thời gian:

\[
O(n\log n),
\]

tính cả việc tìm centroid theo cách tuyến tính mỗi mức. Bộ nhớ của dữ liệu cây, mảng tạm và freq là \(O(n+K)\) nếu không lưu danh sách tổ tiên khoảng cách.

Số cặp có thể đạt:

\[
\binom n2.
\]

Với \(n=200\,000\), cận là \(19\,999\,900\,000\), vượt `int` 32 bit. Dùng `long long` cho tổng. Tần suất tại một độ sâu không vượt \(n\), nên `int` đủ theo cận này.

Nếu dùng một cách đếm tổng quát hơn như sắp xếp danh sách và tìm kiếm cho từng centroid, có thể xuất hiện thêm một hệ số logarit. Cận \(O(n\log n)\) ở đây gắn với cây không trọng số, freq theo độ sâu nguyên và cách reset theo các ô đã chạm.

## 13. Độ phức tạp của truy vấn gần nhất

### 13.1. Tiền xử lý

Tại mỗi mức:

- Các thành phần hoạt động rời nhau.
- Tìm centroid và ghi khoảng cách duyệt tuyến tính theo tổng số đỉnh và các bản ghi kề được xét ở mức đó.

Vì cây gốc có \(O(n)\) bản ghi cạnh, mỗi mức có \(O(n)\) công việc, kể cả việc kiểm tra cạnh tới các đỉnh đã loại.

Có \(O(\log n)\) mức:

\[
T_{\text{build}}=O(n\log n).
\]

### 13.2. Cập nhật và truy vấn

Mỗi danh sách `paths[u]` dài \(O(\log n)\). Vì khoảng cách đã lưu:

\[
T_{\text{activate}}=O(\log n),\qquad
T_{\text{query}}=O(\log n).
\]

Tổng với \(q\) thao tác:

\[
O(n\log n+q\log n).
\]

Phần đánh dấu lặp một đỉnh vẫn có cùng cận, dù không đổi giá trị. Nếu muốn tránh công việc lặp, có thể có thêm cờ trạng thái; không cần cho tính đúng của phép min.

### 13.3. Bộ nhớ

Tổng bản ghi `(centroid, distance)`:

\[
O(n\log n).
\]

Các mảng khác và dữ liệu tạm tuyến tính theo \(n\). Tổng:

\[
M=O(n\log n).
\]

Với \(n=200\,000\), chiều cao có thể lấy cận khoảng \(18\) mức. Cận thô số cặp là:

\[
200\,000\cdot18=3\,600\,000.
\]

Nếu một cặp gồm hai `int` 4 byte, riêng dữ liệu thô khoảng \(28{,}8\) MB.

Chưa tính:

- Capacity dư của từng vector `paths[u]`.
- Đối tượng vector cho mỗi đỉnh.
- Danh sách kề.
- Các mảng kích thước, cha tạm, cha centroid và best.
- Stack duyệt thành phần.
- Overhead quản lý cấp phát.

Một vector có độ dài \(18\) không nhất thiết chỉ cấp chỗ cho đúng \(18\) cặp. Khi bộ nhớ chặt, có thể cần một cách lưu phẳng hoặc hai bước đếm và cấp phát chính xác.

### 13.4. Giá trị vô cùng của bài không trọng số

Khoảng cách thật không vượt \(n-1\). Một ứng viên đi qua centroid có tổng hai khoảng cách, không vượt \(2(n-1)\).

Với \(n\le200\,000\), `int` đủ cho các khoảng cách và ứng viên. `INF = 10^9` nằm ngoài miền giá trị thật.

Chương trình bỏ qua best bằng INF trước phép cộng, tránh dùng một giá trị đánh dấu như một khoảng cách đã có. Khi đổi sang trọng số lớn, phải tính lại cận và chọn kiểu cho cả best, khoảng cách lưu và tổng ứng viên.

## 14. Chọn centroid decomposition khi nào?

Phương pháp thường hữu ích khi:

- Cần xử lý đường đi được tách qua một đỉnh.
- Mỗi đỉnh chỉ cần tương tác với các centroid tổ tiên.
- Công việc trong một thành phần có thể được tổ chức tuyến tính hoặc gần tuyến tính.
- Cây có cấu trúc cố định trong các truy vấn.

Không phải mọi bài trên cây đều cần phân rã centroid:

- Một truy vấn tổ tiên hoặc LCA có thể dùng binary lifting trực tiếp.
- Truy vấn trên cây con có thể dùng thứ tự DFS và cấu trúc trên mảng.
- Một số bài tổng khoảng cách tĩnh có thể dùng quy hoạch động đổi gốc trong \(O(n)\).
- Cập nhật hoặc truy vấn đoạn đường có thể phù hợp với một phân rã khác.

Điểm cần tìm trong đề không chỉ là chữ “cây”, mà là cách đường đi và thông tin có thể được chia qua một đỉnh cân bằng.

Centroid decomposition giữ chiều cao chia bài toán nhỏ; phần dữ liệu tại mỗi centroid vẫn phải được thiết kế theo mục tiêu thật sự.

## 15. Những lỗi thường gặp

### 15.1. Dùng \(n\) thay cho kích thước thành phần hiện tại

Sau vài lần tách, thành phần có thể chỉ còn \(S\ll n\) đỉnh.

Điều kiện centroid phải dùng \(S/2\), và phần phía cha phải là \(S-\operatorname{subtree}[u]\). Dùng tổng \(n\) ban đầu có thể chọn một đỉnh không chia cân bằng hoặc không tìm được centroid theo công thức.

Cận chiều cao logarit chỉ được bảo đảm khi mỗi bước thật sự chia theo kích thước thành phần đang xét.

### 15.2. Bỏ phần phía cha

Chỉ kiểm tra các cây con không đủ.

Ví dụ một lá của một cây lớn không có con trong một cách chọn gốc tạm, nhưng bỏ nó để lại \(S-1\) đỉnh ở phía cha. Lá không phải centroid khi \(S\) lớn.

Luôn xét:

\[
S-\operatorname{subtree}[u].
\]

### 15.3. Dùng kích thước cũ từ một thành phần khác

Mảng `subtree` có thể tái sử dụng, nhưng mọi đỉnh của thành phần hiện tại phải được tính lại.

Gốc tạm cần cha \(-1\). Nếu giữ cha từ một lần duyệt trước, bước cộng ngược có thể cộng ra một centroid đã bị loại hoặc một đỉnh ngoài thành phần.

Cài đặt mẫu chỉ đọc các quan hệ cha của những đỉnh chưa loại trong thành phần vừa duyệt.

### 15.4. Vẫn duyệt qua centroid đã loại

Mọi helper dùng cho thành phần hiện tại phải bỏ qua `removed`:

- Tìm kích thước.
- Tìm centroid.
- Thu khoảng cách của nhánh.
- Chọn điểm bắt đầu các thành phần con.

Nếu đi xuyên một centroid cũ, các phần đã tách lại bị nối vào nhau. Thuật toán có thể làm việc lặp rất nhiều hoặc ghi các danh sách tổ tiên sai.

### 15.5. Xóa cạnh khỏi vector trong lúc lặp

Không cần phá đồ thị gốc. Xóa một phần tử làm các phần tử sau dịch vị trí và có thể làm iterator hoặc chỉ số duyệt không còn đúng.

Giữ danh sách kề bất biến, dùng cờ loại để mô tả thành phần.

### 15.6. Dùng số cạnh trong cây centroid làm khoảng cách

Hai centroid cha-con không nhất thiết kề nhau trong cây gốc. Độ sâu phân rã chỉ đo số lần chia, không đo số bước di chuyển.

Lưu khoảng cách thật từ mỗi centroid tới các đỉnh trong thành phần lúc chọn nó, hoặc tính bằng một cấu trúc khoảng cách trên cây gốc.

Cũng không mặc định tổng khoảng cách giữa các centroid liên tiếp trên một chuỗi cha luôn bằng khoảng cách thẳng từ đỉnh hỏi tới centroid cao hơn; đường ghép có thể đi vòng. Mỗi giá trị lưu phải là khoảng cách thật của cặp tương ứng.

### 15.7. Bỏ chính đỉnh khỏi danh sách centroid tổ tiên

Mọi đỉnh cuối cùng cũng là một centroid. Danh sách của nó phải có cặp:

~~~text
(đỉnh đó, 0)
~~~

Nếu bỏ cặp này, một đỉnh đang được đánh dấu có thể không trả khoảng cách \(0\) khi tự hỏi.

### 15.8. Không xử lý trạng thái chưa có đỉnh được đánh dấu

Best ban đầu là `INF`. Không có đỉnh hoạt động thì không có đáp án hữu hạn.

Chuyển kết quả sang \(-1\) theo hợp đồng bài. Không in `INF` hoặc cộng nó rồi coi như một khoảng cách.

Nếu đề có một đỉnh được đánh dấu sẵn, phải thực hiện cập nhật cho đỉnh đó sau tiền xử lý, thay vì chỉ đặt một cờ mà chưa cập nhật các centroid tổ tiên.

### 15.9. Dùng best dạng một số nhưng hỗ trợ tắt đỉnh

Min hiện tại không giữ được các đóng góp còn lại sau khi xóa một đỉnh.

Cần một cấu trúc có khả năng thêm và xóa phù hợp, chẳng hạn multiset như phần mở rộng, và phải giữ số bản sao khoảng cách đúng.

Không xóa mọi giá trị bằng nhau khi chỉ tắt một đỉnh.

### 15.10. Đếm cả các cặp cùng nhánh tại centroid

Trong bài đếm cặp, nếu một nhánh được chèn vào freq trước khi hỏi xong chính nhánh đó, có thể đếm các đường không qua centroid bằng tổng hai độ sâu sai.

Thứ tự phải là:

~~~text
thu nhánh -> hỏi cả nhánh -> chèn cả nhánh
~~~

Để các cặp cùng nhánh cho bước đệ quy trong nhánh.

### 15.11. Quên centroid trong bảng tần suất

`freq[0] = 1` giúp đếm các đường có một đầu là centroid. Nếu khởi tạo toàn bộ bằng \(0\), các cặp đó bị bỏ sót.

Ngược lại, không đưa centroid thêm lần nữa vào danh sách độ sâu của mỗi nhánh; nó chỉ xuất hiện một lần trong freq ban đầu.

### 15.12. Chia đáp án cặp cho \(2\) dù đã đếm không thứ tự

Quy tắc các nhánh trước và sau đã làm mỗi cặp xuất hiện đúng một lần. Chia thêm cho \(2\) làm giảm sai đáp án.

Nếu dùng một cách đếm khác, cần chứng minh số lần mỗi cặp xuất hiện theo chính cách đó, không áp một hệ số theo thói quen.

### 15.13. Đặt lại mảng dài \(n\) hoặc \(K\) ở mọi centroid

Có \(n\) centroid trên toàn bộ quá trình. Một phép reset \(O(n)\) cho mỗi centroid có thể thành \(O(n^2)\).

Dùng các ô thật sự thuộc thành phần, danh sách đã chạm, hoặc một cơ chế đánh dấu tương đương có cận rõ ràng.

Tính cân bằng của cây phân rã không tự giảm chi phí một vòng quét toàn cục không cần thiết.

### 15.14. DFS helper vẫn đệ quy sâu

Chỉ chuyển hàm phân rã sang một cây cân bằng chưa đủ nếu helper tính kích thước hoặc khoảng cách vẫn DFS đệ quy trên một đường dài.

Chương trình mẫu dùng stack cho các helper. Đệ quy chỉ còn ở việc chia thành phần giảm nửa.

### 15.15. Giữ tham chiếu tới dữ liệu không còn tồn tại

Lớp `CentroidNearest` giữ tham chiếu hằng tới danh sách kề truyền vào. Trong `main`, danh sách kề sống lâu hơn solver nên hợp lệ.

Nếu tạo solver từ một đồ thị cục bộ rồi trả solver ra ngoài phạm vi đó, tham chiếu có thể hết hiệu lực. Khi tái sử dụng lớp, giữ đúng thời gian sống hoặc đổi thiết kế để lớp sở hữu dữ liệu.

Đồng thời không sửa danh sách kề sau khi đã tiền xử lý rồi tiếp tục dùng các khoảng cách cũ như thể cây chưa đổi.

## 16. Bộ kiểm thử có chủ đích

### 16.1. Một đỉnh

~~~text
1 5
Q 0
A 0
Q 0
A 0
Q 0
~~~

Đầu ra:

~~~text
-1
0
0
~~~

Ca này kiểm tra centroid đơn, khoảng cách \(0\), chưa có đỉnh hoạt động và cập nhật lặp.

### 16.2. Cây đường có hai centroid để lựa chọn

~~~text
6 6
0 1
1 2
2 3
3 4
4 5
A 0
Q 5
A 5
Q 3
Q 2
Q 0
~~~

Đầu ra:

~~~text
5
2
2
0
~~~

Centroid đầu có thể là \(2\) hoặc \(3\), nhưng mọi kết quả phải giữ nguyên.

Đây cũng là ca kiểm tra tiền xử lý không dùng DFS đệ quy theo độ sâu cây gốc.

### 16.3. Cây sao

~~~text
5 6
0 1
0 2
0 3
0 4
A 1
Q 2
Q 0
A 0
Q 2
Q 1
~~~

Đầu ra:

~~~text
2
1
1
0
~~~

Cây có một centroid bậc lớn và nhiều thành phần con đơn. Nếu mỗi thành phần con lại reset mảng toàn cây, phiên bản lớn của ca này có thể gây chi phí bậc hai.

### 16.4. Tâm theo khoảng cách khác centroid

Dùng cây:

~~~text
0 -- 1 -- 2 -- 3
0 -- 4
0 -- 5
0 -- 6
~~~

Đánh dấu \(3\), hỏi tại \(4\). Khoảng cách thật là:

~~~text
4 -> 0 -> 1 -> 2 -> 3
~~~

bằng \(4\).

Cây centroid có thể có chuỗi \(4\to0\to2\to3\), chỉ gồm ba cạnh phân rã. Dùng khoảng cách cây centroid sẽ cho sai.

Ca này cũng giúp kiểm tra tiêu chí chọn centroid không bị thay bằng điểm giữa đường kính.

### 16.5. Nhiều lần đánh dấu cùng đỉnh

Đánh dấu một đỉnh \(x\) nhiều lần rồi hỏi ở một tập đỉnh cố định.

Mọi đáp án phải giống trạng thái chỉ đánh dấu \(x\) một lần. Phép min trong bản chỉ thêm có tính idempotent nên không cần lưu số lần đánh dấu.

Nếu dùng multiset cho biến thể bật/tắt, cần cờ hoạt động để giữ đúng ngữ nghĩa idempotent này.

### 16.6. Đếm cặp trên cây sao

Cây sao năm đỉnh có bốn lá:

- \(K=0\): \(0\) cặp đỉnh phân biệt.
- \(K=1\): \(4\) cặp là các cạnh.
- \(K=2\): \(\binom42=6\) cặp giữa hai lá.
- \(K\ge3\): \(0\).

Ca này kiểm tra centroid như một đầu đường, cặp khác nhánh và cách đếm không thứ tự.

### 16.7. Đếm cặp trên cây đường

Cây đường năm đỉnh:

~~~text
0 -- 1 -- 2 -- 3 -- 4
~~~

Với \(1\le K\le4\), số cặp là:

\[
5-K.
\]

Ví dụ \(K=2\) có \((0,2),(1,3),(2,4)\), tổng \(3\).

\(K=0\) bằng \(0\) vì hai đỉnh phải khác nhau, không phải \(5\).

### 16.8. Hai nhánh dài: bắt lỗi hỏi và gộp lẫn nhau

Cây:

~~~text
2 -- 1 -- 0 -- 3 -- 4
~~~

Chọn \(0\) làm centroid, \(K=3\).

Hai cặp đúng:

~~~text
{1,4}, {2,3}
~~~

Các đỉnh \(1,2\) cùng một nhánh có độ sâu \(1,2\) từ \(0\), nhưng khoảng cách giữa chúng chỉ là \(1\). Không được đếm cặp đó khi tổng độ sâu bằng \(3\).

Đáp án toàn cây là \(2\), không phải một giá trị tăng thêm do các cặp trong cùng nhánh.

### 16.9. Cây cân bằng và đối chiếu mọi độ dài

Với cây bảy đỉnh ở mục 8:

| \(K\) | Số cặp |
|---:|---:|
| \(0\) | \(0\) |
| \(1\) | \(6\) |
| \(2\) | \(7\) |
| \(3\) | \(4\) |
| \(4\) | \(4\) |
| \(K\ge5\) | \(0\) |

Tổng từ \(K=1\) tới \(4\) là \(21=\binom72\), bằng số cặp đỉnh phân biệt của cả cây.

### 16.10. Ca cho biến thể bỏ đánh dấu

Đây là kiểm tra cho phiên bản multiset, không phải định dạng thao tác của chương trình chỉ thêm:

- Cây \(1-0-2\).
- Bật \(1\) và \(2\).
- Tắt \(1\).
- Hỏi ở \(0\): đáp án vẫn là \(1\).

Hai đỉnh đều có khoảng cách \(1\) tới centroid \(0\). Xóa mọi giá trị \(1\) trong bag sẽ làm mất đóng góp của đỉnh \(2\).

### 16.11. Dữ liệu lớn

Các kiểu cây kiểm tra những giới hạn khác nhau:

- Đường dài: helper không được tạo chuỗi lời gọi sâu.
- Sao nhiều lá: không reset mảng toàn cục cho từng thành phần đơn.
- Cây tương đối cân bằng: nhiều đỉnh có danh sách centroid tổ tiên dài.
- Nhiều cập nhật lặp: không làm bộ nhớ tăng ở bản chỉ thêm.
- Nhiều truy vấn trước cập nhật đầu: phải giữ kết quả không tồn tại rõ ràng.

Không suy ra cận thời gian hay bộ nhớ chỉ từ một cây nhỏ có ba đỉnh.

## 17. Đối chiếu bằng cách chậm trên dữ liệu nhỏ

### 17.1. Đỉnh được đánh dấu gần nhất

Với cây nhỏ, giữ một mảng Boolean các đỉnh đang được đánh dấu.

Mỗi truy vấn:

1. Chạy BFS từ đỉnh hỏi.
2. Lấy khoảng cách nhỏ nhất tới mọi đỉnh đang bật, hoặc dừng khi gặp một đỉnh bật theo lớp BFS.
3. Nếu chưa có đỉnh nào bật, trả \(-1\).
4. So với kết quả centroid.

Đánh dấu lặp chỉ đặt Boolean về đúng, không tạo thêm bản sao.

Cách chậm \(O(n)\) mỗi truy vấn phù hợp cho bộ đối chiếu nhỏ, giúp kiểm tra cả danh sách khoảng cách lẫn cập nhật best.

### 17.2. Đếm cặp khoảng cách

Chạy BFS từ mỗi đỉnh \(u\) trên cây nhỏ. Với mọi \(v>u\), nếu khoảng cách bằng \(K\), tăng đáp án.

Điều kiện \(v>u\) đếm mỗi cặp không thứ tự đúng một lần và bỏ cặp tự thân.

So kết quả với phân rã centroid cho nhiều \(K\), gồm \(0,1,n-1,n\). Bộ đối chiếu không dùng lại freq theo nhánh, nên có thể phát hiện lỗi hỏi/gộp hoặc reset của lời giải chính.

### 17.3. Kiểm tra dữ liệu khoảng cách đã lưu

Trên cây nhỏ:

- Mọi `paths[u]` có cặp \((u,0)\).
- Mỗi centroid xuất hiện trong danh sách không quá một lần.
- Mọi khoảng cách lưu bằng khoảng cách BFS của đúng hai đỉnh.
- Các centroid trong danh sách tạo đúng chuỗi tổ tiên ở cây phân rã, nếu đã giữ cha centroid.
- Độ dài danh sách nằm trong cận chiều cao của phân rã.

Nếu bản ghi khoảng cách đã sai, thay công thức truy vấn min không giải được nguyên nhân.

### 17.4. Kiểm tra tính cân bằng

Trong giai đoạn xây dựng, với một thành phần nhỏ có \(S\) đỉnh:

1. Ghi các đỉnh thuộc thành phần.
2. Tạm bỏ centroid được chọn.
3. Đếm kích thước từng phần còn lại.
4. Kiểm tra mọi kích thước không vượt \(S/2\).

Phép kiểm tra trực tiếp này tốn thêm công việc, nên dùng khi chẩn đoán hoặc trên dữ liệu nhỏ.

Không chỉ kiểm tra centroid của toàn cây. Sai sót thường xuất hiện ở những thành phần sau, khi các mảng cha và kích thước được tái sử dụng.

### 17.5. Đổi nhãn và thứ tự hàng xóm

Hoán vị mã đỉnh và đổi các thao tác tương ứng; hoặc trộn thứ tự các dòng cạnh.

Centroid được chọn trong trường hợp hòa có thể khác, nhưng:

- Mọi kết quả khoảng cách phải giữ nguyên theo phép đổi nhãn.
- Số cặp cách nhau \(K\) phải giữ nguyên.
- Với cùng tập đỉnh được đánh dấu, thứ tự kích hoạt trước đó không làm đổi một truy vấn sau cùng.

Các tính chất này kiểm tra lời giải có dựa vào cấu trúc cây thật thay vì mã đỉnh hoặc thứ tự duyệt tùy ý hay không.

### 17.6. Tổng số cặp theo mọi khoảng cách

Với cây không trọng số liên thông:

\[
\sum_{K=1}^{n-1}
\#\{\{u,v\}:u\ne v,\ \operatorname{dist}(u,v)=K\}
=
\binom n2.
\]

Mỗi cặp có đúng một khoảng cách. Nếu tổng bị thiếu hoặc thừa trên một cây nhỏ, có thể có cặp bị bỏ quên hoặc đếm lại ở nhiều mức.

Tính chất tổng chưa xác định được đúng từng \(K\), nên vẫn cần so các giá trị riêng với BFS.

### 17.7. Giữ ca sai nhỏ để tái hiện

Khi tự sinh cây ngẫu nhiên nhỏ và phát hiện khác biệt:

- Giữ toàn bộ cạnh và thao tác.
- Ghi truy vấn đầu tiên sai hoặc giá trị \(K\) gây sai.
- Quan sát centroid được chọn, các thành phần con và các bản ghi khoảng cách.
- Với bài đếm cặp, kiểm tra nhánh nào đã được đưa vào freq trước thời điểm hỏi.

Một lỗi thứ tự gộp thường lộ rõ trên một cây năm đỉnh hơn là trên một log dài của cây lớn.

## 18. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Phân rã rất sâu, quá thời gian | Centroid có được chọn theo \(S\) của thành phần hiện tại và xét phần phía cha không? |
| Một số đỉnh không có dữ liệu đường | Có duyệt đủ mọi thành phần con sau khi loại centroid không? |
| Khoảng cách nhỏ bất thường | Có dùng độ sâu cây centroid thay khoảng cách cây gốc không? |
| Một đỉnh đã đánh dấu tự hỏi vẫn dương | Có cặp \((u,0)\) trong `paths[u]` và cập nhật chính centroid đó không? |
| Hỏi trước cập nhật in số rất lớn | Có chuyển trạng thái không có best hữu hạn thành \(-1\) không? |
| Đánh dấu lại làm sai kết quả | Ngữ nghĩa có phải idempotent, và cấu trúc lưu có giữ bản sao không cần thiết không? |
| Bỏ đánh dấu xong mất luôn các đỉnh khác | Có xóa mọi khoảng cách bằng nhau trong multiset không? |
| Đếm cặp thừa ở cây có nhánh dài | Có chèn nhánh vào freq trước khi hỏi xong chính nhánh đó không? |
| Thiếu cặp có một đầu là centroid | Có `freq[0] = 1` không? |
| Số cặp bị giảm một nửa | Thuật toán đã đếm không thứ tự nhưng còn chia \(2\) ở cuối không? |
| Sai khi chuyển từ centroid này sang centroid khác | Các ô freq đã dùng có được đặt lại, cha tạm có được gán lại không? |
| Runtime Error trên cây đường | Helper còn dùng DFS đệ quy sâu không? |
| Time Limit Exceeded trên cây sao | Có reset mảng dài \(n\) ở mỗi thành phần nhỏ không? |
| Memory Limit Exceeded | Có tính capacity và các vector đường của mọi đỉnh, hay chỉ tính số cặp logic không? |
| Sai khi đổi sang cạnh âm | Chứng minh cận trên khoảng cách qua centroid và quy tắc cắt độ sâu có còn đúng không? |

Tách việc kiểm tra thành ba lớp:

1. Phân rã có thật sự cân bằng và chia đúng thành phần không?
2. Dữ liệu tại mỗi centroid có đúng nghĩa không?
3. Công thức gộp hoặc trả lời có đúng với dữ liệu đó không?

Một cây phân rã đúng chưa bảo đảm ứng dụng đúng. Ví dụ dùng cùng nhánh sai trong đếm cặp là lỗi lớp thứ ba, không phải lỗi chọn centroid.

Ngược lại, một công thức truy vấn min đúng không cứu được danh sách khoảng cách đã bị tính xuyên qua các centroid loại sai.

## 19. Bài tập tự luyện

### Bài 1 — Kiểm tra một ứng viên centroid

Một thành phần có \(S=9\) đỉnh. Theo một gốc tạm, đỉnh \(u\) có:

~~~text
subtree[u] = 7
Kích thước hai cây con: 4 và 2
~~~

1. Phần phía cha có bao nhiêu đỉnh?
2. Phần lớn nhất sau khi bỏ \(u\) có kích thước bao nhiêu?
3. \(u\) có là centroid không?

Một trường hợp khác có \(S=10\), `subtree[u] = 2`, chỉ một cây con kích thước \(1\).

4. \(u\) có là centroid không?
5. Vì sao chỉ kiểm tra cây con sẽ sai?

### Bài 2 — Tính cân bằng

Một đỉnh tham gia các thành phần trên đường phân rã có kích thước không vượt:

~~~text
64, 32, 16, 8, 4, 2, 1
~~~

1. Có tối đa bao nhiêu mức trong dãy này?
2. Vì sao một cây gốc dạng đường vẫn có phân rã centroid nông?
3. Có phải mọi DFS helper trên cây gốc cũng tự có độ sâu logarit không?

### Bài 3 — Khoảng cách gần nhất

Dùng cây bảy đỉnh ở mục 8. Chỉ đỉnh \(4\) được đánh dấu.

1. Các giá trị best được cập nhật ở centroid nào theo cách phân rã đã nêu?
2. Hỏi tại \(3\), ứng viên qua \(0\) và qua \(1\) là bao nhiêu?
3. Vì sao một ứng viên lớn hơn đường thật không làm sai phép min?
4. Hỏi tại \(5\) cho kết quả bao nhiêu?

### Bài 4 — Hỏi rồi gộp theo nhánh

Đang xử lý centroid \(c\), \(K=3\). Freq từ centroid và các nhánh trước:

~~~text
freq[0] = 1
freq[1] = 1
freq[2] = 2
Các ô khác bằng 0
~~~

Nhánh hiện tại có các độ sâu:

~~~text
[1,2]
~~~

1. Nhánh đóng góp bao nhiêu cặp khi hỏi đúng trước khi gộp?
2. Freq sau khi chèn cả nhánh là gì?
3. Nếu chèn độ sâu \(1\) trước khi hỏi độ sâu \(2\), có thể đếm thừa cặp nào về mặt cấu trúc?

### Bài 5 — Xóa một đóng góp

Một centroid có multiset khoảng cách:

~~~text
{1,1,3}
~~~

Tắt một đỉnh đóng góp một giá trị \(1\).

1. Multiset đúng sau thao tác là gì?
2. Giá trị nhỏ nhất còn lại là bao nhiêu?
3. Dùng `erase(1)` thay cho xóa iterator có thể gây sai thế nào?

### Bài 6 — Đếm cặp

Cây đường năm đỉnh:

~~~text
0 -- 1 -- 2 -- 3 -- 4
~~~

1. Có bao nhiêu cặp đỉnh phân biệt cách nhau \(1,2,3,4\) cạnh?
2. Có bao nhiêu cặp cách nhau \(0\) cạnh theo định nghĩa của bài?
3. Tổng số cặp ở mọi độ dài dương là bao nhiêu?
4. Có cần chia đáp án cho \(2\) khi dùng quy tắc các nhánh trước và sau không?

### Bài 7 — Thời gian và bộ nhớ

Với truy vấn gần nhất:

1. Nếu tính mỗi khoảng cách tới centroid bằng một LCA \(O(\log n)\), mỗi thao tác có cận gì?
2. Nếu lưu sẵn `paths`, mỗi thao tác còn cận gì?
3. Với \(n=200\,000\), cận thô \(18\) bản ghi mỗi đỉnh, mỗi bản ghi \(8\) byte, dữ liệu thô là bao nhiêu?
4. Vì sao con số đó chưa phải tổng bộ nhớ?
5. Trong bài đếm cặp, vì sao reset \(K+1\) ô cho mọi centroid có thể làm hỏng cận \(O(n\log n)\)?

### Bài 8 — Trọng số âm

Có hai đỉnh \(0,1\), cạnh trọng số \(-1\). Chọn \(1\) làm centroid đầu, đánh dấu \(0\), rồi hỏi khoảng cách đường đơn từ \(0\) tới chính nó.

1. Khoảng cách đường rỗng thật bằng bao nhiêu?
2. Ứng viên đi qua centroid \(1\) theo công thức tổng hai khoảng cách bằng bao nhiêu?
3. Bất đẳng thức nào của chứng minh truy vấn gần nhất không còn dùng được như trong cây không trọng số?
4. Có nên áp nguyên chương trình chỉ bằng cách đổi `int` sang `long long` không?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Phần phía cha:

\[
9-7=2.
\]

Phần lớn nhất:

\[
\max(2,4,2)=4.
\]

Vì \(4\le9/2\), \(u\) là centroid.

Trong trường hợp \(S=10\), phần phía cha có \(10-2=8\) đỉnh, vượt \(10/2=5\). Đỉnh \(u\) không là centroid dù cây con duy nhất chỉ có kích thước \(1\).

### Bài 2

Có tối đa \(7\) mức trong dãy đã cho.

Tính cân bằng phụ thuộc kích thước phần sau khi bỏ centroid, không phụ thuộc độ cao cây gốc theo một gốc DFS. Vì vậy, cây đường vẫn được chia gần đôi.

Helper DFS trên cây gốc không tự có độ sâu logarit. Nếu viết đệ quy theo từng cạnh của đường, độ sâu vẫn có thể là \(n\). Cần stack lặp hoặc cách triển khai phù hợp.

### Bài 3

Theo phân rã đang xét:

~~~text
best[0] = 2
best[1] = 1
best[4] = 0
~~~

Hỏi tại \(3\):

- Qua \(0\): \(2+2=4\).
- Qua \(1\): \(1+1=2\).

Ứng viên qua \(0\) là một cận trên, không thấp giả. Có centroid \(1\) nằm trên đường thật \(3\to4\), tạo ứng viên chính xác. Min bằng \(2\).

Hỏi tại \(5\) được \(4\), qua centroid chung \(0\).

### Bài 4

Với độ sâu \(1\), cần đầu còn lại ở độ sâu \(2\): có \(2\) lựa chọn.

Với độ sâu \(2\), cần đầu còn lại ở độ sâu \(1\): có \(1\) lựa chọn.

Tổng đóng góp \(3\) cặp.

Sau khi chèn:

~~~text
freq[0] = 1
freq[1] = 2
freq[2] = 3
~~~

Nếu chèn độ sâu \(1\) trước khi hỏi độ sâu \(2\), đầu ở độ sâu \(2\) có thể ghép với một đỉnh của chính nhánh hiện tại. Tổng hai độ sâu giả sử đi qua centroid, trong khi đường thật giữa hai đỉnh cùng nhánh không qua đó.

### Bài 5

Multiset còn:

~~~text
{1,3}
~~~

Giá trị nhỏ nhất vẫn là \(1\).

Xóa theo giá trị `erase(1)` bỏ cả hai bản sao \(1\), làm min thành \(3\) và mất đóng góp của một đỉnh vẫn hoạt động.

### Bài 6

Các số cặp:

~~~text
K=1: 4
K=2: 3
K=3: 2
K=4: 1
K=0: 0
~~~

Tổng \(4+3+2+1=10=\binom52\).

Cách hỏi nhánh hiện tại với các nhánh đã xét đếm mỗi cặp không thứ tự đúng một lần. Không chia thêm cho \(2\).

### Bài 7

Có \(O(\log n)\) centroid tổ tiên, mỗi khoảng cách tính bằng LCA \(O(\log n)\), nên mỗi thao tác có thể là \(O(\log^2 n)\).

Lưu sẵn khoảng cách giúp mỗi thao tác thành \(O(\log n)\).

Dữ liệu thô theo cận:

\[
200\,000\cdot18\cdot8
=
28\,800\,000\text{ byte}.
\]

Còn các đối tượng vector, capacity dư, danh sách kề, mảng phụ, stack và chi phí cấp phát.

Với \(n\) centroid, reset cả \(K+1\) ô ở mỗi bước có thể tốn \(O(nK)\). Dùng danh sách ô đã chạm để công việc reset đi cùng số bản ghi thực sự xử lý.

### Bài 8

Đường rỗng từ \(0\) tới \(0\) có tổng \(0\).

Ứng viên qua centroid \(1\):

\[
\operatorname{dist}(0,1)+\operatorname{dist}(1,0)
=-1-1=-2.
\]

Nó nhỏ hơn tổng đường đơn thật. Lập luận “đi vòng qua centroid không thể ngắn hơn đường đơn” không còn đúng với cạnh âm.

Đổi kiểu số không sửa được lỗi chứng minh. Cần mô hình và dữ liệu khác phù hợp, hoặc giữ giả thiết trọng số không âm như ứng dụng đã phân tích.

## 21. Quy trình áp dụng centroid decomposition

1. **Xác định cây và đại lượng:** khoảng cách, số cặp, truy vấn động hay một công việc khác?
2. **Kiểm tra có thể tách qua một đỉnh không:** đường nào đi qua centroid, đường nào còn nằm trọn một nhánh?
3. **Tìm centroid của thành phần hiện tại:** tính kích thước theo \(S\), kể cả phần phía cha.
4. **Giữ danh sách kề bất biến:** dùng cờ loại để giới hạn các lượt duyệt.
5. **Xử lý dữ liệu trước khi đi sâu:** lưu khoảng cách hoặc đếm các đường gắn với centroid đang xét.
6. **Chứng minh mỗi trường hợp được bao phủ:** tổ tiên chung centroid cho truy vấn gần nhất, điểm tách đầu tiên cho cặp đường.
7. **Tránh gộp nhánh quá sớm:** với đếm cặp, hỏi toàn nhánh rồi mới chèn.
8. **Giữ khoảng cách theo cây gốc:** không dùng số mức trong cây phân rã.
9. **Chọn dữ liệu theo cập nhật:** min đủ cho chỉ thêm; bỏ đánh dấu cần giữ các đóng góp còn lại.
10. **Tính cả helper và reset:** cân bằng không cứu được DFS sâu hoặc vòng quét toàn cục thừa.
11. **Chọn kiểu số:** khoảng cách không trọng số vừa `int` theo cận; tổng số cặp thường cần `long long`.
12. **Tính đủ bộ nhớ danh sách tổ tiên và capacity.**
13. **Đối chiếu nhỏ bằng BFS:** kiểm tra khoảng cách thật, số cặp và cả tính cân bằng.
14. **Không mở rộng trọng số hoặc cập nhật cấu trúc thiếu chứng minh.**

Centroid decomposition tạo một hệ các thành phần cân bằng, giúp mỗi đỉnh chỉ tham gia số mức logarit. Để biến cấu trúc đó thành lời giải, cần gắn đúng dữ liệu với centroid và xử lý đúng ranh giới giữa các nhánh; chính phần này quyết định tính đúng của truy vấn gần nhất hoặc phép đếm đường đi.
