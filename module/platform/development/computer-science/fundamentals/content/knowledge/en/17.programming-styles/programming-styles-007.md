# Lập trình logic và suy luận từ các quan hệ, quy tắc

> **Chương:** Phong cách lập trình  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Hãy tưởng tượng bạn có một cơ sở dữ liệu về các quan hệ gia đình. Bạn biết **Lan là cha/mẹ của Minh**, **Minh là cha/mẹ của An**, nhưng không hề lưu trực tiếp một dòng “Lan là ông/bà của An”. Khi cần truy vấn quan hệ ông/bà–cháu, bạn sẽ làm gì? Một cách là viết vòng lặp để tìm từng cặp quan hệ cha/mẹ rồi nối chúng lại. Cách khác là mô tả **quy tắc**:

> Nếu X là cha/mẹ của Y, và Y là cha/mẹ của Z, thì X là ông/bà của Z.

Từ **sự kiện** đã biết và **quy tắc** ấy, máy tính có thể suy ra quan hệ chưa được lưu trực tiếp. Đây là ý tưởng trung tâm của **lập trình logic** (*logic programming*): thay vì chỉ mô tả tuần tự *làm bước nào trước*, ta mô tả **những quan hệ nào đúng** và yêu cầu bộ máy suy luận **tìm lời giải thỏa các quan hệ đó**.

Các ngôn ngữ như **Prolog** và **Datalog** thể hiện ý tưởng này theo những cách khác nhau. Đừng nhầm lập trình logic với lời hứa rằng máy tính có thể suy ra mọi sự thật: một hệ thống chỉ suy luận được theo **dữ kiện, quy tắc, cơ chế và giả định** đã cung cấp. Thứ tự xét quy tắc, đệ quy và lượng dữ liệu vẫn ảnh hưởng đến khả năng kết thúc và hiệu năng.

Sau bài này, bạn có thể:

1. Phân biệt **sự kiện (*fact*)**, **quy tắc (*rule*)**, **truy vấn (*query*)**, vị từ (*predicate*) và quan hệ.
2. Đọc, viết và diễn giải những câu lệnh Prolog đơn giản với cú pháp chuẩn của các ví dụ trong bài.
3. Giải thích **biến, hạng tử, phép hợp nhất (*unification*)**, phép thế (*substitution*) và ràng buộc bằng nhau.
4. Theo dõi cách chương trình tìm lời giải từ **nhiều mục tiêu kết hợp bằng AND** và các **lựa chọn OR**.
5. Truy vết **suy luận lùi, tìm kiếm và quay lui (*backtracking*)** trên các quan hệ gia đình.
6. Viết quy tắc đệ quy để mô tả **tổ tiên, đường đi, tính bắc cầu** và hiểu các điều kiện cần để suy luận kết thúc.
7. So sánh **suy luận tiến và suy luận lùi**, cùng khác biệt cơ bản giữa Prolog và Datalog.
8. Phân biệt **không chứng minh được** với **đã chứng minh sai**, đặc biệt khi dùng phủ định theo thất bại (*negation as failure*).
9. Nhận diện vai trò của quy tắc logic trong **truy vấn dữ liệu, kiểm tra quyền, phụ thuộc học phần, hệ luật và đồ thị**.
10. Đánh giá giới hạn về **độ phức tạp, tính đúng, dữ liệu thiếu, an toàn và khả năng diễn giải lời giải**.

## 1. Lập trình logic nhìn bài toán như một tập quan hệ

Trong lập trình mệnh lệnh (*imperative programming*), ta thường mô tả **một chuỗi thay đổi trạng thái**:

~~~python
parent = [("lan", "minh"), ("minh", "an")]
answer = []

for ancestor, middle in parent:
    for p, descendant in parent:
        if middle == p:
            answer.append((ancestor, descendant))

assert ("lan", "an") in answer
~~~

Đây là một cách nối hai bước quan hệ cha/mẹ bằng vòng lặp. Nó phụ thuộc vào việc người lập trình chọn **cách duyệt**, cách lưu quan hệ và nơi ghi kết quả.

Trong lập trình logic, ta có thể viết **quan hệ và luật suy ra quan hệ mới**:

~~~prolog
parent(lan, minh).
parent(minh, an).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Một truy vấn:

~~~prolog
?- grandparent(lan, an).
true.
~~~

hoặc:

~~~prolog
?- grandparent(X, an).
X = lan.
~~~

Trong đoạn mã Prolog, **hai dòng `parent` là dữ kiện**, còn `grandparent` là **quy tắc suy luận**. Bộ máy không được cho trước một bản ghi `grandparent(lan,an)`; nó tìm ra bằng cách thỏa **hai mục tiêu cha/mẹ**.

### 1.1. Hai phong cách không phủ định nhau

Lập trình logic không có nghĩa mọi chương trình mệnh lệnh đều sai hoặc không thể diễn đạt quan hệ. Một chương trình Python có thể suy luận quan hệ bằng cách tìm kiếm và nối dữ liệu; một chương trình Prolog vẫn dùng **thuật toán thực thi, bộ nhớ, ngăn xếp và thứ tự tìm kiếm** bên dưới.

Điểm khác nhau là **giao diện diễn đạt vấn đề**:

| Cách nhìn | Câu hỏi người lập trình trả lời | Ví dụ |
|---|---|---|
| Mệnh lệnh | Phải thao tác dữ liệu theo những bước nào? | Duyệt hai vòng, so sánh khóa nối |
| Hàm | Dữ liệu đầu vào được biến đổi thành kết quả ra sao? | `grandparents(parent_pairs)` trả tập cặp |
| Logic | Quan hệ nào được coi là đúng, và điều kiện nào làm quan hệ khác đúng? | `grandparent(X,Z) :- parent(X,Y), parent(Y,Z)` |

Trong hệ thống thực tế, có thể kết hợp cả ba: dữ liệu lấy từ CSDL, quy tắc logic suy ra kết quả, lớp ứng dụng mệnh lệnh xử lý HTTP, xác thực và ghi nhật ký.

### 1.2. Mô tả cái gì đúng và tìm cách chứng minh

Một chương trình logic gồm **cơ sở tri thức** (*knowledge base*, KB) và cơ chế giải truy vấn. Cơ sở tri thức chứa dữ kiện, quy tắc và đôi khi ràng buộc. Truy vấn yêu cầu:

- **Kiểm tra có lời giải không?** `grandparent(lan,an)`.
- **Tìm giá trị chưa biết.** `grandparent(X,an)`.
- **Liệt kê nhiều lời giải.** `grandparent(lan,Z)`.
- **Kết hợp điều kiện.** Tìm X vừa là cha/mẹ vừa là người có một người con nữ.

Ngữ nghĩa chính xác phụ thuộc hệ thống. Trong phần Prolog, ví dụ dùng mô hình các **mệnh đề Horn xác định** và cách tìm lời giải chuẩn của Prolog; trong phần Datalog, ta sẽ dùng **ngữ nghĩa tập hợp và điểm bất động** trên miền dữ liệu hữu hạn.

## 2. Từ vị từ tới quan hệ: hiểu điều đang được khẳng định

Một **vị từ** (*predicate*) biểu diễn một thuộc tính hoặc quan hệ. Ví dụ:

~~~prolog
student(an).
parent(lan, minh).
enrolled(an, algorithms).
~~~

Các vị từ lần lượt có:

- `student/1`: một đối số, biểu diễn thuộc tính “là sinh viên”.
- `parent/2`: hai đối số, biểu diễn quan hệ “là cha/mẹ của”.
- `enrolled/2`: hai đối số, biểu diễn quan hệ “đã ghi danh học phần”.

Ký hiệu **`name/arity`** dùng trong Prolog phân biệt vị từ bằng **tên** và **số lượng đối số**. Ví dụ `parent/2` và `parent/3` là những định danh vị từ khác nhau, không chỉ là hai cách viết cùng một quan hệ.

### 2.1. Thứ tự đối số là một phần của ý nghĩa

Với quy ước:

~~~prolog
parent(Parent, Child).
~~~

dữ kiện:

~~~prolog
parent(lan, minh).
~~~

nghĩa là **Lan là cha/mẹ của Minh**, không phải Minh là cha/mẹ của Lan. Đảo đối số sẽ thay đổi ý nghĩa.

| Biểu thức | Cách đọc |
|---|---|
| `parent(lan,minh)` | Lan là cha/mẹ của Minh |
| `parent(minh,lan)` | Minh là cha/mẹ của Lan |
| `parent(X,minh)` | Tìm X là cha/mẹ của Minh |
| `parent(lan,Y)` | Tìm Y là con của Lan |
| `parent(X,Y)` | Tìm mọi cặp cha/mẹ–con |

Để làm việc đúng, người viết cần **quy định vai trò đối số** và dùng nhất quán trong mọi quy tắc. Đôi khi đổi tên vị từ hoặc thêm tài liệu một dòng giúp tránh việc đọc nhầm quan hệ.

### 2.2. Quan hệ như một tập các bộ

Về mặt toán học, `parent/2` có thể được xem như **một tập các cặp có thứ tự**:

\[
Parent=\{(lan,minh),(lan,mai),(minh,an)\}.
\]

Khi hỏi `parent(lan,X)`, ta đang tìm những giá trị X sao cho:

\[
(lan,X)\in Parent.
\]

Đây là cầu nối giữa lập trình logic với **toán học quan hệ, logic vị từ và cơ sở dữ liệu quan hệ**. Tuy nhiên, một chương trình Prolog tiêu chuẩn có thể đưa ra **nhiều lần cùng một lời giải** nếu có nhiều con đường chứng minh; mô hình quan hệ dưới dạng **tập hợp** không tự phản ánh số lần lời giải được sinh khi backtracking.

## 3. Ba thành phần cơ bản: fact, rule và query

Hãy dùng cơ sở tri thức sau làm ví dụ xuyên suốt. Tên người được viết bằng **atom chữ thường**, mang tính minh họa và không liên quan đến dữ liệu cá nhân thật:

~~~prolog
% Dữ kiện:
parent(son, lan).
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).

female(lan).
female(mai).
male(son).
male(minh).
male(an).
male(binh).

% Quy tắc:
child(Child, Parent) :-
    parent(Parent, Child).

grandparent(Grandparent, Grandchild) :-
    parent(Grandparent, Middle),
    parent(Middle, Grandchild).

sibling(A, B) :-
    parent(P, A),
    parent(P, B),
    dif(A, B).
~~~

Ví dụ sử dụng cú pháp phù hợp với **SWI-Prolog** và nhiều hệ Prolog hỗ trợ `dif/2`. Không chạy chương trình trong quá trình biên soạn bài; các kết quả truy vấn dưới đây là **kết quả suy luận dự kiến** từ các mệnh đề đã cho.

### 3.1. Fact — sự kiện được khẳng định

~~~prolog
parent(lan, minh).
~~~

Dòng này khẳng định một quan hệ **cụ thể**, không có biến và kết thúc bằng dấu `.`. Ta gọi nó là một **fact**. Trong mô hình nhập môn, fact là điều mà cơ sở tri thức coi là đúng; nó không tự bảo đảm người nhập fact đã xác minh đúng sự thật ngoài đời.

### 3.2. Rule — quy tắc tạo suy luận

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Ta đọc **`:-`** là “đúng nếu”. Bên trái gọi là **đầu** (*head*), bên phải là **thân** (*body*). Quy tắc này diễn đạt:

> Với mọi X, Y, Z, nếu X là cha/mẹ của Y và Y là cha/mẹ của Z, thì X là ông/bà của Z.

Thân có **hai mục tiêu**, phân cách bằng dấu phẩy, mang nghĩa **hội** (*conjunction*, AND): cả hai phải cùng được thỏa bởi **những phép thế biến tương thích**.

### 3.3. Query — câu hỏi gửi đến bộ máy suy luận

~~~prolog
?- parent(lan, minh).
true.
~~~

Ký hiệu `?-` thể hiện **truy vấn** trong trình tương tác Prolog, không phải một fact đưa vào file. Truy vấn có thể dùng biến:

~~~prolog
?- parent(lan, X).
X = minh ;
X = mai.
~~~

Dấu `;` khi người dùng nhập trong phiên tương tác có thể được dùng để **yêu cầu lời giải kế tiếp**. Hình thức in kết quả, dấu nhắc và dấu kết thúc phụ thuộc môi trường Prolog. Dãy đáp án bên trên giả định thứ tự fact như ví dụ.

### 3.4. Thêm nhiều quy tắc cho cùng vị từ

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

Đây là **hai cách có thể chứng minh `ancestor(A,D)`**:

1. A là cha/mẹ trực tiếp của D.
2. A là cha/mẹ của một người M, và M là tổ tiên của D.

Hai mệnh đề cùng đầu `ancestor/2` đóng vai trò **lựa chọn** (*disjunction*, OR) theo ngữ nghĩa mệnh đề Horn: muốn chứng minh một quan hệ tổ tiên, đủ tìm **một** cách chứng minh thành công.

## 4. Cú pháp Prolog: atom, biến, số và hạng tử

Lập trình logic có cú pháp cụ thể. Đối với Prolog thông dụng:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Atom** | `lan`, `minh`, `algorithms` | Ký hiệu cụ thể, thường bắt đầu chữ thường |
| **Biến** | `X`, `Parent`, `_Tmp` | Đại lượng chưa biết, tên bắt đầu bằng chữ hoa hoặc `_` |
| **Biến vô danh** | `_` | Một biến mới không cần theo dõi giá trị mỗi khi xuất hiện |
| **Số** | `3`, `42` | Hạng tử số theo ngữ nghĩa hệ thống |
| **Hạng tử ghép** | `person(lan,30)` | Tên hàm tử và các đối số |
| **Danh sách** | `[a,b,c]` | Cú pháp danh sách Prolog |
| **Mệnh đề** | `parent(lan,minh).` | Dữ kiện hoặc luật kết thúc bằng dấu chấm |

**Chữ hoa khác chữ thường**:

~~~prolog
parent(lan, minh).   % lan và minh là hai atom
parent(Lan, Minh).   % Lan và Minh là hai biến
~~~

Dòng thứ hai trong truy vấn **không nói riêng về Lan và Minh**, mà tìm mọi cặp thỏa quan hệ `parent/2`. Trong Prolog, viết hoa một tên có thể làm thay đổi hẳn ý nghĩa chương trình.

### 4.1. Phân biệt cùng biến với các biến khác nhau

~~~prolog
parent(X, X).
~~~

Hai vị trí dùng **cùng biến X**, nên câu hỏi tìm người vừa là cha/mẹ vừa là con **của chính mình**. Với tập fact ở mục 3, không có lời giải.

Trong khi đó:

~~~prolog
parent(X, Y).
~~~

