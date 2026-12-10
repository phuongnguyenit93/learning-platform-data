# Chọn số lần lặp cùng cách ghi nhận biến động

Một lần kiểm thử thành công chỉ cho biết hệ thống đã đáp ứng điều kiện trong lần chạy đó. Với hệ thống phân tán, kết quả có thể thay đổi theo tải, lịch chạy, trạng thái cache, độ trễ mạng, vị trí replica, dữ liệu, thời điểm triển khai và nhiều yếu tố ngẫu nhiên khác. Một kịch bản có thể phục hồi trong 40 giây ở lần chạy này nhưng mất 75 giây ở lần khác; một dependency có thể chỉ timeout khi nhiều request đồng thời tranh chấp connection pool.

Vì vậy, kiểm thử độ tin cậy cần lặp lại thí nghiệm và ghi nhận biến động giữa các lần chạy. Số lần lặp phải phù hợp với câu hỏi cần trả lời: xác minh hành vi có thể tái hiện, ước lượng độ trễ phục hồi, đo tỷ lệ lỗi hay tìm một failure mode hiếm. Nhóm cần định nghĩa đơn vị thử nghiệm, điều kiện giữ cố định, yếu tố được phép thay đổi, cách tổng hợp dữ liệu và mức độ tin cậy mong muốn.

Bài học này thuộc chương **Thiết kế thí nghiệm** của module **kiểm thử độ tin cậy**. Mục tiêu là chọn số lần lặp có căn cứ, phân biệt biến động tự nhiên với thay đổi có ý nghĩa, và lưu bằng chứng đủ để người khác hiểu cũng như tái hiện kết quả.

## 1. Vì sao cần lặp lại thí nghiệm?

Kết quả kiểm thử reliability thường có tính biến động. Một số nguyên nhân phổ biến:

- **Tải thay đổi:** request đến theo burst, số worker hoạt động khác nhau hoặc queue có backlog từ trước.
- **Trạng thái hệ thống:** cache warm/cold, connection pool, garbage collection, autoscaling và background job ảnh hưởng đến thời gian phản hồi.
- **Mạng và dependency:** độ trễ, packet loss, DNS lookup, throttling hoặc sự cố dịch vụ ngoài có thể thay đổi giữa các lần chạy.
- **Lịch và thứ tự thực thi:** thí nghiệm chạy cùng lúc với backup, deployment, batch job hoặc tác vụ bảo trì.
- **Dữ liệu và phân bố request:** kích thước payload, tenant, loại truy vấn và trạng thái dữ liệu khác nhau.
- **Ngẫu nhiên trong hệ thống:** lịch lập lịch thread, retry, bầu chọn leader, phân phối traffic và thời điểm lỗi xảy ra.
- **Cách tiêm lỗi:** fault có thể bắt đầu ở thời điểm khác nhau, tác động đến tỷ lệ traffic khác nhau hoặc không đi qua đúng đường xử lý dự kiến.

Lặp lại giúp trả lời các câu hỏi:

1. Hành vi quan sát có xuất hiện ổn định qua nhiều lần chạy không?
2. Thời gian phát hiện, failover hoặc phục hồi dao động bao nhiêu?
3. Một lần chạy bất thường là ngoại lệ có nguyên nhân hay là dấu hiệu của rủi ro thật?
4. Có đủ bằng chứng để nói tỷ lệ lỗi thấp hơn một ngưỡng hay chưa?
5. Thay đổi cấu hình hoặc phiên bản có làm kết quả tốt hơn một cách đáng tin cậy không?

Không phải bài kiểm thử nào cũng cần số lần lặp lớn. Nếu mục tiêu là xác minh một cấu hình có được tải đúng hay không, một lần chạy có thể đủ để phát hiện lỗi rõ ràng. Nếu mục tiêu là ước lượng xác suất lỗi hiếm hoặc so sánh latency giữa hai phiên bản, cần nhiều quan sát hơn và phương pháp thống kê phù hợp.

## 2. Xác định đơn vị lặp trước khi đếm

Trước khi chọn số lần lặp, hãy định nghĩa một **trial (lần thử)** là gì. Nếu không thống nhất đơn vị, con số “đã chạy 100 lần” có thể mang nhiều ý nghĩa khác nhau.

Các đơn vị thường gặp:

- **Một lần chạy độc lập của thí nghiệm:** chuẩn bị baseline, tiêm lỗi, quan sát, gỡ lỗi và xác minh phục hồi.
- **Một lần thực hiện fault injection:** ví dụ một lần dừng process hoặc một lần tạo timeout ở dependency.
- **Một phiên tải (load session):** một cửa sổ chạy với profile tải đã định.
- **Một request hoặc transaction:** phù hợp khi đo tỷ lệ lỗi theo request, nhưng cần xem xét sự phụ thuộc giữa các request.
- **Một chu kỳ failover/restore:** một lần chuyển đổi dự phòng hoặc khôi phục từ backup.
- **Một khoảng quan sát:** ví dụ một giờ soak test, một ngày vận hành hoặc một cửa sổ SLO.

Không nên đánh đồng 10.000 request trong cùng một lần chạy với 10.000 thí nghiệm độc lập. Các request đó có thể chia sẻ cùng host, cache, database, network, phiên bản và trạng thái hệ thống. Khi một dependency bị nghẽn, hàng nghìn request có thể cùng thất bại vì một sự kiện chung. Đơn vị thống kê phải phản ánh cách dữ liệu được tạo ra.

Ví dụ, khi đánh giá khả năng phục hồi sau khi một replica bị dừng, đơn vị phù hợp thường là một lần thử failover hoàn chỉnh. Trong mỗi lần thử có thể có hàng nghìn request để đo SLI, nhưng các request không tự động trở thành hàng nghìn lần thử failover độc lập.

## 3. Phân biệt lặp lại, tái lập và biến thiên

Ba khái niệm này giúp xác định điều gì đang được kiểm tra:

- **Repeatability (khả năng lặp lại):** cùng nhóm, cùng môi trường, cùng quy trình và cấu hình có thể thu được kết quả tương tự qua các lần chạy gần nhau.
- **Reproducibility (khả năng tái lập):** nhóm khác hoặc môi trường khác có thể thực hiện theo tài liệu và thu được kết quả tương thích trong giới hạn đã định.
- **Variability (độ biến thiên):** mức độ kết quả thay đổi giữa các lần chạy hoặc giữa các quan sát.

Một bài test có repeatability tốt nhưng reproducibility kém có thể phụ thuộc vào script nội bộ, dữ liệu không được lưu hoặc một cấu hình ngầm. Ngược lại, hai môi trường có thể cho kết quả khác nhau vì topology hoặc capacity khác; đó không nhất thiết là lỗi của phép thử, nhưng giới hạn phải được ghi rõ.

Lặp lại không có nghĩa là chạy y hệt một thao tác mà không kiểm tra điều kiện ban đầu. Nếu lần đầu queue rỗng nhưng lần sau còn backlog, kết quả không còn so sánh trực tiếp được. Mỗi lần chạy cần xác minh precondition và ghi lại trạng thái nền.

## 4. Chọn số lần lặp theo mục tiêu

Không có một con số cố định phù hợp cho mọi reliability test. Số lần lặp phụ thuộc loại kết quả cần ước lượng, mức biến động, độ hiếm của failure mode, mức sai số chấp nhận và chi phí thực hiện.

### 4.1. Xác minh hành vi có thể tái hiện

Với một hành vi có tính xác định, chẳng hạn kiểm tra process restart có kích hoạt đúng hoặc circuit breaker có chuyển trạng thái theo cấu hình, vài lần chạy độc lập có thể đủ để phát hiện lỗi quy trình. Dù vậy, nên lặp ở những điều kiện khác nhau có ý nghĩa, ví dụ:

- Khi tải thấp và tải đại diện.
- Với cache warm và cache cold nếu hai trạng thái thuộc phạm vi yêu cầu.
- Trước và sau khi dependency phục hồi.
- Với các replica hoặc node khác nhau.
- Sau khi deploy hoặc restart có kiểm soát.

Nếu mỗi lần chạy có cùng một precondition nhưng thay đổi một yếu tố, hãy ghi rõ yếu tố đó. Mục tiêu là xác minh hành vi qua các trạng thái quan trọng, không phải tăng số lần chạy một cách hình thức.

### 4.2. Ước lượng trung bình và độ biến thiên

Nếu muốn ước lượng thời gian failover hoặc restore, cần có nhiều lần chạy độc lập để tính trung bình và mức phân tán. Một pilot nhỏ có thể giúp ước lượng độ lệch chuẩn, sau đó dùng sai số mong muốn để chọn số lần chạy chính thức.

Khi số lần chạy ít hoặc dữ liệu lệch mạnh, trung vị và các giá trị từng lần có thể hữu ích hơn một con số trung bình duy nhất. Không nên kết luận rằng hệ thống “luôn phục hồi trong 30 giây” chỉ vì trung bình 30 giây; cần xem phân vị cao, giá trị lớn nhất và điều kiện gây ra các lần chậm.

