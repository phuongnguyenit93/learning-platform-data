# Nhận diện điều kiện áp dụng divide and conquer optimization

Một DP phân hoạch dãy có thể có `O(Gn)` trạng thái nhưng mỗi trạng thái thử `O(n)` điểm chia, làm tổng thời gian thành `O(Gn²)`. Nếu điểm chia tối ưu dịch chuyển có trật tự khi đầu phải tăng, ta có thể dùng chia để trị để thu hẹp phạm vi tìm kiếm.

**Divide and conquer optimization** trong bài học này là kỹ thuật tính một lớp DP bằng cách tìm điểm chia tối ưu ở trạng thái giữa, rồi dùng tính đơn điệu của điểm chia để giới hạn hai nửa còn lại.

Điều kiện quyết định không phải “có một vòng lấy min”, “chi phí không âm” hay “trông giống bài chia đoạn”. Ta phải chứng minh được một lựa chọn chỉ số tối ưu không giảm theo trạng thái đích, giữ đúng quy tắc khi hòa và chỉ đọc lớp DP trước đã hoàn thành.

Bài học dùng bài chia dãy không âm thành đúng `G` đoạn, với chi phí bình phương tổng đoạn. Ta sẽ đi từ công thức chậm, chứng minh điều kiện Monge, suy ra tính đơn điệu và triển khai mã C++17. Một phản ví dụ có số âm cho thấy việc bỏ một giả thiết có thể làm tối ưu trả sai dù công thức DP gốc vẫn đúng.

## 1. Dạng truy hồi mà kỹ thuật đang nhắm tới

Xét một lớp phân hoạch:

\[
D_g(j)=\min_{g-1\le k<j}\left(D_{g-1}(k)+C(k,j)\right).
\]

Ý nghĩa thường gặp:

- `D_g(j)` là chi phí tốt nhất khi chia `j` phần tử đầu thành đúng `g` nhóm không rỗng.
- `k` là số phần tử nằm trước nhóm cuối.
- `C(k,j)` là chi phí của nhóm gồm các vị trí `k+1..j`.
- Lớp `g-1` đã được tính đầy đủ trước khi tính lớp `g`.

Điều kiện `g-1≤k<j` đảm bảo phần trước đủ chỗ cho `g-1` nhóm và nhóm cuối không rỗng.

Nếu mỗi chi phí đoạn lấy được trong `O(1)`, cách thử mọi `k` tốn `O(n)` cho một trạng thái, dẫn tới cận `O(Gn²)`.

Ta muốn tránh xét lại toàn bộ điểm chia cho từng `j`, nhưng chỉ được bỏ ứng viên khi có một tính chất bảo đảm chúng không thể là lựa chọn cần tìm.

### Không phải mọi DP có chỉ số k đều thuộc cùng trường hợp

Trong công thức trên, mọi nguồn đều ở **lớp trước**. Các trạng thái của lớp mới không phụ thuộc nhau.

Một công thức như:

\[
D(j)=\min_{k<j}(D(k)+C(k,j))
\]

có phụ thuộc trong cùng một lớp. Không thể lấy nguyên thứ tự tính trạng thái giữa của mã dưới đây rồi đọc các `D(k)` có thể chưa được tính.

Tương tự, một DP trên đoạn có hai trạng thái con `DP[l][k]` và `DP[k+1][r]` cần được phân tích theo phụ thuộc riêng. Tên gọi chia để trị không làm các kiểu truy hồi đó tự tương đương.

## 2. Định nghĩa chỉ số tối ưu và quy tắc phá hòa

Với một trạng thái khả thi, đặt:

\[
opt_g(j)=\text{chỉ số k nhỏ nhất đạt giá trị }D_g(j).
\]

Điều kiện trực tiếp để dùng tối ưu trong bài là:

\[
opt_g(j)\le opt_g(j+1)
\]

trên các trạng thái khả thi của **cùng một lớp `g`**.

Ta không yêu cầu giá trị `D_g(j)` có một quan hệ lớn nhỏ cụ thể để thực hiện việc chia phạm vi. Đại lượng cần đơn điệu ở đây là **vị trí của ứng viên đạt tối ưu**.

Cũng không yêu cầu hoặc tự suy ra `opt_g(j)≤opt_{g+1}(j)`. Đó là một chiều khác của bảng và không phải điều kiện mà thuật toán này sử dụng.

### Vì sao phải nói rõ khi hòa?

Một trạng thái có thể có nhiều điểm chia cùng chi phí. Nếu mỗi lần tùy ý chọn một điểm khác nhau, danh sách được ghi lại có thể không đơn điệu dù tồn tại một cách chọn đơn điệu.

Ví dụ dãy toàn số `0` có rất nhiều điểm chia tối ưu. Lúc chọn điểm lớn nhất, lúc chọn điểm nhỏ nhất có thể tạo một dãy chỉ số đi lùi.

Bài chọn **điểm nhỏ nhất khi hòa**. Trong mã, duyệt `k` tăng dần và chỉ thay ứng viên tốt nhất khi có cải thiện nghiêm ngặt `<`.

Có thể xây dựng một phiên bản nhất quán chọn điểm lớn nhất với chứng minh phù hợp. Không đổi quy tắc phá hòa mà giữ nguyên một chứng minh đang dựa vào điểm nhỏ nhất.

