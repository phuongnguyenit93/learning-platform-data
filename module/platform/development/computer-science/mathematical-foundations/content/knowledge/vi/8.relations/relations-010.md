# Quan hệ đạt tới trong mô hình chuyển trạng thái

Một bước chuyển cho biết hệ thống có thể đi đâu ngay từ trạng thái hiện tại. Quan hệ đạt tới trả lời câu hỏi rộng hơn: sau một số hữu hạn bước, hệ thống có thể đến trạng thái nào?

Ví dụ, một trạng thái lỗi có thể không xuất hiện ngay sau khởi tạo nhưng vẫn đến được qua nhiều thao tác. Ngược lại, một cấu hình có thể được mô tả trong không gian trạng thái nhưng không có đường đi nào từ trạng thái ban đầu đến nó.

Trong chương **Quan hệ**, khái niệm đạt tới nối quan hệ nhị phân với đường đi trong đồ thị, bất biến và kiểm tra tính đúng đắn của hệ thống trong khoa học máy tính.

## 1. Mô hình chuyển trạng thái

Một mô hình cơ bản gồm:

- \(S\): tập trạng thái.
- \(T\subseteq S\times S\): quan hệ chuyển một bước.
- \(I\subseteq S\): tập trạng thái ban đầu.

Viết:

\[
s\rightarrow t
\quad\Longleftrightarrow\quad
(s,t)\in T.
\]

Quan hệ có thể không xác định duy nhất trạng thái tiếp theo. Nếu có nhiều bước được phép, một trạng thái có thể có nhiều trạng thái kế tiếp.

Một trạng thái cần chứa đủ thông tin để xác định các khả năng chuyển đang xét. Trong mô hình chương trình, thông tin này có thể gồm vị trí thực thi, giá trị biến, dữ liệu lưu trữ và trạng thái tài nguyên. Chỉ giữ một vài giá trị mà bỏ thông tin ảnh hưởng đến bước tiếp theo có thể làm thay đổi ý nghĩa của mô hình.

### Bước chuyển và thao tác thực tế

Một cạnh có thể biểu diễn một lệnh, một giao dịch hoặc một thao tác lớn hơn. Cần nói rõ cấp độ đã chọn, đặc biệt khi thao tác có thể xen kẽ hoặc phụ thuộc môi trường.

## 2. Đường đi hữu hạn

Một đường đi độ dài \(k\) từ \(s\) đến \(t\) là một dãy trạng thái:

\[
s=s_0,s_1,\ldots,s_k=t,
\]

sao cho:

\[
\forall j\in\{0,\ldots,k-1\},\ (s_j,s_{j+1})\in T.
\]

Độ dài được tính bằng số bước chuyển, không phải số trạng thái viết ra. Dãy có \(k+1\) trạng thái và \(k\) cạnh.

Cho phép \(k=0\): khi đó chỉ có trạng thái \(s=t\), không thực hiện cạnh nào. Đường đi cũng được phép lặp trạng thái hoặc cạnh; vì vậy có thể đi qua chu trình.

Quan hệ đạt tới trong bài chỉ nói về một số **hữu hạn** bước. Một diễn tiến vô hạn không tự tạo thêm một trạng thái cuối “ở sau vô hạn bước”.

## 3. Các quan hệ T⁰, T¹, T² và Tᵏ

Đặt quan hệ đồng nhất trên \(S\):

\[
T^0=\Delta_S=\{(s,s):s\in S\}.
\]

Đây là các cặp nối một trạng thái với chính nó qua 0 bước.

Tiếp theo:

\[
T^1=T,
\]

và:

\[
T^{k+1}
=\{(s,t)\in S\times S:
\exists u\in S,\ (s,u)\in T^k\land(u,t)\in T\}.
\]

Vì vậy:

- \((s,t)\in T^1\): có đường đi đúng 1 bước.
- \((s,t)\in T^2\): có đường đi đúng 2 bước.
- \((s,t)\in T^k\): có đường đi đúng \(k\) bước.

“Đúng \(k\) bước” khác “nhiều nhất \(k\) bước”. Một chu trình hoặc khuyên có thể giúp kéo dài đường đi, nhưng không được mặc nhiên thêm bước nếu cạnh đó không có trong mô hình.

