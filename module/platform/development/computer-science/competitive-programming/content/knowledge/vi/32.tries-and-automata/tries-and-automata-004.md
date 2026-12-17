# Xây dựng Aho-Corasick cho nhiều mẫu

Nếu có P mẫu và một văn bản dài N, chạy một thuật toán tìm mẫu riêng P lần có thể tốn tổng thời gian theo P*N, dù từng lần tìm đã tuyến tính. Aho–Corasick gộp các mẫu vào một trie và bổ sung liên kết thất bại để quét văn bản một lần.

Sau mỗi kí tự, automaton giữ lại phần hậu tố hữu ích nhất của đoạn văn bản đã đọc. Từ trạng thái đó, ta biết các mẫu nào vừa kết thúc hoặc có thể tổng hợp số lần xuất hiện của từng mẫu sau khi quét xong.

Bài học xây dựng automaton trên bảng chữ a-z, dùng bảng chuyển đầy đủ và BFS. Bài toán hoàn chỉnh yêu cầu đếm mỗi mẫu xuất hiện bao nhiêu lần, cho phép chồng lấn và có thể có các mẫu đầu vào trùng nhau. Cách cộng dồn ngược theo failure link giúp giải bài đếm mà không cần liệt kê từng cặp mẫu–vị trí xuất hiện.

## 1. Từ nhiều lần tìm riêng đến một trie chung

Gọi L là tổng độ dài các mẫu. Trie lưu tất cả các tiền tố của chúng, dùng chung những tiền tố giống nhau. Mỗi nút v đại diện chuỗi nhãn trên đường từ gốc tới v, kí hiệu str(v).

- Gốc đại diện chuỗi rỗng.
- Cạnh mang một kí tự.
- Độ sâu của nút bằng |str(v)|.
- Một mẫu kết thúc ở nút tương ứng với toàn bộ mẫu đó.

Số nút V không vượt L+1. Có thể nhỏ hơn nhiều khi các mẫu dùng chung tiền tố hoặc có nhiều mẫu giống nhau.

Ví dụ với các mẫu `he`, `she`, `his`, `hers`, trie có các đường:

```text
(root)
├── h
│   ├── e    [he]
│   │   └── r
│   │       └── s    [hers]
│   └── i
│       └── s        [his]
└── s
    └── h
        └── e        [she]
```

Dấu trong ngoặc vuông biểu thị nút kết thúc một mẫu. Một nút vừa có thể là điểm kết thúc mẫu, vừa có các con: nút `he` vẫn có đường đi tiếp để tạo `hers`.

### Trie thuần còn thiếu gì?

Giả sử đã đọc `she` rồi kí tự tiếp theo là `r`. Nút `she` không có cạnh r. Nếu quay hẳn về gốc và bỏ mọi thông tin đã đọc, ta mất hậu tố `he`, trong khi `he` có thể đi tiếp bằng r thành tiền tố `her` của mẫu `hers`.

Cần một cách tìm tiền tố mẫu khác vẫn khớp với phần cuối văn bản hiện tại. Failure link mô tả chính phần thông tin ấy.

## 2. Ý nghĩa trạng thái khi quét văn bản

Sau khi đọc một tiền tố của văn bản, trạng thái hiện tại v đại diện:

> Hậu tố dài nhất của phần văn bản đã đọc mà đồng thời là tiền tố của ít nhất một mẫu trong trie.

Hậu tố này có thể không phải một mẫu hoàn chỉnh. Ví dụ `her` chưa là một mẫu trong bộ trên nhưng vẫn hữu ích vì có thể đọc thêm s để tạo `hers`.

Nếu không có hậu tố không rỗng nào là tiền tố mẫu, trạng thái là gốc. Khi đó automaton vẫn tiếp tục đọc kí tự sau; không cần bắt đầu lại một lượt quét khác.

### Trạng thái không phải một vị trí bắt đầu duy nhất

Cùng một mẫu có thể xuất hiện ở nhiều vị trí văn bản. Cùng một trạng thái cũng có thể được ghé nhiều lần. Nút của automaton mô tả nội dung hậu tố, không gắn cố định với một chỉ số trong văn bản.

Một trạng thái dài nhất cũng không có nghĩa chỉ một mẫu được kết thúc. Khi đọc xong `she`, cả mẫu `she` và hậu tố `he` đều kết thúc tại cùng kí tự e.

Đây là hai loại dùng chung khác nhau:

- Trie gộp các **tiền tố** giống nhau giữa các mẫu.
- Failure link giúp tìm những **hậu tố** hiện tại đồng thời là tiền tố mẫu.

## 3. Failure link là gì?

Với nút v khác gốc, link[v] trỏ tới nút u sao cho str(u) là hậu tố **thực sự ngắn hơn** dài nhất của str(v), đồng thời có mặt như một tiền tố trong trie.

Quy ước link[root]=root để công thức chuyển trạng thái ở gốc dễ xử lý. Với mọi nút khác gốc:

\[
\operatorname{depth}(link[v])<\operatorname{depth}(v).
\]

Hậu tố được giữ không nhất thiết là một mẫu hoàn chỉnh. Điều kiện là có nút tương ứng trong trie.

Một số liên kết trong ví dụ:

| Nút v | Link[v] | Lý do |
|---|---|---|
| `h` | Gốc | Không có hậu tố không rỗng ngắn hơn |
| `s` | Gốc | Tương tự |
| `sh` | `h` | H là hậu tố và là tiền tố mẫu |
| `she` | `he` | He là hậu tố dài nhất có trong trie |
| `her` | Gốc | Các hậu tố r,er không là tiền tố mẫu |
| `hers` | `s` | S là hậu tố có trong trie dù chưa là mẫu hoàn chỉnh |

Không đặt link[v] bằng cha trie của v chỉ vì hai nút kề nhau. Cha trie bỏ kí tự cuối, trong khi failure link giữ một hậu tố, tức bỏ một số kí tự **đầu** của chuỗi đang xét.

### Chuỗi failure link chứa các khớp ngắn hơn

Bắt đầu ở v rồi đi link[v], link[link[v]],... sẽ gặp các hậu tố hữu ích có độ dài giảm dần. Nếu một mẫu kết thúc tại vị trí văn bản hiện tại, nút kết thúc mẫu đó nằm trên chuỗi này, kể cả chính v.

