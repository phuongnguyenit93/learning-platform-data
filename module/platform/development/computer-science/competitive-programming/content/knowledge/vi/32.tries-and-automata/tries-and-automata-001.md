# Xây dựng trie cho tiền tố và từ điển

## 1. Vì sao một tập từ cần cấu trúc riêng cho tiền tố?

Giả sử có từ điển:

~~~text
app
apple
apt
bat
~~~

Cần trả lời nhiều câu hỏi:

- Từ `app` có trong từ điển không?
- Có bao nhiêu từ bắt đầu bằng `ap`?
- Thêm một bản sao của `apple` thì phải cập nhật gì?
- Xóa `app` có làm mất `apple` không?
- Có thể liệt kê các từ bắt đầu bằng một tiền tố theo thứ tự từ điển không?

Một hash set thuận tiện cho truy vấn có đúng một từ hay không. Nhưng truy vấn tiền tố không chỉ hỏi một khóa hoàn chỉnh. Nếu duyệt mọi từ để so tiền tố mỗi lần, chi phí có thể lớn khi số từ và số truy vấn tăng.

Trie tổ chức từ theo từng ký tự. Các từ có tiền tố chung dùng chung một phần đường đi.

Với các từ trên:

~~~text
(root)
├── a
│   └── p
│       ├── p [kết thúc app]
│       │   └── l
│       │       └── e [kết thúc apple]
│       └── t [kết thúc apt]
└── b
    └── a
        └── t [kết thúc bat]
~~~

Đường từ gốc tới một nút biểu diễn một tiền tố. Một nút có thể vừa kết thúc một từ, vừa có các nút con cho những từ dài hơn.

Trong lập trình thi đấu, trie phù hợp khi ràng buộc xoay quanh tổng độ dài chuỗi và các thao tác theo tiền tố. Phần cần cài chính xác không chỉ là đường đi, mà còn là cách đánh dấu từ hoàn chỉnh, xử lý từ trùng, xóa và quản lý bộ nhớ.

## 2. Chốt hợp đồng từ điển trước khi cài

Cần phân biệt ít nhất hai loại dữ liệu.

### 2.1. Tập từ không trùng

Mỗi từ hoặc có hoặc không.

Thêm `cat` hai lần vẫn chỉ giữ một phần tử `cat`. Xóa `cat` một lần làm từ đó không còn.

Trong mô hình này, một cờ kết thúc từ có thể đủ để biểu diễn sự tồn tại. Nếu đếm số từ theo tiền tố, chỉ tăng bộ đếm khi một từ mới thật sự được thêm.

### 2.2. Đa tập từ có số lần xuất hiện

Mỗi từ có một số bản sao không âm.

Nếu thêm `cat` hai lần:

\[
\operatorname{count}(\text{cat})=2.
\]

Xóa một lần thì còn một bản sao.

Trong bài này, chương trình chính dùng **đa tập**. Các bộ đếm và ví dụ đều tính theo số bản sao, không phải số từ phân biệt.

Không thể dùng cờ boolean thay cho số lần kết thúc từ nếu cần phân biệt một bản sao với nhiều bản sao.

### 2.3. Bảng chữ cái và chuỗi rỗng

Chương trình minh họa dùng:

- Bảng chữ cái gồm 26 chữ thường `a` đến `z`.
- Từ và tiền tố có thể rỗng.
- So đúng ký tự, phân biệt theo dữ liệu đã cho.
- Một lệnh xóa chỉ xóa một bản sao nếu có.

Nếu đề dùng chữ hoa, chữ số, byte hoặc dãy số, cần đổi cách biểu diễn cạnh. Không truy cập mảng 26 phần tử bằng một mã ký tự ngoài miền.

Chuỗi rỗng, nếu được cho phép, kết thúc ngay tại nút gốc. Nó không cần một cạnh đặc biệt.

## 3. Mỗi nút biểu diễn điều gì?

Dùng chỉ số nguyên để nhận diện nút. Nút 0 là gốc.

Mỗi nút có:

1. `next[c]`: chỉ số nút con theo ký tự c, hoặc -1 nếu chưa có cạnh.
2. `passCount`: số bản sao từ hiện có mà đường đi của chúng đi qua nút này.
3. `endCount`: số bản sao từ kết thúc đúng tại nút này.

Gốc cũng có cả hai bộ đếm.

### 3.1. Ý nghĩa passCount

Với nút biểu diễn tiền tố p:

\[
\operatorname{passCount}(p)
=
\text{số bản sao từ bắt đầu bằng }p.
\]

Một từ bằng đúng p cũng bắt đầu bằng p, nên được tính trong passCount của nút đó.

Tại gốc:

\[
\operatorname{passCount}(\text{root})
=
\text{tổng số bản sao từ trong từ điển}.
\]

Mọi từ đều có tiền tố rỗng, nên gốc được tăng ngay cả khi chèn một từ không rỗng.

### 3.2. Ý nghĩa endCount

Với nút p:

\[
\operatorname{endCount}(p)
=
\text{số bản sao của chính từ }p.
\]

Ví dụ chỉ có `apple`:

- Đường `app` tồn tại.
- passCount tại `app` bằng 1.
- endCount tại `app` bằng 0.

Do đó, tồn tại đường đi không đồng nghĩa tồn tại từ hoàn chỉnh.

### 3.3. Bất biến giữa cha và các con

Với mỗi nút u:

\[
\boxed{
\operatorname{passCount}[u]
=
\operatorname{endCount}[u]
+
\sum_{\text{con }v\text{ của }u}
\operatorname{passCount}[v]
}.
\]

Các từ đi qua u chia thành hai nhóm:

- Kết thúc tại u.
- Đi tiếp qua đúng một nút con.

Bất biến cũng đúng ở gốc, trong đó endCount[root] là số bản sao của từ rỗng.

Các bộ đếm luôn không âm. Nếu xóa một từ không có mà vẫn giảm đếm, bất biến và ý nghĩa dữ liệu sẽ bị phá.

## 4. Cách lưu các nút

Một cấu trúc đơn giản cho chữ thường:

~~~cpp
#include <array>

struct Node {
    std::array<int, 26> next;
    int passCount;
    int endCount;

    Node() : passCount(0), endCount(0) {
        next.fill(-1);
    }
};
~~~

Các nút được lưu trong:

~~~cpp
std::vector<Node> nodes;
~~~

và khởi tạo một nút gốc.

### 4.1. Vì sao dùng chỉ số thay vì con trỏ?

Chỉ số giúp:

- Lưu nút liên tục trong vector.
- Tránh gọi cấp phát riêng cho từng cạnh.
- Dễ dùng -1 làm trạng thái không có nút.
- Dễ duyệt và kiểm tra giới hạn.
- Không cần tự giải phóng từng nút khi kết thúc chương trình.

Tuy vậy, vector có thể dời vùng nhớ khi tăng dung lượng. Chỉ số nút vẫn có ý nghĩa, nhưng tham chiếu hoặc con trỏ tới phần tử vector cũ có thể mất hiệu lực.

### 4.2. Không giữ tham chiếu qua emplace_back

Cách viết nguy hiểm:

~~~cpp
int& child = nodes[u].next[c];

if (child == -1) {
    child = static_cast<int>(nodes.size());
    nodes.emplace_back();
}

u = child;
~~~

Sau `emplace_back`, vector có thể cấp phát lại. Tham chiếu child có thể không còn hợp lệ khi được dùng tiếp.

Cách an toàn là giữ chỉ số bằng giá trị và truy cập lại bằng chỉ số sau khi thêm nút:

~~~cpp
int child = nodes[u].next[c];

if (child == -1) {
    child = static_cast<int>(nodes.size());
    nodes.emplace_back();
    nodes[u].next[c] = child;
}

u = child;
~~~

Cách này không phụ thuộc vào việc vector có cấp phát lại hay không.

`reserve` giúp giảm số lần cấp phát, nhưng không nên dùng nó để che một cách viết giữ tham chiếu không an toàn nếu giới hạn dung lượng về sau có thể thay đổi.

### 4.3. Số nút bị chặn bởi tổng độ dài chèn

