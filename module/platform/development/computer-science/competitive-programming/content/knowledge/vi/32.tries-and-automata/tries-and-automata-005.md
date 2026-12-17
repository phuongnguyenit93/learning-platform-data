# Hiểu failure link, output link và lan truyền thông tin

## 1. Khi một trạng thái trie chưa nói hết các mẫu vừa khớp

Cho bộ mẫu:

~~~text
he
she
his
hers
~~~

và văn bản:

~~~text
ushers
~~~

Khi đọc tới ký tự e, đoạn cuối vừa đọc là `she`. Hai mẫu kết thúc cùng lúc:

- `she`.
- `he`, vì nó là hậu tố của she.

Nếu chỉ kiểm tra dấu kết thúc ở nút she, chương trình bỏ sót he.

Một vấn đề khác xuất hiện khi ký tự mới không tiếp tục được đường trie hiện tại. Không thể luôn trở về gốc rồi bỏ qua phần đã khớp: một hậu tố của phần đó có thể vẫn là tiền tố của mẫu khác.

Aho–Corasick bổ sung vào trie các liên kết và quy tắc chuyển để xử lý hai vấn đề này:

- **Failure link** giữ hậu tố dài nhất còn có thể dùng làm tiền tố mẫu.
- **Output link** đi nhanh tới các trạng thái kết thúc mẫu trên chuỗi failure.
- **Lan truyền thông tin** tổng hợp kết quả dọc các liên kết, phục vụ những mục tiêu như đếm tổng, đếm riêng từng mẫu, đánh dấu cấm hoặc thu thập nhóm mẫu đã gặp.

Điều cần nắm không chỉ là công thức dựng link, mà là đại lượng nào được truyền, truyền theo chiều nào và có cần liệt kê từng lần xuất hiện hay không.

## 2. Hợp đồng và ký hiệu

Trong bài:

- Văn bản T và các mẫu dùng chỉ số từ 0.
- Chương trình chính dùng chữ thường a đến z.
- Mẫu có thể trùng nhau và được xem là các ID riêng.
- Các lần xuất hiện có thể chồng lấn.
- Mẫu rỗng được tính xuất hiện tại \(n+1\) ranh giới của văn bản dài n.
- Mẫu rỗng được xử lý riêng, không gắn làm một output thông thường ở gốc.

Gọi:

- K là số ID mẫu, kể cả mẫu trùng và mẫu rỗng.
- L là tổng độ dài các mẫu.
- V là số nút trie, \(V\le L+1\).
- \(\sigma\) là kích thước bảng chữ cái.
- n là độ dài văn bản.
- Z là tổng số lần xuất hiện được liệt kê, nếu mục tiêu yêu cầu liệt kê.

### 2.1. Từ biểu diễn của một nút

Gọi \(S(v)\) là chuỗi trên đường từ gốc tới nút v.

Mỗi nút trie biểu diễn một tiền tố của ít nhất một mẫu không rỗng đã chèn. Gốc biểu diễn chuỗi rỗng.

Độ sâu của v:

\[
\operatorname{depth}(v)=|S(v)|.
\]

Nút v là terminal nếu có ít nhất một mẫu không rỗng kết thúc tại đó.

### 2.2. Mẫu trùng và terminal

Nếu mẫu `he` xuất hiện ở hai ID khác nhau, chúng dùng chung một nút terminal.

Cần phân biệt:

- Nút có kết thúc mẫu hay không.
- Có bao nhiêu ID kết thúc ở nút.
- Các ID cụ thể là gì.

Một cờ boolean đủ cho câu hỏi “có mẫu nào kết thúc ở đây không”, nhưng không đủ để đếm theo số ID hoặc liệt kê từng ID trùng.

## 3. Trie thông thường thiếu điều gì khi quét văn bản?

Xét chỉ một mẫu:

~~~text
aab
~~~

và văn bản:

~~~text
aaab
~~~

Sau hai ký tự đầu, trạng thái là aa. Ký tự tiếp theo là a, trong khi cạnh để hoàn thành mẫu cần b.

Nếu đặt trạng thái về gốc rồi chuyển sang ký tự tiếp theo mà không giữ phần hậu tố phù hợp, sẽ bỏ sót aab bắt đầu tại vị trí 1.

Đoạn vừa có thể giữ lại là một hậu tố của `aaa` và đồng thời là tiền tố của mẫu. Với mẫu này, đó là `aa`.

Aho–Corasick không chỉ ghi nhớ một đường đã khớp. Nó duy trì trạng thái đại diện cho:

> Hậu tố dài nhất của phần văn bản đã đọc mà cũng là một tiền tố có trong trie.

Nhờ vậy, những ứng viên bắt đầu bên trong đoạn đã đọc không bị bỏ mất khi đường dài hơn thất bại.

## 4. Failure link: hậu tố thực sự dài nhất còn nằm trong trie

Với nút v khác gốc, định nghĩa:

\[
\operatorname{fail}(v)
=
\text{nút biểu diễn hậu tố thực sự dài nhất của }S(v)
\text{ có trong trie}.
\]

Gốc là lựa chọn khi không có hậu tố không rỗng phù hợp.

Quy ước:

\[
\operatorname{fail}(\text{root})=\text{root}.
\]

Với mọi nút không phải gốc:

\[
\operatorname{depth}(\operatorname{fail}(v))
<
\operatorname{depth}(v).
\]

### 4.1. Failure không nhất thiết tới terminal

Failure chỉ yêu cầu đích là một tiền tố trong trie, không yêu cầu đó là mẫu hoàn chỉnh.

Ví dụ trie của các mẫu `abcd` và `bce` có các nút abc và bc.

\[
\operatorname{fail}(\text{abc})=\text{bc}.
\]

bc chưa phải mẫu hoàn chỉnh, nhưng là trạng thái cần giữ nếu đọc tiếp e.

Vì vậy không dùng failure như “mẫu ngắn hơn tiếp theo” nếu chưa kiểm tra terminal.

### 4.2. Chuỗi failure liệt kê các hậu tố tiền tố

Từ v, đi:

\[
v,\operatorname{fail}(v),
\operatorname{fail}^2(v),\ldots,\text{root}.
\]

Các chuỗi biểu diễn có độ dài giảm dần. Chúng là những hậu tố của S(v) có trong trie.

Mọi mẫu không rỗng kết thúc tại cùng vị trí văn bản với trạng thái v phải nằm ở một nút terminal trên chuỗi này.

Đây là cơ sở của cả việc liệt kê output lẫn việc lan truyền số lần xuất hiện.

### 4.3. Vì sao không tạo chu trình ngoài gốc?

Mỗi failure của nút khác gốc giảm độ sâu thật sự. Do đó không thể quay lại một nút sâu hơn hoặc quay thành chu trình giữa các nút không phải gốc.

Gốc tự trỏ về gốc chỉ là quy ước kỹ thuật. Vòng duyệt failure thủ công phải có điều kiện dừng, tránh lặp mãi ở gốc.

## 5. Hàm chuyển go và cách dựng bằng BFS

Gọi:

\[
\operatorname{go}(v,c)
\]

là trạng thái sau khi đang ở v và đọc thêm ký tự c.

Có hai loại dữ liệu cần phân biệt:

- Cạnh trie thật: nối tới tiền tố dài thêm một ký tự.
- Chuyển automaton đã hoàn tất: có thể đi qua logic failure và tới một trạng thái không phải con trie.

### 5.1. Quy tắc chuyển

Nếu có cạnh trie thật v → u theo c:

\[
\operatorname{go}(v,c)=u.
\]

Nếu không có:

- Tại gốc: ở lại gốc.
- Ở nút khác: thử cùng c từ fail(v).

Tức là:

\[
\operatorname{go}(v,c)
=
\operatorname{go}(\operatorname{fail}(v),c)
\]

khi thiếu cạnh và v không phải gốc.

Không bỏ ký tự c khi chuyển về failure. Cùng ký tự ấy vẫn cần được xử lý ở trạng thái ngắn hơn.

### 5.2. Failure của một cạnh trie

Nếu u là con trie của v qua ký tự c và v không phải gốc:

\[
\boxed{
\operatorname{fail}(u)
=
\operatorname{go}(\operatorname{fail}(v),c)
}.
\]

Với các con trực tiếp của gốc:

\[
\operatorname{fail}(u)=\text{root}.
\]

Trường hợp con của gốc phải xử lý riêng. Nếu áp công thức như một cạnh thông thường, có thể làm failure trỏ nhầm về chính u.

### 5.3. Vì sao BFS phù hợp?

BFS xử lý nút theo độ sâu tăng dần.

Khi xử lý v:

- fail(v) có độ sâu nhỏ hơn.
- Các chuyển go của fail(v) đã sẵn sàng.
- Thông tin tổng hợp và output link của fail(v) cũng đã sẵn sàng.

Do đó có thể tính failure cho con của v và các trường tổng hợp của v bằng dữ liệu đã biết.

### 5.4. Hoàn tất bảng chuyển dày

Với bảng chữ cái nhỏ, có thể điền mọi chuyển thiếu:

~~~text
Các chuyển thiếu ở gốc -> gốc.

Với mỗi nút v theo BFS:
    với mỗi ký tự c:
        nếu có con trie u:
            fail[u] = go[fail[v]][c]
            đưa u vào hàng đợi
        nếu không:
            go[v][c] = go[fail[v]][c]
~~~

Sau khi hoàn tất, quét mỗi ký tự văn bản chỉ cần:

~~~text
state = go[state][c]
~~~

Nếu dùng cùng một mảng cho cạnh trie và go, sau build không còn phân biệt được cạnh thật chỉ bằng việc ô đó khác -1. Vì vậy:

- Chèn xong tất cả mẫu trước khi build.
- Không chèn thêm mẫu bằng thủ tục trie cũ sau khi bảng đã hoàn tất.
- Chỉ đưa các con thật vào BFS trong quá trình dựng.

Một liên kết failure mới sau khi thêm mẫu có thể thay đổi nhiều trạng thái cũ. Automaton tĩnh không tự hỗ trợ chèn động chỉ bằng tạo thêm vài nút.


## 6. Output link: đi tới terminal gần nhất trên chuỗi failure

Có thể sau khi tính trạng thái v, ta lần theo toàn bộ failure để tìm mọi mẫu kết thúc tại vị trí hiện tại. Nhưng nếu chuỗi failure dài, mỗi ký tự văn bản có thể tốn nhiều bước.

Đặt output link của v là:

\[
\operatorname{out}(v)
=
\begin{cases}
u,&\text{nếu }u=\operatorname{fail}(v)\text{ là terminal},\\
\operatorname{out}(\operatorname{fail}(v)),&\text{nếu có trạng thái như vậy},\\
\text{root},&\text{nếu không có}.
\end{cases}
\]

Một số cài đặt dùng -1 thay cho root khi không có output. Hai quy ước đều được, nhưng mọi vòng lặp phải dùng đúng quy ước đã chọn.

### 6.1. Output link có thể trỏ qua nhiều trạng thái không terminal

Nếu v có failure tới x, x lại failure tới y và chỉ y kết thúc mẫu, out(v) có thể trỏ trực tiếp tới y.

Nhờ đó, bắt đầu từ v:

~~~text
u = v
while u != root:
    xử lý các mẫu kết thúc ở u
    u = out(u)
~~~

chỉ ghé các terminal, thay vì ghé mọi nút trung gian.

Nếu v chính là terminal, xử lý v trước khi đi theo out.

### 6.2. Mẫu trùng tại cùng một terminal

Nếu nhiều ID mẫu có cùng chuỗi, chúng cùng kết thúc tại một nút.

Tại terminal, có thể lưu:

- Vector các ID mẫu.
- Số lượng ID, nếu chỉ cần đếm.
- Một giá trị tổng trọng số, nếu mục tiêu là tổng điểm.

Khi cần liệt kê ID, không chỉ in nút một lần; phải duyệt danh sách ID gắn tại nút.

Nếu hai ID trùng nhau nhưng đề chỉ hỏi có mẫu nào khớp, có thể gộp chúng cho mục tiêu đó. Không gộp khi đầu ra yêu cầu phân biệt ID.

### 6.3. Output của mẫu rỗng

Mẫu rỗng khớp tại mọi ranh giới, không phải chỉ ở trạng thái gốc sau mỗi ký tự.

Xử lý riêng:

- Trước khi quét ký tự, báo mẫu rỗng tại ranh giới 0.
- Sau mỗi ký tự thứ i, báo mẫu rỗng tại ranh giới i+1.
- Không đưa ID rỗng vào vòng output thông thường của trạng thái ký tự.

Nếu không xử lý riêng, dễ báo thiếu vị trí 0 hoặc báo sai số lần khi văn bản rỗng.

## 7. Quét văn bản và khôi phục vị trí

Sau khi build automaton, đặt state = root.

Với mỗi vị trí i của T:

1. state = go(state, T[i]).
2. Mọi mẫu không rỗng kết thúc tại i nằm ở state hoặc trên chuỗi output.
3. Nếu mẫu có độ dài m, vị trí bắt đầu là:

\[
i-m+1.
\]

Mẫu dài hơn không thể khớp nếu công thức cho kết quả âm; trong automaton, một terminal được ghé sau khi đã đọc đủ đúng độ sâu của nó nên độ dài này tự hợp lệ.

### 7.1. Ví dụ ushers

Mẫu:

~~~text
he, she, his, hers
~~~

Khi quét `ushers`:

- Sau `s h e`, state là nút she.
- she là terminal, báo she tại vị trí bắt đầu 1.
- fail(she) là he, cũng terminal, báo he tại vị trí bắt đầu 2.
- Khi đọc r tiếp theo, state chuyển theo automaton.
- Cuối văn bản, hers kết thúc tại vị trí bắt đầu 2.

Kết quả các cặp (vị trí, mẫu) gồm:

~~~text
(1, she)
(2, he)
(2, hers)
~~~

Thứ tự trong cùng vị trí tùy cách duyệt danh sách terminal và output. Nếu đề yêu cầu thứ tự cụ thể, cần sắp xếp hoặc thiết kế thứ tự lưu rõ ràng.

### 7.2. Tổng số output có thể lớn

Một văn bản ngắn và bộ mẫu có thể cho rất nhiều lần khớp do các mẫu là hậu tố của nhau.

Ví dụ các mẫu:

~~~text
a, aa, aaa, ..., a^k
~~~

trong văn bản a^n cho tổng số output:

\[
\sum_{j=1}^{k}\max(0,n-j+1),
\]

có thể là bậc hai theo n khi k cùng cỡ n.

Thời gian \(O(n+L)\) cho việc dựng và quét chỉ đúng nếu không liệt kê từng output. Nếu mục tiêu phải in Z cặp khớp, cận thời gian phải có thêm Z:

\[
O(n\sigma + L\sigma + Z)
\]

với bảng go đã hoàn tất và chi phí khởi tạo được tính theo cách lưu.

Không hứa một đầu ra kích thước bậc hai có thời gian tuyến tính theo đầu vào cộng mẫu.

## 8. Lan truyền thông tin qua failure

Nhiều bài không cần liệt kê từng ID tại mỗi vị trí. Chỉ cần tổng hợp một đại lượng cho mỗi trạng thái.

Ví dụ:

- Số lần trạng thái được thăm khi quét văn bản.
- Có xuất hiện ít nhất một lần hay không.
- Tổng trọng số mẫu kết thúc tại hoặc là hậu tố của trạng thái.
- Số văn bản vị trí mà mỗi mẫu xuất hiện.

### 8.1. Đếm số lần mỗi trạng thái được thăm

Quét văn bản với chuyển go:

\[
\operatorname{visits}[state]\mathrel{+}=1
\]

sau mỗi ký tự.

Nếu một mẫu kết thúc tại nút u, mọi lần trạng thái đang ở một nút v mà u nằm trên chuỗi failure của v đều là một lần mẫu u xuất hiện.

Cách lan truyền:

1. Tạo danh sách nút theo thứ tự BFS.
2. Duyệt các nút khác gốc theo thứ tự độ sâu giảm dần, tức đảo thứ tự BFS.
3. Cộng:

\[
\operatorname{visits}[\operatorname{fail}(v)]
\mathrel{+}=
\operatorname{visits}[v].
\]

Sau đó visits[u] là số lần u xuất hiện như trạng thái hoặc như hậu tố failure của trạng thái được thăm.

### 8.2. Vì sao phải đi ngược độ sâu?

Cạnh failure luôn đi từ nút sâu tới nút nông hơn. Muốn cộng đầy đủ đóng góp từ con về cha:

- Trẻ phải được hoàn tất trước.
- Cha nhận tổng sau.

Nếu đi BFS từ gốc xuống, có thể cộng cha quá sớm rồi bỏ sót đóng góp đến từ nút sâu chưa xử lý.

Đây là quy hoạch trên một DAG theo hướng ngược cạnh, không phải một vòng lặp tùy ý.

### 8.3. Lấy số lần xuất hiện của từng mẫu

