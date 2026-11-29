# Sai số chuẩn và sự khác biệt với độ lệch chuẩn

Một báo cáo ghi thời gian trung bình là 100 ms cùng một con số “±2 ms”. Con số 2 mô tả mức khác nhau giữa các yêu cầu, hay mức thay đổi của trung bình nếu lấy mẫu khác? Hai cách hiểu dẫn đến những kết luận rất khác nhau.

**Độ lệch chuẩn** mô tả độ phân tán của một đại lượng. **Sai số chuẩn** là độ lệch chuẩn của một thống kê qua cơ chế lấy mẫu. Với trung bình mẫu, nó mô tả mức biến động của các trung bình, không mô tả trực tiếp sự biến động của từng quan sát. Phân biệt này là nền tảng để đánh giá phép đo hiệu năng và kết quả thực nghiệm.

## 1. Độ lệch chuẩn: đại lượng đang xét phân tán bao nhiêu?

Cho biến ngẫu nhiên X có phương sai hữu hạn. Độ lệch chuẩn là:

\[
\boxed{\operatorname{SD}(X)
=\sqrt{\operatorname{Var}(X)}
=\sqrt{\mathbb E[(X-\mathbb E[X])^2]}.}
\]

Nếu X là thời gian của một yêu cầu, \(\operatorname{SD}(X)\) mô tả độ phân tán thời gian giữa các yêu cầu theo mô hình. Nếu X đo bằng mili giây, độ lệch chuẩn cũng đo bằng mili giây; phương sai đo bằng mili giây bình phương.

Độ lệch chuẩn không phải khoảng cách tuyệt đối trung bình và không phải giới hạn lớn nhất của sai lệch. Nó lấy bình phương các độ lệch, tính trung bình rồi lấy căn.

Với mẫu \(x_1,\ldots,x_n\), độ lệch chuẩn mẫu theo quy ước phổ biến là:

\[
\boxed{
s=\sqrt{\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2},
\qquad \bar x=\frac1n\sum_i x_i,
}
\]

với \(n\ge2\). Đây là một thống kê dùng để ước lượng độ lệch chuẩn của quan sát trong mô hình thích hợp.

Một tập dữ liệu lớn hơn không làm các yêu cầu riêng lẻ tự trở nên giống nhau hơn. Nếu cơ chế tạo yêu cầu giữ nguyên, độ lệch chuẩn tổng thể \(\sigma\) vẫn giữ nguyên; ước lượng s có thể thay đổi vì dữ liệu mới.

## 2. Sai số chuẩn: thống kê thay đổi bao nhiêu qua các mẫu?

Cho thống kê:

\[
T_n=t(X_1,\ldots,X_n).
\]

**Sai số chuẩn** của \(T_n\), viết tắt SE từ *standard error*, là:

\[
\boxed{\operatorname{SE}(T_n)
=\sqrt{\operatorname{Var}(T_n)}.}
\]

Phương sai ở đây thuộc **phân phối lấy mẫu** của thống kê: nếu lặp lại cùng thiết kế thu thập n quan sát và tính lại \(T_n\), các kết quả thống kê sẽ phân tán đến mức nào?

Ví dụ, với trung bình mẫu \(\bar X_n\), mỗi mẫu n yêu cầu tạo ra một trung bình. Sai số chuẩn đo độ phân tán của những trung bình ấy.

Về toán học, sai số chuẩn cũng là một độ lệch chuẩn, nhưng của **thống kê đang dùng để suy luận**. Khác biệt chính là đối tượng được đo độ phân tán.

| Câu hỏi | Đại lượng thích hợp |
|---|---|
| Các yêu cầu riêng khác nhau bao nhiêu về thời gian? | \(\operatorname{SD}(X)\) |
| Trung bình n yêu cầu thay đổi bao nhiêu nếu lấy mẫu khác? | \(\operatorname{SE}(\bar X_n)\) |
| Tỉ lệ lỗi ước lượng thay đổi bao nhiêu qua các mẫu? | \(\operatorname{SE}(\widehat p_n)\) |
| Một giá trị ước lượng cụ thể lệch tham số thật bao nhiêu? | Sai số thực tế, thường chưa biết vì tham số chưa biết |

