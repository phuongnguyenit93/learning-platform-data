# Kiểm tra quy luật Functor, Applicative hoặc Monad cho kiểu tự xây dựng

Một kiểu dữ liệu có phương thức `map` chưa chắc đã là **Functor đúng nghĩa**. Một lớp có `flatMap` cũng chưa chắc thỏa những tính chất mà người dùng kỳ vọng ở **Monad**. Các phương thức đó cần tuân những **quy luật đại số** (*algebraic laws*) để phép biến đổi/hợp thành có thể được thay thế, sắp xếp lại theo luật và tái sử dụng mà không làm đổi ý nghĩa.

Với một kiểu chứa giá trị như `Maybe<T>`, `Box<T>` hoặc một kiểu xử lý kết quả do nhóm tự xây, kiểm thử từng ví dụ kiểu `map(2, x -> x + 1) == 3` **chưa đủ**. Một implementation có thể đúng với các ví dụ đơn giản nhưng sai khi đầu vào rỗng, có nhiều phép biến đổi liên tiếp, có nhiều hàm được áp dụng cùng lúc hoặc có tác dụng phụ ẩn.

Ví dụ, cùng một giá trị `m`, hai cách sau phải tương đương nếu `map` tuân **luật hợp thành của Functor**:

```java
m.map(f).map(g);
m.map(f.andThen(g));
```

Với Monad, sự tương đương còn sâu hơn:

```java
m.flatMap(f).flatMap(g);
m.flatMap(x -> f.apply(x).flatMap(g));
```

Nếu chúng cho kết quả khác nhau trong những điều kiện hợp lệ, kiểu tự xây có thể **không tuân luật** và không an toàn để suy luận bằng các phép biến đổi đại số quen thuộc.

Bài thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ áp dụng tư duy **pure function, dữ liệu bất biến, hợp thành, Functor/Applicative/Monad và quản lý tác dụng phụ** để thiết kế kiểm thử luật cho một kiểu tự xây dựng. Bài dùng Java 8 làm nền; phần công cụ kiểm thử sẽ phân biệt **ví dụ tự chạy không cần thư viện** với **unit/property-based testing** cần phụ thuộc bổ sung. Java chưa có higher-kinded type (HKT) trực tiếp, nên những phép thử trên được viết cho **kiểu cụ thể**, không giả định có thể khai báo `F<A>` tổng quát như trong một số ngôn ngữ FP khác.

**Đích đến:** viết một kiểu `Maybe<T>` nhỏ, kiểm thử **2 luật Functor, 4 luật Applicative và 3 luật Monad**, kiểm tra sự nhất quán giữa các API, xem phản ví dụ cố ý sai luật và biết giới hạn của việc so sánh kết quả bằng `equals`.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu sự khác nhau giữa **kiểm thử ví dụ**, **kiểm thử quy luật** và **chứng minh hình thức**.
2. Viết đúng và diễn giải bằng lời **identity/composition** của Functor.
3. Viết đúng **identity, homomorphism, interchange, composition** của Applicative.
4. Viết đúng **left identity, right identity, associativity** của Monad.
5. Thiết kế `pure`/`of`, `map`, `ap` và `flatMap` trên kiểu tự xây mà không đánh mất ngữ cảnh khi không có giá trị.
6. Xây ma trận trường hợp cho `None` và `Some`, lựa chọn hàm thuần, giá trị biên và nhánh rỗng.
7. Kiểm tra **coherence** giữa `map`, `ap` và `flatMap` nếu kiểu hỗ trợ cả ba.
8. Tránh so sánh identity object hoặc so sánh tham chiếu của `Function` thay cho **ngữ nghĩa giá trị**.
9. Thiết kế property generator và cách **thu nhỏ phản ví dụ** (*shrinking*) mà không coi việc chạy nhiều lần là chứng minh.
10. Phân tích vì sao `null`, exception, state mutation, log, I/O hoặc điều kiện về thứ tự có thể làm kiểm thử luật gây hiểu lầm.
11. Biết đưa cùng phương pháp vào một kiểu như `Writer`, `Validation` hoặc `Result`, và nhận ra nơi các mô hình khác nhau có luật khác nhau.

## 1. Kiểm thử ví dụ không thay thế kiểm thử quy luật

Kiểm thử ví dụ hỏi một đầu vào cụ thể cho kết quả gì:

```java
Maybe<Integer> value = Maybe.pure(5);

Maybe<Integer> actual =
    value.map(n -> n + 1);

// Mong actual == Some(6).
```

Kiểm thử quy luật hỏi **một mối quan hệ phải đúng với mọi đầu vào hợp lệ**:

```text
map(identity, m) == m
```

Trong đó `m` là bất kỳ giá trị `Maybe<T>` hợp lệ; `identity` trả nguyên đầu vào.

Đây không phải khác biệt về tên test mà là về **phạm vi hợp đồng**.

| Cách kiểm thử | Câu hỏi | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Kiểm thử ví dụ | Với `Some(5)`, `map(+1)` cho gì? | Dễ đọc, chẩn đoán nhanh | Có thể bỏ sót nhánh và tương tác |
| Kiểm thử quy luật | `map(id)` có giữ nguyên ý nghĩa mọi `m` không? | Bắt lỗi cấu trúc của abstraction | Phải chọn đúng miền và cách so sánh |
| Property-based | Có thể tạo nhiều `m`, `f`, `g` để tìm phản ví dụ? | Phủ nhiều tổ hợp hơn | Dữ liệu sinh chưa chắc đủ, vẫn là kiểm thử hữu hạn |
| Chứng minh hình thức | Luật đúng cho mọi đầu vào trong mô hình đã định nghĩa? | Bảo đảm mạnh dưới các giả định | Đòi mô hình và lập luận chính xác |

Tốt nhất là **kết hợp**: ví dụ rõ nghĩa để nêu kỳ vọng, quy luật để kiểm tra cấu trúc, property-based để mở rộng phạm vi và review/chứng minh khi hợp đồng đặc biệt quan trọng.

## 2. Kiểu có `map` chưa đủ để được gọi là Functor

Một phương thức Java có chữ ký:

```java
<R> Maybe<R> map(Function<? super T, ? extends R> f);
```

chỉ nói rằng ta có thể biến một `Maybe<T>` thành `Maybe<R>` qua hàm `f`. Chữ ký **không bảo đảm**:

- `map(identity)` giữ nguyên giá trị.
- Áp dụng hai hàm lần lượt tương đương hợp thành chúng.
- Không tùy tiện gọi hàm nhiều lần.
- Không đánh mất trạng thái `Some`/`None`.
- Không đọc hoặc sửa trạng thái ngoài.

Đó là lý do thuật ngữ **Functor** bao gồm cả **thao tác** và **luật**.

Tương tự:

```java
Maybe<B> ap(Maybe<Function<A, B>> ff, Maybe<A> fa);
Maybe<R> flatMap(Function<T, Maybe<R>> f);
```

có thể được viết và biên dịch nhưng chưa chắc có ngữ nghĩa Applicative/Monad đúng. Những luật đại số mới mô tả **quan hệ giữa các cách hợp thành** mà người dùng API được phép dựa vào.

### Vì sao điều này quan trọng với refactor?

Nếu luật đúng, ta có thể thay:

```java
m.map(f).map(g)
```

bằng:

```java
m.map(f.andThen(g))
```

mà giữ ngữ nghĩa được phép quan sát của abstraction. Nếu `map` bí mật ghi log, gọi hàm hai lần, đếm số phép biến đổi hoặc làm mất phần tử, những phép viết lại tưởng vô hại có thể làm đổi kết quả.

## 3. Bốn khái niệm cần chuẩn bị trước khi kiểm thử

**Kiểu ngữ cảnh:** `F<A>` trong ký hiệu FP là một cấu trúc chứa hoặc bao quanh giá trị kiểu `A`. Trong Java, ví dụ cụ thể là `Maybe<A>`, `List<A>`, `Optional<A>`; Java **không có cú pháp HKT native** để khai báo một biến kiểu `F` rồi viết `F<A>` tùy ý.

**Hàm thuần:** `f : A -> B` luôn tạo kết quả theo cùng đầu vào, không thay đổi trạng thái quan sát được ngoài phép tính. Điều này giúp so sánh các biểu thức được hợp thành ở những cách khác nhau.

**Đơn vị thuần:** `pure(a)` đưa một giá trị `a` vào ngữ cảnh mà không tự thêm hiệu ứng ngoài ý muốn. Với `Maybe`, ta dùng `Some(a)`.

**Tương đương:** ký hiệu `≃` nghĩa là hai kết quả **tương đương về quan sát theo hợp đồng** của kiểu. Nó **không nhất thiết đòi cùng một object `==`**.

Ví dụ:

```text
Some(5) ≃ Some(5)
None    ≃ None
Some(5) ≄ Some(6)
```

Với `Maybe<T>`, một `equals` được thiết kế đúng có thể kiểm tra tương đương của kết quả chứa dữ liệu. Với `State<S,A>` có hàm bên trong, phải **chạy trên những state đại diện** rồi so kết quả và state mới; không so lambda bằng `==`.

## 4. Hai quy luật Functor

Gọi `m : F<A>`, `f : A -> B`, `g : B -> C`.

### 4.1. Identity

\[
map(id, m) \simeq m
\]

Diễn giải: đưa hàm đồng nhất (*identity*) qua ngữ cảnh **không được làm đổi giá trị hay cấu trúc có thể quan sát**.

Với Java:

```java
Maybe<Integer> mapped =
    m.map(Function.identity());

assertEquivalent(mapped, m);
```

Nếu `m = Some(4)` thì `mapped = Some(4)`; nếu `m = None` thì `mapped = None`.

Một implementation lỡ biến mọi giá trị thành `None` sẽ thất bại ngay ở luật này với `Some`.

### 4.2. Composition

\[
map(g, map(f,m))
\simeq
map(g \circ f, m)
\]

Trong Java, `f.andThen(g)` là hàm áp dụng `f` trước, `g` sau:

```java
Maybe<Integer> lhs = m
    .map(f)
    .map(g);

Maybe<Integer> rhs =
    m.map(f.andThen(g));

assertEquivalent(lhs, rhs);
```

Đặt `f(x) = x + 1`, `g(x) = x * 2`:

```text
Some(3).map(f).map(g)   = Some(8)
Some(3).map(f.andThen(g)) = Some(8)

None.map(f).map(g)      = None
None.map(f.andThen(g))  = None
```

**Không được chỉ thử `Some`:** nhánh `None` có thể bị implementation xử lý sai, ví dụ gọi `f` dù không có giá trị, tạo `Some(default)` hoặc ném exception.

## 5. Applicative thêm khả năng áp dụng hàm đang nằm trong ngữ cảnh

Functor cho phép biến đổi một giá trị `F<A>` bằng một hàm thường `A -> B`. **Applicative** cho phép **cả hàm cũng nằm trong ngữ cảnh**:

```text
pure : A -> F<A>
ap   : F<(A -> B)> × F<A> -> F<B>
```

Một `Maybe` cụ thể có thể biểu diễn:

```java
static <A, B> Maybe<B> ap(
    Maybe<Function<A, B>> function,
    Maybe<A> argument
);
```

Ví dụ:

```text
ap(Some(x -> x + 1), Some(3)) = Some(4)
ap(None, Some(3))             = None
ap(Some(x -> x + 1), None)   = None
ap(None, None)                = None
```

Với Applicative, không chỉ kiểm tra bốn trường hợp trên mà còn cần **bốn quy luật chuẩn** bên dưới. Trong các công thức, ký hiệu `<*>` biểu diễn `ap` và `pure` đưa giá trị vào ngữ cảnh.

## 6. Applicative — luật Identity

\[
pure(id) <*> v \simeq v
\]

Ý nghĩa: một hàm đồng nhất nằm trong ngữ cảnh, khi áp dụng cho `v`, phải giữ nguyên `v`.

Java:

```java
Function<Integer, Integer> id =
    Function.identity();

Maybe<Integer> lhs =
    Maybe.ap(Maybe.pure(id), v);

assertEquivalent(lhs, v);
```

Thử `v = Some(4)` và `v = None`.

**Lỗi điển hình:** `ap` không kiểm tra nhánh argument rỗng hoặc tự tạo giá trị mặc định; `pure(id) <*> None` khi đó không còn là `None`.

## 7. Applicative — luật Homomorphism

\[
pure(f) <*> pure(x)
\simeq
pure(f(x))
\]

Diễn giải: nếu cả hàm và đối số đều được nâng vào ngữ cảnh thuần, việc áp dụng chúng trong ngữ cảnh phải tương đương tính `f(x)` trước rồi nâng kết quả.

Java:

```java
Function<Integer, Integer> f = n -> n * 3;
int x = 4;

Maybe<Integer> lhs =
    Maybe.ap(Maybe.pure(f), Maybe.pure(x));

Maybe<Integer> rhs =
    Maybe.pure(f.apply(x));

assertEquivalent(lhs, rhs); // Some(12) ≃ Some(12)
```

Luật này đặc biệt có ích để phát hiện `ap` tự thêm biến đổi, bỏ qua hàm, hoán đổi tham số hoặc xử lý sai `pure`.

**Giả định:** `f` là hàm thuần, hợp lệ trong miền đã chọn và không trả `null` nếu `pure` của kiểu cấm `null`.

## 8. Applicative — luật Interchange

\[
u <*> pure(y)
\simeq
pure(\lambda f . f(y)) <*> u
\]

Ở đây `u : F<(A -> B)>`, còn `y : A`.

Vế trái: lấy hàm nằm trong `u` áp dụng cho giá trị thuần `y`.

Vế phải: đưa thao tác **“áp dụng một hàm lên y”** vào ngữ cảnh, rồi áp dụng nó cho `u`.

Java:

```java
Maybe<Function<Integer, Integer>> u =
    Maybe.pure(n -> n + 5);

int y = 3;

Maybe<Integer> lhs =
    Maybe.ap(u, Maybe.pure(y));

Function<Function<Integer, Integer>, Integer> applyToY =
    f -> f.apply(y);

Maybe<Integer> rhs =
    Maybe.ap(Maybe.pure(applyToY), u);

assertEquivalent(lhs, rhs); // Some(8)
```

Thử thêm `u = None`. Cả hai vế phải trả `None`.

**Vì sao khó nhìn?** Vế phải đổi vai trò: **hàm nhận hàm** (`Function<Function<A,B>,B>`) được đưa vào ngữ cảnh và áp dụng cho đối tượng `u` chứa một hàm. Đây là một kiểm tra tốt cho sự nhất quán về **thứ tự và kiểu tham số** trong `ap`.

## 9. Applicative — luật Composition

\[
pure((\circ)) <*> u <*> v <*> w
\simeq
u <*> (v <*> w)
\]

Chọn các kiểu:

```text
u : F<(B -> C)>
v : F<(A -> B)>
w : F<A>
```

Phép `(\circ)` hợp thành hai hàm: `f ∘ g` nghĩa là `f(g(x))`.

Diễn giải: có thể áp dụng `v` cho `w`, sau đó đưa kết quả qua `u`; hoặc **nâng phép hợp thành hàm** vào ngữ cảnh rồi áp dụng liên tiếp. Hai cách phải tương đương.

Một dạng Java cho các hàm `Integer -> Integer`:

```java
Function<
    Function<Integer, Integer>,
    Function<
        Function<Integer, Integer>,
        Function<Integer, Integer>
    >
> compose = f -> g -> x -> f.apply(g.apply(x));

Maybe<Function<Integer, Integer>> u =
    Maybe.pure(x -> x + 3);

Maybe<Function<Integer, Integer>> v =
    Maybe.pure(x -> x * 2);

Maybe<Integer> w = Maybe.pure(5);

Maybe<Integer> lhs = Maybe.ap(
    Maybe.ap(
        Maybe.ap(Maybe.pure(compose), u),
        v
    ),
    w
);

Maybe<Integer> rhs =
    Maybe.ap(u, Maybe.ap(v, w));

assertEquivalent(lhs, rhs); // Some(13)
```

Trong bộ kiểm thử đầy đủ, ta còn phải thử `u`, `v` hoặc `w` rỗng. Đây là luật thường phát hiện một implementation `ap` **gộp ngữ cảnh không đúng thứ tự** hoặc thay đổi thông tin ngữ cảnh không theo luật kết hợp.

**Chú ý về ký hiệu:** `pure((∘))` là hàm hợp thành đã được **curry**; tức nhận một hàm, rồi nhận hàm khác, cuối cùng trả hàm hợp thành. Java cần nhiều tầng `Function` để biểu diễn cùng ý tưởng.

## 10. Monad và các phép tính phụ thuộc bước trước

Một Monad hỗ trợ:

```text
pure    : A -> M<A>
flatMap : M<A> × (A -> M<B>) -> M<B>
```

`flatMap` khác `map` ở chỗ hàm callback **tự trả kết quả trong ngữ cảnh**.

Với `Maybe`:

```java
Maybe<Integer> value = Maybe.pure(6);

Maybe<Integer> result =
    value.flatMap(n ->
        n % 2 == 0
            ? Maybe.pure(n / 2)
            : Maybe.none()
    );
```

Điều này hữu ích khi một bước **có thể thất bại bằng `None`** và kết quả bước tiếp theo chỉ được tính khi bước trước có giá trị.

Ba luật Monad mô tả cách **đưa giá trị vào ngữ cảnh** và **kết hợp các bước phụ thuộc**.

## 11. Monad — Left identity

\[
pure(a) \mathbin{>>=} f \simeq f(a)
\]

Ký hiệu `>>=` là `flatMap`/`bind`.

Java:

```java
int a = 6;

Function<Integer, Maybe<Integer>> f =
    n -> n % 2 == 0
        ? Maybe.pure(n / 2)
        : Maybe.none();

Maybe<Integer> lhs =
    Maybe.pure(a).flatMap(f);

Maybe<Integer> rhs =
    f.apply(a);

assertEquivalent(lhs, rhs);
```

Diễn giải: đưa một giá trị thuần vào ngữ cảnh rồi lập tức dùng `flatMap(f)` không được tạo thêm ảnh hưởng hoặc thay đổi kết quả so với gọi `f` trực tiếp.

Thử các `a` khác nhau, cả nhánh `f(a)` trả `Some` lẫn `None`.

## 12. Monad — Right identity

\[
m \mathbin{>>=} pure \simeq m
\]

Java:

```java
Maybe<Integer> lhs =
    m.flatMap(Maybe::pure);

Maybe<Integer> rhs = m;

assertEquivalent(lhs, rhs);
```

Luật này phải đúng với `m = Some(x)` và `m = None`.

Ví dụ một implementation `flatMap` **luôn trả `None`**, dù callback trả `Some`, sẽ thất bại ở `Some(x)`.

**Không nhầm right identity với cùng tham chiếu**. Hai object `Some(5)` khác identity vẫn có thể tương đương về giá trị.

## 13. Monad — Associativity

\[
(m \mathbin{>>=} f) \mathbin{>>=} g
\simeq
m \mathbin{>>=} (\lambda x . f(x) \mathbin{>>=} g)
\]

Java:

```java
Function<Integer, Maybe<Integer>> f =
    n -> n > 0
        ? Maybe.pure(n + 1)
        : Maybe.none();

Function<Integer, Maybe<Integer>> g =
    n -> n % 2 == 0
        ? Maybe.pure(n * 3)
        : Maybe.none();

Maybe<Integer> lhs =
    m.flatMap(f).flatMap(g);

Maybe<Integer> rhs =
    m.flatMap(n -> f.apply(n).flatMap(g));

assertEquivalent(lhs, rhs);
```

Cần thử:

- `m = None`.
- `m = Some` nhưng `f` trả `None`.
- `f` trả `Some` nhưng `g` trả `None`.
- Cả `f` lẫn `g` trả `Some`.

**Không phải** luật hoán đổi thứ tự `f` và `g`. Tính kết hợp nói về **cách nhóm phép nối**, còn thứ tự `f` rồi `g` được giữ nguyên.

## 14. Coherence: các thao tác phải nhất quán với nhau

Một kiểu tự xây có thể cài `map`, `ap`, `flatMap` mỗi phương thức theo một cách riêng, và từng nhóm luật có thể được kiểm tra nhưng vẫn có nguy cơ **không đồng nhất về ngữ nghĩa giữa các API**.

Với một Monad chuẩn, thường kỳ vọng:

\[
m.map(f)
\simeq
m.flatMap(x \to pure(f(x)))
\]

Với Applicative và Functor tương thích:

\[
m.map(f)
\simeq
pure(f) <*> m
\]

Khi `ap` được dẫn xuất từ `flatMap`:

\[
u <*> v
\simeq
u.flatMap(f \to v.map(f))
\]

Trong Java:

```java
Maybe<Integer> mapped = m.map(f);

Maybe<Integer> viaBind =
    m.flatMap(x -> Maybe.pure(f.apply(x)));

Maybe<Integer> viaAp =
    Maybe.ap(Maybe.pure(f), m);

assertEquivalent(mapped, viaBind);
assertEquivalent(mapped, viaAp);
```

Còn với hàm được bọc:

```java
Maybe<Function<Integer,Integer>> u = ...;
Maybe<Integer> v = ...;

Maybe<Integer> directAp =
    Maybe.ap(u, v);

Maybe<Integer> viaFlatMap =
    u.flatMap(f -> v.map(f));

assertEquivalent(directAp, viaFlatMap);
```

**Quan trọng:** coherence là một **kiểm tra tính tương thích của các instance**. Không phải mọi kiểu được gọi là Functor đều cần có Monad; không bắt một Functor độc lập phải cài các API không có trong thiết kế.

## 15. Những giả định để lời phát biểu luật có ý nghĩa

Khi kiểm thử luật, phải nêu rõ **miền** mà kiểu và callback hoạt động:

- **Không null:** Nếu `pure` cấm `null`, chỉ sinh giá trị và hàm tuân hợp đồng ấy.
- **Callback thuần:** Không đọc clock, random, biến toàn cục mutable hoặc ghi I/O.
- **Callback được định nghĩa trên các đầu vào được sinh:** Không tùy tiện ném exception ở miền được coi là hợp lệ.
- **Equality theo giá trị:** Không dùng `==` để đánh giá hai object kết quả.
- **Cấu trúc ngữ cảnh được xét đầy đủ:** `None`, `Some`, nhiều nhánh, lỗi, logs, trạng thái hoặc phần tử lồng nếu kiểu có.
- **Không thay đổi đối tượng trong khi kiểm thử:** Dữ liệu mutable có thể làm cùng biểu thức cho kết quả khác do timing.
- **Phân biệt luật với chính sách quan sát side effect:** Nếu callback có I/O, sự khác nhau về thứ tự/số lần gọi có thể quan trọng, nhưng các luật FP thường được phát biểu trên **hàm thuần**.

Một sai lầm thường gặp là dùng một hàm `f` trả `null`, khiến `map(f)` tự chuyển thành `None` trong khi `map(f.andThen(g))` có thể nhận lại giá trị từ `g(null)`. Đối với kiểu tự xây **cấm null**, đây là **đầu vào không thuộc miền thử luật**, chứ không phải cơ sở để tự ý nới lỏng hợp đồng kiểu.

Ở phần sau, `Maybe.pure` **từ chối `null`**, `map` từ chối kết quả `null`, `flatMap` yêu cầu callback trả một `Maybe` **khác null**. Điều đó giúp miền được kiểm thử rõ ràng và tránh trộn lẫn nhiều chính sách thiếu giá trị.

## 16. Bảng tổng hợp chín quy luật cốt lõi

| Nhóm | Luật | Diễn giải ngắn |
| --- | --- | --- |
| Functor | Identity | `map(id, m) ≃ m` |
| Functor | Composition | `map(g, map(f,m)) ≃ map(g∘f, m)` |
| Applicative | Identity | `pure(id) <*> v ≃ v` |
| Applicative | Homomorphism | `pure(f) <*> pure(x) ≃ pure(f(x))` |
| Applicative | Interchange | `u <*> pure(y) ≃ pure(f -> f(y)) <*> u` |
| Applicative | Composition | `pure(compose) <*> u <*> v <*> w ≃ u <*> (v <*> w)` |
| Monad | Left identity | `pure(a).flatMap(f) ≃ f(a)` |
| Monad | Right identity | `m.flatMap(pure) ≃ m` |
| Monad | Associativity | `m.flatMap(f).flatMap(g) ≃ m.flatMap(x -> f(x).flatMap(g))` |

Khi chuyển sang Java, phải thống nhất **hướng áp dụng** của `ap`: bài này dùng **hàm trong ngữ cảnh ở tham số thứ nhất**, giá trị trong ngữ cảnh ở tham số thứ hai. Có thư viện dùng tên khác như `apply`, `ap`, hoặc đặt tham số ngược; khi ấy đổi ký hiệu cho phù hợp, **không đổi bản chất luật**.

## 17. Thiết kế kiểu `Maybe<T>` tự xây dựng trong Java 8

Ta chọn mô hình có hai trạng thái:

```text
Maybe<T>
   ├── None
   └── Some(T), trong đó T != null
```

Kiểu tự xây có bốn phép quan trọng:

```java
static <T> Maybe<T> pure(T value);
<R> Maybe<R> map(Function<? super T, ? extends R> f);
static <A, B> Maybe<B> ap(
    Maybe<Function<A,B>> function,
    Maybe<A> argument
);
<R> Maybe<R> flatMap(
    Function<? super T, ? extends Maybe<R>> f
);
```

**Lưu ý:** đây là một API minh họa, không phải thay thế đầy đủ cho `java.util.Optional`. Ta cố ý không cung cấp kiểu HKT `F<T>`, vì Java 8 không có cú pháp HKT native. Nếu phải kiểm thử một kiểu `Writer<T>`, `Result<T,E>` hoặc `State<S,T>`, hãy chuyển luật theo ngữ nghĩa từng kiểu thay vì tự tạo lớp nền phức tạp chỉ để có tên “Monad”.

### Vì sao bắt đầu với `Maybe`?

Với kiểu hai nhánh `None`/`Some`, ta có thể kiểm tra trực tiếp:

- Mapper **không chạy** khi không có giá trị.
- `map` giữ ngữ cảnh khi có giá trị.
- `ap` phải xử lý cả **hàm vắng mặt** lẫn **đối số vắng mặt**.
- `flatMap` phải nối những phép tính có thể trả `None`.
- `pure`, `map`, `ap` và `flatMap` đều có thể **so sánh kết quả bằng một `equals` có chủ đích**.

`Maybe` đủ đơn giản để quan sát tất cả luật, nhưng vẫn có nhánh thất bại cần xem xét.

## 18. Chương trình Java 8 hoàn chỉnh: triển khai và kiểm thử chín luật

Lưu đoạn sau vào `MaybeLawDemo.java` rồi biên dịch/chạy bằng Java 8+:

```text
javac MaybeLawDemo.java
java MaybeLawDemo
```