Nếu mẫu ID kết thúc tại nút u, số lần xuất hiện của chuỗi mẫu đó bằng visits[u] (hoặc bằng một đại lượng tương ứng nếu văn bản được xử lý theo quy tắc khác).

Nếu nhiều ID trùng cùng u:

- Mỗi ID nhận cùng số lần xuất hiện.
- Nếu chỉ cần tổng số ID khớp, nhân với số ID tại u.
- Nếu ID có trọng số, áp dụng trọng số sau khi biết visits[u].

Đối với mẫu rỗng, thêm n+1 lần theo quy ước riêng, không lấy visits[root] vì visits[root] còn phụ thuộc số ký tự và quy tắc chuyển.

### 8.4. Ví dụ lan truyền

Mẫu `a` và `ba`, văn bản `baba`.

Khi quét:

- Trạng thái ba kết thúc ở a sau vị trí 1 và 3.
- Vì a là failure của ba, a cũng xuất hiện hai lần.

Có thể có visits ban đầu:

~~~text
state ba: 2
state a: 0 (trước lan truyền)
~~~

Lan truyền ba → a làm visits[a] = 2. Không cần duyệt output link cho từng vị trí nếu chỉ cần số lần của từng mẫu.

## 9. Trọng số và phép lan truyền khác nhau

Không phải mọi thông tin đều cộng giống visits.

### 9.1. Có xuất hiện hay không

Nếu chỉ cần boolean:

- Khi state được thăm, đánh dấu state = true.
- Sau đó theo failure ngược hoặc dùng output link để đánh dấu các terminal hậu tố.
- Phép gộp là OR, không phải cộng.

Nếu xử lý nhiều vị trí và cần đếm số vị trí khác nhau, phải bảo đảm mỗi vị trí đóng góp một lần theo định nghĩa. Không cộng số lần state nếu một vị trí có thể đi qua cùng terminal bằng nhiều đường biểu diễn.

### 9.2. Tổng trọng số mẫu khớp tại mỗi vị trí

Có thể đặt giá trị terminal của mỗi nút là tổng trọng số mẫu kết thúc tại đó.

Để lấy tổng trọng số của mọi mẫu là hậu tố của trạng thái v:

\[
\operatorname{score}(v)
=
\operatorname{terminalScore}(v)
+
\operatorname{score}(\operatorname{fail}(v)).
\]

Tính score theo BFS vì fail(v) nông hơn đã biết. Khi quét, cộng score(state) cho mỗi vị trí nếu mục tiêu là tổng trọng số các mẫu kết thúc ở vị trí đó.

Nếu mẫu trùng có trọng số riêng, terminalScore là tổng trọng số của các ID tại nút đó.

### 9.3. Giá trị lớn và mô-đun

Tổng số lần xuất hiện có thể lớn hơn số nút hoặc số mẫu rất nhiều. Với mẫu a, aa, ..., a^k trong a^n, tổng output bậc hai.

Chọn kiểu số theo cận tối đa của đề:

- Dùng 64-bit nếu tổng chắc chắn vừa.
- Dùng modulo nếu đề chỉ hỏi phần dư.
- Dùng số lớn hoặc cắt ngưỡng nếu chỉ cần biết có vượt một giới hạn.

Không để phép cộng tràn rồi mới lấy modulo; thực hiện kiểu số và quy tắc rút gọn phù hợp ngay từ đầu.


## 10. Hai chiều lan truyền cần phân biệt

Các công thức ở trên có hình dạng gần nhau nhưng phục vụ hai mục tiêu ngược chiều.

| Đại lượng | Công thức | Thứ tự |
|---|---|---|
| Tổng giá trị terminal trên chuỗi failure của v | value[v] = own[v] + value[fail[v]] | BFS từ nông tới sâu |
| Tổng lượt thăm đi qua v như một hậu tố | visits[fail[v]] += visits[v] | BFS đảo từ sâu tới nông |
| Terminal gần nhất trên failure | out[v] lấy từ fail[v] hoặc out[fail[v]] | BFS từ nông tới sâu |
| Nhánh có chứa mẫu cấm làm hậu tố hay không | bad[v] = ownBad[v] OR bad[fail[v]] | BFS từ nông tới sâu |

### 10.1. Cùng cây failure nhưng câu hỏi khác nhau

Có thể coi mỗi v khác gốc là con của fail(v), tạo thành một cây có gốc tại root.

Trên cây này:

- Tổng giá trị terminal dọc đường từ gốc tới v trả “những mẫu nào kết thúc khi đang ở v”.
- Tổng visits trong cây con của u trả “bao nhiêu lượt trạng thái có u làm tổ tiên failure”.

Hai câu hỏi dùng cùng cấu trúc nhưng không cùng phép duyệt.

Tránh dùng một trường vừa để lưu giá trị terminal ban đầu vừa để lưu tổng đã truyền mà không ghi rõ ý nghĩa. Khi build lại hoặc cộng lần hai, dữ liệu đã tổng hợp có thể bị cộng lặp.

### 10.2. Không truyền ngược rồi lại truyền xuôi cùng visits

Sau bước:

\[
\operatorname{visits}[\operatorname{fail}(v)]+=\operatorname{visits}[v],
\]

visits tại tổ tiên đã bao gồm đóng góp từ hậu duệ.

Nếu tiếp tục cộng visits của failure ngược xuống con rồi đọc kết quả, cùng một lần xuất hiện có thể bị tính nhiều lần.

Mỗi trường dữ liệu cần một định nghĩa cố định và một giai đoạn cập nhật phù hợp với định nghĩa đó.

## 11. Chương trình C++17: đếm từng mẫu bằng failure

### 11.1. Đề bài minh họa

Đọc:

1. Dòng đầu chứa số ID mẫu K.
2. K dòng tiếp theo, mỗi dòng là một mẫu.
3. Dòng cuối là văn bản T.

Mẫu và văn bản chỉ gồm chữ thường a đến z, có thể rỗng. Dòng rỗng thật sự biểu diễn chuỗi rỗng. Các bản ghi dùng LF hoặc CRLF; CR không thuộc nội dung.

Các mẫu trùng nhau vẫn là các ID riêng, theo thứ tự đầu vào.

Giới hạn:

\[
0\le K\le200\,000,
\]

\[
\sum |P_i|\le200\,000,
\]

\[
0\le |T|\le1\,000\,000.
\]

In:

- K dòng đầu: số lần xuất hiện của từng ID mẫu, cho phép chồng lấn.
- Dòng cuối: tổng số lần xuất hiện trên tất cả ID.

Mẫu rỗng có \(|T|+1\) lần xuất hiện. Nếu hai ID có cùng chuỗi, mỗi ID nhận cùng số lần và đóng góp riêng vào tổng.

### 11.2. Thiết kế dữ liệu

Mỗi nút lưu:

- `next`: ban đầu là cạnh trie, sau build là bảng go.
- `fail`: failure link.
- `out`: terminal gần nhất trên chuỗi failure, hoặc 0.
- `terminalCount`: số ID không rỗng kết thúc **đúng** tại nút.
- `suffixCount`: tổng số ID không rỗng kết thúc tại nút hoặc trên chuỗi failure.

Một vector riêng lưu nút kết thúc của mỗi ID. Với ID rỗng, lưu -1.

Chương trình tính số lần theo hai cách dùng cho hai đầu ra:

- Dùng visits và BFS đảo để lấy số lần của từng ID.
- Trong lúc quét, cộng suffixCount[state] để lấy tổng của các ID không rỗng; thêm phần đóng góp mẫu rỗng riêng.

Hai đại lượng có cùng mục tiêu tổng khi cộng kết quả từng ID, nhưng được xây từ hai hướng lan truyền khác nhau. out cũng được dựng để thể hiện đầy đủ cấu trúc; phép đếm trong main không cần lần theo nó.

### 11.3. Mã nguồn

~~~cpp
#include <array>
#include <cassert>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

struct Node {
    array<int, 26> next;
    int fail;
    int out;
    int terminalCount;
    long long suffixCount;

    Node()
        : fail(0),
          out(0),
          terminalCount(0),
          suffixCount(0) {
        next.fill(-1);
    }
};

struct CountResult {
    vector<long long> perPattern;
    long long total;
};

