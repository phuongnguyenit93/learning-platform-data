# Dữ liệu đến dần và quyết định trước khi biết toàn bộ đầu vào

Trong nhiều bài toán, thuật toán nhận toàn bộ đầu vào trước khi bắt đầu tính toán. Nhưng các hệ thống thực tế thường phải xử lý yêu cầu, sự kiện hoặc dữ liệu ngay khi chúng xuất hiện. Bộ lập lịch phải quyết định giao công việc cho máy nào trước khi biết các công việc tiếp theo; bộ nhớ đệm phải chọn trang nào bị thay thế trước khi biết truy vấn kế tiếp; hệ thống vận tải phải phân bổ phương tiện khi nhu cầu tương lai chưa rõ.

Đây là bối cảnh của **thuật toán trực tuyến** (online algorithm). Thuật toán nhìn thấy đầu vào theo từng phần, duy trì trạng thái và đưa ra quyết định dựa trên những gì đã nhận. Một quyết định có thể không thể đảo ngược, hoặc việc sửa lại quyết định cũ phải trả thêm chi phí. Vì không biết phần tương lai, thuật toán cần được đánh giá bằng cách so sánh với một lời giải tối ưu có thêm thông tin, đồng thời xét các chuỗi đầu vào bất lợi.

Mô hình trực tuyến giúp trả lời ba câu hỏi: thuật toán được phép biết gì tại thời điểm ra quyết định, chi phí của nó tăng thế nào theo chuỗi yêu cầu, và mức thiệt hại tối đa so với lời giải tối ưu biết trước toàn bộ chuỗi là bao nhiêu. Bài học này trình bày mô hình online, phân tích cạnh tranh, đối thủ, thuật toán ngẫu nhiên, các ví dụ kinh điển và những giới hạn cần nêu khi áp dụng.

## 1. Bài toán trực tuyến và ngoại tuyến

Trong mô hình **ngoại tuyến** (offline), thuật toán nhận toàn bộ đầu vào trước khi quyết định cách xử lý. Nó có thể sắp xếp dữ liệu, lập kế hoạch hoặc tối ưu toàn cục dựa trên mọi phần tử.

Trong mô hình **trực tuyến** (online), đầu vào xuất hiện theo một chuỗi:

\[
\sigma=(x_1,x_2,\ldots,x_n)
\]

Khi nhận \(x_t\), thuật toán chỉ biết tiền tố:

\[
\sigma_t=(x_1,x_2,\ldots,x_t)
\]

và trạng thái do chính nó duy trì từ các bước trước. Nó không được dùng \(x_{t+1},\ldots,x_n\) để đưa ra quyết định tại thời điểm \(t\).

Một thuật toán online có thể lưu lịch sử, dùng bộ nhớ lớn hoặc thực hiện tính toán phức tạp trên tiền tố đã nhận. Tính chất trực tuyến chủ yếu nói về **thông tin tương lai và thời điểm ra quyết định**, không tự động có nghĩa là thuật toán dùng ít bộ nhớ.

### Ví dụ

Một dịch vụ nhận các yêu cầu đọc trang dữ liệu. Mỗi yêu cầu đến, hệ thống phải quyết định:

- Trang đã ở trong cache thì phục vụ trực tiếp.
- Trang chưa có thì nạp từ bộ nhớ chậm.
- Nếu cache đầy, phải chọn một trang hiện tại để loại bỏ.

Hệ thống không biết yêu cầu tiếp theo sẽ là trang nào. Quyết định loại bỏ trang có thể ảnh hưởng chi phí của nhiều yêu cầu sau đó.

## 2. Mô hình hình thức của thuật toán online

Một mô hình cơ bản gồm:

- **Chuỗi yêu cầu** \(\sigma=(x_1,\ldots,x_n)\).
- **Trạng thái** \(s_t\) sau khi xử lý \(t\) yêu cầu.
- **Quyết định** \(a_t\), được chọn từ trạng thái và yêu cầu hiện tại.
- **Chi phí tức thời** \(c_t\).
- **Tổng chi phí**:

\[
\operatorname{ALG}(\sigma)=\sum_{t=1}^{n}c_t
\]

Quá trình chuyển trạng thái có thể viết:

\[
s_t=F(s_{t-1},x_t,a_t)
\]

và quyết định của thuật toán có dạng:

\[
a_t=G(s_{t-1},x_t)
\]

Với thuật toán tất định, \(G\) không dùng ngẫu nhiên. Với thuật toán ngẫu nhiên, quyết định còn phụ thuộc vào các lựa chọn ngẫu nhiên bên trong.

Điều kiện online yêu cầu \(a_t\) chỉ phụ thuộc thông tin đã có tại thời điểm \(t\), không phụ thuộc phần chưa đến của chuỗi.

## 3. Quyết định có thể đảo ngược hay không

Không phải mọi thuật toán online đều phải chốt quyết định vĩnh viễn ngay khi nhận một phần tử. Có thể chia thành một số dạng:

- **Quyết định không thể đảo ngược:** một công việc đã giao cho máy thì không thể chuyển lại.
- **Quyết định có thể sửa với chi phí:** một lịch đã lập có thể điều chỉnh nhưng phải di chuyển công việc hoặc trả phí.
- **Quyết định trì hoãn:** thuật toán giữ một phần dữ liệu trong buffer để chờ thêm thông tin trước khi cam kết.
- **Quyết định theo phiên bản:** thuật toán công bố kết quả tạm thời rồi cập nhật khi có dữ liệu mới.

Buffer hoặc lookahead có thể cải thiện chất lượng quyết định, nhưng thường làm tăng bộ nhớ, độ trễ hoặc chi phí cập nhật. Khi phân tích, cần mô tả rõ thuật toán được phép trì hoãn bao lâu và được phép sửa những gì.

## 4. Đánh giá bằng phân tích cạnh tranh

Một thuật toán online thường được so sánh với lời giải tối ưu offline trên cùng chuỗi yêu cầu. Gọi:

- \(\operatorname{ALG}(\sigma)\): chi phí thuật toán online.
- \(\operatorname{OPT}(\sigma)\): chi phí của lời giải tối ưu biết trước toàn bộ \(\sigma\), nhưng tuân thủ cùng quy tắc và tài nguyên của bài toán.

Với bài toán tối thiểu hóa, thuật toán là \(c\)-competitive nếu tồn tại hằng số cộng \(\beta\) sao cho với mọi chuỗi \(\sigma\):

\[
\boxed{
\operatorname{ALG}(\sigma)
\leq c\operatorname{OPT}(\sigma)+\beta
}
\]

Hằng số \(c\) là competitive ratio; \(\beta\) cho phép bỏ qua một khoản chi phí khởi tạo hữu hạn. Nếu \(\beta=0\), ta có dạng bất đẳng thức thuần.

Với bài toán tối đa hóa, chiều so sánh được đảo lại:

\[
\operatorname{ALG}(\sigma)
\geq \frac{1}{c}\operatorname{OPT}(\sigma)-\beta
\]

theo một quy ước thường dùng. Khi đọc một kết quả competitive ratio, phải kiểm tra bài toán là tối thiểu hóa hay tối đa hóa và tác giả dùng dạng bất đẳng thức nào.

### Vì sao cần OPT?

OPT là chuẩn so sánh có thông tin tương lai. Nó cho biết thuật toán online mất thêm bao nhiêu do phải ra quyết định khi chưa biết phần tiếp theo.

OPT không phải một thuật toán mà hệ thống thực tế có thể chạy nếu không có dữ liệu tương lai. Đây là một chuẩn phân tích để đánh giá chất lượng quyết định.

## 5. Ví dụ đơn giản về tỷ lệ cạnh tranh

Giả sử một thuật toán online có chi phí tối đa 120 trên mọi chuỗi trong một lớp đầu vào, còn OPT có chi phí ít nhất 40 trên lớp đó. Nếu có thể chứng minh:

\[
\operatorname{ALG}(\sigma)\leq3\operatorname{OPT}(\sigma)+5
\]

với mọi \(\sigma\), ta gọi thuật toán là 3-competitive với hằng số cộng 5.

Không đủ nếu chỉ lấy một vài chuỗi thử nghiệm rồi thấy tỷ lệ chi phí gần 3. Competitive analysis là một chứng minh worst-case trên mọi chuỗi hợp lệ thuộc mô hình đã định nghĩa.

## 6. Đối thủ và chuỗi đầu vào bất lợi

