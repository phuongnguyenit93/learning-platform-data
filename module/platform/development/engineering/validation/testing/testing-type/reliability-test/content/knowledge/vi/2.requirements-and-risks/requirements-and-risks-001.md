# Chuyển nhu cầu nghiệp vụ thành yêu cầu độ tin cậy có thể kiểm chứng

## Mục tiêu

Một yêu cầu như “dịch vụ phải ổn định”, “không được mất dữ liệu” hoặc “khôi phục nhanh khi có sự cố” chưa đủ để thiết kế kiểm thử. Những câu này chưa xác định được ai chịu ảnh hưởng, điều kiện nào cần được đáp ứng, đo bằng dữ liệu nào và ngưỡng nào được xem là đạt.

Trong kiểm thử độ tin cậy, nhiệm vụ đầu tiên là chuyển kỳ vọng nghiệp vụ thành các yêu cầu có thể đo, có điều kiện áp dụng và có tiêu chí đạt hoặc không đạt. Các yêu cầu đó định hướng việc chọn SLI/SLO, chạy tải dài hạn, mô phỏng lỗi phụ thuộc, kiểm tra quá tải, fault injection, failover và xác minh khả năng phục hồi theo RTO/RPO.

Bài học này thuộc chương **Yêu cầu và rủi ro** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Trọng tâm là xác định điều gì phải được bảo vệ, rủi ro nào có thể làm hỏng cam kết đó và bằng chứng nào chứng minh hệ thống đáp ứng cam kết.

## 1. Bắt đầu từ kết quả nghiệp vụ

Độ tin cậy chỉ có ý nghĩa khi gắn với một chức năng mà người dùng hoặc hoạt động kinh doanh cần. Cùng một lỗi kỹ thuật có thể có mức độ nghiêm trọng rất khác nhau tùy luồng nghiệp vụ.

Ví dụ, với một hệ thống thương mại điện tử:

- Người mua cần hoàn tất thanh toán và nhận xác nhận đơn hàng.
- Bộ phận kho cần số lượng tồn kho không bị trừ hai lần khi một yêu cầu được gửi lại.
- Bộ phận vận hành cần biết đơn hàng đã được ghi nhận hay chưa sau khi một vùng dịch vụ gặp sự cố.
- Bộ phận chăm sóc khách hàng cần tra cứu được trạng thái đơn hàng trong lúc một dịch vụ phụ trợ đang suy giảm.

Hãy mô tả từng hành trình quan trọng bằng các câu hỏi sau:

1. **Ai sử dụng?** Người mua, nhân viên vận hành, hệ thống tích hợp hay một dịch vụ nội bộ?
2. **Kết quả nào phải được bảo toàn?** Giao dịch được chấp nhận, dữ liệu được lưu, thông báo được phát hay báo cáo được cập nhật?
3. **Mức gián đoạn nào có thể chấp nhận?** Một thao tác chậm vài giây có thể chấp nhận, nhưng mất xác nhận giao dịch hoặc ghi nhận sai tiền có thể không chấp nhận.
4. **Điều gì xảy ra nếu chức năng không hoạt động?** Người dùng thử lại, giao dịch được xếp hàng, quy trình chuyển sang xử lý thủ công hay hoạt động kinh doanh dừng lại?
5. **Phạm vi nào được coi là trọng yếu?** Toàn bộ dịch vụ, một khu vực, một nhóm khách hàng, một API hay một loại giao dịch?

Từ câu trả lời, phân loại tác động theo nghiệp vụ, chẳng hạn: mất doanh thu, sai lệch dữ liệu, gián đoạn vận hành, vi phạm cam kết với khách hàng hoặc tăng khối lượng xử lý thủ công. Việc phân loại này giúp ưu tiên yêu cầu và kịch bản kiểm thử. Không nên gán cùng một ngưỡng cho mọi endpoint nếu tác động của chúng khác nhau.

Một cách viết tốt mô tả được hành trình và kết quả. Ví dụ:

- Mơ hồ: “Checkout phải luôn hoạt động.”
- Có thể kiểm chứng: “Trong giờ bán hàng, người mua có thể gửi yêu cầu đặt hàng hợp lệ; hệ thống trả kết quả cuối cùng trong giới hạn thời gian đã thống nhất và không tạo đơn trùng khi cùng một yêu cầu được gửi lại.”

Câu thứ hai vẫn cần con số và điều kiện cụ thể, nhưng đã chỉ ra hành vi cần kiểm tra.

## 2. Xác định điều kiện vận hành và ranh giới của yêu cầu

