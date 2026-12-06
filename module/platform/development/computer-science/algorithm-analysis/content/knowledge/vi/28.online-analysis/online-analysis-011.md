# Giới hạn của bảo đảm xấu nhất khi dự đoán tải thực tế

Phân tích xấu nhất (worst-case analysis) trả lời một câu hỏi quan trọng: thuật toán có thể tệ đến mức nào trên mọi đầu vào hợp lệ? Với thuật toán trực tuyến (online algorithm), câu hỏi thường được diễn đạt qua tỷ số cạnh tranh (competitive ratio): so sánh chi phí của thuật toán không biết tương lai với chi phí của một thuật toán tối ưu biết trước toàn bộ chuỗi yêu cầu.

Bảo đảm xấu nhất tạo ra một giới hạn có thể kiểm chứng mà không cần biết phân phối đầu vào. Đây là ưu điểm lớn khi hệ thống phải hoạt động an toàn trước các tình huống bất lợi. Tuy nhiên, giới hạn đó thường được quyết định bởi một chuỗi đầu vào rất đặc biệt. Chuỗi này có thể hiếm gặp trong vận hành bình thường, nên tỷ số cạnh tranh không trực tiếp dự đoán thời gian phản hồi, thông lượng, dung lượng cần cấp phát hoặc chi phí trung bình của workload thực tế.

Ngược lại, chỉ dựa vào một workload trung bình hoặc một mô hình xác suất cũng có rủi ro: dữ liệu thực có thể thay đổi, xuất hiện burst, tương quan theo thời gian hoặc chịu tác động từ chính sách của hệ thống. Một dự báo tốt trên dữ liệu lịch sử không tự động bảo đảm kết quả tốt khi phân phối thay đổi.

Bài học này phân biệt bảo đảm xấu nhất với dự báo tải; giải thích competitive ratio, đối thủ và benchmark tối ưu ngoại tuyến; chỉ ra những giới hạn khi dùng bảo đảm đó để dự đoán vận hành; rồi trình bày các cách bổ sung bằng mô hình xác suất, trace thực nghiệm, phân tích đuôi phân phối và thuật toán có dự báo. Mục tiêu là biết khi nào cần một bảo đảm worst-case, khi nào cần mô hình workload, và cách kết hợp chúng mà không đánh đồng hai loại kết luận.

Bài học thuộc chương **Phân tích trực tuyến** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, khi đánh giá thuật toán trực tuyến, cần phân biệt bảo đảm toán học, giả định về workload, chi phí vận hành và kết quả đo trên dữ liệu đại diện. Không có ghi chú bổ sung cho bài học này.

## 1. Bài toán trực tuyến và chuỗi yêu cầu

Một thuật toán trực tuyến nhận yêu cầu theo thời gian. Khi xử lý yêu cầu hiện tại, thuật toán chỉ biết thông tin đã quan sát được và trạng thái hiện tại; nó chưa biết toàn bộ yêu cầu tương lai.

Gọi chuỗi yêu cầu là:

\[
\sigma=(r_1,r_2,\ldots,r_T).
\]

Sau khi nhận \(r_t\), thuật toán chọn quyết định \(a_t\) dựa trên:

\[
a_t=A(r_1,\ldots,r_t,a_1,\ldots,a_{t-1}).
\]

Quyết định có thể không đảo ngược được. Ví dụ:

- Gán một công việc đến cho một máy chủ.
- Chấp nhận hoặc từ chối một yêu cầu.
- Đưa một trang vào cache và loại trang khác.
- Thuê tài nguyên hoặc mua tài nguyên cố định.
- Chọn tuyến truyền dữ liệu.
- Cấp phát dung lượng trước khi biết lưu lượng tiếp theo.

### 1.1. Thuật toán trực tuyến và thuật toán ngoại tuyến

Thuật toán ngoại tuyến (offline algorithm) được biết toàn bộ chuỗi \(\sigma\) trước khi quyết định. Thuật toán trực tuyến không có thông tin đó.

Gọi:

\[
ALG(\sigma)
\]

là chi phí của thuật toán trực tuyến trên chuỗi \(\sigma\), và:

\[
OPT(\sigma)
\]

là chi phí nhỏ nhất của một thuật toán ngoại tuyến hợp lệ khi biết toàn bộ chuỗi đó.

\(OPT\) là benchmark mạnh: nó được phép nhìn thấy tương lai nhưng vẫn phải tuân thủ các ràng buộc của bài toán. Vì vậy, \(OPT\) không nhất thiết là một kế hoạch có thể thực hiện trực tiếp trong hệ thống trực tuyến.

### 1.2. Chi phí cần xác định trước

Tùy bài toán, chi phí có thể là:

- Tổng thời gian hoàn thành công việc.
- Makespan, tức thời điểm máy cuối cùng hoàn tất.
- Số lần cache miss.
- Tổng chi phí thuê hoặc mua tài nguyên.
- Tổng độ trễ yêu cầu.
- Số yêu cầu bị từ chối.
- Mức phạt do vi phạm SLA.

Một tỷ số cạnh tranh chỉ có ý nghĩa khi hàm chi phí được định nghĩa rõ. Nếu hệ thống quan tâm p99 latency nhưng phân tích chỉ tối ưu tổng số thao tác, hai mục tiêu có thể khác nhau.

## 2. Bảo đảm xấu nhất và tỷ số cạnh tranh

Với bài toán tối thiểu hóa, thuật toán \(A\) được gọi là \(c\)-competitive nếu tồn tại hằng số cộng \(\beta\) sao cho với mọi chuỗi yêu cầu hợp lệ \(\sigma\):

\[
ALG(\sigma)\le c\cdot OPT(\sigma)+\beta.
\]

Trong đó:

- \(c\) là hệ số cạnh tranh.
- \(\beta\) là hằng số cộng, thường cần để xử lý chuỗi ngắn hoặc trường hợp \(OPT=0\).
- Mệnh đề phải đúng với mọi chuỗi trong miền đầu vào được quy định.

Nếu \(\beta=0\) và \(OPT(\sigma)>0\), ta có thể viết tỷ số:

\[
\frac{ALG(\sigma)}{OPT(\sigma)}\le c.
\]

Tỷ số cạnh tranh worst-case thường là:

\[
CR(A)=\sup_{\sigma}
\frac{ALG(\sigma)}{OPT(\sigma)},
\]

