# Kiểm tra cây dây, cây sao và độ sâu lớn

## 1. Hai dạng cây đơn giản nhưng bắt được nhiều lỗi

Một lời giải thuật toán trên cây có thể chạy đúng ví dụ và nhiều cây ngẫu nhiên nhỏ, nhưng vẫn sai hoặc vượt giới hạn trên:

- **Cây dây:** các đỉnh nối thành một đường dài.
- **Cây sao:** một đỉnh nối với mọi đỉnh còn lại.
- **Cây có một nhánh rất sâu và nhiều nhánh phụ.**

Các dạng này kiểm tra những rủi ro khác nhau:

- Cây dây tạo độ sâu \(n-1\), làm lộ DFS đệ quy quá sâu và truy vấn đi từng cha.
- Cây sao tạo một đỉnh bậc \(n-1\), làm lộ vòng xử lý bậc hai theo số con hoặc khởi tạo thừa cho mỗi nhánh.
- Cây nhiều nhánh sâu kiểm tra tương tác giữa các phần, vốn có thể bị che trên một đường đơn.

Mục tiêu không chỉ là “chạy với \(n\) lớn”. Một ca kiểm thử hữu ích cần có:

1. Một cấu trúc rõ ràng.
2. Một lỗi hoặc giới hạn cụ thể mà nó nhắm tới.
3. Một đáp án hoặc tính chất để đối chiếu.
4. Cách tái hiện ổn định khi có sai khác.

Bài học tập trung vào cây vô hướng không trọng số. Các công thức được dùng làm đáp án đối chiếu cho duyệt cây, kích thước cây con, tổ tiên, LCA và khoảng cách. Khi chuyển sang bài có trọng số hoặc quy tắc khác, phải điều chỉnh phần đáp án tương ứng.

## 2. Chốt quy ước trước khi kiểm thử

### 2.1. Đỉnh, gốc và khoảng cách

Dùng đỉnh từ \(0\) đến \(n-1\), với \(n\ge1\).

Cây có gốc \(r\):

- `depth[r] = 0`.
- Độ sâu là số cạnh từ gốc tới đỉnh.
- Kích thước cây con tính cả chính đỉnh đó.
- Tổ tiên thứ \(0\) là chính đỉnh hỏi.
- Tổ tiên quá độ sâu không tồn tại, biểu diễn bằng \(-1\).
- LCA tính một đỉnh là tổ tiên của chính nó.
- Khoảng cách là số cạnh, không phải số đỉnh trên đường.

Cùng một cây vô hướng có thể được kiểm tra với nhiều gốc. Khoảng cách không đổi, nhưng cha, độ sâu, cây con và LCA có thể đổi.

### 2.2. Cây hợp lệ phải được bảo đảm

Một bộ sinh không hợp lệ có thể làm chương trình lỗi vì dữ liệu ngoài miền đề, thay vì làm lộ lỗi trong miền bài toán thật.

Với cây vô hướng đơn:

- Có đúng \(n-1\) cạnh.
- Mọi đầu mút trong \([0,n-1]\).
- Không có khuyên.
- Không có cạnh song song.
- Mọi đỉnh liên thông.

Chỉ kiểm tra số cạnh \(n-1\) chưa đủ. Một tam giác cộng một đỉnh cô lập có \(4\) đỉnh, \(3\) cạnh, nhưng không là cây.

Có thể kiểm tra kết nối bằng BFS/DFS. Hoặc dùng DSU: mỗi cạnh của một cây phải hợp nhất hai tập khác nhau, và cuối cùng còn một tập.

### 2.3. Đầu mút dòng cạnh không phải chiều cha-con

Một cạnh \(u-v\) vẫn là cạnh vô hướng dù dòng đầu vào viết:

~~~text
u v
~~~

hay:

~~~text
v u
~~~

Không giả định số nhỏ là cha, hoặc đầu mút thứ nhất là cha.

Khi xây danh sách kề, thêm cả hai chiều. Khi kiểm tra tính hợp lệ theo danh sách cạnh đầu vào, chỉ đếm mỗi dòng là một cạnh, không đếm hai bản ghi kề thành hai cạnh khác nhau.

## 3. Cây dây: kiểm tra độ sâu và trường hợp xấu của đi cha

### 3.1. Cách tạo

Cây dây chuẩn:

~~~text
0 -- 1 -- 2 -- ... -- (n - 1)
~~~

Các cạnh:

\[
(i-1,i),\qquad 1\le i<n.
\]

Có thể sinh trong \(O(n)\), không cần dữ liệu ngẫu nhiên.

Với \(n=1\), không có cạnh. Với \(n=2\), cây dây cũng đồng thời là cây sao; cần \(n\ge3\) để phân biệt rõ hai hình dạng.

### 3.2. Gốc ở đầu dây

Chọn \(r=0\):

\[
\operatorname{depth}[v]=v.
\]

Với \(v>0\), cha là \(v-1\). Kích thước cây con:

\[
\operatorname{subtree}[v]=n-v.
\]

Tổ tiên thứ \(k\):

\[
A(v,k)=
\begin{cases}
v-k,&0\le k\le v,\\
-1,&k>v.
\end{cases}
\]

LCA:

\[
\operatorname{LCA}(u,v)=\min(u,v).
\]

Khoảng cách:

\[
\operatorname{dist}(u,v)=|u-v|.
\]

Đây là các công thức trực tiếp để kiểm tra kết quả mà không cần một bộ giải tối ưu thứ hai.

### 3.3. Gốc ở vị trí bất kỳ

Chọn gốc \(r\), vẫn giữ nhãn theo thứ tự trên dây.

Độ sâu:

\[
\operatorname{depth}[v]=|v-r|.
\]

Cha:

- \(v<r\): cha là \(v+1\).
- \(v>r\): cha là \(v-1\).
- \(v=r\): không có cha thật.

Kích thước cây con:

\[
\operatorname{subtree}[v]=
\begin{cases}
v+1,&v<r,\\
n,&v=r,\\
n-v,&v>r.
\end{cases}
\]

LCA là trung vị của ba số \(u,v,r\), tức giá trị đứng giữa khi sắp ba số đó.

Ví dụ dây \(0-1-2-3-4\), gốc \(3\):

~~~text
LCA(0,2) = 2
LCA(0,4) = 3
LCA(3,4) = 3
~~~

Công thức khoảng cách \(|u-v|\) không phụ thuộc gốc.

### 3.4. Các lỗi cây dây thường làm lộ

**DFS đệ quy quá sâu.** Một lời gọi cho mỗi đỉnh có thể tạo \(n\) frame lồng nhau. Thuật toán \(O(n)\) vẫn có thể Runtime Error do giới hạn stack.

**Truy vấn tổ tiên bằng đi từng cha.** Nếu mỗi truy vấn từ cuối dây đi lên gần \(n\) bước, tổng có thể là \(O(nq)\).

**Bảng nhảy thiếu mức.** Thử độ sâu và số bước quanh \(2^j\), đặc biệt \(2^j-1,2^j,2^j+1\).

**Xử lý cây con sai thứ tự.** Tại mỗi đỉnh của dây, chỉ có một con theo gốc đầu mút. Cộng trước khi con hoàn tất có thể làm nhiều kích thước đều sai.

**Tràn tổng.** Một khoảng cách không quá \(n-1\) có thể vừa `int`, nhưng cộng nhiều khoảng cách có thể vượt miền 32 bit.

### 3.5. Cây dây không kiểm tra được mọi thứ

Nếu gốc ở đầu dây, mọi cặp đỉnh đều có quan hệ tổ tiên. Một hàm LCA có thể luôn trả sau bước cân bằng mà không đi vào phần xử lý hai nhánh.

Vì vậy, chỉ qua cây dây chưa chứng minh vòng nâng đồng thời của LCA đúng.

Tương tự, mỗi đỉnh có tối đa một con nên cây dây không kiểm tra đầy đủ phép gộp nhiều con hoặc xử lý bậc lớn.

## 4. Cây sao: kiểm tra bậc lớn và nhiều nhánh

### 4.1. Cách tạo

Chọn tâm \(h=0\):

\[
(0,v),\qquad1\le v<n.
\]

Với \(n\ge3\):

- Tâm có bậc \(n-1\).
- Mỗi lá có bậc \(1\).
- Đường giữa hai lá khác nhau đi qua tâm.

Cây sao có độ sâu nhỏ nếu gốc là tâm, nhưng vẫn có thể làm một cài đặt chậm do xử lý quá nhiều việc lặp tại đỉnh bậc lớn.

### 4.2. Gốc ở tâm

Với gốc \(0\):

- `depth[0] = 0`.
- Mỗi lá có độ sâu \(1\), cha là \(0\).
- `subtree[0] = n`.
- Mỗi lá có cây con kích thước \(1\).

LCA:

\[
\operatorname{LCA}(a,b)=0
\]

