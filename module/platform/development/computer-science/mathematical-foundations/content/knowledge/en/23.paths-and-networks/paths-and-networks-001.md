# Đường đi ngắn nhất và các giả thiết về trọng số

## 1. “Ngắn nhất” nghĩa là tối thiểu hóa đại lượng nào?

Trong một mạng, một tuyến có thể tốt vì đi qua ít liên kết, có tổng khoảng cách nhỏ, mất ít thời gian hoặc tốn ít chi phí. Những tiêu chí đó không tự đồng nhất.

Ví dụ, một tuyến đi qua một cạnh có chi phí 10, còn một tuyến khác qua hai cạnh có chi phí 1 và 1. Tuyến thứ nhất ít cạnh hơn, nhưng tuyến thứ hai có tổng chi phí nhỏ hơn.

Trước khi tìm đường đi ngắn nhất, cần xác định:

- Đồ thị có hướng hay vô hướng?
- Trọng số của cạnh biểu diễn gì và có cộng được qua các cạnh không?
- Có cạnh âm, cạnh trọng số 0 hoặc chu trình âm không?
- Đang tìm từ một nguồn, giữa một cặp đỉnh hay giữa mọi cặp?

Trong chương **Đường đi và mạng**, bài học này xây dựng mô hình toán học và phân tích các giả thiết quyết định bài toán có nghiệm hữu hạn hay không. Đây cũng là bước lựa chọn điều kiện đúng cho thuật toán, gắn với lập luận về tính đúng đắn trong nền tảng khoa học máy tính.

## 2. Mô hình đồ thị có trọng số cộng dồn

Cho đồ thị hữu hạn \(G=(V,E)\), với trọng số:

\[
w:E\longrightarrow\mathbb R.
\]

Một tuyến từ \(s\) đến \(t\) là dãy cạnh liên tiếp, theo đúng chiều nếu đồ thị có hướng:

\[
P=(v_0=s,v_1,\ldots,v_k=t).
\]

Tổng trọng số là:

\[
\boxed{w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).}
\]

Trong bài, mô hình tối ưu mặc định cho phép tuyến lặp đỉnh và lặp cạnh, tức xét các bước đi. Ta sẽ giải thích khi nào có thể chọn một đường đi đơn, không lặp đỉnh, mà vẫn đạt tối ưu.

Nếu đồ thị có cạnh song song, một tuyến phải chỉ rõ cạnh nào được dùng giữa hai đỉnh, vì các cạnh đó có thể có trọng số khác nhau.

### Hai cách đo khác nhau

- **Độ dài theo số cạnh:** bằng \(k\).
- **Chi phí theo trọng số:** bằng \(w(P)\).

Nếu mỗi cạnh có cùng trọng số dương \(c\), chi phí bằng \(ck\), nên tối thiểu số cạnh cũng tối thiểu tổng trọng số. Khi trọng số khác nhau, kết luận đó không còn đúng.

## 3. Định nghĩa khoảng cách và ba loại kết quả

Đặt:

\[
\boxed{d(s,t)=\inf\{w(P):P\text{ là tuyến từ }s\text{ đến }t\}.}
\]

Dùng cận dưới đúng, ký hiệu \(\inf\), giúp mô tả cả những trường hợp không có giá trị nhỏ nhất hữu hạn.

Có ba tình huống:

| Tình huống | Giá trị khoảng cách | Ý nghĩa |
|---|---|---|
| Không có tuyến từ \(s\) đến \(t\) | \(+\infty\) | Không thể đến đích |
| Có một chi phí nhỏ nhất hữu hạn | Một số thực | Có tuyến tối ưu hữu hạn |
| Chi phí giảm được không giới hạn | \(-\infty\) | Không có tuyến có chi phí nhỏ nhất |

