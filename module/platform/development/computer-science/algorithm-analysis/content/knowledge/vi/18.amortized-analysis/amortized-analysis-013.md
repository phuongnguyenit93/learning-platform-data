# Chọn hàm thế năng theo công việc còn tích lũy

Phân tích khấu hao đánh giá chi phí trung bình trên một chuỗi thao tác, ngay cả khi một thao tác riêng lẻ có thể rất tốn kém. Phương pháp thế năng thực hiện điều đó bằng cách gắn một giá trị \(\Phi(D)\) cho trạng thái \(D\) của cấu trúc dữ liệu. Giá trị này biểu diễn phần công việc đã được tích lũy hoặc phần chi phí đã được trả trước để bù cho những thao tác đắt có thể xảy ra về sau.

Việc chọn hàm thế năng là bước quan trọng nhất của phương pháp. Một hàm tốt phải phản ánh đúng công việc còn tồn đọng trong trạng thái hiện tại: số bit 1 có thể bị lật khi tăng bộ đếm nhị phân, số phần tử có thể phải sao chép khi mảng tăng dung lượng, hoặc số phần tử đang nằm trong ngăn xếp đầu vào và sẽ phải chuyển sang ngăn xếp đầu ra của hàng đợi. Khi thao tác rẻ làm công việc tồn đọng tăng lên, thế năng tăng; khi thao tác đắt tiêu thụ phần công việc đã tích lũy, thế năng giảm.

Với trạng thái sau thao tác thứ \(i\) là \(D_i\), chi phí thực tế là \(c_i\), thế năng là \(\Phi(D_i)\), chi phí khấu hao được định nghĩa:

\[
\boxed{\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).}
\]

Cộng qua \(m\) thao tác:

\[
\boxed{
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
}
\]

Nếu thế năng ban đầu bằng \(0\) và thế năng luôn không âm, tổng chi phí thực tế không vượt quá tổng chi phí khấu hao. Vì thế, ta có thể chứng minh cận trên cho cả chuỗi thao tác bằng cách chọn một hàm thế năng phù hợp.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Ta sẽ xây dựng hàm thế năng từ công việc còn tích lũy, xác định điều kiện cần có, thực hiện quy trình lựa chọn, rồi áp dụng vào bộ đếm nhị phân, mảng động và hàng đợi dùng hai ngăn xếp. Mỗi ví dụ đều chỉ ra trạng thái nào giữ lại công việc, thao tác nào tiêu thụ nó và vì sao biểu thức thế năng tạo ra cận khấu hao hữu ích.

Sau bài học, bạn có thể:

- Phát biểu công thức chi phí khấu hao theo phương pháp thế năng.
- Giải thích thế năng như lượng công việc hoặc tín dụng đã tích lũy trong trạng thái.
- Chọn biến trạng thái phản ánh công việc sẽ phải trả trong tương lai.
- Xây dựng thế năng không âm và kiểm tra giá trị ban đầu.
- Tính chi phí khấu hao của từng loại thao tác.
- Phân tích bộ đếm nhị phân, mảng động và hàng đợi hai ngăn xếp.
- Kết hợp nhiều thành phần thế năng khi cấu trúc có nhiều loại công việc tồn đọng.
- Nhận diện hàm thế năng quá yếu, quá mạnh hoặc không phù hợp.
- Phân biệt cận khấu hao với chi phí thực tế của một thao tác riêng lẻ.

## 1. Ôn lại phương pháp thế năng

Xét một cấu trúc dữ liệu trải qua chuỗi thao tác:

\[
D_0\xrightarrow{op_1}D_1\xrightarrow{op_2}\cdots
\xrightarrow{op_m}D_m.
\]

- \(D_i\) là trạng thái cấu trúc dữ liệu sau thao tác thứ \(i\).
- \(c_i\) là chi phí thực tế của thao tác \(op_i\).
- \(\Phi(D_i)\) là thế năng gắn với trạng thái \(D_i\).
- \(\hat c_i\) là chi phí khấu hao của thao tác \(op_i\).

Chi phí khấu hao:

\[
\hat c_i=c_i+\Delta\Phi_i
\]

với:

\[
\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1}).
\]

Có hai trường hợp trực quan:

- Nếu thao tác làm tích lũy công việc chưa xử lý, thế năng tăng và chi phí khấu hao lớn hơn chi phí thực tế.
- Nếu thao tác tiêu thụ công việc đã tích lũy, thế năng giảm và chi phí khấu hao nhỏ hơn chi phí thực tế.

Phần chênh lệch được ghi nhận qua các thao tác trong chuỗi. Những thao tác rẻ có thể “trả trước” cho một thao tác đắt về sau.

### Vì sao cần thế năng không âm?

Từ định nghĩa:

\[
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\]

Chuyển vế:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m).
\]

Nếu \(\Phi(D_m)\geq0\), ta có:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i+\Phi(D_0).
\]

Nếu trạng thái ban đầu có thế năng bằng \(0\):

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i.
}
\]

Do đó, cận trên cho tổng chi phí khấu hao cũng là cận trên cho tổng chi phí thực tế.

