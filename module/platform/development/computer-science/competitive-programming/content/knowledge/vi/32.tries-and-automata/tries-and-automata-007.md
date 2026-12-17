# Làm quen với suffix automaton và ý nghĩa trạng thái

Một chuỗi độ dài n có n(n+1)/2 đoạn con không rỗng nếu phân biệt theo cặp chỉ số đầu–cuối. Nhiều đoạn có cùng nội dung, nhưng số nội dung khác nhau vẫn có thể tăng theo n^2. Việc lưu từng đoạn bằng một chuỗi riêng nhanh chóng vượt giới hạn thời gian và bộ nhớ.

Suffix automaton, thường viết tắt là SAM, biểu diễn mọi đoạn con của một chuỗi bằng một đồ thị có số trạng thái tuyến tính theo n. Ý tưởng cốt lõi là một trạng thái không nhất thiết đại diện đúng một chuỗi. Nó gom các đoạn con có cùng tập vị trí kết thúc, nên dùng chung thông tin xuất hiện và khả năng đi tiếp.

Bài học bắt đầu từ tập vị trí kết thúc, giải thích khoảng độ dài của một trạng thái, suffix link và trạng thái clone. Sau đó xây SAM bằng C++17 để đếm số đoạn con phân biệt và trả lời số lần xuất hiện của các mẫu, kể cả chồng lấn.

## 1. Đoạn con, hậu tố và vị trí kết thúc

Cho chuỗi s độ dài n, đánh chỉ số từ 0 tới n-1. Đoạn con s[l,r) là một dãy kí tự liên tiếp, có độ dài r-l. Hậu tố là một đoạn con có r=n.

Với một chuỗi t không rỗng có xuất hiện trong s, định nghĩa:

\[
\operatorname{endpos}(t)
=\{i:\text{một lần xuất hiện của }t\text{ kết thúc tại chỉ số }i\}.
\]

Tập này ghi chỉ số **kết thúc được lấy**, không phải cận phải không lấy của đoạn. Nếu t dài m kết thúc tại i, đoạn xuất hiện là:

\[
s[i-m+1,i+1).
\]

Mỗi vị trí kết thúc xác định duy nhất vị trí bắt đầu khi nội dung và độ dài t đã cố định. Vì vậy số phần tử của endpos(t) chính là số lần t xuất hiện, cho phép chồng lấn.

### Ví dụ với s=`ababa`

```text
chỉ số:  0 1 2 3 4
kí tự:   a b a b a
```

| T | Endpos(t) | Số lần |
|---|---|---:|
| `a` | {0,2,4} | 3 |
| `b` | {1,3} | 2 |
| `ab` | {1,3} | 2 |
| `ba` | {2,4} | 2 |
| `aba` | {2,4} | 2 |
| `bab` | {3} | 1 |
| `abab` | {3} | 1 |
| `baba` | {4} | 1 |
| `ababa` | {4} | 1 |

Chuỗi `b` và `ab` khác nội dung, khác độ dài nhưng có cùng endpos. Chuỗi `ba` và `aba` cũng vậy.

Ngược lại, `a` và `b` có cùng độ dài nhưng thuộc hai nhóm khác nhau. Do đó nhóm trạng thái không được xác định chỉ bởi độ dài hay bởi kí tự cuối.

## 2. Một trạng thái gom những chuỗi nào?

Hai đoạn con không rỗng được xếp cùng trạng thái khi tập endpos của chúng bằng nhau. Gốc là trạng thái đặc biệt cho chuỗi rỗng; các công thức đếm đoạn con không rỗng sẽ bỏ gốc.

Một trạng thái v khác gốc lưu:

- len[v]: độ dài lớn nhất của các chuỗi thuộc trạng thái.
- link[v]: suffix link, liên quan tới một lớp hậu tố ngắn hơn.
- next[v][c]: trạng thái sau khi nối thêm kí tự c, nếu có đoạn con tương ứng.

Có thể lưu thêm số lần xuất hiện hoặc vị trí đại diện cho các bài toán cụ thể. Nhưng những dữ liệu bổ sung không thay đổi định nghĩa trạng thái theo endpos.

### Vì sao những chuỗi cùng trạng thái có liên quan hậu tố?

Lấy hai chuỗi x,y cùng có một vị trí kết thúc i và |x|<=|y|. Tại vị trí ấy, x là phần cuối dài |x| của lần xuất hiện y, nên x là hậu tố của y.

Với các chuỗi có cùng toàn bộ endpos, quan hệ này giữ cho nội dung của chúng. Trong một lớp, những chuỗi có độ dài khác nhau là các hậu tố của chuỗi dài nhất.

Đặc biệt, mỗi độ dài trong lớp chỉ có một nội dung: tại cùng một vị trí kết thúc, đoạn có một độ dài đã biết được xác định duy nhất.

### Khoảng độ dài liên tiếp

Các độ dài thuộc một trạng thái v tạo thành khoảng nguyên:

\[
\operatorname{minlen}(v),\operatorname{minlen}(v)+1,
\ldots,\operatorname{len}(v).
\]

Đây là phần cần nhớ: **một nút có thể gộp nhiều đoạn con với độ dài khác nhau**. len[v] không phải độ dài của mọi đường đi từ gốc tới v, cũng không phải số đoạn con mà nút đại diện.

Ví dụ trạng thái chứa `b` và `ab` trong `ababa` có len=2, minlen=1. Đường đi đọc `b` có một cạnh, đường đi đọc `ab` có hai cạnh, nhưng đều kết thúc ở cùng trạng thái.

Không diễn giải trạng thái của SAM như một nút trie thuần, nơi đường đi từ gốc tới nút thường gắn với duy nhất một tiền tố đã lưu.

## 3. Suffix link và biên dưới của khoảng độ dài

Với một trạng thái v khác gốc, suffix link trỏ tới trạng thái chứa hậu tố dài nhất của chuỗi dài nhất ở v mà **không còn thuộc cùng lớp endpos với v**.

Vì vậy link không nhất thiết bỏ đúng một kí tự. Có thể bỏ nhiều kí tự để đi qua toàn bộ phần độ dài vẫn nằm trong cùng trạng thái.

Quan hệ quan trọng là:

\[
\operatorname{minlen}(v)=\operatorname{len}(link[v])+1.
\]

Suy ra trạng thái v đại diện đúng:

\[
\operatorname{len}(v)-\operatorname{len}(link[v])
\]

đoạn con phân biệt.

Với mọi v khác gốc:

\[
\operatorname{len}(link[v])<\operatorname{len}(v).
\]

Gốc có len=0 và quy ước link=-1 trong mã. Không dùng công thức cho v=gốc vì không có trạng thái tại chỉ số -1.

### Trực giác về endpos khi đi link

