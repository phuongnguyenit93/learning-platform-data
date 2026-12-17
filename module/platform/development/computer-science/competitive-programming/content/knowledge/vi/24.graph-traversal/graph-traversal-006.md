# Duyệt nhiều nguồn, nhiều thành phần và lưới

Một lần BFS từ một nguồn không bao phủ mọi dạng bài duyệt. Có bài yêu cầu khoảng cách tới nguồn gần nhất trong nhiều nguồn, có bài phải tìm tất cả vùng liên thông, và có bài không cho danh sách cạnh mà chỉ cho một lưới ô. Các tình huống này vẫn dùng những nguyên tắc của BFS hoặc DFS, nhưng cách khởi tạo, đánh dấu và sinh hàng xóm phải phù hợp.

Bài học kết hợp ba ý tưởng:

- Khởi tạo mọi nguồn ở khoảng cách 0 trong cùng một BFS.
- Bắt đầu thêm lượt duyệt ở các đỉnh chưa thăm để bao phủ mọi thành phần.
- Xem ô hợp lệ của lưới là đỉnh và sinh các bước đi khi cần.

Ta sẽ xây một chương trình C++17 vừa phân vùng lưới, vừa tính khoảng cách đến nguồn gần nhất, giữ một nguồn đạt khoảng cách ấy và khôi phục đường đi. Các trường hợp không có nguồn, vùng bị ngăn cách và ô tường được xử lý riêng để kết quả không bị hiểu nhầm.

## 1. Phân biệt ba mục tiêu

Gọi S là tập nguồn trên đồ thị không trọng số.

### 1.1. Khoảng cách đến một trong nhiều nguồn

Cần tính:

~~~text
d[v] = min khoảng cách(s, v), với s thuộc S
~~~

Nếu không nguồn nào tới được v, khoảng cách không tồn tại. Một cách cài đặt là dùng d[v] = −1 để đánh dấu chưa tới được.

Đây là khoảng cách gần nhất, không phải:

- Tổng khoảng cách từ mọi nguồn.
- Khoảng cách tới nguồn xa nhất.
- Khoảng cách riêng từ từng nguồn.
- Số nguồn có thể tới v.

Một mảng d chỉ giữ một giá trị min cho mỗi đỉnh. Những câu hỏi còn lại có thể cần thêm dữ liệu hoặc một thuật toán khác.

### 1.2. Tìm mọi thành phần liên thông

Trên đồ thị vô hướng, cần chia tập đỉnh thành các nhóm mà trong mỗi nhóm, mọi cặp có đường đi nối nhau.

Một lượt BFS hoặc DFS từ s tìm được thành phần chứa s. Muốn tìm tất cả, chạy thêm lượt từ mỗi đỉnh còn chưa thăm.

Các lượt này phục vụ phân nhóm, không đồng nghĩa với nhiều lần tính khoảng cách độc lập từ mọi nguồn.

### 1.3. Duyệt trên lưới

Lưới là một cách mô tả đồ thị ngầm:

~~~text
đỉnh = một ô hoặc một trạng thái tại ô
cạnh = một bước đi hợp lệ
~~~

Không nhất thiết dựng một danh sách cạnh tường minh. Với lưới 4 hướng, mỗi ô thử tối đa 4 ô kề, nên có thể sinh hàng xóm trực tiếp từ hàng và cột.

“Bài lưới” chưa xác định đủ thuật toán. Phải biết các bước đi có cùng chi phí không, tường có chặn không, có đường chéo không và trạng thái có chỉ là tọa độ hay còn yếu tố khác.

## 2. BFS nhiều nguồn trên đồ thị không trọng số

### 2.1. Khởi tạo tất cả nguồn trước khi chạy vòng lặp

BFS một nguồn đặt:

~~~text
d[s] = 0
đưa s vào hàng đợi
~~~

BFS nhiều nguồn đặt:

~~~text
với mọi s trong S:
    d[s] = 0
    đưa s vào cùng một hàng đợi

sau khi đã đưa đủ nguồn:
    bắt đầu xử lý hàng đợi
~~~

Mọi nguồn bắt đầu cùng thời điểm 0. Sau đó vẫn dùng quy tắc quen thuộc:

~~~text
khi lấy u khỏi hàng đợi:
    với mọi cạnh u -> v:
        nếu v chưa được phát hiện:
            d[v] = d[u] + 1
            đưa v vào hàng đợi
~~~

Đánh dấu v bằng cách gán d[v] ngay lúc đưa vào, không chờ tới lúc lấy ra. Nhờ vậy, một đỉnh chỉ được đưa vào một lần dù nhiều nguồn hoặc nhiều hàng xóm cùng có thể tới nó.

[Red Blob Games: Breadth First Search — multiple start points](https://www.redblobgames.com/pathfinding/distance-to-any/) minh họa cách đặt nhiều điểm xuất phát vào một hàng đợi để tính khoảng cách gần nhất và vùng được lan tới từ từng nguồn. Các nguyên tắc đó dùng được trên cả lưới lẫn đồ thị tổng quát.

### 2.2. Vì sao không chạy tuần tự rồi giữ visited?

Giả sử đồ thị là đường:

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5
~~~

Nguồn là 0 và 5. Kết quả đúng:

~~~text
d = [0, 1, 2, 2, 1, 0]
~~~

Nếu chạy BFS từ 0 trước và đánh dấu hết các đỉnh, sau đó chạy từ 5 nhưng không cho thăm lại, các đỉnh 3 và 4 có thể giữ khoảng cách 3 và 4 thay vì 2 và 1.

Nếu xóa toàn bộ visited trước mỗi nguồn, mỗi lần chạy riêng có thể đúng, rồi lấy min các đáp án. Nhưng với k nguồn, chi phí có thể thành O(k(n+m)).

BFS nhiều nguồn đưa mọi nguồn vào cùng lớp 0, cho phép các lớp lan ra xen kẽ theo khoảng cách. Tổng chi phí vẫn là O(n+m), cộng phần đọc và đưa danh sách nguồn vào hàng đợi.

### 2.3. Mã hàm tổng quát

Đồ thị dưới đây lưu các cạnh đi ra trong adjacency. Hàm dùng −1 cho đỉnh không tới được từ bất kỳ nguồn nào.

~~~cpp
#include <cassert>
#include <queue>
#include <vector>
using namespace std;

vector<int> multiSourceDistances(
    const vector<vector<int>>& adjacency,
    const vector<int>& sources
) {
    int n = static_cast<int>(adjacency.size());
    vector<int> distance(n, -1);
    queue<int> pending;

    for (int source : sources) {
        assert(0 <= source && source < n);

        if (distance[source] == 0) {
            continue; // Nguon lap lai.
        }

        distance[source] = 0;
        pending.push(source);
    }

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (int v : adjacency[u]) {
            if (distance[v] != -1) {
                continue;
            }

            distance[v] = distance[u] + 1;
            pending.push(v);
        }
    }

    return distance;
}
~~~

Danh sách nguồn có thể rỗng. Khi ấy không có đỉnh nào được đưa vào, và mọi khoảng cách giữ −1.

Các nguồn trùng nhau được bỏ qua ở bước khởi tạo. Điều này giữ bất biến một đỉnh được đưa vào hàng đợi tối đa một lần.

Hàm không kiểm tra nguồn có bị chặn hay không vì đồ thị tổng quát chưa có khái niệm tường. Nếu bài chỉ cho một tập trạng thái hợp lệ, phải kiểm tra nguồn thuộc tập ấy trước khi gọi hoặc trong bước khởi tạo phù hợp.

### 2.4. Lập luận đúng theo các lớp khoảng cách

Ban đầu, mọi nguồn có khoảng cách đúng bằng 0. Hàng đợi chứa toàn bộ lớp 0 trước các đỉnh được phát hiện ở lớp 1.

Giả sử lấy u với d[u] = k. Khi phát hiện v chưa thăm qua cạnh u→v, ta có một đường từ một nguồn tới v dài k+1.

Nếu v có đường ngắn hơn k+1, đỉnh ngay trước v trên một đường ngắn nhất sẽ có khoảng cách nhỏ hơn k và đã được xử lý trước u. Nó phải phát hiện v sớm hơn, mâu thuẫn với việc v chưa thăm.

Vì vậy, lần đầu gán d[v] đã cho đúng min khoảng cách từ tập nguồn. Hàng đợi FIFO và việc mọi nguồn được khởi tạo trước vòng lặp là hai phần thiết yếu của lập luận.

### 2.5. Cách hiểu qua siêu nguồn

