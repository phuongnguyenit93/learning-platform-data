# Mô hình lặp, điểm bất động và tính toán gia tăng

Một pipeline dataflow đơn giản thường có dạng `source → transform → sink`. Nhưng nhiều bài toán không thể giải bằng cách đi qua các bước đúng một lượt: tìm tất cả đỉnh có thể đi tới trong đồ thị, lan truyền quyền truy cập, tính quan hệ phụ thuộc bắc cầu, giải hệ phương trình lặp hoặc cập nhật kết quả sau khi đầu vào thay đổi. Khi đó, kết quả mới có thể phải quay trở lại làm **đầu vào của vòng tính toán tiếp theo**.

Ba ý tưởng giải quyết nhóm bài toán này là:

- **Mô hình lặp (iterative dataflow):** chạy lại một phép biến đổi trên trạng thái/kết quả mới cho đến khi đạt điều kiện dừng.
- **Điểm bất động (fixed point):** trạng thái mà áp dụng phép biến đổi lần nữa không còn làm thay đổi kết quả theo tiêu chí đã chọn.
- **Tính toán gia tăng (incremental computation):** khi có một thay đổi nhỏ, chỉ tính những phần có thể bị ảnh hưởng thay vì tính lại toàn bộ từ đầu.

Bài thuộc chương **Các mô hình dataflow** của `DATAFLOW_PROGRAMMING`. Các khái niệm này nối thiết kế đồ thị phụ thuộc với lập lịch, ghép luồng, trạng thái, backpressure và thực thi phân tán; chúng cũng giúp hiểu vì sao một số bài toán có thể làm bằng `CompletableFuture` hoặc Reactive Streams, trong khi những bài toán khác cần runtime hỗ trợ vòng lặp và lưu trạng thái rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **pipeline một lượt**, **vòng phản hồi (feedback)** và **đồ thị tính toán lặp**.
2. Xác định điểm bất động của bài toán lan truyền dữ liệu, điều kiện tồn tại và điều kiện dừng thường gặp.
3. Viết thuật toán lặp toàn phần và thuật toán **delta/worklist** cho bài toán tìm đỉnh có thể đi tới.
4. Phân biệt **lặp để hội tụ trên dữ liệu hiện tại** với **cập nhật gia tăng khi dữ liệu nguồn thay đổi**.
5. Nhận biết rủi ro của chu trình, giá trị trùng, cập nhật xóa, hội tụ gần đúng và phát hiện kết thúc trong hệ phân tán.
6. Đọc ví dụ SQL đệ quy và Java 17 có trạng thái để liên hệ lý thuyết với triển khai.

## 2. Vì sao dataflow có thể cần vòng lặp?

### 2.1. Không phải mọi đồ thị dataflow đều là DAG

Với pipeline hữu hạn `A → B → C`, quan hệ phụ thuộc là đồ thị có hướng không chu trình (*DAG*): `C` nhận kết quả của `B`, còn `B` nhận kết quả của `A`. Một cách triển khai là chạy từng nút khi các đầu vào đã sẵn sàng.

Trong tính toán lặp, kết quả sau một vòng lại trở thành đầu vào cho vòng sau:

```mermaid
flowchart LR
    S["Seed / dữ liệu ban đầu"] --> U["Trạng thái hiện tại"]
    U --> T["Toán tử cập nhật"]
    T --> D["Phần thay đổi mới"]
    D --> Q{"Đã hội tụ?"}
    Q -- "Chưa" --> U
    Q -- "Rồi" --> O["Kết quả ổn định"]
```

Sơ đồ trên có **cạnh phản hồi ở cấp logic**. Nó không có nghĩa runtime phải tạo một vòng chờ phụ thuộc bất khả thi kiểu “task A đợi B hoàn tất, còn B đợi A hoàn tất”. Runtime cần chia vòng lặp thành các **lượt (iteration/superstep)**, xử lý qua **worklist** hoặc dùng cơ chế tiến triển/timestamp cho vòng phản hồi.

Ví dụ, một lượt có thể tiêu thụ bộ dữ liệu `Δ_k`, tạo `Δ_{k+1}`, rồi dừng khi không còn phần tử mới. Một lượt khác có thể cập nhật trạng thái ngay khi nhận từng phần tử. Tất cả đều là cách thực thi cho cùng một quy tắc lặp, nhưng trình tự và chi phí khác nhau.

### 2.2. Ba câu hỏi phải trả lời trước khi chạy vòng lặp

| Câu hỏi | Vì sao cần xác định? | Ví dụ |
| --- | --- | --- |
| **Trạng thái lặp là gì?** | Biết thứ gì được cập nhật giữa các lượt | Tập đỉnh đã đến được `R` |
| **Quy tắc tạo trạng thái mới là gì?** | Xác định quan hệ phụ thuộc và tính đúng | Từ đỉnh đã đến, đi theo các cạnh đồ thị |
| **Khi nào dừng?** | Tránh lặp vô hạn hoặc dừng sớm | Không khám phá được đỉnh mới, và không còn công việc đang truyền |

