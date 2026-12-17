# Sắp xếp topo và phát hiện điều kiện không có thứ tự hợp lệ

Một bài có các ràng buộc “làm A trước B” cần một thứ tự thỏa đồng thời mọi quan hệ, chứ không chỉ một cách duyệt qua các đối tượng. Sắp xếp topo biểu diễn yêu cầu ấy trên đồ thị có hướng: với mỗi cạnh u→v, u phải đứng trước v.

Không phải tập ràng buộc nào cũng có nghiệm. Nếu A phải trước B, B phải trước C và C phải trước A, không có hoán vị nào thỏa cả ba. Phát hiện mâu thuẫn là một phần của lời giải, không phải trường hợp có thể bỏ qua sau khi đã xuất được vài đỉnh.

Bài học xây thuật toán Kahn dựa trên bậc vào còn lại, chứng minh điều kiện tồn tại thứ tự, rồi mở rộng để chọn thứ tự nhỏ nhất theo từ điển và kiểm tra tính duy nhất. Chương trình C++17 xuất một thứ tự hợp lệ khi có thể; nếu không, nó khôi phục một chu trình có hướng làm chứng cứ. Các lựa chọn được gắn với giới hạn thời gian, bộ nhớ và cách tự tạo ca kiểm thử trong lập trình thi đấu.

## 1. Chuyển ràng buộc thành cạnh đúng hướng

Cho n đối tượng, đánh số nội bộ từ 0 đến n−1. Mỗi ràng buộc:

~~~text
u phải xuất hiện trước v
~~~

được lưu thành cạnh:

~~~text
u -> v
~~~

Ví dụ công việc B chỉ bắt đầu sau khi A hoàn tất được biểu diễn A→B.

Các đỉnh có thể là môn học, công việc, gói phần mềm, bước biên dịch, ký tự trong bảng chữ cái chưa biết thứ tự hoặc trạng thái của một bài lập trình động.

Cần đọc đúng động từ của đề. “u phụ thuộc v” thường có nghĩa phải làm v trước u, nên cạnh là v→u. Hai câu “u trước v” và “u cần v” không cùng một quy tắc chép thứ tự chữ vào cạnh.

### 1.1. Chỉ biểu diễn những quan hệ thật sự có

Nếu đề cho A trước C và B trước C, có hai cạnh A→C và B→C. Chưa có điều kiện A trước B hoặc B trước A.

Một topo phải chọn một vị trí cho A và B, nhưng lựa chọn ấy không tạo thêm ràng buộc vào bài gốc. Nó chỉ hoàn thiện quan hệ bộ phận thành một dãy đầy đủ.

Nếu yêu cầu là “làm B hoặc C trước A”, thêm cả B→A và C→A sẽ đổi “hoặc” thành “và”. Đồ thị phụ thuộc trong bài này mô tả mọi cạnh đều phải được thỏa, không tự giải các điều kiện lựa chọn.

### 1.2. Đỉnh cô lập vẫn cần xuất hiện

Một đối tượng không có ràng buộc vẫn là một đỉnh. Nó có thể đặt ở nhiều vị trí, miễn mỗi đối tượng xuất hiện đúng một lần.

Nếu n=5 và m=0, có nhiều thứ tự hợp lệ. Không trả dãy rỗng chỉ vì danh sách cạnh rỗng. Đừng suy tập đỉnh chỉ từ các nhãn xuất hiện trên cạnh khi đề đã cho toàn bộ n đối tượng.

### 1.3. Cạnh lặp và khuyên

Hai bản ghi giống nhau u→v không làm tập topo thay đổi. Nếu giữ cả hai trong danh sách kề, phải đếm và loại cả hai nhất quán trong bậc vào.

Khuyên u→u yêu cầu u đứng trước chính u, nên mâu thuẫn ngay cả khi chỉ có một đỉnh. Hai cạnh u→v và v→u tạo chu trình độ dài 2.

Trọng số không liên quan tới điều kiện tồn tại topo. Một chu trình tổng dương vẫn không thể xếp thứ tự.

## 2. Định nghĩa một thứ tự topo hợp lệ

Một topo là hoán vị order của toàn bộ n đỉnh sao cho:

~~~text
position[u] < position[v]
~~~

với mọi cạnh u→v. position[u] là vị trí của u trong order.

Hai điều kiện cùng bắt buộc:

1. Mỗi đỉnh xuất hiện đúng một lần.
2. Mọi cạnh hướng từ vị trí sớm sang vị trí muộn.

Một dãy không vi phạm cạnh giữa những đỉnh đã in nhưng thiếu đỉnh khác chưa phải lời giải.

### 2.1. Không sắp theo nhãn đỉnh

Đồ thị:

~~~text
4 -> 1
4 -> 2
1 -> 3
2 -> 3
~~~

có hai topo:

~~~text
4, 1, 2, 3
4, 2, 1, 3
~~~

Dãy nhãn tăng 1,2,3,4 không hợp lệ. Nhãn chỉ là tên, trừ khi đề bảo đảm mọi cạnh đi từ nhãn nhỏ sang nhãn lớn.

### 2.2. Không cần cạnh giữa hai đỉnh liên tiếp

Một topo không phải một đường đi qua các đỉnh. Trong dãy 4,1,2,3, có thể không có cạnh 1→2.

Điều kiện chỉ yêu cầu mỗi cạnh đã có được tôn trọng. Không yêu cầu tạo một đường Hamilton hoặc di chuyển liên tục qua các cạnh từ đầu dãy tới cuối dãy.

### 2.3. Topo không phải BFS theo khoảng cách

Kahn cũng dùng hàng đợi, nhưng đỉnh sẵn sàng được quyết định bởi bậc vào, không phải số cạnh từ một nguồn.

Một đỉnh gần gốc theo số bước vẫn có thể phải chờ một nhánh phụ thuộc dài hơn. Mọi tiền nhiệm phải được loại trước khi nó sẵn sàng.

Không lấy thứ tự phát hiện BFS hoặc DFS làm topo chỉ vì đã thăm đủ đỉnh.