Sai số chuẩn không phải tên gọi khác của độ lệch chuẩn dữ liệu, cũng không phải một phép đo trực tiếp của sai số đã xảy ra trong mẫu hiện có.

## 3. Suy ra sai số chuẩn của trung bình mẫu

Giả sử \(X_1,\ldots,X_n\) độc lập, cùng có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\). Khi đó:

\[
\bar X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Tính tuyến tính cho:

\[
\mathbb E[\bar X_n]=\mu.
\]

Vì các biến độc lập nên các hiệp phương sai giữa hai quan sát khác nhau bằng 0:

\[
\begin{aligned}
\operatorname{Var}(\bar X_n)
&=\frac1{n^2}\operatorname{Var}\left(\sum_iX_i\right)\\
&=\frac1{n^2}\sum_i\operatorname{Var}(X_i)\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{SE}(\bar X_n)=\frac\sigma{\sqrt n}.}
\]

Các hiệp phương sai bằng 0 đã đủ để có phép tính này; độc lập là một điều kiện đủ quen thuộc bảo đảm điều đó.

Không cần giả sử dữ liệu có phân phối chuẩn để công thức phương sai trung bình trên đúng. Phân phối chuẩn hoặc một định lý xấp xỉ có thể cần khi ta muốn chuyển sai số chuẩn thành những xác suất hoặc khoảng suy luận cụ thể.

### 3.1. Tại sao chia cho căn n?

Tổng n quan sát không tương quan, cùng phương sai \(\sigma^2\), có phương sai \(n\sigma^2\). Chia tổng cho n làm phương sai chia cho \(n^2\), nên còn \(\sigma^2/n\). Lấy căn cho độ lệch chuẩn chia cho \(\sqrt n\).

Vì vậy, để giảm một nửa sai số chuẩn theo mô hình này, cần tăng cỡ mẫu lên bốn lần. Tăng gấp đôi cỡ mẫu chỉ làm sai số chuẩn nhân với \(1/\sqrt2\).

## 4. Sai số chuẩn thật và ước lượng của sai số chuẩn

Nếu \(\sigma\) chưa biết, ta không tính được trực tiếp \(\sigma/\sqrt n\). Một ước lượng phổ biến là:

\[
\boxed{\widehat{\operatorname{SE}}(\bar X_n)=\frac{s}{\sqrt n}.}
\]

Trong đó s được tính từ chính mẫu dữ liệu.

Cần phân biệt:

- \(\sigma\): độ lệch chuẩn của quan sát theo mô hình.
- s: giá trị độ lệch chuẩn mẫu đã tính.
- \(\sigma/\sqrt n\): sai số chuẩn thật của trung bình trong mô hình độc lập cùng phương sai.
- \(s/\sqrt n\): giá trị ước lượng sai số chuẩn từ mẫu.

Nếu lấy mẫu khác, s và \(s/\sqrt n\) có thể thay đổi. Không nên viết chúng như thể đều là các tham số tổng thể đã biết chính xác.

### 4.1. Vì sao phương sai mẫu thường chia cho n-1?

Với mẫu i.i.d. có phương sai \(\sigma^2\), ta có đồng nhất thức:

\[
\sum_i(X_i-\bar X_n)^2
=\sum_i(X_i-\mu)^2-n(\bar X_n-\mu)^2.
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb E\left[\sum_i(X_i-\bar X_n)^2\right]
&=n\sigma^2-n\frac{\sigma^2}{n}\\
&=(n-1)\sigma^2.
\end{aligned}
\]