Nếu một vòng lặp chỉ kiểm tra “số task đang chạy bằng 0” nhưng vẫn còn dữ liệu trong hàng đợi, tín hiệu đang truyền hoặc nguồn chưa hoàn tất, kết luận hội tụ có thể sai.

## 3. Ví dụ xuyên suốt: đỉnh có thể đi tới

Xét đồ thị có hướng với điểm xuất phát `A`:

```mermaid
flowchart LR
    A --> B
    A --> C
    B --> D
    C --> D
    C --> E
    D --> B
    E --> F
```

Chu trình `B → D → B` khiến thuật toán đi theo cạnh mà **không ghi nhớ đỉnh đã thấy** có thể quay vòng mãi. Ta muốn tìm tất cả đỉnh mà từ `A` có thể đi đến bằng một đường đi gồm 0 hoặc nhiều cạnh (nên `A` cũng được tính).

Ký hiệu:

- `V`: tập các đỉnh; `E`: tập các cạnh có hướng.
- `S = {A}`: tập đỉnh bắt đầu (*seed*).
- `succ(X) = {v | tồn tại u ∈ X sao cho (u, v) ∈ E}`: tập hàng xóm đi ra của các đỉnh trong `X`.
- `R`: tập đỉnh đã chứng minh là có thể đến từ `S`.

Đặt phép biến đổi:

\[
F(R)=R\cup S\cup\operatorname{succ}(R)
\]

Ta có thể khởi tạo `R₀ = S`, sau đó lặp `Rₖ₊₁ = F(Rₖ)`. Phép hợp `R ∪ ...` giữ lại những đỉnh đã khám phá, nên trạng thái chỉ **tăng** theo quan hệ bao hàm tập hợp. Với đồ thị hữu hạn, cuối cùng sẽ không còn đỉnh mới.

| Lượt | Tập đỉnh đã biết sau lượt `Rₖ` | Đỉnh mới ở lượt tiếp theo | Diễn giải |
| --- | --- | --- | --- |
| `0` | `{A}` | `{B, C}` | Đi ra từ `A` |
| `1` | `{A, B, C}` | `{D, E}` | Từ `B` và `C`; `D` xuất hiện từ hai đường nhưng chỉ giữ một lần |
| `2` | `{A, B, C, D, E}` | `{F}` | `D → B` đã thấy; `E → F` là mới |
| `3` | `{A, B, C, D, E, F}` | `∅` | Không còn đỉnh chưa biết |

Kết quả là:

\[
R^*=\{A,B,C,D,E,F\},\qquad F(R^*)=R^*
\]

`R*` là **điểm bất động** của phép lan truyền: thêm một vòng xử lý không tạo thêm đỉnh có thể đến. Chu trình trong dữ liệu **không** gây lặp vô hạn vì bước ghi nhận đỉnh mới có loại trùng.

## 4. Điểm bất động: định nghĩa và tính đúng

### 4.1. Điểm bất động không có nghĩa “chỉ chạy một lần”

Một điểm bất động của hàm `F` là giá trị `X*` thỏa:

\[
F(X^*)=X^*
\]

Điều đó diễn tả **trạng thái ổn định theo quy tắc F**, chứ không phải node/operator chỉ được kích hoạt một lần. Một node trong dataflow có thể được chạy nhiều lần để đưa trạng thái tiến dần đến `X*`.

Ví dụ, mọi tập chứa đủ các đỉnh mà `A` có thể đến và còn chứa thêm đỉnh không liên quan cũng có thể là một điểm bất động của phép `F(R)=R ∪ S ∪ succ(R)` tùy đồ thị. Nhưng ta muốn **điểm bất động bé nhất** (*least fixed point*) theo quan hệ `⊆`: tập nhỏ nhất thỏa quy tắc và chứa các seed, không thêm những đỉnh không chứng minh được là có thể đến.

### 4.2. Vì sao lặp từ tập seed cho kết quả đúng trong ví dụ?

Không gian trạng thái là tập lũy thừa `𝒫(V)`, có thứ tự từng phần theo `⊆`. Phép `F` trong bài toán này có hai tính chất:

- **Đơn điệu (monotone):** nếu `X ⊆ Y` thì `F(X) ⊆ F(Y)`. Khi biết thêm các đỉnh nguồn, ta không mất đi các đỉnh đã suy ra.
- **Mở rộng (inflationary):** `X ⊆ F(X)`. Mỗi lượt giữ kết quả cũ và chỉ thêm kết quả mới.

Với `V` hữu hạn, chuỗi `R₀ ⊆ R₁ ⊆ R₂ ⊆ ...` không thể thêm đỉnh mới mãi, nên ổn định sau hữu hạn lượt. Bắt đầu từ `R₀=S` (hoặc từ `∅` rồi áp dụng `F` để có `S`) cho **điểm bất động bé nhất** chứa `S`.

