# Chi phí tiền xử lý được chia sẻ giữa nhiều truy vấn

Khi cùng một tập dữ liệu được dùng để trả lời nhiều truy vấn, ta có thể trả chi phí tiền xử lý một lần rồi chia sẻ kết quả đó cho các truy vấn tiếp theo. Ví dụ, sắp xếp dữ liệu một lần để tìm kiếm nhị phân nhiều lần, xây chỉ mục cho cơ sở dữ liệu, tạo bảng băm, hoặc tính mảng tổng tiền tố để trả lời truy vấn đoạn. Cách làm này có thể giảm đáng kể tổng thời gian, nhưng chỉ có lợi khi số truy vấn đủ lớn và dữ liệu được tái sử dụng đủ lâu.

Gọi \(n\) là kích thước dữ liệu và \(q\) là số truy vấn được phục vụ trong một giai đoạn. Nếu tiền xử lý tốn \(P(n)\), mỗi truy vấn trực tiếp tốn \(D(n)\), còn mỗi truy vấn sau tiền xử lý tốn \(Q(n)\), thì:

\[
T_{\mathrm{direct}}(n,q)=qD(n)
\]

\[
T_{\mathrm{prepared}}(n,q)=P(n)+qQ(n)
\]

Tiền xử lý có lợi về tổng thời gian khi:

\[
\boxed{q\bigl(D(n)-Q(n)\bigr)>P(n)}
\]

Điều kiện này làm rõ vai trò của hai tham số \(n\) và \(q\): kích thước dữ liệu quyết định chi phí xây dựng và từng truy vấn, còn số truy vấn quyết định mức độ chia sẻ được chi phí xây dựng.

## 1. Mô hình chi phí có hai tham số

Trong nhiều bài toán, chỉ dùng \(n\) để mô tả độ phức tạp là chưa đủ. Cần thêm số truy vấn \(q\), số lần cập nhật \(u\), hoặc số giai đoạn dữ liệu ổn định.

Ta có thể mô tả tổng chi phí:

\[
T(n,q,u)=P(n)+qQ(n)+uU(n)
\]

Trong đó:

- \(P(n)\): chi phí tạo cấu trúc dùng chung từ dữ liệu kích thước \(n\).
- \(Q(n)\): chi phí trả lời một truy vấn khi cấu trúc đã sẵn sàng.
- \(U(n)\): chi phí cập nhật cấu trúc khi dữ liệu thay đổi.
- \(q\): số truy vấn trong giai đoạn đang xét.
- \(u\): số cập nhật hoặc số sự kiện làm chỉ mục cần được điều chỉnh.

Mô hình này có thể mở rộng để tính chi phí lưu trữ, mạng, I/O, đồng bộ và khởi động dịch vụ. Khi phân tích thuật toán, trước hết nên xác định đại lượng nào cần tối ưu: tổng số phép toán, thời gian hoàn thành, độ trễ mỗi truy vấn, thông lượng hay chi phí tài nguyên.

## 2. Tiền xử lý một lần, sử dụng nhiều lần

Giả sử ta có một tập dữ liệu cố định. Có hai cách trả lời truy vấn:

**Cách trực tiếp:** mỗi truy vấn quét dữ liệu gốc, không cần xây cấu trúc bổ sung.

\[
T_{\mathrm{direct}}=qD(n)
\]

**Cách có tiền xử lý:** xây cấu trúc dùng chung một lần, sau đó mỗi truy vấn dùng cấu trúc đó.

\[
T_{\mathrm{prepared}}=P(n)+qQ(n)
\]

Nếu \(Q(n)<D(n)\), phần tiết kiệm cho mỗi truy vấn là \(D(n)-Q(n)\). Sau \(q\) truy vấn, tổng phần tiết kiệm là \(q(D(n)-Q(n))\). Tiền xử lý đáng giá khi tổng phần tiết kiệm lớn hơn chi phí xây dựng.

