# Mô hình hóa dữ liệu và không gian trạng thái bằng tập hợp

Trong **Computer Science Mathematical Foundations**, tập hợp cung cấp cách mô tả chính xác những đối tượng mà một hệ thống lưu trữ, những giá trị mà dữ liệu có thể nhận và những trạng thái mà chương trình có thể đi qua. Khi xác định rõ miền dữ liệu và các tập con hợp lệ, ta có thể phát biểu ràng buộc, kiểm tra tính hợp lệ của bản ghi và suy luận về hành vi của hệ thống bằng ký hiệu toán học.

Bài học này trình bày cách dùng tập hợp để mô hình hóa miền dữ liệu, bản ghi, tổ hợp giá trị, tập trạng thái và các bước chuyển trạng thái. Ta cũng xem cách xác định trạng thái đầu, trạng thái kết thúc, trạng thái đạt tới và bất biến của hệ thống; cuối cùng là cách cài đặt một mô hình nhỏ bằng Python và nhận biết vấn đề bùng nổ không gian trạng thái.

## 1. Từ đối tượng thực tế đến miền dữ liệu

Một mô hình dữ liệu bắt đầu bằng việc xác định những loại đối tượng mà bài toán quan tâm. Mỗi loại được mô tả bằng một **miền** (domain), tức tập hợp các giá trị được phép dùng cho loại đó.

Ví dụ, một hệ thống quản lý tài khoản có thể dùng các miền:

\[
UserId=\{u_1,u_2,\ldots\},
\]

\[
Role=\{reader,editor,admin\},
\]

\[
AccountStatus=\{active,locked,disabled\}.
\]

UserId là miền mã định danh người dùng; Role là miền vai trò; AccountStatus là miền trạng thái tài khoản. Trong một mô hình cụ thể, miền mã định danh có thể hữu hạn nếu hệ thống chỉ xét một tập tài khoản đã biết, hoặc được xem là miền giá trị rộng hơn nếu mô tả mọi mã có thể cấp.

Miền phải phù hợp với loại dữ liệu. Nếu age là tuổi nguyên không âm, ta có thể chọn \(\mathbb{N}_0=\{0,1,2,\ldots\}\) làm miền. Nếu price là số tiền theo đơn vị nhỏ nhất, dùng số nguyên không âm có thể tránh sai số làm tròn của số thực. Nếu thời gian cần độ chính xác liên tục, miền số thực hoặc một miền thời gian có độ phân giải đã xác định có thể phù hợp hơn.

### Miền dữ liệu và tập giá trị đang có

Cần phân biệt miền giá trị có thể có với tập giá trị hiện đang xuất hiện trong dữ liệu. Ví dụ:

- Role là tập mọi vai trò được hệ thống hỗ trợ.
- AssignedRoles là tập các vai trò hiện đang được gán cho người dùng.

Ta có \(AssignedRoles\subseteq Role\). Nếu một vai trò chưa được gán cho tài khoản nào, nó vẫn thuộc miền Role nhưng không thuộc AssignedRoles hiện tại.

Sự phân biệt này giúp đặc tả hệ thống rõ ràng: miền xác định những giá trị hợp lệ về mặt kiểu; tập dữ liệu hiện có mô tả các đối tượng đang tồn tại.

## 2. Mô hình hóa bản ghi bằng tích Descartes

Một bản ghi thường chứa nhiều trường. Ta có thể biểu diễn miền của từng trường bằng một tập hợp, rồi dùng **tích Descartes** để mô tả mọi tổ hợp giá trị có thể có.

Với hai tập \(A\) và \(B\):

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Với ba miền, tích Descartes là:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,\ b\in B,\ c\in C\}.
\]

Thứ tự trong bộ (tuple) có ý nghĩa vì mỗi vị trí tương ứng với một trường đã định nghĩa. Ví dụ, nếu quy ước bộ có dạng (user_id, role, status), thì (u1, admin, active) mang thông tin khác với (u1, active, admin).

