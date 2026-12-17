# Biểu diễn tri thức bằng mệnh đề, luật và quan hệ

## 1. Vì sao hệ thống AI cần biểu diễn tri thức?

Giả sử một doanh nghiệp muốn tự động hỗ trợ người vận hành xử lý phiếu yêu cầu (ticket). Hệ thống nhận những dữ kiện như:

- Phiếu **T42** đang mở.
- Phiếu **T42** có mức ưu tiên cao.
- Phiếu **T42** được giao cho **Lan**.
- **Lan** thuộc nhóm hỗ trợ.

Người vận hành có thể dễ dàng suy ra rằng T42 là phiếu ưu tiên cao, vẫn cần xử lý và đang thuộc phạm vi phụ trách của nhóm hỗ trợ. Nhưng máy tính chỉ làm được điều đó một cách minh bạch nếu ta **biểu diễn được dữ kiện, quan hệ giữa các thực thể và quy tắc suy diễn**.

Đây là nội dung trọng tâm của chương **Tri thức và suy luận** thuộc module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, rồi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình và đánh giá khả năng khái quát hóa. Biểu diễn tri thức giúp xác định những điều hệ thống **đã biết**, những điều **có thể suy ra** bằng quy tắc và những điều **chưa đủ bằng chứng**. Các kết quả suy luận cũng có thể hỗ trợ tạo đặc trưng hoặc giải thích quyết định trong một quy trình học máy.

Sau bài học, người học có thể:

1. Phân biệt **tri thức**, **dữ kiện**, **mệnh đề**, **quan hệ**, **luật** và **truy vấn**.
2. Biểu diễn các phát biểu đơn giản bằng logic mệnh đề và đánh giá đúng các phép nối logic.
3. Chuyển câu có nhiều đối tượng thành **vị từ có tham số** và dùng biến trong luật.
4. Viết luật có tiền đề, kết luận; suy diễn bằng **forward chaining** và **backward chaining**.
5. Phân biệt **không suy ra được** với **suy ra được phủ định**, tránh kết luận sai khi dữ liệu thiếu.
6. Đối chiếu biểu diễn bằng bảng quan hệ, đồ thị tri thức và mã Python minh họa, nhận ra các giới hạn trước khi đưa vào ứng dụng thực tế.

## 2. Các khái niệm nền tảng và một ví dụ thống nhất

**Biểu diễn tri thức (knowledge representation)** là lựa chọn một ngôn ngữ, cấu trúc dữ liệu và ngữ nghĩa để mô tả thế giới đủ rõ ràng cho việc truy vấn và suy luận.

| Khái niệm | Câu hỏi | Ví dụ trong hệ thống ticket |
| --- | --- | --- |
| **Thực thể (entity)** | Đối tượng đang được nói tới là gì? | T42, Lan, nhóm Support |
| **Thuộc tính (attribute)** | Đối tượng có đặc điểm nào? | T42 có trạng thái open |
| **Quan hệ (relation)** | Những đối tượng liên hệ với nhau thế nào? | T42 được giao cho Lan |
| **Dữ kiện (fact)** | Điều gì được khẳng định đúng trong tri thức hiện có? | AssignedTo(T42, Lan) |
| **Mệnh đề (proposition)** | Một phát biểu có thể đúng hoặc sai là gì? | “T42 đang mở” |
| **Luật (rule)** | Nếu một số điều đúng, suy ra điều gì? | Phiếu mở và ưu tiên cao ⇒ cần xem xét sớm |
| **Truy vấn (query)** | Hệ thống cần trả lời điều gì? | “T42 có phải phiếu cần xem xét sớm không?” |
| **Suy diễn (inference)** | Từ dữ kiện và luật có thể kết luận thêm gì? | NeedsPromptReview(T42) |

**Kho tri thức (knowledge base, KB)** thường chứa dữ kiện và luật. **Bộ suy diễn (inference engine)** áp dụng những luật đã chọn để tạo ra các kết luận mới hoặc chứng minh một truy vấn.

Lưu ý: một kho tri thức có thể phản ánh **quy ước nghiệp vụ** chứ không phải chân lý phổ quát. Ví dụ, “phiếu ưu tiên cao đang mở cần xem xét sớm” chỉ là quy tắc mà hệ thống quyết định áp dụng, không phải định lý đúng trong mọi doanh nghiệp.

Một quy trình suy luận đơn giản:

~~~text
Phát biểu nghiệp vụ
        |
        v
Dữ kiện + quan hệ + luật trong KB
        |
        v
Bộ suy diễn / công cụ truy vấn
        |
        v
Kết luận + bằng chứng và nguồn dữ liệu
        |
        v
Người vận hành kiểm tra / hệ thống ra quyết định
~~~

## 3. Biểu diễn bằng logic mệnh đề

### 3.1. Mệnh đề là gì?

Trong **logic mệnh đề (propositional logic)**, một mệnh đề là phát biểu được gán một trong hai giá trị chân lý:

- **True (đúng)**.
- **False (sai)**.

Trong ví dụ cụ thể của phiếu T42, đặt:

- **P**: “T42 đang mở”.
- **Q**: “T42 có mức ưu tiên cao”.
- **R**: “T42 cần được xem xét sớm”.

Các ký hiệu P, Q, R là **mệnh đề hoàn chỉnh**, không phải biến số đại diện cho mọi ticket. Để áp dụng cho nhiều ticket, ta cần vị từ và biến ở phần sau.

Một biểu diễn tri thức ban đầu có thể ghi:

**P = true**, **Q = true** và **(P ∧ Q) → R**.

Từ đó, nếu chấp nhận quy tắc trên, ta suy ra **R = true**.

### 3.2. Các phép nối logic cơ bản

| Ký hiệu | Tên | Ý nghĩa |
| --- | --- | --- |
| **¬P** | Phủ định (NOT) | P không đúng |
| **P ∧ Q** | Hội (AND) | Cả P và Q đều đúng |
| **P ∨ Q** | Tuyển (OR, bao hàm) | Ít nhất một trong P hoặc Q đúng |
| **P → Q** | Kéo theo vật chất (implication) | Nếu P thì Q |
| **P ↔ Q** | Tương đương (biconditional) | P và Q có cùng giá trị chân lý |

Bảng chân trị của phép kéo theo **P → Q**:

| P | Q | P → Q |
| --- | --- | --- |
| Đúng | Đúng | Đúng |
| Đúng | Sai | **Sai** |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Một mệnh đề kéo theo chỉ **sai khi tiền đề đúng nhưng kết luận sai**. Khi tiền đề sai, mệnh đề kéo theo được coi là đúng theo định nghĩa logic cổ điển; nó không khẳng định quan hệ nhân quả.

Vì vậy:

- **P → Q** không có nghĩa **Q → P**.
- Từ **Q** và **P → Q** không thể tự suy ra **P** (lỗi *khẳng định hậu quả*).
- Từ **¬P** và **P → Q** không thể tự suy ra **¬Q** (lỗi *phủ định tiền đề*).
- Trong logic mệnh đề cổ điển, **P → Q** tương đương **¬Q → ¬P** (phản đảo), nhưng không đồng nghĩa hai phép nối đều có thể dùng làm **luật tác nghiệp** theo cách tùy ý.

