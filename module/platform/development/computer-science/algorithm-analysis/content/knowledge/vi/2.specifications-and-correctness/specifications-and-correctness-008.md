# Chứng minh bằng trao đổi trong thuật toán tham lam

Thuật toán tham lam xây dựng lời giải bằng cách lặp lại một lựa chọn có vẻ tốt nhất ở thời điểm hiện tại. Cách làm này thường đơn giản và hiệu quả, nhưng một lựa chọn tốt cục bộ chưa chắc dẫn đến lời giải tốt nhất toàn cục. Muốn kết luận thuật toán tham lam đúng, ta phải chứng minh rằng lựa chọn tham lam luôn có thể xuất hiện trong ít nhất một lời giải tối ưu.

**Lập luận trao đổi** (exchange argument) là một kỹ thuật chứng minh thường dùng cho mục tiêu đó. Ta bắt đầu từ một lời giải tối ưu bất kỳ, thay một quyết định của lời giải ấy bằng quyết định tham lam, rồi chứng minh phép thay thế vẫn tạo ra lời giải hợp lệ và không làm kết quả xấu đi. Lặp lại lập luận này cho các quyết định tiếp theo sẽ cho thấy thuật toán tham lam có thể tạo ra một lời giải tối ưu.

Bài học tập trung vào cách xây dựng và kiểm tra phép trao đổi, với hai ví dụ tiêu biểu: chọn hoạt động không giao nhau và thuật toán Kruskal tìm cây khung nhỏ nhất.

## 1. Vì sao thuật toán tham lam cần chứng minh?

Một thuật toán tham lam thường có ba thành phần:

1. Một tập các lựa chọn đang còn khả thi.
2. Một quy tắc chọn ứng viên được xem là tốt nhất theo tiêu chí cục bộ.
3. Một cách cập nhật trạng thái sau khi chấp nhận ứng viên, rồi tiếp tục cho đến khi dừng.

Ví dụ, khi chọn các hoạt động không trùng thời gian, ta có thể ưu tiên hoạt động kết thúc sớm nhất. Khi xây dựng cây khung nhỏ nhất, Kruskal ưu tiên cạnh có trọng số nhỏ nhất mà không tạo chu trình.

Các quy tắc này nghe hợp lý, nhưng trực giác không đủ để chứng minh tính đúng đắn. Một lựa chọn hiện tại có thể chiếm tài nguyên cần thiết cho nhiều lựa chọn có lợi hơn về sau. Thuật toán tham lam chỉ đúng khi quy tắc lựa chọn có một tính chất an toàn: ta có thể đưa lựa chọn đó vào một lời giải tối ưu mà không làm giảm chất lượng lời giải.

Cần phân biệt ba yêu cầu:

- **Tính khả thi:** lời giải tạo ra thỏa mãn mọi ràng buộc của bài toán.
- **Tính tối ưu:** lời giải khả thi đạt giá trị mục tiêu tốt nhất trong tất cả lời giải khả thi.
- **Tính đúng của thuật toán:** thuật toán dừng và trả về một lời giải đáp ứng yêu cầu, bao gồm cả tính khả thi và tính tối ưu nếu bài toán yêu cầu tối ưu.

Một chứng minh chỉ cho thấy thuật toán luôn tạo ra lời giải hợp lệ chưa đủ để kết luận lời giải đó tối ưu.

## 2. Ý tưởng của lập luận trao đổi

Giả sử bài toán cần tối thiểu hóa chi phí hoặc tối đa hóa lợi ích. Gọi:

- \(G\) là lời giải do thuật toán tham lam xây dựng.
- \(O\) là một lời giải tối ưu.
- \(g\) là lựa chọn tiếp theo của thuật toán tham lam.
- \(o\) là lựa chọn tương ứng trong lời giải tối ưu.

Ta tìm cách biến đổi \(O\) thành một lời giải tối ưu khác có chứa \(g\). Phép biến đổi đó được gọi là **trao đổi**.

Một phép trao đổi hợp lệ cần chứng minh hai điều:

1. Sau khi thay \(o\) bằng \(g\), mọi ràng buộc của bài toán vẫn được thỏa mãn.
2. Giá trị mục tiêu của lời giải mới không xấu hơn lời giải cũ.