Giả sử miền dữ liệu là:

\[
U=\{u_1,u_2\},\quad R=\{reader,admin\},
\]

\[
S=\{active,locked\}.
\]

Tất cả tổ hợp bản ghi có thể có nằm trong:

\[
U\times R\times S.
\]

Một tập bản ghi cụ thể là tập con của tích đó:

\[
UserRecords\subseteq U\times R\times S.
\]

Ví dụ:

\[
UserRecords=\{
(u_1,admin,active),
(u_2,reader,locked)
\}.
\]

Mô hình này nói rằng chỉ hai bộ giá trị trên đang xuất hiện trong tập bản ghi. Các tổ hợp khác thuộc miền có thể có nhưng không nằm trong UserRecords hiện tại.

### Ràng buộc trên bản ghi

Không phải mọi tổ hợp trong tích Descartes đều hợp lệ theo quy tắc nghiệp vụ. Ta dùng một điều kiện để chọn ra tập con hợp lệ:

\[
ValidRecords=\{r\in U\times R\times S\mid Constraint(r)\}.
\]

Ví dụ, nếu tài khoản bị vô hiệu hóa không được giữ vai trò quản trị đang hoạt động, điều kiện có thể loại bỏ một số bộ nhất định. Ràng buộc phải được định nghĩa cụ thể; tên gọi như “tài khoản tốt” không đủ để quyết định một bản ghi có hợp lệ hay không.

Nếu mỗi người dùng chỉ có một vai trò và một trạng thái hiện tại, tập bản ghi cần thỏa điều kiện duy nhất theo user_id: với hai bản ghi (u,r1,s1) và (u,r2,s2) cùng thuộc UserRecords, ta phải có r1=r2 và s1=s2. Nếu hệ thống cho phép nhiều vai trò trên một tài khoản, mô hình nên tách quan hệ người dùng-vai trò thành UserRoles là tập con của U × R; khi đó một người dùng có thể xuất hiện trong nhiều cặp khác nhau.

### Ví dụ trong Python

```python
user_records = {
    ("u1", "admin", "active"),
    ("u2", "reader", "locked"),
    ("u3", "editor", "active"),
}

active_users = {
    user_id
    for user_id, role, status in user_records
    if status == "active"
}

print(active_users)  # {'u1', 'u3'}
```

Tập user_records biểu diễn các bộ bản ghi phân biệt. Biểu thức tập hợp tạo ra active_users bằng cách lọc những bộ có trường status bằng "active" rồi lấy mã người dùng. Tập kết quả không lặp mã người dùng, đúng với ngữ nghĩa tập hợp.

## 3. Dùng các phép toán tập hợp để truy vấn dữ liệu

Sau khi dữ liệu được mô hình hóa bằng tập hợp, các phép toán tập hợp diễn đạt nhiều thao tác truy vấn quen thuộc.

Với hai tập \(A\) và \(B\):

- **Hợp** \(A\cup B\): phần tử thuộc ít nhất một trong hai tập.
- **Giao** \(A\cap B\): phần tử thuộc cả hai tập.
- **Hiệu** \(A\setminus B\): phần tử thuộc \(A\) nhưng không thuộc \(B\).
- **Phần bù** \(U\setminus A\): phần tử trong miền vũ trụ \(U\) không thuộc \(A\).

Ví dụ, gọi Active là tập tài khoản đang hoạt động, Admin là tập tài khoản có vai trò quản trị và U là tập tất cả tài khoản:

\[
ActiveAdmins=Active\cap Admin
\]

là tập tài khoản vừa hoạt động vừa có vai trò quản trị.

\[
NeedReview=(U\setminus Active)\cup Locked
\]

có thể biểu diễn nhóm tài khoản không hoạt động hoặc đang bị khóa, nếu Locked là tập con của U.

Trong Python:

```python
active = {"u1", "u2", "u4"}
admins = {"u2", "u3"}
locked = {"u4"}
all_users = {"u1", "u2", "u3", "u4"}

active_admins = active & admins
not_active = all_users - active
needs_review = not_active | locked
```

