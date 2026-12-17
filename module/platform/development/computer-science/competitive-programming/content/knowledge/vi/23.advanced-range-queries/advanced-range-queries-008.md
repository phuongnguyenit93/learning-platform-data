# Làm quen với wavelet tree cho truy vấn thứ tự trên đoạn

Cho một mảng tĩnh và nhiều truy vấn: phần tử nhỏ thứ k trong đoạn là gì, có bao nhiêu phần tử không vượt x, hay một giá trị xuất hiện bao nhiêu lần? Sắp xếp từng đoạn từ đầu có thể tạo rất nhiều công việc lặp lại. Chỉ giữ tổng hoặc cực đại ở mỗi nút segment tree lại không đủ thông tin về thứ hạng.

**Wavelet tree** tổ chức dữ liệu theo miền giá trị. Tại mỗi nút, nó chia các phần tử thành nhóm giá trị nhỏ và nhóm giá trị lớn, đồng thời giữ một bảng đếm tiền tố để biết các vị trí của một đoạn đi về hai nhóm như thế nào.

Nhờ vậy, một truy vấn thứ k có thể đi theo một nhánh trên mỗi mức mà vẫn theo dõi đúng đoạn vị trí gốc. Với V giá trị phân biệt sau nén, một lần hỏi có cận O(log(V+1)).

Bài học xây dựng phiên bản tĩnh, dùng các bảng tiền tố số nguyên thông thường. Mục tiêu là hiểu rõ **thứ tự trong mỗi nút**, **phân hoạch ổn định** và **công thức ánh xạ đầu mút** trước khi dùng những cách lưu gọn hơn.

## 1. Mảng tĩnh và truy vấn thứ tự

Có hai trục cần phân biệt:

- **Vị trí:** một truy vấn chỉ xét phần tử nằm trong đoạn của mảng gốc.
- **Giá trị:** trong số những phần tử đó, ta muốn đếm theo ngưỡng hoặc tìm theo thứ hạng.

Ví dụ đoạn có các giá trị `[1,4,2,3,2]`. Sau khi sắp riêng các lần xuất hiện, ta có:

\[
[1,2,2,3,4].
\]

Phần tử nhỏ thứ 3 là 2. Hai số 2 chiếm hai thứ hạng khác nhau; truy vấn không chỉ xét các giá trị phân biệt.

Wavelet tree giữ thông tin đủ để tìm kết quả này mà không tạo lại bản sắp của đoạn trong mỗi lần hỏi.

### Phạm vi của phiên bản trong bài

- Mảng không thay đổi sau khi dựng cây.
- Biết toàn bộ mảng để dựng và nén giá trị.
- Có thể trả các truy vấn sau đó theo thứ tự chúng tới, không phải sắp lại query.
- Cho phép giá trị âm và trùng nhau.

Đây là một cấu trúc tĩnh. Nó không cung cấp cập nhật điểm bằng cách sửa một lá đơn giản như segment tree theo vị trí.

## 2. Bài toán mẫu

Cho mảng n phần tử, đánh số từ 1, và Q truy vấn:

| Loại | Dạng nhập | Yêu cầu |
|---:|---|---|
| 1 | `1 l r k` | In phần tử nhỏ thứ k trong đoạn đóng [l,r] |
| 2 | `2 l r x` | In số phần tử trong [l,r] có giá trị <=x |
| 3 | `3 l r x` | In số lần x xuất hiện trong [l,r] |

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- Giá trị mảng thuộc `[-10^9,10^9]`.
- `1<=l<=r<=n`.
- Với loại 1, `1<=k<=r-l+1`; k là thứ hạng bắt đầu từ 1.
- Ngưỡng hoặc giá trị x trong query thuộc `[-10^18,10^18]`.
- Không có thao tác sửa mảng.

Đầu vào gồm n Q, n giá trị và Q truy vấn. In một kết quả cho mỗi truy vấn theo thứ tự đầu vào.

```text
Input
7 7
5 1 4 2 3 2 5
1 1 7 4
1 2 6 3
2 2 6 2
3 1 7 5
2 1 3 0
1 4 4 1
2 1 7 100

Output
3
2
3
2
0
2
7
```

Query thứ hai xét `[1,4,2,3,2]`, phần tử nhỏ thứ 3 là 2. Query thứ ba đếm ba lần xuất hiện của các giá trị 1,2,2 trong cùng đoạn; nó không đếm hai khóa phân biệt `{1,2}`.

## 3. Nén giá trị nhưng giữ đủ các vị trí

Tạo danh sách giá trị phân biệt đã sắp:

\[
values[0]<values[1]<\cdots<values[V-1].
\]

Mỗi a[i] được thay bằng hạng của nó trong danh sách này. Với ví dụ:

```text
values = [1,2,3,4,5]
Mảng hạng = [4,0,3,1,2,1,4]
```

Nén giữ được dấu bằng và quan hệ thứ tự. Phần tử nhỏ thứ k theo hạng cũng là phần tử nhỏ thứ k theo giá trị thật. Khi tìm xong hạng, dùng values để trả lại giá trị gốc.

Hai lần xuất hiện của 2 có cùng hạng 1, nhưng vẫn giữ thành hai phần tử trong mảng hạng. Chỉ unique danh sách ánh xạ values, không unique mảng vị trí.

Độ sâu cây phụ thuộc V, không phụ thuộc khoảng cách giữa -10^9 và 10^9. Đối với các truy vấn thứ hạng và tần suất, giữ thứ tự đã đủ; không cần khoảng cách số học giữa các giá trị.

### Ngưỡng query không cần xuất hiện trong mảng

Có bao nhiêu giá trị phân biệt nhỏ hơn x được xác định bằng lower_bound(values,x). Có bao nhiêu giá trị phân biệt không vượt x được xác định bằng upper_bound(values,x).

Các con số này là **biên hạng**, không phải đáp án số phần tử trong đoạn. Cây sẽ đếm các lần xuất hiện có hạng trước biên đó, trong đúng đoạn được hỏi.

Nếu x nhỏ hơn mọi giá trị, biên có thể là 0; nếu lớn hơn mọi giá trị, biên có thể là V. Không ép một ngưỡng chưa có về một giá trị gần nhất rồi coi nó là một phần tử thật.

## 4. Mỗi nút chia theo miền giá trị

Một nút quản lý các hạng trong đoạn nửa mở:

\[
[low,high).
\]

