# Xử lý nhiều chuỗi bằng ký tự phân cách an toàn

## 1. Ghép nhiều chuỗi là một phép mô hình hóa

Cho ba văn bản:

~~~text
banana
ananas
nana
~~~

Cần tìm chuỗi con dài nhất xuất hiện trong cả ba. Một hướng giải là ghép các văn bản thành một dãy rồi xây suffix array và LCP.

Tuy nhiên, ghép trực tiếp:

~~~text
bananaanan anana...
~~~

không giữ ranh giới văn bản. Một đoạn con của dãy ghép có thể đi từ cuối văn bản này sang đầu văn bản kế tiếp, dù đoạn đó không thuộc bất kỳ văn bản gốc nào.

Thêm ký tự phân cách giúp biểu diễn ranh giới, nhưng phải trả lời ba câu hỏi:

1. Dấu phân cách có thể trùng dữ liệu thật không?
2. Các văn bản có cần các dấu phân cách khác nhau không?
3. Những thuật toán phía sau có được phép đi qua ranh giới không?

Chỉ viết `S1 + "#" + S2` chưa đủ để chứng minh lời giải đúng.

Bài này xây dựng một cách mã hóa an toàn cho nhiều chuỗi, giữ thông tin nguồn của mỗi vị trí, rồi áp dụng cho:

- LCP giữa các đoạn thuộc nhiều văn bản.
- Chuỗi con chung dài nhất của ít nhất k văn bản khác nhau.
- Đếm nội dung chuỗi con khác nhau của hợp nhiều văn bản.
- Kiểm tra và loại các kết quả đi qua ranh giới.

## 2. Quy ước và phạm vi

Có D văn bản:

\[
S_0,S_1,\ldots,S_{D-1}.
\]

Gọi:

\[
L=\sum_{d=0}^{D-1}|S_d|
\]

là tổng số phần tử dữ liệu thật.

Trong bài:

- Chỉ số văn bản và chỉ số ký tự bắt đầu từ 0.
- Đoạn \([l,r)\) gồm các vị trí l đến r-1.
- Văn bản có thể rỗng.
- Đếm “xuất hiện trong k văn bản” là đếm **k ID văn bản khác nhau**.
- Các lần xuất hiện có thể chồng lấn.
- Hai văn bản có nội dung giống nhau vẫn là hai ID khác nhau.
- Chương trình minh họa đọc các dòng ASCII in được, có cả dấu cách.

Mã hóa tổng quát còn áp dụng được cho dữ liệu byte rộng hơn nếu cách đọc đầu vào giữ đúng các byte đó.

### 2.1. Văn bản khác nhau không có nghĩa nội dung phải khác nhau

Nếu S0 = abc và S1 = abc, chuỗi abc xuất hiện trong hai văn bản theo ID.

Ngược lại, nếu chỉ S0 = aaaaa chứa nhiều lần aa, điều đó vẫn chỉ đóng góp một văn bản cho câu hỏi “bao nhiêu văn bản chứa aa”.

Không dùng số hậu tố hoặc số lần xuất hiện thay cho số ID nguồn khác nhau.

### 2.2. Chuỗi rỗng

Chuỗi rỗng là chuỗi con của mọi văn bản theo quy ước thông thường. Khi không có chuỗi con **không rỗng** thỏa điều kiện, chương trình trả độ dài 0 và một dòng kết quả rỗng.

Các thống kê số lần của mẫu rỗng cần quy tắc riêng theo từng văn bản, thường là \(|S_d|+1\). Không đếm bằng số dấu phân cách trong dãy ghép.

## 3. Vì sao ghép trực tiếp làm xuất hiện đoạn không hợp lệ?

Giả sử:

~~~text
S0 = ab
S1 = cd
~~~

Ghép trực tiếp thành abcd tạo các đoạn:

~~~text
bc
abc
bcd
abcd
~~~

đi qua ranh giới giữa S0 và S1. Chúng không là chuỗi con của bất kỳ văn bản gốc nào.

Một thuật toán chỉ biết dãy ghép không thể tự phân biệt các đoạn đó với đoạn hợp lệ.

Cần một cách làm để:

- Ranh giới không bị xem như ký tự dữ liệu.
- Kết quả ứng viên không chứa ranh giới.
- Vị trí kết quả được đổi về đúng ID và offset gốc.

### 3.1. Có thêm dấu # vẫn cần kiểm tra miền dữ liệu

Nếu dữ liệu có thể chứa `#`, nó không thể vừa là ký tự thật vừa là dấu ranh giới duy nhất mà thuật toán cần phân biệt.

Ví dụ:

~~~text
S0 = a#b
S1 = x#b
~~~

Chuỗi `#b` là một nội dung hợp lệ cần được tìm. Không được xóa mọi `#` hoặc cấm mọi đoạn chứa `#` chỉ vì đã chọn nó làm dấu phân cách.

Một ký tự nhìn có vẻ đặc biệt trong mã nguồn không tự nằm ngoài bảng chữ cái của đề.

### 3.2. Byte NUL không luôn là lựa chọn an toàn

Nếu đề cho mọi byte 0 đến 255, không có byte nào được bảo đảm vắng mặt.

`std::string` có thể chứa NUL, nên không dùng “byte 0 thường không có trong văn bản” làm một chứng minh cho dữ liệu tổng quát.

Khi cần thêm nhiều ký hiệu riêng mà bảng byte đã đầy, mở rộng sang dãy số nguyên là cách rõ ràng hơn.

## 4. Mã hóa dữ liệu và dấu phân cách vào hai miền rời nhau

Dùng `vector<int>` thay vì cố nhét mọi ký hiệu vào char.

Với D văn bản, chọn:

- Dấu phân cách của văn bản d là số d+1, trong miền 1 đến D.
- Mỗi byte dữ liệu b trong miền 0 đến 255 được mã hóa thành:

\[
\operatorname{code}(b)=D+1+b.
\]

Mã dữ liệu nằm trong:

\[
[D+1,D+256].
\]

Dãy ghép là:

\[
X=
\operatorname{code}(S_0),1,\
\operatorname{code}(S_1),2,\
\ldots,\
\operatorname{code}(S_{D-1}),D.
\]

Độ dài:

\[
N=L+D.
\]

### 4.1. Ba tính chất của cách mã hóa

1. Không mã dữ liệu nào bằng mã phân cách.
2. Mỗi dấu phân cách xuất hiện đúng một lần trong toàn dãy.
3. Mọi dấu phân cách nhỏ hơn mọi mã dữ liệu.

Tính chất 1 phân biệt ranh giới với nội dung.

Tính chất 2 làm hai hậu tố bắt đầu ở hai vị trí khác nhau không thể cùng khớp qua một dấu phân cách.

Tính chất 3 thuận tiện cho thứ tự suffix array: các hậu tố bắt đầu tại dấu phân cách đứng trước mọi hậu tố bắt đầu bằng dữ liệu. Nó cũng giữ việc một hậu tố hữu hạn ngắn hơn đứng trước một phần mở rộng cùng tiền tố.

### 4.2. Phải chuyển byte qua unsigned char

Trong C++:

~~~cpp
int code = documentCount + 1
    + static_cast<unsigned char>(ch);
~~~

Trên môi trường char mang dấu, chuyển trực tiếp một byte lớn thành int có thể cho giá trị âm. Điều đó có thể làm mã dữ liệu rơi vào miền phân cách hoặc phá thứ tự mong muốn.

Phép cộng một hằng số vào mã byte giữ thứ tự mã byte giữa các ký tự dữ liệu.

Nếu đề dùng một thứ tự ký hiệu khác, cần một ánh xạ có thứ tự tương ứng trước khi thêm miền phân cách.

### 4.3. Nếu thuật toán SA cần một sentinel cuối toàn cục

Một số cách xây suffix array dựa trên sắp xếp dịch vòng cần thêm một ký hiệu cuối duy nhất, nhỏ hơn tất cả ký hiệu khác.

Có thể dành số 0 cho sentinel toàn cục, vì dữ liệu và các phân cách đã dùng miền dương.

Tuy nhiên:

- Sentinel cuối toàn cục là một vai trò khác với phân cách giữa các văn bản.
- Cần ghi owner = -1 cho nó.
- Cần bỏ hậu tố sentinel khỏi tập hậu tố dữ liệu.
- Tổng độ dài lúc đó tăng thêm 1.

Chương trình ở bài dùng nhân đôi trên hậu tố với hạng ngoài dãy bằng -1, nên không thêm sentinel toàn cục. Không tự thêm hoặc bỏ 0 khi đổi cách xây SA mà quên điều chỉnh metadata.

## 5. Vì sao phân cách riêng chặn LCP qua ranh giới?

Xét hai hậu tố bắt đầu ở hai vị trí dữ liệu khác nhau. Giả sử chúng có phần đầu chung tới một dấu phân cách.

Ở vị trí đầu tiên một bên chạm phân cách:

- Nếu bên kia còn là dữ liệu, hai mã khác nhau.
- Nếu bên kia cũng là phân cách của văn bản khác, hai mã khác nhau.
- Nếu cả hai là cùng dấu phân cách duy nhất, hai vị trí tuyệt đối đang so phải bằng nhau. Với cùng offset so sánh, điều đó buộc hai điểm bắt đầu bằng nhau, trái giả thiết.

Vì vậy, LCP của hai hậu tố **khác vị trí** bắt đầu bằng dữ liệu không thể chứa dấu phân cách.

Nó không vượt số ký tự còn lại trong mỗi văn bản.

### 5.1. Cùng vị trí vẫn cần giới hạn riêng

LCP của một hậu tố với chính nó trong dãy X là toàn phần dãy còn lại, gồm cả phân cách và các văn bản sau.

Do đó, nếu giao diện cho so một vị trí với chính nó, kết quả hợp lệ trong văn bản gốc phải được cắt bởi số ký tự còn lại của văn bản đó.

Không áp chứng minh “phân cách duy nhất chặn LCP” cho cùng một hậu tố: chứng minh trên đã dùng điều kiện hai điểm bắt đầu khác nhau.

### 5.2. Phân cách riêng không tự lọc mọi thống kê

Nó đảm bảo một tính chất LCP của hai hậu tố khác nhau. Nhưng dãy X vẫn có rất nhiều chuỗi con chứa dấu phân cách.

Nếu đếm mọi chuỗi con của X bằng một công thức tổng quát mà không sửa, các đoạn chứa phân cách vẫn được tính.

Cần xác định miền ứng viên hợp lệ và chiều dài hợp lệ ở từng vị trí. Cách mã hóa giúp lập luận, không thay thế bước giới hạn đầu ra.


## 6. Metadata cho mỗi vị trí trong dãy ghép

Với mỗi vị trí p của X, lưu:

- owner[p]: ID văn bản gốc, hoặc -1 nếu là phân cách/sentinel.
- offset[p]: chỉ số trong văn bản gốc, hoặc -1 nếu không thuộc dữ liệu.
- remaining[p]: số ký tự dữ liệu còn lại trước ranh giới.

Nếu p ứng với S_d[i]:

\[
\operatorname{owner}[p]=d,
\]

\[
\operatorname{offset}[p]=i,
\]

\[
\operatorname{remaining}[p]=|S_d|-i.
\]

Tại phân cách:

\[
\operatorname{owner}=-1,\qquad
\operatorname{offset}=-1,\qquad
\operatorname{remaining}=0.
\]

### 6.1. Ví dụ

Với:

~~~text
S0 = ab
S1 = a
~~~

dãy ký hiệu, chưa viết mã số cụ thể:

~~~text
a b sep0 a sep1
~~~

| p | Ký hiệu | owner | offset | remaining |
|---|---|---:|---:|---:|
| 0 | a | 0 | 0 | 2 |
| 1 | b | 0 | 1 | 1 |
| 2 | sep0 | -1 | -1 | 0 |
| 3 | a | 1 | 0 | 1 |
| 4 | sep1 | -1 | -1 | 0 |

Một kết quả bắt đầu tại p và dài h hợp lệ khi:

\[
\operatorname{owner}[p]\ge0
\]

và:

\[
0<h\le\operatorname{remaining}[p].
\]

Sau đó lấy nội dung từ văn bản gốc:

~~~text
documents[owner[p]][offset[p], offset[p] + h)
~~~

Không cần giải mã đoạn gồm các số nguyên rồi vô tình đưa phân cách vào đầu ra.

### 6.2. Văn bản rỗng vẫn có ID và phân cách

Văn bản rỗng không có vị trí dữ liệu, nhưng vẫn có:

- Một ID trong bài toán.
- Một phân cách riêng trong dãy ghép.
- Độ dài 0.

Nếu hỏi chuỗi con không rỗng chung cho tất cả văn bản và có một văn bản rỗng, đáp án phải là 0.

Đừng bỏ văn bản rỗng khỏi D khi bài toán đếm số văn bản. Làm vậy sẽ thay mục tiêu “tất cả văn bản” thành một tập khác.

### 6.3. remaining là một kiểm tra độc lập hữu ích

Dù phân cách riêng đã chặn LCP của hai hậu tố khác vị trí, remaining vẫn cần cho:

- Cùng vị trí.
- Chọn chuỗi trong một văn bản duy nhất.
- Đếm các tiền tố hợp lệ của một hậu tố dữ liệu.
- Khôi phục kết quả.
- Một cách cài dùng lại phân cách.

Giới hạn này diễn đạt trực tiếp điều kiện của bài gốc, dễ dùng để kiểm chứng mọi ứng viên.

## 7. Có thể dùng cùng một phân cách cho mọi văn bản không?

Có thể, nhưng cần một cơ chế giới hạn ranh giới đầy đủ. Không phải lúc nào cũng được lấy LCP thô làm độ dài hợp lệ.

Ví dụ:

~~~text
S0 = ab
S1 = ab
~~~

Dùng cùng ký hiệu ngoài dữ liệu:

~~~text
ab#ab#
~~~

Hai hậu tố dữ liệu ở vị trí đầu hai văn bản có LCP thô là `ab#`, dài 3. Nhưng nội dung hợp lệ chung chỉ dài 2.

Dấu # không trùng dữ liệu thật vẫn chưa ngăn hai bên cùng đi qua một ranh giới có mã giống nhau.

### 7.1. Cắt LCP theo giới hạn từng văn bản

Nếu rawLcp(p,q) là LCP trong dãy ghép, giá trị hợp lệ giữa hai hậu tố hữu hạn của văn bản gốc là:

\[
\boxed{
\operatorname{validLcp}(p,q)
=
\min(
\operatorname{rawLcp}(p,q),
\operatorname{remaining}[p],
\operatorname{remaining}[q]
)
}.
\]

Công thức cũng xử lý p = q.

Với các đoạn còn ngắn hơn hậu tố văn bản, cắt thêm theo độ dài của hai đoạn.

Dùng một phân cách chung có thể đúng nếu mọi bước sau giữ đúng giới hạn này và không tính các chuỗi chứa phân cách. Nhưng lời giải phải chứng minh các điều kiện đó, không chỉ dựa vào việc phân cách nằm ngoài bảng dữ liệu.

### 7.2. Lựa chọn của chương trình trong bài

Chương trình dùng phân cách riêng để:

- Có một lập luận LCP đơn giản cho hai vị trí khác nhau.
- Tránh các phần khớp dài qua nhiều ranh giới.
- Giữ thứ tự hữu hạn của các hậu tố văn bản rõ ràng.

Nó vẫn lưu remaining và cắt LCP ở giao diện hậu tố hợp lệ. Cách viết này thể hiện rõ điều kiện của dữ liệu gốc và không dựa vào một ngoại lệ ngầm.

## 8. Suffix array tổng quát trên dãy số nguyên

Xây suffix array của toàn X giống như một dãy bình thường, nhưng comparator ban đầu dùng mã số nguyên.

Mỗi hậu tố có:

- Hạng trong SA của X.
- Vị trí bắt đầu p trong X.
- Màu owner[p] nếu p là dữ liệu.

Ta gọi mỗi ID văn bản là một màu. Những hậu tố bắt đầu tại phân cách không có màu hợp lệ.