Các toán tử &, - và | tương ứng với giao, hiệu và hợp của tập trong Python. Cần bảo đảm các tập đang thao tác có cùng loại phần tử và cùng miền ngữ nghĩa; lấy giao giữa tập mã người dùng và tập vai trò tuy hợp cú pháp nhưng không có ý nghĩa trong mô hình này.

### Tập hợp và ngữ nghĩa truy vấn cơ sở dữ liệu

Mô hình toán học của quan hệ thường xem một quan hệ là tập các bộ (tuple), do đó một bộ trùng hoàn toàn không làm tăng số phần tử. Tuy nhiên, một số ngôn ngữ truy vấn và hệ quản trị cơ sở dữ liệu có thể trả kết quả theo ngữ nghĩa đa tập (bag/multiset), nghĩa là hàng trùng có thể xuất hiện nhiều lần nếu truy vấn không loại trùng. Khi chuyển từ mô hình tập hợp sang SQL, cần phân biệt ngữ nghĩa toán học mong muốn với hành vi truy vấn thực tế; DISTINCT hoặc ràng buộc khóa có thể cần thiết tùy yêu cầu.

## 4. Tập lũy thừa và các lựa chọn cấu hình

**Tập lũy thừa** của \(A\), ký hiệu \(\mathcal{P}(A)\) hoặc \(2^A\), là tập gồm tất cả các tập con của \(A\):

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

Ví dụ, nếu \(A=\{a,b\}\) thì:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Nếu \(|A|=n\) với \(A\) hữu hạn, thì:

\[
|\mathcal{P}(A)|=2^n.
\]

Mỗi phần tử của \(A\) có hai lựa chọn độc lập: có mặt hoặc không có mặt trong một tập con. Vì vậy có 2 lựa chọn cho mỗi phần tử và tổng cộng \(2^n\) tập con.

### Ví dụ: tập tính năng được bật

Giả sử ứng dụng có tập tính năng:

\[
Features=\{search,export,notifications\}.
\]

Một cấu hình bật một số tính năng được biểu diễn bằng một phần tử của \(\mathcal{P}(Features)\). Chẳng hạn:

\[
Enabled=\{search,notifications\}.
\]

Cấu hình này là một tập con của Features. Có tất cả \(2^3=8\) cấu hình bật/tắt khác nhau nếu các tính năng độc lập và mỗi tính năng chỉ có hai trạng thái bật hoặc tắt.

Nếu các tính năng có phụ thuộc, không phải mọi tập con đều hợp lệ. Ví dụ, export chỉ được bật khi search cũng bật. Khi đó tập cấu hình hợp lệ là:

\[
ValidConfigs=\{X\in\mathcal{P}(Features)\mid
export\in X\rightarrow search\in X\}.
\]

Ta đã dùng một tập con của tập lũy thừa để loại bỏ các cấu hình vi phạm ràng buộc.

## 5. Trạng thái của hệ thống là một phần tử của tập hợp

Một **trạng thái** (state) là mô tả đủ các giá trị liên quan để xác định hệ thống đang ở tình huống nào tại một thời điểm. Tập tất cả trạng thái được mô hình gọi là **không gian trạng thái** (state space), ký hiệu \(S\).

Một trạng thái có thể chỉ là một giá trị đơn, chẳng hạn trạng thái của một đơn hàng; hoặc là một bộ nhiều thành phần, chẳng hạn trạng thái đơn hàng cùng trạng thái thanh toán và số dư.

Nếu trạng thái gồm ba thành phần:

- \(order\in OrderStatus\);
- \(payment\in PaymentStatus\);
- \(amount\in Amount\);

Với trường amount, nếu số tiền được lưu theo đơn vị nhỏ nhất và không cho phép số âm, ta có thể chọn \(Amount=\mathbb{N}_0\). Mỗi trường có miền riêng và mô hình cần nêu rõ ý nghĩa của từng trường.