Ở gốc là `[0,V)`. Nếu `high-low==1`, mọi phần tử ở nút có cùng một giá trị và nút là lá.

Nếu chưa phải lá, đặt:

\[
mid=low+(high-low)/2.
\]

Phân các phần tử hiện có tại nút thành:

- Con trái: hạng <mid, thuộc `[low,mid)`.
- Con phải: hạng >=mid, thuộc `[mid,high)`.

Hai miền có số hạng cân bằng gần nhau. **Số phần tử** ở hai con không nhất thiết cân bằng vì một giá trị có thể xuất hiện rất nhiều lần.

Dù tần suất lệch, miền hạng vẫn giảm một nửa qua mỗi mức. Độ sâu vì vậy là O(log(V+1)), không dựa vào giả thiết dữ liệu ngẫu nhiên hoặc các giá trị có tần suất ngang nhau.

### Chuỗi tại một nút có thứ tự gì?

Nút giữ một chuỗi logic gồm các phần tử mảng gốc thuộc miền giá trị của nó, theo đúng thứ tự xuất hiện gốc. Ở nút con, chuỗi là dãy con của chuỗi cha, không phải một bản được sắp tăng theo giá trị.

Ví dụ tại gốc, miền trái chứa giá trị 1,2, miền phải chứa 3,4,5:

```text
Chuỗi gốc: [5,1,4,2,3,2,5]
Chuỗi trái: [1,2,2]
Chuỗi phải: [5,4,3,5]
```

Chuỗi phải không được đổi thành `[3,4,5,5]`. Sắp lại như vậy sẽ làm quan hệ vị trí với đoạn gốc không còn đúng.

## 5. Prefix đếm nhánh trái và phân hoạch ổn định

Với chuỗi nút dài m, giữ bảng:

\[
pref[0]=0,
\qquad
pref[t]=\#\{\text{phần tử trong }t\text{ vị trí đầu đi về trái}\}.
\]

Có m+1 ô. Mỗi bước pref tăng 0 hoặc 1; `pref[m]` là tổng số phần tử của con trái.

Tại gốc của ví dụ:

```text
Giá trị:      5  1  4  2  3  2  5
Đi về trái:   0  1  0  1  0  1  0
pref:      0  0  1  1  2  2  3  3
```

pref là bảng theo **vị trí trong chuỗi nút**, không phải tổng giá trị hoặc số giá trị phân biệt.

### Vì sao phải phân hoạch ổn định?

Ổn định nghĩa là những phần tử cùng đi trái giữ thứ tự tương đối cũ, và những phần tử cùng đi phải cũng vậy.

Khi đó, t vị trí đầu của chuỗi cha có đúng pref[t] phần tử đi trái, và chúng là **pref[t] vị trí đầu của chuỗi con trái**. Tương tự, phần đi phải tạo đúng `t-pref[t]` vị trí đầu của chuỗi con phải.

Đây là lý do bảng đếm tiền tố đủ để ánh xạ đoạn. Nếu tự ý đảo các phần tử trong một nhóm sau khi tạo pref, con số pref[t] vẫn đúng về lượng nhưng không còn chỉ đúng những phần tử của tiền tố trong chuỗi con.

Trong mã, hai con trỏ ghi vào vùng trái và vùng phải được dùng để tạo phân hoạch ổn định bằng một lượt duyệt. Không cần một phép sort mới cho từng nút.

## 6. Ánh xạ đoạn từ nút cha sang nút con

Mọi đoạn query nội bộ đều nửa mở `[left,right)`, dùng chỉ số cục bộ của chuỗi ở nút hiện tại.

Số phần tử đi trái trong đoạn là:

\[
leftCount=pref[right]-pref[left].
\]

Những phần tử đó nằm ở đoạn con trái:

\[
[leftLeft,leftRight)=[pref[left],pref[right]).
\]

Những phần tử đi phải nằm ở đoạn con phải:

\[
[rightLeft,rightRight)
=[left-pref[left],\ right-pref[right]).
\]

Hai độ dài cộng lại đúng độ dài cha:

\[
leftCount+\bigl((right-left)-leftCount\bigr)=right-left.
\]

Không phải trừ một hằng số low hoặc mid khỏi hai đầu vị trí. Low,mid là biên **hạng giá trị**; left,right là biên **vị trí cục bộ**. Chúng thuộc hai trục khác nhau.

### Ví dụ truy vấn đầu vào [2,6]

Đoạn gốc là `[1,6)` nội bộ, có các giá trị `[1,4,2,3,2]`. Từ bảng pref gốc:

\[
pref[1]=0,\quad pref[6]=3.
\]

- Đoạn trái là `[0,3)`, lấy `[1,2,2]`.
- Đoạn phải là `[1,3)`, lấy `[4,3]` từ chuỗi phải `[5,4,3,5]`.

Hai nhóm chứa đủ năm lần xuất hiện của đoạn. Chúng không còn nằm ở cùng hai chỉ số 1,6 sau khi đi xuống.

Giữ nguyên left,right khi gọi một nút con có thể vừa chọn sai dữ liệu vừa truy cập ngoài bảng pref nhỏ hơn của nó. Phải ánh xạ ở mọi mức.
## 7. Tìm phần tử nhỏ thứ k bằng một nhánh mỗi mức

Tại nút hiện tại, cần phần tử thứ k trong đoạn `[left,right)`, với `1<=k<=right-left`.

Nếu nút là lá, chỉ có một giá trị trong miền. Trả hạng low, rồi đổi hạng sang giá trị thật tại giao diện ngoài.

Nếu chưa là lá, tính:

\[
c=pref[right]-pref[left].
\]

Mọi giá trị đi trái đều nhỏ hơn mọi giá trị đi phải. Vì vậy trong thứ tự tăng của các lần xuất hiện trong đoạn:

- c phần tử đầu thuộc trái.
- Các phần tử còn lại thuộc phải.

Nếu k<=c, đi trái với đoạn `[pref[left],pref[right])` và giữ k.

Nếu k>c, đi phải với đoạn `[left-pref[left],right-pref[right])` và thứ hạng mới:

\[
k'=k-c.
\]

Cần trừ c vì đã loại đúng c phần tử nhỏ hơn nằm trước phần đang xét. K là thứ hạng **trong tập ứng viên hiện tại**, không giữ nguyên thứ hạng gốc sau mọi lần đi phải.

### Theo dõi query [2,6], k=3

