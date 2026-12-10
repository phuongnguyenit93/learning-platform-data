# Fail-stop, fail-slow và hành vi trả dữ liệu không hợp lệ

## Mục tiêu

Một thành phần trong hệ thống phân tán có thể gặp lỗi theo nhiều cách. Có thành phần dừng hẳn và không xử lý thêm yêu cầu; có thành phần vẫn phản hồi nhưng chậm bất thường; có thành phần trả về dữ liệu sai, cũ, thiếu hoặc không nhất quán dù mã phản hồi báo thành công. Nếu chỉ kiểm tra tiến trình còn chạy hay endpoint có trả HTTP 200, nhiều dạng lỗi quan trọng sẽ bị bỏ sót.

Ba nhóm hành vi cần phân biệt trong bài học này là:

- **Fail-stop:** thành phần dừng hoạt động và không tiếp tục tạo ra kết quả. Trong mô hình lý tưởng, sự dừng đó có thể được phát hiện một cách đáng tin cậy.
- **Fail-slow:** thành phần vẫn hoạt động một phần nhưng độ trễ, thông lượng hoặc tính ổn định suy giảm mạnh; có thể chỉ chậm với một số request, thời điểm hoặc vùng.
- **Trả dữ liệu không hợp lệ:** thành phần vẫn phản hồi nhưng nội dung hoặc ý nghĩa của kết quả sai, thiếu, cũ, bị hỏng hoặc vi phạm bất biến nghiệp vụ.

Bài học thuộc chương **Mô hình lỗi** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Mục tiêu là nhận diện các kiểu lỗi này, dự đoán tác động lên request, tác vụ và hành trình người dùng, rồi thiết kế phép thử có thể xác minh khả năng phát hiện, cô lập, phục hồi và bảo toàn dữ liệu.

## 1. Vì sao cần mô hình hóa hành vi lỗi

Khi một dịch vụ phụ thuộc gặp sự cố, ứng dụng gọi nó thường chỉ quan sát được một tập tín hiệu giới hạn: phản hồi, lỗi kết nối, thời gian chờ, dữ liệu trả về và trạng thái kết nối. Những tín hiệu này không luôn cho biết nguyên nhân thật.

Ví dụ, khi một request không nhận được phản hồi, có thể xảy ra nhiều tình huống:

- Tiến trình đích đã dừng.
- Tiến trình còn chạy nhưng bị treo ở một luồng.
- Mạng bị phân vùng, gói tin bị mất hoặc đường truyền bị nghẽn.
- Dịch vụ đã xử lý xong nhưng phản hồi bị mất trên đường về.
- Dịch vụ đang xử lý quá tải nên phản hồi đến sau deadline.
- Dịch vụ trả phản hồi thành công nhưng dữ liệu lấy từ replica chưa đồng bộ.

Các trường hợp này đòi hỏi phản ứng khác nhau. Retry có thể giúp khi một instance tạm thời không sẵn sàng, nhưng có thể làm quá tải nặng hơn nếu dịch vụ đang fail-slow. Một response thành công không nên được chấp nhận nếu dữ liệu vi phạm bất biến. Một node bị nghi ngờ đã dừng không nhất thiết đã chết; nó có thể chỉ đang bị cô lập mạng.

Mô hình lỗi giúp nhóm kiểm thử trả lời bốn câu hỏi:

1. Thành phần có thể biểu hiện lỗi theo cách nào?
2. Hệ thống phụ thuộc có thể quan sát và phân loại lỗi bằng tín hiệu nào?
3. Hành vi mong đợi là retry, chuyển hướng, fallback, từ chối có kiểm soát, cô lập hay đối soát?
4. Bằng chứng nào chứng minh người dùng và dữ liệu được bảo vệ?

Không phải mọi hệ thống đều phải chịu được mọi dạng lỗi. Phạm vi chịu lỗi cần được xác định theo mức độ quan trọng của hành trình, kiến trúc, chi phí và mục tiêu SLI/SLO.

## 2. Fail-stop: thành phần dừng hoạt động

### Khái niệm

Fail-stop mô tả hành vi trong đó một thành phần ngừng thực thi và không tiếp tục gửi thông điệp hoặc tạo kết quả. Trong mô hình lý tưởng, các thành phần khác có thể nhận biết chắc chắn rằng thành phần đó đã dừng.

Ví dụ:

- Một worker process bị kết thúc và không khởi động lại.
- Một instance bị máy ảo hoặc container runtime dừng.
- Một node lưu trữ bị tắt nguồn.
- Một tiến trình bị crash trước khi hoàn thành request đang xử lý.

Trong thực tế, việc nhận biết fail-stop thường không hoàn hảo. Một client không nhận được phản hồi không thể tự kết luận tiến trình đích đã dừng, bởi cùng biểu hiện đó cũng có thể do mạng chậm hoặc phân vùng mạng. Vì vậy, hệ thống thực tế thường dùng timeout, heartbeat, health check và cơ chế giám sát để suy luận rằng một node có thể không còn phục vụ.

### Hành vi quan sát được

| Tín hiệu | Biểu hiện có thể gặp | Điều cần xác minh |
|---|---|---|
| Kết nối | Connection refused, reset hoặc socket đóng | Thành phần có dừng hay endpoint đã thay đổi? |
| Request đang xử lý | Timeout hoặc kết nối bị ngắt | Giao dịch đã được xử lý ở phía đích chưa? |
| Health check | Không nhận được phản hồi | Probe có bị ảnh hưởng bởi mạng hoặc tải không? |
| Heartbeat | Mất heartbeat liên tiếp | Ngưỡng phát hiện có phù hợp và có gây failover nhầm không? |
| Hàng đợi | Consumer biến mất, backlog tăng | Message chưa xử lý có được giao lại an toàn không? |

