# Duy trì kích thước và thông tin tổng hợp của từng thành phần

Disjoint Set Union, hay DSU, thường được dùng để trả lời hai phần tử có thuộc cùng một nhóm hay không. Khi mỗi nhóm còn có số thành viên, tổng tài nguyên hoặc mã thành viên nhỏ nhất, ta có thể giữ các thông tin ấy cùng với đại diện của nhóm thay vì quét lại mọi thành viên sau mỗi lần hợp.

Ý tưởng là: hai thành phần khác nhau không giao nhau; khi hợp chúng, thông tin của thành phần mới được tính từ thông tin của hai thành phần cũ. Với kích thước và tổng, chỉ cần phép cộng. Với mã nhỏ nhất và lớn nhất, dùng min và max.

Bài học xây dựng một DSU có kích thước, tổng giá trị, mã nhỏ nhất, mã lớn nhất và một số thống kê toàn cục. Ví dụ C++17 còn hỗ trợ đổi giá trị một thành viên, qua đó làm rõ sự khác nhau giữa dữ liệu của từng đỉnh và dữ liệu của cả thành phần.

## 1. Ô dữ liệu nào đại diện cho cả nhóm?

DSU biểu diễn mỗi thành phần bằng một cây cha. Gốc r thỏa:

```text
parent[r] = r.
```

Hàm find(v) đi theo cha để trả gốc của thành phần chứa v. Khi hợp hai cây, một trong hai gốc được giữ lại, gốc kia trở thành con.

Vì đại diện có thể đổi sau các lần hợp, quy ước lưu thông tin phải rõ:

```text
componentSize[r], componentSum[r], minId[r], maxId[r]
chỉ được xem là dữ liệu hiện hành của một thành phần khi r là gốc.
```

Muốn hỏi thông tin của thành phần chứa v:

```cpp
int r = find(v);
// Sau đó mới đọc metadata tại r.
```

Không đọc thẳng componentSize[v] chỉ vì v là đỉnh được hỏi. Nếu v đã trở thành một nút không phải gốc, ô ấy có thể còn số liệu của một nhóm cũ trước khi bị nhập.

