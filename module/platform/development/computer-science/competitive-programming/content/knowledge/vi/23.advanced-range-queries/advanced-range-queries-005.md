# Kết hợp thứ tự xử lý offline với Fenwick tree và segment tree

Một truy vấn có thể ràng buộc đồng thời nhiều chiều: vị trí phải nằm trong đoạn, giá trị phải vượt một ngưỡng, hoặc một phần tử chỉ được tính một lần dù xuất hiện nhiều nơi. Cố giải mọi chiều ngay trong một cấu trúc dữ liệu có thể làm lời giải phức tạp hơn cần thiết.

**Xử lý ngoại tuyến, hay offline**, cho phép đọc trước các truy vấn rồi đổi thứ tự tính. Ta chọn một trục để quét có thứ tự; cấu trúc dữ liệu chỉ giữ trạng thái cần thiết trên những trục còn lại.

Hai thành phần phải khớp với nhau:

- Lịch xử lý quyết định đối tượng nào được phép nằm trong cấu trúc tại thời điểm trả lời.
- Fenwick tree hoặc segment tree tính nhanh thông tin của các đối tượng đang được giữ.

Bài học triển khai hai ví dụ tự chứa bằng C++17:

1. Quét theo ngưỡng giá trị, dùng Fenwick đếm vị trí có phần tử lớn hơn ngưỡng.
2. Quét theo đầu phải, dùng segment tree đánh dấu lần xuất hiện cuối để đếm giá trị phân biệt.

Tập trung chính là tìm bất biến của lượt quét, xử lý các giá trị bằng nhau và giữ đúng ý nghĩa thời gian. Đổi cấu trúc dữ liệu mà không đổi lịch sai sẽ không sửa được đáp án.

## 1. Offline thay đổi thứ tự tính, không thay đổi câu hỏi

Mỗi truy vấn nhận một mã id theo thứ tự đầu vào. Sau khi sắp xếp và tính xong, ghi kết quả vào `answer[id]`, rồi in mảng answer theo id ban đầu.

Làm như vậy được phép khi:

- Dữ liệu và các truy vấn có thể được biết trước.
- Kết quả truy vấn không quyết định cách giải mã hoặc nhận truy vấn tiếp theo.
- Việc sắp lại công việc vẫn tái tạo đúng trạng thái mà mỗi câu hỏi cần nhìn thấy.

Một bài yêu cầu in kết quả theo thứ tự đầu vào vẫn có thể giải offline. Thứ tự **tính** và thứ tự **in** là hai điều khác nhau.

Ngược lại, nếu truy vấn tiếp theo bị XOR với đáp án trước, ta không mặc nhiên đọc được mọi truy vấn thật rồi sắp chúng ngay từ đầu. Một giao thức tương tác cũng có thể buộc trả lời trước khi nhận dữ liệu mới.

### Không phải cứ đọc hết là được bỏ thứ tự thời gian

Nếu mảng có cập nhật xen kẽ, query trước một cập nhật phải thấy giá trị cũ. Sắp mọi query theo ngưỡng rồi áp luôn mọi cập nhật tương lai có thể giải nhầm bài.

Hai bài mẫu ở đây dùng mảng tĩnh. Trục quét được chọn từ ngưỡng hoặc đầu phải của query, không phải một phiên bản mảng thay đổi theo thời gian.

## 2. Mẫu tư duy: xử lý một điều kiện bằng thứ tự quét

Giả sử truy vấn hỏi các phần tử thỏa:

\[
l\le i\le r\quad\text{và}\quad a_i>k.
\]

Có hai điều kiện độc lập:

- Theo vị trí i.
- Theo giá trị a_i so với ngưỡng k.

Nếu quét ngưỡng k từ lớn xuống nhỏ, ta có thể lần lượt đưa vào cấu trúc mọi vị trí có giá trị đủ lớn. Tại thời điểm trả lời một query, điều kiện giá trị đã được lịch quét xử lý xong.

Câu hỏi còn lại chỉ là: có bao nhiêu vị trí được đánh dấu trong đoạn [l,r]? Đó là truy vấn tổng đoạn thông thường.

Một khung giải ngoại tuyến thường là:

```text
đọc đối tượng và truy vấn, gắn id gốc
sắp đối tượng theo khóa kích hoạt
sắp truy vấn theo ngưỡng tương ứng
khởi tạo cấu trúc rỗng

với mỗi truy vấn trong thứ tự đã sắp:
    kích hoạt đầy đủ các đối tượng được phép tham gia
    hỏi cấu trúc trên miền còn lại
    ghi kết quả bằng id gốc
```

Từ “đầy đủ” rất quan trọng: nếu chỉ thêm một phần nhóm giá trị bằng nhau rồi trả query, kết quả có thể phụ thuộc thứ tự nhập trong nhóm.

Không có một hướng sắp cố định cho mọi bài. Hướng phải làm tập đối tượng được phép tham gia thay đổi theo cách có thể duy trì: thường chỉ thêm dần, hoặc thay một số đánh dấu theo một quy tắc rõ ràng.

## 3. Ví dụ A: đếm phần tử lớn hơn k trong đoạn

Cho mảng a có n phần tử, đánh số từ 1. Mỗi truy vấn gồm `l r k`, yêu cầu đếm số vị trí i thỏa:

\[
l\le i\le r,\qquad a_i>k.
\]

Giới hạn:

- `1<=n<=200000`.
- `0<=Q<=200000`.
- `-10^9<=a_i,k<=10^9`.
- `1<=l<=r<=n`.
- Không có cập nhật mảng.

Đầu vào gồm n Q, tiếp theo là n giá trị và Q dòng truy vấn. In số lượng cho mỗi query trên một dòng, theo thứ tự đầu vào.

```text
Input
6 5
5 1 5 3 2 7
1 6 3
2 5 2
1 3 5
4 6 1
3 3 4

Output
3
2
0
3
1
```

Ở query đầu, các giá trị lớn hơn 3 là hai lần xuất hiện của 5 và một lần của 7. Giá trị 3 không được tính.

Query `[1,3]` với k=5 trả 0 dù có hai số bằng 5. Dấu lớn hơn nghiêm ngặt là một phần của yêu cầu, không phải chi tiết có thể phá hòa tùy ý.

Cách quét trực tiếp mỗi đoạn có thời gian theo tổng độ dài các query, có thể tới O(nQ). Ta sẽ dùng tổng cộng n lần kích hoạt và Q lần hỏi cây.

## 4. Quét ngưỡng giảm và đánh dấu theo vị trí

Tạo các bản ghi `(giá trị,vị trí gốc)` của mảng, sắp giá trị giảm dần. Query cũng sắp k giảm dần.

Giữ con trỏ p tới phần tử mảng chưa kích hoạt đầu tiên. Với query ngưỡng k:

```text
trong khi p còn hợp lệ và phần tử[p].giá trị > k:
    đánh dấu 1 tại vị trí gốc của phần tử[p]
    tăng p
```

Những vị trí chưa được kích hoạt đang có đánh dấu 0. Sau vòng này:

\[
mark[i]=
\begin{cases}
1,&a_i>k,\\
0,&a_i\le k.
\end{cases}
\]

Query trả tổng mark trên [l,r]. Mỗi vị trí chỉ được thêm đúng một lần, không bị gộp chỉ vì cùng giá trị với vị trí khác.

### Vì sao giữ lại các đánh dấu qua query tiếp theo?

Ngưỡng chỉ giảm hoặc giữ nguyên. Một phần tử đã lớn hơn ngưỡng trước cũng lớn hơn ngưỡng mới nhỏ hơn. Nó tiếp tục hợp lệ và không cần bị xóa.

Các phần tử mới đủ điều kiện nằm ở phần đầu danh sách chưa kích hoạt vì danh sách đã sắp giảm. Khi gặp giá trị không vượt k, mọi phần tử sau nó cũng không vượt k, nên có thể dừng vòng while.

### Cấu trúc cần làm gì?

Fenwick tree trên các vị trí `1..n` giữ tổng mark. Kích hoạt i bằng `add(i,1)`. Trả lời đoạn bằng:

\[
count(l,r)=prefix(r)-prefix(l-1).
\]

Cây được xây theo **vị trí**, không theo giá trị a_i hoặc hạng của k. Điều kiện giá trị đã được lịch xử lý giải quyết; chiều còn lại cần hỏi là vị trí.

Không cần nén a_i trong ví dụ này. Giá trị chỉ dùng để so sánh, còn chỉ số Fenwick đã nằm trong 1..n.

## 5. Giá trị bằng nhau và thời điểm trả lời

Với điều kiện `a_i>k`, mọi phần tử bằng k phải tiếp tục ở ngoài cấu trúc khi query k được hỏi.

Bản dùng hai danh sách và vòng `while(value>k)` biểu đạt điều đó trực tiếp. Các query cùng k có thể được hỏi theo bất kỳ thứ tự nào vì tập đánh dấu không đổi giữa chúng.

Nếu gộp phần tử và query thành một danh sách sự kiện, khi bằng khóa:

- Query dấu `>` phải được xử lý **trước** nhóm phần tử bằng khóa đó.
- Query dấu `>=` phải được xử lý **sau** khi đã thêm đầy đủ nhóm phần tử bằng khóa.

Đây là thứ tự của hai loại sự kiện, không chỉ của hai số nguyên.

| Điều kiện cần đếm | Hướng quét | Điều kiện kích hoạt trước query |
|---|---|---|
| `a_i>k` | Giá trị và k giảm | `value>k` |
| `a_i>=k` | Giảm | `value>=k` |
| `a_i<k` | Giá trị và k tăng | `value<k` |
| `a_i<=k` | Tăng | `value<=k` |

Một comparator chỉ sắp theo giá trị mà không xử lý loại sự kiện khi bằng nhau có thể cho query nhìn thấy một phần nhóm bằng k. Sort không hứa tự chọn thứ tự bằng khóa đúng với ý nghĩa của đề.

### Ví dụ làm lộ dấu bằng

Mảng `[5,5,5]`, query toàn mảng:

- Ngưỡng 5 với dấu `>`: đáp án 0.
- Ngưỡng 5 với dấu `>=`: đáp án 3.
- Ngưỡng 4 với dấu `>`: đáp án 3.

Tất cả giá trị trùng nhau là ca rất có ích để kiểm tra lịch kích hoạt, không chỉ thử các giá trị phân biệt.

## 6. Lần theo lượt quét của ví dụ A

Danh sách phần tử giảm theo giá trị là:

```text
7 tại 6
5 tại 1
5 tại 3
3 tại 4
2 tại 5
1 tại 2
```

Hai vị trí cùng giá trị 5 có thể đổi thứ tự trong danh sách mà không làm khác kết quả, vì mỗi query được hỏi sau vòng thêm **tất cả** phần tử thỏa điều kiện.

| Ngưỡng query k | Vị trí được đánh dấu sau vòng while | Query đang xét | Kết quả |
|---:|---|---|---:|
| 5 | `{6}` | `[1,3]` | 0 |
| 4 | `{1,3,6}` | `[3,3]` | 1 |
| 3 | `{1,3,6}` | `[1,6]` | 3 |
| 2 | `{1,3,4,6}` | `[2,5]` | 2 |
| 1 | `{1,3,4,5,6}` | `[4,6]` | 3 |

Thứ tự xử lý query khác thứ tự đầu vào. Cột kết quả phải được đưa về id gốc để in `3,2,0,3,1`.

Một vị trí ngoài đoạn query vẫn có thể được đánh dấu trong cây. Điều đó không sai: tập kích hoạt dùng chung cho mọi query cùng ngưỡng, còn hiệu prefix chỉ chọn phần đóng góp trong [l,r].