## 4. Đạt tới qua ít nhất một bước và qua không hoặc nhiều bước

Hai quy ước cần được phân biệt:

\[
\boxed{T^+=\bigcup_{k\ge1}T^k,}
\]

\[
\boxed{T^*=\bigcup_{k\ge0}T^k.}
\]

- \(T^+\) biểu diễn đạt tới qua ít nhất một bước.
- \(T^*\) biểu diễn đạt tới qua 0 hoặc nhiều bước hữu hạn.

Ta có:

\[
T^*=\Delta_S\cup T^+.
\]

Trong bài, khi nói “đạt tới” mà không ghi khác, ta dùng \(T^*\).

### Một trạng thái có đạt tới chính nó không?

Luôn có \((s,s)\in T^*\), nhờ đường đi 0 bước.

Để có \((s,s)\in T^+\), cần một đường đi độ dài dương quay về \(s\), chẳng hạn một khuyên hoặc chu trình. Một trạng thái không có cạnh ra vẫn đạt tới chính nó theo \(T^*\).

## 5. Tính chất của quan hệ đạt tới

Quan hệ \(T^*\) có tính phản xạ vì chứa \(T^0\).

Nó có tính bắc cầu: nếu có đường đi hữu hạn từ \(s\) đến \(u\) và từ \(u\) đến \(t\), nối hai đường đó tạo một đường đi hữu hạn từ \(s\) đến \(t\).

Nó không bắt buộc đối xứng. Có thể đi từ trạng thái chờ sang trạng thái hoàn tất mà không có thao tác đi ngược.

\(T^+\) cũng bắc cầu vì nối hai đường đi dương vẫn cho đường đi dương, nhưng không bắt buộc phản xạ.

### Bao đóng phản xạ và bắc cầu

\(T^*\) là quan hệ phản xạ, bắc cầu nhỏ nhất chứa \(T\), theo quan hệ bao hàm.

Thật vậy, nó có các tính chất vừa nêu và chứa mọi cạnh một bước. Nếu một quan hệ \(Q\) khác phản xạ, bắc cầu và chứa \(T\), thì \(Q\) chứa cặp đầu–cuối của mọi đường đi hữu hạn: 0 bước do phản xạ, các bước dương do lặp áp dụng bắc cầu. Vậy:

\[
T^*\subseteq Q.
\]

Tương tự, \(T^+\) là quan hệ bắc cầu nhỏ nhất chứa \(T\). Đây là cách biến mô tả một bước thành mô tả toàn bộ khả năng đi qua nhiều bước.

## 6. Ví dụ đồ thị chuyển trạng thái

Cho:

\[
S=\{s_0,s_1,s_2,s_3,s_4,s_5\},
\qquad I=\{s_0\},
\]

với các bước chuyển:

\[
\begin{aligned}
T=\{&(s_0,s_1),(s_0,s_2),(s_1,s_3),\\
&(s_2,s_2),(s_2,s_3),(s_3,s_4),(s_4,s_3)\}.
\end{aligned}
\]

```mermaid
flowchart LR
    s0((s0)) --> s1((s1))
    s0 --> s2((s2))
    s1 --> s3((s3))
    s2 --> s2
    s2 --> s3
    s3 --> s4((s4))
    s4 --> s3
    s5((s5))
```

Một số nhận xét:

- \(s_4\) đạt tới từ \(s_0\) qua đường \(s_0\rightarrow s_1\rightarrow s_3\rightarrow s_4\).
- \(s_5\) không đạt tới từ \(s_0\), dù nó thuộc không gian trạng thái.
- \(s_0T^*s_0\) đúng do 0 bước, nhưng \(s_0T^+s_0\) sai vì không có đường đi dương quay về \(s_0\).
- \(s_3T^+s_3\) đúng qua chu trình \(s_3\rightarrow s_4\rightarrow s_3\).
- \(s_2T^+s_2\) đúng nhờ khuyên.

Các cặp của \(T\) chỉ mô tả cạnh trực tiếp. Chẳng hạn, \((s_0,s_4)\notin T\) nhưng \((s_0,s_4)\in T^*\).