Đối thủ (adversary) là cách mô hình hóa việc đầu vào có thể được chọn để làm thuật toán online tốn kém. Vì thuật toán không biết tương lai, đối thủ có thể chọn các yêu cầu khiến quyết định trước đó trở nên bất lợi.

Một chứng minh cận dưới thường có dạng:

1. Xét mọi quyết định mà thuật toán có thể đưa ra khi chỉ thấy tiền tố.
2. Xây dựng hoặc mô tả một chuỗi yêu cầu bất lợi.
3. Chứng minh thuật toán phải trả chi phí ít nhất \(A\).
4. Chứng minh OPT trên cùng chuỗi chỉ trả chi phí \(B\).
5. Suy ra competitive ratio không thể nhỏ hơn một ngưỡng nhất định.

Đối thủ trong phân tích không nhất thiết là một thành phần phần mềm thực tế. Nó là công cụ chứng minh giới hạn thông tin của thuật toán.

### Đối thủ thích nghi và đối thủ không thích nghi

- **Đối thủ không thích nghi (oblivious):** chọn toàn bộ chuỗi trước khi biết các lựa chọn ngẫu nhiên của thuật toán.
- **Đối thủ thích nghi (adaptive):** có thể chọn yêu cầu tiếp theo dựa trên hành vi hoặc trạng thái quan sát được của thuật toán.

Với thuật toán ngẫu nhiên, hai mô hình này có thể cho competitive ratio khác nhau. Một kết quả cho đối thủ oblivious không tự động áp dụng cho đối thủ adaptive.

## 7. Ví dụ kinh điển: bài toán thuê hay mua (Ski Rental)

Một người cần dùng thiết bị trượt tuyết trong một số ngày liên tiếp nhưng chưa biết mùa trượt kéo dài bao lâu.

- Thuê mỗi ngày tốn 1 đơn vị.
- Mua thiết bị tốn \(B\) đơn vị và có thể dùng trong các ngày còn lại.
- Thời lượng thực tế \(t\) chỉ được biết dần theo thời gian.

OPT biết trước \(t\), nên chi phí:

\[
\operatorname{OPT}(t)=\min(t,B)
\]

Nếu biết mùa kéo dài ít hơn \(B\) ngày, OPT thuê từng ngày. Nếu mùa kéo dài ít nhất \(B\) ngày, OPT mua ngay từ đầu.

### Chiến lược online đơn giản

Thuê trong \(B\) ngày đầu. Nếu vẫn cần thiết bị vào ngày tiếp theo, mua thiết bị trước khi sử dụng ngày đó.

Chi phí của chiến lược:

\[
\operatorname{ALG}(t)=
\begin{cases}
t,&t\leq B\\
2B,&t>B
\end{cases}
\]

Nếu \(t\leq B\), chiến lược chỉ thuê và bằng OPT. Nếu \(t>B\), chiến lược đã trả \(B\) tiền thuê rồi mua với giá \(B\), tổng \(2B\), trong khi OPT chỉ trả \(B\).

Do đó:

\[
\operatorname{ALG}(t)\leq2\operatorname{OPT}(t)
\]

Chiến lược là 2-competitive.

### Vì sao không mua ngay?

Nếu mua ngay, chi phí là \(B\) ngay cả khi mùa kết thúc sau một ngày. OPT trong trường hợp đó chỉ tốn 1. Tỷ lệ có thể lên đến \(B\).

### Vì sao không thuê mãi?

Nếu mùa kéo dài rất lâu, tổng tiền thuê tăng theo \(t\), trong khi OPT mua thiết bị với giá \(B\). Tỷ lệ chi phí có thể tăng không giới hạn khi \(t\) tăng.

Ski Rental minh họa việc thuật toán phải cân bằng giữa quyết định sớm và rủi ro chờ đợi. Các chiến lược ngẫu nhiên có thể cải thiện competitive ratio trong những mô hình đối thủ cụ thể, nhưng phải nêu rõ cách chọn ngẫu nhiên và loại đối thủ.

## 8. Ví dụ: bài toán thay thế trang trong cache

Cache có dung lượng \(k\) trang. Khi nhận yêu cầu trang:

- Nếu trang đã có trong cache, xảy ra hit và không cần nạp lại.
- Nếu trang chưa có, xảy ra miss và phải nạp trang.
- Nếu cache đầy, thuật toán phải chọn một trang để loại bỏ.

