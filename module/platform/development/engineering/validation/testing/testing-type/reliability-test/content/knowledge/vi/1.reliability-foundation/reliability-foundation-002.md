# Quan hệ giữa lỗi tiềm ẩn, sự cố thực thi và ảnh hưởng đến người dùng

Trong kiểm thử độ tin cậy, một lỗi trong mã nguồn hoặc cấu hình chỉ là điểm khởi đầu của rủi ro. Điều cần xác định là lỗi đó có thể được kích hoạt trong điều kiện nào, lan truyền qua những thành phần nào, có bị cơ chế bảo vệ chặn lại hay không, và cuối cùng người dùng có nhận thấy dịch vụ suy giảm hay mất dữ liệu không. Bài học này đặt các khái niệm đó vào cùng một chuỗi nhân quả để giúp thiết kế kịch bản kiểm thử có thể đo lường.

Phạm vi thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`: kiểm tra độ tin cậy của hệ thống qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Khi xây dựng kịch bản, cần xem xét cả lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và bằng chứng phục hồi theo RTO/RPO.

## 1. Phân biệt lỗi tiềm ẩn, trạng thái lỗi và hỏng hóc dịch vụ

Trong kỹ thuật độ tin cậy, chuỗi thường được mô tả bằng ba khái niệm có quan hệ nhưng không đồng nghĩa:

- **Fault (lỗi/khuyết tật tiềm ẩn):** nguyên nhân nằm trong phần mềm, cấu hình, hạ tầng, dữ liệu hoặc một phụ thuộc. Ví dụ: timeout được đặt quá dài, connection pool quá nhỏ, một nhánh xử lý bỏ sót kiểm tra quyền, hoặc replica không theo kịp luồng ghi.
- **Error (trạng thái sai lệch):** trạng thái bên trong hệ thống đã lệch khỏi trạng thái đúng mà thiết kế mong đợi. Ví dụ: hàng đợi tăng liên tục, bộ nhớ bị rò rỉ, dữ liệu trong replica bị trễ, hoặc một request giữ tài nguyên lâu hơn dự kiến.
- **Failure (hỏng hóc dịch vụ):** dịch vụ không còn đáp ứng hợp đồng đã cam kết với bên gọi hoặc người dùng. Ví dụ: request trả lỗi, phản hồi vượt ngưỡng độ trễ, trả dữ liệu sai hoặc thao tác đã xác nhận nhưng không được lưu bền vững.

Một fault có thể tồn tại lâu mà chưa tạo ra error. Một error có thể được phát hiện và cô lập trước khi trở thành failure. Failure có thể chỉ ảnh hưởng một chức năng hoặc một nhóm người dùng, không nhất thiết làm toàn bộ hệ thống ngừng hoạt động.

**Incident (sự cố vận hành)** là sự kiện cần được đội vận hành điều tra và xử lý. Một incident có thể bao gồm nhiều failure liên quan, hoặc một suy giảm nghiêm trọng chưa làm mọi request thất bại. Vì vậy, không nên dùng các từ fault, error, failure và incident thay thế cho nhau khi ghi nhận kết quả kiểm thử.

```mermaid
flowchart LR
    F[Fault: nguyên nhân tiềm ẩn] -->|điều kiện kích hoạt| E[Error: trạng thái nội bộ sai lệch]
    E -->|vượt qua cơ chế cô lập| S[Failure: vi phạm hợp đồng dịch vụ]
    S -->|ảnh hưởng hành trình người dùng| U[User impact: trải nghiệm hoặc dữ liệu bị ảnh hưởng]
    F --> G[Guardrails: timeout, giới hạn, dự phòng, kiểm tra]
    G -. ngăn chặn hoặc giới hạn .-> E
    G -. cô lập .-> S
