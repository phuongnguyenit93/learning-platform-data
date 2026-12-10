# Độ tin cậy của một thành phần và của luồng nghiệp vụ hoàn chỉnh

Độ tin cậy mô tả khả năng một hệ thống thực hiện đúng chức năng đã cam kết trong một khoảng thời gian và dưới những điều kiện vận hành xác định. Một dịch vụ có thể vẫn trả lời yêu cầu kiểm tra sức khỏe, nhưng người dùng vẫn không thể hoàn tất giao dịch vì một dịch vụ phụ thuộc bị chậm, dữ liệu không nhất quán hoặc hàng đợi bị ùn tắc. Vì vậy, kiểm thử độ tin cậy cần xem xét cả từng thành phần lẫn kết quả của luồng nghiệp vụ đi qua nhiều thành phần.

Trong phạm vi kiểm thử độ tin cậy, nhóm kiểm thử xác định mục tiêu đo lường bằng SLI/SLO, quan sát hệ thống trong thời gian dài, chủ động tạo lỗi có kiểm soát, kiểm tra quá trình chuyển đổi dự phòng và xác minh khả năng khôi phục. Kết quả cần có bằng chứng về hành vi người dùng, tính toàn vẹn dữ liệu và thời gian phục hồi theo RTO/RPO. Một bài kiểm thử chỉ kết luận hệ thống còn chạy hay tiến trình chưa dừng là chưa đủ để chứng minh độ tin cậy.

## 1. Đo độ tin cậy ở cấp thành phần và cấp luồng nghiệp vụ

**Độ tin cậy của thành phần** cho biết một đơn vị như API, cơ sở dữ liệu, bộ xử lý nền hoặc message broker thực hiện chức năng riêng của nó ổn định đến đâu. Các phép đo thường gồm tỷ lệ yêu cầu thành công, độ trễ, số lỗi, khả năng xử lý tải, thời gian sẵn sàng và mức độ giữ đúng dữ liệu.

**Độ tin cậy của luồng nghiệp vụ** cho biết người dùng có hoàn thành được mục tiêu từ đầu đến cuối hay không. Luồng này có thể đi qua nhiều dịch vụ, kho dữ liệu và hệ thống bên ngoài. Mỗi thành phần riêng lẻ có thể đạt chỉ tiêu của nó, nhưng chỉ một mắt xích quan trọng gặp lỗi cũng có thể làm toàn bộ nghiệp vụ thất bại.

Ví dụ, một luồng đặt hàng trực tuyến có thể đi qua các thành phần sau:

~~~mermaid
flowchart LR
    U[Người dùng] --> G[API Gateway]
    G --> C[Dịch vụ Checkout]
    C --> I[Dịch vụ Tồn kho]
    C --> P[Cổng Thanh toán]
    C --> D[(Cơ sở dữ liệu đơn hàng)]
    D --> O[Outbox / Hàng đợi]
    O --> B[Message Broker]
    B --> N[Dịch vụ Thông báo]
~~~

Nếu API Gateway và Checkout vẫn phản hồi bình thường nhưng cổng thanh toán hết thời gian chờ, người dùng không thể hoàn tất đơn hàng. Nếu giao dịch thanh toán thành công nhưng sự kiện tạo đơn hàng không được ghi bền vững, hệ thống có thể thu tiền mà không có đơn hàng tương ứng. Nếu đơn hàng đã được lưu nhưng dịch vụ thông báo ngừng hoạt động, nghiệp vụ cốt lõi có thể vẫn thành công trong khi thông báo bị trì hoãn. Các trường hợp này có ý nghĩa khác nhau đối với người dùng và cần được đánh giá ở đúng ranh giới.

Khi xác định phạm vi kiểm thử, hãy trả lời ba câu hỏi:

1. Thành phần nào thực hiện từng bước và thành phần nào là phụ thuộc bắt buộc?
2. Người dùng hoặc hệ thống gọi sẽ quan sát thấy điều gì khi một bước chậm, lỗi hoặc trả dữ liệu sai?
3. Trạng thái nghiệp vụ nào phải được giữ nguyên sau khi lỗi kết thúc và hệ thống phục hồi?

Không nên lấy trạng thái sống của tiến trình hoặc endpoint health check làm đại diện duy nhất cho độ tin cậy. Health check chỉ cung cấp một tín hiệu về tình trạng kỹ thuật; nó có thể không kiểm tra được khả năng hoàn thành giao dịch, tính nhất quán giữa các kho dữ liệu hay độ trễ của một phụ thuộc.

## 2. Chuyển mục tiêu thành SLI, SLO và ngân sách lỗi

SLI, SLO và SLA có quan hệ với nhau nhưng mang ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| SLI (Service Level Indicator) | Chỉ số đo trải nghiệm hoặc thuộc tính dịch vụ thực tế | Tỷ lệ yêu cầu đặt hàng hợp lệ hoàn tất thành công |
| SLO (Service Level Objective) | Mục tiêu định lượng cho một SLI trong một cửa sổ thời gian | Ít nhất 99,9% yêu cầu đặt hàng hợp lệ thành công trong 28 ngày |
| SLA (Service Level Agreement) | Cam kết dịch vụ giữa nhà cung cấp và khách hàng, thường kèm điều khoản xử lý khi không đạt | Cam kết mức sẵn sàng trong hợp đồng |

