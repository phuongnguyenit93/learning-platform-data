# Chọn SLI và SLO phù hợp cho mục đích cảnh báo

Một cảnh báo theo SLO cần trả lời được hai câu hỏi: chất lượng dịch vụ mà người dùng nhận được đang lệch khỏi mục tiêu đến mức nào, và tốc độ suy giảm có đòi hỏi đội vận hành can thiệp ngay hay không. Muốn trả lời đúng, trước hết phải chọn chỉ số mức dịch vụ (SLI) phản ánh kết quả người dùng cần, đặt mục tiêu mức dịch vụ (SLO) có căn cứ, rồi dùng mức tiêu thụ error budget để quyết định khi nào cảnh báo.

Trong `DEVOPS_ALERTING_STRATEGY`, SLI và SLO là cơ sở để thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ và mức độ ảnh hưởng tới người dùng. Một metric hạ tầng đơn lẻ có thể giúp tìm nguyên nhân, nhưng không tự chứng minh dịch vụ đang đáp ứng cam kết. Bài học này tập trung vào cách chọn phép đo, định nghĩa mẫu số, đặt mục tiêu và chuyển mục tiêu thành cảnh báo phù hợp với đội trực.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt metric, SLI, SLO, SLA và error budget.
- Chọn SLI dựa trên hành trình và kết quả quan trọng với người dùng.
- Định nghĩa sự kiện tốt, sự kiện xấu, mẫu số và các trường hợp loại trừ một cách nhất quán.
- Chọn mục tiêu SLO và cửa sổ đánh giá dựa trên dữ liệu, kỳ vọng người dùng và khả năng vận hành.
- Tính error budget và burn rate để nhận biết tốc độ tiêu thụ ngân sách lỗi.
- Thiết kế cảnh báo nhanh và cảnh báo chậm bằng cửa sổ nhiều độ dài, đồng thời gắn cảnh báo với hành động cụ thể.

## 1. Phân biệt metric, SLI, SLO, SLA và error budget

Các thuật ngữ này có liên hệ với nhau nhưng đảm nhiệm những vai trò khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Metric | Số đo kỹ thuật hoặc nghiệp vụ được thu thập | CPU, số request, thời gian truy vấn, số đơn hàng |
| SLI (Service Level Indicator) | Phép đo định lượng chất lượng dịch vụ mà người dùng nhận được | Tỷ lệ checkout hợp lệ hoàn tất trong giới hạn thời gian |
| SLO (Service Level Objective) | Mục tiêu cần đạt cho một SLI trong cửa sổ xác định | 99,9% checkout hợp lệ thành công trong 30 ngày |
| SLA (Service Level Agreement) | Thỏa thuận với khách hàng về mức dịch vụ và hệ quả khi không đạt | Cam kết khả dụng kèm điều khoản tín dụng dịch vụ |
| Error budget | Phần chất lượng được phép không đạt trong cửa sổ SLO | Với SLO 99,9%, ngân sách sự kiện xấu là 0,1% |

Metric là nguyên liệu. SLI là cách diễn giải metric thành chất lượng dịch vụ. SLO là mục tiêu cho SLI. SLA có thể dùng SLO làm đầu vào nhưng thường là thỏa thuận chính thức với phạm vi, cách đo và hệ quả hợp đồng riêng. Không nên mặc định mọi SLO nội bộ đều là SLA.

Với SLO theo tỷ lệ sự kiện, error budget là phần sự kiện được phép không tốt:

\[
\text{Error budget fraction} = 1 - \text{SLO target}
\]

Ví dụ, SLO 99,9% cho phép 0,1% sự kiện hợp lệ không đạt điều kiện tốt trong cửa sổ. Nếu có 1.000.000 sự kiện hợp lệ thì ngân sách tương ứng là 1.000 sự kiện xấu. Với SLO theo thời gian khả dụng, 99,9% trong 30 ngày tương đương khoảng 43,2 phút không khả dụng, nếu cách đo thực sự dựa trên thời gian. Không quy đổi error budget sự kiện thành phút khi SLI không phải phép đo theo thời gian.

Error budget là công cụ quản lý rủi ro và tốc độ thay đổi. Khi ngân sách đang bị tiêu thụ nhanh, tổ chức có thể ưu tiên độ tin cậy, giảm phát hành rủi ro hoặc dành thời gian xử lý nguyên nhân. Cách áp dụng chính sách này cần được thống nhất giữa chủ sở hữu sản phẩm và đội kỹ thuật.