## 3. Cách chia để trị một lớp khi đã có tính đơn điệu

Giả sử cần tính các trạng thái `j` trong `[left,right]`, và biết:

\[
opt_g(j)\in[optLeft,optRight].
\]

Chọn:

\[
mid=\left\lfloor\frac{left+right}{2}\right\rfloor.
\]

Thử các điểm chia hợp lệ trong:

\[
[\max(optLeft,g-1),\ \min(optRight,mid-1)].
\]

Gọi điểm nhỏ nhất đạt tối ưu tìm được là `bestCut`.

Tính đơn điệu cho:

- Với `j<mid`, `opt_g(j)≤bestCut`.
- Với `j>mid`, `opt_g(j)≥bestCut`.

Do đó:

```text
solve(left, mid-1, optLeft, bestCut)
solve(mid+1, right, bestCut, optRight)
```

Không cộng hoặc trừ `1` vào `bestCut` ở các giới hạn ứng viên. Nhiều trạng thái liên tiếp có thể có cùng một điểm chia tối ưu.

### Bất biến của lời gọi

Mọi điểm tối ưu theo quy tắc phá hòa của các trạng thái trong `[left,right]` phải còn nằm trong `[optLeft,optRight]`.

Ở gốc, ta cho phạm vi đủ rộng. Sau khi tính trạng thái giữa, tính đơn điệu giữ bất biến ở hai lời gọi con.

Nếu điều kiện đơn điệu không đúng, một nhánh có thể mất điểm chia thật. Thuật toán vẫn có thể chạy hết, tạo một số hữu hạn và không báo lỗi chỉ số, nhưng đáp án đã sai.

Vì vậy phần chứng minh điều kiện phải có trước việc thu hẹp phạm vi, không phải được thay bằng nhận xét rằng mã chạy nhanh hơn.

## 4. Một điều kiện đủ: bất đẳng thức Monge

Với chi phí `C(k,j)`, xét bốn mốc hợp lệ:

\[
a\le b<c\le d.
\]

Một điều kiện thường dùng cho bài lấy nhỏ nhất là:

\[
C(a,c)+C(b,d)\le C(a,d)+C(b,c).
\]

Đây là một dạng bất đẳng thức Monge, cũng thường được gọi là bất đẳng thức tứ giác trong ngữ cảnh chi phí đoạn.

Ý nghĩa là hai cách ghép hàng và cột có một quan hệ so sánh nhất quán. Hướng dấu rất quan trọng: bài đang lấy `min` và dùng đúng hướng bất đẳng thức được viết trên đây.

Đặt ma trận ứng viên của một lớp:

\[
A_g(k,j)=D_{g-1}(k)+C(k,j).
\]

Khi cộng hai ô ở hai hàng `a,b`, tổng phần `D_{g-1}(a)+D_{g-1}(b)` xuất hiện ở cả hai vế và triệt tiêu. Vì vậy, trên các hàng có giá trị hữu hạn và các ô hợp lệ, `A_g` thừa hưởng cùng bất đẳng thức từ `C`.

Chi phí lớp trước có thể thay đổi theo `g`, nhưng việc cộng một hằng số theo hàng không phá quan hệ Monge này.

### Đây là điều kiện đủ, không phải điều kiện cần duy nhất

Điều kiện trực tiếp mà thuật toán cần là một lựa chọn `opt` đơn điệu. Một bài có thể chứng minh tính đó bằng một lập luận khác mà không sử dụng Monge.

Không tìm được chứng minh Monge chưa có nghĩa chắc chắn bài không dùng được tối ưu. Nhưng khi chưa có một chứng minh tính đơn điệu phù hợp, ta chưa có cơ sở để bỏ các điểm chia.

## 5. Từ Monge tới điểm chia tối ưu không giảm

Xét hai trạng thái `j_1<j_2` trong cùng lớp. Giả sử ngược lại:

\[
p=opt_g(j_1)>q=opt_g(j_2).
\]

Vì `q<p<j_1<j_2`, cả hai điểm chia đều hợp lệ cho cả hai cột. Chúng cũng đáp ứng cận dưới `g-1` và có nguồn hữu hạn vì đã là điểm tối ưu của các trạng thái khả thi.

Theo Monge:

\[
A_g(q,j_1)+A_g(p,j_2)
\le A_g(q,j_2)+A_g(p,j_1).
\]

Do tính tối ưu của `p` và `q`:

\[
A_g(p,j_1)\le A_g(q,j_1),
\]

\[
A_g(q,j_2)\le A_g(p,j_2).
\]

Cộng hai bất đẳng thức tối ưu cho hướng ngược với bất đẳng thức Monge. Vì vậy các tổng phải bằng nhau, và cả hai chênh lệch không âm đều bằng `0`.

Suy ra:

\[
A_g(q,j_1)=A_g(p,j_1).
\]

Như vậy `q` cũng là điểm tối ưu của `j_1`, nhưng `q<p`. Điều này mâu thuẫn với định nghĩa `p` là điểm tối ưu **nhỏ nhất**.

Vậy không thể có `p>q`, và `opt_g(j)` không giảm.