Do đó \(S^2=\sum_i(X_i-\bar X_n)^2/(n-1)\) là ước lượng không chệch cho phương sai. Điều này không có nghĩa căn S là ước lượng không chệch của \(\sigma\) trong mọi mô hình, vì căn bậc hai là phép biến đổi phi tuyến.

Dùng s trong công thức sai số chuẩn là một bước ước lượng, không loại bỏ toàn bộ sự không chắc chắn về mức biến động.

## 5. Ví dụ tính từ dữ liệu

Quan sát năm thời gian, đơn vị ms:

```text
80, 90, 100, 110, 120
```

Trung bình là:

\[
\bar x=100.
\]

Các độ lệch là \(-20,-10,0,10,20\), nên tổng bình phương độ lệch bằng 1000. Do đó:

\[
s^2=\frac{1000}{5-1}=250,
\qquad s=\sqrt{250}\approx15.81\text{ ms}.
\]

Nếu năm quan sát có thể được mô hình hóa là i.i.d., sai số chuẩn trung bình được ước lượng bởi:

\[
\widehat{\operatorname{SE}}(\bar X_5)
=\frac{\sqrt{250}}{\sqrt5}
=\sqrt{50}\approx7.07\text{ ms}.
\]

Hai số mô tả hai khía cạnh:

| Giá trị | Diễn giải |
|---|---|
| s khoảng 15.81 ms | Độ phân tán của những thời gian quan sát, dùng để ước lượng SD của một yêu cầu |
| SE ước lượng khoảng 7.07 ms | Mức biến động ước lượng của trung bình năm yêu cầu qua các mẫu cùng thiết kế |

Không được lấy \(100\pm7.07\) rồi nói phần lớn các yêu cầu nằm trong khoảng đó. SE không mô tả khoảng chứa các quan sát riêng lẻ. Cũng không tự gọi khoảng đó là khoảng tin cậy 95%; cần một phân phối tham chiếu và hệ số phù hợp.

## 6. Cùng một quá trình, các cỡ mẫu khác nhau

Giả sử độ lệch chuẩn thật của thời gian một yêu cầu là 20 ms và các yêu cầu được quan sát độc lập theo cùng phân phối:

| Cỡ mẫu n | SD của một quan sát | SE của trung bình |
|---|---:|---:|
| 1 | 20 ms | 20 ms |
| 4 | 20 ms | 10 ms |
| 25 | 20 ms | 4 ms |
| 100 | 20 ms | 2 ms |
| 400 | 20 ms | 1 ms |

Các trung bình ổn định dần, nhưng phân bố của từng yêu cầu không bị thu hẹp. Một hệ thống có trung bình được ước lượng rất chính xác vẫn có thể có thời gian của từng yêu cầu biến động lớn.

Ngược lại, hai nghiên cứu có cùng SE chưa chắc có cùng mức phân tán dữ liệu. Một nghiên cứu có \(\sigma=10\), n bằng 25, và nghiên cứu khác có \(\sigma=20\), n bằng 100, đều có SE trung bình bằng 2, dù SD của quan sát khác nhau gấp đôi.

Để đọc đúng một báo cáo, cần biết cả đối tượng, cỡ mẫu và đại lượng sau dấu ±.

## 7. Sai số chuẩn không tự xác định một mức xác suất

SE là một độ lệch chuẩn. Muốn diễn giải khoảng một hay hai SE bằng một tỉ lệ xác suất cụ thể, cần biết hoặc xấp xỉ phân phối lấy mẫu.

Nếu các quan sát i.i.d. có phân phối chuẩn \(\mathcal N(\mu,\sigma^2)\), thì:

\[
\bar X_n\sim\mathcal N\left(\mu,\frac{\sigma^2}{n}\right)
\]

chính xác. Trong mô hình đó, khoảng đối xứng:

\[
\mu\pm1.96\frac\sigma{\sqrt n}
\]

chứa trung bình mẫu với xác suất xấp xỉ 95%.

