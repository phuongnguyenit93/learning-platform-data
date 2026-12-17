# Cài đặt Kruskal với DSU

Kruskal tìm cây khung nhỏ nhất của đồ thị vô hướng bằng cách xét cạnh theo trọng số tăng dần. Mỗi cạnh chỉ được chọn nếu nó nối hai thành phần đang tách rời. Cấu trúc DSU, còn gọi là Disjoint Set Union hoặc Union–Find, giúp kiểm tra và hợp nhất hai thành phần đó nhanh.

Lời giải có hai phần gắn chặt:

- **Sắp xếp** quyết định cạnh rẻ nào được xét trước.
- **DSU** cho biết cạnh đang xét có tạo chu trình với các cạnh đã chọn không.

Chỉ sắp xếp rồi lấy n-1 cạnh rẻ nhất có thể lấy một chu trình và bỏ lại đỉnh chưa nối. Chỉ dùng DSU mà không xét đúng thứ tự có thể dựng được cây nhưng tổng trọng số không nhỏ nhất.

Bài học xây dựng cài đặt C++17 đầy đủ với nén đường đi, gộp theo kích thước, lưu id cạnh và kiểm tra không tồn tại cây khung. Các trường hợp trọng số bằng nhau, trọng số âm, cạnh song song và cạnh tự nối được xử lý trong cùng một quy trình.

## 1. Bài toán mà Kruskal giải

Cho đồ thị vô hướng G có n đỉnh, m cạnh. Mỗi cạnh e có trọng số w(e). Một cây khung là tập cạnh:

- Chứa mọi đỉnh của đồ thị.
- Liên thông.
- Không có chu trình.

Với n>=1, một cây trên n đỉnh có đúng n-1 cạnh. Cây khung nhỏ nhất, thường viết MST, là cây khung có tổng trọng số nhỏ nhất:

\[
\min_T\sum_{e\in T}w(e).
\]

Nếu đồ thị không liên thông, không có cây khung trên toàn bộ n đỉnh. Không được in tổng của một vài vùng rồi gọi đó là MST toàn đồ thị.

### Tổng cạnh nhỏ nhất khác đường đi ngắn nhất

Xét ba cạnh:

```text
1 -- 2, trong so 2
2 -- 3, trong so 2
1 -- 3, trong so 3
```

MST chọn hai cạnh trọng số 2, tổng 4. Trong cây này, đường từ 1 tới 3 có chi phí 4, trong khi cạnh trực tiếp trong đồ thị gốc chỉ có giá 3.

MST tối ưu **tổng của toàn mạng kết nối**, không bảo đảm khoảng cách giữa từng cặp là ngắn nhất. Không dùng Kruskal thay Dijkstra cho bài hỏi chi phí đi từ nguồn tới đích.

### Một đỉnh không cần cạnh

Khi n=1, tập cạnh rỗng là một cây khung, tổng 0. Các cạnh tự nối, nếu có, không cần và không được chọn vào cây. Trường hợp này cần được chấp nhận dù số cạnh chọn bằng 0.

## 2. Duy trì một rừng trong quá trình xét cạnh

Gọi F là tập cạnh đã chọn. Ban đầu F rỗng, mỗi đỉnh là một thành phần riêng. Trong suốt thuật toán, F không có chu trình, nên là một rừng.

Khi xét cạnh u-v:

- Nếu u,v đang trong cùng một thành phần của F, đã có đường nối chúng bằng các cạnh chọn trước. Thêm cạnh mới sẽ tạo chu trình, nên bỏ qua.
- Nếu u,v thuộc hai thành phần khác nhau, chưa có đường như vậy. Thêm cạnh nối hai cây thành một cây lớn hơn, vẫn không có chu trình.

Mỗi lần chọn cạnh thành công, số thành phần giảm đúng 1. Sau k cạnh được chọn:

\[
\text{số thành phần}=n-k.
\]

Vì vậy khi chọn đủ n-1 cạnh, rừng có một thành phần và trở thành cây khung. Không cần duyệt lại toàn bộ các cạnh đã chọn sau mỗi bước để kiểm tra liên thông.

### Vì sao không lấy thẳng n-1 cạnh rẻ nhất?

Ví dụ đồ thị có bốn đỉnh và các cạnh:

```text
1-2, gia 1
2-3, gia 1
1-3, gia 1
3-4, gia 10
```

Ba cạnh rẻ nhất tạo tam giác trên {1,2,3} và không nối đỉnh 4. Kruskal chỉ chọn hai trong ba cạnh giá 1, bỏ cạnh tạo chu trình, rồi phải chọn cạnh 3-4. Tổng của cây là 12.

Điều kiện không tạo chu trình là một phần của lựa chọn tham lam, không phải bước kiểm tra có thể bỏ vì đã đếm đủ cạnh.

## 3. DSU biểu diễn các thành phần của rừng đã chọn

DSU duy trì một phân hoạch các đỉnh thành những tập không giao nhau. Các thao tác chính:

| Thao tác | Ý nghĩa |
|---|---|
| find(u) | Trả một đại diện của tập chứa u |
| unite(u,v) | Gộp hai tập khác nhau; báo có thực sự gộp hay không |
| components() | Số tập hiện tại, nếu có lưu biến đếm |

Trong Kruskal, hai đỉnh thuộc cùng tập DSU khi và chỉ khi chúng nối được bằng các cạnh **đã chọn**, không phải chỉ vì trong đồ thị gốc có một đường nào đó.

Nếu khởi tạo DSU bằng cách gộp trước mọi cạnh của đồ thị gốc, toàn bộ đồ thị liên thông có thể thành một tập ngay từ đầu. Khi đó mọi cạnh đều bị coi là tạo chu trình và không thể dựng cây. DSU phải đi cùng trạng thái của F đang xây.

### Biểu diễn bằng cây đại diện

Lưu parent[u]. Một đại diện r thỏa parent[r]=r. Đi theo parent từ u sẽ tới đại diện của tập.

Ban đầu:

```text
parent[u] = u
size[u] = 1
```

Ở đây size chỉ cần có ý nghĩa đối với đại diện hiện tại. Khi một đại diện được gắn dưới đại diện khác, giá trị size tại gốc cũ không còn dùng để mô tả cả tập.

Đại diện không có ý nghĩa là đỉnh nhỏ nhất, đỉnh có bậc cao nhất hoặc nguồn của cây khung. Nó là chi tiết quản lý các tập; quy tắc gộp quyết định đại diện nào được giữ.

## 4. Nén đường đi trong find

Một find đơn giản đi theo parent tới gốc. Nếu các cây đại diện bị nối thành chuỗi dài, thao tác này có thể tốn nhiều bước.