Cần phân biệt phép kéo theo **→**, vốn là thành phần của một biểu thức logic, với quan hệ **suy ra logic** ký hiệu **⊨**.

### 3.3. Khi nào một kết luận thực sự được suy ra?

Ký hiệu:

**KB ⊨ R**

có nghĩa: **trong mọi cách gán giá trị chân lý khiến tất cả công thức trong KB đúng, R cũng phải đúng**. Đây là khái niệm *logical entailment*.

Ví dụ:

**KB = {P, Q, (P ∧ Q) → R}**.

Mọi mô hình thỏa KB đều phải cho R đúng, nên **KB ⊨ R**. Lập luận dựa trên **modus ponens**:

1. P và Q đều đúng.
2. Do đó P ∧ Q đúng.
3. Có luật (P ∧ Q) → R.
4. Suy ra R.

Ngược lại, nếu KB chỉ chứa **P** và **(P ∧ Q) → R** nhưng chưa biết Q, thì **không thể suy ra R** từ hai công thức đó. Chúng cho phép cả trường hợp Q sai, R sai.

**KB ⊭ R** có nghĩa là chưa chứng minh được R từ KB, **không tự động có nghĩa KB ⊨ ¬R**.

### 3.4. Giới hạn của logic mệnh đề

Nếu có 1.000 ticket, dùng logic mệnh đề thuần túy có thể phải tạo các ký hiệu khác nhau:

**Open_T42**, **Open_T43**, **HighPriority_T42**, **HighPriority_T43**, ...

Rồi ghi lại cùng một kiểu luật cho từng ticket. Cách này khó mở rộng, khó tái sử dụng quy tắc và không thể hiện rõ rằng mỗi mệnh đề đang mô tả **một đối tượng**.

Để nói “mọi ticket có trạng thái mở và độ ưu tiên cao đều cần xem xét sớm”, ta dùng **logic vị từ và biến**.

## 4. Biểu diễn bằng vị từ và quan hệ

### 4.1. Từ mệnh đề cụ thể sang vị từ

**Vị từ (predicate)** mô tả một thuộc tính hoặc quan hệ. Khi thay các tham số bằng các đối tượng cụ thể, ta thu được một phát biểu có thể đúng hoặc sai.

Ví dụ:

- **Open(T42)**: T42 đang mở — vị từ một đối số (unary).
- **HighPriority(T42)**: T42 có độ ưu tiên cao — vị từ một đối số.
- **AssignedTo(T42, Lan)**: T42 được giao cho Lan — vị từ hai đối số (binary).
- **MemberOf(Lan, Support)**: Lan thuộc nhóm Support — vị từ hai đối số.

**Số lượng đối số** được gọi là *arity*. Đối với quan hệ hai đối số, **thứ tự đối số có ý nghĩa**: AssignedTo(ticket, employee) không đồng nghĩa AssignedTo(employee, ticket).

Trong tài liệu này, tên ticket, nhân viên và nhóm dùng làm **hằng (constant)**; các ký hiệu **t, e** dùng làm **biến (variable)**. Cấu trúc này diễn tả được luật áp dụng cho nhiều thực thể mà không phải tạo hàng nghìn phiên bản riêng.

### 4.2. Lượng từ “mọi” và “tồn tại”

Logic vị từ mở rộng logic mệnh đề bằng các lượng từ:

- **∀x**: với mọi x trong miền xét.
- **∃x**: tồn tại ít nhất một x trong miền xét.

Ví dụ:

**∀t [(Open(t) ∧ HighPriority(t)) → NeedsPromptReview(t)]**

Đọc là: “Với mọi t, nếu t đang mở và có độ ưu tiên cao thì t cần được xem xét sớm”.

Một phát biểu khác:

**∃e [AssignedTo(T42,e) ∧ MemberOf(e,Support)]**

Đọc là: “Có ít nhất một nhân viên e được giao T42 và thuộc nhóm Support”.

Cần phân biệt:

- **∀t ∃e AssignedTo(t,e)**: mọi ticket có **ít nhất một** người phụ trách; mỗi ticket có thể có người khác nhau.
- **∃e ∀t AssignedTo(t,e)**: tồn tại **một người** phụ trách **mọi** ticket.

Hai công thức không tương đương. Trong bài toán thực tế, hiểu sai vị trí của lượng từ có thể dẫn đến thiết kế quan hệ hoặc quy tắc sai hoàn toàn.

**Miền xét** và kiểu của biến cũng phải rõ. Nếu t có thể là bất kỳ đối tượng nào thay vì chỉ ticket, nên thêm **Ticket(t)** trong tiền đề hoặc sử dụng miền kiểu hóa khi triển khai.

### 4.3. Quan hệ khác với thuộc tính

Có thể ghi nhận “T42 có trạng thái open” bằng một thuộc tính:

**Status(T42, open)**.

Có thể ghi “T42 được giao cho Lan” bằng một quan hệ:

**AssignedTo(T42, Lan)**.

Nhìn dưới dạng bảng dữ liệu, chúng đều có thể xuất hiện thành các cặp cột. Tuy nhiên, cần thiết kế **ngữ nghĩa và ràng buộc** riêng:

| Biểu diễn | Ý nghĩa | Câu hỏi phải kiểm tra |
| --- | --- | --- |
| Status(ticket, status_value) | Giá trị trạng thái tại thời điểm xác định | Mỗi ticket chỉ có một trạng thái hiện tại hay lưu lịch sử? |
| AssignedTo(ticket, person) | Phân công ticket cho nhân viên | Một ticket có thể có nhiều người phụ trách không? |
| MemberOf(person, team) | Quan hệ thành viên | Một người có thể thuộc nhiều nhóm không? |
| DependsOn(ticket1, ticket2) | Ticket1 phụ thuộc Ticket2 | Quan hệ có hướng hay đối xứng? |
| SameAs(id1, id2) | Hai ID chỉ cùng một thực thể | Ai xác minh việc đồng nhất? |

Không được mặc nhiên xem quan hệ hai chiều: nếu **DependsOn(T42,T43)**, không suy ra **DependsOn(T43,T42)**. Tương tự, AssignedTo và MemberOf có thể là quan hệ **nhiều-nhiều**; nếu chỉ lưu một cột tên người hoặc nhóm, có thể mất thông tin nghiệp vụ.

## 5. Viết luật: từ điều kiện đến kết luận

### 5.1. Luật suy diễn dạng Horn

Một luật thuận tiện cho nhiều bộ suy diễn dựa trên quy tắc có dạng:

**Điều_kiện_1 ∧ Điều_kiện_2 ∧ … ∧ Điều_kiện_k → Kết_luận**.

Trong ví dụ ticket, định nghĩa ba luật:

**R1 — Xác định phiếu do nhóm hỗ trợ phụ trách**

