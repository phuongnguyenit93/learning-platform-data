# Chọn mức tương đồng cần thiết theo mục tiêu phép kiểm thử

## 1. Không phải mọi phép kiểm thử đều cần một môi trường giống production

Một nhóm phát triển dịch vụ thanh toán có ba mục tiêu kiểm thử:

- Kiểm tra công thức tính phí giao dịch với nhiều giá trị biên.
- Kiểm tra API thanh toán ghi giao dịch vào database và xử lý callback.
- Đánh giá khả năng chịu tải của toàn bộ luồng thanh toán khi có nhiều request đồng thời.

Nếu dùng cùng một môi trường staging đầy đủ cho cả ba mục tiêu, nhóm phải khởi động nhiều dịch vụ, chờ dữ liệu, xử lý credential và phụ thuộc mạng ngay cả khi chỉ cần kiểm tra một phép tính thuần. Test tính phí sẽ chậm và khó chẩn đoán hơn. Ngược lại, nếu chỉ dùng unit test với fake dependency để kết luận luồng thanh toán tích hợp hoạt động tốt, nhóm sẽ bỏ qua rủi ro ở transaction, callback, network và cấu hình thật.

Mỗi mục tiêu cần một mức tương đồng môi trường khác nhau. Một unit test thường cần runtime và logic phù hợp nhưng không cần cả hệ thống. Một integration test cần những phụ thuộc thật hoặc tương thích đủ để kiểm tra ranh giới. Một performance test cần quy mô, phân bố dữ liệu, network và tài nguyên đại diện cho tải dự kiến. Một system test cần hành trình và cấu hình đủ gần với cách hệ thống được sử dụng.

**Mức tương đồng môi trường (environment fidelity)** mô tả mức độ môi trường kiểm thử tái hiện những đặc tính của môi trường mục tiêu có ảnh hưởng đến hành vi đang được kiểm tra. Môi trường mục tiêu có thể là production, một nền tảng khách hàng triển khai hoặc một môi trường vận hành cụ thể.

Nguyên tắc quan trọng là: **chọn mức tương đồng theo câu hỏi kiểm thử và rủi ro cần giảm, không theo mong muốn sao chép mọi chi tiết của production.** Môi trường quá đơn giản có thể bỏ sót lỗi ở ranh giới; môi trường quá phức tạp có thể làm tăng chi phí, thời gian và độ khó chẩn đoán mà không bổ sung bằng chứng tương xứng.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Môi trường và cô lập**, tập trung vào cách lựa chọn những đặc tính môi trường cần tương đồng để tạo bằng chứng phù hợp với mục tiêu kiểm thử.

Sau bài học, bạn có thể:

- Giải thích environment fidelity và phân biệt nó với việc sao chép toàn bộ production.
- Xác định những chiều môi trường có ảnh hưởng đến hành vi cần kiểm tra.
- Chọn mức tương đồng phù hợp cho unit, component, integration, system, performance và security testing.
- Quyết định khi nào dùng fake/stub, sandbox, container, staging hoặc môi trường chuyên dụng.
- Đánh giá rủi ro do khác biệt cấu hình, dữ liệu, dependency, network, thời gian và tài nguyên.
- Thiết kế môi trường cô lập, có thể tái tạo và an toàn.
- Phát hiện environment drift và ghi rõ giới hạn của kết quả test.
- Xây dựng ma trận môi trường theo mục tiêu, rủi ro và chi phí.

## 2. Environment fidelity là gì?

Environment fidelity là mức độ môi trường test tái hiện những yếu tố có liên quan của môi trường mục tiêu. Không cần mọi yếu tố đều giống nhau. Cần xác định yếu tố nào có thể làm thay đổi kết quả.

Ví dụ, khi kiểm tra một hàm tính phí:

- Runtime và phiên bản thư viện số học có thể quan trọng.
- Database, gateway thanh toán và network có thể không liên quan.
- Dữ liệu đầu vào và policy version cần đúng.

Khi kiểm tra transaction:

- Loại database, schema, isolation level và transaction behavior có thể rất quan trọng.
- UI browser và độ phân giải màn hình có thể không liên quan.

Khi kiểm tra hiệu năng toàn hệ thống:

- CPU, memory, network, database size, cache, số service replica và phân bố request đều có thể quan trọng.
- Một container đơn lẻ với dữ liệu vài chục bản ghi không thể đại diện cho tải production lớn.

### 2.1. Fidelity phụ thuộc mục tiêu

Hãy bắt đầu bằng câu hỏi:

> Nếu đặc tính môi trường này khác production, hành vi nào trong phép kiểm thử có thể thay đổi?

Nếu không có ảnh hưởng đến mục tiêu, có thể không cần tái hiện đặc tính đó. Nếu có ảnh hưởng lớn, cần giữ tương đồng, mô phỏng có kiểm soát hoặc kiểm tra bổ sung ở môi trường khác.

### 2.2. Fidelity không phải một con số duy nhất

Không nên nói staging có “90% fidelity” nếu không có cách đo và danh sách chiều so sánh. Một môi trường có thể:

- Giống production về runtime và cấu hình.
- Khác production về quy mô database.
- Dùng payment sandbox thay cho provider thật.
- Có network latency thấp hơn.
- Dùng dữ liệu synthetic thay cho dữ liệu thật.

