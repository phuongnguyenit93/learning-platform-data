# Mô hình hóa các bài toán thực tế bằng loại đồ thị phù hợp

Đồ thị là công cụ mô hình hóa những hệ thống gồm các đối tượng có quan hệ với nhau. Thành phố và tuyến đường, người dùng và mối liên hệ, khóa học và điều kiện tiên quyết, máy chủ và kết nối mạng, công việc và tài nguyên đều có thể được biểu diễn bằng đỉnh và cạnh. Khi chọn đúng loại đồ thị, một câu hỏi thực tế có thể chuyển thành bài toán đường đi, kết nối, thứ tự, ghép cặp hoặc luồng.

Điểm quan trọng của mô hình hóa là xác định chính xác **đối tượng nào trở thành đỉnh**, **quan hệ nào trở thành cạnh**, và quan hệ đó có hướng, trọng số hay ràng buộc đặc biệt nào. Một mô hình quá đơn giản có thể bỏ mất thông tin thiết yếu; mô hình quá chi tiết lại làm bài toán khó giải mà không tăng ích lợi. Bài học này xây dựng quy trình chọn loại đồ thị, phân tích các mô hình thường gặp và kiểm tra xem mô hình có phản ánh đúng bài toán hay không.

## 1. Từ bài toán thực tế đến đồ thị

### 1.1. Đồ thị là một mô hình trừu tượng

Một đồ thị thường được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh (vertices), biểu diễn các đối tượng.
- \(E\) là tập cạnh (edges), biểu diễn các quan hệ hoặc kết nối giữa đối tượng.

Trong đồ thị vô hướng, cạnh nối hai đỉnh \(u,v\) thường viết \(\{u,v\}\). Trong đồ thị có hướng, cung từ \(u\) đến \(v\) viết \((u,v)\) hoặc \(u\rightarrow v\).

Đồ thị không nhất thiết mô tả vị trí địa lý. Hai đỉnh có thể là hai người, hai trạng thái chương trình, hai nhiệm vụ hoặc hai thành phần dữ liệu. Cạnh cũng không nhất thiết là một con đường vật lý; nó có thể biểu diễn quan hệ phụ thuộc, khả năng chuyển trạng thái, quyền truy cập hoặc trao đổi thông tin.

### 1.2. Xác định đỉnh

Hãy hỏi: “Những thực thể nào cần được phân biệt để trả lời câu hỏi?”

Ví dụ:

| Bài toán | Đỉnh có thể biểu diễn |
|---|---|
| Tìm đường trong thành phố | Giao lộ, nhà ga hoặc địa điểm |
| Mạng xã hội | Người dùng |
| Lập lịch môn học | Môn học hoặc công việc |
| Mạng máy tính | Bộ định tuyến, máy chủ hoặc thiết bị |
| Phân tích trạng thái chương trình | Trạng thái hoặc cấu hình |
| Ghép nhân viên với nhiệm vụ | Nhân viên và nhiệm vụ |

Không nên gộp hai đối tượng thành một đỉnh nếu chúng có thể có quan hệ hoặc hành vi khác nhau trong bài toán.

### 1.3. Xác định cạnh

Hãy hỏi: “Khi nào hai đối tượng được xem là có liên hệ trực tiếp?”

Ví dụ:

- Hai giao lộ có cạnh nếu có đường nối trực tiếp.
- Hai người có cạnh nếu họ là bạn bè.
- Hai môn học có cung nếu môn thứ nhất là điều kiện tiên quyết của môn thứ hai.
- Máy chủ có cạnh nếu chúng có kết nối truyền dữ liệu.
- Nhân viên và nhiệm vụ có cạnh nếu nhân viên đó đủ điều kiện thực hiện nhiệm vụ.

Phải nêu rõ cạnh biểu diễn quan hệ nào. Nếu trong cùng hệ thống có nhiều loại quan hệ khác nhau, có thể cần các loại cạnh có nhãn hoặc nhiều đồ thị riêng.

### 1.4. Xác định câu hỏi cần giải

Mục tiêu quyết định loại đồ thị và thuật toán:

- Có đi từ \(s\) đến \(t\) được không? → Bài toán khả đạt hoặc đường đi.
- Đường đi có tổng chi phí nhỏ nhất là gì? → Đường đi ngắn nhất trên đồ thị có trọng số phù hợp.
- Mạng có bị chia thành các phần rời nhau không? → Thành phần liên thông.
- Có thể thực hiện công việc theo thứ tự nào? → Thứ tự tô pô trên DAG.
- Có thể ghép mọi người với nhiệm vụ khác nhau không? → Bài toán ghép cặp hai phía.
- Có thể vận chuyển tối đa bao nhiêu đơn vị? → Luồng cực đại.

Một mô hình tốt phải giữ lại đủ thông tin để trả lời đúng câu hỏi đã đặt ra.

## 2. Đồ thị vô hướng và đồ thị có hướng

### 2.1. Đồ thị vô hướng

Một đồ thị vô hướng biểu diễn quan hệ hai chiều. Nếu \(u\) nối với \(v\), ta xem \(v\) cũng nối với \(u\):

\[
\{u,v\}=\{v,u\}.
\]

Ví dụ:

- Hai người là bạn bè theo quan hệ được định nghĩa là có tính tương hỗ.
- Một con đường hai chiều giữa hai giao lộ.
- Một dây cáp có thể truyền tín hiệu theo cả hai chiều.
- Hai đỉnh có cạnh khi chúng có cùng một quan hệ tương thích đối xứng.

