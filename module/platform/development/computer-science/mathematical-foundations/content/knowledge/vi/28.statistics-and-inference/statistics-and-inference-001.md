# Tổng thể, mẫu và cơ chế thu thập dữ liệu

Một bảng log có một triệu dòng chưa chắc cho biết trải nghiệm của một triệu người dùng. Một cuộc khảo sát có rất nhiều phản hồi chưa chắc đại diện cho những người không phản hồi. Trước khi tính trung bình, tỷ lệ hoặc một khoảng bất định, cần biết dữ liệu đã được tạo ra và được giữ lại như thế nào.

**Tổng thể** xác định những đối tượng mà ta muốn nói tới. **Mẫu** là phần dữ liệu được quan sát để trả lời câu hỏi đó. **Cơ chế thu thập** nối hai bên và quyết định liệu một suy luận từ mẫu có cơ sở hay không.

Bài học xây dựng ngôn ngữ và mô hình toán học cho quá trình này, đặc biệt trong dữ liệu phần mềm, đo hiệu năng và phân tích thuật toán. Mục tiêu là xác định đúng đại lượng cần học từ dữ liệu trước khi áp dụng công thức thống kê.

## 1. Bắt đầu từ câu hỏi và tổng thể mục tiêu

Tổng thể mục tiêu là tập đối tượng hoặc quá trình mà kết luận hướng tới. Nó phải được mô tả đủ rõ về:

- Loại đối tượng.
- Phạm vi thời gian.
- Điều kiện được tính vào tổng thể.
- Đại lượng cần đo trên mỗi đối tượng.

Ví dụ, “tỷ lệ lỗi của hệ thống” còn mơ hồ. Một câu hỏi rõ hơn là:

> Trong tất cả yêu cầu gửi tới dịch vụ A trong ngày D, tỷ lệ yêu cầu không hoàn thành thành công trong thời hạn 2 giây là bao nhiêu?

Ở đây, đơn vị là yêu cầu, phạm vi là một dịch vụ trong một ngày và điều kiện lỗi đã có thời hạn cụ thể.

Nếu câu hỏi đổi thành “tỷ lệ người dùng có ít nhất một yêu cầu lỗi trong ngày”, đơn vị và đại lượng đều thay đổi. Một người dùng có nhiều yêu cầu không được đếm như nhiều người dùng riêng biệt.

### 1.1. Tổng thể hữu hạn và mô hình quá trình

Có hai cách đặt vấn đề thường gặp:

| Cách đặt vấn đề | Ví dụ | Điều cần suy luận |
|---|---|---|
| Tổng thể hữu hạn cố định | Toàn bộ yêu cầu của một ngày đã kết thúc | Một thuộc tính của tập yêu cầu đó |
| Phân phối hoặc quá trình sinh dữ liệu | Cơ chế tạo yêu cầu trong một điều kiện vận hành | Tham số của mô hình và khả năng áp dụng cho quan sát mới |

Ngay cả khi đã đọc hết log của một ngày, ta chưa tự biết chính xác tỷ lệ lỗi của ngày mai. Chuyển từ một tập hữu hạn sang một quá trình hoặc thời gian khác cần giả thiết bổ sung về tính đại diện và sự thay đổi của hệ thống.

## 2. Đơn vị quan sát, đơn vị lấy mẫu và đơn vị phân tích

Ba khái niệm có thể trùng nhau, nhưng không phải luôn luôn:

- **Đơn vị lấy mẫu:** đối tượng được cơ chế chọn trực tiếp.
- **Đơn vị quan sát:** đối tượng mà phép đo hoặc bản ghi mô tả.
- **Đơn vị phân tích:** đối tượng mà câu hỏi thống kê xem là một đơn vị.

Ví dụ, chọn ngẫu nhiên một số máy chủ, lấy mọi log trên các máy đó, rồi phân tích lỗi theo yêu cầu:

- Máy chủ là đơn vị lấy mẫu ở bước đầu.
- Yêu cầu là đơn vị quan sát và đơn vị phân tích.
- Những yêu cầu trên cùng máy có thể phụ thuộc do chung điều kiện vận hành.

Không được tự coi mọi dòng log là một quan sát độc lập chỉ vì chúng nằm trên các dòng khác nhau.