**AssignedTo(t,e) ∧ MemberOf(e,Support) → HandledBySupport(t)**.

**R2 — Xác định phiếu cần xem xét sớm**

**Status(t,open) ∧ Priority(t,high) → NeedsPromptReview(t)**.

**R3 — Đề xuất phiếu để nhóm hỗ trợ ưu tiên xem xét**

**HandledBySupport(t) ∧ NeedsPromptReview(t) → SupportReviewCandidate(t)**.

Trong ngữ cảnh này, **SupportReviewCandidate** là một **kết luận suy diễn** phục vụ lập danh sách; nó không tự động gửi email, chuyển quyền hay thay đổi trạng thái ticket.

Các luật trên là trường hợp **luật Horn xác định (definite Horn rules)**: tiền đề gồm các vị từ dương kết hợp bằng AND và kết luận là một vị từ dương. Cách diễn đạt giúp suy diễn tiến và lùi tương đối đơn giản.

Trong logic vị từ, các biến của luật được hiểu là **lượng hóa phổ quát**. Ví dụ R1 áp dụng với mọi t và e thuộc miền xét. Trong chương trình suy diễn dựa trên dữ kiện hữu hạn, các biến được **gán giá trị cụ thể** sao cho mọi tiền đề khớp với dữ kiện đã biết.

### 5.2. Dữ kiện cụ thể của ví dụ

Giả sử kho tri thức ban đầu chứa:

~~~text
Status(T42, open)
Priority(T42, high)
AssignedTo(T42, Lan)
MemberOf(Lan, Support)

Status(T43, open)
Priority(T43, low)
AssignedTo(T43, An)
MemberOf(An, Sales)
~~~

Từ **R1**, gán t = T42, e = Lan:

- AssignedTo(T42,Lan): có trong KB.
- MemberOf(Lan,Support): có trong KB.
- Suy ra **HandledBySupport(T42)**.

Từ **R2**, gán t = T42:

- Status(T42,open): có trong KB.
- Priority(T42,high): có trong KB.
- Suy ra **NeedsPromptReview(T42)**.

Từ hai kết luận vừa có cùng **t = T42**, áp dụng **R3**:

- Suy ra **SupportReviewCandidate(T42)**.

Đối với **T43**, dữ kiện đã cho không thỏa tiền đề R1 (An thuộc Sales) hoặc R2 (độ ưu tiên low). Do đó bộ suy diễn chỉ với các luật này **không tạo** SupportReviewCandidate(T43). Phát biểu đó **khác với việc chứng minh ¬SupportReviewCandidate(T43)**.

### 5.3. Điều kiện đúng và giới hạn của luật

Khi chuyển quy định nghiệp vụ thành luật, cần kiểm tra:

1. **Điều kiện đủ hay cần?** R2 nói “mở và ưu tiên cao là **đủ** để được xem xét sớm”, không khẳng định chỉ những phiếu đó mới cần xem xét sớm. Nếu có phiếu ưu tiên thấp nhưng gần hết hạn, luật khác cũng có thể đưa ra kết luận tương tự.
2. **Quy tắc có ngoại lệ không?** Nếu phiếu đang bị khóa hoặc chờ phản hồi khách, nghiệp vụ có thể không muốn mở tác vụ xem xét. Luật thuần dương ở trên chưa xét các ngoại lệ.
3. **Luật tạo tri thức hay hành động?** Dẫn xuất **NeedsPromptReview(T42)** là một kết luận. Thực hiện hành động “gửi cảnh báo” cần hệ thống tác vụ, quyền truy cập và điều kiện vận hành riêng.
4. **Nguồn dữ kiện đáng tin tới đâu?** Suy luận đúng theo luật vẫn có thể gây quyết định sai nếu trạng thái ticket đã cũ hoặc người được phân công ghi nhầm.

### 5.4. Luật biểu diễn tri thức không đồng nghĩa luật dự đoán bằng ML

Một luật **Status(t,open) ∧ Priority(t,high) → NeedsPromptReview(t)** quy định kết luận phải được suy ra khi tiền đề đúng trong mô hình đã chọn.

Một mô hình học máy có thể dự đoán **xác suất ticket sẽ quá hạn** dựa trên thời điểm tạo, lịch sử hỗ trợ và nội dung ticket. Kết quả xác suất không tự động là một phát biểu logic chắc chắn. Muốn kết hợp, cần xác định **ngưỡng quyết định**, **chi phí sai sót** và **bộ quy tắc an toàn**; không tự coi dự đoán “0,85” tương đương một dữ kiện hoàn toàn đúng.

## 6. Suy diễn tiến và suy diễn lùi

### 6.1. Suy diễn tiến (forward chaining)

**Forward chaining** bắt đầu từ các dữ kiện đã biết, tìm những luật có tiền đề thỏa, rồi thêm kết luận vào kho tri thức. Quá trình lặp cho đến khi không có dữ kiện mới.

Với ví dụ:

~~~text
Dữ kiện gốc:
Status(T42,open)           Priority(T42,high)
AssignedTo(T42,Lan)        MemberOf(Lan,Support)
        |                             |
        +---- áp dụng R2 -------------+----> NeedsPromptReview(T42)
        |
        +---- áp dụng R1 với AssignedTo/MemberOf
                                      |
                                      v
                              HandledBySupport(T42)
                                      |
                   NeedsPromptReview(T42)
                                      |
                                áp dụng R3
                                      |
                                      v
                          SupportReviewCandidate(T42)
~~~

Có thể xem các bước suy luận là một **bằng chứng (proof trace)**:

| Bước | Kết luận mới | Căn cứ |
| --- | --- | --- |
| 1 | HandledBySupport(T42) | AssignedTo(T42,Lan), MemberOf(Lan,Support), R1 |
| 2 | NeedsPromptReview(T42) | Status(T42,open), Priority(T42,high), R2 |
| 3 | SupportReviewCandidate(T42) | Hai kết luận ở bước 1, 2 và R3 |

Thứ tự bước 1 và 2 có thể hoán đổi. Trong bộ luật **dương, hữu hạn**, khi mọi luật được áp dụng cho đến khi không còn dữ kiện mới, tập kết luận thu được không phụ thuộc vào thứ tự áp dụng luật (nếu thuật toán công bằng và luôn xử lý các suy diễn có thể thực hiện).

**Khi phù hợp:** cần cập nhật danh sách các kết luận suy ra từ toàn bộ KB, chuẩn bị những kết luận thường được truy vấn hoặc kiểm tra ảnh hưởng khi thêm dữ kiện mới.

### 6.2. Suy diễn lùi (backward chaining)

**Backward chaining** bắt đầu từ một mục tiêu/truy vấn và tìm những luật có kết luận khớp với mục tiêu. Sau đó nó biến tiền đề của luật thành các **mục tiêu con**.

Nếu hỏi:

**SupportReviewCandidate(T42)?**

Bộ suy diễn có thể làm như sau:

1. Tìm R3 có kết luận SupportReviewCandidate(t), gán t = T42.
2. Muốn chứng minh mục tiêu cần chứng minh **HandledBySupport(T42)** và **NeedsPromptReview(T42)**.
3. Dùng R1 để chứng minh HandledBySupport(T42): tìm e sao cho **AssignedTo(T42,e)** và **MemberOf(e,Support)**. Dữ kiện cho e = Lan.
4. Dùng R2 để chứng minh NeedsPromptReview(T42): cần **Status(T42,open)** và **Priority(T42,high)**, đều có.
5. Các mục tiêu con thành công, nên truy vấn thành công.

**Khi phù hợp:** trả lời một số truy vấn cụ thể, có nhiều luật nhưng chỉ phần nhỏ liên quan đến câu hỏi hiện tại. Cần chú ý trường hợp luật đệ quy tạo vòng, mục tiêu con lặp hoặc dữ kiện quá lớn; triển khai thường dùng ghi nhớ kết quả, bảng truy vấn hoặc chiến lược tìm kiếm phù hợp.

### 6.3. So sánh hai hướng suy diễn

| Tiêu chí | Forward chaining | Backward chaining |
| --- | --- | --- |
| Điểm xuất phát | Dữ kiện đang biết | Truy vấn/mục tiêu |
| Hướng đi | Từ tiền đề tới kết luận | Từ kết luận tới những điều cần chứng minh |
| Công việc điển hình | Duyệt tất cả luật có thể kích hoạt | Duyệt các luật liên quan tới mục tiêu |
| Phù hợp | Sinh nhiều kết luận, duy trì kết quả suy ra | Trả lời truy vấn chọn lọc |
| Rủi ro chính | Sinh nhiều dữ kiện không cần dùng | Lặp mục tiêu hoặc rẽ nhánh khi có nhiều cách chứng minh |

Hai cách không phải hai hệ logic khác nhau; chúng là **chiến lược tìm chứng minh** trên một hệ dữ kiện và luật tương thích.

## 7. Biểu diễn quan hệ bằng bảng và đồ thị tri thức

### 7.1. Bảng quan hệ

Một hệ quản trị cơ sở dữ liệu quan hệ thường lưu các dữ kiện qua bảng:

**Tickets**

| ticket_id | status | priority |
| --- | --- | --- |
| T42 | open | high |
| T43 | open | low |

**Assignments**

| ticket_id | employee_id |
| --- | --- |
| T42 | Lan |
| T43 | An |

**Memberships**

| employee_id | team_id |
| --- | --- |
| Lan | Support |
| An | Sales |

Để lấy những ticket đang mở, ưu tiên cao và được giao cho thành viên Support, ta có thể dùng phép **JOIN** và lọc điều kiện:

~~~sql
SELECT DISTINCT t.ticket_id
FROM Tickets AS t
JOIN Assignments AS a
  ON a.ticket_id = t.ticket_id
JOIN Memberships AS m
  ON m.employee_id = a.employee_id
WHERE t.status = 'open'
  AND t.priority = 'high'
  AND m.team_id = 'Support';
~~~

Đối với dữ liệu mẫu, kết quả là **T42**. Câu SQL này thực hiện một truy vấn trên **các quan hệ đã lưu** và khớp với điều kiện của những luật R1, R2, R3 ở ví dụ. Tuy nhiên, SQL không mặc nhiên tạo ra hoặc lưu toàn bộ các kết luận logic; các luật và cách diễn giải phải được thiết kế rõ ràng.

**Thiết kế schema** quan trọng: nếu một người có thể thuộc nhiều nhóm, bảng Memberships thường có nhiều dòng cho một employee_id. Nếu một ticket có thể giao nhiều người, bảng Assignments cũng có nhiều dòng. Nén tất cả vào một cột văn bản có thể khiến truy vấn và suy luận sai hoặc khó kiểm chứng.

### 7.2. Đồ thị tri thức (knowledge graph)

Trong mô hình đồ thị, ta mô tả các **nút** (thực thể) và **cạnh có nhãn** (quan hệ). Chẳng hạn:

~~~text
[T42] --AssignedTo--> [Lan] --MemberOf--> [Support]
  |
  +---Status--------> [open]
  |
  +---Priority------> [high]
~~~

Một cách ghi thường gặp là **bộ ba subject–predicate–object**:

~~~text
(T42, AssignedTo, Lan)
(Lan, MemberOf, Support)
(T42, Status, open)
(T42, Priority, high)
~~~

Bộ ba là mô hình cấu trúc dữ liệu. Để suy ra **HandledBySupport(T42)**, hệ thống vẫn cần luật R1, truy vấn nối quan hệ, hoặc cơ chế suy luận đã định nghĩa; **một cạnh đồ thị riêng lẻ không tự tạo ra mọi quan hệ bắc cầu hay quy tắc nghiệp vụ**.

Trong RDF, triple mang ngữ nghĩa của hệ dữ liệu RDF, còn việc suy luận thêm từ từ vựng và ontology phụ thuộc vào ngôn ngữ được áp dụng (ví dụ các quy tắc RDFS/OWL phù hợp). Không nên nói chung rằng “đưa dữ liệu vào knowledge graph thì AI tự hiểu và suy luận chính xác”.

### 7.3. Lựa chọn kiểu biểu diễn

| Kiểu biểu diễn | Thế mạnh | Hạn chế cần lưu ý |
| --- | --- | --- |
| **Mệnh đề logic** | Gọn, dễ chứng minh và tạo bảng chân trị | Khó tổng quát thành nhiều thực thể và quan hệ |
| **Vị từ và luật Horn** | Mô tả quy tắc tổng quát, suy diễn có dấu vết | Cần kiểm soát phạm vi biến, ngoại lệ, phủ định và tính nhất quán |
| **Bảng quan hệ/SQL** | Lưu trữ, ràng buộc dữ liệu và truy vấn hiệu quả | Suy luận nghiệp vụ cần được viết thành truy vấn/luật |
| **Đồ thị tri thức** | Tự nhiên cho quan hệ nhiều bước và liên kết nhiều loại thực thể | Cần ontology, định danh, quy tắc suy luận và kiểm soát chất lượng dữ liệu |
| **Mô hình xác suất/học máy** | Xử lý dự đoán khi nhãn/quan hệ không chắc chắn | Không thay thế các bảo đảm logic của quy tắc cứng |

Các cách trên có thể **kết hợp**. Chẳng hạn, các quan hệ ticket được lưu trong cơ sở dữ liệu, luật suy diễn phát hiện ứng viên ưu tiên, và mô hình học máy ước lượng nguy cơ quá hạn để hỗ trợ sắp xếp thứ tự xử lý.

## 8. Thực hành Python: bộ suy diễn luật dương đơn giản

Đoạn mã sau chỉ dùng **Python tiêu chuẩn** để mô phỏng một bộ suy diễn tiến trên dữ kiện và luật có biến. Mục tiêu là nhìn rõ bước **khớp tiền đề (matching)**, **gán biến (substitution)** và **thêm kết luận**. Đây là minh họa học thuật, không phải bộ máy logic đầy đủ cho quy mô sản xuất.

