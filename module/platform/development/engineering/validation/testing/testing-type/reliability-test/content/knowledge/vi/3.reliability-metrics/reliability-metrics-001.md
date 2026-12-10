# SLI, SLO và phạm vi cam kết dịch vụ

Kiểm thử độ tin cậy cần trả lời được hai câu hỏi: dịch vụ đang hoạt động tốt đến mức nào, và mức chất lượng nào phải được duy trì để người dùng hoàn thành công việc? SLI, SLO và SLA tạo thành một cách diễn đạt có thể đo lường cho những câu hỏi đó. SLI mô tả điều đang được đo, SLO đặt mục tiêu cho kết quả đo, còn SLA thể hiện cam kết dịch vụ với khách hàng hoặc đối tác.

Ba khái niệm này chỉ hữu ích khi phạm vi đo được xác định rõ. Một API có thể trả lời nhanh nhưng nghiệp vụ vẫn thất bại vì phụ thuộc phía sau không hoạt động. Một dịch vụ có thể đạt tỷ lệ thành công trung bình nhưng thường xuyên chậm ở một nhóm người dùng hoặc một khu vực. Vì vậy, cần chọn chỉ số ở ranh giới phù hợp, định nghĩa chính xác sự kiện tốt và sự kiện lỗi, xác định cửa sổ đo, rồi mới đặt mục tiêu.

Trong module kiểm thử độ tin cậy, SLI/SLO là cơ sở để thiết kế tải thử, fault injection, kiểm tra failover và đánh giá phục hồi. Chúng giúp chuyển nhận xét mơ hồ như “hệ thống phải ổn định” thành tiêu chí có thể quan sát, tính toán và đối chiếu bằng chứng.

## 1. Phân biệt SLI, SLO và SLA

| Khái niệm | Câu hỏi cần trả lời | Nội dung |
|---|---|---|
| SLI (Service Level Indicator) | Đang đo điều gì và đo như thế nào? | Một chỉ số định lượng phản ánh chất lượng dịch vụ hoặc trải nghiệm người dùng |
| SLO (Service Level Objective) | Mức nào được xem là đạt? | Mục tiêu định lượng áp dụng cho một SLI trong phạm vi và cửa sổ thời gian xác định |
| SLA (Service Level Agreement) | Nhà cung cấp cam kết điều gì với khách hàng? | Thỏa thuận dịch vụ có điều kiện, trách nhiệm và cách xử lý khi không đạt cam kết |

Ví dụ với chức năng tìm kiếm:

- SLI: tỷ lệ truy vấn tìm kiếm hợp lệ trả về kết quả đúng trong thời gian không quá 500 ms.
- SLO: ít nhất 99,5% truy vấn hợp lệ đáp ứng điều kiện đó trong mỗi cửa sổ 30 ngày.
- SLA: điều khoản hợp đồng cam kết mức dịch vụ trong tháng và quy định khoản tín dụng dịch vụ nếu nhà cung cấp không đáp ứng.

SLI là phép đo, không phải mục tiêu. SLO là mục tiêu nội bộ hoặc mục tiêu vận hành đã thống nhất, không tự động trở thành điều khoản hợp đồng. SLA là cam kết có phạm vi và hệ quả đã thỏa thuận; nó có thể tham chiếu SLO nhưng không nhất thiết dùng cùng ngưỡng, cách tính hoặc cửa sổ đo.

Không nên viết “SLA 99,9%” rồi bỏ qua định nghĩa phép đo. Cần biết 99,9% được tính trên yêu cầu nào, ở khu vực nào, trong thời gian nào, với điều kiện loại trừ nào và dữ liệu từ nguồn nào. Nếu không, hai bên có thể hiểu khác nhau về cùng một con số.

## 2. Chọn SLI gắn với kết quả người dùng

Một SLI tốt phản ánh thuộc tính mà người dùng hoặc hệ thống gọi thực sự quan tâm. Chỉ số ở cấp hạ tầng như CPU, bộ nhớ hay số tiến trình đang chạy rất hữu ích để chẩn đoán, nhưng thường không phải thước đo trực tiếp cho chất lượng dịch vụ. CPU thấp không chứng minh người dùng có thể hoàn tất giao dịch; CPU cao cũng không nhất thiết có nghĩa dịch vụ đã vi phạm mục tiêu.

Hãy bắt đầu từ kết quả nghiệp vụ, sau đó tìm tín hiệu kỹ thuật có quan hệ rõ ràng với kết quả đó. Ví dụ:

| Kết quả người dùng cần | SLI có thể dùng | Chỉ số chẩn đoán bổ sung |
|---|---|---|
| Đăng nhập thành công | Tỷ lệ đăng nhập hợp lệ thành công | Thời gian xác thực, lỗi nhà cung cấp danh tính, số lần thử lại |
| Tìm kiếm có kết quả kịp thời | Tỷ lệ truy vấn hợp lệ có kết quả trong ngưỡng latency | p50/p95/p99, thời gian truy vấn kho dữ liệu |
| Đặt hàng chính xác | Tỷ lệ yêu cầu tạo được đơn hàng đúng trạng thái | Lỗi tồn kho, lỗi thanh toán, độ trễ commit |
| Nhận dữ liệu cập nhật | Độ mới dữ liệu tại nơi tiêu thụ | Tuổi sự kiện, độ trễ replication, chiều dài hàng đợi |
| Tải tài liệu đã lưu | Tỷ lệ tải hoàn tất và nội dung toàn vẹn | Lỗi lưu trữ, thời gian đọc, checksum không khớp |

