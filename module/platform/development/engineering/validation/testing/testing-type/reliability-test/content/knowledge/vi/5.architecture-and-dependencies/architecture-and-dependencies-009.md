# Chọn ranh giới test từ thành phần đến hệ thống

Một hệ thống có thể vượt qua kiểm thử từng service nhưng vẫn thất bại khi các service kết hợp: timeout bị cộng dồn, retry khuếch đại tải, message bị mất giữa hai tiến trình hoặc failover làm dữ liệu không nhất quán. Ngược lại, chỉ chạy end-to-end test cho toàn bộ sản phẩm khiến lỗi khó định vị, môi trường đắt đỏ và kết quả khó tái hiện. Vì vậy, kiểm thử độ tin cậy cần chọn ranh giới phù hợp ở nhiều mức, từ một thành phần đến toàn hệ thống.

Ranh giới test xác định phần nào được thực thi thật, phần nào được thay bằng mô phỏng, dependency nào nằm ngoài phạm vi và nơi đo kết quả. Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, lựa chọn này giúp kiểm tra lỗi dependency, quá tải, SLI/SLO, chạy dài hạn, fault injection, failover và phục hồi theo RTO/RPO. Bài học tập trung vào cách chọn phạm vi kiểm thử dựa trên đường phụ thuộc và rủi ro mà người dùng thực sự chịu.

## 1. Ranh giới test là quyết định về phạm vi và bằng chứng

Một test boundary (ranh giới kiểm thử) trả lời bốn câu hỏi:

- **Phần nào là đối tượng kiểm thử?** Một hàm, module, service, nhóm service, một vùng triển khai hay toàn bộ hành trình người dùng?
- **Dependency nào là thật?** Database, message broker, cache, DNS, network, nhà cung cấp bên ngoài hoặc service khác được chạy thật hay được thay bằng stub/fake/mock?
- **Điều kiện nào được kiểm soát?** Tải, dữ liệu, thời gian, lỗi mạng, trạng thái node, thứ tự event và điểm bắt đầu/kết thúc thử nghiệm.
- **Bằng chứng được đo ở đâu?** Tại interface, trong service, trên hành trình người dùng hay qua đối soát dữ liệu sau phục hồi?

Ranh giới quá hẹp có thể bỏ sót lỗi tương tác. Ranh giới quá rộng khiến nguyên nhân khó xác định và chi phí mỗi lần chạy cao. Mục tiêu là đặt test ở nơi có thể tạo ra lỗi đại diện và quan sát được tác động cần chứng minh.

Ví dụ, kiểm tra hàm retry riêng có thể xác minh số lần thử và backoff. Nhưng chỉ khi kết hợp client với một dependency chậm mới biết retry có giữ request trong deadline, làm cạn connection pool hoặc khuếch đại tải hay không. Nếu muốn chứng minh người dùng vẫn hoàn tất checkout, cần kiểm thử rộng hơn, bao gồm cả payment, inventory và order state.

## 2. Bắt đầu từ kiến trúc và đường phụ thuộc

Trước khi chọn ranh giới, lập sơ đồ các thành phần tham gia vào hành trình quan trọng. Ghi rõ luồng gọi đồng bộ, luồng sự kiện bất đồng bộ, nơi lưu trạng thái và hạ tầng dùng chung.

```mermaid
flowchart LR
    U[Người dùng] --> G[API Gateway]
    G --> C[Checkout Service]
    C --> I[Inventory Service]
    C --> P[Payment Adapter]
    P --> X[Payment Provider]
    C --> O[Order Service]
    O --> DB[(Order Database)]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    I --> IDB[(Inventory Database)]
```

Với mỗi dependency, nên ghi:

- Chủ sở hữu và ranh giới vận hành: đội nội bộ, nền tảng dùng chung hay nhà cung cấp bên ngoài.
- Kiểu giao tiếp: HTTP/gRPC đồng bộ, event/queue bất đồng bộ, database, file hoặc giao thức khác.
- Hợp đồng: timeout, retry, idempotency, schema, thứ tự event, tính nhất quán và hành vi khi dependency không sẵn sàng.
- Tính quan trọng: luồng cốt lõi có thể tiếp tục khi dependency lỗi hay phải từ chối thao tác?
- Tài nguyên dùng chung: thread, connection pool, queue, CPU, memory, disk, network và quota.
- Cách quan sát: trace, metric, log, correlation ID, sequence, replication lag và nguồn dữ liệu chuẩn.

Đặc biệt chú ý các đường phụ thuộc gián tiếp. Một API có thể không gọi notification worker trực tiếp nhưng worker dùng chung database hoặc broker với luồng checkout. Tải nền của nó vẫn có thể làm tăng latency hoặc cạn tài nguyên của chức năng cốt lõi.

## 3. Các mức ranh giới từ nhỏ đến lớn

Các mức dưới đây bổ sung cho nhau. Không cần mọi test đều chạy ở mọi mức; chọn mức dựa trên giả thuyết, rủi ro và bằng chứng cần thu.

| Mức test | Phạm vi thực thi | Phù hợp để kiểm tra | Giới hạn chính |
|---|---|---|---|
| Component/unit | Một module, adapter hoặc logic trong tiến trình | Timeout calculation, retry budget, state machine, idempotency logic, xử lý lỗi cục bộ | Không chứng minh network, broker hoặc database thật hoạt động đúng |
| Contract/API | Một interface giữa hai thành phần, thường kiểm tra cả producer và consumer contract | Schema, status, deadline, version, backward compatibility và quy tắc lỗi | Không chứng minh topology và tài nguyên khi chạy thật |
| Integration | Một service với database, broker, cache hoặc dependency cụ thể | Transaction, connection reset, duplicate event, persistence, retry và consistency | Chưa bao phủ đầy đủ các tương tác xuyên service |
| Service/subsystem | Một service hoặc nhóm service cốt lõi cùng dependency chính | Queue, pool, backpressure, circuit breaker, service-level SLI và lỗi lan truyền gần | Hành trình người dùng hoàn chỉnh hoặc failover đa vùng có thể chưa được kiểm tra |
| System/end-to-end | Toàn hành trình qua nhiều service và hạ tầng đại diện | SLI/SLO đầu cuối, hành vi người dùng, dữ liệu xuyên hệ thống, failover và recovery | Chạy chậm, khó định vị lỗi, cần dữ liệu và môi trường phức tạp |
| Production validation | Canary, synthetic check hoặc fault exercise có kiểm soát trên hệ thống thật | Sai khác môi trường, cấu hình thực, traffic và dependency thực tế | Rủi ro tác động người dùng; cần phạm vi, giới hạn và điều kiện dừng nghiêm ngặt |

**Component test** thích hợp để kiểm tra nhiều trường hợp biên nhanh và lặp lại. Ví dụ, truyền vào các giá trị deadline khác nhau để xác minh retry không vượt tổng thời gian request. Thay dependency bằng mock giúp tạo lỗi có thể tái hiện, nhưng mock phải phản ánh đúng interface và semantics thực tế.

**Contract test** bảo vệ ranh giới giữa hai đội hoặc hai dịch vụ. Nó đặc biệt hữu ích khi một bên thay đổi schema, timeout hoặc cách diễn giải lỗi. Contract test giúp phát hiện thay đổi không tương thích trước khi tích hợp toàn bộ hệ thống.

**Integration test** đưa một dependency quan trọng vào phạm vi thật. Chẳng hạn, chạy service với database thật để xác minh transaction rollback, connection pool, durability và hành vi khi database restart. Đây là nơi các khác biệt giữa mock và hệ thống thật thường xuất hiện.

**Service/subsystem test** kiểm tra cơ chế bảo vệ trong phạm vi một nhóm thành phần: circuit breaker, bulkhead, bounded queue, retry budget và load shedding. Nó giúp quan sát lỗi bắt đầu ở dependency nào và lan đến tài nguyên nào.

