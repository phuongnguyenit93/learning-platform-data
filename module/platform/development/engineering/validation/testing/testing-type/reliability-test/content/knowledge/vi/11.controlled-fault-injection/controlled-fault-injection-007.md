# Tách lỗi dự kiến khỏi lỗi do công cụ thử nghiệm

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), fault injection chủ động tạo ra một điều kiện bất thường để kiểm tra hệ thống có phát hiện, cô lập và phục hồi đúng cách hay không. Tuy nhiên, kết quả thử nghiệm chỉ có ý nghĩa khi nhóm biết chắc điều kiện lỗi đã được áp dụng lên đúng thành phần, đúng phạm vi và trong đúng khoảng thời gian. Nếu load generator ngừng gửi tải, bộ điều phối mất kết nối, tác nhân tiêm lỗi bị dừng hoặc pipeline quan sát bị gián đoạn, biểu hiện thu được có thể giống sự cố của hệ thống đích.

Bài học này hướng dẫn cách phân biệt lỗi dự kiến được tiêm vào hệ thống với lỗi phát sinh từ công cụ hoặc môi trường thử nghiệm. Trọng tâm là xác minh đường đi của lệnh tiêm lỗi, kiểm tra sức khỏe của load generator và injector, dùng tín hiệu quan sát độc lập, xác định trạng thái khi mất kết nối và thu thập bằng chứng đủ để kết luận lần chạy hợp lệ. Những nguyên tắc này giúp đánh giá fault injection mà không nhầm lỗi của phép thử với lỗi của sản phẩm.

Sau bài học, bạn có thể:

- Phân biệt lỗi mục tiêu, lỗi của injector, lỗi của load generator, bộ điều phối và hệ thống quan sát.
- Mô tả kiến trúc thử nghiệm và các failure domain liên quan.
- Xác minh lỗi đã được áp dụng, duy trì và gỡ bỏ đúng phạm vi.
- Thiết kế heartbeat, timeout, TTL, lease và cơ chế dừng độc lập.
- Nhận biết khi nào kết quả là đạt, không đạt, không hợp lệ hoặc chưa đủ bằng chứng.
- Xử lý tình huống công cụ mất kết nối mà không giả định fault đã tự biến mất.
- Ghi nhận timeline, metric, log, trace và bằng chứng phục hồi để hỗ trợ kết luận.

## 1. Vì sao phải tách lỗi của hệ thống và lỗi của phép thử?

Fault injection tạo ra một nguyên nhân có chủ đích, chẳng hạn làm chậm lời gọi đến dịch vụ phụ thuộc, từ chối một tỷ lệ kết nối, dừng một worker hoặc làm mất khả năng truy cập một nút thử nghiệm. Nhóm quan sát xem hệ thống phản ứng thế nào: lỗi có được phát hiện không, chức năng thiết yếu có tiếp tục hoạt động không, dữ liệu có nhất quán không và dịch vụ có phục hồi trong giới hạn SLO/RTO/RPO không.

Nhưng một lần chạy còn phụ thuộc vào nhiều thành phần phụ trợ:

- **Load generator:** tạo lưu lượng và dữ liệu thử.
- **Fault injector:** áp dụng điều kiện lỗi lên thành phần mục tiêu.
- **Orchestrator/controller:** điều phối lịch chạy, cấu hình, trạng thái và thao tác dừng.
- **Agent hoặc daemon:** thực thi lệnh trên máy, container, mạng hoặc nền tảng thử nghiệm.
- **Observability pipeline:** thu thập metric, log, trace và sự kiện.
- **Control channel:** kênh điều khiển và xác nhận trạng thái của công cụ.
- **Test environment:** máy chủ, mạng, quyền truy cập và tài nguyên nơi phép thử diễn ra.

Nếu một thành phần trong số này lỗi, dữ liệu có thể không còn phản ánh trạng thái thực của hệ thống đích.

Ví dụ, nhóm dự kiến làm cổng thanh toán phản hồi chậm để kiểm tra timeout và retry. Nếu load generator đồng thời bị treo, số yêu cầu gửi đến Order API giảm mạnh. Dashboard có thể cho thấy error rate giảm và latency trở lại bình thường, nhưng điều đó không chứng minh hệ thống đã xử lý tốt lỗi thanh toán. Có thể đơn giản là không còn đủ yêu cầu đi vào hệ thống.

Một ví dụ khác: injector thêm quy tắc trì hoãn mạng rồi mất kết nối với controller. Kết nối điều khiển biến mất không đồng nghĩa quy tắc đã được gỡ. Fault có thể vẫn tồn tại trên máy đích cho đến khi có thao tác cleanup độc lập hoặc TTL hết hạn.

Vì vậy, mọi kết luận cần trả lời được ba câu hỏi:

1. Điều kiện lỗi dự kiến có thực sự xảy ra ở thành phần mục tiêu không?
2. Các công cụ tạo tải, điều khiển và quan sát có hoạt động đủ tốt để phép thử có thể diễn giải không?
3. Sau khi kết thúc, fault đã được gỡ và hệ thống đích đã trở về trạng thái chấp nhận được chưa?

## 2. Phân biệt các failure domain

Hãy phân loại nguồn lỗi trước khi thiết kế kịch bản. Mỗi loại có dấu hiệu và cách xác minh khác nhau.

| Failure domain | Ví dụ | Dấu hiệu thường thấy | Cách xác minh |
|---|---|---|---|
| Hệ thống đích | API timeout, database chậm, worker chết | SLI suy giảm, lỗi ở trace của dịch vụ, tài nguyên đích thay đổi | Probe độc lập, log/metric tại đích, trạng thái nghiệp vụ |
| Điều kiện fault dự kiến | Network delay, packet loss, reject, process stop có chủ đích | Sự kiện injector xác nhận áp dụng; tín hiệu mục tiêu khớp giả thuyết | Đối chiếu fault ID, scope, timestamp và tín hiệu ở đích |
| Fault injector | Agent chết, quyền bị thu hồi, lệnh không được áp dụng, cleanup thất bại | Thiếu ACK, heartbeat mất, bộ đếm injection không tăng, trạng thái không rõ | Kiểm tra injector qua kênh độc lập và xác minh trực tiếp trên đích |
| Load generator | Worker tạo tải dừng, máy tạo tải quá tải, dữ liệu đầu vào cạn | Offered load giảm, lỗi phía client tăng, CPU máy tạo tải cao | Theo dõi offered rate, completed rate và sức khỏe từng generator |
| Orchestrator/controller | Job bị hủy, scheduler treo, controller mất kết nối | Không có sự kiện điều phối, trạng thái job không cập nhật | Kiểm tra controller và nhật ký job độc lập |
| Observability pipeline | Collector lỗi, mất log, metric bị trễ | Khoảng trống dữ liệu, số mẫu giảm, ingest lag tăng | Health metric của collector và nguồn quan sát thứ hai |
| Môi trường thử nghiệm | Mạng dùng chung nghẽn, máy chủ hết đĩa, thay đổi cấu hình | Nhiều thành phần không liên quan cùng suy giảm | Theo dõi hạ tầng và đối chiếu thay đổi môi trường |

Một sự cố có thể thuộc nhiều failure domain cùng lúc. Ví dụ, injector mất kết nối đúng lúc hệ thống đích bị quá tải. Khi đó không thể kết luận chỉ dựa trên một alert; cần dựng timeline và tìm bằng chứng độc lập cho từng trạng thái.

### 2.1 Phân biệt lỗi mục tiêu và lỗi công cụ

Một lỗi ở hệ thống đích thường xuất hiện trong tín hiệu của chính thành phần bị tác động và các thành phần phụ thuộc. Lỗi công cụ thường xuất hiện ở nguồn tạo tải, injector, controller hoặc pipeline quan sát. Tuy vậy, ranh giới không tuyệt đối: công cụ có thể làm quá tải hệ thống đích, hoặc pipeline quan sát có thể dùng chung tài nguyên với sản phẩm.

Hãy kiểm tra đồng thời:

- **Offered load:** số yêu cầu mà load generator dự định gửi.
- **Sent load:** số yêu cầu thực sự rời khỏi generator.
- **Received load:** số yêu cầu hệ thống đích ghi nhận.
- **Completed load:** số yêu cầu có kết quả cuối.
- **Injection count:** số thao tác fault đã được áp dụng và xác nhận.
- **Target effect:** tín hiệu ở thành phần mục tiêu cho thấy fault có tác động.
- **Observation health:** khả năng thu thập và lưu bằng chứng trong toàn bộ lần chạy.

Nếu offered load ổn định nhưng sent load giảm, vấn đề có thể nằm ở generator hoặc mạng giữa generator và đích. Nếu sent load ổn định nhưng received load giảm, cần kiểm tra đường truyền, gateway và hệ thống đích. Nếu received load ổn định nhưng completed load giảm, có thể dịch vụ xử lý đang chậm hoặc lỗi. Những số liệu này giúp định vị vấn đề thay vì suy luận từ một biểu đồ đơn lẻ.

## 3. Kiến trúc thử nghiệm và đường điều khiển

Một thiết kế dễ kiểm tra cần tách đường điều khiển khỏi đường dữ liệu được thử nghiệm. Đường dữ liệu là nơi fault được áp dụng và lưu lượng nghiệp vụ đi qua. Đường điều khiển dùng để bắt đầu, xác minh, gia hạn, dừng và gỡ fault.