Quy ước:

- Mỗi dữ kiện là tuple gồm **tên vị từ** và các **đối số**: ví dụ ("Status", "T42", "open").
- Một biến trong luật bắt đầu bằng dấu **?**, ví dụ **?t** hoặc **?e**.
- Luật gồm danh sách tiền đề kết hợp bằng **AND** và một kết luận.
- Mọi biến trong kết luận đã xuất hiện ở ít nhất một tiền đề (**luật an toàn/range-restricted**).
- Không dùng phủ định, hàm sinh thực thể mới, xác suất hay hành động có tác động bên ngoài.

~~~python
facts = {
    ("Status", "T42", "open"),
    ("Priority", "T42", "high"),
    ("AssignedTo", "T42", "Lan"),
    ("MemberOf", "Lan", "Support"),
    ("Status", "T43", "open"),
    ("Priority", "T43", "low"),
    ("AssignedTo", "T43", "An"),
    ("MemberOf", "An", "Sales"),
}

rules = [
    (
        [
            ("AssignedTo", "?t", "?e"),
            ("MemberOf", "?e", "Support"),
        ],
        ("HandledBySupport", "?t"),
    ),
    (
        [
            ("Status", "?t", "open"),
            ("Priority", "?t", "high"),
        ],
        ("NeedsPromptReview", "?t"),
    ),
    (
        [
            ("HandledBySupport", "?t"),
            ("NeedsPromptReview", "?t"),
        ],
        ("SupportReviewCandidate", "?t"),
    ),
]


def match(pattern, fact, bindings):
    """Thử khớp một vị từ với dữ kiện, giữ các gán biến nhất quán."""
    if len(pattern) != len(fact) or pattern[0] != fact[0]:
        return None

    result = dict(bindings)
    for expected, actual in zip(pattern[1:], fact[1:]):
        if expected.startswith("?"):
            if expected in result and result[expected] != actual:
                return None
            result[expected] = actual
        elif expected != actual:
            return None

    return result


def apply_rule(premises, conclusion, known_facts):
    """Sinh những kết luận thỏa mọi tiền đề của một luật."""
    possible_bindings = [{}]

    for premise in premises:
        next_bindings = []
        for bindings in possible_bindings:
            for fact in known_facts:
                new_bindings = match(premise, fact, bindings)
                if new_bindings is not None:
                    next_bindings.append(new_bindings)
        possible_bindings = next_bindings

    for bindings in possible_bindings:
        yield tuple(
            bindings[symbol] if symbol.startswith("?") else symbol
            for symbol in conclusion
        )


def forward_chain(initial_facts, program):
    """Thêm dữ kiện suy ra cho tới khi đạt điểm cố định."""
    known = set(initial_facts)

    while True:
        additions = set()

        for premises, conclusion in program:
            for inferred in apply_rule(premises, conclusion, known):
                if inferred not in known:
                    additions.add(inferred)

        if not additions:
            return known

        known.update(additions)


closure = forward_chain(facts, rules)
inferred_facts = sorted(closure - facts)

for fact in inferred_facts:
    print(fact)

print(
    "T42 cần Support xem xét:",
    ("SupportReviewCandidate", "T42") in closure
)
print(
    "T43 cần Support xem xét:",
    ("SupportReviewCandidate", "T43") in closure
)
~~~

Kết quả dự kiến:

~~~text
('HandledBySupport', 'T42')
('NeedsPromptReview', 'T42')
('SupportReviewCandidate', 'T42')
T42 cần Support xem xét: True
T43 cần Support xem xét: False
~~~

**Điểm quan trọng khi diễn giải:** dòng cuối trả về **False** là kết quả của phép kiểm tra phần tử có thuộc tập **closure** hay không. Trong chương trình này, nó mang nghĩa **không suy diễn được SupportReviewCandidate(T43) từ những dữ kiện và luật đã cung cấp**. Đây **không phải bằng chứng logic rằng T43 chắc chắn không bao giờ cần Support xem xét**.

### 8.1. Tại sao chương trình dừng?

Trong ví dụ:

- Tập hằng được lấy từ dữ kiện và luật là **hữu hạn**.
- Luật không tạo tên thực thể hoặc đối tượng mới.
- Dữ kiện chỉ được **thêm vào**, không xóa hay thay đổi.
- Nếu một vòng lặp không tạo thêm dữ kiện, vòng sau cũng không tạo thêm từ cùng kho tri thức và cùng bộ luật.

Vì số tuple có thể sinh từ những vị từ và hằng hữu hạn là hữu hạn, quá trình sẽ đạt **điểm cố định (fixed point)**. Cơ chế này thường được mô tả là tính **bao đóng suy diễn (deductive closure)** của các luật dương đã cho.

Mã đang duyệt nhiều kết hợp và toàn bộ known_facts cho mỗi tiền đề nên không tối ưu cho kho dữ liệu lớn. Bộ suy diễn thực tế thường lập chỉ mục theo vị từ, tận dụng quan hệ kiểu JOIN, và có thể dùng kỹ thuật **semi-naive evaluation** để chỉ xử lý phần dữ kiện mới xuất hiện.

### 8.2. Nếu dữ kiện mâu thuẫn thì sao?

Giả sử cùng một ticket có hai dòng:

~~~text
Status(T42, open)
Status(T42, closed)
~~~

Bộ mã đơn giản sẽ giữ **cả hai** vì nó chỉ quản lý tập tuple và không biết quy tắc “mỗi ticket có đúng một trạng thái hiện tại”. Nếu nghiệp vụ yêu cầu một trạng thái tại một thời điểm, cần thêm **schema, ràng buộc dữ liệu, dấu thời gian, quy tắc ưu tiên nguồn** hoặc phát hiện mâu thuẫn trước khi suy diễn.

Tương tự, từ **Priority(T42,high)** và **Priority(T42,low)**, luật R2 vẫn suy ra NeedsPromptReview(T42) vì điều kiện high có mặt. Đó là ví dụ cho thấy **suy luận hợp lệ theo cú pháp luật** không bảo đảm dữ liệu đầu vào đã hợp lệ về nghiệp vụ.

## 9. Những lựa chọn ngữ nghĩa ảnh hưởng đến câu trả lời

### 9.1. Giả định thế giới mở và thế giới đóng

Hai cách hiểu phổ biến về dữ kiện **không có trong KB**:

| Cách hiểu | Khi không tìm thấy Status(T44,open) | Bối cảnh thường gặp |
| --- | --- | --- |
| **Thế giới mở (open-world assumption)** | Chưa biết T44 có open hay không; thiếu dữ kiện không suy ra phủ định | Đồ thị tri thức, thông tin thu thập chưa đầy đủ |
| **Thế giới đóng (closed-world assumption)** | Trong miền dữ liệu và quy ước truy vấn cụ thể, có thể tạm xem dữ kiện không có là sai | Nhiều truy vấn cơ sở dữ liệu hoặc hệ quy tắc vận hành |