Với trạng thái `she`, chuỗi liên kết chứa `she` rồi `he` rồi gốc. Vì thế có hai mẫu kết thúc cùng lúc. Chỉ kiểm tra cờ kết thúc ở trạng thái dài nhất sẽ bỏ sót `he`.

Không cần coi failure link là một thao tác quay lùi con trỏ đọc văn bản. Nó thay đổi phần hậu tố đang giữ; kí tự văn bản đã đọc không bị đọc lại từ đầu.

## 4. Hàm chuyển và cách hoàn thiện bảng cạnh

Gọi go[v][c] là trạng thái sau khi đang ở v và đọc thêm kí tự c. Có thể mô tả:

- Nếu có cạnh trie từ v bằng c, đi theo cạnh đó.
- Nếu không và v khác gốc, thử chuyển từ link[v] bằng c.
- Nếu đã ở gốc mà không có cạnh c, ở lại gốc.

Trong bài này dùng bảng chuyển đầy đủ cho 26 kí tự. Sau khi dựng xong, mỗi go[v][c] đã được tính sẵn, nên quét văn bản chỉ cần một lần truy cập bảng cho mỗi kí tự.

### Xử lý gốc trước

Với từng kí tự c:

- Nếu gốc có cạnh thật tới u, đặt link[u]=root và đưa u vào hàng đợi BFS.
- Nếu gốc chưa có cạnh c, đặt go[root][c]=root.

Các con thật của gốc luôn có failure link về gốc. Không lấy công thức tổng quát một cách thiếu cẩn thận để tạo link của chúng về chính chúng.

### Xử lý một nút v bằng BFS

Khi lấy v ra, link[v] và các chuyển trạng thái cần dùng từ nút đó đã được chuẩn bị.

Với từng kí tự c:

1. Nếu có cạnh trie thật v --c--> u, đặt:

\[
link[u]=go[link[v]][c].
\]

   Sau đó đưa u vào BFS.

2. Nếu không có cạnh thật, đặt:

\[
go[v][c]=go[link[v]][c].
\]

Công thức giữ hậu tố hữu ích dài nhất sau khi bỏ phần không thể tiếp tục. BFS bảo đảm xử lý theo độ sâu trie tăng dần, còn mọi failure link đều đi tới một nút có độ sâu nhỏ hơn.

Để tính link của một con u, chỉ cần bảng go của link[v], vốn ở tầng thấp hơn v. Nút đích của liên kết có thể chưa được lấy ra khỏi BFS; ở bước này ta chỉ cần chỉ số của nút đích, không cần bảng chuyển của nó.

### Phân biệt cạnh trie gốc và cạnh chuyển được bổ sung

Có thể dùng cùng mảng next để lưu cạnh trie trước khi build và bảng go sau khi build. Khi một mục -1 được thay bằng một chuyển dự phòng, nó không còn là cạnh trie thật.

Vì thế vòng BFS chỉ đưa vào hàng đợi những cạnh thật được tìm thấy khi xử lý nút, không đưa lại các chuyển dự phòng. Mã hoàn chỉnh thực hiện xây trie trước, rồi build đúng một lần theo hợp đồng đó.

Sau khi bảng được điền đầy, không chèn mẫu mới trực tiếp như đang có một trie thuần. Các liên kết và chuyển trạng thái phụ thuộc bộ mẫu; cần một thiết kế khác hoặc dựng lại từ dữ liệu gốc nếu bộ mẫu thay đổi.

## 5. Quét văn bản và nhận diện mọi mẫu kết thúc

Khởi tạo state=root. Với mỗi kí tự c của văn bản:

```text
state = go[state][c]
```

Bất biến trạng thái tiếp tục giữ: str(state) là hậu tố dài nhất của phần văn bản đã đọc có mặt như một tiền tố mẫu.

Một mẫu kết thúc ở nút t xuất hiện tại kí tự hiện tại khi và chỉ khi t nằm trên chuỗi failure link từ state, kể cả state. Mẫu có thể dùng chung kí tự với lần xuất hiện trước; không đặt state về gốc sau khi nhận một mẫu.

### Ví dụ quét `ushers`

Với các mẫu `he`, `she`, `his`, `hers`:

| Kí tự vừa đọc | Trạng thái | Mẫu kết thúc tại đây |
|---|---|---|
| u | Gốc | Không có |
| s | `s` | Không có |
| h | `sh` | Không có |
| e | `she` | She và he |
| r | `her` | Không có |
| s | `hers` | Hers |

Khi đọc r sau `she`, chuyển dự phòng sử dụng hậu tố `he` để đi tiếp thành `her`. Khi đọc e, không chỉ nhận mẫu `she`; failure link tới `he` cho một mẫu khác cùng kết thúc.

Các vị trí theo chỉ số từ 0:

- `she` chiếm [1,4).
- `he` chiếm [2,4).
- `hers` chiếm [2,6).
- `his` không xuất hiện.

Nếu cần xuất từng vị trí, một mẫu dài m kết thúc tại chỉ số i có vị trí bắt đầu i-m+1. Nếu chỉ cần số lần, không nhất thiết phải tạo tất cả các cặp mẫu–vị trí ấy.

## 6. Đếm từng mẫu bằng cộng dồn ngược failure link

Một cách trực tiếp là sau mỗi kí tự đi toàn bộ failure chain để tăng số lần cho các mẫu kết thúc. Với chuỗi nhiều lặp, chuỗi liên kết có thể dài và tổng chi phí lớn, kể cả khi đầu ra chỉ gồm một số cho mỗi mẫu.

Thay vào đó, tách quét văn bản khỏi việc phân phối số đếm.

### Bước 1: chỉ tăng số lượt ghé trạng thái dài nhất

Tạo visit[v]=0. Sau mỗi kí tự, chuyển state rồi thực hiện:

```text
visit[state] tăng 1
```

Ở bước này, visit chưa phải số lần xuất hiện của str(v) ở mọi nơi. Một lần khớp ngắn hơn có thể đang nằm trên failure chain của một trạng thái dài hơn vừa được ghé.

Ví dụ khi đọc e của `she`, ta tăng visit tại `she`, chưa tăng trực tiếp cho `he`.

### Bước 2: cộng từ trạng thái sâu về failure link

Lưu thứ tự BFS lúc build. Duyệt ngược thứ tự đó, bỏ gốc, và cộng:

