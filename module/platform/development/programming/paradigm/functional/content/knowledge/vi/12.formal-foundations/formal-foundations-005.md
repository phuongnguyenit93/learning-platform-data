# Thay thế biểu thức bằng beta-reduction

Trong lập trình hàm (**Functional Programming**), ta thường gặp các biểu thức như `double(5)`, `map(f, items)` hoặc `compose(f, g)(x)`. Khi lời gọi hàm được thực hiện, về mặt ý tưởng, **đối số được gắn vào tham số của thân hàm**, sau đó thân hàm được tính tiếp. **Beta-reduction (rút gọn beta, β-reduction)** là quy tắc hình thức hóa bước thay thế ấy trong **lambda calculus** (phép tính lambda).

Beta-reduction là nền tảng để suy luận về hàm thuần, hợp thành, hàm bậc cao và đệ quy. Nó cũng giải thích vì sao cần phân biệt **biến tự do** với **biến bị ràng buộc**, tại sao việc thay một biểu thức vào thân hàm phải **tránh bắt biến**, và vì sao chiến lược đánh giá eager/lazy ảnh hưởng đến khả năng kết thúc, lượng công việc và thời điểm có tác dụng phụ.

Bài học thuộc chương **Nền tảng hình thức**, trong module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu được quy tắc, thực hành rút gọn đúng và kết nối với thiết kế phần mềm, thay vì chỉ nhớ cách biến đổi ký hiệu.

Sau bài này, bạn có thể:

- Đọc cú pháp lambda calculus và xác định **phạm vi**, **biến tự do**, **biến bị ràng buộc**.
- Thực hiện beta-reduction bằng **phép thế tránh bắt biến** (*capture-avoiding substitution*).
- Dùng **alpha-conversion** để đổi tên biến bị ràng buộc an toàn.
- Nhận diện **redex**, **normal form**, đệ quy không kết thúc và ảnh hưởng của các chiến lược đánh giá.
- Giải thích quan hệ giữa beta-reduction, **referential transparency**, tính bất biến, Functor/Monad và ranh giới tác dụng phụ trong ngôn ngữ lập trình.

## 1. Lambda calculus: mô hình tối giản của hàm

Lambda calculus dùng ba loại biểu thức cơ bản:

| Cấu trúc | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| **Biến** | \(x\) | Một tên biến |
| **Trừu tượng hàm** (*abstraction*) | \(\lambda x.M\) | Hàm có tham số \(x\), thân \(M\) |
| **Áp dụng hàm** (*application*) | \(M\;N\) | Áp dụng biểu thức hàm \(M\) cho đối số \(N\) |

Với \(M\) và \(N\) là các biểu thức lambda, cú pháp trừu tượng:

\[
M,N ::= x \mid (\lambda x.M) \mid (M\;N).
\]

Biểu thức **\(\lambda x.x\)** là hàm đồng nhất (*identity*): nhận một giá trị rồi trả lại chính giá trị đó. Biểu thức **\(\lambda x.\lambda y.x\)** là hàm nhận hai đối số theo kiểu *currying* và trả lại đối số thứ nhất.

Một số quy ước đọc giúp tránh nhầm:

1. **Phép áp dụng kết hợp về bên trái**: `f x y` được hiểu là `((f x) y)`.
2. **Thân lambda kéo dài tối đa về bên phải** nếu không có ngoặc: `λx. x y` nghĩa là `λx. (x y)`, không phải `(λx. x) y`.
3. **Nhiều tham số được viết gọn**: `λx.λy.M` thường viết `λx y.M`.
4. **Lambda calculus thuần túy chưa có sẵn** số, phép cộng hay `if` như ngôn ngữ thực tế. Có thể mã hóa chúng bằng hàm hoặc mở rộng hệ với các hằng và phép tính nguyên thủy.

Ví dụ:

~~~text
λx.x                  -- hàm đồng nhất
λx.λy.x               -- chọn đối số thứ nhất
(λx.x) a              -- áp dụng identity cho a
(λf.λx.f (f x)) g     -- nhận g, rồi tạo hàm áp dụng g hai lần
~~~

Khi suy luận, ta quan tâm **cấu trúc hàm và quy tắc thay thế**, không phải cần cấp phát bao nhiêu byte cho mỗi hàm ở runtime.

## 2. Quy tắc beta-reduction

Một biểu thức có dạng **hàm lambda được áp dụng trực tiếp vào đối số**:

\[
(\lambda x.M)\;N
\]

được gọi là **beta-redex** (vị trí có thể rút gọn beta).

Quy tắc rút gọn:

\[
\boxed{(\lambda x.M)\;N \;\longrightarrow_{\beta}\; M[x:=N]}
\]