Nếu u là một hậu tố của t thì mọi lần t kết thúc cũng là một lần u kết thúc. Do đó:

\[
\operatorname{endpos}(t)\subseteq\operatorname{endpos}(u).
\]

Trong cùng một trạng thái, các tập này bằng nhau. Khi đi suffix link sang lớp khác, tập vị trí kết thúc được mở rộng thực sự; có thêm những vị trí mà hậu tố ngắn hơn xuất hiện riêng.

Vì thế suffix link nối những quan hệ hậu tố, còn chuyển next nối bằng việc **thêm kí tự vào bên phải**. Chúng có vai trò khác nhau và không được dùng thay thế cho nhau.

### Toàn bộ trạng thái không rỗng của `ababa`

Kí hiệu các trạng thái theo len trong ví dụ; đây chỉ là tên để đọc bảng, không phải quy tắc đánh số chung cho mọi SAM.

| Trạng thái | Các chuỗi thuộc lớp | Len | Len của link | Endpos |
|---|---|---:|---:|---|
| A | `a` | 1 | 0 | {0,2,4} |
| B | `b`, `ab` | 2 | 0 | {1,3} |
| C | `ba`, `aba` | 3 | 1 | {2,4} |
| D | `bab`, `abab` | 4 | 2 | {3} |
| E | `baba`, `ababa` | 5 | 3 | {4} |

Các link là A về gốc, B về gốc, C về A, D về B và E về C. Chẳng hạn ở C, độ dài 2 và 3 cùng endpos; hậu tố dài 1 là `a` có tập vị trí rộng hơn nên link đi sang A.

B không link về A: hậu tố không rỗng của `b` là chính `b`, còn `a` không phải hậu tố của `ab`. Suffix link phải giữ quan hệ về nội dung, không chỉ giảm độ dài.

## 4. Chuyển trạng thái đọc một đoạn con

Có cạnh next[v][c]=u khi có thể nối thêm kí tự c vào các nội dung ở v để tạo đoạn con có trong s. Những nội dung sau khi nối có cùng tập vị trí kết thúc mới nên cùng đi tới u.

Tập vị trí mới có thể nhìn như:

\[
\{i+1:i\in\operatorname{endpos}(t),\ i+1<n,
                      \ s[i+1]=c\}.
\]

Nó chỉ phụ thuộc endpos của lớp và kí tự c, nên việc gom trạng thái không làm mất thông tin đi tiếp.

### Kiểm tra một mẫu có là đoạn con không

Bắt đầu tại gốc, đọc từng kí tự của mẫu p:

- Nếu cạnh tương ứng không tồn tại, p không phải đoạn con của s.
- Nếu đi hết p, nó là một đoạn con; trạng thái cuối là lớp endpos của p.

Một mẫu không rỗng xuất hiện chỉ cần có đường đi từ gốc. **Không cần** trạng thái cuối được đánh dấu là hậu tố của toàn s.

Trong cách dùng nhận diện tất cả đoạn con, mọi trạng thái tới được đều là trạng thái chấp nhận. Nếu muốn chỉ nhận hậu tố của s, cần đánh dấu riêng các trạng thái trên suffix-link chain từ trạng thái của toàn s về gốc.

Với `ababa`, đường đi `ab` là hợp lệ nên `ab` là đoạn con, dù `ab` không phải hậu tố của toàn chuỗi. Những trạng thái chứa hậu tố không rỗng là E,C,A trong bảng; B không thuộc chuỗi đó.

### Len tăng trên cạnh nhưng không luôn tăng đúng 1

Nếu next[v][c]=u thì len[u]>=len[v]+1. Có thể tăng nhiều hơn 1 vì u còn đại diện một nội dung dài hơn đường đi hiện tại.

Ví dụ từ gốc đọc b trong `ababa` tới B có len=2, dù vừa đọc một kí tự. Khi xử lý một mẫu hoặc một đoạn đang quét, độ dài thực sự đã đọc là một đại lượng riêng, không được tự thay bằng len của nút đích.

Mọi cạnh chuyển làm len tăng nên đồ thị chuyển không có chu trình. Các cạnh suffix link ngược lại làm len giảm; nếu trộn cả hai loại cạnh vào một hình, phải phân biệt ý nghĩa của chúng.

## 5. Vì sao cần clone khi xây trực tuyến?

SAM có thể được xây bằng cách thêm lần lượt từng kí tự ở cuối chuỗi. Sau mỗi bước, các trạng thái phải phản ánh đúng những lớp endpos của phần chuỗi đã xây.

Thêm một kí tự có thể làm một nhóm cũ cần tách ra. Các đoạn trước đó luôn kết thúc cùng nhau nay có thể có thêm lần xuất hiện mới cho phần ngắn hơn, nhưng không cho phần dài hơn.

Clone là trạng thái được tạo để thực hiện việc tách lớp đó. Nó không đại diện một lần xuất hiện mới độc lập của tiền tố vừa thêm.

### Ví dụ `ab` rồi thêm `b`

Với s=`ab`:

\[
\operatorname{endpos}(\text{b})
=\operatorname{endpos}(\text{ab})=\{1\}.
\]

Hai nội dung `b` và `ab` có thể dùng chung một trạng thái q với len[q]=2. Gốc có cạnh b tới q, và đường a rồi b cũng tới q.

Sau khi thêm b, s=`abb`:

\[
\operatorname{endpos}(\text{b})=\{1,2\},
\qquad
\operatorname{endpos}(\text{ab})=\{1\}.
\]

Hai tập đã khác nhau, không thể tiếp tục gộp. Cần giữ lớp `ab` riêng và tạo một lớp ngắn hơn cho `b`.

Trạng thái clone có len=1, sao chép thông tin đi tiếp thích hợp từ q. Cạnh b từ gốc được chuyển sang clone, còn đường a rồi b vẫn tới q của `ab`. Link của q và trạng thái mới của `abb` cùng hướng tới clone khi phù hợp.

Sau bước này:

| Lớp | Endpos | Khoảng độ dài |
|---|---|---|
| `a` | {0} | 1 tới 1 |
| `ab` | {1} | 2 tới 2 |
| `bb`, `abb` | {2} | 2 tới 3 |
| `b` ở clone | {1,2} | 1 tới 1 |

Các cạnh vẫn đọc đúng mọi đoạn con, nhưng các lớp giờ giữ đúng tập vị trí kết thúc của chuỗi mới.

Clone không phải một bản sao sẽ mãi giống trạng thái gốc. Nó bắt đầu bằng một số thông tin sao chép rồi nhận len, link và các cạnh đi vào phù hợp với lớp mới; những lần thêm sau có thể tiếp tục thay đổi cấu trúc.
## 6. Quy trình thêm một kí tự