Tại gốc, c=3, nên phần tử thứ 3 nằm ở con trái với chuỗi đoạn `[1,2,2]`, giữ k=3.

Con trái có miền hạng `[0,2)`, chia tại 1:

- Trái là những lần xuất hiện của giá trị 1, có c=1.
- Phải là những lần xuất hiện của giá trị 2, có hai phần tử.

Vì 3>1, đi phải, đổi k thành 2. Tới lá hạng 1, trả values[1]=2.

Dù k lúc tới lá bằng 2, lá vẫn chỉ chứa một **giá trị**, có thể lặp nhiều lần. Không yêu cầu k bằng 1 ở mọi lá.

### Vì sao không đi vào một đoạn rỗng?

Nếu đi trái, k>=1 và k<=c nên c>=1. Nếu đi phải, k>c và k không vượt độ dài cha, nên k-c thuộc `1..số phần tử phải`.

Do đó query kth hợp lệ luôn đi vào một đoạn con không rỗng và giữ đúng miền thứ hạng cho tới lá. Không cần một giá trị giả cho kth của đoạn rỗng.

## 8. Đếm số phần tử có hạng nhỏ hơn một biên

Xây hàm cơ bản:

\[
countLessRank(node,left,right,t)
\]

đếm các phần tử có hạng <t trong đoạn cục bộ `[left,right)`.

Tại nút có miền `[low,high)`:

1. Đoạn query rỗng hoặc t<=low: trả 0.
2. t>=high: mọi phần tử của nút có hạng <t, trả right-left.
3. Còn lại: ánh xạ đoạn sang hai con, hỏi tiếp rồi cộng.

Một nút bị phủ hết theo **miền giá trị** trả ngay độ dài đoạn query cục bộ. Không đi qua từng lần xuất hiện để đếm.

### Vì sao cận vẫn O(log V) dù mã gọi hai con?

Ở một mức, biên t chỉ có thể nằm bên trong miền hạng của nhiều nhất một nhánh. Nhánh ở phía thấp có thể được lấy toàn bộ; nhánh ở phía cao có thể được bỏ toàn bộ.

Vì vậy có nhiều nhất một đường tiếp tục phân tách và số lượng hằng số nút trả ngay ở mỗi mức. Tổng công việc là O(log(V+1)), không phải O(V).

### Từ biên hạng tới ngưỡng giá trị thật

- Số phần tử <x: dùng `t=lower_bound(values,x)`.
- Số phần tử <=x: dùng `t=upper_bound(values,x)`.

Vị trí iterator trong values được hiểu là số hạng đứng trước biên. CountLessRank đếm các **lần xuất hiện** có hạng nhỏ hơn t, nên xử lý đúng dấu bằng.

Số lần xuất hiện đúng x bằng:

\[
count(a_i\le x)-count(a_i<x).
\]

Nếu x không có trong values, hai biên bằng nhau và hiệu bằng 0.

Dùng upper_bound(x) trực tiếp tránh phải tính x+1. Điều này cũng giúp giữ công thức khi một miền số khác cho x chạm giới hạn của kiểu.

## 9. Cách dựng với mảng làm việc và pool nút

Một cách cài dễ quan sát là mỗi nút giữ vector pref của riêng nó. Dùng hai vector hạng kích thước n làm mảng làm việc và mảng đệm khi dựng.

Trong lời gọi dựng, các phần tử của nút đang nằm trong một đoạn làm việc `[begin,end)`. Chúng đều thuộc miền hạng `[low,high)` và giữ thứ tự tương đối đúng.

Các bước:

1. Tính pref từ đoạn làm việc, đếm những hạng <mid.
2. Biết chính xác số phần tử trái, nên biết điểm tách trong mảng làm việc.
3. Duyệt đoạn cũ từ trái sang phải, ghi các phần tử nhỏ vào vùng trái và các phần tử còn lại vào vùng phải của bộ đệm.
4. Sao chép đoạn đệm về mảng làm việc.
5. Dựng hai con trên hai đoạn không giao nhau.

Việc ghi mỗi nhóm theo thứ tự gặp đảm bảo phân hoạch ổn định. Bộ đệm được dùng lại vì một lời gọi cha đã sao chép xong trước khi các con bắt đầu, và hai con chỉ thao tác trong phạm vi của chúng.

Sau khi dựng, các bảng pref và cây đủ để trả query. Mảng làm việc có thể đã đổi thứ tự theo các lớp giá trị; không dùng nó như mảng đầu vào còn nguyên để trả lời bằng vị trí gốc.

### Vị trí trong pool khác chỉ số cục bộ query

Mỗi nút có một id trong vector nodes, hai id con và miền hạng low,high. Query còn có left,right theo chuỗi **riêng** của nút, luôn bắt đầu từ 0 cho chuỗi đó.

Đoạn begin,end chỉ dùng lúc dựng để tái sử dụng một vùng mảng chung. Không cộng begin vào các chỉ số pref trong query: pref của nút đã được tạo với m+1 vị trí cục bộ.

Pool dùng chỉ số, không giữ reference qua những lời gọi có thể push_back. Một vector có thể cấp lại vùng lưu khi tăng; chỉ số nút vẫn dùng được, còn một `Node&` giữ từ trước có thể mất hiệu lực.

## 10. Chương trình C++17 đầy đủ

```cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <vector>
using namespace std;

class WaveletTree {
private:
    struct Node {
        int low;
        int high;
        int left = -1;
        int right = -1;
        vector<int> prefixLeft;
    };

    int length;
    int root;
    vector<long long> values;
    vector<Node> nodes;

    int build(vector<int>& work, vector<int>& scratch,
              int begin, int end, int low, int high) {
        int id = static_cast<int>(nodes.size());
        nodes.push_back(Node{low, high, -1, -1, {}});
        if (high - low == 1) {
            return id;
        }

        int mid = low + (high - low) / 2;
        int size = end - begin;
        nodes[id].prefixLeft.assign(size + 1, 0);
        for (int i = 0; i < size; ++i) {
            nodes[id].prefixLeft[i + 1] =
                nodes[id].prefixLeft[i] + (work[begin + i] < mid);
        }

        int split = begin + nodes[id].prefixLeft[size];
        int writeLeft = begin;
        int writeRight = split;
        for (int i = begin; i < end; ++i) {
            if (work[i] < mid) {
                scratch[writeLeft++] = work[i];
            } else {
                scratch[writeRight++] = work[i];
            }
        }
        for (int i = begin; i < end; ++i) {
            work[i] = scratch[i];
        }

        int leftChild = build(work, scratch, begin, split, low, mid);
        int rightChild = build(work, scratch, split, end, mid, high);
        nodes[id].left = leftChild;
        nodes[id].right = rightChild;
        return id;
    }

    int kthRank(int id, int left, int right, int k) const {
        const Node& node = nodes[id];
        if (node.high - node.low == 1) {
            return node.low;
        }

        int leftLeft = node.prefixLeft[left];
        int leftRight = node.prefixLeft[right];
        int countLeft = leftRight - leftLeft;
        if (k <= countLeft) {
            return kthRank(node.left, leftLeft, leftRight, k);
        }
        return kthRank(node.right,
                       left - leftLeft, right - leftRight,
                       k - countLeft);
    }

    int countLessRank(int id, int left, int right, int bound) const {
        const Node& node = nodes[id];
        if (left == right || bound <= node.low) {
            return 0;
        }
        if (node.high <= bound) {
            return right - left;
        }

        int leftLeft = node.prefixLeft[left];
        int leftRight = node.prefixLeft[right];
        return countLessRank(node.left, leftLeft, leftRight, bound)
             + countLessRank(node.right,
                             left - leftLeft, right - leftRight,
                             bound);
    }

public:
    explicit WaveletTree(const vector<long long>& input)
        : length(static_cast<int>(input.size())), values(input) {
        assert(length >= 1);
        sort(values.begin(), values.end());
        values.erase(unique(values.begin(), values.end()), values.end());
        int alphabetSize = static_cast<int>(values.size());

        vector<int> work(length);
        vector<int> scratch(length);
        for (int i = 0; i < length; ++i) {
            work[i] = static_cast<int>(
                lower_bound(values.begin(), values.end(), input[i])
                - values.begin());
        }

        nodes.reserve(2 * alphabetSize - 1);
        root = build(work, scratch, 0, length, 0, alphabetSize);
    }

    long long kth(int left, int right, int k) const {
        assert(0 <= left && left < right && right <= length);
        assert(1 <= k && k <= right - left);
        return values[kthRank(root, left, right, k)];
    }

    int countAtMost(int left, int right, long long x) const {
        assert(0 <= left && left <= right && right <= length);
        int bound = static_cast<int>(
            upper_bound(values.begin(), values.end(), x) - values.begin());
        return countLessRank(root, left, right, bound);
    }

    int countEqual(int left, int right, long long x) const {
        assert(0 <= left && left <= right && right <= length);
        int lower = static_cast<int>(
            lower_bound(values.begin(), values.end(), x) - values.begin());
        int upper = static_cast<int>(
            upper_bound(values.begin(), values.end(), x) - values.begin());
        return countLessRank(root, left, right, upper)
             - countLessRank(root, left, right, lower);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long& value : a) {
        cin >> value;
    }

    WaveletTree tree(a);
    for (int query = 0; query < q; ++query) {
        int type, left, right;
        cin >> type >> left >> right;
        --left;

        if (type == 1) {
            int k;
            cin >> k;
            cout << tree.kth(left, right, k) << '\n';
        } else if (type == 2) {
            long long x;
            cin >> x;
            cout << tree.countAtMost(left, right, x) << '\n';
        } else if (type == 3) {
            long long x;
            cin >> x;
            cout << tree.countEqual(left, right, x) << '\n';
        }
    }
    return 0;
}
```

### Vì sao các nút được dựng đều có phần tử?

Miền hạng ban đầu được tạo từ đúng những giá trị phân biệt xuất hiện trong mảng. Mỗi hạng `0..V-1` có ít nhất một lần xuất hiện.

Mỗi nút quản lý một đoạn hạng không rỗng. Khi chia miền đó thành hai đoạn hạng không rỗng, mỗi phía vẫn có những giá trị thật đã xuất hiện. Do đó build không tạo một cây con cho một miền hạng toàn vắng mặt.

Cây có V lá và V-1 nút trong, tổng 2V-1 nút. Nếu một thiết kế khác chia trên một miền số học có những giá trị hoàn toàn không xuất hiện, cần thêm quy tắc xử lý nút rỗng tương ứng; không giữ nguyên giả thiết này.

### Trường hợp V=1

Root là lá, không cấp bảng prefixLeft. Kth trả giá trị duy nhất ngay. CountLessRank gặp một trong hai điều kiện bound<=low hoặc high<=bound trước khi đọc prefixLeft.

Các biên là số nguyên, nên không có một bound nguyên nằm nghiêm ngặt bên trong miền lá `[low,low+1)`. Mã không cần truy cập con -1 trong trường hợp này.

Một mảng toàn giá trị bằng nhau là ca rất quan trọng để kiểm tra lối dừng, không chỉ là một ca dễ vì đáp án hiển nhiên.

## 11. Chứng minh ánh xạ và các truy vấn

### Bất biến của chuỗi nút

Tại gốc, chuỗi là toàn mảng theo thứ tự ban đầu. Phân hoạch ổn định đưa mỗi phần tử sang đúng miền hạng và giữ thứ tự tương đối trong từng nhóm.

Quy nạp cho thấy chuỗi ở mỗi nút đúng là dãy con gốc thuộc miền hạng của nút theo thứ tự gốc. Prefix đếm chính xác số phần tử đi trái trong mỗi tiền tố của chuỗi này.

### Bất biến của đoạn query

Giả sử `[left,right)` tại một nút biểu diễn đúng các lần xuất hiện còn liên quan tới query gốc. Tính ổn định cho biết phần đi trái là đoạn liên tiếp của chuỗi trái giữa pref[left] và pref[right]. Phần đi phải có công thức đối xứng.

Hai đoạn ánh xạ phân chia đúng mọi lần xuất hiện đang xét, không trùng và không bỏ sót. Bất biến được giữ qua mọi mức.

### Kth

Mọi giá trị bên trái nhỏ hơn mọi giá trị bên phải. Số lượng c bên trái quyết định thứ hạng k thuộc nhóm nào. Giữ k ở trái hoặc trừ c ở phải bảo toàn đúng phần tử cần tìm trong tập ứng viên.

Miền hạng giảm tới một giá trị ở lá, nên kết quả trả ra đúng giá trị thứ k, có tính đầy đủ các lần xuất hiện trùng nhau.

### Đếm theo ngưỡng

