# Phân biệt ràng buộc cứng, ràng buộc mềm và mục tiêu tối ưu

Một hệ thống lập lịch có thể phải **không xếp hai công việc lên cùng một máy vào cùng thời điểm**, đồng thời **cố gắng đáp ứng giờ làm ưa thích của nhân viên** và **tìm phương án có tổng chi phí thấp nhất**. Ba phát biểu này không có cùng ý nghĩa: có điều **bắt buộc tuân thủ**, có điều **được phép vi phạm với mức đánh đổi**, và có điều **cần tối ưu trong số các phương án hợp lệ**.

Trong chương **Ràng buộc và kế hoạch** của module **AI_MACHINE_LEARNING**, bài học giúp chuyển yêu cầu thực tế thành mô hình tìm kiếm, suy luận và tối ưu hóa; xác định biến quyết định, miền giá trị, ràng buộc và hàm mục tiêu. Đây là bước thiết kế trước khi chọn thuật toán giải. Kỹ năng này cũng có ích khi kết hợp dự đoán học máy với quyết định vận hành: mô hình có thể ước lượng thời lượng công việc hoặc rủi ro trễ hạn, nhưng những dự đoán đó không tự thay thế quy định an toàn, tài nguyên hoặc mục tiêu kinh doanh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **ràng buộc cứng** (*hard constraint*), **ràng buộc mềm** (*soft constraint*) và **mục tiêu tối ưu** (*optimization objective*) trong yêu cầu nghiệp vụ.
2. Biểu diễn bài toán bằng biến, miền giá trị, tập phương án khả thi và hàm đánh giá.
3. Giải thích sự khác nhau giữa **tìm nghiệm khả thi** (*feasibility*) và **tìm nghiệm tối ưu** (*optimality*), cùng cách xử lý khi không có nghiệm.
4. Dùng mức phạt có trọng số, ưu tiên từ điển (*lexicographic*) hoặc nhiều mục tiêu khi các mong muốn cạnh tranh nhau.
5. Giải tay một bài toán xếp lịch nhỏ và kiểm tra bằng mã Python chỉ dùng thư viện chuẩn.
6. Chọn cách giải phù hợp với quy mô và báo cáo kết quả một cách kiểm chứng được, kể cả trường hợp hết thời gian hoặc chưa chứng minh tối ưu.

## 1. Phân biệt ba khái niệm qua ngôn ngữ nghiệp vụ

### 1.1. Ràng buộc cứng: điều kiện không được vi phạm

**Ràng buộc cứng** là điều kiện mọi phương án được chấp nhận **phải thỏa mãn**. Nếu vi phạm, phương án không hợp lệ, dù rẻ hoặc tiện lợi đến đâu.

Ví dụ:

- Một phòng học không được tiếp nhận số người vượt sức chứa cho phép.
- Một máy không thể thực hiện đồng thời hai tác vụ khi chỉ có một bộ xử lý công việc.
- Một nhân viên không được xếp vào ca mà họ không có chứng chỉ bắt buộc.
- Công việc lắp đặt phải kết thúc trước khi công việc kiểm tra bắt đầu, nếu quy trình quy định như vậy.

Trong thực hành, ký hiệu \(C_i(x)=\mathrm{True}\) cho biết phương án \(x\) thỏa ràng buộc cứng thứ \(i\). Nghiệm chỉ khả thi khi **tất cả** điều kiện cứng đều đúng.

**Lưu ý:** “cứng” là một **quyết định mô hình hóa dựa trên chính sách và sự thật nghiệp vụ**. Nó không tự được suy ra từ việc một yêu cầu nghe có vẻ quan trọng. Ví dụ, một hạn mức ngân sách có thể là giới hạn tuyệt đối, hoặc chỉ là mức chi phí mong muốn — cần hỏi rõ bên có thẩm quyền.

### 1.2. Ràng buộc mềm: mong muốn được phép đánh đổi

**Ràng buộc mềm** mô tả điều **nên đạt được**, nhưng có thể vi phạm nếu việc tuân thủ dẫn tới đánh đổi lớn hơn ở một tiêu chí được cho phép.

Ví dụ:

- Ưu tiên một lớp học ở buổi sáng nhưng buổi chiều vẫn chấp nhận được.
- Cố gắng xếp các ca liên tiếp cho nhân viên thay vì chia thành nhiều đoạn.
- Hạn chế việc đổi phòng học trong cùng một ngày.
- Ưu tiên hoàn thành công việc không gấp trước giờ mong muốn, nhưng có thể trễ nếu không ảnh hưởng thời hạn bắt buộc.

Ta thường dùng **mức vi phạm** \(v_j(x)\ge 0\) để lượng hóa ràng buộc mềm thứ \(j\). Với điều kiện “muốn A ở ca 1”, một mô hình đơn giản là:

\[
v_A(x)=
\begin{cases}
0,&\text{nếu A được xếp ở ca 1},\\
1,&\text{nếu A được xếp ở ca khác}.
\end{cases}
\]

Nếu việc lệch hai ca phải chịu phạt lớn hơn lệch một ca, có thể chọn \(v_A(x)=|t_A-1|\) thay cho biến nhị phân. **Hình thức mức phạt là một phần của mô hình**, cần phù hợp ý nghĩa nghiệp vụ chứ không nên chọn tùy tiện.

### 1.3. Mục tiêu tối ưu: thế nào là tốt nhất trong tập hợp hợp lệ?

**Mục tiêu tối ưu** là đại lượng ta muốn **nhỏ nhất** hoặc **lớn nhất** khi xét những phương án thỏa tất cả ràng buộc cứng. Ví dụ:

- Tối thiểu tổng thời gian hoàn tất các công việc.
- Tối thiểu chi phí điện, nhiên liệu hoặc chi phí vận hành.
- Tối đa số yêu cầu được phục vụ hoặc lợi nhuận kỳ vọng.
- Tối thiểu tổng mức phạt do không đáp ứng các ưu tiên mềm.