```

Sơ đồ thể hiện một đường lan truyền có thể xảy ra, không phải quy luật bắt buộc. Các cơ chế bảo vệ có thể chặn chuỗi ở nhiều điểm. Một kịch bản reliability test tốt phải xác định rõ điểm kích hoạt, đường lan truyền dự kiến và bằng chứng cho thấy cơ chế bảo vệ đã hoạt động.

## 2. Vì sao một lỗi tiềm ẩn có thể trở thành sự cố

Lỗi chỉ bộc lộ khi gặp điều kiện kích hoạt phù hợp. Điều kiện đó có thể là tải tăng, dữ liệu bất thường, một dependency phản hồi chậm, node khởi động lại, mạng bị phân đoạn, chứng thư hết hạn hoặc một thao tác hiếm gặp. Kiểm thử chỉ chạy ở tải thấp và trong thời gian ngắn thường không tạo ra đủ điều kiện để phát hiện những lỗi này.

Sau khi được kích hoạt, sai lệch có thể lan truyền qua các tài nguyên dùng chung. Chẳng hạn, một dịch vụ phụ thuộc phản hồi chậm khiến request giữ worker lâu hơn. Worker bị chiếm dụng làm hàng đợi tăng; hàng đợi tăng khiến độ trễ cao hơn; client thử lại làm số request tăng thêm. Lỗi ban đầu ở một dependency vì thế có thể trở thành quá tải dây chuyền ở nhiều dịch vụ.

Các cơ chế như timeout, retry có giới hạn, circuit breaker, bulkhead, backpressure, cache, replica và failover giúp cắt hoặc thu hẹp chuỗi này. Tuy nhiên, bản thân cơ chế bảo vệ cũng có thể cấu hình sai. Retry không có giới hạn có thể khuếch đại tải; timeout quá dài giữ tài nguyên; failover thiếu fencing có thể tạo hai node cùng nhận quyền ghi; cache có thể phục vụ dữ liệu cũ quá lâu.

Khi phân tích một lỗi, hãy lần lượt hỏi:

1. Nguyên nhân tiềm ẩn nằm ở đâu và điều kiện nào kích hoạt nó?
2. Trạng thái sai lệch đầu tiên xuất hiện ở thành phần nào?
3. Tài nguyên, request hoặc dữ liệu nào mang sai lệch sang thành phần kế tiếp?
4. Cơ chế bảo vệ nào phải ngăn lan truyền, và nó có giới hạn rõ ràng không?
5. Nếu failure xảy ra, hành trình người dùng và dữ liệu nào bị ảnh hưởng?
6. Hệ thống phát hiện, chuyển đổi dự phòng và phục hồi ra sao?

## 3. Đo ảnh hưởng thay vì chỉ đếm lỗi kỹ thuật

Log có nhiều exception không tự động chứng minh người dùng bị ảnh hưởng nghiêm trọng. Ngược lại, một hệ thống có thể không phát sinh exception nhưng vẫn trả dữ liệu cũ hoặc phản hồi quá chậm. Vì vậy, kiểm thử cần nối tín hiệu nội bộ với các chỉ số phản ánh hợp đồng dịch vụ.

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ SLI hoặc bằng chứng |
|---|---|---|
| Khả dụng | Người dùng có hoàn thành thao tác hợp lệ không? | Tỷ lệ request hợp lệ hoàn tất thành công; tỷ lệ giao dịch hoàn thành |
| Độ trễ | Thao tác có hoàn tất trong thời gian chấp nhận được không? | p95/p99 latency theo hành trình hoặc endpoint |
| Tính đúng đắn | Kết quả trả về có đúng với quy tắc nghiệp vụ không? | Tỷ lệ kết quả đúng; kiểm tra invariant và đối soát |
| Độ mới dữ liệu | Dữ liệu đọc có đủ mới theo cam kết không? | Replication lag, tuổi dữ liệu, thời điểm cập nhật nhìn thấy được |
| Độ bền dữ liệu | Ghi nhận đã xác nhận có còn sau khởi động lại hoặc failover không? | Đối chiếu bản ghi đã ACK với dữ liệu sau phục hồi |

SLI (Service Level Indicator) là phép đo thực tế của chất lượng dịch vụ. SLO (Service Level Objective) là mục tiêu đặt cho SLI trong một cửa sổ thời gian xác định. Ví dụ, nhóm có thể chọn tỷ lệ giao dịch thanh toán hợp lệ hoàn tất thành công và p99 latency làm SLI, rồi xác lập SLO phù hợp với cam kết sản phẩm. Không nên lấy số liệu CPU hoặc số lượng exception làm đại diện duy nhất cho trải nghiệm người dùng.

Ảnh hưởng cũng cần được xác định theo **phạm vi (blast radius)** và **mức độ**: một tenant hay tất cả tenant, một vùng hay toàn hệ thống, đọc hay ghi, một tính năng phụ hay luồng doanh thu cốt lõi. Cần phân biệt lỗi thoáng qua, suy giảm kéo dài, dữ liệu sai có thể sửa và dữ liệu đã mất không thể tái tạo.

## 4. Ví dụ về đường lan truyền từ lỗi đến tác động

| Lỗi tiềm ẩn | Điều kiện kích hoạt và trạng thái sai lệch | Failure có thể quan sát | Ảnh hưởng cần kiểm tra |
|---|---|---|---|
| Connection pool đặt quá nhỏ | Tải đồng thời tăng; toàn bộ connection bị giữ lâu | Request timeout hoặc trả 5xx | Người dùng không hoàn tất thao tác; p95/p99 tăng |
| Dependency phản hồi chậm, retry không giới hạn | Dependency chậm; số lần gọi tăng và worker bị chiếm dụng | Nhiều dịch vụ cùng quá tải | Một lỗi cục bộ lan thành gián đoạn diện rộng |
| Replica không theo kịp ghi | Lưu lượng ghi tăng hoặc mạng chập chờn; replication lag tích lũy | Đọc từ replica trả dữ liệu cũ | Người dùng thấy trạng thái cũ, thao tác tiếp theo có thể dựa trên dữ liệu sai |
| Failover thiếu cơ chế fencing | Node cũ chưa bị thu hồi quyền ghi khi node mới được thăng cấp | Hai node có thể cùng nhận ghi | Xung đột, ghi đè hoặc mất tính nhất quán dữ liệu |
| Tài nguyên tăng dần trong thời gian dài | Leak bộ nhớ, file descriptor hoặc log không được dọn | Tiến trình chậm, bị OOM hoặc hết dung lượng | Dịch vụ suy giảm sau nhiều giờ hoặc nhiều ngày |

Ví dụ, connection pool nhỏ không nhất thiết gây lỗi khi chỉ có vài request. Khi tải tăng, pool cạn và request bắt đầu chờ. Nếu timeout ở tầng ứng dụng dài, worker tiếp tục bị giữ; nếu client tự retry, tải tăng thêm. Failure trực tiếp là request thất bại hoặc chậm, còn tác động cuối cùng là người dùng không thể hoàn tất giao dịch. Kiểm thử phải đo cả tỷ lệ giao dịch thành công, độ trễ và mức độ phục hồi sau khi tải trở về bình thường.

## 5. Chuyển chuỗi nhân quả thành kịch bản reliability test

Một kịch bản nên bắt đầu từ hành trình người dùng và SLI/SLO cần bảo vệ, sau đó mới chọn fault để tiêm vào hệ thống. Cách làm này giúp tránh một bài kiểm thử chỉ chứng minh rằng có thể làm CPU tăng hoặc node bị dừng mà không biết điều đó có ý nghĩa gì đối với dịch vụ.

**Bước 1 — Chọn hành trình và điều kiện nền.** Xác định chức năng cần bảo vệ, loại request hợp lệ, dữ liệu đầu vào, tải nền, topology và các dependency tham gia. Ghi lại baseline về tỷ lệ thành công, độ trễ, lỗi và trạng thái dữ liệu.

**Bước 2 — Nêu giả thuyết có thể bác bỏ.** Ví dụ: “Khi inventory service chậm, checkout phải dừng chờ trong giới hạn timeout, không tạo đơn hàng ở trạng thái không xác định, và các request không liên quan vẫn nằm trong SLO.” Giả thuyết cần mô tả cả hành vi mong đợi lẫn giới hạn tác động.

**Bước 3 — Chọn fault và điểm tiêm.** Có thể tiêm độ trễ, lỗi phản hồi, ngắt kết nối, packet loss, DNS failure, dừng node, giới hạn CPU/bộ nhớ hoặc làm chậm replica. Chỉ thay đổi một yếu tố chính trong mỗi lượt khi cần xác định nguyên nhân; sau đó mới kết hợp nhiều fault để kiểm tra tương tác.

**Bước 4 — Xác định cơ chế bảo vệ và tiêu chí pass/fail.** Ghi rõ timeout, retry budget, circuit breaker, giới hạn hàng đợi, hành vi fallback, điều kiện failover và invariant dữ liệu. Tiêu chí phải gắn với SLI/SLO và kết quả nghiệp vụ, chẳng hạn không có giao dịch trùng, không mất bản ghi đã xác nhận, dữ liệu đọc không vượt quá ngưỡng stale cho phép và dịch vụ phục hồi trong mục tiêu đã định.

**Bước 5 — Thu thập bằng chứng xuyên suốt.** Dùng correlation ID hoặc trace ID để nối request từ gateway qua các dependency. Thu thập metric, log, trace, sự kiện điều phối, trạng thái queue/replica và bản đối soát dữ liệu. Đồng bộ thời gian giữa các thành phần để dựng được timeline.

**Bước 6 — Khôi phục và xác minh sau thử nghiệm.** Ngừng fault, quan sát việc xả queue và ổn định tài nguyên, kiểm tra failback nếu có, rồi đối soát dữ liệu. Một bài test chưa hoàn tất khi endpoint đã trả 200 trở lại nhưng dữ liệu còn thiếu, trùng hoặc sai thứ tự.

Một mẫu mô tả kịch bản có thể dùng như sau (đây là cấu trúc tài liệu, không phải cú pháp của một công cụ cụ thể):

```yaml
scenario: inventory-dependency-latency
user_journey: checkout
precondition:
  - baseline_sli_recorded
  - test_data_and_cleanup_ready