Một SLI có thể đại diện cho một thành phần hoặc một luồng nghiệp vụ. Nếu người dùng chỉ quan tâm việc hoàn tất thanh toán, SLI quan trọng nhất nên đo kết quả thanh toán ở ranh giới giao dịch, thay vì chỉ đo tỷ lệ phản hồi HTTP 200 của API Gateway.

Sử dụng chỉ số nội bộ để giải thích nguyên nhân. Chẳng hạn, SLI checkout giảm có thể đi cùng latency tăng ở dịch vụ tồn kho hoặc tỷ lệ timeout tăng ở cổng thanh toán. Các số liệu này giúp khoanh vùng lỗi, nhưng không thay thế phép đo kết quả checkout.

## 3. Những nhóm SLI thường gặp

### 3.1. Tính sẵn sàng và tỷ lệ thành công

Tính sẵn sàng thể hiện khả năng cung cấp chức năng khi có yêu cầu. Với dịch vụ xử lý request, có thể đo tỷ lệ sự kiện tốt trên tổng số sự kiện đủ điều kiện:

\[
\text{SLI}_{success} =
\frac{\text{số yêu cầu tốt}}
{\text{tổng số yêu cầu hợp lệ}}
\times 100\%
\]

“Yêu cầu tốt” phải được định nghĩa theo kết quả nghiệp vụ. Một phản hồi HTTP 200 có thể vẫn chứa kết quả thất bại ở tầng nghiệp vụ; ngược lại, một request bị từ chối vì dữ liệu đầu vào không hợp lệ có thể không phải lỗi độ tin cậy của dịch vụ. Quy tắc phân loại phải nhất quán giữa các phiên bản và được ghi rõ.

Đối với dịch vụ không có lưu lượng liên tục, tỷ lệ request có thể không đủ để thể hiện khả năng sẵn sàng. Có thể dùng kiểm tra tổng hợp (synthetic check) chạy định kỳ để xác nhận một luồng quan trọng vẫn thực hiện được. Khi dùng synthetic check, cần ghi rõ tần suất, vị trí chạy, tài khoản thử nghiệm và giới hạn của kịch bản.

### 3.2. Độ trễ

Độ trễ là thời gian từ mốc bắt đầu đến mốc hoàn thành đã định nghĩa. Cần xác định rõ phép đo bắt đầu ở đâu và kết thúc ở đâu: tại client, gateway hay service; có tính thời gian chờ phụ thuộc hay không; và có bao gồm thời gian xử lý nền hay không.

Không nên chỉ dùng độ trễ trung bình. Một số ít request cực chậm có thể ảnh hưởng nghiêm trọng đến người dùng dù trung bình vẫn thấp. Các phân vị thường được theo dõi:

- p50: một nửa số request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- p95: 95% số request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- p99: 99% số request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.

Ví dụ, SLO có thể yêu cầu 99% truy vấn tìm kiếm hợp lệ hoàn tất trong không quá 500 ms. Khi tính SLI dạng tỷ lệ sự kiện tốt, chỉ những truy vấn nằm trong ngưỡng mới được tính là tốt. Cách này thường dễ liên hệ với ngân sách lỗi hơn việc đặt một ngưỡng cho giá trị trung bình.

### 3.3. Khả năng xử lý và tải

Throughput là số đơn vị công việc hoàn tất trong một khoảng thời gian, chẳng hạn request/giây, giao dịch/phút hoặc sự kiện/giây. Throughput cần được đọc cùng latency và tỷ lệ lỗi. Một hệ thống có thể đạt throughput cao bằng cách nhận nhiều request nhưng để chúng chờ trong hàng đợi rất lâu.

Với hệ thống bất đồng bộ, nên theo dõi thêm:

- Tốc độ sự kiện đi vào và tốc độ sự kiện được xử lý.
- Chiều dài hàng đợi và tuổi của sự kiện cũ nhất.
- Thời gian từ lúc sự kiện được tạo đến lúc tác động nghiệp vụ hoàn tất.
- Tỷ lệ retry, dead-letter và sự kiện bị loại bỏ.

Một hàng đợi ngắn tại thời điểm quan sát không chứng minh hệ thống đáp ứng đúng hạn nếu sự kiện đang chờ đã quá cũ. Ngược lại, hàng đợi có thể tăng trong một đợt tải ngắn nhưng vẫn phục hồi đúng hạn nếu tốc độ xử lý sau đó đủ lớn. Vì vậy, SLI cần phản ánh thời hạn xử lý mà nghiệp vụ yêu cầu.

