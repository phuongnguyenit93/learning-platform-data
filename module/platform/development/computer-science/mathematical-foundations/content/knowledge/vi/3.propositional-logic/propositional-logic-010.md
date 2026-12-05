# Quy tắc suy diễn và tính hợp lệ của lập luận

Logic mệnh đề cung cấp một ngôn ngữ để biểu diễn các khẳng định và cách kết hợp chúng. Khi đã có các giả thiết, ta cần một phương pháp đáng tin cậy để rút ra kết luận. **Quy tắc suy diễn** mô tả những bước suy luận được phép; **tính hợp lệ của lập luận** cho biết kết luận có thực sự được bảo đảm bởi các giả thiết hay không.

Đây là nền tảng cho việc chứng minh tính đúng đắn của chương trình, kiểm tra đặc tả, phân tích điều kiện và xây dựng bộ giải logic. Bài học tập trung vào cách nhận diện tiền đề và kết luận, áp dụng các quy tắc suy diễn phổ biến, kiểm tra tính hợp lệ bằng ngữ nghĩa và phát hiện những lỗi suy luận thường gặp.

## 1. Lập luận gồm tiền đề và kết luận

Một **lập luận** là một chuỗi suy nghĩ trong đó một hoặc nhiều khẳng định được đưa ra làm cơ sở để chấp nhận một khẳng định khác.

- **Tiền đề** (premise) là các khẳng định được giả sử hoặc đã được thiết lập.
- **Kết luận** (conclusion) là khẳng định được suy ra từ các tiền đề.
- **Quy tắc suy diễn** (inference rule) cho biết một dạng chuyển từ tiền đề sang kết luận có bảo toàn tính đúng hay không.

Ví dụ:

1. Nếu một số nguyên chia hết cho 4 thì số đó chẵn.
2. Số nguyên \(n\) chia hết cho 4.
3. Do đó, \(n\) chẵn.

Đặt \(P\): “\(n\) chia hết cho 4” và \(Q\): “\(n\) chẵn”. Lập luận có dạng:

\[
P\Rightarrow Q,\quad P\quad\therefore Q
\]

Ký hiệu \(\therefore\) được đọc là “do đó”. Dòng kết luận được suy ra bằng cách áp dụng quy tắc suy diễn phù hợp cho các tiền đề.

Một lập luận có thể có nhiều tiền đề và nhiều bước trung gian. Để phân tích rõ, hãy đặt tên cho từng mệnh đề đơn, viết lại các tiền đề bằng ký hiệu, rồi ghi rõ kết luận cần chứng minh.

## 2. Tính hợp lệ theo ngữ nghĩa

Một lập luận là **hợp lệ** (valid) khi không có cách gán giá trị đúng hoặc sai nào làm cho tất cả tiền đề đều đúng nhưng kết luận lại sai.

Nói cách khác, một lập luận hợp lệ bảo đảm rằng bất cứ khi nào các tiền đề cùng đúng thì kết luận cũng phải đúng. Tính hợp lệ phụ thuộc vào cấu trúc suy luận, không phụ thuộc vào việc một ví dụ riêng lẻ có vẻ hợp lý hay kết luận tình cờ đúng.

Với các tiền đề \(P_1,P_2,\ldots,P_n\) và kết luận \(C\), lập luận:

\[
P_1,P_2,\ldots,P_n\quad\therefore C
\]

là hợp lệ khi mệnh đề sau là hằng đúng:

\[
(P_1\land P_2\land\cdots\land P_n)\Rightarrow C
\]

Một cách kiểm tra tương đương là tìm xem có dòng nào trong bảng chân trị mà tất cả tiền đề đều đúng còn kết luận sai hay không. Nếu có, dòng đó là **phản ví dụ** cho tính hợp lệ của lập luận. Nếu không có dòng nào như vậy, lập luận hợp lệ.

### Ví dụ kiểm tra bằng bảng chân trị

Xét dạng lập luận:

\[
P\Rightarrow Q,\quad P\quad\therefore Q
\]

Bảng chân trị của hai mệnh đề \(P,Q\) và kéo theo \(P\Rightarrow Q\):

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | Tất cả tiền đề đúng? | Kết luận \(Q\) |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Có | Đúng |
| Đúng | Sai | Sai | Không | Sai |
| Sai | Đúng | Đúng | Không | Đúng |
| Sai | Sai | Đúng | Không | Sai |

Dòng duy nhất mà cả hai tiền đề \(P\Rightarrow Q\) và \(P\) cùng đúng là dòng đầu; ở đó \(Q\) cũng đúng. Vì vậy không có trường hợp tiền đề cùng đúng mà kết luận sai. Lập luận này hợp lệ.

### Hợp lệ, đúng và vững chắc

Cần phân biệt ba khái niệm:

- **Mệnh đề đúng** là mệnh đề có giá trị đúng trong cách diễn giải đang xét.
- **Lập luận hợp lệ** là lập luận có cấu trúc bảo đảm kết luận khi các tiền đề đều đúng.
- **Lập luận vững chắc** (sound) là lập luận hợp lệ và tất cả tiền đề thực sự đúng.

Lập luận hợp lệ có thể bắt đầu từ một tiền đề sai. Khi đó, tính hợp lệ của cấu trúc vẫn được giữ, nhưng lập luận không vững chắc. Ngược lại, một kết luận tình cờ đúng không chứng minh rằng lập luận đã dùng là hợp lệ.

Ví dụ, “Nếu 2 là số lẻ thì 2 lớn hơn 100; 2 là số lẻ; do đó 2 lớn hơn 100” có dạng modus ponens nên hợp lệ về hình thức. Tuy nhiên, tiền đề “2 là số lẻ” sai, nên lập luận không vững chắc.

## 3. Các quy tắc suy diễn cơ bản

Mỗi quy tắc dưới đây là một khuôn mẫu. Các chữ \(P,Q,R\) đại diện cho những mệnh đề bất kỳ. Có thể thay chúng bằng các phát biểu cụ thể miễn là giữ nguyên cấu trúc.

### Modus ponens — khẳng định tiền kiện

\[
\frac{P\Rightarrow Q\qquad P}{Q}
\]

Nếu \(P\) kéo theo \(Q\), và \(P\) đúng, ta kết luận \(Q\) đúng.

Ví dụ:

- Nếu người dùng đã xác thực thì họ được phép xem trang cá nhân.
- Người dùng đã xác thực.
- Vậy người dùng được phép xem trang cá nhân.

Đây là quy tắc thường gặp khi áp dụng một điều kiện đã biết để suy ra hệ quả.

### Modus tollens — phủ định hậu kiện

\[
\frac{P\Rightarrow Q\qquad \neg Q}{\neg P}
\]

Nếu \(P\) kéo theo \(Q\), nhưng \(Q\) sai, thì \(P\) không thể đúng.

Ví dụ:

- Nếu thao tác lưu thành công thì hệ thống hiển thị thông báo hoàn tất.
- Hệ thống không hiển thị thông báo hoàn tất.
- Theo hai tiền đề trên, thao tác lưu không thành công.

Kết luận ở đây dựa trên việc chấp nhận tiền đề kéo theo. Trong hệ thống thực tế, nếu thông báo có thể bị mất vì một nguyên nhân độc lập, tiền đề ban đầu cần được mô hình hóa đầy đủ hơn.

### Tam đoạn luận giả thiết

\[
\frac{P\Rightarrow Q\qquad Q\Rightarrow R}{P\Rightarrow R}
\]

Nếu \(P\) kéo theo \(Q\), và \(Q\) kéo theo \(R\), thì \(P\) kéo theo \(R\).

Ví dụ: nếu một yêu cầu được xác thực thì nó được cấp quyền; nếu yêu cầu được cấp quyền thì nó được xử lý; do đó, nếu yêu cầu được xác thực thì nó được xử lý.

