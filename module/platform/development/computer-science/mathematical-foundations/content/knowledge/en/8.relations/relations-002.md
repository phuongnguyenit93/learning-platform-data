# Quan hệ nhiều ngôi và mô hình dữ liệu

Câu “sinh viên S1 học học phần Logic” mô tả một liên hệ giữa hai đối tượng. Nhưng nếu một sinh viên có thể học lại cùng học phần ở nhiều học kỳ, ta còn cần biết liên hệ đó xảy ra trong học kỳ nào.

Một quan hệ ba ngôi có thể biểu diễn:

$$
Enrolled(student,course,term).
$$

Thêm điểm số, lần thi hoặc vai trò sẽ tạo các quan hệ có nhiều vị trí hơn. Quan hệ nhiều ngôi cho phép mô hình hóa một sự kiện hay sự thật có nhiều thành phần cùng tham gia, đồng thời giữ đúng ngữ cảnh gắn chúng với nhau.

## 1. Từ tích Descartes đến quan hệ n ngôi

Cho các miền đối tượng:

$$
D_1,D_2,\ldots,D_n,
$$

với $n\ge1$.

Tích Descartes là tập mọi bộ có thứ tự:

$$
D_1\times\cdots\times D_n
=
\{(x_1,\ldots,x_n)\mid x_i\in D_i\text{ với mọi }i\}.
$$

Một quan hệ $n$ ngôi trên các miền đó là một tập con:

$$
R\subseteq D_1\times\cdots\times D_n.
$$

Mỗi bộ thuộc $R$ biểu diễn một tổ hợp đối tượng có quan hệ với nhau theo ý nghĩa đã chọn.

Ký hiệu vị từ:

$$
R(x_1,\ldots,x_n)
$$

được hiểu là:

$$
(x_1,\ldots,x_n)\in R.
$$

Nếu mọi vị trí cùng lấy giá trị từ một miền $D$, có thể viết $R\subseteq D^n$. Nhưng các vị trí không bắt buộc có cùng miền.

### 1.1. Số ngôi và số bộ là hai đại lượng khác nhau

- **Số ngôi**, hay bậc của quan hệ, là số vị trí trong mỗi bộ.
- **Số phần tử** $|R|$ là số bộ thuộc quan hệ.

Một quan hệ ba ngôi có thể có 0, 1 hoặc hàng triệu bộ. Không có bản ghi nào không làm quan hệ ba ngôi trở thành quan hệ không ngôi; cấu trúc các vị trí vẫn được xác định.

### 1.2. Các trường hợp quen thuộc

| Số ngôi | Ví dụ | Miền tích |
|---:|---|---|
| 1 | Tài khoản đang hoạt động | $Users$ |
| 2 | Người dùng thuộc nhóm | $Users\times Groups$ |
| 3 | Sinh viên đăng ký học phần trong học kỳ | $Students\times Courses\times Terms$ |
| 4 | Sinh viên có điểm học phần trong học kỳ | $Students\times Courses\times Terms\times Grades$ |

Quan hệ một ngôi có thể xem là một tập các đối tượng có cùng tính chất. Quan hệ nhiều ngôi mở rộng ý tưởng đó sang các bộ đối tượng.

## 2. Thứ tự vị trí và vai trò không thể bỏ qua

Một bộ có thứ tự được xác định theo từng vị trí:

$$
(x_1,\ldots,x_n)=(y_1,\ldots,y_n)
$$

khi và chỉ khi $x_i=y_i$ với mọi $i$.

Ví dụ:

$$
(S1,Logic,H1)
$$

nói rằng sinh viên S1 đăng ký học phần Logic trong học kỳ H1.

Đổi thành:

$$
(Logic,S1,H1)
$$

không còn đúng thứ tự vai trò của quan hệ đã định nghĩa, và còn có thể vi phạm miền của các vị trí.

Ngay cả khi hai vị trí cùng miền, vai trò vẫn quan trọng. Với:

$$
Transfers(sender,receiver,amount),
$$

người gửi và người nhận đều thuộc tập người dùng, nhưng đổi hai vị trí sẽ đổi hướng giao dịch.

Khi mô hình hóa, nên ghi cho từng vị trí:

1. Tên vai trò.
2. Miền giá trị.
3. Ý nghĩa của một bộ thuộc quan hệ.

