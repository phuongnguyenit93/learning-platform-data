# Lưu phiên bản bằng persistent segment tree

Segment tree thông thường ghi đè các node khi cập nhật. Sau một lần gán tại vị trí p, những tổng trên đường từ lá tới gốc đã thay đổi; nếu chỉ giữ một mảng cây, ta không còn truy vấn được trạng thái trước đó.

Persistent segment tree giữ nhiều phiên bản bằng cách tạo node mới cho phần bị thay đổi và chia sẻ những nhánh còn nguyên. Với cập nhật một điểm, chỉ O(log n) node cần được tạo, thay vì sao chép cả cây O(n). Một phiên bản được nhận diện bởi chỉ số gốc riêng, còn những node đã công bố cho các phiên bản cũ được giữ bất biến.

Bài này trình bày sao chép đường đi, cập nhật từ một phiên bản bất kỳ, truy vấn tổng và ứng dụng tìm giá trị nhỏ thứ k trong đoạn qua hiệu hai gốc tiền tố. Các chương trình dùng C++17, với các quy ước phiên bản và chỉ số được nêu rõ. Kết quả ví dụ là giá trị đối chiếu suy ra từ thao tác, không phải báo cáo đã chạy hoặc nộp chương trình lên hệ thống chấm.

## 1. Phiên bản là một trạng thái logic hoàn chỉnh

Cho mảng ban đầu:

```text
Phiên bản 0: [2, 1, 4, 3].
```

Gán vị trí 1 thành 5, dựa trên phiên bản 0:

```text
Phiên bản 1: [2, 5, 4, 3].
```

Tiếp tục gán vị trí 3 thành -2, nhưng vẫn dựa trên phiên bản 0:

```text
Phiên bản 2: [2, 1, 4, -2].
```

Phiên bản 2 không tự bao gồm thay đổi của phiên bản 1. Nó là một nhánh khác của lịch sử từ cùng phiên bản gốc.

Các tổng toàn mảng lần lượt là 10, 14, 5. Truy vấn phiên bản 0 sau khi tạo hai bản mới vẫn phải trả 10.

### 1.1. Chỉ lưu thời điểm không khôi phục được dữ liệu đã ghi đè

Một biến `version++` kèm cập nhật cây tại chỗ chỉ đánh số những thay đổi, không giữ những trạng thái cũ. Muốn truy vấn lịch sử, phải lưu đủ dữ liệu cho các phiên bản ấy bằng một cơ chế cụ thể.

Sao chép toàn mảng hoặc toàn cây trước mỗi lần sửa là một cách đúng nhưng tốn O(n) thời gian và bộ nhớ mỗi phiên bản. Path copying tận dụng việc cập nhật điểm chỉ ảnh hưởng một đường trong cây để giảm chi phí này.

### 1.2. Những mức khả năng cần phân biệt

- Có thể truy vấn các bản cũ nhưng chỉ cập nhật bản mới nhất: thường gọi là persistence một phần.
- Có thể truy vấn và cập nhật từ bất kỳ bản đã có để tạo nhánh mới: thường gọi là full persistence.
- Kết hợp hai phiên bản bất kỳ thành một phiên bản mới: là yêu cầu mạnh hơn, không tự có từ hai khả năng trên.

Chương trình tổng trong bài cho phép cập nhật từ bất kỳ gốc đã tồn tại. Nó không cung cấp một phép “gộp hai lịch sử” có xung đột ở cùng vị trí. Muốn làm việc đó cần định nghĩa cách gộp và thuật toán tương ứng.

## 2. Mỗi gốc nhìn thấy một cây, toàn bộ bộ nhớ là đồ thị chia sẻ

Với đoạn đóng `[0,n-1]`, mỗi node chứa:

```text
sum = tổng các phần tử của đoạn.
left = chỉ số node con trái.
right = chỉ số node con phải.
```

Một bảng roots giữ:

```text
roots[v] = chỉ số node gốc của phiên bản v.
```

Node không cần lưu biên nếu hàm đệ quy truyền hai biên tương ứng. Mỗi gốc luôn được diễn giải trên cùng miền chỉ số trong một ứng dụng cụ thể.

### 2.1. Chia sẻ nhánh không bị sửa

Cập nhật vị trí 1 trong mảng bốn phần tử chỉ ảnh hưởng:

```text
[0,3] -> [0,1] -> [1,1].
```

Tạo ba node mới cho ba đoạn ấy. Nhánh `[2,3]` giữ nguyên nên gốc mới trỏ tới đúng node cũ của nhánh đó. Lá `[0,0]` cũng được dùng chung.

```text
Gốc phiên bản 0              Gốc phiên bản 1 mới
        |                           |
  trái cũ, phải cũ             trái mới, phải cũ
        |                           |
  lá 0 cũ, lá 1 cũ            lá 0 cũ, lá 1 mới
```

Hai gốc khác nhau có thể trỏ tới cùng một node con. Nhìn từ một gốc, cấu trúc vẫn là cây trên các đoạn; nhìn toàn bộ kho node qua mọi gốc, đó là một đồ thị có hướng không chu trình với các nhánh được chia sẻ.

### 2.2. Vì sao node cũ phải bất biến?

Nếu gốc mới và gốc cũ cùng trỏ tới nhánh `[2,3]`, một lần sửa trực tiếp nhánh ấy sẽ làm cả hai phiên bản thay đổi. Chia sẻ chỉ đúng khi những node đã thuộc phiên bản công bố không bị ghi đè.

Quy tắc:

```text
Muốn thay một node của bản cũ:
    tạo bản sao node trước;
    chỉ sửa bản sao;
    giữ các liên kết không đổi trỏ tới node cũ.
```

Sau khi tạo xong gốc mới, các node mới cũng được xem là bất biến đối với những cập nhật tiếp theo.

### 2.3. Chỉ sao chép biến gốc chưa phải sao chép đường đi

```cpp
int newRoot = oldRoot;
```

chỉ làm hai biến giữ cùng chỉ số. Điều đó hợp lệ nếu muốn tạo một bí danh của cùng trạng thái chưa thay đổi. Nhưng cập nhật tại chỗ qua newRoot vẫn sửa đúng những node mà oldRoot nhìn thấy.

Tương tự, sao chép node gốc nhưng sửa tại chỗ một con cũ bên dưới vẫn làm hỏng bản cũ. Phải sao chép **mọi node trên đường bị thay đổi**, không chỉ gốc hoặc lá.

## 3. Cập nhật một điểm bằng path copying

Với một gốc old đại diện đoạn `[L,R]`, muốn gán vị trí p thành x:

1. Sao chép node old thành node mới cur.
2. Nếu là lá, đặt sum của cur bằng x rồi trả cur.
3. Nếu p nằm bên trái, đệ quy từ con trái của old để nhận con trái mới; cur giữ con phải cũ.
4. Nếu p nằm bên phải, làm đối xứng.
5. Tính sum của cur từ hai con mà cur đang trỏ tới.
6. Trả chỉ số cur cho lời gọi cha.

Ở gốc, chỉ số trả về được thêm vào roots như một phiên bản mới.

### 3.1. Tại sao không cần sao chép nhánh còn lại?

Cập nhật chỉ một vị trí. Mọi phần tử của nhánh không chứa p không đổi, nên tổng và cấu trúc của nó vẫn đúng. Gốc mới có thể dùng nguyên node cũ ở nhánh ấy.

Việc gộp hai tổng không làm thay đổi hai node con; nó chỉ đọc chúng để ghi sum của node mới. Những nhánh cũ vẫn được mọi phiên bản khác sử dụng an toàn.

### 3.2. Gán và cộng tại điểm khác nhau ở lá

Nếu thao tác là gán x:

```text
newLeaf.sum = x.
```

Nếu thao tác là cộng delta:

```text
newLeaf.sum = oldLeaf.sum + delta.
```

Các bước sao chép và tính lại tổ tiên giống nhau, nhưng ngữ nghĩa cập nhật không giống. Không đặt tổng lá bằng delta trong một bài yêu cầu cộng, hoặc cộng x vào giá trị cũ trong một bài yêu cầu gán.

### 3.3. Số node mới

Cây chia đôi có độ sâu không quá `ceil(log2 n)` với n dương. Một cập nhật điểm đi qua một node mỗi mức, tạo không quá:

```text
ceil(log2 n) + 1 node.
```

Nếu n bằng 1, mỗi cập nhật chỉ tạo một lá mới. Với n không phải lũy thừa của 2, một số đường ngắn hơn đường khác; cận trên vẫn đúng.