Đây là **quy ước suy diễn**, không chỉ là cú pháp lưu trữ. Ví dụ nếu dữ liệu lưu trong SQL chưa đồng bộ, coi “không tìm thấy trạng thái open” là “đã đóng” sẽ đưa ra kết luận sai. Khi quyết định áp dụng giả định thế giới đóng, phải xác định **miền nào được xem là đầy đủ**.

### 9.2. Phủ định cổ điển và phủ định do không chứng minh được

**¬Open(T42)** là phát biểu phủ định tường minh trong logic cổ điển. Còn truy vấn không tìm thấy **Open(T42)** chỉ thể hiện không có bằng chứng dương trong tập dữ kiện đang xét.

Một số ngôn ngữ luật hỗ trợ **negation as failure** (phủ định theo thất bại chứng minh), nhưng ý nghĩa của nó phụ thuộc ngữ nghĩa hệ thống và điều kiện để suy diễn an toàn. Không nên thay việc kiểm tra **không có dữ kiện** bằng **sự kiện phủ định chắc chắn** nếu chưa quy định rõ cách hiểu.

Ví dụ: hệ thống không tìm thấy **PaymentConfirmed(O17)**. Trong quy trình đặt hàng, điều đó có thể có nghĩa dữ liệu thanh toán chưa cập nhật, chứ không chứng minh **PaymentRejected(O17)**. Hai trạng thái “chưa xác nhận” và “đã từ chối” phải được mô hình hóa riêng nếu có ảnh hưởng đến hành động.

### 9.3. Tính đơn điệu và ngoại lệ

Với các luật dương dạng Horn của ví dụ, nếu thêm dữ kiện mới mà không xóa dữ kiện cũ, các kết luận đã suy ra **không mất đi**. Đây là tính **đơn điệu (monotonicity)**.

Nhưng nhiều quy định trong đời thực có ngoại lệ:

> “Phiếu ưu tiên cao đang mở cần xem xét sớm, trừ khi đã được người trực ca xử lý.”

Cách nói “trừ khi” đòi hỏi thiết kế trạng thái bổ sung, luật có điều kiện hoặc cơ chế suy luận xử lý ngoại lệ. Nếu chỉ dùng luật dương **Open ∧ High → NeedsPromptReview**, việc thêm dữ kiện “đã xử lý” sẽ **không tự thu hồi** kết luận cũ.

Có thể điều chỉnh mô hình bằng cách đưa trạng thái quy trình chính xác vào điều kiện, cập nhật hoặc rút dữ kiện theo thời điểm, hoặc dùng hệ thống luật có ngữ nghĩa phủ định và ngoại lệ được quy định rõ. Không nên ghép một quy tắc “NOT” tùy ý khi chưa phân biệt **đã chứng minh sai** và **chưa có dữ liệu**.

### 9.4. Thời gian, nguồn gốc và sự không chắc chắn

Một dữ kiện trong hệ vận hành có thể có thêm:

- **Thời điểm hiệu lực:** Status(T42,open) đúng vào lúc nào?
- **Nguồn:** Dữ kiện đến từ hệ thống ticket, người nhập tay hay mô hình dự đoán?
- **Mức tin cậy:** Giá trị do sensor hoặc mô hình dự đoán có xác suất sai không?
- **Phạm vi:** Quan hệ MemberOf(Lan,Support) có hiệu lực trong dự án nào?

Nếu một người đã chuyển nhóm, suy diễn từ dữ kiện thành viên cũ có thể không còn đúng. Có thể mô hình hóa bằng quan hệ có thời gian, chẳng hạn **MemberOfDuring(Lan,Support,start,end)**, hoặc lưu phiên bản dữ kiện và kiểm tra tính hiệu lực khi truy vấn.

Trong suy luận logic cổ điển, dữ kiện được giả định đúng **trong KB đang xét**; điều này khác với việc khẳng định tất cả dữ liệu nguồn chắc chắn đúng ngoài đời. Với dữ kiện bất định, có thể dùng mô hình xác suất hoặc hệ thống quản lý bằng chứng và độ tin cậy phù hợp.

### 9.5. Định danh thực thể

Một người có thể xuất hiện với nhiều ID hoặc tên: **Lan**, **LAN-001**, **NguyenThiLan**. Nếu là cùng một người nhưng hệ thống coi là ba thực thể, phép nối quan hệ có thể không khớp.

Ngược lại, hai người trùng tên **Lan** không nhất thiết là cùng thực thể. Nên dùng **ID ổn định và nhất quán**, định nghĩa rõ quy tắc đồng nhất thực thể; không tự suy ra đồng nhất chỉ từ hai chuỗi tên giống nhau.

## 10. Kết hợp suy luận với học máy trong AI_MACHINE_LEARNING

Biểu diễn tri thức và học máy hỗ trợ các mục tiêu khác nhau:

| Câu hỏi | Hướng phù hợp |
| --- | --- |
| “Theo quy định, ticket nào phải được nhóm Support xem xét?” | Luật và truy vấn quan hệ |
| “Các bước xử lý ticket nào được phép tiếp theo?” | Biểu diễn trạng thái, hành động và tìm kiếm/lập kế hoạch |
| “Ticket nào có xác suất quá hạn cao?” | Mô hình dự đoán từ dữ liệu lịch sử |
| “Vì sao T42 được chọn để xem xét?” | Dấu vết dữ kiện + luật hoặc giải thích mô hình theo phương pháp tương ứng |
| “Thứ tự xử lý nào giảm tổng thời gian trễ?” | Tối ưu/tìm kiếm kết hợp dữ liệu và có thể kết hợp dự đoán thời lượng |

### 10.1. Dùng tri thức làm đặc trưng

Từ dữ kiện và luật, ta có thể xây dựng những đặc trưng như:

- **is_open**: ticket đang mở.
- **is_high_priority**: ticket có ưu tiên cao.
- **handled_by_support**: suy diễn từ AssignedTo và MemberOf.
- **ticket_age_hours**: số giờ kể từ khi tạo ticket, với mốc thời gian đo rõ ràng.

Mô hình phân loại có thể dùng các đặc trưng này để ước lượng **nguy cơ quá hạn**. Tuy nhiên:

- Chỉ dùng dữ liệu **có sẵn tại thời điểm cần dự đoán**.
- Không suy diễn hoặc đưa vào đặc trưng các sự kiện chỉ biết **sau khi đã xảy ra quá hạn**.
- Không dùng một kết luận luật vừa được định nghĩa từ chính **nhãn đích** để “dự đoán” nhãn đó, vì có thể tạo ra **rò rỉ nhãn (target leakage)**.
- Nếu cần đánh giá khả năng tổng quát hóa, kiểm tra trên các ticket khác hoặc giai đoạn khác chưa được dùng để thiết kế hoặc lựa chọn quy tắc/mô hình.

### 10.2. Suy luận có giải thích và giới hạn của nó

Một ưu điểm của suy luận dựa trên luật là có thể lưu **chứng cứ**:

~~~text
SupportReviewCandidate(T42)
  <- R3: HandledBySupport(T42) và NeedsPromptReview(T42)
  <- R1: AssignedTo(T42,Lan), MemberOf(Lan,Support)
  <- R2: Status(T42,open), Priority(T42,high)
~~~

Chuỗi giải thích này cho biết kết luận được suy ra **từ những dữ kiện và luật nào**. Nó không tự chứng minh rằng quy tắc nghiệp vụ là công bằng, đầy đủ hoặc dữ kiện nguồn chính xác. Để ra quyết định nhạy cảm, cần xem thêm chất lượng nguồn, ngoại lệ và quyền quyết định của con người.

## 11. Quy trình thiết kế kho tri thức thực tế

Có thể thực hiện lần lượt:

1. **Xác định câu hỏi cần trả lời.** Ví dụ: “Ticket nào cần được nhóm hỗ trợ xem xét trước?”
2. **Khoanh phạm vi thực thể.** Ticket, nhân viên, nhóm, trạng thái, mức ưu tiên; phân biệt ID với tên hiển thị.
3. **Định nghĩa quan hệ và miền đối số.** Ví dụ AssignedTo(ticket,employee), MemberOf(employee,team); chỉ rõ hướng quan hệ và số lượng giá trị được phép.
4. **Ghi dữ kiện mẫu.** Dùng vài đối tượng cụ thể, kèm nguồn và thời điểm nếu có ảnh hưởng.
5. **Viết luật với tiền đề đủ rõ.** Phân biệt điều kiện đủ/cần, ngoại lệ, hành động thực thi và kết luận suy diễn.
6. **Chọn ngữ nghĩa thiếu dữ kiện.** Mở hay đóng ở từng nguồn; có hỗ trợ phủ định và cập nhật sự kiện không?
7. **Thiết kế truy vấn và dấu vết chứng minh.** Kết luận nào cần truy xuất nguồn, luật và giá trị biến?
8. **Kiểm thử trường hợp đúng, sai, thiếu và mâu thuẫn.** Ví dụ ticket chưa có priority, ticket có hai trạng thái, một nhân viên thuộc hai nhóm, hai ticket trùng tên hiển thị.
9. **Đối chiếu với mục tiêu nghiệp vụ.** Luật suy diễn đúng theo logic chưa chắc phản ánh đầy đủ quy trình vận hành.
10. **Nếu kết hợp học máy, giữ riêng dữ liệu đánh giá.** Kiểm soát rò rỉ dữ liệu, đặc trưng lấy từ tương lai và việc thay đổi phân phối.

Một mẫu mô tả ngắn:

~~~text
Bài toán:
Câu hỏi/truy vấn:
Thực thể và ID:
Quan hệ và ý nghĩa từng đối số:
Dữ kiện đầu vào + nguồn + thời điểm:
Luật:
  Nếu <các tiền đề>
  Thì <kết luận>
Ngữ nghĩa dữ liệu thiếu:
Ngoại lệ và ràng buộc:
Dấu vết giải thích mong muốn:
Ca kiểm thử đúng / thiếu / mâu thuẫn:
~~~

## 12. Những lỗi phổ biến

| Lỗi | Hậu quả | Cách kiểm tra và sửa |
| --- | --- | --- |
| Nhầm **P → Q** với **Q → P** | Suy ra tiền đề từ hậu quả | Kiểm tra bảng chân trị và hướng của luật |
| Nhầm “không suy ra được” với “sai” | Kết luận phủ định khi dữ liệu còn thiếu | Xác định giả định thế giới mở/đóng |
| Viết luật dựa vào một ví dụ nhưng áp dụng cho mọi trường hợp | Kết luận sai với ngoại lệ | Kiểm tra lượng từ, miền xét và ràng buộc nghiệp vụ |
| Đảo thứ tự đối số của quan hệ | JOIN sai, suy luận sai thực thể | Định nghĩa schema và kiểu cho từng đối số |
| Gộp quan hệ nhiều-nhiều thành một cột | Mất thành viên hoặc phân công | Lưu quan hệ bằng bảng/đồ thị đúng số lượng |
| Dữ kiện không có thời gian hiệu lực | Suy diễn từ trạng thái cũ | Bổ sung timestamp và quy tắc cập nhật |
| Không kiểm tra dữ kiện mâu thuẫn | Một ticket có thể vừa open vừa closed | Thêm ràng buộc schema, kiểm tra nguồn |
| Coi luật suy diễn như hành động tự động | Có thể gây thay đổi nghiệp vụ ngoài ý muốn | Tách kết luận, quyết định và thao tác có tác động |
| Coi đồ thị tri thức tự sinh mọi suy diễn | Truy vấn không có luật/ontology sẽ không trả kết luận mong đợi | Định nghĩa luật và cơ chế suy diễn rõ ràng |
| Coi dự báo xác suất là sự thật logic | Đưa ra quyết định quá chắc chắn | Giữ xác suất, ngưỡng và độ tin cậy tách biệt |
| Tạo đặc trưng từ thông tin tương lai | Kết quả đánh giá ML quá lạc quan | Khóa thời điểm dự đoán và kiểm thử tách biệt |

## 13. Bài tập tự luyện

### Bài 1 — Mệnh đề và suy ra logic

Đặt P = “T55 đang mở”, Q = “T55 có ưu tiên cao”, R = “T55 cần xem xét sớm”. Kho tri thức có:

**P** và **(P ∧ Q) → R**.

a. Có thể suy ra R không? Vì sao?  
b. Nếu bổ sung **Q**, có thể suy ra R không?  
c. Nếu chỉ biết R và (P ∧ Q) → R, có thể suy ra P hoặc Q không?

### Bài 2 — Viết vị từ và luật tổng quát

Hệ thống quản lý thiết bị có các quan hệ **LocatedIn(device,room)**, **RoomHasHazard(room)** và **RequiresInspection(device)**.

a. Viết luật: “Thiết bị nằm trong phòng có rủi ro phải được kiểm tra”.  
b. Nếu có LocatedIn(D1,R1) và RoomHasHazard(R1), suy ra gì?  
c. Nếu chỉ có LocatedIn(D2,R2), có được kết luận **¬RequiresInspection(D2)** không?

### Bài 3 — Suy luận nhiều bước

Cho các dữ kiện:

~~~text
Status(T77, open)
Priority(T77, high)
AssignedTo(T77, Minh)
MemberOf(Minh, Support)
~~~

Và dùng R1, R2, R3 ở mục 5.

a. Liệt kê các kết luận mới có thể suy ra.  
b. Hãy viết một dấu vết chứng minh ngắn cho SupportReviewCandidate(T77).  
c. Nếu bỏ MemberOf(Minh,Support), kết luận nào không còn suy ra từ bộ luật này?

### Bài 4 — Quan hệ và lượng từ

Xét hai phát biểu:

- **A:** Mọi ticket đều được giao cho ít nhất một nhân viên.
- **B:** Có một nhân viên được giao cho mọi ticket.

