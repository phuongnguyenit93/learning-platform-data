# Mở rộng Mo cho cập nhật hoặc truy vấn trên cây

Thuật toán Mo cơ bản duy trì đáp án của một đoạn đang xét, rồi thêm hoặc bỏ từng phần tử khi chuyển sang truy vấn tiếp theo. Khi đề có cập nhật điểm hoặc truy vấn đường đi trên cây, ý tưởng tái sử dụng trạng thái vẫn hữu ích, nhưng phải thay đổi cách biểu diễn một truy vấn.

Có hai hướng mở rộng:

- Với cập nhật, thêm một tọa độ thời gian T: trạng thái phải đúng cho đoạn [L, R) sau T lần cập nhật.
- Với đường đi trên cây, biến đổi đường đi thành một đoạn trong Euler tour hai lần; một đỉnh được tính khi số lần xuất hiện của nó trong đoạn là lẻ.

Bài học dùng bài đếm số giá trị khác nhau để làm rõ cả hai hướng, cung cấp hai chương trình C++17 riêng, rồi giải thích cách kết hợp cập nhật màu với truy vấn đường đi khi cấu trúc cây giữ nguyên. Các lựa chọn được gắn với ràng buộc thời gian, bộ nhớ và cách tạo ca kiểm thử trong lập trình thi đấu.

## 1. Điều kiện để mở rộng Mo

### 1.1. Phải có quyền xử lý offline

Mo sắp xếp lại các truy vấn để giảm tổng số bước chuyển trạng thái. Đáp án được lưu theo mã truy vấn rồi in lại đúng thứ tự đầu vào.

Với cập nhật, không được tùy ý đảo thứ tự lịch sử của đề. Mỗi truy vấn giữ số cập nhật đã xảy ra trước nó; thuật toán di chuyển trên lịch sử ấy bằng cách áp dụng hoặc hoàn tác cập nhật. Vì vậy, đổi thứ tự tính đáp án vẫn giữ được ý nghĩa thời gian của từng truy vấn.

Mo thông thường không dùng trực tiếp được nếu:

- Hệ thống yêu cầu trả lời trước khi cung cấp thao tác tiếp theo.
- Biên hoặc dữ liệu của thao tác sau chỉ giải mã được từ đáp án trước và không thể đọc trước độc lập.
- Bài có thay đổi mà ta không biết cách hoàn tác rẻ.

Đọc hết đầu vào là điều kiện cần để triển khai các chương trình trong bài. Việc đã đọc hết không tự làm mọi loại cập nhật trở nên phù hợp với Mo.

### 1.2. Phải sửa được thống kê bằng thay đổi nhỏ

Để đếm số giá trị khác nhau, dùng:

~~~text
freq[x]  = số phần tử đang được tính có giá trị x
distinct = số x có freq[x] > 0
~~~

Thêm một giá trị x:

~~~text
nếu freq[x] == 0:
    distinct += 1
freq[x] += 1
~~~

Bỏ một giá trị x:

~~~text
freq[x] -= 1
nếu freq[x] == 0:
    distinct -= 1
~~~

Mỗi thao tác O(1) nếu x đã được nén thành chỉ số trong một mảng tần suất.

Với tổng, thêm và bỏ cũng đơn giản, nhưng Fenwick tree hoặc các công thức khác thường cho lời giải tốt hơn. Mo đặc biệt đáng cân nhắc khi thống kê tần suất dễ sửa từng phần tử nhưng khó gộp từ hai đoạn độc lập.

