# Ứng dụng đếm chuỗi con khác nhau và thông tin xuất hiện

## 1. Một chuỗi có nhiều đoạn nhưng không nhất thiết nhiều nội dung khác nhau

Cho:

~~~text
S = ababa
~~~

Chuỗi dài 5 có:

\[
\frac{5\cdot6}{2}=15
\]

đoạn con không rỗng nếu phân biệt theo vị trí bắt đầu và kết thúc.

Nhưng chỉ có 9 nội dung chuỗi con khác nhau:

~~~text
a
ab
aba
abab
ababa
b
ba
bab
baba
~~~

Ví dụ `aba` xuất hiện ở vị trí 0 và 2, nhưng khi đếm nội dung khác nhau chỉ được tính một lần.

Ngoài số nội dung khác nhau, đề có thể hỏi:

- Mỗi mẫu xuất hiện bao nhiêu lần, kể cả chồng lấn?
- Có bao nhiêu chuỗi con khác nhau xuất hiện ít nhất k lần?
- Chuỗi con dài nhất lặp lại có độ dài bao nhiêu?
- Có thể lấy ra một vị trí xuất hiện của một mẫu không?
- Tổng độ dài của mọi chuỗi con khác nhau là bao nhiêu?
- Có thể liệt kê các vị trí xuất hiện mà không chép danh sách cho mọi chuỗi con không?

Suffix automaton, thường gọi là SAM, gom các chuỗi con theo tập vị trí kết thúc. Mỗi trạng thái đại diện cho một khoảng độ dài có cùng thông tin xuất hiện. Nhờ vậy, nhiều đại lượng vốn cần xét tới \(O(n^2)\) đoạn được tính từ \(O(n)\) trạng thái.

Bài này xây dựng các công thức đếm từ ý nghĩa trạng thái, chỉ rõ cách lan truyền số lần xuất hiện và cung cấp chương trình C++17 tự chứa để áp dụng.

## 2. Hợp đồng và thuật ngữ

Trong bài:

- S là chuỗi cố định dài n.
- Chỉ số bắt đầu từ 0.
- Đoạn nửa mở \([l,r)\) chứa S[l], ..., S[r-1].
- Chuỗi con là một đoạn liên tiếp, khác với dãy con có thể bỏ qua phần tử.
- Đếm chuỗi con khác nhau mặc định **không tính chuỗi rỗng**.
- Số lần xuất hiện tính mọi vị trí, kể cả chồng lấn.
- Mã minh họa dùng chữ thường a đến z.

Ví dụ, `aa` trong `aaaa` xuất hiện tại 0, 1, 2: tổng 3 lần.

### 2.1. Phân biệt bốn đại lượng

| Đại lượng | Đang phân biệt cái gì? |
|---|---|
| Số đoạn con theo vị trí | Mỗi cặp biên hợp lệ là một đoạn |
| Số chuỗi con khác nhau | Chỉ nội dung, không đếm lặp nội dung |
| Số lần một mẫu xuất hiện | Các vị trí khớp của một mẫu cố định |
| Số chuỗi con có tần suất thỏa điều kiện | Mỗi nội dung được tính một lần sau khi xét số vị trí của nó |

Nhầm các đại lượng này dẫn tới công thức đúng nhưng trả lời sai câu hỏi.

### 2.2. Chuỗi rỗng có quy ước riêng

Theo quy ước tìm mẫu trong bài, mẫu rỗng có:

\[
n+1
\]

lần xuất hiện, tại mọi ranh giới 0 đến n.

Tuy nhiên:

- Công thức đếm chuỗi con khác nhau trong bài bỏ qua rỗng.
- Mảng số lần tại gốc sau lan truyền không được dùng thay cho n+1.
- Nếu đề yêu cầu tính rỗng như một nội dung chuỗi con, thêm đúng 1 vào số nội dung sau khi xác định quy ước.

Không để một thao tác truy cập trạng thái gốc ngầm quyết định ý nghĩa của mẫu rỗng.

## 3. Tập vị trí kết thúc endpos

Với một chuỗi con không rỗng x của S, định nghĩa:

\[
\operatorname{endpos}(x)
=
\{i:\text{x xuất hiện và kết thúc tại }i\}.
\]

Ví dụ S = `ababa`:

\[
\operatorname{endpos}(\text{a})=\{0,2,4\},
\]

\[
\operatorname{endpos}(\text{b})=\{1,3\},
\]

\[
\operatorname{endpos}(\text{ab})=\{1,3\},
\]

\[
\operatorname{endpos}(\text{ba})=\{2,4\},
\]

\[
\operatorname{endpos}(\text{aba})=\{2,4\}.
\]

Do đó:

- b và ab có cùng endpos.
- ba và aba có cùng endpos.
- a có endpos khác hai nhóm trên.

SAM dùng cùng một trạng thái cho các chuỗi con có cùng endpos.

### 3.1. Cùng trạng thái có cùng số lần xuất hiện

Nếu x và y có cùng endpos thì:

\[
\operatorname{occ}(x)=|\operatorname{endpos}(x)|
=
|\operatorname{endpos}(y)|
=
\operatorname{occ}(y).
\]

Đó là lý do một số đếm ở mỗi trạng thái có thể phục vụ nhiều nội dung khác nhau.

Thông tin không chỉ là số lượng: các vị trí kết thúc của mọi chuỗi trong trạng thái cũng giống nhau. Vị trí bắt đầu có thể khác vì độ dài của chuỗi khác nhau.

Ví dụ b và ab cùng kết thúc tại 1, 3:

- b bắt đầu tại 1, 3.
- ab bắt đầu tại 0, 2.

Không in cùng vị trí bắt đầu cho mọi độ dài trong một trạng thái.

### 3.2. Các chuỗi trong một trạng thái là những hậu tố theo độ dài

Một trạng thái v có một chuỗi dài nhất. Những chuỗi khác trong cùng trạng thái là các hậu tố của chuỗi dài nhất đó.

Không có hai nội dung khác nhau cùng độ dài trong cùng một trạng thái: hậu tố độ dài k của một chuỗi đã được xác định duy nhất.

Các độ dài được đại diện tạo thành một khoảng liên tiếp. Đây là tính chất cho phép thay việc liệt kê nội dung bằng phép cộng trên khoảng số nguyên.

## 4. len, suffix link và khoảng độ dài

Mỗi trạng thái v lưu:

- \(\operatorname{len}[v]\): độ dài lớn nhất của chuỗi con do v đại diện.
- \(\operatorname{link}[v]\): trạng thái của hậu tố thực sự dài nhất không còn cùng lớp endpos với v.
- Các chuyển theo ký tự.

Gốc có:

\[
\operatorname{len}[0]=0,\qquad
\operatorname{link}[0]=-1.
\]

Với mọi v khác gốc:

\[
\operatorname{len}[\operatorname{link}[v]]
<
\operatorname{len}[v].
\]

Độ dài nhỏ nhất ở trạng thái v là:

\[
\operatorname{minlen}[v]
=
\operatorname{len}[\operatorname{link}[v]]+1.
\]

Vì thế v đại diện đúng một chuỗi con ở mỗi độ dài trong khoảng:

\[
\boxed{
\operatorname{len}[\operatorname{link}[v]]+1
\ \le\ell\le\
\operatorname{len}[v]
}.
\]

Số nội dung khác nhau do v đại diện:

\[
\boxed{
\operatorname{span}[v]
=
\operatorname{len}[v]
-
\operatorname{len}[\operatorname{link}[v]]
}.
\]

### 4.1. Suffix link của SAM khác failure link theo nghĩa xây dựng

Cả hai đều liên quan hậu tố, nhưng không dùng lẫn công thức:

- Failure trong automaton nhiều mẫu tìm một hậu tố tiền tố của trie.
- Suffix link trong SAM nối giữa các lớp endpos và xác định ranh giới khoảng độ dài.

SAM có thể có nhiều chuỗi độ dài khác nhau trong một trạng thái. Vì vậy không xem len[v] là độ dài của mọi mẫu đi tới v.

### 4.2. Bảng trạng thái cho ababa

Có thể đặt tên trạng thái theo một chuỗi dài nhất mà nó đại diện:

| Trạng thái đại diện | len | len của link | Các nội dung trong trạng thái | Số lần mỗi nội dung |
|---|---:|---:|---|---:|
| a | 1 | 0 | a | 3 |
| ab | 2 | 0 | b, ab | 2 |
| aba | 3 | 1 | ba, aba | 2 |
| abab | 4 | 2 | bab, abab | 1 |
| ababa | 5 | 3 | baba, ababa | 1 |

Mỗi dòng là một lớp endpos, không phải một từ đã được gắn riêng trong một từ điển.

Gốc không đóng góp chuỗi con không rỗng nào.

## 5. Đếm chuỗi con khác nhau

Mọi chuỗi con không rỗng thuộc đúng một trạng thái khác gốc. Trong mỗi trạng thái có đúng span[v] nội dung.

Do đó:

\[
\boxed{
D(S)
=
\sum_{v\ne0}
\left(
\operatorname{len}[v]
-
\operatorname{len}[\operatorname{link}[v]]
\right)
}.
\]

Không cần dựng các chuỗi thật để đếm.

Với ababa:

\[
D=1+2+2+2+2=9.
\]

### 5.1. Vì sao không đếm số trạng thái?

Một trạng thái có thể đại diện nhiều độ dài.