### 8.1. LCP thô

Dùng quy ước:

\[
LCP[0]=0,
\]

\[
LCP[r]
=
\operatorname{lcp}
(X[SA[r-1],N),X[SA[r],N))
\quad(r>0).
\]

Kasai trên vector<int> chỉ cần so bằng các phần tử số nguyên; không phụ thuộc việc chúng có phải char hay không.

### 8.2. Bỏ hậu tố bắt đầu tại phân cách

Các hậu tố owner = -1 không đại diện một nội dung không rỗng của văn bản gốc.

Có thể lọc chúng khỏi danh sách ứng viên. Nhưng sau khi lọc, phải tính đúng LCP giữa hai hậu tố **mới kề nhau**.

Nếu hai hậu tố hợp lệ đứng ở hạng a < b trong SA gốc:

\[
\operatorname{rawLcp}
=
\min_{r=a+1}^{b}LCP[r].
\]

Không lấy tùy tiện LCP[b] nếu giữa a và b có những hậu tố bị bỏ.

Với cách mã hóa phân cách nhỏ hơn dữ liệu của bài, các hậu tố phân cách cùng nằm ở đầu SA, nên hậu tố dữ liệu tạo một khối liên tiếp. Khi đó không có khoảng trống nội bộ do bộ lọc này.

Tuy nhiên, chương trình vẫn dùng phép gom min giữa hai lần gặp hậu tố hợp lệ. Cách đó giữ đúng nghĩa ngay cả khi sau này đổi điều kiện lọc.

### 8.3. Tạo mảng hậu tố hợp lệ và LCP kề của chúng

Gọi:

- pos[t]: vị trí bắt đầu trong X của hậu tố dữ liệu thứ t sau lọc.
- adj[0] = 0.
- adj[t] là validLcp giữa pos[t-1] và pos[t].

Có thể quét SA một lần:

1. Sau hậu tố hợp lệ trước, giữ min của mọi LCP đi qua.
2. Khi gặp hậu tố hợp lệ tiếp theo, lấy min đó.
3. Cắt bởi remaining của hai điểm đầu.
4. Ghi adj rồi đặt lại min cho đoạn tiếp theo.

Không cần sparse table nếu chỉ cần LCP của các cặp kề sau lọc một lần.

Nếu cần truy vấn ngẫu nhiên giữa nhiều cặp, xây RMQ trên LCP gốc và kết hợp remaining như công thức ở mục 7.

## 9. Chuỗi con chung dài nhất của hai văn bản

Với hai văn bản, xét mọi cặp hậu tố hợp lệ kề nhau mà owner khác nhau.

Đáp án là validLcp lớn nhất của các cặp đó.

### 9.1. Vì sao cặp kề khác màu là đủ?

Nếu nội dung x xuất hiện trong cả hai văn bản, các hậu tố bắt đầu bằng x tạo một khoảng liên tiếp trong thứ tự từ điển.

Khoảng đó có ít nhất hai màu. Vì vậy có một vị trí chuyển màu giữa hai hậu tố kề trong khoảng.

Cặp đó có LCP hợp lệ ít nhất |x|.

Ngược lại, LCP hợp lệ của hai hậu tố khác màu là một nội dung xuất hiện trong cả hai văn bản.

### 9.2. Có nhiều văn bản nhưng chỉ cần hai bất kỳ

Lấy max adj[t] trên các cặp kề khác owner cũng giải bài “xuất hiện trong ít nhất hai văn bản bất kỳ”.

Nhưng nó không giải bài “xuất hiện trong cả D văn bản” khi D > 2. Một cặp chỉ chứng minh có hai màu, không chứng minh có mọi màu.

Cần một cửa sổ chứa đủ màu theo mục tiêu.

## 10. Ít nhất k văn bản: cửa sổ màu và min LCP

Gọi M là số hậu tố hợp lệ, thực chất M = L.

Xét một cửa sổ hậu tố:

\[
pos[left],\ldots,pos[right].
\]

Nếu left < right, độ dài phần đầu chung của mọi hậu tố trong cửa sổ là:

\[
\boxed{
\min_{t=left+1}^{right}adj[t]
}.
\]

Đây là tính chất LCP của một khoảng thứ tự từ điển, có thêm giới hạn ranh giới văn bản.

Nếu cửa sổ chứa ít nhất k owner khác nhau, phần đầu chung này xuất hiện trong ít nhất k văn bản.

### 10.1. Quản lý số màu

Giữ:

- frequency[d]: số hậu tố của văn bản d trong cửa sổ.
- distinctOwners: số d có frequency[d] > 0.

Khi thêm hoặc bỏ một hậu tố, chỉ đổi distinctOwners khi tần suất màu chuyển giữa 0 và dương.

Nhiều hậu tố cùng một owner không làm số văn bản tăng thêm.

### 10.2. Quét hai con trỏ

Với mỗi right tăng từ trái sang phải:

1. Thêm màu của hậu tố mới.
2. Khi distinctOwners ≥ k:
   - Tính min adj trên cửa sổ hiện tại.
   - Cập nhật đáp án.
   - Bỏ hậu tố trái và tăng left.
3. Tiếp tục mở rộng right.

Một cửa sổ chứa phần đầu chung x tương ứng với một vùng hậu tố cùng bắt đầu bằng x. Nếu vùng đó có đủ k màu, việc thu hẹp từ trái không thể làm mất điều kiện trước khi mọi hậu tố ngoài vùng cần thiết đã được bỏ.

Nhờ đó có một cửa sổ được xét nằm trong vùng và chứng minh độ dài ít nhất |x|. Ngược lại, mọi cửa sổ được chấp nhận đều chứng minh một nội dung thật ở đủ màu.

### 10.3. Min động bằng deque đơn điệu

Trong cửa sổ [left,right], các cạnh LCP cần dùng có chỉ số:

\[
left+1,\ldots,right.
\]

Giữ deque các chỉ số adj có giá trị tăng dần:

- Khi thêm cạnh right, bỏ đuôi có giá trị không nhỏ hơn adj[right].
- Khi left tăng, bỏ đầu có chỉ số ≤ left.
- Đầu deque là min cần dùng.

Mỗi chỉ số được thêm và bỏ nhiều nhất một lần, nên tổng xử lý cửa sổ là \(O(M)\).

Không giữ cạnh adj[left] trong min: nó nối với hậu tố vừa nằm ngoài cửa sổ.

### 10.4. Trường hợp k = 1

Một cửa sổ một hậu tố không có cạnh adj để lấy min. Nội dung dài nhất xuất hiện trong ít nhất một văn bản đơn giản là toàn bộ văn bản dài nhất.

Xử lý riêng k = 1.

Với k ≥ 2, mọi cửa sổ đủ màu có ít nhất hai hậu tố, nên khoảng cạnh min không rỗng.


## 11. Chương trình C++17 hoàn chỉnh

### 11.1. Đề bài minh họa

Đọc:

- Dòng đầu chứa D và k.
- D dòng tiếp theo là các văn bản.

Quy định:

\[
1\le k\le D,
\]

\[
\sum_{d=0}^{D-1}(|S_d|+1)\le100\,000.
\]

Mỗi văn bản có thể rỗng hoặc chứa dấu cách. Dữ liệu là các byte ASCII in được từ 32 đến 126. CR không thuộc nội dung; bản ghi kết thúc bằng LF hoặc CRLF.

Tìm một chuỗi con dài nhất xuất hiện trong ít nhất k ID văn bản khác nhau.

In:

1. Độ dài.
2. Một nội dung đạt độ dài đó.

Nếu có nhiều đáp án, in bất kỳ. Nếu độ dài bằng 0, dòng thứ hai rỗng.

Ký tự `#`, `$`, `?` và mọi dấu câu trong miền đầu vào là dữ liệu thường, không được chương trình dùng trực tiếp làm phân cách.

### 11.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <deque>
#include <iostream>
#include <limits>
#include <numeric>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

struct CombinedData {
    vector<int> values;
    vector<int> owner;
    vector<int> offset;
    vector<int> remaining;
};