Mức tương đồng nên được mô tả theo từng chiều và theo mục tiêu. Ví dụ: “Môi trường này đủ tương đồng để kiểm tra API contract và transaction, nhưng chưa đại diện cho latency của payment provider hoặc tải production.”

## 3. Các chiều môi trường có thể cần tương đồng

Không phải dự án nào cũng cần tất cả chiều dưới đây. Chọn các chiều có khả năng ảnh hưởng đến kết quả.

| Chiều | Điều cần xem xét | Ví dụ rủi ro nếu khác biệt |
| --- | --- | --- |
| **Application build** | Commit, artifact, feature flag và build version | Test chạy trên build khác với bản dự kiến phát hành |
| **Operating system/runtime** | OS, runtime, framework và phiên bản thư viện | Khác biệt xử lý file, timezone hoặc API runtime |
| **Configuration** | Environment variables, policy, locale, tenant, feature flags | Một nhánh logic được bật ở staging nhưng tắt ở production |
| **Database** | Engine, version, schema, index, collation, isolation và dữ liệu | Query, constraint hoặc transaction hoạt động khác |
| **External dependencies** | Provider, API version, sandbox, stub, service version | Sandbox không mô phỏng đầy đủ hành vi provider thật |
| **Network** | DNS, TLS, proxy, latency, bandwidth, packet loss và firewall | Timeout, retry hoặc lỗi kết nối chỉ xuất hiện khi mạng chậm |
| **Identity/security** | IAM, role, permission, secret scope và certificate | Quyền ở staging rộng hơn production, che lỗi phân quyền |
| **Time** | Clock, timezone, NTP, lịch và ngày hiệu lực | Token/voucher hết hạn hoặc lịch chạy sai thời điểm |
| **Data** | Volume, distribution, relationships, freshness và sensitivity | Query chậm hoặc rule không được kích hoạt |
| **Scale/resources** | CPU, memory, storage, replica, connection pool | Không tái hiện được bottleneck hoặc giới hạn tài nguyên |
| **Observability** | Log, metric, trace, alert và sampling | Không đủ bằng chứng để phát hiện hoặc điều tra failure |
| **Client/device** | Browser, OS client, screen size, device capability | UI hoặc hành vi client khác nhau giữa thiết bị |

### 3.1. Chọn chiều theo failure mode

Ví dụ:

- Nếu kiểm tra lỗi làm tròn tiền, hãy giữ kiểu số, thư viện, currency scale và policy giống mục tiêu.
- Nếu kiểm tra quyền truy cập, hãy giữ IAM policy, role mapping, tenant và ownership model phù hợp.
- Nếu kiểm tra retry, hãy giữ timeout, network behavior và semantics của dependency liên quan.
- Nếu kiểm tra hiệu năng truy vấn, hãy giữ engine/version, index, dữ liệu và phân bố gần với quy mô mục tiêu.
- Nếu kiểm tra hiển thị ngày giờ, hãy giữ locale, timezone, browser và format cấu hình.

Không nên đồng nhất tất cả chiều. Một test có thể cần database thật nhưng dùng email stub; test khác cần browser thật nhưng dùng API sandbox.

## 4. Phân biệt môi trường giống production và môi trường cô lập

**Tương đồng** giúp test đại diện cho điều kiện mục tiêu. **Cô lập (isolation)** giúp kiểm soát tác động giữa các test, người dùng, dữ liệu và hệ thống.

Hai mục tiêu có thể hỗ trợ nhau nhưng đôi khi cần cân bằng:

- Một database dùng chung có schema giống production nhưng test song song có thể sửa dữ liệu của nhau.
- Một database riêng cho từng test run có thể cô lập tốt nhưng dung lượng và cấu hình chưa đại diện production.
- Một sandbox provider an toàn nhưng không mô phỏng đầy đủ rate limit và latency của provider thật.

### 4.1. Hai câu hỏi cần trả lời riêng

1. **Fidelity:** Môi trường có tái hiện được đặc tính cần thiết để kiểm tra hành vi không?
2. **Isolation:** Một test có thể làm thay đổi điều kiện hoặc kết quả của test khác không?

Môi trường tốt cần đủ tương đồng ở các chiều quan trọng và đủ cô lập để kết quả có thể lặp lại. Không nên hy sinh an toàn hoặc độ tin cậy chỉ để làm môi trường giống production hơn.

### 4.2. Các cấp độ cô lập

| Phạm vi | Ví dụ | Lợi ích | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Process/test case | Object, clock và dependency riêng | Test nhanh, ít xung đột | Không chứng minh tương tác giữa process |
| Container/test worker | App và database container riêng | Dễ tái tạo, giới hạn side effect | Tài nguyên có thể khác production |
| Namespace/tenant | Mỗi test run có tenant hoặc schema riêng | Có thể dùng chung hạ tầng | Cấu hình/quota vẫn có thể chia sẻ |
| Environment riêng | Staging hoặc ephemeral environment riêng | Phạm vi tích hợp rộng, giảm xung đột | Chi phí và drift cấu hình |
| Hệ thống sandbox | Provider test hoặc partner sandbox | Không tác động giao dịch thật | Hành vi sandbox có thể khác production |

## 5. Chọn môi trường theo cấp độ kiểm thử

Mỗi cấp độ thường cần những đặc tính khác nhau. Đây là gợi ý, không phải quy tắc bắt buộc cho mọi kiến trúc.

