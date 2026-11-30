# Suy luận hợp lệ, giả thiết, kết luận và lỗi suy luận thường gặp

“Nếu học viên đã đăng ký và thanh toán thì học viên được truy cập khóa học.” Một người nhìn thấy học viên **đã được truy cập** rồi kết luận người ấy **chắc chắn đã thanh toán**. Kết luận đó nghe có vẻ hợp lý, nhưng có thực sự suy ra từ quy tắc ban đầu? Nếu quản trị viên được cấp quyền theo một cơ chế khác, kết luận sẽ sai.

Trong khoa học máy tính, những nhầm lẫn như vậy không chỉ xuất hiện trong tranh luận. Chúng có thể trở thành lỗi trong điều kiện `if`, truy vấn cơ sở dữ liệu, quy tắc phân quyền, thuật toán và cách diễn giải kết quả kiểm thử. Muốn lập luận đáng tin cậy, ta phải tách rõ **giả thiết**, **quy tắc suy diễn**, **kết luận**, đồng thời hiểu chính xác thế nào là **hợp lệ** và tìm được **phản ví dụ** khi suy luận không hợp lệ.

Bài học thuộc phần **Logic và suy luận** trong nền tảng khoa học máy tính. Nó kết nối tư duy tính toán, logic hình thức, thuật toán, lập trình, cấu trúc dữ liệu, kiểm thử và việc vận hành ứng dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết mệnh đề, giả thiết, kết luận, giả định nền và các phép nối logic.
2. Phân biệt **lập luận hợp lệ** với **lập luận có tiền đề đúng** và **lập luận vững chắc**.
3. Áp dụng một số quy tắc suy diễn đúng như *modus ponens*, *modus tollens*, loại trừ trường hợp và suy luận với lượng từ.
4. Bác bỏ một suy luận bằng **phản ví dụ** hoặc một phép gán giá trị chân lý.
5. Phát hiện các lỗi thường gặp: khẳng định hệ quả, phủ định tiền đề, nhầm điều kiện cần với đủ, đánh tráo khái niệm, suy rộng vội vàng và nhầm tương quan với nhân quả.
6. Biến một quy tắc nghiệp vụ thành biểu thức Boolean, kiểm tra bằng bảng chân trị và lập trình, đồng thời biết giới hạn của chứng minh so với hành vi hệ thống thực tế.

## 1. Một lập luận gồm những thành phần nào?

**Lập luận** (*argument*) là việc đưa ra một hoặc nhiều **tiền đề** (*premises*) để hỗ trợ một **kết luận** (*conclusion*). Tiền đề có thể là dữ kiện, định nghĩa, quy tắc hoặc giả định được chấp nhận tạm thời.

Ví dụ:

> Tiền đề 1: Nếu hệ thống nhận được mã xác minh hợp lệ thì yêu cầu được đánh dấu đã xác minh.
>
> Tiền đề 2: Yêu cầu X đã nhận được mã xác minh hợp lệ.
>
> Kết luận: Yêu cầu X được đánh dấu đã xác minh.

Để kiểm tra suy luận, trước tiên cần hiểu những điều sau:

| Thành phần | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| Mệnh đề | Phát biểu có thể xác định đúng hoặc sai trong một ngữ cảnh rõ ràng | Phát biểu có đủ rõ để đánh giá chân trị không? |
| Tiền đề | Điều được chấp nhận làm điểm xuất phát của lập luận | Tiền đề đến từ dữ liệu, quy tắc hay giả định? |
| Giả định nền | Điều được hiểu ngầm, nhưng có thể quyết định kết luận | Có trường hợp ngoại lệ hoặc dữ liệu thiếu không? |
| Quy tắc suy diễn | Cách chuyển từ các tiền đề thành kết luận | Mẫu suy luận có bảo toàn chân lý không? |
| Kết luận | Điều người lập luận muốn suy ra | Nó được bảo đảm, chỉ có khả năng, hay chưa được hỗ trợ? |

Một câu hỏi như “Người dùng đã đăng nhập chưa?” **không** phải mệnh đề khẳng định đúng/sai cho đến khi có thông tin và ngữ cảnh. Câu “Hệ thống nhanh” cũng chưa đủ chính xác nếu không nêu phép đo và ngưỡng. Khi xây dựng đặc tả, ta cần biến phát biểu mơ hồ thành điều kiện có thể đánh giá.

### Mô hình ba bước

~~~mermaid
flowchart LR
    A["Giả thiết và dữ kiện"] --> B["Quy tắc suy diễn hợp lệ"]
    B --> C["Kết luận được bảo đảm<br/>nếu tiền đề đúng"]
    A --> D["Đánh giá nguồn và giả định"]
    D --> E["Tiền đề thực sự có đúng?<br/>Có thiếu điều kiện?"]
~~~

Hai nhánh phải được xem xét riêng: **hình thức suy luận** và **độ tin cậy của tiền đề**. Một lập luận có thể đúng về hình thức nhưng dựa trên dữ liệu sai.

## 2. Cơ sở logic mệnh đề

Trong **logic mệnh đề** (*propositional logic*), mỗi biến như P, Q, R đại diện cho một mệnh đề có giá trị **Đúng (T)** hoặc **Sai (F)**. Ta dùng các phép nối để tạo biểu thức phức hợp.

| Ký hiệu | Đọc là | Điều kiện đúng |
| --- | --- | --- |
| `¬P` | không P | P sai |
| `P ∧ Q` | P và Q | cả P, Q đều đúng |
| `P ∨ Q` | P hoặc Q (bao hàm) | có ít nhất một trong hai đúng |
| `P → Q` | nếu P thì Q | chỉ sai khi P đúng và Q sai |
| `P ↔ Q` | P khi và chỉ khi Q | P và Q có cùng giá trị chân lý |

**“Hoặc” trong logic mệnh đề thường là hoặc bao hàm:** P ∨ Q đúng cả khi P và Q cùng đúng. “Chọn đúng một trong hai” là phép hoặc loại trừ (XOR), cần phát biểu riêng.

### 2.1. Bảng chân trị của phép kéo theo

Điểm dễ nhầm nhất là `P → Q`. Trong logic cổ điển, đây là **kéo theo vật chất** (*material implication*):