Một ràng buộc mềm thường được đưa vào hàm mục tiêu dưới dạng **khoản phạt**, nhưng hai khái niệm không đồng nhất: “không thích làm tối” là một **mong muốn**; “tối thiểu tổng chi phí nhân sự” là một **thước đo để xếp hạng phương án**. Mục tiêu có thể bao gồm cả chi phí thực tế lẫn khoản phạt của các mong muốn.

| Phát biểu | Loại thường gặp | Nếu không đáp ứng thì sao? |
| --- | --- | --- |
| Không được vượt số chỗ ngồi tối đa. | Cứng | Phương án **bị loại**. |
| Cố gắng tránh bố trí ca tối cho nhân viên X. | Mềm | Có thể giữ phương án, nhưng bị cộng phạt. |
| Tối thiểu tổng chi phí vận hành. | Mục tiêu | Trong các phương án khả thi, chọn giá trị thấp hơn. |
| Tổng chi phí **phải** không vượt 50 triệu đồng. | Cứng **nếu đây là trần bắt buộc** | Phương án vượt trần bị loại, không chỉ bị giảm điểm. |
| Tổng chi phí **nên** ở mức 50 triệu đồng trở xuống. | Mềm **nếu được phép vượt** | Vượt mức có thể bị phạt theo số tiền hoặc mức ưu tiên. |

**Từ khóa “phải”, “nên”, “tốt nhất” là gợi ý, không phải quy tắc phân loại tuyệt đối.** Cần xác nhận trường hợp ngoại lệ, quyền phê duyệt ngoại lệ và chi phí thực sự của việc vi phạm.

## 2. Mô hình toán: CSP, COP và tập phương án khả thi

### 2.1. Biến và miền giá trị

Một **bài toán thỏa mãn ràng buộc** (*Constraint Satisfaction Problem*, CSP) gồm:

- **Biến quyết định:** \(X_1,\dots,X_n\), mô tả các lựa chọn hệ thống có thể điều khiển.
- **Miền giá trị:** \(D_i\), các giá trị được phép gán cho \(X_i\).
- **Tập ràng buộc:** các điều kiện mà một phép gán phải thỏa mãn.

Ví dụ, \(t_A\in\{1,2,3\}\) là ca xếp cho tác vụ A. Miền \(\{1,2,3\}\) không nói A nên ở ca nào; nó chỉ mô tả các ca có thể xem xét.

Ký hiệu \(\mathbf{x}=(x_1,\ldots,x_n)\). Tập nghiệm khả thi là:

\[
\mathcal F
=\bigl\{\mathbf{x}\in D_1\times\cdots\times D_n:
C_i(\mathbf{x})=\mathrm{True}\text{ với mọi }i\bigr\}.
\]

Nếu \(\mathcal F=\varnothing\), **không có phương án thỏa toàn bộ ràng buộc cứng**. Bài toán không trở nên có nghiệm chỉ vì ta tăng trọng số một ưu tiên mềm.

### 2.2. CSP: tìm một nghiệm, COP: tìm nghiệm tốt nhất

- **CSP:** tìm bất kỳ \(\mathbf{x}\in\mathcal F\), hoặc chứng minh không tồn tại nghiệm trong phạm vi bài toán đã mô hình hóa.
- **COP** (*Constraint Optimization Problem*): tìm

\[
\boxed{\mathbf{x}^*\in\arg\min_{\mathbf{x}\in\mathcal F}f(\mathbf{x})}
\]

  với \(f(\mathbf{x})\) là hàm mục tiêu cần tối thiểu. Nếu tối đa lợi nhuận \(r(\mathbf{x})\), có thể viết \(\arg\max_{\mathbf{x}\in\mathcal F}r(\mathbf{x})\).

Khi \(\mathcal F\ne\varnothing\), một nghiệm khả thi **chưa chắc** tối ưu. Khi \(\mathcal F=\varnothing\), không có nghiệm để tối ưu — trước hết phải tìm và xử lý mâu thuẫn trong các yêu cầu cứng.

### 2.3. Đưa mong muốn mềm vào hàm mục tiêu

Giả sử \(k\) mong muốn có mức vi phạm \(v_j(\mathbf{x})\), trọng số phạt \(w_j\ge0\), và một chi phí thực \(c(\mathbf{x})\). Một cách gộp là:

\[
f(\mathbf{x})
=c(\mathbf{x})+\sum_{j=1}^{k}w_jv_j(\mathbf{x}),
\quad\text{với }\mathbf{x}\in\mathcal F.
\]

Trong công thức này, cần **quy đổi hoặc chuẩn hóa đơn vị hợp lý** nếu \(c\) là tiền, \(v_j\) là số lần lệch ca và các hệ số \(w_j\) phản ánh mức đánh đổi. Không thể mặc định “1 điểm phạt” tương đương “1 triệu đồng” nếu chưa có cơ sở lựa chọn.

Thỉnh thoảng một hệ thống dùng hàm phạt rất lớn cho ràng buộc cứng (*big-M penalty*) để biến bài toán thành tối ưu không ràng buộc. Cách đó có thể gây lỗi số học hoặc chấp nhận vi phạm cứng nếu \(M\) **không đủ lớn**. Với những điều kiện thực sự không được vi phạm, nên biểu diễn chúng **trực tiếp thành ràng buộc** và kiểm tra độc lập; chỉ dùng kỹ thuật phạt khi hiểu rõ giả định và bảo đảm của cách biến đổi.

## 3. Tình huống xuyên suốt: xếp lịch ba công việc trên một máy

### 3.1. Mô tả và dữ kiện

Một cơ sở thử nghiệm có **một máy** và cần thực hiện **ba tác vụ độc lập về thời lượng**: A, B, C. Mỗi tác vụ chiếm đúng **một ca**, và có ba ca đánh số 1, 2, 3 trong một ngày. Máy chỉ xử lý được **một tác vụ tại một ca**. Công việc C chỉ có thể bắt đầu sau khi A hoàn tất.