**Điều kiện phạm vi:** lập luận trên dựa vào tập đỉnh hữu hạn và phép biến đổi đơn điệu/mở rộng. Với miền vô hạn, vòng lặp có thể tăng mãi mà không dừng, chẳng hạn `0 → 1 → 2 → 3 → ...`. Với phép biến đổi không đơn điệu, quá trình có thể dao động; không được mặc định mọi dataflow có feedback đều tự hội tụ.

### 4.3. Tính đơn điệu và thao tác phủ định

Trong truy vấn “các đỉnh có thể đến”, **thêm cạnh** chỉ có thể giữ nguyên hoặc làm tăng tập đỉnh đến được. Đây là một loại truy vấn đơn điệu trên dữ liệu cạnh khi chỉ có cập nhật thêm.

Ngược lại, điều kiện “chọn người dùng **chưa từng** mua hàng” có thể mất kết quả khi xuất hiện giao dịch mua mới. Quy tắc phủ định, xóa dữ liệu và một số phép tổng hợp không có tính đơn điệu theo cùng thứ tự tập hợp. Muốn đưa các phép này vào một mô hình lặp có điểm bất động, cần định nghĩa rõ thời điểm dữ liệu hoàn chỉnh, lớp phân tầng (stratification), phiên bản trạng thái hoặc ngữ nghĩa cập nhật tương ứng.

### 4.4. Hội tụ chính xác và hội tụ gần đúng

Với bài toán tập hợp hữu hạn, tiêu chí dừng **chính xác** là không có phần tử mới. Với bài toán số thực như PageRank, tối ưu lặp hoặc giải hệ phương trình, ta thường dùng **hội tụ gần đúng**, ví dụ:

\[
\lVert x_{k+1}-x_k\rVert < \varepsilon
\]

hoặc kiểm tra phần dư `||F(xₖ) − xₖ||`, tùy thuật toán. Cần nêu rõ ngưỡng `ε`, chuẩn đo, giới hạn lượt, độ chính xác số và điều kiện hội tụ của thuật toán. **Thay đổi nhỏ giữa hai lượt không tự bảo đảm nghiệm đúng**; một thuật toán có thể dao động, hội tụ rất chậm hoặc dừng ở một kết quả không đạt yêu cầu.

## 5. Ba cách hiện thực vòng lặp

### 5.1. Lặp toàn phần (naive/full recomputation)

Ở mỗi lượt, tính lại `succ(Rₖ)` trên **toàn bộ** tập đã khám phá:

```text
R = {A}
repeat:
    candidate = R ∪ succ(R)
    if candidate == R:
        break
    R = candidate
```

Cách này dễ hiểu và thuận tiện để chứng minh tính đúng, nhưng cùng một đỉnh đã biết có thể bị quét nhiều lượt. Khi đồ thị lớn và mỗi lượt chỉ có ít đỉnh mới, chi phí lặp lại trở nên đáng kể.

### 5.2. Lặp theo phần thay đổi (delta / semi-naive)

Thay vì mở rộng từ mọi đỉnh trong `Rₖ`, chỉ mở rộng từ các đỉnh **mới được tìm thấy ở lượt trước** `Δₖ` (*delta/frontier*):

\[
\begin{aligned}
R_0 &= S,\quad \Delta_0=S\\
\Delta_{k+1} &= \operatorname{succ}(\Delta_k)\setminus R_k\\
R_{k+1} &= R_k\cup\Delta_{k+1}
\end{aligned}
\]

Khi `Δ` trống, không còn đỉnh mới để lan truyền. Các giá trị trùng do nhiều đường đi được loại bằng phép trừ tập hợp.

```mermaid
flowchart LR
    S["Seeds"] --> R["State: R, frontier Δ"]
    E[("Edges")] --> X["Expand neighbors of Δ"]
    R --> X
    X --> N["Δ mới = ứng viên trừ R"]
    N --> U["Hợp Δ mới vào R"]
    U --> Q{"Δ mới rỗng?"}
    Q -- "Không" --> R
    Q -- "Có" --> O["Điểm bất động"]
```

Lược đồ lượt cho ví dụ:

| `k` | `Δₖ` được xử lý | `Rₖ` trước mở rộng | `Δₖ₊₁` |
| ---: | --- | --- | --- |
| 0 | `{A}` | `{A}` | `{B, C}` |
| 1 | `{B, C}` | `{A, B, C}` | `{D, E}` |
| 2 | `{D, E}` | `{A, B, C, D, E}` | `{F}` |
| 3 | `{F}` | `{A, B, C, D, E, F}` | `∅` |

Với bài toán reachability từ **một nguồn** và cấu trúc adjacency list phù hợp, mỗi đỉnh được đưa vào worklist tối đa một lần và các cạnh đi ra của nó được duyệt một lần; độ phức tạp thông thường là `O(|V| + |E|)` trên phần đồ thị đã duyệt. Đó là tính chất của thuật toán thăm đồ thị với visited set, không phải cam kết hiệu năng chung cho mọi phép tính điểm bất động hoặc mọi runtime phân tán.