Duy trì last là trạng thái của toàn bộ tiền tố đã xây. Ban đầu chỉ có gốc, last=root, len[root]=0 và link[root]=-1.

Khi thêm kí tự c:

1. Tạo trạng thái mới cur với len[cur]=len[last]+1.
2. Đặt p=last và đi theo suffix link. Với mỗi p chưa có cạnh c, thêm next[p][c]=cur rồi chuyển p=link[p].
3. Khi vòng trên dừng, xử lý một trong các trường hợp dưới đây.
4. Cuối cùng đặt last=cur.

Trạng thái cur đại diện lớp chứa tiền tố mới dài thêm một kí tự. Một số hậu tố mới khác cũng thuộc lớp cur, chứ không cần mỗi hậu tố một nút riêng.

### Trường hợp 1: p đi ra ngoài gốc

Nếu p=-1, không gặp cạnh c cũ trên chuỗi suffix link đã xét. Đặt link[cur]=root.

Những cạnh mới từ các lớp hậu tố được thêm vào cur trong bước 2. Gốc là nơi dừng liên kết vì không có một lớp hậu tố không rỗng cũ phù hợp để dùng làm link của cur.

### Trường hợp 2: gặp cạnh p --c--> q và len[p]+1=len[q]

Đặt link[cur]=q. Độ dài tối đa tại q khớp đúng biên cần dùng sau khi nối c vào chuỗi dài nhất của p; không cần tách lớp.

Không tạo một trạng thái khác chỉ vì q đã tồn tại. Việc dùng lại q chính là cách chia sẻ thông tin hậu tố.

### Trường hợp 3: gặp cạnh nhưng len[p]+1<len[q]

Tạo clone bằng cách sao chép các cạnh chuyển và suffix link hiện tại của q, rồi đặt:

\[
len[clone]=len[p]+1.
\]

Tiếp tục đi từ p theo suffix link: khi cạnh c hiện tại còn trỏ tới q, đổi nó sang clone. Dừng khi hết chuỗi link hoặc cạnh không còn trỏ q.

Cuối cùng:

\[
link[q]=clone,
\qquad link[cur]=clone.
\]

Những đường có phần nội dung ngắn hơn được chuyển sang lớp clone. Lớp q giữ các độ dài lớn hơn. Các cạnh sao chép bảo toàn những khả năng đi tiếp đã biết tại thời điểm tách lớp.

Điều kiện len[p]+1=len[q] là điều kiện về biên lớp, không phải so kí tự hay so chỉ số nút. Thay nó bằng một kiểm tra tùy ý sẽ không giữ đúng khoảng độ dài của các trạng thái.

### Mỗi lần mở rộng tạo bao nhiêu trạng thái?

Mỗi kí tự tạo một trạng thái cur và nhiều nhất một clone. Vì vậy có cận đơn giản V<=2n+1 kể cả khi dùng một ước lượng chưa chặt. Cận chuẩn chặt hơn là V<=2n-1 với n>=2; n=1 có đúng 2 trạng thái gồm gốc và một trạng thái cho kí tự.

Mã có thể reserve 2n chỗ khi n>=1, đủ cho mọi trường hợp của bài. Số trạng thái tuyến tính không có nghĩa số đoạn con phân biệt tuyến tính: mỗi trạng thái có thể đại diện cả một khoảng độ dài.

Các vòng while của quy trình mở rộng cần được phân tích khấu hao trên toàn chuỗi. Với bảng chữ cố định và cách tra cạnh O(1), xây SAM chuẩn mất O(n) thời gian. Không chứng minh điều đó bằng cách nói biến p “chỉ đi lùi một lần”: p được đặt lại ở mỗi lần thêm và có thể ghé lại nút cũ.

Cũng không coi số clone là số lần xuất hiện. Clone phục vụ tách lớp; một lần mở rộng vẫn chỉ thêm đúng một vị trí kết thúc mới của chuỗi nguồn.

## 7. Đếm số đoạn con phân biệt

Mỗi đoạn con không rỗng thuộc đúng một lớp endpos. Trong lớp v, có đúng một chuỗi cho mỗi độ dài từ len[link[v]]+1 tới len[v].

Vì thế số đoạn con phân biệt là:

\[
D=\sum_{v\ne root}
   \bigl(len[v]-len[link[v]]\bigr).
\]

Đây là số **nội dung khác nhau**, không phải số lần xuất hiện theo vị trí. Không cộng riêng mỗi lần một chuỗi lặp lại.

Với `ababa`, các đóng góp trong bảng trạng thái là:

```text
A: 1 - 0 = 1
B: 2 - 0 = 2
C: 3 - 1 = 2
D: 4 - 2 = 2
E: 5 - 3 = 2
```

Tổng bằng 9, tương ứng:

```text
a, b, ab, ba, aba, bab, abab, baba, ababa
```

Trong khi đó số đoạn theo cặp chỉ số là 5*6/2=15. Một số nội dung được dùng ở nhiều cặp chỉ số, chẳng hạn `a` có ba lần xuất hiện.

### Vì sao không có lỗ hổng trong khoảng độ dài?

Nếu hai hậu tố của cùng một chuỗi có độ dài k1<k2 và cùng endpos, thì một hậu tố có độ dài k nằm giữa cũng có tập endpos nằm giữa hai tập ấy theo quan hệ bao hàm. Hai tập ngoài bằng nhau nên tập ở giữa phải bằng chúng.

Vì thế những độ dài cùng lớp là liên tiếp. Suffix link đánh dấu lớp đầu tiên khi rút ngắn vượt khỏi lớp hiện tại, nên len[link[v]] chính là độ dài ngay trước minlen[v].

Đây là cơ sở của công thức hiệu độ dài. Chỉ đếm số trạng thái hoặc chỉ cộng len[v] đều không cho số đoạn con phân biệt nói chung.

### Kiểu số cho tổng

D không vượt n(n+1)/2 nhưng có thể vượt int 32 bit. Với n=200000, cận này là 20000100000.

Từng len và chỉ số trạng thái vẫn vừa int theo ràng buộc bài, còn D phải dùng long long. Nếu tự tính n(n+1)/2 để kiểm tra cận, cần chuyển sang kiểu rộng **trước** khi nhân.

## 8. Đếm số lần xuất hiện của từng lớp

Muốn trả lời một mẫu p xuất hiện bao nhiêu lần, đọc p từ gốc tới một trạng thái v. Nếu không có đường, trả 0; nếu có, đáp án là |endpos(v)|.

Không lưu trực tiếp một vector vị trí tại mọi trạng thái trong bài này. Ta tính kích thước tập bằng đánh dấu các tiền tố rồi truyền theo suffix link.

### Khởi tạo khi xây