Các điều kiện bound<=low và high<=bound lần lượt chứng minh không phần tử nào hoặc mọi phần tử cục bộ thỏa hạng <bound. Trong trường hợp còn lại, hai đoạn con chia đúng tập cần xét; cộng kết quả đếm của chúng là đúng.

Dùng lower_bound hoặc upper_bound biến điều kiện giá trị thật thành đúng biên hạng. Hiệu hai cách đếm trả số lần xuất hiện đúng x.

Chứng minh không dựa vào thứ tự query. Mảng và cây không thay đổi sau dựng, nên mỗi query chỉ đọc những bảng đã có, theo đúng đoạn riêng của nó.
## 12. Thời gian dựng và bộ nhớ của phiên bản prefix số nguyên

Gọi H là độ sâu lớn nhất sau khi chia miền V hạng. Với V>=2, H không vượt `ceil(log2 V)`; với V=1, root là lá và H=0.

Ở một độ sâu, các chuỗi của những nút đang xử lý là các nhóm không giao nhau của những lần xuất hiện ban đầu. Tổng độ dài các chuỗi không vượt n.

Mỗi nút trong tạo prefix, phân hoạch và sao chép bằng số lượt tuyến tính theo độ dài chuỗi của nó. Cộng theo các mức cho thời gian dựng cây:

\[
O(n\log(V+1)).
\]

Nén giá trị cần sắp đầu vào O(n log(n+1)) và tra hạng n lần. Toàn bộ tiền xử lý có cận:

\[
O(n\log(n+1)+n\log(V+1)),
\]

có thể gộp thành O(n log(n+1)) vì V<=n.

### Chi phí mỗi query

- Kth đi một nhánh mỗi mức: O(log(V+1)).
- CountLessRank chỉ có một nhánh bị cắt theo biên giá trị ở mỗi mức: O(log(V+1)).
- CountAtMost thêm một upper_bound trên values: vẫn O(log(V+1)).
- CountEqual thực hiện hai biên và hai lượt đếm: cùng cận O(log(V+1)).

Không có thêm một tìm kiếm nhị phân bên ngoài cho kth. Cây trực tiếp chọn nửa chứa thứ hạng cần tìm bằng số lượng c ở mỗi bước.

### Prefix chiếm nhiều hơn một bit cho mỗi lần xuất hiện

Mỗi nút trong dài m giữ m+1 số int trong prefixLeft. Tổng các độ dài m trên mọi nút trong không vượt nH, và tổng số ô thêm do dấu +1 không vượt V-1.

Vì vậy cận bộ nhớ của bảng là:

\[
O(n\log(V+1)+V)
\]

**ô số nguyên**, cùng O(V) bản ghi nút, O(n) dữ liệu và hai mảng làm việc trong lúc dựng. Tổng vẫn theo O(n log(V+1)) ô với V<=n.

Độ sâu lời gọi dựng hoặc query là O(log(V+1)). Các vector work và scratch được giải phóng khi constructor kết thúc; bảng prefix và pool nút tiếp tục được giữ để trả truy vấn.

Với n=V=200000, H<=18, cận số ô prefix không quá `200000*18+199999=3799999`. Nếu int dùng 4 byte, riêng các ô đó khoảng 15,2 triệu byte.

Còn có gần 400000 bản ghi Node, mỗi bản ghi chứa các trường chỉ số và một đối tượng vector; từng vector có vùng cấp phát riêng. Các phần quản lý đó cùng mảng giá trị, đầu vào và bộ đệm không được bỏ khỏi đánh giá bộ nhớ.

Không kết luận vừa một giới hạn bộ nhớ chặt chỉ từ phép tính dung lượng payload prefix. Cách cài dạng phẳng, giữ các bảng theo mức hoặc cấu trúc lưu bit kèm rank có thể có hệ số khác, nhưng là những thiết kế riêng cần kiểm tra.

### Không nhầm với một biểu diễn wavelet gọn theo bit

Wavelet tree có thể được trình bày bằng các bit phân nhánh và cấu trúc rank để giảm dung lượng. Bản này lưu trực tiếp số đếm tiền tố bằng int để dễ hiểu và cài đặt.

Do đó không báo bộ nhớ của mã là n log V **bit**. Nó đang dùng n log V **số nguyên**, cộng phần quản lý nút. Sự khác biệt về đơn vị có thể quyết định chương trình vượt bộ nhớ hay không.

## 13. Các truy vấn thứ tự suy ra từ những thao tác đã có

Trên một đoạn có m phần tử:

### Phần tử lớn thứ k

Chuyển thành phần tử nhỏ thứ:

\[
m-k+1,
\]

với điều kiện `1<=k<=m`. Các lần xuất hiện trùng vẫn chiếm đầy đủ thứ hạng.

### Số phần tử trong một khoảng giá trị

Với A<=B:

\[
count(A\le a_i\le B)
=count(a_i\le B)-count(a_i<A).
\]

Lấy upper_bound(B) và lower_bound(A) để có hai biên hạng, rồi hỏi CountLessRank. Không cần A-1, hữu ích khi A có thể nằm ở đầu miền kiểu số.

Nếu A>B và giao diện cho phép đầu vào đó, tập giá trị cần đếm là rỗng; xử lý riêng theo hợp đồng thay vì trừ hai số rồi trả một kết quả âm.

### Giá trị lớn nhất không vượt x trong đoạn

Gọi c là số phần tử <=x. Nếu c=0, không có đáp án. Nếu c>0, phần tử nhỏ thứ c chính là giá trị lớn nhất <=x.

### Giá trị nhỏ nhất không nhỏ hơn x trong đoạn

Gọi t là số phần tử <x. Nếu t=m, không có đáp án. Nếu t<m, phần tử nhỏ thứ t+1 là giá trị nhỏ nhất >=x.

Các bước dùng số lượng từ **đúng đoạn query**, không phải vị trí của x trong toàn bộ values để làm k. Giá trị nhỏ nhất toàn mảng không nhất thiết xuất hiện trong đoạn đang hỏi.

Không dùng số 0 làm dấu không có đáp án, vì 0 có thể là giá trị thật. Chọn một cờ hoặc cách xuất được đề quy định.

### Không phải chỉ số gốc của phần tử

Kth trong mã trả giá trị. Nếu nhiều lần xuất hiện bằng nhau, nó không chọn hoặc trả một chỉ số gốc duy nhất theo quy tắc riêng.