Một chỉ số chỉ có ý nghĩa khi biết nó được đo trong điều kiện nào. Trước khi đặt ngưỡng, hãy xác định môi trường vận hành dự kiến:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ thông tin đầu vào |
|---|---|---|
| Lưu lượng | Tải bình thường, tải đỉnh và đột biến là bao nhiêu? | Yêu cầu/giây, số phiên đồng thời, tỷ lệ đọc/ghi |
| Thời gian | Hệ thống phải duy trì hành vi đó trong bao lâu? | 30 phút tải ổn định, nhiều giờ chạy liên tục, một chu kỳ nghiệp vụ |
| Dữ liệu | Kích thước, tốc độ tăng và mức quan trọng của dữ liệu? | Số đơn hàng, kích thước bảng, tốc độ phát sinh sự kiện |
| Phạm vi | Người dùng, vùng địa lý hoặc tenant nào được bao phủ? | Một vùng, nhiều vùng, nhóm khách hàng cụ thể |
| Phụ thuộc | Dịch vụ nào nằm trên đường đi của giao dịch? | Cơ sở dữ liệu, bộ nhớ đệm, message broker, cổng thanh toán |
| Triển khai | Phiên bản và cấu hình nào đang được đánh giá? | Phiên bản ứng dụng, cấu hình autoscaling, topology triển khai |
| Lỗi dự kiến | Sự cố nào cần hệ thống chịu được? | Timeout, mất kết nối, một instance dừng, vùng dịch vụ không khả dụng |

Cần phân biệt ba loại điều kiện:

- **Điều kiện bình thường:** tải và trạng thái phụ thuộc nằm trong phạm vi dự kiến.
- **Điều kiện biên:** tải đỉnh, burst, dữ liệu lớn, số kết nối gần giới hạn hoặc thời gian chạy dài.
- **Điều kiện lỗi:** một hoặc nhiều thành phần suy giảm, mất kết nối hoặc dừng hoạt động.

Không thể kết luận một dịch vụ đáp ứng yêu cầu độ tin cậy chỉ từ một bài chạy tải ngắn trong điều kiện lý tưởng. Ngược lại, cũng không nên yêu cầu hệ thống duy trì mọi chức năng khi mọi phụ thuộc đều hỏng nếu nghiệp vụ chỉ yêu cầu một chế độ suy giảm có kiểm soát. Hãy mô tả rõ chức năng nào phải tiếp tục, chức năng nào được phép tạm dừng và dữ liệu nào phải được bảo toàn.

## 3. Chọn SLI phù hợp và đặt SLO có ý nghĩa

**SLI (Service Level Indicator)** là chỉ số đo một khía cạnh thực tế của dịch vụ. **SLO (Service Level Objective)** là mục tiêu đặt cho chỉ số đó trong một khoảng thời gian hoặc phạm vi xác định. **SLA (Service Level Agreement)** là cam kết dịch vụ mang tính thỏa thuận với khách hàng hoặc đối tác; không nên dùng ba thuật ngữ này thay thế cho nhau.

Chọn SLI từ kết quả nghiệp vụ, không chọn chỉ vì hệ thống đang có sẵn một dashboard.

| Khía cạnh | SLI có thể dùng | Điều cần định nghĩa |
|---|---|---|
| Tính sẵn sàng | Tỷ lệ yêu cầu hợp lệ hoàn thành thành công | Tập yêu cầu được tính, lỗi nào được tính là thất bại, cách xử lý timeout |
| Độ trễ | p95 hoặc p99 của thời gian hoàn thành hành trình | Điểm bắt đầu/kết thúc phép đo, vùng, loại giao dịch, thời gian chờ |
| Khả năng xử lý | Lưu lượng thành công ở mức tải xác định | Số yêu cầu/giây, concurrency, tỷ lệ lỗi và độ trễ đi kèm |
| Tính đúng đắn | Tỷ lệ giao dịch bảo toàn các bất biến nghiệp vụ | Điều kiện nào làm giao dịch đúng, cách đối soát dữ liệu |
| Độ bền dữ liệu | Tỷ lệ bản ghi đã xác nhận vẫn tồn tại sau sự cố | Thời điểm xác nhận, phạm vi dữ liệu và cách kiểm tra sau phục hồi |
| Độ tươi dữ liệu | Độ trễ đồng bộ hoặc replication lag | Nguồn và đích, ngưỡng chấp nhận, hành vi khi vượt ngưỡng |
| Khả năng phục hồi | Thời gian khôi phục và lượng dữ liệu có thể mất | Mốc bắt đầu/kết thúc đo, chức năng tối thiểu phải hoạt động, cách đối chiếu dữ liệu |

### Định nghĩa SLI để tránh đo sai

Với SLI tính theo yêu cầu, cần định nghĩa rõ mẫu số. Ví dụ:

- Tử số: số yêu cầu nghiệp vụ hợp lệ hoàn thành đúng kết quả.
- Mẫu số: tổng số yêu cầu nghiệp vụ hợp lệ đã được hệ thống tiếp nhận trong cùng phạm vi đo.
- Tỷ lệ thành công: tử số chia cho mẫu số.

Các yêu cầu không hợp lệ do người dùng gửi có thể được loại khỏi mẫu số nếu điều đó phù hợp với định nghĩa dịch vụ. Tuy nhiên, không được loại timeout, lỗi nội bộ hoặc lỗi phụ thuộc mà người dùng thực sự trải nghiệm chỉ để làm đẹp chỉ số. Phải ghi rõ cách xử lý yêu cầu bị hủy, yêu cầu trùng, retry và lỗi ở gateway để các nhóm đo cùng một cách.