Nén đường đi đưa những đỉnh đã đi qua tới gần hoặc trực tiếp tới gốc, giúp các lần tìm sau nhanh hơn. Một cài đặt lặp theo cách nén từng bước lên ông:

```cpp
int find(int u) {
    while (u != parent[u]) {
        parent[u] = parent[parent[u]];
        u = parent[u];
    }
    return u;
}
```

Mỗi vòng cho u đi lên sau khi rút ngắn liên kết. Gốc có parent[gốc]=gốc nên vòng kết thúc tại đúng đại diện.

Cách này không dùng đệ quy. Một cách nén khác là tìm gốc trước, rồi đi lại đường cũ và gắn mọi đỉnh trực tiếp vào gốc. Cả hai đều cần được dùng nhất quán với biểu diễn DSU.

### Nén không đổi tập thành viên

Parent mới vẫn trỏ tới một tổ tiên trong cùng cây đại diện. Không có đỉnh nào bị chuyển sang một tập khác, nên quan hệ find(u)==find(v) vẫn phản ánh đúng phân hoạch.

Find có thể sửa parent dù nó trông giống một phép truy vấn. Vì vậy không giả định mảng parent giữ nguyên sau mọi lệnh kiểm tra thành phần hoặc in nó để coi đó là cây cạnh gốc.

## 5. Gộp theo kích thước

Sau khi tìm rU=find(u), rV=find(v):

- Nếu rU==rV, hai đỉnh đã cùng tập. Không đổi gì và trả false.
- Nếu khác nhau, gắn gốc của tập nhỏ hơn dưới gốc của tập lớn hơn.
- Cộng kích thước vào gốc mới, giảm số thành phần và trả true.

```cpp
bool unite(int u, int v) {
    u = find(u);
    v = find(v);
    if (u == v) {
        return false;
    }

    if (size[u] < size[v]) {
        swap(u, v);
    }
    parent[v] = u;
    size[u] += size[v];
    --componentCount;
    return true;
}
```

Luôn nối **hai gốc hiện tại**. Không gán trực tiếp parent[v]=u theo hai số hiệu đầu vào nếu chưa tìm đại diện, vì v có thể nằm trong một cây lớn hơn và thao tác đó không còn là hợp nhất đúng hai tập.

### Vì sao gộp cây nhỏ vào cây lớn?

Nếu một đỉnh bị tăng độ sâu do gốc của tập nó bị gắn dưới gốc khác, kích thước tập chứa nó ít nhất tăng gấp đôi. Không có nén đường đi, điều đó đã cho độ sâu O(log n).

Kết hợp gộp theo kích thước và nén đường đi, một dãy thao tác có chi phí trung bình dồn rất nhỏ, thường biểu diễn bằng hàm nghịch đảo Ackermann alpha(n). Với số thao tác theo n,m, phần DSU dùng O((n+m)alpha(n)) thời gian theo cận chuẩn.

Không gọi mỗi find là O(1) trong trường hợp xấu nhất chỉ vì alpha tăng rất chậm. Đây là cận trung bình dồn trên một dãy thao tác, còn bước sắp xếp vẫn cần được tính riêng.

### Gộp theo hạng là một lựa chọn khác

Có thể dùng rank thay size. Rank quản lý một cận liên quan chiều cao của cây đại diện, không phải số đỉnh. Không thay hai ý nghĩa cho nhau hoặc tăng rank bằng cách cộng như size nếu đang dùng quy tắc union by rank chuẩn.

Bài này dùng size để mã và ý nghĩa kích thước thành phần rõ ràng. Không cần lưu thêm rank cùng lúc để Kruskal hoạt động.

## 6. Kruskal gọi DSU như thế nào?

Quy trình hoàn chỉnh:

1. Lưu mọi cạnh kèm hai đầu, trọng số và id đầu vào.
2. Sắp xếp theo trọng số không giảm.
3. Khởi tạo DSU gồm n tập đơn.
4. Với mỗi cạnh u-v trong thứ tự đó, gọi unite(u,v).
5. Nếu true, thêm cạnh vào kết quả và cộng trọng số. Nếu false, bỏ cạnh.
6. Khi đủ n-1 cạnh, có thể dừng. Nếu duyệt hết vẫn thiếu, không tồn tại cây khung toàn đồ thị.

Dùng giá trị trả về của unite giúp gắn chặt phép chọn cạnh với việc số thành phần thực sự giảm. Không tăng biến đếm hoặc cộng tổng khi hai đầu đã cùng tập.

Có thể viết find hai đầu trước rồi mới gọi một hàm gộp gốc, nhưng phải xác định hợp đồng rõ ràng. Với API unite nhận số hiệu đỉnh bất kỳ như trên, không cần find ngoài rồi lại find lần nữa chỉ để kiểm tra cùng một việc.

### Các cạnh cùng trọng số

Có thể xét chúng theo bất kỳ thứ tự nào nếu mục tiêu chỉ là tìm một MST. Thứ tự có thể đổi những id được chọn, nhưng không làm thay đổi tổng tối ưu.

Mã bài chính dùng id làm tiêu chí phụ để đầu ra dễ theo dõi. Điều đó tạo một quy tắc chọn xác định, không có nghĩa đề yêu cầu dãy id nhỏ nhất theo mọi định nghĩa thứ tự từ điển.

Hàm so sánh phải là quan hệ thứ tự nghiêm ngặt. Không dùng `<=` trong comparator của sort. Cũng không lấy hiệu hai trọng số rồi ép về bool hoặc int; phép trừ có thể sai ý nghĩa và có thể tràn số khi giới hạn lớn.
## 7. Vì sao lựa chọn cạnh rẻ nhất không tạo chu trình là đúng?

Để chứng minh tham lam, cần mạnh hơn khẳng định “tập đang chọn không có chu trình”. Nhiều cây không có chu trình nhưng vẫn không tối ưu.

Giả sử đồ thị liên thông. Duy trì bất biến:

> Có ít nhất một MST chứa tất cả các cạnh hiện có trong F.

Ban đầu F rỗng nên đúng. Xét cạnh e=u-v được Kruskal chấp nhận. U,V đang ở hai thành phần khác nhau của F. Gọi A là tập đỉnh trong thành phần chứa u.

Cạnh e đi qua lát cắt giữa A và phần còn lại. Không cạnh nào của F vượt lát cắt này, vì A là một thành phần của F.

### E là một cạnh nhẹ nhất vượt lát cắt đang xét

Giả sử có cạnh f vượt cùng lát cắt nhưng w(f)<w(e). Nó đã được xét trước e trong thứ tự sắp xếp.

