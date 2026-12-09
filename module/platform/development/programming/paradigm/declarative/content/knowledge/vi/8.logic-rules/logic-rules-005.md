# Quy tắc đệ quy và suy luận quan hệ bắc cầu

Nhiều quan hệ trong dữ liệu không chỉ tồn tại trực tiếp mà còn được suy ra qua một chuỗi quan hệ khác. Một nhân viên báo cáo trực tiếp cho một quản lý; quản lý đó lại báo cáo cho người khác. Một thành phố nối với thành phố kế tiếp qua một tuyến đường; từ các đoạn đường riêng lẻ, ta muốn biết có thể đi từ điểm A đến điểm B hay không. Một người là tổ tiên của người khác vì có thể đi qua nhiều thế hệ cha mẹ.

Nếu chỉ viết từng trường hợp với số bước cố định, chương trình sẽ nhanh chóng trở nên dài và không xử lý được độ sâu tùy ý. **Quy tắc đệ quy** cho phép định nghĩa một quan hệ dựa trên chính quan hệ đó. Khi kết hợp với các sự kiện ban đầu, engine suy luận có thể lặp áp dụng quy tắc cho đến khi không tìm thêm được kết quả mới. Cách suy luận này là nền tảng để tính quan hệ bắc cầu (*transitive relation*), bao đóng bắc cầu (*transitive closure*) và khả năng đi tới trong đồ thị.

## 1. Từ quan hệ trực tiếp đến quan hệ suy ra

Giả sử có các sự kiện về quan hệ cha mẹ:

```prolog
parent(anna, ben).
parent(ben, chi).
parent(chi, dung).
```

Các sự kiện trên chỉ mô tả quan hệ trực tiếp. Từ đó, ta muốn suy ra quan hệ tổ tiên:

- Anna là tổ tiên trực tiếp của Ben.
- Anna là tổ tiên của Chi vì Anna là cha/mẹ của Ben và Ben là cha/mẹ của Chi.
- Anna cũng là tổ tiên của Dung qua nhiều thế hệ.

Nếu chỉ viết các quy tắc cho cha mẹ và ông/bà, ta sẽ phải dự đoán trước độ sâu quan hệ. Nhưng quan hệ tổ tiên có thể kéo dài qua bất kỳ số thế hệ nào. Đệ quy mô tả đúng bản chất của yêu cầu: một người là tổ tiên của người khác nếu người đó là cha/mẹ trực tiếp, hoặc là cha/mẹ của một người mà người đó có quan hệ tổ tiên với người kia.