SLI phải có cách tính rõ ràng, nguồn dữ liệu đáng tin cậy và ranh giới đo phù hợp với người dùng. Với tỷ lệ yêu cầu thành công, một cách tính phổ biến là:

\[
\text{SLI}_{success} =
\frac{\text{số yêu cầu hợp lệ hoàn thành đúng}}
{\text{tổng số yêu cầu hợp lệ được tiếp nhận}}
\times 100\%
\]

Phải thống nhất thế nào là yêu cầu hợp lệ, thế nào là hoàn thành đúng và cách xử lý các trường hợp bị hủy có chủ đích. Nếu loại bỏ lỗi khỏi mẫu số mà không có quy tắc được công bố, chỉ số có thể trông tốt hơn thực tế.

Một số SLI thường dùng:

- **Tỷ lệ thành công:** phần trăm yêu cầu hoặc giao dịch đạt kết quả nghiệp vụ mong đợi.
- **Độ trễ:** thời gian xử lý, thường xem các phân vị như p50, p95 và p99 thay vì chỉ nhìn giá trị trung bình.
- **Tính đúng đắn dữ liệu:** tỷ lệ bản ghi hoặc giao dịch thỏa các bất biến nghiệp vụ sau khi xử lý.
- **Độ mới dữ liệu:** độ trễ từ lúc phát sinh sự kiện đến khi dữ liệu có thể được đọc ở nơi tiêu thụ.
- **Khả năng xử lý:** số yêu cầu hoặc sự kiện hoàn tất trong một đơn vị thời gian ở mức chất lượng đã định.
- **Khả năng phục hồi:** thời gian khôi phục chức năng và lượng dữ liệu có thể bị mất trong một sự cố.

SLO phải đi cùng cửa sổ thời gian và điều kiện tải. Ví dụ, mục tiêu tỷ lệ thành công trong 28 ngày không thể được chứng minh chỉ bằng một bài kiểm thử kéo dài 15 phút. Bài kiểm thử có thể xác nhận hành vi trong một kịch bản cụ thể; dữ liệu vận hành theo thời gian mới cho biết mục tiêu dài hạn có được duy trì hay không.

Ngân sách lỗi là phần lỗi cho phép theo SLO. Nếu SLO tỷ lệ thành công là 99,9%, ngân sách lỗi tương ứng là 0,1% số yêu cầu hợp lệ trong cửa sổ đo. Với 100.000 yêu cầu, ngân sách là 100 yêu cầu không đạt. Nếu có 80 yêu cầu không đạt, hệ thống đã tiêu thụ 80% ngân sách lỗi của mẫu đó. Cách tính này giúp đánh giá tác động của một lần triển khai hoặc một sự cố, nhưng cần giữ nguyên quy tắc về mẫu số và cửa sổ đo.

Ví dụ về mục tiêu kiểm thử minh họa:

| Thuộc tính | SLI | SLO giả định |
|---|---|---|
| Hoàn tất đặt hàng | Tỷ lệ giao dịch hợp lệ tạo được đơn hàng đúng | Ít nhất 99,9% trong cửa sổ 28 ngày |
| Độ trễ checkout | Phân vị p95 của thời gian phản hồi | Không vượt quá 800 ms ở tải đã thỏa thuận |
| Tính toàn vẹn | Số đơn hàng trùng, mất hoặc sai trạng thái sau đối soát | Không có sai lệch chưa giải thích |
| Khôi phục | Thời gian khôi phục chức năng đặt hàng | Không vượt quá RTO đã phê duyệt |

Các con số trên chỉ minh họa cách viết mục tiêu; nhóm sản phẩm và vận hành phải xác định ngưỡng thực tế dựa trên yêu cầu nghiệp vụ, dữ liệu sử dụng và cam kết dịch vụ. Không nên đặt một SLO chung cho mọi thành phần nếu mức độ quan trọng và tác động đến người dùng khác nhau.

## 3. Lập mô hình lỗi và tiêu chí kiểm thử

Trước khi tạo lỗi, hãy lập sơ đồ phụ thuộc và xác định các điểm có thể làm gián đoạn hoặc làm sai kết quả nghiệp vụ. Với mỗi điểm, ghi lại:

- Chức năng cần duy trì và mức tải dự kiến.
- Dạng lỗi có thể xảy ra: chậm, từ chối kết nối, trả lỗi, mất nút, hết dung lượng, dữ liệu cũ hoặc dữ liệu sai.
- Phạm vi ảnh hưởng và hành vi mong đợi của thành phần gọi.
- Cơ chế bảo vệ hiện có: timeout, retry, circuit breaker, bulkhead, giới hạn tải, hàng đợi hoặc chuyển vùng.
- Điều kiện phục hồi và bằng chứng cần thu thập.

