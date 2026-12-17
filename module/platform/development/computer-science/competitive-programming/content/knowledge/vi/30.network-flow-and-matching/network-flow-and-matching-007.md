# Tìm ghép cặp trên đồ thị hai phía và sử dụng Hopcroft-Karp

Nhiều bài toán phân công có hai loại đối tượng: người và công việc, học sinh và vị trí, yêu cầu và tài nguyên. Một cạnh cho biết hai đối tượng có thể ghép với nhau, còn mỗi đối tượng chỉ được tham gia nhiều nhất một cặp.

Lấy một cạnh khả thi rồi giữ nguyên nó có thể làm mất cơ hội ghép các đối tượng còn lại. Một lời giải tối ưu cần có khả năng đổi những cặp đã chọn dọc theo một đường xen kẽ. Hopcroft–Karp tổ chức những phép đổi đó thành các pha: tìm độ dài đường tăng ngắn nhất bằng BFS, rồi tăng đồng thời theo một tập đường ngắn nhất không chung đỉnh.

Bài học xây dựng từ mô hình ghép cặp, giải thích vì sao tăng theo đường bảo toàn tính hợp lệ, trình bày cài đặt C++17 không dùng đệ quy và cách kiểm chứng kết quả bằng một phủ đỉnh cùng kích thước.

## 1. Xác định đúng bài toán ghép cặp

Cho đồ thị hai phía:

~~~text
G = (L hợp R, E)
L và R rời nhau
mọi cạnh có một đầu trong L, một đầu trong R
~~~

Một matching M là tập cạnh sao cho không có hai cạnh trong M chung đầu mút. Kích thước matching là số cạnh, cũng chính là số cặp được ghép.

