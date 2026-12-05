# Lộ trình từ đọc ký hiệu đến chứng minh và xây dựng mô hình

Toán học trong khoa học máy tính giúp ta mô tả chính xác dữ liệu, quan hệ giữa các đối tượng, hành vi của thuật toán và lý do một chương trình hoạt động đúng. Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, bạn sẽ đi từ việc đọc một biểu thức đơn giản đến lập luận về tính đúng đắn, phân tích tốc độ tăng trưởng và mô hình hóa vấn đề bằng cấu trúc toán học.

Bài này là bản đồ học tập cho chương **Bản đồ nền tảng toán**. Các chủ đề logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc được sắp theo thứ tự phụ thuộc: hiểu ngôn ngữ trước, nhận diện cấu trúc tiếp theo, rồi mới dùng chúng để chứng minh và mô hình hóa.

Sau khi hoàn thành lộ trình, bạn cần có thể:

- Đọc ký hiệu và xác định rõ biến, miền giá trị, điều kiện và kết luận của một mệnh đề.
- Chuyển mô tả bằng lời thành tập hợp, quan hệ, hàm hoặc cấu trúc rời rạc phù hợp.
- Chọn cách chứng minh, xây dựng phản ví dụ và dùng quy nạp cho các mệnh đề phù hợp.
- Mô tả đầu vào, đầu ra, ràng buộc của một bài toán và lập luận về tính đúng đắn của lời giải.
- Giải thích tốc độ tăng trưởng của thuật toán bằng ký hiệu tiệm cận ở mức phù hợp với mô hình tính toán.

## Toàn cảnh lộ trình

```mermaid
flowchart TD
    A[Đọc ký hiệu và mệnh đề] --> B[Nhận diện tập hợp, quan hệ, hàm]
    B --> C[Chọn phương pháp chứng minh]
    C --> D[Quy nạp và lập luận về cấu trúc]
    D --> E[Mô hình hóa bài toán máy tính]
    E --> F[Kiểm tra tính đúng đắn và độ tăng trưởng]
    F --> G[Diễn giải kết quả và xem lại giả định]
```

Các bước này bổ trợ lẫn nhau. Chẳng hạn, muốn chứng minh một thuật toán xử lý mọi phần tử trong một tập dữ liệu, trước hết phải hiểu tập dữ liệu và điều kiện đầu vào; muốn chứng minh vòng lặp luôn đúng, ta cần diễn đạt trạng thái bằng một mệnh đề; muốn phân tích chi phí, ta phải xác định kích thước đầu vào và phép toán đang được tính.

## 1. Đọc ngôn ngữ toán học trước khi tính toán

Một biểu thức toán học là một câu mô tả có quy tắc. Khi gặp biểu thức, đừng vội tính. Hãy xác định bốn yếu tố: đối tượng được nói đến, miền mà đối tượng thuộc về, điều kiện cần thỏa mãn và điều được khẳng định.

### Những ký hiệu cần nhận ra

| Ký hiệu | Cách đọc | Ý nghĩa thường gặp |
|---|---|---|
| `x ∈ A` | x thuộc A | x là một phần tử của tập A |
| `A ⊆ B` | A là tập con của B | Mọi phần tử của A cũng thuộc B |
| `A ∪ B` | A hợp B | Phần tử thuộc A hoặc B hoặc cả hai |
| `A ∩ B` | A giao B | Phần tử đồng thời thuộc A và B |
| `∅` | tập rỗng | Tập không có phần tử |
| `A × B` | tích Descartes | Tập các cặp có thứ tự `(a, b)` |
| `∀x` | với mọi x | Mệnh đề phải đúng cho tất cả đối tượng trong miền xét |
| `∃x` | tồn tại x | Có ít nhất một đối tượng làm mệnh đề đúng |
| `P ⇒ Q` | P kéo theo Q | Nếu P đúng thì Q phải đúng |
| `P ⇔ Q` | P khi và chỉ khi Q | P và Q kéo theo nhau |
| `f : A → B` | f từ A đến B | Hàm nhận đầu vào trong A và cho đầu ra trong B |
| `|A|` | lực lượng của A | Số phần tử của A khi A hữu hạn |

Miền giá trị rất quan trọng. Câu `∀n, n + 1 > n` chỉ rõ nghĩa khi biết `n` thuộc miền nào và phép so sánh được hiểu ra sao. Trong các ví dụ cơ bản, ta thường ghi rõ `∀n ∈ ℤ` hoặc `∀n ∈ ℕ` để tránh mơ hồ.

