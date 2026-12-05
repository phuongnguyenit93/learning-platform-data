# Phân hoạch và các lớp không giao nhau

Khi chia một tập dữ liệu thành các nhóm, ta thường muốn mỗi phần tử thuộc đúng một nhóm: không bị bỏ sót và cũng không xuất hiện ở hai nhóm khác nhau. Một cách chia như vậy được gọi là **phân hoạch**. Các nhóm tạo nên phân hoạch đôi một không giao nhau và hợp của chúng bằng toàn bộ tập ban đầu.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, phân hoạch giúp mô hình hóa việc phân loại dữ liệu, chia miền trạng thái, tổ chức trường hợp và xây dựng các lớp tương đương. Bài học thuộc chương **Tập hợp**, tập trung vào điều kiện của một phân hoạch, ý nghĩa của các khối không giao nhau, cách kiểm tra một cách chia có hợp lệ hay không và mối liên hệ giữa phân hoạch với quan hệ tương đương.

Sau bài học, bạn có thể:

- Xác định một họ tập hợp có phải là phân hoạch của tập đã cho hay không.
- Phân biệt hai tập không giao nhau với hai tập có thể giao nhau.
- Kiểm tra đầy đủ hai yêu cầu: các khối bao phủ tập gốc và đôi một không giao nhau.
- Xây dựng phân hoạch từ một tiêu chí phân loại hoặc một quan hệ tương đương.
- Giải thích các lớp tương đương và dùng chúng để nhóm dữ liệu trong khoa học máy tính.
- So sánh phân hoạch thô hơn, mịn hơn và phát hiện phần tử bị thiếu hoặc bị xếp vào nhiều nhóm.

## 1. Hai tập không giao nhau

Hai tập A và B được gọi là **không giao nhau** (disjoint) nếu chúng không có phần tử chung. Ký hiệu:

\[
A\cap B=\varnothing.
\]

Theo ngôn ngữ logic:

\[
\forall x\;\neg(x\in A\land x\in B).
\]

Nghĩa là không tồn tại phần tử nào vừa thuộc A vừa thuộc B.

Ví dụ, `A={1,3,5}` và `B={2,4,6}` không giao nhau vì một tập chứa các số lẻ, tập kia chứa các số chẵn. Ngược lại, nếu `C={1,2,3}` thì `A∩C={1,3}`, do đó A và C không không giao nhau.

### Các cách kiểm tra hai tập không giao nhau

- Tính giao `A∩B` và kiểm tra kết quả có bằng `∅` hay không.
- Giả sử có `x∈A∩B`, rồi chứng minh điều đó không thể xảy ra.
- Dùng điều kiện phân loại: nếu A chứa phần tử có tính chất P còn B chứa phần tử có tính chất loại trừ P, hai tập không thể có phần tử chung.

Chỉ cần một phần tử chung để bác bỏ tính không giao nhau. Ví dụ, `4∈{2,4,6}` và `4∈{1,4,7}`, nên giao của hai tập này không rỗng.

## 2. Họ tập hợp đôi một không giao nhau

Với một họ tập hợp `A₁,A₂,...,Aₙ`, ta nói chúng **đôi một không giao nhau** (pairwise disjoint) nếu mọi cặp tập khác nhau đều không giao nhau:

\[
\forall i,j\in\{1,\ldots,n\},\quad i\ne j
\Rightarrow A_i\cap A_j=\varnothing.
\]

Ví dụ, ba tập:

\[
A_1=\{1,4\},\qquad A_2=\{2,5\},\qquad A_3=\{3,6\}
\]

đôi một không giao nhau. Mỗi cặp trong ba cặp `(A₁,A₂)`, `(A₁,A₃)`, `(A₂,A₃)` đều có giao rỗng.

Điều kiện đôi một mạnh hơn việc chỉ kiểm tra một số cặp hoặc chỉ kiểm tra giao của các tập liền kề. Nếu có dù chỉ một cặp `Aᵢ,Aⱼ` với `i≠j` có phần tử chung, cả họ không còn đôi một không giao nhau.

### Không giao nhau theo cặp và giao chung

Với ba tập trở lên, cần phân biệt:

- **Đôi một không giao nhau:** mọi cặp tập khác nhau đều có giao rỗng.
- **Giao chung rỗng:** giao của tất cả các tập bằng rỗng.