Với độ trễ, trung bình có thể che khuất một nhóm nhỏ yêu cầu rất chậm. p95 cho biết 95% quan sát không vượt quá ngưỡng tương ứng; p99 giúp nhìn thấy phần đuôi chậm hơn. Nên phân tách theo hành trình, khu vực hoặc loại giao dịch khi các nhóm có đặc tính khác nhau. Một p95 toàn hệ thống có thể che giấu một khu vực đang gặp lỗi.

SLO phải có ít nhất bốn thành phần:

1. Chỉ số được đo.
2. Mục tiêu định lượng.
3. Phạm vi và cửa sổ đo.
4. Quy tắc tính toán và ngoại lệ.

Ví dụ minh họa: “Trong cửa sổ 30 ngày, ít nhất 99,9% yêu cầu tạo đơn hợp lệ được hoàn thành thành công, tính trên các yêu cầu đã được API tiếp nhận tại khu vực phục vụ khách hàng.” Đây chỉ là con số ví dụ; mục tiêu thực tế phải được xác nhận dựa trên tác động nghiệp vụ, năng lực kỹ thuật và chi phí vận hành.

Với SLO 99,9% theo thời gian, phần thời gian không đáp ứng mục tiêu tương ứng là 0,1% cửa sổ đo. Với SLO theo tỷ lệ yêu cầu, ngân sách lỗi được tính trên số yêu cầu trong phạm vi đo. Hai cách tính này không giống nhau. Ví dụ, 0,1% của 30 ngày là khoảng 43,2 phút, nhưng con số này chỉ diễn giải được khi SLO thật sự đo tính sẵn sàng theo thời gian; không thể tự động áp dụng nó cho SLO theo yêu cầu.

Ngân sách lỗi (error budget) giúp quyết định mức rủi ro có thể chấp nhận cho thay đổi và vận hành. Khi ngân sách lỗi tiêu thụ nhanh, nhóm có thể cần giảm tốc độ phát hành, ưu tiên sửa nguyên nhân gây lỗi hoặc bổ sung năng lực. Một bài kiểm thử ngắn có thể xác minh hành vi trong một kịch bản, nhưng không tự chứng minh SLO theo tháng; cần kết hợp kiểm thử với quan sát vận hành liên tục.

## 4. Viết yêu cầu độ tin cậy có tiêu chí đạt/rớt

Một yêu cầu tốt có thể được chuyển thành kịch bản kiểm thử mà không cần người viết giải thích thêm ý nghĩa của các từ như “nhanh”, “ổn định” hoặc “không mất dữ liệu”.

Có thể dùng cấu trúc:

> Trong **[điều kiện và phạm vi]**, khi **[tác nhân hoặc sự kiện]**, hệ thống phải **[hành vi/kết quả đo được]** trong **[ngưỡng và cửa sổ thời gian]**, đồng thời bảo toàn **[bất biến nghiệp vụ/dữ liệu]**. Kết quả được xác minh bằng **[SLI và nguồn bằng chứng]**.

Mỗi yêu cầu nên nêu:

- **Điều kiện kích hoạt:** tải, thời điểm, trạng thái phụ thuộc hoặc sự cố.
- **Hành vi mong đợi:** tiếp tục xử lý, từ chối có kiểm soát, xếp hàng, chuyển vùng hoặc phục hồi.
- **Ngưỡng:** độ trễ, tỷ lệ lỗi, thời gian khôi phục, lượng dữ liệu mất tối đa hoặc giới hạn backlog.
- **Phạm vi:** dịch vụ, hành trình, vùng, dữ liệu và nhóm người dùng.
- **Bằng chứng:** metric, log, trace, sự kiện failover, kết quả đối soát hoặc dấu thời gian.

### Ví dụ yêu cầu cho hành trình đặt hàng

Các con số dưới đây chỉ minh họa cách viết và cần được chủ nghiệp vụ cùng nhóm vận hành phê duyệt trước khi dùng làm tiêu chí thật.

