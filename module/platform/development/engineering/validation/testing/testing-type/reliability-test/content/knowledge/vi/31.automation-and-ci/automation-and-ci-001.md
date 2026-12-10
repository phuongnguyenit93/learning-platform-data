# Tách thử nghiệm nhanh theo thành phần khỏi diễn tập toàn hệ thống

## Mục tiêu bài học

Kiểm thử độ tin cậy cần diễn ra ở nhiều phạm vi. Một kiểm tra nhanh trên một thành phần có thể phát hiện lỗi timeout, retry, circuit breaker hoặc xử lý dữ liệu sai trong vài giây. Một diễn tập toàn hệ thống có thể kiểm tra failover, dependency chain, năng lực phục hồi và tác động đến hành trình nghiệp vụ, nhưng thường tốn thời gian chuẩn bị, tài nguyên và điều phối hơn.

Nếu mọi thay đổi đều phải chờ một diễn tập lớn, phản hồi trong CI sẽ chậm và nhóm khó xác định thành phần gây lỗi. Nếu chỉ chạy kiểm tra nhỏ, nhóm có thể bỏ sót lỗi chỉ xuất hiện khi nhiều dịch vụ, mạng, dữ liệu và cơ chế điều phối cùng tương tác. Cần xây dựng một danh mục thử nghiệm theo tầng, chọn phạm vi dựa trên rủi ro và dùng kết quả của tầng nhỏ để quyết định khi nào cần mở rộng sang diễn tập lớn.

Sau bài học, bạn có thể:

- Phân biệt kiểm tra nhanh theo thành phần, kiểm thử tích hợp và diễn tập toàn hệ thống.
- Chọn phạm vi thử nghiệm theo loại thay đổi, blast radius và rủi ro nghiệp vụ.
- Thiết kế reliability checks nhanh, xác định, có thể chạy thường xuyên trong CI.
- Xác định những giả định mà kiểm tra thành phần không thể chứng minh.
- Lập kế hoạch diễn tập end-to-end với môi trường, dependency, dữ liệu và guardrail phù hợp.
- Tổ chức cadence, quality gate, escalation và bằng chứng qua các tầng.
- Tối ưu thời gian phản hồi mà vẫn giữ khả năng phát hiện lỗi phân tán và lỗi phục hồi.

## 1. Vì sao cần tách phạm vi thử nghiệm?

Reliability testing trả lời nhiều câu hỏi khác nhau. Một số câu hỏi có thể được kiểm tra bằng một process hoặc một service giả lập; số khác cần nhiều dịch vụ thật, hạ tầng thật hoặc một hành trình nghiệp vụ xuyên suốt.

Ví dụ, để kiểm tra retry policy có giới hạn số lần thử và dùng backoff, nhóm có thể chạy một unit/component test với dependency giả lập. Để kiểm tra khi Inventory Service chậm thì Order Service có giữ connection pool đến mức làm nghẽn cả checkout hay không, cần ít nhất một môi trường tích hợp với các thành phần liên quan. Để xác minh người dùng vẫn hoàn tất giao dịch khi một zone mất kết nối và traffic chuyển sang zone còn lại, cần một diễn tập ở phạm vi hệ thống hoặc miền lỗi.

Mỗi phạm vi có ưu điểm và giới hạn:

- Phạm vi nhỏ giúp chạy nhanh, lặp lại nhiều lần, khoanh vùng nguyên nhân và kiểm soát điều kiện tốt.
- Phạm vi tích hợp giúp xác minh hợp đồng và tương tác giữa các thành phần.
- Phạm vi toàn hệ thống giúp kiểm tra các hiệu ứng kết hợp, routing, capacity, dữ liệu và quy trình vận hành thực tế.

Không nên coi một tầng là bằng chứng thay thế hoàn toàn cho tầng khác. Một component test đạt không chứng minh failover toàn hệ thống thành công; một diễn tập lớn đạt cũng không đảm bảo mọi nhánh xử lý lỗi nhỏ đều đã được kiểm tra.

## 2. Các tầng của danh mục reliability testing

Có thể tổ chức danh mục theo bốn tầng. Tên tầng không bắt buộc phải giống nhau giữa các nhóm; điều quan trọng là phạm vi, tốc độ, môi trường và bằng chứng được định nghĩa rõ.