| Cấp độ | Môi trường thường phù hợp | Đặc tính cần tương đồng | Có thể đơn giản hóa |
| --- | --- | --- | --- |
| **Unit** | Process/local test runner | Runtime, logic, precision, policy và input | DB, network, provider ngoài có thể thay thế |
| **Component** | Process/container của component | Cấu hình component, internal modules và contract | Dependency ngoài có thể fake/stub nếu không phải mục tiêu |
| **Integration** | Container hoặc environment có dependency cần kiểm tra | DB engine/schema, API contract, queue, transaction và auth liên quan | UI toàn hệ thống hoặc provider không liên quan có thể stub |
| **System** | Staging hoặc environment tích hợp | Build, config, service wiring, identity và luồng nghiệp vụ | Dữ liệu có thể synthetic; provider dùng sandbox |
| **Acceptance/UAT** | Môi trường đại diện quy trình người dùng | Workflow, role, policy, dữ liệu và client phù hợp | Có thể giới hạn quy mô nếu tải không phải tiêu chí |
| **Performance** | Performance environment chuyên dụng | Topology, tài nguyên, network, dữ liệu, concurrency và dependency behavior | Có thể dùng service virtualization nếu profile được hiệu chỉnh |
| **Security** | Môi trường được cho phép và cô lập | IAM, trust boundary, network controls, secrets và cấu hình liên quan | Dùng test identity và dữ liệu giả; không cần dữ liệu cá nhân thật |

### 5.1. Unit test

Unit test thường không cần môi trường giống production về mọi mặt. Nếu mục tiêu là kiểm tra hàm tính phí, có thể dùng:

- Cùng ngôn ngữ/runtime và thư viện số học quan trọng.
- Input và policy version xác định.
- Fixed clock nếu có logic thời gian.
- Fake hoặc stub cho dependency ngoài.

Không cần khởi động toàn bộ database hay payment gateway nếu chúng không thuộc hành vi đang kiểm tra.

### 5.2. Component test

Component test nên giữ các phần nội bộ cần thiết chạy thật để kiểm tra hành vi và contract của component. Dependency nằm ngoài ranh giới có thể được thay thế có chủ đích. Nếu mục tiêu là kiểm tra cách component kết nối DB hoặc provider, không nên stub chính dependency đó.

### 5.3. Integration test

Integration test cần giữ tương đồng ở những ranh giới được kiểm tra:

- Database engine/version và schema nếu kiểm tra SQL/transaction.
- Message broker semantics nếu kiểm tra delivery, ordering hoặc acknowledgment.
- API version, serialization và authentication nếu kiểm tra contract.
- TLS/certificate hoặc network policy nếu chúng thuộc rủi ro.

Một fake in-memory không thể chứng minh transaction behavior của database thật.

### 5.4. System và acceptance test

System test cần environment có các thành phần tích hợp đủ để kiểm tra hành vi toàn hệ thống. Acceptance test cần dữ liệu, role và workflow phù hợp với tiêu chí người dùng/nghiệp vụ.

Staging có thể phù hợp, nhưng cần kiểm tra khác biệt với production. Nếu staging dùng role rộng hơn, provider sandbox hoặc dữ liệu nhỏ hơn, phải ghi rõ kết luận bị giới hạn ở đâu.

## 6. Chọn môi trường theo loại kiểm thử

Ngoài test level, test type cũng ảnh hưởng mức tương đồng.

### 6.1. Functional testing

Ưu tiên tương đồng ở:

- Build và cấu hình.
- Policy, feature flag và dữ liệu nghiệp vụ.
- Contract của dependency liên quan.
- Role, quyền và trạng thái.

Có thể thay provider ngoài bằng stub nếu mục tiêu chỉ là logic nội bộ. Nếu mục tiêu là contract, phải dùng provider sandbox hoặc môi trường tương thích.

### 6.2. Performance testing

Ưu tiên tương đồng ở:

- CPU, memory, storage và số replica.
- Network topology, latency và bandwidth.
- Database engine, index, data volume và distribution.
- Cache behavior, connection pool và queue.
- Request rate, concurrency, payload size và workload mix.

Một môi trường nhỏ hơn production có thể dùng để so sánh tương đối hoặc kiểm tra regression hiệu năng, nhưng không nên ngoại suy trực tiếp throughput/latency tuyệt đối nếu chưa hiệu chỉnh và xác minh mô hình tải.

### 6.3. Security testing

Ưu tiên tương đồng ở:

- Authentication và authorization policy.
- Role mapping, tenant boundary và secret handling.
- Network segmentation, TLS, certificate và gateway controls.
- Phiên bản runtime, framework và dependency.
- Cấu hình header, CORS, rate limit và session.

Sử dụng test identity và dữ liệu giả. Môi trường kiểm thử bảo mật cần được cho phép, cô lập và giới hạn tác động; không thử payload phá hoại lên hệ thống ngoài phạm vi được phê duyệt.

### 6.4. Reliability/resilience testing

Ưu tiên tương đồng ở:

- Timeout, retry, circuit breaker và failover configuration.
- Queue, database replication và service dependency.
- Health/readiness, restart behavior và recovery path.
- Network delay/loss hoặc dependency failure được mô phỏng.