Luồng tổng quát:

**Orchestrator/controller** điều phối **load generator** và **fault injector**. Load generator gửi lưu lượng nghiệp vụ đến **target system**; injector áp dụng điều kiện lỗi lên target. Target gửi metric, log và trace đến observability collector. Controller, generator và injector cũng gửi trạng thái sức khỏe riêng. Một kênh kiểm tra độc lập xác minh target và trạng thái fault khi đường điều khiển chính không hoạt động.

Trong sơ đồ này, controller điều phối hoạt động nhưng không nên là nguồn duy nhất để xác nhận trạng thái thực. Khi controller mất kết nối, nhóm vẫn cần cách kiểm tra độc lập xem fault có đang tồn tại trên đích, load generator có tiếp tục chạy và hệ thống có phục vụ được hay không.

### 3.1 Tách control plane và data plane

- **Control plane:** lệnh bắt đầu/dừng, cấu hình fault, trạng thái job, heartbeat và xác nhận thao tác.
- **Data plane:** lưu lượng nghiệp vụ, lỗi thực tế được tạo ra, kết quả xử lý và trạng thái dữ liệu.

Một lệnh start fault được controller gửi đi chỉ chứng minh yêu cầu đã được phát ra. Cần thêm xác nhận agent đã nhận, injector đã áp dụng, và tín hiệu tại đích cho thấy fault có hiệu lực.

Tương tự, lệnh stop fault được gửi đi chưa chứng minh điều kiện lỗi đã biến mất. Phải xác minh trạng thái trên đích và chạy probe nghiệp vụ sau cleanup.

### 3.2 Tránh dùng chung một đường phụ thuộc để tự xác minh

Nếu fault làm gián đoạn chính mạng đang dùng để điều khiển injector, controller có thể không biết trạng thái fault. Nếu hệ thống quan sát phụ thuộc vào cùng cluster đang bị thử, nhóm có thể mất metric đúng lúc cần chúng nhất.

Hãy thiết kế kênh xác minh thứ hai phù hợp với môi trường, ví dụ:

- kiểm tra trạng thái agent từ một kênh quản trị riêng;
- kiểm tra cấu hình fault trực tiếp trên máy đích qua quyền được giới hạn;
- probe từ một vùng mạng độc lập;
- thu log cục bộ hoặc event journal để đồng bộ sau khi kết nối trở lại;
- theo dõi health metric của load generator và collector ở ngoài hệ thống mục tiêu.

Không phải mọi môi trường đều cần một hạ tầng giám sát thứ hai hoàn chỉnh. Nhưng với thử nghiệm có thể làm mất kết nối điều khiển hoặc quan sát, phải xác định trước bằng chứng thay thế và cách phục hồi khi kênh chính mất.

## 4. Mô tả fault bằng trạng thái và bằng chứng

Mỗi fault nên có một định danh riêng và một hồ sơ mô tả đủ để kiểm tra. Không nên chỉ ghi “đã bật chaos” hoặc “đã gây lỗi mạng”.

Một hồ sơ fault tối thiểu gồm:

| Trường | Ý nghĩa |
|---|---|
| Fault ID | Mã duy nhất để liên kết lệnh, sự kiện, log và báo cáo |
| Target | Thành phần, instance, vùng hoặc dependency chịu tác động |
| Fault type | Delay, packet loss, reject, process stop hoặc dạng lỗi đã chọn |
| Scope | Tỷ lệ request, tập instance, route hoặc vùng được tác động |
| Start condition | Điều kiện bắt đầu và thời điểm dự kiến |
| Duration / TTL | Thời gian tối đa fault được phép tồn tại |
| Expected signal | Metric, log, trace hoặc trạng thái dự kiến tại đích |
| Stop condition | Điều kiện dừng thủ công hoặc tự động |
| Cleanup method | Cách gỡ fault và xác minh đã gỡ |
| Owner | Người hoặc nhóm chịu trách nhiệm và kênh liên lạc |

Nên biểu diễn trạng thái fault theo vòng đời rõ ràng:

**Planned → Requested → Applied → Verified → Active → StopRequested → Removed → RecoveryVerified**

Trong đó:

- **Planned:** đã xác định mục tiêu và phạm vi.
- **Requested:** controller đã gửi yêu cầu.
- **Applied:** agent xác nhận đã áp dụng điều kiện lỗi.
- **Verified:** tín hiệu tại target xác nhận fault có hiệu lực.
- **Active:** cửa sổ quan sát đang diễn ra.
- **StopRequested:** đã yêu cầu dừng.
- **Removed:** điều kiện lỗi đã được gỡ trên target.
- **RecoveryVerified:** probe, SLI và dữ liệu xác nhận hệ thống đã phục hồi.