### 2.1. Một đối tượng có thể tạo nhiều bản ghi

Một yêu cầu logic có thể sinh ba lần thử và nhiều dòng log. Nếu mục tiêu là tỷ lệ yêu cầu logic thất bại, phải có quy tắc nối các bản ghi và xác định trạng thái cuối cùng của từng yêu cầu.

Nếu mục tiêu là tỷ lệ từng lần thử thất bại, mỗi lần thử lại là một đơn vị khác. Hai tỷ lệ không thể thay thế cho nhau.

Việc gộp, khử trùng lặp hoặc chọn một bản ghi đại diện là một phần của định nghĩa phép đo, không chỉ là thao tác kỹ thuật sau cùng.

## 3. Tổng thể mục tiêu, khung lấy mẫu và mẫu quan sát

**Khung lấy mẫu** là tập hoặc danh sách đối tượng mà quy trình thực tế có thể chọn.

Giả sử muốn khảo sát mọi người dùng hoạt động trong tháng. Nếu danh sách chỉ gồm những người đã đăng ký nhận email, khung lấy mẫu không bao phủ toàn bộ tổng thể mục tiêu.

Có thể biểu diễn quy trình:

```mermaid
graph LR
    T[Tổng thể mục tiêu] --> F[Khung lấy mẫu]
    F --> S[Mẫu được chọn]
    S --> O[Đối tượng có dữ liệu quan sát]
    O --> A[Dữ liệu được giữ để phân tích]
```

Mỗi bước có thể làm thay đổi thành phần dữ liệu:

- Khung thiếu một nhóm đối tượng.
- Quy tắc chọn ưu tiên một số nhóm.
- Một số đối tượng không phản hồi hoặc không được ghi nhận.
- Bộ lọc phân tích loại bỏ một số bản ghi.

Vì vậy mẫu được chọn ban đầu và dữ liệu cuối cùng không nhất thiết cùng một tập.

### 3.1. Phạm vi bao phủ ảnh hưởng khả năng suy luận

Nếu một nhóm có xác suất được quan sát bằng 0, dữ liệu không cung cấp trực tiếp thông tin về đại lượng trong nhóm đó. Không thể sửa thiếu bao phủ chỉ bằng tăng số mẫu trong những nhóm đã có mặt.

Muốn suy luận về nhóm bị thiếu, phải bổ sung dữ liệu hoặc đưa ra giả thiết ngoại suy rõ ràng. Một phép tính chính xác trên khung lấy mẫu vẫn có thể không trả lời câu hỏi về tổng thể mục tiêu rộng hơn.

## 4. Tham số tổng thể và thống kê mẫu

Xét một tổng thể hữu hạn gồm \(N\ge1\) đơn vị, có giá trị cố định:

\[
y_1,y_2,\ldots,y_N.
\]

Trung bình tổng thể là:

\[
\mu_N=\frac1N\sum_{i=1}^{N}y_i.
\]

Nếu \(y_i\in\{0,1\}\) chỉ báo một thuộc tính, \(\mu_N\) chính là tỷ lệ đơn vị có thuộc tính đó.

Chọn mẫu gồm \(n\ge1\) đơn vị, có các giá trị quan sát \(x_1,\ldots,x_n\). Trung bình mẫu là:

\[
\overline x=\frac1n\sum_{j=1}^{n}x_j.
\]

| Khái niệm | Vai trò |
|---|---|
| Tham số tổng thể | Đại lượng mục tiêu, như \(\mu_N\), cố định trong mô hình tổng thể hữu hạn |
| Ước lượng trước quan sát | Một hàm của mẫu ngẫu nhiên, ví dụ \(\overline X\) |
| Giá trị ước lượng sau quan sát | Con số tính được từ mẫu cụ thể, ví dụ \(\overline x\) |

Một mẫu khác có thể cho một giá trị \(\overline x\) khác dù tổng thể không đổi. Sự thay đổi đó là cơ sở của bất định do lấy mẫu.

Trong mô hình phân phối, tham số tương ứng có thể là \(\mu=\mathbb E[Y]\) hoặc \(p=P(Y=1)\). Phải xác định đang nói về tham số hữu hạn hay tham số của một quá trình sinh dữ liệu.