Không cần gây lỗi trên production để kiểm tra khả năng phục hồi. Có thể dùng fault injection có kiểm soát trong environment chuyên dụng.

### 6.5. Compatibility/usability testing

Ưu tiên tương đồng ở:

- Browser/device/OS và kích thước màn hình.
- Locale, timezone, font và accessibility setting.
- Network profile và thiết bị có giới hạn tài nguyên.
- Role và workflow thực tế của người dùng.

Không phải mọi test backend cần browser thật; cũng không thể dùng một browser desktop để kết luận mọi thiết bị di động tương thích.

## 7. Chọn mức tương đồng theo rủi ro

Không thể quyết định fidelity chỉ bằng tên test level. Hãy đánh giá hậu quả nếu một chiều môi trường khác mục tiêu và khả năng chiều đó làm thay đổi kết quả.

### 7.1. Câu hỏi đánh giá rủi ro

1. Failure nào đang cần phát hiện?
2. Chiều môi trường nào có thể kích hoạt hoặc che giấu failure đó?
3. Khác biệt giữa môi trường test và mục tiêu lớn đến mức nào?
4. Có thể mô phỏng khác biệt đó đáng tin cậy không?
5. Chi phí tạo môi trường tương đồng có hợp lý với mức rủi ro không?
6. Có test khác hoặc monitoring nào bổ sung bằng chứng không?

### 7.2. Ma trận rủi ro và fidelity

| Rủi ro cần kiểm tra | Chiều cần fidelity cao | Chiều có thể thay thế/đơn giản hóa | Bằng chứng bổ sung |
| --- | --- | --- | --- |
| Công thức phí sai | Logic, precision, policy và dữ liệu | Network/provider ngoài | Oracle độc lập, boundary tests |
| SQL/transaction sai | DB engine/version, schema, isolation | UI, email provider | Integration test với DB test thật |
| API contract sai | API version, serialization, auth | Provider không liên quan | Contract tests, schema validation |
| Timeout/retry sai | Network latency, timeout, dependency behavior | Dữ liệu production thật | Fault injection, trace |
| Quyền truy cập sai | IAM, role, tenant và ownership | Dữ liệu cá nhân thật | Negative tests, security review |
| Bottleneck ở quy mô lớn | Topology, data volume, resource và workload | UI pixel-level | Performance test và profiling |
| Hiển thị ngày sai | Timezone, locale, browser/device | Payment gateway | Test matrix theo locale/timezone |

### 7.3. Chấm điểm có cấu trúc nhưng không tạo độ chính xác giả

Đội có thể dùng thang định tính:

- **Cao:** khác biệt môi trường có thể trực tiếp che hoặc tạo failure nghiêm trọng.
- **Trung bình:** khác biệt có thể ảnh hưởng một số trường hợp hoặc có workaround.
- **Thấp:** ít liên quan đến mục tiêu hiện tại.

Không nên tạo một điểm số phức tạp nếu không có dữ liệu hỗ trợ. Điều quan trọng là ghi lý do chọn mức fidelity và rủi ro còn lại.

## 8. Mô hình môi trường thường dùng

### 8.1. Local/developer environment

Phù hợp cho unit test, debug và thử nghiệm nhanh:

- Runtime và công cụ phát triển trên máy cá nhân.
- Fake/stub hoặc container cho dependency cần thiết.
- Dữ liệu nhỏ, dễ reset.

Giới hạn: khác biệt OS, cấu hình, network và tài nguyên giữa máy cá nhân có thể làm kết quả không đồng nhất. Cần chuẩn hóa version, container hoặc toolchain khi phù hợp.

### 8.2. Containerized test environment

Container giúp đóng gói runtime và dependency:

- Dễ tạo lại database, broker hoặc service phụ trợ.
- Có thể khóa version image.
- Hỗ trợ test song song bằng namespace/container riêng.
- Phù hợp CI và integration test.

Container không tự đảm bảo production parity. Kernel, storage, network, orchestration, resource limit và topology vẫn có thể khác.

### 8.3. Ephemeral environment

Ephemeral environment được tạo cho một branch, pull request, test run hoặc thời gian ngắn rồi thu hồi:

- Giảm xung đột giữa test team.
- Dễ cô lập dữ liệu và cấu hình.
- Có thể tái tạo theo infrastructure/configuration as code.

Cần quản lý thời gian sống, quota, secret, cleanup và chi phí. Environment bị bỏ quên có thể tiêu tốn tài nguyên hoặc chứa dữ liệu không còn owner.

### 8.4. Shared test environment

Shared environment phù hợp khi nhiều người cần một môi trường tích hợp chung, nhưng có rủi ro:

- Người khác thay đổi dữ liệu/cấu hình trong lúc test.
- Build bị deploy giữa một test run.
- Test chạy song song gây xung đột.
- Không xác định được ai sở hữu dependency hoặc trạng thái.

Cần lịch deploy, thông báo thay đổi, namespace riêng, data ownership và cách ghi nhận build/environment.

### 8.5. Staging/pre-production

Staging thường được thiết kế gần production hơn, phục vụ system test, UAT và release rehearsal. Cần kiểm tra:

- Có cùng artifact/build không?
- Config và feature flag có khớp không?
- Schema và migration có giống không?
- IAM, network, certificate và routing có khác không?
- Provider là sandbox hay thật?
- Dữ liệu và scale có đại diện không?
- Observability có đủ không?

