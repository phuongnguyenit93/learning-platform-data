# Lộ trình từ mục tiêu dịch vụ đến bằng chứng chịu lỗi và phục hồi

Kiểm thử độ tin cậy xác minh rằng một dịch vụ vẫn đáp ứng cam kết với người dùng khi vận hành lâu dài, chịu tải cao, mất một phần phụ thuộc hoặc phải chuyển sang hệ thống dự phòng. Kết quả cần trả lời được ba câu hỏi: dịch vụ phải duy trì điều gì, hệ thống thực sự phản ứng ra sao khi có sự cố, và bằng chứng nào chứng minh dịch vụ cùng dữ liệu đã phục hồi trong giới hạn đã cam kết.

Trong phạm vi kiểm thử xác thực (validation testing), kiểm thử độ tin cậy kết nối mục tiêu dịch vụ với các tình huống có thể làm suy giảm dịch vụ. Công việc bao gồm xác định SLI/SLO, tạo tải ổn định trong thời gian dài, chủ động gây lỗi có kiểm soát, kiểm tra quá tải và failover, rồi xác minh tính nhất quán dữ liệu cũng như khả năng khôi phục theo RTO/RPO.

## 1. Độ tin cậy được nhìn từ hành vi của dịch vụ

Độ tin cậy là khả năng dịch vụ thực hiện đúng chức năng đã cam kết trong những điều kiện vận hành xác định và trong khoảng thời gian cần thiết. Một dịch vụ vẫn trả về HTTP 200 nhưng ghi sai dữ liệu, trả dữ liệu cũ ngoài giới hạn cho phép hoặc không thể xử lý giao dịch quan trọng thì chưa thể xem là đáng tin cậy.

Khi lập kế hoạch kiểm thử, cần phân biệt một số khía cạnh liên quan:

- **Availability (tính sẵn sàng):** người dùng có thể sử dụng chức năng trong khoảng thời gian cần thiết hay không.
- **Correctness (tính đúng đắn):** kết quả và trạng thái dữ liệu có thỏa mãn quy tắc nghiệp vụ hay không.
- **Durability (tính bền vững):** dữ liệu đã được xác nhận ghi có còn tồn tại sau lỗi tiến trình, máy chủ hoặc vùng triển khai hay không.
- **Resilience (khả năng chống chịu):** dịch vụ có tiếp tục cung cấp chức năng thiết yếu, giới hạn tác động và phục hồi khi thành phần gặp lỗi hay không.
- **Recoverability (khả năng khôi phục):** dịch vụ và dữ liệu có thể được đưa về trạng thái sử dụng được trong mục tiêu thời gian và mức mất dữ liệu cho phép hay không.

Các khía cạnh này liên hệ với nhau nhưng không thay thế cho nhau. Ví dụ, chuyển lưu lượng sang máy chủ dự phòng có thể khôi phục availability, trong khi dữ liệu chưa đồng bộ trên máy chủ đó vẫn có thể làm mất các giao dịch vừa được xác nhận. Vì vậy, mỗi bài kiểm thử phải nêu rõ cả hành vi dịch vụ lẫn điều kiện dữ liệu cần được bảo toàn.

## 2. Chuyển mục tiêu dịch vụ thành SLI và SLO

**SLI (Service Level Indicator)** là chỉ số đo một khía cạnh của trải nghiệm hoặc kết quả dịch vụ. **SLO (Service Level Objective)** là mục tiêu định lượng áp dụng cho SLI trong một cửa sổ thời gian. SLI cho biết đang đo điều gì; SLO cho biết mức nào được xem là đạt.

Nên bắt đầu từ hành trình người dùng và các chức năng quan trọng, sau đó chọn chỉ số có thể đo được từ góc nhìn phù hợp. Một số ví dụ:

| Khía cạnh | SLI có thể dùng | Cách diễn giải |
|---|---|---|
| Sẵn sàng | Số yêu cầu hợp lệ thành công / tổng yêu cầu hợp lệ | Phản ánh tỷ lệ yêu cầu được phục vụ thành công |
| Độ trễ | Số yêu cầu hoàn tất dưới ngưỡng / tổng yêu cầu hợp lệ | Đo tỷ lệ người dùng nhận phản hồi trong thời hạn |
| Tính đúng đắn | Số giao dịch thỏa bất biến nghiệp vụ / tổng giao dịch được kiểm tra | Phát hiện phản hồi thành công nhưng kết quả sai |
| Tính bền vững | Số bản ghi đã xác nhận vẫn tồn tại sau phục hồi / tổng bản ghi đã xác nhận | Kiểm tra dữ liệu đã cam kết không bị mất |
| Khả năng phục hồi | Thời gian từ lúc gián đoạn đến khi đạt lại điều kiện phục vụ | So sánh với mục tiêu RTO |
| Độ mới dữ liệu | Độ trễ sao chép hoặc tuổi của dữ liệu đọc được | Kiểm tra giới hạn dữ liệu cũ mà người dùng chấp nhận |

Một SLI cần có định nghĩa rõ ràng: nguồn đo, phạm vi yêu cầu, cách xử lý timeout, phép đo theo thời điểm hay theo yêu cầu, và những trường hợp được loại khỏi mẫu số. Chẳng hạn, chỉ loại yêu cầu đầu vào sai định dạng khỏi phép đo availability khi hợp đồng dịch vụ quy định rõ điều đó. Nếu không, nhóm vận hành có thể vô tình làm đẹp chỉ số bằng cách loại bỏ những lỗi mà người dùng vẫn gặp.

SLO phải đi kèm cửa sổ đánh giá và ngưỡng cụ thể. Ví dụ minh họa: mục tiêu availability 99,9% trong cửa sổ 30 ngày. Với SLI đo theo thời gian, mức lỗi cho phép tương ứng là 0,1%, tức khoảng 43,2 phút trong 30 ngày. Đây là cách quy đổi cho SLI theo thời gian; nếu SLI tính trên số yêu cầu thì ngân sách lỗi phải được tính trên số yêu cầu trong mẫu, không thể tự động đổi thành số phút.

Phần chênh lệch giữa mức hoàn hảo và SLO được gọi là **error budget (ngân sách lỗi)**. Nó giúp nhóm xác định mức suy giảm có thể chấp nhận trong cửa sổ đã chọn. Kiểm thử độ tin cậy nên xác minh rằng các tình huống lỗi dự kiến không làm tiêu thụ ngân sách vượt giới hạn, đồng thời không che giấu lỗi chức năng hoặc lỗi dữ liệu phía sau một chỉ số availability tốt.

Trước khi chạy thử, hãy ghi lại:

1. Chức năng và nhóm người dùng thuộc phạm vi đo.
2. SLI, công thức, nguồn dữ liệu và cửa sổ đo.
3. SLO và ngưỡng cảnh báo hoặc ngưỡng dừng.
4. Hành vi tối thiểu phải được duy trì khi có sự cố.
5. Cách xác định một giao dịch đã được chấp nhận, đã hoàn tất hoặc có thể thử lại an toàn.

## 3. Thiết lập trạng thái ổn định và đường cơ sở

Một phép thử chịu lỗi chỉ có ý nghĩa khi biết hệ thống hoạt động bình thường như thế nào. Trước khi gây lỗi, hãy tạo tải đại diện và quan sát dịch vụ đủ lâu để xác định đường cơ sở (baseline).

Mô hình tải nên mô tả cả lưu lượng lẫn loại công việc: tỷ lệ đọc/ghi, kích thước yêu cầu, số phiên đồng thời, phân bố khóa dữ liệu, tác vụ nền, thời điểm tăng tải và các luồng nghiệp vụ quan trọng. Tải trung bình đơn giản có thể bỏ sót tình huống một tenant lớn, một khóa nóng hoặc một loại truy vấn tiêu tốn tài nguyên bất thường.

Trong thời gian lấy baseline, thu thập tối thiểu:

- Tỷ lệ yêu cầu thành công, timeout và lỗi theo loại.
- Độ trễ theo phân vị (ví dụ p50, p95, p99) và tỷ lệ yêu cầu vượt ngưỡng.
- Throughput, số yêu cầu đang chờ và độ sâu hàng đợi.
- CPU, bộ nhớ, bộ nhớ heap, dung lượng đĩa, I/O và kết nối mạng.
- Số kết nối đang dùng, kết nối chờ, thread, worker và connection pool.
- Độ trễ phụ thuộc, lỗi gọi phụ thuộc, replication lag và trạng thái hàng đợi.
- Các chỉ số nghiệp vụ như giao dịch hoàn tất, giao dịch trùng và bản ghi bị từ chối.

Dùng dashboard, log và trace có cùng mốc thời gian để đối chiếu. Nếu đồng hồ giữa các máy lệch nhau, rất khó chứng minh thứ tự xảy ra của lỗi, chuyển vùng và phục hồi dữ liệu. Nên đồng bộ thời gian và gắn mã tương quan (correlation ID) cho các luồng giao dịch được chọn.

## 4. Kiểm thử chạy dài hạn (soak test)

Soak test giữ hệ thống ở một mức tải xác định trong thời gian dài để tìm lỗi chỉ xuất hiện sau nhiều chu kỳ vận hành. Mục tiêu không chỉ là xác nhận dịch vụ chịu được tải tại một thời điểm, mà còn phát hiện tài nguyên tăng dần, tác vụ tích tụ hoặc hành vi suy giảm theo thời gian.

Các dạng vấn đề thường gặp gồm:

- Rò rỉ bộ nhớ hoặc đối tượng không được giải phóng.
- Connection pool, thread pool hoặc file descriptor tăng đến giới hạn.
- Hàng đợi nền tích tụ nhanh hơn tốc độ xử lý.
- Log, file tạm, cache hoặc dữ liệu trung gian chiếm dần dung lượng.
- Scheduled job, compaction, rotation hoặc tác vụ bảo trì gây đột biến.
- Token, session, chứng chỉ hoặc cache hết hạn sau một khoảng thời gian.
- Deadlock, lock contention hoặc suy giảm hiệu năng do dữ liệu tăng.
- Replication lag kéo dài dù lưu lượng đầu vào không đổi.

Một kịch bản soak test nên mô tả tải mục tiêu, thời lượng, dữ liệu thử, cách làm nóng hệ thống, chu kỳ tác vụ nền và các chỉ số phải theo dõi. Có thể chia thời gian chạy thành các giai đoạn: warm-up, tải ổn định, các chu kỳ tác vụ định kỳ và giai đoạn giảm tải để quan sát quá trình giải phóng tài nguyên.

Điều kiện đạt không nên chỉ là “không có tiến trình bị dừng”. Ví dụ, hệ thống có thể được xem là đạt khi tỷ lệ yêu cầu và độ trễ vẫn trong SLO, hàng đợi không tăng không kiểm soát, bộ nhớ sau các chu kỳ thu gom không tăng đều theo thời gian, dung lượng đĩa còn trong giới hạn và không có giao dịch bị mất hoặc lặp ngoài quy tắc.

Nếu thấy mức sử dụng tài nguyên tăng, cần phân biệt tăng trưởng hợp lệ theo dữ liệu với rò rỉ. So sánh nhiều cửa sổ cùng tải, kiểm tra số lượng đối tượng hoặc kết nối đang mở, và quan sát xem tài nguyên có trở về mức ổn định sau khi giảm tải hay không.

## 5. Fault injection: kiểm tra giả thuyết chịu lỗi

Fault injection là việc chủ động đưa một lỗi có kiểm soát vào một thành phần hoặc đường phụ thuộc để quan sát phản ứng của hệ thống. Một phép thử tốt bắt đầu bằng giả thuyết có thể kiểm chứng, ví dụ:

> Khi một dịch vụ phụ thuộc phản hồi chậm hơn timeout đã cấu hình, dịch vụ chính phải giới hạn thời gian chờ, giữ được chức năng thiết yếu và không tạo ra số lần gọi lại làm quá tải thêm hệ thống phụ thuộc.