| Tầng | Phạm vi | Đặc điểm | Câu hỏi điển hình |
|---|---|---|---|
| T1 — Component | Một hàm, module, process hoặc service cô lập | Nhanh, xác định, dễ lặp và khoanh vùng | Retry có dừng đúng giới hạn? Timeout có được áp dụng? |
| T2 — Integration/contract | Một nhóm service hoặc dependency trực tiếp | Kiểm tra giao thức, hợp đồng và trạng thái liên service | Service có xử lý đúng khi broker redeliver message? |
| T3 — System scenario | Hành trình nghiệp vụ qua nhiều service trong môi trường tích hợp | Có workload, telemetry và dữ liệu đại diện | Checkout có hoàn tất khi một dependency chậm? |
| T4 — Full-system exercise | Nhiều miền lỗi, vùng, cluster hoặc quy trình vận hành | Điều phối rộng, blast radius lớn hơn, cần guardrail và người phụ trách | Failover và phục hồi dữ liệu có đạt RTO/RPO trên toàn hành trình? |

### 2.1. Tầng component

Tầng này kiểm tra hành vi của một thành phần trong điều kiện lỗi được kiểm soát. Dependency có thể được thay bằng fake, stub, mock server hoặc test container tùy mục tiêu.

Ví dụ:

- Khi dependency timeout, client có áp dụng deadline và không retry vô hạn.
- Khi nhận cùng idempotency key hai lần, service không tạo side effect trùng.
- Khi circuit breaker mở, request bị từ chối nhanh theo chính sách.
- Khi worker nhận message lỗi, retry và dead-letter diễn ra đúng số lần.
- Khi process restart, trạng thái bền vững không bị mất.

Tầng component thường phù hợp để chạy trên mỗi pull request hoặc mỗi commit vì thời gian ngắn và ít phụ thuộc môi trường.

### 2.2. Tầng integration và contract

Tầng này kiểm tra một số thành phần thật hoặc tương thích giao thức. Dependency có thể chạy trong container, sandbox hoặc môi trường test chuyên biệt.

Ví dụ:

- Order Service gọi Inventory Service qua HTTP/gRPC và xử lý timeout đúng.
- Producer phát event theo schema mà consumer hiện tại hiểu được.
- Database transaction và outbox ghi nhận nhất quán.
- Consumer xử lý redelivery mà không tạo side effect lặp.
- Service discovery và authentication hoạt động giữa các thành phần.

Tầng này phát hiện lỗi tích hợp mà mock đơn giản có thể che giấu, nhưng chưa nhất thiết phản ánh tải, topology hoặc failure domain production.

### 2.3. Tầng system scenario

Tầng này chạy một hành trình nghiệp vụ qua các service liên quan, với workload, dữ liệu và telemetry đủ để đánh giá kết quả đầu-cuối.

Ví dụ:

- Tạo đơn, giữ hàng, phát event và xác nhận trạng thái downstream khi broker chậm.
- Chạy tải ổn định trong khi một dependency tăng latency.
- Dừng một replica và xác minh request được chuyển sang replica khác.
- Phục hồi database test đến một checkpoint và đối soát dữ liệu của hành trình.

### 2.4. Tầng full-system exercise

Diễn tập toàn hệ thống kiểm tra tương tác giữa nhiều service, hạ tầng, miền lỗi và quy trình vận hành. Có thể bao gồm failover giữa vùng, mất một dependency dùng chung, phục hồi từ backup, xử lý backlog, chuyển traffic và phối hợp giữa các nhóm.

Tầng này thường cần phê duyệt phạm vi, điều phối thời gian, người chỉ huy, kênh liên lạc, điều kiện dừng và kế hoạch khôi phục. Nó nên được thực hiện theo cadence phù hợp với mức rủi ro, không nhất thiết ở mỗi commit.

## 3. Những gì kiểm tra nhanh có thể và không thể chứng minh

### 3.1. Kiểm tra nhanh có thể chứng minh

- Logic retry, timeout, backoff, jitter và circuit breaker theo cấu hình.
- Xử lý exception, cancellation và trạng thái lỗi của một thành phần.
- Idempotency ở ranh giới module hoặc service.
- Quy tắc validate, fallback và dữ liệu đầu vào lỗi.
- Hành vi khi dependency trả response chậm, lỗi hoặc sai schema.
- Cơ chế lưu trạng thái và khôi phục process trong điều kiện cô lập.
- Contract giữa producer/consumer hoặc client/server.

### 3.2. Kiểm tra nhanh không đủ để chứng minh

- Routing thực tế giữa zone hoặc region.
- Capacity khi mất node hoặc nhiều replica cùng lúc.
- Network partition, DNS propagation hoặc thay đổi route trên topology thực.
- Sự phối hợp của autoscaling, load balancer, service mesh và control plane.
- Tính nhất quán của nhiều database, broker, cache và object store.
- RTO/RPO đầu-cuối của quy trình phục hồi.
- Khả năng vận hành của đội ngũ khi phải điều phối failover hoặc restore.
- Tác động của tải nền, tenant lớn và dependency dùng chung.