| Điểm lỗi | Biểu hiện | Rủi ro nghiệp vụ | Bằng chứng cần kiểm tra |
|---|---|---|---|
| Dịch vụ phụ thuộc phản hồi chậm | Tăng latency, timeout | Giao dịch bị treo hoặc retry dồn dập | Trace, timeout, tỷ lệ thành công và thời gian hoàn tất |
| Phụ thuộc trả lỗi | HTTP 5xx hoặc lỗi giao thức | Nghiệp vụ thất bại hoặc chuyển trạng thái sai | Mã lỗi, hành vi fallback và trạng thái giao dịch |
| Message broker gián đoạn | Sự kiện không được tiêu thụ | Tác vụ nền tồn đọng, dữ liệu giữa dịch vụ lệch nhau | Độ dài hàng đợi, tuổi sự kiện và kết quả đối soát |
| Nút cơ sở dữ liệu mất kết nối | Truy vấn lỗi, chuyển primary | Mất ghi, ghi trùng hoặc đọc dữ liệu cũ | Nhật ký chuyển vai trò, bản ghi đã commit và thời gian phục hồi |
| Tải vượt năng lực | CPU, bộ nhớ, pool hoặc hàng đợi bão hòa | Suy giảm dây chuyền | Throughput, latency, saturation, tỷ lệ từ chối và tốc độ thoát hàng đợi |
| Khôi phục từ bản sao lưu | Dịch vụ khởi động lại với dữ liệu cũ | Mất dữ liệu hoặc không khớp trạng thái | Mốc dữ liệu, kiểm tra bất biến và thời gian khôi phục |

Mỗi kịch bản cần có giả thuyết có thể kiểm chứng. Ví dụ: “Khi dịch vụ tồn kho không phản hồi trong 10 giây, checkout phải dừng giao dịch một cách rõ ràng, không tạo đơn hàng xác nhận tồn kho giả, và vẫn phục hồi về tỷ lệ thành công mục tiêu sau khi phụ thuộc hoạt động lại.” Giả thuyết như vậy mô tả điều kiện, hành vi mong đợi và kết quả cần quan sát.

## 4. Chuẩn bị khả năng quan sát trước khi thử nghiệm

Không thể đánh giá độ tin cậy nếu không nhìn thấy diễn biến từ đầu đến cuối. Trước khi chạy thử, cần xác nhận hệ thống thu thập được:

- **Metrics:** số yêu cầu, tỷ lệ thành công, latency theo phân vị, số lần retry, timeout, kết nối đang dùng, mức sử dụng tài nguyên, chiều dài và tuổi hàng đợi.
- **Logs:** lỗi có ngữ cảnh, mã giao dịch, mã tương quan và trạng thái chuyển đổi. Tránh ghi bí mật hoặc dữ liệu cá nhân không cần thiết.
- **Distributed traces:** thời gian ở từng dịch vụ, lời gọi phụ thuộc, khoảng chờ và điểm phát sinh lỗi.
- **Dữ liệu nghiệp vụ:** mã đơn hàng, mã thanh toán, trạng thái giao dịch, sự kiện đã phát và mốc thời gian commit.
- **Mốc phục hồi:** thời điểm bắt đầu lỗi, thời điểm phát hiện, thời điểm chuyển dự phòng, thời điểm chức năng trở lại và thời điểm hàng đợi xử lý hết tồn đọng.

Nên đo ở cả phía gọi và phía phục vụ. Một dịch vụ có thể ghi nhận phản hồi thành công trong khi ứng dụng gọi đã hết thời gian chờ; ngược lại, client có thể ngắt kết nối sau khi máy chủ đã commit giao dịch. Chỉ so sánh một phía sẽ bỏ sót các trường hợp này.

Đối với luồng nhiều dịch vụ, dùng mã tương quan xuyên suốt để ghép request, trace, log và bản ghi nghiệp vụ. Đồng bộ thời gian giữa các máy giúp so sánh đúng thứ tự sự kiện và tính toán thời gian phát hiện, failover, phục hồi.

## 5. Kiểm thử chạy dài hạn (soak/endurance)

Kiểm thử chạy dài hạn giữ hệ thống ở một mức tải đại diện trong nhiều giờ hoặc nhiều ngày để phát hiện lỗi chỉ xuất hiện theo thời gian. Kiểm thử tải ngắn thường phát hiện giới hạn tức thời; kiểm thử chạy dài hạn giúp tìm rò rỉ tài nguyên, suy giảm hiệu năng và tồn đọng tăng dần.

Các vấn đề cần quan sát gồm:

- Bộ nhớ, số thread, file descriptor hoặc kết nối tăng liên tục dù tải ổn định.
- Connection pool không giải phóng kết nối, transaction bị giữ quá lâu hoặc tác vụ nền bị kẹt.
- Hàng đợi tăng dần vì tốc độ sinh sự kiện cao hơn tốc độ tiêu thụ.
- Cache phình to, dữ liệu hết hạn không được dọn hoặc tỷ lệ cache miss thay đổi bất thường.
- Log, file tạm, chỉ mục hoặc dung lượng lưu trữ tăng đến ngưỡng gây lỗi.
- Token, chứng thư, lease hoặc phiên làm việc hết hạn trong thời gian chạy.
- Hiệu năng giảm sau nhiều chu kỳ batch, backup, compaction hoặc luân chuyển log.