với quy ước xử lý các trường hợp chi phí tối ưu bằng 0 theo định nghĩa bài toán.

### 2.1. Bảo đảm nói điều gì?

Nếu \(A\) là 3-competitive, điều đó có nghĩa chi phí của A không vượt quá ba lần chi phí tối ưu ngoại tuyến trên bất kỳ chuỗi hợp lệ nào, bỏ qua hoặc tính riêng hằng số cộng theo định nghĩa.

Đây là bảo đảm phổ quát theo chuỗi. Nó không cần biết:

- Yêu cầu nào thường xuất hiện.
- Tải cao xảy ra bao nhiêu lần.
- Người dùng có xu hướng truy cập dữ liệu nào.
- Chuỗi nào có xác suất cao.
- Hệ thống đang ở giờ cao điểm hay thấp điểm.

### 2.2. Bảo đảm không phải dự báo

Một tỷ số cạnh tranh không trực tiếp cho biết:

- Số yêu cầu mỗi giây hệ thống xử lý được.
- Độ trễ trung bình hoặc p99.
- Số máy chủ cần bật.
- Xác suất hàng đợi vượt ngưỡng.
- Chi phí trung bình mỗi ngày.
- Thời gian một request cụ thể sẽ hoàn thành.

Nó chỉ so sánh chi phí của thuật toán với benchmark ngoại tuyến trên cùng một chuỗi.

### 2.3. Hệ số và hằng số cộng

Giả sử:

\[
ALG(\sigma)\le 2OPT(\sigma)+100.
\]

Với chuỗi có \(OPT=10\), cận cho phép \(ALG\le120\), nên tỷ số thực tế có thể lớn hơn 2. Với chuỗi rất dài, hằng số 100 có thể ít quan trọng hơn.

Khi đọc một định lý, cần giữ cả \(c\) và \(\beta\). Chỉ ghi “2-competitive” có thể che mất hành vi ở đầu vào ngắn nếu hằng số cộng đáng kể.

## 3. Vì sao bảo đảm worst-case thường bi quan với workload thực?

Tỷ số cạnh tranh lấy supremum trên mọi chuỗi hợp lệ. Chỉ cần tồn tại một họ chuỗi làm thuật toán đạt gần cận xấu nhất, hệ số bảo đảm phải tính đến họ đó.

### 3.1. Chuỗi hiếm có thể quyết định hệ số

Giả sử trong vận hành, 99,9% chuỗi yêu cầu có cấu trúc thuận lợi, nhưng vẫn có một chuỗi hợp lệ rất bất lợi. Bảo đảm worst-case phải bao phủ cả chuỗi hiếm đó.

Kết quả là hệ số cạnh tranh có thể phản ánh một tình huống rất ít gặp, không phải tỷ lệ chi phí thường thấy.

### 3.2. Bảo đảm bỏ qua xác suất

Worst-case không gán xác suất cho các chuỗi. Một chuỗi xuất hiện mỗi năm một lần và một chuỗi xuất hiện hàng triệu lần đều nằm trong cùng miền chuỗi hợp lệ.

Điều này có lợi cho độ bền vững, nhưng không đủ để dự báo chi phí kỳ vọng.

### 3.3. Bảo đảm có thể bỏ qua cấu trúc dữ liệu thực

Một workload thực có thể có:

- Tính cục bộ theo thời gian: yêu cầu gần đây có khả năng được lặp lại.
- Tính cục bộ theo không gian: các yêu cầu liên quan xuất hiện gần nhau.
- Mức lệch (skew): một nhóm nhỏ đối tượng nhận phần lớn lưu lượng.
- Chu kỳ: tải thay đổi theo giờ hoặc ngày.
- Burst: nhiều yêu cầu đến trong khoảng ngắn.
- Tương quan: một yêu cầu làm tăng xác suất xuất hiện các yêu cầu tiếp theo.

Mô hình worst-case tổng quát không tận dụng các đặc điểm này trừ khi chúng được đưa thành giả định chính thức.

### 3.4. Cận đúng nhưng không sát

Một cận có thể đúng hoàn toàn nhưng lỏng. Ví dụ, thuật toán có thể được chứng minh \(O(n^2)\), trong khi workload thực thường làm nó gần \(O(n)\). Cận worst-case vẫn hữu ích để bảo đảm giới hạn, nhưng không phải dự báo trung bình.

Phải phân biệt:

- **Đúng:** mọi đầu vào hợp lệ đều thỏa cận.
- **Chặt:** có đầu vào đạt cùng bậc hoặc gần cận.
- **Đại diện:** cận mô tả tốt workload đang quan tâm.

Ba thuộc tính này không đồng nghĩa.

## 4. Đối thủ trong phân tích trực tuyến

Competitive analysis thường mô hình hóa chuỗi đầu vào như thể được chọn bởi một đối thủ (adversary). Loại đối thủ ảnh hưởng đến ý nghĩa của bảo đảm.

### 4.1. Đối thủ không biết ngẫu nhiên (oblivious adversary)

Đối thủ chọn toàn bộ chuỗi trước khi biết các kết quả tung đồng xu của thuật toán ngẫu nhiên. Sau đó thuật toán chạy trên chuỗi đã chọn.

Với thuật toán ngẫu nhiên, một dạng bảo đảm là:

\[
E[ALG(\sigma)]\le c\cdot OPT(\sigma)+\beta
\]

cho mọi chuỗi cố định \(\sigma\).

Kỳ vọng lấy theo ngẫu nhiên nội bộ của thuật toán.

### 4.2. Đối thủ thích nghi (adaptive adversary)

Đối thủ có thể chọn yêu cầu tiếp theo dựa trên hành vi hoặc kết quả quan sát được của thuật toán. Đây là mô hình mạnh hơn trong một số bài toán.

Cần nêu rõ đối thủ có quan sát:

- Quyết định của thuật toán.
- Trạng thái cache hoặc phân bổ tài nguyên.
- Kết quả ngẫu nhiên.
- Thời gian phản hồi.
- Các thông tin nội bộ nào khác.

Một bảo đảm trước oblivious adversary không tự động là bảo đảm trước mọi adaptive adversary.

### 4.3. Vì sao mô hình đối thủ quan trọng?

Trong hệ thống công khai, người dùng hoặc tác nhân bên ngoài có thể cố ý tạo tải bất lợi. Khi đó worst-case hoặc adaptive adversary có ý nghĩa an ninh và độ bền vững.

