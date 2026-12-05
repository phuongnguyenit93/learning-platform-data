# Tập có thứ tự và sơ đồ Hasse

Trong nhiều bài toán, ta cần so sánh các đối tượng theo một tiêu chí nhưng không phải lúc nào cũng so sánh được mọi cặp. Ví dụ, một tập quyền có thể bao hàm một tập quyền khác; một số nguyên dương có thể là ước của số khác; một công việc có thể phải hoàn thành trước công việc khác. Những quan hệ này tạo ra một **thứ tự bộ phận**: một số cặp có thể so sánh, một số cặp không thể so sánh, nhưng quan hệ vẫn tuân theo các quy tắc nhất quán.

Một tập hợp đi kèm thứ tự bộ phận được gọi là **tập có thứ tự bộ phận** (partially ordered set, viết tắt là poset). Với tập hữu hạn, **sơ đồ Hasse** là cách biểu diễn trực quan các quan hệ thứ tự quan trọng mà không cần vẽ mọi quan hệ suy ra từ tính bắc cầu.

Bài học thuộc chương **Thứ tự và dàn** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Nội dung tập trung vào định nghĩa thứ tự bộ phận, phân biệt thứ tự bộ phận với thứ tự toàn phần, quan hệ phủ, cách dựng và đọc sơ đồ Hasse, cùng các ứng dụng trong cấu trúc tập hợp và lập lịch phụ thuộc.

Sau bài học, bạn có thể:

- Kiểm tra một quan hệ có phải là thứ tự bộ phận hay không.
- Phân biệt hai phần tử so sánh được và không so sánh được.
- Nhận biết phần tử nhỏ nhất/lớn nhất, tối tiểu/tối đại và các cận.
- Xác định quan hệ phủ và dựng sơ đồ Hasse cho một poset hữu hạn.
- Đọc quan hệ thứ tự từ sơ đồ Hasse mà không nhầm cạnh trực tiếp với quan hệ thứ tự nói chung.
- Dùng poset và sơ đồ Hasse để mô hình hóa bao hàm tập hợp, tính chia hết và phụ thuộc công việc.

## 1. Quan hệ thứ tự bộ phận

Cho tập X và quan hệ hai ngôi `≤` trên X. Quan hệ `≤` là **thứ tự bộ phận** nếu thỏa mãn ba tính chất sau:

1. **Phản xạ:** mỗi phần tử có quan hệ với chính nó.

\[
\forall x\in X,\quad x\le x.
\]

2. **Phản đối xứng:** nếu x đứng trước y và y đứng trước x thì hai phần tử phải bằng nhau.

\[
\forall x,y\in X,\quad
(x\le y\land y\le x)\Rightarrow x=y.
\]

3. **Bắc cầu:** nếu x đứng trước y và y đứng trước z thì x đứng trước z.

\[
\forall x,y,z\in X,\quad
(x\le y\land y\le z)\Rightarrow x\le z.
\]

Một cặp `(X,≤)` thỏa ba tính chất trên được gọi là **poset**. Ký hiệu `≤` chỉ vai trò của quan hệ thứ tự; nó không nhất thiết là phép so sánh số học thông thường.

### Ví dụ: quan hệ bao hàm tập hợp

Với một tập nền U, xét họ các tập con của U và quan hệ `⊆`. Quan hệ này là thứ tự bộ phận:

- `A⊆A` nên có tính phản xạ.
- Nếu `A⊆B` và `B⊆A` thì `A=B`, nên có tính phản đối xứng.
- Nếu `A⊆B` và `B⊆C` thì `A⊆C`, nên có tính bắc cầu.

Do đó `(𝒫(U),⊆)` là một poset, trong đó `𝒫(U)` là tập lũy thừa của U.

### Ví dụ: quan hệ chia hết

Trên tập các số nguyên dương, định nghĩa `a≤_d b` khi a là ước của b, tức tồn tại số nguyên dương k sao cho `b=ka`. Đây là thứ tự bộ phận:

- Mọi số nguyên dương a là ước của chính nó vì `a=1·a`.
- Nếu a là ước của b và b là ước của a thì với a,b dương, hai điều kiện buộc `a=b`.
- Nếu a là ước của b và b là ước của c thì a là ước của c.

Quan hệ này khác thứ tự số học. Chẳng hạn 2 và 3 không so sánh được theo quan hệ chia hết: 2 không là ước của 3 và 3 cũng không là ước của 2.