Ví dụ trạng thái ab đại diện cả b và ab. Chỉ đếm số trạng thái khác gốc sẽ bỏ một nội dung trong dòng này và tương tự ở các dòng khác.

Số trạng thái tuyến tính không có nghĩa số chuỗi con khác nhau cũng tuyến tính. SAM nén các nội dung vào những khoảng độ dài.

### 5.2. Kiểu số cho đáp án

Luôn có:

\[
D(S)\le\frac{n(n+1)}2.
\]

Với n = 200 000, cận trên đã lớn hơn kiểu int 32 bit.

Dùng long long và nâng kiểu trước phép nhân khi tính cận:

~~~cpp
long long maximumSubstrings = 1LL * n * (n + 1) / 2;
~~~

Các len và chỉ số trạng thái vẫn có thể dùng int nếu ràng buộc cho phép, nhưng tổng phải được tính bằng kiểu đủ lớn.

### 5.3. Đếm theo độ dài hoặc khoảng độ dài

Muốn đếm nội dung có độ dài đúng k, mỗi trạng thái đóng góp 1 nếu k nằm trong khoảng của nó.

Muốn đếm nội dung có độ dài trong \([A,B]\), giao khoảng của trạng thái với \([A,B]\):

\[
\max\left(
0,\
\min(B,\operatorname{len}[v])
-
\max(A,\operatorname{minlen}[v])
+1
\right).
\]

Cộng trên mọi trạng thái.

Nếu cần số nội dung khác nhau cho **mọi** độ dài 1 đến n, có thể cộng 1 trên mỗi khoảng \([\operatorname{minlen}[v],\operatorname{len}[v]]\) bằng mảng hiệu rồi lấy tổng tiền tố.

Như vậy chỉ cần \(O(n+V)\), thay vì chạy một vòng qua mọi độ dài của mọi trạng thái.


## 6. Tính số lần xuất hiện bằng đóng góp của các tiền tố

Khi xây SAM từ trái sang phải, sau khi thêm S[i], trạng thái last biểu diễn toàn bộ tiền tố S[0..i].

Vị trí kết thúc i đóng một đóng góp mới:

\[
\operatorname{occSeed}[\text{trạng thái mới}]=1.
\]

Một trạng thái clone được tạo để tách một lớp endpos, không phải vì đã đọc thêm một vị trí văn bản thứ hai. Vì vậy:

\[
\operatorname{occSeed}[\text{clone}]=0.
\]

Ban đầu gốc có seed bằng 0.

Sau khi dựng xong automaton:

1. Sao chép hoặc dùng các seed làm occ ban đầu.
2. Duyệt trạng thái theo len giảm dần.
3. Với mọi v khác gốc:

\[
\boxed{
\operatorname{occ}[\operatorname{link}[v]]
\mathrel{+}=
\operatorname{occ}[v]
}.
\]

Cuối cùng, occ[v] là số phần tử trong endpos của v.

### 6.1. Vì sao một tiền tố đóng góp cho các suffix link?

Mỗi vị trí i là vị trí kết thúc của:

- Tiền tố S[0..i].
- Mọi hậu tố không rỗng của tiền tố ấy.

Chuỗi suffix link đi qua các lớp của những hậu tố đó. Một đóng góp tại trạng thái của tiền tố phải tới mọi lớp chứa một hậu tố kết thúc tại i.

Cộng từ v về link[v] theo thứ tự len giảm dần thực hiện đúng việc đó mà không duyệt từng vị trí cho từng trạng thái.

### 6.2. Vì sao phải giảm dần theo len?

Một trạng thái có thể nhận thêm đóng góp từ những trạng thái dài hơn liên kết tới nó.

Chỉ khi các hậu duệ đã xử lý xong, tổng của trạng thái mới đầy đủ để gửi tiếp về link.

len[link[v]] luôn nhỏ hơn len[v], nên len là một thứ tự tôpô phù hợp cho cây suffix link. Có thể sắp xếp bằng:

- Sort theo len: \(O(V\log V)\).
- Counting sort vì \(0\le\operatorname{len}[v]\le n\): \(O(n+V)\).

Chương trình chính dùng counting sort.

### 6.3. Không chỉ đếm số lần đi qua trạng thái khi quét lại S

Nếu đi từ gốc theo toàn bộ S rồi tăng đếm tại trạng thái hiện tại, mới chỉ đánh dấu các tiền tố.

Các mẫu là hậu tố của những tiền tố đó cần được nhận đóng góp qua suffix link. Không bỏ bước lan truyền rồi coi số đếm thô là số lần xuất hiện của mọi chuỗi con.

### 6.4. Không lan truyền hai lần trên cùng mảng đã cộng

Sau một lần cộng từ dài về ngắn, occ chứa tổng endpos, không còn là seed ban đầu.

Nếu chạy lại phép cộng trên chính mảng đó, những đóng góp đã truyền sẽ bị truyền lặp.

Thiết kế rõ vòng đời:

- Xây xong rồi finalize số lần đúng một lần.
- Hoặc giữ seed riêng và tạo mảng tổng mới mỗi lần cần.
- Không nối thêm ký tự vào một cách cài đã finalize mà chưa có cơ chế quản lý seed và clone phù hợp.

Chương trình minh họa xây chuỗi một lần, sau đó chỉ truy vấn.

## 7. Clone: sao chép chuyển nhưng không sao chép đóng góp mới

Khi thêm ký tự c, có lúc cần tách một trạng thái q thành hai lớp để giữ đúng khoảng độ dài và các tập endpos.

Clone thường sao chép:

- Các chuyển của q.
- Suffix link hiện tại của q.
- Một vị trí xuất hiện đại diện của q.

Sau đó:

- Đặt len[clone] về độ dài ngắn hơn cần có.
- Chuyển hướng một số cạnh c từ q sang clone.
- Đặt link của q và trạng thái mới về clone.
- Đặt seed của clone bằng 0.

### 7.1. Ví dụ abb có clone

Đọc a rồi b tạo các trạng thái cho tiền tố a và ab.

Khi đọc b tiếp theo:

- Có trạng thái mới cho tiền tố abb.
- Từ gốc đã có cạnh b tới trạng thái có len bằng 2, vốn còn gộp b và ab.
- Nhưng b và ab nay có tập kết thúc khác nhau:

\[
\operatorname{endpos}(\text{b})=\{1,2\},
\]

\[
\operatorname{endpos}(\text{ab})=\{1\}.
\]

Cần tách một clone có len = 1 để biểu diễn b.

Sau hoàn tất, các lớp không rỗng là:

| Lớp | Nội dung | Số lần mỗi nội dung |
|---|---|---:|
| a | a | 1 |
| ab | ab | 1 |
| b, clone | b | 2 |
| abb | bb, abb | 1 |

Số nội dung khác nhau:

\[
1+1+1+2=5.
\]

Đó là a, b, ab, bb, abb.

### 7.2. Vì sao clone không nhận seed bằng 1?

Clone không ứng với một vị trí kết thúc mới được đọc. Vị trí mới đã được ghi ở trạng thái mới của tiền tố abb.

Sau lan truyền, clone b nhận đóng góp từ:

- Trạng thái ab, kết thúc tại 1.
- Trạng thái abb, kết thúc tại 2.

Tổng đúng là 2. Nếu khởi tạo clone thêm 1, số lần b thành 3, vượt số vị trí thật.

Copy toàn bộ struct q rồi quên đặt occ của clone về 0 là lỗi phổ biến.

## 8. Truy vấn một mẫu

Với mẫu không rỗng P:

1. Bắt đầu từ gốc.
2. Đi theo từng ký tự của P.
3. Nếu thiếu chuyển, P không là chuỗi con của S, số lần bằng 0.
4. Nếu đi hết và tới v, số lần là occ[v].

Thời gian:

\[
O(|P|).
\]

### 8.1. Đi tới v không có nghĩa độ dài mẫu bằng len[v]

P có thể là một chuỗi ngắn hơn trong cùng lớp endpos.

Ví dụ trong ababa, mẫu b đi tới trạng thái đại diện bởi ab:

\[
|P|=1,\qquad \operatorname{len}[v]=2.
\]

Điều này đúng: b và ab cùng xuất hiện kết thúc tại 1 và 3.

Trả occ[v] vẫn đúng vì các nội dung trong trạng thái có cùng endpos.

### 8.2. Tìm một vị trí xuất hiện

Lưu firstPos[v], một vị trí kết thúc đại diện.

Khi tạo trạng thái mới cho tiền tố kết thúc tại i:

\[
\operatorname{firstPos}[\text{new}]=i.
\]

Khi clone q:

\[
\operatorname{firstPos}[\text{clone}]
=
\operatorname{firstPos}[q].
\]

Nếu mẫu P dài m đi tới v, một vị trí bắt đầu là:

\[
\boxed{
\operatorname{firstPos}[v]-m+1
}.
\]

Phải dùng m, không dùng len[v]. Trong ví dụ b đi tới trạng thái ab, lấy len[v] sẽ trả vị trí của ab thay vì b.

Quy tắc khởi tạo này còn giữ một lần xuất hiện sớm của lớp; các ứng dụng trong bài chỉ cần bảo đảm một lần hợp lệ, không dựa vào một yêu cầu đầu ra “nhỏ nhất” riêng.

### 8.3. Mẫu rỗng

Không duyệt ký tự nào, nhưng trả số lần theo hợp đồng:

\[
n+1.
\]

Một vị trí hợp lệ là 0.