Định nghĩa topo và mối liên hệ với đồ thị có hướng không chu trình được trình bày trong [cp-algorithms: Topological Sorting](https://cp-algorithms.com/graph/topological-sort.html). Điều cần so là các vị trí trong hoán vị, không phải mã đỉnh.

## 3. Tồn tại topo khi và chỉ khi đồ thị là DAG

DAG là đồ thị có hướng không có chu trình có hướng.

### 3.1. Có chu trình thì không có thứ tự

Giả sử có chu trình:

~~~text
v0 -> v1 -> ... -> vk -> v0
~~~

Một topo sẽ phải thỏa:

~~~text
position[v0] < position[v1] < ... < position[vk] < position[v0]
~~~

Không có số nguyên nào nhỏ hơn chính nó qua một chuỗi tăng nghiêm ngặt. Vì vậy, chỉ một chu trình ở bất kỳ phần nào đã làm topo cho toàn bộ n đỉnh không tồn tại.

Đồ thị không cần liên thông. Một vùng độc lập có chu trình vẫn làm toàn bài không có nghiệm, dù các vùng khác xếp được.

### 3.2. DAG không rỗng luôn có đỉnh bậc vào 0

Giả sử mọi đỉnh của một đồ thị hữu hạn không rỗng đều có ít nhất một cạnh đi vào.

Từ một đỉnh bất kỳ, chọn một tiền nhiệm, rồi tiền nhiệm của tiền nhiệm ấy và tiếp tục. Vì hữu hạn đỉnh, phải gặp lại một đỉnh. Các cạnh đã lần ngược tạo chu trình có hướng.

Do đó, nếu không có chu trình, ít nhất một đỉnh không có cạnh đi vào từ các đỉnh còn lại.

### 3.3. Loại dần đỉnh sẵn sàng xây được topo

Chọn một đỉnh bậc vào 0 làm phần tử tiếp theo, rồi loại nó và các cạnh đi ra khỏi phần còn lại.

Đồ thị còn lại vẫn là DAG vì xóa đỉnh không tạo chu trình. Nếu chưa rỗng, lại có đỉnh bậc vào 0.

Lặp cho tới hết đỉnh. Mỗi đỉnh được đặt sau mọi tiền nhiệm có cạnh vào nó, nên dãy thu được là topo.

Hai chiều cho tiêu chuẩn:

~~~text
có topo toàn đồ thị
<=> đồ thị có hướng không chu trình
~~~

Đây là nền tảng của Kahn. Không cần trọng số hoặc khoảng cách để kiểm tra tiêu chuẩn ấy.

## 4. Thuật toán Kahn và bậc vào còn lại

### 4.1. Dữ liệu duy trì

Dùng danh sách kề đi ra adj[u] và:

~~~text
remainingIn[v] = số cạnh đi vào v
                 có đầu xuất phát chưa bị loại
~~~

Ban đầu, remainingIn chính là bậc vào của đồ thị.

Tập ready chứa các đỉnh chưa xuất có remainingIn=0. Chúng có thể được đặt ngay mà không vi phạm ràng buộc từ các đỉnh còn lại.

### 4.2. Các bước

~~~text
đếm remainingIn từ mọi cạnh
đưa mọi đỉnh remainingIn=0 vào ready

order = []

trong khi ready không rỗng:
    lấy u ra
    thêm u vào order

    với mỗi cạnh u -> v:
        remainingIn[v] -= 1
        nếu remainingIn[v] == 0:
            đưa v vào ready
~~~

Không xóa thật các cạnh khỏi vector. Giảm bậc vào mô phỏng việc loại cạnh, nên adjacency có thể giữ nguyên cho việc khác.

Chỉ thêm v khi bậc vào về đúng 0. Không dùng điều kiện ≤0: một lỗi giảm lặp có thể làm cùng đỉnh được thêm nhiều lần.

### 4.3. Bất biến

Sau khi tạo một tiền tố order:

1. order chứa mỗi đỉnh đã loại đúng một lần.
2. Với đỉnh chưa loại v, remainingIn[v] đếm đúng các cạnh từ phần chưa loại tới v.
3. ready chứa các đỉnh chưa loại không còn tiền nhiệm trong phần còn lại.
4. Mỗi đỉnh được chọn chỉ sau các tiền nhiệm của nó.
5. Mọi ràng buộc giữa các đỉnh trong tiền tố đã được tôn trọng.

Khi chọn u có bậc vào 0, không còn tiền nhiệm chưa xử lý của u. Đặt nó sau tiền tố là hợp lệ. Giảm qua các cạnh ra duy trì cách đếm cho lượt sau.

### 4.4. Không chỉ bắt đầu từ một nguồn

Đồ thị:

~~~text
1 -> 2
3 -> 4
5 cô lập
~~~

có ready ban đầu {1,3,5}. Nếu chỉ đưa đỉnh 1 vào, code bỏ các vùng khác và có thể báo chu trình sai.

Nếu đề chỉ hỏi một tập đối tượng con, phải xác định đồ thị con và tính lại bậc vào trong chính đồ thị ấy. Không dùng bậc vào toàn đồ thị rồi tùy ý bỏ một phần gốc.

### 4.5. Cạnh song song phải nhất quán

Với hai bản ghi u→v:

~~~text
remainingIn[v] ban đầu tăng 2
khi xử lý u, giảm 2
~~~

Nếu dùng set để bỏ cạnh trùng, đếm bậc vào từ chính các cạnh còn giữ hoặc chỉ tăng khi thêm mới thành công. Đếm từ dữ liệu thô rồi giảm từ set là hai mô hình không khớp nhau.

Giữ edgeId cho từng bản ghi còn giúp chỉ đúng ràng buộc trong một chứng cứ chu trình.

## 5. Theo dõi một lượt Kahn

Dùng nhãn 1..6 với các cạnh:

~~~text
1 -> 3
2 -> 3
2 -> 4
3 -> 5
4 -> 5
~~~

Đỉnh 6 cô lập. Bậc vào:

~~~text
đỉnh:        1 2 3 4 5 6
remainingIn: 0 0 2 1 2 0
~~~

Nếu luôn lấy đỉnh nhỏ nhất:

| Bước | ready trước chọn | Chọn | Ảnh hưởng chính |
|---:|---|---:|---|
| 1 | {1,2,6} | 1 | Bậc vào 3 từ 2 xuống 1 |
| 2 | {2,6} | 2 | 3 và 4 về 0 |
| 3 | {3,4,6} | 3 | Bậc vào 5 từ 2 xuống 1 |
| 4 | {4,6} | 4 | 5 về 0 |
| 5 | {5,6} | 5 | Không có cạnh ra |
| 6 | {6} | 6 | Không có cạnh ra |

Kết quả:

~~~text
[1,2,3,4,5,6]
~~~

Queue FIFO khởi tạo 1,2,6 có thể trả:

~~~text
[1,2,6,3,4,5]
~~~

Cả hai đúng. Cấu trúc ready quyết định cách phá hòa, không đổi nguyên lý.

Bậc vào 3 chỉ về 0 sau khi cả 1 và 2 được loại. Có một tiền nhiệm đã xử lý chưa đủ để nó sẵn sàng.

## 6. Khi nào kết luận không có thứ tự hợp lệ?

Sau vòng lặp:

~~~text
order.size() == n: có topo đầy đủ
order.size() < n: không có topo đầy đủ
~~~

Nếu ready rỗng nhưng còn đỉnh, mọi đỉnh còn lại có cạnh đi vào từ phần còn lại. Theo lập luận lần ngược tiền nhiệm, phần ấy chứa chu trình.

### 6.1. Tiền tố đúng chưa phải đáp án

~~~text
1 -> 2
2 -> 3
3 -> 2
3 -> 4
5 cô lập
~~~

Kahn có thể xuất 1,5 rồi dừng. Tiền tố không vi phạm cạnh giữa các đỉnh đã xuất, nhưng thiếu 2,3,4.

Không in tiền tố rồi báo thành công. Cũng không nối tùy ý đỉnh còn lại vào cuối: chu trình 2↔3 không được sửa bằng cách đổi thứ tự của chúng.

### 6.2. Đỉnh còn lại chưa chắc nằm trên chu trình

Trong ví dụ, 2,3 thuộc chu trình; 4 ở phía sau và bị chặn bởi 3.

Vì vậy, “chưa được Kahn loại” không đồng nghĩa “thuộc một chu trình”. Muốn xuất một chu trình, cần tìm thêm trong phần còn lại. Muốn xác định mọi đỉnh trên chu trình, có thể dùng phân tích thành phần liên thông mạnh.

Bậc vào ban đầu >0 cũng chưa chứng minh có chu trình. Trên một dây, hầu hết đỉnh có bậc vào 1 nhưng đều được loại sau tiền nhiệm.

### 6.3. ready nhỏ không phải thất bại

Dây 1→2→3→4 chỉ có một đỉnh sẵn sàng mỗi bước, nhưng vẫn có topo đầy đủ.

Dấu hiệu thất bại là ready rỗng trong khi còn đỉnh, không phải ready nhỏ hoặc nhiều đỉnh chưa thăm tại một thời điểm giữa.

Nếu ready rỗng vì một bộ lọc sai đã bỏ đỉnh bậc vào 0, kết luận chu trình không còn được chứng minh. Điều kiện ấy dựa trên việc tập sẵn sàng được duy trì đúng.

## 7. Chọn topo nhỏ nhất theo từ điển

Nếu cần dãy nhãn nhỏ nhất trong mọi topo, dùng min-heap:

~~~cpp
priority_queue<int, vector<int>, greater<int>> ready;
~~~

Mỗi bước lấy nhãn nhỏ nhất đang sẵn sàng. Cần include <queue>, <vector>, <functional>.

### 7.1. Chứng minh tham lam

Sau một tiền tố cố định, phần tử kế tiếp của bất kỳ topo hoàn tất nào phải có bậc vào 0 trong phần còn lại. Nếu không, một tiền nhiệm chưa đặt sẽ bị vi phạm.

Tham lam chọn nhãn nhỏ nhất trong đúng tập ứng viên. Ở vị trí khác nhau đầu tiên, không topo nào có thể chọn nhãn nhỏ hơn mà vẫn hợp lệ.

Loại một nguồn khỏi DAG vẫn để lại DAG có thể hoàn tất. Lựa chọn nhỏ nhất không làm mất lời giải về sau.

Suy ra dãy thu được nhỏ nhất theo từ điển.

### 7.2. Sắp nguồn ban đầu chưa đủ

Đồ thị:

~~~text
2 -> 1
3 cô lập
~~~

ready ban đầu là [2,3]. Chọn 2 xong, đỉnh 1 vừa sẵn sàng.

Topo nhỏ nhất là [2,1,3], nhưng queue FIFO có thể cho [2,3,1]. Phải chọn nhỏ nhất trong tập đang thay đổi mỗi bước.

Không sort toàn bộ order sau khi chạy: dãy [1,2,3] sẽ vi phạm 2→1.

### 7.3. Nhãn chuỗi và ưu tiên

Nếu đối tượng có tên chuỗi, id nén theo thứ tự đọc không tự giữ thứ tự từ điển. Có thể sắp tên để gán id theo thứ tự cần, hoặc heap giữ khóa so sánh phù hợp.

Nếu nhiều đối tượng cùng mức ưu tiên, thêm khóa phụ cố định để dãy xác định. Khóa ấy chọn một lời giải trong nhiều lời giải, không chứng minh quan hệ gốc chỉ có một topo.

Khái niệm dùng thứ tự từ điển để chọn một topo xác định cũng được mô tả trong [NetworkX: lexicographical_topological_sort](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.lexicographical_topological_sort.html). Chương trình bài này cài trực tiếp bằng C++17.

## 8. Kiểm tra tính duy nhất

Trên một DAG, theo dõi số đỉnh sẵn sàng trước mỗi lần chọn:

~~~text
có lúc ready.size() > 1:
    tồn tại nhiều topo

mọi bước chỉ có đúng một ứng viên:
    topo duy nhất
~~~

Chỉ kết luận UNIQUE hoặc MULTIPLE sau khi xác nhận xuất đủ n đỉnh. Một đồ thị có chu trình không có topo nào; nhiều lựa chọn trong tiền tố không biến nó thành bài nhiều nghiệm.

### 8.1. Vì sao nhiều ứng viên tạo hai lời giải?

Nếu a,b đều bậc vào 0 trong phần còn lại, có thể chọn a trước hoặc b trước. Không có đường phụ thuộc từ một đỉnh tới đỉnh kia trong phần ấy: một đường như vậy sẽ cung cấp ít nhất một cạnh vào đầu cuối, trái với bậc vào 0.

Cả hai lựa chọn đều loại một nguồn của DAG, nên đều có thể hoàn tất. Hai topo có cùng tiền tố trước đó nhưng phần tử kế tiếp khác nhau.

### 8.2. Vì sao một ứng viên là bắt buộc?

Phần tử kế tiếp của mọi topo phải bậc vào 0. Nếu chỉ có u, mọi lời giải đều phải chọn u.

Lặp lập luận cho từng bước, không vị trí nào có lựa chọn khác, nên topo duy nhất.

### 8.3. Các kiểm tra chưa đủ

Những khẳng định sau sai nói chung:

- Ban đầu chỉ một đỉnh bậc vào 0 thì topo duy nhất.
- Liên thông khi bỏ hướng thì topo duy nhất.
- Có n−1 cạnh thì topo duy nhất.
- Dùng min-heap in dãy cố định thì topo duy nhất.

Đồ thị 1→2, 1→3 có một nguồn và đồ thị vô hướng là cây, nhưng có [1,2,3] lẫn [1,3,2].

Min-heap cung cấp một quy tắc chọn ổn định; tính duy nhất vẫn là thuộc tính của tập ràng buộc.


## 9. Xuất một chu trình làm chứng cứ

Nếu Kahn không xuất đủ đỉnh, kết luận không có topo đã được chứng minh. Một số đề còn yêu cầu chỉ rõ một vòng phụ thuộc.

Có thể DFS trên phần chưa được loại bằng ba màu:

~~~text
0: chưa phát hiện
1: đã vào, đang nằm trên nhánh hoạt động
2: đã rời, hoàn tất
~~~

Khi xét cạnh u→v:

- v màu 0: gán cha rồi đi sâu vào v.
- v màu 1: v là tổ tiên đang hoạt động của u; có chu trình v→…→u→v.
- v màu 2: cạnh đi vào một nhánh đã hoàn tất; riêng nó không chứng minh chu trình.

Màu 1 khác boolean “đã thăm”. Cạnh tới đỉnh đã thăm có thể tới một nhánh xong từ lâu, không khép một vòng về tổ tiên.

Cách dùng ba màu và các cạnh cha để khôi phục chu trình có hướng được trình bày trong [cp-algorithms: Checking a graph for acyclicity and finding a cycle](https://cp-algorithms.com/graph/finding-cycle.html). Phần cài đặt của bài dùng khung ngăn xếp để không phụ thuộc độ sâu đệ quy.

### 9.1. Phần còn lại được nhận diện thế nào?

Sau khi Kahn kết thúc và ready rỗng:

~~~text
đỉnh chưa loại có remainingIn > 0
đỉnh đã loại có remainingIn = 0
~~~

Với đỉnh chưa loại, remainingIn đếm đúng các cạnh vào từ phần chưa loại. DFS chỉ đi qua các đỉnh này để tìm chứng cứ.

Không xuất toàn bộ tập còn lại như thể đó là một chu trình. Một chu trình phải là một dãy cạnh thật, liên tục đúng hướng và quay lại đỉnh đầu.

### 9.2. Khôi phục theo cạnh về đỉnh xám

Giả sử phát hiện u→v với v màu 1. Các parent trên ngăn xếp tạo đường:

~~~text
v -> x1 -> x2 -> ... -> u
~~~

Lần parent ngược từ u tới v, đảo đoạn ấy rồi thêm cạnh u→v để đóng vòng.

Lưu parentEdge của mỗi đỉnh con để biết mã của từng cạnh trên chuỗi cây. Cạnh cuối là mã cạnh vừa phát hiện.

Chu trình có k cạnh được biểu diễn bằng:

~~~text
k+1 đỉnh: v0, v1, ..., vk với vk=v0
k mã cạnh tương ứng
~~~

Khuyên được biểu diễn [u,u] với một mã cạnh, không phải dãy rỗng.

### 9.3. Đồ thị có hướng không bỏ cạnh về đỉnh cha

Nếu DFS đi u→v và có cạnh v→u, cạnh thứ hai tạo chu trình dài 2.

Không dùng quy tắc của đồ thị vô hướng “bỏ mọi cạnh về cha” cho đồ thị có hướng. Code chứng cứ sẽ xét màu của mọi đầu đến, không bỏ cạnh chỉ vì đầu đó là parent[u].

Hai cạnh song song cùng hướng u→v không tự tạo chu trình. Khi gặp cạnh thứ hai, v có thể đã hoàn tất; điều đó không phải cạnh về tổ tiên đang hoạt động.

## 10. Chương trình C++17 hoàn chỉnh

Chương trình đọc các ràng buộc có hướng u trước v.

Đầu vào:

~~~text
n m
m dòng u v
~~~

Giả thiết:

- 1 ≤ n ≤ 200 000.
- 0 ≤ m ≤ 400 000.
- Nhãn đỉnh từ 1 đến n.
- Mã cạnh là thứ tự nhập từ 1 đến m.
- Có thể có cạnh trùng và khuyên.
- Ràng buộc cố định sau khi đọc.

Nếu có topo, in:

~~~text
POSSIBLE
UNIQUE hoặc MULTIPLE
ORDER <dãy nhãn topo nhỏ nhất theo từ điển>
~~~

Nếu không có topo, in:

~~~text
IMPOSSIBLE
CYCLE_LENGTH <k>
CYCLE_VERTICES <k+1 nhãn, đầu trùng cuối>
CYCLE_EDGES <k mã cạnh>
~~~

Không yêu cầu chu trình ngắn nhất hoặc nhỏ nhất theo từ điển. Chỉ cần một chứng cứ đúng.

~~~cpp
#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <queue>
#include <string>
#include <vector>

using namespace std;

struct Edge {
    int from;
    int to;
};

struct Arc {
    int to;
    int edgeId;
};

struct KahnResult {
    vector<int> order;
    vector<int> remainingIn;
    bool unique = true;
};

KahnResult kahnWithSmallestFirst(
    const vector<vector<Arc>>& adjacency
) {
    int n = static_cast<int>(adjacency.size());

    KahnResult result;
    result.order.reserve(n);
    result.remainingIn.assign(n, 0);

    for (int u = 0; u < n; ++u) {
        for (const Arc& arc : adjacency[u]) {
            ++result.remainingIn[arc.to];
        }
    }

    priority_queue<int, vector<int>, greater<int>> ready;

    for (int u = 0; u < n; ++u) {
        if (result.remainingIn[u] == 0) {
            ready.push(u);
        }
    }

    while (!ready.empty()) {
        if (ready.size() > 1) {
            result.unique = false;
        }

        int u = ready.top();
        ready.pop();
        result.order.push_back(u);

        for (const Arc& arc : adjacency[u]) {
            int v = arc.to;
            --result.remainingIn[v];

            if (result.remainingIn[v] == 0) {
                ready.push(v);
            }
        }
    }

    return result;
}

struct Frame {
    int vertex;
    int nextIndex;
};

struct Cycle {
    vector<int> vertices;
    vector<int> edgeIds;
};

Cycle findCycleInRemaining(
    const vector<vector<Arc>>& adjacency,
    const vector<int>& remainingIn
) {
    int n = static_cast<int>(adjacency.size());

    vector<unsigned char> color(n, 0);
    vector<int> parent(n, -1);
    vector<int> parentEdge(n, -1);

    vector<Frame> frames;
    frames.reserve(n);

    for (int root = 0; root < n; ++root) {
        if (remainingIn[root] == 0 || color[root] != 0) {
            continue;
        }

        color[root] = 1;
        frames.push_back({root, 0});

        while (!frames.empty()) {
            Frame& frame = frames.back();
            int u = frame.vertex;

            if (frame.nextIndex
                == static_cast<int>(adjacency[u].size())) {
                color[u] = 2;
                frames.pop_back();
                continue;
            }

            Arc arc = adjacency[u][frame.nextIndex++];
            int v = arc.to;

            if (remainingIn[v] == 0) {
                continue;
            }

            if (color[v] == 0) {
                parent[v] = u;
                parentEdge[v] = arc.edgeId;
                color[v] = 1;
                frames.push_back({v, 0});
                continue;
            }

            if (color[v] == 1) {
                Cycle cycle;

                // Thu duong nguoc u -> ... -> v theo parent.
                for (int x = u; x != v; x = parent[x]) {
                    assert(x != -1);
                    cycle.vertices.push_back(x);
                }
                cycle.vertices.push_back(v);
                reverse(cycle.vertices.begin(), cycle.vertices.end());

                // Canh cay tu dinh truoc toi dinh sau.
                for (int i = 1;
                     i < static_cast<int>(cycle.vertices.size());
                     ++i) {
                    int child = cycle.vertices[i];
                    cycle.edgeIds.push_back(parentEdge[child]);
                }

                // Canh u -> v vua phat hien dong chu trinh.
                cycle.edgeIds.push_back(arc.edgeId);
                cycle.vertices.push_back(v);
                return cycle;
            }

            // color[v] == 2: khong ket luan chu trinh tu canh nay.
        }
    }

    return {};
}

void printOneBased(
    const string& label,
    const vector<int>& values
) {
    cout << label;
    for (int value : values) {
        cout << ' ' << value + 1;
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    assert(1 <= n && n <= 200000);
    assert(0 <= m && m <= 400000);

    vector<vector<Arc>> adjacency(n);
    vector<Edge> edges;
    edges.reserve(m);

    for (int edgeId = 0; edgeId < m; ++edgeId) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);

        edges.push_back({u, v});
        adjacency[u].push_back({v, edgeId});
    }

    KahnResult result = kahnWithSmallestFirst(adjacency);

    if (static_cast<int>(result.order.size()) == n) {
        cout << "POSSIBLE\n";
        cout << (result.unique ? "UNIQUE" : "MULTIPLE") << '\n';
        printOneBased("ORDER", result.order);
        return 0;
    }

    Cycle cycle = findCycleInRemaining(
        adjacency,
        result.remainingIn
    );

    assert(!cycle.edgeIds.empty());
    assert(cycle.vertices.size() == cycle.edgeIds.size() + 1);
    assert(cycle.vertices.front() == cycle.vertices.back());

    for (int i = 0;
         i < static_cast<int>(cycle.edgeIds.size());
         ++i) {
        const Edge& edge = edges[cycle.edgeIds[i]];
        assert(edge.from == cycle.vertices[i]);
        assert(edge.to == cycle.vertices[i + 1]);
    }

    cout << "IMPOSSIBLE\n";
    cout << "CYCLE_LENGTH " << cycle.edgeIds.size() << '\n';
    printOneBased("CYCLE_VERTICES", cycle.vertices);
    printOneBased("CYCLE_EDGES", cycle.edgeIds);

    return 0;
}
~~~

### 10.1. Ví dụ có nhiều thứ tự hợp lệ

Đầu vào:

~~~text
6 5
1 3
2 3
2 4
3 5
4 5
~~~

Đầu ra:

~~~text
POSSIBLE
MULTIPLE
ORDER 1 2 3 4 5 6
~~~

Đỉnh 6 không có cạnh nhưng vẫn xuất hiện. Heap trì hoãn nó khi có nhãn nhỏ hơn vừa sẵn sàng.

MULTIPLE nói tập ràng buộc có nhiều topo. ORDER vẫn là một dãy được chọn duy nhất bởi quy tắc nhỏ nhất theo từ điển.

### 10.2. Ví dụ thứ tự duy nhất

~~~text
3 2
1 2
2 3
~~~

Đầu ra:

~~~text
POSSIBLE
UNIQUE
ORDER 1 2 3
~~~

Mỗi bước chỉ có một đỉnh sẵn sàng. Không cần đúng một cạnh giữa mọi cặp theo nghĩa đầy đủ; các ràng buộc của dây đã buộc toàn bộ thứ tự.

### 10.3. Ví dụ không có thứ tự

Đầu vào:

~~~text
5 4
1 2
2 3
3 2
3 4
~~~

Một đầu ra theo code:

~~~text
IMPOSSIBLE
CYCLE_LENGTH 2
CYCLE_VERTICES 2 3 2
CYCLE_EDGES 2 3
~~~

Hai cạnh mã 2,3 yêu cầu 2 trước 3 và 3 trước 2. Đỉnh 4 còn lại sau Kahn nhưng không bị đưa vào chứng cứ vì nó không nằm trên chu trình ấy.

Đỉnh 5 cô lập có thể được xuất trong tiền tố của Kahn. Chương trình không in tiền tố như một topo đầy đủ khi kết quả cuối là IMPOSSIBLE.

### 10.4. Ví dụ khuyên

~~~text
1 1
1 1
~~~

Đầu ra:

~~~text
IMPOSSIBLE
CYCLE_LENGTH 1
CYCLE_VERTICES 1 1
CYCLE_EDGES 1
~~~

Hai nhãn giống nhau ở đầu và cuối là cách đóng vòng, không phải hai đỉnh khác nhau.

### 10.5. DFS lặp giữ thời điểm kết thúc

Frame.nextIndex là vị trí bản ghi kề tiếp theo chưa xét. Khung cha ở lại trên vector trong khi khung con chạy, giống một lời gọi đệ quy đang chờ.

Khi mọi bản ghi đã xét, đỉnh chuyển từ màu 1 sang 2 rồi khung mới được lấy ra. Nhờ vậy, mọi đỉnh màu 1 đều nằm trên nhánh cha hiện tại.

Nếu chỉ đánh dấu mọi hàng xóm là màu 1 ngay khi đẩy chúng cùng lúc, chúng có thể là anh em chờ xử lý chứ không phải tổ tiên. Khi ấy “cạnh tới màu 1” không còn mang đúng ý nghĩa dùng để khôi phục chu trình.

Code đọc Arc và tăng nextIndex trước khi push khung con. Nó không dùng lại tham chiếu frame sau push_back trong cùng nhánh. Cách viết ấy tránh dựa vào hiệu lực tham chiếu khi vector có thể cấp lại vùng nhớ.

### 10.6. Mã cạnh và phép chuyển chỉ số

Các mảng dùng 0-based, còn đầu vào và đầu ra dùng 1-based. Code giảm hai đầu khi đọc, tăng nhãn và mã khi in.

Edge.id là vị trí cố định trong edges. Không sort edges rồi dùng lại các edgeId cũ nếu chưa cập nhật liên kết.

Dù các assert kiểm tra chứng cứ trong bản gỡ lỗi, tính đúng không dựa vào việc luôn bật assert. Chứng minh của Kahn bảo đảm phần còn lại có chu trình; DFS ba màu bảo đảm tìm được một chu trình đúng. Assert giúp phát hiện nếu một thay đổi code phá các bất biến ấy.

## 11. Vì sao chương trình đáp ứng từng trường hợp?

### 11.1. Nếu Kahn xuất đủ đỉnh

Mỗi đỉnh được chọn khi không còn cạnh từ phần chưa xuất đi vào nó. Mọi tiền nhiệm theo cạnh vì vậy đã được đặt trước.

Dãy có đủ n đỉnh, không lặp, nên là topo. Min-heap chọn nhỏ nhất trong mọi lựa chọn có thể nối vào tiền tố, cho thứ tự lex nhỏ nhất theo chứng minh ở mục 7.

Kiểm tra ready.size() trước mỗi pop xác định có bước nào nhiều lựa chọn. Trên DAG, tiêu chuẩn ở mục 8 cho đúng UNIQUE hoặc MULTIPLE.

### 11.2. Nếu Kahn thiếu đỉnh

Tập còn lại không rỗng và mỗi đỉnh có cạnh vào từ tập ấy. Nó chứa chu trình có hướng, nên không topo nào thỏa toàn bộ ràng buộc.

DFS quét mọi gốc chưa thăm trong phần còn lại. Với một chu trình, DFS không thể hoàn tất tất cả đỉnh mà không gặp cạnh tới một đỉnh đang hoạt động: trong quá trình đi quanh quan hệ ấy, sẽ có một cạnh quay về nhánh chưa kết thúc.

Khi gặp cạnh u→v với v màu 1, chuỗi cha từ v xuống u gồm các cạnh thật. Thêm u→v tạo một chu trình, chứng minh mâu thuẫn bằng chính các ràng buộc đầu vào.

Chương trình không cần chu trình nhỏ nhất để chứng minh vô nghiệm. Một chu trình bất kỳ đã đủ.

### 11.3. Không nhầm cạnh tới đỉnh đã xong

Cạnh u→v với v màu 2 có thể chỉ nói rằng v thuộc một nhánh đã duyệt xong. Nó không buộc có đường v→u.

Vì vậy, code chỉ khôi phục khi color[v]==1. Nó không dùng một boolean visited chung cho cả hai trạng thái.

Với đồ thị hình thoi 1→2, 1→3, 2→4, 3→4, cạnh từ nhánh xử lý sau tới 4 đã xong không tạo chu trình. Đây là ca quan trọng để kiểm tra lớp phát hiện chu trình.

## 12. Độ phức tạp và giới hạn bộ nhớ

### 12.1. Phiên bản Kahn với queue FIFO

Đếm bậc vào O(n+m), mỗi đỉnh vào và ra queue một lần, mỗi cạnh giảm bậc vào một lần:

~~~text
thời gian: O(n+m)
bộ nhớ: O(n+m) kể cả adjacency
~~~

Nếu chỉ cần một topo bất kỳ và phát hiện vô nghiệm, FIFO là đủ.

Có thể vẫn kiểm tra tính duy nhất bằng queue.size() với cùng lập luận về tập sẵn sàng, miễn mỗi đỉnh được đưa vào đúng một lần và queue chứa đủ mọi ứng viên.

### 12.2. Phiên bản min-heap trong code

Mỗi đỉnh được push và pop tối đa một lần. Heap có nhiều nhất n phần tử; mỗi thao tác có chi phí O(log(n+1)).

Các cạnh chỉ làm giảm indegree trong O(1) mỗi bản ghi. Vì vậy:

~~~text
Kahn min-heap: O(m+n log(n+1))
DFS chứng cứ nếu cần: O(n+m)
tổng: O(m+n log(n+1))
bộ nhớ: O(n+m)
~~~

Không viết O(m log m) chỉ vì đầu vào có m cạnh: heap chứa đỉnh sẵn sàng, không chứa một trạng thái mới cho mọi cạnh như Dijkstra lưu nhiều nhãn.

Không tiếp tục gọi code là tuyến tính sau khi thay queue bằng heap để lấy topo nhỏ nhất theo từ điển.

### 12.3. Độ sâu và số khung

Một DFS trên phần còn lại có thể đi qua một nhánh dài n. Vector frames cần O(n) khung trong trường hợp xấu nhất.

Code không gọi đệ quy nên tránh giới hạn độ sâu ngăn xếp gọi hàm, nhưng không có nghĩa bộ nhớ nhánh là O(1). Trạng thái chỉ được chuyển sang vùng cấp phát động có kiểm soát.

Khôi phục chu trình cần O(k) dữ liệu cho một chu trình k cạnh, với k≤n cho chu trình đơn được tìm bằng nhánh DFS. Dãy đỉnh đóng vòng có k+1 phần tử.

### 12.4. Kiểu số và các bản ghi

Theo ràng buộc:

~~~text
bậc vào mỗi đỉnh <= m <= 400000
số đỉnh trong order <= 200000
mã cạnh < 400000
~~~

int đủ trong môi trường thi đấu có int 32 bit. Bài này không cộng trọng số hoặc số lượng topo, nên chưa cần long long cho các trường ấy.

Arc có hai int, nhưng bộ nhớ không chỉ gồm dữ liệu cạnh. Cần cộng các vector theo đỉnh, capacity, edges, các mảng trạng thái, heap, khung và chu trình được trả.

Nếu dùng ma trận boolean để gộp cạnh trùng, dữ liệu có thể lên O(n²) và mất mã cạnh gốc. Danh sách kề với m bản ghi phù hợp hơn cho giới hạn n lớn và việc xuất chứng cứ theo id.

## 13. Biến thể lấy topo bằng DFS

Trên DAG, một cách khác là ghi đỉnh khi hoàn tất mọi cạnh đi ra, rồi đảo thứ tự kết thúc.

Với cạnh u→v:

- Nếu v chưa thăm, DFS hoàn tất v trước khi rời u.
- Nếu v đã xong, v đã có trong danh sách kết thúc trước u.
- Trường hợp v đang hoạt động sẽ chứng minh chu trình và phải bị từ chối.

Vì vậy, khi không có chu trình, đảo thứ tự kết thúc làm u đứng trước v.

### 13.1. Boolean visited chưa đủ để kiểm tra DAG

Một DFS chỉ có visited và ghi postorder có thể tạo vector đủ n phần tử ngay cả khi đồ thị có chu trình.

Khác với Kahn, điều kiện postorder.size()==n không tự kiểm tra vô chu trình. Cần ba màu hoặc một cơ chế tương đương để phát hiện cạnh về nhánh đang hoạt động.

Không lấy một phép kiểm tra độ dài đúng của Kahn rồi áp sang một cách dựng khác với ý nghĩa khác.

### 13.2. Ghi khi rời, không ghi khi vào

Thứ tự phát hiện DFS không nhất thiết topo. Với các cạnh 1→2, 1→3, 3→2 và DFS xét 2 trước, thứ tự vào là [1,2,3], vi phạm 3→2.

Thứ tự kết thúc có 2 trước 3 trước 1; đảo lại cho [1,3,2], hợp lệ.

Nếu viết DFS lặp để lấy postorder, phải mô phỏng lúc rời bằng khung nextIndex hoặc sự kiện vào–ra. Chỉ dùng một stack rồi ghi mọi đỉnh khi pop chưa tự tạo đúng kết thúc đệ quy.

### 13.3. DFS không tự cho topo lex nhỏ nhất

Sắp hàng xóm tăng dần rồi đảo postorder không có cùng chứng minh tham lam với Kahn min-heap.

Nếu đề có yêu cầu lex, dùng một phương pháp đã được chứng minh cho tiêu chí ấy. Không suy từ việc adjacency đã sort rằng toàn bộ thứ tự hoàn tất sẽ nhỏ nhất theo từ điển.

Kahn cung cấp trực tiếp tập mọi đối tượng hiện có thể đặt tiếp; đó là thông tin cần cho tham lam và kiểm tra tính duy nhất theo số ứng viên.


## 14. Từ thứ tự hợp lệ tới xử lý phụ thuộc

Topo thường là bước tiền xử lý cho một công thức khác. Nó cho thứ tự mà mọi tiền nhiệm xuất hiện trước một đỉnh, nhưng không tự xác định phải tính đại lượng nào.

### 14.1. Lập trình động trên DAG

Ví dụ một trạng thái v nhận ứng viên từ cạnh u→v:

~~~text
dp[v] = combine(dp[v], transition(dp[u], edge))
~~~

Duyệt u theo topo bảo đảm dp[u] đã nhận đủ các cập nhật từ mọi tiền nhiệm trước khi nó truyền kết quả đi.

Phép combine có thể là:

- Min cho một phương án chi phí nhỏ nhất.
- Max cho một phương án giá trị lớn nhất.
- Cộng cho số cách.
- Một trạng thái tổng hợp khác theo ý nghĩa bài.

Thứ tự topo giải quyết thứ tự phụ thuộc; không thay cho việc xác định đúng điều kiện đầu, công thức và kiểu số.

Một vector “thăm đủ n đỉnh” không có tính chất này nếu còn cạnh đi ngược vị trí trong dãy.

### 14.2. Số vòng khi mọi công việc mất một đơn vị

Nếu mỗi công việc tốn đúng một vòng, có thể làm song song không giới hạn, và chỉ bắt đầu sau khi mọi tiền nhiệm đã hoàn tất:

~~~text
round[v] = 1 nếu v không có tiền nhiệm

round[v] = 1 + max(round[u])
           trên các cạnh u -> v
~~~

Số vòng tối thiểu để hoàn thành tất cả là max round[v] khi đồ thị hợp lệ.

Điều kiện max phản ánh việc phải chờ mọi tiền nhiệm. Không dùng min chỉ vì câu hỏi có từ “sớm nhất”.

Nếu lấy số lượng ready hiện tại để xử lý theo từng lớp, phải chốt số đỉnh của lớp trước vòng xử lý lớp ấy. Các đỉnh vừa về bậc vào 0 sau một công việc chỉ được đưa sang vòng sau, không hoàn tất trong cùng một đơn vị thời gian.

Một Kahn dùng min-heap chọn từng đỉnh không tự xuất các lớp thời gian. Dãy thứ tự có thể xen các đỉnh thuộc những mức khác nhau miễn vẫn đúng phụ thuộc.

### 14.3. Công việc có thời lượng khác nhau

Nếu duration[v] là thời gian làm v:

~~~text
start[v] = max(finish[u]) trên các tiền nhiệm u
finish[v] = start[v] + duration[v]
~~~

Với công việc không có tiền nhiệm, start có thể khởi tạo 0.

Đây là mô hình không giới hạn số máy hoặc nhân lực, không có chi phí chuyển và các công việc chỉ bị ràng buộc bởi quan hệ trước–sau. Nếu có đúng hai máy, một nhóm nhân viên dùng chung hoặc tài nguyên giới hạn, chỉ topo không đủ để tìm lịch tối ưu.

Một topo là dãy hợp lệ cho thực hiện tuần tự. Nó không tự là lịch chạy song song tốt nhất theo mọi ràng buộc tài nguyên.

Tổng thời lượng có thể cần long long dù indegree và mã đỉnh vẫn dùng int. Phân tích kiểu số theo đại lượng mới, không chỉ theo code topo.

### 14.4. Có nhiều topo không có nghĩa mọi bài DP có nhiều đáp án

Một DAG có nhiều topo nhưng một công thức DP xác định vẫn có thể cho cùng kết quả ở mọi topo.

Ví dụ hai nguồn độc lập cùng cung cấp các giá trị cố định tới một đỉnh nhận. Đổi thứ tự hai nguồn không đổi min hoặc tổng nếu phép tính được xác định đúng.

UNIQUE/MULTIPLE ở chương trình nói về dãy thứ tự đỉnh, không phải số đường, số lịch thực tế hay số nghiệm tối ưu của một bài toán phía sau.

Ngược lại, một topo duy nhất không bảo đảm đường đi giữa một cặp đỉnh duy nhất, vì có thể có nhiều cạnh song song hoặc nhiều lựa chọn đường cùng tôn trọng một thứ tự.

## 15. Những trường hợp mô hình cần xử lý ngoài chu trình

### 15.1. So sánh các từ để suy thứ tự ký tự

Giả sử đề cho các từ đã được sắp theo một bảng chữ cái chưa biết. Với hai từ kề nhau, tìm vị trí đầu tiên có ký tự khác:

~~~text
từ trước có x
từ sau có y
=> x phải trước y
=> cạnh x -> y
~~~

Không thêm cạnh cho mọi cặp ký tự khác sau vị trí đầu tiên. So sánh từ điển đã được quyết định ở khác biệt đầu tiên; các vị trí sau không cung cấp cùng ràng buộc.

Nếu một từ dài hơn đứng trước chính tiền tố ngắn hơn của nó, dữ kiện mâu thuẫn ngay cả khi đồ thị ký tự không có chu trình.

Ví dụ:

~~~text
abc
ab
~~~

Không có vị trí ký tự khác trong phần chung, nên không thêm cạnh nào. Nhưng theo quy tắc từ điển thông thường, ab phải trước abc. Chỉ chạy topo trên đồ thị rỗng sẽ bỏ sót lỗi tiền tố.

Nếu đề cho bảng chữ cái gồm cả các ký tự không xuất hiện trong từ, chúng vẫn cần có mặt trong tập đỉnh khi phải xuất toàn bộ bảng.

### 15.2. Quan hệ nghiêm ngặt và không nghiêm ngặt

Topo yêu cầu u đứng trước v, một quan hệ nghiêm ngặt.

Một hệ ràng buộc giá trị như x_u ≤ x_v không giống thứ tự các đối tượng khác nhau trong một hoán vị. Chu trình x_a≤x_b≤x_a có thể được thỏa bằng x_a=x_b; nó không tự mâu thuẫn như a trước b và b trước a.

Nếu đề có các nhóm bắt buộc bằng nhau và các quan hệ trước–sau giữa nhóm, có thể cần gộp theo một quan hệ tương đương được định nghĩa rõ rồi kiểm tra các ràng buộc nghiêm ngặt giữa nhóm.

Không tự co SCC của đồ thị “phải trước” rồi công nhận lời giải: các cạnh trong SCC vốn yêu cầu những thứ tự nghiêm ngặt mâu thuẫn nhau. Co nhóm chỉ đúng khi bài cho phép các đối tượng được xem đồng thời hoặc bằng nhau theo một mô hình khác.

### 15.3. Dãy đã được cung cấp để kiểm tra

Nếu đề chỉ cho một dãy ứng viên và hỏi nó hợp lệ không, chưa cần tự dựng một topo mới.

Có thể:

1. Kiểm tra dãy có n đỉnh hợp lệ và không lặp.
2. Dựng position.
3. Với mọi cạnh u→v, kiểm tra position[u]<position[v].

Thời gian O(n+m).

Một dãy không hợp lệ không chứng minh đồ thị vô nghiệm; có thể chỉ dãy được cung cấp sai. Muốn kết luận không có topo nào phải dùng phát hiện chu trình hoặc một phương pháp tương đương.

### 15.4. Thêm một ràng buộc mới

Nếu đã có topo và thêm cạnh u→v:

- Nếu position[u]<position[v], dãy hiện tại vẫn hợp lệ và đồ thị mới vẫn là DAG.
- Nếu position[u]>position[v], dãy hiện tại không còn hợp lệ, nhưng chưa chắc đồ thị có chu trình.

Ví dụ không có cạnh, topo [1,2,3]. Thêm 3→1 làm dãy cũ sai, nhưng có topo mới [2,3,1] hoặc [3,1,2].

Đồ thị mới có chu trình chính xác khi trước đó có đường v→…→u, vì cạnh u→v sẽ đóng vòng. Một lần vi phạm vị trí chỉ là dấu hiệu phải xem lại thứ tự, không thay thế kiểm tra đường ấy.

Với nhiều thay đổi trực tuyến, có thể cần thuật toán topo động. Chạy lại Kahn là một cách đơn giản nhưng tổng chi phí theo số lần thêm phải được tính. Không giữ nguyên indegree đã bị giảm từ lượt trước rồi thêm cạnh để tiếp tục tùy ý.

### 15.5. Xóa cạnh và tính duy nhất

Xóa một ràng buộc khỏi DAG không tạo chu trình. Topo cũ vẫn hợp lệ vì tập điều kiện được giảm.

Tuy nhiên, tính duy nhất có thể đổi: dây 1→2→3 có topo duy nhất, xóa cạnh 2→3 cho thêm nhiều lựa chọn.

Vì vậy, một bảng UNIQUE cũ không tự giữ đúng sau cập nhật. Phải xác định dữ liệu nào còn là chứng cứ và dữ liệu nào cần tính lại.

## 16. Kiểm tra tính duy nhất bằng các đỉnh liên tiếp

Có một tiêu chuẩn bổ sung trên DAG:

~~~text
một topo v0,v1,...,vn-1 là duy nhất
<=> có cạnh vi -> vi+1 cho mọi cặp liên tiếp
~~~

### 16.1. Có đủ cạnh liên tiếp thì thứ tự bị buộc

Các cạnh v0→v1→…→vn−1 tạo một đường có hướng qua toàn bộ đỉnh theo dãy ấy. Mọi topo phải đặt v0 trước v1 trước … trước vn−1.

Vì đã bao gồm tất cả đỉnh, không còn thứ tự khác.

### 16.2. Thiếu một cạnh liên tiếp tạo một thứ tự khác

Giả sử trong topo có hai đỉnh liên tiếp a,b nhưng không có cạnh a→b.

Không có cạnh b→a vì dãy đang là topo. Cũng không có đường a→…→b dài hơn một cạnh: đỉnh trung gian trên một đường như vậy phải nằm giữa a và b trong mọi topo, trái với việc chúng liên tiếp.

Đổi chỗ a,b không làm đảo thứ tự của chúng so với đỉnh khác, và giữa chúng không có ràng buộc cần giữ. Dãy mới vẫn hợp lệ, nên không duy nhất.

Tiêu chuẩn này có thể dùng đối chiếu kết quả ready.size(). Nó không cần tìm reachability giữa mọi cặp.

### 16.3. Không nhầm với điều kiện đồ thị phải là một dây

DAG có topo duy nhất có thể chứa thêm nhiều cạnh bắc qua các đỉnh, như 1→3 bên cạnh dây 1→2→3.

Điều quan trọng là có một chuỗi ràng buộc bắt buộc toàn bộ thứ tự. Không yêu cầu m=n−1 hoặc mỗi đỉnh có nhiều nhất một cạnh ra.

Với cạnh song song, chỉ cần tồn tại ít nhất một cạnh giữa mỗi cặp liên tiếp. Bản sao không tạo thêm dãy topo.

## 17. Đếm hoặc liệt kê mọi topo không còn tuyến tính

### 17.1. Số lượng có thể là n!

Nếu không có cạnh, mọi hoán vị đều hợp lệ. Có n! topo.

Một chương trình tìm một thứ tự trong O(n+m) hoặc O(m+n log n) không thể xuất mọi thứ tự với cùng cận nếu đầu ra lớn như vậy.

MULTIPLE chỉ trả lời “ít nhất hai”, không đếm chính xác số thứ tự.

### 17.2. Quay lui trên tập sẵn sàng

Với n nhỏ, có thể thử từng ứng viên bậc vào 0:

~~~text
chọn một ứng viên u
đặt u vào vị trí tiếp theo
tạm loại u và giảm bậc vào các đỉnh kề
đệ quy

quay lui:
    hoàn tác mọi lần giảm bậc vào
    bỏ u khỏi dãy
~~~

Mỗi nhánh có trạng thái bậc vào riêng theo tiền tố. Không dùng visited toàn cục để cấm một đỉnh xuất hiện trong những thứ tự khác sau khi quay lui.

Nếu chỉ cần tối đa K thứ tự, dừng khi đã xuất K theo quy tắc đề. Không liệt kê n! thứ tự chỉ để xác định tính duy nhất; kiểm tra ready ở một lượt Kahn là đủ.

### 17.3. DP tập con cho n nhỏ

Nếu n đủ nhỏ để dùng mask của tập đỉnh đã đặt:

~~~text
ways[mask] = số tiền tố hợp lệ dùng đúng tập mask
ways[0]=1
~~~

Một đỉnh v chưa có trong mask được thêm nếu mọi tiền nhiệm của v đã nằm trong mask.

Khi đó:

~~~text
ways[mask | (1<<v)] += ways[mask]
~~~

Chi phí thường có bậc O(n*2^n), bộ nhớ O(2^n), tùy cách lưu tập tiền nhiệm và kiểu mask.

Cần số nguyên lớn hoặc modulo nếu số lượng vượt kiểu máy. Nếu chỉ hỏi duy nhất, có thể bão hòa tại 2; không suy duy nhất từ phần dư bằng 1.

Cách này là một bài đếm khác, không phải thay một biến bool trong Kahn để có số lượng chính xác.

### 17.4. Không dùng sort với comparator “có đường đi trước”

Một phép so sánh chỉ trả true khi u là tiền nhiệm của v không tạo một thứ tự so sánh đầy đủ theo yêu cầu của std::sort cho mọi cặp không so được.

Quan hệ không so được của một thứ tự bộ phận không nhất thiết hoạt động như lớp bằng nhau của strict weak ordering. Chi phí tìm reachability trong comparator còn có thể rất lớn.

Không đưa quan hệ phụ thuộc tùy ý vào sort rồi xem kết quả là topo. Kahn và DFS kết thúc giải quyết thứ tự bộ phận bằng các bất biến riêng phù hợp.

Topo là một thuật toán sắp theo ràng buộc, không phải lời mời thay comparator của một thuật toán sắp xếp thông thường.

## 18. Tự tạo ca kiểm thử

Các ca dưới đây kiểm tra cả kết quả có thứ tự lẫn chứng cứ vô nghiệm.

### 18.1. Một đỉnh

Với n=1,m=0:

~~~text
POSSIBLE
UNIQUE
ORDER 1
~~~

Thêm khuyên 1→1:

~~~text
IMPOSSIBLE
chu trình [1,1]
~~~

Nếu code bỏ khuyên vì “đỉnh đã thăm”, nó có thể báo sai.

### 18.2. Không có cạnh

Với n=4,m=0, mọi đỉnh sẵn sàng ban đầu.

Kết quả min-heap:

~~~text
ORDER 1 2 3 4
MULTIPLE
~~~

COUNT n đỉnh, không trả một thứ tự rỗng. n=1 vẫn UNIQUE vì chỉ có một hoán vị; các điều kiện nhỏ nhất cần được kiểm tra riêng.

### 18.3. Dây và hình chẻ nhánh

Dây:

~~~text
1 -> 2 -> 3 -> 4
~~~

có topo duy nhất.

Hình chẻ:

~~~text
1 -> 2
1 -> 3
~~~

có một ứng viên ban đầu nhưng sau 1 có hai lựa chọn. Kết quả MULTIPLE bắt lỗi chỉ nhìn số nguồn lúc bắt đầu.

### 18.4. Ràng buộc ngược nhãn

~~~text
4 -> 2
2 -> 1
1 -> 3
~~~

Thứ tự duy nhất là [4,2,1,3]. Ca này bắt việc duyệt nhãn tăng thay topo hoặc sort kết quả sau khi tính.

Đổi nhãn bằng một hoán vị khác mà giữ quan hệ cạnh tương ứng. Tính khả thi và duy nhất không đổi; topo lex đổi theo nhãn mới.

### 18.5. Đỉnh sẵn sàng mới nhỏ hơn đỉnh đang chờ

~~~text
2 -> 1
3 cô lập
~~~

Topo lex là [2,1,3]. Queue sắp một lần đầu có thể cho [2,3,1].

Đây là ca ngắn để phân biệt yêu cầu bất kỳ topo với topo nhỏ nhất theo từ điển.

### 18.6. Nhiều vùng và đỉnh cô lập

Dùng:

~~~text
1 -> 2
3 -> 4
5 cô lập
~~~

Tất cả 5 đỉnh phải xuất đúng một lần, mọi cạnh đúng vị trí. Có nhiều topo.

Nếu thêm chu trình vào vùng 3,4, toàn đồ thị không có thứ tự dù vùng 1,2 và đỉnh 5 vẫn xử lý được. Không chỉ kiểm tra phần tới được từ đỉnh đầu tiên.

### 18.7. Chu trình dài và phần đuôi bị chặn

~~~text
1 -> 2
2 -> 3
3 -> 1
3 -> 4
4 -> 5
~~~

Không có topo. Các đỉnh 4,5 bị kẹt sau chu trình nhưng không thuộc chu trình 1→2→3→1.

Kiểm tra dãy CYCLE_VERTICES không tự chứa 4 hoặc 5 nếu không có đường quay lại. Mỗi cặp liên tiếp phải được chứng thực bởi đúng mã cạnh xuất ra.

### 18.8. Cạnh tới nhánh đã hoàn tất

DAG hình thoi:

~~~text
1 -> 2
1 -> 3
2 -> 4
3 -> 4
~~~

DFS có thể gặp cạnh 3→4 sau khi 4 đã màu 2. Không được báo chu trình chỉ vì 4 đã thăm.

Kahn phải xuất đủ n, min-heap cho [1,2,3,4] và MULTIPLE. Dùng ba màu đúng phân biệt trạng thái đang hoạt động với đã hoàn tất.

### 18.9. Cạnh song song

~~~text
1 -> 2
1 -> 2
2 -> 3
~~~

Vẫn có topo duy nhất [1,2,3]. Bậc vào 2 tăng 2 và giảm 2 khi xử lý 1.

Nếu code đếm từ danh sách thô rồi dựng adj bằng set, nó có thể báo vô nghiệm sai. Nếu đếm một rồi giảm hai, có thể đưa đỉnh nhiều lần hoặc làm bậc vào âm.

Thêm hai cạnh ngược chiều để kiểm tra chứng cứ chu trình dùng các mã hợp lệ, không nhầm một bản ghi song song thành vòng.

### 18.10. Đối chiếu bằng mọi hoán vị trên n nhỏ

Với n≤8, có thể thử mọi hoán vị để làm chuẩn:

1. Kiểm tra mọi cạnh có vị trí đầu nhỏ hơn vị trí cuối.
2. Giữ các hoán vị hợp lệ.
3. Nếu không có, mong IMPOSSIBLE.
4. Nếu có đúng một, mong UNIQUE.
5. Nếu có nhiều hơn một, mong MULTIPLE.
6. Lấy dãy nhỏ nhất theo từ điển để so ORDER.

Chi phí n! chỉ phù hợp bộ kiểm tra nhỏ. Nó hữu ích vì kiểm tra trực tiếp định nghĩa, độc lập với Kahn hoặc DFS.

Cạnh trùng không thay tập hoán vị hợp lệ. Khuyên làm không hoán vị nào hợp lệ. Bao gồm cả hai trong dữ liệu nhỏ.

### 18.11. Sinh DAG ngẫu nhiên

Một cách sinh DAG chắc chắn:

1. Chọn một hoán vị P của n nhãn.
2. Chỉ thêm cạnh P[i]→P[j] với i<j.
3. Có thể thêm bản sao cạnh cùng hướng.
4. Có thể để nhiều đỉnh cô lập.

Mọi cạnh tiến theo vị trí trong P, nên không có chu trình. Các nhãn gốc không cần tăng.

Để sinh ca có chu trình chắc chắn, thêm khuyên hoặc chọn một đường có hướng đang có rồi thêm cạnh từ cuối về đầu. Thêm một cạnh “đi ngược nhãn” chưa chắc tạo chu trình, vì nhãn không phải thứ tự phụ thuộc.

### 18.12. Kiểm tra chứng cứ chu trình độc lập

Với k mã cạnh:

~~~text
k >= 1
số đỉnh = k+1
đỉnh đầu = đỉnh cuối
~~~

Mỗi cạnh e_i phải có:

~~~text
from[e_i] = vertices[i]
to[e_i] = vertices[i+1]
~~~

Các đỉnh trước phần tử đóng vòng nên khác nhau với chứng cứ đơn mà DFS xây. Không yêu cầu cùng một chu trình giữa hai lời giải khác nhau; có thể có nhiều chứng cứ hợp lệ.

Mã cạnh phải nằm trong [1,m] theo đầu ra. Một dãy đỉnh trông có vẻ khép vòng chưa đủ nếu một bước đi ngược hướng hoặc không có cạnh.

### 18.13. Kiểm tra bất biến Kahn

Trong bản gỡ lỗi nhỏ, sau mỗi lần loại đỉnh, đếm lại bậc vào từ phần chưa loại và so với remainingIn.

Kiểm tra:

- Không có đỉnh nào được xuất hai lần.
- ready chỉ chứa đỉnh chưa loại có bậc vào 0.
- Mọi đỉnh chưa loại bậc vào 0 đều có mặt trong ready.
- Không giảm một cạnh hai lần.
- Bậc vào không âm.

Các kiểm tra đắt hơn có thể chỉ dùng trên n nhỏ. Chúng giúp tìm lỗi cập nhật cấu trúc, không cần viết thêm một lời giải lớn giống hệt triển khai.

### 18.14. Ca lớn kiểm tra tài nguyên

Thử một dây dài n, một DAG có rất nhiều nguồn, một chu trình lớn và nhiều nhánh đi ra từ chu trình.

- Dây kiểm tra khung DFS nếu dùng phiên bản đệ quy hoặc đường dài.
- Nhiều nguồn kiểm tra heap đạt cỡ O(n).
- Chu trình lớn kiểm tra khôi phục dãy O(n) không truy cập cha −1.
- Nhiều cạnh kiểm tra O(m) lượt giảm indegree.

Một lời giải lặp lại quét toàn n đỉnh để tìm bậc vào 0 sau mỗi lần chọn có thể thành O(n²+m). Nó khác Kahn giữ ready, dù dùng cùng khái niệm bậc vào.

## 19. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Bỏ sót vùng hoặc đỉnh cô lập | Chỉ bắt đầu từ một nguồn hoặc chỉ lưu đỉnh xuất hiện trên cạnh |
| In thiếu n đỉnh nhưng báo thành công | Chưa kiểm tra độ dài order sau Kahn |
| DAG bị báo chu trình khi có cạnh trùng | Indegree và adjacency không cùng số bản ghi |
| Một đỉnh xuất nhiều lần | Thêm khi indegree≤0, hoặc giảm cạnh lặp ngoài dự kiến |
| Thứ tự hợp lệ nhưng không lex nhỏ nhất | Dùng FIFO, chỉ sort nguồn đầu hoặc sort hàng xóm thay heap |
| Sort lại ORDER làm vi phạm ràng buộc | Đã nhầm sắp nhãn với topo |
| UNIQUE sai ở hình chẻ nhánh | Chỉ kiểm tra số nguồn ban đầu |
| MULTIPLE được in trên đồ thị chu trình | Chưa ưu tiên kiểm tra tồn tại thứ tự đầy đủ |
| Mọi đỉnh còn lại đều bị in là chu trình | Nhầm phần bị chặn với một vòng cạnh liên tục |
| DAG hình thoi bị báo chu trình trong DFS | Dùng visited thay ba màu |
| Chu trình hai đỉnh không được nhận ra | Bỏ cạnh về cha theo quy tắc vô hướng |
| Crash trên dây dài | Đệ quy sâu hoặc khung không giữ đúng chỉ số cạnh |
| Dãy chu trình đi ngược cạnh | Đảo parent hoặc thứ tự mã cạnh không khớp |
| Dữ kiện tiền tố sai vẫn được chấp nhận | Mô hình cần một kiểm tra ngoài đồ thị ký tự |
| TLE trên n lớn m nhỏ | Quét lại toàn tập đỉnh hoặc dùng ma trận không cần thiết |

Tách lớp khi gỡ lỗi:

~~~text
1. Cạnh có đúng hướng theo đề không?
2. Tập đỉnh có đầy đủ không?
3. Bậc vào ban đầu đếm đúng không?
4. Tập ready có đủ và chỉ chứa ứng viên hợp lệ không?
5. Mỗi cạnh được loại đúng một lần không?
6. Có xuất đủ đỉnh trước khi kết luận thành công không?
7. Chứng cứ chu trình có đúng từng cạnh theo mã không?
~~~

Nếu topo đúng nhưng không theo ưu tiên, sửa cách chọn ready. Nếu topo sai quan hệ, trước hết kiểm tra chiều cạnh và bậc vào, không chỉ đổi queue thành heap.

Nếu kết quả IMPOSSIBLE sai ở một bài từ ngữ hoặc phụ thuộc, kiểm tra cả mô hình đầu vào. Thuật toán có thể xử lý đúng đồ thị nhưng đồ thị đã được dựng sai nghĩa “trước”, “sau”, “phụ thuộc” hoặc luật tiền tố.

## 20. Bài tập tự luyện

Các đỉnh 1-based; cạnh u→v nghĩa u phải trước v. Hãy giải trước khi đọc đối chiếu.

### Bài 1. Bậc vào và topo lex

Cho n=5:

~~~text
3 -> 1
3 -> 2
1 -> 4
2 -> 4
~~~

Tính bậc vào ban đầu, topo nhỏ nhất theo từ điển và kết luận UNIQUE/MULTIPLE.

### Bài 2. Một nguồn chưa đủ để duy nhất

Cho:

~~~text
1 -> 2
1 -> 3
2 -> 4
3 -> 4
~~~

Liệt kê các topo. Tại bước nào Kahn cho biết có nhiều lựa chọn?

### Bài 3. Phần còn lại sau Kahn

Cho:

~~~text
1 -> 2
2 -> 3
3 -> 2
3 -> 4
5 cô lập
~~~

Kahn min-heap xuất tiền tố nào? Các đỉnh nào còn lại? Hãy viết một chu trình chứng minh vô nghiệm và chỉ ra đỉnh còn lại không nằm trên vòng ấy.

### Bài 4. Cạnh song song

Cho hai bản ghi 1→2 và một bản ghi 2→3. Tính indegree của 2 trước khi chạy. Sau khi xử lý 1, indegree của 2 bằng bao nhiêu nếu giữ cả hai bản ghi? Topo có duy nhất không?

### Bài 5. Topo không phải đường đi

Một topo là [1,2,3] nhưng không có cạnh 1→2. Điều đó có làm nó sai không? Đưa ra một tập cạnh cụ thể có topo ấy.

### Bài 6. Thêm cạnh mới

Đồ thị ban đầu không có cạnh và đang giữ order [1,2,3]. Thêm cạnh 3→1.

Dãy cũ có còn hợp lệ không? Đồ thị mới có chu trình không? Viết topo mới.

### Bài 7. Tiền tố từ

Các từ đã được khai báo có thứ tự:

~~~text
abcd
abc
~~~

Nếu dựng cạnh từ ký tự khác đầu tiên, có cạnh nào được thêm không? Vì sao chỉ kiểm tra chu trình là chưa đủ?

### Bài 8. Thứ tự duy nhất và cạnh liên tiếp

DAG có topo [2,1,3,4]. Nếu nó là topo duy nhất, những cạnh liên tiếp nào chắc chắn phải tồn tại? Có thể có thêm cạnh 2→4 không?

## 21. Phần tự đối chiếu

### Bài 1

~~~text
đỉnh:     1 2 3 4 5
indegree: 1 1 0 2 0
~~~

ready ban đầu {3,5}. Chọn 3 làm 1,2 sẵn sàng. Topo lex:

~~~text
[3,1,2,4,5]
~~~

Có nhiều lựa chọn, nên MULTIPLE.

### Bài 2

Hai topo:

~~~text
[1,2,3,4]
[1,3,2,4]
~~~

Ban đầu chỉ 1 sẵn sàng. Sau khi loại 1, ready có cả 2 và 3, nên phát hiện MULTIPLE ở bước chọn phần tử thứ hai.

### Bài 3

Min-heap xuất:

~~~text
[1,5]
~~~

Phần còn lại {2,3,4}. Chu trình chứng cứ là 2→3→2. Đỉnh 4 bị chặn phía sau, không nằm trên chu trình ấy.

Không thể nối các đỉnh còn lại theo cách nào để hoàn thiện một topo.

### Bài 4

indegree[2]=2. Xử lý 1 duyệt hai bản ghi và giảm về 0.

Topo duy nhất là [1,2,3]. Bản sao cạnh không tạo thêm một dãy thứ tự đỉnh khác nhau.

### Bài 5

Không. Ví dụ chỉ có hai cạnh:

~~~text
1 -> 3
2 -> 3
~~~

Dãy [1,2,3] hợp lệ dù 1 và 2 không có cạnh nối. Topo sắp các quan hệ, không phải một đường đi.

### Bài 6

Dãy cũ vi phạm vì 3 đang sau 1. Nhưng đồ thị chỉ có cạnh 3→1 nên không có chu trình.

Topo mới có thể là [2,3,1]; topo lex là [2,3,1]. Có một thứ tự cũ sai không đồng nghĩa không còn thứ tự nào.

### Bài 7

Không có vị trí khác trong phần chung abc, nên không thêm cạnh từ so sánh ký tự.

Tuy nhiên, từ ngắn abc là tiền tố của abcd và phải đứng trước từ dài theo luật từ điển thông thường. Dữ kiện đã mâu thuẫn ở luật tiền tố, cần từ chối trước hoặc ngoài bước topo.

### Bài 8

Các cạnh phải có:

~~~text
2 -> 1
1 -> 3
3 -> 4
~~~

Có thể thêm 2→4 mà vẫn giữ cùng topo duy nhất. Nó là một ràng buộc đã được suy ra từ đường qua các đỉnh trung gian, không tạo chu trình.

## 22. Những quyết định cần chốt trước khi cài đặt

Hãy xác định:

1. Cạnh biểu diễn “u trước v” hay “u cần v”, và hướng đã đúng chưa?
2. Tập đối tượng có bao gồm đỉnh cô lập hoặc nhãn chưa xuất hiện trên cạnh không?
3. Cần một topo bất kỳ, topo lex nhỏ nhất hay chỉ kiểm tra một dãy đã cho?
4. Cần phân biệt UNIQUE/MULTIPLE hay chỉ POSSIBLE/IMPOSSIBLE?
5. Cạnh trùng được giữ hay gộp, và indegree có cùng quy tắc không?
6. Nếu không có thứ tự, đề cần một chu trình chứng cứ hay chỉ thông báo?
7. Mô hình có lỗi ngoài chu trình, như tiền tố từ hoặc ràng buộc không nghiêm ngặt, không?
8. Nếu dùng DFS, trạng thái đang hoạt động và thời điểm rời có được mô phỏng đúng không?
9. Cận thời gian đã tính queue so với heap và cận bộ nhớ đã tính mọi bản ghi chưa?

Kahn biến câu hỏi “đối tượng nào có thể đặt tiếp?” thành điều kiện bậc vào 0 trong phần còn lại. Xuất đủ n đỉnh cho một thứ tự hợp lệ; bị kẹt trước đó chứng minh có chu trình. Chọn cấu trúc ready và dữ liệu chứng cứ phù hợp giúp lời giải đáp ứng đúng yêu cầu về ưu tiên, tính duy nhất và lý do vô nghiệm của đề.