X và Y là hai biến khác nhau, có thể nhận hai atom khác nhau khi tìm lời giải.

### 4.2. Biến vô danh `_`

~~~prolog
has_child(Person) :-
    parent(Person, _).
~~~

Ta chỉ cần biết Person có **ít nhất một** người con; danh tính người con không cần dùng tiếp. Mỗi lần xuất hiện `_` là một **biến vô danh mới**, không bị ràng buộc chung với một dấu `_` khác:

~~~prolog
some_pair :-
    parent(_, _).
~~~

Quy tắc này hỏi có **bất kỳ** quan hệ cha/mẹ–con nào không, không yêu cầu hai chỗ `_` phải bằng nhau.

**Chú ý:** tên như `_X` là một biến có tên, nếu lặp lại nhiều lần trong cùng mệnh đề thì **vẫn chỉ cùng một biến**; nó không giống các dấu `_` vô danh đứng riêng.

### 4.3. Phạm vi của biến

Mỗi mệnh đề có **phạm vi biến riêng**. Biến X trong:

~~~prolog
ancestor(X, Z) :- parent(X, Z).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).
~~~

không phải một ô nhớ toàn cục dùng chung cho cả hai mệnh đề. Khi Prolog thử một mệnh đề mới, các biến của mệnh đề ấy được **đổi tên mới về mặt logic** (*standardizing apart*) để không xung đột với các lần dùng khác.

### 4.4. Dấu phẩy, dấu chấm và dấu chấm phẩy

- `.`: **kết thúc mệnh đề**.
- `,`: **AND** giữa các mục tiêu.
- `;`: biểu diễn **OR** bên trong biểu thức mục tiêu Prolog, đồng thời thường là cách người dùng tương tác yêu cầu lời giải tiếp theo.
- `:-`: ngăn cách **đầu** và **thân** của quy tắc.
- `?- `: ký hiệu một **truy vấn** trong phiên tương tác hoặc trong một số cách viết giải thích.

Trong giai đoạn đầu, viết **mỗi cách suy luận thành một mệnh đề riêng** thường rõ hơn dùng nhiều dấu `;` lồng nhau, vì precedence của toán tử Prolog có thể gây nhầm khi trộn AND/OR.

## 5. Logic mệnh đề Horn và ý nghĩa của quy tắc

Trong logic vị từ, một quy tắc như:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

có thể đọc theo công thức:

\[
\forall X,Y,Z:
\bigl(parent(X,Y)\land parent(Y,Z)\bigr)
\Rightarrow grandparent(X,Z).
\]

Đây là dạng **mệnh đề Horn xác định** (*definite Horn clause*): có một kết luận dương, và thân là hội các điều kiện dương. Những chương trình chỉ có fact và các quy tắc dạng này có một ngữ nghĩa logic thuận tiện, thường mô tả bằng **mô hình Herbrand nhỏ nhất** cho những giả định tiêu chuẩn.

### 5.1. Quy tắc là kéo theo một chiều

Từ:

\[
parent(X,Y)\land parent(Y,Z)\Rightarrow grandparent(X,Z)
\]

ta **không** được đảo thành:

\[
grandparent(X,Z)\Rightarrow parent(X,Y)\land parent(Y,Z)
\]

như một sự thật độc lập khi chưa biết Y hoặc chưa có quy tắc tương ứng. Quy tắc Horn là **kéo theo**, không tự đồng nghĩa với một phép tương đương hai chiều.

Trong một chương trình logic đóng dùng chỉ những mệnh đề đã cung cấp để tính các hệ quả, một quan hệ có thể được hiểu theo các cách chứng minh được mô tả bởi các quy tắc; nhưng vẫn phải phân biệt **định nghĩa vận hành của vị từ** với **đẳng thức logic hai chiều** trong một đặc tả rộng hơn.

### 5.2. Biến ở đầu và biến chỉ xuất hiện trong thân

Trong:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

X và Z là các giá trị cần xác định cho kết luận. Y là **một nhân chứng trung gian**: chỉ cần tồn tại Y thỏa cả hai quan hệ.

Đối với truy vấn `grandparent(lan,an)`, Y có thể được chọn là **minh**. Ta không phải trả Y cho người dùng trừ khi truy vấn trực tiếp yêu cầu tìm giá trị trung gian hoặc mô hình cung cấp một cách giải thích chứng minh.

### 5.3. Tập fact ban đầu và tập hệ quả

Nếu có:

~~~prolog
parent(lan, minh).
parent(minh, an).
~~~

thì các fact `parent` là **dữ kiện cơ sở**. Quy tắc `grandparent` làm `grandparent(lan,an)` trở thành một **hệ quả** có thể chứng minh.

Một bộ máy có thể **tính hệ quả trước** rồi lưu, hoặc **tìm hệ quả khi được hỏi**. Hai chiến lược đó là điểm khác nhau quan trọng giữa **suy luận tiến** và **suy luận lùi**, sẽ được phân tích sau.

## 6. Hợp nhất (*unification*): ghép mục tiêu với dữ kiện/quy tắc

Trong lập trình logic, **hợp nhất** là thao tác tìm một **phép thế biến** khiến hai hạng tử trở thành **giống nhau về cấu trúc**.

Ký hiệu phép thế:

\[
\theta=\{X\mapsto lan,\ Y\mapsto minh\}.
\]

Áp dụng \(\theta\) lên `parent(X,Y)` được `parent(lan,minh)`. Nếu chương trình có fact:

~~~prolog
parent(lan, minh).
~~~

thì mục tiêu:

~~~prolog
parent(X, Y)
~~~

có thể hợp nhất với fact đó và thu được một đáp án:

~~~text
X = lan
Y = minh
~~~

### 6.1. Ví dụ về hợp nhất

| Hai hạng tử | Có thể hợp nhất? | Phép thế / lý do |
|---|---|---|
| `parent(X,minh)`, `parent(lan,minh)` | Có | `X=lan` |
| `f(X,2)`, `f(1,Y)` | Có | `X=1, Y=2` |
| `f(X,X)`, `f(a,a)` | Có | `X=a` |
| `f(X,X)`, `f(a,b)` | Không nếu a khác b | X phải bằng đồng thời a và b |
| `f(X)`, `g(X)` | Không | Khác tên hàm tử |
| `f(X)`, `f(X,Y)` | Không | Khác số đối số |
| `[H|T]`, `[a,b]` | Có | `H=a, T=[b]` |

**Hợp nhất không phải phép tìm chuỗi con.** `f(a)` và `f(a,b)` không hợp nhất dù phần đầu giống nhau, vì **cấu trúc và arity khác nhau**.

### 6.2. Hợp nhất khác phép gán một chiều

Trong Python:

~~~python
x = 3
~~~

là lệnh **gán trạng thái biến x**. Trong Prolog:

~~~prolog
?- X = 3.
X = 3.
~~~

`=/2` là **mục tiêu hợp nhất**, không phải lệnh “ghi đè giá trị” kiểu biến mệnh lệnh. Nếu X đã bị ràng buộc với một hạng tử không tương thích, hợp nhất **thất bại**:

~~~prolog
?- X = 3, X = 4.
false.
~~~

Không có phép gán lại X từ 3 thành 4 trong cùng nhánh chứng minh này.

### 6.3. Occurs check: một chi tiết quan trọng

Trong lý thuyết hợp nhất trên **hạng tử hữu hạn**, không thể gán X bằng một cấu trúc **chứa chính X**, ví dụ:

~~~prolog
X = f(X).
~~~

Vì điều này đòi hỏi một hạng tử vô hạn khi mở rộng X theo định nghĩa thông thường. Việc kiểm tra xem biến có xuất hiện bên trong hạng tử sắp gán gọi là **occurs check**.

Một số Prolog phổ biến **không bật occurs check đầy đủ mặc định** trong hợp nhất thông thường, và có thể cho phép **cấu trúc chu trình** (*rational trees*). Vì thế không nên suy rằng mọi lệnh `X = f(X)` sẽ thất bại giống logic hạng tử hữu hạn ở mọi hệ Prolog.

Trong SWI-Prolog, có thể dùng `unify_with_occurs_check/2` khi cần hợp nhất với kiểm tra kiểu này. Bài nhập môn trước hết dùng những ví dụ **hạng tử hữu hạn, không chu trình** để suy luận rõ ràng.

## 7. Từ một truy vấn tới cây chứng minh

Xét các dữ kiện:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Muốn chứng minh:

~~~prolog
?- grandparent(lan, an).
~~~

bộ máy có thể làm như sau:

1. Chọn quy tắc `grandparent(X,Z)`, hợp nhất **X=lan**, **Z=an**.
2. Thân quy tắc tạo hai mục tiêu **`parent(lan,Y)`** và **`parent(Y,an)`**.
3. Tìm một fact thỏa `parent(lan,Y)`; thử **Y=minh**.
4. Với Y=minh, mục tiêu tiếp theo thành `parent(minh,an)`.
5. Có fact tương ứng, nên **mọi mục tiêu trong thân thành công**.
6. Truy vấn `grandparent(lan,an)` được chứng minh từ chương trình.

Sơ đồ cây chứng minh:

~~~text
grandparent(lan, an)
         |
         +--- parent(lan, Y)    [Y = minh]
         |           |
         |           +--- fact parent(lan, minh)
         |
         +--- parent(Y, an)     [Y = minh]
                     |
                     +--- fact parent(minh, an)

=> Cả hai nhánh AND đều được chứng minh
=> grandparent(lan, an) đúng theo cơ sở tri thức
~~~

### 7.1. Tìm biến thay vì chỉ kiểm tra đúng/sai

Nếu truy vấn:

~~~prolog
?- grandparent(lan, Z).
~~~

ta có những đường chứng minh:

- `Y=minh` rồi `Z=an`.
- Quay lui, `Y=mai` rồi `Z=binh`.

Theo thứ tự fact đang dùng, Prolog có thể trình bày:

~~~text
Z = an ;
Z = binh.
~~~

Điều quan trọng là Z không được “gán sẵn” trước khi gọi. **Giải truy vấn là tìm phép thế biến** khiến toàn bộ các điều kiện cùng được thỏa.

### 7.2. Một biến chung đóng vai trò phép nối quan hệ

Trong:

~~~prolog
parent(X, Y),
parent(Y, Z)
~~~

**Y là cùng một biến** ở cả hai mục tiêu. Nó buộc **con** của quan hệ thứ nhất phải đồng thời là **cha/mẹ** của quan hệ thứ hai. Nếu vô tình thay bằng hai biến khác nhau:

~~~prolog
parent(X, Y),
parent(W, Z)
~~~

thì hai quan hệ không còn được nối theo cùng người trung gian; chúng chỉ yêu cầu tồn tại một fact `parent(X,Y)` và một fact `parent(W,Z)` có thể độc lập. Đây là một lỗi mô hình hóa phổ biến khi viết quan hệ nhiều bước.

## 8. AND, OR, backtracking và thứ tự tìm kiếm

Hãy phân biệt hai lớp kết hợp:

- Trong **thân một quy tắc**, `Goal1, Goal2` nghĩa là cần **cả hai mục tiêu** cùng thành công (*AND*).
- Khi một vị từ có **nhiều mệnh đề** có thể được chọn, bộ máy có thể thử **một trong nhiều cách chứng minh** (*OR*).

Ví dụ:

~~~prolog
related(A, B) :-
    parent(A, B).

related(A, B) :-
    parent(B, A).
~~~

`related/2` đúng nếu A là cha/mẹ của B **hoặc** B là cha/mẹ của A. Trong cả hai trường hợp, tên `related` chỉ biểu diễn quan hệ cha/mẹ–con **theo hai hướng**, chưa bao gồm anh chị em hoặc quan hệ họ hàng khác.

### 8.1. Backtracking là gì?

**Quay lui** (*backtracking*) là cách bộ máy thử một lựa chọn; nếu các mục tiêu tiếp theo thất bại, nó **trở lại điểm lựa chọn trước đó**, bỏ những ràng buộc biến được thiết lập trong nhánh thất bại, rồi thử lựa chọn khác.

Giả sử:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).
~~~

và truy vấn:

~~~prolog
?- parent(lan, Y), parent(Y, binh).
~~~

Quá trình dự kiến:

| Bước | Lựa chọn | Mục tiêu còn lại | Kết quả |
|---|---|---|---|
| 1 | `parent(lan,Y)` thử Y=minh | `parent(minh,binh)` | Thất bại |
| 2 | Quay lui về `parent(lan,Y)` | Thử ứng viên khác | Xóa ràng buộc Y=minh ở nhánh cũ |
| 3 | Thử Y=mai | `parent(mai,binh)` | Thành công |
| 4 | Không còn lựa chọn khác | Kết thúc nếu người dùng đã xem hết | Có một phép thế Y=mai |

Điểm mạnh của cách viết logic là **người lập trình mô tả điều kiện**, bộ máy tìm ứng viên và quay lui. Nhưng điều này không có nghĩa backtracking luôn hiệu quả: nhiều lựa chọn lồng nhau có thể tạo **không gian tìm kiếm rất lớn**.

### 8.2. Thứ tự xét mục tiêu có thể ảnh hưởng chi phí

Hai thân:

~~~prolog
answer(X) :-
    large_relation(X, Y),
    restrictive_condition(Y).
~~~

và:

~~~prolog
answer(X) :-
    restrictive_condition(Y),
    large_relation(X, Y).
~~~

có thể tương đương về **lời giải trong một mô hình logic thuần phù hợp**, nhưng Prolog thường thực thi từ trái sang phải; một thứ tự có thể tạo rất nhiều ứng viên Y trước khi lọc, còn thứ tự kia có thể hạn chế miền sớm.

**Không tự khẳng định hai thứ tự luôn hoán đổi được:** với phép tính số học có yêu cầu biến đã gán, phủ định theo thất bại, cut hoặc những thủ tục có tác dụng phụ, đổi thứ tự có thể thay đổi hành vi, phát sinh lỗi hay làm chương trình không kết thúc.

### 8.3. Prolog dùng tìm kiếm nào?

Đối với những Prolog truyền thống như SWI-Prolog khi xử lý các mệnh đề thông thường, chiến lược thực thi cơ bản là:

1. Chọn **mục tiêu bên trái nhất**.
2. Thử các mệnh đề của vị từ theo **thứ tự trong chương trình**.
3. Đi sâu theo **nhánh đang chọn** (*depth-first*).
4. Khi thất bại hoặc cần lời giải khác, **backtrack**.

Đây là một mô hình vận hành hữu ích cho các ví dụ. Các cơ chế đặc biệt như **tabling, coroutining, constraints, cut** và những bộ máy Prolog khác có thể điều chỉnh chiến lược hoặc cách tìm lời giải.