## 2. Thứ tự bộ phận và thứ tự toàn phần

Hai phần tử x và y trong poset được gọi là **so sánh được** nếu `x≤y` hoặc `y≤x`. Nếu cả hai điều kiện đều sai, chúng **không so sánh được**.

Một thứ tự bộ phận là **thứ tự toàn phần** (total order, linear order) nếu mọi cặp phần tử đều so sánh được:

\[
\forall x,y\in X,\quad x\le y\lor y\le x.
\]

Ví dụ:

- Thứ tự `≤` thông thường trên số nguyên là thứ tự toàn phần.
- Quan hệ bao hàm `⊆` trên `𝒫({a,b})` là thứ tự bộ phận nhưng không toàn phần, vì `{a}` và `{b}` không bao hàm nhau.
- Quan hệ chia hết trên các số nguyên dương là thứ tự bộ phận nhưng không toàn phần, vì 2 và 3 không so sánh được.

Thứ tự toàn phần cho phép đặt mọi phần tử vào một hàng duy nhất. Thứ tự bộ phận cho phép nhiều nhánh: một phần tử có thể đứng trên một phần tử khác theo quan hệ, nhưng không nhất thiết có vị trí so sánh với mọi phần tử còn lại.

### Chuỗi và phản chuỗi

Trong một poset:

- **Chuỗi** (chain) là tập con mà mọi cặp phần tử đều so sánh được. Thứ tự trên chuỗi là thứ tự toàn phần.
- **Phản chuỗi** (antichain) là tập con mà mọi cặp phần tử khác nhau đều không so sánh được.

Trong poset chia hết trên các ước dương của 12, tập `{1,2,4,12}` là một chuỗi vì `1|2`, `2|4`, `4|12`. Tập `{2,3}` là một phản chuỗi vì 2 và 3 không là ước của nhau.

Chuỗi thể hiện một dãy phụ thuộc hoặc thứ tự có thể so sánh; phản chuỗi thể hiện các phần tử độc lập theo quan hệ đang xét.

## 3. Thứ tự nghiêm ngặt và quan hệ phủ

Từ thứ tự bộ phận `≤`, ta định nghĩa thứ tự nghiêm ngặt `<` bằng:

\[
x<y\quad\Longleftrightarrow\quad x\le y\land x\ne y.
\]

Trong poset, `<` có tính bất phản xạ (`x<x` không bao giờ đúng) và bắc cầu. Ta dùng `<` khi nói x nhỏ hơn y nhưng không bằng y.

Một phần tử y được gọi là **phủ** (covers) x nếu:

\[
\boxed{x<y\quad\text{và không tồn tại }z\in X\text{ sao cho }x<z<y.}
\]

Khi y phủ x, ta nói x được y phủ. Quan hệ phủ chỉ giữ những bước thứ tự trực tiếp, không có phần tử trung gian nằm giữa.

Ví dụ, trong thứ tự chia hết trên các ước dương của 12:

- 2 phủ 1 vì `1|2` và không có ước nào của 12 nằm thực sự giữa 1 và 2 theo quan hệ chia hết.
- 4 phủ 2 vì `2|4` và không có phần tử z trong poset sao cho `2|z`, `z|4` nhưng z khác 2 và 4.
- 12 không phủ 2 vì có phần tử trung gian 4: `2|4|12`.

Quan hệ phủ là thành phần cơ bản để dựng sơ đồ Hasse.

## 4. Sơ đồ Hasse là gì?

**Sơ đồ Hasse** (Hasse diagram) là biểu diễn đồ thị của một poset hữu hạn. Mỗi phần tử được vẽ thành một nút. Ta nối hai nút x và y bằng một đoạn thẳng khi phần tử lớn hơn phủ phần tử nhỏ hơn.

Theo quy ước thường dùng:

- Phần tử nhỏ hơn được đặt thấp hơn.
- Phần tử lớn hơn được đặt cao hơn.
- Đường nối giữa hai nút biểu diễn quan hệ phủ.
- Không vẽ mũi tên; hướng từ dưới lên thể hiện chiều tăng của thứ tự.
- Không vẽ vòng lặp phản xạ và không vẽ các cạnh có thể suy ra từ tính bắc cầu.