```prolog
ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Hai quy tắc có hai vai trò khác nhau:

- **Quy tắc cơ sở** (*base rule*): `ancestor(X, Y) :- parent(X, Y).` xác định quan hệ tổ tiên khi có quan hệ cha mẹ trực tiếp.
- **Quy tắc đệ quy** (*recursive rule*): `ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).` suy ra quan hệ tổ tiên dài hơn bằng cách kết hợp một bước trực tiếp với một kết quả đã biết.

Quy tắc cơ sở tạo điểm bắt đầu cho suy luận. Quy tắc đệ quy mở rộng kết quả. Nếu chỉ có quy tắc đệ quy mà không có quy tắc cơ sở hoặc dữ kiện tạo được điểm khởi đầu, engine không thể suy ra các quan hệ mới từ quy tắc đó.

## 2. Quy tắc là một mệnh đề logic

Trong cú pháp kiểu Prolog hoặc Datalog, quy tắc thường có dạng:

```text
head :- body.
```

Có thể đọc là: “head đúng nếu tất cả điều kiện trong body đều đúng”. Dấu `:-` đọc là “nếu”. Các biến viết hoa như `X`, `Y`, `Z` là biến; các tên viết thường như `parent`, `anna` là vị từ hoặc hằng theo quy ước cú pháp.

Ví dụ:

```prolog
grandparent(X, Y) :- parent(X, Z), parent(Z, Y).
```

Quy tắc nói rằng `X` là ông/bà của `Y` nếu tồn tại một người `Z` sao cho `X` là cha/mẹ của `Z` và `Z` là cha/mẹ của `Y`. Dấu phẩy giữa các điều kiện biểu thị phép hội (*AND*). Một số ngôn ngữ logic dùng ký hiệu khác cho phép tuyển (*OR*), phủ định hoặc ràng buộc số học.

Một quy tắc có thể có nhiều điều kiện ở phần thân. Engine cần tìm một phép gán biến khiến tất cả điều kiện đó cùng đúng. Ví dụ, trong quy tắc tổ tiên đệ quy, biến `Z` nối hai quan hệ: bước trực tiếp từ `X` đến `Z`, rồi quan hệ tổ tiên từ `Z` đến `Y`.

## 3. Quan hệ bắc cầu và bao đóng bắc cầu

Một quan hệ (R) là bắc cầu nếu:

\[
R(x,y) \land R(y,z) \Rightarrow R(x,z)
\]

Nghĩa là nếu `x` có quan hệ với `y` và `y` có quan hệ với `z`, thì `x` cũng có quan hệ với `z`.

Quan hệ trực tiếp ban đầu chưa chắc đã bắc cầu. Ví dụ, cạnh đường đi `A -> B` và `B -> C` không có nghĩa bảng cạnh ban đầu đã chứa hàng `A -> C`. **Bao đóng bắc cầu** là quan hệ nhỏ nhất chứa các quan hệ trực tiếp và thỏa tính bắc cầu.

Với một quan hệ nhị phân (E), có thể mô tả bao đóng bắc cầu dương như sau:

\[
E^+ = E \cup E^2 \cup E^3 \cup \cdots
\]

Trong đó (E^2) gồm các cặp nối được qua hai bước, (E^3) gồm các cặp nối được qua ba bước, và tiếp tục như vậy. Bao đóng phản xạ-bắc cầu còn bao gồm quan hệ đồng nhất:

\[
E^* = I \cup E^+
\]

với (I) chứa cặp `(x, x)` cho mỗi phần tử trong miền đang xét. Hai khái niệm khác nhau ở việc một nút có được xem là đi tới chính nó qua đường đi độ dài 0 hay không. Trong bài toán nghiệp vụ, cần xác định rõ có cho phép đường đi rỗng hoặc quan hệ tự thân hay không.

### 3.1. Ví dụ đồ thị đường đi

Giả sử quan hệ cạnh có hướng:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, e).
edge(e, d).
```

Ta định nghĩa khả năng đi tới:

```prolog
reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

Engine có thể suy ra `reachable(a, c)`, `reachable(a, d)` và `reachable(b, d)`. Có hai đường đi khác nhau từ `a` đến `d`: qua `b, c` hoặc qua `e`. Theo ngữ nghĩa quan hệ tập, cặp `(a, d)` chỉ là một kết quả quan hệ dù có nhiều cách chứng minh.

```mermaid
flowchart LR
    A[a] --> B[b]
    B --> C[c]
    C --> D[d]
    A --> E[e]
    E --> D