### 8.4. Hai cách suy luận có thể đúng logic nhưng khác vận hành

Ví dụ:

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

Với dữ liệu cha/mẹ hữu hạn, **không có chu trình**, quy tắc cơ sở đặt trước quy tắc đệ quy, truy vấn có thể hoàn thành tốt. Nhưng nếu viết:

~~~prolog
ancestor(A, D) :-
    ancestor(A, M),
    parent(M, D).
~~~

làm **mệnh đề đệ quy đầu tiên**, bộ máy tìm kiếm sâu theo trái thường có nguy cơ gọi `ancestor` lặp lại **trước khi tiêu thụ bất kỳ quan hệ `parent` nào**, khiến truy vấn không kết thúc. Ý nghĩa logic mong muốn có thể tương tự, nhưng trình tự thực thi Prolog không tương đương.

**Bài học:** phân biệt **ngữ nghĩa khai báo** (*điều kiện nào suy ra điều nào*) với **ngữ nghĩa vận hành** (*bộ máy khám phá lời giải theo thứ tự nào*).

## 9. Đệ quy quan hệ: tổ tiên là bao đóng bắc cầu

Quy tắc:

~~~prolog
ancestor(A, D) :-
    parent(A, D).

ancestor(A, D) :-
    parent(A, M),
    ancestor(M, D).
~~~

mô tả quan hệ **tổ tiên một hoặc nhiều thế hệ**.

### 9.1. Vì sao cần hai quy tắc?

Quy tắc đầu là **trường hợp cơ sở**:

\[
parent(A,D)\Rightarrow ancestor(A,D).
\]

Quy tắc thứ hai là **bước đệ quy**:

\[
parent(A,M)\land ancestor(M,D)\Rightarrow ancestor(A,D).
\]

Ta bắt đầu bằng một liên kết cha/mẹ rồi tiếp tục đi theo chuỗi liên kết cha/mẹ, cho đến khi tới người được hỏi. Đó là ví dụ của **bao đóng bắc cầu** (*transitive closure*) đối với quan hệ có hướng `parent`, **không bao gồm tự thân khi không có chu trình**.

### 9.2. Truy vết quan hệ nhiều thế hệ

Với dữ kiện:

~~~prolog
parent(son, lan).
parent(lan, minh).
parent(minh, an).
~~~

để chứng minh `ancestor(son,an)`:

~~~text
ancestor(son, an)
    |
    +-- parent(son, lan)
    |
    +-- ancestor(lan, an)
           |
           +-- parent(lan, minh)
           |
           +-- ancestor(minh, an)
                  |
                  +-- parent(minh, an) [trường hợp cơ sở]
~~~

Đường chứng minh cho thấy **chuỗi nhân chứng** `son → lan → minh → an`.

### 9.3. Cây gia đình và đồ thị không giống nhau

Ví dụ dữ liệu nhỏ trên gần như một cây có hướng từ thế hệ trước sang thế hệ sau. Trong thực tế một người có thể có nhiều quan hệ cha/mẹ đã được ghi nhận, hai nhánh có thể hội tụ tại một người hoặc dữ liệu có lỗi tạo chu trình. Khi đó cấu trúc quan hệ tổng thể là **đồ thị có hướng**, không nhất thiết một cây.

Thuật toán dựa trên quan hệ vẫn dùng được về mặt biểu diễn, nhưng **số lời giải, trùng lặp và tính dừng** cần được phân tích kỹ hơn.

### 9.4. Quy tắc đệ quy cần bảo đảm tiến triển

Nếu dữ liệu thực sự là quan hệ tổ tiên **không có chu trình** và mỗi bước làm giảm số cạnh còn lại tới đích, một chứng minh đường đi hữu hạn có thể kết thúc. Nếu có:

~~~prolog
parent(a, b).
parent(b, a).
~~~

thì các truy vấn tìm **mọi** tổ tiên bằng Prolog DFS thông thường có thể đi qua chu trình `a → b → a → ...` và lặp mãi. **Có quy tắc cơ sở không đủ bảo đảm mọi truy vấn đệ quy đều kết thúc.**

Giải pháp có thể là **lưu tập nút đã thăm, tabling, giới hạn độ sâu, kiểm tra tính phi chu trình** hoặc chọn công cụ suy luận kiểu Datalog có ngữ nghĩa điểm bất động trên tập hữu hạn.

## 10. Quan hệ đường đi trên đồ thị

Không chỉ gia đình mới có quy tắc đệ quy. Xét đồ thị có hướng:

~~~text
a ──→ b ──→ c ──→ d
│                    ^
└────────────────────┘
~~~

Ta khai báo các **cạnh trực tiếp**:

~~~prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, d).
~~~

Và định nghĩa quan hệ **đi tới được** (*reachability*) qua **một hoặc nhiều cạnh**:

~~~prolog
reach(X, Y) :-
    edge(X, Y).

reach(X, Y) :-
    edge(X, Z),
    reach(Z, Y).
~~~

### 10.1. Các kết luận suy ra

| Truy vấn | Kết quả theo dữ liệu | Giải thích |
|---|---|---|
| `reach(a,b)` | Đúng | Cạnh trực tiếp a→b |
| `reach(a,c)` | Đúng | a→b→c |
| `reach(b,d)` | Đúng | b→c→d |
| `reach(a,d)` | Đúng | Có cạnh trực tiếp và đường a→b→c→d |
| `reach(d,a)` | Không chứng minh được trong KB này | Không có đường từ d về a |
| `reach(a,a)` | Không chứng minh được trong KB này | Không có chu trình dẫn về a |

Nếu hỏi `reach(a,d)` trong Prolog, có thể nhận **lời chứng minh qua cạnh trực tiếp** và một **lời chứng minh khác qua b,c**, tùy thứ tự duyệt. **Một cặp `(a,d)` có thể xuất hiện lặp trong quá trình liệt kê** vì có nhiều đường, dù quan hệ đường đi theo ngữ nghĩa tập hợp chỉ chứa một cặp ấy.

### 10.2. Đường đi độ dài 0 có tính hay không?

Quy tắc đã viết mô tả đường đi **ít nhất một cạnh**. Do đó không tự cho `reach(X,X)` đúng với mọi nút X. Nếu muốn tính cả **đường đi rỗng**, phải bổ sung **quy tắc phản xạ** trên miền nút đã xác định, chẳng hạn về mặt khái niệm:

~~~prolog
reach0(X, X) :-
    node(X).

reach0(X, Y) :-
    edge(X, Y).

reach0(X, Y) :-
    edge(X, Z),
    reach0(Z, Y).
~~~

Vị từ `node/1` cần có dữ kiện xác định miền, ví dụ `node(a).`, `node(b).`, `node(c).`, `node(d).`. Nếu không ràng buộc miền, một quy tắc `reach0(X,X).` quá tổng quát có thể suy ra sự thật về **mọi hạng tử**, không chỉ các đỉnh thực sự có trong đồ thị.

### 10.3. Cách đọc đệ quy như bài toán phân rã

Để tìm `reach(X,Y)`, ta có thể hỏi:

1. Có cạnh trực tiếp từ X đến Y không?
2. Nếu không, có đỉnh Z nào với cạnh X→Z và đường đi từ Z đến Y không?

Cách phân rã này giống tư duy thuật toán đệ quy, nhưng thay vì trả lời “gọi hàm nào rồi cộng kết quả”, quy tắc logic trả lời “**điều kiện nào đủ để quan hệ đúng**”.

## 11. Suy luận lùi (*backward chaining*)

**Suy luận lùi** bắt đầu từ **điều cần chứng minh** rồi tìm những giả thiết nào sẽ làm điều đó đúng.

Với câu hỏi:

~~~prolog
?- grandparent(lan, an).
~~~

ta tìm quy tắc có đầu `grandparent`, rồi tạo các mục tiêu con `parent(lan,Y)`, `parent(Y,an)`. Sau đó lại tìm dữ kiện chứng minh các mục tiêu con.

~~~text
MỤC TIÊU: grandparent(lan, an)
        |
        v
Luật: parent(lan, Y) AND parent(Y, an)
        |
        +── Thử Y = minh
        |       |
        |       +── parent(lan, minh) : fact đúng
        |       +── parent(minh, an)  : fact đúng
        |
        v
Mục tiêu ban đầu được chứng minh
~~~

### 11.1. Suy luận lùi hữu ích khi nào?

Khi chỉ có **một vài truy vấn cụ thể** trên một cơ sở tri thức lớn, tìm ngược từ mục tiêu có thể tránh suy ra những quan hệ **không liên quan** đến câu hỏi hiện tại.

Ví dụ, một hệ chuyên gia cần kiểm tra một điều kiện cụ thể để đưa ra quyết định; bộ máy có thể đi ngược từ quyết định cần chứng minh tới các điều kiện cần kiểm tra.

### 11.2. Điểm hạn chế

Suy luận lùi không bảo đảm tiết kiệm trong mọi trường hợp. Nếu có nhiều nhánh lựa chọn, vòng đệ quy hoặc một điều kiện lọc đặt quá muộn, bộ máy có thể thử số lượng lớn nhánh. Nếu cần trả **tất cả** lời giải, việc tìm có thể tốn nhiều thời gian hơn kiểm tra một trường hợp đúng/sai.

Trong Prolog cơ bản, suy luận lùi thường đi cùng **SLD resolution và depth-first backtracking** trên những mệnh đề xác định. Khi có phủ định, ràng buộc hoặc những phần mở rộng khác, cơ chế vận hành cần được giải thích riêng.

## 12. Suy luận tiến (*forward chaining*)

**Suy luận tiến** bắt đầu từ các fact hiện có, tìm những quy tắc đã thỏa thân, rồi **thêm hệ quả mới**. Tiếp tục cho tới khi không suy ra thêm được quan hệ nào trong miền đang xét.

Với đồ thị:

~~~text
edge(a,b)
edge(b,c)
edge(c,d)
edge(a,d)
~~~

và quy tắc `reach`:

~~~datalog
reach(X,Y) :- edge(X,Y).
reach(X,Y) :- edge(X,Z), reach(Z,Y).
~~~

ta có thể tính theo từng vòng:

| Vòng | Quan hệ `reach` mới | Vì sao |
|---|---|---|
| Từ fact trực tiếp | (a,b), (b,c), (c,d), (a,d) | Mỗi cạnh là một đường đi |
| Áp dụng quy tắc đệ quy | (a,c), (b,d) | Ghép thêm một cạnh trước một đường |
| Tiếp tục | Không có cặp mới | (a,d) cũng suy ra qua đường dài, nhưng đã có |

Sau khi không có cặp mới, ta đạt **điểm bất động** (*fixed point*): áp dụng tiếp các quy tắc vẫn cho cùng tập quan hệ.

### 12.1. Vì sao có thể kết thúc trên miền hữu hạn?

Giả sử có V đỉnh, chỉ xét quan hệ hai đối số trên các đỉnh đó. Tổng số cặp có thể có không vượt quá:

\[
V^2.
\]

Nếu:

1. Chỉ thêm fact suy ra mới, không xóa fact cũ.
2. Các quan hệ được lưu theo **ngữ nghĩa tập hợp**, không thêm mãi cùng một bộ trùng lặp.
3. Miền hạng tử hữu hạn và không sinh vô hạn hạng tử mới.

thì số lần thêm **cặp mới** là hữu hạn, quá trình cuối cùng đạt điểm bất động. Đây là một lý do quan trọng khiến các chương trình **Datalog dương, không có hàm tử sinh vô hạn cấu trúc** phù hợp với suy luận tiến trên dữ liệu hữu hạn.

### 12.2. Dữ kiện và hệ quả là hai tập khác nhau

Ví dụ:

~~~text
Fact ban đầu: edge(a,b)
Suy ra:        reach(a,b)
~~~

Không cần ghi `reach(a,b)` như một fact đầu vào. Nó có thể được tạo bởi luật `reach(X,Y) :- edge(X,Y)`.

Một hệ thống có thể **materialize** quan hệ suy ra để truy vấn nhanh hơn, nhưng khi dữ kiện gốc thay đổi nó phải quản lý **việc cập nhật hoặc thu hồi các hệ quả không còn được chứng minh**. Đó là vấn đề duy trì kết quả suy luận, không tự được giải quyết chỉ bằng cách thêm một quy tắc.

### 12.3. Suy luận tiến và lùi: đối chiếu

| Tiêu chí | Suy luận tiến | Suy luận lùi |
|---|---|---|
| Bắt đầu từ | Dữ kiện đã biết | Mục tiêu cần chứng minh |
| Câu hỏi chủ đạo | Từ dữ kiện này suy ra được gì? | Để điều này đúng cần chứng minh gì? |
| Cách dùng điển hình | Tính quan hệ suy ra, materialized view, hệ luật | Trả một truy vấn cụ thể, tra mục tiêu |
| Chi phí tiềm năng | Có thể sinh nhiều hệ quả không dùng tới | Có thể lặp lại tìm kiếm hoặc rơi vào nhánh sâu |
| Cơ chế nhập môn | Lặp áp dụng quy tắc đến điểm bất động | Hợp nhất mục tiêu, giải mục tiêu con |
| Phần cần chú ý | Miền hữu hạn, lưu kết quả, thêm/thu hồi fact | Thứ tự mục tiêu, đệ quy, backtracking |

Không có kiểu suy luận nào luôn tốt hơn. Một hệ thống có thể dùng **cả hai**: tính trước vài quan hệ quan trọng và dùng suy luận lùi trên những quan hệ còn lại.

## 13. Prolog và Datalog: cùng tinh thần, khác giới hạn

**Prolog** là họ ngôn ngữ lập trình logic hỗ trợ hạng tử có cấu trúc, đệ quy, các phép toán xây dựng, hợp nhất và điều khiển tìm kiếm. **Datalog** là ngôn ngữ khai báo về quan hệ, thường gắn với các bài toán truy vấn và suy diễn trên một **miền hữu hạn**.

### 13.1. Điểm giống nhau

Cả hai có thể viết quy tắc dạng:

~~~text
head :- body1, body2, ...
~~~

với cách hiểu “head đúng nếu tất cả mục tiêu ở body cùng thỏa”. Từ các quan hệ cơ sở, ta suy ra quan hệ kết quả qua **phép nối, phép chọn và đệ quy**.

### 13.2. Những khác biệt nên nhớ