## 7. Tập trạng thái đạt được từ tập ban đầu

Định nghĩa:

\[
\boxed{Reach(I)=
\{t\in S:\exists s\in I,\ (s,t)\in T^*\}.}
\]

Đây là một tập con của \(S\), khác kiểu đối tượng với quan hệ \(T^*\subseteq S\times S\).

Với ví dụ:

\[
Reach(\{s_0\})=\{s_0,s_1,s_2,s_3,s_4\}.
\]

Còn:

\[
Reach(\{s_3\})=\{s_3,s_4\},
\qquad
Reach(\{s_5\})=\{s_5\}.
\]

Nếu \(I=\varnothing\), không có trạng thái đầu để làm nhân chứng, nên \(Reach(I)=\varnothing\).

Nếu có nhiều trạng thái ban đầu, tập đạt được là hợp của các tập đạt được từ từng trạng thái đầu. Mỗi đường đi chỉ cần bắt đầu từ một phần tử của \(I\), không phải từ tất cả các phần tử cùng lúc.

## 8. Tính bằng mở rộng từng lớp

Với \(X\subseteq S\), đặt:

\[
Post(X)=\{t\in S:\exists s\in X,\ (s,t)\in T\}.
\]

Đây là tập trạng thái đi đến được sau đúng một bước từ một trạng thái của \(X\).

Bắt đầu:

\[
R_0=I,
\]

và lặp:

\[
R_{k+1}=R_k\cup Post(R_k).
\]

Khi đó \(R_k\) là các trạng thái đạt được sau nhiều nhất \(k\) bước từ \(I\). Chứng minh bằng quy nạp: cơ sở là 0 bước; mỗi lần mở rộng giữ các trạng thái cũ và thêm một bước từ chúng.

Với ví dụ:

| Lần mở rộng | Tập tích lũy |
|---|---|
| \(R_0\) | \(\{s_0\}\) |
| \(R_1\) | \(\{s_0,s_1,s_2\}\) |
| \(R_2\) | \(\{s_0,s_1,s_2,s_3\}\) |
| \(R_3\) | \(\{s_0,s_1,s_2,s_3,s_4\}\) |
| \(R_4\) | Giữ nguyên \(R_3\) |

Tổng quát:

\[
Reach(I)=\bigcup_{k\ge0}R_k.
\]

Nếu \(R_{k+1}=R_k\), tập đã đóng dưới bước chuyển và các lần sau không thêm trạng thái mới.

Với \(S\) hữu hạn, chuỗi tăng không thể thêm trạng thái mới mãi, nên đạt điểm ổn định sau hữu hạn lần mở rộng. Với \(S\) vô hạn, sự ổn định hữu hạn không được bảo đảm.

## 9. Đạt được là tập đóng nhỏ nhất chứa trạng thái đầu

Ta luôn có:

\[
I\subseteq Reach(I),
\]

và:

\[
Post(Reach(I))\subseteq Reach(I).
\]

Một trạng thái đầu đạt được qua 0 bước. Một bước từ trạng thái đã đạt được có thể nối vào đường đi hiện có, nên trạng thái mới cũng đạt được.

Nếu \(P\subseteq S\) thỏa:

\[
I\subseteq P,
\qquad Post(P)\subseteq P,
\]

thì:

\[
Reach(I)\subseteq P.
\]

Lý do là mọi đường đi bắt đầu trong \(P\), và từng bước đều giữ trạng thái ở trong \(P\). Có thể chứng minh chính xác bằng quy nạp theo độ dài đường đi.

Vậy \(Reach(I)\) là tập nhỏ nhất chứa \(I\) và đóng dưới các bước chuyển. Tính chất này là nền của phương pháp chứng minh bất biến mà không liệt kê từng trạng thái.

## 10. Tìm kiếm theo chiều rộng trên không gian hữu hạn

Nếu các trạng thái và các bước kế tiếp có thể được liệt kê hữu hạn, có thể tính tập đạt được bằng hàng đợi:

```text
seen = tập các trạng thái ban đầu
queue = hàng đợi chứa các trạng thái ban đầu

khi queue chưa rỗng:
    s = lấy phần tử đầu queue
    với mỗi trạng thái t kế tiếp trực tiếp của s:
        nếu t chưa thuộc seen:
            thêm t vào seen
            ghi predecessor[t] = s
            thêm t vào cuối queue

trả về seen
```

Tập `seen` ngăn một trạng thái được đưa vào hàng đợi lặp lại do chu trình hoặc khuyên.

### Vì sao mọi trạng thái được thêm đều đạt được?

Trạng thái đầu đạt được qua 0 bước. Mỗi trạng thái mới được thêm từ một cạnh đi ra của trạng thái đã biết đạt được. Nối cạnh đó vào đường đi cũ tạo một đường đi hợp lệ.

### Vì sao không bỏ sót trạng thái đạt được?

Xét một đường đi hữu hạn từ tập ban đầu. Trạng thái đầu được đưa vào hàng đợi. Khi một trạng thái trên đường được xử lý, trạng thái kế tiếp sẽ được ghi nhận hoặc đã có trong `seen`. Theo quy nạp trên vị trí trong đường, mọi trạng thái trên đường đều được tìm.

Trong một không gian hữu hạn, mỗi trạng thái được xử lý nhiều nhất một lần và mỗi tập trạng thái kế tiếp được duyệt đầy đủ, nên thuật toán kết thúc.

### Lưu một đường đi làm bằng chứng

Con trỏ `predecessor` cho phép dựng ngược một đường từ trạng thái được tìm về trạng thái đầu. Đảo thứ tự chuỗi đó để có bằng chứng đạt tới.

Tìm kiếm theo chiều rộng xử lý theo lớp số bước, nên lần tìm đầu cho đường ngắn nhất về số cạnh từ tập đầu. Đây là độ dài bước chuyển, không tự là thời gian hay chi phí tối thiểu nếu các bước có trọng số khác nhau.

## 11. Giới hạn khi không gian trạng thái vô hạn

Một chương trình có biến nguyên không bị chặn có thể tạo vô hạn trạng thái. Khi đó, việc mở rộng không tìm thêm được trạng thái lỗi sau một số bước chưa đủ chứng minh lỗi không thể đạt tới.

Tìm kiếm theo chiều rộng vẫn có thể tìm một đích đạt được ở độ sâu hữu hạn nếu mỗi trạng thái có hữu hạn trạng thái kế tiếp và việc liệt kê chúng kết thúc. Mỗi lớp khi ấy hữu hạn, nên cuối cùng có thể đến lớp chứa đích.

Nếu đích không đạt được, quá trình có thể tiếp tục mãi mà không cung cấp kết luận phủ định. Nếu ngay một trạng thái có vô hạn trạng thái kế tiếp hoặc việc sinh trạng thái kế tiếp không kết thúc, cần một cách tổ chức và những điều kiện khác; không được tự áp dụng bảo đảm của thuật toán hữu hạn.

Ngay cả không gian hữu hạn cũng có thể quá lớn để liệt kê thực tế. Bất biến và lập luận tổng quát giúp chứng minh tính chất trên nhiều trạng thái cùng lúc.

## 12. Kiểm tra tính an toàn

Cho \(Bad\subseteq S\) là tập trạng thái không được phép xuất hiện. Tính an toàn được phát biểu:

\[
\boxed{Reach(I)\cap Bad=\varnothing.}
\]

Nếu giao không rỗng, một đường đi từ trạng thái đầu đến phần tử của \(Bad\) là phản ví dụ cho tính an toàn.

Trong đồ thị ví dụ:

- Nếu \(Bad=\{s_5\}\), tập lỗi không đạt được từ \(s_0\).
- Nếu \(Bad=\{s_4\}\), đường \(s_0\rightarrow s_1\rightarrow s_3\rightarrow s_4\) bác bỏ tính an toàn.

Một cách chứng minh không cần liệt kê là tìm \(P\subseteq S\) sao cho:

\[
I\subseteq P,
\qquad Post(P)\subseteq P,
\qquad P\cap Bad=\varnothing.
\]