Thuật toán online không biết trang nào sẽ được yêu cầu trong tương lai.

Một chính sách phổ biến là **LRU (Least Recently Used)**: loại trang lâu nhất chưa được truy cập. LRU chỉ cần lịch sử truy cập gần đây và có thể cập nhật sau mỗi yêu cầu.

Với bài toán paging chuẩn, cache chứa \(k\) trang, chi phí được tính bằng số page fault và OPT biết trước chuỗi yêu cầu, LRU có competitive ratio \(k\) (với quy ước chuẩn cho cache paging). Kết quả này là bảo đảm worst-case; trên tải có tính cục bộ thời gian, LRU thường có hành vi thực nghiệm tốt hơn cận worst-case.

### Minh họa

Giả sử cache chứa 3 trang và chuỗi yêu cầu:

\[
A,B,C,A,D
\]

Sau khi nạp \(A,B,C\), yêu cầu \(A\) là hit. Khi \(D\) đến, LRU loại \(B\), vì \(B\) là trang ít được dùng gần đây nhất. Nếu yêu cầu tiếp theo là \(B\), hệ thống sẽ miss. Một chính sách biết trước tương lai có thể chọn loại \(C\) nếu \(C\) còn lâu mới được yêu cầu.

Ví dụ cho thấy một quyết định hợp lý theo lịch sử có thể không tối ưu khi nhìn lại toàn bộ chuỗi.

## 9. Lookahead và buffer

Một thuật toán online có thể được cấp một lượng thông tin tương lai giới hạn:

- **Lookahead \(r\):** được nhìn trước \(r\) yêu cầu tiếp theo.
- **Buffer kích thước \(b\):** giữ tối đa \(b\) phần tử trước khi quyết định thứ tự xử lý hoặc cam kết.
- **Batching:** gom một nhóm yêu cầu rồi tối ưu cục bộ trước khi xử lý.

Thông tin bổ sung có thể giảm competitive ratio, nhưng đổi lại:

- Tăng độ trễ vì phải chờ thêm dữ liệu.
- Tăng bộ nhớ cho buffer.
- Tăng chi phí sắp xếp hoặc lập kế hoạch theo lô.
- Có thể giảm thông lượng nếu chờ đủ batch.

Vì thế, mô hình online thực tế thường có tham số lookahead hoặc kích thước batch. Kết quả cần so sánh các thuật toán trong cùng điều kiện thông tin.

## 10. Thuật toán online ngẫu nhiên

Thuật toán online có thể dùng ngẫu nhiên để tránh bị một chuỗi đầu vào cố định khai thác theo cách tất định. Khi đó chi phí \(\operatorname{ALG}(\sigma)\) là biến ngẫu nhiên.

Một dạng bảo đảm ngẫu nhiên thường viết:

\[
\mathbb{E}[\operatorname{ALG}(\sigma)]
\leq c\operatorname{OPT}(\sigma)+\beta
\]

với kỳ vọng lấy theo lựa chọn ngẫu nhiên của thuật toán và chuỗi \(\sigma\) được cố định trước đối với đối thủ oblivious.

Đây là expected competitive ratio. Nó không khẳng định mọi lần chạy đều có chi phí nhỏ hơn \(c\operatorname{OPT}+\beta\); một số lần chạy có thể đắt hơn.

Nếu đối thủ được phép quan sát các lựa chọn ngẫu nhiên trước khi quyết định yêu cầu tiếp theo, phải dùng mô hình adaptive và chứng minh riêng. Không được bỏ qua cách đối thủ tương tác với ngẫu nhiên.

## 11. Competitive analysis khác average-case analysis

Hai cách phân tích này trả lời những câu hỏi khác nhau:

| Khía cạnh | Competitive analysis | Average-case analysis |
|---|---|---|
| Đối tượng so sánh | OPT trên cùng chuỗi | Kỳ vọng theo phân phối đầu vào |
| Tương lai | OPT biết toàn bộ chuỗi; online chỉ biết tiền tố | Phân phối đầu vào được giả định trước |
| Loại kết quả | Tỷ lệ hoặc cận chi phí worst-case trên chuỗi | Chi phí trung bình theo mô hình xác suất |
| Cần phân phối đầu vào? | Không nhất thiết | Có |
| Câu hỏi chính | Mất bao nhiêu do thiếu thông tin tương lai? | Chi phí trung bình trên dữ liệu theo phân phối nào? |