## 2. Bắt đầu từ hành trình và kết quả người dùng

### Chọn điều người dùng cần hoàn thành

Một SLI tốt mô tả kết quả mà người dùng hoặc bên tiêu thụ quan tâm. Trước khi chọn metric, hãy nêu hành trình và điều kiện thành công bằng ngôn ngữ nghiệp vụ.

Ví dụ với dịch vụ checkout:

- Hành trình: kiểm tra giỏ hàng, giữ hàng, xác nhận thanh toán, ghi nhận đơn hàng và trả kết quả.
- Kết quả cốt lõi: một đơn hàng hợp lệ được ghi nhận đúng một lần với trạng thái nhất quán.
- Kết quả bổ trợ: email xác nhận được gửi sau khi đơn hàng đã được ghi nhận.

Nếu chỉ đo số HTTP 200, hệ thống có thể báo tốt dù đơn hàng chưa được lưu hoặc trạng thái thanh toán không nhất quán. Nếu chỉ đo CPU, hệ thống có thể báo xấu dù người dùng vẫn hoàn tất giao dịch trong SLO. Hãy chọn điểm đo gần kết quả thực tế nhất và có bằng chứng đáng tin cậy.

### Các nhóm SLI thường dùng

| Nhóm chất lượng | Câu hỏi từ góc nhìn người dùng | Ví dụ SLI |
|---|---|---|
| Khả dụng | Thao tác hợp lệ có hoàn thành không? | Tỷ lệ yêu cầu hợp lệ kết thúc thành công |
| Độ trễ | Kết quả có đến đủ nhanh không? | Tỷ lệ giao dịch hoàn tất dưới ngưỡng thời gian |
| Tính đúng đắn | Kết quả hoặc dữ liệu có chính xác không? | Tỷ lệ giao dịch có trạng thái nhất quán, không ghi trùng |
| Tính kịp thời | Dữ liệu có mới đủ để sử dụng không? | Tỷ lệ bản ghi được cập nhật trong thời hạn |
| Độ bền | Dữ liệu đã xác nhận có được bảo toàn không? | Tỷ lệ ghi đã xác nhận còn tồn tại sau phục hồi |
| Năng lực xử lý | Công việc có được xử lý trước hạn không? | Tỷ lệ job hoàn tất trước deadline |

Không phải dịch vụ nào cũng cần một SLI cho mọi nhóm. Chọn một tập nhỏ đại diện cho các kết quả quan trọng nhất. Một SLI khó diễn giải hoặc không gắn với hành động vận hành sẽ làm tăng độ phức tạp mà không cải thiện quyết định.

## 3. Thiết kế phép đo SLI có mẫu số rõ ràng

### SLI theo tỷ lệ sự kiện tốt

Với nhiều dịch vụ, cách đơn giản và dễ kiểm chứng là đếm sự kiện tốt trên tổng số sự kiện hợp lệ:

\[
\text{SLI} = \frac{\text{Số sự kiện tốt}}{\text{Tổng số sự kiện hợp lệ}} \times 100\%
\]

Ví dụ: trong 10.000 lượt đăng nhập hợp lệ, 9.990 lượt tạo được phiên và truy cập tài nguyên được bảo vệ. SLI khả dụng là 99,9%.

Định nghĩa sự kiện hợp lệ rất quan trọng. Với API đăng nhập, có thể loại trừ thông tin xác thực sai do người dùng nhập nếu mục tiêu chỉ đo khả năng phục vụ yêu cầu hợp lệ. Nhưng không được loại trừ lỗi xác thực do database timeout hoặc lỗi nội bộ chỉ vì chúng xuất hiện ở bước kiểm tra thông tin đăng nhập. Những lỗi đó là thất bại của dịch vụ.

Hãy xác định rõ:

- Sự kiện nào bắt đầu một lượt đo?
- Sự kiện nào được tính là thành công?
- Sự kiện nào được tính là thất bại?
- Những trường hợp nào được loại trừ và vì sao?
- Đơn vị đếm là một request, một giao dịch logic, một người dùng hay một job?
- Retry được tính là nhiều lần thử hay một kết quả cuối cùng của cùng giao dịch?
- Mẫu số lấy từ nguồn dữ liệu nào và có thể đối chiếu được không?