**Dữ liệu của ví dụ hoàn toàn giả định**, đủ để tự giải bằng tay; không cần dữ liệu bên ngoài.

| Dữ kiện | Giá trị/diễn giải |
| --- | --- |
| Tác vụ | A, B, C; mỗi tác vụ cần đúng một ca. |
| Ca có sẵn | 1, 2, 3; thứ tự tăng theo thời gian. |
| Tài nguyên | Một máy duy nhất, không chạy hai tác vụ trong cùng ca. |
| Phụ thuộc bắt buộc | **A phải trước C**. |
| Ưu tiên A | Muốn A ở ca 1; nếu không, phạt **2 điểm**. |
| Ưu tiên B | Muốn B ở ca 1; nếu không, phạt **4 điểm**. |
| Ưu tiên C | Muốn C ở ca 2; nếu không, phạt **1 điểm**. |
| Mục tiêu | Trong các lịch hợp lệ, **tối thiểu tổng điểm phạt**. |

Đặt \(t_A,t_B,t_C\in\{1,2,3\}\) là ca của từng tác vụ.

**Ràng buộc cứng:**

\[
t_A\ne t_B,\quad t_A\ne t_C,\quad t_B\ne t_C,
\qquad t_A<t_C.
\]

Ba bất đẳng thức đầu bảo đảm **không chồng ca**; điều kiện cuối bảo đảm **đúng thứ tự phụ thuộc**. Vì ba công việc đều chiếm một ca và có đúng ba ca, lịch hợp lệ là một hoán vị của A, B, C thỏa A trước C.

**Ràng buộc mềm và mức phạt:**

\[
\begin{aligned}
v_A&=\mathbf 1[t_A\ne1],\\
v_B&=\mathbf 1[t_B\ne1],\\
v_C&=\mathbf 1[t_C\ne2].
\end{aligned}
\]

Ký hiệu \(\mathbf 1[\cdot]\) bằng 1 khi điều kiện trong ngoặc vuông đúng, bằng 0 khi sai.

**Mục tiêu:**

\[
\boxed{\min_{(t_A,t_B,t_C)\in\mathcal F}
J=2v_A+4v_B+v_C.}
\]

Chú ý: A và B **cùng muốn ca 1**, nhưng máy không thể phục vụ cả hai ở ca đó. Vì các sở thích đều mềm, việc **không thể đáp ứng đồng thời** không làm bài toán vô nghiệm. Hệ thống phải chọn cách đánh đổi.

### 3.2. Liệt kê nghiệm khả thi

Không xét thứ tự A/C sẽ có \(3!=6\) cách sắp ba tác vụ lên ba ca. Chỉ **ba** lịch thỏa A trước C:

| Lịch theo ca 1 → 2 → 3 | \((t_A,t_B,t_C)\) | Phạt A | Phạt B | Phạt C | Tổng \(J\) |
| --- | --- | ---: | ---: | ---: | ---: |
| A – B – C | \((1,2,3)\) | 0 | 4 | 1 | **5** |
| A – C – B | \((1,3,2)\) | 0 | 4 | 0 | **4** |
| B – A – C | \((2,1,3)\) | 2 | 0 | 1 | **3** |

Vì \(3<4<5\), nghiệm tối ưu của mô hình đã cho là:

\[
\boxed{t_B=1,\quad t_A=2,\quad t_C=3,\quad J^*=3.}
\]

Lịch **B – A – C** bảo đảm A trước C và không chồng máy; nó vi phạm mong muốn A ở ca 1 và C ở ca 2, nhưng tránh được khoản phạt 4 điểm của B. Không nên mô tả “B – A – C không vi phạm ràng buộc”: nói chính xác là **không vi phạm ràng buộc cứng**, nhưng **có vi phạm một số ràng buộc mềm**.

### 3.3. Nếu thay ưu tiên, kết quả có thể thay đổi

Giả sử người phụ trách xác nhận mong muốn A ở ca 1 quan trọng hơn, nên đổi phạt của A từ 2 lên **6 điểm**, còn lại giữ nguyên:

\[
J'=6v_A+4v_B+v_C.
\]

Khi đó:

- A – B – C: \(J'=0+4+1=5\).
- A – C – B: \(J'=0+4+0=4\).
- B – A – C: \(J'=6+0+1=7\).

Nghiệm tối ưu chuyển thành **A – C – B**, tổng phạt **4**. Không có ràng buộc cứng nào thay đổi; thay đổi chỉ xảy ra vì mô hình hóa mức **ưu tiên được phép đánh đổi** đã thay đổi. Đây là lý do cần làm rõ trọng số với chủ sở hữu bài toán trước khi triển khai.

## 4. Nhiều mức ưu tiên: trọng số, từ điển và Pareto

### 4.1. Tổng trọng số

Ưu điểm của tổng trọng số là dễ hiểu, dễ tính và thường được nhiều bộ giải hỗ trợ. Nhưng trọng số 4 thay vì 2 không tự mang ý nghĩa “quan trọng gấp đôi” trừ khi đơn vị phạt được định nghĩa sao cho tỷ lệ đó thật sự phản ánh mức đánh đổi.

Một phương án tốt hơn về tổng điểm vẫn có thể vi phạm một mong muốn mà người phụ trách cho rằng **không nên bị đánh đổi**. Khi đó cần hỏi liệu mong muốn này thực ra là ràng buộc cứng, hay chỉ là **ưu tiên mềm cấp cao**.

### 4.2. Tối ưu theo thứ tự ưu tiên (*lexicographic optimization*)

Giả sử mong muốn A ở ca 1 được xác nhận là **ưu tiên mềm số một**: trước hết phải giảm số vi phạm của A; chỉ khi hai lịch ngang nhau về A mới dùng tổng điểm phạt để phân định.

Hàm mục tiêu giờ là **cặp có thứ tự**:

\[
\min_{\mathbf t\in\mathcal F}
\bigl(v_A(\mathbf t),\ J(\mathbf t)\bigr)
\quad\text{theo thứ tự từ điển}.
\]

Hai lịch có \(v_A=0\) là A – B – C và A – C – B. Trong hai lịch này, A – C – B có tổng phạt 4 thấp hơn 5 nên được chọn.

Điều đó khác nghiệm **B – A – C** của tổng trọng số ban đầu (phạt 3 nhưng \(v_A=1\)). Ưu tiên từ điển thể hiện rằng **không một cải thiện ở mục tiêu cấp thấp nào bù được sự thua kém ở mục tiêu cấp cao**, chứ không chỉ là “trọng số hơi lớn”.

Trong một mô hình hữu hạn có cận mục tiêu cấp dưới đã biết, đôi khi có thể mô phỏng thứ tự từ điển bằng trọng số đủ lớn. Nếu không có cận chắc chắn hoặc xử lý số không phù hợp, cách gộp đó có thể làm sai thứ tự ưu tiên. Nêu tường minh nhiều cấp ưu tiên thường dễ kiểm tra hơn.

### 4.3. Nhiều mục tiêu và nghiệm Pareto

Một bài toán thực tế có thể cần vừa **giảm chi phí** vừa **tăng độ công bằng** trong phân công. Nếu hai mục tiêu xung đột, không nhất thiết có một lịch tốt nhất theo mọi tiêu chí.

Một phương án \(x\) **trội** (*dominates*) phương án \(y\) trong bài toán cùng tối thiểu nhiều mục tiêu nếu:

- \(x\) không tệ hơn \(y\) ở **mọi** mục tiêu; và
- \(x\) tốt hơn \(y\) ở **ít nhất một** mục tiêu.

Phương án **không bị trội** là một nghiệm Pareto. Tập các nghiệm không bị trội cho thấy những đánh đổi thực sự để người ra quyết định cân nhắc. Tuy nhiên, Pareto **không thay thế** yêu cầu thỏa ràng buộc cứng: trước hết phải nằm trong tập khả thi.

## 5. Khi các ràng buộc cứng mâu thuẫn nhau

### 5.1. Nhận biết bài toán vô nghiệm (*infeasible*)

Giữ bài toán ba tác vụ và thêm hai yêu cầu **bắt buộc**:

\[
t_A=1,\qquad t_B=1.
\]

Chúng mâu thuẫn trực tiếp với ràng buộc **một máy không chạy hai công việc trong cùng ca** (\(t_A\ne t_B\)). Không có lịch nào đồng thời thỏa cả ba điều kiện này.

Không nên tự đưa ra lịch A – B – C rồi tuyên bố giải được vì một trong hai yêu cầu “có thể bỏ qua”. Nếu cả hai thật sự là yêu cầu cứng, cần báo **không có nghiệm** và đưa mâu thuẫn cho người chịu trách nhiệm xem xét.

Trong tình huống này, một **nhóm ràng buộc xung đột tối thiểu** gồm:

1. \(t_A=1\);
2. \(t_B=1\);
3. \(t_A\ne t_B\).

Ba điều kiện không thể cùng đúng, nhưng nếu bỏ **bất kỳ một** trong ba điều kiện thì nhóm còn lại có thể được thỏa. Đây là ví dụ đơn giản về **minimal unsatisfiable subset** (MUS). Trong các bài toán lớn, việc tìm một nhóm mâu thuẫn tối thiểu có thể tốn công; các bộ giải chuyên dụng có cơ chế báo xung đột hoặc *unsat core*, với ý nghĩa phụ thuộc giao diện và mô hình.

### 5.2. Quy trình xử lý trước khi nới lỏng

Khi bộ giải thông báo vô nghiệm:

1. **Kiểm tra dữ liệu:** ca, đơn vị thời gian, các việc bắt buộc, nguồn tài nguyên, lịch nghỉ, quan hệ trước–sau có bị nhập sai không?
2. **Khoanh vùng mâu thuẫn:** tìm những ràng buộc không thể cùng thỏa hoặc dùng thông tin giải thích của bộ giải.
3. **Phân loại lại với người có thẩm quyền:** có điều kiện nào thực chất chỉ là ưu tiên mềm? Có thể mua thêm tài nguyên hoặc đổi thời hạn không?
4. **Ghi phiên bản thay đổi:** ai cho phép điều chỉnh điều kiện nào, từ lúc nào và vì sao?
5. **Giải lại và kiểm tra độc lập:** lịch mới phải thỏa **toàn bộ các ràng buộc cứng vẫn còn hiệu lực**.

Không có nghiệm không đồng nghĩa thuật toán “chạy sai”; có thể yêu cầu nghiệp vụ thực sự không thể đáp ứng cùng lúc. Ngược lại, việc bộ giải không tìm thấy nghiệm trước khi **hết thời gian** cũng **chưa chứng minh vô nghiệm**.

### 5.3. Những điều không nên biến thành phạt tùy tiện

Các điều kiện liên quan đến an toàn, năng lực pháp lý, giới hạn vật lý hoặc quyền riêng tư thường phải được bảo vệ bằng ràng buộc cứng khi chính sách quy định như vậy. Phần mềm không nên tự đánh đổi việc vi phạm chúng lấy một mức cải thiện chi phí hoặc hiệu suất. Nếu có cơ chế ngoại lệ, cơ chế đó phải được **quy định và phê duyệt rõ ràng**, không được ẩn trong một hệ số \(w\).

## 6. Liên hệ bài toán lập kế hoạch: trạng thái, hành động và mục tiêu

Xếp lịch có thể được diễn đạt thành CSP/COP với các biến thời gian. Nhưng một bài toán **lập kế hoạch hành động** (*planning*) còn cần mô tả hành động nào được thực hiện và chúng thay đổi thế giới ra sao.

Ví dụ robot cần chuyển một kiện hàng từ kho S đến khu G:

| Thành phần | Ví dụ |
| --- | --- |
| **Trạng thái** | Vị trí robot, có/không mang kiện hàng, cửa đang mở/đóng, năng lượng còn lại. |
| **Hành động** | Di chuyển, nhặt kiện, mở cửa, đặt kiện xuống. |
| **Tiền điều kiện** | Chỉ nhặt khi đứng cạnh kiện và tay robot đang trống. |
| **Hiệu ứng** | Sau khi nhặt, robot đang giữ kiện; kiện không còn nằm ở vị trí cũ. |
| **Mục tiêu cần đạt** | Kiện hàng ở G và robot dừng ở trạng thái an toàn. |
| **Ràng buộc cứng** | Không đi qua khu vực cấm; không vượt tải trọng; không thực hiện hành động khi thiếu tiền điều kiện. |
| **Ưu tiên mềm** | Nếu có thể, tránh đường có mật độ người cao hoặc giảm số lần đổi hướng. |
| **Mục tiêu tối ưu** | Tối thiểu tổng thời gian hoặc năng lượng trong các kế hoạch khả thi. |

Đối với lập kế hoạch, mục tiêu cuối là một điều kiện **phải đạt**, nhưng **chi phí để đạt mục tiêu** là thứ có thể tối ưu. Ví dụ “đưa kiện tới G” là điều kiện chấp nhận kế hoạch; “đưa kiện tới G với ít năng lượng nhất” là tối ưu trong số những kế hoạch đạt điều kiện.

Quy tắc tác động giữa các hành động cũng là một loại ràng buộc: nếu hành động A phải thực hiện trước C vì C cần một điều kiện do A tạo ra, việc chỉ đặt hai sự kiện vào lịch mà không kiểm tra tiền điều kiện có thể tạo ra “kế hoạch” không thực thi được.

## 7. Chọn cách giải theo quy mô và cấu trúc

### 7.1. Từ liệt kê đến tìm kiếm có cắt tỉa

Trong ví dụ ba tác vụ, chỉ có \(3!=6\) cách gán nên **liệt kê toàn bộ** rất đơn giản. Nhưng với \(n\) công việc xếp vào \(n\) ca, số hoán vị lên tới \(n!\). Chẳng hạn \(10!=3.628.800\) lịch ngay cả trước khi xét các miền và nguồn tài nguyên phức tạp. Không nên mặc định có thể thử tất cả khi số biến tăng.

Các hướng giải thường gặp:

| Hướng giải | Ý tưởng | Khi phù hợp |
| --- | --- | --- |
| **Backtracking** | Gán dần biến, quay lui ngay khi phần gán hiện tại vi phạm ràng buộc cứng. | Bài CSP nhỏ/vừa; cần lời giải chính xác và muốn giải thích cơ chế tìm kiếm. |
| **Constraint propagation** | Thu hẹp miền từ các ràng buộc, ví dụ phát hiện ca bị loại hoặc xung đột tài nguyên. | Miền rời rạc có cấu trúc; đặc biệt hữu ích trước và trong backtracking. |
| **Branch-and-bound** | Giữ nghiệm tốt nhất và loại nhánh khi cận dưới đã không thể tốt hơn nghiệm hiện tại. | Tối ưu hóa rời rạc với cận đủ hữu ích. |
| **CP-SAT / constraint programming** | Diễn đạt nhiều loại ràng buộc và mục tiêu, để bộ giải kết hợp suy luận và tìm kiếm. | Lập lịch, phân công, tài nguyên và bài toán tổ hợp thực tế. |
| **MILP / MIP** | Dùng biến nguyên/nhị phân, ràng buộc tuyến tính và hàm mục tiêu tuyến tính. | Bài tối ưu có thể tuyến tính hóa và cần chứng nhận nghiệm/bound. |
| **SAT / (Weighted) MaxSAT** | Biểu diễn công thức Boolean; MaxSAT tìm phép gán thỏa luật cứng và tối ưu trọng số mệnh đề mềm. | Bài logic Boolean có nhiều điều khoản cứng/mềm. |
| **Heuristic/local search** | Bắt đầu từ một phương án rồi cải thiện bằng đổi chỗ, hoán đổi hoặc tìm kiếm vùng lân cận. | Bài lớn cần nghiệm tốt nhanh; có thể thiếu bảo đảm tối ưu. |

Tên thuật toán không tự bảo đảm hiệu quả; kích thước bài toán, kiểu ràng buộc, cấu trúc mô hình và thời gian cho phép mới quyết định lựa chọn. Với backtracking, các chiến lược như **chọn biến ít giá trị hợp lệ nhất trước** (*minimum remaining values*) hoặc **ưu tiên giá trị ít ràng buộc phần còn lại** có thể giảm số nhánh, nhưng không làm mất tính bắt buộc của kiểm tra nghiệm.

### 7.2. Một nghiệm khả thi khác một nghiệm tối ưu được chứng minh

Khi bộ giải trả kết quả, nên phân biệt:

- **Feasible:** đã tìm được nghiệm thỏa ràng buộc cứng, nhưng chưa chứng minh không có nghiệm tốt hơn.
- **Optimal:** đã chứng minh nghiệm có giá trị mục tiêu tối ưu đối với mô hình được giải.
- **Infeasible:** đã chứng minh không tồn tại nghiệm thỏa ràng buộc cứng.
- **Unknown / time limit:** chưa đủ bằng chứng để kết luận tối ưu hoặc vô nghiệm; có thể có hoặc không có nghiệm khả thi kèm theo.

Nếu bộ giải tối thiểu hóa có nghiệm tốt nhất đã tìm được với \(J_{\mathrm{inc}}=120\), và cung cấp **cận dưới hợp lệ** \(J_{\mathrm{lb}}=100\), ta biết:

\[
100\le J^*\le120.
\]

Chênh lệch tuyệt đối là 20 đơn vị mục tiêu. Việc gọi đây là “độ lệch tối ưu 20%” chỉ hợp lý nếu đã **định nghĩa rõ mẫu số và đơn vị**; một tỷ lệ tương đối thường dùng có thể tính từ nghiệm hiện tại hoặc từ cận dưới tùy bộ giải, nên phải nêu quy ước. Khi cận dưới bằng 0 hoặc âm, cách đo tỷ lệ càng cần thận trọng.

Một nghiệm đã được chứng nhận tối ưu vẫn chỉ tối ưu **đối với mô hình**. Nếu thiếu ràng buộc về năng lực hoặc trọng số chưa phản ánh nhu cầu thật, chứng nhận thuật toán không cứu được chất lượng quyết định ngoài thực tế.

## 8. Thực hành Python: liệt kê và so sánh các lịch

Đoạn mã sau dùng **thư viện chuẩn Python** và mô tả chính xác dữ kiện phần 3. Không phải cài bộ giải ngoài, không cần dữ liệu riêng. Mục đích là làm rõ trình tự: **sinh phương án → kiểm tra cứng → chấm mềm → tối ưu**.

```python
from itertools import permutations

TASKS = ("A", "B", "C")
SLOTS = (1, 2, 3)


def hard_violations(schedule):
    """Trả danh sách vi phạm cứng; rỗng nghĩa là hợp lệ."""
    problems = []
    if set(schedule) != set(TASKS):
        return ["Thiếu/thừa tác vụ"]
    if any(schedule[task] not in SLOTS for task in TASKS):
        problems.append("Ca nằm ngoài miền")
    if len(set(schedule.values())) != len(TASKS):
        problems.append("Hai tác vụ dùng cùng ca trên một máy")
    if schedule["A"] >= schedule["C"]:
        problems.append("A phải được thực hiện trước C")
    return problems


def soft_penalty(schedule, weight_a=2):
    """Trọng số phạt theo bảng dữ kiện bài học."""
    return (
        weight_a * int(schedule["A"] != 1)
        + 4 * int(schedule["B"] != 1)
        + 1 * int(schedule["C"] != 2)
    )


all_schedules = [
    dict(zip(TASKS, slot_order))
    for slot_order in permutations(SLOTS)
]
feasible = [
    schedule for schedule in all_schedules
    if not hard_violations(schedule)
]

print("Tổng phương án được sinh:", len(all_schedules))  # 6
print("Số lịch khả thi:", len(feasible))                  # 3

for schedule in sorted(feasible, key=lambda s: soft_penalty(s)):
    order = sorted(schedule, key=schedule.get)
    print("-".join(order), "J =", soft_penalty(schedule))
# B-A-C J = 3
# A-C-B J = 4
# A-B-C J = 5

best = min(feasible, key=soft_penalty)
assert best == {"A": 2, "B": 1, "C": 3}
assert soft_penalty(best) == 3
assert not hard_violations(best)

# Thử đổi trọng số A lên 6.
changed = min(feasible, key=lambda s: soft_penalty(s, weight_a=6))
assert changed == {"A": 1, "B": 3, "C": 2}
assert soft_penalty(changed, weight_a=6) == 4

# Tối ưu theo thứ tự từ điển: ưu tiên đáp ứng A ở ca 1.
lexicographic = min(
    feasible,
    key=lambda s: (int(s["A"] != 1), soft_penalty(s))
)
assert lexicographic == {"A": 1, "B": 3, "C": 2}

# Các yêu cầu cứng mới A=1 và B=1 tạo xung đột tài nguyên.
assert not any(
    s["A"] == 1 and s["B"] == 1
    for s in feasible
)
```

**Giải thích kết quả:** có sáu cách gán cả ba tác vụ cho ba ca khác nhau; ba cách thỏa A trước C. Tổng phạt nhỏ nhất với trọng số gốc là 3. Khi tăng trọng số A hoặc đổi sang ưu tiên từ điển, phương án chọn thay đổi **mà không cần thay đổi dữ kiện cứng**.

Trong hệ thống thực, bộ kiểm tra ràng buộc cứng nên hoạt động **độc lập với bộ tối ưu** khi có thể. Kiểm tra lại phương án xuất ra giúp phát hiện lỗi mô hình, lỗi ánh xạ kết quả hoặc dữ liệu thay đổi giữa lúc giải và lúc triển khai. Mã trên chỉ phù hợp bài nhỏ vì liệt kê \(n!\) hoán vị là không khả thi với quy mô lớn.

## 9. Khi thời lượng, nhu cầu hoặc rủi ro không chắc chắn

Đôi khi các đại lượng dùng để lập kế hoạch đến từ **mô hình ML**: dự đoán thời gian một máy hoàn thành tác vụ, lượng khách đến từng giờ hoặc xác suất nhân viên vắng mặt. Cần phân biệt:

- **Biến quyết định**: ca hoặc người được phân công; do bộ lập kế hoạch lựa chọn.
- **Dữ kiện quan sát**: số máy, giới hạn sức chứa, thời hạn bắt buộc; do nghiệp vụ cung cấp.
- **Tham số dự đoán**: thời lượng/nhu cầu ước lượng từ dữ liệu, có sai số và có thể thay đổi.
- **Ràng buộc**: điều kiện bắt buộc thỏa đối với phương án, đôi khi cần xét nhiều kịch bản thay vì chỉ một giá trị dự đoán.

Ví dụ, nếu thời lượng dự đoán là 60 phút nhưng thực tế có thể dao động từ 45 đến 90 phút, một lịch sát nhau không có khoảng đệm dễ trễ. Không nên coi dự đoán điểm 60 phút là **sự thật chắc chắn** rồi kết luận lịch luôn khả thi.

Một số cách tiếp cận:

| Cách mô hình | Ý tưởng | Điểm cần kiểm tra |
| --- | --- | --- |
| **Kịch bản** (*scenario*) | Tạo các kịch bản nhu cầu/thời lượng và đánh giá lịch ở mỗi kịch bản. | Các kịch bản có bao phủ tình huống quan trọng không? |
| **Robust optimization** | Chọn phương án thỏa các điều kiện trong một tập bất định được xác định rõ. | Tập bất định có quá rộng hoặc quá hẹp so với thực tế không? |
| **Chance constraint** | Ví dụ yêu cầu \(P(\text{hoàn thành trước hạn})\ge0{,}95\). | Mô hình phân phối và mức hiệu chuẩn có đủ tin cậy không? |
| **Tối ưu giá trị kỳ vọng** | Tối thiểu chi phí trung bình dự kiến theo phân phối. | Có che rủi ro hiếm nhưng hậu quả nghiêm trọng không? |

Một ràng buộc xác suất 95% có thể là **ràng buộc cứng trong mô hình xác suất**, nghĩa là phương án phải thỏa bất đẳng thức xác suất theo phân phối **giả định**. Nó **không bảo đảm** mọi lần triển khai thực tế đều thành công 100%, và bảo đảm 95% cũng phụ thuộc độ đúng của mô hình phân phối. Với yêu cầu an toàn tuyệt đối, không được tự ý thay điều kiện cứng bằng một xác suất thành công do mô hình ML đưa ra.

Khi dùng ML, tách dữ liệu huấn luyện/validation/test theo cách phản ánh thời gian và nhóm đối tượng thực tế, kiểm tra sai số theo từng phân khúc, rồi đánh giá kế hoạch trên dữ liệu chưa dùng để tinh chỉnh. Một mô hình thời lượng có sai số trung bình thấp chưa chắc tốt ở những tác vụ có hạn chót chặt; nên đo cả **tỷ lệ vi phạm lịch sau khi vận hành**.

## 10. Đánh giá một bộ lập kế hoạch trong dự án thực tế

### 10.1. Chất lượng phải có nhiều lớp

| Lớp kiểm tra | Câu hỏi |
| --- | --- |
| **Đúng dữ liệu và miền** | Các ca, nguồn lực, thời gian, đơn vị đo và đối tượng có được khai báo đúng không? |
| **Tuân thủ ràng buộc cứng** | Mọi phương án xuất ra có thỏa toàn bộ điều kiện bắt buộc không? |
| **Tối ưu theo mục tiêu công bố** | Điểm mục tiêu có được tính lại độc lập không? Có chứng nhận tối ưu hoặc cận khi chưa tối ưu không? |
| **Đánh đổi mong muốn mềm** | Những ưu tiên nào bị vi phạm? Mức phạt và lý do có chấp nhận được không? |
| **Hiệu năng tính toán** | Thời gian tìm nghiệm đầu tiên, thời gian chứng minh tối ưu, bộ nhớ đỉnh, tỷ lệ timeout? |
| **Khả năng thực thi và khái quát hóa** | Lịch có hoạt động tốt khi dữ liệu mới, nguồn lực thay đổi hoặc dự đoán bị sai không? |

### 10.2. Thiết kế phép thử công bằng

1. **Giữ nguyên tập tình huống và ràng buộc** khi so sánh các thuật toán; ghi phiên bản dữ liệu và tham số mô hình.
2. **So với baseline** dễ giải thích: lịch thủ công hợp lệ, chiến lược xếp việc sớm nhất hoặc nghiệm tham lam có sửa vi phạm.
3. **Báo tỷ lệ tìm nghiệm khả thi** trong cùng giới hạn thời gian/bộ nhớ; không lấy trung bình chi phí chỉ trên các trường hợp giải được rồi bỏ qua trường hợp thất bại.
4. **Báo chất lượng mục tiêu** và khoảng tối ưu (nếu có) trên cùng bài, không so số phạt giữa hai mô hình có trọng số/đơn vị khác nhau như thể chúng là cùng một phép đo.
5. **Kiểm tra tình huống biên**: không có nghiệm, chỉ có một nghiệm, nhiều nghiệm cùng điểm, nhu cầu cao đột biến, dữ liệu thiếu và thay đổi chính sách.
6. **Phân tích độ nhạy**: đổi trọng số mềm, thêm nguồn lực hoặc thay đổi một hạn chót xem lịch thay đổi ra sao. Nếu một thay đổi nhỏ làm lịch đảo lộn mạnh, cần điều tra và trao đổi tác động với người vận hành.

Giới hạn của việc đánh giá cũng phải rõ ràng: một bộ giải có thể tối ưu hoàn hảo trên dữ liệu mô phỏng nhưng hoạt động kém với dữ liệu thực vì mô hình thiếu thời gian di chuyển, thời gian khởi động máy, nghỉ bắt buộc hoặc đặc trưng lịch sử thay đổi.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Cho rằng “quan trọng” đồng nghĩa “cứng”. | Có thể loại quá nhiều nghiệm dù người dùng chấp nhận đánh đổi. | Xác nhận có được phép vi phạm và ai có quyền cho phép. |
| Gộp mọi quy định thành điểm phạt lớn. | Có thể chọn nghiệm vi phạm an toàn khi điểm phạt không đủ. | Ràng buộc cứng phải kiểm tra trực tiếp và độc lập. |
| Tìm một lịch hợp lệ rồi gọi là tối ưu. | Chưa so với phương án tốt hơn hoặc có cận chứng minh. | Phân biệt feasible, optimal và unknown. |
| Thấy vô nghiệm rồi tự bỏ một luật. | Có thể vi phạm chính sách hoặc bỏ sót lỗi dữ liệu. | Khoanh vùng xung đột, xin phê duyệt và ghi phiên bản thay đổi. |
| Dùng trọng số không có đơn vị hoặc không được xác nhận. | Kết quả tối ưu phản ánh ưu tiên ngầm của người viết mã. | Chuẩn hóa và thẩm định mức đánh đổi với chủ bài toán. |
| Nhầm tối ưu từ điển với tổng trọng số. | Một cải thiện lớn ở mức thấp có thể đánh bại ưu tiên mức cao. | Dùng mục tiêu nhiều cấp khi thứ tự là tuyệt đối. |
| Tin kết quả ML là dữ kiện chắc chắn. | Lịch vỡ khi thời lượng, nhu cầu hoặc rủi ro khác dự đoán. | Dùng kịch bản, kiểm tra sai số và giới hạn chấp nhận rủi ro. |
| Đo “nhanh nhất” chỉ trên bài đã giải được. | Thuật toán bỏ dở nhiều bài có thể trông nhanh một cách thiên lệch. | Báo thời gian cùng tỷ lệ giải được và lý do dừng. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Phân loại yêu cầu.** Hãy xác định ràng buộc cứng, mềm hay mục tiêu tối ưu cho từng phát biểu (cần nêu giả định nếu chưa rõ): (a) “mỗi máy xử lý tối đa một công việc cùng lúc”; (b) “nên xếp nhân viên Lan làm ca sáng”; (c) “giảm tổng chi phí vận hành”; (d) “không được vượt ngân sách được phê duyệt”.

**Bài 2 — Tìm nghiệm khả thi.** Với ba công việc A, B, C, ba ca 1–3 và ràng buộc A trước C trên một máy, hãy liệt kê mọi lịch hợp lệ. Vì sao chỉ có ba lịch?

**Bài 3 — Tính tối ưu bằng trọng số.** Từ bảng ưu tiên trong ví dụ, tính điểm phạt của lịch A – C – B và B – A – C; lịch nào tối ưu nếu trọng số là 2, 4, 1?

**Bài 4 — Đổi trọng số.** Nếu mong muốn A ở ca 1 có trọng số 6, còn B = 4 và C = 1, lịch nào có tổng phạt thấp nhất? Tính cụ thể từng phương án.

**Bài 5 — Tối ưu từ điển.** Giữ trọng số 2, 4, 1 nhưng yêu cầu *ưu tiên tuyệt đối trong nhóm mong muốn mềm* cho A ở ca 1; sau đó mới tối thiểu tổng phạt. Lịch được chọn là gì? Có khác kết quả tổng trọng số không?

**Bài 6 — Vô nghiệm hay tối ưu kém?** Bộ lập lịch bổ sung yêu cầu A và B **đều phải** ở ca 1, trong khi chỉ có một máy. Điều gì xảy ra? Có nên tăng điểm phạt của một công việc rồi xuất lịch không?

**Bài 7 — ML hỗ trợ lập kế hoạch.** Một mô hình dự đoán tác vụ sẽ hoàn thành trong 60 phút, nhưng đôi khi cần 90 phút. Vì sao kế hoạch hai tác vụ sát nhau có thể không khả thi khi triển khai? Hãy đề xuất một cách quản lý bất định.

**Bài 8 — Đọc báo cáo bộ giải.** Bộ giải trả về lịch khả thi với chi phí 120, cận dưới 100 rồi hết giờ. Có được báo là “đã tìm nghiệm tối ưu 120” không? Nên báo kết quả như thế nào?

### Đáp án và gợi ý đối chiếu

1. (a) cứng nếu đó là giới hạn máy thực; (b) mềm nếu Lan có thể đổi ca; (c) mục tiêu tối ưu; (d) cứng **nếu** ngân sách là trần tuyệt đối. Nếu một phát biểu còn mơ hồ, phải hỏi chủ bài toán thay vì tự xếp loại.
2. Ba lịch: A – B – C, A – C – B và B – A – C. Trong \(3!=6\) hoán vị, đúng một nửa có A đứng trước C; mỗi công việc dùng một ca riêng.
3. A – C – B: A đúng ca 1 (0), B không ở ca 1 (4), C đúng ca 2 (0), tổng **4**. B – A – C: A phạt 2, B 0, C 1, tổng **3**; B – A – C là tối ưu trong ba lịch khả thi.
4. A – B – C có điểm 5; A – C – B có điểm 4; B – A – C có điểm 7. Chọn **A – C – B** với tổng 4.
5. Chỉ xét các lịch có A ở ca 1 trước, gồm A – B – C và A – C – B; chọn **A – C – B** (4). Kết quả khác tổng trọng số ban đầu vốn chọn B – A – C (3).
6. Bài toán **vô nghiệm** vì \(t_A=t_B=1\) trái với \(t_A\ne t_B\). Không được âm thầm nới yêu cầu cứng; phải báo xung đột, kiểm tra dữ kiện và xin quyết định thay đổi nếu có.
7. Dự đoán 60 phút là ước lượng có sai số, không bảo đảm kết thúc đúng giờ. Có thể kiểm tra thời lượng theo nhiều kịch bản, thêm khoảng đệm hoặc tối ưu robust/chance constraint với mức chấp nhận rủi ro rõ ràng.
8. Chỉ có **nghiệm khả thi 120**; chưa chứng minh tối ưu. Báo khoảng \(100\le J^*\le120\), trạng thái hết thời gian, giới hạn chạy và các chỉ số chất lượng khác. Không gọi nghiệm là tối ưu nếu chưa có chứng nhận.

## Ghi nhớ

- **Ràng buộc cứng** xác định tập phương án hợp lệ; vi phạm một điều kiện cứng là không chấp nhận nghiệm.
- **Ràng buộc mềm** diễn tả mong muốn có thể đánh đổi; mức vi phạm và trọng số phải có ý nghĩa nghiệp vụ.
- **Mục tiêu tối ưu** xếp hạng các phương án trong **tập khả thi**. Tổng trọng số, ưu tiên từ điển và nhiều mục tiêu có thể dẫn tới những quyết định khác nhau.
- **Không có nghiệm** không giống **không tìm được nghiệm kịp thời**; **nghiệm khả thi** cũng không đồng nghĩa **nghiệm tối ưu đã chứng minh**.
- Trong dự án AI/ML thực tế, hãy kết hợp mô hình ràng buộc với dữ liệu và dự đoán một cách có kiểm soát; kiểm tra độc lập tính hợp lệ, phân tích sai số, đánh đổi chi phí và độ bền của kế hoạch trước các tình huống mới.