### 4.3. Phát hiện failure mode hiếm

Nếu mục tiêu là có cơ hội cao phát hiện một lỗi hiếm, số lần lặp cần đủ lớn so với xác suất mục tiêu. Với các lần thử độc lập và xác suất lỗi p không đổi, xác suất gặp ít nhất một lỗi sau n lần là:

\[
P(\text{ít nhất một lỗi}) = 1-(1-p)^n
\]

Muốn có xác suất phát hiện ít nhất q, số lần thử tối thiểu theo mô hình là:

\[
n \geq \frac{\ln(1-q)}{\ln(1-p)}
\]

Ví dụ, nếu muốn có 95% cơ hội quan sát ít nhất một lỗi khi xác suất lỗi thực sự là 1% mỗi lần thử, cần khoảng 299 lần thử độc lập. Con số này chỉ đúng với giả định xác suất ổn định và các lần thử độc lập. Nếu mỗi lần chạy chia sẻ cùng trạng thái hoặc lỗi có xu hướng xuất hiện theo cụm, số lần thử hiệu dụng thấp hơn.

Điểm quan trọng: không quan sát thấy lỗi không chứng minh xác suất lỗi bằng 0. Nó chỉ giới hạn mức rủi ro có thể loại trừ dựa trên số lần thử và giả định thống kê.

### 4.4. So sánh hai phiên bản hoặc hai cấu hình

Khi so sánh phiên bản A và B, số lần lặp cần đủ để phân biệt thay đổi thực với biến động tự nhiên. Cần:

- Chạy nhiều lần trên các điều kiện tương đương.
- Dùng cùng profile tải, dữ liệu, thời lượng và định nghĩa metric.
- Xen kẽ hoặc ngẫu nhiên hóa thứ tự A/B khi có thể để giảm ảnh hưởng của thời điểm.
- Nếu có thể, chạy song song trên nhóm traffic hoặc môi trường tách biệt.
- Ghi lại khác biệt cấu hình và dependency.
- Xác định trước mức thay đổi có ý nghĩa thực tế, không chỉ khác biệt thống kê.

Nếu B giảm latency trung bình 2 ms nhưng biến động tự nhiên giữa các lần chạy là 20 ms, chưa có cơ sở kết luận cải thiện có ý nghĩa. Cần xem khoảng tin cậy, phân phối và yêu cầu người dùng.

## 5. Dùng pilot run để ước lượng số lần lặp

Một cách thực tế là chạy pilot trước khi quyết định số lần chính thức.

Quy trình:

1. Chọn một số lần chạy ban đầu đủ để quan sát điều kiện vận hành và ước lượng biến động.
2. Kiểm tra dữ liệu có ổn định, có outlier hoặc yếu tố gây nhiễu không.
3. Tính trung bình, độ lệch chuẩn, median và phân vị phù hợp.
4. Xác định sai số tối đa chấp nhận được hoặc mức khác biệt cần phát hiện.
5. Ước lượng số lần lặp cần thiết.
6. Chốt kế hoạch trước khi chạy bộ thử chính thức.

Với mục tiêu ước lượng trung bình, công thức xấp xỉ khi các quan sát độc lập và phân phối đủ phù hợp là:

\[
n \approx \left(\frac{z_{\alpha/2}\,s}{E}\right)^2
\]

Trong đó:

- \(n\) là số lần lặp cần thiết.
- \(z_{\alpha/2}\) là hệ số theo mức tin cậy mong muốn, ví dụ khoảng 1,96 cho khoảng tin cậy 95% trong xấp xỉ chuẩn.
- \(s\) là độ lệch chuẩn ước lượng từ pilot.
- \(E\) là sai số biên mong muốn của ước lượng trung bình.

Công thức là hướng dẫn lập kế hoạch, không thay thế phân tích phù hợp với dữ liệu lệch, có tương quan hoặc có nhiều nhóm. Khi mẫu nhỏ, dùng hệ số t phù hợp và đánh giá giả định phân phối. Nếu phân phối thời gian phục hồi có đuôi dài, có thể cần nhiều mẫu hơn hoặc dùng phương pháp bootstrap/phi tham số.

Ví dụ: pilot cho thấy độ lệch chuẩn thời gian restore khoảng 8 giây. Nhóm muốn sai số biên xấp xỉ 4 giây với mức tin cậy 95%. Ước lượng sơ bộ:

\[
n \approx \left(\frac{1.96 \times 8}{4}\right)^2 \approx 15.4
\]