Điều này giúp tránh việc một bảng dữ liệu nhìn đúng kiểu nhưng bị hiểu sai ngữ nghĩa.

## 3. Ví dụ xuyên suốt: đăng ký học theo học kỳ

Cho các tập:

$$
S=\{S1,S2\},
$$

$$
C=\{Logic,Sets\},
$$

$$
T=\{H1,H2\}.
$$

Quan hệ đăng ký học:

$$
E\subseteq S\times C\times T
$$

gồm:

$$
\begin{aligned}
E=\{& (S1,Logic,H1),\\
& (S1,Sets,H2),\\
& (S2,Logic,H2),\\
& (S2,Sets,H1)\}.
\end{aligned}
$$

Có thể trình bày bằng bảng:

| student | course | term |
|---|---|---|
| S1 | Logic | H1 |
| S1 | Sets | H2 |
| S2 | Logic | H2 |
| S2 | Sets | H1 |

Quan hệ có ba ngôi và bốn phần tử.

Tích $S\times C\times T$ có:

$$
2\cdot2\cdot2=8
$$

bộ có thể tạo. Chỉ bốn bộ được chọn thuộc $E$. Một quan hệ không cần chứa mọi tổ hợp mà tích Descartes cho phép.

### Một sự thật gắn với cả bộ

Bộ $(S1,Logic,H1)$ không chỉ nói rằng S1 có liên hệ riêng với Logic và có liên hệ riêng với H1. Nó khẳng định ba đối tượng cùng tham gia một sự kiện đăng ký cụ thể.

Nếu bỏ học kỳ, ta không còn biết S1 học Logic trong H1 hay H2. Ngữ cảnh là một phần của ý nghĩa dữ liệu.

## 4. Quan hệ nhiều ngôi không mặc nhiên là hàm

Quan hệ $E$ ở trên cho phép một sinh viên xuất hiện trong nhiều bộ. Không có quy tắc mặc định rằng biết sinh viên thì phải xác định duy nhất học phần hoặc học kỳ.

Một hàm cần thêm điều kiện xác định đầu ra cho từng đầu vào. Với quan hệ tổng quát, chưa có vị trí nào tự động đóng vai trò đầu ra chỉ vì nó nằm cuối bộ.

Ví dụ, quan hệ điểm:

$$
G\subseteq S\times C\times T\times D,
$$

trong đó $D=\{0,1,\ldots,10\}$ là miền điểm nguyên trong ví dụ, có thể chứa:

| student | course | term | grade |
|---|---|---|---:|
| S1 | Logic | H1 | 8 |
| S1 | Sets | H2 | 7 |
| S2 | Logic | H2 | 9 |
| S2 | Sets | H1 | 6 |

Nếu quy định mỗi sinh viên có nhiều nhất một điểm cuối cùng cho một học phần trong một học kỳ, ta phải nêu:

$$
\begin{aligned}
\forall s,c,t,g_1,g_2:\quad
&\bigl(G(s,c,t,g_1)\land G(s,c,t,g_2)\bigr)\\
&\rightarrow g_1=g_2.
\end{aligned}
$$

Các biến được hiểu là chạy trên đúng miền tương ứng.

Điều kiện này là một dạng phụ thuộc hàm:

$$
(student,course,term)\rightarrow grade.
$$

Nó chỉ bảo đảm nhiều nhất một điểm, chưa bảo đảm mọi đăng ký đều đã có điểm. Sinh viên chưa hoàn thành học phần có thể chưa có bộ tương ứng trong $G$.

Nếu bài toán lưu nhiều lần thi, cần bổ sung vai trò `attempt` hoặc một cách phân biệt sự kiện thích hợp. Không nên áp dụng điều kiện duy nhất của điểm cuối cùng cho dữ liệu mà mỗi lần thi là một kết quả riêng.

## 5. Ràng buộc dữ liệu bằng logic vị từ

Định nghĩa $R\subseteq D_1\times\cdots\times D_n$ cho biết các miền, nhưng ý nghĩa nghiệp vụ thường cần thêm ràng buộc.

### 5.1. Ràng buộc miền

Mỗi điểm thuộc $D=\{0,1,\ldots,10\}$. Có thể mô tả bằng:

$$
G(s,c,t,g)\rightarrow 0\le g\le10,
$$

cùng giả thiết $g$ là số nguyên trong mô hình.