Hai điều đầu cho \(Reach(I)\subseteq P\); điều cuối loại trạng thái lỗi. Tập \(P\) có thể chứa cả trạng thái không thực sự đạt được, miễn là những điều kiện dùng trong chứng minh đều được đáp ứng.

## 13. Có đường đến mục tiêu khác với chắc chắn đến mục tiêu

Quan hệ đạt tới dùng lượng từ tồn tại: có một đường đi hữu hạn.

Trong ví dụ, \(s_4\) đạt được từ \(s_0\). Nhưng hệ thống cũng có thể đi:

\[
s_0\rightarrow s_2\rightarrow s_2\rightarrow s_2\rightarrow\cdots.
\]

Diễn tiến này không đến \(s_4\). Vì vậy có đường đến mục tiêu chưa bảo đảm mọi diễn tiến đều đến mục tiêu.

Muốn một bảo đảm trên mọi diễn tiến được phép, cần phát biểu yêu cầu mạnh hơn và xem các giả thiết về lựa chọn, lập lịch hoặc tiến triển. Không được đổi “có thể” thành “cuối cùng chắc chắn” chỉ từ một đường đi đã tìm được.

Tương tự, một trạng thái không có bước chuyển ra có thể là kết thúc thành công hoặc bế tắc, tùy ý nghĩa mô hình. Cần một tập trạng thái hoàn tất hoặc điều kiện thành công để phân biệt hai trường hợp.

## 14. Chu trình và sự kết thúc

Trong một không gian trạng thái hữu hạn, một diễn tiến vô hạn phải lặp lại một trạng thái, từ đó tạo chu trình đạt được.

Vì vậy, trong mô hình mà mỗi bước riêng lẻ kết thúc và mọi cạnh của \(T\) đều được phép chọn không kèm ràng buộc bổ sung, việc không có chu trình đạt được loại bỏ các diễn tiến vô hạn. Nếu có một chu trình đạt được, có thể đi đến chu trình rồi lặp nó vô hạn, nên tồn tại một diễn tiến không kết thúc.

Có chu trình không có nghĩa mọi diễn tiến đều không kết thúc. Một diễn tiến khác có thể thoát khỏi vùng chu trình nếu có cạnh phù hợp.

Trên không gian vô hạn, không có chu trình vẫn chưa đủ bảo đảm kết thúc. Mô hình:

\[
0\rightarrow1\rightarrow2\rightarrow3\rightarrow\cdots
\]

không lặp trạng thái nhưng có diễn tiến vô hạn. Khi đó một hàm biến thiên nhận giá trị trong miền có thứ tự thích hợp có thể cung cấp lập luận kết thúc mạnh hơn.

## 15. Khi lược bớt thông tin trạng thái

Một mô hình trừu tượng có thể gộp nhiều trạng thái cụ thể vào một trạng thái chung. Việc này làm mô hình nhỏ hơn, nhưng có thể tạo những đường đi chỉ tồn tại ở mức trừu tượng.

Ví dụ, trạng thái cụ thể là \(s_0,a,b,error\), chỉ có hai cạnh:

\[
s_0\rightarrow a,
\qquad b\rightarrow error.
\]

Nếu gộp \(a,b\) thành cùng một trạng thái \(X\), mô hình gộp có:

\[
s_0\rightarrow X\rightarrow error.
\]

Nhưng trong mô hình cụ thể, từ \(s_0\) chỉ đến \(a\), và \(a\) không có cạnh đến lỗi. Đường trừu tượng đã ghép bước vào \(a\) với bước ra vốn chỉ thuộc \(b\).

Vì vậy, một đường lỗi trong mô hình có gộp trạng thái cần được đối chiếu với các trạng thái cụ thể. Khi dùng phép trừu tượng để chứng minh an toàn, phải nêu rõ quan hệ giữa các bước và trạng thái lỗi của hai mô hình.

## 16. Những lỗi thường gặp

### Nhầm một bước với đạt tới

Một cặp không thuộc \(T\) vẫn có thể thuộc \(T^*\). Cần kiểm tra đường đi, không chỉ cạnh trực tiếp.

### Quên quy ước 0 bước