## 5. Lấy mẫu ngẫu nhiên đơn giản không hoàn lại

Một mẫu ngẫu nhiên đơn giản kích thước \(n\), với \(1\le n\le N\), được chọn sao cho mọi tập con gồm \(n\) đơn vị có cùng xác suất:

\[
\frac1{\binom Nn}.
\]

Đây là một thiết kế lấy mẫu xác suất cụ thể. Không chỉ nói “chọn ngẫu nhiên” mà cần biết những mẫu nào có thể xuất hiện và xác suất của chúng.

### 5.1. Trung bình mẫu không chệch

Gọi \(I_i=1\) nếu đơn vị \(i\) được chọn, bằng 0 nếu không. Với mẫu đều kích thước \(n\):

\[
P(I_i=1)=\frac nN.
\]

Trung bình mẫu có thể viết:

\[
\overline X=\frac1n\sum_{i=1}^{N}I_i y_i.
\]

Vì \(y_i\) là giá trị cố định của tổng thể, tuyến tính cho:

\[
\begin{aligned}
\mathbb E[\overline X]
&=\frac1n\sum_{i=1}^{N}y_i\mathbb E[I_i]\\
&=\frac1n\sum_{i=1}^{N}y_i\frac nN\\
&=\mu_N.
\end{aligned}
\]

Kỳ vọng ở đây được lấy theo sự ngẫu nhiên của **thiết kế chọn mẫu**, không phải vì từng \(y_i\) phải là một biến ngẫu nhiên của một mô hình quần thể khác.

Không chệch nghĩa là trung bình của ước lượng qua các mẫu có thể được chọn bằng tham số mục tiêu. Nó không có nghĩa từng mẫu đều cho đúng tham số.

### 5.2. Các quan sát không độc lập

Không hoàn lại tạo phụ thuộc giữa việc chọn các đơn vị. Khi một đơn vị đã vào mẫu, nó không thể được chọn lần nữa.

Đặt phương sai tổng thể theo mẫu số \(N\):

\[
\sigma_N^2=\frac1N\sum_{i=1}^{N}(y_i-\mu_N)^2.
\]

Với \(N>1\), phương sai trung bình mẫu là:

\[
\boxed{
\operatorname{Var}(\overline X)
=\frac{\sigma_N^2}{n}\frac{N-n}{N-1}.
}
\]

Hệ số hữu hạn làm phương sai giảm khi tỷ lệ lấy mẫu lớn. Nếu lấy toàn bộ tổng thể, trung bình mẫu bằng đúng trung bình tổng thể, nên phương sai lấy mẫu bằng 0.

Điều này không loại trừ sai số đo lường hoặc sai định nghĩa tổng thể; nó chỉ nói bất định do chọn một phần tổng thể đã hết.

## 6. Lấy mẫu độc lập từ một phân phối

Một mô hình khác giả sử:

\[
X_1,\ldots,X_n\text{ độc lập cùng phân phối},
\]

với kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\). Khi đó:

\[
\mathbb E[\overline X]=\mu,
\qquad
\operatorname{Var}(\overline X)=\frac{\sigma^2}{n}.
\]

Không có hệ số hiệu chỉnh quần thể hữu hạn, vì mô hình không lấy bớt các đơn vị khỏi một quần thể cố định theo thiết kế không hoàn lại.

Có thể chọn có hoàn lại từ một tập hữu hạn để tạo các lượt độc lập theo thiết kế. Nhưng dữ liệu vận hành theo thời gian không tự là các lượt độc lập chỉ vì chúng được thu thập liên tiếp.

### 6.1. Vì sao cần ghi rõ mô hình?

Hai công thức phương sai khác nhau không mâu thuẫn. Chúng phản ánh hai cơ chế khác nhau:

- Một tổng thể cố định được lấy mẫu không hoàn lại.
- Những quan sát độc lập theo một phân phối chung.

Khi lấy một phần nhỏ của tổng thể lớn, công thức độc lập có thể gần công thức hữu hạn. Nếu lấy gần hết tổng thể, sự khác biệt có thể rất lớn.

## 7. Lấy mẫu xác suất có thể dùng xác suất chọn không bằng nhau