Nếu thế năng ban đầu không bằng \(0\), giá trị \(\Phi(D_0)\) phải được giữ lại trong bất đẳng thức. Không được tự ý bỏ qua một lượng tín dụng ban đầu có thể ảnh hưởng đến kết luận.

## 2. Nhìn trạng thái để tìm công việc còn tích lũy

Một cấu trúc dữ liệu thường có những thao tác rẻ ở hiện tại nhưng tạo ra nghĩa vụ xử lý trong tương lai. Để chọn thế năng, trước hết hãy hỏi:

1. Sau thao tác này, cấu trúc giữ lại những gì?
2. Phần nào có thể khiến một thao tác tương lai phải làm thêm công việc?
3. Có thể đếm số đơn vị công việc đang chờ không?
4. Mỗi đơn vị công việc cần bao nhiêu chi phí để xử lý?
5. Thao tác nào làm số đơn vị chờ tăng hoặc giảm?

Ví dụ:

| Cấu trúc | Công việc còn tích lũy | Thao tác tiêu thụ công việc |
|---|---|---|
| Bộ đếm nhị phân | Các bit 1 có thể bị lật về 0 | Tăng bộ đếm |
| Mảng động | Phần tử đang chiếm chỗ và sẽ được sao chép khi mở rộng | Mở rộng dung lượng |
| Hàng đợi hai ngăn xếp | Phần tử đang ở ngăn xếp đầu vào và chưa chuyển | Chuyển sang ngăn xếp đầu ra |
| Bảng băm có tombstone | Ô bị xóa nhưng vẫn làm tăng chi phí dò tìm | Tái tổ chức hoặc xây dựng lại bảng |
| Bộ đệm ghi | Các bản ghi đang chờ ghi xuống thiết bị | Flush bộ đệm |

Bảng này gợi ý biến trạng thái, nhưng chưa tự động cho ra một hàm thế năng đúng. Ta còn phải chọn hệ số, kiểm tra mọi loại thao tác và chứng minh tổng chi phí khấu hao bị chặn.

## 3. Quy trình chọn hàm thế năng

Một quy trình thực tế gồm sáu bước.

### Bước 1 — Liệt kê các thao tác và chi phí thực tế

Xác định những thao tác nào rẻ, thao tác nào có thể đắt. Mô hình chi phí cần phù hợp với bài toán: số lần ghi bit, số phần tử sao chép, số lần di chuyển phần tử hay số lần truy cập bộ nhớ.

Nếu chỉ tính một phần chi phí, hãy ghi rõ. Chẳng hạn, với mảng động, có thể tính một đơn vị cho mỗi lần ghi phần tử mới và một đơn vị cho mỗi lần sao chép phần tử cũ.

### Bước 2 — Xác định trạng thái gây ra công việc tương lai

Tìm đại lượng có quan hệ trực tiếp với thao tác đắt. Một số câu hỏi hữu ích:

- Có bao nhiêu bit đang bằng \(1\)?
- Có bao nhiêu phần tử nằm trong vùng sẽ bị sao chép?
- Có bao nhiêu mục đang chờ chuyển?
- Có bao nhiêu ô bị đánh dấu xóa?
- Có bao nhiêu đơn vị dữ liệu đang chờ ghi?

Đại lượng này thường là biến trạng thái \(q(D)\).

### Bước 3 — Ước lượng chi phí xử lý mỗi đơn vị

Nếu mỗi đơn vị tồn đọng cần tối đa \(k\) bước trong tương lai, có thể thử thế năng:

\[
\Phi(D)=kq(D).
\]

Hệ số \(k\) biểu diễn số đơn vị chi phí cần dành trước cho mỗi đơn vị công việc. Nếu một phần tử phải được đọc và ghi khi chuyển, có thể cần hai đơn vị tín dụng thay vì một.

Không phải lúc nào một hệ số duy nhất cũng đủ. Khi có nhiều loại công việc, hãy dùng tổng có trọng số.

### Bước 4 — Kiểm tra thế năng ban đầu và tính không âm

Cần chứng minh:

\[
\Phi(D)\geq0
\]

cho mọi trạng thái có thể đạt tới, và xác định \(\Phi(D_0)\).

Nếu trạng thái ban đầu có thể chứa công việc tồn đọng, ta phải tính thế năng ban đầu hoặc chuẩn hóa hàm để trạng thái khởi đầu có giá trị \(0\) mà vẫn không làm mất điều kiện không âm.

### Bước 5 — Tính biến thiên cho từng thao tác

Với từng loại thao tác, tính:

\[
\Delta\Phi=\Phi(D_{\mathrm{sau}})-\Phi(D_{\mathrm{trước}}).
\]

Sau đó cộng với chi phí thực tế:

\[
\hat c=c+\Delta\Phi.
\]

Cần xét cả trường hợp thông thường và trường hợp biên, chẳng hạn thao tác gây mở rộng mảng hoặc làm bộ đếm lật rất nhiều bit.

### Bước 6 — Chứng minh cận trên đồng đều

Mục tiêu thường là chứng minh:

\[
\hat c_i\leq K
\]

cho mọi thao tác \(i\), với hằng số \(K\), hoặc một cận phù hợp khác nếu thao tác có nhiều loại chi phí.