| ID | Yêu cầu có thể kiểm chứng | Cách xác minh |
|---|---|---|
| REL-01 | Ở tải 400 yêu cầu tạo đơn hợp lệ/giây trong 30 phút, p95 thời gian phản hồi không vượt quá 1,5 giây, p99 không vượt quá 3 giây và tỷ lệ yêu cầu thành công đạt ít nhất 99,9%. | Tạo tải có kiểm soát; thu thập latency histogram, số yêu cầu và kết quả nghiệp vụ. |
| REL-02 | Khi cổng thanh toán timeout, hệ thống không xác nhận đơn đã thanh toán nếu chưa có kết quả xác thực; yêu cầu được chuyển sang trạng thái có thể tra cứu hoặc xử lý lại an toàn. | Mô phỏng timeout và phản hồi đến muộn; kiểm tra trạng thái đơn, trạng thái thanh toán và log tương quan. |
| REL-03 | Gửi lại cùng một yêu cầu tạo đơn với cùng khóa idempotency không tạo thêm đơn hoặc khoản thu trùng. | Phát lại yêu cầu tuần tự và đồng thời; đối chiếu số đơn và giao dịch thanh toán. |
| REL-04 | Sau sự cố làm mất khả năng phục vụ của vùng chính, chức năng tra cứu và tiếp nhận đơn tối thiểu được khôi phục trong 15 phút; dữ liệu giao dịch đã xác nhận bị mất không quá 1 phút dữ liệu. | Diễn tập failover; đo RTO/RPO và đối soát dữ liệu trước/sau phục hồi. |
| REL-05 | Trong bài chạy liên tục 8 giờ ở tải đại diện, độ trễ và tỷ lệ lỗi không suy giảm vượt ngưỡng đã đặt; bộ nhớ, kết nối và backlog không tăng mất kiểm soát. | So sánh các cửa sổ đo theo thời gian; kiểm tra xu hướng tài nguyên và hàng đợi. |

Không phải mọi yêu cầu đều cần cùng một loại phép đo. REL-01 cần số liệu tải và latency; REL-03 cần đối soát dữ liệu; REL-04 cần mốc thời gian và kiểm tra phục hồi. Chọn bằng chứng theo điều cần chứng minh.

## 5. Từ yêu cầu suy ra rủi ro và kịch bản kiểm thử

Rủi ro mô tả cách một điều kiện có thể khiến yêu cầu không đạt, cùng hậu quả đối với nghiệp vụ. Không nên dừng ở tên lỗi kỹ thuật như “database down”; hãy nêu tác động và hành vi có thể quan sát.

| Rủi ro | Tình huống cần xem xét | Hành vi cần quan sát |
|---|---|---|
| Phụ thuộc không khả dụng | API thanh toán, cơ sở dữ liệu hoặc message broker timeout, trả lỗi hay mất kết nối | Timeout có giới hạn, retry có kiểm soát, circuit breaker, thông báo lỗi rõ ràng, không tạo giao dịch sai |
| Retry gây khuếch đại tải | Nhiều lớp cùng retry khi phụ thuộc chậm | Số lần retry hữu hạn, backoff có jitter, không tạo retry storm |
| Quá tải | Burst traffic, tăng concurrency, cạn connection pool hoặc queue tăng nhanh | Hệ thống giới hạn tải, từ chối có kiểm soát, giữ được chức năng trọng yếu và phục hồi khi tải giảm |
| Suy giảm theo thời gian | Rò rỉ bộ nhớ, rò rỉ kết nối, tác vụ nền bị dồn hoặc log chiếm hết đĩa | Tài nguyên ổn định hoặc có giới hạn; cảnh báo xuất hiện trước khi dịch vụ mất khả năng phục vụ |
| Failover sai | Replica trễ, bầu chọn leader lỗi hoặc hai node cùng nhận quyền ghi | Chỉ một nơi có quyền ghi hợp lệ; dữ liệu không bị ghi đè hoặc phân nhánh ngoài quy tắc |
| Mất hoặc sai lệch dữ liệu | Giao dịch đã xác nhận nhưng chưa được sao chép; phát lại sự kiện sau phục hồi | Bản ghi được đối soát, không mất vượt RPO, không nhân đôi tác dụng nghiệp vụ |
| Phục hồi không đầy đủ | API đã mở lại nhưng hàng đợi, tác vụ nền hoặc dữ liệu tham chiếu chưa đồng bộ | Hành trình nghiệp vụ thật sự hoàn tất; backlog được xử lý và dữ liệu nhất quán trở lại |

Tạo liên kết truy vết giữa yêu cầu, rủi ro và phép thử. Một yêu cầu trọng yếu có thể cần nhiều kịch bản; một kịch bản cũng có thể cung cấp bằng chứng cho nhiều yêu cầu. Tuy nhiên, mỗi tiêu chí đạt/rớt phải chỉ rõ nó đang chứng minh yêu cầu nào.

## 6. Chọn loại kiểm thử theo rủi ro

### Kiểm thử lỗi phụ thuộc

Liệt kê phụ thuộc theo từng hành trình, sau đó xác định lỗi có thể xảy ra và phản ứng mong đợi. Với mỗi phụ thuộc, xem xét:

- Timeout hoặc phản hồi chậm.
- Phản hồi lỗi có thể phục hồi và lỗi không thể phục hồi.
- Mất kết nối trong lúc đang xử lý.
- Phản hồi đến sau khi ứng dụng đã hết thời gian chờ.
- Dịch vụ phục hồi nhưng backlog vẫn còn.
- Một phụ thuộc hoạt động chập chờn thay vì hỏng hoàn toàn.