Có thể lập kế hoạch khoảng 16 lần chạy độc lập làm mốc ban đầu, sau đó điều chỉnh theo phân phối và mức độ phụ thuộc của dữ liệu. Không nên coi 16 là quy tắc chung cho mọi bài test.

## 6. Ghi nhận biến động giữa các lần chạy

Không chỉ lưu một giá trị trung bình. Mỗi lần chạy cần có bản ghi riêng để có thể kiểm tra phân phối và truy ngược nguyên nhân của kết quả bất thường.

Các thống kê cơ bản:

| Thống kê | Ý nghĩa | Khi hữu ích |
|---|---|---|
| Mean (trung bình) | Tổng các giá trị chia số quan sát | Theo dõi xu hướng tổng quát khi dữ liệu không quá lệch |
| Median (trung vị) | Giá trị giữa sau khi sắp xếp | Ít bị kéo bởi một số lần chạy rất chậm |
| Min/Max | Giá trị nhỏ nhất/lớn nhất | Thấy phạm vi quan sát và trường hợp cực trị |
| Standard deviation (độ lệch chuẩn) | Mức phân tán quanh trung bình | Đánh giá biến động tuyệt đối |
| Percentiles (phân vị) | Ngưỡng mà một tỷ lệ quan sát nằm dưới hoặc bằng | Theo dõi đuôi phân phối, ví dụ p90/p95/p99 |
| Coefficient of variation (CV) | Độ lệch chuẩn chia trung bình | So sánh mức biến động tương đối khi mean dương và có ý nghĩa |

Với dữ liệu \(x_1,\ldots,x_n\), trung bình mẫu:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}}
\]

Hệ số biến thiên:

\[
CV=\frac{s}{\bar{x}}\times 100\%
\]

CV không phù hợp khi trung bình gần 0, có thể âm hoặc không có ý nghĩa tỷ lệ. Khi đó nên báo cáo độ lệch chuẩn hoặc một thước đo phân tán khác.

### 6.1. Phân biệt biến động giữa các run và biến động bên trong một run

Một run có thể chứa hàng nghìn request. Latency p95 trong run mô tả phân phối request của run đó. Độ lệch giữa p95 của các run mô tả biến động giữa các lần thử. Hai lớp biến động không nên gộp nhầm.

Ví dụ:

- Run 1: request latency p95 = 120 ms.
- Run 2: request latency p95 = 135 ms.
- Run 3: request latency p95 = 118 ms.

Các giá trị 120, 135 và 118 ms là ba quan sát ở cấp run. Không nên lấy tất cả request của ba run rồi quên mất ranh giới run nếu mục tiêu là đánh giá độ lặp lại của thí nghiệm.

Cũng không nên lấy trung bình đơn giản các p95 của nhiều run để thay cho p95 của toàn bộ request mà không xác định phương pháp. Phân vị không có tính cộng gộp tuyến tính; hãy tính từ dữ liệu gốc hoặc dùng phương pháp tổng hợp đã định nghĩa.

### 6.2. Báo cáo phân phối, không chỉ báo cáo mean

Giả sử thời gian phục hồi qua 10 lần chạy (giây) là:

\[
42,\ 45,\ 43,\ 44,\ 46,\ 42,\ 80,\ 44,\ 43,\ 45
\]

Mean là 47,4 giây; median là 44 giây. Lần chạy 80 giây kéo trung bình lên, nhưng không nên tự động xóa lần chạy đó. Hãy kiểm tra timeline, tải, packet loss, deployment hoặc trạng thái dependency. Nếu có nguyên nhân ngoại cảnh được chứng minh, ghi chú và báo cáo cả dữ liệu đầy đủ lẫn phân tích có phân nhóm. Nếu 80 giây là một kết quả hợp lệ trong điều kiện bình thường, nó là bằng chứng về đuôi phân phối và có thể liên quan trực tiếp đến SLO/RTO.

## 7. Khoảng tin cậy và cách diễn giải

Khoảng tin cậy giúp thể hiện mức không chắc chắn của ước lượng. Với trung bình, khoảng tin cậy xấp xỉ có dạng:

\[
\bar{x} \pm t_{\alpha/2,n-1}\frac{s}{\sqrt{n}}
\]

Khi giả định phân phối và độc lập phù hợp, khoảng tin cậy 95% cho biết phương pháp tạo khoảng có mức bao phủ 95% trong các lần lấy mẫu lặp lại theo mô hình. Không nên diễn giải nó như xác suất 95% rằng một khoảng cụ thể chứa tham số cố định sau khi đã quan sát dữ liệu.