Với n bằng 25, \(\sigma=20\) ms, hai thang khoảng tương ứng là:

| Đại lượng được xét | Khoảng trung tâm xấp xỉ 95% theo mô hình chuẩn |
|---|---|
| Một thời gian X | \(\mu\pm39.2\) ms |
| Trung bình 25 thời gian | \(\mu\pm7.84\) ms |

Nếu \(\sigma\) đã biết và quan sát được \(\bar x\), đảo bất đẳng thức chuẩn hóa cho thủ tục khoảng tin cậy của \(\mu\):

\[
\bar x\pm1.96\frac\sigma{\sqrt n}.
\]

Khi \(\sigma\) chưa biết, mô hình chuẩn thường dùng phân phối t với n-1 bậc tự do cho thống kê đã thay \(\sigma\) bằng S. Không được tùy ý dùng cùng hệ số 1.96 ở mọi cỡ mẫu nhỏ hoặc mọi loại dữ liệu.

Với các phân phối khác, một xấp xỉ chuẩn có thể được biện minh bằng định lý giới hạn trung tâm dưới những giả thiết phù hợp. Chất lượng xấp xỉ không chỉ phụ thuộc con số n mà còn phụ thuộc phần đuôi, độ lệch và quan hệ giữa các quan sát.

## 8. Không phải mọi thống kê đều có SE bằng s chia căn n

Định nghĩa chung luôn là:

\[
\operatorname{SE}(T)=\sqrt{\operatorname{Var}(T)}.
\]

Công thức phải theo đúng thống kê và thiết kế lấy mẫu.

### 8.1. Tỉ lệ mẫu

Với n chỉ báo lỗi độc lập cùng xác suất p:

\[
\widehat p=\frac1n\sum_iI_i,
\qquad
\boxed{\operatorname{SE}(\widehat p)=\sqrt{\frac{p(1-p)}n}.}
\]

Một ước lượng thay thế là:

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}n}.
\]

Nếu mẫu không thấy lỗi, \(\widehat p=0\) làm ước lượng này bằng 0, nhưng không chứng minh p thật bằng 0 hoặc không còn sai số lấy mẫu. Công thức thay thế ở biên có thể mô tả không tốt sự không chắc chắn.

### 8.2. Hiệu hai trung bình độc lập

Hai mẫu độc lập có cỡ mẫu \(n_1,n_2\), phương sai quan sát \(\sigma_1^2,\sigma_2^2\). Khi đó:

\[
\boxed{
\operatorname{SE}(\bar X-\bar Y)
=\sqrt{\frac{\sigma_1^2}{n_1}+\frac{\sigma_2^2}{n_2}}.
}
\]

Không cộng trực tiếp hai sai số chuẩn. Các phương sai của hai trung bình được cộng rồi mới lấy căn.

### 8.3. Hiệu trong dữ liệu ghép cặp

Nếu mỗi đầu vào được chạy bằng cả hai thuật toán, đặt \(D_i=X_i-Y_i\). Với các cặp độc lập, cùng phân phối:

\[
\operatorname{SE}(\bar D)=\frac{\operatorname{SD}(D_i)}{\sqrt n}.
\]

Độ lệch chuẩn của hiệu trong một cặp có chứa hiệp phương sai:

\[
\operatorname{Var}(D_i)
=\operatorname{Var}(X_i)+\operatorname{Var}(Y_i)
-2\operatorname{Cov}(X_i,Y_i).
\]

Dùng công thức hai mẫu độc lập cho dữ liệu ghép cặp có thể làm sai sai số chuẩn. Phải giữ đúng sự tương ứng giữa hai phép đo trên cùng đầu vào.

Với trung vị, phân vị hoặc các thống kê phi tuyến khác, cần công thức riêng hoặc một phương pháp ước lượng phân phối lấy mẫu thích hợp. Không được lấy SD dữ liệu chia căn n cho mọi thống kê chỉ vì cùng dùng n quan sát.