Đồ thị vô hướng phù hợp khi chiều đi không làm thay đổi ý nghĩa của quan hệ.

### 2.2. Đồ thị có hướng

Đồ thị có hướng biểu diễn quan hệ bất đối xứng hoặc một chiều. Cung:

\[
u\rightarrow v
\]

không tự động suy ra cung \(v\rightarrow u\).

Ví dụ:

- Môn \(u\) là điều kiện tiên quyết của môn \(v\).
- Một trang web \(u\) liên kết đến trang \(v\).
- Người dùng \(u\) theo dõi người dùng \(v\).
- Một tuyến đường chỉ cho phép đi từ \(u\) đến \(v\).
- Một trạng thái chương trình có thể chuyển sang trạng thái khác.

### 2.3. Cách quyết định hướng cạnh

Hãy thử diễn đạt cạnh thành câu có chủ ngữ và đối tượng:

- “\(u\) có thể đi trực tiếp đến \(v\)” thường là quan hệ có hướng.
- “\(u\) và \(v\) có quan hệ tương hỗ” thường là quan hệ vô hướng.
- “\(u\) phải hoàn thành trước \(v\)” là cung \(u\rightarrow v\).

Nếu một con đường cho phép đi hai chiều, có thể mô hình hóa bằng một cạnh vô hướng hoặc hai cung ngược chiều. Hai cách biểu diễn có thể tương đương cho một số câu hỏi nhưng không tương đương trong mọi thuật toán và định dạng dữ liệu.

### 2.4. Khi hướng đi phụ thuộc điều kiện

Một con đường có thể đi hai chiều nhưng thời gian đi khác nhau theo chiều do độ dốc, ùn tắc hoặc quy định giao thông. Khi đó, dùng hai cung:

\[
u\rightarrow v\quad\text{có trọng số }w_1,
\]

\[
v\rightarrow u\quad\text{có trọng số }w_2.
\]

Nếu \(w_1\ne w_2\), một cạnh vô hướng với một trọng số duy nhất sẽ làm mất thông tin.

## 3. Đồ thị có trọng số và không trọng số

### 3.1. Đồ thị không trọng số

Trong đồ thị không trọng số, các cạnh chỉ cho biết có kết nối hay không. Nếu cần đo độ dài đường đi, mỗi cạnh thường được xem có chi phí bằng 1. Khi đó độ dài đường đi là số cạnh đi qua.

Ví dụ:

- Số lần chuyển tiếp giữa các máy chủ.
- Số mối quan hệ trung gian giữa hai người.
- Số chuyến xe buýt cần đổi nếu mỗi chặng được xem như một bước.

### 3.2. Đồ thị có trọng số

Đồ thị có trọng số gán một giá trị cho mỗi cạnh hoặc cung:

\[
w:E\rightarrow\mathbb{R}.
\]

Trọng số có thể biểu diễn:

- Khoảng cách hoặc thời gian di chuyển.
- Chi phí tiền tệ.
- Độ trễ truyền dữ liệu.
- Dung lượng kết nối.
- Mức độ tương đồng hoặc độ tin cậy.

Ý nghĩa của trọng số phải được xác định trước. “Trọng số lớn hơn” có thể tốt hơn nếu đó là dung lượng, nhưng xấu hơn nếu đó là thời gian hoặc chi phí.

### 3.3. Trọng số đường đi

Nếu mục tiêu là cộng chi phí trên từng cạnh, trọng số của đường đi:

\[
P=(v_0,v_1,\ldots,v_m)
\]

được tính:

\[
w(P)=\sum_{i=0}^{m-1}w(v_i,v_{i+1}).
\]

Đường đi ngắn nhất là đường có tổng trọng số nhỏ nhất theo cách đo này.

Không phải mọi bài toán có trọng số đều cần cộng. Nếu mục tiêu là tìm đường có cạnh yếu nhất lớn nhất, ta dùng tiêu chí bottleneck; nếu mục tiêu là tối đa dung lượng vận chuyển, ta dùng mô hình luồng.

### 3.4. Trọng số âm và thuật toán

Trọng số âm có thể hợp lệ trong một mô hình chi phí hoặc lợi ích, nhưng làm thay đổi lựa chọn thuật toán đường đi:

- BFS phù hợp với đồ thị không trọng số hoặc mọi cạnh có cùng chi phí.
- Dijkstra yêu cầu trọng số cạnh không âm.
- Bellman–Ford xử lý được cạnh âm và có thể phát hiện chu trình âm có thể đạt tới.

Nếu một chu trình âm nằm trên đường có thể đi từ nguồn đến đích, chi phí đường đi có thể giảm vô hạn khi lặp chu trình; khi đó không tồn tại đường đi ngắn nhất hữu hạn theo tổng trọng số.

## 4. Đơn đồ thị, đa đồ thị và khuyên

### 4.1. Đơn đồ thị

Đơn đồ thị không có khuyên và không có nhiều cạnh trùng nối cùng một cặp đỉnh. Đây là mô hình phù hợp khi quan hệ giữa hai đối tượng chỉ cần ghi nhận có hoặc không.

Ví dụ: trong mạng bạn bè đơn giản, giữa hai người chỉ cần một cạnh biểu diễn quan hệ bạn bè.