Với thao tác có retry, đếm từng lần thử có thể làm tỷ lệ trông xấu hơn hoặc tốt hơn tùy cách hệ thống thực hiện retry. Nếu người dùng quan tâm kết quả cuối cùng của một giao dịch, hãy cân nhắc đo theo giao dịch logic và ghi nhận cả thời gian hoàn tất. Nếu mỗi lần thử đều tiêu tốn tài nguyên hoặc tạo rủi ro riêng, có thể cần thêm một SLI vận hành cho tỷ lệ retry.

### SLI độ trễ theo ngưỡng

Độ trễ trung bình có thể che giấu một nhóm request rất chậm. Với SLO, thường hữu ích hơn khi đo tỷ lệ sự kiện hoàn tất dưới một ngưỡng đã thống nhất:

\[
\text{Latency SLI} = \frac{\text{Số sự kiện hoàn tất trong ngưỡng}}{\text{Tổng số sự kiện hợp lệ}} \times 100\%
\]

Ví dụ: 99% lượt tìm kiếm hợp lệ phải trả kết quả trong 500 ms. Sự kiện mất kết nối hoặc timeout cần được định nghĩa là không tốt; không nên bỏ chúng khỏi mẫu số chỉ vì không có thời gian phản hồi hoàn chỉnh.

Có thể dùng histogram để đo phân bố độ trễ và tính tỷ lệ request dưới ngưỡng. Cần hiểu cách bucket được cấu hình và đảm bảo có bucket phù hợp với ngưỡng SLO. Phân vị p95 hoặc p99 có ích cho điều tra, nhưng một mục tiêu kiểu “p99 dưới 500 ms” không tương đương trực tiếp với tỷ lệ sự kiện tốt nếu không định nghĩa cách tính và cửa sổ. Hãy chọn dạng SLI mà đội có thể giải thích, kiểm chứng và cảnh báo nhất quán.

### SLI theo thời gian và SLI theo sự kiện

- **SLI theo thời gian (time-based):** chia cửa sổ thành các khoảng thời gian tốt hoặc xấu, ví dụ endpoint có khả dụng trong từng phút hay không.
- **SLI theo sự kiện (event-based):** đánh giá từng request, giao dịch hoặc job, ví dụ một lượt checkout có hoàn tất đúng hạn không.

SLI theo thời gian phù hợp với dịch vụ có trạng thái sẵn sàng liên tục hoặc khi không có lưu lượng người dùng. SLI theo sự kiện phản ánh tốt chất lượng từng thao tác và có thể phân biệt loại giao dịch. Với dịch vụ lưu lượng thấp, SLI theo sự kiện có thể dao động mạnh do mẫu số nhỏ; khi đó cần xem xét synthetic check, cửa sổ dài hơn hoặc một SLI theo thời gian bổ sung.

Không dùng phép đo theo thời gian để che đi sự cố chỉ ảnh hưởng một phần giao dịch. Cũng không dùng tỷ lệ request khi không có request rồi diễn giải “không có lỗi” thành khả dụng 100%. Khi không có dữ liệu hoặc không có mẫu số, trạng thái phải được biểu diễn riêng.

### Chọn nguồn dữ liệu và bảo đảm tính toàn vẹn

Nguồn dữ liệu cho SLI có thể là metric ứng dụng, sự kiện nghiệp vụ, kết quả synthetic, RUM hoặc dữ liệu đối soát. Hãy ưu tiên nguồn phản ánh đúng điểm kết thúc của hành trình. Với giao dịch quan trọng, có thể cần đối chiếu số liệu ở nhiều bước để phát hiện trường hợp API báo thành công nhưng trạng thái cuối cùng chưa được ghi nhận.

Kiểm tra các vấn đề sau:

- Sự kiện có bị mất, trùng hoặc đến muộn không?
- Đồng hồ và timestamp có nhất quán không?
- Các instance có cùng định nghĩa và cùng phát metric không?
- Nhãn phân loại có ổn định qua các phiên bản không?
- Có nhóm người dùng, vùng hoặc loại thao tác nào bị bỏ sót không?
- Dữ liệu có bị lấy mẫu khiến mẫu số không còn đại diện không?
- Pipeline telemetry có thể tự báo khi không nhận được dữ liệu không?