### 5.3. Worklist và lịch bất đồng bộ

**Worklist** chứa các phần tử công việc chưa lan truyền xong. Scheduler có thể lấy từng phần tử và cập nhật trạng thái ngay; vì vậy không cần mọi worker cùng đợi một rào cản ở cuối lượt.

| Mô hình | Cách tiến triển | Điểm mạnh | Vấn đề phải giải quyết |
| --- | --- | --- | --- |
| **Lặp đồng bộ theo lượt** (*bulk synchronous*) | Chốt `Δₖ`, xử lý, tạo `Δₖ₊₁`, rồi sang lượt mới | Dễ hiểu, dễ kiểm soát phụ thuộc theo vòng | Chi phí barrier, worker chậm làm chờ cả lượt |
| **Worklist bất đồng bộ** | Phần tử mới đủ điều kiện được xử lý ngay | Khai thác công việc phát sinh, có thể giảm chờ | Đồng bộ trạng thái, trùng lặp, phát hiện hội tụ toàn cục |
| **Lặp theo delta** | Tập trung vào đầu ra mới thay vì tính lại toàn bộ | Giảm tính toán trùng trên dữ liệu ít thay đổi | Cần lưu `R`, `Δ`, tính phần chênh lệch đúng và xử lý update |

Hai chiều **đồng bộ/bất đồng bộ** và **toàn phần/delta** là hai lựa chọn khác nhau: một thuật toán delta vẫn có thể chạy theo superstep, và một worklist bất đồng bộ vẫn có thể phát sinh nhiều tính toán không cần thiết nếu thiếu dedup.

## 6. Tính toán gia tăng: đầu vào thay đổi sau khi đã hội tụ

Đến đây ta đã **hội tụ trên snapshot đầu vào**. Một vấn đề khác xuất hiện khi dữ liệu nguồn thay đổi: ví dụ hệ thống thêm cạnh mới vào đồ thị đang chạy. Ta có thể tính lại mọi thứ, hoặc chỉ xử lý phần bị ảnh hưởng.

Phân biệt hai khái niệm dễ bị gọi chung là “incremental”:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Delta iteration trong một lần tính** | Vòng kế tiếp cần tính phần nào mới so với vòng trước? | Mở rộng `Δ = {D, E}` để tìm `F` |
| **Incremental maintenance giữa các lần cập nhật** | Khi **input đổi**, đầu ra cũ phải cập nhật thế nào? | Thêm cạnh `D → G` chỉ mở rộng vùng `G` và các đỉnh đi từ `G` |

Hai kỹ thuật có thể kết hợp: sau khi một thay đổi đầu vào tạo delta mới, tiếp tục **lan truyền delta đến điểm bất động mới**.

### 6.1. Thêm cạnh: trường hợp tương đối đơn giản

Giả sử đã tính được `R* = {A,B,C,D,E,F}`. Ta thêm hai cạnh mới:

```text
G → H
D → G
```

Vì `D` đã có thể đến từ `A`, cạnh `D → G` tạo một đỉnh mới `G`; từ `G → H` tiếp tục tạo `H`. Kết quả mới là `{A,B,C,D,E,F,G,H}`. Không cần quét lại đường đi từ `A`, `B`, `C`, `E`, `F` vì quan hệ đã biết của chúng không đổi.

Nếu thêm cạnh `B → C` mà cả `B` và `C` đều đã nằm trong `R*`, tập reachability **không đổi**. Thuật toán vẫn ghi nhận cạnh mới để lần cập nhật về sau có thể dùng, nhưng không cần phát lại toàn bộ đầu ra chỉ vì một cạnh được thêm.

### 6.2. Xóa cạnh và sửa dữ liệu: không thể chỉ cộng delta dương

Ở đồ thị ban đầu, `C → E` là đường duy nhất để đến `E`, và `E → F` là đường duy nhất để đến `F`. Nếu **xóa `C → E`**, cả `E` lẫn `F` phải **biến mất** khỏi tập có thể đến từ `A`. Một thuật toán chỉ biết hợp thêm tập đỉnh (`R = R ∪ Δ`) sẽ cho kết quả sai vì nó **không có cơ chế rút lại** những kết quả đã suy ra.

Ngược lại, xóa `B → D` không làm `D` mất khả năng đến vì vẫn còn `A → C → D`. Khi rút một sự kiện, cần xét **các đường chứng minh/nguồn hỗ trợ còn lại**, không thể xóa mù mọi kết quả từng phụ thuộc vào nó.

Những cách xử lý thường gặp gồm:

- **Tính lại** toàn bộ hoặc vùng bị ảnh hưởng khi có thao tác xóa.
- Ghi **provenance**, tham chiếu/đếm hỗ trợ hoặc cấu trúc phụ thuộc để biết đầu ra nào còn được chứng minh; phải xử lý cẩn thận với suy diễn có chu trình vì hỗ trợ vòng có thể tạo đếm tự duy trì giả.
- Dùng hệ **incremental view maintenance** có khả năng phát các thay đổi âm/dương (*retractions*), cập nhật trạng thái và lan truyền tới điểm bất động mới.
- Chọn mô hình dữ liệu **append-only** khi phù hợp để đơn giản hóa ngữ nghĩa, nhưng vẫn phải giải quyết trùng dữ liệu và phạm vi lưu trữ.

### 6.3. Delta của phép tổng hợp cũng có thể âm

Ví dụ kết quả tổng doanh thu ngày `06/12` là `110`. Nếu thêm giao dịch hợp lệ `+30`, tổng mới là `140`. Nếu sau đó sửa một giao dịch đã tính từ `50` thành `70`, hệ cập nhật gia tăng cần biểu diễn **rút đóng góp cũ `-50` và thêm đóng góp mới `+70`**, đưa tổng lên `160`.

```text
Tổng cũ:          110
Thêm giao dịch:   +30   → 140
Sửa 50 thành 70: -50, +70 → 160
```

Trên các operator như `sum` hoặc `count`, delta có thể được gộp khá trực tiếp nếu khóa, phiên bản và ngữ nghĩa xóa được xác định. Với `min/max`, `distinct`, `join` nhiều-nhiều, vòng lặp suy diễn hoặc window streaming, thay đổi âm có thể yêu cầu trạng thái/truy nguyên phức tạp hơn.

## 7. Ví dụ Java 17: điểm bất động với worklist và cập nhật thêm cạnh

Chương trình sau minh họa cả hai việc: **tìm tập đỉnh có thể đến cho snapshot ban đầu**, rồi **mở rộng gia tăng** khi thêm cạnh mới. Mỗi đỉnh mới được đưa vào hàng đợi một lần trong đời đối tượng. `LinkedHashSet` loại giá trị trùng và giúp thứ tự hiển thị dễ quan sát.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalReachability {
    private final Map<String, Set<String>> outgoing = new LinkedHashMap<>();
    private final Set<String> reached = new LinkedHashSet<>();
    private final Deque<String> worklist = new ArrayDeque<>();

    public void addSeed(String vertex) {
        if (reached.add(vertex)) {
            worklist.addLast(vertex);
        }
    }

    // Chỉ hỗ trợ THÊM cạnh. Nếu nguồn đã reachable,
    // đích mới được đưa vào worklist để lan truyền tiếp.
    public void addEdge(String from, String to) {
        boolean isNewEdge = outgoing
            .computeIfAbsent(from, ignored -> new LinkedHashSet<>())
            .add(to);
        if (isNewEdge && reached.contains(from) && reached.add(to)) {
            worklist.addLast(to);
        }
    }

    public void converge() {
        while (!worklist.isEmpty()) {
            String vertex = worklist.removeFirst();
            for (String next : outgoing.getOrDefault(vertex, Set.of())) {
                if (reached.add(next)) {
                    worklist.addLast(next);
                }
            }
        }
    }

    public Set<String> result() {
        return new LinkedHashSet<>(reached);
    }

    public static void main(String[] args) {
        IncrementalReachability graph = new IncrementalReachability();
        graph.addEdge("A", "B");
        graph.addEdge("A", "C");
        graph.addEdge("B", "D");
        graph.addEdge("C", "D");
        graph.addEdge("C", "E");
        graph.addEdge("D", "B"); // Chu trình B -> D -> B
        graph.addEdge("E", "F");

        graph.addSeed("A");
        graph.converge();
        System.out.println("Ban dau: " + graph.result());
        // Ban dau: [A, B, C, D, E, F]

        // Bổ sung hai cạnh khi đã có kết quả ổn định.
        graph.addEdge("G", "H");
        graph.addEdge("D", "G");
        graph.converge();
        System.out.println("Sau cap nhat: " + graph.result());
        // Sau cap nhat: [A, B, C, D, E, F, G, H]
    }
}
```

**Giải thích từng bước:**

1. Lúc thêm cạnh ban đầu, `reached` đang rỗng nên chưa có đỉnh nào được đưa vào worklist.
2. `addSeed("A")` đưa `A` vào hàng đợi. `converge()` mở rộng lần lượt tới `B`, `C`, `D`, `E`, `F`. Khi đi qua cạnh `D → B`, `reached.add("B")` trả về `false` nên không tạo vòng lặp vô hạn.
3. Sau khi ổn định, thêm `G → H` chưa tạo thay đổi vì `G` chưa reachable. Thêm `D → G` tạo `G` mới, đưa `G` vào hàng đợi. Lượt `converge()` kế tiếp xử lý `G → H`, bổ sung `H`, rồi dừng.
4. Nếu thêm lại một cạnh giống hệt, `Set` của adjacency không tăng nên không phát sinh công việc trùng.

**Giới hạn của mã:** chương trình dùng một luồng, chỉ chấp nhận **thêm seed/cạnh** và giữ toàn bộ trạng thái trong bộ nhớ. Nó **không hỗ trợ xóa cạnh, xóa seed, cập nhật trạng thái đồng thời hoặc khôi phục sau crash**. Muốn chạy phân tán, cần xác định cách partition, lưu trạng thái bền vững, phát lại sau lỗi, dedup, backpressure và điều kiện kết thúc toàn cục; không thể chỉ thay `Deque` bằng hàng đợi mạng rồi suy rằng semantics giữ nguyên.

## 8. Ví dụ SQL: đệ quy tính bao đóng bắc cầu

Một cách khai báo bài toán reachability là dùng **recursive common table expression**. Ví dụ sau dành cho PostgreSQL, chạy trên bảng `edges` gồm các cạnh có hướng:

```sql
CREATE TABLE edges (
    src text NOT NULL,
    dst text NOT NULL
);