class AhoCorasick {
public:
    AhoCorasick() : built_(false) {
        nodes_.reserve(200'001);
        nodes_.emplace_back();
    }

    void addPattern(const string& pattern) {
        assert(!built_);

        if (pattern.empty()) {
            endNode_.push_back(-1);
            return;
        }

        int v = 0;

        for (char ch : pattern) {
            int c = ch - 'a';
            int child = nodes_[v].next[c];

            if (child == -1) {
                child = static_cast<int>(nodes_.size());
                nodes_.emplace_back();
                nodes_[v].next[c] = child;
            }

            v = child;
        }

        ++nodes_[v].terminalCount;
        endNode_.push_back(v);
    }

    void build() {
        assert(!built_);
        built_ = true;

        bfsOrder_.clear();
        bfsOrder_.push_back(0);

        for (int c = 0; c < 26; ++c) {
            int child = nodes_[0].next[c];

            if (child == -1) {
                nodes_[0].next[c] = 0;
            } else {
                nodes_[child].fail = 0;
                nodes_[child].out = 0;
                nodes_[child].suffixCount =
                    nodes_[child].terminalCount;
                bfsOrder_.push_back(child);
            }
        }

        for (
            size_t index = 1;
            index < bfsOrder_.size();
            ++index
        ) {
            int v = bfsOrder_[index];

            for (int c = 0; c < 26; ++c) {
                int child = nodes_[v].next[c];
                int failureState = nodes_[v].fail;

                if (child == -1) {
                    nodes_[v].next[c] =
                        nodes_[failureState].next[c];
                    continue;
                }

                int f = nodes_[failureState].next[c];
                nodes_[child].fail = f;

                if (nodes_[f].terminalCount > 0) {
                    nodes_[child].out = f;
                } else {
                    nodes_[child].out = nodes_[f].out;
                }

                nodes_[child].suffixCount =
                    nodes_[child].terminalCount
                    + nodes_[f].suffixCount;

                bfsOrder_.push_back(child);
            }
        }
    }

    CountResult countIn(const string& text) const {
        assert(built_);

        vector<long long> visits(nodes_.size(), 0);
        int state = 0;
        long long total = 0;

        for (char ch : text) {
            int c = ch - 'a';
            state = nodes_[state].next[c];

            ++visits[state];
            total += nodes_[state].suffixCount;
        }

        for (
            size_t index = bfsOrder_.size();
            index > 1;
            --index
        ) {
            int v = bfsOrder_[index - 1];
            visits[nodes_[v].fail] += visits[v];
        }

        vector<long long> answer(endNode_.size(), 0);
        long long emptyOccurrences =
            static_cast<long long>(text.size()) + 1;

        for (size_t id = 0; id < endNode_.size(); ++id) {
            int v = endNode_[id];

            if (v == -1) {
                answer[id] = emptyOccurrences;
                total += emptyOccurrences;
            } else {
                answer[id] = visits[v];
            }
        }

        return {answer, total};
    }

private:
    vector<Node> nodes_;
    vector<int> endNode_;
    vector<int> bfsOrder_;
    bool built_;
};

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
    int patternCount;

    if (!(parser >> patternCount)) {
        return 0;
    }

    AhoCorasick automaton;

    for (int id = 0; id < patternCount; ++id) {
        string pattern;

        if (!readLineRecord(cin, pattern)) {
            return 0;
        }

        automaton.addPattern(pattern);
    }

    string text;
    if (!readLineRecord(cin, text)) {
        return 0;
    }

    automaton.build();
    CountResult result = automaton.countIn(text);

    for (long long count : result.perPattern) {
        cout << count << '\n';
    }

    cout << result.total << '\n';

    return 0;
}
~~~

### 11.4. Ví dụ có mẫu trùng và mẫu rỗng

Đầu vào:

~~~text
6
he
she
his
hers
he

ushers
~~~

Dòng rỗng giữa he thứ hai và ushers là mẫu ID cuối cùng.

Đầu ra:

~~~text
1
1
0
1
1
7
11
~~~

Văn bản dài 6:

- he ở vị trí 2, nên cả hai ID he đều có một lần.
- she ở vị trí 1.
- his không xuất hiện.
- hers ở vị trí 2.
- Mẫu rỗng có 7 lần.
- Tổng là \(1+1+0+1+1+7=11\).

### 11.5. Ví dụ không có mẫu

Đầu vào:

~~~text
0
abc
~~~

Đầu ra:

~~~text
0
~~~

Trie chỉ có gốc, mọi chuyển ở gốc về gốc. Không ID nào đóng góp số lần xuất hiện.

Nếu có K mẫu rỗng và không có mẫu không rỗng, automaton vẫn chỉ có gốc. Mỗi ID được trả \(|T|+1\), tổng là:

\[
K(|T|+1).
\]

## 12. Chứng minh cách đếm

### 12.1. Bất biến trạng thái

Sau khi đọc T[0..i], state biểu diễn hậu tố dài nhất của đoạn đã đọc mà là một tiền tố trong trie.

Chuyển go giữ tính chất này:

- Nếu có thể mở rộng bằng cạnh thật, trạng thái dài nhất được mở rộng.
- Nếu không, failure xét các hậu tố tiền tố theo độ dài giảm dần.
- Gốc đảm bảo luôn có một trạng thái hợp lệ.

Một mẫu kết thúc tại i khi và chỉ khi terminal của nó nằm trên chuỗi failure từ state, tính cả chính state.

### 12.2. Tại sao suffixCount cho tổng ở mỗi vị trí?

terminalCount[v] đếm các ID kết thúc đúng tại v.

Những mẫu còn lại kết thúc khi state = v nằm trên chuỗi failure bắt đầu ở fail(v). Chúng được đếm bởi suffixCount[fail(v)].

Hai nhóm terminal khác nhau, nên:

\[
\operatorname{suffixCount}[v]
=
\operatorname{terminalCount}[v]
+
\operatorname{suffixCount}[\operatorname{fail}(v)].
\]

Cộng suffixCount[state] sau mỗi ký tự đếm mỗi lần xuất hiện của mỗi ID không rỗng đúng một lần tại vị trí kết thúc của nó.

### 12.3. Tại sao visits sau lan truyền cho từng terminal?

Mỗi vị trí kết thúc i ban đầu đóng một lượt cho đúng state của nó.

Trong cây failure, terminal u là tổ tiên của state khi và chỉ khi mẫu u kết thúc tại vị trí i.

Duyệt đảo BFS và cộng visits từ v lên fail(v) tạo tổng số lượt trong cây con failure tại mỗi u. Vì vậy visits[u] chính là số vị trí kết thúc khớp mẫu u.

Mỗi nút chỉ có một cha failure, nên một lượt được truyền tới mỗi tổ tiên đúng một lần. Không nhân số lượt với terminalCount khi truyền: các ID trùng nhận cùng visits tại bước ánh xạ đầu ra.

### 12.4. Mẫu rỗng không dùng visits[root]

Sau lan truyền, visits[root] thường bằng n vì mỗi ký tự tạo một lượt rồi cuối cùng truyền tới gốc. Nhưng mẫu rỗng có n+1 lần do có cả ranh giới trước ký tự đầu.

Lấy visits[root] làm số lần của mẫu rỗng sẽ thiếu một lần. Xử lý riêng còn tránh việc đưa gốc vào chuỗi output tự lặp.

## 13. Chi phí của chương trình

Chèn mẫu mất \(O(L+K)\), trong đó K bao gồm cả việc ghi ID rỗng hoặc trùng.

Mỗi nút có 26 ô chuyển. Build mất:

\[
O(\sigma V).
\]

Quét văn bản và cộng visits mất \(O(n)\). Lan truyền visits mất \(O(V)\). Ánh xạ câu trả lời mất \(O(K)\).

Tổng:

\[
\boxed{O(L+\sigma V+n+K)}.
\]

Với \(\sigma=26\) cố định và \(V\le L+1\), đây là:

\[
O(L+n+K).
\]

Bộ nhớ:

\[
O(\sigma V+V+K),
\]

ngoài văn bản đang giữ.

Mỗi Node có bảng 26 int và ba trường int, cùng một long long. Kích thước thật còn phụ thuộc padding; nên tính bằng `sizeof(Node)` trong môi trường cài nếu giới hạn bộ nhớ sát. Các vector visits, bfsOrder và endNode cũng phải được cộng vào tổng.

Mỗi ID có nhiều nhất n+1 lần, nên tổng theo giới hạn minh họa không vượt:

\[
200\,000\cdot1\,000\,001,
\]

vừa kiểu long long. Một biến int không đủ cho tổng này.


## 14. Khi cần liệt kê: output link thay cho sao chép danh sách

Chương trình ở mục 11 không lưu từng ID tại nút vì chỉ cần đếm. Muốn liệt kê các cặp (ID, vị trí), bổ sung một danh sách ID gốc:

~~~cpp
vector<int> terminalIds;
~~~

trong mỗi nút, rồi thêm ID khi chèn mẫu không rỗng.

Sau mỗi chuyển state tại vị trí i:

~~~cpp
int u = state;

