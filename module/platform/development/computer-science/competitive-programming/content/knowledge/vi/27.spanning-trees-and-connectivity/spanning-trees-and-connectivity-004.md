# Chứng minh tính đúng bằng tính chất lát cắt và chu trình

Một thuật toán dựng được cây khung chưa chắc dựng được cây khung nhỏ nhất. Để chứng minh lựa chọn tham lam đúng, cần chỉ ra vì sao một cạnh được thêm hoặc bị bỏ không làm mất mọi phương án tối ưu.

Hai công cụ cơ bản là:

- **Lát cắt:** chia tập đỉnh thành hai phía và xét các cạnh nối qua hai phía. Cạnh nhẹ nhất có thể là một lựa chọn an toàn, với điều kiện phù hợp với những cạnh đã chọn.
- **Chu trình:** thêm một cạnh vào cây tạo một chu trình. Bỏ một cạnh trên chu trình khôi phục cây, cho phép so sánh hai phương án bằng một lần đổi cạnh.

Các phát biểu phải giữ đúng lượng từ và dấu so sánh. “Có một MST chứa cạnh này” khác “mọi MST đều chứa cạnh này”. Một cạnh đồng hạng nặng nhất trên chu trình có thể được bỏ trong một MST nhưng vẫn xuất hiện trong một MST khác.

Bài học xây dựng hai tính chất bằng phép đổi cạnh, áp dụng vào Kruskal và Prim, rồi đưa ra một bộ kiểm tra cây khung cho trước. Bộ kiểm tra không dựng lại MST bằng cách khác: nó tìm xem có cạnh ngoài cây nào thay được một cạnh nặng hơn trong cây hay không.

## 1. Phạm vi bài toán và những điều phải chứng minh

Xét đồ thị vô hướng hữu hạn G=(V,E), có trọng số w(e). Khi nói tới một MST trên toàn đồ thị, giả sử đồ thị liên thông. Trọng số có thể âm, bằng 0 hoặc dương.

Một cây khung T chứa mọi đỉnh, liên thông và không có chu trình. Nếu có n đỉnh thì T có n-1 cạnh. MST là cây khung làm nhỏ nhất tổng:

\[
w(T)=\sum_{e\in T}w(e).
\]

Với n=1, cây rỗng có tổng 0. Nếu đồ thị không liên thông thì không có cây khung trên toàn bộ tập đỉnh; có thể xét riêng rừng khung nhỏ nhất nếu đề yêu cầu.

### Tính hợp lệ và tính tối ưu là hai bước riêng

Một lời giải cần phân biệt:

1. Các cạnh được chọn có thật sự tạo thành cây khung không?
2. Có cây khung nào có tổng nhỏ hơn không?

DSU có thể giúp kiểm tra chu trình và liên thông. Nhưng chỉ biết DSU còn một tập không chứng minh trọng số tối ưu. Một cây nối được mọi đỉnh vẫn có thể đắt hơn một cây khác.

Tương tự, chứng minh mỗi cạnh được chọn đều “khá rẻ” chưa đủ. Phải gắn sự rẻ đó với một lát cắt cụ thể, một bất biến về các cạnh đã chọn hoặc một phép thay thế chính xác.

### Hai sự kiện về cây dùng xuyên suốt

- Bỏ một cạnh khỏi cây làm cây tách thành đúng hai thành phần.
- Thêm một cạnh nối hai đỉnh khác nhau vào cây tạo đúng một chu trình: cạnh mới cộng đường duy nhất giữa hai đầu trong cây.

Bỏ một cạnh bất kỳ trên chu trình vừa tạo sẽ lại được một cây khung. Đây là cơ chế của phép đổi cạnh, không cần xét mọi tập con cạnh.

## 2. Lát cắt là một phân hoạch của tập đỉnh

Chọn một tập S không rỗng và không bằng toàn bộ V. Lát cắt là cặp:

\[
(S,V\setminus S).
\]

Một cạnh u-v vượt lát cắt nếu đúng một đầu nằm trong S. Tập các cạnh như vậy có thể ký hiệu delta(S).

Một cạnh nằm hoàn toàn trong S hoặc hoàn toàn ngoài S không vượt lát cắt đó. Từ “cắt” ở đây mô tả cách chia đỉnh, không nhất thiết là thao tác xóa một cạnh.

### Mọi cây khung phải đi qua một lát cắt không tầm thường

Nếu cây không có cạnh vượt lát cắt, không có đường nối một đỉnh trong S tới một đỉnh ngoài S. Cây sẽ không liên thông.

Mệnh đề này không nói cây phải chọn đúng một cạnh qua mọi lát cắt. Có cây dùng nhiều cạnh qua cùng một lát cắt. Chỉ cần biết có ít nhất một cạnh để phép đổi phía sau có đối tượng thay thế.

### Cạnh nhẹ của lát cắt

Gọi e là một cạnh nhẹ nhất vượt lát cắt:

\[
w(e)\le w(f)\quad\text{với mọi }f\in\delta(S).
\]

Có thể có nhiều cạnh cùng đạt giá trị nhỏ nhất. Nếu chỉ có một cạnh đạt giá trị đó, e là cạnh nhẹ nhất **duy nhất** của lát cắt.

Cạnh nhẹ nhất trên một lát cắt không bắt buộc nhẹ nhất toàn đồ thị. Những cạnh rất rẻ nằm hoàn toàn ở một phía không cạnh tranh trực tiếp cho vai trò nối hai phía của lát cắt này.

## 3. Tính chất lát cắt: cạnh nhẹ có thể nằm trong một MST

Phát biểu cơ bản:

> Với một lát cắt bất kỳ của đồ thị liên thông, mỗi cạnh nhẹ nhất vượt lát cắt thuộc ít nhất một MST.

Chọn một MST T. Nếu T đã chứa e thì xong. Nếu không, thêm e vào T, tạo một chu trình.

Hai đầu e ở hai phía khác nhau. Đường trong T nối hai đầu phải có một cạnh f cũng vượt lát cắt. Bỏ f và giữ e tạo cây khung:

\[
T'=T-\{f\}+\{e\}.
\]

Vì e nhẹ nhất qua lát cắt:

\[
w(T')=w(T)-w(f)+w(e)\le w(T).
\]

T đã tối ưu nên T' không thể có tổng nhỏ hơn tối ưu; do đó T' cũng là MST và chứa e.

### Nếu e nhẹ nhất duy nhất thì mọi MST phải chứa nó

Giả sử một MST T không chứa e. Phép đổi trên chọn f khác e vượt cùng lát cắt. Tính duy nhất cho:

\[
w(e)<w(f),
\]

nên T' có tổng nhỏ hơn T, trái giả thiết tối ưu. Vậy không thể có MST bỏ e.

Hai phiên bản khác nhau ở dấu không nghiêm ngặt và nghiêm ngặt:

| Điều kiện của e trên lát cắt | Kết luận |
|---|---|
| Nhẹ nhất, có thể đồng hạng | Có ít nhất một MST chứa e |
| Nhẹ nhất duy nhất | Mọi MST chứa e |

Nếu đồng hạng, không được nâng kết luận thành “bắt buộc”. Tam giác có mọi cạnh giá 1 cho thấy một cạnh nhẹ qua lát cắt vẫn có thể bị bỏ trong một cây tối ưu khác.

## 4. Cạnh an toàn phải đi cùng các cạnh đã chọn

Trong một thuật toán tham lam, ta không chỉ chọn một cạnh đơn lẻ. Gọi F là tập cạnh đã giữ. Bất biến thường dùng là:

> Tồn tại một MST chứa toàn bộ F.

Một lát cắt **tôn trọng F** khi không cạnh nào của F vượt lát cắt. Nếu e là cạnh nhẹ nhất qua một lát cắt tôn trọng F, thì có thể thêm e mà vẫn giữ bất biến.

### Chứng minh phiên bản an toàn

Theo bất biến, chọn một MST T chứa F. Nếu e chưa có trong T, thêm e tạo chu trình và chọn cạnh f của T vượt cùng lát cắt để bỏ.

Vì lát cắt tôn trọng F, f không nằm trong F. Phép đổi vì thế không xóa bất kỳ lựa chọn đã giữ nào. Cây mới vẫn chứa F cùng e và không tăng tổng. Nó là một MST.

Điều kiện tôn trọng F chính là phần nối giữa một tính chất về một cạnh và một thuật toán chọn nhiều cạnh liên tiếp.

### Không đủ nếu mỗi cạnh riêng lẻ thuộc một MST

Trong tam giác ba cạnh cùng giá 1, mỗi cạnh thuộc một MST. Nhưng không có MST nào chứa cả ba cạnh, vì chúng tạo chu trình.

Ngay cả khi F đang là rừng, việc biết cạnh mới thuộc một MST nào đó cũng chưa chứng minh có MST chứa chung mọi cạnh của F. Cần một phép đổi bảo vệ F, hoặc một bất biến tương đương.

Do đó một chứng minh Kruskal không nên dừng ở câu “cạnh nhẹ thuộc MST”. Nó phải chỉ ra lát cắt đang xét tôn trọng F và cạnh được chọn là nhẹ nhất qua lát cắt ấy.

## 5. Áp dụng lát cắt để chứng minh Kruskal

Kruskal xét mọi cạnh theo trọng số không giảm. F ban đầu rỗng. Khi cạnh e=u-v nối hai thành phần khác nhau của F, thuật toán nhận e và gộp hai thành phần bằng DSU.

Chọn S là tập đỉnh trong thành phần hiện tại chứa u. Không cạnh nào của F vượt lát cắt S vì S là một thành phần của F.

### Vì sao e là cạnh nhẹ nhất vượt lát cắt hiện tại?

Giả sử có cạnh f nhẹ hơn e vượt lát cắt ấy. Nó đã được xét trước e.

Hai đầu f còn khác thành phần ở hiện tại. DSU chỉ gộp, không tách, nên chúng cũng khác thành phần lúc f được xét. Kruskal đã phải nhận f và gộp chúng, mâu thuẫn với việc hiện tại f vẫn vượt một lát cắt thành phần.

Vậy không có cạnh nhẹ hơn e qua lát cắt. E an toàn theo tính chất ở phần 4. Nếu có nhiều cạnh bằng nhau, thứ tự giữa chúng có thể tùy ý mà vẫn giữ lập luận không có cạnh **nhẹ hơn** bị bỏ qua.

Nếu hai đầu e cùng thành phần, thêm e tạo chu trình nên thuật toán bỏ và giữ nguyên F. Bất biến không đổi.

Khi đủ n-1 cạnh, F là cây khung và được chứa trong một MST; vì hai tập cây có cùng số cạnh, F chính là MST. Nếu hết cạnh vẫn chưa liên thông thì đồ thị gốc không có cây khung toàn cục.

### Tại sao DSU không tự là chứng minh tham lam?

DSU bảo đảm mỗi cạnh nhận không tạo chu trình và số thành phần giảm đúng một. Thứ tự trọng số cùng tính chất lát cắt mới bảo đảm tối ưu.

Nếu xét thứ tự nhập tùy ý, DSU vẫn tạo một cây nhưng có thể giữ cạnh đắt trước cạnh rẻ. Không thể dùng chứng minh trên vì cạnh đang nhận chưa chắc nhẹ nhất qua lát cắt.

## 6. Áp dụng lát cắt để chứng minh Prim

Prim duy trì một cây trên tập đỉnh S đã được đưa vào. Mỗi bước chọn một cạnh nhẹ nhất nối S với V\S, rồi đưa đầu ngoài vào cây.

Mọi cạnh đã chọn nằm hoàn toàn trong S, nên lát cắt hiện tại tôn trọng F. Cạnh được chọn nhẹ nhất qua lát cắt theo chính quy tắc của thuật toán. Vì vậy nó an toàn và bất biến có một MST chứa F được giữ.

Khi S chứa mọi đỉnh, F là MST. Nếu không tìm được cạnh vượt lát cắt khi còn đỉnh ngoài, đồ thị không liên thông với vùng bắt đầu.

Prim và Dijkstra có thể cùng dùng heap, nhưng khóa không có cùng ý nghĩa:

- Prim ưu tiên chi phí **một cạnh nối ra ngoài cây**.
- Dijkstra ưu tiên **tổng chi phí đường từ nguồn**.

Chứng minh Prim dựa vào lát cắt và không đòi trọng số không âm. Chứng minh chốt khoảng cách chuẩn của Dijkstra lại cần không âm. Giống cấu trúc dữ liệu không cho phép đổi công thức cập nhật giữa hai bài.

## 7. Tính chất chu trình và phép bỏ cạnh

Xét một chu trình và một cạnh e có trọng số lớn nhất trên chu trình đó.

### Nặng nhất duy nhất: không thuộc bất kỳ MST nào

Giả sử một MST T chứa e. Bỏ e khỏi T tạo một lát cắt với hai thành phần cây. Phần còn lại của chu trình cho một đường nối hai đầu e, nên có ít nhất một cạnh f khác e vượt lát cắt này.

Nếu e nặng hơn mọi cạnh khác trên chu trình thì:

\[
w(f)<w(e).
\]

T-\{e\}+\{f\} là cây khung có tổng nhỏ hơn T, mâu thuẫn. Do đó e không thể thuộc MST nào.

### Đồng hạng nặng nhất: có thể bỏ trong một MST

Nếu chỉ có w(f)<=w(e), phép đổi cho một cây không đắt hơn. Bắt đầu từ một MST chứa e, ta thu được một MST khác không chứa e. Nếu đã có một MST bỏ e thì kết luận có sẵn.

Vì vậy một cạnh nặng nhất, cho phép đồng hạng, có thể được loại mà vẫn còn ít nhất một MST. Không được kết luận nó không bao giờ thuộc một MST.

| Điều kiện của e trên một chu trình | Kết luận |
|---|---|
| Nặng nhất, có thể đồng hạng | Có ít nhất một MST không chứa e |
| Nặng nhất duy nhất | Không MST nào chứa e |

Tam giác ba cạnh giá 1 minh họa rõ: mỗi cạnh vừa nhẹ trên một số lát cắt, vừa nặng đồng hạng trên chu trình. Nó có thể được chọn trong một MST và bị bỏ trong MST khác, không có mâu thuẫn.

### Không loại đồng thời mọi cạnh đồng hạng

Tính chất cho phép bỏ một cạnh và tiếp tục trên đồ thị còn lại nếu vẫn duy trì tồn tại MST. Nó không cho phép đánh dấu toàn bộ các cạnh nặng đồng hạng của cùng một chu trình rồi xóa chúng đồng thời.

Trong tam giác đều, bỏ một cạnh còn một cây tối ưu. Bỏ cả ba thì mất toàn bộ kết nối. Mỗi bước loại phải có lý do đối với trạng thái hiện tại, giống việc thêm cạnh cần bảo vệ các lựa chọn trước.

### Cạnh song song và tự nối

Hai cạnh song song phân biệt cùng nối một cặp đỉnh tạo một chu trình hai cạnh theo quy ước đa đồ thị. Cạnh đắt hơn không cần thuộc MST; nếu bằng nhau, mỗi cạnh có thể là lựa chọn thay thế.

Một tự nối không thuộc bất kỳ cây nào, không phụ thuộc trọng số. Có thể xử lý riêng thay vì dùng phép so sánh với “các cạnh khác” trên một chu trình chỉ có chính nó. Bài kiểm tra ở phần sau cho phép cả hai loại cạnh và bỏ tự nối khỏi phép xét đường giữa hai đầu khác nhau.
## 8. Từ tính chất chu trình tới điều kiện kiểm tra một cây

Cho một cây khung T bất kỳ, chưa biết tối ưu hay không. Với mỗi cạnh e=u-v ngoài cây và u khác v, đường duy nhất từ u tới v trong T cùng e tạo một chu trình.

Gọi M_T(u,v) là trọng số lớn nhất trên đường cây đó. Nếu:

\[
w(e)<M_T(u,v),
\]

chọn một cạnh f trên đường đạt trọng số M và thay f bằng e. Cây mới nhẹ hơn T. Ta có một bằng chứng cụ thể rằng T không tối ưu:

\[
w(T-\{f\}+\{e\})=w(T)-M_T(u,v)+w(e)<w(T).
\]

Vì vậy điều kiện cần để T là MST là:

\[
w(e)\ge M_T(u,v)
\quad\text{với mọi cạnh ngoài cây có hai đầu khác nhau.}
\]

Điều kiện này cũng **đủ**, không chỉ là một phép thử tìm lỗi cục bộ.

### Chứng minh tính đủ qua lát cắt của từng cạnh cây

Bỏ một cạnh a khỏi T, thu hai tập đỉnh S và V\S. Trong T, a là cạnh duy nhất vượt lát cắt đó.

Xét một cạnh f khác a của đồ thị gốc vượt cùng lát cắt. F không thuộc T, và đường trong T giữa hai đầu f phải dùng a. Do điều kiện đang giả sử:

\[
w(f)\ge M_T(\text{hai đầu }f)\ge w(a).
\]

Vậy a nhẹ nhất trên lát cắt do T-a tạo ra.

Để tránh suy luận thiếu rằng “mọi cạnh riêng lẻ nhẹ nên cả cây đúng”, ta dùng một phép đổi bảo toàn toàn bộ cây đang hướng tới. Chọn cây khung R bất kỳ. Nếu R khác T, lấy a thuộc T nhưng không thuộc R.

Thêm a vào R tạo chu trình. Đường trong R giữa hai đầu a phải vượt lát cắt của T-a bằng một cạnh f. Cạnh f khác a và không thuộc T, vì T chỉ có a vượt lát cắt. Theo lập luận trên, w(a)<=w(f).

Đổi R thành R-f+a không tăng tổng, đồng thời tăng số cạnh chung với T mà không bỏ cạnh nào đã chung. Lặp lại đến khi R trở thành T. Do đó w(T)<=w(R) với mọi cây khung R, tức T là MST.

Đây là một chứng minh hoàn chỉnh rằng không có phép thay một cạnh làm giảm tổng tương đương tối ưu toàn cục đối với cây khung. Không áp dụng tính chất “tối ưu cục bộ suy ra tối ưu toàn cục” này cho một bài tối ưu khác nếu chưa có cấu trúc đổi cạnh tương tự.

## 9. Trường hợp bằng nhau và tính duy nhất

Giả sử T đã là MST. Nếu một cạnh ngoài cây e có:

\[
w(e)=M_T(u,v),
\]

thay một cạnh f đạt M trên đường bằng e cho một cây khác có cùng tổng. Vì e không thuộc T và có id riêng, cây mới khác T. MST không duy nhất.

Nếu với mọi cạnh ngoài cây có hai đầu khác nhau đều có:

\[
w(e)>M_T(u,v),
\]

T là MST duy nhất. Có thể chứng minh bằng phép đổi ở phần 8: với một cây R khác T, cạnh f ngoài T vượt lát cắt của a trong T thỏa w(f)>w(a). Bước đổi đầu tiên làm tổng giảm nghiêm ngặt, nên R không thể đồng tối ưu với T.

Tóm lại, sau khi đã kiểm tra T là cây khung:

| Quan hệ với các cạnh ngoài cây | Kết luận |
|---|---|
| Có e với w(e)<M_T(u,v) | T không phải MST; có phép đổi làm giảm tổng |
| Mọi e có w(e)>=M_T(u,v), có ít nhất một dấu bằng | T là MST và có một MST khác |
| Mọi e có w(e)>M_T(u,v) | T là MST duy nhất |

Không xét tự nối trong bảng vì đường cây từ u về u không có cạnh để thay; tự nối không tạo được cây khung khác. Nếu đồ thị gốc đã là một cây và không có cạnh ngoài cây hai đầu khác nhau, điều kiện cuối đúng với tập kiểm tra rỗng: cây khung duy nhất là chính nó.

Tính duy nhất không đòi mọi trọng số trong đầu vào khác nhau. Điều quan trọng là có lựa chọn thay thế cùng tổng trên chu trình hay không.

## 10. Bài toán hoàn chỉnh: kiểm chứng một tập cạnh ứng viên

Cho đồ thị vô hướng n đỉnh, m cạnh có trọng số nguyên. Cạnh thứ i có id=i. Sau đó cho k id được đề xuất là một MST. Hãy kiểm tra tính hợp lệ và tính tối ưu của tập này.

Đồ thị có thể không liên thông, có cạnh song song và tự nối. Danh sách ứng viên có thể lặp id hoặc không đủ số cạnh. Không có bảo đảm ứng viên tạo thành cây.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
0\le k\le400000,
\]