Sau lan truyền, occ[root] bằng n trong cách tạo seed này, vì có n vị trí kết thúc ký tự. Nó không tính ranh giới trước ký tự đầu. Không dùng trực tiếp occ[root] cho truy vấn rỗng.

## 9. Chuỗi con lặp lại và phân bố tần suất

### 9.1. Chuỗi con dài nhất xuất hiện ít nhất k lần

Mọi nội dung trong v có cùng occ[v]. Vì vậy, với k dương:

\[
\boxed{
\operatorname{longest}(k)
=
\max_{\substack{v\ne0\\\operatorname{occ}[v]\ge k}}
\operatorname{len}[v]
}.
\]

Nếu không có trạng thái thỏa, trả 0 khi quy ước đầu ra dùng 0 cho “không có chuỗi con không rỗng”.

- k = 1: đáp án n khi S không rỗng.
- k > n: không có chuỗi con không rỗng thỏa.
- k = 2: chuỗi con lặp lại dài nhất, cho phép chồng lấn.

Với ababa, aba xuất hiện hai lần nên longest(2) = 3.

### 9.2. Điều kiện không chồng lấn là một bài khác

aba ở vị trí 0 và 2 của ababa có các đoạn [0,3), [2,5), chồng nhau.

Nếu đề yêu cầu hai lần không chồng lấn, chỉ biết occ ≥ 2 chưa đủ. Cần thông tin vị trí và điều kiện khoảng cách.

Với hai lần xuất hiện của chuỗi dài \(\ell\), hai đoạn không chồng lấn khi khoảng cách giữa các vị trí kết thúc ít nhất \(\ell\). Có thể xem xét endpos nhỏ nhất/lớn nhất nếu mục tiêu là có **hai** lần không chồng lấn, nhưng vẫn phải kết hợp với khoảng độ dài của lớp.

Không tự đổi công thức max len theo occ thành lời giải cho yêu cầu không chồng lấn.

### 9.3. Số nội dung xuất hiện đúng k lần

Đặt histogram:

\[
F[k]
=
\sum_{\substack{v\ne0\\\operatorname{occ}[v]=k}}
\operatorname{span}[v].
\]

Mỗi trạng thái đóng góp toàn bộ khoảng độ dài vì mọi nội dung của nó có cùng số lần.

Với ababa:

\[
F[1]=4,\quad F[2]=4,\quad F[3]=1.
\]

Cụ thể:

- Xuất hiện 1 lần: abab, ababa, bab, baba.
- Xuất hiện 2 lần: ab, aba, b, ba.
- Xuất hiện 3 lần: a.

Tổng các F[k] bằng D(S).

### 9.4. Số nội dung xuất hiện ít nhất k lần

Từ F, lấy tổng hậu tố:

\[
G[k]=F[k]+G[k+1].
\]

Khi đó G[k] là số nội dung có số lần ít nhất k.

Nếu có nhiều truy vấn k, tiền xử lý \(O(n+V)\) cho phép trả mỗi truy vấn trong \(O(1)\).

Có thể kết hợp điều kiện tần suất với điều kiện độ dài bằng cách chỉ cộng phần giao khoảng độ dài ở mỗi trạng thái, nhưng chi phí cho nhiều truy vấn hai chiều cần được phân tích riêng.


## 10. Tổng độ dài của mọi chuỗi con khác nhau

Trong trạng thái v, các độ dài là mọi số nguyên từ:

\[
a=\operatorname{len}[\operatorname{link}[v]]+1
\]

đến:

\[
b=\operatorname{len}[v].
\]

Mỗi độ dài ứng với đúng một nội dung, nên tổng độ dài đóng góp là:

\[
a+(a+1)+\cdots+b
=
\frac{(a+b)(b-a+1)}2.
\]

Do đó:

\[
\boxed{
W(S)
=
\sum_{v\ne0}
\frac{
(\operatorname{len}[\operatorname{link}[v]]+1+\operatorname{len}[v])
(\operatorname{len}[v]-\operatorname{len}[\operatorname{link}[v]])
}{2}
}.
\]

Với ababa, số nội dung theo từng độ dài là:

| Độ dài | Số nội dung khác nhau | Đóng góp tổng độ dài |
|---|---:|---:|
| 1 | 2 | 2 |
| 2 | 2 | 4 |
| 3 | 2 | 6 |
| 4 | 2 | 8 |
| 5 | 1 | 5 |

Tổng:

\[
W=2+4+6+8+5=25.
\]

### 10.1. Cận tổng độ dài

Tổng độ dài mọi đoạn theo vị trí là:

\[
\sum_{\ell=1}^{n}\ell(n-\ell+1)
=
\frac{n(n+1)(n+2)}6.
\]

Tổng của các nội dung khác nhau không vượt cận này, vì mỗi nội dung có thể chọn một đoạn đại diện riêng của nó.

Với n = 200 000, cận còn vừa long long. Nếu n lớn hơn nhiều, cần kiểm tra lại miền số.

Các phép nhân phải được thực hiện bằng kiểu rộng trước khi chia. Tính đúng về mặt công thức nhưng tràn số ở bước trung gian vẫn cho kết quả sai.

## 11. Chương trình C++17 hoàn chỉnh

### 11.1. Đề bài minh họa

Đọc:

1. Dòng đầu là S, có thể rỗng.
2. Dòng tiếp theo chứa Q.
3. Q dòng tiếp theo, mỗi dòng là một mẫu P, có thể rỗng.

Các chuỗi chỉ gồm chữ thường a đến z. Dấu kết thúc bản ghi có thể là LF hoặc CRLF; CR không thuộc chuỗi.

Giới hạn:

\[
0\le |S|\le200\,000,
\]

\[
0\le Q\le200\,000,
\]

\[
\sum_{i=1}^{Q}|P_i|\le1\,000\,000.
\]

In dòng đầu gồm ba số:

1. Số chuỗi con không rỗng khác nhau.
2. Tổng độ dài của chúng.
3. Độ dài lớn nhất của chuỗi con không rỗng xuất hiện ít nhất hai lần, cho phép chồng lấn; in 0 nếu không có.

Với mỗi mẫu, in:

~~~text
count position
~~~

Trong đó:

- count là số lần xuất hiện, có chồng lấn.
- position là một vị trí bắt đầu 0-based hợp lệ, hoặc -1 nếu không có.
- Với mẫu rỗng, in count = n+1 và position = 0.

Vị trí không bắt buộc nhỏ nhất trong hợp đồng đầu ra; bất kỳ vị trí hợp lệ nào cũng được.

### 11.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <array>
#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using namespace std;

struct State {
    array<int, 26> next;
    int link;
    int length;
    long long occurrences;
    int firstPosition;

    State()
        : link(-1),
          length(0),
          occurrences(0),
          firstPosition(-1) {
        next.fill(-1);
    }
};

class SuffixAutomaton {
public:
    explicit SuffixAutomaton(const string& text)
        : last_(0),
          textLength_(static_cast<int>(text.size())) {
        states_.reserve(2 * text.size() + 1);
        states_.emplace_back();

        for (int i = 0; i < textLength_; ++i) {
            extend(text[i] - 'a', i);
        }

        finalizeOccurrences();
    }

    long long distinctCount() const {
        long long answer = 0;

        for (size_t v = 1; v < states_.size(); ++v) {
            int parent = states_[v].link;
            answer += states_[v].length
                - states_[parent].length;
        }

        return answer;
    }

    long long totalDistinctLength() const {
        long long answer = 0;

        for (size_t v = 1; v < states_.size(); ++v) {
            int parent = states_[v].link;
            long long low = states_[parent].length + 1LL;
            long long high = states_[v].length;

            answer += (low + high) * (high - low + 1) / 2;
        }

        return answer;
    }

    int longestRepeatedLength() const {
        int answer = 0;

        for (size_t v = 1; v < states_.size(); ++v) {
            if (states_[v].occurrences >= 2) {
                answer = max(answer, states_[v].length);
            }
        }

        return answer;
    }

    pair<long long, int> query(const string& pattern) const {
        if (pattern.empty()) {
            return {static_cast<long long>(textLength_) + 1, 0};
        }

        int v = 0;

        for (char ch : pattern) {
            int c = ch - 'a';
            int nextState = states_[v].next[c];

            if (nextState == -1) {
                return {0, -1};
            }

            v = nextState;
        }

        int patternLength = static_cast<int>(pattern.size());
        int start = states_[v].firstPosition
            - patternLength + 1;

        return {states_[v].occurrences, start};
    }

private:
    vector<State> states_;
    int last_;
    int textLength_;

    void extend(int c, int position) {
        int current = static_cast<int>(states_.size());
        states_.emplace_back();

        states_[current].length = states_[last_].length + 1;
        states_[current].occurrences = 1;
        states_[current].firstPosition = position;

        int p = last_;

        while (p != -1 && states_[p].next[c] == -1) {
            states_[p].next[c] = current;
            p = states_[p].link;
        }

        if (p == -1) {
            states_[current].link = 0;
        } else {
            int q = states_[p].next[c];

            if (states_[p].length + 1 == states_[q].length) {
                states_[current].link = q;
            } else {
                State cloneData = states_[q];
                cloneData.length = states_[p].length + 1;
                cloneData.occurrences = 0;

                int clone = static_cast<int>(states_.size());
                states_.push_back(cloneData);

                while (p != -1 && states_[p].next[c] == q) {
                    states_[p].next[c] = clone;
                    p = states_[p].link;
                }

                states_[q].link = clone;
                states_[current].link = clone;
            }
        }

        last_ = current;
    }