### 4.2. Đa đồ thị

Đa đồ thị cho phép nhiều cạnh khác nhau cùng nối một cặp đỉnh. Điều này cần thiết khi có nhiều kết nối thực tế song song:

- Nhiều chuyến bay giữa cùng hai sân bay.
- Nhiều tuyến xe buýt giữa hai điểm.
- Nhiều đường cáp hoặc kênh truyền giữa hai thiết bị.
- Nhiều giao dịch riêng biệt giữa cùng hai tài khoản.

Nếu mỗi kết nối có thời gian hoặc chi phí khác nhau, gộp chúng thành một cạnh duy nhất có thể làm mất lựa chọn quan trọng.

### 4.3. Khuyên

Khuyên (self-loop) là cạnh nối một đỉnh với chính nó. Khuyên có ý nghĩa khi hệ thống cho phép:

- Một trạng thái giữ nguyên sau một bước chuyển.
- Một người tự thực hiện hành động lên chính mình.
- Một giao dịch hoặc sự kiện được ghi nhận tại cùng một thực thể.

Trong một số bài toán, khuyên không có ý nghĩa hoặc bị cấm. Phải quyết định rõ trong đặc tả thay vì mặc định.

### 4.4. Đồ thị giả và quy ước bậc

Đồ thị có khuyên hoặc cạnh song song đôi khi được gọi chung là đồ thị giả (pseudograph), tùy quy ước tài liệu. Trong đồ thị vô hướng, khuyên thường đóng góp 2 vào bậc của đỉnh theo quy ước phổ biến. Khi dùng công thức tổng bậc:

\[
\sum_{v\in V}\deg(v)=2|E|,
\]

cần bảo đảm cách đếm khuyên và cạnh song song nhất quán với định nghĩa đang dùng.

## 5. Đồ thị hai phía và bài toán ghép cặp

### 5.1. Đồ thị hai phía

Một đồ thị vô hướng là **hai phía** (bipartite) nếu tập đỉnh có thể chia thành hai tập rời nhau \(L\) và \(R\), sao cho mọi cạnh đều nối một đỉnh thuộc \(L\) với một đỉnh thuộc \(R\). Không có cạnh nối hai đỉnh cùng phía.

\[
V=L\cup R,\qquad L\cap R=\varnothing.
\]

### 5.2. Mô hình ghép nhân viên với nhiệm vụ

Giả sử:

- \(L\) là tập nhân viên.
- \(R\) là tập nhiệm vụ.
- Có cạnh \((u,v)\) nếu nhân viên \(u\) đủ kỹ năng để làm nhiệm vụ \(v\).

Một **matching** là tập cạnh không có hai cạnh nào chung đỉnh. Nó biểu diễn một cách giao nhiệm vụ sao cho mỗi nhân viên nhận tối đa một nhiệm vụ và mỗi nhiệm vụ được giao tối đa cho một nhân viên.

Nếu muốn giao được nhiều nhiệm vụ nhất, ta tìm matching cực đại về kích thước (maximum matching).

### 5.3. Ví dụ

Có ba nhân viên \(A,B,C\) và ba nhiệm vụ \(X,Y,Z\). Khả năng thực hiện:

- \(A\) làm được \(X,Y\).
- \(B\) làm được \(Y\).
- \(C\) làm được \(Y,Z\).

Đồ thị hai phía có:

\[
L=\{A,B,C\},\qquad R=\{X,Y,Z\}.
\]

Một matching đầy đủ là:

\[
\{(A,X),(B,Y),(C,Z)\}.
\]

Mọi nhiệm vụ đều được giao và mỗi nhân viên chỉ nhận một nhiệm vụ.

### 5.4. Điều kiện Hall

Định lý Hall cho biết đồ thị hai phía có matching ghép mọi đỉnh phía \(L\) với các đỉnh khác nhau phía \(R\) khi và chỉ khi:

\[
|N(S)|\geq|S|
\quad\text{với mọi }S\subseteq L,
\]

trong đó \(N(S)\) là tập các đỉnh phía \(R\) kề với ít nhất một đỉnh trong \(S\).

Điều kiện này diễn đạt rằng mọi nhóm nhân viên đều phải có đủ số nhiệm vụ khả thi khác nhau để ghép.

### 5.5. Ghép cặp có trọng số

Nếu mỗi cặp nhân viên–nhiệm vụ có chi phí hoặc mức phù hợp, ta gán trọng số cho cạnh và giải bài toán ghép cặp trọng số (weighted matching hoặc assignment problem). Mục tiêu có thể là tổng chi phí nhỏ nhất hoặc tổng điểm phù hợp lớn nhất.

Khi đó, chỉ tìm matching có kích thước lớn nhất là chưa đủ; còn phải tối ưu tiêu chí trên các cạnh đã chọn.

## 6. Cây và rừng

### 6.1. Khi nào dùng cây?

Cây vô hướng là đồ thị liên thông không có chu trình. Với \(n\) đỉnh, cây có đúng:

\[
|E|=n-1
\]

cạnh.

Cây phù hợp khi quan hệ có cấu trúc phân cấp hoặc khi giữa mọi cặp đỉnh chỉ có đúng một đường đi đơn:

- Cấu trúc thư mục.
- Cây tổ chức.
- Cây cú pháp trong trình biên dịch.
- Cây quyết định.
- Cấu trúc phân cấp danh mục.