với hai lá khác nhau, còn \(\operatorname{LCA}(a,a)=a\).

Khoảng cách:

- Một đỉnh với chính nó: \(0\).
- Tâm với một lá: \(1\).
- Hai lá khác nhau: \(2\).

Tổ tiên của một lá chỉ có chính nó ở bước \(0\) và tâm ở bước \(1\). Bước \(2\) trở lên không tồn tại.

### 4.3. Gốc ở một lá

Chọn gốc \(r\ne0\).

Khi có các lá khác ngoài \(r\):

- Gốc \(r\) có độ sâu \(0\).
- Tâm \(0\) có độ sâu \(1\), cha là \(r\).
- Các lá khác có độ sâu \(2\), cha là \(0\).

Kích thước cây con:

\[
\operatorname{subtree}[r]=n,
\]

\[
\operatorname{subtree}[0]=n-1,
\]

và mọi lá khác có kích thước \(1\).

LCA của hai lá khác gốc vẫn là tâm. LCA của gốc với mọi đỉnh là gốc.

Đổi gốc sang lá giúp kiểm tra chương trình có thực sự dựa vào gốc đầu vào, thay vì mặc định tâm hoặc đỉnh \(0\) luôn là gốc.

### 4.4. Các lỗi cây sao thường làm lộ

**Ghi đè thay vì cộng các con.** Một phép DP chỉ giữ kết quả của con cuối cùng dễ sai khi gốc có nhiều con.

**Quét lại danh sách kề từ đầu.** DFS lặp không giữ chỉ số cạnh kế tiếp có thể mỗi lần quay về tâm lại quét từ lá đầu, tạo:

\[
1+2+\cdots+(n-1)=O(n^2)
\]

lượt kiểm tra.

**Tính đóng góp “mọi con trừ một” bằng vòng lặp lồng nhau.** Với mỗi con lại quét các con khác ở tâm, tổng có thể là \(O(\deg(0)^2)\).

**Khởi tạo mảng toàn cục cho từng nhánh.** Nếu có \(n-1\) nhánh đơn và mỗi nhánh reset \(n\) ô, chi phí thành \(O(n^2)\).

**Xử lý sai hai nhánh khác nhau.** LCA, khoảng cách giữa lá và các công thức đổi gốc được kiểm tra trực tiếp bằng đáp án đơn giản.

### 4.5. Cây sao không thay thế cây sâu

Với gốc ở tâm, độ sâu chỉ bằng \(1\). Một DFS đệ quy có thể chạy tốt trên cây sao dù sẽ vượt stack trên dây dài.

Các truy vấn tổ tiên ở cây sao cũng không làm lộ đầy đủ lỗi ở bit cao của bảng nhảy. Cần dùng cả hai hình dạng.

## 5. Bổ sung các dạng cây để tránh khoảng trống kiểm thử

### 5.1. Cây chổi

Tạo một dây dài rồi gắn nhiều lá vào một đầu dây.

Ví dụ:

~~~text
0 -- 1 -- 2 -- 3
               |\
               4 5
               |
        các lá khác gắn trực tiếp tại 3
~~~

Ý chính là tâm chùm lá kề trực tiếp với từng lá; hình vẽ chỉ minh họa, danh sách cạnh phải thể hiện rõ các cạnh đó.

Cây chổi đồng thời có:

- Một đoạn sâu.
- Một đỉnh bậc lớn.
- Nhiều đường giữa nhánh sâu và các lá.

Nó kiểm tra sự tương tác mà một dây đơn hoặc sao đơn có thể không có.

### 5.2. Hai tâm sao nối nhau

Nối \(0-1\), gắn một phần lá vào \(0\), phần còn lại vào \(1\).

Hai lá cùng phía có khoảng cách \(2\), khác phía có khoảng cách \(3\).

Cây này kiểm tra các phép gộp qua một cạnh phân chia hai vùng nhiều con, trong khi độ sâu vẫn tương đối nhỏ.

### 5.3. Cây nhị phân tương đối cân bằng

Với nhãn \(v=1,\ldots,n-1\), nối:

\[
\left(\left\lfloor\frac{v-1}{2}\right\rfloor,v\right).
\]

Nó có nhiều nhánh ở nhiều mức, phù hợp để kiểm tra:

- LCA cần nâng đồng thời nhiều mức.
- DP gộp con ở các độ sâu khác nhau.
- Các truy vấn đường đi qua những tổ tiên trong, không chỉ gốc.

Cây cân bằng không thay thế ca độ sâu lớn; nó bổ sung kiểm tra logic phân nhánh.

### 5.4. Cây ngẫu nhiên có kiểm soát

Một cách đơn giản: với mỗi đỉnh mới \(v\), nối nó với một đỉnh ngẫu nhiên trong \([0,v-1]\).

Cách này luôn tạo cây, vì mỗi đỉnh mới được gắn bằng đúng một cạnh vào phần đã liên thông.

Nó không sinh đồng đều mọi cây gán nhãn. Nếu cần phân bố đồng đều, phải dùng phương pháp phù hợp riêng. Với mục tiêu đối chiếu lỗi, điều quan trọng là tính hợp lệ, seed tái hiện và sự bổ sung cho các ca cấu trúc xấu.

Chỉ chạy cây ngẫu nhiên rồi hy vọng gặp một dây dài gần \(n\) không phải kế hoạch kiểm thử đáng tin cậy. Hãy tạo cây dây và sao một cách tường minh.

## 6. Một định dạng thử nghiệm thống nhất

Để minh họa bộ sinh và bộ đối chiếu, dùng bài kiểm tra sau:

~~~text
n q root
n - 1 dòng cạnh u v
q dòng truy vấn
~~~

Các loại truy vấn:

- `K v k`: tổ tiên cách \(v\) đúng \(k\) cạnh; không có thì in \(-1\).
- `L u v`: LCA theo gốc `root`.
- `D u v`: khoảng cách theo số cạnh.
- `S v`: kích thước cây con của \(v\), tính cả \(v\).

Bài demo dùng \(0\le k\le10^{18}\), đỉnh từ \(0\) đến \(n-1\).

Đây là một hợp đồng thử nghiệm cụ thể, không phải định dạng chung của mọi bài trên cây. Khi áp dụng vào đề thật, đổi bộ sinh và bộ đối chiếu theo đúng thao tác, chỉ số và đầu ra của đề.

Nếu lời giải chỉ xử lý một trong các loại truy vấn, có thể giữ các ca cấu trúc tương ứng rồi đổi phần in truy vấn. Không đưa thao tác không thuộc định dạng của lời giải rồi xem lỗi đọc đầu vào là lỗi thuật toán.

## 7. Bộ sinh C++17 cho nhiều hình dạng cây

### 7.1. Tham số

Chương trình nhận sáu tham số:

~~~text
SHAPE n q root seed relabel
~~~

Trong đó:

- `SHAPE`: `PATH`, `STAR`, `BROOM`, `DOUBLESTAR`, `BALANCED` hoặc `RANDOM`.
- \(1\le n\le200\,000\).
- \(0\le q\le200\,000\).
- `root`: mã gốc trong cây chuẩn trước khi đổi nhãn, từ \(0\) đến \(n-1\).
- `seed`: hạt giống số nguyên không âm.
- `relabel`: \(0\) giữ nhãn chuẩn, \(1\) hoán vị nhãn.

Ví dụ bộ tham số:

~~~text
PATH 200000 200000 0 12345 0
STAR 200000 200000 1 12345 1
BROOM 200000 200000 0 67890 1
BALANCED 127 128 0 42 1
RANDOM 50 128 17 2025 1
~~~

Dòng thứ hai dùng gốc là lá \(1\) của cây sao chuẩn, rồi hoán vị mọi nhãn nhất quán.

Bộ sinh in dữ liệu bài demo ra đầu ra chuẩn. Khi sử dụng thực tế, lưu đầu vào đã sinh theo công cụ của môi trường đang dùng để có thể chạy lại đúng ca đó.

### 7.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <random>
#include <string>
#include <utility>
#include <vector>
using namespace std;