Khi đó:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)
\leq Km+\Phi(D_0).
\]

Nếu \(\Phi(D_0)=O(1)\), tổng chi phí là \(O(m)\), tức chi phí khấu hao trung bình là \(O(1)\) trên mỗi thao tác.

## 4. Cách chọn hệ số trong hàm thế năng

Chỉ đếm công việc còn tồn đọng có thể chưa đủ. Ta cần xác định một đơn vị thế năng phải đại diện cho bao nhiêu đơn vị chi phí tương lai.

Giả sử trạng thái \(D\) có \(q(D)\) đơn vị công việc chưa xử lý. Một dạng thử nghiệm là:

\[
\Phi(D)=\alpha q(D)
\]

với \(\alpha\geq0\).

Nếu mỗi đơn vị công việc khi được xử lý tiêu tốn \(k\), ta thường cần chọn \(\alpha\) đủ lớn để phần thế năng giảm có thể bù chi phí đó. Tuy nhiên, nếu tăng \(\alpha\) quá mức, những thao tác làm \(q\) tăng có thể có chi phí khấu hao quá lớn.

Vì vậy, chọn hệ số bằng cách xét đồng thời hai phía:

- **Tích lũy:** thao tác rẻ nhất có thể làm thế năng tăng bao nhiêu?
- **Tiêu thụ:** thao tác đắt nhất làm thế năng giảm bao nhiêu, và phần giảm có đủ bù chi phí không?

Có thể viết điều kiện cho một thao tác \(op\):