Không được mặc định rằng request bị timeout đồng nghĩa thao tác chưa xảy ra. Ví dụ, dịch vụ thanh toán có thể đã ghi nhận giao dịch nhưng phản hồi bị mất khi tiến trình dừng. Nếu client gửi lại bằng một request mới không có cơ chế idempotency, hệ thống có thể thu tiền hai lần.

### Rủi ro chính

- Mất khả năng phục vụ nếu không có instance thay thế.
- Request đang xử lý bị gián đoạn và kết quả trở nên không rõ.
- Message bị bỏ dở hoặc xử lý lại sau khi worker khởi động lại.
- Failover quá chậm làm vượt SLO.
- Failover nhầm khi node chỉ tạm thời không thể được liên lạc.
- Hai node cùng nhận quyền ghi nếu cơ chế chuyển vai trò không có fencing hoặc kiểm soát quyền sở hữu.

### Hành vi mong đợi

Tùy yêu cầu nghiệp vụ, hệ thống có thể:

- Phát hiện lỗi trong một giới hạn thời gian đã xác định.
- Ngừng gửi request mới tới node bị đánh dấu không khỏe.
- Chuyển traffic sang instance hoặc vùng dự phòng.
- Đưa công việc chưa xử lý trở lại hàng đợi theo quy tắc giao nhận.
- Dùng idempotency key để tránh lặp tác dụng khi request được gửi lại.
- Trả lỗi có thể xử lý hoặc trạng thái chờ xác minh nếu kết quả giao dịch chưa rõ.
- Ghi nhận sự kiện failover và kiểm tra lại trạng thái sau khi node phục hồi.

Một health check thành công sau khi node khởi động lại chưa đủ để kết luận hệ thống đã phục hồi. Cần xác minh quyền ghi, kết nối phụ thuộc, backlog, trạng thái giao dịch và hành trình nghiệp vụ.

## 3. Fail-stop, crash-stop và phát hiện lỗi không chắc chắn

Trong một số tài liệu, fail-stop và crash-stop được dùng gần nhau, nhưng khi viết yêu cầu cần nêu rõ giả định.

- **Crash-stop:** tiến trình dừng và không bao giờ tiếp tục trong mô hình đang xét.
- **Crash-recovery:** tiến trình có thể dừng rồi khởi động lại, có thể giữ hoặc mất trạng thái trong bộ nhớ.
- **Fail-stop:** mô hình lý tưởng trong đó việc dừng có thể được các thành phần khác phát hiện đáng tin cậy.

Hệ thống sản xuất thường gần với crash-recovery hơn: tiến trình có thể khởi động lại, container được thay thế hoặc node quay lại sau sự cố. Trạng thái trong bộ nhớ có thể mất, trong khi dữ liệu đã commit trên đĩa hoặc hệ thống khác vẫn còn.

Trong môi trường mạng bất đồng bộ, không có giới hạn trên chắc chắn cho độ trễ của mọi thông điệp. Vì vậy, một timeout chỉ cho biết “chưa nhận được phản hồi trong thời gian cho phép”, không chứng minh node đã chết. Đây là lý do bộ phát hiện lỗi thường tạo ra trạng thái nghi ngờ (suspect) trước khi quyết định loại node khỏi cụm.

### Ví dụ về phát hiện nhầm

Giả sử node A đang xử lý request trong thời gian garbage collection pause. Node B không nhận heartbeat trong 5 giây và đánh dấu A là không khỏe. A tiếp tục chạy sau pause và vẫn tin rằng mình là leader. Nếu B đã được bầu làm leader mới mà không có cơ chế fencing, cả A và B có thể cùng ghi dữ liệu.

Kịch bản kiểm thử cần xác minh:

- Timeout phát hiện lỗi có phù hợp với đặc tính độ trễ của hệ thống không?
- Node bị nghi ngờ có bị ngừng cấp quyền ghi không?
- Leader mới có epoch, lease hoặc fencing token mới không?
- Node cũ có bị từ chối ghi khi quay lại không?
- Hệ thống có đối soát dữ liệu và phát hiện split-brain không?

Không nên đặt timeout quá ngắn chỉ để failover nhanh. Timeout quá ngắn có thể làm tăng false positive; timeout quá dài làm tăng thời gian gián đoạn. Cần đánh giá theo SLO và phân phối latency thực tế.

## 4. Fail-slow: thành phần vẫn chạy nhưng suy giảm

### Khái niệm

Fail-slow là kiểu lỗi trong đó một thành phần tiếp tục hoạt động nhưng không đáp ứng hiệu năng hoặc tính ổn định như kỳ vọng. Nó có thể chậm hơn nhiều, chỉ xử lý một phần request, hoặc có độ trễ dao động mạnh.

Đây là dạng lỗi khó phát hiện vì health check đơn giản có thể vẫn trả thành công. Một node có thể báo healthy nhưng p99 latency tăng gấp nhiều lần, queue wait kéo dài hoặc một nhóm request bị treo.

Ví dụ:

- Database vẫn trả query nhưng thời gian truy vấn tăng từ vài mili giây lên hàng chục giây.
- Một dịch vụ ngoài phản hồi chậm và khiến thread pool của ứng dụng bị chiếm hết.
- Một node lưu trữ có ổ đĩa bị suy giảm, một số lần đọc rất chậm.
- Garbage collection pause xuất hiện thường xuyên.
- Network packet loss làm request phải truyền lại nhiều lần.
- Worker vẫn nhận task nhưng xử lý chậm hơn tốc độ enqueue.
- Một vùng dịch vụ bị nghẽn trong khi các vùng khác hoạt động bình thường.

### Các dạng fail-slow

| Dạng | Ví dụ | Chỉ số phát hiện |
|---|---|---|
| Latency tăng | Query hoặc API chậm | p50, p95, p99, timeout rate |
| Throughput giảm | Worker xử lý ít task hơn | Good events/second, queue drain rate |
| Suy giảm từng phần | Một partition hoặc tenant chậm | SLI phân nhóm theo vùng, shard hoặc loại giao dịch |
| Dao động | Lúc nhanh lúc rất chậm | Histogram, tail latency, độ biến động theo cửa sổ |
| Tắc nghẽn tài nguyên | Cạn connection pool hoặc thread | Pool saturation, queue wait, active thread |
| Phụ thuộc chậm dây chuyền | Một API chậm làm các service gọi nó bị chiếm worker | Dependency latency, timeout, retry rate, concurrency |
| Suy giảm tích lũy | Bộ nhớ hoặc backlog tăng theo thời gian | Xu hướng bộ nhớ, số kết nối, backlog age |

### Vì sao fail-slow có thể nguy hiểm hơn một lỗi dừng rõ ràng

Một thành phần dừng hẳn thường tạo ra tín hiệu rõ như connection refused hoặc process exit. Một thành phần chậm có thể tiếp tục nhận thêm công việc, giữ tài nguyên và khiến các request khác phải chờ.

Nếu client có timeout dài và không giới hạn concurrency, số request đang chờ có thể tăng. Khi timeout xảy ra, client retry; request cũ có thể vẫn đang chạy ở server. Tải thực tế tăng lên, làm dịch vụ chậm hơn nữa. Vòng lặp này có thể biến một suy giảm cục bộ thành sự cố diện rộng.

### Hành vi mong đợi

- Đặt timeout theo từng phụ thuộc và deadline tổng thể của hành trình.
- Giới hạn concurrency và số request đang chờ.
- Dùng bulkhead để cô lập pool hoặc tài nguyên của các phụ thuộc khác nhau.
- Retry có giới hạn, backoff và jitter; chỉ retry thao tác an toàn.
- Dùng circuit breaker hoặc admission control khi phụ thuộc liên tục vượt ngưỡng.
- Giảm tải hoặc từ chối sớm có kiểm soát khi hệ thống gần cạn năng lực.
- Duy trì chức năng tối thiểu hoặc fallback khi nghiệp vụ cho phép.
- Phát hiện phục hồi qua latency, error rate, throughput và backlog, không chỉ health check.

Retry không phải lúc nào cũng đúng. Nếu phụ thuộc đang quá tải, retry ngay lập tức có thể làm tăng số request và kéo dài sự cố. Cần thử nghiệm cả trường hợp timeout, phản hồi chậm nhưng cuối cùng thành công và phản hồi chậm hơn deadline của caller.

## 5. Trả dữ liệu không hợp lệ: phản hồi có nhưng kết quả sai

### Khái niệm

Trong nhóm lỗi này, thành phần vẫn trả phản hồi nhưng nội dung không đáp ứng hợp đồng hoặc bất biến nghiệp vụ. HTTP 200, gRPC OK hay trạng thái success của message không đảm bảo dữ liệu đúng.

Các dạng thường gặp:

- **Malformed:** dữ liệu sai định dạng, không parse được hoặc thiếu trường bắt buộc.
- **Incomplete:** kết quả chỉ chứa một phần dữ liệu cần thiết nhưng không báo partial.
- **Stale:** dữ liệu cũ hơn mức cho phép, ví dụ đọc từ replica bị trễ.
- **Incorrect:** giá trị sai, tính toán sai hoặc tham chiếu nhầm bản ghi.
- **Inconsistent:** các trường hoặc nguồn dữ liệu mâu thuẫn nhau.
- **Out of order:** sự kiện hoặc phiên bản dữ liệu đến sai thứ tự.
- **Duplicate:** một tác dụng nghiệp vụ bị áp dụng nhiều lần.
- **Mis-scoped:** dữ liệu thuộc tenant, tài khoản hoặc đối tượng khác.
- **Corrupted:** dữ liệu bị hỏng trong lưu trữ, truyền tải hoặc xử lý.
- **Semantically invalid:** cấu trúc đúng nhưng vi phạm quy tắc nghiệp vụ.

Ví dụ, API trả về một đơn hàng với trạng thái PAID nhưng không có tham chiếu thanh toán; dashboard đọc replica cũ và hiển thị tồn kho đã hết; consumer xử lý cùng sự kiện hai lần và trừ kho hai lần. Các phản hồi này có thể hoàn toàn hợp lệ về cú pháp nhưng vẫn sai về nghiệp vụ.