int main(int argc, char** argv) {
    if (argc != 7) {
        cerr << "Usage: gen_tree SHAPE n q root seed relabel\n";
        return 1;
    }

    // Giả sử các tham số số có cú pháp số nguyên hợp lệ.
    string shape = argv[1];
    int n = stoi(argv[2]);
    int q = stoi(argv[3]);
    int root = stoi(argv[4]);
    uint64_t seed = stoull(argv[5]);
    int relabel = stoi(argv[6]);

    if (n < 1 || n > 200000 || q < 0 || q > 200000 ||
        root < 0 || root >= n || (relabel != 0 && relabel != 1)) {
        cerr << "Parameters are out of range\n";
        return 1;
    }

    mt19937_64 rng(seed);
    vector<pair<int, int>> edges;
    edges.reserve(n - 1);

    if (shape == "PATH") {
        for (int v = 1; v < n; ++v) {
            edges.push_back({v - 1, v});
        }
    } else if (shape == "STAR") {
        for (int v = 1; v < n; ++v) {
            edges.push_back({0, v});
        }
    } else if (shape == "BROOM") {
        int handle = max(1, n / 2);

        for (int v = 1; v < handle; ++v) {
            edges.push_back({v - 1, v});
        }
        for (int v = handle; v < n; ++v) {
            edges.push_back({handle - 1, v});
        }
    } else if (shape == "DOUBLESTAR") {
        if (n >= 2) {
            edges.push_back({0, 1});
        }
        for (int v = 2; v < n; ++v) {
            int hub = (v % 2 == 0 ? 0 : 1);
            edges.push_back({hub, v});
        }
    } else if (shape == "BALANCED") {
        for (int v = 1; v < n; ++v) {
            edges.push_back({(v - 1) / 2, v});
        }
    } else if (shape == "RANDOM") {
        for (int v = 1; v < n; ++v) {
            uniform_int_distribution<int> choose_parent(0, v - 1);
            edges.push_back({choose_parent(rng), v});
        }
    } else {
        cerr << "Unknown shape\n";
        return 1;
    }

    vector<int> label(n);
    iota(label.begin(), label.end(), 0);
    if (relabel == 1) {
        shuffle(label.begin(), label.end(), rng);
    }

    vector<pair<int, int>> output_edges;
    output_edges.reserve(edges.size());

    for (auto [u, v] : edges) {
        u = label[u];
        v = label[v];
        if (rng() & 1ULL) {
            swap(u, v);
        }
        output_edges.push_back({u, v});
    }
    shuffle(output_edges.begin(), output_edges.end(), rng);

    cout << n << ' ' << q << ' ' << label[root] << '\n';
    for (auto [u, v] : output_edges) {
        cout << u << ' ' << v << '\n';
    }

    uniform_int_distribution<int> choose_vertex(0, n - 1);

    for (int t = 0; t < q; ++t) {
        int a = choose_vertex(rng);
        int b = choose_vertex(rng);

        switch (t % 16) {
            case 0:
                cout << "K " << label[root] << " 0\n";
                break;
            case 1:
                cout << "K " << label[root] << " 1\n";
                break;
            case 2:
                cout << "L " << label[a] << ' ' << label[a] << '\n';
                break;
            case 3:
                cout << "D " << label[0] << ' '
                     << label[n - 1] << '\n';
                break;
            case 4:
                cout << "S " << label[root] << '\n';
                break;
            case 5:
                cout << "K " << label[b]
                     << " 1000000000000000000\n";
                break;
            case 6:
                cout << "L " << label[a] << ' ' << label[b] << '\n';
                break;
            case 7:
                cout << "D " << label[a] << ' ' << label[b] << '\n';
                break;
            case 8:
                cout << "S " << label[a] << '\n';
                break;
            case 9:
                cout << "K " << label[a] << " 1\n";
                break;
            case 10:
                cout << "L " << label[root] << ' ' << label[b] << '\n';
                break;
            case 11:
                cout << "D " << label[root] << ' ' << label[a] << '\n';
                break;
            case 12:
                cout << "S " << label[b] << '\n';
                break;
            case 13:
                cout << "D " << label[min(1, n - 1)] << ' '
                     << label[n - 1] << '\n';
                break;
            case 14:
                cout << "K " << label[a] << ' ' << n - 1 << '\n';
                break;
            case 15:
                cout << "K " << label[a] << " 0\n";
                break;
        }
    }

    return 0;
}
~~~

### 7.3. Bộ sinh bảo toàn điều gì?

Mọi hình dạng được tạo đều có \(n-1\) cạnh và liên thông:

- Dây, sao và các dạng cố định có cấu trúc trực tiếp.
- Ở `RANDOM`, mỗi đỉnh mới chỉ nối với một đỉnh đã có.
- Hoán vị nhãn là một song ánh nên không đổi cấu trúc.
- Đảo thứ tự hai đầu không đổi cạnh vô hướng.
- Trộn thứ tự cạnh không làm mất hoặc thêm cạnh.

Các truy vấn được đổi nhãn cùng cây và gốc. Không hoán vị cạnh mà quên đổi mã trong truy vấn.

### 7.4. Bộ sinh này không bao phủ mọi điều kiện tự động

Mẫu truy vấn lặp sau \(16\) thao tác. Nếu \(q<16\), chỉ các trường hợp đầu được tạo. Muốn đủ các loại trong một ca nhỏ, chọn ít nhất \(16\) truy vấn hoặc viết ca tối thiểu riêng.

Nó có các trường hợp:

- Đỉnh với chính nó.
- Gốc và bước vượt gốc.
- Số bước rất lớn.
- Hai đầu dây chuẩn.
- Hai lá sao chuẩn khi đủ đỉnh.
- Truy vấn ngẫu nhiên.

Nó chưa bảo đảm chọn đúng mọi số bước quanh \(2^j\) ở mọi độ sâu. Các ca biên bit cần được bổ sung tường minh.

Không xem một bộ sinh tổng hợp là thay thế hoàn toàn các ca có đáp án đóng.

### 7.5. Seed và khả năng tái hiện

Giữ seed, thông số, mã bộ sinh và môi trường tạo dữ liệu. Cùng một bản bộ sinh và môi trường với cùng tham số cho phép tạo lại ca.

Các thư viện có thể triển khai `shuffle` hoặc phân phối số nguyên khác nhau dù cùng engine ngẫu nhiên. Nếu cần giữ một ca lỗi lâu dài, lưu chính đầu vào đã sinh, không chỉ lưu seed.

Một dòng “random test bị sai” không đủ để tái hiện; cần biết chính xác cây, gốc và truy vấn.

## 8. Lời giải chậm để đối chiếu cây nhỏ

### 8.1. Vì sao cần một bộ đối chiếu độc lập?

Một chương trình chạy xong mà không lỗi chưa chứng minh đáp án đúng.

Với bài demo, có thể dùng:

- BFS để tạo cha và độ sâu.
- Thứ tự đảo để tính cây con.
- Đi cha từng bước cho tổ tiên.
- Nâng hai đỉnh từng bước cho LCA.

Bản này không dùng binary lifting, nên có thể phát hiện sai số mức, công thức nhảy hoặc vòng nâng đồng thời của lời giải nhanh.

Chỉ dùng nó cho dữ liệu nhỏ, chẳng hạn \(n\le200\), \(q\le500\), khi muốn chạy nhiều lần đối chiếu. Trên dây lớn, đi cha từng bước có thể rất chậm.

### 8.2. Chương trình C++17

Chương trình đọc đúng định dạng ở mục 6 và in một đáp án cho mỗi truy vấn.

~~~cpp
#include <iostream>
#include <vector>
using namespace std;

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

    vector<int> parent(n, -1), depth(n, -1);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    depth[root] = 0;
    order.push_back(root);

    // Vector với chỉ số head đóng vai trò hàng đợi BFS.
    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];

        for (int v : adj[u]) {
            if (depth[v] != -1) {
                continue;
            }
            parent[v] = u;
            depth[v] = depth[u] + 1;
            order.push_back(v);
        }
    }

    vector<int> subtree(n, 1);
    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];
        if (u != root) {
            subtree[parent[u]] += subtree[u];
        }
    }

    auto slow_lca = [&](int u, int v) {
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
    };

    while (q--) {
        char type;
        cin >> type;

        if (type == 'K') {
            int v;
            long long k;
            cin >> v >> k;

            if (k < 0 || k > depth[v]) {
                cout << -1 << '\n';
            } else {
                while (k > 0) {
                    v = parent[v];
                    --k;
                }
                cout << v << '\n';
            }
        } else if (type == 'L') {
            int u, v;
            cin >> u >> v;
            cout << slow_lca(u, v) << '\n';
        } else if (type == 'D') {
            int u, v;
            cin >> u >> v;
            int c = slow_lca(u, v);
            cout << depth[u] + depth[v] - 2 * depth[c] << '\n';
        } else if (type == 'S') {
            int v;
            cin >> v;
            cout << subtree[v] << '\n';
        }
    }

    return 0;
}
~~~

Bản chậm vẫn kiểm tra \(k\) quá độ sâu trước khi lặp, nên không cố chạy \(10^{18}\) lần.

Đầu vào được giả sử là cây liên thông hợp lệ. Nếu dùng bộ kiểm tra tính hợp lệ riêng, làm việc đó trước khi đối chiếu hai chương trình.

### 8.3. Cách đối chiếu

Với một ca nhỏ:

1. Chạy lời giải nhanh trên đầu vào.
2. Chạy bản chậm trên cùng đầu vào.
3. So các giá trị đầu ra theo thứ tự truy vấn.
4. Nếu khác, giữ nguyên ca và truy vấn đầu tiên sai.
5. Dùng công thức dây hoặc sao để kiểm tra thêm nếu ca thuộc dạng đó.