while (u != 0) {
    for (int id : nodes[u].terminalIds) {
        int start = i - patternLength[id] + 1;
        // Báo ID id tại đoạn [start, i + 1).
    }

    u = nodes[u].out;
}
~~~

Đây là đoạn minh họa cho một lớp có thể truy cập nodes và patternLength; nó không phải lời gọi trực tiếp lên các trường private của chương trình trước.

Nếu state không terminal, vòng đầu không báo ID nào rồi out đưa tới terminal hậu tố gần nhất. Sau đó mỗi bước out đều tới terminal khác hoặc gốc.

### 14.1. Thời gian liệt kê

Mỗi ký tự văn bản gây nhiều nhất một lượt kiểm tra state không terminal ban đầu. Các nút còn lại được đi qua trên chuỗi output đều báo ít nhất một ID.

Vì vậy tổng chi phí quét và duyệt output là:

\[
O(n+Z),
\]

ngoài thời gian build. Z bao gồm từng ID trùng nếu phải liệt kê riêng.

Cận đầy đủ với bảng chuyển dày là:

\[
O(L+\sigma V+n+K+Z).
\]

Không cần một thừa số độ dài chuỗi failure cho mỗi ký tự.

### 14.2. Vì sao không chép mọi output của failure vào con?

Một cách dễ viết là:

~~~text
ids[v] = ids gốc kết thúc tại v
ids[v] += toàn bộ ids[fail[v]]
~~~

Cách này đúng về danh sách kết quả nếu quản lý trùng phù hợp, nhưng bộ nhớ có thể tăng rất lớn.

Với các mẫu:

~~~text
a, aa, aaa, ..., a^k
~~~

nút a^j nhận j ID. Tổng kích thước các danh sách sao chép là:

\[
1+2+\cdots+k=\Theta(k^2),
\]

trong khi trie chỉ có k+1 nút.

Output link giữ một chỉ số mỗi nút, còn mỗi ID chỉ nằm ở terminal gốc của nó. Nó trì hoãn việc đi qua các mẫu hậu tố tới lúc thật sự cần xuất chúng.

Nếu chỉ cần một tổng hoặc một cờ, dùng trường tổng hợp thay cho cả sao chép danh sách lẫn liệt kê output.

### 14.3. Thứ tự báo kết quả

Chuỗi output thường đi từ mẫu dài tới ngắn tại cùng vị trí kết thúc. Các ID trùng tại một terminal theo thứ tự lưu.

Đề có thể yêu cầu:

- Tăng theo vị trí kết thúc.
- Tăng theo vị trí bắt đầu.
- Tăng theo ID.
- Chỉ đếm, không cần thứ tự.

Một lượt quét theo vị trí kết thúc không tự cho thứ tự tăng theo vị trí bắt đầu khi các mẫu có độ dài khác nhau. Phải thiết kế bước thu thập/sắp xếp đúng yêu cầu, và tính thêm chi phí lưu Z kết quả nếu cần.

## 15. Những thông tin có thể tổng hợp theo BFS

### 15.1. Có chứa mẫu cấm làm hậu tố

Giả sử terminal đánh dấu một mẫu cấm. Đặt:

\[
\operatorname{bad}[v]
=
\operatorname{ownBad}[v]
\lor
\operatorname{bad}[\operatorname{fail}(v)].
\]

Khi đang ở v, bad[v] cho biết có mẫu cấm nào kết thúc ngay tại vị trí hiện tại không.

Điều này hữu ích trong quy hoạch động sinh chuỗi: chỉ đi qua các trạng thái chưa bad để tránh tạo mẫu cấm ở bất kỳ vị trí nào.

Nếu chỉ kiểm tra ownBad tại v, có thể bỏ sót mẫu cấm là hậu tố của một tiền tố mẫu khác.

### 15.2. Bad ở trạng thái khác “đã từng khớp trong lịch sử”

Một trạng thái không bad không khẳng định phần văn bản trước đó chưa từng chứa mẫu cấm.

Ví dụ mẫu cấm a, văn bản ab:

- Sau a, có một lần khớp.
- Sau b, trạng thái có thể về gốc và bad[state] bằng false.
- Toàn văn bản ab vẫn đã chứa a.

Muốn trả lời “văn bản đã gặp mẫu cấm chưa”, cần giữ thêm:

\[
\operatorname{everBad}
\leftarrow
\operatorname{everBad}\lor\operatorname{bad}[state].
\]

Hoặc trong bài sinh chuỗi tránh mẫu, loại chuyển ngay khi nó tạo bad; khi đó các đường còn lại mới có lịch sử hợp lệ.

### 15.3. Bitmask các mẫu ngắn về số lượng

Nếu chỉ có ít ID hoặc ít nhóm mẫu, có thể gán mỗi nhóm một bit.

Đặt ownMask[v] cho các nhóm kết thúc đúng tại v, rồi:

\[
\operatorname{mask}[v]
=
\operatorname{ownMask}[v]
\mathbin{\vert}
\operatorname{mask}[\operatorname{fail}(v)].
\]

mask[state] mô tả nhóm nào kết thúc ở vị trí hiện tại. Muốn biết các nhóm đã từng gặp trên toàn đoạn văn bản, OR vào một biến lịch sử riêng.

Cần bảo đảm số bit vừa kiểu dùng. Không thực hiện phép dịch một số int quá số bit hoặc dùng `1 << id` với ID lớn rồi mới gán sang kiểu rộng.

Nếu nhóm mẫu có thể nhiều hơn số bit của một kiểu số, dùng cấu trúc bitset phù hợp và tính chi phí theo số khối máy, thay vì coi mọi phép OR là hằng số.

### 15.4. Giá trị nhỏ nhất hoặc lớn nhất

Nếu mỗi terminal có một chi phí hoặc nhãn, có thể truyền min/max dọc failure khi mục tiêu là chọn tốt nhất trong các mẫu kết thúc tại cùng vị trí.

Ví dụ:

\[
\operatorname{best}[v]
=
\min\left(
\operatorname{ownBest}[v],
\operatorname{best}[\operatorname{fail}(v)]
\right).
\]

Phải có phần tử trung hòa đúng khi không có terminal, như một giá trị vô cùng đã được chọn an toàn.

Không dùng số 0 làm “không có” nếu 0 cũng là một chi phí hợp lệ mà bài cho phép.

### 15.5. Đại lượng tổng hợp không thay thế thông tin chi tiết

Nếu chỉ lưu tổng số mẫu, không thể suy ra các ID cụ thể.

Nếu chỉ lưu boolean, không thể suy ra số lần.

Nếu chỉ lưu min, các mẫu có chi phí lớn hơn đã bị mất khỏi đại lượng tổng hợp.

Chọn dữ liệu lưu từ câu hỏi đầu ra. Lưu quá ít sẽ không thể khôi phục; lưu mọi chi tiết có thể làm bộ nhớ và thời gian vượt giới hạn.

## 16. Số lần xuất hiện, có xuất hiện và số văn bản chứa mẫu

Ba mục tiêu sau khác nhau:

1. Mẫu xuất hiện bao nhiêu lần trong một văn bản.
2. Mẫu có xuất hiện ít nhất một lần không.
3. Có bao nhiêu văn bản khác nhau chứa mẫu.

Ví dụ mẫu a trong hai văn bản `aaaa` và `b`:

- Tổng số lần xuất hiện là 4.
- Mẫu có xuất hiện trong tập văn bản.
- Số văn bản chứa mẫu là 1.

Không cộng số lần xuất hiện rồi xem đó là số văn bản chứa mẫu.

### 16.1. Đếm riêng cho từng văn bản

Nếu dùng visits như chương trình chính:

1. Khởi tạo visits về 0 cho một văn bản.
2. Quét, lan truyền.
3. Với từng terminal cần xét, nếu số lần dương thì cộng 1 vào số văn bản chứa mẫu.
4. Chuyển sang văn bản kế tiếp, làm mới dữ liệu lượt thăm.

Cách trực tiếp này tốn thêm \(O(V+K)\) mỗi văn bản, ngoài độ dài văn bản. Nếu có rất nhiều văn bản ngắn, chi phí đó cần được tính rõ.

Có thể có các kỹ thuật gắn nhãn lần xử lý hoặc tổ chức cây failure để giảm công việc, nhưng chúng cần một thiết kế riêng. Chỉ đổi visits sang boolean không tự loại chi phí duyệt toàn bộ nút.

### 16.2. Reset trạng thái giữa các văn bản độc lập

Nếu hai văn bản là hai bản ghi độc lập, state phải về gốc ở đầu mỗi bản ghi.

Nếu không reset, có thể nhận một mẫu đi qua ranh giới hai văn bản dù đề không cho phép.