Lấy mẫu xác suất không bắt buộc mọi đơn vị có cùng xác suất vào mẫu. Điều quan trọng là thiết kế được xác định và xác suất chọn liên quan được biết hoặc tính được.

Gọi:

\[
\pi_i=P(I_i=1)>0
\]

là xác suất đơn vị \(i\) xuất hiện trong mẫu. Khi các \(\pi_i\) được biết đúng, một ước lượng tổng là:

\[
\widehat T=\sum_{i=1}^{N}\frac{I_i y_i}{\pi_i}.
\]

Tuyến tính cho:

\[
\mathbb E[\widehat T]
=\sum_i\frac{y_i}{\pi_i}\mathbb E[I_i]
=\sum_i y_i.
\]

Đó là nguyên tắc trọng số nghịch đảo xác suất được chọn. Nếu biết \(N\), \(\widehat T/N\) là một ước lượng không chệch của trung bình tổng thể trong thiết kế này.

Không cần các \(I_i\) độc lập để chứng minh kỳ vọng trên. Tuy nhiên, tính phương sai còn cần thông tin về việc các đơn vị được chọn cùng nhau.

### Giới hạn của điều chỉnh trọng số

- Nếu \(\pi_i=0\), công thức không dùng được cho đơn vị đó.
- Nếu xác suất chọn bị ghi sai, tính không chệch không còn được suy ra.
- Trọng số rất lớn có thể làm ước lượng biến động mạnh.
- Trọng số chỉ xử lý cơ chế được mô hình hóa; không tự sửa sai số đo hoặc biến bị định nghĩa sai.

Một trọng số do suy đoán không có cùng vai trò với xác suất chọn được bảo đảm bởi thiết kế.

## 8. Ví dụ cơ cấu mẫu làm thay đổi tỷ lệ tổng hợp

Giả sử tổng thể cố định có 2.000 yêu cầu:

| Nhóm | Số yêu cầu | Số lỗi | Tỷ lệ lỗi |
|---|---:|---:|---:|
| Nhóm A | 500 | 50 | 10% |
| Nhóm B | 1.500 | 30 | 2% |
| Tổng | 2.000 | 80 | 4% |

Tỷ lệ lỗi tổng thể:

\[
p=0{,}25\times0{,}10+0{,}75\times0{,}02=0{,}04.
\]

Bây giờ xét một cơ chế chọn mẫu gồm 75% yêu cầu nhóm A và 25% nhóm B, đồng thời giả sử việc chọn trong từng nhóm không làm đổi tỷ lệ lỗi kỳ vọng của nhóm.

Tỷ lệ lỗi mẫu kỳ vọng là:

\[
0{,}75\times0{,}10+0{,}25\times0{,}02=0{,}08.
\]

Nếu lấy trung bình không trọng số trên các bản ghi của mẫu này để đại diện tổng thể, kết quả kỳ vọng là 8%, cao gấp đôi tỷ lệ 4% cần hỏi.

Không có lỗi cộng nhân ở đây. Sai khác đến từ cơ cấu chọn mẫu khác cơ cấu tổng thể.

### 8.1. Chuẩn hóa theo trọng số tổng thể

Nếu biết trọng số tổng thể và có ước lượng đáng tin cậy cho tỷ lệ trong từng nhóm, có thể kết hợp:

\[
\widehat p
=0{,}25\widehat p_A+0{,}75\widehat p_B.
\]

Việc này không có nghĩa mọi mẫu hữu hạn sẽ khôi phục đúng 4%. Các tỷ lệ nhóm vẫn có bất định do lấy mẫu. Nó sửa cách tổng hợp theo nhóm trong phạm vi các giả thiết đã nêu.

Nếu cơ chế còn ưu tiên các yêu cầu lỗi ngay bên trong mỗi nhóm, chỉ sửa tỷ lệ nhóm chưa đủ. Phải mô hình hóa thêm sự chọn lọc trong nhóm.

## 9. Những cách thu thập thường gặp và ý nghĩa thống kê

### 9.1. Lấy mẫu phân tầng

Chia tổng thể thành các tầng rời nhau, bao phủ toàn bộ, rồi lấy mẫu trong mỗi tầng. Ví dụ, phân tầng theo khu vực hoặc loại dịch vụ.