Chương trình **không phụ thuộc JUnit hay thư viện FP bên ngoài**. Nó cài `Maybe<T>`, kiểm tra chín luật trên một ma trận các giá trị/hàm thuần và kiểm tra coherence giữa các phép toán.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class MaybeLawDemo {

    // Một kiểu zero-or-one tự xây dựng. Some(null) bị cấm.
    static final class Maybe<T> {
        private final boolean present;
        private final T value;

        private Maybe(boolean present, T value) {
            this.present = present;
            this.value = value;
        }

        static <T> Maybe<T> pure(T value) {
            return new Maybe<>(
                true,
                Objects.requireNonNull(value, "Some(null) is invalid")
            );
        }

        static <T> Maybe<T> none() {
            return new Maybe<>(false, null);
        }

        <R> Maybe<R> map(
            Function<? super T, ? extends R> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return present
                ? Maybe.pure(f.apply(value))
                : Maybe.none();
        }

        <R> Maybe<R> flatMap(
            Function<? super T, ? extends Maybe<R>> f
        ) {
            Objects.requireNonNull(f, "binder");
            return present
                ? Objects.requireNonNull(
                    f.apply(value), "binder returned null"
                )
                : Maybe.none();
        }

        static <A, B> Maybe<B> ap(
            Maybe<Function<A, B>> mf,
            Maybe<A> ma
        ) {
            Objects.requireNonNull(mf, "function context");
            Objects.requireNonNull(ma, "argument context");

            if (!mf.present || !ma.present) {
                return Maybe.none();
            }
            return Maybe.pure(
                mf.value.apply(ma.value)
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Maybe)) return false;

            Maybe<?> other = (Maybe<?>) obj;
            return present == other.present
                && (!present || Objects.equals(value, other.value));
        }

        @Override
        public int hashCode() {
            return present
                ? 31 + Objects.hashCode(value)
                : 0;
        }

        @Override
        public String toString() {
            return present
                ? "Some(" + value + ")"
                : "None";
        }
    }

    // Dùng đối chiếu giá trị, không dùng == trên object.
    private static int checks = 0;

    static void law(
        String name,
        Object left,
        Object right
    ) {
        if (!Objects.equals(left, right)) {
            throw new AssertionError(
                name
                    + " FAILED"
                    + "\nleft : " + left
                    + "\nright: " + right
            );
        }
        checks++;
    }

    // Curried composition:
    // (B -> C) -> (A -> B) -> (A -> C)
    // Ở đây chọn A = B = C = Integer cho dễ kiểm thử.
    static Function<
        Function<Integer, Integer>,
        Function<
            Function<Integer, Integer>,
            Function<Integer, Integer>
        >
    > composeInts() {
        return f -> g -> x -> f.apply(g.apply(x));
    }

    static void functorLaws(
        List<Maybe<Integer>> values,
        List<Function<Integer, Integer>> functions
    ) {
        for (Maybe<Integer> m : values) {
            // F1. Identity.
            law(
                "Functor identity on " + m,
                m.map(Function.identity()),
                m
            );

            // F2. Composition.
            for (Function<Integer, Integer> f : functions) {
                for (Function<Integer, Integer> g : functions) {
                    law(
                        "Functor composition on " + m,
                        m.map(f).map(g),
                        m.map(f.andThen(g))
                    );
                }
            }
        }
    }

    static void applicativeLaws(
        List<Maybe<Integer>> values,
        List<Integer> raw,
        List<Function<Integer, Integer>> functions,
        List<Maybe<Function<Integer, Integer>>> wrappedFns
    ) {
        Function<Integer, Integer> id =
            Function.identity();

        // A1. Identity: pure(id) <*> v == v.
        for (Maybe<Integer> v : values) {
            law(
                "Applicative identity on " + v,
                Maybe.ap(Maybe.pure(id), v),
                v
            );
        }

        // A2. Homomorphism.
        for (int x : raw) {
            for (Function<Integer, Integer> f : functions) {
                law(
                    "Applicative homomorphism",
                    Maybe.ap(
                        Maybe.pure(f),
                        Maybe.pure(x)
                    ),
                    Maybe.pure(f.apply(x))
                );
            }
        }

        // A3. Interchange.
        for (
            Maybe<Function<Integer, Integer>> u :
            wrappedFns
        ) {
            for (int y : raw) {
                Function<Function<Integer, Integer>, Integer>
                    applyToY = f -> f.apply(y);

                law(
                    "Applicative interchange",
                    Maybe.ap(u, Maybe.pure(y)),
                    Maybe.ap(
                        Maybe.pure(applyToY),
                        u
                    )
                );
            }
        }

        // A4. Composition.
        Maybe<Function<
            Function<Integer, Integer>,
            Function<
                Function<Integer, Integer>,
                Function<Integer, Integer>
            >
        >> liftedCompose = Maybe.pure(composeInts());

        for (
            Maybe<Function<Integer, Integer>> u :
            wrappedFns
        ) {
            for (
                Maybe<Function<Integer, Integer>> v :
                wrappedFns
            ) {
                for (Maybe<Integer> w : values) {
                    Maybe<
                        Function<
                            Function<Integer, Integer>,
                            Function<Integer, Integer>
                        >
                    > first = Maybe.ap(liftedCompose, u);

                    Maybe<Function<Integer, Integer>>
                        second = Maybe.ap(first, v);

                    Maybe<Integer> lhs = Maybe.ap(second, w);
                    Maybe<Integer> rhs =
                        Maybe.ap(u, Maybe.ap(v, w));

                    law(
                        "Applicative composition",
                        lhs,
                        rhs
                    );
                }
            }
        }
    }

    static void monadLaws(
        List<Maybe<Integer>> values,
        List<Integer> raw,
        List<Function<Integer, Maybe<Integer>>> binds
    ) {
        // M1. Left identity.
        for (int a : raw) {
            for (
                Function<Integer, Maybe<Integer>> f :
                binds
            ) {
                law(
                    "Monad left identity",
                    Maybe.pure(a).flatMap(f),
                    f.apply(a)
                );
            }
        }

        // M2. Right identity.
        for (Maybe<Integer> m : values) {
            law(
                "Monad right identity",
                m.flatMap(Maybe::pure),
                m
            );
        }

        // M3. Associativity.
        for (Maybe<Integer> m : values) {
            for (
                Function<Integer, Maybe<Integer>> f :
                binds
            ) {
                for (
                    Function<Integer, Maybe<Integer>> g :
                    binds
                ) {
                    law(
                        "Monad associativity",
                        m.flatMap(f).flatMap(g),
                        m.flatMap(x ->
                            f.apply(x).flatMap(g)
                        )
                    );
                }
            }
        }
    }

    static void coherenceLaws(
        List<Maybe<Integer>> values,
        List<Function<Integer, Integer>> functions,
        List<Maybe<Function<Integer, Integer>>> wrappedFns
    ) {
        for (Maybe<Integer> m : values) {
            for (Function<Integer, Integer> f : functions) {
                Maybe<Integer> mapped = m.map(f);

                law(
                    "map vs flatMap/pure",
                    mapped,
                    m.flatMap(x ->
                        Maybe.pure(f.apply(x))
                    )
                );

                law(
                    "map vs pure/ap",
                    mapped,
                    Maybe.ap(Maybe.pure(f), m)
                );
            }
        }

        for (
            Maybe<Function<Integer, Integer>> mf :
            wrappedFns
        ) {
            for (Maybe<Integer> ma : values) {
                law(
                    "ap vs flatMap/map",
                    Maybe.ap(mf, ma),
                    mf.flatMap(f -> ma.map(f))
                );
            }
        }
    }

    static void emptyDoesNotRunCallbacks() {
        final int[] calls = {0};

        Maybe.<Integer>none().map(x -> {
            calls[0]++;
            return x + 1;
        });

        Maybe.<Integer>none().flatMap(x -> {
            calls[0]++;
            return Maybe.pure(x + 1);
        });

        if (calls[0] != 0) {
            throw new AssertionError(
                "None unexpectedly executed a callback"
            );
        }
        checks++;
    }

    public static void main(String[] args) {
        List<Integer> raw =
            Arrays.asList(-5, -1, 0, 1, 2, 5);

        List<Maybe<Integer>> values = Arrays.asList(
            Maybe.<Integer>none(),
            Maybe.pure(-5),
            Maybe.pure(0),
            Maybe.pure(1),
            Maybe.pure(2),
            Maybe.pure(5)
        );

        Function<Integer, Integer> addTwo = x -> x + 2;
        Function<Integer, Integer> triple = x -> x * 3;
        Function<Integer, Integer> square = x -> x * x;

        List<Function<Integer, Integer>> functions =
            Arrays.asList(addTwo, triple, square);

        List<Maybe<Function<Integer, Integer>>> wrappedFns =
            Arrays.asList(
                Maybe.<Function<Integer, Integer>>none(),
                Maybe.pure(addTwo),
                Maybe.pure(triple),
                Maybe.pure(square)
            );

        List<Function<Integer, Maybe<Integer>>> binds =
            Arrays.asList(
                x -> Maybe.pure(x + 1),
                x -> x % 2 == 0
                    ? Maybe.pure(x / 2)
                    : Maybe.none(),
                x -> x > 0
                    ? Maybe.pure(x * 2)
                    : Maybe.none(),
                x -> Maybe.<Integer>none()
            );

        functorLaws(values, functions);
        applicativeLaws(
            values, raw, functions, wrappedFns
        );
        monadLaws(values, raw, binds);
        coherenceLaws(values, functions, wrappedFns);
        emptyDoesNotRunCallbacks();

        System.out.println(
            "PASS " + checks + " law/coherence checks"
        );
    }
}
```

### Tại sao kiểm tra được nhiều trường hợp?

Chương trình thử:

- `None` và nhiều `Some`, kể cả số âm, `0`, số dương.
- Hàm đồng nhất và ba hàm thuần để kiểm tra composition.
- Hàm applicative trong trạng thái **rỗng** hoặc **có giá trị**.
- Hàm monad trả `Some` hoặc `None` tùy dữ liệu.
- Các tổ hợp `f`, `g`, `m` khác nhau cho associativity.
- Coherence giữa `map`, `ap` và `flatMap`.

Test harness dùng biến `checks` và một `int[]` đếm callback **ở ngoài** implementation của `Maybe`. Đây là trạng thái cục bộ của quá trình kiểm thử tuần tự, **không biến `Maybe` thành một kiểu có hiệu ứng**. Trong chính các luật, ta chỉ dùng callback thuần.

**Đừng nhầm ví dụ chạy được với chứng minh tổng quát.** Chương trình kiểm tra **một tập hữu hạn** các giá trị và hàm. Nó rất hữu ích để tìm lỗi implementation, nhưng không chứng minh luật với mọi `T` và mọi hàm hợp lệ.

## 19. Một ma trận kiểm thử tốt gồm những gì?

Với kiểu `Maybe`, ba nhóm dữ liệu đầu vào đặc biệt quan trọng.

### 19.1. Trạng thái của ngữ cảnh

| Ngữ cảnh | Mục đích |
| --- | --- |
| `None` | Bắt lỗi đánh giá callback khi vắng dữ liệu |
| `Some(0)` | Bắt những logic nhầm số `0` với absent |
| `Some(-1)` | Nhánh lọc hoặc hàm điều kiện |
| `Some(1)` | Trường hợp nhỏ, dễ suy luận |
| `Some(max hợp lệ)` | Điều kiện biên của miền số |
| `Some(value object)` | Kiểm tra equality và bất biến |

### 19.2. Hàm thuần được dùng

| Hàm | Tác dụng trong test |
| --- | --- |
| `identity` | Kiểm tra giữ nguyên ngữ cảnh |
| `x -> x + 1` | Thay đổi giá trị đơn giản |
| `x -> x * 3` | Kiểm tra composition |
| `x -> -x` | Thay dấu |
| `x -> x % 2 == 0 ? Some(x/2) : None` | Kiểm tra đường ngừng tính |
| `x -> None` | Kiểm tra phép bind trả vắng mặt |
| `x -> Some(x)` | Kiểm tra right identity |
| `x -> Some(x + 1)` | Kiểm tra kết quả có giá trị |

### 19.3. Phối hợp trạng thái

Một số trường hợp đặc biệt:

```text
Some -> map -> Some
None -> map -> None
Some -> flatMap -> Some
Some -> flatMap -> None
None -> flatMap -> None

Some(function) <*> Some(value) -> Some(result)
None           <*> Some(value) -> None
Some(function) <*> None        -> None
None           <*> None        -> None
```

Chỉ thử `Some` với một hàm `x -> x + 1` sẽ **bỏ qua phần lớn rủi ro** của ngữ cảnh có khả năng vắng mặt.

## 20. Vì sao không so sánh hai `Function` bằng `equals`?

Một lỗi kiểm thử:

```java
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x + 1;

// Không được suy ra f.equals(g) là true.
```

Hai lambda **có thể cho cùng đầu ra cho mọi `Integer`** nhưng là hai object khác nhau; interface `Function` không có hợp đồng **so sánh tương đương hàm theo nghĩa toán học**.

Trong luật Applicative Composition, các phép trung gian có thể trả **`Maybe<Function<...>>`**. Không nên so sánh các hàm trung gian ấy với `equals` để khẳng định luật.

Giải pháp trong chương trình đầy đủ:

```java
Maybe<Function<Integer, Integer>> step =
    Maybe.ap(liftedSomething, wrappedFunction);

// Áp dụng hàm thêm lần nữa lên một số đầu vào,
// rồi so kết quả cuối cùng có thể quan sát:
Maybe<Integer> observed =
    Maybe.ap(step, Maybe.pure(5));
```

`liftedSomething` và `wrappedFunction` là những giá trị giả định có kiểu tương ứng.

### Extensional equality

Hai hàm được coi tương đương về **hành vi** nếu chúng cho cùng kết quả trên mọi đầu vào hợp lệ. Trong kiểm thử hữu hạn, có thể **thử trên một tập đầu vào đại diện**, nhưng không được kết luận chắc chắn rằng chúng bằng nhau trên vô hạn đầu vào.

Với kiểu `State<S,A>`, nguyên tắc tương tự: chạy cả hai phép tính trên các state đại diện rồi so **cặp `(value, newState)`**, không so hai object function.

## 21. `equals` của kiểu tự xây chính là một phần hợp đồng kiểm thử

Một implementation có thể luôn tạo object mới:

```java
Maybe<Integer> a = Maybe.pure(5);
Maybe<Integer> b = Maybe.pure(5);
```

Nếu `a == b` là `false`, điều đó **không chứng minh** luật thất bại.

Trong chương trình mẫu, `equals` xét:

- Cùng trạng thái `present` hay không.
- Nếu có giá trị, so nội dung bằng `Objects.equals`.
- Nếu cùng `None`, coi tương đương.
- `hashCode` nhất quán với `equals`.

Tuy nhiên, nếu `Some` chứa object có `equals` dựa **identity** mặc dù nghiệp vụ quan tâm nội dung, kiểm thử luật có thể báo sai. Ngược lại, nếu `equals` cố tình **bỏ qua một trường quan trọng** (ví dụ log ghi nhận, tổng tiền), luật có thể **qua mặt test** dù hai kết quả không thật sự tương đương về quan sát.

**Cần quyết định trước “cái gì là quan sát được” của abstraction**, sau đó xây phép so sánh phù hợp cho test. Với `Writer<T>`, không thể chỉ so `T` mà bỏ qua log. Với `State`, không thể chỉ so giá trị `A` mà bỏ qua state mới.

## 22. Property-based testing: sinh dữ liệu để tìm phản ví dụ

Kiểm thử quy luật rất phù hợp với **property-based testing**: thay vì chỉ chọn `None`, `Some(1)` và `Some(5)`, bộ kiểm thử sinh nhiều trường hợp và báo **mẫu phản ví dụ** khi một luật không đúng.

Mẫu ý tưởng:

```text
forAll(maybeValues, pureFunctions)
    assert m.map(identity) ≃ m
    assert m.map(f).map(g) ≃ m.map(f.andThen(g))
```

Với Java, có thể sử dụng các thư viện như jqwik hoặc QuickTheories nếu dự án cho phép phụ thuộc bên ngoài. **Không cần một thư viện cụ thể để hiểu tư duy này**: bản thân việc lặp qua nhiều dữ liệu sinh bằng một seed cố định cũng hữu ích.

Ví dụ **kiểm thử sinh đầu vào bằng Java 8 thuần**:

```java
import java.util.Random;
import java.util.function.Function;

Random random = new Random(20261207L);
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