## 9. Phụ thuộc làm thay đổi SE của trung bình

Công thức tổng quát là:

\[
\boxed{
\operatorname{Var}(\bar X_n)
=\frac1{n^2}\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
}
\]

Nếu các hiệp phương sai dương bị bỏ qua, \(s/\sqrt n\) theo mô hình độc lập có thể đánh giá mức biến động của trung bình quá thấp. Nếu có quan hệ bù trừ, phương sai cũng có thể giảm. Không phải mọi phụ thuộc đều làm SE tăng.

### 9.1. Nhiễu chung giữa các phép đo

Xét:

\[
X_i=\mu+Z+\varepsilon_i,
\]

trong đó Z là tác động chung, các \(\varepsilon_i\) là nhiễu riêng độc lập với nhau và với Z. Giả sử chúng có kỳ vọng 0, với:

\[
\operatorname{Var}(Z)=\tau^2,
\qquad\operatorname{Var}(\varepsilon_i)=\sigma^2.
\]

Khi đó:

\[
\operatorname{Var}(\bar X_n)=\tau^2+\frac{\sigma^2}{n}.
\]

SE thật là:

\[
\boxed{\sqrt{\tau^2+\sigma^2/n}.}
\]

Phần nhiễu chung không mất đi khi tăng số phép đo trong cùng nhóm điều kiện. Hơn nữa, trong một nhóm, trừ trung bình mẫu làm tác động Z triệt tiêu khỏi các độ lệch; s có thể chỉ phản ánh nhiễu riêng và không cho thấy phần biến động chung giữa các nhóm.

Trong đo hiệu năng, nhiều yêu cầu trong một lượt cùng chịu trạng thái tải hoặc bộ nhớ đệm có thể không tương đương nhiều lượt thí nghiệm độc lập. Số dòng dữ liệu không tự xác định số đơn vị thông tin độc lập.

### 9.2. Lấy mẫu không hoàn lại

Nếu lấy đều n phần tử không hoàn lại từ một tập hữu hạn M phần tử, SE có thể có hệ số hiệu chỉnh so với mô hình lấy độc lập. Với tỉ lệ loại cần đếm bằng p:

\[
\operatorname{SE}(\widehat p)
=\sqrt{\frac{p(1-p)}n\frac{M-n}{M-1}},
\qquad M\ge2.
\]

Khi n bằng M, biết toàn bộ tập nên sai số lấy mẫu của tỉ lệ bằng 0. Thiết kế lấy mẫu phải được phản ánh trong SE.

## 10. SE nhỏ chưa bảo đảm ước lượng đúng mục tiêu

Giả sử một cơ chế lấy mẫu chỉ chọn những yêu cầu đã hoàn tất, trong khi mục tiêu là thời gian của toàn bộ yêu cầu, bao gồm những yêu cầu hết thời gian chờ. Thu thêm nhiều quan sát từ cùng nhóm đã lọc có thể làm trung bình nhóm được ước lượng rất ổn định, nhưng vẫn không trả lời đúng câu hỏi tổng thể.

Sai số chuẩn mô tả **dao động lấy mẫu trong một mô hình đã chọn**. Nó không tự bao gồm:

- Độ chệch do chọn mẫu sai phạm vi.
- Sai lệch do công cụ đo hoặc đồng hồ hệ thống.
- Sự thay đổi cơ chế trong giai đoạn tương lai.
- Sai số do giả định phân phối hay độc lập không phù hợp.

Với ước lượng T của tham số \(\theta\), khi các mômen tồn tại:

\[
\mathbb E[(T-\theta)^2]
=\operatorname{Var}(T)
+(\mathbb E[T]-\theta)^2.
\]

Bình phương SE chỉ là phần phương sai, không phải toàn bộ sai số bình phương trung bình khi ước lượng có độ chệch.