Vì \(O\) đã tối ưu, nếu lời giải mới có giá trị không xấu hơn \(O\) thì lời giải mới cũng phải tối ưu. Như vậy, ta chứng minh được tồn tại một lời giải tối ưu có chứa lựa chọn tham lam \(g\).

Sau đó, ta cố định lựa chọn \(g\), xét phần bài toán còn lại và áp dụng lập luận tương tự. Khi thuật toán kết thúc, lời giải tham lam phải trùng với một lời giải tối ưu.

### 2.1. Khuôn mẫu chứng minh

Một chứng minh bằng trao đổi thường có cấu trúc sau:

1. **Chọn lời giải tối ưu:** lấy một lời giải tối ưu bất kỳ \(O\). Nếu có nhiều lời giải tối ưu, ta được quyền chọn một lời giải thuận tiện cho lập luận.
2. **Xác định điểm khác nhau đầu tiên:** so sánh quyết định của thuật toán tham lam với quyết định tương ứng trong \(O\).
3. **Thực hiện phép trao đổi:** thay quyết định của \(O\) bằng quyết định tham lam.
4. **Kiểm tra tính khả thi:** chứng minh các ràng buộc vẫn được giữ nguyên sau khi thay thế.
5. **So sánh giá trị mục tiêu:** chứng minh lời giải sau trao đổi có giá trị bằng hoặc tốt hơn.
6. **Lặp lại hoặc quy nạp:** chứng minh có thể giữ nguyên các quyết định tham lam đã chọn và tiếp tục trao đổi ở bước sau.
7. **Kết luận:** khi không còn quyết định nào, lời giải do thuật toán tạo ra là tối ưu.

Điểm quan trọng nhất thường nằm ở bước 4 và bước 5. Nếu chỉ nói rằng lựa chọn tham lam “có vẻ tốt hơn”, ta chưa chứng minh được phép trao đổi.

### 2.2. Trao đổi phải giữ nguyên phần lời giải còn lại

Một phép thay thế có thể làm thay đổi những lựa chọn phía sau. Chẳng hạn, thay một hoạt động bằng hoạt động khác có thời điểm kết thúc muộn hơn có thể khiến một hoạt động tiếp theo không còn tương thích.

Vì vậy, ta phải kiểm tra ảnh hưởng của phép trao đổi lên toàn bộ phần lời giải còn lại. Với bài toán chọn hoạt động, ta dùng hoạt động kết thúc sớm hơn để bảo đảm mọi hoạt động vốn bắt đầu sau hoạt động cũ vẫn có thể bắt đầu sau hoạt động mới.

Với bài toán cây khung nhỏ nhất, ta thay cạnh trên một chu trình bằng cạnh được thuật toán chọn và chứng minh cấu trúc vẫn là cây khung.

Không có một phép trao đổi dùng chung cho mọi bài toán. Phép trao đổi phải xuất phát từ ràng buộc và hàm mục tiêu cụ thể.

## 3. Ví dụ chính: chọn nhiều hoạt động không giao nhau nhất

### 3.1. Phát biểu bài toán

Có \(n\) hoạt động. Mỗi hoạt động \(i\) có:

- Thời điểm bắt đầu \(s_i\).
- Thời điểm kết thúc \(f_i\), với \(s_i < f_i\).

Ta cần chọn số lượng hoạt động lớn nhất sao cho không có hai hoạt động được chọn nào trùng thời gian.

Quy ước mỗi hoạt động chiếm khoảng thời gian nửa mở \([s_i,f_i)\). Vì vậy, nếu hoạt động \(i\) kết thúc đúng lúc hoạt động \(j\) bắt đầu, tức là \(f_i \leq s_j\), hai hoạt động vẫn tương thích.

Mục tiêu là tối đa hóa số hoạt động được chọn:

\[
\max |A|
\]

với \(A\) là tập hoạt động đôi một tương thích.

### 3.2. Quy tắc tham lam

Ta chọn hoạt động có thời điểm kết thúc sớm nhất trong số các hoạt động còn tương thích với những hoạt động đã chọn.

