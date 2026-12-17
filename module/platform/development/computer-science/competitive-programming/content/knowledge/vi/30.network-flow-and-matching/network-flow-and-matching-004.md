# Sử dụng min cut để mô hình hóa lựa chọn với chi phí

Nhiều bài toán yêu cầu chia các đối tượng vào hai nhóm. Mỗi đối tượng có một chi phí riêng nếu vào nhóm này hoặc nhóm kia; một số cặp còn bị phạt khi lựa chọn của chúng không tương thích.

Nếu xét mọi cách chia, có 2^n phương án. Nhưng với một số dạng chi phí, mỗi quyết định và mỗi khoản phạt có thể được biểu diễn bằng một cạnh của mạng luồng. Một lát cắt nhỏ nhất khi đó chính là một cách lựa chọn có tổng chi phí nhỏ nhất.

Điểm quan trọng không nằm ở việc gọi một mẫu Dinic. Ta cần quy ước rõ hai phía lát cắt có nghĩa gì, xác định khi nào một cạnh bị tính tiền và chứng minh rằng dung lượng lát cắt bằng đúng chi phí phương án, có thể cộng thêm một hằng số đã biết.

## 1. Bắt đầu từ lựa chọn nhị phân

Giả sử mỗi đối tượng i chọn một nhãn:

~~~text
x[i] thuộc {0,1}
~~~

Các câu chuyện có thể là:

- Phân công công việc sang máy A hoặc máy B.
- Giữ một đối tượng ở cấu hình cũ hoặc chuyển sang cấu hình mới.
- Chọn hoặc không chọn một dự án.
- Xóa đỉnh ở phía trái hoặc phía phải để phủ các quan hệ.
- Chia các ô thành hai loại với chi phí khác nhau và phí biên giữa các ô.

Cần viết hàm chi phí cụ thể trước khi dựng mạng. “Chia hai nhóm” chưa đủ để khẳng định min cut áp dụng.

### 1.1. Những hạng chi phí cơ bản

Một dạng thường gặp:

~~~text
cost(x)
= tổng cost_i(x[i])
  + tổng các khoản phạt phụ thuộc một cặp nhãn
~~~

Trong đó:

- cost_i(0) và cost_i(1) là chi phí riêng của đối tượng i.
- Khoản phạt cặp có thể phát sinh khi hai nhãn khác nhau.
- Hoặc khoản phạt có hướng, chỉ phát sinh khi x[u]=0 và x[v]=1.

Các khoản được cộng đúng một lần theo quyết định. Nếu đề có giảm giá theo gói, giới hạn số đối tượng hoặc các tương tác nhiều đỉnh, cần xét riêng chứ không tự gán từng khoản vào một cạnh.

### 1.2. Hai nhóm không nhất thiết liên thông

Một lát cắt là một phép chia tập đỉnh thành hai phía. Nó không yêu cầu các đỉnh trong mỗi phía tạo thành một vùng liên thông trong đồ thị ban đầu.

Nếu đề còn buộc mỗi nhóm liên thông, mạng biểu diễn chi phí cơ bản chưa mã hóa điều kiện đó. Min cut không tự cung cấp tính liên thông của hai nhóm lựa chọn.

Tương tự, nó không tự bảo đảm hai nhóm có cùng số lượng hoặc mỗi nhóm không vượt một hạn mức.

### 1.3. Cạnh là khoản chi phí, không luôn là đường vận chuyển thật

Trong mô hình hóa lựa chọn, các đỉnh có thể đại diện quyết định, còn cạnh dung lượng biểu diễn tiền phải trả khi hai phía không tương thích.

Không cần có ý nghĩa “chuyển hàng” cho mỗi đơn vị luồng. Ta dùng định lý luồng cực đại–lát cắt nhỏ nhất để tìm giá trị lát cắt, rồi đọc quyết định từ phân hoạch.

Vì vậy cần giải thích đúng ý nghĩa **cạnh bị cắt**, thay vì cố gán một câu chuyện luồng cho mọi cạnh của mạng phụ trợ.

## 2. Lát cắt s–t và quy ước nhãn

Mạng có hướng có hai đỉnh đặc biệt:

- s là nguồn.
- t là đích.

Một lát cắt (S,T) là phân hoạch tất cả đỉnh sao cho:

~~~text
s thuộc S
t thuộc T
S giao T rỗng
S hợp T là toàn bộ đỉnh
~~~

Dung lượng lát cắt là:

~~~text
cut(S,T)
= tổng capacity(u,v) của các cạnh u->v
  với u thuộc S, v thuộc T
~~~