Một quy trình soak test hữu ích:

1. Chuẩn bị dữ liệu có kích thước và phân bố gần với thực tế; ghi lại cấu hình, phiên bản và baseline.
2. Tăng tải từ từ đến mức ổn định đã chọn, sau đó duy trì trong khoảng thời gian đủ dài để các chu kỳ nền diễn ra.
3. Ghi nhận metrics theo chu kỳ và theo dõi xu hướng, không chỉ so sánh một thời điểm đầu và cuối.
4. Thực hiện các thao tác vận hành định kỳ có liên quan, chẳng hạn luân chuyển phiên, xử lý batch hoặc mở rộng một worker.
5. Giảm tải, quan sát tốc độ giải phóng hàng đợi và tài nguyên, rồi đối soát dữ liệu.

Kết quả tốt cần cho thấy latency và tỷ lệ lỗi không suy giảm ngoài giới hạn, hàng đợi không tăng vô hạn, tài nguyên không tăng không kiểm soát và dữ liệu vẫn đúng. Một hệ thống vượt qua tải cao trong vài phút nhưng tích lũy hàng đợi trong sáu giờ vẫn chưa đạt yêu cầu chạy dài hạn.

## 6. Kiểm thử fault injection có kiểm soát

Fault injection là cách chủ động tạo một lỗi cụ thể để quan sát phản ứng của hệ thống. Mục tiêu là kiểm tra giả thuyết về khả năng chịu lỗi và phục hồi, không phải tạo gián đoạn tùy ý.

Những dạng lỗi thường được mô phỏng:

- Tăng độ trễ mạng, mất gói, reset kết nối hoặc DNS không phân giải được.
- Một dịch vụ phụ thuộc trả timeout, lỗi 5xx hoặc phản hồi không hợp lệ.
- Một worker hoặc một nút bị dừng đột ngột.
- Broker tạm ngừng nhận hoặc phát sự kiện.
- Một replica không truy cập được hoặc dữ liệu đọc bị trễ.
- Tài nguyên tiến gần giới hạn để kiểm tra hành vi khi cạn pool, dung lượng hoặc quota.

Nên bắt đầu bằng một lỗi đơn lẻ, phạm vi hẹp và thời lượng ngắn. Đặt trước tải thử, đối tượng chịu lỗi, điều kiện dừng và cách khôi phục. Chỉ tăng mức độ khi đã hiểu kết quả của bước trước. Không đưa lỗi có khả năng phá hủy dữ liệu vào môi trường dùng chung nếu chưa có bản sao, quyền kiểm soát và phương án khôi phục được xác nhận.

Một thử nghiệm fault injection nên ghi rõ:

| Trường | Nội dung cần xác định |
|---|---|
| Giả thuyết | Hệ thống sẽ giữ hành vi nào khi lỗi xuất hiện? |
| Phạm vi | Thành phần, vùng, tenant hoặc tỷ lệ request nào chịu lỗi? |
| Tác động được tạo | Loại lỗi, cường độ và thời lượng |
| Điều kiện an toàn | Ngưỡng dừng, người giám sát, phương án rollback |
| Kết quả mong đợi | SLI, trạng thái nghiệp vụ và dữ liệu phải đạt |
| Bằng chứng | Metrics, traces, logs, bản ghi và mốc thời gian |

Ví dụ, khi cổng thanh toán phản hồi chậm, timeout của checkout phải có giới hạn. Retry cần có giới hạn số lần, khoảng chờ và chiến lược backoff; nếu không, nhiều request có thể tạo thêm tải lên phụ thuộc đang gặp sự cố. Circuit breaker có thể ngăn gọi liên tục đến dịch vụ lỗi, nhưng cần kiểm tra cả thời điểm mở, thời điểm thử lại và cách phục hồi. Nếu kết quả thanh toán không rõ ràng vì client bị timeout sau khi nhà cung cấp đã xử lý, hệ thống phải tra cứu hoặc đối soát trạng thái trước khi gửi giao dịch mới để tránh thu tiền hai lần.

Chaos engineering mở rộng tư duy fault injection bằng các thử nghiệm có giả thuyết, quan sát và kiểm soát rủi ro trong môi trường gần thực tế. Dù dùng tên gọi nào, thử nghiệm chỉ có giá trị khi nhóm hiểu phạm vi tác động, có tín hiệu phát hiện và có thể dừng hoặc khôi phục an toàn.

## 7. Kiểm thử quá tải và hành vi khi cạn năng lực

Quá tải xảy ra khi nhu cầu vượt năng lực xử lý hoặc khi một tài nguyên giới hạn bị bão hòa. Tăng request rate là một cách tạo tải, nhưng cũng cần xem xét số kết nối đồng thời, kích thước payload, độ phức tạp truy vấn, tốc độ phát sự kiện và dung lượng lưu trữ.

Khi tải tăng, quan sát:

- Điểm mà latency bắt đầu tăng nhanh và tỷ lệ lỗi vượt ngưỡng.
- CPU, bộ nhớ, I/O, connection pool, thread pool và số kết nối đang chờ.
- Hàng đợi có giới hạn hay không; tuổi của sự kiện cũ nhất có tăng không.
- Retry có khuếch đại tải và gây hiệu ứng dây chuyền không.
- Hệ thống có từ chối sớm, giới hạn tốc độ hoặc giảm chức năng không thiết yếu không.
- Sau khi tải giảm, hệ thống cần bao lâu để xử lý hết tồn đọng và trở lại trạng thái ổn định.

Một hệ thống đáng tin cậy cần có hành vi có kiểm soát khi quá tải. Backpressure giúp báo cho bên phát giảm tốc; load shedding từ chối một phần yêu cầu trước khi toàn bộ dịch vụ sụp đổ; rate limiting bảo vệ tài nguyên; bulkhead giới hạn tác động giữa các nhóm công việc. Các cơ chế này phải được kiểm thử ở cấp luồng nghiệp vụ: yêu cầu nào bị từ chối, người dùng nhận thông báo gì, và dữ liệu đã ghi có còn nhất quán không.

Đừng chỉ ghi nhận mức throughput tối đa. Cần xác định vùng tải mà hệ thống vẫn đạt SLO, cách nó suy giảm khi vượt vùng đó và tốc độ phục hồi khi tải quay về bình thường. Một phép thử quá tải kết thúc ngay khi hệ thống bắt đầu lỗi sẽ bỏ lỡ phần quan trọng là quá trình thoát khỏi trạng thái bão hòa.

## 8. Kiểm thử failover và chuyển đổi dự phòng

Failover là quá trình chuyển chức năng sang một nút, replica hoặc vùng dự phòng khi thành phần đang phục vụ gặp sự cố. Có thể dùng mô hình active-passive hoặc active-active; mỗi mô hình có hành vi chuyển đổi, đồng bộ dữ liệu và rủi ro riêng.

Khi kiểm thử failover, cần xác định:

1. Điều kiện phát hiện lỗi và thời gian từ lúc lỗi bắt đầu đến lúc hệ thống nhận biết.
2. Cơ chế chọn nút thay thế, bầu leader hoặc cập nhật định tuyến.
3. Những request đang chạy sẽ thất bại, được retry hay tiếp tục ở nút mới.
4. Dữ liệu đã commit, đang truyền hoặc chưa được xác nhận được xử lý thế nào.
5. Hệ thống tránh hai nút cùng nhận quyền ghi bằng cách nào.
6. Khi nút cũ trở lại, quá trình đồng bộ và failback diễn ra ra sao.

Các lỗi khó phát hiện thường nằm ở trạng thái chuyển tiếp. Health check có thể báo nút mới khỏe trước khi dữ liệu đã đồng bộ xong. DNS hoặc connection pool có thể giữ địa chỉ cũ. Hai node có thể cùng nghĩ mình là primary nếu cơ chế fencing hoặc bầu leader không chặt chẽ. Hệ thống active-active có thể nhận ghi đồng thời và tạo xung đột.

Vì vậy, cần đo cả thời gian gián đoạn và tính đúng đắn sau chuyển đổi. Gửi các giao dịch có mã duy nhất trước, trong và sau failover; xác định giao dịch nào đã được xác nhận; sau đó kiểm tra dữ liệu trên nút phục vụ mới và đối soát các bản ghi liên quan. Thử nghiệm cũng cần bao gồm việc nút cũ quay lại, tránh chỉ xác nhận chuyển đổi một chiều.

## 9. Kiểm thử tính nhất quán và toàn vẹn dữ liệu

Độ tin cậy không chỉ là dịch vụ trả lời được. Một phản hồi thành công nhưng tạo dữ liệu sai vẫn là thất bại nghiệp vụ. Với hệ thống phân tán, cần hiểu mức nhất quán mà thiết kế cam kết:

- **Strong consistency:** sau khi ghi được xác nhận, các lần đọc theo mô hình cam kết phải quan sát được giá trị mới.
- **Eventual consistency:** các bản sao có thể tạm thời khác nhau nhưng sẽ hội tụ nếu hệ thống tiếp tục hoạt động và không có lỗi mới.
- **Read-your-writes:** người dùng nhìn thấy thay đổi do chính mình vừa ghi.
- **Monotonic reads:** các lần đọc liên tiếp không quay lùi về trạng thái cũ hơn trong phạm vi cam kết.

Không nên áp đặt strong consistency cho mọi hệ thống nếu thiết kế cho phép eventual consistency. Thay vào đó, hãy kiểm thử đúng hợp đồng nhất quán: dữ liệu được phép trễ bao lâu, trạng thái trung gian nào được chấp nhận và điều kiện nào phải luôn đúng.

Một số bất biến nghiệp vụ hữu ích:

- Một mã yêu cầu tạo tối đa một đơn hàng có hiệu lực.
- Tổng tiền đã thu phải khớp với các khoản thanh toán được ghi nhận.
- Đơn hàng đã xác nhận phải có tham chiếu đến trạng thái tồn kho phù hợp.
- Một sự kiện đã xử lý không làm tăng số dư hoặc số lượng lần thứ hai khi được gửi lại.
- Mỗi sự kiện đã commit cuối cùng phải được tiêu thụ hoặc được đưa vào hàng đợi xử lý lỗi có thể truy vết.