Trong hệ thống nội bộ với workload phát sinh từ quy trình ổn định, mô hình phân phối có thể hữu ích hơn để dự báo hiệu năng. Nhưng nếu người dùng có thể thao túng đầu vào, chỉ dựa vào phân phối lịch sử là rủi ro.

## 5. Ví dụ: bài toán thuê hay mua tài nguyên

Bài toán ski rental là ví dụ kinh điển về quyết định trực tuyến.

Mỗi ngày cần dùng một thiết bị:

- Thuê thiết bị tốn 1 đơn vị mỗi ngày.
- Mua thiết bị tốn \(B\) đơn vị một lần.
- Ta không biết trước sẽ cần thiết bị trong bao nhiêu ngày.

### 5.1. Thuật toán trực tuyến

Một chiến lược đơn giản là thuê trong \(B-1\) ngày, sau đó mua nếu vẫn còn cần dùng.

Nếu nhu cầu kết thúc trước khi phải mua, chi phí bằng số ngày thuê. Nếu nhu cầu kéo dài, tổng chi phí thuê và mua không vượt quá khoảng \(2B\).

### 5.2. Thuật toán tối ưu ngoại tuyến

Nếu biết trước tổng số ngày \(T\), OPT chọn:

- Thuê nếu \(T<B\).
- Mua nếu \(T\ge B\).

Do đó:

\[
OPT(T)=\min(T,B).
\]

### 5.3. Bảo đảm cạnh tranh

Chiến lược xác định ở trên có thể được chứng minh 2-competitive:

\[
ALG(T)\le 2OPT(T)
\]

theo cách đặt ngưỡng và quy ước chi phí chuẩn.

### 5.4. Giới hạn khi dự báo tải thực

Bảo đảm 2-competitive hữu ích khi không có thông tin về thời hạn sử dụng. Nhưng nếu hệ thống có lịch sử chính xác cho thấy thiết bị gần như luôn được dùng lâu hơn \(B\) ngày, chiến lược mua sớm có thể giảm chi phí trung bình.

Ngược lại, nếu có thay đổi đột ngột khiến nhu cầu kết thúc sớm, dự báo mua sớm có thể gây lãng phí.

Bảo đảm worst-case bảo vệ trước việc dự báo sai. Dự báo workload có thể cải thiện chi phí trung bình khi mô hình đáng tin, nhưng cần cơ chế giới hạn thiệt hại khi dự báo thất bại.

## 6. Ví dụ: gán công việc trực tuyến lên máy chủ

Có \(m\) máy chủ giống nhau. Công việc đến lần lượt, mỗi công việc có thời gian xử lý \(p_j\). Khi công việc đến, thuật toán phải gán ngay cho một máy chủ và không di chuyển lại.

Mục tiêu là giảm makespan:

\[
C_{\max}=\max_{i=1,\ldots,m}L_i,
\]

trong đó \(L_i\) là tổng tải được gán cho máy \(i\).

### 6.1. Greedy least-loaded

Thuật toán gán công việc mới cho máy hiện có tải nhỏ nhất:

~~~text
ONLINE_LIST_SCHEDULING(jobs, m):
    load[1..m] = 0

    for each arriving job j:
        i = argmin(load[1..m])
        assign job j to machine i
        load[i] = load[i] + size(j)

    return max(load)
~~~

Thuật toán không cần biết các công việc tương lai.

### 6.2. Bảo đảm worst-case

Với máy giống nhau và các công việc không thể chia nhỏ, list scheduling có cận:

\[
C_{\max}^{ALG}
\le
\left(2-\frac1m\right)C_{\max}^{OPT}.
\]

Cận này bảo đảm rằng greedy không tệ hơn hệ số \(2-1/m\) so với lịch tối ưu biết trước toàn bộ công việc.

### 6.3. Điều cận không dự báo

Cận không cho biết:

- Máy chủ nào sẽ đạt tải cao nhất trong một ngày cụ thể.
- Có bao nhiêu công việc đến trong giờ cao điểm.
- Kích thước công việc có phân phối lệch hay không.
- Độ trễ hàng đợi dưới burst.
- Có cần bật thêm máy chủ dự phòng hay không.

Để dự đoán các đại lượng đó, cần mô hình arrival rate, phân phối kích thước công việc, tương quan và chính sách cấp phát.

### 6.4. Giả định cần giữ

Cận trên dựa trên mô hình máy giống nhau, thời gian xử lý được biết khi công việc đến, công việc không chia nhỏ và quyết định gán không đảo ngược. Nếu máy có tốc độ khác nhau, có giới hạn bộ nhớ hoặc công việc có phụ thuộc, phải dùng mô hình và định lý khác.

## 7. Worst-case, average-case và expected cost

Ba cách phân tích này trả lời các câu hỏi khác nhau.

### 7.1. Worst-case

\[
T_{\max}(n)=\max_{x\in I_n}T(x).
\]

Nó xét đầu vào tệ nhất trong tập đầu vào kích thước \(n\), không gán xác suất.

### 7.2. Average-case

Nếu đầu vào có phân phối \(D\), thời gian kỳ vọng là:

\[
E_{x\sim D}[T(x)]
=
\sum_x P_D(x)T(x).
\]

Kết quả phụ thuộc trực tiếp vào \(D\). Nếu phân phối không đại diện cho dữ liệu thực, dự báo có thể sai.

### 7.3. Expected competitive ratio

Với thuật toán ngẫu nhiên, có thể xét:

\[
E[ALG(\sigma)]
\]

cho mỗi chuỗi cố định, rồi so với \(OPT(\sigma)\).

Đây vẫn là bảo đảm theo mọi chuỗi, nhưng lấy kỳ vọng theo ngẫu nhiên nội bộ của thuật toán.

### 7.4. Kỳ vọng trên workload

Nếu chuỗi yêu cầu được sinh từ phân phối \(D\), ta có thể đo:

\[
E_{\sigma\sim D}[ALG(\sigma)].
\]

Đây là đại lượng khác với worst-case competitive ratio. Nó mô tả hiệu năng trung bình theo một mô hình workload cụ thể.

### 7.5. Không đánh đồng tỷ số của kỳ vọng và kỳ vọng của tỷ số

Nói chung:

\[
\frac{E[ALG]}{E[OPT]}
\ne
E\left[\frac{ALG}{OPT}\right].
\]