### 6.2. Cây có gốc

Cây có gốc chọn một đỉnh làm gốc. Các đỉnh khác được tổ chức theo quan hệ cha–con. Mỗi đỉnh khác gốc có đúng một cha.

Ví dụ, cấu trúc thư mục có thư mục gốc; thư mục con có một thư mục cha trong mô hình cây thuần túy.

Nếu một tệp có thể xuất hiện trong nhiều thư mục thông qua liên kết, cấu trúc có thể không còn là cây mà là đồ thị có hướng hoặc đồ thị có nhiều cạnh.

### 6.3. Rừng

Rừng là đồ thị vô hướng không có chu trình, có thể gồm nhiều thành phần liên thông. Mỗi thành phần của rừng là một cây.

Rừng phù hợp khi hệ thống có nhiều phân cấp độc lập, chẳng hạn nhiều cây tổ chức thuộc các đơn vị không kết nối.

### 6.4. Khi nào không nên ép thành cây?

Nếu hai nút có nhiều đường liên hệ hoặc một đối tượng có nhiều cha, mô hình cây có thể làm mất quan hệ. Ví dụ, một gói phần mềm có thể được nhiều gói khác phụ thuộc; đồ thị phụ thuộc tổng quát phù hợp hơn cây.

## 7. Đồ thị có hướng không chu trình (DAG)

### 7.1. Định nghĩa

Một đồ thị có hướng không có chu trình có hướng được gọi là DAG (Directed Acyclic Graph).

Ví dụ:

\[
A\rightarrow C,\qquad B\rightarrow C,\qquad C\rightarrow D.
\]

Đồ thị mô tả rằng \(A\) và \(B\) phải xảy ra trước \(C\), rồi \(C\) trước \(D\).

### 7.2. Bài toán phụ thuộc

DAG phù hợp để mô hình hóa:

- Điều kiện tiên quyết giữa các môn học.
- Phụ thuộc giữa các tác vụ trong quy trình xây dựng phần mềm.
- Thứ tự các bước trong pipeline dữ liệu.
- Quan hệ phụ thuộc giữa các gói phần mềm.
- Các phép tính trong đồ thị tính toán.

### 7.3. Thứ tự tô pô

Một thứ tự tô pô là cách sắp xếp các đỉnh sao cho với mọi cung \(u\rightarrow v\), đỉnh \(u\) đứng trước \(v\).

DAG luôn có ít nhất một thứ tự tô pô. Nếu đồ thị có chu trình có hướng, không tồn tại thứ tự tuyến tính thỏa mãn tất cả quan hệ phụ thuộc.

Điều này có ý nghĩa thực tế: nếu các công việc phụ thuộc lẫn nhau theo một chu trình, lịch thực hiện tuần tự có thể không tồn tại cho đến khi phá bỏ hoặc xử lý vòng phụ thuộc.

### 7.4. Phát hiện phụ thuộc vòng

Có thể dùng DFS với trạng thái chưa thăm, đang thăm và đã hoàn tất, hoặc thuật toán Kahn dựa trên bậc vào. Nếu Kahn không lấy được hết các đỉnh, phần còn lại chứa chu trình có hướng.

Khi mô hình hóa lịch công việc, phát hiện chu trình là một bước kiểm tra tính khả thi chứ không chỉ là thao tác thuật toán.

## 8. Mạng luồng và dung lượng

### 8.1. Đồ thị luồng

Mạng luồng là đồ thị có hướng với:

- Một nguồn \(s\).
- Một đích \(t\).
- Dung lượng \(c(u,v)\geq0\) trên mỗi cung.

Dung lượng biểu diễn lượng tối đa có thể truyền qua kết nối trong một đơn vị thời gian hoặc theo một đợt vận chuyển.

### 8.2. Điều kiện luồng

Luồng \(f(u,v)\) phải thỏa:

**Giới hạn dung lượng**

\[
0\leq f(u,v)\leq c(u,v).
\]

**Bảo toàn luồng** tại mọi đỉnh trung gian \(v\):

\[
\sum_{u}f(u,v)=\sum_{w}f(v,w).
\]

Tổng lượng vào bằng tổng lượng ra, trừ nguồn và đích.

### 8.3. Ví dụ ứng dụng

Mạng cấp nước có thể được mô hình hóa:

- Đỉnh là bể chứa, trạm bơm và điểm phân phối.
- Cung là đường ống có hướng theo quy ước dòng chảy.
- Dung lượng là lưu lượng tối đa.
- Nguồn là nhà máy hoặc hồ chứa; đích là khu vực tiêu thụ.

Bài toán luồng cực đại tìm lượng nước lớn nhất có thể đưa từ nguồn đến đích mà không vượt dung lượng ống và vẫn bảo toàn luồng ở các nút trung gian.

### 8.4. Dung lượng khác chi phí

Dung lượng là giới hạn trên của lượng đi qua cạnh; chi phí là đại lượng cần tối thiểu hóa hoặc tối đa hóa trong một mục tiêu. Một mạng có thể gắn cả dung lượng và chi phí trên mỗi cung, tạo thành bài toán luồng chi phí cực tiểu.

Không nên dùng trọng số khoảng cách để thay cho dung lượng nếu câu hỏi thực tế là “vận chuyển được tối đa bao nhiêu”.

## 9. Đồ thị theo thời gian

### 9.1. Quan hệ thay đổi theo thời gian

