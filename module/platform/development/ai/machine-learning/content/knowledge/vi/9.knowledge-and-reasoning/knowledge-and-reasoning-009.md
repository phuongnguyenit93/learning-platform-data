# Kiểm tra mâu thuẫn, luật dư thừa và khả năng giải thích suy luận

Một hệ thống hỗ trợ phê duyệt đơn hàng sử dụng ba loại tri thức: sự kiện “đơn đã thanh toán”, quy tắc “đơn đã thanh toán thì đủ điều kiện xét duyệt”, và quy tắc “đơn đủ điều kiện thì được phê duyệt”. Sau một lần cập nhật chính sách, hệ thống còn nhận được thông tin “đơn đang bị giữ lại” kèm quy tắc “đơn bị giữ lại thì không được phê duyệt”. Điều gì xảy ra nếu **cùng một đơn vừa được suy ra là phê duyệt, vừa bị suy ra là không phê duyệt**? Nếu hệ thống có thêm một luật dẫn thẳng từ “đã thanh toán” đến “được phê duyệt”, luật này có thực sự cần thiết không? Người vận hành phải xem được **vì sao** mỗi kết luận xuất hiện.

Ba câu hỏi đó tương ứng với ba hoạt động thiết yếu của hệ thống suy luận: **kiểm tra mâu thuẫn (consistency checking)**, **phát hiện luật dư thừa (rule redundancy detection)** và **giải thích suy luận (inference explanation)**.

Bài thuộc chương **Tri thức và suy luận** của module **AI_MACHINE_LEARNING**. Trong phạm vi module, chúng ta học cách chuyển một vấn đề thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**; chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Nội dung ở đây tập trung vào **suy luận ký hiệu dựa trên các quy tắc đã được biểu diễn rõ**. Cách kiểm tra kết luận, dữ liệu đầu vào và khả năng truy vết cũng hữu ích khi kết hợp hệ luật với mô hình học máy.

Sau bài học, bạn có thể:

- Phân biệt tính **khả thỏa/nhất quán**, hệ quả logic và thiếu thông tin.
- Tìm mâu thuẫn giữa các luật và sự kiện bằng suy diễn hoặc kiểm tra tính khả thỏa.
- Xác định khi nào một luật được **suy ra từ các luật khác**, phân biệt với luật trùng chữ hoặc ít được kích hoạt.
- Đọc và tạo **vết chứng minh**, **tập tiền đề hỗ trợ** và **nhóm tri thức gây xung đột**.
- Giải thích vì sao một kết luận chưa suy ra được và khi nào cần đưa ra phản mô hình.
- Đề xuất quy trình kiểm tra các thay đổi trong cơ sở tri thức trước khi sử dụng vào quyết định thực tế.

## 1. Ba khái niệm cần giữ riêng

Giả sử **KB (Knowledge Base)** là cơ sở tri thức gồm các sự kiện và quy tắc. Trong bài này, nếu không có ghi chú khác, ta dùng **logic cổ điển** với mệnh đề đúng hoặc sai.

| Câu hỏi | Định nghĩa chính xác | Bằng chứng cần tìm |
| --- | --- | --- |
| **KB có nhất quán không?** | Có tồn tại ít nhất một cách gán giá trị đúng/sai thỏa tất cả công thức trong KB không? | Một **mô hình** thỏa KB, hoặc chứng minh KB bất khả thỏa |
| **Luật `r` có dư thừa không?** | Các luật còn lại có **kéo theo** `r` hay không? | Chứng minh `KB\setminus\{r\}\models r` hoặc phản mô hình |
| **Vì sao suy ra `q`?** | Những tiền đề nào, qua các bước nào, dẫn đến `q`? | **Proof trace** hoặc tập giải thích (justification) |

Ký hiệu `KB\models q` có nghĩa: **mọi mô hình thỏa KB đều thỏa `q`**. Ký hiệu `KB\vdash q` có nghĩa: tồn tại một chuỗi suy diễn `q` theo hệ quy tắc chứng minh được chọn. Với một hệ suy luận **đúng đắn (sound)**, điều suy ra bằng quy tắc cũng là hệ quả logic; với hệ **đầy đủ (complete)**, mọi hệ quả trong phạm vi hệ đó đều có thể được chứng minh.

**Nhất quán** và **đúng với đời thực** là hai điều khác nhau. Một KB có thể hoàn toàn nhất quán nhưng chứa dữ kiện sai; ngược lại dữ kiện đều xuất phát từ nguồn có thật nhưng **khác thời điểm hoặc khác phạm vi**, khiến cách biểu diễn cẩu thả tạo mâu thuẫn.

### 1.1. Phân biệt “không suy ra được” với “suy ra phủ định”

Cho duy nhất luật `Paid(a)\to Approved(a)`. Nếu không có sự kiện `Paid(a)`, ta **chưa thể kết luận** `Approved(a)`, nhưng cũng **chưa thể kết luận** `\neg Approved(a)`. Đây là trạng thái **thiếu thông tin**.

Trong logic cổ điển:

- `KB\models q`: `q` chắc chắn đúng trong mọi mô hình của KB.
- `KB\models\neg q`: phủ định của `q` chắc chắn đúng trong mọi mô hình.
- Cả hai đều **không** đúng: KB chưa quyết định được `q`.
- Nếu KB bất khả thỏa, về mặt logic cổ điển KB kéo theo **cả `q` lẫn `\neg q`**. Đây là một dấu hiệu phải xử lý mâu thuẫn trước khi tin vào câu trả lời.

Vì vậy, hệ thống ứng dụng không nên tự động biến **không tìm thấy bằng chứng** thành **bằng chứng cho kết luận phủ định**.

## 2. Biểu diễn luật sao cho có thể kiểm tra

Ta sẽ dùng một ví dụ xuyên suốt với **cùng một đơn hàng A**. Đặt các biến mệnh đề:

| Biến | Ý nghĩa |
| --- | --- |
| `P` | Đơn A đã thanh toán |
| `E` | Đơn A đủ điều kiện xét duyệt |
| `A` | Đơn A được phê duyệt để xuất kho |
| `H` | Đơn A đang bị giữ lại (*on hold*) |

Trong ví dụ này, `A` là **trạng thái phê duyệt theo chính sách**, không phải sự kiện kiện hàng đã được vận chuyển. Điều đó quan trọng vì quy tắc nghiệp vụ thường nói về **điều được phép**, khác với **việc đã xảy ra**.

Các luật và sự kiện:

| ID | Tri thức ban đầu | Công thức logic |
| --- | --- | --- |
| R1 | Đã thanh toán thì đủ điều kiện xét duyệt | `P\to E` |
| R2 | Đủ điều kiện thì được phê duyệt | `E\to A` |
| R3 | Đã thanh toán thì được phê duyệt | `P\to A` |
| R4 | Đang bị giữ lại thì không được phê duyệt | `H\to\neg A` |
| F1 | Đơn A đã thanh toán | `P` |
| F2 | Đơn A đang bị giữ lại | `H` |

**R3 là một ứng viên dư thừa** vì có thể đi qua R1 rồi R2 để đạt cùng kết luận. **R4 có thể xung đột** với R1–R2 khi F1 và F2 cùng đúng. Chúng ta sẽ chứng minh hai nhận xét này thay vì chỉ dựa trên trực giác.

### 2.1. Dạng CNF để dùng bộ kiểm tra logic

Trong logic mệnh đề:

$$
X\to Y\equiv\neg X\lor Y.
$$

Do đó mỗi luật trong ví dụ trở thành một **clause** (mệnh đề tuyển), còn các clause được kết hợp bằng phép AND:

| ID | Clause dạng CNF |
| --- | --- |
| R1 | `\neg P\lor E` |
| R2 | `\neg E\lor A` |
| R3 | `\neg P\lor A` |
| R4 | `\neg H\lor\neg A` |
| F1 | `P` |
| F2 | `H` |

Một *literal* là `P` hoặc `\neg P` (tương tự với các biến khác). **Clause rỗng** `\square` luôn sai; suy ra `\square` bằng quy tắc phân giải (*resolution*) nghĩa là các clause cha không thể đồng thời thỏa.

**Chú ý:** `\neg A` là một phủ định **được phát biểu tường minh**, chứ không phải việc dữ liệu không có bản ghi `A`. Cần xác định cách biểu diễn phủ định khi đưa luật vào hệ thống.

## 3. Kiểm tra mâu thuẫn: KB có mô hình hay không?

**Tính khả thỏa (satisfiability)**:

$$
\operatorname{SAT}(KB)\iff\exists M:\ M\models KB.
$$

Nếu có ít nhất một mô hình `M` thỏa tất cả tri thức, KB **khả thỏa/nhất quán**. Nếu không có mô hình, KB **bất khả thỏa (UNSAT)/không nhất quán**.

### 3.1. Mâu thuẫn được suy ra từ nhiều bước

Với bộ luật ở mục 2:

1. Từ F1 (`P`) và R1 (`P\to E`), suy ra `E`.
2. Từ `E` và R2 (`E\to A`), suy ra `A`.
3. Từ F2 (`H`) và R4 (`H\to\neg A`), suy ra `\neg A`.
4. KB vừa kéo theo `A` vừa kéo theo `\neg A`, tức **không có mô hình nào có thể thỏa tất cả**.

Sơ đồ:

```mermaid
flowchart TD
    P["F1: P đã thanh toán"] --> R1["R1: P → E"]
    R1 --> E["E: đủ điều kiện"]
    E --> R2["R2: E → A"]
    R2 --> A["A: được phê duyệt"]
    H["F2: H đang giữ lại"] --> R4["R4: H → ¬A"]
    R4 --> NA["¬A: không được phê duyệt"]
    A --> X["MÂU THUẪN: A và ¬A"]
    NA --> X
```

R3 **không cần xuất hiện trong chuỗi trên** mà xung đột vẫn xảy ra. Vì vậy chỉ xóa R3 — dù R3 dư thừa — **không giải quyết được mâu thuẫn**.

### 3.2. Kiểm tra bằng resolution

Dưới đây là một **vết chứng minh** của tính bất khả thỏa, với mỗi bước ghi rõ nguồn:

| Bước | Clause cha | Literal đối nhau | Clause kết quả |
| --- | --- | --- | --- |
| C1 | R1: `\neg P\lor E` và F1: `P` | `\neg P,P` | `E` |
| C2 | R2: `\neg E\lor A` và C1: `E` | `\neg E,E` | `A` |
| C3 | R4: `\neg H\lor\neg A` và F2: `H` | `\neg H,H` | `\neg A` |
| C4 | C2: `A` và C3: `\neg A` | `A,\neg A` | `\square` |

Tìm được `\square` là một **chứng minh hữu hạn của UNSAT**. Khi KB đã UNSAT, **không có cách gán đúng/sai hợp lệ cho toàn bộ luật và sự kiện**.

### 3.3. Những nguồn mâu thuẫn thường gặp

| Loại | Ví dụ | Điều phải kiểm tra |
| --- | --- | --- |
| **Sự kiện đối lập** | Cùng lúc có `Paid(a)` và `\neg Paid(a)` | Nguồn dữ liệu, định danh, thời điểm và độ tin cậy |
| **Quy tắc va chạm** | `P\to A` và `P\to\neg A`, với `P` | Phạm vi áp dụng, ngoại lệ, thứ tự ưu tiên |
| **Suy diễn nhiều bước** | R1, R2 dẫn tới `A`, R4 dẫn tới `\neg A` | Lần theo toàn bộ đường chứng minh |
| **Sai phạm vi hoặc thời gian** | Đã duyệt lúc 9 giờ nhưng bị giữ lại lúc 10 giờ | Có gộp các thời điểm thành một biến Boolean không? |
| **Sai đơn vị/đối tượng** | Dữ kiện của hai đơn trùng mã ngắn | Có nhầm định danh hoặc tham số của vị từ không? |
| **Bị hiểu sai quy tắc ngoại lệ** | “Thường được duyệt” được mã hóa thành “luôn được duyệt” | Có cần logic ưu tiên, ràng buộc ngoại lệ hoặc suy luận không đơn điệu không? |