injected_fault:
  component: inventory-service
  condition: elevated_latency
expected_controls:
  - bounded_timeout
  - bounded_retry
  - no_duplicate_order_or_charge
measurements:
  - checkout_success_rate
  - p95_and_p99_latency
  - dependency_error_rate
  - order_and_payment_consistency
recovery_evidence:
  - service_returns_to_slo
  - queued_work_drains
  - business_invariants_hold
```

## 6. Vai trò của chạy dài hạn, fault injection, failover và phục hồi

Các kỹ thuật kiểm thử bổ sung những góc nhìn khác nhau của cùng một chuỗi nhân quả:

- **Fault injection** chủ động tạo điều kiện kích hoạt để kiểm tra phản ứng của hệ thống. Tăng độ trễ dependency giúp kiểm tra timeout và retry; ngắt kết nối giúp kiểm tra xử lý lỗi mạng; dừng node giúp kiểm tra phát hiện và chuyển đổi dự phòng. Phải giới hạn phạm vi thử nghiệm, có điều kiện dừng và chuẩn bị cách khôi phục.
- **Long-running/soak test** duy trì tải trong thời gian đủ dài để bộc lộ lỗi tích lũy như memory leak, file descriptor tăng, log hoặc disk đầy, token/chứng thư hết hạn, queue tăng dần và replication lag không tự giảm. Theo dõi xu hướng theo thời gian, không chỉ so sánh số liệu ở đầu và cuối.
- **Failover test** kiểm tra toàn bộ quá trình phát hiện lỗi, quyết định chuyển đổi, định tuyến sang node dự phòng và bảo vệ quyền ghi. Cần kiểm tra thời gian gián đoạn, capacity của node dự phòng, request đang xử lý, retry của client và nguy cơ split-brain.
- **Recovery test** kiểm tra hệ thống sau khi failure đã xảy ra: dữ liệu được khôi phục đến đâu, dịch vụ trở lại mức chấp nhận được khi nào và các thao tác dang dở được xử lý thế nào. Việc khôi phục tiến trình không đồng nghĩa khôi phục đúng trạng thái nghiệp vụ.

Hai chỉ số cần đo riêng là:

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận sau gián đoạn. Khi kiểm thử, ghi thời điểm bắt đầu sự cố và thời điểm hành trình người dùng thực sự hoạt động trở lại theo tiêu chí đã định.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất. Khi kiểm thử, xác định điểm dữ liệu nhất quán cuối cùng được khôi phục và so sánh với các ghi nhận đã được xác nhận trước sự cố.

Ví dụ minh họa: sự cố bắt đầu lúc 10:00 và checkout đạt lại tiêu chí hoạt động lúc 10:08, RTO quan sát được là 8 phút. Nếu điểm dữ liệu nhất quán cuối cùng sau phục hồi tương ứng 09:57, RPO quan sát được là 3 phút. Các con số này chỉ có ý nghĩa khi mốc bắt đầu, tiêu chí dịch vụ phục hồi và cách xác định dữ liệu nhất quán được thống nhất trước bài test. RTO không phải thời gian chạy thao tác khôi phục thủ công; RPO cũng không phải thời gian cần để chép dữ liệu về máy chủ.

## 7. Ví dụ thực hành: dependency chậm trong luồng checkout

Giả sử luồng checkout gọi inventory để giữ hàng, payment để thu tiền và order service để ghi đơn. Một lỗi tiềm ẩn có thể là retry ở tầng checkout không có ngân sách chung. Khi inventory chậm, nhiều request được gửi lại; worker và connection bị chiếm dụng, trong khi payment hoặc order cũng bắt đầu nhận tải tăng. Người dùng có thể thấy checkout quay lâu, nhận lỗi hoặc thử lại nhiều lần. Rủi ro nghiệp vụ là tạo đơn trùng hoặc thu tiền nhưng không có đơn tương ứng.

Thiết kế bài test theo trình tự sau:

1. Tạo dữ liệu thử riêng, xác định khóa idempotency và ghi baseline của tỷ lệ checkout thành công, độ trễ, số đơn và số giao dịch thanh toán.
2. Tiêm độ trễ có kiểm soát vào inventory trong khi duy trì tải đại diện. Theo dõi thời điểm request bắt đầu chờ, timeout kích hoạt và retry phát sinh.
3. Kiểm tra checkout có dừng trong giới hạn, thông báo trạng thái rõ ràng và không xác nhận một kết quả chưa chắc chắn. Xác minh circuit breaker hoặc giới hạn retry ngăn tải lan sang payment và order.
4. Khôi phục inventory, quan sát queue và request đang chờ được xử lý. Đối soát đơn hàng với giao dịch thanh toán theo idempotency key; tìm đơn trùng, giao dịch mồ côi hoặc trạng thái đơn không hợp lệ.
5. Đánh giá SLI/SLO trong toàn bộ thời gian thử nghiệm và thời gian phục hồi. Ghi nhận thời gian dịch vụ trở lại ngưỡng, thời gian queue về bình thường và mọi sai lệch dữ liệu.

Bài test chỉ đạt khi các tiêu chí đã định được đáp ứng đồng thời: tác động nằm trong phạm vi chấp nhận được, SLI không vi phạm SLO ngoài ngưỡng cho phép, thao tác không tạo dữ liệu nghiệp vụ sai và hệ thống phục hồi hoàn toàn. Nếu endpoint hoạt động lại nhưng có giao dịch trùng, kết quả vẫn là fail.

## 8. Đánh giá kết quả và tránh kết luận sai

Một báo cáo có thể tái kiểm chứng cần ghi lại phiên bản ứng dụng, cấu hình, topology, dữ liệu và tải nền; fault được tiêm ở đâu, lúc nào, với cường độ và thời lượng nào; tiêu chí dừng; timeline phát hiện, failover và phục hồi; SLI trước, trong và sau thử nghiệm; cùng kết quả đối soát dữ liệu. Kèm trace/log/metric có mã liên kết để người khác có thể lần lại đường đi của request.

Tránh các kết luận sau:

- **“Không có lỗi nên hệ thống tin cậy.”** Có thể fault chưa được kích hoạt hoặc tín hiệu đo không bao phủ hành trình người dùng.
- **“Node dự phòng đã lên nên failover thành công.”** Cần chứng minh traffic đã chuyển, dịch vụ đạt tiêu chí, quyền ghi không bị trùng và dữ liệu nhất quán.
- **“Request trả thành công nên dữ liệu an toàn.”** Cần kiểm tra durability và đối soát các thao tác đã xác nhận.
- **“Đã khôi phục trong RTO nên bài test đạt.”** RTO không thay thế RPO, SLI/SLO, kiểm tra tính đúng đắn và phạm vi ảnh hưởng.
- **“Một lần chạy pass chứng minh hệ thống luôn an toàn.”** Kết quả chỉ có giá trị trong điều kiện, cấu hình, tải và phạm vi đã kiểm tra; cần lặp lại ở các tình huống đại diện và sau thay đổi quan trọng.

Khi phát hiện sai lệch, báo cáo nên nối được nguyên nhân ban đầu với trạng thái lỗi, failure, ảnh hưởng người dùng và cơ chế bảo vệ đã hoạt động hoặc thất bại. Từ đó, nhóm có thể quyết định sửa nguyên nhân, bổ sung giới hạn, cải thiện quan sát, điều chỉnh SLO hoặc thiết kế lại quy trình failover và phục hồi. Mục tiêu cuối cùng của reliability testing là chứng minh bằng số liệu và bằng chứng dữ liệu rằng hệ thống có thể chịu lỗi, giới hạn tác động và phục hồi theo mức dịch vụ đã cam kết.