for (int i = 0; i < 10_000; i++) {
    Maybe<Integer> m = random.nextBoolean()
        ? Maybe.none()
        : Maybe.pure(random.nextInt(2001) - 1000);

    Maybe<Integer> lhs =
        m.map(f).map(g);

    Maybe<Integer> rhs =
        m.map(f.andThen(g));

    if (!lhs.equals(rhs)) {
        throw new AssertionError(
            "Functor composition failed for " + m
        );
    }
}
```

Snippet này giả định `Maybe<T>` từ chương trình đầy đủ và được đặt trong phạm vi truy cập phù hợp.

**Tại sao seed cố định?** Để khi thấy lỗi có thể chạy lại đúng chuỗi dữ liệu đã sinh. Trong property-based framework thật, nên lưu/hiển thị seed hoặc case phản ví dụ để tái lập.

### Đừng chỉ sinh số ngẫu nhiên đồng đều

Rất nhiều lỗi chỉ xảy ra với:

- `None`.
- Giá trị `0` hoặc `1`.
- Giá trị âm.
- Số lớn gần giới hạn miền.
- Chuỗi rỗng hoặc chuỗi Unicode.
- Danh sách rỗng hoặc có một phần tử.
- Hàm trả `None` có điều kiện.
- Log hoặc context có cấu trúc lớn.

Vì vậy, hãy kết hợp **generator** và **trường hợp biên được chọn có chủ đích**.

## 23. Shrinking: tìm phản ví dụ nhỏ nhất có ích

Nếu một luật thất bại với một case lớn:

```text
Some(982381) cùng f, g phức tạp
```

Ta muốn rút gọn xuống một case dễ hiểu hơn, chẳng hạn:

```text
Some(0) cùng một f, g đơn giản
```

Quy trình **shrinking** thử giảm độ phức tạp của dữ liệu trong khi vẫn giữ lỗi:

1. Giá trị số tiến dần về `0`, `1`, `-1`.
2. Danh sách giảm độ dài hoặc số phần tử khác nhau.
3. `Some(x)` thử rút gọn thành `None` nếu vẫn có lỗi.
4. Chuỗi giảm độ dài.
5. Hàm kiểm thử được chọn từ tập hàm nhỏ có tên rõ.

Một property-testing framework có thể hỗ trợ shrinking tự động theo kiểu dữ liệu/generator. Với kiểu custom, bạn có thể cần định nghĩa cách rút gọn phù hợp.

**Giới hạn:** shrink phải giữ **invariant của dữ liệu hợp lệ**. Nếu kiểu `NonEmptyList<T>` không cho danh sách rỗng, việc shrink về `[]` rồi tuyên bố luật sai sẽ là phản ví dụ **nằm ngoài miền**.

## 24. Kiểm thử lỗi do mutation trong một ngữ cảnh “trông có vẻ bất biến”

Một kiểu `Box<List<T>>` có thể có field `final`, nhưng nếu List bên trong mutable thì các phương thức có thể có hành vi phụ thuộc lịch sử thay đổi.

Ví dụ:

```java
final class Box<T> {
    final T value;

    Box(T value) {
        this.value = value;
    }
}
```

`final` cố định tham chiếu, không làm `value` bất biến sâu.

Nếu test:

```java
List<Integer> shared = new ArrayList<>();
shared.add(1);

Box<List<Integer>> box = new Box<>(shared);

shared.add(2);
```

thì `box.value` cũng quan sát `[1,2]`.

Nếu một kiểu tự xây dùng `map`/`flatMap` mà **sửa object đầu vào**, hai vế của luật có thể tác động qua cùng dữ liệu, khiến một test **tình cờ qua** hoặc thất bại tùy **thứ tự chạy vế trái và vế phải**.

### Nguyên tắc khi kiểm thử kiểu có mutable state

- Dùng dữ liệu bất biến hoặc snapshot độc lập để kiểm thử luật giá trị.
- Không chạy `lhs` rồi dùng **cùng object mutable đã bị thay đổi** để tính `rhs`.
- Nếu mutation là một phần ngữ nghĩa kiểu (như `State`), hãy đưa trạng thái vào **kết quả quan sát** và tạo đầu vào giống nhau cho cả hai vế.
- Tránh callback có mutation ngoài để “chứng minh” luật FP trên các hàm được giả định thuần.

**Không có nghĩa tất cả implementation phải không có mutable internal accumulator**. Một mutation hoàn toàn cục bộ và không lộ ra ngoài có thể là chi tiết triển khai hợp lệ, nếu các luật quan sát được vẫn đúng.

## 25. Tạo một implementation cố ý sai để kiểm tra bộ kiểm thử

Một cách đánh giá test suite là đưa vào một lỗi có chủ đích và xem liệu test có bắt được không.

Giả sử `BrokenMaybe` viết:

```java
<R> BrokenMaybe<R> map(Function<T, R> f) {
    // SAI: luôn làm mất giá trị, dù đang là Some.
    return BrokenMaybe.none();
}
```

Với `Some(5)`:

```text
Some(5).map(identity) = None
Some(5)               = Some(5)
```

**Functor identity thất bại**. Vì vậy kiểm thử ví dụ thông thường có thể không phát hiện nếu trước đó chỉ test nhánh `None`, nhưng test luật với `Some` sẽ báo ngay.

Một lỗi khác:

```java
<R> Maybe<R> flatMap(
    Function<? super T, ? extends Maybe<R>> f
) {
    // SAI: không dùng callback, luôn trả None.
    return Maybe.none();
}
```

Với `m = Some(3)`:

```text
m.flatMap(pure) = None
m               = Some(3)
```

**Monad right identity thất bại**.

### Một lỗi tinh vi hơn: luật riêng đúng nhưng API không coherent

Giả sử `map` và `flatMap` có ngữ nghĩa đúng, nhưng `ap` được cài sai kiểu:

```java
// Giả mã minh họa: bỏ qua ma rồi luôn trả None.
static <A, B> Maybe<B> badAp(
    Maybe<Function<A, B>> mf,
    Maybe<A> ma
) {
    return Maybe.none();
}
```

Lúc đó **Applicative identity** thất bại với `Some`, và coherence `pure(f) <*> m ≃ m.map(f)` cũng thất bại.

Nếu implementation sai ở **trường hợp hiếm** (ví dụ chỉ khi `m = None`, hoặc khi `flatMap(f)` trả `None`), bộ kiểm thử cần sinh được nhánh ấy; việc thêm nhiều số ngẫu nhiên vào `Some` không giúp ích bằng việc **bao phủ cấu trúc ngữ cảnh**.

## 26. Kiểu thứ hai: `Writer<T>` có giá trị và log

`Maybe` có hai trạng thái, dễ so sánh kết quả. Với `Writer<T>`, ngữ cảnh không phải “có/không có” mà là **một giá trị đi kèm thông tin log**.

Mô hình:

```text
Writer<T> = (T, Log)
```

`pure(a)` đưa `a` vào ngữ cảnh với **log rỗng**.

`flatMap` phải nối log của bước trước và bước sau. Chọn log là một `List<String>`:

```text
Writer(a, ["source"])
    .flatMap(a -> Writer(b, ["f"]))
    .flatMap(b -> Writer(c, ["g"]))

=> Writer(c, ["source", "f", "g"])
```

Tại sao phải kiểm tra log? Nếu chỉ kiểm tra giá trị cuối `c`, một implementation **đánh mất thông tin “source”** vẫn có thể qua bài test, dù đây là một lỗi nghiêm trọng đối với ngữ nghĩa của Writer.

### Một implementation Java 8 có thể chạy

Lưu vào `WriterLawDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class WriterLawDemo {
    static final class Writer<T> {
        final T value;
        final List<String> log;

        private Writer(T value, List<String> entries) {
            this.value = Objects.requireNonNull(value);
            this.log = Collections.unmodifiableList(
                new ArrayList<>(entries)
            );
        }

        static <T> Writer<T> pure(T value) {
            return new Writer<>(
                value,
                Collections.<String>emptyList()
            );
        }

        static <T> Writer<T> noted(
            T value,
            String note
        ) {
            return new Writer<>(
                value,
                Collections.singletonList(note)
            );
        }

        <R> Writer<R> map(
            Function<? super T, ? extends R> f
        ) {
            return new Writer<>(
                f.apply(value),
                log
            );
        }

        <R> Writer<R> flatMap(
            Function<? super T, ? extends Writer<R>> f
        ) {
            Writer<R> next = Objects.requireNonNull(
                f.apply(value)
            );

            List<String> combined =
                new ArrayList<>(log);
            combined.addAll(next.log);

            return new Writer<>(next.value, combined);
        }

        static <A, B> Writer<B> ap(
            Writer<Function<A, B>> wf,
            Writer<A> wa
        ) {
            List<String> combined =
                new ArrayList<>(wf.log);
            combined.addAll(wa.log);

            return new Writer<>(
                wf.value.apply(wa.value),
                combined
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Writer)) return false;

            Writer<?> other = (Writer<?>) obj;
            return Objects.equals(value, other.value)
                && Objects.equals(log, other.log);
        }

        @Override
        public int hashCode() {
            return Objects.hash(value, log);
        }

        @Override
        public String toString() {
            return "Writer(" + value + ", " + log + ")";
        }
    }

    static void same(
        Writer<?> left,
        Writer<?> right,
        String lawName
    ) {
        if (!left.equals(right)) {
            throw new AssertionError(
                lawName + "\n" + left + "\n" + right
            );
        }
    }

    public static void main(String[] args) {
        Writer<Integer> m = Writer.noted(
            2, "source"
        );

        Function<Integer, Writer<Integer>> f =
            x -> Writer.noted(x + 1, "f");

        Function<Integer, Writer<Integer>> g =
            x -> Writer.noted(x * 2, "g");

        same(
            Writer.pure(2).flatMap(f),
            f.apply(2),
            "Monad left identity"
        );

        same(
            m.flatMap(Writer::pure),
            m,
            "Monad right identity"
        );

        same(
            m.flatMap(f).flatMap(g),
            m.flatMap(x -> f.apply(x).flatMap(g)),
            "Monad associativity"
        );

        Function<Integer, Integer> addOne = x -> x + 1;

        same(
            m.map(Function.identity()),
            m,
            "Functor identity"
        );

        same(
            m.map(addOne).map(x -> x * 2),
            m.map(addOne.andThen(x -> x * 2)),
            "Functor composition"
        );

        Writer<Function<Integer, Integer>> wrappedFunction =
            Writer.noted(
                (Function<Integer, Integer>) (x -> x + 3),
                "function"
            );

        Writer<Integer> argument =
            Writer.noted(5, "argument");

        same(
            Writer.ap(wrappedFunction, argument),
            wrappedFunction.flatMap(h ->
                argument.map(h)
            ),
            "Applicative / Monad coherence"
        );

        Writer<Integer> observed =
            m.flatMap(f).flatMap(g);

        if (!observed.log.equals(
                Arrays.asList("source", "f", "g")
            )) {
            throw new AssertionError("Lost or reordered logs");
        }

        System.out.println("PASS Writer example");
    }
}
```

Đây là một **bộ test mẫu**, chưa phải toàn bộ chín luật cho Writer. Muốn xác nhận instance Writer là Applicative đúng, cần bổ sung bốn luật Applicative cho cả giá trị và log, tương tự bộ test `Maybe`.

### Những ràng buộc giúp `Writer` có luật

- Log rỗng là **identity** của phép nối.
- Phép nối danh sách `A ++ B` có **tính kết hợp**.
- Thứ tự nối log nhất quán với chiều áp dụng hàm.
- `map` **giữ nguyên log**.
- `flatMap` **nối log** của bước trước với log bước sau.
- `ap` nối **log của ngữ cảnh hàm trước**, rồi log của ngữ cảnh đối số trong định nghĩa ở đây.
- Equality quan sát **cả giá trị lẫn log**.

Đặc biệt, nếu `flatMap` **vứt log của `m`**, luật right identity thất bại:

```text
m = Writer(2, ["source"])

