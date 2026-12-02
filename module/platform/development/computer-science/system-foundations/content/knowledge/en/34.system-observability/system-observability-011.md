# SLI, SLO, ngân sách lỗi và cảnh báo gắn với tác động đến người dùng

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối hoạt động của CPU, bộ nhớ, tiến trình, mạng, lưu trữ và hệ phân tán để giải thích hiệu năng, độ tin cậy và hành vi của toàn hệ thống. Khi một dịch vụ hoạt động, các chỉ số như CPU, bộ nhớ hay số lượng request giúp mô tả trạng thái bên trong. Tuy nhiên, người dùng quan tâm trước hết đến việc họ có hoàn thành được công việc hay không: trang có tải được không, giao dịch có thành công không, kết quả có đủ mới không và thời gian chờ có chấp nhận được không.

SLI, SLO và ngân sách lỗi giúp biến kỳ vọng đó thành những mục tiêu có thể đo lường và dùng để ra quyết định vận hành. Cảnh báo tốt cần phản ánh nguy cơ hoặc sự suy giảm trải nghiệm người dùng, giúp đội ngũ biết khi nào phải hành động và mức độ khẩn cấp ra sao.

## 1. Từ trạng thái kỹ thuật đến độ tin cậy cảm nhận được

Một hệ thống có thể có CPU dưới 40%, bộ nhớ còn dư và tất cả tiến trình đều đang chạy nhưng người dùng vẫn không thể thanh toán vì dịch vụ xử lý giao dịch bị lỗi. Ngược lại, CPU có thể tăng cao trong một đợt tải lớn nhưng dịch vụ vẫn đáp ứng nhanh và hoàn thành yêu cầu bình thường.

Điều này cho thấy cần phân biệt:

- **Chỉ số tài nguyên và nội bộ:** CPU, bộ nhớ, I/O đĩa, số kết nối, độ dài hàng đợi, số thread, số lần garbage collection.
- **Chỉ số dịch vụ:** tỷ lệ request thành công, độ trễ, thông lượng, tỷ lệ dữ liệu mới, khả năng hoàn thành một giao dịch.
- **Tác động đến người dùng:** không đăng nhập được, không xem được nội dung, thanh toán thất bại, dữ liệu hiển thị cũ hoặc thao tác mất quá nhiều thời gian.

Chỉ số nội bộ rất hữu ích để chẩn đoán nguyên nhân và dự báo sự cố. SLI và SLO tập trung vào chất lượng dịch vụ mà người dùng thực sự nhận được. Một hệ thống quan sát tốt kết hợp cả hai: đo tác động ở ranh giới dịch vụ, sau đó dùng telemetry nội bộ để tìm nguyên nhân.

## 2. SLI: chỉ số đo mức dịch vụ

**SLI (Service Level Indicator)** là một phép đo định lượng về một khía cạnh của chất lượng dịch vụ. SLI cần được định nghĩa sao cho có thể tính nhất quán từ dữ liệu quan sát được.

Các SLI thường gặp gồm:

- **Availability – khả dụng:** tỷ lệ yêu cầu đủ điều kiện được xử lý thành công.
- **Latency – độ trễ:** tỷ lệ yêu cầu hoàn thành trong giới hạn thời gian đã chọn, hoặc phân phối thời gian phản hồi.
- **Correctness – tính đúng đắn:** tỷ lệ kết quả đáp ứng tiêu chí đúng của nghiệp vụ.
- **Freshness – độ mới:** tỷ lệ dữ liệu được cập nhật trong khoảng thời gian cho phép.
- **Durability – độ bền dữ liệu:** tỷ lệ dữ liệu được lưu giữ và có thể khôi phục theo yêu cầu.
- **Throughput – thông lượng:** số lượng công việc hữu ích hoàn thành trong một đơn vị thời gian, khi thông lượng là một phần của trải nghiệm hoặc hợp đồng dịch vụ.

Không nên chọn một chỉ số chỉ vì hệ thống dễ thu thập nó. Ví dụ, số lượng request mỗi giây mô tả tải, nhưng không cho biết request có thành công hay người dùng có chờ quá lâu hay không.

### 2.1. Định nghĩa SLI theo sự kiện tốt và tổng sự kiện

Với nhiều dịch vụ dạng request/response, một SLI có thể được biểu diễn bằng tỷ lệ:

\[
SLI = \frac{\text{số sự kiện tốt}}{\text{tổng số sự kiện đủ điều kiện}}
\]

Ví dụ, trong một cửa sổ đo có 100.000 yêu cầu đủ điều kiện, 99.950 yêu cầu trả kết quả thành công trong giới hạn độ trễ. SLI kết hợp này là 99,95%.