Trong đồ thị hữu hạn với trọng số thực cố định, nếu có tuyến và không có chu trình âm ảnh hưởng đến cặp \((s,t)\), khoảng cách hữu hạn sẽ được đạt bởi một đường đi đơn. Ta sẽ chứng minh ý này bên dưới.

Nếu không có chu trình âm ảnh hưởng đến việc quay về \(s\), đường rỗng từ \(s\) đến chính nó có chi phí 0, nên \(d(s,s)=0\).

## 4. Trọng số không âm: có thể loại các đoạn đi vòng

Giả sử mọi cạnh có trọng số không âm. Nếu một tuyến lặp đỉnh \(v\), đoạn giữa hai lần xuất hiện của \(v\) là một bước đi khép kín có chi phí không âm.

Bỏ đoạn ấy đi:

- Điểm đầu và điểm cuối của tuyến không đổi.
- Tuyến vẫn hợp lệ.
- Tổng chi phí không tăng.

Lặp lại sẽ thu được một đường đi đơn. Vì một đồ thị hữu hạn chỉ có hữu hạn đường đi đơn giữa hai đỉnh, nếu đích đến được thì có một đường đơn đạt chi phí nhỏ nhất.

Vì vậy, với trọng số không âm:

\[
\boxed{\text{Nếu }t\text{ đến được từ }s,
\text{ tồn tại đường đi đơn ngắn nhất}.}
\]

Đường đơn từ hai đỉnh khác nhau có nhiều nhất \(|V|-1\) cạnh.

### Không âm không có nghĩa dương

Các cạnh trọng số 0 vẫn hợp lệ trong mô hình này. Tuy nhiên, chúng có thể tạo nhiều tuyến tối ưu cùng chi phí.

Nếu một chu trình có tổng trọng số 0, có thể đi quanh nó nhiều lần mà không đổi chi phí. Số bước đi tối ưu có thể vô hạn, dù giá trị khoảng cách vẫn hữu hạn và có đường đi đơn tối ưu.

## 5. Cạnh âm chưa đồng nghĩa bài toán vô nghiệm hữu hạn

Một cạnh âm có thể biểu diễn chi phí được hoàn lại, lợi ích sau khi đổi dấu hoặc một đại lượng đã biến đổi. Sự có mặt của cạnh âm không tự làm mất nghiệm ngắn nhất.

Ví dụ đồ thị có hướng:

\[
S\to A:4,\qquad A\to B:-3,\qquad S\to B:5.
\]

Không có chu trình. Đường \(S\to A\to B\) có chi phí:

\[
4+(-3)=1,
\]

nhỏ hơn cạnh trực tiếp chi phí 5. Khoảng cách \(d(S,B)=1\) vẫn hữu hạn.

Một đồ thị có hướng không chu trình có thể chứa trọng số âm mà không thể đi vòng để giảm chi phí vô hạn. Điều cần phân biệt là **cạnh âm** và **chu trình âm**.

## 6. Chu trình âm và điều kiện ảnh hưởng đến đích

Một chu trình có hướng âm là chu trình đi đúng chiều có tổng trọng số nhỏ hơn 0. Giả sử chu trình \(C\) có:

\[
w(C)=-a<0.
\]

Nếu có thể:

1. Đi từ \(s\) đến một đỉnh của \(C\).
2. Đi quanh \(C\) tùy ý nhiều lần.
3. Từ \(C\) tiếp tục đi đến \(t\).

thì với một chi phí cố định \(b\) cho phần vào và ra, ta có các tuyến chi phí:

\[
b-ka\qquad(k=0,1,2,\ldots).
\]

Khi \(k\) tăng, chi phí giảm không giới hạn. Do đó:

\[
\boxed{d(s,t)=-\infty.}
\]

Không có một tuyến “tốt nhất cuối cùng”; sau bất kỳ tuyến nào còn có thể đi thêm một vòng để giảm chi phí.

### Phải kiểm tra cả khả năng đi từ chu trình đến đích