Mỗi thử nghiệm nên ghi rõ thành phần bị tác động, điều kiện trước thử, phạm vi người dùng hoặc lưu lượng ảnh hưởng, tín hiệu quan sát, hành vi mong đợi, điều kiện dừng và cách khôi phục môi trường. Chỉ tăng một yếu tố lỗi trong mỗi bước khi cần xác định nguyên nhân; sau đó mới thử phối hợp nhiều lỗi nếu mục tiêu yêu cầu.

| Lỗi được mô phỏng | Điều cần quan sát | Hành vi mong đợi |
|---|---|---|
| Phụ thuộc ngừng phản hồi | Timeout, số kết nối chờ, tỷ lệ lỗi | Kết thúc chờ trong giới hạn; trả lỗi có kiểm soát hoặc dùng chức năng dự phòng |
| Phụ thuộc tăng độ trễ | p95/p99, thread bị giữ, hàng đợi | Timeout và giới hạn đồng thời ngăn chờ lan rộng |
| Mất kết nối hoặc reset kết nối | Số lần kết nối lại, lỗi giao dịch | Kết nối được tái lập; thao tác ghi có cơ chế xác định kết quả |
| DNS hoặc service discovery lỗi | Thời gian phát hiện, cache địa chỉ, lỗi định tuyến | Dịch vụ xử lý được lỗi phân giải và phục hồi phân giải |
| Mất một node | Health check, phân phối lưu lượng, dữ liệu đang xử lý | Node lỗi được loại khỏi phục vụ; phần còn lại tiếp tục trong giới hạn |
| Mất một vùng hoặc tuyến mạng | Failover, replication lag, giao dịch đang bay | Chuyển sang đường dự phòng theo chính sách và bảo toàn dữ liệu trong RPO |

Không nên giả định mọi lỗi đều là lỗi hoàn toàn. Trong hệ thống phân tán, lỗi một phần thường khó phát hiện hơn: một dịch vụ vẫn trả lời nhưng rất chậm, một số partition không truy cập được, hoặc thao tác ghi đã hoàn tất ở phía máy chủ nhưng phản hồi bị mất trên đường truyền. Kịch bản cần kiểm tra trường hợp client không biết chắc thao tác đã thành công hay chưa.

Thử nghiệm phải có giới hạn tác động. Bắt đầu ở môi trường kiểm thử có dữ liệu và tải đại diện; dùng canary hoặc phạm vi nhỏ nếu quy trình đã cho phép thử trên hệ thống đang phục vụ. Đặt ngưỡng dừng như tỷ lệ lỗi vượt ngưỡng, mất khả năng quan sát, dữ liệu sai lệch hoặc ảnh hưởng vượt phạm vi dự kiến. Xác định trước cách tắt fault injection và xác nhận mọi thành phần đã trở về trạng thái bình thường.

## 6. Quá tải và cơ chế giới hạn suy giảm

Kiểm thử quá tải xác định điều gì xảy ra khi nhu cầu vượt năng lực xử lý hoặc khi năng lực của một phụ thuộc giảm. Mục tiêu là tìm điểm bão hòa và xác minh hệ thống suy giảm có kiểm soát, thay vì để hàng đợi, retry hoặc số kết nối tăng không giới hạn.

Các kịch bản nên tăng tải theo từng bậc, tạo đỉnh ngắn, giữ tải cao, rồi giảm tải. Thử riêng từng tài nguyên có thể là CPU, bộ nhớ, I/O, kết nối cơ sở dữ liệu, thread pool hoặc năng lực dịch vụ phụ thuộc. Cũng cần thử tải lệch, chẳng hạn nhiều yêu cầu cùng truy cập một khóa nóng, vì tổng throughput chưa chắc phản ánh điểm nghẽn cục bộ.

Quan sát những cơ chế sau:

- **Timeout:** giới hạn thời gian một yêu cầu có thể giữ tài nguyên khi chờ phụ thuộc.
- **Retry có giới hạn:** chỉ thử lại lỗi phù hợp, có giới hạn số lần và có backoff cùng jitter.
- **Circuit breaker:** tạm ngừng gọi phụ thuộc đang lỗi, cho phép hệ thống phục hồi và thử lại có kiểm soát.
- **Bulkhead:** cô lập pool hoặc tài nguyên để một luồng công việc không chiếm hết năng lực của luồng khác.
- **Backpressure:** báo cho phía gửi giảm tốc độ khi phía nhận không theo kịp.
- **Admission control và rate limiting:** từ chối hoặc trì hoãn có kiểm soát khi đã đạt giới hạn an toàn.
- **Graceful degradation:** giữ các chức năng cốt lõi, tạm giảm chức năng phụ thuộc vào tài nguyên khan hiếm.

Retry có thể làm sự cố nặng hơn nếu nhiều lớp cùng thử lại. Ví dụ, client thử ba lần, API gateway thử ba lần và service thử ba lần có thể tạo ra nhiều lần gọi tới phụ thuộc cho một yêu cầu ban đầu. Kiểm thử cần đo tổng số lần gọi, độ sâu hàng đợi và thời gian phục hồi sau khi tải giảm để phát hiện hiện tượng khuếch đại retry.

Một bài kiểm thử quá tải đạt yêu cầu khi hệ thống có điểm từ chối hoặc giới hạn rõ ràng, các chức năng ưu tiên vẫn hoạt động theo mục tiêu, tài nguyên không tăng vô hạn và dịch vụ trở lại trạng thái ổn định sau khi bỏ tải. Cần kiểm tra cả các yêu cầu bị từ chối: phản hồi phải rõ ràng, không tạo giao dịch dở dang và có thể thử lại an toàn khi hợp đồng cho phép.

## 7. Failover và chuyển đổi dự phòng

Failover là quá trình chuyển chức năng hoặc lưu lượng từ thành phần đang lỗi sang thành phần dự phòng. Có thể gặp mô hình active-passive, active-active, nhiều replica hoặc chuyển vùng. Cấu trúc khác nhau nhưng bài kiểm thử đều cần xác minh khả năng phát hiện lỗi, quyết định chuyển đổi, định tuyến lại, duy trì dữ liệu và quay về trạng thái bình thường.

Kịch bản failover nên bao gồm các bước:

1. Ghi lại baseline, trạng thái replica và các giao dịch đang chạy.
2. Gây lỗi ở node, tiến trình, kết nối hoặc vùng được chọn.
3. Ghi thời điểm lỗi bắt đầu, thời điểm hệ thống phát hiện và thời điểm bắt đầu chuyển đổi.
4. Xác minh lưu lượng được chuyển tới thành phần còn khỏe và chức năng quan trọng tiếp tục đáp ứng.
5. Kiểm tra giao dịch đang thực hiện, giao dịch được xác nhận ngay trước lỗi và các thao tác client gửi lại.
6. Đo thời gian đạt lại điều kiện phục vụ, kiểm tra dữ liệu và theo dõi độ ổn định sau failover.
7. Nếu phạm vi thử nghiệm có failback, xác minh việc chuyển về cụm ban đầu không tạo split-brain hoặc làm mất cập nhật mới.

Cần chú ý các lỗi khó thấy: health check báo khỏe dù chức năng nghiệp vụ đã hỏng; hai node cùng nghĩ mình là leader; replica được thăng cấp nhưng chưa có dữ liệu mới nhất; DNS hoặc cache định tuyến giữ địa chỉ cũ; client tiếp tục gửi tới node lỗi; hoặc quá trình failback ghi đè dữ liệu mới.

**Split-brain** xảy ra khi nhiều node cùng nhận quyền xử lý như một leader trong khi hệ thống kỳ vọng chỉ có một. Cần kiểm tra cơ chế quorum, fencing hoặc lease phù hợp với kiến trúc. Với thao tác ghi, xác minh chỉ có một nguồn có quyền chấp nhận cập nhật tại một thời điểm và các cập nhật được hòa giải theo quy tắc đã thiết kế.

