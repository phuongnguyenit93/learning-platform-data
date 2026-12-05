# Đối tượng, cấu trúc, quan hệ và phép biến đổi trong mô hình toán

Trong **Computer Science Mathematical Foundations**, ta dùng toán học để mô tả dữ liệu, trạng thái và quy tắc của một vấn đề trước khi thiết kế thuật toán hoặc chương trình. Một mô hình toán thường được xây dựng từ bốn thành phần: các **đối tượng** cần xét, **cấu trúc** tổ chức chúng, **quan hệ** mô tả cách chúng liên kết và **phép biến đổi** mô tả cách chúng thay đổi.

Nắm được bốn thành phần này giúp ta chuyển một tình huống thực tế thành ký hiệu rõ ràng, kiểm tra giả định, lập luận về tính đúng đắn và tạo nền tảng cho việc phân tích thuật toán. Chúng cũng kết nối trực tiếp với các chủ đề logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc trong chương trình.

## 1. Đối tượng toán học và miền giá trị

**Đối tượng toán học** là thực thể trừu tượng mà mô hình quan tâm. Tùy bài toán, một đối tượng có thể là số nguyên, chuỗi ký tự, người dùng, tác vụ, đỉnh của đồ thị, trạng thái của máy hoặc một tập hợp khác. Ta không cần giữ mọi chi tiết của thế giới thực; chỉ giữ những thuộc tính có ảnh hưởng đến câu hỏi đang giải quyết.

Một **miền** (domain) là tập hợp các giá trị hợp lệ cho một loại đối tượng. Ví dụ:

- \(\mathbb{N}\) có thể biểu diễn số lượng hoặc thời lượng tính theo đơn vị rời rạc.
- \(\mathbb{Z}\) biểu diễn số nguyên, bao gồm số âm, số không và số dương.
- \(V\) có thể là tập các đỉnh trong một đồ thị.
- \(S\) có thể là tập mọi trạng thái hợp lệ của một hệ thống.

Quy ước về \(\mathbb{N}\) có thể khác nhau giữa các tài liệu: có nơi bao gồm \(0\), có nơi bắt đầu từ \(1\). Khi một kết luận phụ thuộc vào quy ước này, cần nêu rõ ngay trong mô hình.

Ký hiệu \(x \in A\) cho biết \(x\) là phần tử của tập \(A\). Ký hiệu \(A \subseteq B\) cho biết mọi phần tử của \(A\) cũng thuộc \(B\). Tích Descartes \(A \times B\) là tập các cặp có thứ tự \((a,b)\) với \(a \in A\) và \(b \in B\).

Ví dụ, nếu \(A=\{1,2\}\) và \(B=\{x,y\}\), thì:

\[
A \times B = \{(1,x),(1,y),(2,x),(2,y)\}.
\]

Tích Descartes là nền tảng để định nghĩa quan hệ giữa các miền. Thứ tự trong cặp có ý nghĩa: nói \((a,b)\in R\) không tự động đồng nghĩa với \((b,a)\in R\).

### Thuộc tính và vị từ

Một đối tượng thường được mô tả bằng các thuộc tính. Trong ngôn ngữ toán học, thuộc tính có thể được biểu diễn bằng **vị từ** (predicate), tức một biểu thức nhận giá trị đúng hoặc sai.

Ví dụ, với miền số nguyên, vị từ \(Even(n)\) có nghĩa là “\(n\) là số chẵn” và có thể định nghĩa bằng:

\[
Even(n) \iff \exists k \in \mathbb{Z}: n=2k.
\]

Vị từ \(Positive(n)\) có thể được định nghĩa là \(n>0\). Khi mô hình hóa, cần nêu rõ miền mà biến thuộc về; điều kiện \(n>0\) có ý nghĩa khác nhau nếu \(n\) là số nguyên, số thực hay một kiểu dữ liệu có thứ tự khác.

## 2. Cấu trúc toán học

Một **cấu trúc toán học** tổ chức các đối tượng bằng những quan hệ, phép toán hoặc quy tắc nhất định. Cùng một tập phần tử có thể mang nhiều cấu trúc khác nhau, tùy điều ta muốn nghiên cứu.