### Tam đoạn luận tuyển

\[
\frac{P\lor Q\qquad \neg P}{Q}
\]

Nếu ít nhất một trong \(P,Q\) đúng và \(P\) sai, thì \(Q\) phải đúng.

Ví dụ: một tác vụ được xử lý bởi worker A hoặc worker B; worker A không xử lý tác vụ; do đó worker B xử lý tác vụ, với giả thiết ban đầu rằng hai khả năng đó bao quát các lựa chọn.

### Quy tắc hội

\[
\frac{P\qquad Q}{P\land Q}
\]

Khi đã có cả \(P\) và \(Q\), ta có thể kết hợp chúng thành \(P\land Q\).

### Quy tắc rút gọn

\[
\frac{P\land Q}{P}
\qquad
\frac{P\land Q}{Q}
\]

Từ một mệnh đề hội, có thể lấy ra từng thành phần. Nếu biết tài khoản đang hoạt động và người dùng đã xác thực, ta có thể riêng rẽ kết luận tài khoản đang hoạt động hoặc người dùng đã xác thực.

### Quy tắc thêm

\[
\frac{P}{P\lor Q}
\]

Nếu \(P\) đúng thì \(P\lor Q\) đúng, bất kể giá trị của \(Q\). Quy tắc này không cho phép kết luận riêng \(Q\).

### Quy tắc phân giải

\[
\frac{P\lor Q\qquad \neg P\lor R}{Q\lor R}
\]

Nếu \(P\) đúng thì tiền đề thứ hai buộc \(R\) đúng; nếu \(P\) sai thì tiền đề thứ nhất buộc \(Q\) đúng. Trong cả hai trường hợp, \(Q\lor R\) đều đúng. Quy tắc phân giải là nền tảng của nhiều thuật toán giải bài toán thỏa mãn logic mệnh đề (SAT).

## 4. Kết hợp nhiều bước suy diễn

Một chứng minh thường cần nhiều quy tắc nối tiếp nhau. Mỗi dòng mới phải được suy ra từ các tiền đề hoặc những dòng đã chứng minh trước đó.

Ví dụ, cho các tiền đề:

\[
P\Rightarrow Q,\quad Q\Rightarrow R,\quad P
\]

Ta có thể trình bày chứng minh theo từng dòng:

| Dòng | Mệnh đề | Lý do |
|---|---|---|
| 1 | \(P\Rightarrow Q\) | Tiền đề |
| 2 | \(Q\Rightarrow R\) | Tiền đề |
| 3 | \(P\) | Tiền đề |
| 4 | \(Q\) | Modus ponens từ dòng 1 và 3 |
| 5 | \(R\) | Modus ponens từ dòng 2 và 4 |

Vì vậy, \(R\) được suy ra từ ba tiền đề. Việc ghi rõ lý do ở mỗi dòng giúp người đọc kiểm tra được toàn bộ chuỗi suy luận.

Một cách khác là kết hợp hai tiền đề kéo theo bằng tam đoạn luận giả thiết để có \(P\Rightarrow R\), sau đó dùng modus ponens với \(P\). Hai cách trình bày đều hợp lệ.

### Ví dụ về nhiều điều kiện

Giả sử một chương trình có các quy tắc:

- Nếu đầu vào hợp lệ thì bộ xử lý được gọi: \(P\Rightarrow Q\).
- Nếu bộ xử lý được gọi thì kết quả được tạo: \(Q\Rightarrow R\).
- Đầu vào hợp lệ: \(P\).

Từ \(P\Rightarrow Q\) và \(P\), suy ra \(Q\). Từ \(Q\Rightarrow R\) và \(Q\), suy ra \(R\). Kết luận là kết quả được tạo.

Nếu bỏ tiền đề \(P\), ta vẫn có thể kết luận điều kiện \(P\) đủ để tạo ra \(R\), tức \(P\Rightarrow R\), nhưng chưa thể kết luận \(R\) đã xảy ra trong một lần chạy cụ thể.