Một thuật toán có competitive ratio tốt vẫn có thể có chi phí trung bình cao nếu bài toán có chi phí cơ sở lớn. Ngược lại, thuật toán có average-case tốt dưới một phân phối có thể rất kém trên chuỗi đối kháng.

## 12. Competitive analysis khác amortized analysis

Phân tích khấu hao (amortized analysis) xét tổng chi phí của một chuỗi thao tác hợp lệ để chứng minh chi phí trung bình khấu hao trên mỗi thao tác bị chặn. Nó không cần biết trước tương lai và thường áp dụng cho cấu trúc dữ liệu như dynamic array, stack có thao tác multipop hoặc union-find.

Competitive analysis so sánh chi phí online với OPT biết trước toàn bộ chuỗi. Hai kỹ thuật có thể cùng xuất hiện:

- Amortized analysis có thể chứng minh tổng chi phí nội tại của một chính sách online.
- Competitive analysis đánh giá chính sách đó so với quyết định offline tối ưu.

Ví dụ, thao tác thêm phần tử vào dynamic array có chi phí khấu hao \(O(1)\), nhưng điều đó không nói chính sách thay thế trang nào là tốt nhất so với OPT. Đó là hai câu hỏi khác nhau.

## 13. Cận dưới cho thuật toán online

Để chứng minh không thuật toán online nào có thể đạt competitive ratio tốt hơn một giá trị, thường dùng lập luận đối thủ.

Ý tưởng tổng quát:

1. Xét trạng thái mà thuật toán có thể quan sát tại một thời điểm.
2. Xây dựng nhiều khả năng tương lai cùng phù hợp với tiền tố hiện tại.
3. Vì thuật toán chưa phân biệt được các tương lai đó, quyết định hiện tại không thể tối ưu cho tất cả.
4. Chọn nhánh tương lai làm quyết định đã đưa ra trở nên tốn kém.
5. So sánh chi phí online và offline trên chuỗi được tạo.

Trong paging, khi cache có \(k\) trang, đối thủ có thể yêu cầu các trang khiến một chính sách online liên tục phải nạp trang, trong khi OPT biết trước có thể chọn trang giữ lại tốt hơn. Kết quả chuẩn cho biết mọi thuật toán paging tất định có competitive ratio ít nhất \(k\) trong mô hình paging chuẩn.

Một cận dưới chỉ có giá trị trong mô hình đã nêu. Nếu thay đổi dung lượng cache, cho lookahead, cho phép buffer hoặc đổi cách tính chi phí, cận có thể thay đổi.

## 14. Các tham số ảnh hưởng chất lượng thuật toán online

Ngoài kích thước chuỗi \(n\), nhiều bài toán cần các tham số khác:

- \(k\): dung lượng cache hoặc số tài nguyên.
- \(r\): số bước lookahead.
- \(b\): kích thước buffer.
- \(p\): số máy hoặc worker.
- \(\lambda\): tốc độ đến của yêu cầu.
- \(B\): chi phí mua hoặc thiết lập trong bài toán thuê hay mua.

Competitive ratio có thể phụ thuộc vào các tham số này. Ví dụ, paging chuẩn có ratio phụ thuộc \(k\); tăng cache có thể giảm số miss nhưng làm tăng chi phí bộ nhớ.

Khi viết kết quả, cần nêu rõ ratio là hằng số độc lập với \(n\), hay phụ thuộc \(k\), \(r\), \(b\) hoặc tham số khác.

## 15. Mô hình chi phí thực tế: tổng chi phí và độ trễ

Trong hệ thống vận hành, chi phí online không chỉ là số quyết định sai hoặc số page fault. Có thể cần đo:

- Số thao tác CPU.
- Số lần đọc/ghi bộ nhớ hoặc đĩa.
- Chi phí di chuyển dữ liệu.
- Độ trễ từ khi nhận yêu cầu đến khi phản hồi.
- Thông lượng theo thời gian.
- Chi phí sửa hoặc hủy quyết định trước.

Một thuật toán có competitive ratio tốt theo số lần miss chưa chắc tối ưu độ trễ thực tế nếu mỗi miss có chi phí khác nhau. Khi đó cần dùng mô hình chi phí có trọng số:

\[
\operatorname{ALG}(\sigma)
=\sum_{t=1}^{n}c(x_t,a_t,s_{t-1})
\]

và xác định OPT theo cùng hàm chi phí.

Nếu yêu cầu có trọng số khác nhau, hoặc tải đến theo thời gian, cần nêu cách chuẩn hóa chi phí và điều kiện phục vụ. So sánh số thao tác mà bỏ qua độ trễ I/O có thể dẫn đến kết luận sai về hệ thống.

## 16. Cài đặt và đánh giá một thuật toán online

Một triển khai thường có vòng lặp xử lý từng yêu cầu:

    state = initialize()
    total_cost = 0

    for request in input_stream:
        decision = choose_action(state, request)
        cost = execute(decision, request)
        state = update(state, request, decision)
        total_cost += cost

    return total_cost

Để đánh giá, có thể:

1. Ghi lại chuỗi yêu cầu hoặc tạo các chuỗi tổng hợp có kiểm soát.
2. Chạy thuật toán online trên từng chuỗi.
3. Tính OPT bằng thuật toán offline chính xác hoặc một cận dưới hợp lệ, nếu có thể.
4. Tính tỷ lệ chi phí trên từng chuỗi.
5. Tạo chuỗi đối kháng hoặc chuỗi có cấu trúc xấu để kiểm tra worst-case.
6. Đo thêm latency, throughput, bộ nhớ và chi phí cập nhật.

Với chuỗi lớn, OPT có thể khó tính. Khi đó có thể dùng một lời giải offline khả thi làm cận trên cho OPT, hoặc dùng cận dưới đã chứng minh; cần tránh gọi một heuristic offline là OPT chính xác.

## 17. Những lỗi thường gặp

**Cho rằng online đồng nghĩa với ít bộ nhớ.** Thuật toán online có thể lưu toàn bộ tiền tố đã nhận; giới hạn bộ nhớ là một giả định riêng.

**Cho thuật toán online dùng dữ liệu tương lai.** Quyết định tại thời điểm \(t\) chỉ được dựa trên tiền tố đã nhận và trạng thái hiện tại.

**So sánh với một lời giải offline không cùng điều kiện.** OPT phải giải cùng bài toán, cùng chuỗi và cùng quy tắc tài nguyên, chỉ khác việc biết trước tương lai.

**Chỉ thử nghiệm vài chuỗi rồi kết luận competitive ratio.** Competitive ratio cần chứng minh cho mọi chuỗi hợp lệ trong mô hình.

**Nhầm expected competitive ratio với bảo đảm cho từng lần chạy.** Kỳ vọng không giới hạn mọi kết quả ngẫu nhiên riêng lẻ.

**Không nêu mô hình đối thủ.** Kết quả với adversary oblivious có thể khác adaptive adversary.

**Nhầm competitive analysis với average-case.** Competitive analysis không nhất thiết cần phân phối đầu vào; average-case cần mô hình xác suất.

**Nhầm chia chi phí trung bình với amortized proof.** Phân tích khấu hao cần chứng minh tổng chi phí của mọi chuỗi thao tác hợp lệ.

**Bỏ qua chi phí trì hoãn.** Buffer và lookahead có thể cải thiện quyết định nhưng tăng độ trễ và bộ nhớ.

**Dùng sai đơn vị chi phí.** Số page fault, số phép toán và mili giây không thể thay thế nhau nếu chưa có mô hình quy đổi.

## 18. Quy trình phân tích thuật toán online

1. **Mô tả luồng đầu vào:** xác định yêu cầu đến theo thứ tự nào, có thể dừng bất kỳ lúc nào hay không.
2. **Nêu thông tin khả dụng:** thuật toán biết tiền tố, trạng thái, lookahead hoặc thống kê nào.
3. **Xác định quyết định:** quyết định nào phải đưa ra ngay, quyết định nào có thể sửa hoặc trì hoãn.
4. **Định nghĩa chi phí:** số thao tác, page fault, tiền, thời gian, độ trễ hoặc hàm chi phí có trọng số.
5. **Định nghĩa OPT:** mô tả lời giải offline tối ưu trên cùng chuỗi và cùng ràng buộc.
6. **Chọn tiêu chí:** competitive ratio, expected competitive ratio, worst-case cost hoặc chi phí theo phân phối.
7. **Chọn mô hình đối thủ:** oblivious, adaptive hoặc một mô hình đầu vào khác.
8. **Phân tích cận trên:** chứng minh chi phí online không vượt quá một bội số của OPT cộng hằng số.
9. **Phân tích cận dưới:** xây dựng chuỗi bất lợi để chứng minh giới hạn không thể tốt hơn.
10. **Xét tham số phụ:** cache, lookahead, buffer, số worker, tốc độ yêu cầu và chi phí sửa quyết định.
11. **Đánh giá thực nghiệm:** dùng tải thực tế và tải bất lợi; đo tổng chi phí, latency, throughput và bộ nhớ.
12. **Ghi giả định:** nêu rõ kết quả áp dụng cho loại chuỗi, đối thủ và mô hình chi phí nào.

