# Hợp nhất (unification), thế biến và kết quả suy diễn

Trong **Declarative Programming (lập trình khai báo)**, lập trình logic mô tả sự kiện, quan hệ và quy tắc để engine tự tìm cách chứng minh một truy vấn. Cơ chế cốt lõi giúp engine nối truy vấn với facts và rules là **unification (hợp nhất)**. Khi hai biểu thức có cùng cấu trúc và có thể làm cho chúng giống nhau bằng cách thay thế biến, engine tạo ra một **substitution (phép thế biến)**. Các phép thế này tiếp tục được áp dụng trong quá trình suy diễn để tạo ra kết quả truy vấn.

Ví dụ, truy vấn `works_in(Person, engineering)` có thể khớp với fact `works_in(an, engineering)`. Engine hợp nhất hai biểu thức và tìm được phép thế `Person = an`. Nếu có thêm fact `works_in(binh, engineering)`, cùng truy vấn có thể tìm thêm lời giải `Person = binh`. Kết quả suy diễn vì thế có thể là một lời giải, nhiều lời giải hoặc không có lời giải.

~~~mermaid
flowchart TD
    A[Truy vấn / mục tiêu] --> B[Chọn fact hoặc rule phù hợp]
    B --> C[Chuẩn hóa biến của rule]
    C --> D{Unification thành công?}
    D -->|Không| E[Thử clause khác / quay lui]
    D -->|Có| F[Tạo substitution]
    F --> G[Áp dụng phép thế vào các mục tiêu còn lại]
    G --> H{Còn mục tiêu con?}
    H -->|Có| B
    H -->|Không| I[Trả lời bằng phép thế cho biến truy vấn]
    E --> J{Còn lựa chọn?}
    J -->|Có| B
    J -->|Không| K[Truy vấn thất bại]
~~~

Unification giải thích cách engine khớp cấu trúc; substitution ghi lại những ràng buộc biến đã tìm được; suy diễn kết hợp các phép thế đó qua nhiều bước cho đến khi chứng minh được mục tiêu hoặc hết lựa chọn.

## 1. Term: những biểu thức có thể hợp nhất

Trong Prolog, đối tượng được hợp nhất là **term**. Một term có thể thuộc các dạng chính:

- **Variable (biến):** ký hiệu bắt đầu bằng chữ hoa hoặc dấu gạch dưới, ví dụ `Person`, `X`, `_Value`.
- **Atom (hằng ký hiệu):** tên bắt đầu bằng chữ thường hoặc được đặt trong dấu nháy đơn, ví dụ `an`, `engineering`, `'New York'`.
- **Number (số):** ví dụ `10`, `3.14`.
- **Compound term (term hợp thành):** một functor đi kèm số lượng đối số cố định, ví dụ `works_in(an, engineering)`, `point(3, 5)`.
- **List (danh sách):** cú pháp danh sách như `[an, binh, chi]`, được biểu diễn bằng các term cấu trúc.

Ví dụ:

~~~prolog
employee(an).
works_in(an, engineering).
point(3, 5).
team([an, binh, chi]).
~~~

Trong `works_in(an, engineering)`, functor là `works_in`, arity là 2, còn `an` và `engineering` là hai đối số. Hai compound term chỉ có thể hợp nhất nếu chúng có cùng functor và cùng arity, sau đó các đối số tương ứng cũng phải hợp nhất được.

## 2. Unification: tìm cách làm hai term giống nhau

**Unification** là quá trình tìm một phép thế biến sao cho hai term sau khi áp dụng phép thế trở thành giống nhau về cấu trúc và giá trị.

Gọi hai term là `s` và `t`, phép thế là `θ`. Điều kiện hợp nhất có thể viết:

\[
s\theta = t\theta
\]

Ký hiệu `sθ` có nghĩa là áp dụng phép thế `θ` vào term `s`. Nếu tồn tại một phép thế như vậy, hai term hợp nhất được; nếu không, unification thất bại.

Ví dụ:

~~~prolog
?- works_in(Person, Department) = works_in(an, engineering).
Person = an,
Department = engineering.
~~~