Nếu mất ACK hoặc heartbeat ở bất kỳ giai đoạn nào, chuyển trạng thái sang **Unknown**. Trạng thái Unknown có nghĩa là nhóm chưa biết fault còn hiệu lực hay không. Không tự chuyển Unknown thành Removed chỉ vì controller không còn nhìn thấy agent.

## 5. Xác minh fault đã được áp dụng

Trước khi đánh giá phản ứng của hệ thống, cần chứng minh fault đã đến đúng mục tiêu.

Một quy trình xác minh nên có ba lớp:

1. **Lệnh được gửi:** controller ghi nhận fault ID, target, cấu hình, thời gian và kết quả gửi.
2. **Injector thực thi:** agent xác nhận đã nhận lệnh và trả trạng thái áp dụng; log hoặc event tại agent ghi lại thao tác.
3. **Đích chịu tác động:** metric, log, trace hoặc probe độc lập tại hệ thống đích thể hiện dấu hiệu phù hợp với giả thuyết.

Ví dụ, khi tạo độ trễ cho lời gọi đến một dependency, các bằng chứng có thể gồm:

- injector xác nhận áp dụng độ trễ cho đúng đích và đúng scope;
- số request đi qua đường bị tác động phù hợp với tỷ lệ đã chọn;
- trace của caller cho thấy span đến dependency tăng thời gian;
- metric của dependency và caller thay đổi theo dự kiến;
- các đường gọi không thuộc scope không bị ảnh hưởng ngoài dự kiến.

Nếu injector báo thành công nhưng trace không có thay đổi, có thể fault chưa đi qua request được thử, target selector sai hoặc hệ thống dùng một đường kết nối khác. Khi đó, lần chạy chưa đủ bằng chứng để đánh giá khả năng chống chịu.

Nếu hệ thống đích suy giảm nhưng injector không có ACK, không được mặc định rằng fault đã được áp dụng. Có thể có sự cố độc lập, thay đổi môi trường hoặc một lỗi khác trùng thời điểm. Hãy phân loại kết quả là chưa xác định cho đến khi có bằng chứng phân biệt.

### 5.1 Dùng control probe

Control probe là yêu cầu kiểm tra không chịu fault hoặc đi qua một đường độc lập. Nó giúp so sánh tác động giữa đường bị tiêm lỗi và đường đối chứng.

Ví dụ, nếu chỉ một dependency hoặc một nhóm instance chịu fault, hãy so sánh:

- request đi qua target bị tác động;
- request đi qua target tương đương không bị tác động;
- health check nội bộ của dependency;
- probe từ vùng mạng độc lập.

Control probe phải được thiết kế để không làm thay đổi đáng kể tải hoặc hành vi hệ thống. Ghi rõ probe có được loại khỏi SLI nghiệp vụ hay không để tránh làm sai số liệu.

### 5.2 Dùng thời gian và mã tương quan

Mọi nguồn bằng chứng nên có thời gian đồng bộ và mã liên kết:

- run_id: định danh lần chạy;
- fault_id: định danh fault;
- target_id: định danh thành phần chịu tác động;
- request_id hoặc trace_id: định danh yêu cầu;
- event_time: thời điểm sự kiện xảy ra;
- observed_time: thời điểm hệ thống quan sát nhận được sự kiện.

Phân biệt thời điểm xảy ra và thời điểm được thu thập rất quan trọng. Collector có thể nhận log trễ sau khi kết nối phục hồi; nếu chỉ dùng thời điểm ingest, timeline có thể bị đảo thứ tự.

## 6. Xác minh load generator và chất lượng tải

Một lần fault injection cần tải đủ ổn định để phản ứng của hệ thống có thể diễn giải. Load generator quá tải có thể tự giảm tốc độ gửi, làm kết quả trông như hệ thống đích đã phục hồi.

Theo dõi ở từng generator:

- offered rate, sent rate và completed rate;
- số virtual users hoặc worker đang hoạt động;
- CPU, bộ nhớ, network throughput và file descriptor;
- thời gian chờ lập lịch, queue nội bộ và lỗi phía client;
- số lần retry do chính generator thực hiện;
- phân bố latency được đo tại client;
- số mẫu thực tế trong từng cửa sổ đo.

Phân biệt lỗi của client thử nghiệm với lỗi của ứng dụng. Ví dụ, generator có thể timeout trước khi ứng dụng trả lời; nếu chỉ đếm timeout ở client, nhóm chưa biết request có tới server hay không và server đã xử lý đến bước nào.

Nếu dùng nhiều máy tạo tải, so sánh số liệu từng máy. Một generator chết có thể làm tổng lưu lượng giảm trong khi các generator khác vẫn bình thường. Cần có ngưỡng tối thiểu về offered load và tỷ lệ generator khỏe để xác nhận cửa sổ đo hợp lệ.