Miền kiểu dữ liệu quá rộng không tự bảo đảm miền nghiệp vụ. Chẳng hạn, một kiểu số nguyên trong chương trình vẫn có nhiều giá trị ngoài khoảng điểm cho phép.

### 5.2. Điểm phải gắn với một đăng ký tồn tại

$$
\forall s,c,t,g:\quad
G(s,c,t,g)\rightarrow E(s,c,t).
$$

Đây là ràng buộc tham chiếu từ kết quả đến đăng ký học.

Nó không khẳng định chiều ngược lại rằng mọi đăng ký đều có điểm.

### 5.3. Đăng ký đã hoàn thành phải có điểm

Nếu $Completed(s,c,t)$ nghĩa là đăng ký đã hoàn thành, có thể yêu cầu:

$$
Completed(s,c,t)
\rightarrow
\exists g\in D\;G(s,c,t,g).
$$

Kết hợp với ràng buộc nhiều nhất một điểm, ta có đúng một điểm cho mỗi đăng ký đã hoàn thành.

### 5.4. Khóa phải phù hợp đối tượng được nhận diện

Nếu mỗi bộ ba $(s,c,t)$ chỉ có một bản ghi đăng ký, bộ ba đó có thể làm khóa ghép của bảng `enrollments`.

Khóa chỉ gồm $(s,c)$ sẽ cấm một sinh viên xuất hiện với cùng học phần ở nhiều học kỳ. Điều này chỉ phù hợp nếu nghiệp vụ thật sự cấm học lại qua các học kỳ.

Chọn khóa là một quyết định về tính đồng nhất và tính duy nhất của sự kiện, không chỉ là chọn những cột dễ sử dụng.

## 6. Chọn và chiếu quan hệ

Hai thao tác cơ bản giúp liên hệ mô hình toán với truy vấn dữ liệu.

### 6.1. Chọn các bộ thỏa điều kiện

Lấy các đăng ký trong H1:

$$
E_{H1}=\{(s,c,t)\in E\mid t=H1\}.
$$

Kết quả là:

$$
\{(S1,Logic,H1),(S2,Sets,H1)\}.
$$

Ta lọc các bộ nhưng vẫn giữ ba vị trí. Trong đại số quan hệ, thao tác này thường được gọi là phép chọn.

### 6.2. Chiếu xuống một số vị trí

Bỏ học kỳ và chỉ giữ sinh viên, học phần:

$$
\pi_{1,2}(E)
=\{(s,c)\mid\exists t\in T:\ E(s,c,t)\}.
$$

Với dữ liệu ví dụ:

$$
\pi_{1,2}(E)
=\{(S1,Logic),(S1,Sets),(S2,Logic),(S2,Sets)\}.
$$

Phép chiếu làm giảm số ngôi và có thể làm mất thông tin.

Nếu hai bộ chỉ khác học kỳ, khi chiếu xuống cặp sinh viên, học phần, chúng cho cùng một bộ. Vì quan hệ toán học là tập, bộ trùng chỉ được giữ một lần.

### 6.3. Chiếu tương ứng với lượng từ tồn tại

Phát biểu:

$$
(s,c)\in\pi_{1,2}(E)
$$

có nghĩa “có ít nhất một học kỳ $t$ mà sinh viên $s$ đăng ký học phần $c$”.

Nó không cho biết học kỳ đó là gì và cũng không nói có đúng một học kỳ. Lượng từ tồn tại giữ thông tin có sự kiện, đồng thời bỏ thông tin nhân chứng cụ thể khỏi kết quả chiếu.

## 7. Vì sao ba quan hệ cặp có thể làm mất ngữ cảnh ba ngôi?

Từ $E$, xét ba phép chiếu:

$$
E_{SC}=\pi_{1,2}(E),
\qquad
E_{ST}=\pi_{1,3}(E),
\qquad
E_{CT}=\pi_{2,3}(E).
$$

Với dữ liệu đã cho:

- Mọi sinh viên đều có liên hệ với cả hai học phần.
- Mọi sinh viên đều có liên hệ với cả hai học kỳ.
- Mỗi học phần đều có liên hệ với cả hai học kỳ.

Do đó cả ba quan hệ cặp đều chứa đủ các tổ hợp của hai miền tương ứng.

### 7.1. Ghép các cặp có thể tạo một bộ không có thật

Giả sử thử khôi phục quan hệ bằng điều kiện:

$$
R'(s,c,t)
\leftrightarrow
E_{SC}(s,c)\land E_{ST}(s,t)\land E_{CT}(c,t).
$$

Xét bộ:

$$
(S1,Logic,H2).
$$

Ba cặp của nó đều xuất hiện:

- $(S1,Logic)$ xuất phát từ đăng ký H1.
- $(S1,H2)$ xuất phát từ đăng ký Sets.
- $(Logic,H2)$ xuất phát từ đăng ký của S2.

Nhưng chính bộ $(S1,Logic,H2)$ không thuộc $E$.

Các sự thật cặp được hỗ trợ bởi những sự kiện khác nhau. Khi ghép chúng, ta tạo một sự kiện ba ngôi chưa hề được ghi nhận.

### 7.2. Kết luận đúng phạm vi

Trong ví dụ, ghép các cặp sẽ tạo cả 8 bộ, trong khi quan hệ ban đầu chỉ có 4 bộ. Vì vậy không thể mặc nhiên thay một quan hệ ba ngôi bằng ba phép chiếu hai ngôi rồi kỳ vọng luôn khôi phục đúng.

Một phép tách dữ liệu muốn không mất thông tin phải có những điều kiện phù hợp. Chỉ biết từng cặp có liên hệ là chưa đủ để biết cả bộ nhiều ngôi cùng có liên hệ.

Điều này không có nghĩa mọi quan hệ nhiều ngôi đều không thể biểu diễn bằng các liên kết hai ngôi. Có thể đưa thêm một đối tượng sự kiện để giữ ngữ cảnh chung.

## 8. Dùng đối tượng sự kiện để giữ liên hệ nhiều ngôi

Giả sử tạo một đối tượng đăng ký $e$ cho mỗi sự kiện. Thay vì chỉ lưu các cặp giữa sinh viên, học phần và học kỳ, lưu:

$$
StudentOf(e,s),
\qquad CourseOf(e,c),
\qquad TermOf(e,t).
$$

Ví dụ, cùng sự kiện $e_1$ có:

$$
StudentOf(e_1,S1),
$$

$$
CourseOf(e_1,Logic),
$$

$$
TermOf(e_1,H1).
$$

Ta khôi phục đăng ký bằng:

$$
\begin{aligned}
E(s,c,t)\leftrightarrow\exists e:\quad
&StudentOf(e,s)\\
&\land CourseOf(e,c)\\
&\land TermOf(e,t).
\end{aligned}
$$

Điểm khác biệt là các liên kết phải cùng đi qua **một sự kiện $e$**. Không thể lấy sinh viên từ sự kiện này và học kỳ từ sự kiện khác rồi coi là một đăng ký.

Cần quy định mỗi đối tượng đăng ký có đúng một sinh viên, một học phần và một học kỳ để các liên kết phản ánh mô hình đã chọn.

Nếu hai sự kiện khác nhau có cùng bộ ba, việc chiếu bỏ mã sự kiện sẽ hợp nhất chúng trong quan hệ tập hợp. Nếu nghiệp vụ cần phân biệt hai lần xảy ra đó, mã sự kiện hoặc số lần phải là một thành phần của dữ liệu được giữ lại.

## 9. Quan hệ toán học và bảng dữ liệu

Một bảng thường là cách trình bày thuận tiện cho quan hệ nhiều ngôi:

- Các cột tương ứng với các vai trò hoặc thuộc tính.
- Các hàng tương ứng với các bộ.
- Các ràng buộc xác định những bảng nào là trạng thái hợp lệ.

Tuy nhiên, không nên đồng nhất mọi hành vi của hệ quản trị dữ liệu với mô hình tập hợp một cách tự động.

### 9.1. Bộ trùng và ngữ nghĩa tập

Trong quan hệ toán học, cùng một bộ không xuất hiện hai lần. Nếu thêm lại cùng một phần tử vào tập, tập không thay đổi.

Một kết quả truy vấn SQL có thể chứa nhiều dòng cùng giá trị nếu không có điều kiện loại lặp thích hợp. Khi muốn biểu diễn một phép chiếu theo ngữ nghĩa tập, có thể cần `DISTINCT`.

Ví dụ, tìm các cặp sinh viên, học phần có điểm đạt trong H1:

```sql
SELECT DISTINCT student_id, course_id
FROM results
WHERE term_id = 'H1'
  AND grade >= 5;
```