Có thể lấy nhiều hơn ở một tầng hiếm để đo tầng đó chính xác hơn. Khi tổng hợp về toàn thể, cần dùng trọng số phù hợp với quy mô tầng và thiết kế.

### 9.2. Lấy mẫu theo cụm

Chọn một số cụm, chẳng hạn máy chủ hoặc ngày vận hành, rồi thu thập nhiều đơn vị trong cụm. Cách này có thể thuận tiện, nhưng các đơn vị trong cùng cụm thường chia sẻ điều kiện chung.

Số dòng lớn trong một vài cụm không nhất thiết cung cấp lượng thông tin tương đương cùng số dòng trải trên nhiều cụm độc lập.

### 9.3. Lấy mẫu hệ thống

Chọn theo khoảng cách cố định, chẳng hạn mỗi bản ghi thứ 100 sau một điểm bắt đầu. Cần xem thứ tự dữ liệu có chu kỳ trùng với quy tắc chọn không.

Nếu cứ mỗi 100 dòng có một loại sự kiện đặc biệt, quy tắc chọn có thể lấy quá nhiều hoặc bỏ hết loại đó. Có điểm bắt đầu ngẫu nhiên là một thành phần thiết kế hữu ích, nhưng vẫn cần phân tích đúng cấu trúc và đại lượng mục tiêu.

### 9.4. Lấy mẫu thuận tiện và tự nguyện

Dữ liệu dễ truy cập hoặc người tự chọn tham gia có thể khác tổng thể. Ví dụ, chỉ khảo sát những người bấm vào thông báo có thể ưu tiên người quan tâm mạnh tới chủ đề.

Không nên dùng công thức sai số của mẫu ngẫu nhiên đơn giản như thể cơ chế chọn đã được bảo đảm, nếu thực tế không có thiết kế đó.

## 10. Cơ chế ghi nhận cũng là một cơ chế chọn

Một yêu cầu có được gửi tới hệ thống chưa chắc có bản ghi trong bảng phân tích. Các lý do có thể gồm:

- Chỉ ghi log một tỷ lệ yêu cầu.
- Chỉ ghi đầy đủ khi xử lý thành công.
- Mất log khi thành phần thu thập quá tải.
- Loại bản ghi thiếu trường đo.
- Giữ lại các yêu cầu có độ trễ vượt ngưỡng để điều tra.

Gọi \(R=1\) là bản ghi được quan sát, \(Y=1\) là yêu cầu có thuộc tính cần khảo sát. Tỷ lệ trong dữ liệu quan sát mô tả:

\[
P(Y=1\mid R=1),
\]

trong khi mục tiêu có thể là:

\[
P(Y=1).
\]

Hai đại lượng chỉ bằng nhau dưới những điều kiện phù hợp, chẳng hạn việc được quan sát độc lập với thuộc tính theo mô hình đang xét. Không suy ra sự bằng nhau chỉ vì số bản ghi quan sát rất lớn.

### 10.1. Bỏ dòng thiếu dữ liệu có thể đổi câu hỏi

Nếu các yêu cầu hết thời gian chờ thường không có trường thời gian hoàn thành, việc bỏ mọi dòng thiếu trường đó sẽ làm mẫu còn lại thiên về yêu cầu hoàn thành.

Trung bình thời gian trên dữ liệu còn lại khi ấy mô tả nhóm có giá trị được ghi, chưa chắc mô tả toàn bộ yêu cầu ban đầu.

Cần quyết định cách biểu diễn thời gian chờ, bị hủy và chưa hoàn thành trước khi tính thống kê, thay vì mặc nhiên coi chúng là dữ liệu có thể xóa mà không ảnh hưởng kết luận.

## 11. Sai số ngẫu nhiên, sai lệch chọn mẫu và sai số đo

Ba nguồn bất định hoặc sai lệch cần phân biệt:

| Nguồn | Ví dụ | Tăng cỡ mẫu có tự giải quyết không? |
|---|---|---|
| Biến động do lấy mẫu | Hai mẫu ngẫu nhiên hợp lệ cho hai trung bình khác nhau | Có thể giảm trong thiết kế phù hợp |
| Sai lệch chọn mẫu | Bỏ sót nhóm thường gặp lỗi | Không tự sửa nếu cơ chế chọn vẫn lệch |
| Sai số đo hoặc định nghĩa | Gộp nhiều lần thử thành nhiều yêu cầu riêng | Không tự sửa khi quy tắc đo vẫn sai |