Nếu \(Q(n)\geq D(n)\), tiền xử lý không giúp giảm tổng thời gian theo mô hình này, dù có thể còn lợi ích khác như giảm độ trễ đuôi, giảm tải lên nguồn dữ liệu hoặc hỗ trợ thêm loại truy vấn.

## 3. Suy ra ngưỡng hòa vốn

So sánh hai phương án:

\[
P(n)+qQ(n)<qD(n)
\]

Chuyển vế:

\[
P(n)<q(D(n)-Q(n))
\]

Nếu \(D(n)>Q(n)\), số truy vấn tối thiểu theo mô hình chi phí liên tục là:

\[
\boxed{q>\frac{P(n)}{D(n)-Q(n)}}
\]

Vì \(q\) là số nguyên, có thể lấy:

\[
q_{\min}=
\left\lfloor\frac{P(n)}{D(n)-Q(n)}\right\rfloor+1
\]

để phương án tiền xử lý có tổng chi phí nhỏ hơn. Nếu chỉ muốn hòa vốn, thay dấu bất đẳng thức nghiêm ngặt bằng dấu không nghiêm ngặt và xử lý trường hợp chia hết tương ứng.

Ngưỡng này chỉ có ý nghĩa khi các chi phí được đo cùng đơn vị và các giả định giữ nguyên trong suốt giai đoạn truy vấn. Nếu dữ liệu thay đổi, chỉ mục phải xây lại hoặc cập nhật; khi đó cần đưa các khoản này vào mô hình.

## 4. Ví dụ: sắp xếp một lần rồi tìm kiếm nhiều lần

Cho mảng có \(n\) phần tử chưa được sắp xếp. Ta cần trả lời \(q\) truy vấn tìm một giá trị.

### Quét tuyến tính

Mỗi truy vấn có thể phải kiểm tra toàn bộ \(n\) phần tử:

\[
D(n)=\Theta(n)
\]

Tổng chi phí:

\[
T_{\mathrm{scan}}(n,q)=\Theta(qn)
\]

### Sắp xếp trước và tìm kiếm nhị phân

Sắp xếp mảng một lần:

\[
P(n)=\Theta(n\log n)
\]

Sau đó mỗi truy vấn tìm kiếm nhị phân:

\[
Q(n)=\Theta(\log n)
\]

Tổng chi phí:

\[
T_{\mathrm{sort}}(n,q)
=\Theta(n\log n+q\log n)
\]

Nếu \(q\) nhỏ, chi phí sắp xếp có thể lớn hơn phần tiết kiệm từ các truy vấn. Khi \(q\) đủ lớn, chi phí sắp xếp được chia sẻ và tổng chi phí thấp hơn.

### Tính ngưỡng bằng số phép so sánh

Giả sử \(n=100.000\). Để minh họa, lấy chi phí sắp xếp xấp xỉ:

\[
P\approx n\log_2n
\approx100.000\cdot16{,}61
\approx1.661.000
\]

Quét tuyến tính có thể cần khoảng \(100.000\) phép so sánh cho một truy vấn; tìm kiếm nhị phân cần khoảng 17 phép so sánh. Ngưỡng hòa vốn xấp xỉ:

\[
q>
\frac{1.661.000}{100.000-17}
\approx16{,}62
\]

Theo mô hình đơn giản này, từ khoảng 17 truy vấn trở lên, sắp xếp trước có thể tiết kiệm tổng số phép so sánh. Đây chỉ là ước lượng: thuật toán sắp xếp thực tế, phân bố vị trí tìm thấy, chi phí di chuyển phần tử và hằng số triển khai có thể làm ngưỡng thay đổi.

## 5. Ví dụ: mảng tổng tiền tố cho truy vấn đoạn

Cho mảng \(A[1\ldots n]\). Mỗi truy vấn yêu cầu tính tổng đoạn:

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r}A[i]
\]

Nếu tính trực tiếp, một truy vấn có thể cần \(O(n)\) phép cộng trong trường hợp đoạn dài:

\[
D(n)=O(n)
\]

Ta có thể tiền xử lý mảng tổng tiền tố:

\[
P[0]=0,\qquad P[i]=P[i-1]+A[i]
\]

Sau đó:

\[
\boxed{\operatorname{sum}(l,r)=P[r]-P[l-1]}
\]

Chi phí xây dựng là \(O(n)\), còn mỗi truy vấn là \(O(1)\):

\[
T_{\mathrm{prefix}}(n,q)=O(n+q)
\]

So với \(O(qn)\) của cách tính trực tiếp, tiền xử lý thường có lợi khi có nhiều truy vấn. Cấu trúc dùng chung cần \(O(n)\) bộ nhớ. Nếu mảng thay đổi thường xuyên, một cập nhật có thể làm nhiều giá trị tiền tố phía sau mất hiệu lực; khi đó phải cân nhắc cấu trúc khác như Fenwick Tree hoặc Segment Tree, tùy loại cập nhật và truy vấn.

## 6. Ví dụ: chỉ mục và bảng băm

Một hệ thống có bảng dữ liệu \(n\) bản ghi và cần tìm bản ghi theo khóa.

- Không có chỉ mục, mỗi truy vấn có thể quét \(O(n)\) bản ghi.
- Chỉ mục sắp xếp có thể cần \(O(n\log n)\) thời gian xây dựng, sau đó truy vấn \(O(\log n)\).
- Bảng băm có thể xây dựng trong thời gian kỳ vọng \(O(n)\), sau đó truy vấn kỳ vọng \(O(1)\) dưới giả định về hàm băm, hệ số tải và mô hình đầu vào.

Chỉ mục và bảng băm tiêu tốn thêm bộ nhớ. Chúng cũng có chi phí cập nhật khi bản ghi được thêm, xóa hoặc sửa. Nếu dữ liệu chỉ được truy vấn một lần, quét trực tiếp đôi khi rẻ hơn toàn bộ chi phí xây dựng chỉ mục. Nếu cùng dữ liệu được truy vấn hàng nghìn lần, chi phí xây dựng được chia sẻ cho nhiều thao tác.

Không nên mô tả truy vấn bảng băm là \(O(1)\) worst-case nếu chỉ có bảo đảm kỳ vọng. Khi tính tổng chi phí, phải giữ nguyên loại bảo đảm của từng thành phần.

## 7. Chi phí trung bình trên mỗi truy vấn

Chia tổng chi phí cho \(q\) truy vấn, ta có chi phí trung bình theo lượt truy vấn:

\[
\boxed{
\overline T_{\mathrm{prepared}}(n,q)
=\frac{P(n)}q+Q(n)
}
\]

Thành phần \(P(n)/q\) là phần chi phí tiền xử lý được phân bổ cho mỗi truy vấn. Khi \(q\) tăng, phần này giảm:

\[
\lim_{q\to\infty}\frac{P(n)}q=0
\]

Do đó, với dữ liệu ổn định và nhiều truy vấn, chi phí trung bình mỗi truy vấn tiến gần \(Q(n)\). Tuy nhiên, điều này không có nghĩa tiền xử lý miễn phí: tổng chi phí vẫn chứa \(P(n)\), và hệ thống vẫn phải cấp bộ nhớ để giữ cấu trúc.

Nếu \(q=0\), biểu thức chia cho \(q\) không xác định và không có truy vấn nào để phân bổ chi phí. Nếu \(q\) rất nhỏ, nên so sánh tổng chi phí thay vì chỉ báo chi phí trung bình.

## 8. Nhiều loại truy vấn cùng chia sẻ một cấu trúc

Một chỉ mục có thể hỗ trợ nhiều loại truy vấn với chi phí khác nhau. Gọi \(q_i\) là số truy vấn loại \(i\), và \(Q_i(n)\) là chi phí cho mỗi truy vấn loại đó. Tổng chi phí:

\[
T(n,q_1,\ldots,q_k)
=P(n)+\sum_{i=1}^{k}q_iQ_i(n)
\]

Nếu không xây chỉ mục, chi phí trực tiếp của loại \(i\) là \(D_i(n)\), nên:

\[
T_{\mathrm{direct}}
=\sum_{i=1}^{k}q_iD_i(n)
\]

Tiền xử lý có lợi khi:

\[
P(n)<
\sum_{i=1}^{k}q_i\bigl(D_i(n)-Q_i(n)\bigr)
\]

Một loại truy vấn có thể được tăng tốc mạnh, trong khi loại khác hầu như không được cải thiện. Vì vậy, nên dùng phân bố truy vấn thực tế thay vì chỉ đánh giá chỉ mục bằng một truy vấn đại diện.

### Ví dụ

Một chỉ mục tìm theo mã khách hàng rất nhanh, nhưng truy vấn lọc theo một thuộc tính chưa được lập chỉ mục vẫn phải quét nhiều bản ghi. Nếu phần lớn tải là truy vấn theo mã, chỉ mục có thể đáng giá. Nếu tải chủ yếu là truy vấn lọc khác, lợi ích tổng thể có thể nhỏ.

## 9. Dự đoán số truy vấn và thời gian dữ liệu ổn định

Trong thực tế, số truy vấn \(q\) có thể chưa biết trước. Ta có thể dùng dự báo tải để ước lượng:

\[
\mathbb{E}[T]
=P(n)+\mathbb{E}[q]Q(n)
\]

so với:

\[
\mathbb{E}[T_{\mathrm{direct}}]
=\mathbb{E}[q]D(n)
\]

Nếu cấu trúc có thể tái sử dụng qua nhiều phiên hoặc nhiều người dùng, \(q\) cần tính trên toàn bộ phạm vi chia sẻ thực sự. Không được chia chi phí xây dựng cho những truy vấn không dùng cùng phiên bản dữ liệu hoặc không thể dùng chung chỉ mục.

Nếu dữ liệu chỉ ổn định trong một khoảng thời gian ngắn, gọi \(L\) là số truy vấn dự kiến trước lần thay đổi tiếp theo. Khi \(L\) thấp hơn ngưỡng hòa vốn, xây chỉ mục mới có thể không kịp thu hồi chi phí. Nếu \(L\) cao, việc tái sử dụng có thể có lợi.

## 10. Dữ liệu thay đổi: cập nhật hay xây lại?

Tiền xử lý chỉ có thể chia sẻ khi cấu trúc vẫn phản ánh đúng dữ liệu. Khi dữ liệu thay đổi, có ba cách phổ biến:

1. **Xây lại toàn bộ:** sau mỗi đợt thay đổi, tạo lại cấu trúc từ đầu.
2. **Cập nhật gia tăng:** điều chỉnh cấu trúc khi có bản ghi thêm, xóa hoặc sửa.
3. **Theo phiên bản hoặc theo lô:** gom thay đổi, rồi xây lại định kỳ hoặc tạo một lớp delta.

Gọi \(u\) là số cập nhật và \(U(n)\) là chi phí trung bình xử lý một cập nhật. Một mô hình đơn giản:

\[
T=P(n)+qQ(n)+uU(n)
\]

Nếu phải xây lại sau mỗi \(b\) cập nhật, có thể mô tả chi phí theo từng giai đoạn:

\[
T_{\mathrm{epoch}}
=P(n)+q_{\mathrm{epoch}}Q(n)
+T_{\mathrm{updates}}(b)
\]

Khi chọn chiến lược, phải so sánh chi phí xây lại với chi phí cập nhật gia tăng, đồng thời xét độ trễ do chỉ mục chưa phản ánh thay đổi mới nhất.

## 11. Nhiều giai đoạn dữ liệu và chi phí xây dựng lặp lại

Giả sử dữ liệu được chia thành \(e\) giai đoạn ổn định. Mỗi giai đoạn \(j\) có \(q_j\) truy vấn và cần tiền xử lý với chi phí \(P_j(n_j)\):

\[
T_{\mathrm{total}}
=\sum_{j=1}^{e}
\left(P_j(n_j)+q_jQ_j(n_j)\right)
\]