Chẳng hạn, tập \(\mathbb{Z}\) có thể được xem xét cùng quan hệ thứ tự \(\leq\), cùng phép cộng \(+\), hoặc cùng cả hai. Tập phần tử tự nó chưa nói lên các quy tắc này; cấu trúc được xác định bởi những thành phần bổ sung và các tính chất chúng phải thỏa mãn.

Để trình bày một mô hình trong bài học này, ta dùng ký hiệu khái quát:

\[
\mathcal{M}=(\mathcal{D},\mathcal{R},\mathcal{F},\mathcal{A})
\]

Trong đó:

- \(\mathcal{D}\) là các miền đối tượng.
- \(\mathcal{R}\) là các quan hệ trên hoặc giữa những miền đó.
- \(\mathcal{F}\) là các hàm và phép toán.
- \(\mathcal{A}\) là các tiên đề, điều kiện và giả định mà mô hình phải thỏa mãn.

Đây là cách ghi nhớ tiện dụng cho việc mô hình hóa, không phải một khuôn ký hiệu duy nhất bắt buộc cho mọi ngành toán. Một mô hình cụ thể có thể không cần đủ cả bốn thành phần hoặc có thể bổ sung hằng, kiểu dữ liệu và quy tắc khác.

### Ví dụ: cấu trúc đại số

Một phép toán hai ngôi trên tập \(A\) là một hàm có dạng:

\[
* : A \times A \rightarrow A.
\]

Vì kết quả vẫn thuộc \(A\), phép toán có tính **đóng** trên tập đó. Tùy các tiên đề đi kèm, ta có những cấu trúc đại số quen thuộc:

| Cấu trúc | Thành phần và tính chất chính | Ví dụ |
|---|---|---|
| Nửa nhóm (semigroup) | Tập cùng phép toán đóng, có tính kết hợp | Chuỗi ký tự với phép nối |
| Monoid | Nửa nhóm có phần tử đơn vị | Chuỗi ký tự với phép nối và chuỗi rỗng |
| Nhóm (group) | Monoid mà mỗi phần tử có phần tử nghịch đảo | Số nguyên với phép cộng |

Tính kết hợp có dạng \((a*b)*c=a*(b*c)\). Phần tử đơn vị \(e\) thỏa \(e*a=a*e=a\). Phần tử nghịch đảo của \(a\) là phần tử \(a^{-1}\) thỏa \(a*a^{-1}=a^{-1}*a=e\). Với số nguyên dưới phép cộng, phần tử đơn vị là \(0\) và nghịch đảo của \(a\) là \(-a\).

Các tiên đề này giúp suy luận về phép toán mà không phải kiểm tra riêng từng giá trị. Trong lập trình, tính kết hợp của phép nối chuỗi cho phép thay đổi cách nhóm các phép nối mà không đổi kết quả; tính đóng giúp bảo đảm kết quả của phép toán vẫn thuộc kiểu miền đã chọn.

## 3. Quan hệ giữa các đối tượng

Một **quan hệ hai ngôi** từ tập \(A\) đến tập \(B\) là một tập con của tích Descartes:

\[
R \subseteq A \times B.
\]

Ta viết \(aRb\) hoặc \((a,b)\in R\) khi \(a\) có quan hệ \(R\) với \(b\). Nếu \(A=B\), quan hệ được gọi là quan hệ trên \(A\).

Ví dụ, gọi \(Student\) là tập sinh viên và \(Course\) là tập học phần. Quan hệ \(Enrolls\) có thể được định nghĩa như sau:

\[
Enrolls \subseteq Student \times Course.
\]

\((s,c)\in Enrolls\) có nghĩa sinh viên \(s\) đăng ký học phần \(c\). Một sinh viên có thể đăng ký nhiều học phần và một học phần có thể có nhiều sinh viên. Vì vậy, đây là quan hệ nhiều-nhiều, không nhất thiết là một hàm.

### Các tính chất thường gặp của quan hệ

Với quan hệ \(R\) trên tập \(A\), ta thường kiểm tra các tính chất sau:

| Tính chất | Định nghĩa |
|---|---|
| Phản xạ (reflexive) | \(\forall a\in A,\ aRa\) |
| Phi phản xạ (irreflexive) | \(\forall a\in A,\ \neg(aRa)\) |
| Đối xứng (symmetric) | \(aRb\Rightarrow bRa\) với mọi \(a,b\in A\) |
| Phản đối xứng (antisymmetric) | \(aRb\land bRa\Rightarrow a=b\) |
| Bắc cầu (transitive) | \(aRb\land bRc\Rightarrow aRc\) |

Hai dạng quan hệ quan trọng là:

- **Quan hệ tương đương** có tính phản xạ, đối xứng và bắc cầu. Nó chia tập thành các lớp tương đương; các phần tử trong cùng lớp được xem là tương đương theo tiêu chí đã chọn. Ví dụ, trên số nguyên, quan hệ “có cùng số dư khi chia cho 3” là quan hệ tương đương.
- **Quan hệ thứ tự bộ phận** có tính phản xạ, phản đối xứng và bắc cầu. Ví dụ, quan hệ \(\subseteq\) trên các tập hợp là một thứ tự bộ phận. Không phải mọi cặp tập hợp đều so sánh được bằng quan hệ bao hàm.

Một thứ tự nghiêm ngặt thường được mô tả bằng quan hệ phi phản xạ và bắc cầu. Ví dụ \(<\) trên số nguyên là thứ tự nghiêm ngặt.

### Đồ thị là một cách biểu diễn quan hệ

Đồ thị có hướng có thể được định nghĩa là cặp:

\[
G=(V,E),\qquad E\subseteq V\times V,
\]

trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh có hướng. Cạnh \((u,v)\) biểu thị liên kết từ \(u\) đến \(v\). Với đồ thị vô hướng, cạnh thường được xem là cặp không có thứ tự; nếu dùng cặp có thứ tự để lưu trữ, ta cần quy ước biểu diễn cả hai chiều.

Ví dụ, đồ thị phụ thuộc công việc có thể dùng cạnh \((u,v)\) để nói công việc \(v\) chỉ được bắt đầu sau khi \(u\) hoàn thành. Quan hệ cạnh trực tiếp không nhất thiết có tính bắc cầu. Tuy nhiên, quan hệ “có một đường đi từ \(u\) đến \(v\)” là quan hệ đạt tới; trong đồ thị không có chu trình có hướng, quan hệ đạt tới giữa các đỉnh khác nhau tạo thành một thứ tự nghiêm ngặt.

## 4. Hàm, phép toán và phép biến đổi

Một **hàm** từ \(A\) đến \(B\) là quy tắc gán cho mỗi phần tử \(a\in A\) đúng một giá trị trong \(B\):

\[
f:A\rightarrow B.
\]

\(A\) là miền xác định (domain), \(B\) là miền đích (codomain), còn tập các giá trị thực sự nhận được là ảnh của hàm:

\[
Im(f)=\{f(a)\mid a\in A\}\subseteq B.
\]

Với một hàm toàn phần, mọi phần tử trong miền xác định đều phải có một kết quả. Nếu chỉ một số đầu vào có kết quả, ta đang mô tả **hàm bộ phận**; ví dụ phép chia \(a/b\) với đầu vào là các số nguyên và đầu ra thuộc \(\mathbb{Q}\) không được xác định khi \(b=0\). Khi làm việc với chương trình, cần phân biệt trường hợp hàm không có kết quả hợp lệ với trường hợp hàm trả về một giá trị đặc biệt như `null` hoặc `None`.

Ba tính chất thường dùng để mô tả hàm:

- **Đơn ánh (injective):** hai đầu vào khác nhau không thể cho cùng đầu ra. \(f(a_1)=f(a_2)\Rightarrow a_1=a_2\).
- **Toàn ánh (surjective):** mọi phần tử của miền đích đều là ảnh của ít nhất một đầu vào. \(\forall b\in B,\ \exists a\in A:f(a)=b\).
- **Song ánh (bijective):** vừa đơn ánh vừa toàn ánh. Khi đó hàm có hàm ngược \(f^{-1}:B\rightarrow A\).