\[
visit[link[v]]\mathrel{+}=visit[v].
\]

Mọi link đi đến độ sâu nhỏ hơn, nên các phần đóng góp từ những nút sâu hơn đã được tổng hợp trước khi nút nông hơn chuyển tiếp chúng.

Trong ví dụ, số lượt tại `she` được cộng sang `he`. Vì vậy nút `he` nhận cả những lần mà nó là trạng thái dài nhất và những lần nó khớp như một hậu tố của trạng thái dài hơn.

### Bước 3: lấy kết quả tại nút kết thúc mẫu

Khi thêm mẫu thứ j, lưu terminal[j] là nút kết thúc của nó. Sau cộng dồn:

\[
answer[j]=visit[terminal[j]].
\]

Nếu hai mẫu đầu vào trùng nội dung, chúng có cùng terminal và cùng số lần xuất hiện. Vẫn in một đáp án cho mỗi chỉ số mẫu theo yêu cầu đầu ra; không cần nhân số lần của một mẫu chỉ vì nó được nhập nhiều lần.

### Nhìn dưới dạng cây failure

Nối cạnh từ link[v] tới v với mọi v khác gốc. Đây là một cây có gốc là root, vì độ sâu giảm khi đi theo link và cuối cùng về gốc.

Một mẫu tại t kết thúc ở một vị trí văn bản khi trạng thái dài nhất lúc đó nằm trong cây con của t trên cây failure. Cộng dồn ngược chính là tính tổng số lượt ghé trong cây con này.

Cây failure khác cây trie. Trong thao tác cộng dồn, phải dùng link[v], không dùng cha trên đường kí tự của mẫu.
## 7. Bài toán hoàn chỉnh: đếm mỗi mẫu trong một văn bản

Cho P chuỗi mẫu không rỗng và một văn bản T không rỗng. Tất cả chỉ chứa các chữ thường a-z. Với mỗi mẫu theo thứ tự nhập, hãy in số lần mẫu xuất hiện liên tiếp trong T.

Các lần chồng lấn đều được tính. Nếu cùng một nội dung mẫu được nhập nhiều lần, in kết quả riêng cho mỗi lần nhập; các dòng tương ứng sẽ có cùng số đếm.

Ràng buộc:

\[
1\le P\le200000,
\qquad L=\sum_{j=1}^{P}|pattern_j|\le10^6,
\]

\[
1\le |T|\le10^6.
\]

Ngân sách bộ nhớ minh họa là 256 MiB. Một mẫu có thể dài hơn văn bản, khi đó số lần xuất hiện của mẫu ấy bằng 0.

### Dữ liệu vào

Dòng đầu chứa P. P dòng tiếp theo chứa các mẫu. Dòng cuối chứa T. Không có khoảng trắng bên trong các chuỗi.

### Dữ liệu ra

In P dòng. Dòng thứ j chứa số lần xuất hiện của mẫu thứ j trong T.

### Ví dụ 1

Dữ liệu vào:

```text
5
he
she
his
hers
he
ushers
```

Kết quả:

```text
1
1
0
1
1
```

Hai mẫu `he` dùng cùng nút kết thúc nhưng vẫn có hai dòng kết quả. Mỗi dòng bằng 1, không phải 2: việc nhập trùng không làm văn bản có thêm một lần xuất hiện của nội dung đó.

### Ví dụ 2: các lần chồng lấn

Dữ liệu vào:

```text
3
a
aa
aaa
aaaa
```

Kết quả:

```text
4
3
2
```

Mẫu `aa` bắt đầu ở các vị trí 0,1,2; mẫu `aaa` bắt đầu ở 0,1. Không bỏ các lần bắt đầu nằm trong lần khớp trước.

## 8. Cài đặt C++17 đầy đủ

Mảng next ban đầu là cạnh trie, sau build là bảng chuyển đầy đủ. Cấu trúc có ba giai đoạn: thêm hết mẫu, build một lần, rồi quét văn bản. Các assert ghi rõ hợp đồng sử dụng này.

```cpp
#include <array>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class AhoCorasick {
private:
    static constexpr int ALPHABET = 26;

    struct Node {
        array<int, ALPHABET> next;
        int link;

        Node() : link(0) {
            next.fill(-1);
        }
    };

    vector<Node> nodes;
    vector<int> bfsOrder;
    bool built = false;

public:
    explicit AhoCorasick(size_t totalPatternLength) {
        nodes.reserve(totalPatternLength + 1);
        nodes.emplace_back();  // Goc co chi so 0.
    }

    int addPattern(const string& pattern) {
        assert(!built);
        int current = 0;

        for (char ch : pattern) {
            int c = ch - 'a';
            int nextState = nodes[current].next[c];
            if (nextState == -1) {
                nextState = static_cast<int>(nodes.size());
                nodes[current].next[c] = nextState;
                nodes.emplace_back();
            }
            current = nextState;
        }
        return current;
    }

    void build() {
        assert(!built);
        bfsOrder.clear();
        bfsOrder.reserve(nodes.size());
        bfsOrder.push_back(0);

        for (int c = 0; c < ALPHABET; ++c) {
            int child = nodes[0].next[c];
            if (child == -1) {
                nodes[0].next[c] = 0;
            } else {
                nodes[child].link = 0;
                bfsOrder.push_back(child);
            }
        }

        // bfsOrder dong thoi lam hang doi, khong can queue rieng.
        for (size_t head = 1; head < bfsOrder.size(); ++head) {
            int v = bfsOrder[head];
            int failure = nodes[v].link;

            for (int c = 0; c < ALPHABET; ++c) {
                int child = nodes[v].next[c];
                if (child == -1) {
                    nodes[v].next[c] = nodes[failure].next[c];
                } else {
                    nodes[child].link = nodes[failure].next[c];
                    bfsOrder.push_back(child);
                }
            }
        }
        built = true;
    }

    vector<long long> countOccurrences(const string& text) const {
        assert(built);
        vector<long long> visit(nodes.size(), 0);
        int state = 0;

        for (char ch : text) {
            int c = ch - 'a';
            state = nodes[state].next[c];
            ++visit[state];
        }

        // Bo goc: link[0] = 0, khong cong goc vao chinh no.
        for (int i = static_cast<int>(bfsOrder.size()) - 1; i > 0; --i) {
            int v = bfsOrder[i];
            visit[nodes[v].link] += visit[v];
        }
        return visit;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int patternCount;
    if (!(cin >> patternCount)) {
        return 0;
    }

    vector<string> patterns(patternCount);
    size_t totalLength = 0;
    for (string& pattern : patterns) {
        cin >> pattern;
        totalLength += pattern.size();
    }

    AhoCorasick automaton(totalLength);
    vector<int> terminal(patternCount);
    for (int i = 0; i < patternCount; ++i) {
        terminal[i] = automaton.addPattern(patterns[i]);
    }
    automaton.build();

    string text;
    cin >> text;
    vector<long long> occurrences = automaton.countOccurrences(text);

    for (int i = 0; i < patternCount; ++i) {
        cout << occurrences[terminal[i]] << '\n';
    }
    return 0;
}
```