\[
-10^9\le w\le10^9.
\]

Mọi id ứng viên trong dữ liệu vào thuộc đoạn 1 tới m; nếu m=0 thì k=0. Mỗi cạnh gốc có hai đầu trong đoạn 1 tới n.

### Dữ liệu vào

Dòng đầu chứa n,m. Tiếp theo là m dòng u,v,w cho từng cạnh vô hướng. Dòng sau chứa k, rồi có k số nguyên là các id ứng viên, có thể nằm trên một hoặc nhiều dòng.

### Dữ liệu ra

- Nếu các id không tạo đúng một cây khung, in `INVALID`.
- Nếu tạo cây khung nhưng không tối ưu, in dòng đầu `NOT MINIMUM`, dòng sau gồm `addId removeId`. Thêm cạnh addId ngoài cây và bỏ cạnh removeId trong cây phải tạo một cây nhẹ hơn.
- Nếu là MST, in dòng đầu `MINIMUM`, dòng sau là tổng trọng số của cây.

Không yêu cầu kiểm tra tính duy nhất trong đầu ra bài này; phần 9 cho biết cách diễn giải thêm trường hợp bằng trọng số.

### Ví dụ ứng viên chưa tối ưu

Dữ liệu vào:

```text
3 3
1 2 4
2 3 2
1 3 3
2
1 2
```