Điều quan trọng là phải định nghĩa thế nào là một sự kiện tốt và sự kiện nào thuộc mẫu số. Nếu định nghĩa không rõ, hai nhóm có thể tính cùng tên SLI nhưng ra kết quả khác nhau.

Một SLI availability có thể xem request là tốt khi dịch vụ trả kết quả thành công theo tiêu chí nghiệp vụ. Một SLI latency có thể xem request là tốt khi nó hoàn tất trong 300 ms. Một SLI “request thành công và nhanh” chỉ tính tốt khi cả hai điều kiện đều đúng. Tách availability và latency thành hai SLI riêng thường giúp biết chất lượng đang suy giảm theo hướng nào.

### 2.2. Xác định ranh giới và mẫu số

Để xây dựng SLI có ý nghĩa, cần trả lời:

- Đo tại đâu: client, API gateway, load balancer hay ứng dụng?
- Đơn vị đo là request, giao dịch nghiệp vụ, phiên người dùng hay khoảng thời gian?
- Request nào được xem là đủ điều kiện?
- Timeout, lỗi nội bộ, lỗi phụ thuộc và lỗi do client được phân loại thế nào?
- Request bị retry được tính một lần theo giao dịch hay nhiều lần theo từng lần thử?
- Khi telemetry bị mất, hệ thống đánh giá dữ liệu đó như thế nào?

Ví dụ, một API có thể nhận request, gọi ba dịch vụ phụ thuộc rồi tổng hợp kết quả. Nếu chỉ đo ở một dịch vụ phụ thuộc, SLI không phản ánh đầy đủ việc người dùng có nhận được kết quả cuối cùng hay không. Đo ở ranh giới API hoặc giao dịch đầu cuối thường sát trải nghiệm hơn.

Việc loại trừ lỗi do client cần thận trọng. Một request sai định dạng có thể là lỗi của người dùng, nhưng nếu ứng dụng trả thông báo không thể hiểu hoặc từ chối cả request hợp lệ thì vẫn có tác động. Phạm vi loại trừ phải được ghi rõ theo hành vi dịch vụ và nghiệp vụ, không thay đổi tùy tiện để làm đẹp số liệu.

### 2.3. SLI độ trễ: đừng chỉ nhìn trung bình

Độ trễ thường có phân phối lệch: phần lớn request nhanh nhưng một nhóm nhỏ rất chậm. Giá trị trung bình có thể che khuất nhóm người dùng đang gặp vấn đề.

Các percentile thường dùng:

- **p50:** một nửa số request có độ trễ không vượt quá giá trị này.
- **p95:** 95% request có độ trễ không vượt quá giá trị này.
- **p99:** 99% request có độ trễ không vượt quá giá trị này.

Ví dụ, p50 là 80 ms nhưng p99 là 2,5 giây. Người dùng thông thường có thể thấy dịch vụ nhanh, trong khi một nhóm đáng kể vẫn gặp độ trễ cao.

Có hai cách diễn đạt SLI latency:

1. Theo percentile, chẳng hạn p99 dưới 500 ms trong cửa sổ đo.
2. Theo tỷ lệ sự kiện tốt, chẳng hạn 99% request hoàn tất trong 300 ms.

Cách thứ hai thuận tiện để tính ngân sách lỗi theo số sự kiện. Percentile vẫn rất hữu ích để chẩn đoán và hiểu hình dạng phân phối. Khi định nghĩa mục tiêu, cần nói rõ cửa sổ đo, tập request và cách xử lý timeout.

### 2.4. SLI theo loại dịch vụ

Một ứng dụng không nhất thiết chỉ có một SLI. Ví dụ:

| Loại dịch vụ | SLI có thể phù hợp | Tác động người dùng cần đo |
| --- | --- | --- |
| API giao dịch | Tỷ lệ giao dịch thành công, độ trễ p95/p99 | Người dùng hoàn thành hoặc không hoàn thành thao tác |
| Website | Tỷ lệ tải trang thành công, thời gian hiển thị nội dung chính | Trang có dùng được và có phản hồi đủ nhanh |
| Hệ thống tìm kiếm | Tỷ lệ truy vấn có kết quả hợp lệ, độ trễ | Người dùng có tìm được thông tin cần thiết |
| Pipeline dữ liệu | Độ mới dữ liệu, tỷ lệ bản ghi xử lý đúng | Dashboard hoặc báo cáo có dữ liệu mới và chính xác |
| Kho lưu trữ | Tỷ lệ đọc/ghi thành công, khả năng khôi phục | Người dùng lưu và lấy lại dữ liệu được |
| Hệ thống thông báo | Tỷ lệ thông báo giao tới đích trong thời hạn | Người nhận nhận được thông báo đúng lúc |

Chọn một số SLI trọng yếu cho mỗi hành trình người dùng. Quá nhiều chỉ số có thể làm đội ngũ mất tập trung và tạo ra nhiều cảnh báo mà không giúp quyết định tốt hơn.