Nếu gán cùng giá trị đã có, mã đơn giản vẫn có thể tạo một đường mới biểu diễn cùng mảng. Điều đó đúng nhưng tốn thêm node. Một tối ưu trả lại gốc cũ khi không đổi cần được thiết kế nhất quán; không phải điều kiện để persistence hoạt động.

## 4. Truy vấn không tạo node và không ghi đè dữ liệu

Với phiên bản v, bắt đầu từ roots[v]. Truy vấn tổng đoạn giống segment tree thông thường:

```text
Không giao: trả 0.
Phủ hoàn toàn: trả sum của node.
Giao một phần: truy vấn hai con rồi cộng.
```

Vì bài cập nhật điểm không có lazy, con luôn có tổng đúng của phiên bản mà gốc đang trỏ tới. Query chỉ đọc, không cần push và không cấp phát node.

### 4.1. Hai phiên bản chia sẻ một con vẫn truy vấn riêng được

Một truy vấn phiên bản 0 và một truy vấn phiên bản 1 có thể đi tới cùng node ở một nhánh không đổi. Node ấy có cùng ý nghĩa đoạn và cùng giá trị trong cả hai phiên bản, nên chia sẻ kết quả là đúng.

Ở nhánh đã đổi, đường đi xuất phát từ mỗi gốc dẫn tới những node khác nhau, nên vẫn nhận được các giá trị riêng của từng bản.

### 4.2. Không tự dùng chỉ số phiên bản làm chỉ số node

roots[v] là một phần tử trong kho node, thường khác v. Một cập nhật tạo nhiều node nhưng chỉ tạo một phiên bản. Số node và số phiên bản tăng theo tốc độ khác nhau.

Mọi truy vấn và cập nhật phải lấy gốc qua bảng roots. Truy cập trực tiếp pool[version] chỉ tình cờ đúng ở một vài trường hợp nhỏ, không có ý nghĩa theo thiết kế.
## 5. C++17: cập nhật từ bất kỳ phiên bản và truy vấn tổng

### 5.1. Đầu vào và quy ước phiên bản

Đầu vào gồm n, q, mảng ban đầu và q lệnh:

```text
SET v p x: từ phiên bản v, tạo một phiên bản mới bằng cách gán a[p] = x;
           in mã phiên bản mới.
SUM v l r: in tổng a[l..r] trong phiên bản v.
```

Phiên bản 0 là mảng ban đầu. Các lệnh SET tạo mã 1, 2, 3, ... theo thứ tự xuất hiện, dù chúng chọn phiên bản nền nào. SUM không tạo phiên bản.

Giới hạn:

```text
1 <= n <= 200000
0 <= q <= 200000
|a[i]|, |x| <= 10^9
0 <= p < n; 0 <= l <= r < n
v là một mã phiên bản đã tồn tại trước lệnh đang xét.
```

Bài minh họa giả định giới hạn bộ nhớ cho phép kho node, chẳng hạn 256 MiB. Đoạn truy vấn là đoạn đóng, không có cập nhật đoạn hoặc lazy.

### 5.2. Kho node dùng chỉ số

Các node được lưu trong một vector. Trường left, right và roots giữ chỉ số nguyên, nên khi vector cấp phát lại, các chỉ số vẫn diễn giải đúng trong vector mới.

Một tham chiếu như `Node &cur = pool[index]` có thể mất hiệu lực nếu lời gọi đệ quy sau đó push_back làm vector cấp phát lại. Vì vậy mã dưới đây không giữ tham chiếu tới một phần tử pool qua thao tác cấp phát. Nó sao chép một Node vào biến cục bộ trước khi push và truy cập lại theo chỉ số sau khi đệ quy trả về.

`reserve` giúp giảm cấp phát lại nhưng không thay thế nguyên tắc an toàn này. Một ước lượng reserve thiếu không được làm chương trình trở thành sai.