Do đó, một báo cáo có nhiều chữ số thập phân và SE nhỏ vẫn cần xác định đúng tham số mục tiêu và cơ chế thu dữ liệu.

## 11. Báo cáo kết quả rõ ràng

Một cách viết đầy đủ có thể là:

> Trung bình thời gian là 100 ms; SD mẫu là 20 ms; SE trung bình ước lượng là 2 ms; n bằng 100 lượt độc lập theo cùng mô hình.

Cách viết này cho phép người đọc hiểu cả biến động của dữ liệu và mức biến động của trung bình.

Khi dùng dấu ± hoặc thanh sai số trong biểu đồ, cần ghi rõ đó là:

- Một SD của quan sát.
- Một SE của thống kê.
- Một khoảng tin cậy với mức xác suất và phương pháp đã nêu.

Ba cách biểu diễn không thay thế cho nhau. Cùng dữ liệu có thể cho thanh SE hẹp hơn nhiều thanh SD vì chúng trả lời hai câu hỏi khác nhau.

Nếu mô tả trải nghiệm của từng yêu cầu, SD hoặc các phân vị có thể cung cấp thông tin phù hợp về độ phân tán. Nếu so sánh các trung bình, SE hoặc khoảng suy luận phù hợp sẽ liên quan trực tiếp hơn. Một đại lượng không nên được đổi tên để tạo ấn tượng kết quả ổn định hơn.

Cỡ mẫu n, đơn vị đo, đơn vị độc lập và cách xử lý phụ thuộc là những thông tin giúp người đọc đánh giá công thức SE được dùng có đúng hay không.

## 12. Quy trình tính và kiểm tra

1. **Xác định đối tượng:** cần mô tả quan sát riêng hay độ bất định của một thống kê?
2. **Nêu thống kê:** trung bình, tỉ lệ, hiệu hai trung bình hay một hàm khác?
3. **Mô tả thiết kế:** độc lập, ghép cặp, không hoàn lại hay có nhóm phụ thuộc?
4. **Viết phương sai lấy mẫu:** suy ra hoặc dùng công thức đúng cho thiết kế.
5. **Thay tham số chưa biết bằng ước lượng phù hợp:** ghi rõ đây là SE ước lượng.
6. **Kiểm tra đơn vị:** SE có cùng đơn vị với thống kê; phương sai có đơn vị bình phương.
7. **Diễn giải đúng phạm vi:** SE chưa tự tạo khoảng 95% hoặc phản ánh mọi nguồn sai lệch.

Nếu chỉ biết s và n, việc tính ra \(s/\sqrt n\) bằng máy rất đơn giản. Phần quan trọng của suy luận là biết công thức đó đang ước lượng đại lượng nào và điều kiện của nó có phù hợp với dữ liệu hay không.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Dùng SD và SE như hai tên cho cùng số | Khác đối tượng phân bố | Ghi rõ SD của quan sát hay SD của thống kê |
| Chia SD cho n thay vì căn n | Sai từ phép biến đổi phương sai | Dùng \(\sigma^2/n\) cho phương sai rồi lấy căn |
| Coi tăng n làm từng quan sát ít biến động hơn | Cơ chế tổng thể chưa thay đổi | Phân biệt dữ liệu với trung bình dữ liệu |
| Coi SE là sai số thật \(|\bar x-\mu|\) | Tham số thật thường chưa biết | Hiểu SE là độ lệch chuẩn lấy mẫu |
| Dùng \(s/\sqrt n\) cho mọi thống kê | Công thức phụ thuộc thống kê | Tính phương sai của đúng đại lượng |
| Dùng công thức độc lập cho dữ liệu ghép cặp hoặc theo nhóm | Bỏ hiệp phương sai | Phản ánh thiết kế trong công thức |
| Gọi trung bình ± một SE là khoảng 95% | Thiếu hệ số và phân phối tham chiếu | Nêu phương pháp xây dựng khoảng |
| Coi SE nhỏ loại bỏ mọi sai lệch | SE không đo độ chệch hoặc sai mô hình | Xét riêng mục tiêu và cơ chế chọn mẫu |
| Coi SE ước lượng bằng 0 là chắc chắn không có sai số | Mẫu nhỏ hoặc ở biên có thể đánh lừa công thức thay thế | Phân biệt ước lượng với tham số thật |