### Vì sao không cần cờ terminal trong mỗi nút ở lời giải này?

Automaton vẫn phải lưu nút kết thúc của từng mẫu, nhưng mục tiêu chỉ là lấy số đếm sau khi quét. Mảng terminal bên ngoài đã cho biết cần đọc kết quả ở những nút nào.

Các nút không kết thúc mẫu vẫn phải có mặt và vẫn nhận visit, vì chúng có thể là trạng thái dài nhất hoặc nằm trên các liên kết dùng để truyền số đếm. Không bỏ chúng khỏi phép cộng dồn.

Nếu cần liệt kê mẫu ngay khi đọc từng kí tự, phải lưu thêm danh sách chỉ số mẫu ở các nút kết thúc và một cơ chế tìm các nút kết thúc trên failure chain. Đó là một yêu cầu đầu ra khác với bài chỉ đếm.

### Vì sao lưu thứ tự BFS trong vector?

Một vector cùng chỉ số head có thể đóng vai trò hàng đợi: thêm các con thật vào cuối, tăng head để lấy nút tiếp theo. Sau build, giữ nguyên thứ tự này để duyệt ngược.

Cách lưu dùng một danh sách trạng thái cho cả hai công việc, không cần một queue riêng đồng thời với một bản sao thứ tự BFS. Mỗi nút được đưa vào đúng một lần nhờ chỉ duyệt các cạnh trie thật trước khi điền cạnh dự phòng của nút đó.

### Chỉ số vẫn đúng khi vector chuyển vùng nhớ

Mã lưu cạnh bằng chỉ số int và không giữ tham chiếu tới một Node qua lần nodes.emplace_back. Nếu vector phải cấp phát lại, các chỉ số vẫn xác định đúng vị trí trong vector mới.

Reserve theo tổng độ dài mẫu giúp tránh tăng dung lượng nhiều lần. Nó là một lựa chọn về cấp phát, không phải lý do để tùy ý giữ tham chiếu qua thao tác thêm nút trong một phiên bản không bảo đảm đủ chỗ.

## 9. Chứng minh tính đúng của lời giải

### Bổ đề 1: failure link được dựng đúng

Các con của gốc có chuỗi dài 1 nên hậu tố thực sự duy nhất có thể giữ là rỗng; link về gốc là đúng.

Xét cạnh thật v --c--> u. Mọi hậu tố thực sự của str(u)=str(v)+c có thể tiếp tục một hậu tố thích hợp của str(v) bằng c. Bắt đầu từ link[v] bảo đảm đã bỏ chính str(v), rồi hàm chuyển tìm phần hậu tố dài nhất có thể đi tiếp bằng c.

Vì vậy link[u]=go[link[v]][c] là hậu tố thực sự dài nhất có trong trie. BFS bảo đảm phần thông tin ở độ sâu thấp hơn đã được chuẩn bị khi dùng. Quy nạp theo độ sâu cho mọi link đúng.

### Bổ đề 2: trạng thái sau mỗi kí tự là hậu tố hữu ích dài nhất

Trước khi đọc gì, phần văn bản rỗng có trạng thái gốc, đúng bất biến. Nếu trạng thái hiện tại có cạnh thật bằng kí tự mới, việc nối kí tự tiếp tục hậu tố dài nhất đang giữ.

Nếu không có cạnh, mọi khả năng tiếp tục phải đến từ các hậu tố ngắn hơn mà failure link mô tả. Bảng chuyển dự phòng lấy khả năng dài nhất còn tồn tại, hoặc gốc nếu không có hậu tố không rỗng nào phù hợp.

Do đó sau mỗi bước, state đại diện hậu tố dài nhất của phần văn bản đã đọc có mặt trong trie.

### Bổ đề 3: một mẫu kết thúc đúng khi nút mẫu là tổ tiên failure của state

Nếu nút mẫu t nằm trên failure chain từ state, str(t) là hậu tố của str(state), mà str(state) là hậu tố của phần văn bản vừa đọc. Vì thế mẫu kết thúc tại vị trí hiện tại.

Ngược lại, nếu mẫu kết thúc tại đây, nó là một hậu tố có trong trie. Từ hậu tố dài nhất state, liên tục lấy hậu tố thực sự dài nhất sẽ đi qua nút của mẫu ấy. Không thể bỏ qua một hậu tố có trong trie dài hơn nút đích kế tiếp, vì định nghĩa link luôn chọn hậu tố dài nhất còn lại.

Vậy mỗi vị trí đóng góp một lần cho t khi và chỉ khi trạng thái của nó nằm trong cây con t của cây failure.

### Kết luận cho cộng dồn và đầu ra

Lượt quét tăng visit tại đúng một trạng thái dài nhất cho mỗi vị trí. Duyệt ngược BFS chuyển toàn bộ số lượt từ mỗi cây con về cha failure, vì mọi con failure có độ sâu trie lớn hơn cha.

Sau đó visit[t] bằng tổng số vị trí có trạng thái nằm trong cây con failure của t. Theo bổ đề 3, đó chính là số lần mẫu tại t xuất hiện, kể cả chồng lấn.

Mỗi mẫu đầu vào được ánh xạ tới đúng nút terminal, nên từng dòng đầu ra là số đếm đúng. Mẫu trùng dùng chung kết quả mà không cộng thêm số lần không tồn tại trong văn bản.

## 10. Thời gian, bộ nhớ và kích thước đầu ra

Gọi sigma=26, V là số nút, L là tổng độ dài mẫu, N là độ dài văn bản, P là số mẫu.