## 3. SLO: mục tiêu mức dịch vụ

**SLO (Service Level Objective)** là mục tiêu được đặt cho một SLI trong một khoảng thời gian xác định. Ví dụ:

- 99,9% request đủ điều kiện thành công trong 30 ngày.
- 99% request hoàn tất trong 300 ms trong 28 ngày.
- 99,5% bản ghi được xử lý trong vòng 5 phút kể từ khi nhận.

SLO biến khái niệm “dịch vụ phải ổn định” thành một cam kết nội bộ có thể đo lường. Nó giúp đội ngũ thảo luận về mức độ tin cậy cần đạt, đầu tư vận hành và đánh đổi với tốc độ phát triển.

### 3.1. SLO khác SLA như thế nào?

Ba khái niệm thường được đặt cạnh nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| SLI | Giá trị đo thực tế | 99,92% request thành công trong 30 ngày |
| SLO | Mục tiêu nội bộ cho SLI | Mục tiêu ít nhất 99,9% request thành công |
| SLA | Thỏa thuận dịch vụ với khách hàng, thường có điều khoản và hệ quả | Nếu mức dịch vụ thấp hơn ngưỡng thỏa thuận, khách hàng có thể được bồi hoàn theo điều kiện hợp đồng |

SLO thường được đặt chặt hơn hoặc có khoảng đệm so với SLA để đội ngũ có thời gian phát hiện và xử lý trước khi vi phạm cam kết bên ngoài. Đây là lựa chọn quản trị, không phải một quy tắc bắt buộc cho mọi hợp đồng.

### 3.2. Chọn mục tiêu có căn cứ

SLO quá thấp có thể khiến người dùng thường xuyên gặp lỗi. SLO quá cao có thể làm chi phí vận hành tăng mạnh, hạn chế phát hành và buộc đội ngũ tối ưu những trường hợp hiếm với lợi ích không tương xứng.

Khi chọn mục tiêu, cân nhắc:

- Tác động của sự cố tới người dùng và nghiệp vụ.
- Kỳ vọng đã công bố hoặc cam kết với khách hàng.
- Mức độ quan trọng của chức năng.
- Khả năng kỹ thuật và chi phí để đạt mục tiêu.
- Dữ liệu lịch sử về lỗi, độ trễ và nhu cầu.
- Khả năng phụ thuộc vào dịch vụ bên ngoài.
- Mức độ tin cậy cần thiết so với tốc độ phát triển tính năng.

Không nên đặt SLO chỉ bằng cách lấy số liệu tốt nhất trong tháng trước. SLO là lựa chọn về chất lượng cần duy trì trong tương lai; dữ liệu lịch sử chỉ là một trong những đầu vào.

### 3.3. Cửa sổ đo và cách tổng hợp

SLO thường được đánh giá trên một cửa sổ thời gian (compliance window), chẳng hạn 7, 28 hoặc 30 ngày. Có thể dùng cửa sổ trượt để mục tiêu phản ánh chất lượng gần đây thay vì chỉ tổng kết theo tháng lịch.

Cần xác định rõ:

- Cửa sổ bắt đầu và kết thúc như thế nào.
- SLI được tính liên tục hay theo từng sự kiện.
- Mẫu số có bao gồm thời gian không có traffic không.
- Hệ thống xử lý khoảng thời gian thiếu telemetry ra sao.
- SLO được tính riêng theo vùng, tenant hoặc loại request hay gộp toàn dịch vụ.

Với SLI theo request, cửa sổ ít traffic có thể khiến một vài lỗi làm tỷ lệ thay đổi mạnh. Với SLI theo thời gian, mỗi phút có thể có trọng số như nhau dù số người dùng trong phút đó rất khác nhau. Đơn vị đo cần phù hợp với điều người dùng cảm nhận.

## 4. Ngân sách lỗi (Error Budget)

**Ngân sách lỗi** là lượng lỗi được phép xảy ra trong một cửa sổ SLO mà vẫn đạt mục tiêu. Nếu SLO là 99,9% thì phần còn lại 0,1% là ngân sách lỗi.

\[
Error\ Budget = 1 - SLO
\]

Ngân sách có thể biểu diễn thành tỷ lệ, số request lỗi hoặc thời gian gián đoạn, tùy cách định nghĩa SLI.

### 4.1. Ví dụ tính ngân sách lỗi theo request

Giả sử API có SLO availability 99,9% trên 30 ngày. Trong cửa sổ đó có 2.000.000 request đủ điều kiện.

- Tỷ lệ lỗi cho phép: \(1 - 0,999 = 0,001 = 0,1\%\).
- Ngân sách lỗi: \(2.000.000 \times 0,001 = 2.000\) request lỗi.
- Nếu thực tế có 1.200 request lỗi, đã dùng 60% ngân sách.