Lý do trực giác: hoạt động kết thúc sớm để lại khoảng thời gian còn lại dài hơn cho các hoạt động tiếp theo. Tuy nhiên, trực giác này chỉ gợi ý một chiến lược; phần tiếp theo sẽ chứng minh chiến lược đó tối ưu.

Thuật toán:

1. Sắp xếp các hoạt động theo thời điểm kết thúc tăng dần.
2. Chọn hoạt động đầu tiên.
3. Duyệt các hoạt động còn lại theo thứ tự đã sắp xếp.
4. Chọn hoạt động \(i\) nếu \(s_i \geq f_{\text{last}}\), trong đó \(f_{\text{last}}\) là thời điểm kết thúc của hoạt động được chọn gần nhất.
5. Cập nhật \(f_{\text{last}} = f_i\) và tiếp tục.

Mã giả:

~~~text
sort activities by increasing finish time

selected = []
lastFinish = -infinity

for activity in activities:
    if activity.start >= lastFinish:
        selected.append(activity)
        lastFinish = activity.finish

return selected
~~~

### 3.3. Ví dụ chạy thuật toán

Xét các hoạt động sau:

| Hoạt động | Bắt đầu | Kết thúc |
|---|---:|---:|
| A | 1 | 3 |
| B | 2 | 5 |
| C | 3 | 4 |
| D | 4 | 7 |
| E | 6 | 8 |
| F | 7 | 9 |
| G | 8 | 10 |

Theo thời điểm kết thúc tăng dần, thứ tự xét là A, C, B, D, E, F, G.

- Chọn A vì đây là hoạt động kết thúc sớm nhất. **lastFinish = 3**.
- Chọn C vì C bắt đầu lúc 3, đúng thời điểm A kết thúc. **lastFinish = 4**.
- B bị bỏ qua vì bắt đầu lúc 2, trước khi C kết thúc.
- Chọn D vì D bắt đầu lúc 4. **lastFinish = 7**.
- E bị bỏ qua vì bắt đầu lúc 6, trước khi D kết thúc.
- Chọn F vì F bắt đầu lúc 7. **lastFinish = 9**.
- G bị bỏ qua vì bắt đầu lúc 8, trước khi F kết thúc.

Thuật toán trả về tập \(\{A,C,D,F\}\), gồm bốn hoạt động tương thích.

### 3.4. Chứng minh bằng trao đổi

Ta chứng minh rằng thuật toán chọn hoạt động kết thúc sớm nhất luôn tạo ra một tập có số lượng hoạt động lớn nhất.

**Bước 1: Xét lựa chọn đầu tiên.**

Gọi \(g_1\) là hoạt động mà thuật toán tham lam chọn đầu tiên. Theo quy tắc, \(g_1\) có thời điểm kết thúc nhỏ nhất trong tất cả hoạt động:

\[
f_{g_1} \leq f_i
\]

với mọi hoạt động \(i\).

Lấy \(O\) là một lời giải tối ưu bất kỳ. Sắp xếp các hoạt động trong \(O\) theo thứ tự thời gian; gọi hoạt động đầu tiên là \(o_1\).

Vì \(g_1\) kết thúc sớm nhất nên:

\[
f_{g_1} \leq f_{o_1}.
\]