    void finalizeOccurrences() {
        vector<int> countByLength(textLength_ + 1, 0);

        for (const State& state : states_) {
            ++countByLength[state.length];
        }

        for (int length = 1; length <= textLength_; ++length) {
            countByLength[length] += countByLength[length - 1];
        }

        vector<int> order(states_.size());

        for (
            int v = static_cast<int>(states_.size()) - 1;
            v >= 0;
            --v
        ) {
            int length = states_[v].length;
            order[--countByLength[length]] = v;
        }

        for (
            int index = static_cast<int>(order.size()) - 1;
            index >= 1;
            --index
        ) {
            int v = order[index];
            int parent = states_[v].link;
            states_[parent].occurrences +=
                states_[v].occurrences;
        }
    }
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

    string text;
    if (!readLineRecord(cin, text)) {
        return 0;
    }

    string header;
    if (!readLineRecord(cin, header)) {
        return 0;
    }

    istringstream parser(header);
    int queryCount;

    if (!(parser >> queryCount)) {
        return 0;
    }

    SuffixAutomaton automaton(text);

    cout << automaton.distinctCount() << ' '
         << automaton.totalDistinctLength() << ' '
         << automaton.longestRepeatedLength() << '\n';

    for (int query = 0; query < queryCount; ++query) {
        string pattern;

        if (!readLineRecord(cin, pattern)) {
            return 0;
        }

        auto result = automaton.query(pattern);
        cout << result.first << ' ' << result.second << '\n';
    }

    return 0;
}
~~~

### 11.3. Ví dụ đầu vào

~~~text
ababa
6
a
aba
b
bab
c

~~~

Dòng cuối rỗng là mẫu thứ sáu. Đầu ra phù hợp:

~~~text
9 25 3
3 0
2 0
2 1
1 1
0 -1
6 0
~~~

Ba số đầu là 9 nội dung, tổng độ dài 25 và độ dài lặp lớn nhất 3.

Mẫu b tới một trạng thái có len bằng 2, nhưng chương trình dùng độ dài mẫu 1 để tính vị trí, nên trả 1 là một vị trí đúng của b.

### 11.4. Ví dụ có clone

Đầu vào:

~~~text
abb
3
b
ab
bb
~~~

Đầu ra phù hợp:

~~~text
5 9 1
2 1
1 0
1 1
~~~

Năm nội dung khác nhau a, b, ab, bb, abb có tổng độ dài:

\[
1+1+2+2+3=9.
\]

b xuất hiện hai lần; không có chuỗi dài 2 xuất hiện hai lần, nên độ dài lặp lớn nhất là 1.

### 11.5. Chuỗi S rỗng

Nếu dòng đầu rỗng:

- Chỉ có trạng thái gốc.
- Số nội dung không rỗng là 0.
- Tổng độ dài là 0.
- Độ dài lặp không rỗng lớn nhất là 0.
- Mẫu không rỗng có count = 0, position = -1.
- Mẫu rỗng có count = 1, position = 0.

Counting sort vẫn có một phần tử độ dài 0. Vòng lan truyền từ trạng thái khác gốc không chạy, nên không truy cập link[root] = -1 như một chỉ số.

## 12. Những quyết định cần giữ khi sửa mã

### 12.1. Chỉ số trạng thái không phải thứ tự độ dài

Clone được tạo muộn nhưng có thể có len nhỏ hơn một trạng thái đã tạo trước đó.

Do vậy, không lan truyền bằng cách duyệt chỉ số trạng thái giảm dần rồi mặc định đó là len giảm dần.

Ví dụ abb tạo clone b sau trạng thái mới abb, trong khi:

\[
\operatorname{len}(\text{clone b})=1
<
\operatorname{len}(\text{abb})=3.
\]

Sắp xếp theo len trước khi cộng là yêu cầu của thuật toán.

### 12.2. Không giữ tham chiếu vector khi tạo clone

Chương trình lấy một bản sao State độc lập vào cloneData trước khi push_back.

Nó chỉ dùng chỉ số để truy cập lại states_ sau khi vector có thể cấp phát lại. Không giữ State& hoặc int& tới phần tử vector rồi dùng tiếp sau emplace_back/push_back.

reserve giảm số lần cấp phát, nhưng không nên là điều kiện duy nhất giúp một cách viết tránh tham chiếu mất hiệu lực.

### 12.3. Chuyển của SAM là cạnh thật, không điền về gốc khi thiếu

Trong chương trình, -1 có nghĩa là không có chuỗi con tiếp tục theo ký tự đó từ trạng thái hiện tại.

Không điền mọi chuyển thiếu về gốc như bảng go của automaton nhiều mẫu. Làm vậy sẽ thay ý nghĩa đường đi và có thể báo một mẫu không tồn tại là có.

Các thuật toán khác trên SAM có thể kết hợp suffix link khi quét một chuỗi khác, nhưng truy vấn “P có phải chuỗi con của S không” bắt đầu ở gốc và thất bại ngay khi thiếu chuyển.

### 12.4. Cấu trúc chỉ truy vấn sau khi hoàn tất

extend và finalizeOccurrences là private. Constructor:

1. Xây mọi ký tự.
2. Lan truyền đúng một lần.
3. Công bố cấu trúc chỉ đọc cho truy vấn.

Nếu cần nối thêm ký tự động, phần chuyển SAM có thể được xây online, nhưng các occ đã tổng hợp, histogram tần suất và thống kê xuất hiện không tự cập nhật đúng bằng một lần extend thông thường. Cần giữ seed hoặc một phương pháp động được thiết kế riêng.

Không nhầm tính online của cấu trúc chuyển với việc mọi thống kê sau lan truyền đều online.

## 13. Phân tích chi phí

Với bảng chữ cái cố định 26:

- Xây SAM theo cách mở rộng chuẩn: \(O(n)\).
- Số trạng thái và số chuyển khác -1 là \(O(n)\).
- Khởi tạo/copy mảng cạnh có hệ số 26.
- Counting sort theo len: \(O(n+V)\).
- Lan truyền: \(O(V)\).
- Các thống kê mỗi lần duyệt trạng thái: \(O(V)\).
- Truy vấn mẫu: \(O(|P|+1)\).

Với tổng độ dài mẫu A và Q truy vấn:

\[
\boxed{\text{thời gian}=O(n+A+Q)}
\]

khi coi bảng chữ cái cố định.

Đối với chuỗi không rỗng, số trạng thái không quá \(2n\), gồm cả gốc; với n = 0 chỉ có một trạng thái. Dành \(2n+1\) ô là một cận cấp phát đơn giản.

Bộ nhớ của bảng chuyển dày là:

\[
O(26V),
\]

cùng các mảng phụ \(O(n+V)\) trong counting sort.

Một State gồm 26 int cho cạnh, ba int cho link, length, firstPosition và một long long cho số lần. Kích thước thật có thể gồm padding. Với cỡ 128 byte/trạng thái trên một cách sắp xếp bộ nhớ thông thường và khoảng 400 000 trạng thái, riêng vector trạng thái có thể cần khoảng 51,2 triệu byte.

Cần đối chiếu giới hạn bộ nhớ thật. Mảng cạnh thưa có thể tiết kiệm một số dữ liệu nhưng đổi chi phí tra cứu/cấp phát; không áp nguyên cận hệ số của mảng 26 sang mọi cách lưu.


## 14. Lấy toàn bộ vị trí xuất hiện bằng cây suffix link

Các suffix link tạo một cây:

- Gốc là trạng thái 0.
- Với mỗi v khác gốc, nối link[v] → v.

Đặt một dấu vị trí i tại trạng thái mới được tạo khi đọc S[i], tức trạng thái của tiền tố S[0..i]. Clone không nhận dấu vị trí mới.

Có thể giữ:

~~~text
prefixState[i] = trạng thái current khi thêm S[i].
~~~

Sau khi xây xong, gắn i vào nút prefixState[i].

### 14.1. Endpos của v là các dấu trong cây con của v

Một vị trí i thuộc endpos(v) khi và chỉ khi v nằm trên chuỗi suffix link của trạng thái tiền tố kết thúc tại i.

Tương đương:

> Dấu vị trí i nằm trong cây con suffix link của v.

Đây chính là diễn giải tập hợp của phép cộng occ từ con lên cha.

Với mẫu P dài m tới v:

1. Lấy các dấu kết thúc i trong cây con của v.
2. Đổi mỗi dấu thành vị trí bắt đầu:

\[
i-m+1.
\]

Mỗi vị trí thật chỉ có một dấu, nên không bị báo lặp do clone.

### 14.2. Không sao chép danh sách endpos ở mọi trạng thái

Nếu lưu trực tiếp toàn bộ danh sách endpos của mỗi trạng thái, tổng kích thước có thể bậc hai.

Với S = a^n, trạng thái của a có n vị trí, aa có n-1 vị trí, ..., a^n có một vị trí:

\[
n+(n-1)+\cdots+1=\Theta(n^2).
\]

SAM chỉ nén số trạng thái; nó không làm tổng kích thước mọi danh sách xuất hiện trở thành tuyến tính nếu ta cố chép chúng ra.

Chỉ lưu:

- Cây suffix link.
- Một dấu cho mỗi vị trí văn bản.
- Một cấu trúc duyệt dùng chung.