## 7. Xác minh pipeline quan sát

Không thể kết luận hệ thống không có lỗi chỉ vì dashboard không hiển thị lỗi. Pipeline metric, log hoặc trace có thể đang mất dữ liệu.

Theo dõi sức khỏe của hệ thống quan sát:

- collector heartbeat và trạng thái scrape;
- ingest rate, queue depth và ingest lag;
- số mẫu bị drop hoặc bị từ chối;
- trạng thái exporter/agent tại từng host;
- lỗi ghi log, đầy đĩa hoặc giới hạn lưu trữ;
- tỷ lệ trace được lấy mẫu và lý do loại bỏ;
- độ trễ giữa event time và observed time.

Nên có một tín hiệu canary quan sát: một metric, log hoặc trace thử được tạo theo chu kỳ và xác nhận xuất hiện ở nơi lưu trữ. Nếu canary biến mất, nhóm biết pipeline quan sát có vấn đề và không nên diễn giải khoảng trống như “không có lỗi”.

Khi pipeline chính mất dữ liệu, dùng nguồn thay thế đã chuẩn bị như log cục bộ, event journal, thống kê từ generator hoặc probe độc lập. Ghi rõ dữ liệu nào bị thiếu và không nội suy thành kết quả chắc chắn.

## 8. Xử lý khi injector hoặc controller mất kết nối

Đây là tình huống cần có quy trình rõ trước khi chạy. Mất kết nối điều khiển không cho biết fault đã kết thúc. Một agent có thể đã áp dụng quy tắc trên target rồi mất liên lạc; quy tắc vẫn hoạt động dù controller không còn nhận heartbeat.

### 8.1 Các trạng thái có thể xảy ra

| Trạng thái khi mất kết nối | Ý nghĩa | Hành động xác minh |
|---|---|---|
| Lệnh chưa đến agent | Fault có thể chưa được áp dụng | Kiểm tra ACK, trạng thái job và target |
| Agent nhận lệnh nhưng chưa áp dụng | Kết quả chưa chắc chắn | Kiểm tra event log và trạng thái trực tiếp trên target |
| Fault đã áp dụng, agent mất kết nối | Fault có thể vẫn tồn tại | Kiểm tra qua kênh độc lập và thực hiện cleanup nếu còn hiệu lực |
| Agent vẫn chạy nhưng heartbeat bị mất | Có thể chỉ lỗi kênh điều khiển | Kiểm tra health tại agent và dấu hiệu fault trên target |
| Cleanup đã chạy nhưng ACK bị mất | Không biết chắc fault đã được gỡ | Xác minh cấu hình target và chạy probe phục hồi |
| Controller chết, agent còn chạy | Lịch dừng tự động có thể không được gửi | Dựa vào TTL/lease và cơ chế cleanup độc lập đã thiết kế |

### 8.2 Nguyên tắc xử lý

1. Đánh dấu trạng thái lần chạy là UNKNOWN hoặc INTERRUPTED; ghi lại thời điểm mất kết nối.
2. Tạm dừng tạo fault mới và không tự động gửi lại lệnh có thể gây tác động lặp.
3. Kiểm tra sức khỏe load generator, injector, controller và pipeline quan sát qua các kênh độc lập.
4. Xác minh fault trên target: cấu hình, rule, process, route hoặc trạng thái dependency tương ứng.
5. Nếu fault còn hiệu lực hoặc trạng thái không an toàn, thực hiện cleanup theo runbook đã được phê duyệt.
6. Sau cleanup, xác nhận bằng probe nghiệp vụ, metric và trạng thái dữ liệu.
7. Chỉ tiếp tục hoặc chạy lại khi trạng thái môi trường đã rõ và nguyên nhân mất kết nối được xử lý.
8. Đánh dấu cửa sổ dữ liệu bị gián đoạn; không gộp nó vào kết quả SLO như một phép đo đầy đủ.

Nếu không thể xác minh trạng thái target, giữ lần chạy ở trạng thái chưa xác định và chuyển cho người vận hành có quyền truy cập phù hợp. Không đoán rằng fault đã hết hoặc tự tạo thêm thao tác để “thử xem” khi trạng thái trước đó chưa rõ.

## 9. Thiết kế cơ chế an toàn cho fault kéo dài

Một fault có thời lượng xác định vẫn có thể kéo dài ngoài dự kiến nếu controller hoặc injector mất kết nối. Vì vậy, giới hạn thời gian phải được thực thi ở gần nơi fault được áp dụng và có cơ chế dừng độc lập.

### 9.1 TTL và lease