Nếu \(g_1\) đã thuộc \(O\), ta không cần thay đổi gì. Nếu chưa, ta tạo lời giải \(O'\) bằng cách thay \(o_1\) bằng \(g_1\).

Ta cần chứng minh \(O'\) vẫn khả thi. Do các hoạt động trong \(O\) không giao nhau và \(o_1\) là hoạt động đầu tiên, mọi hoạt động còn lại trong \(O\) đều bắt đầu tại hoặc sau \(f_{o_1}\). Mà:

\[
f_{g_1} \leq f_{o_1}.
\]

Do đó, mọi hoạt động còn lại cũng bắt đầu tại hoặc sau thời điểm \(g_1\) kết thúc. Chúng vẫn tương thích với \(g_1\).

Phép thay thế không làm thay đổi số lượng hoạt động. Vì \(O\) tối ưu, \(O'\) cũng là lời giải tối ưu. Ta đã chứng minh rằng **tồn tại một lời giải tối ưu có chứa lựa chọn tham lam đầu tiên \(g_1\)**.

**Bước 2: Xét các lựa chọn tiếp theo.**

Giả sử thuật toán đã chọn được \(k\) hoạt động đầu tiên:

\[
g_1,g_2,\ldots,g_k.
\]

Theo lập luận quy nạp, giả sử tồn tại một lời giải tối ưu \(O_k\) chứa toàn bộ \(k\) hoạt động này.

Các hoạt động tham lam này cũng phải là một tiền tố theo thứ tự thời gian của \(O_k\). Không thể có hoạt động của \(O_k\) đứng trước \(g_1\), vì \(g_1\) có thời điểm kết thúc nhỏ nhất toàn cục. Cũng không thể có hoạt động \(x\) của \(O_k\) nằm giữa \(g_{j-1}\) và \(g_j\): khi đó \(x\) tương thích với tiền tố \(g_1,\ldots,g_{j-1}\), đồng thời \(f_x \leq s_{g_j} < f_{g_j}\), trái với quy tắc chọn \(g_j\) có thời điểm kết thúc nhỏ nhất trong các hoạt động tương thích với tiền tố đó. Vì vậy, phần còn lại của \(O_k\) (nếu có) nằm sau \(g_k\).

Xét phần còn lại của \(O_k\). Nếu phần này không rỗng, gọi hoạt động đầu tiên trong phần còn lại là \(o\).

Thuật toán tham lam chọn hoạt động \(g_{k+1}\) có thời điểm kết thúc sớm nhất trong các hoạt động tương thích với tiền tố:

\[
g_1,g_2,\ldots,g_k.
\]

Vì \(o\) cũng tương thích với tiền tố đó, ta có:

\[
f_{g_{k+1}} \leq f_o.
\]

Ta thay \(o\) bằng \(g_{k+1}\). Mọi hoạt động đứng sau \(o\) trong \(O_k\) đều bắt đầu tại hoặc sau \(f_o\). Do \(f_{g_{k+1}} \leq f_o\), chúng vẫn tương thích với hoạt động mới.

Vậy phép trao đổi giữ nguyên tính khả thi và số lượng hoạt động. Lời giải mới vẫn tối ưu, đồng thời chứa \(k+1\) lựa chọn tham lam đầu tiên.

**Bước 3: Kết luận.**

Theo quy nạp, sau mỗi bước chọn, luôn tồn tại một lời giải tối ưu chứa toàn bộ tiền tố mà thuật toán tham lam đã chọn.

Khi thuật toán dừng, không còn hoạt động nào tương thích với hoạt động được chọn cuối cùng. Nếu một lời giải tối ưu chứa tiền tố tham lam vẫn còn hoạt động bổ sung, hoạt động tiếp theo đó phải tương thích với tiền tố và thuật toán đã có thể chọn nó. Điều này mâu thuẫn với điều kiện dừng.

Vì vậy, lời giải tối ưu đang xét chỉ gồm các hoạt động tham lam đã chọn. Thuật toán tham lam trả về một lời giải tối ưu.

### 3.5. Độ phức tạp

Với \(n\) hoạt động:

- Sắp xếp theo thời điểm kết thúc cần \(O(n\log n)\) thời gian.
- Duyệt danh sách và kiểm tra tương thích cần \(O(n)\) thời gian.
- Danh sách kết quả có thể chứa tối đa \(n\) hoạt động.

Tổng thời gian là \(O(n\log n)\), bộ nhớ phụ tùy cách cài đặt sắp xếp và lưu kết quả. Nếu đầu vào đã được sắp xếp theo thời điểm kết thúc, bước chọn chỉ cần \(O(n)\) thời gian.

Phân tích độ phức tạp cho biết chi phí thực thi. Chứng minh trao đổi ở trên trả lời một câu hỏi khác: vì sao kết quả có số lượng hoạt động lớn nhất. Hai phần bổ sung cho nhau khi đánh giá một thuật toán.

## 4. Ví dụ thứ hai: chứng minh lựa chọn của Kruskal

Lập luận trao đổi cũng áp dụng cho bài toán cây khung nhỏ nhất.

### 4.1. Bài toán và quy tắc tham lam

Cho đồ thị vô hướng, liên thông, có trọng số cạnh. Cây khung là một tập cạnh nối tất cả đỉnh và không chứa chu trình. Cây khung nhỏ nhất (MST) là cây khung có tổng trọng số cạnh nhỏ nhất.

Thuật toán Kruskal sắp xếp cạnh theo trọng số tăng dần. Nó lần lượt xét từng cạnh và thêm cạnh vào rừng hiện tại nếu cạnh đó nối hai thành phần liên thông khác nhau, tức là không tạo chu trình.

### 4.2. Bất biến cần chứng minh

Ta chứng minh bất biến sau:

**Sau mỗi lần Kruskal thêm cạnh, rừng cạnh đã chọn là tập con của ít nhất một cây khung nhỏ nhất.**

Ban đầu, rừng rỗng là tập con của mọi cây khung nhỏ nhất, nên bất biến đúng.

Giả sử bất biến đúng trước khi thuật toán chọn cạnh \(e\). Gọi \(F\) là rừng hiện tại và \(T\) là một cây khung nhỏ nhất chứa mọi cạnh trong \(F\).

Nếu \(e\) đã thuộc \(T\), bất biến tiếp tục đúng sau khi thêm \(e\) vào \(F\).

Nếu \(e\) chưa thuộc \(T\), thêm \(e\) vào \(T\) sẽ tạo ra một chu trình. Trên đường đi trong \(T\) nối hai đầu mút của \(e\), phải có một cạnh \(f\) nối hai thành phần khác nhau của rừng \(F\). Nếu không có cạnh như vậy, hai đầu mút của \(e\) đã nằm trong cùng một thành phần của \(F\), trái với điều kiện Kruskal chỉ chọn cạnh nối hai thành phần khác nhau.

Vì \(f\) nối hai thành phần khác nhau của \(F\), cạnh \(f\) không thuộc \(F\) và là một cạnh có thể được thêm vào rừng mà không tạo chu trình. Do Kruskal chọn cạnh có trọng số nhỏ nhất trong các cạnh còn khả thi:

\[
w(e) \leq w(f).
\]

Ta tạo cây \(T'\) bằng cách bỏ \(f\) khỏi \(T \cup \{e\}\). Vì đã bỏ một cạnh trên chu trình, \(T'\) vẫn liên thông và không có chu trình; do đó \(T'\) là cây khung.

Tổng trọng số thỏa mãn:

\[
w(T') = w(T) + w(e) - w(f) \leq w(T).
\]

Nhưng \(T\) đã là cây khung nhỏ nhất, nên không thể tồn tại cây khung có trọng số nhỏ hơn. Suy ra \(T'\) cũng là cây khung nhỏ nhất. Hơn nữa, \(T'\) chứa toàn bộ cạnh trong \(F\) và cạnh \(e\).

Bất biến được duy trì sau khi thêm \(e\). Khi Kruskal kết thúc trên đồ thị liên thông, rừng đã chọn là một cây khung. Vì nó là tập con của một cây khung nhỏ nhất và bản thân nó cũng đã là cây khung, nó phải là cây khung nhỏ nhất.

### 4.3. Phép trao đổi trong ví dụ Kruskal

Trong chứng minh trên:

- Cạnh \(e\) là lựa chọn tham lam.
- Cạnh \(f\) là cạnh trong cây khung tối ưu hiện tại cần được thay thế.
- Chu trình tạo ra khi thêm \(e\) cho biết có thể bỏ cạnh nào để giữ cấu trúc cây.
- Điều kiện chọn cạnh nhỏ nhất bảo đảm \(w(e) \leq w(f)\).
- Sau khi trao đổi, ta vẫn có cây khung và tổng trọng số không tăng.

Đây là cùng một cấu trúc lập luận như bài toán chọn hoạt động: bắt đầu từ một lời giải tối ưu, thay một quyết định bằng lựa chọn tham lam, rồi chứng minh lời giải mới vẫn hợp lệ và không kém tối ưu.

## 5. Khi nào phép trao đổi là hợp lệ?

Trước khi chấp nhận một chứng minh trao đổi, hãy kiểm tra các điểm sau.

### 5.1. Xác định đúng đối tượng được thay

Phải chỉ rõ lựa chọn nào trong lời giải tối ưu sẽ được thay bằng lựa chọn tham lam. Nếu không xác định được đối tượng trao đổi, lập luận dễ trở thành mô tả trực giác.

### 5.2. Chứng minh mọi ràng buộc vẫn được giữ

Hãy xem xét toàn bộ điều kiện của bài toán:

- Có tạo ra hoạt động bị trùng thời gian không?
- Có tạo chu trình trong cây hoặc đồ thị không?
- Có vượt quá dung lượng hoặc ngân sách không?
- Có vi phạm thứ tự phụ thuộc giữa các công việc không?

Chỉ kiểm tra điều kiện cục bộ của lựa chọn mới là chưa đủ.

### 5.3. So sánh đúng hàm mục tiêu

Với bài toán tối đa hóa, cần chứng minh giá trị sau trao đổi không giảm. Với bài toán tối thiểu hóa, cần chứng minh chi phí không tăng.

Nếu phép trao đổi giữ nguyên giá trị mục tiêu, lời giải mới chắc chắn vẫn tối ưu. Nếu giá trị tốt hơn lời giải tối ưu cũ, ta đã tạo ra một mâu thuẫn với giả định lời giải cũ tối ưu; trong một chứng minh đúng, trường hợp này không thể xảy ra.

### 5.4. Duy trì khả năng trao đổi ở bước tiếp theo

Một phép trao đổi đầu tiên thành công chưa đủ để chứng minh toàn bộ thuật toán. Ta cần một lập luận lặp lại được: sau khi cố định lựa chọn tham lam hiện tại, phần bài toán còn lại vẫn có thể giải bằng cùng quy tắc hoặc cùng kiểu chứng minh.

Đây là lý do nhiều chứng minh dùng quy nạp hoặc một bất biến về tiền tố đã chọn.

### 5.5. Xử lý trường hợp có nhiều lựa chọn cùng tốt

Nếu nhiều ứng viên có cùng thời điểm kết thúc hoặc cùng trọng số, thuật toán có thể chọn bất kỳ ứng viên nào theo quy tắc phá hòa. Chứng minh phải dùng quan hệ không nghiêm ngặt như \(f_g \leq f_o\) hoặc \(w(e) \leq w(f)\), thay vì giả định lựa chọn tham lam luôn duy nhất.

## 6. Những sai lầm thường gặp

**Cho rằng lựa chọn có vẻ tốt nhất đương nhiên an toàn.** Một ứng viên tốt theo tiêu chí cục bộ có thể làm mất nhiều cơ hội ở các bước sau. Cần chứng minh có thể thay lựa chọn của một lời giải tối ưu bằng ứng viên đó.

**Chỉ chứng minh lựa chọn tham lam là khả thi.** Khả thi không đồng nghĩa với tối ưu. Phải chứng minh giá trị mục tiêu không xấu đi sau trao đổi.

**Không kiểm tra phần lời giải còn lại.** Thay một hoạt động hoặc cạnh có thể ảnh hưởng đến các lựa chọn phía sau. Chứng minh cần chỉ ra vì sao phần còn lại vẫn hợp lệ.

**Chỉ so sánh hai ứng viên.** Việc \(g\) tốt hơn \(o\) theo một tiêu chí chưa đủ. Cần giải thích phép thay \(o\) bằng \(g\) tác động ra sao đến toàn bộ lời giải.

**Dùng một ví dụ để thay cho chứng minh.** Ví dụ giúp minh họa, nhưng không bao phủ tất cả đầu vào hợp lệ. Chứng minh phải dựa trên các điều kiện tổng quát.

**Bỏ qua điều kiện dừng.** Sau khi chứng minh mỗi tiền tố tham lam có thể xuất hiện trong một lời giải tối ưu, vẫn cần kết luận khi thuật toán kết thúc thì lời giải tham lam đã đầy đủ và tối ưu.

**Nhầm phân tích trao đổi với phân tích độ phức tạp.** Lập luận trao đổi chứng minh chất lượng lời giải. Nó không tự động cho biết thời gian hoặc bộ nhớ của thuật toán; các tài nguyên đó cần được phân tích riêng.

## 7. Trao đổi và các cách chứng minh tham lam khác

Trao đổi là một kỹ thuật phổ biến, nhưng không phải cách duy nhất để chứng minh thuật toán tham lam.

- **Chứng minh bằng bất biến:** chỉ ra một mệnh đề luôn đúng trước và sau mỗi bước. Trong chứng minh Kruskal, bất biến là rừng đã chọn luôn nằm trong một cây khung nhỏ nhất.
- **Chứng minh “đi trước” (stays ahead):** so sánh tiến độ của lời giải tham lam với tiến độ của một lời giải tối ưu sau mỗi bước. Ta chứng minh lời giải tham lam luôn đạt ít nhất cùng mức tiến triển theo một đại lượng thích hợp.
- **Quy nạp trên kích thước bài toán:** chứng minh lựa chọn đầu tiên an toàn, rồi phần bài toán còn lại có cùng cấu trúc và có thể áp dụng giả thiết quy nạp.

Các kỹ thuật có thể kết hợp. Một chứng minh trao đổi thường dùng quy nạp để duy trì tiền tố tham lam trong một lời giải tối ưu; một chứng minh bất biến có thể dùng chính phép trao đổi để chứng minh bước cập nhật giữ được bất biến.

## 8. Quy trình tự xây dựng chứng minh trao đổi

Khi gặp một thuật toán tham lam, hãy thực hiện lần lượt:

1. Viết rõ hàm mục tiêu: cần tối đa hóa hay tối thiểu hóa đại lượng nào?
2. Nêu chính xác tập lựa chọn khả thi ở mỗi bước.
3. Phát biểu quy tắc tham lam bằng một tiêu chí có thể kiểm tra.
4. Chọn một lời giải tối ưu bất kỳ và sắp xếp các quyết định theo thứ tự phù hợp.
5. Tìm quyết định đầu tiên khác với quyết định tham lam.
6. Xác định phần tử hoặc cấu trúc có thể thay thế để đưa lựa chọn tham lam vào lời giải tối ưu.
7. Chứng minh lời giải sau thay thế vẫn thỏa mãn mọi ràng buộc.
8. Chứng minh giá trị mục tiêu không xấu đi.
9. Thiết lập quy nạp hoặc bất biến để lặp lại phép trao đổi.
10. Kết nối điều kiện dừng với kết luận rằng thuật toán đã tạo ra lời giải tối ưu.

Nếu không tìm được phép trao đổi bảo toàn tính khả thi, đó là dấu hiệu cần xem lại quy tắc tham lam hoặc tìm một kỹ thuật chứng minh khác. Không nên bỏ qua một ràng buộc khó xử lý chỉ để giữ nguyên trực giác ban đầu.

## 9. Câu hỏi tự kiểm tra

1. Vì sao chứng minh một lựa chọn tham lam là khả thi chưa đủ để chứng minh thuật toán tối ưu?
2. Trong bài toán chọn hoạt động, tại sao thời điểm kết thúc sớm hơn bảo đảm các hoạt động phía sau vẫn tương thích sau phép trao đổi?
3. Trong chứng minh Kruskal, cạnh \(f\) được chọn trên chu trình có vai trò gì? Vì sao có thể thay \(f\) bằng \(e\)?
4. Nếu hai ứng viên có cùng giá trị theo tiêu chí tham lam, chứng minh cần điều chỉnh như thế nào?
5. Sau khi chứng minh mỗi tiền tố tham lam có thể nằm trong một lời giải tối ưu, cần lập luận gì ở bước kết thúc?

Một chứng minh trao đổi tốt luôn trả lời được ba câu hỏi cốt lõi: ta thay quyết định nào, vì sao lời giải vẫn hợp lệ, và vì sao chất lượng lời giải không giảm. Khi ba điểm này được thiết lập cho từng bước, trực giác tham lam được chuyển thành một lập luận toán học về tính tối ưu.