Kết quả:

```text
NOT MINIMUM
3 1
```

Cây ứng viên có tổng 6. Cạnh id 3 tạo chu trình với đường 1-2-3 trong cây; cạnh nặng nhất trên đường là id 1, giá 4. Thay id 1 bằng id 3 giá 3 tạo cây tổng 5.

Một đầu ra báo NOT MINIMUM cần cung cấp đúng cặp thay thế, không chỉ chỉ ra có một cạnh ngoài cây rẻ. Cạnh phải so với đường nối chính hai đầu của nó, không so với cạnh nặng nhất ở một vùng không liên quan.

## 11. Tiền xử lý cực đại cạnh trên đường cây

Nếu ứng viên hợp lệ, dựng danh sách kề từ các cạnh của nó. Chọn gốc 1 và lưu:

- depth[u]: số cạnh từ gốc tới u.
- up[j][u]: tổ tiên cách u 2^j bước, dùng gốc tự làm cha.
- maxEdge[j][u]: cạnh nặng nhất trên đoạn đi lên tương ứng, kèm id để xuất bằng chứng thay thế.

Nếu đoạn tới gốc ngắn hơn 2^j, quy ước gốc tự lặp chỉ thêm những đoạn rỗng, không thêm cạnh thật. Dùng một giá trị âm vô cùng cho cực đại của đoạn rỗng.

Quy tắc gộp:

\[
\operatorname{up}[j][u]
=\operatorname{up}[j-1]
 [\operatorname{up}[j-1][u]],
\]

\[
\operatorname{maxEdge}[j][u]
=\max\left(
\operatorname{maxEdge}[j-1][u],
\operatorname{maxEdge}[j-1]
 [\operatorname{up}[j-1][u]]
\right).
\]

Với hai cạnh cùng trọng số, chọn một id bất kỳ một cách nhất quán. Chỉ cần một cạnh đạt cực đại để đổi, không cần tất cả các id đồng hạng.

### Trả lời truy vấn đường u-v

1. Nâng đỉnh sâu hơn tới cùng độ sâu, đồng thời gộp cực đại trên các đoạn đã đi.
2. Nếu hai đỉnh trùng nhau thì đã thu đủ các cạnh đường.
3. Nếu chưa, xét các mức từ lớn xuống nhỏ. Khi hai tổ tiên tại mức đó khác nhau, nâng cả hai và gộp hai đoạn.
4. Cuối cùng lấy thêm cạnh từ mỗi đỉnh tới cha chung.

Mỗi truy vấn mất O(log n), trả cả trọng số lớn nhất và id của một cạnh đạt nó.

### Đoạn rỗng không được có cực đại 0 khi có trọng số âm

Nếu đường có các trọng số -5 và -2, cực đại thật là -2. Khởi tạo kết quả bằng 0 sẽ trả 0, có thể khiến một cạnh ngoài cây giá -1 bị nhận nhầm là nhẹ hơn cực đại, dù -1>-2.

Dùng NEG_INF nhỏ hơn mọi trọng số hợp lệ và id=-1 cho đoạn rỗng. Không chọn id=-1 làm cạnh xóa. Bài kiểm tra bỏ tự nối trước khi hỏi đường, nên đường giữa hai đầu khác nhau luôn có ít nhất một cạnh thật.

## 12. Cài đặt C++17

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;
using MaxEdge = pair<ll, int>; // (weight, edge id)
const ll NEG_INF = -4'000'000'000'000'000'000LL;

class DSU {
    vector<int> parent;
    vector<int> size;
    int count;

public:
    explicit DSU(int n) : parent(n + 1), size(n + 1, 1), count(n) {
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
        if (size[u] < size[v]) {
            swap(u, v);
        }
        parent[v] = u;
        size[u] += size[v];
        --count;
        return true;
    }

    int components() const {
        return count;
    }
};

struct Edge {
    int u;
    int v;
    ll weight;
};

struct TreeEdge {
    int to;
    ll weight;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;
    vector<Edge> edges(m + 1);
    for (int id = 1; id <= m; ++id) {
        cin >> edges[id].u >> edges[id].v >> edges[id].weight;
    }

    int k;
    cin >> k;
    vector<int> proposed(k);
    for (int& id : proposed) {
        cin >> id;
    }

    DSU dsu(n);
    vector<char> inTree(m + 1, false);
    vector<vector<TreeEdge>> tree(n + 1);
    bool valid = (k == n - 1);
    ll totalWeight = 0;

    for (int id : proposed) {
        if (inTree[id]) {
            valid = false;
            continue;
        }
        inTree[id] = true;
        const Edge& edge = edges[id];
        if (!dsu.unite(edge.u, edge.v)) {
            valid = false;
            continue;
        }
        tree[edge.u].push_back({edge.v, edge.weight, id});
        tree[edge.v].push_back({edge.u, edge.weight, id});
        totalWeight += edge.weight;
    }

    if (!valid || dsu.components() != 1) {
        cout << "INVALID\n";
        return 0;
    }