### 3.4. Tính đúng đắn và toàn vẹn dữ liệu

Một dịch vụ có thể phản hồi nhanh và ít lỗi giao thức nhưng vẫn tạo dữ liệu sai. SLI về tính đúng đắn có thể đo tỷ lệ giao dịch thỏa các bất biến nghiệp vụ, tỷ lệ bản ghi được đối soát thành công hoặc số trường hợp mất/trùng dữ liệu.

Ví dụ với đặt hàng:

- Mỗi idempotency key chỉ tạo tối đa một hiệu ứng đặt hàng.
- Tổng tiền đã thu khớp với trạng thái thanh toán được ghi nhận.
- Đơn hàng đã xác nhận có trạng thái tồn kho phù hợp.
- Sự kiện được giao lại không làm tăng số dư hoặc số lượng lần thứ hai.

Một số thuộc tính là ràng buộc tuyệt đối theo thiết kế. Nếu hệ thống không cho phép bất kỳ khoản thanh toán trùng nào, chỉ số “tỷ lệ thanh toán trùng” có thể cần ngưỡng bằng 0 trong phạm vi kiểm tra, thay vì một tỷ lệ trung bình dễ che khuất lỗi hiếm nhưng nghiêm trọng.

### 3.5. Độ mới dữ liệu và tính nhất quán

Độ mới (freshness) đo khoảng thời gian từ lúc dữ liệu hoặc sự kiện được tạo đến khi nó có thể được đọc hoặc sử dụng tại đích. Chỉ số này quan trọng với hệ thống dùng replication, stream processing, cache hoặc đồng bộ bất đồng bộ.

Ví dụ: 99% sự kiện cập nhật hồ sơ xuất hiện ở hệ thống phân tích trong vòng 2 phút kể từ khi nguồn commit. Đây là SLI về độ mới, không phải tỷ lệ request thành công của API ghi dữ liệu.

Với eventual consistency, dữ liệu có thể tạm thời khác nhau giữa các bản sao. Mục tiêu cần xác định thời gian hội tụ được chấp nhận và các bất biến vẫn phải đúng trong thời gian chờ. Không nên gọi mọi độ trễ replication là lỗi nếu kiến trúc đã công bố một khoảng trễ cho phép; cũng không nên bỏ qua trường hợp dữ liệu không hội tụ sau giới hạn đó.

### 3.6. Khả năng phục hồi

Khả năng phục hồi có thể được đo qua thời gian khôi phục chức năng, thời gian phát hiện, tỷ lệ kịch bản phục hồi thành công hoặc mức dữ liệu có thể bị mất. RTO và RPO thường là mục tiêu phục hồi ở cấp dịch vụ hoặc nghiệp vụ:

- RTO (Recovery Time Objective): khoảng thời gian tối đa đặt ra để khôi phục chức năng.
- RPO (Recovery Point Objective): khoảng lùi dữ liệu tối đa có thể chấp nhận sau khôi phục.

Có thể dùng kết quả diễn tập để xác minh hai mục tiêu này. Cần thống nhất mốc bắt đầu tính RTO, mốc kết thúc khi nào được coi là chức năng đã phục hồi và cách xác định dữ liệu khôi phục để đo RPO. Dịch vụ chỉ khởi động tiến trình chưa có nghĩa là đã phục hồi nếu người dùng vẫn chưa thể thực hiện giao dịch an toàn.

## 4. Định nghĩa sự kiện tốt, sự kiện xấu và mẫu số

Sai lầm phổ biến nhất khi xây dựng SLI là không định nghĩa rõ mẫu số. Nếu mỗi nhóm loại bỏ một loại lỗi khác nhau, các con số không thể so sánh và có thể tạo cảm giác chất lượng tốt hơn thực tế.

Với mỗi SLI dạng tỷ lệ, cần mô tả:

1. **Đơn vị đo:** request, giao dịch, sự kiện, phiên người dùng hay khoảng thời gian.
2. **Điều kiện đủ tư cách:** những sự kiện nào được đưa vào phép đo.
3. **Sự kiện tốt:** kết quả nào đáp ứng yêu cầu.
4. **Sự kiện xấu:** kết quả nào vi phạm yêu cầu.
5. **Sự kiện bị loại trừ:** trường hợp nào không thuộc phạm vi và lý do loại trừ.
6. **Nguồn dữ liệu:** metric, log, trace, dữ liệu nghiệp vụ hoặc synthetic probe nào cung cấp bằng chứng.

Ví dụ, với API tạo đơn hàng:

| Trường | Định nghĩa minh họa |
|---|---|
| Đơn vị đo | Một yêu cầu tạo đơn hàng hợp lệ có mã request duy nhất |
| Đủ tư cách | Đã vượt qua xác thực và validation đầu vào theo hợp đồng API |
| Sự kiện tốt | Đơn hàng được tạo đúng trạng thái và phản hồi trong 1 giây |
| Sự kiện xấu | Timeout, lỗi máy chủ, phản hồi sai trạng thái hoặc hoàn tất quá 1 giây |
| Loại trừ | Request không hợp lệ bị từ chối theo quy tắc đầu vào đã công bố |
| Nguồn dữ liệu | Gateway metric ghép với trạng thái đơn hàng qua correlation ID |