Mỗi ký tự được chèn tạo nhiều nhất một nút mới. Vì vậy:

\[
V\le1+\sum_{\text{mọi lệnh chèn}}|s|.
\]

Dấu 1 là gốc.

Nếu các từ có nhiều tiền tố chung, số nút thực tế nhỏ hơn cận này. Chèn từ rỗng không tạo thêm nút.

Khi không tái sử dụng hay thu hồi các nút đã hết từ, tổng ở trên phải tính theo toàn bộ lịch sử chèn, không chỉ những từ đang còn tại thời điểm cuối.

## 5. Chèn một bản sao của từ

Để chèn s:

1. Bắt đầu ở gốc.
2. Tăng passCount của gốc.
3. Với từng ký tự, tạo cạnh/nút nếu chưa có rồi đi sang con.
4. Tăng passCount của mỗi nút đi tới.
5. Tại nút cuối, tăng endCount.

Giả mã:

~~~text
insert(s):
    u = root
    passCount[u]++

    for mỗi ký tự ch trong s:
        nếu chưa có con theo ch:
            tạo nút con
        u = con theo ch
        passCount[u]++

    endCount[u]++
~~~

### 5.1. Chèn từ trùng không tạo đường mới

Nếu `cat` đã có, chèn thêm `cat` đi trên cùng các nút c-a-t:

- passCount của gốc, c, ca, cat tăng 1.
- endCount tại cat tăng 1.
- Không cần nút mới.

Đây là lý do cần bộ đếm để biểu diễn đa tập.

### 5.2. Chèn một từ là tiền tố của từ khác

Giả sử chỉ có `apple` rồi chèn `app`.

Đường a-p-p đã tồn tại. Chỉ cần tăng các bộ đếm dọc đường và endCount tại nút app.

Không biến nút app thành lá. Các con l và e vẫn phục vụ từ apple.

Ngược lại, nếu có app rồi chèn apple, nút app vẫn giữ dấu kết thúc và được nối thêm phần còn lại.

### 5.3. Chèn chuỗi rỗng

Vòng ký tự không chạy.

Chỉ tăng:

- passCount[root].
- endCount[root].

Không dùng một ký tự giả như `#` để thay thế rỗng, vì nó làm thay đổi miền dữ liệu và có thể tạo xung đột với từ thật.

## 6. Tìm từ chính xác và đếm theo tiền tố

Hai truy vấn cùng đi theo các ký tự, nhưng đọc bộ đếm khác nhau ở nút cuối.

### 6.1. Tìm nút của một dãy ký tự

~~~text
findNode(s):
    u = root

    for mỗi ký tự ch trong s:
        nếu không có con theo ch:
            trả về -1
        u = con theo ch

    trả về u
~~~

Nếu s rỗng, kết quả là gốc.

Một nút vật lý có thể vẫn còn sau khi xóa hết các từ liên quan. Vì vậy findNode chỉ cho biết đường đã được tạo, chưa khẳng định đang có từ mang tiền tố đó.

### 6.2. Đếm từ chính xác

Nếu không có đường, trả 0.

Nếu có nút u:

\[
\operatorname{countExact}(s)=\operatorname{endCount}[u].
\]

Từ s tồn tại trong đa tập khi và chỉ khi giá trị này lớn hơn 0.

### 6.3. Đếm số từ bắt đầu bằng p

Nếu không có đường, trả 0.

Nếu có nút u:

\[
\operatorname{countPrefix}(p)=\operatorname{passCount}[u].
\]

Có ít nhất một từ mang tiền tố p khi giá trị này lớn hơn 0.

Với p rỗng, kết quả là tổng số bản sao của toàn từ điển.

Nếu từ điển đang rỗng, countPrefix(rỗng) bằng 0. Phát biểu “chuỗi rỗng là tiền tố của mọi chuỗi” không có nghĩa đang tồn tại một từ trong từ điển rỗng.

### 6.4. Ví dụ phân biệt ba câu hỏi

Từ điển chỉ chứa một bản sao của `apple`:

| Truy vấn | Kết quả |
|---|---:|
| Đường app đã được tạo chưa? | Có |
| countExact(app) | 0 |
| countPrefix(app) | 1 |
| countExact(apple) | 1 |
| countPrefix(apples) | 0 |

Đọc nhầm passCount thay cho endCount sẽ khiến chương trình báo app là một từ hoàn chỉnh dù nó chưa từng được thêm.


## 7. Xóa một bản sao mà không làm hỏng các từ khác

### 7.1. Kiểm tra toàn bộ từ trước khi giảm đếm

Quy trình:

1. Tìm nút cuối của s.
2. Nếu đường không tồn tại hoặc endCount bằng 0, trả thất bại và không đổi gì.
3. Giảm endCount của nút cuối.
4. Đi lại từ gốc theo s, giảm passCount của gốc và mọi nút trên đường.
5. Trả thành công.

Có thể giữ danh sách nút trên đường để không duyệt lại. Tuy nhiên, duyệt hai lần vẫn là \(O(|s|+1)\) và tránh mảng đường đi phụ.

Điểm quan trọng là tính nguyên vẹn của thao tác: xóa từ không tồn tại không được giảm một phần bộ đếm rồi dừng.

### 7.2. Ví dụ xóa một từ là tiền tố của từ khác

Đang có:

~~~text
app
apple
~~~

Tại nút app:

\[
\operatorname{passCount}=2,\qquad
\operatorname{endCount}=1.
\]

Xóa app:

\[
\operatorname{passCount}(\text{app})=1,\qquad
\operatorname{endCount}(\text{app})=0.
\]

Đường tới apple vẫn còn và vẫn đại diện cho một từ.

Không xóa nguyên cây con của app chỉ vì app là từ cần xóa. Cây con có thể chứa các từ dài hơn.

### 7.3. Ví dụ xóa từ không tồn tại

Từ điển có apple nhưng không có app.

Đường app có thật, nhưng endCount tại đó bằng 0. Lệnh xóa app phải thất bại.

Nếu giảm passCount chỉ vì đi được hết đường, chương trình sẽ làm mất đóng góp của apple dù không xóa apple.

### 7.4. Có cần giải phóng nút không?

Chương trình trong bài giữ nguyên các nút đã tạo:

- Bộ đếm có thể về 0.
- Cạnh vật lý vẫn tồn tại.
- Truy vấn dùng bộ đếm để quyết định số từ hiện còn.

Ưu điểm là thao tác đơn giản, không có chỉ số treo và không cần quản lý danh sách nút tái sử dụng.

Nhược điểm là bộ nhớ phụ thuộc lịch sử chèn. Nếu chèn rồi xóa rất nhiều từ khác nhau, trie vẫn giữ các nút từng được tạo.

Khi giới hạn dựa trên tổng độ dài mọi lệnh chèn, cách giữ nút này dễ kiểm soát. Nếu đề chỉ chặn kích thước từ điển đang sống nhưng lịch sử cập nhật rất lớn, cần đánh giá lại cách thu hồi hoặc tái sử dụng nút.

### 7.5. Nếu muốn cắt nhánh chết

Một nhánh có passCount bằng 0 không còn từ hiện tại đi qua. Có thể ngắt liên kết từ cha, nhưng:

- Phải giữ các chỉ số cha và ký tự cạnh để sửa đúng liên kết.
- Ngắt liên kết không tự giảm dung lượng vector.
- Các nút không còn tới được vẫn chiếm bộ nhớ nếu không có cơ chế tái sử dụng.
- Nếu tái sử dụng một chỉ số, phải khởi tạo lại toàn bộ dữ liệu của nút.
- Không được tái sử dụng nút khi vẫn còn liên kết sống trỏ tới nó.

Không thêm xóa vật lý nếu giới hạn không cần và phần quản lý đó làm lời giải khó xác minh hơn.

## 8. Theo dõi một chuỗi thao tác

Bắt đầu từ đa tập rỗng, thực hiện:

~~~text
insert(cat)
insert(car)
insert(cat)
insert(chuỗi rỗng)
~~~

Tổng số bản sao là 4.

| Nút biểu diễn | passCount | endCount |
|---|---:|---:|
| Gốc, tiền tố rỗng | 4 | 1 |
| c | 3 | 0 |
| ca | 3 | 0 |
| cat | 2 | 2 |
| car | 1 | 1 |