**Mâu thuẫn không nhất thiết là lỗi của một luật riêng lẻ.** Mỗi luật có thể trông hợp lý khi đứng riêng, nhưng kết hợp với dữ liệu và luật khác mới tạo xung đột.

## 4. Đừng nhầm “mâu thuẫn” với “không có đủ thông tin”

Xét KB nhỏ chỉ có R1 và R2, **chưa có sự kiện F1**:

$$
K_0=\{P\to E,\ E\to A\}.
$$

Ta chưa suy ra được `A`. Nhưng có thể chọn mô hình `P=False, E=False, A=False` thỏa `K_0`; cũng có mô hình `P=False, E=False, A=True` thỏa `K_0`. Vậy:

$$
K_0\not\models A,\qquad K_0\not\models\neg A.
$$

Đây là **không xác định bởi tri thức hiện có**, không phải mâu thuẫn.

| Trạng thái KB đối với kết luận `q` | Điều kiện | Cách trả lời nên dùng |
| --- | --- | --- |
| **Suy ra `q`** | KB nhất quán và `KB\models q` | “Được suy ra”, kèm bằng chứng |
| **Suy ra `\neg q`** | KB nhất quán và `KB\models\neg q` | “Phủ định được suy ra”, kèm bằng chứng |
| **Chưa quyết định** | KB nhất quán, không kéo theo cả `q` lẫn `\neg q` | “Chưa đủ thông tin” |
| **KB không nhất quán** | KB không có mô hình | “Phát hiện xung đột, cần xử lý” |
| **Chưa kiểm tra xong** | Solver bị dừng hoặc timeout | “Chưa xác định”, không tự suy ra kết quả |

Trong logic cổ điển, khi KB không nhất quán, mọi câu đều là hệ quả ngữ nghĩa (*principle of explosion*). Vì vậy một hệ thống nghiệp vụ cần **phân luồng tình trạng xung đột riêng** thay vì hiển thị cả “đã phê duyệt” và “không phê duyệt” như hai kết luận đáng tin.

## 5. Luật dư thừa: định nghĩa cần dựa vào hệ quả logic

Một luật `r` là **dư thừa về mặt logic** so với tập luật còn lại `B` nếu:

$$
B\models r.
$$

Nếu KB là một tập luật và sự kiện, ta thường viết:

$$
KB\setminus\{r\}\models r.
$$

Khi đó, **thêm hoặc bỏ `r` không làm thay đổi tập mô hình** của KB. Tuy nhiên, tác động đến thời gian xử lý, nguồn gốc giải thích, khả năng kiểm toán hoặc hành vi khi cập nhật luật trong tương lai vẫn có thể khác.

### 5.1. Ví dụ: chứng minh R3 dư thừa

Lấy nền tri thức **nhất quán chỉ gồm R1 và R2**, chưa đưa R4 và các sự kiện vào:

$$
B=\{P\to E,\ E\to A\}.
$$

Ta muốn biết R3: `P\to A` có suy ra được từ `B` không.

Ở dạng CNF, phân giải trực tiếp:

$$
\frac{\neg P\lor E\qquad\neg E\lor A}
{\neg P\lor A}.
$$

Resolvent chính là **R3**. Vì vậy:

$$
\{R1,R2\}\models R3.
$$

R3 **dư thừa về mặt logic** khi R1 và R2 cùng còn hiệu lực theo ngữ nghĩa đã quy định.

### 5.2. Kiểm tra dư thừa bằng SAT/UNSAT

Muốn kiểm tra `B\models r`, sử dụng phép thử:

$$
B\models r
\quad\Longleftrightarrow\quad
B\land\neg r\text{ là UNSAT}.
$$

Với `r=P\to A\equiv\neg P\lor A`:

$$
\neg r=\neg(\neg P\lor A)=P\land\neg A.
$$

Khi thêm `P` và `\neg A` vào R1, R2, ta suy ra:

```text
P; P → E      ⇒ E
E; E → A      ⇒ A
A; ¬A        ⇒ mâu thuẫn
```

Do đó R3 đã được R1, R2 đảm bảo.

**Cần kiểm tra nền `B` có nhất quán trước.** Nếu `B` vốn UNSAT, `B\models r` đúng với **mọi** luật `r`; một báo cáo “mọi luật đều dư thừa” chỉ là hậu quả của cơ sở tri thức đang mâu thuẫn, không phải đề xuất hợp lý để xóa hàng loạt.

### 5.3. Những điều hay bị gọi nhầm là “luật dư thừa”

| Hiện tượng | Ví dụ | Có đủ để kết luận dư thừa logic? |
| --- | --- | --- |
| **Trùng cú pháp** | Hai bản sao giống hệt `P\to A` | Có, nếu cùng ngữ nghĩa và cùng phạm vi |
| **Tương đương logic** | `P\to A` và `\neg P\lor A` | Có |
| **Được suy ra qua nhiều luật** | `P\to E`, `E\to A` khiến `P\to A` dư thừa | Có |
| **Ít hoặc chưa từng kích hoạt** | Trong log tuần này không có sự kiện `P` | **Chưa đủ**; dữ liệu tương lai có thể khác |
| **Có nhánh điều kiện dường như không tới được** | Không thấy tình huống `X` trong dữ liệu mẫu | **Chưa đủ**; cần chứng minh điều kiện bất khả đạt theo mô hình |
| **Ưu tiên thấp, bị luật khác ghi đè** | Rule engine có trọng số ưu tiên | Phải xét **ngữ nghĩa vận hành và ưu tiên**, không dùng máy móc logic mệnh đề |
| **Dư thừa nhưng cần ghi nhận pháp lý** | Luật nhắc lại để giải thích chính sách | Có thể dư thừa logic nhưng vẫn có giá trị quản trị |