## 14. Bài tập tự kiểm tra

### Bài 1: Hai đối tượng khác nhau

Một quá trình có SD quan sát là 12. Với 36 quan sát độc lập cùng phân phối, SE của trung bình là bao nhiêu? SD của một quan sát có đổi thành số đó không?

**Lời giải:** SE bằng \(12/\sqrt{36}=2\). SD của một quan sát vẫn là 12 trong mô hình.

### Bài 2: Tính từ mẫu

Mẫu gồm 2, 4, 6. Tính trung bình, SD mẫu chia theo n-1 và SE trung bình ước lượng theo mô hình i.i.d.

**Lời giải:** Trung bình bằng 4. Tổng bình phương độ lệch bằng 8, nên \(s^2=8/2=4\), s bằng 2. SE ước lượng là \(2/\sqrt3\), xấp xỉ 1.155.

### Bài 3: Tăng cỡ mẫu

Muốn SE trung bình giảm từ 4 xuống 1 mà SD quan sát không đổi và các giả định độc lập giữ nguyên, cỡ mẫu cần tăng bao nhiêu lần?

**Lời giải:** SE giảm bốn lần nên n phải tăng \(4^2=16\) lần.

### Bài 4: Hiệu hai trung bình

Hai trung bình độc lập có SE lần lượt là 3 và 4. SE của hiệu hai trung bình là bao nhiêu?

**Lời giải:**

\[
\operatorname{SE}(\bar X-\bar Y)=\sqrt{3^2+4^2}=5.
\]

Không lấy \(3+4=7\).

### Bài 5: Nhiễu chung

Trong mô hình \(X_i=\mu+Z+\varepsilon_i\), cho \(\tau^2=9\), \(\sigma^2=16\), n bằng 100. Tính SE thật của trung bình.

**Lời giải:**

\[
\operatorname{SE}(\bar X_{100})
=\sqrt{9+16/100}=\sqrt{9.16}\approx3.027.
\]

Không thể chỉ lấy \(4/10=0.4\), vì còn phần nhiễu chung.

### Bài 6: Đọc dấu ±

Một biểu đồ ghi “trung bình ± 1 SE”. Có thể suy ra khoảng đó chứa khoảng 68% các quan sát riêng lẻ không?

**Lời giải:** Không. SE nói về biến động của thống kê trung bình. Ngay cả diễn giải 68% cho trung bình cũng cần phân phối lấy mẫu phù hợp, còn phân bố của các quan sát riêng là đối tượng khác.

## 15. Các điểm cần ghi nhớ

Độ lệch chuẩn mô tả độ phân tán của một đại lượng; sai số chuẩn là độ lệch chuẩn của một thống kê theo cơ chế lấy mẫu. Với trung bình của n quan sát độc lập cùng phương sai hữu hạn, SE bằng \(\sigma/\sqrt n\); khi chưa biết \(\sigma\), thường ước lượng bằng \(s/\sqrt n\).

Tăng cỡ mẫu làm trung bình ổn định hơn trong mô hình thích hợp, không làm các quan sát riêng bớt biến động. Công thức SE phải đổi theo thống kê và thiết kế lấy mẫu, đặc biệt khi có ghép cặp, nhiễu chung hoặc lấy không hoàn lại.

SE không phải sai số thật của mẫu hiện có, không tự tạo khoảng 95% và không đo mọi nguồn độ chệch. Báo cáo rõ SD, SE, cỡ mẫu và giả định giúp kết quả thực nghiệm được hiểu đúng theo đại lượng mà nó mô tả.