m.flatMap(pure) = Writer(2, [])
m               = Writer(2, ["source"])
```

Một kiểm thử chỉ so `value == 2` sẽ **bỏ lọt lỗi**.

## 27. Tại sao phép gộp ngữ cảnh cần có tính kết hợp?

Với Writer, có thể xem phần log như một **Monoid**:

```text
identity: []
combine : ++ (nối danh sách)
```

Các luật:

\[
[] ++ x = x = x ++ []
\]

\[
(x ++ y) ++ z = x ++ (y ++ z)
\]

Đây chính là lý do luật Monad associativity có cơ hội đúng cho Writer: bất kể nhóm các bước theo trái hay phải, **log cuối cùng giống nhau về nội dung và thứ tự**.

Nếu kiểu tự xây dùng một cách gộp **không kết hợp**, ví dụ phép trừ trên bộ đếm log:

```text
combine(a, b) = a - b
```

thì:

```text
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Việc nhóm phép tính có thể đổi kết quả; đó là dấu hiệu cần sửa **đại số nền của ngữ cảnh**, không chỉ chỉnh một assertion.

### Một kiểm thử Writer cần bao phủ log

| Dữ liệu log | Điều cần kiểm tra |
| --- | --- |
| `[]` | Identity |
| `["a"]` | Một sự kiện |
| `["a","b"]` | Thứ tự phần tử |
| `["a","a"]` | Giữ phần tử trùng nếu log có ngữ nghĩa chuỗi |
| Log ở bước `f`, `g` | Associativity và giữ thứ tự hợp thành |
| Log của ngữ cảnh hàm và đối số | Applicative composition/coherence |
| Các phần log không giao nhau | Không làm rơi/nhân đôi dữ liệu |

Nếu dùng log là `Set<String>` hoặc chuỗi nối không có dấu phân tách, **ngữ nghĩa quan sát khác**. Không thể lấy luật của phép nối danh sách mà tự áp cho một cấu trúc không có cùng contract.

## 28. Applicative tích lũy lỗi và Monad dừng sớm: không tự trộn hai chính sách

Một loại `Validation<T>` có thể chứa:

```text
Valid(T)
Invalid(List<ValidationIssue>)
```

Có hai cách xử lý nhiều phép kiểm tra:

**Applicative accumulation:** nếu kiểm tra tên và email đều lỗi, ta có thể muốn **tích lũy cả hai lỗi**.

```text
validateName  = Invalid(["NAME_REQUIRED"])
validateEmail = Invalid(["EMAIL_INVALID"])

map2(validateName, validateEmail, combine)
    = Invalid(["NAME_REQUIRED", "EMAIL_INVALID"])
```

**Monad short-circuit:** phép tính `flatMap` thông thường có thể **dừng tại lỗi đầu**:

```text
validateName.flatMap(name -> validateEmail.map(...))
    = Invalid(["NAME_REQUIRED"])
```

Đây là hai chính sách khác nhau về thông tin lỗi.

Nếu tự định nghĩa `ap` để tích lũy lỗi **nhưng** `flatMap` dừng sớm, thì coherence:

```text
ap(u, v) ≃ u.flatMap(f -> v.map(f))
```

**có thể không đúng** khi `u` và `v` đều lỗi.

Điều đó **không có nghĩa mỗi thiết kế riêng đều vô ích**. Nó có nghĩa không nên tuyên bố một cặp API có **cùng instance Applicative–Monad tương thích** khi hai thao tác cố ý dùng **hai cách hợp thành khác nhau**. Nhiều thư viện FP phân biệt **Validation Applicative tích lũy lỗi** và **Result/Either Monad dừng sớm** bằng các kiểu hoặc instance có hợp đồng khác.

### Nên kiểm thử thế nào?

1. Nếu kiểu chỉ cung cấp Applicative tích lũy lỗi, kiểm thử **bốn luật Applicative** và ngữ nghĩa nối lỗi.
2. Nếu kiểu chỉ cung cấp Monad dừng sớm, kiểm thử **ba luật Monad** với đúng kiểu lỗi.
3. Nếu một kiểu tuyên bố cả hai instance **tương thích**, kiểm tra thêm coherence, kể cả khi cả hàm và giá trị đều là lỗi.
4. Phải so sánh **danh sách lỗi** theo ngữ nghĩa đã định: thứ tự có quan trọng không? có giữ lỗi trùng không?

Đây là một ví dụ cho thấy **luật có thể phát hiện xung đột thiết kế** chứ không chỉ lỗi triển khai một vòng lặp.

## 29. Kiểu `State<S,A>`: quan sát phải gồm cả giá trị và trạng thái mới

Một kiểu State theo FP có thể hiểu:

```text
State<S, A> = S -> (A, S)
```

Nó chứa **một phép tính nhận trạng thái ban đầu** và trả về:

1. Kết quả có kiểu `A`.
2. Trạng thái mới `S`.

Ví dụ một thao tác lấy số hiện tại rồi tăng:

```text
next(10) = (10, 11)
next(11) = (11, 12)
```

Nếu kiểm thử `State` chỉ bằng `equals` của hai lambda:

```java
state1.equals(state2)
```

thì kết quả thường không phản ánh **tương đương về hành vi**.

Cách kiểm thử:

```text
for each s in testStates:
    left  = lhs.run(s)
    right = rhs.run(s)

    assert left.value    == right.value
    assert left.newState == right.newState
```

Với mutable state, đảm bảo mỗi vế nhận **bản sao trạng thái đầu giống nhau**.

### Các trường hợp quan trọng

- Trạng thái đầu `0`, `1`, âm nếu miền cho phép.
- Chuỗi thao tác làm tăng/giảm state.
- Luật Monad left/right identity trên các state đại diện.
- Associativity trên cùng state đầu.
- Cả giá trị **và** state cuối giống nhau.

**Thông điệp:** phép so sánh luật phụ thuộc **semantics của kiểu**, không phải chỉ tên phương thức `map`/`flatMap`.

## 30. Tác dụng phụ trong callback có thể khiến việc diễn giải luật sai

Một callback có bộ đếm chung:

```java
AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x + 1;
};
```

Nó là một `Function`, nhưng **không thuần** theo nghĩa tác dụng phụ: số lần được gọi là trạng thái có thể quan sát.

Nếu kiểm tra:

```java
Maybe<Integer> left = m.map(f).map(g);
Maybe<Integer> right = m.map(f.andThen(g));
```

hai vế có thể **thay đổi `calls`** trong quá trình test, và việc chạy vế trái trước vế phải làm môi trường của vế phải khác đi.

Hãy phân biệt:

- **Luật đại số** thường xét callback thuần.
- **Hợp đồng callback** của kiểu có thể nêu thêm yêu cầu thực dụng, ví dụ “với Some, mapper được gọi đúng một lần”.
- **Kiểm thử số lần gọi** là một nhóm test khác với so sánh luật trên kết quả.
- **Không dùng tác dụng phụ quan sát** làm oracle chính cho Functor/Monad, trừ khi loại hiệu ứng đó **là một phần ngữ nghĩa được mô hình hóa** (như log trong Writer).

Một kiểu có thể cho **cùng kết quả giá trị** nhưng gọi mapper hai lần, gây chi phí hoặc I/O không mong muốn. Đó vẫn là một vấn đề thiết kế nghiêm trọng. Vì vậy ngoài law tests, hãy có **tests về short-circuit và số lần thực thi** theo contract cụ thể của thư viện.

### `None` không nên gọi callback

Ví dụ ở chương trình đầy đủ kiểm tra:

```java
Maybe.<Integer>none().map(x -> {
    calls[0]++;
    return x + 1;
});
```

Test này minh họa đặc tính **bỏ qua callback khi không có giá trị**, không phải một trong chín luật chuẩn. Nó vẫn rất cần để phát hiện lỗi vận hành mà một bộ law suite chỉ so kết quả cuối có thể bỏ qua.

## 31. `null`, exception và miền phép tính

Trong Java, một `Function<A,B>` có thể trả `null`, ném exception hoặc chạy vô hạn. Chữ ký generic **không bảo đảm tính toàn phần hay tính thuần**.

Nếu `Maybe.pure(null)` bị cấm, các luật cần được kiểm tra trên miền:

```text
Giá trị:
  a != null

Hàm f, g:
  không trả null khi có giá trị
  không ném exception trên những đầu vào được sinh
  không dựa vào mutable shared state
```

Một test bất thường:

```java
Function<String, String> f = s -> null;
Function<String, String> g =
    s -> s == null ? "fallback" : s;
```

Nếu implementation `map` chuyển kết quả null thành `None`, ta có thể nhận:

```text
Some("x").map(f).map(g) = None

Some("x").map(f.andThen(g)) = Some("fallback")
```

Đây là khác biệt **do chính sách xử lý `null`**. Với `Maybe` của bài này, `map(f)` **ném `NullPointerException`** vì `Some(null)` bị cấm; các callback trả null nằm ngoài miền luật đã phát biểu.

**Không cố “sửa test” bằng cách coi mọi exception đều tương đương.** Nếu một kiểu cam kết xử lý lỗi bằng `Result` hoặc `Try`, hãy xác định rõ khi nào exception được bắt, loại lỗi nào được lưu và equality của lỗi ra sao. Nếu kiểu không cam kết bắt exception, hãy để exception là **hợp đồng lỗi** tách khỏi chín luật trên miền hợp lệ.

### Lỗi nghiệp vụ khác với callback không hợp lệ

Một `Maybe.none()` từ `flatMap` có thể là **vắng mặt dự kiến**, được mô hình hóa bởi kiểu. Một callback ném `NullPointerException` vì bug không tự động là một giá trị `None` hợp lệ.

Giữ phân biệt này giúp bộ kiểm thử không khuyến khích implementation **nuốt mọi lỗi thành vắng mặt**.

## 32. Dùng framework unit test: ví dụ JUnit Jupiter

Khi dự án đã có JUnit Jupiter trong cấu hình test, có thể chuyển assertion thành các test độc lập. Ví dụ dưới đây giả sử đặt test ở **cùng package** với `MaybeLawDemo` ở phần 18 (các nested class trong ví dụ có phạm vi package-private).

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.function.Function;

class MaybeLawsTest {

    @Test
    void functorIdentityWithPresent() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.pure(7);