Không nên kết luận một hàm là toàn ánh chỉ vì nó có thể tạo ra nhiều giá trị; phải xét toàn bộ miền đích đã khai báo. Ví dụ, hàm \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) với \(f(n)=n+1\) là song ánh, còn hàm \(g:\mathbb{Z}\rightarrow\mathbb{Z}\) với \(g(n)=n^2\) không đơn ánh và không toàn ánh.

### Phép toán là hàm có miền và miền đích được chọn phù hợp

Phép toán hai ngôi \(*:A\times A\rightarrow A\) là một trường hợp cụ thể của hàm. Phép cộng số nguyên là hàm \(+ : \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\). Phép lấy phần tử đầu của một cặp có thể là hàm \(first:A\times B\rightarrow A\).

Một hàm cũng có thể biến đổi cả cấu trúc dữ liệu. Ví dụ, hàm sắp xếp nhận một danh sách số và trả về một danh sách có cùng phần tử theo thứ tự tăng dần. Nếu miền xác định và miền đích đều là tập các danh sách hợp lệ, đây là một phép biến đổi trên miền danh sách.

### Hợp thành và hàm đồng nhất

Nếu \(f:A\rightarrow B\) và \(g:B\rightarrow C\), ta có thể hợp thành hai hàm:

\[
(g\circ f):A\rightarrow C,\qquad (g\circ f)(a)=g(f(a)).
\]

Hàm đồng nhất trên \(A\) là \(id_A:A\rightarrow A\) với \(id_A(a)=a\). Nó giữ nguyên mọi phần tử và đóng vai trò phần tử đơn vị của phép hợp thành hàm khi kiểu miền phù hợp:

\[
f\circ id_A=f,\qquad id_B\circ f=f.
\]

Hợp thành giúp mô tả một quy trình nhiều bước bằng các phép biến đổi nhỏ. Nó cũng cho phép phân tích từng bước để chứng minh tính đúng đắn của toàn bộ quy trình.

## 5. Mô hình trạng thái và quy tắc chuyển trạng thái

Trong khoa học máy tính, một hệ thống thường được mô tả bằng **không gian trạng thái** \(S\). Mỗi phần tử \(s\in S\) biểu diễn một trạng thái hợp lệ của hệ thống.

Nếu mỗi trạng thái hiện tại xác định duy nhất trạng thái tiếp theo, ta có thể mô hình hóa bước chuyển bằng hàm:

\[
T:S\rightarrow S.
\]

Nếu từ một trạng thái có nhiều bước tiếp theo hợp lệ, mô hình phù hợp hơn là quan hệ chuyển trạng thái:

\[
\rightarrow\ \subseteq S\times S.
\]

Ký hiệu \(s\rightarrow s'\) nghĩa là hệ thống có thể chuyển từ \(s\) sang \(s'\). Đây là cách mô tả tự nhiên cho hệ thống có nhiều lựa chọn, lịch thực thi hoặc hành vi không tất định.

### Ví dụ: lập lịch các công việc phụ thuộc nhau

Giả sử có bốn công việc \(V=\{A,B,C,D\}\) và các phụ thuộc:

\[
E=\{(A,B),(A,C),(B,D),(C,D)\}.
\]

Quy ước \((u,v)\in E\) nghĩa là \(v\) cần \(u\) hoàn thành trước. Khi đó `A` phải hoàn thành trước `B` và `C`; `D` cần cả `B` lẫn `C` hoàn thành. Ta mô hình hóa trạng thái bằng tập \(C\subseteq V\), trong đó \(C\) chứa các công việc đã hoàn thành.

Quan hệ chuyển trạng thái được định nghĩa:

\[
C\rightarrow C\cup\{v\}
\]

nếu \(v\notin C\) và mọi công việc tiên quyết trực tiếp của \(v\) đều thuộc \(C\). Chẳng hạn, từ trạng thái rỗng \(\varnothing\), chỉ có thể hoàn thành `A`. Sau khi `A` hoàn thành, có thể chọn `B` hoặc `C`. `D` chỉ trở nên hợp lệ sau khi cả `B` và `C` hoàn thành.

Một đoạn mã minh họa cách sinh các bước hợp lệ:

```python
dependencies = {
    "A": set(),
    "B": {"A"},
    "C": {"A"},
    "D": {"B", "C"},
}

completed = set()

while len(completed) < len(dependencies):
    ready = sorted(
        task
        for task, prerequisites in dependencies.items()
        if task not in completed and prerequisites <= completed
    )

    if not ready:
        raise ValueError("Không còn công việc hợp lệ; có thể tồn tại chu trình")

    next_task = ready[0]  # Chính sách chọn để kết quả chạy có tính xác định
    completed.add(next_task)
    print(next_task)
```

Ở đây, `dependencies` biểu diễn quan hệ phụ thuộc, `completed` là trạng thái hiện tại và điều kiện `prerequisites <= completed` kiểm tra các tiền đề. Việc chọn phần tử đầu tiên sau khi sắp xếp là một chính sách xác định để minh họa; mô hình quan hệ chuyển trạng thái cho phép cả `B` và `C` được chọn sau `A`.

Ta có thể phát biểu một **bất biến** của mô hình: một công việc chỉ nằm trong \(C\) sau khi mọi công việc tiên quyết trực tiếp của nó đã nằm trong \(C\). Để chứng minh bất biến, kiểm tra trạng thái ban đầu và chứng minh mỗi bước chuyển bảo toàn điều kiện. Nếu đồ thị phụ thuộc không có chu trình, luôn tồn tại ít nhất một công việc chưa hoàn thành mà mọi tiền đề của nó đã hoàn thành; vì vậy có thể tiếp tục cho đến khi mọi công việc hoàn tất.

Ví dụ này cho thấy một vấn đề thực tế được mô tả bằng nhiều thành phần toán học: tập đối tượng là các công việc, đồ thị tạo cấu trúc, cạnh là quan hệ phụ thuộc, tập công việc đã xong là trạng thái và quan hệ chuyển trạng thái mô tả quy trình thực thi.

## 6. Từ bài toán thực tế đến mô hình toán

Khi xây dựng mô hình, có thể đi theo trình tự sau:

1. **Xác định câu hỏi cần trả lời.** Nêu rõ cần kiểm tra điều kiện, tìm đường đi, phân loại đối tượng hay mô tả sự thay đổi.
2. **Chọn đối tượng và miền.** Xác định biến đại diện cho đối tượng nào, kiểu giá trị nào được phép và phạm vi của chúng.
3. **Khai báo cấu trúc.** Chọn tập hợp, dãy, cây, đồ thị, thứ tự hoặc cấu trúc đại số phù hợp với cách dữ liệu được tổ chức.
4. **Định nghĩa quan hệ.** Viết rõ một cặp thuộc quan hệ khi nào; kiểm tra các tính chất cần thiết như đối xứng, bắc cầu hoặc phản đối xứng.
5. **Định nghĩa hàm và phép biến đổi.** Ghi miền xác định, miền đích, điều kiện hợp lệ và ý nghĩa của kết quả.
6. **Nêu tiên đề và ràng buộc.** Phân biệt điều được giả định với điều cần chứng minh. Ví dụ, “đồ thị không có chu trình” là giả định đầu vào nếu hệ thống yêu cầu người dùng cung cấp đồ thị DAG; nó là kết luận cần chứng minh nếu thuật toán có nhiệm vụ kiểm tra điều đó.
7. **Kiểm tra mô hình.** Thử các trường hợp biên, trường hợp rỗng, dữ liệu lặp, giá trị không hợp lệ và phản ví dụ có thể làm sai giả định.

Mô hình tốt phải đủ chính xác để suy luận và đủ đơn giản để giải quyết câu hỏi. Nếu bỏ một thuộc tính không ảnh hưởng đến câu hỏi, mô hình thường dễ hiểu hơn. Nếu bỏ một ràng buộc quyết định kết quả, mô hình có thể đưa ra kết luận sai.