Nếu dữ liệu SLI không đáng tin cậy, cảnh báo burn rate cũng không đáng tin cậy. Vì vậy, chất lượng nguồn đo và tình trạng thu thập phải được quan sát như một phần của hệ thống cảnh báo.

## 4. Chọn mục tiêu SLO có căn cứ

### SLO cần phản ánh kỳ vọng và khả năng phục vụ

Một mục tiêu SLO quá thấp có thể khiến dịch vụ thường xuyên suy giảm mà không tạo tín hiệu hành động. Một mục tiêu quá cao có thể khiến đội tập trung vào độ tin cậy tốn kém hơn mức người dùng cần, hoặc liên tục tiêu thụ ngân sách mà không có kế hoạch khả thi để cải thiện.

Để chọn SLO, hãy kết hợp:

1. **Kỳ vọng người dùng:** thời gian chờ và mức gián đoạn nào còn chấp nhận được?
2. **Mức độ quan trọng của hành trình:** đăng nhập, thanh toán hay email thông báo có hậu quả khác nhau.
3. **Dữ liệu lịch sử:** chất lượng hiện tại, biến động theo giờ/ngày, sự cố đã xảy ra và xu hướng.
4. **Năng lực kỹ thuật:** kiến trúc, phụ thuộc, vùng triển khai, khả năng phục hồi và chi phí.
5. **Cam kết sản phẩm hoặc hợp đồng:** các yêu cầu đã thống nhất với khách hàng và bộ phận liên quan.
6. **Khả năng hành động:** đội có thể đo, cải thiện và chịu trách nhiệm với mục tiêu đó không?

Không chọn mục tiêu chỉ bằng cách lấy số liệu tốt nhất trong quá khứ hoặc sao chép SLO của một dịch vụ khác. Mục tiêu phải là quyết định có chủ sở hữu, được giải thích và xem xét lại khi kỳ vọng hoặc kiến trúc thay đổi.

### Chọn cửa sổ SLO

SLO thường dùng cửa sổ 7 ngày, 28 ngày hoặc 30 ngày, tùy mục tiêu quản trị và cách vận hành. Cửa sổ ngắn phản ứng nhanh với thay đổi nhưng nhạy với biến động và có thể không đủ mẫu. Cửa sổ dài ổn định hơn và phù hợp theo dõi độ tin cậy tổng thể, nhưng có thể che giấu sự cố mới nếu chỉ nhìn tỷ lệ đạt mục tiêu cuối cửa sổ.

Hai cách phổ biến:

- **Rolling window:** cửa sổ trượt liên tục, ví dụ 30 ngày gần nhất. Phù hợp cho cảnh báo và theo dõi liên tục vì mỗi ngày đều cập nhật.
- **Calendar window:** cửa sổ cố định theo tuần hoặc tháng. Hữu ích cho báo cáo và đối soát theo kỳ, nhưng ranh giới kỳ có thể làm số liệu thay đổi đột ngột.

Có thể dùng nhiều cửa sổ cho các mục đích khác nhau: cửa sổ ngắn để phát hiện tốc độ tiêu thụ ngân sách bất thường và cửa sổ dài để xác định mức độ ảnh hưởng tổng thể. Hãy ghi rõ múi giờ, thời điểm bắt đầu/kết thúc và cách xử lý dữ liệu trễ.

### SLO nên có chủ sở hữu và phạm vi rõ

Một SLO cần chỉ rõ dịch vụ, hành trình, nhóm sự kiện, SLI, mục tiêu, cửa sổ, nguồn dữ liệu, điều kiện loại trừ và chủ sở hữu. Nếu nhiều khu vực hoặc phân khúc có chất lượng khác nhau, hãy quyết định có cần SLO riêng hay một SLO tổng hợp. Tách quá nhiều SLO nhỏ sẽ làm tăng chi phí duy trì và có thể tạo cảnh báo trùng; gộp quá rộng có thể che khuất một nhóm người dùng đang chịu ảnh hưởng.

Ví dụ mô tả SLO:

> Trong mỗi cửa sổ trượt 30 ngày, ít nhất 99,9% lượt checkout hợp lệ phải được ghi nhận thành công với trạng thái đơn hàng và thanh toán nhất quán.

Định nghĩa chi tiết phải chỉ ra cách nhận diện lượt checkout hợp lệ, thế nào là trạng thái nhất quán, cách xử lý hủy giao dịch và nguồn sự kiện có thẩm quyền.