\[
\hat c(op)
=
c(op)+\alpha\big(q(D')-q(D)\big).
\]

Ta muốn chọn \(\alpha\) sao cho biểu thức này bị chặn bởi một hằng số hoặc một hàm chi phí mục tiêu.

### Một cách suy luận bằng bất đẳng thức

Giả sử thao tác rẻ làm \(q\) tăng tối đa \(a\) đơn vị và có chi phí thực tế không quá \(c_s\). Chi phí khấu hao của nó không vượt:

\[
c_s+\alpha a.
\]

Giả sử thao tác đắt có chi phí \(c_e\) và làm \(q\) giảm ít nhất \(b\) đơn vị. Chi phí khấu hao của nó không vượt:

\[
c_e-\alpha b.
\]

Muốn cả hai cùng bị chặn bởi \(K\), ta cần:

\[
c_s+\alpha a\leq K
\]

và:

\[
c_e-\alpha b\leq K.
\]

Hai bất đẳng thức cho thấy cách chọn \(\alpha\) phải phản ánh cả tốc độ tích lũy lẫn khả năng tiêu thụ công việc. Trong bài toán thực tế, có thể cần nhiều bất đẳng thức hơn vì có nhiều loại thao tác.

## 5. Ví dụ 1 — Bộ đếm nhị phân

Xét bộ đếm nhị phân không giới hạn, ban đầu bằng \(0\). Một thao tác INCREMENT tăng giá trị bộ đếm thêm \(1\). Chi phí thực tế là số bit bị lật.

Nếu phần cuối của biểu diễn có \(t\) bit 1 liên tiếp, thao tác tăng sẽ lật \(t\) bit 1 đó thành 0 và lật bit 0 tiếp theo thành 1. Chi phí thực tế:

\[
c=t+1.
\]

Một lần tăng có thể lật rất nhiều bit, nhưng không phải lần tăng nào cũng tốn nhiều.

### Chọn biến trạng thái

Sau mỗi thao tác, những bit đang bằng \(1\) là các bit có thể bị lật về \(0\) trong một lần tăng tương lai. Ta chọn:

\[
q(D)=\text{số bit 1 trong bộ đếm}.
\]

Mỗi bit 1 đại diện cho một đơn vị công việc có thể bị tiêu thụ khi carry đi qua nó. Chọn hàm thế năng:

\[
\boxed{\Phi(D)=\text{số bit 1 trong bộ đếm}.}
\]

Hàm này không âm và ở trạng thái ban đầu \(0\), thế năng bằng \(0\).

### Tính biến thiên thế năng

Trong một lần INCREMENT:

- \(t\) bit 1 đổi thành 0, làm thế năng giảm \(t\).
- Một bit 0 đổi thành 1, làm thế năng tăng \(1\).

Do đó:

\[
\Delta\Phi=1-t.
\]

Chi phí khấu hao:

\[
\hat c=c+\Delta\Phi
=(t+1)+(1-t)=2.
\]

Vậy mỗi lần tăng có chi phí khấu hao đúng bằng \(2\):

\[
\boxed{\hat c=2=O(1).}
\]

Với \(m\) lần tăng:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
=2m.
\]

Tổng số lần lật bit là \(O(m)\), dù một thao tác riêng lẻ có thể lật \(\Theta(\log m)\) bit.

### Ý nghĩa của lựa chọn

Nếu chọn thế năng là \(0\) cho mọi trạng thái, thao tác tăng có thể tốn nhiều bit mà không có phần tích lũy nào bù lại. Nếu chọn thế năng bằng số bit 1, mỗi bit được tính như một đơn vị tín dụng: bit được tạo ra trong một thao tác tăng sẽ trả cho việc lật bit đó về 0 ở một thao tác sau.

## 6. Ví dụ 2 — Mảng động tăng gấp đôi

Xét mảng động có sức chứa \(C\) và đang chứa \(n\) phần tử, với:

\[
0\leq n\leq C.
\]

Khi thêm phần tử:

- Nếu \(n<C\), ghi phần tử mới vào ô trống, chi phí \(1\).
- Nếu \(n=C\), cấp phát mảng mới có sức chứa \(2C\), sao chép \(C\) phần tử cũ rồi ghi phần tử mới. Chi phí là \(C+1\) theo mô hình một đơn vị cho mỗi phần tử được sao chép hoặc ghi.

Một lần thêm ở thời điểm đầy có thể tốn \(\Theta(C)\). Ta muốn chứng minh chuỗi \(m\) lần thêm có tổng chi phí \(O(m)\).

### Chọn trạng thái và công việc tích lũy

Trạng thái gồm số phần tử \(n\) và sức chứa \(C\). Công việc tương lai là sao chép các phần tử đang được giữ khi mảng phải tăng dung lượng.

Khi mảng gần đầy, có nhiều phần tử sẽ phải sao chép trong lần mở rộng tiếp theo. Khi mảng còn thưa, số phần tử cần sao chép ít hơn. Ta chọn hàm:

\[
\boxed{\Phi(n,C)=\max(0,2n-C).}
\]

Hàm này không âm với mọi trạng thái hợp lệ. Với mảng ban đầu rỗng có \(C=1,n=0\), ta có \(\Phi=0\).

### Trường hợp 1 — Thêm phần tử mà không mở rộng

Khi \(n<C\), chi phí thực tế là:

\[
c=1.
\]

Sức chứa không đổi và kích thước mới là \(n'=n+1\). Do hàm \(\max(0,2n-C)\) tăng không quá \(2\) khi \(n\) tăng \(1\):

\[
\Delta\Phi\leq2.
\]

Vì vậy:

\[
\hat c=1+\Delta\Phi\leq3.
\]

### Trường hợp 2 — Mảng đầy và phải mở rộng

Trước thao tác:

\[
n=C,\qquad \Phi_{\mathrm{trước}}=2C-C=C.
\]

Sau thao tác, sức chứa mới là \(2C\) và số phần tử mới là \(C+1\):

\[
\Phi_{\mathrm{sau}}
=
\max(0,2(C+1)-2C)=2.
\]

Do đó:

\[
\Delta\Phi=2-C.
\]

Chi phí thực tế là \(C+1\), nên:

\[
\hat c=(C+1)+(2-C)=3.
\]

Cả hai trường hợp đều có:

\[
\boxed{\hat c\leq3.}
\]

Với \(m\) lần thêm, thế năng ban đầu bằng \(0\) và thế năng cuối không âm:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
\leq3m.
\]

Vậy chi phí khấu hao của một lần thêm là \(O(1)\).

### Vì sao hệ số 2 xuất hiện?

Khi mảng còn gần đầy, mỗi lần thêm bình thường làm số phần tử tăng một. Thế năng tăng tối đa \(2\) đơn vị. Khi mảng đầy, thế năng trước thao tác là \(C\), đủ lớn để bù cho \(C\) phần tử phải sao chép trong lần mở rộng. Sau khi dung lượng tăng gấp đôi, trạng thái mới chỉ giữ lại thế năng \(2\).

Hàm thế năng được thiết kế để tích lũy dần tín dụng khi mảng tiến gần trạng thái đầy và giải phóng phần lớn tín dụng khi chi phí sao chép xảy ra.

### Giới hạn của mô hình

Phân tích trên chỉ xét thao tác thêm và mở rộng gấp đôi. Nếu có xóa phần tử và thu nhỏ mảng, cần phân tích thêm ngưỡng thu nhỏ và điều chỉnh hàm thế năng để tránh mở rộng/thu nhỏ liên tục. Không nên dùng nguyên công thức này cho mọi chính sách quản lý dung lượng mà không kiểm tra lại.

## 7. Ví dụ 3 — Hàng đợi dùng hai ngăn xếp

Một hàng đợi có thể được cài đặt bằng hai ngăn xếp:

- \(S_{in}\): nhận phần tử mới qua ENQUEUE.
- \(S_{out}\): cung cấp phần tử cũ nhất qua DEQUEUE.

ENQUEUE đẩy phần tử vào \(S_{in}\). Khi DEQUEUE được gọi và \(S_{out}\) rỗng, ta chuyển toàn bộ phần tử từ \(S_{in}\) sang \(S_{out}\), rồi lấy phần tử trên cùng của \(S_{out}\).

Một lần chuyển \(k\) phần tử cần \(k\) thao tác pop và \(k\) thao tác push. Vì vậy, một DEQUEUE có thể tốn \(\Theta(k)\).

### Chọn biến trạng thái

Phần tử trong \(S_{in}\) chưa được chuyển sang ngăn xếp đầu ra. Mỗi phần tử này sẽ cần đúng một pop khỏi \(S_{in}\) và một push vào \(S_{out}\) khi chuyển.

Do đó, mỗi phần tử trong \(S_{in}\) đang mang một nghĩa vụ chuyển có chi phí \(2\). Chọn:

\[
\boxed{\Phi(D)=2|S_{in}|.}
\]

Thế năng không âm và bằng \(0\) khi \(S_{in}\) rỗng.

### ENQUEUE

Chi phí thực tế là \(1\) lần push vào \(S_{in}\). Số phần tử trong \(S_{in}\) tăng một, nên:

\[
\Delta\Phi=2.
\]

Chi phí khấu hao:

\[
\hat c=1+2=3.
\]

### DEQUEUE khi \(S_{out}\) không rỗng

Chi phí thực tế là \(1\) lần pop. \(S_{in}\) không thay đổi nên:

\[
\Delta\Phi=0,\qquad \hat c=1.
\]

### DEQUEUE khi \(S_{out}\) rỗng

Giả sử \(S_{in}\) có \(k\) phần tử. Chuyển \(k\) phần tử cần \(2k\) thao tác stack, sau đó pop phần tử đầu hàng đợi thêm \(1\) thao tác:

\[
c=2k+1.
\]

Sau khi chuyển, \(S_{in}\) rỗng. Thế năng giảm:

\[
\Delta\Phi=0-2k=-2k.
\]

Do đó:

\[
\hat c=(2k+1)-2k=1.
\]

Mọi thao tác đều có chi phí khấu hao không quá \(3\). Với \(m\) thao tác hàng đợi:

\[
\sum c_i\leq3m
\]

khi thế năng ban đầu bằng \(0\). Vì vậy, ENQUEUE và DEQUEUE đều có chi phí khấu hao \(O(1)\), dù một lần DEQUEUE riêng lẻ có thể phải chuyển nhiều phần tử.

### Vì sao không tính phần tử trong \(S_{out}\)?

Phần tử đã ở \(S_{out}\) không cần chuyển từ đầu vào sang đầu ra nữa. Nghĩa vụ chuyển đã được thanh toán. Khi DEQUEUE lấy một phần tử từ \(S_{out}\), chi phí chỉ là một lần pop; không cần thế năng dành riêng cho nó.

## 8. Kết hợp nhiều thành phần thế năng

Một cấu trúc dữ liệu có thể tích lũy nhiều loại công việc khác nhau. Khi đó, một biến đếm duy nhất không mô tả đầy đủ trạng thái.

Giả sử có hai loại công việc:

- \(q_1(D)\): số mục đang chờ sao chép.
- \(q_2(D)\): số mục đang chờ ghi.

Có thể thử hàm:

\[
\boxed{\Phi(D)=\alpha q_1(D)+\beta q_2(D)}
\]

với \(\alpha,\beta\geq0\).

Chi phí khấu hao của thao tác \(op\):

\[
\hat c
=
c
+\alpha\Delta q_1
+\beta\Delta q_2.
\]

Ta chọn \(\alpha\) để bù chi phí sao chép, chọn \(\beta\) để bù chi phí ghi. Sau đó kiểm tra mọi thao tác có làm một thành phần tăng mạnh hơn phần chi phí được trả hay không.

### Ví dụ cấu trúc có hai giai đoạn

Giả sử mỗi phần tử mới được thêm vào một bộ đệm. Sau đó:

1. Phần tử có thể phải nén trước khi ghi.
2. Phần tử đã nén được ghi xuống thiết bị.

Ta có thể đặt:

- \(q_c\): số phần tử chưa nén.
- \(q_w\): số phần tử đã nén nhưng chưa ghi.

Một dạng thế năng thử nghiệm:

\[
\Phi(D)=\alpha q_c+\beta q_w.
\]

Nếu thao tác thêm làm \(q_c\) tăng một, thế năng tăng \(\alpha\). Nếu thao tác nén chuyển một phần tử từ \(q_c\) sang \(q_w\), biến thiên là \(-\alpha+\beta\). Nếu thao tác ghi loại bỏ một phần tử khỏi \(q_w\), biến thiên là \(-\beta\).

Các hệ số cần phản ánh chi phí thực tế của nén và ghi. Việc viết tổng thế năng giúp nhìn thấy rõ công việc được chuyển từ giai đoạn này sang giai đoạn khác.

### Không cộng trùng một nghĩa vụ

Nếu một đơn vị công việc đã được tính trong \(q_1\), sau đó chuyển sang \(q_2\), phải giảm \(q_1\) khi tăng \(q_2\). Nếu chỉ tăng \(q_2\) mà không giảm \(q_1\), ta có thể tính cùng một nghĩa vụ hai lần và tạo ra một mô hình tín dụng không phản ánh trạng thái thật.

## 9. Khi nào dùng hàm thế năng phi tuyến?

Không phải công việc tồn đọng nào cũng có chi phí tỷ lệ tuyến tính với số lượng. Có trường hợp chi phí tương lai phụ thuộc vào ngưỡng hoặc tương tác giữa các thành phần.

Một số dạng có thể thử:

### Hàm tuyến tính

\[
\Phi(D)=\alpha q(D).
\]

Phù hợp khi mỗi đơn vị tồn đọng có chi phí xử lý gần như giống nhau.

### Hàm theo ngưỡng

\[
\Phi(D)=\alpha\max(0,q(D)-q_0).
\]

Phù hợp khi công việc chỉ bắt đầu tạo nghĩa vụ đáng kể sau một ngưỡng \(q_0\), hoặc khi cần tích lũy tín dụng trong vùng trạng thái cụ thể.

### Hàm bậc hai

\[
\Phi(D)=\alpha q(D)^2.
\]

Có thể phù hợp khi chi phí tương lai tăng nhanh theo số lượng tồn đọng, nhưng phải chứng minh biến thiên của hàm không làm chi phí khấu hao của thao tác tăng quá lớn. Không nên chọn hàm bậc hai chỉ vì muốn thế năng tăng nhanh.

### Hàm nhiều biến

\[
\Phi(D)=\alpha q_1(D)+\beta q_2(D)+\gamma q_1(D)q_2(D).
\]

Thành phần tích có thể mô hình hóa tương tác giữa hai loại công việc, nhưng thường làm việc tính biến thiên phức tạp hơn. Chỉ thêm nó khi có lý do từ cơ chế vận hành của cấu trúc.

Hàm thế năng càng phức tạp thì càng cần giải thích rõ mỗi thành phần đại diện cho nghĩa vụ nào. Một hàm đơn giản, có ý nghĩa và dễ kiểm tra thường hữu ích hơn một biểu thức khó diễn giải.

## 10. Kiểm tra một hàm thế năng có phù hợp không

Sau khi đề xuất \(\Phi\), hãy kiểm tra lần lượt các điều kiện sau.

### Tính không âm

Với mọi trạng thái hợp lệ:

\[
\Phi(D)\geq0.
\]

Nếu hàm có thể âm, tổng chi phí thực tế có thể vượt tổng chi phí khấu hao mà không có cận phù hợp từ thế năng cuối.

### Giá trị ban đầu

Tính rõ:

\[
\Phi(D_0).
\]

Nếu bằng \(0\), chứng minh tổng chi phí trực tiếp hơn. Nếu không, giữ lại giá trị này trong bất đẳng thức.

### Bao phủ công việc tương lai

Mỗi đơn vị thế năng phải gắn với một nghĩa vụ có thể giải thích. Nếu thao tác đắt cần sao chép \(k\) phần tử nhưng trạng thái chỉ tích lũy được \(k/2\) đơn vị tín dụng, hàm có thể quá yếu.

### Không làm thao tác tích lũy quá đắt

Một hàm quá lớn có thể làm \(\Delta\Phi\) dương rất mạnh khi thao tác rẻ tích lũy công việc. Khi đó, chi phí khấu hao của thao tác đó có thể không còn bị chặn bởi hằng số.

### Kiểm tra mọi nhánh

Nếu cấu trúc có thao tác thêm, xóa, mở rộng, thu nhỏ, chuyển vùng hoặc tái tổ chức, phải xét từng nhánh. Một hàm chỉ đúng cho thao tác phổ biến có thể thất bại ở trường hợp biên.

### Kiểm tra tổng theo chuỗi

Cuối cùng, viết lại:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m)
\]