**TTL (time to live)** đặt thời gian tối đa mà một fault được phép tồn tại. Hết TTL, thành phần thực thi tự gỡ điều kiện lỗi hoặc đưa target về cấu hình an toàn đã xác định.

**Lease** là quyền thực thi có thời hạn cần được gia hạn định kỳ. Nếu agent không nhận được gia hạn hợp lệ, lease hết hạn và agent thực hiện hành động cleanup. Cách này giúp xử lý tình huống controller biến mất nhưng agent vẫn còn chạy.

TTL/lease cần được lưu và kiểm tra ở phía thực thi, không chỉ ở giao diện controller. Nếu chỉ controller biết thời hạn, việc controller chết có thể làm mất luôn khả năng gửi lệnh dừng.

### 9.2 Kill switch và cleanup độc lập

Chuẩn bị một cơ chế dừng có thể gọi qua đường điều khiển khác với đường bị fault. Kill switch cần:

- xác định chính xác run ID và fault ID;
- dừng việc tạo thêm fault;
- gỡ các điều kiện lỗi đang còn hiệu lực;
- ghi nhận kết quả cleanup;
- tạo sự kiện để đối chiếu;
- cho phép kiểm tra lại target sau khi gỡ.

Cleanup nên có tính lặp an toàn (idempotent): gọi lại không tạo thêm tác động và không làm trạng thái xấu hơn. Tuy nhiên, thao tác cleanup vẫn cần xác minh kết quả; phản hồi “lệnh đã nhận” không đủ chứng minh cấu hình đã trở về bình thường.

### 9.3 Giới hạn phạm vi và thời gian

Trước khi bắt đầu, xác định:

- target cụ thể và selector được phép;
- tỷ lệ hoặc số lượng thành phần tối đa chịu fault;
- thời gian fault tối đa và thời gian gia hạn;
- ngưỡng SLI, tài nguyên hoặc dữ liệu buộc phải dừng;
- người chịu trách nhiệm và kênh liên hệ;
- đường cleanup và probe xác nhận;
- điều kiện để được phép mở rộng phạm vi.

Với một bài thử có thể làm mất kết nối quản trị, cần kiểm tra TTL, lease và cleanup trong môi trường phù hợp trước khi chạy trên target chính. Không dựa vào một nút Stop trên giao diện nếu nút đó dùng chính kết nối có thể bị fault.

## 10. Phân loại tính hợp lệ của kết quả

Không phải mọi lần chạy đều nên được kết luận đơn giản là pass hoặc fail. Cần phân biệt kết quả hệ thống với tính hợp lệ của phép thử.

| Trạng thái kết quả | Điều kiện | Cách báo cáo |
|---|---|---|
| Valid — Pass | Fault được xác minh, tải và quan sát hợp lệ, hệ thống đáp ứng tiêu chí | Hệ thống xử lý đúng trong điều kiện đã thử |
| Valid — Fail | Fault được xác minh, phép thử hợp lệ, hệ thống vi phạm tiêu chí | Ghi rõ SLI/SLO hoặc hành vi phục hồi không đạt |
| Invalid — Injection not verified | Không chứng minh fault đã đến target | Không kết luận hệ thống chống chịu tốt |
| Invalid — Tool failure | Generator, injector hoặc controller lỗi làm sai tải/phạm vi | Nêu failure domain và cửa sổ bị ảnh hưởng |
| Inconclusive — Evidence gap | Fault có thể đã xảy ra nhưng thiếu dữ liệu để xác định tác động | Cần bổ sung quan sát hoặc chạy lại |
| Interrupted — Safety stop | Phép thử bị dừng theo ngưỡng bảo vệ | Ghi lý do dừng, trạng thái target và kết quả cleanup |

Ví dụ: injector xác nhận áp dụng fault, trace ở target cho thấy độ trễ tăng đúng phạm vi, load generator duy trì tải và observability canary hoạt động. Nếu hành trình vượt SLO, đây là Valid — Fail.

Ngược lại, nếu injector mất heartbeat và load generator đồng thời giảm offered rate, không thể kết luận target đã vượt qua fault. Đây là Invalid — Tool failure hoặc Inconclusive tùy bằng chứng còn lại.

Nếu fault đã được xác minh nhưng pipeline trace bị mất một phần, các metric và log độc lập vẫn có thể hỗ trợ kết luận một phần. Báo cáo cần ghi rõ phạm vi bằng chứng còn đáng tin cậy, thay vì đánh đồng toàn bộ lần chạy là hợp lệ hoặc vô hiệu.

## 11. Ví dụ: kiểm tra timeout của dịch vụ thanh toán

Giả sử nhóm muốn xác minh Order API xử lý đúng khi dịch vụ thanh toán phản hồi chậm. Mục tiêu là kiểm tra timeout, retry, trạng thái giao dịch chưa rõ và khả năng tiếp tục hành trình sau khi dependency phục hồi.