Với tỷ lệ thành công hoặc lỗi, có thể dùng khoảng tin cậy cho tỷ lệ nhị thức, chẳng hạn Wilson hoặc exact binomial, đặc biệt khi số lỗi ít hoặc tỷ lệ gần 0/1. Xấp xỉ chuẩn đơn giản có thể không phù hợp với mẫu nhỏ hoặc failure hiếm.

### 7.1. Quy tắc ba khi không quan sát thấy lỗi

Trong n lần thử độc lập, nếu không quan sát thấy lỗi nào, một xấp xỉ thường dùng là **rule of three**: cận trên 95% cho xác suất lỗi gần bằng \(3/n\).

Ví dụ, không thấy lỗi trong 100 lần thử độc lập không có nghĩa xác suất lỗi bằng 0; cận trên xấp xỉ vẫn khoảng 3%. Muốn cận trên gần 1%, cần khoảng 300 lần thử không có lỗi theo giả định của quy tắc này.

Quy tắc ba chỉ là xấp xỉ cho dữ liệu nhị thức với các lần thử độc lập và xác suất ổn định. Nó không phù hợp nếu các lần thử có tương quan mạnh, điều kiện thay đổi hoặc cách ghi nhận lỗi không đầy đủ.

### 7.2. Số lần lặp và khả năng phát hiện khác biệt

Khi so sánh A/B, cần phân biệt:

- **Statistical significance:** dữ liệu có đủ bằng chứng cho thấy khác biệt không chỉ do biến động lấy mẫu theo mô hình hay không.
- **Practical significance:** mức khác biệt có đủ lớn để cải thiện trải nghiệm, giảm rủi ro hoặc đáp ứng mục tiêu vận hành không.

Một cải thiện nhỏ có thể có ý nghĩa thống kê khi mẫu rất lớn nhưng không đáng kể về nghiệp vụ. Ngược lại, một thay đổi có tác động lớn nhưng mẫu nhỏ có thể chưa đạt mức tin cậy thống kê. Hãy định nghĩa mức cải thiện tối thiểu có ý nghĩa trước khi chạy.

## 8. Kiểm soát điều kiện để các lần chạy có thể so sánh

Lặp lại có ích khi các lần chạy được thực hiện theo một quy trình nhất quán. Cần ghi hoặc kiểm soát các yếu tố sau:

- Phiên bản ứng dụng, image, schema và dependency.
- Cấu hình timeout, retry, circuit breaker, autoscaling và resource limit.
- Topology: số replica, node, zone, region và vị trí dependency.
- Profile tải: tốc độ request, concurrency, tỷ lệ endpoint, kích thước payload và thời lượng.
- Dữ liệu thử: trạng thái ban đầu, số bản ghi, tenant, cache và transaction seed.
- Trạng thái môi trường: CPU/memory baseline, queue depth, connection pool và background jobs.
- Fault injection: loại lỗi, target, cường độ, thời điểm bắt đầu, thời lượng và phạm vi traffic.
- Công cụ tạo tải, phiên bản script, random seed và cách ghi metric.
- Thời gian warm-up, cửa sổ đo và tiêu chí kết thúc.
- Sự kiện ngoại cảnh: deploy, backup, network maintenance, quota hoặc sự cố nhà cung cấp.

Nếu một yếu tố thay đổi có chủ đích, hãy coi đó là biến thử nghiệm và ghi trong thiết kế. Nếu thay đổi ngoài ý muốn, đánh dấu run bị ảnh hưởng và quyết định cách phân tích dựa trên nguyên nhân, không dựa vào việc kết quả có thuận lợi hay không.

## 9. Randomization, blocking và thứ tự chạy

Thứ tự chạy có thể tạo sai lệch. Ví dụ, nếu luôn chạy phiên bản A vào buổi sáng và B vào buổi tối, khác biệt tải nền có thể bị nhầm là khác biệt phiên bản.

Một số kỹ thuật:

- **Randomization:** ngẫu nhiên hóa thứ tự chạy A/B hoặc seed fault khi có thể để giảm ảnh hưởng của xu hướng thời gian.
- **Blocking:** chia các lần chạy thành nhóm theo điều kiện nền tương tự, ví dụ cùng cửa sổ tải hoặc cùng loại host, rồi so sánh trong từng block.
- **Pairing:** ghép các lần chạy A và B có điều kiện gần tương đương để giảm biến động nền.
- **Interleaving:** xen kẽ A/B thay vì chạy toàn bộ A rồi mới chạy B, nếu không gây ảnh hưởng chéo.
- **Repeat across windows:** lặp ở nhiều thời điểm hoặc cửa sổ vận hành để xem kết quả có phụ thuộc lịch hay không.