## 7. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách phân biệt |
|---|---|
| Đồng nhất đối tượng với cấu trúc | Tập phần tử cho biết ta có gì; quan hệ và phép toán cho biết các phần tử được tổ chức, kết hợp ra sao. |
| Xem mọi quan hệ là hàm | Một quan hệ có thể ghép một phần tử với nhiều phần tử hoặc không ghép với phần tử nào; hàm toàn phần phải gán đúng một đầu ra cho mỗi đầu vào. |
| Nhầm miền đích với tập ảnh | Miền đích được khai báo trước; tập ảnh chỉ gồm các giá trị hàm thực sự tạo ra. |
| Cho rằng cạnh trực tiếp luôn bắc cầu | Một cạnh \((u,v)\) và cạnh \((v,w)\) không bắt buộc kéo theo cạnh trực tiếp \((u,w)\). Quan hệ đạt tới mới xét các đường đi nối tiếp. |
| Bỏ qua điều kiện xác định | Phép chia cho không, truy cập khóa không tồn tại hoặc chuyển trạng thái không hợp lệ cần được mô tả rõ. |
| Dùng ví dụ thay cho chứng minh | Ví dụ giúp kiểm tra và giải thích; một vài trường hợp đúng không chứng minh mệnh đề đúng với mọi phần tử trong miền. |

## 8. Tự kiểm tra

**Câu 1.** Cho \(A=\{1,2,3\}\) và quan hệ \(R=\{(1,1),(2,2),(3,3),(1,2),(2,1)\}\). Quan hệ này có phản xạ không? Có đối xứng không? Có bắc cầu không?

**Gợi ý:** Quan hệ có đủ ba cặp `(a,a)` nên phản xạ. Cặp `(1,2)` đi cùng `(2,1)` nên phần liên quan đến hai phần tử này đối xứng; các cặp còn lại cũng không tạo vi phạm, do đó quan hệ đối xứng. Tuy nhiên, từ `(2,1)` và `(1,2)` cần có `(2,2)`, và cặp đó đã có; kiểm tra các tổ hợp còn lại cũng cho thấy quan hệ bắc cầu. Vì vậy đây là quan hệ tương đương.

**Câu 2.** Với \(f:\mathbb{Z}\rightarrow\mathbb{Z}\), \(f(n)=2n\), hàm có đơn ánh không? Có toàn ánh không?

**Gợi ý:** Nếu \(2n_1=2n_2\) thì \(n_1=n_2\), nên hàm đơn ánh. Hàm không toàn ánh trên \(\mathbb{Z}\) vì không có số nguyên lẻ nào là ảnh của một số nguyên.

**Câu 3.** Trong đồ thị phụ thuộc, nếu có cạnh \((A,B)\) và \((B,C)\), có bắt buộc phải có cạnh \((A,C)\) không?

**Gợi ý:** Không. Hai cạnh cho biết có đường phụ thuộc từ `A` qua `B` đến `C`; chúng không tự tạo cạnh trực tiếp. Quan hệ đạt tới có thể ghi nhận rằng `C` phụ thuộc gián tiếp vào `A`.

**Câu 4.** Khi nào nên mô tả bước chuyển của hệ thống bằng hàm, khi nào nên dùng quan hệ?

**Gợi ý:** Dùng hàm khi mỗi trạng thái có đúng một trạng thái kế tiếp theo quy tắc đang xét. Dùng quan hệ khi một trạng thái có thể có nhiều lựa chọn chuyển tiếp hoặc không có bước chuyển hợp lệ.

## 9. Kết nối với các chủ đề tiếp theo

Đối tượng và miền giá trị dựa trên ngôn ngữ tập hợp. Vị từ và tiên đề liên kết mô hình với logic mệnh đề và logic vị từ. Quan hệ tương đương, thứ tự và đồ thị tạo nền tảng cho nhiều bài toán toán rời rạc. Hàm và phép hợp thành giúp mô tả thuật toán như chuỗi biến đổi. Bất biến trạng thái là công cụ để chứng minh tính đúng đắn; hàm mô tả số bước hoặc lượng tài nguyên theo kích thước đầu vào là nền tảng để phân tích tăng trưởng thuật toán.

Khi đọc hoặc thiết kế một thuật toán, hãy thử xác định: dữ liệu thuộc miền nào, cấu trúc nào đang tổ chức dữ liệu, quan hệ nào biểu diễn ràng buộc và phép biến đổi nào tạo ra trạng thái tiếp theo. Trả lời được bốn câu hỏi đó sẽ giúp chuyển từ mô tả tự nhiên sang mô hình toán có thể kiểm tra và chứng minh.