| P | Q | P → Q |
| :---: | :---: | :---: |
| Đúng | Đúng | Đúng |
| Đúng | Sai | **Sai** |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Vì vậy “Nếu P thì Q” **không tự nói** rằng P là nguyên nhân của Q; cũng không khẳng định P đã xảy ra. Nó chỉ cấm trường hợp **P đúng mà Q sai**. Khi P sai, mệnh đề kéo theo được coi là đúng theo định nghĩa bảng chân trị, đôi khi gọi là **đúng một cách rỗng** (*vacuously true*).

Ví dụ quy tắc: “Nếu sinh viên đã nộp đủ hồ sơ thì yêu cầu được chuyển sang trạng thái xét duyệt.” Một yêu cầu **chưa nộp đủ** không làm quy tắc trên sai, bất kể yêu cầu ấy được xét duyệt bằng một ngoại lệ hay chưa.

Trong ngôn ngữ tự nhiên, từ “nếu” đôi khi gợi ý quan hệ nhân quả hoặc liên hệ thời gian. Khi chuyển sang logic hình thức, cần chỉ rõ ta đang dùng kéo theo vật chất, quan hệ nhân quả hay một quy tắc vận hành khác.

### 2.2. Đọc phép phủ định và dấu ngoặc

- `¬(P ∧ Q)` tương đương `¬P ∨ ¬Q`.
- `¬(P ∨ Q)` tương đương `¬P ∧ ¬Q`.
- `P → Q` tương đương `¬P ∨ Q`.
- `P ↔ Q` tương đương `(P → Q) ∧ (Q → P)`.

Đây là các **tương đương logic** đúng với mọi phép gán T/F trong logic mệnh đề cổ điển. Dùng ngoặc rõ ràng giúp tránh nhầm phạm vi phủ định: “không phải cả hai cùng đúng” không có nghĩa “cả hai cùng sai”.

## 3. Suy luận hợp lệ khác tiền đề đúng và kết luận đúng

Một lập luận **hợp lệ** (*valid*) khi **không tồn tại** trường hợp mà **tất cả tiền đề đều đúng nhưng kết luận sai**. Đây là một tính chất **về cấu trúc suy diễn**, không phải nhận xét rằng nội dung ngoài đời đã được kiểm tra.

Ký hiệu:

~~~text
Γ ⊨ C

Nghĩa là: với mọi cách diễn giải làm tất cả tiền đề trong Γ đúng,
kết luận C cũng đúng.
~~~

Phân biệt ba câu hỏi:

1. **Lập luận có hợp lệ không?** Có thể có phản ví dụ làm tiền đề đúng và kết luận sai không?
2. **Tiền đề có đúng trong thực tế không?** Có bằng chứng, điều kiện, thời điểm và dữ liệu đáng tin không?
3. **Kết luận có thực sự đúng không?** Có thể xác nhận qua dữ liệu hoặc quan sát độc lập không?

Nếu **lập luận hợp lệ** và **mọi tiền đề thực sự đúng**, ta có một **lập luận vững chắc** (*sound argument*) trong nghĩa suy diễn: kết luận được bảo đảm đúng.

### Ví dụ: hợp lệ nhưng tiền đề sai

~~~text
Tiền đề 1: Mọi máy tính đều không cần điện năng.
Tiền đề 2: Máy A là một máy tính.
Kết luận: Máy A không cần điện năng.
~~~

Mẫu suy luận “mọi X có tính chất Y; A là X; vậy A có Y” là **hợp lệ**. Nhưng tiền đề 1 sai đối với máy tính thông thường. Lập luận do đó **không vững chắc**, dù hình thức suy luận không sai.

### Ví dụ: kết luận đúng nhưng suy luận không hợp lệ

~~~text
Tiền đề: Nếu một số chia hết cho 4 thì nó là số chẵn.
Tiền đề: 6 là số chẵn.
Kết luận: 6 chia hết cho 4.
~~~

Ở ví dụ này, kết luận sai. Nhưng ngay cả khi thay 6 bằng 8, khiến kết luận đúng, **mẫu suy luận** vẫn không hợp lệ. Độ đúng ngẫu nhiên của một kết luận không sửa được cấu trúc lập luận.

**Quy tắc thực hành:** Khi đánh giá hợp lệ, đừng chỉ hỏi kết luận tình cờ đúng không; hãy hỏi liệu tiền đề **bắt buộc** kết luận phải đúng trong **mọi** trường hợp thỏa tiền đề hay không.

## 4. Những quy tắc suy diễn hợp lệ cơ bản

Các quy tắc này là “khối xây dựng” cho chứng minh toán học, suy luận trong mã nguồn và kiểm tra điều kiện nghiệp vụ.

### 4.1. Modus ponens: khẳng định tiền đề

~~~text
P → Q
P
─────
Q
~~~

Ví dụ: “Nếu giao dịch được xác thực thì hệ thống đánh dấu trạng thái VERIFIED”; giao dịch X đã được xác thực; suy ra trạng thái X là VERIFIED **nếu quy tắc đang áp dụng đúng**.

### 4.2. Modus tollens: phủ định hệ quả

~~~text
P → Q
¬Q
─────
¬P
~~~

Ví dụ: “Mọi bản ghi đã được xử lý thành công đều có mã kết quả SUCCESS”; bản ghi X **không** có mã SUCCESS; kết luận X **không thuộc nhóm đã được xử lý thành công** theo quy tắc và cách hiểu mã kết quả đã nêu. Cần phân biệt “không có mã” với “chưa kiểm tra mã”; thiếu thông tin chưa chắc là mệnh đề phủ định.

### 4.3. Tam đoạn luận giả định

~~~text
P → Q
Q → R
─────
P → R
~~~

Ví dụ: “Nếu nhập dữ liệu đúng định dạng thì bộ giải mã chấp nhận”; “nếu bộ giải mã chấp nhận thì dữ liệu được chuyển sang bước chuẩn hóa”; suy ra điều kiện nhập đúng định dạng **đủ để** dữ liệu được chuyển sang chuẩn hóa, giả sử hai quy tắc có hiệu lực đồng thời.

### 4.4. Tam đoạn luận tuyển

~~~text
P ∨ Q
¬P
─────
Q
~~~