Kết quả component test chỉ có ý nghĩa trong các giả định đã thiết lập. Nếu test thay database bằng mock, nó không chứng minh transaction log, lock, replication hoặc failover của database thật hoạt động đúng.

## 4. Chọn phạm vi theo loại thay đổi và rủi ro

Không phải mọi thay đổi đều cần diễn tập toàn hệ thống. Hãy xác định thay đổi tác động đến lớp nào, có thể làm hỏng thuộc tính nào và phạm vi lỗi tối đa là bao nhiêu.

### 4.1. Thay đổi logic cục bộ

Ví dụ: sửa retry count, timeout mapping hoặc parser response.

Phạm vi thường phù hợp:

- Component test bao phủ nhánh thành công, timeout, lỗi và retry.
- Contract test xác nhận response/error mapping tương thích.
- System test bổ sung nếu thay đổi ảnh hưởng latency, load hoặc side effect liên service.

### 4.2. Thay đổi dependency hoặc giao thức

Ví dụ: đổi broker client, nâng database driver, thay API version hoặc message schema.

Phạm vi thường cần:

- Component test cho logic xử lý lỗi.
- Integration/contract test với phiên bản dependency tương ứng.
- System scenario xác minh luồng nghiệp vụ và telemetry.
- Diễn tập rộng hơn nếu dependency là shared critical path hoặc thay đổi cơ chế failover.

### 4.3. Thay đổi hạ tầng hoặc topology

Ví dụ: thay network policy, service mesh, load balancer, node pool hoặc region routing.

Component test có thể kiểm tra cấu hình hoặc logic controller, nhưng cần system/full-system exercise để chứng minh đường traffic và failure domain thực tế. Kiểm tra cần bao gồm cả đường điều khiển và khả năng rollback.

### 4.4. Thay đổi backup, restore hoặc failover

Các thay đổi này có rủi ro dữ liệu và RTO/RPO. Cần integration/system test để kiểm tra backup chain, log replay, replication và đối soát. Full-system exercise phù hợp khi cần xác minh nhiều dependency và quy trình vận hành cùng phục hồi.

### 4.5. Ma trận chọn phạm vi

| Loại thay đổi/rủi ro | Component | Integration | System | Full-system |
|---|---:|---:|---:|---:|
| Sửa retry/timeout cục bộ | Bắt buộc | Khi có contract ảnh hưởng | Theo rủi ro | Hiếm khi cần |
| Đổi client/driver dependency | Bắt buộc | Bắt buộc | Thường cần | Nếu ảnh hưởng critical path rộng |
| Thay schema/message contract | Bắt buộc | Bắt buộc | Cần cho luồng nghiệp vụ | Khi nhiều miền hoặc consumer trọng yếu |
| Thay routing/network topology | Hỗ trợ | Có thể | Bắt buộc | Theo phạm vi blast radius |
| Thay failover/replication | Hỗ trợ | Bắt buộc | Bắt buộc | Thường cần cho thay đổi rủi ro cao |
| Thay backup/restore/PITR | Hỗ trợ | Bắt buộc | Bắt buộc | Cần khi RTO/RPO phụ thuộc nhiều hệ thống |
| Sửa UI hoặc logic không ảnh hưởng reliability | Theo thay đổi | Khi cần | Theo rủi ro | Thường không cần |

Ma trận là điểm khởi đầu. Owner của service và reliability owner cần quyết định phạm vi cuối cùng dựa trên kiến trúc, blast radius và lịch sử sự cố.

## 5. Thiết kế reliability checks nhanh cho CI

Một check nhanh tốt có mục tiêu nhỏ, điều kiện rõ, thời gian giới hạn và kết quả dễ chẩn đoán. Nó cần chạy độc lập với môi trường bên ngoài không ổn định nếu mục tiêu là kiểm tra logic của component.

### 5.1. Đặc tính của một check nhanh

- **Deterministic:** cùng input và điều kiện tạo kết quả nhất quán.
- **Isolated:** không ảnh hưởng hệ thống dùng chung hoặc dữ liệu thật.
- **Bounded:** có timeout và giới hạn tài nguyên riêng.
- **Repeatable:** có thể chạy lại để xác nhận lỗi.
- **Diagnostic:** chỉ rõ assertion, component và điều kiện gây lỗi.
- **Fast feedback:** hoàn tất trong thời gian phù hợp với pipeline.
- **Owned:** có nhóm chịu trách nhiệm sửa khi check thất bại.

### 5.2. Ví dụ component checks