Định nghĩa này là ví dụ, không phải quy tắc chung. Nếu người dùng cũng kỳ vọng lỗi validation được trả về nhanh, nhóm có thể cần một SLI khác cho độ trễ phản hồi lỗi. Nếu validation sai do dịch vụ không tải được quy tắc, trường hợp đó có thể là lỗi dịch vụ và phải được tính vào SLI phù hợp.

Tránh loại trừ lỗi chỉ vì lỗi đó “đến từ phụ thuộc”. Nếu người dùng gọi dịch vụ của bạn và dịch vụ không thể hoàn thành công việc do phụ thuộc hỏng, trải nghiệm của người dùng vẫn bị ảnh hưởng. Có thể tạo SLI nội bộ riêng để xác định nguồn lỗi, nhưng SLI đầu cuối cần phản ánh kết quả thực tế.

## 5. Chọn ranh giới đo và phạm vi cam kết

Phạm vi cam kết xác định ai hoặc điều gì được bảo vệ bởi SLO. Một SLO không có ranh giới rõ ràng dễ dẫn đến việc đo nhầm thành phần, bỏ sót khu vực hoặc gộp các nhóm người dùng có trải nghiệm rất khác nhau.

Các chiều cần xem xét:

- **Chức năng:** API, thao tác, giao dịch hay luồng nghiệp vụ nào được đo?
- **Đối tượng:** tất cả người dùng, một nhóm tenant, khách hàng trả phí hay hệ thống nội bộ?
- **Địa lý:** toàn cầu, một vùng triển khai hay từng khu vực?
- **Giao thức và phiên bản:** API công khai, phiên bản cũ, ứng dụng di động hay kênh nội bộ?
- **Thời gian:** giờ hoạt động, mọi thời điểm hay một lịch vận hành cụ thể?
- **Phụ thuộc:** thời gian gọi dịch vụ bên ngoài có nằm trong SLI đầu cuối không?
- **Loại tải:** request tương tác, batch, tác vụ nền hay luồng dữ liệu?

Ví dụ, dịch vụ lưu trữ có thể có SLO riêng cho API ghi và API đọc, vì hai thao tác có đặc tính và tác động khác nhau. Một SLO toàn vùng cũng có thể che khuất sự cố chỉ xảy ra ở một khu vực. Khi trải nghiệm giữa các nhóm có khác biệt đáng kể, nên phân tách SLI hoặc theo dõi lát cắt (slice) để phát hiện vấn đề.

Ranh giới đo nên gần với nơi người dùng nhận được kết quả. Với một luồng nghiệp vụ nhiều dịch vụ, có thể đo tại điểm bắt đầu và điểm hoàn tất của giao dịch, đồng thời thu thập SLI từng thành phần để chẩn đoán.

~~~mermaid
flowchart LR
    A[Người dùng bắt đầu nghiệp vụ] --> B[API Gateway]
    B --> C[Dịch vụ nghiệp vụ]
    C --> D[Phụ thuộc dữ liệu]
    C --> E[Phụ thuộc bên ngoài]
    D --> F[Kết quả nghiệp vụ]
    E --> F
    F --> G[SLI đầu cuối]
    B --> H[SLI thành phần]
    C --> H
    D --> H
    E --> H
~~~

SLI đầu cuối trả lời câu hỏi “người dùng có hoàn tất công việc không?”. SLI thành phần trả lời “đoạn nào đang gây ra suy giảm?”. Hai lớp đo này bổ sung cho nhau.

## 6. Chọn cửa sổ thời gian và phương pháp tổng hợp

SLO phải chỉ rõ khoảng thời gian dùng để đánh giá. Cùng một SLI có thể đạt trong một ngày nhưng không đạt trong 30 ngày, hoặc ngược lại nếu có một đợt sự cố ngắn.

Hai cách dùng cửa sổ phổ biến:

- **Cửa sổ lịch cố định:** ví dụ từ đầu đến cuối tháng. Cách này dễ đối chiếu báo cáo và SLA theo kỳ, nhưng sự cố ở ranh giới tháng có thể bị chia thành hai kỳ.
- **Cửa sổ trượt:** ví dụ 30 ngày gần nhất tại mỗi thời điểm. Cách này phản ánh chất lượng gần đây liên tục, phù hợp với cảnh báo và vận hành SLO, nhưng cần hiểu cách dữ liệu cũ rời khỏi cửa sổ.

Với SLI dựa trên request, nên tổng hợp từ tổng số sự kiện tốt chia cho tổng số sự kiện đủ tư cách trong cửa sổ. Không nên lấy trung bình đơn giản của các tỷ lệ theo phút nếu lưu lượng giữa các phút khác nhau đáng kể.

Ví dụ:

| Khoảng thời gian | Yêu cầu tốt | Tổng yêu cầu | Tỷ lệ |
|---|---:|---:|---:|
| Phút A | 99 | 100 | 99% |
| Phút B | 9.900 | 10.000 | 99% |
| Gộp hai phút | 9.999 | 10.100 | 99,000% |

Trong ví dụ này tỷ lệ giống nhau nên phép trung bình không gây khác biệt. Nhưng nếu phút A có 1/1 request tốt và phút B có 9.000/10.000 request tốt, trung bình hai tỷ lệ theo phút là 95%, trong khi tỷ lệ gộp theo request là khoảng 90,01%. Cách gộp theo tổng sự kiện phản ánh đúng tỷ trọng của từng request.

Với SLI dạng thời gian (ví dụ uptime theo phút), cần xác định đơn vị thời gian, cách xử lý khoảng dữ liệu thiếu và quy tắc phân loại trạng thái. Không được tự động xem khoảng không có telemetry là thời gian tốt. Nếu không có dữ liệu để xác nhận trạng thái, cần đánh dấu thiếu dữ liệu và có quy tắc xử lý rõ ràng.

## 7. Đặt SLO và tính ngân sách lỗi

SLO thường có dạng:

> Trong cửa sổ đo xác định, ít nhất X% sự kiện đủ tư cách phải đạt điều kiện chất lượng Y.

Ví dụ: “Trong mỗi cửa sổ trượt 30 ngày, ít nhất 99,9% yêu cầu đọc hồ sơ hợp lệ phải trả dữ liệu đúng trong tối đa 300 ms.”

Một SLO hoàn chỉnh cần có:

- SLI được tham chiếu.
- Ngưỡng mục tiêu.
- Cửa sổ đo.
- Phạm vi người dùng, chức năng và khu vực.
- Quy tắc sự kiện đủ tư cách và loại trừ.
- Nguồn dữ liệu và cách xử lý dữ liệu thiếu.
- Chủ sở hữu và chu kỳ xem xét.

### 7.1. Ngân sách lỗi theo request

Ngân sách lỗi là phần sự kiện xấu tối đa được phép trong một cửa sổ để vẫn đạt SLO. Nếu SLO yêu cầu 99,9% request tốt, tỷ lệ lỗi cho phép là 0,1%.

Với 1.000.000 request hợp lệ:

\[
\text{Ngân sách lỗi} =
1.000.000 \times (1 - 0,999) = 1.000
\]

Hệ thống có thể có tối đa 1.000 request không đạt trong mẫu đó mà vẫn ở đúng ngưỡng SLO. Nếu đã có 700 request xấu, ngân sách còn lại là 300 request. Cách tính chỉ có ý nghĩa khi mẫu số và quy tắc phân loại sự kiện được giữ nhất quán.

### 7.2. Ngân sách lỗi theo thời gian

Với SLO tính theo thời gian sẵn sàng, phần thời gian không đạt có thể quy đổi từ tỷ lệ mục tiêu. Ví dụ, mục tiêu 99,9% trong cửa sổ 30 ngày cho phép tối đa 0,1% thời gian không sẵn sàng. Nếu cửa sổ có 30 ngày liên tục, phần thời gian tương ứng xấp xỉ 43 phút 12 giây.

Không dùng con số này cho SLI dựa trên request nếu lưu lượng thay đổi theo thời gian. Ngân sách lỗi theo request và ngân sách lỗi theo thời gian có thể cho kết quả rất khác nhau.

### 7.3. Tốc độ tiêu thụ ngân sách

Burn rate mô tả tốc độ tiêu thụ ngân sách lỗi so với tốc độ dự kiến. Một sự cố ngắn có thể tiêu thụ phần lớn ngân sách của cả tháng. Theo dõi burn rate ở nhiều cửa sổ giúp phân biệt lỗi nhỏ kéo dài với lỗi lớn xảy ra đột ngột.

Ví dụ về cách diễn giải:

- Burn rate gần 1 trong thời gian dài: ngân sách đang được dùng gần đúng tốc độ cho phép.
- Burn rate cao trong một khoảng ngắn: có thể đang có sự cố nghiêm trọng cần xử lý ngay.
- Ngân sách đã gần cạn: nhóm cần cân nhắc rủi ro của thay đổi tiếp theo và ưu tiên khắc phục độ tin cậy.

Ngân sách lỗi giúp đưa ra quyết định vận hành, nhưng không tự động thay thế đánh giá tác động nghiệp vụ. Một lỗi hiếm ảnh hưởng đến giao dịch tài chính có thể cần xử lý ngay cả khi tổng ngân sách vẫn còn.

## 8. Phạm vi SLO cho hệ thống nhiều thành phần

Một luồng nghiệp vụ có thể phụ thuộc tuần tự hoặc song song vào nhiều thành phần. Nếu mọi thành phần đều có SLO riêng, không thể mặc nhiên kết luận SLO đầu cuối bằng SLO của thành phần yếu nhất hoặc bằng trung bình các SLO.