INSERT INTO edges (src, dst) VALUES
    ('A', 'B'), ('A', 'C'), ('B', 'D'), ('C', 'D'),
    ('C', 'E'), ('D', 'B'), ('E', 'F');

WITH RECURSIVE reachable(node) AS (
    SELECT 'A'::text
    UNION
    SELECT e.dst
    FROM edges AS e
    JOIN reachable AS r ON e.src = r.node
)
SELECT node FROM reachable ORDER BY node;
```

Kết quả truy vấn:

```text
node
----
A
B
C
D
E
F
```

Phần không đệ quy tạo seed `A`. Phần đệ quy lấy đỉnh kề của những đỉnh đã tìm được. `UNION` loại trùng các hàng `(node)` qua các lượt, giúp truy vấn dừng trên đồ thị **hữu hạn** dù có cạnh `B → D → B`. Nếu thay bằng `UNION ALL` mà không có cơ chế chống chu trình/điều kiện dừng khác, các đường đi qua chu trình có thể tiếp tục sinh các hàng trùng vô hạn.

**Hai phân biệt quan trọng:**

- CTE trên tính reachability tại **lần thực thi truy vấn**. Khi bảng `edges` thay đổi, chạy lại truy vấn là **tính lại từ dữ liệu hiện hành**; SQL ở đây không tự duy trì kết quả gia tăng giữa các lần cập nhật.
- Cách engine thực thi đệ quy qua tập hàng trung gian là chi tiết triển khai SQL. Đừng đồng nhất từ khóa `WITH RECURSIVE` với một task runtime, một luồng hay một broker message duy nhất.

## 9. Vòng lặp trong streaming và hệ phân tán

### 9.1. Đóng vòng phản hồi cần trạng thái và ngữ nghĩa tiến triển

Một thiết kế có feedback thường gồm các thành phần:

```mermaid
flowchart LR
    I["Input / thay đổi"] --> P["Operator xử lý"]
    P --> N["Loại trùng, chọn delta"]
    N --> C["State / checkpoint"]
    C --> Q{"Còn công việc mới?"}
    Q -- "Có" --> P
    Q -- "Không" --> O["Kết quả nhất quán"]