Với bài demo, mọi đáp án là duy nhất nên có thể so giá trị trực tiếp. Khi so văn bản giữa các môi trường, chú ý khoảng trắng và kiểu xuống dòng; không coi khác biệt CRLF/LF là một lỗi thuật toán.

Nếu đề gốc cho phép in một cấu hình bất kỳ trong nhiều đáp án đúng, cần một bộ kiểm tra tính hợp lệ thay vì so cứng toàn bộ chuỗi.

### 8.4. Không để hai bản cùng dùng một giả định sai

Nếu cả bản nhanh và chậm cùng:

- Mặc định gốc bằng \(0\).
- Quên cạnh ngược.
- Hiểu số bước từ \(1\) thay vì \(0\).
- Trả gốc cho mọi tổ tiên quá sâu.

thì chúng có thể đồng ý mà vẫn sai hợp đồng bài.

Các ca đáp án đóng và việc đổi gốc, đổi nhãn là lớp đối chiếu bổ sung cần thiết.

## 9. Độ sâu lớn: phân biệt lỗi stack với thuật toán chậm

### 9.1. Một DFS tuyến tính vẫn có thể vượt stack

DFS đệ quy trên dây \(n\) đỉnh có thể tạo \(n\) lời gọi chưa kết thúc.

Giới hạn độ sâu an toàn phụ thuộc:

- Môi trường chạy và giới hạn ngăn xếp.
- Kích thước frame hàm.
- Các biến cục bộ.
- Cách biên dịch.

Không có một ngưỡng số đỉnh duy nhất đúng trên mọi máy. Việc chạy được dây \(10\,000\) đỉnh không chứng minh sẽ chạy được dây \(200\,000\) đỉnh ở hệ thống chấm.

Một lỗi truy cập bộ nhớ trên cây dây lớn cũng không tự chứng minh do stack. Vẫn phải kiểm tra chỉ số, mảng thiếu mức và các lỗi bộ nhớ khác.

### 9.2. Tạo ca chỉ nhằm vào độ sâu

Dùng:

- \(n\) sát giới hạn.
- Cây dây.
- Gốc ở một đầu.
- Chỉ một vài truy vấn đơn giản.

Ví dụ hỏi kích thước cây con gốc, hoặc một khoảng cách biết ngay bằng \(n-1\).

Nếu chương trình lỗi ngay trong tiền xử lý, nguyên nhân dễ khoanh vùng hơn so với một ca vừa có độ sâu lớn vừa có hàng trăm nghìn truy vấn đắt.

Sau khi tiền xử lý chạy đúng, mới tăng số truy vấn để đánh giá độ phức tạp.

### 9.3. Dùng duyệt lặp khi chỉ cần cha và thứ tự

Nếu bài cần:

- Cha.
- Độ sâu.
- Một thứ tự cha-trước-con.
- Tổng hoặc kích thước cây con.

thì BFS hoặc DFS lặp có thể tạo thứ tự trước, sau đó xử lý đảo để tính từ con lên cha. Bản chậm ở mục 8 đã làm theo cách này.

Không cần dùng đệ quy chỉ vì công thức DP được mô tả dưới dạng hàm gọi con.

### 9.4. Nếu cần đúng thời điểm vào và ra, dùng frame

Một stack chỉ chứa nhiều đỉnh chờ không tự lưu được thời điểm một đỉnh đã xét xong mọi con.

Cần mô phỏng vị trí tiếp tục trong danh sách kề:

~~~cpp
struct Frame {
    int u;
    size_t next;
};

vector<char> seen(n, false);
vector<int> preorder, postorder;
vector<Frame> st;
st.reserve(n);

seen[root] = true;
preorder.push_back(root);
st.push_back({root, 0});

while (!st.empty()) {
    int u = st.back().u;

    if (st.back().next == adj[u].size()) {
        postorder.push_back(u);
        st.pop_back();
        continue;
    }

    int v = adj[u][st.back().next];
    ++st.back().next;

    if (!seen[v]) {
        seen[v] = true;
        preorder.push_back(v);
        st.push_back({v, 0});
    }
}
~~~

Đoạn mã dùng dữ liệu `adj`, `n`, `root` đã có và cần `vector`. Nó ghi đúng thứ tự vào, ra của DFS theo cùng thứ tự hàng xóm.

Tăng chỉ số cạnh trước khi push con để lúc quay lại không quét lại từ đầu.

### 9.5. Không giữ tham chiếu frame qua lần vector cấp phát lại

Lỗi dễ xuất hiện khi sửa DFS:

~~~cpp
Frame& f = st.back();
st.push_back({v, 0});
++f.next;
~~~

`push_back` có thể cấp phát lại vùng dữ liệu của vector, làm `f` hết hiệu lực.

Cập nhật frame hiện tại trước khi push, hoặc lấy lại phần tử sau thao tác bằng một cách có chỉ số hợp lệ. `reserve` có thể giảm cấp phát lại nhưng không thay thế thiết kế thời gian sống đúng của tham chiếu.

### 9.6. Mảng cục bộ lớn cũng có thể làm tràn stack

Ngay cả khi không đệ quy, một mảng tĩnh cục bộ rất lớn trong hàm có thể chiếm nhiều ngăn xếp.

Ví dụ bảng hàng triệu ô đặt trong một biến mảng cục bộ cần được xem xét theo môi trường.

Các bộ đệm động của `vector` thường được cấp phát động; đối tượng vector cục bộ không đồng nghĩa toàn bộ phần tử nằm trên stack lời gọi. Nhưng dữ liệu đó vẫn tính vào tổng bộ nhớ chương trình.

Chuyển nơi lưu không làm một cấu trúc \(O(n^2)\) quá lớn trở nên phù hợp.

## 10. Đáp án đóng để kiểm tra nhiều thuật toán trên cây

### 10.1. Tổng khoảng cách từ một đỉnh trên dây

Dây chuẩn \(0-1-\cdots-(n-1)\), từ đỉnh \(v\):

\[
\sum_{u=0}^{n-1}\operatorname{dist}(u,v)
=
\frac{v(v+1)}2
+
\frac{(n-1-v)(n-v)}2.
\]

Vế đầu đếm các khoảng cách \(1,\ldots,v\) về bên trái. Vế sau đếm \(1,\ldots,n-1-v\) về bên phải.

Tại đầu dây:

\[
\sum_u\operatorname{dist}(0,u)=\frac{n(n-1)}2.
\]

Với \(n=200\,000\), giá trị là:

\[
19\,999\,900\,000,
\]

vượt số nguyên có dấu 32 bit.

### 10.2. Tổng khoảng cách từ tâm và lá sao

Với sao \(n\ge2\):

- Từ tâm:
  \[
  n-1.
  \]
- Từ một lá:
  \[
  1+2(n-2)=2n-3.
  \]

Đây là các đáp án đơn giản cho bài đổi gốc tính tổng khoảng cách.

Nếu mọi đỉnh đều nhận kết quả \(n-1\), có thể bước truyền từ cha sang con chưa phản ánh các đỉnh phía ngoài cây con.

### 10.3. Tổng khoảng cách của mọi cặp không thứ tự

Dây \(n\) đỉnh:

\[
\sum_{0\le u<v<n}\operatorname{dist}(u,v)
=
\frac{n(n^2-1)}6.
\]

Có thể suy ra bằng cách xét mỗi cạnh: cạnh giữa \(i-1,i\) ngăn hai phần kích thước \(i\) và \(n-i\), nên được dùng trong \(i(n-i)\) đường của các cặp đỉnh.

Sao \(n\) đỉnh:

\[
(n-1)+2\binom{n-1}{2}
=
(n-1)^2.
\]

Cả hai công thức cho \(0\) khi \(n=1\).

Tổng mọi cặp trên dây tăng cỡ \(n^3\), lớn hơn nhiều một khoảng cách riêng lẻ. Chọn kiểu theo đại lượng được cộng, không chỉ theo số đỉnh.

Với \(n\le200\,000\), `long long` đủ cho các công thức này. Phép nhân cũng phải được nâng kiểu từ đầu, chẳng hạn:

~~~cpp
long long total = 1LL * n * (1LL * n * n - 1) / 6;
~~~

Không viết `n * n` bằng `int` rồi mới gán sang kiểu rộng.

### 10.4. Số cặp cách nhau đúng \(K\)

Với hai đỉnh phân biệt, cặp không thứ tự:

**Dây \(n\) đỉnh:**

\[
\operatorname{count}(K)=n-K
\quad\text{khi }1\le K\le n-1.
\]

Ngoài miền đó, đáp án bằng \(0\).

**Sao \(n\) đỉnh:**