Trong nhiều hệ thống, cạnh không tồn tại liên tục:

- Chuyến bay chỉ hoạt động vào những thời điểm nhất định.
- Kết nối mạng có thể xuất hiện hoặc mất đi.
- Người dùng có thể kết bạn hoặc hủy kết bạn.
- Đường đi có thể đóng theo giờ.

Một **đồ thị động** hoặc đồ thị thời gian mô tả đỉnh, cạnh hoặc trọng số thay đổi theo thời gian.

Có thể viết:

\[
G_t=(V_t,E_t)
\]

hoặc gán thời điểm/ khoảng thời gian tồn tại cho mỗi cạnh.

### 9.2. Đường đi cần xét thời gian

Trong đồ thị tĩnh, nếu có cạnh \(u-v\), ta có thể đi qua cạnh bất cứ lúc nào. Trong đồ thị thời gian, một chuyến đi có thể chỉ khởi hành tại thời điểm \(t\). Đường đi hợp lệ phải bảo đảm thời điểm đến một đỉnh không muộn hơn thời điểm có thể dùng cạnh tiếp theo.

Ví dụ, một tuyến xe buýt rời bến lúc 8:10 không thể được dùng nếu hành khách chỉ đến bến lúc 8:20.

### 9.3. Mở rộng thời gian

Một cách mô hình hóa là tạo các bản sao trạng thái theo thời điểm:

\[
(v,t)
\]

biểu diễn đang ở đỉnh \(v\) tại thời điểm \(t\). Cạnh nối các trạng thái nếu có thể chờ hoặc di chuyển hợp lệ. Cách này gọi là mô hình thời gian mở rộng (time-expanded network).

Mô hình có thể tăng số đỉnh rất nhanh, nên cần chọn độ phân giải thời gian phù hợp với câu hỏi.

## 10. Siêu đồ thị và quan hệ nhiều phía

### 10.1. Giới hạn của cạnh hai đầu

Một cạnh thông thường nối hai đỉnh. Nhưng có quan hệ tự nhiên liên kết đồng thời nhiều đối tượng:

- Một cuộc họp có nhiều người tham dự.
- Một giao dịch có nhiều tài khoản cùng tham gia.
- Một phản ứng hóa học có nhiều chất phản ứng.
- Một bài tập nhóm có nhiều thành viên.

Nếu tạo một cạnh riêng cho mọi cặp đối tượng, ta có thể tạo ra quan hệ giả. Ví dụ, việc A, B, C cùng tham dự một cuộc họp không nhất thiết có nghĩa mọi cặp đều có quan hệ độc lập.

### 10.2. Siêu đồ thị

Siêu đồ thị (hypergraph) mở rộng khái niệm đồ thị bằng cách cho một siêu cạnh nối một tập gồm nhiều đỉnh:

\[
H=(V,\mathcal{E}),\qquad
\mathcal{E}\subseteq\mathcal{P}(V).
\]

Mỗi siêu cạnh có thể chứa hai hoặc nhiều đỉnh.

### 10.3. Khi nào dùng siêu đồ thị?

Nếu quan hệ là một nhóm nhiều đối tượng cùng tham gia và không thể phân rã thành các quan hệ cặp đôi mà vẫn giữ nguyên ý nghĩa, siêu đồ thị phù hợp hơn đồ thị thông thường.

Nếu chỉ cần biểu diễn rằng từng cặp có liên hệ, đồ thị thường có thể đủ. Lựa chọn phụ thuộc vào ý nghĩa của dữ liệu và câu hỏi phân tích.

## 11. Bảng chọn loại đồ thị theo đặc điểm bài toán

| Đặc điểm của quan hệ | Mô hình thường phù hợp | Ví dụ |
|---|---|---|
| Quan hệ hai chiều, không cần chi phí | Đồ thị vô hướng | Bạn bè, kết nối hai chiều |
| Quan hệ một chiều | Đồ thị có hướng | Theo dõi, liên kết trang, phụ thuộc |
| Chỉ cần biết có cạnh hay không | Đồ thị không trọng số | Số bước kết nối |
| Mỗi cạnh có chi phí cộng dồn | Đồ thị có trọng số | Khoảng cách, thời gian |
| Có nhiều kết nối riêng giữa cùng cặp đỉnh | Đa đồ thị | Chuyến bay, tuyến xe |
| Đối tượng chia thành hai loại và cạnh chỉ nối khác loại | Đồ thị hai phía | Nhân viên–nhiệm vụ |
| Quan hệ phân cấp, không có chu trình | Cây hoặc rừng | Thư mục, cây tổ chức |
| Quan hệ phụ thuộc có thứ tự và không có vòng | DAG | Lập lịch, điều kiện tiên quyết |
| Truyền lượng có giới hạn | Mạng luồng | Mạng nước, vận tải |
| Cạnh hoặc trọng số thay đổi theo thời gian | Đồ thị động/thời gian | Lịch vận tải, mạng biến động |
| Một quan hệ liên kết nhiều hơn hai đối tượng | Siêu đồ thị | Cuộc họp, nhóm cộng tác |

Không có một loại đồ thị tốt nhất cho mọi bài toán. Cần chọn mô hình theo ý nghĩa quan hệ và đại lượng cần tính.

## 12. Ví dụ tổng hợp: mạng giao thông

### 12.1. Chọn đỉnh và cạnh