Hai term có cùng functor `works_in/2`. Đối số thứ nhất hợp nhất bằng cách ràng buộc `Person` thành `an`; đối số thứ hai ràng buộc `Department` thành `engineering`.

Một ví dụ khác:

~~~prolog
?- pair(X, 2) = pair(an, Y).
X = an,
Y = 2.
~~~

Các đối số được xét theo vị trí. Cấu trúc ngoài cùng khớp nhau, nên engine tiếp tục hợp nhất từng cặp đối số tương ứng.

### Unification khác với pattern matching một chiều

Unification có tính đối xứng: cả hai term đều có thể chứa biến cần ràng buộc. Ví dụ, `pair(X, 2)` có thể hợp nhất với `pair(an, Y)` bằng cách ràng buộc cả `X` lẫn `Y`. Pattern matching trong nhiều ngôn ngữ thường dùng một mẫu có biến để kiểm tra một giá trị đã có; nó thường chỉ gán giá trị cho biến của mẫu theo một chiều. Vì thế, không nên xem unification đơn giản là một phép so khớp mẫu thông thường.

### Các trường hợp hợp nhất thất bại

Unification thất bại khi có mâu thuẫn cấu trúc hoặc giá trị:

~~~prolog
?- employee(an) = student(an).
false.

?- point(3, 5) = point(3, 6).
false.

?- pair(an, binh) = pair(an).
false.

?- an = binh.
false.
~~~

Các nguyên nhân lần lượt là khác functor, khác giá trị ở đối số thứ hai, khác arity và hai atom khác nhau. Một khi có mâu thuẫn ở bất kỳ vị trí nào, không có phép thế nào làm toàn bộ hai term giống nhau.

### Biến có thể hợp nhất với một term phức tạp

Một biến không chỉ hợp nhất với atom hoặc số; nó có thể được ràng buộc thành một compound term:

~~~prolog
?- Result = order(102, customer(an), paid).
Result = order(102, customer(an), paid).
~~~

Sau phép hợp nhất, `Result` đại diện cho toàn bộ cấu trúc. Nếu truy vấn tiếp tục dùng `Result`, engine có thể khớp từng thành phần của cấu trúc đó với các term khác.

## 3. Substitution: ghi lại phép thế biến

**Substitution (phép thế biến)** là một ánh xạ từ biến sang term. Nó mô tả những giá trị hoặc cấu trúc mà engine đã tìm được cho các biến trong quá trình hợp nhất.

Ví dụ, phép thế:

\[
\theta = \{X \mapsto an,\; Y \mapsto engineering\}
\]

nghĩa là thay `X` bằng `an` và `Y` bằng `engineering`. Áp dụng phép thế vào:

~~~prolog
works_in(X, Y)
~~~

ta thu được:

~~~prolog
works_in(an, engineering)
~~~

Một phép thế cũng có thể ánh xạ biến sang một biến khác hoặc một term có chứa biến:

\[
\theta_1 = \{X \mapsto f(Y),\; Z \mapsto Y\}
\]

Khi đó, `p(X, Z)` sau phép thế trở thành `p(f(Y), Y)`. Biến `Y` vẫn chưa có giá trị cụ thể; nó chỉ được liên kết trong cấu trúc.

### Áp dụng và hợp thành phép thế

Trong suy diễn nhiều bước, engine có thể tìm phép thế ở các thời điểm khác nhau. Những phép thế sau phải được áp dụng nhất quán lên kết quả trước đó.

Ví dụ:

- Bước đầu tìm được `θ1 = {X ↦ f(Y)}`.
- Bước tiếp theo tìm được `θ2 = {Y ↦ an}`.
- Áp dụng tiếp phép thế mới vào cấu trúc cũ, ta nhận được `X = f(an)`.

Phép thế tổng hợp vì thế có thể được biểu diễn bằng `{X ↦ f(an), Y ↦ an}`. Khi trình bày phép thế đã chuẩn hóa, các biến trung gian đã được thay bằng những giá trị mới tìm được ở các bước sau.