Cách tính này chỉ đúng khi mẫu số và tiêu chí request lỗi đã được định nghĩa nhất quán. Nếu request retry được tính nhiều lần, kết quả có thể khác so với việc tính theo giao dịch người dùng.

### 4.2. Ví dụ tính ngân sách theo thời gian

Với SLO availability 99,9% đo theo thời gian trên cửa sổ 30 ngày:

- 30 ngày có \(30 \times 24 \times 60 = 43.200\) phút.
- Tỷ lệ thời gian không đạt cho phép là 0,1%.
- Ngân sách thời gian là \(43.200 \times 0,001 = 43,2\) phút.

Con số 43,2 phút không phải luôn là “thời gian downtime được phép” của mọi SLO. Nó chỉ áp dụng khi SLI được định nghĩa theo thời gian và mỗi đơn vị thời gian có trọng số như nhau. Với dịch vụ có traffic thay đổi lớn, SLI theo request có thể phản ánh tác động chính xác hơn.

### 4.3. Ngân sách lỗi là công cụ ra quyết định

Ngân sách lỗi giúp đội ngũ cân bằng độ tin cậy với tốc độ phát triển. Nếu ngân sách còn dồi dào, nhóm có thể tiếp tục phát hành tính năng theo quy trình kiểm soát rủi ro. Nếu ngân sách đang cạn nhanh, nhóm có thể ưu tiên sửa lỗi, tăng khả năng phục hồi hoặc giảm rủi ro của các thay đổi.

Một chính sách có thể quy định:

| Trạng thái ngân sách | Hành động quản trị có thể áp dụng |
| --- | --- |
| Còn nhiều và tốc độ tiêu hao bình thường | Tiếp tục phát hành theo quy trình chuẩn |
| Tiêu hao nhanh hoặc đã dùng phần lớn ngân sách | Tăng theo dõi, xem xét rollback, giảm kích thước thay đổi |
| Hết ngân sách trước khi kết thúc cửa sổ | Tạm dừng thay đổi rủi ro cao, ưu tiên công việc độ tin cậy |
| Có sự cố nghiêm trọng đang ảnh hưởng người dùng | Ứng phó sự cố theo mức độ tác động, không chờ tổng kết ngân sách |

Ngân sách lỗi không phải mục tiêu để “tiêu cho hết”. Nó cũng không phải lý do để bỏ qua sự cố nhỏ nhưng có ảnh hưởng lớn tới một nhóm người dùng cụ thể. Đội ngũ cần kết hợp số đo tổng thể với phân đoạn theo khu vực, tenant, nền tảng hoặc hành trình nghiệp vụ.

### 4.4. Điều gì xảy ra khi ngân sách cạn?

Khi ngân sách lỗi đã cạn, một chính sách quản trị thường yêu cầu giảm rủi ro thay đổi cho tới khi chất lượng được cải thiện hoặc cửa sổ đo trượt khiến ngân sách mới được tích lũy. Hành động có thể gồm:

- Tạm hoãn phát hành tính năng rủi ro cao.
- Tập trung xử lý nguyên nhân gây lỗi lặp lại.
- Bổ sung kiểm thử tải, kiểm thử lỗi và khả năng rollback.
- Giảm phạm vi triển khai hoặc dùng canary release.
- Cải thiện dự phòng, timeout, retry và giới hạn tài nguyên.
- Rà soát phụ thuộc bên ngoài và điểm lỗi đơn.

Việc tạm dừng phát hành nên có phạm vi và ngoại lệ rõ ràng. Bản vá bảo mật hoặc thay đổi cần thiết để khôi phục dịch vụ có thể vẫn phải triển khai theo quy trình khẩn cấp có kiểm soát.

## 5. Tốc độ tiêu hao ngân sách lỗi (Error Budget Burn Rate)

Chỉ biết đã dùng bao nhiêu ngân sách chưa đủ để phát hiện sự cố kịp thời. Một dịch vụ có thể tiêu hao một nửa ngân sách trong vài phút, hoặc dùng một phần nhỏ trong nhiều ngày. **Burn rate** biểu diễn tốc độ lỗi thực tế so với tốc độ lỗi được phép theo SLO.

\[
Burn\ Rate = \frac{\text{tỷ lệ lỗi thực tế}}{\text{tỷ lệ lỗi cho phép theo SLO}}
\]

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát trong một khoảng ngắn là 1%, burn rate là \(1\% / 0,1\% = 10\). Nghĩa là ngân sách đang bị tiêu hao nhanh gấp 10 lần tốc độ trung bình được phép.

### 5.1. Ví dụ về tốc độ tiêu hao