Hai đại lượng dùng trọng số khác nhau trên các chuỗi. Khi báo cáo expected competitive ratio hoặc tỷ lệ chi phí trung bình, phải ghi rõ công thức đã dùng.

## 8. Vì sao tải trung bình không đủ để dự đoán hàng đợi?

Một hệ thống xử lý yêu cầu có tốc độ phục vụ hữu hạn. Nếu tốc độ đến gần bằng tốc độ phục vụ, độ trễ có thể tăng rất nhanh.

### 8.1. Mô hình hàng đợi M/M/1

Trong mô hình M/M/1:

- Yêu cầu đến theo quá trình Poisson với tốc độ \(\lambda\).
- Thời gian phục vụ có phân phối mũ với tốc độ \(\mu\).
- Có một máy phục vụ.
- Hệ thống ổn định khi \(\lambda<\mu\).

Mức sử dụng:

\[
\rho=\frac{\lambda}{\mu}.
\]

Thời gian lưu trung bình trong hệ thống là:

\[
E[T]=\frac1{\mu-\lambda}.
\]

Đây là kết quả của mô hình M/M/1, không phải công thức áp dụng cho mọi workload.

### 8.2. Tải tiến gần công suất

Giả sử \(\mu=100\) yêu cầu mỗi giây.

- Nếu \(\lambda=50\), thời gian lưu trung bình theo mô hình là \(1/50\) giây.
- Nếu \(\lambda=90\), thời gian lưu trung bình là \(1/10\) giây.
- Nếu \(\lambda=99\), thời gian lưu trung bình là 1 giây.

Tốc độ đến tăng không nhiều ở vùng gần công suất, nhưng thời gian lưu trung bình tăng mạnh.

### 8.3. Burstiness

Hai workload có cùng tốc độ đến trung bình có thể có độ trễ khác nhau:

- Workload A đến đều theo thời gian.
- Workload B có các đợt burst lớn xen giữa khoảng yên tĩnh.

Tải trung bình giống nhau không có nghĩa hàng đợi, p95 hoặc p99 giống nhau. Cần xem phân phối khoảng cách giữa yêu cầu, tương quan và độ biến động.

### 8.4. Giới hạn của ví dụ hàng đợi

M/M/1 giả định một máy phục vụ và các phân phối cụ thể. Hệ thống thực có thể nhiều máy, thời gian phục vụ không mũ, hàng đợi ưu tiên, giới hạn buffer hoặc autoscaling. Khi đó phải dùng mô hình phù hợp hoặc đo trace thực.

## 9. Chọn metric phù hợp với mục tiêu vận hành

Một bảo đảm worst-case chỉ liên quan đến hàm chi phí đã chọn. Nếu hàm chi phí không khớp mục tiêu sản phẩm, kết luận có thể không hữu ích.

### 9.1. Các metric phổ biến

| Mục tiêu | Metric nên xem |
|---|---|
| Xử lý nhiều yêu cầu | Throughput, requests/second |
| Phản hồi nhanh | Mean latency, median latency |
| Hạn chế đuôi chậm | p95, p99, p99.9 latency |
| Tránh quá tải | Queue length, utilization, rejection rate |
| Giảm chi phí | CPU-hours, memory-hours, cost/request |
| Bảo đảm công bằng | Độ trễ hoặc tỷ lệ phục vụ theo nhóm |
| Độ tin cậy | Timeout, error rate, SLO violations |

### 9.2. Tổng chi phí có thể che giấu đuôi

Giả sử 99 yêu cầu hoàn thành trong 10 ms và một yêu cầu mất 10 giây. Trung bình có thể vẫn có vẻ chấp nhận được tùy số lượng, nhưng p99 hoặc p99.9 có thể vi phạm mục tiêu.

Một thuật toán tối ưu tổng thời gian có thể không tối ưu tail latency.

### 9.3. Mục tiêu đa tiêu chí

Hệ thống thực có thể phải cân bằng:

- Thông lượng.
- Độ trễ.
- Chi phí tài nguyên.
- Công bằng.
- Tỷ lệ lỗi.
- Mức tiêu thụ năng lượng.

Một thuật toán có competitive ratio tốt cho tổng chi phí chưa chắc tốt cho mọi metric. Cần xác định mục tiêu trước khi chọn mô hình phân tích.

## 10. Workload thực có cấu trúc

Để dự báo hiệu năng, cần mô tả workload thay vì chỉ nói “đầu vào ngẫu nhiên”.

### 10.1. Phân phối kích thước

Ví dụ công việc có thể có:

- Phần lớn job nhỏ.
- Một số ít job rất lớn.
- Phân phối đuôi nặng.
- Một vài lớp kích thước rõ rệt.

Chỉ dùng kích thước trung bình có thể che giấu số lượng job lớn gây tail latency.

### 10.2. Tính cục bộ và độ lệch

Trong workload cache hoặc truy cập dữ liệu:

- Một nhóm nhỏ khóa có thể chiếm phần lớn truy cập.
- Dữ liệu gần đây có thể được truy cập lại.
- Một số tenant có thể tạo phần lớn tải.
- Một số endpoint có thể đột ngột trở nên phổ biến.

Các đặc điểm này ảnh hưởng trực tiếp đến cache hit, cân bằng tải và phân bổ tài nguyên.

### 10.3. Tương quan theo thời gian

Yêu cầu không nhất thiết độc lập. Một sự kiện có thể kéo theo nhiều yêu cầu liên quan. Ví dụ, một lần phát hành phần mềm có thể làm tăng tải đồng thời trên nhiều dịch vụ.

Mô hình giả định yêu cầu độc lập có thể đánh giá thấp nguy cơ burst.

### 10.4. Phân phối có thể thay đổi

Workload thay đổi do:

- Số lượng người dùng tăng.
- Tính năng mới được triển khai.
- Mùa vụ hoặc chiến dịch.
- Hành vi người dùng thay đổi.
- Tấn công hoặc lạm dụng.
- Chính sách retry của client.
- Thay đổi hạ tầng.

Một phân phối khớp dữ liệu tháng trước có thể không còn đúng tháng sau.

## 11. Dùng trace thực nghiệm để bổ sung worst-case

Trace là bản ghi các sự kiện hoặc yêu cầu đã quan sát. Trace có thể giúp đánh giá workload thực, nhưng cần hiểu phạm vi của nó.

### 11.1. Replay trace