        assertEquals(
            m,
            m.map(Function.identity())
        );
    }

    @Test
    void functorIdentityWithNone() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.none();

        assertEquals(
            m,
            m.map(Function.identity())
        );
    }

    @Test
    void monadRightIdentity() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.pure(11);

        assertEquals(
            m,
            m.flatMap(MaybeLawDemo.Maybe::pure)
        );
    }
}
```

**Lưu ý:** đây là ba test minh họa cách chuyển assertion sang JUnit, **không thay thế toàn bộ test suite** chín luật. Muốn dùng property-based với JUnit, cần thêm thư viện/generator phù hợp và cấu hình build. Nội dung bài này không tự thay đổi build file hay tải dependency.

Có thể tổ chức test theo tên:

```text
FunctorLaws
  identity
  composition

ApplicativeLaws
  identity
  homomorphism
  interchange
  composition

MonadLaws
  leftIdentity
  rightIdentity
  associativity

Coherence
  mapViaFlatMap
  mapViaAp
  apViaFlatMap

OperationalContract
  noneSkipsCallbacks
  rejectsNull
  preservesContextMetadata
```

Mỗi test thất bại nên in **tên luật, input, hàm được chọn, vế trái, vế phải và seed** nếu dùng random generator.

## 33. Kiểm thử song song có làm kiểm chứng luật mạnh hơn không?

Không tự động. **Chín luật** chủ yếu mô tả cấu trúc phép tính, còn chạy song song liên quan đến thread safety, thứ tự, visibility và các điều kiện runtime.

Nếu kiểu tự xây lưu `List` mutable chung trong `flatMap`, một law suite chạy tuần tự có thể **không phát hiện race condition**. Ngược lại, một test parallel có thể thất bại do callback stateful, mặc dù implementation đúng với **miền hàm thuần** của luật.

Vì vậy cần **hai nhóm kiểm thử độc lập**:

- **Law tests:** giá trị và callback thuần, phép so sánh quan sát được, nhiều cách nhóm phép tính.
- **Concurrency tests:** kiểm tra thread-safety và hợp đồng đồng thời nếu kiểu tuyên bố hỗ trợ; dùng công cụ/thiết kế phù hợp để phát hiện data race, stress test và kiểm tra invariant.

Không nên coi việc chạy vài nghìn lần `parallelStream()` mà không thấy lỗi là chứng minh không có race. Nếu kiểu không cam kết thread-safe, không được dùng law tests để tuyên bố nó thread-safe.

### Tư duy FP hỗ trợ gì?

Sử dụng giá trị bất biến, hàm thuần và accumulator được cô lập thường **giảm nhu cầu chia sẻ mutable state**, nên giúp thiết kế dễ song song hơn. Nhưng những tính chất ấy cần được kiểm tra trên **toàn bộ dữ liệu và các hiệu ứng có liên quan**, không chỉ nhìn chữ ký `map`.

## 34. Kế hoạch kiểm thử một kiểu mới trước khi công bố API

Khi nhóm tự xây một kiểu có `map`, `ap` hoặc `flatMap`, hãy bắt đầu từ **mô hình ngữ nghĩa**, không bắt đầu từ việc sao chép tên phương thức của một thư viện.

### Bước 1 — Viết những trạng thái hợp lệ

Ví dụ:

```text
Maybe<T>:
  None | Some(non-null T)

Writer<T>:
  (T, ordered log)

Result<T,E>:
  Ok(T) | Err(E)

State<S,T>:
  S -> (T,S)
```

Nếu kiểu có thêm metadata, effect hoặc trạng thái, hãy **chỉ rõ những gì có thể quan sát** trong kết quả. Một `equals` chỉ xét phần dữ liệu thuận tiện có thể làm law suite vượt qua dù hợp đồng bị vi phạm.

### Bước 2 — Công bố tập thao tác

Không bắt kiểu nào cũng phải có cả ba abstraction:

```text
Functor:
  map

Applicative:
  pure, ap

Monad:
  pure, flatMap
```

Nếu kiểu tự cung cấp nhiều cách làm việc, hãy nêu **mối liên hệ được cam kết**. Nếu `ap` tích lũy mọi lỗi nhưng `flatMap` dừng tại lỗi đầu, đừng tự tuyên bố hai thao tác tương thích theo một instance duy nhất mà không làm rõ chính sách.

### Bước 3 — Chốt miền và quy tắc callback

Ví dụ:

```text
Some(null): bị cấm
Callback: không null, không trả null
Callback luật: thuần, hoàn tất trên miền được test
Equality: so giá trị và thông tin ngữ cảnh
```

Nếu kiểu hỗ trợ `null`, exception hoặc lazy effect theo chính sách đặc biệt, hãy phát biểu lại luật và điều kiện tương đương quan sát cho **đúng ngữ nghĩa ấy**.

### Bước 4 — Viết kiểm thử tối thiểu nhưng có cấu trúc

- `None` hoặc trạng thái lỗi/rỗng.
- `Some` hoặc trạng thái thành công.
- Hàm identity.
- Hai hàm không tầm thường `f`, `g`.
- Hàm `f` trả một ngữ cảnh rỗng.
- Hai ngữ cảnh hàm và đối số cho Applicative.
- Các trạng thái metadata/log nếu kiểu có.
- Coherence nếu `map`, `ap`, `flatMap` cùng được công bố tương thích.

### Bước 5 — Tăng độ phủ

Dùng nhiều miền giá trị (`Integer`, `String`, value object), sinh dữ liệu, trường hợp biên, shrinking và property-based testing.

Một phép hợp thành thay đổi kiểu trung gian:

```java
Function<Integer, String> f =
    n -> "N=" + n;

Function<String, Integer> g =
    String::length;

Maybe<Integer> m = Maybe.pure(12);

Maybe<Integer> lhs =
    m.map(f).map(g);

Maybe<Integer> rhs =
    m.map(f.andThen(g));

// Cả hai đều Some(4).
```

Đoạn trên giả định có quyền truy cập lớp `Maybe` của bài. Nó giúp kiểm tra **kiểu trung gian `String`**, thay vì chỉ thử `Integer -> Integer -> Integer`.

### Bước 6 — Bảo đảm bộ test biết phát hiện lỗi

Cố ý sửa implementation trong một nhánh thử nghiệm:

- `map` trả `None` cho mọi đầu vào.
- `flatMap` bỏ phần log cũ.
- `ap` trả `None` khi argument là `Some`.
- `flatMap` luôn gọi callback hai lần.
- `ap` hoán đổi thứ tự gộp log.

Luật hoặc các kiểm thử hợp đồng bổ sung **phải thất bại** ở trường hợp phù hợp. Nếu không, hãy bổ sung dữ liệu/quan sát; không nên kết luận implementation đúng chỉ vì các test hiện tại đều xanh.

### Bước 7 — Tách kết luận kiểm thử và kết luận thiết kế

Một law suite hữu hạn **PASS** chỉ nói rằng implementation vượt qua những case đã chọn. Nó không chứng minh:

- Mọi callback đều thuần.
- Mọi đối tượng phần tử đều bất biến.
- Mọi function generic có cùng ngữ nghĩa.
- Kiểu tự động thread-safe hoặc serializable.
- Performance tốt hơn kiểu có sẵn.
- Mọi refactor giữ toàn bộ side effect ngoài phạm vi hợp đồng.

Bởi vậy, law suite nên đi cùng test invariant, test API lỗi, test concurrency khi có hỗ trợ, code review và tài liệu hợp đồng.

## 35. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có tên `map` là Functor.” | Phải kiểm tra identity và composition, trên miền hợp lệ. |
| “Có `flatMap` là Monad.” | Phải có `pure`, ba luật Monad và ngữ nghĩa hợp lệ. |
| “Biên dịch đúng generic nghĩa là đúng luật.” | Kiểu chỉ xác nhận cấu trúc chữ ký, không chứng minh semantic laws. |
| “Functor chỉ có một luật identity.” | Có cả identity và composition. |
| “Applicative chỉ cần xử lý `Some(f) <*> Some(x)`.” | Cần bốn luật và các trạng thái rỗng/lỗi. |
| “Monad associativity nghĩa f và g đổi chỗ được.” | Không; nó chỉ thay cách nhóm phép nối, **không đổi thứ tự bước**. |
| “Luật nào cũng kiểm tra bằng `==` được.” | Không; cần tương đương giá trị/quan sát. |
| “Hai lambda có cùng body chắc `equals` nhau.” | Java `Function` không cung cấp extensional equality. |
| “Chỉ so giá trị của Writer là đủ.” | Phải so cả log và thứ tự log nếu đó là hợp đồng. |
| “Chỉ test `Some(1)` là đủ.” | Cần nhánh `None`, biến đổi qua nhiều kiểu, giá trị biên. |
| “Một lần PASS chứng minh luật cho mọi đầu vào.” | Kiểm thử hữu hạn không phải chứng minh tổng quát. |
| “Property-based sinh ngẫu nhiên càng nhiều càng đủ.” | Cần generator có chủ đích và trường hợp biên. |
| “Shrinking được quyền tạo dữ liệu không hợp lệ.” | Phản ví dụ phải ở trong miền đã định. |
| “`null` có thể truyền qua mọi `map` theo mặc định.” | Phụ thuộc hợp đồng; kiểu trong bài cấm `Some(null)`. |
| “Callback có side effect vẫn kiểm tra luật như hàm thuần.” | Cần kiểm tra điều kiện luật; effects có thể đổi quan sát. |
| “Nếu `map` và `flatMap` riêng lẻ đúng, `ap` chắc coherent.” | Không; kiểm tra thêm quan hệ `map`/`ap`/`flatMap`. |
| “Applicative tích lũy lỗi luôn tương thích Monad dừng sớm.” | Không tự động; cần nêu chính sách, có thể cần instance/kiểu khác. |
| “Một test parallel chạy đúng chứng minh type thread-safe.” | Không; lawfulness và concurrency là hai hợp đồng khác nhau. |
| “`final` bảo đảm phần tử lồng bất biến.” | `final` không đóng băng một List hoặc object mutable. |
| “Một test đều xanh là đủ để công bố thư viện.” | Cần hợp đồng, case biên, review và test khác tùy rủi ro. |

## 36. Bài tập thực hành kèm lời giải

### Bài 1. Xác định luật Functor

Cho `m = Some(7)`, `f(x) = x + 2` và `g(x) = 3x`. Hãy viết hai vế của Functor composition và tính kết quả.

**Lời giải:**

```text
Vế trái:
  Some(7).map(f).map(g)
  = Some(9).map(g)
  = Some(27)

Vế phải:
  Some(7).map(f.andThen(g))
  = Some(g(f(7)))
  = Some(27)
