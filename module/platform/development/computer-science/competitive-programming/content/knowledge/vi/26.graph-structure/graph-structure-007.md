# Tìm đường đi Euler và kiểm tra điều kiện tồn tại

Một bài yêu cầu đi qua mọi con đường đúng một lần là bài về **cạnh**, không phải yêu cầu ghé mỗi đỉnh đúng một lần. Đường đi Euler cho phép quay lại một đỉnh nhiều lần, nhưng mỗi cạnh của đồ thị phải được dùng đúng một lần.

Điều kiện bậc giúp xác định có thể ghép các lần vào, ra tại từng đỉnh hay không. Điều kiện liên thông bảo đảm các cạnh nằm trong một vùng có thể đi chung. Sau khi các điều kiện đó phù hợp, thuật toán Hierholzer dựng đường bằng cách đi theo các cạnh chưa dùng và chốt thứ tự khi quay lui.

Bài học giải thích cả đồ thị vô hướng và có hướng, rồi xây dựng đầy đủ lời giải vô hướng có cạnh song song và cạnh tự nối. Những điểm cần giữ rõ là: đối tượng được đánh dấu là **id cạnh**, đỉnh bắt đầu phải đúng và mọi cạnh phải được dùng, không chỉ các cạnh tới được từ một đỉnh bất kỳ.

## 1. Đường Euler là gì?

Trong bài này, đường Euler là một hành trình dùng mỗi cạnh của đồ thị đúng một lần. Có thể lặp đỉnh, không được lặp cạnh. Nếu đỉnh đầu trùng đỉnh cuối, ta có chu trình Euler hoặc đường Euler khép kín. Nếu hai đầu khác nhau, ta có đường Euler mở.

Một số tài liệu dành từ “đường Euler” cho cả hai dạng, một số tách thành đường mở và chu trình. Khi đọc đề, hãy kiểm tra yêu cầu có cho phép hai đầu trùng nhau không.

Ví dụ đồ thị tam giác có các cạnh 1-2,2-3,3-1. Dãy:

```text
1 2 3 1
```

là chu trình Euler: có ba cạnh, dùng đúng mỗi cạnh một lần, đỉnh 1 xuất hiện ở cả hai đầu.

Đồ thị đường thẳng 1-2-3 có đường Euler:

```text
1 2 3
```

không khép kín.

### Euler khác Hamilton

| Mục tiêu | Đối tượng phải xuất hiện đúng một lần |
|---|---|
| Euler | Mỗi cạnh |
| Hamilton | Mỗi đỉnh, với quy ước đầu–cuối tương ứng nếu là chu trình |

Không dùng visited theo đỉnh để cấm quay lại trong thuật toán Euler. Một đỉnh có thể cần được ghé nhiều lần để sử dụng mọi cạnh kề nó.

### Cạnh song song là các cạnh khác nhau

Hai cạnh cùng nối 1 và 2 có thể tạo hành trình:

```text
1 -> 2 -> 1
```

Lượt đi và lượt về dùng hai id khác nhau, dù cùng hai đầu. Nếu gộp chúng thành một cạnh hoặc đánh dấu theo cặp đỉnh, chương trình sẽ làm mất dữ liệu.

Một cạnh tự nối tại u cũng cần được dùng đúng một lần. Hành trình qua nó có đoạn `u,u`. Không bỏ tự nối chỉ vì hai đầu giống nhau.

## 2. Điều kiện bậc của đồ thị vô hướng

Trong một hành trình qua các cạnh, mỗi lần ghé một đỉnh ở giữa đường dùng một cạnh để vào và một cạnh khác để ra. Các lần sử dụng như vậy ghép thành từng cặp.

### Chu trình Euler

Đỉnh bắt đầu cũng là đỉnh kết thúc, nên không có đầu mút chưa ghép. Mọi đỉnh phải có bậc chẵn.

### Đường Euler mở

Tại đỉnh đầu có một lượt ra không đi kèm lượt vào trước đó. Tại đỉnh cuối có một lượt vào không đi kèm lượt ra sau đó. Hai đỉnh này có bậc lẻ; mọi đỉnh khác có bậc chẵn.

Vì vậy số đỉnh bậc lẻ phải là:

- 0: có thể có một đường Euler khép kín.
- 2: có thể có đường Euler mở, bắt đầu và kết thúc tại hai đỉnh lẻ.
- Giá trị khác: không có đường Euler dùng toàn bộ cạnh.

Từ “có thể” ở đây còn cần điều kiện liên thông ở phần tiếp theo.

### Tự nối đóng góp 2 vào bậc

Một cạnh tự nối u-u có hai đầu đều ở u. Nó tăng degree[u] thêm 2, không đổi tính chẵn lẻ.

Nếu lưu đồ thị vô hướng bằng:

```cpp
graph[u].push_back({v, id});
graph[v].push_back({u, id});
```

thì tự nối tạo hai mục trong cùng graph[u]. Khi ấy `graph[u].size()` đã phản ánh đúng bậc nếu mỗi cạnh được thêm theo quy tắc này.

Đừng sửa riêng tự nối thành chỉ một mục rồi vẫn dùng độ dài danh sách kề như bậc mà không điều chỉnh công thức.

## 3. Liên thông chỉ xét những đỉnh có cạnh

Giả sử m>0. Để một hành trình dùng hết cạnh, mọi đỉnh có bậc dương phải nằm trong cùng một thành phần liên thông.

Đỉnh cô lập không có cạnh cần sử dụng, nên không cản trở sự tồn tại đường Euler trên toàn bộ tập cạnh. Không yêu cầu hành trình ghé những đỉnh cô lập nếu đề chỉ hỏi Euler.

Ví dụ:

```text
1 -- 2 -- 3

4 (co lap)
```

có đường Euler `1,2,3`. Đỉnh 4 không xuất hiện vẫn đúng.

Ngược lại, hai tam giác rời nhau có mọi bậc đều chẵn nhưng không có một hành trình dùng cả hai tam giác. Điều kiện bậc một mình không đủ.

### Điều kiện đầy đủ cho vô hướng

Với m>0, tồn tại đường Euler khi và chỉ khi:

1. Mọi đỉnh có bậc dương liên thông với nhau.
2. Có đúng 0 hoặc 2 đỉnh bậc lẻ.

Với 0 đỉnh lẻ, đường khép kín. Với 2 đỉnh lẻ, đường mở có hai đầu chính là hai đỉnh đó.

### Chọn đỉnh bắt đầu

- Có 2 đỉnh lẻ: chọn một trong hai đỉnh lẻ.
- Không có đỉnh lẻ và m>0: chọn bất kỳ đỉnh có bậc dương.
- M=0: theo quy ước của bài này, đường chỉ gồm một đỉnh bất kỳ là lời giải dùng hết 0 cạnh; chọn đỉnh 1 vì n>=1.