Cần tìm matching có kích thước lớn nhất, gọi là maximum-cardinality matching. Định nghĩa này được trình bày trong [CP-Algorithms — Maximum Bipartite Matching](https://cp-algorithms.com/graph/kuhn_maximum_bipartite_matching.html).

### 1.1. Mỗi loại đối tượng có miền chỉ số riêng

Giả sử:

~~~text
L = {L1,L2,...,La}
R = {R1,R2,...,Rb}
~~~

L1 và R1 là hai đỉnh khác nhau dù cùng số chỉ mục 1. Cạnh (1,1) trong đầu vào hai phía không phải cạnh tự nối; nó nối L1 với R1.

Có thể lưu:

~~~text
adj[u] = danh sách chỉ số v bên phải có cạnh Lu–Rv
~~~

Không cần cộng a vào mọi chỉ số bên phải nếu đã dùng hai mảng mate riêng. Nếu dùng một đồ thị nhãn chung, phải ánh xạ miền R sang một khoảng khác.

### 1.2. Cạnh nghĩa là một cặp được phép

Ví dụ người u có thể nhận công việc v thì thêm cạnh u–v. Matching bảo đảm:

- Mỗi người nhận tối đa một công việc.
- Mỗi công việc được giao tối đa một người.

Điều này giả định mỗi cạnh là lựa chọn riêng lẻ không có chi phí hay điều kiện chéo khác.

Nếu một người có thể nhận nhiều việc, matching một–một không mô hình đúng giới hạn đó. Nếu mỗi việc có giá tiền và cần tối đa hóa tổng tiền, mục tiêu cũng đã khác.

### 1.3. Số cặp và số đỉnh đã ghép

Một matching kích thước k có:

~~~text
k đỉnh đã ghép ở L
k đỉnh đã ghép ở R
2k đỉnh đã ghép tổng cộng
~~~

Không tăng đáp án 2 khi nhận một cặp. Đề hỏi số cặp thường cần k.

Luôn có:

~~~text
0 <= k <= min(a,b)
~~~

Nếu lời giải vượt cận này, gần như chắc chắn có lỗi dùng lại một đầu mút hoặc đếm lặp.

### 1.4. Bão hòa một phía và ghép hoàn hảo

Matching bão hòa L nếu mọi đỉnh trái được ghép, tức k=a. Điều đó có thể xảy ra khi a<b và vẫn còn đỉnh phải chưa ghép.

Một matching hoàn hảo ghép mọi đỉnh ở cả hai phía. Khi đó cần:

~~~text
a=b và k=a=b
~~~

Không dùng điều kiện k=min(a,b) để kết luận hoàn hảo khi hai phía có số đỉnh khác nhau.

## 2. Ghép cực đại theo bao hàm khác ghép lớn nhất

Hai thuật ngữ dễ bị dùng lẫn:

| Khái niệm | Điều được bảo đảm |
|---|---|
| Maximal matching | Không thêm trực tiếp được một cạnh mà vẫn giữ mọi cạnh cũ |
| Maximum matching | Không có matching nào có nhiều cạnh hơn |

Maximum luôn maximal, nhưng chiều ngược lại không đúng.

### 2.1. Phản ví dụ chỉ có ba cạnh

~~~text
L1 nối R1,R2
L2 nối R1
~~~

Chọn trước L1–R1. Khi đó L2 không còn đỉnh phải trống kề nó. Matching gồm một cạnh là maximal: không thể chỉ thêm một cạnh mới mà giữ L1–R1.

Nhưng có matching hai cạnh:

~~~text
L1–R2
L2–R1
~~~

Muốn đạt được nó, phải đổi cặp cũ của L1. Thuật toán cần một cơ chế tái phân công, không chỉ tìm hai đầu đang trống rồi nối.

### 2.2. Bậc nhỏ trước không phải chứng minh tối ưu

Ưu tiên đỉnh có ít lựa chọn đôi khi giúp một phép tham lam, nhưng không bảo đảm tối ưu trên mọi đồ thị hai phía tổng quát.

Có thể dùng matching tham lam làm trạng thái bắt đầu, rồi tiếp tục đường tăng đến khi không còn. Trạng thái ban đầu tốt chỉ giảm việc phải làm; điều kiện kết thúc theo đường tăng mới chứng minh tính tối ưu.

Không đổi một thứ tự duyệt rồi suy rằng bước tái ghép không còn cần thiết.

## 3. Lưu matching bằng hai mảng đối xứng

Dùng chỉ số 1-based, số 0 biểu thị chưa ghép:

~~~text
mateL[u] = v nếu Lu ghép với Rv, ngược lại 0
mateR[v] = u nếu Rv ghép với Lu, ngược lại 0
~~~

Bất biến:

~~~text
mateL[u]=v khác 0
khi và chỉ khi
mateR[v]=u
~~~

Và mọi cặp khác 0 phải là cạnh có trong E.

### 3.1. Vì sao cần cả hai hướng?

Khi đi từ u bên trái tới v bên phải:

- Nếu mateR[v]=0, đã chạm một đầu trống.
- Nếu mateR[v]=w khác 0, muốn dùng v cho u thì phải tìm chỗ thay thế cho w.

Mảng mateR giúp đi ngược một cạnh đang ghép. Mảng mateL giúp nhận biết đầu trái còn trống, xuất phương án và kiểm tra đối xứng.

Không lưu mỗi mateL rồi quét toàn bộ L để tìm ai đang giữ v ở từng bước: việc đó thêm một chi phí lớn không cần thiết.

### 3.2. Không xóa cặp cũ tùy tiện

Nếu v đang ghép với w, không chỉ gán v cho u rồi bỏ w mà vẫn tăng đáp án. Làm như vậy có thể đổi một cặp thành một cặp, không tăng số lượng, hoặc tạo hai mảng không đối xứng.

Một phép đổi hợp lệ phải xử lý trọn đường xen kẽ để mọi đỉnh trung gian vẫn có đúng một bạn ghép.

## 4. Đường xen kẽ và đường tăng

Với matching hiện tại M:

- Một đường xen kẽ đi qua các cạnh luân phiên ngoài M và trong M.
- Một đường tăng bắt đầu và kết thúc ở hai đỉnh chưa ghép, bắt đầu và kết thúc bằng cạnh ngoài M.

Trong đồ thị hai phía, có thể hướng phép tìm từ đỉnh trái trống đến đỉnh phải trống:

~~~text
L trống
-- cạnh chưa ghép --> R
-- cạnh đang ghép --> L
-- cạnh chưa ghép --> R
...
-- cạnh chưa ghép --> R trống
~~~

Đường có số cạnh lẻ.

### 4.1. Lật trạng thái cạnh tăng matching thêm một

Giả sử đường tăng có 2d−1 cạnh:

- d cạnh đang không thuộc matching.
- d−1 cạnh đang thuộc matching.

Bỏ các cạnh cũ của đường, thêm các cạnh mới của đường:

~~~text
kích thước mới = k - (d-1) + d = k+1
~~~

Hai đầu trống trở thành đã ghép. Mỗi đỉnh trung gian bỏ một cạnh ghép cũ và nhận một cạnh ghép mới, nên vẫn có đúng một bạn ghép.

Các đỉnh ngoài đường không thay đổi.

### 4.2. Đường tăng của ví dụ ba cạnh

Matching hiện tại là L1–R1.

Đường tăng:

~~~text
L2 -> R1 -> L1 -> R2
~~~

L2–R1 và L1–R2 là cạnh mới; R1–L1 là cạnh đang ghép.

Sau khi lật:

~~~text
mateL[1]=2
mateL[2]=1
mateR[1]=2
mateR[2]=1
~~~

Số cặp tăng từ 1 lên 2.

Đường tăng không cần một cạnh trực tiếp giữa hai đầu trống. Nó có thể đổi nhiều lựa chọn đã có ở giữa.

### 4.3. Khi nào được kết luận tối ưu?

Bổ đề Berge: một matching có kích thước lớn nhất khi và chỉ khi không tồn tại đường tăng so với nó.

Một hướng dễ thấy: có đường tăng thì lật nó sẽ có matching lớn hơn.

Với hướng còn lại, so M với một matching M* lớn hơn. Đồ thị tạo bởi các cạnh thuộc đúng một trong hai matching phân rã thành đường và chu trình xen kẽ. Vì M* nhiều cạnh hơn, ít nhất một thành phần là một đường có nhiều hơn một cạnh của M* so với M. Đường đó là đường tăng cho M.

Lập luận đường tăng và tiêu chuẩn không còn đường tăng được giải thích trong [CP-Algorithms — Berge's Lemma và thuật toán Kuhn](https://cp-algorithms.com/graph/kuhn_maximum_bipartite_matching.html#berges-lemma).

Vì vậy “không còn cạnh nối trực tiếp hai đầu trống” chưa đủ. Cần không còn **bất kỳ đường tăng** nào.

## 5. Từ tăng một đường sang tăng theo pha

Một thuật toán như Kuhn tìm một đường tăng cho từng đỉnh trái. Nó dễ cài đặt và phù hợp nhiều bài nhỏ, với cận thường viết O(a*m) cho a đỉnh trái và m cạnh.

Hopcroft–Karp cải thiện bằng cách gom nhiều đường tăng **ngắn nhất** trong cùng một pha.

Mỗi pha:

1. BFS từ mọi đỉnh trái đang trống để tìm khoảng cách đường tăng ngắn nhất.
2. Tìm một tập các đường tăng ở đúng độ dài đó, đôi một không chung đỉnh, đến mức không thể thêm một đường như vậy nữa.
3. Lật các đường đó và tăng matching.
4. Dựng lại lớp cho pha tiếp theo.

Chỉ cần một tập đường ngắn nhất **maximal** theo khả năng thêm đường không chung đỉnh; không cần tìm tập có số đường lớn nhất trong pha.

### 5.1. Vì sao nhấn mạnh ngắn nhất?

BFS dựng những lớp mô tả các đường tăng ngắn nhất hiện có. DFS chỉ đi theo các lớp tăng dần và kết thúc ở tầng trống gần nhất.

Sau khi xử lý một pha đầy đủ, độ dài đường tăng ngắn nhất còn lại tăng nghiêm ngặt, hoặc không còn đường tăng.

Tính chất này là cơ sở cho cận số pha O(sqrt(V)). Nếu chỉ tăng một đường tùy ý rồi dựng BFS lại, chưa thực hiện cơ chế của Hopcroft–Karp.

### 5.2. Không cần tối ưu số đường của riêng một pha

Ở matching rỗng, mọi cạnh là đường tăng độ dài 1. Một cách chọn tham lam các cạnh không chung đỉnh có thể chỉ lấy được 3 đường dù có cách lấy 4.

Tập 3 đường vẫn hợp lệ cho pha nếu đã maximal: không còn cạnh nào nối hai đỉnh chưa bị dùng trong pha.

Pha sau có thể cần một đường dài hơn để sửa những cặp đó. Thuật toán tối ưu matching cuối, không bắt buộc mỗi pha tăng được nhiều nhất có thể.

## 6. Ví dụ bốn cặp cần một đường tăng dài

Đồ thị:

~~~text
L1 nối R1,R2
L2 nối R1
L3 nối R2,R3
L4 nối R3,R4
~~~

Đọc danh sách theo đúng thứ tự trên.

### 6.1. Pha đầu

Matching rỗng, mọi đỉnh trái đều là nguồn BFS. Đường tăng ngắn nhất có một cạnh.

Một lượt chọn theo thứ tự L1,L2,L3,L4 có thể nhận:

~~~text
L1–R1
L3–R2
L4–R3
~~~

L2 chưa ghép; R4 chưa ghép.

Không thể thêm một cạnh độ dài 1 giữa hai đầu còn trống vì L2 chỉ kề R1 đã dùng. Tập đường tăng của pha là maximal, dù matching chưa có kích thước lớn nhất.

### 6.2. Pha sau phải tái ghép cả chuỗi

Đường tăng:

~~~text
L2 -> R1 -> L1 -> R2 -> L3 -> R3 -> L4 -> R4
~~~

Có 7 cạnh, 4 cạnh mới và 3 cạnh cũ.

Sau khi lật:

~~~text
L1–R2
L2–R1
L3–R3
L4–R4
~~~

Matching đạt 4, bằng min(a,b)=4, nên hoàn hảo.

### 6.3. Điều ví dụ muốn kiểm tra

Nếu chỉ thử ghép L2 vào một đỉnh phải trống kề trực tiếp, sẽ không tìm được gì.

Nếu cho phép đổi L1 nhưng không tiếp tục qua L3,L4, vẫn chưa mở được R4.

Nếu BFS đầu tiên chỉ bắt đầu từ một đỉnh trái trống tùy ý, nó có thể không xây đúng lớp ngắn nhất tính từ **mọi** nguồn cần xét trong pha.

Ví dụ này cho thấy việc đổi ghép không phải một ngoại lệ; nó là thao tác cốt lõi của matching tối ưu.

## 7. BFS với khoảng cách chỉ lưu ở phía trái

Để tránh lưu cả lớp L và R, dùng một bước nén:

~~~text
từ Lu xét cạnh chưa ghép Lu–Rv
nếu Rv đã ghép với Lw, đi ngay tới Lw
~~~

Một lần chuyển u→w như vậy đại diện hai cạnh của đường xen kẽ.

Đặt:

~~~text
dist[u]=0 cho mọi đỉnh trái trống
dist[u]=INF cho các đỉnh trái còn lại
shortest=INF
~~~

shortest là số cạnh **chưa ghép** trên một đường tăng ngắn nhất. Độ dài tính bằng mọi cạnh gốc sẽ là:

~~~text
2*shortest - 1
~~~

### 7.1. Gặp đỉnh phải đang ghép

Với cạnh u–v chưa ghép, nếu mateR[v]=w khác 0, có thể tới w qua một cạnh chưa ghép và một cạnh đang ghép:

~~~text
nếu dist[w] chưa được gán:
    dist[w] = dist[u]+1
    đưa w vào hàng đợi
~~~

Phải đi theo mateR[v], không tự chọn một đỉnh trái khác kề v. Cạnh đi từ phải sang trái trong đường xen kẽ là cạnh đang ghép duy nhất của v.

### 7.2. Gặp đỉnh phải trống

Nếu mateR[v]=0:

~~~text
shortest = min(shortest, dist[u]+1)
~~~

Đã tìm được một đường tăng. Nhưng cần tiếp tục xử lý các đỉnh trái ở những lớp còn có thể dẫn tới cùng độ dài ngắn nhất.

Không chỉ tìm một đường rồi kết thúc cả pha ngay.

### 7.3. Cắt các lớp quá sâu

Chỉ mở rộng u khi:

~~~text
dist[u] < shortest
~~~

Một đỉnh trái ở dist bằng shortest không thể kết thúc đường có cùng shortest sau khi đi thêm cạnh.

BFS có thể đã đưa một số đỉnh sâu vào hàng đợi trước khi thấy đầu trống gần nhất; điều kiện mở rộng ngăn chúng tạo đường dài hơn trong pha.

Nếu shortest vẫn INF sau BFS, không có đường tăng nào và matching hiện tại tối ưu.

### 7.4. Cạnh đang ghép không đi xuôi L→R

Nếu mateL[u]=v, cạnh u–v là cạnh đang ghép và không phải bước xuôi hợp lệ từ L sang R.

Có thể bỏ qua nó một cách tường minh. Trong một số mẫu, thử nó cũng không tiến lớp vì mateR[v]=u, nhưng viết rõ phép bỏ giúp giữ đúng ý nghĩa đường xen kẽ.

BFS không chỉ là duyệt đồ thị vô hướng thông thường từ các đỉnh trống: chiều được phép phụ thuộc matching hiện tại.

## 8. Tìm một tập maximal đường tăng ngắn nhất trong pha

Sau BFS, giữ dist và shortest cố định theo **matching ở đầu pha**. Tìm đường chỉ theo các lớp đó.

Một mẫu DFS đệ quy có thể thực hiện việc này. Mã trong bài dùng ngăn xếp tường minh để không cần một chuỗi lời gọi sâu khi đường tăng dài.

Để cách chọn đường trong pha rõ ràng, ta loại khỏi tìm kiếm những đỉnh đã nằm trên một đường thành công của pha. Những đường được chọn vì thế đôi một không chung đỉnh.

### 8.1. Điều kiện đi qua một cạnh

Tại đỉnh trái u, xét cạnh chưa ghép u–v.

Nếu v đã được dùng trong một đường thành công của pha, bỏ qua.

Nếu v đang trống, chỉ được kết thúc khi:

~~~text
dist[u]+1 = shortest
~~~

Nếu v ghép với w, chỉ được đi tiếp tới w khi:

~~~text
dist[w] = dist[u]+1
dist[w] < shortest
~~~

Các đỉnh trái đã được dùng bởi một đường thành công được đánh dấu không còn hoạt động trong dist. Không đi vào chúng lần nữa.

Không chấp nhận một đầu phải trống sâu hơn shortest chỉ vì nó cũng tăng matching: pha này phải xử lý đường tăng ở đúng độ dài BFS đã tìm.

### 8.2. Hai dãy biểu diễn đường đang thử

Giữ:

~~~text
leftPath = [u0,u1,...,ud]
viaRight = [v0,v1,...,v(d-1)]
~~~

Với mỗi i<d:

~~~text
ui -- cạnh chưa ghép --> vi
vi -- cạnh đang ghép --> u(i+1)
~~~

Vì vậy:

~~~text
viaRight.size() + 1 = leftPath.size()
~~~

Khi đỉnh trái cuối ud gặp một đỉnh phải trống vEnd ở đúng lớp kết thúc, đã có đường tăng đầy đủ.

Lật đường bằng:

~~~text
ud ghép vEnd
u(d-1) ghép v(d-1)
...
u0 ghép v0
~~~

Các giá trị đường đã được lưu trước khi sửa mảng mate, nên không làm mất thông tin về cạnh cũ trong lúc đổi.

### 8.3. Không sửa matching khi mới đi thử

Nếu thử một nhánh rồi gặp ngõ cụt, ta chỉ quay lui ngăn xếp. Matching chưa thay đổi.

Chỉ cập nhật cả hai mảng mate sau khi tìm được đầu phải trống và có đủ đường để lật.

Việc gán lại từng cặp ngay khi vừa đi xuống có thể làm matching tạm không hợp lệ rồi không được hoàn tác đầy đủ khi thất bại.

### 8.4. Con trỏ cạnh của mỗi đỉnh trái

Giữ nextEdge[u] là vị trí cạnh tiếp theo chưa xét của u trong **pha hiện tại**.

Khi thử một cạnh, tăng con trỏ ngay. Nếu đường từ đó thất bại, không quay lại quét cùng cạnh từ đầu cho một nguồn khác của pha.

Khi u không còn cạnh cho phép, đặt dist[u]=INF và quay lui. Nó không thể hoàn thành một đường ngắn nhất còn lại của pha, vì những đường thành công chỉ loại thêm đỉnh, không tạo một lựa chọn mới trong đồ thị lớp còn lại.

Ở pha BFS mới, dist và nextEdge được khởi tạo lại. Một đỉnh thất bại ở pha này vẫn có thể hữu ích khi matching và độ dài đường đã đổi.

### 8.5. Vì sao thay mate giữa pha không phá lớp của phần còn lại?

Khi lật một đường, chỉ mate của các đỉnh trên đường đó thay đổi. Những đỉnh này được đánh dấu đã dùng và không được tham gia đường khác trong pha.

Với các đỉnh chưa dùng:

- Cạnh ghép cũ giữa chúng không thay đổi.
- Quan hệ đi lớp của phần còn lại vẫn là quan hệ BFS đầu pha.
- Không có một cạnh ghép mới nối một đỉnh dùng với một đỉnh chưa dùng; mọi cặp mới đều nằm trên chính đường vừa lật.

Do đó có thể lưu matching bằng hai mảng hiện tại, đồng thời bỏ các đỉnh đường thành công để giữ đúng tìm kiếm trên phần lớp chưa dùng.

### 8.6. Maximal theo đường không chung đỉnh

Ta thử từ mọi đỉnh trái còn trống. Khi một nguồn thất bại, toàn bộ đường lớp còn lại từ nguồn đó đã được xét theo con trỏ và những ngõ cụt.

Sau khi xử lý đủ nguồn, không thể thêm một đường tăng ngắn nhất nữa mà không dùng lại đỉnh của các đường đã chọn.

Điều đó đủ cho một pha Hopcroft–Karp. Không cần giải thêm một bài tối ưu riêng để tìm số đường không chung đỉnh lớn nhất ở trong pha.

## 9. Chương trình Hopcroft–Karp C++17 không đệ quy

### 9.1. Hợp đồng đầu vào và đầu ra

Đầu vào:

~~~text
a b m
m dòng:
    u v
~~~

Trong đó:

- a là số đỉnh trái, đánh số 1..a.
- b là số đỉnh phải, đánh số 1..b.
- Dòng u v là cạnh Lu–Rv.
- 0<=a,b<=200000.
- 0<=m<=1000000.
- Mọi đầu mút thuộc miền tương ứng; nếu một phía rỗng thì m=0.
- Có thể có các dòng cạnh trùng nhau.

Đầu ra:

1. Kích thước matching lớn nhất.
2. Mỗi dòng sau là một cặp u v đã chọn, in theo u tăng dần.

Chương trình tìm một matching tối ưu theo số cặp, không tối ưu trọng số, thứ tự từ điển hoặc một tiêu chí phá hòa khác.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>

using namespace std;

class HopcroftKarp {
private:
    static constexpr int INF = 1000000000;

    int leftCount;
    int rightCount;
    int shortest;

    vector<vector<int>> adj;
    vector<int> mateL;
    vector<int> mateR;
    vector<int> dist;
    vector<int> nextEdge;
    vector<unsigned char> usedRight;

    vector<int> leftPath;
    vector<int> viaRight;

    bool buildLayers() {
        fill(dist.begin(), dist.end(), INF);
        queue<int> q;
        shortest = INF;

        for (int u = 1; u <= leftCount; ++u) {
            if (mateL[u] == 0) {
                dist[u] = 0;
                q.push(u);
            }
        }

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            if (dist[u] >= shortest) {
                continue;
            }

            for (int v : adj[u]) {
                if (mateL[u] == v) {
                    continue;
                }

                int w = mateR[v];

                if (w == 0) {
                    shortest = min(shortest, dist[u] + 1);
                } else if (dist[w] == INF) {
                    dist[w] = dist[u] + 1;
                    q.push(w);
                }
            }
        }

        return shortest != INF;
    }

    bool augmentFrom(int start) {
        leftPath.clear();
        viaRight.clear();
        leftPath.push_back(start);

        while (!leftPath.empty()) {
            int u = leftPath.back();
            bool descended = false;

            while (nextEdge[u] <
                   static_cast<int>(adj[u].size())) {

                int v = adj[u][nextEdge[u]++];
                if (usedRight[v] || mateL[u] == v) {
                    continue;
                }

                int w = mateR[v];

                if (w == 0) {
                    if (dist[u] + 1 != shortest) {
                        continue;
                    }

                    int last =
                        static_cast<int>(leftPath.size()) - 1;

                    for (int i = last; i >= 0; --i) {
                        int pathLeft = leftPath[i];
                        int pathRight =
                            (i == last ? v : viaRight[i]);

                        mateL[pathLeft] = pathRight;
                        mateR[pathRight] = pathLeft;

                        usedRight[pathRight] = 1;
                        dist[pathLeft] = INF;
                    }

                    return true;
                }

                if (dist[w] == dist[u] + 1 &&
                    dist[w] < shortest) {

                    viaRight.push_back(v);
                    leftPath.push_back(w);
                    descended = true;
                    break;
                }
            }

            if (descended) {
                continue;
            }

            // No shortest augmenting path remains through u
            // in the unused part of the current layered graph.
            dist[u] = INF;
            leftPath.pop_back();

            if (!viaRight.empty()) {
                viaRight.pop_back();
            }
        }

        return false;
    }

public:
    HopcroftKarp(int a, int b)
        : leftCount(a),
          rightCount(b),
          shortest(INF),
          adj(a + 1),
          mateL(a + 1, 0),
          mateR(b + 1, 0),
          dist(a + 1, INF),
          nextEdge(a + 1, 0),
          usedRight(b + 1, 0) {

        leftPath.reserve(a);
        viaRight.reserve(a);
    }

    void addEdge(int u, int v) {
        adj[u].push_back(v);
    }

    int maximumMatching() {
        // This invocation starts from an empty matching.
        fill(mateL.begin(), mateL.end(), 0);
        fill(mateR.begin(), mateR.end(), 0);

        int matchingSize = 0;

        while (buildLayers()) {
            fill(nextEdge.begin(), nextEdge.end(), 0);
            fill(usedRight.begin(), usedRight.end(), 0);

            for (int u = 1; u <= leftCount; ++u) {
                if (mateL[u] == 0 &&
                    dist[u] != INF &&
                    augmentFrom(u)) {

                    ++matchingSize;
                }
            }
        }

        return matchingSize;
    }

    const vector<int>& leftMatches() const {
        return mateL;
    }

    const vector<int>& rightMatches() const {
        return mateR;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int a, b, m;
    if (!(cin >> a >> b >> m)) {
        return 0;
    }

    HopcroftKarp solver(a, b);

    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        solver.addEdge(u, v);
    }

    int answer = solver.maximumMatching();
    cout << answer << '\n';

    const vector<int>& mateL = solver.leftMatches();

    for (int u = 1; u <= a; ++u) {
        if (mateL[u] != 0) {
            cout << u << ' ' << mateL[u] << '\n';
        }
    }

    return 0;
}
~~~

rightCount mô tả kích thước phía phải và được dùng khi cấp phát các mảng tương ứng. Đồ thị chỉ lưu danh sách từ L sang R; mateR cung cấp bước ngược của cạnh đã ghép.

### 9.3. Những bất biến của ngăn xếp

Trước mỗi lần xét đỉnh trên cùng:

~~~text
viaRight.size() = leftPath.size()-1
~~~

Mỗi viaRight[i] đang ghép với leftPath[i+1], và leftPath[i] có một cạnh chưa ghép đến viaRight[i].

Khi đi xuống, thêm một right nối và một left kế tiếp. Khi quay lui, bỏ một left và right dẫn tới nó.

Ở gốc đường, viaRight rỗng. Lệnh kiểm tra trước pop bảo đảm không lấy phần tử ngoài miền.

Các lớp dist tăng nghiêm ngặt khi đi xuống, nên không thể có vòng lặp hoặc cùng một left xuất hiện hai lần trong đường.

### 9.4. Vì sao không cần xóa riêng mọi mate cũ lúc lật?

Các đỉnh trái trung gian trước đây ghép với right đứng ngay trước chúng trên đường. Right đó sẽ được ghép lại với left trước nữa.

Do đó mỗi right cũ trên đường đều được ghi đè bởi một cặp mới, còn right cuối ban đầu trống được nhận thêm. Left gốc ban đầu trống cũng được nhận thêm.

Không có một right cũ bị bỏ lại ngoài đường. Mọi đỉnh ngoài đường giữ nguyên mate.

Đây là tính chất của việc lật một đường tăng hoàn chỉnh, không phải lý do cho phép ghi đè một cặp riêng lẻ khi chưa có đường.

### 9.5. Dòng đánh dấu sau thành công

Mỗi left trên đường được đặt dist=INF để không dùng lại trong pha. Mỗi right trên đường có usedRight=1.

Hai cách đánh dấu áp dụng cho hai miền khác nhau. Không dùng một mảng visited có chỉ số chung u và v khi L1 và R1 là hai đỉnh khác nhau.

Ở đầu pha sau, BFS gán lại dist và usedRight được xóa. Các đỉnh đó được phép tham gia các đường tăng dài hơn nếu cần tái ghép tiếp.

### 9.6. Ví dụ vào–ra của chuỗi tái ghép

~~~text
4 4 7
1 1
1 2
2 1
3 2
3 3
4 3
4 4
~~~

Một đầu ra tối ưu, cũng là kết quả của thứ tự duyệt trong mã, là:

~~~text
4
1 2
2 1
3 3
4 4
~~~

Đầu ra có 4 dòng cặp, không phải 8 dòng đỉnh. Mỗi đỉnh xuất hiện trong nhiều nhất một cặp và mọi cặp đều có cạnh đầu vào.

### 9.7. Cạnh trùng không tạo thêm quyền ghép

Hai dòng Lu–Rv không cho phép u hoặc v tham gia hai cặp. Matching vẫn ghép theo đỉnh.

Mã giữ cạnh trùng; chúng chỉ làm tăng số bản ghi phải quét. Có thể sort và unique từng adj[u] nếu dữ liệu có nhiều trùng, nhưng phải tính cả thời gian tiền xử lý.

Nếu đề coi các cạnh có ID riêng và yêu cầu ID của cạnh đã chọn, cần lưu thêm ID. Hai mảng mate theo cặp đầu mút đủ cho giao diện hiện tại.

### 9.8. Khởi tạo lại khi gọi hàm

maximumMatching trong mã bắt đầu bằng matching rỗng mỗi lần gọi. Vì vậy không trả một biến đếm 0 trong khi giữ mate của lần chạy cũ.

Nếu muốn hỗ trợ thêm cạnh rồi tiếp tục từ matching hiện tại, phải thiết kế một giao diện khác giữ đúng số cặp và bất biến của trạng thái. Không bỏ hai dòng fill rồi giữ nguyên mọi giả định về cách dùng hàm.

## 10. Vì sao thuật toán tìm được matching lớn nhất?

### 10.1. Mọi trạng thái sau tăng vẫn là matching

Khởi đầu rỗng là matching hợp lệ.

Mỗi đường tìm được là đường tăng: bắt đầu ở left trống, kết thúc ở right trống, đi xen kẽ theo mateR và cạnh chưa ghép. Lật đường bảo toàn một bạn ghép cho mỗi đỉnh trung gian và thêm một cặp tổng cộng.

Các đường trong cùng pha không chung đỉnh, nên các phép đổi của chúng không xung đột.

### 10.2. BFS không bỏ sót đường tăng

Từ mọi left trống, BFS xét mọi cạnh xuôi chưa ghép. Nếu gặp right đã ghép, bước ngược tới bạn ghép của nó được xác định duy nhất.

Vì vậy mọi đường tăng có thể được biểu diễn bằng một chuỗi bước nén của BFS. Nếu còn đường tăng, shortest sẽ được gán hữu hạn.

Dừng mở rộng ở những lớp không thể cải thiện shortest không làm mất một đường ngắn nhất.

### 10.3. Điều kiện kết thúc chứng minh tối ưu

Vòng ngoài kết thúc khi buildLayers không tìm được right trống từ bất kỳ left trống nào qua đường xen kẽ.

Khi đó không có đường tăng. Theo bổ đề Berge, matching là maximum.

Tính đúng cuối cùng dựa vào không còn đường tăng. Cách gom đường ngắn nhất theo pha giải thích thêm vì sao việc đạt trạng thái đó nhanh hơn cách tăng tùy ý từng đường.

## 11. Cận số pha và độ phức tạp

Gọi:

~~~text
V = a+b
E = m, tính cả bản ghi cạnh trùng nếu giữ chúng
~~~

Một pha có:

- BFS O(V+E).
- Khởi tạo con trỏ và cờ O(V).
- Tìm các đường bằng con trỏ cạnh O(V+E).
- Lật những đường đôi một rời đỉnh, tổng độ dài O(V) trong pha.

nextEdge chỉ tăng trong pha, mỗi bản ghi kề được thử nhiều nhất một lần ở bước DFS tường minh.

### 11.1. Vì sao đường tăng ngắn nhất dài lên sau pha?

Xét đồ thị xen kẽ ở đầu pha với các lớp BFS. Mỗi đường ngắn nhất đi từ lớp nguồn tới lớp kết thúc mà không thể bỏ qua một mức cần thiết.

Pha chọn một tập maximal các đường như vậy không chung đỉnh và lật chúng. Nếu còn đường tăng có cùng độ dài hoặc ngắn hơn sau pha, quan hệ lớp và các cạnh đổi chiều trên những đường vừa lật cho phép rút ra một đường ngắn nhất trong phần lớp chưa dùng, mâu thuẫn tính maximal của pha.

Kết quả chuẩn này là cơ sở phân tích Hopcroft–Karp; có thể xem phần thuật toán và chứng minh độ dài đường tăng trong [tài liệu của TUM về Hopcroft–Karp](https://algorithms.discrete.ma.tum.de/matching/hopcroft-karp/).

Ý chính cần giữ khi cài đặt là tìm đủ một tập maximal ở **cùng độ dài ngắn nhất**, không phải chỉ làm một BFS rồi tăng tùy ý một đường.

### 11.2. Chia số pha thành hai giai đoạn

Sau khoảng sqrt(V) pha, nếu thuật toán chưa dừng, độ dài đường tăng ngắn nhất đã có cỡ ít nhất sqrt(V), bỏ qua các hệ số hằng.

So matching hiện tại M với một matching tối ưu M*. Phần khác nhau phân rã thành các đường và chu trình xen kẽ không chung đỉnh. Mỗi đơn vị thiếu hụt |M*|−|M| ứng với một đường tăng cho M.

Mỗi đường này cần cỡ sqrt(V) đỉnh, còn tổng chỉ có V đỉnh, nên số cặp thiếu còn O(sqrt(V)).

Mỗi pha còn lại tăng ít nhất một cặp, vì BFS đã thấy đường tăng. Do đó có thêm không quá O(sqrt(V)) pha.

Cộng hai giai đoạn cho O(sqrt(V)) pha.

### 11.3. Cận thời gian đầy đủ

Với cách giữ cả đỉnh cô lập và quét các mảng theo pha:

~~~text
Thời gian: O((V+E)*sqrt(V+1))
Bộ nhớ: O(V+E)
~~~

Cận thường viết O(E*sqrt(V)) khi đã bỏ đỉnh cô lập hoặc giả sử E đủ lớn so với V. Giữ hạng V làm rõ chi phí những mảng và các phía có nhiều đỉnh không có cạnh.

[Princeton — HopcroftKarp](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/HopcroftKarp.html) nêu cận tổng quát theo E+V và bộ nhớ phụ tuyến tính ngoài dữ liệu đồ thị.

Nếu cả hai phía rỗng, mã chỉ đọc header rồi in 0. Không cần áp một biểu thức sqrt(0) để suy rằng mọi công việc nhập/xuất bằng 0.

### 11.4. Tài nguyên thực tế

Danh sách kề dùng O(a+E) bộ nhớ; các mảng mate, dist, con trỏ và cờ dùng O(V). Hai dãy đường dùng tối đa O(min(a,b)+1), nằm trong O(V).

Không có ma trận a*b. Với a=b=200000, một ma trận boolean dày cũng không phù hợp trong giới hạn thông thường.

Thuật toán nhanh trên đồ thị thưa không làm mất chi phí đọc và lưu hàng tỷ cạnh nếu đề mô tả một đồ thị dày. Nếu cạnh được cho ngầm bằng công thức, cần xem có khai thác cấu trúc để tránh sinh toàn bộ cạnh hay không.

Mã không đệ quy tránh phụ thuộc độ sâu stack của DFS. Đổi sang một mẫu đệ quy không làm sai thuật toán, nhưng cần kiểm tra độ sâu tối đa trong môi trường đích.

## 12. Dựng chứng nhận tối ưu bằng phủ đỉnh

Một **phủ đỉnh** là tập đỉnh chạm ít nhất một đầu của mọi cạnh. Đừng nhầm với phủ cạnh: phủ đỉnh chọn đỉnh để phủ cạnh, còn phủ cạnh chọn cạnh để phủ đỉnh.

Nếu M là một matching và C là một phủ đỉnh bất kỳ thì:

~~~text
|M| <= |C|
~~~

Mỗi cạnh của M cần một đầu mút thuộc C. Hai cạnh trong M không có chung đầu mút, nên một đỉnh của C không thể đại diện cho hai cạnh của M. Vì vậy, tìm được matching và phủ đỉnh có cùng kích thước sẽ chứng nhận rằng cả hai đều tối ưu. Đây cũng là nội dung đẳng thức của định lý König đối với đồ thị hai phía. [Ghi chú Princeton về matching và phủ đỉnh](https://www.princeton.edu/~aaa/Public/Teaching/ORF523/S17/ORF523_S17_Lec6_gh.pdf).

### 12.1. Duyệt đường xen kẽ sau khi thuật toán kết thúc

Giữ nguyên matching lớn nhất vừa tìm được, rồi thực hiện một lượt duyệt mới:

1. Đưa **tất cả đỉnh trái chưa ghép** vào hàng đợi.
2. Từ trái sang phải, chỉ đi qua cạnh không thuộc matching.
3. Khi tới một đỉnh phải đã ghép, đi ngược cạnh matching tới bạn ghép bên trái.
4. Đánh dấu mọi đỉnh đã tới.

Gọi ZL và ZR lần lượt là tập đỉnh trái và phải được đánh dấu. Không dùng lại các giá trị dist còn sót từ pha Hopcroft–Karp; đây là một bài toán reachability độc lập trên matching cuối cùng.

Lấy:

~~~text
C = (L \ ZL) ∪ ZR
~~~

Nghĩa là chọn những đỉnh trái **không tới được**, cùng những đỉnh phải **tới được**.

Vì sao C phủ mọi cạnh? Xét cạnh u–v:

- Nếu u không thuộc ZL, u đã được chọn vào C.
- Nếu u thuộc ZL và u–v không phải cạnh matching, lượt duyệt đi tới v.
- Nếu u thuộc ZL và u–v là cạnh matching, u không phải nguồn tự do; v chính là đỉnh phải đã đưa lượt duyệt tới u.

Trong hai trường hợp cuối, v thuộc ZR và được chọn vào C.

Vì matching đã lớn nhất, ZR không chứa đỉnh phải tự do; nếu có, đường đi từ một nguồn trái tự do đến đó sẽ là đường tăng. Với mỗi cạnh matching u–v, u thuộc ZL khi và chỉ khi v thuộc ZR. Do đó C chọn đúng một đầu của mỗi cạnh matching và không chọn đỉnh tự do. Suy ra |C| = |M|. Cách dựng này liên hệ trực tiếp với tập tới được trong mạng dư của mô hình luồng. [Bài giảng MIT về luồng và ghép cặp](https://ocw.mit.edu/courses/18-200-principles-of-discrete-applied-mathematics-spring-2024/mit18_200_s24_lec11-12.pdf).

### 12.2. Hàm dựng tập tới được và phủ đỉnh

Hàm dưới đây dùng cùng quy ước chỉ số 1 và giá trị 0 cho đỉnh chưa ghép. Các tham số adj, mateL, mateR phải mô tả **cùng một đồ thị và cùng matching lớn nhất**.

~~~cpp
#include <queue>
#include <vector>
using namespace std;

struct MatchingCertificate {
    vector<char> reachedLeft;
    vector<char> reachedRight;
    vector<int> coverLeft;
    vector<int> coverRight;
};

MatchingCertificate buildCertificate(
    int a,
    int b,
    const vector<vector<int>>& adj,
    const vector<int>& mateL,
    const vector<int>& mateR
) {
    MatchingCertificate result;
    result.reachedLeft.assign(a + 1, false);
    result.reachedRight.assign(b + 1, false);

    queue<int> q;
    for (int u = 1; u <= a; ++u) {
        if (mateL[u] == 0) {
            result.reachedLeft[u] = true;
            q.push(u);
        }
    }

    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int v : adj[u]) {
            if (mateL[u] == v) {
                continue;  // Khong di L -> R qua canh matching.
            }
            if (result.reachedRight[v]) {
                continue;
            }

            result.reachedRight[v] = true;
            int nextLeft = mateR[v];

            if (nextLeft != 0 &&
                !result.reachedLeft[nextLeft]) {
                result.reachedLeft[nextLeft] = true;
                q.push(nextLeft);
            }
        }
    }

    for (int u = 1; u <= a; ++u) {
        if (!result.reachedLeft[u]) {
            result.coverLeft.push_back(u);
        }
    }
    for (int v = 1; v <= b; ++v) {
        if (result.reachedRight[v]) {
            result.coverRight.push_back(v);
        }
    }

    return result;
}
~~~

Hàm nhận danh sách kề từ bên ngoài; nó không truy cập trực tiếp trường adj riêng của lớp HopcroftKarp ở phần cài đặt. Nếu cần chức năng này trong chương trình, có thể giữ danh sách kề gốc ở nơi đọc input hoặc thêm một phương thức thành viên phù hợp.

Độ phức tạp của lượt dựng chứng nhận là O(V + E). Cạnh trùng không làm thay đổi các tập thu được.

Chứng nhận cần được kiểm tra bằng ba điều kiện độc lập:

- Các cặp được xuất là matching hợp lệ trong input.
- Mỗi cạnh input có ít nhất một đầu trong coverLeft hoặc coverRight.
- Số đỉnh phủ bằng số cặp.

Ba điều kiện này đủ chứng minh tối ưu, kể cả khi không biết thuật toán đã sinh kết quả bằng cách nào. Nếu matching chưa lớn nhất, hàm vẫn duyệt được nhưng không được mặc nhiên gọi kết quả là chứng nhận tối ưu: một đỉnh phải tự do có thể đã được tới và đẳng thức kích thước có thể thất bại.

Nếu tất cả đỉnh trái đều đã ghép, không có nguồn duyệt: ZL và ZR đều rỗng, C = L. Đây là một phủ đỉnh nhỏ nhất vì matching đã có |L| cạnh.

## 13. Khi không ghép hết phía trái: tìm nút thắt Hall

Việc |L| <= |R| mới chỉ là điều kiện đếm tổng thể. Một nhóm đỉnh trái có thể cùng bị giới hạn vào quá ít đỉnh phải.

Ví dụ:

~~~text
L1: R1
L2: R1
L3: R2, R3
~~~

Dù hai phía đều có ba đỉnh, L1 và L2 cùng chỉ có một lựa chọn. Matching lớn nhất có kích thước 2; thêm lựa chọn cho riêng L3 không giải quyết được xung đột giữa L1 và L2.

Với A là một tập con của L, ký hiệu N(A) là tập tất cả láng giềng bên phải của các đỉnh trong A. Định lý Hall phát biểu rằng có matching ghép hết L khi và chỉ khi:

~~~text
Với mọi A ⊆ L: |N(A)| >= |A|
~~~

Không cần liệt kê mọi tập A để áp dụng trong chương trình. Chạy matching lớn nhất; nếu chưa ghép hết L, lượt duyệt xen kẽ ở phần trước cho một chứng cứ thất bại:

~~~text
A = ZL
N(A) = ZR
|N(A)| < |A|
~~~

Mọi đỉnh trong ZR đều đã ghép và có bạn ghép thuộc ZL. Ngược lại, mọi đỉnh đã ghép trong ZL được tới qua bạn ghép ở ZR. Ngoài những cặp tương ứng đó, ZL còn chứa các nguồn trái tự do, nên phía ZL đông hơn. Tập ZR đúng bằng N(ZL) vì mọi cạnh đi ra từ ZL đều có đầu phải được tới theo lập luận ở phần phủ đỉnh. Đây là cách biến kết quả “không thể ghép hết” thành một nhóm đối tượng thiếu lựa chọn cụ thể. [Bài giảng IIT Bombay về Hall và đường xen kẽ](https://www.cse.iitb.ac.in/~akshayss/courses/cs105-2025/cs105-l22.pdf).

Với ví dụ trên, một matching lớn nhất là L1–R1 và L3–R2. Nguồn tự do L2 đi tới R1 rồi L1. Ta được:

~~~text
ZL = {L1, L2}
ZR = {R1}
~~~

Hai đỉnh trái cùng cần một đỉnh phải, nên thiếu ít nhất một chỗ. Phủ đỉnh tương ứng là {L3, R1}, cũng có kích thước 2.

Khi mô hình là giao việc, hãy đọc chứng cứ theo đúng nghĩa của cạnh: nhóm công việc này chỉ có thể giao cho quá ít người. Nếu cạnh bị dựng thiếu do lọc dữ liệu sai, chứng cứ phản ánh đồ thị đã dựng; nó không tự xác nhận rằng dữ liệu đầu vào đúng ý bài toán.

## 14. Nhận diện bài toán và chọn đúng biến thể

### 14.1. Kiểm tra hai phía trước khi chạy

Khi đề đã cho hai loại đối tượng khác nhau, việc phân chia thường rõ ràng: người–việc, học sinh–câu lạc bộ, hàng–cột. Mỗi cạnh phải nối một phần tử thuộc mỗi loại.

Nếu input là một đồ thị vô hướng chung, cần tô hai màu bằng BFS hoặc DFS trên **mọi thành phần liên thông**. Khi một cạnh nối hai đỉnh cùng màu, đồ thị không hai phía; không thể khắc phục bằng cách tùy ý chuyển một vài đỉnh sau khi đã dựng adj. Một khuyên cũng làm điều kiện hai phía thất bại.

Sau khi tô màu thành công, ánh xạ hai màu sang hai miền chỉ số riêng. Đỉnh mang số 7 ở phía trái và đỉnh mang số 7 ở phía phải là hai đối tượng khác nhau; không hợp nhất chúng chỉ vì nhãn bằng nhau.

Với lưới ô vuông, tô theo (row + column) mod 2 phù hợp khi các cặp cho phép luôn nối hai màu khác nhau, chẳng hạn hai ô kề cạnh. Nếu đề cho phép ghép hai ô chéo nhau, hai ô đó có cùng màu theo cách tô này; phải kiểm tra lại mô hình thay vì dùng công thức màu một cách máy móc.

### 14.2. Liên hệ với luồng cực đại

Dựng mạng:

~~~text
s -> mỗi đỉnh L: dung lượng 1
L -> R nếu có cạnh hợp lệ: dung lượng 1
mỗi đỉnh R -> t: dung lượng 1
~~~

Mỗi đơn vị luồng nguyên đi theo s–u–v–t chọn một cặp u–v. Dung lượng cạnh ra từ s và vào t bảo đảm mỗi đối tượng chỉ xuất hiện trong một cặp. Theo chiều ngược lại, một matching k cạnh tạo ra luồng giá trị k.

Hopcroft–Karp khai thác trực tiếp cấu trúc này: đường xen kẽ đóng vai trò đường tăng trong mạng dư, còn một pha xử lý nhiều đường ngắn nhất. Không cần thêm s, t và toàn bộ cấu trúc cạnh dư trong bản cài đặt chuyên biệt cho matching hai phía. Mối liên hệ matching–luồng được trình bày trong [bài giảng MIT](https://ocw.mit.edu/courses/18-200-principles-of-discrete-applied-mathematics-spring-2024/mit18_200_s24_lec11-12.pdf).

Các thay đổi mục tiêu hoặc ràng buộc có thể cần mô hình khác:

| Yêu cầu | Hướng xử lý |
|---|---|
| Mỗi bên dùng tối đa một lần, tối đa số cặp | Matching hai phía; Hopcroft–Karp phù hợp |
| Một người nhận nhiều việc với hạn mức | Mô hình luồng có dung lượng tương ứng hoặc bài toán b-matching |
| Tối đa tổng trọng số của các cặp | Bài toán matching có trọng số; cân nhắc thuật toán gán hoặc luồng chi phí nhỏ nhất theo cấu trúc đề |
| Tối đa số cặp, rồi tối thiểu chi phí trong số các phương án đó | Phải thể hiện cả hai mục tiêu; chỉ chạy Hopcroft–Karp không chọn được chi phí tối ưu |
| Đồ thị không hai phía | Cần thuật toán matching cho đồ thị tổng quát |
| Đếm số matching hoặc liệt kê tất cả | Là bài toán khác với tìm một matching lớn nhất |

Một matching lớn nhất về số lượng có thể có tổng trọng số rất thấp. Việc sắp xếp cạnh theo trọng số trước khi chạy không biến Hopcroft–Karp thành thuật toán tối ưu trọng số.

### 14.3. Bài toán ngưỡng và tìm kiếm nhị phân

Giả sử mỗi cặp có thời gian xử lý w(u, v), và cần giao hết a công việc sao cho thời gian lớn nhất của một cặp được chọn nhỏ nhất.

Với ngưỡng T, chỉ giữ các cạnh có w(u, v) <= T, rồi kiểm tra:

~~~text
maximumMatching() == a
~~~

Nếu điều kiện đúng ở T, nó vẫn đúng với mọi ngưỡng lớn hơn vì các cạnh cũ vẫn tồn tại. Đây là tính đơn điệu cần cho tìm kiếm nhị phân.

Có thể sắp xếp các trọng số phân biệt rồi tìm trên danh sách đó. Trước khi tìm, kiểm tra khả thi khi cho phép tất cả cạnh; nếu vẫn không ghép hết a công việc thì không có đáp án. Trường hợp a = 0 phải được định nghĩa theo đề, vì không có cặp được chọn để lấy giá trị lớn nhất.

Mỗi lần kiểm tra phải dùng đúng tập cạnh của ngưỡng hiện tại. Bản cài đặt trong bài xóa matching khi gọi maximumMatching(), nên có thể dựng một đối tượng mới cho mỗi ngưỡng để cách quản lý dữ liệu rõ ràng. Chỉ giữ lại matching cũ trong một thuật toán tăng dần khi đã thiết kế và chứng minh riêng giao diện cập nhật đó.

### 14.4. Một số cặp bắt buộc

Nếu đề yêu cầu phải chọn trước một tập cặp, hãy kiểm tra:

- Mọi cặp bắt buộc đều là cạnh hợp lệ.
- Không có hai cặp bắt buộc dùng chung đỉnh trái hoặc đỉnh phải.

Nếu có xung đột, bài toán không khả thi. Nếu hợp lệ, giữ các cặp đó, loại các đầu mút đã dùng khỏi phần cần giải, rồi tìm matching lớn nhất trên phần còn lại. Kết quả cuối là hợp của hai tập. Mọi phương án thỏa yêu cầu đều đã dùng các đầu mút bắt buộc, nên phần còn lại đúng là một bài toán matching độc lập.

## 15. Thiết kế ca kiểm thử trước khi nộp

Các kết quả dưới đây là **kết quả kỳ vọng để người học tự kiểm thử**. Phần này không phải báo cáo đã chạy chương trình.

### 15.1. Bộ ca nhỏ có chủ đích

Trong bảng, mỗi cạnh được viết dưới dạng (u, v), với u thuộc L và v thuộc R.

| Ca | Hai phía và các cạnh | Kích thước kỳ vọng | Mục đích |
|---|---|---:|---|
| Không có đỉnh | a = 0, b = 0, E rỗng | 0 | Khởi tạo và vòng lặp rỗng |
| Chỉ một phía | a = 0, b = 3, E rỗng | 0 | Không truy cập đỉnh trái không tồn tại |
| Không có cạnh | a = 3, b = 4, E rỗng | 0 | Đỉnh cô lập và BFS không tìm được đích |
| Một cạnh | a = b = 1, E = {(1, 1)} | 1 | Hai miền chỉ số đều bắt đầu từ 1 |
| Bẫy tham lam | a = b = 2, E = {(1, 1), (1, 2), (2, 1)} | 2 | Cần thay cặp đã ghép |
| Cùng tranh một đỉnh | a = 3, b = 2, E = {(1, 1), (2, 1), (3, 1)} | 1 | Không dùng lặp đỉnh phải |
| Hai phía lệch | a = 2, b = 4, E = {(1, 3), (2, 4)} | 2 | Ghép hết trái không đồng nghĩa perfect |
| Hai thành phần | a = b = 4, E = {(1, 1), (2, 1), (3, 3), (3, 4), (4, 3)} | 3 | Tổng matching của các thành phần |
| Cạnh trùng | a = b = 2, input có (1, 1), (1, 1), (2, 2) | 2 | Không tăng đáp án do lặp dữ liệu |
| Nhiều nghiệm | K2,2, có đủ bốn cạnh | 2 | Không so nguyên văn một danh sách cặp cố định |

Với ca hai thành phần, một đáp án là {(1, 1), (3, 4), (4, 3)}. Việc chọn L1 hay L2 ghép với R1 đều hợp lệ.

Chỉ chấp nhận input có một phía bằng 0 nếu đặc tả của bài thi cho phép. Cài đặt mẫu hỗ trợ trường hợp đó; bộ đọc của một bài cụ thể vẫn phải tuân thủ ràng buộc đề.

### 15.2. Họ ca có đường tăng dài

Cho a = b = n, n >= 2, với thứ tự cạnh:

~~~text
L1: R1, R2
L2: R1
Li: R(i-1), Ri     với 3 <= i <= n
~~~

Duyệt trái theo thứ tự tăng và thử cạnh theo thứ tự trên, pha đầu có thể chọn:

~~~text
L1–R1, L3–R2, L4–R3, ..., Ln–R(n-1)
~~~

L2 và Rn còn tự do. Đường tăng tiếp theo là:

~~~text
L2–R1–L1–R2–L3–R3–...–Ln–Rn
~~~

Đáp án kỳ vọng là n. Với n = 2, đường này là L2–R1–L1–R2; với n = 4, đó chính là ví dụ xuyên suốt bài.

Họ ca này kiểm tra khả năng đi qua nhiều cặp đã ghép, lưu đúng đường bằng ngăn xếp và lật toàn bộ đường. Nếu đổi thứ tự cạnh, matching trung gian có thể khác nhưng đáp án vẫn phải là n. Không dùng số pha quan sát được trên một thứ tự input làm tiêu chuẩn duy nhất để kết luận chương trình đúng.

### 15.3. Kiểm tra quy mô và kết quả xuất

Với input lớn, cần cân nhắc riêng:

- Nhiều đỉnh cô lập nhưng ít cạnh: các mảng vẫn có kích thước O(a + b).
- Đồ thị thưa với đường xen kẽ dài: bản lặp tránh phụ thuộc độ sâu ngăn xếp lời gọi.
- Đồ thị dày: chính việc lưu và quét E cạnh có thể chiếm phần lớn thời gian, bộ nhớ.
- Rất nhiều cạnh trùng: không đổi đáp án nhưng vẫn tốn thời gian và bộ nhớ cho số cạnh thực tế đã đọc.
- Hai phía rất lệch: số cặp không vượt min(a, b).

Khi đề cho phép xuất một nghiệm bất kỳ, hãy kiểm tra tính hợp lệ và kích thước; đừng yêu cầu kết quả trùng thứ tự hay trùng từng cặp với một nghiệm mẫu.

Nếu hệ thống chấm báo sai, phân loại biểu hiện trước:

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Kích thước đúng nhưng bị Wrong Answer | Cặp xuất có tồn tại không, có dùng trùng đầu mút không, có đúng định dạng không |
| Kích thước nhỏ hơn đáp án ở ca bẫy tham lam | Có tìm và lật đường tăng qua các cặp cũ không |
| Chỉ sai sau nhiều pha | Có đặt lại khoảng cách, con trỏ cạnh và cờ dùng theo đúng pha không |
| Chạy chậm khi có nhiều đường ngắn | Có quét lại danh sách kề từ đầu cho từng lời gọi tìm đường không |
| Crash ở ca đường dài | Có đệ quy quá sâu hoặc dùng sai chỉ số ngăn xếp đường không |
| Báo ghép hết dù có đỉnh cô lập | Có bỏ quên đỉnh không xuất hiện trong danh sách cạnh khi đếm số đối tượng không |

## 16. Tự xây bộ đối chiếu cho đồ thị rất nhỏ

Với a và b nhỏ, có thể vét cạn để tạo đáp án độc lập. Xử lý lần lượt từng đỉnh trái:

~~~text
solve(u):
    nếu đã qua đỉnh trái cuối:
        trả về 0

    best = solve(u + 1)                  // bỏ qua u

    với mỗi láng giềng v của u:
        nếu v chưa được dùng:
            đánh dấu v đã dùng
            best = max(best, 1 + solve(u + 1))
            bỏ đánh dấu v

    trả về best
~~~

Nhánh bỏ qua là bắt buộc: matching lớn nhất không nhất thiết ghép mọi đỉnh trái. Cách này có thời gian tăng theo cấp số nhân, nên chỉ dùng với đồ thị rất nhỏ, chẳng hạn bắt đầu từ a, b <= 7. Không thay Hopcroft–Karp bằng vét cạn cho giới hạn lớn.

Khi tự sinh đồ thị nhỏ, đối chiếu theo trình tự:

1. Tính đáp án vét cạn.
2. Chạy Hopcroft–Karp và so kích thước.
3. Với mỗi cặp u–v, kiểm tra cạnh có trong input.
4. Kiểm tra mỗi đỉnh xuất hiện tối đa một lần và mateL, mateR đối xứng.
5. Đếm số mateL khác 0, so với giá trị trả về.
6. Dựng phủ đỉnh, kiểm tra mọi cạnh được phủ và kích thước phủ bằng kích thước matching.

Đối chiếu kích thước phát hiện việc tìm thiếu cặp; kiểm tra đầu mút phát hiện một cấu trúc không phải matching nhưng đếm được số lượng trông hợp lý. Hai việc này bổ sung cho nhau.

Có thể thêm các phép biến đổi để tạo kiểm tra quan hệ:

- Hoán vị nhãn bên trái, bên phải hoặc thứ tự cạnh không làm đổi kích thước tối ưu.
- Thêm bản sao một cạnh không làm đổi kích thước tối ưu.
- Thêm cạnh không thể làm giảm kích thước tối ưu.
- Xóa cạnh không thể làm tăng kích thước tối ưu.
- Hợp rời hai đồ thị có kích thước matching bằng tổng hai đáp án.
- Đổi vai trò hai phía không làm đổi kích thước matching lớn nhất.

Những quan hệ này không thay thế chứng minh thuật toán. Chúng giúp phát hiện lỗi cài đặt, đặc biệt lỗi phụ thuộc thứ tự duyệt hoặc nhãn đỉnh. Nếu lưu một ca thất bại, nên giữ cả input nhỏ và hai kết quả để có thể tái hiện.

## 17. Các lỗi tư duy thường gặp

| Sai lầm | Vì sao gây sai | Cách sửa |
|---|---|---|
| Hễ không thể thêm trực tiếp một cạnh thì đã tối ưu | Matching chỉ mới cực đại theo bao hàm | Tìm đường tăng có thể thay các cặp cũ |
| Duyệt xen kẽ theo mọi chiều của cạnh | Có thể tạo một đường không lật được thành matching | L→R qua cạnh không ghép, R→L qua cạnh đã ghép |
| BFS từ một đỉnh trái tự do duy nhất trong mỗi pha | Bỏ mất các nguồn cùng tạo nhiều đường ngắn nhất | Khởi tạo đồng thời mọi đỉnh trái tự do |
| Chấp nhận bất kỳ đỉnh phải tự do nào trong pha | Có thể trộn các đường dài khác nhau | Chỉ nhận đích ở đúng shortest của pha |
| Giữ cờ usedRight giữa các pha | Cấm dùng lại các đỉnh phải hợp lệ ở lớp BFS mới | Đặt lại cờ theo pha |
| Cập nhật một nửa mateL, mateR | Làm mất đối xứng và phá đường xen kẽ | Cam kết toàn bộ đường tìm được, cập nhật cả hai mảng |
| Dùng chung một miền chỉ số cho L và R | Nhầm hai đối tượng khác loại nhưng cùng nhãn | Ánh xạ riêng từng phía |
| a = b nên chắc có perfect matching | Thiếu cạnh hoặc nhóm đỉnh tranh quá ít láng giềng | Chạy matching; dùng Hall để hiểu nút thắt |
| Sắp cạnh theo lợi ích rồi mong tối ưu tổng lợi ích | Hopcroft–Karp chỉ tối ưu số cạnh | Chọn mô hình có trọng số phù hợp |
| Đồ thị nào cũng chia tùy ý thành hai phía được | Một cạnh cùng phía làm mô hình sai | Xác nhận hai loại đối tượng hoặc tô hai màu |

Trong cài đặt mẫu, việc đặt dist[u] = INF ở một nhánh thất bại chỉ có hiệu lực trong **pha hiện tại**. BFS pha sau phải khởi tạo lại khoảng cách. Tương tự, nextEdge là vị trí quét cạnh trong pha, không phải thông tin vĩnh viễn về cạnh không thể thuộc lời giải.

Không được suy rằng một cạnh từng thất bại sẽ thất bại mãi mãi: matching có thể đổi qua một đường tăng khác, làm xuất hiện một đường tăng mới trong pha sau.

## 18. Bài tập thực hành và tự đối chiếu

### 18.1. Đề bài

**Bài 1 — Tìm cặp và chứng nhận.** Cho:

~~~text
L1: R1, R2
L2: R1
L3: R2
L4: R3
~~~

Hai phía có a = 4, b = 4; R4 là đỉnh cô lập. Hãy tìm một matching lớn nhất, dựng một phủ đỉnh cùng kích thước và chỉ ra một tập trái vi phạm điều kiện Hall.

**Bài 2 — Theo dõi hai pha.** Dùng đồ thị bốn đỉnh mỗi phía ở ví dụ xuyên suốt. Duyệt trái và cạnh theo thứ tự đã nêu. Ghi mateL sau pha đầu, các dist hữu hạn ở BFS tiếp theo, shortest và đường tăng được chọn.

**Bài 3 — Ghép hết và perfect.** Có ba công việc, năm người; các cạnh là:

~~~text
L1: R1, R2
L2: R2, R3
L3: R3, R4
~~~

Có thể giao hết công việc không? Matching đó có phải perfect matching trên toàn bộ đồ thị không? Nếu R5 không xuất hiện trong cạnh nào, có được bỏ quên R5 khi kết luận về perfect matching không?

**Bài 4 — Ngưỡng nhỏ nhất.** Cần ghép hết L1, L2, L3. Các cạnh có trọng số:

~~~text
L1–R1: 2
L1–R2: 7
L2–R1: 3
L2–R3: 8
L3–R2: 4
L3–R3: 6
~~~

Một cạnh được phép dùng khi trọng số không vượt T. Tìm ngưỡng khả thi nhỏ nhất, kèm matching và lý do mọi ngưỡng nhỏ hơn không đủ.

**Bài 5 — Cài đặt cho đề chấm tự động.** Giải [CSES — School Dance](https://cses.fi/problemset/task/1696). Đề yêu cầu tối đa hóa số cặp hợp lệ và xuất một cách ghép đạt số đó. Giữ đúng định dạng input/output của đề, kiểm tra các cặp xuất và không phụ thuộc vào việc trùng nghiệm mẫu.

### 18.2. Gợi ý tự đối chiếu

**Bài 1.** Một matching là {(1, 2), (2, 1), (4, 3)}, có kích thước 3. Phủ đỉnh {R1, R2, R3} có ba đỉnh và phủ mọi cạnh, nên matching đã tối ưu. Nhóm A = {L1, L2, L3} có N(A) = {R1, R2}, vi phạm Hall. R4 cô lập không giúp được nhóm này.

**Bài 2.** Sau pha đầu:

~~~text
mateL[1] = 1
mateL[2] = 0
mateL[3] = 2
mateL[4] = 3
~~~

BFS tiếp theo có dist[L2] = 0, dist[L1] = 1, dist[L3] = 2, dist[L4] = 3 và shortest = 4. Đường tăng có 2 × 4 − 1 = 7 cạnh. Sau khi lật, mateL lần lượt là 2, 1, 3, 4.

**Bài 3.** Có thể chọn L1–R1, L2–R2, L3–R3. Matching ghép hết phía trái nhưng không phủ hết năm đỉnh phải, nên không perfect. Đỉnh không có cạnh vẫn thuộc tập đỉnh của input và vẫn phải được tính trong yêu cầu phủ hết đỉnh.

**Bài 4.** Ngưỡng nhỏ nhất là 7. Ở T = 7, chọn L1–R2, L2–R1, L3–R3. Với mọi T < 7, L1 và L2 chỉ có thể dùng chung R1 hoặc có ít lựa chọn hơn; vì vậy không thể ghép hết ba đỉnh trái. Giá trị 6 của cạnh L3–R3 không giải quyết được xung đột giữa L1 và L2.

**Bài 5.** Tự kiểm tra kích thước tối ưu và tính hợp lệ của các cặp. Một danh sách cặp khác ví dụ đề vẫn có thể được chấp nhận. Khi chuyển cài đặt mẫu sang đề, đổi tên biến theo input của đề nếu cần nhưng giữ hai miền chỉ số tách biệt.

## 19. Tài liệu đọc thêm

- [CP-Algorithms — Kuhn's algorithm](https://cp-algorithms.com/graph/kuhn_maximum_bipartite_matching.html): củng cố đường tăng và cách tìm từng đường để so với cơ chế theo pha.
- [TUM — Hopcroft–Karp](https://algorithms.discrete.ma.tum.de/matching/hopcroft-karp/): theo dõi quá trình tạo lớp và tăng matching qua nhiều pha.
- [Princeton — HopcroftKarp](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/HopcroftKarp.html): giao diện tìm matching lớn nhất, phủ đỉnh nhỏ nhất và giới hạn độ phức tạp.
- [MIT — Network Flows and Matching](https://ocw.mit.edu/courses/18-200-principles-of-discrete-applied-mathematics-spring-2024/mit18_200_s24_lec11-12.pdf): liên hệ matching, luồng, phủ đỉnh và điều kiện Hall.

Khi áp dụng vào một bài thi, bắt đầu từ ý nghĩa hai phía và điều kiện tạo cạnh; sau đó dùng đường tăng để hiểu phép thay cặp, BFS để cố định độ dài ngắn nhất của pha và DFS để tìm nhiều đường phù hợp. Kết quả cuối cần bao gồm đúng số cặp mà chương trình báo và các cặp hợp lệ; một phủ đỉnh cùng kích thước cung cấp thêm chứng nhận tối ưu có thể kiểm tra độc lập.