    int LOG = 1;
    while ((1LL << LOG) <= n) {
        ++LOG;
    }
    vector<vector<int>> up(LOG, vector<int>(n + 1, 1));
    vector<vector<MaxEdge>> maxEdge(
        LOG, vector<MaxEdge>(n + 1, {NEG_INF, -1}));
    vector<int> depth(n + 1, -1);
    queue<int> pending;
    depth[1] = 0;
    up[0][1] = 1;
    pending.push(1);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();
        for (const TreeEdge& edge : tree[u]) {
            int v = edge.to;
            if (depth[v] != -1) {
                continue;
            }
            depth[v] = depth[u] + 1;
            up[0][v] = u;
            maxEdge[0][v] = {edge.weight, edge.id};
            pending.push(v);
        }
    }

    for (int j = 1; j < LOG; ++j) {
        for (int u = 1; u <= n; ++u) {
            int middle = up[j - 1][u];
            up[j][u] = up[j - 1][middle];
            maxEdge[j][u] = max(maxEdge[j - 1][u],
                                maxEdge[j - 1][middle]);
        }
    }

    auto maximumOnPath = [&](int u, int v) {
        MaxEdge answer = {NEG_INF, -1};
        if (depth[u] < depth[v]) {
            swap(u, v);
        }

        int difference = depth[u] - depth[v];
        for (int j = 0; j < LOG; ++j) {
            if ((difference >> j) & 1) {
                answer = max(answer, maxEdge[j][u]);
                u = up[j][u];
            }
        }
        if (u == v) {
            return answer;
        }

        for (int j = LOG - 1; j >= 0; --j) {
            if (up[j][u] != up[j][v]) {
                answer = max(answer, maxEdge[j][u]);
                answer = max(answer, maxEdge[j][v]);
                u = up[j][u];
                v = up[j][v];
            }
        }
        answer = max(answer, maxEdge[0][u]);
        answer = max(answer, maxEdge[0][v]);
        return answer;
    };

    for (int id = 1; id <= m; ++id) {
        const Edge& edge = edges[id];
        if (inTree[id] || edge.u == edge.v) {
            continue;
        }

        MaxEdge removable = maximumOnPath(edge.u, edge.v);
        if (edge.weight < removable.first) {
            cout << "NOT MINIMUM\n";
            cout << id << ' ' << removable.second << '\n';
            return 0;
        }
    }

    cout << "MINIMUM\n";
    cout << totalWeight << '\n';
    return 0;
}
```

### Đầu tiên xác nhận ứng viên là một cây

Nếu có id lặp, tự nối hoặc cạnh tạo chu trình, valid=false. Đồng thời cần đúng n-1 cạnh và DSU còn một thành phần. Chỉ sau khi hợp lệ mới dựng bảng truy vấn trên cây đã có.

Một đồ thị gốc không liên thông không thể có ứng viên qua được bước này. Mã trả INVALID cho tập ứng viên; nó không cố dựng một rừng rồi áp dụng điều kiện đường cây giữa những đỉnh khác vùng.

N=1,k=0 là hợp lệ. Mọi cạnh gốc khi đó đều là tự nối và bị bỏ khỏi phần kiểm tra thay thế, tổng của cây rỗng bằng 0.

### Mã trả về đúng một bằng chứng cải thiện

Nếu tìm được cạnh ngoài cây nhẹ hơn cực đại trên đường, removeId là id thật của một cạnh đang được chọn. Thêm addId và bỏ removeId phá đúng chu trình vừa tạo, giữ liên thông và giảm tổng.

Có thể có nhiều cặp như vậy; mã trả cặp đầu tiên theo id cạnh ngoài cây. Không yêu cầu cặp làm tổng giảm nhiều nhất, vì chỉ một cặp hợp lệ đã đủ bác bỏ tính tối ưu của ứng viên.

Nếu không có vi phạm, điều kiện cần và đủ ở phần 8 chứng minh MINIMUM. Không cần so cây này với một lần Kruskal để đưa ra kết luận.

### Kiểu số và phần tử trung hòa

Tổng trọng số cây có trị tuyệt đối không vượt (n-1)*10^9, nên long long đủ theo đề. NEG_INF nhỏ hơn mọi trọng số cạnh và chỉ được dùng trong phép max, không được cộng vào tổng.

So sánh pair bằng max chọn trọng số lớn hơn; nếu bằng nhau, nó chọn theo id lớn hơn. Đây chỉ là cách chọn một cạnh đại diện đạt cực đại, không thay đổi điều kiện tối ưu.

Các thao tác duyệt cây đều lặp, không dựa vào độ sâu đệ quy. Một cây là chuỗi dài n đỉnh vẫn dùng queue và bảng tổ tiên theo cùng cách.
## 13. Độ phức tạp của bộ kiểm tra

Đọc đồ thị và danh sách ứng viên mất O(n+m+k) nếu tính cả khởi tạo. Kiểm tra ứng viên bằng DSU mất O(k alpha(n)) trung bình dồn, ngoài phần khởi tạo O(n).

Nếu ứng viên không hợp lệ, mã dừng trước khi dựng bảng tổ tiên. Nếu hợp lệ, nó có đúng n-1 cạnh:

- Duyệt cây để tính cha và độ sâu: O(n).
- Dựng bảng up và maxEdge: O(n log(n+1)).
- Xét tối đa m cạnh, mỗi lần hỏi cực đại đường cây O(log(n+1)).

Một cận chung cho toàn bộ quá trình là:

\[
O\bigl(n+m+k+k\alpha(n)+(n+m)\log(n+1)\bigr).
\]

Với ứng viên hợp lệ k=n-1, có thể viết gọn O((n+m)log(n+1)). Dùng log(n+1) để cận vẫn diễn giải thuận tiện khi n=1. Bộ kiểm tra không sắp xếp cạnh theo trọng số.

Edges, inTree và proposed dùng O(m+k). Danh sách kề của ứng viên chỉ chứa các cạnh gộp thành công, tối đa n-1 cạnh. Bảng tổ tiên và cực đại dùng O(n log(n+1)) ô. Tổng bộ nhớ:

\[
O(n\log(n+1)+m+k).
\]

Mỗi ô maxEdge lưu cả trọng số 64 bit và id; dung lượng thực còn phụ thuộc căn chỉnh cấu trúc của trình biên dịch. Không tính bộ nhớ bảng này như chỉ một số nguyên 32 bit cho mỗi ô. Nếu giới hạn chặt, có thể cân nhắc cách tách các bảng, nhưng phải tính trên biểu diễn cụ thể.

### Vì sao không tìm cực đại bằng DFS cho từng cạnh ngoài cây?

Một DFS trên cây có thể mất O(n) cho một đường. Lặp cho m cạnh sẽ có cận O(nm), dù chỉ cần biết một giá trị lớn nhất và một id.

Nâng nhị phân dùng lại các đoạn cha có độ dài là lũy thừa của 2. Mỗi truy vấn ghép O(log n) đoạn thay vì đi từng cạnh. Đây là phần tiền xử lý phục vụ kiểm chứng nhiều chu trình cơ bản của cùng một cây.

Nếu đồ thị rất nhỏ hoặc chỉ cần giải thích một phép đổi bằng tay, không cần bảng phức tạp. Lựa chọn cấu trúc dữ liệu phải khớp số đỉnh, số cạnh và số truy vấn cực đại thực sự.

## 14. Một góc nhìn khác: xóa cạnh theo thứ tự giảm

Có thể dựng MST theo hướng ngược với Kruskal: bắt đầu từ toàn đồ thị liên thông, xét các cạnh từ nặng tới nhẹ. Nếu bỏ cạnh đang xét mà đồ thị vẫn liên thông, loại cạnh đó; nếu không, giữ lại.

Khi bỏ được một cạnh e, nó nằm trên một chu trình của đồ thị hiện tại. Mọi cạnh nặng hơn còn được giữ từ các bước trước đều là những liên kết không thể bỏ ở thời điểm đã xét.

Một cạnh đã là cầu không thể trở thành cạnh nằm trên chu trình chỉ bằng cách tiếp tục xóa cạnh: xóa không tạo thêm đường thay thế. Vì thế một chu trình hiện tại không chứa cạnh nặng hơn đã được giữ vì là cầu. E là một cạnh nặng nhất trên chu trình đang dùng, nên có thể bỏ mà vẫn còn một MST của đồ thị hiện tại.

Duy trì bất biến đồ thị hiện tại liên thông và chứa ít nhất một MST của đầu vào. Cuối cùng không còn chu trình: nếu còn, cạnh được xét sớm nhất trên chu trình cuối cùng đã có đường thay thế tại lúc xét và phải bị bỏ, mâu thuẫn. Đồ thị còn lại là cây và chứa một MST, nên chính là MST.

Cách chứng minh này thường được gọi là hướng xóa ngược. Nó làm rõ vai trò của tính chất chu trình, nhưng không tự cho một cài đặt nhanh bằng DSU thông thường. DSU hỗ trợ hợp nhất; nó không hỗ trợ xóa một cạnh rồi tách tập để kiểm tra liên thông.

Nếu mỗi lần thử xóa lại BFS hoặc DFS, thời gian có thể tới O(m(n+m)) ngoài chi phí sắp xếp. Có một thuật toán tham lam đúng về mặt toán học không có nghĩa mọi cách cài của nó đều phù hợp giới hạn lớn.

### Luôn dùng đồ thị hiện tại khi loại đồng hạng

Với tam giác ba cạnh giá 1, bỏ một cạnh là hợp lệ. Sau đó hai cạnh còn lại đều là cầu, không được tiếp tục bỏ chỉ vì chúng đã từng thuộc một chu trình của đầu vào.

Bất biến phải được duy trì sau từng bước. Một chứng nhận tồn tại MST không chứa e và một chứng nhận khác không chứa f không chứng minh có MST đồng thời bỏ cả e và f.

## 15. Cách trình bày một chứng minh tham lam đầy đủ

Một lời giải dễ kiểm tra thường đi theo thứ tự:

1. Nêu tập ứng viên hợp lệ và đại lượng tối ưu.
2. Nêu bất biến: đang là rừng, và có một MST chứa các cạnh đã giữ, hoặc đồ thị còn lại vẫn chứa một MST.
3. Chỉ rõ lát cắt hoặc chu trình dùng ở bước hiện tại.
4. Chỉ ra cạnh được thêm và cạnh có thể bị bỏ.
5. Chứng minh sau thay đổi vẫn là cây hoặc vẫn bảo toàn khả năng hoàn thành.
6. So sánh tổng bằng một bất đẳng thức có dấu chính xác.
7. Giải thích điều kiện kết thúc và trường hợp không tồn tại cây khung.

Một phép đổi có thể viết ngắn gọn:

```text
Chon MST T phu hop voi cac lua chon da giu.
Neu T da chua e, khong can doi.
Neu chua, T+e co mot chu trinh.
Chon f tren chu trinh sao cho f khong thuoc tap phai giu.
T' = T - f + e van la cay khung.
w(e) <= w(f), nen T' van toi uu.
```

Phần thường bị thiếu là vì sao tìm được f **không thuộc tập phải giữ**. Lát cắt tôn trọng F bảo đảm chính điều đó. Nếu bỏ một cạnh đã được thuật toán cam kết giữ mà không giải thích, bất biến chưa được chứng minh.

### Cẩn thận với hướng của bất đẳng thức

Để thêm một cạnh nhẹ bằng phép đổi, cần w(e)<=w(f), nên tổng mới không tăng. Để bác bỏ một cây, cần w(e)<w(f), nên tổng giảm nghiêm ngặt.

Một phép đổi cùng tổng chỉ chứng minh có lựa chọn tối ưu khác nếu cây ban đầu đã được xác nhận tối ưu. Nếu cây ban đầu chưa tối ưu, đổi cùng tổng có thể chỉ tạo một cây khác vẫn chưa tối ưu.

Do đó không suy ra MST không duy nhất từ một dấu bằng tìm thấy trong một ứng viên bất kỳ. Trước hết phải xác nhận mọi cạnh ngoài cây đều không tạo cải thiện, hoặc có một chứng minh khác rằng ứng viên là MST.

### Một cạnh không được so với cạnh nặng nhất toàn cây

Xét cây ứng viên:

```text
1-2, gia 100
2-3, gia 1
3-4, gia 1
```

Có thêm cạnh ngoài cây 2-4 giá 2. Cạnh giá 100 không nằm trên đường cây giữa 2 và 4. Thêm 2-4 rồi bỏ 1-2 sẽ tách đỉnh 1, không tạo cây khung.

Cực đại trên đường 2 tới 4 chỉ là 1. Cạnh ngoài cây giá 2 không cải thiện cây qua chu trình này. Việc 2<100 không có ý nghĩa thay thế khi hai cạnh không thuộc cùng chu trình cơ bản.

Một phép so sánh đúng cần cả trọng số lẫn cấu trúc. Tên gọi “đổi cạnh đắt lấy cạnh rẻ” chưa đủ nếu chưa chỉ ra cây mới vẫn liên thông.

## 16. Những lỗi suy luận và cài đặt thường gặp

| Phát biểu hoặc thao tác sai | Vì sao thiếu | Cách sửa |
|---|---|---|
| Cạnh nhẹ qua một lát cắt nằm trong mọi MST | Có thể có nhiều cạnh đồng hạng | Chỉ kết luận tồn tại một MST; muốn bắt buộc cần nhẹ nhất duy nhất |
| Cạnh nặng trên chu trình không thuộc MST nào | Sai khi đồng hạng | Nặng nhất duy nhất mới cho kết luận không MST nào chứa |
| Mỗi cạnh riêng thuộc một MST nên cả tập thuộc một MST | Các lựa chọn có thể không tương thích | Giữ bất biến một MST chứa toàn bộ tập đã chọn |
| Lát cắt bất kỳ đủ để bảo vệ F | Cạnh bị bỏ có thể đang thuộc F | Lát cắt phải tôn trọng F trong định lý cạnh an toàn |
| Bỏ đồng thời mọi cạnh nặng đồng hạng | Các chứng nhận loại riêng không ghép được | Cập nhật trạng thái và chứng minh sau từng lần bỏ |
| DSU không tạo chu trình nên tổng tối ưu | Mới kiểm tra tính hợp lệ | Kết hợp thứ tự và tính chất lát cắt |
| So cạnh ngoài cây với cực đại toàn cây | Cạnh bị xóa có thể không nằm trong chu trình vừa tạo | Chỉ hỏi cực đại trên đường nối hai đầu cạnh mới |
| Dùng dấu <= để tìm phép cải thiện | Dấu bằng không giảm tổng | NOT MINIMUM chỉ khi cạnh ngoài cây nhẹ hơn nghiêm ngặt |
| Dùng cực đại đường bằng 0 khi mọi cạnh âm | Giá trị 0 có thể không thuộc đường | Dùng phần tử trung hòa âm vô cùng cho đoạn rỗng |
| Dùng tổng đường để kiểm tra điều kiện chu trình | Phép đổi chỉ bỏ một cạnh | Cần trọng số lớn nhất của một cạnh trên đường |
| Gọi truy vấn đường trước khi xác nhận cây | Có thể có chu trình hoặc hai vùng tách rời | Kiểm tra tập ứng viên trước khi dựng bảng |
| Bỏ kiểm tra id lặp vì đủ n-1 số | N-1 lần ghi không phải n-1 cạnh phân biệt | Đánh dấu từng id ứng viên |
| Trả removeId=-1 cho tự nối ngoài cây | Đường từ u tới u rỗng, không có cạnh để đổi | Bỏ tự nối khỏi truy vấn thay thế |
| Dùng parent DSU làm cha cây | Liên kết đại diện không phải cạnh gốc | Dựng cây riêng từ id ứng viên hợp lệ |
| Thấy trọng số trùng là khẳng định nhiều MST | Trùng không bắt buộc tạo phép thay bằng giá | Xét cạnh ngoài cây và cực đại đúng đường |
| Tìm một phép đổi cùng tổng rồi báo nhiều MST cho cây chưa tối ưu | Cả hai cây có thể đều đắt | Xác nhận tính tối ưu trước khi kết luận duy nhất |
| Cạnh âm nên không dùng Prim hoặc Kruskal | Nhầm giả thiết của Dijkstra với MST | Các chứng minh MST dùng thứ tự, không cần không âm |
| Đồ thị có hướng nhưng dùng nguyên lát cắt MST vô hướng | Phép thay có thể phá yêu cầu hướng từ gốc | Dùng định nghĩa và thuật toán của bài có hướng |

Một chứng minh cần nêu rõ đồ thị đang xét là đồ thị gốc hay đồ thị sau các lần xóa, rừng đã chọn hay một cây tối ưu giả định. Dùng chung một ký hiệu “cây hiện tại” cho những đối tượng khác nhau dễ làm mất bước bảo toàn lựa chọn.

## 17. Bộ ca tự kiểm thử cho bộ kiểm chứng MST

Các ca độc lập; id cạnh là thứ tự dòng trong từng ca.

| Ca | Dữ liệu và ứng viên | Kết luận cần có | Điều kiểm tra |
|---|---|---|---|
| Một đỉnh, không cạnh | n=1,k=0 | MINIMUM, tổng 0 | Cây rỗng |
| Một đỉnh với tự nối âm | Cạnh 1-1 giá -5, k=0 | MINIMUM, tổng 0 | Tự nối không tạo cây tốt hơn |
| Chọn tự nối | Có id tự nối trong ứng viên | INVALID | Tập ứng viên phải là cây |
| Thiếu cạnh | n>1,k<n-1 | INVALID | Kiểm tra số cạnh |
| Thừa cạnh | k>n-1 | INVALID | Không chấp nhận mạng có chu trình |
| Id lặp | Danh sách có cùng id hai lần | INVALID | Danh tính cạnh khác số lần đọc |
| Đủ n-1 nhưng có chu trình | Tam giác được chọn, còn đỉnh cô lập | INVALID | Không chỉ đếm cạnh |
| Đồ thị gốc là cây | Chọn toàn bộ cạnh | MINIMUM | Không có cạnh ngoài cây để cải thiện |
| Một cạnh thay rẻ hơn | Ví dụ ba đỉnh của bài | NOT MINIMUM cùng cặp đổi hợp lệ | Dấu < và đúng đường |
| Một cạnh thay bằng giá | Tam giác mọi cạnh giá 1, chọn hai cạnh | MINIMUM, tổng 2 | Dấu bằng không bác bỏ tối ưu |
| Cực đại trên đường âm | Cây giá -5,-2, cạnh ngoài giá -1 | MINIMUM, tổng -7 | Không khởi tạo cực đại bằng 0 |
| Có cải thiện với cạnh âm | Cây giá -5,-2, cạnh ngoài giá -3 giữa hai đầu đường | NOT MINIMUM, bỏ cạnh giá -2 | So sánh âm theo đúng thứ tự |
| Cạnh song song đắt bị chọn | Hai cạnh 1-2 giá 8,3, ứng viên chọn 8 | NOT MINIMUM | Chu trình hai cạnh |
| Cạnh rất nặng ở nhánh khác | Ví dụ 100,1,1 và cạnh ngoài 2-4 giá 2 | MINIMUM | Không so với cực đại toàn cây |
| Tổng vượt int | Cây dài với cạnh giá 10^9 | Tổng long long đúng | Số học kết quả |
| Cây chuỗi dài | N lớn, nhiều cạnh ngoài cây | Đáp án đúng, không đệ quy sâu | Nâng nhị phân và bộ nhớ |

### Ca âm làm lộ phần tử trung hòa sai

Dữ liệu vào:

```text
3 3
1 2 -5
2 3 -2
1 3 -1
2
1 2
```

Kết quả:

```text
MINIMUM
-7
```

Trọng số lớn nhất trên đường 1-2-3 là -2. Cạnh ngoài cây giá -1 nặng hơn, không cải thiện tổng. Một mã khởi tạo cực đại bằng 0 có thể nhận nhầm -1<0 rồi xuất một id xóa không hợp lệ.

Nếu đổi trọng số cạnh id 3 từ -1 thành -3, kết quả phải là NOT MINIMUM. Có thể thêm id 3, bỏ id 2 để tổng từ -7 thành -8.

### Ca đủ số cạnh nhưng không phải cây khung

Dữ liệu vào:

```text
4 4
1 2 1
2 3 1
3 1 1
3 4 9
3
1 2 3
```

Kết quả:

```text
INVALID
```

Ứng viên có n-1 id nhưng chứa một chu trình và không nối đỉnh 4. Không có đường cây hợp lệ giữa mọi cặp để xây bảng truy vấn. Bộ kiểm tra phải dừng ở tính hợp lệ trước khi bàn tối ưu.

### Kiểm tra cặp bằng chứng NOT MINIMUM

Với một cặp addId,removeId được xuất:

1. AddId là cạnh ngoài tập ứng viên, removeId là cạnh trong tập.
2. Hai id khác nhau và đều nằm trong phạm vi đầu vào.
3. Tập sau khi thêm và bỏ vẫn chứa đúng n-1 cạnh phân biệt, liên thông.
4. Tổng mới nhỏ hơn tổng cũ theo phép cộng từ chính trọng số đầu vào.

Có thể dựng danh sách kề mới và BFS để kiểm tra liên thông trên đồ thị nhỏ. Không chỉ kiểm tra w(addId)<w(removeId): hai cạnh còn phải đổi được mà không tách cây.

Đây là ưu điểm của một chứng nhận cụ thể. Khi bộ kiểm tra báo một cây chưa tối ưu, người học có thể xác nhận kết luận bằng một cây tốt hơn, không cần tin riêng thông báo.

### Đối chiếu tối ưu trên đồ thị nhỏ

Với m đủ nhỏ, liệt kê các tập con có n-1 cạnh. Dùng một BFS hoặc DFS để kiểm tra liên thông, tính tổng cho các cây hợp lệ và lấy nhỏ nhất. Nếu ứng viên hợp lệ, so tổng của nó với giá trị tham chiếu.

Có thể đếm số cây đạt tổng nhỏ nhất để kiểm tra thêm phần về tính duy nhất. Hai cây được phân biệt bằng tập id, kể cả khi các cạnh song song có cùng hai đầu và trọng số.

Không so trực tiếp dãy cạnh mà một lần Kruskal chọn với tập ứng viên để kết luận. Khi có nhiều MST, hai tập khác nhau vẫn có thể đồng tối ưu. So tính hợp lệ và tổng mới đúng với câu hỏi kiểm chứng.

Một cách khác là chạy Kruskal độc lập để lấy tổng nhỏ nhất, rồi kiểm tra các cặp bằng chứng do bộ kiểm chứng xuất. Phần cực đại đường có thể tự đối chiếu bằng cách tìm đường cây trực tiếp trên n nhỏ, tránh dùng cùng bảng nâng nhị phân ở cả mã chính lẫn mã tham chiếu.

### Tự tạo dữ liệu để kiểm tra từng nhánh

Có thể bắt đầu từ một cây ngẫu nhiên với trọng số có dấu, rồi thêm các cạnh ngoài cây:

- Nếu muốn cây gốc được chấp nhận, chọn trọng số mỗi cạnh mới không nhỏ hơn cực đại trên đường cây của nó.
- Nếu muốn có một MST khác, chọn ít nhất một cạnh mới bằng cực đại, đồng thời giữ các cạnh mới khác không nhẹ hơn cực đại.
- Nếu muốn bác bỏ cây, chọn một cạnh mới nhẹ hơn cực đại trên đường giữa hai đầu khác nhau.

Trên dữ liệu nhỏ, tính cực đại để sinh có thể bằng cách đi từng cạnh cây, không cần dùng cùng cài đặt nâng nhị phân. Tự nối nên được sinh riêng và không dùng như một cạnh tạo cải thiện.

Cách này kiểm tra sát từng bất đẳng thức. Nó không thay thế dữ liệu có ứng viên sai cấu trúc, nên vẫn cần id lặp, tự nối được chọn, chu trình và vùng không liên thông.

### Các quan hệ hỗ trợ tự kiểm tra

Với một tập ứng viên giữ nguyên danh tính cạnh:

- Đổi thứ tự hai đầu một cạnh vô hướng không làm đổi kết luận.
- Hoán vị số hiệu đỉnh không làm đổi tính hợp lệ và tính tối ưu nếu ánh xạ mọi cạnh nhất quán.
- Cộng cùng c vào mọi trọng số giữ kết luận tối ưu giữa các cây, vì mỗi cây có n-1 cạnh; tổng của cây hợp lệ tăng (n-1)c.
- Nhân mọi trọng số với cùng một số dương giữ các dấu so sánh và kết luận, nếu số học vẫn an toàn.
- Thêm một tự nối không làm một cây hợp lệ trở thành không tối ưu.

Hoán vị các dòng cạnh làm id thay đổi. Phải ánh xạ lại danh sách ứng viên và cặp bằng chứng theo cùng phép hoán vị. Không yêu cầu mã luôn xuất cùng một cặp số sau khi danh tính cạnh đã đổi.

Những quan hệ này hỗ trợ phát hiện lỗi, không thay chứng minh cần và đủ. Một mã dùng sai đường có thể vẫn thỏa vài quan hệ biến đổi trọng số đơn giản.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Cạnh nhẹ nhất qua một lát cắt có bắt buộc thuộc mọi MST không?

Chỉ khi nó nhẹ nhất duy nhất thì có kết luận đó. Nếu đồng hạng, bảo đảm là có ít nhất một MST chứa nó; một MST khác có thể chọn cạnh bằng giá.

### Câu 2. Vì sao một lát cắt trong chứng minh cạnh an toàn phải tôn trọng F?

Để cạnh f bị bỏ trong phép đổi chắc chắn không thuộc F. Nhờ đó, MST sau đổi vẫn chứa toàn bộ các lựa chọn đã giữ và cạnh mới, đúng bất biến cần duy trì.

### Câu 3. Mỗi cạnh của một tập riêng lẻ đều thuộc MST nào đó có đủ để nhận cả tập không?

Không. Trong tam giác đều, mỗi cạnh thuộc một MST nhưng ba cạnh cùng nhau tạo chu trình và không thể nằm trong một cây. Phải giữ sự tương thích của toàn bộ tập.

### Câu 4. Cạnh nặng nhất trên chu trình có thể xuất hiện trong MST không?

Có nếu chỉ đồng hạng nặng nhất. Nếu nặng nhất duy nhất thì không MST nào chứa nó. Phải giữ đúng sự khác nhau giữa dấu bằng và dấu nghiêm ngặt.

### Câu 5. Vì sao Prim dùng được trọng số âm trong khi Dijkstra chuẩn không có bảo đảm đó?

Prim chọn cạnh nối qua một lát cắt và dùng phép đổi cây. Dijkstra chốt khoảng cách dựa vào việc nối thêm các cạnh không làm chi phí giảm. Hai bất biến khác nhau dù cùng có thể dùng heap.

### Câu 6. Một cạnh ngoài cây nhẹ hơn cạnh nặng nhất toàn cây có đủ để bác bỏ cây không?

Không. Cạnh bị xóa phải nằm trên đường cây giữa hai đầu cạnh mới. Nếu không, phép đổi có thể làm mất liên thông. Cần so đúng cực đại của chu trình cơ bản.

### Câu 7. Vì sao mọi cạnh ngoài cây đều không nhẹ hơn cực đại đường là điều kiện đủ?

Khi bỏ một cạnh a của T, mọi cạnh khác vượt lát cắt đó có đường cây dùng a, nên không nhẹ hơn a. Có thể biến một cây bất kỳ thành T bằng những phép đổi không tăng tổng và tăng số cạnh chung. Vì vậy T không đắt hơn cây nào khác.

### Câu 8. Có dấu bằng w(e)=M_T(u,v) thì cây luôn không duy nhất tối ưu không?

Chỉ kết luận có nhiều MST sau khi biết cây đang xét là MST. Dấu bằng cho một cây khác cùng tổng; nếu cây ban đầu chưa tối ưu, cả hai vẫn có thể chưa tối ưu.

### Câu 9. Tại sao cực đại của đoạn rỗng không khởi tạo bằng 0?

Vì trọng số có thể âm. Số 0 có thể lớn hơn mọi cạnh thật và tạo một phép so sánh sai. Dùng âm vô cùng cùng id không tồn tại cho đoạn rỗng, và chỉ yêu cầu xóa id thật trên đường không rỗng.

### Câu 10. Trọng số đôi một khác nhau có phải điều kiện cần để MST duy nhất không?

Không. Nó là điều kiện đủ. Một đồ thị vốn là cây có thể có trọng số trùng và vẫn chỉ có một cây khung. Điều kiện chính xác theo một MST là mọi cạnh ngoài cây nặng hơn nghiêm ngặt cực đại trên đường tương ứng.

### Câu 11. Vì sao phải kiểm tra ứng viên là cây trước khi kiểm tra tối ưu?

Vì đường duy nhất và chu trình tạo bởi một cạnh ngoài cây chỉ có đúng ý nghĩa đang dùng khi ứng viên là cây khung. Một tập có chu trình hoặc không liên thông không thuộc tập nghiệm hợp lệ.

### Câu 12. Cặp addId,removeId chứng minh điều gì?

Nó tạo một cây khung thật có tổng nhỏ hơn ứng viên, nên ứng viên không thể tối ưu. Không cần cặp đó tạo ngay MST; chỉ một cải thiện hợp lệ đã đủ làm phản chứng.

Một chứng minh MST cần bảo vệ cả cấu trúc cây lẫn tổng trọng số. Lát cắt chỉ ra cạnh có thể thêm an toàn, chu trình chỉ ra cạnh có thể bỏ hoặc thay, còn bất biến bảo đảm các lựa chọn nối tiếp vẫn tương thích. Giữ đúng các dấu so sánh và lượng từ là phần quyết định để biến trực giác “chọn rẻ, bỏ đắt” thành một lời giải có chứng minh và một cài đặt kiểm tra được.