- Thêm các mẫu vào trie: O(L), mỗi nút có thêm chi phí khởi tạo sigma ô chuyển.
- Hoàn thiện bảng chuyển bằng BFS: O(sigma*V).
- Quét văn bản: O(N), một lần chuyển cho mỗi kí tự.
- Cộng dồn số lượt: O(V).
- Xuất kết quả: O(P).

Tổng thời gian:

\[
O(L+\sigma V+N+P).
\]

Với sigma=26 cố định và V<=L+1, có thể viết O(L+N+P). Khi bảng chữ lớn hoặc thay cách lưu cạnh, phải xem lại chi phí dựng và tra chuyển; không giữ nguyên một cận của mảng 26 cạnh mà bỏ qua cấu trúc thay thế.

Bộ nhớ bảng chuyển là O(sigma*V). Các mảng link, thứ tự BFS và visit dùng O(V), terminal dùng O(P), còn mã chính lưu các chuỗi mẫu và văn bản dùng O(L+N+P) theo cách tổ chức đầu vào.

Trên môi trường int 4 byte và Node chiếm 108 byte, một triệu nút cần khoảng 108 MB cho vùng nút. Visit dùng khoảng 8 MB với long long 8 byte, thứ tự BFS dùng khoảng 4 MB; các phần này cộng lại khoảng 120 MB trước khi tính chuỗi, terminal và vùng cấp phát khác. Cần ước lượng theo sizeof thực tế và giới hạn bộ nhớ của đề.

Mã reserve V tối đa theo L đã đọc, giúp tránh dung lượng tăng nhiều lần cho vector nút. V thực tế có thể nhỏ hơn L+1 khi nhiều mẫu trùng, nhưng vùng đã reserve vẫn theo tổng độ dài đầu vào. Nếu giới hạn bộ nhớ chặt, cần cân nhắc cấp phát và cách lưu cạnh theo đặc điểm dữ liệu.

### Số lần xuất hiện có thể rất lớn nhưng không cần liệt kê

Một mẫu có số lần không vượt N theo vị trí kết thúc. Tuy nhiên, tổng số lần của tất cả chỉ số mẫu có thể lên tới P*N, chẳng hạn nhiều mẫu đều là `a` và văn bản toàn a.

Bài chỉ xuất P số, nên cộng dồn trên cây failure có thể tránh làm việc theo tổng số cặp mẫu–vị trí. Nếu đề yêu cầu liệt kê từng cặp, riêng kích thước đầu ra đã có thể lớn và cần thêm thời gian tương ứng.

Visit dùng long long. Với ràng buộc hiện tại, từng số đếm mẫu vừa int, nhưng kiểu rộng thuận tiện khi tiếp tục cộng tổng các đáp án hoặc thay giới hạn. Không suy rằng một tổng của nhiều số đếm cũng vừa int chỉ vì từng số riêng lẻ vừa.
## 11. Nếu cần báo từng lần xuất hiện: output link

Cộng dồn ngược phù hợp với yêu cầu đếm sau khi quét. Nếu phải báo ngay mẫu nào vừa kết thúc, cần đi tới các nút kết thúc trên failure chain.

Một cách đơn giản là đi từng failure link, kiểm tra cờ terminal ở mọi nút. Cách này có thể phải duyệt nhiều nút không kết thúc mẫu, nên chi phí không được chặn chỉ bằng số lần thật sự báo ra.

Output link bỏ qua các nút không kết thúc mẫu. Với mỗi nút v, đặt out[v] là nút kết thúc mẫu gần nhất trên chuỗi bắt đầu từ link[v], hoặc một giá trị rỗng nếu không có.

Có thể dựng bằng BFS:

\[
out[v]=
\begin{cases}
link[v],&\text{nếu }link[v]\text{ kết thúc mẫu},\\
out[link[v]],&\text{nếu không.}
\end{cases}
\]

Quy ước out của gốc là rỗng. Công thức xét failure link **thực sự**, không trỏ out[v] về chính v dù v kết thúc mẫu.

Khi đã đọc tới vị trí i và state là trạng thái hiện tại:

1. Báo mọi chỉ số mẫu lưu trực tiếp tại state, nếu có.
2. Đi out[state], rồi tiếp tục theo output link để báo các nút kết thúc ngắn hơn.
3. Với mẫu j dài m, vị trí bắt đầu là i-m+1.

Nếu một nút chứa nhiều chỉ số mẫu trùng nội dung, báo từng chỉ số theo hợp đồng đầu ra. Nếu chỉ muốn các nội dung mẫu phân biệt, cần xác định cách gộp chỉ số ngay từ đầu.

Mỗi nút được ghé trên chuỗi output đều tạo ít nhất một báo cáo. Với Zout là số cặp chỉ số mẫu–vị trí được xuất, phần quét và báo có cận O(N+Zout), sau chi phí dựng automaton với các bảng chuyển đang dùng.

Zout có thể lớn. Với văn bản toàn a và các mẫu `a`, `aa`, `aaa`,... hoặc nhiều chỉ số cùng nội dung `a`, mỗi kí tự có thể kết thúc nhiều mẫu. Không có cách xuất toàn bộ một đầu ra dài Zout bằng thời gian nhỏ hơn bậc kích thước đầu ra.

### Không sao chép mọi danh sách output vào từng nút

Một cách cài khác là chép danh sách mẫu của link[v] vào danh sách của v. Nó giúp tra danh sách trực tiếp, nhưng có thể làm bộ nhớ tăng mạnh.

Chẳng hạn có nhiều chỉ số mẫu cùng là `a` và một mẫu dài gồm toàn a. Danh sách chỉ số tại `a` có thể bị sao chép sang mọi nút trên đường dài. Số bản sao lưu trữ có thể tăng theo tích số chỉ số mẫu trùng và độ dài đường đi, trong khi trie ban đầu chỉ có một đường.

Output link giữ danh sách ở đúng nút kết thúc và chỉ nối tới nơi cần báo tiếp. Bài đếm theo từng mẫu còn tránh luôn việc đi output chain bằng cách cộng dồn visit.

## 12. Các biến thể dùng cùng automaton

### Chỉ cần biết có mẫu nào xuất hiện

Đánh dấu terminal[v] nếu v kết thúc ít nhất một mẫu. Theo thứ tự BFS, tính:

\[
hasOutput[v]=terminal[v]\lor hasOutput[link[v]].
\]