### Miền tam giác có vai trò trong chứng minh

Các ô chỉ hợp lệ khi `k<j`. Trong tình huống giả sử điểm tối ưu đi lùi, ta đã kiểm tra `q<p<j_1`, nên mọi ô chéo được dùng đều tồn tại.

Không áp dụng một bất đẳng thức lên ô ngoài miền rồi coi nó là chi phí thật. Với bài có những ràng buộc phụ làm tập `k` hợp lệ phức tạp hơn, phải kiểm tra lại bước hai ứng viên có thể đổi cột như trên hay không.

## 6. Bài toán mẫu: chia dãy không âm thành đúng G đoạn

Cho dãy `a[1..n]`. Chia toàn bộ dãy thành đúng `G` đoạn liên tiếp, không rỗng, không giao nhau và phủ đủ mọi phần tử.

Chi phí của một đoạn bằng bình phương tổng các phần tử trong đoạn. Tìm tổng chi phí nhỏ nhất.

### Giới hạn

- `1≤n≤20000`.
- `1≤G≤min(n,100)`.
- `0≤a_i≤1000`.
- Thứ tự phần tử không được thay đổi.
- Đoạn phải có ít nhất một phần tử, dù tổng của nó có thể bằng `0`.

### Đầu vào và đầu ra

Dòng đầu chứa `n G`. Dòng tiếp theo chứa `n` phần tử. In tổng chi phí nhỏ nhất.

```text
Input
4 2
1 2 3 4

Output
52
```

Chia thành `[1,2,3]` và `[4]` có chi phí:

\[
(1+2+3)^2+4^2=36+16=52.
\]

Hai cách chia khác có chi phí `1²+9²=82` và `3²+7²=58`, nên `52` là nhỏ nhất.

Giới hạn sức lớn của `n` khiến cách thử toàn bộ điểm chia ở mọi lớp có thể phải xét hàng chục tỷ ứng viên theo cận bậc hai. Ta cần khai thác cấu trúc chi phí, không chỉ nén hai hàng DP.

## 7. Công thức nền, điều kiện cơ sở và chi phí O(1)

Đặt tổng tiền tố:

\[
P_0=0,\qquad P_j=\sum_{i=1}^{j}a_i.
\]

Nhóm cuối sau điểm chia `k` có tổng `P_j-P_k`, nên:

\[
C(k,j)=(P_j-P_k)^2.
\]

Mỗi chi phí lấy được bằng hằng số phép toán sau `O(n)` tiền xử lý.

Đặt `D_g(j)` là chi phí chia `j` phần tử đầu thành đúng `g` đoạn không rỗng.

Cơ sở:

\[
D_0(0)=0,
\qquad D_0(j)=\infty\text{ khi }j>0.
\]

Không thể dùng không đoạn để phủ một tiền tố không rỗng.

Ngoài ra:

\[
D_g(j)=\infty\quad\text{khi }j<g.
\]

Với `j≥g`:

\[
D_g(j)=\min_{g-1\le k<j}
\left(D_{g-1}(k)+(P_j-P_k)^2\right),
\]

và chỉ chuyển từ nguồn hữu hạn.

### Vì sao công thức giải đúng bài gốc?

Một phân hoạch có nhóm cuối bắt đầu tại một vị trí duy nhất `k+1`. Các phần tử `1..k` tạo đúng `g-1` nhóm; chi phí của chúng phải tối ưu nếu toàn bộ phân hoạch tối ưu.

Ngược lại, ghép một phân hoạch hợp lệ của tiền tố `k` với đoạn cuối `k+1..j` tạo một phân hoạch hợp lệ của tiền tố `j`.

Lấy nhỏ nhất trên mọi ranh giới cuối cho đúng đáp án. Chứng minh này không dùng tính không âm của `a_i`; tính không âm sẽ cần ở bước chứng minh tối ưu hóa.

## 8. Chứng minh Monge cho bình phương tổng đoạn

Vì `a_i≥0`, tổng tiền tố không giảm. Xét:

\[
a\le b<c\le d.
\]

Đặt:

\[
x=P_b-P_a\ge0,
\quad y=P_c-P_b\ge0,
\quad z=P_d-P_c\ge0.
\]

Khi đó:

\[
C(a,c)=(x+y)^2,
\qquad C(b,d)=(y+z)^2,
\]

\[
C(a,d)=(x+y+z)^2,
\qquad C(b,c)=y^2.
\]

Lấy vế phải trừ vế trái của bất đẳng thức Monge:

\[
\begin{aligned}
&C(a,d)+C(b,c)-C(a,c)-C(b,d)\\
&=(x+y+z)^2+y^2-(x+y)^2-(y+z)^2\\
&=2xz\ge0.
\end{aligned}
\]

Vậy chi phí thỏa Monge. Theo chứng minh ở mục trước, điểm chia tối ưu nhỏ nhất của mỗi lớp không giảm theo `j`.

### Các phần tử bằng 0 có phá điều kiện không?

Không. Khi `x=0` hoặc `z=0`, bất đẳng thức có thể là đẳng thức. Tính đơn điệu vẫn đúng với quy tắc phá hòa đã chọn.