| Thuộc tính | Thiết lập test | Assertion |
|---|---|---|
| Timeout | Dependency giả lập không trả response | Caller dừng chờ theo deadline |
| Retry | Dependency trả lỗi tạm thời một số lần | Attempt count không vượt giới hạn; có backoff |
| Circuit breaker | Tỷ lệ lỗi vượt ngưỡng trong test | Breaker mở và request tiếp theo fail fast |
| Idempotency | Gửi cùng key nhiều lần | Chỉ một side effect được tạo |
| Cancellation | Hủy trước điểm commit | Worker dừng tại điểm an toàn |
| Message redelivery | Gửi lại cùng message ID | Consumer không xử lý nghiệp vụ trùng |
| Resource cleanup | Kết thúc test khi operation đang chạy | Worker, connection và temporary resource được giải phóng |
| Recovery state | Restart process sau checkpoint | Trạng thái bền vững được nạp lại đúng |

### 5.3. Dùng fake, stub, mock và test container đúng mục đích

- **Fake:** triển khai đơn giản có hành vi gần giống dependency để kiểm tra logic.
- **Stub:** trả kết quả định trước để tạo một nhánh điều kiện.
- **Mock:** xác minh lời gọi hoặc tương tác cụ thể.
- **Test container/sandbox:** chạy dependency thật hoặc tương thích để kiểm tra protocol, transaction và hành vi sản phẩm.

Mock quá chi tiết có thể khiến test chỉ xác nhận implementation hiện tại thay vì hợp đồng thực tế. Với database, broker hoặc network client, dùng test container hoặc môi trường tương thích khi cần kiểm tra semantics thật.

### 5.4. Không tạo test flaky

Tránh phụ thuộc vào sleep cố định, thời gian hệ thống không kiểm soát hoặc service bên ngoài không ổn định. Dùng synchronization primitive, polling có deadline, fake clock khi phù hợp và dữ liệu test có ID riêng.

Nếu test thất bại không ổn định, lưu log và điều kiện thực thi để phân loại. Không tự động retry toàn bộ suite vô hạn vì có thể che giấu lỗi thật và kéo dài pipeline.

## 6. Thiết kế integration tests có kiểm soát

Integration test nên xác minh những ranh giới mà component test không thể đại diện chính xác.

### 6.1. Chọn dependency thật cần thiết

Không nhất thiết khởi chạy toàn bộ kiến trúc cho mọi integration test. Chọn đúng dependency liên quan đến giả thuyết:

- Database thật khi cần kiểm tra transaction, constraint, isolation hoặc migration.
- Broker thật khi cần kiểm tra ack, offset, redelivery và ordering.
- HTTP/gRPC service thật hoặc contract-compatible khi cần kiểm tra serialization, timeout và authentication.
- Network proxy khi cần kiểm tra connection reset, latency hoặc routing ở ranh giới cụ thể.

### 6.2. Giữ môi trường và dữ liệu cô lập

Mỗi run nên có namespace, schema, topic, tenant hoặc dataset riêng nếu có thể. Dùng Run ID để liên kết tài nguyên và cleanup. Nếu phải dùng dependency chung, giới hạn quota và tránh test có thể tác động dữ liệu hoặc traffic của nhóm khác.

### 6.3. Kiểm tra contract và phiên bản

Integration test cần ghi version của service, schema, broker/client và config. Một test đạt với dependency version cũ không chứng minh tương thích với version mới sẽ được triển khai.

Với producer/consumer, kiểm tra cả chiều tương thích cần thiết trong giai đoạn rollout, không chỉ một chiều trên phiên bản hiện tại.

## 7. Thiết kế diễn tập toàn hệ thống

Diễn tập toàn hệ thống kiểm tra một giả thuyết reliability xuyên qua nhiều thành phần và quy trình vận hành. Nó cần có mục tiêu cụ thể, phạm vi giới hạn, người điều phối và bằng chứng đo được.

### 7.1. Bắt đầu từ giả thuyết

Ví dụ:

“Khi Inventory Service mất kết nối trong 3 phút, Order Service sẽ giới hạn retry, giữ goodput của chức năng không phụ thuộc kho trong ngưỡng đã định, không tạo đơn trùng và phục hồi backlog sau khi dependency hoạt động lại.”

Giả thuyết cần nêu:

- Fault hoặc sự kiện kích hoạt.
- Hệ thống và dependency trong phạm vi.
- Hành vi mong đợi của từng service.
- SLI/SLO, goodput và correctness criteria.
- Điều kiện dừng và cách phục hồi.
- Bằng chứng cần thu thập.