- \(K=1\): \(n-1\).
- \(K=2\): \(\binom{n-1}{2}\).
- Các \(K\) khác: \(0\).

Với \(n=1\), cả hai dạng đều không có cặp đỉnh phân biệt.

Các công thức này phù hợp để kiểm tra đếm đường, chia nhánh hoặc centroid decomposition. Nếu chương trình đếm cặp có thứ tự hoặc cho phép hai đầu bằng nhau, phải đổi công thức theo đúng định nghĩa.

### 10.5. Đường kính và số lá

Với khoảng cách theo số cạnh:

| Cấu trúc | Đường kính |
|---|---:|
| Một đỉnh | \(0\) |
| Hai đỉnh nối nhau | \(1\) |
| Dây \(n\) đỉnh | \(n-1\) |
| Sao \(n\ge3\) | \(2\) |

Theo định nghĩa lá là đỉnh bậc \(1\):

- Dây \(n\ge2\) có hai lá.
- Sao \(n\ge3\) có \(n-1\) lá.
- Một đỉnh đơn có bậc \(0\), cần theo quy ước đề nếu bài gọi nó là lá.

Trong cây có gốc, “không có con” khác với “bậc vô hướng bằng \(1\)” tại gốc. Một gốc đặt ở đầu dây có bậc \(1\) nhưng cây con của nó vẫn chứa toàn bộ cây.

### 10.6. Tổng kích thước các cây con

Với mọi cây có gốc:

\[
\sum_v\operatorname{subtree}[v]
=
n+\sum_v\operatorname{depth}[v].
\]

Mỗi đỉnh \(x\) được tính một lần trong cây con của chính nó và một lần trong cây con của mỗi tổ tiên thật. Tổng số lần là `depth[x] + 1`.

Suy ra:

- Dây gốc \(0\):
  \[
  \sum_v\operatorname{subtree}[v]=\frac{n(n+1)}2.
  \]
- Sao gốc ở tâm:
  \[
  \sum_v\operatorname{subtree}[v]=2n-1.
  \]

Đẳng thức tổng giúp phát hiện một số lỗi thiếu hoặc đếm lặp đóng góp. Nó chưa bảo đảm từng giá trị cây con đều đúng; vẫn kiểm tra thêm công thức từng đỉnh.

## 11. Kiểm thử biến đổi: giữ cấu trúc, đổi cách biểu diễn

### 11.1. Hoán vị nhãn đỉnh

Với một song ánh \(\pi\), đổi:

- Mỗi cạnh \(u-v\) thành \(\pi(u)-\pi(v)\).
- Gốc \(r\) thành \(\pi(r)\).
- Mọi đỉnh trong truy vấn theo cùng \(\pi\).

Kết quả:

- Khoảng cách và kích thước cây con giữ nguyên về giá trị số.
- Kết quả mã đỉnh của K, L phải đổi theo \(\pi\).
- \(-1\) không tồn tại giữ nguyên.

Không hoán vị cây nhưng quên hoán vị gốc. Khi ấy bài toán có gốc đã thay đổi, nên LCA và cây con có thể khác một cách hợp lệ.

Đổi nhãn đặc biệt hữu ích để phát hiện cài đặt giả định cha luôn có mã nhỏ hơn con.

### 11.2. Trộn thứ tự cạnh và đảo hai đầu

Giữ cây, gốc và truy vấn. Chỉ đổi thứ tự các dòng cạnh hoặc cách viết hai đầu.

Với các truy vấn demo có đáp án duy nhất, đầu ra phải giữ nguyên.

Các thuật toán chọn một cấu trúc phụ tùy theo thứ tự, như chọn centroid trong trường hợp có hai lựa chọn, có thể tạo dữ liệu nội bộ khác. Nhưng câu trả lời bài gốc vẫn phải đúng và không đổi.

### 11.3. Đổi thứ tự hai đỉnh trong truy vấn đối xứng

Phải có:

\[
\operatorname{LCA}(u,v)=\operatorname{LCA}(v,u),
\]

\[
\operatorname{dist}(u,v)=\operatorname{dist}(v,u).
\]

Không áp tính đối xứng cho truy vấn tổ tiên thứ \(k\), vốn chỉ có một đỉnh và hướng về gốc.

Nếu mở rộng sang đỉnh vị trí \(k\) trên đường, phải đổi vị trí tương ứng khi đảo hai đầu:

\[
P(u,v,k)=P(v,u,L-k),
\]

với \(L\) là số cạnh của đường.

### 11.4. Đổi gốc

Đổi gốc trên cùng một cây:

- Khoảng cách mọi cặp không đổi.
- Cây con của gốc mới phải có kích thước \(n\).
- Độ sâu gốc mới bằng \(0\).
- LCA và tổ tiên có thể đổi.

Không lấy việc LCA thay đổi sau đổi gốc làm lỗi. Hãy đối chiếu theo công thức gốc mới hoặc bộ giải chậm.

### 11.5. Thêm kiểm tra tính chất cùng với đối chiếu

Các điều kiện đơn giản:

- `L(u,u) = u`.
- `D(u,u) = 0`.
- `K(u,0) = u`.
- `K(root,1) = -1`.
- `S(root) = n`.
- \(1\le S(u)\le n\).
- Với đỉnh con \(v\), `depth[v] = depth[parent[v]] + 1`.
- Với mọi đỉnh:
  \[
  S(u)=1+\sum_{\text{con }v}S(v).
  \]

Một chương trình có thể vi phạm tính chất ngay trước khi cần so với một lời giải độc lập. Nhưng thỏa vài tính chất chưa chứng minh mọi truy vấn đều đúng.

## 12. Đánh giá thời gian bằng công việc xấu nhất

### 12.1. Cây dây với nhiều truy vấn xa

Nếu mỗi truy vấn đi gần \(n-1\) cha, với:

\[
n=q=200\,000,
\]

cận công việc là:

\[
q(n-1)=39\,999\,800\,000
\]

bước.

Không dựa vào việc các cây ngẫu nhiên có độ sâu nhỏ hơn để biện minh cho lời giải \(O(nq)\).

Một bảng nhảy có tiền xử lý \(O(n\log n)\), truy vấn \(O(\log n)\) có cận khác rõ ràng. Khi đo, vẫn phải giữ cùng đầu vào và cùng đầu ra.

### 12.2. Cây sao với quét lại từ đầu

Giả sử sau mỗi con, thuật toán tìm con chưa xử lý tiếp theo bằng cách quét lại danh sách của tâm.

Số lượt kiểm tra có thể là:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}2.
\]

Với \(n=200\,000\), khoảng \(20\) tỷ lượt, dù chỉ có \(n-1\) cạnh thật.

Giữ con trỏ cạnh kế tiếp trong frame hoặc viết lại cách xử lý để mỗi bản ghi kề chỉ được xét số lần hằng số.

### 12.3. Cây sao với xử lý mọi con trừ một

Nếu một công thức đổi gốc, với mỗi con lại cộng hoặc tìm max trên mọi con còn lại, tâm có bậc \(d\) gây \(O(d^2)\).

Có thể cần:

- Tổng chung rồi trừ đóng góp của con.
- Hai giá trị max phù hợp.
- Prefix/suffix theo danh sách con.
- Một cách gộp có chứng minh khác.

Cách tối ưu phụ thuộc phép toán. Không trừ được một giá trị chỉ vì trước đó đã dùng phép max; max không có phép đảo giống tổng.

### 12.4. Đếm số lần xử lý

Khi tự luyện, có thể dùng bộ đếm để quan sát:

- Số lần xét bản ghi kề.
- Số lần push, pop.
- Số lần tìm cha đơn.
- Số ô mảng được đặt lại.
- Số lần gộp hai dữ liệu con.
- Độ sâu stack tường minh lớn nhất.

Với một lượt duyệt cây chuẩn, số bản ghi kề là \(2(n-1)\). Một thuật toán có nhiều pha có thể quét nhiều lần hợp lệ; so với cận đã phân tích của chính thuật toán đó.

Nếu dự kiến \(O(n)\) nhưng bộ đếm tăng gần bình phương khi tăng gấp đôi \(n\), cần tìm vòng xử lý lặp, không chỉ tối ưu nhập xuất.

Các bộ đếm này là thông tin chẩn đoán. Không để chúng lẫn vào đầu ra đáp án khi nộp.

### 12.5. Không bịa kết quả benchmark

Các con số công việc ở trên là tính từ công thức, không phải thời gian đã đo.

Khi thực sự đo, giữ:

- Cùng cấu hình biên dịch.
- Cùng dữ liệu đã lưu.
- Cùng chế độ chạy.
- Cùng lượng đầu ra.
- Số lần lặp hợp lý nếu muốn giảm nhiễu.

Không kết luận một thuật toán luôn nhanh hơn chỉ từ một ca nhỏ, hoặc gán một số giây không có phép đo.