Có thể hình dung thêm một đỉnh giả nối tới mọi nguồn bằng cạnh chi phí 0. Khoảng cách từ đỉnh giả chính là khoảng cách tới nguồn gần nhất.

Nhưng cạnh 0 không phải cạnh chi phí 1 của BFS thường. Cài đặt thực tế không cần thêm đỉnh giả: đưa trực tiếp các nguồn vào lớp 0.

Nếu thêm các cạnh đơn vị từ đỉnh giả rồi dùng BFS, đáp án tới mọi đỉnh gốc sẽ tăng 1 so với khoảng cách nhiều nguồn và cần xử lý độ lệch ấy. Không trộn hai cách diễn giải để gán sai khoảng cách ban đầu.

## 3. Lưu nguồn gần nhất và đường đi

Ngoài distance, có thể lưu:

~~~text
owner[v]  = một nguồn đạt distance[v]
parent[v] = đỉnh đứng trước v trên đường từ owner[v]
~~~

Khởi tạo với mỗi nguồn s:

~~~text
owner[s] = s
parent[s] = -1
distance[s] = 0
~~~

Khi phát hiện v từ u:

~~~text
distance[v] = distance[u] + 1
owner[v] = owner[u]
parent[v] = u
~~~

Lần theo parent từ v sẽ về một nguồn, vì khoảng cách giảm đúng 1 ở mỗi bước.

### 3.1. Nếu có nhiều nguồn gần ngang nhau

Ví dụ trên đường 0–1–2–3–4 với nguồn 0 và 4, đỉnh 2 cách cả hai nguồn 2 bước.

Khoảng cách 2 là duy nhất, nhưng owner có thể là 0 hoặc 4. Nó phụ thuộc thứ tự đưa nguồn vào hàng đợi và thứ tự duyệt hàng xóm.

Nếu đề chấp nhận bất kỳ nguồn gần nhất, giữ nguồn phát hiện đầu tiên là đủ. Nếu đề quy định ưu tiên theo mã nguồn hoặc một tiêu chí khác, phải thiết kế và chứng minh quy tắc phá hòa tương ứng.

Không gán đỉnh 2 vào cả hai owner trong một mảng đơn rồi coi đó là danh sách đầy đủ các nguồn gần nhất. Một owner chỉ biểu diễn một lựa chọn.

### 3.2. Vùng owner không phải thành phần liên thông của đồ thị

Hai đỉnh có thể cùng một thành phần nhưng thuộc hai nguồn khác nhau. Trên đường với nguồn ở hai đầu, các vùng lan ra gặp nhau trong cùng một thành phần.

Ngược lại, một thành phần không có nguồn sẽ không nhận owner nào, dù các đỉnh trong nó vẫn liên thông với nhau.

Do đó:

~~~text
owner[u] == owner[v]
~~~

không phải tiêu chí đúng để kiểm tra u và v liên thông trong toàn đồ thị. Cần nhãn component độc lập nếu bài hỏi điều đó.

### 3.3. Chi phí khôi phục đường

Một truy vấn chỉ đọc distance hoặc owner tốn O(1) sau tiền xử lý.

Khôi phục một đường có d cạnh cần O(d) bước và tạo d+1 đỉnh. Nếu phải in đường, riêng đầu ra cũng có độ dài đó. Không gộp thao tác PATH vào lời khẳng định “mọi truy vấn đều O(1)”.

Nếu v không tới được, parent[v] có thể vẫn bằng −1 giống một nguồn. Phải kiểm tra distance trước, không chỉ nhìn parent để kết luận v là nguồn.

## 4. Duyệt mọi thành phần

### 4.1. Một bộ nhãn riêng

Với đồ thị vô hướng, dùng:

~~~text
component[v] = -1 nếu chưa được gán
~~~

Sau đó:

~~~text
componentCount = 0

với mỗi đỉnh start:
    nếu component[start] != -1:
        bỏ qua

    bắt đầu BFS hoặc DFS từ start
    gán component của mọi đỉnh mới là componentCount
    lưu kích thước thành phần
    componentCount += 1
~~~

Giữ nhãn giữa các lượt; không khởi tạo lại cả mảng trong mỗi lượt.

Ví dụ:

~~~text
0 -- 1 -- 2       3 -- 4       5
~~~

Có ba thành phần với kích thước 3, 2 và 1. Nếu chỉ nguồn 0 được chọn, BFS nhiều nguồn từ tập {0} chỉ chạm thành phần đầu, nhưng lượt phân vùng vẫn phải tìm cả hai vùng còn lại.

### 4.2. Vì sao tổng vẫn O(n+m)?

Mỗi đỉnh được đưa vào một lượt đúng một lần. Mỗi bản ghi kề được xét khi đỉnh xuất phát được xử lý.

Với danh sách kề:

~~~text
tổng thời gian = O(n+m)
~~~

Không phải số thành phần nhân với n+m, vì những lượt sau bỏ qua các đỉnh đã gán.

Nếu xóa visited hoặc component trước mỗi gốc, ta vừa mất phân hoạch vừa có thể duyệt lặp cả vùng nhiều lần.