CombinedData combineDocuments(const vector<string>& documents) {
    int documentCount = static_cast<int>(documents.size());
    size_t totalSize = documents.size();

    for (const string& document : documents) {
        totalSize += document.size();
    }

    CombinedData data;
    data.values.reserve(totalSize);
    data.owner.reserve(totalSize);
    data.offset.reserve(totalSize);
    data.remaining.reserve(totalSize);

    for (int id = 0; id < documentCount; ++id) {
        int length = static_cast<int>(documents[id].size());

        for (int i = 0; i < length; ++i) {
            int byte = static_cast<unsigned char>(documents[id][i]);

            data.values.push_back(documentCount + 1 + byte);
            data.owner.push_back(id);
            data.offset.push_back(i);
            data.remaining.push_back(length - i);
        }

        data.values.push_back(id + 1);
        data.owner.push_back(-1);
        data.offset.push_back(-1);
        data.remaining.push_back(0);
    }

    return data;
}

vector<int> buildSuffixArray(const vector<int>& values) {
    int n = static_cast<int>(values.size());
    vector<int> suffixArray(n);
    iota(suffixArray.begin(), suffixArray.end(), 0);

    if (n == 0) {
        return suffixArray;
    }

    vector<int> currentRank = values;
    vector<int> nextRank(n);

    for (int length = 1; length < n; length *= 2) {
        auto lessSuffix = [&](int left, int right) {
            if (currentRank[left] != currentRank[right]) {
                return currentRank[left] < currentRank[right];
            }

            int leftSecond = left + length < n
                ? currentRank[left + length]
                : -1;

            int rightSecond = right + length < n
                ? currentRank[right + length]
                : -1;

            return leftSecond < rightSecond;
        };

        sort(
            suffixArray.begin(),
            suffixArray.end(),
            lessSuffix
        );

        nextRank[suffixArray[0]] = 0;

        for (int index = 1; index < n; ++index) {
            int previous = suffixArray[index - 1];
            int current = suffixArray[index];

            nextRank[current] = nextRank[previous]
                + (lessSuffix(previous, current) ? 1 : 0);
        }

        currentRank.swap(nextRank);

        if (currentRank[suffixArray.back()] == n - 1) {
            break;
        }
    }

    return suffixArray;
}

vector<int> buildLcp(
    const vector<int>& values,
    const vector<int>& suffixArray
) {
    int n = static_cast<int>(values.size());
    vector<int> rank(n);

    for (int r = 0; r < n; ++r) {
        rank[suffixArray[r]] = r;
    }

    vector<int> lcp(n, 0);
    int h = 0;

    for (int i = 0; i < n; ++i) {
        int r = rank[i];

        if (r == 0) {
            h = 0;
            continue;
        }

        int j = suffixArray[r - 1];

        while (
            i + h < n
            && j + h < n
            && values[i + h] == values[j + h]
        ) {
            ++h;
        }

        lcp[r] = h;

        if (h > 0) {
            --h;
        }
    }

    return lcp;
}

struct Answer {
    int length = 0;
    int document = -1;
    int offset = 0;
};

Answer longestSharedSubstring(
    const vector<string>& documents,
    int requiredDocuments
) {
    Answer answer;
    int documentCount = static_cast<int>(documents.size());

    if (requiredDocuments == 1) {
        for (int id = 0; id < documentCount; ++id) {
            int length = static_cast<int>(documents[id].size());

            if (length > answer.length) {
                answer = {length, id, 0};
            }
        }

        return answer;
    }

    CombinedData data = combineDocuments(documents);
    vector<int> suffixArray = buildSuffixArray(data.values);
    vector<int> lcp = buildLcp(data.values, suffixArray);

    vector<int> positions;
    vector<int> adjacentLcp;

    int previousPosition = -1;
    int minimumBetween = numeric_limits<int>::max();

    for (
        int r = 0;
        r < static_cast<int>(suffixArray.size());
        ++r
    ) {
        if (previousPosition != -1) {
            minimumBetween = min(minimumBetween, lcp[r]);
        }

        int position = suffixArray[r];

        if (data.owner[position] == -1) {
            continue;
        }

        if (previousPosition == -1) {
            adjacentLcp.push_back(0);
        } else {
            adjacentLcp.push_back(min({
                minimumBetween,
                data.remaining[previousPosition],
                data.remaining[position]
            }));
        }

        positions.push_back(position);
        previousPosition = position;
        minimumBetween = numeric_limits<int>::max();
    }

    vector<int> frequency(documentCount, 0);
    deque<int> minimumEdges;
    int distinctOwners = 0;
    int left = 0;

    for (
        int right = 0;
        right < static_cast<int>(positions.size());
        ++right
    ) {
        if (right > 0) {
            while (
                !minimumEdges.empty()
                && adjacentLcp[minimumEdges.back()]
                    >= adjacentLcp[right]
            ) {
                minimumEdges.pop_back();
            }

            minimumEdges.push_back(right);
        }

        int rightOwner = data.owner[positions[right]];

        if (frequency[rightOwner]++ == 0) {
            ++distinctOwners;
        }

        while (distinctOwners >= requiredDocuments) {
            while (
                !minimumEdges.empty()
                && minimumEdges.front() <= left
            ) {
                minimumEdges.pop_front();
            }

            // requiredDocuments >= 2: cửa sổ có ít nhất hai hậu tố.
            assert(left < right);
            assert(!minimumEdges.empty());

            int candidate =
                adjacentLcp[minimumEdges.front()];

            if (candidate > answer.length) {
                int position = positions[right];

                answer = {
                    candidate,
                    data.owner[position],
                    data.offset[position]
                };
            }

            int leftOwner = data.owner[positions[left]];

            if (--frequency[leftOwner] == 0) {
                --distinctOwners;
            }

            ++left;
        }
    }

    return answer;
}

bool readLineRecord(istream& input, string& line) {
    if (!getline(input, line)) {
        return false;
    }

    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string header;

    if (!readLineRecord(cin, header)) {
        return 0;
    }

    istringstream parser(header);
    int documentCount, requiredDocuments;

    if (!(parser >> documentCount >> requiredDocuments)) {
        return 0;
    }

    vector<string> documents(documentCount);

    for (string& document : documents) {
        if (!readLineRecord(cin, document)) {
            return 0;
        }
    }

    Answer answer =
        longestSharedSubstring(documents, requiredDocuments);

    cout << answer.length << '\n';

    if (answer.length > 0) {
        cout << documents[answer.document].substr(
            answer.offset,
            answer.length
        );
    }

    cout << '\n';

    return 0;
}
~~~

### 11.3. Ví dụ cả ba văn bản

Đầu vào:

~~~text
3 3
banana
ananas
nana
~~~

Đầu ra phù hợp:

~~~text
4
nana
~~~

nana xuất hiện:

- Ở vị trí 2 trong banana.
- Ở vị trí 1 trong ananas.
- Ở vị trí 0 trong nana.

Không có nội dung dài hơn 4 chung cho cả ba vì văn bản cuối chỉ dài 4.

### 11.4. Ví dụ dữ liệu chứa dấu #

Đầu vào:

~~~text
3 3
a#ba
xx#ba
z#bc
~~~

Đầu ra phù hợp:

~~~text
2
#b
~~~

Ký tự # là dữ liệu thật và được mã hóa vào miền dữ liệu. Các dấu phân cách được biểu diễn bằng số nguyên khác, nên không làm mất kết quả hợp lệ này.

Nếu đổi k thành 2, một đáp án là #ba dài 3, xuất hiện trong hai văn bản đầu.

### 11.5. Có văn bản rỗng

Đầu vào:

~~~text
3 3
abc

abc
~~~

Đầu ra gồm số 0 và một dòng rỗng:

~~~text
0

~~~

Văn bản ID 1 rỗng không có hậu tố dữ liệu để góp màu vào cửa sổ. Không có chuỗi con không rỗng xuất hiện trong cả ba.

Nếu k = 2, đáp án abc dài 3 vẫn hợp lệ vì có trong ID 0 và 2.

## 12. Chứng minh tính đúng của chương trình

### 12.1. Mọi ứng viên được nhận đều hợp lệ

Một cửa sổ được xét khi chứa ít nhất k owner khác nhau.