## 5. Error budget và burn rate

### Tính ngân sách lỗi

Với SLO 99,9%, error budget fraction là:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Nếu trong cửa sổ có 2.000.000 sự kiện hợp lệ, ngân sách lỗi là 2.000 sự kiện xấu. Khi đã ghi nhận 500 sự kiện xấu, 25% ngân sách đã được tiêu thụ. Nếu chất lượng tiếp tục suy giảm, đội có thể cần hành động trước khi hết ngân sách.

### Burn rate cho biết ngân sách đang bị tiêu thụ nhanh đến đâu

Burn rate so sánh tỷ lệ sự kiện xấu quan sát được với tỷ lệ sự kiện xấu tối đa mà SLO cho phép:

\[
\text{Burn rate} = \frac{\text{Observed bad-event ratio}}{1 - \text{SLO target}}
\]

Với SLO 99,9%, tỷ lệ xấu cho phép là 0,1%. Nếu tỷ lệ xấu quan sát được là 1,44%, burn rate là 14,4 lần. Nếu tốc độ đó kéo dài, ngân sách sẽ cạn nhanh hơn 14,4 lần so với tốc độ tiêu thụ đều trong toàn bộ cửa sổ SLO.

Burn rate không cho biết nguyên nhân. Nó chỉ cho biết chất lượng đang tiêu thụ ngân sách nhanh hay chậm. Dashboard, trace, log và tín hiệu phụ thuộc vẫn cần thiết để điều tra.

### Ước lượng phần ngân sách bị tiêu thụ

Với cửa sổ SLO dài (W), một khoảng quan sát dài (t) và burn rate (r), phần ngân sách bị tiêu thụ xấp xỉ:

\[
\text{Budget consumed fraction} = r \times \frac{t}{W}
\]

Ví dụ, với SLO 30 ngày, burn rate 14,4 lần kéo dài trong 1 giờ sẽ tiêu thụ xấp xỉ:

\[
14.4 \times \frac{1}{720} = 0.02 = 2\%
\]

Đây là 2% ngân sách của cả cửa sổ 30 ngày. Nếu tốc độ đó tiếp tục, ngân sách sẽ bị tiêu thụ rất nhanh; vì vậy đây thường là tín hiệu cần đội trực xem xét ngay. Tính toán giả định tỷ lệ xấu và lưu lượng đủ đại diện trong khoảng quan sát.

## 6. Chuyển SLO thành cảnh báo có thể hành động

### Không chỉ cảnh báo khi tỷ lệ SLO hiện tại thấp hơn mục tiêu

Một SLO 30 ngày có thể vẫn đạt 99,9% dù dịch vụ vừa trải qua một đợt lỗi nghiêm trọng kéo dài 20 phút. Nếu chỉ cảnh báo khi tỷ lệ tổng hợp cuối cửa sổ tụt dưới 99,9%, cảnh báo có thể đến muộn. Ngược lại, một spike ngắn có thể làm tỷ lệ trong cửa sổ nhỏ dao động mạnh dù chưa đe dọa đáng kể tới ngân sách dài hạn.

Burn rate giúp phát hiện tốc độ tiêu thụ ngân sách bất thường. Cần kết hợp cửa sổ dài để xác nhận xu hướng và cửa sổ ngắn để bảo đảm sự cố vẫn đang diễn ra.

### Cảnh báo nhiều cửa sổ và nhiều burn rate

Một mẫu thiết kế thường dùng là **multi-window, multi-burn-rate alerting**. Mỗi mức cảnh báo kiểm tra đồng thời:

- Một cửa sổ dài hơn để xác nhận ngân sách đang bị tiêu thụ đáng kể.
- Một cửa sổ ngắn hơn để xác nhận sự cố vẫn đang tiếp diễn.
- Một ngưỡng burn rate phù hợp với phần ngân sách chấp nhận mất trước khi hành động.

Ví dụ tham khảo cho SLO 30 ngày:

| Mục tiêu cảnh báo | Cửa sổ dài và ngắn | Burn rate minh họa | Phần ngân sách bị tiêu thụ nếu kéo dài trên cửa sổ dài | Phản ứng tham khảo |
|---|---|---:|---:|---|
| Fast burn | 1 giờ và 5 phút | 14,4x | Khoảng 2% | Page đội trực, kiểm tra ảnh hưởng ngay |
| Burn đáng kể | 6 giờ và 30 phút | 6x | Khoảng 5% | Page hoặc thông báo khẩn theo chính sách dịch vụ |
| Burn chậm nhưng kéo dài | 1 ngày và 2 giờ | 3x | Khoảng 10% | Tạo cảnh báo có ưu tiên cao, điều tra trong thời hạn đã định |

Các ngưỡng này là ví dụ phổ biến để minh họa cách suy ra từ phần ngân sách muốn cho phép tiêu thụ. Chúng không phải cấu hình bắt buộc. Hãy điều chỉnh theo chu kỳ SLO, lưu lượng, độ trễ phát hiện, mức độ quan trọng và năng lực phản ứng của đội. Với SLO khác 30 ngày, cần tính lại tỷ lệ cửa sổ và ngân sách tương ứng.

### Chọn cấp độ phản ứng

- **Page:** burn rate cao, sự cố đang diễn ra và có thể gây mất một phần đáng kể error budget trong thời gian ngắn. Cần người trực can thiệp ngay.
- **Ticket hoặc cảnh báo ưu tiên:** burn rate thấp hơn nhưng kéo dài, có nguy cơ làm cạn ngân sách trong kỳ. Giao chủ sở hữu và hạn xử lý rõ ràng.
- **Dashboard hoặc báo cáo:** theo dõi mức tiêu thụ bình thường, biến động theo mùa hoặc SLO đang ổn định. Không cần đánh thức người trực.

Một cảnh báo SLO nên cung cấp tên SLI/SLO, cửa sổ đo, burn rate, phần ngân sách đã tiêu thụ, mức độ ảnh hưởng, dashboard và runbook. Người nhận cần biết vì sao họ được gọi và bước đầu tiên nên làm.

## 7. Ví dụ Prometheus: đo tỷ lệ sự kiện xấu và burn rate

Giả sử ứng dụng phát counter `checkout_sli_events_total` với nhãn `outcome="good"` hoặc `outcome="bad"`. Mỗi giao dịch logic hợp lệ chỉ được ghi nhận một lần khi có kết quả cuối cùng. Ví dụ sau minh họa cách tính tỷ lệ sự kiện xấu trên cửa sổ 5 phút:

```promql
sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
/
sum(rate(checkout_sli_events_total[5m]))
```

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,001. Burn rate trên cửa sổ 5 phút có thể tính:

```promql
(
  sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
  /
  sum(rate(checkout_sli_events_total[5m]))
)
/ 0.001
```