Hai đầu f đang ở hai thành phần khác nhau tại thời điểm xét e. Các tập DSU chỉ được gộp, không bao giờ bị tách; vì vậy hai đầu f cũng khác tập khi f được xét trước đó. Kruskal đã phải chọn f, khiến chúng nối với nhau ở hiện tại, trái với việc f còn vượt lát cắt của một thành phần hiện tại.

Do đó không có cạnh nhẹ hơn e vượt lát cắt này. Có thể có nhiều cạnh bằng giá; chọn một trong số đó vẫn phù hợp.

### Phép đổi cạnh trong một MST

Theo bất biến, chọn một MST T chứa F.

- Nếu T đã chứa e, F thêm e vẫn nằm trong một MST.
- Nếu T chưa chứa e, thêm e vào T tạo đúng một chu trình. Đường trong T từ u tới v phải vượt lát cắt A, nên chu trình có một cạnh f vượt lát cắt đó.

Vì mọi cạnh F nằm hoàn toàn trong các thành phần của F, f không thuộc F. Bỏ f và giữ e tạo một cây khung T mới, vẫn chứa F cùng e.

E nhẹ nhất trên lát cắt, nên w(e)<=w(f). Tổng cây mới không lớn hơn tổng T. T vốn là MST nên cây mới cũng là một MST. Bất biến được giữ.

Khi F có n-1 cạnh, nó là một cây khung và được chứa trong một MST. Hai cây đều có n-1 cạnh nên F chính là một MST.

### Cạnh bị bỏ không làm mất khả năng hoàn thành

Nếu hai đầu cạnh đã cùng một thành phần F, thêm nó tạo chu trình. Kruskal bỏ nó và không đổi F, nên bất biến vẫn giữ nguyên.

Không cần kết luận cạnh bị bỏ không thuộc **bất kỳ** MST nào. Với các cạnh bằng nhau, một cạnh bị bỏ trong lượt này có thể xuất hiện trong một MST khác. Kết luận cần thiết chỉ là lựa chọn hiện tại vẫn có thể hoàn thành thành một MST.

### Trọng số âm không phá chứng minh

Chứng minh chỉ dùng thứ tự trọng số và việc tạo cây, không dùng điều kiện không âm. Cạnh âm được xét trước cạnh lớn hơn và được chọn nếu nối hai thành phần khác nhau.

Một chu trình tổng âm cũng không gây việc giảm vô hạn trong bài MST: kết quả phải là một tập cạnh không chu trình, mỗi cạnh chọn tối đa một lần. Điều này khác bài hành trình ngắn nhất cho phép đi quanh một chu trình âm nhiều lần.

## 8. Cạnh đặc biệt và đồ thị không liên thông

### Cạnh tự nối

Với u=v, find(u)==find(v) ngay lập tức. Unite trả false, nên cạnh không được chọn dù trọng số rất âm.

Một tự nối không giúp nối thêm đỉnh và đã tạo chu trình theo định nghĩa cây. Không giữ nó chỉ vì muốn giảm tổng.

### Cạnh song song

Hai cạnh khác id có thể cùng nối u,v. Sau sắp xếp, cạnh nhẹ hơn được xét trước. Nếu hai đầu còn khác tập, nó có thể được chọn. Khi một cạnh đã nối hai tập, cạnh song song xét sau thường bị bỏ do hai đầu đã nối được bằng F.

Không cần gộp cạnh song song trước để Kruskal đúng. Nếu đề cần biết id cụ thể, giữ mỗi cạnh riêng làm truy vết rõ ràng.

### Trọng số bằng nhau và MST không duy nhất

Trong một tam giác có cả ba trọng số bằng 1, bất kỳ hai cạnh nào cũng tạo MST tổng 2. DSU ngăn lấy cả ba, nhưng cạnh nào bị bỏ phụ thuộc thứ tự xét.

Trọng số đôi một khác nhau là điều kiện đủ để MST duy nhất, nhưng không phải điều kiện cần. Một đồ thị vốn là cây có thể có nhiều cạnh bằng nhau và vẫn chỉ có một cây khung là chính nó.

Không kết luận MST không duy nhất chỉ vì đầu vào có hai trọng số trùng nhau. Cũng không kết luận cây do một thứ tự cố định tạo ra là MST duy nhất.

### Khi không chọn đủ n-1 cạnh

Nếu duyệt hết cạnh mà còn nhiều tập DSU, không cạnh gốc nào nối được các tập đó. Nếu có, khi xét cạnh ấy hai đầu khác tập và thuật toán đã gộp.

Vì thế các tập còn lại đúng là các thành phần liên thông của đồ thị gốc. Không tồn tại cây khung nối toàn bộ n đỉnh bằng các cạnh đã cho.

Tập cạnh mà Kruskal thu được trong trường hợp này là một **rừng khung nhỏ nhất**: trong mỗi thành phần liên thông gốc, nó chọn một cây khung nhỏ nhất của thành phần đó. Nếu đồ thị gốc có c thành phần, số cạnh chọn là n-c.

Rừng này là đáp án cho một bài khác nếu đề chấp nhận tối ưu từng vùng. Trong bài yêu cầu một cây kết nối toàn bộ, phải báo không thể, không in tổng rừng như một cây hợp lệ.

### Cây khung khác mạng liên thông cho phép giữ cạnh thừa

Với trọng số không âm, có thể bỏ một cạnh trong chu trình mà không tăng tổng, nên nhiều bài xây mạng kết nối tối thiểu quy về cây khung. Nhưng nếu đề cho trọng số âm và cho phép giữ cạnh thừa, một chu trình gồm cạnh âm có thể đáng giữ để giảm tổng mạng.

Kruskal trong bài này tối ưu trong các **cây khung**, không phải mọi đồ thị con liên thông được phép chứa chu trình. Khi đề mô tả mạng chi phí mà không nói cây, phải phân tích xem phép quy về cây còn đúng với trọng số và quy tắc đó không.

## 9. Bài toán hoàn chỉnh

Cho đồ thị vô hướng n đỉnh, m cạnh có trọng số nguyên. Đỉnh đánh số từ 1 tới n. Cạnh thứ i trong đầu vào có id=i. Hãy tìm một cây khung nhỏ nhất, in tổng trọng số và các id cạnh đã chọn.

Đồ thị không bảo đảm liên thông. Cho phép cạnh song song và cạnh tự nối. Trọng số có thể âm, 0 hoặc dương.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
-10^9\le w\le10^9.
\]

### Dữ liệu vào

Dòng đầu chứa n,m. Mỗi dòng trong m dòng tiếp theo chứa u,v,w, biểu diễn một cạnh vô hướng nối u,v, với 1<=u,v<=n.

Mỗi dòng là một cạnh khác id kể cả khi hai đầu và trọng số giống một dòng trước.