\(T^*\) luôn cho trạng thái đạt tới chính nó. \(T^+\) chỉ có điều đó khi có đường đi dương quay lại. Viết rõ ký hiệu để tránh lệch kết luận.

### Bỏ qua chu trình trong thuật toán duyệt

Không có tập đã gặp, chương trình có thể duyệt đi duyệt lại cùng trạng thái. Việc đồ thị hữu hạn không tự làm một đoạn code bỏ qua kiểm tra lặp kết thúc.

### Kiểm tra hữu hạn bước rồi kết luận không đạt được

Nếu không có một chặn đầy đủ hoặc một chứng minh bất biến, việc chưa tìm thấy đích sau \(k\) bước chỉ loại các đường trong phạm vi đã xét.

### Nhầm khả năng đạt tới với bảo đảm tiến triển

Một đường đi thành công chứng minh có một khả năng thành công. Bảo đảm cho mọi diễn tiến cần loại những lựa chọn có thể trì hoãn hoặc tránh mục tiêu mãi.

## 17. Bài tập có lời giải

### Bài 1: Trạng thái cô lập

Nếu \(s\) không có cạnh đi vào hoặc đi ra, \((s,s)\) thuộc \(T^*\) hay \(T^+\)?

**Lời giải:** Thuộc \(T^*\) qua 0 bước. Không thuộc \(T^+\) vì không có đường đi dương từ \(s\) quay về \(s\).

### Bài 2: Tập đạt được

Trong ví dụ chính, tìm \(Reach(\{s_3\})\).

**Lời giải:** \(\{s_3,s_4\}\). Từ \(s_3\) có thể đi sang \(s_4\) rồi quay lại, nhưng không có cạnh từ vùng này ra những trạng thái còn lại.

### Bài 3: Điểm ổn định

Nếu \(R_{k+1}=R_k\) trong phép lặp \(R_{k+1}=R_k\cup Post(R_k)\), vì sao các lần sau không thêm trạng thái?

**Lời giải:** Đẳng thức cho \(Post(R_k)\subseteq R_k\). Lần áp dụng tiếp trên cùng tập cũng tạo đúng tập đó. Bằng quy nạp, mọi lần sau đều bằng \(R_k\).

### Bài 4: Bất biến và an toàn

Cho \(I\subseteq P\), \(Post(P)\subseteq P\), \(P\cap Bad=\varnothing\). Kết luận gì?

**Lời giải:** Mọi trạng thái đạt được đều thuộc \(P\), do quy nạp theo đường đi. Vì \(P\) không chứa trạng thái lỗi, \(Reach(I)\cap Bad=\varnothing\).

### Bài 5: Có đường đến đích

Từ \(s_0T^*goal\), có thể kết luận mọi diễn tiến từ \(s_0\) cuối cùng vào `goal` không?

**Lời giải:** Không. Quan hệ đạt tới chỉ đòi có một đường. Một nhánh khác có thể dẫn vào chu trình và không bao giờ đến đích.

### Bài 6: Không có chu trình

Trên \(S=\mathbb N\), cho \(T=\{(n,n+1):n\in\mathbb N\}\). Quan hệ có chu trình không, và có diễn tiến vô hạn từ 0 không?

**Lời giải:** Không có chu trình vì mỗi bước tăng giá trị. Nhưng có diễn tiến vô hạn \(0,1,2,\ldots\). Giả thiết không gian hữu hạn là cần thiết cho lập luận dùng chu trình để phát hiện mọi khả năng chạy vô hạn.

## 18. Cách đặt câu hỏi đạt tới chính xác

Hãy xác định trạng thái chứa thông tin gì, cạnh biểu diễn bước nào, trạng thái đầu là gì và có cho phép 0 bước hay không. Sau đó phân biệt câu hỏi tìm một đường, tìm mọi trạng thái đạt được, loại trạng thái lỗi hay bảo đảm mọi diễn tiến đều đạt mục tiêu.

Khi các thành phần đó rõ ràng, quan hệ đạt tới trở thành một công cụ chính xác để nối đồ thị trạng thái với tìm kiếm, phản ví dụ và chứng minh bất biến. Kết luận khi ấy nói đúng về những hành vi mà mô hình và giả thiết thực sự bao phủ.