Quy tắc này vẫn hợp lệ khi ∨ là **hoặc bao hàm**. Ví dụ dịch vụ chạy trên máy A hoặc B; máy A không chạy dịch vụ; vậy dịch vụ chạy trên B — với điều kiện tiền đề “A hoặc B” thực sự đúng.

### 4.5. Loại bỏ và giới thiệu phép hội

~~~text
Loại bỏ phép hội:            Giới thiệu phép hội:

P ∧ Q                        P
─────                        Q
P                            ─────
                             P ∧ Q

Tương tự, từ P ∧ Q cũng có thể suy ra Q.
~~~

Từ `P ∧ Q` ta được phép suy ra riêng P và riêng Q. Ngược lại, nếu đã chứng minh **cả P lẫn Q**, ta được phép kết luận `P ∧ Q`. Không được từ **chỉ P** mà tự suy ra `P ∧ Q`.

## 5. Nhận biết suy luận không hợp lệ bằng phản ví dụ

Một lập luận **không hợp lệ** nếu ta dựng được **một** tình huống mà tất cả tiền đề đúng còn kết luận sai. Tình huống này gọi là **phản ví dụ** (*counterexample*), hoặc **phản mô hình** (*countermodel*) trong logic hình thức.

### 5.1. Lỗi khẳng định hệ quả (*affirming the consequent*)

~~~text
P → Q
Q
─────
P        ← KHÔNG HỢP LỆ
~~~

Ví dụ: “Nếu máy chủ mất điện thì dịch vụ không phản hồi”; “dịch vụ không phản hồi”; kết luận “máy chủ mất điện”. Sai vì dịch vụ có thể không phản hồi do quá tải, lỗi phần mềm hoặc mạng.

**Phản ví dụ logic:** P = Sai (“máy không mất điện”), Q = Đúng (“dịch vụ không phản hồi”). Khi đó P → Q đúng, Q đúng, nhưng P sai.

### 5.2. Lỗi phủ định tiền đề (*denying the antecedent*)

~~~text
P → Q
¬P
─────
¬Q       ← KHÔNG HỢP LỆ
~~~

Ví dụ: “Nếu người dùng là quản trị viên thì được xem báo cáo”; “người X không phải quản trị viên”; kết luận “X không được xem báo cáo”. Sai nếu X có quyền qua vai trò phân tích viên.

**Phản ví dụ logic:** P = Sai, Q = Đúng. Khi đó P → Q đúng và ¬P đúng, nhưng ¬Q sai.

### 5.3. Nhầm phép đảo và phản đảo

Từ `P → Q` không thể tự kết luận `Q → P` (mệnh đề **đảo**), nhưng luôn có thể suy ra tương đương logic với `¬Q → ¬P` (mệnh đề **phản đảo**, *contrapositive*).

| Phát biểu | Quan hệ với P → Q |
| --- | --- |
| `P → Q` | Mệnh đề ban đầu |
| `Q → P` | Đảo; **không tự tương đương** |
| `¬P → ¬Q` | Phủ định điều kiện; **không tự tương đương** |
| `¬Q → ¬P` | Phản đảo; **luôn tương đương trong logic cổ điển** |

Mẹo kiểm tra: thử một phép gán **P = Sai, Q = Đúng**. Khi ấy P → Q đúng nhưng cả Q → P và ¬P → ¬Q đều sai.

## 6. Điều kiện cần, điều kiện đủ và điều kiện tương đương

Phát biểu `P → Q` có thể đọc chính xác:

- P là **điều kiện đủ** để có Q.
- Q là **điều kiện cần** của P.

Nói cách khác, **mỗi khi P xảy ra thì Q phải xảy ra**, nhưng Q còn có thể xảy ra vì lý do khác.

Ví dụ: “Nếu một số nguyên chia hết cho 4 thì số đó chẵn.”

- Chia hết cho 4 **đủ để** kết luận số chẵn.
- Là số chẵn **cần thiết** đối với một số chia hết cho 4.
- Là số chẵn **chưa đủ** để kết luận chia hết cho 4; số 6 là phản ví dụ.

Nếu có cả `P → Q` và `Q → P`, ta được `P ↔ Q`: P là **điều kiện cần và đủ** của Q.

### Cẩn thận với quy tắc “chỉ khi”

- “Chỉ khi có vé hợp lệ, người dùng **mới được vào**” thường biểu diễn: `Được_vào → Có_vé_hợp_lệ`.
- “Nếu có vé hợp lệ thì được vào” biểu diễn: `Có_vé_hợp_lệ → Được_vào`.
- “Được vào khi và chỉ khi có vé hợp lệ” biểu diễn **cả hai chiều**.

Trong hệ thống thật có thể còn điều kiện sức chứa, giờ mở cửa, quyền quản trị hoặc tình trạng khóa tài khoản; do đó phải làm rõ điều kiện nào là **cần**, điều kiện nào là **đủ**. Nhầm chiều kéo theo có thể dẫn đến cấp quyền sai.

## 7. Lượng từ: “mọi”, “tồn tại”, “không ai”

Logic mệnh đề xem một phát biểu như một biến T/F. **Logic vị từ** (*predicate logic*) cho phép nói về các đối tượng và quan hệ giữa chúng.

| Ký hiệu | Nghĩa | Ví dụ |
| --- | --- | --- |
| `∀x, P(x)` | Với mọi x, P(x) đúng | Mọi yêu cầu đã xác thực đều có mã phiên |
| `∃x, P(x)` | Tồn tại ít nhất một x sao cho P(x) đúng | Có một học viên đã hoàn thành bài |
| `∀x, A(x) → B(x)` | Mọi x thỏa A cũng thỏa B | Mọi bài đã xuất bản đều qua duyệt |
| `∃x, A(x) ∧ B(x)` | Có x đồng thời thỏa A và B | Có bài vừa xuất bản vừa có hình minh họa |

Lưu ý các công thức có lượng từ cần ngầm hiểu hoặc ghi rõ **miền đối tượng**. “Mọi x” có thể là mọi người dùng trong một lớp, mọi bản ghi trong bảng hay mọi số nguyên; miền khác nhau có thể cho giá trị đúng/sai khác nhau.

### 7.1. Suy luận với lượng từ