Muốn truy vết vị trí, cần thêm cơ chế ánh xạ ngược hoặc dữ liệu vị trí tương ứng, cùng quy tắc khi nhiều phần tử bằng nhau. Không lấy low ở lá như một chỉ số mảng: low là hạng giá trị.

## 14. Cấu trúc này khác các cây quen thuộc ở đâu?

| Hướng tổ chức | Trục chia chính | Thông tin giữ |
|---|---|---|
| Segment tree tổng hoặc max thông thường | Vị trí | Một số đại lượng gộp của mỗi đoạn vị trí |
| Merge sort tree | Vị trí | Dãy giá trị đã sắp ở mỗi nút vị trí |
| Wavelet tree tĩnh của bài | Giá trị hoặc hạng | Prefix đếm ánh xạ đoạn vị trí xuống các miền giá trị |

Một segment tree chỉ lưu tổng và max không trả được thứ k nói chung, vì nhiều phân bố khác nhau có cùng hai đại lượng đó. Cần thông tin chi tiết hơn về tần suất hoặc thứ tự.

Merge sort tree có thể đếm theo ngưỡng bằng phân rã query thành các nút vị trí rồi tìm biên trong các dãy sắp. Bản thông thường có thêm chi phí tìm kiếm trong nhiều dãy. Wavelet tree dùng ánh xạ trực tiếp để theo một biên giá trị hoặc một thứ hạng qua các mức.

Không sao chép cách cập nhật điểm của segment tree vị trí vào wavelet tree tĩnh. Thay một a[i] có thể đổi nhánh của nó ở nhiều mức và làm các bảng prefix cùng vị trí trong các chuỗi con thay đổi.

### So với một lượt quét offline

Nếu chỉ có các query đếm theo một ngưỡng trên mảng tĩnh và được phép sắp query, một lượt quét cùng Fenwick có thể là lời giải đơn giản hơn, thường tiết kiệm bộ nhớ.

Wavelet tree dựng một cấu trúc dùng lại cho nhiều dạng truy vấn và trả từng query mà không đổi lịch. Đây là một điểm hữu ích khi query cần được xử lý theo thứ tự tới sau khi mảng tĩnh đã được biết.

Cần đánh giá tổng chi phí tiền xử lý, bộ nhớ và loại query thật sự yêu cầu. Có cấu trúc trả O(log V) không có nghĩa phải dùng nó cho bài chỉ cần tổng đoạn bằng prefix O(1).

### Wavelet matrix không chỉ là đổi tên lớp

Có một cách lưu khác tổ chức các bit theo từng mức, thường gọi là wavelet matrix. Nó thay bố trí dữ liệu và cách tính độ lệch giữa các phần của mức.

Ý tưởng rank trên prefix vẫn liên quan, nhưng công thức chuyển vị trí cần đúng với bố trí đó. Không ghép phép ánh xạ của một wavelet matrix vào mã nút riêng ở bài mà không định nghĩa lại offset và ý nghĩa chuỗi mỗi mức.

## 15. Những lỗi cài đặt làm sai ánh xạ

### Dùng prefix có kích thước m thay vì m+1

Query có thể có right=m. Cần đọc pref[m] là số phần tử đi trái trong toàn chuỗi. Chỉ cấp m ô làm truy cập biên phải không hợp lệ.

pref[0] cũng có nghĩa thật: số phần tử của tiền tố rỗng là 0. Không bỏ ô này rồi thêm hàng loạt điều kiện đặc biệt chưa được kiểm tra ở mọi nhánh.

### Trộn đoạn đóng và nửa mở

Đầu vào [l,r] 1-based phải thành [l-1,r) nội bộ. Đổi cả hai đầu thành l-1,r-1 rồi dùng như đoạn nửa mở sẽ bỏ phần tử cuối.

Một query chỉ một phần tử là ca tốt nhất để kiểm tra: đoạn nội bộ phải dài 1, không rỗng.

### Dùng pref[right-1] theo thói quen prefix bao gồm chỉ số

Trong quy ước của bài, pref[t] chứa t phần tử đầu, không chứa vị trí t. Số phần tử đi trái trong [left,right) là pref[right]-pref[left], không phải pref[right-1]-pref[left-1].

Lập bảng chỉ vài phần tử trước khi viết công thức, rồi giữ cùng quy ước ở mọi nút.

### Không phân hoạch ổn định

Tạo pref đúng rồi sort nhóm trái hoặc nhóm phải làm đoạn được ánh xạ không còn là những phần tử gốc cần hỏi. Query toàn nút có thể vẫn đúng vì tần suất toàn nhóm không đổi, nhưng query con theo vị trí sẽ sai.

Thử nhiều đoạn hẹp chứ không chỉ toàn mảng. Giá trị xen kẽ nhỏ, lớn và các nhóm có nhiều giá trị khác nhau giúp làm lộ việc đổi thứ tự.

### Giữ hai đầu cũ khi đi xuống

Độ dài chuỗi con nhỏ hơn cha. Truy vấn phải đổi thành hai đoạn theo pref ở mỗi bước. Giữ nguyên hai đầu có thể gây cả lỗi đáp án lẫn truy cập ngoài vector.

### Đi sang phải nhưng không trừ countLeft

K là thứ hạng trong tập còn lại. Những phần tử trái đã chiếm countLeft thứ hạng trước, nên bỏ chúng phải giảm k. Lỗi này có thể không lộ nếu chỉ hỏi k=1 hoặc các giá trị nhỏ đều đi trái.

### Cho rằng tới lá thì phải còn k=1

Một lá có thể chứa nhiều bản sao. Tìm phần tử thứ 3 trong `[5,5,5]` vẫn tới lá 5 với k=3 và phải trả 5.

### Dùng lower_bound cho điều kiện <=x

lower_bound(x) cho biên các giá trị <x, còn upper_bound(x) cho biên <=x. Với `[5,5]`, đếm <=5 phải trả 2, không phải 0.

### Thay giá trị bằng hạng trong đầu ra

KthRank trả hạng nén. Phải truy cập values[hạng] để trả giá trị thật, đặc biệt khi có số âm hoặc khoảng cách giá trị lớn.

### Giữ reference vào pool qua lời gọi build

Build con có thể push thêm nút. Nếu vector bị cấp lại vùng nhớ, reference cũ tới nodes[id] có thể không còn hợp lệ. Mã giữ id và gán hai chỉ số con sau khi đệ quy, truy cập lại bằng id.

Reserve giúp giảm cấp lại, nhưng cách cài đúng không nên dựa vào một giả thiết ngầm rằng reserve luôn đủ cho mọi bản sửa về sau.