Một chu trình âm ở nơi khác trong đồ thị chưa chắc ảnh hưởng đến cặp đang hỏi.

Ví dụ:

\[
S\to T:3,\qquad S\to A:1,
\]

\[
A\to B:-2,\qquad B\to A:1.
\]

Chu trình \(A\to B\to A\) có chi phí \(-1\) và đến được từ \(S\). Nhưng giả sử không có đường từ \(A,B\) đến \(T\). Khi đó nó không thể được đưa vào một tuyến kết thúc ở \(T\), nên \(d(S,T)=3\).

Một số đỉnh có thể có khoảng cách \(-\infty\), trong khi những đỉnh khác từ cùng nguồn vẫn có khoảng cách hữu hạn hoặc không đến được. Kết luận cần gắn với phạm vi truy vấn.

## 7. Khi không có chu trình âm liên quan, đường đơn vẫn đủ

Giả sử \(t\) đến được từ \(s\), và không có chu trình âm nào vừa đến được từ \(s\) vừa có thể đi tiếp đến \(t\).

Mọi đoạn khép kín nằm trên một tuyến \(s\)-\(t\) đều có tổng chi phí không âm: nếu nó có tổng âm, có thể phân rã nó thành các chu trình và ít nhất một chu trình sẽ âm, trái giả thiết.

Vì vậy, có thể xóa các đoạn lặp khỏi một tuyến mà không tăng chi phí. Cuối cùng còn một đường đi đơn từ \(s\) đến \(t\).

Do số đường đi đơn hữu hạn, có đường đạt giá trị nhỏ nhất. Như vậy, trong mô hình hữu hạn:

- Không đến được: khoảng cách \(+\infty\).
- Có chu trình âm đi vào được từ nguồn và đi ra được đến đích: khoảng cách \(-\infty\).
- Còn lại, nếu đến được: có khoảng cách hữu hạn đạt bởi đường đơn.

Đây là cơ sở cho việc nhiều thuật toán chỉ cần xét các tuyến tối ưu có không quá \(|V|-1\) cạnh khi không có ảnh hưởng của chu trình âm.

## 8. Lưu ý đặc biệt với cạnh âm vô hướng

Một cạnh vô hướng trọng số âm \(w(u,v)<0\) có thể được đi từ \(u\) đến \(v\) rồi quay lại. Bước đi khép kín đó có chi phí:

\[
2w(u,v)<0.
\]

Lặp đoạn đi–về làm chi phí giảm không giới hạn. Vì vậy, trong một thành phần vô hướng chứa cạnh âm, các cặp đỉnh có thể đi qua cạnh đó rồi tiếp tục đến đích sẽ không có khoảng cách hữu hạn khi cho phép lặp cạnh.

Đoạn đi–về này không phải chu trình đơn theo định nghĩa đồ thị vô hướng đơn, vì nó dùng cùng cạnh hai lần. Nhưng đối với mô hình tối ưu trên mọi bước đi, nó đã đủ gây vấn đề.

Nếu đề bắt buộc tuyến không lặp đỉnh, tập phương án khác đi: số đường đơn hữu hạn nên vẫn có đường đơn ít chi phí nhất nếu đích đến được. Không được tự chuyển giữa hai mô hình mà giữ nguyên mọi kết luận thuật toán.

## 9. Tính tối ưu của các đoạn con

Giả sử một tuyến ngắn nhất hữu hạn \(P\) từ \(s\) đến \(t\) đi qua \(u\) rồi đến \(v\). Đoạn của \(P\) từ \(u\) đến \(v\) cũng phải tối ưu giữa hai đỉnh ấy.

Nếu có một tuyến khác từ \(u\) đến \(v\) chi phí nhỏ hơn, thay đoạn cũ bằng đoạn mới sẽ tạo tuyến \(s\)-\(t\) có chi phí nhỏ hơn \(P\), mâu thuẫn.