Gốc không kết thúc mẫu vì đầu vào không có mẫu rỗng. Khi quét, nếu hasOutput[state] đúng thì đã có ít nhất một mẫu xuất hiện và có thể dừng nếu đề chỉ hỏi tồn tại.

Không chỉ kiểm tra terminal[state], vì mẫu cần tìm có thể nằm ở một hậu tố failure ngắn hơn trạng thái dài nhất.

### Tổng số lần của tất cả chỉ số mẫu

Nếu chỉ cần một tổng, gọi own[v] là số chỉ số mẫu kết thúc trực tiếp tại v. Tính theo BFS:

\[
outputCount[v]=own[v]+outputCount[link[v]].
\]

Sau mỗi kí tự, cộng outputCount[state] vào tổng. Cách này đếm mọi mẫu vừa kết thúc mà không đi lại output chain.

Nếu hai mẫu trùng nhau và đề tính theo từng chỉ số, own ở nút đó phải là 2. Nếu đề chỉ tính nội dung phân biệt, own phải phản ánh cách gộp tương ứng. Không tự đổi từ đếm chỉ số mẫu sang đếm nội dung mẫu.

Tổng số lần có thể cỡ P*N, nên cần kiểu số đủ rộng. Cách tổng hợp này chỉ trả một tổng; nó không thay thế mảng visit cộng dồn khi cần kết quả riêng cho từng mẫu.

### Chỉ hỏi từng mẫu có xuất hiện hay không

Có thể giữ một cờ đánh dấu các trạng thái từng được ghé. Sau quét, duyệt ngược BFS và truyền cờ bằng phép OR về failure link. Cờ tại terminal[j] cho biết mẫu j có xuất hiện hay không.

Đây là phiên bản tổng hợp theo phép OR thay vì cộng số lượt. Nếu dùng số đếm như lời giải chính, chỉ cần kiểm tra occurrences[terminal[j]]>0 cũng đúng.

Phân biệt yêu cầu tồn tại với số lần giúp chọn đại lượng lưu thích hợp, nhưng không được coi một cờ đã-đến là đủ khi đề thật sự hỏi số lần.

### Nhiều văn bản độc lập

Bộ mẫu tĩnh cho phép dùng lại automaton cho nhiều văn bản. Với mỗi văn bản độc lập, bắt đầu state=root. Hàm countOccurrences trong mã tạo visit mới nên mỗi lần gọi trả số đếm riêng cho đúng văn bản đó.

Nếu cần tổng số lần qua nhiều văn bản, có thể quét từng văn bản với state được đặt lại về gốc nhưng cộng các lượt ghé thô vào cùng một mảng. Sau khi quét hết, cộng dồn failure một lần.

Không giữ state của cuối văn bản trước sang đầu văn bản sau nếu chúng là các tài liệu độc lập. Làm vậy có thể nhận một mẫu dùng một phần ở cuối tài liệu này và một phần ở đầu tài liệu kia, dù không tài liệu nào chứa mẫu trọn vẹn.

Cũng không nối các văn bản bằng một kí tự ngoài a-z rồi đưa thẳng kí tự đó vào mã hiện tại. Biểu thức ch-'a' có thể ra ngoài [0,25], gây truy cập sai. Muốn dùng dấu phân cách phải thiết kế cách xử lý nó rõ ràng, chẳng hạn đặt state về gốc tại ranh giới tài liệu.

### Một văn bản được đọc thành nhiều khối

Nếu các khối chỉ là cách truyền hoặc đọc của **cùng một văn bản liên tục**, giữ state giữa các khối. Một mẫu có thể bắt đầu ở cuối khối trước và kết thúc ở đầu khối sau.

Các lượt ghé thô có thể được tăng liên tục qua các khối, rồi cộng dồn ngược một lần ở cuối. Nếu cần vị trí toàn văn bản, giữ thêm số kí tự đã đọc để chuyển chỉ số trong khối sang chỉ số chung.

Không cộng dồn vào cùng mảng visit sau mỗi khối rồi tiếp tục dùng nó như mảng lượt ghé thô. Số đếm đã truyền lên failure có thể bị truyền lại ở những lần sau, gây đếm trùng. Cần giữ riêng dữ liệu thô hoặc chỉ tổng hợp khi đã quét xong phần cần lấy kết quả.

### Bộ mẫu thay đổi sau khi dựng

Chèn một mẫu có thể tạo nút mới và thay đổi failure link hoặc chuyển dự phòng của những nút cũ. Xóa hoặc thay trọng số mẫu cũng có những yêu cầu khác với việc xóa một từ khỏi trie thuần.

Mã hiện tại dành cho bộ mẫu tĩnh: đọc toàn bộ mẫu, build, rồi dùng automaton. Nếu bài có cập nhật bộ mẫu, cần phân tích một thiết kế riêng theo ràng buộc; không gọi addPattern sau build rồi tiếp tục quét bằng các bảng cũ.

## 13. Bảng chữ, mẫu rỗng và cấu trúc lưu

### Mảng 26 cạnh có hợp đồng a-z

Biểu thức c=ch-'a' chỉ hợp lệ trong mã vì dữ liệu đã được bảo đảm là chữ thường a-z. Nó không tự xử lý chữ hoa, dấu cách, chữ có dấu hay byte bất kỳ.

Nếu bảng chữ khác, có thể xây một ánh xạ về các mã liên tiếp và dùng cùng phép so phần tử. Phải chọn cách xử lý kí tự có trong văn bản nhưng không thuộc bảng mẫu: trong một mô hình phù hợp, kí tự như vậy có thể đưa state về gốc vì không mẫu nào chứa nó.

Với văn bản UTF-8, std::string đọc theo byte. Muốn vị trí và độ dài tính theo kí tự Unicode hoặc kí tự hiển thị, cần chốt đơn vị và mã hóa trước. Automaton không tự chuyển các chỉ số byte thành đơn vị người đọc nhìn thấy.

### Bảng chữ lớn và cạnh thưa

Mảng đầy đủ có ưu điểm là chuyển trạng thái O(1) trực tiếp, nhưng dùng sigma ô ở mỗi nút. Nếu sigma rất lớn còn mỗi nút có ít cạnh thật, cách lưu thưa có thể tiết kiệm bộ nhớ.