Không cần giả sử mọi `a_i` dương. Chỉ cần giữ đoạn không rỗng bằng điều kiện chỉ số, thay vì dựa vào tổng đoạn có lớn hơn `0` hay không.

### Không dùng tính lồi như một câu thay thế chứng minh

Hàm bình phương là lồi, nhưng để kết luận cho ma trận chi phí cụ thể còn phải xét cách tổng đoạn thay đổi theo các chỉ số. Phép biến đổi `2xz≥0` chỉ rõ giả thiết nào làm bất đẳng thức đúng.

Đó là mức kiểm tra cần có trước khi dùng một mẫu tối ưu đã biết cho một hàm chi phí mới.

## 9. Phản ví dụ nếu cho phép phần tử âm

Giả sử bỏ điều kiện `a_i≥0` và dùng dãy:

\[
[1,2,3,-4].
\]

Các tổng tiền tố là:

\[
P_0=0,\ P_1=1,\ P_2=3,\ P_3=6,\ P_4=2.
\]

Với một nhóm, `D_1(k)=P_k²`. Xét lớp đúng hai nhóm.

### Trạng thái j = 3

- Chia tại `k=1`: `1²+5²=26`.
- Chia tại `k=2`: `3²+3²=18`.

Vậy `opt_2(3)=2`, giá trị `18`.

### Trạng thái j = 4

- Chia tại `k=1`: `1²+1²=2`.
- Chia tại `k=2`: `3²+(-1)²=10`.
- Chia tại `k=3`: `6²+(-4)²=52`.

Vậy `opt_2(4)=1`, giá trị `2`.

Điểm tối ưu đi từ `2` về `1`, vi phạm tính không giảm.

Nếu lời gọi gốc tính các `j` trong `[2,4]`, trạng thái giữa là `3`, tìm `bestCut=2`. Nhánh phải cho `j=4` sẽ chỉ xét `k≥2`, bỏ mất `k=1` và có thể trả `10` thay vì `2`.

### Điều phản ví dụ phân biệt

- Công thức DP phân hoạch gốc vẫn đúng.
- Chi phí từng đoạn vẫn không âm vì là một bình phương.
- Tối ưu chia để trị theo điều kiện đã dùng không còn được bảo đảm.

Vậy “mọi chi phí đều không âm” không đủ. Giả thiết cần trong chứng minh Monge của bài là các phần tăng tiền tố làm `xz≥0`, được bảo đảm bởi phần tử không âm.

Đầu vào có số âm nằm ngoài bài mẫu. Nó được dùng để xác định phạm vi áp dụng của chứng minh, không để kết luận chương trình đúng theo đề mẫu là sai.

## 10. Mã C++17 với hai hàng DP

```cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <vector>
using namespace std;

class PartitionSolver {
private:
    static constexpr long long INF = 4000000000000000000LL;
    int n;
    int currentGroups = 0;
    vector<long long> prefix;
    vector<long long> previous;
    vector<long long> current;

    long long cost(int cut, int right) const {
        long long sum = prefix[right] - prefix[cut];
        return sum * sum;
    }

    void compute(int left, int right, int optLeft, int optRight) {
        if (left > right) {
            return;
        }

        int mid = left + (right - left) / 2;
        int firstCut = max(optLeft, currentGroups - 1);
        int lastCut = min(optRight, mid - 1);
        long long bestValue = INF;
        int bestCut = -1;

        for (int cut = firstCut; cut <= lastCut; ++cut) {
            if (previous[cut] == INF) {
                continue;
            }
            long long candidate = previous[cut] + cost(cut, mid);
            if (candidate < bestValue) {
                bestValue = candidate;
                bestCut = cut;
            }
        }

        // Theo mien hop le va bat bien don dieu,
        // moi trang thai duoc tinh deu co it nhat mot diem chia.
        assert(bestCut != -1);
        current[mid] = bestValue;

        compute(left, mid - 1, optLeft, bestCut);
        compute(mid + 1, right, bestCut, optRight);
    }

public:
    explicit PartitionSolver(const vector<long long>& values)
        : n(static_cast<int>(values.size())),
          prefix(n + 1, 0),
          previous(n + 1, INF),
          current(n + 1, INF) {
        for (int i = 0; i < n; ++i) {
            prefix[i + 1] = prefix[i] + values[i];
        }
    }

    long long solve(int groups) {
        fill(previous.begin(), previous.end(), INF);
        previous[0] = 0;

        for (int g = 1; g <= groups; ++g) {
            currentGroups = g;
            fill(current.begin(), current.end(), INF);
            compute(g, n, g - 1, n - 1);
            previous.swap(current);
        }
        return previous[n];
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, groups;
    cin >> n >> groups;

    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    PartitionSolver solver(values);
    cout << solver.solve(groups) << '\n';
    return 0;
}
```

Chương trình dựa trên đúng hợp đồng `1≤G≤n` và dãy không âm. Nó không kiểm chứng Monge bằng cách chạy thử trước khi giải.

Lệnh `assert` chỉ kiểm tra một hệ quả của miền hợp lệ và bất biến phạm vi tại lúc cài đặt. Nó không chứng minh điểm tối ưu không bị bỏ sót: một phạm vi sai vẫn có thể chứa ứng viên hữu hạn và vượt qua lệnh kiểm tra đó.