**System/end-to-end test** chứng minh hành trình người dùng đáp ứng SLI/SLO. Đây là mức cần thiết khi kết quả phụ thuộc vào nhiều service, nhiều loại lưu trữ hoặc quy trình bất đồng bộ. Không nên dùng một test end-to-end duy nhất để thay thế tất cả test nhỏ hơn.

## 4. Chọn mức test theo loại rủi ro

Một cách chọn hiệu quả là bắt đầu từ câu hỏi cần chứng minh, sau đó chọn ranh giới nhỏ nhất vẫn chứa được cơ chế có thể tạo ra rủi ro.

| Rủi ro hoặc giả thuyết | Ranh giới tối thiểu nên cân nhắc | Khi nào cần mở rộng phạm vi |
|---|---|---|
| Retry vượt deadline | Component test cho retry policy và client adapter | Integration khi cần đo network và latency thật; system khi đánh giá thời gian người dùng chờ |
| Schema event không tương thích | Contract test giữa producer/consumer | Integration khi cần xác minh broker serialization, routing và version thực tế |
| Ghi đã ACK nhưng không bền vững | Integration với database/broker và transaction boundary | End-to-end khi phải đối soát trạng thái nghiệp vụ giữa nhiều service |
| Dependency chậm làm cạn worker | Service/subsystem với dependency và tải đại diện | System khi cần đo ảnh hưởng lên hành trình khác và SLO tổng thể |
| Replica lag làm đọc dữ liệu cũ | Integration với primary/replica và consistency check | End-to-end khi cần xác minh trải nghiệm read-after-write |
| Một node hoặc zone bị mất | Subsystem hoặc system test có topology dự phòng | Production validation khi topology test không đủ tương đồng với triển khai thật |
| Tác vụ nền gây suy giảm định kỳ | Soak test trên các service và tài nguyên dùng chung | System test khi cần xác minh tác động lên nhiều hành trình |
| Khôi phục sau sự cố | System/recovery exercise với dữ liệu đại diện | Mở rộng khi cần chứng minh RTO/RPO ở cấp vùng hoặc toàn hệ thống |

Không nên chỉ chọn ranh giới theo sơ đồ tổ chức hoặc tên repository. Ranh giới phải theo luồng dữ liệu và tài nguyên thực sự chia sẻ. Hai service thuộc hai đội khác nhau có thể cần cùng nằm trong một subsystem test nếu chúng cùng tạo ra một rủi ro lan truyền.

## 5. Cân bằng mô phỏng và dependency thật

Mock, stub và fake cho phép kiểm soát điều kiện test:

- **Stub:** trả kết quả đã định nghĩa để kiểm tra cách thành phần gọi xử lý phản hồi.
- **Mock:** mô phỏng dependency và thường kiểm tra cả lời gọi hoặc tương tác kỳ vọng.
- **Fake:** một triển khai đơn giản có hành vi gần với dependency thật, ví dụ repository lưu trong bộ nhớ.

Chúng hữu ích để tạo lỗi hiếm, timeout, phản hồi sai định dạng hoặc chuỗi sự kiện có thể tái hiện. Tuy nhiên, chúng có thể bỏ sót lỗi do DNS, TLS, connection pool, transaction isolation, disk, broker, network partition, quota hoặc cấu hình triển khai.

Nên dùng mô phỏng cho logic có thể kiểm soát tốt và dùng dependency thật khi rủi ro phụ thuộc vào hành vi của hạ tầng hoặc giao thức thực tế. Một chiến lược hợp lý là:

1. Kiểm tra logic và nhánh lỗi nhanh bằng component test với dependency mô phỏng.
2. Xác minh interface bằng contract test.
3. Chạy integration test với dependency thật hoặc phiên bản tương đương về hành vi.
4. Kiểm tra tương tác và tải ở mức service/subsystem.
5. Chạy một tập end-to-end nhỏ cho hành trình quan trọng và các tình huống failover/recovery.

