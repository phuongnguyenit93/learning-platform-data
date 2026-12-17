# Resolution và nguyên lý chứng minh bằng phản chứng

Giả sử một hệ thống quản lý đơn hàng lưu các quy tắc: **“Nếu đơn đã thanh toán thì có thể xử lý”**, **“Nếu có thể xử lý thì hệ thống gửi xác nhận”**, cùng một sự kiện **“Đơn A đã thanh toán”**. Hệ thống có thể suy ra **“Đơn A được gửi xác nhận”** hay không? Nếu có, làm sao đưa ra một chuỗi bước đủ rõ để người khác kiểm tra kết luận?

**Resolution** (phép phân giải) là một quy tắc suy diễn logic đặc biệt hữu ích để trả lời câu hỏi trên. Nó kết hợp với **chứng minh bằng phản chứng** (*proof by contradiction*, chính xác hơn ở đây là *refutation proof*) để kiểm tra xem tri thức đã biết có bắt buộc dẫn tới kết luận cần chứng minh không. Thay vì thử liệt kê mọi khả năng một cách thủ công, ta chuyển các công thức thành những **mệnh đề tuyển** (*clauses*), liên tục phân giải các cặp literal đối nhau, và tìm **mệnh đề rỗng** biểu thị mâu thuẫn.

Bài học thuộc chương **Tri thức và suy luận** của module **AI_MACHINE_LEARNING**. Phạm vi module là chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Resolution cho thấy cách tiếp cận **suy luận ký hiệu từ các quy tắc rõ ràng**, có thể dùng riêng hoặc phối hợp với tìm kiếm, hệ chuyên gia và mô hình học máy khi xây dựng hệ thống AI.

Sau bài này, bạn có thể:

- Phân biệt **đúng theo dữ liệu tri thức** (`KB\models\alpha`) với **suy diễn bằng quy tắc** (`KB\vdash\alpha`).
- Nhận diện literal, clause, dạng chuẩn hội **CNF** và mệnh đề rỗng.
- Áp dụng đúng quy tắc resolution và giải thích vì sao quy tắc đó bảo toàn tính đúng.
- Chứng minh một kết luận bằng cách thêm phủ định của nó rồi suy ra mâu thuẫn.
- Theo dõi quá trình phân giải, kiểm tra một kết luận không suy ra được bằng **phản mô hình**.
- Hiểu cách resolution mở rộng sang logic vị từ nhờ phép **hợp nhất (unification)** và giới hạn của việc tự động hóa.

## 1. Tri thức, suy luận và hai cách nói “chứng minh”

Trong logic hình thức, **cơ sở tri thức (knowledge base, KB)** là tập các công thức biểu diễn sự kiện và quy tắc. Ví dụ:

```text
P: Đơn A đã thanh toán.
X: Đơn A có thể xử lý.
C: Hệ thống gửi xác nhận cho đơn A.

P → X     Nếu đã thanh toán thì có thể xử lý.
X → C     Nếu có thể xử lý thì gửi xác nhận.
P         Đơn A đã thanh toán.
```

Ta muốn xác minh câu hỏi: **KB có buộc `C` đúng không?**

### 1.1. Hệ quả logic (*entailment*)

Ký hiệu:

$$
KB\models\alpha
$$

đọc là **KB kéo theo về mặt ngữ nghĩa mệnh đề `\alpha`**. Nghĩa là trong **mọi cách gán giá trị đúng/sai khiến toàn bộ KB đúng**, `\alpha` cũng đúng. Một cách gán giá trị đúng/sai cho tất cả biến mệnh đề được gọi là **mô hình (model)** khi nó thỏa KB.

Không được suy ra `KB\models\alpha` chỉ vì `\alpha` nghe hợp lý, thường đúng trong thực tế hoặc “chưa thấy trường hợp phản đối”. Điều kiện là **mọi mô hình của KB** đều thỏa `\alpha`.

### 1.2. Suy diễn theo quy tắc (*derivation*)

Ký hiệu:

$$
KB\vdash\alpha
$$

nghĩa là tồn tại một **chuỗi bước suy diễn hợp lệ** từ KB đến `\alpha` trong hệ chứng minh đang xét. Mỗi bước phải được quy tắc cho phép và có thể kiểm tra.

- **Tính đúng đắn (soundness)**: nếu suy diễn ra `\alpha` thì `KB\models\alpha`; quy tắc không sinh kết luận sai từ những tiền đề đúng.
- **Tính đầy đủ (completeness)**: nếu `KB\models\alpha` thì hệ chứng minh có thể tạo ra bằng chứng thích hợp, theo đúng phạm vi và chiến lược tìm kiếm được giả định.

Hai khái niệm quan trọng khác:

| Khái niệm | Định nghĩa | Minh họa |
| --- | --- | --- |
| **Khả thỏa (satisfiable)** | Có ít nhất một mô hình thỏa tất cả công thức | `P\lor Q` thỏa khi `P` đúng |
| **Bất khả thỏa (unsatisfiable)** | Không có mô hình nào thỏa tất cả công thức | `P\land\neg P` |
| **Hằng đúng (valid/tautology)** | Công thức đúng với mọi cách gán | `P\lor\neg P` |
| **Mâu thuẫn** | Các ràng buộc không thể cùng đúng | `P` và `\neg P` đồng thời |