```

Đồ thị này minh họa vì sao quy tắc đệ quy hữu ích: ta không cần viết riêng quy tắc cho đường đi hai, ba hay bốn bước. Một quy tắc duy nhất mô tả khả năng nối thêm một cạnh vào một đường đi đã biết.

## 4. Đệ quy được thực thi bằng cách nào?

Quy tắc đệ quy không có nghĩa là chương trình nhất thiết gọi hàm theo kiểu thông thường. Engine có thể đánh giá quy tắc theo nhiều chiến lược. Hai cách phổ biến là suy luận từ dữ kiện lên (*bottom-up*) và suy luận từ truy vấn xuống (*top-down*).

### 4.1. Bottom-up: mở rộng tập sự kiện đến điểm cố định

Trong Datalog, một cách đánh giá phổ biến là bắt đầu từ các sự kiện đã biết rồi liên tục áp dụng quy tắc để thêm các sự kiện suy ra.

Với quan hệ `reachable`, có thể hình dung các vòng:

1. **Vòng đầu:** lấy các cạnh trực tiếp làm kết quả ban đầu.
2. **Vòng tiếp:** nối một cạnh `edge(X, Z)` với một quan hệ `reachable(Z, Y)` đã biết để suy ra `reachable(X, Y)`.
3. **Các vòng sau:** tiếp tục dùng kết quả mới để mở rộng các đường đi dài hơn.
4. **Điểm cố định:** dừng khi một vòng không tạo thêm cặp `(X, Y)` nào mới.

Gọi (I_0) là tập sự kiện ban đầu và (T_P) là phép áp dụng các quy tắc của chương trình (P). Có thể mô tả quá trình bằng:

\[
I_{n+1} = I_n \cup T_P(I_n)
\]

Khi:

\[
I_{n+1} = I_n
\]

thì đã đạt điểm cố định (*fixed point*). Không còn sự kiện mới có thể suy ra từ các quy tắc và dữ kiện hiện tại.

Với Datalog hữu hạn, không có hàm sinh hằng mới và có miền hằng hữu hạn, số sự kiện có thể có là hữu hạn. Nếu quy tắc đơn điệu chỉ thêm sự kiện, quá trình bottom-up sẽ dừng khi đạt điểm cố định nhỏ nhất. Đây là nền tảng ngữ nghĩa của nhiều engine Datalog.

### 4.2. Top-down: bắt đầu từ câu hỏi cần chứng minh

Trong Prolog truyền thống, engine thường bắt đầu từ truy vấn, sau đó tìm quy tắc có phần đầu phù hợp và tạo các mục tiêu con cần chứng minh. Cách này gọi là SLD resolution hoặc suy luận top-down theo cơ chế của Prolog.

Ví dụ truy vấn:

```prolog
?- ancestor(anna, dung).
```

Engine thử quy tắc cơ sở `ancestor(X, Y) :- parent(X, Y)`. Nếu không tìm được quan hệ trực tiếp, nó thử quy tắc đệ quy, tìm `Z` sao cho `parent(anna, Z)` và tiếp tục chứng minh `ancestor(Z, dung)`.

Top-down có lợi khi chỉ cần trả lời một truy vấn nhỏ trong một cơ sở dữ kiện lớn, vì engine có thể chỉ khám phá phần dữ liệu liên quan. Nhưng với đệ quy có chu trình hoặc thứ tự quy tắc không phù hợp, Prolog truyền thống có thể lặp vô hạn trước khi tìm được câu trả lời khác.

### 4.3. Semi-naive evaluation: chỉ dùng phần mới để suy luận tiếp

Nếu mỗi vòng bottom-up lại kết hợp toàn bộ dữ kiện cũ, engine có thể lặp lại nhiều phép tính không cần thiết. **Semi-naive evaluation** tối ưu quá trình bằng cách theo dõi delta, tức tập sự kiện mới được thêm ở vòng gần nhất.

Ý tưởng là ở vòng tiếp theo, chỉ những kết hợp có ít nhất một đầu vào thuộc delta mới cần được xét để tạo sự kiện mới. Kết quả cũ vẫn được dùng để tra cứu, nhưng không phải tính lại mọi tổ hợp cũ. Cách này đặc biệt hữu ích khi bao đóng bắc cầu được mở rộng qua nhiều vòng.

## 5. Vì sao cần cả quy tắc cơ sở và quy tắc đệ quy?

Một định nghĩa đệ quy cần một điểm dừng hoặc nền tảng để bắt đầu. Trong quan hệ tổ tiên:

```prolog
ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Quy tắc cơ sở cho biết quan hệ đúng ở độ sâu một. Quy tắc đệ quy mở rộng từ độ sâu đã biết sang độ sâu lớn hơn. Nếu xóa quy tắc cơ sở:

```prolog
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

thì không có cách nào khởi tạo một quan hệ `ancestor` từ các dữ kiện `parent` trong chương trình này. Một định nghĩa đệ quy có thể tự tham chiếu nhưng không có căn cứ để sinh kết quả.

Khi thiết kế quy tắc, hãy hỏi:

- Trường hợp đơn giản nhất của quan hệ là gì?
- Quy tắc đệ quy giảm bài toán lớn thành bài toán nhỏ hơn hoặc nối thêm bước như thế nào?
- Có điều kiện nào bảo đảm quá trình suy luận dừng không?
- Có trường hợp nào cần loại trừ như chu trình, tự liên kết hoặc dữ liệu sai không?

## 6. Chu trình và nguy cơ lặp vô hạn

Đồ thị có thể chứa chu trình:

```prolog
edge(a, b).
edge(b, c).
edge(c, a).
```

Trong quan hệ đạt tới, chu trình có nghĩa một nút có thể quay lại chính nó qua một hoặc nhiều cạnh. Đây có thể là kết quả hợp lệ của bao đóng bắc cầu dương. Tuy nhiên, chu trình cũng tạo nguy cơ lặp nếu engine không quản lý kết quả đã thấy hoặc nếu truy vấn top-down đi theo cùng chuỗi mục tiêu mãi mãi.

### 6.1. Datalog tập hữu hạn

Với Datalog chuẩn trên miền hằng hữu hạn và không có hàm sinh hằng mới, số cặp `reachable(X, Y)` có giới hạn. Khi engine lưu kết quả như một tập và chỉ thêm cặp chưa có, chu trình không làm tập kết quả tăng vô hạn. Cuối cùng engine đạt điểm cố định.

Ví dụ, với ba nút `a`, `b`, `c`, chỉ có tối đa chín cặp có hướng `(X, Y)` trong quan hệ reachability. Khi mọi cặp có thể suy ra đã được thêm, các vòng tiếp theo không tạo kết quả mới và dừng.

### 6.2. Prolog top-down và thứ tự mục tiêu

Trong Prolog truyền thống, một quy tắc đệ quy có thể đi vào chu trình và không quay lui kịp để tìm lời giải khác. Ví dụ, truy vấn reachability trên đồ thị có chu trình có thể lặp lại cùng một mục tiêu tùy cách viết quy tắc và thứ tự literal.

Các kỹ thuật xử lý gồm:

- Theo dõi đường đi hiện tại và không đi lại nút đã có trong đường đó khi bài toán yêu cầu đường đơn.
- Dùng tabling/memoization để lưu các mục tiêu và câu trả lời đã tính, tránh giải lại vô hạn trong nhiều trường hợp đệ quy hữu hạn.
- Chọn thứ tự điều kiện phù hợp để engine có thể giới hạn không gian tìm kiếm.
- Dùng ngữ nghĩa và engine phù hợp với bài toán thay vì giả định mọi chương trình logic đều tự động kết thúc.

Tabling có thể giúp tránh lặp lại các mục tiêu tương đương và xử lý nhiều dạng đệ quy trái/phải tốt hơn, nhưng vẫn cần hiểu giới hạn của engine, miền dữ liệu và các phép toán được dùng.

### 6.3. Phân biệt quan hệ reachability và liệt kê đường đi

`reachable(a, d)` hỏi có tồn tại đường đi từ `a` đến `d` hay không. Nó không yêu cầu liệt kê mọi đường đi. Nếu cần liệt kê đường đi, kết quả phải chứa chuỗi nút hoặc cạnh, không chỉ cặp điểm đầu-cuối.

Trong đồ thị có chu trình, số đường đi có thể là vô hạn nếu cho phép lặp nút tùy ý. Nếu chỉ muốn liệt kê đường đi đơn, phải quy định một nút không được xuất hiện hai lần trong cùng đường. Đó là một bài toán khác với bao đóng bắc cầu và thường tốn kém hơn đáng kể.

## 7. Datalog và Prolog: cùng quy tắc, khác mô hình thực thi

Datalog và Prolog đều dùng sự kiện, quy tắc và truy vấn, nhưng có khác biệt quan trọng.

| Khía cạnh | Datalog | Prolog truyền thống |
|---|---|---|
| Cách mô tả | Sự kiện và quy tắc logic | Sự kiện, quy tắc và mục tiêu truy vấn |
| Chiến lược thường gặp | Bottom-up/fixed-point | Top-down/SLD resolution |
| Kết quả | Thường mô hình quan hệ theo tập | Có thể sinh lần lượt các phép gán biến qua backtracking |
| Hàm sinh hằng | Datalog chuẩn thường không có function symbols | Prolog hỗ trợ term/function symbols |
| Đảm bảo kết thúc | Datalog hữu hạn, an toàn và đơn điệu có thể đạt fixed point hữu hạn | Không tự động bảo đảm; phụ thuộc quy tắc, dữ liệu và chiến lược tìm kiếm |
| Tối ưu đệ quy | Semi-naive evaluation, lập kế hoạch truy vấn | Indexing, tabling, thứ tự mục tiêu và tối ưu riêng của engine |

Không nên đồng nhất cú pháp gần giống với ngữ nghĩa thực thi giống nhau. Một chương trình có thể cho cùng các câu trả lời trên một bộ dữ liệu nhỏ nhưng hành vi về kết thúc, thứ tự câu trả lời, xử lý chu trình và hiệu năng khác nhau giữa các engine.

## 8. SQL đệ quy: biểu diễn quan hệ bắc cầu bằng recursive CTE

SQL hiện đại ở nhiều hệ quản trị hỗ trợ truy vấn đệ quy bằng `WITH RECURSIVE`. Cú pháp cụ thể có thể khác theo dialect, nhưng ý tưởng gồm một phần neo (*anchor member*) và một phần đệ quy (*recursive member*).

Giả sử bảng `edge(src, dst)` chứa các cạnh của đồ thị. Truy vấn sau tính các cặp có thể đi tới:

```sql
WITH RECURSIVE reach(src, dst) AS (
    -- Quan hệ cơ sở: cạnh trực tiếp
    SELECT src, dst
    FROM edge

    UNION

    -- Quan hệ đệ quy: nối thêm một cạnh
    SELECT r.src, e.dst
    FROM reach r
    JOIN edge e ON e.src = r.dst
)
SELECT src, dst
FROM reach
ORDER BY src, dst;
```

Phần neo lấy các cạnh trực tiếp. Phần đệ quy nối đích hiện tại với cạnh kế tiếp để tạo đường dài hơn. `UNION` loại các cặp trùng trong kết quả đệ quy, nên với miền nút hữu hạn và chỉ giữ hai cột `(src, dst)`, tập kết quả có giới hạn và việc lặp có thể dừng khi không còn cặp mới.

Nếu dùng `UNION ALL`, các cặp trùng có thể tiếp tục được sinh ra, đặc biệt khi đồ thị có nhiều đường đi hoặc chu trình. Truy vấn có nguy cơ chạy mãi hoặc tạo lượng dữ liệu khổng lồ nếu không có cơ chế giới hạn/cycle detection. Một số hệ quản trị có cú pháp `CYCLE` hoặc cơ chế giới hạn đệ quy riêng; cần kiểm tra tài liệu của hệ quản trị đang dùng.

Nếu thêm `depth` hoặc `path` vào hàng đệ quy, hai đường đi đến cùng một đích sẽ khác nhau ở các cột này, nên `UNION` không còn loại chúng như cùng một cặp `(src, dst)`. Cần quyết định rõ muốn lưu quan hệ reachability hay liệt kê đường đi, rồi thiết kế khóa chống trùng và kiểm soát chu trình phù hợp.

## 9. Tính đơn điệu và phủ định trong quy tắc đệ quy

Một quy tắc đơn điệu là quy tắc mà khi thêm dữ kiện đầu vào, các kết luận cũ vẫn đúng; hệ thống chỉ có thể bổ sung kết luận mới. Bao đóng bắc cầu là ví dụ điển hình: thêm một cạnh có thể tạo thêm các cặp reachability, nhưng không làm mất những cặp đã suy ra từ các cạnh cũ.

Phủ định làm bài toán phức tạp hơn. Ví dụ, quy tắc “X không có quản lý” cần biết toàn bộ dữ liệu quản lý hiện có. Nếu sau đó thêm một quan hệ quản lý mới, kết luận trước đó có thể không còn đúng. Vì vậy, đánh giá đệ quy có phủ định cần ngữ nghĩa rõ ràng.

Trong Datalog, một cách phổ biến là yêu cầu phủ định được phân tầng (*stratified negation*): quan hệ được phủ định phải được xác định ở tầng thấp hơn, tránh phụ thuộc phủ định vòng quanh trong cùng tầng. Điều này cho phép xác định thứ tự đánh giá các tầng và có ngữ nghĩa ổn định hơn. Không nên thêm phủ định vào quy tắc đệ quy rồi giả định engine luôn có một cách diễn giải duy nhất.

## 10. Tính an toàn của quy tắc và phạm vi biến

Trong Datalog, quy tắc thường cần thỏa điều kiện an toàn (*safety* hoặc range restriction). Các biến xuất hiện trong phần đầu hoặc trong điều kiện phủ định phải được giới hạn bởi các vị từ dương ở phần thân, theo quy ước của ngôn ngữ.

Ví dụ:

```prolog
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