Ví dụ rule minh họa cho fast burn, dùng cả cửa sổ 1 giờ và 5 phút:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutSLOBudgetFastBurn
        expr: |
          (
            sum(rate(checkout_sli_events_total{outcome="bad"}[1h]))
            /
            sum(rate(checkout_sli_events_total[1h]))
          ) / 0.001 > 14.4
          and
          (
            sum(rate(checkout_sli_events_total{outcome="bad"}[5m]))
            /
            sum(rate(checkout_sli_events_total[5m]))
          ) / 0.001 > 14.4
        for: 2m
        labels:
          severity: page
          service: checkout
          slo: checkout-availability
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Kiểm tra tỷ lệ giao dịch xấu, phạm vi ảnh hưởng và runbook checkout."
```

Trong ví dụ, `0.001` là error budget fraction của SLO 99,9%. Cả cửa sổ 1 giờ và 5 phút đều phải vượt ngưỡng để giảm cảnh báo do một spike rất ngắn. `for: 2m` là một lớp ổn định bổ sung; thời gian này cần được tính vào ngân sách phát hiện và không nên thêm máy móc nếu làm chậm phản ứng.

Đây là biểu thức minh họa. Trong production, cần xử lý trường hợp mẫu số bằng 0 hoặc không có dữ liệu, phân đoạn theo service/operation phù hợp và kiểm tra rằng metric chỉ đếm sự kiện hợp lệ đúng một lần. Nếu metric không có chuỗi `outcome="bad"` khi không có lỗi, truy vấn phải được thiết kế sao cho chuỗi vắng mặt không tạo ra kết quả sai. Cần có rule riêng phát hiện mất telemetry và target không còn được scrape.

## 8. Ví dụ chọn SLI và SLO cho ba loại dịch vụ

### API checkout

| Thành phần | Thiết kế |
|---|---|
| Kết quả người dùng | Đơn hàng hợp lệ được ghi nhận đúng một lần và có trạng thái nhất quán |
| SLI khả dụng | Tỷ lệ giao dịch checkout hợp lệ được ghi nhận thành công |
| SLI độ trễ | Tỷ lệ giao dịch hoàn tất trong giới hạn thời gian đã thống nhất |
| SLO minh họa | 99,9% giao dịch hợp lệ thành công trong cửa sổ trượt 30 ngày |
| Cảnh báo | Burn rate cao của SLI khả dụng hoặc độ trễ; page khi tốc độ tiêu thụ ngân sách đủ lớn |

### Pipeline đồng bộ dữ liệu

| Thành phần | Thiết kế |
|---|---|
| Kết quả người dùng | Dữ liệu nguồn được phản ánh ở đích trước thời hạn nghiệp vụ |
| SLI | Tỷ lệ lô hoặc bản ghi được đồng bộ trong giới hạn freshness |
| SLO minh họa | 99% lô dữ liệu quan trọng hoàn tất trước deadline trong 7 ngày |
| Cảnh báo | Tỷ lệ lô trễ và tuổi dữ liệu tăng; ưu tiên cảnh báo khi dữ liệu vượt thời hạn sử dụng |

### Dịch vụ thông báo

| Thành phần | Thiết kế |
|---|---|
| Kết quả người dùng | Thông báo quan trọng được chấp nhận bởi nhà cung cấp hoặc tới đích trong thời gian cam kết |
| SLI | Tỷ lệ thông báo hợp lệ được bàn giao thành công trong giới hạn thời gian |
| SLO minh họa | 99% thông báo quan trọng được bàn giao trong 5 phút trên cửa sổ 30 ngày |
| Cảnh báo | Burn rate tăng, tuổi thông báo cũ nhất vượt ngưỡng hoặc dead-letter queue tăng kéo dài |

Các mục tiêu trong bảng chỉ để minh họa cách suy nghĩ. SLO thực tế phải được xác nhận với chủ sở hữu sản phẩm và dữ liệu vận hành. Đừng áp dụng cùng một tỷ lệ cho checkout, đồng bộ dữ liệu và thông báo nếu hậu quả của việc trễ hoặc thất bại khác nhau.

## 9. Những sai lầm thường gặp

- **Dùng metric hạ tầng làm SLI duy nhất:** CPU thấp không chứng minh người dùng hoàn tất giao dịch. Hãy đo kết quả ở ranh giới dịch vụ.
- **Không định nghĩa mẫu số:** tỷ lệ lỗi có thể thay đổi chỉ vì cách đếm request hoặc retry khác nhau. Viết rõ sự kiện hợp lệ và đơn vị đo.
- **Loại trừ lỗi của dịch vụ:** bỏ timeout hoặc lỗi phụ thuộc khỏi mẫu số sẽ làm SLI đẹp giả. Chỉ loại trừ trường hợp ngoài phạm vi đã được thống nhất.
- **Dùng trung bình cho độ trễ:** giá trị trung bình che giấu đuôi phân phối. Chọn tỷ lệ hoàn tất dưới ngưỡng hoặc một phép đo phân vị được định nghĩa chính xác.
- **Đặt SLO theo số đẹp:** mục tiêu không có căn cứ lịch sử hoặc kỳ vọng người dùng sẽ khó vận hành. Gắn mục tiêu với dữ liệu và chủ sở hữu.
- **Cảnh báo khi SLO cuối kỳ vừa vi phạm:** cách này có thể phát hiện muộn. Theo dõi burn rate trên nhiều cửa sổ để phát hiện tốc độ tiêu thụ ngân sách.
- **Chỉ dùng cửa sổ ngắn:** tỷ lệ dao động mạnh khi mẫu ít. Kết hợp cửa sổ dài để xác nhận xu hướng và cửa sổ ngắn để xác nhận sự cố còn tiếp diễn.
- **Bỏ qua no-data:** không có mẫu không đồng nghĩa với không có lỗi. Theo dõi sức khỏe pipeline và trạng thái mẫu số.
- **Không gắn cảnh báo với hành động:** người trực thấy burn rate nhưng không biết xem gì. Thêm dashboard, runbook, đội sở hữu và tiêu chí chuyển cấp.

## 10. Quy trình chọn SLI, SLO và cảnh báo

Với một dịch vụ mới hoặc một SLO cần thiết kế lại, hãy thực hiện theo thứ tự:

1. Chọn hành trình quan trọng và mô tả kết quả người dùng cần nhận.
2. Định nghĩa sự kiện hợp lệ, sự kiện tốt, sự kiện xấu và các trường hợp loại trừ.
3. Chọn cách đo và nguồn dữ liệu; kiểm tra khả năng đối chiếu, độ đầy đủ và độ trễ của telemetry.
4. Xác định SLO, cửa sổ và chủ sở hữu cùng các bên liên quan.
5. Tính error budget và kiểm tra mức tiêu thụ trong dữ liệu lịch sử.
6. Chọn burn rate và các cặp cửa sổ dài/ngắn theo phần ngân sách chấp nhận mất trước khi can thiệp.
7. Phân cấp page, ticket và dashboard; gắn từng cảnh báo với người nhận và hành động.
8. Diễn tập spike ngắn, sự cố kéo dài, lưu lượng thấp, mất dữ liệu và phục hồi.
9. Rà soát false positive, sự cố bị bỏ lỡ, thời gian phát hiện và khả năng xử lý sau mỗi kỳ.

## 11. Bài tập thực hành

Chọn một dịch vụ mà bạn hiểu rõ, ví dụ đăng nhập, checkout, đồng bộ dữ liệu hoặc gửi thông báo. Tạo một bản thiết kế SLI/SLO ngắn:

1. Viết một câu mô tả kết quả quan trọng nhất đối với người dùng.
2. Định nghĩa sự kiện hợp lệ, sự kiện tốt và sự kiện xấu. Nêu rõ cách xử lý retry, timeout và dữ liệu thiếu.
3. Chọn một SLI khả dụng hoặc tính đúng đắn và một SLI độ trễ hoặc tính kịp thời. Ghi nguồn dữ liệu và mẫu số.
4. Đề xuất SLO cùng cửa sổ; giải thích bằng dữ liệu lịch sử và kỳ vọng người dùng.
5. Tính error budget fraction và ví dụ số sự kiện xấu được phép trong một cửa sổ.
6. Chọn một tình huống fast burn và một tình huống slow burn. Tính phần ngân sách bị tiêu thụ và đề xuất page hoặc ticket.
7. Viết nội dung cảnh báo có tên SLO, burn rate, cửa sổ, ảnh hưởng, đội sở hữu, dashboard và runbook.

Nhờ một người khác kiểm tra xem họ có thể tính lại SLI từ định nghĩa hay không, có biết trường hợp nào được tính là thất bại không và có hiểu vì sao cảnh báo cần được gửi ở mức đó không. Nếu hai người đưa ra kết quả khác nhau, định nghĩa SLI hoặc cửa sổ vẫn chưa đủ rõ.

## Mẫu ghi nhận SLI và SLO

Mẫu YAML dưới đây dùng để thảo luận và quản lý định nghĩa. Đây không phải schema cấu hình bắt buộc của một nền tảng giám sát cụ thể.

```yaml
service: checkout
owner_team: commerce

slo:
  name: checkout-availability
  journey: place_order
  window: rolling_30d
  target: 0.999
  sli:
    type: event_ratio
    good_event: giao dịch hợp lệ được ghi nhận đúng một lần
    bad_event: giao dịch hợp lệ thất bại hoặc có trạng thái không nhất quán
    denominator: tổng giao dịch checkout hợp lệ đã có kết quả cuối cùng
    source: checkout_sli_events_total
    exclusions:
      - yêu cầu không hợp lệ bị từ chối theo hợp đồng API
  alerting:
    fast_burn:
      burn_rate: 14.4
      long_window: 1h
      short_window: 5m
      response: page
    slow_burn:
      burn_rate: 3
      long_window: 1d
      short_window: 2h
      response: ticket_priority_high
    runbook: runbook-checkout
```

Khi đưa mẫu vào vận hành, cần xác minh nguồn metric, cách phát sự kiện và các trường hợp loại trừ với chủ sở hữu dịch vụ. Mục tiêu SLO và ngưỡng cảnh báo phải được xem xét lại khi hành trình, lưu lượng, kiến trúc hoặc kỳ vọng người dùng thay đổi.