Trong thuật toán, thứ tự hợp thành phép thế cần được định nghĩa nhất quán. Điều quan trọng về mặt tư duy là không dừng ở phép thế của một bước: phải áp dụng chúng xuyên suốt các mục tiêu còn lại để câu trả lời cuối cùng phản ánh toàn bộ chuỗi suy luận.

### Phép thế không phải là gán giá trị mệnh lệnh

Trong lập trình mệnh lệnh, phép gán thường thay đổi giá trị của một biến có thể cập nhật. Trong Prolog, khi biến logic được hợp nhất, nó được ràng buộc với một term trong lần suy diễn hiện tại. Biến logic không được gán đi gán lại như biến mutable trong Java.

Ví dụ, sau:

~~~prolog
X = an,
X = binh.
~~~

mục tiêu thứ nhất ràng buộc `X` thành `an`; mục tiêu thứ hai không thể đồng thời ràng buộc cùng biến thành `binh`, nên toàn bộ mục tiêu thất bại. Engine có thể quay lui về một lựa chọn trước đó và khôi phục trạng thái ràng buộc để thử nhánh khác.

## 4. Most General Unifier: phép hợp nhất tổng quát nhất

Khi hai term hợp nhất được, có thể tồn tại nhiều phép thế cùng làm chúng giống nhau. **Most General Unifier (MGU)** là phép hợp nhất tổng quát nhất: nó chỉ thêm những ràng buộc cần thiết để hai term khớp nhau, không tự ý cố định thêm giá trị cho những biến chưa cần ràng buộc.

Xét:

~~~prolog
?- pair(X, Y) = pair(an, Z).
~~~

Một MGU là:

\[
\theta = \{X \mapsto an,\; Y \mapsto Z\}
\]

Phép thế này đủ để hai term giống nhau:

~~~prolog
pair(an, Z) = pair(an, Z)
~~~

Ta không cần quyết định `Z` là `binh` hay một atom cụ thể nào. Những giá trị đó có thể được xác định bởi mục tiêu tiếp theo.

Một phép thế cụ thể hơn như `{X ↦ an, Y ↦ binh, Z ↦ binh}` cũng làm hai term giống nhau, nhưng nó đã thêm ràng buộc không được yêu cầu. Vì thế, nó không phải MGU.

Với các term bậc nhất hữu hạn, nếu MGU tồn tại thì nó là duy nhất đến sai khác về tên biến (renaming apart). Tính chất này quan trọng vì engine có thể dùng MGU để tiếp tục suy diễn mà vẫn giữ được mọi lời giải tổng quát có thể có.

## 5. Thuật toán hợp nhất ở mức khái niệm

Một thuật toán unification có thể được hiểu qua các bước:

1. So sánh hai term đang cần hợp nhất.
2. Nếu chúng giống nhau, tiếp tục với cặp term tiếp theo.
3. Nếu một bên là biến, kiểm tra điều kiện hợp nhất rồi tạo ràng buộc biến đó với term còn lại.
4. Nếu cả hai là compound term, kiểm tra functor và arity; nếu khớp, đưa từng cặp đối số tương ứng vào danh sách cần xử lý.
5. Nếu gặp mâu thuẫn về atom, số, functor hoặc arity, báo thất bại.
6. Nếu bật occurs check, từ chối ràng buộc một biến thành cấu trúc có chứa chính biến đó.
7. Khi mọi cặp term đều được xử lý, trả về phép thế hợp nhất.

Ví dụ hợp nhất:

~~~prolog
f(X, g(Y), Y) = f(an, g(binh), binh)
~~~

Engine kiểm tra lần lượt:

- Functor ngoài cùng cùng là `f/3`.
- `X` hợp nhất với `an`.
- `g(Y)` hợp nhất với `g(binh)`, nên `Y` được ràng buộc thành `binh`.
- Đối số thứ ba là `Y` và `binh`; phép thế vừa tìm được làm chúng giống nhau.

Kết quả là `{X ↦ an, Y ↦ binh}`.

## 6. Occurs check và term vòng

Khi hợp nhất biến `X` với term `f(X)`, ta gặp tình huống biến xuất hiện bên trong chính term được gán cho nó:

~~~prolog
?- X = f(X).
~~~