**Lưu ý:** “KB không chứng minh được `\alpha`” chưa tự động có nghĩa `\neg\alpha` đúng. Có thể KB thiếu thông tin để xác quyết cả hai.

## 2. Vì sao chứng minh bằng phản chứng dùng được với resolution?

Trong logic cổ điển, đối với một kết luận `\alpha`:

$$
\boxed{KB\models\alpha\quad\Longleftrightarrow\quad
KB\land\neg\alpha\text{ bất khả thỏa}.}
$$

Để hiểu tương đương này, giả sử `KB\models\alpha`. Nếu tồn tại một mô hình làm cả KB và `\neg\alpha` đúng, mô hình ấy vừa bắt buộc `\alpha` đúng (theo hệ quả logic) vừa làm `\alpha` sai (theo `\neg\alpha`) — mâu thuẫn. Ngược lại, nếu `KB\land\neg\alpha` không có mô hình, thì không có cách gán nào vừa thỏa KB vừa bác bỏ `\alpha`; vì vậy mọi mô hình của KB đều thỏa `\alpha`.

Quy trình **refutation**:

1. Viết rõ **KB** và kết luận cần chứng minh **`\alpha`**.
2. Thêm **phủ định của kết luận** `\neg\alpha` vào KB như một giả thiết tạm.
3. Chuyển các công thức trong `KB\land\neg\alpha` về **dạng chuẩn hội CNF**.
4. Dùng **resolution** sinh các mệnh đề hệ quả mới.
5. Nếu sinh được **mệnh đề rỗng** `\square`, giả thiết `\neg\alpha` dẫn đến mâu thuẫn: suy ra `KB\models\alpha`.

Sơ đồ:

```mermaid
flowchart TD
    A["Cơ sở tri thức KB"] --> C["Ghép KB và phủ định mục tiêu"]
    B["Mục tiêu alpha"] --> D["Lấy phủ định: not alpha"]
    D --> C
    C --> E["Chuyển về các clause dạng CNF"]
    E --> F["Phân giải các literal đối nhau"]
    F --> G{"Có clause rỗng?"}
    G -->|Có| H["KB kéo theo alpha"]
    G -->|Chưa| I["Tiếp tục hoặc xét khả thỏa"]
```

**Cần phân biệt hai kết quả:** tìm thấy clause rỗng là một **chứng cứ hữu hạn của bất khả thỏa**. Nếu mới chạy vài bước mà chưa tìm thấy clause rỗng, ta **chưa được** kết luận câu hỏi sai. Với logic mệnh đề hữu hạn, việc tạo hết các clause khác nhau cho phép quyết định không suy ra được; với logic vị từ bậc nhất nói chung, quá trình tìm kiếm có thể không kết thúc.

## 3. Ngôn ngữ để viết resolution

### 3.1. Literal, clause và CNF

**Literal** là biến mệnh đề `P` hoặc phủ định của nó `\neg P`. Hai literal `P` và `\neg P` là **bổ sung/đối nhau** (*complementary*).

**Clause (mệnh đề tuyển)** là phép **OR** của một hoặc nhiều literal, ví dụ:

$$
P\lor\neg Q\lor R.
$$

**CNF (Conjunctive Normal Form)** là phép **AND** của các clause, ví dụ:

$$
(P\lor Q)\land(\neg P\lor R)\land(\neg R).
$$

Ta thường biểu diễn CNF dưới dạng **tập các clause**:

```text
C1 = {P, Q}
C2 = {¬P, R}
C3 = {¬R}
KB_CNF = {C1, C2, C3}
```

Trong biểu diễn tập, các phần tử **trong một clause** được nối bằng OR; các **clause trong KB** được nối bằng AND. Thứ tự literal không ảnh hưởng ý nghĩa vì OR và AND có tính giao hoán.

| Ký hiệu | Nghĩa | Có tự mâu thuẫn không? |
| --- | --- | --- |
| `\{P\}` | Clause đơn vị: `P` | Không |
| `\{P,\neg Q\}` | `P\lor\neg Q` | Không |
| `\{P,\neg P\}` | Luôn đúng, gọi là clause hằng đúng | Không |
| `\square=\{\}` | **Clause rỗng**, tuyển của 0 literal | **Có**, vì luôn sai |
| Tập **0 clause** | Hội của 0 điều kiện, tương ứng True | **Không** |

Hai đối tượng cuối dễ bị nhầm: **một clause rỗng** nghĩa là điều kiện bất khả thỏa; **không có clause nào** nghĩa là chưa áp đặt điều kiện gì.

### 3.2. Logic mệnh đề và logic vị từ

Trong **logic mệnh đề**, `P`, `Q`, `R` là các phát biểu trọn vẹn nhận True/False. Trong **logic vị từ bậc nhất**, có thể viết `Paid(order42)` hoặc `Paid(x)` để biểu diễn một quan hệ có tham số. Resolution cơ bản ở cấp mệnh đề dùng các cặp literal đối nhau **giống hệt nhau về biến mệnh đề**; resolution ở cấp vị từ cần **unification** để khớp các đối số.

Chúng ta sẽ làm vững cấp mệnh đề trước rồi mở rộng sang cấp vị từ.

## 4. Quy tắc resolution cơ bản

Cho hai clause:

$$
C_1=A\lor L,\qquad C_2=B\lor\neg L,
$$

trong đó `A` và `B` là tuyển của những literal còn lại (có thể rỗng). Quy tắc resolution suy ra:

$$
\frac{A\lor L\qquad B\lor\neg L}{A\lor B}.
$$

Clause mới `A\lor B` gọi là **resolvent**, được tạo bằng cách bỏ một cặp literal đối nhau rồi hợp các literal còn lại.

**Ví dụ 1:**

$$
\frac{P\lor Q\qquad\neg P\lor R}{Q\lor R}.
$$

**Ví dụ 2 — phân giải với clause đơn vị:**

$$
\frac{\neg P\lor Q\qquad P}{Q}.
$$

**Ví dụ 3 — hai clause đơn vị đối nhau:**

$$
\frac{P\qquad\neg P}{\square}.
$$

Không được phân giải `P\lor Q` với `P\lor R` bằng cách “xóa `P`”: hai vế đều có `P` **cùng dấu**, không phải cặp bổ sung.

### 4.1. Vì sao quy tắc là sound?

Giả sử **cả hai clause cha đều đúng** trong một cách gán:

- Nếu `L` đúng, literal `\neg L` sai. Để `B\lor\neg L` đúng, phần `B` phải đúng.
- Nếu `L` sai, literal `L` không làm `A\lor L` đúng. Vì thế phần `A` phải đúng.

Ở cả hai trường hợp, `A\lor B` đúng. Do đó:

$$
(A\lor L)\land(B\lor\neg L)\models A\lor B.
$$

Mỗi bước resolution chỉ suy ra hệ quả của các clause cha. Nếu liên tục phân giải mà tới `\square` (False), ta đã chứng minh các clause đầu vào **không thể cùng đúng**.

### 4.2. Một cặp clause có thể có nhiều resolvent

Ví dụ:

$$
C_1=P\lor Q,\qquad C_2=\neg P\lor\neg Q.
$$

Chọn cặp `P,\neg P` được `Q\lor\neg Q` (clause hằng đúng). Chọn `Q,\neg Q` được `P\lor\neg P` (cũng hằng đúng). Trong triển khai, ta có thể **bỏ qua các resolvent hằng đúng** vì chúng không giúp chứng minh mâu thuẫn.

Mỗi lần áp dụng quy tắc chọn **một cặp literal bổ sung**; không được xóa đồng thời nhiều cặp rồi khẳng định đã phân giải hợp lệ thành clause rỗng.

## 5. Chuyển công thức sang CNF trước khi suy diễn

Resolution chuẩn trên clause cần **đầu vào đã ở CNF**. Đừng sao chép trực tiếp biểu thức chứa `\to`, `\leftrightarrow`, `\forall` hay `\exists` vào bộ máy phân giải mệnh đề.

### 5.1. Các phép biến đổi của logic mệnh đề

Với logic mệnh đề, các bước chuyển đổi tương đương thường dùng:

1. Khử tương đương: `A\leftrightarrow B` thành `(A\to B)\land(B\to A)`.
2. Khử kéo theo: `A\to B` thành `\neg A\lor B`.
3. Đưa phủ định vào gần biến bằng De Morgan và phủ định kép:
   `\neg(A\land B)\equiv\neg A\lor\neg B`,
   `\neg(A\lor B)\equiv\neg A\land\neg B`,
   `\neg\neg A\equiv A`.
4. Phân phối OR qua AND nếu cần:

   $$
   A\lor(B\land C)\equiv(A\lor B)\land(A\lor C).
   $$

5. Tách từng nhóm tuyển thành clause, rồi coi tất cả clause kết hợp bằng AND.

**Ví dụ đầy đủ:**

$$
\begin{aligned}
P\to(Q\land R)
&\equiv\neg P\lor(Q\land R)\\
&\equiv(\neg P\lor Q)\land(\neg P\lor R).
\end{aligned}
$$

Ta thu được **hai clause**, không phải một:

```text
{¬P, Q}
{¬P, R}
```

Với công thức `P\to(Q\lor R)` thì CNF chỉ có **một** clause `\{\neg P,Q,R\}`. Phải hiểu phép phân phối, không chỉ nhận biết từ khóa “nếu... thì...”.

### 5.2. Phủ định mục tiêu đúng cách

Giả sử mục tiêu là `\alpha=Q\lor R`. Khi chứng minh bằng phản chứng:

$$
\neg\alpha=\neg(Q\lor R)=\neg Q\land\neg R.
$$

Phải thêm **hai clause đơn vị** `\{\neg Q\}` và `\{\neg R\}`, không phải clause `\{\neg Q,\neg R\}` (vì đó là tuyển, yếu hơn hội).

Ngược lại, nếu mục tiêu là `Q\land R`:

$$
\neg(Q\land R)=\neg Q\lor\neg R,
$$

phần phủ định tạo **một clause** `\{\neg Q,\neg R\}`.

Việc phân phối OR qua AND có thể làm số clause tăng rất lớn. Khi xây SAT solver hoặc bộ chứng minh quy mô lớn, có thể dùng phương pháp tạo biến phụ (ví dụ **Tseitin transformation**) để thu CNF có kích thước tuyến tính theo công thức, **bảo toàn tính khả thỏa** trên tập biến mở rộng nhưng không nhất thiết tương đương từng phép gán nếu bỏ qua các biến phụ.

## 6. Ví dụ hoàn chỉnh: chứng minh bằng phản chứng

Trở lại ví dụ đơn A. Đặt:

- `P`: Đơn A đã thanh toán.
- `X`: Đơn A có thể xử lý.
- `C`: Hệ thống gửi xác nhận cho đơn A.

Cơ sở tri thức:

$$
KB=\{P\to X,\ X\to C,\ P\}.
$$

**Mục tiêu:** chứng minh `KB\models C`.

### 6.1. Thêm phủ định và chuẩn hóa

Giả sử tạm thời **`\neg C`**. Chuyển thành các clause:

| Mã clause | Nội dung CNF | Nguồn |
| --- | --- | --- |
| C1 | `\neg P\lor X` | Quy tắc `P\to X` |
| C2 | `\neg X\lor C` | Quy tắc `X\to C` |
| C3 | `P` | Sự kiện đã thanh toán |
| C4 | `\neg C` | **Phủ định mục tiêu** |

### 6.2. Phân giải từng bước

| Bước | Hai clause cha | Cặp bổ sung bị loại | Resolvent mới |
| --- | --- | --- | --- |
| C5 | C1: `\neg P\lor X` và C3: `P` | `\neg P, P` | `X` |
| C6 | C2: `\neg X\lor C` và C5: `X` | `\neg X, X` | `C` |
| C7 | C4: `\neg C` và C6: `C` | `\neg C, C` | `\square` |

Sơ đồ suy diễn:

```text
(¬P ∨ X)      P
     \        /
          X              (¬X ∨ C)
           \             /
                   C        ¬C
                    \       /
                         □
```

Clause `\square` là **False**, không có cách gán nào thỏa đồng thời C1–C4. Như vậy:

$$
KB\land\neg C\text{ bất khả thỏa}\quad\Rightarrow\quad KB\models C.
$$

**Điều đang được chứng minh:** khi coi hai quy tắc và sự kiện `P` là đúng theo logic mệnh đề, thì `C` là hệ quả bắt buộc. Chúng ta **không** chứng minh rằng một hệ thống thực tế chắc chắn đã gửi thông báo thành công: để suy ra điều đó, cần mô hình hóa thêm lỗi mạng, trạng thái giao hàng, tiến trình thực hiện và ý nghĩa chính xác của quy tắc.

### 6.3. Vì sao “phản chứng” không có nghĩa là giả định sự kiện tùy tiện?

Ta chỉ thêm **phủ định của chính mục tiêu** như một giả thiết tạm để kiểm tra tính khả thỏa. Các clause cha và resolvent vẫn phải xuất phát từ KB và giả thiết tạm đó. Không được tự đưa thêm một sự kiện `\neg P` không có trong KB, rồi dùng mâu thuẫn tự tạo để “chứng minh” kết luận.

Nếu KB ban đầu đã mâu thuẫn, cần phát hiện và báo riêng như một vấn đề chất lượng dữ liệu. Trong **logic cổ điển**, KB bất khả thỏa kéo theo **mọi** công thức (*principle of explosion*), nên khả năng suy ra clause rỗng lúc ấy không còn chứng minh được kết luận có giá trị nghiệp vụ.

## 7. Ví dụ resolution với clause không chỉ có một literal

Resolution không chỉ dùng cho chuỗi quy tắc “nếu... thì...” đơn giản. Xét:

$$
\begin{aligned}
C_1&: P\lor Q,\\
C_2&: \neg P\lor R,\\
C_3&: \neg Q\lor R.
\end{aligned}
$$

Diễn giải: ít nhất một trong hai điều `P` hoặc `Q` xảy ra; nếu `P` thì `R`, nếu `Q` thì cũng `R`. Mục tiêu là chứng minh `R`.

Thêm `C_4:\neg R` để phản chứng, rồi phân giải:

| Bước | Cha | Resolvent |
| --- | --- | --- |
| C5 | C2 (`\neg P\lor R`), C4 (`\neg R`) | `\neg P` |
| C6 | C3 (`\neg Q\lor R`), C4 (`\neg R`) | `\neg Q` |
| C7 | C1 (`P\lor Q`), C5 (`\neg P`) | `Q` |
| C8 | C7 (`Q`), C6 (`\neg Q`) | `\square` |

Vậy `\{P\lor Q,\ \neg P\lor R,\ \neg Q\lor R\}\models R`.

**Điểm quan trọng:** không cần biết riêng `P` hay `Q` là đúng. Trong **mọi** mô hình làm `P\lor Q` đúng, ít nhất một điều kiện dẫn đến `R` đúng. Phân giải tự động khai thác cả hai khả năng mà không phải “đoán” một trường hợp.

## 8. Khi kết luận không thực sự được suy ra

Cho KB chỉ có quy tắc:

$$
KB=\{P\to Q\}=\{\neg P\lor Q\}.
$$

Ta có thể kết luận `Q` không? **Không**: từ “nếu `P` thì `Q`” không suy ra được `P` đúng.

Muốn chứng minh `Q` bằng phản chứng, thêm `\neg Q`:

$$
\{\neg P\lor Q,\ \neg Q\}
\overset{\text{resolution}}{\Longrightarrow}\{\neg P\}.
$$

Không có literal `P` để phân giải tiếp thành `\square`. Thực tế có **phản mô hình**:

| `P` | `Q` | `P\to Q` | `\neg Q` |
| --- | --- | --- | --- |
| False | False | True | True |

Cách gán này thỏa cả KB lẫn `\neg Q`, nên:

$$
KB\land\neg Q\text{ khả thỏa}
\quad\Rightarrow\quad KB\not\models Q.
$$

**Phản mô hình** là bằng chứng cụ thể rằng kết luận **không phải** hệ quả của KB. Với logic mệnh đề hữu hạn, nếu bộ máy resolution đã xét đến điểm cố định không còn clause mới mà không tạo `\square`, tính đầy đủ của resolution cho phép kết luận tập clause là khả thỏa. Nhưng nếu chỉ dừng sớm vì hết thời gian, không có clause rỗng **chưa đủ** để kết luận.

### Open-world và thông tin chưa biết

Trong cơ sở tri thức logic cổ điển, **không tìm thấy sự kiện `P` không đồng nghĩa với việc chứng minh `\neg P`**. Chẳng hạn không có dữ liệu “đơn A đã thanh toán” không cho phép mặc định rằng đơn A chưa thanh toán. Đây là cách đọc theo **open-world assumption**. Một số hệ cơ sở dữ liệu và hệ luật vận hành dùng **closed-world assumption** hoặc *negation as failure*, nhưng đó là **giả định suy luận khác** cần được khai báo, không được lẫn với phủ định logic trong chứng minh phản chứng.

## 9. Resolution trong logic vị từ và unification

Logic mệnh đề đòi hỏi các literal đối nhau phải trùng tên biến mệnh đề. Với logic vị từ, ta có thể viết quy tắc chung cho mọi đối tượng:

$$
\forall x\,[Paid(x)\to Processable(x)].
$$

Giả sử biết `Paid(order42)` và muốn chứng minh `Processable(order42)`.

### 9.1. Chuẩn hóa và hợp nhất biến

Quy tắc có dạng clause:

$$
C_1:\neg Paid(x)\lor Processable(x).
$$

Các clause còn lại:

$$
C_2:Paid(order42),\qquad
C_3:\neg Processable(order42).
$$

Để phân giải `\neg Paid(x)` với `Paid(order42)`, ta cần **thế biến** (*substitution*):

$$
\theta=\{x\mapsto order42\}.
$$

Sau khi áp dụng cùng phép thế cho clause, hai literal trở thành `\neg Paid(order42)` và `Paid(order42)`, nên phân giải được:

$$
\frac{\neg Paid(x)\lor Processable(x)\qquad Paid(order42)}
{Processable(order42)}\quad[\theta].
$$

Tiếp tục với `C_3` thu `\square`, chứng minh mục tiêu theo phản chứng.

**Unification** tìm phép thế làm các biểu thức logic trở nên giống nhau về cấu trúc. Phép thế **tổng quát nhất** (*most general unifier, MGU*) thường được ưu tiên để không áp đặt thêm giá trị không cần thiết. Ví dụ `Likes(x,tea)` hợp nhất với `Likes(mai,y)` bằng `\{x\mapsto mai,y\mapsto tea\}`; `Likes(x,tea)` không thể hợp nhất với `Likes(mai,coffee)` nếu `tea` và `coffee` là hai hằng khác nhau.

### 9.2. Các bước CNF bổ sung trong logic vị từ

Với logic vị từ, cần xử lý thêm **lượng từ** và phạm vi biến. Một quy trình điển hình:

1. Khử `\leftrightarrow` và `\to`, rồi đẩy phủ định vào trong bằng De Morgan **và các luật lượng từ**:

   $$
   \neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
   \qquad
   \neg\exists x\,P(x)\equiv\forall x\,\neg P(x).
   $$

2. **Chuẩn hóa tên biến giữa các công thức** (*standardize variables apart*) để các biến độc lập không bị vô tình coi là cùng biến.
3. **Skolem hóa (Skolemization)** các lượng từ tồn tại: thay biến tồn tại bằng hằng Skolem hoặc hàm Skolem phụ thuộc những biến phổ quát trong phạm vi. Ví dụ:

   $$
   \forall x\,\exists y\,Mentor(y,x)
   \quad\rightsquigarrow\quad
   \forall x\,Mentor(f(x),x).
   $$

   Phép biến đổi này **bảo toàn khả thỏa** khi dùng ký hiệu Skolem mới, nhưng không phải phép tương đương từng mô hình trên cùng ngôn ngữ ban đầu.
4. Bỏ ký hiệu lượng từ `\forall` còn lại theo quy ước các biến tự do trong clause được hiểu là **phổ quát**, đưa về CNF rồi dùng **unification + resolution**.

Để unification đúng với **hạng hữu hạn**, phải kiểm tra *occurs check*: không được gán `x=f(x)`, vì nó đòi một biểu thức vô hạn. Ngoài ra, suy luận với **đẳng thức** thường cần quy tắc bổ sung như *paramodulation* hoặc một phương pháp xử lý đẳng thức thích hợp; resolution đơn giản không tự xử lý mọi tính chất của dấu `=`.

### 9.3. Giới hạn tính toán

Resolution của logic vị từ bậc nhất là **sound và refutation-complete** nếu có chiến lược tìm kiếm công bằng, tức mọi bước cần thiết cuối cùng có cơ hội được xét. Nhưng tính khả thỏa của logic vị từ bậc nhất nói chung **không quyết định được bằng một thuật toán luôn dừng**. Nếu KB thực sự kéo theo mục tiêu, có thể tìm được một chứng minh hữu hạn; nếu không kéo theo, quá trình tìm có thể chạy mãi. Điều này khác với trường hợp logic mệnh đề hữu hạn ở mục 8.