Để kiểm tra các bất biến, hãy tạo dữ liệu có mã định danh duy nhất, ghi lại trạng thái trước thử nghiệm, phát sinh lỗi và retry theo kịch bản, sau đó đối soát giữa các hệ thống. Kiểm tra cả bản ghi trùng, bản ghi thiếu, thứ tự sự kiện, trạng thái chuyển tiếp và dữ liệu bị ghi một phần.

Idempotency key giúp một thao tác được gửi lại mà không tạo thêm hiệu ứng nghiệp vụ. Cơ chế deduplication ngăn xử lý lặp; transactional outbox giúp lưu thay đổi nghiệp vụ và sự kiện cần phát trong cùng ranh giới giao dịch; inbox hoặc bảng đã xử lý giúp consumer nhận diện sự kiện trùng. Những cơ chế này cần được kiểm thử khi timeout xảy ra đúng lúc commit, khi broker gửi lại sự kiện và khi worker khởi động lại.

Ví dụ, checkout gửi yêu cầu thanh toán nhưng kết nối bị ngắt trước khi nhận phản hồi. Hệ thống không thể suy ra rằng thanh toán thất bại chỉ từ timeout. Nó phải truy vấn trạng thái bằng mã giao dịch hoặc idempotency key, rồi mới quyết định tiếp tục, chờ đối soát hay thông báo trạng thái chưa xác định. Kịch bản kiểm thử cần xác minh rằng không có hai khoản thu cho cùng một đơn hàng.

## 10. Xác minh khả năng khôi phục bằng RTO và RPO

RTO (Recovery Time Objective) là khoảng thời gian mục tiêu tối đa để khôi phục dịch vụ sau một sự cố. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường được diễn đạt bằng khoảng thời gian dữ liệu có thể phải khôi phục lùi về trước sự cố.

Ví dụ, nếu một dịch vụ có RTO 30 phút và RPO 5 phút:

- Chức năng quan trọng phải được khôi phục trong tối đa 30 phút kể từ mốc bắt đầu sự cố đã thống nhất.
- Dữ liệu sau khôi phục có thể thiếu tối đa 5 phút thay đổi gần nhất theo chính sách đã định.

RTO và RPO là mục tiêu cần kiểm chứng, không phải kết quả tự động có được khi dùng bản sao lưu hoặc replica. RTO cần tính cả phát hiện, quyết định, chuyển đổi hoặc phục hồi, kiểm tra an toàn và mở lại lưu lượng. RPO cần được xác minh bằng mốc commit hoặc dữ liệu nghiệp vụ thực tế, không chỉ dựa vào trạng thái “backup completed”.

Một bài kiểm thử khôi phục nên thực hiện các bước:

1. Ghi lại mốc thời gian, phiên bản, cấu hình và tập dữ liệu trước sự cố.
2. Tạo các giao dịch có dấu thời gian và mã định danh, đồng thời ghi nhận giao dịch nào đã được xác nhận với bên gọi.
3. Mô phỏng sự cố đã chọn, chẳng hạn mất vùng phục vụ hoặc cần phục hồi cơ sở dữ liệu từ bản sao lưu.
4. Thực hiện quy trình khôi phục theo tài liệu vận hành; ghi lại từng mốc phát hiện, bắt đầu, hoàn thành và xác nhận dịch vụ.
5. Đo thời gian đến khi chức năng cốt lõi hoạt động an toàn; so sánh với RTO.
6. Xác định điểm dữ liệu mới nhất được khôi phục; so sánh với RPO và danh sách giao dịch đã xác nhận.
7. Chạy đối soát, kiểm tra bất biến, xử lý sự kiện tồn đọng và xác nhận không phát sinh giao dịch trùng.

Phân biệt **dịch vụ đã khởi động** với **dịch vụ đã phục hồi**. Một API có thể trả HTTP 200 ngay khi tiến trình hoạt động, nhưng chưa sẵn sàng nhận ghi nếu replica chưa đồng bộ, khóa chưa được khôi phục hoặc hàng đợi chưa thể xử lý. Chỉ kết thúc đo RTO khi chức năng được định nghĩa trong mục tiêu đã hoạt động an toàn và có bằng chứng kiểm tra.

RPO cũng cần được diễn giải theo nghiệp vụ. Nếu hệ thống chấp nhận mất tối đa 5 phút dữ liệu kỹ thuật nhưng một giao dịch thanh toán đã được xác nhận với khách hàng, nhóm vẫn phải có cách đối soát với nhà cung cấp để tránh bỏ sót hoặc thu tiền lặp. Chính sách phục hồi cần mô tả cách xử lý những giao dịch đang ở trạng thái không chắc chắn.

## 11. Quy trình thiết kế và thực hiện một bài kiểm thử độ tin cậy

Có thể tổ chức công việc theo trình tự sau:

1. **Xác định luồng và ranh giới:** chọn nghiệp vụ quan trọng, thành phần tham gia, phụ thuộc và trạng thái dữ liệu.
2. **Chốt mục tiêu:** định nghĩa SLI/SLO, cửa sổ đo, tải đại diện, RTO/RPO và bất biến nghiệp vụ.
3. **Thiết lập baseline:** ghi lại latency, tỷ lệ lỗi, throughput, tài nguyên, hàng đợi và dữ liệu trước khi tạo lỗi.
4. **Chọn một giả thuyết:** mô tả lỗi, hành vi mong đợi, phạm vi và bằng chứng cần có.
5. **Đặt điều kiện an toàn:** giới hạn tác động, người theo dõi, ngưỡng dừng và phương án phục hồi.
6. **Thực thi theo cấp độ:** bắt đầu với một thành phần và một lỗi, sau đó mở rộng sang tải dài hạn, lỗi kết hợp hoặc failover khi đã hiểu kết quả.
7. **Đo cả trong và sau lỗi:** theo dõi SLI, traces, logs, trạng thái dữ liệu, thời gian phát hiện và phục hồi.
8. **Đối soát và kết luận:** kiểm tra bất biến, RTO/RPO, hàng đợi tồn đọng và mọi giao dịch chưa rõ kết quả.
9. **Lưu bằng chứng và hành động tiếp theo:** ghi lại cấu hình, phiên bản, dữ liệu, biểu đồ, truy vết, sai lệch và chủ sở hữu xử lý.

Ví dụ ma trận kịch bản cho luồng checkout:

| Kịch bản | Điều kiện tạo lỗi | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| Thanh toán chậm | Tăng độ trễ phản hồi của cổng thanh toán | Checkout timeout có giới hạn; không thu tiền trùng; trạng thái không rõ được đối soát | Trace, mã giao dịch, số lần retry và bản ghi thanh toán |
| Tồn kho mất kết nối | Từ chối kết nối đến dịch vụ tồn kho | Không xác nhận đơn hàng với tồn kho chưa được kiểm tra; lỗi được hiển thị rõ | Trạng thái đơn hàng, log lỗi và tỷ lệ checkout thành công |
| Broker ngừng hoạt động | Tạm dừng nhận hoặc tiêu thụ sự kiện | Giao dịch đã commit vẫn có sự kiện bền vững; sự kiện được xử lý sau phục hồi | Outbox, tuổi hàng đợi, số sự kiện thiếu/trùng |
| Primary database failover | Làm mất nút đang giữ vai trò primary trong môi trường thử nghiệm | Chuyển sang nút dự phòng trong RTO; dữ liệu nằm trong RPO; không split-brain | Nhật ký failover, mốc commit và kết quả đối soát |
| Quá tải | Tăng tải vượt vùng SLO | Từ chối hoặc giảm tải có kiểm soát; phục hồi sau khi tải giảm | Latency, throughput, saturation, lỗi và thời gian xả hàng đợi |
| Khôi phục bản sao lưu | Phục hồi dữ liệu trong môi trường thử nghiệm | Dịch vụ hoạt động trong RTO; dữ liệu đáp ứng RPO và bất biến nghiệp vụ | Mốc backup, mốc dữ liệu khôi phục, kiểm tra dữ liệu và thời gian |

Không nên chạy tất cả kịch bản cùng lúc ngay từ đầu. Khi nhiều lỗi xảy ra đồng thời, rất khó xác định nguyên nhân của một sai lệch. Sau khi đã hiểu từng cơ chế riêng lẻ, có thể thử các tổ hợp có cơ sở, chẳng hạn một nút mất kết nối trong lúc tải cao, để kiểm tra tác động cộng hưởng.

## 12. Ví dụ xuyên suốt: đánh giá độ tin cậy của checkout

Giả sử checkout gồm API Gateway, dịch vụ Checkout, dịch vụ Tồn kho, cổng Thanh toán, cơ sở dữ liệu đơn hàng và broker. Mục tiêu là người dùng chỉ nhận xác nhận đặt hàng khi trạng thái đơn hàng và thanh toán được xử lý theo quy tắc nghiệp vụ.

**Bước đầu tiên là xác định SLI ở ranh giới người dùng.** Có thể đo tỷ lệ yêu cầu đặt hàng hợp lệ tạo được kết quả cuối cùng đúng, latency p95 của checkout và tỷ lệ giao dịch có trạng thái không xác định cần đối soát. Ở cấp thành phần, tiếp tục đo latency của tồn kho, thanh toán, database và broker để xác định nơi phát sinh suy giảm.

**Tiếp theo, kiểm thử phụ thuộc chậm.** Tạo độ trễ ở cổng thanh toán trong môi trường thử nghiệm. Quan sát timeout ở checkout, số lần retry, circuit breaker và trạng thái đơn hàng. Khi phản hồi thanh toán không đến, hệ thống phải giữ trạng thái có thể đối soát; sau khi phụ thuộc hoạt động lại, một mã yêu cầu không được tạo hai khoản thu.