Quy trình cơ bản:

1. Thu thập yêu cầu với timestamp và thuộc tính cần thiết.
2. Loại bỏ hoặc ẩn thông tin nhạy cảm theo chính sách dữ liệu.
3. Chuẩn hóa định dạng.
4. Phát lại trace theo thứ tự thời gian.
5. Đo throughput, latency, queue length và tài nguyên.
6. So sánh nhiều thuật toán trên cùng trace.

Replay giúp so sánh các thiết kế dưới cùng một chuỗi yêu cầu.

### 11.2. Trace không đại diện mọi tương lai

Trace chỉ ghi nhận quá khứ. Nó có thể thiếu:

- Ngày cao điểm chưa từng xảy ra.
- Sự cố hiếm.
- Thay đổi phân phối.
- Hành vi đối kháng.
- Tải tăng vượt phạm vi quan sát.

Do đó, trace không thay thế bảo đảm worst-case hoặc kiểm thử stress.

### 11.3. Chia tập theo thời gian

Nếu dùng dữ liệu lịch sử để hiệu chỉnh mô hình dự báo, không nên xáo trộn ngẫu nhiên mọi bản ghi nếu mục tiêu là dự báo tương lai. Có thể chia:

- Giai đoạn huấn luyện: quá khứ.
- Giai đoạn validation: giai đoạn tiếp theo.
- Giai đoạn test: giai đoạn mới hơn.

Cách chia theo thời gian giúp phát hiện mô hình chỉ ghi nhớ quá khứ hoặc rò rỉ thông tin tương lai.

### 11.4. Thử workload tổng hợp

Bên cạnh trace, nên tạo workload tổng hợp có kiểm soát:

- Tải đều.
- Burst ngắn.
- Burst kéo dài.
- Skew mạnh.
- Job size lệch.
- Tải tương quan.
- Tải vượt công suất.
- Chuỗi bất lợi theo mô hình đối thủ.

Workload tổng hợp giúp kiểm tra các trường hợp mà trace thực chưa bao phủ.

## 12. Phân tích xác suất và mức rủi ro

Nếu chấp nhận giả định về phân phối, có thể đánh giá chi phí kỳ vọng và xác suất vượt ngưỡng.

### 12.1. Kỳ vọng

Với chi phí ngẫu nhiên \(C\):

\[
E[C]=\sum_c cP(C=c)
\]

trong trường hợp rời rạc, hoặc dùng tích phân trong trường hợp liên tục.

Kỳ vọng hữu ích cho chi phí trung bình dài hạn, nhưng có thể che giấu biến cố hiếm có hậu quả lớn.

### 12.2. Xác suất vượt ngưỡng

Một yêu cầu vận hành có thể là:

\[
P(Latency>L_{\max})\le\delta.
\]

Đây là phát biểu tail probability. Nó khác với yêu cầu chỉ giới hạn latency trung bình.

### 12.3. Phân vị

p99 latency là giá trị mà khoảng 99% yêu cầu có latency không vượt quá, theo quy ước tính phân vị được dùng.

Để ước lượng p99 ổn định cần đủ mẫu và phương pháp thống kê phù hợp. Với biến cố hiếm hơn, cần nhiều dữ liệu hơn.

### 12.4. Worst-case và xác suất bổ sung nhau

- Worst-case: giới hạn điều có thể xảy ra theo mô hình.
- Expected cost: mức chi phí trung bình dưới phân phối.
- Tail bound: xác suất vượt một ngưỡng.
- Empirical percentile: phân vị đo trên dữ liệu quan sát.

Một hệ thống đáng tin cậy thường cần nhiều góc nhìn, không chỉ một tỷ số.

## 13. Randomized online algorithms

Thuật toán trực tuyến ngẫu nhiên dùng randomness nội bộ để tránh một số mẫu đầu vào bất lợi cho thuật toán xác định.

### 13.1. Kỳ vọng trên chuỗi cố định

Với oblivious adversary, chuỗi \(\sigma\) được cố định trước. Bảo đảm có thể viết:

\[
E_R[ALG(\sigma,R)]
\le
cOPT(\sigma)+\beta,
\]

trong đó \(R\) là ngẫu nhiên nội bộ.

Đây vẫn là bảo đảm worst-case theo \(\sigma\), nhưng chi phí được lấy kỳ vọng theo randomness.

### 13.2. Randomness không tự tạo dự báo workload

Một thuật toán ngẫu nhiên có thể tránh bị khai thác bởi chuỗi có cấu trúc đặc biệt, nhưng nó không biết trước tải sẽ tăng lúc nào. Nó không thay thế mô hình dự báo arrival rate hoặc capacity planning.

### 13.3. Kỳ vọng không giới hạn mọi lần chạy

Một cận kỳ vọng tốt không có nghĩa mọi lần chạy đều tốt. Nếu hệ thống cần giới hạn xác suất timeout, cần phân tích tail hoặc high-probability guarantee.

### 13.4. Lựa chọn adversary

Nếu đối thủ có thể quan sát kết quả ngẫu nhiên rồi chọn yêu cầu tiếp theo, bảo đảm có thể khác. Luôn ghi rõ loại adversary trong định lý và khi áp dụng vào hệ thống.

## 14. Smoothed analysis và mô hình đầu vào gần thực tế

Smoothed analysis nằm giữa worst-case thuần túy và average-case theo một phân phối cố định.

Ý tưởng là bắt đầu từ một đầu vào có thể bất lợi, sau đó cho phép nhiễu nhỏ hoặc perturbation theo mô hình xác định. Ta phân tích hiệu năng kỳ vọng hoặc một cận dưới nhiễu đó.

### 14.1. Tại sao hữu ích?

Một đầu vào xấu chính xác có thể rất hiếm trong dữ liệu tự nhiên. Nhiễu nhỏ có thể làm cấu trúc đối kháng biến mất, nên thuật toán thường chạy tốt hơn.

### 14.2. Giới hạn

Kết quả smoothed chỉ có ý nghĩa khi mô hình perturbation phù hợp với nguồn dữ liệu. Nếu tải thực có cấu trúc rời rạc, burst hoặc đối thủ có thể chủ động chọn đầu vào, giả định nhiễu độc lập có thể không phù hợp.

Smoothed analysis không tự động là mô hình workload thực; cần giải thích vì sao perturbation được chọn có ý nghĩa.

## 15. Dự báo tải và thuật toán có dự báo