### Hướng đọc hai hàng

- `previous` là toàn bộ lớp `g-1`, không bị thay đổi trong `compute`.
- `current` nhận các trạng thái lớp `g` theo thứ tự do chia để trị tạo ra.
- Sau khi hoàn thành cả lớp mới, `swap` đưa nó thành nguồn của lớp kế tiếp.

Các trạng thái `j<g` giữ `INF`. Không đặt `current[0]=0` ở mọi lớp, vì như vậy sẽ cho phép số nhóm dương phủ một tiền tố rỗng trong mô hình nhóm không rỗng.

## 11. Lần theo một lớp của ví dụ

Với `[1,2,3,4]`, lớp một nhóm là:

\[
D_1(1)=1,\ D_1(2)=9,\ D_1(3)=36,\ D_1(4)=100.
\]

Lớp hai nhóm cần các trạng thái `j=2,3,4`.

### Tính trạng thái giữa j = 3

Phạm vi điểm chia hợp lệ là `1..2`:

| k | Chi phí trước | Chi phí nhóm cuối | Tổng |
|---:|---:|---:|---:|
| 1 | 1 | 25 | 26 |
| 2 | 9 | 9 | 18 |

Tìm được `bestCut=2`.

### Tính phía trái j = 2

Tính đơn điệu cho điểm tối ưu không vượt `2`, nhưng điều kiện nhóm cuối không rỗng còn yêu cầu `k<2`.

Vì vậy chỉ xét `k=1`, nhận giá trị `1+4=5`.

### Tính phía phải j = 4

Điểm tối ưu không nhỏ hơn `2`, nên chỉ xét `2..3`:

- `k=2`: `9+49=58`.
- `k=3`: `36+16=52`.

Nhận `52`, điểm chia `3`.

Các điểm tối ưu của lớp là `1,2,3`, không giảm. Việc không thử `k=1` tại `j=4` an toàn nhờ chứng minh đã có, không phải vì ứng viên đó tình cờ kém trong ví dụ.

## 12. Vì sao thời gian còn O(Gn log n)?

Một lớp có tối đa `n` trạng thái đích. Chia đôi đoạn chỉ số `j` làm độ sâu cây lời gọi là `O(log n)`.

Ở một mức của cây, các khoảng ứng viên của hai nhánh được chia tại `bestCut`. Chúng có thể chung điểm biên đó, nên không hoàn toàn rời nhau, nhưng tổng độ dài các khoảng trên cùng mức có cận `O(n+2^d)` tại mức `d`.

Với `d` không vượt độ sâu logarit, số này là `O(n)`. Chặn thêm bởi `k<j` chỉ làm giảm số ứng viên thực sự được xét.

Vì mỗi ứng viên có chi phí `O(1)`, một lớp tốn:

\[
O(n\log n).
\]

Có `G` lớp, cộng khởi tạo và tiền tố, nên tổng thời gian là:

\[
O(Gn\log n).
\]

Cận này không khẳng định mọi lớp luôn thực hiện chính xác `n log n` phép thử. Tùy vị trí điểm tối ưu và miền hợp lệ, nhiều phạm vi có thể nhỏ hơn.

### Chi phí C phải được tính vào cận

Nếu một lần tính chi phí đoạn tốn `Q(n)`, phần xét ứng viên có thể thành:

\[
O(Gn\log n\cdot Q(n)).
\]

Không ghi `O(Gn log n)` trong khi hàm `cost` còn quét cả đoạn. Bài mẫu dùng tổng tiền tố nên chi phí là hằng số.

Nếu tiền xử lý `C` thành bảng `O(n²)`, phải cộng thời gian và bộ nhớ của bảng đó. Với `n=20000`, bảng toàn bộ cặp chỉ số là một khoản rất lớn so với ba mảng tuyến tính của lời giải hiện tại.

### Bộ nhớ

Hai hàng DP, tổng tiền tố và dữ liệu đầu vào dùng `O(n)` ô. Ngăn xếp chia đôi theo chỉ số đích có độ sâu `O(log n)`.

Không có một bảng mọi lớp `G·n` trong mã. Nếu cần truy vết điểm chia cho mọi lớp, lưu thêm `opt[g][j]` sẽ tạo bộ nhớ `O(Gn)`; không giữ nguyên báo cáo bộ nhớ tuyến tính sau khi bổ sung thông tin đó.

## 13. Giới hạn số trong bài mẫu

Tổng toàn dãy bị chặn bởi:

\[
S\le20000\cdot1000=20000000.
\]

Bình phương lớn nhất của một tổng đoạn không vượt:

\[
S^2\le400000000000000.
\]

Với các tổng nhóm không âm, tổng bình phương các nhóm không vượt bình phương tổng chung, vì các tích chéo trong bình phương tổng đều không âm.

Do đó mọi chi phí của một phân hoạch hợp lệ không vượt `4·10^14`, nằm trong miền `long long` và nhỏ hơn `INF=4·10^18`.

Biến `sum` trong `cost` có kiểu `long long`, nên phép `sum*sum` cũng được tính ở kiểu đó. Nếu giữ `sum` là `int` rồi mới gán kết quả nhân vào biến 64 bit, phép nhân có thể đã tràn trước khi gán.