Không phải kỹ thuật nào cũng áp dụng được cho mọi thí nghiệm. Với một fault có thể làm thay đổi trạng thái hệ thống hoặc dữ liệu, cần reset/restore trước lần chạy tiếp theo. Nếu không thể reset hoàn toàn, ghi nhận trạng thái tích lũy và tránh xem các run như độc lập.

## 10. Xử lý outlier và lần chạy bất thường

Outlier là quan sát khác biệt đáng kể so với phần còn lại. Nó có thể là lỗi đo, điều kiện ngoại cảnh hoặc biểu hiện thật của failure mode hiếm.

Quy trình xử lý:

1. Giữ nguyên bản ghi gốc.
2. Kiểm tra timestamp, log, trace và metric quanh thời điểm bất thường.
3. Xem xét deployment, background job, network, quota, host event và dependency.
4. Phân loại nguyên nhân: lỗi công cụ, vi phạm precondition, yếu tố gây nhiễu hoặc kết quả hợp lệ.
5. Ghi lý do nếu loại khỏi một phân tích cụ thể; không xóa khỏi dữ liệu lưu trữ.
6. Báo cáo kết quả tổng thể và phân tích phân nhóm khi phù hợp.
7. Chạy bổ sung nếu cần, nhưng không chạy lại chỉ để thay thế một kết quả xấu.

Một lần phục hồi chậm có thể là sự kiện hiếm nhưng quan trọng. Nếu nhóm xóa nó vì làm mean xấu đi, báo cáo sẽ che giấu chính loại rủi ro mà reliability testing cần phát hiện.

## 11. Khi nào các lần lặp không độc lập?

Các lần thử có thể phụ thuộc lẫn nhau khi:

- Cache từ run trước vẫn còn warm.
- Queue hoặc database chưa được reset.
- Autoscaler vẫn đang scale up/down sau fault trước.
- Circuit breaker hoặc retry budget chưa trở về trạng thái ban đầu.
- Replication lag hoặc backlog còn tồn tại.
- Một lần chạy làm thay đổi dữ liệu, quota hoặc trạng thái account cho lần sau.
- Các run liên tiếp cùng chịu một sự cố mạng hoặc cùng host bị quá tải.
- Nhiều request trong cùng run cùng phụ thuộc vào một sự kiện chung.

Nếu không xử lý được sự phụ thuộc, hãy chọn đơn vị phân tích phù hợp, dùng block theo thời gian, reset trạng thái khi có thể hoặc dùng phương pháp thống kê cho dữ liệu có cấu trúc cụm. Không nên áp dụng công thức mẫu độc lập một cách máy móc.

Một cách thực tế là tạo **run manifest** để ghi điều kiện trước mỗi lần thử. Chỉ đánh dấu run hợp lệ khi các precondition đạt. Nếu run 4 bắt đầu khi queue còn backlog từ run 3, hãy ghi nhận và phân loại; không gộp vô điều kiện vào cùng tập so sánh.

## 12. Mẫu ghi nhận từng lần chạy

Mỗi run nên có một định danh riêng và lưu dữ liệu đủ để tái hiện. Ví dụ:

~~~yaml
experiment_id: REL-EXP-FAILOVER-003
run_id: REL-EXP-FAILOVER-003-R07
scenario: single-replica-failure-under-load
started_at_utc: "2026-12-10T02:00:00Z"
ended_at_utc: "2026-12-10T02:08:30Z"
environment:
  application_version: "2.8.1"
  topology: "3 replicas across 3 hosts"
  region: "test-region-a"
  load_profile: "representative-peak-v2"
  concurrency: 500
  dataset_id: "orders-seed-2026-12"
fault:
  type: "process-stop"
  target: "replica-2"
  injected_at_utc: "2026-12-10T02:03:00Z"
  duration_seconds: 60
baseline:
  order_success_rate: 0.999
  latency_p95_ms: 180
measurements:
  detection_seconds: 4.2
  failover_seconds: 12.5
  service_restore_seconds: 18.7
  latency_p95_during_ms: 260
  duplicate_order_count: 0
  missing_order_count: 0
recovery:
  backlog_cleared: true
  data_reconciled: true
  stable_window_minutes: 10
validity:
  preconditions_met: true
  confounders: []
  outlier_reason: null
evidence:
  metrics_uri: "metrics/run-R07"
  logs_uri: "logs/run-R07"
  traces_uri: "traces/run-R07"
  reconciliation_uri: "audit/run-R07"