Giả sử SLO 30 ngày là 99,9%, ngân sách lỗi bằng 0,1%. Trong 1 giờ gần nhất, tỷ lệ lỗi thực tế là 0,5%.

\[
Burn\ Rate = \frac{0,5\%}{0,1\%} = 5
\]

Nếu tốc độ này duy trì liên tục, hệ thống sẽ tiêu hao ngân sách nhanh hơn 5 lần so với tốc độ trung bình cho phép. Đội ngũ cần xác định sự cố có đang ảnh hưởng rộng tới người dùng hay chỉ là một đợt ngắn ở một phân đoạn.

Burn rate là một tỷ số, không phải số phút downtime. Nó có ý nghĩa khi cửa sổ đo, mẫu số và tỷ lệ lỗi cho phép được xác định rõ.

### 5.2. Cảnh báo nhiều cửa sổ thời gian

Một cửa sổ rất ngắn phát hiện sự cố nhanh nhưng dễ nhiễu bởi một vài request lỗi. Một cửa sổ dài ổn định hơn nhưng có thể phát hiện muộn. Vì vậy, cảnh báo burn rate thường kết hợp cửa sổ ngắn và dài.

Ví dụ về ý tưởng:

- Cửa sổ ngắn cho biết lỗi đang tăng mạnh ngay lúc này.
- Cửa sổ dài xác nhận mức tiêu hao đủ lớn để đáng đánh thức người trực.
- Cảnh báo chỉ kích hoạt khi cả hai điều kiện phù hợp cùng đúng, giúp tránh page vì một đỉnh lỗi thoáng qua.

Ngưỡng và độ dài cửa sổ cần được chọn theo SLO, lưu lượng, độ trễ phát hiện mong muốn và khả năng phản ứng. Không nên sao chép một bộ ngưỡng từ dịch vụ khác mà không kiểm tra tác động.

## 6. Cảnh báo gắn với tác động đến người dùng

Một cảnh báo tốt trả lời được ba câu hỏi:

1. Người dùng hoặc nghiệp vụ nào đang bị ảnh hưởng?
2. Mức độ và tốc độ suy giảm nghiêm trọng đến đâu?
3. Người nhận cảnh báo cần làm gì tiếp theo?

Cảnh báo dựa trên triệu chứng (symptom-based alerting) tập trung vào kết quả mà người dùng nhận được, chẳng hạn tỷ lệ giao dịch thành công giảm mạnh hoặc độ trễ vượt SLO. Cảnh báo dựa trên nguyên nhân (cause-based alerting) theo dõi CPU, bộ nhớ, disk queue, số thread hoặc một dịch vụ phụ thuộc. Cả hai đều có ích, nhưng cảnh báo triệu chứng thường phù hợp hơn để quyết định mức độ sự cố và đánh thức người trực.

### 6.1. Cảnh báo theo SLO và burn rate

Một số tình huống cảnh báo:

- Tỷ lệ request lỗi tăng cao và burn rate vượt ngưỡng trong nhiều cửa sổ.
- Tỷ lệ request hoàn tất trong giới hạn latency giảm dưới mục tiêu.
- Dữ liệu quá cũ so với SLO freshness.
- Một giao dịch quan trọng không thể hoàn tất ở nhiều khu vực.
- SLO bị vi phạm liên tục hoặc ngân sách lỗi đã cạn.

Cảnh báo cần có nhãn cho dịch vụ, môi trường, khu vực, hành trình và SLO liên quan. Nội dung cần nêu giá trị hiện tại, ngưỡng, cửa sổ đo, xu hướng và liên kết tới dashboard hoặc hướng dẫn xử lý.

### 6.2. Khi nào nên page, khi nào nên tạo ticket?

Không phải mọi cảnh báo đều cần đánh thức người trực ngay lập tức.

| Loại thông báo | Điều kiện phù hợp | Cách phản ứng |
| --- | --- | --- |
| Page – khẩn cấp | Tác động lớn, đang diễn ra, cần con người hành động ngay | Đánh thức người trực và bắt đầu quy trình incident |
| Ticket – cần xử lý | Có xu hướng suy giảm hoặc rủi ro, nhưng chưa cần phản ứng tức thời | Tạo công việc cho nhóm phụ trách trong giờ làm việc |
| Dashboard – theo dõi | Chỉ số có giá trị chẩn đoán hoặc vận hành nhưng chưa cần hành động | Theo dõi trong dashboard và phân tích định kỳ |
| Thông báo thông tin | Sự kiện vận hành đã dự kiến hoặc trạng thái thay đổi không gây tác động | Ghi nhận hoặc gửi thông báo theo nhu cầu |