### 7.2. Xác định blast radius và quyền tác động

Ghi rõ môi trường, cluster, region/zone, tenant, workload, tài nguyên được phép gây lỗi và tài nguyên bị loại trừ. Dùng allowlist và dry-run để xác nhận target trước khi apply.

Với diễn tập toàn hệ thống, cần xác định cả dependency dùng chung và đường điều khiển. Kill switch phải hoạt động độc lập với thành phần đang bị fault.

### 7.3. Readiness gate

Trước khi bắt đầu, xác minh:

- Đúng môi trường và đúng phiên bản.
- Baseline ổn định và không có incident đang diễn ra ảnh hưởng kết quả.
- Capacity đủ cho workload, fault và recovery.
- Load generator đã được hiệu chuẩn.
- Dataset và checkpoint có thể đối soát.
- Metric, log, trace và alert hoạt động.
- Stop condition, owner, kênh liên lạc và rollback sẵn sàng.
- Các nhóm liên quan biết thời gian và phạm vi diễn tập.

Nếu một điều kiện quan trọng chưa đạt, hoãn diễn tập hoặc thu hẹp scope. Không áp dụng fault chỉ để kiểm tra xem môi trường có sẵn sàng hay không.

### 7.4. Thực hiện theo từng giai đoạn

Một diễn tập lớn có thể bắt đầu bằng một fault nhỏ, xác minh hành vi, rồi mới tăng cường độ hoặc phạm vi. Mỗi bước có điều kiện tiếp tục rõ ràng.

Ví dụ:

1. Chạy baseline và lưu kết quả.
2. Áp dụng latency nhỏ cho một dependency test.
3. Xác minh timeout, retry và circuit breaker.
4. Tăng mức lỗi hoặc chuyển sang một replica/zone theo kế hoạch.
5. Quan sát goodput, latency, error rate và backlog.
6. Gỡ fault, theo dõi recovery và đối soát dữ liệu.
7. Chỉ chuyển sang phạm vi kế tiếp khi guardrail và bằng chứng đạt.

### 7.5. Điều phối và giao tiếp

Với diễn tập rộng, chỉ định:

- Exercise lead: chịu trách nhiệm quyết định tiếp tục/dừng.
- Fault operator: áp dụng và gỡ fault.
- Service owners: quan sát thành phần và xác nhận hành vi.
- Observer/scribe: ghi timeline, quyết định và bằng chứng.
- Recovery owner: thực hiện phục hồi và đối soát.

Ghi một timeline thống nhất theo UTC. Mọi thay đổi phạm vi, pause, rollback và stop phải có thời điểm và người quyết định.

## 8. Tự động hóa theo tầng trong CI/CD

Pipeline nên chạy check có phạm vi phù hợp ở đúng thời điểm. Không đưa một diễn tập nhiều giờ vào mọi pull request nếu nó làm phản hồi chậm mà không tăng giá trị phát hiện tương ứng.

### 8.1. Ví dụ pipeline nhiều tầng

```mermaid
flowchart TD
    PR[Pull request / commit] --> C[Component reliability checks]
    C -->|Pass| I[Integration and contract checks]
    C -->|Fail| F1[Block change and report]
    I -->|Pass| S[System scenario tests]
    I -->|Fail| F2[Block change and report]
    S -->|Pass| D[Deploy to staged environment]
    S -->|Fail| F3[Hold release]
    D --> R[Observe SLI/SLO guardrails]
    R -->|Pass| P[Progressive rollout]
    R -->|Fail| RB[Stop / rollback / investigate]
    P --> G[Scheduled full-system exercise]
```

Sơ đồ là một mẫu tổ chức. Một số dự án có thể chạy integration song song với component tests, hoặc chỉ chạy system scenario trên nhánh chính. Chọn cấu trúc theo thời gian pipeline và mức độ phụ thuộc.

### 8.2. Quality gate theo tầng

| Gate | Điều kiện ví dụ | Hành động khi fail |
|---|---|---|
| Component | Không có regression ở timeout/retry/idempotency checks | Chặn merge hoặc yêu cầu sửa |
| Integration | Contract, transaction và dependency semantics đạt | Chặn build/release candidate |
| System | Goodput, latency, error rate và correctness trong ngưỡng | Giữ release ở môi trường test |
| Staged rollout | Guardrail theo version/cohort đạt qua cửa sổ quan sát | Pause hoặc rollback theo runbook |
| Full-system exercise | Failover, recovery và RTO/RPO đạt theo kế hoạch | Không đóng exercise; tạo remediation item |