Không đặt lại cây rỗng cho từng query. Làm vậy vừa mất lợi ích của lượt quét, vừa không còn phù hợp với con trỏ p đã tiến qua những phần tử được thêm trước đó.
## 7. Chương trình C++17: quét ngưỡng với Fenwick

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class Fenwick {
private:
    int n;
    vector<int> tree;

public:
    explicit Fenwick(int size) : n(size), tree(size + 1, 0) {}

    void add(int position, int delta) {
        // Hop dong: 1 <= position <= n.
        for (int i = position; i <= n; i += i & -i) {
            tree[i] += delta;
        }
    }

    int prefix(int position) const {
        int result = 0;
        for (int i = position; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }

    int rangeSum(int left, int right) const {
        // Doan dong, danh so tu 1.
        return prefix(right) - prefix(left - 1);
    }
};

struct Element {
    long long value;
    int position;
};

struct Query {
    int left;
    int right;
    long long threshold;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<Element> elements(n);
    for (int i = 0; i < n; ++i) {
        cin >> elements[i].value;
        elements[i].position = i + 1;
    }

    vector<Query> queries(q);
    for (int id = 0; id < q; ++id) {
        cin >> queries[id].left >> queries[id].right
            >> queries[id].threshold;
        queries[id].id = id;
    }

    sort(elements.begin(), elements.end(),
         [](const Element& a, const Element& b) {
             return a.value > b.value;
         });
    sort(queries.begin(), queries.end(),
         [](const Query& a, const Query& b) {
             return a.threshold > b.threshold;
         });

    Fenwick fenwick(n);
    vector<int> answer(q);
    int activated = 0;

    for (const Query& query : queries) {
        while (activated < n
               && elements[activated].value > query.threshold) {
            fenwick.add(elements[activated].position, 1);
            ++activated;
        }
        answer[query.id] = fenwick.rangeSum(query.left, query.right);
    }

    for (int result : answer) {
        cout << result << '\n';
    }
    return 0;
}
```

Hai comparator dùng dấu `>` nghiêm ngặt. Với khóa bằng nhau, chúng coi hai bản ghi tương đương, phù hợp với sort. Không cần stable_sort để xử lý dấu bằng trong bài, vì dấu bằng được chốt ở điều kiện kích hoạt của vòng while.

Các phần tử mảng không bị xóa hoặc di chuyển về mặt chỉ số gốc. Sắp các bản ghi theo value rồi giữ position cho phép Fenwick vẫn đánh dấu đúng vị trí ban đầu.

### Chứng minh bất biến và câu trả lời

Trước query đầu tiên, cây rỗng. Vòng while thêm đúng các phần tử lớn hơn ngưỡng cao nhất.

Giả sử query trước đã có đúng tập phần tử lớn hơn ngưỡng của nó. Ngưỡng mới không lớn hơn, nên mọi dấu cũ còn hợp lệ. Danh sách giảm cho phép thêm đủ phần còn thiếu và dừng trước phần tử không thỏa. Không phần tử nào bị thêm hai lần vì con trỏ chỉ tăng.

Sau vòng while, mỗi vị trí có dấu 1 khi và chỉ khi a_i>k. Hiệu hai prefix vì thế đếm đúng số vị trí đó trong [l,r]. Id gốc đưa kết quả về đúng thứ tự đầu ra.

### Độ phức tạp

- Sắp phần tử: O(n log(n+1)).
- Sắp query: O(Q log(Q+1)).
- Mỗi vị trí kích hoạt tối đa một lần: O(n log(n+1)).
- Mỗi query hỏi hai prefix: O(Q log(n+1)).
- Bộ nhớ: O(n+Q).

Có thể gộp cận thời gian thành `O((n+Q)log(n+Q+1))`. Không nhân n với Q chỉ vì vòng while nằm trong vòng for query: con trỏ activated có tổng số lần tăng không vượt n.

Mỗi ô cây là số lượng vị trí được đánh dấu, không vượt n. Đáp án cũng không vượt n, nên int đủ theo giới hạn. Nếu chuyển bài thành tổng trọng số của các phần tử đủ điều kiện, các ô cây và answer có thể cần long long; kích thước tọa độ vẫn là n.

## 8. Ví dụ B: đếm giá trị phân biệt bằng quét đầu phải

Cho cùng kiểu mảng tĩnh, mỗi query chỉ có l,r và hỏi số giá trị khác nhau trong đoạn đóng [l,r].

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- `-10^9<=a_i<=10^9`.
- `1<=l<=r<=n`.
- Được đọc trước toàn bộ query.

Đầu vào gồm n Q, n giá trị và Q đoạn. In số giá trị phân biệt mỗi query trên một dòng.

```text
Input
7 5
1 2 1 3 2 1 4
1 3
2 5
4 7
3 6
6 6

Output
2
3
4
3
1
```

Không thể dựng một segment tree chỉ lưu distinct ở mỗi nút rồi ghép hai số distinct bằng phép cộng: cùng một giá trị có thể xuất hiện ở cả hai phía.

Ví dụ đoạn trái có các giá trị `{1,2}`, đoạn phải `{2,3}`. Hai số distinct đều bằng 2 nhưng hợp chỉ có 3 giá trị, không phải 4. Chỉ giữ hai con số đã bỏ thông tin giao nhau.

Lịch offline sẽ biến bài hỏi distinct thành một bài tổng đoạn khác. Khi đó phép gộp tổng của cây mới hợp lệ, vì các lá mang một ý nghĩa mới đã được chứng minh.

## 9. Một dấu cho lần xuất hiện cuối của mỗi giá trị

Chuyển query sang đoạn nội bộ nửa mở `[l-1,r)`. Sắp các query theo r tăng dần và quét mảng từ trái sang phải.

Sau khi đã xử lý tiền tố a[0..r), giữ:

> Với mỗi giá trị đã xuất hiện, chỉ vị trí xuất hiện cuối cùng của nó trong tiền tố được đánh dấu 1. Các vị trí còn lại mang dấu 0.

Giữ thêm `last[value]` là vị trí cuối đó, hoặc -1 nếu chưa gặp.

Khi nhận phần tử mới tại vị trí p, có giá trị x:

1. Nếu last[x] đã có, đặt dấu tại vị trí cũ bằng 0.
2. Đặt dấu tại p bằng 1.
3. Gán last[x]=p.

Mỗi bước chỉ sửa nhiều nhất hai vị trí, phù hợp với segment tree cập nhật điểm.

### Vì sao tổng dấu trong [l,r) bằng distinct?

Xét một giá trị x tại thời điểm đã xử lý đúng tiền tố kết thúc ở r:

- Nếu x xuất hiện trong [l,r), lần xuất hiện cuối cùng của x trong toàn tiền tố [0,r) chắc chắn không nhỏ hơn l. Dấu duy nhất của x nằm trong query.
- Nếu x không xuất hiện trong [l,r), nó chưa có dấu hoặc dấu cuối nằm trước l. Query không đếm x.

Mỗi giá trị thuộc đoạn được tính đúng một lần và chỉ những giá trị đó mới được tính. Do đó tổng dấu trong đoạn là số giá trị phân biệt.

Lần xuất hiện sau r không được xử lý trước. Nếu đánh dấu lần xuất hiện cuối của **toàn mảng** ngay từ đầu, một giá trị có thể bị chuyển ra ngoài query và biến mất khỏi câu trả lời của tiền tố cũ.

### Không cộng một dấu mới mà quên tắt dấu cũ

Nếu cứ cộng 1 tại mọi vị trí, tổng đoạn chỉ là độ dài đoạn. Nếu tắt cả mọi vị trí của x thì chi phí mỗi bước có thể lớn không cần thiết. Bất biến một dấu cho mỗi giá trị chỉ cần biết lần xuất hiện cuối trước đó.

## 10. Theo dõi dấu theo đầu phải của ví dụ B

Dãy vị trí nội bộ và giá trị:

```text
Vị trí: 0 1 2 3 4 5 6
Giá trị:1 2 1 3 2 1 4
```

Các dấu sau một số mốc r:

| Đã xử lý [0,r) | Vị trí có dấu 1 | Query trả lời tại mốc này | Kết quả |
|---|---|---|---:|
| r=3 | `{1,2}` | Đầu vào [1,3], nội bộ [0,3) | 2 |
| r=5 | `{2,3,4}` | [2,5] thành [1,5) | 3 |
| r=6 | `{3,4,5}` | [3,6] thành [2,6) | 3 |
| r=6 | `{3,4,5}` | [6,6] thành [5,6) | 1 |
| r=7 | `{3,4,5,6}` | [4,7] thành [3,7) | 4 |

Khi xử lý vị trí 5 mang giá trị 1, dấu tại vị trí 2 được tắt, dấu tại 5 được bật. Vị trí cũ vẫn tồn tại trong mảng, nhưng không còn là đại diện của giá trị 1 tại mốc quét hiện tại.

Hai query cùng r dùng chung đúng một cấu hình cây; thứ tự giữa chúng không ảnh hưởng. Chỉ tăng con trỏ quét khi r cần đi xa hơn.

Cấu trúc không cần xóa các vị trí bên trái l khi l thay đổi. Các dấu nằm trước l có thể giữ nguyên vì truy vấn tổng chỉ đọc [l,r). Đây là khác biệt với Mo, nơi cả hai biên xác định toàn bộ trạng thái đang giữ.

## 11. Chương trình C++17: quét đầu phải với segment tree

Chương trình dưới đây giải ví dụ B, độc lập với main của ví dụ A. Các giá trị được nén để last có thể là một vector.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class SumSegmentTree {
private:
    int base = 1;
    vector<int> tree;

public:
    explicit SumSegmentTree(int n) {
        while (base < n) {
            base *= 2;
        }
        tree.assign(2 * base, 0);
    }

    void assignPoint(int position, int value) {
        int node = base + position;
        tree[node] = value;
        for (node /= 2; node >= 1; node /= 2) {
            tree[node] = tree[node * 2] + tree[node * 2 + 1];
        }
    }

    int rangeSum(int left, int right) const {
        // Doan nua mo [left,right), danh so tu 0.
        int result = 0;
        left += base;
        right += base;
        while (left < right) {
            if (left & 1) {
                result += tree[left++];
            }
            if (right & 1) {
                result += tree[--right];
            }
            left /= 2;
            right /= 2;
        }
        return result;
    }
};

struct Query {
    int left;
    int right;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> raw(n);
    for (long long& value : raw) {
        cin >> value;
    }

    vector<Query> queries(q);
    for (int id = 0; id < q; ++id) {
        cin >> queries[id].left >> queries[id].right;
        --queries[id].left;
        queries[id].id = id;
    }

    vector<long long> values = raw;
    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());
    vector<int> a(n);
    for (int i = 0; i < n; ++i) {
        a[i] = static_cast<int>(
            lower_bound(values.begin(), values.end(), raw[i])
            - values.begin());
    }

    sort(queries.begin(), queries.end(),
         [](const Query& first, const Query& second) {
             return first.right < second.right;
         });

    SumSegmentTree tree(n);
    vector<int> last(values.size(), -1);
    vector<int> answer(q);
    int processed = 0;

    for (const Query& query : queries) {
        while (processed < query.right) {
            int value = a[processed];
            if (last[value] != -1) {
                tree.assignPoint(last[value], 0);
            }
            tree.assignPoint(processed, 1);
            last[value] = processed;
            ++processed;
        }
        answer[query.id] = tree.rangeSum(query.left, query.right);
    }

    for (int result : answer) {
        cout << result << '\n';
    }
    return 0;
}
```

### Những lớp thứ tự phải giữ riêng

- Raw và a vẫn theo thứ tự vị trí ban đầu.
- Values được sắp để tạo khóa hạng cho last.
- Queries được sắp theo right, nhưng giữ id.

Không sắp a theo giá trị rồi dùng các l,r cũ: việc đó làm đổi các phần tử thuộc đoạn. Chỉ bảng ánh xạ values được unique; những lần xuất hiện trong a vẫn được giữ đầy đủ.

### Thời gian và bộ nhớ

Mỗi vị trí được xử lý một lần và gây nhiều nhất hai cập nhật điểm. Mỗi query đọc một tổng đoạn:

\[
O(n\log(n+1)+Q\log(Q+1)+Q\log(n+1))
\]

bao gồm nén giá trị, sắp query và xử lý cây. Có thể viết gộp theo `O((n+Q)log(n+Q+1))`.

Mỗi lá mang 0 hoặc 1, tổng một nút không vượt n, nên int đủ. Bộ nhớ O(n+Q), gồm dữ liệu, bảng last, cây, queries và answers.

Nếu Q=0, không có lượt query và không in dòng nào. Không cần quét hết mảng để trả một câu hỏi không tồn tại; phần nén và cấp dữ liệu trong mã vẫn có chi phí như đã phân tích.

### Có thể thay segment tree bằng Fenwick không?

Có. Tắt vị trí cũ bằng cộng -1, bật vị trí mới bằng cộng +1, rồi hỏi tổng đoạn bằng hiệu prefix. Bất biến last vẫn y hệt.

Segment tree ở đây thể hiện trực tiếp thao tác gán dấu 0/1; Fenwick dùng lượng thay đổi của dấu. Hai cách đều logarit, và đều chỉ đúng cho distinct nhờ lịch quét cùng chứng minh một dấu mỗi giá trị.

Ngược lại, ví dụ A cũng có thể dùng một segment tree tổng để đánh dấu. Việc chọn cây không phải phần duy nhất tạo lời giải; **ý nghĩa dữ liệu được lưu** và **thời điểm kích hoạt** mới loại được điều kiện khó của query.
## 12. So sánh hai lượt quét và vai trò của cấu trúc

| Nội dung | Quét ngưỡng | Quét đầu phải |
|---|---|---|
| Khóa sắp query | k giảm | r tăng |
| Con trỏ quét dữ liệu | Đi qua giá trị từ lớn tới nhỏ | Đi qua vị trí từ trái tới phải |
| Ý nghĩa lá tại vị trí i | 1 nếu a_i đã vượt ngưỡng hiện tại | 1 nếu i là lần xuất hiện cuối của một giá trị trong tiền tố đã xử lý |
| Cập nhật một bước | Bật một vị trí | Tắt dấu cũ nếu có, bật vị trí mới |
| Câu hỏi còn lại | Tổng dấu trong [l,r] | Tổng dấu trong [l,r] |
| Lý do không xóa theo l | Cây lưu mọi vị trí thỏa ngưỡng | Cây lưu đại diện cho cả tiền tố tới r |

Cả hai cuối cùng đều hỏi tổng đoạn, nhưng các dấu không có cùng ý nghĩa. Không thể dùng cây đánh dấu lần cuối của toàn mảng để trả query ngưỡng, hay dùng cây mọi lần xuất hiện đủ lớn để trả distinct mà không tính trùng.

Bước thiết kế quan trọng là xác định **một bất biến có thể duy trì khi khóa quét tiến**. Cây chỉ giúp sửa và lấy thông tin theo bất biến đó nhanh hơn.

### Fenwick hoặc segment tree được chọn theo phép toán còn lại

Nếu chỉ cần cộng điểm và tổng đoạn, Fenwick thường có mã ngắn và ít ô lưu. Nếu cần gán lại điểm, segment tree diễn đạt trực tiếp; Fenwick cũng dùng được khi biết lượng thay đổi.

Nếu cần một đại lượng khác có phép gộp kết hợp nhưng không có phép trừ tổng tiền tố tương ứng, segment tree có thể thuận lợi hơn. Tuy nhiên, query mới vẫn cần một cách mã hóa đúng vào dữ liệu ở các lá.

Ví dụ, thay tổng dấu bằng max dấu trong bài distinct chỉ trả liệu đoạn có dấu nào hay không, không trả bao nhiêu giá trị khác nhau. Chọn một cấu trúc hỗ trợ max không tự làm max trở thành đáp án của một bài đếm.

## 13. Mở rộng có kiểm soát từ hai ví dụ

### Tổng trọng số của các phần tử vượt ngưỡng

Ở ví dụ A, thay dấu 1 tại vị trí i bằng một trọng số cố định w_i. Khi a_i>k, cộng w_i vào cây. Query tổng cây trên [l,r] cho:

\[
\sum_{l\le i\le r,\ a_i>k}w_i.
\]

Thứ tự kích hoạt không đổi. Các trọng số có thể âm mà vẫn lấy tổng đúng; việc đủ điều kiện do a_i quyết định, không phải do w_i dương hay âm.

Các ô Fenwick và answer phải đổi sang kiểu chứa được tổng trọng số theo giới hạn. Không giữ int chỉ vì bản đếm có đáp án không vượt n.

### Tổng trọng số của các giá trị phân biệt

Giả sử mỗi **giá trị x** có trọng số h(x), và query hỏi tổng h(x) trên những giá trị xuất hiện ít nhất một lần trong đoạn.

Trong lượt quét đầu phải, giữ h(x) tại đúng lần xuất hiện cuối của x thay cho dấu 1. Tắt vị trí cũ về 0, bật vị trí mới bằng h(x). Chứng minh mỗi giá trị trong query có đúng một đại diện vẫn giữ nguyên.

Trọng số cần gắn với giá trị, không tùy ý chọn trọng số của một lần xuất hiện. Nếu hai vị trí cùng giá trị có các trọng số khác nhau và đề cần một đại lượng theo từng lần xuất hiện, việc chỉ giữ lần cuối có thể bỏ dữ liệu cần thiết.

Nếu h(x) chính là x, sau nén vẫn phải dùng giá trị thật trong values. Hạng chỉ là khóa của bảng last, không phải trọng số thay thế x.

### Đếm điểm hai chiều theo một ngưỡng

Một tập điểm `(x_i,y_i)` và query đếm `x_i<=X`, `L<=y_i<=R` có cùng cấu trúc với ví dụ A:

1. Sắp điểm theo x tăng.
2. Sắp query theo X tăng.
3. Thêm mọi điểm có x_i<=X.
4. Fenwick theo hạng tọa độ y trả tổng trong [L,R].

Ở đây tọa độ y có thể cần nén vì không phải sẵn chỉ số `1..n`. Các đầu mút L,R không nhất thiết xuất hiện trong tập điểm; dùng lower_bound(L) và upper_bound(R) để chọn đúng dải hạng.

Ví dụ này làm rõ một nguyên tắc: dùng lượt quét để xử lý một chiều, dùng cây để xử lý chiều còn lại. Nếu thêm nhiều điều kiện khác, phải xét số chiều chưa được giải quyết và chi phí cấu trúc tương ứng; không giả định một Fenwick một chiều trả mọi truy vấn nhiều chiều.

### Những mở rộng cần một mô hình khác

Nếu query ở ví dụ B hỏi số giá trị xuất hiện **đúng hai lần**, một dấu tại lần cuối không còn đủ. Một giá trị xuất hiện một lần và một giá trị xuất hiện nhiều lần đều đang đóng góp đúng một dấu.

Cần tìm một cách mã hóa khác hoặc chọn thuật toán khác, chẳng hạn duy trì tần suất của đoạn bằng một phương pháp phù hợp. Không thay một điều kiện ở đoạn đọc kết quả mà chưa đổi dữ liệu đang lưu.

## 14. Lỗi về thời điểm và xử lý nhóm bằng nhau

### Dùng if thay while để kích hoạt

Một ngưỡng mới có thể làm nhiều phần tử cùng đủ điều kiện. Chỉ thêm một bản ghi rồi hỏi sẽ làm cây thiếu dữ liệu.

Mảng `[5,5,5]`, query k=4 toàn mảng phải nhận 3, không phải 1. Một nhóm giá trị trùng là ca phân biệt trực tiếp if và while.

### Dùng sai dấu trong điều kiện kích hoạt

`value>=k` giải bài không nhỏ hơn k, khác bài lớn hơn k. Các query có k đúng bằng giá trị mảng là bắt buộc để kiểm tra.

Không chỉ sinh ngưỡng nằm giữa hai giá trị phân biệt; những ca đó có thể cho cùng đáp án với cả hai dấu.

### Trả query ở giữa nhóm bằng khóa

Nếu dùng một danh sách sự kiện chung và comparator không chốt loại sự kiện khi bằng khóa, query có thể nhìn thấy một vài phần tử bằng k nhưng chưa thấy những phần tử bằng k khác.

Điều đó không tương ứng với cả điều kiện `>` lẫn `>=`. Tạo nhiều query cùng k và các phần tử bằng k ở nhiều vị trí giúp làm rõ việc kích hoạt có nhất quán không.

### Quét đầu phải chưa đủ xa

Query nội bộ `[left,right)` cần đã xử lý mọi vị trí nhỏ hơn right. Vòng `while(processed<right)` thêm các vị trí `processed`, rồi tăng processed.

Nếu chỉ quét tới `right-1` theo một quy ước khác mà chưa đổi đầu mút, có thể bỏ phần tử cuối. Nếu quét tới `processed<=right`, có thể nhận phần tử ngoài query hoặc truy cập a[n].

### Để r lớn lùi lại nhưng không hoàn tác

Bản last chỉ quét tiến, nên query phải có right không giảm. Nếu xử lý query theo thứ tự tùy ý rồi giữ các dấu của một tiền tố lớn hơn, một query r nhỏ sẽ bị ảnh hưởng của những lần xuất hiện sau nó.

Mảng `[1,2,1]`: nếu đã xử lý hết, dấu của 1 nằm ở vị trí cuối. Query đầu vào `[1,1]` phải trả 1, nhưng tổng dấu ở vị trí đầu lúc đó bằng 0.

Đây không phải lỗi segment tree. Cây đang trả đúng dữ liệu được đặt vào nó, còn dữ liệu ấy thuộc sai mốc quét.

### Coi việc đọc trước là cập nhật trước

Một query đầu xuất hiện trước mọi xử lý trong chương trình vẫn hỏi theo dữ liệu của mô hình đã chốt. Với mảng tĩnh, mọi phần tử mảng đã có, nhưng trạng thái quét chỉ kích hoạt những phần tử đúng ngưỡng hoặc đúng tiền tố.

Với bài có cập nhật thật theo thời gian, dữ liệu tương lai không có hiệu lực sớm. Cần phân biệt một phần tử của mảng tĩnh đang được **kích hoạt trong thuật toán** với một phép sửa dữ liệu thật của đề.

## 15. Lỗi về khóa, vị trí và thông tin trả lời

### Sắp giá trị làm mất vị trí gốc

Trong ví dụ A, sau sort mỗi bản ghi vẫn cần position ban đầu. Đánh dấu vị trí của nó trong danh sách đã sắp sẽ trả số lượng theo hạng giá trị, không phải theo đoạn vị trí mà query hỏi.

Một query toàn mảng có thể vẫn đúng dù lỗi này tồn tại. Cần các query đoạn hẹp có giá trị lớn nằm ở những vị trí không theo thứ tự tăng.

### Không tắt dấu cũ trong bài distinct

Đặt dấu 1 ở mọi lần gặp sẽ biến tổng đoạn thành số phần tử. Mảng toàn một giá trị với query dài hơn 1 phải trả 1, không phải độ dài đoạn.

Ngược lại, tắt dấu cũ rồi quên bật dấu mới sẽ làm giá trị biến mất hoàn toàn sau lần xuất hiện thứ hai.

### Khởi tạo last bằng 0 khi 0 là vị trí thật

Mã dùng -1 cho chưa xuất hiện, vì vị trí 0 có thể là một lần xuất hiện cũ hợp lệ. Một thiết kế 1-based có thể dùng 0 làm chưa xuất hiện, nhưng không được trộn hai quy ước.

Nếu dùng Fenwick thay segment tree trong bài B, vị trí cũ phải đổi sang chỉ số Fenwick 1-based trước khi cập nhật. `Fenwick.add(0,...)` có thể không tiến vì lowbit(0)=0.

### Làm mất những lần xuất hiện bằng nhau khi nén

Values chỉ chứa khóa phân biệt, còn a vẫn có n vị trí. Nếu unique luôn dãy vị trí, các l,r của đầu vào không còn chỉ tới những phần tử cũ.

Nén khóa cho last không phải xóa phần tử mảng.

### In trong vòng query đã sắp

Kết quả đúng nhưng in sai thứ tự vẫn sai hợp đồng đầu ra. Đặt id ngay khi đọc, giữ nó qua sort, ghi answer[id] rồi in theo id.

Tập query cùng đáp án không làm lộ lỗi này. Dùng nhiều đoạn và ngưỡng có kết quả khác nhau, đồng thời đưa chúng vào thứ tự ngược với lịch xử lý.

### So thứ tự các sự kiện bằng <=

Comparator của sort cần một quan hệ nghiêm ngặt. Hai bản ghi bằng khóa không được đồng thời đứng trước nhau do một phép <=.

Với hai danh sách riêng trong chương trình A, không cần phá hòa bằng id để có đáp án đúng. Nếu thêm id để đầu ra gỡ lỗi xác định hơn, nó không thay cho việc xử lý dấu bằng của điều kiện kích hoạt.

## 16. Bộ ca cho quét ngưỡng

Mỗi hàng là một trường hợp độc lập của ví dụ A.

| Mảng | Query `(l,r,k)` | Đáp án | Điều cần kiểm tra |
|---|---|---:|---|
| `[5]` | `(1,1,5)` | 0 | Không tính bằng ngưỡng |
| `[5]` | `(1,1,4)` | 1 | Một vị trí đủ điều kiện |
| `[5,5,5]` | `(1,3,4)` | 3 | Thêm đủ cả nhóm bằng nhau |
| `[5,5,5]` | `(1,3,5)` | 0 | Cả nhóm bằng ngưỡng vẫn chưa bật |
| `[-2,0,-2,7]` | `(1,3,-2)` | 1 | Số âm và dấu lớn hơn |
| `[9,1,8,2]` | `(2,3,5)` | 1 | Dùng vị trí gốc sau sort |
| `[1,2,3,4]` | `(2,4,10)` | 0 | Không có phần tử được kích hoạt |
| `[1,2,3,4]` | `(2,4,-1)` | 3 | Mọi phần tử trong đoạn được đếm |
| `[7,1,7,1]` | `(2,2,0)` | 1 | Đoạn một phần tử không phải cực đại toàn mảng |
| `[5,1,5,3,2,7]` | `(2,5,2)` | 2 | Ví dụ đầy đủ |

Đưa nhiều query cùng ngưỡng vào một test, xen giữa các ngưỡng cao hơn và thấp hơn ở đầu vào. Sau sort, mọi query cùng k phải được trả từ đúng cùng trạng thái mark, còn đầu ra vẫn theo thứ tự gốc.

### Các họ có công thức kiểm tra

- Mảng toàn x: query dài m trả m nếu x>k, ngược lại 0.
- k nhỏ hơn min toàn mảng: đáp án bằng độ dài đoạn.
- k không nhỏ hơn max toàn mảng: đáp án 0.
- Query một điểm: đáp án chỉ có thể là 0 hoặc 1 theo phép so trực tiếp.

Những họ này có thể mở rộng tới giới hạn lớn mà không cần chạy bản quét chậm trên mọi đoạn dài.

## 17. Bộ ca cho quét đầu phải và dấu lần cuối

Mỗi hàng là một trường hợp độc lập của ví dụ B.

| Mảng | Query | Đáp án | Điều cần kiểm tra |
|---|---|---:|---|
| `[7]` | `[1,1]` | 1 | Một phần tử |
| `[7,7,7]` | `[1,3]` | 1 | Dấu cũ phải được tắt |
| `[7,7,7]` | `[2,2]` | 1 | Một lần xuất hiện ở mốc r riêng |
| `[1,2,3,4]` | `[2,4]` | 3 | Mỗi giá trị có một dấu |
| `[1,2,1]` | `[1,1]` | 1 | Không dùng dấu cuối của toàn mảng quá sớm |
| `[1,2,1]` | `[2,3]` | 2 | Dấu ở r được tính |
| `[1,1,2,2,1]` | `[2,4]` | 2 | Cả hai giá trị lặp, lần cuối theo tiền tố |
| `[-1,1000000000,-1]` | `[1,3]` | 2 | Nén giá trị âm và lớn |
| `[1,2,1,3,2,1,4]` | `[4,7]` | 4 | Ví dụ đầy đủ |

Một tập query hữu ích cho cùng mảng là mọi đoạn không rỗng, rồi lặp lại vài đoạn. Sắp thứ tự đầu vào đảo ngược r để chắc lịch offline và id thật sự có tác dụng.

Hai query cùng r nhưng l khác nhau phải dùng cùng cấu hình cây. Không đặt lại các dấu theo từng l hoặc chạy lại mảng từ đầu cho mỗi query.

### Trường hợp không có query

Q=0 hợp lệ cho cả hai chương trình. Không có dòng đầu ra; việc chưa kích hoạt phần tử nào trong cây không phải lỗi vì không có trạng thái nào cần trả lời.

Nếu một thư viện có thêm API query đoạn rỗng, có thể định nghĩa kết quả bằng 0 cho bài đếm. Hai đề mẫu chỉ nhận đoạn không rỗng, nên không dùng một l,r sai để đánh giá như một ca hợp lệ của đầu vào.

## 18. Đối chiếu độc lập bằng bản quét trực tiếp

Với n nhỏ, mỗi query được tính từ mảng gốc, không cần sort:

- Bài A: duyệt i từ l tới r và cộng 1 nếu a_i>k.
- Bài B: đưa các a_i trong đoạn vào một set, lấy số khóa của set.

Cách này có thể tốn O(n) hoặc O(n log n) cho từng query, chỉ dùng cho miền nhỏ. Nó không chia sẻ lịch kích hoạt hay bảng last với bản tối ưu nên dễ phát hiện lỗi thời điểm.

Một quy trình đối chiếu:

1. Sinh mảng ngắn trên `{-1,0,1}` để tạo nhiều giá trị bằng nhau.
2. Với bài A, thử mọi đoạn và k trong `{-2,-1,0,1,2}`.
3. Với bài B, thử mọi đoạn không rỗng.
4. Hoán vị thứ tự query trước khi đưa vào chương trình tối ưu.
5. So mọi answer theo id gốc với bản quét.
6. Giữ query đầu tiên sai và các đối tượng vừa được thêm/tắt trước lúc nó được xử lý.

Có thể liệt kê đầy đủ các mảng n từ 1 tới 6 trên miền ba giá trị để bao phủ một miền nhỏ xác định. Sau đó bổ sung các giá trị như `-10^9`, `10^9` và các đầu mút 1,n nhằm kiểm tra miền khóa và chuyển chỉ số.

Không kết luận đã kiểm tra toàn bộ đề chỉ vì đã liệt kê mọi dữ liệu của một miền nhỏ. Nó có thể chưa bao phủ kích thước gây tràn, bộ nhớ hoặc một điều kiện chỉ phát sinh với lịch dài.

### Kiểm tra trạng thái tại mốc quét

Trên dữ liệu nhỏ có thể so trực tiếp mọi lá:

- Bài A: sau khi kích hoạt cho k, lá i phải là `a_i>k ? 1 : 0`.
- Bài B: sau khi xử lý r, với mỗi giá trị đã gặp phải có đúng một dấu tại vị trí lớn nhất nhỏ hơn r của nó.

Query từng điểm để đọc trạng thái cây nếu không muốn mở dữ liệu nội bộ. Với Fenwick, giá trị điểm bằng hiệu hai prefix; với segment tree, sum(i,i+1) cho dấu tại i.

Tổng dấu toàn mảng của bài A bằng số phần tử lớn hơn k. Tổng dấu toàn tiền tố của bài B bằng số giá trị phân biệt đã gặp. Hai bất biến có cùng dạng tổng nhưng đang kiểm tra hai ý nghĩa khác nhau.

Các lượt quét và ca kiểm tra trong bài được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 19. Tính chất kiểm tra và phép hoán vị đúng phạm vi

### Đổi thứ tự query không đổi đáp án của từng query

Hai bài đều dùng mảng tĩnh. Hoán vị query rồi đưa kết quả về đúng bản ghi ban đầu phải giữ nguyên đáp án cho mỗi câu hỏi.

Điều này kiểm tra việc lưu id và trạng thái quét được tổ chức đúng. Không yêu cầu mảng cây ở những thời điểm trung gian giống nhau nếu hai lịch xử lý khác nhau, chỉ yêu cầu mỗi query nhận đúng trạng thái mà nó cần.

### Đổi thứ tự phần tử cùng khóa kích hoạt

Trong bài A, các bản ghi phần tử có cùng value có thể đổi thứ tự mà không đổi kết quả, miễn trước mỗi query đã thêm đủ mọi phần tử thỏa dấu so sánh.

Nếu kết quả thay đổi khi đảo một nhóm value bằng nhau, kiểm tra có trả query ở giữa nhóm hoặc chỉ thêm một phần tử thay vì vòng while hay không.

Không hoán vị mảng gốc tùy ý rồi giữ các l,r cũ: query đoạn vị trí phụ thuộc thứ tự mảng. Hoán vị các bản ghi phục vụ lịch kích hoạt có giữ position khác với thay thứ tự dữ liệu của đề.

### Các quan hệ đơn điệu của bài A

Trên cùng đoạn, khi k tăng thì số phần tử lớn hơn k không thể tăng. Mở rộng đoạn không thể làm số lượng giảm.

Các câu trả lời nằm trong `0..r-l+1`. Query một điểm có giá trị đúng bằng k phải trả 0.

Những điều kiện này là cần, không đủ: một chương trình luôn trả 0 cũng thỏa nhiều cận và quan hệ đơn điệu. Cần kết hợp các ca đáp án biết trước hoặc bản quét trực tiếp.

### Các quan hệ đơn điệu của bài B

Mở rộng một đoạn không thể làm số giá trị phân biệt giảm. Mọi query không rỗng có đáp án trong `1..r-l+1`.

Với mảng toàn x, distinct luôn 1. Với mảng mọi giá trị khác nhau, distinct bằng độ dài đoạn.

Ở một mốc quét đã xử lý r phần tử, việc thêm vị trí r có thể giữ nguyên hoặc tăng số distinct của toàn tiền tố thêm 1. Nhưng dấu ở từng vị trí cũ có thể giảm từ 1 về 0; không kiểm tra mọi lá đều chỉ tăng trong lượt quét last.

## 20. Khi offline không đủ hoặc không phù hợp

### Cập nhật mảng thật sự giữa các query

Một giá trị a_i thay đổi làm query ở những thời điểm khác nhau nhìn các tập đủ điều kiện khác nhau. Hai cách chỉ quét trên một mảng tĩnh không tự quản lý được phiên bản đó.

Có thể tồn tại một hướng ngoại tuyến nhiều chiều, chia để trị theo thời gian, cấu trúc bền vững hoặc một cấu trúc trực tuyến phù hợp với yêu cầu cụ thể. Cần thiết kế thêm thời gian vào trạng thái hoặc quy tắc hiệu lực, không chỉ gắn timestamp rồi sort một khóa cũ.

### Truy vấn cần được trả ngay để giải mã dữ liệu sau

Không thể thu trước tập query thật nếu chưa biết đáp án trước. Việc mọi dòng đã nằm trong tệp vật lý không cho phép bỏ quy tắc giải mã của đề.

Một cấu trúc trả truy vấn trực tuyến có thể cần giữ thông tin phong phú hơn thay vì dùng một lượt quét duy nhất. Chọn hướng từ hợp đồng dữ liệu, không từ mong muốn dùng một mẫu offline đã quen.

### Tập kích hoạt không còn đơn điệu và không có cập nhật nhỏ

Bài A thuận lợi vì ngưỡng giảm chỉ thêm điểm. Bài B vẫn không hoàn toàn chỉ thêm dấu, nhưng mỗi phần tử quét làm thay nhiều nhất hai dấu và có bảng last chỉ rõ chúng.

Nếu đi theo một khóa mà mỗi bước cần thay lại phần lớn trạng thái, cận tổng có thể không còn tốt. Cần đếm số lần đối tượng hoặc dấu thật sự được sửa trên toàn lượt, thay vì chỉ thấy con trỏ quét tăng một lần.

### Đầu ra yêu cầu thông tin mà dấu đã bỏ đi

Last-marker giữ một đại diện cho mỗi giá trị nên không trả trực tiếp tần suất từng giá trị hoặc tổng mọi lần xuất hiện. Mark ngưỡng giữ những phần tử đủ điều kiện nhưng không tự lưu quan hệ giữa các cặp trong đoạn.

Một cây tổng tính chính xác các dấu đã lưu. Nếu dấu không còn mã hóa đủ câu hỏi, phải đổi biểu diễn hoặc thuật toán, không chỉ thay kiểu dữ liệu của cây.

## 21. Quy trình thiết kế một lượt quét offline với cây

1. Phát biểu chính xác mọi điều kiện mà một đối tượng phải thỏa để được đếm.
2. Tìm một khóa có thể dùng làm trục quét đơn điệu.
3. Viết bất biến: mỗi lá tại thời điểm trả query có ý nghĩa gì?
4. Xác định đầy đủ những cập nhật xảy ra khi con trỏ tiến một đối tượng.
5. Chốt dấu `<`, `<=`, `>` hoặc `>=`, và thứ tự xử lý khi khóa bằng nhau.
6. Chọn Fenwick hoặc segment tree cho phép toán còn lại theo vị trí hoặc tọa độ đã nén.
7. Giữ riêng giá trị, hạng nén, vị trí gốc và id query.
8. Tính tổng số lần cập nhật cây trên cả lượt, cộng chi phí sort, nén và truy vấn.
9. Đối chiếu các ca nhỏ có nhiều giá trị trùng và query đầu mút.
10. Kiểm tra dữ liệu có thật sự tĩnh và cho phép lịch tính ngoại tuyến.

Nếu nhận WA khi k bằng phần tử, kiểm tra lịch kích hoạt của nhóm bằng nhau. Nếu chỉ distinct sai khi một giá trị lặp về sau, kiểm tra dấu cũ và mốc r. Nếu mọi số đúng nhưng nằm sai dòng, kiểm tra id và vòng in cuối.

Nếu nhận TLE, kiểm tra cây có bị khởi tạo lại cho từng query, con trỏ có bị đưa về đầu, hoặc có một vòng quét cả đoạn còn sót trong hàm trả lời hay không. Một vòng while nằm trong vòng query vẫn có thể tuyến tính theo số lần kích hoạt, nhưng chỉ khi con trỏ không lùi và mỗi đối tượng thực sự được xử lý hữu hạn lần như đã chứng minh.

## 22. Câu hỏi tự kiểm tra

### Câu 1: Trong bài đếm a_i>k, Fenwick lưu theo giá trị hay theo vị trí?

**Gợi ý giải:** Theo vị trí gốc 1..n. Thứ tự quét đã giải điều kiện giá trị; cây còn cần đếm các vị trí nằm trong đoạn [l,r].

### Câu 2: Query dấu > tại k có được nhìn thấy các phần tử bằng k không?

**Gợi ý giải:** Không. Với hai danh sách riêng, điều kiện thêm là value>k. Nếu dùng một danh sách sự kiện, query phải đứng trước nhóm phần tử bằng khóa đó.

### Câu 3: Vì sao while kích hoạt trong vòng query không tạo O(nQ) lần thêm?

**Gợi ý giải:** Con trỏ phần tử chỉ tiến và mỗi vị trí được đánh dấu tối đa một lần. Tổng số lần chạy thân while trên toàn lượt không vượt n.

### Câu 4: Tại sao không tính distinct bằng tổng hai số distinct của hai đoạn con?

**Gợi ý giải:** Một giá trị có thể xuất hiện ở cả hai phía và bị tính trùng. Hai con số riêng không giữ thông tin giao nhau. Lượt quét last chuyển bài thành tổng các dấu đại diện đã có chứng minh khác.

### Câu 5: Trong quét đầu phải, tại sao chỉ giữ lần xuất hiện cuối là đủ?

**Gợi ý giải:** Với tiền tố đã xử lý tới r, một giá trị có mặt trong [l,r) khi và chỉ khi lần xuất hiện cuối của nó trong tiền tố không nhỏ hơn l. Dấu duy nhất đó đóng góp đúng một cho query.

### Câu 6: Có thể xử lý hết toàn mảng rồi trả mọi query distinct bằng cùng cấu hình dấu cuối không?

**Gợi ý giải:** Không. Lần xuất hiện sau r có thể kéo dấu ra ngoài đoạn query cũ. Mỗi query phải được hỏi tại đúng mốc đầu phải của nó.

### Câu 7: Cùng một right, có cần reset cây giữa hai query có left khác nhau không?

**Gợi ý giải:** Không. Chúng dùng cùng trạng thái dấu theo tiền tố. Cây trả tổng trên hai đoạn khác nhau, nên chỉ phần truy vấn thay đổi.

### Câu 8: Unique bảng values có được unique luôn mảng a không?

**Gợi ý giải:** Không. Values chỉ là tập khóa phục vụ ánh xạ. Mảng a phải giữ đủ n lần xuất hiện theo vị trí để các đoạn đầu vào còn ý nghĩa.

### Câu 9: Tại sao hai chương trình có thể đổi Fenwick và segment tree mà vẫn đúng?

**Gợi ý giải:** Cả hai ví dụ cuối cùng đều cần sửa dấu tại điểm và lấy tổng đoạn. Hai cấu trúc đáp ứng được phép toán đó. Tính đúng của đáp án còn dựa vào lịch quét và ý nghĩa dấu, không chỉ tên cây.

### Câu 10: Mảng có cập nhật theo thời gian thì chỉ đọc hết rồi sort query theo ngưỡng có đủ không?

**Gợi ý giải:** Không. Query phải nhìn đúng phiên bản mảng tại thời điểm của nó. Cần mô hình giữ hiệu lực theo thời gian hoặc một thuật toán khác, thay vì dùng nguyên lượt quét của mảng tĩnh.