Nếu dùng cách trực tiếp:

\[
T_{\mathrm{direct}}
=\sum_{j=1}^{e}q_jD_j(n_j)
\]

Tiền xử lý chỉ có lợi tổng thể khi phần tiết kiệm trên tất cả các giai đoạn vượt tổng chi phí xây dựng. Một chỉ mục được xây lại quá thường xuyên có thể làm mất lợi ích của việc tăng tốc truy vấn.

Ví dụ, một báo cáo được tạo mỗi đêm từ dữ liệu mới có thể cần xây chỉ mục mỗi ngày. Nếu trong ngày có rất ít truy vấn, tiền xử lý sâu có thể không đáng giá. Nếu chỉ mục phục vụ nhiều ứng dụng trong suốt cả ngày, chi phí xây dựng được chia sẻ rộng hơn.

## 12. Bộ nhớ và chi phí duy trì cấu trúc dùng chung

Tiền xử lý thường tạo thêm dữ liệu:

- Mảng đã sắp xếp hoặc bản sao dữ liệu.
- Bảng băm và vùng dự phòng cho va chạm.
- Chỉ mục nhiều cấp.
- Mảng tổng tiền tố hoặc bảng thưa.
- Cache kết quả truy vấn.

Gọi \(S_P(n)\) là bộ nhớ của cấu trúc đã tiền xử lý. Một phương án có thể giảm tổng thời gian nhưng không phù hợp nếu:

\[
S_{\mathrm{base}}(n)+S_P(n)>S_{\mathrm{budget}}
\]

Khi bộ nhớ vượt ngân sách, hệ thống có thể phải phân trang, tải dữ liệu từ đĩa hoặc loại bỏ cache. Khi đó chi phí truy vấn thực tế có thể tăng mạnh và mô hình ban đầu không còn đúng.

Nếu nhiều người dùng cùng truy vấn một chỉ mục, chi phí xây dựng có thể chỉ trả một lần, nhưng cần xét đồng bộ truy cập, khóa, bộ nhớ cache và khả năng tranh chấp. Chia sẻ cấu trúc có thể giảm tổng bộ nhớ so với việc mỗi tiến trình xây bản sao riêng, nhưng có thể tăng chi phí đồng bộ.

## 13. Tổng chi phí khác với độ trễ của một truy vấn

Tiền xử lý thường làm tăng thời gian trước khi truy vấn đầu tiên được phục vụ. Vì vậy, cần phân biệt:

- **Tổng thời gian hoàn thành:** thời gian xây dựng cộng thời gian phục vụ tất cả truy vấn.
- **Thời gian chờ truy vấn đầu tiên:** có thể bao gồm toàn bộ chi phí khởi tạo.
- **Độ trễ truy vấn ổn định:** thời gian một truy vấn sau khi chỉ mục sẵn sàng.
- **Thông lượng:** số truy vấn xử lý trong một đơn vị thời gian.
- **Độ trễ đuôi:** p95, p99 của các truy vấn, có thể bị ảnh hưởng bởi tải xây dựng hoặc cập nhật.

Một hệ thống có thể có tổng thời gian thấp hơn sau một triệu truy vấn nhưng vẫn không phù hợp với ứng dụng cần phản hồi ngay cho truy vấn đầu tiên. Có thể dùng xây dựng nền, chỉ mục từng phần hoặc phục vụ tạm bằng cách trực tiếp để giảm thời gian khởi động, nhưng các lựa chọn này cần mô hình riêng.

## 14. Chia sẻ chi phí trong xử lý song song

Khi nhiều truy vấn được xử lý đồng thời, một cấu trúc tiền xử lý có thể được chia sẻ giữa các worker. Cần phân biệt:

- **Tổng công việc CPU:** tổng số phép toán của mọi worker.
- **Thời gian tường (wall-clock):** thời gian từ lúc bắt đầu đến khi hoàn thành.
- **Chi phí khởi tạo:** có thể chỉ phát sinh một lần hoặc lặp lại ở mỗi worker.
- **Chi phí sao chép và đồng bộ:** truyền cấu trúc, khóa, cache coherence và phân phối dữ liệu.