Nhờ đó phần dữ liệu cơ sở vẫn tuyến tính.

### 14.3. Gom các dấu theo DFS để truy vấn bằng một đoạn

Có thể duyệt cây suffix link một lần:

1. Khi vào nút v, ghi start[v] là số dấu đã đưa vào mảng E.
2. Thêm các dấu gắn tại v vào E.
3. Duyệt mọi con.
4. Khi rời v, ghi finish[v] là số dấu hiện có.

Vì DFS xử lý trọn một cây con trước khi rời nó, mọi dấu trong cây con v nằm liên tiếp tại:

\[
E[\operatorname{start}[v]..\operatorname{finish}[v]).
\]

Độ dài đoạn bằng occ[v].

Sau khi đi theo mẫu tới v, có thể duyệt đúng đoạn dấu này và trả các vị trí, với chi phí:

\[
O(|P|+\operatorname{occ}(P)).
\]

Dấu trong E theo thứ tự DFS của cây trạng thái, không bảo đảm tăng theo vị trí văn bản. Nếu đề cần vị trí tăng dần, có thể sắp xếp danh sách được lấy, thêm:

\[
O(\operatorname{occ}(P)\log(\operatorname{occ}(P)+1)).
\]

Không gọi đầu ra “đã sắp xếp” chỉ vì các dấu tạo ra ban đầu theo thời gian; thứ tự DFS đã tổ chức chúng theo cây khác.

### 14.4. Tránh DFS đệ quy sâu

Cây suffix link có thể có độ sâu tuyến tính, như trường hợp chuỗi toàn một ký tự.

Muốn tính start/finish và E trên giới hạn lớn, có thể dùng stack tường minh chứa trạng thái và chỉ số con đang duyệt, hoặc các sự kiện vào/ra nút.

Đếm occ trong chương trình chính không cần DFS cây: len giảm dần đã đủ để cộng. Chỉ thêm cấu trúc cây khi mục tiêu truy vấn vị trí hoặc một bài cây thật sự cần nó.

### 14.5. Trường hợp mẫu rỗng

Dấu ký tự chỉ biểu diễn n vị trí kết thúc 0 đến n-1, trong khi rỗng có n+1 ranh giới.

Với truy vấn rỗng, trả trực tiếp:

\[
0,1,\ldots,n.
\]

Không lấy đoạn dấu của gốc rồi coi nó tự có đủ ranh giới rỗng.

## 15. Vị trí sớm nhất, muộn nhất và hai lần không chồng lấn

Có thể lan truyền cực trị của endpos mà không lưu toàn bộ tập.

Khởi tạo:

- Trạng thái mới ứng với vị trí i: minEnd = maxEnd = i.
- Clone và gốc: chưa có dấu, dùng giá trị trung hòa thích hợp.

Theo len giảm dần, gộp về suffix link:

\[
\operatorname{minEnd}[\operatorname{link}[v]]
=
\min(
\operatorname{minEnd}[\operatorname{link}[v]],
\operatorname{minEnd}[v]
),
\]

\[
\operatorname{maxEnd}[\operatorname{link}[v]]
=
\max(
\operatorname{maxEnd}[\operatorname{link}[v]],
\operatorname{maxEnd}[v]
).
\]

Như occ, các cực trị chỉ được truyền sau khi nút nhận đủ thông tin từ các hậu duệ.

### 15.1. Lấy vị trí đầu/cuối của mẫu

Với mẫu P dài m tới v:

\[
\operatorname{earliestStart}
=
\operatorname{minEnd}[v]-m+1,
\]

\[
\operatorname{latestStart}
=
\operatorname{maxEnd}[v]-m+1.
\]

Mọi nội dung trong một trạng thái có cùng các vị trí kết thúc, nhưng cần dùng đúng độ dài m khi đổi sang vị trí bắt đầu.

Nếu không tìm được đường mẫu, không được đọc các cực trị của một nút chưa hợp lệ rồi tính vị trí.

### 15.2. Dài nhất có hai lần không chồng lấn

Với một trạng thái v, đặt:

\[
a=\operatorname{minlen}[v],\qquad
b=\operatorname{len}[v],
\]

\[
d=\operatorname{maxEnd}[v]-\operatorname{minEnd}[v].
\]

Một nội dung độ dài \(\ell\) trong lớp có hai lần không chồng lấn khi và chỉ khi:

\[
d\ge\ell.
\]

Lý do:

- Hai vị trí kết thúc xa nhau nhất là minEnd và maxEnd.
- Nếu ngay cả chúng cũng cách nhau dưới \(\ell\), không cặp nào đủ xa.
- Nếu chúng cách nhau ít nhất \(\ell\), hai đoạn tương ứng rời nhau, có thể kề sát.

Độ dài tốt nhất ở v là:

\[
c=\min(b,d),
\]

nhưng chỉ hợp lệ nếu:

\[
c\ge a.
\]

Lấy c lớn nhất trên các trạng thái thỏa điều kiện.

Không chỉ lấy min(len[v],d) rồi bỏ qua minlen[v]. Độ dài nằm dưới khoảng của v phải thuộc một trạng thái khác có endpos riêng.

### 15.3. Ví dụ ababa

Chuỗi aba có hai lần nhưng chồng lấn, nên độ dài 3 không hợp lệ cho yêu cầu này.

Các chuỗi ab và ba có hai lần cách nhau 2, nên có hai đoạn không chồng lấn độ dài 2.

Kết quả:

- Lặp cho phép chồng lấn: 3.
- Hai lần không chồng lấn: 2.

Bài yêu cầu ít nhất ba lần không chồng lấn không được giải chỉ bằng minEnd và maxEnd. Hai cực trị không mô tả được phân bố các vị trí trung gian; cần thông tin và cách chọn vị trí phù hợp hơn.

## 16. Đếm đường đi như một cách nhìn khác về nội dung

Các chuyển của SAM có độ dài trạng thái tăng:

\[
\operatorname{len}[w]>\operatorname{len}[v]
\]

với cạnh v → w.

Vì thế đồ thị chuyển không có chu trình.

Mỗi đường đi từ gốc với nhãn ký tự tạo một chuỗi con của S. Ngược lại, mỗi chuỗi con có đúng một đường đi nhãn của nó từ gốc vì automaton xác định theo ký tự.

Có thể đặt:

\[
\operatorname{ways}[v]
=
\sum_{v\xrightarrow{c}w}
(1+\operatorname{ways}[w]).
\]

Mỗi cạnh đóng góp:

- 1 cho chuỗi chỉ lấy thêm ký tự c rồi dừng.
- ways[w] cho những phần nối dài tiếp theo.

Tính theo len giảm dần. Khi đó:

\[
\operatorname{ways}[\text{root}]=D(S).
\]

### 16.1. Hai công thức đếm trả cùng một đại lượng

Có hai cách:

\[
D(S)=\sum_{v\ne0}\operatorname{span}[v]
\]

và:

\[
D(S)=\operatorname{ways}[\text{root}].
\]

Cách span dùng phân hoạch theo endpos. Cách ways đếm đường có nhãn từ gốc.

Chúng cung cấp một quan hệ đối chiếu hữu ích. Tuy nhiên, nếu cấu trúc chuyển và link cùng bị xây sai, việc hai số bằng nhau chưa thay thế được đối chứng bằng liệt kê nội dung trên chuỗi nhỏ.

### 16.2. Chọn chuỗi con khác nhau thứ k

Nếu cần nội dung thứ k theo thứ tự từ điển:

1. Duyệt cạnh theo thứ tự ký tự.
2. Nhánh qua c tới w chứa \(1+\operatorname{ways}[w]\) nội dung.
3. Nếu k lớn hơn số đó, trừ và bỏ qua nhánh.
4. Nếu k nằm trong nhánh, thêm c vào đáp án.
5. Chuỗi hiện tại đứng trước mọi mở rộng của nó, nên nếu k = 1 thì trả.
6. Nếu chưa trả, giảm k một và tiếp tục ở w.

Kiểm tra:

\[
1\le k\le D(S).
\]

Đây là chọn nội dung **khác nhau**, không phải chọn từng lần xuất hiện. Muốn thứ tự có lặp theo số vị trí phải thay trọng số nhánh và định nghĩa mục tiêu.

Nếu chỉ cần biết số đường có vượt một ngưỡng k rất lớn hay không, có thể chặn các tổng ở một ngưỡng đủ để quyết định, tránh tràn. Việc chặn phải không làm mất thông tin cần cho phép so và phép trừ k.

## 17. Những điều một trường occ không trả lời được

occ[v] cho kích thước endpos, không cho mọi cấu trúc của tập đó.

Chỉ occ là chưa đủ cho:

- Liệt kê vị trí theo thứ tự.
- Đếm lần xuất hiện trong một đoạn con giới hạn của văn bản.
- Tìm k lần không chồng lấn với k lớn.
- Đếm số văn bản khác nhau chứa mẫu trong một bộ văn bản.
- Trả vị trí theo một đơn vị mã hóa khác dữ liệu đã xây.

### 17.1. Số văn bản chứa mẫu khác tổng số lần

Nếu mẫu a xuất hiện bốn lần trong một văn bản và không có trong văn bản thứ hai:

- Tổng số lần là 4.
- Số văn bản chứa mẫu là 1.

Không cộng occ rồi xem đó là số tài liệu.