Tên “staging” không đảm bảo môi trường giống production. Mức fidelity phải được xác minh.

### 8.6. Production

Production là môi trường người dùng thật và dữ liệu thật. Một số phép kiểm tra vận hành có thể quan sát production theo quy trình an toàn, ví dụ health check, synthetic transaction được kiểm soát hoặc canary observation. Điều đó không có nghĩa có thể tùy ý chạy test phá hoại, sửa dữ liệu hoặc tạo giao dịch thật.

Ưu tiên kiểm tra trong môi trường được kiểm soát trước; nếu cần bằng chứng production, phải xác định scope, guardrail, rollback/compensation và owner có thẩm quyền.

## 9. Dependency fidelity: dùng thật hay mô phỏng?

Một trong những quyết định quan trọng là dependency nào chạy thật và dependency nào được thay thế.

### 9.1. Khi nào dùng stub/fake/mock?

Phù hợp khi:

- Mục tiêu là logic nội bộ.
- Dependency ngoài không thuộc phạm vi test.
- Cần kiểm soát lỗi, timeout hoặc response hiếm.
- Test cần nhanh, ổn định và lặp lại.
- Gọi dependency thật có side effect hoặc chi phí không phù hợp.

Giới hạn: fake/stub không chứng minh contract, transaction, auth, latency hoặc behavior thật của dependency.

### 9.2. Khi nào dùng sandbox?

Sandbox phù hợp khi:

- Cần kiểm tra API contract của provider.
- Cần xác minh authentication, request/response và một số workflow.
- Không muốn tạo giao dịch thật.

Nhưng sandbox có thể:

- Không có cùng dữ liệu, rate limit hoặc latency.
- Không mô phỏng đầy đủ lỗi hiếm và tải lớn.
- Có behavior khác production.

Ghi rõ những đặc tính sandbox đã kiểm tra và chưa kiểm tra.

### 9.3. Khi nào cần dependency thật?

Khi mục tiêu phụ thuộc vào semantics thật:

- SQL, transaction và isolation của database.
- Broker delivery, ordering và acknowledgment.
- TLS, certificate hoặc network policy.
- API compatibility giữa service đang được tích hợp.

Có thể dùng container hoặc môi trường test chuyên dụng với phiên bản được khóa.

### 9.4. Service virtualization

Service virtualization mô phỏng một dependency bằng một dịch vụ có hành vi được cấu hình. Nó hữu ích khi provider thật khó truy cập, tốn phí hoặc không tạo được lỗi cần kiểm tra.

Để mô phỏng đáng tin cậy:

- Dựa trên contract đã xác minh.
- Mô phỏng cả response lỗi và timing quan trọng.
- Version hóa scenario và cấu hình.
- Có contract/integration test riêng với dependency thật hoặc sandbox ở nơi phù hợp.
- Ghi rõ giới hạn của kết quả.

## 10. Dữ liệu và môi trường phải được xem xét cùng nhau

Một môi trường giống production nhưng dữ liệu quá nhỏ hoặc thiếu trạng thái hiếm có thể không kích hoạt failure. Một bộ dữ liệu đại diện nhưng schema/config khác production cũng có thể cho kết quả sai.

### 10.1. Các chiều dữ liệu cần cân nhắc

- Số lượng bản ghi và kích thước payload.
- Phân bố trạng thái và loại đối tượng.
- Quan hệ giữa các bản ghi.
- Dữ liệu cũ, mới và migration.
- Tỷ lệ null, duplicate hoặc dữ liệu lỗi.
- Tenant, locale và role distribution.
- Hot key và phân bố truy cập.
- Thời gian hiệu lực và lịch sử sự kiện.

### 10.2. Ví dụ hiệu năng truy vấn

Giả sử production có 20 triệu đơn hàng, nhiều đơn tập trung ở một số tenant và query lọc theo customer, trạng thái và thời gian.

Test với 500 bản ghi phân bố đều có thể chứng minh query trả đúng kết quả trên dữ liệu nhỏ. Nó không chứng minh:

- Index phù hợp với cardinality production.
- Query planner chọn execution plan tương tự.
- Hot tenant không gây contention.
- Pagination và sort vẫn hiệu quả ở quy mô lớn.

Để đánh giá hiệu năng, cần dữ liệu synthetic có phân bố gần với đặc điểm quan trọng, schema/index phù hợp và workload được xác định.

### 10.3. Không cần dữ liệu production thật để có tính đại diện

Có thể dùng synthetic data để tái tạo:

- Tỷ lệ trạng thái.
- Kích thước và quan hệ bản ghi.
- Phân bố tenant.
- Dữ liệu biên và lỗi.
- Hot key và workload skew.

Điều cần giữ là đặc tính ảnh hưởng hành vi, không phải danh tính thật của người dùng.

## 11. Configuration parity và quản lý drift

Khác biệt cấu hình là nguyên nhân phổ biến khiến test PASS ở một môi trường nhưng FAIL ở môi trường khác.

### 11.1. Các cấu hình cần kiểm tra

- Environment variables và default values.
- Feature flags.
- Timeout, retry, circuit breaker.
- Database connection pool và isolation.
- Cache TTL và eviction policy.
- Locale/timezone.
- Auth issuer, audience, scopes và role mapping.
- API endpoint, provider version và certificate.
- Resource limit và autoscaling threshold.