Một dấu hiệu nhận biết nhanh qua **subsumption**: nếu có clause `C_1` mà tập literal của nó là tập con của clause `C_2`, thì `C_1\models C_2`. Ví dụ `\{\neg P,A\}` kéo theo `\{\neg P,\neg Q,A\}`. Clause thứ hai **yếu hơn**, nên có thể dư thừa khi clause thứ nhất đã hiện diện. Phải xác định đúng chiều kéo theo; xóa nhầm clause mạnh hơn có thể làm thay đổi kết luận.

### 5.4. Dư thừa có phụ thuộc ngữ cảnh không?

Có. Nếu một hệ thống **tạm tắt R1**, R3 không còn tự động được R1 và R2 kéo theo. Việc bỏ R3 hôm nay có thể thay đổi kết quả sau một cập nhật ngày mai. Do đó cần ghi rõ **phiên bản tập luật**, phạm vi, ngày hiệu lực và bộ luật được dùng làm nền khi kết luận “R3 dư thừa”.

## 6. Tìm nhóm nhỏ nhất gây mâu thuẫn

Đơn giản báo “KB có mâu thuẫn” chưa đủ để sửa. Người bảo trì cần biết **những luật và sự kiện nào kết hợp tạo xung đột**.

### 6.1. Unsatisfiable core

Một **unsatisfiable core** là tập con các công thức đã cho mà bản thân nó vẫn **UNSAT**. Nó có thể chứa những công thức không cần thiết.

Một **minimal unsatisfiable subset (MUS)** là tập con UNSAT mà **xóa bất kỳ một phần tử nào của chính tập con đó** đều làm nó khả thỏa. Đây là tính **tối tiểu theo quan hệ bao hàm (inclusion-minimal)**, không đồng nghĩa với **ít phần tử nhất trên toàn KB (minimum-cardinality)**.

Trong ví dụ, một MUS là:

$$
\{R1,R2,R4,F1,F2\}.
$$

Từ R1,R2,F1 ta có `A`; từ R4,F2 ta có `\neg A`. Nếu bỏ **bất kỳ** phần tử nào trong đúng tập này, hai đường suy diễn đối lập không còn đồng thời bắt buộc, nên tập con trở thành khả thỏa.

Nhưng KB đầy đủ còn R3. Vì R3 trực tiếp dẫn `P\to A`, ta có **một MUS khác**:

$$
\{R3,R4,F1,F2\}.
$$

Tập này có **4 phần tử**, ít hơn MUS 5 phần tử phía trên. Cả hai đều là MUS; lời giải thích chỉ nêu một lõi có thể bỏ sót con đường mâu thuẫn còn lại.

### 6.2. Vì sao xóa một luật dư thừa vẫn không chữa được xung đột?

Nếu xóa R3, KB vẫn chứa `\{R1,R2,R4,F1,F2\}` và vẫn UNSAT. Ngược lại, nếu chỉ xóa R1, bộ `\{R3,R4,F1,F2\}` vẫn gây mâu thuẫn.

Để đưa hệ thống về trạng thái nhất quán, phải thay đổi tri thức đủ để **phá tất cả những lõi mâu thuẫn liên quan**. Có thể kiểm tra lại F1/F2, sửa ngữ nghĩa R2/R4, bổ sung điều kiện ngoại lệ hoặc quy định ưu tiên; không nên mặc định luật nào “sai” chỉ vì nằm trong MUS.

Một **minimal correction set (MCS)** là tập công thức cần loại khỏi KB sao cho phần còn lại khả thỏa, và không có tập con thực sự của tập loại bỏ đó cũng sửa được. Với ví dụ này, nếu chỉ nói đến tính thỏa logic, bỏ **F2** hoặc bỏ **R4** đều có thể làm toàn KB khả thỏa; nhưng đây chỉ là **phương án sửa về mặt hình thức**. Quyết định nghiệp vụ phải xét liệu dữ kiện “đang giữ lại” có đúng và liệu quy tắc giữ lại có bắt buộc hay không.

### 6.3. Giao diện giải thích một lõi mâu thuẫn

Một báo cáo hữu ích có thể ghi:

```text
Đối tượng: đơn A
Trạng thái: CONFLICT
Suy ra: Approved(A)
  F1 Paid(A) -> R1 -> E -> R2 -> Approved(A)
Suy ra: NOT Approved(A)
  F2 OnHold(A) -> R4 -> NOT Approved(A)

Các thành phần liên quan: R1, R2, R4, F1, F2
Đường dẫn thay thế đến Approved(A): F1 + R3
Hành động: xác minh nguồn F1/F2, phạm vi R2/R4,
           điều kiện ngoại lệ và thời điểm hiệu lực.
```

Chỉ báo “R2 xung đột R4” là chưa đủ: **các sự kiện F1, F2 kích hoạt quy tắc** cũng là một phần nguyên nhân của mâu thuẫn quan sát được.

## 7. Giải thích suy luận: từ câu trả lời đến vết chứng minh

**Explainability trong suy luận ký hiệu** trước hết là khả năng nối kết luận với **tiền đề và các bước áp dụng luật**, không chỉ trả lại một nhãn True/False. Người dùng cần biết hệ thống đã giả định gì, sử dụng luật phiên bản nào và vì sao ra kết quả.

### 7.1. Proof trace: từng bước kiểm tra được

Vết chứng minh của `A` từ **F1, R1, R2**:

| Bước | Đầu vào | Quy tắc | Đầu ra |
| ---: | --- | --- | --- |
| 1 | F1: `P` | Sự kiện gốc | `P` |
| 2 | `P` | R1: `P\to E` | `E` |
| 3 | `E` | R2: `E\to A` | `A` |