và dùng các điều kiện đã chứng minh để suy ra cận tổng.

## 11. Hàm thế năng quá yếu và quá mạnh

### Quá yếu

Một hàm quá yếu không tích lũy đủ tín dụng để trả cho thao tác đắt.

Ví dụ, với bộ đếm nhị phân, nếu chọn \(\Phi(D)=0\), chi phí khấu hao của một lần tăng bằng số bit bị lật. Có những trạng thái mà một lần tăng tốn \(\Theta(\log n)\), nên không thể suy ra cận hằng số cho mỗi thao tác.

### Quá mạnh

Một hàm quá mạnh có thể làm thao tác rẻ có chi phí khấu hao lớn vì thế năng tăng quá nhanh.

Ví dụ, nếu chọn \(\Phi(D)=1000q(D)\) cho một cấu trúc mà mỗi lần thêm chỉ tạo một đơn vị công việc, chi phí khấu hao của thao tác thêm có thể tăng thêm \(1000\). Đây vẫn là hằng số nếu hệ số cố định, nhưng có thể không giúp chứng minh sắc hơn. Nếu hệ số phụ thuộc kích thước đầu vào, cận khấu hao có thể trở nên quá lớn.

Một hàm có thế năng lớn không tự động sai. Điều cần kiểm tra là tính không âm, thế năng ban đầu và cận của từng chi phí khấu hao.