Điều kiện thứ hai yếu hơn. Chẳng hạn:

\[
A=\{1,2\},\quad B=\{2,3\},\quad C=\{1,3\}.
\]

Ta có `A∩B∩C=∅`, nhưng từng cặp đều có phần tử chung:

\[
A\cap B=\{2\},\quad A\cap C=\{1\},\quad B\cap C=\{3\}.
\]

Vì vậy ba tập này không đôi một không giao nhau. Khi kiểm tra phân hoạch, phải kiểm tra từng cặp khối khác nhau.

## 3. Phân hoạch của một tập hợp

Cho một tập hợp X. Một **phân hoạch** (partition) của X là một họ các tập con không rỗng của X thỏa mãn đồng thời:

1. **Bao phủ:** hợp của tất cả các khối bằng X.
2. **Đôi một không giao nhau:** hai khối khác nhau không có phần tử chung.

Nếu `Π={B₁,B₂,...,Bₙ}` là một phân hoạch của X, ta viết:

\[
\bigcup_{i=1}^{n}B_i=X,
\]

và

\[
\forall i\ne j,\quad B_i\cap B_j=\varnothing.
\]

Mỗi `Bᵢ` được gọi là một **khối** (block) của phân hoạch. Theo định nghĩa thông thường, mọi khối đều không rỗng. Mỗi phần tử của X nằm trong đúng một khối.

### Vì sao cần cả hai điều kiện?

- Nếu chỉ có các khối đôi một không giao nhau, có thể vẫn còn phần tử của X không thuộc khối nào.
- Nếu chỉ có hợp các khối bằng X, một phần tử có thể xuất hiện trong nhiều khối.
- Chỉ khi vừa bao phủ X vừa đôi một không giao nhau, mỗi phần tử mới thuộc chính xác một khối.

Ví dụ, xét `X={1,2,3,4,5,6}`.

Họ tập hợp:

\[
\Pi_1=\big\{\{1,2\},\{3,4\},\{5,6\}\big\}
\]

là một phân hoạch vì ba khối không rỗng, đôi một không giao nhau và hợp của chúng là X.

Họ:

\[
\Pi_2=\big\{\{1,2\},\{3,4\}\big\}
\]

không phải phân hoạch của X vì thiếu 5 và 6. Họ:

\[
\Pi_3=\big\{\{1,2,3\},\{3,4,5,6\}\big\}
\]

cũng không phải phân hoạch vì phần tử 3 nằm trong cả hai khối.

### Cách diễn đạt tương đương bằng “đúng một khối”

Một họ các tập con không rỗng là phân hoạch của X khi và chỉ khi:

\[
\forall x\in X,\quad
\text{có đúng một khối }B\in\Pi\text{ sao cho }x\in B.
\]

Phát biểu này gộp hai điều kiện bao phủ và không giao nhau:

- “Có ít nhất một khối” bảo đảm không bỏ sót phần tử.
- “Có nhiều nhất một khối” bảo đảm không xếp một phần tử vào nhiều khối.

## 4. Ví dụ xây dựng phân hoạch

### Phân loại số nguyên theo tính chẵn lẻ

Xét tập số nguyên `ℤ`. Định nghĩa:

\[
E=\{n\in\mathbb{Z}\mid n\text{ chẵn}\},
\]

\[
O=\{n\in\mathbb{Z}\mid n\text{ lẻ}\}.
\]

Ta có `E∪O=ℤ` vì mỗi số nguyên đều chẵn hoặc lẻ. Đồng thời `E∩O=∅` vì không số nguyên nào vừa chẵn vừa lẻ. Cả E và O đều không rỗng. Do đó:

\[
\Pi=\{E,O\}
\]

là một phân hoạch của `ℤ`.

### Phân loại theo số dư khi chia cho 3

Xét các số nguyên và ba tập:

\[
R_0=\{n\in\mathbb{Z}\mid n\equiv0\pmod3\},
\]

\[
R_1=\{n\in\mathbb{Z}\mid n\equiv1\pmod3\},
\]

\[
R_2=\{n\in\mathbb{Z}\mid n\equiv2\pmod3\}.
\]