Trong hệ thống lớn, mỗi bước cần ID sự kiện, ID luật, **phiên bản**, nguồn, thời điểm và phép thế biến (nếu dùng luật có tham số). Một vết chứng minh có thể được biểu diễn bằng **đồ thị có hướng không chu trình (proof DAG)**: nhiều kết luận chia sẻ cùng một tiền đề mà không phải sao chép toàn bộ cây chứng minh.

### 7.2. Minimal justification: một tập hỗ trợ tối tiểu

Một **justification tối tiểu** cho `q` là tập con `J\subseteq KB` sao cho `J\models q`, nhưng không tập con thực sự nào của `J` còn kéo theo `q`. Từ một KB **nhất quán**, các tập hỗ trợ tối tiểu khác nhau có thể cho cùng kết luận.

Trong ví dụ, bỏ R4/F2 để xét riêng **chuỗi khẳng định phê duyệt**, hai justification cho `A` là:

$$
J_1=\{F1,R1,R2\},\qquad J_2=\{F1,R3\}.
$$

Đối với `\neg A`, một tập hỗ trợ là:

$$
J_3=\{F2,R4\}.
$$

**Mỗi tập giải thích chỉ phản ánh một con đường suy diễn.** Khi KB đầy đủ mâu thuẫn, nếu không tách tri thức hỗ trợ và kiểm tra tính nhất quán, việc nói “một justification tối tiểu của `A`” theo logic cổ điển có thể bị méo bởi nguyên lý bùng nổ. Vì vậy báo cáo ứng dụng nên ưu tiên **những chuỗi suy diễn trực tiếp có nguồn gốc**, cùng trạng thái mâu thuẫn của KB.

### 7.3. Bốn câu hỏi giải thích thường gặp

| Câu hỏi | Cách trả lời |
| --- | --- |
| **Why? Vì sao `A`?** | Hiển thị `F1\to R1\to E\to R2\to A` và đường thay thế `F1\to R3\to A` |
| **Why not? Vì sao chưa có `A`?** | Nêu điều kiện còn thiếu hoặc đưa **phản mô hình**; không mặc định `\neg A` |
| **Why both? Vì sao `A` và `\neg A`?** | Hiển thị hai chuỗi hỗ trợ và một hoặc nhiều **MUS** |
| **What if? Nếu bỏ một dữ kiện/luật?** | Chạy lại suy luận trên KB đã thay đổi, báo kết quả và phần ảnh hưởng |

**Giải thích nhân quả ngoài đời** và **giải thích suy diễn logic** không đồng nhất. Từ “đã thanh toán” suy ra “được phê duyệt” có nghĩa là **luật đã sử dụng tiền đề đó**; chưa đủ để khẳng định thanh toán là nguyên nhân vật lý duy nhất làm hệ thống thực hiện hành động.

### 7.4. Nguồn gốc dữ liệu (*provenance*) và độ tin cậy

Một lời giải thích tốt không chỉ lưu tên luật. Ví dụ F2 “OnHold(A)” có thể đến từ nhân viên hỗ trợ lúc 10:30, trong khi F1 “Paid(A)” đến từ cổng thanh toán lúc 10:28. Khi sửa xung đột, cần biết **thời điểm hiệu lực** và ý nghĩa trạng thái tại thời điểm truy vấn.

Nếu sự kiện được trích xuất bởi một mô hình ML với xác suất 0,82, **resolution theo logic cổ điển không tự biến con số 0,82 thành độ chắc chắn của kết luận**. Phải có một bước quyết định chấp nhận sự kiện, hoặc dùng mô hình suy luận xác suất/logic không chắc chắn được xác định riêng. Nếu đưa sự kiện dự đoán vào KB như một sự thật không điều kiện, giải thích phải nêu rõ nguồn dự đoán và giới hạn của nó.

## 8. Cách kiểm tra suy luận bằng SAT, resolution và hệ luật

Có nhiều công cụ, nhưng mỗi công cụ trả lời một loại câu hỏi:

| Mục tiêu | Phép kiểm tra | Kết quả |
| --- | --- | --- |
| **KB có nhất quán?** | Kiểm tra `SAT(KB)` | SAT với mô hình, hoặc UNSAT với chứng minh/lõi xung đột |
| **KB kéo theo `q`?** | Kiểm tra `SAT(KB\land\neg q)` | UNSAT ⇒ `KB\models q`; SAT ⇒ có phản mô hình |
| **Luật `r` dư thừa?** | Kiểm tra `SAT((KB\setminus\{r\})\land\neg r)` | UNSAT ⇒ luật dư thừa theo ngữ nghĩa, với điều kiện nền được xem xét |
| **Chứng minh `q` theo luật Horn?** | Forward/backward chaining trên quy tắc phù hợp | Vết kích hoạt luật hoặc điều kiện còn thiếu |
| **Giải thích vì sao UNSAT?** | Trích unsat core / tìm MUS | Những tiền đề tạo ra một hoặc nhiều xung đột |

Nếu **bộ giải trả UNKNOWN/TIMEOUT**, không thể tự biến thành SAT hay UNSAT. Với logic mệnh đề hữu hạn, có thuật toán quyết định luôn kết thúc nếu được cấp đủ tài nguyên; với logic vị từ bậc nhất tổng quát, tính khả thỏa nói chung **không quyết định được** bằng một thuật toán luôn dừng.

### 8.1. Tránh bẫy do KB ban đầu không nhất quán

Giả sử `KB` đã UNSAT. Khi thử `SAT(KB\land\neg q)`, bộ giải vẫn trả UNSAT với **mọi `q`**. Nếu bỏ qua kiểm tra nhất quán ban đầu, hệ thống có thể trả lời “chứng minh được” cho cả những phát biểu vô nghĩa đối với nghiệp vụ.