Trong đó \(M[x:=N]\) nghĩa là **thay mọi lần xuất hiện *tự do* của \(x\) trong \(M\) bằng \(N\)**, với điều kiện thao tác thay thế **không làm biến tự do trong \(N\) bị ràng buộc ngoài ý muốn**.

Ví dụ cơ bản:

~~~text
(λx.x) a
    →β a

(λx.x x) f
    →β f f

(λx.λy.x) a
    →β λy.a
~~~

Với hàm cộng có sẵn trong một ngôn ngữ mở rộng:

~~~text
(λx.x + 3) 4
    →β 4 + 3       -- bước beta: thay x bằng 4
    →  7           -- bước tính phép cộng nguyên thủy
~~~

**Bước beta** là bước *thay thế biểu thức*; phép tính số học sau đó là một loại quy tắc thực thi khác, thường gọi là **delta-reduction (δ-reduction)** trong các hệ có hằng và phép toán nguyên thủy. Phân biệt hai bước giúp đọc chính xác một chuỗi biến đổi hình thức.

### 2.1. Ví dụ với hàm bậc cao và currying

Xét biểu thức:

\[
((\lambda f.\lambda x.f(f\;x))\;g)\;a.
\]

Ta rút gọn từng bước:

~~~text
((λf.λx.f (f x)) g) a
→β (λx.g (g x)) a         -- thế g vào các vị trí tự do của f
→β g (g a)                -- thế a vào vị trí tự do của x
~~~

Đây là cách một hàm bậc cao tạo ra hàm mới bằng **hợp thành**. Nếu `g` tăng một đơn vị và `a = 3`, kết quả là `5`; riêng bước cộng số thuộc ngữ nghĩa của hàm `g`, không thuộc quy tắc beta thuần túy.

## 3. Phạm vi, biến bị ràng buộc và biến tự do

Để thế đúng, trước hết cần biết **lambda nào đang ràng buộc tên biến nào**.

Trong `λx.M`, ký hiệu `λx` ràng buộc các lần xuất hiện phù hợp của `x` **trong thân M**. Một lần xuất hiện của biến không được lambda tương ứng ràng buộc được gọi là **biến tự do** (*free variable*).

Ví dụ:

~~~text
λx.x                 -- x bị ràng buộc
λx.x y               -- x bị ràng buộc, y tự do
λx.λy.x y            -- x và y đều bị ràng buộc
λx.λx.x              -- x ở thân trong cùng do λx trong cùng ràng buộc
(λx.x) y             -- y tự do; x trong hàm đã bị ràng buộc
~~~

Tập biến tự do được định nghĩa đệ quy:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\;N) &= FV(M)\cup FV(N),\\
FV(\lambda x.M) &= FV(M)\setminus\{x\}.
\end{aligned}
\]

Ví dụ:

\[
FV(\lambda x.x\;y)=\{y\},
\qquad
FV((\lambda x.x)\;y)=\{y\},
\qquad
FV(\lambda x.\lambda y.x\;y)=\varnothing.
\]

Khái niệm **biến tự do** gắn với **ngữ cảnh**. Trong một chương trình thực tế, biến tự do của một hàm có thể tương ứng với giá trị được **closure** giữ từ phạm vi bên ngoài. Trong lambda calculus hình thức, biến tự do là các tên chưa được ràng buộc bởi chính biểu thức đang xét.

### 3.1. Shadowing: lambda bên trong che tên bên ngoài

~~~text
λx.λx.x
    ^  ^
    |  +-- x trong thân do λx bên trong ràng buộc
    +----- λx bên ngoài không còn tác động lên x đó
~~~

Vì thế:

~~~text
(λx.λx.x) a
→β λx.x
~~~

Không được thế `a` vào `x` bên trong `λx.x`, bởi các `x` đó **không tự do đối với thân của lambda ngoài**. Đây là nguyên tắc phạm vi, không phải ngoại lệ tùy ý.

## 4. Alpha-conversion: đổi tên biến bị ràng buộc

Trước khi rút gọn một biểu thức, ta có thể cần **đổi tên tham số** để tránh xung đột. Phép đổi tên này là **alpha-conversion (α-conversion)**.

\[
\lambda x.M \;\equiv_{\alpha}\; \lambda z.M[x:=z]
\]

với điều kiện \(z\) là tên **mới, thích hợp** và việc đổi tên chỉ tác động tới các lần xuất hiện do chính `λx` ràng buộc; không được bắt biến tự do hoặc thay các biến bị một lambda cùng tên bên trong ràng buộc.

Ví dụ hợp lệ:

~~~text
λx.x            ≡α λz.z
λx.λy.x         ≡α λp.λy.p
λx.λx.x         ≡α λz.λx.x
~~~

Ví dụ **không tương đương alpha**:

~~~text
λx.y      ≠α λy.y
~~~