Chỉ cạnh đi **từ S sang T** được tính. Cạnh đi từ T sang S không đóng góp dung lượng lát cắt. Định nghĩa và định lý max-flow min-cut được trình bày trong [USACO Guide — Minimum Cut](https://usaco.guide/adv/min-cut).

### 2.1. Giữ một quy ước trong toàn bài

Ta chọn:

~~~text
đỉnh i ở phía S của nguồn -> x[i] = 0
đỉnh i ở phía T của đích  -> x[i] = 1
~~~

Theo đó s có nhãn cố định 0, t có nhãn cố định 1.

Có thể dùng quy ước ngược lại, nhưng mọi cạnh chi phí và chiều ràng buộc phải đổi tương ứng. Không chép một mô hình từ tài liệu dùng “chọn = phía nguồn” rồi đọc kết quả theo “chọn = nhãn 1” mà không đối chiếu.

### 2.2. Bảng chân trị của một cạnh có hướng

Thêm cạnh u→v dung lượng p>=0.

| x[u] | x[v] | Phía của u,v | Cạnh có tính vào cut không? | Chi phí |
|---:|---:|---|---|---:|
| 0 | 0 | S,S | Không | 0 |
| 0 | 1 | S,T | Có | p |
| 1 | 0 | T,S | Không | 0 |
| 1 | 1 | T,T | Không | 0 |

Một cạnh có hướng biểu diễn chính xác:

~~~text
p * [x[u]=0 và x[v]=1]
~~~

Ký hiệu [điều kiện] bằng 1 nếu điều kiện đúng, ngược lại bằng 0.

Đây là bảng cơ sở để suy các mô hình khác. Nếu không chắc chiều một cạnh, thử bốn hàng của bảng thay vì nhớ theo tên nhóm.

### 2.3. Nguồn hoặc đích tham gia như nhãn cố định

Vì s luôn ở S:

~~~text
cạnh s->i tính phí khi i ở T, tức x[i]=1
~~~

Vì t luôn ở T:

~~~text
cạnh i->t tính phí khi i ở S, tức x[i]=0
~~~

Những quan hệ này quyết định vị trí hai chi phí riêng.

## 3. Chi phí của từng lựa chọn

Đối tượng i có:

~~~text
c0[i] nếu chọn nhãn 0
c1[i] nếu chọn nhãn 1
~~~

Giả sử trước hết cả hai không âm. Thêm:

~~~text
s -> i, dung lượng c1[i]
i -> t, dung lượng c0[i]
~~~

### 3.1. Vì sao thứ tự trông như bị đảo?

Nếu i nằm phía nguồn, x[i]=0:

- s→i nằm hoàn toàn trong S, không bị cắt.
- i→t đi S→T, bị cắt và trả c0[i].

Nếu i nằm phía đích, x[i]=1:

- s→i bị cắt, trả c1[i].
- i→t nằm hoàn toàn trong T, không bị cắt.

Vậy chi phí riêng đúng bằng c_{x[i]}[i].

Cạnh từ nguồn mang chi phí **đưa đối tượng sang phía đích**, không phải chi phí để nó ở phía nguồn.

### 3.2. Một đối tượng là ca kiểm tra tối thiểu

Cho c0=2,c1=7. Mạng:

~~~text
s --7--> i --2--> t
~~~

Lát cắt rẻ hơn đặt i trong S, trả 2. Đọc ra nhãn 0.

Nếu code in nhãn 1 hoặc dựng s→i=2, i→t=7, đã đảo ý nghĩa chi phí hoặc cách đọc phía.

Không cần một mạng lớn để kiểm tra lỗi này.

### 3.3. Chi phí âm được chuyển thành một hằng số

Dung lượng cạnh phải không âm. Nếu c0 hoặc c1 âm, không thêm một cạnh dung lượng âm.

Đặt:

~~~text
base_i = min(c0[i], c1[i])
new0[i] = c0[i] - base_i
new1[i] = c1[i] - base_i
~~~

Hai chi phí mới không âm, và:

~~~text
c_{x[i]}[i] = base_i + new_{x[i]}[i]
~~~

Cộng base_i vào một hằng số toàn cục BASE, rồi dựng cạnh từ new0,new1.

Cuối cùng:

~~~text
chi phí tối ưu gốc = BASE + giá trị min cut
~~~

Ví dụ c0=−3,c1=4:

~~~text
base=-3
new0=0
new1=7
~~~

Min cut cho phần biến đổi bằng 0 và nhãn 0, tổng gốc là −3.

Đây là đổi chi phí bằng một hằng số không phụ thuộc phương án. Không phải mọi hạng tương tác âm đều sửa được bằng việc thay nó thành 0.

## 4. Phạt hai đối tượng khác nhãn

Giả sử cặp u,v phải trả p>=0 nếu khác nhãn, không trả nếu cùng nhãn:

~~~text
pairCost(u,v) = p * [x[u] khác x[v]]
~~~

Thêm hai cạnh **gốc**:

~~~text
u -> v dung lượng p
v -> u dung lượng p
~~~

### 4.1. Mỗi cách tách chỉ trả một lần p

| x[u] | x[v] | Cạnh bị tính | Tổng |
|---:|---:|---|---:|
| 0 | 0 | Không có | 0 |
| 0 | 1 | u→v | p |
| 1 | 0 | v→u | p |
| 1 | 1 | Không có | 0 |

Không phải 2p khi khác nhãn. Chỉ một trong hai hướng đi S→T; hướng còn lại đi T→S không được tính.

Nếu thư viện có hàm thêm cạnh vô hướng, phải biết nó tạo hai cạnh gốc dung lượng p hay một cạnh gốc và một cạnh dư ban đầu bằng 0. Hai cách không cùng ý nghĩa mô hình.

### 4.2. Cạnh ngược dư không phải cạnh phạt ngược

Một lần addDirected(u,v,p) trong max flow thường thêm:

- Cạnh gốc u→v dung lượng p.
- Cạnh dư ngược v→u dung lượng ban đầu 0.

Cạnh dư phục vụ khả năng hoàn tác luồng đã đẩy. Nó không biểu diễn khoản phạt khi x[v]=0,x[u]=1 ở mô hình ban đầu.

Để phạt khác nhãn cả hai chiều, gọi addDirected hai lần, một lần mỗi hướng. Mỗi lần có cặp dư riêng.

Mạng cài đặt khi đó có bốn bản ghi cạnh: hai cạnh gốc và hai cạnh dư.

### 4.3. Không cần đồ thị tương tác là cây hoặc hai phía

Dạng chi phí riêng cộng phí khác nhãn không âm có thể áp dụng cho một đồ thị tương tác vô hướng tổng quát, có chu trình.

Không cần nó là cây vì min cut xử lý các quyết định toàn cục trên mạng. Cũng không cần nó hai phía cho dạng chi phí này.

Điều kiện hai phía sẽ xuất hiện ở một mô hình khác như phủ đỉnh tối thiểu, không phải điều kiện chung của mọi mô hình min cut.

## 5. Ví dụ chia ba công việc vào hai cấu hình

Có ba công việc A,B,C. Chọn cấu hình 0 hoặc 1. Chi phí riêng:

| Công việc | Chọn 0 | Chọn 1 |
|---|---:|---:|
| A | 1 | 6 |
| B | 5 | 1 |
| C | 4 | 1 |

Có thêm:

- A và B khác cấu hình: trả 4.
- B và C khác cấu hình: trả 3.
- Không có phí giữa A và C.

Chi phí mọi phương án:

| x[A]x[B]x[C] | Chi phí riêng | Phí tương tác | Tổng |
|---|---:|---:|---:|
| 000 | 10 | 0 | 10 |
| 001 | 7 | 3 | 10 |
| 010 | 6 | 7 | 13 |
| 011 | 3 | 4 | 7 |
| 100 | 15 | 4 | 19 |
| 101 | 12 | 7 | 19 |
| 110 | 11 | 3 | 14 |
| 111 | 8 | 0 | 8 |

Tối ưu là 011, tổng 7.

### 5.1. Vì sao không chọn rẻ nhất từng công việc?

Chọn riêng lẻ cho A=0,B=1,C=1 có chi phí riêng 3 và phí thêm 4, tổng 7. Trong ví dụ này, lựa chọn riêng lẻ tình cờ vẫn là tối ưu.

Nhưng tăng phí A–B từ 4 thành 10:

~~~text
011 có tổng 3+10=13
111 có tổng 8
~~~

Khi đó phải xét việc đổi A sang cấu hình 1 để tiết kiệm khoản tương tác. Min cut tìm lựa chọn toàn cục, không chốt độc lập từng đỉnh trước rồi mới cộng phí.

### 5.2. Dựng mạng của ví dụ ban đầu

Chi phí riêng:

~~~text
s->A: 6       A->t: 1
s->B: 1       B->t: 5
s->C: 1       C->t: 4
~~~

Phí khác nhãn:

~~~text
A->B: 4       B->A: 4
B->C: 3       C->B: 3
~~~

Lát cắt ứng với 011:

~~~text
S = {s,A}
T = {B,C,t}
~~~

Các cạnh gốc đi S→T:

~~~text
A->t: 1
s->B: 1
s->C: 1
A->B: 4
tổng = 7
~~~

B→A không được tính vì đi từ T về S. B và C cùng T nên không có phí B–C.

### 5.3. Đọc kết quả thành quyết định

Nếu tìm được phía nguồn S gồm s và A, ta in:

~~~text
A: 0
B: 1
C: 1
~~~

Giá trị max flow bằng 7 cho biết chi phí lát cắt tối thiểu, nhưng chỉ một số 7 chưa cho biết công việc nào chọn cấu hình nào.

Cần đọc phân hoạch từ mạng dư sau khi max flow đã hoàn tất.

## 6. Vì sao giải min cut cho đúng bài lựa chọn?

Cần chứng minh hai chiều.

### 6.1. Từ một cách gán nhãn sang lát cắt

Với một bộ nhãn x bất kỳ:

- Đưa mọi i có x[i]=0 sang S, cùng s.
- Đưa mọi i có x[i]=1 sang T, cùng t.

Đó là một lát cắt hợp lệ.

Mỗi cặp cạnh riêng tính đúng chi phí của nhãn tại i. Mỗi cặp cạnh tương tác tính đúng p khi hai nhãn khác nhau. Cộng lại:

~~~text
cutCapacity = cost(x)
~~~

Nếu đã tách hằng số, công thức là cost(x)=BASE+cutCapacity.

### 6.2. Từ một lát cắt sang cách gán nhãn

Với mọi lát cắt (S,T), gán nhãn theo phía. Mỗi cạnh bị tính có đúng ý nghĩa như các bảng chân trị đã nêu.

Vì không có điều kiện khác ngoài hai nhãn trong mô hình hiện tại, mọi cách gán lấy từ lát cắt đều là một phương án hợp lệ. Chi phí giữ nguyên.

Hai tập phương án tương ứng và có cùng mục tiêu, nên tối ưu của lát cắt bằng tối ưu của bài.

### 6.3. Khi có ràng buộc cứng, cần thêm bước chứng minh

Nếu một số nhãn hoặc cặp nhãn bị cấm, không phải mọi lát cắt đều được chấp nhận. Ta sẽ dùng cạnh dung lượng đủ lớn để loại chúng, và phải chứng minh giá trị đó lớn hơn chi phí của một phương án hợp lệ đã biết.

Không gọi một số bất kỳ là INF rồi mặc định thuật toán không bao giờ cắt nó.

### 6.4. Định lý max-flow min-cut là bước giải mạng

Với các dung lượng không âm, giá trị luồng cực đại bằng dung lượng lát cắt s–t nhỏ nhất. Có thể dùng Dinic hoặc một thuật toán max flow phù hợp để tính.

Lập luận về mạng dư và việc lấy các đỉnh còn tới được từ s được trình bày trong [CP-Algorithms — Max Flow và Min Cut](https://cp-algorithms.com/graph/edmonds_karp.html).

Định lý không tự chứng minh mạng vừa dựng biểu diễn đúng chi phí. Phần tương ứng hai chiều ở trên là trách nhiệm của mô hình hóa.

## 7. Phạt có hướng và quan hệ kéo theo

Một cạnh u→v dung lượng p chỉ phạt trường hợp:

~~~text
x[u]=0, x[v]=1
~~~

Nó không phạt trường hợp ngược lại.

Đây có thể là chi phí khi chuyển từ một quy trình ở cấu hình 0 sang một quy trình ở cấu hình 1, hoặc một khoản vi phạm mềm của quan hệ kéo theo.

### 7.1. Hai khoản phạt bất đối xứng

Nếu đề quy định:

~~~text
x[u]=0, x[v]=1: trả p
x[u]=1, x[v]=0: trả q
cùng nhãn: trả 0
~~~

thêm:

~~~text
u->v dung lượng p
v->u dung lượng q
~~~

p và q không cần bằng nhau, nhưng đều phải không âm.

Không thay bằng một cạnh vô hướng dung lượng p+q. Khi hai đỉnh bị tách, bài chỉ trả khoản tương ứng hướng nhãn, không trả cả hai.

### 7.2. Nếu nhãn 0 nghĩa là được chọn

Quan hệ:

~~~text
chọn u -> phải chọn v
~~~

cấm đúng x[u]=0,x[v]=1. Thêm cạnh:

~~~text
u->v dung lượng INF
~~~

Một lát cắt hữu hạn đủ rẻ không được phép đặt u trong S nhưng v trong T.

Chiều cạnh đi từ đối tượng làm phát sinh nghĩa vụ sang đối tượng bắt buộc đi cùng, dưới quy ước “được chọn = phía nguồn”.

### 7.3. Nếu nhãn 1 nghĩa là được chọn

Cũng quan hệ “chọn u thì phải chọn v”, nhưng lúc này cấm:

~~~text
x[u]=1, x[v]=0
~~~

Đó là cạnh:

~~~text
v->u dung lượng INF
~~~

Không có một chiều “cạnh tiên quyết” đúng mà không cần biết quy ước phía.

Một cách kiểm tra dễ nhớ là đưa đúng bộ nhãn bị cấm vào hai đầu, rồi xem cạnh có đi S→T không.

### 7.4. Ràng buộc cùng nhãn và nhãn cố định

Dưới quy ước S=0,T=1:

| Ràng buộc | Cạnh dung lượng INF cần thêm |
|---|---|
| Buộc i=0 | s→i |
| Buộc i=1 | i→t |
| Cấm (u=0,v=1) | u→v |
| Cấm (u=1,v=0) | v→u |
| Buộc u và v cùng nhãn | u→v và v→u |

Hai cạnh buộc cùng nhãn chặn cả hai cách tách.

Một cạnh buộc i=0 không thay thế chi phí riêng của i; nó bổ sung ràng buộc. Nếu cần giữ tổng tiền đúng, vẫn tính chi phí lựa chọn 0 như đề mô tả, hoặc đưa nó vào hằng số sau khi đã cố định nhãn.

### 7.5. Chu trình quan hệ không làm max flow mất hiệu lực

Nếu các quan hệ bắt buộc có chu trình u→v→w→u theo ý nghĩa chọn=phía nguồn, chọn một đỉnh trong chu trình sẽ buộc chọn cả nhóm.

Mạng vẫn xử lý được. Nó không cần đồ thị tiên quyết là cây hoặc DAG.

Có thể co thành phần liên thông mạnh để giảm số đỉnh trong một số bài, nhưng đó là tối ưu tùy cấu trúc, không phải điều kiện để mô hình closure cơ bản tồn tại.

## 8. Chọn INF bằng một cận hữu hạn

INF trong code là một số nguyên hữu hạn. Cần bảo đảm cắt nó không bao giờ tốt hơn một phương án hợp lệ.

### 8.1. Dùng một cận trên B của phương án hợp lệ

Nếu đã biết có một cách gán thỏa mọi ràng buộc cứng, với tổng chi phí không âm của phần mạng không quá B, chọn:

~~~text
INF > B
~~~

Khi đó mọi lát cắt vi phạm ít nhất một ràng buộc cứng có dung lượng >=INF, lớn hơn một lát cắt hợp lệ đã biết.

Do đó lát cắt tối thiểu không vi phạm ràng buộc cứng.

Nếu các chi phí riêng đã được chuẩn hóa bằng hằng số, B cần tính cho **phần dung lượng không âm sau biến đổi**, không trộn với tổng gốc có thể âm.

### 8.2. Tổng mọi dung lượng hữu hạn là một cận đơn giản

Gọi C là tổng dung lượng của tất cả cạnh gốc hữu hạn trong mạng, không tính cạnh INF và không tính bản ghi dư.

Nếu tồn tại một lát cắt không cắt cạnh INF, dung lượng của nó không vượt C. Có thể chọn:

~~~text
INF = C + 1
~~~

Đây thường là cách dễ chứng minh, dù có thể lớn hơn mức cần thiết.

Với phí khác nhãn p được dựng bằng hai cạnh gốc p, tổng C đếm cả hai. Một lát cắt chỉ tính nhiều nhất một trong hai cạnh này, nên C vẫn là cận trên an toàn.

### 8.3. Không chọn INF bằng thói quen

Ví dụ có một đối tượng:

~~~text
c0 = 2000000000
c1 = 0
ràng buộc bắt buộc x=0
~~~

Nếu thêm s→i chỉ có INF=1000000000:

- Chọn 0, thỏa ràng buộc: cut 2000000000.
- Chọn 1, vi phạm: cut 1000000000.

Min cut sẽ chọn vi phạm vì INF chưa đủ lớn.

Không thể sửa bằng việc sau đó đọc nhãn theo cách khác; mô hình đang cho phép mua quyền vi phạm rẻ hơn phương án hợp lệ.

### 8.4. Không dùng giá trị lớn nhất của kiểu số làm mọi INF

Một số cực lớn có thể gây tràn khi:

- Cộng nhiều dung lượng.
- Cộng tổng luồng qua nhiều lần đẩy.
- Tính cận C+1.
- Thực hiện các biến đổi chi phí hoặc cập nhật cạnh dư.

Chọn một cận đủ lớn nhưng nằm an toàn trong kiểu số, rồi ước lượng cả tổng tối đa. Nếu không vừa, cần đổi kiểu hoặc phân tích một cận chặt hơn, không dùng phép tràn như một kiểu vô cực.

### 8.5. Phát hiện ràng buộc mâu thuẫn

Nếu không có bất kỳ cách gán thỏa mọi ràng buộc cứng, mỗi cut sẽ cắt ít nhất một cạnh INF.

Mạng hữu hạn vẫn trả một số. Số đó không biến một phương án vi phạm thành hợp lệ.

Có thể:

- Kiểm tra trước tính khả thi của các ràng buộc nếu cấu trúc cho phép.
- Hoặc với INF=C+1, xét kết quả có >=INF không.
- Sau khi đọc nhãn, kiểm tra lại các ràng buộc cứng để trả trạng thái theo đề.

Trong mô hình chỉ có cạnh phạt hữu hạn của chương trình chính phía sau, không có ràng buộc cứng và mọi nhãn đều hợp lệ.

## 9. Từ tối đa hóa lợi ích sang min cut: lựa chọn đóng

Xét các dự án i có lợi ích ròng profit[i], có thể âm. Nếu chọn u thì bắt buộc chọn v ở một số quan hệ.

Cần chọn một tập có tổng lợi ích lớn nhất và thỏa mọi quan hệ kéo theo. Cho phép không chọn dự án nào.

Quy ước trong phần này:

~~~text
được chọn = phía nguồn S = nhãn 0
không chọn = phía đích T = nhãn 1
~~~

### 9.1. Dựng lợi ích dương và âm

Với profit[i]>0, thêm:

~~~text
s->i dung lượng profit[i]
~~~

Cạnh bị cắt khi không chọn i, biểu diễn lợi ích dương bị bỏ lỡ.

Với profit[i]<0, thêm:

~~~text
i->t dung lượng -profit[i]
~~~

Cạnh bị cắt khi chọn i, biểu diễn chi phí phải gánh.

Với mỗi quan hệ chọn u buộc chọn v, thêm u→v dung lượng INF.

### 9.2. Hàm mục tiêu khác một hằng số

Gọi:

~~~text
P = tổng các profit[i] dương
~~~

Với một tập chọn hợp lệ A, cut tính:

~~~text
lợi ích dương của các dự án không chọn
+ trị tuyệt đối lợi ích âm của các dự án được chọn
~~~

Do đó:

~~~text
cut = P - tổng profit[i] trong A

lợi ích tối đa = P - minCut
~~~

Đây là phép đổi từ tối đa hóa sang tối thiểu hóa thông qua một hằng số, không đưa dung lượng âm vào mạng.

### 9.3. Ví dụ bốn dự án

~~~text
A: +8
B: +6
C: -5
D: -4

A cần C
B cần C và D
~~~

Các tập đáng xét:

| Tập chọn | Lợi ích |
|---|---:|
| Rỗng | 0 |
| {A,C} | 3 |
| {B,C,D} | −3 |
| {A,B,C,D} | 5 |

Tối ưu chọn cả bốn, lợi ích 5.

P=14. Mạng có:

~~~text
s->A: 8
s->B: 6
C->t: 5
D->t: 4

A->C: INF
B->C: INF
B->D: INF
~~~

Cut ứng với chọn cả bốn trả 5+4=9, nên lợi ích 14−9=5.

Một chi phí âm tại C có thể cần được chấp nhận để mở quyền chọn các dự án dương. Chọn riêng mọi dự án dương mà bỏ C,D không thỏa mô hình.

### 9.4. Không tự thêm ràng buộc chọn đúng K dự án

Mạng closure cơ bản không hạn chế số dự án. Tập tối ưu có thể rỗng hoặc gồm tất cả.

Nếu đề yêu cầu đúng K, việc dựng lợi ích và quan hệ như trên chưa đủ. Điều kiện cardinality có thể làm bài khác hẳn; không sửa bằng cách lấy K dự án đầu trong phía nguồn.

Thêm một khoản phạt tuyến tính cho mỗi dự án được chọn chỉ thay mục tiêu theo số lượng, không tự bảo đảm đạt đúng một K bất kỳ.

## 10. Phủ đỉnh chi phí nhỏ nhất trên đồ thị hai phía

Cho đồ thị hai phía L và R, mỗi đỉnh có chi phí chọn không âm. Cần chọn một tập đỉnh sao cho mỗi cạnh có ít nhất một đầu được chọn, tổng chi phí nhỏ nhất.

Dựng:

~~~text
s->u, dung lượng cost[u], với u thuộc L
v->t, dung lượng cost[v], với v thuộc R
u->v, dung lượng INF, với mọi cạnh u-v của đồ thị gốc
~~~

### 10.1. Phía của một đỉnh được chọn khác nhau giữa L và R

Dưới quy ước S=0,T=1:

~~~text
u thuộc L được chọn khi u ở T
v thuộc R được chọn khi v ở S
~~~

Đó là vì:

- Cắt s→u trả tiền chọn đỉnh trái u.
- Cắt v→t trả tiền chọn đỉnh phải v.

Không đọc mọi đỉnh phía nguồn là “được chọn” trong mô hình này. Các đỉnh ở hai phía đồ thị gốc có cách giải mã khác nhau.

### 10.2. Cạnh INF chặn đúng trường hợp chưa phủ

Với một cạnh gốc u∈L,v∈R:

- u không được chọn nghĩa u ở S.
- v không được chọn nghĩa v ở T.

Cả hai không chọn làm cạnh u→v đi S→T và cắt INF. Vì vậy mọi cut hợp lệ phải chọn ít nhất một đầu.

Chi phí hữu hạn của cut đúng bằng tổng chi phí những đỉnh được chọn. Từ một phủ đỉnh có thể tạo cut tương ứng theo cùng quy tắc, nên hai chiều khớp.

Nếu mọi chi phí bằng 1, min cut cho kích thước phủ đỉnh nhỏ nhất. Nhưng ở bản có trọng số, không dùng số cạnh matching không trọng số làm tổng tiền.

### 10.3. Vì sao nhấn mạnh hai phía?

Cách dựng dùng một hướng L→R và cách giải mã khác nhau ở L,R. Với đồ thị tổng quát có chu trình lẻ, không thể mặc định chia thành hai phía theo nhãn chẵn/lẻ.

Phủ đỉnh tổng quát không được giải bằng cách cứ đặt mọi cạnh vào mạng này mà không có phân hoạch hợp lệ.

Ngược lại, mô hình phạt khác nhãn ở phần 4 không cần hai phía. Không lấy điều kiện của một ứng dụng áp cho mọi min cut.

### 10.4. Ví dụ chọn một đầu hay hai đầu

L={A,B}, R={X}. Chi phí:

~~~text
A: 4
B: 3
X: 5
cạnh A-X và B-X
~~~

Hai lựa chọn:

- Chọn X, tiền 5.
- Chọn cả A,B, tiền 7.

Min cut chọn X. Cắt X→t giá 5, đặt A,B,X cùng S không cắt hai cạnh INF.

Nếu chi phí X tăng thành 10, cut có thể đặt A,B,X cùng T, cắt s→A và s→B tổng 7, tương ứng chọn hai đỉnh trái.

## 11. Chi phí cặp tổng quát và điều kiện biểu diễn

Không phải mọi bảng chi phí nhị phân đều là một khoản phạt cut.

Xét một hạng E(x[u],x[v]):

| | x[v]=0 | x[v]=1 |
|---|---:|---:|
| x[u]=0 | A | B |
| x[u]=1 | C | D |

Với cách biểu diễn bằng cut có dung lượng không âm, điều kiện quan trọng cho hạng cặp là:

~~~text
A + D <= B + C
~~~

Đây thường được gọi là điều kiện submodular của hạng nhị phân hai biến. Khả năng tối thiểu hóa các năng lượng nhị phân bằng graph cut được phân tích trong [Kolmogorov và Zabih — What Energy Functions Can Be Minimized via Graph Cuts?](https://www.cs.cornell.edu/~rdz/Papers/KZ-PAMI04.pdf).

### 11.1. Một phép phân rã kiểm tra được bằng bốn hàng

Đặt:

~~~text
alpha = C - A
beta  = D - C
p     = B + C - A - D
~~~

Khi điều kiện trên đúng, p>=0. Ta có:

~~~text
E(xu,xv)
= A + alpha*xu + beta*xv + p*[xu=0 và xv=1]
~~~

Kiểm tra:

| xu,xv | Giá trị biểu thức |
|---|---|
| 0,0 | A |
| 0,1 | A+beta+p = B |
| 1,0 | A+alpha = C |
| 1,1 | A+alpha+beta = D |

Vậy có thể:

1. Cộng A vào BASE.
2. Cộng alpha vào chi phí nhãn 1 của u.
3. Cộng beta vào chi phí nhãn 1 của v.
4. Thêm cạnh u→v dung lượng p.

alpha hoặc beta có thể âm. Sau khi cộng tất cả các hạng riêng tại mỗi đỉnh, chuẩn hóa c0,c1 bằng cách trừ min như phần 3. Không tạo cạnh âm cho alpha hoặc beta.

### 11.2. Ví dụ phân rã

~~~text
A=2, B=7, C=4, D=3
~~~

Ta có:

~~~text
alpha=2
beta=-1
p=6
BASE += 2
~~~

Hạng được viết:

~~~text
2 + 2*xu - xv + 6*[xu=0,xv=1]
~~~

Chi phí riêng bổ sung của v là (0,−1). Chuẩn hóa nó:

~~~text
BASE += -1
new cost v: nhãn 0 giá 1, nhãn 1 giá 0
~~~

Tổng hằng số của riêng hạng này thành 1. Cạnh u→v có dung lượng 6, hai chi phí riêng mới đều không âm. Bốn cách gán vẫn cho đúng 2,7,4,3 khi cộng BASE.

### 11.3. Phạt khác nhãn thỏa điều kiện

Bảng:

~~~text
A=0, B=p, C=p, D=0
~~~

với p>=0 có A+D=0<=2p. Mô hình hai cạnh p ở phần 4 là một cách biểu diễn trực tiếp và dễ hiểu.

Phép phân rã một cạnh có hướng cùng các hạng riêng cũng có thể cho một mạng tương đương, nhưng không cần dùng nó nếu mô hình đơn giản đã rõ.

### 11.4. Muốn hai đỉnh khác nhãn có thể không thỏa

Nếu trả p>0 khi cùng nhãn, trả 0 khi khác nhãn:

~~~text
A=p, B=0, C=0, D=p
~~~

thì A+D=2p>B+C=0. Không thể biểu diễn nguyên hạng này bằng cách thêm một cạnh dung lượng âm.

Nếu đồ thị quan hệ có cấu trúc đặc biệt, đôi khi đổi ý nghĩa nhãn ở một tập đỉnh làm các hạng trở về dạng phù hợp. Ví dụ một đồ thị hai phía có thể đổi nhãn toàn bộ phía R.

Nhưng không có quyền đổi nhãn tùy một cạnh riêng nếu nó làm những hạng khác dùng cùng biến bị mâu thuẫn. Phép biến đổi phải nhất quán trên toàn bài.

### 11.5. Không suy mọi bài có hai lựa chọn là min cut

Nếu không thể tách mục tiêu thành các hạng biểu diễn được, hoặc còn ràng buộc toàn cục chưa mã hóa, cần một hướng khác hoặc một phép biến đổi được chứng minh.

Mạng max flow chạy được không phải bằng chứng rằng mô hình đã đúng. Bảng bốn trường hợp là một công cụ kiểm tra rất mạnh trước khi viết thuật toán mạng.

## 12. Lấy phương án từ mạng dư sau max flow

Sau khi đã tính luồng cực đại, duyệt từ s trên **mạng dư**, chỉ đi qua cạnh có dung lượng dư dương.

Gọi reachable là tập đỉnh tới được:

~~~text
S = reachable
T = các đỉnh còn lại
~~~

Nếu max flow đã hoàn tất, t không nằm trong reachable. Phân hoạch này là một min cut.

Với quy ước của bài:

~~~text
reachable[i] = true  -> x[i]=0
reachable[i] = false -> x[i]=1
~~~

### 12.1. Vì sao phải là mạng dư?

Các cạnh gốc bị bão hòa có dung lượng dư theo chiều thuận bằng 0, nên không còn cho phép đi qua theo chiều đó.

Các cạnh dư ngược có thể có dung lượng dương do luồng đã gửi, nên cần được xét. Chúng cho biết có thể hoàn tác và điều chỉnh luồng, không phải một cạnh chi phí mới của mô hình.

Nếu duyệt đồ thị gốc bỏ qua trạng thái dư, có thể tới cả t và không thu được min cut.

### 12.2. Không lấy nhãn từ “cạnh có luồng dương”

Một đối tượng có thể có nhiều cạnh đi qua và luồng được phân bổ theo nhiều đường khác nhau. Chỉ nhìn một cạnh có luồng dương không trực tiếp cho biết nhãn của nó.

Một cạnh s→i có thể bị bão hòa trong một luồng cực đại, nhưng i vẫn còn tới được từ s qua đường dư khác. Phân hoạch phải lấy từ toàn bộ phép duyệt reachable.

### 12.3. Dùng dung lượng gốc khi kiểm tra giá trị cut

Nếu muốn tính lại dung lượng của cut, cộng dung lượng **ban đầu** của các cạnh gốc đi S→T.

Không cộng dung lượng dư trên những cạnh đó: ở một min cut từ reachability, dung lượng dư S→T bằng 0.

Không cộng các bản ghi ngược được thêm chỉ để hỗ trợ thuật toán như thể chúng là khoản chi phí ban đầu.

Cách đơn giản trong một bài mô hình lựa chọn là tính lại trực tiếp hàm cost(x) từ các nhãn đã giải mã.

### 12.4. Nhiều min cut có thể cùng tối ưu

Nếu một đối tượng có hai chi phí bằng nhau và không tương tác, cả hai nhãn đều có thể tối ưu.

Reachability sau một lần chạy trả một phân hoạch tối ưu cụ thể. Nó không khẳng định:

- Mọi đối tượng bên đó bắt buộc có nhãn đó trong tất cả tối ưu.
- Phân hoạch tối ưu duy nhất.
- Số đỉnh mỗi nhóm nhỏ nhất hoặc lớn nhất theo một tiêu chí phụ chưa mô hình hóa.

Nếu đề chấp nhận mọi phương án tối ưu, chỉ cần đúng chi phí và điều kiện. Nếu có phá hòa, phải phân tích thêm thay vì dựa vào thứ tự BFS/DFS của thuật toán luồng.

## 13. Cài đặt C++17 cho chi phí riêng và phí khác nhãn

Chương trình sau giải:

~~~text
min tổng c0[i] hoặc c1[i] theo nhãn x[i]
    + tổng p(u,v) khi x[u] khác x[v]
~~~

Mọi chi phí đầu vào không âm. Chương trình chưa có phần đọc quan hệ INF, closure hoặc bảng cặp tổng quát; những mô hình đó dùng cùng bộ máy max flow nhưng cần cách dựng mạng và đầu ra tương ứng.

### 13.1. Định dạng

~~~text
n m
n dòng:
    c0[i] c1[i]
m dòng:
    u v p
~~~

Một dòng u v p nghĩa trả p nếu hai nhãn khác nhau, không phụ thuộc hướng u,v.

Giới hạn minh họa:

- 1<=n<=500.
- 0<=m<=10000.
- 0<=c0[i],c1[i],p<=10^9.
- Các nhãn đỉnh input thuộc 1..n.
- Có thể có nhiều khoản phạt cho cùng một cặp.
- Một cặp u=u được phép; nó không phát sinh phí khác nhãn.

Đầu ra:

1. Tổng chi phí nhỏ nhất.
2. n nhãn 0/1 của một phương án tối ưu theo thứ tự 1..n.

Nếu đề chỉ yêu cầu giá trị, bỏ dòng phương án khi nộp.

### 13.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <queue>
#include <vector>

using namespace std;

class Dinic {
private:
    struct Edge {
        int to;
        long long residual;
    };

    int vertexCount;
    vector<Edge> edges;
    vector<vector<int>> adj;
    vector<int> level;
    vector<int> nextEdge;

    bool buildLevels(int source, int sink) {
        fill(level.begin(), level.end(), -1);
        queue<int> q;
        level[source] = 0;
        q.push(source);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int id : adj[u]) {
                const Edge& e = edges[id];

                if (e.residual > 0 && level[e.to] == -1) {
                    level[e.to] = level[u] + 1;
                    q.push(e.to);
                }
            }
        }

        return level[sink] != -1;
    }

    long long sendFlow(int u, int sink, long long pushed) {
        if (pushed == 0) {
            return 0;
        }
        if (u == sink) {
            return pushed;
        }

        for (int& index = nextEdge[u];
             index < static_cast<int>(adj[u].size());
             ++index) {

            int id = adj[u][index];
            Edge& e = edges[id];

            if (e.residual == 0 ||
                level[e.to] != level[u] + 1) {
                continue;
            }

            long long sent =
                sendFlow(e.to, sink, min(pushed, e.residual));

            if (sent == 0) {
                continue;
            }

            e.residual -= sent;
            edges[id ^ 1].residual += sent;
            return sent;
        }

        return 0;
    }

public:
    explicit Dinic(int n)
        : vertexCount(n),
          adj(n),
          level(n),
          nextEdge(n) {}

    void addDirected(int from, int to, long long capacity) {
        int id = static_cast<int>(edges.size());

        edges.push_back({to, capacity});
        edges.push_back({from, 0});

        adj[from].push_back(id);
        adj[to].push_back(id ^ 1);
    }

    long long maxFlow(int source, int sink) {
        long long result = 0;
        const long long PUSH_LIMIT =
            numeric_limits<long long>::max() / 4;

        while (buildLevels(source, sink)) {
            fill(nextEdge.begin(), nextEdge.end(), 0);

            while (true) {
                long long sent =
                    sendFlow(source, sink, PUSH_LIMIT);

                if (sent == 0) {
                    break;
                }

                result += sent;
            }
        }

        return result;
    }

    vector<unsigned char> sourceSide(int source) const {
        vector<unsigned char> reachable(vertexCount, 0);
        queue<int> q;

        reachable[source] = 1;
        q.push(source);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int id : adj[u]) {
                const Edge& e = edges[id];

                if (e.residual > 0 && !reachable[e.to]) {
                    reachable[e.to] = 1;
                    q.push(e.to);
                }
            }
        }

        return reachable;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    const int source = 0;
    const int sink = n + 1;
    Dinic network(n + 2);

    for (int i = 1; i <= n; ++i) {
        long long cost0, cost1;
        cin >> cost0 >> cost1;

        network.addDirected(source, i, cost1);
        network.addDirected(i, sink, cost0);
    }

    for (int i = 0; i < m; ++i) {
        int u, v;
        long long penalty;
        cin >> u >> v >> penalty;

        if (u == v) {
            continue;
        }

        network.addDirected(u, v, penalty);
        network.addDirected(v, u, penalty);
    }

    long long minimumCost = network.maxFlow(source, sink);
    vector<unsigned char> reachable =
        network.sourceSide(source);

    cout << minimumCost << '\n';

    for (int i = 1; i <= n; ++i) {
        if (i > 1) {
            cout << ' ';
        }
        cout << (reachable[i] ? 0 : 1);
    }
    cout << '\n';

    return 0;
}
~~~