Một cảnh báo page nên có người nhận rõ ràng, hành động khả thi và mức độ khẩn cấp. Nếu cảnh báo thường xuyên phát ra nhưng không ai cần làm gì, nó sẽ tạo alert fatigue và làm giảm khả năng nhận ra cảnh báo thật sự quan trọng.

### 6.3. Cảnh báo tài nguyên cần gắn với triệu chứng

CPU 90% không nhất thiết có nghĩa người dùng đang gặp lỗi. Nếu hệ thống vẫn hoàn thành request trong SLO và có headroom phù hợp, đây có thể là tín hiệu cần theo dõi hoặc tối ưu, chưa chắc cần page.

Ngược lại, độ trễ tăng và request timeout có thể là triệu chứng rõ ràng. Khi đó, CPU cao, hàng đợi tăng hoặc pool kết nối cạn là dữ liệu giúp tìm nguyên nhân.

Có thể dùng cảnh báo tài nguyên để phát hiện rủi ro sắp xảy ra, nhưng nên liên kết nó với:

- Sự thay đổi trong latency, error rate hoặc throughput.
- Mức độ bão hòa kéo dài và xu hướng tăng.
- Khả năng mất headroom trước khi tải dự kiến tiếp theo xuất hiện.
- Phạm vi thành phần và dịch vụ bị ảnh hưởng.
- Hành động vận hành cụ thể, chẳng hạn mở rộng năng lực hoặc điều tiết tải.

## 7. Thiết kế cảnh báo có thể hành động

Một cảnh báo cần được thiết kế như một tín hiệu vận hành có chủ đích. Nội dung nên bao gồm:

- **Tên cảnh báo:** ngắn, mô tả triệu chứng.
- **Dịch vụ và môi trường:** biết rõ production, staging hay khu vực nào.
- **SLI/SLO liên quan:** mục tiêu nào đang bị đe dọa.
- **Giá trị và cửa sổ đo:** tỷ lệ lỗi, độ trễ, burn rate hoặc mức tiêu hao ngân sách.
- **Phạm vi ảnh hưởng:** tất cả người dùng hay chỉ một tenant, vùng hoặc loại request.
- **Mức độ:** page, ticket hoặc thông tin.
- **Hành động đầu tiên:** kiểm tra dashboard, rollback, giảm tải hoặc chuyển sang runbook.
- **Liên kết hỗ trợ:** dashboard, trace, log truy vấn và hướng dẫn xử lý.

Ví dụ một thông báo tốt:

~~~text
ALERT: checkout-api SLO burn rate cao
Môi trường: production / region-a
SLI: tỷ lệ giao dịch checkout thành công
SLO: 99,9% trong 30 ngày
Burn rate: 8x trong cửa sổ ngắn và dài
Tác động: tỷ lệ checkout thất bại tăng ở nhiều nhóm người dùng
Hành động đầu tiên: kiểm tra phiên bản vừa triển khai và dependency payment
Dashboard: [liên kết dashboard]
Runbook: [liên kết hướng dẫn xử lý]
~~~

Thông báo trên giúp người trực hiểu vì sao cần hành động và nơi bắt đầu điều tra. Liên kết trong ví dụ là chỗ điền tài nguyên nội bộ của tổ chức, không phải URL thực.

### 7.1. Tránh cảnh báo trùng lặp và nhiễu

Nếu cùng một sự cố làm nhiều metric vượt ngưỡng, hệ thống có thể tạo hàng chục cảnh báo cho cùng một nguyên nhân. Nên nhóm cảnh báo theo dịch vụ, khu vực, SLO hoặc incident; dùng suppression có kiểm soát cho cảnh báo phụ thuộc; và giữ lại tín hiệu gốc cần thiết để chẩn đoán.

Không nên xóa cảnh báo chỉ vì chúng gây phiền. Hãy xem lại:

- Cảnh báo có phản ánh tác động thật hay chỉ là nhiễu?
- Ngưỡng và cửa sổ có phù hợp với đặc tính tải?
- Cảnh báo có thể được gộp với một triệu chứng cấp cao hơn không?
- Người nhận có quyền và khả năng xử lý không?
- Có runbook hoặc bước điều tra đầu tiên không?
- Cảnh báo có kích hoạt quá thường xuyên trong tình trạng bình thường không?

Mục tiêu là giảm cảnh báo không hành động được, đồng thời giữ độ nhạy với sự cố ảnh hưởng tới người dùng.

## 8. Thu thập dữ liệu để tính SLI và vận hành SLO

SLI cần dữ liệu đáng tin cậy và nhất quán. Các nguồn telemetry thường gồm:

- **Metrics:** bộ đếm request, số request lỗi, histogram độ trễ, số giao dịch thành công, độ mới dữ liệu.
- **Logs:** chi tiết sự kiện, mã lỗi, ngữ cảnh nghiệp vụ và nguyên nhân ở từng thành phần.
- **Traces:** đường đi của một request qua nhiều dịch vụ, thời gian tại từng span và điểm phụ thuộc chậm.
- **Synthetic monitoring:** các phép thử chủ động mô phỏng hành trình người dùng từ bên ngoài hoặc từ các khu vực khác nhau.
- **Real User Monitoring (RUM):** dữ liệu đo từ trải nghiệm thực của trình duyệt hoặc ứng dụng người dùng.

Metrics thường phù hợp để tính SLI tổng hợp và cảnh báo. Logs và traces giúp giải thích nguyên nhân. Synthetic monitoring phát hiện sự cố ngay cả khi không có người dùng đang gửi request; RUM phản ánh sự khác biệt về thiết bị, mạng và vị trí thực tế.

### 8.1. Chọn điểm đo phù hợp

Đo tại máy chủ có thể cho biết ứng dụng xử lý request nhanh, nhưng chưa chắc người dùng nhìn thấy trang nhanh. Trình duyệt còn phải tải tài nguyên, thực thi JavaScript, kết nối tới CDN và hiển thị nội dung.

Với API, đo ở gateway hoặc server có thể đủ nếu ranh giới đó gần với kết quả người dùng nhận được. Với một hành trình nhiều bước, có thể cần đo từ client hoặc tạo SLI nghiệp vụ cho toàn bộ giao dịch.

Không nên cộng trực tiếp độ trễ của mọi span trong trace vì các span có thể chạy song song hoặc lồng nhau. Độ trễ đầu cuối là khoảng thời gian từ lúc bắt đầu đến khi hoàn thành ở ranh giới được chọn; trace giúp phân rã khoảng thời gian đó để chẩn đoán.

### 8.2. Kiểm soát chất lượng dữ liệu đo

Một SLI có thể sai nếu metric bị mất, đếm trùng hoặc không thống nhất giữa các phiên bản ứng dụng. Cần kiểm tra:

- Các instance có cùng cách gắn nhãn và định nghĩa lỗi không.
- Bộ đếm có reset khi tiến trình khởi động lại không.
- Histogram có cùng bucket hoặc quy tắc tổng hợp không.
- Retry có làm tăng số request và làm sai mẫu số không.
- Telemetry có bị lấy mẫu hoặc mất khi tải cao không.
- Đồng hồ giữa các máy có đủ đồng bộ cho phép đo cần thiết không.
- Các khoảng thời gian không có dữ liệu có được phân biệt với thời gian không có lỗi không.

Thiếu telemetry không nên tự động được hiểu là dịch vụ hoàn toàn khỏe mạnh. Với SLI quan trọng, có thể kết hợp dữ liệu từ nhiều điểm đo hoặc dùng synthetic check độc lập để phát hiện khoảng trống quan sát.

## 9. Ví dụ tổng hợp: SLO cho API thanh toán

Một hệ thống thương mại điện tử có API thanh toán. Người dùng quan tâm đến việc giao dịch được hoàn tất đúng và đủ nhanh. Nhóm vận hành định nghĩa hai SLI chính:

- **Availability:** tỷ lệ giao dịch đủ điều kiện nhận được phản hồi nghiệp vụ hợp lệ trong thời hạn quy định. Kết quả chấp thuận hoặc từ chối hợp lệ đều cho thấy dịch vụ đã xử lý request; timeout, lỗi máy chủ hoặc phản hồi không hợp lệ được tính là không tốt.
- **Latency:** tỷ lệ giao dịch đủ điều kiện nhận được phản hồi cuối cùng trong không quá 2 giây.

Nhóm đặt SLO trong 30 ngày:

| SLI | SLO | Tiêu chí sự kiện tốt |
| --- | ---: | --- |
| Availability | 99,9% | Giao dịch đủ điều kiện nhận phản hồi nghiệp vụ hợp lệ trong thời hạn quy định |
| Latency | 99% | Giao dịch đủ điều kiện nhận phản hồi cuối cùng trong không quá 2 giây |

Khi có 500.000 giao dịch đủ điều kiện trong cửa sổ, ngân sách lỗi availability là:

\[
500.000 \times (1 - 0,999) = 500
\]

Nếu có 350 giao dịch lỗi, nhóm đã dùng 70% ngân sách availability. Nếu tỷ lệ lỗi tăng nhanh trong 10 phút gần nhất và tiếp tục cao trong cửa sổ dài hơn, cảnh báo burn rate có thể kích hoạt page.

Khi nhận cảnh báo, người trực kiểm tra:

1. Tác động có xảy ra ở mọi khu vực hay chỉ một khu vực?
2. Lỗi bắt đầu sau lần triển khai nào?
3. Trace cho thấy thời gian chờ nằm ở API thanh toán hay dịch vụ payment provider?
4. Có retry làm tăng tải hoặc tạo giao dịch trùng không?
5. Rollback, chuyển traffic hoặc điều tiết tải có giảm tác động không?