Không mặc định bắt đầu tại 1 khi đỉnh 1 cô lập và các cạnh nằm ở vùng khác. Cũng không bắt đầu ở đỉnh chẵn khi đường mở phải có hai đầu lẻ.

Quy ước m=0 cần đọc theo đề thực tế. Có đề đặt m>=1 hoặc yêu cầu hành trình không rỗng; khi đó phần xử lý riêng phải phản ánh đúng điều kiện của đề.

## 4. Nếu đề cố định nguồn và đích

Những điều kiện cho phép chọn hai đầu tự do chưa đủ cho yêu cầu đi từ s tới t cụ thể.

Với đồ thị vô hướng và m>0:

| Số đỉnh lẻ | Điều kiện hai đầu được yêu cầu |
|---|---|
| 0 | Phải có s=t và s có bậc dương |
| 2 | Hai đỉnh lẻ phải chính là s và t, với s khác t |
| Khác 0 hoặc 2 | Không thể có lời giải |

Trong mọi trường hợp vẫn cần liên thông trên các đỉnh có cạnh. Nếu m=0, một hành trình không có cạnh chỉ đi từ s về chính s; nó không di chuyển sang một t khác.

Nếu chỉ cố định nguồn s, trường hợp hai đỉnh lẻ yêu cầu s là một trong hai. Trường hợp không có đỉnh lẻ, s phải nằm trong vùng có cạnh khi m>0.

Một đường Euler mở không thể đổi tùy ý điểm bắt đầu bằng cách xoay dãy như chu trình. Nó chỉ có thể được đi theo chiều ngược lại trong đồ thị vô hướng để đổi chỗ hai đầu.

## 5. Điều kiện cho đồ thị có hướng

Với mỗi đỉnh u, gọi out[u] là số cạnh đi ra, in[u] là số cạnh đi vào. Cạnh tự nối tăng cả hai thêm 1.

Một đỉnh ở giữa hành trình phải cân bằng số lần vào và ra. Do đó:

### Dạng khép kín

Mọi đỉnh thỏa:

\[
\operatorname{out}[u]=\operatorname{in}[u].
\]

Có thể bắt đầu ở một đỉnh có cạnh đi ra, nếu còn điều kiện liên thông phù hợp.

### Dạng mở từ s tới t

Có đúng hai đỉnh mất cân bằng:

\[
\operatorname{out}[s]-\operatorname{in}[s]=1,
\]

\[
\operatorname{in}[t]-\operatorname{out}[t]=1.
\]

Mọi đỉnh khác cân bằng. Không đỉnh nào được có chênh lệch trị tuyệt đối lớn hơn 1. Nguồn là đỉnh thừa một cạnh đi ra, đích là đỉnh thừa một cạnh đi vào.

Nếu mọi đỉnh đều cân bằng, trường hợp hợp lệ là khép kín; không ép chọn hai đỉnh khác nhau có độ lệch 0 làm đầu–cuối mở.

### Liên thông yếu cộng cân bằng là đủ

Bỏ hướng cạnh để xét liên thông. Mọi đỉnh có in+out>0 phải nằm trong một thành phần liên thông của đồ thị vô hướng tương ứng. Cùng với một trong hai mẫu cân bằng trên, đây là điều kiện đủ cho tồn tại đường Euler có hướng.

Không bỏ qua cân bằng rồi chỉ dùng liên thông yếu: một ngôi sao nhiều cạnh cùng đi ra có thể liên thông yếu nhưng không thể đi hết trong một hành trình.

Với dạng khép kín cân bằng, liên thông yếu trên vùng có cạnh kéo theo vùng đó liên thông mạnh. Có thể nhìn qua DAG nén SCC: một SCC nguồn có cạnh đi ra mà không có cạnh đi vào sẽ trái với tổng in=out trên toàn SCC. Vì DAG liên thông yếu không thể có nhiều SCC mà mọi SCC đều không có luồng chênh lệch như vậy, chỉ còn một vùng mạnh.

Với dạng mở, thêm một cạnh phụ t->s làm mọi đỉnh cân bằng và vẫn giữ liên thông yếu. Tìm chu trình Euler của đồ thị thêm cạnh, rồi cắt tại cạnh phụ sẽ cho đường từ s tới t. Cạnh phụ có id riêng, không gộp với một cạnh thật cùng hai đầu nếu đã tồn tại.

### Chọn nguồn đúng cho có hướng

Nếu có đỉnh out-in=1, phải bắt đầu tại nó. Nếu mọi đỉnh cân bằng và còn cạnh, chọn một đỉnh out>0. Nếu đề đã cố định s,t, kiểm tra đúng sự mất cân bằng của chính hai đỉnh đó, tương tự phân biệt đường mở và khép kín.

Không chỉ thay degree chẵn lẻ bằng out chẵn lẻ; đồ thị có hướng dùng **chênh lệch in/out**, không dùng tính chẵn lẻ riêng của từng số.

## 6. Hierholzer: chốt đường khi không còn cạnh để đi

Hierholzer dùng một stack biểu diễn hành trình đang xây. Tại đỉnh u ở đỉnh stack:

- Nếu còn cạnh chưa dùng đi ra hoặc kề u, chọn một cạnh, đánh dấu nó đã dùng và push đỉnh bên kia.
- Nếu không còn cạnh dùng được từ u, pop u và thêm u vào danh sách kết quả.
- Sau khi stack rỗng, đảo danh sách kết quả.

Mã giả:

```text
stack = [start]
answer = []

trong khi stack không rỗng:
    u = stack.back()
    bỏ các mục cạnh đã dùng khỏi vị trí đang xét của u

    nếu không còn cạnh dùng được:
        answer.push_back(u)
        stack.pop_back()
    ngược lại:
        chọn cạnh u-v có id e chưa dùng
        đánh dấu e đã dùng
        stack.push_back(v)

đảo answer
```

Không thêm một đỉnh vào đáp án cuối cùng chỉ vì vừa đi tới nó. Thứ tự chốt khi hết cạnh cho phép các chu trình nhỏ được ghép đúng vào nhau.

### Ý tưởng ghép chu trình

Ở dạng Euler khép kín, bắt đầu đi theo các cạnh chưa dùng. Điều kiện bậc bảo đảm một đoạn đi tối đa không thể kẹt ở một đỉnh khác nguồn của đoạn. Nó tạo một chu trình.

Nếu một đỉnh trên chu trình còn cạnh chưa dùng, tiếp tục tạo một chu trình khác từ đỉnh đó rồi chèn vào chu trình cũ. Lặp lại tới khi mọi cạnh được sử dụng. Stack và thứ tự pop thực hiện việc ghép này mà không cần chèn phần tử nhiều lần vào giữa một vector.