Gate phải dùng kết quả thực tế và ngưỡng đã thống nhất. Không biến mọi cảnh báo thành blocker nếu chưa phân biệt signal và noise; cũng không bỏ qua lỗi correctness chỉ vì latency vẫn tốt.

### 8.3. Phân loại lỗi và rerun

Khi test fail, lưu test ID, commit, version, environment, Run ID, log và điều kiện fault. Phân loại lỗi:

- Product defect: hành vi thành phần hoặc hệ thống sai.
- Environment failure: dependency hoặc môi trường test không sẵn sàng.
- Test harness failure: runner, generator hoặc assertion có lỗi.
- Flaky result: kết quả không ổn định, cần điều tra nguyên nhân.

Chỉ rerun khi có lý do rõ ràng và giữ lại kết quả lần đầu. Không tự động biến một lần rerun pass thành pass cuối nếu lần fail ban đầu chưa được giải thích.

## 9. Cadence: chạy thường xuyên và diễn tập định kỳ

Tần suất cần cân bằng giữa tốc độ phản hồi, chi phí và mức rủi ro. Một mẫu tham khảo:

| Tần suất | Phạm vi thường phù hợp | Mục tiêu |
|---|---|---|
| Mỗi commit/PR | Component checks | Phát hiện regression nhanh |
| Mỗi build hoặc merge chính | Integration/contract | Xác minh ranh giới service/dependency |
| Mỗi release candidate | System scenarios | Kiểm tra luồng nghiệp vụ và SLI/SLO |
| Theo lịch hằng tuần/tháng hoặc theo thay đổi lớn | Full-system exercise | Kiểm chứng failover, phục hồi và quy trình vận hành |
| Sau sự cố hoặc thay đổi kiến trúc trọng yếu | Exercise có mục tiêu | Xác minh remediation và giả thuyết mới |

Đây là cadence tham khảo, không phải lịch bắt buộc. Dịch vụ có rủi ro cao, thay đổi thường xuyên hoặc yêu cầu compliance có thể cần diễn tập thường xuyên hơn. Một service ổn định, blast radius nhỏ có thể dùng lịch nhẹ hơn nếu có bằng chứng phù hợp.

### 9.1. Sự kiện làm tăng nhu cầu diễn tập

- Thay đổi topology, region, network hoặc failover policy.
- Thay database engine, backup, replication hoặc restore procedure.
- Thay broker, message semantics hoặc consumer ownership.
- Thay retry, timeout, circuit breaker hoặc rate limit ở critical path.
- Sự cố production cho thấy một giả định reliability không đúng.
- Thay đổi lớn trong traffic mix hoặc capacity model.

### 9.2. Không dùng cadence thay cho risk assessment

Một diễn tập hằng tháng không đảm bảo thay đổi quan trọng vừa triển khai đã được kiểm tra. Ngược lại, chạy full-system exercise quá thường xuyên có thể làm tăng rủi ro vận hành và gây mệt mỏi cho các nhóm. Hãy kết hợp lịch định kỳ với trigger dựa trên thay đổi và sự cố.

## 10. Chuyển từ lỗi nhỏ sang diễn tập lớn

Kết quả ở tầng nhỏ có thể chỉ ra khi nào cần mở rộng phạm vi.

### 10.1. Điều kiện mở rộng

Mở rộng từ component sang integration/system khi:

- Lỗi phụ thuộc vào protocol, connection pool hoặc runtime thật.
- Cần xác minh interaction giữa hai hoặc nhiều service.
- Component test dùng fake không đại diện được semantics của dependency.
- Có thay đổi schema, message contract hoặc transaction boundary.
- Cần đo latency, throughput, goodput hoặc backlog dưới tải.

Mở rộng lên full-system khi:

- Thay đổi ảnh hưởng nhiều failure domain hoặc region.
- Cần kiểm chứng failover, recovery, backup/restore hoặc RTO/RPO.
- Có dependency dùng chung có thể lan lỗi.
- Cần xác minh quy trình phối hợp giữa nhiều nhóm.
- Sự cố trước đó cho thấy kiểm tra nhỏ chưa bao phủ nguyên nhân.

### 10.2. Điều kiện không nên mở rộng

Không mở rộng chỉ vì một component test fail do assertion sai hoặc môi trường runner hỏng. Trước tiên xác minh test harness và tái hiện lỗi ở phạm vi nhỏ nhất. Điều này giảm thời gian điều tra và tránh đưa fault không cần thiết vào môi trường lớn.

### 10.3. Giữ liên kết giữa các tầng

Mỗi tầng cần tham chiếu cùng giả thuyết, operation semantics và định danh liên quan. Lưu:

- Test case ID và scenario ID.
- Commit/build/version.
- Dependency và config version.
- Environment và Run ID.
- Fault type, target và intensity.
- SLI/SLO và assertion.
- Artifact, log, metric, trace và kết quả đối soát.

Khi một component check phát hiện retry vô hạn, system exercise tương ứng có thể kiểm tra xem retry amplification có làm tăng backlog và ảnh hưởng các service khác hay không.

## 11. Ví dụ: kiểm tra dependency chậm từ component đến toàn hệ thống

Giả sử Order Service gọi Inventory Service trước khi xác nhận đơn hàng. Nhóm muốn xác minh dependency chậm không làm cạn connection pool và các chức năng độc lập vẫn phục vụ được.

### 11.1. Tầng component

Giả lập Inventory Service phản hồi chậm hơn deadline. Kiểm tra:

- Order Service dừng chờ đúng thời gian.
- Retry không vượt giới hạn.
- Circuit breaker mở theo chính sách.
- Request không giữ tài nguyên vô hạn.
- Operation timeout không tạo đơn hoặc side effect trùng.

Kết quả cho biết logic cục bộ xử lý đúng trong điều kiện giả lập.

### 11.2. Tầng integration

Chạy Order Service và Inventory Service test thật qua network path tương tự môi trường triển khai. Tạo latency có kiểm soát tại proxy hoặc test endpoint. Kiểm tra timeout thực tế, connection reuse, serialization, trace propagation và log correlation.

### 11.3. Tầng system scenario

Chạy workload gồm tạo đơn, xem lịch sử và tra cứu sản phẩm. Làm chậm Inventory Service trong một cửa sổ xác định. Theo dõi:

- Goodput của tạo đơn và các chức năng không phụ thuộc inventory.
- p95/p99 latency và timeout rate.
- Connection pool, worker, queue và retry amplification.
- Dữ liệu đơn hàng, reservation và event downstream.
- Thời gian phục hồi sau khi gỡ fault.

### 11.4. Tầng full-system exercise

Nếu Inventory Service dùng chung nhiều vùng hoặc có failover policy phức tạp, tổ chức diễn tập theo phạm vi đã duyệt để kiểm tra chuyển vùng, routing, capacity và quy trình vận hành. Dừng nếu blast radius vượt allowlist hoặc chức năng ngoài scope suy giảm.

### 11.5. Cách đọc kết quả

Nếu component test pass nhưng integration test fail, tập trung vào protocol, timeout semantics hoặc connection behavior. Nếu integration pass nhưng system test fail, kiểm tra workload, capacity, retry interaction và dependency chain. Nếu system test pass nhưng full-system exercise fail, xem lại topology, control plane, failure domain, data replication và phối hợp vận hành.

## 12. Bằng chứng và báo cáo theo từng tầng

Không nên dùng cùng một báo cáo cho mọi tầng mà không phân biệt phạm vi. Mỗi kết quả cần ghi rõ điều gì đã được chứng minh và giả định nào chưa được kiểm tra.

### 12.1. Hồ sơ component check

- Test ID, component/version và commit.
- Input, dependency fake/stub và điều kiện fault.
- Timeout, retry count và expected state.
- Assertion, kết quả và thời lượng.
- Log hoặc trace cục bộ nếu cần.

### 12.2. Hồ sơ integration/system

- Scenario ID, Run ID, environment và dependency versions.
- Dataset, workload và baseline.
- Fault event, target và timeline.
- Goodput, latency, error rate, saturation và queue.
- Kết quả transaction, consistency và operation reconciliation.
- Log, metric, trace và artifact manifest.

### 12.3. Hồ sơ full-system exercise

- Giả thuyết, phạm vi, người phê duyệt và exercise lead.
- Dependency/failure-domain map và allowlist.
- Readiness gate, stop conditions và rollback plan.
- Timeline quyết định và thao tác của từng nhóm.
- Availability, SLI/SLO, goodput, RTO/RPO.
- Kết quả phục hồi dữ liệu và xác minh end-to-end.
- Deviation, sự cố phát sinh, remediation owner và thời hạn.

### 12.4. Ghi giới hạn bằng chứng

Một component test với mock có thể chứng minh logic retry, nhưng không chứng minh latency của network hoặc semantics của database. Ghi rõ điều kiện giả lập và phần chưa được kiểm tra giúp người đọc không suy diễn quá mức từ kết quả pass.

## 13. Mẫu danh mục thử nghiệm theo tầng