| Khía cạnh | Prolog thông dụng | Datalog dương cơ bản |
|---|---|---|
| Phương thức phổ biến | Suy luận lùi với backtracking | Suy luận tiến tới điểm bất động |
| Miền dữ liệu | Có thể dùng hạng tử ghép và danh sách đệ quy | Thường giới hạn để miền hạng tử hữu hạn |
| Trùng lời giải | Có thể sinh nhiều lời giải trùng từ nhiều chứng minh | Quan hệ thường có ngữ nghĩa tập hợp |
| Thứ tự mệnh đề/mục tiêu | Có thể ảnh hưởng tính dừng và hiệu năng rất mạnh | Ngữ nghĩa kết quả dương thường không phụ thuộc thứ tự khai báo |
| Lập trình điều khiển | Có các cơ chế như cut, I/O, xây dựng điều kiện | Tập trung hơn vào truy vấn và quy tắc |
| Đệ quy trên chu trình | DFS không có nhớ có thể không dừng | Điểm bất động trên miền hữu hạn vẫn có thể kết thúc |

Đây là **so sánh ở mức khái niệm**. Prolog có thể sử dụng **tabling** và Datalog có nhiều biến thể hỗ trợ phủ định, số học, tổng hợp hoặc cách đánh giá khác nhau. Không nên coi bảng là quy định tuyệt đối của mọi hệ triển khai.

### 13.3. “Datalog dương” nghĩa là gì?

Trong phần nhập môn, **Datalog dương** chỉ dùng các điều kiện quan hệ **không có phủ định** trong thân quy tắc. Với miền hữu hạn và các quy tắc an toàn, thêm fact đầu vào không thể làm mất một hệ quả dương đã được chứng minh — tính **đơn điệu** (*monotonicity*) quan trọng đối với tính điểm bất động.

Khi đưa **phủ định, tổng hợp hoặc cập nhật dữ liệu** vào, cần bổ sung quy tắc ngữ nghĩa riêng; ta sẽ không giả định mọi tiện ích đó hoạt động giống phần Datalog dương.

## 14. Datalog và điểm bất động nhỏ nhất

Hãy xét ví dụ Datalog minh họa, theo cú pháp phổ biến:

~~~datalog
edge(a,b).
edge(b,c).
edge(c,d).

reach(X,Y) :- edge(X,Y).
reach(X,Y) :- edge(X,Z), reach(Z,Y).
~~~

Giả sử bộ máy tính **tất cả quan hệ `reach` có thể suy ra** từ fact đã cho.

### 14.1. Định nghĩa toán tử hệ quả tức thời

Gọi \(E\) là tập fact `edge`, và \(R\) là tập các cặp `reach` tạm thời đã tìm được. Ta định nghĩa một bước suy diễn:

\[
T(R)=E\ \cup\
\{(x,y)\mid \exists z:\ (x,z)\in E\land(z,y)\in R\}.
\]

Bắt đầu \(R_0=\varnothing\), lặp:

\[
R_{k+1}=T(R_k).
\]

Với tập cạnh \(\{(a,b),(b,c),(c,d)\}\):

\[
\begin{aligned}
R_0&=\varnothing,\\
R_1&=\{(a,b),(b,c),(c,d)\},\\
R_2&=R_1\cup\{(a,c),(b,d)\},\\
R_3&=R_2\cup\{(a,d)\},\\
R_4&=R_3.
\end{aligned}
\]

Ta dừng tại \(R_3\) vì áp dụng thêm quy tắc **không tạo cặp mới**. Đây là **điểm bất động nhỏ nhất** theo phép bao hàm tập hợp thu được từ việc khởi đầu rỗng và liên tục áp dụng quy tắc dương.

### 14.2. Tại sao gọi là “nhỏ nhất”?

Tập quan hệ chứa **tất cả cặp cạnh trực tiếp** và **đóng dưới quy tắc ghép đường đi** có thể lớn hơn tập đường đi thực. Ví dụ thêm những cặp không có căn cứ vào tập R cũng có thể giữ nó đóng dưới phép suy diễn.

Điểm bất động **nhỏ nhất** chỉ chứa những cặp có **chứng minh hữu hạn từ fact và quy tắc**, không tự thêm các quan hệ không có căn cứ. Đó là ngữ nghĩa khai báo tự nhiên cho Datalog dương.

### 14.3. Suy diễn bán ngây thơ (*semi-naive evaluation*)

Nếu ở mỗi vòng ta xét lại toàn bộ fact đã biết, bộ máy có thể lặp nhiều phép nối không tạo kết quả mới. Một cách tối ưu điển hình là chỉ dùng **phần fact vừa mới suy ra** ở vòng trước để tạo hệ quả tiếp theo, rồi hợp nhất vào tập đã có.

Ý tưởng này gọi là **semi-naive evaluation** trong đánh giá Datalog. Nó giảm việc xét lại các kết hợp đã biết, nhưng chi phí cụ thể còn phụ thuộc **số fact, số quy tắc, chiến lược lập chỉ mục và cấu trúc đồ thị**. Không thể suy rằng mọi truy vấn đệ quy đều có thời gian tuyến tính chỉ vì dùng semi-naive.

## 15. Tính đúng và tính đầy đủ của suy luận

Hai thuộc tính quan trọng khi nói “bộ máy suy luận cho kết quả chính xác”:

**Tính đúng (*soundness*):** mọi kết luận được báo là đúng đều thực sự **suy ra từ các fact và quy tắc** theo ngữ nghĩa đã chọn.

**Tính đầy đủ (*completeness*):** mọi kết luận được hệ logic cho phép suy ra đều **có thể được tìm thấy** theo cơ chế suy luận trong phạm vi đã nêu.

### 15.1. Ví dụ sai do quy tắc quá rộng

Giả sử muốn định nghĩa quan hệ ông/bà–cháu nhưng viết:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(W, Z).
~~~

Quy tắc này **không nối Y với W**, nên có thể kết luận X là ông/bà của Z chỉ vì X có **một người con bất kỳ** và Z có **một cha/mẹ bất kỳ**, dù hai người không cùng người trung gian.

Bộ máy Prolog có thể giải hoàn toàn đúng **theo quy tắc sai ấy**. Vấn đề nằm ở **đặc tả quan hệ**, không nhất thiết ở thuật toán hợp nhất. Vì vậy cần phân biệt:

1. **Chương trình có biểu diễn đúng ý định nghiệp vụ không?**
2. **Bộ máy có suy luận đúng từ chương trình đã cho không?**

### 15.2. Tính đầy đủ logic không đồng nhất với việc Prolog DFS luôn dừng

Với các mệnh đề Horn xác định và một quy tắc chọn/search công bằng thích hợp, lý thuyết suy luận có kết quả đầy đủ theo phạm vi của nó. Nhưng một Prolog sử dụng **depth-first search** có thể đi mãi vào một nhánh đệ quy vô hạn và **không bao giờ tới nhánh khác có lời giải**.

Do đó, khi sử dụng Prolog thực tế, cần phân biệt **hệ quả logic tồn tại** với **thứ tự và khả năng bộ máy in ra lời giải**. Tính đúng thường dễ phát biểu hơn tính đầy đủ vận hành nếu chương trình có vòng đệ quy hoặc thủ tục đặc biệt.

### 15.3. Đúng trong cơ sở tri thức chưa chắc đúng ngoài đời

Nếu fact `parent(lan,minh)` được nhập sai, bộ máy có thể suy ra hàng loạt quan hệ tổ tiên **đúng theo dữ liệu sai**. Hệ thống cần kiểm tra **nguồn dữ liệu, quyền thay đổi fact, độ tin cậy và thời điểm hiệu lực**, không chỉ chứng minh rằng quy tắc logic không có lỗi.

## 16. Không chứng minh được khác với chứng minh là sai

Một bẫy tư duy rất quan trọng trong lập trình logic là phân biệt:

1. **Có chứng minh rằng P đúng** từ cơ sở tri thức.
2. **Có chứng minh rằng P sai** từ cơ sở tri thức.
3. **Không có đủ dữ kiện để chứng minh P đúng hoặc sai**.

Trong đời thực và trong **logic thế giới mở** (*open-world assumption*), không tìm thấy thông tin chưa có nghĩa rằng thông tin đó sai.

Ví dụ cơ sở tri thức có:

~~~prolog
parent(lan, minh).
~~~

Ta chưa biết liệu `parent(son,lan)` đúng hay không nếu dữ kiện không ghi. Không nên từ việc **chưa ghi nhận** suy ra rằng **Son chắc chắn không phải cha/mẹ của Lan**.

### 16.1. Giả định thế giới đóng (*closed-world assumption*)

Nhiều hệ thống quy tắc hoặc cơ sở dữ liệu áp dụng cách hiểu:

> Trong phạm vi một quan hệ được xem là đầy đủ, những bộ không thể chứng minh từ dữ liệu và quy tắc sẽ được xử lý như không thuộc quan hệ.

Đó là một dạng **giả định thế giới đóng**. Nó hữu ích khi dữ liệu được quản lý đầy đủ trong một miền xác định, nhưng có thể gây kết luận sai trong miền dữ liệu **không đầy đủ hoặc đang đồng bộ chậm**.

### 16.2. Phủ định theo thất bại trong Prolog

Trong Prolog, toán tử `\+/1` được gọi là **negation as failure** (NAF): `\+ Goal` thành công nếu thử giải `Goal` **thất bại hữu hạn** theo cơ chế gọi đang sử dụng.

Ví dụ:

~~~prolog
parent(lan, minh).
parent(minh, an).

?- \+ parent(lan, minh).
false.

?- \+ parent(an, lan).
true.
~~~

Kết quả `true` ở truy vấn thứ hai chỉ cho biết bộ máy **không tìm được chứng minh `parent(an,lan)` trong cơ sở tri thức này**. Nó không tự trở thành chứng cứ độc lập rằng quan hệ ấy là sai **trong thế giới thật**.

### 16.3. Phủ định trên biến chưa ràng buộc dễ gây nhầm

Giả sử:

~~~prolog
parent(lan, minh).
parent(lan, mai).
~~~

Truy vấn:

~~~prolog
?- \+ parent(lan, X).
false.
~~~

**Không** có nghĩa “hãy liệt kê những X không phải con của Lan”. Nó hỏi **có thất bại khi tìm bất kỳ X nào là con Lan không?** Vì có `minh`, mục tiêu `parent(lan,X)` thành công và phủ định thất bại.

Muốn tìm người trong **một miền hữu hạn đã xác định** không phải con của Lan, cần tạo ứng viên rồi kiểm tra:

~~~prolog
person(son).
person(lan).
person(minh).
person(mai).
person(an).

not_child_of_lan(X) :-
    person(X),
    \+ parent(lan, X).
~~~

Đặt `person(X)` **trước** giúp X được ràng buộc vào những người đã ghi nhận, rồi `\+ parent(lan,X)` kiểm tra trên một giá trị cụ thể. Đây là một truy vấn **theo miền và giả định dữ liệu `parent` đầy đủ trong phạm vi đã chọn**, không phải phép chứng minh phủ định cổ điển đối với mọi người có thể tồn tại.

### 16.4. Phủ định cổ điển và thông tin phủ định tường minh

Trong logic cổ điển, **\(\neg P\)** có nghĩa P sai. Trong nhiều hệ Prolog, `\+ P` mang ý nghĩa vận hành **không chứng minh được P**. Một số ngôn ngữ logic còn hỗ trợ **phủ định tường minh** (*explicit/classical negation*) hoặc logic nhiều giá trị để biểu diễn thông tin “đã biết sai” khác với “chưa biết”.

Khi làm hệ tri thức thật, cần nêu rõ:

- Quan hệ nào được xem là **đầy đủ**?
- Có thể tồn tại dữ liệu **chưa ghi nhận** không?
- Thông tin “không có bản ghi” là **âm tính**, **không biết** hay **không áp dụng**?
- Nếu dữ liệu chưa đồng bộ giữa các dịch vụ, có được suy ra phủ định không?

## 17. Phủ định, đệ quy và phân tầng trong Datalog

Với Datalog dương, việc thêm fact cơ sở chỉ làm tập hệ quả giữ nguyên hoặc tăng; đây là **tính đơn điệu**.

Nếu thêm phủ định:

~~~text
eligible(X) nếu X là sinh viên và KHÔNG bị cấm đăng ký.
~~~

thì việc bổ sung một fact `banned(X)` có thể khiến kết quả `eligible(X)` trước đó **không còn đúng**. Đó là hành vi **không đơn điệu** của một loại truy vấn có phủ định.

### 17.1. Vấn đề đệ quy xuyên phủ định

Nếu có hai quy tắc khái niệm:

~~~text
p(X) đúng nếu q(X) không đúng.
q(X) đúng nếu p(X) không đúng.
~~~

thì việc xác định kết quả chỉ bằng cách “giả định mọi thứ chưa chứng minh là sai” có thể tạo vòng phụ thuộc khó xác định: để biết p phải biết q, để biết q lại phải biết p.

Không nên coi mọi chương trình chứa phủ định đều có một cách suy luận duy nhất và đơn giản. Các ngôn ngữ/hệ thống có thể chọn **stratified negation**, **well-founded semantics**, **stable model semantics** hoặc các chính sách khác, mỗi loại có hợp đồng riêng.

### 17.2. Stratified negation ở mức khái niệm

**Phân tầng** (*stratification*) yêu cầu những phụ thuộc **qua phủ định** đi từ tầng đang tính tới quan hệ đã được xác định ở **tầng thấp hơn**, không tạo chu trình phủ định không hợp lệ.

Ví dụ:

1. Tầng 1: tính tập `student` và `banned` từ fact.
2. Tầng 2: tính `eligible` từ `student` và **phủ định** `banned`.

Khi đó, tầng 2 xét phủ định trên quan hệ `banned` đã có ngữ nghĩa rõ trong phạm vi tính. Tuy nhiên cú pháp cụ thể cho phủ định Datalog **khác nhau theo engine**, nên bài chỉ trình bày **ý tưởng**, không khẳng định một câu lệnh phủ định bất kỳ sẽ chạy giống nhau trên mọi công cụ.

## 18. Hợp nhất khác đánh giá số học: `=`, `is`, `=:=`

Một điểm dễ nhầm trong Prolog là **hạng tử biểu thức số học** và **giá trị phép tính** không giống nhau. Xét:

~~~prolog
?- X = 2 + 3.
X = 2+3.
~~~

Phép `=` **hợp nhất X với hạng tử có cấu trúc `+(2,3)`**. Nó **không tự cộng** thành 5.

Muốn **đánh giá** biểu thức số học:

~~~prolog
?- X is 2 + 3.
X = 5.
~~~

Muốn **so sánh giá trị số học** của hai biểu thức đã có đủ dữ kiện:

~~~prolog
?- 5 =:= 2 + 3.
true.
~~~

### 18.1. Đổi hướng lời gọi chưa chắc hoạt động

~~~prolog
?- X is Y + 1.
~~~