Theo phép chia có dư, mỗi số nguyên n có duy nhất một biểu diễn `n=3q+r` với `r∈{0,1,2}`. Vì vậy mỗi số nguyên thuộc đúng một trong ba tập R₀, R₁, R₂. Ba tập này đôi một không giao nhau và hợp bằng `ℤ`, nên chúng tạo thành một phân hoạch.

Ví dụ, `-4=3(-2)+2`, do đó `-4∈R₂`; `0∈R₀`; `7∈R₁`.

### Phân hoạch một tập hữu hạn theo thuộc tính

Cho `X={a,b,c,d,e}` là tập các bản ghi. Giả sử mỗi bản ghi có trường `status` nhận đúng một trong ba giá trị `new`, `active`, `archived`. Ta có thể chia X thành:

\[
B_{new}=\{x\in X\mid status(x)=new\},
\]

\[
B_{active}=\{x\in X\mid status(x)=active\},
\]

\[
B_{archived}=\{x\in X\mid status(x)=archived\}.
\]

Nếu mỗi bản ghi có đúng một trạng thái trong ba trạng thái này, các khối bao phủ X và đôi một không giao nhau. Chúng tạo thành phân hoạch của X, trừ trường hợp một trạng thái không có bản ghi: khi đó khối tương ứng rỗng và cần loại khối rỗng khỏi họ phân hoạch theo định nghĩa thông thường.

Điều kiện “mỗi bản ghi có đúng một trạng thái” rất quan trọng. Nếu một bản ghi có thể đồng thời mang trạng thái `active` và `archived`, các nhóm có thể giao nhau. Nếu có trạng thái khác chưa được liệt kê, hợp các nhóm không bao phủ X.

## 5. Phân hoạch và quan hệ tương đương

Một **quan hệ tương đương** trên X là quan hệ `~` thỏa mãn ba tính chất:

- **Phản xạ:** `x~x` với mọi `x∈X`.
- **Đối xứng:** nếu `x~y` thì `y~x`.
- **Bắc cầu:** nếu `x~y` và `y~z` thì `x~z`.

Với một phần tử `x∈X`, **lớp tương đương** của x là tập tất cả phần tử tương đương với x:

\[
[x]=\{y\in X\mid y\sim x\}.
\]

Các lớp tương đương tạo thành một phân hoạch của X. Mỗi phần tử nằm trong lớp của chính nó do tính phản xạ. Nếu hai lớp có phần tử chung, tính đối xứng và bắc cầu cho thấy chúng thực ra bằng nhau. Mọi phần tử của X thuộc một lớp, nên các lớp bao phủ X và đôi một bằng nhau hoặc không giao nhau. Khi xem các lớp khác nhau như các khối, ta thu được một phân hoạch.

### Ví dụ: cùng phần dư modulo 3

Trên `ℤ`, định nghĩa:

\[
a\sim b\quad\Longleftrightarrow\quad 3\mid(a-b).
\]

Nghĩa là a và b có cùng số dư khi chia cho 3. Quan hệ này là quan hệ tương đương:

- `a-a=0` chia hết cho 3 nên quan hệ có tính phản xạ.
- Nếu `3|(a-b)` thì `3|(b-a)` nên quan hệ có tính đối xứng.
- Nếu `3|(a-b)` và `3|(b-c)` thì `3|(a-c)` nên quan hệ có tính bắc cầu.

Ba lớp tương đương là:

\[
[0]=\{..., -6,-3,0,3,6,9,...\},
\]

\[
[1]=\{..., -5,-2,1,4,7,10,...\},
\]

\[
[2]=\{..., -4,-1,2,5,8,11,...\}.
\]

Chúng chính là các tập R₀, R₁, R₂ đã dùng để phân hoạch số nguyên theo số dư modulo 3.

### Chiều ngược lại: tạo quan hệ tương đương từ phân hoạch

Cho một phân hoạch `Π` của X. Ta định nghĩa:

\[
x\sim y\quad\Longleftrightarrow\quad
\text{x và y nằm trong cùng một khối của }\Pi.
\]

Quan hệ này là quan hệ tương đương:

- Mỗi x nằm trong đúng một khối, nên x cùng khối với chính nó.
- Nếu x cùng khối với y thì y cùng khối với x.
- Nếu x cùng khối với y và y cùng khối với z, cả ba cùng thuộc một khối, nên x cùng khối với z.

Như vậy, có một tương ứng tự nhiên giữa phân hoạch của X và quan hệ tương đương trên X: một phân hoạch xác định quan hệ “cùng khối”, còn một quan hệ tương đương xác định các lớp tương đương.