### Không có một hàm duy nhất

Nhiều hàm thế năng có thể chứng minh cùng một cận. Ta ưu tiên hàm:

- Có ý nghĩa theo trạng thái.
- Tính biến thiên dễ dàng.
- Không âm.
- Đưa ra cận khấu hao đủ chặt.
- Dễ mở rộng khi thêm thao tác.

## 12. So sánh phương pháp thế năng với phương pháp kế toán

Hai phương pháp khấu hao thường được trình bày theo cách khác nhau:

- **Phương pháp kế toán:** gắn tín dụng trực tiếp với đối tượng hoặc phần tử; thao tác rẻ nộp thêm tín dụng, thao tác đắt sử dụng tín dụng đã có.
- **Phương pháp thế năng:** gắn một giá trị tổng thể với trạng thái của toàn cấu trúc; biến thiên thế năng biểu diễn lượng tín dụng tăng hoặc giảm.

Về bản chất, cả hai cùng phân bổ chi phí giữa các thao tác. Phương pháp thế năng thường thuận tiện khi có thể mô tả trạng thái bằng một hàm toán học.

| Câu hỏi | Kế toán | Thế năng |
|---|---|---|
| Tín dụng được gắn vào đâu? | Phần tử hoặc đối tượng | Trạng thái toàn cấu trúc |
| Theo dõi công việc | Số tín dụng còn lại | Giá trị \(\Phi(D)\) |
| Công thức chính | Tín dụng nạp và dùng | \(c_i+\Phi_i-\Phi_{i-1}\) |
| Phù hợp khi | Dễ chỉ ra phần tử giữ tín dụng | Dễ biểu diễn trạng thái bằng biến số |