Đổi sang map, bảng băm hoặc một cơ chế chuyển có ghi nhớ làm thay đổi chi phí tra cạnh, xây failure và xử lý chuyển thiếu. Phải phân tích đúng cách cài đã chọn; không chỉ thay kiểu của next rồi giữ nguyên mọi kết luận về thời gian và bộ nhớ của mảng 26 cạnh.

Với bảng chữ a-z và giới hạn mẫu ở bài hoàn chỉnh, bảng dày là một lựa chọn dễ cài và dễ ước lượng. Giới hạn bộ nhớ thấp hơn có thể buộc chọn một biểu diễn khác.

### Mẫu rỗng cần quy tắc riêng

Bài không nhận mẫu rỗng. Nếu cho mẫu rỗng và quy ước nó xuất hiện tại mọi ranh giới, văn bản dài N có N+1 lần xuất hiện của mẫu ấy.

Lượt quét hiện tại tạo N lượt ghé, mỗi lượt sau một kí tự, và không tính ranh giới trước kí tự đầu. Vì vậy không lấy số đếm ở gốc sau cộng dồn làm đáp án mẫu rỗng mà không sửa hợp đồng.

Gốc có link về chính nó chỉ để phục vụ chuyển trạng thái. Nó không được cộng vào chính nó trong lượt ngược và cũng không được dùng làm một output link lặp vô hạn.

## 14. Những lỗi thường gặp khi xây Aho–Corasick

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Gán failure link bằng cha trie | Nhầm tiền tố bỏ kí tự cuối với hậu tố bỏ kí tự đầu |
| Không xử lý các con của gốc riêng | Có thể tạo link về chính nút hoặc dùng chuyển chưa đúng |
| Để cạnh thiếu ở gốc là -1 khi quét bảng đầy đủ | Trạng thái có thể thành -1 thay vì ở lại gốc |
| Xử lý theo một DFS tùy ý khi công thức cần dữ liệu tầng thấp hơn | Có thể dùng bảng chuyển chưa chuẩn bị; dùng BFS đúng bất biến |
| Chỉ đếm khi state kết thúc mẫu | Bỏ các mẫu là hậu tố failure của state |
| Đặt state về gốc sau một lần khớp | Bỏ các lần chồng lấn và phần hậu tố còn có thể tiếp tục |
| Cộng visit về cha trie | Truyền theo quan hệ tiền tố thay vì hậu tố, số đếm sai |
| Cộng dồn theo BFS xuôi | Nút nông có thể truyền đi trước khi nhận đủ từ nút sâu |
| Cộng cả gốc vào link[gốc] | Gốc tự cộng vào chính nó, sai đại lượng tại gốc |
| Nhân đáp án một mẫu với số lần mẫu đó được nhập | Làm sai mỗi dòng nếu đề hỏi riêng từng chỉ số mẫu |
| Chép toàn bộ danh sách output dọc failure mà không tính bộ nhớ | Có thể lưu rất nhiều bản sao của cùng chỉ số mẫu |
| Chèn mẫu sau khi next đã là bảng chuyển đầy đủ | Không còn phân biệt cạnh thật với chuyển dự phòng và link có thể đã lỗi thời |
| Giữ state qua hai văn bản độc lập | Có thể nhận mẫu giả qua ranh giới tài liệu |
| Đặt lại state giữa hai khối của cùng văn bản | Bỏ mẫu thật cắt qua ranh giới khối |
| Cộng dồn lại nhiều lần trên mảng đã tổng hợp | Truyền lại các đóng góp cũ và đếm trùng |

Khi gặp kết quả sai, tách ba lớp để đối chiếu: đường đi trie và terminal của từng mẫu, bảng link/go sau build, rồi lượt ghé và phép cộng dồn. Một trie đúng chưa bảo đảm failure đúng; một automaton chuyển đúng cũng chưa bảo đảm đã lấy đủ các mẫu hậu tố.

## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau dành cho người học kiểm tra cài đặt và đọc phản hồi từ hệ thống chấm. Chúng không phải thông báo mã trong bài đã được biên dịch, đã chạy hoặc đã nhận Accepted.

### Các ca nhỏ có thể tính bằng tay

| Danh sách mẫu theo thứ tự | Văn bản | Số đếm theo thứ tự | Điều được kiểm tra |
|---|---|---|---|
| `a` | `a` | 1 | Kích thước nhỏ |
| `b` | `aaaa` | 0 | Chuyển thiếu và mẫu không xuất hiện |
| `a`, `aa`, `aaa` | `aaaa` | 4,3,2 | Hậu tố và chồng lấn |
| `a`, `a` | `aa` | 2,2 | Mẫu trùng dùng cùng terminal |
| `abc`, `bc`, `c` | `abc` | 1,1,1 | Nhiều mẫu cùng kết thúc |
| `ab`, `bc` | `abc` | 1,1 | Các lần khớp dùng chung kí tự |
| `abcd` | `abc` | 0 | Mẫu dài hơn văn bản |
| `ab`, `bab` | `abab` | 2,1 | Hậu tố có thể tiếp tục sau khớp |
| `he`, `she`, `his`, `hers` | `ushers` | 1,1,0,1 | Failure qua các nhánh khác nhau |

Nên thêm mẫu bắt đầu ngay tại chỉ số 0 và mẫu kết thúc ở kí tự cuối. Không cần thêm một kí tự giả cuối văn bản để “đẩy” kết quả ra: sau mỗi kí tự thật, trạng thái và số lượt đã được cập nhật.

### Lời giải tham chiếu trực tiếp

Với dữ liệu nhỏ, cho từng mẫu p:

1. Duyệt mọi vị trí t thỏa t+|p|<=|T|.
2. So từng kí tự của p với T[t,t+|p|).
3. Tăng số đếm nếu bằng nhau.
4. Vẫn xét t tiếp theo dù vừa khớp, để giữ chồng lấn.

Cách này có thể chậm nhưng độc lập với trie và failure link. Đối chiếu từng số theo đúng chỉ số mẫu, đặc biệt khi có mẫu trùng và nhiều mẫu là hậu tố của nhau.

Khi tự sinh dữ liệu nhỏ, dùng bảng chữ ít kí tự để tăng số tiền tố, hậu tố và lần khớp chồng lấn. Nếu hai kết quả khác nhau, giữ nguyên một bộ mẫu và văn bản cụ thể để lần theo trạng thái sau từng kí tự.