Giả sử cần tìm tuyến đi từ nhà đến trường:

- Đỉnh là giao lộ hoặc điểm dừng.
- Cạnh là đoạn đường hoặc tuyến nối trực tiếp.
- Hướng cạnh phụ thuộc quy định một chiều.
- Trọng số có thể là thời gian, khoảng cách hoặc phí.

Nếu chỉ quan tâm số lần chuyển tuyến, mô hình có thể dùng trọng số bằng 1 cho mỗi chặng chuyển tiếp. Nếu quan tâm thời gian đến nơi, trọng số phải là thời gian di chuyển và có thể cần thêm thời gian chờ.

### 12.2. Minh họa một mạng nhỏ

~~~mermaid
flowchart LR
    A["Nhà"] -->|5 phút| B["Giao lộ B"]
    A -->|3 phút| C["Giao lộ C"]
    C -->|4 phút| B
    B -->|6 phút| D["Trường"]
    C -->|10 phút| D
~~~

Hai đường từ Nhà đến Trường:

- Nhà → B → Trường: \(5+6=11\) phút.
- Nhà → C → Trường: \(3+10=13\) phút.
- Nhà → C → B → Trường: \(3+4+6=13\) phút.

Đường có tổng thời gian nhỏ nhất là Nhà → B → Trường, với 11 phút.

### 12.3. Các yếu tố làm mô hình thay đổi

- Nếu đường B → Trường bị cấm đi ngược, dùng cung có hướng.
- Nếu có hai tuyến khác nhau từ C đến B, dùng đa đồ thị hoặc lưu hai cung có định danh riêng.
- Nếu thời gian thay đổi theo giờ, dùng trọng số phụ thuộc thời gian hoặc đồ thị thời gian.
- Nếu cần tìm tuyến có ít chặng nhất, bỏ trọng số thời gian và dùng số cạnh.
- Nếu cần tối đa lưu lượng xe qua mạng, dùng dung lượng và bài toán luồng.

Một hệ thống giao thông có thể cần nhiều mô hình khác nhau tùy câu hỏi đang giải.

## 13. Ví dụ tổng hợp: lập lịch và phụ thuộc công việc

### 13.1. Mô hình

Giả sử một dự án có các công việc:

- A: phân tích yêu cầu.
- B: thiết kế.
- C: cài đặt.
- D: kiểm thử.
- E: triển khai.

Quan hệ phụ thuộc:

\[
A\rightarrow B,\quad
B\rightarrow C,\quad
C\rightarrow D,\quad
D\rightarrow E.
\]

Đồ thị là DAG. Một thứ tự tô pô là:

\[
A,B,C,D,E.
\]

### 13.2. Nhiều công việc có thể làm song song

Nếu A và B là hai công việc độc lập, cả hai có thể hoàn thành trước C:

\[
A\rightarrow C,\qquad B\rightarrow C.
\]

Thứ tự tô pô có thể là A, B, C hoặc B, A, C. Đồ thị thể hiện ràng buộc thứ tự mà không ép các công việc độc lập phải có một thứ tự duy nhất.

### 13.3. Chu trình phụ thuộc

Nếu mô hình có:

\[
A\rightarrow B,\quad B\rightarrow C,\quad C\rightarrow A,
\]

thì không có công việc nào có thể bắt đầu theo thứ tự thỏa tất cả phụ thuộc. Chu trình này báo hiệu đặc tả có vòng phụ thuộc hoặc cần một quy trình lặp được mô hình hóa rõ hơn.

## 14. Ví dụ tổng hợp: mạng xã hội

### 14.1. Quan hệ bạn bè

Nếu “là bạn” được định nghĩa là quan hệ hai chiều, mô hình là đồ thị vô hướng:

\[
u\sim v\Longleftrightarrow v\sim u.
\]

Ta có thể phân tích thành phần liên thông, bậc của người dùng hoặc đường đi ngắn nhất theo số quan hệ trung gian.

### 14.2. Quan hệ theo dõi

Nếu người dùng A theo dõi B nhưng B không nhất thiết theo dõi A, dùng đồ thị có hướng:

\[
A\rightarrow B.
\]

Bậc vào biểu diễn số tài khoản theo dõi một người; bậc ra biểu diễn số tài khoản mà người đó theo dõi.

### 14.3. Quan hệ có mức độ

Nếu cạnh biểu diễn số lần tương tác, thời gian tương tác hoặc mức độ tương đồng, cần xác định rõ trọng số lớn có ý nghĩa gì. Nếu trọng số là số lần tương tác, trọng số lớn biểu diễn quan hệ mạnh hơn; nếu trọng số là khoảng cách hoặc chi phí, trọng số lớn có thể biểu diễn quan hệ kém thuận lợi hơn.

### 14.4. Không suy diễn quan hệ từ một cạnh

Một cạnh trong mô hình là sự khẳng định rằng quan hệ đã được định nghĩa tồn tại. Nếu hai người cùng tham gia một nhóm, không tự động suy ra họ là bạn bè. Nếu hai máy chủ cùng thuộc một trung tâm dữ liệu, không tự động suy ra chúng có kết nối trực tiếp.

Phải xây dựng cạnh từ dữ liệu hoặc quy tắc nghiệp vụ đã xác định.

## 15. Biểu diễn đồ thị trong chương trình

### 15.1. Danh sách kề

Danh sách kề lưu các đỉnh có cạnh đi ra từ mỗi đỉnh. Với đồ thị có hướng:

~~~python
graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": []
}
~~~

Ý nghĩa: có cung A → B, A → C, B → D và C → D.

Danh sách kề thường phù hợp với đồ thị thưa, vì bộ nhớ tỷ lệ với số đỉnh và số cạnh:

\[
O(|V|+|E|).
\]

### 15.2. Ma trận kề

Ma trận kề \(A\) có:

\[
A_{ij}=
\begin{cases}
1,&\text{nếu có cạnh }v_i\rightarrow v_j,\\
0,&\text{nếu không có cạnh.}
\end{cases}
\]

Với đồ thị có trọng số, ô có thể lưu trọng số thay cho 1; cần một giá trị riêng để biểu diễn không có cạnh.

Ma trận kề dùng:

\[
O(|V|^2)
\]

bộ nhớ, nhưng kiểm tra một cạnh cụ thể trong thời gian \(O(1)\).

### 15.3. Danh sách cạnh

Danh sách cạnh lưu từng kết nối:

~~~python
edges = [
    ("A", "B", 5),
    ("A", "C", 3),
    ("C", "B", 4),
    ("B", "D", 6)
]
~~~

Mỗi bộ ba có thể biểu diễn đỉnh đầu, đỉnh cuối và trọng số. Danh sách cạnh phù hợp khi cần duyệt toàn bộ cạnh, sắp xếp cạnh hoặc dùng thuật toán như Kruskal.

### 15.4. Chọn cấu trúc dữ liệu

| Cấu trúc | Bộ nhớ | Thuận lợi | Hạn chế |
|---|---:|---|---|
| Danh sách kề | \(O(V+E)\) | Duyệt láng giềng hiệu quả trên đồ thị thưa | Kiểm tra một cạnh có thể cần tìm trong danh sách |
| Ma trận kề | \(O(V^2)\) | Kiểm tra cạnh nhanh | Tốn bộ nhớ khi đồ thị thưa |
| Danh sách cạnh | \(O(E)\) ngoài bảng ánh xạ đỉnh | Duyệt hoặc sắp xếp cạnh thuận tiện | Tìm láng giềng của một đỉnh có thể chậm |

Nếu có cạnh song song, cấu trúc dữ liệu phải giữ được từng cạnh riêng khi chúng mang thông tin khác nhau.

## 16. Quy trình kiểm tra mô hình đồ thị

Sau khi dựng đồ thị, hãy kiểm tra:

1. **Đỉnh có đúng đối tượng không?** Có bỏ sót thực thể cần thiết hoặc gộp nhầm hai thực thể khác nhau không?
2. **Cạnh có đúng ý nghĩa không?** Mỗi cạnh có phản ánh một quan hệ thực sự theo định nghĩa không?
3. **Hướng cạnh có đúng không?** Quan hệ có đối xứng không; nếu không, chiều cung đã đúng chưa?
4. **Trọng số có đúng đơn vị không?** Phút, kilômét, chi phí, dung lượng và xác suất không thể thay thế nhau.
5. **Có cần cạnh song song hoặc khuyên không?** Nhiều kết nối riêng có bị gộp mất không?
6. **Có ràng buộc cấu trúc không?** Hệ thống có phải DAG, cây, đồ thị hai phía hay mạng luồng không?
7. **Thời gian có quan trọng không?** Cạnh có thể xuất hiện hoặc biến mất theo lịch không?
8. **Câu hỏi cần giải có khớp mô hình không?** Tìm đường, ghép cặp, lập lịch và tối đa luồng là các mục tiêu khác nhau.
9. **Kiểm tra ví dụ nhỏ:** dựng một trường hợp có thể tự liệt kê đáp án để so sánh với kết quả thuật toán.
10. **Kiểm tra trường hợp biên:** đồ thị rỗng, đỉnh cô lập, cạnh song song, chu trình, trọng số bằng 0 hoặc dữ liệu thiếu.

Một mô hình nên được kiểm tra bằng các trường hợp có thể giải thủ công trước khi áp dụng cho dữ liệu lớn.

## 17. Chọn thuật toán theo loại đồ thị và mục tiêu

| Mục tiêu | Mô hình thường dùng | Thuật toán tiêu biểu |
|---|---|---|
| Kiểm tra có đường đi hay không | Có hướng hoặc vô hướng | DFS, BFS |
| Đường đi ít cạnh nhất | Đồ thị không trọng số | BFS |
| Đường đi tổng trọng số nhỏ nhất, trọng số không âm | Đồ thị có trọng số | Dijkstra |
| Đường đi có cạnh âm | Đồ thị có trọng số có hướng | Bellman–Ford |
| Thành phần liên thông | Đồ thị vô hướng | DFS, BFS, Union-Find |
| Thành phần liên thông mạnh | Đồ thị có hướng | Kosaraju, Tarjan |
| Thứ tự công việc | DAG | Kahn, DFS tô pô |
| Cây khung nhỏ nhất | Đồ thị vô hướng có trọng số | Kruskal, Prim |
| Ghép cặp tối đa | Đồ thị hai phía | Hopcroft–Karp hoặc thuật toán matching |
| Luồng cực đại | Mạng luồng có dung lượng | Ford–Fulkerson, Edmonds–Karp, Dinic |