Dạng mở có thể được quy về khép kín bằng một cạnh phụ nối hai đầu, hoặc xử lý trực tiếp bằng cách chọn nguồn lẻ hay thừa cạnh ra đúng quy tắc. Mã bài chính dùng cách trực tiếp.
## 7. Vì sao được chọn cạnh bất kỳ mà không kiểm tra cầu?

Một cách dựng đường tham lam đơn giản là đi liên tục, in ngay các bước, và nếu kẹt thì báo thất bại. Nó có thể chọn sớm một cạnh dẫn tới đỉnh cuối rồi bỏ lại chu trình ở phía sau.

Hierholzer khác ở chỗ thứ tự pop mới quyết định thứ tự kết quả. Xét các cạnh:

```text
1-2
1-3
3-4
4-1
```

Hai đỉnh lẻ là 1 và 2. Bắt đầu tại 1 và chọn cạnh 1-2 trước sẽ tới 2 không còn cạnh. Thuật toán không báo thất bại và không in cố định tiền tố `1,2`. Nó pop 2 vào kết quả ngược, rồi tiếp tục các cạnh còn lại tại 1.

Chu trình 1-3-4-1 được ghép trước đoạn kết thúc 1-2. Kết quả cuối cùng có thể là:

```text
1 3 4 1 2
```

Vì vậy không cần phát hiện cầu sau mỗi lần xóa một cạnh để tránh dùng nó quá sớm. Việc trì hoãn thứ tự kết quả cho phép chọn bất kỳ cạnh chưa dùng nào khi các điều kiện Euler và điểm bắt đầu đã đúng.

Những cách dựng theo kiểu luôn tránh cầu trừ khi bắt buộc có thể giải bằng lập luận khác, nhưng nếu mỗi bước lại chạy một phép duyệt để kiểm tra cầu, thời gian có thể rất lớn. Đó không phải cài đặt tuyến tính của Hierholzer trong bài.

## 8. Id cạnh và con trỏ danh sách kề

Với đồ thị vô hướng, mỗi cạnh e nối u,v được lưu hai mục:

```cpp
graph[u].push_back({v, e});
graph[v].push_back({u, e});
```

Cả hai mục dùng chung used[e]. Khi chọn một hướng, đánh dấu used[e]=true ngay trước khi push đỉnh tiếp theo. Mục ngược được bỏ khi gặp lại sau đó.

Không dùng hai cờ độc lập cho hai hướng: một cạnh vô hướng chỉ được đi một lần, không phải mỗi hướng một lần.

### Con trỏ tránh quét lại từ đầu

Lưu nextIndex[u] là vị trí tiếp theo cần xét trong graph[u]. Mỗi khi gặp mục cạnh đã dùng hoặc chọn một cạnh mới, tăng chỉ số. Không giảm chỉ số khi quay lại u.

Tổng số lần tăng trên toàn đồ thị không vượt 2m. Nếu mỗi lần quay lại u lại quét danh sách từ đầu, một đỉnh bậc lớn có thể khiến nhiều mục đã dùng bị xét đi xét lại, mất cận O(n+m).

Không cần xóa phần tử đầu vector mỗi lần dùng cạnh. Thao tác xóa ở đầu dịch chuyển các phần tử còn lại; lặp nhiều lần có thể tốn thời gian bậc hai theo độ dài danh sách.

### Stack có thể cần m+1 khung

Khác với DFS đánh dấu mỗi đỉnh một lần, Hierholzer có thể push cùng một đỉnh nhiều lần theo các cạnh khác nhau. Chiều dài stack không bị chặn bởi số đỉnh n; trong trường hợp xấu có thể tới m+1.

Mảng visited theo đỉnh không dùng để giới hạn stack. Khi ước lượng bộ nhớ hoặc reserve, tính theo số lần đi cạnh. Bản cài đặt dùng vector động chứa các khung với đỉnh và id cạnh đã đưa ta vào khung đó.

## 9. Kiểm tra dùng hết cạnh có thể thay bước BFS liên thông

Sau khi đã kiểm tra số đỉnh lẻ và chọn nguồn đúng, chạy Hierholzer từ nguồn. Đếm số cạnh được đánh dấu hoặc kiểm tra số đỉnh được chốt.

Nếu dùng đủ m cạnh, đường thu được có m+1 đỉnh. Nếu chỉ dùng một phần, các cạnh còn lại nằm ngoài vùng được duyệt hoặc dữ liệu có lỗi; không có đường Euler trên toàn đồ thị từ nguồn đã chọn.

Với các điều kiện bậc đúng, cách này kiểm tra điều kiện liên thông trên vùng có cạnh mà không cần chạy thêm BFS trước. Nó vẫn phải đọc và xét toàn bộ dữ liệu cần thiết, không bỏ qua liên thông chỉ vì mọi bậc đã chẵn.

### Độ dài m+1 không đủ khi chưa kiểm tra bậc và nguồn

Xét đồ thị chỉ có 1-2 và 1-3. Có một đường Euler `2,1,3`, nhưng nếu cố bắt đầu ở đỉnh chẵn 1, thao tác đi rồi pop có thể tạo dãy sau khi đảo:

```text
1 3 2
```

Dãy có m+1=3 đỉnh nhưng không có cạnh 3-2. Việc đã đánh dấu đủ hai cạnh không sửa được nguồn sai và cách ghép không thỏa điều kiện Euler.

Vì vậy một cài đặt phải có cả ba phần:

1. Điều kiện bậc phù hợp.
2. Điểm bắt đầu đúng với các bậc và yêu cầu đề.
3. Xác nhận đã dùng toàn bộ cạnh.

Không tách một kiểm tra khỏi giả thiết giúp nó có ý nghĩa.

## 10. Bài toán hoàn chỉnh: Euler vô hướng với id cạnh

Cho đồ thị vô hướng n đỉnh, m cạnh. Cạnh thứ i trong đầu vào có id=i. Có thể có cạnh song song, cạnh tự nối và đỉnh cô lập.

Hãy tìm một hành trình dùng mỗi cạnh đúng một lần. Được tự chọn nguồn và đích. Chấp nhận cả đường mở lẫn khép kín. Nếu m=0, chấp nhận đường chỉ gồm đỉnh 1, không có cạnh.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000.
\]

### Dữ liệu vào

Dòng đầu chứa n,m. Mỗi dòng trong m dòng tiếp theo chứa u,v, biểu diễn một cạnh vô hướng, với số hiệu đỉnh trong đoạn 1 tới n.

### Dữ liệu ra

Nếu không có đường Euler, in một dòng `NO`.

Nếu có, in ba dòng:

1. `YES`.
2. M+1 đỉnh theo thứ tự hành trình.
3. M id cạnh theo đúng thứ tự sử dụng; nếu m=0, dòng này rỗng.

Id cạnh thứ i trên dòng ba phải nối đỉnh thứ i và i+1 trên dòng hai. Mỗi id từ 1 tới m phải xuất hiện đúng một lần. Nếu có nhiều lời giải, in bất kỳ lời giải nào.

### Ví dụ

Dữ liệu vào:

```text
4 5
1 2
2 3
3 1
1 2
2 2
```

Một kết quả hợp lệ:

```text
YES
1 2 3 1 2 2
1 2 3 4 5
```

Id 1 và 4 là hai cạnh khác nhau cùng nối 1 với 2. Id 5 là tự nối tại 2, được dùng một lần ở đoạn cuối `2,2`. Đỉnh 4 cô lập không cần xuất hiện.

Bậc của 1 là 3, bậc của 2 là 5, bậc của 3 là 2. Hai đỉnh lẻ là 1 và 2, đúng hai đầu của hành trình được in.

## 11. Cài đặt C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int id;
};

struct Frame {
    int vertex;
    int incomingEdge;
};

void printList(const vector<int>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<Edge>> graph(n + 1);
    vector<int> degree(n + 1, 0);

    for (int id = 1; id <= m; ++id) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back({v, id});
        graph[v].push_back({u, id});
        ++degree[u];
        ++degree[v];
    }

    vector<int> oddVertices;
    for (int u = 1; u <= n; ++u) {
        if (degree[u] % 2 != 0) {
            oddVertices.push_back(u);
        }
    }

    if (!oddVertices.empty() && oddVertices.size() != 2) {
        cout << "NO\n";
        return 0;
    }

    int start = 1;
    if (oddVertices.size() == 2) {
        start = oddVertices[0];
    } else {
        for (int u = 1; u <= n; ++u) {
            if (degree[u] > 0) {
                start = u;
                break;
            }
        }
    }

    vector<int> nextIndex(n + 1, 0);
    vector<char> used(m + 1, false);
    vector<Frame> callStack;
    callStack.reserve(m + 1);
    callStack.push_back({start, -1});

    vector<int> vertexOrder;
    vector<int> edgeOrder;
    vertexOrder.reserve(m + 1);
    edgeOrder.reserve(m);
    int usedCount = 0;

    while (!callStack.empty()) {
        int u = callStack.back().vertex;

        while (nextIndex[u] < static_cast<int>(graph[u].size()) &&
               used[graph[u][nextIndex[u]].id]) {
            ++nextIndex[u];
        }

        if (nextIndex[u] == static_cast<int>(graph[u].size())) {
            Frame done = callStack.back();
            callStack.pop_back();
            vertexOrder.push_back(done.vertex);
            if (done.incomingEdge != -1) {
                edgeOrder.push_back(done.incomingEdge);
            }
        } else {
            Edge edge = graph[u][nextIndex[u]];
            ++nextIndex[u];
            used[edge.id] = true;
            ++usedCount;
            callStack.push_back({edge.to, edge.id});
        }
    }

    if (usedCount != m ||
        static_cast<int>(vertexOrder.size()) != m + 1) {
        cout << "NO\n";
        return 0;
    }

    reverse(vertexOrder.begin(), vertexOrder.end());
    reverse(edgeOrder.begin(), edgeOrder.end());

    cout << "YES\n";
    printList(vertexOrder);
    printList(edgeOrder);
    return 0;
}
```

### Cạnh tới một khung được ghi lúc pop

Mỗi khung ngoài khung nguồn lưu id cạnh đã đưa ta vào đỉnh đó. Khi khung được chốt vào thứ tự ngược, ghi luôn incomingEdge. Đảo cả hai danh sách làm dãy id khớp với dãy đỉnh ở hướng cuối cùng.

Không thêm một id giả cho khung nguồn. Có m khung được tạo bởi m lần chọn cạnh và một khung ban đầu, nên kết quả hợp lệ chứa m cạnh và m+1 đỉnh.

### Đánh dấu trước khi push

Cạnh được đánh dấu trước khi đi sang đầu kia. Điều đó quan trọng với tự nối và hai mục biểu diễn một cạnh vô hướng: khi quay lại hoặc vẫn ở cùng một đỉnh, mục còn lại phải được nhận ra là đã dùng.

Không đánh dấu riêng một mục kề rồi chờ tới khi quay lui mới đánh dấu mục ngược. Cùng một id có thể bị chọn lại trước thời điểm đó.

### M=0 được xử lý tự nhiên

Không có đỉnh lẻ và không tìm thấy bậc dương nên start vẫn là 1. Stack chỉ chứa một khung, được pop thành vertexOrder=[1]. UsedCount=0=m, edgeOrder rỗng. Mã in YES, dòng đỉnh 1 và dòng cạnh rỗng, đúng quy ước đề.

### Đỉnh đầu tiên có thể cô lập

Nếu m>0 và không có đỉnh lẻ, vòng chọn start tìm một đỉnh có bậc dương, không giữ mặc định 1 khi nó cô lập. Nếu có hai đỉnh lẻ, một đỉnh lẻ tự nhiên có bậc dương và được chọn.

Những vùng có cạnh khác nguồn, nếu tồn tại, sẽ làm usedCount<m. Đó là lý do không cần một lượt BFS liên thông riêng trước khi chạy thuật toán này.

## 12. Vì sao kết quả đúng và có thời gian tuyến tính?

### Mỗi cạnh được sử dụng nhiều nhất một lần

Chỉ chọn cạnh khi used[id]=false. Ngay lúc chọn, đổi thành true. Hai mục kề của cùng cạnh cùng đọc một cờ, nên không có lần chọn thứ hai. Mỗi khung mới gắn với đúng một id chưa dùng trước đó.

### Thứ tự pop ghép được đường Euler

Với bậc và nguồn hợp lệ, việc đi theo các cạnh chưa dùng có thể được hiểu là tạo những đoạn khép kín và ghép chúng vào hành trình chính. Một đỉnh chỉ được chốt khi không còn cạnh chưa dùng ở đó.

Các chu trình được tạo từ một vị trí của hành trình được chèn đúng vị trí đó qua thứ tự quay lui. Đảo thứ tự chốt cho dãy bước đi liên tiếp, không bỏ các cạnh của chu trình chỉ vì đã từng tới lại cùng đỉnh.

Với trường hợp mở vô hướng, có thể thêm một cạnh phụ nối hai đỉnh lẻ để mọi bậc chẵn, dùng lập luận chu trình rồi bỏ cạnh phụ. Bắt đầu trực tiếp tại một đỉnh lẻ là cách dựng tương ứng mà không cần thêm cạnh vào mã.

### Xác nhận dùng đủ cạnh cho kết quả toàn đồ thị

Nếu usedCount=m, mọi cạnh đều nằm trong phần thuật toán đã sử dụng. Kết hợp việc không dùng lặp và thứ tự ghép đúng, ta có hành trình Euler trên toàn bộ tập cạnh.

Nếu usedCount<m sau khi stack rỗng, còn cạnh ở một vùng có cạnh không nối được với start. Không có một hành trình từ start sử dụng cả hai vùng, nên không tồn tại đường Euler đáp ứng bài.

Nếu số đỉnh lẻ không bằng 0 hoặc 2, điều kiện cần đã sai và mã trả NO trước khi dựng. Như vậy mọi kết luận có hoặc không đều có căn cứ, không dựa riêng vào độ dài dãy pop.

### Độ phức tạp

Mỗi nextIndex[u] chỉ tăng. Tổng số mục danh sách kề là 2m; mỗi mục được chọn hoặc bỏ qua một lần. Có tối đa m lần push do cạnh, m+1 lần pop và hai danh sách được đảo tuyến tính.

Khởi tạo, chọn nguồn và kiểm tra bậc cần O(n+m) gồm cả đọc đầu vào. Tổng thời gian:

\[
O(n+m).
\]

Danh sách kề, các mảng, stack và kết quả dùng O(n+m) bộ nhớ. Đầu ra có thể dài theo m, nên không thể hứa thời gian dựng và in độc lập với số cạnh.

Degree lớn nhất không vượt 2m theo ràng buộc này; các id và chỉ số đều vừa int. Nếu đề còn yêu cầu cộng trọng số hoặc đếm cặp, phải kiểm tra kiểu số của đại lượng thêm vào riêng.
## 13. Chuyển cài đặt sang đồ thị có hướng

Phần stack, con trỏ, cờ used, ghi incomingEdge và đảo kết quả có thể giữ nguyên. Hai thay đổi bắt buộc là cách lưu cạnh và cách chọn nguồn theo bậc vào, ra.

### Chỉ lưu chiều được phép đi

Thay phần dựng đồ thị vô hướng bằng:

```cpp
vector<vector<Edge>> graph(n + 1);
vector<int> inDegree(n + 1, 0);
vector<int> outDegree(n + 1, 0);