Nếu một ước lượng \(\widehat\theta\) có mômen cần thiết hữu hạn, sai số bình phương trung bình phân rã thành:

\[
\mathbb E[(\widehat\theta-\theta)^2]
=\operatorname{Var}(\widehat\theta)
+(\mathbb E[\widehat\theta]-\theta)^2.
\]

Số hạng thứ hai là bình phương độ chệch. Một ước lượng có thể tập trung rất chặt quanh một giá trị sai nếu phương sai nhỏ nhưng độ chệch không nhỏ.

Đây là lý do “có thêm dữ liệu” và “có dữ liệu phù hợp hơn” là hai yêu cầu khác nhau trong một quy trình suy luận.

## 12. Lấy mẫu ngẫu nhiên khác với phân nhóm ngẫu nhiên

Hai thao tác thường bị nhầm:

- **Lấy mẫu ngẫu nhiên:** chọn ai hoặc đơn vị nào vào nghiên cứu.
- **Phân nhóm ngẫu nhiên:** với các đơn vị đã tham gia, quyết định ai nhận phương án A hay B.

Lấy mẫu liên quan tới khả năng đại diện tổng thể. Phân nhóm ngẫu nhiên hỗ trợ việc so sánh tác động giữa các phương án trong một thí nghiệm, dưới các điều kiện thiết kế phù hợp.

Một thử nghiệm có thể phân nhóm rất tốt nhưng chỉ tuyển người dùng tự nguyện, nên kết luận về những người tham gia không tự mở rộng tới mọi người dùng. Ngược lại, một mẫu đại diện không làm một so sánh quan sát trở thành bằng chứng nhân quả nếu việc nhận phương án phụ thuộc các yếu tố khác.

Trong thử nghiệm tính năng, cũng cần chọn đơn vị phân nhóm phù hợp. Phân nhóm theo yêu cầu có thể khiến cùng một người dùng gặp cả hai phương án; nếu ảnh hưởng kéo dài qua nhiều yêu cầu, các giả thiết cần phân tích sẽ khác phân nhóm theo người dùng.

## 13. Dữ liệu theo thời gian và tính ổn định của quá trình

Các bản ghi đến theo thời gian có thể thay đổi vì:

- Cơ cấu người dùng thay đổi.
- Triển khai phiên bản mới.
- Tải tăng theo giờ.
- Sự cố tạo ra nhiều quan sát liên quan nhau.
- Quy tắc ghi log thay đổi.

Mô hình độc lập cùng phân phối là một giả thiết, không phải thuộc tính tự động của một tệp dữ liệu.

Nếu mục tiêu là hiệu năng trong giờ cao điểm, lấy rất nhiều mẫu vào ban đêm chưa trả lời đúng câu hỏi. Nếu mục tiêu là phiên bản mới, trộn dữ liệu cũ và mới mà không mô hình hóa nhóm có thể tạo một chỉ số khó diễn giải.

Có thể chia theo thời gian hoặc trạng thái vận hành để mô tả từng nhóm, rồi tổng hợp theo trọng số mục tiêu. Nhưng việc chia nhóm cũng phải dựa trên một câu hỏi rõ ràng; không nên chọn bộ lọc chỉ vì nó cho kết quả thuận mắt.

## 14. Mô tả dữ liệu và suy luận từ dữ liệu

Một phát biểu mô tả có thể là:

> Trong 10.000 yêu cầu có bản ghi hợp lệ đã thu thập, có 200 yêu cầu mang nhãn lỗi.

Tỷ lệ 2% là một tính toán trực tiếp trên tập đó.

Một phát biểu suy luận là:

> Tỷ lệ lỗi trong tổng thể mục tiêu được ước lượng từ mẫu này.

Phát biểu thứ hai cần cơ chế nối mẫu với tổng thể, cách xử lý thiếu dữ liệu và mô hình bất định phù hợp. Không thêm một khoảng tin cậy theo công thức quen thuộc rồi coi mọi vấn đề về chọn mẫu đã được giải quyết.