### 11.1 Thiết kế

- Chọn môi trường kiểm thử cô lập và cổng thanh toán giả lập.
- Ghi run ID, fault ID, target dependency, tỷ lệ request chịu fault và thời lượng tối đa.
- Xác định baseline của tỷ lệ hoàn tất đơn, p95/p99, timeout, retry và số giao dịch chưa đối soát.
- Xác nhận load generator đủ năng lực và có offered/sent/completed counters.
- Xác nhận injector, TTL, lease, kill switch và cleanup đã được thử trước.
- Bảo đảm metric, log, trace và control probe không phụ thuộc hoàn toàn vào đường mạng bị làm chậm.

### 11.2 Thực hiện và quan sát

1. Bắt đầu tải theo hồ sơ đã thống nhất và xác nhận generator khỏe.
2. Gửi lệnh áp dụng độ trễ với fault ID cụ thể.
3. Xác nhận injector nhận lệnh, áp dụng đúng target và phát event.
4. Kiểm tra trace của Order API cho thấy span thanh toán bị kéo dài; đối chiếu metric timeout/retry.
5. Theo dõi offered load, sent load, received load và completed load để phát hiện generator tự giảm tải.
6. Quan sát SLI hành trình, trạng thái đơn, số giao dịch chưa rõ và dữ liệu đối soát.
7. Dừng fault theo kế hoạch hoặc khi đạt điều kiện dừng; xác nhận cleanup qua kênh độc lập.
8. Chạy control probe và giao dịch kiểm tra sau fault; xác minh hàng đợi, retry và dữ liệu đã trở về trạng thái chấp nhận được.

### 11.3 Nếu injector mất kết nối giữa lần chạy

Giả sử controller không nhận heartbeat ngay sau khi fault đã được xác nhận. Nhóm ghi trạng thái UNKNOWN, dừng việc mở rộng thử nghiệm và kiểm tra target qua kênh quản trị độc lập. Nếu độ trễ vẫn đang được áp dụng, nhóm thực hiện cleanup bằng cơ chế đã chuẩn bị hoặc chờ TTL/lease theo chính sách an toàn, sau đó xác minh bằng probe.

Nếu không thể xác minh fault đã được gỡ, không bắt đầu lần chạy kế tiếp trên cùng target. Báo cáo ghi rõ khoảng thời gian không có trạng thái điều khiển, bằng chứng tại target, kết quả cleanup và các cửa sổ metric không thể dùng để kết luận.

### 11.4 Kết quả mong đợi

- Fault được áp dụng đúng target, đúng scope và đúng thời gian.
- Offered load của generator nằm trong giới hạn sai số đã định.
- Order API xử lý timeout/retry theo chính sách và không gây nhân đôi thanh toán.
- Hành trình có trạng thái xác định hoặc thông báo phù hợp.
- Cleanup được xác minh, dependency và target phục hồi.
- Các giao dịch chưa rõ được đối soát và dữ liệu không bị mất hoặc trùng.
- Hồ sơ có đủ sự kiện và tín hiệu để phân biệt lỗi hệ thống với lỗi công cụ.

## 12. Hồ sơ bằng chứng và timeline

Một báo cáo fault injection cần cho người đọc biết điều gì đã được chủ động thay đổi, công cụ nào thực hiện, target phản ứng ra sao và liệu lần chạy có hợp lệ.

Lưu tối thiểu:

| Nhóm bằng chứng | Nội dung |
|---|---|
| Run metadata | Run ID, thời điểm, môi trường, phiên bản, cấu hình và người chịu trách nhiệm |
| Fault metadata | Fault ID, target, loại fault, scope, TTL/lease và trạng thái |
| Injector | Lệnh gửi/nhận, ACK, heartbeat, event áp dụng, stop và cleanup |
| Load generator | Offered/sent/received/completed rate, sức khỏe máy tạo tải, lỗi phía client |
| Target | Metric, log, trace, health probe, trạng thái dịch vụ và dữ liệu |
| Observability | Collector health, ingest lag, dropped samples, canary và khoảng dữ liệu thiếu |
| Safety | Kill switch, điều kiện dừng, thao tác cleanup và người xác nhận |
| Recovery | Probe sau fault, SLI trở lại, backlog, đối soát dữ liệu và RTO/RPO nếu áp dụng |
| Conclusion | Validity, pass/fail/inconclusive, giới hạn và hành động tiếp theo |

Ví dụ timeline rút gọn:

| Thời điểm | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Baseline bắt đầu | SLI, load counters, resource metrics |
| T1 | Controller gửi fault | Run ID, fault ID, target, cấu hình |
| T2 | Injector xác nhận áp dụng | Agent event và trạng thái target |
| T3 | Target biểu hiện fault | Trace, timeout, latency và error metrics |
| T4 | Mất heartbeat injector | Control channel event, trạng thái chuyển UNKNOWN |
| T5 | Xác minh ngoài băng | Probe độc lập và trạng thái fault trên target |
| T6 | Cleanup | Sự kiện gỡ fault và kết quả xác minh |
| T7 | Phục hồi được xác nhận | Probe nghiệp vụ, SLI, dữ liệu và backlog |
| T8 | Kết thúc đánh giá | Kết luận tính hợp lệ và giới hạn dữ liệu |

Thời gian phải được đồng bộ giữa controller, agent, generator, target và collector. Nếu không thể đồng bộ hoàn toàn, lưu cả thời điểm tại nguồn và thời điểm nhận để ước lượng độ trễ truyền sự kiện.

## 13. Những sai lầm thường gặp

- **Coi lệnh gửi thành công là fault đã áp dụng:** lệnh có thể chưa đến target hoặc selector không khớp. Cần ACK của injector và tín hiệu tại đích.
- **Coi mất heartbeat là fault đã kết thúc:** agent có thể đã áp dụng điều kiện lỗi và tiếp tục duy trì nó. Hãy xác minh target qua kênh độc lập.
- **Chỉ nhìn error rate của ứng dụng:** generator có thể ngừng gửi nên lỗi giảm giả tạo. Theo dõi offered, sent, received và completed load.
- **Dùng một pipeline quan sát duy nhất:** collector lỗi có thể tạo khoảng trống giống như hệ thống không phát sinh lỗi. Theo dõi health của pipeline và canary.
- **Dùng cùng đường mạng cho fault và cleanup:** chính fault có thể chặn lệnh gỡ. Chuẩn bị control path độc lập hoặc TTL/lease.
- **Không ghi lại phạm vi fault:** không thể biết request, instance hay vùng nào chịu tác động. Lưu target selector, tỷ lệ và thời điểm.
- **Retry lệnh không có định danh:** thao tác lặp có thể áp dụng fault nhiều lần hoặc thay đổi trạng thái ngoài dự kiến. Dùng run ID/fault ID và thao tác idempotent.
- **Gộp cửa sổ dữ liệu bị gián đoạn vào SLO:** làm kết quả sai lệch. Đánh dấu khoảng không hợp lệ và báo cáo riêng.
- **Bỏ qua xác minh sau cleanup:** lệnh dừng đã được nhận nhưng cấu hình có thể còn tồn tại. Chạy probe và kiểm tra trạng thái target.
- **Gọi lần chạy không đủ bằng chứng là pass:** không xác minh được fault hoặc công cụ lỗi thì kết quả phải là invalid/inconclusive.

## 14. Checklist hoàn tất

Trước khi kết luận một lần fault injection, hãy xác nhận:

- [ ] Failure domain của target, injector, generator, controller và observability đã được phân biệt.
- [ ] Có run ID, fault ID, target, scope, thời lượng và điều kiện dừng rõ ràng.
- [ ] Lệnh gửi, ACK của injector và tác động tại target được xác minh riêng.
- [ ] Offered, sent, received và completed load được theo dõi.
- [ ] Generator, injector, controller và collector có health signal riêng.
- [ ] Có control probe hoặc nguồn xác minh độc lập phù hợp.
- [ ] TTL/lease, kill switch và cleanup độc lập đã được chuẩn bị.
- [ ] Mất kết nối chuyển trạng thái sang UNKNOWN và có quy trình reconciliation.
- [ ] Fault được xác nhận đã gỡ trước khi đánh giá phục hồi hoặc chạy tiếp.
- [ ] Metric, log, trace và sự kiện có timestamp/mã tương quan.
- [ ] Cửa sổ thiếu dữ liệu hoặc sai lệch công cụ được đánh dấu rõ.
- [ ] Kết quả được phân loại valid pass, valid fail, invalid, inconclusive hoặc interrupted.
- [ ] Báo cáo nêu rõ bằng chứng, giới hạn và hành động tiếp theo.

## Kết luận

Một phép fault injection chỉ có giá trị khi nhóm chứng minh được fault đã được áp dụng đúng cách và các công cụ thử nghiệm vẫn cung cấp dữ liệu đáng tin cậy. Việc tách failure domain của hệ thống đích, injector, load generator, controller và observability giúp tránh kết luận sai từ những biểu hiện giống nhau. Khi có trạng thái fault rõ ràng, control probe độc lập, TTL/lease, cleanup an toàn và bằng chứng phục hồi, nhóm có thể phân biệt hệ thống thực sự xử lý tốt sự cố với một lần chạy bị lỗi công cụ hoặc thiếu dữ liệu.