Nếu mỗi worker tự xây chỉ mục, hệ thống có thể lặp lại \(P(n)\) nhiều lần. Nếu xây một lần rồi chia sẻ, tổng công việc có thể giảm, nhưng việc chia sẻ có thể tạo nút thắt đồng bộ hoặc băng thông bộ nhớ.

Vì vậy, mô hình tổng chi phí có thể cần thêm số worker \(p\):

\[
T(n,q,p)=P(n)+T_{\mathrm{dispatch}}(q,p)
+qQ(n,p)+T_{\mathrm{sync}}(q,p)
\]

Không nên tự động chia thời gian tuần tự cho \(p\) để dự đoán tốc độ; phần tiền xử lý, chia sẻ dữ liệu và đồng bộ có thể không song song hoàn hảo.

## 15. Phân biệt chia sẻ chi phí với phân tích khấu hao

Hai ý tưởng có liên quan nhưng khác nhau:

- **Chia sẻ tiền xử lý:** một khoản chi phí thiết lập được dùng chung cho nhiều truy vấn. Ta thường phân bổ \(P(n)/q\) cho mỗi truy vấn trong một giai đoạn.
- **Phân tích khấu hao (amortized analysis):** chứng minh tổng chi phí của một chuỗi thao tác bị chặn, dù một số thao tác riêng lẻ có thể đắt. Kỹ thuật thường dùng gồm aggregate method, accounting method và potential method.

Ví dụ, xây một chỉ mục tốn \(P(n)\) rồi phục vụ \(q\) truy vấn là bài toán phân bổ chi phí dùng chung. Trong khi đó, một thao tác chèn vào dynamic array đôi khi phải cấp phát và sao chép toàn bộ mảng; phân tích khấu hao chứng minh chi phí trung bình trên mỗi thao tác của mọi chuỗi là \(O(1)\) trong mô hình phù hợp.

Không nên gọi mọi phép chia tổng chi phí cho số truy vấn là một chứng minh amortized analysis. Để có cận khấu hao, phải chứng minh tổng chi phí cho mọi tiền tố của chuỗi thao tác hoặc dùng một phương pháp khấu hao hợp lệ.

## 16. Mô hình chi phí có trọng số

Không phải mọi thao tác đều tốn như nhau. Nếu một lần đọc đĩa đắt hơn phép so sánh trong RAM, mô hình chỉ đếm số phép toán có thể không phản ánh thời gian thực.

Có thể đặt:

\[
T=c_bP_b+c_qP_q+c_uP_u+c_{\mathrm{io}}P_{\mathrm{io}}
\]

Trong đó \(P_b,P_q,P_u,P_{\mathrm{io}}\) là số đơn vị công việc tương ứng, còn \(c_*\) là chi phí đo hoặc ước lượng cho từng loại. Cách mô hình hóa này hữu ích khi so sánh:

- Xây chỉ mục tốn nhiều ghi tuần tự nhưng giảm đọc ngẫu nhiên.
- Tiền xử lý nén tốn CPU nhưng giảm băng thông lưu trữ.
- Cache giữ dữ liệu trong RAM để giảm truy cập mạng hoặc đĩa.

Các hệ số nên được đo trong môi trường mục tiêu hoặc lấy từ mô hình phần cứng đã xác định. Nếu chỉ là ước lượng, cần ghi rõ và kiểm tra độ nhạy của kết luận khi các hệ số thay đổi.

## 17. Phân tích độ nhạy theo số truy vấn

Từ:

\[
\overline T(q)=\frac{P}{q}+Q
\]

ta thấy chi phí trung bình giảm khi \(q\) tăng. Nhưng lợi ích biên của việc tăng thêm một truy vấn cũng giảm:

\[
\overline T(q)-Q=\frac{P}{q}
\]