Nếu biết `∀x, Student(x) → HasID(x)` và `Student(Lan)`, ta suy ra `HasID(Lan)`. Đây là **thế trường hợp cụ thể** của một quy tắc tổng quát, sau đó dùng modus ponens.

Nếu tìm thấy học viên Lan đã hoàn thành bài, ta chứng minh được `∃x, Completed(x)`. Nhưng **một** ví dụ không chứng minh được `∀x, Completed(x)`.

### 7.2. Phủ định lượng từ

~~~text
¬(∀x, P(x))  ⇔  ∃x, ¬P(x)
¬(∃x, P(x))  ⇔  ∀x, ¬P(x)
~~~

“Không phải mọi học viên đã nộp bài” có nghĩa **có ít nhất một học viên chưa nộp**, chứ không phải “không học viên nào nộp”. “Không tồn tại học viên chưa nộp” mới tương đương “mọi học viên đều đã nộp”.

### 7.3. Thứ tự lượng từ có ý nghĩa

Hai phát biểu sau không tương đương:

- `∀x ∃y, Helps(y, x)`: **mỗi** học viên có **một ai đó** giúp đỡ, có thể là người khác nhau.
- `∃y ∀x, Helps(y, x)`: có **một người duy nhất nào đó** giúp đỡ **mọi** học viên.

Phát biểu thứ hai mạnh hơn. Việc đổi thứ tự `∀` và `∃` trong đặc tả có thể làm thay đổi hẳn bài toán.

## 8. Ví dụ xuyên suốt: suy luận về quyền truy cập khóa học

Giả sử một nền tảng học tập có quy tắc **trong phạm vi ví dụ**: người dùng được truy cập nội dung khi **là quản trị viên**, hoặc **đồng thời đã ghi danh và đã thanh toán**. Để kiểm tra quy tắc một cách chặt chẽ, ta định nghĩa:

- E: người dùng đã ghi danh (*enrolled*).
- P: người dùng đã thanh toán (*paid*).
- A: người dùng có quyền quản trị (*admin*).
- G: hệ thống cho phép truy cập (*granted*).

**Đặc tả đầy đủ:** `G ↔ (A ∨ (E ∧ P))`.

Ở đây ký hiệu ↔ biểu thị **tương đương hai chiều**: trong mô hình của bài, G đúng **đúng khi** A đúng hoặc cả E và P cùng đúng. Đây là chính sách giả định dùng cho bài học, không phải chính sách phổ quát của mọi nền tảng.

### 8.1. Bảng chân trị của chính sách

| E: Ghi danh | P: Thanh toán | A: Quản trị | G: Được truy cập |
| :---: | :---: | :---: | :---: |
| Sai | Sai | Sai | Sai |
| Sai | Sai | Đúng | Đúng |
| Sai | Đúng | Sai | Sai |
| Sai | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Sai |
| Đúng | Sai | Đúng | Đúng |
| Đúng | Đúng | Sai | Đúng |
| Đúng | Đúng | Đúng | Đúng |

Tám dòng bao phủ mọi tổ hợp của ba biến Boolean độc lập. Một số kết luận:

1. `E ∧ P → G` là **đúng** theo chính sách: đã ghi danh và đã thanh toán là **đủ** để được truy cập.
2. `A → G` là **đúng**: là quản trị viên cũng đủ để truy cập.
3. `G → P` là **sai**: quản trị viên chưa thanh toán vẫn có thể truy cập.
4. `¬E → ¬G` là **sai**: người không ghi danh có thể là quản trị viên.
5. `¬G → ¬A` là **đúng** theo chính sách: nếu không có quyền truy cập thì không thể đồng thời là quản trị viên, miễn là dữ liệu quyền và kết quả cấp quyền phản ánh đúng chính sách tại thời điểm xét.

### 8.2. Phản ví dụ cho một kết luận sai

Ai đó suy luận: “Nếu đã ghi danh và thanh toán thì được truy cập; người này được truy cập; vậy người này đã thanh toán.”

Phản ví dụ: `A = Đúng`, `E = Sai`, `P = Sai`. Khi đó theo chính sách `G = Đúng`. Các tiền đề “E ∧ P → G” và “G” đều đúng nhưng kết luận “P” sai. **Một phản ví dụ là đủ để bác bỏ tính hợp lệ.**

### 8.3. Suy ra trường hợp bị từ chối

Từ `G ↔ (A ∨ (E ∧ P))`, áp dụng phủ định và định luật De Morgan:

~~~text
¬G
⇔ ¬(A ∨ (E ∧ P))
⇔ ¬A ∧ ¬(E ∧ P)
⇔ ¬A ∧ (¬E ∨ ¬P)
~~~

Theo chính sách này, bị từ chối nghĩa là **không có quyền quản trị** và **thiếu ít nhất một trong hai điều kiện ghi danh hoặc thanh toán**. Từ `¬G` không thể kết luận ngay **cả E lẫn P đều sai**.

~~~mermaid
flowchart TD
    S["Yêu cầu truy cập"] --> A{"Có quyền quản trị?"}
    A -- "Có" --> Y["Cho phép"]
    A -- "Không" --> E{"Đã ghi danh?"}
    E -- "Không" --> N["Từ chối"]
    E -- "Có" --> P{"Đã thanh toán?"}
    P -- "Có" --> Y
    P -- "Không" --> N
~~~

Sơ đồ phản ánh thứ tự kiểm tra hợp lý của biểu thức Boolean. Tuy nhiên, thứ tự thực thi có thể thay đổi nếu một bước yêu cầu truy vấn mạng hoặc cơ sở dữ liệu. Điều quan trọng là kết quả phải tương đương với **đặc tả** trong cùng một trạng thái dữ liệu hợp lệ.

## 9. Chuyển biểu thức logic thành chương trình và kiểm thử

Ví dụ Python dưới đây giữ riêng biểu thức nghiệp vụ trong một hàm thuần, giúp kết quả dễ đối chiếu bằng bảng chân trị.

~~~python
def can_access(enrolled: bool, paid: bool, admin: bool) -> bool:
    """Quy tắc minh họa: quản trị HOẶC (ghi danh VÀ thanh toán)."""
    return admin or (enrolled and paid)


# Các trường hợp độc lập được thiết kế từ bảng chân trị.
cases = [
    (False, False, False, False),
    (False, False, True,  True),
    (False, True,  False, False),
    (False, True,  True,  True),
    (True,  False, False, False),
    (True,  False, True,  True),
    (True,  True,  False, True),
    (True,  True,  True,  True),
]