result:
  hypothesis_status: "pending-review"
  notes: []
~~~

Đây là cấu trúc minh họa. Tên trường có thể thay theo hệ thống quản lý test, nhưng nên giữ run ID, experiment ID, timestamp UTC, phiên bản, topology, tải, dữ liệu, fault, metric, validity và evidence. Không ghi secret, token hoặc dữ liệu cá nhân nhạy cảm vào manifest.

## 13. Tổng hợp kết quả của nhiều lần chạy

Khi tổng hợp, hãy giữ dữ liệu cấp run và tính thống kê theo định nghĩa đã chốt.

Một báo cáo tốt thường có:

- Số lần chạy dự kiến, số lần hoàn tất và số lần không hợp lệ.
- Mean, median, độ lệch chuẩn, min/max và phân vị phù hợp.
- Khoảng tin cậy hoặc giới hạn thống kê nếu mục tiêu cần ước lượng xác suất.
- Số failure, số request/transaction được quan sát và mẫu số.
- Danh sách outlier cùng nguyên nhân đã xác minh hoặc chưa xác định.
- Phân tích theo tải, phiên bản, host, zone hoặc thời điểm khi có ý nghĩa.
- Tỷ lệ đạt acceptance criteria và số lần vi phạm guardrail.
- Bằng chứng về dữ liệu, phục hồi và các lần chạy chưa hoàn tất.

Không nên chỉ báo “9/10 lần đạt”. Hãy cho biết lần không đạt có vi phạm điều kiện quan trọng nào, chẳng hạn một lần vượt RTO, một giao dịch bị trùng hoặc một lần replica còn lại bị quá tải. Với reliability, một lỗi hiếm có impact nghiêm trọng có thể quan trọng hơn tỷ lệ pass trung bình.

### 13.1. Ví dụ bảng tổng hợp

| Run | Thời gian restore (giây) | Error rate trong fault | Đơn trùng | Backlog sau phục hồi | Hợp lệ |
|---|---:|---:|---:|---|---|
| R01 | 42 | 0,8% | 0 | Đã xóa | Có |
| R02 | 45 | 0,9% | 0 | Đã xóa | Có |
| R03 | 43 | 0,7% | 0 | Đã xóa | Có |
| R04 | 44 | 0,8% | 0 | Đã xóa | Có |
| R05 | 46 | 1,0% | 0 | Đã xóa | Có |
| R06 | 42 | 0,8% | 0 | Đã xóa | Có |
| R07 | 80 | 2,5% | 0 | Còn backlog | Có |
| R08 | 44 | 0,9% | 0 | Đã xóa | Có |
| R09 | 43 | 0,8% | 0 | Đã xóa | Có |
| R10 | 45 | 0,9% | 0 | Đã xóa | Có |

Trong bảng, R07 vẫn là run hợp lệ nếu fault và precondition được thực hiện đúng. Nó có thời gian restore cao và backlog còn tồn tại, do đó cần điều tra. Nếu R07 xảy ra do công cụ tạo tải bị lỗi và không thực sự giữ profile đã định, có thể đánh dấu không hợp lệ cho phép so sánh đó, nhưng phải lưu lý do và không xóa dữ liệu gốc.

## 14. Lập kế hoạch số lần lặp theo từng loại bài reliability

| Loại thí nghiệm | Đơn vị lặp phù hợp | Cách chọn số lần |
|---|---|---|
| Process restart | Một lần restart với baseline và xác minh phục hồi hoàn chỉnh | Đủ để kiểm tra các trạng thái quan trọng, node/replica khác nhau và điều kiện tải đại diện |
| Failover | Một chu kỳ failover và phục hồi | Dựa trên biến động thời gian chuyển đổi, số topology và failure mode cần bao phủ |
| Soak test | Một phiên chạy dài hạn | Chọn thời lượng theo chu kỳ tích lũy; lặp ở nhiều cửa sổ nếu có yếu tố thời gian |
| Dependency timeout | Một lần tiêm fault với scope/tải xác định | Lặp nhiều run độc lập, thay đổi có chủ đích độ trễ, tỷ lệ traffic hoặc thời điểm |
| Restore backup | Một lần restore hoàn chỉnh từ điểm backup xác định | Lặp với các loại backup, thời điểm, dữ liệu và vùng phục hồi cần xác minh |
| Tỷ lệ lỗi hiếm | Một request/transaction hoặc một trial được định nghĩa rõ | Tính số quan sát theo xác suất mục tiêu và mức tin cậy, đồng thời xét tương quan |
| So sánh cấu hình | Một run trên mỗi cấu hình trong block tương đương | Dùng pilot để ước lượng biến động và xác định mức cải thiện tối thiểu |