Điều này giúp trả lời câu hỏi “cần bao nhiêu truy vấn để tiền xử lý đáng giá?”. Nếu có một ngưỡng ngân sách \(B\) cho chi phí trung bình mỗi truy vấn:

\[
\frac{P}{q}+Q\leq B
\]

với \(B>Q\), ta cần:

\[
\boxed{q\geq\frac{P}{B-Q}}
\]

Nếu \(B\leq Q\), không có số truy vấn hữu hạn nào làm chi phí trung bình nhỏ hơn hoặc bằng \(B\) trong mô hình này.

## 18. Những lỗi thường gặp

**Chỉ tính chi phí truy vấn sau tiền xử lý.** Phải cộng chi phí xây dựng và cập nhật.

**Chia chi phí xây dựng cho số truy vấn dự kiến nhưng không kiểm tra phạm vi dùng chung.** Chỉ những truy vấn dùng cùng cấu trúc và cùng phiên bản dữ liệu mới chia sẻ được chi phí.

**Bỏ qua số truy vấn hòa vốn.** Một chỉ mục nhanh hơn mỗi truy vấn vẫn có thể làm tổng thời gian tăng nếu chỉ có ít truy vấn.

**So sánh các đại lượng khác đơn vị.** Số phép so sánh, mili giây, I/O và byte phải được quy đổi hoặc phân tích riêng.

**Giả định dữ liệu không đổi.** Nếu chỉ mục lỗi thời hoặc phải xây lại thường xuyên, chi phí duy trì có thể lấn át lợi ích.

**Đồng nhất chi phí trung bình với worst-case.** Chi phí tiền xử lý phân bổ trên nhiều truy vấn không làm mọi truy vấn riêng lẻ có độ trễ thấp.

**Bỏ qua bộ nhớ cấu trúc.** Chỉ mục có thể làm hệ thống vượt ngân sách RAM và phát sinh phân trang hoặc I/O.

**Nhầm chia sẻ tiền xử lý với amortized analysis.** Phân tích khấu hao cần chứng minh giới hạn tổng chi phí của chuỗi thao tác.

**Bỏ qua chi phí song song và đồng bộ.** Một cấu trúc dùng chung có thể tiết kiệm công việc nhưng gây tranh chấp truy cập.

**Dùng Big-O để dự đoán chính xác ngưỡng hòa vốn.** Ngưỡng thực tế phụ thuộc hằng số, phân bố truy vấn và phần cứng.

## 19. Quy trình phân tích tiền xử lý dùng chung

1. **Xác định tham số:** kích thước dữ liệu \(n\), số truy vấn \(q\), số cập nhật \(u\), số giai đoạn dữ liệu ổn định và số worker nếu có.
2. **Xác định phương án trực tiếp:** tính \(D_i(n)\) cho từng loại truy vấn.
3. **Xác định cấu trúc dùng chung:** mô tả dữ liệu được tạo, chi phí xây \(P(n)\), bộ nhớ \(S_P(n)\) và cách tái sử dụng.
4. **Tính chi phí truy vấn sau chuẩn bị:** xác định \(Q_i(n)\) theo từng loại truy vấn.
5. **Tính ngưỡng hòa vốn:** giải bất đẳng thức tổng chi phí giữa hai phương án.
6. **Tính chi phí vòng đời:** cộng tiền xử lý, truy vấn, cập nhật, xây lại và vô hiệu hóa.
7. **Kiểm tra phạm vi chia sẻ:** xác định truy vấn nào dùng cùng chỉ mục và trong bao lâu.
8. **Kiểm tra ngân sách bộ nhớ:** tính cấu trúc có vừa RAM và có gây áp lực cache hoặc I/O không.
9. **Tách các mục tiêu hiệu năng:** tổng thời gian, thời gian truy vấn đầu, độ trễ ổn định, thông lượng và độ trễ đuôi.
10. **Đối chiếu bằng đo thực nghiệm:** đo chi phí xây, truy vấn và cập nhật riêng; sau đó kiểm tra tổng theo tải thực tế.
11. **Nêu giả định:** dữ liệu ổn định, phân bố truy vấn, hằng số chi phí, mức song song và loại bảo đảm worst-case hay kỳ vọng.