### Phân biệt điều kiện và kết luận

Xét mệnh đề:

\[
\forall n \in \mathbb{Z},\quad n \text{ chẵn} \Rightarrow n^2 \text{ chẵn}.
\]

Điều kiện là “n chẵn”; kết luận là “n bình phương chẵn”. Mệnh đề không khẳng định chiều ngược lại chỉ bằng ký hiệu `⇒`. Nếu muốn khẳng định hai điều tương đương, phải chứng minh cả hai chiều và dùng `⇔`.

Lượng từ cũng không thể đổi chỗ tùy ý. Hai câu sau có nghĩa khác nhau:

- `∀x ∈ A, ∃y ∈ B: R(x,y)`: với mỗi x, có thể chọn một y phù hợp; y được phép khác nhau theo x.
- `∃y ∈ B, ∀x ∈ A: R(x,y)`: có một y được chọn trước và dùng chung, phù hợp với mọi x.

Khi đọc một định nghĩa hoặc đề bài, hãy khoanh miền của từng biến, gạch chân lượng từ và viết lại câu bằng lời của mình. Đây là cách phát hiện sớm lỗi do hiểu sai phạm vi của mệnh đề.

## 2. Nhận diện cấu trúc toán học của vấn đề

Sau khi hiểu câu chữ, hãy hỏi vấn đề đang nói về những đối tượng nào và mối liên hệ giữa chúng ra sao. Những cấu trúc cơ bản thường gặp gồm tập hợp, quan hệ, hàm, dãy và đồ thị.

### Tập hợp: xác định những gì đang được xét

Tập hợp gom các đối tượng có cùng vai trò trong mô hình. Ví dụ, trong hệ thống bán hàng, có thể định nghĩa:

\[
U = \{\text{các người dùng}\},\qquad O = \{\text{các đơn hàng}\}.
\]

Các phép hợp, giao, hiệu và phần bù giúp diễn tả việc lọc hoặc phân nhóm dữ liệu. Nếu `A` là tập người dùng đã đăng nhập và `B` là tập người dùng có đơn hàng, thì `A ∩ B` là nhóm người dùng thỏa mãn đồng thời hai điều kiện.

### Quan hệ: mô tả cách các đối tượng liên kết

Quan hệ từ A đến B là một tập con của tích Descartes `A × B`. Nếu `R ⊆ A × B`, cặp `(a,b) ∈ R` có nghĩa là a có quan hệ R với b.

Ví dụ, quan hệ `places ⊆ U × O` biểu diễn người dùng đặt đơn hàng. Một người dùng có thể liên quan đến nhiều đơn hàng; một đơn hàng trong mô hình có thể được liên kết với một người dùng. Các thuộc tính như phản xạ, đối xứng, phản xứng và bắc cầu giúp phân loại quan hệ. Quan hệ tương đương chia một tập thành các lớp tương đương; quan hệ thứ tự giúp biểu diễn thứ tự hoặc phụ thuộc.

### Hàm: mô tả phép gán đầu ra cho đầu vào

Hàm `f : A → B` gán cho mỗi phần tử đầu vào trong A đúng một đầu ra thuộc B. Cần phân biệt:

- **Miền xác định (domain):** các đầu vào được phép đưa vào hàm.
- **Đối miền (codomain):** tập B được khai báo là nơi chứa đầu ra.
- **Tập giá trị (image/range):** những đầu ra thực sự xuất hiện, là tập con của B.

Hàm đơn ánh không gán cùng một đầu ra cho hai đầu vào khác nhau; hàm toàn ánh đạt tới mọi phần tử của đối miền; hàm song ánh vừa đơn ánh vừa toàn ánh. Những khái niệm này hữu ích khi kiểm tra ánh xạ giữa mã định danh, bản ghi, trạng thái hoặc miền dữ liệu.

### Dãy và đồ thị: biểu diễn thứ tự và cấu trúc kết nối

Dãy là một danh sách có thứ tự, thường dùng để mô tả dữ liệu theo vị trí hoặc theo bước thời gian. Đồ thị gồm tập đỉnh và tập cạnh, dùng để mô hình hóa mạng lưới, đường đi, phụ thuộc công việc hoặc liên kết giữa các thực thể. Đồ thị có hướng phù hợp khi quan hệ có chiều, chẳng hạn tác vụ A phải hoàn thành trước tác vụ B.