Các biến `X`, `Z`, `Y` đều được gắn với các quan hệ dương `edge` và `reachable`. Ngược lại, một quy tắc cố tạo ra mọi giá trị `X` mà không có miền dữ liệu hoặc điều kiện ràng buộc sẽ không an toàn trong Datalog hữu hạn.

An toàn giúp giới hạn miền biến, tránh sinh vô hạn các giá trị không xuất hiện trong dữ liệu và hỗ trợ engine lập kế hoạch đánh giá. Một số ngôn ngữ logic tổng quát cho phép cách viết rộng hơn, nhưng khi đó phải xem xét miền, termination và khả năng thực thi riêng.

## 11. Kiểm thử quy tắc đệ quy

Kiểm thử một quy tắc đệ quy cần nhiều hơn trường hợp đường đi đơn giản. Với bài toán reachability, nên chuẩn bị:

| Trường hợp | Dữ liệu | Điều cần xác minh |
|---|---|---|
| Cạnh trực tiếp | `a -> b` | Quan hệ cơ sở được suy ra |
| Đường hai bước | `a -> b -> c` | Quan hệ đệ quy suy ra `a -> c` |
| Đường dài | Nhiều cạnh nối tiếp | Độ sâu không bị giới hạn ở một số bước cố định |
| Không liên thông | Hai thành phần đồ thị rời nhau | Không suy ra đường đi sai giữa hai thành phần |
| Nhiều đường | `a -> b -> d` và `a -> c -> d` | Cặp `(a,d)` được hiểu là một quan hệ, dù có nhiều chứng minh |
| Chu trình | `a -> b -> c -> a` | Engine kết thúc hoặc phát hiện chu trình theo hợp đồng |
| Tự nối | `a -> a` | Quy tắc về quan hệ tự thân được áp dụng rõ ràng |
| Dữ liệu rỗng | Không có cạnh | Không có quan hệ reachability ngoài quy tắc phản xạ nếu có |