for enrolled, paid, admin, expected in cases:
    assert can_access(enrolled, paid, admin) == expected

# Phản ví dụ: được truy cập không chứng minh đã thanh toán.
assert can_access(enrolled=False, paid=False, admin=True) is True
~~~

Khi chỉ có ba biến Boolean, kiểm thử cả 2³ = 8 tổ hợp là một dạng **kiểm thử vét cạn của bảng chân trị**. Kỹ thuật này chứng minh hàm cho kết quả đúng với **tám trường hợp Boolean được mô tả**, nhưng không tự xác nhận dữ liệu từ cơ sở dữ liệu đúng, người dùng có thực quyền quản trị hay chính sách nghiệp vụ đã hợp lý.

Trong Python, biểu thức `or` và `and` dùng **đánh giá ngắn mạch** (*short-circuit evaluation*): nếu `admin` là True thì phần `enrolled and paid` không cần được đánh giá để biết kết quả. Với các giá trị Boolean không có tác dụng phụ, điều đó giữ nguyên logic. Nếu biểu thức sau lại gọi API, đọc cơ sở dữ liệu hoặc thay đổi trạng thái, thứ tự đánh giá có thể ảnh hưởng hành vi thực tế. Nên tách phần **lấy dữ liệu** ra khỏi **kiểm tra logic** để giảm phụ thuộc ngoài ý muốn.

### 9.1. Đúng logic nhưng sai vì dữ liệu

Một kết luận chỉ mạnh bằng các tiền đề mà nó dựa vào. Giả sử cache lưu `paid=True` từ ngày hôm qua nhưng giao dịch hôm nay đã bị hoàn tiền; hàm `can_access` vẫn tính đúng công thức, song kết quả có thể không phản ánh chính sách hiện hành. Cần xác định **thời điểm**, **nguồn dữ liệu**, **tính nhất quán** và cách cập nhật thông tin.

Đây là lý do cần phân biệt:

- **Đúng theo logic:** biểu thức và quy tắc suy diễn không mắc lỗi hình thức.
- **Đúng theo đặc tả:** hàm hiện thực đúng chính sách được chấp nhận.
- **Đúng trong vận hành:** dữ liệu đầu vào và quá trình cấp quyền phản ánh đúng thực tế, bao gồm các ngoại lệ và thay đổi đồng thời.

## 10. Suy luận với dữ liệu thiếu và logic nhiều giá trị

Trong logic mệnh đề cổ điển, P nhận một trong hai giá trị T/F. Nhưng phần mềm thực tế thường gặp trạng thái **chưa biết**, **chưa tải được**, **không áp dụng** hoặc **thiếu bản ghi**. Không được tự động xem tất cả những trạng thái đó là Sai.

Ví dụ: hệ thống chưa nhận được phản hồi của dịch vụ thanh toán. Khi đó “đã thanh toán” có thể là **chưa xác định**, chứ không phải “đã xác nhận là chưa thanh toán”.

### 10.1. SQL và giá trị NULL

Trong SQL, `NULL` biểu thị thông tin thiếu hoặc chưa biết theo ngữ cảnh; nhiều phép so sánh với `NULL` trả về **UNKNOWN** trong logic ba giá trị. Câu truy vấn sau **không** xác định được người dùng có mã thanh toán `NULL`:

~~~sql
-- Không dùng "= NULL" để kiểm tra thiếu giá trị.
SELECT *
FROM payments
WHERE transaction_id = NULL;

-- Cách kiểm tra NULL theo cú pháp SQL:
SELECT *
FROM payments
WHERE transaction_id IS NULL;
~~~

Trong mệnh đề `WHERE`, các hàng chỉ được giữ khi điều kiện là **TRUE**; FALSE và UNKNOWN không được chọn. Điều này khác với việc giả định UNKNOWN là FALSE trong mọi phép suy luận. Ví dụ `NOT (transaction_id = 'X')` trên một hàng có `transaction_id = NULL` vẫn là UNKNOWN, nên hàng đó cũng không được lấy.

Các hệ thống cần định nghĩa rõ chính sách với dữ liệu chưa biết: **từ chối tạm thời**, **yêu cầu xác minh**, hay **xử lý riêng**. Đừng diễn giải “chưa chứng minh P” thành “đã chứng minh ¬P”.

### 10.2. Giả định thế giới đóng và thế giới mở

- **Thế giới đóng (closed-world assumption):** trong một số hệ thống, điều không được lưu như sự thật có thể được xem là sai theo quy ước của ứng dụng.
- **Thế giới mở (open-world assumption):** việc chưa biết một phát biểu đúng không đủ để kết luận nó sai.

Hai mô hình này có các trường hợp sử dụng khác nhau. Khi thiết kế hệ luật, truy vấn và chính sách quyền hạn, cần nêu rõ **cách diễn giải sự thiếu dữ liệu**. Không áp dụng máy móc suy luận logic hai giá trị vào một môi trường có trạng thái chưa biết.

## 11. Suy diễn, quy nạp và suy luận nhân quả

Ngoài suy diễn logic hình thức, con người còn dùng quan sát để dự đoán. Cần biết **mức độ chắc chắn** mà từng cách suy luận có thể cung cấp.

| Loại suy luận | Đặc trưng | Ví dụ | Sức mạnh kết luận |
| --- | --- | --- | --- |
| Suy diễn (*deduction*) | Tiền đề kéo theo kết luận theo một quy tắc hợp lệ | Mọi yêu cầu đã phê duyệt có mã; X đã phê duyệt; vậy X có mã | Được bảo đảm nếu mọi tiền đề đúng |
| Quy nạp từ quan sát (*induction*) | Khái quát từ nhiều trường hợp | 98/100 lần truy vấn gần đây hoàn tất dưới 1 giây | Hỗ trợ dự đoán, không bảo đảm lần tiếp theo |
| Suy luận giải thích tốt nhất (*abduction*) | Chọn giả thuyết giải thích dữ liệu quan sát | Dịch vụ chậm và CPU cao, có thể do quá tải | Giả thuyết cần kiểm tra thêm |
| Suy luận nhân quả | Xác định yếu tố tạo ra thay đổi ở kết quả | Thay thuật toán làm độ trễ giảm, sau khi kiểm soát yếu tố khác | Cần thiết kế đo lường và loại trừ nguyên nhân thay thế |