Khi xây một cấu trúc cho nhiều văn bản, cần cả cách ngăn chuỗi con đi xuyên ranh giới lẫn cách gộp thông tin ID văn bản. Không nối các văn bản trần với nhau rồi áp nguyên công thức cho một chuỗi nếu các đoạn cắt ngang ranh giới bị cấm.

### 17.2. Thêm sentinel chưa tự hoàn thành bài nhiều văn bản

Dấu phân cách phải nằm ngoài bảng dữ liệu và cần quy tắc riêng nếu có nhiều văn bản.

Ngay cả khi dấu phân cách ngăn mẫu dữ liệu đi xuyên qua ranh giới, các công thức đếm **mọi** nội dung của chuỗi ghép còn có thể tính các chuỗi chứa dấu phân cách. Muốn đếm nội dung thuộc các văn bản gốc, phải loại hoặc giới hạn chúng theo một mô hình được chứng minh.

Không cho rằng “thêm dấu #” là đủ cho mọi ứng dụng tổng quát hóa SAM.

### 17.3. Truy vấn trong một khoảng cần cấu trúc vị trí

Nếu cần đếm số lần P nằm trọn trong T[L,R), với m = |P|, vị trí kết thúc phải thỏa:

\[
L+m-1\le i<R.
\]

occ[v] không cho số điểm endpos trong khoảng đó. Cần một cấu trúc hỗ trợ truy vấn trên các vị trí kết thúc của cây con suffix link hoặc một phương án khác.

Các biến đổi về cây và đoạn DFS ở mục 14 là nền để xây thêm truy vấn, nhưng mảng E chưa tự có phép đếm theo **giá trị vị trí** trong một khoảng với thời gian hằng số.

Phải tách thứ tự DFS khỏi thứ tự vị trí văn bản.


## 18. Các đẳng thức giúp tự kiểm chứng

### 18.1. Tổng tần suất có trọng số bằng số đoạn theo vị trí

Mỗi nội dung x có occ(x) lần xuất hiện. Nếu cộng trên mọi nội dung không rỗng, ta đếm đúng mọi đoạn theo vị trí:

\[
\sum_{x\text{ khác nhau}}\operatorname{occ}(x)
=
\frac{n(n+1)}2.
\]

Trong SAM:

\[
\boxed{
\sum_{v\ne0}
\operatorname{span}[v]\cdot\operatorname{occ}[v]
=
\frac{n(n+1)}2
}.
\]

Với ababa:

\[
1\cdot3+2\cdot2+2\cdot2+2\cdot1+2\cdot1=15.
\]

Đẳng thức này kiểm tra đồng thời khoảng độ dài và số lần.

Nó không chứng minh mọi trường riêng lẻ đều đúng: hai lỗi có thể bù trừ trong tổng. Vẫn cần đối chiếu mẫu cụ thể và cấu trúc trên dữ liệu nhỏ.

### 18.2. Tổng độ dài có trọng số bằng tổng độ dài mọi đoạn

Với a, b là hai đầu khoảng độ dài của trạng thái:

\[
\sum_{v\ne0}
\operatorname{occ}[v]\cdot
\frac{(a+b)(b-a+1)}2
=
\frac{n(n+1)(n+2)}6.
\]

Mỗi nội dung độ dài \(\ell\) xuất hiện occ lần đóng góp \(\ell\) cho từng đoạn thật của nó.

Đẳng thức này khác tổng độ dài các nội dung khác nhau, vốn không nhân occ.

### 18.3. Kiểm tra theo từng độ dài

Gọi:

- D[\(\ell\)] là số nội dung khác nhau độ dài \(\ell\).
- C[\(\ell\)] là tổng số lần xuất hiện của mọi nội dung độ dài \(\ell\).

Với \(1\le\ell\le n\):

\[
1\le D[\ell]\le n-\ell+1,
\]

\[
C[\ell]=n-\ell+1.
\]

Có đúng n-\(\ell\)+1 đoạn theo vị trí dài \(\ell\). Tất cả được phân vào các nội dung khác nhau và tần suất của chúng.

Có thể xây D bằng cộng 1 trên khoảng độ dài của từng trạng thái, và xây C bằng cộng occ[v] trên cùng khoảng. Dùng mảng hiệu để kiểm tra tất cả độ dài trong \(O(n+V)\).

### 18.4. Các giới hạn cơ bản khác

Với S không rỗng:

\[
n\le D(S)\le\frac{n(n+1)}2.
\]

Cận dưới đạt khi S chỉ lặp một ký tự: có đúng một nội dung ở mỗi độ dài.

Với mỗi trạng thái không gốc sau finalize:

\[
\operatorname{occ}[v]\ge1.
\]

Một mẫu tồn tại không thể có số lần bằng 0 trong một SAM được xây đúng và đã truyền đủ seed.

Nếu u = link[v] và u không phải gốc:

\[
\operatorname{occ}[u]\ge\operatorname{occ}[v].
\]

Một hậu tố xuất hiện ít nhất ở mọi vị trí mà chuỗi dài hơn xuất hiện, và có thể còn có thêm vị trí khác.

## 19. Những lỗi thường gặp

### 19.1. Đếm trạng thái thay vì khoảng độ dài

Một trạng thái có thể chứa nhiều nội dung.

Công thức đúng là tổng len[v] - len[link[v]], không phải V-1.

### 19.2. Cộng độ dài từ 1 tới len[v]

Các độ dài ngắn hơn hoặc bằng len[link[v]] thuộc các trạng thái khác.

Bắt đầu khoảng của v tại len[link[v]] + 1. Nếu cộng từ 1, nội dung ngắn bị tính lặp nhiều lần.

### 19.3. Copy cả occurrences của q sang clone

Clone phải có seed mới bằng 0.

Sao chép chuyển, link và vị trí đại diện không có nghĩa clone nhận một vị trí kết thúc mới. Cần đặt lại occurrences ngay sau khi copy dữ liệu trạng thái.

### 19.4. Truyền theo ID trạng thái giảm dần

Thứ tự tạo clone không phải thứ tự len.

Dùng counting sort hoặc sort theo len, rồi mới truyền từ dài về ngắn.

### 19.5. Truyền từ ngắn về dài

Mỗi vị trí kết thúc phải đi từ lớp chuỗi dài sang lớp hậu tố ngắn.

Đi sai chiều không gom được các lần của mẫu ngắn xuất hiện như hậu tố của tiền tố dài. Dùng ví dụ aaaa để kiểm tra dãy số lần 4, 3, 2, 1.

### 19.6. Dùng len[v] để tính vị trí bắt đầu của mọi mẫu

P tới v có thể ngắn hơn len[v].

Lấy vị trí kết thúc đại diện trừ **độ dài mẫu** rồi cộng 1. Nếu dùng len[v], có thể trả vị trí của chuỗi dài nhất trong lớp thay vì P.

### 19.7. Dùng occ[root] cho mẫu rỗng

occ[root] sau cách lan truyền trong bài bằng n, còn số ranh giới là n+1.

Mẫu rỗng cần nhánh riêng. Không thêm rỗng vào histogram chuỗi con không rỗng nếu đề không yêu cầu.

### 19.8. Chỉ giữ min/max nhưng muốn mọi vị trí

Hai cực trị không xác định tập endpos đầy đủ.

Các tập \(\{1,3,5\}\) và \(\{1,4,5\}\) có cùng min, max và kích thước nhưng khác vị trí trung gian. Muốn liệt kê hoặc truy vấn vị trí trong khoảng cần thông tin bổ sung.

### 19.9. Gộp các vị trí bắt đầu của nhiều độ dài

Các nội dung trong cùng trạng thái chung vị trí kết thúc, không chung vị trí bắt đầu.

Khi liệt kê cho mẫu dài m, đổi từng điểm i thành i-m+1. Không lưu một danh sách start cố định rồi dùng cho mọi nội dung trong lớp.

### 19.10. Xem “ít nhất hai lần” là “hai lần không chồng lấn”

occ chỉ đếm số vị trí, không xét khoảng cách.

aba trong ababa là phản ví dụ: occ = 2 nhưng hai đoạn dài 3 giao nhau. Dùng điều kiện vị trí nếu đề cấm chồng lấn.

### 19.11. Quên kiểu số rộng trong phép nhân

Các đáp án:

- Số nội dung.
- Tổng độ dài.
- Tổng span * occ.
- Các thống kê có trọng số.

có thể lớn hơn int.

Ép kiểu trước phép nhân. Gán một tích int đã tràn vào long long không sửa được kết quả.

### 19.12. Liệt kê mọi nội dung trong lời giải chính

Dù SAM có tuyến tính trạng thái, số nội dung khác nhau vẫn có thể bậc hai. Nếu tạo từng substring thật rồi đưa vào set, đã quay lại chi phí lớn mà SAM giúp tránh.

Chỉ liệt kê trên dữ liệu nhỏ để kiểm tra hoặc khi giới hạn/đầu ra thật sự cho phép.

## 20. Bộ ca kiểm thử có đáp án rõ

### 20.1. Các thống kê chính

| S | Số nội dung D | Tổng độ dài W | Lặp dài nhất, cho chồng lấn |
|---|---:|---:|---:|
| Rỗng | 0 | 0 | 0 |
| a | 1 | 1 | 0 |
| aaaa | 4 | 10 | 3 |
| abcd | 10 | 20 | 0 |
| abb | 5 | 9 | 1 |
| ababa | 9 | 25 | 3 |

Giải thích:

- aaaa có a, aa, aaa, aaaa; số lần là 4, 3, 2, 1.
- abcd có mọi đoạn với nội dung khác nhau vì mỗi chữ chỉ xuất hiện một lần.
- abb có clone và b xuất hiện hai lần.
- ababa kiểm tra nhiều độ dài chung lớp endpos.

### 20.2. Một mẫu ngắn hơn len của trạng thái

Với S = ababa, truy vấn b:

- Số lần là 2.
- Một vị trí hợp lệ là 1 hoặc 3.
- Mẫu dài 1 có thể đi tới trạng thái len = 2.

Ca này phát hiện lỗi dùng len[v] thay |P| khi tính vị trí.

### 20.3. Mẫu không có và mẫu dài hơn S

Với S = abb:

- c: 0 lần.
- ba: 0 lần.
- abbb: 0 lần.
- abb: 1 lần tại 0.

Thiếu chuyển phải trả thất bại, không tự nhảy về gốc rồi tiếp tục như một automaton tìm nhiều mẫu.

### 20.4. Tần suất đúng và ít nhất

Với S = ababa:

\[
F[1]=4,\quad F[2]=4,\quad F[3]=1,
\]

còn F[k] = 0 với k > 3.

Các tổng hậu tố:

\[
G[1]=9,\quad G[2]=5,\quad G[3]=1,\quad G[4]=0.
\]

Năm nội dung xuất hiện ít nhất hai lần là:

~~~text
a, b, ab, ba, aba
~~~

Có ba lần xuất hiện của a nhưng chỉ một **nội dung** a, nên G[3] = 1, không phải 3.

### 20.5. Ca kiểm tra thứ tự lan truyền

Dùng các chuỗi tạo clone như abb, abcb hoặc nhiều mẫu ngẫu nhiên trên bảng chữ cái nhỏ. Đối chiếu từng mẫu với cách trực tiếp.

Ca toàn một ký tự kiểm tra lan truyền dễ, nhưng có thể không có clone, nên chưa đủ để phát hiện việc duyệt theo chỉ số thay len.

### 20.6. Rỗng và dòng đầu vào

Kiểm tra:

- S rỗng và Q = 0.
- S rỗng, có một mẫu rỗng.
- S không rỗng, nhiều truy vấn rỗng.
- Dòng mẫu cuối rỗng được biểu diễn thật sự.
- Mẫu không rỗng ở dòng cuối có nội dung nhưng không có LF cuối tệp.

Không dùng cách đọc token nếu giao diện đã cho phép bản ghi rỗng. Thiếu bản ghi là dữ liệu không đầy đủ, khác với một bản ghi có nội dung rỗng.

### 20.7. Gần giới hạn

Thử chuỗi dài toàn một ký tự để kiểm tra:

- Dãy occ giảm theo độ dài.
- Kiểu số tổng.
- Không dùng đệ quy sâu.

Thử chuỗi dài nhiều nhánh và clone để kiểm tra:

- Số trạng thái.
- Dung lượng bảng cạnh.
- Counting sort.
- Tham chiếu không bị giữ qua lúc vector tăng.

Không chỉ kiểm tra thời gian trên một loại chuỗi vì cấu trúc trạng thái có thể khác đáng kể.

## 21. Đối chứng bằng liệt kê trên chuỗi nhỏ

Với n nhỏ, có thể dựng một map từ nội dung chuỗi con tới danh sách vị trí bắt đầu:

~~~text
for left từ 0 đến n-1:
    current = rỗng
    for right từ left đến n-1:
        thêm S[right] vào current
        positions[current].push_back(left)
~~~

Từ map đó lấy:

- D = số khóa.
- W = tổng độ dài các khóa.
- Số lần một mẫu = độ dài danh sách của khóa.
- Một vị trí hợp lệ = phần tử bất kỳ trong danh sách.
- Lặp dài nhất = độ dài khóa lớn nhất có danh sách ít nhất 2 phần tử.
- F[k] = số khóa có danh sách dài k.

Map lưu nội dung thật, không dùng rolling hash, nên đối chứng này không có va chạm hash.

### 21.1. Giới hạn của cách đối chứng

Có \(O(n^2)\) đoạn. Nếu tạo/copy các chuỗi thật, tổng số ký tự có thể là \(O(n^3)\), chưa kể chi phí map và danh sách vị trí.

Chỉ dùng trên dữ liệu ngắn, chẳng hạn vài chục ký tự hoặc ít hơn tùy số ca. Nó là công cụ xác minh, không phải thay thế cho SAM trên n = 200 000.

### 21.2. So vị trí theo tính hợp lệ

Nếu chương trình trả một vị trí bất kỳ, không yêu cầu nó trùng đúng vị trí đầu của map.

Kiểm tra:

- count khớp số lần.
- Nếu count = 0, position = -1.
- Nếu count > 0 và mẫu không rỗng:

\[
0\le\text{position},
\]

\[
\text{position}+|P|\le n,
\]

và đoạn tại đó bằng P.
- Với mẫu rỗng, áp dụng hợp đồng riêng.

Một danh sách đáp án mẫu có thể chọn vị trí khác mà vẫn đúng. Phép kiểm tra phải phản ánh điều kiện đầu ra thật sự.

### 21.3. Sinh dữ liệu có nhiều cấu trúc lặp

Dùng bảng chữ cái nhỏ như a,b,c và độ dài 0 đến 10 để dễ tạo:

- Clone.
- Các chuỗi con lặp.
- Nhiều độ dài cùng trạng thái.
- Chồng lấn.

Với mỗi chuỗi:

1. So D và W.
2. So mọi khóa của map với query.
3. Thử thêm các mẫu không phải khóa.
4. So F hoặc G nếu đã cài.
5. Kiểm tra các đẳng thức ở mục 18.

Khi có sai khác, giữ chuỗi ngắn gây lỗi rồi theo dõi trạng thái được tạo ở mỗi ký tự. Ví dụ abb thường đủ để nhìn thấy lỗi khởi tạo clone.

## 22. Đọc phản hồi của hệ thống chấm

### 22.1. Wrong Answer

Nếu D sai nhưng số lần một số mẫu đúng:

- Kiểm tra span.
- Kiểm tra link sau clone.
- Kiểm tra có bỏ gốc và có cộng nhầm rỗng không.

Nếu chỉ số lần sai:

- Clone có seed 0 không?
- Trạng thái mới có seed 1 không?
- Thứ tự có thật sự theo len giảm không?
- Có truyền lặp trên mảng đã tổng hợp không?

Nếu count đúng nhưng vị trí sai, kiểm tra độ dài dùng để đổi từ end sang start và firstPosition của clone.

Nếu chỉ sai yêu cầu không chồng lấn, kiểm tra có dùng nhầm occ >= 2 như điều kiện đầy đủ không.

### 22.2. Runtime Error

Kiểm tra:

- Dùng link[root] = -1 như chỉ số trong vòng lan truyền.
- Truy cập next bằng ký tự ngoài bảng.
- Cấp thiếu số trạng thái khi có clone.
- Giữ tham chiếu vector qua emplace_back.
- Duyệt ngược bằng size_t với điều kiện i >= 0.
- Gọi DFS đệ quy sâu trên cây suffix link.

Đầu vào S rỗng giúp phát hiện nhiều lỗi giả định có ít nhất một trạng thái ngoài gốc.

### 22.3. Time Limit Exceeded

Xem có đang:

- Tạo substring trong mỗi truy vấn.
- Truyền occ lại cho từng mẫu.
- Quét mọi trạng thái để tìm một mẫu thay vì đi theo ký tự.
- Sao chép toàn bộ endpos vào mọi lớp.
- Liệt kê mọi nội dung chỉ để đếm số lượng.
- Sắp xếp các trạng thái lặp lại sau mỗi truy vấn.

Cấu trúc chỉ cần được xây và finalize một lần cho S cố định. Truy vấn count là một lượt theo mẫu.

### 22.4. Memory Limit Exceeded

Cộng dung lượng:

- Mảng next của tất cả trạng thái.
- Các trường link, len, occ, vị trí.
- Mảng count và order.
- Cây suffix link nếu có thêm.
- Danh sách dấu/vị trí.
- Các chuỗi mẫu nếu giữ toàn bộ.

Chương trình chính đọc và trả từng mẫu, không lưu tất cả Q mẫu. Các cấu trúc mở rộng ở mục 14 không cần thêm nếu đầu ra chỉ yêu cầu một vị trí.

Giữ đúng dữ liệu cần cho mục tiêu, tránh vừa lưu mọi danh sách xuất hiện vừa giữ cả cấu trúc cây chỉ để trả một số đếm.


## 23. Bài tập tự thực hành

### 23.1. Đề bài

**Bài 1 — Một ký tự lặp.**

Cho S = aaaa.

1. Liệt kê mọi nội dung chuỗi con không rỗng và số lần.
2. Tính D, W và độ dài lặp lớn nhất có chồng lấn.
3. Tính F[1], F[2], F[3], F[4].
4. Kiểm tra tổng span * occ bằng \(n(n+1)/2\).

**Bài 2 — Clone và vị trí.**

Cho S = abb.

1. Vì sao b và ab không thể tiếp tục chung lớp endpos?
2. Các seed của trạng thái mới ứng với abb và clone b lần lượt là bao nhiêu?
3. Tính D và W.
4. Mẫu b có những vị trí bắt đầu nào?
5. Nếu quên đặt seed clone về 0, số lần b có thể bị sai theo hướng nào?