Các truy vấn:

\[
\operatorname{countExact}(\text{cat})=2,
\]

\[
\operatorname{countPrefix}(\text{ca})=3,
\]

\[
\operatorname{countExact}(\text{ca})=0,
\]

\[
\operatorname{countExact}(\varepsilon)=1.
\]

Sau khi xóa một bản sao cat:

| Nút | passCount | endCount |
|---|---:|---:|
| Gốc | 3 | 1 |
| c | 2 | 0 |
| ca | 2 | 0 |
| cat | 1 | 1 |
| car | 1 | 1 |

Xóa can thất bại và không thay đổi bảng.

Xóa từ rỗng chỉ giảm hai bộ đếm của gốc:

\[
\operatorname{passCount}(\text{root})=2,\qquad
\operatorname{endCount}(\text{root})=0.
\]

Các nút c, ca, cat, car giữ nguyên trong bước xóa từ rỗng.

## 9. Chương trình C++17 hoàn chỉnh

### 9.1. Đề bài minh họa

Cho một đa tập từ ban đầu rỗng. Hỗ trợ bốn lệnh:

| Lệnh | Ý nghĩa | Kết quả in |
|---|---|---|
| ADD s | Thêm một bản sao của s | Không in |
| ERASE s | Xóa một bản sao nếu có | 1 nếu xóa được, 0 nếu không |
| COUNT s | Đếm bản sao bằng đúng s | Một số nguyên |
| PREFIX p | Đếm bản sao bắt đầu bằng p | Một số nguyên |

Định dạng đầu vào:

- Dòng đầu chứa Q.
- Q dòng tiếp theo là các lệnh.
- Với từ không rỗng, dòng có tên lệnh, đúng một dấu cách rồi từ.
- Với từ hoặc tiền tố rỗng, dòng chỉ có tên lệnh, không cần dấu cách sau tên.
- Các từ chỉ gồm chữ thường a đến z.
- Kết thúc dòng có thể là LF hoặc CRLF; CR không thuộc nội dung.

Ví dụ:

~~~text
ADD cat
COUNT cat
ADD
COUNT
PREFIX
~~~

Ba dòng cuối lần lượt là thêm từ rỗng, đếm từ rỗng và đếm theo tiền tố rỗng.

Giới hạn:

\[
0\le Q\le200\,000.
\]

Tổng độ dài các từ trong mọi lệnh ADD không vượt 200 000. Tổng độ dài tham số của toàn bộ lệnh không vượt 1 000 000.

Mọi số đếm không vượt Q nên vừa kiểu int. Tổng số nút tối đa là 200 001.

### 9.2. Mã nguồn

~~~cpp
#include <array>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

struct Node {
    array<int, 26> next;
    int passCount;
    int endCount;

    Node() : passCount(0), endCount(0) {
        next.fill(-1);
    }
};

class Trie {
public:
    explicit Trie(size_t maximumNodes) {
        nodes_.reserve(maximumNodes);
        nodes_.emplace_back(); // Nút gốc có chỉ số 0.
    }

    void insert(const string& word) {
        int u = 0;
        ++nodes_[u].passCount;

        for (char ch : word) {
            int c = ch - 'a';
            int child = nodes_[u].next[c];

            if (child == -1) {
                child = static_cast<int>(nodes_.size());
                nodes_.emplace_back();
                nodes_[u].next[c] = child;
            }

            u = child;
            ++nodes_[u].passCount;
        }

        ++nodes_[u].endCount;
    }

    int countExact(const string& word) const {
        int u = findNode(word);

        if (u == -1) {
            return 0;
        }

        return nodes_[u].endCount;
    }

    int countPrefix(const string& prefix) const {
        int u = findNode(prefix);

        if (u == -1) {
            return 0;
        }

        return nodes_[u].passCount;
    }

    bool eraseOne(const string& word) {
        int last = findNode(word);

        if (last == -1 || nodes_[last].endCount == 0) {
            return false;
        }

        --nodes_[last].endCount;

        int u = 0;
        --nodes_[u].passCount;

        for (char ch : word) {
            int c = ch - 'a';
            u = nodes_[u].next[c];
            --nodes_[u].passCount;
        }

        return true;
    }

private:
    vector<Node> nodes_;

    int findNode(const string& word) const {
        int u = 0;

        for (char ch : word) {
            int c = ch - 'a';
            int child = nodes_[u].next[c];

            if (child == -1) {
                return -1;
            }

            u = child;
        }

        return u;
    }
};

bool readLineRecord(istream& input, string& line) {
    if (!getline(input, line)) {
        return false;
    }

    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string header;
    if (!readLineRecord(cin, header)) {
        return 0;
    }

    istringstream parser(header);
    int queryCount;

    if (!(parser >> queryCount)) {
        return 0;
    }

    constexpr size_t MAXIMUM_NODES = 200'001;
    Trie trie(MAXIMUM_NODES);

    for (int query = 0; query < queryCount; ++query) {
        string line;

        if (!readLineRecord(cin, line)) {
            return 0;
        }

        size_t separator = line.find(' ');
        string operation;
        string word;

        if (separator == string::npos) {
            operation = line;
            word = "";
        } else {
            operation = line.substr(0, separator);
            word = line.substr(separator + 1);
        }

        if (operation == "ADD") {
            trie.insert(word);
        } else if (operation == "ERASE") {
            cout << (trie.eraseOne(word) ? 1 : 0) << '\n';
        } else if (operation == "COUNT") {
            cout << trie.countExact(word) << '\n';
        } else if (operation == "PREFIX") {
            cout << trie.countPrefix(word) << '\n';
        }
    }

    return 0;
}
~~~

Chương trình giả sử các lệnh đúng định dạng và đúng bảng chữ cái đã nêu. Nó không diễn giải dấu cách trong từ vì từ chỉ gồm a đến z; dấu cách duy nhất có vai trò phân cách tên lệnh với tham số.

Nếu đề cho từ có dấu cách, cần đổi định dạng/parser thay vì dùng nguyên phép tách này.

### 9.3. Ví dụ đầu vào

~~~text
14
ADD cat
ADD car
ADD cat
COUNT cat
PREFIX ca
COUNT ca
ADD
PREFIX
COUNT
ERASE cat
COUNT cat
ERASE can
ERASE
PREFIX
~~~

Đầu ra:

~~~text
2
3
0
4
1
1
1
0
1
2
~~~

Giải thích:

- Sau ba lệnh đầu, cat có hai bản sao, car có một.
- PREFIX ca đếm cả ba bản sao.
- COUNT ca bằng 0 vì ca chưa được thêm như một từ.
- ADD không có tham số thêm từ rỗng.
- PREFIX không có tham số đếm tổng số bản sao, lúc đó là 4.
- ERASE cat xóa một bản sao, còn một.
- ERASE can thất bại.
- ERASE không có tham số xóa từ rỗng.
- Cuối cùng còn cat và car, tổng là 2.

## 10. Vì sao các thao tác đúng?

### 10.1. Chèn bảo toàn các bộ đếm

Một bản sao mới của s đi qua đúng các nút biểu diễn mọi tiền tố của s, kể cả tiền tố rỗng.

Thuật toán tăng passCount ở chính các nút đó một lần, tăng endCount đúng tại nút biểu diễn s, không tăng tại nút kết thúc nào khác.

Vì thế hai bộ đếm tiếp tục biểu diễn đúng số bản sao theo định nghĩa.

Nút mới bắt đầu với đếm 0 và chỉ được tăng khi bản sao mới đi qua, nên việc tạo nút không đưa thêm các từ không tồn tại.

### 10.2. Truy vấn đọc đúng đại lượng

Đường theo s, nếu có, kết thúc ở nút biểu diễn đúng s vì mỗi cạnh tiêu thụ một ký tự.

- endCount tại đó đếm các từ kết thúc đúng ở s.
- passCount tại đó đếm các từ có s là tiền tố.

Nếu thiếu một cạnh, không có từ hiện tại nào có thể cần đường đó, vì mọi lần chèn một từ đều tạo đủ đường. Trả 0 là đúng.