### 13.3. Hai loại cạnh ngược tồn tại cùng lúc

Mỗi lần addDirected tạo một cặp có ID liên tiếp:

~~~text
id:   cạnh thuận gốc với dung lượng đầu vào
id^1: cạnh dư ngược, ban đầu 0
~~~

Phí khác nhãn gọi addDirected(u,v,p) và addDirected(v,u,p). Hai hướng gốc là hai cặp riêng, không được gộp nhầm một hướng với bản ghi dư của hướng kia.

Với cách lưu ID và id^1, cạnh song song và hai cạnh gốc ngược chiều đều được xử lý độc lập. Không cần một ma trận chỉ có một ô cho mỗi cặp u,v.

### 13.4. Không cần lưu nhãn trong lúc đẩy luồng

buildLevels dựng đồ thị mức trên mạng dư. sendFlow chỉ đẩy theo cạnh tăng một mức, cập nhật cặp dư.

Các thao tác này giải mạng. Nhãn quyết định được đọc một lần sau khi maxFlow đã dừng hoàn toàn.

Không lấy một phân hoạch tạm giữa các pha làm đáp án tối ưu. Khi vẫn có đường tăng luồng, giá trị cut nhỏ nhất chưa được chứng nhận bởi luồng hiện tại.

### 13.5. PUSH_LIMIT không phải INF mô hình