### 5.3. Chương trình đầy đủ

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class PersistentSumTree {
    struct Node {
        long long sum = 0;
        int left = 0;
        int right = 0;
    };

    int n;
    vector<Node> pool;

    int makeNode(const Node &value) {
        pool.push_back(value);
        return int(pool.size()) - 1;
    }

    int cloneNode(int old) {
        Node copy = pool[old];
        return makeNode(copy);
    }

    int build(int left, int right, const vector<long long> &a) {
        int current = makeNode(Node{});
        if (left == right) {
            pool[current].sum = a[left];
            return current;
        }

        int middle = left + (right - left) / 2;
        int first = build(left, middle, a);
        int second = build(middle + 1, right, a);
        pool[current].left = first;
        pool[current].right = second;
        pool[current].sum = pool[first].sum + pool[second].sum;
        return current;
    }

    int assign(int old, int left, int right,
               int position, long long value) {
        int current = cloneNode(old);
        if (left == right) {
            pool[current].sum = value;
            return current;
        }

        int middle = left + (right - left) / 2;
        if (position <= middle) {
            int oldChild = pool[old].left;
            int newChild = assign(oldChild, left, middle, position, value);
            pool[current].left = newChild;
        } else {
            int oldChild = pool[old].right;
            int newChild = assign(oldChild, middle + 1, right,
                                  position, value);
            pool[current].right = newChild;
        }

        int first = pool[current].left;
        int second = pool[current].right;
        pool[current].sum = pool[first].sum + pool[second].sum;
        return current;
    }

    long long query(int node, int left, int right,
                    int queryLeft, int queryRight) const {
        if (queryRight < left || right < queryLeft) return 0;
        if (queryLeft <= left && right <= queryRight) {
            return pool[node].sum;
        }
        int middle = left + (right - left) / 2;
        return query(pool[node].left, left, middle,
                     queryLeft, queryRight)
             + query(pool[node].right, middle + 1, right,
                     queryLeft, queryRight);
    }

public:
    PersistentSumTree(int size, int maximumUpdates) : n(size) {
        int height = 0;
        int power = 1;
        while (power < n) {
            power *= 2;
            ++height;
        }
        size_t expected = size_t(2) * n
                        + size_t(maximumUpdates) * (height + 1);
        pool.reserve(expected);
        pool.push_back(Node{}); // Node 0 khong thuoc cay da build.
    }

    int buildInitial(const vector<long long> &a) {
        return build(0, n - 1, a);
    }

    int pointSet(int oldRoot, int position, long long value) {
        return assign(oldRoot, 0, n - 1, position, value);
    }

    long long rangeSum(int root, int left, int right) const {
        return query(root, 0, n - 1, left, right);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    PersistentSumTree tree(n, q);
    vector<int> roots;
    roots.reserve(q + 1);
    roots.push_back(tree.buildInitial(a));

    for (int step = 0; step < q; ++step) {
        string type;
        cin >> type;
        if (type == "SET") {
            int version, position;
            long long value;
            cin >> version >> position >> value;
            int newRoot = tree.pointSet(roots[version], position, value);
            roots.push_back(newRoot);
            cout << roots.size() - 1 << '\n';
        } else {
            // Dau vao bao dam thao tac con lai la SUM.
            int version, left, right;
            cin >> version >> left >> right;
            cout << tree.rangeSum(roots[version], left, right) << '\n';
        }
    }
}
```

### 5.4. Ví dụ có lịch sử phân nhánh

Đầu vào:

```text
4 7
2 1 4 3
SUM 0 0 3
SET 0 1 5
SUM 1 0 3
SET 0 3 -2
SUM 2 0 3
SUM 0 0 3
SUM 1 1 2
```

Đầu ra cần có:

```text
10
1
14
2
5
10
9
```

Lệnh SET thứ hai lấy nền phiên bản 0, nên phiên bản 2 vẫn giữ giá trị 1 tại vị trí 1. Phiên bản 1 tiếp tục có tổng 14; SUM của nó không bị cập nhật nhánh khác ảnh hưởng.

Hai dòng 1 và 2 là mã phiên bản được tạo, không phải tổng hoặc chỉ số node. Không coi mọi dòng đầu ra đều có cùng ý nghĩa nếu quy định thao tác khác nhau.

### 5.5. Chứng minh bất biến phiên bản

Sau build, roots[0] nhìn thấy đúng mảng đầu vào. Giả sử mọi gốc đã công bố đều đúng và các node của chúng chưa bị sửa.

Trong SET, mỗi node trên đường tới p được sao chép. Ở lá mới, giá trị được gán đúng; các nhánh không chứa p vẫn trỏ tới node cũ biểu diễn đúng phần mảng không đổi. Khi đệ quy trở về, tổng node mới bằng tổng hai con đúng.

Do đó gốc mới biểu diễn đúng phiên bản nền chỉ thay vị trí p. Vì không ghi vào node cũ, mọi gốc đã tồn tại vẫn biểu diễn đúng mảng của nó. Quy nạp theo số SET chứng minh bất biến cho toàn bộ lịch sử phân nhánh.

Query cộng những đoạn con rời nhau của đúng gốc được chọn. Các node cũ và mới đều thỏa cùng bất biến tổng, nên truy vấn trả đúng phiên bản yêu cầu.

## 6. Chi phí thời gian, số node và bộ nhớ

Gọi U là số lần SET. Build một cây đầy đủ với n lá thật có `2n - 1` node. Chương trình còn dành một node 0, nên sau build có 2n ô đang dùng.

Mỗi SET tạo tối đa `ceil(log2 n) + 1` node. Tổng số node có cận:

```text
2n + U*(ceil(log2 n) + 1).
```

Các thao tác truy vấn không tạo node. roots có U + 1 phần tử, kể cả phiên bản ban đầu.

### 6.1. Thời gian

Build O(n). Cập nhật một điểm và truy vấn một đoạn đều có cận O(1 + log n), với các phép cộng và truy cập node hằng số. Tổng thời gian `O(n + q*(1 + log n))` cho chương trình chính.

Không sao chép một vector toàn cây khi gọi SET. Nếu tham số pool hoặc cây được truyền bằng giá trị ở một chỗ, cận path copying có thể bị phá bởi việc sao chép không cần thiết ấy.

### 6.2. Byte mỗi node và phần dung lượng dự trữ

Trên một môi trường thường gặp, Node gồm một long long 8 byte và hai int 4 byte, tổng 16 byte. Cần dùng sizeof(Node) theo hiện thực thật nếu tính bộ nhớ chính xác, vì bố trí kiểu còn phụ thuộc căn chỉnh.

Với n và U cùng bằng 200000, `ceil(log2 n) = 18`, số node có cận:

```text
400000 + 200000*19 = 4200000.
```

Nếu mỗi node 16 byte, riêng dữ liệu node khoảng 67.2 triệu byte, xấp xỉ 64 MiB. Còn roots, mảng đầu vào, vector và các phần bộ nhớ khác.

Trong chương trình, reserve dùng q như một cận trên của U để tránh cấp phát lại nhiều lần. Vì reserve cấp dung lượng theo cận ấy ngay cả khi nhiều lệnh là SUM, lượng bộ nhớ được giữ có thể lớn hơn số node đã thật sự tạo.

Nếu bộ nhớ chặt, có thể đọc trước để biết U, cấp theo dữ liệu thật, hoặc chọn chính sách kho node khác. Cần tính thêm bộ nhớ giữ lệnh khi đọc trước. Không đánh giá chỉ theo pool.size() rồi quên pool.capacity() có thể đã được reserve lớn.

### 6.3. Cận giá trị tổng

Mọi giá trị trong các phiên bản có trị tuyệt đối không quá `10^9` vì chỉ gán những giá trị trong miền đó. Tổng một đoạn có trị tuyệt đối không vượt `n*10^9`, tối đa `2*10^14`, nên long long phù hợp.

Nếu đổi SET thành cộng delta, giá trị một phần tử có thể tăng qua nhiều lần cập nhật. Khi ấy phải tính lại cận theo số cập nhật trên một nhánh phiên bản, không dùng nguyên cận của bài gán.

### 6.4. Chỉ số kho node và giới hạn cấp phát

Theo giới hạn trên, số node dưới vài triệu nên int chứa được chỉ số. Với một bài có số phiên bản lớn hơn nhiều, cần kiểm tra tổng node trước khi chọn kiểu chỉ số và trước khi nhân để tính reserve.

Mã chuyển phép tính expected sang size_t trước phép nhân. Đặt biến kết quả kiểu rộng nhưng để `U*(height+1)` được tính trong int có thể tràn ở những giới hạn khác trước khi gán.

Các node được chia sẻ nên không được giải phóng chỉ vì một phiên bản hết dùng nếu những phiên bản khác còn trỏ tới chúng. Kho node trong bài giữ mọi node đến khi chương trình kết thúc; nó không hiện thực thu gom hoặc đếm tham chiếu để giải phóng từng phần.
## 7. Một cách dùng khác: phiên bản tiền tố của bảng tần suất

Trong ví dụ tổng, miền cây là **vị trí mảng** và mỗi phiên bản là một mảng sau gán. Một ứng dụng phổ biến khác đổi ý nghĩa của cả cây và phiên bản:

```text
Miền cây: các giá trị theo thứ tự tăng sau nén tọa độ.
Lá: tần suất của một giá trị.
root[t]: bảng tần suất của t phần tử đầu của dãy gốc.
```

Mảng gốc trong ứng dụng này được đánh số từ 1 đến n. Phiên bản root[0] là bảng mọi tần suất bằng 0. Khi đọc a[t], từ root[t - 1] cộng 1 vào lá mang giá trị a[t] để tạo root[t].

Mỗi lần thêm một phần tử tạo O(log M) node mới, với M là số giá trị phân biệt. Hai bản sao cùng giá trị tăng cùng một lá, không bị loại khỏi tần suất.

### 7.1. Hiệu hai tiền tố cho riêng đoạn [l,r]

Số lần xuất hiện của một giá trị trong đoạn vị trí `[l,r]` bằng:

```text
Tần suất của nó trong tiền tố r
trừ tần suất của nó trong tiền tố l - 1.
```

Điều này áp dụng cho mọi khoảng giá trị mà một node biểu diễn. Vì vậy, khi đồng thời đi xuống root[r] và root[l - 1], có thể tính số phần tử trong từng nhánh của đoạn [l,r] bằng hiệu hai trường count tương ứng.

Không cần tạo một cây hiệu thật. Chỉ giữ hai chỉ số node và trừ những số đếm cần đọc ở từng mức, nên không tạo thêm node cho truy vấn.

### 7.2. Hai trục vị trí và giá trị

Cần giữ rõ:

- l, r là các vị trí của đoạn trong dãy gốc; chúng chọn **hai phiên bản**.
- Các biên của node cây là khoảng **giá trị nén**; chúng hướng phép tìm thứ k.

Nếu xây các gốc trên miền vị trí rồi dùng l, r như một khoảng giá trị, công thức không còn trả câu hỏi mong muốn. Tên biến root chưa nói phiên bản lưu theo trục nào.

### 7.3. Ví dụ

Cho:

```text
a = [5, 1, 5, 2, 1]
coordinate = [1, 2, 5].
```

Các bảng tần suất tiền tố theo thứ tự coordinate:

| t | Các phần tử đầu đã tính | Tần suất tại 1, 2, 5 |
|---:|---|---|
| 0 | Rỗng | `[0,0,0]` |
| 1 | `[5]` | `[0,0,1]` |
| 2 | `[5,1]` | `[1,0,1]` |
| 3 | `[5,1,5]` | `[1,0,2]` |
| 4 | `[5,1,5,2]` | `[1,1,2]` |
| 5 | `[5,1,5,2,1]` | `[2,1,2]` |

Đoạn `[2,4]` có các giá trị `[1,5,2]`. Hiệu root[4] trừ root[1] về mặt tần suất là:

```text
[1,1,2] - [0,0,1] = [1,1,1].
```

Giá trị nhỏ thứ 2 là 2. Thứ tự xuất hiện trong đoạn không ảnh hưởng truy vấn nhỏ thứ k theo giá trị, nhưng l và r vẫn giới hạn đúng các đối tượng được phép xét.

## 8. Tìm nhỏ thứ k bằng hai gốc

Với hai node đang biểu diễn cùng khoảng giá trị:

```text
before = node thuộc root[l - 1].
after  = node thuộc root[r].
```

Số phần tử của đoạn vị trí nằm trong con trái là:

```text
leftCount = count[leftChild(after)] - count[leftChild(before)].
```

- Nếu k không lớn hơn leftCount, đáp án nằm ở nửa giá trị thấp, đi trái ở **cả hai gốc**.
- Nếu k lớn hơn, bỏ leftCount phần tử thấp hơn, trừ nó khỏi k rồi đi phải ở cả hai gốc.

Tới lá, trả nhãn giá trị gốc của lá đó.

### 8.1. Vì sao hiệu count không âm?

Mọi đối tượng trong tiền tố l - 1 cũng nằm trong tiền tố r khi `1 <= l <= r <= n`. Tần suất tại mỗi giá trị và mỗi khoảng giá trị của root[r] không nhỏ hơn root[l - 1].

Hiệu vì thế là tần suất thật của riêng đoạn, không âm, và tổng ở gốc bằng `r - l + 1`. Đó là điều kiện để bỏ nửa trái theo số lượng và điều chỉnh hạng.

Chỉ kiểm tra tổng hiệu ở gốc dương chưa đủ nếu lấy hai phiên bản tùy ý. Hai bảng có thể có tổng khác nhau nhưng một vài lá hiệu âm; khi ấy phép tìm theo hạng không được chứng minh.

### 8.2. Phải kiểm tra k trước khi đi xuống

Hạng hợp lệ là:

```text
1 <= k <= r - l + 1.
```

Nếu k bằng 0, âm hoặc vượt số phần tử, không có kết quả. Một hàm đi xuống vẫn luôn chọn được một nhánh không có nghĩa nó tìm được một phần tử thật.

Với giá trị trùng, một lá có thể chiếm nhiều hạng. Ví dụ đoạn có `[1,5,5]`: hạng 2 và 3 cùng trả giá trị 5, nhưng vẫn có ba phần tử của đa tập.

### 8.3. Bất biến hạng trong khoảng giá trị

Ở mỗi bước:

```text
Hai node đang xét cùng một miền giá trị.
Hiệu count của chúng là số phần tử đoạn [l,r] trong miền ấy.
1 <= k <= số lượng đó.
```

Nửa trái và nửa phải phân hoạch miền giá trị theo thứ tự. Khi đi phải, trừ số lượng nửa trái giữ đúng hạng của đáp án trong miền mới. Các hiệu không âm giúp bất biến được bảo toàn.

Có O(log M) mức, mỗi mức chỉ đọc số đếm và chọn một nhánh. Không gọi lại một truy vấn số lượng đoạn đầy đủ ở mỗi mức, nên thời gian O(1 + log M), không phải O(log^2 M).

## 9. C++17: truy vấn nhỏ thứ k trong đoạn của dãy tĩnh

### 9.1. Quy định

Đầu vào:

```text
n q
n giá trị a[1], ..., a[n]
q dòng l r k
```

Mỗi truy vấn in giá trị nhỏ thứ k trong a[l..r], tính đủ các bản sao. Nếu k không hợp lệ, in INVALID. Các biên l, r luôn hợp lệ.

```text
1 <= n <= 200000
0 <= q <= 200000
|a[i]| <= 10^12
1 <= l <= r <= n
|k| <= 10^18.
```

Không có cập nhật phần tử a sau khi xây các gốc tiền tố.

### 9.2. Node 0 là một đoạn có toàn tần suất 0

Không cần build mọi lá bằng 0. Dùng node 0 với count bằng 0 và cả hai con bằng 0. Khi một đoạn chưa có phần tử nào, node 0 biểu diễn tổng bằng 0 cho đoạn đó.

Mỗi lời gọi vẫn biết miền giá trị qua left, right. Node 0 không tự mang một khoảng duy nhất; nó là một biểu diễn dùng chung cho mọi đoạn toàn 0. Khi cần tăng một lá trong đoạn ấy, sao chép node 0 rồi tạo các node mới dọc đường.

Không sửa count hoặc con của node 0. Nó được chia sẻ bởi rất nhiều nhánh và root[0]. Sửa node ấy làm mọi vùng rỗng và phiên bản cũ bị thay đổi.

### 9.3. Chương trình đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class PersistentFrequencyTree {
    struct Node {
        int left = 0;
        int right = 0;
        int count = 0;
    };

    int valueCount;
    vector<Node> pool;

    int add(int old, int left, int right, int position) {
        Node copy = pool[old];
        pool.push_back(copy);
        int current = int(pool.size()) - 1;
        ++pool[current].count;

        if (left == right) return current;

        int middle = left + (right - left) / 2;
        if (position <= middle) {
            int oldChild = pool[old].left;
            int newChild = add(oldChild, left, middle, position);
            pool[current].left = newChild;
        } else {
            int oldChild = pool[old].right;
            int newChild = add(oldChild, middle + 1, right, position);
            pool[current].right = newChild;
        }
        return current;
    }

public:
    PersistentFrequencyTree(int distinctValues, int numberOfInsertions)
        : valueCount(distinctValues) {
        int height = 0;
        int power = 1;
        while (power < valueCount) {
            power *= 2;
            ++height;
        }
        pool.reserve(size_t(1)
                     + size_t(numberOfInsertions) * (height + 1));
        pool.push_back(Node{});
    }

    int insert(int oldRoot, int position) {
        // 0 <= position < valueCount, valueCount >= 1.
        return add(oldRoot, 0, valueCount - 1, position);
    }

    int kth(int beforeRoot, int afterRoot, long long k) const {
        int total = pool[afterRoot].count - pool[beforeRoot].count;
        if (k <= 0 || k > total) return -1;

        int before = beforeRoot;
        int after = afterRoot;
        int left = 0;
        int right = valueCount - 1;

        while (left < right) {
            int middle = left + (right - left) / 2;
            int firstBefore = pool[before].left;
            int firstAfter = pool[after].left;
            int leftCount = pool[firstAfter].count
                          - pool[firstBefore].count;

            if (k <= leftCount) {
                before = firstBefore;
                after = firstAfter;
                right = middle;
            } else {
                k -= leftCount;
                before = pool[before].right;
                after = pool[after].right;
                left = middle + 1;
            }
        }
        return left;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n + 1);
    vector<long long> coordinate;
    coordinate.reserve(n);
    for (int i = 1; i <= n; ++i) {
        cin >> a[i];
        coordinate.push_back(a[i]);
    }

    sort(coordinate.begin(), coordinate.end());
    coordinate.erase(unique(coordinate.begin(), coordinate.end()),
                     coordinate.end());
    int m = int(coordinate.size());

    PersistentFrequencyTree tree(m, n);
    vector<int> roots(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        int position = int(lower_bound(coordinate.begin(),
                                       coordinate.end(), a[i])
                           - coordinate.begin());
        roots[i] = tree.insert(roots[i - 1], position);
    }

    for (int query = 0; query < q; ++query) {
        int left, right;
        long long k;
        cin >> left >> right >> k;
        int position = tree.kth(roots[left - 1], roots[right], k);
        if (position == -1) cout << "INVALID\n";
        else cout << coordinate[position] << '\n';
    }
}
```

Hàm kth kiểm tra tổng hiệu, nhưng vẫn có một tiền điều kiện mạnh hơn: hai gốc được truyền đúng thứ tự tiền tố l - 1, r như nơi gọi, nên hiệu của mọi khoảng giá trị đều không âm. Hàm không chứng nhận điều ấy cho hai gốc tùy ý của những bảng tần suất không bao hàm nhau.

### 9.4. Ví dụ

Đầu vào:

```text
5 5
5 1 5 2 1
1 5 3
2 4 2
1 3 2
4 5 1
2 2 2
```

Đầu ra cần có:

```text
2
2
5
1
INVALID
```

Hai truy vấn đầu xét những đoạn khác nhau nhưng cùng trả 2. Đoạn `[1,3]` có đa tập `[1,5,5]`, nên hạng 2 là 5. Truy vấn cuối chỉ có một phần tử nên hạng 2 không tồn tại.

### 9.5. Chi phí và miền số

Nén giá trị tốn O(n log n), mỗi phần tử thêm vào một gốc mới tốn O(1 + log M), mỗi truy vấn tốn O(1 + log M). Tổng:

```text
O(n log n + (n + q)*(1 + log M)) thời gian.
O(n + M + n*(1 + log M)) bộ nhớ.
```

Kho node không build cây 0 đầy đủ, nên dùng tối đa `1 + n*(ceil(log2 M) + 1)` node. Với M bằng 1, mỗi phần tử chỉ tạo một node mới và mọi truy vấn hợp lệ trả cùng một giá trị.

count ở mỗi node không vượt n nên int đủ theo giới hạn. Giá trị nhãn a[i] có thể âm hoặc lớn, dùng long long và chỉ so sánh để nén. Hạng k cũng dùng long long để đọc cả trường hợp ngoài miền rất lớn.

Với n và M tối đa 200000, cận node khoảng 3.8 triệu. Nếu Node ba int chiếm 12 byte trên môi trường đang xét, dữ liệu node khoảng 45.6 triệu byte, cộng các mảng đầu vào, tọa độ và roots. Kiểm tra sizeof(Node), capacity và giới hạn thật trước khi dùng một ước lượng byte để kết luận đủ bộ nhớ.
## 10. Khi nào được lấy hiệu hai gốc?

Persistence giữ trạng thái cũ. Nó không tự cho mọi trạng thái một phép trừ có ý nghĩa.

### 10.1. Tổng và tần suất có tính cộng được

Với bảng tần suất tiền tố, mỗi lần mở rộng thêm đúng một phần tử. Số lượng trong đoạn vị trí bằng hiệu số lượng của hai tiền tố, nên có thể trừ count tại mọi node cùng miền giá trị.

Tương tự, một tổng trọng số cộng dồn có thể được lấy hiệu để thu trọng số của những đối tượng thuộc phần giữa hai tiền tố, nếu các gốc được xây đúng ý nghĩa ấy.

Nếu hai phiên bản chỉ là hai mảng sau các lần gán tùy ý, hiệu tổng của chúng trên một đoạn vẫn tính được về mặt số học, nhưng nó chỉ là chênh lệch tổng hai trạng thái. Nó không tự đại diện cho một đoạn thời gian, một tập con đối tượng hoặc một bảng tần suất không âm.

### 10.2. Min và max không có phép trừ tương ứng

Nếu mỗi root[t] chỉ lưu min của một tiền tố, không thể lấy `min(root[r]) - min(root[l - 1])` để ra min của đoạn `[l,r]`.

Ví dụ tiền tố đầu có min 1, tiền tố dài hơn cũng có min 1; đoạn giữa có thể chứa giá trị nhỏ nhất 5 hoặc 100. Hai số min tiền tố không xác định được min của phần bị tách.

Một persistent segment tree vẫn có thể lưu min và truy vấn min **trong một phiên bản** bằng cách gộp node. Điều không có là suy công thức hiệu hai tiền tố cho min như với tổng.

### 10.3. Tổng hiệu dương chưa đủ cho kth

Xét hai bảng tần suất trên hai giá trị:

```text
Bảng trước: [2,0].
Bảng sau:   [0,3].
Hiệu:       [-2,3], tổng hiệu bằng 1.
```

Mỗi bảng riêng đều là tần suất không âm, nhưng bảng sau không chứa toàn bộ đối tượng của bảng trước. Hiệu có một ô âm, nên không phải đa tập có một phần tử. Không dùng tổng hiệu bằng 1 để kết luận gọi kth với k bằng 1 là hợp lệ theo nghĩa chọn một đối tượng.

Các gốc tiền tố trong chương trình tránh được điều này vì mỗi bước chỉ tăng một lá, không xóa hoặc di chuyển phần tử. Phép tìm trên hai gốc dựa trên giả thiết bao hàm ở từng khoảng, không chỉ trên hai số tổng ở gốc.

### 10.4. Bài dãy tĩnh và bài cập nhật vị trí là hai mô hình

Chương trình kth xây root[t] từ các phần tử ở vị trí 1 đến t của một dãy cố định. Nếu đổi a[p], mọi bảng tiền tố từ p trở đi có thể cần đổi, không chỉ root[p].

Tạo một phiên bản mới của **một bảng tần suất** sau khi đổi một phần tử không tự duy trì toàn bộ các bảng tiền tố dùng cho mọi đoạn `[l,r]`. Muốn hỗ trợ cập nhật vị trí và truy vấn thứ k trong đoạn cần một thiết kế nhiều chiều hoặc cách xử lý khác theo ràng buộc.

Đừng ghép giao diện SET của chương trình tổng với giao diện kth của chương trình tiền tố rồi kết luận đã giải được cả bài động. Hai chương trình dùng cùng kỹ thuật sao chép đường nhưng ý nghĩa node, phiên bản và truy vấn khác nhau.

## 11. Các ứng dụng tiếp theo của cùng cơ chế phiên bản

### 11.1. Đếm giá trị trong một khoảng cho đoạn vị trí

Với gốc tần suất tiền tố, muốn đếm số phần tử của a[l..r] nằm trong khoảng giá trị `[x,y]`, có thể:

1. Dùng lower_bound của x và upper_bound của y để xác định các tọa độ được nhận.
2. Truy vấn tổng tần suất trên khoảng tọa độ ấy ở root[r].
3. Trừ kết quả tương ứng ở root[l - 1].

Nếu không có tọa độ nào trong `[x,y]`, trả 0 mà không gọi một truy vấn với miền đảo. Nếu đề có x lớn hơn y, phải xử lý theo quy định, không tự coi một khoảng không hợp lệ là một truy vấn bình thường.

Cần phân biệt số giá trị phân biệt trong đoạn với số phần tử có giá trị trong khoảng. Tần suất cộng đủ mọi bản sao, nên hai mục tiêu ấy không giống nhau.

### 11.2. Nhiều truy vấn chung lịch sử cập nhật

Một hệ thao tác có thể tạo nhiều nhánh từ phiên bản cũ rồi hỏi tổng tại bất kỳ nhánh nào. Kho node chia sẻ những vùng không đổi, nên bộ nhớ phụ thuộc số đường được cập nhật chứ không phải n nhân toàn bộ số phiên bản.

Tuy nhiên, nếu hai nhánh lần lượt sửa rất nhiều vị trí, số node mới vẫn tăng theo tổng số cập nhật trên cả hai nhánh. Không phải mọi phần tử có cùng giá trị ở hai phiên bản đều tự dùng chung node: mã path copying không so cấu trúc để hợp nhất những nhánh tình cờ bằng nhau.

### 11.3. Sao chép một phiên bản không có thay đổi

Có thể tạo một mã phiên bản mới chỉ bằng:

```cpp
roots.push_back(roots[sourceVersion]);
```

Hai mã trỏ tới cùng một gốc và cùng mảng. Việc sao chép bí danh này tốn O(1) và không tạo node, miễn những cập nhật về sau vẫn sao chép đường thay vì sửa các node đang chia sẻ.

Một phiên bản là một cặp gồm mã người dùng và gốc tương ứng; không bắt buộc mỗi mã có một node gốc khác nhau. Những phiên bản bằng nhau về dữ liệu cũng không bắt buộc dùng cùng một gốc nếu trước đó chúng đã được tạo qua những cập nhật khác nhau.

### 11.4. Truy vấn so sánh hai phiên bản

Nếu hai gốc có cùng chỉ số node, toàn bộ đoạn mà node biểu diễn giống nhau và có thể bỏ qua khi một thuật toán cần tìm nơi hai phiên bản khác nhau. Nếu chỉ số khác nhau, chưa thể kết luận giá trị logic của đoạn khác nhau: một phép gán lại cùng giá trị có thể tạo node mới nhưng vẫn giữ cùng dữ liệu.

Tương tự, cùng sum không chứng minh hai đoạn có cùng dãy giá trị. `[1,3]` và `[2,2]` có cùng tổng nhưng khác tại cả hai vị trí. Muốn kiểm tra một quan hệ mạnh hơn tổng bằng nhau, phải lưu hoặc duyệt thông tin đủ cho quan hệ ấy.

Các tối ưu bỏ qua dựa vào đồng nhất chỉ số node là đúng theo chia sẻ bất biến; các tối ưu dựa vào một thống kê như sum cần một chứng minh khác.

## 12. Persistent lazy propagation cần bất biến mạnh hơn

Hai chương trình trong bài chỉ cập nhật một điểm, không có tag chờ. Khi thêm cập nhật đoạn, việc sao chép phải bao phủ cả những node bị sửa do đẩy tag, không chỉ những node nằm trực tiếp trong đoạn cập nhật.

### 12.1. Push của cây thường có thể làm hỏng phiên bản cũ

Giả sử hai phiên bản chia sẻ một node con. Cây thường có thể đẩy tag xuống bằng cách sửa sum và tag của node con ấy tại chỗ. Trong cấu trúc persistent, thao tác đó làm phiên bản khác nhìn thấy thay đổi mà nó chưa từng nhận.

Ngay cả một query có push tại chỗ cũng có thể sửa node dùng chung. Vì vậy tên gọi “truy vấn chỉ đọc” ở mức bài toán không chứng minh hàm hiện thực không làm hỏng lịch sử.

### 12.2. Hai hướng tổ chức thường cần xem xét

Một hướng cập nhật là sao chép node hiện tại, và khi cần push thì sao chép các con sẽ bị thay đổi rồi áp dụng tag trên các bản mới. Các con không bị sửa tiếp tục được chia sẻ. Phải hợp thành tag mới sau tag cũ đúng thứ tự như với lazy thông thường.

Một hướng truy vấn là không push vào bộ nhớ dùng chung, mà mang theo tác động của các tag tổ tiên bằng tham số hoặc tính trực tiếp ảnh hưởng lên kết quả đoạn. Khi làm vậy, thứ tự tag tổ tiên và tag trong node vẫn phải được xác định từ bất biến, nhất là với gán và cộng không giao hoán.

Có thể có những hiện thực khác, nhưng đều phải giữ nguyên nguyên tắc node thuộc phiên bản cũ không bị thay đổi. Nếu một query chủ động tạo các node mới để đẩy tag, phải tính số node và bộ nhớ thêm của query ấy; không tiếp tục dùng cận “chỉ cập nhật mới tạo node” của chương trình không lazy.

### 12.3. Không sao chép toàn bộ cây để né push sai

Sao chép toàn cây trước mỗi thao tác có thể khôi phục tính độc lập phiên bản nhưng làm cập nhật thành O(n), mất lợi ích path copying. Cách sửa đúng cần xác định chính xác những node bị ghi trong thao tác và tạo bản sao cho chúng theo một cận đã chứng minh.

Bài này không cung cấp một lớp persistent lazy hoàn chỉnh. Khi đề cần cập nhật đoạn, phải thiết kế và kiểm tra lại mapping, composition, push bất biến và số node, thay vì thêm nguyên lazy từ một cây thường vào hai chương trình cập nhật điểm.

## 13. So sánh với các cách giữ lịch sử khác

| Cách tổ chức | Điểm phù hợp | Chi phí hoặc giới hạn cần tính |
|---|---|---|
| Sao chép toàn mảng mỗi phiên bản | n và số bản đều nhỏ, làm mô hình đối chiếu | O(n) thời gian và bộ nhớ mỗi bản |
| Persistent segment tree | Truy cập nhiều bản, tạo nhánh, truy vấn đoạn | Node mới theo số cập nhật và độ sâu |
| Xử lý truy vấn theo thời gian thuận | Mọi bản cần hỏi theo thứ tự tăng và chỉ cần trạng thái hiện tại | Có thể dùng một cấu trúc thường nếu tổ chức offline phù hợp |
| Duyệt cây phiên bản với rollback | Đọc trước được quan hệ phiên bản, giữ một trạng thái đang duyệt | Phải ghi và phục hồi mọi thay đổi khi rời nhánh |
| Lưu nhật ký rồi phát lại | Ít truy vấn lịch sử hoặc có điểm chụp thưa | Thời gian phục hồi có thể theo số cập nhật cần phát lại |

Persistence giữ nhiều gốc để truy cập độc lập mà không cần hoàn tác nhánh hiện tại trước khi hỏi một bản khác. Rollback giữ một lịch sử thay đổi đang có hiệu lực rồi trở về mốc trước theo thứ tự được thiết kế.

### 13.1. Snapshot rollback không tự là gốc persistent

Một số nguyên bằng chiều dài lịch sử của rollback chỉ có ý nghĩa trên lịch sử hiện hành. Sau khi bỏ nhánh rồi thực hiện những thay đổi khác, cùng chiều dài có thể đại diện một trạng thái hoàn toàn khác.

Ngược lại, roots[v] trong kho node bất biến vẫn trỏ tới đúng trạng thái v chừng nào các node đó còn tồn tại và không bị sửa. Đây là hai hợp đồng truy cập khác nhau dù cả hai đều có thể xuất hiện trong bài toán phiên bản.

### 13.2. Khi một lượt quét đơn giản đã đủ

Nếu tất cả phiên bản là những tiền tố cập nhật theo một trục tăng và mọi truy vấn được phép sắp lại theo thời điểm, có thể xử lý bằng một cây thường, trả lời khi quét tới đúng thời điểm rồi lưu kết quả về thứ tự gốc.

Khi đó không nhất thiết cần giữ mọi gốc. Nếu truy vấn cần lấy đồng thời hai bảng tiền tố theo giá trị để tìm thứ k trong đoạn, hoặc cần đi qua nhiều nhánh cập nhật mà không tổ chức lại như một lượt tăng, phải xem cấu trúc yêu cầu cụ thể.

Chọn persistence vì nó phục vụ quyền truy cập lịch sử mà đề cần, rồi tính tài nguyên. Không dùng việc có “phiên bản” trong đề như một lý do duy nhất để chấp nhận kho hàng triệu node mà không so với các cách xử lý khác.
## 14. Quy trình thiết kế một lời giải persistent

### Bước 1: Viết nghĩa của một phiên bản và miền cây

Một phiên bản là mảng sau một lệnh, tiền tố các phần tử hay một bảng tần suất? Lá đại diện vị trí gốc hay giá trị nén? Nếu có hai trục, ghi rõ trục nào chọn gốc và trục nào được chia đôi trong cây.

Đây là bước quyết định phép truy vấn có ý nghĩa. Cùng một cấu trúc Node với sum hoặc count không làm các cách dùng khác nhau tự tương đương.

### Bước 2: Chốt quyền tạo và truy cập phiên bản

Chỉ cập nhật bản mới nhất hay được chọn một bản cũ làm nền? Truy vấn có cần đồng thời hai gốc không? Tạo bản sao không sửa có cấp mã phiên bản mới không? Những quy tắc này quyết định bảng roots và cách đọc lệnh.

Trong chương trình tổng, mã tăng theo số SET, không theo số mọi lệnh. Trong chương trình tiền tố, root[t] có nghĩa t phần tử đầu, không có SET tùy ý giữa các truy vấn.

### Bước 3: Liệt kê mọi nơi có ghi dữ liệu

Build tạo dữ liệu mới. Update chỉ sửa những node vừa cấp phát. Query không sửa pool trong hai chương trình không lazy.

Kiểm tra cả những hàm phụ như pull, push nếu bổ sung lazy, hoặc một hàm tối ưu tự sửa con. Chỉ một lần ghi nhầm vào node chia sẻ cũng có thể làm nhiều phiên bản cũ thay đổi cùng lúc.

### Bước 4: Xác định những nhánh có thể chia sẻ

Với cập nhật điểm, chỉ một đường chứa vị trí thay đổi. Nhánh còn lại giống hệt bản nền nên dùng chung. Nếu một thao tác thay nhiều vị trí hoặc sửa các tag của nhiều con, phải đếm các node mới theo thao tác thực tế ấy.

Không cố sao chép số node cố định theo trí nhớ nếu công thức cập nhật đã thay đổi. Cận O(log n) cho một điểm xuất phát từ việc đi một nhánh ở mỗi mức.

### Bước 5: Chốt hợp đồng của node 0

Trong cây tổng đã build đầy đủ, node 0 chỉ là ô dự trữ không được dùng như một phần tử thật. Trong cây tần suất khởi đầu rỗng, node 0 là đoạn mọi tần suất 0 và được chia sẻ ở mọi mức.

Hai quy ước có thể đều dùng chỉ số 0 nhưng không có cùng vai trò. Node rỗng của bài tổng bằng 0 cũng không tự là node rỗng đúng cho min, nơi phần tử trung hòa thường cần giá trị khác hoặc một cờ rỗng.

### Bước 6: Chứng minh thao tác trên một hoặc nhiều gốc

Với một gốc, dùng bất biến segment tree và tính bất biến node cũ. Với hai gốc, cần thêm chứng minh tại sao phép hiệu biểu diễn đúng dữ liệu cần hỏi. Với kth, cần hiệu tần suất không âm ở mọi nhánh và k hợp lệ.

### Bước 7: Tính số node, capacity và kiểu

Đếm build, số cập nhật tạo phiên bản, độ sâu đường đi và node rỗng. Tính sizeof(Node) theo môi trường nếu gần giới hạn. Dùng kiểu đủ rộng trước những phép nhân để ước lượng cấp phát.

Không chỉ tính roots: U gốc mới có thể kéo theo khoảng U log n node. Cũng không chỉ tính pool.size() khi reserve hoặc chính sách tăng dung lượng giữ capacity lớn hơn.

### Bước 8: Đối chiếu lịch sử, không chỉ bản cuối

Một lỗi sửa node cũ có thể vẫn cho bản mới nhất đúng. Kiểm tra các bản cũ trước và sau những cập nhật khác, gồm hai nhánh cùng xuất phát từ một gốc. Với chương trình tiền tố, kiểm tra đoạn con và các bản sao giá trị.

## 15. Bộ kiểm thử và mô hình đối chiếu

### 15.1. Sao chép mảng trực tiếp cho phiên bản nhỏ

Với n và số SET rất nhỏ, giữ một vector cho mỗi phiên bản. SET v p x sao chép vector của v, đổi đúng p, rồi thêm vào danh sách. SUM cộng trực tiếp đoạn của vector được chọn.

Cách này tốn O(n) mỗi bản nhưng thể hiện đúng nghĩa đầy đủ của lịch sử phân nhánh, không có node chia sẻ. Dùng nó đối chiếu mọi câu trả lời và mọi giá trị điểm của các phiên bản nhỏ.

Sau mỗi SET, nên hỏi lại cả phiên bản nền và một phiên bản không phải tổ tiên trực tiếp. Một lỗi nhầm roots.back() thay roots[v] có thể không lộ nếu mọi SET trong bộ thử đều dựa trên bản mới nhất.

### 15.2. Ca lịch sử phân nhánh

Mảng ban đầu `[2,1,4,3]`, tạo các phiên bản:

| Phiên bản | Thao tác tạo | Mảng cần có | Tổng toàn mảng |
|---:|---|---|---:|
| 0 | Ban đầu | `[2,1,4,3]` | 10 |
| 1 | Từ 0, gán vị trí 1 thành 5 | `[2,5,4,3]` | 14 |
| 2 | Từ 0, gán vị trí 3 thành -2 | `[2,1,4,-2]` | 5 |
| 3 | Từ 1, gán vị trí 0 thành 9 | `[9,5,4,3]` | 21 |
| 4 | Từ 1, gán lại vị trí 1 thành 5 | `[2,5,4,3]` | 14 |

Phiên bản 4 có cùng dữ liệu phiên bản 1 nhưng mã khác. Mã đơn giản có thể cấp node mới; không đòi hai gốc phải bằng nhau. Phiên bản 0, 1, 2 không được đổi sau khi tạo 3 và 4.

Thử SUM các đoạn không đi qua vị trí vừa thay và các đoạn có đi qua nó. Nhánh chia sẻ và nhánh mới đều cần được kiểm tra.

### 15.3. Biên và số học của cây tổng

| Trường hợp | Điều cần có |
|---|---|
| n bằng 1, cập nhật nhiều lần từ phiên bản 0 | Mỗi bản mới có đúng giá trị gán riêng, bản 0 giữ nguyên |
| q bằng 0 | Chỉ build, không có đầu ra |
| Gán 0 hoặc số âm | Không bị hiểu thành node rỗng hoặc chưa cập nhật |
| Cập nhật vị trí 0 và n - 1 | Cả hai biên và chia đoạn dài lẻ đúng |
| Gán lại giá trị cũ | Dữ liệu không đổi dù node có thể tăng |
| Mọi phần tử bằng `10^9`, n lớn | Tổng có thể tới `2*10^14`, cần 64 bit |

Không dùng một cây mặc định n bằng 0 nếu constructor được viết cho n dương. Một bài cho mảng rỗng cần định nghĩa một gốc rỗng và ngăn build trên `[0,-1]`; hai chương trình hoàn chỉnh đã quy định n ít nhất 1.

### 15.4. Đối chiếu kth bằng sắp riêng đoạn

Với dãy ngắn, mỗi truy vấn sao chép a[l..r], sắp tăng và lấy vị trí k - 1 nếu k hợp lệ. Cách này bám trực tiếp định nghĩa đa tập của đoạn, không dùng hiệu hai cây.

| Dãy | l, r, k | Kết quả | Điều được kiểm tra |
|---|---|---:|---|
| `[7]` | 1,1,1 | 7 | M bằng 1, đi ngay tới lá |
| `[7]` | 1,1,2 | INVALID | Hạng vượt số phần tử |
| `[5,5,5]` | 1,3,2 | 5 | Bản sao có cùng tọa độ |
| `[5,1,5,2,1]` | 2,4,2 | 2 | Hiệu tiền tố l - 1 và r |
| `[5,1,5,2,1]` | 1,3,2 | 5 | Không loại trùng khỏi tần suất |
| `[-10,4,-10]` | 1,3,2 | -10 | Nhãn âm vẫn sắp theo giá trị |
| `[3,1,2]` | 2,3,1 | 1 | Loại phần tử trước l đúng |
| `[3,1,2]` | 1,3,0 | INVALID | Hạng bắt đầu từ 1 |

Chỉ số l - 1 là **mã tiền tố**, không phải một giá trị bị xóa khỏi đoạn. Dùng root[l] thay root[l - 1] sẽ bỏ mất phần tử a[l]. Ca đoạn một phần tử giúp lỗi ấy lộ ngay.

### 15.5. Kiểm tra bất biến kho node

Trên miền nhỏ, có thể kiểm tra các node đã tồn tại trước một SET không bị đổi các trường sum/count, left, right sau SET. Không so byte thô của một struct có thể có phần đệm; đối chiếu những trường có ý nghĩa.

Với cây tổng đã build, tổng node trong mỗi gốc phải bằng tổng hai con ở node không phải lá. Với cây tần suất, count tại gốc root[t] bằng t, và count của node nội bằng tổng count hai con; node 0 có count và hai con bằng 0.

Trong hai cài đặt không lazy, query và kth không tạo node hoặc sửa roots. Nếu kích thước pool tăng sau một truy vấn, mã đang làm thêm một việc khác với giao diện đã phân tích.

Kiểm tra mọi id con thuộc miền kho node, và mọi node mới trỏ tới các node đã được tạo hợp lệ. Chỉ số child bằng 0 có ý nghĩa rỗng trong cây tần suất; nó không phải một lý do để đọc nhầm node ở nơi cần một con thật của cây đã build.

### 15.6. Các quan hệ hỗ trợ kiểm thử

Với phiên bản tổng:

- Truy vấn cùng một phiên bản và đoạn nhiều lần không đổi kết quả.
- Tạo một phiên bản khác không làm đổi các truy vấn của bản cũ.
- Gán cùng vị trí hai lần trên cùng một nhánh cho trạng thái cuối giữ giá trị lần gán sau.
- Hai lần gán vào hai vị trí khác nhau giao hoán về dữ liệu cuối nếu cùng xuất phát từ một bản và được áp dụng đầy đủ trên cùng nhánh.

Với kth trên đoạn tĩnh:

- Với cùng l,r, giá trị trả về không giảm khi k tăng trong miền hợp lệ.
- KTH 1 bằng min đoạn, KTH độ dài đoạn bằng max đoạn.
- Thêm một hằng số vào mọi giá trị làm mọi đáp án giá trị tăng cùng hằng số, nếu không tràn kiểu.
- Hoán vị tùy ý toàn dãy có thể đổi tập phần tử của một đoạn cố định; không dùng nó như một bất biến cho mọi l,r.

Những kiểm tra này hỗ trợ phát hiện lỗi; cần kết hợp mô hình trực tiếp và chứng minh. Hai chương trình cùng dùng sai một quy ước phiên bản vẫn có thể trả một số kết quả trùng nhau trên dữ liệu hạn chế.

## 16. Những lỗi phổ biến và cách đọc phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng sửa |
|---|---|---|
| Bản mới đúng, bản cũ thay đổi | Sửa node cũ hoặc con dùng chung | Sao chép mọi node bị ghi trước khi thay đổi |
| Tất cả bản có cùng dữ liệu cuối | Chỉ sao chép chỉ số gốc rồi cập nhật tại chỗ | Giữ kho node bất biến và cập nhật trả gốc mới |
| Cập nhật nhánh cũ lại lấy dữ liệu bản mới nhất | Dùng roots.back() thay roots[v] | Lấy đúng phiên bản nền từ lệnh |
| Sai tổng sau một cập nhật | Quên tính lại tổng node mới | Pull từ hai con của chính bản sao |
| Truy cập sai phiên bản sau nhiều SUM | Tăng mã bản theo mọi lệnh | Chốt thao tác nào tạo phiên bản và quản lý roots tương ứng |
| Chỉ lỗi khi pool lớn lên | Giữ tham chiếu, con trỏ tới phần tử vector qua cấp phát | Dùng chỉ số và truy cập lại sau lời gọi tạo node |
| Kth sai khi l bằng r | Trừ root[l] thay root[l - 1] | Dùng hiệu tiền tố đúng cả phần tử đầu đoạn |
| Kth sai ở giá trị trùng | Đánh dấu có mặt thay vì cộng tần suất | Mỗi phần tử tăng count một lần |
| Kth trả chỉ số nhỏ thay giá trị lớn | Chưa giải nén tọa độ | In coordinate của lá trả về |
| Kth sai với hai nhánh tùy ý | Hiệu có tần suất âm | Chỉ dùng phép tìm khi chứng minh hiệu biểu diễn số lượng không âm |
| Node rỗng tự có dữ liệu ở mọi bản | Ghi vào pool[0] | Sao chép node 0 trước mọi thay đổi |
| Bộ nhớ vượt dự tính | Tính số phiên bản thay số node hoặc quên capacity | Cộng build, node mỗi cập nhật, roots và dung lượng kho |

### 16.1. Wrong Answer

Tìm phiên bản đầu tiên có dữ liệu khác mô hình sao chép mảng. Hỏi từng điểm trên dữ liệu nhỏ để xác định phần tử nào sai. Nếu bản mới đúng mà bản cũ sai, tập trung vào tính bất biến của node chia sẻ, không chỉ công thức sum.

Với kth, trước hết xác nhận các gốc prefix đếm đủ t phần tử và đúng thứ tự r, l - 1. Sau đó tại một mức sai, liệt kê các giá trị nén ở con trái và so leftCount với số phần tử thật của đoạn rơi vào miền ấy.

Một hàm kth trả được một lá không có nghĩa truy vấn hợp lệ. Kiểm tra k, chiều hiệu và tiền điều kiện không âm trước khi sửa dấu đi trái/phải.

### 16.2. Runtime Error

Kiểm tra id phiên bản đã tồn tại, vị trí hoặc biên nằm trong miền, pool đủ dung lượng nếu dùng mảng tĩnh và node con có chỉ số hợp lệ. Với vector, kiểm tra việc giữ tham chiếu qua push_back trong đệ quy.

Độ sâu update/query ở cây chia đôi chỉ O(log n), nhưng một chỉ số con sai có thể làm đệ quy đi vào node rỗng với ý nghĩa sai hoặc không tới lá như dự kiến. Không tăng giới hạn ngăn xếp để che một lỗi chỉ số.

Nếu dùng mảng node tĩnh, cận cấp phát phải tính cả node build và mọi cập nhật. Một giới hạn theo n log n chỉ phù hợp khi số cập nhật có cùng bậc với n; nếu U lớn hơn nhiều, phải dùng U trong phép tính.

### 16.3. Time Limit Exceeded

Kiểm tra SET có sao chép cả vector hoặc đi xuống cả hai nhánh không. Cập nhật điểm chỉ cần tạo một đường; nhánh không đổi được chia sẻ bằng chỉ số.

Nếu kth dùng tìm kiếm nhị phân ngoài rồi gọi đếm đoạn theo giá trị ở mỗi bước, có thể thành O(log^2 M). Cách đi đồng thời hai gốc chỉ chọn một nhánh mỗi mức để có O(log M).

Nén và sắp xếp cũng có chi phí. Với q rất nhỏ, một cấu trúc tiền xử lý lớn chưa chắc là cách đơn giản phù hợp nhất; với giới hạn lớn, phân tích toàn bộ giai đoạn chứ không chỉ thời gian của một query sau xây.

### 16.4. Memory Limit Exceeded

Tính node theo số lần tạo thật và sizeof(Node). Xem có đang lưu lại bản sao của toàn cây hoặc toàn mảng cho từng gốc, thay vì chỉ một chỉ số root, không.

Reserve quá lớn cũng giữ dung lượng, dù số node đã tạo ít. Không giảm sum từ long long về int nếu cận tổng không cho phép; cân nhắc chính sách cấp phát, số phiên bản thật và cách tổ chức giải trước.

Kho node không tự thu hồi các nhánh cũ đã không còn được truy vấn. Muốn giải phóng riêng những node không còn tham chiếu cần một cơ chế quản lý chia sẻ được chứng minh đúng; xóa một root khỏi vector không tự làm các node của nó biến mất khỏi pool.

## 17. Bài tập tự kiểm tra

### Câu 1

Phiên bản 0 là `[2,1,4,3]`. Tạo bản 1 từ 0 bằng gán vị trí 1 thành 5, rồi tạo bản 2 từ 0 bằng gán vị trí 3 thành -2. Tổng ba phiên bản là gì? Vì sao bản 2 không có giá trị 5 ở vị trí 1?

### Câu 2

Với n bằng 8, một cập nhật điểm đi từ gốc tới lá tạo bao nhiêu node trong path copying chuẩn? Vì sao chỉ sao chép gốc và lá chưa đủ?

### Câu 3

Một mã phiên bản mới được tạo bằng cách thêm cùng oldRoot vào roots mà không sửa gì. Điều đó có đúng không? Điều kiện quan trọng của những cập nhật về sau là gì?

### Câu 4

Với a là `[5,1,5,2,1]`, đoạn `[2,4]` dùng hiệu hai gốc tiền tố nào? Tần suất theo các giá trị 1,2,5 là gì và nhỏ thứ 2 bằng bao nhiêu?

### Câu 5

Vì sao hiệu hai bảng tần suất `[0,3] - [2,0]` không đại diện một đa tập chỉ vì tổng hiệu bằng 1? Điều kiện nào của các gốc tiền tố tránh được vấn đề ấy?

### Câu 6

Một hàm update giữ `Node &cur = pool[index]`, gọi đệ quy tạo thêm node rồi ghi cur.left. Lỗi nào có thể xảy ra khi pool là vector? Reserve có phải thay thế hoàn toàn cho cách viết đúng không?

### Câu 7

Một cây persistent bổ sung lazy bằng cách copy gốc rồi push sửa các node con dùng chung. Vì sao phiên bản cũ có thể bị thay đổi, kể cả khi thao tác ở mức giao diện được gọi là query?

### Câu 8

Với n bằng 200000, tối đa U bằng 200000 cập nhật điểm, cận 19 node mỗi cập nhật và 2n ô sau build, cần tối đa bao nhiêu node? Vì sao chỉ cấp phát theo U + 1 gốc là không đủ?

## 18. Đáp án tự đối chiếu

### Câu 1

Các tổng lần lượt là 10, 14, 5. Bản 2 lấy nền từ bản 0, nên giữ giá trị 1 tại vị trí 1. Lịch sử phân nhánh không tự mang thay đổi của một nhánh khác chỉ vì mã phiên bản lớn hơn.

### Câu 2

Có bốn node: các đoạn dài 8,4,2,1 trên đường tới lá. Nếu sửa một node trung gian cũ mà chưa sao chép, các phiên bản cũ dùng chung node ấy cũng bị đổi. Mọi node bị ghi trên đường phải là bản mới, còn các nhánh không đổi được dùng chung.

### Câu 3

Đúng, hai mã có thể trỏ cùng trạng thái và thao tác chỉ tốn O(1). Mọi cập nhật sau phải tiếp tục tạo bản sao đường thay vì ghi lên các node đã công bố. Nếu ghi tại chỗ, cả hai mã cùng bị sửa và không còn giữ được lịch sử.

### Câu 4

Dùng root[4] trừ root[1]. Tần suất là `[1,1,2] - [0,0,1] = [1,1,1]`, tương ứng đoạn có các giá trị 1,5,2. Phần tử nhỏ thứ 2 là 2.

### Câu 5

Hiệu là `[-2,3]`, có tần suất âm. Nó không phải đa tập với số lần xuất hiện hợp lệ và không thỏa giả thiết tìm thứ k. Trong lịch tiền tố, mỗi gốc chỉ thêm một phần tử vào gốc trước nên tần suất root[r] không nhỏ hơn root[l - 1] ở mọi lá và mọi đoạn giá trị khi l không vượt r.

### Câu 6

Push_back trong đệ quy có thể cấp phát lại vector, làm tham chiếu cur mất hiệu lực. Ghi qua nó có thể gây hành vi không xác định. Dùng chỉ số và truy cập pool[index] sau khi đệ quy trả về; sao chép dữ liệu cần giữ sang biến cục bộ trước cấp phát. Reserve giúp hiệu năng và có thể tránh một số lần cấp phát nhưng không nên là điều kiện ngầm duy nhất để mã còn đúng nếu ước lượng đổi.

### Câu 7

Những node con cũ vẫn được gốc phiên bản khác trỏ tới. Push sửa sum/tag của chúng tại chỗ làm cả những phiên bản ấy thay đổi. Query có thể không sửa mảng logic ở cây thường nhưng vẫn ghi dữ liệu biểu diễn; trong cây persistent phải tránh ghi node dùng chung hoặc sao chép đúng những node bị thay đổi theo một thiết kế riêng.

### Câu 8

Cận là `400000 + 200000*19 = 4200000` node. Một root chỉ là chỉ số đi vào đồ thị node chia sẻ; mỗi cập nhật thường tạo thêm cả đường O(log n), nên số node lớn hơn số phiên bản. Bộ nhớ còn phải cộng roots, dữ liệu đầu vào và dung lượng cấp phát thực tế.