**Suy luận quy nạp từ quan sát** khác với **chứng minh bằng quy nạp toán học**. Quy nạp toán học là phương pháp **suy diễn chặt chẽ** trên các số tự nhiên: chứng minh trường hợp cơ sở và bước từ n sang n+1 để kết luận một mệnh đề đúng với mọi n thuộc miền xét.

Ví dụ quy nạp toán học cho tổng:

~~~text
Mệnh đề P(n): 1 + 2 + ... + n = n(n + 1)/2, n ≥ 1.

Cơ sở: n = 1, hai vế đều bằng 1.
Giả sử P(n) đúng.

1 + 2 + ... + n + (n + 1)
= n(n + 1)/2 + (n + 1)
= (n + 1)(n + 2)/2

Suy ra P(n + 1). Do đó P(n) đúng với mọi n ≥ 1.
~~~

Lập luận này có hai phần suy diễn hợp lệ để chứng minh một tập vô hạn trường hợp, **không phải** “thử một vài n rồi đoán quy luật chắc chắn đúng”.

## 12. Các lỗi suy luận thường gặp ngoài hình thức P → Q

Không phải mọi lỗi đều có thể chỉ ra bằng bảng chân trị. Nhiều lỗi xuất hiện khi **chọn tiền đề**, **định nghĩa khái niệm** hoặc **đọc dữ liệu**.

| Lỗi | Ví dụ | Vấn đề thực sự |
| --- | --- | --- |
| **Suy rộng vội vàng** (*hasty generalization*) | “Ba người thử giao diện đều thích, vậy mọi người dùng đều thích” | Mẫu quá nhỏ hoặc không đại diện |
| **Nhầm tương quan với nhân quả** | “Người dùng bật chế độ tối có thời gian học cao hơn, nên chế độ tối gây tăng học tập” | Có thể do nhóm người dùng khác nhau hoặc biến ẩn |
| **Sau đó nên do đó** (*post hoc*) | “Sau khi nâng phiên bản, mạng chậm; vậy phiên bản chắc chắn gây lỗi” | Trình tự thời gian chưa đủ chứng minh nguyên nhân |
| **Lựa chọn giả chỉ có hai khả năng** (*false dilemma*) | “Hoặc lưu mọi dữ liệu, hoặc không thể gỡ lỗi” | Bỏ qua lựa chọn trung gian như ẩn danh và giới hạn lưu |
| **Đánh tráo khái niệm** (*equivocation*) | Dùng từ “đã xác minh” lúc đầu cho email, lúc sau cho danh tính pháp lý | Cùng từ nhưng hai nghĩa khác nhau |
| **Lập luận vòng tròn** (*circular reasoning*) | “Hệ thống đáng tin vì kết quả luôn đúng; kết quả đúng vì hệ thống đáng tin” | Kết luận đã bị giả định trong tiền đề |
| **Công kích cá nhân** (*ad hominem*) | “Đề xuất kiểm thử sai vì người viết còn ít kinh nghiệm” | Đánh giá người nói thay vì bằng chứng |
| **Người rơm** (*straw man*) | “Bạn muốn giảm log; tức bạn muốn không ghi log gì cả” | Bóp méo ý kiến để bác bỏ phiên bản dễ hơn |
| **Ngụy biện thành phần/toàn thể** | “Mọi hàm đều nhanh, nên toàn bộ ứng dụng chắc chắn nhanh” | Bỏ qua mạng, I/O, phối hợp và tài nguyên |
| **Đánh đồng thiếu bằng chứng với bằng chứng phủ định** | “Chưa thấy lỗi bảo mật, vậy chắc chắn không tồn tại lỗi” | Không phát hiện chưa có nghĩa không tồn tại |

**Nhận diện lỗi không đồng nghĩa phủ nhận ngay kết luận.** Kết luận vẫn có thể đúng bởi lý do khác; điều ta đã chứng minh chỉ là **cách lập luận đang dùng chưa đủ** để hỗ trợ nó.

### 12.1. Phân biệt tương quan và nguyên nhân trong thực nghiệm

Ví dụ một ứng dụng thay cơ chế bộ nhớ đệm, sau đó thời gian phản hồi trung bình giảm. Trước khi kết luận bản thay đổi gây ra mức giảm, hãy kiểm tra **khối lượng yêu cầu**, **phần cứng**, **tỷ lệ cache hit**, **thời điểm đo**, **lưu lượng mạng** và các thay đổi song song. Thí nghiệm đối chứng hoặc so sánh phù hợp có thể củng cố suy luận nhân quả; chỉ nhìn hai con số trước/sau thì chưa đủ.

### 12.2. Phân biệt thiếu bằng chứng và bằng chứng không tồn tại

“Không tìm thấy bản ghi” có thể do truy vấn sai, thiếu quyền, dữ liệu chưa đồng bộ, hoặc thực sự không có bản ghi. Muốn từ kết quả rỗng suy ra “không tồn tại bản ghi”, ta cần có **tiền đề bổ sung**: truy vấn đúng, phạm vi tìm kiếm đầy đủ và dữ liệu tại thời điểm đó là nguồn đáng tin.

## 13. Phương pháp kiểm tra suy luận theo từng bước

Khi đánh giá một lập luận trong bài học, thảo luận kỹ thuật hay đặc tả chương trình, có thể thực hiện theo quy trình:

1. **Chép lại kết luận cần chứng minh.** Tránh thay đổi mục tiêu giữa chừng: “tồn tại một” khác “mọi”, “khả năng cao” khác “chắc chắn”.
2. **Liệt kê tiền đề minh thị.** Viết rõ từng dữ kiện và quy tắc; ghi nguồn và thời điểm nếu là dữ liệu vận hành.
3. **Làm lộ giả định ngầm.** Ví dụ “chỉ có một đường cấp quyền”, “không có ngoại lệ”, “mọi giao dịch đều đã đồng bộ”.
4. **Chuẩn hóa thành biểu thức logic** khi có thể. Dùng P, Q, R, ngoặc, lượng từ và miền đối tượng.
5. **Kiểm tra chiều kéo theo.** Phân biệt điều kiện cần, đủ, đảo và phản đảo.
6. **Thử tìm phản ví dụ.** Cố tạo tình huống các tiền đề đúng mà kết luận sai. Chỉ cần **một** trường hợp như vậy để bác bỏ tính hợp lệ.
7. **Nếu chưa có phản ví dụ, chứng minh tính hợp lệ.** Có thể dùng quy tắc suy diễn, bảng chân trị đầy đủ cho ít biến, biến đổi tương đương hoặc phương pháp chứng minh khác.
8. **Kiểm tra tiền đề ngoài thực tế.** Sự hợp lệ hình thức không bảo đảm nguồn dữ liệu, số đo hay giả định nghiệp vụ đúng.
9. **Kiểm thử hiện thực chương trình.** So sánh mã với đặc tả và các trường hợp biên, thay vì chỉ kiểm tra ví dụ thuận lợi.

### Một kỹ thuật phản chứng bằng SAT

Với các tiền đề `P1, P2, ..., Pk` và kết luận `C`, để kiểm tra tính hợp lệ của suy luận trong logic mệnh đề cổ điển, ta tìm xem công thức sau **có thể thỏa mãn** (*satisfiable*) không:

~~~text
P1 ∧ P2 ∧ ... ∧ Pk ∧ ¬C
~~~

- Nếu **thỏa mãn được**, phép gán làm công thức đúng chính là **phản ví dụ**: tiền đề đều đúng nhưng kết luận sai.
- Nếu **không thỏa mãn được (UNSAT)**, không có phản ví dụ, nên các tiền đề **kéo theo** kết luận.

Ý tưởng này liên hệ logic với các **bộ giải SAT/SMT**, kiểm chứng chương trình và một số công cụ phân tích ràng buộc. Với nhiều biến, bảng chân trị có 2ⁿ dòng nên có thể rất lớn; SAT có các kỹ thuật tìm kiếm và suy diễn để không nhất thiết phải duyệt tuần tự mọi dòng, dù những lớp bài toán khó vẫn có thể tốn nhiều tài nguyên.

**Lưu ý:** Nếu toàn bộ tập tiền đề mâu thuẫn, công thức cũng UNSAT với mọi C. Trong logic cổ điển, kết luận khi ấy được kéo theo theo định nghĩa, nhưng nó **không** chứng minh C là sự thật hữu ích về thế giới. Vì vậy cần kiểm tra cả **tính nhất quán của tiền đề** khi làm việc với hệ luật và chính sách.

## 14. Từ suy luận logic tới chứng minh chương trình

Trong lập trình, ta thường muốn chứng minh một hành động giữ được điều kiện quan trọng. Một cách ký hiệu là **bộ ba Hoare**:

~~~text
{P}  chương_trình  {Q}

P: điều kiện trước
Q: điều kiện sau
~~~

Nghĩa trực giác: nếu **P đúng trước khi chạy**, và chương trình **kết thúc bình thường**, thì **Q đúng sau khi chạy**, với các giả định của mô hình thực thi. Đây là mô tả **tính đúng một phần**; muốn chứng minh tính đúng hoàn toàn còn phải chứng minh chương trình **kết thúc**.

Ví dụ:

~~~python
def add_one(x: int) -> int:
    return x + 1

# Với điều kiện trước x >= 0 và giả định số nguyên Python,
# điều kiện sau: kết quả >= 1.
assert add_one(0) == 1
assert add_one(5) == 6
~~~

Hai phép `assert` chỉ kiểm tra một vài ví dụ; **chứng minh** điều kiện sau cần dựa vào tính chất số học “nếu x ≥ 0 thì x + 1 ≥ 1”, áp dụng cho mọi x thỏa tiền đề.

### 14.1. Bất biến vòng lặp

Xét chương trình cộng các số từ 1 đến n:

~~~python
def sum_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    total = 0
    k = 0
    while k < n:
        k += 1
        total += k
    return total
~~~

Một **bất biến vòng lặp** là `total = k(k + 1)/2` và `0 ≤ k ≤ n`.

- **Khởi tạo:** k = 0, total = 0 nên bất biến đúng.
- **Duy trì:** khi tăng k từ k lên k+1, cộng thêm k+1 vào total, ta được `(k + 1)(k + 2)/2`.
- **Kết thúc:** k tăng 1 mỗi vòng và không vượt n; tại khi vòng lặp dừng, k = n. Từ bất biến suy ra tổng trả về bằng `n(n + 1)/2`.

Điểm quan trọng là **cấu trúc chứng minh**: điều kiện trước, bất biến và điều kiện dừng làm cầu nối từ giả thiết đến kết luận. Chạy một vài bộ kiểm thử là hữu ích nhưng không thay thế toàn bộ lập luận đó.

### 14.2. Ngữ cảnh hệ điều hành, mạng và cơ sở dữ liệu

Trong một dịch vụ thực tế, kết luận về trạng thái sau thao tác còn phụ thuộc **tính nguyên tử của giao dịch**, lỗi mạng, xử lý đồng thời và dữ liệu có được đọc từ cùng thời điểm không. Ví dụ hai yêu cầu đồng thời cùng kiểm tra “còn một chỗ” rồi đều ghi nhận “đã nhận” có thể làm vi phạm ràng buộc số lượng nếu hệ thống không khóa hoặc ràng buộc cập nhật đúng.

Chứng minh một hàm thuần theo logic Boolean vẫn có giá trị, nhưng chưa đủ chứng minh **toàn bộ dịch vụ** đúng trong môi trường có lỗi và sự kiện đồng thời. Khi xây dựng hệ thống, phải nêu rõ miền hiệu lực của từng tiền đề và phần nào do hạ tầng bảo đảm.

## 15. Bài tập và tình huống tự kiểm tra

### Bài 1 — Nhận diện mẫu suy luận

Cho hai tiền đề:

1. Nếu một tệp có chữ ký số hợp lệ thì bước kiểm tra chữ ký trả SUCCESS.
2. Bước kiểm tra chữ ký của tệp X trả SUCCESS.

Một người kết luận “tệp X chắc chắn có chữ ký số hợp lệ”. Đây là mẫu nào? Viết P, Q tương ứng và chỉ ra một nguyên nhân khác có thể dẫn tới SUCCESS nếu quy tắc trên chỉ nói một chiều.