Do đó, sơ đồ Hasse là biểu diễn rút gọn của thứ tự. Không có cạnh trực tiếp giữa x và z không có nghĩa x và z không có quan hệ; có thể tồn tại một đường đi đi lên từ x đến z qua các phần tử trung gian.

## 5. Ví dụ dựng sơ đồ Hasse: các ước dương của 12

Xét tập:

\[
P=\{1,2,3,4,6,12\}
\]

với quan hệ chia hết `|`. Ta viết `a≤_d b` khi `a|b`.

### Bước 1: xác định các cặp có quan hệ

Vì 1 là ước của mọi phần tử trong P, ta có `1|2`, `1|3`, `1|4`, `1|6` và `1|12`. Ngoài ra:

\[
2|4,\quad 2|6,\quad 2|12,
\]

\[
3|6,\quad 3|12,\quad 4|12,\quad 6|12.
\]

Ta chưa vẽ tất cả các cặp này vì nhiều quan hệ có thể suy ra qua phần tử trung gian.

### Bước 2: giữ lại các quan hệ phủ

Các quan hệ phủ là:

\[
1\prec2,\quad 1\prec3,
\]

\[
2\prec4,\quad 2\prec6,\quad 3\prec6,
\]

\[
4\prec12,\quad 6\prec12.
\]

Không vẽ cạnh `1–4` vì có trung gian 2; không vẽ cạnh `2–12` vì có trung gian 4 hoặc 6; không vẽ cạnh `3–12` vì có trung gian 6.

### Bước 3: đặt các phần tử theo tầng

Một cách bố trí sơ đồ Hasse:

```mermaid
flowchart BT
    one[1] --- two[2]
    one --- three[3]
    two --- four[4]
    two --- six[6]
    three --- six
    four --- twelve[12]
    six --- twelve
```

Mỗi nút ở dưới là ước của các nút được nối ngay phía trên nó. Có thể thay đổi khoảng cách hoặc vị trí ngang của các nút, miễn là giữ đúng quan hệ phủ và hướng tăng từ dưới lên.

### Đọc quan hệ từ sơ đồ

- Có đường đi đi lên từ 1 đến 12, nên `1|12`.
- Có đường đi từ 2 đến 12 qua 4 hoặc qua 6, nên `2|12`.
- Không có đường đi đi lên giữa 2 và 3 theo cả hai chiều, nên hai phần tử không so sánh được.
- 4 và 6 cũng không so sánh được: 4 không là ước của 6 và 6 không là ước của 4.

Đường đi trong sơ đồ Hasse biểu diễn quan hệ thứ tự bắc cầu; một cạnh đơn lẻ chỉ biểu diễn quan hệ phủ.

## 6. Ví dụ sơ đồ Hasse theo quan hệ bao hàm

Xét tập nền `U={a,b}` và poset `(𝒫(U),⊆)`. Tập lũy thừa là:

\[
\mathcal P(U)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Quan hệ bao hàm cho sơ đồ Hasse dạng hình kim cương:

```mermaid
flowchart BT
    empty[∅] --- aonly[{a}]
    empty --- bonly[{b}]
    aonly --- both[{a,b}]
    bonly --- both
```

Tập rỗng nằm dưới cùng vì `∅⊆A` với mọi A. Tập `{a,b}` nằm trên cùng vì mọi tập con của U đều là tập con của `{a,b}`. Hai tập `{a}` và `{b}` không so sánh được vì không tập nào bao hàm tập còn lại.

Sơ đồ này thể hiện rõ cấu trúc phân nhánh của thứ tự bộ phận: từ tập rỗng có thể thêm a hoặc b; sau đó hai nhánh cùng dẫn đến tập `{a,b}`.

## 7. Phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất

Các khái niệm này có vẻ gần nhau nhưng không đồng nghĩa.

Cho poset `(P,≤)`:

- `m` là **phần tử nhỏ nhất** (least/minimum) nếu `m≤x` với mọi `x∈P`.
- `M` là **phần tử lớn nhất** (greatest/maximum) nếu `x≤M` với mọi `x∈P`.
- `m` là **tối tiểu** (minimal) nếu không tồn tại `x∈P` sao cho `x<m`.
- `M` là **tối đại** (maximal) nếu không tồn tại `x∈P` sao cho `M<x`.

Phần tử nhỏ nhất luôn là tối tiểu, nhưng một phần tử tối tiểu không nhất thiết là phần tử nhỏ nhất. Tương tự, phần tử lớn nhất luôn là tối đại, nhưng một phần tử tối đại không nhất thiết là phần tử lớn nhất.

### Ví dụ: một poset có hai phần tử tối tiểu

Xét `P={2,3,6}` với quan hệ chia hết. Ta có:

- 2 và 3 đều tối tiểu vì không có phần tử nào khác trong P là ước của chúng.
- 6 là tối đại vì không có phần tử nào khác trong P là bội của 6.
- Không có phần tử nhỏ nhất: 2 không là ước của 3 và 3 không là ước của 2.
- 6 là phần tử lớn nhất vì 2 và 3 đều là ước của 6.

Ví dụ này cho thấy một poset có thể có nhiều phần tử tối tiểu nhưng không có phần tử nhỏ nhất. Với poset hữu hạn không rỗng, luôn tồn tại ít nhất một phần tử tối tiểu và ít nhất một phần tử tối đại; nhưng không nhất thiết có phần tử nhỏ nhất hoặc lớn nhất.

### Cách đọc trên sơ đồ Hasse

Theo quy ước phần tử lớn hơn nằm cao hơn:

- Nút không có cạnh đi xuống đến nút thấp hơn là phần tử tối tiểu.
- Nút không có cạnh đi lên đến nút cao hơn là phần tử tối đại.
- Phần tử nhỏ nhất, nếu tồn tại, nằm dưới mọi nút và có đường đi đi lên đến mọi phần tử.
- Phần tử lớn nhất, nếu tồn tại, nằm trên mọi nút và có đường đi đi lên từ mọi phần tử.

Một nút ở đáy sơ đồ có thể chỉ là tối tiểu chứ chưa chắc là nhỏ nhất; cần kiểm tra nó có nằm dưới tất cả các nút hay không.

## 8. Cận trên, cận dưới và phần tử biên

Cho tập con `S⊆P` của một poset `(P,≤)`.

- `u∈P` là **cận trên** (upper bound) của S nếu `s≤u` với mọi `s∈S`.
- `l∈P` là **cận dưới** (lower bound) của S nếu `l≤s` với mọi `s∈S`.
- **Cận trên bé nhất** (least upper bound, supremum) là cận trên nhỏ hơn hoặc bằng mọi cận trên khác.
- **Cận dưới lớn nhất** (greatest lower bound, infimum) là cận dưới lớn hơn hoặc bằng mọi cận dưới khác.

Cận trên hoặc cận dưới có thể nằm ngoài S nhưng vẫn thuộc P. Cận trên bé nhất và cận dưới lớn nhất, nếu tồn tại, là duy nhất theo tính phản đối xứng.

Ví dụ, trong poset các ước dương của 12 theo quan hệ chia hết, xét `S={2,3}`:

- 6 và 12 đều là cận trên vì cả 2 và 3 đều là ước của các số đó.
- 6 là cận trên bé nhất vì `6|12` và không có cận trên nào nhỏ hơn 6 theo quan hệ chia hết.
- 1 là cận dưới lớn nhất vì 1 là ước chung của 2 và 3; không có cận dưới nào lớn hơn 1 theo quan hệ này.

Trên sơ đồ Hasse, cận trên của S là nút có đường đi đi lên từ mọi phần tử trong S. Cận trên bé nhất là cận trên nằm thấp nhất theo thứ tự, không nhất thiết là nút có tọa độ hình học thấp nhất nếu sơ đồ được bố trí không chuẩn.

Các khái niệm cận trên bé nhất và cận dưới lớn nhất là nền tảng để nghiên cứu **dàn** (lattice). Một poset là dàn nếu mọi cặp phần tử đều có cận trên bé nhất và cận dưới lớn nhất. Bài học này dùng các khái niệm cận để đọc sơ đồ Hasse; tính chất dàn sẽ được phân tích sâu hơn trong nội dung về cấu trúc dàn.

## 9. Quy trình dựng sơ đồ Hasse

Với một poset hữu hạn `(P,≤)`, hãy thực hiện theo thứ tự:

1. **Kiểm tra quan hệ:** xác nhận phản xạ, phản đối xứng và bắc cầu trên P.
2. **Tìm quan hệ nghiêm ngặt:** xét `x<y` khi `x≤y` và `x≠y`.
3. **Tìm quan hệ phủ:** giữ cặp `x<y` nếu không có z nào nằm giữa x và y.
4. **Đặt tầng:** phần tử thấp hơn ở dưới, phần tử cao hơn ở trên; các phần tử không so sánh được có thể đặt cùng tầng nếu bố cục phù hợp.
5. **Nối cạnh:** nối đúng các cặp quan hệ phủ; không vẽ mũi tên.
6. **Rà soát tính bắc cầu:** nếu một quan hệ đã được thể hiện bằng đường đi, không thêm cạnh trực tiếp giữa hai đầu mút.
7. **Kiểm tra lại:** đọc từ sơ đồ để bảo đảm mọi quan hệ thứ tự ban đầu đều được suy ra bằng đường đi đi lên.

### Mẹo xác định cạnh phủ

Khi xét `x<y`, hãy tìm tất cả phần tử z thỏa `x<z<y`. Nếu có ít nhất một z, không vẽ cạnh trực tiếp x–y. Nếu không có z nào, x và y là một cặp phủ và phải được nối.

Không nên chỉ dựa vào khoảng cách số học hoặc độ dài đoạn thẳng để quyết định có cạnh hay không. Quan hệ phủ phụ thuộc vào các phần tử nằm trong poset, không phụ thuộc vào những đối tượng bên ngoài tập P.

## 10. Ứng dụng trong khoa học máy tính

### Phụ thuộc công việc và thứ tự thực hiện

Giả sử một dự án có các công việc A, B, C, D. Công việc A phải hoàn thành trước B và C; cả B và C phải hoàn thành trước D. Ta có quan hệ:

\[
A<B,\quad A<C,\quad B<D,\quad C<D.
\]

B và C không so sánh được: thứ tự bộ phận không yêu cầu chúng phải có thứ tự trước-sau với nhau. Sơ đồ Hasse có A ở dưới, B và C ở giữa, D ở trên.

Một lịch thực thi hợp lệ có thể là `A, B, C, D` hoặc `A, C, B, D`. Mỗi lịch là một thứ tự toàn phần mở rộng (linear extension) của thứ tự bộ phận ban đầu. Sơ đồ Hasse cho biết những ràng buộc bắt buộc; nó không áp đặt thứ tự cho các công việc độc lập.

Trong hệ thống xây dựng phần mềm, các bước biên dịch, kiểm thử và đóng gói cũng có quan hệ phụ thuộc. Có thể dùng đồ thị có hướng không chu trình (DAG) để biểu diễn thứ tự; một phép sắp xếp topo tạo ra một thứ tự thực hiện thỏa mọi phụ thuộc.

### Bao hàm quyền và tập tính năng

Giả sử mỗi vai trò có một tập quyền. Đặt `R₁≤R₂` khi tập quyền `R₁⊆R₂`. Nếu quyền của vai trò đọc là `{view}`, quyền của vai trò biên tập là `{view,edit}` và quyền quản trị là `{view,edit,delete}`, ta có một chuỗi:

\[
\{view\}\subseteq\{view,edit\}
\subseteq\{view,edit,delete\}.
\]

Nếu có hai vai trò với các quyền `{view,export}` và `{view,edit}`, chúng có thể không so sánh được: mỗi vai trò có một quyền mà vai trò kia không có. Poset giúp biểu diễn quan hệ bao hàm mà không cần gán một điểm số tổng quát cho mọi vai trò.

### Quan hệ chia hết và cấu trúc ước

Sơ đồ Hasse của quan hệ ước số giúp quan sát cách một số được tạo từ các thừa số và các ước trung gian. Đây là nền tảng cho một số bài toán về phân tích thừa số, ước chung và bội chung. Với các số dương, quan hệ chia hết tạo ra một poset; các nút và đường đi cho thấy quan hệ ước số trực tiếp và gián tiếp.

### Trạng thái và mức hoàn thiện

Trong một quy trình, trạng thái x có thể được xem là nhỏ hơn trạng thái y nếu y chứa mọi thông tin hoặc bước hoàn thành đã có trong x. Quan hệ bao hàm trạng thái có thể tạo thành poset. Các trạng thái không thể so sánh được có thể phản ánh hai nhánh tiến triển khác nhau, chẳng hạn hai cấu hình đã hoàn thành những phần việc khác nhau.

## 11. Những lỗi thường gặp

- **Chỉ kiểm tra tính phản xạ và bắc cầu:** còn phải kiểm tra phản đối xứng để có thứ tự bộ phận.
- **Nhầm phản đối xứng với đối xứng:** phản đối xứng không nói rằng `x≤y` kéo theo `y≤x`; nó chỉ yêu cầu nếu cả hai chiều cùng đúng thì x=y.
- **Cho rằng mọi cặp đều phải so sánh được:** điều đó chỉ đúng với thứ tự toàn phần.
- **Vẽ tất cả quan hệ vào sơ đồ Hasse:** sơ đồ chỉ vẽ quan hệ phủ; quan hệ bắc cầu được biểu diễn bằng đường đi.
- **Bỏ cạnh phủ:** nếu không có phần tử trung gian, hai phần tử phải được nối trực tiếp.
- **Nhầm nút tối tiểu với phần tử nhỏ nhất:** tối tiểu chỉ nói không có phần tử thấp hơn nó; nhỏ nhất phải thấp hơn mọi phần tử.
- **Nhầm cận trên với phần tử lớn nhất:** cận trên chỉ cần lớn hơn mọi phần tử trong tập con S đang xét; phần tử lớn nhất phải lớn hơn mọi phần tử của toàn poset P.
- **Dựa vào vị trí hình học thay cho quan hệ:** chiều cao và khoảng cách trong sơ đồ chỉ là cách bố trí; quan hệ được xác định bởi cạnh và đường đi.
- **Quên miền của quan hệ:** cùng một công thức quan hệ có thể có tính chất khác nhau trên các tập nền khác nhau.

## 12. Bài tập tự kiểm tra

**Bài 1 – Kiểm tra thứ tự bộ phận.** Trên tập số nguyên, xét quan hệ `aRb` khi `a≤b` theo thứ tự số học. Chứng minh R phản xạ, phản đối xứng và bắc cầu. Quan hệ này có phải thứ tự toàn phần không?

**Bài 2 – Bao hàm tập hợp.** Với `U={a,b,c}`, xét họ `𝒫(U)` theo quan hệ `⊆`. Cho hai phần tử `{a}` và `{b,c}`. Chúng có so sánh được không? Nêu lý do.

**Bài 3 – Chia hết.** Trên `P={1,2,3,4,6,12}`, dùng quan hệ chia hết. Liệt kê tất cả cặp phủ và giải thích vì sao không có cạnh trực tiếp từ 2 đến 12.

**Bài 4 – Tối tiểu và nhỏ nhất.** Xét `P={2,3,6}` theo quan hệ chia hết. Xác định các phần tử tối tiểu, tối đại, phần tử nhỏ nhất và phần tử lớn nhất (nếu có).

**Bài 5 – Cận.** Trong poset các ước dương của 12 theo quan hệ chia hết, xét `S={2,3}`. Tìm tất cả cận trên trong P, cận trên bé nhất, các cận dưới và cận dưới lớn nhất.

**Bài 6 – Dựng sơ đồ Hasse.** Xét tập `𝒫({a,b})` theo quan hệ bao hàm. Vẽ sơ đồ Hasse, xác định phần tử nhỏ nhất, lớn nhất và hai phần tử không so sánh được.

**Bài 7 – Phụ thuộc công việc.** Một quy trình có các ràng buộc A trước C, B trước C, C trước D và C trước E. Vẽ sơ đồ Hasse và liệt kê hai thứ tự toàn phần hợp lệ. Những cặp công việc nào không bị ràng buộc thứ tự trực tiếp?

**Bài tập tổng hợp:** Một hệ thống cấp quyền có các vai trò với tập quyền `R₁={read}`, `R₂={read,write}`, `R₃={read,export}` và `R₄={read,write,export,admin}`. Định nghĩa quan hệ thứ tự bằng bao hàm tập quyền; kiểm tra đây là poset; dựng sơ đồ Hasse; xác định các cặp không so sánh được; và giải thích vì sao không thể xếp mọi vai trò thành một chuỗi theo mức quyền mà không làm mất thông tin.

Khi đọc hoặc dựng sơ đồ Hasse, hãy bắt đầu từ ba tính chất của thứ tự bộ phận. Sau đó xác định các cặp phủ và chỉ nối những cặp không có phần tử trung gian. Đọc một đường đi đi lên như quan hệ thứ tự được suy ra qua tính bắc cầu; phân biệt rõ các nút tối tiểu/tối đại với phần tử nhỏ nhất/lớn nhất để tránh kết luận sai từ hình vẽ.