```yaml
reliability_test_portfolio:
  service: order-service
  checks:
    - id: RETRY-UNIT-001
      tier: component
      trigger: every_pull_request
      fault: dependency_timeout
      assertions:
        - deadline_respected
        - retry_limit_respected
        - no_duplicate_side_effect
      max_duration: 30s
    - id: ORDER-INV-CONTRACT-002
      tier: integration
      trigger: main_branch_and_release_candidate
      fault: inventory_slow_response
      assertions:
        - contract_compatible
        - trace_context_propagated
        - timeout_observed
      max_duration: 5m
    - id: CHECKOUT-SYSTEM-003
      tier: system
      trigger: release_candidate
      fault: inventory_latency_injection
      assertions:
        - goodput_within_target
        - unrelated_flow_remains_available
        - data_reconciled
      max_duration: 30m
    - id: REGION-RECOVERY-004
      tier: full_system
      trigger: scheduled_or_topology_change
      fault: controlled_region_failover
      assertions:
        - failover_completed
        - rto_within_target
        - rpo_within_target
        - end_to_end_consistency
      requires_exercise_lead: true
      requires_approval: true
```

Các ID, trigger và thời lượng chỉ minh họa. Thực tế cần chọn cadence, ngưỡng và phạm vi dựa trên risk assessment, khả năng môi trường và yêu cầu vận hành. Không dùng cấu hình này để tự động gây lỗi trên production.

## 14. Những sai lầm thường gặp

- **Chỉ chạy component tests:** bỏ sót network, routing, capacity và tương tác giữa service.
- **Chỉ chạy diễn tập lớn:** phản hồi chậm, khó khoanh vùng và tốn tài nguyên cho lỗi logic nhỏ.
- **Dùng mock để khẳng định dependency thật:** mock không tái hiện đầy đủ protocol, transaction hoặc failure semantics.
- **Gọi mọi integration test là system test:** không phân biệt được phạm vi và mức bằng chứng.
- **Không định nghĩa giả thuyết:** diễn tập tạo nhiều tín hiệu nhưng không trả lời câu hỏi cụ thể.
- **Chọn cadence theo lịch cứng:** bỏ qua thay đổi lớn hoặc diễn tập quá thường xuyên khi không cần.
- **Không lưu version/config:** kết quả không thể so sánh giữa các lần chạy.
- **Không liên kết test ID và Run ID:** khó truy nguyên từ lỗi CI đến diễn tập rộng.
- **Tự động retry test flaky vô hạn:** che giấu regression và làm CI khó tin cậy.
- **Không kiểm tra capacity và blast radius:** diễn tập có thể gây tác động ngoài dự kiến.
- **Không lưu giới hạn của test:** người đọc hiểu nhầm một kiểm tra nhỏ đã chứng minh cả hệ thống.
- **Đóng exercise khi fault đã gỡ:** bỏ qua backlog, dữ liệu và chức năng sau phục hồi.

## 15. Checklist hoàn thành

- [ ] Đã phân loại các kiểm tra thành component, integration, system và full-system.
- [ ] Mỗi check có giả thuyết, phạm vi, owner và tiêu chí đạt rõ ràng.
- [ ] Component checks nhanh, xác định, cô lập và có timeout.
- [ ] Fake/mock chỉ được dùng cho mục tiêu phù hợp; dependency thật được kiểm tra khi cần semantics thực.
- [ ] Integration tests kiểm tra protocol, contract, transaction và version compatibility.
- [ ] System scenarios có workload, dữ liệu, telemetry và đối soát đầu-cuối.
- [ ] Full-system exercises có approval, exercise lead, allowlist, guardrail và kill switch.
- [ ] CI/CD chạy đúng tầng tại đúng trigger và có quality gate phù hợp.
- [ ] Có cadence định kỳ và trigger theo thay đổi/sự cố.
- [ ] Có tiêu chí mở rộng từ test nhỏ sang diễn tập lớn.
- [ ] Kết quả các tầng liên kết qua test ID, scenario ID, commit và Run ID.
- [ ] Báo cáo nêu rõ giới hạn bằng chứng và phần chưa được kiểm tra.
- [ ] Sau diễn tập đã xác minh phục hồi, dữ liệu, backlog và SLI/SLO.
- [ ] Remediation có owner, mức ưu tiên và thời hạn theo dõi.

Kiểm tra nhanh theo thành phần giúp phát hiện regression sớm và chỉ ra nguyên nhân gần; diễn tập toàn hệ thống chứng minh các thành phần, dependency và quy trình vận hành phối hợp ra sao khi xảy ra sự cố. Một danh mục reliability testing theo tầng, có quality gate và cadence dựa trên rủi ro, giúp nhóm nhận phản hồi nhanh trong CI mà vẫn kiểm chứng được failover, phục hồi và hành vi end-to-end ở phạm vi cần thiết.