Mã bỏ qua nguồn `INF` trước khi cộng. Sentinel chỉ dùng để biểu diễn chưa có phương án, không phải một chi phí thật đem vào các bất đẳng thức hoặc phép chuyển.

Với giới hạn khác, phải tính lại cả tổng tiền tố, bình phương và tổng với lớp trước. Không chọn kiểu từ riêng giới hạn một phần tử.

## 14. Danh sách điều kiện cần kiểm tra trước khi áp dụng

### Truy hồi có đúng cấu trúc lớp cố định không?

Trong một lớp, nguồn phải là các giá trị đã hoàn thành. Nếu đang phụ thuộc lớp hiện tại, thứ tự tính giữa–trái–phải cần được phân tích lại.

### Có quy tắc chọn điểm tối ưu đơn điệu không?

Phát biểu rõ chiều đơn điệu, miền `j` và cách phá hòa. Chứng minh trực tiếp hoặc dùng một điều kiện đủ như Monge với đúng hướng dấu.

### Tập ứng viên có phù hợp với việc chia phạm vi không?

Bài phân hoạch có miền tam giác `g-1≤k<j`. Cả khi có thêm giới hạn độ dài nhóm, cấm điểm cắt hoặc những ràng buộc khác, cần kiểm tra lại các bước so sánh ứng viên chéo và phạm vi đệ quy.

Một điều kiện làm tập hợp lệ thay đổi không tự được giải bằng `max` và `min` vài đầu mút nếu chứng minh điểm tối ưu cũng đã thay đổi.

### Chi phí ứng viên đủ nhanh không?

Tính cả tiền xử lý và chi phí truy vấn `C(k,j)`. Một tối ưu giảm số ứng viên vẫn có thể quá chậm nếu mỗi ứng viên đắt.

### Trạng thái bất khả thi được loại thế nào?

Không lấy `INF` làm một ứng viên tối ưu thật hoặc truyền điểm chia giả `-1` cho hai nhánh. Chỉ gọi miền trạng thái khả thi hoặc có cách xử lý trạng thái không có ứng viên được chứng minh riêng.

### Kiểu số và bộ nhớ có còn phù hợp không?

Các bình phương, tích và tổng có thể lớn hơn nhiều so với phần tử đầu vào. Bảng chi phí hoặc bảng truy vết thêm vào cũng có thể chiếm phần lớn bộ nhớ.

Đây là các điều kiện toán học và cài đặt của tối ưu, không phải một quy trình xác nhận của hệ thống chấm. Cần tự đối chiếu từng điều với đề đang giải.

## 15. Những điều kiện thường bị nhầm với điều kiện thật

| Nhận xét chưa đủ | Vì sao chưa đủ? |
|---|---|
| Mọi chi phí đều không âm | Phản ví dụ bình phương với số âm vẫn có điểm tối ưu đi lùi |
| DP[j] tăng theo j | Giá trị tối ưu và vị trí đạt tối ưu là hai đại lượng khác nhau |
| Công thức có min theo k | Chưa có lý do loại các k ngoài phạm vi mới |
| Chi phí có prefix sum | Chỉ chứng minh tính chi phí nhanh, không chứng minh Monge |
| Dữ liệu đã sắp xếp | Cần chứng minh thứ tự đó giữ bài gốc và tạo quan hệ đơn điệu cần dùng |
| Đã thử nhiều ca thấy opt tăng | Kiểm thử hữu hạn không bao phủ mọi đầu vào hợp lệ |
| Bài tương tự một đề đã dùng kỹ thuật | Một thay đổi về dấu, ràng buộc nhóm hoặc mục tiêu có thể làm chứng minh hỏng |

Cũng không đổi từ lấy `min` sang lấy `max` rồi mặc định giữ nguyên kết quả. Quan hệ Monge và hướng đơn điệu phải được xét lại theo bài cực đại mới.

## 16. Phân biệt với các tối ưu chia đoạn khác

### Chia để trị thông thường

Một thuật toán chia dữ liệu làm hai, giải hai phần rồi kết hợp không tự là divide and conquer optimization cho DP. Kỹ thuật của bài dùng điểm tối ưu ở giữa để giới hạn miền tìm kiếm của những trạng thái khác.

### Knuth optimization

Knuth optimization thường được trình bày cho một lớp truy hồi DP trên đoạn và quan hệ giữa điểm tối ưu khi thay đổi hai đầu mút. Nó có cấu trúc và các điều kiện áp dụng riêng.

Không thấy một bất đẳng thức được gọi là tứ giác rồi sao chép nguyên vòng lặp của một kỹ thuật sang kỹ thuật còn lại. Phải đối chiếu truy hồi, miền ứng viên và chính xác quan hệ `opt` được chứng minh.

### Các kỹ thuật hình học hoặc cấu trúc dữ liệu

Một chi phí có thể biến đổi thành biểu thức đường thẳng hoặc truy vấn cực trị. Khi đó có thể tồn tại một cách tối ưu khác với cận tốt hơn hoặc giả thiết khác.