Công thức tương ứng, dưới giả thiết các cột liên quan có giá trị xác định, là:

$$
Answer(s,c)
\leftrightarrow
\exists g\in D\;(G(s,c,H1,g)\land g\ge5).
$$

### 9.2. Giá trị thiếu cần mô hình riêng

Trong mô hình $G\subseteq S\times C\times T\times D$, mỗi bộ có một giá trị điểm thuộc $D$. Nếu chưa có điểm, có thể chưa có bộ tương ứng trong $G$.

Nếu một bảng SQL dùng `NULL` để biểu diễn điểm chưa có, phép so sánh và lọc phải được hiểu theo quy tắc của SQL. Không thể mặc nhiên coi giá trị thiếu là một số trong miền điểm.

Chọn biểu diễn nào phụ thuộc ý nghĩa dữ liệu, nhưng đặc tả cần nói rõ tình huống chưa có kết quả được mô tả ra sao.

### 9.3. Khóa thay thế không tự thay mọi ràng buộc nghiệp vụ

Một bảng có thể thêm `enrollment_id` làm mã duy nhất cho mỗi hàng. Điều đó xác định hàng theo mã, nhưng không tự cấm hai mã khác nhau cùng có bộ ba sinh viên, học phần, học kỳ.

Nếu bộ ba ấy phải duy nhất, cần một ràng buộc riêng cho bộ ba. Nếu hai sự kiện như vậy được phép, mô hình phải giải thích chúng khác nhau về nghiệp vụ ở điểm nào.

## 10. Số ngôi khác với kiểu liên kết một nhiều

Trong thiết kế dữ liệu, “một nhiều” hoặc “nhiều nhiều” nói về số đối tượng có thể liên hệ theo các vai trò. Chúng không phải số ngôi của quan hệ.

Ví dụ, quan hệ:

$$
MemberOf(user,group)
$$

là quan hệ hai ngôi dù mỗi người dùng có thể thuộc nhiều nhóm và mỗi nhóm có nhiều người dùng.

Quan hệ:

$$
Enrolled(student,course,term)
$$

là ba ngôi vì có ba vai trò, bất kể tại một thời điểm dữ liệu chỉ có một bản ghi hay rất nhiều bản ghi.

Khi đọc yêu cầu, cần tách hai câu hỏi:

1. Một sự kiện liên hệ bao nhiêu vai trò?
2. Khi cố định một số vai trò, có thể có bao nhiêu giá trị cho các vai trò còn lại?

Câu thứ nhất giúp xác định số ngôi. Câu thứ hai dẫn đến các ràng buộc tồn tại, duy nhất và phụ thuộc dữ liệu.

## 11. Quy trình mô hình hóa một quan hệ nhiều ngôi

Có thể thực hiện theo trình tự:

1. **Viết một câu cho một sự thật đơn lẻ.** Ví dụ “S1 đăng ký Logic trong H1”.
2. **Xác định vai trò và miền.** Sinh viên, học phần, học kỳ thuộc các tập nào?
3. **Chọn thành phần cần giữ ngữ cảnh.** Học kỳ, lần thi hoặc sự kiện có ảnh hưởng ý nghĩa không?
4. **Định nghĩa quan hệ bằng tập các bộ.** Ghi đúng thứ tự các vị trí.
5. **Nêu các ràng buộc.** Miền giá trị, tham chiếu, tồn tại và duy nhất.
6. **Kiểm tra tình huống lặp.** Học lại, thi lại hoặc cùng bộ giá trị ở hai sự kiện khác nhau có được phép không?
7. **Đánh giá phép tách.** Ghép lại có tạo bộ giả hay mất sự kiện không?
8. **Đối chiếu cách cài đặt.** Khóa, dòng trùng, giá trị thiếu và định danh phải phản ánh đúng mô hình.