Một hệ thống có thể nhận dự báo về yêu cầu tương lai, chẳng hạn:

- Arrival rate trong vài phút tới.
- Kích thước job.
- Khả năng một khóa được truy cập lại.
- Thời gian một tài nguyên còn cần dùng.
- Mức tải theo tenant hoặc vùng.

Thuật toán dùng dự báo có thể đạt hiệu năng tốt hơn trên workload thường gặp, nhưng cần kiểm soát rủi ro khi dự báo sai.

### 15.1. Consistency và robustness

Một thiết kế có dự báo thường cần hai mục tiêu:

- **Consistency:** khi dự báo chính xác hoặc gần chính xác, thuật toán có hiệu năng tốt.
- **Robustness:** khi dự báo sai, chi phí vẫn được giới hạn ở mức chấp nhận được.

Một thuật toán chỉ tối ưu cho dự báo hoàn hảo có thể thất bại nghiêm trọng khi phân phối thay đổi.

### 15.2. Cách dùng dự báo an toàn

Có thể kết hợp dự báo với cơ chế bảo vệ:

- Giới hạn mức tài nguyên có thể cấp theo dự báo.
- Giữ một phần capacity dự phòng.
- Dùng fallback khi sai số vượt ngưỡng.
- Cập nhật dự báo theo dữ liệu mới.
- Cho phép điều chỉnh quyết định khi hệ thống hỗ trợ recourse.
- Theo dõi sai số và phát hiện distribution shift.

### 15.3. Không chỉ đo sai số trung bình

Dự báo arrival rate có sai số trung bình thấp vẫn có thể bỏ lỡ burst. Cần đo:

- MAE hoặc RMSE theo horizon.
- Sai số ở giờ cao điểm.
- Độ phủ của prediction interval.
- Sai số có điều kiện theo nhóm workload.
- Khả năng phát hiện đột biến.
- Hậu quả chi phí khi dự báo lệch.

Mục tiêu cuối cùng là giảm chi phí hệ thống, không chỉ tối ưu một metric dự báo.

## 16. Competitive ratio và regret

Competitive ratio và regret là hai khái niệm liên quan nhưng dùng benchmark khác nhau.

### 16.1. Competitive ratio

Competitive analysis so sánh thuật toán trực tuyến với OPT ngoại tuyến trên cùng chuỗi yêu cầu:

\[
ALG(\sigma)\quad\text{so với}\quad OPT(\sigma).
\]

OPT biết toàn bộ tương lai và tối ưu cho chính chuỗi đó.

### 16.2. Regret

Trong online learning hoặc online optimization, regret thường so sánh tổng chi phí của các quyết định đã chọn với một quyết định hoặc chính sách tham chiếu cố định được chọn sau khi thấy dữ liệu:

\[
Regret(T)=
\sum_{t=1}^{T}c_t(a_t)
-
\min_{a\in\mathcal A}\sum_{t=1}^{T}c_t(a).
\]

Định nghĩa cụ thể phụ thuộc lớp quyết định và comparator.

### 16.3. Hai benchmark khác nhau

- OPT trong competitive analysis có thể thay đổi quyết định theo toàn bộ chuỗi và thường biết tương lai.
- Comparator trong regret có thể là một quyết định cố định hoặc một lớp chính sách giới hạn.
- Regret nhỏ không nhất thiết cho competitive ratio nhỏ.
- Competitive ratio tốt không nhất thiết cho regret nhỏ theo comparator đã chọn.

Khi dùng một kết quả để dự đoán hệ thống, cần xác định benchmark nào phản ánh câu hỏi vận hành.

## 17. Cách xây dựng mô hình workload để dự báo

Một mô hình workload có thể được xây dựng theo quy trình:

1. Xác định đơn vị yêu cầu: request, job, truy cập cache, gói dữ liệu hoặc phiên.
2. Thu thập timestamp, kích thước, loại yêu cầu và thuộc tính liên quan.
3. Xác định horizon dự báo và metric mục tiêu.
4. Phân tích arrival rate, burstiness, skew và tương quan.
5. Chọn mô hình phù hợp: phân phối xác suất, trace replay, mô hình chuỗi thời gian hoặc kịch bản.
6. Chia dữ liệu theo thời gian để kiểm tra ngoài mẫu.
7. Ước lượng tải trung bình và phân vị cao.
8. Thử tình huống distribution shift và burst chưa thấy.
9. Đưa dự báo vào thuật toán hoặc mô hình hàng đợi.
10. Đánh giá cả chi phí trung bình và rủi ro đuôi.
11. Giữ worst-case guardrail cho các tình huống ngoài mô hình.
12. Cập nhật mô hình khi dữ liệu vận hành thay đổi.

### 17.1. Ghi rõ giả định

Một kết quả workload-aware nên nêu:

- Nguồn dữ liệu.
- Khoảng thời gian thu thập.
- Đơn vị lấy mẫu.
- Cách xử lý missing data.
- Phân phối hoặc mô hình được giả định.
- Horizon dự báo.
- Metric và sai số.
- Điều kiện ổn định của hệ thống.
- Các trường hợp nằm ngoài phạm vi.

Nếu không nêu các giả định này, kết quả khó tái lập và khó áp dụng sang môi trường khác.

## 18. Thiết kế bảo đảm kết hợp worst-case và workload-aware

Một thiết kế tốt có thể dùng worst-case làm lớp bảo vệ và workload model để tối ưu hiệu năng thường ngày.

### 18.1. Lớp bảo vệ

- Giới hạn tài nguyên tối đa.
- Giữ capacity dự phòng.
- Đặt timeout và quota.
- Bảo đảm không vi phạm ràng buộc an toàn.
- Có fallback khi dự báo không đáng tin.

### 18.2. Lớp tối ưu workload

- Dùng locality để cải thiện cache.
- Dự báo arrival rate để điều chỉnh capacity.
- Dùng phân phối job size để cân bằng tải.
- Tối ưu theo p95/p99 thay vì chỉ trung bình.
- Điều chỉnh batch size và concurrency theo tải.

### 18.3. Kiểm tra tương tác

Một chính sách dựa trên dự báo có thể thay đổi chuỗi yêu cầu mà hệ thống nhìn thấy. Ví dụ, retry tự động khi latency tăng có thể làm tải tăng thêm, tạo vòng phản hồi dương.