Kiểm tra timeout ở từng lớp và tổng thời gian chờ của hành trình. Nếu ứng dụng, gateway và thư viện đều retry độc lập, số lần gọi thực tế có thể lớn hơn dự kiến. Retry cần giới hạn số lần, có backoff phù hợp và tránh đồng loạt gửi lại. Với thao tác ghi, cần cơ chế idempotency hoặc một quy tắc tương đương để retry không nhân đôi tác dụng.

Nếu nghiệp vụ cho phép chế độ suy giảm, hãy xác định rõ chức năng nào tiếp tục. Ví dụ, khi dịch vụ gợi ý sản phẩm không khả dụng, người mua vẫn có thể xem và đặt hàng; khi cổng thanh toán chưa xác nhận kết quả, hệ thống có thể giữ đơn ở trạng thái chờ xác minh thay vì báo đã thanh toán.

### Kiểm thử tải, quá tải và khả năng chịu áp lực

Không chỉ kiểm tra hệ thống có xử lý được tải mục tiêu hay không. Cần xác định hành vi khi tải tiến sát hoặc vượt năng lực.

- **Load test:** kiểm tra hành vi ở tải dự kiến và tải đỉnh.
- **Stress test:** tăng tải vượt mức dự kiến để tìm điểm suy giảm hoặc giới hạn.
- **Spike test:** tạo thay đổi tải đột ngột để đánh giá khả năng hấp thụ burst và co giãn tài nguyên.
- **Soak/endurance test:** duy trì tải đại diện trong thời gian dài để phát hiện suy giảm tích lũy.

Trong các bài kiểm thử, theo dõi đồng thời thông lượng, tỷ lệ lỗi, p95/p99, CPU, bộ nhớ, số kết nối, độ dài hàng đợi, tốc độ xử lý backlog và thời gian autoscaling. Khi quá tải, hệ thống nên có hành vi có giới hạn: backpressure, rate limit, admission control hoặc từ chối có kiểm soát. Một hệ thống trả lời mọi yêu cầu bằng timeout kéo dài có thể tệ hơn hệ thống từ chối sớm với lỗi có thể xử lý.

Đặt tiêu chí phục hồi sau tải: khi lưu lượng trở lại bình thường, độ trễ, tỷ lệ lỗi và backlog phải trở về ngưỡng chấp nhận trong khoảng thời gian đã định. Nếu backlog tiếp tục tăng sau khi tải giảm, năng lực xử lý nền có thể không đủ.

### Kiểm thử chạy dài hạn

Chạy dài hạn nhằm phát hiện lỗi tích lũy mà bài kiểm thử ngắn thường bỏ sót. Chọn thời lượng dựa trên rủi ro và chu kỳ hoạt động, không chỉ chọn một con số tùy ý. Nếu hệ thống có tác vụ theo giờ, theo ngày hoặc quy trình xoay vòng khóa/chứng chỉ, bài kiểm thử cần bao phủ các chu kỳ có liên quan hoặc kiểm tra chúng bằng kịch bản riêng.

Theo dõi xu hướng thay vì chỉ xem giá trị tại thời điểm kết thúc:

- Bộ nhớ sau khi ứng dụng đã ổn định và qua nhiều chu kỳ garbage collection.
- Số kết nối mở, kết nối nhàn rỗi và connection pool.
- File descriptor, thread, worker và tài nguyên hệ điều hành.
- Kích thước hàng đợi, backlog và tuổi của thông điệp cũ nhất.
- Tốc độ ghi log, dung lượng đĩa và tác vụ dọn dẹp.
- Độ trễ, tỷ lệ lỗi và thông lượng theo từng cửa sổ thời gian.
- Tác vụ định kỳ, lịch backup, token hoặc chứng chỉ sắp hết hạn nếu nằm trong phạm vi.

Cần có giai đoạn warm-up và tải ổn định để phân biệt dao động khởi động với xu hướng suy giảm. Lưu lại cấu hình, dữ liệu đầu vào, phiên bản và thời điểm bắt đầu/kết thúc để có thể lặp lại phép thử.

### Fault injection có kiểm soát

Fault injection chủ động tạo lỗi để xác minh hệ thống phản ứng đúng với yêu cầu. Có thể bắt đầu bằng một lỗi đơn lẻ, chẳng hạn làm một instance dừng, thêm độ trễ vào một phụ thuộc, làm gián đoạn kết nối trong thời gian giới hạn hoặc mô phỏng phản hồi lỗi từ dịch vụ ngoài.

Một thí nghiệm nên xác định trước:

1. Giả thuyết: hành vi nào được kỳ vọng khi lỗi xảy ra?
2. Phạm vi: thành phần, vùng, nhóm request và dữ liệu nào bị ảnh hưởng?
3. Tín hiệu: metric, log, trace và cảnh báo nào sẽ chứng minh hành vi?
4. Tiêu chí dừng: ngưỡng lỗi, độ trễ hoặc tác động nào buộc phải hủy thí nghiệm?
5. Phục hồi: cách loại bỏ lỗi, xác nhận hệ thống ổn định và đối soát dữ liệu.