### 11.2. Configuration as code

Quản lý cấu hình bằng mã hoặc manifest có version giúp:

- Review thay đổi.
- Tái tạo môi trường.
- So sánh staging với production.
- Tránh drift do chỉnh tay.
- Liên kết cấu hình với build và test run.

Secret không nên được commit vào repository. Dùng secret manager hoặc cơ chế cấp credential theo môi trường và nguyên tắc quyền tối thiểu.

### 11.3. Environment drift

**Environment drift** là tình trạng môi trường lệch khỏi cấu hình hoặc baseline đã định nghĩa. Ví dụ:

- Staging chạy database version mới hơn nhưng không ai ghi nhận.
- Feature flag được bật thủ công.
- Certificate sắp hết hạn.
- Một service chưa được deploy cùng phiên bản.
- Seed data cũ không còn phù hợp policy.

Khi test fail hoặc kết quả khác nhau giữa môi trường, hãy so sánh build, config, schema, dependency và data version trước khi kết luận nguyên nhân.

## 12. Môi trường thời gian, network và tài nguyên

### 12.1. Clock và timezone

Các test về expiration, schedule, retry và SLA cần xác định:

- Nguồn clock.
- Timezone.
- Độ chính xác timestamp.
- Clock skew giữa các service.
- Cách inject/freeze time.
- Quy tắc daylight saving nếu có.

Một test dùng local timezone khác production có thể tạo kết quả không đúng ở thời điểm chuyển ngày.

### 12.2. Network fidelity

Nếu kiểm tra timeout/retry hoặc latency, cần xem:

- DNS resolution.
- TLS handshake và certificate.
- Proxy/gateway.
- Round-trip latency.
- Bandwidth và packet loss.
- Connection reuse và keep-alive.
- Firewall và routing.

Một service gọi dependency qua localhost có thể không thể hiện lỗi DNS, TLS hoặc network hop trong production.

### 12.3. Resource fidelity

CPU, memory, storage IOPS, connection pool, replica count và autoscaling có thể làm thay đổi kết quả. Nếu môi trường test có tài nguyên lớn hơn nhiều, bottleneck production có thể bị che. Nếu nhỏ hơn nhiều, test có thể báo lỗi không đại diện.

Hãy ghi resource limit và topology của test run. Khi cần dự báo capacity, hiệu chỉnh môi trường và workload thay vì chỉ so sánh số request.

## 13. An toàn, bảo mật và quyền truy cập môi trường

Môi trường càng gần production càng cần kiểm soát quyền và dữ liệu.

### 13.1. Dùng nguyên tắc quyền tối thiểu

- Tài khoản test chỉ có quyền cần cho mục tiêu.
- Secret riêng theo môi trường, có thời hạn và rotation.
- Không chia sẻ credential production cho test runner.
- Hạn chế quyền truy cập database và log.
- Audit thao tác có thể gây side effect.

### 13.2. Dữ liệu nhạy cảm

Ưu tiên synthetic data hoặc dữ liệu đã được xử lý theo policy. Masking không tự động loại bỏ nguy cơ tái nhận diện. Kiểm soát quyền truy cập, retention và export.

### 13.3. Side effect bên ngoài

Khi test gọi email, SMS, payment, shipping hoặc partner API:

- Dùng sandbox hoặc sink test nếu có.
- Chặn gửi ra người nhận thật.
- Dùng tài khoản/giao dịch test có thể nhận diện.
- Có cơ chế cleanup/compensation.
- Đặt quota và giới hạn số lần gọi.

Không tạo giao dịch thật hoặc gửi thông báo thật chỉ để tăng mức tương đồng nếu không có phê duyệt và guardrail.

## 14. Ma trận chọn môi trường theo mục tiêu

Ví dụ sau minh họa cách chọn mức tương đồng cho một hệ thống checkout. Các lựa chọn phải được điều chỉnh theo kiến trúc thực tế.

| Mục tiêu | Môi trường | Thành phần chạy thật | Thành phần có thể mô phỏng | Điều cần ghi rõ |
| --- | --- | --- | --- | --- |
| Công thức giảm giá | Local/unit | Pricing function | Không cần dependency ngoài | Runtime, policy, precision |
| Pricing component | Container | Các module pricing nội bộ | Customer/promotion provider | Component boundary và contract |
| API + database | Integration container | API, DB engine, repository | Payment provider | DB version, schema, transaction |
| Checkout workflow | Staging | UI, gateway, service và DB liên quan | Payment sandbox, email sink | Build, config, data và feature flag |
| UAT | UAT environment | Workflow và role đại diện | Partner sandbox | Acceptance criteria và dữ liệu |
| Load checkout | Performance environment | Topology, DB và service cần đo | Provider theo profile latency | Workload, scale, resource, distribution |
| Authorization review | Security test environment | IAM, gateway, API và policy | Dữ liệu người dùng synthetic | Role matrix, tenant boundary, scope |

### 14.1. Ví dụ quyết định theo mục tiêu

Nếu chỉ cần kiểm tra discount cap 30.000 VND, unit test với oracle độc lập có thể đủ cho logic. Nếu cần xác minh API trả breakdown đúng, component/API test phù hợp. Nếu cần kiểm tra transaction ghi order và voucher usage cùng lúc, cần database thật trong integration test. Nếu cần biết toàn bộ checkout có hoạt động qua các service, dùng system test. Nếu cần đo latency ở tải dự kiến, cần performance environment và workload đại diện.