Cách chạy DFS từ các đỉnh còn chưa thăm để tìm thành phần vô hướng được trình bày trong [cp-algorithms: Finding Connected Components](https://cp-algorithms.com/graph/search-for-connected-components.html). BFS cũng dùng được cho cùng mục tiêu phân vùng khi không cần thứ tự vào–ra của DFS.

### 4.3. Đồ thị có hướng cần câu hỏi khác

Vòng ngoài BFS/DFS theo cạnh đi ra không tự cho thành phần liên thông mạnh. Với một cạnh 0→1:

- Bắt đầu từ 0 trước có thể thăm cả hai trong một lượt.
- Bắt đầu từ 1 trước sẽ tạo hai lượt.
- Hai đỉnh vẫn là hai thành phần liên thông mạnh.

Muốn liên thông yếu, bỏ hướng rồi xét đồ thị vô hướng tương ứng. Muốn liên thông mạnh, dùng thuật toán phù hợp như Kosaraju hoặc Tarjan.

BFS nhiều nguồn trên đồ thị có hướng vẫn tính đúng khoảng cách từ tập nguồn theo hướng cạnh. Nhưng không dùng những nhãn lượt duyệt ấy để suy ra liên thông mạnh.

## 5. Lưới như một đồ thị ngầm

Cho lưới có H hàng và W cột:

~~~text
0 <= row < H
0 <= col < W
~~~

Giả sử:

~~~text
# = tường, không đi vào
. = ô đi được
S = ô đi được và là nguồn
~~~

Đỉnh của đồ thị là những ô không phải #. Hai ô đi được kề cạnh tạo một bước đi chi phí 1.

Bốn độ lệch:

~~~text
U: (-1, 0)
D: ( 1, 0)
L: ( 0,-1)
R: ( 0, 1)
~~~

Với mỗi ô đang xét, thử bốn độ lệch, kiểm tra tọa độ trong biên rồi kiểm tra ô đích có đi được hay không.

Không cần tạo vector hàng xóm riêng cho mỗi ô. Tối đa bốn phép thử trên một ô là chi phí hằng.

### 5.1. Kiểm tra biên trước khi đọc lưới

Luồng an toàn:

~~~text
nr = row + dr
nc = col + dc

nếu nr hoặc nc ngoài lưới:
    bỏ qua

nếu grid[nr][nc] là tường:
    bỏ qua

xử lý ô hợp lệ
~~~

Không đọc grid[nr][nc] rồi mới kiểm tra nr, nc. Truy cập âm hoặc vượt số hàng/cột có thể gây lỗi chạy hoặc hành vi không xác định.

### 5.2. Số ô và số cạnh

Có tối đa H*W đỉnh và mỗi ô thử tối đa 4 hàng xóm:

~~~text
thời gian một lượt quét/duyệt: O(H*W)
bộ nhớ trạng thái theo ô: O(H*W)
~~~

Nếu có ít ô đi được nhưng đầu vào vẫn là H dòng, mỗi dòng W ký tự, riêng đọc và quét đầu vào đã tốn O(H*W).

Đối với bài chỉ cho danh sách một số ô hợp lệ trên miền tọa độ rất lớn, cách cấp cả bảng H*W có thể không phù hợp. Khi ấy cần biểu diễn thưa hoặc nén trạng thái theo dữ kiện cụ thể.

### 5.3. Di chuyển chéo là mô hình khác

Nếu đề cho 8 hướng, thêm bốn độ lệch chéo. Hai ô chỉ chạm ở góc có thể liên thông trong mô hình 8 hướng nhưng không liên thông trong mô hình 4 hướng.

Với đường chéo, phải kiểm tra đề có cho “cắt góc” qua hai tường kề cạnh hay không. Hai cách diễn giải tạo đồ thị khác nhau; không tự dùng một quy tắc quen thuộc thay cho đề bài.

Nếu bước chéo cũng tốn 1, BFS tối thiểu số bước theo 8 hướng. Nếu bước chéo tốn một chi phí khác, cần xem lại thuật toán đường đi.

### 5.4. Khoảng cách Manhattan chưa xét tường

Trên lưới 4 hướng không có chướng ngại:

~~~text
distance((r1,c1), (r2,c2))
    = |r1-r2| + |c1-c2|
~~~

Khi có tường, đường đi có thể phải vòng hoặc không tồn tại. Manhattan vẫn là một cận dưới cho số bước 4 hướng, nhưng không thay cho kết quả BFS.

Trên lưới:

~~~text
S#.
.#.
...
~~~

Nguồn ở (0,0), đích (0,2). Khoảng cách Manhattan là 2, còn đường đi hợp lệ phải xuống dưới, sang phải rồi đi lên, dài 6.

## 6. Ví dụ kết hợp nguồn và thành phần trên lưới

Xét lưới 3×7, dùng tọa độ từ 0:

~~~text
S..#..S
.#.#.#.
...#...
~~~

Cột 3 là tường ở cả ba hàng, nên có hai thành phần đi được: vùng trái và vùng phải. Mỗi thành phần có 8 ô và một nguồn.

Khoảng cách gần nhất:

~~~text
0  1  2  #  2  1  0
1  #  3  #  3  #  1
2  3  4  #  4  3  2
~~~

Ví dụ:

- Ô (2,2) cách nguồn (0,0) 4 bước.
- Ô (2,4) cách nguồn (0,6) 4 bước.
- Ô (0,0) và (0,6) không liên thông.
- Nguồn không thể lan qua cột tường để cạnh tranh ở vùng còn lại.

Nếu thay ký tự S ở góc phải bằng dấu .:

- Số thành phần vẫn bằng 2.
- Kích thước từng thành phần vẫn bằng 8.
- Các ô vùng phải không tới được từ tập nguồn.
- Khoảng cách những ô vùng trái không đổi.

Đây là ví dụ trực tiếp cho việc nhãn thành phần và trạng thái có nguồn tới được phải được lưu, diễn giải riêng.

## 7. Mã hóa tọa độ thành chỉ số

Để dùng các mảng một chiều:

~~~text
id = row*W + col
row = id/W
col = id%W
~~~

Với 0 ≤ row < H và 0 ≤ col < W, id nằm trong [0, H*W).

Nếu H*W có thể vượt kiểu int, phải nâng kiểu trước phép nhân và chọn kiểu chỉ số phù hợp. Viết một biến long long sau phép nhân int đã tràn không sửa được kết quả cũ.

Một kiểm tra trước cấp phát:

~~~cpp
long long cellCount = 1LL * H * W;
~~~

Chương trình bên dưới quy định H*W ≤ 1 000 000, nên sau khi kiểm tra có thể dùng id kiểu int.

### 7.1. Tránh nối nhầm cuối hàng sang đầu hàng

Với id một chiều, id+1 không luôn là ô bên phải. Nếu đang ở cột W−1, id+1 là đầu hàng tiếp theo.

Cách rõ ràng là tính row, col, áp dụng độ lệch và kiểm tra hai tọa độ trước khi mã hóa lại. Không chỉ kiểm tra 0 ≤ nextId < H*W để quyết định hai ô là kề ngang.

### 7.2. Có cần giữ bảng hai chiều không?

Có thể giữ lưới bằng vector<string> để đọc và kiểm tra ký tự tự nhiên, đồng thời giữ distance, component và parent bằng mảng một chiều.

Một phương án dùng toàn bộ mảng hai chiều cũng đúng. Chọn cách ít gây nhầm chỉ số trong lời giải và tính đủ chi phí cấp phát, không cần đổi sang một chiều chỉ vì tên “tối ưu”.

## 8. Thiết kế đầu ra không nhầm tường với ô chưa tới được

Cả tường và ô đi được chưa tới được đều có thể giữ distance = −1 trong mảng nội bộ. Đó không có nghĩa chúng là cùng một loại ô.

Khi trả lời truy vấn:

~~~text
nếu là tường:
    WALL
ngược lại nếu distance = -1:
    UNREACHABLE
ngược lại:
    trả khoảng cách hoặc thông tin nguồn
~~~

Với component:

~~~text
component = -1 trên tường
component >= 0 trên mọi ô đi được
~~~

Nếu so sánh trực tiếp component của hai tường, ta có −1 == −1. Không vì thế mà trả chúng thuộc cùng một vùng đi được. Phải kiểm tra hai ô đều hợp lệ trước.

SIZE trên tường được chương trình quy định bằng 0; đó là quy ước giao diện, không phải một thành phần tường được đếm chung với các vùng đi được.

Bảng lưới ban đầu cần được giữ nguyên trong code minh họa để luôn phân biệt tường, ô thường và nguồn. Nếu đánh dấu bằng cách sửa ký tự lưới trong một lời giải khác, phải bảo đảm các lượt phân vùng và tính khoảng cách sau đó vẫn có đủ thông tin cần thiết.


## 9. Chương trình C++17: phân vùng và khoảng cách trên lưới

Chương trình sau giữ riêng nhãn thành phần, khoảng cách, nguồn sở hữu và cha trên đường đi.

Các lệnh:

| Lệnh | Kết quả |
|---|---|
| COUNT | Số thành phần đi được |
| SIZE r c | Số ô trong thành phần chứa (r,c); tường trả 0 |
| SAME r1 c1 r2 c2 | YES nếu hai ô đều đi được và cùng thành phần |
| DIST r c | Khoảng cách gần nhất; WALL cho tường, UNREACHABLE nếu không có nguồn tới được |
| OWNER r c | Tọa độ một nguồn gần nhất; NONE nếu không có kết quả |
| PATH r c | Khoảng cách, nguồn sở hữu và một chuỗi bước từ nguồn tới ô; WALL hoặc UNREACHABLE khi phù hợp |

Đầu vào:

~~~text
H W Q
H dòng, mỗi dòng là một chuỗi W ký tự
Q dòng lệnh
~~~

Giả thiết:

- 1 ≤ H, W và H*W ≤ 1 000 000.
- 0 ≤ Q ≤ 200 000.
- Chỉ dùng ký tự #, . và S.
- Tất cả tọa độ truy vấn từ 0.
- Đi bốn hướng U, D, L, R, mỗi bước tốn 1.
- Mọi nguồn bắt đầu cùng thời điểm 0.
- Lưới và nguồn giữ nguyên sau khi tiền xử lý.

Với PATH tới ô tới được, đầu ra gồm ba dòng:

~~~text
khoảng cách
hàng cột của nguồn được chọn
chuỗi U/D/L/R đi từ nguồn tới ô đích
~~~

PATH tới chính nguồn có khoảng cách 0 và chuỗi bước rỗng ở dòng cuối. Không yêu cầu chuỗi bước nhỏ nhất theo thứ tự từ điển.

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

struct GridInfo {
    int height;
    int width;
    vector<string> grid;

    vector<int> component;
    vector<int> componentSize;

    vector<int> distance;
    vector<int> owner;
    vector<int> parent;
    vector<char> stepFromParent;

    bool inside(int row, int col) const {
        return 0 <= row && row < height
            && 0 <= col && col < width;
    }

    int id(int row, int col) const {
        return row * width + col;
    }

    bool isWall(int row, int col) const {
        return grid[row][col] == '#';
    }

    bool sameComponent(int rowA, int colA,
                       int rowB, int colB) const {
        if (isWall(rowA, colA) || isWall(rowB, colB)) {
            return false;
        }

        return component[id(rowA, colA)]
            == component[id(rowB, colB)];
    }

    string pathTo(int target) const {
        assert(distance[target] != -1);

        string path;
        path.reserve(distance[target]);

        for (int v = target; parent[v] != -1; v = parent[v]) {
            path.push_back(stepFromParent[v]);
        }

        reverse(path.begin(), path.end());
        return path;
    }
};

GridInfo analyzeGrid(const vector<string>& input) {
    int height = static_cast<int>(input.size());
    assert(height >= 1);

    int width = static_cast<int>(input[0].size());
    assert(width >= 1);

    long long cellCount = 1LL * height * width;
    assert(cellCount <= 1000000);
    int total = static_cast<int>(cellCount);

    for (const string& row : input) {
        assert(static_cast<int>(row.size()) == width);
        for (char cell : row) {
            assert(cell == '#' || cell == '.' || cell == 'S');
        }
    }

    GridInfo info;
    info.height = height;
    info.width = width;
    info.grid = input;

    info.component.assign(total, -1);
    info.distance.assign(total, -1);
    info.owner.assign(total, -1);
    info.parent.assign(total, -1);
    info.stepFromParent.assign(total, '?');

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};
    const char directionName[4] = {'U', 'D', 'L', 'R'};

    // Vector + head duoc dung nhu mot hang doi FIFO.
    vector<int> pending;
    pending.reserve(total);

    // Luot 1: gan thanh phan cho moi o di duoc.
    for (int row = 0; row < height; ++row) {
        for (int col = 0; col < width; ++col) {
            int start = info.id(row, col);

            if (info.isWall(row, col)
                || info.component[start] != -1) {
                continue;
            }

            int componentId =
                static_cast<int>(info.componentSize.size());
            info.componentSize.push_back(0);

            pending.clear();
            size_t head = 0;

            info.component[start] = componentId;
            pending.push_back(start);

            while (head < pending.size()) {
                int u = pending[head++];
                int currentRow = u / width;
                int currentCol = u % width;
                ++info.componentSize[componentId];

                for (int direction = 0; direction < 4;
                     ++direction) {
                    int nr = currentRow + dr[direction];
                    int nc = currentCol + dc[direction];

                    if (!info.inside(nr, nc)) {
                        continue;
                    }
                    if (info.isWall(nr, nc)) {
                        continue;
                    }

                    int v = info.id(nr, nc);
                    if (info.component[v] != -1) {
                        continue;
                    }

                    info.component[v] = componentId;
                    pending.push_back(v);
                }
            }
        }
    }

    // Luot 2: dua moi nguon vao cung lop khoang cach 0.
    pending.clear();
    size_t head = 0;

    for (int row = 0; row < height; ++row) {
        for (int col = 0; col < width; ++col) {
            if (info.grid[row][col] != 'S') {
                continue;
            }

            int source = info.id(row, col);
            info.distance[source] = 0;
            info.owner[source] = source;
            pending.push_back(source);
        }
    }

    // Chi bat dau lan sau khi da them tat ca nguon.
    while (head < pending.size()) {
        int u = pending[head++];
        int currentRow = u / width;
        int currentCol = u % width;

        for (int direction = 0; direction < 4;
             ++direction) {
            int nr = currentRow + dr[direction];
            int nc = currentCol + dc[direction];

            if (!info.inside(nr, nc)) {
                continue;
            }
            if (info.isWall(nr, nc)) {
                continue;
            }

            int v = info.id(nr, nc);
            if (info.distance[v] != -1) {
                continue;
            }

            info.distance[v] = info.distance[u] + 1;
            info.owner[v] = info.owner[u];
            info.parent[v] = u;
            info.stepFromParent[v] = directionName[direction];
            pending.push_back(v);
        }
    }

    return info;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int height, width, q;
    if (!(cin >> height >> width >> q)) {
        return 0;
    }

    assert(height >= 1 && width >= 1);
    assert(1LL * height * width <= 1000000);

    vector<string> grid(height);
    for (string& row : grid) {
        cin >> row;
        assert(static_cast<int>(row.size()) == width);
    }

    GridInfo info = analyzeGrid(grid);

    auto printOwner = [&](int cell) {
        int source = info.owner[cell];
        assert(source != -1);
        cout << source / width << ' ' << source % width << '\n';
    };

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        string command;
        cin >> command;

        if (command == "COUNT") {
            cout << info.componentSize.size() << '\n';
            continue;
        }

        if (command == "SAME") {
            int rowA, colA, rowB, colB;
            cin >> rowA >> colA >> rowB >> colB;
            assert(info.inside(rowA, colA));
            assert(info.inside(rowB, colB));

            bool same = info.sameComponent(rowA, colA, rowB, colB);
            cout << (same ? "YES" : "NO") << '\n';
            continue;
        }

        int row, col;
        cin >> row >> col;
        assert(info.inside(row, col));
        int cell = info.id(row, col);

        if (command == "SIZE") {
            if (info.isWall(row, col)) {
                cout << 0 << '\n';
            } else {
                int componentId = info.component[cell];
                cout << info.componentSize[componentId] << '\n';
            }
        } else if (command == "DIST") {
            if (info.isWall(row, col)) {
                cout << "WALL\n";
            } else if (info.distance[cell] == -1) {
                cout << "UNREACHABLE\n";
            } else {
                cout << info.distance[cell] << '\n';
            }
        } else if (command == "OWNER") {
            if (info.isWall(row, col) || info.owner[cell] == -1) {
                cout << "NONE\n";
            } else {
                printOwner(cell);
            }
        } else if (command == "PATH") {
            if (info.isWall(row, col)) {
                cout << "WALL\n";
            } else if (info.distance[cell] == -1) {
                cout << "UNREACHABLE\n";
            } else {
                cout << info.distance[cell] << '\n';
                printOwner(cell);
                cout << info.pathTo(cell) << '\n';
            }
        }
    }

    return 0;
}
~~~