Nếu mô hình term là cây hữu hạn thông thường, không thể tạo một cây hữu hạn cho `X` vừa bằng `f(X)` vừa chứa chính nó. **Occurs check** kiểm tra điều này và từ chối phép hợp nhất.

~~~prolog
?- unify_with_occurs_check(X, f(X)).
false.
~~~

Trong nhiều implementation Prolog, phép hợp nhất thông thường mặc định không thực hiện occurs check vì chi phí kiểm tra. Khi đó, `X = f(X)` có thể tạo một term vòng (rational tree) thay vì thất bại. Hành vi này phụ thuộc implementation và có thể ảnh hưởng các thao tác duyệt, in hoặc tuần tự hóa term.

Vì vậy:

- Nếu mô hình chỉ cho phép term hữu hạn, cần dùng phép hợp nhất có occurs check hoặc engine bảo đảm quy tắc đó.
- Nếu implementation hỗ trợ rational trees, phải hiểu những phép toán nào xử lý được term vòng.
- Không nên mặc định mọi Prolog engine có cùng hành vi cho phép hợp nhất đệ quy.

## 7. Phân biệt các toán tử Prolog liên quan

Một số toán tử trông giống nhau nhưng có ngữ nghĩa khác:

| Toán tử | Ý nghĩa | Có ràng buộc biến không? |
|---|---|---|
| `=/2` | Thử hợp nhất hai term | Có |
| `==/2` | Kiểm tra hai term đã đồng nhất về cấu trúc và biến hiện tại | Không |
| `\=/2` | Thành công nếu hai term không thể hợp nhất tại thời điểm gọi | Không tạo ràng buộc |
| `dif/2` | Thiết lập điều kiện hai term phải khác nhau, có thể trì hoãn kiểm tra | Có thể thêm constraint |
| `is/2` | Đánh giá biểu thức số học bên phải rồi hợp nhất kết quả với bên trái | Có thể ràng buộc biến bên trái |
| `=:=/2` | So sánh giá trị số học của hai biểu thức | Không dùng để ràng buộc biến |

Ví dụ:

~~~prolog
?- X = an.
X = an.

?- X == an.
false.

?- X = an, X == an.
X = an.

?- X \= an.
false.

?- X is 2 + 3.
X = 5.

?- 2 + 3 =:= 5.
true.
~~~

`X = an` ràng buộc biến. Ngược lại, `X == an` chỉ kiểm tra xem biến `X` đã là term `an` hay chưa; nếu `X` còn tự do thì phép kiểm tra thất bại. `X \= an` cũng thất bại khi `X` còn tự do vì hai term vẫn có thể hợp nhất. Nếu muốn trì hoãn điều kiện khác nhau, dùng `dif(X, an)` trong hệ hỗ trợ constraint này.

`is/2` không phải phép tính tự động hai vế như trong đại số. Nó đánh giá biểu thức số học ở vế phải; các biến xuất hiện trong biểu thức đó phải có giá trị số tại thời điểm đánh giá. `=:=/2` so sánh hai giá trị sau khi đánh giá số học, còn `=/2` so sánh cấu trúc term bằng unification.

## 8. Từ unification đến resolution

Unification là cơ chế khớp hai term. Để suy ra kết luận, engine còn cần **resolution (phân giải)**: chọn một mục tiêu, tìm fact hoặc rule có head khớp với mục tiêu, hợp nhất chúng rồi thay mục tiêu bằng các điều kiện trong body của rule.

Với các definite clauses, Prolog thường dùng **SLD resolution** (Selective Linear Definite-clause resolution). Ở mức đơn giản:

1. Lấy mục tiêu cần chứng minh.
2. Chọn một mục tiêu con trong danh sách mục tiêu hiện tại.
3. Chọn một clause có head có thể hợp nhất với mục tiêu con.
4. Chuẩn hóa tên biến của clause để tránh trùng biến với truy vấn hoặc clause đã dùng.
5. Tính MGU và áp dụng phép thế vào các mục tiêu còn lại.
6. Thay mục tiêu đã chọn bằng body của clause.
7. Lặp lại cho đến khi danh sách mục tiêu rỗng hoặc không còn clause phù hợp.