## 10. Thuật toán đóng tập clause bằng resolution

Ý tưởng đơn giản nhất ở cấp **logic mệnh đề** là giữ tập tất cả clause đã biết, sinh các resolvent mới cho mọi cặp, rồi lặp lại:

```text
RESOLUTION_REFUTATION(clauses):
    if clause rỗng có sẵn:
        return UNSAT

    lặp:
        NEW ← tập rỗng
        cho mỗi cặp clause khác nhau (Ci, Cj):
            cho mỗi cặp literal bổ sung (L, ¬L) giữa Ci và Cj:
                R ← (Ci bỏ L) hợp (Cj bỏ ¬L)
                nếu R rỗng:
                    return UNSAT
                nếu R không hằng đúng:
                    thêm R vào NEW

        nếu NEW không chứa clause nào chưa có:
            return SAT
        thêm các clause mới vào tập clauses
```

Với một tập biến mệnh đề **hữu hạn** và mỗi clause được chuẩn hóa thành tập literal, số clause khác nhau cũng hữu hạn. Thuật toán trên cuối cùng dừng ở **điểm cố định** hoặc phát hiện `\square`. Nó là một thủ tục chứng minh đơn giản, không phải SAT solver tối ưu cho dữ liệu lớn.

### 10.1. Cài đặt Python có thể chạy

Ví dụ sau dùng chuỗi `"P"` cho literal dương và `"~P"` cho literal âm. Một clause được biểu diễn bằng `frozenset`, còn KB là danh sách các clause. Chương trình nhận một **mục tiêu là biến mệnh đề dương đơn** (ví dụ `"C"`), tự thêm phủ định mục tiêu để kiểm tra.

```python
def opposite(literal: str) -> str:
    """Đảo dấu một literal mệnh đề ('P' <-> '~P')."""
    return literal[1:] if literal.startswith("~") else "~" + literal


def resolve_pair(left: frozenset, right: frozenset) -> set:
    """Trả về các resolvent không hằng đúng của hai clause."""
    output = set()

    for lit in left:
        neg_lit = opposite(lit)
        if neg_lit not in right:
            continue

        child = (left - {lit}) | (right - {neg_lit})
        # Clause chứa cả P và ~P là hằng đúng: không cần lưu.
        if any(opposite(item) in child for item in child):
            continue
        output.add(frozenset(child))

    return output


def entails_atom(kb_clauses, goal: str) -> bool:
    """KB |= goal?  Chỉ dành cho logic mệnh đề, goal là atom dương."""
    if not goal or goal.startswith("~"):
        raise ValueError("goal phải là tên một atom dương, ví dụ 'C'")

    clauses = {frozenset(clause) for clause in kb_clauses}
    clauses.add(frozenset({opposite(goal)}))  # Giả định NOT goal.

    if frozenset() in clauses:
        return True

    while True:
        current = list(clauses)
        new_clauses = set()

        for i in range(len(current)):
            for j in range(i + 1, len(current)):
                for child in resolve_pair(current[i], current[j]):
                    if not child:  # [] = clause rỗng
                        return True
                    if child not in clauses:
                        new_clauses.add(child)

        if not new_clauses:
            return False  # KB AND NOT goal còn khả thỏa.

        clauses.update(new_clauses)


# C1: P -> X; C2: X -> C; C3: P
orders_kb = [
    {"~P", "X"},
    {"~X", "C"},
    {"P"},
]

print(entails_atom(orders_kb, "C"))                 # True
print(entails_atom([{"~P", "Q"}], "Q"))             # False
print(entails_atom([{"P"}, {"~P"}], "UNRELATED")) # True (*)

assert entails_atom(orders_kb, "C") is True
assert entails_atom([{"~P", "Q"}], "Q") is False
```

(*) Với KB gồm cả `P` và `\neg P`, kết quả là `True` ngay cả cho mục tiêu `UNRELATED`, phản ánh **nguyên lý bùng nổ trong logic cổ điển**. Trong ứng dụng, cần kiểm tra KB có nhất quán hay không trước khi dùng kết quả để ra quyết định.

**Phạm vi mã ví dụ:** chương trình xử lý **biến mệnh đề nguyên tử**, không phân tích cú pháp công thức tùy ý, không tự chuyển CNF, không triển khai unification cho logic vị từ, không lưu nguồn gốc clause để hiển thị chứng minh và không tối ưu cho KB lớn. Với mục tiêu phức hợp, phải lấy phủ định mục tiêu rồi chuyển sang CNF đúng cách trước khi dùng một thủ tục resolution tổng quát.

### 10.2. Vì sao không nên chạy cài đặt này trên tri thức quá lớn?

Giả sử có `n` biến mệnh đề, mỗi biến có thể **vắng mặt**, xuất hiện **dương** hoặc xuất hiện **âm** trong clause không hằng đúng. Có đến `3^n` cách biểu diễn clause không hằng đúng (kể cả clause rỗng), nên số clause có thể tăng **theo hàm mũ**. Việc so từng cặp và tạo tất cả resolvent cũng tốn thời gian.

Các bộ suy luận thực tế có thể dùng:

- **Unit propagation / unit resolution** để tận dụng clause đơn vị.
- **Loại clause hằng đúng, trùng lặp và subsumption** để giảm số điều kiện phải xét.
- **Set of support** để ưu tiên clause liên quan trực tiếp đến phủ định mục tiêu; chiến lược hạn chế này cần điều kiện thích hợp để giữ tính đầy đủ.
- **Chỉ số hóa literal và chọn cặp phân giải thông minh** để tránh kiểm tra quá nhiều cặp vô ích.
- Với bài toán SAT thực tế, thường dùng các bộ giải **DPLL/CDCL** kết hợp nhiều tối ưu thay vì thuật toán đóng tập thô.

Lựa chọn kỹ thuật phụ thuộc vào dạng tri thức, kích thước bài toán, giới hạn thời gian, bộ nhớ và nhu cầu truy vết lời giải.

## 11. Resolution, suy luận theo luật và tìm kiếm

Resolution có thể được xem như một quá trình **tìm kiếm trong không gian các clause**: từ những clause ban đầu, mỗi phép phân giải tạo ra một clause mới; mục tiêu tìm kiếm trong refutation là `\square`. Chiến lược chọn cặp clause quyết định hướng đi, số bước, thời gian và bộ nhớ.

| Phương pháp | Cách tạo kết luận | Câu hỏi thường giải |
| --- | --- | --- |
| **Forward chaining** | Từ sự kiện đã biết, kích hoạt quy tắc để sinh sự kiện mới | “Từ những gì biết, còn suy ra được gì?” |
| **Backward chaining** | Bắt đầu từ mục tiêu rồi tìm các điều kiện cần chứng minh | “Cần chứng minh những gì để đạt mục tiêu?” |
| **Resolution refutation** | Thêm phủ định mục tiêu; tìm clause rỗng qua phân giải | “KB có bắt buộc kéo theo mục tiêu không?” |
| **Tìm kiếm trạng thái** (BFS, A\*) | Mở rộng những trạng thái đi tới bằng hành động | “Có đường đi/chuỗi hành động hợp lệ, tối ưu không?” |
| **Học máy có giám sát** | Học quan hệ dự đoán từ ví dụ có nhãn | “Với dữ liệu mới, dự đoán xác suất/giá trị nào?” |

**Horn clauses** là những clause chứa **không quá một literal dương**. Ví dụ `\neg P\lor\neg Q\lor R` diễn tả `P\land Q\to R`. Với các luật Horn xác định, forward chaining hoặc backward chaining có thể hiệu quả hơn việc sinh mọi resolvent; chúng là lựa chọn tự nhiên cho hệ quy tắc.

Resolution hữu ích khi cần suy luận với công thức mệnh đề **tổng quát**, chứa phủ định và các trường hợp tuyển. Tuy nhiên, nếu một nghiệp vụ chỉ có vài quy tắc xác định đơn giản, dùng bảng quyết định hoặc phép suy luận theo luật có thể dễ bảo trì hơn.

Trong hệ thống kết hợp logic và học máy, một mô hình có thể đề xuất sự kiện hoặc trích xuất quan hệ từ văn bản, sau đó một bộ suy luận dùng các quy tắc để kiểm tra hệ quả. Cần ghi rõ **mức độ tin cậy và nguồn gốc dữ liệu đầu vào**: resolution logic cổ điển coi các tiền đề đưa vào là đúng/sai rõ ràng, không tự xử lý độ bất định của mô hình xác suất.

## 12. Kiểm tra tính tin cậy của một chứng minh

Khi đọc một bản chứng minh bằng resolution, hãy kiểm tra:

1. **Kết luận cần chứng minh đã được phủ định đúng chưa?** Đặc biệt chú ý công thức có AND/OR hoặc lượng từ.
2. **CNF có đúng không?** Khử `\to` và áp dụng De Morgan; không nhầm `(A\lor B)\land C` với `A\lor(B\land C)`.
3. **Mỗi resolvent có hai cha và một cặp literal bổ sung hợp lệ không?** Không xóa các literal cùng dấu.
4. **Các literal còn lại có được giữ đầy đủ không?** Không được tùy tiện bỏ điều kiện làm clause mạnh hơn.
5. **Nếu có biến trong logic vị từ, phép thế có hợp lệ không?** Kiểm tra hằng, hàm, tên biến và occurs check.
6. **Có thực sự đến clause rỗng không?** Một clause đơn vị `\{P\}` chưa phải mâu thuẫn; phải suy ra `\square`.
7. **KB có chứa mâu thuẫn ngay từ đầu không?** Nếu có, kết quả kéo theo mọi mục tiêu trong logic cổ điển và cần kiểm tra tri thức nguồn.
8. **Phương pháp đã kết thúc hay chỉ bị dừng giữa chừng?** Timeout không phải chứng minh rằng mục tiêu không suy ra được.
9. **Kết luận logic có đúng mức diễn giải nghiệp vụ không?** Quy tắc lý thuyết không tự bảo đảm sự kiện thực xảy ra nếu hệ thống có lỗi, dữ liệu cũ hoặc giả định thiếu.

Để tái lập một lần suy diễn, nên ghi **ID clause, nội dung clause, hai ID cha, literal được loại và phép thế** (nếu có). Đây là “vết chứng minh” (*proof trace*) giúp kiểm tra tự động hoặc kiểm toán thủ công.

## 13. Bài tập tự luyện