Bảng không đưa ra con số mặc định vì số lần phù hợp phụ thuộc mục tiêu, độ biến động và chi phí. Với bài test restore có thể mất hàng giờ, số lần ít hơn nhưng cần chọn các điểm backup và tình huống đại diện. Với request-level failure rate, số quan sát có thể rất lớn nhưng phải xử lý sự phụ thuộc theo run hoặc theo thời gian.

## 15. Những sai lầm thường gặp

- **Chọn số lần theo thói quen:** “chạy ba lần là đủ” không có căn cứ nếu mục tiêu là đo lỗi hiếm hoặc ước lượng p99.
- **Đếm request như run độc lập:** các request có thể cùng chịu một sự kiện chung.
- **Chỉ lưu mean:** che giấu biến động, outlier và đuôi phân phối.
- **Loại kết quả xấu không có lý do:** làm sai lệch kết luận và bỏ qua failure mode hiếm.
- **Không xác minh baseline giữa các lần:** trạng thái tích lũy khiến các run không so sánh được.
- **Chạy A rồi B theo thứ tự cố định:** xu hướng tải hoặc thời điểm có thể gây sai lệch so sánh.
- **Lấy trung bình các percentile:** percentile không thể gộp bằng phép tính trung bình đơn giản.
- **Kết luận không có lỗi nghĩa là xác suất bằng 0:** mẫu hữu hạn chỉ giới hạn mức rủi ro có thể loại trừ.
- **Bỏ qua run chưa hoàn tất:** sự cố kéo dài có thể bị loại khỏi báo cáo và làm kết quả đẹp giả tạo.
- **Không ghi phiên bản và topology:** người khác không thể tái hiện điều kiện đã tạo ra kết quả.
- **Tăng số lần chạy sau khi thấy kết quả không thuận lợi mà không có quy tắc:** việc dừng hoặc kéo dài lấy mẫu tùy ý có thể làm sai lệch diễn giải thống kê.

## 16. Checklist trước khi chốt kế hoạch lặp

- [ ] Đã xác định mục tiêu: xác minh hành vi, ước lượng trung bình, đo tỷ lệ lỗi hay so sánh cấu hình.
- [ ] Đã định nghĩa rõ một trial/run là gì.
- [ ] Đã phân biệt run độc lập với request bên trong run.
- [ ] Đã xác định số lần ban đầu và lý do lựa chọn.
- [ ] Có pilot hoặc dữ liệu lịch sử để ước lượng biến động khi cần.
- [ ] Mức sai số, confidence hoặc xác suất phát hiện mục tiêu được xác định trước.
- [ ] Đã xem xét tính độc lập và điều kiện cần reset giữa các run.
- [ ] Baseline, tải, dữ liệu, phiên bản, topology và fault injection được ghi lại.
- [ ] Thứ tự chạy được ngẫu nhiên hóa, xen kẽ hoặc block khi phù hợp.
- [ ] Metric cấp run và metric cấp request được phân biệt.
- [ ] Mean, median, độ lệch chuẩn và phân vị được chọn theo mục tiêu.
- [ ] Outlier được điều tra, giữ dữ liệu gốc và ghi lý do xử lý.
- [ ] Run chưa hoàn tất hoặc vi phạm precondition được báo cáo minh bạch.
- [ ] Kết quả có timestamp, evidence và run ID để truy vết.
- [ ] Kết luận nêu rõ giới hạn mẫu và không khái quát vượt phạm vi thử.

## 17. Ghi nhớ

Số lần lặp phải xuất phát từ câu hỏi cần trả lời. Xác minh hành vi xác định, ước lượng thời gian phục hồi, đo tỷ lệ lỗi hiếm và so sánh hai cấu hình có yêu cầu mẫu khác nhau. Một pilot giúp ước lượng biến động; công thức mẫu và xác suất phát hiện giúp lập kế hoạch; nhưng mọi tính toán đều cần xem xét đơn vị thử và tính độc lập của quan sát.

Hãy lưu từng run, không chỉ lưu số trung bình. Ghi lại điều kiện nền, phiên bản, topology, tải, fault, timestamp, metric, outlier và bằng chứng phục hồi. Báo cáo cả độ phân tán và giới hạn thống kê để nhóm biết kết quả ổn định đến đâu, còn rủi ro nào chưa được kiểm chứng và cần lặp thêm trong điều kiện nào.