Không giả định một dependency giả lập có cùng giới hạn, timing hoặc semantics với dịch vụ thật. Ghi rõ dependency nào được mô phỏng trong báo cáo để người đọc hiểu phạm vi kết luận.

## 6. Những tiêu chí quyết định ranh giới test

Khi chọn phạm vi, đánh giá các yếu tố sau:

**Rủi ro và mức độ ảnh hưởng.** Luồng thanh toán, dữ liệu đã xác nhận, quyền truy cập và khả năng khôi phục cần bằng chứng mạnh hơn chức năng hỗ trợ. Rủi ro càng lớn, càng cần kiểm thử ở ranh giới chứa toàn bộ đường đi của dữ liệu và trạng thái.

**Vị trí của failure mode.** Nếu lỗi nằm trong thuật toán retry, test ở component có thể đủ. Nếu giả thuyết là retry làm cạn pool của service khác, phạm vi phải chứa cả client, dependency và pool. Nếu giả thuyết liên quan split-brain, cần topology có nhiều node và cơ chế điều phối quyền ghi.

**Khả năng kiểm soát (controllability).** Có thể tiêm lỗi, tạo tải, khóa thời điểm, cô lập tenant hoặc khôi phục trạng thái một cách lặp lại không? Nếu không, test khó giải thích và khó tái hiện.

**Khả năng quan sát (observability).** Có thể liên kết request với trace, đo queue, xác định node, kiểm tra trạng thái dữ liệu và biết lúc nào dịch vụ thực sự phục hồi không? Một phạm vi rộng nhưng không có tín hiệu phù hợp sẽ tạo ra kết quả khó chẩn đoán.

**Tính đại diện.** Topology, cấu hình, dung lượng, phiên bản, dữ liệu và dependency có phản ánh đủ môi trường mục tiêu không? Một test chạy trên một node không thể chứng minh khả năng failover đa vùng.

**Chi phí và tốc độ phản hồi.** Test nhỏ thường chạy nhanh và phù hợp với mỗi lần thay đổi; test hệ thống cần nhiều tài nguyên và có thể chạy theo lịch hoặc trước phát hành quan trọng. Chi phí cao không phải lý do bỏ qua rủi ro; nó là lý do thiết kế portfolio có mức bao phủ hợp lý.

## 7. Đặt ranh giới theo luồng đồng bộ và bất đồng bộ

Với luồng đồng bộ, ranh giới thường theo chuỗi request/response và deadline. Cần đo end-to-end latency, timeout ở từng hop, retry, connection pool và hành vi fallback. Tổng timeout của các hop phải phù hợp deadline phía người dùng; nếu mỗi service tự đặt timeout mà không truyền deadline, request có thể tiếp tục chạy sau khi client đã bỏ cuộc.

Với luồng bất đồng bộ, ranh giới phải bao gồm producer, broker, consumer, nơi lưu trạng thái và quy trình retry/dead-letter. Chỉ kiểm tra producer gửi thành công hoặc consumer nhận message chưa chứng minh công việc đã hoàn tất bền vững. Cần kiểm tra:

- Event có được ghi bền vững và phân phối đúng partition không?
- Consumer có thể xử lý lặp an toàn bằng idempotency không?
- Ack được gửi ở thời điểm nào so với commit dữ liệu?
- Queue lag, retry queue và dead-letter queue được giới hạn và quan sát ra sao?
- Khi consumer dừng hoặc failover, event tồn được xử lý tiếp mà không mất hoặc tạo kết quả trùng không?
- Có thể đối soát event đầu vào với trạng thái nghiệp vụ cuối cùng không?

Ranh giới test phải theo đến điểm hoàn tất của hợp đồng nghiệp vụ. Với một event `PaymentConfirmed`, điểm hoàn tất có thể là khi order state đã được lưu và đối soát với payment ledger, không phải khi broker báo publish thành công.