## 19. Bài tập tự kiểm tra

**Bài 1.** Thuật toán online được phép dùng thông tin nào khi xử lý yêu cầu thứ \(t\)?

Đáp án: Tiền tố \(x_1,\ldots,x_t\), trạng thái do thuật toán duy trì và các thông tin phụ được mô hình cho phép; không được dùng \(x_{t+1},\ldots,x_n\).

**Bài 2.** Trong bài toán Ski Rental, thuê mỗi ngày giá 1 và mua giá \(B\). Chiến lược thuê \(B\) ngày rồi mua nếu còn cần thiết bị có competitive ratio tối đa bao nhiêu?

Đáp án: 2. Nếu mùa kéo dài không quá \(B\) ngày, chi phí bằng OPT. Nếu dài hơn \(B\), thuật toán tốn \(2B\), còn OPT tốn \(B\).

**Bài 3.** Vì sao LRU không thể luôn chọn trang bị loại bỏ tối ưu cho tương lai?

Đáp án: LRU chỉ biết lịch sử truy cập, không biết trang nào sẽ được yêu cầu tiếp theo. Một trang vừa lâu không được dùng có thể lại được truy cập ngay sau đó.

**Bài 4.** Expected competitive ratio có bảo đảm mọi lần chạy ngẫu nhiên đều không vượt \(c\operatorname{OPT}\) không?

Đáp án: Không. Nó chặn kỳ vọng chi phí theo ngẫu nhiên của thuật toán; một số lần chạy riêng lẻ có thể đắt hơn.

**Bài 5.** Đối thủ oblivious khác adaptive adversary thế nào?

Đáp án: Oblivious chọn toàn bộ chuỗi trước khi biết kết quả ngẫu nhiên của thuật toán; adaptive có thể chọn yêu cầu tiếp theo dựa trên hành vi hoặc trạng thái quan sát được.

**Bài 6.** Competitive analysis khác amortized analysis ở điểm nào?

Đáp án: Competitive analysis so sánh thuật toán online với OPT biết trước chuỗi; amortized analysis chặn tổng chi phí của một chuỗi thao tác bằng cách phân bổ chi phí qua các thao tác.

**Bài 7.** Nếu cấp lookahead nhiều hơn, thuật toán online có chắc chắn tốt hơn không?

Đáp án: Thêm thông tin có thể cải thiện quyết định, nhưng có thể tăng độ trễ hoặc bộ nhớ. Phải so sánh trong mô hình có cùng quy tắc chi phí và thông tin.

## 20. Kết luận

Thuật toán online xử lý dữ liệu đến dần và đưa ra quyết định khi chưa biết toàn bộ đầu vào. Mô hình cần xác định chính xác tiền tố được quan sát, trạng thái được lưu, quyết định có thể sửa hay không và chi phí phải trả. Competitive analysis so sánh chi phí online với OPT biết trước toàn bộ chuỗi, thường bằng một tỷ lệ cạnh tranh có thể kèm hằng số cộng.

Ski Rental minh họa việc cân bằng giữa thuê và mua khi thời lượng sử dụng chưa biết; paging minh họa việc thay thế trang khi yêu cầu tương lai chưa rõ. Lookahead, buffer và ngẫu nhiên có thể cải thiện quyết định nhưng thay đổi giả định hoặc chi phí. Khi phân tích, phải phân biệt competitive analysis với average-case và amortized analysis, nêu mô hình đối thủ, và giữ nhất quán đơn vị chi phí. Một kết luận đúng luôn gắn với lớp chuỗi đầu vào và điều kiện mà chứng minh hoặc phép đo đã xét.