PUSH_LIMIT chỉ là cận lượng luồng truyền vào một lần DFS; nó không được thêm như một cạnh cấm.

INF dùng cho ràng buộc cứng là dung lượng thật của cạnh mô hình, phải chọn từ cận hữu hạn như phần 8. Hai hằng số có vai trò khác nhau dù đều thường được đặt tên “lớn”.

Trong ví dụ chính, không có ràng buộc cứng nên không cần INF mô hình.

### 13.6. Đầu vào và đầu ra ví dụ ba công việc

~~~text
3 2
1 6
5 1
4 1
1 2 4
2 3 3
~~~

Đầu ra dự kiến:

~~~text
7
0 1 1
~~~

Với dữ liệu này phương án tối ưu là duy nhất. Trong ca có nhiều tối ưu, một bộ nhãn khác có cùng tổng nhỏ nhất vẫn có thể đúng.

### 13.7. Đệ quy và giới hạn đỉnh

sendFlow dùng đệ quy dọc đồ thị mức; độ sâu không vượt số đỉnh mạng. Với miền minh họa có tối đa 502 đỉnh mạng, mã không tạo chuỗi sâu cỡ hàng trăm nghìn.

Khi chuyển sang một đề có V rất lớn, cần xem giới hạn stack của môi trường hoặc dùng cách gửi luồng không đệ quy phù hợp. Không giữ nguyên mọi giả định về tài nguyên chỉ vì cùng thuật toán Dinic.

