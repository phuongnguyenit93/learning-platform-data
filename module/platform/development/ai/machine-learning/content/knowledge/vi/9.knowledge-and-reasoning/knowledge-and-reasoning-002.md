# Logic mệnh đề với cú pháp, ngữ nghĩa và bảng chân trị

Một hệ thống hỗ trợ học tập có thể áp dụng những luật như: “Nếu học viên hoàn thành học phần nhập môn thì được phép đăng ký học phần tiếp theo”. Trước khi xây một chương trình tự động kiểm tra luật, ta cần phân biệt ba vấn đề: **viết biểu thức thế nào cho hợp lệ (cú pháp)**, **khi nào biểu thức đó đúng hoặc sai (ngữ nghĩa)** và **làm sao kiểm tra kết quả một cách có hệ thống (bảng chân trị)**.

**Logic mệnh đề (propositional logic)** là công cụ nền tảng để biểu diễn các phát biểu nhận giá trị đúng/sai và kết hợp chúng bằng những phép nối logic. Đây là một cách giải bài toán **biểu diễn tri thức và suy luận** trong module **AI_MACHINE_LEARNING**, thuộc chương **Tri thức và suy luận**. Theo mục tiêu của module, người học cần biết chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; khi dùng học máy còn phải xử lý dữ liệu, xây dựng đặc trưng, so sánh mô hình và phân tích khả năng khái quát hóa. Riêng với logic mệnh đề, ta làm việc với **luật và các phép gán chân trị có thể kiểm chứng**, không cần huấn luyện mô hình thống kê.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận biết mệnh đề, biến mệnh đề, hằng logic và các phép nối \(\neg,\land,\lor,\rightarrow,\leftrightarrow\).
2. Viết công thức logic **đúng cú pháp**, sử dụng dấu ngoặc và quy tắc ưu tiên để tránh nhầm nghĩa.
3. Giải thích khái niệm **phép gán chân trị/mô hình (valuation/interpretation)** và xác định giá trị của công thức hợp lệ theo ngữ nghĩa.
4. Lập bảng chân trị cho hai hoặc ba biến và kiểm tra các công thức phức hợp theo từng cột.
5. Phân biệt **hằng đúng**, **hằng sai**, **thỏa mãn được**, **hệ quả logic** và **tương đương logic**.
6. Áp dụng bảng chân trị để kiểm tra tính hợp lệ của quy tắc suy luận, tìm phản ví dụ và rút gọn công thức.
7. Nêu được giới hạn của logic mệnh đề khi biểu diễn thực tế, đặc biệt sự khác nhau giữa quan hệ kéo theo logic và quan hệ nhân quả.

## 2. Mệnh đề là gì?

Trong logic mệnh đề cổ điển, một **mệnh đề** là nội dung phát biểu có thể được xem là **đúng (True, ký hiệu \(T\) hoặc \(1\))** hoặc **sai (False, ký hiệu \(F\) hoặc \(0\))** theo một cách diễn giải đã xác định. Nguyên tắc cơ bản là mỗi mệnh đề trong một phép gán chỉ có **một trong hai** giá trị chân trị.

Ví dụ:

- “Học viên Lan đã hoàn thành học phần nhập môn.” Có thể xem là một mệnh đề nếu tiêu chí “hoàn thành” và thời điểm kiểm tra đã rõ.
- “2 là số chẵn.” Là mệnh đề đúng trong số học thông thường.
- “7 nhỏ hơn 4.” Là mệnh đề sai.
- “Hãy mở trang bài tập.” Là mệnh lệnh; không phải mệnh đề đúng/sai.
- “Bạn đã học bao lâu?” Là câu hỏi; không phải mệnh đề đúng/sai.
- “Khóa học này rất tốt.” Có ý nghĩa đánh giá chủ quan, nên cần định nghĩa tiêu chí đo trước khi mã hóa thành mệnh đề kỹ thuật.

Một câu có thể thay đổi giá trị theo thời gian. “Lan đã nộp bài” có thể sai vào 8 giờ và đúng vào 10 giờ. Khi xây hệ thống, cần xác định **đối tượng, thời điểm và điều kiện đánh giá**; logic mệnh đề không tự theo dõi sự thay đổi của thế giới.

### 2.1. Biến mệnh đề và công thức phức hợp

Đặt:

- \(P\): “Lan đã hoàn thành học phần nhập môn”.
- \(Q\): “Lan được phép đăng ký học phần ML”.
- \(R\): “Lan đã nộp đơn đăng ký”.

Ta coi \(P,Q,R\) là **biến mệnh đề**: mỗi biến đại diện cho một phát biểu nguyên tử. Từ chúng có thể tạo biểu thức:

\[
P\rightarrow Q,\qquad
P\land R,\qquad
Q\lor R,\qquad
\neg P.
\]

Các biểu thức phức hợp vẫn là mệnh đề vì khi biết giá trị của các biến thành phần, ta tính được giá trị của cả biểu thức theo quy tắc logic.

Điểm cần lưu ý: \(P\) không phải **biến chỉ người**, mà là một phát biểu hoàn chỉnh nhận đúng/sai. Muốn biểu diễn cùng một thuộc tính cho nhiều người bằng một biến đối tượng, chẳng hạn \(\operatorname{HoanThanh}(x,\mathrm{NhapMon})\), cần ngôn ngữ biểu diễn mạnh hơn như **logic vị từ/bậc nhất**.

## 3. Cú pháp: thế nào là công thức logic hợp lệ?

**Cú pháp** cho biết các ký hiệu nào được phép kết hợp để tạo thành **công thức được xây dựng đúng (well-formed formula, WFF)**. Cú pháp không tự quyết định công thức đúng hay sai.

### 3.1. Bảng ký hiệu thường dùng

| Ký hiệu | Tên | Cách đọc | Ví dụ |
| --- | --- | --- | --- |
| \(P,Q,R,\ldots\) | Biến mệnh đề | Một phát biểu nguyên tử | \(P\) |
| \(\top\) | Hằng đúng | Luôn đúng | \(\top\) |
| \(\bot\) | Hằng sai | Luôn sai | \(\bot\) |
| \(\neg\) | Phủ định | Không phải | \(\neg P\) |
| \(\land\) | Hội (AND) | Và | \(P\land Q\) |
| \(\lor\) | Tuyển (OR) | Hoặc, bao gồm cả trường hợp cả hai cùng đúng | \(P\lor Q\) |
| \(\rightarrow\) | Kéo theo vật chất (implication) | Nếu ... thì ... | \(P\rightarrow Q\) |
| \(\leftrightarrow\) | Tương đương hai chiều (biconditional) | Khi và chỉ khi | \(P\leftrightarrow Q\) |
| \((\,)\) | Dấu ngoặc | Nhóm các công thức con | \((P\lor Q)\land R\) |