Ngược lại, nếu dữ liệu chỉ là các khối của **cùng một** văn bản liên tục, phải giữ state qua ranh giới khối để không bỏ mẫu cắt ngang khối.

Ranh giới logic của bài quyết định có reset hay không; ranh giới bộ đệm đọc không tự là một ký tự.

### 16.3. Không tái sử dụng visits đã lan truyền như dữ liệu thô

Sau một lần lan truyền, visits không còn chỉ là số lần trực tiếp thăm trạng thái. Nó đã chứa lượt của các hậu duệ failure.

Nếu quét thêm dữ liệu vào mảng đó rồi lan truyền toàn bộ lần nữa, đóng góp cũ bị truyền lặp.

Có thể:

- Tạo mảng mới cho mỗi lần đếm.
- Giữ riêng mảng lượt thăm thô và tạo bản sao khi cần tổng hợp.
- Chỉ lan truyền một lần sau khi đã gom đủ các lượt thăm thô cần cộng.

Phải xác định vòng đời của mảng, đặc biệt khi biến một chương trình một văn bản thành nhiều văn bản.

## 17. Bảng chữ cái và vòng đời automaton

### 17.1. Ký tự ngoài bảng

Mã ở mục 11 dùng ch - 'a' và chỉ đúng với a đến z.

Nếu văn bản được phép có ký tự ngoài bảng mẫu, cần xác định cách xử lý. Khi ký tự đó không thể nằm trong bất kỳ mẫu không rỗng nào, nó có thể làm trạng thái về gốc. Nhưng không được truy cập mảng 26 bằng chỉ số âm hoặc quá 25 trước khi quyết định như vậy.

Với bảng byte hoặc ký hiệu lớn, đổi cách lưu chuyển và phân tích lại \(O(\sigma V)\).

### 17.2. Chuyển dày và chuyển thưa

Bảng dày:

- Quét mỗi ký tự bằng một truy cập.
- Build và bộ nhớ có thừa số \(\sigma\).
- Phù hợp bảng nhỏ.

Bảng thưa:

- Lưu các cạnh trie thật hoặc chỉ một phần chuyển.
- Có thể phải lần theo failure hoặc dùng ghi nhớ chuyển.
- Chi phí tra cạnh phụ thuộc cấu trúc lưu.
- Cần một phân tích riêng, không mặc định mọi phiên bản có cùng cận build.

Không lấy cận quét của bảng đã hoàn tất rồi áp trực tiếp cho một cách cài có tra map và vòng lặp failure mà chưa xét chi phí của chúng.

### 17.3. Sau build là một cấu trúc tĩnh

Trong mã minh họa, next đã bị điền cả các chuyển suy ra từ failure.

Nếu gọi addPattern sau build:

- Một ô next không còn cho biết có cạnh trie thật không.
- Các failure cũ có thể không còn là hậu tố dài nhất theo bộ tiền tố mới.
- Output và suffixCount cũng có thể sai.

Cờ built và assert diễn đạt hợp đồng không thêm mẫu sau build. Nếu đề có cập nhật bộ mẫu động, cần mô hình khác hoặc xây lại theo cách được tính chi phí.

### 17.4. Không build lại trên bảng đã hoàn tất

Ngay cả khi không thêm mẫu, gọi lại build của mã trên là sai hợp đồng: mọi chuyển thiếu trước đó đã được thay bằng trạng thái thật, nên chúng có thể bị hiểu nhầm là con trie và đưa lặp vào BFS.

Muốn hỗ trợ build lại, giữ riêng cạnh trie ban đầu hoặc tái tạo cấu trúc từ dữ liệu mẫu. Không xóa cờ kiểm tra rồi cho rằng một hàm build luôn có tính lặp lại an toàn.


## 18. Những lỗi thường gặp

### 18.1. Failure của con gốc trỏ về chính nó

Với cạnh root → u qua c, nếu tính:

\[
\operatorname{fail}(u)=\operatorname{go}(\text{root},c),
\]

kết quả chính là u.

Điều đó phá tính giảm độ sâu và có thể tạo vòng lặp. Con trực tiếp của gốc phải có failure bằng gốc.

### 18.2. Chỉ báo terminal của state

Với mẫu he và she, khi state là she, he vẫn kết thúc tại cùng vị trí.

Cần output link hoặc một trường tổng hợp đã tính qua failure. Cờ terminal của state chỉ mô tả các mẫu kết thúc đúng tại nút đó.

### 18.3. Xem mọi failure là một mẫu

Failure có thể trỏ tới một tiền tố chưa phải mẫu hoàn chỉnh.

Chỉ báo kết quả ở terminal. Output link tồn tại để bỏ qua các nút không terminal, không phải để thay failure trong việc tính chuyển trạng thái.

### 18.4. Trả về gốc nhưng bỏ ký tự đang xét

Khi thiếu cạnh tại v, ký tự hiện tại vẫn có thể khớp từ fail(v) hoặc từ gốc.

Với aab trong aaab, bỏ ký tự khi thất bại sẽ làm mất ứng viên bắt đầu bên trong đoạn đã đọc.

Bảng go đã hoàn tất gói quy tắc thử lại cùng ký tự vào một chuyển.

### 18.5. Output link trỏ tới chính nút

out(v) chỉ đi trên chuỗi failure thực sự, nên phải tới nút nông hơn nếu khác gốc.

Nếu dùng terminal của chính v để đặt out(v) = v, vòng liệt kê sẽ báo lặp vô hạn.

Xử lý terminal của state riêng, rồi đi tới out(state).

### 18.6. Cộng số lượt thăm theo BFS xuôi

Nếu u là failure của v, visits[v] có thể còn nhận thêm từ các nút sâu hơn.

Cộng v lên u trước khi v nhận đủ rồi không quay lại sẽ thiếu số lần. Dùng BFS đảo cho phép gom đủ mỗi nút trước khi truyền lên cha.

### 18.7. Nhân số lượt với số ID khi truyền

Nếu terminal có hai ID trùng, visits tại đó vẫn là số vị trí mà **chuỗi** xuất hiện.

Nhân visits với terminalCount rồi truyền lên failure sẽ làm sai số lần của những mẫu hậu tố.

Giữ visits là lượt vị trí, truyền mỗi lượt một lần. Nhân hoặc ánh xạ theo ID ở bước tính mục tiêu phù hợp.

### 18.8. Đếm mẫu rỗng như một terminal gốc thông thường

Gốc tự failure về gốc. Nếu gốc là một output thông thường, dễ tạo vòng hoặc báo mẫu rỗng nhiều lần sai quy tắc.

Xử lý n+1 ranh giới riêng. Với văn bản rỗng, vẫn có một lần cho mỗi ID rỗng.

### 18.9. Sao chép output làm bộ nhớ tăng bậc hai

Một danh sách tại mỗi nút có thể chứa toàn bộ terminal của các failure tổ tiên. Các mẫu dạng a, aa, aaa, ... là ca dễ làm tổng danh sách lớn.

Nếu chỉ đếm, lưu tổng. Nếu cần liệt kê, giữ ID tại terminal gốc và đi output link.

### 18.10. Lẫn visits thô với visits đã truyền

Chạy lan truyền lần hai trên cùng mảng sau khi đã gom cây con sẽ cộng lại đóng góp cũ.

Chương trình chính tạo visits mới mỗi lần countIn, nên không có vấn đề này. Khi tối ưu tái dùng bộ nhớ, phải reset hoặc lưu tách dữ liệu theo đúng vòng đời.

### 18.11. Cho rằng cờ của trạng thái lưu toàn bộ lịch sử

bad[state] hoặc mask[state] chỉ mô tả các mẫu kết thúc ở vị trí hiện tại.

Muốn biết đã từng gặp phải tích lũy lịch sử riêng hoặc đưa lịch sử vào trạng thái quy hoạch động.

Một trạng thái có thể trở về gốc sau khi trước đó đã có nhiều lần khớp.

### 18.12. Giữ tham chiếu vector qua lúc tạo nút

Trong chèn trie, một tham chiếu tới next hoặc Node có thể mất hiệu lực khi vector cấp phát lại.

Dùng chỉ số bằng giá trị và truy cập lại nodes[v] sau emplace_back như mã minh họa. reserve là tối ưu cấp phát, không phải lý do để viết một thao tác vốn không an toàn nếu cận thay đổi.

## 19. Bộ ca kiểm thử tập trung

### 19.1. Mẫu là hậu tố của mẫu khác

Mẫu:

~~~text
he
she
~~~

Văn bản:

~~~text
she
~~~

Mỗi mẫu có một lần. Tổng là 2.