### Phân biệt lỗi cú pháp và lỗi ngữ nghĩa

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Schema | Dữ liệu có đúng cấu trúc không? | Trường order_id bị thiếu |
| Type/range | Kiểu và miền giá trị có hợp lệ không? | Số lượng tồn kho âm ngoài quy tắc |
| Referential integrity | Tham chiếu có trỏ tới bản ghi tồn tại và đúng đối tượng không? | Thanh toán tham chiếu đơn không tồn tại |
| Business invariant | Quan hệ nghiệp vụ có được bảo toàn không? | Đơn đã PAID nhưng tổng tiền giao dịch không khớp |
| Freshness | Dữ liệu có đủ mới không? | Replica lag vượt ngưỡng |
| Ordering/version | Phiên bản hoặc thứ tự sự kiện có hợp lệ không? | Sự kiện cũ ghi đè trạng thái mới |
| Authorization scope | Dữ liệu có thuộc đúng người dùng/tenant không? | Response trả nhầm dữ liệu tenant khác |

Schema validation chỉ phát hiện một phần vấn đề. Một JSON hợp lệ vẫn có thể chứa số tiền sai hoặc trạng thái nghiệp vụ bất khả thi. Vì vậy, phép thử cần kiểm tra cả hợp đồng dữ liệu lẫn bất biến nghiệp vụ.

### Hành vi mong đợi

Tùy mức độ rủi ro, hệ thống có thể:

- Từ chối response không đúng schema hoặc không thỏa điều kiện tối thiểu.
- Kiểm tra version, checksum, sequence number hoặc chữ ký khi phù hợp.
- Kiểm tra tính nhất quán giữa các trường và nguồn dữ liệu.
- Cách ly message hoặc bản ghi đáng ngờ vào quarantine/dead-letter queue.
- Không ghi đè dữ liệu mới bằng sự kiện cũ.
- Đưa giao dịch vào trạng thái chờ xác minh thay vì tuyên bố thành công.
- Thực hiện reconciliation để tìm và sửa sai lệch theo quy trình được kiểm soát.
- Ghi lại nguồn, phiên bản, trace và lý do từ chối để truy nguyên.

Không nên tự động thay dữ liệu sai bằng một giá trị mặc định nếu điều đó có thể che giấu sai lệch hoặc tạo quyết định nghiệp vụ sai. Fallback chỉ an toàn khi có quy tắc nghiệp vụ rõ ràng.

## 6. So sánh ba nhóm hành vi lỗi

| Thuộc tính | Fail-stop | Fail-slow | Dữ liệu không hợp lệ |
|---|---|---|---|
| Thành phần còn phản hồi? | Thường không | Có, nhưng chậm hoặc thất thường | Có |
| Tín hiệu chính | Mất kết nối, process exit, heartbeat mất | Latency, timeout, throughput, backlog | Schema, invariant, version, đối soát |
| Nguy cơ nổi bật | Mất khả năng phục vụ, kết quả request chưa rõ | Cạn tài nguyên, retry storm, lỗi dây chuyền | Dữ liệu sai được chấp nhận và lan truyền |
| Cơ chế phát hiện | Health check, heartbeat, timeout, giám sát node | Histogram, deadline, saturation, backlog | Validation, consistency check, reconciliation |
| Phản ứng thường dùng | Failover, restart, queue redelivery | Timeout, bulkhead, rate limit, circuit breaker | Reject, quarantine, version check, repair |
| Bằng chứng chính | Timeline dừng/chuyển node, giao dịch tiếp tục | SLI latency/throughput, thời gian phục hồi | Kết quả kiểm tra dữ liệu và bất biến |

Một sự cố có thể kết hợp nhiều nhóm. Ví dụ, database fail-slow khiến client timeout; sau đó client retry, một số lần ghi thành công nhưng response bị mất; consumer xử lý message trùng và tạo dữ liệu không hợp lệ. Khi thiết kế thử nghiệm, cần bắt đầu bằng một lỗi đơn lẻ để hiểu phản ứng, sau đó mới kiểm tra tổ hợp lỗi có khả năng xảy ra.

## 7. Thiết kế mô hình lỗi từ rủi ro nghiệp vụ

Không nên chọn fault injection chỉ vì công cụ có thể tạo ra một loại lỗi. Hãy bắt đầu từ hành trình và xác định điều gì có thể xảy ra nếu thành phần không hoạt động, chậm hoặc trả kết quả sai.

Với mỗi hành trình trọng yếu:

1. Liệt kê các thành phần trên đường đi: gateway, ứng dụng, database, cache, queue, worker, dịch vụ ngoài.
2. Xác định vai trò của mỗi thành phần: đọc, ghi, xác thực, điều phối, lưu trữ hoặc thông báo.
3. Ghi lại hành vi lỗi có thể xảy ra: dừng, chậm, mất kết nối, phản hồi sai, dữ liệu cũ, message trùng hoặc sai thứ tự.
4. Xác định hậu quả nghiệp vụ: request không hoàn thành, task bị kẹt, giao dịch trùng, mất dữ liệu hoặc trạng thái không rõ.
5. Định nghĩa phản ứng mong đợi và giới hạn chấp nhận được.
6. Chọn SLI, log, trace và phép đối soát để chứng minh kết quả.

### Ma trận mô hình lỗi mẫu