Không đánh giá failover chỉ bằng việc node dự phòng đã hoạt động. Hãy đo từ góc nhìn người dùng: bao lâu yêu cầu bắt đầu thành công trở lại, tỷ lệ lỗi trong quá trình chuyển đổi, dữ liệu nào có thể đọc và ghi, và các giao dịch đang bay được xử lý ra sao.

## 8. Tính nhất quán và độ bền vững của dữ liệu

Một hệ thống có thể phục hồi tiến trình nhưng vẫn để lại dữ liệu sai. Do đó, trước thử nghiệm cần xác định các bất biến (invariants) nghiệp vụ và trạng thái được xem là đã cam kết.

Ví dụ về bất biến:

- Mỗi mã giao dịch chỉ tạo ra một kết quả ghi nhận, kể cả khi client gửi lại yêu cầu.
- Tổng số dư giữa tài khoản nguồn và đích thay đổi theo đúng quy tắc của giao dịch chuyển tiền.
- Một đơn hàng không thể vừa ở trạng thái đã hủy vừa được xác nhận hoàn tất.
- Mỗi sự kiện đã được xác nhận xử lý phải có dấu vết tương ứng trong kho dữ liệu hoặc sổ sự kiện.
- Quan hệ tham chiếu giữa bản ghi cha và bản ghi con vẫn hợp lệ sau phục hồi.

Nên tạo tập dữ liệu thử có định danh duy nhất, ghi lại các thao tác đã gửi và kết quả client quan sát được, rồi đối chiếu với trạng thái thực tế sau khi hệ thống ổn định. Phân loại kết quả thành: đã xác nhận thành công, đã xác nhận thất bại, chưa rõ kết quả vì mất phản hồi, và đã thử lại. Cách phân loại này giúp phát hiện trường hợp client gửi lại một giao dịch đã được máy chủ thực hiện.

Với hệ thống sao chép dữ liệu, đo replication lag và kiểm tra hành vi đọc trong thời gian lag. Xác định rõ mức nhất quán được cam kết: đọc sau ghi phải thấy cập nhật ngay, có thể chấp nhận dữ liệu cũ trong một khoảng thời gian, hay chỉ bảo đảm nhất quán mạnh cho một số thao tác. Không kết luận dữ liệu sai chỉ vì replica có độ trễ nếu kiến trúc cho phép eventual consistency; thay vào đó, xác minh độ trễ nằm trong giới hạn và dữ liệu cuối cùng hội tụ đúng.

Các điểm tiêm lỗi hữu ích gồm: sau khi máy chủ ghi nhưng trước khi gửi phản hồi; giữa hai bước của giao dịch; trong lúc replica đang nhận dữ liệu; ngay sau khi xác nhận ghi; và trong khi chuyển leader. Ở mỗi điểm, kiểm tra khả năng chống ghi trùng, mất cập nhật, cập nhật sai thứ tự và trạng thái giao dịch không hoàn tất.

## 9. RTO, RPO và kiểm thử khôi phục sau sự cố

**RTO (Recovery Time Objective)** là mục tiêu thời gian tối đa để khôi phục dịch vụ về mức có thể sử dụng sau sự cố. **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian giữa thời điểm sự cố và điểm dữ liệu nhất quán gần nhất có thể khôi phục.

Hai chỉ số trả lời hai câu hỏi khác nhau. Khôi phục ứng dụng trong 10 phút không chứng minh dữ liệu đáp ứng RPO; khôi phục dữ liệu đến một thời điểm gần sự cố cũng không chứng minh dịch vụ được đưa trở lại sử dụng trong RTO.

Ví dụ minh họa: một dịch vụ đặt mục tiêu RTO 30 phút và RPO 5 phút. Sau sự cố, đội vận hành cần chứng minh dịch vụ đạt lại tiêu chí phục vụ trong không quá 30 phút, đồng thời điểm dữ liệu nhất quán được phục hồi không cách thời điểm sự cố quá 5 phút. Đây là các mục tiêu giả định để minh họa cách đo; mục tiêu thực tế phải lấy từ yêu cầu dịch vụ và phân loại dữ liệu.