Phần Mo cơ bản trong [cp-algorithms: Sqrt Decomposition](https://cp-algorithms.com/data_structures/sqrt_decomposition.html#mos-algorithm) mô tả cách sắp xếp truy vấn và duy trì một cửa sổ bằng add/remove. Hai phần tiếp theo mở rộng chính trạng thái cửa sổ này.

### 1.3. Thống nhất quy ước

Trên mảng:

~~~text
chỉ số: 0 đến n-1
đoạn: [l, r)
điều kiện: 0 <= l <= r <= n
~~~

Đoạn rỗng có số giá trị khác nhau bằng 0.

Trên cây:

~~~text
đỉnh: 0 đến n-1
gốc dùng để tiền xử lý: đỉnh 0
truy vấn (u, v): gồm cả hai đầu mút của đường đi
~~~

Các đoạn trong Euler tour cũng dùng [l, r). Đường đi từ u đến chính u gồm một đỉnh, không phải tập rỗng.

## 2. Mo với cập nhật điểm: thêm trục thời gian

Giả sử đầu vào có hai loại thao tác:

~~~text
U p x : gán A[p] = x
Q l r : đếm số giá trị khác nhau trên A[l..r)
~~~

Một truy vấn cần ba thông tin:

~~~text
(l, r, t)
~~~

Trong đó t là số thao tác U xuất hiện trước truy vấn đó. t không phải chỉ số dòng đầu vào và không phải số truy vấn đã đọc.

Đặt:

~~~text
A^(0) = mảng ban đầu
A^(t) = mảng sau t cập nhật đầu tiên
~~~

Một truy vấn (l, r, t) hỏi thống kê trên A^(t)[l..r).

### 2.1. Ví dụ gắn thời gian

~~~text
A ban đầu = [1, 2, 1, 3]

Q 0 4
U 1 1
Q 0 3
U 2 4
Q 1 4
~~~

Các truy vấn:

| Mã | Đoạn | t | Mảng tại thời điểm đó | Đáp án |
|---:|---|---:|---|---:|
| 0 | [0, 4) | 0 | [1, 2, 1, 3] | 3 |
| 1 | [0, 3) | 1 | [1, 1, 1, 3] | 1 |
| 2 | [1, 4) | 2 | [1, 1, 4, 3] | 3 |

Sau khi sắp xếp, thuật toán có thể xử lý truy vấn thời điểm 2 trước thời điểm 1. Điều đó hợp lệ nếu có khả năng quay lui đúng từ mảng A^(2) về A^(1).

### 2.2. Bất biến của trạng thái

Trong lúc chạy, duy trì:

~~~text
L, R : cửa sổ hiện tại [L, R)
T    : số cập nhật đang được áp dụng
cur  : toàn bộ mảng ở thời điểm T
freq : thống kê đúng của cur[L..R)
~~~

Điều quan trọng là cur phải đúng trên toàn mảng, kể cả các vị trí ngoài cửa sổ. Một vị trí ngoài cửa sổ hôm nay có thể được thêm vào cửa sổ ở bước sau.

Khởi tạo:

~~~text
L = 0
R = 0
T = 0
cur = mảng ban đầu
mọi freq bằng 0
distinct = 0
~~~

Muốn đến truy vấn (l, r, t), cần đưa T về t và hai biên về l, r. Có thể chọn thứ tự khác nhau nếu mọi thao tác chuyển vẫn bảo toàn bất biến. Chương trình trong bài điều chỉnh thời gian trước, rồi điều chỉnh hai biên.

## 3. Lưu cập nhật để áp dụng và hoàn tác

Mỗi cập nhật được lưu:

~~~text
(position, before, after)
~~~

Nếu có hai lần gán liên tiếp cùng một vị trí:

~~~text
ban đầu A[2] = 5
U 2 7
U 2 9
~~~

thì lịch sử phải là:

~~~text
(2, 5, 7)
(2, 7, 9)
~~~

Không lưu lần thứ hai thành (2, 5, 9). before là giá trị ngay trước cập nhật đó theo lịch sử đầu vào, không phải giá trị ban đầu của vị trí.

### 3.1. Mảng mô phỏng khi đọc và mảng chạy Mo

Dùng một bản sao history của mảng để dựng lịch sử:

~~~text
history = initial

khi gặp U p x:
    lưu (p, history[p], x)
    history[p] = x
~~~

Sau khi dựng xong, history có thể đang là mảng cuối cùng. Trước khi chạy Mo, phải dùng:

~~~text
cur = initial
T = 0
~~~

Không bắt đầu bằng mảng cuối nhưng lại đặt T = 0. Hai dữ kiện ấy mô tả hai phiên bản khác nhau.

### 3.2. Thay giá trị tại một vị trí

Giả sử muốn đổi cur[p] từ oldValue sang newValue:

~~~text
nếu L <= p < R:
    bỏ oldValue khỏi thống kê

cur[p] = newValue

nếu L <= p < R:
    thêm newValue vào thống kê
~~~

Nếu p ở ngoài cửa sổ, vẫn phải sửa cur[p], chỉ không sửa freq.

Vì sao cần bỏ rồi thêm? freq mô tả giá trị, không mô tả vị trí. Khi một phần tử đổi từ 2 sang 7 trong cửa sổ, số lần xuất hiện của 2 giảm và của 7 tăng. Chỉ sửa cur[p] khiến thống kê giữ lại dữ liệu cũ.

Nếu oldValue = newValue, cách làm trên vẫn đúng. Có thể tối ưu bỏ qua một cập nhật không đổi giá trị, nhưng phải giữ nhất quán cách đánh số thời gian của các truy vấn.

### 3.3. Di chuyển T

Đánh số cập nhật từ 0. Khi đang ở thời điểm T:

~~~text
đã áp dụng các cập nhật 0, 1, ..., T-1
chưa áp dụng cập nhật T
~~~

Đi tới tương lai một bước:

~~~text
áp dụng updates[T].after
T += 1
~~~

Quay về quá khứ một bước:

~~~text
T -= 1
khôi phục updates[T].before
~~~

Thứ tự giảm T trước khi truy cập cập nhật hoàn tác rất dễ bị viết lệch một đơn vị.

Không hoàn tác bằng cách “gán về giá trị ban đầu”. Cần trả về đúng before của lần cập nhật đang được gỡ bỏ.

## 4. Sắp xếp ba tọa độ

Với Mo có cập nhật, một cách sắp xếp thông dụng dùng:

~~~text
block(l), block(r), t
~~~

Trong đó:

~~~text
block(x) = x / B
~~~

Cả hai đầu mút được chia khối. Trong một nhóm có cùng khối l và cùng khối r, t đi đơn điệu để tránh nhảy qua lại toàn bộ lịch sử quá nhiều lần.

Có thể đảo chiều thứ tự các khối r theo tính chẵn lẻ của khối l, rồi đảo chiều t theo tính chẵn lẻ của hai khối. Đây là cách giảm một số lượt quay đầu; nó không làm thay đổi điều kiện đúng của thuật toán.

Không chỉ lấy cách sắp xếp Mo hai chiều theo (block(l), r) rồi thêm t làm khóa cuối mà bỏ qua phân khối r. Khi r hầu như luôn khác nhau, thời gian có thể tiếp tục nhảy xa giữa các truy vấn.

### 4.1. Vì sao thường dùng B xấp xỉ n^(2/3)?

Gọi:

~~~text
n = độ dài mảng
Q = số truy vấn
U = số cập nhật
B = độ dài khối
~~~

Một cận đủ dùng cho cách sắp xếp theo hai khối và thời gian có các thành phần:

~~~text
O(Q*B + n²/B + U*(n/B + 1)²)
~~~

Trực giác:

- Trong một nhóm hai khối, các biên chỉ dao động trong phạm vi cỡ B cho mỗi truy vấn.
- Khi đổi khối r qua các nhóm, có thêm chi phí quét biên.
- Có O((n/B+1)²) nhóm hai khối; trong mỗi nhóm, thời gian có thể đi qua tối đa O(U) cập nhật.

Cần cộng thêm chi phí đọc dữ liệu, nén tọa độ và sắp xếp Q truy vấn. Cận trên cũng giả định mỗi add, remove và thay giá trị tại một vị trí đều tốn O(1).

Khi Q và U đều cùng bậc với n, chọn B xấp xỉ n^(2/3) cân bằng các thành phần lớn, cho số bước chuyển trạng thái O(n^(5/3)). Đây không phải cận O((n+Q)*sqrt(n)) của Mo tĩnh hai chiều.

Nếu Q, U và n rất lệch nhau, cùng một B không luôn tối ưu. Đặc biệt, khi không có cập nhật, nên quay về cách sắp xếp Mo hai chiều thay vì giữ một trục thời gian vô dụng.

[OI Wiki: Mo có cập nhật](https://oi-wiki.org/misc/modifiable-mo-algo/) mô tả việc chia khối cả hai đầu mút rồi dùng thời gian làm tọa độ thứ ba. Cỡ khối n^(2/3) và cách viết O(n^(5/3)) thường được dùng trong trường hợp số truy vấn, số cập nhật và độ dài mảng có quy mô tương đương.

## 5. Chương trình C++17: đếm khác nhau với cập nhật điểm

Chương trình này độc lập với chương trình trên cây ở phần sau.

Đầu vào:

~~~text
n m
A[0] A[1] ... A[n-1]
m dòng U p x hoặc Q l r
~~~

Giả thiết minh họa:

- 1 ≤ n ≤ 50 000; 0 ≤ m ≤ 50 000.
- Chỉ số cập nhật thỏa 0 ≤ p < n.
- Truy vấn thỏa 0 ≤ l ≤ r ≤ n.
- Giá trị ban đầu và giá trị được gán có trị tuyệt đối không quá 10^12.
- Toàn bộ thao tác được biết trước.

Cỡ dữ liệu này vẫn cần xét giới hạn thời gian cụ thể của hệ thống chấm. Mo ba chiều có số bước lớn hơn Mo cơ bản và không có bảo đảm thời gian thực tế chỉ từ việc các biến đều không quá 50 000.

Nén tọa độ phải chứa cả giá trị ban đầu và mọi giá trị mới trong lệnh U. Với bài distinct, chỉ cần bảo toàn quan hệ bằng nhau, không cần dùng độ lớn gốc trong thống kê.

~~~cpp
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace std;
using i64 = long long;

struct RawOperation {
    char type;
    int first;
    i64 second;
};

struct Update {
    int position;
    int before;
    int after;
};

struct Query {
    int l, r, t, id;
    int leftBlock, rightBlock;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }
    assert(n >= 1);

    vector<i64> rawInitial(n);
    vector<i64> allValues;
    allValues.reserve(n + m);

    for (i64& value : rawInitial) {
        cin >> value;
        allValues.push_back(value);
    }

    vector<RawOperation> operations;
    operations.reserve(m);

    for (int i = 0; i < m; ++i) {
        char type;
        int first;
        i64 second;
        cin >> type >> first >> second;
        operations.push_back({type, first, second});

        if (type == 'U') {
            allValues.push_back(second);
        }
    }

    sort(allValues.begin(), allValues.end());
    allValues.erase(unique(allValues.begin(), allValues.end()),
                    allValues.end());

    auto compressedId = [&](i64 value) {
        return static_cast<int>(
            lower_bound(allValues.begin(), allValues.end(), value)
            - allValues.begin()
        );
    };

    vector<int> initial(n);
    for (int i = 0; i < n; ++i) {
        initial[i] = compressedId(rawInitial[i]);
    }

    vector<int> history = initial;
    vector<Update> updates;
    vector<Query> queries;

    for (const RawOperation& operation : operations) {
        if (operation.type == 'U') {
            int p = operation.first;
            int nextValue = compressedId(operation.second);
            assert(0 <= p && p < n);

            updates.push_back({p, history[p], nextValue});
            history[p] = nextValue;
        } else {
            assert(operation.type == 'Q');
            int l = operation.first;
            int r = static_cast<int>(operation.second);
            assert(0 <= l && l <= r && r <= n);

            int id = static_cast<int>(queries.size());
            int t = static_cast<int>(updates.size());
            queries.push_back({l, r, t, id, 0, 0});
        }
    }

    int blockSize = max(1, static_cast<int>(pow(n, 2.0 / 3.0)));
    for (Query& query : queries) {
        query.leftBlock = query.l / blockSize;
        query.rightBlock = query.r / blockSize;
    }

    sort(queries.begin(), queries.end(),
         [](const Query& a, const Query& b) {
        if (a.leftBlock != b.leftBlock) {
            return a.leftBlock < b.leftBlock;
        }
        if (a.rightBlock != b.rightBlock) {
            if (a.leftBlock & 1) {
                return a.rightBlock > b.rightBlock;
            }
            return a.rightBlock < b.rightBlock;
        }
        if (a.t != b.t) {
            if ((a.leftBlock + a.rightBlock) & 1) {
                return a.t > b.t;
            }
            return a.t < b.t;
        }
        return a.id < b.id;
    });

    vector<int> current = initial;
    vector<int> frequency(allValues.size(), 0);
    vector<int> answers(queries.size());

    int left = 0;
    int right = 0;
    int time = 0;
    int distinct = 0;

    auto addValue = [&](int value) {
        if (frequency[value] == 0) {
            ++distinct;
        }
        ++frequency[value];
    };

    auto removeValue = [&](int value) {
        assert(frequency[value] > 0);
        --frequency[value];
        if (frequency[value] == 0) {
            --distinct;
        }
    };

    auto changeTime = [&](int updateIndex, bool forward) {
        const Update& update = updates[updateIndex];
        int p = update.position;
        int expected = forward ? update.before : update.after;
        int target = forward ? update.after : update.before;
        assert(current[p] == expected);

        bool inside = left <= p && p < right;
        if (inside) {
            removeValue(current[p]);
        }

        current[p] = target;

        if (inside) {
            addValue(current[p]);
        }
    };

    for (const Query& query : queries) {
        while (time < query.t) {
            changeTime(time, true);
            ++time;
        }
        while (time > query.t) {
            --time;
            changeTime(time, false);
        }

        while (left > query.l) {
            --left;
            addValue(current[left]);
        }
        while (right < query.r) {
            addValue(current[right]);
            ++right;
        }
        while (left < query.l) {
            removeValue(current[left]);
            ++left;
        }
        while (right > query.r) {
            --right;
            removeValue(current[right]);
        }

        answers[query.id] = distinct;
    }

    for (int answer : answers) {
        cout << answer << '\n';
    }

    return 0;
}
~~~

Ví dụ:

~~~text
4 7
1 2 1 3
Q 0 4
U 1 1
Q 0 3
U 2 4
Q 1 4
U 1 2
Q 0 2
~~~

Đầu ra tương ứng:

~~~text
3
1
3
2
~~~

Biến time mô tả trạng thái toàn bộ current. Các vòng dịch biên đọc current tại đúng thời điểm ấy. Mảng answers có một phần tử cho mỗi truy vấn Q, không phải cho mỗi dòng thao tác.

### 5.1. Tính đúng của bước thời gian

Giả sử bất biến đúng trước một bước:

- current là mảng sau T cập nhật.
- frequency biểu diễn chính xác cửa sổ [left, right).

Nếu cập nhật nằm trong cửa sổ, bỏ giá trị cũ rồi thêm giá trị mới sửa đúng một đóng góp. Nếu ở ngoài cửa sổ, chỉ current đổi và thống kê không cần đổi. Hai trường hợp đều đưa trạng thái đến đúng mảng sau bước thời gian.

Hoàn tác dùng đúng before nên lập luận tương tự. Các cập nhật luôn được áp dụng theo thứ tự tăng và hoàn tác theo thứ tự giảm, vì vậy giá trị expected trong code phải khớp current[p].

Bước dịch biên thêm hoặc bỏ đúng một phần tử của current. Do đó, sau khi cả ba tọa độ khớp truy vấn, distinct là đáp án ở đúng phiên bản mảng cần hỏi.

### 5.2. Chi phí và kiểu số

Gọi σ là số giá trị sau nén, σ ≤ n+U:

- Nén và tra các giá trị bằng tìm kiếm nhị phân có tổng chi phí O((n+U) log(n+U)).
- Sắp xếp truy vấn O(Q log Q).
- Mỗi bước dịch biên và dịch thời gian O(1).
- Bộ nhớ cho dữ liệu, thao tác, truy vấn và tần suất là O(n+U+Q+σ).

Dù giá trị gốc dùng long long, chỉ số nén và tần suất có thể dùng int theo ràng buộc trên. distinct không vượt độ dài cửa sổ, nên cũng không vượt n.

Nếu đổi thống kê sang số cặp phần tử bằng nhau, có thể phải dùng 64 bit vì đáp án tới n*(n−1)/2. Khi đó, thêm một giá trị có tần suất c tạo thêm c cặp; bỏ một giá trị phải giảm tần suất trước rồi trừ số cặp tương ứng. Phần di chuyển Mo có thể giữ nguyên, nhưng kiểu số và công thức thống kê phải đổi nhất quán.


## 6. Truy vấn cây con và đường đi là hai bài khác nhau

Nếu chỉ hỏi cây con của u, một thứ tự DFS ghi mỗi đỉnh đúng một lần có thể biến cây con thành một đoạn liên tiếp. Khi đó, Mo trên mảng hoặc một kỹ thuật khác có thể xử lý đoạn ấy.

Đường đi từ u đến v thường không là một đoạn liên tiếp trong thứ tự DFS một lần. Ví dụ, DFS có thể đi qua cả một nhánh con không thuộc đường đi trước khi đến đầu mút v.

Vì vậy, không lấy min(tin[u], tin[v]) và max(tin[u], tin[v]) trong một mảng ghi mỗi đỉnh một lần rồi coi đó là đường đi.

Với Mo đường đi, ta dùng một Euler tour khác:

- Ghi u khi đi vào u.
- Duyệt lần lượt các cây con.
- Ghi u một lần nữa khi rời u.

Mỗi đỉnh xuất hiện đúng hai lần, nên độ dài mảng Euler là 2n.

Đây không phải dãy Euler dài 2n−1 thường gặp trong một cách giảm LCA về RMQ, nơi đỉnh cha được ghi lại sau khi quay về từ từng con. Các công thức trong bài gắn với dãy vào–ra dài 2n được định nghĩa ở đây.

## 7. Euler tour hai lần và trạng thái active

### 7.1. Một cây minh họa

Xét cây có các cạnh:

~~~text
0-1
0-2
1-3
1-4
~~~

Gốc là 0, DFS duyệt con theo thứ tự 1 trước 2, rồi 3 trước 4:

~~~text
        0
       / \
      1   2
     / \
    3   4
~~~

Euler tour:

~~~text
vị trí: 0  1  2  3  4  5  6  7  8  9
đỉnh:   0  1  3  3  4  4  1  2  2  0
~~~

Định nghĩa:

~~~text
tin[u]  = vị trí ghi u lúc đi vào
tout[u] = vị trí ghi u lúc đi ra
~~~

| Đỉnh u | tin[u] | tout[u] |
|---:|---:|---:|
| 0 | 0 | 9 |
| 1 | 1 | 6 |
| 2 | 7 | 8 |
| 3 | 2 | 3 |
| 4 | 4 | 5 |

Trong định nghĩa này, tout[u] là vị trí chứa bản ghi đi ra của u. Nó không phải biên phải không thuộc đoạn của một mảng DFS chỉ ghi mỗi đỉnh một lần.

### 7.2. Một đỉnh xuất hiện lẻ lần thì được tính

Duy trì:

~~~text
active[u] = số lần xuất hiện của u trong cửa sổ Euler, lấy modulo 2
~~~

Nếu cửa sổ chứa:

- 0 bản của u: không tính u.
- 1 bản của u: tính u một lần.
- 2 bản của u: không tính u.

Khi thêm hoặc bỏ một vị trí Euler, tính chẵn lẻ của đúng một đỉnh thay đổi. Cả hai loại dịch biên đều dùng cùng một thao tác toggle:

~~~text
toggleVertex(u):
    nếu active[u]:
        bỏ màu của u khỏi thống kê
    ngược lại:
        thêm màu của u vào thống kê

    active[u] = not active[u]
~~~

Thêm một bản ghi và bỏ một bản ghi đều đảo chẵn lẻ, nên cùng dùng toggle. Không dùng cách “thêm bản ghi thì luôn tăng tần suất màu, bỏ bản ghi thì luôn giảm” như Mo mảng thông thường.

Có hai loại tần suất cần phân biệt:

~~~text
số bản ghi Euler của một đỉnh trong đoạn: dùng để xác định active
freq[color]: số đỉnh active mang màu đó
~~~

Chỉ cần lưu active bằng boolean vì một đỉnh có tối đa hai bản ghi. freq[color] vẫn cần là số đếm: hai đỉnh khác nhau có cùng màu đều có thể active cùng lúc.

### 7.3. Vì sao chẵn lẻ liên quan đến đường đi?

Xét một tiền tố của Euler tour. Sau khi ghi bản vào của v và trước khi ghi bản ra của v, các đỉnh xuất hiện lẻ lần chính là các đỉnh đang nằm trên ngăn xếp DFS: đường từ gốc đến v.

Một cây con đã được duyệt xong đóng góp hai lần cho mỗi đỉnh của nó, nên các đóng góp ấy triệt tiêu về mặt chẵn lẻ.

Chẵn lẻ của một đoạn Euler là hiệu đối xứng của hai tập chẵn lẻ ở hai tiền tố đầu–cuối. Hai đường từ gốc đến các đỉnh có phần chung tới LCA; phần chung bị loại khi lấy hiệu đối xứng. Từ đó, ta có hai công thức chuyển đường đi ở phần tiếp theo.

Đây là lập luận trên danh tính đỉnh. Không lấy XOR các mã màu để thay thế tập đỉnh active: hai đỉnh có cùng màu vẫn là hai đỉnh khác nhau, và bài distinct cần đếm màu qua tần suất của chúng.

## 8. Chuyển đường đi thành đoạn Euler và một LCA bổ sung

Trước tiên, đổi chỗ u và v nếu cần để:

~~~text
tin[u] <= tin[v]
~~~

Phải so sánh tin, không chỉ so sánh độ sâu. Hai đỉnh ở hai nhánh khác nhau có thể có độ sâu bằng nhau nhưng thứ tự DFS khác nhau.

Đặt:

~~~text
w = LCA(u, v)
~~~

LCA là tổ tiên chung sâu nhất theo gốc đã chọn.

### 8.1. Trường hợp u là tổ tiên của v

Nếu w = u, dùng:

~~~text
l = tin[u]
r = tin[v] + 1
extra = không có
~~~

Các đỉnh xuất hiện lẻ lần trong Euler[l..r) chính xác là các đỉnh trên đường u đến v, bao gồm cả u và v.

Ví dụ đường 1 đến 4:

~~~text
đoạn [tin[1], tin[4]+1) = [1, 5)
Euler[1..5) = [1, 3, 3, 4]
~~~

Đỉnh 3 xuất hiện hai lần nên bị loại; còn {1, 4}, đúng đường đi.

Nếu u = v:

~~~text
[tin[u], tin[u]+1)
~~~

chứa đúng một bản ghi của u, nên đáp án tính một đỉnh.

### 8.2. Trường hợp hai đầu mút ở hai nhánh của LCA

Nếu w ≠ u, dùng:

~~~text
l = tout[u]
r = tin[v] + 1
extra = w
~~~

Các đỉnh active của đoạn Euler là đường u đến v bỏ LCA w. Cần thêm w tạm thời khi lấy đáp án.

Ví dụ đường 3 đến 4:

~~~text
w = 1

[tout[3], tin[4]+1) = [3, 5)
Euler[3..5) = [3, 4]
~~~

Tập active là {3, 4}. Thêm đỉnh 1 tạo đúng đường {3, 1, 4}.

Ví dụ đường 3 đến 2:

~~~text
w = 0

[tout[3], tin[2]+1) = [3, 8)
Euler[3..8) = [3, 4, 4, 1, 2]
~~~

Đỉnh 4 xuất hiện hai lần và bị loại. Tập active là {3, 1, 2}; thêm 0 tạo đúng các đỉnh trên đường 3–1–0–2.

Vì tin[u] ≤ tin[v] và u không là tổ tiên của v trong trường hợp này, DFS đã rời u trước khi vào v. Do đó, tout[u] < tin[v], và đoạn được tạo theo đúng thứ tự.

### 8.3. Thêm LCA chỉ trong lúc đọc đáp án

Khi cửa sổ đã khớp đoạn của truy vấn:

~~~text
nếu có extra:
    toggleVertex(extra)

lưu đáp án

nếu có extra:
    toggleVertex(extra)
~~~

Ở trường hợp có extra, LCA chưa active trong cửa sổ cơ sở. Lần toggle đầu thêm LCA, lần sau gỡ nó ra.

Không quên lần gỡ. Nếu để LCA tạm thời ở lại, bất biến active theo cửa sổ Euler bị phá, làm các truy vấn sau sai dù biên cửa sổ đã di chuyển đúng.

Cũng không được luôn cộng 1 vào distinct khi có LCA. Nếu màu LCA đã xuất hiện ở một đỉnh khác trên đường, thêm LCA không tạo màu mới. Phải dùng cùng cơ chế tần suất như mọi đỉnh khác.

Cách dùng Euler tour hai lần và kiểm tra số lần xuất hiện của đỉnh là nền tảng của [OI Wiki: Mo trên cây](https://oi-wiki.org/misc/mo-algo-on-tree/). Những công thức biên ở đây sử dụng rõ ràng quy ước đoạn nửa mở; nếu tham khảo code dùng đoạn đóng, cần chuyển cả biên phải cho nhất quán.

## 9. Chương trình C++17: đếm màu khác nhau trên đường đi

Chương trình này xử lý cây cố định và màu cố định, chưa có thao tác cập nhật.

Đầu vào:

~~~text
n q
color[0] color[1] ... color[n-1]
n-1 dòng cạnh u v
q dòng truy vấn u v
~~~

Giả thiết:

- Đồ thị là một cây vô hướng liên thông, không có chu trình.
- 1 ≤ n ≤ 100 000; 0 ≤ q ≤ 100 000.
- Mọi đỉnh dùng chỉ số từ 0 đến n−1.
- Màu có trị tuyệt đối không quá 10^12.
- Một truy vấn tính cả u và v.

Code dùng DFS lặp để tránh phụ thuộc độ sâu ngăn xếp gọi hàm trên một cây dạng dây. LCA được tiền xử lý bằng binary lifting.

~~~cpp
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace std;
using i64 = long long;

struct PathQuery {
    int l, r;
    int extra;
    int id;
    int leftBlock;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
        return 0;
    }
    assert(n >= 1);

    vector<i64> rawColor(n);
    for (i64& value : rawColor) {
        cin >> value;
    }

    vector<i64> palette = rawColor;
    sort(palette.begin(), palette.end());
    palette.erase(unique(palette.begin(), palette.end()), palette.end());

    vector<int> color(n);
    for (int u = 0; u < n; ++u) {
        color[u] = static_cast<int>(
            lower_bound(palette.begin(), palette.end(), rawColor[u])
            - palette.begin()
        );
    }

    vector<vector<int>> graph(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<int> parent(n, -1), depth(n, 0);
    vector<int> tin(n), tout(n);
    vector<int> nextEdge(n, 0);
    vector<int> euler(2 * n);
    vector<int> dfsStack;
    dfsStack.reserve(n);

    int timer = 0;
    parent[0] = 0;
    tin[0] = timer;
    euler[timer++] = 0;
    dfsStack.push_back(0);

    while (!dfsStack.empty()) {
        int u = dfsStack.back();

        if (nextEdge[u] == static_cast<int>(graph[u].size())) {
            tout[u] = timer;
            euler[timer++] = u;
            dfsStack.pop_back();
            continue;
        }

        int v = graph[u][nextEdge[u]++];
        if (v == parent[u]) {
            continue;
        }

        parent[v] = u;
        depth[v] = depth[u] + 1;
        tin[v] = timer;
        euler[timer++] = v;
        dfsStack.push_back(v);
    }

    assert(timer == 2 * n);

    int levels = 1;
    while ((1LL << levels) <= n) {
        ++levels;
    }

    vector<vector<int>> up(levels, vector<int>(n));
    up[0] = parent;

    for (int k = 1; k < levels; ++k) {
        for (int u = 0; u < n; ++u) {
            up[k][u] = up[k - 1][up[k - 1][u]];
        }
    }

    auto lca = [&](int u, int v) {
        if (depth[u] < depth[v]) {
            swap(u, v);
        }

        int difference = depth[u] - depth[v];
        for (int k = 0; k < levels; ++k) {
            if (difference & (1 << k)) {
                u = up[k][u];
            }
        }

        if (u == v) {
            return u;
        }

        for (int k = levels - 1; k >= 0; --k) {
            if (up[k][u] != up[k][v]) {
                u = up[k][u];
                v = up[k][v];
            }
        }

        return up[0][u];
    };

    int tourLength = 2 * n;
    int blockSize = max(1, static_cast<int>(sqrt(tourLength)));

    vector<PathQuery> queries;
    queries.reserve(q);

    for (int id = 0; id < q; ++id) {
        int u, v;
        cin >> u >> v;
        assert(0 <= u && u < n && 0 <= v && v < n);

        if (tin[u] > tin[v]) {
            swap(u, v);
        }

        int w = lca(u, v);
        int l, r, extra;

        if (w == u) {
            l = tin[u];
            r = tin[v] + 1;
            extra = -1;
        } else {
            l = tout[u];
            r = tin[v] + 1;
            extra = w;
        }

        queries.push_back({l, r, extra, id, l / blockSize});
    }

    sort(queries.begin(), queries.end(),
         [](const PathQuery& a, const PathQuery& b) {
        if (a.leftBlock != b.leftBlock) {
            return a.leftBlock < b.leftBlock;
        }
        if (a.r != b.r) {
            if (a.leftBlock & 1) {
                return a.r > b.r;
            }
            return a.r < b.r;
        }
        return a.id < b.id;
    });

    vector<int> frequency(palette.size(), 0);
    vector<unsigned char> active(n, 0);
    vector<int> answers(q);

    int distinct = 0;
    int left = 0;
    int right = 0;

    auto toggleVertex = [&](int u) {
        int value = color[u];

        if (active[u]) {
            assert(frequency[value] > 0);
            --frequency[value];
            if (frequency[value] == 0) {
                --distinct;
            }
        } else {
            if (frequency[value] == 0) {
                ++distinct;
            }
            ++frequency[value];
        }

        active[u] ^= 1;
    };

    auto togglePosition = [&](int index) {
        toggleVertex(euler[index]);
    };

    for (const PathQuery& query : queries) {
        while (left > query.l) {
            --left;
            togglePosition(left);
        }
        while (right < query.r) {
            togglePosition(right);
            ++right;
        }
        while (left < query.l) {
            togglePosition(left);
            ++left;
        }
        while (right > query.r) {
            --right;
            togglePosition(right);
        }

        if (query.extra != -1) {
            assert(!active[query.extra]);
            toggleVertex(query.extra);
        }

        answers[query.id] = distinct;

        if (query.extra != -1) {
            toggleVertex(query.extra);
        }
    }

    for (int answer : answers) {
        cout << answer << '\n';
    }

    return 0;
}
~~~

Ví dụ đầu vào:

~~~text
5 5
10 20 10 30 20
0 1
0 2
1 3
1 4
3 4
3 2
1 4
2 2
0 3
~~~

Đầu ra tương ứng:

~~~text
2
3
1
1
3
~~~

Chẳng hạn, đường 3–1–4 có các màu [30, 20, 20], nên chỉ có 2 màu khác nhau. Đường 3–1–0–2 có màu [30, 20, 10, 10], nên có 3 màu khác nhau.

Các truy vấn trong ví dụ thuộc nhiều trường hợp: hai nhánh, một đầu mút là tổ tiên, hai đầu mút trùng nhau và đường đi qua gốc.

## 10. Vì sao chương trình trên cây đúng?

Có ba lớp bất biến cần kiểm tra riêng.

### 10.1. Tầng Euler

Mỗi đỉnh được ghi một lần lúc vào và một lần lúc ra. Vì đầu vào là cây, bỏ cạnh về cha là đủ để DFS lặp thăm mỗi đỉnh đúng một lần.

tin và tout vì thế trỏ đúng hai bản ghi của từng đỉnh. Bảng up lưu tổ tiên cách 2^k cạnh; nâng đỉnh sâu hơn rồi nâng đồng thời hai đỉnh cho đúng LCA.

### 10.2. Tầng cửa sổ

Ban đầu cửa sổ rỗng và mọi active bằng false. Mỗi lần một vị trí Euler đi vào hoặc ra khỏi cửa sổ, toggle đảo trạng thái đúng đỉnh ở vị trí ấy.

Bằng quy nạp theo số bước dịch biên:

~~~text
active[u] đúng khi và chỉ khi
số bản ghi của u trong Euler[left..right) là lẻ
~~~

Khi đổi trạng thái một đỉnh, code sửa tần suất màu của đúng một đỉnh. Vì vậy, frequency[value] luôn bằng số đỉnh active có màu value, và distinct đếm đúng số màu có tần suất dương.

### 10.3. Tầng đường đi

Công thức chuyển truy vấn ở mục 8 cho tập active bằng đường đi cần hỏi hoặc đường đi bỏ LCA.

Trong trường hợp thứ hai, tạm toggle LCA làm tập được tính bằng đúng đường đi. Đáp án được lưu rồi LCA được gỡ, trả trạng thái về đúng cửa sổ Euler trước khi chuyển truy vấn tiếp theo.

Tính đúng không phụ thuộc việc các truy vấn được xử lý theo thứ tự nào. Thứ tự Mo chỉ làm thay đổi tổng số bước dịch biên.

## 11. Độ phức tạp của Mo trên cây

Đặt M = 2n là độ dài Euler tour. Nếu chia khối dài B, Mo hai chiều có số lần toggle bị chặn bởi:

~~~text
O(Q*B + M²/B + M)
~~~

Với B xấp xỉ sqrt(M):

~~~text
O((M + Q)*sqrt(M))
~~~

Do M = 2n, có thể viết cùng bậc là O((n+Q)*sqrt(n)). Trong code, mỗi toggle và thao tác lấy đáp án đều O(1).

Cần cộng thêm:

| Công việc | Chi phí |
|---|---|
| Dựng Euler tour | O(n) |
| Nén màu | O(n log n) |
| Dựng binary lifting | O(n log n) |
| Tính LCA cho Q truy vấn | O(Q log n) |
| Sắp xếp truy vấn | O(Q log Q) |
| Tạm thêm và gỡ LCA | O(Q) |

Bộ nhớ gồm danh sách cạnh, Euler tour, các mảng đỉnh, tần suất màu, truy vấn và đáp án. Bảng binary lifting chiếm O(n log n), nên tổng bộ nhớ là O(n log n + Q).

Không chỉ tính số đỉnh trên đường đi của từng truy vấn. Mo không duyệt riêng từng đường; nó di chuyển trên Euler tour và tái sử dụng tần suất. Ngược lại, số bước toggle vẫn có thể rất lớn, nên một giới hạn thời gian chặt cần được xem xét trước khi chọn Mo.

Nếu add/remove cần O(log σ), chẳng hạn dùng thêm cấu trúc cân bằng để trả lời một thống kê phức tạp, phải nhân chi phí toggle với yếu tố đó. Kết quả đếm distinct dùng mảng sau nén nên tránh được chi phí này.

## 12. Thống kê nào phù hợp với cách toggle trên cây?

Cách biến đổi hiện tại duy trì tập đỉnh trên đường đi và các giá trị gắn với tập ấy. Nó phù hợp với những thống kê không phụ thuộc thứ tự đi qua các đỉnh, chẳng hạn:

- Số màu khác nhau.
- Số đỉnh có màu thuộc một nhóm.
- Số cặp đỉnh cùng màu.
- Tổng một trọng số gắn với mỗi đỉnh.
- Một số thống kê từ bảng tần suất nếu có cách thêm và bỏ rẻ.

Không thể lấy cùng một mảng active rồi mặc định giải được mọi truy vấn có thứ tự trên đường đi. Ghép chuỗi từ u đến v, đếm nghịch thế theo thứ tự đường đi hoặc truy vấn liên quan hướng có thể cần thông tin khác. Euler parity giữ tập đỉnh, không giữ thứ tự của chúng dọc đường u→v.

Ngay cả khi thống kê phù hợp, vẫn cần so sánh lựa chọn. Tổng hoặc min đường đi trên cây cố định có thể có cách giải bằng tiền xử lý tổ tiên, heavy-light decomposition hoặc cấu trúc khác hiệu quả hơn. Mo không luôn là phương án đầu tiên cho mọi bài có đường đi.

Nếu dữ liệu nằm trên cạnh, có thể gắn mỗi cạnh với đỉnh con theo gốc đã chọn. Nhưng đường cạnh u–v không chứa đóng góp của cạnh từ LCA lên cha của nó. Vì vậy, quy tắc thêm hoặc loại LCA phải được thiết kế lại cho biểu diễn cạnh; chương trình trên đây chỉ xử lý dữ liệu trên đỉnh.


## 13. Kết hợp cả cập nhật màu và truy vấn đường đi

Nếu cấu trúc cây giữ nguyên nhưng màu của đỉnh thay đổi, có thể kết hợp hai hướng mở rộng.

Một truy vấn đường đi trở thành:

~~~text
(l, r, t, extra, id)
~~~

Trong đó:

- l, r và extra được tính từ Euler tour cùng LCA.
- t là số cập nhật màu trước truy vấn.
- id giữ thứ tự trả đáp án.

Euler tour, parent, depth và bảng LCA không thay đổi khi chỉ đổi màu. Vì vậy, có thể tiền xử lý phần hình học của cây một lần.

### 13.1. Bất biến khi có cả cây và thời gian

Duy trì đồng thời:

~~~text
currentColor[u] = màu của u sau T cập nhật đầu tiên

active[u] = chẵn lẻ số bản ghi u
            trong cửa sổ Euler [L, R)

freq[c] = số đỉnh active có currentColor bằng c
~~~

Màu hiện tại thuộc về đỉnh u, không thuộc riêng từng bản sao trong Euler tour. Hai vị trí Euler chứa cùng u phải luôn đọc cùng currentColor[u].

### 13.2. Thay màu một đỉnh

Cập nhật được lưu:

~~~text
(vertex, beforeColor, afterColor)
~~~

Mã giả cho thay đổi màu:

~~~text
changeColor(u, target):
    nếu active[u]:
        bỏ currentColor[u] khỏi thống kê

    currentColor[u] = target

    nếu active[u]:
        thêm currentColor[u] vào thống kê
~~~

Không dùng điều kiện “tin[u] nằm trong [L, R)” để thay cho active[u]. Một đỉnh có thể có:

- Bản ra nằm trong cửa sổ nhưng bản vào ở ngoài: vẫn active.
- Cả bản vào và bản ra ở trong cửa sổ: không active.
- Cả hai bản ở ngoài: không active.

Điều quyết định đóng góp của đỉnh là active[u], tức chẵn lẻ, không phải sự có mặt của một vị trí cụ thể.

Không cần đi sửa hai ô Euler khi màu đổi. Euler chỉ lưu mã đỉnh; togglePosition đọc mã đỉnh rồi tra màu hiện tại của đỉnh ấy. Nếu chép màu vào một mảng Euler cố định rồi quên đồng bộ, truy vấn ở thời điểm mới sẽ đọc màu cũ.

### 13.3. Trình tự xử lý một truy vấn

Một luồng an toàn:

~~~text
1. Bảo đảm không còn extra tạm của truy vấn trước.
2. Đưa T về t bằng áp dụng hoặc hoàn tác cập nhật màu.
3. Đưa L, R về đoạn Euler của truy vấn.
4. Nếu có extra, thêm LCA tạm thời.
5. Lưu đáp án.
6. Nếu có extra, gỡ LCA tạm thời.
~~~

Bước 6 cần hoàn tất trước mọi chuyển thời gian hoặc dịch biên tiếp theo. Khi đó, active luôn giữ đúng ý nghĩa chẵn lẻ ngoài khoảnh khắc lấy đáp án.

Nếu LCA được cập nhật ở thời điểm hiện tại, lúc thêm tạm phải dùng currentColor[LCA], không dùng màu ban đầu. Một màu cập nhật ở đỉnh đang inactive vẫn phải được ghi vào currentColor để khi nó trở thành extra hoặc active, thuật toán đọc đúng.

### 13.4. Ví dụ màu của LCA thay đổi

Dùng cây 0–1, 0–2, 1–3, 1–4 với màu:

~~~text
đỉnh: 0   1   2   3   4
màu:  10  20  10  30  20
~~~

Truy vấn đường 3–4:

~~~text
các đỉnh: 3, 1, 4
màu:      30, 20, 20
distinct = 2
~~~

Sau cập nhật màu đỉnh 1 thành 40:

~~~text
màu trên đường 3–4: 30, 40, 20
distinct = 3
~~~

Đoạn Euler cơ sở của truy vấn là [3, 5), active gồm {3, 4}; đỉnh 1 là extra. Cập nhật màu của 1 khi nó inactive không sửa freq ngay, nhưng phải đổi currentColor[1]. Đến lúc thêm extra, màu 40 mới được đưa vào thống kê.

Nếu sau đó quay thời gian về trước cập nhật, currentColor[1] phải trở lại 20, và cùng truy vấn lại có đáp án 2.

### 13.5. Nén màu và lịch sử

Bảng nén phải chứa:

~~~text
mọi màu ban đầu
mọi màu xuất hiện trong cập nhật
~~~

Khi đọc lịch sử, vẫn cần một mảng mô phỏng để lấy beforeColor ngay trước mỗi lần cập nhật. Nhiều lần đổi cùng một đỉnh không được ghi cùng một beforeColor ban đầu.

Một thao tác thay màu bằng chính màu hiện tại vẫn là một mốc thời gian nếu đã được đưa vào danh sách updates. Không tự xóa riêng thao tác ấy sau khi truy vấn đã gắn t theo danh sách cũ.

### 13.6. Chi phí khi kết hợp

Gọi M = 2n là độ dài Euler tour. Sắp xếp theo:

~~~text
block(l), block(r), t
~~~

với cỡ khối dựa trên M và số thao tác, thay vì dùng máy móc cỡ khối sqrt(n) của Mo trên cây tĩnh.

Với cách phân tích tương tự Mo có cập nhật, số bước chuyển có cận:

~~~text
O(Q*B + M²/B + U*(M/B + 1)²)
~~~

Ngoài ra, cộng chi phí:

~~~text
nén màu
O(n log n) cho binary lifting
O(Q log n) để chuyển đường đi bằng LCA
O(Q log Q) để sắp xếp
O(Q) cho extra
~~~

Khi n, Q, U cùng bậc N và các thao tác tần suất đều O(1), lựa chọn B xấp xỉ M^(2/3) cho phần chuyển trạng thái bậc O(N^(5/3)). Hệ số thực tế lớn hơn Mo cây tĩnh vì có thêm thời gian và sửa màu.

Không có bảo đảm “truy vấn cây cộng cập nhật vẫn O(sqrt(n)) mỗi truy vấn”. Mo phân tích tổng số bước sau khi sắp xếp, không đặt một cận nhỏ đồng đều cho khoảng cách giữa mọi cặp truy vấn.

Cập nhật thêm hoặc xóa cạnh làm thay đổi cấu trúc cây, có thể làm Euler tour và LCA cũ mất hiệu lực. Cách kết hợp trong mục này chỉ dành cho đổi dữ liệu tại đỉnh trên một cây cố định.

## 14. Kiểm thử theo từng lớp trạng thái

Phần này hướng dẫn người học kiểm tra lời giải đã cài đặt. Nên tách kiểm tra phần thời gian, phần Euler và phần thống kê trước khi trộn mọi yếu tố.

### 14.1. Ca bắt lỗi hoàn tác cập nhật

Cho:

~~~text
A = [1, 2, 1]
~~~

Lịch sử:

~~~text
U 1 1
U 1 3
~~~

Hai cập nhật đúng là:

~~~text
(1, 2, 1)
(1, 1, 3)
~~~

Theo thời gian:

~~~text
T=0: [1, 2, 1]
T=1: [1, 1, 1]
T=2: [1, 3, 1]
~~~

Quay từ T=2 về T=1 phải khôi phục 1, không phải 2. Quay thêm một bước về T=0 mới khôi phục 2.

Có thể kiểm tra bộ chuyển trạng thái độc lập bằng cách yêu cầu các thời điểm theo thứ tự:

~~~text
0 -> 2 -> 1 -> 0 -> 2
~~~

Ở mỗi bước, so sánh toàn bộ current với một bản mô phỏng lịch sử. Đây là kiểm tra kỹ thuật của apply/undo, chưa cần sắp xếp Mo để tạo ra đúng chuỗi thời gian ấy.

### 14.2. Cập nhật bên trong và ngoài cửa sổ

Với cửa sổ [1, 3) trên A = [8, 1, 2, 9]:

- Đổi vị trí 1: phải sửa tần suất.
- Đổi vị trí 2: phải sửa tần suất.
- Đổi vị trí 0 hoặc 3: current đổi nhưng tần suất giữ nguyên.
- Sau đó mở rộng cửa sổ để chứa vị trí ngoài vừa đổi: phải đọc được giá trị mới.

Ca cuối phát hiện lỗi chỉ cập nhật current khi vị trí đang ở trong cửa sổ.

Kiểm tra thêm một cập nhật không đổi giá trị. Nếu bỏ và thêm cùng một giá trị, tần suất và distinct sau cùng phải giữ nguyên, không âm hoặc tăng thừa.

### 14.3. Biên và đoạn rỗng của Mo mảng

Nên có:

~~~text
n = 1
Q 0 0
Q 0 1
U 0 một_giá_trị_mới
Q 0 1
Q 1 1
~~~

Hai truy vấn rỗng đều trả 0. Cập nhật vẫn phải được áp dụng dù cửa sổ rỗng.

Thử đoạn [0, n), đoạn một phần tử và hai đoạn rời nhau để kiểm tra thứ tự các vòng mở rộng rồi thu hẹp cửa sổ. Một cách dịch biên sai có thể gọi remove lên vị trí chưa được thêm.

### 14.4. Ca bắt lỗi Euler và LCA

Các dạng cây quan trọng:

- Một đỉnh.
- Một dây dài.
- Một hình sao.
- Một cây nhị phân nhỏ.
- Cây có các nhánh với độ sâu rất khác nhau.

Các dạng truy vấn:

- u = v.
- u là tổ tiên của v.
- v là tổ tiên của u trước bước đổi thứ tự.
- Hai đầu mút nằm ở hai nhánh của cùng LCA.
- LCA là gốc.
- Hai đầu mút có cùng độ sâu nhưng thứ tự tin ngược thứ tự mã đỉnh.

Với cây nhỏ, hãy kiểm tra không chỉ distinct mà cả tập active sau khi đã thêm extra. Tập đỉnh phải bằng đường đi trực tiếp.

Nếu các đỉnh ngoài đường có màu trùng với màu trên đường, distinct có thể tình cờ vẫn đúng dù tập active sai. Một giai đoạn kiểm tra tập đỉnh giúp tránh bỏ sót trường hợp này.

### 14.5. Màu của LCA

Tạo ít nhất hai ca:

1. Màu LCA khác mọi màu còn lại trên đường: thêm LCA làm distinct tăng 1.
2. Màu LCA đã xuất hiện trên đường: thêm LCA không làm distinct tăng.

Sau khi lưu đáp án, kiểm tra active và frequency đã trở về đúng trạng thái cửa sổ cơ sở. Lặp lại cùng một truy vấn nhiều lần mà không có cập nhật phải cho cùng kết quả.

Nếu có cập nhật màu, thử đổi màu LCA khi nó inactive, sau đó truy vấn một đường cần dùng nó làm extra. Đây là ca trực tiếp kiểm tra việc tách currentColor khỏi frequency.

### 14.6. Đỉnh có hai bản ghi trong cửa sổ

Dùng cửa sổ chứa cả tin[u] và tout[u] của một đỉnh ngoài đường. Đỉnh ấy phải inactive.

Nếu đổi màu đỉnh đó:

~~~text
currentColor phải đổi
frequency không đổi
~~~

Sau đó dịch một biên để chỉ còn một bản ghi của đỉnh trong cửa sổ. Đỉnh trở thành active với màu mới.

Ca này phân biệt điều kiện active[u] với điều kiện đơn giản “có một bản ghi nằm trong cửa sổ”.

### 14.7. Đối chiếu với lời giải trực tiếp

Với mảng nhỏ:

- Thực hiện thao tác theo thứ tự đầu vào trên một mảng chuẩn.
- Mỗi truy vấn dùng set để đếm giá trị trong đoạn.
- So sánh dãy đáp án theo id với dãy Mo.

Với cây nhỏ:

- Dùng BFS hoặc DFS tìm cha trên đường từ u đến v cho từng truy vấn.
- Truy vết đường đi, lấy màu hiện tại của các đỉnh.
- Dùng set đếm số màu.
- Nếu có cập nhật, đổi màu theo đúng thứ tự đầu vào trước khi xử lý truy vấn tiếp theo.

Một bộ sinh phù hợp có n từ 1 đến 15, màu trong một miền nhỏ để tạo nhiều trùng lặp, các cập nhật lặp lại cùng vị trí và nhiều truy vấn lặp.

Để sinh cây ngẫu nhiên đơn giản, với mỗi đỉnh v từ 1 đến n−1, nối v với một đỉnh được chọn trong [0, v). Cách này luôn tạo cây; sau đó thêm riêng mẫu dây và mẫu sao để kiểm tra các trường hợp cấu trúc đặc biệt.

Khi tìm được sai lệch, lưu:

~~~text
seed
mảng hoặc cây ban đầu
màu ban đầu
toàn bộ tiền tố thao tác gây sai
id truy vấn
đáp án Mo và đáp án trực tiếp
~~~

Không chỉ lưu các truy vấn sau khi sắp xếp, vì cần cả lịch sử đầu vào để tái dựng before/after đúng.

## 15. Những lỗi thường thấy khi hệ thống chấm trả kết quả sai

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| Chỉ sai sau nhiều cập nhật cùng vị trí | before lấy từ mảng ban đầu thay vì lịch sử ngay trước cập nhật |
| Đúng ở thời gian tăng, sai khi lùi | Chỉ số cập nhật trong vòng undo và giá trị before |
| Chỉ sai khi cập nhật ngoài cửa sổ | Đã bỏ qua việc sửa current |
| Thống kê âm hoặc remove thất bại | Đã đổi giá trị trước khi bỏ giá trị cũ, hoặc dịch biên sai |
| Màu mới làm truy cập ngoài mảng | Nén tọa độ thiếu giá trị từ cập nhật |
| Sai ngay truy vấn đầu sau khi đọc hết | Chạy từ mảng cuối cùng nhưng T lại bằng 0 |
| Truy vấn cây con có vẻ đúng nhưng đường đi sai | Đã dùng DFS một lần cho đường đi |
| Sai khi hai đầu ở hai nhánh | Công thức tout[u], tin[v]+1 hoặc extra LCA |
| Sai khi u = v | Đã chuyển đường đi một đỉnh thành đoạn rỗng |
| Sai sau một truy vấn cần extra | Quên gỡ LCA tạm thời |
| Số đỉnh đúng nhưng số màu sai | Đếm màu bằng boolean thay vì tần suất các đỉnh active |
| Cập nhật trên cây sai với đỉnh xuất hiện hai lần | Dùng vị trí Euler thay cho active[u] |
| Sai theo hướng u→v nhưng đảo v→u lại khác | Thống kê phụ thuộc thứ tự hoặc chuyển biên theo tin chưa nhất quán |

Với một ca nhỏ thất bại, có thể in trạng thái sau mỗi bước:

~~~text
L, R, T
cập nhật đang apply hoặc undo
current tại vị trí bị đổi
active của các đỉnh liên quan
frequency trước và sau
extra đang được thêm hay gỡ
~~~

In toàn bộ mảng lớn ở mọi bước sẽ tạo quá nhiều dữ liệu để đọc. Nên thu nhỏ ca trước, rồi ghi đúng những biến liên quan đến bất biến đang nghi ngờ.

### 15.1. Khi vượt thời gian

Kiểm tra theo thứ tự:

1. Mỗi add/remove có đúng chi phí dự kiến không?
2. Tần suất có dùng mảng sau nén hay đang dùng map với chi phí lớn hơn?
3. Ba chiều có phân khối cả l và r không?
4. Cỡ khối có phù hợp với số truy vấn và cập nhật không?
5. Có dựng lại lịch sử, LCA hoặc màu sau mỗi truy vấn không?
6. Có in dấu vết trong vòng dịch trạng thái không?

Có thể đếm riêng:

~~~text
số lần dịch L
số lần dịch R
số lần apply
số lần undo
số lần toggle extra
~~~

Các số này giúp biết thời gian nằm ở chuyển cửa sổ hay chuyển lịch sử. Chỉ thay cỡ khối mà không đo có thể làm giảm một loại chuyển nhưng tăng mạnh loại còn lại.

### 15.2. Khi lỗi ngăn xếp hoặc bộ nhớ

DFS đệ quy trên cây dạng dây có độ sâu n. Nếu môi trường không đủ ngăn xếp, dùng DFS lặp như chương trình minh họa.

Bảng up có O(n log n) số nguyên. Nếu giữ đồng thời nhiều bản sao bảng, các dữ liệu thô, bảng tần suất quá lớn theo giá trị gốc và mọi trạng thái lịch sử đầy đủ, bộ nhớ có thể tăng không cần thiết.

Không lưu toàn bộ mảng cho mỗi thời điểm cập nhật. Một lịch sử U bản mảng sẽ tốn O(nU), trong khi danh sách before/after chỉ tốn O(U).

## 16. Chọn Mo hay một kỹ thuật khác?

Mo là lựa chọn cần được cân nhắc sau khi xác định thao tác thống kê.

| Bài toán | Hướng thường đáng xét |
|---|---|
| Tổng đoạn với cập nhật điểm | Fenwick tree hoặc segment tree |
| Tổng đường đi với đổi giá trị đỉnh | Heavy-light decomposition và cấu trúc tổng |
| Min/max đường đi tĩnh | Tiền xử lý tổ tiên hoặc heavy-light decomposition |
| Distinct đoạn tĩnh | Mo hoặc một phương pháp offline theo lần xuất hiện |
| Distinct đoạn với cập nhật điểm offline | Mo ba chiều là một ứng viên |
| Distinct đường đi tĩnh | Mo trên cây là một ứng viên |
| Distinct cây con tĩnh | DFS một lần rồi xét Mo, xử lý offline hoặc kỹ thuật cây phù hợp |
| Đường đi cần thống kê theo thứ tự | Cần giữ thêm thứ tự, không chỉ tập active |
| Thêm/xóa cạnh làm đổi cây | Cần phân tích cấu trúc động khác; Euler và LCA cố định không đủ |

Bảng không khẳng định một hướng luôn tối ưu cho mọi ràng buộc. Chẳng hạn, số màu nhỏ có thể cho phép dùng bitset, hoặc số cập nhật rất ít có thể mở ra cách xử lý theo từng giai đoạn.

Trước khi chọn Mo ba chiều, nên ước lượng chi phí chuyển trạng thái. Nâng một bài từ Mo hai chiều lên ba chiều làm giảm khả năng chịu dữ liệu lớn nếu giới hạn thời gian giữ nguyên.

Nếu chỉ có vài truy vấn, duyệt trực tiếp đường hoặc đoạn có thể đơn giản và đủ nhanh. Nếu đề yêu cầu trực tuyến, một phương pháp offline dù nhanh trên dữ liệu đã biết cũng không đáp ứng mô hình của bài.

## 17. Bài tập tự luyện

Các bài dùng quy ước chỉ số và đoạn của tài liệu. Hãy tự làm trước khi xem phần đối chiếu.

### Bài 1. Dựng lịch sử đúng

Cho A = [4, 5, 4]. Thực hiện:

~~~text
Q 0 3
U 1 4
Q 0 2
U 1 9
U 0 9
Q 0 3
~~~

Viết ba bản ghi cập nhật (position, before, after), thời điểm t của từng truy vấn và ba đáp án.

### Bài 2. Đổi giá trị trong cửa sổ

Trạng thái hiện tại:

~~~text
current = [2, 2, 3, 4]
cửa sổ = [1, 4)
~~~

Thực hiện cập nhật vị trí 2 thành 2, rồi cập nhật vị trí 0 thành 7.

Sau mỗi lần, cho biết current, các tần suất khác 0 trong cửa sổ và distinct. Vì sao cập nhật thứ hai không đổi distinct?

### Bài 3. Chuyển đường đi

Dùng cây minh họa:

~~~text
0-1, 0-2, 1-3, 1-4

Euler = [0, 1, 3, 3, 4, 4, 1, 2, 2, 0]
~~~

Chuyển các đường:

~~~text
(1, 4)
(3, 2)
(4, 4)
~~~

thành (l, r, extra), rồi liệt kê tập đỉnh active trước khi thêm extra.

### Bài 4. LCA có màu đã xuất hiện

Màu trên đường 3–1–4 là:

~~~text
color[3] = 8
color[1] = 8
color[4] = 9
~~~

Đoạn cơ sở có active {3, 4}, extra = 1. distinct trước và sau khi thêm extra là bao nhiêu? Vì sao không được cộng 1 vô điều kiện?

### Bài 5. Cập nhật một đỉnh inactive

Một cửa sổ Euler chứa cả hai bản ghi của đỉnh u, nên active[u] = false. Màu u đổi từ 5 sang 7.

Cần sửa những cấu trúc nào ngay lúc đổi màu? Nếu bước tiếp theo bỏ một bản ghi của u khỏi cửa sổ, màu nào phải được thêm vào tần suất?

### Bài 6. Giới hạn của Euler parity

Một bài yêu cầu ghép chuỗi nhãn đỉnh theo đúng thứ tự đi từ u đến v. Vì sao chỉ biết tập active và tần suất nhãn không đủ để trả lời? Có thể dùng cùng đáp án cho (u, v) và (v, u) không?

## 18. Phần tự đối chiếu

### Bài 1

Lịch sử cập nhật:

~~~text
(1, 5, 4)
(1, 4, 9)
(0, 4, 9)
~~~

Ba truy vấn lần lượt có t = 0, 1, 3.

~~~text
t=0: [4, 5, 4], Q 0 3 -> 2
t=1: [4, 4, 4], Q 0 2 -> 1
t=3: [9, 9, 4], Q 0 3 -> 2
~~~

Cập nhật thứ hai có before = 4 vì cập nhật thứ nhất đã đổi vị trí 1 từ 5 thành 4.

### Bài 2

Ban đầu cửa sổ chứa [2, 3, 4]:

~~~text
freq[2] = 1
freq[3] = 1
freq[4] = 1
distinct = 3
~~~

Đổi vị trí 2 thành 2:

~~~text
current = [2, 2, 2, 4]

cửa sổ [1, 4) chứa [2, 2, 4]
freq[2] = 2
freq[4] = 1
distinct = 2
~~~

Đổi vị trí 0 thành 7:

~~~text
current = [7, 2, 2, 4]
~~~

Tần suất cửa sổ giữ nguyên vì vị trí 0 nằm ngoài [1, 4). Tuy nhiên, current[0] vẫn phải đổi để một lần mở rộng cửa sổ sau đó đọc được 7.

### Bài 3

Đường (1, 4):

~~~text
LCA = 1
(l, r, extra) = (1, 5, không có)
đoạn Euler = [1, 3, 3, 4]
active = {1, 4}
~~~

Đường (3, 2):

~~~text
LCA = 0
(l, r, extra) = (3, 8, 0)
đoạn Euler = [3, 4, 4, 1, 2]
active = {3, 1, 2}
~~~

Thêm extra 0 được đường {3, 1, 0, 2}.

Đường (4, 4):

~~~text
LCA = 4
(l, r, extra) = (4, 5, không có)
đoạn Euler = [4]
active = {4}
~~~

### Bài 4

Trước khi thêm LCA:

~~~text
active {3, 4}
freq[8] = 1
freq[9] = 1
distinct = 2
~~~

Thêm đỉnh 1 chỉ làm freq[8] tăng thành 2; distinct vẫn bằng 2. Cộng 1 vô điều kiện sẽ cho 3 và sai.

Sau khi gỡ extra, freq[8] phải trở lại 1.

### Bài 5

Ngay khi đổi màu:

~~~text
currentColor[u] = 7
frequency giữ nguyên
active[u] vẫn false
~~~

Khi bỏ một bản ghi, số bản ghi còn lại của u trở thành 1, nên u chuyển sang active. Tần suất màu 7 phải tăng, vì đó là màu của u ở thời điểm hiện tại.

### Bài 6

Tập active chỉ cho biết những đỉnh nào thuộc đường, không cho biết thứ tự của chúng. Hai hướng u→v và v→u có cùng tập đỉnh nhưng thường cho hai chuỗi ngược nhau.

Ví dụ nhãn dọc đường u→v là "abc" thì hướng ngược lại cho "cba". Tần suất a, b, c giống nhau trong cả hai, nên không thể khôi phục chuỗi từ tần suất.

## 19. Các bất biến cần viết ra trước khi cài đặt

Với cập nhật trên mảng, hãy ghi rõ:

~~~text
current đúng sau T cập nhật
frequency đúng với current[L..R)
apply dùng after
undo dùng before
~~~

Với đường đi trên cây:

~~~text
active là chẵn lẻ số bản ghi Euler trong [L, R)
frequency đếm các đỉnh active theo màu
extra chỉ tồn tại tạm thời lúc lưu đáp án
~~~

Khi kết hợp cả hai:

~~~text
màu hiện tại phụ thuộc T
active phụ thuộc L, R
đóng góp vào frequency phụ thuộc đồng thời cả hai
~~~

Tách rõ ba quan hệ này giúp xác định mỗi thay đổi phải sửa dữ liệu nào. Dịch biên đổi active; dịch thời gian đổi màu hiện tại; thống kê chỉ đổi khi một đỉnh tham gia hoặc khi màu của một đỉnh đang tham gia thay đổi. Từ các bất biến ấy, apply, undo, toggle và xử lý LCA có thể được xây dựng nhất quán.