| Thành phần | Kiểu lỗi | Tác động có thể có | Hành vi cần kiểm chứng |
|---|---|---|---|
| API instance | Fail-stop | Request đang xử lý bị ngắt | Traffic chuyển sang instance khỏe; request ghi có thể truy vấn trạng thái |
| Database | Fail-stop | Không đọc/ghi được | Failover hoặc từ chối có kiểm soát; không xác nhận commit giả |
| Database | Fail-slow | Query chậm, pool cạn | Deadline, giới hạn concurrency và backpressure hoạt động |
| Cache | Dữ liệu cũ | Trả trạng thái tồn kho sai | TTL/version hoặc kiểm tra nguồn có thẩm quyền |
| Message broker | Fail-slow | Queue lag và task quá hạn | Backlog age được cảnh báo; worker phục hồi có kiểm soát |
| Consumer | Fail-stop sau khi ghi | Message được giao lại | Xử lý idempotent, không lặp tác dụng nghiệp vụ |
| Dịch vụ thanh toán | Phản hồi chậm hoặc mất phản hồi | Kết quả giao dịch chưa rõ | Tra cứu trạng thái bằng idempotency key trước khi gửi lại |
| Dịch vụ hồ sơ | Trả dữ liệu sai tenant | Lộ hoặc xử lý nhầm dữ liệu | Kiểm tra authorization scope, từ chối và ghi audit |

Ma trận phải phản ánh kiến trúc và mức độ quan trọng thực tế. Không phải mọi thành phần đều có thể failover; có phụ thuộc ngoài chỉ hỗ trợ retry hoặc quy trình chờ xác minh. Ghi rõ giả định để người thực hiện phép thử không tự diễn giải.

## 8. Chuyển mô hình lỗi thành kịch bản kiểm thử

Một test case tốt phải có điều kiện trước, cách gây lỗi, hành vi mong đợi, tiêu chí dừng và bằng chứng. Có thể dùng cấu trúc sau:

~~~text
ID: REL-FAIL-01
Mục tiêu: Xác minh API vẫn phục vụ khi một instance dừng.
Tiền điều kiện: Có ít nhất hai instance, health check và telemetry đang hoạt động.
Fault: Dừng một instance trong lúc phát tải đại diện.
Kỳ vọng:
  - Instance bị loại khỏi pool trong giới hạn phát hiện đã định.
  - Request mới được xử lý bởi instance còn khỏe.
  - Request ghi đang xử lý có kết quả xác định hoặc trạng thái có thể tra cứu.
  - Không phát sinh giao dịch trùng.
Đo lường: success ratio, p95/p99, error rate, failover duration.
Bằng chứng: timeline, health event, trace và đối soát giao dịch.
Khôi phục: Khởi động lại instance, xác nhận gia nhập pool an toàn.
~~~

### Kịch bản A: fail-stop của worker

**Mục tiêu:** xác minh công việc không bị mất hoặc tạo tác dụng trùng khi worker dừng đột ngột.

- Tạo một tập task có ID duy nhất và ghi nhận số lượng, trạng thái ban đầu.
- Bắt đầu xử lý và dừng worker tại một điểm có thể quan sát, chẳng hạn sau khi nhận message hoặc sau khi ghi kết quả nghiệp vụ.
- Quan sát queue redelivery, lease/visibility timeout và trạng thái task.
- Khởi động worker thay thế.
- Đối chiếu số task đã hoàn tất, thất bại, đang chờ và số tác dụng nghiệp vụ thực tế.

**Đạt khi:** mọi task có trạng thái cuối hoặc trạng thái chờ có thể truy vết; task được giao lại an toàn; không có tác dụng nghiệp vụ trùng; thời gian phục hồi nằm trong mục tiêu.

**Cần lưu ý:** dừng worker ở thời điểm khác nhau có thể tạo ra kết quả khác nhau. Cần thử ít nhất trước khi ghi, sau khi ghi nhưng trước ACK, và sau ACK nếu giao thức cho phép.

### Kịch bản B: fail-slow của phụ thuộc

**Mục tiêu:** xác minh timeout, giới hạn concurrency và retry bảo vệ hành trình khi phụ thuộc phản hồi chậm.

- Đo baseline khi phụ thuộc hoạt động bình thường.
- Thêm độ trễ có kiểm soát cho một tỷ lệ request hoặc một nhóm request.
- Tăng dần mức độ chậm và giữ tải đại diện.
- Quan sát latency, timeout, số request đang chờ, thread/connection pool và retry.
- Gỡ độ trễ, theo dõi tốc độ backlog và latency trở về mức bình thường.

**Đạt khi:** tổng thời gian không vượt deadline ngoài giới hạn cho phép; tài nguyên không tăng vô hạn; retry có giới hạn; lỗi được cô lập; chức năng trọng yếu tiếp tục theo yêu cầu; hệ thống phục hồi sau khi bỏ fault.

### Kịch bản C: dữ liệu trả về sai nhưng response thành công

**Mục tiêu:** xác minh hệ thống không chấp nhận kết quả sai chỉ vì status code thành công.

- Chuẩn bị response đúng và tập response lỗi: thiếu trường, sai kiểu, sai tenant, version cũ, checksum sai hoặc vi phạm bất biến nghiệp vụ.
- Giữ nguyên mã phản hồi thành công trong một số trường hợp để kiểm tra validation ở tầng ứng dụng.
- Gửi request hoặc message qua luồng thực tế.
- Kiểm tra response có bị từ chối, cách ly hoặc chuyển sang trạng thái chờ xác minh theo quy tắc không.
- Đối chiếu dữ liệu đã ghi và các tác dụng phụ.