candidate là min LCP hợp lệ của các cặp kề. Do đó mọi hậu tố dữ liệu trong cửa sổ có chung candidate ký tự đầu, và phần đó không vượt ranh giới văn bản.

Lấy nội dung tại positions[right] với độ dài candidate cho một chuỗi xuất hiện trong ít nhất k văn bản.

Khi candidate = 0, chương trình giữ đáp án rỗng mặc định, không cố lấy nội dung bắt đầu tại phân cách.

### 12.2. Không bỏ sót một đáp án tối ưu

Giả sử x là một chuỗi không rỗng xuất hiện trong ít nhất k văn bản.

Mọi hậu tố dữ liệu bắt đầu bằng x tạo một khoảng liên tiếp trong danh sách đã sắp. Khoảng đó có ít nhất k màu.

Khi right đi qua đủ hậu tố của khoảng để có k màu, cửa sổ hiện tại có thể còn các hậu tố trước khoảng. Thu hẹp từ trái vẫn giữ điều kiện đủ k màu cho tới khi bỏ được các hậu tố không cần ở phía trước.

Sẽ có một cửa sổ được xét chỉ gồm các hậu tố bắt đầu bằng x và có đủ k màu. Min LCP của nó ít nhất |x|.

Vì mọi ứng viên đều hợp lệ và có một ứng viên dài ít nhất mọi đáp án hợp lệ, độ dài lớn nhất được trả là tối ưu.

### 12.3. Deque trả đúng min

Deque giữ các cạnh theo chỉ số tăng và giá trị adj tăng.

Khi một cạnh mới có giá trị không lớn hơn cạnh cũ phía sau, cạnh cũ không thể trở thành min hữu ích hơn trong bất kỳ cửa sổ tương lai nào còn chứa nó: cạnh mới nhỏ hơn hoặc bằng và hết hạn muộn hơn.

Khi bỏ các chỉ số ≤ left, deque chỉ giữ cạnh thuộc [left+1,right]. Đầu deque vì thế là giá trị nhỏ nhất trong cửa sổ hợp lệ.

### 12.4. Trường hợp k = 1

Một nội dung thuộc ít nhất một văn bản không thể dài hơn văn bản chứa nó. Toàn bộ văn bản dài nhất đạt cận đó.

Nếu mọi văn bản đều rỗng, độ dài tối ưu là 0.

Nhánh riêng k = 1 tránh định nghĩa một min cạnh trên cửa sổ một hậu tố.

## 13. Thời gian và bộ nhớ

Với \(N=L+D\):

- Mã hóa và metadata: \(O(N)\).
- SA nhân đôi dùng std::sort: \(O(N\log^2 N)\).
- Kasai: \(O(N)\).
- Lọc hậu tố và tính LCP kề: \(O(N)\).
- Cửa sổ màu và deque: \(O(L+D)\).

Tổng cho k ≥ 2:

\[
\boxed{
O(N\log^2 N)
}
\]

thời gian, cộng lượng đầu ra, và:

\[
\boxed{
O(N+D)
}
\]

bộ nhớ.

Vì D ≤ N, có thể viết bộ nhớ \(O(N)\) trong hợp đồng hiện tại.

Nhân đôi với std::sort không phải \(O(N\log N)\). Có thể thay phần xây SA bằng cách nhanh hơn nếu ràng buộc lớn hơn; các phần mã hóa, LCP và cửa sổ giữ nguyên ý nghĩa.

Với k = 1, chương trình chỉ cần chọn văn bản dài nhất sau khi đọc, không xây SA.

Giới hạn N ≤ 100 000 đảm bảo:

- Chỉ số và độ dài vừa int.
- Mã D+256 vừa int.
- Các bước nhân đôi và phép cộng chỉ số dùng trong mã không vượt miền int.

Nếu dùng tổng độ dài rất lớn, phải xét cả số phân cách D, không chỉ L.


## 14. Đếm chuỗi con khác nhau của hợp các văn bản

Muốn đếm mỗi nội dung xuất hiện trong **ít nhất một** văn bản đúng một lần, chỉ xét các hậu tố dữ liệu hữu hạn:

\[
S_d[i,|S_d|).
\]

Một hậu tố tại vị trí p có remaining[p] tiền tố không rỗng hợp lệ. Mọi chuỗi con của mọi văn bản là tiền tố của ít nhất một hậu tố dữ liệu như vậy.

Dùng danh sách pos đã lọc và adj là LCP hợp lệ của cặp kề:

\[
\boxed{
D_{\cup}
=
\sum_{t=0}^{L-1}
\left(
\operatorname{remaining}[pos[t]]-adj[t]
\right)
}.
\]

Quy ước adj[0] = 0. Nếu L = 0, tổng rỗng bằng 0.

### 14.1. Vì sao chỉ trừ phần trùng với hậu tố trước?

Với các chuỗi hữu hạn đã sắp theo thứ tự từ điển, những tiền tố của chuỗi hiện tại từng xuất hiện ở các chuỗi trước tạo đúng phần đầu chung với chuỗi đứng ngay trước.

Một tiền tố chung với một chuỗi xa hơn cũng chung với mọi chuỗi nằm giữa chúng trong thứ tự.

Do đó adj[t] tiền tố đầu đã có; các độ dài từ adj[t]+1 tới remaining[pos[t]] là nội dung mới.

### 14.2. Vì sao cách sắp trên X phù hợp với các hậu tố hữu hạn?

Giữa hai hậu tố dữ liệu:

- Nếu khác ở một ký tự trước ranh giới, thứ tự được quyết định bởi mã dữ liệu.
- Nếu một hậu tố hữu hạn kết thúc trước, phân cách của nó nhỏ hơn mọi ký tự dữ liệu, nên nó đứng trước phần mở rộng dài hơn.
- Nếu hai hậu tố hữu hạn bằng nhau, mã phân cách chỉ phá hòa giữa hai bản sao cùng nội dung.

Vì thế thứ tự sau lọc là một thứ tự từ điển hợp lệ của các hậu tố hữu hạn, với một thứ tự phụ cho các chuỗi bằng nhau.

Đây là chỗ tính chất “phân cách nhỏ hơn dữ liệu” có ích rõ ràng. Nếu đổi thứ tự mã, không mang nguyên chứng minh công thức này sang mà không kiểm tra.

### 14.3. Ví dụ ab và bc

Các hậu tố hữu hạn theo thứ tự:

~~~text
ab
b
bc
c
~~~

Độ dài:

~~~text
2 1 2 1
~~~

LCP kề hợp lệ:

~~~text
0 0 1 0
~~~

Số nội dung:

\[
2+1+(2-1)+1=5.
\]

Các nội dung là:

~~~text
a, b, c, ab, bc
~~~

### 14.4. Không dùng công thức mọi đoạn của dãy ghép

Biểu thức:

\[
\frac{N(N+1)}2-\sum LCP
\]

đếm chuỗi con khác nhau của X, gồm cả phân cách và các đoạn đi qua ranh giới.

Để đếm hợp nội dung của văn bản gốc, dùng số tiền tố hợp lệ remaining của từng hậu tố dữ liệu và LCP hợp lệ như trên.

Đáp án có thể tới:

\[
\sum_d\frac{|S_d|(|S_d|+1)}2,
\]

nên dùng long long, nâng kiểu trước phép nhân.

### 14.5. Nội dung xuất hiện trong ít nhất k văn bản

Không thể lấy công thức hợp rồi chỉ thay một phép trừ bằng số owner.

Điều kiện của mỗi nội dung là số ID văn bản chứa nó. Nhiều độ dài cùng một vùng LCP có thể cần được tổ chức theo các khoảng hoặc cấu trúc khác để đếm tất cả, thay vì chỉ tìm độ dài lớn nhất.

Cửa sổ ở mục 10 giải bài **dài nhất**. Nó không tự đếm mỗi nội dung thỏa điều kiện đúng một lần. Một nội dung có thể được chứng minh bởi nhiều cửa sổ khác nhau.

Giữ rõ mục tiêu tối ưu một độ dài khác mục tiêu đếm mọi nội dung.

## 15. Truy vấn mẫu trên nhiều văn bản