Biểu thức bên trái có `y` **tự do**; biểu thức bên phải có `y` **bị ràng buộc**. Đổi tên từ `x` thành `y` ở đây làm thay đổi ý nghĩa của biểu thức.

Hai biểu thức tương đương alpha chỉ khác ở **tên của biến bị ràng buộc**. Trong nhiều lập luận lambda calculus, các biểu thức này được coi là có cùng ý nghĩa.

## 5. Capture-avoiding substitution: không để biến bị "bắt"

Thách thức quan trọng nhất khi thực hiện beta-reduction là **tránh bắt biến** (*variable capture*). Nếu thay một đối số chứa biến tự do vào dưới một lambda cùng tên, biến đó có thể bất ngờ trở thành biến bị ràng buộc.

Xét:

\[
(\lambda x.\lambda y.x)\;y.
\]

Nếu thay thế *ngây thơ* `x` bằng `y`:

~~~text
(λx.λy.x) y
→ sai: λy.y
~~~

Ở đối số ban đầu, `y` là **biến tự do**. Sau phép thế sai, `y` lại bị lambda `λy` trong kết quả ràng buộc. Hàm vốn phải trả về **giá trị `y` được cung cấp từ bên ngoài**, nhưng `λy.y` lại là **hàm đồng nhất** nhận một giá trị mới. Hai hành vi hoàn toàn khác nhau.

Cách đúng là **đổi tên tham số bên trong trước khi thế**:

~~~text
(λx.λy.x) y
≡α (λx.λz.x) y     -- đổi y bị ràng buộc thành z mới
→β λz.y             -- thế x bằng y, y vẫn tự do
~~~

Kết quả đúng là **\(\lambda z.y\)**. `z` là một tên mới không xuất hiện gây xung đột trong biểu thức. Có thể chọn tên mới khác, chẳng hạn `t`, và kết quả **\(\lambda t.y\)** vẫn tương đương alpha.

### 5.1. Quy tắc phép thế đệ quy

Ký hiệu \(M[x:=N]\) là **phép thế tránh bắt biến**. Với \(y\ne x\), ta có:

| Trường hợp | Quy tắc |
| --- | --- |
| Gặp chính biến cần thay | \(x[x:=N]=N\) |
| Gặp biến khác | \(y[x:=N]=y\) |
| Gặp áp dụng hàm | \((M\;P)[x:=N]=(M[x:=N])\;(P[x:=N])\) |
| Gặp lambda ràng buộc chính x | \((\lambda x.M)[x:=N]=\lambda x.M\) |
| Gặp lambda ràng buộc y khác x và \(y\notin FV(N)\) | \((\lambda y.M)[x:=N]=\lambda y.(M[x:=N])\) |
| Gặp lambda ràng buộc y khác x nhưng \(y\in FV(N)\) | Đổi tên `y` thành một biến mới phù hợp, rồi thế tiếp |

Trong trường hợp cuối, chọn \(z\) **mới** và không gây xung đột với các biến liên quan, rồi thực hiện:

\[
(\lambda y.M)[x:=N]
\;\equiv_{\alpha}\;
\lambda z.\big(M[y:=z]\big)[x:=N],
\]

trong đó thao tác đổi `y` thành `z` phải **chỉ đổi các lần xuất hiện do lambda đang xét ràng buộc**. Có thể hiểu đơn giản: **đừng đổi nhầm các biến thuộc lambda bên trong**.

Lưu ý: nếu `x` không xuất hiện tự do trong phần thân cần thế, phép thế không làm thay đổi kết quả; việc đổi tên có thể được bỏ qua.

### 5.2. Một ví dụ có nhiều lớp phạm vi

~~~text
(λx.λy.λz.x y) y

≡α (λx.λu.λz.x u) y
→β λu.λz.y u
~~~

Trước khi thế, tên `y` của lambda giữa phải đổi thành `u` để tránh bắt `y` tự do từ đối số. Tên `z` không xung đột nên được giữ nguyên. Kết quả là hàm hai tham số có thân **`y u`**, trong đó `y` vẫn tự do.

Nguyên tắc thực hành: **xác định biến tự do trong đối số, sau đó kiểm tra các lambda bao quanh vị trí thế**. Nếu có trùng tên, cần alpha-conversion trước.

## 6. Beta-reduction từng bước: chọn redex và thực hiện

Một biểu thức có thể chứa nhiều vị trí rút gọn. Khi làm bài tập, nên dùng quy trình nhất quán:

1. **Khoanh redex**: tìm `(λx.M) N`, tức lambda được áp dụng trực tiếp vào đối số.
2. **Xác định phạm vi** của `x`; ghi chú các lambda bên trong và biến tự do của `N`.
3. **Alpha-conversion nếu cần** để tránh bắt biến.
4. **Thế các lần xuất hiện tự do của x** trong `M` bằng `N`.
5. **Lặp lại** cho redex tiếp theo đến khi đạt kết quả yêu cầu hoặc nhận ra quá trình không kết thúc.