Một quy trình an toàn:

```text
1. Kiểm tra trạng thái KB.
   - UNSAT: báo xung đột, cung cấp core/trace, không ra quyết định.
   - UNKNOWN: báo chưa xác định.
   - SAT: tiếp tục.
2. Với mục tiêu q:
   - KB ∧ ¬q UNSAT: q được suy ra.
   - KB ∧ q UNSAT: ¬q được suy ra.
   - Cả hai SAT: chưa đủ thông tin về q.
3. Với luật r cần đánh giá dư thừa:
   - Kiểm tra (KB bỏ r) có nhất quán.
   - Nếu có, thử (KB bỏ r) ∧ ¬r.
   - UNSAT: r dư thừa trong phiên bản/nền tri thức đó.
```

Nếu cả `KB\land q` lẫn `KB\land\neg q` đều UNSAT, hãy kiểm tra lại: đó là biểu hiện KB ban đầu UNSAT, trừ khi đã có lỗi công cụ hoặc biểu diễn.

### 8.2. Dùng resolution để tạo chứng cứ

Với các clause, từ `L\lor C` và `\neg L\lor D` ta phân giải thành `C\lor D`. Khi suy được clause rỗng `\square`, ta có chứng minh tính bất khả thỏa. Bộ suy luận nên lưu **hai clause cha**, literal được khử và clause kết quả cho từng bước.

**Resolution theo refutation** chỉ chứng minh một KB + phủ định mục tiêu là UNSAT; muốn biết **luật dư thừa**, ta dùng chính nguyên tắc này với mục tiêu là **toàn bộ luật `r`**. Với luật điều kiện `P\to A`, phủ định cần thêm là **`P\land\neg A`**, không phải đơn thuần `\neg A`.

## 9. Minh họa bằng Python: kiểm tra một KB mệnh đề nhỏ

Đoạn mã sau dùng **thư viện chuẩn Python** và kiểm tra tất cả `2^4=16` cách gán cho bốn biến `P,E,A,H`. Mục tiêu là minh họa định nghĩa SAT, sự dư thừa và một lõi mâu thuẫn. **Không dùng cách vét cạn này cho KB lớn**, vì số cách gán tăng theo hàm mũ.

Biểu diễn: một literal là cặp `("P", True)` nếu `P`, hoặc `("P", False)` nếu `\neg P`. Một clause là tuple các literal và nghĩa là OR; danh sách clause nghĩa là AND.

```python
from itertools import combinations, product

ATOMS = ("P", "E", "A", "H")

CLAUSES = {
    "R1": (("P", False), ("E", True)),   # P -> E
    "R2": (("E", False), ("A", True)),   # E -> A
    "R3": (("P", False), ("A", True)),   # P -> A
    "R4": (("H", False), ("A", False)),  # H -> not A
    "F1": (("P", True),),                # P
    "F2": (("H", True),),                # H
}


def satisfying_model(clauses):
    """Trả về một mô hình thỏa CNF hoặc None nếu UNSAT."""
    for values in product((False, True), repeat=len(ATOMS)):
        world = dict(zip(ATOMS, values))
        # OR trong mỗi clause, AND giữa các clause.
        if all(
            any(world[atom] == positive for atom, positive in clause)
            for clause in clauses
        ):
            return world
    return None


def is_sat(clauses):
    return satisfying_model(clauses) is not None


def entails_clause(known, target):
    """Kiểm tra known |= target, khi known đã nhất quán.

    Phủ định của (l1 OR ... OR ln) là
    (NOT l1) AND ... AND (NOT ln).
    """
    if not is_sat(known):
        raise ValueError("Nền tri thức UNSAT: kiểm tra xung đột trước")

    negated_target = [
        ((atom, not positive),) for atom, positive in target
    ]
    return not is_sat(list(known) + negated_target)


def smallest_conflict_ids(rule_ids):
    """Trả về một core UNSAT có số thành phần nhỏ nhất."""
    ids = list(rule_ids)
    for count in range(1, len(ids) + 1):
        for selection in combinations(ids, count):
            clauses = [CLAUSES[name] for name in selection]
            if not is_sat(clauses):
                return selection
    return None


consistent_base = [CLAUSES["R1"], CLAUSES["R2"]]
all_clauses = [CLAUSES[name] for name in CLAUSES]

print(entails_clause(consistent_base, CLAUSES["R3"]))
# True: R3 được R1 và R2 kéo theo.

print(is_sat(all_clauses))
# False: toàn bộ KB mâu thuẫn.

print(smallest_conflict_ids(CLAUSES))
# ('R3', 'R4', 'F1', 'F2')

assert entails_clause(consistent_base, CLAUSES["R3"])
assert not is_sat(all_clauses)
assert smallest_conflict_ids(CLAUSES) == ("R3", "R4", "F1", "F2")
```

**Đọc kết quả đúng mức:** Hàm `smallest_conflict_ids` trả **một core ít phần tử nhất** trong KB minh họa, và vì ít phần tử nhất nên cũng là một MUS. Nó **không liệt kê tất cả MUS** (ví dụ không trả thêm `\{R1,R2,R4,F1,F2\}`). Hàm `entails_clause` bảo đảm nền nhất quán trước khi thử phủ định mục tiêu. Đây là minh họa cho **logic mệnh đề đã được gán đúng cùng một đơn hàng**, không phải chương trình xử lý luật logic vị từ có biến, lượng từ hoặc ưu tiên ngoại lệ.

## 10. Những vấn đề khó hơn trong cơ sở tri thức thực tế

### 10.1. Cần chỉ rõ đối tượng và thời điểm

Hai bản ghi `Approved(orderA,09{:}00)` và `\neg Approved(orderA,10{:}00)` **không nhất thiết mâu thuẫn**, vì chúng nói về hai thời điểm khác nhau. Nếu bỏ tham số thời gian và chỉ còn `Approved(orderA)`, hệ thống có thể tạo ra mâu thuẫn do **mất ngữ cảnh**.