**Đạt khi:** dữ liệu sai không được ghi nhận như kết quả hợp lệ; hệ thống phát sinh tín hiệu có thể truy vết; dữ liệu đúng vẫn được xử lý; không làm mất dữ liệu hợp lệ hoặc tạo trạng thái sai dây chuyền.

### Kịch bản D: phục hồi sau fault

- Gỡ lỗi hoặc khôi phục node/phụ thuộc.
- Xác minh health check, quyền ghi, connection pool và consumer.
- Kiểm tra backlog được xử lý với tốc độ đủ để bắt kịp.
- Đối soát các request/task đã xử lý trong thời gian lỗi.
- Xác minh không còn dữ liệu cũ hoặc trạng thái treo vượt ngưỡng.
- Đo thời gian từ lúc fault được gỡ đến khi SLI trở lại phạm vi bình thường.

Không kết thúc test ngay khi công cụ fault injection báo đã dừng. Phải kiểm tra trạng thái ổn định sau phục hồi.

## 9. Kiểm tra timeout, retry và deadline

Fail-stop và fail-slow thường cùng tạo ra timeout ở phía caller, nhưng chính sách retry cần dựa trên loại thao tác và kết quả có thể xác định hay không.

### Timeout theo từng lớp

Có thể có nhiều timeout:

- Kết nối (connect timeout).
- Đọc phản hồi (read timeout).
- Timeout của một lần gọi phụ thuộc.
- Deadline tổng thể của request.
- Deadline của task hoặc hành trình.

Tổng thời gian chờ không nên vượt deadline mà người gọi hoặc nghiệp vụ đã cam kết. Nếu mỗi lớp đặt timeout độc lập mà không truyền deadline còn lại, request có thể tiếp tục chạy sau khi caller đã bỏ cuộc, tiêu thụ tài nguyên và tạo tác dụng phụ không còn cần thiết.

### Retry có kiểm soát

Một chính sách retry cần định nghĩa:

- Loại lỗi được retry.
- Số lần retry tối đa.
- Backoff và jitter.
- Deadline còn lại trước khi thử lại.
- Điều kiện idempotency.
- Hành vi khi kết quả lần trước không rõ.
- Cách giới hạn retry đồng thời trên toàn hệ thống.

Không retry vô hạn và không retry đồng loạt ngay lập tức. Với thao tác ghi, cần idempotency key, transaction key hoặc cơ chế chống lặp tương đương. Khi response bị mất sau khi server đã commit, caller cần truy vấn trạng thái bằng định danh giao dịch trước khi tạo thao tác mới.

### Circuit breaker và bulkhead

Circuit breaker có thể tạm ngừng gọi một phụ thuộc khi tỷ lệ lỗi hoặc độ trễ vượt ngưỡng, sau đó cho phép thử lại có kiểm soát. Bulkhead giới hạn tài nguyên mà một phụ thuộc hoặc nhóm request có thể chiếm, tránh một thành phần chậm làm cạn toàn bộ pool.

Các cơ chế này cũng cần kiểm thử:

- Circuit có mở khi điều kiện lỗi xảy ra không?
- Có chuyển sang half-open và đóng lại khi phụ thuộc phục hồi không?
- Request bị từ chối có phản hồi rõ ràng và nhanh không?
- Một phụ thuộc chậm có làm cạn tài nguyên của phụ thuộc khác không?
- Có làm giảm nhầm lưu lượng của nhóm request không bị ảnh hưởng không?

Ngưỡng circuit breaker cần được chọn từ dữ liệu vận hành và mục tiêu SLO. Ngưỡng quá nhạy có thể tạo dao động đóng/mở; ngưỡng quá lỏng có thể phát hiện chậm.

## 10. Kiểm tra dữ liệu sai, cũ và không nhất quán

Độ tin cậy không chỉ là tiếp tục phục vụ. Hệ thống phải tránh xác nhận kết quả sai và có khả năng phát hiện, khoanh vùng, sửa chữa sai lệch.

### Các bất biến cần viết rõ

Ví dụ cho hệ thống thương mại điện tử:

- Tổng tiền của đơn phải khớp tổng dòng hàng, thuế và phí theo quy tắc làm tròn.
- Đơn ở trạng thái PAID phải có tham chiếu thanh toán đã xác minh.
- Một idempotency key không được tạo hai đơn hoặc hai khoản thu.
- Số lượng tồn kho không được âm nếu nghiệp vụ không cho phép.
- Sự kiện phiên bản cũ không được ghi đè trạng thái mới hơn.
- Dữ liệu trả về phải thuộc đúng tenant và đúng đối tượng được cấp quyền.
- Một task đã được xác nhận hoàn tất không được tự quay về trạng thái đang chạy mà không có chuyển trạng thái hợp lệ.

Bất biến nên có thể kiểm tra bằng dữ liệu hoặc quy tắc xác định. Tránh câu chung chung như “dữ liệu luôn chính xác”.

### Stale data và replica lag

Đọc từ replica có thể trả dữ liệu cũ nhưng đúng schema. Hãy xác định:

- Độ trễ đồng bộ tối đa chấp nhận được.
- Luồng nào cần read-your-writes hoặc đọc từ nguồn có thẩm quyền.
- Khi replica lag vượt ngưỡng, hệ thống sẽ chờ, chuyển sang primary hay trả trạng thái có ghi rõ dữ liệu chưa cập nhật?
- Có thể nhận biết version hoặc timestamp của dữ liệu không?