Mỗi vị trí i của s tạo một trạng thái cur mới khi nối s[i]. Đặt số đếm ban đầu của cur bằng 1: vị trí i được ghi nhận tại lớp chứa toàn tiền tố s[0,i+1).

Đối với clone, số đếm ban đầu phải là 0. Clone không thêm một kí tự mới vào s và không mang một vị trí kết thúc mới độc lập.

Nếu clone được tạo bằng sao chép toàn bộ struct từ q, phải đặt lại trường đếm về 0 sau khi sao chép. Giữ nguyên số đếm của q sẽ đếm thêm những vị trí không được tạo ở bước đó.

### Cộng từ len lớn về len nhỏ

Sau khi đã xây xong toàn bộ SAM, duyệt các trạng thái khác gốc theo len giảm dần và cộng:

\[
occ[link[v]]\mathrel{+}=occ[v].
\]

Một vị trí kết thúc của lớp v cũng là vị trí kết thúc cho các lớp hậu tố trên suffix-link chain. Số đếm từ trạng thái sâu được chuyển lên các hậu tố ngắn hơn.

Vì len[link[v]]<len[v], thứ tự giảm dần bảo đảm v nhận đủ đóng góp trước khi truyền sang link[v]. Sau đó occ[v]=|endpos(v)| cho mọi trạng thái không rỗng.

### Không dùng ngược chỉ số tạo nút làm thứ tự thay thế

Clone có thể được tạo sau q nhưng có len nhỏ hơn len[q]. Do đó chỉ số trạng thái không tăng cùng len một cách tổng quát.

Duyệt các ID từ lớn xuống nhỏ không bảo đảm thứ tự truyền đúng. Cần sắp theo len, dùng counting sort theo độ dài hoặc một thứ tự hợp lệ khác đã được chứng minh.

Vì mọi len nằm trong [0,n], counting sort tạo thứ tự trong O(n+V). Không cần sắp so sánh O(V log V) cho một đại lượng chỉ nhận n+1 giá trị này.

### Ví dụ ở `abb`

Các trạng thái cur của ba lần mở rộng nhận mỗi nút một dấu 1. Clone của `b` nhận 0 ban đầu.

Sau cộng dồn, lớp `ab` có 1 lần, lớp `bb`/`abb` có 1 lần; cả hai truyền một đơn vị về clone `b`. Clone vì thế có số đếm 2, đúng với endpos(b)={1,2}.

Nếu clone nhận 1 ngay từ đầu, số lần của `b` có thể bị tăng thành 3. Đây là lỗi do khởi tạo dấu vị trí, không phải do mẫu có chồng lấn.

### Chỉ tổng hợp một lần trên các số đếm này

Sau cộng dồn, occ không còn là những dấu thô ban đầu. Gọi cùng một vòng truyền lần thứ hai trên mảng đó sẽ chuyển tiếp lại các đóng góp đã tính, gây đếm trùng.

Mã dưới đây xây hoàn chỉnh và tổng hợp ngay trong constructor, sau đó chỉ thực hiện truy vấn đọc. Nếu muốn tiếp tục nối kí tự rồi lấy lại số lần, cần quản lý dữ liệu thô và thiết kế cập nhật phù hợp; không nối thêm và cộng lại tùy ý trên mảng đã tổng hợp.

## 9. Bài toán hoàn chỉnh

Cho chuỗi nguồn s không rỗng chỉ chứa các chữ thường a-z. Hãy:

1. In số đoạn con không rỗng phân biệt của s.
2. Với mỗi mẫu truy vấn p không rỗng, in số lần p xuất hiện trong s, cho phép chồng lấn.

Ràng buộc:

\[
1\le n=|s|\le200000,
\qquad 1\le Q\le200000,
\]

\[
\sum_{j=1}^{Q}|p_j|\le10^6.
\]

Mỗi mẫu chỉ gồm a-z, có thể dài hơn s và có thể trùng một mẫu truy vấn trước. Ngân sách bộ nhớ minh họa là 128 MiB.

### Dữ liệu vào và ra

Dòng đầu chứa s. Dòng thứ hai chứa Q. Q dòng tiếp theo chứa các mẫu.

In Q+1 dòng: dòng đầu là số đoạn con phân biệt; dòng thứ j+1 là số lần mẫu thứ j xuất hiện.

Ví dụ vào:

```text
ababa
5
a
ba
b
ababa
c
```

Ví dụ ra:

```text
9
3
2
2
1
0
```