Nếu đường vật lý còn nhưng đếm bằng 0 sau các lần xóa, trả bộ đếm vẫn đúng.

### 10.3. Xóa chỉ loại đóng góp của một bản sao có thật

Bước kiểm tra endCount > 0 bảo đảm tồn tại ít nhất một bản sao s.

Giảm endCount một lần và giảm passCount ở mọi tiền tố của s loại đúng đóng góp của bản sao đó. Những nút không thuộc đường s không đổi.

Vì chỉ xóa khi bản sao có thật, các bộ đếm trên đường đều ít nhất 1 trước khi giảm, nên không trở thành âm.

Nếu s không có, không có bộ đếm nào bị sửa. Do đó thao tác thất bại không làm biến đổi đa tập.

## 11. Thời gian và bộ nhớ

Gọi L là độ dài tham số của một thao tác.

Với bảng cạnh là mảng 26 phần tử:

- Đi qua một cạnh: \(O(1)\).
- COUNT, PREFIX: \(O(L+1)\).
- ERASE: hai lượt đường đi, vẫn \(O(L+1)\).
- ADD: \(O(L+1)\) khi coi 26 là hằng số, gồm khởi tạo các nút mới.

Viết \(L+1\) giúp bao gồm cả từ rỗng, vốn vẫn có công việc hằng số.

Với tổng độ dài tham số A và Q thao tác:

\[
\text{thời gian tổng}=O(A+Q)
\]

trong mô hình bảng chữ cái cố định. Nếu coi kích thước bảng chữ cái \(\sigma\) là biến, khởi tạo mảng cho mỗi nút còn có chi phí \(O(\sigma V)\).

Bộ nhớ:

\[
O(\sigma V).
\]

Trong mã minh họa, mỗi nút chứa 28 số int: 26 cạnh và hai bộ đếm. Nếu int chiếm 4 byte, phần dữ liệu này khoảng 112 byte/nút, chưa tính khả năng padding và quản lý vector.

Với 200 001 nút, dữ liệu nút khoảng 22,4 triệu byte theo giả định đó. Cần cộng chuỗi đầu vào và chi phí khác khi đối chiếu giới hạn bộ nhớ của đề.

Chương trình reserve tối đa số nút đã được ràng buộc. Thao tác xóa không giảm vùng nhớ đã dành.

Không nói trie luôn tốn bộ nhớ bằng tổng số ký tự đang có. Trong cách cài giữ nút, lịch sử chèn và kích thước bảng cạnh mới quyết định cận bộ nhớ.


## 12. Liệt kê các từ theo một tiền tố

Muốn liệt kê từ bắt đầu bằng p:

1. Đi từ gốc theo p.
2. Nếu không có đường hoặc passCount tại nút cuối bằng 0, không có kết quả.
3. Duyệt cây con từ nút đó.
4. Mỗi khi gặp nút có endCount > 0, xuất từ đang ghép.
5. Chỉ đi vào các con có passCount > 0.

Bước cuối quan trọng với cách cài giữ nút sau khi xóa: một cạnh vật lý có thể dẫn tới cả cây con không còn từ nào.

### 12.1. Thứ tự từ điển

Với bảng chữ cái a đến z, duyệt các cạnh theo thứ tự a, b, ..., z.

Tại mỗi nút, xuất từ kết thúc ở nút **trước** khi đi xuống con. Nhờ vậy một từ đứng trước các từ dài hơn mang nó làm tiền tố.

Ví dụ:

~~~text
app
apple
apt
~~~

app đứng trước apple; cả hai đứng trước apt.

Nếu gốc kết thúc từ rỗng, từ rỗng được xuất trước mọi từ không rỗng trong thứ tự từ điển thông thường.

### 12.2. Liệt kê bản sao hay từ phân biệt?

Nếu endCount bằng 3:

- Liệt kê đa tập: xuất từ ba lần hoặc xuất từ cùng số lượng 3.
- Liệt kê từ phân biệt: xuất từ một lần.

Đếm theo tiền tố trong chương trình chính tính bản sao. Không dùng ngay countPrefix làm số dòng nếu đầu ra chỉ liệt kê các từ phân biệt.

Nếu vừa cần đếm bản sao vừa cần đếm từ phân biệt, có thể giữ thêm một bộ đếm riêng, chỉ cập nhật khi endCount chuyển giữa 0 và dương.

### 12.3. Chi phí phụ thuộc lượng kết quả

Không thể liệt kê K từ dài mà chỉ tốn \(O(|p|)\).

Gọi R là số nút được duyệt trong phần cây con đang xét, C là tổng số ký tự thật sự xuất. Với bảng 26 cạnh:

\[
O(|p|+26R+C)
\]

là một cận trực tiếp cho việc tìm tiền tố, quét các cạnh và in kết quả.

Nếu chỉ cần gợi ý tối đa K kết quả, có thể dừng sau K kết quả theo thứ tự mong muốn. Tuy nhiên, vẫn phải tính chi phí tìm đường và duyệt tới những kết quả đó.

### 12.4. Độ sâu đệ quy

Duyệt DFS đệ quy có độ sâu bằng độ dài đường từ nút bắt đầu tới từ sâu nhất. Một từ rất dài có thể làm tràn ngăn xếp.

Các thao tác chính trong chương trình đều lặp, nên không có vấn đề đệ quy sâu ở đó. Nếu bổ sung liệt kê, có thể dùng stack tường minh và một bộ đệm ký tự thay vì mặc định DFS đệ quy luôn an toàn.

Không tạo một bản sao chuỗi đầy đủ ở mỗi cạnh nếu tổng độ dài đường lớn. Một bộ đệm dùng thao tác thêm/bỏ ký tự giúp giảm sao chép.

## 13. Tiền tố từ điển dài nhất của một truy vấn

Cho truy vấn q, cần tìm từ dài nhất đang có trong từ điển mà là tiền tố của q.

Ví dụ từ điển:

~~~text
a
app
apple
~~~

Với q = `application`, đáp án là app. Đường `appl` có thể tồn tại do apple, nhưng appl không kết thúc từ nên không phải đáp án.

Thuật toán:

1. Bắt đầu tại gốc.
2. Nếu endCount[root] > 0, có một đáp án độ dài 0.
3. Đi theo từng ký tự của q cho tới khi thiếu cạnh hoặc hết q.
4. Mỗi lần tới nút có endCount > 0, cập nhật độ dài đáp án.
5. Trả độ dài lớn nhất đã ghi, hoặc một trạng thái “không có” nếu chưa từng gặp nút kết thúc.

Thời gian:

\[
O(|q|+1).
\]

### 13.1. Không nhầm với đường dài nhất đi được

Đi theo truy vấn được k ký tự chỉ cho biết đường vật lý tồn tại. Nó không bảo đảm có từ kết thúc ở k.

Nếu xóa hết apple mà giữ nút, đường appl còn có thể tồn tại dù không có từ sống trong nhánh đó. Muốn dừng sớm, có thể xét passCount của nút con. Muốn chọn đáp án, vẫn phải xét endCount.

### 13.2. Phân biệt không có đáp án với đáp án rỗng

Nếu từ rỗng được lưu, độ dài đáp án 0 là hợp lệ.

Nếu không có từ điển nào là tiền tố, cũng không thể dùng riêng số 0 để biểu diễn mà không gây nhập nhằng. Có thể trả:

- -1 khi không có.
- Một cặp gồm cờ tồn tại và độ dài.
- Một kiểu tùy chọn.

Định dạng đầu ra cụ thể tùy đề.

## 14. Tiền tố chung dài nhất của toàn từ điển

Đây là câu hỏi khác với mục 13.

Muốn tìm chuỗi p là tiền tố của mọi từ đang có:

1. Nếu từ điển rỗng, xử lý theo quy ước đề vì không có một từ cụ thể để quyết định đáp án hữu hạn.
2. Bắt đầu tại gốc.
3. Nếu nút hiện tại có endCount > 0, dừng: có một từ kết thúc ở đây.
4. Đếm các nút con có passCount > 0.
5. Nếu có đúng một con sống, đi tiếp theo cạnh đó.
6. Nếu có 0 hoặc nhiều hơn một con sống, dừng.