Một mẫu chỉ gồm ký hiệu dữ liệu có thể được tìm trong SA của X.

Những hậu tố bắt đầu bằng mẫu tạo một khoảng liên tiếp. Không một lần khớp không rỗng đúng nghĩa nào có thể đi qua phân cách, vì mẫu không chứa mã phân cách.

Tuy nhiên, các câu hỏi đầu ra vẫn khác nhau:

- Tổng số lần xuất hiện: đếm các hậu tố khớp.
- Số văn bản chứa mẫu: đếm owner khác nhau trong khoảng.
- Số lần theo từng văn bản: nhóm các hậu tố khớp theo owner.
- Vị trí gốc: đổi bằng owner và offset.

### 15.1. Không nhầm kích thước khoảng với số văn bản

Mẫu aa trong một văn bản aaaaa cho bốn hậu tố khớp, nhưng chỉ một owner.

Nếu câu hỏi là số văn bản, cần một phép đếm màu phân biệt trên khoảng. Với một truy vấn nhỏ có thể duyệt; với rất nhiều truy vấn lớn cần cấu trúc hoặc cách xử lý phù hợp hơn.

Bản thân SA không trả distinct colors trong thời gian hằng số chỉ vì khoảng khớp liên tiếp.

### 15.2. Mẫu rỗng

Mẫu rỗng thuộc mọi văn bản, nên số văn bản chứa nó là D theo quy ước đang dùng.

Tổng số lần ở các ranh giới văn bản là:

\[
\sum_d(|S_d|+1)=L+D.
\]

Nếu lấy các ranh giới của dãy X như một văn bản đơn, sẽ có N+1 = L+D+1 ranh giới. Hai đại lượng không có cùng ý nghĩa.

Không để sentinel hoặc một ranh giới cuối toàn cục làm tăng một lần xuất hiện không thuộc văn bản gốc.

### 15.3. Vị trí mẫu qua dữ liệu đã biến đổi

Nếu văn bản đã được giải mã, lọc hoặc chuẩn hóa trước khi ghép, offset lưu theo dãy sau biến đổi.

Nếu đề hỏi vị trí gốc, cần thêm ánh xạ trở lại dữ liệu ban đầu. Phân cách an toàn chỉ giữ ranh giới giữa văn bản, không tự phục hồi vị trí sau một phép biến đổi làm đổi độ dài.

## 16. Những lỗi thường gặp

### 16.1. Dùng một ký tự thật làm ranh giới

Chọn # trong khi dữ liệu có # gây nhập nhằng.

Mã hóa miền mở rộng để sentinel có mã riêng. Không xóa dữ liệu thật để làm cho lựa chọn sentinel trở nên thuận tiện.

### 16.2. Dùng chung phân cách rồi lấy LCP thô

Với ab và ab, dãy ab#ab# cho một LCP dài hơn nội dung hợp lệ.

Dùng phân cách riêng hoặc cắt mọi LCP/ứng viên theo remaining một cách nhất quán.

### 16.3. Dành mã phân cách nhưng để miền dữ liệu chồng lên nó

Nếu dùng sep = d+1 và mã dữ liệu = byte+1, miền 1 đến D có thể trùng các byte đã mã hóa.

Cộng D+1 vào byte như bài để hai miền rời nhau.

Nếu có thêm sentinel toàn cục, phải dành mã của nó ngoài cả hai miền.

### 16.4. Ép qua char khi số mã vượt 255

Các mã số nguyên có thể lớn hơn miền byte. Không đưa chúng trở lại string hoặc char rồi xây SA, vì giá trị có thể bị cắt hoặc đổi dấu.

Cấu trúc hậu tố phải làm việc trên vector<int> hoặc một kiểu giữ đầy đủ miền mã.

### 16.5. Quên owner = -1 tại phân cách

Nếu phân cách được gán nhầm một ID văn bản, nó có thể góp màu cho cửa sổ hoặc bị lấy làm đầu nội dung.

Tạo metadata cho mọi vị trí theo cùng một thao tác push để các vector luôn cùng độ dài.

### 16.6. Đếm hậu tố thay cho màu

Một văn bản dài nhiều lần lặp có thể có hàng nghìn hậu tố cùng bắt đầu bằng x.

Điều đó không chứng minh x xuất hiện trong hai văn bản. Dùng frequency theo owner và tăng số màu chỉ ở lần chuyển 0 lên dương.

### 16.7. Bỏ văn bản rỗng khỏi bài toán

Văn bản rỗng có thể khiến đáp án “chung tất cả” về 0.

Nếu bỏ nó và giảm D, chương trình trả lời một yêu cầu khác. Nó vẫn có ID dù không có suffix dữ liệu.

### 16.8. Sai cạnh LCP của cửa sổ

Cửa sổ hậu tố [left,right] dùng adj[left+1..right].

Giữ adj[left] trong min có thể đưa một hậu tố ngoài cửa sổ vào kết quả, làm độ dài bị giảm sai.

Khi left tăng, loại mọi chỉ số cạnh ≤ left.

### 16.9. Quên nhánh k = 1

Cửa sổ một suffix không có LCP cặp kề. Không lấy min của deque rỗng.

Đáp án k = 1 là văn bản dài nhất; khi mọi văn bản rỗng, trả 0.

### 16.10. Lọc suffix nhưng không nối lại LCP

Nếu bỏ một số hậu tố ở giữa, LCP của cặp mới kề là min trên toàn khoảng LCP cũ giữa hai hạng.

Chỉ lấy một LCP ở đầu hoặc cuối khoảng có thể lớn hơn phần đầu chung thật.

Cách quét giữ minimumBetween trong chương trình thực hiện phép nối lại này.

### 16.11. Khôi phục từ X mà không kiểm tra biên

Một đoạn trong X có thể chứa các mã ngoài dữ liệu.

Giữ owner, offset, remaining, xác nhận độ dài rồi lấy trực tiếp từ văn bản gốc. Không in mã phân cách như một ký tự hoặc bỏ nó sau khi đã chọn một độ dài sai.

### 16.12. Đếm mọi chuỗi con của X rồi trừ D dấu phân cách

Các nội dung chứa phân cách không chỉ là D chuỗi dài một.

Có các đoạn dài nhiều ký tự chứa một hoặc nhiều phân cách, số lượng có thể rất lớn. Không thể sửa bằng cách trừ đúng D khỏi đáp án của toàn X.

Dùng miền hậu tố và độ dài hợp lệ ngay trong công thức đếm.


## 17. Bộ ca kiểm thử theo từng rủi ro

### 17.1. Các văn bản giống nhau

~~~text
D = 2, k = 2
ab
ab
~~~

Đáp án dài 2, nội dung ab.

Không được trả ab kèm một dấu phân cách với độ dài 3. Ca này phát hiện việc dùng một phân cách chung rồi nhận LCP thô.

### 17.2. Không có ký tự chung

~~~text
D = 2, k = 2
ab
cd
~~~

Đáp án 0.

Đoạn bc chỉ xuất hiện khi đi qua ranh giới nếu ghép trực tiếp. Nó không được nhận là nội dung của một văn bản gốc.

### 17.3. Dấu phân cách dự định xuất hiện trong dữ liệu

~~~text
D = 2, k = 2
a#b
x#b
~~~

Đáp án #b dài 2.

Nếu chương trình xóa # hoặc coi mọi đoạn chứa # là không hợp lệ, nó đã làm mất dữ liệu thật.

### 17.4. Nhiều lần nhưng chỉ một văn bản

~~~text
D = 2, k = 2
aaaaa
b
~~~

Đáp án 0.

Dù a hoặc aa có nhiều lần trong văn bản đầu, không có chuỗi không rỗng nào thuộc cả hai owner.

### 17.5. Chồng lấn là hợp lệ

~~~text
D = 2, k = 2
aaaaa
aaa
~~~

Đáp án aaa dài 3.

Chương trình không yêu cầu các lần xuất hiện trong một văn bản phải rời nhau. Điều cần là có mặt trong đủ ID văn bản.

### 17.6. Văn bản rỗng và ngưỡng k

Với các văn bản:

~~~text
abc
rỗng
abc
~~~