Lập luận dựa trên:

- Chi phí là tổng trọng số các cạnh.
- Mọi đoạn thay thế hợp lệ đều được phép ghép vào tuyến.
- Bài toán đang xét mô hình tuyến cho phép lặp, với giá trị tối ưu hữu hạn.

Nếu có thêm ràng buộc phụ thuộc lịch sử, chẳng hạn không được ghé quá một số địa điểm nhất định hoặc phải giữ trạng thái tài nguyên, chỉ biết đỉnh hiện tại có thể không đủ làm trạng thái thuật toán. Cần đưa ràng buộc ấy vào mô hình.

## 10. Phép nới lỏng và nhãn khoảng cách tạm thời

Nhiều thuật toán giữ nhãn \(D[v]\), là chi phí tốt nhất đã biết từ nguồn đến \(v\). Khởi tạo:

\[
D[s]=0,\qquad D[v]=+\infty\quad(v\ne s).
\]

Với cạnh \(u\to v\), thực hiện **nới lỏng**:

\[
\boxed{D[v]\leftarrow\min(D[v],D[u]+w(u,v)).}
\]

Nếu đã biết một tuyến đến \(u\), nối thêm cạnh tạo một tuyến ứng viên đến \(v\). Nhãn hữu hạn vì vậy biểu diễn chi phí của một tuyến thực sự, không phải một ước lượng tùy ý thấp hơn chi phí có thể đạt được.

Các thuật toán khác nhau chủ yếu ở thứ tự và số lần nới lỏng, cùng lập luận cho biết khi nào có thể chốt một nhãn là khoảng cách tối ưu.

Trong chương trình, phải kiểm tra \(D[u]\) hữu hạn trước khi cộng. Nếu dùng một số nguyên lớn làm ký hiệu vô cực rồi vẫn cộng, phép tính có thể tràn hoặc tạo một giá trị giả được hiểu nhầm là tuyến có thật.

## 11. Giả thiết quyết định cách xử lý

| Loại trọng số hoặc cấu trúc | Cách xử lý điển hình | Điều kiện chính |
|---|---|---|
| Mọi cạnh có cùng chi phí dương, hoặc không trọng số | Duyệt theo chiều rộng, BFS | Tối thiểu số cạnh tương đương tối thiểu chi phí |
| Trọng số chỉ là 0 hoặc 1 | BFS 0–1 | Khai thác hai mức trọng số bằng hàng đợi hai đầu |
| Trọng số không âm | Dijkstra | Nhãn nhỏ nhất được chốt dựa trên tính không âm |
| Đồ thị có hướng không chu trình | Nới lỏng theo thứ tự tôpô | Cho phép cạnh âm vì không có chu trình có hướng |
| Có cạnh âm trong đồ thị tổng quát | Bellman–Ford và kiểm tra chu trình âm | Có thể phát hiện ảnh hưởng của chu trình âm từ nguồn |

Với danh sách kề:

- BFS, BFS 0–1 và xử lý DAG có thể dùng \(O(|V|+|E|)\) bước.
- Dijkstra với hàng đợi ưu tiên dạng heap có giới hạn thông dụng \(O((|V|+|E|)\log|V|)\).
- Bellman–Ford có giới hạn \(O(|V||E|)\).

Đây là các giới hạn theo số phép toán ở mô hình cài đặt tương ứng. Kiểu số, cách biểu diễn đồ thị và cách hiện thực hàng đợi cũng ảnh hưởng chi phí thực tế.

### Vì sao không dùng BFS cho trọng số tùy ý?

BFS ưu tiên số cạnh. Với \(S\to T\) trọng số 10 và \(S\to A\to T\) có trọng số 1, 1, BFS thấy tuyến một cạnh trước nhưng tuyến tối ưu có hai cạnh, tổng bằng 2.

### Vì sao “không có chu trình âm” chưa đủ cho Dijkstra?