Khi danh sách mục tiêu rỗng, một chứng minh đã hoàn tất. Các phép thế tích lũy tạo ra câu trả lời cho những biến trong truy vấn ban đầu.

## 9. Chuẩn hóa biến của rule trước khi sử dụng

Mỗi lần một rule được dùng trong một bước suy diễn, các biến của rule cần được xem như những biến mới, độc lập với biến cùng tên ở lần sử dụng khác. Việc này gọi là **standardizing apart** (đổi tên biến để tách biệt).

Ví dụ rule:

~~~prolog
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

Khi dùng lần đầu, engine có thể xem các biến là `X1`, `Y1`, `Z1`. Khi dùng rule lần tiếp theo trong lời giải đệ quy, engine tạo `X2`, `Y2`, `Z2`. Các tên này chỉ minh họa những biến mới; implementation không nhất thiết in chúng ra.

Nếu không chuẩn hóa apart, biến `Z` của lần gọi đệ quy có thể bị nhầm với `Z` của lần gọi trước, làm ràng buộc không liên quan dính vào nhau và thay đổi kết quả suy luận.

Phạm vi biến trong Prolog là từng clause hoặc truy vấn. Hai clause cùng dùng tên `X` không có nghĩa là chúng chia sẻ một biến logic.

## 10. Truy vết suy diễn: tìm tổ tiên của một người

Xét dữ liệu:

~~~prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

Truy vấn:

~~~prolog
?- ancestor(mai, Who).
~~~

Rule thứ nhất cho phép suy ra tổ tiên trực tiếp. Rule thứ hai cho phép suy ra tổ tiên qua một thế hệ trung gian. Engine có thể tìm các lời giải theo thứ tự clause và chiến lược tìm kiếm của Prolog.

### Một nhánh suy diễn tìm được Who = nam

Để thấy vai trò của unification và substitution, xét nhánh dùng rule đệ quy:

**Bước 1 — Mục tiêu ban đầu**

~~~prolog
ancestor(mai, Who)
~~~

Chọn rule đệ quy với các biến đã được chuẩn hóa apart:

~~~prolog
ancestor(X1, Y1) :-
    parent(X1, Z1),
    ancestor(Z1, Y1).
~~~

Unification giữa head và mục tiêu tạo phép thế:

\[
\theta_1 = \{X1 \mapsto mai,\; Y1 \mapsto Who\}
\]

Thay mục tiêu bằng body sau khi áp dụng phép thế:

~~~prolog
parent(mai, Z1),
ancestor(Z1, Who)
~~~

**Bước 2 — Chứng minh parent(mai, Z1)**

Chọn fact `parent(mai, lan)`. Hai term hợp nhất được với:

\[
\theta_2 = \{Z1 \mapsto lan\}
\]

Mục tiêu còn lại trở thành:

~~~prolog
ancestor(lan, Who)
~~~

**Bước 3 — Tiếp tục dùng rule đệ quy**

Chuẩn hóa rule thành các biến mới `X2`, `Y2`, `Z2`. Unification với `ancestor(lan, Who)` tạo:

\[
\theta_3 = \{X2 \mapsto lan,\; Y2 \mapsto Who\}
\]

Các mục tiêu mới:

~~~prolog
parent(lan, Z2),
ancestor(Z2, Who)
~~~

Fact `parent(lan, minh)` hợp nhất với mục tiêu thứ nhất, tạo `Z2 = minh`. Mục tiêu còn lại trở thành `ancestor(minh, Who)`.

**Bước 4 — Dùng rule cơ sở**

Chuẩn hóa rule cơ sở thành:

~~~prolog
ancestor(X3, Y3) :- parent(X3, Y3).
~~~

Unification với `ancestor(minh, Who)` tạo `X3 = minh`, `Y3 = Who`. Body còn lại:

~~~prolog
parent(minh, Who)
~~~

Fact `parent(minh, nam)` hợp nhất thành công và tạo `Who = nam`. Không còn mục tiêu nào cần chứng minh, nên nhánh này thành công.

Phép thế cuối cùng áp dụng lên biến truy vấn ban đầu cho câu trả lời:

~~~text
Who = nam
~~~

Các biến nội bộ `X1`, `Y1`, `Z1`, `X2`... không cần xuất hiện trong câu trả lời cuối. Engine chỉ trả các phép thế liên quan đến biến mà người dùng đã hỏi.

### Các lời giải khác và backtracking

Với truy vấn `ancestor(mai, Who)`, còn có lời giải trực tiếp `Who = lan` và lời giải `Who = minh`. Khi người dùng yêu cầu lời giải tiếp theo, Prolog quay lui (backtracking) về điểm lựa chọn trước đó, khôi phục các ràng buộc tương ứng và thử clause hoặc fact khác.

Một phiên tương tác có thể hiển thị:

~~~text
Who = lan ;
Who = minh ;
Who = nam.
~~~

Thứ tự câu trả lời phụ thuộc thứ tự clause, thứ tự fact và chiến lược tìm kiếm của engine. Nếu ứng dụng cần kết quả theo thứ tự nghiệp vụ cụ thể, nên sắp xếp hoặc chuẩn hóa ở lớp thích hợp thay vì dựa vào thứ tự suy diễn mặc định.

## 11. Kết quả suy diễn: thành công, thất bại và nhiều lời giải

Một truy vấn logic có thể cho ba tình huống:

- **Thành công không có biến cần trả về:** mục tiêu được chứng minh, ví dụ `?- employee(an).` trả `true`.
- **Thành công với phép thế:** engine tìm giá trị cho biến truy vấn, ví dụ `Person = an`.
- **Thất bại:** không có clause/fact nào chứng minh được mục tiêu trong phạm vi dữ liệu và rules hiện có.

Một truy vấn có thể có nhiều lời giải. Mỗi lời giải tương ứng với một nhánh chứng minh và một phép thế cho biến truy vấn. Khi engine tiếp tục backtracking, nó tìm các nhánh còn lại.

Nếu không còn nhánh nào, truy vấn kết thúc với thất bại cho yêu cầu tìm lời giải tiếp theo. Điều đó không có nghĩa engine đã chứng minh phủ định logic cổ điển của mục tiêu; nó chỉ có nghĩa không tìm được chứng minh theo dữ liệu, rules và chiến lược thực thi hiện tại.

### Phép thế trả về chỉ chứa biến truy vấn

Giả sử truy vấn:

~~~prolog
?- ancestor(mai, Who).
~~~

Trong quá trình suy diễn, engine tạo nhiều biến nội bộ để dùng rules. Nhưng kết quả người dùng cần là giá trị của `Who`. Những biến nội bộ được ẩn khỏi câu trả lời vì chúng chỉ phục vụ việc chứng minh.

Nếu truy vấn không có biến:

~~~prolog
?- ancestor(mai, nam).
~~~

engine chỉ cần trả thành công hoặc thất bại. Không có biến cần xuất ra, dù nội bộ vẫn có nhiều phép thế.

## 12. Unification khác với constraint solving

Unification tìm cách làm hai term có cấu trúc giống nhau. Nó không tự giải một bất phương trình hay phương trình số học theo nghĩa tổng quát.

Ví dụ:

~~~prolog
?- X = 2 + 3.
X = 2+3.
~~~

Với `=/2`, `X` được ràng buộc thành term cấu trúc `2+3`; biểu thức số học chưa được tính thành 5.

Muốn đánh giá số học:

~~~prolog
?- X is 2 + 3.
X = 5.
~~~

Muốn ràng buộc quan hệ số học trong một hệ constraint như CLP(FD), có thể viết:

~~~prolog
:- use_module(library(clpfd)).

?- X + Y #= 10, X in 1..9, Y in 1..9, labeling([], [X, Y]).
~~~

Constraint `#=/2` mô tả quan hệ số học giữa các biến và có thể được lan truyền trước khi chọn giá trị cụ thể. `labeling` yêu cầu bộ giải tìm các giá trị thỏa miền và ràng buộc. Đây là công việc của constraint solver, khác với việc hợp nhất hai term theo cấu trúc.