Một quy tắc thực hành hữu ích là chọn cấu trúc đơn giản nhất vẫn giữ được thông tin cần thiết. Nếu chỉ cần biết một phần tử có thuộc nhóm hay không, tập hợp có thể đủ. Nếu cần lưu ai liên kết với ai, dùng quan hệ hoặc đồ thị. Nếu mỗi đầu vào phải cho một kết quả xác định, mô hình bằng hàm.

## 3. Chuyển mệnh đề thành một chứng minh

Chứng minh là chuỗi lập luận cho thấy kết luận bắt buộc đúng khi các giả thiết đúng. Một ví dụ cụ thể hoặc một kết quả chạy thử có thể giúp ta hình thành phỏng đoán, nhưng tự nó không chứng minh một mệnh đề đúng với mọi đầu vào.

Trước khi viết chứng minh, hãy làm rõ:

1. **Giả thiết:** điều gì được phép sử dụng?
2. **Kết luận:** chính xác cần chứng minh điều gì?
3. **Miền xét:** biến chạy trên tập nào?
4. **Định nghĩa liên quan:** có thể khai triển khái niệm nào thành điều kiện cụ thể?

### Các phương pháp thường dùng

- **Chứng minh trực tiếp:** bắt đầu từ giả thiết, dùng định nghĩa và các kết quả đã biết để suy ra kết luận.
- **Chứng minh phản đảo (contrapositive):** để chứng minh `P ⇒ Q`, chứng minh mệnh đề tương đương `¬Q ⇒ ¬P`.
- **Chứng minh phản chứng:** giả sử kết luận sai rồi suy ra mâu thuẫn với giả thiết hoặc một kết quả đã biết.
- **Chia trường hợp:** phân hoạch miền xét thành các trường hợp bao phủ toàn bộ khả năng, rồi chứng minh từng trường hợp.
- **Chứng minh hai chiều:** để chứng minh `P ⇔ Q`, chứng minh riêng `P ⇒ Q` và `Q ⇒ P`.
- **Phản ví dụ:** để bác bỏ mệnh đề dạng “mọi x đều thỏa mãn P(x)”, chỉ cần tìm một x trong miền xét khiến P(x) sai.

Ví dụ, để bác bỏ câu “mọi số nguyên tố đều là số lẻ”, số 2 là phản ví dụ: 2 là số nguyên tố nhưng không lẻ. Một phản ví dụ hợp lệ phải thỏa mãn miền xét và giả thiết của chính mệnh đề đang kiểm tra.

Đừng bỏ qua việc kiểm tra lượng từ. Với mệnh đề “tồn tại x”, một đối tượng thỏa mãn là đủ để chứng minh. Với mệnh đề “với mọi x”, phải có lập luận áp dụng được cho toàn bộ miền xét; thử một vài giá trị không thay thế được chứng minh.

## 4. Dùng quy nạp để chứng minh mệnh đề theo số nguyên

Quy nạp toán học phù hợp với mệnh đề được đánh chỉ số, thường là mệnh đề cần chứng minh đúng với mọi số nguyên từ một điểm bắt đầu. Ý tưởng là xác nhận điểm đầu tiên và chứng minh tính đúng được truyền từ một bước sang bước kế tiếp.

Với mệnh đề `P(n)`, quy nạp cơ bản có hai phần:

1. **Cơ sở quy nạp:** chứng minh `P(n₀)` đúng tại giá trị bắt đầu.
2. **Bước quy nạp:** giả sử `P(k)` đúng với một k tùy ý trong miền thích hợp, rồi dùng giả thiết đó để chứng minh `P(k+1)`.

Khi cả hai phần đúng, ta kết luận `P(n)` đúng với mọi `n ≥ n₀` trong miền số nguyên đang xét. Giả thiết quy nạp chỉ được dùng cho bước suy luận; không được coi điều cần chứng minh ở `k+1` là đúng sẵn.

### Ví dụ: tổng các số nguyên dương đầu tiên

Ta muốn chứng minh:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2},\qquad n \geq 1.
\]

Đặt `P(n)` là đẳng thức trên.

**Cơ sở:** với `n = 1`, vế trái bằng 1 và vế phải bằng `1(1+1)/2 = 1`. Do đó `P(1)` đúng.