Một mô hình tốt không chỉ chứa đủ cột. Nó còn phải giữ được ý nghĩa của việc các giá trị cùng xuất hiện trong một bộ.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Coi bộ là tập không có thứ tự | Đổi vai trò đối tượng mà không nhận ra | Ghi tên và miền cho từng vị trí |
| Nhầm số ngôi với số bản ghi | Hiểu sai cấu trúc quan hệ | Tách số vị trí và số bộ |
| Coi cột cuối mặc nhiên là đầu ra của hàm | Tự thêm điều kiện duy nhất chưa được nêu | Viết phụ thuộc hàm khi nghiệp vụ cần |
| Bỏ học kỳ hoặc lần xảy ra | Hợp nhất các sự kiện khác ngữ cảnh | Giữ thành phần phân biệt cần thiết |
| Tách quan hệ ba ngôi thành các cặp rồi ghép tự do | Tạo tổ hợp không có thật | Chứng minh phép tách không mất thông tin hoặc giữ mã sự kiện chung |
| Có mã hàng duy nhất rồi bỏ khóa nghiệp vụ | Có thể xuất hiện hai sự kiện bị nghiệp vụ coi là trùng | Nêu riêng điều kiện duy nhất theo các vai trò |
| Đồng nhất SQL với tập hợp trong mọi trường hợp | Có thể đếm hoặc chiếu sai vì dòng lặp và giá trị thiếu | Đối chiếu ngữ nghĩa biểu diễn và truy vấn |
| Chỉ có ràng buộc tham chiếu rồi suy ra tồn tại ở chiều ngược | Có thể chưa có kết quả cho một đăng ký | Viết riêng yêu cầu tồn tại cần thiết |

## 13. Bài tập tự kiểm tra

### Bài 1: Xác định số ngôi

Một sự kiện giao hàng gồm đơn hàng, nhân viên giao và ngày giao. Quan hệ có bao nhiêu ngôi? Nếu có 100 bản ghi, số ngôi có thay đổi không?

**Gợi ý đáp án:** ba ngôi. Số bản ghi là số phần tử của quan hệ, không làm thay đổi số vai trò trong một bộ.

### Bài 2: Bổ sung ngữ cảnh

Một bảng chỉ lưu sinh viên và học phần, nhưng nghiệp vụ cho phép học lại trong nhiều học kỳ. Cần bổ sung điều gì để phân biệt các đăng ký theo học kỳ?

**Gợi ý đáp án:** thêm học kỳ vào quan hệ đăng ký, hoặc dùng một đối tượng đăng ký có các liên kết giữ đầy đủ sinh viên, học phần và học kỳ. Khóa phải được chọn phù hợp với việc học lại.

### Bài 3: Tìm bộ giả do ghép các cặp

Trong ví dụ $E$ của bài, vì sao $(S2,Sets,H2)$ có thể thỏa cả ba quan hệ chiếu cặp nhưng không thuộc $E$?

**Gợi ý đáp án:** cặp $(S2,Sets)$ có từ H1; cặp $(S2,H2)$ có từ Logic; cặp $(Sets,H2)$ có từ S1. Ba cặp được hỗ trợ bởi các bản ghi khác nhau, không bảo đảm cùng một sự kiện ba ngôi.

### Bài 4: Phát biểu điều kiện duy nhất

Viết điều kiện nói mỗi bộ sinh viên, học phần, học kỳ có nhiều nhất một điểm cuối cùng.

**Gợi ý đáp án:** nếu $G(s,c,t,g_1)$ và $G(s,c,t,g_2)$ thì $g_1=g_2$, với các biến được lượng từ phổ quát trên miền tương ứng. Điều kiện không tự yêu cầu phải có điểm.

### Bài 5: Chiếu và lượng từ tồn tại

Phép chiếu quan hệ đăng ký xuống cặp sinh viên, học kỳ có ý nghĩa gì?

**Gợi ý đáp án:**

$$
(s,t)\in\pi_{1,3}(E)
\leftrightarrow
\exists c\in C:\ E(s,c,t).
$$

Nó nói sinh viên đó có đăng ký ít nhất một học phần trong học kỳ đó, nhưng không giữ lại học phần cụ thể trong kết quả.

## 14. Cách đọc một mô hình nhiều ngôi

Khi gặp một quan hệ mới, hãy đọc một bộ thành một câu hoàn chỉnh: ai tham gia, tham gia với vai trò gì và trong ngữ cảnh nào. Sau đó xác định miền của từng vị trí, những tổ hợp được phép và các ràng buộc cần giữ.

Quan hệ nhiều ngôi cung cấp ngôn ngữ thống nhất giữa bộ dữ liệu, vị từ logic và các bảng trong hệ thống. Giữ đúng ngữ cảnh của cả bộ giúp tránh mất thông tin khi chiếu, tạo sự kiện giả khi ghép và áp dụng sai những điều kiện duy nhất của bài toán.