Bài này không yêu cầu chọn chia để trị nếu đã có một lời giải phù hợp hơn. Mục tiêu là biết khi nào việc thu hẹp phạm vi theo điểm tối ưu có cơ sở, thay vì coi tên kỹ thuật là đáp án cuối cùng của mọi truy hồi phân hoạch.

## 17. Thiết kế bộ đối chiếu nhỏ và kiểm tra opt

Giữ một bản trực tiếp cho dữ liệu nhỏ:

```text
previous[0] = 0, các previous khác = INF
với g từ 1 tới G:
    đặt current toàn INF
    với j từ g tới n:
        thử k từ g-1 tới j-1 theo thứ tự tăng:
            bỏ qua nguồn INF
            nếu ứng viên tốt hơn nghiêm ngặt:
                lưu giá trị và k
    đổi hai hàng
```

Bản này tốn `O(Gn²)` nhưng không bỏ điểm chia theo giả thiết đơn điệu. Dùng nó làm đối chiếu trên `n` nhỏ, chẳng hạn vài chục phần tử.

Nên so:

- Mọi giá trị khả thi `D_g(j)` ở từng lớp.
- Mọi điểm tối ưu nhỏ nhất của bản trực tiếp.
- Tính không giảm của các điểm đó theo `j`.
- Giá trị cuối của hai cách.

### Vì sao không chỉ ghi opt từ bản tối ưu rồi thấy nó tăng?

Bản chia để trị đã cưỡng ép các nhánh tìm trong những phạm vi theo tính đơn điệu. Các điểm nó trả ra có thể trông có trật tự ngay cả khi đã bỏ mất điểm tối ưu thật.

Để kiểm tra giả thuyết, phải tìm `opt` bằng bản thử đầy đủ hoặc một cách độc lập đủ tin cậy trên dữ liệu nhỏ.

### Các mẫu dữ liệu nên có

- Toàn số `0` để tạo nhiều hòa.
- Các số bằng nhau để kiểm tra điểm tối ưu ở ranh giới cân bằng.
- Nhiều số `0` xen giữa các phần tử lớn.
- Một phần tử lớn ở đầu, giữa hoặc cuối.
- `G=1`, `G=n` và giá trị `G` ở giữa.
- Kích thước lẻ và kích thước quanh lũy thừa của `2` để kiểm tra hai nhánh tính trạng thái giữa.

Có thể thử riêng đầu vào ngoài giả thiết như `[1,2,3,-4]` để quan sát điểm đơn điệu hỏng, nhưng không dùng nó làm một test hợp lệ của bài mẫu.

Các bước trên là thiết kế đối chiếu để người học tự thực hiện. Bài không khẳng định đã chạy chương trình hoặc kiểm tra dữ liệu ngẫu nhiên.

## 18. Ca kiểm tra với đáp án suy ra được

Mỗi hàng là một trường hợp độc lập của bài mẫu.

| Dãy | G | Chi phí nhỏ nhất | Điều cần kiểm tra |
|---|---:|---:|---|
| `[7]` | 1 | 49 | Một nhóm vẫn có chi phí của nhóm |
| `[0,0,0,0]` | 2 | 0 | Nhiều điểm tối ưu hòa |
| `[1,2,3,4]` | 1 | 100 | Chỉ có một nhóm |
| `[1,2,3,4]` | 4 | 30 | Mỗi phần tử là một nhóm |
| `[1,2,3,4]` | 2 | 52 | Ví dụ đầy đủ |
| `[1,1,1]` | 2 | 5 | Hai điểm chia hòa, chọn điểm nhỏ nhất |
| `[1,1,1,1]` | 2 | 8 | Hai nhóm tổng bằng nhau |
| `[1,1,1,1,1]` | 2 | 13 | Hai nhóm có tổng 2 và 3 |
| `[10,0,0]` | 2 | 100 | Nhóm không rỗng có thể có tổng 0 |
| `[0,0,5,0]` | 2 | 25 | Nhiều vị trí chia cùng đạt tối ưu |

Ở lớp hai nhóm của `[1,1,1]`, trạng thái `j=3` có hai điểm chia `1,2` cùng chi phí `5`. Quy tắc của bài lưu `1`.

### Những ca giới hạn có công thức

- `G=1`: đáp án là bình phương tổng toàn dãy.
- `G=n`: đáp án là tổng các `a_i²`.
- Dãy toàn `0`: đáp án bằng `0` với mọi `1≤G≤n`.
- Dãy toàn `1`: các nhóm tối ưu có độ dài chênh nhau không quá `1`.

Với dãy toàn `1`, đặt:

\[
q=\lfloor n/G\rfloor,\qquad r=n\bmod G.
\]

Có `G-r` nhóm dài `q` và `r` nhóm dài `q+1`, nên:

\[
OPT=(G-r)q^2+r(q+1)^2.
\]

Nếu hai nhóm có độ dài chênh ít nhất `2`, chuyển một đơn vị từ nhóm dài sang nhóm ngắn làm tổng bình phương giảm. Điều đó chứng minh công thức cân bằng này, không chỉ đoán từ ví dụ.

### Kiểm tra giá trị và đường cắt nếu có truy vết

Một phân hoạch dựng lại cần có đúng `G` đoạn không rỗng, phủ đủ dãy theo thứ tự, không chồng hoặc bỏ phần tử. Tính lại tổng từng đoạn rồi cộng bình phương phải bằng giá trị DP.