Các cạnh đã tạo nhưng có passCount bằng 0 không được tính là nhánh sống.

### 14.1. Ví dụ

Từ điển:

~~~text
flower
flow
flight
~~~

Tất cả đi chung f rồi l. Sau đó có hai nhánh o và i nên tiền tố chung dài nhất là `fl`.

Nếu có thêm từ `f`, dừng ở nút f do endCount > 0, dù vẫn chỉ có một con sống từ f tới l.

Nếu có từ rỗng, phải dừng ngay ở gốc và kết quả là rỗng.

### 14.2. Từ trùng không làm đổi nội dung tiền tố chung

Thêm một bản sao của từ đã có không tạo nhánh mới hay một điểm kết thúc mới. Vì vậy nó không thay tiền tố chung của các từ hiện diện, miễn từ điển trước đó không rỗng.

Bộ đếm giúp phân biệt nhánh sống và nhánh chết sau khi xóa; bản thân số bản sao lớn hơn 1 không làm xuất hiện ký tự mới.

## 15. Chọn từ thứ k theo thứ tự từ điển

Khi trie giữ passCount, có thể chọn bản sao thứ k trong đa tập theo thứ tự từ điển, với k bắt đầu từ 1.

Trước hết kiểm tra:

\[
1\le k\le\operatorname{passCount}(\text{root}).
\]

Tại một nút u:

1. Các bản sao kết thúc ngay tại u đứng trước mọi từ dài hơn trong cây con.
2. Nếu \(k\le\operatorname{endCount}[u]\), từ đang ghép là đáp án.
3. Nếu không, trừ endCount khỏi k.
4. Xét các con theo thứ tự ký tự.
5. Một cây con v đóng góp passCount[v] bản sao.
6. Nếu k lớn hơn số đó, trừ đi và bỏ qua toàn cây con.
7. Nếu không, đi vào v và lặp lại.

Ví dụ đa tập:

~~~text
app
app
apple
apt
~~~

Thứ tự các bản sao là:

~~~text
1: app
2: app
3: apple
4: apt
~~~

Tại nút app, endCount bằng 2 nên hai giá trị k đầu được trả ngay, trước khi đi vào phần le.

Thời gian quét các con có thể là \(O(\sigma L)\) với đáp án dài L; với \(\sigma=26\) cố định, đây là tuyến tính theo độ dài đáp án cộng một hằng số ở mỗi mức.

Đây là chọn theo **số bản sao**. Muốn chọn từ phân biệt thứ k, cần bộ đếm số từ phân biệt trong từng cây con.

## 16. Khi chuyển từ đa tập sang tập

Không chỉ đổi tên biến. Phải đổi quy tắc cập nhật.

Một cách dùng lại trie đa tập:

- Chỉ gọi insert(s) nếu countExact(s) bằng 0.
- Chỉ gọi eraseOne(s) khi countExact(s) lớn hơn 0.
- Bảo đảm không có đường gọi khác chèn bản sao trùng.

Khi đó mỗi từ có số bản sao tối đa 1, passCount cũng là số từ phân biệt theo tiền tố.

Các lần kiểm tra thêm vẫn chỉ nhân thời gian thao tác với một hằng số. Nếu muốn tối ưu, có thể kết hợp kiểm tra và cập nhật trong một cách cài riêng.

### 16.1. Giữ đồng thời hai loại số đếm

Nếu vừa cần số bản sao vừa cần số từ khác nhau:

- Số bản sao tăng ở mọi lần chèn hợp lệ.
- Số từ phân biệt chỉ tăng khi endCount từ 0 lên 1.
- Khi xóa, số từ phân biệt chỉ giảm khi endCount từ 1 về 0.

Các bộ đếm theo tiền tố cũng phải cập nhật theo các lần chuyển trạng thái đó.

Không lấy số nút kết thúc có endCount > 0 bằng cách duyệt toàn cây mỗi truy vấn nếu đề cần trả nhanh. Có thể tiền duy trì đúng đại lượng trong từng cây con.

### 16.2. Tiền tố phân biệt ngắn nhất cần định nghĩa rõ

Một số bài hỏi tiền tố ngắn nhất “xác định duy nhất một từ”.

Nếu đếm theo bản sao, hai bản sao của cùng từ không thể được phân biệt chỉ bằng ký tự tiền tố.

Nếu đếm theo từ phân biệt, dùng số từ khác nhau trong cây con. Nhưng một từ là tiền tố của từ khác vẫn có thể không có tiền tố ký tự nào xác định riêng nó:

~~~text
app
apple
~~~

Mọi tiền tố của app cũng là tiền tố của apple. Nếu đề cho phép dùng thêm dấu kết thúc, mô hình khác với chỉ dùng ký tự của từ.

Cần đọc đúng điều kiện trước khi áp dụng quy tắc “đi tới nút có count bằng 1”.

## 17. Chọn cách lưu cạnh theo bảng chữ cái

### 17.1. Mảng cố định

Với bảng nhỏ như 26 chữ:

- Tra cạnh \(O(1)\).
- Duyệt từ điển thuận tiện.
- Dữ liệu đơn giản.
- Tốn \(\sigma\) ô cho mọi nút, kể cả nút chỉ có một con.

Đây là lựa chọn của chương trình minh họa.

### 17.2. Cấu trúc thưa

Với bảng lớn nhưng mỗi nút có ít con, có thể dùng:

- Map có thứ tự: tra cạnh theo chi phí logarit của số con.
- Hash map: tra cứu trung bình nhanh, cần tính chi phí và bộ nhớ của từng bảng.
- Vector các cặp: đơn giản với số con rất nhỏ; cần quy tắc tìm kiếm hoặc duy trì thứ tự.

Một hash map ở mỗi nút có thể có chi phí quản lý lớn dù ít cạnh. Không kết luận cấu trúc thưa luôn ít bộ nhớ hơn mảng trước khi xét dữ liệu và cách cấp phát.

Nếu cần liệt kê theo thứ tự, hash map không tự cung cấp thứ tự đó. Có thể cần sắp xếp các nhãn cạnh hoặc dùng cấu trúc có thứ tự.

### 17.3. Nén bảng chữ cái

Nếu ký hiệu là số nguyên hoặc mã lớn, có thể nén thành chỉ số nhỏ. Tuy nhiên:

- Mọi từ và truy vấn phải dùng cùng ánh xạ.
- Ký hiệu mới trong truy vấn cần được nhận diện là không có cạnh, hoặc được ánh xạ theo quy tắc nhất quán.
- Nếu cần thứ tự từ điển gốc, ánh xạ phải bảo toàn thứ tự đó.

Một phép nén độc lập theo từng từ làm mất ý nghĩa dùng chung cạnh.

### 17.4. Trie nén đường

Một đường dài mà các nút trung gian chỉ có một con có thể được gộp thành một cạnh mang cả đoạn nhãn.

Cách này giảm số nút trong một số dữ liệu, nhưng thao tác phức tạp hơn:

- Chèn có thể phải tách một cạnh ở vị trí khác ký tự.
- Tiền tố truy vấn có thể kết thúc giữa nhãn cạnh.
- Điểm kết thúc từ cần được giữ đúng, không bị gộp mất.
- Xóa và ghép lại đường cần cập nhật cấu trúc cẩn thận.

Trie nén không chỉ là thay kiểu next trong chương trình. Nó là một cách biểu diễn khác, cần chứng minh và cài riêng.

Đối với bài cơ bản có tổng độ dài vừa bộ nhớ, trie mỗi cạnh một ký tự thường dễ kiểm tra hơn.

## 18. Trie và automaton: liên hệ nhưng không đồng nhất

Có thể nhìn trie như một máy trạng thái:

- Trạng thái đầu là gốc.
- Mỗi ký tự chọn một cạnh.
- Các nút có endCount > 0 là trạng thái chấp nhận.
- Thiếu cạnh nghĩa là không có từ nào tiếp tục đúng đường đã đọc.

Theo cách nhìn này, trie nhận biết các từ trong từ điển khi đọc từ đầu từ đó.

