# Cài đặt Fenwick tree cho cập nhật điểm và tổng tiền tố

Fenwick tree, còn gọi là Binary Indexed Tree hay BIT, duy trì tổng của một dãy khi các phần tử được cập nhật riêng lẻ. Nó không lưu mọi tổng tiền tố như mảng prefix sum. Thay vào đó, mỗi ô giữ tổng của một đoạn có độ dài được xác định bởi chỉ số nhị phân.

Nhờ cách chia đoạn này, tổng tiền tố được ghép từ O(log n) ô, và một lần đổi một phần tử cũng chỉ ảnh hưởng O(log n) ô. Cấu trúc được cài bằng một mảng, không cần tạo các nút cây và con trỏ.

Bài học dùng C++17, chỉ số từ 1 và hai thao tác chính: cộng một lượng vào một vị trí, hỏi tổng từ đầu dãy đến một vị trí. Các ví dụ có giá trị âm để làm rõ rằng tính đúng của phép tính tổng không đòi hỏi dãy phải không âm.

## 1. Vấn đề mà Fenwick tree giải quyết

Cho dãy a[1..n], cần xử lý xen kẽ:

```text
ADD p delta: a[p] += delta.
PREFIX r:    trả a[1] + a[2] + ... + a[r].
```

Với r bằng 0, tổng của tiền tố rỗng bằng 0. Vị trí cập nhật p phải thuộc 1..n.

Hai cách đơn giản có sự đánh đổi:

| Cách lưu | Cộng một điểm | Hỏi tổng tiền tố | Bộ nhớ |
|---|---:|---:|---:|
| Mảng a trực tiếp | O(1) | O(n) xấu nhất | O(n) |
| Mảng tổng tiền tố | O(n) xấu nhất | O(1) | O(n) |
| Fenwick sum | O(log(n + 1)) | O(log(n + 1)) | O(n) |

Với prefix sum, đổi a[p] làm mọi tổng tiền tố kết thúc từ p trở đi phải đổi. Nếu cập nhật và hỏi liên tục trên dãy dài, duy trì toàn bộ những tổng ấy có thể quá tốn.

Fenwick là lựa chọn phù hợp khi cả hai thao tác xuất hiện nhiều lần. Nếu dữ liệu không đổi sau khi đọc, prefix sum vẫn là cách đơn giản hơn và cho truy vấn O(1). Nếu chỉ có vài câu hỏi ngắn, quét trực tiếp cũng có thể đã đủ theo ràng buộc.

Cần chọn cấu trúc theo cả chuỗi công việc, không chỉ vì một tên cấu trúc quen thuộc.

## 2. Chốt quy ước chỉ số trước khi đọc công thức

Trong toàn bộ cách cài chính:

```text
Dãy thật:             a[1], ..., a[n].
Mảng Fenwick:         tree[1], ..., tree[n].
Ô tree[0]:            không dùng để lưu đoạn của dãy.
add(p, delta):        tiền điều kiện 1 ≤ p ≤ n.
prefixSum(r):         tiền điều kiện 0 ≤ r ≤ n.
prefixSum(r) trả:     tổng đóng [1, r].
```

Mảng được cấp n + 1 ô để có chỉ số n. Số ô cấp và số phần tử của dãy không giống nhau: ô 0 chỉ phục vụ quy ước.

Một số tài liệu dùng chỉ số 0 ngay trong công thức BIT, một số dùng giao diện ngoài 0-based nhưng đổi sang 1-based ở bên trong. Những phiên bản đó có thể tương đương, nhưng bước nhảy khác nhau.

Không lấy công thức từ phiên bản này trộn với điều kiện dừng của phiên bản kia. Với phiên bản đang học, cập nhật từ p bằng 0 là sai: lowbit(0) bằng 0 làm bước tăng không tiến.