**Bài 3 — Tần suất và chồng lấn.**

Cho S = banana.

1. Có bao nhiêu nội dung khác nhau theo từng độ dài 1 đến 6?
2. Tính D và W.
3. Tính số lần và vị trí của ana.
4. Tìm độ dài chuỗi lặp lớn nhất có chồng lấn.
5. Tìm độ dài lớn nhất có hai lần không chồng lấn.
6. Tính F[1], F[2], F[3].

**Bài 4 — Một khoảng trạng thái.**

Một trạng thái v có:

\[
\operatorname{len}[v]=9,\qquad
\operatorname{len}[\operatorname{link}[v]]=4,
\]

\[
\operatorname{occ}[v]=3.
\]

1. Nó đại diện bao nhiêu nội dung?
2. Tổng độ dài các nội dung trong lớp là bao nhiêu?
3. Nó đóng góp bao nhiêu đoạn theo vị trí?
4. Có bao nhiêu nội dung của lớp có độ dài từ 6 đến 8?
5. Một mẫu P dài 5 đi tới v và có vị trí kết thúc đại diện 11. Vị trí bắt đầu tương ứng là bao nhiêu?

**Bài 5 — Hai lần không chồng lấn.**

Hai trạng thái có dữ liệu:

| Trạng thái | minlen | len | minEnd | maxEnd |
|---|---:|---:|---:|---:|
| u | 4 | 7 | 10 | 14 |
| v | 5 | 7 | 10 | 14 |

1. Độ dài tốt nhất có hai lần không chồng lấn trong u là bao nhiêu?
2. Có nội dung nào trong lớp v thỏa không?
3. Tại sao chỉ tính min(len, maxEnd-minEnd) mà không kiểm tra minlen có thể sai?

**Bài 6 — Phân biệt thông tin.**

Đánh giá các phát biểu:

1. Mọi chuỗi tới cùng trạng thái có cùng độ dài.
2. Mọi chuỗi tới cùng trạng thái có cùng tập vị trí kết thúc.
3. Mọi chuỗi tới cùng trạng thái có cùng tập vị trí bắt đầu.
4. occ >= 2 đủ cho điều kiện hai lần không chồng lấn.
5. Tổng số trạng thái khác gốc bằng số nội dung chuỗi con khác nhau.
6. Có thể lấy số lần mẫu rỗng bằng occ[root] trong cách seed của bài.
7. Nếu chỉ giữ một vị trí đại diện, không thể từ đó liệt kê toàn bộ endpos.

### 23.2. Gợi ý

- Bài 1: ở mỗi độ dài chỉ có một nội dung.
- Bài 2: b kết thúc ở hai vị trí, ab chỉ ở một.
- Bài 3: ana ở hai vị trí bắt đầu cách nhau 2.
- Bài 4: khoảng độ dài là 5 đến 9, gồm cả hai đầu.
- Bài 5: khoảng cách hai vị trí kết thúc lớn nhất bằng 4.
- Bài 6: phân biệt độ dài, vị trí kết thúc, vị trí bắt đầu và số lớp.

### 23.3. Lời giải đối chiếu

**Bài 1.**

| Nội dung | Số lần |
|---|---:|
| a | 4 |
| aa | 3 |
| aaa | 2 |
| aaaa | 1 |

\[
D=4,
\]

\[
W=1+2+3+4=10.
\]

Lặp dài nhất có chồng lấn là aaa, độ dài 3.

Mỗi tần suất 1, 2, 3, 4 có đúng một nội dung:

\[
F[1]=F[2]=F[3]=F[4]=1.
\]

Mỗi lớp có span = 1, nên tổng có trọng số:

\[
4+3+2+1=10=\frac{4\cdot5}2.
\]

**Bài 2.**

\[
\operatorname{endpos}(\text{b})=\{1,2\},
\]

\[
\operatorname{endpos}(\text{ab})=\{1\}.
\]

Hai tập khác nhau nên cần hai lớp.

Trạng thái mới cho abb nhận seed 1 vì vừa đọc thêm vị trí 2. Clone b nhận seed 0.

Các nội dung là a, b, ab, bb, abb:

\[
D=5,
\]

\[
W=1+1+2+2+3=9.
\]

b bắt đầu ở 1 và 2. Nếu clone được seed thêm 1, phép lan truyền có thể trả b xuất hiện 3 lần thay vì 2 vì tạo một đóng góp không có vị trí thật.

**Bài 3.**

Số nội dung theo độ dài:

| Độ dài | Số nội dung |
|---|---:|
| 1 | 3 |
| 2 | 3 |
| 3 | 3 |
| 4 | 3 |
| 5 | 2 |
| 6 | 1 |

Ví dụ:

- Độ dài 1: b, a, n.
- Độ dài 2: ba, an, na.
- Độ dài 3: ban, ana, nan.
- Độ dài 4: bana, anan, nana.
- Độ dài 5: banan, anana.
- Độ dài 6: banana.

Do đó:

\[
D=3+3+3+3+2+1=15,
\]

\[
W=3+6+9+12+10+6=46.
\]

ana xuất hiện ở 1 và 3. Hai đoạn [1,4), [3,6) chồng lấn.

Lặp dài nhất có chồng lấn là ana, độ dài 3. Khi yêu cầu hai lần không chồng lấn, an hoặc na đạt độ dài 2; không có chuỗi dài 3 thỏa.

Các nội dung có tần suất 2 là n, an, na, ana; tần suất 3 chỉ có a. Vì vậy:

\[
F[1]=10,\quad F[2]=4,\quad F[3]=1.
\]

Kiểm tra:

\[
10\cdot1+4\cdot2+1\cdot3=21
=
\frac{6\cdot7}2.
\]

**Bài 4.**

Khoảng là:

\[
5,6,7,8,9.
\]

Có 5 nội dung.

Tổng độ dài:

\[
5+6+7+8+9=35.
\]

Mỗi nội dung có 3 vị trí, nên đóng góp:

\[
5\cdot3=15
\]

đoạn theo vị trí.

Có 3 nội dung độ dài 6, 7, 8.

Với P dài 5:

\[
\text{start}=11-5+1=7.
\]

Dùng len[v] = 9 sẽ ra 3, là vị trí của chuỗi dài nhất trong lớp tại cùng điểm kết thúc, không phải vị trí P.

**Bài 5.**

Khoảng cách cực đại:

\[
14-10=4.
\]

Ở u:

\[
\min(7,4)=4,
\]

nằm trong khoảng [4,7], nên có nội dung dài 4 thỏa.

Ở v, độ dài nhỏ nhất là 5 nhưng không cặp vị trí nào cách nhau ít nhất 5. Không có nội dung hợp lệ trong lớp.

Nếu bỏ kiểm tra minlen, thuật toán có thể tuyên bố “lớp v có nội dung dài 4”, trong khi độ dài 4 không thuộc lớp đó.

**Bài 6.**

1. **Sai.** Một trạng thái đại diện một khoảng độ dài.
2. **Đúng.** Đó là ý nghĩa lớp endpos.
3. **Sai.** Cùng điểm kết thúc nhưng độ dài khác nhau cho điểm bắt đầu khác nhau.
4. **Sai.** Cần xét khoảng cách, không chỉ số lượng.
5. **Sai.** Mỗi trạng thái đóng góp span, có thể lớn hơn 1.
6. **Sai.** Gốc nhận n đóng góp kết thúc ký tự; mẫu rỗng có n+1 ranh giới.
7. **Đúng.** Một điểm không mô tả mọi điểm; cần thêm cấu trúc như cây suffix link và các dấu vị trí.

## 24. Quy trình giải bài đếm bằng SAM

1. Xác định đang đếm đoạn theo vị trí, nội dung khác nhau hay số lần của một mẫu.
2. Chốt chuỗi rỗng, chồng lấn, bảng chữ cái và quy ước chỉ số.
3. Xây SAM, giữ đúng len, link và chuyển khi tạo clone.
4. Đặt seed 1 cho trạng thái mới và 0 cho clone.
5. Sắp theo len rồi lan truyền từ dài về ngắn đúng một lần.
6. Dùng khoảng \((\operatorname{len}[\operatorname{link}[v]],\operatorname{len}[v]]\) để đếm nội dung.
7. Dùng occ cho tần suất, dùng thông tin vị trí bổ sung nếu bài có ràng buộc vị trí.
8. Đổi end sang start bằng độ dài mẫu thật.
9. Tính kiểu số và bộ nhớ từ ràng buộc.
10. Đối chiếu với liệt kê chuỗi con thật trên dữ liệu nhỏ.

Ba dữ kiện cần gắn với nhau:

\[
\boxed{
\text{số nội dung trong }v
=
\operatorname{len}[v]-\operatorname{len}[\operatorname{link}[v]]
}
\]

\[
\boxed{
\text{mọi nội dung trong }v
\text{ có cùng }\operatorname{endpos}
}
\]

\[
\boxed{
\operatorname{occ}[\operatorname{link}[v]]
\mathrel{+}=\operatorname{occ}[v]
\quad\text{theo len giảm dần}
}.
\]

Khoảng độ dài cho biết có bao nhiêu nội dung được nén tại một trạng thái. Endpos cho biết chúng xuất hiện ở đâu và bao nhiêu lần. Việc kết hợp hai phần này cho phép giải nhiều bài đếm mà không dựng toàn bộ các chuỗi con.