Tương tự, “khách hàng được phép yêu cầu hoàn tiền” khác “đã hoàn tiền”, còn “đơn đủ điều kiện” khác “đã phê duyệt thực tế”. Thiết kế predicate và từ điển nghiệp vụ cần mô tả **phạm vi, thời điểm, đơn vị và quy ước phủ định**.

### 10.2. Quy tắc mặc định và ngoại lệ

Giả sử chính sách thực tế là:

> “Nếu đã thanh toán và **không bị giữ lại**, đơn được phê duyệt.”

Ta có thể viết luật rõ điều kiện:

$$
(P\land\neg H)\to A.
$$

Nhưng khi nguồn dữ liệu **chưa biết H đúng hay sai**, không được ngầm thay “không biết H” bằng `\neg H` trong logic cổ điển. Nếu hệ thống sử dụng **closed-world assumption**, thứ tự ưu tiên, quy tắc mặc định (*default rules*) hoặc suy luận **không đơn điệu** (*non-monotonic reasoning*), nó cần một ngữ nghĩa riêng và bài kiểm tra phù hợp.

### 10.3. Luật dư thừa về ngữ nghĩa nhưng cần giữ về vận hành

R3 có thể xuất phát từ một điều khoản chính sách có ID pháp lý riêng. Dù R3 dư thừa về logic khi còn R1/R2, việc xóa R3 có thể mất:

- Dấu vết điều khoản gốc cần trích dẫn.
- Đường giải thích ngắn hơn cho người dùng.
- Lựa chọn dự phòng khi R1 hoặc R2 bị thay đổi.
- Thông tin về người sở hữu và thời điểm hiệu lực của luật.

Vì thế, **phát hiện dư thừa** nên tạo đề xuất kiểm tra, không tự động kích hoạt xóa luật trên hệ thống đang hoạt động.

### 10.4. Xung đột không đồng nghĩa với hệ thống đã tìm ra luật sai

Solver biết **không thể thỏa tất cả**, nhưng không tự biết dữ kiện nào đáng tin hay luật nào phải ưu tiên. Quyết định sửa cần kết hợp nguồn dữ liệu, quy trình nghiệp vụ, sự chấp thuận của người có thẩm quyền và kiểm thử các trường hợp hồi quy.

## 11. Quy trình kiểm tra sau mỗi lần thay đổi luật

Một quy trình phù hợp để cập nhật KB:

1. **Kiểm tra cú pháp và kiểu dữ liệu:** biến, đối tượng, thời gian, phép phủ định và phạm vi lượng từ được biểu diễn thống nhất.
2. **Lưu phiên bản và provenance:** ID, nguồn, chủ sở hữu, ngày hiệu lực, bản thay đổi.
3. **Kiểm tra SAT/UNSAT của KB mới:** nếu UNSAT, trích ít nhất một unsat core và theo dõi mọi đường xung đột liên quan.
4. **Kiểm tra luật mới/trùng/dư thừa:** chạy phép thử `B\models r` trên một nền đã xác minh nhất quán; phân biệt dư thừa logic với không kích hoạt trong dữ liệu thử.
5. **Kiểm tra suy luận cho những truy vấn quan trọng:** so kết luận và vết chứng minh trước/sau cập nhật, gồm ca có ngoại lệ.
6. **Kiểm tra “why not” và phản mô hình:** đối với kết luận chưa suy ra, xác định thiếu dữ kiện hay có bằng chứng phủ định.
7. **Đánh giá hiệu suất:** số quy tắc, số bước suy diễn, thời gian truy vấn, bộ nhớ và tỷ lệ timeout; đo trên dữ liệu đại diện.
8. **Xác nhận thay đổi và giám sát:** người phụ trách quyết định sửa luật/sự kiện, ghi lại lý do; theo dõi xung đột mới sau triển khai.

### Mẫu biên bản kiểm tra

| Trường | Nội dung nên ghi |
| --- | --- |
| Phiên bản KB | ID bản phát hành và thời điểm hiệu lực |
| Phạm vi | Đối tượng, nhóm quy tắc, miền dữ liệu |
| Kết quả nhất quán | SAT / UNSAT / UNKNOWN, công cụ và cấu hình |
| Tác nhân xung đột | Core/MUS, ID luật và sự kiện, nguồn gốc |
| Luật dư thừa | ID, tập luật chứng minh nó, loại dư thừa |
| Kết luận quan trọng | Kết quả truy vấn, justification và proof trace |
| Thay đổi đề xuất | Phần luật/sự kiện cần xem xét, lý do nghiệp vụ |
| Kiểm thử lại | Danh sách ca hồi quy và kết quả trước/sau |

## 12. Các lỗi diễn giải cần tránh

| Phát biểu dễ sai | Cách đọc chính xác |
| --- | --- |
| “Không có `A` trong KB, vậy `\neg A`.” | Không thấy dữ kiện không có nghĩa phủ định được chứng minh. |
| “Hai luật có kết luận ngược nhau nên luôn mâu thuẫn.” | Phải kiểm tra **điều kiện kích hoạt có thể cùng đúng** hay không. |
| “Solver trả UNSAT nên luật mới chắc chắn sai.” | UNSAT chỉ cho biết **cả tập không thể cùng đúng**. |
| “Đã thấy một core, vậy sửa một phần tử bất kỳ trong core là đủ.” | Có thể có **nhiều MUS**; phải kiểm tra lại toàn KB sau sửa. |
| “R3 chưa từng được chạy nên có thể xóa.” | Không kích hoạt trong dữ liệu hiện tại **chưa chứng minh dư thừa logic**. |
| “R3 dư thừa trong KB hiện tại, vậy có thể xóa vĩnh viễn.” | Cần xét bản cập nhật tương lai và vai trò vận hành, kiểm toán. |
| “Một proof trace là toàn bộ lý do của kết luận.” | Có thể tồn tại **nhiều justification** độc lập. |
| “Không tìm ra mâu thuẫn trước timeout thì KB nhất quán.” | Timeout là **chưa xác định**, trừ khi có chứng cứ SAT thích hợp. |
| “KB mâu thuẫn vẫn trả lời mọi truy vấn được.” | Logic cổ điển có nguyên lý bùng nổ; quyết định ứng dụng phải xử lý xung đột trước. |
| “Mô hình ML cho xác suất 90%, suy luận logic cũng đáng tin 90%.” | Logic cổ điển không tự truyền xác suất; cần mô hình độ bất định và nguồn chứng cứ riêng. |