Nếu Y **chưa được gán giá trị số**, nhiều hệ Prolog sẽ phát sinh **instantiation error** thay vì tự suy ra Y từ X. `is/2` đánh giá biểu thức bên phải, không phải một quan hệ số học hai chiều tổng quát.

Đây là ví dụ quan trọng:

> Một quy tắc nhìn có vẻ “quan hệ” chưa chắc hỗ trợ mọi **hướng truy vấn** nếu nó dùng những thủ tục hoặc phép toán yêu cầu đối số đã được ràng buộc.

### 18.2. Phép hợp nhất `=` và đồng nhất hạng tử `==`

Trong Prolog, `=` thử **hợp nhất**, tức có thể gán ràng buộc biến. `==` thường kiểm tra **hai hạng tử có đồng nhất về cấu trúc và biến hiện tại** hay không, không thực hiện hợp nhất mới.

Ví dụ:

~~~prolog
?- X = 3.
X = 3.

?- X == 3.
false.
~~~

Truy vấn thứ hai có một **biến X còn tự do**, nên nó không đồng nhất với atom/số 3. Trong ngữ cảnh một chương trình lớn, kết quả của `==` còn phụ thuộc **biến đã bị ràng buộc trước đó hay chưa**.

### 18.3. Ràng buộc số học (*constraint logic programming*)

Một cách diễn đạt quan hệ số học linh hoạt hơn là dùng hệ **ràng buộc trên miền hữu hạn**, như thư viện `clpfd` trong SWI-Prolog:

~~~prolog
:- use_module(library(clpfd)).

between_three_and_five(X) :-
    X in 1..5,
    X #> 2.
~~~

Truy vấn:

~~~prolog
?- between_three_and_five(X), labeling([], [X]).
X = 3 ;
X = 4 ;
X = 5.
~~~

Ở đây `X in 1..5` và `X #> 2` **giới hạn miền giá trị**; `labeling/2` dùng để **liệt kê những giá trị** thỏa các ràng buộc. Số lượng và thứ tự lời giải có thể phụ thuộc phương pháp gán nhãn và tùy chọn.

### 18.4. Ràng buộc hai biến

~~~prolog
sum_ten_small_first(X, Y) :-
    X in 0..10,
    Y in 0..10,
    X + Y #= 10,
    X #< Y.
~~~

Ta muốn những cặp số nguyên trong \([0,10]\), tổng bằng 10 và X nhỏ hơn Y. Các cặp hợp lệ:

~~~text
(0,10), (1,9), (2,8), (3,7), (4,6)
~~~

Không nhất thiết phải viết vòng lặp tự chọn từng số nếu bộ giải ràng buộc có thể quản lý các miền. Nhưng việc **biểu diễn ràng buộc** không tự thay thế bước **liệt kê hay tìm một lời giải**, và không bảo đảm mọi bài toán ràng buộc đều dễ tính.

### 18.5. Phạm vi của CLP

**Constraint logic programming** kết hợp các quan hệ logic với bộ giải chuyên dụng cho một miền ràng buộc, ví dụ số nguyên hữu hạn, số thực hoặc quan hệ thời gian. Các thư viện có cú pháp, mức hỗ trợ và giới hạn khác nhau; ví dụ `#=/2`, `in/2` nói trên là của **CLP(FD)**, không phải cú pháp chung của Datalog hoặc mọi Prolog.

## 19. Danh sách và đệ quy cấu trúc trong Prolog

Ngoài những quan hệ lưu dưới dạng fact, Prolog có thể định nghĩa quan hệ trên **danh sách** bằng cách xét **danh sách rỗng** và **phần đầu–phần đuôi**.

Trong cú pháp:

~~~prolog
[Head | Tail]
~~~

với danh sách `[a,b,c]`, ta có thể hợp nhất `Head=a` và `Tail=[b,c]`.

### 19.1. Quan hệ “một phần tử thuộc danh sách”

~~~prolog
my_member(X, [X | _]).

my_member(X, [_ | Tail]) :-
    my_member(X, Tail).
~~~

Hai quy tắc có nghĩa:

1. X là phần tử **đầu danh sách**.
2. Hoặc X thuộc **phần đuôi**.

Ví dụ:

~~~prolog
?- my_member(b, [a,b,c]).
true.

?- my_member(X, [a,b,c]).
X = a ;
X = b ;
X = c.
~~~

Đối với danh sách hữu hạn đã biết và không có cấu trúc chu trình, mỗi bước đệ quy trên Tail làm **danh sách ngắn đi**, nên việc tìm lời giải dừng khi chạm danh sách rỗng.

### 19.2. Quan hệ nối danh sách

~~~prolog
my_append([], Ys, Ys).

my_append([X | Xs], Ys, [X | Zs]) :-
    my_append(Xs, Ys, Zs).
~~~

Đọc như một quan hệ ba ngôi:

> `my_append(A,B,C)` đúng nếu C là danh sách thu được khi nối A rồi B.

Ví dụ:

~~~prolog
?- my_append([a,b], [c], Result).
Result = [a,b,c].
~~~

Không chỉ dùng được theo hướng “biết A,B, tìm C”. Khi C đã biết, ta có thể tìm các cách phân tách thành tiền tố/hậu tố:

~~~prolog
?- my_append(Prefix, Suffix, [a,b]).
Prefix = [],     Suffix = [a,b] ;
Prefix = [a],    Suffix = [b] ;
Prefix = [a,b],  Suffix = [].
~~~

Đây là ví dụ về **quan hệ có thể được truy vấn theo nhiều hướng** khi quy tắc được viết phù hợp. Tuy nhiên không nên khẳng định mọi hướng đều luôn kết thúc: `my_append(A,B,C)` với **cả ba biến tự do** có không gian các lời giải danh sách không bị chặn và có thể sinh mãi.

### 19.3. Trùng lời giải và ngữ nghĩa tập hợp

Nếu hỏi:

~~~prolog
?- my_member(X, [a,a]).
X = a ;
X = a.
~~~

Prolog có thể báo **hai lần cùng giá trị X=a** vì phần tử `a` xuất hiện ở hai vị trí. Điều này khác biểu diễn quan hệ thành một **tập hợp đơn giản** chỉ chứa phần tử a một lần.

Khi cần danh sách kết quả phân biệt, có thể thu thập/chuẩn hóa theo tập, ví dụ dùng `setof/3` trong Prolog với các điều kiện phù hợp. Cần chú ý rằng các hàm thu thập có **ngữ nghĩa đối với biến tự do và trường hợp không có lời giải**, không nên dùng chỉ vì muốn “xóa mọi trùng lặp” mà không đọc hợp đồng.

## 20. Đệ quy, chu trình, tabling và điều kiện kết thúc

Lập trình logic rất thuận tiện để định nghĩa **quan hệ đệ quy**, nhưng phải hiểu khi nào các truy vấn **kết thúc**.

### 20.1. Quan hệ truy cập trên đồ thị có chu trình

~~~prolog
edge(a, b).
edge(b, a).

reach(X, Y) :- edge(X, Y).
reach(X, Y) :- edge(X, Z), reach(Z, Y).
~~~

Trên đồ thị này:

- `reach(a,b)` đúng do cạnh a→b.
- `reach(a,a)` đúng do đường a→b→a gồm hai cạnh.
- Có vô số **đường đi dạng walk** khác nhau nếu cho phép lặp cạnh, nhưng tập **cặp đỉnh có đường đi** vẫn hữu hạn.

Một Prolog DFS thông thường có thể liên tục tìm những chứng minh dài hơn qua chu trình, khiến truy vấn liệt kê mọi lời giải **không dừng** hoặc lặp lại cùng cặp kết quả.

### 20.2. Tabling: nhớ các kết quả phụ thuộc

Trong SWI-Prolog, có thể khai báo một vị từ đệ quy dùng **tabling**:

~~~prolog
:- table reach/2.

edge(a, b).
edge(b, a).

reach(X, Y) :-
    edge(X, Y).

reach(X, Y) :-
    edge(X, Z),
    reach(Z, Y).
~~~

Tabling ghi nhớ các **lời gọi con và câu trả lời** theo cơ chế của hệ Prolog, tránh nhiều vòng suy luận lặp và giúp những quan hệ đệ quy với **số trạng thái hữu hạn** được giải theo kiểu điểm bất động.

**Không suy rằng tabling bảo đảm kết thúc mọi chương trình Prolog:** nếu chương trình liên tục **sinh hạng tử mới vô hạn**, dùng các ràng buộc có miền vô hạn hoặc có hiệu ứng đặc biệt, số trạng thái/tập lời giải có thể không hữu hạn.

### 20.3. Tập nút đã thăm và giới hạn độ sâu

Nếu chỉ cần kiểm tra một đường đi, một thuật toán tìm kiếm đồ thị thông thường có thể dùng:

~~~text
visited = {}
queue = [start]

while queue not empty:
    node = remove_next(queue)
    if node == target:
        return true
    for each neighbor of node:
        if neighbor not in visited:
            mark and enqueue neighbor
return false
~~~

Đây là **mã giả BFS**, không phải cú pháp Prolog. Nó minh họa một chiến lược khác: lưu các nút đã xét để tránh quay lại chu trình. Nếu không gian đỉnh hữu hạn và danh sách kề được truy cập thích hợp, BFS có thể chạy trong \(O(V+E)\) cho một truy vấn tìm đường đi.

Sự khác nhau ở đây là: **quy tắc logic phát biểu quan hệ đường đi**, còn **chiến lược đánh giá quan hệ** quyết định có dùng DFS, BFS, tabling, điểm bất động hay một cách khác.

### 20.4. Điều kiện dừng nên là một phần của thiết kế

Trước khi đưa một quy tắc đệ quy vào sản phẩm, hãy hỏi:

- Có **trường hợp cơ sở** không?
- Mỗi bước có tạo tiến triển trong một miền hữu hạn hoặc một độ đo được chặn không?
- Dữ liệu có thể chứa **chu trình** không?
- Truy vấn có yêu cầu **mọi** lời giải hay chỉ **một** lời giải?
- Bộ máy có **tabling/nhớ kết quả** không?
- Có giới hạn tài nguyên nếu dữ liệu độc hại hoặc lỗi không?

Một định nghĩa trông hợp lý về mặt logic vẫn có thể tạo quy trình tìm kiếm không kết thúc khi triển khai.

## 21. Tìm tất cả lời giải, tìm một lời giải và dấu cut

Trong Prolog, một truy vấn có thể có **không, một hoặc nhiều** phép thế biến thỏa. Ba yêu cầu khác nhau:

1. **Kiểm tra tồn tại:** chỉ cần biết có ít nhất một lời giải.
2. **Tìm một lời giải:** cần một phép thế thỏa điều kiện.
3. **Tìm tất cả lời giải:** cần liệt kê hoặc thu thập mọi phép thế trong phạm vi truy vấn.

### 21.1. `once/1` và giới hạn lời giải

Trong SWI-Prolog:

~~~prolog
first_child(Parent, Child) :-
    once(parent(Parent, Child)).
~~~

`once/1` chỉ giữ **lời giải thành công đầu tiên** của mục tiêu đã cho theo chiến lược tìm kiếm. Với fact `parent(lan,minh)` đặt trước `parent(lan,mai)`, `first_child(lan,Child)` thường cho **Child=minh**.

Nhưng “đầu tiên” ở đây là **thứ tự thử luật/fact** của bộ máy, **không phải** nghĩa “người con sinh sớm nhất” nếu dữ liệu không có ngày sinh hoặc quy tắc sắp xếp tương ứng.

### 21.2. Cut (`!`) có thể đổi lời giải

Prolog có toán tử điều khiển `!` gọi là **cut**, dùng để cắt bớt các lựa chọn quay lui theo phạm vi ngữ nghĩa cụ thể. Nó hữu ích trong một số cài đặt, nhưng có thể khiến **kết quả phụ thuộc mạnh vào thứ tự mệnh đề và mục tiêu**.

Không nên dùng cut chỉ để “làm chương trình nhanh hơn” trước khi chứng minh rằng những lựa chọn bị bỏ **không chứa lời giải cần giữ**. Một quy tắc quan hệ có thể đúng khi không dùng cut nhưng mất tính đầy đủ khi thêm cut sai vị trí.

### 21.3. `findall/3` không tự xóa lời giải trùng

Trong SWI-Prolog, kiểu truy vấn:

~~~prolog
?- findall(Child, parent(lan, Child), Children).
Children = [minh, mai].
~~~

thu thập những giá trị của `Child` từ các lời giải. Nếu một mục tiêu sinh cùng lời giải nhiều lần, `findall/3` có thể giữ **nhiều bản sao**, vì nó thu thập các lần thành công, không tự coi kết quả là một tập.

Nếu bài toán muốn **tập phần tử duy nhất**, cần nói rõ cách loại trùng. Nếu muốn **số lần chứng minh**, việc xóa trùng có thể làm mất thông tin; chọn đúng mô hình kết quả cho yêu cầu.

## 22. Độ phức tạp của suy luận logic

**Khai báo vài dòng quy tắc không có nghĩa xử lý có chi phí hằng số.** Chi phí phụ thuộc số fact, cấu trúc chỉ mục, tính đệ quy, thứ tự mục tiêu, cách đánh giá và kích thước kết quả.

### 22.1. Phép nối hai quan hệ

Quy tắc:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

tương ứng **nối quan hệ** `Parent(X,Y)` với `Parent(Y,Z)` trên biến chung Y.

Nếu chỉ có m fact `parent`, một cách đánh giá ngây thơ kiểm tra **mọi cặp fact** có thể xét tới \(m^2\) cặp. Với cấu trúc lập chỉ mục theo người trung gian, hash join hoặc kỹ thuật nối khác, số phép kiểm tra có thể giảm đáng kể, tùy **độ phân bố dữ liệu và số kết quả thực sự**.

Không nên tự gán \(\Theta(m^2)\) cho mọi engine hoặc mọi truy vấn này. Đó là **một cận cho chiến lược xét cặp ngây thơ**, không phải định luật của lập trình logic.

### 22.2. Kích thước kết quả đặt ra chặn dưới

Trong đồ thị có V đỉnh, quan hệ `reach(X,Y)` có thể chứa tới **\(V^2\) cặp** nếu mọi đỉnh đều đi tới được mọi đỉnh, và quan hệ đường đi cho phép X=Y khi có chu trình.

Vì vậy, một yêu cầu **xuất toàn bộ quan hệ reach** có thể phải xuất \(\Theta(V^2)\) bản ghi ngay cả khi việc suy luận được tối ưu. Không thể hứa chi phí \(O(\log V)\) cho việc ghi hàng triệu kết quả.

### 22.3. Backtracking có thể bùng nổ tổ hợp

Giả sử truy vấn có k bước, mỗi bước chọn một trong b lựa chọn độc lập trong trường hợp xấu. Không gian nhánh có thể tăng theo:

\[
b^k.
\]

Một số chiến lược backtracking có thể phải duyệt rất nhiều nhánh trước khi tìm lời giải hoặc chứng minh không có lời giải. Nhưng đây là **minh họa khả năng bùng nổ tìm kiếm**, không phải kết luận rằng mọi chương trình Prolog đều có thời gian \(\Theta(b^k)\).

### 22.4. Chỉ mục, thứ tự truy vấn và tabling

Một hệ thống có thể cải thiện hiệu năng bằng:

- **Lập chỉ mục** các vị từ thường được tra theo đối số.
- **Lọc sớm** những điều kiện có tính chọn lọc cao, nếu việc đổi thứ tự an toàn theo ngữ nghĩa.
- **Tabling/memoization** những mục tiêu đệ quy lặp lại.
- **Semi-naive evaluation** cho suy luận tiến.
- **Giới hạn miền truy vấn** bằng dữ kiện được ràng buộc trước.
- **Đo đạc** trên phân bố dữ liệu thật, kể cả trường hợp thiếu dữ liệu và chu trình.

Những cách này tác động đến **thuật toán thực thi**, không thay đổi ý định **quan hệ logic** của chương trình nếu được áp dụng bằng phép biến đổi bảo toàn ngữ nghĩa.

### 22.5. Tài nguyên, tính dừng và người dùng không tin cậy

Nếu một API cho phép người dùng gửi truy vấn tùy ý tới một bộ máy logic, đầu vào có thể tạo **tìm kiếm rất sâu, bùng nổ lời giải hoặc tiêu hao bộ nhớ**. Cần thiết kế **giới hạn thời gian, số lời giải, mức đệ quy, quyền truy cập dữ liệu và loại vị từ được phép gọi**, không chỉ dựa vào việc truy vấn là “khai báo”.

Đặc biệt, Prolog có những vị từ I/O và meta-call; hệ thống không nên thực thi trực tiếp **mã Prolog tùy ý do người dùng không tin cậy cung cấp** bằng quyền của server nếu chưa có môi trường cách ly và chính sách bảo mật chặt chẽ.

## 23. Ví dụ thực tế: suy luận điều kiện đăng ký học phần

Giả sử một nền tảng học tập có các học phần:

~~~text
fundamentals ───┐
                ├──→ algorithms ───→ systems
logic ──────────┘
~~~

Để học `algorithms`, học viên phải hoàn thành **cả fundamentals lẫn logic**. Để học `systems`, học viên phải hoàn thành `algorithms`. Ta mô hình hóa các quan hệ thay vì viết một chuỗi câu lệnh `if` riêng cho từng người.

### 23.1. Các dữ kiện

~~~prolog
student(anh).
student(binh).

course(fundamentals).
course(logic).
course(algorithms).
course(systems).

prerequisite(fundamentals, algorithms).
prerequisite(logic, algorithms).
prerequisite(algorithms, systems).

completed(anh, fundamentals).
completed(anh, logic).
completed(binh, fundamentals).
~~~

**Quy ước đối số:**

- `prerequisite(Required, Course)`: Required là học phần phải hoàn thành **trước** Course.
- `completed(Student, Course)`: Student đã hoàn thành Course.

**Quan trọng:** chương trình dưới đây là một **mô hình học tập**; nó giả định các dữ kiện `completed/2` có thẩm quyền và danh sách `prerequisite/2` là **đầy đủ**. Nếu có kỳ thi xếp lớp, miễn tiên quyết, điểm tối thiểu, học phần thay thế hoặc lớp đã đủ chỗ thì cần bổ sung quy tắc.

### 23.2. Quy tắc “đủ tiên quyết”

Ta có thể viết:

~~~prolog
all_prerequisites_completed(Student, Course) :-
    student(Student),
    course(Course),
    forall(
        prerequisite(Required, Course),
        completed(Student, Required)
    ).
~~~

Trong SWI-Prolog, `forall(Generator,Test)` kiểm tra rằng **với mỗi** cách `Generator` tạo lời giải, `Test` thành công. Với mỗi quan hệ `prerequisite(Required,Course)`, cần có `completed(Student,Required)`.

**Lưu ý logic:** nếu một học phần **không có tiên quyết**, `Generator` không có lời giải và `forall` thành công theo quy tắc “đúng với mọi phần tử của tập rỗng” (*vacuous truth*). Đây thường là điều ta muốn: học phần nhập môn không yêu cầu tiên quyết.

### 23.3. Quy tắc “được phép đăng ký tiếp”

Giả sử một học viên **không đăng ký lại học phần đã hoàn thành**:

~~~prolog
can_enroll(Student, Course) :-
    student(Student),
    course(Course),
    \+ completed(Student, Course),
    forall(
        prerequisite(Required, Course),
        completed(Student, Required)
    ).
~~~

Đầu quy tắc biểu diễn kết luận; thân quy tắc yêu cầu:

1. Student có trong danh sách học viên.
2. Course có trong danh sách học phần.
3. Student chưa có fact `completed(Student,Course)`.
4. Với **mọi** học phần tiên quyết của Course, Student đã hoàn thành học phần ấy.

Điều kiện phủ định được xét **sau** `student` và `course`, để hai biến đã có giá trị cụ thể khi kiểm tra. Quy tắc sử dụng giả định thế giới đóng đối với `completed` trong phạm vi quản lý của nền tảng.

### 23.4. Truy vấn và lời giải dự kiến

~~~prolog
?- can_enroll(anh, algorithms).
true.

?- can_enroll(binh, algorithms).
false.

?- can_enroll(anh, systems).
false.

?- can_enroll(binh, logic).
true.

?- can_enroll(Student, algorithms).
Student = anh.
~~~

Giải thích:

| Truy vấn | Kết quả | Lý do |
|---|---|---|
| Anh học algorithms | Được | Đã hoàn thành fundamentals và logic |
| Bình học algorithms | Chưa được | Chưa có fact hoàn thành logic |
| Anh học systems | Chưa được | Chưa có fact hoàn thành algorithms |
| Bình học logic | Được | Logic không có tiên quyết, Bình chưa hoàn thành |
| Tìm học viên đủ điều kiện algorithms | Anh | Trong dữ liệu đã cho, chỉ Anh đủ cả hai học phần |

### 23.5. Tính đúng phụ thuộc vào dữ liệu và thời điểm

Nếu fact `completed(binh,logic)` được thêm, kết quả `can_enroll(binh,algorithms)` sẽ đổi thành **đúng** theo mô hình. Nếu fact đó được nhập do nhầm lẫn, hệ thống có thể **cho phép sai** dù quy tắc vẫn chạy đúng.

Trong ứng dụng thật, cần:

- Xác thực người cập nhật kết quả học phần.
- Quy định **thời điểm có hiệu lực** của kết quả hoàn thành.
- Bảo vệ dữ liệu trước các cập nhật đồng thời hoặc bản sao chưa đồng bộ.
- Kiểm tra tình trạng lớp mở, chỉ tiêu và những ràng buộc ngoài tiên quyết tại thời điểm ghi đăng ký.

**Suy luận rằng học viên đủ điều kiện** không đồng nghĩa với **đã ghi nhận đăng ký thành công**. Lớp ứng dụng vẫn phải thực hiện cập nhật trong ranh giới giao dịch phù hợp.

### 23.6. Từ kết luận tới giải thích “vì sao”

Nếu người dùng hỏi “Vì sao Bình chưa học được algorithms?”, chỉ trả `false` là chưa đủ hữu ích. Hệ thống có thể xây một **cây chứng minh/thiếu chứng minh**:

~~~text
can_enroll(binh, algorithms)?
    student(binh)                       : có fact
    course(algorithms)                  : có fact
    completed(binh, algorithms)         : không có
    prerequisites:
       fundamentals → completed(binh,fundamentals) : có
       logic        → completed(binh,logic)        : không có

Kết luận theo KB: chưa đủ điều kiện đăng ký algorithms
Lý do được phát hiện: thiếu fact completed(binh,logic)
~~~

Trong trường hợp thông tin hoàn thành chưa đồng bộ, câu giải thích chính xác về mặt hệ thống nên nói **“chưa ghi nhận học phần logic đã hoàn thành”** thay vì khẳng định chắc chắn học viên **thực sự chưa học xong**. Cách diễn đạt phản ánh **giới hạn tri thức của dữ liệu**.

## 24. Liên hệ với cơ sở dữ liệu và SQL

Về hình thức, fact quan hệ giống các **hàng** trong bảng. Quy tắc có nhiều mục tiêu giống phép **JOIN**, điều kiện bằng nhau và chiếu (*projection*) trong đại số quan hệ.

Giả sử bảng `parent` có hai cột `parent_id` và `child_id`. Một truy vấn tìm ông/bà–cháu:

~~~sql
SELECT
    p1.parent_id AS grandparent_id,
    p2.child_id AS grandchild_id
FROM parent AS p1
JOIN parent AS p2
    ON p1.child_id = p2.parent_id;
~~~

Đối chiếu với quy tắc:

~~~prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Ta thấy:

- `p1.child_id = p2.parent_id` đóng vai trò **biến chung Y**.
- `p1.parent_id` và `p2.child_id` tương ứng **X và Z**.
- Kết quả là các cặp ông/bà–cháu được suy ra từ **hai liên kết cha/mẹ**.

### 24.1. SQL và Datalog khác nhau ở ngữ nghĩa kết quả

SQL mặc định thường dùng **ngữ nghĩa đa tập** (*bag semantics*): những hàng trùng có thể xuất hiện nhiều lần nếu không dùng `DISTINCT` hoặc cơ chế khác. Datalog dương cơ bản thường có **ngữ nghĩa tập hợp**: một bộ quan hệ được xem là một phần tử duy nhất dù có nhiều chứng minh.

Vì vậy, để đối chiếu theo tập quan hệ, đôi khi SQL cần:

~~~sql
SELECT DISTINCT
    p1.parent_id AS grandparent_id,
    p2.child_id AS grandchild_id
FROM parent AS p1
JOIN parent AS p2
    ON p1.child_id = p2.parent_id;
~~~

Điều này không có nghĩa `DISTINCT` luôn nên được thêm vào mọi truy vấn SQL; nó có chi phí và phải phục vụ đúng **ngữ nghĩa kết quả mà ứng dụng cần**.

### 24.2. Truy vấn đệ quy trong hệ quản trị dữ liệu

Để tìm **mọi cặp đỉnh có thể đi tới** từ bảng `edge(source,target)`, một số hệ CSDL quan hệ hỗ trợ **recursive common table expressions**:

~~~sql
WITH RECURSIVE reach(source, target) AS (
    SELECT source, target FROM edge

    UNION

    SELECT r.source, e.target
    FROM reach AS r
    JOIN edge AS e
        ON r.target = e.source
)
SELECT source, target FROM reach;
~~~

Trong ngữ nghĩa quan hệ với `UNION` loại trùng, phần cơ sở lấy cạnh trực tiếp; phần đệ quy nối đường đã biết với một cạnh tiếp theo. Với đồ thị hữu hạn và cách triển khai tuân thủ khả năng đệ quy tương ứng, nó tính ra quan hệ đường đi tương tự Datalog `reach`.

**Chú ý tính di động:** cú pháp, hạn mức đệ quy, tối ưu và cách dừng trên chu trình khác nhau giữa các hệ quản trị. `UNION ALL` không loại trùng giống `UNION`, nên trên đồ thị có chu trình có thể làm sinh lặp hàng vô hạn trong những thiết kế truy vấn không có điều kiện dừng khác.

### 24.3. CSDL giúp lưu dữ kiện, bộ quy tắc giúp suy luận

Tách rõ:

- **Dữ kiện:** lưu trong bảng, tệp cấu hình, sự kiện hoặc bộ nhớ.
- **Quy tắc:** được viết trong logic/Datalog/SQL, ngôn ngữ ứng dụng hoặc một rule engine.
- **Cập nhật:** thao tác có trạng thái, phải xử lý quyền, giao dịch và đồng thời.
- **Suy luận:** biến dữ kiện hiện có thành những hệ quả theo đặc tả.

Một truy vấn logic đúng không tự bảo vệ **tính nguyên tử của việc ghi**. Nếu kết quả suy luận được dùng để quyết định cấp quyền hoặc trừ tồn kho, cần kiểm tra tính hiện hành của dữ liệu trong ranh giới nghiệp vụ thích hợp.

## 25. Liên hệ với hệ điều hành, mạng và kiểm soát quyền

### 25.1. Quy tắc phân quyền đơn giản

Ví dụ một ứng dụng có người dùng và vai trò:

~~~prolog
has_role(alice, editor).
has_role(bob, viewer).

grants(editor, read).
grants(editor, edit).
grants(viewer, read).

can_do(User, Action) :-
    has_role(User, Role),
    grants(Role, Action).
~~~

Theo cơ sở tri thức này:

~~~prolog
?- can_do(alice, edit).
true.

?- can_do(bob, edit).
false.

?- can_do(bob, read).
true.
~~~

Đây là phiên bản **rất nhỏ của phân quyền theo vai trò** (*role-based access control*, RBAC). Trong hệ thống thật, thường còn cần:

- **Tài nguyên cụ thể:** người dùng có thể sửa tệp A nhưng không được sửa tệp B.
- **Ngữ cảnh:** quyền có thể phụ thuộc tổ chức, dự án, thời điểm hoặc tình trạng tài nguyên.
- **Ưu tiên deny/allow:** phải quy định xử lý khi có các quy tắc chồng chéo.
- **Nhận dạng:** fact `has_role` phải đến từ nguồn tin cậy.
- **Tính mới của dữ liệu:** quyền vừa bị thu hồi có được áp dụng ngay không?

Không được lấy một quy tắc `can_do` mẫu rồi dùng trực tiếp làm **hệ thống phân quyền sản xuất** mà không thiết kế các yếu tố ấy.

### 25.2. Phân quyền tại ranh giới hệ điều hành hoặc dịch vụ

Một chương trình có thể suy luận rằng người dùng “được phép đọc một tệp” theo bộ quy tắc ứng dụng, nhưng hệ điều hành còn có **quyền truy cập tệp** và các cơ chế bảo vệ riêng. Nếu ứng dụng chạy bằng một tài khoản có đặc quyền cao, chỉ một quy tắc sai trong ứng dụng có thể dẫn tới đọc dữ liệu vượt quyền.

Vì vậy cần **phòng thủ nhiều tầng**: quy tắc nghiệp vụ đúng, quyền hệ điều hành tối thiểu, xác thực danh tính và kiểm tra quyền ở API. Lập trình logic giúp diễn đạt phần chính sách **có cấu trúc và có thể kiểm tra**, không thay thế các lớp bảo vệ bên dưới.