Không nên dùng kết quả của một hàng trong bảng để kết luận cho mục tiêu của hàng khác.

## 15. Đánh giá giới hạn và tính đại diện của kết quả

Mọi báo cáo test nên nói rõ môi trường đã đại diện được điều gì và chưa đại diện được điều gì.

### 15.1. Ví dụ kết luận có giới hạn

Kết luận tốt:

> Integration test PASS trên PostgreSQL phiên bản được khóa, schema migration hiện tại và dữ liệu test cô lập. Test xác minh query, unique constraint và transaction trong các tình huống đã nêu. Môi trường chưa kiểm tra tải production, replication lag hoặc network latency tới dịch vụ bên ngoài.

Kết luận quá rộng:

> Database hoạt động tốt trên production.

Kết luận tốt:

> API contract test PASS với payment sandbox version X; request, response và lỗi xác thực đã được kiểm tra. Chưa có bằng chứng về latency, rate limit hoặc behavior khi provider production mất kết nối.

### 15.2. Environment assumptions

Ghi rõ giả định:

- Dependency stub trả response theo scenario đã cấu hình.
- Clock được cố định ở UTC.
- Feature flag đã bật theo test profile.
- Database không có workload khác.
- Dữ liệu synthetic phản ánh phân bố cần thiết.

Nếu giả định không đúng, kết quả có thể không còn áp dụng.

### 15.3. Bằng chứng bổ sung

Khi không thể đạt fidelity đầy đủ, có thể kết hợp:

- Unit/component tests để kiểm tra logic.
- Contract tests để kiểm tra giao diện dependency.
- Integration tests với service/DB thật.
- System tests trên staging.
- Performance tests trên môi trường chuyên dụng.
- Production observability và canary metrics theo quy trình an toàn.

Không một lớp test đơn lẻ chứng minh mọi đặc tính của production.

## 16. Quy trình lựa chọn và chuẩn bị môi trường

1. **Xác định mục tiêu:** viết rõ hành vi/rủi ro cần kiểm tra.
2. **Chọn test level/type:** unit, component, integration, system, acceptance, performance, security...
3. **Xác định failure mode:** điều gì có thể sai và yếu tố nào ảnh hưởng?
4. **Chọn chiều fidelity:** runtime, config, data, DB, network, identity, time, scale, client...
5. **Chọn dependency mode:** thật, sandbox, stub, fake hoặc service virtualization.
6. **Chọn môi trường:** local, container, ephemeral, shared, staging hoặc chuyên dụng.
7. **Thiết lập isolation:** namespace, database, tenant, credential và cleanup.
8. **Kiểm tra parity/drift:** build, config, schema, dependency và resource.
9. **Chuẩn bị dữ liệu và oracle:** version, trạng thái, phân bố và expected.
10. **Chạy test và lưu evidence:** environment ID, build, config, test ID và trace.
11. **Ghi giới hạn:** khác biệt còn lại và ảnh hưởng đến kết luận.
12. **Thu hồi môi trường:** cleanup dữ liệu, secret và tài nguyên khi hết vòng đời.

### 16.1. Mẫu mô tả môi trường cho một test run

~~~text
Test run ID:
Test objective / risk:
Test level / type:

Target environment:
  - Môi trường cần đại diện:
  - Quyết định cần hỗ trợ:

Test environment:
  - Environment ID / URL:
  - Build / commit:
  - Runtime / OS:
  - Database / schema:
  - Service versions:

Fidelity dimensions:
  - Configuration / feature flags:
  - Network / TLS / latency:
  - Identity / permissions:
  - Time / timezone:
  - Data volume / distribution:
  - Resource limits / topology:
  - Client / browser / device:

Dependencies:
  - Real / sandbox / stub / fake:
  - Version / scenario:

Isolation:
  - Namespace / tenant / database:
  - Data owner / cleanup:

Assumptions and known differences:
Evidence:
Result:
Limitations:
~~~

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Dùng staging cho mọi loại test | Test nhỏ chậm và khó chẩn đoán | Chọn môi trường theo mục tiêu |
| Dùng local/fake để kết luận tích hợp đúng | Bỏ sót contract, transaction và network | Thêm integration test ở ranh giới quan trọng |
| Nghĩ staging luôn giống production | Bỏ qua drift và cấu hình khác | So sánh từng chiều fidelity |
| Sao chép dữ liệu production tùy tiện | Rủi ro riêng tư và bảo mật | Dùng synthetic/masked data có kiểm soát |
| Chỉ giống runtime nhưng khác config | Nhánh hành vi khác nhau | Version hóa và so sánh cấu hình |
| Dùng sandbox để kết luận provider production chịu tải | Sandbox không đại diện latency/rate limit/tải | Ghi giới hạn và bổ sung bằng chứng phù hợp |
| Dùng DB nhỏ để kết luận performance production | Không phản ánh query plan và phân bố | Tạo dữ liệu đại diện và workload phù hợp |
| Dùng shared environment không có owner | Test bị ảnh hưởng lẫn nhau | Namespace, lịch deploy và ownership |
| Không ghi build/environment | Không thể tái hiện hoặc so sánh | Gắn environment ID, artifact và config version |
| Coi fidelity là phần trăm chung | Tạo độ chính xác giả | Mô tả từng chiều và giới hạn |
| Tạo production-like environment không có cleanup | Rò rỉ dữ liệu, secret và chi phí | Có lifecycle, owner và teardown |