Không chỉ kiểm tra các chỉ số cắt tăng dần; chúng có thể tạo một phân hoạch hợp lệ nhưng chưa tối ưu.

Các bảng kết quả là đối chiếu bằng lập luận. Bài không cung cấp benchmark hay một verdict AC từ hệ thống chấm đã thực hiện.

## 19. Gỡ lỗi theo sự khác biệt giữa bản chậm và bản tối ưu

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Bản chậm cũng sai | Định nghĩa nhóm, cơ sở, công thức và tổng tiền tố |
| Chỉ bản tối ưu sai | Điều kiện đơn điệu, phạm vi ứng viên và phá hòa |
| Chỉ sai trên nhiều số 0 | Quy tắc hòa, đoạn không rỗng và việc giữ bestCut ở hai nhánh |
| Sai tại lớp đầu | D_0(0), các nguồn INF và phạm vi k=0 |
| Sai khi G gần n | Các trạng thái j<g và cận k≥g-1 |
| Giá trị nhỏ đúng, giá trị lớn sai | Kiểu phép nhân bình phương và sentinel |
| TLE dù đã chia để trị | Chi phí cost, số lần tiền xử lý hoặc việc vẫn quét đoạn trong ứng viên |
| Dừng ở assert bestCut | Miền trạng thái, nguồn hữu hạn hoặc bất biến phạm vi đã bị phá |

Không thay `bestCut=-1` bằng một chỉ số tùy ý để chương trình tiếp tục nếu không hiểu vì sao không có ứng viên. Một điểm chia giả có thể che nguyên nhân và làm hỏng toàn bộ hai nhánh sau.

Nếu một ca nhỏ cho `opt` đi lùi trong bản đầy đủ trên đầu vào hợp lệ, đó là bằng chứng không được dùng lập luận đơn điệu hiện tại. Cần tìm điều kiện khác, sửa mô hình hoặc chọn một thuật toán khác; không sửa một vài biên đệ quy để khớp riêng ca ấy.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Thuật toán cần DP_g(j) không giảm hay opt_g(j) không giảm?

**Gợi ý giải:** Cần chỉ số tối ưu `opt_g(j)` không giảm theo `j` trong cùng lớp. Giá trị DP và vị trí ứng viên đạt giá trị đó là hai đại lượng khác nhau.

### Câu 2: Vì sao khi tính trạng thái giữa, nhánh trái vẫn được phép dùng bestCut?

**Gợi ý giải:** Tính đơn điệu chỉ cho `opt(j)≤bestCut`, không yêu cầu nhỏ hơn nghiêm ngặt. Nhiều trạng thái có thể dùng cùng điểm chia, đặc biệt trên dữ liệu tạo hòa.

### Câu 3: Monge của C còn giữ khi cộng D_{g-1}(k) không?

**Gợi ý giải:** Có trên các ô và hàng hữu hạn hợp lệ. Mỗi vế có cùng tổng hai giá trị lớp trước theo hai hàng, nên chúng triệt tiêu trong phép so sánh.

### Câu 4: Tại sao chứng minh chọn điểm nhỏ nhất khi hòa cần quy tắc đó trong mã?

**Gợi ý giải:** Bước mâu thuẫn dùng việc không có điểm nhỏ hơn cùng đạt tối ưu. Nếu mã chọn tùy ý một điểm hòa, danh sách chỉ số có thể không còn là lựa chọn đơn điệu đã được chứng minh.

### Câu 5: Chi phí bình phương luôn không âm; vì sao vẫn cần a_i không âm trong bài mẫu?

**Gợi ý giải:** Chứng minh Monge có hiệu `2(P_b-P_a)(P_d-P_c)`. Phần tử không âm bảo đảm các thừa số không âm. Với `[1,2,3,-4]`, điểm chia hai nhóm đi từ `2` ở j=3 về `1` ở j=4 dù mọi chi phí đoạn là bình phương.

### Câu 6: Có thể dùng cùng mã cho D(j)=min_{k<j}(D(k)+C(k,j)) không?

**Gợi ý giải:** Không tự động. Công thức đó đọc các trạng thái cùng lớp; việc tính trạng thái giữa trước có thể đọc nguồn chưa hoàn thành. Cần một thuật toán phù hợp với phụ thuộc ấy.

### Câu 7: Nếu cost còn quét cả đoạn, thời gian có giữ O(Gn log n) không?

**Gợi ý giải:** Không theo cận của bài. Phải nhân chi phí mỗi lần tính cost vào tổng ứng viên hoặc tiền xử lý nó bằng cách phù hợp. Ví dụ dùng prefix làm chi phí bình phương tổng đoạn trở thành O(1).

### Câu 8: Nhìn opt của bản tối ưu thấy tăng có đủ kiểm tra điều kiện không?

**Gợi ý giải:** Không. Chính phạm vi đệ quy đã ép các lựa chọn theo trật tự và có thể bỏ điểm tốt hơn. Dùng bản thử đầy đủ trên dữ liệu nhỏ để tìm opt thật, rồi kết hợp với chứng minh cho toàn bộ đầu vào hợp lệ.