### 9.1. Ví dụ có hai thành phần và hai nguồn

Đầu vào:

~~~text
3 7 10
S..#..S
.#.#.#.
...#...
COUNT
SIZE 2 2
SAME 0 0 2 2
SAME 0 0 0 6
DIST 2 2
OWNER 2 4
DIST 1 1
PATH 2 2
SIZE 0 3
OWNER 0 3
~~~

Đầu ra tương ứng:

~~~text
2
8
YES
NO
4
0 6
WALL
4
0 0
DDRR
0
NONE
~~~

PATH ở đây có ba dòng: 4, tọa độ nguồn 0 0 và chuỗi DDRR. Từ (0,0), đi xuống hai lần rồi sang phải hai lần tới (2,2), không qua tường.

Ô (1,1) chứa # nên DIST trả WALL. Toàn bộ hai thành phần trong ví dụ đều có nguồn, vì vậy không có ô đi được nào trả UNREACHABLE.

### 9.2. Ví dụ vùng không có nguồn

Đầu vào:

~~~text
1 5 5
S.#..
COUNT
DIST 0 4
SIZE 0 4
SAME 0 3 0 4
OWNER 0 4
~~~

Đầu ra:

~~~text
2
UNREACHABLE
2
YES
NONE
~~~

Các ô (0,3), (0,4) là một thành phần đi được, nhưng không có đường từ nguồn (0,0) qua tường (0,2). Nhãn component tồn tại dù distance và owner không tồn tại.

### 9.3. Hàng đợi bằng vector và chỉ số head

pending.push_back thêm vào cuối, pending[head++] lấy theo thứ tự đầu vào. Vì head chỉ tăng, đây là một hàng đợi FIFO.

Không dùng erase(pending.begin()) sau mỗi lần lấy đầu. Thao tác đó dịch các phần tử còn lại và có thể làm tổng chi phí thành bậc hai.

Vector giữ cả các id đã lấy cho tới khi clear hoặc kết thúc lượt. Mỗi lượt có tối đa H*W phần tử, nên bộ nhớ vẫn O(H*W). clear đặt size về 0 nhưng thường giữ capacity để dùng lại; không giải phóng rồi cấp lại hàng đợi cho từng thành phần.

Code không giữ tham chiếu tới một phần tử pending rồi dùng tiếp sau push_back. Nó đọc id và tọa độ vào biến cục bộ, nên không phụ thuộc hiệu lực tham chiếu khi vector tăng kích thước.

### 9.4. Hướng lưu trên parent

Khi phát hiện v từ u bằng hướng D, stepFromParent[v] = 'D' nghĩa đi từ u xuống v.

Khôi phục từ đích đi ngược theo parent thu được các bước của đường nguồn→đích theo thứ tự ngược. Code đảo chuỗi để in đúng.

Nếu muốn in đường từ đích về nguồn, phải đảo chiều từng hướng: U↔D, L↔R và dùng đúng thứ tự đi ngược. Chỉ đảo chuỗi nguồn→đích không biến nó thành chuỗi bước ngược hướng.

Một nguồn có parent = −1 và distance = 0. Một ô chưa tới được cũng có parent = −1 nhưng distance = −1. Hàm pathTo chỉ nhận ô có distance hữu hạn, nên không coi ô chưa tới được là nguồn.