Thực hiện trong môi trường thử nghiệm phù hợp với mức độ rủi ro. Nếu thử nghiệm trên môi trường đang phục vụ người dùng, phải có phạm vi giới hạn, giám sát trực tiếp, cơ chế dừng và quy trình vận hành đã được phê duyệt. Không tạo lỗi phá hủy dữ liệu hoặc làm gián đoạn diện rộng khi chưa có phương án khôi phục được kiểm chứng.

### Kiểm thử failover và khôi phục

Failover kiểm tra việc chuyển hoạt động sang thành phần hoặc vùng dự phòng khi thành phần chính gặp sự cố. Phải kiểm tra toàn bộ hành trình sau chuyển đổi, không chỉ xác nhận node dự phòng đã được bật.

Các điểm cần xác minh:

- Cơ chế phát hiện lỗi và quyết định chuyển đổi có hoạt động đúng không?
- Node hoặc vùng mới có đủ cấu hình, quyền truy cập, secret và năng lực phục vụ không?
- Có ngăn được hai node cùng nhận quyền ghi (split-brain) không?
- Kết nối, session, cache và consumer có được tái lập đúng không?
- Yêu cầu đang xử lý dở được hoàn tất, từ chối hoặc phát lại theo quy tắc nào?
- Khi vùng chính phục hồi, quá trình failback có gây mất dữ liệu hoặc gián đoạn lần nữa không?

Phân biệt thời gian phát hiện sự cố, thời gian quyết định failover, thời gian chuyển hướng và thời gian khôi phục chức năng nghiệp vụ. Tổng thời gian người dùng không thể thực hiện hành trình là thước đo quan trọng hơn việc chỉ đo thời gian một thành phần khởi động.

### Kiểm thử tính nhất quán và độ bền dữ liệu

Chuyển kỳ vọng nghiệp vụ thành các bất biến có thể đối soát. Ví dụ:

- Một khóa idempotency chỉ tạo tối đa một tác dụng nghiệp vụ.
- Đơn đã xác nhận thanh toán phải có tham chiếu giao dịch tương ứng.
- Tổng số lượng tồn kho không được giảm hai lần do một sự kiện bị phát lại.
- Sự kiện đã được xác nhận xử lý phải có trạng thái cuối cùng có thể truy vết.
- Bản ghi đã được xác nhận lưu không được biến mất sau failover, trừ phần mất mát nằm trong RPO đã thống nhất.

Nếu hệ thống dùng eventual consistency, cần nêu rõ độ trễ hội tụ chấp nhận được và hành vi người dùng trong thời gian dữ liệu chưa đồng bộ. Các thuộc tính như read-your-writes, thứ tự sự kiện hoặc monotonic reads chỉ nên được yêu cầu khi nghiệp vụ cần chúng. Không thể dùng câu “dữ liệu phải nhất quán” để thay thế định nghĩa cụ thể về bản ghi, thứ tự và thời hạn hội tụ.

Tạo dữ liệu kiểm thử có định danh, ghi nhận trạng thái trước sự cố, thực hiện thao tác đồng thời hoặc phát lại sự kiện, sau đó đối chiếu trạng thái ở các nguồn liên quan. Kiểm tra cả trường hợp phản hồi thành công đến muộn, client retry và consumer xử lý lại thông điệp.

## 7. Đặt RTO/RPO và xác minh bằng chứng phục hồi

**RTO (Recovery Time Objective)** là khoảng thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng đã xác định sau sự cố. **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường được diễn đạt thành khoảng thời gian dữ liệu trước sự cố.

Hai mục tiêu này trả lời hai câu hỏi khác nhau:

- RTO: mất bao lâu để khôi phục chức năng cần thiết?
- RPO: có thể phải khôi phục về thời điểm dữ liệu nào, và lượng dữ liệu phát sinh sau thời điểm đó tối đa là bao nhiêu?

Ví dụ, RTO 15 phút và RPO 1 phút có nghĩa là chức năng thuộc phạm vi đã định phải hoạt động trở lại trong 15 phút, đồng thời dữ liệu bị mất do khôi phục không vượt quá khoảng dữ liệu 1 phút theo cách đo đã thống nhất. Đây là mục tiêu ví dụ, không phải giá trị mặc định cho mọi hệ thống.

### Xác định mốc đo

Trước diễn tập, thống nhất cách đánh dấu thời gian:

- **Mốc bắt đầu:** thời điểm sự cố thực sự làm chức năng không đáp ứng điều kiện phục vụ, hoặc mốc phát hiện sự cố theo định nghĩa đã thống nhất.
- **Mốc kết thúc RTO:** thời điểm chức năng tối thiểu đã phục vụ được giao dịch kiểm tra thành công, dữ liệu cần thiết truy cập được và các kiểm tra sức khỏe liên quan đạt yêu cầu.
- **Mốc dữ liệu phục hồi:** thời điểm mới nhất mà dữ liệu đã được phục hồi và xác minh đầy đủ.
- **Phạm vi RPO:** loại dữ liệu và giao dịch được tính, chẳng hạn giao dịch đã được hệ thống xác nhận với người dùng.