Miền tổ hợp ban đầu là:

\[
OrderStatus\times PaymentStatus\times Amount.
\]

Không gian trạng thái hợp lệ là tập con thỏa các ràng buộc:

\[
S\subseteq OrderStatus\times PaymentStatus\times Amount.
\]

Ví dụ, một đơn hàng đã giao phải được thanh toán; một đơn hàng đã hủy có thể chưa thanh toán hoặc đã được hoàn tiền. Những tổ hợp không thể xảy ra theo quy tắc nghiệp vụ phải bị loại khỏi S.

### Trạng thái là một bộ có thứ tự

Nếu một trạng thái được biểu diễn bằng bộ (order_status, payment_status), thứ tự trường phải thống nhất. Hai bộ (Paid, Confirmed) và (Confirmed, Paid) không được tự động xem là cùng trạng thái, vì mỗi vị trí có ý nghĩa khác nhau.

Khi định nghĩa không gian trạng thái, hãy ghi rõ ý nghĩa của từng thành phần, miền giá trị và mọi điều kiện liên kết chúng. Nếu thiếu một biến ảnh hưởng đến hành vi tương lai, hai tình huống khác nhau có thể bị gộp nhầm thành cùng một trạng thái.

## 6. Ví dụ: mô hình trạng thái của đơn hàng

Xét một hệ thống đơn hàng với các miền. Trong ví dụ cụ thể này, mỗi trạng thái chỉ gồm cặp trạng thái đơn hàng và trạng thái thanh toán:

\[
OrderStatus=\{Draft,Confirmed,Shipped,Cancelled\},
\]

\[
PaymentStatus=\{Unpaid,Paid,Refunded\}.
\]

Nếu lấy tích Descartes, ta có \(4\times3=12\) cặp tổ hợp. Nhưng không phải cả 12 cặp đều hợp lệ. Ta định nghĩa không gian trạng thái:

\[
S=\{
(Draft,Unpaid),
(Confirmed,Paid),
(Shipped,Paid),
(Cancelled,Unpaid),
(Cancelled,Refunded)
\}.
\]

Ví dụ, (Shipped, Unpaid) không thuộc S vì mô hình yêu cầu đơn hàng phải được thanh toán trước khi giao. (Draft, Refunded) cũng không thuộc S vì đơn hàng chưa được xác nhận thanh toán nên chưa có khoản nào cần hoàn.

Trạng thái ban đầu là:

\[
s_0=(Draft,Unpaid).
\]

Tập trạng thái kết thúc có thể được chọn là:

\[
F=\{(Shipped,Paid),(Cancelled,Unpaid),(Cancelled,Refunded)\}.
\]

Các trạng thái Draft và Confirmed chưa phải trạng thái kết thúc vì quy trình vẫn có thể tiếp tục.

## 7. Quan hệ chuyển trạng thái

Một hệ thống thay đổi trạng thái thông qua các bước chuyển (transition). Nếu một trạng thái có thể chuyển sang một số trạng thái khác, ta mô tả bằng **quan hệ chuyển trạng thái**:

\[
T\subseteq S\times S.
\]