Ví dụ:

~~~text
((λx.λy.x y) (λz.z)) a
→β (λy.(λz.z) y) a
→β (λz.z) a
→β a
~~~

Ở bước đầu, toàn bộ **`λz.z`** được thế vào vị trí `x`. Ở bước tiếp theo, ta áp dụng hàm mới cho `a`. Cuối cùng, hàm identity trả lại `a`.

### 6.1. Beta-redex không đồng nghĩa với mọi phép áp dụng

~~~text
f x                 -- chưa là beta-redex: f không hiện ra dưới dạng lambda
(λx.x) y            -- là beta-redex
((λx.x) f) y        -- chứa beta-redex (λx.x) f ở bên trong
λz.((λx.x) z)       -- chứa beta-redex trong thân hàm
~~~

Một biểu thức **không có beta-redex ở bất kỳ vị trí nào** được gọi là **beta-normal form**. Ví dụ **`λx.x`**, **`f a`** (với `f` và `a` là biến) đều không có beta-redex; biểu thức **`λz.((λx.x) z)`** thì vẫn còn redex trong thân.

### 6.2. Không cần thay bằng "giá trị cuối" ngay

Beta-reduction thế **một biểu thức**, không nhất thiết là kết quả đã tính xong. Xét:

~~~text
(λx.x x) ((λy.y) a)
→β ((λy.y) a) ((λy.y) a)
~~~

Bước trên là một phép beta-reduction hợp lệ theo cách rút gọn ngoài cùng: đối số chưa rút gọn đã được thay vào **hai vị trí**, tạo hai bản sao cú pháp. Ta cũng có thể rút gọn đối số trước rồi thực hiện:

~~~text
(λx.x x) ((λy.y) a)
→β (λx.x x) a
→β a a
~~~

Trong lambda calculus thuần túy, cả hai chuỗi có thể dẫn tới **`a a`**. Trong một runtime, việc *sao chép biểu thức* so với *đánh giá và chia sẻ kết quả* ảnh hưởng hiệu năng và có thể ảnh hưởng hành vi nếu đối số mang tác dụng phụ.

## 7. Chiến lược đánh giá: thứ tự rút gọn thay đổi điều gì?

Beta-reduction mô tả **bước biến đổi hợp lệ**, còn **chiến lược đánh giá** quyết định **redex nào được chọn trước**. Hai chiến lược phổ biến trong thảo luận lý thuyết:

| Chiến lược | Ý tưởng | Điểm cần chú ý |
| --- | --- | --- |
| **Normal-order** (ngoài cùng, bên trái trước) | Rút gọn redex ngoài cùng bên trái trước, kể cả khi đối số chưa được đánh giá | Nếu một beta-normal form tồn tại trong lambda calculus thuần, chiến lược này sẽ tìm được |
| **Applicative-order** (ưu tiên đối số/ở trong) | Cố gắng rút gọn đối số trước khi áp dụng hàm | Có thể lặp vô hạn dù cách rút gọn ngoài cùng có kết quả |

Đây là cách mô tả chiến lược rút gọn trong lambda calculus. Khi nói về **runtime** thực tế, thuật ngữ thường dùng là **call-by-value**, **call-by-name** và **call-by-need**; chúng không hoàn toàn tương đương với quy tắc "rút gọn mọi vị trí đến normal form" vì runtime thường chỉ đánh giá những phần cần cho chương trình.

### 7.1. Ví dụ kinh điển: đối số không kết thúc

Đặt:

\[
\Omega=(\lambda x.x\;x)(\lambda x.x\;x).
\]

Rút gọn \(\Omega\) cho ra **chính nó**:

~~~text
(λx.x x) (λx.x x)
→β (λx.x x) (λx.x x)
→β ...
~~~

Vì vậy, \(\Omega\) không có beta-normal form. Xét:

\[
(\lambda x.a)\;\Omega.
\]

**Rút gọn ngoài cùng**:

~~~text
(λx.a) Ω
→β a          -- x không được dùng trong thân
~~~

**Rút gọn đối số trước**:

~~~text
(λx.a) Ω
→ cố rút gọn Ω
→ Ω
→ Ω
→ ...         -- không đi đến lời gọi hàm ngoài
~~~

Đây là ví dụ cho thấy một biểu thức **có normal form** nhưng chiến lược ưu tiên đối số vẫn có thể không tìm được kết quả.

### 7.2. Call-by-value, call-by-name và call-by-need