Truy vấn `ba` và `aba` nếu cùng có mặt sẽ trả cùng số lần 2 vì chúng cùng endpos, dù nội dung và độ dài khác nhau.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <array>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class SuffixAutomaton {
private:
    static constexpr int ALPHABET = 26;

    struct State {
        array<int, ALPHABET> next;
        int link;
        int len;
        long long occurrences;

        State() : link(-1), len(0), occurrences(0) {
            next.fill(-1);
        }
    };

    vector<State> states;
    int last = 0;

    void extend(int c) {
        int current = static_cast<int>(states.size());
        states.emplace_back();
        states[current].len = states[last].len + 1;
        states[current].occurrences = 1;

        int p = last;
        while (p != -1 && states[p].next[c] == -1) {
            states[p].next[c] = current;
            p = states[p].link;
        }

        if (p == -1) {
            states[current].link = 0;
        } else {
            int q = states[p].next[c];
            if (states[p].len + 1 == states[q].len) {
                states[current].link = q;
            } else {
                int clone = static_cast<int>(states.size());
                State cloneState = states[q];
                cloneState.len = states[p].len + 1;
                cloneState.occurrences = 0;
                states.push_back(cloneState);

                while (p != -1 && states[p].next[c] == q) {
                    states[p].next[c] = clone;
                    p = states[p].link;
                }
                states[q].link = clone;
                states[current].link = clone;
            }
        }
        last = current;
    }

    void propagateOccurrences(int sourceLength) {
        int stateCount = static_cast<int>(states.size());
        vector<int> frequency(sourceLength + 1, 0);
        vector<int> order(stateCount);

        for (const State& state : states) {
            ++frequency[state.len];
        }
        for (int length = 1; length <= sourceLength; ++length) {
            frequency[length] += frequency[length - 1];
        }
        for (int v = stateCount - 1; v >= 0; --v) {
            order[--frequency[states[v].len]] = v;
        }

        // order tang theo len. Goc la phan tu dau tien.
        for (int i = stateCount - 1; i > 0; --i) {
            int v = order[i];
            int parent = states[v].link;
            states[parent].occurrences += states[v].occurrences;
        }
    }

public:
    explicit SuffixAutomaton(const string& source) {
        // Bai toan bao dam source khong rong.
        states.reserve(2 * source.size());
        states.emplace_back();
        for (char ch : source) {
            extend(ch - 'a');
        }
        propagateOccurrences(static_cast<int>(source.size()));
    }

    long long distinctSubstrings() const {
        long long result = 0;
        for (int v = 1; v < static_cast<int>(states.size()); ++v) {
            result += states[v].len - states[states[v].link].len;
        }
        return result;
    }

    // Hop dong: pattern khong rong va chi chua a-z.
    long long countOccurrences(const string& pattern) const {
        int current = 0;
        for (char ch : pattern) {
            int c = ch - 'a';
            current = states[current].next[c];
            if (current == -1) {
                return 0;
            }
        }
        return states[current].occurrences;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string source;
    if (!(cin >> source)) {
        return 0;
    }
    SuffixAutomaton automaton(source);
    cout << automaton.distinctSubstrings() << '\n';

    int queryCount;
    cin >> queryCount;
    for (int i = 0; i < queryCount; ++i) {
        string pattern;
        cin >> pattern;
        cout << automaton.countOccurrences(pattern) << '\n';
    }
    return 0;
}
```

### Lưu chỉ số thay vì giữ tham chiếu qua lần thêm nút

Trạng thái nằm trong một vector. Mã dùng chỉ số int để truy cập và sao chép q vào một biến State độc lập trước khi push_back clone.

Không giữ một tham chiếu tới phần tử vector rồi dùng tiếp nó sau khi vector có thể cấp phát lại. Reserve đủ chỗ giúp hạn chế chuyển vùng nhớ, nhưng cách lưu chỉ số vẫn là điều cần chú ý khi sửa đổi cách cấp phát hoặc tái sử dụng mã.

### Mẫu ngắn hơn len của trạng thái vẫn lấy đúng số đếm

Ví dụ đường đọc `b` của `ababa` tới trạng thái có len=2. Hàm không kết luận mẫu dài 2; nó chỉ lấy occurrences của lớp endpos đó.

`b` và `ab` có cùng tập vị trí kết thúc nên cùng số lần. Đó chính là lý do một số đếm trên trạng thái phục vụ được nhiều đoạn con khác nhau mà không cần tách một nút cho mỗi độ dài.

### Chồng lấn được tính tự nhiên

Mỗi chỉ số kết thúc được đánh dấu một lần rồi truyền tới các lớp hậu tố tương ứng. Không có bước bỏ qua một phần văn bản sau khi tìm thấy mẫu.

Với s=`aaaa`, mẫu `aa` có các vị trí kết thúc 1,2,3, nên số lần là 3 dù các đoạn xuất hiện giao nhau. Nếu đề yêu cầu chọn những lần không chồng lấn, |endpos| chưa phải đáp án; cần thêm thông tin vị trí và cách chọn phù hợp.
## 11. Vì sao hai loại kết quả được tính đúng?

### Trạng thái và cạnh sau khi xây

Quy trình mở rộng chuẩn giữ các lớp endpos cho tiền tố đã xây. Các cạnh mới bổ sung những đoạn con kết thúc tại vị trí vừa thêm; cạnh và lớp cũ được giữ hoặc tách bằng clone khi hai phần độ dài không còn cùng endpos.

Khi không phải tách, suffix link của cur nối trực tiếp tới lớp hậu tố phù hợp. Khi phải tách, clone nhận đúng biên len[p]+1 và những cạnh đi vào từ phần ngắn hơn được chuyển hướng, còn q giữ phần dài hơn.

Các thao tác đó cho một đường đi từ gốc với mỗi đoạn con và chỉ với các đoạn con. Những đường kết thúc cùng trạng thái có cùng endpos. Đây là bất biến cấu trúc làm nền cho các phép đếm; không thể thay clone bằng một nút có cạnh rỗng hoặc tùy ý nối link chỉ vì tổng số nút vẫn tuyến tính.

### Đếm nội dung phân biệt

Mỗi chuỗi không rỗng có đúng một đường đi vì từ một trạng thái chỉ có nhiều nhất một cạnh mang cùng kí tự. Đường đi xác định duy nhất trạng thái endpos của chuỗi đó.

Trong trạng thái v, các nội dung có độ dài từ len[link[v]]+1 tới len[v], mỗi độ dài một nội dung. Vì các lớp không giao nhau theo nội dung, cộng số độ dài của từng lớp cho đúng số đoạn con phân biệt, không thiếu và không đếm trùng.

### Đếm vị trí kết thúc

Mỗi vị trí i được ghi nhận một lần tại trạng thái cur của tiền tố s[0,i+1). Một đoạn con t kết thúc tại i khi và chỉ khi nó là hậu tố của tiền tố đó.

Trên suffix-link chain của trạng thái tiền tố, mỗi lớp hậu tố được đi qua một lần. Một trạng thái có thể đại diện nhiều độ dài, nhưng tất cả các nội dung trong lớp đều kết thúc tại i hoặc đều không; một dấu vị trí ở lớp là đủ.

Do link luôn giảm len, các liên kết tạo thành một cây hướng về gốc. Truyền các dấu theo thứ tự len giảm tính tổng dấu trong cây con của từng trạng thái. Vì thế occ[v] bằng số vị trí kết thúc của mọi nội dung thuộc v.

Clone nhận 0 dấu mới và chỉ nhận những dấu được truyền từ các lớp phù hợp. Mỗi vị trí nguồn vẫn được tính đúng một lần trong endpos của một lớp, dù có thể đóng góp cho nhiều lớp hậu tố khác nhau.

### Kết quả truy vấn

Nếu mẫu không có đường đi, nó không phải đoạn con nên số lần bằng 0. Nếu có đường đi tới v, mẫu thuộc lớp endpos của v và có đúng occ[v] lần xuất hiện.

Độ dài truy vấn có thể nhỏ hơn len[v] nhưng vẫn không ảnh hưởng kết luận vì mọi nội dung trong lớp có cùng endpos. Các truy vấn không sửa automaton nên những mẫu giống nhau luôn nhận cùng kết quả, không tích lũy qua các lần gọi.

## 12. Thời gian và bộ nhớ

Gọi V là số trạng thái và R là tổng độ dài các mẫu truy vấn. Với bảng chữ a-z:

- Xây SAM bằng mở rộng chuẩn mất O(n) khấu hao, với chi phí hằng theo bảng chữ cho việc khởi tạo hoặc sao chép một trạng thái.
- Tạo thứ tự theo len bằng counting sort mất O(n+V).
- Truyền số lần xuất hiện và cộng số đoạn con phân biệt mất O(V).
- Trả lời toàn bộ truy vấn mất O(R), vì mỗi kí tự chỉ tra một cạnh; nếu gặp cạnh thiếu, có thể dừng sớm với mẫu đó.

Tổng thời gian O(n+R+Q), với Q dòng kết quả. Vì các mẫu không rỗng nên Q<=R, cũng có thể viết O(n+R).

Bộ nhớ bảng cạnh là O(26V). Các len, link, số đếm và mảng sắp thứ tự dùng O(V+n). Khi coi 26 là hằng số và V=O(n), tổng bộ nhớ là O(n), ngoài chuỗi truy vấn hiện đang đọc.

Không ghi O(n) bộ nhớ rồi bỏ qua hệ số 26 khi đối chiếu giới hạn thực tế. Với int 4 byte, long long 8 byte và State chiếm 120 byte trên một môi trường thông dụng, vùng reserve 400000 trạng thái cần khoảng 48 MB, tức khoảng 45.8 MiB. Mảng order và frequency tạm dùng thêm khoảng 2.4 MB ở cận n=200000.

Đó là ước lượng theo kích thước cấu trúc đã nêu; cần xác nhận sizeof và cách cấp phát thực tế khi áp dụng ở một môi trường chấm cụ thể. Mã đọc từng mẫu truy vấn một, không giữ toàn bộ R kí tự truy vấn trong bộ nhớ cùng lúc.

### Khi bảng chữ thay đổi

Nếu dùng bảng cạnh đặc với sigma kí tự, vùng lưu là O(sigma*V); khởi tạo và sao chép trạng thái cũng phụ thuộc sigma. Bảng chữ nhỏ, cố định là giả thiết giúp mã đơn giản và cận tuyến tính có hệ số hữu hạn nhỏ.

Một bảng chữ rất lớn có thể cần map hoặc một cách lưu cạnh thưa. Chi phí tìm, chèn và sao chép cạnh thay đổi theo biểu diễn đó; phải phân tích lại thay vì giữ nguyên mọi kết luận về bảng 26 cạnh.

Các chỉ số ch-'a' chỉ hợp lệ khi kí tự nằm trong a-z. Với dữ liệu có chữ hoa, dấu cách, Unicode hoặc byte bất kỳ, cần mã hóa đúng bảng chữ và chốt đơn vị kí tự. std::string không tự đổi chỉ số byte thành chỉ số kí tự hiển thị.

## 13. Những thông tin có thể lấy thêm từ trạng thái

### Độ dài đoạn con lặp lại dài nhất

Một nội dung xuất hiện ít nhất K lần khi trạng thái của nó có occ[v]>=K. Tất cả nội dung thuộc lớp v có cùng số lần, nên nếu lớp đó đạt điều kiện thì nội dung dài nhất ở lớp cũng đạt.

Vì vậy với K>=1, có thể tìm độ dài lớn nhất bằng:

\[
\max\{len[v]:v\ne root,\ occ[v]\ge K\}.
\]

Nếu không có trạng thái phù hợp, kết quả độ dài là 0. Với K=2, đây là độ dài đoạn con xuất hiện lặp lại ít nhất hai lần, cho phép chồng lấn.

Ví dụ trong `ababa`, lớp C có len=3 và occ=2 nên `aba` dài 3 đạt điều kiện. Lớp E dài 5 chỉ có 1 lần. Đáp án cho K=2 là 3.

Không dùng cùng công thức để yêu cầu hai lần không chồng lấn. `aaa` xuất hiện hai lần trong `aaaa`, nhưng hai đoạn dài 3 đó giao nhau. Chỉ biết số lượng endpos chưa cho biết khoảng cách giữa chúng.

### Lấy một vị trí xuất hiện

Có thể lưu thêm firstpos[v], là một vị trí kết thúc đại diện cho lớp. Khi tạo cur ở chỉ số i, đặt firstpos[cur]=i. Khi tạo clone từ q, sao chép vị trí đại diện của q.

Nếu mẫu p dài m đi tới v, một vị trí bắt đầu hợp lệ là:

\[
firstpos[v]-m+1.
\]

Phải dùng độ dài **mẫu đã đọc**, không dùng len[v], vì mẫu có thể là thành viên ngắn hơn của lớp.

Ví dụ trong lớp chứa `b` và `ab`, cùng một vị trí kết thúc đại diện cho hai vị trí bắt đầu khác nhau tùy độ dài mẫu.

Lấy một vị trí chỉ cần một đại diện. Liệt kê tất cả vị trí là yêu cầu khác, thường cần khai thác cây suffix link hoặc dữ liệu bổ sung. Không lưu một bản sao toàn bộ endpos tại mọi trạng thái mà không tính bộ nhớ: tổng kích thước các tập tường minh có thể lớn theo n^2, như ở chuỗi toàn một kí tự.

### Nhận diện hậu tố của toàn chuỗi

Sau khi đã xây xong, đi từ last theo suffix link về gốc để đánh dấu các lớp chứa hậu tố của toàn s. Mọi nội dung trong một lớp được đánh dấu đều kết thúc tại n-1, nên đều là hậu tố theo độ dài tương ứng.

Đánh dấu này phục vụ câu hỏi hậu tố, không thay cho điều kiện tồn tại đường đi khi hỏi đoạn con bất kỳ. Cũng không giữ nguyên tất cả những nút từng là hậu tố của các tiền tố cũ rồi coi chúng là hậu tố của toàn chuỗi cuối cùng.

### Vai trò của last

Last đại diện lớp chứa toàn bộ tiền tố hiện tại và có len bằng độ dài tiền tố đó. Nó không phải trạng thái có số lần xuất hiện lớn nhất hay một trạng thái chung cho mọi hậu tố.

Những hậu tố ngắn hơn nằm trong cùng lớp theo khoảng độ dài hoặc trong các lớp theo suffix-link chain. Hiểu last theo nghĩa này giúp đọc đúng vòng mở rộng từ last và tránh gán tất cả hậu tố vào một nút đơn.

## 14. Phân biệt với những cấu trúc chuỗi khác

| Cấu trúc | Cách tổ chức chính | Dữ liệu được lập chỉ mục |
|---|---|---|
| Trie từ điển | Mỗi đường từ gốc biểu diễn một tiền tố cụ thể | Một tập từ đã cho |
| Aho–Corasick | Trie các mẫu với failure link giữ hậu tố là tiền tố mẫu | Bộ mẫu để quét văn bản |
| Suffix automaton | Gom các đoạn con theo endpos, mỗi lớp có khoảng độ dài | Các đoạn con của một chuỗi nguồn |
| Suffix array | Sắp các hậu tố theo thứ tự từ điển | Các hậu tố của một chuỗi nguồn |

Suffix link của SAM và failure link của Aho–Corasick đều có ý nghĩa hậu tố, nhưng đối tượng nút khác nhau. Một nút trie mẫu gắn với một chuỗi đường đi cụ thể; một trạng thái SAM có thể chứa nhiều độ dài và có clone.

Không lấy công thức dựng failure trên trie rồi dùng nguyên cho SAM. Cũng không coi việc hai cấu trúc có liên kết hậu tố là bằng chứng mọi phép đếm hay mọi thứ tự xử lý đều giống nhau.

SAM của s cho phép kiểm tra nhiều mẫu trong s mà không xây lại theo các mẫu truy vấn. Aho–Corasick thường xây theo một bộ mẫu rồi quét văn bản. Việc chọn cấu trúc phụ thuộc dữ liệu nào cố định, loại truy vấn, tổng độ dài và bộ nhớ cho phép.

Bài học này dùng SAM cho chuỗi nguồn cố định. Những bài so hai đoạn tùy ý, tìm thứ tự từ điển, hoặc cập nhật kí tự ở giữa chuỗi cần thêm thiết kế; một trạng thái endpos không tự là lời giải cho mọi truy vấn chuỗi.

## 15. Các lỗi cần nhận ra khi cài đặt

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Coi một trạng thái chỉ chứa một chuỗi | Hiểu sai len, đếm thiếu số đoạn con và xử lý sai mẫu ngắn hơn len[v] |
| Gán minlen[v]=len[v] | Bỏ phần độ dài cùng lớp; minlen bằng len[link[v]]+1 |
| Dùng cha của đường đi thay suffix link | SAM không phải trie có một cha đường đi duy nhất cho mỗi nút |
| Chỉ cần số nút để đếm đoạn con phân biệt | Một trạng thái có thể đóng góp nhiều nội dung theo khoảng độ dài |
| Tạo clone nhưng không sao chép cạnh và link cũ của q | Làm mất khả năng đi tiếp đã biết của lớp tách ra |
| Để len[clone]=len[q] | Không đặt đúng biên tách; phải là len[p]+1 tại bước cần clone |
| Quên đổi các cạnh c còn trỏ q trên chuỗi p | Một số đường ngắn vẫn vào sai lớp endpos |
| Quên nối link của cả q và cur tới clone | Quan hệ hậu tố và các khoảng độ dài không còn đúng |
| Clone nhận occurrences=1 hoặc giữ nguyên số đếm của q | Thêm dấu vị trí không tồn tại, làm tăng số lần xuất hiện |
| Truyền số đếm theo ngược ID tạo nút | Clone có len nhỏ hơn nhưng ID lớn hơn; cần thứ tự len giảm |
| Truyền cả gốc qua link=-1 | Truy cập ngoài mảng; bỏ gốc trong vòng tổng hợp |
| Gọi cộng dồn lại trên mảng đã tổng hợp | Đếm lại những đóng góp cũ |
| Chỉ chấp nhận nút được đánh dấu hậu tố khi tìm đoạn con | Bỏ các đoạn con không phải hậu tố của toàn s |
| Dùng len[v] thay độ dài mẫu khi lấy vị trí bắt đầu | Trả vị trí cho thành viên dài nhất của lớp, khác mẫu đã đọc |
| Dùng int cho tổng số đoạn con | Tổng có thể tăng theo n^2 dù từng len chỉ tăng theo n |

Một lỗi thường bị che bởi ví dụ ngắn là thứ tự truyền số đếm. Các chuỗi không tạo clone có thể khiến ngược ID trông như đang đúng; cần có `abb`, `abbb` và nhiều chuỗi có cấu trúc lặp để kiểm tra tình huống tách lớp.

Vòng extends trong mã dùng int p để biểu diễn giá trị -1 ở ngoài gốc. Không đổi p sang unsigned rồi vẫn giữ kiểm tra p!=-1 mà không thiết kế lại chỉ số sentinel.

Hàm truy vấn dừng ngay khi gặp cạnh -1, trước lần lặp tiếp theo có thể đọc states[-1]. Hợp đồng mẫu không rỗng cũng cần giữ: số đếm ở gốc sau truyền không phải số lần mẫu rỗng theo quy ước N+1 ranh giới.

## 16. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng không phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted từ hệ thống chấm.

### Những ca nhỏ tính được bằng tay

| S | Số đoạn con phân biệt | Một số truy vấn và số lần | Mục đích |
|---|---:|---|---|
| `a` | 1 | a:1, b:0, aa:0 | Chuỗi nhỏ nhất và mẫu dài hơn nguồn |
| `aaaa` | 4 | a:4, aa:3, aaa:2, aaaa:1 | Chồng lấn và cùng một kí tự |
| `abcd` | 10 | b:1, bc:1, ac:0 | Phân biệt đoạn liên tiếp với dãy con |
| `abb` | 5 | b:2, ab:1, bb:1, abb:1 | Clone tách lớp |
| `ababa` | 9 | a:3, b:2, ba:2, aba:2 | Một trạng thái chứa nhiều độ dài |

Với `abb`, các nội dung khác nhau là `a`, `b`, `ab`, `bb`, `abb`. Đừng đếm hai lần `b` trong số nội dung phân biệt, nhưng phải trả 2 ở truy vấn số lần của `b`.

Nên thêm mẫu là cả chuỗi, mẫu chỉ gồm kí tự cuối, mẫu không có kí tự nào trong nguồn, và các mẫu trùng nhau. Hai truy vấn giống nhau phải cho cùng kết quả vì truy vấn không sửa cấu trúc.

### Lời giải tham chiếu bằng liệt kê

Với n nhỏ, liệt kê mọi đoạn [l,r) không rỗng:

1. Tạo nội dung đoạn bằng một cách trực tiếp.
2. Đưa nội dung vào một tập để đếm số nội dung khác nhau.
3. Hoặc tăng tần suất trong một bảng khóa là **chuỗi thật**, không chỉ là một giá trị rolling hash.

Kích thước tập là đáp án tham chiếu cho D. Tần suất của một khóa là số lần xuất hiện theo vị trí và có thể dùng để đối chiếu các truy vấn.

Nếu muốn kiểm tra endpos, thay tần suất bằng tập các chỉ số r-1 cho mỗi nội dung. Nhóm những nội dung có cùng tập kết thúc rồi so chúng với các trạng thái đạt được khi đọc nội dung từ gốc.

Các bước liệt kê có thể tốn bộ nhớ và thời gian lớn, đặc biệt nếu sao chép chuỗi dài; chúng chỉ dành cho chuỗi nhỏ. Chính sự tốn kém này là điều SAM tránh trong lời giải theo giới hạn lớn.

### Đối chiếu ý nghĩa trạng thái, không chỉ đầu ra cuối

Với từng đoạn con nhỏ t, đọc t trong SAM và ghi nút v:

- Đường đi phải tồn tại.
- Độ dài t phải nằm trong [len[link[v]]+1,len[v]].
- Mọi nội dung tới cùng v phải có cùng endpos trong bảng tham chiếu.
- Mỗi độ dài trong khoảng của v phải có đúng một nội dung tương ứng.
- Occ[v] sau cộng dồn phải bằng kích thước endpos tham chiếu.

Ngược lại, các nội dung có cùng endpos phải đi tới cùng một trạng thái. Những kiểm tra này trực tiếp xác nhận điều đang được gom trong SAM, thay vì chỉ thấy một tổng D tình cờ đúng.

Kiểm tra cấu trúc thêm: link của mọi nút khác gốc nằm trong miền chỉ số và có len nhỏ hơn; mọi cạnh chuyển hợp lệ đi tới nút có len lớn hơn; tất cả các nút đều tới được từ gốc. Đây là các điều kiện cần, chưa thay cho phép đối chiếu toàn bộ nội dung.

### Hai đẳng thức hữu ích

Sau khi số lần xuất hiện đã được tính đúng:

\[
\sum_{v\ne root}\bigl(len[v]-len[link[v]]\bigr)=D,
\]

và:

\[
\sum_{v\ne root}
\bigl(len[v]-len[link[v]]\bigr)\,occ[v]
=\frac{n(n+1)}2.
\]

Đẳng thức thứ hai đếm mọi đoạn theo vị trí: mỗi nội dung trong lớp có cùng số lần occ[v], rồi cộng trên tất cả các nội dung phân biệt sẽ thu lại tổng số cặp đầu–cuối.

Với `ababa`, các đóng góp có trọng số là 1*3+2*2+2*2+2*1+2*1=15. D là 9 còn tổng số lần của mọi nội dung là 15, hai đại lượng không bị trộn lẫn.

Dùng kiểu rộng ngay ở phép nhân trọng số, chẳng hạn 1LL*(len[v]-len[link[v]])*occ[v]. Một cài đặt sai vẫn có thể qua một số bất biến, nên cần kết hợp với các ca tham chiếu nhỏ.

### Các biến đổi giúp kiểm tra thêm

- Đổi tên kí tự bằng một ánh xạ một-một giữ nguyên D và các số lần truy vấn nếu đổi cùng ánh xạ cho mẫu.
- Đảo ngược nguồn giữ nguyên số đoạn con phân biệt. Số lần của mẫu p trong s bằng số lần của reverse(p) trong reverse(s).
- Nối thêm một kí tự không làm mất những nội dung đoạn con cũ, nên D không giảm.
- Với mỗi mẫu không rỗng p dài m<=n, số lần không vượt n-m+1; nếu m>n, kết quả phải là 0.
- Với chuỗi toàn một kí tự dài n, D=n và mẫu gồm k kí tự ấy có n-k+1 lần khi 1<=k<=n.

Đổi thứ tự kí tự tùy ý không bảo toàn tập đoạn con. Giữ nguyên tần suất chữ không đủ để hai chuỗi có cùng SAM hoặc cùng kết quả truy vấn.

### Kiểm tra giới hạn và đọc phản hồi

Chuỗi dài toàn một kí tự tạo nhiều lần xuất hiện chồng lấn nhưng không buộc liệt kê vị trí trong lời giải này. Chuỗi trên bảng chữ nhỏ với nhiều kiểu lặp giúp xuất hiện nhiều clone. Chuỗi có nhiều kí tự khác nhau kiểm tra các nhánh và cạnh thiếu.

Đo cả số trạng thái lẫn dung lượng vector, không chỉ n. Một chương trình lưu danh sách endpos tường minh ở mọi nút có thể hết bộ nhớ dù số trạng thái vẫn tuyến tính.

Nếu bị Wrong Answer, giữ lại một chuỗi nguồn nhỏ và một mẫu có thể tính tay, rồi kiểm tra đường đi, khoảng độ dài và số đếm trước–sau truyền. Nếu D đúng mà số lần sai, ưu tiên kiểm tra dấu 1 của cur, dấu 0 của clone và thứ tự len. Nếu bị lỗi thực thi, kiểm tra chỉ số -1, bảng mã kí tự và tham chiếu qua lần vector cấp phát lại.

Nếu bị Time Limit Exceeded, xem có dựng lại SAM cho từng mẫu, tạo tất cả đoạn con hay sao chép các tập vị trí không cần thiết. Nếu bị Memory Limit Exceeded, tính lại kích thước State, vùng reserve, mảng tạm và mọi thông tin bổ sung ngoài các cạnh.

## 17. Câu hỏi tự kiểm tra

1. **Một trạng thái SAM có luôn đại diện một chuỗi không?** Không. Nó gom những đoạn con có cùng endpos, với một khoảng độ dài liên tiếp.
2. **Len[v] là độ dài gì?** Độ dài lớn nhất trong lớp, không nhất thiết là độ dài mẫu vừa đọc tới v.
3. **Biên dưới của lớp lấy thế nào?** Minlen(v)=len[link[v]]+1 với v khác gốc.
4. **Suffix link có bỏ đúng một kí tự không?** Không nhất thiết; nó đi tới lớp hậu tố ngắn hơn khác lớp hiện tại.
5. **Vì sao `b` và `ab` có thể chung nút trong `ababa`?** Chúng cùng kết thúc tại các vị trí 1 và 3.
6. **Vì sao thêm b vào `ab` có thể cần clone?** Endpos của `b` nhận thêm vị trí 2 còn `ab` không nhận, nên lớp cũ phải tách.
7. **Tại sao clone có dấu xuất hiện ban đầu bằng 0?** Nó không tạo thêm một vị trí trong chuỗi nguồn; dấu mới thuộc cur của lần mở rộng.
8. **Vì sao không truyền số đếm theo ngược ID nút?** Clone có thể được tạo muộn nhưng có len nhỏ, làm thứ tự ID khác thứ tự phụ thuộc của suffix link.
9. **Muốn kiểm tra đoạn con có cần nút cuối là hậu tố toàn chuỗi không?** Không. Có đường đi từ gốc là đủ cho mọi đoạn con.
10. **Số trạng thái tuyến tính có làm số đoạn con phân biệt tuyến tính không?** Không. Mỗi trạng thái có thể chứa nhiều độ dài; tổng nội dung có thể tăng theo n^2.
11. **Occ[v] có cho số lần không chồng lấn không?** Không. Nó đếm mọi vị trí kết thúc, kể cả chồng lấn.
12. **Vì sao dùng long long cho D?** Tổng số nội dung khác nhau có thể tới n(n+1)/2, vượt int dù len và chỉ số nút vẫn vừa int.

Khi đọc hoặc trình bày một lời giải bằng suffix automaton, hãy xác định rõ mỗi trạng thái gom những nội dung nào, độ dài thực tế đang xét nằm ở đâu trong khoảng của lớp và dữ liệu bổ sung đang đếm nội dung hay vị trí. Những phân biệt đó giúp nối mã xây dựng với tính đúng và giới hạn của truy vấn.