Phần 1-based của [cp-algorithms: Fenwick Tree](https://cp-algorithms.com/data_structures/fenwick.html) trình bày các bước tăng và giảm bằng bit thấp nhất. Bài này giữ cùng một quy ước chỉ số từ định nghĩa đến mã.

## 3. Lowbit: độ dài đoạn mà một ô quản lý

Với i dương, đặt:

```text
lowbit(i) = giá trị của bit 1 thấp nhất trong biểu diễn nhị phân của i.
```

Công thức thường dùng trong C++ với chỉ số dương có miền nhỏ an toàn:

```cpp
int lowbit = i & -i;
```

Các chỉ số của bài không vượt 200000, nên phép đổi dấu chỉ số dương và các bước tăng vẫn nằm trong miền int thông thường.

| i | Nhị phân | lowbit(i) |
|---:|---|---:|
| 1 | 0001 | 1 |
| 2 | 0010 | 2 |
| 3 | 0011 | 1 |
| 4 | 0100 | 4 |
| 5 | 0101 | 1 |
| 6 | 0110 | 2 |
| 7 | 0111 | 1 |
| 8 | 1000 | 8 |
| 12 | 1100 | 4 |

Nếu i chia hết cho `2^k` nhưng không chia hết cho `2^(k+1)`, lowbit(i) bằng `2^k`. Đây là cách đọc theo số học của cùng một đại lượng.

Lowbit không phải số bit 1 và không phải vị trí bit được trả dưới dạng chỉ số. Chẳng hạn lowbit(12) bằng 4, không phải 2 là số bit 1, cũng không phải 2 là vị trí bit thấp nhất nếu đếm từ 0.

## 4. Bất biến quan trọng nhất của mảng tree

Mỗi ô i lưu:

```text
tree[i] = tổng a[k] với i - lowbit(i) + 1 ≤ k ≤ i.
```

Đoạn kết thúc tại i và có độ dài lowbit(i).

Lấy dãy tám phần tử:

```text
Chỉ số:  1   2  3  4  5   6  7  8
Giá trị: 3  -2  5  1  4  -1  2  6
```

Bảng Fenwick đúng là:

| i | lowbit(i) | Đoạn được lưu | tree[i] |
|---:|---:|---|---:|
| 1 | 1 | [1,1] | 3 |
| 2 | 2 | [1,2] | 1 |
| 3 | 1 | [3,3] | 5 |
| 4 | 4 | [1,4] | 7 |
| 5 | 1 | [5,5] | 4 |
| 6 | 2 | [5,6] | 3 |
| 7 | 1 | [7,7] | 2 |
| 8 | 8 | [1,8] | 18 |

Tree không phải bản sao của a. Ví dụ tree[6] bằng 3 là tổng a[5] và a[6], không phải giá trị a[6] bằng -1.

Tree cũng không phải mảng tổng tiền tố đầy đủ: tree[5] chỉ bằng a[5], trong khi tổng tiền tố năm phần tử bằng 11.

Nếu n không phải lũy thừa hai, tree[n] thường không phải tổng toàn dãy. Với năm phần tử đầu ở ví dụ, tree[5] bằng 4; cần truy vấn qua các đoạn [5,5] và [1,4] để được 11.

## 5. Hỏi tổng tiền tố bằng cách gỡ bit 1 thấp nhất

Cần tổng [1,r]. Bắt đầu tại i bằng r:

```text
Cộng tree[i].
Phần [i - lowbit(i) + 1, i] đã được tính.
Phần chưa tính còn lại là [1, i - lowbit(i)].
Chuyển i về i - lowbit(i).
```

Lặp đến i bằng 0:

```cpp
long long prefixSum(int right) const {
    long long result = 0;
    for (int i = right; i > 0; i -= i & -i) {
        result += tree[i];
    }
    return result;
}
```

### Ví dụ prefixSum(7)

Các chỉ số được đọc:

```text
7 → 6 → 4 → 0.
```

Những đoạn đóng góp:

```text
tree[7]: [7,7], tổng 2.
tree[6]: [5,6], tổng 3.
tree[4]: [1,4], tổng 7.
```

Các đoạn không giao nhau và hợp lại đúng [1,7]. Kết quả là:

```text
2 + 3 + 7 = 12.
```

Không được cộng tree[7] + tree[6] + ... + tree[1] vì nhiều đoạn trong các ô ấy chồng lên nhau. Ví dụ tree[4] đã có a[1], a[2], a[3], a[4]; cộng thêm các ô bên trong sẽ đếm lại dữ liệu.

### Prefix rỗng

Khi right bằng 0, vòng lặp không chạy và trả 0. Đây là kết quả đúng, đồng thời giúp công thức tổng đoạn [left,right] dùng được khi left bằng 1 ở phần mở rộng.

Không truy cập tree[-1] để biểu diễn tiền tố rỗng trong giao diện 1-based này.

## 6. Chứng minh truy vấn không bỏ sót và không đếm trùng

Gọi r0 là biên phải ban đầu. Trước mỗi vòng lặp, duy trì:

```text
result đã chứa tổng các phần tử trong [i + 1, r0].
Phần còn thiếu là [1,i].
```

Ban đầu i bằng r0, result bằng 0; phần đã tính rỗng nên bất biến đúng.

Theo bất biến tree, tree[i] là tổng [i-lowbit(i)+1,i]. Đoạn này nằm sát bên trái phần đã tính và không giao nó. Sau khi cộng rồi đặt i về i-lowbit(i), phần đã tính trở thành đúng đoạn từ i mới + 1 đến r0.

Mỗi bước giảm i dương, nên cuối cùng i bằng 0. Phần còn thiếu rỗng và result chứa tổng [1,r0]. Điều đó chứng minh truy vấn đúng với mọi giá trị nguyên của a, kể cả âm.

Về nhị phân, `i -= i & -i` xóa một bit 1 thấp nhất. Có không quá O(log(n+1)) bit, nên truy vấn dùng logarithm số lần cộng. Nếu r bằng 7 có ba bit 1 thì đọc ba ô; nếu r bằng 8 chỉ đọc một ô.

Thời gian chính xác của từng truy vấn có thể khác nhau, nhưng cận trường hợp xấu nhất vẫn logarithm.

## 7. Cập nhật điểm: chỉ sửa những đoạn chứa vị trí ấy

Lệnh ADD p delta làm a[p] tăng delta. Mọi ô tree có đoạn chứa p phải tăng delta một lần; các ô có đoạn không chứa p giữ nguyên.

Các chỉ số cần sửa được sinh bằng:

```text
i = p.
Sau mỗi lần sửa: i = i + lowbit(i).
Dừng khi i > n.
```

Mã:

```cpp
void add(int position, long long delta) {
    for (int i = position; i <= size; i += i & -i) {
        tree[i] += delta;
    }
}
```

### Ví dụ ADD 3 4 với n bằng 8

Chỉ số cập nhật:

```text
3 → 4 → 8 → 16, dừng vì vượt n.
```

Các đoạn tương ứng:

```text
tree[3]: [3,3].
tree[4]: [1,4].
tree[8]: [1,8].
```

Cả ba chứa vị trí 3. Với bảng trước đó, chúng lần lượt đổi từ 5, 7, 18 thành 9, 11, 22. Những ô khác giữ nguyên.

### Ví dụ cập nhật vị trí 5

Đường cập nhật:

```text
5 → 6 → 8.
```

Các đoạn chứa vị trí 5 được sửa là [5,5], [5,6], [1,8]. Nó không đi qua tree[4] vì đoạn [1,4] không chứa 5.

Delta có thể âm, bằng 0 hoặc dương. Trừ một lượng khỏi a[p] chỉ là cộng delta âm; không cần viết một cấu trúc khác để xử lý dấu.

## 8. Vì sao bước tăng tìm đúng các đoạn bị ảnh hưởng?

Có thể xem mỗi ô i có một nút cha logic ở:

```text
parentIndex(i) = i + lowbit(i), nếu chỉ số ấy không vượt n.
```

Đoạn của nút cha bao trùm đoạn của nút con. Đây là quan hệ giữa các khối tổng, không phải công thức con trái, con phải của một binary heap.

Với một vị trí p, ô p đầu tiên chắc chắn có đoạn chứa p. Khi đi từ i lên i+lowbit(i), ta chuyển đến khối lớn hơn tiếp theo của Fenwick cần nhận đóng góp của p. Những ô bị đi qua đều có đoạn chứa p.

Một cách đọc khác là xét truy vấn prefixSum(r): đóng góp a[p] xuất hiện đúng một lần khi p thuộc [1,r]. Mỗi ô có thể đưa a[p] vào kết quả là một khối của cây tổ tiên cập nhật ấy. Lần ADD phải sửa đúng chuỗi tổ tiên để mọi tổng tiền tố sau đó nhận thêm delta khi và chỉ khi r ít nhất p.

Bất biến sau cập nhật là:

```text
Nếu đoạn của tree[k] chứa p, nó được cộng delta một lần.
Nếu không chứa p, nó không được sửa.
```

Vì trước cập nhật các ô đã là tổng đúng của đoạn mình quản lý, sau cập nhật chúng vẫn là tổng đúng của dãy mới. Kết hợp với chứng minh truy vấn, mọi PREFIX sau các lần ADD tiếp tục đúng.

### Số bước cập nhật

Ở một chỉ số dương i, cộng lowbit làm lan truyền nhớ qua bit 1 thấp nhất. Vị trí bit 1 thấp nhất của chỉ số kế tiếp cao hơn trước. Vì số bit của chỉ số bị chặn theo log n, chuỗi cập nhật có O(log(n+1)) bước.

Điều kiện chỉ số phải dương là thiết yếu. Tại 0, lowbit bằng 0 nên i không tăng. Đừng gọi add(0,delta) rồi hy vọng nó chỉ cập nhật một tiền tố rỗng như prefixSum(0).

## 9. Lớp FenwickSum có giao diện rõ ràng

```cpp
#include <vector>

class FenwickSum {
private:
    int size;
    std::vector<long long> tree;

public:
    explicit FenwickSum(int n) : size(n), tree(n + 1, 0) {}

    // 1 <= position <= size.
    void add(int position, long long delta) {
        for (int i = position; i <= size; i += i & -i) {
            tree[i] += delta;
        }
    }

    // 0 <= right <= size; trả tổng đóng [1, right].
    long long prefixSum(int right) const {
        long long result = 0;
        for (int i = right; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }
};
```

Cấu trúc khởi tạo toàn số 0, tương ứng dãy a ban đầu toàn 0. Muốn đưa dữ liệu khác 0 vào, có thể gọi add(i,a[i]) cho từng vị trí. Không được giả định đọc đầu vào vào một vector riêng sẽ tự đưa dữ liệu ấy vào Fenwick.

Size và tree được giữ riêng tư để người dùng không ghi tree[p] như thể đó là a[p]. Hàm add nhận lượng cộng, prefixSum trả tổng; tên và chú thích nêu ý nghĩa của tham số.

Các tiền điều kiện thuộc giao diện. Đề mẫu bảo đảm chỉ số hợp lệ, nên đoạn mã không chèn thêm cơ chế tự kẹp chỉ số vào miền. Với chương trình dùng lại trong một ngữ cảnh khác, có thể thêm kiểm tra chẩn đoán thích hợp, nhưng không nên biến add tại chỉ số sai thành một phép cập nhật khác mà người gọi không biết.

Cả truy vấn và cập nhật đều làm việc trực tiếp trên mảng n+1 ô. Không có phép cấp phát mới trong từng lời gọi sau khi đối tượng đã được khởi tạo với kích thước cố định.

## 10. Đề bài mẫu đầy đủ

Cho dãy n số nguyên và q lệnh. Thực hiện:

```text
ADD p delta: cộng delta vào a[p], không in gì.
PREFIX r: in tổng a[1] + ... + a[r].
```

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
-10^9 ≤ giá trị a[i] ban đầu ≤ 10^9
-10^9 ≤ delta của mỗi ADD ≤ 10^9
1 ≤ p ≤ n
0 ≤ r ≤ n
```

Đầu vào:

```text
n q
a[1] a[2] ... a[n]
q dòng lệnh
```

Mỗi PREFIX in đúng một dòng. PREFIX 0 trả 0. Dữ liệu có thể chứa số âm, và một vị trí có thể được cập nhật nhiều lần.

Ví dụ:

```text
Input
5 7
3 -2 5 1 4
PREFIX 0
PREFIX 3
ADD 2 7
PREFIX 3
ADD 5 -10
PREFIX 5
PREFIX 4

Output
0
6
13
8
14
```

Sau ADD đầu, dãy là `[3,5,5,1,4]`. Sau ADD thứ hai, dãy là `[3,5,5,1,-6]`. Tổng năm phần tử là 8, còn tổng bốn phần tử đầu là 14.

Không nhầm lệnh `ADD 2 7` với gán a[2] bằng 7. Giá trị cũ của a[2] là -2, sau lệnh cộng trở thành 5.

### Chương trình C++17 hoàn chỉnh

```cpp
#include <iostream>
#include <string>
#include <vector>

class FenwickSum {
private:
    int size;
    std::vector<long long> tree;

public:
    explicit FenwickSum(int n) : size(n), tree(n + 1, 0) {}

    void add(int position, long long delta) {
        for (int i = position; i <= size; i += i & -i) {
            tree[i] += delta;
        }
    }

    long long prefixSum(int right) const {
        long long result = 0;
        for (int i = right; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    FenwickSum fenwick(n);
    for (int position = 1; position <= n; ++position) {
        long long value;
        std::cin >> value;
        fenwick.add(position, value);
    }

    for (int query = 0; query < queryCount; ++query) {
        std::string command;
        std::cin >> command;

        if (command == "ADD") {
            int position;
            long long delta;
            std::cin >> position >> delta;
            fenwick.add(position, delta);
        } else if (command == "PREFIX") {
            int right;
            std::cin >> right;
            std::cout << fenwick.prefixSum(right) << '\n';
        }
    }

    return 0;
}
```

Chương trình dựa trên các lệnh và chỉ số hợp lệ theo đề. Không có lệnh truy vấn ngoài 0..n hoặc cập nhật tại 0. Với q bằng 0, chương trình chỉ đọc và khởi tạo, không có đầu ra.

Không cần lưu thêm mảng a trong bài chỉ ADD và PREFIX: cập nhật đã cho trực tiếp lượng chênh lệch. Cấu trúc tree giữ đủ thông tin cho các truy vấn cần thiết.

## 11. Chứng minh tính đúng đắn của chương trình

Khi khởi tạo, dãy được Fenwick biểu diễn toàn 0. Bất biến tổng đoạn của từng ô tree đúng vì mọi tổng đều bằng 0.

Lần lượt gọi add(i,a[i]) đưa giá trị thật vào từng vị trí. Mỗi lần add giữ bất biến theo chứng minh cập nhật: chỉ những đoạn chứa vị trí ấy nhận thêm đúng lượng thay đổi. Sau vòng đọc, Fenwick biểu diễn đúng toàn bộ dãy ban đầu.

Trong chuỗi lệnh:

- ADD áp dụng đúng lượng cộng tại đúng vị trí và bảo toàn bất biến tree.
- PREFIX lấy những đoạn không giao phủ đúng tiền tố, nên trả tổng đúng của trạng thái hiện tại.

Quy nạp theo số lệnh cho thấy mọi kết quả được in ra đều khớp yêu cầu. Những lệnh ADD trước một PREFIX đã được phản ánh, những lệnh xảy ra sau không xuất hiện trong dữ liệu hiện hành.

Điểm nối hai chứng minh là bất biến về đoạn của tree[i]. Nếu coi tree[i] là a[i] hoặc tổng [1,i], cả cập nhật lẫn truy vấn sẽ không còn cùng một ý nghĩa.

## 12. Phân tích thời gian và bộ nhớ theo mã đã viết

Constructor cấp n+1 ô và đặt bằng 0, mất O(n) thời gian. Vòng đọc gọi n lần add, nên khởi tạo của **chương trình này** là O(n log(n+1)), không phải O(n).

Mỗi ADD và PREFIX có thời gian O(log(n+1)). Tổng thời gian:

```text
O((n + q) log(n + 1)).
```

Bộ nhớ phụ của cấu trúc là O(n). Chương trình không lưu mọi lệnh hoặc mọi tổng tiền tố đã hỏi.

Với n bằng 200000 và giả sử long long chiếm 8 byte, phần tử của tree có dung lượng:

```text
200001*8 = 1600008 byte.
```

Đây là tính dung lượng dữ liệu mảng theo giả định kích thước kiểu, chưa gồm đối tượng vector, bộ cấp phát, luồng nhập xuất và phần khác. Nó không phải số đo mức sử dụng bộ nhớ thực tế của chương trình.

Các phần tử được lưu liên tục trong một vector có kích thước cố định. Hai thao tác chỉ thay hoặc đọc những ô có sẵn, không tăng size hay giữ thêm một nút cho mỗi lệnh.

### Kiểu số phải theo tổng đang duy trì

Sau nhiều ADD, một a[p] có thể vượt miền giá trị đầu vào ban đầu. Không lấy cận `10^9` của dữ liệu đọc lần đầu làm cận của mọi giá trị về sau.

Với bài mẫu, tổng độ lớn ban đầu không vượt `n*10^9`. Mỗi lần cập nhật làm tổng độ lớn tăng không quá `|delta|`, nên mọi tổng đoạn được hỏi hoặc lưu trong tree có cận độ lớn:

```text
(n + q)*10^9 ≤ 4*10^14.
```

Long long đủ cho các phép cộng theo giới hạn này. Dùng int cho chỉ số không có nghĩa tree và result cũng nên là int.

Nếu đề đổi sang cộng giá trị tính từ tích hai đầu vào, phải kiểm tra kiểu của chính phép nhân trước khi đưa vào add. Gán một kết quả đã tràn int sang long long không làm kết quả đúng trở lại.

## 13. Khởi tạo tuyến tính khi đã có toàn bộ dãy

Có thể dựng Fenwick trong O(n) thay vì gọi add từng phần tử. Ý tưởng là mỗi ô nhận giá trị của chính nó, rồi chuyển tổng khối đã hoàn chỉnh lên khối cha logic.

Nếu oneBased chứa a[1..n], có ô 0 bằng 0, một constructor thay thế có thể thêm vào lớp:

```cpp
explicit FenwickSum(const std::vector<long long>& oneBased)
    : size(static_cast<int>(oneBased.size()) - 1), tree(oneBased) {
    for (int i = 1; i <= size; ++i) {
        int next = i + (i & -i);
        if (next <= size) {
            tree[next] += tree[i];
        }
    }
}
```

Tiền điều kiện là oneBased có ít nhất một ô; ô 0 là phần dư của quy ước, không phải dữ liệu thật. Constructor này sao chép dãy vào tree trước khi truyền các khối.

Duyệt tăng bảo đảm khi xử lý i, những khối con có chỉ số nhỏ hơn đã chuyển phần đóng góp đến i. Sau đó tree[i] được đẩy một lần lên `i+lowbit(i)`, nơi nó thuộc một khối lớn hơn. Mỗi i chỉ thực hiện một số phép toán hằng số, nên tổng O(n).

Cách xây tuyến tính cho Fenwick được mô tả tại phần Linear construction của [cp-algorithms](https://cp-algorithms.com/data_structures/fenwick.html). Đoạn trên dùng ánh xạ 1-based của bài, khác hình thức chỉ số 0-based thường được minh họa.

### Hai lỗi khởi tạo cần tránh

**Lỗi thứ nhất: sao chép a vào tree rồi coi đã xong.** Những ô như tree[4] phải chứa tổng nhiều phần tử, không chỉ a[4]. Cần hoàn tất bước truyền khối.

**Lỗi thứ hai: dựng tuyến tính rồi gọi add(i,a[i]) lần nữa cho toàn dãy.** Hai cách đều đã đưa toàn bộ dữ liệu vào tree; làm cả hai sẽ cộng hai lần.

Nếu chủ yếu cần một đoạn mã ngắn dễ kiểm tra và O(n log n) đã đủ, có thể dùng cách gọi add như chương trình chính. Nếu chọn dựng tuyến tính, phải báo cáo đúng độ phức tạp của phiên bản ấy và tính cả dữ liệu nguồn còn được giữ trong bộ nhớ.

## 14. Từ tổng tiền tố đến tổng đoạn

Với `1 ≤ left ≤ right ≤ n`:

```text
sum(left, right) = prefixSum(right) - prefixSum(left - 1).
```

Hai tiền tố cùng chứa [1,left-1]; lấy hiệu loại đúng phần ấy, còn [left,right]. Đó là lý do một cây hỗ trợ prefix đã đủ cho tổng đoạn bất kỳ khi phép tổng hợp là cộng.

Có thể thêm hàm thành viên:

```cpp
long long rangeSum(int left, int right) const {
    return prefixSum(right) - prefixSum(left - 1);
}
```

Ví dụ dãy `[3,-2,5,1,4]`:

```text
sum(2,4) = prefixSum(4) - prefixSum(1)
         = 7 - 3
         = 4.
```

Khi left bằng 1, công thức gọi prefixSum(0) bằng 0. Khi left bằng right, nó trả đúng giá trị tại một điểm.

Hàm minh họa trên không định nghĩa đoạn rỗng có left lớn hơn right. Nếu đề có đoạn rỗng hoặc dùng nửa khoảng, cần nêu giao diện tương ứng thay vì tự truyền một cặp chỉ số không thuộc tiền điều kiện.

### Nếu đầu vào dùng [left,right) 0-based

Có thể bọc giao diện 1-based mà không sửa lõi:

```text
Cập nhật a0[position]: gọi add(position + 1, delta).
Tổng a0[0..end-1]: gọi prefixSum(end).
Tổng a0[left..right-1]: prefixSum(right) - prefixSum(left).
```

Ở cách bọc này, tham số end là số phần tử cần lấy, không phải chỉ số cuối đóng. Ví dụ end bằng n hỏi cả dãy, end bằng 0 hỏi rỗng.

Chỉ đổi một chỗ `+1` mà giữ cách hiểu tham số cũ ở các hàm khác là nguồn lỗi thường gặp. Ghi lại định nghĩa ngay cạnh giao diện khi dùng mẫu từ bài này cho một đề khác.

## 15. Phép gán điểm cần tính lượng thay đổi

Fenwick sum chính nhận lệnh ADD, không trực tiếp thay a[p] bằng x. Nếu đề cho SET p x, cần chuyển thành:

```text
delta = x - giá trị hiện tại của a[p].
add(p, delta).
```

Có hai cách biết giá trị hiện tại.

### Giữ thêm một mảng giá trị

```cpp
long long delta = newValue - values[position];
fenwick.add(position, delta);
values[position] = newValue;
```

Khởi tạo values theo dữ liệu ban đầu. Nếu còn nhận cả ADD, cũng cập nhật values[position] ở mỗi ADD, nếu không SET sau đó sẽ trừ một giá trị đã cũ.

Mảng thêm dùng O(n) bộ nhớ, đổi lại đọc giá trị cũ O(1), rồi một lần cập nhật logarithm.

### Hỏi lại giá trị điểm từ Fenwick

```cpp
long long oldValue = fenwick.prefixSum(position)
                   - fenwick.prefixSum(position - 1);
fenwick.add(position, newValue - oldValue);
```

Không cần mảng values riêng, nhưng có hai truy vấn rồi một cập nhật. Bậc thời gian của SET vẫn O(log n), với số phép toán khác bản có mảng giá trị.

Không dùng tree[position] làm oldValue. Ví dụ position bằng 4 thì tree[4] là tổng bốn phần tử đầu, không phải a[4].

### Ca phân biệt ADD và SET

Ban đầu a[p] bằng 5:

```text
SET p 2: delta bằng -3, giá trị mới 2.
SET p 7: delta bằng 5, giá trị mới 7.
```

Cộng thẳng 2 rồi 7 sẽ tạo giá trị 14, trái yêu cầu gán. Mỗi lần phải dùng giá trị hiện tại, không dùng mãi giá trị ban đầu.

## 16. Tính tổng có số âm, tìm theo tổng cần điều kiện khác

Cả chứng minh đoạn Fenwick, cập nhật và hiệu hai tiền tố đều dùng tính chất phép cộng. Chúng không đòi các số a[i] không âm.

Ví dụ:

```text
a = [5,-10,7].
Các tổng tiền tố lần lượt là 5,-5,2.
```

Fenwick vẫn trả đúng cả ba tổng. Chúng không tăng theo chỉ số vì có số âm.

Nếu cần “tìm vị trí đầu tiên có tổng tiền tố ít nhất K”, một phép tìm kiếm dựa trên tổng tiền tố không giảm không còn được bảo đảm với dãy trên. Không thêm tìm kiếm nhị phân chỉ vì mỗi lần prefixSum chạy nhanh.

Khi a là mảng tần suất và luôn không âm, các tổng tiền tố không giảm. Có những kỹ thuật tìm vị trí theo tổng trên Fenwick trong miền này, nhưng chúng có thêm điều kiện và cách cài riêng. Đây không phải chức năng có sẵn chỉ từ hai hàm add và prefixSum đã viết.

Phân biệt:

```text
Cập nhật delta âm: được phép trong bài tính tổng.
Tần suất âm: có thể bị cấm bởi ý nghĩa đếm.
Tìm theo thứ tự tổng: cần xem tính đơn điệu của các giá trị hiện tại.
```

Dùng một cấu trúc cho nhiều mục tiêu không làm các giả thiết của mục tiêu này tự áp sang mục tiêu khác.

## 17. Dùng Fenwick làm bảng tần suất có thứ tự

Một cách áp dụng tổng tiền tố là để a[p] đếm số phần tử có giá trị thuộc hạng p. Khi thêm một phần tử, cộng 1 ở hạng ấy; khi xóa một bản sao, trừ 1 sau khi đã bảo đảm bản sao đó tồn tại.

Khi đó prefixSum(r) trả số phần tử có hạng không vượt r, tính cả các bản sao.

Nếu miền giá trị thật lớn nhưng biết toàn bộ các giá trị sẽ xuất hiện, có thể:

1. Gom giá trị, sắp xếp và loại trùng.
2. Gán mỗi giá trị một hạng từ 1.
3. Cập nhật đếm tại hạng, không cấp mảng theo giá trị thật.

Ví dụ tọa độ phân biệt `[10,100,1000000]` có hạng `[1,2,3]`. Hỏi có bao nhiêu phần tử không vượt x, lấy r là số tọa độ không vượt x bằng upper_bound, rồi gọi prefixSum(r). Với x nhỏ hơn mọi tọa độ, r bằng 0 và truy vấn trả 0 hợp lệ.

Nén tọa độ giữ thứ tự so sánh, không giữ khoảng cách. Không coi chênh lệch hạng bằng chênh lệch giá trị thật hoặc dùng hạng để cộng các độ dài nếu bài cần tổng số học theo tọa độ.

Nếu một giá trị mới chưa được đưa vào danh sách nén xuất hiện giữa các giá trị cũ, việc chèn một hạng mới làm dịch nhiều chỉ số. Không thể tự ý thêm vào giữa mảng tọa độ rồi giữ nguyên Fenwick cũ. Cần có đủ miền tọa độ trước, một cận miền nhỏ có sẵn, hoặc một cách tổ chức khác phù hợp dữ liệu trực tuyến.

Đây là một ứng dụng để đọc ý nghĩa prefix, không thay cách cài lõi của bài.

## 18. Những yêu cầu không được giải bằng cách đổi tên hàm

### Min hoặc max đoạn

Phép tổng có nghịch đảo là phép trừ, nên tổng đoạn lấy được từ hai tiền tố. Min và max không có phép trừ tương ứng.

Ví dụ:

```text
Dãy: [10,1,2].
Max tiền tố 3 phần tử = 10.
Max tiền tố 1 phần tử = 10.
Max đoạn [2,3] = 2.
```

Lấy hiệu hai prefix-max bằng 0 không tạo ra 2. Không sửa `+=` thành max rồi giữ nguyên rangeSum bằng hiệu mà kỳ vọng có truy vấn max đoạn.

Có những biến thể Fenwick min, max phù hợp một số cập nhật đơn điệu, nhưng thao tác xóa cực trị cũ hoặc gán tăng, giảm tùy ý cần thiết kế khác. Segment tree thường là lựa chọn trực tiếp khi cần tổng hợp đoạn không có phép nghịch đảo và cập nhật điểm tùy ý.

### Cập nhật cả đoạn

Gọi add cho mọi vị trí từ left đến right có thể đúng về kết quả, nhưng tốn O(độ dài đoạn*log n). Không giữ mô tả “cập nhật O(log n)” cho lời giải ấy.

Có thể kết hợp Fenwick với mảng hiệu để hỗ trợ các tổ hợp cập nhật đoạn và truy vấn khác, hoặc dùng nhiều cây. Mỗi biến thể phải định nghĩa lại dữ liệu đang được giữ: tổng của mảng hiệu không có cùng ý nghĩa với tổng tiền tố của mảng gốc.

### Thay đổi độ dài và vị trí của dãy

Cấu trúc chính có n cố định. Thêm hoặc xóa giữa dãy làm chỉ số các phần tử sau thay đổi; chỉ gọi add tại một vị trí không mô phỏng sự dịch vị trí đó.

Nếu chỉ thêm cuối, cũng không đơn giản resize tree rồi giữ ô mới bằng 0: ô mới có thể cần tổng của cả một khối chứa những phần tử cũ. Cần một cách mở rộng có chứng minh hoặc dựng lại, không suy ra từ khả năng tăng size của vector.

## 19. Kiểm thử theo định nghĩa từng ô và từng thao tác

### Ca biên nhỏ

| Dữ liệu hoặc lệnh | Kết quả cần kiểm tra |
|---|---|
| n bằng 1, a[1] bằng 7 | PREFIX 0 bằng 0, PREFIX 1 bằng 7 |
| Sau đó ADD 1 -10 | PREFIX 1 bằng -3 |
| ADD một vị trí với delta 0 | Mọi tổng không đổi |
| n không phải lũy thừa hai | PREFIX n phải ghép đủ khối, không chỉ trả tree[n] |
| Cập nhật p bằng 1 | Mọi tiền tố không rỗng nhận thêm delta |
| Cập nhật p bằng n | Chỉ tiền tố n trong miền 0..n nhận thêm delta |
| Lặp nhiều ADD cùng một vị trí | Tổng tích lũy đúng mọi delta |
| Dãy toàn 0 | Mọi tổng ban đầu bằng 0 |
| Dãy có nhiều số âm | Không tự chặn kết quả âm về 0 |
| Giá trị và số lần cập nhật lớn | Tổng không tràn int |

Thử các kích thước quanh lũy thừa hai như 7, 8, 9 hoặc 15, 16, 17. Những kích thước này làm thay đổi các khối lớn và đường cập nhật, giúp phát hiện điều kiện biên sai.

Với n bằng 5 và dãy `[3,-2,5,1,4]`, tổng ban đầu phải là 11 dù tree[5] chỉ là 4. Đây là một ca ngắn phân biệt đúng ý nghĩa hai loại tổng.

### Đối chiếu bằng mảng trực tiếp

Trên dữ liệu nhỏ, giữ một mảng a tham chiếu:

```text
ADD p delta: a[p] += delta.
PREFIX r: cộng trực tiếp a[1..r].
```

Sinh các lệnh hợp lệ, gồm r bằng 0, p ở hai biên, delta âm và lặp một vị trí. So mọi câu trả lời với Fenwick.

Nếu hai cách khác nhau, ghi lại đầu vào và hạt giống nếu có. Tìm lệnh đầu tiên làm kết quả lệch thay vì chỉ nhìn tổng cuối: một lỗi cập nhật có thể bị một delta sau đó triệt tiêu tình cờ.

### Các quan hệ chẩn đoán

Trong mọi trạng thái hợp lệ:

```text
prefixSum(0) = 0.
prefixSum(i) - prefixSum(i - 1) = a[i].
```

Sau ADD p delta:

```text
Với r < p: tổng tiền tố r không đổi.
Với r ≥ p: tổng tiền tố r tăng đúng delta.
```

Nếu tự quan sát các ô trong chương trình thử nghiệm, tính lại từng đoạn [i-lowbit(i)+1,i] bằng mảng tham chiếu để kiểm tra bất biến tree. Phần quét chẩn đoán này chỉ dùng trên dữ liệu nhỏ, không đặt sau mọi lệnh lớn rồi tiếp tục báo cáo thời gian logarithm.

Có thể dựng hai Fenwick từ cùng dãy bằng n lần add và cách dựng tuyến tính, rồi đối chiếu mọi prefix và các cập nhật tiếp theo. Đó là kiểm tra sự tương đương của hai đường khởi tạo, không phải lý do để khởi tạo hai lần trong một cây.

Các kiểm thử ở đây là hướng dẫn thực hành dành cho người học; tài liệu không tuyên bố mã đã được chạy, đo hiệu năng hoặc được chấp nhận trên một hệ thống chấm cụ thể.

## 20. Khoanh vùng lỗi từ kết quả chấm

| Biểu hiện | Điều cần xem trước |
|---|---|
| Cập nhật không kết thúc | Có gọi add tại chỉ số 0 khiến lowbit bằng 0 không? |
| Sai ở phần tử cuối | Có cấp n thay vì n+1 ô hoặc dùng i < n thay vì i ≤ n không? |
| Chỉ đúng khi n là lũy thừa hai | Có trả tree[n] thay cho prefixSum(n) không? |
| Dãy ban đầu bị đếm đôi | Có dựng cây rồi lại add toàn bộ giá trị ban đầu một lần nữa không? |
| Truy vấn trả một phần tổng | Bước i-=lowbit có đúng, result có được cộng mọi ô trên đường đi không? |
| Kết quả phình lớn không hợp lý | Có cộng mọi tree[1..r] hoặc cập nhật cả những khối không chứa p không? |
| Sai sau SET lần thứ hai | Có trừ giá trị hiện tại hay mãi trừ giá trị ban đầu; có nhầm SET thành ADD không? |
| Sai khi có số âm | Có dùng kiểu không dấu cho delta hoặc chặn tổng âm không? |
| Sai khi tổng lớn | Tree, result và biểu thức đầu vào add có đủ kiểu rộng không? |
| TLE dù dùng BIT | Có quét toàn đoạn cho mỗi cập nhật, cấp lại cây hoặc dựng lại prefix mỗi lệnh không? |

Khi lỗi nằm ở chỉ số, viết xuống các ô mà một lệnh nhỏ phải chạm. Với n bằng 8, ADD 3 chỉ sửa 3, 4, 8; PREFIX 7 chỉ đọc 7, 6, 4. So sánh đường thực tế với hai dãy này thường chỉ ra ngay việc dùng sai dấu cộng, trừ hoặc trộn phiên bản 0-based và 1-based.

Nếu kết quả đúng trên ca nhỏ nhưng vượt thời gian, tính số lời gọi thật và tổng công việc khởi tạo. N lần add là khởi tạo O(n log n); dựng lại cả cây sau từng cập nhật vẫn là một thuật toán khác với cập nhật điểm logarithm.

## 21. Bài tập tự luyện

### Bài 1: đọc một bảng Fenwick

Cho a[1..6] bằng `[2,4,-1,3,5,-2]`.

- Tính tree[1] đến tree[6] theo định nghĩa đoạn.
- Liệt kê các chỉ số đọc khi hỏi PREFIX 6.
- Vì sao tổng không bằng riêng tree[6]?

### Bài 2: đường cập nhật

Với n bằng 10, thực hiện ADD 5 3.

- Những ô tree nào được cộng 3?
- Các tổng PREFIX 4, PREFIX 5, PREFIX 10 thay đổi thế nào?
- Tại sao tree[4] không được sửa?

### Bài 3: chuyển phép gán

Ban đầu a[2] bằng -4, nhận SET 2 6 rồi SET 2 1.

Tính hai delta. Nếu chương trình chỉ giữ Fenwick mà không giữ mảng a, có thể lấy lại giá trị hiện tại của a[2] bằng những truy vấn nào?

### Bài 4: quy ước 0-based ở đầu vào

Dãy ngoài có chỉ số 0..n-1, muốn cộng vào vị trí 0 và hỏi tổng nửa khoảng [0,3). Viết các tham số truyền vào hai hàm 1-based của bài. Tổng [left,right) được viết bằng hai prefix như thế nào?

### Bài 5: điều kiện đơn điệu

Dãy `[5,-10,7]` có các tổng tiền tố nào? Fenwick có trả đúng tổng không? Vì sao không thể tự dùng tính tăng của tổng tiền tố để tìm vị trí đầu tiên vượt một ngưỡng?

### Gợi ý tự đối chiếu

**Bài 1.** Tree là `[2,6,-1,8,5,3]` trên chỉ số 1..6. PREFIX 6 đọc 6 rồi 4, được `3 + 8 = 11`. Tree[6] chỉ chứa tổng hai phần tử tại 5,6.

**Bài 2.** Sửa các chỉ số 5,6,8; bước tiếp là 16 vượt 10. PREFIX 4 không đổi, PREFIX 5 và PREFIX 10 tăng 3. Đoạn của tree[4] là [1,4], không chứa vị trí 5.

**Bài 3.** Delta lần lượt là 10 và -5. Giá trị hiện tại tại 2 lấy bằng `prefixSum(2)-prefixSum(1)` trước khi tính delta của lần gán tương ứng.

**Bài 4.** Cộng vị trí ngoài 0 thì gọi add(1,delta). Tổng [0,3) gọi prefixSum(3). Tổng [left,right) là `prefixSum(right)-prefixSum(left)` theo cách bọc 0-based ấy.

**Bài 5.** Các tổng là 5,-5,2, không giảm đều theo chỉ số. Fenwick sum vẫn đúng vì chỉ cần phép cộng. Một thuật toán tìm theo tổng dựa trên đơn điệu sẽ thiếu điều kiện áp dụng.

Cài đặt Fenwick sum cần giữ một định nghĩa chung cho cả hai thao tác: tree[i] là tổng khối kết thúc tại i có độ dài lowbit(i). Truy vấn ghép những khối không giao nhau, cập nhật sửa những khối chứa điểm đổi. Khi quy ước chỉ số và ý nghĩa ADD được giữ nhất quán, cấu trúc cho phép xử lý tổng tiền tố động bằng một mảng gọn với chi phí logarithm cho mỗi thao tác.