## 13. Bài tập thực hành

Các bài tập độc lập, dùng **logic mệnh đề cổ điển** trừ khi đề có ghi khác. Hãy làm trước rồi đối chiếu phần đáp án.

**Bài 1 — Mâu thuẫn có điều kiện.** Cho `KB=\{X\to Y,\ X\to\neg Y\}`, chưa biết `X`. KB có bất khả thỏa không? Nếu bổ sung sự kiện `X` thì điều gì thay đổi? Giải thích bằng một mô hình hoặc chuỗi suy diễn.

**Bài 2 — Luật dư thừa.** Cho `B=\{P\to Q,\ Q\to R\}`. Luật `P\to R` có dư thừa không? Hãy chứng minh bằng bước resolution hoặc bằng cách giả định `P\land\neg R`.

**Bài 3 — Hai nguồn giải thích.** Với các luật R1, R2, R3 và sự kiện F1 của ví dụ đơn A, hãy tìm **hai tập tiền đề tối tiểu** để suy ra `A`. Vì sao “R3 dư thừa” không có nghĩa “đường giải thích R3 vô nghĩa”?

**Bài 4 — Nhiều lõi mâu thuẫn.** Với toàn bộ R1–R4, F1 và F2, hãy nêu **hai MUS khác nhau**. Nếu chỉ xóa R3, KB có trở lại nhất quán không? Giải thích.

**Bài 5 — Kiểm tra không suy ra được.** Cho `KB=\{P\to Q\}`. Có thể suy ra `Q` không? Hãy chỉ ra một phản mô hình làm KB đúng và `Q` sai. Có thể suy ra `\neg Q` không?

**Bài 6 — Sai phạm vi.** Có hai sự kiện `Active(user7,09{:}00)` và `\neg Active(user7,11{:}00)`. Chúng có mâu thuẫn trực tiếp không? Nếu một hệ thống chỉ lưu `Active(user7)` và `\neg Active(user7)`, lỗi biểu diễn nào có thể đã xảy ra?

**Bài 7 — Kết quả solver.** Một bộ kiểm tra SAT trả `SAT` cho `KB` nhưng `UNSAT` cho `KB\land\neg Z`. Có thể kết luận điều gì về `Z`? Nếu bộ kiểm tra chỉ trả `UNKNOWN` cho truy vấn thứ hai, có được kết luận giống vậy không?

### Tự đối chiếu đáp án

1. **Chưa UNSAT** nếu thiếu `X`: mô hình `X=False`, `Y=False` thỏa cả hai kéo theo. Thêm `X` thì suy ra `Y` và `\neg Y`, làm KB **UNSAT**.
2. **Có.** CNF `\neg P\lor Q` và `\neg Q\lor R` phân giải ra `\neg P\lor R`, tương đương `P\to R`. Hoặc thêm `P\land\neg R` vào nền: suy ra `Q` rồi `R`, mâu thuẫn `\neg R`.
3. Hai justification là **`\{F1,R1,R2\}`** và **`\{F1,R3\}`**. R3 có thể cung cấp đường giải thích ngắn hơn và mang provenance chính sách riêng dù không bổ sung hệ quả logic mới khi R1/R2 còn.
4. Hai MUS là **`\{R1,R2,R4,F1,F2\}`** và **`\{R3,R4,F1,F2\}`**. **Không**, xóa R3 vẫn còn lõi thứ nhất; phải kiểm tra toàn KB sau sửa.
5. **Không suy ra `Q`.** Gán `P=False`, `Q=False` thì `P\to Q=True` nhưng `Q=False`. Cũng **không suy ra `\neg Q`**, vì `P=False`, `Q=True` là một mô hình khác thỏa KB.
6. **Không mâu thuẫn trực tiếp**, vì hai phát biểu thuộc hai thời điểm. Nếu loại bỏ tham số thời gian, hệ thống đã làm mất **phạm vi hiệu lực**, khiến những mệnh đề khác thời điểm trông như phủ định trực tiếp.
7. Vì `KB` khả thỏa và `KB\land\neg Z` bất khả thỏa nên **`KB\models Z`**. Nếu kết quả kiểm tra thứ hai là `UNKNOWN`, **chưa được kết luận**; cần thêm bằng chứng hoặc tiếp tục kiểm tra bằng phương pháp phù hợp.

## Ghi nhớ

**Kiểm tra mâu thuẫn** hỏi liệu toàn bộ tri thức có thể cùng đúng hay không. **Kiểm tra luật dư thừa** hỏi liệu những luật còn lại đã đủ để suy ra luật đang xét hay chưa. **Giải thích suy luận** yêu cầu chỉ rõ những dữ kiện, luật và bước suy diễn dẫn tới từng kết luận, đồng thời nêu rõ các đường thay thế và nhóm tri thức gây xung đột. Với logic cổ điển, KB bất khả thỏa khiến mọi công thức đều là hệ quả, nên cần kiểm tra **tính nhất quán trước khi tin vào câu trả lời**. Khi áp dụng cho AI thực tế, chất lượng của kết luận còn phụ thuộc vào định nghĩa trạng thái, thời điểm, nguồn dữ kiện, ngoại lệ nghiệp vụ và khả năng kiểm tra lại toàn bộ chuỗi suy luận.