Do đó, cần đánh giá hệ thống khép kín (closed-loop), không chỉ dự báo tải ngoại sinh. Quyết định của thuật toán có thể ảnh hưởng hành vi client, queue và arrival rate tiếp theo.

## 19. Đánh giá thực nghiệm: từ trace đến stress test

Một kế hoạch đánh giá nên có nhiều loại dữ liệu.

### 19.1. Trace lịch sử

Dùng để kiểm tra hiệu năng trên workload đã quan sát. Cần giữ thứ tự thời gian và thuộc tính quan trọng.

### 19.2. Workload tổng hợp

Dùng để kiểm soát từng đặc điểm: tải đều, burst, skew, job lớn, tương quan và phân phối đuôi nặng.

### 19.3. Stress test

Tăng tải vượt mức dự kiến để xác định điểm bão hòa, hành vi queue, tỷ lệ lỗi và cách hệ thống phục hồi.

### 19.4. Adversarial test

Tạo chuỗi theo mô hình đối thủ hoặc các trường hợp xấu đã biết. Mục tiêu là kiểm tra guardrail và xác nhận giả định của bảo đảm worst-case.

### 19.5. Đo nhiều metric

Ghi:

- Throughput.
- Mean, median, p95, p99 latency.
- Queue length.
- Utilization CPU, memory và network.
- Rejection/timeout/error rate.
- Chi phí tài nguyên.
- Mức độ vi phạm SLO.
- Thời gian phục hồi sau burst.

### 19.6. Báo cáo độ không chắc chắn

Một benchmark không nên chỉ báo một con số. Hãy báo số lần chạy, median, phân vị hoặc khoảng tin cậy phù hợp, và các điều kiện môi trường.

## 20. Ví dụ tổng hợp: lựa chọn chính sách cấp máy chủ

Một dịch vụ có thể dùng hai chính sách:

- **Chính sách A:** cấp máy chủ theo ngưỡng worst-case, luôn giữ nhiều capacity dự phòng.
- **Chính sách B:** dự báo tải 10 phút tới và điều chỉnh số máy chủ theo dự báo.

A có thể tốn tài nguyên hơn nhưng giữ khả năng xử lý tình huống bất lợi. B có thể tiết kiệm chi phí trong workload ổn định nhưng có nguy cơ thiếu capacity khi burst đến nhanh hơn thời gian khởi tạo máy chủ.

### 20.1. Các đại lượng cần đo

| Đại lượng | Chính sách A | Chính sách B |
|---|---|---|
| Capacity dự phòng | Cao, cố định hoặc theo ngưỡng | Theo dự báo và biên an toàn |
| Chi phí trung bình | Có thể cao hơn | Có thể thấp hơn khi dự báo tốt |
| Rủi ro burst | Thường có buffer lớn hơn | Phụ thuộc sai số và tốc độ scale |
| p99 latency | Phụ thuộc mức dự phòng | Nhạy với dự báo thiếu tải |
| Khả năng chịu shift | Theo giới hạn thiết kế | Cần fallback và cập nhật |
| Bảo đảm worst-case | Có thể có nếu capacity và admission policy chứng minh đủ | Chỉ có nếu chính sách có guardrail được chứng minh |

Không thể kết luận A luôn tốt hơn hoặc B luôn tốt hơn nếu chưa xác định chi phí, SLO và miền tải.

### 20.2. Thiết kế kết hợp

Có thể dùng B trong vùng tải dự báo đáng tin, nhưng đặt:

- Capacity tối thiểu.
- Capacity dự phòng cho sai số.
- Ngưỡng scale-up khẩn cấp.
- Admission control khi tải vượt giới hạn.
- Chính sách ưu tiên cho request quan trọng.
- Cơ chế fallback khi mô hình mất hiệu chuẩn.

Sau đó kiểm thử bằng trace, burst tổng hợp và kịch bản adversarial.

## 21. Những lỗi thường gặp khi dùng worst-case để dự đoán tải

- **Xem competitive ratio là thời gian chạy.** Nó là tỷ lệ chi phí so với OPT trên cùng chuỗi.
- **Cho rằng hệ số worst-case mô tả trung bình.** Supremum không gán xác suất cho chuỗi.
- **Bỏ hằng số cộng.** Với chuỗi ngắn, \(\beta\) có thể chi phối.
- **Không kiểm tra benchmark OPT.** OPT biết trước tương lai và có thể không phải mục tiêu vận hành trực tiếp.
- **Dùng metric sai.** Tổng chi phí không đại diện p99 latency hoặc fairness.
- **Giả định tải trung bình đủ.** Burst và tương quan có thể làm queue tăng mạnh.
- **Tin trace lịch sử bao phủ mọi tương lai.** Trace không chứa các sự kiện chưa từng xảy ra.
- **Dùng phân phối độc lập khi dữ liệu có tương quan.** Mô hình có thể đánh giá thấp tail.
- **Dùng kỳ vọng để kết luận mọi lần chạy đều an toàn.** Expected cost không phải high-probability guarantee.
- **Bỏ mô hình adversary.** Oblivious và adaptive adversary có thể cho bảo đảm khác nhau.
- **Dùng randomized guarantee như dự báo.** Randomness của thuật toán không cung cấp thông tin tương lai.
- **Dùng dự báo mà không có fallback.** Sai số hoặc distribution shift có thể gây thiếu tài nguyên.
- **Chỉ tối ưu sai số dự báo.** Mô hình dự báo tốt về MAE chưa chắc tối ưu cost hoặc p99.
- **Bỏ vòng phản hồi.** Retry, autoscaling và admission control có thể tự làm thay đổi tải.
- **So sánh trên các trace khác nhau.** Hai thuật toán phải được thử trên cùng chuỗi và điều kiện.
- **Không stress test.** Workload bình thường không kiểm tra giới hạn khi tải vượt công suất.

## 22. Quy trình chọn loại bảo đảm

Khi phân tích một hệ thống trực tuyến, có thể dùng thứ tự sau:

1. Định nghĩa chuỗi yêu cầu và quyết định trực tuyến.
2. Xác định hàm chi phí và ràng buộc.
3. Chọn benchmark ngoại tuyến phù hợp.
4. Chứng minh worst-case hoặc competitive guarantee nếu cần độ bền vững.
5. Nêu rõ adversary và loại thuật toán xác định/ngẫu nhiên.
6. Thu thập workload trace có đại diện.
7. Xây dựng mô hình phân phối hoặc dự báo nếu mục tiêu là chi phí vận hành.
8. Đánh giá trung bình, phân vị và xác suất vượt ngưỡng.
9. Kiểm tra burst, tương quan và distribution shift.
10. Thiết kế fallback hoặc guardrail.
11. Benchmark trên cùng workload và cấu hình.
12. Báo riêng bảo đảm lý thuyết, kết quả thực nghiệm và giả định.