**Sau đó, kiểm thử broker gián đoạn.** Tạo một số đơn hàng hợp lệ trong lúc broker không tiêu thụ sự kiện. Kiểm tra giao dịch đơn hàng và outbox có được lưu bền vững không, tuổi hàng đợi tăng thế nào và sự kiện có được phát đúng một hiệu ứng nghiệp vụ sau khi broker phục hồi không. Nếu kiến trúc cho phép giao hàng ít nhất một lần, consumer phải chịu được sự kiện trùng.

**Tiếp theo, kiểm thử failover cơ sở dữ liệu.** Tạo các giao dịch có mã duy nhất trước và trong quá trình chuyển đổi. Đo thời gian gián đoạn, xác định giao dịch đã commit và kiểm tra dữ liệu trên primary mới. Sau khi nút cũ trở lại, xác nhận nó đồng bộ đúng và không giành lại quyền ghi ngoài quy trình.

**Cuối cùng, kiểm thử chạy dài hạn và khôi phục.** Duy trì tải đại diện đủ lâu để quan sát tài nguyên và hàng đợi. Trong một bài riêng, phục hồi từ bản sao lưu hoặc chuyển vùng dự phòng, đo RTO/RPO và đối soát đơn hàng, thanh toán, tồn kho. Các kết quả cần được đánh giá chung ở cấp thành phần và cấp nghiệp vụ.

Ví dụ này cho thấy một chỉ số thành phần tốt không tự động chứng minh luồng checkout đáng tin cậy. Nhóm cần kết hợp tín hiệu kỹ thuật với trạng thái giao dịch và kết quả mà người dùng thực sự nhận được.

## 13. Tiêu chí kết luận và báo cáo bằng chứng

Một kịch bản chỉ nên được đánh dấu đạt khi có đủ bằng chứng cho các tiêu chí đã thống nhất:

- SLI nằm trong ngưỡng mục tiêu trong điều kiện tải và cửa sổ thử nghiệm đã nêu.
- Lỗi được cô lập hoặc suy giảm có kiểm soát; không tạo ra lỗi dây chuyền ngoài phạm vi dự kiến.
- Các bất biến dữ liệu được giữ nguyên; mọi trạng thái chưa chắc chắn đều có thể truy vết và đối soát.
- Failover và phục hồi đáp ứng RTO/RPO đã đặt ra.
- Hàng đợi và tác vụ nền xử lý hết tồn đọng trong giới hạn chấp nhận được.
- Sau khi bỏ lỗi và đưa tải về bình thường, dịch vụ trở lại trạng thái ổn định.

Báo cáo nên nêu rõ môi trường, phiên bản, cấu hình, dữ liệu thử, tải, thời lượng, giả thuyết, cách tạo lỗi, mốc thời gian, SLI trước/trong/sau thử nghiệm, kết quả đối soát và liên kết đến metrics, logs, traces. Nếu một mục tiêu chưa thể đo hoặc bằng chứng chưa đủ, ghi rõ giới hạn đó thay vì suy luận rằng hệ thống đã đạt.

Một kết quả kiểm thử độ tin cậy có giá trị khi người khác có thể tái hiện kịch bản, hiểu tác động, kiểm tra dữ liệu và xác nhận quá trình phục hồi. Những sai lệch được phát hiện cần gắn với hành động cụ thể như điều chỉnh timeout, giới hạn retry, cải thiện cơ chế idempotency, tăng khả năng quan sát hoặc cập nhật quy trình khôi phục. Sau khi thay đổi, chạy lại đúng kịch bản liên quan để xác minh hành vi mới.

## 14. Checklist trước khi hoàn tất

- [ ] Đã xác định luồng nghiệp vụ và các phụ thuộc quan trọng.
- [ ] SLI/SLO có công thức, mẫu số, cửa sổ đo và nguồn dữ liệu rõ ràng.
- [ ] Đã ghi baseline về latency, lỗi, throughput, tài nguyên và dữ liệu.
- [ ] Kịch bản chạy dài hạn theo dõi được xu hướng tài nguyên và hàng đợi.
- [ ] Fault injection có giả thuyết, phạm vi, ngưỡng dừng và phương án phục hồi.
- [ ] Quá tải được đánh giá cả lúc bão hòa lẫn lúc thoát tải.
- [ ] Failover được xác minh về thời gian, quyền ghi và tính đúng đắn dữ liệu.
- [ ] Retry, timeout và sự kiện gửi lặp không tạo hiệu ứng nghiệp vụ trùng.
- [ ] Khôi phục đã được đo bằng RTO/RPO và kiểm tra bằng dữ liệu thực tế.
- [ ] Báo cáo có bằng chứng đủ để tái hiện và kiểm tra kết luận.

Độ tin cậy cần được đánh giá liên tục qua nhiều góc nhìn: từng thành phần, toàn bộ luồng nghiệp vụ, dữ liệu và khả năng phục hồi. SLI/SLO cho biết cần đạt điều gì; kiểm thử dài hạn và fault injection cho biết hệ thống phản ứng ra sao; failover, đối soát và bài diễn tập khôi phục chứng minh dịch vụ có thể tiếp tục hoặc trở lại hoạt động với mức mất dữ liệu nằm trong giới hạn đã cam kết.