Một bài kiểm thử khôi phục nên xác minh:

- Bản sao lưu có thể truy cập, giải mã và đọc được.
- Có thể phục hồi vào môi trường sạch hoặc vùng dự phòng.
- Quy trình point-in-time recovery (PITR), nếu được hỗ trợ, chọn đúng mốc thời gian.
- Các dịch vụ phụ thuộc, khóa, secret, cấu hình và schema tương thích với dữ liệu được khôi phục.
- Dữ liệu sau phục hồi vượt qua kiểm tra toàn vẹn và bất biến nghiệp vụ.
- Người dùng hoặc hệ thống tích hợp có thể thực hiện lại các luồng quan trọng.
- Quy trình chuyển lưu lượng, xác minh và thông báo trạng thái có thể thực hiện theo tài liệu vận hành.

Để đo RPO, cần có dấu thời gian hoặc sequence ID của các giao dịch đã được xác nhận trước sự cố và xác định giao dịch mới nhất còn tồn tại trong bản phục hồi nhất quán. Để đo RTO, ghi mốc thời gian từ lúc bắt đầu sự cố theo quy ước của bài thử đến khi các kiểm tra dịch vụ và nghiệp vụ đều đạt. Không dừng đồng hồ chỉ vì máy chủ đã khởi động; dịch vụ phải phục vụ được yêu cầu thực tế.

Kiểm thử backup chỉ xác nhận quá trình tạo bản sao lưu thành công là chưa đủ. Cần định kỳ thực hiện restore thực tế, kiểm tra kết quả và ghi lại thời gian. Một bản backup chưa từng được phục hồi thành công chưa phải bằng chứng đáng tin cậy về khả năng khôi phục.

## 10. Ví dụ xây dựng một kịch bản kiểm thử đầu cuối

Giả sử một API xử lý đơn hàng phụ thuộc vào cơ sở dữ liệu và dịch vụ thanh toán. Mục tiêu minh họa là duy trì tỷ lệ yêu cầu hợp lệ thành công theo SLO đã chọn, không tạo đơn trùng, và khôi phục trong RTO/RPO của dịch vụ.

| Giai đoạn | Thao tác | Bằng chứng cần thu |
|---|---|---|
| Chuẩn bị | Tạo dữ liệu thử có mã đơn duy nhất; đồng bộ thời gian; xác nhận dashboard, log và trace | Danh sách mã giao dịch, cấu hình tải, baseline |
| Baseline | Chạy luồng tạo đơn, đọc trạng thái và truy vấn lịch sử ở tải đại diện | Availability, latency, throughput, lỗi và chỉ số dữ liệu |
| Chạy dài hạn | Giữ tải ổn định qua các chu kỳ tác vụ nền | Xu hướng bộ nhớ, kết nối, hàng đợi, dung lượng và replication lag |
| Lỗi phụ thuộc | Tạo độ trễ hoặc ngắt kết nối dịch vụ thanh toán trong phạm vi thử | Timeout, retry, circuit breaker, phản hồi API và trạng thái đơn |
| Quá tải | Tăng tải theo bậc tới khi cơ chế giới hạn được kích hoạt | Điểm bão hòa, tỷ lệ từ chối, hàng đợi và thời gian hồi phục |
| Failover | Làm mất node đang phục vụ theo kịch bản đã phê duyệt | Thời điểm phát hiện, chuyển đổi, yêu cầu thành công trở lại và giao dịch bị ảnh hưởng |
| Đối chiếu dữ liệu | Đọc lại mọi mã đơn, so sánh trạng thái và kiểm tra đơn trùng | Kết quả đối chiếu, bất biến nghiệp vụ và sai lệch |
| Khôi phục | Phục hồi từ bản backup hoặc điểm khôi phục được chọn | Mốc thời gian phục hồi, RTO, RPO và kết quả kiểm tra sau restore |