**Bước quy nạp:** giả sử `P(k)` đúng, tức là:

\[
1 + 2 + \cdots + k = \frac{k(k+1)}{2}.
\]

Khi thêm số `k+1` vào tổng, ta có:

\[
\begin{aligned}
1 + 2 + \cdots + k + (k+1)
&= \frac{k(k+1)}{2} + (k+1) \\
&= \frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

Đây chính là công thức cần có ở `n = k+1`, nên `P(k+1)` đúng. Theo nguyên lý quy nạp, công thức đúng với mọi `n ≥ 1`.

Quy nạp mạnh là biến thể cho phép giả sử tất cả mệnh đề trước bước k đều đúng để chứng minh bước tiếp theo. Quy nạp cấu trúc áp dụng cho đối tượng được xây dựng đệ quy, chẳng hạn cây cú pháp hoặc cây nhị phân. Khi học một dạng quy nạp, hãy xác định rõ cấu trúc được xây dựng và các trường hợp cơ sở của nó.

## 5. Từ cấu trúc toán học đến mô hình bài toán máy tính

Mô hình toán học là bản mô tả có chọn lọc: giữ lại những đặc điểm ảnh hưởng đến câu hỏi cần giải và tạm bỏ qua chi tiết không liên quan. Một mô hình tốt phải nêu rõ giả định; nếu giả định thay đổi, kết luận có thể thay đổi theo.

Có thể xây dựng mô hình theo trình tự sau:

1. **Xác định câu hỏi:** cần quyết định, tính toán, tìm kiếm hay kiểm tra điều gì?
2. **Xác định đối tượng:** dữ liệu gồm những loại phần tử nào? Dùng tập hợp để nêu miền dữ liệu.
3. **Xác định liên kết và phép biến đổi:** dùng quan hệ để mô tả kết nối, dùng hàm để mô tả ánh xạ hoặc kết quả.
4. **Nêu ràng buộc:** điều kiện hợp lệ của đầu vào, giới hạn kích thước, tính duy nhất hoặc thứ tự cần giữ.
5. **Định nghĩa đầu vào và đầu ra:** viết rõ thuật toán nhận gì và phải trả về gì.
6. **Chọn cách giải và lập luận:** mô tả thuật toán, chứng minh nó đáp ứng đặc tả, rồi phân tích chi phí theo kích thước đầu vào.

Ví dụ với bài toán tính tổng `1 + 2 + ... + n`, mô hình có thể được mô tả bằng đầu vào là số nguyên `n ≥ 1`, đầu ra là hàm:

\[
S(n) = \sum_{i=1}^{n} i.
\]

Ta có thể cài đặt bằng vòng lặp:

```text
sum = 0
for i = 1 to n:
    sum = sum + i
return sum
```

Để lập luận vòng lặp đúng, dùng bất biến: sau khi xử lý xong `k` phần tử đầu tiên, `sum = 1 + 2 + ... + k`. Ban đầu `k = 0`, tổng rỗng bằng 0 nên bất biến đúng. Mỗi vòng lặp cộng thêm `k+1`, vì vậy bất biến tiếp tục đúng cho bước kế tiếp. Khi vòng lặp kết thúc ở `k = n`, giá trị trả về là tổng cần tìm.

Vòng lặp thực hiện số phép cộng tỷ lệ với n, nên thời gian tăng tuyến tính `O(n)` trong mô hình đếm phép cộng có chi phí hằng số. Từ công thức đã chứng minh, ta cũng có thể tính `n(n+1)/2` với số phép toán số học cố định, thường được mô tả là `O(1)` trong mô hình số nguyên có độ rộng cố định. Với số nguyên có độ dài bit tùy ý, chi phí phép nhân và kích thước kết quả cũng tăng theo n; khi đó cần nêu mô hình chi phí chi tiết hơn. Ký hiệu tiệm cận luôn gắn với cách đo đầu vào và giả định về phép toán.

Ví dụ này cho thấy ba câu hỏi cần được trả lời riêng nhưng có liên hệ: thuật toán có trả lời đúng không, vì sao nó đúng, và tài nguyên cần dùng tăng như thế nào khi đầu vào lớn lên.

## 6. Một chu trình học cho từng chủ đề

Với mỗi khái niệm mới, hãy thực hiện cùng một chu trình để biến việc đọc định nghĩa thành năng lực sử dụng:

| Bước | Việc cần làm | Dấu hiệu đã hiểu |
|---|---|---|
| Đọc | Viết lại định nghĩa bằng lời và xác định miền xét | Không nhầm biến, lượng từ hoặc điều kiện |
| Nhận diện | Tạo ví dụ và trường hợp không thỏa mãn | Phân biệt được ví dụ hợp lệ và phản ví dụ |
| Biểu diễn | Chuyển một tình huống nhỏ thành ký hiệu hoặc cấu trúc | Chọn đúng tập hợp, quan hệ hay hàm |
| Lập luận | Viết các bước suy ra kết luận | Mỗi bước có căn cứ từ giả thiết, định nghĩa hoặc kết quả trước |
| Ứng dụng | Gắn mô hình với dữ liệu hoặc thuật toán | Nêu được giả định, tính đúng đắn và đại lượng chi phí |

Một lịch học tham khảo có thể chia thành năm chặng:

- **Chặng 1 – Ngôn ngữ:** logic mệnh đề, vị từ, lượng từ, tập hợp và cách đọc ký hiệu.
- **Chặng 2 – Cấu trúc:** phép toán tập hợp, tích Descartes, quan hệ, hàm, dãy và đồ thị.
- **Chặng 3 – Chứng minh:** chứng minh trực tiếp, phản đảo, phản chứng, chia trường hợp và phản ví dụ.
- **Chặng 4 – Quy nạp:** quy nạp cơ bản, quy nạp mạnh, quy nạp cấu trúc và bất biến vòng lặp.
- **Chặng 5 – Mô hình hóa:** biểu diễn bài toán, chứng minh tính đúng đắn, đếm và phân tích tăng trưởng thuật toán.

Không cần học thuộc ký hiệu một cách tách rời. Hãy luôn gắn mỗi ký hiệu với một câu hỏi thực tế: tập nào đang được xét, quan hệ nào cần giữ, hàm nào biến đầu vào thành đầu ra, và điều kiện nào bảo đảm kết quả đúng.

## 7. Tự kiểm tra trước khi chuyển sang chủ đề tiếp theo

Bạn đã sẵn sàng khi có thể tự trả lời các câu hỏi sau mà không dựa vào việc đoán ký hiệu:

1. Trong `∀x ∈ A, ∃y ∈ B: R(x,y)`, biến nào được chọn phụ thuộc vào biến nào? Câu này khác gì với `∃y ∈ B, ∀x ∈ A: R(x,y)`?
2. Nếu cần mô tả các cặp người dùng và đơn hàng có liên kết với nhau, vì sao một quan hệ `R ⊆ U × O` phù hợp?
3. Để chứng minh `P ⇔ Q`, cần hoàn thành những chiều suy luận nào?
4. Vì sao một ví dụ đúng không đủ chứng minh mệnh đề có lượng từ “với mọi”, trong khi một phản ví dụ lại đủ bác bỏ nó?
5. Hai phần bắt buộc của chứng minh quy nạp là gì, và giả thiết quy nạp được dùng ở đâu?
6. Khi phân tích một thuật toán là `O(n)`, cần biết n biểu diễn đại lượng nào và đang giả định chi phí phép toán ra sao?

**Bài tập tổng hợp:** Một hệ thống có tập tác vụ `T` và quan hệ phụ thuộc `D ⊆ T × T`, trong đó `(a,b) ∈ D` nghĩa là b chỉ được bắt đầu sau khi a hoàn thành. Hãy mô tả bằng lời ý nghĩa của một đường đi trong đồ thị phụ thuộc; nêu điều kiện để lịch thực hiện không có vòng phụ thuộc; sau đó đề xuất cách biểu diễn và một thuật toán kiểm tra thứ tự thực hiện hợp lệ. Khi giải, hãy ghi rõ tập đỉnh, cạnh có hướng, đầu vào, đầu ra và giả định về dữ liệu.

Nếu chưa trả lời được một câu hỏi, hãy quay lại đúng lớp kiến thức mà câu hỏi đó cần: ký hiệu và lượng từ, cấu trúc dữ liệu toán học, phương pháp chứng minh, quy nạp hoặc mô hình thuật toán. Tiến bộ quan trọng nhất là giải thích được vì sao một mô hình và một lập luận phù hợp, chứ không chỉ ghi nhớ tên công thức.