| Mô hình | Hành vi khái quát |
| --- | --- |
| **Call-by-value** | Đánh giá đối số thành giá trị trước khi đi vào thân hàm. |
| **Call-by-name** | Trì hoãn đối số; mỗi lần cần có thể đánh giá lại biểu thức đối số. |
| **Call-by-need** | Trì hoãn và **chia sẻ/ghi nhớ** kết quả đánh giá để tránh tính lại cùng biểu thức. |

**JavaScript/TypeScript** chủ yếu dùng call-by-value khi gọi hàm thông thường; **Haskell** có đánh giá không nghiêm ngặt theo cách tiếp cận call-by-need. Các biểu thức được Haskell đánh giá tới mức cần thiết, không tự động được chuẩn hóa đầy đủ mọi thân hàm.

Với phép tính thuần, nhiều chiến lược có thể cho cùng kết quả khi đều kết thúc. Nhưng chúng có thể khác nhau rất lớn về thời gian, bộ nhớ và khả năng trả lời hữu hạn từ cấu trúc vô hạn.

### 7.3. Phân biệt normal form và weak head normal form

**Normal form** không còn beta-redex ở bất kỳ vị trí nào. Runtime lazy thường chỉ cần **weak head normal form (WHNF)**, tức biết hình thức ngoài cùng của giá trị, chẳng hạn là lambda hoặc là một constructor, chưa cần tính hết các trường bên trong.

Ví dụ Haskell:

~~~haskell
value = Just (1 + 2)
~~~

Để biết `value` có constructor **Just**, runtime chưa bắt buộc tính `1 + 2`. Nhưng khi cần in ra số bên trong, phép cộng mới bị yêu cầu. Vì vậy, **đánh giá một giá trị** và **rút gọn toàn bộ biểu thức về normal form** là hai mục tiêu khác nhau.

## 8. Chuẩn hóa và tính tương đương

Trong lambda calculus thuần, một biểu thức được gọi là **chuẩn hóa được** (*normalizing*) nếu có **ít nhất một chuỗi beta-reduction hữu hạn** đưa nó về beta-normal form.

Không phải mọi biểu thức đều chuẩn hóa được. Ví dụ \(\Omega\) ở trên không kết thúc. Sự tồn tại của beta-reduction **không phải bằng chứng rằng mọi chương trình đều dừng**.

Một tính chất nền tảng là **Church–Rosser / confluence**: nếu một biểu thức thuần có thể rút gọn theo hai hướng khác nhau, các kết quả trung gian đó có thể được rút gọn tiếp để tới một kết quả chung, xét tương đương alpha khi thích hợp.

~~~text
            M
           / \
          /   \
         v     v
        M1     M2
          \   /
           v v
            P
~~~

Hệ quả quan trọng: **nếu beta-normal form tồn tại, nó là duy nhất tới tương đương alpha**. Điều này không có nghĩa là mọi thứ tự đánh giá đều kết thúc; một chiến lược có thể mắc kẹt trong chuỗi rút gọn vô hạn.

### 8.1. Alpha, beta và eta không phải một

Ba tên gọi xuất hiện nhiều trong các nền tảng hình thức:

| Quy tắc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Alpha (α)** | `λx.x ≡α λy.y` | Đổi tên biến bị ràng buộc hợp lệ |
| **Beta (β)** | `(λx.M) N →β M[x:=N]` | Áp dụng hàm bằng phép thế |
| **Eta (η)** | `λx.f x →η f` nếu `x ∉ FV(f)` | Dạng rút gọn theo cách nhìn hàm bằng hành vi áp dụng của nó |

Eta-reduction dựa trên quan điểm **extensionality**: hai hàm là tương đương khi cho cùng kết quả với mọi đối số thích hợp. Trong ngôn ngữ thực tế có hiệu ứng, khác biệt giữa thời điểm tính biểu thức, thời điểm phát sinh lỗi và tương tác I/O có thể khiến biến đổi giống eta **không bảo toàn hành vi quan sát được**. Không nên áp dụng máy móc quy tắc hình thức của hệ thuần vào mã tùy ý có tác dụng phụ.

## 9. Beta-reduction và tính thay thế tương đương

**Referential transparency (tính thay thế tương đương)** là ý tưởng rằng một biểu thức có thể được thay bằng giá trị của nó mà không thay đổi ý nghĩa chương trình trong cùng ngữ cảnh. Khi mọi phép tính đều thuần, việc biến đổi và hợp thành biểu thức bằng lambda calculus trở thành cách suy luận mạnh mẽ về chương trình.

Ví dụ với phép tính thuần trong TypeScript:

~~~typescript
const increment = (n: number): number => n + 1;
const twice = (f: (n: number) => number) =>
  (x: number): number => f(f(x));

const result = twice(increment)(3); // 5
~~~

Về mặt ý tưởng:

~~~text
twice(increment)(3)
→β ((x) => increment(increment(x)))(3)
→β increment(increment(3))
→  increment(4)
→  5
~~~