Mỗi bài dưới đây là một tình huống **độc lập**; giải trước khi xem đáp án. Chỉ sử dụng dữ kiện được cung cấp ở bài tương ứng.

### Bài 1 — Chuyển CNF

Cho công thức `A\to(B\land C)`. Hãy khử phép kéo theo và viết tập clause CNF. Nếu muốn chứng minh `B\lor C` bằng phản chứng, phủ định mục tiêu tạo ra **mấy clause**, là những clause nào?

### Bài 2 — Một bước resolution

Từ hai clause `P\lor\neg Q\lor R` và `Q\lor S`, hãy phân giải trên `Q` và viết resolvent. Có thể bỏ luôn `R` hoặc `S` trong bước phân giải này không?

### Bài 3 — Chứng minh `R`

Cho:

$$
KB=\{P\lor Q,\ \neg P\lor R,\ \neg Q\lor R\}.
$$

Chứng minh `KB\models R` bằng cách thêm phủ định mục tiêu, dùng các bước resolution và ghi ID cho clause mới.

### Bài 4 — Tìm phản mô hình

Cho `KB=\{P\to Q\}`. Có thể kết luận `Q` không? Hãy đưa ra một cách gán `P,Q` làm KB đúng nhưng `Q` sai.

### Bài 5 — Unification và logic vị từ

Cho quy tắc `\forall x\,[Member(x)\to Active(x)]` và sự kiện `Member(lan)`. Mục tiêu: `Active(lan)`. Hãy viết các clause sau khi thêm phủ định mục tiêu, nêu phép thế dùng để phân giải, và đi đến clause rỗng.

### Bài 6 — Mâu thuẫn sẵn trong KB

Cho `KB=\{S,\neg S\}` và câu hỏi `T` (một biến khác `S`). Theo logic mệnh đề cổ điển, `KB\models T` hay không? Vì sao hệ thống ứng dụng không nên diễn giải kết quả này thành “`T` đã được kiểm chứng thực tế”?

### Bài 7 — Phạm vi kết luận của thuật toán

Một trình phân giải logic mệnh đề đã tạo đầy đủ các clause có thể tạo, không còn clause mới, và không tìm thấy clause rỗng. Kết luận nào hợp lệ? Nếu đổi sang logic vị từ bậc nhất và chương trình bị dừng do quá thời gian trước khi xét hết các trường hợp, liệu có được đưa ra cùng kết luận không?

### Gợi ý tự đối chiếu

1. `A\to(B\land C)\equiv\neg A\lor(B\land C)\equiv(\neg A\lor B)\land(\neg A\lor C)`. Hai clause `\{\neg A,B\}`, `\{\neg A,C\}`. Phủ định `B\lor C` là `\neg B\land\neg C`, nên thêm **hai** clause `\{\neg B\}` và `\{\neg C\}`.
2. Loại `\neg Q` và `Q` để thu `P\lor R\lor S`. Không được bỏ `R` hay `S` vì chúng vẫn là literal còn lại từ các clause cha.
3. C1: `P\lor Q`; C2: `\neg P\lor R`; C3: `\neg Q\lor R`; thêm C4: `\neg R`. C5 từ C2,C4: `\neg P`. C6 từ C3,C4: `\neg Q`. C7 từ C1,C5: `Q`. C8 từ C7,C6: `\square`. Suy ra `KB\models R`.
4. **Không suy ra `Q`.** Cho `P=False`, `Q=False`. Khi đó `P\to Q=True` vì tiền đề sai, nhưng `Q=False`: đây là phản mô hình.
5. C1: `\neg Member(x)\lor Active(x)`; C2: `Member(lan)`; C3: `\neg Active(lan)`. Thế `\theta=\{x\mapsto lan\}`. C1,C2 cho C4: `Active(lan)`; C4,C3 cho `\square`.
6. **Có** theo định nghĩa hệ quả logic cổ điển, vì KB bất khả thỏa nên không có mô hình nào phản ví dụ cho `T`. Đây là hệ quả của **mâu thuẫn đầu vào**, không phải bằng chứng `T` xảy ra; hệ thống cần phát hiện và xử lý KB thiếu nhất quán.
7. Với **logic mệnh đề hữu hạn**, khi đã đạt điểm cố định đầy đủ mà không có clause rỗng, tập clause **khả thỏa**, nên mục tiêu **không phải** hệ quả của KB. Với logic vị từ bậc nhất, timeout chỉ cho biết **chưa tìm được chứng minh**; không đủ để kết luận khả thỏa hoặc không kéo theo.

## Ghi nhớ

**Resolution** suy ra clause mới từ **hai clause chứa một cặp literal đối nhau**. Khi muốn chứng minh `KB\models\alpha` bằng **phản chứng**, thêm `\neg\alpha`, chuyển về **CNF** và phân giải đến **clause rỗng `\square`**; đó là bằng chứng KB và phủ định mục tiêu không thể đồng thời đúng. Trong logic mệnh đề hữu hạn, resolution có thể dùng như một thủ tục quyết định bằng cách sinh các clause tới điểm cố định; trong logic vị từ, cần **unification**, xử lý lượng từ và thận trọng với khả năng không kết thúc. Kết luận logic chỉ đáng tin về mặt nghiệp vụ khi **tri thức đầu vào nhất quán, quy tắc mô hình hóa đúng và chuỗi suy diễn có thể kiểm tra**.