Ký hiệu \((s,s')\in T\) hoặc \(s\rightarrow s'\) nghĩa là hệ thống được phép chuyển từ trạng thái \(s\) sang trạng thái \(s'\).

Với ví dụ đơn hàng, quan hệ chuyển có thể gồm:

\[
T=\{
((Draft,Unpaid),(Confirmed,Paid)),
((Draft,Unpaid),(Cancelled,Unpaid)),
((Confirmed,Paid),(Shipped,Paid)),
((Confirmed,Paid),(Cancelled,Refunded))
\}.
\]

Có thể biểu diễn các bước chuyển bằng sơ đồ:

```mermaid
flowchart LR
    D[Draft, Unpaid] --> C[Confirmed, Paid]
    D --> X[Cancelled, Unpaid]
    C --> H[Shipped, Paid]
    C --> R[Cancelled, Refunded]
```

Mỗi cặp trong T mô tả một bước chuyển hợp lệ. Tập trạng thái cho biết những tình huống nào hợp lệ; quan hệ chuyển cho biết hệ thống được phép đi từ tình huống nào đến tình huống nào.

### Hàm chuyển và quan hệ chuyển

Nếu mỗi trạng thái có đúng một trạng thái kế tiếp theo quy tắc đang xét, ta có thể dùng hàm chuyển:

\[
\delta:S\rightarrow S.
\]

Nếu một trạng thái có nhiều lựa chọn tiếp theo, hoặc có thể không có bước chuyển nào, quan hệ \(T\subseteq S\times S\) mô tả linh hoạt hơn. Ví dụ, từ (Draft, Unpaid) người dùng có thể xác nhận đơn hoặc hủy đơn; đây là hai lựa chọn khác nhau.

Không nên gọi một quan hệ là hàm nếu cùng một đầu vào có thể ghép với nhiều đầu ra. Ngược lại, một hàm chuyển có thể được xem như một quan hệ đặc biệt, trong đó mỗi trạng thái đầu vào có đúng một kết quả.

### Chuyển trạng thái có nhãn sự kiện

Đôi khi cần biết sự kiện nào gây ra bước chuyển. Ta có thể định nghĩa một họ quan hệ \(T_e\), mỗi quan hệ ứng với một sự kiện \(e\):

\[
T_{confirm},\quad T_{cancel},\quad T_{ship}.
\]

Ví dụ, \((s,s')\in T_{ship}\) chỉ hợp lệ khi đơn hàng đã được xác nhận và thanh toán. Cách mô tả có nhãn giúp phân biệt các thao tác khác nhau dù chúng có thể tạo ra cùng một trạng thái đích.

## 8. Trạng thái ban đầu, kết thúc và đạt tới

Một mô hình chuyển trạng thái thường cần chỉ rõ:

- \(S\): tập tất cả trạng thái hợp lệ.
- \(S_0\subseteq S\): tập trạng thái ban đầu; có thể chỉ có một trạng thái hoặc nhiều trạng thái khởi tạo.
- \(F\subseteq S\): tập trạng thái kết thúc theo mục tiêu của hệ thống.
- \(T\subseteq S\times S\): quan hệ chuyển trạng thái.

Một **đường đi** (path) là dãy trạng thái:

\[
s_0,s_1,\ldots,s_n
\]

sao cho mỗi cặp liên tiếp thỏa \((s_i,s_{i+1})\in T\). Một trạng thái \(s\) được gọi là **đạt tới** (reachable) từ \(S_0\) nếu tồn tại đường đi bắt đầu ở một trạng thái ban đầu và kết thúc tại \(s\). Đường đi có thể có độ dài 0, vì vậy mọi trạng thái ban đầu đều đạt tới chính nó.

Tập trạng thái đạt tới là tập nhỏ nhất \(Reach\subseteq S\) thỏa mãn:

1. \(S_0\subseteq Reach\).
2. Nếu \(s\in Reach\) và \((s,s')\in T\) thì \(s'\in Reach\).

Tập này cho biết những trạng thái thực sự có thể xuất hiện khi chạy hệ thống từ điều kiện khởi tạo. Một trạng thái có thể thuộc S nhưng không thuộc Reach nếu không có đường đi hợp lệ nào dẫn đến nó.

### Tìm trạng thái đạt tới bằng duyệt đồ thị

Với không gian trạng thái hữu hạn, có thể dùng BFS hoặc DFS để duyệt từ các trạng thái đầu. Ví dụ Python:

```python
from collections import deque

start = ("Draft", "Unpaid")
transitions = {
    ("Draft", "Unpaid"): {
        ("Confirmed", "Paid"),
        ("Cancelled", "Unpaid"),
    },
    ("Confirmed", "Paid"): {
        ("Shipped", "Paid"),
        ("Cancelled", "Refunded"),
    },
}

def reachable_states(initial, graph):
    reached = {initial}
    queue = deque([initial])

    while queue:
        state = queue.popleft()
        for next_state in graph.get(state, set()):
            if next_state not in reached:
                reached.add(next_state)
                queue.append(next_state)

    return reached

print(reachable_states(start, transitions))
```

Tập reached ngăn thuật toán xử lý lặp một trạng thái đã gặp. Với đồ thị hữu hạn, BFS kết thúc sau khi mọi trạng thái đạt tới đã được thăm. Độ phức tạp phụ thuộc vào số trạng thái đạt tới và số cạnh được duyệt, thường được viết là \(O(|V_r|+|E_r|)\) với \(V_r\) là tập trạng thái đạt tới và \(E_r\) là các chuyển tiếp giữa chúng.

## 9. Bất biến trạng thái và tính đúng đắn

Một **bất biến trạng thái** (state invariant) là thuộc tính phải đúng ở mọi trạng thái mà mô hình cho phép hoặc ở mọi trạng thái đạt tới, tùy cách phát biểu. Bất biến giúp phát hiện mô hình sai, kiểm tra quy tắc chuyển và chứng minh hệ thống không đi vào trạng thái vi phạm điều kiện an toàn.

Ví dụ, với đơn hàng ở trên, có thể phát biểu bất biến:

\[
\forall (o,p)\in S,\quad o=Shipped\rightarrow p=Paid.
\]

Trong mô hình cụ thể, điều này có nghĩa mọi trạng thái có order_status bằng Shipped đều có payment_status bằng Paid.

Có hai cách kiểm tra:

- Nếu S đã được định nghĩa chỉ gồm các trạng thái hợp lệ, kiểm tra bất biến trên mọi phần tử của S.
- Nếu S là miền rộng hơn và một số trạng thái chỉ bị cấm khi thực thi, kiểm tra bất biến trên mọi trạng thái đạt tới từ \(S_0\).

### Chứng minh bất biến bằng quy nạp trên đường đi

Một cách chứng minh mọi trạng thái đạt tới đều thỏa bất biến \(I(s)\) gồm hai bước:

1. **Cơ sở:** mọi trạng thái ban đầu đều thỏa \(I\), tức \(\forall s\in S_0, I(s)\).
2. **Bảo toàn:** nếu \(I(s)\) đúng và \((s,s')\in T\), thì \(I(s')\) cũng đúng.

Từ hai điều kiện này, theo quy nạp trên độ dài đường đi, mọi trạng thái đạt tới đều thỏa bất biến. Đây là nền tảng toán học của nhiều kỹ thuật kiểm chứng chương trình và giao thức.

Nếu chỉ kiểm tra một số ví dụ chạy thử mà không chứng minh cơ sở và bảo toàn, ta chưa chứng minh được bất biến đúng với mọi đường thực thi.

## 10. Không gian trạng thái lớn đến mức nào?

Kích thước không gian trạng thái phụ thuộc vào số thành phần và số giá trị mỗi thành phần có thể nhận. Với các tập hữu hạn:

\[
|A\times B|=|A|\cdot|B|.
\]

Tổng quát, nếu trạng thái gồm \(k\) thành phần có miền \(D_1,\ldots,D_k\), kích thước miền tổ hợp là:

\[
\prod_{i=1}^{k}|D_i|.
\]

Nếu có 5 biến Boolean, miền tổ hợp có \(2^5=32\) trạng thái. Nếu có 20 biến Boolean, con số là \(2^{20}=1,048,576\). Nếu một mô hình có nhiều thành phần với hàng chục giá trị, số tổ hợp có thể tăng rất nhanh.

Không gian trạng thái hợp lệ thường là tập con của miền tổ hợp vì các ràng buộc loại bỏ những cấu hình không thể xảy ra. Tuy nhiên, chỉ thêm biến hoặc thêm giá trị cũng có thể khiến số trạng thái tăng theo cấp số nhân hoặc tích lũy rất lớn. Vấn đề này thường được gọi là **bùng nổ không gian trạng thái** (state-space explosion).

Một số cách giảm phạm vi cần phân tích:

- Loại bỏ các tổ hợp vi phạm ràng buộc ngay khi định nghĩa S.
- Chỉ giữ các thành phần trạng thái có ảnh hưởng đến hành vi đang kiểm tra.
- Gộp các trạng thái tương đương theo một quan hệ tương đương đã chứng minh là bảo toàn thuộc tính cần xét.
- Tìm kiếm theo chiều sâu, chiều rộng hoặc dùng giới hạn phù hợp thay vì liệt kê mọi tổ hợp một cách mù quáng.
- Dùng bất biến và ràng buộc để chứng minh một nhóm trạng thái không thể đạt tới.

Việc trừu tượng hóa phải bảo toàn câu hỏi đang kiểm tra. Nếu bỏ một biến ảnh hưởng đến quyền truy cập, hai trạng thái có thể trông giống nhau trong mô hình rút gọn nhưng cho phép hành động khác nhau trong hệ thống thực.

## 11. Quy trình xây dựng mô hình dữ liệu và trạng thái

Khi chuyển một hệ thống thực tế thành mô hình tập hợp, có thể làm theo trình tự:

1. **Xác định đối tượng.** Liệt kê các thực thể, sự kiện và loại dữ liệu cần mô tả.
2. **Định nghĩa miền.** Với mỗi trường, nêu tập giá trị hợp lệ và kiểu của giá trị.
3. **Chọn cấu trúc biểu diễn.** Dùng tập phần tử cho nhóm đối tượng, bộ có thứ tự cho bản ghi nhiều trường và tích Descartes cho miền tổ hợp.
4. **Chọn tập bản ghi hợp lệ.** Dùng điều kiện để loại bỏ các bộ vi phạm ràng buộc nghiệp vụ.
5. **Định nghĩa trạng thái.** Xác định những thành phần nào mô tả đầy đủ tình huống hiện tại; tạo tập S là tập con của tích các miền thành phần.
6. **Định nghĩa trạng thái đầu và chuyển tiếp.** Nêu S0, T và các điều kiện cho phép mỗi bước chuyển.
7. **Xác định trạng thái kết thúc và bất biến.** Nêu rõ trạng thái nào được xem là hoàn tất và thuộc tính nào phải luôn đúng.
8. **Kiểm tra tính đạt tới.** Tìm xem các trạng thái quan trọng có thể xuất hiện từ S0 hay không; kiểm tra cả trạng thái bị cấm.
9. **Đánh giá kích thước.** Ước lượng số trạng thái và chọn phương pháp duyệt hoặc trừu tượng hóa phù hợp.

Mô hình tốt cần giữ đủ thông tin để trả lời câu hỏi đang xét. Nếu mục tiêu chỉ là kiểm tra quy trình đơn hàng có cho phép giao trước khi thanh toán hay không, trạng thái thanh toán và trạng thái giao hàng là cần thiết; địa chỉ giao hàng hoặc tên người nhận có thể không cần đưa vào không gian trạng thái của phép kiểm tra đó.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách phân biệt |
|---|---|
| Xem miền giá trị là tập dữ liệu hiện có | Miền cho biết giá trị nào được phép; tập bản ghi cho biết những tổ hợp nào đang tồn tại. |
| Xem mọi phần tử của tích Descartes đều hợp lệ | Tích Descartes tạo miền tổ hợp; tập hợp hợp lệ thường là tập con thỏa ràng buộc. |
| Dùng tập hợp thay cho bộ có thứ tự | Tập không ghi nhận thứ tự; bản ghi nhiều trường thường cần tuple hoặc cấu trúc tương đương để giữ vị trí trường. |
| Xem trạng thái là một trường đơn lẻ trong mọi hệ thống | Trạng thái có thể là bộ nhiều thành phần; phải giữ mọi giá trị ảnh hưởng đến hành vi tương lai. |
| Đồng nhất tập trạng thái với trạng thái đạt tới | S gồm trạng thái hợp lệ theo mô hình; Reach gồm trạng thái có đường đi từ trạng thái đầu. |
| Gọi mọi quan hệ chuyển là hàm | Một trạng thái có thể có nhiều trạng thái kế tiếp; khi đó dùng quan hệ chuyển. |
| Chỉ thử vài đường chạy để kết luận bất biến | Cần chứng minh bất biến đúng ở trạng thái đầu và được bảo toàn qua mọi chuyển tiếp hợp lệ. |
| Bỏ qua kích thước tích miền | Số tổ hợp có thể tăng rất nhanh khi thêm thành phần trạng thái. |

## 13. Tự kiểm tra

**Câu 1.** Nếu \(UserId=\{u_1,u_2\}\), \(Role=\{reader,admin\}\) và \(Status=\{active,locked\}\), có bao nhiêu bộ bản ghi trong miền \(UserId\times Role\times Status\)?

**Gợi ý:** Có \(2\times2\times2=8\) bộ tổ hợp trước khi áp dụng các ràng buộc nghiệp vụ.

**Câu 2.** Vì sao tập bản ghi hợp lệ thường là tập con của tích Descartes?

**Gợi ý:** Tích Descartes chứa mọi tổ hợp giá trị theo miền trường; ràng buộc nghiệp vụ có thể loại bỏ những tổ hợp không hợp lệ.

**Câu 3.** Với ba tính năng bật/tắt độc lập, tập cấu hình có bao nhiêu phần tử?

**Gợi ý:** Có \(2^3=8\) tập con của tập ba tính năng.

**Câu 4.** Phân biệt tập trạng thái S và tập trạng thái đạt tới Reach.

**Gợi ý:** S là mọi trạng thái được mô hình xem là hợp lệ; Reach chỉ gồm trạng thái có đường đi từ trạng thái ban đầu theo quan hệ chuyển.

**Câu 5.** Khi nào nên dùng hàm chuyển và khi nào nên dùng quan hệ chuyển?

**Gợi ý:** Dùng hàm khi mỗi trạng thái đầu vào xác định đúng một trạng thái tiếp theo. Dùng quan hệ khi có nhiều lựa chọn hoặc không có bước chuyển.

**Câu 6.** Muốn chứng minh một thuộc tính là bất biến trên mọi trạng thái đạt tới, cần chứng minh những gì?

**Gợi ý:** Chứng minh mọi trạng thái ban đầu thỏa thuộc tính và mọi bước chuyển từ trạng thái thỏa thuộc tính đều dẫn đến trạng thái tiếp tục thỏa thuộc tính.

**Câu 7.** Vì sao không gian trạng thái có thể tăng rất nhanh khi thêm biến Boolean?

**Gợi ý:** Mỗi biến Boolean nhân đôi số tổ hợp; với n biến độc lập có \(2^n\) cấu hình.

## 14. Kết nối với các chủ đề tiếp theo

Mô hình hóa bằng tập hợp tạo nền tảng để nghiên cứu quan hệ, hàm và đồ thị. Tập bản ghi là một quan hệ trên tích các miền; quan hệ chuyển là tập con của \(S\times S\); hàm chuyển là trường hợp đặc biệt có đầu ra duy nhất. Không gian trạng thái và bất biến kết nối trực tiếp với chứng minh quy nạp, kiểm chứng chương trình và phân tích thuật toán tìm kiếm.

Khi thiết kế một mô hình, hãy xác định miền dữ liệu trước, mô tả tập bản ghi và các ràng buộc, rồi xác định những giá trị cần thiết để biểu diễn trạng thái. Sau đó, dùng quan hệ chuyển để mô tả hành vi và dùng bất biến để kiểm tra tính đúng đắn. Cách tổ chức này giúp một hệ thống thực tế trở thành cấu trúc toán học có thể phân tích và kiểm chứng.