### Dữ liệu ra

Nếu không tồn tại cây khung trên toàn bộ n đỉnh, in một dòng:

```text
NO MST
```

Nếu tồn tại, in ba dòng:

1. Tổng trọng số nhỏ nhất.
2. Số cạnh của cây, bằng n-1.
3. Các id cạnh được chọn, theo thứ tự được Kruskal chấp nhận. Nếu n=1, dòng này rỗng.

Có thể in bất kỳ MST nào. Trong bài có trọng số âm, -1 có thể là một tổng hợp lệ, nên không dùng riêng số -1 làm dấu không thể nếu định dạng cần phân biệt rõ.

### Ví dụ

Dữ liệu vào:

```text
5 8
1 2 4
1 3 2
2 3 1
2 4 5
3 4 3
3 5 7
4 5 -2
2 5 6
```

Kết quả của mã bên dưới:

```text
4
4
7 3 2 5
```

Các cạnh chọn có trọng số lần lượt -2,1,2,3, tổng 4. Sau chúng, mọi đỉnh đã nối thành một cây. Không cần xét tiếp những cạnh còn lại để thay đổi kết quả.

### Theo dõi DSU trong ví dụ

Viết các tập đỉnh theo cấu trúc liên thông của F, không yêu cầu đại diện nội bộ phải là số nào cụ thể.

| Cạnh xét | Trọng số | Quyết định | Các tập sau bước |
|---|---:|---|---|
| Id 7: 4-5 | -2 | Chọn | {1}, {2}, {3}, {4,5} |
| Id 3: 2-3 | 1 | Chọn | {1}, {2,3}, {4,5} |
| Id 2: 1-3 | 2 | Chọn | {1,2,3}, {4,5} |
| Id 5: 3-4 | 3 | Chọn | {1,2,3,4,5} |

Trong ví dụ này không có cạnh bị bỏ trước lúc đủ n-1. Để thấy nhánh bỏ chu trình, dùng tam giác ba cạnh rẻ trên một vùng và một cạnh đắt nối sang đỉnh thứ tư như phần 2.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

using ll = long long;

class DSU {
private:
    vector<int> parent;
    vector<int> componentSize;
    int componentCount;

public:
    explicit DSU(int n)
        : parent(n + 1),
          componentSize(n + 1, 1),
          componentCount(n) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int u) {
        while (u != parent[u]) {
            parent[u] = parent[parent[u]];
            u = parent[u];
        }
        return u;
    }

    bool unite(int u, int v) {
        u = find(u);
        v = find(v);
        if (u == v) {
            return false;
        }

        if (componentSize[u] < componentSize[v]) {
            swap(u, v);
        }
        parent[v] = u;
        componentSize[u] += componentSize[v];
        --componentCount;
        return true;
    }

    int components() const {
        return componentCount;
    }
};