```

Hai vế tương đương.

### Bài 2. Vì sao cần thử None?

Một implementation `map` làm đúng với `Some(x)` nhưng với `None` lại tạo `Some(0)`. Luật nào bắt lỗi?

**Lời giải:** **Functor identity**. `None.map(identity)` phải là `None`, không phải `Some(0)`. Functor composition cũng có thể tìm ra một số lỗi, nhưng identity là phản ví dụ trực tiếp nhất.

### Bài 3. Phân biệt Functor và Monad

Hàm `lookup` có kiểu:

```text
String -> Maybe<User>
```

Nếu `id` có kiểu `Maybe<String>`, dùng `map` hay `flatMap` để thu `Maybe<User>`?

**Lời giải:** Dùng `flatMap(lookup)`. `map(lookup)` cho `Maybe<Maybe<User>>`; `flatMap` nối phép tính đã trả một ngữ cảnh.

### Bài 4. Applicative identity

Với `v = None` và `v = Some(3)`, kết quả `pure(identity) <*> v` là gì?

**Lời giải:** Tương ứng `None` và `Some(3)`. Luật Identity yêu cầu không thay đổi ngữ cảnh.

### Bài 5. Applicative homomorphism

Cho `f(x) = x * 4`, `x = 5`. So:

```text
pure(f) <*> pure(5)
pure(f(5))
```

**Lời giải:** Cả hai đều là `Some(20)` với Maybe.

### Bài 6. Applicative interchange

Cho `u = Some(x -> x - 1)` và `y = 10`. Hai vế interchange trả gì?

**Lời giải:**

```text
u <*> pure(10)               = Some(9)
pure(f -> f(10)) <*> u       = Some(9)
```

Nếu `u = None`, cả hai trả `None`.

### Bài 7. Applicative composition

Cho:

```text
u = Some(x -> x + 10)
v = Some(x -> x * 2)
w = Some(3)
```

Tính `u <*> (v <*> w)`.

**Lời giải:**

```text
v <*> w = Some(6)
u <*> Some(6) = Some(16)
```

Vế `pure(compose) <*> u <*> v <*> w` cũng phải là `Some(16)`.

### Bài 8. Monad left identity

Cho `a = 7`, `f(x) = x chẵn ? Some(x/2) : None`.

**Lời giải:**

```text
pure(7).flatMap(f) = None
f(7)               = None
```

Nếu đổi `a = 8`, cả hai là `Some(4)`.

### Bài 9. Monad right identity

Một implementation `flatMap` luôn tạo `None`. Hãy tìm phản ví dụ.

**Lời giải:** Chọn `m = Some(1)`:

```text
m.flatMap(pure) = None
m               = Some(1)
```

Vi phạm Monad right identity.

### Bài 10. Monad associativity

Một hàm `f(x) = Some(x + 1)`, `g(x) = x chẵn ? Some(x * 2) : None`. Với `m = Some(3)`, hai vế cho gì?

**Lời giải:**

```text
m.flatMap(f).flatMap(g)
  = Some(3).flatMap(f).flatMap(g)
  = Some(4).flatMap(g)
  = Some(8)

m.flatMap(x -> f(x).flatMap(g))
  = Some(8)
```

Hai vế tương đương.

### Bài 11. Coherence giữa map và flatMap

Viết lại:

```java
m.map(f);
```

bằng `flatMap` và `pure`.

**Lời giải:**

```java
m.flatMap(x -> Maybe.pure(f.apply(x)));
```

Điều kiện: `Maybe.pure` hợp lệ với kết quả `f`, `f` thuần và các API cùng instance tương thích.

### Bài 12. Tại sao so `==` sai?

```java
Maybe<Integer> a = Maybe.pure(2);
Maybe<Integer> b = Maybe.pure(2);
```

**Lời giải:** Hai instance có thể khác tham chiếu; luật được phát biểu theo **ngữ nghĩa giá trị**. Dùng `equals` có hợp đồng đúng hoặc phép quan sát tương đương.

### Bài 13. Writer giữ value nhưng mất log

Một implementation Writer cho:

```text
m = Writer(3, ["source"])
m.flatMap(pure) = Writer(3, [])
```

Luật nào thất bại?

**Lời giải:** Monad right identity. So **cả giá trị và log**, hai kết quả không tương đương.

### Bài 14. So sánh hai hàm

Hai lambda khác instance nhưng cùng trả `x + 1`. Có nên dùng `f.equals(g)` để xác nhận tương đương?

**Lời giải:** Không. Java không định nghĩa equality toán học cho lambda. Áp dụng chúng trên các input đại diện để kiểm tra **hành vi quan sát**, hoặc phân tích/chứng minh khi cần bảo đảm mạnh.

### Bài 15. Vì sao Validation có thể không coherent?

`ap` tích lũy cả hai lỗi đầu vào, còn `flatMap` dừng ngay tại lỗi đầu. Tại sao `ap(u,v)` có thể khác `u.flatMap(f -> v.map(f))`?

**Lời giải:** Khi cả hai ngữ cảnh cùng lỗi, `ap` có thể trả danh sách **hai lỗi**; `flatMap` dừng sớm có thể trả **một lỗi**. Đây là hai chính sách khác nhau, nên không mặc định cùng một instance Applicative–Monad tương thích.

### Bài 16. Phân biệt luật và kiểm thử tác dụng phụ

Một `map` đúng về giá trị nhưng gọi mapper hai lần. Chín luật trên hàm thuần có nhất thiết bắt được không?

**Lời giải:** Không nhất thiết. Nếu callback thuần, gọi hai lần có thể cho cùng kết quả. Cần thêm **kiểm thử hợp đồng vận hành** về số lần callback chạy và kiểm thử không có I/O ngoài ý muốn. Không đồng nhất lawfulness với mọi đặc tính hiệu năng hoặc side effect.

### Bài 17. Chọn dữ liệu property-based

Nếu cần kiểm tra `Maybe.flatMap`, nên chỉ sinh `Some(n)` với `n` từ `1` đến `1000` không?

**Lời giải:** Không. Cần `None`, `Some(0)`, giá trị âm/biên, hàm trả `Some`, hàm trả `None`, và các tổ hợp `f`,`g` dẫn đến những nhánh khác nhau. Dữ liệu ngẫu nhiên đơn thuần có thể bỏ qua lỗi cấu trúc.

### Bài 18. Khi nào cần so state mới?

Một phép `State<S,A>` có kết quả `A` giống nhau, nhưng `newState` khác. Có thể coi hai phép tính tương đương không?

**Lời giải:** Không nếu state mới là phần ngữ nghĩa quan sát được của abstraction. Kiểm thử phải chạy trên **cùng trạng thái ban đầu** và so cả `A` lẫn `newState`.

### Bài 19. Viết thêm luật với kiểu khác nhau

Cho `f : Integer -> String`, `g : String -> Integer`. Vì sao nên thử Functor composition như vậy?

**Lời giải:** Nó kiểm tra **sự thay đổi kiểu trung gian**, có thể phát hiện lỗi generic/ép kiểu/giữ ngữ cảnh mà test chỉ dùng các hàm `Integer -> Integer` bỏ sót.

### Bài 20. Test PASS có nghĩa là chứng minh chưa?

Một bộ test chạy 100.000 đầu vào ngẫu nhiên đều PASS. Có thể khẳng định luật đúng với mọi giá trị?

**Lời giải:** Không. Đó là bằng chứng thực nghiệm mạnh hơn các test ít case, nhưng vẫn là tập hữu hạn. Cần kiểm tra generator, luật, điều kiện, equality và có thể dùng chứng minh hình thức nếu yêu cầu đòi hỏi.

## 37. Checklist trước khi kết luận một kiểu tự xây “lawful”

1. **Kiểu đang mô hình hóa ngữ cảnh gì?** `None/Some`, log, lỗi, state, list, async?
2. **Đã nêu trạng thái hợp lệ chưa?** `null` có được phép không? Có invariant cần bảo vệ?
3. **Có xây đúng các phép cần thiết không?** `map`, `pure`, `ap`, `flatMap` theo contract?
4. **Đã kiểm tra đủ hai luật Functor chưa?** Identity và composition.
5. **Đã kiểm tra đủ bốn luật Applicative chưa?** Identity, homomorphism, interchange, composition.
6. **Đã kiểm tra đủ ba luật Monad chưa?** Left identity, right identity, associativity.
7. **Có kiểm tra coherence không?** `map` với `pure/ap`, `map` với `flatMap/pure`, `ap` với `flatMap/map`.
8. **Chỉ áp luật trên miền hợp lệ chưa?** Callback thuần, không trả null ngoài hợp đồng, có thể hoàn tất?
9. **Equality có phản ánh mọi quan sát quan trọng không?** Value, log, error, state mới, thứ tự?
10. **Đã tránh so identity `==` và `Function.equals` sai mục đích chưa?**
11. **Đã thử cả ngữ cảnh rỗng và có giá trị chưa?** Không chỉ một ví dụ `Some(1)`.
12. **Đã thử hàm trả ngữ cảnh rỗng chưa?** Nhánh dừng sớm có được xử lý đúng?
13. **Đã thử `f` và `g` có kiểu trung gian khác chưa?** Không chỉ `Integer -> Integer`.
14. **Đã kiểm tra những trường hợp luật cần nhiều hàm chưa?** Applicative composition và Monad associativity.
15. **Đã thêm test không chạy callback khi rỗng chưa?** Đó là hợp đồng vận hành riêng.
16. **Đã kiểm tra constructor và lỗi null chưa?** Không để `Some(null)` hoặc `flatMap` trả `null` phá hợp đồng.
17. **Có dữ liệu mutable bị chia sẻ không?** Cần snapshot hoặc test tương đương trên trạng thái ban đầu độc lập.
18. **Có luật gộp thông tin ngữ cảnh không?** Log/error accumulation phải có identity/associativity nếu thiết kế đòi hỏi.
19. **Có instance cố ý khác chính sách không?** Ví dụ Validation accumulating và Monad fail-fast phải được phân biệt.
20. **Có property-based generator và shrinking phù hợp invariant không?**
21. **Khi thất bại, test có in input, luật và seed chưa?** Một phản ví dụ không tái lập rất khó sửa.
22. **Đã dùng mutation/negative tests để xác nhận test suite biết bắt lỗi chưa?**
23. **Đã tách law tests khỏi side-effect, performance và concurrency tests chưa?**
24. **Đã viết rõ giới hạn kết luận chưa?** PASS kỹ thuật không đồng nghĩa chứng minh toàn bộ semantic contract.
25. **API có đáng tự xây không?** Nếu kiểu chuẩn đã đáp ứng và không có ngữ nghĩa riêng, có thể ưu tiên dùng thư viện/kiểu sẵn thay vì tăng số abstraction.

**Kết luận:** Kiểm tra một kiểu tự xây có tuân **Functor, Applicative hoặc Monad** không đòi hỏi nhiều framework, nhưng đòi hỏi **phát biểu luật chính xác, xác định miền callback, xác định cái gì là tương đương quan sát được và kiểm tra các ngữ cảnh biên**. Functor cần identity/composition; Applicative cần identity/homomorphism/interchange/composition; Monad cần left identity/right identity/associativity. Khi một kiểu cung cấp nhiều API, kiểm tra thêm **coherence** để tránh các phép toán riêng lẻ có vẻ đúng nhưng hợp thành không nhất quán. Các chương trình `Maybe` và `Writer` trong bài cho thấy những luật này có thể được kiểm thử trực tiếp bằng Java 8, còn property-based testing giúp mở rộng dữ liệu và thu nhỏ phản ví dụ. Cuối cùng, **luật đại số, an toàn với tác dụng phụ, kiểm soát đồng thời và hiệu năng là những hợp đồng bổ sung, không thể thay thế cho nhau**.