## 10. Lập luận đúng cho chương trình kết hợp

### 10.1. Phân thành phần không bỏ sót vùng

Một lượt phân vùng chỉ thêm ô không phải tường qua một bước hợp lệ, nên mọi ô được gán trong lượt đều nối với ô bắt đầu.

Nếu trong cùng vùng còn ô chưa gán sau khi hàng đợi rỗng, xét một đường đi từ điểm bắt đầu tới ô đó. Bước đầu tiên từ ô đã gán sang ô chưa gán phải được vòng duyệt bốn hướng xét, nên ô kế tiếp đã được thêm. Điều này mâu thuẫn.

Vòng ngoài quét mọi tọa độ, nên tìm đủ các thành phần, kể cả thành phần không có nguồn. componentSize tăng đúng một lần cho mỗi ô được lấy ra trong thành phần.

### 10.2. Khoảng cách tới nguồn gần nhất

Mọi S được khởi tạo distance = 0 trước vòng lan. Các lớp sau được tạo bằng cách thêm đúng một bước từ một lớp trước, và queue FIFO xử lý các lớp theo thứ tự không giảm.

Theo lập luận ở mục 2, lần phát hiện đầu tiên của một ô cho khoảng cách ngắn nhất từ tập nguồn. Ô đã được gán không cần cập nhật lại.

Các ô không được phát hiện không có đường từ nguồn: nếu có, trên một đường ngắn nhất phải tồn tại cạnh từ ô đã phát hiện sang ô chưa phát hiện, và code đã xét cạnh ấy.

### 10.3. Owner và đường khôi phục

Ở nguồn, owner là chính nó. Khi v được phát hiện từ u, owner[v] = owner[u] và parent[v] = u.

Theo quy nạp, đường parent từ v đi về đúng owner[v], mọi bước đều hợp lệ và distance giảm 1. Độ dài đường bằng distance[v], nên owner ấy thực sự đạt khoảng cách gần nhất.

Các parent tạo thành một rừng đường đi với nhiều gốc là các nguồn. Những cây owner này không phải nhãn thành phần đi được, vì một thành phần có thể chứa nhiều nguồn.

### 10.4. Khi không có nguồn hoặc toàn tường

Nếu không có S, hàng đợi distance rỗng. Mọi ô đi được giữ distance = −1; phân thành phần vẫn đã hoàn tất.

Nếu toàn tường:

~~~text
COUNT = 0
SIZE trên mọi ô = 0
DIST = WALL
OWNER = NONE
SAME = NO, kể cả so một ô tường với chính nó
~~~

SAME trong giao diện hỏi hai ô có thuộc cùng một vùng đi được hay không. Tường không được coi là đỉnh của đồ thị ấy.

## 11. Thời gian, bộ nhớ và giới hạn số

Đặt N = H*W. Mỗi ô đi được được thêm tối đa một lần trong lượt component và tối đa một lần trong lượt distance. Mỗi lần xử lý thử 4 hướng.

Do đó:

| Công việc | Chi phí |
|---|---|
| Đọc, quét lưới và khởi tạo mảng | O(N) |
| Tìm mọi thành phần | O(N) |
| Tính khoảng cách nhiều nguồn | O(N) |
| COUNT, SIZE, SAME, DIST, OWNER | O(1) mỗi truy vấn |
| PATH có d bước | O(d+1), kể cả tạo và in đường |
| Bộ nhớ tiền xử lý | O(N) |

Nếu có nhiều PATH dài, tổng thời gian gồm tổng độ dài đường được yêu cầu. Không thể ghi O(N+Q) cho toàn chương trình nếu đầu ra đường đi có thể dài hơn nhiều.

Một đường ngắn nhất không lặp đỉnh, nên số bước không quá số ô đi được−1. Với N ≤ 1 000 000, distance, id và componentSize đều vừa int thông thường trong môi trường thi đấu.

Bộ nhớ thực tế có các thành phần:

- N ký tự lưới, cộng chi phí các string.
- Bốn mảng int dài N: component, distance, owner, parent.
- Một mảng char dài N: stepFromParent.
- pending có capacity tối đa N id.
- componentSize có tối đa N số nguyên.
- Lưới đầu vào trong main vẫn tồn tại ngoài bản sao info.grid trong code minh họa.
- Chuỗi PATH khi khôi phục và chi phí quản lý container.

Nếu int dùng 4 byte, riêng bốn mảng int chiếm khoảng 16N byte. Cần cộng mọi phần còn lại để so giới hạn. Có thể chuyển quyền sở hữu lưới để tránh một bản sao, hoặc bỏ owner/parent/step khi đề không dùng chúng; đó là lựa chọn theo nhu cầu thực tế.

Không cần dựng adjacency với tối đa 4N bản ghi trong bài này. Sinh bốn hàng xóm từ tọa độ đã cung cấp cùng thông tin với ít dữ liệu lưu hơn.

Phép 1LL*height*width được kiểm tra trước khi ép sang int. Các assert mô tả giả thiết và giúp gỡ lỗi; khi đổi giới hạn, phải sửa cả kiểu và phân tích, không chỉ tăng hằng số cấp phát.

## 12. Phá hòa giữa các nguồn

### 12.1. Đề chỉ cần một nguồn gần nhất

Khi không có yêu cầu ưu tiên, bất kỳ nguồn đạt distance đều hợp lệ. Không ghi đè owner của một ô đã phát hiện; code giữ một lời giải ngắn nhất và một parent nhất quán.

Thứ tự duyệt U, D, L, R có thể làm đổi đường được chọn giữa các đường cùng độ dài. Khoảng cách không đổi.

### 12.2. Ưu tiên nguồn có mã nhỏ nhất

Trong mô hình này, mọi nguồn đều bắt đầu ở 0, mọi bước có chi phí 1 và một đỉnh được đánh dấu khi đưa vào queue.

Nếu đưa các nguồn theo thứ tự ưu tiên tăng dần vào một queue FIFO, thứ tự chủ sở hữu trong mỗi lớp khoảng cách cũng không giảm theo ưu tiên:

1. Lớp 0 đã được sắp theo nguồn.
2. Xử lý cả một lớp theo FIFO, các đỉnh do một nguồn ưu tiên sớm phát hiện được đưa vào lớp sau trước các đỉnh do nguồn ưu tiên muộn phát hiện.
3. Một ô chung được chốt bởi ứng viên của nguồn ưu tiên sớm nếu cả hai đạt cùng khoảng cách ngắn nhất.

Vì vậy, khởi tạo nguồn theo thứ tự ưu tiên là đủ để chọn nguồn ưu tiên nhất trong các nguồn gần nhất cho BFS đơn vị đồng thời này. Không cần sắp mọi hàng xóm chỉ để chọn owner; thứ tự hàng xóm chủ yếu ảnh hưởng đường cụ thể trong cùng owner.

Code quét S theo hàng rồi cột. Do đó, khi hòa, nó chọn nguồn có tọa độ nhỏ nhất theo thứ tự từ điển (so hàng trước, rồi cột) trong các nguồn đạt khoảng cách min.

Không diễn giải thành “nhỏ nhất ở cả hai tọa độ” theo thứ tự từng phần. Ví dụ (0,9) được ưu tiên trước (1,0), dù cột 9 lớn hơn cột 0.

### 12.3. Khi điều kiện ban đầu thay đổi

Nếu nguồn có thời điểm bắt đầu khác nhau, cạnh có trọng số khác nhau hoặc luật ưu tiên phức tạp hơn, chứng minh theo lớp 0 ở trên không còn áp dụng nguyên vẹn.

Một ứng viên có thể cần được so bằng cặp (khoảng cách, ưu tiên nguồn), và cách mở rộng phải cho phép xử lý đúng các cải thiện. Với trọng số không âm, hàng đợi ưu tiên là một hướng; với trọng số 0/1 cần xét deque và quy tắc nới lỏng phù hợp.

Không áp một khẳng định về BFS đơn vị cho một thuật toán đã thay mô hình thời gian hay chi phí.

### 12.4. Cần mọi nguồn hòa thì một owner chưa đủ

Một ô có thể cùng khoảng cách tới nhiều nguồn. Một mảng owner chỉ giữ một trong số đó, dù có ưu tiên rõ ràng.

Muốn đếm hoặc liệt kê tất cả nguồn đạt min có thể cần nhiều thông tin hơn. Tổng số quan hệ “ô–nguồn gần nhất” có thể lớn, nên không có bảo đảm việc liệt kê vẫn chỉ O(N).