Ký hiệu `→β` ở đây biểu thị **cách suy luận bằng phép thế**, còn việc thực thi thật của JavaScript có ngữ nghĩa gọi hàm, tham chiếu tới closure và các bước tính số nguyên tương ứng. Khi `increment` là hàm thuần và đầu vào cố định, ta dễ dàng kiểm tra kết quả mà không cần môi trường bên ngoài.

### 9.1. Vì sao hiệu ứng phụ khiến thay thế tùy tiện không an toàn?

Xét lời gọi sử dụng số ngẫu nhiên:

~~~typescript
const duplicateSum = (x: number): number => x + x;

const a = duplicateSum(Math.random());
~~~

Trong JavaScript, **Math.random()** được gọi một lần để lấy giá trị truyền cho `x`. Nếu thay trực tiếp biểu thức đối số vào mọi chỗ dùng `x`:

~~~typescript
// Không tương đương về hành vi với a:
const b = Math.random() + Math.random();
~~~

`b` gọi nguồn ngẫu nhiên **hai lần**; `a` chỉ gọi **một lần**. Beta-reduction trong **lambda calculus thuần** không mô hình hóa trực tiếp trạng thái và hiệu ứng của `Math.random()` theo kiểu này. Nếu xem phép thế cú pháp như một phép tối ưu hóa tùy ý trong ngôn ngữ call-by-value có hiệu ứng, ta có thể làm đổi kết quả quan sát được.

Một ví dụ khác:

~~~typescript
const ignore = (_: number): number => 42;
const result = ignore(console.log("side effect") as unknown as number);
~~~

JavaScript phải đánh giá đối số trước khi gọi hàm nên lệnh ghi log vẫn xảy ra, dù tham số không được sử dụng. Biến đổi theo kiểu:

~~~text
(λx.42) N →β 42
~~~

có thể bỏ qua `N` trong lambda calculus thuần hoặc dưới chiến lược lazy, nhưng **không tương đương với việc bỏ đánh giá đối số có hiệu ứng trong JavaScript**. Khi chuyển từ lý thuyết sang tối ưu hóa mã thật, phải tôn trọng chiến lược đánh giá và mô hình hiệu ứng của ngôn ngữ.

## 10. Liên hệ với dữ liệu bất biến và hợp thành hàm

Beta-reduction dễ suy luận vì mỗi lần áp dụng hàm diễn tả một **quan hệ giữa đầu vào và biểu thức kết quả**, không đòi thay đổi biến toàn cục. Đây là nền tảng cho nhiều kỹ thuật FP:

- **Hàm thuần** giúp các phép thế tương ứng với cách suy luận về kết quả mà không cần mô phỏng hiệu ứng ngoài.
- **Dữ liệu bất biến** giúp giá trị đã truyền vào không bị thay đổi bất ngờ trong quá trình các hàm khác sử dụng.
- **Hàm bậc cao** nhận hoặc trả hàm; beta-reduction cho phép diễn giải rõ từng lớp áp dụng.
- **Hợp thành hàm** mô tả luồng dữ liệu bằng các phép áp dụng liên tiếp.
- **Đệ quy** có thể biểu diễn bằng tự tham chiếu và các điểm bất động, đồng thời đặt ra vấn đề liệu quá trình rút gọn có kết thúc không.
- **Lazy evaluation** cho phép chỉ rút gọn các phần cần để trả kết quả quan sát, chẳng hạn tiền tố hữu hạn của dãy vô hạn.

Ví dụ hợp thành:

\[
(\lambda x.f(g\;x))\;a
\longrightarrow_{\beta} f(g\;a).
\]

Người viết hàm có thể suy luận kết quả từ `g(a)` rồi `f(...)`, miễn là các giá trị và phép gọi tuân theo giả thiết phù hợp. Trong hệ thống nghiệp vụ, cách tổ chức thường gặp là giữ các phép biến đổi dữ liệu trong một **lõi hàm thuần**, rồi đặt đọc/ghi tệp, database, HTTP và đồng hồ tại **lớp biên thực hiện hiệu ứng**.

### 10.1. Beta-reduction có "thực hiện cập nhật biến" không?

**Không.** Quy tắc beta **thay thế một biểu thức bằng biểu thức khác**, không phải phép gán làm thay đổi ô nhớ. Một trình thông dịch có thể dùng môi trường ánh xạ tên biến tới giá trị thay vì sao chép cú pháp; về mặt ngữ nghĩa thuần, hai cách triển khai có thể được thiết kế để bảo toàn cùng kết quả.

Điều này giải thích vì sao **immutable data** phù hợp với lối suy luận FP: một biểu thức đã có ý nghĩa rõ ràng khi xét theo đầu vào thì việc tái sử dụng nó không đòi hỏi theo dõi lịch sử sửa đổi trạng thái chia sẻ.