Chạy đúng kết quả phải được kiểm tra trước. Một chương trình nhanh vì bỏ sót nửa cây không phải một cải thiện hợp lệ.

## 13. Bộ nhớ: độ sâu, độ rộng và cấu trúc đã cấp phát

### 13.1. DFS và BFS có đỉnh chờ khác nhau

Trên dây gốc đầu mút:

- DFS đệ quy có thể sâu \(n\).
- Stack frame DFS có thể chứa \(n\) frame.
- Hàng đợi BFS có thể chỉ có rất ít đỉnh đang chờ cùng lúc.

Trên sao gốc ở tâm:

- DFS frame đi một con rồi quay lại có nhánh hoạt động ngắn.
- Một stack đỉnh đẩy tất cả lá có thể giữ gần \(n\) mục chờ.
- Hàng đợi BFS có thể chứa gần \(n-1\) lá.

Không có kết luận “dùng stack thì luôn ít bộ nhớ” hoặc “BFS luôn ít bộ nhớ” cho mọi cây.

Bản đối chiếu dùng vector `order` vừa làm hàng đợi vừa giữ thứ tự để tính cây con, nên nó cố ý giữ \(n\) đỉnh kể cả khi số đỉnh còn chờ BFS rất nhỏ.

### 13.2. Size và capacity khác nhau

Một vector stack gọi `reserve(n)` đã dự trữ sức chứa \(n\) phần tử, dù ở cây sao chỉ có vài frame hoạt động.

`pop_back()` giảm số phần tử, không tự giảm capacity.

Khi ước tính bộ nhớ, tính cả dung lượng đã cấp phát, không chỉ số phần tử nhìn thấy tại một thời điểm.

### 13.3. Danh sách kề và ma trận

Cây có \(n-1\) cạnh nên danh sách kề chỉ lưu \(2(n-1)\) đầu mút.

Nếu `int` 4 byte, với \(n=200\,000\), riêng các đầu mút có khoảng \(1{,}6\) MB dữ liệu thô. Còn overhead vector và dung lượng dư cần tính thêm.

Ma trận `int` \(n\times n\) ở cùng \(n\) có:

\[
40\,000\,000\,000
\]

ô, khoảng \(160\) GB dữ liệu thô. Không phù hợp để lưu một cây thưa lớn.

Lựa chọn biểu diễn có thể quyết định giới hạn bộ nhớ ngay trước khi thuật toán bắt đầu.

### 13.4. Bảng tiền xử lý

Với binary lifting, \(n=200\,000\) và \(18\) mức:

\[
18\cdot200\,000\cdot4=14\,400\,000\text{ byte}
\]

cho một bảng cha `int`.

Nếu lưu tổng trọng số, min/max hoặc nhiều hướng gộp trên mỗi mức, bộ nhớ tăng theo số trường và kích thước trường.

Nếu bài tổ tiên thật trả không tồn tại khi \(k\) vượt độ sâu, không nhất thiết cần \(60\) mức chỉ vì đầu vào cho \(k\le10^{18}\). Kiểm tra độ sâu trước có thể cho phép dùng số mức theo \(n\).

Các bài khác như đồ thị hàm có chu trình có thể cần cách xử lý khác; không áp quy tắc đó ngoài giả thiết cây hữu hạn.

### 13.5. Không giữ dữ liệu lớn ở mọi frame không cần thiết

Trong một thuật toán chia để trị trên cây, nếu mỗi frame giữ một vector reserve toàn bộ \(n\), nhiều frame đang sống có thể tiêu tốn bộ nhớ ngoài cận mong muốn.

Hãy xác định dữ liệu nào:

- Chỉ dùng để tìm một đỉnh hoặc một kết quả tạm.
- Có thể hủy trước khi gọi các thành phần con.
- Có thể dùng chung bằng một mảng đánh dấu.
- Thật sự cần sống qua lời gọi con.

Cây dây và cây sao giúp kiểm tra những mẫu cấp phát khác nhau, nhưng ước tính từ cấu trúc vẫn cần được làm trước.

## 14. Một bộ ca nhỏ có đáp án cụ thể

Các ca dưới đây dùng định dạng demo của mục 6. Chúng nên được kiểm tra trước khi tăng tới giới hạn lớn.

### 14.1. Một đỉnh

~~~text
1 6 0
K 0 0
K 0 1
L 0 0
D 0 0
S 0
K 0 1000000000000000000
~~~

Đầu ra:

~~~text
0
-1
0
0
1
-1
~~~

Ca này bắt lỗi gốc tự trỏ bị hiểu là có vô hạn tổ tiên, đường có không cạnh và kích thước cây con đơn.

### 14.2. Hai đỉnh, gốc không bằng \(0\)

~~~text
2 8 1
1 0
K 0 0
K 0 1
K 0 2
L 0 1
D 0 1
S 1
S 0
L 0 0
~~~

Đầu ra:

~~~text
0
1
-1
1
1
2
1
0
~~~

Cạnh được viết theo thứ tự \(1,0\). Chương trình vẫn phải hiểu là vô hướng và dùng đúng gốc \(1\).

### 14.3. Dây năm đỉnh, gốc ở bên trong

~~~text
5 8 3
0 1
1 2
2 3
3 4
K 0 2
K 0 3
K 0 4
L 0 2
L 0 4
D 0 4
S 1
S 3
~~~

Đầu ra:

~~~text
2
3
-1
2
3
4
2
5
~~~

Ca này kiểm tra LCA theo gốc không ở đầu, cây con phía trái gốc và truy vấn quá độ sâu.

### 14.4. Sao năm đỉnh, gốc là một lá

~~~text
5 8 1
0 1
0 2
0 3
0 4
S 1
S 0
S 2
K 2 1
K 2 2
K 2 3
L 2 3
D 2 3
~~~

Đầu ra:

~~~text
5
4
1
0
1
-1
0
2
~~~

Nếu lời giải mặc định tâm là gốc, cả cây con của \(0\) và tổ tiên thứ \(2\) của lá khác có thể sai.

### 14.5. Cây phân nhánh nhiều mức

~~~text
7 8 0
0 1
0 2
1 3
1 4
2 5
2 6
L 3 4
L 3 5
L 5 6
D 3 6
K 6 1
S 1
S 2
S 0
~~~

Đầu ra:

~~~text
1
0
2
4
2
3
3
7
~~~

Ca này bổ sung phần mà dây gốc đầu mút thiếu: hai đỉnh khác nhánh với LCA ở nhiều mức khác nhau.

### 14.6. Chổi có đoạn sâu và nhiều lá

~~~text
8 6 0
0 1
1 2
2 3
3 4
3 5
3 6
3 7
D 0 7
L 4 7
S 3
K 7 4
K 7 5
D 4 5
~~~

Đầu ra:

~~~text
4
3
5
0
-1
2
~~~

Ca này kiểm tra kết quả từ nhiều lá được cộng vào đỉnh nằm ở cuối một đoạn sâu.

### 14.7. Biên của bảng nhảy

Dùng dây \(17\) đỉnh \(0-1-\cdots-16\), gốc \(0\).

Những truy vấn cần có:

~~~text
K 16 15 -> 1
K 16 16 -> 0
K 16 17 -> -1
L 15 16 -> 15
D 0 16  -> 16
S 0     -> 17
S 16    -> 1
~~~

Ký hiệu mũi tên ở đây chỉ đáp án đối chiếu, không phải định dạng đầu vào.

Bước \(16\) cần bit \(4\). Một bảng chỉ có các mức \(0\) tới \(3\) chưa đủ dù các truy vấn nhỏ trước đó đều đúng.

### 14.8. Các kích thước quanh lũy thừa hai

Đừng chỉ chọn \(n\) là một số lớn tròn. Thử các nhóm:

~~~text
1, 2, 3
7, 8, 9
15, 16, 17
31, 32, 33
~~~

và một vài nhóm lớn hơn trong giới hạn đề.

Chúng bắt lỗi:

- Số mức thiếu một.
- Vòng lặp dùng `<` thay cho `<=` không phù hợp cách định nghĩa.
- Cấp phát theo một công thức nhưng truy vấn theo công thức khác.
- Nhầm bước \(0\) và bước đầu tiên.

Không cần thử mọi kích thước lớn nếu đã xác định rõ lỗi biên; dùng một tập có mục đích.

### 14.9. Chuỗi nhiều bộ dữ liệu

Nếu đề có nhiều test trong một lần chạy, kiểm tra thứ tự:

1. Cây lớn.
2. Một đỉnh.
3. Cây sao.
4. Cây nhỏ với gốc khác.
5. Cây dây.

Thứ tự này giúp phát hiện danh sách kề, bảng cha, dấu thăm hoặc bộ đếm còn sót từ test trước.

Bộ sinh demo tạo một test mỗi lần. Nếu định dạng đề có số lượng test, phải đổi phần xuất dữ liệu đúng định dạng đó, không nối các test tùy ý vào một chương trình vốn chỉ đọc một cây.