### Đối chiếu trạng thái và failure trên dữ liệu nhỏ

Có thể giữ chuỗi nhãn của từng nút trong một bản kiểm tra nhỏ:

- Với mỗi nút khác gốc, liệt kê các hậu tố thực sự của nhãn rồi tìm hậu tố dài nhất có nút trong trie. So với link đã dựng.
- Với mỗi nút và kí tự, nối kí tự vào nhãn, rồi tìm hậu tố dài nhất có trong trie. So với go[v][c].
- Sau từng kí tự văn bản, tìm trực tiếp hậu tố dài nhất của phần đã đọc có trong trie. So với state khi quét.

Các phép đối chiếu này chậm và có thể tạo chuỗi tạm, chỉ dùng trên dữ liệu nhỏ. Chúng giúp phân biệt lỗi dựng automaton với lỗi cộng dồn số đếm.

Bất biến nhanh cần có: mọi link của nút khác gốc đi tới độ sâu nhỏ hơn; mọi go nằm trong miền chỉ số nút; mỗi nút thật được đưa vào thứ tự BFS đúng một lần. Độ sâu link nhỏ hơn là một điều kiện cần, chưa đủ để khẳng định link là hậu tố dài nhất đúng.

### Các biến đổi để kiểm tra tính nhất quán

- Đổi thứ tự các mẫu chỉ được đổi thứ tự các dòng đáp án, không đổi số lần của từng nội dung.
- Thêm một bản sao của một mẫu tạo một dòng đáp án bằng mẫu cũ; đáp án của các mẫu đã có không đổi.
- Đổi tên các kí tự bằng một ánh xạ một-một, dùng chung cho mẫu và văn bản, giữ nguyên các số đếm.
- Chia cùng văn bản thành nhiều khối rồi quét có giữ state phải cho cùng kết quả với quét một khối.
- Gọi lại hàm đếm trên cùng văn bản với dữ liệu lượt ghé mới phải cho cùng kết quả, không tích lũy từ lần gọi trước.

Không coi việc đổi thứ tự kí tự trong chuỗi là một biến đổi giữ kết quả. Tính liên tiếp và thứ tự là phần cốt lõi của bài so khớp.

### Kiểm tra quy mô và đọc phản hồi

Các mẫu `a`, `aa`, `aaa`,... cùng văn bản toàn a tạo nhiều mẫu hậu tố kết thúc ở mỗi vị trí. Nó giúp phát hiện cài đặt đi toàn bộ failure chain trong bài chỉ cần số đếm. Một mẫu rất dài kiểm tra việc BFS tránh đệ quy sâu và cách cấp phát vùng nút.

Nhiều mẫu trùng kiểm tra ánh xạ terminal và tổng độ dài đầu vào khác số nút thật. Nhiều nhánh khác nhau kiểm tra bảng chuyển và mức sử dụng bộ nhớ. Văn bản chứa nhiều kí tự không mở đầu mẫu kiểm tra các chuyển về gốc.

Nếu bị Wrong Answer, thử giảm về một tập mẫu ngắn rồi đối chiếu trực tiếp từng mẫu. Nếu bị Time Limit Exceeded, kiểm tra có quét lại văn bản cho từng mẫu, đi cả failure chain cho mỗi kí tự hoặc sao chép danh sách output quá nhiều hay không. Nếu bị lỗi thực thi, kiểm tra mã kí tự, chỉ số -1, tham chiếu hết hiệu lực khi vector tăng và việc dùng automaton trước build.

Nếu bị Memory Limit Exceeded, tính cả bảng 26 cạnh tại mọi nút, dung lượng đã reserve, visit, BFS, terminal và các chuỗi đầu vào. Cận O(L) với bảng chữ cố định vẫn có hệ số bộ nhớ đáng kể.

## 16. Câu hỏi tự kiểm tra

1. **Một nút Aho–Corasick đại diện điều gì?** Một tiền tố của ít nhất một mẫu, tức chuỗi nhãn từ gốc tới nút.
2. **State sau khi quét một kí tự có nhất thiết kết thúc mẫu không?** Không. Nó là hậu tố dài nhất hiện tại có trong trie, có thể chỉ là tiền tố chưa hoàn chỉnh.
3. **Failure link khác cha trie thế nào?** Failure giữ hậu tố thực sự dài nhất có trong trie; cha trie bỏ kí tự cuối của đường đi.
4. **Vì sao dùng BFS để dựng?** Các công thức cho nút sâu cần link và bảng chuyển ở độ sâu thấp hơn đã được chuẩn bị.
5. **Vì sao đọc xong `she` vẫn phải tính mẫu `he`?** He là một hậu tố kết thúc cùng vị trí và nằm trên failure chain của trạng thái she.
6. **Tại sao không đặt state về gốc sau khi khớp?** Phần hậu tố còn giữ được giúp nhận lần chồng lấn và tiếp tục sang mẫu khác.
7. **Cộng visit theo cha nào?** Theo failure link, không theo cạnh cha trong trie.
8. **Vì sao cộng ngược BFS?** Để nút sâu nhận và chuyển đủ số đếm trước khi nút nông hơn truyền tiếp.
9. **Hai mẫu trùng nhau có đáp án gấp đôi không?** Mỗi chỉ số mẫu có cùng số lần thật trong văn bản; không nhân đôi từng dòng chỉ vì nhập trùng.
10. **Khi nào phải tính thêm kích thước đầu ra vào thời gian?** Khi đề yêu cầu báo từng cặp mẫu–vị trí, thay vì chỉ xuất một số cho mỗi mẫu.
11. **Giữ state qua ranh giới nào?** Qua các khối của cùng văn bản liên tục; đặt lại về gốc giữa các văn bản độc lập.
12. **Có thể chèn mẫu trực tiếp sau build trong mã này không?** Không. Bảng next đã chứa chuyển dự phòng và các liên kết phụ thuộc bộ mẫu tĩnh.

Khi giải thích lời giải nhiều mẫu, hãy nối rõ ba ý: trie chia sẻ tiền tố, failure link giữ hậu tố hữu ích và phép tổng hợp lấy đủ những mẫu kết thúc. Từ đó mới đối chiếu số nút, độ dài văn bản, kích thước bảng chữ và dạng đầu ra với giới hạn thời gian, bộ nhớ của đề.