```

Trong hệ streaming, một feedback loop không được giả định kết thúc chỉ vì tại một thời điểm không nhận được record mới: các record khác có thể đang truyền qua network hoặc nguồn chưa phát xong. Thường cần **thông tin về epoch/lượt, trạng thái công việc đang bay, tiến trình của các nguồn và thông báo hoàn tất** để xác định một vòng đã hội tụ.

**Watermark không tự đồng nghĩa với điểm bất động.** Watermark chủ yếu hỗ trợ suy luận về tiến triển theo **event time** trong một mô hình stream có time semantics cụ thể. Nó không tự chứng minh rằng mọi cập nhật đệ quy, mọi thông điệp đang truyền và mọi tác động đang chờ đã kết thúc.

### 9.2. Backpressure và dữ liệu trùng tác động thế nào?

Nếu mỗi cập nhật sinh nhiều cập nhật mới, vòng feedback có thể khuếch đại tải. Chẳng hạn một đỉnh có hàng chục nghìn hàng xóm; nếu không dedup, cùng một đỉnh được phát lại qua nhiều đường, khiến worklist và queue tăng nhanh. Trong hệ thống streaming hoặc phân tán, cần:

- **Giới hạn lượng công việc đang chờ** bằng cơ chế demand/backpressure, quota hoặc queue có giới hạn tùy runtime.
- **Loại trùng theo danh tính phù hợp**, bao gồm khóa đỉnh/khóa kết quả và phạm vi phiên tính toán.
- **Phân vùng trạng thái theo khóa** để tránh hai worker cùng cập nhật một khóa mà không có quy tắc nhất quán.
- **Checkpoint và replay** trạng thái cần thiết, bảo đảm các bản ghi được phát lại không nhân đôi tác động nghiệp vụ.
- **Đo tiến triển**, ví dụ số phần tử mới mỗi lượt, kích thước frontier, số phần tử đã xử lý, độ trễ và số message còn in-flight.

Trong `CompletableFuture`, có thể diễn đạt một **lượt** bằng các future và tạo future mới ở vòng kế tiếp, nhưng không có vòng feedback hay cơ chế dừng toàn cục tự động. Với Reactive Streams, `request(n)` giúp điều tiết phần tử downstream muốn nhận nhưng không tự tạo điểm bất động, dedup hoặc lưu trạng thái qua restart. Các mô hình dataflow lặp phân tán thường phải bổ sung những cơ chế này ở tầng runtime hoặc ứng dụng.

### 9.3. Retry và tính đúng của điểm bất động

Khi một task thất bại và chạy lại, cùng một delta có thể được xử lý lại. Với kết quả dạng **set** và thao tác `R = R ∪ Δ`, áp dụng lại delta cũ không làm đổi tập kết quả nhờ tính idempotent của phép hợp. Tuy nhiên, nếu mỗi phần tử gây một thao tác ngoài hệ thống như `INSERT`, gửi email hoặc trừ tiền, xử lý lại có thể tạo tác động trùng nếu sink không được thiết kế riêng.

Điểm bất động của **trạng thái logic** và exactly-once của **side effect** là hai yêu cầu khác nhau. Một runtime có checkpoint nhất quán cho trạng thái operator vẫn cần cơ chế transaction/idempotency để đảm bảo việc ghi ra ngoài phù hợp yêu cầu nghiệp vụ.

## 10. Chi phí và những bẫy thiết kế

| Hiện tượng | Nguyên nhân thường gặp | Cách phân tích/khắc phục |
| --- | --- | --- |
| Vòng lặp chạy mãi trên đồ thị có chu trình | Không lưu `visited`/dedup hoặc công thức trạng thái không hội tụ | Xác định khóa trạng thái, phép hợp, điều kiện dừng và vòng phản hồi |
| Mỗi lượt chậm hơn đáng kể | Quét toàn bộ trạng thái thay vì mở rộng delta | Dùng worklist, semi-naive evaluation hoặc incremental maintenance phù hợp |
| Dừng sai trong hệ phân tán | Một worker rỗng queue nhưng message đang in-flight | Phát hiện quiescence/termination toàn cục, quản lý epoch và barrier |
| Thêm ít dữ liệu nhưng tính lại cả pipeline | Không lưu kết quả trung gian/phụ thuộc | Duy trì trạng thái và cập nhật delta theo phần bị ảnh hưởng |
| Xóa dữ liệu nhưng kết quả cũ không biến mất | Thuật toán chỉ hỗ trợ chèn và hợp tập | Retraction/provenance hoặc tính lại vùng ảnh hưởng |
| Tạo ngày càng nhiều task/message trùng | Nhiều đường suy diễn cùng một kết quả | Dedup trước khi feedback, quản lý state và backpressure |
| Hội tụ số dừng quá sớm | Ngưỡng `ε` không gắn với độ chính xác yêu cầu | Kiểm tra residual, sai số, giới hạn lượt và điều kiện toán học |
| Một partition trở thành điểm nghẽn | Skew khóa hoặc điểm nối fan-in quá lớn | Đo throughput, phân vùng lại, kết hợp cục bộ khi toán tử cho phép |

**Chú ý chi phí lưu trữ:** duy trì đầy đủ quan hệ phụ thuộc ở cấp bản ghi để hỗ trợ xóa chính xác có thể rất tốn bộ nhớ. Hệ thống thực tế cân nhắc giữa lưu lineage/provenance, chỉ lưu state tổng hợp, dùng checkpoint hay tính lại có chọn lọc. Một thuật toán tối ưu cho append-only không nhất thiết tốt khi thường xuyên xóa/sửa dữ liệu.

## 11. Chọn mô hình theo yêu cầu

| Bài toán | Mô hình thường phù hợp | Điều cần xác định |
| --- | --- | --- |
| Tìm tất cả đỉnh có thể đến trong đồ thị tĩnh | Fixed point bằng BFS/worklist hoặc recursive query | Dedup và giới hạn miền dữ liệu |
| Tìm bao đóng bắc cầu trên nhiều nguồn | Iterative relation computation, semi-naive evaluation | Tập cặp nguồn-đích có thể lớn, định danh kết quả và join |
| Tính PageRank, lan truyền điểm hoặc tối ưu số | Lặp số gần đúng | Quy tắc cập nhật, chuẩn hội tụ, damping/điều kiện ổn định |
| Đồ thị liên tục được thêm cạnh | Incremental reachability với delta dương | Trạng thái bền vững và cách phát thay đổi mới |
| Đồ thị có thêm, sửa, xóa cạnh | Incremental view maintenance có retractions hoặc recomputation | Phụ thuộc, provenance, đồng bộ phiên bản |
| Tổng hợp stream theo window | Stateful incremental aggregation | Event time, watermark, late data, update/retraction |
| Feedback phân tán nhiều worker | Runtime hỗ trợ iteration/progress hoặc worklist nhất quán | Quiescence, checkpoint, dedup, backpressure, partition |

## 12. Bài tập thực hành

**Bài 1 — Reachability và điểm bất động.** Với đồ thị ở mục 3, bắt đầu từ `A` và viết `R₀`, `Δ₀`, `Δ₁`, `Δ₂`, `Δ₃`, `Δ₄`. Giải thích vì sao cạnh `D → B` không làm thuật toán lặp vô hạn. Xác định tập điểm bất động bé nhất.

**Bài 2 — Thêm cạnh gia tăng.** Sau khi đã hội tụ, thêm cạnh `G → H` rồi `D → G`. Cho biết delta đầu tiên được kích hoạt sau khi thêm `D → G`, những đỉnh mới nào được khám phá, và vì sao không cần xử lý lại tất cả các cạnh cũ.

**Bài 3 — Xóa cạnh và chứng minh phụ thuộc.** Trở về đồ thị ban đầu. Nếu xóa `C → E`, những đỉnh nào không còn đến được? Nếu xóa `B → D` thì `D` còn đến được không? Tại sao một cơ chế chỉ có `R = R ∪ Δ` không trả lời được đầy đủ hai trường hợp này?

**Bài 4 — Điểm bất động gần đúng.** Giả sử một thuật toán lặp số cho các giá trị `x₀=0`, `x₁=1`, `x₂=0`, `x₃=1`, ... Dù số bước tăng, trạng thái có hội tụ không? Nếu dùng `|xₖ₊₁ − xₖ| < 0.01`, thuật toán có thể dừng theo tiêu chí này không? Cần làm gì nếu mô hình không bảo đảm hội tụ?

**Bài 5 — Streaming và phân tán.** Một worker báo worklist rỗng, nhưng worker khác còn đang gửi delta qua mạng. Có được công bố điểm bất động chưa? Nêu ít nhất ba thông tin/điều kiện cần xem trước khi kết luận. Phân biệt vai trò của backpressure với điều kiện kết thúc.

### Gợi ý đối chiếu

- **Bài 1:** `R₀={A}`, `Δ₀={A}`, `Δ₁={B,C}`, `Δ₂={D,E}`, `Δ₃={F}`, `Δ₄=∅`; điểm bất động bé nhất chứa seed là `{A,B,C,D,E,F}`. `B` đã được ghi nhận trước khi xét `D → B` nên không thêm lại.
- **Bài 2:** cạnh `G → H` tự nó chưa làm gì vì `G` chưa reached; cạnh `D → G` tạo delta `{G}`, tiếp đến `{H}`, rồi `∅`. Những nhánh đã ổn định không cần tính lại.
- **Bài 3:** xóa `C → E` làm mất `E` và `F`; xóa `B → D` vẫn còn đường `A → C → D`. Xóa đòi hỏi rút lại các kết quả mất hết đường chứng minh.
- **Bài 4:** chuỗi dao động `0,1,0,1,...` không hội tụ; hiệu tuyệt đối giữa hai lượt luôn bằng `1`, nên ngưỡng `0.01` không đạt. Cần kiểm tra tính chất thuật toán, thêm điều kiện phát hiện không hội tụ hoặc giới hạn số lượt và báo trạng thái không đạt.
- **Bài 5:** chưa thể kết luận; cần chắc chắn không còn frontier ở mọi worker, không còn message in-flight, nguồn/lượt hiện hành đã hoàn tất theo giao thức progress, và trạng thái cập nhật nhất quán. Backpressure điều tiết tốc độ/áp lực tải, còn termination detection chứng minh công việc đã kết thúc.

## 13. Ghi nhớ

- **Lặp** đưa đầu ra mới quay về phép biến đổi để tiếp tục suy ra kết quả.
- **Điểm bất động** là trạng thái không đổi theo phép biến đổi; với bài toán tập hợp hữu hạn, đơn điệu và mở rộng, lặp từ seed cho điểm bất động bé nhất chứa seed.
- **Delta/worklist** chỉ xử lý phần mới, giảm quét lại dữ liệu cũ trong quá trình hội tụ.
- **Tính toán gia tăng giữa các cập nhật** giữ kết quả đã có và lan truyền các thay đổi đầu vào; thao tác xóa/sửa cần ngữ nghĩa rút lại phù hợp.
- **Trong hệ phân tán**, kết luận hội tụ cần xét cả công việc đang truyền, đồng bộ trạng thái, dedup, checkpoint và backpressure.

Khi thiết kế một dataflow có vòng phản hồi, hãy ghi rõ **trạng thái, phép cập nhật, độ đơn điệu, đơn vị delta và điều kiện kết thúc**. Những lựa chọn đó quyết định tính đúng của kết quả, chi phí xử lý và khả năng vận hành khi dữ liệu thay đổi.