- k = 1: đáp án dài 3.
- k = 2: đáp án dài 3.
- k = 3: đáp án dài 0.

Ký hiệu “rỗng” ở đây mô tả một dòng trống, không phải một từ đầu vào.

### 17.7. Mọi văn bản đều rỗng

Với bất kỳ k hợp lệ, đáp án dài 0.

Dãy ghép chỉ có các phân cách, không có hậu tố dữ liệu. Bộ lọc tạo positions rỗng và vòng cửa sổ không chạy.

### 17.8. Một văn bản duy nhất

D = k = 1:

- Văn bản abc: trả toàn abc, độ dài 3.
- Văn bản rỗng: trả 0 và dòng rỗng.

Không cần một cặp hậu tố để chứng minh xuất hiện trong một văn bản.

### 17.9. Dấu cách là dữ liệu

Một văn bản có một dấu cách, văn bản khác có hai dấu cách, k = 2.

Đáp án có độ dài 1 và nội dung là một dấu cách. Dòng kết quả nhìn gần giống dòng rỗng nhưng khác byte và khác độ dài.

Kiểm tra bằng độ dài và mã byte khi tự đối chiếu, không chỉ nhìn màn hình.

### 17.10. Tổng độ dài và số văn bản

Thử riêng:

- Ít văn bản rất dài.
- Nhiều văn bản dài một ký tự.
- Rất nhiều văn bản rỗng.
- Nhiều văn bản trùng.
- k gần 1 và k bằng D.

Các ca có L nhỏ nhưng D lớn vẫn tạo N = L+D phần tử. Cần tính bộ nhớ/thời gian theo N đúng nghĩa.

## 18. Đối chứng bằng liệt kê nội dung trên dữ liệu nhỏ

Với từng văn bản d:

1. Liệt kê mọi chuỗi con không rỗng.
2. Với mỗi nội dung x, ghi d vào một tập ID của x.
3. Sau khi xử lý mọi văn bản, x hợp lệ khi tập ID có ít nhất k phần tử.
4. Lấy độ dài lớn nhất.

Có thể dùng:

~~~text
map<string, set<int>>
~~~

để giữ nội dung thật và các ID. Cách này không có va chạm hash.

Nếu một nội dung xuất hiện nhiều lần trong cùng văn bản, set chỉ lưu ID đó một lần, đúng với mục tiêu đếm văn bản khác nhau.

### 18.1. Kiểm đầu ra theo điều kiện, không theo một từ duy nhất

Nếu có nhiều đáp án cùng độ dài, không bắt buộc chương trình chọn cùng nội dung với cách liệt kê.

Kiểm:

1. Độ dài được in bằng độ dài tối ưu từ đối chứng.
2. Nội dung đầu ra có đúng độ dài đã in.
3. Nội dung xuất hiện nguyên vẹn trong ít nhất k văn bản.
4. Nếu độ dài 0, dòng nội dung là rỗng theo hợp đồng.

Đếm số văn bản chứa kết quả bằng cách xét từng ID một lần, không cộng mọi lần find được trong cùng một văn bản.

### 18.2. Kiểm từng lớp của dữ liệu ghép

Trên một ví dụ ngắn, kiểm:

- Bốn vector values, owner, offset, remaining có cùng độ dài N.
- Mọi phân cách có owner = -1 và remaining = 0.
- Mọi dữ liệu có owner hợp lệ.
- Mã phân cách không trùng mã dữ liệu.
- Mỗi mã phân cách riêng xuất hiện đúng một lần.
- SA là một hoán vị của 0 đến N-1.
- LCP khớp so trực tiếp trên vector số nguyên.
- adj khớp so trực tiếp hai hậu tố **hữu hạn** của văn bản gốc.

Bước kiểm adj giúp phát hiện lỗi ranh giới ngay cả khi suffix array và LCP của dãy ghép đều đúng.

### 18.3. Kiểm bất biến cửa sổ

Trong một cửa sổ đang xét:

- frequency[d] bằng số hậu tố owner d trong [left,right].
- distinctOwners bằng số frequency dương.
- Mọi cạnh dùng cho min có chỉ số lớn hơn left và không lớn hơn right.
- Giá trị đầu deque bằng quét min trực tiếp adj[left+1..right].
- candidate không vượt remaining của bất kỳ hậu tố trong cửa sổ.

Một kết quả dài hợp lý vẫn có thể đến từ một deque giữ cạnh ngoài cửa sổ. Các bất biến giúp tìm lỗi cấu trúc thay vì chỉ chờ một đáp án cuối sai.

### 18.4. Các quan hệ khi biến đổi đầu vào

- Hoán vị thứ tự văn bản giữ độ dài tối ưu.
- Đổi tên ký tự bằng một ánh xạ một-một dùng chung giữ độ dài tối ưu.
- Tăng k trong cùng bộ văn bản không làm đáp án dài hơn.
- Với k cố định không vượt D cũ, thêm một văn bản rỗng không tạo chuỗi không rỗng mới thỏa ngưỡng.
- Khi mục tiêu là “chung tất cả”, thêm một văn bản có thể làm đáp án ngắn đi nhưng không dài hơn.
- Thêm một bản sao văn bản có thể tăng số ID chứa nội dung; nó có thể đổi đáp án của một ngưỡng k cố định.

Quan hệ cuối nhắc rằng trùng nội dung văn bản không đồng nghĩa trùng ID nếu đề tính mỗi bản ghi là một văn bản.

## 19. Đọc phản hồi của hệ thống chấm

### 19.1. Wrong Answer

Nếu đáp án dài hơn văn bản ngắn nhất khi k = D, kiểm tra ranh giới và LCP thô.

Nếu chỉ sai khi dữ liệu có dấu câu, kiểm tra mã phân cách có trùng dữ liệu không.

Nếu kết quả được nhận chỉ xuất hiện nhiều lần trong một văn bản, kiểm tra có đếm suffix thay owner khác nhau không.

Nếu đáp án bị ngắn hơn thật, kiểm tra:

- Cạnh adj[left] có bị đưa vào min không.
- LCP sau lọc có được nối đúng khoảng không.
- Tần suất màu có bị giảm sai khi còn suffix cùng màu không.
- Văn bản hoặc dữ liệu đầu/cuối có bị mất do parser không.

Nếu chỉ sai với k = 1, kiểm tra nhánh riêng không có cạnh LCP.

### 19.2. Runtime Error

Các điểm cần kiểm tra:

- Dùng owner = -1 như chỉ số frequency.
- Lấy front của deque rỗng.
- Dùng chỉ số trong văn bản gốc làm chỉ số X hoặc ngược lại.
- Cấp phát theo L nhưng cần L+D.
- Chuyển mã số nguyên về char làm mất giá trị.
- Dùng -1 của hạng ngoài dãy như chỉ số vector.
- Đọc thiếu một dòng rỗng và làm lệch các văn bản sau.

Một dòng rỗng đọc thành công khác với việc không còn bản ghi để đọc.

### 19.3. Time Limit Exceeded

Nếu SA đúng nhưng chương trình chậm, kiểm tra:

- Có quét lại min của toàn cửa sổ mỗi lần dịch không.
- Có đếm distinct owner bằng cách quét mọi D ở mỗi bước không.
- Có tạo/copy hậu tố thật trong comparator không.
- Có liệt kê mọi chuỗi con thay vì chỉ xét hậu tố và LCP không.
- Cận \(O(N\log^2 N)\) của cách xây SA có phù hợp giới hạn không.

Deque và frequency đưa phần cửa sổ về tuyến tính; chúng không thay đổi cận xây SA.

### 19.4. Memory Limit Exceeded

Tính cả:

- Nội dung các văn bản và đối tượng string.
- Dãy mã và ba mảng metadata.
- SA, LCP và các mảng tạm xây.
- Danh sách suffix đã lọc, adj, frequency và deque.

Nếu chỉ cần một nội dung trả lời, không lưu mọi ứng viên cùng độ dài.

Không thay các phân cách riêng bằng cùng một char chỉ để giảm kiểu lưu mà bỏ điều kiện an toàn; có thể chọn một cách biểu diễn hoặc thuật toán khác với chứng minh ranh giới tương ứng.