## 6. Hai cách chia có thể khác nhau như thế nào?

Một tập có thể có nhiều phân hoạch. Các phân hoạch khác nhau phản ánh những tiêu chí nhóm khác nhau.

Ví dụ, với `X={1,2,3,4}`:

\[
\Pi_1=\{\{1,2\},\{3,4\}\},
\]

\[
\Pi_2=\{\{1,3\},\{2,4\}\},
\]

đều là phân hoạch của X nhưng chia phần tử theo cách khác nhau.

### Phân hoạch mịn hơn

Một phân hoạch `Π₁` được gọi là **mịn hơn** (finer) `Π₂` nếu mọi khối của `Π₁` đều nằm trọn trong một khối nào đó của `Π₂`. Khi đó `Π₂` là phân hoạch thô hơn (coarser).

Ví dụ:

\[
\Pi_{fine}=\{\{1\},\{2\},\{3,4\}\},
\]

\[
\Pi_{coarse}=\{\{1,2\},\{3,4\}\}.
\]

Phân hoạch mịn có các khối nhỏ hơn hoặc bằng các khối tương ứng của phân hoạch thô. Mỗi khối mịn phải được chứa trong một khối thô. Hai phân hoạch bằng nhau nếu chúng có cùng các khối.

### Phân hoạch rời rạc và phân hoạch chỉ có một khối

Với X không rỗng, có hai phân hoạch đặc biệt:

- **Phân hoạch rời rạc:** mỗi khối chỉ có một phần tử, `{{x} | x∈X}`.
- **Phân hoạch một khối:** chỉ có khối X, tức `{X}`.

Phân hoạch rời rạc là cách chia mịn nhất: không thể tách một khối đơn phần tử thành các khối không rỗng nhỏ hơn. Phân hoạch một khối là cách chia thô nhất: mọi phần tử nằm trong cùng một nhóm.

Nếu X rỗng, theo quy ước thông thường phân hoạch của X là họ rỗng `∅` (không có khối nào). Không được dùng `{∅}` làm phân hoạch của X, vì phần tử duy nhất của họ đó là khối rỗng, vi phạm điều kiện các khối phải không rỗng.

## 7. Đếm phần tử khi có phân hoạch

Nếu X là tập hữu hạn và `Π={B₁,...,Bₖ}` là phân hoạch của X, vì các khối đôi một không giao nhau nên số phần tử của X bằng tổng số phần tử các khối:

\[
|X|=\sum_{i=1}^{k}|B_i|.
\]

Đẳng thức này hữu ích khi kiểm tra dữ liệu đã được chia nhóm. Nếu tổng số phần tử trong các khối nhỏ hơn |X|, có thể có phần tử bị bỏ sót. Nếu tổng lớn hơn |X|, có thể một phần tử bị đếm nhiều lần do các khối giao nhau hoặc dữ liệu bị lặp trong quá trình đếm.

Ví dụ, X có 20 phần tử và được chia thành ba khối có kích thước 5, 8 và 7. Tổng `5+8+7=20` phù hợp với điều kiện bao phủ và không giao nhau, nhưng chỉ riêng đẳng thức số lượng chưa đủ chứng minh phân hoạch: vẫn cần kiểm tra các khối là tập con của X và đôi một không giao nhau.

Với tập hữu hạn có n phần tử, số cách phân hoạch thành đúng k khối không rỗng được gọi là số Stirling loại hai, ký hiệu `S(n,k)`. Tổng số phân hoạch của một tập n phần tử là số Bell `B_n`. Các số này hữu ích trong tổ hợp và phân tích số cách nhóm đối tượng; ở bài học này, điều quan trọng hơn là hiểu một cách chia hợp lệ phải thỏa hai điều kiện cấu trúc.

## 8. Ứng dụng trong khoa học máy tính

### Chia tập dữ liệu thành các nhóm loại trừ nhau

Trong một hệ thống, ta có thể phân nhóm bản ghi theo một trường có giá trị phân loại duy nhất. Ví dụ, nếu mỗi đơn hàng có đúng một trạng thái trong tập `{pending, paid, shipped, cancelled}`, bốn tập bản ghi tương ứng tạo thành một phân hoạch của toàn bộ tập đơn hàng.