a. Viết A và B bằng ∀, ∃ và AssignedTo(t,e).  
b. Cho hai ticket T1, T2 được giao lần lượt cho Lan và An (không có phân công khác). A đúng hay sai? B đúng hay sai?  
c. Có thể suy từ A ra B không?

### Bài 5 — Thiếu dữ kiện và cập nhật

Một kho tri thức chỉ biết:

~~~text
Status(T90, open)
AssignedTo(T90, Lan)
~~~

Không có dữ kiện Priority(T90,high), cũng không có Priority(T90,low).

a. Có thể suy ra NeedsPromptReview(T90) theo R2 không?  
b. Có thể suy ra chắc chắn ¬NeedsPromptReview(T90) không?  
c. Nếu nguồn gửi thêm Priority(T90,high), điều gì thay đổi?  
d. Nếu sau đó nguồn báo Status(T90,closed), vì sao cần quyết định cách quản lý dữ kiện cũ thay vì chỉ thêm một tuple mới?

### Bài 6 — Lựa chọn suy luận hay học máy

Đội vận hành có hai câu hỏi:

- **(1)** “Theo quy định hiện tại, ticket nào được phân cho nhân viên của nhóm Support và đang có mức ưu tiên cao?”
- **(2)** “Trong số các ticket mới, ticket nào có nguy cơ bị quá hạn trong 24 giờ tới?”

Với mỗi câu hỏi, hãy chọn biểu diễn/giải pháp phù hợp, nêu dữ liệu cần có và một rủi ro cần kiểm tra.

---

## 14. Đáp án tự đối chiếu

**Bài 1.**

- a. **Chưa suy ra R**. Thiếu Q, nên chưa chứng minh được P ∧ Q.
- b. **Có**. Từ P và Q suy ra P ∧ Q, áp dụng luật để suy ra R.
- c. **Không**. Biết R đúng không đồng nghĩa tiền đề P ∧ Q đúng; đó là lỗi khẳng định hậu quả.

**Bài 2.**

- a. **∀d∀r [(LocatedIn(d,r) ∧ RoomHasHazard(r)) → RequiresInspection(d)]**.
- b. Với d = D1, r = R1, suy ra **RequiresInspection(D1)**.
- c. **Không**, vì thiếu RoomHasHazard(R2) không phải chứng minh phòng an toàn. Nếu dùng giả định thế giới đóng cho dữ liệu cụ thể, phải nêu rõ quy ước và giới hạn phạm vi.

**Bài 3.**

- a. Suy ra **HandledBySupport(T77)**, **NeedsPromptReview(T77)** và **SupportReviewCandidate(T77)**.
- b. R1 từ AssignedTo(T77,Minh) và MemberOf(Minh,Support) tạo HandledBySupport(T77); R2 từ Status(T77,open) và Priority(T77,high) tạo NeedsPromptReview(T77); R3 kết hợp hai kết luận đó tạo SupportReviewCandidate(T77).
- c. Không còn suy ra **HandledBySupport(T77)**, nên cũng không suy ra **SupportReviewCandidate(T77)** qua R3; vẫn suy ra **NeedsPromptReview(T77)** từ R2.

**Bài 4.**

- a. A: **∀t ∃e AssignedTo(t,e)**. B: **∃e ∀t AssignedTo(t,e)** (hiểu miền t là ticket, e là nhân viên).
- b. A **đúng** vì T1 và T2 đều có người phụ trách; B **sai** vì không ai phụ trách cả hai ticket theo dữ liệu đã cho và giả định đây là toàn bộ quan hệ phân công.
- c. **Không**. A cho phép mỗi ticket có một nhân viên khác nhau; B đòi cùng một nhân viên phụ trách tất cả.

**Bài 5.**

- a. **Không**, vì R2 cần đủ cả Status(T90,open) và Priority(T90,high).
- b. **Không** theo ngữ nghĩa thế giới mở của logic suy diễn đang xét; thiếu bằng chứng dương không chứng minh phủ định.
- c. Khi thêm Priority(T90,high), tiền đề R2 được thỏa nên **NeedsPromptReview(T90)** được suy ra.
- d. Nếu vẫn lưu Status(T90,open) và thêm Status(T90,closed) như hai trạng thái hiện tại, hệ thống có dữ kiện **mâu thuẫn với ràng buộc một trạng thái hiện tại**. Cần cập nhật, lưu lịch sử kèm thời gian hoặc có quy tắc chọn phiên bản có hiệu lực.

**Bài 6.**

- (1) Dùng **quan hệ và luật/truy vấn**: AssignedTo(ticket,employee), MemberOf(employee,Support), Priority(ticket,high), có thể thêm Status nếu quy định đòi hỏi; rủi ro là phân công hoặc thành viên nhóm **không cập nhật**, dẫn đến kết luận sai.
- (2) Dùng **mô hình dự đoán** từ lịch sử ticket, thời điểm tạo, trạng thái, nhân viên phụ trách, tải công việc và các đặc trưng có sẵn **tại thời điểm dự đoán**. Cần nhãn “có quá hạn trong 24 giờ tiếp theo hay không” và đánh giá trên dữ liệu chưa thấy; rủi ro là **rò rỉ thông tin tương lai**, mất cân bằng lớp hoặc thay đổi phân phối.

## 15. Ghi nhớ

- **Mệnh đề** biểu diễn một phát biểu đúng/sai; **vị từ** cho phép nói về thuộc tính và quan hệ giữa nhiều đối tượng.
- **Luật** nối điều kiện với kết luận, giúp tái sử dụng quy tắc trên nhiều thực thể; cần hiểu chính xác chiều kéo theo và phạm vi biến.
- **Forward chaining** đi từ dữ kiện tới các kết luận; **backward chaining** đi từ truy vấn tới những dữ kiện cần chứng minh.
- **Bảng quan hệ** và **đồ thị tri thức** là cách tổ chức và truy vấn thực thể/quan hệ; khả năng suy luận đến từ **ngữ nghĩa và luật được định nghĩa**.
- **Không có dữ kiện** không tự động đồng nghĩa một phát biểu **sai**. Cách hiểu tùy thuộc giả định thế giới mở/đóng và ngữ nghĩa phủ định.
- Trước khi dùng suy luận trong sản phẩm, cần kiểm tra **chất lượng nguồn, định danh thực thể, thời gian hiệu lực, mâu thuẫn, ngoại lệ và dấu vết giải thích**.
- Khi kết hợp học máy, hãy phân biệt **kết luận logic** với **dự đoán xác suất**, và chỉ dùng đặc trưng có tại thời điểm cần ra quyết định.

Một bài toán được biểu diễn tốt cho phép trả lời ba câu hỏi: **Hệ thống biết những gì? Dựa trên quy tắc nào nó suy ra điều mới? Và điều gì vẫn chưa đủ bằng chứng để kết luận?** Đó là nền tảng để xây dựng các hệ thống suy luận đáng tin cậy và kiểm chứng được.