Khi báo cáo, cần tách:

1. Những gì được quan sát trực tiếp.
2. Những giả thiết về cơ chế thu thập và quá trình.
3. Những kết luận suy ra dưới các giả thiết đó.

Một kết luận có điều kiện rõ ràng dễ kiểm tra hơn một tỷ lệ chính xác nhiều chữ số nhưng không rõ đối tượng và phạm vi.

## 15. Quy trình xây dựng một kế hoạch thu thập dữ liệu

### Bước 1: xác định đại lượng mục tiêu

Viết rõ trung bình, tỷ lệ hoặc một đại lượng khác trên tổng thể nào. Chỉ rõ đối tượng lấy trung bình: yêu cầu, phiên, người dùng hay máy chủ.

### Bước 2: định nghĩa đơn vị và phép đo

Một đơn vị có thể tạo bao nhiêu bản ghi? Khi nào được coi là lỗi? Thời gian bị cắt ngưỡng được lưu thế nào? Quy tắc phải nhất quán trước khi tổng hợp.

### Bước 3: xác định khung và cơ chế chọn

Những đơn vị nào có cơ hội được chọn? Xác suất chọn có bằng nhau, được biết hoặc phụ thuộc các thuộc tính nào? Có hoàn lại, phân tầng hoặc chọn cụm không?

### Bước 4: mô tả cơ chế quan sát và bộ lọc

Sau khi chọn, những gì có thể khiến đơn vị mất dữ liệu? Bộ lọc cuối cùng có liên quan tới biến cần đo không? Mẫu phân tích có còn phản ánh thiết kế ban đầu không?

### Bước 5: chọn thống kê phù hợp thiết kế

Trung bình không trọng số, trung bình theo tầng hoặc trọng số chọn mẫu cần được chọn dựa trên cơ chế. Phương sai hoặc sai số chuẩn phải phản ánh phụ thuộc và tỷ lệ lấy mẫu khi cần.

### Bước 6: lưu thông tin phục vụ kiểm tra

Ghi phạm vi thời gian, phiên bản phép đo, quy tắc chọn, số đơn vị qua từng bước và nguyên nhân loại bỏ. Những thông tin đó giúp người đọc đánh giá mẫu, không chỉ kiểm tra phép chia cuối cùng.

### Bước 7: giới hạn phạm vi kết luận

Nêu rõ kết quả mô tả tập dữ liệu nào và được dùng để suy luận tới đâu. Khi mở rộng sang thời gian, nhóm hoặc quá trình khác, chỉ ra giả thiết cần thêm.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Nhiều dòng dữ liệu nghĩa là nhiều đơn vị độc lập | Xác định đơn vị và cấu trúc bản ghi lặp, cụm hoặc thời gian |
| Chọn ngẫu nhiên đồng nghĩa chọn đều | Phải mô tả phân phối chọn hoặc thiết kế cụ thể |
| Không hoàn lại thì các quan sát độc lập | Thiết kế hữu hạn tạo phụ thuộc và có hiệu chỉnh phương sai |
| Mẫu lớn luôn đại diện | Sai lệch bao phủ, tự chọn và thiếu dữ liệu có thể vẫn còn |
| Trung bình mẫu luôn không chệch | Tính không chệch phụ thuộc cơ chế chọn và cách dùng trọng số |
| Chọn đều máy chủ giống chọn đều yêu cầu | Máy chủ có lượng yêu cầu khác nhau sẽ tạo trọng số khác nhau |
| Đọc hết dữ liệu hôm qua là biết chính xác ngày mai | Tổng thể hữu hạn và quá trình tương lai là hai mục tiêu khác nhau |
| Bỏ dòng thiếu chỉ giảm số mẫu | Nó có thể đổi phân phối nếu việc thiếu liên quan kết quả |
| Phân nhóm ngẫu nhiên bảo đảm đại diện mọi người dùng | Khả năng khái quát còn phụ thuộc cách tuyển và tổng thể mục tiêu |
| Khoảng bất định hẹp chứng minh cơ chế thu thập đúng | Độ chính xác ngẫu nhiên không tự loại bỏ sai lệch hệ thống |