## 11. Vị trí của Functor và Monad trong bức tranh hình thức

**Beta-reduction** là quy tắc cơ bản cho **áp dụng hàm**. **Functor** và **Monad** là các cấu trúc trừu tượng ở cấp cao hơn, hữu ích khi muốn biến đổi hoặc nối các phép tính bên trong một **ngữ cảnh** như `Maybe`, `List`, `Result` hoặc `IO`.

Ví dụ Haskell:

~~~haskell
fmap (\x -> x + 1) (Just 2)
-- Just 3

Just 2 >>= (\x -> Just (x + 1))
-- Just 3
~~~

Ở mức ý tưởng, lambda **`(\x -> x + 1)`** khi nhận giá trị `2` vẫn sử dụng quy tắc áp dụng hàm để cho ra phép tính **`2 + 1`**. Nhưng:

- **Functor / fmap** mô tả **cách áp dụng một hàm trong một ngữ cảnh** mà vẫn giữ cấu trúc ngữ cảnh.
- **Monad / bind (`>>=`)** mô tả **cách nối các bước trả về giá trị cùng dạng ngữ cảnh**.
- **Beta-reduction** không tự định nghĩa ý nghĩa của `Just`, không tự tạo hệ xử lý lỗi và không tự giải thích I/O. Các cấu trúc ấy có những quy tắc và luật đại số riêng.

Đặc biệt, **Monad không đồng nghĩa với tác dụng phụ**: `Maybe` có thể được sử dụng hoàn toàn thuần túy; `IO` là một cơ chế biểu diễn tương tác bên ngoài trong Haskell. Phần lý thuyết lambda là cơ sở để đọc những hàm được truyền cho `fmap` hoặc `>>=`, nhưng không thay thế việc hiểu luật và ngữ nghĩa của từng cấu trúc.

## 12. Những lỗi điển hình khi rút gọn beta

| Sai lầm | Ví dụ sai | Cách sửa |
| --- | --- | --- |
| **Bỏ qua phạm vi biến** | `(λx.λx.x) a → λx.a` | Kết quả đúng là `λx.x`; `x` bên trong đã được lambda trong cùng ràng buộc. |
| **Bắt biến tự do** | `(λx.λy.x) y → λy.y` | Alpha-conversion `λy` thành `λz` trước: kết quả `λz.y`. |
| **Hiểu sai kết hợp áp dụng** | Đọc `f x y` là `f (x y)` | Mặc định là `(f x) y`. |
| **Đánh đồng beta với tính toán số** | `(λx.x+1) 2 →β 3` trong một bước | Bước beta ra `2+1`; bước số học sau mới ra `3`. |
| **Nghĩ cứ có redex là sẽ dừng** | Cố tính \(\Omega\) tới kết quả | \(\Omega\) rút gọn mãi về chính nó. |
| **Cho rằng mọi thứ tự rút gọn đều kết thúc nếu có đáp án** | Cố tính đối số \(\Omega\) trong `(λx.a) Ω` | Normal-order trả `a`; ưu tiên đối số có thể không dừng. |
| **Thay biểu thức có hiệu ứng như biểu thức thuần** | Nhân đôi `Math.random()` khi thế vào `x+x` | Phải giữ đúng cơ chế đánh giá đối số và số lần phát sinh hiệu ứng. |
| **Đổi tên biến tự do** | `λx.y ≡α λy.y` | Chỉ đổi tên biến bị ràng buộc khi không gây bắt biến. |

Nếu gặp biểu thức phức tạp, nên dùng ngoặc đầy đủ, ghi rõ biến tự do và đổi tên biến bị ràng buộc ngay khi có nguy cơ xung đột.

## 13. Thực hành: tự rút gọn và đối chiếu

### Bài 1 — Identity và shadowing

Hãy thực hiện beta-reduction:

~~~text
A. (λx.x) (λy.y)
B. (λx.λx.x) a
C. ((λx.λy.x) a) b
~~~

**Lời giải:**

~~~text
A. (λx.x) (λy.y)
   →β λy.y

B. (λx.λx.x) a
   →β λx.x

C. ((λx.λy.x) a) b
   →β (λy.a) b
   →β a
~~~

Ở B, lambda `λx` bên trong **che** tên của lambda bên ngoài nên không thế `a` vào phần thân đó. Ở C, hàm chọn đối số thứ nhất.

### Bài 2 — Phát hiện bắt biến

Rút gọn:

~~~text
(λx.λy.x y) y
~~~

**Lời giải:**

~~~text
(λx.λy.x y) y
≡α (λx.λz.x z) y
→β λz.y z
~~~

Kết quả **`λz.y z`**, trong đó **`y` vẫn tự do**. Kết quả `λy.y y` là sai vì đã bắt biến `y` của đối số.