## 18. Bài tập thực hành

### Bài 1 — Chọn môi trường cho unit test

Bạn cần kiểm tra hàm tính phí vận chuyển theo hạng thành viên và ngưỡng tiền. Hàm không truy cập database hoặc network.

**Câu hỏi:** Những chiều môi trường nào cần tương đồng? Có cần staging không?

**Gợi ý:** Giữ runtime/thư viện số học, policy version, input và clock nếu có logic thời gian. Không cần staging hoặc database thật nếu chúng không thuộc mục tiêu.

### Bài 2 — Chọn môi trường cho transaction

API tạo đơn phải lưu order và payment record trong một transaction. Test hiện dùng fake repository.

**Câu hỏi:** Fake có đủ không? Cần giữ những đặc tính nào?

**Gợi ý:** Fake phù hợp cho logic component nhưng không chứng minh transaction thật. Dùng DB test đúng engine/version, schema, constraint và isolation level để kiểm tra ranh giới persistence.

### Bài 3 — Đánh giá staging parity

Staging có cùng application build nhưng database nhỏ hơn 1.000 lần, payment dùng sandbox và IAM cho phép role rộng hơn production.

Hãy nêu ba mục tiêu test vẫn có thể thực hiện và ba kết luận chưa thể rút ra.

**Gợi ý:** Có thể kiểm tra một số functional workflow, API contract sandbox và component integration. Chưa thể kết luận hiệu năng DB production, behavior payment production và authorization parity nếu role/config khác.

### Bài 4 — Chọn dependency mode

Bạn cần kiểm tra:

1. Công thức retry nội bộ.
2. Request/response contract của shipping provider.
3. Timeout khi network chậm.
4. Giao dịch thanh toán thật.

Hãy chọn real, sandbox, stub/fake hoặc mô phỏng phù hợp và nêu giới hạn.

**Gợi ý:** (1) unit với fake clock/dependency; (2) provider sandbox/contract test; (3) service virtualization hoặc network fault injection trong môi trường kiểm soát; (4) ưu tiên sandbox, chỉ thực hiện giao dịch thật khi có quy trình và guardrail được phê duyệt.

### Bài 5 — Phát hiện environment drift

Test từng PASS nhưng sau một tuần staging bắt đầu FAIL. Build không đổi; database version, feature flag và certificate đã được chỉnh.

Hãy lập thứ tự kiểm tra và thông tin cần lưu.

**Gợi ý:** So sánh DB version/schema, flag, certificate, service version, config, secret, timestamp và dependency health; ghi environment snapshot và test run ID. Không kết luận defect code chỉ từ build giống nhau.

### Bài 6 — Viết ma trận fidelity

Chọn một tính năng trong sản phẩm bạn biết. Lập bảng gồm:

- Mục tiêu và rủi ro.
- Test level/type.
- Các chiều môi trường cần tương đồng.
- Dependency chạy thật hay mô phỏng.
- Mức cô lập.
- Khác biệt còn lại và bằng chứng bổ sung.

**Gợi ý:** Không chọn “giống production hoàn toàn” làm câu trả lời mặc định. Mỗi chiều cần có lý do gắn với failure mode.

## 19. Checklist lựa chọn mức tương đồng môi trường

- [ ] Mục tiêu và rủi ro kiểm thử được nêu rõ.
- [ ] Test level/type được xác định.
- [ ] Các chiều fidelity liên quan đã được chọn có lý do.
- [ ] Build, runtime, config và feature flags được ghi nhận.
- [ ] Database/schema/dependency phù hợp với mục tiêu.
- [ ] Network, identity, time, data và resource được xem xét khi cần.
- [ ] Real/sandbox/stub/fake được chọn theo bằng chứng cần thu thập.
- [ ] Môi trường có isolation, owner và cleanup.
- [ ] Dữ liệu an toàn, đủ đại diện và có thể tái tạo.
- [ ] Environment drift được kiểm tra hoặc ghi nhận.
- [ ] Assumptions và known differences được báo cáo.
- [ ] Kết luận không vượt quá mức fidelity đã đạt.

## 20. Ghi nhớ

**Mức tương đồng môi trường cần thiết phụ thuộc vào mục tiêu và rủi ro của phép kiểm thử.** Unit test thường cần runtime, logic và dữ liệu phù hợp; integration test cần các dependency/contract thật ở ranh giới đang kiểm tra; system test cần các thành phần tích hợp và workflow đại diện; performance/security test cần những đặc tính tài nguyên, network và kiểm soát tương ứng.

Hãy chọn fidelity theo từng chiều, cân bằng với isolation, chi phí và khả năng tái tạo. Ghi rõ build, cấu hình, dữ liệu, dependency mode và những khác biệt còn lại. Một test PASS chỉ cung cấp bằng chứng trong môi trường và điều kiện đã ghi nhận. **Môi trường được chọn tốt là môi trường đủ tương đồng để trả lời đúng câu hỏi kiểm thử, đủ cô lập để kết quả đáng tin và đủ minh bạch để người đọc hiểu giới hạn của kết luận.**