Test nên tạo độ trễ replication có kiểm soát, thực hiện ghi rồi đọc ở các đường đi khác nhau và xác minh hành vi phù hợp với cam kết.

### Sai thứ tự và message trùng

Đối với event-driven system, message có thể đến trùng hoặc sai thứ tự. Có thể dùng sequence number, entity version, event ID, idempotent consumer và quy tắc từ chối version cũ.

Test nên phát lại cùng message nhiều lần, đảo thứ tự các event liên quan và làm gián đoạn consumer giữa thao tác ghi với ACK. Sau đó đối chiếu số tác dụng nghiệp vụ và trạng thái cuối.

### Quarantine và reconciliation

Nếu dữ liệu không hợp lệ, hệ thống có thể cách ly thay vì tiếp tục lan truyền. Một quy trình quarantine cần lưu:

- Định danh và nguồn dữ liệu.
- Lý do validation thất bại.
- Thời điểm và phiên bản schema.
- Trace/correlation ID.
- Trạng thái xử lý và quyết định sửa chữa.

Reconciliation so sánh các nguồn có thẩm quyền để tìm sai lệch. Quá trình sửa cần có audit trail và không được âm thầm ghi đè dữ liệu. Trong kiểm thử, xác minh cả việc phát hiện lẫn khả năng khôi phục dữ liệu đúng.

## 11. Liên hệ với SLI/SLO và kiểm thử độ tin cậy

Mỗi mô hình lỗi cần được gắn với một hoặc nhiều SLI có thể quan sát. Không nên chỉ dùng một tỷ lệ thành công tổng thể nếu nó che giấu một dạng lỗi quan trọng.

| Mô hình lỗi | SLI nên theo dõi | Ví dụ tiêu chí |
|---|---|---|
| Fail-stop | Request/task success, failover duration, availability | Tỷ lệ request hợp lệ thành công và thời gian chuyển đổi đạt mục tiêu |
| Fail-slow | p95/p99, timeout rate, throughput, queue age, saturation | Latency và backlog nằm trong giới hạn khi phụ thuộc chậm |
| Dữ liệu không hợp lệ | Data validation failure, invariant violation, duplicate effect, stale-read age | Không chấp nhận dữ liệu sai; không phát sinh tác dụng kép |
| Kết hợp lỗi | Journey success, task completion, recovery time | Hành trình trọng yếu phục hồi đúng hạn và dữ liệu được đối soát |

**SLI (Service Level Indicator)** là chỉ số đo. **SLO (Service Level Objective)** là mục tiêu đặt cho chỉ số trong phạm vi và cửa sổ đo. Khi xây test, phải ghi rõ:

- Tập request, task hoặc journey đủ điều kiện.
- Điều kiện được tính là tốt và xấu.
- Ngưỡng latency, tỷ lệ lỗi hoặc độ trễ dữ liệu.
- Cửa sổ đo và cách xử lý sự kiện chưa kết thúc.
- Phạm vi fault injection và mức tải.
- Bằng chứng từ metric, log, trace và dữ liệu nghiệp vụ.

Một bài kiểm thử ngắn không chứng minh SLO theo tháng. Nó chứng minh một giả thuyết trong một cấu hình, tải và khoảng thời gian xác định. Báo cáo cần nêu phạm vi đã thử và giới hạn kết luận.

### RTO/RPO khi có fail-stop hoặc dữ liệu sai

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục chức năng đã định sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường được diễn đạt thành khoảng thời gian dữ liệu.

Với fail-stop, đo thời gian từ mốc sự cố theo định nghĩa đến lúc hành trình tối thiểu hoạt động lại. Với dữ liệu sai, thời gian phục hồi còn có thể gồm phát hiện, cách ly, đối soát và sửa chữa. Không nên coi dịch vụ đã phục hồi nếu nó vẫn trả dữ liệu không hợp lệ.

Để xác minh RPO, cần ghi nhận giao dịch đã xác nhận trước sự cố và đối chiếu sau phục hồi. Để xác minh RTO, thực hiện giao dịch kiểm tra nghiệp vụ sau khi chuyển đổi hoặc restore; health check đơn lẻ không đủ.

## 12. Bằng chứng và tiêu chí đạt/rớt

Một kết quả kiểm thử có thể được đánh giá lại khi có đủ bằng chứng:

- Phiên bản ứng dụng, cấu hình, topology và dữ liệu thử.
- Mô tả chính xác fault: loại, phạm vi, thời điểm bắt đầu/kết thúc và mức độ.
- Tải nền, số request/task/journey và đặc tính phân phối.
- Metric trước, trong và sau lỗi: success ratio, p95/p99, throughput, timeout, backlog, saturation.
- Log và trace liên kết với các request hoặc task bị ảnh hưởng.
- Timeline phát hiện, cô lập, failover và phục hồi.
- Kết quả đối soát dữ liệu, bất biến và tác dụng nghiệp vụ.
- Các sai lệch, giả định và điều kiện chưa được thử.

### Tiêu chí đạt mẫu

Một kịch bản có thể đạt khi tất cả điều kiện liên quan đều thỏa:

1. Hệ thống phát hiện hoặc xử lý đúng kiểu lỗi trong giới hạn đã định.
2. Hành vi fallback, failover, retry hoặc từ chối phù hợp với yêu cầu.
3. Request, task và hành trình có trạng thái cuối rõ ràng; không mất hoặc nhân đôi tác dụng nghiệp vụ.
4. Latency, tỷ lệ lỗi và backlog không vượt ngưỡng được phê duyệt ngoài khoảng cho phép.
5. Dữ liệu sai bị từ chối hoặc cách ly; dữ liệu hợp lệ được bảo toàn.
6. Sau khi bỏ fault, hệ thống trở lại trạng thái ổn định trong thời gian mục tiêu.
7. Bằng chứng đủ để truy nguyên và lặp lại phép thử.

Nếu một điều kiện không được đo hoặc không có bằng chứng, kết quả tương ứng phải được ghi là chưa xác minh thay vì mặc định đạt.

## 13. Nguyên tắc an toàn khi fault injection

Fault injection có thể ảnh hưởng tới người dùng hoặc làm hỏng dữ liệu nếu thực hiện thiếu kiểm soát. Trước khi thử:

- Chọn môi trường và phạm vi phù hợp với mục tiêu.
- Dùng dữ liệu kiểm thử có thể nhận diện và đối soát.
- Xác định giới hạn tác động, ngưỡng dừng và người chịu trách nhiệm vận hành.
- Có cách gỡ fault và quy trình khôi phục đã được kiểm tra.
- Theo dõi SLI và cảnh báo trong suốt thí nghiệm.
- Bắt đầu với một lỗi đơn lẻ, sau đó mới tăng độ phức tạp.
- Không gây mất dữ liệu phá hủy hoặc làm gián đoạn diện rộng khi chưa có phương án khôi phục được kiểm chứng.

Một kịch bản chỉ nên mở rộng khi nhóm hiểu kết quả của phạm vi trước và biết cách dừng nếu tác động vượt giới hạn. Ghi lại cả lỗi không tạo ra tác động như dự kiến; điều đó có thể chỉ ra fault chưa đi qua đúng đường xử lý hoặc telemetry chưa quan sát được hành vi.

## 14. Những sai lầm thường gặp

**Đồng nhất timeout với tiến trình đã chết.** Timeout chỉ cho biết phản hồi chưa đến trong giới hạn. Cần xét khả năng mạng chậm, phân vùng hoặc xử lý lâu.

**Chỉ dùng health check để phát hiện fail-slow.** Một probe nhẹ có thể thành công trong khi request thật bị chậm. Theo dõi latency phân vị, throughput và saturation của hành trình.

**Retry mọi lỗi.** Retry không giới hạn có thể khuếch đại quá tải hoặc tạo tác dụng kép. Phân loại lỗi, giới hạn attempt và bảo đảm idempotency.

**Chấp nhận dữ liệu vì response có mã thành công.** Cần kiểm tra schema, version, freshness, authorization scope và bất biến nghiệp vụ.

**Chỉ kiểm tra node thay thế đã hoạt động.** Phải xác minh quyền ghi, backlog, dữ liệu và giao dịch nghiệp vụ sau failover.

**Không kiểm tra thời điểm lỗi giữa các bước.** Worker dừng trước khi ghi và sau khi ghi nhưng trước ACK có hành vi khác nhau. Cần fault injection tại các ranh giới trạng thái.

**Bỏ qua trạng thái kết quả chưa rõ.** Khi response bị mất sau commit, caller không thể biết thao tác đã xảy ra chưa. Dùng truy vấn trạng thái và idempotency để xử lý.

**Không kiểm tra phục hồi sau khi gỡ fault.** Dịch vụ có thể vẫn còn backlog, connection pool cạn hoặc circuit breaker chưa đóng. Theo dõi tới khi SLI ổn định trở lại.

## 15. Checklist xây dựng bộ kiểm thử mô hình lỗi

- [ ] Các thành phần và phụ thuộc trọng yếu của hành trình đã được liệt kê.
- [ ] Fail-stop, crash-recovery và giới hạn phát hiện lỗi được phân biệt.
- [ ] Fail-slow được mô tả bằng latency, throughput, backlog và saturation.
- [ ] Dữ liệu không hợp lệ được phân loại theo schema, freshness, version, scope và bất biến nghiệp vụ.
- [ ] Mỗi kiểu lỗi có tác động và hành vi mong đợi.
- [ ] Timeout, deadline, retry, idempotency, circuit breaker và bulkhead được kiểm tra khi có liên quan.
- [ ] Có kịch bản dừng worker/node, làm chậm phụ thuộc và trả response thành công nhưng dữ liệu sai.
- [ ] Có kiểm tra request/task đang xử lý, message redelivery và tác dụng nghiệp vụ trùng.
- [ ] Có kiểm tra failover, phục hồi, backlog drain và reconciliation.
- [ ] SLI/SLO, RTO/RPO và tiêu chí đạt/rớt được định nghĩa rõ.
- [ ] Bằng chứng metric, log, trace và đối soát dữ liệu được lưu.
- [ ] Phạm vi fault injection, ngưỡng dừng và cách phục hồi đã được xác định.

Phân biệt fail-stop, fail-slow và dữ liệu không hợp lệ giúp nhóm nhìn thấy các kiểu suy giảm mà kiểm tra trạng thái tiến trình đơn giản không thể phát hiện. Khi từng mô hình lỗi được gắn với hành vi mong đợi, SLI/SLO và bằng chứng cụ thể, kiểm thử độ tin cậy có thể xác minh hệ thống vừa duy trì dịch vụ trong giới hạn đã cam kết, vừa bảo vệ tính đúng đắn của dữ liệu khi thành phần gặp sự cố.