### 18.1. Tìm từ hoàn chỉnh khác tìm mọi mẫu trong văn bản

Nếu cần tìm các từ điển xuất hiện ở mọi vị trí trong một văn bản dài, trie thông thường chưa tự có cơ chế xử lý chồng lấn và quay về trạng thái phù hợp.

Ví dụ từ điển có `aab`, văn bản là `aaab`.

Nếu đang khớp aa mà gặp thêm a, một cách làm “thất bại thì về gốc và đọc tiếp” có thể bỏ mất lần aab bắt đầu ở vị trí 1.

Cần một cơ chế phù hợp để giữ phần hậu tố còn có thể là tiền tố mẫu. Automaton nhiều mẫu có thêm các liên kết phục vụ việc đó; chỉ xây cây trie chưa cung cấp chúng.

### 18.2. Trie làm nền cho các cấu trúc khác

Trie có thể là nền cho:

- Automaton tìm nhiều mẫu.
- Trie nhị phân trên biểu diễn bit.
- Cấu trúc tìm kiếm từ theo mẫu ràng buộc.
- Bài quy hoạch động trên trạng thái tiền tố.

Tuy nhiên, mỗi biến thể có thêm quy tắc chuyển, đại lượng lưu hoặc mục tiêu khác. Không mang trực tiếp ý nghĩa passCount của đa tập chữ thường sang mọi biến thể mà không xác định lại nó.

## 19. Khi trie phù hợp và khi có lựa chọn khác

| Nhu cầu chính | Cấu trúc đáng cân nhắc |
|---|---|
| Thêm, xóa, đếm từ và tiền tố | Trie có bộ đếm |
| Chỉ kiểm tra từ chính xác | Hash set/map hoặc cây có thứ tự |
| Từ điển tĩnh, truy vấn theo thứ tự và tiền tố | Mảng từ đã sắp xếp với tìm kiếm biên phù hợp |
| Liệt kê từ theo từng ký tự | Trie |
| Tìm nhiều mẫu ở mọi vị trí văn bản | Automaton nhiều mẫu xây từ trie |
| Bảng chữ cái rất lớn và dữ liệu thưa | Trie thưa hoặc cách lưu khác |

Hash set không cần lưu mọi tiền tố thành các nút, nhưng vẫn phải đọc các ký tự để tính hash của một từ mới. Không coi việc tra một chuỗi dài là \(O(1)\) theo độ dài chuỗi chỉ vì bảng băm có tra cứu trung bình hằng số sau khi đã có hash.

Mảng từ đã sắp xếp có thể có bộ nhớ gọn cho từ điển tĩnh, nhưng thêm/xóa động và các truy vấn lựa chọn theo tiền tố cần phân tích riêng.

Chọn trie khi cấu trúc tiền tố giúp trả đúng loại truy vấn trong giới hạn. Tên bài có chữ “từ điển” chưa tự quyết định phải dùng trie.


## 20. Những lỗi thường gặp

### 20.1. Có đường thì báo có từ

Đường app có thể tồn tại chỉ vì apple đã được thêm.

Tìm từ chính xác phải kiểm tra endCount, không chỉ đi được hết các ký tự.

Sau các lệnh xóa, ngay cả sự tồn tại của một tiền tố đang sống cũng cần kiểm tra passCount, vì đường vật lý có thể còn trong bộ nhớ.

### 20.2. Không đánh dấu từ kết thúc ở nút có con

Một từ không nhất thiết kết thúc ở lá.

Nếu chỉ dùng “nút không có con” để nhận diện từ, sẽ làm mất app khi apple cũng có mặt.

endCount độc lập với số lượng con.

### 20.3. Dùng cờ boolean cho đa tập

Một cờ chỉ phân biệt 0 và dương, không phân biệt một với hai bản sao.

Nếu thêm cat hai lần rồi xóa một lần, cat vẫn phải tồn tại. Chỉ đổi cờ về false sau một lệnh xóa sẽ sai.

Ngược lại, với tập từ không trùng, tăng passCount ở mọi lệnh thêm trùng sẽ làm số đếm tiền tố bị thừa.

### 20.4. Giảm bộ đếm trước khi biết từ có thật

Đi được một phần đường không chứng minh toàn bộ từ tồn tại.

Nếu giảm các nút đầu rồi gặp cạnh thiếu, lệnh xóa thất bại đã làm hỏng trie.

Cần kiểm tra nút cuối và endCount trước, hoặc có cơ chế hoàn tác đầy đủ. Cách duyệt kiểm tra rồi mới giảm đơn giản hơn.

### 20.5. Xóa cả nhánh khi chỉ xóa một từ

Xóa app không được làm mất apple.

Chỉ cắt nhánh khi nó không còn từ sống, và phải cập nhật liên kết/bộ nhớ theo một cơ chế được thiết kế rõ ràng. Chương trình cơ bản không cắt nhánh.

### 20.6. Quên cập nhật gốc

Nếu chỉ tăng passCount sau khi đi xuống con:

- countPrefix(rỗng) không còn bằng tổng số từ.
- Chèn từ rỗng không được tính đúng.
- Bất biến tại gốc sai.

Gốc là một nút có ý nghĩa, không chỉ là một vị trí bắt đầu bỏ qua khi đếm.

### 20.7. Không khởi tạo cạnh bằng -1

Vector hoặc mảng được khởi tạo 0 không tương đương “không có con” khi nút 0 là gốc.

Nếu giá trị 0 bị hiểu là một cạnh thật, chương trình có thể quay về gốc ngoài ý muốn.

Constructor Node phải thiết lập mọi next[c] về -1 hoặc dùng một quy ước khác được giữ nhất quán.

### 20.8. Giữ tham chiếu khi vector tăng

Một `int&` hoặc `Node&` trỏ tới phần tử vector có thể mất hiệu lực sau emplace_back.

Đọc chỉ số con bằng giá trị, thêm nút, rồi truy cập lại nodes[u] bằng chỉ số là cách tránh lỗi này.

Lỗi có thể chỉ xuất hiện khi số nút vượt một ngưỡng dung lượng, nên vài ca nhỏ chạy đúng chưa loại được nó.

### 20.9. Truy cập bảng cạnh ngoài miền

`ch - 'a'` chỉ hợp lệ cho miền chữ thường đã quy định.

Nếu đề cho chữ hoa, dấu cách hoặc byte lớn, phải đổi ánh xạ. Không sửa bằng cách lấy mã modulo 26, vì các ký tự khác nhau sẽ bị gộp thành cùng một cạnh.

### 20.10. Chặn số nút theo từ đang còn thay vì lịch sử

Một trie không thu hồi nút vẫn giữ các nhánh đã tạo.

Nếu đề cho chèn nhiều từ khác nhau rồi xóa ngay, từ điển hiện tại có thể rất nhỏ nhưng số nút đã cấp phát vẫn lớn.

Cận cấp phát phải dựa trên tổng độ dài các lần chèn có thể tạo nút, hoặc phải có cơ chế tái sử dụng được tính riêng.

## 21. Bộ ca kiểm thử theo bất biến

### 21.1. Từ điển rỗng

Ngay sau khởi tạo:

\[
\operatorname{countExact}(\varepsilon)=0,
\]

\[
\operatorname{countPrefix}(\varepsilon)=0.
\]

Mọi truy vấn từ không rỗng đều trả 0. Xóa một từ bất kỳ, kể cả rỗng, phải thất bại và không đổi trạng thái.

### 21.2. Từ là tiền tố của từ khác

Thực hiện:

~~~text
ADD app
ADD apple
COUNT app
PREFIX app
ERASE app
COUNT app
PREFIX app
COUNT apple
~~~

Các kết quả truy vấn/xóa theo thứ tự:

~~~text
1
2
1
0
1
1
~~~

Sau xóa app, apple vẫn còn và prefix app vẫn có một từ.

### 21.3. Từ trùng và xóa nhiều lần

~~~text
ADD cat
ADD cat
ERASE cat
COUNT cat
ERASE cat
COUNT cat
ERASE cat
PREFIX c
~~~

Kết quả:

~~~text
1
1
1
0
0
0
~~~

Lần xóa thứ ba thất bại, không làm số đếm âm.