Ngôn ngữ lập trình có thể dùng cú pháp khác, chẳng hạn \`not\`, \`and\`, \`or\`. Ký hiệu **\(\rightarrow\)** trong logic mệnh đề nói về giá trị chân trị của hai phát biểu; nó không có nghĩa “chạy câu lệnh này để gây ra sự kiện kia”.

### 3.2. Định nghĩa công thức bằng quy tắc xây dựng

Với tập biến mệnh đề đã chọn:

1. Mỗi biến \(P,Q,R,\ldots\) là một công thức.
2. Hai hằng \(\top,\bot\) là công thức.
3. Nếu \(\varphi\) là công thức thì \((\neg\varphi)\) là công thức.
4. Nếu \(\varphi,\psi\) là công thức thì \((\varphi\land\psi)\), \((\varphi\lor\psi)\), \((\varphi\rightarrow\psi)\) và \((\varphi\leftrightarrow\psi)\) đều là công thức.
5. Chỉ những biểu thức tạo ra từ các quy tắc trên mới là công thức hợp lệ trong ngữ pháp đang xét.

Ở đây \(\varphi,\psi\) là **ký hiệu đại diện cho công thức (metavariables)** trong phần giải thích ngôn ngữ; chúng không phải tên hai mệnh đề cố định của ứng dụng.

Ví dụ:

| Biểu thức | Hợp lệ? | Lý do |
| --- | --- | --- |
| \(P\) | Có | Biến mệnh đề. |
| \(\neg P\) | Có | Phủ định của một công thức. |
| \((P\land Q)\rightarrow R\) | Có | Ghép các công thức con hợp lệ. |
| \(P\land\) | Không | Thiếu toán hạng ở bên phải. |
| \(\rightarrow P Q\) | Không trong cú pháp trung tố đang dùng | Phép kéo theo chưa đặt giữa hai công thức. |
| \((P\lor)\) | Không | Thiếu công thức con. |
| \((P\lor Q\) | Không đúng cách viết đầy đủ | Thiếu dấu ngoặc đóng. |

### 3.3. Dấu ngoặc và thứ tự ưu tiên

Để đọc chính xác, **ưu tiên dùng dấu ngoặc tường minh**. Nếu phải dùng quy ước rút gọn, một quy ước thông dụng là:

\[
\neg\quad >\quad \land\quad >\quad \lor
\quad >\quad \rightarrow\quad >\quad \leftrightarrow.
\]

Trong đó dấu \(>\) ở đây chỉ **độ ưu tiên phân tích cú pháp**, không phải so sánh giá trị chân trị. Với chuỗi nhiều phép kéo theo hoặc tương đương cùng mức ưu tiên, **không nên tự giả định kết hợp trái hay phải**; hãy đặt ngoặc.

- \(\neg P\land Q\) thường được hiểu là \((\neg P)\land Q\), khác \(\neg(P\land Q)\).
- \(P\lor Q\land R\) thường là \(P\lor(Q\land R)\), khác \((P\lor Q)\land R\).
- \((P\rightarrow Q)\rightarrow R\) và \(P\rightarrow(Q\rightarrow R)\) **không tương đương trong mọi phép gán**, vì vậy luôn ghi ngoặc khi lồng nhiều phép kéo theo.

Ví dụ với \(P=T,Q=F,R=F\):

\[
\begin{aligned}
((P\rightarrow Q)\rightarrow R) &= (F\rightarrow F)=T,\\
(P\rightarrow(Q\rightarrow R)) &= (T\rightarrow T)=T.
\end{aligned}
\]

Phép gán trên tình cờ cho cùng kết quả; để thấy hai công thức khác nhau, chọn \(P=F,Q=T,R=F\):

\[
((P\rightarrow Q)\rightarrow R)=(T\rightarrow F)=F,
\]

\[
(P\rightarrow(Q\rightarrow R))=(F\rightarrow F)=T.
\]

Chỉ cần một phép gán cho kết quả khác nhau đã đủ chứng minh hai công thức **không tương đương**.

## 4. Ngữ nghĩa: phép gán chân trị và cách tính giá trị công thức

**Ngữ nghĩa** xác định cách tính giá trị một công thức từ các giá trị của biến. Một **phép gán chân trị (valuation)** \(v\) gán \(T\) hoặc \(F\) cho mỗi biến mệnh đề đang xét:

\[
v:\{P,Q,R,\ldots\}\longrightarrow\{T,F\}.
\]

Ví dụ một phép gán:

\[
v(P)=T,\qquad v(Q)=F,\qquad v(R)=T.
\]

Khi đã biết \(v\) trên các biến, giá trị của công thức phức hợp được tính **đệ quy theo cấu trúc cú pháp**. Có thể viết \(v(\varphi)\) cho giá trị của công thức \(\varphi\).

### 4.1. Quy tắc ngữ nghĩa cơ bản

| Phép nối | Khi nào đúng? | Khi nào sai? |
| --- | --- | --- |
| \(\neg P\) | \(P=F\). | \(P=T\). |
| \(P\land Q\) | Cả \(P,Q\) đều đúng. | Ít nhất một bên sai. |
| \(P\lor Q\) | Ít nhất một bên đúng. | Cả hai bên đều sai. |
| \(P\rightarrow Q\) | Mọi trường hợp **trừ** \(P=T,Q=F\). | Chỉ khi tiền đề đúng và kết luận sai. |
| \(P\leftrightarrow Q\) | \(P,Q\) cùng giá trị. | \(P,Q\) khác giá trị. |

Định nghĩa hình thức:

\[
\begin{aligned}
v(\top)&=T,&v(\bot)&=F,\\
v(\neg\varphi)=T&\iff v(\varphi)=F,\\
v(\varphi\land\psi)=T&\iff
v(\varphi)=T\ \text{và}\ v(\psi)=T,\\
v(\varphi\lor\psi)=T&\iff
v(\varphi)=T\ \text{hoặc}\ v(\psi)=T,\\
v(\varphi\rightarrow\psi)=F&\iff
v(\varphi)=T\ \text{và}\ v(\psi)=F,\\
v(\varphi\leftrightarrow\psi)=T&\iff
v(\varphi)=v(\psi).
\end{aligned}
\]

Đối với mỗi phép nối có giá trị \(T\) theo điều kiện trên, các trường hợp còn lại mang giá trị \(F\), và ngược lại.

### 4.2. Bảng chân trị hai biến đầy đủ

Với hai biến \(P,Q\), có \(2^2=4\) phép gán khả dĩ:

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) | \(P\rightarrow Q\) | \(Q\rightarrow P\) | \(P\leftrightarrow Q\) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | F | T | T | T | T | T |
| T | F | F | F | T | F | T | F |
| F | T | T | F | T | T | F | F |
| F | F | T | F | F | T | T | T |

Đối chiếu một số hàng:

- Nếu \(P=T,Q=F\), \(P\land Q=F\), nhưng \(P\lor Q=T\). Kéo theo \(P\rightarrow Q=F\) vì có tiền đề đúng mà kết luận sai.
- Nếu \(P=F,Q=T\), thì \(P\rightarrow Q=T\) còn \(Q\rightarrow P=F\). Do đó hai chiều kéo theo **không giống nhau**.
- Nếu \(P=F,Q=F\), thì \(P\leftrightarrow Q=T\) vì hai bên cùng sai. “Khi và chỉ khi” yêu cầu cùng giá trị, không yêu cầu cả hai đều đúng.

### 4.3. Vì sao \(P\rightarrow Q\) đúng khi \(P\) sai?

Trong **kéo theo vật chất** của logic mệnh đề cổ điển, câu “nếu \(P\) thì \(Q\)” chỉ bị bác bỏ khi ta có một trường hợp **\(P\) đúng nhưng \(Q\) sai**. Khi \(P\) sai, trường hợp đó không vi phạm điều kiện; vì vậy công thức được gán đúng.

Ví dụ luật kỹ thuật: “Nếu hóa đơn được thanh toán thì trạng thái giao hàng phải là đã duyệt”. Một hóa đơn **chưa thanh toán** không thể được dùng làm phản ví dụ cho chính câu điều kiện đó, bất kể trạng thái giao hàng ra sao. Điều này **không** chứng minh hóa đơn chưa thanh toán phải được giao hay không được giao.

Ta có tương đương logic:

\[
\boxed{P\rightarrow Q\ \equiv\ \neg P\lor Q}.
\]

Điều này được gọi là **tính đúng do tiền đề sai (vacuous truth)** trong ngữ cảnh kéo theo vật chất. Nó khác cách dùng “nếu ... thì ...” trong ngôn ngữ tự nhiên khi người nói còn ngầm diễn đạt quan hệ nhân quả, khả năng, thời gian hoặc kỳ vọng xã hội.

**Không được suy luận:** từ \(P\rightarrow Q\) suy ra \(P\), suy ra \(Q\), hoặc suy ra rằng \(P\) **gây ra** \(Q\). Muốn suy ra \(Q\) bằng modus ponens còn phải biết \(P\) đúng.

### 4.4. “Hoặc” trong logic bao hàm cả trường hợp cả hai đúng

\(P\lor Q=T\) khi \(P=T\) **hoặc** \(Q=T\) **hoặc cả hai cùng đúng**. Nếu muốn diễn đạt “đúng một trong hai”, dùng phép hoặc loại trừ (exclusive OR, XOR):

\[
P\oplus Q\ \equiv\ (P\lor Q)\land\neg(P\land Q).
\]

| \(P\) | \(Q\) | \(P\lor Q\) | \(P\oplus Q\) |
| :---: | :---: | :---: | :---: |
| T | T | T | F |
| T | F | T | T |
| F | T | T | T |
| F | F | F | F |

Khi dịch từ yêu cầu nghiệp vụ, phải hỏi người đặt bài toán “hoặc” có cho phép **cả hai điều kiện cùng đúng** hay không. Bỏ qua sự khác biệt này có thể làm hệ thống áp dụng sai luật.

## 5. Lập bảng chân trị cho công thức phức hợp

Một **bảng chân trị (truth table)** liệt kê mọi cách gán giá trị cho các biến khác nhau trong công thức, rồi tính giá trị của từng công thức con theo thứ tự từ trong ra ngoài.

Với \(n\) biến mệnh đề độc lập, có đúng:

\[
2^n
\]

phép gán khác nhau. Ví dụ \(n=1\) có 2 hàng, \(n=2\) có 4 hàng và \(n=3\) có 8 hàng. Đây là số cách gán theo logic cổ điển, **không phải số lượng dữ liệu quan sát trong một dự án**.

### 5.1. Quy trình từng bước

1. **Xác định tập biến** xuất hiện trong công thức; không đếm một biến hai lần dù xuất hiện ở nhiều vị trí.
2. **Liệt kê \(2^n\) hàng** theo một thứ tự cố định (chẳng hạn tất cả các tổ hợp \(T,F\)).
3. **Tách các công thức con** theo cấu trúc cú pháp và dấu ngoặc.
4. **Tính các cột trung gian**: phủ định trước, sau đó phép nối bên trong dấu ngoặc và cuối cùng biểu thức toàn phần.
5. **Kiểm tra từng hàng** với quy tắc ngữ nghĩa, nhất là \(\rightarrow\), \(\leftrightarrow\) và \(\lor\).
6. **Rút ra kết luận**: công thức đúng ở mọi hàng, sai ở mọi hàng hay chỉ đúng ở một số hàng?

Một bảng đầy đủ nên ghi rõ mỗi cột là công thức con nào và giữ cùng một thứ tự hàng. Nếu so sánh hai biểu thức, phải đối chiếu **cùng phép gán** trên từng hàng.

### 5.2. Ví dụ ba biến: \((P\lor Q)\land\neg R\)

Công thức biểu thị “ít nhất một trong \(P,Q\) đúng, đồng thời \(R\) sai”. Ta có ba biến nên cần tám hàng:

| \(P\) | \(Q\) | \(R\) | \(P\lor Q\) | \(\neg R\) | \((P\lor Q)\land\neg R\) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | T | T | F | F |
| T | T | F | T | T | **T** |
| T | F | T | T | F | F |
| T | F | F | T | T | **T** |
| F | T | T | T | F | F |
| F | T | F | T | T | **T** |
| F | F | T | F | F | F |
| F | F | F | F | T | F |

Xét hàng \(P=F,Q=T,R=F\): \(P\lor Q=T\), \(\neg R=T\), nên kết quả cuối \(T\land T=T\). Xét hàng \(P=F,Q=F,R=F\): dù \(\neg R=T\), vế \(P\lor Q=F\), nên toàn bộ công thức vẫn sai.

Công thức đúng ở **3 trên 8 phép gán**. Tỷ lệ này chỉ mô tả các hàng của bảng khi liệt kê tổ hợp; **không được hiểu là xác suất công thức đúng ngoài đời bằng \(3/8\)**. Muốn suy ra xác suất phải có mô hình xác suất cho các phép gán và các giả định phù hợp.

### 5.3. Ví dụ kiểm chứng modus ponens

Quy tắc **modus ponens** nói rằng từ hai tiền đề \(P\) và \(P\rightarrow Q\), ta có thể kết luận \(Q\).

Để kiểm chứng, xét công thức:

\[
\boxed{(P\land(P\rightarrow Q))\rightarrow Q}.
\]

| \(P\) | \(Q\) | \(P\rightarrow Q\) | \(P\land(P\rightarrow Q)\) | \((P\land(P\rightarrow Q))\rightarrow Q\) |
| :---: | :---: | :---: | :---: | :---: |
| T | T | T | T | **T** |
| T | F | F | F | **T** |
| F | T | T | F | **T** |
| F | F | T | F | **T** |

Ở mọi hàng, công thức cuối đều đúng. Đặc biệt **không có** hàng nào mà **cả hai tiền đề đều đúng nhưng kết luận sai**. Đó là ý nghĩa của một quy tắc suy luận **hợp lệ về mặt logic**.

Lưu ý: tính hợp lệ của quy tắc không tự chứng minh \(P\) hay \(Q\) đúng trong một hệ thống thực. Nếu dữ liệu đầu vào khẳng định \(P\) sai sự thật, hệ thống vẫn có thể suy luận đúng **theo các tiền đề đã cung cấp** nhưng cho kết luận không đúng với thế giới.

### 5.4. Bảng chân trị của phép tương đương phản đảo

**Phản đảo (contrapositive)** của \(P\rightarrow Q\) là \(\neg Q\rightarrow\neg P\). Hai công thức có bảng chân trị giống hệt:

| \(P\) | \(Q\) | \(P\rightarrow Q\) | \(\neg Q\) | \(\neg P\) | \(\neg Q\rightarrow\neg P\) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | T | F | F | T |
| T | F | F | T | F | F |
| F | T | T | F | T | T |
| F | F | T | T | T | T |

Do đó:

\[
P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P.
\]

**Đảo (converse)** \(Q\rightarrow P\) và **phủ định hai vế (inverse)** \(\neg P\rightarrow\neg Q\) cũng tương đương **với nhau**, nhưng thường **không tương đương** với \(P\rightarrow Q\).

## 6. Hằng đúng, hằng sai và khả năng thỏa mãn

Sau khi có bảng chân trị, ta có thể phân loại công thức theo tất cả các phép gán:

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Hằng đúng (tautology/valid formula)** | Đúng dưới **mọi** phép gán. | \(P\lor\neg P\). |
| **Hằng sai (contradiction/unsatisfiable formula)** | Sai dưới **mọi** phép gán. | \(P\land\neg P\). |
| **Thỏa mãn được (satisfiable)** | Có **ít nhất một** phép gán làm công thức đúng. | \(P\land Q\) (khi \(P=Q=T\)). |
| **Ngẫu nhiên đúng/sai theo phép gán (contingent)** | Có ít nhất một phép gán đúng **và** một phép gán sai. | \(P\rightarrow Q\). |

Ký hiệu thường gặp:

- \(\models\varphi\): \(\varphi\) **hằng đúng**, nghĩa là đúng ở mọi phép gán.
- \(\varphi\) **thỏa mãn được** nếu tồn tại phép gán \(v\) sao cho \(v(\varphi)=T\).
- \(\varphi\) **không thỏa mãn được** nếu không tồn tại phép gán làm nó đúng.

Vì một công thức hằng đúng thì đúng ở mọi phép gán, nó đồng thời thỏa mãn được. Một công thức thỏa mãn được **chưa chắc** hằng đúng. Một công thức hằng sai **không** thỏa mãn được.

### 6.1. Ví dụ phân loại bằng bảng

| \(P\) | \(\neg P\) | \(P\lor\neg P\) | \(P\land\neg P\) | \(P\) |
| :---: | :---: | :---: | :---: | :---: |
| T | F | **T** | F | T |
| F | T | **T** | F | F |

- \(P\lor\neg P\) là **hằng đúng**, còn gọi là luật bài trung (excluded middle) của logic cổ điển.
- \(P\land\neg P\) là **hằng sai**, thể hiện một mâu thuẫn trực tiếp.
- \(P\) là công thức **contingent**: có thể đúng hoặc sai tùy phép gán.

**Tập tiền đề** \(\Gamma=\{\varphi_1,\ldots,\varphi_k\}\) được gọi là **thỏa mãn được đồng thời** nếu tồn tại một phép gán làm **tất cả** tiền đề đúng. Với tập hữu hạn, có thể kiểm tra bằng bảng của \(\varphi_1\land\cdots\land\varphi_k\).

Ví dụ \(\{P,\neg P\}\) không có phép gán nào thỏa mãn cả hai. Nếu hệ tri thức khẳng định cả hai cùng đúng, đó là dấu hiệu cần kiểm tra xung đột sự kiện hoặc quy tắc.

### 6.2. “Có mô hình” nghĩa là gì?

Một **mô hình** của công thức \(\varphi\) trong logic mệnh đề là một phép gán \(v\) sao cho \(v(\varphi)=T\). Ví dụ:

\[
\varphi=P\lor Q.
\]

Các phép gán \((P,Q)=(T,T),(T,F),(F,T)\) là mô hình của \(\varphi\); \((F,F)\) không phải. Từ “mô hình” ở đây là **một cách diễn giải làm công thức đúng**, không đồng nghĩa mô hình học máy như logistic regression hay cây quyết định.

## 7. Hệ quả logic và tính hợp lệ của suy luận

Việc một công thức **thỏa mãn được** khác với việc một kết luận **bắt buộc phải đúng nếu các tiền đề đúng**.

Cho tập tiền đề \(\Gamma\) và kết luận \(\psi\). Ta viết:

\[
\boxed{\Gamma\models\psi}
\]

nếu **mọi phép gán** làm tất cả công thức trong \(\Gamma\) đúng cũng làm \(\psi\) đúng. Đây là quan hệ **hệ quả logic (semantic entailment)**. Có thể diễn đạt tương đương:

> Không tồn tại một phép gán khiến tất cả tiền đề đúng mà kết luận sai.

Với tập tiền đề hữu hạn \(\Gamma=\{\varphi_1,\ldots,\varphi_k\}\):

\[
\Gamma\models\psi
\quad\Longleftrightarrow\quad
\models(\varphi_1\land\cdots\land\varphi_k)\rightarrow\psi.
\]

Nếu \(\Gamma\) rỗng, điều kiện là \(\psi\) phải hằng đúng.

### 7.1. Ví dụ suy luận hợp lệ

Giả sử:

\[
\Gamma=\{P,\ P\rightarrow Q\}.
\]

Những hàng làm **cả** \(P\) và \(P\rightarrow Q\) đúng chỉ có hàng \(P=T,Q=T\). Ở hàng đó, \(Q=T\). Vì vậy:

\[
\{P,P\rightarrow Q\}\models Q.
\]

Đây là **modus ponens**. Một quy tắc hợp lệ khác là **modus tollens**:

\[
\{P\rightarrow Q,\neg Q\}\models\neg P.
\]

Nếu \(P\rightarrow Q\) đúng mà \(Q\) sai, thì \(P\) buộc phải sai.

### 7.2. Ví dụ suy luận sai: khẳng định hậu quả

Từ \(P\rightarrow Q\) và \(Q\), kết luận \(P\) là **không hợp lệ**:

\[
\{P\rightarrow Q,Q\}\not\models P.
\]

Một **phản mô hình (countermodel)** là:

\[
P=F,\qquad Q=T.
\]

Với phép gán này, \(P\rightarrow Q=T\) và \(Q=T\), nhưng \(P=F\). Chỉ một phản mô hình là đủ bác bỏ suy luận.

Ví dụ nghiệp vụ: “Nếu học viên hoàn thành nhập môn thì có quyền đăng ký ML” và “Lan có quyền đăng ký ML” không đủ kết luận Lan đã hoàn thành nhập môn; có thể tồn tại đường đặc cách hoặc điều kiện khác. Về mặt logic, điều quan trọng là các tiền đề **không loại trừ** trường hợp \(P=F,Q=T\).

### 7.3. Ví dụ suy luận sai: phủ định tiền đề

Từ \(P\rightarrow Q\) và \(\neg P\), không thể suy ra \(\neg Q\):

\[
\{P\rightarrow Q,\neg P\}\not\models\neg Q.
\]

Vẫn chọn \(P=F,Q=T\): cả hai tiền đề đúng nhưng \(\neg Q=F\). Đây là lỗi **denying the antecedent**, thường xảy ra khi người viết quy tắc tưởng “nếu” đồng nghĩa “khi và chỉ khi”.

### 7.4. Trường hợp tiền đề mâu thuẫn

Trong logic mệnh đề cổ điển, nếu \(\Gamma\) **không thỏa mãn được**, thì \(\Gamma\models\psi\) với **mọi** \(\psi\). Lý do là không tồn tại phép gán làm tất cả tiền đề đúng; vì thế cũng không thể có phép gán làm tiền đề đúng và kết luận sai. Tính chất này thường được gọi là **nguyên lý bùng nổ (principle of explosion)**.

Điều đó không có nghĩa một cơ sở tri thức mâu thuẫn đã chứng minh được mọi điều đúng ngoài đời. Với hệ thống thực tế, nên phát hiện và xử lý **mâu thuẫn trong tiền đề** trước khi sử dụng kết luận tự động; một số hệ thống dùng các logic không cổ điển hoặc chiến lược khác để xử lý dữ liệu mâu thuẫn.

## 8. Tương đương logic và những quy luật thường dùng

Hai công thức \(\varphi,\psi\) **tương đương logic** nếu chúng có cùng giá trị chân trị trong **mọi** phép gán:

\[
\boxed{\varphi\equiv\psi
\quad\Longleftrightarrow\quad
\models(\varphi\leftrightarrow\psi)}.
\]

Một công thức hợp nhất với một công thức khác theo phép biến đổi tương đương có thể đơn giản hóa luật, nhưng phải giữ nguyên giá trị đúng/sai trong mọi trường hợp; không thể chỉ thử vài trường hợp thuận lợi.

| Quy luật | Tương đương |
| --- | --- |
| Phủ định kép | \(\neg\neg P\equiv P\) |
| De Morgan 1 | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| De Morgan 2 | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Kéo theo | \(P\rightarrow Q\equiv\neg P\lor Q\) |
| Phủ định kéo theo | \(\neg(P\rightarrow Q)\equiv P\land\neg Q\) |
| Phản đảo | \(P\rightarrow Q\equiv\neg Q\rightarrow\neg P\) |
| Tương đương hai chiều | \(P\leftrightarrow Q\equiv(P\rightarrow Q)\land(Q\rightarrow P)\) |
| Giao hoán | \(P\land Q\equiv Q\land P\); \(P\lor Q\equiv Q\lor P\) |
| Kết hợp | \((P\land Q)\land R\equiv P\land(Q\land R)\); tương tự với \(\lor\) |
| Phân phối | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| Phân phối chiều còn lại | \(P\lor(Q\land R)\equiv(P\lor Q)\land(P\lor R)\) |
| Luật hấp thụ | \(P\lor(P\land Q)\equiv P\); \(P\land(P\lor Q)\equiv P\) |
| Luật đơn vị | \(P\land\top\equiv P\); \(P\lor\bot\equiv P\) |

Chú ý: các quy luật này áp dụng cho **logic mệnh đề cổ điển hai giá trị**. Trong những hệ logic nhiều giá trị, logic trực giác hoặc hệ thống xử lý dữ liệu không chắc chắn, không phải mọi luật cổ điển đều giữ nguyên.

### 8.1. Kiểm tra De Morgan bằng bảng chân trị

| \(P\) | \(Q\) | \(P\land Q\) | \(\neg(P\land Q)\) | \(\neg P\) | \(\neg Q\) | \(\neg P\lor\neg Q\) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | T | F | F | F | F |
| T | F | F | T | F | T | T |
| F | T | F | T | T | F | T |
| F | F | F | T | T | T | T |

Cột \(\neg(P\land Q)\) và cột \(\neg P\lor\neg Q\) trùng nhau hoàn toàn, nên hai biểu thức tương đương. Đây là bằng chứng **cho mọi phép gán** bởi bảng đã bao phủ tất cả bốn hàng.

### 8.2. Đừng nhầm “khi”, “chỉ khi”, “khi và chỉ khi”

Khi dịch quy định thành logic, thứ tự mệnh đề rất dễ bị đảo:

| Diễn đạt | Công thức | Cách hiểu |
| --- | --- | --- |
| “Nếu \(P\) thì \(Q\)” | \(P\rightarrow Q\) | \(P\) là điều kiện **đủ** cho \(Q\). |
| “\(P\) nếu \(Q\)” | \(Q\rightarrow P\) | \(Q\) là điều kiện đủ cho \(P\). |
| “\(P\) chỉ khi \(Q\)” | \(P\rightarrow Q\) | \(Q\) là điều kiện **cần** cho \(P\). |
| “\(P\) khi và chỉ khi \(Q\)” | \(P\leftrightarrow Q\) | \(P,Q\) là điều kiện cần và đủ của nhau. |

Ví dụ: “Học viên được cấp chứng nhận **chỉ khi** đã hoàn thành bài kiểm tra” phải được diễn đạt:

\[
\operatorname{CapChungNhan}\rightarrow\operatorname{HoanThanhKiemTra}.
\]

Quy định này **chưa** khẳng định hoàn thành bài kiểm tra là đủ để được cấp chứng nhận, vì có thể còn các điều kiện khác. Đảo thành \(\operatorname{HoanThanhKiemTra}\rightarrow\operatorname{CapChungNhan}\) là thêm một cam kết mới mà văn bản gốc không có.

## 9. Từ bảng chân trị sang dạng chuẩn và suy luận tự động

Với ít biến, bảng chân trị là phương pháp đầy đủ và trực quan để kiểm tra một công thức. Khi số biến tăng, các hệ thống suy luận thường cần biểu diễn quy tắc ở một dạng thuận tiện hơn cho thuật toán.

### 9.1. Literal, clause, CNF và DNF

- **Literal** là một biến mệnh đề \(P\) hoặc phủ định \(\neg P\) của biến đó.
- **Mệnh đề tuyển (clause)** là phép OR của các literal, ví dụ \(\neg P\lor Q\lor R\). Trong logic mệnh đề, các luật suy luận dựa trên clause thường sử dụng dạng này.
- **Dạng chuẩn hội (CNF, conjunctive normal form)** là phép AND của các clause; ví dụ \((P\lor\neg Q)\land(\neg P\lor R)\).
- **Dạng chuẩn tuyển (DNF, disjunctive normal form)** là phép OR của các hạng, mỗi hạng là phép AND của các literal; ví dụ \((P\land Q)\lor(\neg P\land R)\).

Trong logic mệnh đề hữu hạn, mọi công thức đều có thể biến đổi về một CNF và một DNF **tương đương logic** (có thể tăng đáng kể kích thước). Với các thuật toán có biến phụ như biến đổi Tseitin, công thức CNF tạo ra thường được thiết kế để **đồng thỏa mãn được (equisatisfiable)** với công thức gốc, chứ không nhất thiết tương đương trực tiếp khi xét từng phép gán trên tập biến đã mở rộng.

### 9.2. Ví dụ chuyển về CNF

Chuyển:

\[
\varphi=\neg(P\rightarrow Q)\lor R.
\]

Bước 1 — Khử phép kéo theo:

\[
\neg(P\rightarrow Q)\lor R
\equiv\neg(\neg P\lor Q)\lor R.
\]

Bước 2 — Dùng De Morgan và phủ định kép:

\[
\neg(\neg P\lor Q)\lor R
\equiv(P\land\neg Q)\lor R.
\]

Bước 3 — Phân phối OR qua AND:

\[
(P\land\neg Q)\lor R
\equiv(P\lor R)\land(\neg Q\lor R).
\]

Vậy một dạng CNF là:

\[
\boxed{(P\lor R)\land(\neg Q\lor R)}.
\]

Có thể lập bảng chân trị gồm \(2^3=8\) hàng để kiểm chứng hai vế đúng/sai giống nhau ở mọi phép gán. Nếu chỉ thay \(P=T,Q=F,R=F\), hai vế cùng đúng, nhưng **một hàng trùng nhau chưa đủ** chứng minh tương đương.

### 9.3. Phân giải (resolution) trên các clause

Xét ba tiền đề:

\[
P\rightarrow Q,\qquad Q\rightarrow R,\qquad P.
\]

Khử kéo theo, ta có các clause:

\[
\neg P\lor Q,\qquad \neg Q\lor R,\qquad P.
\]

Quy tắc resolution cho phép từ hai clause \(A\lor X\) và \(\neg X\lor B\) suy ra \(A\lor B\). Ở đây:

1. Từ \(\neg P\lor Q\) và \(P\), suy ra \(Q\).
2. Từ \(\neg Q\lor R\) và \(Q\), suy ra \(R\).

Đây là một chứng minh ngắn cho:

\[
\{P\rightarrow Q,\ Q\rightarrow R,\ P\}\models R.
\]

Phương pháp **chứng minh bằng phản chứng** có thể thêm \(\neg R\) vào tập tiền đề và dùng resolution cho tới khi sinh ra clause rỗng \(\square\), biểu thị hệ điều kiện không thể cùng đúng. Bảng chân trị và resolution đều có thể kiểm tra hệ quả logic, nhưng hoạt động theo cách khác nhau.

**Cần phân biệt:** ký hiệu \(\models\) mô tả quan hệ **ngữ nghĩa** (đúng ở mọi mô hình), còn ký hiệu \(\vdash\) thường mô tả khả năng **suy ra bằng một hệ quy tắc chứng minh**. Với một hệ suy luận đúng đắn và đầy đủ cho logic mệnh đề, hai cách nhìn tương thích theo nghĩa tương ứng, nhưng không phải mọi tập quy tắc tự thiết kế đều đã đúng đắn hoặc đầy đủ.

### 9.4. Quan hệ với bài toán SAT

**SAT (Boolean satisfiability)** hỏi: “Có tồn tại một phép gán khiến công thức logic mệnh đề đúng không?”. Ví dụ:

\[
\varphi=(P\lor Q)\land(\neg P\lor R)
\]

thỏa mãn được, chẳng hạn với \(P=T,Q=F,R=T\). Ngược lại \(P\land\neg P\) là không thỏa mãn được.

Một phép gán làm \(\varphi\) đúng là **chứng cứ** cho việc \(\varphi\) thỏa mãn được. Để xác định một công thức là **hằng đúng**, có thể kiểm tra \(\neg\varphi\) **không thỏa mãn được**. Để kiểm tra \(\Gamma\models\psi\), có thể kiểm tra:

\[
\left(\bigwedge_{\gamma\in\Gamma}\gamma\right)\land\neg\psi
\]

**không thỏa mãn được**.

Bộ giải SAT hiện đại thường dùng các kỹ thuật như lan truyền mệnh đề đơn vị, quay lui và học clause, nên thực tế có thể giải được nhiều bài toán lớn mà không phải dựng bảng chân trị tường minh. Tuy nhiên, bài toán SAT tổng quát là **NP-complete**; không nên suy ra rằng bộ giải luôn chạy nhanh với mọi trường hợp hoặc rằng mọi bài toán AI đều nên chuyển thành SAT.

## 10. Tự động lập bảng chân trị bằng Python

Đoạn mã sau không dùng thư viện ngoài và minh họa nguyên tắc **liệt kê mọi phép gán**. Ta biểu diễn riêng hàm kéo theo, tương đương hai chiều; sau đó kiểm tra luật phản đảo và công thức ba biến đã tính tay.

~~~python
from itertools import product


def implies(p: bool, q: bool) -> bool:
    return (not p) or q


def iff(p: bool, q: bool) -> bool:
    return p == q


bools = (True, False)

print("P Q | P->Q | not Q -> not P | equal")
for p, q in product(bools, repeat=2):
    left = implies(p, q)
    right = implies(not q, not p)
    print(p, q, "|", left, "|", right, "|", left == right)
    assert iff(left, right), "Hai vế phản đảo phải tương đương"

print("P Q R | (P or Q) and not R")
true_count = 0
for p, q, r in product(bools, repeat=3):
    value = (p or q) and (not r)
    print(p, q, r, "|", value)
    true_count += int(value)

assert true_count == 3  # Công thức ví dụ đúng ở 3/8 phép gán.

# Kiểm chứng modus ponens bằng cách tìm phản mô hình:
counterexamples = [
    (p, q)
    for p, q in product(bools, repeat=2)
    if p and implies(p, q) and not q
]
assert counterexamples == []

# Khẳng định hậu quả là suy luận KHÔNG hợp lệ:
invalid_inference_examples = [
    (p, q)
    for p, q in product(bools, repeat=2)
    if implies(p, q) and q and not p
]
assert invalid_inference_examples == [(False, True)]
~~~

Các điều kiện **assert** là kết quả **kỳ vọng từ logic** để người học tự kiểm tra khi chạy. Đây không phải log thực thi đã được kiểm chứng trên máy trong bài học. Cách liệt kê bằng **itertools.product** phù hợp với số biến nhỏ; khi \(n\) lớn, số hàng \(2^n\) nhanh chóng trở thành giới hạn.

### 10.1. Từ công thức tới thuật toán đánh giá tổng quát

Nếu muốn tính giá trị cho một công thức nhập vào bất kỳ, không nên dùng hàm **eval** để chạy trực tiếp chuỗi người dùng. Nên:

1. **Phân tích cú pháp (parse)** chuỗi thành cây cú pháp trừu tượng (AST) với các nút Variable, Not, And, Or, Implies, Iff.
2. **Kiểm tra cú pháp** và từ chối biểu thức không hợp lệ.
3. **Duyệt cây** theo phép gán đang xét để tính giá trị từng nút.
4. **Liệt kê các phép gán** và in kết quả nếu cần bảng đầy đủ.
5. **So sánh cột** để kiểm tra hằng đúng, hằng sai, tương đương hoặc hệ quả logic.

Giả mã cho đánh giá AST:

~~~text
EVALUATE(node, valuation):
    nếu node là biến:        trả valuation[node.name]
    nếu node là TOP:         trả True
    nếu node là BOTTOM:      trả False
    nếu node là NOT:         trả not EVALUATE(node.child, valuation)
    nếu node là AND:         trả EVALUATE(left) and EVALUATE(right)
    nếu node là OR:          trả EVALUATE(left) or EVALUATE(right)
    nếu node là IMPLIES:
        a = EVALUATE(left)
        b = EVALUATE(right)
        trả (not a) or b
    nếu node là IFF:
        a = EVALUATE(left)
        b = EVALUATE(right)
        trả a == b
~~~

Đây là giả mã minh họa; khi cài đặt thật, phải truyền **valuation** vào các lời gọi đệ quy, kiểm tra các nút không xác định và đặt quy tắc phân tích ngoặc/độ ưu tiên nhất quán.

### 10.2. Phân tích độ phức tạp

Với \(n\) biến mệnh đề phân biệt và công thức có độ dài cây cú pháp là \(m\):

- Một lần **đánh giá** công thức theo phép gán đã biết thường tốn \(O(m)\) thời gian với cách duyệt cây thẳng.
- Liệt kê tất cả \(2^n\) phép gán và đánh giá từng hàng tốn \(O(2^n m)\) thời gian nếu chưa tận dụng giá trị của những công thức con.
- Bảng hoàn chỉnh phải có \(2^n\) dòng; chỉ riêng việc **in/lưu** kết quả đã có chi phí tăng theo số dòng, kể cả khi có thuật toán kiểm chứng khác hiệu quả hơn.

Ví dụ, 10 biến tương ứng 1.024 hàng; 20 biến là 1.048.576 hàng; 30 biến là 1.073.741.824 hàng. Do đó bảng chân trị là công cụ học tập, kiểm thử trường hợp nhỏ và chứng minh dễ kiểm tra, còn dự án lớn thường xem xét SAT solver, BDD hoặc phương pháp suy luận cấu trúc.

## 11. Tình huống thực tế: diễn đạt quy tắc nghiệp vụ

Giả sử một chương trình học trực tuyến có ba biến:

- \(A\): “Học viên đã hoàn thành học phần nhập môn”.
- \(B\): “Học viên đã được xác nhận đủ điều kiện thanh toán hoặc miễn phí”.
- \(C\): “Học viên được phép đăng ký học phần ML”.

Bộ phận đào tạo phát biểu: “Nếu cả \(A\) và \(B\) đều đúng, học viên được phép đăng ký học phần ML”. Ta mã hóa:

\[
\boxed{(A\land B)\rightarrow C}.
\]

**Quan sát:** công thức này chỉ nói **\(A\land B\) là điều kiện đủ cho \(C\)**. Nó **không nói** rằng nếu \(A=F\) hoặc \(B=F\), thì \(C\) buộc phải sai. Có thể có ngoại lệ, miễn trừ hoặc một chính sách khác. Nếu chính sách thực sự là “được phép đăng ký **khi và chỉ khi** cả A, B đều đúng”, công thức cần là:

\[
C\leftrightarrow(A\land B).
\]

Hai chính sách **khác nhau về nội dung**, không thể tùy ý đổi từ kéo theo một chiều sang tương đương hai chiều.

### 11.1. Kiểm tra một số tình huống

| \(A\) | \(B\) | \(C\) | \((A\land B)\rightarrow C\) | Diễn giải |
| :---: | :---: | :---: | :---: | --- |
| T | T | T | T | Hai điều kiện đã thỏa, học viên có quyền đăng ký. |
| T | T | F | **F** | Trái luật: đáp ứng cả hai điều kiện nhưng bị từ chối. |
| T | F | T | T | Không vi phạm luật **một chiều**; có thể là trường hợp ngoại lệ. |
| F | T | F | T | Không vi phạm luật vì tiền đề hội sai. |
| F | F | T | T | Luật một chiều chưa cấm trường hợp này. |

Đây là bảng gồm các **hàng tiêu biểu**, không phải toàn bộ tám hàng của ba biến. Nếu muốn chứng minh tính hằng đúng hoặc tương đương, cần xét đầy đủ tám tổ hợp.

### 11.2. Thêm sự kiện và suy luận

Giả sử có thêm các sự kiện:

\[
A,\qquad B.
\]

Ta có:

\[
\{A,B,(A\land B)\rightarrow C\}\models C.
\]

Vì từ \(A,B\) suy ra \(A\land B\), sau đó áp dụng modus ponens cho \((A\land B)\rightarrow C\), suy ra \(C\).

Nếu **chưa biết \(B\)**, ta không tự động kết luận \(\neg B\). Với tập tiền đề chỉ có \(A\) và \((A\land B)\rightarrow C\), có cả mô hình \(A=T,B=F,C=F\) lẫn mô hình \(A=T,B=T,C=T\); do đó chưa suy ra \(C\) hay \(\neg C\).

Đây là khác biệt quan trọng giữa **chưa có bằng chứng**, **bằng chứng phủ định**, và **giả định thế giới đóng** khi đọc cơ sở dữ liệu. Trong ngữ nghĩa logic mệnh đề cổ điển đang học, việc không liệt kê một sự kiện không tự khiến phủ định của nó đúng.

### 11.3. Ứng dụng và ranh giới

Những quy tắc mệnh đề phù hợp với kiểm thử trạng thái hệ thống, kiểm tra mâu thuẫn trong chính sách đơn giản, kiểm chứng một số điều kiện an toàn và suy luận từ tập sự kiện đã chuẩn hóa. Tuy nhiên:

- Một biến nguyên tử có thể mang quá nhiều ngữ nghĩa: “Hoàn thành học phần” cần xác định người, khóa và thời điểm; một chữ \(A\) không tự chứa đủ thông tin đó.
- Với \(k\) học viên và nhiều điều kiện, viết một biến khác nhau cho từng sự kiện có thể trở nên cồng kềnh. **Logic vị từ** cho phép dùng biến đối tượng và lượng từ để biểu diễn quy tắc tổng quát.
- Logic cổ điển xử lý **đúng/sai**, không tự cho biết độ tin cậy khi dữ liệu thiếu, cảm biến nhiễu hay sự kiện chỉ đúng với một xác suất.
- Công thức \(A\rightarrow C\) không khẳng định hành động làm \(A\) trở thành đúng sẽ **gây ra** \(C\); suy luận nhân quả cần câu hỏi và giả định khác.
- Quy tắc có thể nhất quán về mặt logic nhưng sai về nghiệp vụ. Cần người phụ trách xác nhận chính sách, thời điểm áp dụng và quyền sử dụng dữ liệu trước khi tự động hóa.

### 11.4. Minh họa luồng xây dựng hệ suy luận

~~~mermaid
flowchart TD
    A["Phát biểu nghiệp vụ và định nghĩa biến"] --> B["Công thức có cú pháp hợp lệ"]
    B --> C["Chốt ngữ nghĩa các phép nối và quy tắc"]
    C --> D["Bảng chân trị hoặc SAT: kiểm tra mâu thuẫn và hệ quả"]
    D --> E["Áp dụng dữ kiện hiện tại"]
    E --> F["Kết luận kèm giả định và phạm vi"]
    F --> G["Đối chiếu với chính sách thực tế và kiểm tra lỗi"]
~~~

Trong quy trình này, dữ liệu hiện tại quyết định phát biểu nguyên tử nào đúng hoặc sai ở một thời điểm, còn bộ suy luận kiểm tra các quan hệ giữa những phát biểu đó. Nên ghi nhận trường hợp dữ liệu chưa xác định, quy tắc mâu thuẫn hoặc ngoài phạm vi thay vì tự biến sự vắng mặt của dữ liệu thành khẳng định phủ định.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Vì sao sai? | Cách kiểm tra/sửa |
| --- | --- | --- |
| “Một công thức hợp lệ về cú pháp chắc chắn đúng.” | Cú pháp chỉ xác định biểu thức có thể đọc và đánh giá. | Gán các giá trị biến rồi tính theo bảng chân trị. |
| “P kéo theo Q nghĩa là Q kéo theo P.” | Hai chiều có thể cho giá trị khác nhau. | Thử \(P=F,Q=T\). |
| “Nếu P sai thì P kéo theo Q sai.” | Trong kéo theo vật chất, tiền đề sai làm điều kiện đúng. | Xem cột \(P\rightarrow Q\) ở hai hàng \(P=F\). |
| “P hoặc Q nghĩa là đúng duy nhất một.” | OR thông thường là OR bao hàm. | Dùng XOR nếu muốn loại trừ cả hai cùng đúng. |
| “P chỉ khi Q nghĩa là Q kéo theo P.” | “Chỉ khi” làm Q thành điều kiện cần của P. | Viết \(P\rightarrow Q\), đối chiếu phản ví dụ. |
| “Bảng chân trị bốn hàng đủ kiểm tra công thức ba biến.” | Ba biến có tám phép gán. | Đếm biến phân biệt, lập \(2^n\) hàng. |
| “Không có phản ví dụ trong vài hàng là suy luận hợp lệ.” | Có thể còn phép gán khác chưa được xét. | Duyệt tất cả phép gán hoặc dùng chứng minh hợp lệ. |
| “Thỏa mãn được đồng nghĩa hằng đúng.” | Một công thức có thể chỉ đúng ở một số hàng. | Kiểm tra có ít nhất một hàng đúng hay **mọi** hàng đúng. |
| “Không biết P nghĩa là phủ định P.” | Logic mệnh đề cổ điển không có quy tắc mặc định như vậy. | Phân biệt dữ kiện chưa có và dữ kiện phủ định. |
| “Luật P kéo theo Q chứng minh P gây ra Q.” | Kéo theo vật chất chỉ nói về điều kiện chân trị. | Nếu cần tác động can thiệp, thiết kế suy luận nhân quả riêng. |
| “Công thức mâu thuẫn có thể dùng làm nền tảng suy luận an toàn.” | Trong logic cổ điển, từ tiền đề không thỏa mãn được sẽ suy ra mọi kết luận. | Kiểm tra tính nhất quán của tập tiền đề. |
| “Một thuật toán đúng logic bảo đảm dữ kiện nghiệp vụ chính xác.” | Luật và sự kiện đầu vào có thể sai, lỗi thời hoặc thiếu. | Xác minh nguồn, thời điểm, phạm vi và người chịu trách nhiệm. |

## 13. Bài tập tự kiểm tra

Hãy giải dựa trên định nghĩa và bảng chân trị, sau đó mới đọc phần đối chiếu. Mọi bài dùng logic mệnh đề cổ điển hai giá trị; các biến trong cùng bài được coi là độc lập về khả năng gán trừ khi có tiền đề ràng buộc.

### Bài A — Phân biệt cú pháp và ngữ nghĩa

Cho các chuỗi: \(P\), \(\neg(P\lor Q)\), \(P\rightarrow\), \((P\land Q)\rightarrow R\), \((P\lor)\). Hãy xác định biểu thức hợp lệ về cú pháp. Với \(P=T,Q=F,R=F\), tính giá trị của những công thức hợp lệ.

### Bài B — Bảng chân trị ba biến

Lập đầy đủ tám hàng cho:

\[
\varphi=(P\lor Q)\land\neg R.
\]

Hỏi có bao nhiêu phép gán khiến \(\varphi\) đúng? Công thức là hằng đúng, hằng sai hay contingent?

### Bài C — Hằng đúng và phản mô hình

1. Kiểm tra \((P\land(P\rightarrow Q))\rightarrow Q\) có hằng đúng không.
2. Kiểm tra \((P\rightarrow Q)\rightarrow(Q\rightarrow P)\) có hằng đúng không; nếu không, chỉ ra một phản mô hình.

### Bài D — Biến đổi công thức

1. Viết một công thức tương đương với \(\neg(P\rightarrow Q)\) chỉ sử dụng \(\neg\) và \(\land\).
2. Viết \(P\leftrightarrow Q\) dưới dạng OR của hai biểu thức AND chỉ chứa literal.
3. Đưa \(\neg(P\rightarrow Q)\lor R\) về CNF.

### Bài E — Suy luận đúng hay sai?

Với mỗi tập tiền đề, xác định có hệ quả logic hay không. Nếu sai, đưa ra phép gán làm tiền đề đúng nhưng kết luận sai:

1. \(\{P\rightarrow Q,\ P\}\models Q\)?
2. \(\{P\rightarrow Q,\ Q\}\models P\)?
3. \(\{P\lor Q,\ \neg P\}\models Q\)?
4. \(\{P\rightarrow Q,\ \neg P\}\models\neg Q\)?

### Bài F — Dịch điều kiện nghiệp vụ

Đặt \(A\): “đã hoàn thành nhập môn”, \(B\): “được phép đăng ký ML”. Viết công thức cho ba câu **khác nhau**:

1. “Nếu hoàn thành nhập môn thì được phép đăng ký ML.”
2. “Chỉ khi hoàn thành nhập môn mới được phép đăng ký ML.”
3. “Được phép đăng ký ML khi và chỉ khi đã hoàn thành nhập môn.”

Cho \(A=F,B=T\), câu nào bị vi phạm?

### Bài G — Tính số hàng và chọn cách kiểm chứng

Một hệ thống có 12 biến mệnh đề phân biệt. Bảng chân trị đầy đủ có bao nhiêu hàng? Nếu hệ thống dùng 25 biến, việc lập bảng trực tiếp có còn tiện cho rà soát thủ công không? Nêu một hướng thay thế để kiểm tra tính thỏa mãn được.

### Bài H — Suy luận khi tiền đề thiếu

Cho duy nhất luật \((A\land B)\rightarrow C\) và sự kiện \(A=T\). Có đủ cơ sở kết luận \(C=T\), \(C=F\) hoặc \(B=F\) không? Hãy đưa ra hai phép gán thể hiện các khả năng khác nhau nhưng cùng thỏa mãn luật và sự kiện.

## 14. Gợi ý đáp án và tự đối chiếu

**Bài A.** Hợp lệ: \(P\), \(\neg(P\lor Q)\), \((P\land Q)\rightarrow R\). Không hợp lệ: \(P\rightarrow\) và \((P\lor)\). Với \(P=T,Q=F,R=F\): \(P=T\); \(\neg(P\lor Q)=\neg T=F\); \((P\land Q)\rightarrow R=F\rightarrow F=T\).

**Bài B.** Bảng đã được trình bày ở mục 5.2. Chỉ các hàng \((T,T,F),(T,F,F),(F,T,F)\) làm công thức đúng, tức **3/8 phép gán**. Công thức là **contingent** vì có cả hàng đúng và hàng sai; do đó thỏa mãn được nhưng không hằng đúng.

**Bài C.** (1) **Hằng đúng** theo bảng mục 5.3: không tồn tại phép gán làm tiền đề \(P\land(P\rightarrow Q)\) đúng mà \(Q\) sai. (2) **Không hằng đúng**: chọn \(P=F,Q=T\), ta có \(P\rightarrow Q=T\), \(Q\rightarrow P=F\), nên \(T\rightarrow F=F\).

**Bài D.**

1. \(\neg(P\rightarrow Q)\equiv P\land\neg Q\).
2. \(P\leftrightarrow Q\equiv(P\land Q)\lor(\neg P\land\neg Q)\).
3. \(\neg(P\rightarrow Q)\lor R\equiv(P\lor R)\land(\neg Q\lor R)\). Có thể kiểm tra bằng bảng tám hàng.

**Bài E.**

1. **Đúng**, quy tắc modus ponens.
2. **Sai**: phản mô hình \(P=F,Q=T\); \(P\rightarrow Q\) và \(Q\) đều đúng nhưng \(P\) sai.
3. **Đúng**, vì \(P\lor Q=T\) trong khi \(P=F\), buộc \(Q=T\).
4. **Sai**: phản mô hình \(P=F,Q=T\); tiền đề đều đúng còn \(\neg Q=F\).

**Bài F.**

1. \(A\rightarrow B\).
2. \(B\rightarrow A\).
3. \(A\leftrightarrow B\).

Với \(A=F,B=T\): (1) đúng vì tiền đề \(A\) sai; (2) **sai** vì \(B=T\) nhưng \(A=F\); (3) **sai** vì hai bên không cùng giá trị. Cần xác nhận cách đọc “chỉ khi” với người đặt quy định trước khi triển khai.

**Bài G.** Với 12 biến: \(2^{12}=4096\) hàng. Với 25 biến: \(2^{25}=33.554.432\) hàng, không phù hợp để rà soát thủ công. Có thể dùng bộ giải **SAT** để tìm một phép gán thỏa mãn, hoặc chứng minh không tồn tại phép gán thỏa mãn mà không nhất thiết phải in mọi hàng.

**Bài H.** **Chưa đủ cơ sở** cho cả ba kết luận \(C=T\), \(C=F\), \(B=F\). Hai phép gán cùng thỏa luật và \(A=T\):

- \(A=T,B=F,C=F\): tiền đề \(A\land B=F\), nên kéo theo đúng.
- \(A=T,B=T,C=T\): tiền đề và kết luận đều đúng.

Ngoài ra \(A=T,B=F,C=T\) cũng hợp lệ theo luật một chiều, cho thấy từ thông tin hiện có không thể xác định duy nhất \(C\).

## 15. Ghi nhớ

- **Cú pháp** xác định biểu thức nào là công thức được xây dựng đúng; **ngữ nghĩa** xác định giá trị của công thức theo một phép gán chân trị.
- **Bảng chân trị** liệt kê đủ \(2^n\) phép gán cho \(n\) biến phân biệt, tính từng công thức con trước khi tính công thức tổng.
- **Kéo theo vật chất \(P\rightarrow Q\)** chỉ sai khi \(P=T,Q=F\); **OR bao hàm** cho phép cả hai bên cùng đúng.
- **Hằng đúng** nghĩa là đúng ở mọi phép gán; **thỏa mãn được** chỉ cần ít nhất một phép gán đúng; **hằng sai** không có phép gán đúng.
- **Hệ quả logic** yêu cầu không tồn tại phản mô hình làm mọi tiền đề đúng nhưng kết luận sai; **tương đương logic** yêu cầu hai công thức có cùng giá trị dưới mọi phép gán.
- **CNF, DNF, resolution và SAT** mở rộng cách kiểm chứng khi bảng chân trị không còn thuận tiện, nhưng đều cần công thức được mô hình hóa chính xác.
- Trong module **AI_MACHINE_LEARNING**, logic mệnh đề là một phương pháp **suy luận dựa trên tri thức**. Cần phân biệt bằng chứng logic từ luật với dự đoán xác suất và suy luận nhân quả; kết luận chỉ có ý nghĩa thực tế khi phát biểu, dữ liệu và phạm vi của luật được xác nhận đúng.