Xét:

\[
S\to A:2,\quad S\to B:5,\quad B\to A:-4.
\]

Đồ thị không có chu trình, nhưng khoảng cách đúng đến \(A\) là \(5-4=1\). Quy tắc chốt đỉnh có nhãn nhỏ nhất sẽ chốt \(A\) ở nhãn 2 trước khi xử lý \(B\), làm hỏng lập luận chốt nhãn của Dijkstra.

Cạnh âm có thể làm một tuyến đi qua đỉnh đang có nhãn lớn trở nên rẻ hơn về sau. Tính không âm mới loại trừ tình huống đó trong chứng minh của Dijkstra.

## 12. Các phép đổi trọng số có thể đổi nghiệm

### Nhân với một hằng số dương

Nếu thay mọi trọng số bằng:

\[
w'(e)=c\,w(e),\qquad c>0,
\]

thì chi phí mọi tuyến đều nhân với \(c\). Thứ tự so sánh được giữ nguyên, nên các tuyến tối ưu không đổi.

Đây là phép đổi đơn vị đồng đều, chẳng hạn từ một đơn vị độ dài sang đơn vị nhỏ hơn.

### Cộng cùng một hằng số vào mọi cạnh

Nếu:

\[
w'(e)=w(e)+b,
\]

thì tuyến có \(k\) cạnh đổi chi phí thành:

\[
w'(P)=w(P)+bk.
\]

Các tuyến có số cạnh khác nhau bị cộng lượng khác nhau, nên thứ tự tối ưu có thể đổi.

Ví dụ, một cạnh trực tiếp có chi phí 4; tuyến hai cạnh có chi phí \(1+1=2\), nên ban đầu tuyến hai cạnh tốt hơn. Cộng 3 vào mỗi cạnh cho:

- Tuyến trực tiếp: \(4+3=7\).
- Tuyến hai cạnh: \((1+3)+(1+3)=8\).

Tuyến trực tiếp trở thành tốt hơn. Vì vậy không thể sửa cạnh âm bằng cách tùy ý cộng một số đủ lớn vào mọi trọng số rồi mong giữ nguyên đường ngắn nhất.

## 13. Khoảng cách hữu hạn chưa chắc có tuyến tối ưu duy nhất

Giả sử:

\[
S\to A:1,\quad A\to T:2,
\]

\[
S\to B:2,\quad B\to T:1.
\]

Hai tuyến \(S\to A\to T\) và \(S\to B\to T\) đều có chi phí 3. Khoảng cách \(d(S,T)=3\) là một giá trị xác định, nhưng có hai đường tối ưu.

Cần phân biệt yêu cầu đầu ra:

- Chỉ trả về giá trị khoảng cách.
- Trả về một tuyến tối ưu.
- Liệt kê hoặc đếm mọi tuyến tối ưu.

Yêu cầu cuối có thể khó hơn và cần thêm quy ước, nhất là khi tồn tại chu trình trọng số 0 tạo vô hạn bước đi tối ưu.

Trong đồ thị có hướng, khoảng cách cũng không nhất thiết đối xứng: có thể đi từ \(u\) đến \(v\) mà không đi ngược lại được, hoặc chi phí hai chiều khác nhau.

## 14. Trọng số và tính toán chính xác

Mô hình toán học dùng số thực, nhưng chương trình dùng một cách biểu diễn hữu hạn. Các vấn đề cần gắn với dữ liệu cụ thể:

- Tổng nhiều cạnh có thể vượt phạm vi kiểu số dù từng cạnh riêng lẻ vẫn nằm trong phạm vi.
- Một số thập phân không được biểu diễn chính xác bằng số thực nhị phân, nên so sánh hai tổng có thể chịu sai số.
- Giá trị ký hiệu vô cực không được dùng như một chi phí hữu hạn thông thường.