## 20. Bài tập tự kiểm tra

**Bài 1.** Tiền xử lý tốn 900 đơn vị công việc. Truy vấn trực tiếp tốn 50 đơn vị, truy vấn sau tiền xử lý tốn 5 đơn vị. Cần ít nhất bao nhiêu truy vấn để tổng chi phí phương án tiền xử lý nhỏ hơn phương án trực tiếp?

Đáp án:

\[
q>\frac{900}{50-5}=20
\]

Vì cần bất đẳng thức nghiêm ngặt, tối thiểu 21 truy vấn.

**Bài 2.** Xây mảng tổng tiền tố tốn \(O(n)\), mỗi truy vấn đoạn trực tiếp tốn \(O(n)\), còn sau tiền xử lý tốn \(O(1)\). Tổng thời gian của hai phương án là gì?

Đáp án:

\[
T_{\mathrm{direct}}=O(qn),\qquad
T_{\mathrm{prefix}}=O(n+q)
\]

**Bài 3.** Vì sao chỉ mục có thể không đáng giá khi dữ liệu thay đổi liên tục?

Đáp án: Chi phí cập nhật hoặc xây lại chỉ mục có thể phát sinh thường xuyên, khiến tổng chi phí duy trì lớn hơn phần tiết kiệm từ truy vấn.

**Bài 4.** Một cấu trúc dùng chung tốn 1.200 đơn vị để xây, mỗi truy vấn trực tiếp tốn 30 đơn vị và sau xây chỉ mục tốn 10 đơn vị. Nếu dự kiến có 40 truy vấn, phương án nào ít tốn công hơn?

Đáp án:

\[
T_{\mathrm{direct}}=40\cdot30=1200
\]

\[
T_{\mathrm{prepared}}=1200+40\cdot10=1600
\]

Quét trực tiếp rẻ hơn trong giai đoạn này.

**Bài 5.** Công thức \(\frac{P(n)}q+Q(n)\) biểu diễn điều gì?

Đáp án: Chi phí trung bình được phân bổ cho mỗi truy vấn, gồm phần tiền xử lý chia đều cho \(q\) truy vấn và chi phí truy vấn sau chuẩn bị.

**Bài 6.** Vì sao không thể gọi ngay \((P+qQ)/q\) là một chứng minh amortized analysis?

Đáp án: Đây là phép phân bổ chi phí xây dựng dùng chung cho một tải truy vấn xác định. Phân tích khấu hao cần chứng minh giới hạn tổng chi phí cho mọi chuỗi thao tác hợp lệ, kể cả các tiền tố của chuỗi theo phương pháp đã chọn.

## 21. Kết luận

Tiền xử lý được chia sẻ giữa nhiều truy vấn là một cách chuyển chi phí từ từng truy vấn sang một khoản thiết lập dùng chung. Với \(P(n)\) là chi phí xây dựng, \(D(n)\) là chi phí truy vấn trực tiếp và \(Q(n)\) là chi phí sau tiền xử lý, phương án chuẩn bị có lợi về tổng thời gian khi:

\[
q(D(n)-Q(n))>P(n)
\]

Số truy vấn, kích thước dữ liệu, tần suất cập nhật, số giai đoạn ổn định và bộ nhớ dành cho cấu trúc đều ảnh hưởng quyết định. Cần tính đủ chi phí xây dựng, truy vấn, cập nhật và xây lại; đồng thời tách tổng thời gian khỏi độ trễ của truy vấn đầu tiên và độ trễ ổn định. Phân bổ một khoản tiền xử lý cho nhiều truy vấn có liên hệ với tư duy khấu hao, nhưng không thay thế chứng minh amortized analysis cho một chuỗi thao tác. Một mô hình tốt phải nói rõ phạm vi chia sẻ, đơn vị chi phí và giả định về tải trước khi kết luận tiền xử lý có đáng giá hay không.