Phần mô hình hóa không phụ thuộc việc DFS của bộ giải mạng dùng đệ quy hay ngăn xếp tường minh.

## 14. Độ phức tạp và số học của mạng đã dựng

Gọi V là số đỉnh mạng, A là số cạnh gốc có hướng, chưa đếm bản ghi dư.

Với chương trình:

~~~text
V = n + 2
A <= 2n + 2m
số bản ghi cạnh dư trong bộ giải <= 2A
~~~

Bỏ các dòng tự nối chỉ làm giảm số cạnh.

Dinic tổng quát có cận O(V²A) với cách biểu diễn này, bộ nhớ O(V+A). Cách dựng mạng và lấy sourceSide thêm O(n+m) thời gian ngoài việc chạy max flow. [CP-Algorithms — Dinic](https://cp-algorithms.com/graph/dinic.html) trình bày đồ thị mức, blocking flow và cận tổng quát.

### 14.1. Không dùng nhầm cận của mạng đơn vị

Một số trường hợp matching hoặc dung lượng đặc biệt có cận tốt hơn. Mạng chi phí đầu vào có thể tới 10^9 không tự là một mạng đơn vị.

Phải phân tích theo số đỉnh/cạnh **sau mô hình hóa** và bảo đảm giả định của cận đặc biệt nếu muốn dùng nó.

Nhiều khoản phạt cho cùng cặp có thể gộp bằng tổng dung lượng nếu cùng ý nghĩa, nhưng phải dùng kiểu đủ rộng. Giữ cạnh song song như mã cũng đúng.

### 14.2. Giá trị max flow bị chặn bởi một cut hữu hạn

Trong chương trình không có ràng buộc cứng, đặt mọi i vào T cho cut:

~~~text
sum c1[i] <= 500 * 10^9
~~~

Đặt mọi i vào S cho cut sum c0[i]. Các khoản phạt khác nhãn bằng 0 khi mọi nhãn giống nhau.

Do đó max flow và đáp án không vượt min(sum c0,sum c1), nằm trong long long theo miền minh họa.

Cận này giúp kiểm tra tổng luồng, nhưng không thay đổi nghĩa của từng dung lượng. Một bài có cạnh buộc nhãn có thể không dùng được hai cut toàn 0 hoặc toàn 1 làm phương án hợp lệ.

### 14.3. Chi phí gốc có hằng số

Nếu chuẩn hóa các chi phí âm hoặc phân rã bảng cặp:

~~~text
answer = BASE + maxFlow
~~~

BASE có thể âm. MaxFlow không âm, nhưng đáp án gốc có thể âm.

Không in nguyên maxFlow rồi quên hằng số. Cũng không dùng maxFlow âm như một mục tiêu để cố mô hình khoản thưởng: dung lượng vẫn không âm.

### 14.4. Tràn ở cận INF và biến đổi

Khi tính C là tổng dung lượng hữu hạn, cần kiểu chứa được cả C+1.

Khi chuẩn hóa c0,c1, phép trừ có thể lớn hơn từng số đầu vào về trị tuyệt đối. Khi phân rã hạng cặp, B+C−A−D cũng phải được tính ở kiểu đủ rộng.

Không gán kết quả phép tính hẹp sang long long sau khi tràn. Đọc và tính bằng kiểu phù hợp ngay từ các toán hạng.

## 15. Bộ ca nhỏ kiểm tra đúng chiều và đúng chi phí

Các ca theo định dạng chương trình phần 13 là độc lập. Kết quả được suy ra bằng tay; bài học không khẳng định mã đã được chạy hoặc được hệ thống chấm chấp nhận.

### Ca A: một đối tượng thích nhãn 0

~~~text
1 0
2 7
~~~

Kỳ vọng chi phí 2, nhãn 0.

Ca này kiểm tra c1 nằm trên s→i và c0 nằm trên i→t.

### Ca B: một đối tượng thích nhãn 1

~~~text
1 0
9 3
~~~

Kỳ vọng chi phí 3, nhãn 1.

Nếu cả ca A và B bị đổi nhãn, kiểm tra lại quy ước sourceSide trước khi sửa bộ giải luồng.

### Ca C: hai đối tượng thích nhãn khác nhau, phí nhỏ

~~~text
2 1
0 10
10 0
1 2 3
~~~

Kỳ vọng:

~~~text
3
0 1
~~~

Chấp nhận trả phí khác nhãn 3 rẻ hơn đổi một đối tượng mất 10.

### Ca D: phí tương tác làm đổi quyết định

~~~text
2 1
0 10
10 0
1 2 20
~~~

Chi phí tối ưu 10. Hai nhãn 00 và 11 đều tối ưu; 01 trả 20.

Không bắt buộc một chuỗi nhãn cụ thể nếu đề chấp nhận mọi phương án. Đây là ca phát hiện việc chọn nhãn rẻ nhất từng đỉnh rồi không cho chúng thay đổi.

### Ca E: phải có cả hai chiều phí khác nhãn

~~~text
2 1
10 0
0 10
1 2 3
~~~

Kỳ vọng chi phí 3, nhãn 1 0.

Chỉ thêm cạnh 1→2 mà quên cạnh gốc 2→1 sẽ không tính khoản phạt cho bộ nhãn này và trả sai 0.

### Ca F: nhiều khoản phạt cho cùng cặp

~~~text
2 2
0 100
100 0
1 2 2
1 2 3
~~~

Kỳ vọng chi phí 5, nhãn 0 1. Hai dòng là hai khoản cộng độc lập.

Nếu code dùng ma trận rồi ghi đè dung lượng của cặp, có thể chỉ trả 2 hoặc 3.

### Ca G: khoản tự nối không phát sinh

~~~text
1 1
4 9
1 1 100
~~~

Kỳ vọng chi phí 4, nhãn 0. Một đối tượng không thể khác nhãn chính nó.

Chương trình bỏ dòng tự nối theo đúng mục tiêu, không cộng nó thành phí bắt buộc.

### Ca H: mọi chi phí bằng 0

~~~text
3 2
0 0
0 0
0 0
1 2 0
2 3 0
~~~

Tối ưu 0, mọi bộ nhãn đều đạt. Chương trình có thể trả tất cả nhãn 1 vì không có cạnh dư dương từ nguồn tới các biến.

Điều đó không có nghĩa nhãn 1 được ưu tiên trong mục tiêu. Nó chỉ là một phương án do quy tắc lấy reachable tạo ra.

### Ca I: tổng vượt số nguyên 32 bit

~~~text
3 0
1000000000 1000000000
1000000000 1000000000
1000000000 1000000000
~~~

Chi phí tối ưu 3000000000. Mọi nhãn đều có cùng giá trị.

Dùng long long cho tổng luồng và đáp án, không chỉ cho một dung lượng.

### Ca J: ví dụ ba biến có optimum riêng

~~~text
3 2
1 6
5 1
4 1
1 2 4
2 3 3
~~~

Kỳ vọng chi phí 7, nhãn 0 1 1 như bảng tám trường hợp.

Một ca có optimum riêng giúp dễ phân biệt lỗi đọc phía với trường hợp có nhiều lời giải tối ưu.

## 16. Ca riêng cho các phép biến đổi khác

Những tình huống dưới đây dành cho các mô hình mở rộng, không phải input đưa nguyên vào chương trình chỉ đọc phí khác nhãn.

### 16.1. Kiểm tra cạnh có hướng

Một khoản p=5 cho u→v phải cho bảng:

~~~text
00: 0
01: 5
10: 0
11: 0
~~~

Bốn con số này kiểm tra đúng chiều mà không cần cả một ví dụ lớn.

Nếu bảng 01 và 10 đều bằng 5, đã thêm một phí khác nhãn hai chiều chứ không còn khoản có hướng.

### 16.2. Chi phí âm ở một biến

c0=−3,c1=4. Chuẩn hóa:

~~~text
BASE=-3
new0=0
new1=7
~~~

Tối ưu gốc −3, nhãn 0. Nếu in 0, đã quên BASE.

### 16.3. INF không đủ

c0=2000000000,c1=0, buộc nhãn 0.

Một cạnh cấm chỉ bằng 1000000000 sẽ làm phương án vi phạm rẻ hơn. Dùng cận chứng minh được, không một hằng số chép từ bài có dữ liệu nhỏ hơn.

### 16.4. Ràng buộc mâu thuẫn

Buộc cùng một biến vừa 0 vừa 1. Không có bộ nhãn hợp lệ.

Mạng hữu hạn có hai cạnh cấm tương ứng vẫn trả một min cut. Cần báo không thể theo đề nếu cut phải cắt một cạnh cấm, không đưa bộ nhãn vi phạm ra như lời giải.

### 16.5. Chọn dự án có nghĩa vụ chung

Ví dụ A,B cùng cần C. C là một dự án, chi phí của nó tính một lần dù hai nghĩa vụ cùng trỏ đến.

Dùng một đỉnh cho C, hai cạnh bắt buộc A→C và B→C. Không nhân đôi C rồi tính chi phí hai lần.

Điều này là một lợi thế của mô hình graph: nhiều ràng buộc có thể cùng tham chiếu một quyết định dùng chung.

## 17. Đối chiếu bằng liệt kê mọi nhãn trên ca nhỏ

Với n nhỏ, duyệt mọi bitmask từ 0 tới 2^n−1:

1. Đọc x[i] từ bit.
2. Cộng c0 hoặc c1 đúng theo nhãn.
3. Cộng mọi phí cặp theo bảng hoặc điều kiện gốc.
4. Loại phương án vi phạm ràng buộc cứng.
5. Giữ chi phí nhỏ nhất và một bộ nhãn đạt được.

So với kết quả mạng:

- Trạng thái có hay không có phương án.
- Giá trị tối ưu sau khi cộng BASE.
- Tính hợp lệ của nhãn xuất ra.
- Chi phí gốc tính lại từ các nhãn đó.

Không chỉ so hai dãy nhãn, vì nhiều tối ưu có thể khác nhau.

### 17.1. Kiểm tra từng hạng trước khi kiểm tra cả mạng

Với một khoản riêng, thử hai nhãn. Với hạng cặp, thử bốn nhãn.

Đây là cách rất nhanh để kiểm tra:

- Cạnh terminal có bị đảo không.
- Hướng implication đúng không.
- Phí khác nhãn có bị nhân đôi không.
- Hằng số từ chuẩn hóa có bị mất không.
- Một bảng cặp có thực sự thỏa phân rã đã viết không.

Một bộ giải max flow đúng không sửa được cạnh có ý nghĩa ngược với khoản tiền.

### 17.2. Tách kiểm tra mô hình và kiểm tra thuật toán mạng

Để đối chiếu riêng bộ giải max flow trên mạng rất nhỏ, có thể liệt kê mọi cách đặt các đỉnh khác s,t vào S hoặc T, cộng dung lượng cạnh gốc đi S→T, rồi lấy nhỏ nhất.

Nếu max flow khác min cut vét cạn của **cùng mạng**, lỗi có thể ở thuật toán mạng hoặc cài đặt dư.

Nếu hai giá trị đó khớp nhưng khác tối ưu vét cạn của **bài lựa chọn**, lỗi nằm ở mô hình hoặc hằng số giải mã.

Hai lớp tham chiếu giúp không sửa nhầm Dinic khi thực tế chỉ đảo c0,c1.

### 17.3. Dữ liệu sinh nên chạm vào các biên

Dùng số nhỏ từ miền gồm 0 và vài chi phí dương để thường có:

- Nhãn hòa.
- Cạnh dung lượng 0.
- Phí tương tác lớn hơn hoặc nhỏ hơn chi phí đổi nhãn.
- Cạnh song song.
- Các biến không có tương tác.
- Quan hệ có chu trình.
- Ràng buộc ép nhãn và mâu thuẫn, nếu đang kiểm tra biến thể đó.

Với chi phí âm, chỉ sinh trong phiên bản có chuẩn hóa hoặc mô hình phù hợp. Không đưa dung lượng âm vào một bộ giải rồi coi đó là phép thử bình thường.

### 17.4. Các phép biến đổi giữ cấu trúc đáp án

Với mô hình chi phí riêng và phí khác nhãn:

- Đổi nhãn tên đối tượng bằng một hoán vị giữ cùng bài.
- Đảo thứ tự dòng cạnh không đổi giá trị tối ưu.
- Thay hai khoản cho cùng cặp bằng tổng của chúng không đổi mục tiêu.
- Cộng hằng số b vào cả c0[i],c1[i] tăng mọi phương án đúng b.
- Đổi đồng thời nhãn 0↔1 ở mọi biến và đổi c0↔c1 giữ nguyên giá trị tối ưu; các nhãn lời giải tương ứng bị đảo.
- Nhân mọi chi phí bởi cùng một số dương làm giá trị tối ưu nhân số đó.

Một biến đổi như đổi nhãn chỉ một đầu của một cặp có thể đổi phí khác nhãn thành phí cùng nhãn. Phải biến đổi mọi hạng liên quan, không chỉ hai chi phí riêng.

## 18. Những yêu cầu min cut cơ bản chưa mã hóa

### 18.1. Chọn đúng K đối tượng

Phía S có thể chứa bất kỳ số biến nào. Không có điều kiện đủ K chỉ từ việc mạng có s,t và các chi phí riêng.

Nếu đề có cardinality, cần kỹ thuật hoặc phép biến đổi riêng được chứng minh. Không thêm một cạnh từ s có dung lượng K rồi coi nó là “đếm số đỉnh được chọn”: dung lượng luồng không tự đếm số biến nằm ở một phía cut.

### 18.2. Ba nhóm trở lên

Một cut s–t cơ bản chỉ gán hai phía.

Có những bài nhiều nhãn có cấu trúc đặc biệt và có thể dùng mạng nhiều lớp hoặc chuỗi các bài nhị phân. Nhưng không thể chỉ thêm một đích thứ ba vào cùng mẫu rồi kết luận giải được mọi phân nhóm ba nhãn.

Phải chứng minh các nhãn mới và chi phí giữa chúng được mã hóa đúng.

### 18.3. Buộc mỗi nhóm liên thông

Lát cắt không buộc mỗi phía của các biến liên thông trong đồ thị tương tác. Source/sink là các đỉnh mạng phụ trợ, không phải giấy chứng nhận rằng nhóm đối tượng tạo một thành phần trong bài gốc.

Nếu cần vùng liên thông, phải xem bài có cấu trúc cho phép thêm ràng buộc phù hợp hay cần hướng khác.

### 18.4. Phạt hoặc thưởng nhiều biến cùng lúc

Một khoản chỉ phát sinh khi một nhóm lớn cùng được chọn có thể cần đỉnh phụ trợ hoặc không thuộc lớp biểu diễn đang dùng.

Không chia đều một khoản nhóm vào từng cặp rồi cho rằng tổng bằng nhau. Hãy thử đủ các bộ nhãn nhỏ của nhóm; nếu giá trị không khớp thì mô hình đã thay mục tiêu.

### 18.5. Thưởng cho khác nhãn

Một khoản thưởng p cho hai nhãn khác nhau tương đương một hệ số âm của chỉ báo khác nhãn sau khi chọn cách viết mục tiêu.

Không thêm hai cạnh dung lượng −p. Cần phân tích bảng bốn giá trị và xem có biến đổi toàn cục nào làm phù hợp không.

Điều kiện submodular là một phép lọc quan trọng, nhưng không thay việc kiểm tra các yêu cầu toàn bài.

## 19. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Một biến chọn nhãn đắt hơn | C0,C1 hoặc cách đọc phía nguồn bị đảo |
| Sai ở nhãn 10 nhưng đúng 01 | Thiếu cạnh gốc ngược cho phí khác nhãn |
| Phí cặp bị tính 2p | Đã cộng cả hướng T→S hoặc dựng dung lượng sai |
| Giá trị mạng đúng nhưng nhãn sai | Duyệt đồ thị gốc thay mạng dư, hoặc giải mã phía sai |
| Mọi biến cùng nhãn dù tương tác rẻ | Kiểm tra các cạnh terminal và năng lực theo đúng nhãn |
| Quan hệ tiên quyết bị vi phạm | Chiều cạnh INF hoặc giá trị INF chưa đúng |
| Bài âm trả lớn hơn một hằng số cố định | Quên BASE sau chuẩn hóa |
| Kết quả âm trong max flow | Dung lượng âm, tràn số hoặc cập nhật dư sai |
| Sai khi có hai cạnh ngược chiều thật | Đã dùng một bản ghi dư làm cạnh gốc thứ hai |
| Sai cạnh song song | Ghi đè dung lượng hoặc sai chỉ số cạnh ngược |
| Tổng lớn sai | Dùng int cho tổng, cận INF hoặc phép biến đổi |
| Báo nhãn hợp lệ khi ràng buộc mâu thuẫn | Chưa kiểm tra cut cắt cạnh cấm |
| TLE sau khi thêm nhiều đỉnh phụ | Chưa phân tích V,A của mạng sau biến đổi |
| Sai ca nhiều tối ưu ở bộ kiểm tra tự viết | Đòi một dãy nhãn cố định thay kiểm tra mục tiêu |

Khi có một ca sai, giữ ba bản ghi riêng:

~~~text
chi phí gốc của từng bộ nhãn nhỏ
dung lượng cut tương ứng trong mạng đã dựng
giá trị max flow và nhãn lấy từ mạng dư
~~~

So lớp nào lệch trước. Điều đó thường chỉ ra lỗi mô hình hay lỗi cài đặt, thay vì thay mẫu max flow theo phỏng đoán.

## 20. Bài tự luyện về ánh xạ chi phí

Các tình huống dưới đây độc lập. Dùng quy ước S=0,T=1, trừ khi tình huống nêu cách giải mã khác.

### Tình huống 1: chi phí riêng

Một đối tượng có c0=8,c1=3.

Viết hai cạnh terminal và xác định phía của một tối ưu.

### Tình huống 2: khoản có hướng

Cần trả 6 chỉ khi u=1,v=0. Viết một cạnh có hướng biểu diễn đúng khoản đó.

Nếu đổi thành trả 6 bất cứ khi nào hai nhãn khác nhau, cần thêm gì?

### Tình huống 3: cùng nhãn có phạt lớn

Hai đối tượng:

~~~text
u: c0=0,c1=5
v: c0=4,c1=0
phí khác nhãn p=10
~~~

Liệt kê bốn tổng và xác định tối ưu.

### Tình huống 4: ràng buộc chọn

Được chọn nghĩa là phía nguồn. Nếu chọn A phải chọn B, chiều cạnh cấm là gì?

Nếu được chọn được đổi thành phía đích, chiều cạnh phải đổi ra sao?

### Tình huống 5: kiểm tra bảng cặp

~~~text
E00=1
E01=5
E10=4
E11=2
~~~

Kiểm tra điều kiện biểu diễn và tìm alpha,beta,p trong phân rã phần 11.

### Tình huống 6: phủ đỉnh hai phía

L={A}, R={X,Y}. Chi phí A=6, X=2, Y=3; cạnh A–X và A–Y.

Phủ rẻ nhất chọn những đỉnh nào? Chúng nằm ở phía nào của cut theo mô hình phủ đỉnh?

## 21. Tự đối chiếu

### Tình huống 1

~~~text
s->i: 3
i->t: 8
~~~

Đặt i vào T, nhãn 1, trả 3.

Cạnh bị cắt là s→i. Không gán phía nguồn theo tên “cạnh đi từ nguồn có dung lượng 3” mà bỏ qua lúc cạnh đó bị tính.

### Tình huống 2

Để phạt u=1,v=0, cần cạnh:

~~~text
v->u: 6
~~~

Khi v ở S,u ở T nó bị cắt.

Muốn phí khác nhãn hai chiều, thêm u→v dung lượng 6 với cặp dư riêng.

### Tình huống 3

| Nhãn uv | Tổng |
|---|---:|
| 00 | 4 |
| 01 | 10 |
| 10 | 19 |
| 11 | 5 |

Tối ưu 00, giá 4. Chọn riêng lẻ sẽ ra 01 và trả 10, nên cần quyết định toàn cục.

### Tình huống 4

Chọn=nguồn: cấm A∈S,B∈T, thêm A→B INF.

Chọn=đích: cấm A∈T,B∈S, thêm B→A INF.

Luôn kiểm tra bằng bộ nhãn vi phạm thay vì nhớ một chiều cạnh không gắn quy ước.

### Tình huống 5

~~~text
1+2 <= 5+4
alpha = 4-1 = 3
beta = 2-4 = -2
p = 5+4-1-2 = 6
~~~

Bảng được viết:

~~~text
1 + 3*xu - 2*xv + 6*[xu=0,xv=1]
~~~

Chuẩn hóa chi phí riêng âm của v trước khi tạo cạnh terminal và giữ hằng số tương ứng.

### Tình huống 6

Chọn X,Y có tổng 5, rẻ hơn chọn A giá 6.

Theo giải mã phủ đỉnh:

~~~text
A không chọn -> A ở S
X,Y được chọn -> X,Y ở S
~~~

Cắt X→t và Y→t, tổng 2+3. Hai cạnh INF A→X,A→Y đều ở trong S.

Việc đỉnh bên phải được chọn khi ở S khác với cách đọc một biến có nhãn 1 là được chọn trong một mô hình khác.

## 22. Cách viết lời giải có thể kiểm tra được

Một lời giải min cut cho lựa chọn chi phí nên nêu:

1. Mỗi biến hoặc đỉnh phụ trợ có ý nghĩa gì.
2. Hai phía S,T tương ứng lựa chọn nào.
3. Khi nào từng loại cạnh đi S→T và tính đúng khoản tiền nào.
4. Các hằng số được tách khỏi chi phí.
5. Cách mã hóa ràng buộc cứng và cận INF.
6. Tương ứng từ phương án sang cut và từ cut sang phương án.
7. Vì sao tối ưu cut cho tối ưu bài gốc.
8. Thuật toán max flow và số đỉnh/cạnh sau biến đổi.
9. Cách đọc phương án bằng mạng dư.
10. Kiểu số và những điều kiện ngoài mô hình chưa được mã hóa.

Bảng hai nhãn hoặc bốn nhãn là phần chứng minh ngắn gọn và cụ thể. Một hình mạng đẹp chưa thay được việc kiểm tra chính xác cạnh nào bị tính tiền.

## 23. Tài liệu đọc thêm

- [USACO Guide — Minimum Cut](https://usaco.guide/adv/min-cut): định lý và các hướng ứng dụng lát cắt.
- [CP-Algorithms — Max Flow và Min Cut](https://cp-algorithms.com/graph/edmonds_karp.html): mạng dư và cách lấy cut sau luồng cực đại.
- [CP-Algorithms — Dinic](https://cp-algorithms.com/graph/dinic.html): đồ thị mức, blocking flow và cài đặt.
- [Kolmogorov và Zabih — What Energy Functions Can Be Minimized via Graph Cuts?](https://www.cs.cornell.edu/~rdz/Papers/KZ-PAMI04.pdf): điều kiện biểu diễn của các hàm chi phí nhị phân.

Một mô hình min cut đúng làm cho mỗi khoản chi phí xuất hiện đúng khi quyết định tương ứng đưa cạnh từ phía nguồn sang phía đích. Khi ánh xạ này rõ ràng, max flow cung cấp cả giá trị tối ưu lẫn một tập lựa chọn cụ thể.