*Gợi ý:* Đây là **khẳng định hệ quả**; cần biết SUCCESS **chỉ khi** chữ ký hợp lệ thì mới suy ra theo chiều đảo.

### Bài 2 — Chọn phản ví dụ

Phát biểu “Nếu một người đã hoàn thành tất cả bài tập thì đã xem hết video”. Hãy giả định đây là quy tắc P → Q. Có được suy từ “người này chưa hoàn thành bài tập” rằng “người này chưa xem hết video” không? Hãy cho một phép gán T/F làm hai tiền đề đúng nhưng kết luận sai.

### Bài 3 — Cần, đủ và tương đương

Một dịch vụ đặt phòng quy định: “Nếu yêu cầu có thời gian hợp lệ **và** phòng còn trống thì có thể **đưa vào danh sách chờ xử lý**”. Xác định điều kiện đủ của việc đưa vào danh sách chờ. Có thể suy ra mọi yêu cầu trong danh sách chờ đều đã có phòng trống không? Muốn suy ra điều đó, cần thêm quy tắc theo chiều nào?

### Bài 4 — Bảng chân trị

Tự lập bảng bốn dòng của `(P ∧ Q) → P` và cho biết mệnh đề này có **luôn đúng** không. Tiếp tục làm với `(P ∨ Q) → P` và chỉ ra dòng phản ví dụ nếu có.

*Đáp án ngắn:* `(P ∧ Q) → P` luôn đúng. `(P ∨ Q) → P` sai khi P = Sai, Q = Đúng.

### Bài 5 — Phủ định lượng từ

Phủ định chính xác hai phát biểu:

1. “Mọi bản ghi được đồng bộ trong vòng 2 giây.”
2. “Có ít nhất một máy chủ đang bị quá tải.”

*Gợi ý:* Phủ định của “mọi” là “tồn tại ít nhất một ... không”; phủ định của “tồn tại ít nhất một” là “mọi ... đều không”.

### Bài 6 — Suy luận sai trong hệ thống học tập

Trong chính sách G ↔ (A ∨ (E ∧ P)) ở phần 8, hãy đánh giá:

1. `G → (A ∨ E)`
2. `G → (E ∧ P)`
3. `¬G → (¬A ∧ (¬E ∨ ¬P))`

Với từng phát biểu, chứng minh bằng biến đổi logic hoặc chỉ ra phản ví dụ với E, P, A cụ thể.

### Bài 7 — Dữ liệu thực tế

Một báo cáo cho thấy 85% người dùng bật chức năng gợi ý học tập đã hoàn thành bài, so với 60% ở nhóm không bật. Hãy nêu ít nhất ba giả thuyết có thể giải thích chênh lệch ngoài tác động của chức năng gợi ý. Cần thêm dữ liệu hoặc thiết kế kiểm tra nào để củng cố một kết luận nhân quả?

### Bài 8 — Chứng minh vòng lặp

Với hàm `sum_to_n` ở phần 14, hãy tự viết:

- Điều kiện trước và điều kiện sau.
- Bất biến vòng lặp.
- Lý do vòng lặp kết thúc.
- Một trường hợp biên cần kiểm thử ngoài n = 5.

## 16. Checklist phát hiện lỗi suy luận

Trước khi tin vào một kết luận trong phân tích, lập trình hoặc đánh giá thuật toán, hãy tự hỏi:

1. **Giả thiết có được phát biểu rõ ràng không?** Có điều kiện ngầm hoặc ngoại lệ bị bỏ qua?
2. **Các từ “nếu”, “chỉ khi”, “mọi”, “một số” có được hiểu đúng chiều và đúng miền?**
3. **Có đang suy từ kết quả ngược về nguyên nhân** mà chưa loại trừ khả năng khác?
4. **Có trường hợp tiền đề đều đúng nhưng kết luận sai không?** Nếu có, lập luận không hợp lệ.
5. **Nếu lập luận hợp lệ, tiền đề có đúng và đáng tin không?** Dữ liệu có mới, đủ và nhất quán?
6. **Đang chứng minh chắc chắn hay chỉ dự đoán có xác suất cao?** Có lẫn suy diễn với quy nạp quan sát?
7. **Kiểm thử có kiểm tra phản ví dụ, dữ liệu thiếu và trường hợp biên không?**
8. **Nếu dùng kết luận để điều khiển chương trình**, có rủi ro về đồng thời, cache, mạng hoặc cơ sở dữ liệu làm tiền đề thay đổi?

## Ghi nhớ

- **Suy luận hợp lệ** là suy luận **không thể** có tất cả tiền đề đúng mà kết luận sai. Một kết luận tình cờ đúng không làm mẫu suy luận sai trở thành hợp lệ.
- **Lập luận vững chắc** cần cả **hình thức hợp lệ** và **tiền đề đúng**. Tính hợp lệ không thay thế việc kiểm tra dữ liệu, nguồn và giả định.
- `P → Q` cho biết **P đủ để có Q** và **Q cần cho P**; nó không mặc nhiên cho phép suy ra `Q → P` hay `¬P → ¬Q`.
- Những quy tắc suy diễn như **modus ponens**, **modus tollens** và phản đảo giúp lập luận chặt chẽ. **Một phản ví dụ** đủ bác bỏ tính hợp lệ của một suy luận.
- Với lượng từ, “không phải mọi” khác “không ai”; thứ tự **mọi/tồn tại** có thể thay đổi nội dung của đặc tả.
- Logic Boolean và bảng chân trị giúp kiểm tra chính sách chương trình. Trong thực tế vẫn cần quản lý dữ liệu thiếu, lỗi hạ tầng, trạng thái đồng thời và cách hiểu nghiệp vụ.
- Đừng nhầm **chứng minh toán học** với **quan sát vài lần chạy**, hoặc **tương quan thống kê** với **quan hệ nhân quả**.

**Câu hỏi tự kiểm tra:** Khi nhìn thấy một người dùng đã được truy cập khóa học, bạn cần những tiền đề bổ sung nào để kết luận chắc chắn họ đã thanh toán, và làm thế nào để kiểm tra suy luận ấy bằng bảng chân trị hoặc phản ví dụ?