Ca này phát hiện việc chỉ đọc terminal tại state.

### 19.2. Failure tới nút không terminal

Mẫu:

~~~text
abcd
bce
~~~

Khi đọc tiền tố văn bản `abc`, failure của trạng thái abc là bc. bc không kết thúc mẫu, nhưng cần được giữ để ký tự e tiếp theo tạo bce.

Văn bản `abce` có:

- abcd: 0.
- bce: 1.

Nếu chỉ cho failure trỏ terminal, phần bc cần cho chuyển tiếp sẽ bị mất.

### 19.3. Chồng lấn và nhiều terminal hậu tố

Mẫu:

~~~text
a
aa
aaa
~~~

Văn bản:

~~~text
aaaa
~~~

Kết quả:

| Mẫu | Số lần |
|---|---:|
| a | 4 |
| aa | 3 |
| aaa | 2 |

Tổng là 9.

Chuỗi output tại trạng thái aaa phải cho phép báo aaa, aa, a. Lan truyền visits phải tạo đúng ba số trên mà không cần liệt kê từng kết quả.

### 19.4. Mẫu trùng và mẫu rỗng

Các ID theo thứ tự:

~~~text
a
a
aa
rỗng
~~~

Văn bản aaaa cho:

\[
4,4,3,5.
\]

Tổng:

\[
4+4+3+5=16.
\]

Hai ID a nhận cùng 4 lần, không phải mỗi ID nhận 8 lần. Mẫu rỗng có 5 lần, không phải visits[root] = 4.

### 19.5. Văn bản rỗng

Với mẫu a, aa và rỗng:

\[
0,0,1.
\]

Tổng là 1.

Vòng quét không chạy nhưng bước tạo đáp án rỗng vẫn phải hoạt động. Không truy cập T[0] hoặc dùng n-1 để khởi tạo vòng ngược trên chuỗi.

### 19.6. Không có ký tự khớp

Mẫu a và bb, văn bản ccc:

- Mọi chuyển giữ hoặc đưa về gốc.
- Hai số lần đều 0.
- visits[root] có thể dương, nhưng không được coi là số lần của mẫu không rỗng nào.

### 19.7. Một đường dài và nhiều nhánh

Thử:

- Một mẫu rất dài gần tổng giới hạn.
- Nhiều mẫu chung tiền tố dài rồi khác ký tự cuối.
- Đủ 26 con trực tiếp của gốc.
- Mẫu mà một hậu tố dài là tiền tố của mẫu khác.
- K bằng 0.
- Mọi mẫu đều rỗng.
- Nhiều ID trùng một mẫu dài.

Các ca này kiểm tra cận số nút, khởi tạo chuyển gốc, terminalCount và việc không dùng đệ quy để build/lan truyền.

### 19.8. Nhiều văn bản hay một văn bản chia khối

Mẫu ab:

- Hai văn bản độc lập `a` và `b`: tổng số lần là 0.
- Một văn bản `ab` được đọc bằng hai khối `a`, `b`: số lần là 1.

Sự khác biệt nằm ở việc có reset state tại ranh giới hay không. Bộ kiểm thử cần phản ánh đúng mô hình đầu vào mà chương trình cam kết.

## 20. Tự kiểm chứng bằng cách tìm trực tiếp

Trên văn bản ngắn, với mỗi ID mẫu:

1. Nếu mẫu rỗng, đáp án là n+1.
2. Nếu mẫu không rỗng, thử mọi vị trí bắt đầu hợp lệ.
3. So trực tiếp từng ký tự.
4. Đếm tất cả, kể cả chồng lấn.
5. So vector kết quả với automaton.
6. Cộng vector để đối chiếu total.

Cách này chậm trên dữ liệu lớn nhưng đơn giản và độc lập với failure/output, thích hợp làm đáp án tham chiếu cho ca nhỏ.

### 20.1. Kiểm tra ba cách đếm

Với dữ liệu nhỏ, có thể đối chiếu:

- Đếm bằng tìm trực tiếp từng mẫu.
- Liệt kê bằng output link rồi tăng đếm theo ID.
- Đếm visits bằng lan truyền BFS đảo.

Ba kết quả phải giống nhau. Nếu chỉ một cách khác hai cách còn lại, có thêm căn cứ để khoanh vùng lỗi.

Tổng số ID khớp cũng phải bằng:

\[
\sum_{\text{ID}} \operatorname{answer}[\text{ID}],
\]

và bằng tổng suffixCount của các trạng thái khi quét, cộng riêng phần mẫu rỗng.

### 20.2. Kiểm tra link theo định nghĩa

Trên trie rất nhỏ, có thể lấy S(v) rồi thử lần lượt các hậu tố thực sự theo độ dài giảm dần. Hậu tố đầu tiên có đường trong trie là failure đúng.

Kiểm output link bằng cách đi chuỗi failure thủ công và chọn terminal đầu tiên.

Các bất biến cần có:

\[
\operatorname{fail}(\text{root})=\text{root},
\]

\[
\operatorname{depth}(\operatorname{fail}(v))
<
\operatorname{depth}(v)\quad(v\ne\text{root}).
\]

Nếu out(v) khác gốc:

- Nó phải là terminal.
- Nó phải nằm trên chuỗi failure thực sự của v.
- Không có terminal nằm giữa v và out(v) trên chuỗi đó.

Đừng chỉ kiểm tra rằng out trỏ tới một terminal bất kỳ: nó còn phải là terminal hậu tố gần nhất.

### 20.3. Tính chất khi biến đổi đầu vào

Các quan hệ hỗ trợ kiểm thử:

- Đổi thứ tự ID mẫu không thay số lần của mỗi chuỗi; chỉ đổi thứ tự kết quả tương ứng.
- Thêm một ID trùng mẫu không đổi số lần của các ID cũ; tổng tăng đúng số lần chuỗi mẫu ấy.
- Thêm mẫu mới có thể đổi cấu trúc failure, nhưng số lần của các mẫu cũ trên cùng văn bản phải giữ nguyên.
- Đổi tên ký tự bằng một ánh xạ một-một dùng chung cho mẫu và văn bản giữ mọi số lần.
- Chia một văn bản thành các khối khác nhau không đổi đáp án nếu giữ state và gom visits thô đúng cách.
- Đếm tổng các văn bản độc lập phải tương đương đếm riêng rồi cộng, với trạng thái reset giữa các văn bản.

Thêm mẫu mới yêu cầu xây lại automaton trong cách cài tĩnh. Quan hệ “kết quả cũ giữ nguyên” mô tả bài toán, không cho phép bỏ qua bước build cần thiết.

## 21. Đọc phản hồi của hệ thống chấm

### 21.1. Wrong Answer

Nếu chỉ sai khi mẫu là hậu tố mẫu khác, kiểm tra output hoặc lan truyền qua failure.

Nếu số lần của mẫu dài đúng nhưng mẫu ngắn bị thiếu, kiểm tra chiều duyệt visits và việc có bỏ terminal hậu tố không.

Nếu mẫu trùng bị nhân thừa, kiểm tra vị trí dùng terminalCount: visits phải đếm vị trí, không đếm ID.

Nếu sai đúng một lần với mẫu rỗng, kiểm tra ranh giới 0 trước ký tự đầu.

Nếu sai sau khi xử lý nhiều văn bản, kiểm tra reset state và reset mảng đã lan truyền.

### 21.2. Runtime Error hoặc lặp vô hạn

Kiểm tra:

- Con gốc có failure về gốc hay về chính nó.
- out có trỏ tới chính state không.
- Vòng output có dừng ở sentinel đúng không.
- Có coi các chuyển đã điền là con trie khi build lại không.
- Chỉ số ký tự có nằm trong bảng không.
- Có dùng tham chiếu vector đã mất hiệu lực không.

Với quy tắc độ sâu giảm, chuỗi failure/output không thể lặp ngoài gốc. Nếu chương trình lặp vô hạn, đó là lỗi link hoặc điều kiện dừng, không phải một đặc điểm tự nhiên của mẫu lặp.

### 21.3. Time Limit Exceeded

Nếu chỉ cần đếm nhưng đang duyệt output cho mỗi vị trí, dữ liệu nhiều mẫu hậu tố có thể tạo Z rất lớn.

Dùng:

- suffixCount nếu chỉ cần tổng.
- visits và BFS đảo nếu cần số lần từng mẫu.
- output link khi đầu ra thật sự cần liệt kê.

Nếu phải liệt kê Z kết quả, thời gian tương ứng với Z là phần không thể bỏ khỏi cận.