| Cơ chế | Câu hỏi nó giải quyết |
|---|---|
| Unification | Hai term có thể trở nên giống nhau bằng cách ràng buộc biến không? |
| Arithmetic evaluation | Giá trị số học của biểu thức là bao nhiêu? |
| Constraint propagation/solving | Những giá trị nào trong miền có thể thỏa đồng thời các ràng buộc? |
| Resolution | Facts và rules nào có thể chứng minh mục tiêu? |

Các cơ chế này có thể phối hợp trong một chương trình logic, nhưng không nên nhầm lẫn ngữ nghĩa của chúng.

## 13. Chiến lược tìm kiếm và giới hạn của suy diễn

Unification có thể tìm ra phép thế hợp lệ, nhưng điều đó không bảo đảm engine sẽ tìm thấy mọi lời giải trong thời gian hữu hạn. Còn phụ thuộc chiến lược chọn mục tiêu, thứ tự clause, thứ tự facts và cấu trúc đệ quy.

Prolog truyền thống thường dùng:

- Chọn mục tiêu con bên trái trước (leftmost selection).
- Thử các clause theo thứ tự xuất hiện.
- Tìm kiếm theo chiều sâu (depth-first search).
- Quay lui khi một nhánh thất bại hoặc khi người dùng yêu cầu lời giải tiếp theo.

Chiến lược này đơn giản và hiệu quả với nhiều bài toán, nhưng một nhánh đệ quy vô hạn có thể ngăn engine quay lại nhánh khác để tìm lời giải. Ví dụ, đặt rule đệ quy trước rule cơ sở trong một số định nghĩa quan hệ có thể khiến việc tìm kiếm đi sâu mãi.

Một số kỹ thuật giúp kiểm soát:

- Thiết kế rule có trường hợp cơ sở và hướng đệ quy tiến đến điều kiện dừng.
- Đặt thứ tự mục tiêu để các biến được ràng buộc trước khi dùng trong phép kiểm tra hoặc truy cập dữ liệu.
- Tránh tạo chu trình không cần thiết trong quan hệ đồ thị, hoặc dùng visited set khi mô hình yêu cầu duyệt đồ thị hữu hạn.
- Dùng tabling/memoization nếu engine hỗ trợ và bài toán phù hợp, để tránh tính lại cùng mục tiêu.
- Kiểm tra số lời giải và hành vi kết thúc trên dữ liệu có chu trình, dữ liệu rỗng và nhánh sâu.

## 14. Đọc và gỡ lỗi phép hợp nhất

Khi một truy vấn cho kết quả bất ngờ, hãy kiểm tra lần lượt:

1. **Functor và arity:** tên predicate và số đối số có đúng không?
2. **Thứ tự đối số:** các relation có dùng cùng quy ước vị trí không?
3. **Biến đã được ràng buộc ở đâu:** phép thế từ mục tiêu trước có làm biến mất tự do hoặc cố định biến ngoài dự kiến không?
4. **Rule được chuẩn hóa apart chưa:** các lần gọi đệ quy có dùng biến độc lập không?
5. **Occurs check:** có cấu trúc vòng hoặc term đệ quy bất thường không?
6. **Thứ tự mục tiêu:** phép kiểm tra có chạy trước khi biến được ràng buộc không?
7. **Backtracking:** engine có đang bỏ qua một nhánh vì thứ tự tìm kiếm hoặc cut/điều khiển luồng khác không?
8. **Phạm vi câu trả lời:** biến nào thuộc truy vấn gốc và biến nào chỉ là biến nội bộ?

Có thể thu nhỏ ví dụ thành vài facts và một rule để quan sát phép hợp nhất. Sau đó thêm từng điều kiện vào body để xác định chính xác bước nào làm truy vấn thất bại.

## 15. Kiểm thử unification và kết quả suy diễn

Một bộ kiểm thử tốt cần bao gồm:

- Hai term giống hệt nhau: hợp nhất với phép thế rỗng.
- Biến với atom, số hoặc compound term: tạo ràng buộc phù hợp.
- Compound term cùng functor/arity và khác nhau ở một đối số: kiểm tra hợp nhất thành công hoặc thất bại.
- Khác functor hoặc arity: phải thất bại.
- Cùng một biến xuất hiện ở nhiều vị trí: kiểm tra các ràng buộc có nhất quán không.
- Trường hợp occurs check: phân biệt term hữu hạn với rational tree tùy engine.
- Truy vấn có một, nhiều hoặc không lời giải.
- Rule đệ quy có đường đi dài, nút cô lập và chu trình.
- Thay đổi facts: xác nhận câu trả lời được cập nhật hoặc tính lại đúng.

Ví dụ các ca thử đơn giản:

~~~prolog
% Thành công: ràng buộc biến với atom
?- X = an.
X = an.

% Thành công: hai compound term có thể khớp
?- pair(X, 2) = pair(an, Y).
X = an,
Y = 2.

% Thất bại: functor khác nhau
?- employee(an) = student(an).
false.

% Thất bại: cùng biến không thể đồng thời là hai atom khác nhau
?- pair(X, X) = pair(an, binh).
false.
~~~

Với hệ thống cần giải thích quyết định, có thể ghi lại rule được sử dụng, mục tiêu con và phép thế tạo ra kết luận. Trace/provenance như vậy giúp người vận hành biết một kết quả đến từ facts và rules nào, thay vì chỉ thấy câu trả lời cuối.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Unification là phép gán biến | Unification tìm phép thế để hai term giống nhau; biến logic được ràng buộc trong nhánh suy diễn. |
| `X = 2 + 3` tự tính ra 5 | `=/2` hợp nhất term; dùng `is/2` để đánh giá biểu thức số học. |
| Mọi phép thế đều là MGU | MGU là phép thế tổng quát nhất, không thêm ràng buộc không cần thiết. |
| Cùng tên biến trong hai rule là cùng một biến | Mỗi clause có phạm vi biến riêng; khi dùng rule, biến cần được chuẩn hóa apart. |
| Hai compound term chỉ cần cùng tên predicate | Chúng còn phải cùng arity và mọi cặp đối số phải hợp nhất được. |
| Prolog luôn thực hiện occurs check | Nhiều implementation bỏ qua occurs check trong phép hợp nhất mặc định và có thể hỗ trợ rational trees. |
| Unification tự giải mọi phương trình | Unification là hợp nhất term; giải ràng buộc số học thuộc constraint solver. |
| Không tìm được lời giải nghĩa là mục tiêu chắc chắn sai ngoài đời | Kết quả phụ thuộc facts, rules, giả định thế giới đóng và khả năng tìm kiếm của engine. |
| Có MGU nghĩa là truy vấn chắc chắn kết thúc | MGU chỉ giải quyết một bước khớp term; tìm kiếm toàn bộ có thể lặp sâu hoặc không kết thúc. |

## 17. Câu hỏi tự kiểm tra

Cho facts và rules:

~~~prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
~~~

Hãy trả lời các câu hỏi:

- Truy vấn `ancestor(mai, Who)` có thể trả về những phép thế nào cho `Who`?
- Khi hợp nhất `ancestor(mai, Who)` với head của rule đệ quy, biến nào được ràng buộc và mục tiêu con nào được tạo ra?
- Vì sao mỗi lần gọi rule đệ quy phải chuẩn hóa các biến của rule apart?
- Phép thế nào là MGU khi hợp nhất `pair(X, Y)` với `pair(an, Z)`?
- Vì sao `X = f(X)` liên quan đến occurs check?
- `X = 2 + 3`, `X is 2 + 3` và `2 + 3 =:= 5` khác nhau thế nào?
- Nếu thêm một cạnh tạo chu trình vào dữ liệu đồ thị, chiến lược tìm kiếm theo chiều sâu có thể gặp vấn đề gì?

Khi hiểu unification là cách khớp term, substitution là bản ghi các ràng buộc biến và resolution là quá trình thay mục tiêu bằng các điều kiện cần chứng minh, ta có thể đọc được cách engine tạo câu trả lời từ facts và rules. Đây là nền tảng để phân tích chương trình logic, truy vết lỗi suy diễn và hiểu ranh giới giữa hợp nhất, tính toán số học và giải ràng buộc.