Không nên tuyên bố RTO đạt chỉ vì máy chủ đã khởi động hoặc health check trả về thành công. Hãy thực hiện một hành trình nghiệp vụ thật bằng dữ liệu kiểm thử để xác nhận chức năng đã trở lại.

### Đo RPO bằng đối soát

Trước khi gây lỗi, ghi nhận định danh và thời điểm của các giao dịch kiểm thử đã được xác nhận. Sau khi phục hồi:

1. Đọc lại các giao dịch đã xác nhận trước sự cố.
2. Xác định giao dịch mới nhất còn tồn tại và nhất quán.
3. Đối chiếu giao dịch thiếu, giao dịch trùng và giao dịch có trạng thái không rõ.
4. Tính khoảng dữ liệu bị mất theo quy tắc RPO đã thống nhất.
5. Kiểm tra các sự kiện hoặc tác vụ phụ thuộc có được phát lại an toàn không.

Nếu hệ thống trả lời người dùng rằng giao dịch đã được chấp nhận, yêu cầu phải định nghĩa rõ dữ liệu đó có nằm trong cam kết RPO hay không. Nếu không làm rõ thời điểm xác nhận, phép đo RPO có thể cho kết quả đẹp nhưng không phản ánh rủi ro thật đối với người dùng.

### Kiểm tra sau phục hồi

Khôi phục hạ tầng không đồng nghĩa khôi phục nghiệp vụ. Sau failover hoặc restore, cần kiểm tra:

- API và luồng nghiệp vụ trọng yếu thực hiện được giao dịch thử.
- Dữ liệu giữa cơ sở dữ liệu, hàng đợi và dịch vụ phụ trợ được đối soát.
- Backlog được xử lý với tốc độ đủ để không kéo dài trạng thái suy giảm.
- Không có giao dịch trùng do phát lại.
- Cảnh báo và dashboard phản ánh đúng trạng thái phục hồi.
- Quá trình failback, nếu có, giữ được dữ liệu phát sinh trong thời gian chạy ở môi trường dự phòng.

Bằng chứng RTO/RPO nên gồm timeline sự cố, sự kiện failover/restore, metric phục hồi, danh sách giao dịch đối soát, kết quả kiểm tra nghiệp vụ và sai lệch còn tồn tại.

## 8. Tổ chức ma trận truy vết và bộ tiêu chí nghiệm thu

Dùng ma trận truy vết để bảo đảm mỗi kỳ vọng quan trọng đều có phép đo và bằng chứng. Một dòng có thể đại diện cho một yêu cầu hoặc một điều kiện kiểm thử.

| Yêu cầu | Rủi ro | Kịch bản | SLI/tiêu chí | Bằng chứng |
|---|---|---|---|---|
| REL-01: độ trễ và tỷ lệ thành công ở tải mục tiêu | Quá tải hoặc cạn pool | Tăng tải đến mức mục tiêu rồi duy trì ổn định | p95, p99, tỷ lệ lỗi, thông lượng | Báo cáo tải, metric và trace |
| REL-02: xử lý an toàn khi thanh toán timeout | Phản hồi không rõ ràng, retry gây giao dịch trùng | Làm phụ thuộc timeout rồi trả kết quả muộn | Trạng thái đơn hợp lệ, không thu trùng | Log tương quan và đối soát giao dịch |
| REL-04: khôi phục sau mất vùng | Failover chậm hoặc dữ liệu replica bị trễ | Gây mất vùng chính và chuyển sang vùng dự phòng | RTO, RPO và hành trình tối thiểu hoạt động | Timeline, sự kiện chuyển vùng và dữ liệu đối soát |
| REL-05: ổn định khi chạy lâu | Rò rỉ tài nguyên hoặc backlog tích lũy | Chạy tải đại diện qua các chu kỳ cần thiết | Xu hướng tài nguyên, latency, error rate và backlog | Dashboard theo thời gian và cấu hình bài chạy |

Mỗi test case nên có cấu trúc đủ để người khác chạy lại:

- Mã yêu cầu và rủi ro liên quan.
- Mục tiêu và giả thuyết cần xác minh.
- Điều kiện tiên quyết, phiên bản, cấu hình và dữ liệu.
- Mô hình tải hoặc cách tạo lỗi.
- Các bước thực hiện và thời lượng.
- SLI, ngưỡng đạt/rớt và cửa sổ đánh giá.
- Cách thu thập bằng chứng.
- Cách dọn dẹp, phục hồi và đối soát sau phép thử.

Bằng chứng nên cho phép truy nguyên từ kết quả về lần chạy cụ thể. Tối thiểu hãy lưu thời điểm, phiên bản ứng dụng, cấu hình môi trường, đặc tính tải, mã kịch bản, sự kiện fault injection và liên kết tới metric/log/trace. Với kiểm thử dữ liệu, lưu số lượng và định danh bản ghi trước/sau theo chính sách bảo vệ dữ liệu của dự án.