## 16. Các ca có đáp án suy được

Mỗi hàng là một mảng độc lập. Đoạn trong bảng là đoạn đóng 1-based.

| Mảng | Query | Kết quả | Điều cần kiểm tra |
|---|---|---|---|
| `[7]` | kth [1,1], k=1 | 7 | Một giá trị, root là lá |
| `[5,5,5]` | kth [1,3], k=3 | 5 | Nhiều bản sao ở một lá |
| `[5,5,5]` | count <=5 trên [1,3] | 3 | Dấu bằng và biên hạng V |
| `[5,5,5]` | frequency 4 trên [1,3] | 0 | Giá trị chưa xuất hiện |
| `[-4,0,-4,9]` | kth [1,4], k=2 | -4 | Số âm và trùng |
| `[-4,0,-4,9]` | kth [2,4], k=3 | 9 | k bằng độ dài đoạn |
| `[9,1,8,2,7]` | kth [2,4], k=2 | 2 | Đoạn hẹp, ổn định vị trí |
| `[9,1,8,2,7]` | count <=7 trên [2,5] | 3 | Nhiều nhánh giá trị |
| `[1,2,3,4,5]` | kth [2,4], k=1 | 2 | Biên trái |
| `[5,4,3,2,1]` | kth [2,4], k=3 | 4 | Thứ tự giảm |
| `[5,1,4,2,3,2,5]` | frequency 2 trên [2,6] | 2 | Ví dụ đầy đủ |
| `[5,1,4,2,3,2,5]` | count <=0 trên [1,7] | 0 | Ngưỡng dưới min |
| `[5,1,4,2,3,2,5]` | count <=100 trên [1,7] | 7 | Ngưỡng trên max |

Nếu query đếm ở giao diện nội bộ cho phép đoạn rỗng [t,t), kết quả phải là 0 với mọi ngưỡng. Kth không được gọi trên đoạn rỗng hoặc với k ngoài `1..độ dài`.

Nếu Q=0, chương trình vẫn có thể dựng cây nhưng không in gì. Chi phí dựng không biến mất chỉ vì không có query; một bản thực hành có thể trả sớm nếu không cần dùng cấu trúc.

### Kích thước miền giá trị không phải lũy thừa của 2

Thử V bằng 1,2,3,5,7,8,9. Với V lẻ, số hạng ở hai nửa chênh một; query vẫn dựa trên mid và prefix thật, không giả định hai phía có cùng số phần tử.

Thử một giá trị xuất hiện rất nhiều và nhiều giá trị khác chỉ xuất hiện một lần. Các chuỗi con có thể lệch mạnh về số phần tử nhưng độ sâu theo miền hạng vẫn đúng.

## 17. Đối chiếu độc lập bằng sao chép đoạn

Với n nhỏ, tính trực tiếp từng query từ mảng gốc:

- Kth: sao chép đoạn, sort, lấy phần tử tại chỉ số k-1.
- CountAtMost: duyệt đoạn, đếm điều kiện <=x.
- CountEqual: duyệt đoạn, đếm dấu bằng.

Bộ đối chiếu không dựng các prefix ánh xạ, nên tránh cùng sao chép một lỗi vị trí từ chương trình tối ưu.

Một miền nhỏ có thể liệt kê mọi mảng n từ 1 tới 6 trên các giá trị `{-1,0,1}`. Với mỗi mảng:

1. Thử mọi đoạn không rỗng.
2. Với mỗi đoạn, thử mọi k hợp lệ.
3. Thử các ngưỡng trong `{-2,-1,0,1,2}`.
4. So cả ba thao tác của wavelet tree với bản trực tiếp.

Bổ sung những mảng có V=5 hoặc V=7, vì miền ba giá trị không kiểm tra đủ độ sâu của một cây nhiều mức. Thêm các giá trị thật như `-10^9`, `10^9` để phát hiện việc trả hạng thay giá trị.

### Quan sát một nút để tìm lỗi ánh xạ

Trên bản kiểm tra nhỏ, giữ hoặc in chuỗi logic của nút trong lúc dựng. Với mỗi tiền tố t:

- pref[0] phải bằng 0.
- pref[t+1]-pref[t] phải là 0 hoặc 1.
- pref[m] phải bằng số phần tử gửi trái.
- Các phần tử trái trong t vị trí đầu phải chính là pref[t] phần tử đầu của chuỗi trái.

Điều kiện cuối kiểm tra tính ổn định, mạnh hơn chỉ kiểm tra tổng số lượng ở hai con.

Nếu một query sai, ghi đường đi gồm miền hạng, đoạn cục bộ, countLeft và k trước/sau mỗi mức. Tìm mức đầu tiên đoạn ánh xạ không còn chứa đúng các phần tử của query gốc.

Không giữ log từng nút hoặc quét lại mọi đoạn trong bản nộp rồi vẫn báo query O(log V). Những công việc đó là thiết kế gỡ lỗi cho dữ liệu nhỏ.

Các ca và cách đối chiếu trong bài được trình bày để tự kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 18. Những tính chất giúp kiểm tra thêm

### Đếm bị chặn bởi độ dài đoạn

Với đoạn dài m:

\[
0\le countAtMost(x)\le m,
\qquad 0\le countEqual(x)\le m.
\]

Tăng x không làm countAtMost giảm. Một ngưỡng dưới min trả 0, ngưỡng không nhỏ hơn max trả m.

Một chương trình luôn trả 0 vẫn qua một số cận này, nên cần cả đáp án suy được và bản đối chiếu.

### Quan hệ giữa kth và các hàm đếm

Nếu y là phần tử nhỏ thứ k:

\[
count(a_i<y)<k\le count(a_i\le y).
\]

Dấu trái nghiêm ngặt giữ đúng khi nhiều phần tử bằng nhau chiếm những thứ hạng liên tiếp. Không yêu cầu count(a_i<=y) phải đúng bằng k.

Ví dụ `[2,2,2]`, k=1 trả y=2, nhưng count<=2 bằng 3 là hoàn toàn đúng.

### Kth tăng theo thứ hạng trong cùng đoạn

Với k<m:

\[
kth(k)\le kth(k+1).
\]

Hai kết quả có thể bằng nhau. Kth(1) phải là min đoạn, kth(m) phải là max đoạn.