Việc giữ thông tin bổ sung tại đại diện rồi kết hợp khi union được trình bày trong [cp-algorithms: Disjoint Set Union](https://cp-algorithms.com/data_structures/disjoint_set_union.html).

### Ví dụ dữ liệu cũ ở gốc đã mất vai trò

Ban đầu có các đỉnh 1, 2, 3. Sau khi hợp 1 và 2, giả sử gốc là 1:

```text
parent[1] = 1, componentSize[1] = 2.
parent[2] = 1, componentSize[2] có thể vẫn bằng 1.
```

Ô size của đỉnh 2 không còn là thông tin của một thành phần hiện hành. Truy vấn size(2) phải tìm gốc 1 và trả 2.

Không cần cập nhật size của mọi thành viên thành 2. Chính việc chỉ duy trì tại gốc giúp mỗi lần hợp không phải duyệt toàn bộ nhóm.

## 2. Đại diện không nhất thiết là thành viên nhỏ nhất

Một cách hợp hiệu quả là gắn cây nhỏ vào gốc cây lớn hơn, gọi là union by size. Khi hai cây bằng nhau, có thể giữ một trong hai theo quy tắc cài đặt.

Vì thế gốc phục vụ quản lý cấu trúc, không tự mang ý nghĩa “người có mã nhỏ nhất”, “đỉnh quan trọng nhất” hoặc “người được chọn làm trưởng nhóm” theo đề.

Ví dụ, nếu tập chứa các mã 2, 5, 8 có gốc 5, thì:

```text
leader = 5.
minId = 2.
maxId = 8.
size = 3.
```

Đừng buộc gốc luôn là mã nhỏ nhất chỉ để trả lời minId. Giữ minId riêng cho phép vừa hợp theo kích thước vừa trả lời yêu cầu ngữ nghĩa đúng.

Mã nhỏ nhất và lớn nhất cũng không nói thành phần là một khoảng liên tiếp. Với tập `{2, 5, 8}`, kích thước là 3, không phải `8 - 2 + 1 = 7`.

Các thư viện DSU có thể chọn đại diện và giá trị trả về khác nhau. Chẳng hạn [AtCoder Library DSU](https://atcoder.github.io/ac-library/production/document_en/dsu.html) có leader, size và merge trả đại diện sau hợp; không nên giả định mọi hàm merge trả bool báo có thay đổi. Lớp tự viết trong bài này sẽ dùng bool với ý nghĩa được nêu rõ.

## 3. Thông tin nào kết hợp được trong thời gian hằng số?

Giả sử hai thành phần rời nhau A, B có dữ liệu tổng hợp đã đúng. Một số công thức:

| Thông tin | Thành phần một đỉnh v | Sau khi hợp A và B |
|---|---|---|
| Số thành viên | 1 | `sizeA + sizeB` |
| Tổng giá trị | `value[v]` | `sumA + sumB` |
| Mã nhỏ nhất | v | `min(minIdA, minIdB)` |
| Mã lớn nhất | v | `max(maxIdA, maxIdB)` |
| Số đỉnh thỏa điều kiện cố định | 0 hoặc 1 | Cộng hai số đếm |
| XOR nhãn nguyên | Nhãn của v | `xorA ^ xorB` |
| GCD các nhãn | Nhãn của v theo quy ước đề | `gcd(gcdA, gcdB)` |
| Có ít nhất một đỉnh đặc biệt | Cờ của v | OR hai cờ |
| Mọi đỉnh đều đạt điều kiện | Cờ của v | AND hai cờ |

Một đại lượng phái sinh có thể cần nhiều thành phần nhỏ. Trung bình giá trị của nhóm không nên gộp bằng `(avgA + avgB)/2` khi hai nhóm khác kích thước. Giữ tổng và số lượng, rồi tính:

```text
average = (sumA + sumB) / (sizeA + sizeB).
```

Ví dụ nhóm một đỉnh có giá trị 10, nhóm ba đỉnh đều giá trị 2. Trung bình mới là 4, không phải trung bình của 10 và 2 bằng 6.

### Thứ tự hợp có ảnh hưởng kết quả không?

Với thông tin của một tập không có thứ tự, công thức kết hợp thường cần có tính kết hợp và giao hoán để không phụ thuộc cách chia hoặc thứ tự hợp. Cộng, min, max và các phép bit theo tập thuộc các mẫu phù hợp trên dữ liệu tương ứng.

Một chuỗi nối các tên thành viên không có tính giao hoán nếu quan tâm thứ tự. Chỉ nối chuỗi metadata theo hướng gốc sống sót không tự cho thứ tự tên mà đề yêu cầu.

Số thực cũng cần lưu ý: các phép cộng có thể khác sai số theo thứ tự hợp. Trong bài có giá trị nguyên và cận tổng phù hợp, dùng số nguyên để giữ kết quả chính xác.

## 4. Quy trình hợp và các vị trí dễ sai

Với hai đỉnh u, v:

```text
1. Tìm hai gốc a = find(u), b = find(v).
2. Nếu a == b, hai đỉnh đã cùng thành phần.
3. Nếu khác gốc, chọn gốc sống sót theo kích thước.
4. Gắn gốc còn lại vào nó.
5. Gộp mọi metadata vào đúng gốc sống sót.
6. Cập nhật thống kê toàn cục nếu thật sự hợp hai nhóm.
```

Một mẫu cốt lõi:

```cpp
int a = find(u);
int b = find(v);
if (a == b) {
    return false;
}

if (componentSize[a] < componentSize[b]) {
    std::swap(a, b);
}

parent[b] = a;
componentSize[a] += componentSize[b];
componentSum[a] += componentSum[b];
minId[a] = std::min(minId[a], minId[b]);
maxId[a] = std::max(maxId[a], maxId[b]);
return true;
```

Kết quả false có nghĩa không hợp thêm thành phần mới trong giao diện này. Nó không có nghĩa đầu vào u, v sai hoặc không có quan hệ giữa chúng.

### Kiểm tra cùng gốc trước khi cộng

Nếu bỏ điều kiện a bằng b, phép `size[a] += size[b]` sẽ tự cộng kích thước của một nhóm với chính nó. Một lệnh hợp lặp có thể làm số thành viên tăng gấp đôi dù không có đỉnh mới.

Các lệnh `MERGE 1 1`, `MERGE 1 2` lặp lại và `MERGE 2 1` sau khi đã nối đều phải giữ nguyên metadata của tập thành viên.

### Đổi vai hai gốc trước rồi mới ghi metadata

Sau swap, a mới là gốc sống sót. Mọi phép gộp phải dùng vai trò sau khi đổi, không tiếp tục ghi tổng vào gốc cũ của đối số u.

Không cần hoán đổi dữ liệu của cả hai thành phần chỉ để chọn a, b. Đổi hai biến chỉ số gốc là đủ; dữ liệu vẫn ở đúng vị trí của từng gốc.

### Không dùng rank làm kích thước

Nếu một DSU dùng union by rank, rank là thông tin hỗ trợ hình dạng cây, không phải số đỉnh trong tập. Muốn trả số thành viên vẫn cần size riêng. Ngược lại, dùng union by size có thể dùng chính kích thước thật để chọn gốc và trả truy vấn.

## 5. Nén đường đi không phải hợp thêm thành viên

Find có thể nén đường đi bằng cách cho các đỉnh trên đường tới gốc trỏ trực tiếp về gốc. Tập đỉnh của thành phần không thay đổi; chỉ đường cha trong biểu diễn thay đổi.

Với metadata theo thành phần:

```text
Nén đường đi chỉ sửa parent.
Không cộng thêm size hoặc sum khi một đỉnh được nối thẳng về gốc.
```

Nếu mỗi lần find lại cộng giá trị các đỉnh đã đi qua vào sum của gốc, truy vấn đọc sẽ làm tổng tăng sai. Thông tin thành viên đã được tính khi khởi tạo và khi hợp hai tập rời nhau.

Parent trong DSU cũng không phải cạnh thật của đồ thị ban đầu. Gắn một gốc vào một gốc khác là thao tác quản lý tập, có thể không tương ứng một cạnh đầu vào giữa hai gốc. Không dùng độ sâu cây parent để trả độ dài đường đi trong đồ thị.

Các DSU lưu khoảng cách hoặc quan hệ chênh lệch tới cha có những quy tắc cập nhật riêng khi nén. Chúng không thuộc cùng mẫu metadata chỉ đặt tại gốc của bài này.

## 6. Bài toán quản lý nhóm có giá trị thay đổi

### Đề bài

Có n đỉnh đánh số từ 1 đến n. Đỉnh v có giá trị nguyên ban đầu value[v]. Lúc đầu, mỗi đỉnh là một nhóm riêng. Thực hiện q lệnh:

| Lệnh | Ý nghĩa |
|---|---|
| `MERGE u v` | Hợp nhóm chứa u và nhóm chứa v; nếu đã cùng nhóm thì giữ nguyên |
| `SET v x` | Gán giá trị riêng của đỉnh v thành x |
| `INFO v` | In số đỉnh, tổng giá trị, mã nhỏ nhất, mã lớn nhất của nhóm chứa v |
| `STATS` | In số nhóm hiện có và kích thước nhóm lớn nhất |

MERGE và SET không in gì. Các lần hỏi phản ánh mọi cập nhật trước đó trong chuỗi lệnh. Đổi giá trị không chuyển đỉnh sang nhóm khác.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
-10^9 ≤ giá trị ban đầu, x ≤ 10^9
1 ≤ u, v ≤ n
```

Đầu vào:

```text
n q
value[1] value[2] ... value[n]
q dòng lệnh
```

Ví dụ:

```text
Input
6 12
5 -2 7 0 10 3
INFO 1
MERGE 1 3
MERGE 4 5
MERGE 3 5
INFO 4
STATS
SET 3 -7
INFO 5
MERGE 1 4
MERGE 2 6
INFO 6
STATS

Output
1 5 1 1
4 22 1 5
3 4
4 8 1 5
2 1 2 6
2 4
```

Sau ba lần hợp đầu, nhóm `{1, 3, 4, 5}` có tổng `5 + 7 + 0 + 10 = 22`, kích thước 4. Đỉnh 2 và 6 còn riêng, nên có ba nhóm.

Lệnh SET đổi giá trị đỉnh 3 từ 7 thành -7, làm tổng nhóm giảm 14 xuống 8. Mã nhỏ nhất, mã lớn nhất và số thành viên không đổi.

MERGE 1 4 không thay đổi gì vì hai đỉnh đã cùng nhóm. Sau MERGE 2 6, nhóm mới có giá trị `-2 + 3 = 1`, kích thước 2; tổng số nhóm còn 2, kích thước lớn nhất vẫn bằng 4.

## 7. Cập nhật giá trị một đỉnh bằng chênh lệch

Ngoài metadata ở gốc, giữ giá trị hiện tại riêng của từng đỉnh:

```text
vertexValue[v] = giá trị của chính v.
```

Với SET v x:

```text
r = find(v).
delta = x - vertexValue[v].
componentSum[r] += delta.
vertexValue[v] = x.
```

Những đỉnh khác không đổi. Vì nhóm chỉ mất giá trị cũ của v và nhận giá trị mới của v, cộng delta giữ đúng tổng.

Không gán `componentSum[r] = x`: x là giá trị của một thành viên, không phải tổng mới của cả nhóm. Không cộng x trực tiếp mà quên trừ giá trị cũ: đó là phép ADD, khác với SET.

Cần tìm gốc hiện tại ở mỗi lần cập nhật. Một gốc đã lưu từ trước có thể trở thành con sau MERGE; cập nhật vào ô tổng của gốc cũ sẽ không ảnh hưởng tổng hiện hành ở đại diện mới.

Ví dụ một đỉnh lần lượt có giá trị 7, SET thành -7 rồi SET thành 2. Hai delta là -14 và 9, không phải -14 và -5 từ giá trị ban đầu. Mảng vertexValue phải được cập nhật sau mỗi SET.

## 8. Thống kê toàn cục cập nhật cùng lúc hợp

### Số nhóm hiện có

Ban đầu có n nhóm. Mỗi lần hợp hai gốc khác nhau giảm đúng một nhóm. Lệnh hợp trong cùng một nhóm không thay đổi số nhóm.

```text
components = n lúc khởi tạo.
Sau hợp thành công: components -= 1.
```

Không giảm sau mọi lệnh MERGE hoặc mọi cạnh được đọc. Một nhóm có thể nhận nhiều quan hệ nội bộ mà không tạo lần hợp thành phần mới.

### Kích thước lớn nhất

Vì bài chỉ hợp, không tách và không xóa đỉnh, kích thước thành phần chỉ tăng hoặc giữ nguyên. Sau hợp:

```text
largest = max(largest, kích thước nhóm mới).
```

Ban đầu largest bằng 1 vì n ít nhất 1. SET không đổi số thành viên nên không cần sửa largest.

Tính đơn điệu này đặc biệt dành cho kích thước trong mô hình chỉ hợp. Tổng giá trị lớn nhất của một nhóm không có cùng tính chất nếu giá trị có thể âm hoặc SET có thể làm giảm tổng. Không lấy công thức duy trì largest theo size rồi đổi tên thành largestSum mà giữ nguyên lập luận.

## 9. Chương trình C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

struct ComponentInfo {
    int size;
    long long sum;
    int minId;
    int maxId;
};

class DSU {
private:
    std::vector<int> parent;
    std::vector<int> componentSize;
    std::vector<int> smallest;
    std::vector<int> largestId;
    std::vector<long long> componentSum;
    std::vector<long long> vertexValue;
    int componentCount;
    int largestSize;

public:
    explicit DSU(const std::vector<long long>& initial)
        : parent(initial.size()),
          componentSize(initial.size(), 1),
          smallest(initial.size()),
          largestId(initial.size()),
          componentSum(initial),
          vertexValue(initial),
          componentCount(static_cast<int>(initial.size()) - 1),
          largestSize(1) {
        std::iota(parent.begin(), parent.end(), 0);
        std::iota(smallest.begin(), smallest.end(), 0);
        std::iota(largestId.begin(), largestId.end(), 0);
        componentSize[0] = 0;
    }

    int find(int vertex) {
        int root = vertex;
        while (parent[root] != root) {
            root = parent[root];
        }

        while (vertex != root) {
            int next = parent[vertex];
            parent[vertex] = root;
            vertex = next;
        }
        return root;
    }

    bool merge(int u, int v) {
        int a = find(u);
        int b = find(v);
        if (a == b) {
            return false;
        }

        if (componentSize[a] < componentSize[b]) {
            std::swap(a, b);
        }

        parent[b] = a;
        componentSize[a] += componentSize[b];
        componentSum[a] += componentSum[b];
        smallest[a] = std::min(smallest[a], smallest[b]);
        largestId[a] = std::max(largestId[a], largestId[b]);

        --componentCount;
        largestSize = std::max(largestSize, componentSize[a]);
        return true;
    }

    void setValue(int vertex, long long newValue) {
        int root = find(vertex);
        componentSum[root] += newValue - vertexValue[vertex];
        vertexValue[vertex] = newValue;
    }

    ComponentInfo info(int vertex) {
        int root = find(vertex);
        return {componentSize[root], componentSum[root],
                smallest[root], largestId[root]};
    }

    int components() const {
        return componentCount;
    }

    int maximumSize() const {
        return largestSize;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    std::vector<long long> initial(n + 1, 0);
    for (int vertex = 1; vertex <= n; ++vertex) {
        std::cin >> initial[vertex];
    }

    DSU groups(initial);

    for (int query = 0; query < queryCount; ++query) {
        std::string command;
        std::cin >> command;

        if (command == "MERGE") {
            int u, v;
            std::cin >> u >> v;
            groups.merge(u, v);
        } else if (command == "SET") {
            int vertex;
            long long newValue;
            std::cin >> vertex >> newValue;
            groups.setValue(vertex, newValue);
        } else if (command == "INFO") {
            int vertex;
            std::cin >> vertex;
            ComponentInfo result = groups.info(vertex);
            std::cout << result.size << ' ' << result.sum << ' '
                      << result.minId << ' ' << result.maxId << '\n';
        } else if (command == "STATS") {
            std::cout << groups.components() << ' '
                      << groups.maximumSize() << '\n';
        }
    }

    return 0;
}
```

Mã dùng chỉ số 1..n ở mọi lời gọi. Ô 0 là phần dư phục vụ cách cấp mảng, không được đưa vào bất kỳ nhóm thật nào; ràng buộc lệnh bảo đảm điều đó. Lớp giả định initial có ít nhất hai ô, tương ứng n ít nhất 1 theo đề.

Find dùng hai lượt lặp: lượt đầu tìm gốc, lượt sau nén mọi nút trên đường về gốc đó. Không có phép gộp metadata trong find.

Info trả một bản giá trị gồm bốn trường. Không trả một tham chiếu mà người gọi dễ tiếp tục xem như dữ liệu cập nhật tự động sau MERGE. Nếu lưu ComponentInfo rồi sửa nhóm, bản đã lưu chỉ là ảnh chụp tại thời điểm truy vấn.

Sau khi xây DSU, vector initial ở main vẫn tồn tại cùng các mảng trong lớp. Điều này không đổi bậc bộ nhớ O(n), nhưng là một bản dữ liệu cần tính khi ước lượng dung lượng thực tế.

## 10. Chứng minh các thông tin tổng hợp luôn đúng

Ta duy trì bất biến sau mỗi lệnh:

1. Các cây DSU chia đúng tập đỉnh thành những nhóm hiện hành.
2. Với mỗi gốc r, size tại r bằng số đỉnh trong nhóm; sum bằng tổng vertexValue của các đỉnh ấy; smallest và largestId bằng hai mã cực trị thật.
3. ComponentCount bằng số gốc thật trong 1..n; largestSize bằng kích thước lớn nhất của các nhóm.

### Cơ sở

Mỗi đỉnh tự làm gốc. Một nhóm chỉ có v có kích thước 1, tổng bằng giá trị của v và hai mã cực trị đều bằng v. Có n nhóm, mỗi nhóm kích thước 1. Mọi điều kiện đúng sau khởi tạo.

### Find và truy vấn

Nén đường đi thay cha bằng gốc cùng cây, không thêm hoặc bỏ thành viên. Các nhóm và metadata ở gốc không đổi, nên bất biến tiếp tục đúng.

Info tìm gốc rồi đọc các trường theo bất biến, nên trả đúng nhóm của đỉnh được hỏi. Stats đọc hai thống kê toàn cục đã đúng. Những truy vấn này không làm thay đổi các giá trị thành viên.

### Hợp hai nhóm khác nhau

Hai gốc khác nhau đại diện hai tập không giao. Gắn một gốc vào gốc kia hợp đúng hai tập. Vì không giao, số thành viên và tổng giá trị được cộng mà không đếm lại đỉnh nào.

Min của hai mã nhỏ nhất là mã nhỏ nhất của hợp hai tập; lập luận tương tự cho max. Gốc sống sót nhận toàn bộ metadata của tập mới. Gốc bị gắn không còn được đọc như một thành phần độc lập, nên không cần sửa tất cả ô dữ liệu cũ của nó.

Số nhóm giảm đúng 1. Chỉ nhóm mới có kích thước khác trước và nó không nhỏ hơn hai nhóm vừa hợp, nên lấy max giữa kích thước lớn nhất cũ và kích thước mới cho thống kê đúng.

Nếu hai gốc trùng nhau, lệnh trả về trước khi sửa metadata và thống kê; cùng một tập không bị cộng hai lần.

### Đổi giá trị

SET chỉ thay giá trị của đúng một đỉnh v. Tổng nhóm mới bằng tổng cũ trừ giá trị cũ của v cộng x, chính là cộng delta. Thành viên, mã đỉnh, kích thước và số nhóm đều không đổi.

Mảng vertexValue được gán x để lần SET sau tính chênh lệch từ trạng thái hiện tại. Các nhóm khác không bị sửa. Do đó bất biến được giữ.

Từ cơ sở và các trường hợp trên, mọi kết quả của chương trình đúng với toàn bộ chuỗi lệnh.

## 11. Độ phức tạp và cận số học

Với union by size và nén đường đi, các thao tác DSU có thời gian O(alpha(n)) cộng dồn, trong đó alpha là hàm Ackermann ngược tăng rất chậm. [Tài liệu DSU của AtCoder Library](https://atcoder.github.io/ac-library/production/document_en/dsu.html) cũng dùng cận cộng dồn này cho merge, leader và size.

Mỗi lần hợp thành công trong bài chỉ có một số cố định phép cộng, min, max. Mỗi SET và INFO cũng chỉ tìm gốc rồi xử lý một số trường cố định.

```text
Khởi tạo: O(n).
MERGE:    O(alpha(n)) cộng dồn.
SET:      O(alpha(n)) cộng dồn.
INFO:     O(alpha(n)) cộng dồn.
STATS:    O(1).
Tổng:     O(n + q*alpha(n)) theo số lệnh tối đa.
Bộ nhớ:   O(n).
```

Cộng dồn mô tả tổng công việc qua một chuỗi thao tác, không khẳng định mọi lần find riêng đều thực hiện đúng một số bước hằng.

Chương trình không cần giữ toàn bộ lịch sử MERGE, danh sách cạnh hoặc danh sách thành viên cho các truy vấn đang hỏi. Đây là một phần lý do bộ nhớ chỉ theo n.

### Kiểu số cho kích thước và tổng

Kích thước, số nhóm và mã đỉnh không vượt 200000, nên int phù hợp trong môi trường int 32 bit thông thường.

Mỗi giá trị thành viên luôn nằm trong `[-10^9, 10^9]`, nên tổng một nhóm có độ lớn không vượt:

```text
200000*10^9 = 2*10^14.
```

Delta của một SET có độ lớn không vượt `2*10^9`. Mã giữ cả giá trị, tổng và phép trừ trong long long. Không chỉ gán kết quả int đã tràn vào một biến long long rồi coi là an toàn.

Đổi giá trị nhiều lần không làm tổng thật vượt cận trên nếu mọi giá trị hiện tại vẫn trong ràng buộc. Cận theo số lần cập nhật không cần dùng để thay cận theo các giá trị đang sống, nhưng công thức delta phải được cài đúng.

### Ước lượng dữ liệu mảng

Lớp có bốn mảng int và hai mảng long long. Main còn giữ một mảng initial kiểu long long. Nếu int chiếm 4 byte và long long chiếm 8 byte, tổng phần tử của bảy mảng là khoảng:

```text
(n + 1)*(4*4 + 3*8) = 40*(n + 1) byte.
```

Với n bằng 200000, phép tính cho 8000040 byte, chưa gồm đối tượng vector, bộ cấp phát, dữ liệu luồng nhập xuất và phần khác. Đây là phép ước lượng theo giả định kích thước kiểu, không phải số đo mức bộ nhớ khi chạy.

Có thể giảm một số bản dữ liệu hoặc dùng cách đóng gói khác nếu cần, nhưng những thay đổi ấy phải giữ nguyên khả năng cập nhật giá trị riêng của mỗi đỉnh.

## 12. Tổng có phép cập nhật thuận tiện, cực trị thì không luôn có

Mã mẫu giữ minId và maxId của **mã đỉnh**, những mã không thay đổi khi SET. Không nhầm chúng với minValue, maxValue của **giá trị**.

Nếu giá trị của các đỉnh cố định suốt bài, có thể thêm:

```text
minValue[r] = giá trị nhỏ nhất trong nhóm.
maxValue[r] = giá trị lớn nhất trong nhóm.
```

Khởi tạo bằng value[v], rồi hợp bằng min hoặc max. Không cần quét thành viên.

### Khi giá trị thành viên có thể đổi

Giả sử nhóm có giá trị `[2, 7]`, minValue đang bằng 2. SET phần tử 2 thành 9 làm min mới bằng 7. Chỉ biết min cũ là 2 và giá trị mới là 9 chưa cho biết phần tử đứng sau trong thứ tự giá trị là gì.

Câu lệnh:

```text
minValue[r] = min(minValue[r], newValue)
```

chỉ có thể phát hiện một giá trị mới nhỏ hơn, không loại được một min cũ đã biến mất. Max có vấn đề đối xứng khi cực đại cũ giảm.

Nếu cần SET tùy ý và hỏi min, max động, phải giữ thêm dữ liệu, chẳng hạn đa tập các giá trị của từng nhóm, tần suất hoặc một cấu trúc khác phù hợp. Phải tính lại cả chi phí hợp hai cấu trúc và chi phí đổi một phần tử.

Không giữ một số min, max rồi quảng cáo mọi cập nhật vẫn O(alpha(n)). Cận đó chỉ áp dụng khi công việc metadata sau find là hằng số như bài mẫu.

### Cờ OR cũng có giới hạn khi xóa tính chất

Với điều kiện một đỉnh có phải “đặc biệt” hay không, một cờ hasSpecial của nhóm đủ nếu chỉ hợp những nhãn cố định. Nếu có lệnh bỏ tính chất đặc biệt ở một đỉnh, không thể đặt hasSpecial về false mà không biết nhóm còn đỉnh đặc biệt khác hay không.

Giữ số đỉnh đặc biệt specialCount[r] giải quyết được trường hợp cập nhật cờ riêng: cộng delta 1 hoặc -1 tại gốc, rồi trả `specialCount[r] > 0`. Thông tin cần giữ phụ thuộc cả phép hợp lẫn loại cập nhật được phép.

## 13. Khi thông tin tổng hợp không có kích thước cố định

### Số màu phân biệt

Hai nhóm có số màu phân biệt lần lượt 3 và 4 không nhất thiết tạo 7 màu. Có thể trùng màu giữa hai nhóm, và chỉ hai số đếm cũ không đủ biết phần giao.

Nếu miền màu rất nhỏ, có thể giữ một mask màu, hợp bằng OR rồi đếm số bit. Khi miền màu lớn, có thể cần tập màu hoặc bảng tần suất, với chi phí và bộ nhớ riêng.

### Danh sách thành viên

Size cho biết có bao nhiêu đỉnh, nhưng không tự liệt kê các đỉnh ấy. Muốn liệt kê nhóm của v bằng DSU cơ bản, có thể quét mọi đỉnh x và kiểm tra `find(x) == find(v)`. Cách đó theo số đỉnh cần quét, không phải O(alpha(n)) cho cả danh sách.

Không kiểm tra `parent[x] == root` thay cho find(x): một đỉnh có thể còn trỏ qua nút trung gian dù thuộc cùng nhóm.

Nếu cần liệt kê thường xuyên, có thể giữ danh sách hoặc túi dữ liệu riêng theo thành phần. Khi gộp, việc nối hoặc chuyển dữ liệu phải được phân tích theo cấu trúc thực tế. DSU chỉ biết có cùng nhóm không, không cung cấp miễn phí mọi phép duyệt thành viên.

### Gộp tập nhỏ vào tập lớn

Nếu phải chuyển từng bản ghi khi hợp hai túi, gộp túi nhỏ vào túi lớn là một kỹ thuật thường dùng. Trong mô hình đơn giản mỗi đỉnh có một bản ghi và nhóm chỉ hợp, mỗi lần một bản ghi bị chuyển, số thành viên trong nhóm chứa nó ít nhất tăng gấp đôi. Một đỉnh vì vậy bị chuyển O(log n) lần.

Nếu mỗi lần chèn bản ghi vào một cấu trúc có thứ tự tốn O(log n), tổng phần chuyển có thể có cận O(n log² n), ngoài các thao tác khác. Đây không còn là chi phí hằng số cho metadata.

Union by size của mảng parent và kỹ thuật chuyển túi nhỏ vào túi lớn có thể phối hợp, nhưng là hai phần việc khác nhau. Chỉ đổi parent của một gốc không tự chuyển những phần tử trong một std::set hay std::multiset đang gắn với nó.

Với các nhãn gộp bị trùng hoặc dữ liệu còn được thêm, xóa trong từng túi, cần chọn đại lượng tăng trưởng phù hợp để chứng minh cận di chuyển, không dùng máy móc lập luận một bản ghi cố định trên mỗi đỉnh.

## 14. Số cạnh: có sự kiện không làm thay đổi tập đỉnh

Trong bài MERGE mẫu, lệnh cùng nhóm không làm đổi dữ liệu thành viên. Nhưng nếu lệnh thực sự biểu diễn **thêm một cạnh** vào đồ thị vô hướng, số cạnh của thành phần phải tăng dù hai đầu đã liên thông.

Gọi edgeCount[r] là số cạnh đầu vào trong thành phần. Khi thêm cạnh u, v:

```text
a = find(u), b = find(v).
Nếu a != b:
    Hợp hai nhóm.
    edgeCount[newRoot] = edgeCount[a] + edgeCount[b] + 1.
Nếu a == b:
    edgeCount[a] += 1.
```

Phải lấy dữ liệu của hai gốc cũ đúng lúc, trước khi ghi đè những ô cần dùng, và dùng gốc sống sót sau việc đổi vai theo kích thước.

Không chỉ đếm số lần union thành công. Một nhóm ba đỉnh có thể nhận ba cạnh tạo tam giác: có hai lần union thành công nhưng ba cạnh thật. Cây parent DSU vẫn là một cây quản lý nhóm, không phải bằng chứng đồ thị gốc không có chu trình.

Với một thành phần liên thông vô hướng có V đỉnh, E cạnh, nếu đếm đúng các cạnh của đồ thị đang xét, nó là cây khi `E = V - 1`. Những cạnh nội bộ vượt số lượng ấy biểu hiện chu trình theo mô hình đồ thị tương ứng.

### Cạnh lặp và self-loop theo định nghĩa đề

Nếu mỗi bản ghi cạnh được coi là một cạnh riêng của đa đồ thị, cạnh lặp và self-loop cũng tăng edgeCount. Nếu đề là đồ thị đơn và yêu cầu bỏ qua cạnh đã tồn tại, cần thêm cách nhận diện cặp cạnh trùng trước khi đếm.

DSU không tự biết hai lệnh cùng đầu mút là thêm một cạnh mới hay lặp lại quan hệ đã có. Mô hình sự kiện của đề quyết định các trường ngoài metadata thành viên.

Nếu một cờ như “thành phần có chu trình” được giữ, nó cũng có thể đổi khi thêm cạnh bên trong nhóm. Không đưa mọi công việc metadata vào riêng nhánh union thành công rồi bỏ qua các sự kiện nội bộ.

## 15. Thống kê toàn cục từ các thành phần

### Số cặp đỉnh liên thông

Giả sử cần số cặp đỉnh phân biệt không có thứ tự nằm cùng một nhóm. Một nhóm size s đóng góp:

```text
s*(s - 1)/2.
```

Khi hợp hai nhóm có size a, b, những cặp mới trở nên liên thông gồm một đỉnh ở nhóm thứ nhất và một ở nhóm thứ hai. Có đúng a*b cặp.

```cpp
connectedPairs += 1LL * sizeA * sizeB;
```

Tính từ hai kích thước cũ, trước khi cộng chúng thành size mới. Không tăng khi hai gốc đã trùng nhau. Với n bằng 200000, số cặp tối đa là 19999900000, vượt int 32 bit, dù từng size vẫn vừa int.

Nếu muốn số cặp chưa liên thông, có thể lấy `n*(n-1)/2 - connectedPairs`, với phép nhân thực hiện trong kiểu đủ rộng.

### Số nhóm đạt ngưỡng kích thước

Với ngưỡng K cố định, giữ số nhóm có size ít nhất K. Khi hợp hai nhóm khác nhau:

```text
Trừ đóng góp 0 hoặc 1 của từng nhóm cũ.
Hợp và tính size mới.
Cộng đóng góp của nhóm mới.
```

Không chỉ tăng khi size mới đạt ngưỡng: hai nhóm cũ có thể đều đã đạt, khi hợp chúng số nhóm đạt ngưỡng giảm từ 2 xuống 1.

### Tổng lớn nhất giữa mọi nhóm

Khác với kích thước lớn nhất trong mô hình chỉ hợp, tổng nhóm có thể giảm. Ví dụ hai nhóm có tổng 10 và -20, hợp chúng tạo tổng -10. Không thể tiếp tục coi 10 là tổng của một nhóm còn tồn tại nếu đó là nhóm duy nhất từng đạt 10.

Có thể dùng một multiset lưu một tổng cho mỗi nhóm hiện hành. Trước khi hợp, xóa đúng một bản sao của mỗi tổng cũ; sau hợp, thêm tổng mới. Trước SET, xóa một bản sao tổng cũ của gốc, sửa rồi thêm tổng mới.

Các nhóm khác nhau có thể cùng tổng. `erase(value)` của multiset có thể xóa mọi bản sao; khi chỉ bỏ một nhóm, cần tìm và erase iterator của đúng một phần tử. Cấu trúc toàn cục có thêm chi phí logarithm và bộ nhớ theo số nhóm.

Điều này cho thấy cùng là “thông tin tổng hợp”, một trường tại gốc và một thống kê trên tập mọi gốc có thể đòi hỏi hai cách duy trì khác nhau.

## 16. Giới hạn của DSU mở rộng metadata

### Tách nhóm hoặc xóa cạnh

DSU thường chỉ hợp các nhóm. Xóa một cạnh đồ thị có thể làm một thành phần tách đôi, nhưng các mảng size và sum ở gốc không giữ đủ lịch sử liên kết để biết phần nào tách ra.

Không sửa bằng cách trừ 1 vào size hoặc đặt một parent tùy ý về chính nó. Cây parent không phải cây cạnh đầu vào và một đỉnh có thể vẫn liên thông qua đường khác.

Một số bài có thể được xử lý ngoại tuyến theo thứ tự ngược, rollback hoặc cấu trúc kết nối động, nhưng đó là những mô hình cần thuật toán riêng. Thêm vài trường metadata không tạo ra khả năng tách nhóm tổng quát.

### Xóa một thành viên

Nếu “xóa” chỉ làm giá trị của đỉnh thành 0 hoặc không tính nó vào một thống kê, có thể duy trì một cờ hoạt động và số lượng hoạt động riêng tại gốc nếu quy tắc liên thông không đổi. Khi ấy componentSize quản lý cây và activeCount của bài là hai đại lượng khác nhau.

Nếu xóa đỉnh còn làm mất những đường nối qua đỉnh đó, bài toán có thể tách thành phần và không còn giải bằng cập nhật một số đếm đơn giản.

### Cộng một giá trị cho cả nhóm

Về tổng, nhóm size s nhận thêm x trên mọi thành viên thì sum tăng s*x. Nhưng nếu sau đó có SET một đỉnh, chương trình cần biết giá trị hiện tại riêng của đỉnh ấy sau mọi lần cộng nhóm.

Chỉ sửa componentSum rồi giữ vertexValue cũ không đủ cho SET, vì delta tiếp theo sẽ trừ sai giá trị cũ. Cần một mô hình bổ sung để theo dõi phần tăng theo lịch sử nhóm, hoặc một cấu trúc hỗ trợ đúng tập thao tác.

Không dùng công thức tổng của một lệnh để kết luận toàn bộ các lệnh kết hợp đã được hỗ trợ.

### Các điều kiện đồ thị phức tạp

Kích thước, tổng và số cạnh không tự trả đường đi ngắn nhất, số cầu hoặc tính hai phía của thành phần. Một số tính chất có thể dùng DSU mở rộng quan hệ giữa các đỉnh, nhưng chúng cần trạng thái và phép cập nhật riêng; không suy ra chỉ từ một cờ gộp OR tại gốc.

## 17. Dữ liệu kiểm thử đánh vào từng giả định

### Khởi tạo và tập một phần tử

- n bằng 1, q bằng 0: không có đầu ra.
- INFO trên một đỉnh ban đầu phải trả `1 value v v`.
- STATS ban đầu phải trả `n 1`.
- MERGE v v không đổi thông tin hoặc số nhóm.
- SET trên một đỉnh riêng làm sum bằng đúng giá trị mới, kể cả âm hoặc 0.

### Hợp thật và hợp lặp

Với giá trị ban đầu `[5, -2, 7]`:

```text
MERGE 1 2.
INFO 2 phải trả 2 3 1 2.
MERGE 2 1.
INFO 1 vẫn trả 2 3 1 2.
MERGE 2 3.
INFO 3 phải trả 3 10 1 3.
STATS phải trả 1 3.
```

Ca này phát hiện tự cộng metadata khi cùng gốc và lỗi truy vấn tại một nút không còn là gốc.

### Hợp nhóm lớn qua một đỉnh không đại diện

Tạo hai nhóm có ít nhất hai thành viên, rồi gọi MERGE qua các thành viên bên trong, không chỉ qua gốc đã biết. Mọi lệnh đều phải gọi find trước khi lấy size hoặc sum.

Cố ý tạo một nhóm có mã lớn nhưng kích thước lớn hơn, rồi nhập một đỉnh mã nhỏ vào nó. Đại diện có thể không phải mã nhỏ nhất; minId vẫn phải phản ánh mã thật nhỏ nhất.

### Đổi giá trị nhiều lần và đổi gốc

```text
SET một đỉnh thành giá trị mới.
MERGE nhóm của nó vào một nhóm lớn hơn.
SET lại chính đỉnh ấy.
INFO từ nhiều thành viên của nhóm mới.
```

Mọi INFO phải cho cùng bốn trường, và tổng phải dùng giá trị cập nhật mới nhất. Lặp SET cùng một giá trị phải có delta bằng 0, không làm sum tăng thêm.

### Biên số học và tính chất thành viên

- Hợp rất nhiều đỉnh giá trị gần `10^9`: sum cần vượt int mà vẫn đúng trong long long.
- Trộn các giá trị âm và dương có tổng bằng 0: tổng 0 không biểu diễn nhóm rỗng.
- Một nhóm chứa các mã cách xa nhau: size không được tính từ maxId trừ minId.
- Hợp hết các đỉnh rồi lặp nhiều MERGE: size phải giữ n, components giữ 1.

## 18. Đối chiếu với một lời giải đơn giản trên n nhỏ

Một chương trình tham chiếu có thể giữ nhãn nhóm của từng đỉnh. Khi MERGE hai nhóm khác nhau, quét toàn bộ đỉnh và thay nhãn nhóm bị nhập. SET chỉ sửa giá trị đỉnh. Khi INFO, quét mọi đỉnh cùng nhãn để tính lại size, sum, minId, maxId.

Cách này có thể tốn O(n) mỗi lệnh, không phù hợp giới hạn lớn, nhưng dễ kiểm tra vì nó tính trực tiếp theo định nghĩa.

Sinh các chuỗi lệnh ngắn gồm:

```text
Hợp hai đỉnh ngẫu nhiên, gồm cả hai đỉnh giống nhau.
Hợp lặp những cặp đã cùng nhóm.
Gán giá trị âm, 0, dương, đôi khi gán lại giá trị hiện tại.
Hỏi nhóm qua những thành viên khác nhau.
Hỏi thống kê trước và sau các lần hợp.
```

So sánh toàn bộ kết quả truy vấn của hai cách. Khi có khác biệt, lưu đầu vào cùng hạt giống nếu dùng sinh ngẫu nhiên, rồi tìm lệnh đầu tiên tạo trạng thái khác.

### Các bất biến có thể tính lại để chẩn đoán

Ở dữ liệu nhỏ, sau mỗi lệnh:

```text
Tổng size của mọi gốc thật bằng n.
Số gốc thật bằng componentCount.
Max size ở các gốc bằng largestSize.
Tổng componentSum của các gốc bằng tổng vertexValue của mọi đỉnh.
Mọi đỉnh cùng gốc trả cùng ComponentInfo.
minId[root] và maxId[root] đều là thành viên thật của nhóm đó.
```

Chỉ cộng metadata tại các gốc. Cộng mọi ô size hoặc sum, kể cả các gốc cũ đã trở thành con, sẽ đếm thêm những bản dữ liệu không hiện hành và tạo một kiểm tra sai.

Có thể quét lại từng nhóm để đối chiếu mọi trường; đây là công việc chẩn đoán trên dữ liệu nhỏ, không thêm vào mỗi lệnh của lời giải n lớn rồi tiếp tục ghi cận gần hằng số.

Các hướng kiểm thử trong bài là hướng dẫn cho người học. Tài liệu không tuyên bố mã đã được chạy hoặc chấp nhận trên một hệ thống chấm, và không đưa ra số đo thời gian hay bộ nhớ thực tế.

## 19. Đọc kết quả chấm để tìm lỗi metadata

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Size tăng sau một lệnh hợp lặp | Có kiểm tra hai gốc trùng trước khi cộng không? |
| Hỏi đỉnh này đúng, đỉnh khác cùng nhóm sai | Có đọc metadata tại đỉnh thay vì find(đỉnh) không? |
| Sai khi nhóm nhỏ nhập vào nhóm lớn | Sau swap, mọi trường có được ghi vào gốc sống sót không? |
| Tổng tăng chỉ vì gọi INFO | Có vô tình cộng dữ liệu trong find hoặc nén đường đi không? |
| SET đầu đúng, SET tiếp sai | Mảng giá trị riêng có được gán lại, delta có trừ giá trị hiện tại không? |
| SET sai sau MERGE | Có dùng gốc đã lưu cũ để cập nhật tổng không? |
| Components giảm quá nhiều | Có giảm ở mọi lệnh MERGE thay vì chỉ khi hai gốc khác nhau không? |
| MinId bằng leader nhưng không nhỏ nhất | Có nhầm đại diện cấu trúc với mã nhỏ nhất của nhóm không? |
| Sai khi thêm cạnh trong cùng nhóm | Trường đang hỏi là metadata thành viên hay số sự kiện cạnh cần cập nhật riêng? |
| MinValue sai sau SET | Có chỉ dùng min cũ mà không có thông tin phần tử thay thế không? |
| TLE dù DSU gần hằng số | Có quét mọi thành viên, duyệt lại gốc hoặc gộp cấu trúc lớn trong mỗi lệnh không? |
| Sai ở tổng lớn | Kiểu của sum, delta và tích số lượng có đủ rộng ngay từ phép tính không? |

Nếu một trường sai nhưng các trường khác đúng, xem cách khởi tạo, công thức hợp và loại cập nhật tác động tới riêng trường đó. Nếu mọi metadata của cùng nhóm đều sai, kiểm tra find và việc chọn gốc trước khi đi sâu vào từng công thức.

Không cố sửa bằng cách cập nhật lại metadata cho mọi nút sau mỗi lần hợp. Cách đó có thể che một lỗi đọc sai vị trí, đồng thời phá hiệu quả mà cách lưu tại gốc đang hướng tới.

## 20. Bài tập tự luyện

### Bài 1: cập nhật và hợp lặp

Có bốn đỉnh với giá trị `[2, -5, 7, 4]`, thực hiện:

```text
MERGE 1 3
MERGE 2 4
SET 3 1
MERGE 3 4
MERGE 1 2
```

Tính thông tin INFO 2 và STATS sau chuỗi lệnh. Vì sao lệnh cuối không được cộng thêm size và sum?

### Bài 2: kích thước và đại diện

Một DSU hợp theo kích thước, gốc hiện tại của tập `{1, 4, 6}` là 4. Các giá trị size, minId, maxId phải bằng bao nhiêu? Nếu muốn đỉnh nhỏ nhất là “người đại diện” theo định nghĩa đầu ra, có cần đổi cây parent để gốc bằng 1 không?

### Bài 3: một trường không đủ

Nhóm đang có giá trị `[3, 3, 8]`, chỉ lưu minValue bằng 3. Gán một phần tử 3 thành 10 rồi gán phần tử 3 còn lại thành 11. Min mới ở mỗi bước là gì? Vì sao không thể xử lý toàn bộ chuỗi bằng phép `min(minValue, newValue)`?

### Bài 4: đếm cặp liên thông

Ban đầu có hai nhóm kích thước 3 và 5. Hợp chúng tạo bao nhiêu cặp đỉnh mới liên thông? Kiểm tra bằng hiệu:

```text
C(8, 2) - C(3, 2) - C(5, 2).
```

Nếu gọi hợp lại qua hai đỉnh trong nhóm mới, số cặp tăng thêm bao nhiêu?

### Bài 5: số cạnh khác số lần hợp

Đồ thị vô hướng ban đầu có ba đỉnh riêng. Thêm lần lượt cạnh `(1,2)`, `(2,3)`, `(1,3)`.

Tính size, edgeCount của nhóm cuối, số lần hợp thành công và điều kiện nhóm có phải cây không. Vì sao bỏ qua toàn bộ công việc khi hai gốc trùng làm edgeCount sai?

### Bài 6: thống kê toàn cục không đơn điệu

Hai nhóm có tổng 10 và -20. Chúng là toàn bộ các nhóm hiện hành. Sau khi hợp, tổng lớn nhất giữa các nhóm là bao nhiêu? Vì sao giữ `best = max(best, sumMới)` từ best cũ bằng 10 là sai?

### Gợi ý tự đối chiếu

**Bài 1.** Sau SET, giá trị hiện tại là `[2, -5, 1, 4]`. Sau lệnh hợp thứ ba, mọi đỉnh đã cùng nhóm; INFO trả `4 2 1 4`, STATS trả `1 4`. Lệnh cuối hợp hai đỉnh cùng tập, không thêm thành viên nào nên không cộng lại.

**Bài 2.** Size bằng 3, minId bằng 1, maxId bằng 6. Có thể trả minId như đại diện ngữ nghĩa mà vẫn giữ gốc cấu trúc 4 để duy trì chính sách hợp theo kích thước.

**Bài 3.** Min sau lần đầu vẫn là 3; sau lần thứ hai là 8. Một số min cũ không biết còn bao nhiêu bản sao của cực tiểu và giá trị nhỏ nhất tiếp theo là gì. Cần dữ liệu bổ sung khi cho phép thay giá trị tùy ý.

**Bài 4.** Có `3*5 = 15` cặp mới; hiệu tổ hợp là `28 - 3 - 10 = 15`. Hợp lặp không tạo cặp mới, nên tăng 0.

**Bài 5.** Nhóm có 3 đỉnh, 3 cạnh và chỉ 2 lần hợp thành công. Nó không phải cây vì E khác V - 1. Cạnh cuối vẫn là một cạnh thật dù không thay đổi tập đỉnh liên thông.

**Bài 6.** Chỉ còn một nhóm tổng -10 nên cực đại hiện tại là -10. Tổng 10 cũ thuộc một thành phần đã không còn tồn tại riêng; lấy max cộng dồn không loại được ứng viên hết hiệu lực ấy.

Duy trì thông tin tổng hợp bằng DSU dựa trên hai bất biến: metadata hiện hành được đọc tại gốc, và mỗi loại sự kiện được cập nhật đúng theo ý nghĩa của dữ liệu. Khi phân biệt rõ hợp thành phần, sửa giá trị thành viên và thêm quan hệ nội bộ, ta có thể mở rộng DSU mà vẫn giải thích được cả tính đúng lẫn chi phí tài nguyên.