Một hàm thế năng có thể được hiểu là tổng tín dụng được gắn vào các phần tử hoặc trạng thái con, nhưng không phải lúc nào cũng có cách phân rã đơn giản như vậy.

## 13. Mẫu giải bài toán chọn hàm thế năng

Khi trình bày một bài phân tích, có thể dùng mẫu sau:

**Mô hình cấu trúc:** nêu các biến trạng thái và thao tác được hỗ trợ.

**Chi phí thực tế:** xác định chi phí của thao tác thường và thao tác đắt.

**Công việc tích lũy:** mô tả phần trạng thái sẽ buộc thuật toán làm thêm việc trong tương lai.

**Hàm thế năng đề xuất:**

\[
\Phi(D)=\text{biểu thức theo các biến trạng thái}.
\]

**Điều kiện:** chứng minh \(\Phi(D)\geq0\) và tính \(\Phi(D_0)\).

**Phân tích từng thao tác:** tính \(c_i\), \(\Delta\Phi_i\) và \(\hat c_i\).

**Cận khấu hao:** chứng minh \(\hat c_i\leq K\) hoặc cận thích hợp.

**Cận tổng:** dùng phép cộng triệt tiêu các biến thiên thế năng để suy ra:

\[
\sum c_i\leq Km+\Phi(D_0).
\]

### Bảng phân tích mẫu

| Loại thao tác | Chi phí thực tế \(c\) | Biến thiên thế năng \(\Delta\Phi\) | Chi phí khấu hao |
|---|---:|---:|---:|
| Tích lũy công việc | \(c_s\) | Dương | \(c_s+\Delta\Phi\) |
| Không đổi công việc | \(c_n\) | \(0\) | \(c_n\) |
| Tiêu thụ công việc | \(c_e\) | Âm | \(c_e+\Delta\Phi\) |

Không cần mọi thao tác đều có cùng chi phí khấu hao. Chỉ cần tổng chi phí khấu hao của chuỗi có cận phù hợp và thế năng cuối thỏa điều kiện.

## 14. Những lỗi thường gặp

**Chọn hàm chỉ vì biểu thức đơn giản.** Hàm phải gắn với công việc còn tích lũy, không phải chỉ là một biến trạng thái dễ đếm.

**Không nói rõ công việc tương lai là gì.** Hãy giải thích mỗi đơn vị thế năng sẽ trả cho thao tác nào và vì sao.

**Quên thế năng ban đầu.** Nếu \(\Phi(D_0)\neq0\), phải giữ thành phần này trong bất đẳng thức tổng.

**Không chứng minh tính không âm.** Một hàm âm ở trạng thái cuối có thể làm mất cận trên tổng chi phí thực tế.

**Tính sai dấu của biến thiên.** Khi công việc được tiêu thụ, thế năng giảm và \(\Delta\Phi\) phải âm. Công thức là \(c+\Phi_{\mathrm{sau}}-\Phi_{\mathrm{trước}}\).

**Chỉ phân tích thao tác thường.** Phải xét cả mở rộng mảng, chuyển ngăn xếp, carry dài hoặc tái tổ chức.

**Đếm trùng nghĩa vụ.** Khi công việc chuyển từ giai đoạn này sang giai đoạn khác, cần giảm biến đếm cũ và tăng biến đếm mới.

**Chọn hệ số quá nhỏ.** Tín dụng không đủ trả cho chi phí của thao tác đắt.

**Chọn hệ số quá lớn mà không kiểm tra thao tác tích lũy.** Thế năng tăng mạnh có thể làm chi phí khấu hao của thao tác rẻ tăng theo kích thước đầu vào.

**Đồng nhất chi phí khấu hao với chi phí thực tế.** Một thao tác có thể rất đắt trong thực tế nhưng có chi phí khấu hao nhỏ nhờ tín dụng đã tích lũy.

**Kết luận trung bình mà không chỉ rõ chuỗi.** Cận khấu hao áp dụng cho mọi chuỗi thao tác hợp lệ bắt đầu từ trạng thái có thế năng đã được tính.

## 15. Bài tập tự kiểm tra

### Bài 1 — Công thức thế năng

Viết công thức chi phí khấu hao của thao tác thứ \(i\).

**Đáp án:**

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

### Bài 2 — Điều kiện không âm

Vì sao điều kiện \(\Phi(D)\geq0\) giúp suy ra cận trên cho tổng chi phí thực tế?