Nếu đường c-a-t vẫn còn sau khi xóa hết, đó là hành vi được thiết kế. countExact và countPrefix bằng 0 mới là trạng thái logic cần kiểm tra.

### 21.4. Xóa một tiền tố chưa từng là từ

~~~text
ADD apple
ERASE app
COUNT apple
PREFIX app
~~~

Kết quả:

~~~text
0
1
1
~~~

Đường app tồn tại nhưng không đủ điều kiện xóa.

### 21.5. Từ rỗng

Thêm hai bản sao từ rỗng và một từ a:

\[
\operatorname{countExact}(\varepsilon)=2,
\]

\[
\operatorname{countPrefix}(\varepsilon)=3,
\]

\[
\operatorname{countPrefix}(\text{a})=1.
\]

Xóa một bản sao rỗng:

- endCount[root] về 1.
- passCount[root] về 2.
- Bộ đếm tại a không đổi.

Xóa tiếp a:

- Gốc có passCount = endCount = 1.
- Nút a có passCount = endCount = 0.
- Từ điển chỉ còn một bản sao rỗng.

### 21.6. Tạo lại từ sau khi nhánh về 0

Thêm a, xóa a, rồi thêm a lần nữa.

Cách cài giữ nút phải tái dùng đường a đã có, tăng các bộ đếm từ 0 lên 1 và trả kết quả như một lần chèn bình thường.

Không cần tạo nút a mới chỉ vì passCount cũ bằng 0.

### 21.7. Nhiều nhánh và chuỗi dài

Thử:

- Nhiều từ có tiền tố chung rất dài rồi khác ký tự cuối.
- Các từ bắt đầu bằng đủ 26 chữ.
- Một từ có độ dài gần tổng giới hạn.
- Nhiều từ khác nhau được thêm rồi xóa.
- Tất cả thao tác có tham số rỗng.
- Q bằng 0.

Các ca này kiểm tra cấu trúc phân nhánh, cận bộ nhớ, parser và việc không dùng đệ quy trong thao tác chính.

## 22. Đối chứng bằng một mô hình đơn giản

Trên dữ liệu nhỏ, có thể dùng một map từ chuỗi sang số bản sao.

- ADD s: tăng frequency[s].
- ERASE s: chỉ giảm khi số bản sao dương.
- COUNT s: đọc số bản sao.
- PREFIX p: duyệt mọi khóa đang có, cộng số bản sao nếu khóa bắt đầu bằng p.

Hàm đối chứng tiền tố có thể viết:

~~~cpp
long long slowPrefixCount(
    const map<string, int>& frequency,
    const string& prefix
) {
    long long answer = 0;

    for (const auto& item : frequency) {
        const string& word = item.first;
        int copies = item.second;

        if (copies == 0 || word.size() < prefix.size()) {
            continue;
        }

        if (word.compare(0, prefix.size(), prefix) == 0) {
            answer += copies;
        }
    }

    return answer;
}
~~~

Đoạn này cần `<map>`, `<string>` và các tên chuẩn phù hợp trong một chương trình kiểm tra riêng.

Với prefix rỗng, `compare` trên đoạn đầu dài 0 bằng nhau cho mọi từ, nên tổng bao gồm cả từ rỗng.

### 22.1. Vì sao mô hình chậm hữu ích?

Nó không dùng cùng cấu trúc nút và bộ đếm theo đường, nên giúp phát hiện:

- Giảm sai một bộ đếm khi xóa.
- Nhầm endCount với passCount.
- Xử lý trùng sai.
- Quên từ rỗng.
- Đếm nhánh chết như nhánh sống.

Không dùng mô hình duyệt mọi từ làm lời giải chính khi Q và kích thước từ điển lớn.

### 22.2. Quy trình sinh ca nhỏ

Có thể tự kiểm tra bằng các chuỗi ngắn trên bảng chữ cái `a,b`, cho phép độ dài 0 đến 5.

Sinh một chuỗi thao tác gồm thêm, xóa, đếm và truy vấn tiền tố. Sau mỗi thao tác:

1. So kết quả truy vấn/xóa giữa trie và mô hình map.
2. So tổng số bản sao với passCount của gốc.
3. Nếu đang kiểm tra nội bộ, xác nhận mọi bộ đếm không âm.
4. Kiểm tra bất biến passCount bằng endCount cộng các con.
5. Giữ lại chuỗi thao tác đầu tiên gây khác biệt.

Khi lỗi xuất hiện sau nhiều thao tác, thử bỏ bớt những thao tác không cần thiết để thu được ví dụ ngắn như “thêm một từ, xóa tiền tố chưa tồn tại”.

### 22.3. Các quan hệ có thể kiểm tra

- Thêm rồi xóa một bản sao cùng từ khôi phục trạng thái logic trước đó.
- Xóa một từ không tồn tại không làm thay đổi bất kỳ kết quả truy vấn nào.
- Đổi thứ tự các lệnh chèn không làm thay đổi đa tập cuối.
- Chèn một từ s chỉ tăng countPrefix(p) khi p là tiền tố của s.
- Luôn có \(\operatorname{countExact}(s)\le\operatorname{countPrefix}(s)\).
- Nếu p là tiền tố của q, luôn có:

\[
\operatorname{countPrefix}(p)
\ge
\operatorname{countPrefix}(q).
\]

Đây là các tính chất logic. Số nút vật lý có thể khác giữa các lịch sử thao tác nếu có cơ chế cắt/tái dùng nút, nhưng câu trả lời cho cùng đa tập phải giống nhau.

## 23. Đọc phản hồi của hệ thống chấm

### 23.1. Wrong Answer

Nếu chỉ sai với từ trùng, kiểm tra đang dùng tập hay đa tập.

Nếu từ ngắn là tiền tố của từ dài bị báo có hoặc bị xóa nhầm, kiểm tra endCount tại nút cuối.

Nếu sai sau thao tác xóa, kiểm tra:

- Có kiểm tra tồn tại trước khi giảm không?
- Có giảm gốc không?
- Có giảm đúng một lần trên mọi nút đường đi không?
- Có dùng sự tồn tại của cạnh thay cho bộ đếm sống không?

Nếu sai với từ rỗng, kiểm tra parser và hai bộ đếm tại gốc.

### 23.2. Runtime Error

Các nguyên nhân thường gặp:

- Chỉ số ký tự ngoài 0 đến 25.
- Dùng -1 như chỉ số nút.
- Mảng nút tĩnh bị cấp thiếu.
- Tham chiếu mất hiệu lực khi vector tăng.
- DFS đệ quy sâu khi bổ sung liệt kê.
- Định dạng đọc làm tên lệnh hoặc từ bị sai.

Một đường đã được kiểm tra tồn tại không tự an toàn nếu giữa hai lượt duyệt có thao tác khác thay đổi cấu trúc. Chương trình minh họa xử lý tuần tự và không có thay đổi chen giữa kiểm tra với giảm đếm.

### 23.3. Time Limit Exceeded

Kiểm tra có đang:

- Quét toàn bộ cây con chỉ để đếm tiền tố, dù có thể lưu passCount.
- Duyệt toàn từ điển khi tìm một từ.
- Tạo quá nhiều bản sao chuỗi ở mỗi mức.
- Dùng cấu trúc cạnh có chi phí cao hơn dự kiến.
- Liệt kê quá nhiều kết quả mà đề không thực sự yêu cầu.

Tính cả tổng độ dài các tham số. Với một triệu lệnh có từ rất dài, số lệnh đơn thuần chưa mô tả chi phí đầu vào.

### 23.4. Memory Limit Exceeded

Ước lượng:

\[
V\times\text{kích thước một nút}.
\]

Cộng thêm dung lượng vector thực tế, các chuỗi đang giữ, bộ đệm và cấu trúc phụ.

Nếu vượt giới hạn, cân nhắc:

- Bảng cạnh nhỏ đúng miền dữ liệu.
- Cách lưu cạnh thưa.
- Không giữ toàn bộ lệnh khi không cần.
- Bảng nút được reserve theo một cận hợp lý.
- Một cấu trúc khác nếu truy vấn không thật sự cần trie.