Ngoài kết quả, cần kiểm tra:

- **Tính đúng:** mọi cặp suy ra đều có đường đi hợp lệ.
- **Tính đầy đủ:** mọi cặp có đường đi theo định nghĩa đều được suy ra.
- **Kết thúc:** quy tắc dừng trên dữ liệu và miền đầu vào được hỗ trợ.
- **Loại trùng:** nhiều chứng minh cho cùng một quan hệ có được gộp hay phải giữ riêng.
- **Hiệu năng:** số vòng lặp, số sự kiện trung gian và bộ nhớ có tăng bất thường không.
- **Cập nhật dữ liệu:** khi thêm hoặc xóa cạnh, kết quả cũ được cập nhật hoặc tính lại đúng cách.

Một kỹ thuật kiểm thử hữu ích là xây dựng thuật toán tham chiếu đơn giản trên đồ thị nhỏ, chẳng hạn BFS/DFS, rồi so sánh tập cặp reachability với kết quả của engine logic. Cách này giúp kiểm tra cả tính đúng và tính đầy đủ trên nhiều đồ thị được sinh có kiểm soát.

## 12. Hiệu năng và cách đọc kết quả suy luận

Độ phức tạp của bao đóng bắc cầu phụ thuộc số nút, số cạnh, cấu trúc đồ thị và cách engine đánh giá. Với (V) nút, có tối đa (V^2) cặp reachability có hướng nếu cho phép cả cặp tự thân. Một đồ thị dày có thể tạo ra gần số lượng cặp tối đa, dù số cạnh ban đầu nhỏ hơn đáng kể.

Các yếu tố ảnh hưởng đến hiệu năng gồm:

- **Indexing:** chỉ mục trên khóa nối như `edge.src` giúp tìm cạnh tiếp theo; trong engine logic, indexing theo vị từ và đối số có thể giảm tìm kiếm.
- **Join order:** thứ tự kết hợp quan hệ ảnh hưởng số bộ trung gian.
- **Duplicate elimination:** loại trùng cần bộ nhớ hoặc cấu trúc tra cứu, nhưng giúp tránh suy luận lặp và kiểm soát fixed point.
- **Semi-naive evaluation:** chỉ tính các tổ hợp có dữ kiện mới.
- **Tabling:** lưu câu trả lời trung gian cho các mục tiêu lặp lại trong engine hỗ trợ.
- **Phân vùng:** có thể chia đồ thị hoặc dữ liệu theo miền, nhưng các cạnh nối giữa phân vùng vẫn cần được xử lý.

Khi đánh giá hệ thống, không chỉ đo thời gian truy vấn trên một đồ thị nhỏ. Hãy đo số kết quả, số vòng đánh giá, bộ nhớ, kích thước delta và độ nhạy khi thêm chu trình hoặc nhiều đường đi.

## 13. Khi nào nên dùng quy tắc đệ quy?

Quy tắc đệ quy phù hợp khi quan hệ có thể mở rộng qua một số bước không biết trước:

- Tổ tiên, cấp quản lý, quan hệ phụ thuộc.
- Đường đi, khả năng kết nối và reachability trong đồ thị.
- Danh mục phân cấp, thư mục con và nhóm lồng nhau.
- Phụ thuộc gói phần mềm hoặc chuỗi công việc.
- Quy tắc suy luận nhiều tầng từ các sự kiện nền.

Nếu số bước cố định và nhỏ, một join cụ thể có thể đơn giản và dễ tối ưu hơn. Nếu cần liệt kê mọi đường đi, tìm đường ngắn nhất hoặc tối ưu chi phí đường đi, bao đóng bắc cầu cơ bản chưa đủ; cần mô hình và thuật toán phù hợp với yêu cầu đó.

Trong SQL, recursive CTE phù hợp với một số truy vấn phân cấp và đồ thị. Trong Datalog, quy tắc đệ quy tự nhiên cho suy luận quan hệ và truy vấn cố định điểm. Trong Prolog, quy tắc logic kết hợp với backtracking hoặc tabling cho phép hỏi các quan hệ cần chứng minh. Lựa chọn engine phụ thuộc vào kích thước dữ liệu, dạng truy vấn, yêu cầu cập nhật và hành vi kết thúc cần bảo đảm.

## 14. Checklist thiết kế quy tắc bắc cầu

1. Quan hệ trực tiếp ban đầu được biểu diễn bằng vị từ hoặc bảng nào?
2. Quan hệ suy ra là bắc cầu dương hay phản xạ-bắc cầu?
3. Quy tắc cơ sở là gì và quy tắc đệ quy nối thêm bước ra sao?
4. Biến trung gian nào liên kết các bước quan hệ?
5. Engine dùng bottom-up, top-down hay chiến lược khác?
6. Dữ liệu có miền hữu hạn và quy tắc có bảo đảm an toàn không?
7. Đồ thị có chu trình; engine xử lý chu trình và kết thúc thế nào?
8. Nhiều đường chứng minh cho cùng một cặp được loại trùng hay giữ riêng?
9. Có phủ định hoặc quy tắc không đơn điệu cần phân tầng không?
10. Cần bao đóng quan hệ hay cần liệt kê đường đi, đường đơn hoặc đường tối ưu?
11. Có kiểm thử đường trực tiếp, đường dài, không liên thông, nhiều đường, chu trình và dữ liệu rỗng không?
12. Hiệu năng có được đo theo số kết quả, vòng lặp, delta và bộ nhớ không?

Quy tắc đệ quy cho phép mô tả một quan hệ bằng chính những trường hợp đơn giản hơn của nó. Khi có quy tắc cơ sở, quy tắc mở rộng và ngữ nghĩa đánh giá rõ ràng, engine có thể suy ra quan hệ bắc cầu đến điểm cố định mà không cần người viết liệt kê trước số bước. Hiểu chiến lược thực thi, chu trình, tính an toàn và cách loại trùng giúp ta xây dựng đặc tả logic vừa đúng vừa có thể vận hành trên dữ liệu thực tế.