### 25.3. Quy tắc trên dữ liệu từ nhiều dịch vụ

Giả sử dịch vụ A có danh sách nhân viên, dịch vụ B có nhóm dự án, dịch vụ C có quyền tài nguyên. Một quy tắc “được đọc tài liệu nếu là thành viên nhóm của dự án” phụ thuộc vào **dữ liệu từ nhiều nguồn**.

Vấn đề cần giải quyết không chỉ là phép nối quan hệ:

- Một dịch vụ trả kết quả **cũ** trong khi dịch vụ khác đã cập nhật.
- Một quyền có thể bị thu hồi giữa **kiểm tra** và **thực thi**.
- Mạng có thể timeout hoặc trả một phần dữ liệu.
- Một fact vắng mặt có thể là **chưa đồng bộ**, không phải phủ định.

Hệ thống phải xác định **mốc nhất quán**, cơ chế cache, phương án khi thiếu dữ liệu và nguồn thẩm quyền. Không nên để một truy vấn logic “đúng trên snapshot cũ” tự động tạo ra quyết định an ninh mới không kiểm tra.

### 25.4. Rule engine và khả năng giải thích

Đối với một quy tắc đủ điều kiện, không chỉ cần kết quả **đúng/sai**, đôi khi cần cung cấp:

- Những **fact cụ thể** được dùng.
- Những **quy tắc** đã áp dụng.
- **Đường suy luận** từ fact đến kết luận.
- Fact nào **chưa có** hoặc quy tắc nào thất bại.
- Nguồn, phiên bản và thời điểm hiệu lực của dữ liệu.

Đây là hướng thiết kế **giải thích nguồn gốc kết luận** (*provenance*). Tuy nhiên, “có cây chứng minh” không đồng nghĩa “kết luận được chứng minh theo chân lý ngoài đời”, nếu đầu vào sai hoặc quy tắc thiếu.

## 26. Những lỗi tư duy thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách sửa |
|---|---|---|
| “Rule chỉ là một hàm Python viết cách khác.” | Rule mô tả quan hệ, có thể có nhiều hướng truy vấn | Xem đầu–thân, biến và tập lời giải |
| “Fact là sự thật ngoài đời đã được xác minh.” | Fact chỉ là điều cơ sở tri thức khẳng định | Xem nguồn, độ tin cậy và thời điểm hiệu lực |
| “Đảo thứ tự đối số không ảnh hưởng.” | `parent(A,B)` và `parent(B,A)` khác nhau | Ghi rõ vai trò mỗi vị trí |
| “Tên chữ hoa trong Prolog là một atom.” | Tên bắt đầu chữ hoa thường là biến | Dùng atom chữ thường và biến chữ hoa đúng ý |
| “Hai dấu `_` luôn cùng một biến.” | Mỗi `_` là biến vô danh mới | Dùng biến có tên nếu cần ràng buộc chung |
| “Phép `=` là gán lại như Python.” | `=` hợp nhất hạng tử | Phân biệt hợp nhất và cập nhật trạng thái |
| “`X = 2+3` cho X=5.” | `=` không đánh giá số học | Dùng `is` hoặc ràng buộc số học thích hợp |
| “Trong thân quy tắc, mỗi biến cùng tên là độc lập.” | Cùng tên trong một mệnh đề chỉ cùng biến | Dùng biến chung để nối quan hệ |
| “Có một fact thích hợp thì cả thân quy tắc đúng.” | Nhiều mục tiêu nối bằng dấu phẩy đều phải thỏa | Kiểm tra mọi điều kiện AND |
| “Mọi lời giải Prolog đều duy nhất.” | Có thể nhiều đường chứng minh hoặc fact trùng | Chọn ngữ nghĩa tập/danh sách tùy nhu cầu |
| “Quay lui luôn tìm được đáp án nếu nó tồn tại.” | DFS có thể kẹt trong nhánh đệ quy vô hạn | Kiểm tra tính dừng, tabling, chiến lược tìm |
| “Đã có trường hợp cơ sở thì đệ quy luôn kết thúc.” | Chu trình hoặc lời gọi không tiến triển vẫn có thể lặp | Xem đồ thị và đại lượng tiến triển |
| “Không có fact nghĩa là đã chứng minh phủ định.” | Dữ liệu có thể thiếu hoặc chưa đồng bộ | Phân biệt open world, closed world, NAF |
| “`\+ p(X)` sẽ liệt kê mọi X không thỏa p.” | Với biến tự do, NAF kiểm tra thất bại tồn tại theo cách gọi | Ràng buộc miền/biến trước khi phủ định |
| “Prolog và Datalog là một thứ.” | Cơ chế, hạng tử và ngữ nghĩa kết quả thường khác | Nêu engine và phạm vi quy tắc |
| “Suy luận tiến luôn hiệu quả hơn lùi.” | Có thể sinh nhiều hệ quả không cần | Chọn theo truy vấn, dữ liệu và thuật toán |
| “Mọi lời chứng minh quan hệ là duy nhất.” | Một cặp có thể có nhiều đường suy diễn | Tách quan hệ kết quả và provenance |
| “Có quyền theo rule thì ghi DB chắc chắn hợp lệ.” | Quyết định và cập nhật có thể bị xen kẽ | Bảo vệ ở ranh giới ghi/giao dịch |
| “Chỉ vài dòng logic nên chi phí O(1).” | Backtracking, JOIN, đệ quy có thể rất tốn | Phân tích số fact, mục tiêu và lời giải |
| “Cho người dùng gửi quy tắc tùy ý là an toàn.” | Truy vấn có thể gọi I/O hoặc tiêu hao tài nguyên | Giới hạn ngôn ngữ, quyền và ngân sách |

## 27. Quy trình thiết kế bài toán bằng quan hệ và quy tắc

Khi muốn dùng lập trình logic trong một bài toán thật, không nên bắt đầu bằng cách viết ngay một chuỗi quy tắc đệ quy. Một quy trình có hệ thống:

**Bước 1 — Nêu câu hỏi cần trả lời.** Ví dụ “Ai có thể đăng ký algorithms?”, “Từ A có đường đi tới B không?”, “Người này có quyền sửa tài liệu D không?”. Xác định cần **đúng/sai, một nhân chứng hay toàn bộ lời giải**.

**Bước 2 — Thiết kế các quan hệ cơ sở.** Xác định tên, số đối số và ý nghĩa của từng vị trí:

~~~text
prerequisite(required_course, target_course)
completed(student_id, course_id)
has_role(user_id, role)
grants(role, action)
~~~

**Bước 3 — Xác định miền giá trị và tính đầy đủ.** Các cặp được lấy từ đâu? Có bản ghi thiếu, đồng bộ chậm, thời điểm hiệu lực hoặc quan hệ chưa xác minh không? Nếu dùng phủ định, quan hệ nào được xem là đầy đủ?

**Bước 4 — Viết fact ví dụ.** Chọn một tập dữ kiện nhỏ đủ có trường hợp đúng, sai, thiếu thông tin và có **nhiều lời giải**.

**Bước 5 — Viết quy tắc với biến nối rõ ràng.** Trong mỗi thân, kiểm tra các biến **đóng vai trò nối quan hệ** có thực sự là cùng biến khi cần. Tránh dùng các biến độc lập làm kết luận quá rộng.

**Bước 6 — Phát biểu ngữ nghĩa.** Quy tắc là kéo theo một chiều, có hay không có giả định thế giới đóng, có phép toán số học hay chỉ quan hệ thuần? Trường hợp dữ liệu rỗng có tạo kết luận vacuous truth không?

**Bước 7 — Xem xét đệ quy và tính dừng.** Có chu trình không? Miền hạng tử hữu hạn không? Khi truy vấn mọi lời giải có thể sinh mãi không? Có nên dùng tabling hoặc Datalog không?

**Bước 8 — Lựa chọn chiến lược thực thi.** Dùng Prolog để tìm mục tiêu cụ thể, Datalog để tính quan hệ suy ra, SQL join/recursive CTE trên dữ liệu quan hệ hoặc một thuật toán đồ thị trực tiếp tùy yêu cầu.

**Bước 9 — Kiểm thử kết quả và phản ví dụ.** Kiểm tra đường chứng minh, dữ kiện không liên quan, dữ kiện trùng, chu trình và trường hợp phủ định. So sánh với cách tính độc lập khi có thể.

**Bước 10 — Đánh giá chi phí và an toàn.** Số fact, số cặp kết quả, chiến lược lập chỉ mục, giới hạn đệ quy, timeout, quyền truy cập nguồn dữ liệu và nơi thực hiện cập nhật.

### 27.1. Chọn khi nào dùng phong cách logic

Lập trình logic đặc biệt phù hợp khi:

- Bài toán được mô tả tự nhiên bằng **quan hệ và luật suy diễn**.
- Cần truy vấn theo **nhiều hướng** giữa các đối tượng.
- Cần suy ra **hệ quả bắc cầu** hoặc đóng quan hệ.
- Muốn một số quy tắc dễ **đọc, kiểm tra và thay đổi**.
- Cần **giải thích** vì sao một kết luận được đưa ra bằng các fact và rule.

Phong cách này có thể **không phải lựa chọn tối ưu** khi:

- Công việc chủ yếu là xử lý byte tuần tự hoặc tính toán số học chuyên sâu.
- Cần kiểm soát rất chi tiết **bộ nhớ, thứ tự hiệu ứng và độ trễ thấp**.
- Bộ quy tắc có phủ định/đệ quy phức tạp nhưng không rõ ngữ nghĩa cần áp dụng.
- Một câu truy vấn đơn giản bằng SQL hoặc một vòng lặp nhỏ đã đủ và dễ bảo trì hơn.

Một hệ thống có thể dùng **lập trình logic cho phần chính sách/suy luận**, đồng thời dùng **lập trình hàm hoặc mệnh lệnh** cho xử lý dữ liệu, điều phối giao dịch và I/O.

## 28. Bài tập vận dụng

Hãy thử trả lời từng bài trước khi xem lời giải. Các đoạn Prolog sử dụng **tên atom chữ thường**, **biến chữ hoa**, dấu `.` kết thúc mệnh đề và ngữ nghĩa thông dụng của SWI-Prolog, trừ khi bài ghi rõ Datalog. Các câu trả lời “đúng/sai” đều được hiểu **theo cơ sở tri thức và quy tắc đã cung cấp**, không phải khẳng định về sự thật ngoài đời.

**Bài 1 — Nhận diện fact, rule, query.**

~~~prolog
likes(an, logic).
likes(binh, algorithms).
interested(X) :- likes(X, logic).
?- interested(an).
~~~

Đâu là fact, đâu là rule, đâu là query? Truy vấn có thành công không?

**Bài 2 — Arity và ý nghĩa đối số.** `enrolled(anh,algorithms)` là vị từ có arity bao nhiêu? `enrolled(algorithms,anh)` có ý nghĩa giống nhau không nếu quy ước đối số là `(Student,Course)`?

**Bài 3 — Atom hay biến?** Trong truy vấn `parent(Lan, minh)`, `Lan` là biến hay atom? Nếu muốn truy vấn riêng “Lan có phải là cha/mẹ của Minh không?”, phải viết thế nào?

**Bài 4 — Biến vô danh.** Giải thích khác biệt giữa `parent(X,_)` và `parent(X,X)`. Hai dấu `_` trong cùng một mục tiêu có bắt buộc nhận cùng giá trị không?

**Bài 5 — Quy tắc ông/bà.** Với `parent(lan,minh).` và `parent(minh,an).`, hãy viết một quy tắc `grandparent/2`. Tìm một phép thế chứng minh `grandparent(lan,an)`.

**Bài 6 — Lỗi thiếu biến nối.** Vì sao quy tắc sau có thể trả kết luận sai?

~~~prolog
grandparent(X,Z) :- parent(X,Y), parent(W,Z).
~~~

Viết lại đúng.

**Bài 7 — Hợp nhất đơn giản.** Tìm phép thế để hợp nhất `f(X,2)` với `f(a,Y)`. Có hợp nhất được `f(X)` với `f(X,Y)` không?

**Bài 8 — Cùng biến ở hai vị trí.** Vì sao `pair(X,X)` không hợp nhất được với `pair(a,b)` nếu a và b là hai atom phân biệt?

**Bài 9 — Hợp nhất khác số học.** Kết quả khái niệm của `X = 2+3` và `X is 2+3` khác nhau thế nào?

**Bài 10 — AND, OR.** Trong thân `parent(X,Y),parent(Y,Z)`, dấu phẩy có nghĩa gì? Hai mệnh đề khác nhau cùng định nghĩa `ancestor/2` có quan hệ với nhau ra sao?

**Bài 11 — Backtracking.** Cho:

~~~prolog
parent(lan, minh).
parent(lan, mai).
parent(minh, an).
parent(mai, binh).
~~~

Truy vấn `parent(lan,Y),parent(Y,binh)` thử Y=giá trị nào trước? Vì sao cần quay lui?

**Bài 12 — Nhiều thế hệ.** Dựa trên fact `parent(son,lan)`, `parent(lan,minh)`, `parent(minh,an)` và quy tắc `ancestor/2`, hãy kể đường chứng minh `ancestor(son,an)`.

**Bài 13 — Đệ quy và chu trình.** Nếu có `edge(a,b)` và `edge(b,a)`, quan hệ đường đi một hoặc nhiều cạnh có `reach(a,a)` đúng không? Vì sao truy vấn Prolog liệt kê mọi đường có thể không kết thúc?

**Bài 14 — Đường đi rỗng.** Nếu đồ thị chỉ có cạnh a→b và b→c, `reach(c,c)` có đúng với quy tắc đường đi **ít nhất một cạnh** không? Muốn mọi đỉnh tự đi tới được qua đường dài 0, cần bổ sung nguyên tắc nào?

**Bài 15 — Tính hệ quả tiến.** Với cạnh a→b, b→c và c→d, hãy liệt kê các cặp `reach` sau khi tính bao đóng bắc cầu. Có bao nhiêu cặp khác nhau?

**Bài 16 — Fixed point.** Với miền V đỉnh hữu hạn và quan hệ hai ngôi được lưu theo tập hợp, vì sao Datalog dương không thể thêm mãi **những cặp mới** nếu không sinh hạng tử mới?

**Bài 17 — Thế giới đóng/mở.** Cơ sở tri thức chỉ chứa `parent(lan,minh)`. Không thấy `parent(an,lan)` có đủ căn cứ để nói chắc **An không phải cha/mẹ của Lan trong thế giới thật** không? Giải thích hai giả định.