Đổi int sang kiểu nhỏ hơn chỉ hợp lệ khi miền chỉ số và bộ đếm được chứng minh vừa kiểu đó. Không đánh đổi tính đúng để tiết kiệm vài byte mà bỏ qua giới hạn.

## 24. Bài tập tự thực hành

### 24.1. Đề bài

**Bài 1 — Dựng cây và đếm.**

Chèn lần lượt:

~~~text
to
tea
ten
in
inn
tea
~~~

1. Có bao nhiêu bản sao và bao nhiêu từ phân biệt?
2. Có bao nhiêu nút kể cả gốc?
3. Tính countExact(tea), countPrefix(te), countPrefix(t), countPrefix(i).
4. Nút te có endCount bằng bao nhiêu?

**Bài 2 — Xóa và nhánh còn sống.**

Chèn app, apple, app. Sau đó xóa app ba lần.

1. Kết quả thành công/thất bại của ba lần là gì?
2. Sau mỗi lần xóa, countExact(app) và countPrefix(app) bằng bao nhiêu?
3. Nếu tiếp tục xóa apple, đường app còn tồn tại vật lý trong chương trình không?
4. Khi đó có từ nào bắt đầu bằng app không?

**Bài 3 — Gốc và từ rỗng.**

Chèn hai bản sao từ rỗng và một từ a. Xóa một bản sao rỗng rồi xóa a.

1. Hai bộ đếm của gốc thay đổi thế nào?
2. Cuối cùng countExact(rỗng) và countPrefix(rỗng) bằng bao nhiêu?
3. Tại sao không thể dùng một cờ đánh dấu gốc thay cả hai bộ đếm?

**Bài 4 — Chọn phần tử thứ k.**

Đa tập có:

~~~text
rỗng
a
a
ab
b
~~~

Liệt kê năm bản sao theo thứ tự từ điển. Trong thuật toán chọn từ thứ k, tại sao phải xử lý endCount trước các cây con?

**Bài 5 — Sửa mô hình tập.**

Một đề nói các lệnh ADD cùng một từ không tạo bản sao mới. Tác giả dùng nguyên hàm insert đa tập cho mọi lệnh.

1. Một ca ngắn nào cho kết quả PREFIX sai?
2. Nêu cách sửa quy tắc chèn.
3. Nếu còn cần cả số bản sao lẫn số từ phân biệt, cần cập nhật bộ đếm phân biệt vào lúc nào?

**Bài 6 — Đường đi chưa đủ.**

Trie đã tạo đường `code` do từng chèn code, sau đó code đã được xóa hết.

Đánh giá:

1. findNode(code) trả được một nút nghĩa là code vẫn có trong từ điển.
2. countPrefix(co) phải bằng 0 nếu không còn từ khác trong nhánh.
3. Chèn code lại bắt buộc tạo bốn nút mới.
4. Số nút giữ trong bộ nhớ có thể lớn hơn số tiền tố của các từ hiện còn.

### 24.2. Gợi ý

- Bài 1: tea trùng dùng lại cùng đường, không tạo nút mới.
- Bài 2: app có thể hết endCount trong khi cây con vẫn chứa apple.
- Bài 3: từ rỗng chỉ tác động gốc.
- Bài 4: một từ đứng trước mọi mở rộng dài hơn của chính nó.
- Bài 5: chỉ chuyển từ “chưa có” sang “có” mới tăng số từ phân biệt.
- Bài 6: phân biệt cấu trúc vật lý với số từ logic.

### 24.3. Lời giải đối chiếu

**Bài 1.**

Có 6 bản sao và 5 từ phân biệt.

Các nút là:

~~~text
gốc
t
to
te
tea
ten
i
in
inn
~~~

Tổng cộng 9 nút.

Các số đếm:

\[
\operatorname{countExact}(\text{tea})=2,
\]

\[
\operatorname{countPrefix}(\text{te})=3,
\]

\[
\operatorname{countPrefix}(\text{t})=4,
\]

\[
\operatorname{countPrefix}(\text{i})=2.
\]

Nút te có endCount bằng 0 vì te chưa được thêm như một từ.

**Bài 2.**

Ba lần xóa app cho kết quả:

~~~text
thành công
thành công
thất bại
~~~

| Thời điểm | countExact(app) | countPrefix(app) |
|---|---:|---:|
| Trước xóa | 2 | 3 |
| Sau xóa lần 1 | 1 | 2 |
| Sau xóa lần 2 | 0 | 1 |
| Sau xóa lần 3 | 0 | 1 |

Xóa apple sau đó làm countPrefix(app) về 0.

Trong chương trình giữ nút, đường app vẫn tồn tại vật lý, nhưng không còn từ nào bắt đầu bằng app.

**Bài 3.**

Sau hai lần chèn rỗng và chèn a:

\[
\operatorname{passCount}(\text{root})=3,\qquad
\operatorname{endCount}(\text{root})=2.
\]

Sau xóa một bản sao rỗng:

\[
\operatorname{passCount}=2,\qquad
\operatorname{endCount}=1.
\]

Sau xóa a:

\[
\operatorname{passCount}=1,\qquad
\operatorname{endCount}=1.
\]

Cuối cùng cả countExact(rỗng) và countPrefix(rỗng) bằng 1.

Cờ boolean chỉ cho biết có từ rỗng hay không; nó không lưu số bản sao rỗng hoặc tổng số bản sao của từ điển.

**Bài 4.**

Thứ tự là:

~~~text
1: rỗng
2: a
3: a
4: ab
5: b
~~~

endCount phải được xét trước con vì từ hiện tại ngắn hơn và đứng trước những từ lấy nó làm tiền tố. Hai bản sao a chiếm hai thứ hạng liên tiếp.

**Bài 5.**

Ca ngắn:

~~~text
ADD cat
ADD cat
PREFIX ca
~~~

Đề tập yêu cầu kết quả 1, nhưng chèn đa tập cho kết quả 2.

Có thể kiểm tra countExact(cat) trước và chỉ chèn nếu bằng 0. Nếu viết lại nội bộ, cũng phải chỉ tăng passCount khi từ mới thật sự trở thành một phần tử của tập.

Bộ đếm từ phân biệt tăng khi endCount chuyển 0 lên 1, giảm khi chuyển 1 về 0. Các thay đổi giữa các giá trị dương không đổi số từ phân biệt.

**Bài 6.**

1. **Sai.** Nút vật lý có thể là dấu vết của lịch sử chèn.
2. **Đúng.** Không có bản sao sống trong nhánh thì passCount bằng 0.
3. **Sai.** Có thể dùng lại các nút còn giữ và tăng đếm.
4. **Đúng.** Chương trình không thu hồi nút sau xóa.

## 25. Quy trình dùng trie trong bài thi

1. Xác định tập hay đa tập, cùng quy tắc thêm trùng và xóa.
2. Chốt bảng chữ cái, cách đọc từ rỗng và giới hạn tổng độ dài.
3. Định nghĩa rõ dữ liệu ở mỗi nút: cạnh, kết thúc và số từ theo tiền tố.
4. Dùng gốc nhất quán cho tiền tố rỗng và từ rỗng.
5. Chèn bằng cách tăng đúng các tiền tố và nút kết thúc.
6. Tìm chính xác bằng endCount; đếm tiền tố bằng passCount.
7. Xóa chỉ sau khi xác nhận có một bản sao cần xóa.
8. Tính bộ nhớ theo số nút và cách lưu cạnh, kể cả lịch sử nếu giữ nút.
9. Tránh tham chiếu bị mất hiệu lực khi vector cấp phát lại.
10. Thử từ trùng, từ là tiền tố của từ khác, xóa thất bại và từ rỗng.

Hai đại lượng cốt lõi có vai trò riêng:

\[
\boxed{\operatorname{endCount}(s)=\text{số bản sao bằng đúng }s}
\]

và:

\[
\boxed{\operatorname{passCount}(p)=\text{số bản sao có tiền tố }p}.
\]

Khi giữ được ý nghĩa đó qua mọi thao tác, trie trở thành một cấu trúc từ điển dễ mở rộng cho các truy vấn tiền tố, liệt kê và lựa chọn theo thứ tự.