Nếu dữ liệu là số nguyên theo một đơn vị nhỏ nhất đã xác định, có thể tính trên đơn vị nguyên đó và dùng kiểu đủ lớn. Nếu dùng số thực, tiêu chí so sánh cần phù hợp độ chính xác mà bài toán yêu cầu.

Ngoài ra, “thời gian đi qua cạnh” có thể thay đổi theo thời điểm khởi hành. Khi ấy một trọng số cố định cho mỗi cạnh có thể chưa đủ mô tả bài toán. Mô hình tổng trọng số trong bài giả sử trọng số đã cố định và đóng góp của cạnh không phụ thuộc lịch sử tuyến.

## 15. Quy trình xác định bài toán trước khi giải

1. Công bố ý nghĩa và đơn vị của trọng số.
2. Xác định chiều cạnh và tính hợp lệ của từng bước di chuyển.
3. Nêu rõ có cho phép lặp đỉnh, lặp cạnh hay không.
4. Kiểm tra có cạnh âm, cạnh 0 hoặc cấu trúc DAG không.
5. Nếu có chu trình âm, xác định phạm vi các đỉnh chịu ảnh hưởng từ nguồn và đến đích.
6. Chọn cách xử lý thỏa đúng giả thiết.
7. Xác định cần khoảng cách, một tuyến hay mọi tuyến tối ưu.
8. Chọn cách biểu diễn số tránh làm sai các phép so sánh chi phí.

Bước mô hình hóa này giúp phân biệt một thuật toán chạy đúng trên dữ liệu với một thuật toán chỉ có vẻ phù hợp tên bài toán.

## 16. Bài tập tự kiểm tra

### Bài 1 — Số cạnh hay chi phí?

Có cạnh trực tiếp \(S\to T\) chi phí 7 và tuyến \(S\to A\to T\) chi phí 2, 2. Tuyến nào ít cạnh nhất, tuyến nào ít chi phí nhất?

**Lời giải.** Cạnh trực tiếp có ít cạnh nhất. Tuyến qua \(A\) có tổng chi phí 4, nhỏ hơn 7, nên ít chi phí nhất.

### Bài 2 — Cạnh âm trong DAG

Đồ thị có hướng không chu trình có một cạnh âm. Có thể vẫn tồn tại đường ngắn nhất hữu hạn không?

**Lời giải.** Có. Không có chu trình có hướng để lặp giảm chi phí. Với cặp đỉnh đến được, có hữu hạn đường đi và có một giá trị nhỏ nhất.

### Bài 3 — Chu trình âm ngoài phạm vi đích

Nguồn đến được một chu trình âm, nhưng từ chu trình không thể đi đến \(T\). Có bắt buộc \(d(S,T)=-\infty\) không?

**Lời giải.** Không. Chu trình âm chỉ ảnh hưởng đích có thể đến được từ nó, đồng thời bản thân chu trình phải đến được từ nguồn.

### Bài 4 — Trọng số 0

Dijkstra có yêu cầu mọi trọng số phải dương nghiêm ngặt không?

**Lời giải.** Không. Điều kiện thông thường là không âm, nên trọng số 0 được phép. Tuy nhiên, có thể tồn tại nhiều tuyến tối ưu cùng chi phí.

### Bài 5 — Cộng hằng số

Vì sao cộng 10 vào mọi trọng số không phải cách tổng quát để loại cạnh âm mà giữ đường tối ưu?

**Lời giải.** Tuyến có \(k\) cạnh bị cộng thêm \(10k\). Các tuyến có số cạnh khác nhau bị thay đổi chi phí khác nhau, nên thứ tự tối ưu có thể bị đảo.

Đường đi ngắn nhất là bài toán tối ưu trên một mô hình chi phí cụ thể. Dấu trọng số, chu trình âm, chiều cạnh và quy tắc lặp quyết định cả sự tồn tại của nghiệm hữu hạn lẫn tính đúng đắn của cách tính được chọn.