Phân hoạch giúp các phép tổng hợp không đếm trùng. Số đơn hàng theo từng trạng thái có thể cộng lại để ra tổng số đơn hàng, miễn là mọi bản ghi đều có một trạng thái hợp lệ và chỉ một trạng thái tại một thời điểm.

### Phân vùng không gian khóa hoặc dữ liệu

Một hệ thống phân tán có thể chia miền khóa thành các khoảng rời nhau, chẳng hạn:

\[
B_1=[0,99],\quad B_2=[100,199],\quad B_3=[200,299].
\]

Nếu miền khóa là các số nguyên từ 0 đến 299, ba khoảng này bao phủ toàn bộ miền và đôi một không giao nhau. Mỗi khóa được định tuyến đến đúng một phân vùng. Nếu dùng khoảng nửa mở, có thể biểu diễn các vùng liên tiếp thành `[0,100)`, `[100,200)` và `[200,300)` để ranh giới được xử lý nhất quán.

Khi định nghĩa các khoảng, phải thống nhất cận đóng hay cận mở. Nếu cả hai phân vùng cùng nhận khóa 100, sẽ có chồng lấn; nếu cả hai đều loại khóa 100, sẽ có lỗ hổng.

### Lớp tương đương trong cấu trúc dữ liệu

Trong bài toán gom nhóm (grouping), hai đối tượng có thể được xem là tương đương nếu chúng có cùng khóa chuẩn hóa hoặc cùng một đặc tính. Ví dụ, chuỗi được gom không phân biệt chữ hoa và chữ thường có thể dùng quan hệ:

\[
s\sim t\quad\Longleftrightarrow\quad
lower(s)=lower(t).
\]

Các lớp tương đương gom những chuỗi như `"Chat"`, `"CHAT"` và `"chat"` vào cùng một nhóm. Khi quan hệ được định nghĩa đúng là quan hệ tương đương, các lớp tạo thành phân hoạch của tập chuỗi đang xét.

### Disjoint-set / Union-Find

Cấu trúc dữ liệu **Disjoint-set Union (DSU)**, còn gọi là Union-Find, quản lý một tập các phần tử được chia thành những nhóm đôi một không giao nhau. Hai thao tác chính là:

- `find(x)`: tìm đại diện của nhóm chứa x.
- `union(x,y)`: hợp nhất nhóm chứa x và nhóm chứa y.

Mỗi phần tử thuộc đúng một nhóm. Khi hợp nhất hai nhóm khác nhau, số khối của phân hoạch giảm đi một; nếu hai phần tử đã cùng nhóm, cấu trúc không cần thay đổi phân hoạch.

Ví dụ mã giả:

```text
makeSet(x):
    parent[x] = x

find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]

union(x, y):
    rx = find(x)
    ry = find(y)
    if rx != ry:
        parent[ry] = rx
```

Đoạn mã chỉ minh họa ý tưởng. Cài đặt DSU hiệu quả thường bổ sung union by rank/size và path compression. Các tối ưu đó thay đổi cách biểu diễn cây đại diện nhưng vẫn duy trì việc mỗi phần tử thuộc đúng một tập thành phần.

### Kiểm tra tính hợp lệ của một phân loại

Khi dữ liệu được gán vào các nhóm, có thể kiểm tra hai lỗi chính:

- **Thiếu nhóm:** có phần tử của X không thuộc nhóm nào.
- **Gán trùng nhóm:** có phần tử thuộc từ hai nhóm trở lên.

Trong cơ sở dữ liệu, điều kiện phân loại duy nhất có thể được hỗ trợ bằng khóa, ràng buộc và kiểm tra ứng dụng. Tuy nhiên, một trường có nhiều giá trị hoặc cho phép `NULL` cần được xử lý theo đặc tả cụ thể; nếu một bản ghi có thể có nhiều nhãn thì các tập nhãn không nhất thiết tạo thành phân hoạch.

## 9. Quy trình kiểm tra một phân hoạch

Cho tập X và họ tập hợp `Π={B₁,...,Bₖ}`, hãy kiểm tra theo thứ tự:

1. **Miền:** xác định rõ tập gốc X và bảo đảm mọi khối đều là tập con của X.
2. **Không rỗng:** kiểm tra từng khối `Bᵢ≠∅` theo định nghĩa phân hoạch thông thường.
3. **Bao phủ:** tính hoặc chứng minh `B₁∪...∪Bₖ=X`.
4. **Đôi một không giao nhau:** với mọi `i≠j`, kiểm tra `Bᵢ∩Bⱼ=∅`.
5. **Kết luận:** chỉ khi tất cả điều kiện đều đúng, Π mới là phân hoạch của X.

Một cách kiểm tra thực tế khác là chọn từng phần tử x trong X và xác nhận x thuộc đúng một khối. Cách này rất hữu ích khi X hữu hạn và có thể liệt kê.

| Câu hỏi | Lỗi cần phát hiện |
|---|---|
| Mọi phần tử của khối có thuộc X không? | Có phần tử ngoài miền gốc |
| Có phần tử nào của X chưa được xếp nhóm không? | Không bao phủ |
| Có phần tử nào xuất hiện trong hai khối khác nhau không? | Các khối giao nhau |
| Có khối rỗng không? | Vi phạm điều kiện khối không rỗng |
| Mỗi phần tử có đúng một khối không? | Tổng hợp hai điều kiện bao phủ và không giao nhau |

## 10. Bài tập tự kiểm tra

**Bài 1 – Không giao nhau.** Cho `A={1,2,3}`, `B={4,5}` và `C={3,6}`. Cặp tập nào không giao nhau? Tính các giao cần thiết để giải thích.

**Bài 2 – Phân loại phân hoạch.** Với `X={1,2,3,4,5,6}`, xác định họ nào là phân hoạch của X:

\[
\Pi_1=\{\{1,2\},\{3,4\},\{5,6\}\},
\]

\[
\Pi_2=\{\{1,2\},\{2,3\},\{4,5,6\}\},
\]

\[
\Pi_3=\{\{1,2\},\{3,4\}\}.
\]

Với mỗi họ không phải phân hoạch, chỉ ra điều kiện bị vi phạm.

**Bài 3 – Phân hoạch theo số dư.** Chứng minh các lớp số dư modulo 4 tạo thành một phân hoạch của `ℤ`. Liệt kê bốn lớp và xác định lớp chứa `-7`.

**Bài 4 – Quan hệ tương đương.** Trên tập số nguyên, định nghĩa `a~b` khi `5` chia hết `a-b`. Chứng minh đây là quan hệ tương đương và mô tả các lớp tương đương.

**Bài 5 – Phân hoạch mịn hơn.** Cho:

\[
\Pi_1=\{\{1\},\{2\},\{3,4\}\},\qquad
\Pi_2=\{\{1,2\},\{3,4\}\}.
\]

Phân hoạch nào mịn hơn? Giải thích bằng quan hệ bao hàm giữa các khối.

**Bài 6 – Ranh giới phân vùng.** Miền khóa là các số nguyên từ 0 đến 999. Hãy chia miền thành 4 phân vùng có kích thước bằng nhau bằng các khoảng nửa mở. Giải thích vì sao không có khóa bị bỏ sót hoặc được nhận vào hai phân vùng.

**Bài 7 – Union-Find.** Ban đầu có 5 phần tử `{1,2,3,4,5}`, mỗi phần tử ở một nhóm riêng. Thực hiện `union(1,2)`, `union(3,4)` và `union(2,3)`. Liệt kê phân hoạch sau mỗi thao tác và cho biết số khối còn lại.

**Bài tập tổng hợp:** Một nền tảng học tập có tập U gồm tất cả học viên. Học viên được phân loại theo trạng thái tài khoản `active`, `pending` hoặc `suspended`. Hãy định nghĩa ba tập tương ứng, nêu điều kiện trên dữ liệu để chúng tạo thành phân hoạch của U, và đưa ra một ví dụ vi phạm do học viên không có trạng thái hoặc có đồng thời hai trạng thái. Sau đó giải thích cách biểu diễn cùng nhóm bằng một quan hệ tương đương.

Một phân hoạch hợp lệ bảo đảm mỗi phần tử thuộc đúng một khối. Khi xây dựng hoặc kiểm tra cách chia dữ liệu, hãy xác nhận rõ miền gốc, tính bao phủ và tính đôi một không giao nhau; khi các khối xuất phát từ quan hệ tương đương, hãy kiểm tra đủ ba tính chất phản xạ, đối xứng và bắc cầu.