## 15. Tổ chức kiểm thử theo từng câu hỏi

### 15.1. Tầng một: dữ liệu tối thiểu và logic

Dùng \(n\) rất nhỏ, mọi đáp án có thể tính tay:

- Một đỉnh.
- Hai đỉnh.
- Dây ngắn.
- Sao ngắn.
- Cây nhị phân nhỏ.
- Gốc ở tâm, ở lá và ở mã lớn.

Kiểm tra K với \(0\), đúng độ sâu, vượt độ sâu một bước và một số cực lớn trong miền đề.

Kiểm tra L với cùng đỉnh, tổ tiên-con cháu, hai nhánh và gốc.

### 15.2. Tầng hai: đối chiếu ngẫu nhiên nhỏ

Dùng nhiều seed với \(n,q\) nhỏ và bản chậm.

Đổi nhãn, gốc, thứ tự cạnh. Khi sai, giữ ca đầu tiên để phân tích. Không tiếp tục tạo hàng nghìn ca sau một sai khác đã đủ tái hiện; chúng thường làm log khó đọc hơn.

Mục tiêu tầng này là tìm sai logic, không đo giới hạn thời gian.

### 15.3. Tầng ba: cấu trúc xấu có đáp án đóng

Dùng dây và sao vừa hoặc lớn, đối chiếu theo công thức.

Tập trung vào:

- Chiều sâu lớn nhất.
- Bậc lớn nhất.
- Cây con gốc và lá.
- Tổng khoảng cách nếu bài có đại lượng đó.
- Các mốc nhảy nhị phân.

Đây là lớp kiểm tra mà các cây ngẫu nhiên nhỏ thường không đạt tới.

### 15.4. Tầng bốn: giới hạn tài nguyên

Sau khi logic đã đúng trên các lớp trước, dùng cận \(n,q\) lớn của đề.

Tách các mục tiêu:

- \(n\) lớn, \(q\) nhỏ: tiền xử lý và stack.
- Dây lớn, nhiều truy vấn xa: thời gian truy vấn.
- Sao lớn: xử lý bậc cao.
- Cây cân bằng lớn, nhiều cặp khác nhánh: các mức LCA và cấu trúc truy vấn.
- Chổi lớn: kết hợp sâu và nhiều con.

Không chạy bản đối chiếu \(O(nq)\) cùng ca lớn rồi coi việc nó chậm là lỗi của lời giải nhanh. Với ca lớn, dùng công thức, tính chất hoặc một bộ đối chiếu có cận phù hợp.

### 15.5. Tầng năm: kiểm tra sau khi sửa

Khi sửa một lỗi:

1. Chạy lại chính ca từng làm sai.
2. Chạy vài ca có cùng điều kiện biên.
3. Chạy tập logic nhỏ liên quan.
4. Chạy lại ca tài nguyên nếu thay đổi ảnh hưởng tới cấu trúc hoặc cận.

Không cần lặp vô hạn mọi phép đo khi không có thay đổi mới hay nghi ngờ chưa giải quyết. Mỗi lần kiểm thử nên trả lời một câu hỏi cụ thể.

### 15.6. Đầu ra và nhật ký chẩn đoán

Giữ đầu ra đáp án đúng hợp đồng đề. Thông tin như:

- Độ sâu lớn nhất.
- Số frame.
- Bộ đếm quét cạnh.
- Thời gian.
- Seed và tham số.

nên nằm ở một luồng hoặc cơ chế chẩn đoán riêng khi tự luyện.

Một lời giải đúng về thuật toán vẫn có thể bị Wrong Answer vì còn in dòng gỡ lỗi giữa các đáp án.

Khi lưu ca lỗi, cần giữ đầu vào đầy đủ, đầu ra mong đợi hoặc cách tạo nó, và đầu ra thực tế. Một ảnh chụp một dòng sai thường thiếu phần dữ liệu cần tái hiện.

## 16. Đọc kết quả chấm và khoanh vùng nguyên nhân

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Đúng cây nhỏ, Runtime Error trên dây dài | DFS đệ quy sâu, mảng cục bộ lớn, chỉ số hoặc bảng nhảy thiếu |
| Đúng dây, sai khi có hai nhánh | Phần nâng đồng thời LCA hoặc cách gộp nhiều con |
| Đúng dây, quá thời gian trên sao | Quét lại danh sách kề, vòng lặp theo cặp con, reset toàn cục mỗi nhánh |
| Đúng sao, quá thời gian trên dây | Đi cha từng bước cho nhiều truy vấn hoặc thuật toán phụ thuộc chiều cao |
| Gốc khác \(0\) làm sai | Gốc bị gán cứng, cha gốc hoặc độ sâu khởi tạo sai |
| Đổi nhãn làm sai | Dựa vào mã cha nhỏ hơn con, hoặc xử lý bảng theo thứ tự chưa đủ dữ liệu |
| Đảo đầu mút cạnh làm sai | Quên lưu cạnh ngược cho cây vô hướng |
| K với số rất lớn trả một đỉnh | Thu hẹp kiểu hoặc chỉ xử lý bit thấp trước kiểm tra độ sâu |
| L(u,u) trả cha | Thiếu nhánh trả sớm khi hai đỉnh đã gặp |
| Cây con gốc không bằng \(n\) | Bỏ sót đỉnh, cộng sai thứ tự hoặc không làm mới dữ liệu |
| Chỉ tổng lớn bị sai | Kiểu tổng hoặc phép nhân trung gian chưa đủ rộng |
| Test thứ hai trở đi sai | Dữ liệu cũ của đồ thị, bảng hoặc dấu thăm còn sót |
| Thời gian tốt nhưng thiếu nhiều dòng | Có thể bỏ qua truy vấn hoặc đọc sai định dạng, chưa phải tối ưu hợp lệ |
| Memory Limit Exceeded | Ma trận thừa, nhiều bảng lớn, vector capacity hoặc bản sao không cần |
| Hai bản đối chiếu cùng đúng nhưng sai đề | Cùng hiểu sai quy ước gốc, đơn vị hoặc loại truy vấn |

Một cách tiếp cận hiệu quả là tìm **hình dạng nhỏ nhất còn giữ lỗi**:

- Nếu lỗi liên quan gốc, giữ gốc khác mặc định khi rút gọn.
- Nếu liên quan độ sâu, giữ một đường đủ dài để tái hiện.
- Nếu liên quan bậc lớn, giữ đủ số con gây hành vi xấu.
- Nếu liên quan hai nhánh, đừng rút cây thành một dây gốc đầu mút rồi làm mất điều kiện gây lỗi.

Giảm dữ liệu không có nghĩa xóa ngẫu nhiên cho nhỏ. Cần bảo toàn giả thiết đang bị vi phạm.

## 17. Bài tập tự luyện

### Bài 1 — Dây có gốc ở giữa

Cây dây \(0-1-2-3-4-5-6\), gốc \(4\).

1. Độ sâu của \(0,4,6\) là bao nhiêu?
2. Kích thước cây con của \(2,4,5\) là bao nhiêu?
3. LCA của \((0,3)\), \((1,6)\), \((5,6)\)?
4. Khoảng cách từ \(0\) tới \(6\)?
5. Tổ tiên thứ \(4\) và thứ \(5\) của \(0\)?

### Bài 2 — Sao đổi gốc

Cây sao sáu đỉnh, tâm \(0\), gốc \(2\).

1. Cha của \(0\) và của lá \(5\) là ai?
2. Độ sâu của \(5\)?
3. Kích thước cây con của \(0\), \(2\), \(5\)?
4. LCA của \(3,5\)?
5. Tổng khoảng cách từ lá \(2\) tới mọi đỉnh?

### Bài 3 — Chọn ca bắt lỗi

Nêu một loại cây phù hợp để kiểm tra từng lỗi:

1. DFS đệ quy quá sâu.
2. Với mỗi con lại quét mọi con khác.
3. LCA chưa xử lý đúng hai nhánh khác nhau.
4. Cha bị giả định có mã nhỏ hơn con.
5. Sai ở bước nhảy là lũy thừa hai.

Có thể cần đổi gốc hoặc đổi nhãn ngoài việc chọn hình dạng.

### Bài 4 — Tổng và kiểu số

Dây có \(n=200\,000\), gốc \(0\).

1. Tổng độ sâu bằng bao nhiêu?
2. Một khoảng cách riêng lẻ có vượt `int` 32 bit không?
3. Tổng nhiều khoảng cách có thể vượt không?
4. Vì sao `long long answer = n * (n - 1) / 2;` vẫn có thể sai nếu `n` là `int`?
5. Sửa biểu thức.

### Bài 5 — Bộ sinh và phép đổi nhãn

Có cây, gốc \(r\) và một hoán vị \(\pi\).