Các bài về nguồn gần thứ hai, loại trừ nguồn tại chính ô hoặc ràng buộc nguồn khác loại cũng phải giữ dữ liệu thích hợp, không thể suy ra đầy đủ từ một owner duy nhất.


## 13. Ứng dụng: lan truyền đồng thời và thời điểm bao phủ

Nếu mỗi nguồn bắt đầu lan ở thời điểm 0 và mỗi phút lan qua một cạnh, distance[v] chính là thời điểm sớm nhất sự lan truyền chạm tới v.

Điều này phù hợp với các mô hình như:

- Nhiều điểm nhiễm ban đầu cùng lan qua các ô cho phép.
- Tính số bước tới trạm gần nhất.
- Tính thời gian gần nhất một ô được phục vụ.
- Tính khoảng cách từ mỗi ô tới một trong các lối ra.

Phải kiểm tra rằng quá trình thật sự tương đương “mỗi bước đơn vị theo cùng một đồ thị”. Nếu các nguồn cản nhau, đổi tốc độ hoặc làm thay đổi đường đi theo luật khác, một bảng khoảng cách tĩnh có thể chưa mô tả đủ.

### 13.1. Thời gian để mọi ô đích được chạm tới

Gọi T là tập ô cần được lan tới, không nhất thiết là toàn bộ ô đi được.

Sau BFS:

~~~text
nếu có v trong T với distance[v] = -1:
    không thể bao phủ hết

ngược lại:
    thời điểm hoàn tất = max distance[v], với v trong T
~~~

Nếu T rỗng, có thể quy định thời gian hoàn tất bằng 0 theo ý nghĩa “không còn việc cần làm”. Nếu đề có quy ước khác, phải theo đề.

Không lấy max trên cả mảng có giá trị −1 rồi coi đó là kết quả. Khi một số ô tới được, max vẫn hữu hạn dù còn ô khác không thể tới được.

Ví dụ hai vùng đi được chỉ một vùng có nguồn: các ô vùng có nguồn có thời điểm hữu hạn, nhưng không có thời gian hoàn tất cho toàn bộ ô đi được.

### 13.2. Tránh đếm dư một phút

Khoảng cách nguồn bằng 0. Ô kề nguồn được chạm ở 1, không phải 2.

Một cách duyệt theo lớp có thể tăng biến phút sau mỗi vòng, kể cả vòng cuối không tạo thêm ô nào. Nếu trả biến ấy trực tiếp, kết quả thường bị dư 1.

Đọc max distance của đúng tập đích sau BFS tránh việc phải điều chỉnh “lớp rỗng cuối cùng”. Một lưới toàn nguồn có thời gian bao phủ 0.

### 13.3. Nguồn là các ô biên

Nếu cần khoảng cách từ từng ô tới lối ra ở biên lưới vô hướng, có thể chọn mọi ô biên hợp lệ làm nguồn.

Các góc nằm trên cả biên hàng và biên cột. Nếu khởi tạo bằng nhiều vòng riêng, phải tránh đưa cùng góc vào queue nhiều lần. Quét toàn lưới rồi kiểm tra:

~~~text
row = 0 hoặc row = H-1
hoặc col = 0 hoặc col = W-1
~~~

là một cách đơn giản để xét mỗi ô một lần.

Nếu “ra ngoài lưới” là một hành động tốn 1 bước sau khi tới ô biên, khoảng cách tới ô biên và thời gian ra ngoài khác nhau 1. Phải mô hình hóa theo đúng câu hỏi của đề.

## 14. Khoảng cách tới đích gần nhất trong đồ thị có hướng

BFS từ tập nguồn S trên danh sách cạnh đi ra tính:

~~~text
min distance(s, v)
~~~

Nếu câu hỏi là khoảng cách từ mỗi v tới một trong các đích t thuộc T:

~~~text
min distance(v, t)
~~~

thì chiều đường đi khác nhau.

Cách làm:

1. Đảo mọi cạnh u→v thành v→u.
2. Chạy BFS nhiều nguồn từ tất cả t trong T trên đồ thị đảo.
3. Khoảng cách nhận tại v bằng khoảng cách v tới đích gần nhất trong đồ thị gốc.

Một đường v→…→t trong đồ thị gốc tương ứng một đường t→…→v cùng số cạnh trên đồ thị đảo.

Ví dụ:

~~~text
đồ thị gốc: 0 -> 1 -> 2
đích: {2}
~~~

BFS từ 2 trên đồ thị gốc không tới được 0 hoặc 1. BFS từ 2 trên đồ thị đảo cho khoảng cách [2,1,0], đúng khoảng cách từ các đỉnh tới đích 2.

Trên lưới 4 hướng đi qua lại được, đảo cạnh không đổi đồ thị, nên có thể khởi tạo các lối ra trực tiếp. Nếu lưới có mũi tên một chiều, cần xét hướng như đồ thị có hướng.

Không đối xứng hóa mọi cạnh rồi giải bài đích gần nhất có hướng. Làm vậy có thể tạo đường không hợp lệ.

## 15. Hai lượt BFS cho môi trường nguy hiểm

Một dạng bài thường gặp có nhiều nguồn nguy hiểm lan đồng thời, một nhân vật bắt đầu từ A, tường cố định và mỗi bước mất một đơn vị thời gian.

Một hướng giải là tính thời điểm nguy hiểm trước, rồi tìm đường của nhân vật có kiểm tra thời gian.

### 15.1. Bảng thời điểm nguy hiểm

Chạy BFS nhiều nguồn từ mọi ô nguy hiểm ban đầu:

~~~text
dangerTime[v] = thời điểm sớm nhất nguy hiểm tới v
~~~

Ô không bị nguy hiểm tới có thể được biểu diễn bằng INF hoặc −1 với điều kiện so sánh được viết rõ.

Nếu nguy hiểm và nhân vật có các ô đi được khác nhau, mỗi BFS phải sinh hàng xóm theo luật riêng. Không mặc định cả hai cùng đi được qua một loại ô chỉ vì chúng dùng cùng lưới.

### 15.2. BFS của nhân vật

Nếu nhân vật đến u ở thời điểm t, thử tới v ở t+1. Với quy tắc không được ở cùng ô với nguy hiểm tại cùng thời điểm:

~~~text
t+1 < dangerTime[v]
~~~

Nếu dangerTime[v] không tồn tại, điều kiện thời gian nguy hiểm không chặn v.

Điểm bắt đầu cũng phải an toàn tại thời điểm 0. Nếu nhân vật đã ở trong ô nguy hiểm ngay từ đầu, không thể bỏ qua vì không có bước đi vào ô ấy.

Có đề cho phép đến cùng thời điểm ở một vị trí đặc biệt hoặc có thứ tự hành động khác. Khi ấy dấu so sánh có thể khác. Cần đọc luật, không dùng một bất đẳng thức cố định cho mọi bài “cháy” hoặc “quái vật”.

### 15.3. Vì sao không gom hai bên thành một nguồn chung?

Nếu khởi tạo A và mọi nguy hiểm cùng vào một BFS rồi chỉ lưu một owner, ô bị một bên chạm đầu không đủ mô tả mọi bước đi an toàn của nhân vật.

Bài yêu cầu so sánh thời điểm đến của hai quá trình theo luật riêng. Bảng dangerTime độc lập cho phép kiểm tra một đường của nhân vật mà không làm mất thông tin thời gian nguy hiểm.

Hai lượt vẫn có thể tốn O(H*W) khi mỗi lượt thử bốn hướng và mỗi ô được thăm một lần. Nhiều nguồn nguy hiểm không nhân chi phí với số nguồn.

## 16. Những thay đổi mô hình cần chọn lại thuật toán

### 16.1. Chi phí bước đi không đồng nhất

BFS đơn vị tối thiểu số cạnh. Nếu bước qua ô bùn tốn 5 và bước qua ô thường tốn 1, đường ít bước nhất chưa chắc có tổng chi phí nhỏ nhất.

| Loại chi phí cạnh | Hướng thường dùng |
|---|---|
| Mọi bước đều bằng 1 | BFS |
| Mọi bước đều bằng hằng dương c | BFS đếm bước rồi nhân c nếu đúng mô hình |
| Chỉ 0 và 1 | 0-1 BFS |
| Trọng số không âm tổng quát | Dijkstra |
| Có trọng số âm | Cần phân tích thuật toán và chu trình âm phù hợp |