## 8. Xây dựng portfolio kiểm thử nhiều tầng

Một portfolio tốt phân bổ kiểm thử theo rủi ro và bằng chứng, thay vì lặp cùng một kịch bản ở nhiều mức mà không có mục tiêu riêng.

```mermaid
flowchart TD
    A[Hành trình và rủi ro người dùng] --> B[Component và contract tests]
    B --> C[Integration tests với dependency thật]
    C --> D[Service/subsystem reliability tests]
    D --> E[System và end-to-end tests]
    E --> F[Production validation có kiểm soát]
    B --> G[Phản hồi nhanh và định vị lỗi]
    C --> H[Xác minh giao thức, persistence và consistency]
    D --> I[Đo lan truyền lỗi, tải và cơ chế bảo vệ]
    E --> J[Chứng minh SLI/SLO, failover và recovery]
    F --> K[Kiểm tra khác biệt môi trường thực]
```

Ví dụ portfolio cho checkout:

| Tầng | Kịch bản | Bằng chứng |
|---|---|---|
| Component | Retry policy dừng khi hết deadline; idempotency key ổn định | Số lần thử, tổng thời gian, kết quả logic |
| Contract | Payment adapter xử lý timeout, trạng thái pending và schema provider | Contract compatibility, mapping lỗi và version |
| Integration | Order service ghi database và phát event qua broker; restart ở các điểm khác nhau | Transaction state, durable event, duplicate handling |
| Subsystem | Inventory chậm dưới tải, checkout giới hạn worker và retry | Queue depth, pool utilization, circuit breaker, p99 |
| System | Dừng một node hoặc làm dependency không khả dụng trong hành trình checkout | Tỷ lệ checkout đúng, downtime, blast radius, SLI/SLO |
| Recovery | Khôi phục node, phát lại event và đối soát payment/order | RTO/RPO, queue drain, không mất hoặc trùng giao dịch |

Mỗi test nên có một câu hỏi chính. Ví dụ component test chứng minh retry policy đúng; integration test chứng minh database và broker xử lý bền vững; system test chứng minh người dùng vẫn nhận trạng thái nhất quán khi một dependency hỏng. Cách phân vai này giúp tránh nhiều test rộng, chậm nhưng trùng mục tiêu.

## 9. Ví dụ thực hành: chọn ranh giới cho lỗi inventory chậm

Giả sử checkout gọi inventory để giữ hàng, payment để thu tiền và order service để ghi đơn. Khi inventory chậm, request checkout có thể giữ worker lâu, retry làm tăng tải và người dùng có thể gửi lại thao tác. Nhóm muốn chứng minh lỗi inventory không làm sập toàn bộ checkout, không tạo đơn trùng và không thu tiền khi chưa giữ được hàng theo quy tắc nghiệp vụ.

Không có một test đơn lẻ đủ chứng minh mọi phần. Chia câu hỏi thành các ranh giới:

1. **Component:** kiểm tra timeout, retry budget, deadline propagation và idempotency của checkout client. Tiêm latency giả lập để bao phủ các nhánh biên.
2. **Contract:** xác minh inventory trả đúng semantics cho `available`, `rejected`, `timeout` và trạng thái không xác định; kiểm tra version schema.
3. **Integration:** chạy checkout với inventory service và database thật hoặc tương đương; xác minh giữ hàng có transaction/idempotency và không bị nhân đôi khi client retry.
4. **Subsystem:** tạo tải đồng thời và làm inventory chậm; quan sát worker pool, connection, queue, circuit breaker và ảnh hưởng đến các request không liên quan.
5. **System:** chạy hành trình checkout đầu cuối với payment/order; đo tỷ lệ hoàn tất đúng, p95/p99 và phạm vi người dùng bị ảnh hưởng.
6. **Recovery:** phục hồi inventory, xử lý request đang chờ, đối soát reservation, payment và order; đo thời gian SLI trở lại mục tiêu và xác minh RPO cho các ghi đã xác nhận.