**Đáp án:** Vì tổng chi phí thực tế bằng tổng chi phí khấu hao cộng \(\Phi(D_0)-\Phi(D_m)\). Nếu thế năng cuối không âm thì tổng thực tế không vượt tổng khấu hao cộng thế năng ban đầu.

### Bài 3 — Bộ đếm nhị phân

Một bộ đếm có \(t\) bit 1 liên tiếp ở cuối. Một lần tăng lật bao nhiêu bit và chi phí thực tế là bao nhiêu?

**Đáp án:** Lật \(t\) bit 1 thành 0 và bit 0 kế tiếp thành 1, tổng \(t+1\) bit.

### Bài 4 — Chọn thế năng cho bộ đếm

Với thế năng bằng số bit 1, biến thiên thế năng trong một lần tăng có \(t\) bit 1 ở cuối là bao nhiêu?

**Đáp án:** \(t\) bit 1 bị xóa và một bit 0 thành 1, nên \(\Delta\Phi=1-t\).

### Bài 5 — Chi phí khấu hao bộ đếm

Từ kết quả bài 3 và bài 4, tính chi phí khấu hao.

**Đáp án:** \((t+1)+(1-t)=2\). Mỗi lần tăng có chi phí khấu hao hằng số.

### Bài 6 — Mảng động

Mảng có sức chứa \(C\), đang đầy \(n=C\), rồi tăng gấp đôi và thêm một phần tử. Với \(\Phi(n,C)=\max(0,2n-C)\), thế năng trước và sau là bao nhiêu?

**Đáp án:** Trước là \(C\). Sau khi \(C'=2C,n'=C+1\), thế năng là \(2\). Biến thiên là \(2-C\).

### Bài 7 — Mảng động và chi phí khấu hao

Chi phí thực tế của lần thêm gây mở rộng là \(C+1\). Tính chi phí khấu hao theo bài 6.

**Đáp án:** \((C+1)+(2-C)=3\).

### Bài 8 — Hàng đợi hai ngăn xếp

Vì sao chọn \(\Phi=2|S_{in}|\) cho hàng đợi hai ngăn xếp?

**Đáp án:** Mỗi phần tử trong \(S_{in}\) sẽ cần một pop và một push khi chuyển sang \(S_{out}\), tổng hai đơn vị công việc. Thế năng dành hai tín dụng cho mỗi phần tử.

### Bài 9 — Nhiều loại công việc

Một cấu trúc có \(q_1\) phần tử chờ sao chép và \(q_2\) phần tử chờ ghi. Viết một hàm thế năng tuyến tính có thể dùng.

**Đáp án:**

\[
\Phi=\alpha q_1+\beta q_2
\]

với \(\alpha,\beta\geq0\), được chọn theo chi phí xử lý mỗi loại công việc.

### Bài 10 — Chẩn đoán hàm thế năng

Một hàm thế năng không âm nhưng chi phí khấu hao của một thao tác tích lũy công việc tăng theo \(n\). Có thể kết luận chi phí khấu hao hằng số không?

**Đáp án:** Không. Cần kiểm tra cận của từng loại thao tác. Hàm không âm chỉ bảo đảm quan hệ giữa tổng thực tế và tổng khấu hao; nó không tự bảo đảm mỗi chi phí khấu hao bị chặn bởi hằng số.

## 16. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách chọn hàm thế năng theo công việc còn tích lũy khi có thể:

- Xác định trạng thái \(D_i\), chi phí thực tế \(c_i\) và thế năng \(\Phi(D_i)\).
- Dùng đúng công thức \(\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})\).
- Giải thích vì sao tổng biến thiên thế năng triệt tiêu thành hai đầu mút.
- Kiểm tra thế năng không âm và giá trị ban đầu.
- Xác định công việc bị trì hoãn trong trạng thái cấu trúc dữ liệu.
- Chọn biến đếm và hệ số theo chi phí xử lý tương lai.
- Tính chi phí khấu hao của thao tác tích lũy và thao tác tiêu thụ.
- Phân tích bộ đếm nhị phân với thế năng bằng số bit 1.
- Phân tích mảng động tăng gấp đôi với thế năng theo kích thước và sức chứa.
- Phân tích hàng đợi hai ngăn xếp với thế năng theo số phần tử đầu vào.
- Kết hợp nhiều thành phần thế năng mà không đếm trùng nghĩa vụ.
- Nhận diện hàm thế năng quá yếu, quá mạnh hoặc thiếu điều kiện.

Chọn hàm thế năng là quá trình mô hình hóa công việc chưa được thanh toán trong cấu trúc dữ liệu. Hãy bắt đầu từ trạng thái, tìm những đơn vị công việc sẽ phải xử lý trong tương lai, xác định chi phí của từng đơn vị rồi chọn hệ số để thế năng tích lũy đủ tín dụng. Sau đó, tính biến thiên cho từng thao tác và kiểm tra thế năng luôn không âm. Khi mô hình phản ánh đúng công việc còn tích lũy, phương pháp thế năng biến những thao tác đắt riêng lẻ thành một cận tổng có thể chứng minh cho cả chuỗi thao tác.