Biến thể nhiều nguồn vẫn cần khởi tạo mọi nguồn đúng giá trị ban đầu, nhưng cách lấy trạng thái tiếp theo và nới lỏng có thể khác BFS.

Các điều kiện đường đi không trọng số của BFS được trình bày trong [cp-algorithms: Breadth First Search](https://cp-algorithms.com/graph/breadth-first-search.html). Không mở rộng kết luận đường ngắn nhất sang chi phí khác nhau chỉ bằng việc lưu thêm weight vào bản ghi cạnh.

### 16.2. Nguồn có thời điểm bắt đầu khác nhau

Nếu nguồn s bắt đầu ở startTime[s], câu hỏi trở thành:

~~~text
min(startTime[s] + distance(s, v))
~~~

Đưa tất cả nguồn ở 0 sẽ xóa các độ trễ. Chỉ sắp chúng theo thời điểm ban đầu cũng chưa bảo đảm các ứng viên sinh về sau được xử lý theo đúng thời gian.

Hàng đợi ưu tiên với khoảng cách khởi tạo tương ứng là một hướng cho chi phí không âm. Nếu thời điểm có cấu trúc đặc biệt, có thể có cách đơn giản hơn, nhưng phải chứng minh theo cấu trúc ấy.

### 16.3. Trạng thái có thêm chiều

Nếu hai lần tới cùng ô có các bước tiếp theo khác nhau, tọa độ chưa phải toàn bộ trạng thái.

Ví dụ:

~~~text
(row, col, có_chìa_khóa)
(row, col, số_lần_phá_tường_đã_dùng)
(row, col, thời_gian_modulo_P)
(row, col, hướng_đang_quay)
~~~

Một visited[row][col] sẽ gộp các trạng thái khác nhau và có thể bỏ mất lời giải.

Nếu có S trạng thái phụ mỗi ô, số đỉnh có thể là H*W*S. Phải tính lại hàng đợi, khoảng cách và số bước chuyển theo tích này.

Không giữ chiều trạng thái vô hạn một cách máy móc. Cần tìm giới hạn, chu kỳ hoặc quan hệ trội có thể chứng minh từ đề.

### 16.4. Nguồn hoặc tường thay đổi

Bảng distance, owner và component mô tả lưới lúc xây:

- Thêm nguồn có thể giảm khoảng cách nhiều ô.
- Xóa nguồn có thể làm khoảng cách tăng hoặc mất khả năng tới được.
- Đóng tường có thể cắt một thành phần.
- Mở tường có thể nối hai vùng và tạo đường ngắn hơn.

Không sửa ký tự lưới rồi tiếp tục trả lời bằng các bảng cũ. Có thể chạy lại, xử lý theo giai đoạn hoặc dùng kỹ thuật động phù hợp, tùy số lần thay đổi và ràng buộc.

Thêm một nguồn rồi lan các cải thiện không đồng nghĩa đã có cách xóa nguồn rẻ. Hai loại thay đổi có tác động khác nhau.

### 16.5. Nhiều lượt duyệt độc lập

Một BFS nhiều nguồn giải min khoảng cách từ một tập nguồn cố định. Nó không tự giải nhiều câu hỏi có tập nguồn khác nhau.

Với nhiều lượt độc lập, cần reset trạng thái hoặc dùng đánh dấu theo phiên:

~~~text
seen[v] = stamp nghĩa v đã thăm trong lượt stamp
~~~

Chỉ đọc distance[v] nếu seen[v] khớp lượt hiện tại. Dữ liệu từ phiên trước không còn là đáp án của phiên mới.

Cách này có thể giảm chi phí xóa mảng khi mỗi lượt chỉ chạm một vùng nhỏ. Nó không giảm số cạnh thật sự cần duyệt; nếu mỗi lượt chạm toàn đồ thị, tổng chi phí vẫn có thể lớn.

## 17. Tự tạo ca kiểm thử

### 17.1. Kích thước nhỏ nhất

Thử lưới 1×1 với từng ký tự:

| Ô | COUNT | SIZE | DIST | OWNER |
|---|---:|---:|---|---|
| # | 0 | 0 | WALL | NONE |
| . | 1 | 1 | UNREACHABLE | NONE |
| S | 1 | 1 | 0 | 0 0 |

Với S, PATH có chuỗi rỗng và SAME với chính ô trả YES. Với #, SAME với chính nó trả NO theo giao diện “cùng thành phần đi được”.

### 17.2. Một nguồn, không tường

Lưới 3×4:

~~~text
S...
....
....
~~~

Khoảng cách:

~~~text
0 1 2 3
1 2 3 4
2 3 4 5
~~~

Kết quả phải bằng Manhattan. Có một component kích thước 12 và mọi owner là nguồn ấy.

Đổi nguồn sang biên khác hoặc giữa lưới để kiểm tra đủ bốn hướng.

### 17.3. Nhiều nguồn và vùng hòa

~~~text
S...S
~~~

Khoảng cách:

~~~text
0 1 2 1 0
~~~

Ô giữa cách hai nguồn đều 2 bước. Theo code quét nguồn trái trước, owner của nó là (0,0).

Với một code chỉ hứa trả bất kỳ owner gần nhất, cả hai owner đều hợp lệ. Bộ đối chiếu phải kiểm tra đúng hợp đồng của chương trình.

### 17.4. Vùng không có nguồn

~~~text
S.#..
~~~

Vùng phải có SIZE = 2 và SAME đúng giữa hai ô của nó, nhưng DIST là UNREACHABLE.

Không gộp mọi ô distance = −1 thành một component chung. Một số là tường, một số có thể nằm trong nhiều vùng đi được khác nhau.

### 17.5. Đường vòng

~~~text
S#.
.#.
...
~~~

Đích (0,2) có khoảng cách 6. Một đường là DDRRUU.

Kiểm tra PATH bắt đầu tại S, không rời lưới, không qua #, kết thúc đúng đích và có số ký tự bằng DIST.

Code bỏ qua tường có thể trả Manhattan bằng 2, nhưng không tạo được đường hợp lệ.

### 17.6. Bốn hướng khác tám hướng

~~~text
.#
#S
~~~

Với 4 hướng, ô (0,0) không tới được S và thuộc component khác. Với 8 hướng cho phép chéo qua góc, nó cách S một bước.

Nếu 8 hướng nhưng cấm cắt góc qua tường, phải áp điều kiện riêng. Ghi rõ đáp án theo mô hình trước khi so sánh.

### 17.7. Biên hàng và cột

Dùng H = 1 với nhiều cột, rồi W = 1 với nhiều hàng. Kiểm tra các ô cột W−1 không nối ngang sang đầu hàng kế tiếp.

Nếu đầu vào tọa độ từ 1, thêm truy vấn tại (1,1) và (H,W) của đầu vào để kiểm tra chuyển chỉ số đúng một lần.

### 17.8. Đối chiếu bằng nhiều BFS nhỏ

Trên lưới nhỏ:

1. Chạy BFS riêng từ mỗi S.
2. Với mỗi ô, lấy min khoảng cách hữu hạn.
3. Nếu không nguồn nào tới được, giữ −1.
4. So sánh với BFS nhiều nguồn.

Chi phí cao hơn chấp nhận được khi H, W không quá 8. Không dùng cách này làm lời giải chính cho dữ liệu lớn.

Nếu kiểm tra owner ưu tiên, lấy các nguồn đạt min rồi chọn nguồn nhỏ nhất theo quy tắc. Nếu chỉ cần bất kỳ owner, kiểm tra nó là S và khoảng cách riêng từ nó tới ô bằng distance nhận được.

### 17.9. Đối chiếu component độc lập

Trên lưới nhỏ, dùng DSU để gộp các cặp ô đi được kề bốn hướng. Với mọi cặp ô hợp lệ:

~~~text
cùng component BFS
<=> cùng tập DSU
~~~

Không yêu cầu số component id trùng nhau giữa hai cách đánh nhãn. Tường không tham gia so sánh như đỉnh hợp lệ.

### 17.10. Bất biến khoảng cách và parent

Với distance[v] hữu hạn:

~~~text
distance[v] >= 0
owner[v] là một ô S
distance[owner[v]] = 0
~~~

Nếu distance[v] > 0:

~~~text
parent[v] là hàng xóm đi được
distance[parent[v]] = distance[v] - 1
owner[parent[v]] = owner[v]
~~~

Hai ô kề đi được trong lưới vô hướng, nếu đều tới được, thỏa:

~~~text
|distance[u] - distance[v]| <= 1
~~~

Nếu một ô của một thành phần vô hướng có khoảng cách hữu hạn, mọi ô trong thành phần ấy cũng phải có khoảng cách hữu hạn sau BFS. Nếu chỉ một phần vùng tới được, kiểm tra luật sinh hàng xóm và đánh dấu.

### 17.11. Ca lớn kiểm tra hiệu năng

Thử lưới toàn đi được với một nguồn ở góc, toàn S, nhiều vùng một ô, hành lang dài và không có nguồn.

Trong mỗi lượt, số lần đưa ô vào queue không vượt số ô đi được. Nếu số lần tăng theo số nguồn nhân số ô, code có thể đang chạy nhiều BFS thay cho một lượt chung.

Lưới toàn S có mọi distance bằng 0 và mỗi nguồn vào queue đúng một lần. Không mở rộng lại qua nguồn đã đánh dấu.

## 18. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Khoảng cách theo nguồn chạy trước bị quá lớn | Chạy xong một BFS rồi chặn những nguồn sau bằng visited |
| Có nguồn nhận khoảng cách lớn hơn 0 | Chưa khởi tạo mọi nguồn trước khi lan |
| Ô không nguồn lại có owner 0 | Khởi tạo owner sai; 0 có thể là id hợp lệ |
| Vùng không có S biến mất khỏi COUNT | Dùng distance thay component |
| Hai tường trả SAME YES | So sánh −1 với −1 mà không kiểm tra ô đi được |
| Đường xuyên tường | Thiếu kiểm tra ô đích |
| Crash ở rìa lưới | Đọc lưới trước khi kiểm tra biên |
| Sai gần cuối hàng | Sinh id+1 mà không kiểm tra cột |
| PATH ngược hướng | Trộn hướng parent→con với hướng con→parent |
| Dư một phút khi tính thời gian | Đếm thêm lớp rỗng hoặc đặt nguồn ở 1 |
| Thời gian hoàn tất hữu hạn dù còn vùng bị tách | Lấy max mà bỏ qua −1 |
| Vượt thời gian trên nhiều nguồn | Chạy BFS riêng từng nguồn |
| Vượt bộ nhớ | Dựng adjacency không cần thiết hoặc giữ quá nhiều bảng |
| Sai khi có khóa hoặc chu kỳ thời gian | visited thiếu chiều trạng thái |

Khi gỡ lỗi, ghi tọa độ đang lấy khỏi queue, distance, owner, parent, component và lý do loại từng hàng xóm.

Đánh dấu ô ngay khi thêm vào queue. Nếu chờ tới lúc lấy ra, nhiều hàng xóm có thể thêm cùng một ô trước khi nó được xử lý.

Với PATH, kiểm tra cả từng bước lẫn tổng số bước. Độ dài đúng không chứng minh đường không qua tường; owner hợp lệ cũng không chứng minh chuỗi hướng đã in đúng.

## 19. Bài tập tự luyện

Các tọa độ từ 0, đi bốn hướng, mỗi bước tốn 1.

### Bài 1. Nhiều nguồn trên một hàng

~~~text
S...S.
~~~

Tính khoảng cách ở mọi cột. Ô nào cách hai nguồn bằng nhau? Với ưu tiên nguồn trái, owner của ô ấy là gì?

### Bài 2. Không có nguồn

~~~text
...
.#.
...
~~~

Tính COUNT, SIZE tại (0,0), DIST tại (0,0), SIZE tại (1,1) và SAME giữa (0,0) với (2,2).

### Bài 3. Hai vùng bằng nhau

~~~text
S.#..
..#..
~~~

Tính COUNT, SIZE tại (1,0), SIZE tại (1,4), DIST và OWNER tại (1,4). Vì sao cùng SIZE chưa chắc SAME?

### Bài 4. Mã hóa chỉ số

Với H = 3, W = 4, tính id của (0,3), (1,0), (2,2). Giải mã id 3+1. Vì sao chỉ kiểm tra id mới còn trong [0,H*W) chưa đủ để xác định bước sang phải hợp lệ?

### Bài 5. Đích gần nhất có hướng

Đồ thị:

~~~text
0 -> 1 -> 2
3 -> 1
~~~

Đích duy nhất là 2. Viết khoảng cách từ mỗi đỉnh tới đích. Chạy BFS theo hướng nào để thu mọi đáp án trong một lượt?

### Bài 6. Kiểm tra parent

Một ô v có distance = 3, owner = s và parent = u. Nêu điều kiện cho u, v, s rồi giải thích vì sao chuỗi parent không thể có chu trình.

### Bài 7. Thời điểm nguy hiểm

Nguy hiểm tới v ở thời điểm 4. Nhân vật định đi từ u ở thời điểm 3 sang v ở thời điểm 4. Nếu không được ở cùng ô cùng lúc, bước này hợp lệ không? Nếu v không bao giờ bị nguy hiểm tới, kiểm tra thay đổi thế nào?

## 20. Phần tự đối chiếu

### Bài 1

~~~text
cột:      0 1 2 3 4 5
distance: 0 1 2 1 0 1
~~~

Ô cột 2 cách cả hai nguồn 2 bước; ưu tiên nguồn trái cho owner (0,0). Ô cột 3 gần nguồn phải hơn nên không hòa.

### Bài 2

Tám ô đi được tạo một vùng quanh tường:

~~~text
COUNT = 1
SIZE(0,0) = 8
DIST(0,0) = UNREACHABLE
SIZE(1,1) = 0
SAME((0,0),(2,2)) = YES
~~~

Không có S không làm mất thành phần.

### Bài 3

~~~text
COUNT = 2
SIZE(1,0) = 4
SIZE(1,4) = 4
DIST(1,4) = UNREACHABLE
OWNER(1,4) = NONE
~~~

Hai thành phần khác nhau có thể bằng kích thước. SAME phải kiểm tra nhãn component của hai ô đi được.

### Bài 4

~~~text
id(0,3) = 3
id(1,0) = 4
id(2,2) = 10

id 3+1 = 4 -> (1,0)
~~~

(0,3) đã ở cột cuối. Id 4 thuộc miền hợp lệ nhưng là đầu hàng sau, không phải ô bên phải.

### Bài 5

~~~text
đỉnh:      0 1 2 3
khoảng cách tới 2:
           2 1 0 2
~~~

Đảo cạnh rồi BFS từ 2:

~~~text
2 -> 1
1 -> 0
1 -> 3
~~~

Đường từ đích trên đồ thị đảo tương ứng đường tới đích trong đồ thị gốc.

### Bài 6

Cần u, v trong biên và đi được; có bước hợp lệ u→v; distance[u] = 2; owner[u] = owner[v] = s; s là S với distance 0. Ký tự stepFromParent[v] phải mô tả đúng bước u→v.

Mỗi lần lần theo parent, distance giảm 1. Một chu trình không thể quay lại khoảng cách ban đầu sau các bước giảm nghiêm ngặt, nên không tồn tại.

### Bài 7

Bước không hợp lệ vì đến lúc 4, bằng lúc nguy hiểm tới. Điều kiện là arrivalTime < dangerTime.

Nếu v không bao giờ bị nguy hiểm tới, bỏ ràng buộc thời gian nguy hiểm cho v, nhưng vẫn kiểm tra tường, biên và các luật khác.

## 21. Những quyết định cần chốt trước khi cài đặt

Hãy xác định:

1. Cần min từ một tập nguồn, khoảng cách từng nguồn hay thống kê khác?
2. Mọi nguồn đồng thời và mọi bước cùng chi phí không?
3. Cần mọi thành phần hay chỉ vùng tới được từ nguồn?
4. Đồ thị có hướng, và câu hỏi là từ nguồn hay tới đích?
5. Lưới dùng 4 hoặc 8 hướng, có cấm cắt góc không?
6. Tọa độ là trạng thái đầy đủ hay còn khóa, thời gian, hướng?
7. Tường, ô chưa tới được và nguồn có được diễn giải riêng không?
8. Owner bất kỳ hay có quy tắc phá hòa?
9. Số ô, trạng thái phụ và độ dài đầu ra có vừa giới hạn không?

BFS nhiều nguồn lan đồng thời từ lớp 0, còn các lượt thành phần bảo đảm không bỏ sót vùng không có nguồn. Trên lưới, sinh hàng xóm từ tọa độ giữ rõ luật bước đi và tránh lưu các cạnh đã suy ra được. Tách component, distance, owner và parent theo đúng ý nghĩa giúp từng truy vấn trả lời đúng câu hỏi mà đề yêu cầu.