for (int id = 1; id <= m; ++id) {
    int u, v;
    cin >> u >> v;
    graph[u].push_back({v, id});
    ++outDegree[u];
    ++inDegree[v];
}
```

Mỗi id chỉ nằm trong danh sách đi ra của đầu cạnh. Không thêm mục v->u. Với tự nối, tăng cả inDegree[u] và outDegree[u] một đơn vị và lưu một mục đi ra.

### Kiểm tra mẫu mất cân bằng và chọn nguồn

Thay toàn bộ phần tìm oddVertices và chọn start của mã vô hướng bằng:

```cpp
int startCandidate = -1;
int endCandidate = -1;
bool validDegrees = true;

for (int u = 1; u <= n; ++u) {
    int difference = outDegree[u] - inDegree[u];

    if (difference == 1) {
        if (startCandidate != -1) {
            validDegrees = false;
        }
        startCandidate = u;
    } else if (difference == -1) {
        if (endCandidate != -1) {
            validDegrees = false;
        }
        endCandidate = u;
    } else if (difference != 0) {
        validDegrees = false;
    }
}

if ((startCandidate == -1) != (endCandidate == -1)) {
    validDegrees = false;
}

if (!validDegrees) {
    cout << "NO\n";
    return 0;
}

int start = 1;
if (startCandidate != -1) {
    start = startCandidate;
} else {
    for (int u = 1; u <= n; ++u) {
        if (outDegree[u] > 0) {
            start = u;
            break;
        }
    }
}
```

Đoạn mã chấp nhận đúng một đỉnh chênh +1 và một đỉnh chênh -1, hoặc không có đỉnh chênh nào. Không chấp nhận nhiều đỉnh +1, nhiều đỉnh -1 hoặc chênh lệch lớn hơn một về trị tuyệt đối.

Sau đó dùng lại vòng Hierholzer và kiểm tra usedCount==m, vertexOrder.size()==m+1. Cờ used theo id vẫn dùng được; với mỗi cạnh có hướng chỉ lưu một mục, con trỏ tiến qua mục đó đã đủ tránh chọn lại, nhưng giữ cờ giúp cùng một khuôn cài đặt vẫn rõ ràng.

Điều kiện dùng hết cạnh kiểm tra rằng mọi cạnh thực sự tham gia hành trình từ nguồn được chọn. Không cần chạy thêm một thuật toán SCC chỉ để xác nhận Euler có hướng nếu đã kiểm tra đúng bậc và dùng hết cạnh theo cách này.

### Ví dụ mất cân bằng đúng nhưng không có đường toàn đồ thị

Có hai cạnh tự nối tại hai đỉnh khác nhau:

```text
1 -> 1
2 -> 2
```

Mọi đỉnh cân bằng in=out, nhưng hai vùng có cạnh rời nhau. Hierholzer bắt đầu ở 1 chỉ dùng được một cạnh, nên usedCount<m và trả NO. Đây là kiểm tra cần có cả ở bản có hướng.

### Nếu nguồn–đích đã được cố định

Với s khác t, cần đúng out[s]-in[s]=1, out[t]-in[t]=-1 và mọi đỉnh khác cân bằng. Với s=t, mọi đỉnh phải cân bằng và s phải thuộc vùng có cạnh khi m>0. Sau đó chạy từ đúng s và vẫn kiểm tra dùng hết cạnh.

Đừng chỉ để thuật toán tự chọn một nguồn hợp lệ bất kỳ rồi so đỉnh cuối với t mà bỏ yêu cầu đỉnh đầu s. Điều kiện hai đầu là một phần của đề, cần được giữ từ bước khởi tạo.

Với m=0, chỉ có hành trình rỗng từ s về s. Nếu s khác t, không có đường Euler đáp ứng hai đầu đó.

## 14. Các cách sử dụng kết quả và giới hạn của bài Euler

### Ghép các chuỗi theo ký tự đầu, cuối

Cho một danh sách từ, cần xếp mọi từ đúng một lần sao cho ký tự cuối của từ trước bằng ký tự đầu của từ sau. Nếu một từ được xem là cạnh từ ký tự đầu tới ký tự cuối, bài toán trở thành tìm Euler có hướng trên các ký tự.

Id cạnh chính là vị trí của từ trong danh sách. Hai từ có cùng ký tự đầu và cuối vẫn là hai cạnh khác nhau; chúng không được gộp chỉ vì có cùng cặp đầu mút.

Sau khi tìm dãy id cạnh, in các từ theo thứ tự đó. Không cần một đường đi qua mỗi ký tự đúng một lần. Một ký tự có thể xuất hiện nhiều lần giữa các từ, tương ứng nhiều lần ghé cùng đỉnh.

Mô hình này chỉ đúng với quy tắc khớp ký tự đầu–cuối đã mô tả. Nếu đề đòi khớp nhiều ký tự hoặc có điều kiện khác trong nội dung từ, phải chọn trạng thái đỉnh chứa đủ phần cần khớp.

### Ghép đoạn có phần chồng nhau dài k-1

Với các chuỗi cùng độ dài k>=2, cần sắp sao cho hậu tố dài k-1 của chuỗi trước bằng tiền tố dài k-1 của chuỗi sau. Có thể tạo:

- Đỉnh là các tiền tố hoặc hậu tố dài k-1 xuất hiện.
- Mỗi chuỗi là một cạnh có hướng từ tiền tố của nó tới hậu tố của nó.

Một đường Euler đi qua mỗi cạnh, tức dùng mỗi chuỗi đầu vào một lần. Cần ánh xạ các chuỗi đỉnh sang id số và tính cả chi phí tạo, lưu các chuỗi trong phân tích, không chỉ báo O(n+m) theo ký hiệu của một đồ thị đã có sẵn.

Nếu các chuỗi trùng nhau nhưng mỗi bản sao phải dùng một lần, chúng tiếp tục là các cạnh song song khác id. Nếu dữ liệu cần dùng mỗi chuỗi phân biệt thay vì mỗi lần xuất hiện, đó là một quy tắc đầu vào khác và phải xử lý trước.

### Đi qua mọi đường ít nhất một lần là bài khác

Nếu không tồn tại Euler mà đề vẫn cho phép lặp một số cạnh để đi hết đường, trả NO theo bài này chưa giải xong yêu cầu đó. Bài tối thiểu hóa chi phí để phủ mọi cạnh có thể cần bổ sung các lượt đi và dùng thuật toán khác theo loại đồ thị.

Tương tự, nếu phải ghé mọi đỉnh chứ không phải mọi cạnh, điều kiện bậc Euler không trả lời được. Hãy giữ đúng đối tượng mà đề yêu cầu phủ.

### Lựa chọn nhỏ nhất theo thứ tự từ điển

Mã chính được phép lấy bất kỳ cạnh chưa dùng nào và không bảo đảm một thứ tự đặc biệt. Nếu đề yêu cầu dãy đỉnh, dãy từ hoặc dãy id nhỏ nhất theo thứ tự từ điển, cần chọn đúng quy tắc ưu tiên, điểm bắt đầu và chứng minh cách ghép đáp ứng tiêu chí đó.

Sắp xếp danh sách kề có thể là một phần của một lời giải có tiêu chí riêng, nhưng không tự suy ra mọi cách sắp đều cho cùng loại kết quả nhỏ nhất. Dãy đỉnh nhỏ nhất và dãy id cạnh nhỏ nhất cũng không phải cùng một mục tiêu khi có cạnh song song.

Nếu thêm bước sort, tính thêm tổng chi phí sắp xếp, có thể tới O(m log m) theo cận tổng quát. Không giữ nguyên lời khẳng định toàn bộ O(n+m) của mã không sắp xếp mà bỏ bước mới.

### Đổi hướng hoặc xoay kết quả

Với chu trình Euler, có thể bắt đầu tại một lần xuất hiện khác của cùng chu trình bằng cách xoay dãy cạnh và chỉnh dãy đỉnh tương ứng. Nhưng chỉ được chọn đỉnh có mặt trên chu trình; không thể xoay để bắt đầu ở một đỉnh cô lập.

Với đường Euler mở vô hướng, đảo toàn bộ thứ tự các đỉnh và cạnh đổi chỗ hai đầu và vẫn hợp lệ. Với đường có hướng, đảo dãy không tự tạo một đường hợp lệ: các cạnh có thể không cho đi chiều ngược.

Không sửa điểm bắt đầu của một đường mở bằng cách cắt ở giữa rồi ghép vòng như chu trình. Hai đầu khác nhau khiến bước nối phần cuối với phần đầu có thể không tồn tại.

## 15. Những lỗi thường gặp

| Lỗi hoặc giả định | Hệ quả | Cách sửa |
|---|---|---|
| Cấm quay lại đỉnh bằng visited[u] | Bỏ mất nhiều hành trình Euler hợp lệ | Đánh dấu theo id cạnh, cho phép lặp đỉnh |
| Gộp cạnh song song thành một cạnh | Không dùng đủ từng cạnh đầu vào | Mỗi cạnh có id riêng |
| Hai hướng vô hướng dùng hai cờ khác nhau | Một cạnh có thể được đi hai lần | Hai mục kề dùng chung used[id] |
| Đánh dấu sau khi quay lui | Cạnh có thể bị chọn lại trước đó | Đánh dấu ngay khi chọn trước push |
| Tự nối chỉ tăng bậc một | Sai số đỉnh lẻ | Tự nối vô hướng đóng góp bậc 2 |
| Chỉ kiểm tra 0 hoặc 2 đỉnh lẻ | Chấp nhận nhiều vùng có cạnh rời nhau | Kiểm tra liên thông hoặc dùng hết cạnh |
| Luôn bắt đầu tại 1 | Có thể chọn đỉnh cô lập hoặc sai đầu lẻ | Chọn theo điều kiện bậc và đề |
| Chỉ kiểm tra kết quả có m+1 đỉnh | Nguồn hoặc bậc sai vẫn có thể tạo dãy không liền cạnh | Giữ cả điều kiện bậc, nguồn và dùng đủ cạnh |
| In cố định ngay khi đi theo cạnh | Kẹt sớm có thể bỏ chu trình cần ghép trước | Chốt khi hết cạnh rồi đảo |
| Quên đảo kết quả | Nhận thứ tự chốt thay vì thứ tự cần in | Đảo cả dãy đỉnh và dãy cạnh |
| Đảo đỉnh nhưng không đảo id cạnh | Hai dòng không còn tương ứng | Xử lý cả hai cùng quy ước |
| Mỗi lần tới u quét lại từ đầu graph[u] | Xét lại nhiều mục đã dùng, có thể quá chậm | Lưu nextIndex[u] tăng đơn điệu |
| Xóa phần tử đầu vector lặp lại | Dịch chuyển nhiều phần tử | Dùng con trỏ hoặc pop ở một đầu phù hợp |
| Reserve stack chỉ theo n rồi coi độ sâu tối đa là n | Đánh giá thiếu số khung của hành trình | Stack có thể tới m+1 vì đỉnh được lặp |
| Có hướng vẫn dùng điều kiện bậc chẵn lẻ | Không kiểm soát số lần vào, ra | Dùng out-in và liên thông vùng có cạnh |
| Thêm cạnh ngược cho đồ thị có hướng | Tạo hành trình ngoài đề | Chỉ lưu hướng thật |
| Bắt buộc mọi đỉnh liên thông kể cả cô lập | Loại lời giải đúng trên toàn bộ tập cạnh | Chỉ xét đỉnh có cạnh, trừ quy tắc đề khác |
| Bỏ qua m=0 | Có thể không tìm được nguồn hoặc in sai độ dài | Dùng quy ước hành trình rỗng rõ ràng |

Nếu kết quả có đúng độ dài nhưng một cặp đỉnh liên tiếp không có cạnh tương ứng, hãy kiểm tra điều kiện bậc và nguồn trước khi chỉ sửa thao tác đảo. Nếu số cạnh dùng bị thiếu, hãy kiểm tra các vùng rời nhau, việc lưu id và con trỏ đã bỏ nhầm cạnh hay chưa.

Đỉnh cô lập và cạnh tự nối là hai tình huống khác nhau. Đỉnh cô lập không có việc gì phải sử dụng; đỉnh chỉ có tự nối vẫn có cạnh cần nằm trong hành trình toàn đồ thị.

## 16. Bộ ca tự kiểm thử cho bản vô hướng

Mỗi ca trong bảng là một đồ thị độc lập.

| Ca | Cấu trúc | Kết luận | Điều kiểm tra |
|---|---|---|---|
| Không cạnh | n>=1, m=0 | YES, một đỉnh và dãy cạnh rỗng | Quy ước đường rỗng |
| Một cạnh | 1-2 | YES, hai đầu là 1 và 2 | Hai đỉnh lẻ |
| Một tự nối | Một cạnh 1-1 | YES, đỉnh [1,1], một id | Tự nối dùng một lần nhưng tăng bậc 2 |
| Hai cạnh song song | Hai id nối 1-2 | YES, khép kín | Không gộp hoặc dùng lặp cùng id |
| Đường ba đỉnh | 1-2,2-3 | YES, bắt đầu ở 1 hoặc 3 | Không chọn đỉnh chẵn 2 làm nguồn |
| Tam giác | 1-2,2-3,3-1 | YES, khép kín | Mọi bậc chẵn |
| Sao ba nhánh | 1-2,1-3,1-4 | NO | Có bốn đỉnh lẻ |
| Hai tam giác rời nhau | Mỗi vùng một chu trình | NO | Bậc đúng nhưng dùng không hết cạnh |
| Chu trình kèm cô lập | Tam giác ở 2,3,4; đỉnh 1 cô lập | YES, nguồn thuộc tam giác | Không mặc định nguồn là 1 |
| Chu trình có đuôi | Tam giác tại 1 và cạnh 1-4 | YES, hai đầu là 1,4 | Ghép chu trình trước khi kết thúc |
| Nhiều tự nối tại một đỉnh | Mọi cạnh nối u với chính u | YES | Lặp đỉnh và stack theo số cạnh |
| Tự nối ở hai vùng | Tự nối tại 1 và tại 2, không cạnh nối | NO | Đỉnh có tự nối không phải cô lập |
| Đường dài | Chuỗi nhiều cạnh | YES, dùng mọi id đúng một lần | Không dùng đệ quy sâu |
| Nhiều cạnh tại một đỉnh | Bậc rất lớn, điều kiện Euler đúng | YES | Con trỏ tránh quét lặp |

### Ca bậc đúng nhưng không liên thông

Dữ liệu vào:

```text
6 6
1 2
2 3
3 1
4 5
5 6
6 4
```

Kết quả:

```text
NO
```

Mỗi đỉnh đều có bậc 2. Tuy nhiên, không có cạnh đi từ tam giác thứ nhất sang tam giác thứ hai. Thuật toán chỉ dùng được ba trong sáu cạnh từ một nguồn, nên phải từ chối.

### Ca nguồn mặc định 1 bị cô lập

Dữ liệu vào:

```text
4 3
2 3
3 4
4 2
```

Một kết quả hợp lệ:

```text
YES
2 3 4 2
1 2 3
```

Có thể chọn nguồn 3 hoặc 4 và một chiều khác quanh tam giác. Điều cần kiểm tra là dùng đủ ba cạnh, không phải buộc dãy trùng một mẫu.

### Kiểm tra kết quả bằng chính các id đã in

Với đầu ra YES của bài chính, có thể kiểm tra tuyến tính:

1. Có đúng m+1 đỉnh và m id cạnh.
2. Mỗi id thuộc đoạn 1 tới m và xuất hiện đúng một lần.
3. Mọi số hiệu đỉnh nằm trong đoạn 1 tới n.
4. Với mỗi i, cạnh mang id thứ i nối hai đỉnh liên tiếp thứ i và i+1 theo một trong hai chiều của cạnh vô hướng.

Với đồ thị có hướng, thay điều kiện cuối bằng đúng chiều từ đỉnh thứ i sang i+1. Tự nối yêu cầu hai đỉnh liên tiếp cùng bằng đầu mút đó.

Các điều kiện này kiểm tra trực tiếp một hành trình hợp lệ dùng mọi cạnh. Chỉ đếm độ dài, chỉ kiểm tra cạnh tồn tại giữa hai đỉnh hoặc chỉ kiểm tra mọi id xuất hiện đều chưa đủ riêng lẻ. Cần chắc chính id đó phù hợp với vị trí của nó trong dãy đỉnh.

Không so duy nhất với một đường mẫu vì có thể có rất nhiều lời giải Euler. Đổi thứ tự hàng xóm có thể đổi đáp án nhưng không đổi việc đồ thị có Euler hay không.

### Đối chiếu tồn tại bằng quay lui trên số cạnh nhỏ

Với m rất nhỏ, chẳng hạn m<=10, có thể viết một lời giải tham chiếu thử mọi hành trình theo id cạnh:

- Thử mỗi đỉnh làm nguồn nếu đề cho chọn nguồn tự do.
- Tại đỉnh hiện tại, chọn một cạnh chưa dùng có thể đi từ đó.
- Đánh dấu id, đi tới đầu kia và thử tiếp; khi quay lui, bỏ dấu đúng id.
- Thành công khi đã dùng đủ m cạnh, kèm điều kiện đỉnh cuối nếu đề có yêu cầu.

Cho phép lặp đỉnh, chỉ cấm lặp cạnh. Với vô hướng, một id được dùng theo một trong hai chiều khi kề đỉnh hiện tại; với có hướng, chỉ đi từ đầu ra tới đầu vào của cạnh theo định nghĩa u->v.

Không dùng visited[u] trong lời giải tham chiếu để cấm ghé lại u, vì như vậy đang kiểm tra một bài khác. Với m=0, áp dụng đúng quy ước đường rỗng đã chọn.

Quay lui có thể tốn thời gian theo số thứ tự cạnh, chỉ phù hợp ca nhỏ để đối chiếu kết luận YES/NO. Nó dùng định nghĩa trực tiếp, không dùng lại công thức bậc hoặc chính thuật toán Hierholzer đang kiểm tra.

### Ca riêng cho bản có hướng

Nên bổ sung:

- Một cạnh 1->2: nguồn phải là 1, đích là 2.
- Hai cạnh 1->2 và 2->1: đường khép kín hợp lệ.
- Các cạnh 1->2,1->3: liên thông yếu nhưng có độ lệch không hợp lệ, phải NO.
- Hai chu trình có hướng rời nhau: cân bằng nhưng phải NO.
- Một đường 1->2->3 với cạnh tự nối tại 2: hành trình hợp lệ vẫn đi đúng hướng và dùng tự nối một lần.
- Nguồn–đích cố định trái với mẫu mất cân bằng: phải NO dù có một đường Euler với hai đầu khác.

Một lỗi thêm cả hai hướng cho cạnh có hướng có thể không lộ trên dữ liệu vốn đã đối xứng. Vì vậy cần ca bất đối xứng, không chỉ các chu trình có cả cạnh ngược.

### Kiểm tra giới hạn và tính nhất quán

Một đồ thị có rất ít đỉnh nhưng rất nhiều cạnh song song hoặc tự nối kiểm tra đúng cận stack theo m. Một chuỗi dài kiểm tra bản lặp không phụ thuộc ngăn xếp gọi hàm. Một đỉnh có bậc lớn kiểm tra con trỏ không quay lại đầu danh sách.

Với mọi lời giải hợp lệ, số khung được tạo bằng số cạnh được chọn cộng một. Mỗi id chỉ làm tăng usedCount một lần, không tăng theo số mục đã bỏ qua trong danh sách kề.

Nếu hoán vị các dòng đầu vào, id cạnh thay đổi theo vị trí dòng. Khi so kết quả giữa hai dữ liệu đó, cần ánh xạ lại id tương ứng, không yêu cầu giữ nguyên dãy số id cũ. Các đầu mút và quy tắc mỗi cạnh một lần mới là điều được bảo toàn.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Một đường Euler có được ghé cùng một đỉnh nhiều lần không?

Có. Yêu cầu đúng một lần áp dụng cho cạnh. Cấm lặp đỉnh sẽ loại nhiều đường Euler hợp lệ và biến mục tiêu thành một loại bài khác.

### Câu 2. Vì sao vô hướng chỉ có thể có 0 hoặc 2 đỉnh lẻ?

Các lượt vào, ra ở giữa hành trình ghép thành cặp cạnh. Chỉ hai đầu của đường mở có một lượt không ghép; nếu đường khép kín thì không có đầu lẻ nào.

### Câu 3. Bậc đúng đã đủ chưa?

Chưa. Mọi đỉnh có cạnh phải nằm trong cùng vùng liên thông thích hợp. Hai tam giác rời nhau có bậc chẵn nhưng không có một hành trình dùng hết cạnh của cả hai.

### Câu 4. Đỉnh cô lập có làm mất Euler không?

Không theo bài dùng mọi cạnh và được chọn hai đầu tự do. Nó không có cạnh cần sử dụng. Nếu đề cố định nguồn ở đỉnh cô lập trong khi m>0, yêu cầu nguồn đó lại không thể đáp ứng.

### Câu 5. Cạnh tự nối vô hướng tăng bậc bao nhiêu và dùng bao nhiêu lần?

Nó tăng bậc của đỉnh thêm 2 vì có hai đầu tại đó, nhưng vẫn là một cạnh với một id và chỉ được dùng một lần.

### Câu 6. Vì sao Hierholzer không cần tránh cầu ở từng bước?

Nó không khóa thứ tự cuối cùng ngay khi đi qua một cạnh. Việc chốt khi không còn cạnh và đảo kết quả ghép các chu trình vào đúng vị trí. Điều này dựa vào bậc, nguồn và khả năng dùng hết cạnh hợp lệ.

### Câu 7. Dãy pop có m+1 đỉnh là đủ để báo YES không?

Không nếu trước đó chưa bảo đảm điều kiện bậc và chọn đúng nguồn. Một nguồn sai có thể tạo dãy đủ dài nhưng không có cạnh nối một cặp liên tiếp. Cần giữ toàn bộ bộ điều kiện.

### Câu 8. Tại sao dùng id cạnh thay vì cặp đỉnh?

Vì cạnh song song có cùng hai đầu nhưng là những cạnh phải sử dụng riêng. Id cũng cho hai mục kề của một cạnh vô hướng cùng đọc một cờ, tránh dùng cạnh đó theo cả hai chiều.

### Câu 9. Stack của Hierholzer có tối đa n phần tử không?

Không. Một đỉnh có thể được push nhiều lần theo các cạnh khác nhau, nên stack có thể chứa tới m+1 khung. Phân tích bộ nhớ phải tính theo số cạnh.

### Câu 10. Có hướng dùng tính chẵn lẻ của bậc được không?

Không. Nó dùng cân bằng in/out: mọi đỉnh cân bằng cho dạng khép kín, hoặc đúng một đỉnh out-in=1 và một đỉnh in-out=1 cho dạng mở, cùng điều kiện liên thông trên vùng có cạnh.

### Câu 11. Có thể đảo một đường Euler có hướng để đổi hai đầu không?

Không nói chung. Các cạnh có thể không cho đi theo chiều ngược. Phép đảo luôn giữ hợp lệ với vô hướng, còn có hướng cần chính các cạnh chiều ngược nếu muốn đi như vậy.

### Câu 12. Vì sao phải có nextIndex thay vì quét lại danh sách mỗi lần?

Để mỗi mục kề chỉ được xét một lần. Một đỉnh có thể được quay lại rất nhiều lần; quét lại từ đầu sẽ lặp công việc trên các cạnh đã dùng và có thể làm thời gian vượt tuyến tính.

Để giải một bài Euler, hãy xác định rõ dùng cạnh có hướng hay vô hướng, hai đầu có cố định không và m=0 được hiểu thế nào. Sau đó kiểm tra bậc, chọn nguồn đúng, dùng id cạnh trong Hierholzer và xác nhận đã sử dụng toàn bộ cạnh. Những điều kiện này đi cùng nhau để biến dãy quay lui thành một hành trình hợp lệ theo đúng yêu cầu.