## 5. Những dạng suy luận không hợp lệ

Một lỗi phổ biến là dùng một khuôn mẫu trông giống quy tắc đúng nhưng thay sai vị trí tiền đề hoặc phủ định.

### Khẳng định hậu kiện

Dạng sai:

\[
\frac{P\Rightarrow Q\qquad Q}{P}
\]

Từ việc \(Q\) đúng không thể kết luận \(P\) đúng, vì \(Q\) có thể đúng do một nguyên nhân khác.

Phản ví dụ:

- Nếu trời mưa thì mặt đường ướt.
- Mặt đường ướt.
- Kết luận: trời mưa.

Mặt đường có thể ướt vì được tưới nước. Do đó, hai tiền đề không bảo đảm kết luận.

### Phủ định tiền kiện

Dạng sai:

\[
\frac{P\Rightarrow Q\qquad \neg P}{\neg Q}
\]

Việc \(P\) không xảy ra không có nghĩa là \(Q\) cũng không xảy ra. \(Q\) có thể được tạo ra bởi một điều kiện khác.

Phản ví dụ:

- Nếu người dùng đăng nhập bằng mật khẩu thì họ được xác thực.
- Người dùng không đăng nhập bằng mật khẩu.
- Kết luận: người dùng không được xác thực.

Người dùng vẫn có thể được xác thực bằng khóa bảo mật hoặc phương thức khác. Vì vậy kết luận không được bảo đảm.

### Dùng phản ví dụ để kiểm tra

Để bác bỏ một khuôn mẫu suy luận, chỉ cần tìm một cách gán giá trị sao cho mọi tiền đề đều đúng nhưng kết luận sai.

Với khẳng định hậu kiện, chọn \(P=\text{Sai}\), \(Q=\text{Đúng}\):

- \(P\Rightarrow Q\) đúng.
- \(Q\) đúng.
- \(P\) sai.

Với phủ định tiền kiện, cũng chọn \(P=\text{Sai}\), \(Q=\text{Đúng}\):

- \(P\Rightarrow Q\) đúng.
- \(\neg P\) đúng.
- \(\neg Q\) sai.

Chỉ một dòng phản ví dụ đã đủ chứng minh dạng suy luận không hợp lệ.

## 6. Kiểm tra tính hợp lệ bằng các phương pháp

Có nhiều cách kiểm tra một lập luận. Nên chọn phương pháp phù hợp với số lượng mệnh đề và mục tiêu chứng minh.

### Dùng bảng chân trị

Liệt kê mọi cách gán Đúng/Sai cho các mệnh đề đơn, sau đó kiểm tra các tiền đề và kết luận ở từng dòng. Với \(n\) mệnh đề đơn, bảng đầy đủ có \(2^n\) dòng.

Lập luận hợp lệ khi không có dòng nào mà tất cả tiền đề đúng và kết luận sai. Phương pháp này trực quan, thích hợp với số lượng mệnh đề nhỏ; số dòng tăng theo hàm mũ khi số mệnh đề tăng.

### Dùng phản ví dụ

Nếu nghi ngờ một lập luận không hợp lệ, hãy tìm cách gán giá trị làm tất cả tiền đề đúng và kết luận sai. Không cần liệt kê toàn bộ bảng chân trị nếu đã tìm được một dòng như vậy.

Ví dụ, với \(P\Rightarrow Q,Q\therefore P\), cách gán \(P=\text{Sai},Q=\text{Đúng}\) là phản ví dụ ngay lập tức.

### Dùng phép biến đổi tương đương

Có thể biến đổi mệnh đề:

\[
(P_1\land\cdots\land P_n)\Rightarrow C
\]

theo các luật tương đương logic. Nếu rút gọn được thành hằng đúng, lập luận hợp lệ. Nếu biểu thức có thể sai, một cách gán làm nó sai cho biết lập luận không hợp lệ.

Ví dụ, với modus ponens:

\[
((P\Rightarrow Q)\land P)\Rightarrow Q
\]