Với các thành phần nối tiếp, nếu mỗi thành phần phải hoạt động để giao dịch hoàn tất và các lỗi độc lập, xác suất thành công tổng thể có thể được ước tính bằng tích xác suất thành công của từng thành phần. Chẳng hạn, hai phụ thuộc nối tiếp cùng có mức thành công 99,9% sẽ có mức thành công kết hợp xấp xỉ 99,8001% theo giả định độc lập. Trong thực tế, lỗi có thể tương quan do dùng chung mạng, vùng, danh tính hoặc hạ tầng, nên phép tính chỉ là mô hình tham khảo.

Với phụ thuộc song song, retry, cache, fallback hoặc cơ chế degraded mode, quan hệ phức tạp hơn. Cần đo trực tiếp kết quả đầu cuối thay vì suy ra từ một phép tính đơn giản.

Một cách phân bổ mục tiêu:

1. Định nghĩa SLO đầu cuối từ trải nghiệm người dùng.
2. Xác định các phụ thuộc bắt buộc và tùy chọn.
3. Đo đóng góp của từng thành phần vào lỗi và latency đầu cuối.
4. Đặt mục tiêu nội bộ cho các thành phần quan trọng sao cho còn dư địa cho lỗi ở các lớp khác.
5. Kiểm chứng bằng thử nghiệm toàn luồng và dữ liệu vận hành.

Không nhất thiết mọi thành phần đều phải có cùng SLO. Dịch vụ gửi thông báo có thể cho phép trễ vài phút, trong khi dịch vụ xác nhận thanh toán cần phản hồi chặt chẽ hơn. SLO cần phản ánh mức độ quan trọng của từng bước đối với kết quả nghiệp vụ.

## 9. Từ SLI/SLO đến phạm vi SLA và nội dung cam kết

Khi SLO được dùng làm đầu vào cho SLA, cần rà soát kỹ các điều khoản và cách diễn giải. SLA có thể quy định:

- Dịch vụ hoặc chức năng được cam kết.
- Đối tượng khách hàng và môi trường được áp dụng.
- Mức mục tiêu và kỳ đánh giá.
- Cách đo, nguồn dữ liệu và múi giờ.
- Khoảng bảo trì được thông báo trước và các trường hợp loại trừ hợp lệ.
- Quy trình thông báo sự cố và thời hạn phản hồi.
- Biện pháp xử lý khi không đạt, ví dụ service credit hoặc quyền chấm dứt theo hợp đồng.

Các ngoại lệ phải được xác định trước và có thể kiểm tra. Không nên bổ sung ngoại lệ sau sự cố chỉ để làm kết quả trông tốt hơn. Nếu có bảo trì định kỳ, cần nói rõ bảo trì có nằm trong mẫu số hay không và khách hàng được thông báo theo cách nào.

SLA không nên hứa một thuộc tính mà hệ thống không đo được. Nếu cam kết thời gian hoàn tất giao dịch nhưng chỉ thu thập số liệu phản hồi gateway, nguồn đo chưa chứng minh được lời hứa đó. Cần bổ sung dữ liệu đầu cuối hoặc điều chỉnh cách diễn đạt cam kết.

SLO nội bộ có thể nghiêm ngặt hơn SLA để tạo khoảng đệm xử lý trước khi vi phạm cam kết với khách hàng. Khoảng đệm cần dựa trên khả năng kỹ thuật và dữ liệu vận hành, không phải chọn tùy ý.

## 10. Ví dụ xây dựng SLI/SLO cho luồng checkout

Giả sử người dùng tạo đơn hàng qua checkout. Luồng đi qua API Gateway, dịch vụ Checkout, dịch vụ Tồn kho, cổng Thanh toán và cơ sở dữ liệu đơn hàng. Mục tiêu nghiệp vụ là người dùng nhận được trạng thái cuối cùng chính xác và không bị thu tiền trùng.

### 10.1. Chọn ranh giới và SLI

Đo từ khi checkout tiếp nhận yêu cầu hợp lệ đến khi giao dịch có kết quả được xác định theo hợp đồng. Không dừng phép đo tại phản hồi của gateway nếu thanh toán và ghi đơn hàng vẫn chưa hoàn tất.

| SLI | Đơn vị | Điều kiện tốt minh họa |
|---|---|---|
| Tỷ lệ hoàn tất checkout | Giao dịch hợp lệ | Đơn hàng được tạo đúng trạng thái và trạng thái thanh toán được xác định |
| Độ trễ checkout | Giao dịch hợp lệ | Kết quả cuối cùng có trong tối đa 2 giây |
| Tính toàn vẹn thanh toán | Giao dịch đã xử lý | Không có khoản thu trùng hoặc sai số tiền chưa được giải thích |
| Độ mới sự kiện đơn hàng | Sự kiện đã commit | Sự kiện đến consumer trong giới hạn thời gian đã thống nhất |

### 10.2. Đặt mục tiêu minh họa