Nếu lỗi xuất phát từ một nhà cung cấp thanh toán bên ngoài, nhóm vẫn cần đo tác động người dùng tại API của mình. Chỉ số “provider đang chậm” giúp giải thích nguyên nhân, nhưng SLI checkout mới cho biết người dùng có hoàn tất được giao dịch hay không.

Khi ngân sách lỗi bị tiêu hao nhanh, nhóm có thể hoãn phát hành tính năng không khẩn cấp và ưu tiên cải thiện timeout, circuit breaker, retry có giới hạn, xử lý idempotency hoặc phương án nhà cung cấp dự phòng. Quyết định cần dựa trên nguyên nhân và tác động thực tế, không chỉ dựa trên một con số ngân sách.

## 10. Quy trình xây dựng SLI, SLO và cảnh báo

Một quy trình thực tế có thể đi theo các bước:

1. **Xác định hành trình quan trọng:** chọn thao tác mà người dùng cần hoàn thành, chẳng hạn đăng nhập, tìm kiếm hoặc thanh toán.
2. **Chọn SLI:** đo thành công, độ trễ, tính đúng hoặc độ mới ở ranh giới phù hợp.
3. **Định nghĩa sự kiện:** xác định mẫu số, điều kiện tốt, điều kiện lỗi, timeout, retry và ngoại lệ.
4. **Chọn SLO:** đặt mục tiêu và cửa sổ đo dựa trên kỳ vọng người dùng, mức độ quan trọng và dữ liệu thực tế.
5. **Tính ngân sách lỗi:** chuyển phần sai lệch cho phép thành số request, giao dịch hoặc thời gian tùy SLI.
6. **Thiết kế cảnh báo:** dùng burn rate và các triệu chứng tác động người dùng để xác định page, ticket hoặc dashboard.
7. **Liên kết điều tra:** kết nối cảnh báo với metrics, logs, traces, dashboard và runbook.
8. **Rà soát định kỳ:** xem lại SLI, SLO, ngân sách đã dùng, cảnh báo giả và các sự cố thực tế.
9. **Cập nhật chính sách phát hành:** dùng trạng thái ngân sách để cân bằng thay đổi sản phẩm với công việc độ tin cậy.

SLO nên được xem là một thỏa thuận vận hành sống. Khi sản phẩm thay đổi, lượng người dùng tăng hoặc hành trình mới trở nên quan trọng, nhóm cần đánh giá lại cách đo và mục tiêu. Không nên âm thầm đổi định nghĩa SLI sau khi số liệu xấu đi; thay đổi cần có lý do, phiên bản và thời điểm áp dụng rõ ràng.

## 11. Những điểm cần ghi nhớ

SLI là phép đo chất lượng dịch vụ, SLO là mục tiêu đặt cho phép đo đó trong một cửa sổ thời gian, còn SLA là thỏa thuận dịch vụ với khách hàng và có thể kèm hệ quả hợp đồng. Ngân sách lỗi là phần chất lượng còn được phép suy giảm theo SLO; burn rate cho biết ngân sách đang bị tiêu hao nhanh đến mức nào.

Cảnh báo có ích cần gắn với triệu chứng và tác động người dùng, có mức độ phù hợp, người nhận rõ ràng và hành động khả thi. Chỉ số CPU, bộ nhớ hay hàng đợi vẫn quan trọng để chẩn đoán, nhưng không nên tự động được xem là sự cố người dùng nếu dịch vụ vẫn đáp ứng mục tiêu. Khi kết hợp SLI/SLO, ngân sách lỗi, telemetry và quy trình ứng phó, đội ngũ có cơ sở rõ ràng để cân bằng độ tin cậy với tốc độ phát triển.

### Câu hỏi tự kiểm tra

1. SLI khác SLO và SLA ở điểm nào?
2. Vì sao cần định nghĩa rõ sự kiện tốt và mẫu số khi tính SLI?
3. Một SLI latency theo tỷ lệ request dưới ngưỡng khác p99 như thế nào?
4. Với SLO availability 99,9%, ngân sách lỗi là bao nhiêu phần trăm?
5. Vì sao ngân sách lỗi theo request có thể khác với ngân sách tính theo thời gian?
6. Burn rate bằng 5 có ý nghĩa gì khi tỷ lệ lỗi cho phép là 0,1%?
7. Vì sao cảnh báo dựa trên tác động người dùng thường phù hợp hơn việc page chỉ vì CPU cao?
8. Khi nào nên page, tạo ticket hoặc chỉ theo dõi dashboard?
9. Vì sao thiếu telemetry không nên tự động được hiểu là không có lỗi?