Ta dùng \(P\Rightarrow Q\equiv\neg P\lor Q\):

\[
((\neg P\lor Q)\land P)\Rightarrow Q
\]

Khi \(P\) đúng, vế trái của phép kéo theo yêu cầu \(Q\) đúng; khi \(P\) sai, tiền đề kết hợp sai nên phép kéo theo vẫn đúng. Biểu thức là hằng đúng.

### Dùng chuỗi quy tắc suy diễn

Nếu tiền đề đã ở dạng thuận tiện, có thể chỉ ra từng bước áp dụng modus ponens, modus tollens hoặc quy tắc khác. Đây thường là cách trình bày ngắn gọn cho chứng minh có cấu trúc rõ.

## 7. Phân biệt tương đương logic và suy diễn

Hai mệnh đề \(P,Q\) **tương đương logic** khi chúng có cùng giá trị chân lý trong mọi cách gán:

\[
P\Leftrightarrow Q
\]

Một quy tắc suy diễn hợp lệ chỉ yêu cầu kết luận được bảo đảm khi các tiền đề đúng. Vì vậy, không nên nhầm phép biến đổi tương đương của một mệnh đề với việc suy ra một mệnh đề yếu hơn hoặc mạnh hơn từ các giả thiết.

Một số tương đương thường dùng:

\[
P\Rightarrow Q\equiv\neg P\lor Q
\]

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q
\]

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q
\]

\[
P\Rightarrow Q\equiv\neg Q\Rightarrow\neg P
\]

Biểu thức cuối cho biết mệnh đề kéo theo tương đương với phản đảo của nó. Điều này giải thích vì sao modus tollens là một quy tắc hợp lệ.

## 8. Ứng dụng trong khoa học máy tính

### Điều kiện trong chương trình

Một điều kiện trong câu lệnh rẽ nhánh có thể được xem như một mệnh đề logic. Nếu chương trình kiểm tra \(P\) và nhánh đó chỉ thực thi khi \(P\) đúng, các kết luận bên trong nhánh có thể dựa trên \(P\) cùng các quy tắc đã biết.

Ví dụ, giả sử:

- \(P\): n chia hết cho 4.
- \(Q\): n chia hết cho 2.
- Ta đã biết với số nguyên, \(P\Rightarrow Q\).

Khi chương trình kiểm tra \(P\) thành công, có thể suy ra \(Q\). Đây là modus ponens. Lập luận này giúp chứng minh một thuộc tính của dữ liệu trong nhánh xử lý.

### Tiền điều kiện và hậu điều kiện

Khi mô tả một hàm, tiền điều kiện nói về những gì phải đúng trước khi gọi hàm; hậu điều kiện nói về điều hàm bảo đảm sau khi thực thi thành công. Lập luận hợp lệ giúp nối tiền điều kiện, các bước xử lý và hậu điều kiện.

Ví dụ, nếu tiền điều kiện là \(P\), và ta chứng minh được \(P\Rightarrow Q\), thì \(Q\) được bảo đảm sau bước tương ứng. Mỗi bước trong chứng minh cần dựa trên giả thiết hoặc kết quả đã được thiết lập.

### Phân tích luồng điều khiển

Khi một chương trình có nhiều nhánh, mỗi nhánh bổ sung giả thiết về điều kiện đã kiểm tra. Nếu nhánh else được thực hiện sau khi điều kiện \(P\) sai, ta có thêm \(\neg P\) trong phạm vi nhánh đó. Có thể dùng thông tin này để loại trừ trạng thái không thể xảy ra.

Tuy nhiên, kết luận chỉ đúng khi mô hình hóa đầy đủ các điều kiện và ngữ nghĩa của chương trình. Những tác động bên ngoài, lỗi đồng thời, dữ liệu thay đổi hoặc ngoại lệ có thể làm các giả thiết ban đầu không còn đúng.

### SAT và quy tắc phân giải