Kịch bản chỉ đạt khi mọi điều kiện chấp nhận đã định trước đều được đáp ứng. Ví dụ: chức năng cốt lõi trở lại trong RTO; dữ liệu nằm trong giới hạn RPO; không có đơn trùng hoặc trạng thái bất hợp lệ; tỷ lệ lỗi và độ trễ trở lại SLO sau giai đoạn phục hồi; hàng đợi và tài nguyên trở về xu hướng ổn định. Nếu một điều kiện không đạt, ghi nhận là lỗi kiểm thử cùng bằng chứng và phạm vi tác động, kể cả khi hệ thống tự phục hồi sau đó.

## 11. Thu thập bằng chứng và lập báo cáo

Bằng chứng phải cho phép người khác tái dựng điều gì đã xảy ra và kiểm tra kết luận. Một báo cáo có thể bao gồm:

- Mục tiêu kiểm thử, SLI/SLO, RTO/RPO và phạm vi hệ thống.
- Phiên bản ứng dụng, cấu hình, topology, dữ liệu và mô hình tải.
- Giả thuyết, loại lỗi được tiêm, thời điểm bắt đầu/kết thúc và phạm vi tác động.
- Đồ thị chỉ số trước, trong và sau lỗi; log và trace liên quan.
- Dòng thời gian phát hiện, failover, khôi phục và xác minh dữ liệu.
- Danh sách giao dịch thử, kết quả đối chiếu và các bất biến đã kiểm tra.
- Kết quả đạt/không đạt cho từng tiêu chí, sai lệch quan sát được và giới hạn của phép thử.

Mỗi kết luận quan trọng cần liên kết với bằng chứng cụ thể. Chẳng hạn, kết luận “failover đáp ứng RTO” cần nêu mốc bắt đầu đo, điều kiện được xem là phục vụ trở lại và mốc kết thúc. Kết luận “không mất dữ liệu” cần chỉ ra tập giao dịch đã xác nhận, cách đối chiếu và phạm vi dữ liệu được kiểm tra. Một dashboard tổng hợp hoặc thông báo health check đơn lẻ không đủ để chứng minh các kết luận này.

Nếu thử nghiệm không thể tạo ra điều kiện lỗi dự kiến, mất dữ liệu quan sát hoặc phải dừng sớm, hãy ghi kết quả là chưa đủ bằng chứng. Không đánh đồng “không thấy lỗi” với “đã chứng minh khả năng chịu lỗi”.

## 12. Tiêu chí hoàn tất một chu kỳ kiểm thử độ tin cậy

Trước khi đóng một chu kỳ kiểm thử, hãy xác nhận:

1. SLI/SLO và các mục tiêu RTO/RPO có định nghĩa, nguồn đo và cửa sổ đánh giá rõ ràng.
2. Baseline và mô hình tải đại diện đã được ghi nhận.
3. Soak test bao phủ thời gian và chu kỳ vận hành phù hợp với rủi ro cần tìm.
4. Fault injection có giả thuyết, giới hạn tác động, điều kiện dừng và cách khôi phục.
5. Kịch bản quá tải kiểm tra cả cơ chế bảo vệ lẫn khả năng hồi phục sau khi bỏ tải.
6. Failover được đánh giá từ góc nhìn người dùng và có kiểm tra các giao dịch đang thực hiện.
7. Dữ liệu được đối chiếu theo bất biến nghiệp vụ, tính nhất quán và độ bền vững.
8. Restore đã được thực hiện và RTO/RPO được đo bằng mốc thời gian cùng bằng chứng dữ liệu.
9. Sai lệch, giới hạn thử nghiệm và hành động khắc phục được ghi lại có thể truy vết.

Một chu kỳ kiểm thử hoàn chỉnh biến mục tiêu độ tin cậy thành các phép đo và tình huống có thể lặp lại. SLI/SLO xác định dịch vụ cần duy trì điều gì; soak test, fault injection và kiểm thử quá tải cho thấy hệ thống suy giảm ra sao; failover và kiểm thử khôi phục chứng minh dịch vụ cùng dữ liệu có thể trở lại trong giới hạn đã cam kết.