### Tiêu chí nghiệm thu

Có thể xem một nhóm yêu cầu đã được kiểm chứng khi:

- Điều kiện thử nghiệm phù hợp với phạm vi yêu cầu.
- SLI được tính đúng và có dữ liệu đủ tin cậy.
- Các ngưỡng định lượng đạt trong cửa sổ đánh giá đã nêu.
- Hành vi khi phụ thuộc lỗi, quá tải hoặc failover khớp với yêu cầu.
- Bất biến dữ liệu được giữ hoặc sai lệch nằm trong giới hạn đã phê duyệt.
- RTO/RPO được đo từ các mốc đã thống nhất và có bằng chứng đối soát.
- Các lỗi còn tồn tại được ghi nhận cùng mức độ ảnh hưởng và quyết định xử lý.

Một lần chạy đạt không chứng minh mọi tình huống đều an toàn. Báo cáo cần nêu rõ phạm vi đã thử, điều kiện chưa thử và giới hạn của kết luận. Những rủi ro chưa có phép thử hoặc chưa có bằng chứng phải tiếp tục được theo dõi như khoảng trống kiểm chứng.

## 9. Những lỗi thường gặp khi viết yêu cầu

**Dùng từ định tính mà không có ngưỡng.** “Nhanh”, “ổn định” và “khả dụng cao” không tạo ra tiêu chí đạt/rớt. Hãy gắn chúng với SLI, ngưỡng và cửa sổ đo.

**Chỉ đo hạ tầng.** CPU thấp hoặc pod còn chạy không chứng minh người dùng hoàn thành được giao dịch. Đo hành trình nghiệp vụ và kết quả dữ liệu cùng với chỉ số hạ tầng.

**Dùng trung bình để đại diện cho mọi người dùng.** Giá trị trung bình có thể che giấu độ trễ rất cao ở một phần nhỏ request. Chọn percentile và phân nhóm phù hợp.

**Không định nghĩa mẫu số của tỷ lệ thành công.** Hai dashboard có thể đưa ra hai tỷ lệ khác nhau nếu cách tính timeout, retry, request không hợp lệ hoặc lỗi gateway khác nhau. Ghi rõ quy tắc trước khi chạy thử.

**Đặt RTO/RPO mà không định nghĩa dữ liệu và chức năng.** “Hệ thống phục hồi trong 15 phút” không cho biết chức năng nào hoạt động và dữ liệu nào phải còn. Định nghĩa phạm vi tối thiểu, mốc đo và cách đối soát.

**Chỉ kiểm tra failover ở mức tiến trình.** Node dự phòng hoạt động nhưng giao dịch vẫn lỗi, hàng đợi bị kẹt hoặc dữ liệu sai thì dịch vụ chưa phục hồi theo yêu cầu nghiệp vụ.

**Chạy soak test nhưng không theo dõi xu hướng.** Một snapshot cuối bài chạy không đủ để phát hiện rò rỉ hoặc backlog tăng dần. So sánh các cửa sổ thời gian và theo dõi tốc độ thay đổi tài nguyên.

**Không quy định hành vi khi lỗi.** Nếu yêu cầu chỉ ghi “dịch vụ phụ thuộc phải luôn sẵn sàng”, nhóm không biết có được phép dùng fallback, xếp hàng hay trả trạng thái chờ hay không. Mô tả rõ hành vi mong đợi khi phụ thuộc suy giảm.

## 10. Checklist trước khi chuyển yêu cầu sang thiết kế kiểm thử

- [ ] Hành trình nghiệp vụ và tác động khi thất bại đã được xác định.
- [ ] Phạm vi người dùng, vùng, dữ liệu, tải và thời gian đã được nêu.
- [ ] Mỗi yêu cầu trọng yếu có SLI phù hợp, mục tiêu và quy tắc tính.
- [ ] Điều kiện bình thường, biên và lỗi được phân biệt.
- [ ] Rủi ro phụ thuộc, quá tải, suy giảm dài hạn, failover và sai lệch dữ liệu đã được xem xét.
- [ ] Hành vi retry, timeout, idempotency và chế độ suy giảm được mô tả khi có liên quan.
- [ ] RTO/RPO có phạm vi, mốc đo và phương pháp đối soát rõ ràng.
- [ ] Mỗi yêu cầu có kịch bản kiểm thử, tiêu chí đạt/rớt và bằng chứng dự kiến.
- [ ] Các giả định, giới hạn và rủi ro chưa được kiểm chứng được ghi lại.

Khi các mục trên đã rõ, nhóm có thể chuyển từ kỳ vọng nghiệp vụ sang bộ kịch bản kiểm thử độ tin cậy có thể lặp lại và đánh giá được. Kết quả kiểm thử khi đó cho biết hệ thống đáp ứng yêu cầu trong điều kiện nào, còn rủi ro nào chưa được xử lý và bằng chứng nào hỗ trợ quyết định phát hành hoặc cải thiện vận hành.