## 17. Bài tập tự kiểm tra

### Bài 1: xác định đơn vị

Một hệ thống có 1.000 người dùng và 100.000 yêu cầu. Cần biết tỷ lệ người dùng gặp ít nhất một lỗi. Có thể lấy số yêu cầu lỗi chia 100.000 để trả lời không?

**Gợi ý lời giải:** Không. Cần xác định từng người dùng có gặp lỗi hay không, rồi tính tỷ lệ theo người dùng. Tỷ lệ theo yêu cầu trả lời câu hỏi khác.

### Bài 2: khung lấy mẫu thiếu bao phủ

Muốn khảo sát mọi người dùng nhưng chỉ lấy từ danh sách người đã bật nhận email. Tăng số mẫu lên thật lớn trong danh sách có tự bảo đảm đại diện mọi người dùng không?

**Gợi ý lời giải:** Không. Những người ngoài danh sách vẫn không có cơ hội vào mẫu. Cần bổ sung khung hoặc nêu giả thiết ngoại suy, không chỉ tăng số mẫu trong khung cũ.

### Bài 3: trọng số theo nhóm

Tổng thể có 20% nhóm A và 80% nhóm B. Tỷ lệ thuộc tính trong hai nhóm lần lượt là 30% và 10%. Tính tỷ lệ tổng thể. Nếu một cơ chế chọn mẫu có hai nhóm cân bằng và không lệch trong nhóm, tỷ lệ mẫu kỳ vọng không trọng số là bao nhiêu?

**Gợi ý lời giải:** Tổng thể có tỷ lệ \(0{,}2\times0{,}3+0{,}8\times0{,}1=0{,}14\). Mẫu cân bằng cho kỳ vọng \(0{,}5\times0{,}3+0{,}5\times0{,}1=0{,}20\).

### Bài 4: lấy toàn bộ tổng thể hữu hạn

Một tổng thể cố định có 500 đơn vị và được đo đầy đủ, chính xác. Bất định do chọn một mẫu con còn không? Có thể kết luận dữ liệu đó mô tả chính xác mọi thời điểm tương lai không?

**Gợi ý lời giải:** Không còn bất định do lấy mẫu đối với tổng thể 500 đơn vị đã đo. Không tự suy ra tính đúng cho tương lai; cần mô hình quá trình và giả thiết về sự thay đổi.

### Bài 5: mất bản ghi liên quan kết quả

Một dịch vụ chỉ lưu được log khi yêu cầu thành công. Tỷ lệ lỗi trong bảng log bằng 0. Có thể kết luận dịch vụ không có lỗi không?

**Gợi ý lời giải:** Không. Việc được ghi log phụ thuộc trạng thái thành công. Bảng quan sát đã loại đúng các trường hợp cần đếm, nên tỷ lệ trong bảng không đại diện tỷ lệ lỗi của mọi yêu cầu.

### Bài 6: thiết kế và thí nghiệm

Một thử nghiệm tuyển người dùng tự nguyện rồi phân nhóm ngẫu nhiên A/B. Tính ngẫu nhiên ở bước phân nhóm có tự sửa mọi sai lệch do tự nguyện tham gia không?

**Gợi ý lời giải:** Không. Phân nhóm hỗ trợ so sánh trong mẫu thử nghiệm theo điều kiện thiết kế; mở rộng tới toàn bộ người dùng vẫn cần xem cách tuyển và sự khác biệt giữa người tham gia với tổng thể.

## 18. Những điều cần nắm vững

Tổng thể xác định phạm vi kết luận, mẫu cung cấp dữ liệu quan sát, còn cơ chế thu thập quyết định quan hệ giữa hai bên. Đơn vị lấy mẫu, khung bao phủ, xác suất được chọn, bản ghi thiếu và bộ lọc đều có thể làm thay đổi ý nghĩa của một tỷ lệ hoặc trung bình.

Một suy luận thống kê có cơ sở cần gắn công thức với thiết kế và mô hình dữ liệu. Tăng cỡ mẫu có thể giảm biến động ngẫu nhiên trong điều kiện phù hợp, nhưng không tự sửa thiếu bao phủ, chọn lọc hoặc phép đo sai.