Tổng countEqual(x) trên mọi giá trị phân biệt toàn mảng phải bằng m cho từng đoạn. Việc kiểm tra bằng cách duyệt mọi x chỉ dành cho miền nhỏ, không phải một truy vấn mới có cận logarit của cấu trúc.

### Ánh xạ qua một hàm tăng nghiêm ngặt

Nếu biến đổi mọi giá trị bằng cùng một hàm tăng nghiêm ngặt, với kiểu số còn an toàn:

- Thứ hạng của các lần xuất hiện giữ nguyên.
- Kết quả kth được biến đổi theo cùng hàm.
- Tần suất của giá trị tương ứng giữ nguyên.

Đây là một cách kiểm tra phần nén và giải nén. Ví dụ chuyển x thành 10x+7 trên một miền nhỏ làm hạng không trùng với giá trị thật và dễ phát hiện việc in nhầm hạng.

### Không áp dụng tính đơn điệu sai cho đoạn

Mở rộng đoạn làm số phần tử <=x không giảm, nhưng kth tại một k cố định có thể thay đổi xuống thấp khi thêm một giá trị nhỏ. Không giả định kết quả kth chỉ tăng khi đoạn dài hơn.

Một tính chất dùng làm chuẩn kiểm tra cũng cần được chứng minh; nếu không, bộ kiểm tra có thể báo một kết quả đúng là sai.

## 19. Quy trình triển khai wavelet tree tĩnh

1. Chốt mảng tĩnh, loại truy vấn và thứ hạng k đánh từ 1 hay 0.
2. Nén giá trị, giữ bảng giải nén và đủ n lần xuất hiện.
3. Định nghĩa chuỗi ở một nút là dãy con theo thứ tự gốc trong miền hạng của nó.
4. Tạo prefix m+1 ô và phân hoạch ổn định theo điểm giữa hạng.
5. Suy hai đoạn con bằng số phần tử trái trước left và right.
6. Với kth, giữ hoặc giảm k đúng theo số lượng bị loại.
7. Với ngưỡng, dùng lower_bound/upper_bound để phân biệt < và <=.
8. Xử lý V=1 và đoạn đếm rỗng trước khi đọc bảng hoặc nút con không tồn tại.
9. Tính bộ nhớ theo các số nguyên prefix và phần quản lý từng nút.
10. Đối chiếu mọi đoạn nhỏ bằng bản sort/quét trực tiếp, rồi kiểm tra các họ kích thước và giá trị lớn.

Nếu query toàn mảng đúng nhưng các đoạn hẹp sai, kiểm tra tính ổn định và hai đầu cục bộ. Nếu kth sai chủ yếu ở các giá trị lớn, kiểm tra có trừ countLeft khi đi phải và có giải nén kết quả hay không.

Nếu chỉ sai khi x bằng một giá trị thật, kiểm tra lower_bound so với upper_bound. Nếu mảng toàn một giá trị gây truy cập sai, kiểm tra điều kiện lá và thứ tự các nhánh trả sớm.

Nếu MLE, trước hết đếm số ô prefix, metadata và cấp phát vector; không đổi prefix sang kiểu quá nhỏ khiến số lượng vượt miền. Bản tĩnh cơ bản có chi phí lưu trữ thật sự theo n log V số nguyên, và cần được chọn phù hợp với ngân sách đề.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Wavelet tree của bài chia chủ yếu theo vị trí hay giá trị?

**Gợi ý giải:** Nó chia miền hạng giá trị. Đoạn vị trí của query được ánh xạ bằng các bảng prefix ở từng mức, thay vì trực tiếp chia đôi vị trí mảng gốc.

### Câu 2: Vì sao không được sort chuỗi ở mỗi nút con?

**Gợi ý giải:** Cần giữ thứ tự tương đối gốc trong từng nhóm để pref[t] biểu diễn đúng tiền tố của chuỗi con. Sort có thể giữ tổng tần suất nhưng phá ánh xạ những đoạn vị trí hẹp.

### Câu 3: Đoạn con phải của [left,right) được tính thế nào?

**Gợi ý giải:** Là `[left-pref[left],right-pref[right])`. Mỗi đầu mút bớt đi số phần tử trước nó đã sang trái, còn lại số vị trí đi phải trước biên đó.

### Câu 4: Khi đi phải trong kth, vì sao phải đổi k thành k-countLeft?

**Gợi ý giải:** Có countLeft phần tử nhỏ hơn ở nhóm trái đứng trước toàn bộ nhóm phải. Bỏ chúng đi thì thứ hạng trong tập ứng viên còn lại giảm đúng số đó.

### Câu 5: Tới lá mà k vẫn lớn hơn 1 có phải lỗi không?

**Gợi ý giải:** Không. Lá đại diện một giá trị có thể lặp nhiều lần. Mọi thứ hạng hợp lệ trong những bản sao đó đều trả cùng giá trị.

### Câu 6: Đếm <=x dùng lower_bound hay upper_bound của values?

**Gợi ý giải:** Dùng upper_bound để lấy biên hạng sau mọi giá trị <=x. Lower_bound chỉ cho các giá trị nhỏ hơn x.

### Câu 7: Mã có thể sửa a[p] bằng một cập nhật lá đơn giản không?

**Gợi ý giải:** Không trong phiên bản tĩnh này. Đổi giá trị có thể đổi nhánh của một lần xuất hiện qua nhiều mức và làm các prefix cùng vị trí cục bộ thay đổi. Cập nhật cần một thiết kế khác.

### Câu 8: CountLessRank gọi hai con ở một nút thì vì sao không thành O(V)?

**Gợi ý giải:** Ngưỡng t chỉ cắt bên trong một miền con. Các nhánh hoàn toàn ở dưới ngưỡng được đếm ngay, các nhánh ở trên bị loại ngay. Chỉ có một đường tiếp tục phân tách qua các mức.

### Câu 9: Bộ nhớ của bản prefix int có phải O(n log V) bit không?

**Gợi ý giải:** Không. Nó dùng O(n log(V+1)) ô số nguyên, cộng bản ghi nút và các mảng khác. Một biểu diễn bit kèm rank là một thiết kế gọn khác, không phải dữ liệu đang lưu trong mã này.

### Câu 10: Cây có trả được query theo thứ tự tới sau khi mảng đã được dựng không?

**Gợi ý giải:** Có. Cây tĩnh không cần sắp lại query. Nhưng mảng phải giữ nguyên theo hợp đồng, và các tham số query phải nằm trong miền hợp lệ của từng hàm.