Trong bài toán SAT, ta hỏi liệu có cách gán Đúng/Sai làm một công thức logic mệnh đề đúng hay không. Nhiều bộ giải chuyển công thức về dạng chuẩn hội (CNF): toàn bộ công thức là một hội của các mệnh đề tuyển (clause), và mỗi mệnh đề tuyển là một tuyển của các literal (mệnh đề đơn hoặc phủ định của mệnh đề đơn).

Quy tắc phân giải cho phép kết hợp:

\[
(P\lor Q),\quad(\neg P\lor R)
\quad\therefore\quad(Q\lor R)
\]

Lặp lại việc phân giải có thể giúp phát hiện mâu thuẫn hoặc thu hẹp các lựa chọn. Nếu suy ra mệnh đề rỗng, hệ ràng buộc không thể thỏa mãn. Đây là một ý tưởng quan trọng trong các bộ giải logic và kiểm tra mô hình.

## 9. Quy trình đánh giá một lập luận

Khi gặp một lập luận trong bài toán hoặc đặc tả, hãy thực hiện các bước sau:

1. **Xác định mệnh đề đơn.** Đặt ký hiệu cho từng khẳng định để tránh nhầm các câu có nội dung gần nhau.
2. **Tách tiền đề và kết luận.** Ghi chính xác điều đã cho và điều cần suy ra.
3. **Chuẩn hóa cấu trúc.** Dùng các ký hiệu \(\neg,\land,\lor,\Rightarrow,\Leftrightarrow\) và dấu ngoặc để thể hiện thứ tự kết hợp.
4. **Chọn cách kiểm tra.** Dùng quy tắc suy diễn, bảng chân trị, phép biến đổi tương đương hoặc tìm phản ví dụ.
5. **Kiểm tra từng bước.** Mỗi kết luận trung gian phải có lý do rõ ràng và chỉ dựa trên tiền đề hoặc dòng đã chứng minh.
6. **Đánh giá tiền đề.** Sau khi xác nhận tính hợp lệ, kiểm tra xem các tiền đề có đúng trong tình huống thực tế hay không để xác định lập luận có vững chắc.

## 10. Tự kiểm tra

**Bài 1.** Từ \(P\Rightarrow Q\) và \(P\), suy ra \(Q\) bằng quy tắc nào?

Đáp án: modus ponens.

**Bài 2.** Từ \(P\Rightarrow Q\) và \(\neg Q\), có thể suy ra điều gì?

Đáp án: \(\neg P\), theo modus tollens.

**Bài 3.** Lập luận “Nếu máy chủ hoạt động thì API phản hồi. API phản hồi. Vậy máy chủ hoạt động” có hợp lệ không?

Không. Đây là lỗi khẳng định hậu kiện. API có thể phản hồi từ một máy chủ khác hoặc một bộ nhớ đệm. Có thể gán \(P=\text{Sai},Q=\text{Đúng}\), khi đó hai tiền đề đúng nhưng kết luận sai.

**Bài 4.** Cho \(P\Rightarrow Q\), \(Q\Rightarrow R\) và \(P\). Hãy suy ra \(R\).

Áp dụng modus ponens cho hai tiền đề đầu và \(P\), suy ra \(Q\). Sau đó áp dụng modus ponens cho \(Q\Rightarrow R\) và \(Q\), suy ra \(R\).

**Bài 5.** Một lập luận hợp lệ có nhất thiết là lập luận vững chắc không?

Không. Lập luận vững chắc phải vừa hợp lệ vừa có tất cả tiền đề đúng. Lập luận hợp lệ có thể chứa tiền đề sai.

Quy tắc suy diễn cung cấp những bước lập luận có thể kiểm tra; tính hợp lệ bảo đảm rằng kết luận được các tiền đề nâng đỡ về mặt logic. Khi phân biệt được cấu trúc hợp lệ với độ đúng của tiền đề, ta có thể xây dựng chứng minh rõ ràng và đánh giá đáng tin cậy các điều kiện trong chương trình máy tính.