Tiêu chí pass cần xác định trước: checkout không vượt giới hạn latency hoặc error rate đã thống nhất; thao tác không tạo reservation, order hoặc payment trùng; request không liên quan vẫn nằm trong SLO; sau phục hồi, queue được xử lý theo chính sách và dữ liệu nhất quán. Nếu component test pass nhưng subsystem test làm worker cạn, cần sửa cơ chế ở ranh giới tương tác thay vì kết luận toàn bộ reliability đã đạt.

## 10. Mẫu mô tả ranh giới và kế hoạch test

Mẫu dưới đây giúp ghi rõ phạm vi và giới hạn kết luận của một kịch bản. Các giá trị cần thay theo kiến trúc thực tế.

```yaml
reliability_test:
  journey: checkout
  objective: contain_inventory_dependency_latency
  boundary:
    level: service-subsystem
    included:
      - checkout-service
      - inventory-service
      - checkout-worker-pool
    simulated:
      - payment-provider
    excluded:
      - notification-worker
  dependencies:
    protocol: synchronous-http
    timeout: approved_deadline
    retry_budget: approved_limit
  injected_fault:
    target: inventory-service
    condition: controlled_latency
    duration: approved_window
  measurements:
    - checkout_success_rate
    - checkout_p99
    - worker_pool_utilization
    - queue_depth
    - reservation_order_consistency
  recovery:
    service_restore_target: approved_rto
    data_loss_target: approved_rpo
  limitations:
    - payment_provider_is_simulated
```

Trong báo cáo kết quả, nêu rõ phần nào chạy thật, phần nào mô phỏng, topology, phiên bản, tải, dữ liệu, fault, cửa sổ đo và SLI/SLO. Ghi cả những giới hạn khiến kết quả chưa thể khẳng định điều gì. Ví dụ, nếu payment provider được mô phỏng, test không chứng minh được hành vi quota, TLS, rate limit hoặc failover của nhà cung cấp thật.

## 11. Các sai lầm khi chọn ranh giới

- **Chỉ test từng service riêng lẻ.** Bỏ sót lỗi do timeout, retry, tài nguyên dùng chung và trạng thái giữa nhiều service.
- **Chỉ test end-to-end.** Khó định vị nguyên nhân, thời gian chạy lâu và thường thiếu bao phủ các nhánh lỗi hiếm.
- **Mock mọi dependency.** Không phát hiện được lỗi network, persistence, transaction, quota và khác biệt cấu hình thực.
- **Dùng môi trường nhỏ hơn nhiều so với production.** Không thể kết luận về capacity, queue, fan-out hoặc failover khi topology và tải khác xa.
- **Không ghi dependency mô phỏng.** Người đọc có thể hiểu nhầm test đã bao phủ nhà cung cấp hoặc hạ tầng thật.
- **Chọn phạm vi theo ranh giới đội ngũ.** Lỗi có thể lan qua nhiều nhóm và tài nguyên dùng chung; test cần theo đường phụ thuộc thực tế.
- **Không kiểm tra dữ liệu sau test.** Endpoint khỏe lại chưa chứng minh giao dịch, event, replica và queue đã nhất quán.
- **Không có tiêu chí dừng và phục hồi.** Fault injection rộng có thể vượt phạm vi dự kiến nếu thiếu giới hạn và điều kiện dừng.

Chọn ranh giới test tốt là chọn phạm vi nhỏ nhất có thể tái hiện cơ chế rủi ro và phạm vi đủ rộng để chứng minh tác động người dùng. Kết hợp component, contract, integration, subsystem, system và recovery tests tạo ra bằng chứng từ interface đến hành trình cuối. Khi mỗi tầng có mục tiêu rõ, reliability testing vừa định vị lỗi nhanh vừa chứng minh được SLI/SLO, khả năng cô lập dependency và tính đúng đắn của dữ liệu sau failover.