Thuật toán chỉ đúng khi các giả định của nó khớp mô hình. Chẳng hạn, dùng Dijkstra cho đồ thị có cạnh âm có thể cho kết quả sai; dùng BFS để tối ưu tổng thời gian khi các cạnh có thời gian khác nhau cũng không phù hợp.

## 18. Những lỗi mô hình hóa thường gặp

- **Chọn đỉnh quá thô:** gộp nhiều thực thể có hành vi khác nhau thành một nút.
- **Chọn đỉnh quá chi tiết:** đưa mọi thuộc tính vào thành nút riêng dù chúng không tham gia quan hệ cần phân tích.
- **Mặc định mọi cạnh đều hai chiều:** làm mất hướng của phụ thuộc, theo dõi hoặc đường một chiều.
- **Dùng trọng số không đúng mục tiêu:** dùng khoảng cách khi bài toán cần dung lượng hoặc số lần chuyển tiếp.
- **Gộp cạnh song song:** làm mất các tuyến hoặc giao dịch riêng biệt.
- **Ép mọi hệ thống thành cây:** quan hệ nhiều cha hoặc nhiều đường liên hệ có thể cần DAG hay đồ thị tổng quát.
- **Giả định DAG khi chưa kiểm tra chu trình:** có thể khiến bài toán lập lịch không có nghiệm.
- **Bỏ qua thời gian:** cạnh có lịch hoạt động không thể luôn được xem là tồn tại.
- **Nhầm quan hệ nhóm với quan hệ cặp đôi:** một nhóm nhiều người có thể cần siêu cạnh thay vì tạo mọi cạnh đôi.
- **Không định nghĩa trọng số:** con số trên cạnh không có ý nghĩa nếu chưa nêu đơn vị và cách cộng hoặc so sánh.
- **Chọn thuật toán không đúng giả định:** cấu trúc đồ thị và dấu trọng số quyết định thuật toán phù hợp.
- **Không kiểm tra trường hợp biên:** mô hình có thể đúng với ví dụ thông thường nhưng sai khi có đỉnh cô lập hoặc dữ liệu rỗng.

## 19. Tự kiểm tra

1. Trong mô hình đồ thị, đỉnh và cạnh thường biểu diễn điều gì?
2. Khi nào nên dùng đồ thị vô hướng?
3. Khi nào quan hệ cần được biểu diễn bằng cung có hướng?
4. Phân biệt đồ thị có trọng số và không trọng số.
5. Khi nào đa đồ thị phù hợp hơn đơn đồ thị?
6. Điều kiện để một đồ thị là hai phía là gì?
7. Vì sao bài toán điều kiện tiên quyết thường được mô hình hóa bằng DAG?
8. Cây khác đồ thị tổng quát ở những tính chất cấu trúc nào?
9. Dung lượng trong mạng luồng biểu diễn điều gì?
10. Khi nào cần dùng đồ thị thời gian hoặc siêu đồ thị?
11. Vì sao BFS không phải lựa chọn chung cho mọi bài toán đường đi?
12. Nêu ít nhất bốn bước kiểm tra một mô hình đồ thị.

**Gợi ý trả lời:**

1. Đỉnh biểu diễn thực thể; cạnh biểu diễn quan hệ hoặc kết nối trực tiếp.
2. Khi quan hệ có tính hai chiều và hướng không ảnh hưởng đến ý nghĩa.
3. Khi quan hệ bất đối xứng, có chiều di chuyển hoặc thứ tự phụ thuộc.
4. Đồ thị không trọng số chỉ ghi nhận kết nối; đồ thị có trọng số gắn đại lượng lên cạnh.
5. Khi có nhiều kết nối riêng cùng nối một cặp đỉnh.
6. Tập đỉnh chia thành hai phía rời nhau và mọi cạnh nối hai phía khác nhau.
7. Cung biểu diễn quan hệ phải hoàn thành trước; DAG bảo đảm không có chu trình phụ thuộc.
8. Cây liên thông và không có chu trình; giữa hai đỉnh bất kỳ có đúng một đường đi đơn.
9. Lượng tối đa có thể truyền qua một cung.
10. Đồ thị thời gian dùng khi cạnh hoặc trọng số thay đổi theo thời gian; siêu đồ thị dùng khi một quan hệ liên kết đồng thời nhiều hơn hai đối tượng.
11. BFS tối ưu số cạnh trong đồ thị không trọng số; nó không tối ưu tổng trọng số khác nhau.
12. Kiểm tra đỉnh, cạnh, hướng, trọng số/đơn vị, cạnh song song, ràng buộc cấu trúc, thời gian và các trường hợp biên.

## 20. Kết nối với các chủ đề tiếp theo

Mô hình đồ thị là bước chuyển từ mô tả thực tế sang cấu trúc toán học. Đỉnh đại diện cho thực thể; cạnh đại diện cho quan hệ. Hướng, trọng số, cạnh song song, phân hoạch hai phía, cấu trúc cây, tính không chu trình, dung lượng và yếu tố thời gian quyết định loại đồ thị phù hợp.

Sau khi chọn mô hình, ta mới chọn thuật toán tương ứng: tìm kiếm, đường đi ngắn nhất, thành phần liên thông, thứ tự tô pô, cây khung, ghép cặp hoặc luồng cực đại. Luôn kiểm tra ý nghĩa từng cạnh, giả định của mô hình và điều kiện của thuật toán bằng các ví dụ nhỏ trước khi xử lý hệ thống lớn.