struct Edge {
    int u;
    int v;
    ll weight;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<Edge> edges;
    edges.reserve(m);
    for (int id = 1; id <= m; ++id) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        edges.push_back({u, v, w, id});
    }

    sort(edges.begin(), edges.end(),
         [](const Edge& left, const Edge& right) {
             if (left.weight != right.weight) {
                 return left.weight < right.weight;
             }
             return left.id < right.id;
         });

    DSU dsu(n);
    vector<int> chosenEdges;
    chosenEdges.reserve(n - 1);
    ll totalWeight = 0;

    for (const Edge& edge : edges) {
        if (!dsu.unite(edge.u, edge.v)) {
            continue;
        }

        chosenEdges.push_back(edge.id);
        totalWeight += edge.weight;
        if (static_cast<int>(chosenEdges.size()) == n - 1) {
            break;
        }
    }

    if (static_cast<int>(chosenEdges.size()) != n - 1) {
        cout << "NO MST\n";
        return 0;
    }

    cout << totalWeight << '\n';
    cout << chosenEdges.size() << '\n';
    for (int i = 0; i < static_cast<int>(chosenEdges.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << chosenEdges[i];
    }
    cout << '\n';
    return 0;
}
```

### Vì sao lưu cạnh bằng một vector, không cần danh sách kề?

Kruskal cần một thứ tự chung của mọi cạnh, không cần duyệt hàng xóm của từng đỉnh. Lưu mỗi cạnh vô hướng một lần là đủ; hai đầu u,v chỉ được dùng trong unite.

Nếu thêm hai bản ghi u-v và v-u như khi dựng danh sách kề cho DFS, mã vẫn có thể bỏ bản sao nhờ DSU, nhưng làm tăng dữ liệu và khó giữ id cạnh nhất quán. Không cần tạo bản sao hướng ngược để một cạnh vô hướng được Kruskal hiểu đúng.

### Dữ liệu DSU khác cây cạnh gốc

Parent của DSU dùng để tìm đại diện. Sau nén đường đi, parent[v] có thể trỏ tới một đỉnh mà đầu vào không có cạnh trực tiếp nối với v.

Muốn dựng danh sách kề của MST cho các truy vấn tiếp theo, lấy chính những cạnh được chọn và thêm hai hướng vào một danh sách riêng. Không dùng parent của DSU để in các cạnh cây hoặc tính khoảng cách trên cây.

Trong mã, chosenEdges lưu id đầu vào nên vẫn xác định được các cạnh thật, dù vector edges đã bị sắp xếp. Chỉ số vị trí trong vector sau sort không còn là id ban đầu.

### Tổng cần kiểu số rộng từ đầu

Một cây có n-1 cạnh, mỗi cạnh có trị tuyệt đối không quá 10^9. Do đó:

\[
|\operatorname{totalWeight}|
\le(n-1)\cdot10^9
<2\cdot10^{14}.
\]

Long long chứa được theo giới hạn bài. Int 32 bit có thể không đủ cho tổng dù trọng số riêng lẻ vừa int.

Mã lưu weight và totalWeight bằng long long. Không cộng vào một biến int rồi mới ép sang long long khi in, vì phép tràn đã xảy ra trước đó.

### Kiểm tra số cạnh hoặc số thành phần

Sau quá trình chọn không chu trình, đủ n-1 cạnh tương đương DSU còn một thành phần. Có thể dùng dsu.components()==1 làm điều kiện thành công.

Mã dùng số cạnh để liên hệ trực tiếp với đầu ra. Hàm components vẫn có ích khi cần kiểm tra bất biến n-chosenEdges.size(). Không tăng hoặc giảm số thành phần ở một lần unite thất bại.

N=1,m=0 tạo DSU một tập, chosenEdges rỗng và totalWeight=0, nên được chấp nhận. Nếu n>1,m=0, không chọn được đủ cạnh và trả NO MST.
## 11. Phân tích thời gian và bộ nhớ

Các phần của lời giải cần được tính riêng:

| Phần việc | Chi phí |
|---|---|
| Đọc và lưu m cạnh | O(m) |
| Khởi tạo DSU | O(n) |
| Sắp xếp toàn bộ cạnh | O(m log(m+1)) |
| Tối đa m lần unite | O(m alpha(n)) trung bình dồn |
| Lưu và in các cạnh chọn | O(n) nếu có MST |

Dùng log(m+1) để cách viết vẫn có nghĩa với m=0 hoặc 1. Tổng thời gian:

\[
O\bigl(n+m\log(m+1)+m\alpha(n)\bigr).
\]

Trong tình huống thông thường có nhiều cạnh, phần sắp xếp chiếm ưu thế và thường được viết gọn O(m log m+n). Không vì DSU gần hằng số trung bình dồn mà báo toàn bộ Kruskal là O(n+m).

Nếu đầu vào đã được bảo đảm sắp theo trọng số không giảm, có thể không cần sort và phần xử lý cạnh trở thành O(n+m alpha(n)). Nhưng chỉ nhận cạnh theo thứ tự đầu vào khi có đúng bảo đảm đó. Một thứ tự bất kỳ có thể cho một cây khung đắt hơn.

Dừng khi đủ n-1 cạnh chỉ giảm số cạnh phải gọi unite sau khi sắp xếp. Mã vẫn đã đọc và sort toàn bộ m cạnh trước đó. Không dùng lệnh break để suy ra toàn bộ lời giải chỉ mất thời gian theo n.

### Bộ nhớ

Vector edges chứa O(m) bản ghi. Parent và componentSize của DSU chứa O(n) số nguyên; danh sách id được chọn có tối đa n-1 phần tử. Tổng bộ nhớ chính O(n+m), gồm cả khoảng O(log m) ngăn xếp nội bộ của cách sắp xếp chuẩn thông dụng không làm đổi cận tổng này.

Kích thước byte thực của một Edge còn phụ thuộc căn chỉnh của kiểu và trình biên dịch, không chỉ phép cộng số byte từng trường. Khi giới hạn bộ nhớ chặt, phải tính trên biểu diễn đang dùng, không suy ra mọi cách lưu O(m) đều bằng nhau về dung lượng.

Không cần giữ thêm danh sách kề của đồ thị gốc nếu chỉ xuất tổng và id MST. Nếu bài sau cần truy vấn trên MST, dựng danh sách kề của **n-1 cạnh đã chọn** là đủ cho phần cây đó.

### Đại diện thay đổi nhưng số thành phần có bất biến đơn giản

Sau mỗi cạnh được chấp nhận:

\[
\operatorname{components}=n-\lvert F\rvert.
\]

Một find có thể đổi nhiều parent do nén, nhưng không đổi số tập. Một unite thất bại cũng không đổi số tập hoặc kích thước tập.

Biến componentCount không cần đếm lại bằng cách duyệt mọi parent sau mỗi lần gộp. Làm vậy thêm O(n) cho từng cạnh và có thể khiến phần DSU mất lợi ích.

## 12. Khi nào chọn Kruskal và khi nào cần cách khác?

### Danh sách cạnh có sẵn, đồ thị thưa

Kruskal phù hợp khi đề cho các cạnh, số lượng vừa để lưu và sort, cần một MST hoặc một rừng khung nhỏ nhất. Không phải xây một thứ tự các đỉnh bắt đầu từ một nguồn.

Prim là một cách khác tìm MST bằng cách mở rộng một cây đang có. Với danh sách kề và heap, nó có thể phù hợp với đồ thị thưa; với biểu diễn ma trận và n vừa phải, cách chọn đỉnh bằng quét mảng có thể dùng O(n^2) thời gian.

Không có quy tắc Kruskal luôn nhanh hơn Prim. Cần xét cách cho dữ liệu, mật độ cạnh, lượng dữ liệu cần dựng và giới hạn bộ nhớ. Phần bài này tập trung vào khi có thể sắp xếp một danh sách cạnh hữu hạn.

### Đồ thị đầy đủ được mô tả bằng công thức

Nếu n đỉnh tạo mọi cặp cạnh, số cạnh cỡ n^2. Dựng hết danh sách để Kruskal có thể tốn bộ nhớ lớn ngay trước bước sort, dù đầu vào chỉ có tọa độ hoặc một công thức tính chi phí.

Có thể cần Prim không lưu mọi cạnh hoặc khai thác cấu trúc riêng của khoảng cách. Đừng gọi bài thưa chỉ vì số dòng đầu vào ít; số cạnh của đồ thị **được mô hình hóa** mới là lượng cần phân tích.

### Đồ thị có hướng

Cây khung nhỏ nhất vô hướng không tương đương bài chọn các cung có hướng nối từ một gốc tới mọi đỉnh. DSU chỉ quản lý quan hệ hợp nhất tập, không bảo đảm hướng đi từ gốc.

Nếu đầu vào có hướng và bài đòi cấu trúc có hướng, cần thuật toán và định nghĩa thích hợp. Không bỏ hướng rồi chạy Kruskal trừ khi đã chứng minh bài chỉ quan tâm kết nối vô hướng.

### Truy vấn động thêm hoặc xóa cạnh

Một DSU thông thường rất thuận lợi khi chỉ gộp các tập. Nó không hỗ trợ tách tập khi xóa một cạnh đã làm hai vùng nối lại.

Kruskal tĩnh không tự duy trì MST khi nhận từng cạnh mới theo thứ tự bất kỳ. Ví dụ đã chọn cạnh 1-2 giá 10 và 2-3 giá 10, sau đó xuất hiện cạnh 1-3 giá 1. Hai đầu đã cùng tập nên unite thất bại, nhưng MST mới phải thay một cạnh giá 10 để tổng còn 11.

Đây là lý do thứ tự tăng trọng số quan trọng. Nếu mọi cạnh đã biết, sort rồi xét là đúng. Nếu cạnh thay đổi theo thời gian và cần đáp án sau mỗi bước, phải có phương pháp phù hợp với bài động, không chỉ giữ DSU của một cây cũ.

### Cây khung lớn nhất

Nếu mục tiêu là tổng trọng số lớn nhất trong các cây khung, có thể xét cạnh theo trọng số giảm dần và giữ cùng kiểm tra DSU. Phép đổi cạnh có chứng minh đối xứng với bài nhỏ nhất.

Đây là một thay đổi mục tiêu được mô hình hóa rõ ràng. Không đảo comparator để thử cho tới khi khớp ví dụ mà không xác định đề cần nhỏ nhất hay lớn nhất.

## 13. Dùng lại DSU và kết quả cây khung đúng phạm vi

### Có những nhóm đã được nối sẵn miễn phí

Nếu đề cho một số kết nối hiện có không tính chi phí, có thể gộp chúng vào DSU trước, rồi xét các cạnh có thể xây thêm theo trọng số để nối những nhóm còn lại.

Khi ấy số lần gộp bổ sung cần thiết bằng số nhóm ban đầu trừ 1, không nhất thiết bằng n-1. Dữ liệu kết nối có sẵn cũng không nhất thiết tạo một cây nếu chúng được phép dư thừa.

Vì vậy không sao chép nguyên điều kiện chosenEdges.size()==n-1 của bài chính. Phải xác định đầu ra là những cạnh xây thêm hay một cây gồm cả các cạnh cũ, các cạnh cũ có bắt buộc giữ không và tổng chi phí tính phần nào.

### Một tập cạnh bắt buộc thuộc cây

Nếu đề yêu cầu một số cạnh cụ thể phải có trong cây, có thể đưa chúng vào DSU và cộng trọng số trước, nhưng phải kiểm tra chúng không tạo chu trình. Nếu một unite của cạnh bắt buộc thất bại, không tồn tại cây chứa toàn bộ tập bắt buộc đó.

Sau khi tập bắt buộc tạo một rừng hợp lệ, có thể co các thành phần của rừng và dùng các cạnh còn lại theo thứ tự trọng số để nối tiếp. Tổng tối ưu lúc này là tối ưu **có điều kiện chứa tập bắt buộc**, không nhất thiết bằng MST không ràng buộc.

Không nhầm trường hợp này với “đã có kết nối miễn phí”: cạnh bắt buộc có thể vẫn phải tính vào tổng và số cạnh của cây cuối cùng. Hai bài cần các biến đếm và cách tính chi phí phù hợp khác nhau.

### Truy vấn liên thông theo ngưỡng trọng số

Một ứng dụng gần với thứ tự của Kruskal là hỏi u,v có nối được khi chỉ cho dùng các cạnh trọng số không vượt X.

Có thể sắp xếp truy vấn theo X, giữ một DSU mới và lần lượt thêm mọi cạnh có w<=X trước khi trả truy vấn. Khi ấy các tập DSU mô tả đúng thành phần của đồ thị gồm các cạnh được phép.

Cần chú ý dấu `<=` của ngưỡng: các cạnh có trọng số đúng X phải được thêm trước khi trả câu hỏi đó. Nếu đề dùng w<X, quy tắc cập nhật đổi tương ứng.

Ứng dụng này dùng cùng kỹ năng sort và gộp tập, nhưng không cần ghi các cạnh được thêm thành một MST để trả câu hỏi. Không gộp trước những cạnh vượt ngưỡng chỉ vì chúng có mặt trong đồ thị gốc.

### DSU không cung cấp đường đi

Find(u)==find(v) cho biết có kết nối theo những lần gộp, không trả dãy cạnh dẫn từ u tới v. Mảng parent của DSU cũng không phải đường đó.

Nếu cần hỏi đường trên MST sau Kruskal, dựng cây thật từ các cạnh chọn, rồi tiền xử lý đúng thông tin: cha, độ sâu, tổng hoặc cực trị trên đường theo yêu cầu. Không cố lần theo đại diện DSU để khôi phục cạnh.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Lấy n-1 cạnh rẻ nhất không kiểm tra DSU | Có thể có chu trình và bỏ đỉnh | Chỉ chọn khi hai đầu khác tập |
| Gộp mọi cạnh trước vòng Kruskal | DSU không còn biểu diễn rừng đang chọn | Khởi tạo tập đơn, chỉ gộp cùng lúc chọn cạnh |
| Bỏ sort và xét thứ tự nhập bất kỳ | Có cây nhưng tổng có thể không tối ưu | Xét trọng số không giảm |
| Comparator dùng <= | Không tạo thứ tự nghiêm ngặt như sort yêu cầu | Dùng < và tiêu chí phụ rõ ràng |
| Comparator trả hiệu trọng số | Sai kiểu logic hoặc có thể tràn | So sánh trực tiếp hai giá trị |
| Unite không gọi find hai đầu | Có thể nối sai cấu trúc tập | Gộp hai đại diện hiện tại |
| Chỉ gắn parent mà quên cập nhật size | Quy tắc cân bằng không còn đúng | Cộng kích thước ở gốc mới |
| Tăng hoặc cộng kết quả dù unite thất bại | Đếm cả cạnh chu trình hoặc tự nối | Chỉ cập nhật trong nhánh gộp thành công |
| Giảm componentCount mọi lần gọi unite | Số tập không khớp cấu trúc | Chỉ giảm khi hai gốc khác nhau |
| Dùng parent DSU để in MST | Có thể in những cạnh không tồn tại | Lưu id cạnh được chấp nhận |
| Lấy vị trí sau sort làm id ban đầu | Xuất sai cạnh đầu vào | Lưu trường id trước sort |
| Tổng bằng int | Tràn khi có nhiều cạnh | Dùng kiểu đủ rộng từ bước cộng |
| Dùng -1 làm duy nhất dấu không thể trong bài cho tổng âm | Trùng với một đáp án hợp lệ | Dùng định dạng phân biệt theo đề |
| Không kiểm tra đủ n-1 cạnh | In tổng rừng như MST dù mất liên thông | Kiểm tra số cạnh hoặc số tập cuối |
| Cho rằng có hai trọng số bằng nhau thì MST không duy nhất | Nhầm điều kiện đủ với cần | Không kết luận chỉ từ sự trùng trọng số |
| Cho rằng mọi cạnh bị bỏ không thuộc MST nào | Sai khi có nhiều lựa chọn bằng giá | Chỉ kết luận không chọn cạnh đó trong rừng hiện tại |
| Coi O(alpha(n)) là toàn bộ chi phí | Bỏ mất sort và khởi tạo | Tính từng phần của lời giải |
| Dùng DSU tĩnh để xóa cạnh hoặc duy trì MST bất kỳ | Không biết cách tách hoặc thay cạnh | Chọn phương pháp đúng với cập nhật |

Trong một DSU dùng chỉ số 1 tới n, có thể cấp phát n+1 phần tử để truy cập thuận tiện. Ô 0 không thuộc đồ thị và không được tính là một thành phần thật. Đầu vào phải có số hiệu đỉnh đúng phạm vi, như đề đã bảo đảm.

Nếu muốn biết kích thước tập chứa u, cần đọc componentSize[find(u)], không đọc componentSize[u] khi u có thể không phải gốc. Nén đường đi không tự chuyển tổng kích thước từ gốc vào mọi thành viên.

## 15. Bộ ca tự kiểm thử

Các ca trong bảng độc lập. Cạnh được ghi kèm trọng số, còn id là thứ tự dòng trong từng ca.

| Ca | Dữ liệu chính | Kết quả cần có | Điều kiểm tra |
|---|---|---|---|
| Một đỉnh, không cạnh | n=1,m=0 | Cây rỗng, tổng 0 | Trường hợp n-1=0 |
| Một đỉnh, tự nối âm | Cạnh 1-1 giá -7 | Cây rỗng, tổng 0 | Tự nối không thuộc cây dù giá âm |
| Hai đỉnh không cạnh | n=2,m=0 | NO MST | Không liên thông |
| Một cạnh nối hai đỉnh | Cạnh 1-2 giá -1 | Tổng -1 và một id hợp lệ | Phân biệt tổng âm với không thể |
| Hai cạnh song song | 1-2 giá 8 và 1-2 giá 3 | Tổng 3 | Giữ danh tính cạnh và chọn giá rẻ |
| Tam giác cùng giá | Mỗi cạnh giá 1 | Tổng 2, bất kỳ hai id tạo cây | Nhiều MST hợp lệ |
| Chu trình rẻ, cạnh nối đắt | Tam giác giá 1, thêm cạnh tới đỉnh 4 giá 10 | Tổng 12 | Không lấy thẳng n-1 cạnh rẻ nhất |
| Đồ thị vốn là cây | n-1 cạnh nối được mọi đỉnh | Chọn toàn bộ cạnh | Không cần cạnh thừa để có MST |
| Hai vùng tách rời | Có cạnh trong mỗi vùng, không cạnh nối | NO MST | Tổng rừng không phải đáp án toàn cục |
| Trọng số đều 0 | Đồ thị liên thông có nhiều cạnh | Tổng 0, đúng n-1 id | Tổng 0 là hợp lệ |
| Có cả âm, 0, dương | Nhiều đường lựa chọn | So với tối ưu tham chiếu | Thứ tự trọng số có dấu |
| Tổng vượt int | Chuỗi ít nhất bốn cạnh giá 10^9 | Tổng ít nhất 4*10^9 | Long long |
| Nhiều cạnh song song lớn | m lớn nhưng n nhỏ | Đúng số cạnh, không đếm trùng | Chi phí sort theo m và các unite thất bại |
| Nhiều đỉnh cô lập | Một vùng có cạnh, các đỉnh khác cô lập | NO MST khi n>1 | Mọi đỉnh đều phải thuộc cây |

### Ca bắt buộc bỏ cạnh tạo chu trình

Dữ liệu vào:

```text
4 4
1 2 1
2 3 1
1 3 1
3 4 10
```

Kết quả của quy tắc phá hòa theo id:

```text
12
3
1 2 4
```

Sau cạnh id 1 và 2, ba đỉnh 1,2,3 đã cùng tập. Unite của id 3 trả false, không cộng thêm 1. Id 4 nối đỉnh 4 vào cây và hoàn tất.

Nếu mã in tổng 3 hoặc chọn ba id đầu, nó đang đếm cạnh mà chưa giữ đúng cấu trúc cây. Nếu vẫn chọn id 3 dù đã gọi unite, hãy kiểm tra giá trị trả về và nơi tăng biến đếm.

### Ca tổng âm hợp lệ

Dữ liệu vào:

```text
2 1
1 2 -1
```

Kết quả:

```text
-1
1
1
```

Đây là MST hợp lệ với tổng -1, khác hoàn toàn đầu ra một dòng NO MST. Đọc và kiểm tra kết quả phải theo định dạng đã mô tả, không chỉ nhìn dòng đầu có dấu âm.

### Kiểm tra tính hợp lệ của cây được xuất

Với kết quả không phải NO MST:

1. Có đúng n-1 id, đều thuộc đoạn 1 tới m và không lặp id.
2. Các cạnh tương ứng trong đầu vào nối được toàn bộ n đỉnh và không tạo chu trình.
3. Tổng trọng số của chính các id đó bằng tổng được báo.
4. Tổng bằng giá trị tối ưu từ một phương án tham chiếu khi cần kiểm tra tính tối ưu.

Có thể dựng một danh sách kề riêng từ các cạnh xuất rồi BFS để kiểm tra liên thông. Với đúng n-1 cạnh vô hướng và n đỉnh liên thông, cấu trúc đã là cây. Tự nối và cạnh trùng id cũng phải được kiểm tra theo dữ liệu thực, không chỉ đếm số dòng.

Một cây hợp lệ chưa chắc là cây nhỏ nhất. Hai điều kiện hợp lệ và tối ưu cần được đối chiếu riêng. Không chỉ kiểm tra dsu.components()==1 rồi coi đã xác nhận toàn bộ thuật toán sắp xếp đúng.

### Đối chiếu tối ưu bằng vét cạn trên đồ thị nhỏ

Với m nhỏ, chẳng hạn m<=18, có thể liệt kê mọi tập con có đúng n-1 cạnh:

- Dựng đồ thị con theo những id được chọn.
- Kiểm tra liên thông bằng một BFS hoặc DFS độc lập.
- Nếu liên thông, tính tổng và lấy giá trị nhỏ nhất.
- Nếu không tập con nào hợp lệ, kết luận không có MST.

Khi n=1, tập con rỗng là ứng viên và cho tổng 0. Khi m<n-1, không có tập con đủ số cạnh và n>1 thì không thể có cây khung. Cạnh song song vẫn là các phần tử khác nhau của tập cạnh, còn tự nối không giúp đạt liên thông.

Cách vét cạn có thể tốn thời gian theo 2^m, nên chỉ dùng làm tham chiếu nhỏ. Nó kiểm tra trực tiếp các tập cạnh và tổng, không dựa vào cùng thứ tự tham lam để xác nhận chính nó.

Một phương án tham chiếu khác là Prim được cài độc lập. Với n nhỏ, cách chọn đỉnh bằng quét mảng giúp tránh dùng lại phần sort cạnh của Kruskal. Hai lời giải có thể chọn các id khác nhau khi có nhiều MST; so tổng tối ưu và tính hợp lệ, không bắt buộc trùng một dãy cạnh mẫu.

### Kiểm tra riêng DSU trên các tập nhỏ

Có thể dùng một biểu diễn tham chiếu bằng nhãn tập, nơi mỗi lần gộp quét mọi đỉnh và đổi nhãn của một nhóm. Nó chậm O(n) mỗi lần nhưng đơn giản trên n nhỏ.

Đối chiếu sau các thao tác:

- Find(u)==find(v) có khớp việc hai đỉnh cùng nhãn không?
- Unite trả false khi và chỉ khi hai đầu đã cùng tập trước thao tác?
- Số thành phần có giảm đúng một khi unite trả true không?
- Kích thước đọc ở đại diện có bằng số đỉnh trong tập không?
- Unite(u,u) có giữ nguyên mọi tập không?

Không so số hiệu đại diện cụ thể với một giá trị cố định nếu hợp đồng chỉ yêu cầu một đại diện. Hai DSU đúng có thể dùng gốc khác nhau nhưng mô tả cùng phân hoạch.

### Các quan hệ hỗ trợ tự kiểm tra

Với bài MST trên n đỉnh:

- Hoán vị thứ tự nhập cạnh không làm đổi tổng tối ưu; id đầu vào cần ánh xạ lại khi kiểm tra cạnh.
- Đổi thứ tự hai đầu một cạnh vô hướng không làm đổi bài toán.
- Nhân mọi trọng số với cùng một số dương nhân tổng MST với số đó, miễn số học còn an toàn.
- Cộng cùng một hằng số c vào mọi cạnh làm tổng của mọi cây khung tăng đúng (n-1)c, vì mọi cây có cùng số cạnh. Với MST, phép này giữ thứ tự các cây; đây là tính chất khác bài đường đi có số cạnh thay đổi.
- Thêm một cạnh vào đồ thị đã có MST không làm tổng tối ưu tăng.
- Thêm tự nối, dù trọng số âm, không làm thay đổi tập ứng viên cây khung và tổng tối ưu.

Các quan hệ này không đủ thay cho đối chiếu trực tiếp. Một cây sai có thể vẫn giữ một vài quan hệ khi biến đổi dữ liệu. Chúng hữu ích khi kết hợp với ca phản ví dụ và lời giải tham chiếu nhỏ.

### Kiểm tra giới hạn lớn

Một cây dài kiểm tra khả năng xử lý n lớn mà không cần DFS đệ quy. Nhiều cạnh giá bằng nhau hoặc nhiều cạnh song song kiểm tra các lần unite thất bại. Một đồ thị gần liên thông nhưng còn một đỉnh cô lập kiểm tra điều kiện thất bại sau khi đọc hết cạnh.

Nếu muốn quan sát chi phí, tách số cạnh được xét khỏi thời gian sort. Chỉ chọn n-1 cạnh không có nghĩa đã gọi unite đúng n-1 lần, vì có thể bỏ qua rất nhiều cạnh tạo chu trình trước đó.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. DSU trong Kruskal mô tả đồ thị gốc hay các cạnh đã chọn?

Nó mô tả các thành phần của rừng cạnh đã chọn. Nếu gộp toàn bộ đồ thị gốc trước, DSU không còn làm được phép kiểm tra thêm cạnh có tạo chu trình với rừng hiện tại hay không.

### Câu 2. Vì sao unite thành công tương đương có thể thêm cạnh mà không tạo chu trình?

Hai đầu khác tập nghĩa là chưa có đường giữa chúng bằng các cạnh đã chọn. Nối hai cây khác nhau không tạo chu trình. Nếu cùng tập, đã có đường nối và cạnh mới khép một chu trình.

### Câu 3. Vì sao cần nối gốc nhỏ vào gốc lớn, thay vì nối hai số hiệu đầu vào?

Hai số hiệu đầu vào có thể không phải đại diện của tập. Gộp phải áp dụng lên hai gốc hiện tại để hợp nhất toàn bộ hai nhóm, còn quy tắc kích thước giúp giữ cây đại diện nông.

### Câu 4. Nén đường đi có làm đổi các cạnh MST đã chọn không?

Không. Nó chỉ thay cách biểu diễn các tập trong DSU. Các id cạnh được chọn lưu riêng và không thay đổi theo parent của DSU.

### Câu 5. Kruskal có dùng được trọng số âm không?

Có với bài cây khung vô hướng. Chứng minh dựa vào so sánh trọng số và phép đổi cạnh, không cần không âm. Cạnh tự nối vẫn bị bỏ và kết quả vẫn phải là cây.

### Câu 6. Cạnh bị Kruskal bỏ có chắc không nằm trong MST nào không?

Không. Khi có trọng số bằng nhau, nó có thể thuộc một MST khác. Chỉ cần biết bỏ nó ở trạng thái hiện tại vẫn cho phép hoàn thành một MST chứa các cạnh đã chọn.

### Câu 7. Nếu chọn được ít hơn n-1 cạnh sau khi xét hết thì có thể in tổng hiện tại không?

Chỉ khi đề yêu cầu rừng khung nhỏ nhất. Với bài cây khung toàn đồ thị, đó là trường hợp không liên thông và phải báo không thể theo định dạng đề.

### Câu 8. Một đỉnh với nhiều tự nối âm có MST tổng bao nhiêu?

Bằng 0. Cây trên một đỉnh có 0 cạnh. Tự nối không thuộc cây dù giúp giảm tổng của một đồ thị con được phép có chu trình.

### Câu 9. Tại sao tổng MST không bảo đảm đường ngắn nhất giữa từng cặp?

MST tối ưu tổng mạng được chọn. Một đường giữa hai đỉnh trong cây đó có thể dài hơn một cạnh hoặc một đường khác của đồ thị gốc, như ví dụ ba đỉnh ở phần đầu.

### Câu 10. Phần DSU gần hằng số có làm Kruskal thành O(n+m) không?

Không. Còn phải sắp xếp m cạnh. Với mã trong bài, phần này thường chiếm O(m log(m+1)); DSU chỉ làm kiểm tra và gộp nhanh sau khi đã có thứ tự.

### Câu 11. Có thể dùng parent DSU để khôi phục cây không?

Không. Parent của DSU là liên kết đại diện và có thể được nén qua những cặp đỉnh không có cạnh gốc. Muốn có cây thật, lưu các cạnh được chọn khi unite thành công.

### Câu 12. Cộng cùng một hằng số vào mỗi cạnh có giữ cây tối ưu không?

Có trong bài MST cố định n, vì mọi cây ứng viên có đúng n-1 cạnh và tổng đều đổi cùng một lượng. Không suy ra phép cộng này giữ đường đi ngắn nhất, vì các đường có thể có số cạnh khác nhau.

Kruskal kết hợp một thứ tự tham lam toàn cục với một cấu trúc kiểm tra chu trình cục bộ. Sắp cạnh đúng, gộp đúng hai đại diện và chỉ ghi cạnh khi gộp thành công là ba mốc cần thống nhất. Khi thêm kiểm tra đủ n-1 cạnh và kiểu số đủ rộng, lời giải xử lý được cả trọng số âm, cạnh song song và trường hợp không tồn tại cây khung trong cùng một cách cài.