### 22.1. Chọn worst-case khi nào?

- Đầu vào có thể bị tác động đối kháng.
- Vi phạm ràng buộc gây hậu quả nghiêm trọng.
- Cần một bảo đảm không phụ thuộc phân phối.
- Workload mới chưa có dữ liệu đủ tin cậy.
- Hệ thống phải duy trì giới hạn an toàn trên mọi chuỗi hợp lệ.

### 22.2. Chọn workload-aware khi nào?

- Có dữ liệu lịch sử đủ chất lượng.
- Mục tiêu là chi phí trung bình hoặc hiệu năng trên một workload xác định.
- Phân phối có thể được mô hình hóa và kiểm tra.
- Có thể giám sát drift và cập nhật mô hình.
- Có cơ chế bảo vệ khi dự báo sai.

### 22.3. Thường nên kết hợp

Worst-case tạo giới hạn an toàn; workload-aware giúp tối ưu vùng vận hành phổ biến. Một hệ thống tốt nêu rõ vùng nào được bảo đảm, vùng nào được dự báo và cách xử lý khi giả định không còn đúng.

## 23. Bài tập tự kiểm tra

1. Thuật toán trực tuyến khác thuật toán ngoại tuyến ở thông tin nào?
2. \(OPT(\sigma)\) biểu diễn điều gì trong competitive analysis?
3. Phát biểu định nghĩa thuật toán \(c\)-competitive có hằng số cộng.
4. Vì sao tỷ số cạnh tranh không trực tiếp dự báo requests/second?
5. Vì sao một chuỗi hiếm vẫn có thể quyết định worst-case ratio?
6. Phân biệt oblivious adversary và adaptive adversary.
7. Trong ski rental, chi phí OPT theo số ngày \(T\) là gì?
8. Chiến lược ski rental chuẩn có bảo đảm cạnh tranh nào?
9. List scheduling gán công việc lên \(m\) máy giống nhau có cận nào?
10. Vì sao cận list scheduling không cho biết p99 latency của dịch vụ?
11. Phân biệt worst-case và average-case.
12. Vì sao \(E[ALG]/E[OPT]\) không nhất thiết bằng \(E[ALG/OPT]\)?
13. Trong M/M/1, điều kiện ổn định là gì?
14. Vì sao latency trung bình tăng nhanh khi \(\lambda\) tiến gần \(\mu\)?
15. Hai workload có cùng arrival rate trung bình có thể có p99 khác nhau vì sao?
16. Nêu ít nhất bốn metric cần đo ngoài tổng chi phí.
17. Trace lịch sử có những giới hạn gì khi dự báo tương lai?
18. Consistency và robustness có ý nghĩa gì trong thuật toán có dự báo?
19. Regret khác competitive ratio ở benchmark như thế nào?
20. Đề xuất một kế hoạch kết hợp worst-case, workload model và stress test cho hệ thống trực tuyến.

**Đáp án gợi ý**

1. Online chỉ biết yêu cầu hiện tại và quá khứ; offline biết toàn bộ chuỗi trước khi quyết định.
2. Chi phí tối ưu của thuật toán ngoại tuyến hợp lệ khi biết toàn bộ chuỗi \(\sigma\).
3. \(ALG(\sigma)\le cOPT(\sigma)+\beta\) với mọi chuỗi hợp lệ \(\sigma\).
4. Nó so sánh chi phí với OPT trên cùng chuỗi, không đo năng lực phục vụ tuyệt đối.
5. Worst-case lấy supremum trên mọi chuỗi hợp lệ, không cân theo xác suất.
6. Oblivious chọn chuỗi trước khi thấy randomness; adaptive có thể dựa trên hành vi quan sát được của thuật toán.
7. \(OPT(T)=\min(T,B)\).
8. Chiến lược chuẩn đạt 2-competitive theo mô hình ski rental cơ bản.
9. \(C_{\max}^{ALG}\le(2-1/m)C_{\max}^{OPT}\).
10. Vì hàm chi phí là makespan của các job, không phải phân phối latency từng request.
11. Worst-case xét đầu vào tệ nhất; average-case lấy kỳ vọng theo phân phối đã nêu.
12. Phép lấy tỷ số và phép lấy kỳ vọng không giao hoán nói chung.
13. \(\lambda<\mu\).
14. Vì \(E[T]=1/(\mu-\lambda)\) trong mô hình M/M/1.
15. Burstiness, tương quan và phân phối khoảng cách giữa yêu cầu khác nhau.
16. Throughput, mean/median/p95/p99 latency, queue length, utilization, error/rejection rate, cost và SLO violations.
17. Không chứa sự kiện chưa xảy ra, distribution shift hoặc đối thủ mới; cách thu thập có thể thiên lệch.
18. Consistency là hiệu năng tốt khi dự báo đúng; robustness là giới hạn thiệt hại khi dự báo sai.
19. Competitive ratio so với OPT biết toàn bộ chuỗi; regret so với comparator hoặc chính sách tham chiếu đã định nghĩa.
20. Nêu worst-case guardrail, thu trace, mô hình tải, đo tail metrics, stress/adversarial test, fallback và quy trình cập nhật khi drift.

## 24. Ghi nhớ

Bảo đảm worst-case trả lời câu hỏi thuật toán có thể tệ đến mức nào trên mọi chuỗi hợp lệ. Competitive ratio so sánh chi phí trực tuyến với OPT ngoại tuyến trên cùng chuỗi; nó không phải dự báo tải, throughput hay latency của một workload cụ thể.

Để dự đoán vận hành, cần bổ sung phân phối yêu cầu, trace, burstiness, tương quan, tail metrics và kiểm thử ngoài mẫu. Expected cost và dự báo có ích khi giả định phù hợp, nhưng phải có guardrail trước chuỗi bất lợi và distribution shift. Cách đánh giá chắc chắn nhất là giữ riêng ba loại kết luận: bảo đảm toán học, dự báo theo mô hình workload và kết quả benchmark thực tế.