## 20. Bài tập tự thực hành

### 20.1. Đề bài

**Bài 1 — Mã hóa và metadata.**

Có D = 3:

~~~text
S0 = a#
S1 = rỗng
S2 = a
~~~

Dùng quy tắc code(byte) = D+1+byte, với ASCII a = 97, # = 35.

1. Viết toàn bộ values.
2. Viết owner và remaining.
3. Vị trí nào không được làm đầu của chuỗi con không rỗng?
4. Tại sao # không bị nhầm với phân cách?

**Bài 2 — Phân cách dùng chung.**

Ghép hai văn bản ab và ab thành ab#ab#.

1. LCP thô của hai điểm đầu văn bản dài bao nhiêu?
2. LCP hợp lệ trong văn bản gốc dài bao nhiêu?
3. Công thức remaining sửa kết quả thế nào?
4. Nếu dùng hai phân cách khác nhau thì điểm khớp dừng ở đâu?

**Bài 3 — Đếm màu trong cửa sổ.**

Bốn suffix hợp lệ kề nhau có:

~~~text
owner = 0 0 1 2
adj   = 0 5 3 2
~~~

1. Cửa sổ cả bốn có bao nhiêu màu?
2. Với k = 3, độ dài chung của cửa sổ là bao nhiêu?
3. Bỏ suffix đầu, cửa sổ còn những màu nào và min LCP bằng bao nhiêu?
4. Bỏ tiếp suffix owner 0 còn lại thì còn đủ k không?
5. Vì sao ba suffix đầu chưa chứng minh xuất hiện trong ba văn bản?

**Bài 4 — Đếm hợp nội dung.**

Hai văn bản là ab và bc.

1. Liệt kê các hậu tố hữu hạn theo thứ tự.
2. Viết remaining và adj.
3. Dùng công thức đếm hợp để tính số nội dung.
4. Ghép trực tiếp abbc rồi đếm mọi chuỗi con có trả cùng bài toán không?

**Bài 5 — Rỗng và ngưỡng.**

Bộ văn bản là abc, rỗng, abc.

Tìm độ dài đáp án cho k = 1, 2, 3. Nếu truy vấn mẫu rỗng, tính:

1. Số văn bản chứa mẫu.
2. Tổng số lần ở ranh giới của từng văn bản.

**Bài 6 — Lọc hậu tố.**

Hai suffix dữ liệu còn giữ nằm ở hạng a = 3 và b = 6 trong SA gốc. Các LCP đi qua là:

~~~text
LCP[4] = 5
LCP[5] = 2
LCP[6] = 4
~~~

remaining hai phía là 7 và 6.

1. LCP thô của hai suffix là bao nhiêu?
2. LCP hợp lệ là bao nhiêu?
3. Chỉ lấy LCP[6] có đúng không?
4. Cần nhớ thông tin gì khi quét để tính cặp mới kề sau lọc?

### 20.2. Gợi ý

- Bài 1: phân cách lần lượt là 1, 2, 3; dữ liệu bắt đầu từ miền 4 trở lên.
- Bài 2: ký hiệu # có thể cùng khớp ở hai ranh giới.
- Bài 3: hai suffix cùng owner chỉ là một màu.
- Bài 4: mỗi suffix đóng số tiền tố chưa từng có.
- Bài 5: văn bản rỗng vẫn có một ranh giới.
- Bài 6: LCP của hai hạng bất kỳ là min trên cả khoảng LCP giữa chúng.

### 20.3. Lời giải đối chiếu

**Bài 1.**

Vì D+1 = 4:

\[
\operatorname{code}(\text{a})=101,
\]

\[
\operatorname{code}(\#)=39.
\]

Dãy:

\[
values=[101,39,1,2,101,3].
\]

\[
owner=[0,0,-1,-1,2,-1],
\]

\[
remaining=[2,1,0,0,1,0].
\]

Các vị trí 2, 3, 5 là phân cách và không được làm đầu một nội dung không rỗng.

# có mã 39, khác các phân cách 1, 2, 3. Nó vẫn là dữ liệu thật của S0.

**Bài 2.**

Hai hậu tố:

~~~text
ab#ab#
ab#
~~~

có LCP thô ab#, dài 3.

remaining tại hai điểm đầu đều bằng 2:

\[
\operatorname{validLcp}=\min(3,2,2)=2.
\]

Nếu phân cách riêng, hai ký hiệu ở offset 2 khác nhau, nên LCP dừng ngay sau ab và bằng 2.

**Bài 3.**

Cả bốn suffix có ba màu 0, 1, 2.

Min của các cạnh trong cửa sổ:

\[
\min(5,3,2)=2.
\]

Sau khi bỏ suffix đầu, còn màu 0, 1, 2; các cạnh cần dùng là 3 và 2, min vẫn bằng 2.

Bỏ suffix owner 0 còn lại thì chỉ còn màu 1, 2, không đủ k = 3.

Ba suffix đầu có owner 0, 0, 1, chỉ hai màu. Số suffix bằng ba chưa đủ để nói có ba văn bản.

**Bài 4.**

Các hậu tố hữu hạn:

~~~text
ab
b
bc
c
~~~

remaining = [2,1,2,1], adj = [0,0,1,0].

\[
D_{\cup}
=
2+1+(2-1)+1=5.
\]

Năm nội dung là a, b, c, ab, bc.

Ghép trực tiếp abbc tạo thêm các đoạn cắt qua ranh giới và mô tả một chuỗi đơn khác. Đếm mọi chuỗi con của nó không phải đếm hợp các nội dung của ab và bc.

**Bài 5.**

Độ dài đáp án:

\[
k=1:\ 3,\qquad
k=2:\ 3,\qquad
k=3:\ 0.
\]

Mẫu rỗng thuộc cả ba văn bản.

Số lần theo ranh giới từng văn bản:

\[
(3+1)+(0+1)+(3+1)=9.
\]

Nó không được suy ra bằng cách coi dãy ghép là một văn bản duy nhất và đếm mọi ranh giới của dãy đó.

**Bài 6.**

\[
\operatorname{rawLcp}=\min(5,2,4)=2.
\]

\[
\operatorname{validLcp}=\min(2,7,6)=2.
\]

Chỉ lấy LCP[6] = 4 sẽ bỏ qua cặp nối yếu hơn ở giữa khoảng và trả quá lớn.

Khi quét, giữ giá trị min của mọi LCP kể từ suffix hợp lệ trước. Tới suffix hợp lệ mới, ghi min đã gom, cắt bởi remaining hai phía rồi đặt lại giá trị gom.

## 21. Quy trình xử lý nhiều chuỗi

1. Chốt ID văn bản, bảng ký hiệu, chuỗi rỗng và loại đếm.
2. Tách miền mã dữ liệu khỏi miền phân cách.
3. Chọn phân cách riêng hoặc chứng minh rõ cơ chế cắt biên nếu dùng chung.
4. Giữ owner, offset và remaining cho mọi vị trí ghép.
5. Xây cấu trúc trên dãy số mà không làm mất mã.
6. Loại suffix bắt đầu tại phân cách khỏi ứng viên dữ liệu.
7. Sau khi lọc, tính đúng LCP giữa các cặp mới kề.
8. Đếm văn bản bằng owner khác nhau, không bằng số lần hay số suffix.
9. Giới hạn độ dài trước khi khôi phục từ văn bản gốc.
10. Thử dấu phân cách xuất hiện trong dữ liệu, văn bản trùng, văn bản rỗng và nhiều lần trong một owner.

Ba điều kiện cần được giữ độc lập:

\[
\boxed{\text{phân cách không trùng ký hiệu dữ liệu}}
\]

\[
\boxed{\text{độ dài kết quả không vượt remaining}}
\]

\[
\boxed{\text{số văn bản là số owner khác nhau}}.
\]

Mã hóa an toàn giữ ranh giới. Metadata giữ mối liên hệ với dữ liệu gốc. Thuật toán trên suffix array và LCP chỉ trả lời đúng bài nhiều văn bản khi mọi ứng viên và phép đếm đều tuân theo hai phần đó.