Cũng tính số lần làm mới/lan truyền toàn bộ V nút khi có nhiều văn bản. Một văn bản ngắn không làm chi phí \(O(V)\) mỗi lần biến mất.

### 21.4. Memory Limit Exceeded

Các nguồn bộ nhớ chính:

- Bảng chuyển \(\sigma V\).
- Danh sách ID gốc tại terminal.
- Visits, thứ tự BFS và ánh xạ ID.
- Danh sách output đã sao chép nếu có.
- Văn bản và các kết quả được giữ trước khi in.

Không giữ toàn bộ Z kết quả nếu đầu ra có thể xử lý từng lần và không yêu cầu sắp xếp toàn cục.

Nếu bảng chữ cái lớn, bảng chuyển dày có thể không phù hợp. Đổi cấu trúc lưu cần đi kèm phân tích thời gian tra cạnh và dựng chuyển.


## 22. Bài tập tự thực hành

### 22.1. Đề bài

**Bài 1 — Dựng failure và output.**

Bộ mẫu là:

~~~text
a
ba
aba
~~~

1. Vẽ trie.
2. Tính fail cho các nút a, b, ab, ba, aba.
3. Tính out của các nút đó, dùng gốc làm sentinel.
4. Đếm từng mẫu trong văn bản ababa.
5. Tính suffixCount tại các nút a, ab, ba, aba.

**Bài 2 — Theo dõi lượt thăm.**

Dùng cùng bộ mẫu và văn bản ở Bài 1.

1. Liệt kê trạng thái sau từng ký tự.
2. Ghi visits thô.
3. Cộng visits theo BFS đảo.
4. Giải thích tại sao visits[a] sau cùng lớn hơn visits thô[a].

**Bài 3 — Trùng và rỗng.**

Bộ ID mẫu theo thứ tự là a, a, aa và rỗng. Văn bản là aaaa.

1. Tìm kết quả từng ID và tổng.
2. Có bao nhiêu nút trie?
3. terminalCount tại a là bao nhiêu?
4. Vì sao không nhân visits[a] với terminalCount[a] trước khi trả từng ID?

**Bài 4 — Failure không terminal.**

Bộ mẫu abcd, bce.

1. fail(abc) là nút nào?
2. Nút đó có terminal không?
3. out(abc) là gì?
4. Sau khi đang ở abc và đọc e, state trở thành gì?
5. Những mẫu nào kết thúc trong văn bản abce?

**Bài 5 — Chọn chiều truyền.**

Chọn BFS xuôi, BFS đảo hay quét output cho từng mục tiêu:

1. Tổng trọng số mẫu kết thúc tại mỗi state.
2. Số lần riêng từng mẫu sau khi quét một văn bản.
3. Liệt kê từng ID cùng vị trí bắt đầu.
4. Đánh dấu state có mẫu cấm làm hậu tố.
5. Tổng số ID khớp, không cần biết vị trí.

**Bài 6 — Trạng thái hiện tại và lịch sử.**

Mẫu cấm là a, văn bản ab.

1. Có mẫu cấm xuất hiện trong toàn văn bản không?
2. Sau ký tự cuối, state có thể là gốc không?
3. bad[state] ở cuối có đủ để trả lời câu 1 không?
4. Cần thêm đại lượng nào?

### 22.2. Gợi ý

- Bài 1: aba có hậu tố ba, ba có hậu tố a.
- Bài 2: trạng thái tại a cuối không nhất thiết là nút a.
- Bài 3: ID trùng dùng chung terminal, rỗng được xử lý riêng.
- Bài 4: failure giữ tiền tố có thể tiếp tục, không chỉ giữ mẫu đã kết thúc.
- Bài 5: hỏi “tổ tiên failure của state” khác hỏi “mọi state có u làm tổ tiên”.
- Bài 6: một mẫu đã xuất hiện không bị xóa khỏi lịch sử khi state đổi.

### 22.3. Lời giải đối chiếu

**Bài 1.**

Trie gồm gốc và các nút a, ab, aba, b, ba.

Các failure:

| Nút | fail |
|---|---|
| a | Gốc |
| b | Gốc |
| ab | b |
| ba | a |
| aba | ba |

Terminal là a, ba, aba.

Các output:

| Nút | out |
|---|---|
| a | Gốc |
| b | Gốc |
| ab | Gốc |
| ba | a |
| aba | ba |

ab failure tới b nhưng b không terminal, nên out(ab) là gốc.

Trong ababa:

- a tại 0, 2, 4: 3 lần.
- ba tại 1, 3: 2 lần.
- aba tại 0, 2: 2 lần.

Tổng là 7.

Các suffixCount:

\[
\operatorname{suffixCount}(a)=1,
\]

\[
\operatorname{suffixCount}(ab)=0,
\]

\[
\operatorname{suffixCount}(ba)=2,
\]

\[
\operatorname{suffixCount}(aba)=3.
\]

**Bài 2.**

Trạng thái sau từng ký tự:

~~~text
a, ab, aba, ab, aba
~~~

Visits thô:

~~~text
a: 1
ab: 2
aba: 2
b: 0
ba: 0
~~~

Lan truyền:

- aba truyền 2 tới ba.
- ba truyền 2 tới a.
- ab truyền 2 tới b.
- b và a truyền tiếp tới gốc.

Kết quả terminal:

~~~text
a: 3
ba: 2
aba: 2
~~~

Hai lần ở state aba cũng là hai lần mẫu a kết thúc, nên a nhận thêm đóng góp qua ba → a.

**Bài 3.**

Kết quả từng ID:

\[
4,4,3,5,
\]

tổng là 16.

Trie chỉ có gốc, a, aa: 3 nút. ID rỗng không tạo nút, ID a trùng cũng không tạo đường mới.

terminalCount[a] bằng 2. visits[a] sau lan truyền bằng 4, là số vị trí chuỗi a xuất hiện. Mỗi ID a nhận 4, còn tổng trên hai ID là 8. Nhân trước rồi trả 8 cho mỗi ID sẽ nhân hai lần.

**Bài 4.**

\[
\operatorname{fail}(\text{abc})=\text{bc}.
\]

bc không terminal, vì mẫu là bce. Không có terminal không rỗng trên chuỗi failure của abc nên out(abc) là gốc.

Đọc e từ abc, automaton chuyển tới bce thông qua failure bc. Trong abce, abcd không xuất hiện; bce xuất hiện một lần bắt đầu tại 1.

**Bài 5.**

1. BFS xuôi, tổng hợp ownScore với score của failure.
2. Quét visits rồi BFS đảo cộng về failure.
3. Quét văn bản và duyệt output link, xử lý danh sách ID ở từng terminal.
4. BFS xuôi với phép OR.
5. BFS xuôi tính suffixCount, khi quét cộng suffixCount[state]; xử lý rỗng riêng.

Nếu đã có số lần từng ID từ cách 2, cũng có thể cộng chúng để lấy tổng. Không bắt buộc phải duy trì đồng thời hai cách trong mọi lời giải.

**Bài 6.**

Toàn văn bản có mẫu cấm a ở vị trí 0.

Sau b, nếu trie chỉ chứa a, state trở về gốc. bad[root] bằng false vì mẫu rỗng không bị cấm trong ví dụ.

Do đó bad[state] cuối không đủ. Giữ everBad và OR bad[state] sau mỗi ký tự, hoặc giữ một biến tương đương biểu diễn lịch sử đã có lần khớp.

## 23. Quy trình triển khai

1. Chốt bảng chữ cái, mẫu trùng, mẫu rỗng và loại đầu ra.
2. Chèn toàn bộ mẫu không rỗng vào trie; giữ terminal gốc của mỗi ID.
3. Đặt failure của các con gốc về gốc.
4. Dựng go, fail, out và các trường tổng hợp theo BFS.
5. Quét văn bản với bất biến hậu tố tiền tố dài nhất.
6. Chọn cách xử lý đúng mục tiêu: output để liệt kê, tổng hợp để tính tổng, visits đảo BFS để đếm từng mẫu.
7. Xử lý ranh giới mẫu rỗng riêng.
8. Reset đúng dữ liệu khi chuyển giữa các văn bản độc lập.
9. Tính cả \(\sigma V\), K và Z trong cận thời gian/bộ nhớ.
10. Đối chiếu trên ca nhỏ bằng tìm trực tiếp từng mẫu.

Failure link mô tả cấu trúc hậu tố của các tiền tố trie. Output link chọn ra những điểm kết thúc mẫu trên cấu trúc đó. Lan truyền thông tin dùng cùng các quan hệ nhưng phải giữ đúng ý nghĩa đại lượng và đúng chiều xử lý để mỗi lần xuất hiện được tính đúng một lần.