1. Gốc mới phải là gì?
2. Truy vấn `L u v` phải đổi thành gì?
3. Nếu đáp án cũ là đỉnh \(a\), đáp án mới là gì?
4. Đáp án `D u v` có đổi về giá trị số không?
5. Vì sao chỉ giữ seed mà không giữ bản sinh hoặc đầu vào có thể chưa đủ để tái hiện lâu dài?

### Bài 6 — Đối chiếu nhỏ và lớn

Bạn có bản nhanh và một bản chậm \(O(nq)\).

1. Dùng bản chậm trên loại dữ liệu nào?
2. Khi kiểm tra dây \(200\,000\) đỉnh với nhiều truy vấn, có nhất thiết chạy bản chậm không?
3. Nêu hai cách kiểm tra kết quả lớn mà không chạy \(O(nq)\).
4. Vì sao chỉ kiểm tra chương trình không bị crash chưa đủ?

### Bài 7 — Bộ nhớ đang dùng

Một vector frame gọi `reserve(200000)`. Trên cây sao, số frame hoạt động không vượt \(2\).

1. Vector có thể đã cấp chỗ cho nhiều hơn hai frame không?
2. `pop_back()` có thu hồi capacity không?
3. Vì sao cây sâu và cây rộng vẫn đều cần có trong kế hoạch kiểm tra?
4. Một ma trận `int` cho \(n=200\,000\) có phù hợp chỉ vì cây có ít cạnh không?

### Bài 8 — Tổng số cặp theo khoảng cách

Cây sao năm đỉnh.

1. Có bao nhiêu cặp đỉnh phân biệt không thứ tự cách nhau \(1\) cạnh?
2. Cách nhau \(2\) cạnh?
3. Cách nhau \(3\) cạnh?
4. Tổng trọng số khoảng cách của mọi cặp là bao nhiêu?
5. Nếu một thuật toán chia đáp án không thứ tự thêm cho \(2\), các công thức này có giúp phát hiện không?

## 18. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Độ sâu:

~~~text
depth[0] = 4
depth[4] = 0
depth[6] = 2
~~~

Kích thước cây con:

~~~text
subtree[2] = 3
subtree[4] = 7
subtree[5] = 2
~~~

Các LCA:

~~~text
LCA(0,3) = 3
LCA(1,6) = 4
LCA(5,6) = 5
~~~

Khoảng cách \(0\to6\) bằng \(6\). Tổ tiên thứ \(4\) của \(0\) là \(4\); thứ \(5\) không tồn tại.

### Bài 2

Cha của tâm \(0\) là gốc \(2\). Cha của lá \(5\) là \(0\).

Độ sâu của \(5\) bằng \(2\).

Kích thước:

~~~text
subtree[0] = 5
subtree[2] = 6
subtree[5] = 1
~~~

LCA của \(3,5\) là \(0\). Tổng khoảng cách từ lá \(2\):

\[
2n-3=9.
\]

### Bài 3

1. Dây lớn, gốc đầu mút.
2. Sao lớn hoặc một đỉnh có rất nhiều con.
3. Cây cân bằng hoặc cây có hai nhánh sâu, với truy vấn nằm ở hai nhánh.
4. Đổi nhãn tùy ý và dùng gốc có mã lớn, ví dụ dây gốc cuối.
5. Dây đủ sâu với số bước \(2^j-1,2^j,2^j+1\), và kích thước quanh các lũy thừa hai.

Không có một hình dạng duy nhất bao phủ tất cả lỗi.

### Bài 4

Tổng độ sâu:

\[
\frac{n(n-1)}2=19\,999\,900\,000.
\]

Một khoảng cách không vượt \(199\,999\), vừa `int` 32 bit. Tổng nhiều khoảng cách có thể vượt miền đó.

Trong biểu thức ban đầu, phép nhân hai `int` xảy ra trước khi gán sang `long long`. Sửa bằng:

~~~cpp
long long answer = 1LL * n * (n - 1) / 2;
~~~

Theo cận \(n=200\,000\), phép nhân trong kiểu 64 bit này an toàn.

### Bài 5

Gốc mới là \(\pi(r)\). Truy vấn đổi thành:

~~~text
L pi(u) pi(v)
~~~

Nếu đáp án cũ là \(a\), đáp án mới là \(\pi(a)\). Khoảng cách giữ nguyên về giá trị số.

Kết quả của một số thao tác thư viện tạo và trộn dữ liệu có thể khác giữa môi trường hoặc bản sinh. Lưu đầu vào đã sinh là cách giữ chính xác ca cần tái hiện; seed và tham số giúp truy nguồn nhưng không thay thế mọi dữ kiện.

### Bài 6

Dùng bản chậm cho nhiều cây nhỏ, nhiều gốc và nhiều truy vấn ngắn để tìm lỗi logic.

Không nhất thiết chạy bản chậm trên ca lớn nếu cận của nó không phù hợp.

Có thể kiểm tra bằng:

- Công thức dây, sao cho K, L, D, S.
- Các tính chất như đổi nhãn, đổi thứ tự cạnh, đối xứng LCA và khoảng cách.
- Một bộ giải độc lập có cận phù hợp nếu đã có.

Không crash chỉ cho biết chương trình đã kết thúc bình thường ở ca đó. Nó có thể trả sai, bỏ qua đỉnh hoặc thiếu truy vấn.

### Bài 7

Có. `reserve(200000)` yêu cầu sức chứa ít nhất từng ấy frame, dù `size()` tại một thời điểm nhỏ.

`pop_back()` không tự giảm capacity.

Dây và sao tạo các kiểu áp lực khác nhau lên stack, hàng đợi, công việc theo bậc và các vùng dữ liệu đã cấp phát.

Ma trận `int` cần khoảng \(160\) GB dữ liệu thô ở cận đó. Số cạnh ít không làm số ô của ma trận giảm; nên dùng biểu diễn thưa thích hợp.

### Bài 8

Sao năm đỉnh có:

- \(4\) cặp tâm-lá cách \(1\).
- \(\binom42=6\) cặp lá-lá cách \(2\).
- Không có cặp cách \(3\).

Tổng khoảng cách:

\[
4+2\cdot6=16=(n-1)^2.
\]

Nếu một cách đếm đã cho cặp không thứ tự mà còn chia \(2\), các giá trị \(4,6\) hoặc tổng cặp \(10\) sẽ sai so với công thức trực tiếp.

## 19. Quy trình kiểm tra cây dây, cây sao và độ sâu lớn

1. **Chốt hợp đồng:** gốc, chỉ số, đơn vị khoảng cách, tổ tiên thứ \(0\), cây con có tính chính đỉnh hay không.
2. **Kiểm tra bộ sinh hợp lệ:** \(n-1\) cạnh, chỉ số đúng, liên thông, không có cạnh ngoài miền đề.
3. **Bắt đầu bằng ca rất nhỏ:** một đỉnh, hai đỉnh, dây và sao ngắn.
4. **Đổi gốc:** đầu dây, giữa dây, tâm sao, lá sao và mã gốc lớn.
5. **Đổi cách biểu diễn:** hoán vị nhãn, trộn cạnh, đảo hai đầu cạnh.
6. **Bổ sung phân nhánh nhiều mức:** cây cân bằng, hai tâm sao, cây chổi.
7. **Kiểm tra biên số bước:** \(0\), đúng độ sâu, vượt một bước, quanh \(2^j\) và số rất lớn.
8. **Đối chiếu logic trên dữ liệu nhỏ:** dùng cách đi cha hoặc BFS trực tiếp độc lập với lời giải nhanh.
9. **Dùng đáp án đóng cho ca lớn:** dây và sao cho nhiều công thức không cần vét cạn.
10. **Tách áp lực tài nguyên:** tiền xử lý sâu, truy vấn xa, bậc lớn và tổng số học.
11. **Tính số lần thao tác và số byte:** không chỉ nhìn tên thuật toán hoặc một thời gian chạy nhỏ.
12. **Giữ ca sai để tái hiện:** đầu vào, gốc, truy vấn, seed, thông số và đầu ra.
13. **Sửa theo nguyên nhân:** stack, chỉ số, công thức, vòng quét lặp hoặc dữ liệu chưa khởi tạo.
14. **Chạy lại có mục tiêu sau sửa:** ca đã sai và các trường hợp biên liên quan, rồi kiểm tra giới hạn nếu thay đổi ảnh hưởng cận.

Cây dây và cây sao là hai công cụ kiểm thử có chủ đích: một loại kéo dài đường phụ thuộc, loại kia dồn nhiều nhánh vào một đỉnh. Kết hợp chúng với đổi gốc, đổi nhãn, cây nhiều nhánh sâu và đáp án đối chiếu rõ ràng giúp phát hiện cả lỗi logic lẫn giới hạn thời gian, bộ nhớ của thuật toán trên cây.