**Bài 18 — Phủ định với biến tự do.** Nếu có `parent(lan,minh)`, truy vấn `\+ parent(lan,X)` có sinh danh sách những người không là con của Lan không? Làm sao thiết kế đúng hơn khi có tập `person/1` hữu hạn?

**Bài 19 — Mệnh đề phủ định và dữ liệu mới.** Giả sử `can_enroll(X,C)` dựa trên việc **chưa có fact `completed(X,C)`**. Khi bổ sung một fact `completed(anh,algorithms)`, điều gì có thể xảy ra với kết quả `can_enroll(anh,algorithms)`?

**Bài 20 — CLP(FD).** Với `X in 0..10`, `Y in 0..10`, `X+Y #= 10`, `X #< Y`, hãy liệt kê tất cả cặp số nguyên (X,Y) hợp lệ.

**Bài 21 — Danh sách hai hướng.** Với quan hệ `my_append/3` ở mục 19, những cách phân tách `[a,b]` thành `Prefix` và `Suffix` là gì?

**Bài 22 — Kết quả trùng.** Truy vấn `my_member(X,[a,a])` có thể sinh những lời giải nào? Vì sao Datalog theo tập hợp thường nhìn kết quả khác với danh sách lời giải Prolog?

**Bài 23 — Suy luận tiến và lùi.** Nếu chỉ cần hỏi “Lan có phải ông/bà của An không?”, cách tiếp cận nào khởi đầu từ mục tiêu cụ thể? Nếu muốn tính trước mọi quan hệ `reach` trên một đồ thị hữu hạn, cách nào phù hợp?

**Bài 24 — Điều kiện đăng ký.** Theo ví dụ ở mục 23, Anh đã hoàn thành `fundamentals` và `logic`, Bình chỉ hoàn thành `fundamentals`. Ai được đăng ký `algorithms` theo quy tắc đã cho? Nếu thêm fact `completed(binh,logic)`, kết quả thay đổi ra sao?

**Bài 25 — Dữ liệu thiếu.** Một học viên thực tế vừa hoàn thành `logic` nhưng hệ thống chưa ghi fact. Nếu quy tắc NAF từ chối đăng ký, câu giải thích nào chính xác hơn: “chưa ghi nhận hoàn thành” hay “chắc chắn chưa học xong”? Vì sao?

**Bài 26 — Phân quyền.** Với `has_role(bob,viewer)`, `grants(viewer,read)` và không có `grants(viewer,edit)`, `can_do(bob,read)` và `can_do(bob,edit)` thế nào theo KB? Điều gì vẫn phải xác minh trước khi đọc tệp thật?

**Bài 27 — SQL JOIN.** Trong quy tắc ông/bà `parent(X,Y),parent(Y,Z)`, biến Y tương ứng với điều kiện nối nào giữa hai bản sao của bảng `parent(parent_id,child_id)`?

**Bài 28 — Độ phức tạp.** Một chương trình cần xuất toàn bộ quan hệ `reach(X,Y)` trên đồ thị V đỉnh có thể có tối đa bao nhiêu cặp? Vì sao không thể bảo đảm chỉ mất \(O(\log V)\) công việc để **xuất tất cả** kết quả?

**Bài 29 — Tính đúng của quy tắc.** Một bộ máy suy luận hoàn toàn đúng với quy tắc:

~~~prolog
grandparent(X,Z) :- parent(X,_), parent(_,Z).
~~~

Tại sao kết luận tạo ra vẫn có thể sai với ý định “ông/bà–cháu”? Quy tắc đúng phải ràng buộc biến thế nào?

**Bài 30 — Chọn công cụ và bảo mật.** Bạn cần cho người dùng nhập điều kiện lọc đơn giản nhưng không được phép gọi I/O tùy ý. Bạn có nên đưa thẳng chuỗi người dùng vào Prolog và cho thực thi mọi vị từ không? Hãy nêu một thiết kế an toàn hơn.

### Gợi ý đáp án và lời giải

1. Hai dòng `likes` là **fact**; `interested(X) :- likes(X,logic)` là **rule**; dòng bắt đầu `?-` là **query**. Truy vấn `interested(an)` thành công vì có `likes(an,logic)`.
2. `enrolled/2` có **hai đối số**. Đảo `Student` và `Course` làm thay đổi ý nghĩa theo hợp đồng, dù cú pháp vẫn có thể là một hạng tử hợp lệ.
3. `Lan` bắt đầu bằng chữ hoa nên là **biến**, còn `minh` là atom. Câu hỏi cụ thể cần viết `?- parent(lan,minh).`.
4. `parent(X,_)` tìm X có **một người con bất kỳ**. `parent(X,X)` hỏi X có quan hệ cha/mẹ với **chính X**. Mỗi `_` vô danh là biến **riêng**, không bắt buộc cùng giá trị.
5. `grandparent(X,Z) :- parent(X,Y), parent(Y,Z).` Với `X=lan, Y=minh, Z=an`, hai mục tiêu thân đều khớp fact, nên truy vấn thành công.
6. Hai biến Y và W không bị buộc bằng nhau, nên hai quan hệ có thể nói về **hai người trung gian độc lập**. Sửa thành `parent(X,Y),parent(Y,Z)`.
7. Hợp nhất `f(X,2)` và `f(a,Y)` bằng **X=a, Y=2**. `f/1` và `f/2` không hợp nhất vì **khác arity**.
8. `pair(X,X)` yêu cầu cả hai vị trí dùng **cùng một giá trị**. `pair(a,b)` yêu cầu X vừa bằng a vừa bằng b, bất khả nếu a và b khác nhau.
9. `X = 2+3` hợp nhất X với **hạng tử cộng** `+(2,3)`, chưa đánh giá. `X is 2+3` đánh giá biểu thức và cho **X=5** khi các toán hạng phù hợp.
10. Dấu phẩy là **AND**: cả `parent(X,Y)` và `parent(Y,Z)` phải thành công với cùng Y. Hai mệnh đề `ancestor/2` tạo **hai cách OR** để chứng minh một quan hệ tổ tiên.
11. Theo thứ tự fact, trước hết thử **Y=minh**; `parent(minh,binh)` không có nên nhánh thất bại. Quay lui thử **Y=mai**, rồi `parent(mai,binh)` thành công.
12. Đường **son→lan→minh→an**. Dùng quy tắc đệ quy hai lần (son→lan, lan→minh), sau đó kết thúc bằng quy tắc cơ sở `parent(minh,an)`.
13. **Đúng**, vì có đường a→b→a gồm hai cạnh. Prolog DFS không nhớ có thể tiếp tục đi qua chu trình để tìm **nhiều chứng minh dài hơn**, gây trùng lặp hoặc không kết thúc.
14. **Không**: không có đường c→c dài ít nhất một cạnh trong đồ thị đã cho. Muốn đường rỗng, có thể định nghĩa quan hệ `reach0(X,X) :- node(X).` cho mọi nút X của miền.
15. Các cặp là **(a,b), (b,c), (c,d), (a,c), (b,d), (a,d)**, tổng **6** cặp khác nhau.
16. Có tối đa **\(V^2\)** cặp có thứ tự (bao gồm các cặp cùng đỉnh). Khi lưu theo tập, không thể thêm cùng một cặp thành “cặp mới” nhiều lần; nếu không tạo hạng tử mới và chỉ thêm hệ quả, quá trình đạt điểm bất động sau hữu hạn lượt thêm.
17. **Không đủ** để kết luận về thế giới thật. Theo **closed world** cho quan hệ đầy đủ, không chứng minh được có thể được xử lý như không thuộc quan hệ; theo **open world**, không có fact nghĩa là **chưa biết**.
18. **Không.** `\+ parent(lan,X)` với X tự do hỏi có thất bại khi **tìm bất kỳ X** không. Nên ràng buộc miền trước: `person(X), \+ parent(lan,X)`; cách làm vẫn phụ thuộc giả định dữ liệu đầy đủ.
19. Kết quả `can_enroll(anh,algorithms)` có thể đổi từ **đúng sang sai** vì `\+ completed(anh,algorithms)` không còn thành công. Đây là ví dụ **không đơn điệu khi dùng phủ định theo thất bại**.
20. Các cặp là **(0,10), (1,9), (2,8), (3,7), (4,6)**.
21. Ba cách: **([], [a,b])**, **([a], [b])**, **([a,b], [])**. Chúng tương ứng ba vị trí cắt dãy dài 2.
22. Prolog có thể sinh **X=a** hai lần, mỗi lần từ một vị trí trong danh sách. Quan hệ theo **tập hợp** chỉ chứa một phần tử a; không đồng nhất tập kết quả với **số lần chứng minh**.
23. **Suy luận lùi** bắt đầu từ mục tiêu cụ thể. **Suy luận tiến** theo điểm bất động phù hợp khi muốn tính trước tập hệ quả đệ quy trên một miền hữu hạn, chẳng hạn mọi cặp reach.
24. Ban đầu **Anh** đủ điều kiện, **Bình** chưa đủ vì thiếu fact hoàn thành logic. Khi thêm `completed(binh,logic)`, Bình đủ cả hai tiên quyết và được đăng ký algorithms theo mô hình.
25. **“Chưa ghi nhận hoàn thành”** chính xác hơn, vì dữ liệu có thể chưa đồng bộ. Không có fact không chứng minh được điều âm trong thế giới thực.
26. `can_do(bob,read)` **đúng**, `can_do(bob,edit)` **không chứng minh được**. Trước khi đọc thật còn cần xác thực người dùng, phạm vi tài nguyên, thời điểm quyền có hiệu lực và quyền của OS/API.
27. Điều kiện nối là **`p1.child_id = p2.parent_id`**: Y là con ở bản ghi thứ nhất và cha/mẹ ở bản ghi thứ hai.
28. Có thể có tới **\(V^2\)** cặp. Riêng việc **ghi ra k cặp** đã cần \(\Omega(k)\) thao tác trong mô hình ghi một cặp là hằng số; khi k lớn cỡ \(V^2\), không thể có chi phí xuất toàn bộ \(O(\log V)\).
29. Quy tắc sai dùng **hai dấu `_` vô danh độc lập**, chỉ yêu cầu X có một người con và Z có một cha/mẹ bất kỳ. Phải dùng **cùng biến trung gian Y**: `grandparent(X,Z) :- parent(X,Y), parent(Y,Z).`
30. **Không** nên cho thực thi mọi vị từ Prolog dưới quyền server. Nên định nghĩa **ngôn ngữ lọc giới hạn**, parse thành cấu trúc quan hệ được phép, kiểm tra tên trường/quyền, ràng buộc số lượng và thời gian truy vấn, rồi thực thi trên dữ liệu với tài khoản có quyền tối thiểu.

## 29. Checklist tự đánh giá

- [ ] Tôi hiểu ý tưởng **mô tả quan hệ và quy tắc** thay vì chỉ mô tả trình tự lệnh.
- [ ] Tôi phân biệt được **fact**, **rule** và **query** trong Prolog.
- [ ] Tôi đọc được `predicate/arity` và giải thích đúng **vai trò, thứ tự đối số**.
- [ ] Tôi biết **atom chữ thường**, **biến chữ hoa** và **biến vô danh `_`**.
- [ ] Tôi dùng **cùng biến** để nối hai quan hệ ở một điều kiện AND.
- [ ] Tôi hiểu quy tắc Horn dạng **nếu thân đúng thì đầu đúng**, không tự đảo kéo theo.
- [ ] Tôi giải thích được phép **hợp nhất và phép thế biến** bằng một ví dụ.
- [ ] Tôi phân biệt **hợp nhất `=`** với **đánh giá số học `is`** và ràng buộc CLP(FD).
- [ ] Tôi biết **dấu phẩy là AND** và **nhiều mệnh đề là các cách OR**.
- [ ] Tôi có thể truy vết **backtracking**, điểm quay lui và phép thế bị hủy trên nhánh thất bại.
- [ ] Tôi phân biệt **ngữ nghĩa logic** với **thứ tự thực thi của Prolog**.
- [ ] Tôi viết được quy tắc đệ quy cho **tổ tiên** và **đường đi**.
- [ ] Tôi biết vì sao **chu trình có thể khiến truy vấn Prolog không dừng**.
- [ ] Tôi hiểu tabling hoặc tập nút đã thăm giải quyết loại lặp nào và giới hạn của chúng.
- [ ] Tôi phân biệt **suy luận tiến** với **suy luận lùi** theo điểm xuất phát.
- [ ] Tôi giải thích được **điểm bất động nhỏ nhất** cho Datalog dương trên miền hữu hạn.
- [ ] Tôi hiểu khác biệt cơ bản giữa **Prolog và Datalog**, nhất là trùng lời giải và tìm kiếm.
- [ ] Tôi biết **không chứng minh được** không tự có nghĩa **đã chứng minh sai**.
- [ ] Tôi dùng phủ định theo thất bại `\+` một cách thận trọng với **biến tự do và dữ liệu thiếu**.
- [ ] Tôi hiểu ràng buộc phủ định/đệ quy cần **ngữ nghĩa cụ thể** như phân tầng.
- [ ] Tôi biểu diễn được quy tắc **đủ tiên quyết học phần** hoặc **phân quyền** theo các quan hệ.
- [ ] Tôi phân biệt **kết luận suy luận trên dữ liệu hiện có** với **quyết định cập nhật có giao dịch**.
- [ ] Tôi nhận ra **JOIN** trong SQL tương ứng **biến chung** trong quy tắc quan hệ.
- [ ] Tôi đánh giá được chi phí suy luận theo **số fact, số nhánh, chu trình và kích thước lời giải**.
- [ ] Tôi biết cần bảo vệ **nguồn dữ liệu, quyền truy cập và giới hạn tài nguyên** khi chạy bộ máy suy luận trong hệ thống thật.

**Điểm cốt lõi:** lập trình logic đặt trọng tâm vào **dữ kiện, quan hệ và quy tắc có thể dùng để suy ra kết luận**. Bộ máy suy luận dùng **hợp nhất biến** để khớp mục tiêu, kết hợp các điều kiện **AND**, thử các đường chứng minh **OR**, và có thể dùng **backtracking, tabling hoặc suy luận điểm bất động** để tìm lời giải. Nhưng đúng theo quy tắc **không đồng nghĩa dữ liệu ngoài đời đã đúng**, không tìm thấy chứng minh **không nhất thiết là phủ định**, và một mô tả khai báo **không tự bảo đảm hiệu năng hay tính dừng**. Hiểu rõ cả **ngữ nghĩa logic, cơ chế đánh giá và ranh giới dữ liệu** cho phép sử dụng phong cách này có trách nhiệm trong truy vấn cơ sở dữ liệu, hệ quy tắc nghiệp vụ, phân quyền, phân tích đồ thị và các bài toán khoa học máy tính thực tế.