| SLI | SLO giả định | Cửa sổ |
|---|---|---|
| Hoàn tất checkout | Ít nhất 99,9% giao dịch hợp lệ hoàn tất đúng | 30 ngày trượt |
| Độ trễ checkout | Ít nhất 99% giao dịch hợp lệ có kết quả trong 2 giây | 30 ngày trượt |
| Tính toàn vẹn thanh toán | Không có khoản thu trùng chưa được giải thích | Kiểm tra liên tục và đối soát theo ngày |
| Độ mới sự kiện | Ít nhất 99% sự kiện đến consumer trong 60 giây | 7 ngày trượt |

Các ngưỡng trên chỉ để minh họa cách viết SLO. Mục tiêu thực tế phải được thống nhất với sản phẩm và vận hành dựa trên kỳ vọng người dùng, dữ liệu tải và mức rủi ro có thể chấp nhận.

### 10.3. Dùng SLO để thiết kế kiểm thử

- **Tải bình thường:** tạo lưu lượng đại diện và đo tỷ lệ hoàn tất, latency, throughput.
- **Phụ thuộc thanh toán chậm:** tăng latency, xác minh timeout, retry và trạng thái giao dịch.
- **Dịch vụ tồn kho lỗi:** xác minh checkout không xác nhận đơn hàng với trạng thái tồn kho chưa được kiểm tra.
- **Broker gián đoạn:** xác minh sự kiện đã commit được lưu bền vững và phát sau khi broker hoạt động lại.
- **Failover database:** xác minh chức năng phục hồi trong RTO và dữ liệu nằm trong RPO.
- **Đối soát:** kiểm tra đơn hàng, thanh toán, tồn kho và sự kiện để phát hiện dữ liệu thiếu hoặc trùng.

Trong từng thử nghiệm, cần ghi điều kiện tải, phạm vi lỗi, cửa sổ đo, số sự kiện đủ tư cách và nguồn bằng chứng. Một bài test 10 phút có thể xác nhận hành vi khi fault injection, nhưng không tự chứng minh SLO 30 ngày. Dữ liệu vận hành trong toàn cửa sổ mới là cơ sở kết luận mục tiêu dài hạn.

## 11. Mẫu đặc tả SLI/SLO

Trước khi triển khai dashboard hoặc cảnh báo, hãy ghi đặc tả bằng ngôn ngữ rõ ràng. Mẫu dưới đây có thể dùng trong tài liệu thiết kế:

| Trường | Nội dung |
|---|---|
| Tên dịch vụ / nghiệp vụ | Tên chức năng được đo |
| Người dùng chịu ảnh hưởng | Nhóm người dùng, tenant hoặc hệ thống gọi |
| Ranh giới đo | Điểm bắt đầu và kết thúc của thao tác |
| SLI | Công thức và đơn vị đo |
| Sự kiện đủ tư cách | Quy tắc đưa sự kiện vào mẫu số |
| Sự kiện tốt / xấu | Điều kiện phân loại có thể kiểm chứng |
| Phạm vi | Chức năng, khu vực, phiên bản, loại tải |
| SLO | Ngưỡng và cửa sổ thời gian |
| Nguồn dữ liệu | Metric, log, trace, dữ liệu nghiệp vụ hoặc probe |
| Dữ liệu thiếu | Cách phát hiện và xử lý khoảng telemetry không có |
| Chủ sở hữu | Nhóm chịu trách nhiệm theo dõi và hành động |
| Hành động khi vi phạm | Cảnh báo, điều tra, giảm thay đổi hoặc khôi phục |

Ví dụ dạng cấu hình giả định:

~~~yaml
service: checkout
sli:
  name: successful_checkout
  unit: eligible_transaction
  good_event:
    - order_state_is_valid
    - payment_state_is_resolved
  bad_event:
    - timeout
    - server_error
    - invalid_business_state
slo:
  target: 99.9%
  window: 30d_rolling
scope:
  operation: create_order
  traffic: valid_user_transactions
measurement:
  source: correlated_gateway_and_business_events
  missing_telemetry: mark_as_unknown_and_investigate
~~~

Đây là cấu trúc minh họa để thể hiện các thành phần của một đặc tả, không phải schema bắt buộc của một công cụ cụ thể. Khi triển khai, cần ánh xạ trường dữ liệu sang hệ thống telemetry thực tế và kiểm tra rằng các sự kiện có thể được ghép nối chính xác.

## 12. Kiểm chứng chất lượng của chính SLI/SLO

Một SLI có thể được tính đúng theo công thức nhưng vẫn đo sai điều người dùng quan tâm. Vì vậy, cần kiểm thử cả hệ thống đo lường:

1. **Kiểm tra phân loại:** tạo các tình huống thành công, timeout, lỗi nghiệp vụ, request không hợp lệ và trạng thái không xác định; xác nhận từng sự kiện được đưa vào đúng nhóm.
2. **Kiểm tra mẫu số:** so sánh số request tại nguồn với số sự kiện được dùng trong phép tính; tìm request bị mất hoặc đếm hai lần.
3. **Kiểm tra ranh giới thời gian:** xác nhận timestamp, múi giờ, cửa sổ trượt và quy tắc sự kiện đến muộn.
4. **Kiểm tra dữ liệu thiếu:** ngắt telemetry hoặc làm mất một nguồn sự kiện; xác nhận hệ thống không âm thầm xem dữ liệu thiếu là thành công.
5. **Kiểm tra phân đoạn:** so sánh theo khu vực, phiên bản, tenant hoặc loại request để tìm vấn đề bị trung bình tổng thể che khuất.
6. **Đối chiếu độc lập:** so sánh metric với log, trace và trạng thái nghiệp vụ được lưu bền vững.
7. **Kiểm tra sau thay đổi:** khi đổi định nghĩa, instrumentation hoặc phiên bản dịch vụ, xác minh tính liên tục và khả năng so sánh của chuỗi dữ liệu.

Đặc biệt chú ý các tình huống timeout sau khi server đã commit. Client có thể ghi nhận request thất bại, trong khi nghiệp vụ đã thành công. Nếu SLI chỉ nhìn response phía client hoặc chỉ nhìn log phía server, số liệu có thể bị đếm thiếu hoặc đếm sai. Cần dùng correlation ID và dữ liệu nghiệp vụ để xác định kết quả cuối cùng theo quy tắc đã thống nhất.

## 13. Những lỗi thường gặp khi đặt SLI/SLO

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đo CPU, RAM hoặc health endpoint | Không phản ánh kết quả người dùng | Bổ sung SLI ở ranh giới nghiệp vụ |
| Chỉ dùng latency trung bình | Che khuất nhóm request chậm | Theo dõi phân vị hoặc tỷ lệ request trong ngưỡng |
| Mẫu số không rõ | Các báo cáo không thể so sánh | Định nghĩa sự kiện đủ tư cách và loại trừ |
| Loại bỏ mọi lỗi từ phụ thuộc | SLI đầu cuối đẹp giả tạo | Đo kết quả người dùng và phân loại nguyên nhân riêng |
| Gộp mọi khu vực hoặc tenant | Sự cố cục bộ bị che khuất | Theo dõi lát cắt quan trọng |
| SLO không có cửa sổ đo | Không biết khi nào kết luận đạt | Ghi rõ cửa sổ lịch hoặc cửa sổ trượt |
| Đặt mục tiêu quá dễ hoặc không có dữ liệu | Không thúc đẩy cải thiện hoặc khó đạt vô lý | Dựa vào nhu cầu người dùng và baseline thực tế |
| Coi SLO là SLA | Tạo kỳ vọng và trách nhiệm hợp đồng sai | Phân biệt mục tiêu nội bộ với cam kết pháp lý/thương mại |
| Xem telemetry thiếu là thành công | Đánh giá độ tin cậy cao hơn thực tế | Theo dõi chất lượng dữ liệu và trạng thái unknown |
| Dùng một SLI cho mọi loại request | Che giấu khác biệt giữa thao tác quan trọng | Tách SLI theo chức năng hoặc mức độ quan trọng |

Không nên tối ưu số liệu bằng cách thay đổi cách phân loại sau mỗi sự cố. Mọi thay đổi định nghĩa phải có lý do, người phê duyệt, thời điểm hiệu lực và cách duy trì khả năng so sánh với dữ liệu cũ.

## 14. Checklist hoàn thiện cam kết dịch vụ

- [ ] SLI gắn với kết quả người dùng hoặc thuộc tính nghiệp vụ cần bảo vệ.
- [ ] Đơn vị đo, ranh giới bắt đầu/kết thúc và phạm vi áp dụng đã rõ.
- [ ] Sự kiện đủ tư cách, sự kiện tốt, sự kiện xấu và ngoại lệ đã được định nghĩa.
- [ ] Công thức có mẫu số và nguồn dữ liệu có thể kiểm chứng.
- [ ] SLO có ngưỡng, cửa sổ thời gian và phạm vi người dùng/chức năng.
- [ ] Ngân sách lỗi được tính đúng theo loại SLI và cửa sổ đo.
- [ ] Các thành phần phụ thuộc có chỉ số chẩn đoán và SLI đầu cuối được đo riêng.
- [ ] Dữ liệu thiếu, sự kiện đến muộn và request trùng có quy tắc xử lý.
- [ ] SLA chỉ cam kết những thuộc tính có thể đo và có điều khoản rõ ràng.
- [ ] Kiểm thử đã xác minh phép đo, phân loại sự kiện và đối chiếu với dữ liệu nghiệp vụ.

SLI/SLO/SLA tạo ra một ngôn ngữ chung để mô tả chất lượng dịch vụ. SLI cho biết điều gì đang xảy ra, SLO xác định mức chất lượng cần duy trì và ngân sách lỗi cho biết còn bao nhiêu dư địa, còn SLA quy định cam kết với khách hàng. Khi ranh giới đo, mẫu số, cửa sổ thời gian và nguồn bằng chứng được xác định rõ, nhóm có thể thiết kế kiểm thử độ tin cậy có mục tiêu và đưa ra kết luận dựa trên dữ liệu.