### Bài 3 — Hàm áp dụng hai lần

Rút gọn biểu thức:

~~~text
((λf.λx.f (f x)) (λn.n + 1)) 2
~~~

**Lời giải:**

~~~text
((λf.λx.f (f x)) (λn.n + 1)) 2
→β (λx.(λn.n + 1) ((λn.n + 1) x)) 2
→β (λn.n + 1) ((λn.n + 1) 2)
→β (λn.n + 1) (2 + 1)
→δ (λn.n + 1) 3
→β 3 + 1
→δ 4
~~~

Các bước `→δ` tính phép cộng; các bước `→β` thực hiện thế biểu thức.

### Bài 4 — Tự do hay bị ràng buộc?

Tính tập biến tự do của:

~~~text
A. λx. x y
B. (λx. x) (y z)
C. λx.λy. x (y z)
~~~

**Đáp án:**

~~~text
FV(A) = {y}
FV(B) = {y, z}
FV(C) = {z}
~~~

Ở C, cả `x` và `y` đều bị ràng buộc; chỉ `z` tự do. Đây là kỹ năng cần làm nhanh trước khi alpha-conversion hoặc thế đối số phức tạp.

### Bài 5 — Hai thứ tự rút gọn

Cho \(\Omega=(\lambda t.t\;t)(\lambda t.t\;t)\). Hãy so sánh:

~~~text
(λx.result) Ω
~~~

**Đáp án:** nếu chọn **beta-redex ngoài cùng** trước, kết quả là **`result`** sau một bước. Nếu cố rút gọn \(\Omega\) trước, quá trình lặp vô hạn. Kết luận không phải "beta-reduction mâu thuẫn", mà là **thứ tự lựa chọn redex ảnh hưởng khả năng kết thúc của quá trình đánh giá**.

### Bài 6 — Liên hệ chương trình thực tế

Xem mã TypeScript:

~~~typescript
const calculateTwice = (x: number): number => x + x;
const twicePure = calculateTwice(10);
const twiceRandom = calculateTwice(Math.random());
~~~

**Câu hỏi:** có thể thay đối số vào thân hàm theo kiểu `x + x` rồi nhân đôi mọi lần xuất hiện của biểu thức đối số không?

**Gợi ý lời giải:** với `10`, việc thay hai lần vẫn giữ nguyên kết quả vì đó là giá trị thuần. Với `Math.random()`, thực thi JavaScript đánh giá đối số một lần rồi truyền giá trị đã tính; thay bằng `Math.random() + Math.random()` thay đổi số lần gọi nguồn ngẫu nhiên. Khi suy luận từ beta-reduction sang ngôn ngữ có hiệu ứng, phải giữ đúng ngữ nghĩa call-by-value hoặc dùng cơ chế biểu diễn hiệu ứng tường minh.

## 14. Tự kiểm tra trước khi kết luận một phép biến đổi hợp lệ

Khi cần rút gọn hoặc tối ưu hóa biểu thức theo tinh thần FP, hãy kiểm tra:

1. **Đúng redex chưa?** Một lambda có thực sự đang được áp dụng vào đối số không?
2. **Hiểu đúng dấu ngoặc chưa?** Phép áp dụng kết hợp bên trái và thân lambda có phạm vi chính xác thế nào?
3. **Biến nào tự do, biến nào bị ràng buộc?** Lambda lồng nhau có che tên biến hay không?
4. **Có nguy cơ bắt biến khi thế không?** Nếu có, phải alpha-conversion bằng tên mới phù hợp.
5. **Thế đúng lần xuất hiện tự do của tham số chưa?** Không thay biến thuộc lambda ràng buộc lại cùng tên.
6. **Đã phân biệt bước beta với phép toán nguyên thủy chưa?** Phép cộng không phải bản thân quy tắc beta.
7. **Mục tiêu là normal form hay chỉ kết quả quan sát được?** Runtime eager/lazy có thể không đánh giá cùng một lượng biểu thức.
8. **Có tác dụng phụ, không kết thúc hoặc chi phí nhân đôi công việc không?** Những điều này quyết định phép biến đổi hình thức có an toàn khi chuyển thành tối ưu hóa mã thực hay không.

**Beta-reduction** cho ta một quy tắc rất nhỏ: áp dụng hàm bằng cách **thế đối số vào những vị trí tham số xuất hiện tự do**, và **tránh bắt biến**. Từ quy tắc ấy hình thành cách đọc hàm bậc cao, hợp thành và suy luận về kết quả trong Functional Programming. Khi kết hợp với **alpha-conversion**, hiểu biết về **chiến lược đánh giá** và việc **cô lập tác dụng phụ**, ta có thể áp dụng lập luận hình thức vào chương trình thực tế mà vẫn giữ đúng ngữ nghĩa và các đánh đổi khi thực thi.
