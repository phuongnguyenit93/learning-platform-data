# Đo tác động vận hành của nhiều lớp

## 1. Vì sao cần đo tác động vận hành của phòng vệ chiều sâu?

**Defense in depth (phòng vệ chiều sâu)** kết hợp nhiều lớp ngăn chặn, hạn chế tác động, phát hiện, ứng phó và phục hồi để bảo vệ hệ thống. Một API có thể đồng thời sử dụng TLS, API Gateway, kiểm soát danh tính, phân quyền tài nguyên, lọc yêu cầu, giới hạn tốc độ, quyền tối thiểu ở database và audit log. Các lớp này giảm rủi ro bảo mật, nhưng cũng có thể làm thay đổi **độ trễ, thông lượng, tính sẵn sàng, mức tiêu thụ tài nguyên, tỷ lệ từ chối nhầm, công việc trực vận hành và chi phí**.

Ví dụ, kiểm tra quyền ở mỗi yêu cầu là cần thiết để chặn truy cập trái phép. Tuy nhiên, nếu mỗi lần kiểm tra đều gọi đồng bộ sang một dịch vụ chính sách đặt ở khu vực mạng xa, thời gian phản hồi và số điểm phụ thuộc sẽ tăng. Nếu dịch vụ chính sách không sẵn sàng, cơ chế *fail securely* phải từ chối thao tác nhạy cảm thay vì tự động cho phép; hệ thống vì thế cần được thiết kế cả khả năng chịu lỗi và cách truyền đạt sự cố đến người dùng.

**Đo tác động vận hành của nhiều lớp** là quá trình kiểm tra bằng số liệu rằng các kiểm soát đang:

1. **Bảo vệ đúng rủi ro** đã xác định: ngăn hành vi trái quyền, thu hẹp phạm vi tác động và hỗ trợ phát hiện/khôi phục.
2. **Duy trì chức năng hợp lệ**: người dùng và dịch vụ có quyền vẫn thực hiện được công việc cần thiết.
3. **Đáp ứng mục tiêu vận hành**: thời gian đáp ứng, thông lượng, tính sẵn sàng, khôi phục và khả năng vận hành nằm trong mức được chấp nhận.
4. **Không gây chi phí hoặc phụ thuộc mất kiểm soát**: mỗi lớp có owner, telemetry, phương án nâng cấp và quy trình xử lý lỗi.

Mục đích là **tối ưu cách triển khai biện pháp bảo vệ trong giới hạn rủi ro cho phép**. Một hệ thống nhanh hơn do bỏ phân quyền tài nguyên không được xem là cải thiện vận hành thành công. Khi một biện pháp bắt buộc gây quá tải, cần thay đổi thiết kế hoặc cách thực thi để vừa giữ điều kiện an toàn vừa đáp ứng dịch vụ.

## 2. Phạm vi đo: toàn bộ hành trình yêu cầu và vòng đời vận hành

Không chỉ đo một thư viện hoặc một API riêng lẻ. Nhiều lớp nằm **trên đường xử lý đồng bộ**, nhưng một số lớp hoạt động bất đồng bộ hoặc chỉ xuất hiện khi có lỗi và sự cố.

```mermaid
flowchart LR
    U["Client"]
    G["Gateway / TLS / WAF"]
    A["Authentication"]
    P["Authorization"]
    S["Service logic"]
    D[("Database / KMS")]
    Q[("Audit queue")]
    M["Monitoring / SOC"]
    B[("Backup / recovery")]

    U --> G --> A --> P --> S --> D
    P -.-> Q
    S -.-> Q
    Q --> M
    D -.-> B
```

Trên sơ đồ, đường liền thể hiện luồng có thể nằm trong **critical path** của một request; đường nét đứt minh họa tác vụ phụ trợ có thể bất đồng bộ. Sơ đồ chỉ là ví dụ: kiến trúc thật có thể xác thực ở Gateway, kiểm tra quyền trong service, dùng KMS khi khởi tạo hoặc truy cập từng bản ghi. Muốn đo đúng, phải vẽ **đường đi thực tế** và xác định thao tác nào bắt buộc hoàn tất trước khi trả phản hồi.

| Phạm vi | Cần đo gì? | Vì sao quan trọng? |
| --- | --- | --- |
| **Từ client đến kết quả** | End-to-end latency, tỷ lệ thành công, lỗi theo loại, thời gian tải trang hoặc hoàn tất nghiệp vụ | Phản ánh trải nghiệm mà người dùng thực sự nhận. |
| **Tại từng kiểm soát** | Thời gian xử lý, số lần gọi, cache hit, lỗi/timeout, quyết định allow/deny/challenge | Tìm lớp gây quá tải hoặc quyết định sai. |
| **Tài nguyên hạ tầng** | CPU, RAM, network, kết nối, queue, số lần gọi KMS, dung lượng log | Phát hiện chi phí và giới hạn năng lực. |
| **Đường bất đồng bộ** | Độ trễ hàng đợi, số event mất/lặp, tuổi event, dung lượng backlog | Audit hoặc xử lý nền có thể trở nên chậm dù API trả nhanh. |
| **Khi có sự cố** | MTTD, thời gian cô lập/thu hồi, MTTR, RTO/RPO thực tế | Một lớp an ninh chỉ có ý nghĩa nếu có thể vận hành khi bị tấn công. |
| **Con người và quy trình** | Số cảnh báo, tỷ lệ cảnh báo hữu ích, thời gian triage, ngoại lệ, ticket hỗ trợ | Phòng vệ có thể tạo thêm công việc và lỗi thao tác. |

### 2.1. Đặt ranh giới tin cậy để không bỏ sót chi phí

Một yêu cầu có thể đi qua ranh giới Internet → Gateway, Gateway → backend, backend → IAM/KMS, backend → database, rồi phát event đến queue và monitoring. Mỗi ranh giới có kiểm soát riêng: xác thực peer, phân quyền, mã hóa, kiểm tra đầu vào hoặc quyền dịch vụ.

Các phép đo cần chỉ ra **điểm nào đưa thêm network hop**, chỗ nào có kiểm tra lặp, vị trí xảy ra retry và nơi một sự cố phụ thuộc có thể lan thành lỗi cho hàng loạt request. Khi một service dùng chung cho nhiều ứng dụng, cần đo cả tác động **lên downstream và khách hàng khác**, không chỉ ứng dụng đang thử nghiệm.

## 3. Đặt mục tiêu bảo mật và mục tiêu dịch vụ trước khi đo

Một kết quả “tăng thêm 40 ms” chỉ có ý nghĩa nếu biết **40 ms đối với đường nghiệp vụ nào, dưới tải bao nhiêu, và đổi lấy hiệu quả bảo vệ nào**.

Bắt đầu bằng các thông tin tối thiểu:

- **Tài sản và kịch bản rủi ro:** chẳng hạn người dùng tìm cách xem điểm của tenant khác; worker dùng token bị lộ để đọc dữ liệu ngoài phạm vi.
- **Security objective:** điều kiện an toàn phải giữ, ví dụ mọi thao tác đọc điểm được kiểm tra quyền trên đối tượng và tenant; khi kiểm tra quyền lỗi phải từ chối.
- **Service-level indicator (SLI):** chỉ số có thể đo như tỷ lệ request hợp lệ thành công, p95/p99 latency, số lỗi theo loại, thời gian phát hiện.
- **Service-level objective (SLO):** ngưỡng dịch vụ tự đặt, ví dụ 95% request hợp lệ hoàn thành trong thời gian cho phép. Các số trong bài đều là ví dụ, không phải tiêu chuẩn chung.
- **Tải và bối cảnh:** giờ cao điểm, loại request, tỷ lệ cache hit, kích thước dữ liệu, vùng mạng, tài nguyên máy và tỉ lệ client/mobile.
- **Điều kiện không được đánh đổi:** phân quyền tài nguyên, kiểm chứng peer, chính sách quản lý khóa và yêu cầu ghi nhận thao tác nhạy cảm phải được bảo vệ theo quyết định rủi ro đã phê duyệt.

Nên đặt **hai nhóm tiêu chí độc lập**: (1) biện pháp bảo vệ có thực sự đáp ứng security objective không; (2) chức năng hợp lệ có đáp ứng tiêu chí vận hành không. Một bản triển khai chỉ được chấp nhận khi xử lý được cả hai hoặc có quyết định rủi ro được phê duyệt theo quy trình của tổ chức.

## 4. Hệ thống chỉ số cần theo dõi

### 4.1. Độ trễ: quan sát p50, p95, p99 và thời gian hoàn tất nghiệp vụ

**Latency** là thời gian từ khi một yêu cầu bắt đầu cho đến kết quả được quan sát ở điểm đo. Cần ghi rõ đo tại client, load balancer hay backend vì các mức này không tương đương.

- **p50:** một nửa số request có thời gian không vượt mức này; phản ánh trải nghiệm phổ biến.
- **p95:** 95% số request có thời gian không vượt mức này; làm rõ nhóm request chậm hơn.
- **p99:** 99% số request có thời gian không vượt mức này; giúp quan sát *tail latency* do timeout, queue, phụ thuộc hoặc contention.
- **Timeout và deadline:** phần vượt quá hạn xử lý có thể trở thành lỗi, dù thời gian trung bình không thay đổi đáng kể.

Ví dụ đo cùng workload: p95 trước khi thêm lớp kiểm soát là **180 ms**, sau là **225 ms**. Chênh lệch là **45 ms**, tương đương **25% so với baseline**. Cần đo tiếp p99, tỷ lệ lỗi, CPU và số truy vấn phụ thuộc để xác định nguyên nhân, thay vì kết luận một lớp là “chậm 45 ms” từ một lần chạy.

**Không cộng trực tiếp các p95 của từng thành phần để suy ra p95 end-to-end.** Các phân vị đo trên những phân phối request khác nhau; thời gian thành phần có thể tương quan, thực thi song song hoặc chỉ được gọi trong một số trường hợp. Muốn có p95 toàn hành trình phải đo trực tiếp chuỗi request, đồng thời dùng tracing để giải thích.

### 4.2. Thông lượng và tài nguyên

**Throughput** có thể đo bằng request/giây được xử lý thành công, transaction/giây hoặc event/giây; phải ghi rõ đơn vị và loại workload. Với cùng phần cứng, việc thêm TLS handshake, kiểm tra JWT, chính sách phức tạp, mã hóa/giải mã hoặc ghi audit có thể dùng thêm CPU, RAM, network và kết nối đến dịch vụ phụ thuộc.

Các metric liên quan gồm:

| Metric | Ý nghĩa | Gợi ý phân tích |
| --- | --- | --- |
| **Request/second thành công** | Năng lực xử lý với chất lượng dịch vụ được giữ | So sánh ở cùng tải và tỷ lệ lỗi, không coi request bị chặn là xử lý nghiệp vụ thành công. |
| **CPU time/request** | Chi phí tính toán trên mỗi yêu cầu | Theo dõi chi phí TLS, kiểm tra chữ ký, mã hóa và đánh giá policy. |
| **Memory/connection usage** | Rủi ro hết tài nguyên, chờ kết nối | Kiểm tra connection pool, TLS session reuse, cache chính sách và leak. |
| **Queue depth/age** | Xử lý bất đồng bộ có bắt kịp tải không | Tăng dài hạn có thể báo thiếu worker hoặc lỗi downstream. |
| **KMS/IdP/policy calls** | Số lượng phụ thuộc và chi phí gọi | Tìm request lặp, cache phù hợp, giới hạn và timeout. |
| **Log/event volume** | Chi phí lưu, truyền, phân tích và thời gian xử lý sự kiện | Tránh log dữ liệu nhạy cảm và cardinality nhãn quá lớn. |

**Đừng đánh đổi tính đúng của quyết định bảo mật để giảm số lần kiểm tra.** Nếu muốn cache kết quả phân quyền, phải xem xét thay đổi role, thu hồi quyền, tenant, tài nguyên, thời hạn hiệu lực và hậu quả của cache cũ. Thời gian cache phù hợp cần dựa vào mô hình đe dọa.

### 4.3. Tính sẵn sàng, lỗi và phụ thuộc mới

Một lớp bảo vệ được gọi đồng bộ có thể thêm điểm lỗi mới: identity provider, policy service, key service, chứng chỉ, mạng hoặc database policy engine. Khi phụ thuộc lỗi, hệ thống cần **fail securely**, đồng thời giảm tác động vận hành bằng timeout, dự phòng, giới hạn retry và trải nghiệm lỗi rõ ràng.

Đo:

- **Availability của hành trình nghiệp vụ hợp lệ**, không chỉ process đang chạy.
- Tỷ lệ **5xx, 4xx do policy, timeout, connection failure, TLS handshake failure**, phân biệt lỗi bảo vệ đúng với lỗi làm hỏng request hợp lệ.
- Phụ thuộc bị lỗi, thời gian hồi phục, tỷ lệ retry, circuit breaker mở và khả năng lan lỗi.
- Tính sẵn sàng của thao tác đặc quyền, thao tác bình thường và các chức năng công khai có thể tách nhau khi hợp lý.

Với mô hình đơn giản ba phụ thuộc nối tiếp có availability **99,95%** mỗi phụ thuộc, độc lập và đều là bắt buộc, availability đường đi xấp xỉ:

```text
A_end_to_end = 0.9995 × 0.9995 × 0.9995
             ≈ 0.99850075 = 99.850075%
```

Đây là **ví dụ toán học để hiểu rủi ro phụ thuộc**, không phải công thức dự báo chính xác một hệ thống thực. Các phụ thuộc thường có nguyên nhân lỗi chung, cơ chế cache, dự phòng, failover và chế độ suy giảm nên không thể mặc định độc lập. Availability end-to-end phải lấy từ phép đo thực tế dưới các kịch bản tương ứng.

### 4.4. Tác động đến người dùng và quyết định bảo mật

Một WAF, rule chống bot, MFA hoặc hệ thống phát hiện gian lận có thể chặn tấn công nhưng cũng làm chậm hoặc từ chối nhầm người dùng hợp lệ. Vì vậy cần đo **false positive**, **false negative**, độ chính xác và tỷ lệ hoàn tất tác vụ.

| Khái niệm | Trong thử nghiệm đã gắn nhãn | Hệ quả cần đo |
| --- | --- | --- |
| **True positive (TP)** | Yêu cầu nguy hiểm được chặn/phát hiện đúng | Lớp kiểm soát đáp ứng kịch bản đe dọa. |
| **False positive (FP)** | Yêu cầu hợp lệ bị chặn/đánh dấu sai | Người dùng gặp lỗi, tăng hỗ trợ và tỷ lệ bỏ dở. |
| **False negative (FN)** | Yêu cầu nguy hiểm không bị chặn/phát hiện | Rủi ro bảo mật còn lại. |
| **True negative (TN)** | Yêu cầu hợp lệ được chấp nhận đúng | Chức năng bình thường vẫn hoạt động. |

Với dữ liệu kiểm thử có nhãn đủ tin cậy:

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
False-positive rate = FP / (FP + TN)
```

Không thể tính chính xác tỷ lệ *false negative* ngoài thực tế chỉ từ số request bị chặn trong log: các vụ tấn công chưa bị phát hiện thường **không có nhãn đúng**. Hãy kết hợp bộ ca kiểm thử tấn công, diễn tập có kiểm soát, phản hồi điều tra và đánh giá rủi ro. Ngay cả bộ kiểm thử có tỷ lệ phát hiện cao cũng không bảo đảm chặn mọi phương thức mới.

### 4.5. Tải vận hành của con người và chi phí

Một lớp phát hiện không chỉ tiêu thụ CPU mà còn tạo cảnh báo. Nên đo **số cảnh báo/ngày, tỷ lệ actionable, thời gian triage trung vị/p95, số lần escalation, thời gian xoay vòng khóa, số ngoại lệ và số ticket người dùng**.

Ví dụ một hệ thống phát **240 cảnh báo/ngày**, nhưng chỉ **12 cảnh báo cần hành động** sau khi triage. Tỷ lệ cảnh báo hữu ích được quan sát là **5%**. Đây không tự động là precision của mô hình phát hiện nếu cách gắn nhãn chưa được chuẩn hóa, nhưng là tín hiệu đội trực vận hành đang tốn nguồn lực vào cảnh báo nhiễu.

Đo chi phí **theo đơn vị nghiệp vụ** như đồng/request thành công, CPU-giây/1.000 request, GB log/ngày, số giờ trực/tuần, chi phí KMS call hoặc chi phí diễn tập. Số tiền phụ thuộc giá dịch vụ và tải thực tế, không nên dùng giá trị đo tại một môi trường giả lập làm dự báo ngân sách mà không ghi giả định.

## 5. Thiết kế phép đo tin cậy

### Bước 1. Chọn hành trình đại diện và lập baseline

Chọn tối thiểu một luồng đọc, một luồng thay đổi dữ liệu, một thao tác đặc quyền và một luồng bất đồng bộ nếu ứng dụng có. Xác định **baseline** trước thay đổi, cấu hình hiện tại, tải, tỷ lệ cache hit, số worker, môi trường, version và các phụ thuộc. Nếu baseline đã có lỗ hổng nghiêm trọng, phải ghi nhận rõ; baseline chỉ dùng **so sánh tác động vận hành**, không được xem là thiết kế an toàn để quay về.

### Bước 2. Cố định điều kiện thí nghiệm

Giữ các yếu tố quan trọng tương đương: kích thước dữ liệu, mẫu request, tỷ lệ read/write, phân bố tenant, vùng kết nối, CPU/memory, số replica, cache state và lượng traffic. Đo cả giờ thấp điểm lẫn mức tải dự kiến cao điểm; chạy đủ lần để nhận biết biến động tự nhiên.

Tập dữ liệu thử cần đại diện nhưng tránh dùng dữ liệu cá nhân thật khi không cần. Test bảo mật dùng actor/tenant được tạo cho môi trường thử, có kịch bản hợp lệ và trái quyền.

### Bước 3. Đo từ đầu đến cuối và tại từng lớp

Dùng **distributed tracing** để phân chia thời gian trên đường xử lý; dùng histogram để quan sát phân bố latency; metric về workload cho CPU, RAM, rate, queue; và audit an toàn để đo quyết định phân quyền. Tránh chỉ dựa vào thời gian của một middleware khi điều người dùng quan sát là tổng thời gian hoàn thành.

Ví dụ mô hình một span:

```text
request: GET /courses/{course_id}
  ├─ gateway_and_tls             8 ms
  ├─ token_verification          3 ms
  ├─ authorization_policy       14 ms
  │    └─ policy_service_call   11 ms
  ├─ business_and_db            42 ms
  └─ response_serialization      5 ms
```

Số trên là **minh họa cho một lần request đơn lẻ**, không phải kết quả benchmark; các span con nằm bên trong span cha không được cộng hai lần. Trong thực tế, trace có thể có thời gian song song, khoảng chờ, retry và sampling; phải phân biệt **elapsed time**, **CPU time** và **thời gian ở các span lồng nhau**.

### Bước 4. Thêm hoặc tinh chỉnh lớp theo từng bước

Đo trước/sau khi bổ sung mTLS, kiểm tra quyền, network policy, rate limit, kiểm soát WAF, mã hóa, auditing hoặc các lớp mới, tùy kiến trúc. Thí nghiệm từng lớp giúp **khoanh vùng giả thuyết**, nhưng không giả định tổng tác động bằng tổng chênh lệch từng lần: các lớp có thể tương tác với cache, queue, connection pool và tải.

Nếu cần đánh giá tác động nhân quả, thiết kế A/B hoặc rollout theo nhóm đủ tương đương và có kiểm soát, nhưng **không đưa người dùng thật vào nhóm thiếu kiểm soát bắt buộc** để lấy mẫu. Chỉ dùng cấu hình thử trong môi trường cô lập hoặc phương án vẫn giữ tiêu chí an toàn.

### Bước 5. Kiểm tra khi hỏng và khi bị tấn công

Ngoài tải bình thường, đo **KMS timeout, IdP lỗi, policy service quá tải, chứng chỉ sai/hết hạn, queue audit nghẽn, network partition và lưu lượng bị chặn tăng đột biến**. Quan sát:

- Có đường nào chuyển sang `allow` hoặc plaintext không?
- Dịch vụ có tạo *retry storm*, tăng quá số kết nối, đổ lỗi sang phụ thuộc khác không?
- Có thể vận hành chức năng công khai không nhạy cảm nếu lớp xác thực đang lỗi không?
- Có cảnh báo, log và cơ chế phân định trách nhiệm đủ để xử lý không?
- Khi được phục hồi, backlog, token/cert và quyền truy cập có trở lại trạng thái đúng không?

### Bước 6. Tổng hợp theo rủi ro và ra quyết định

Mỗi kết quả cần chỉ rõ **security objective**, thay đổi cấu hình, điều kiện thử, độ tin cậy, số liệu trước/sau, ảnh hưởng người dùng, cost/toil và hành động tiếp theo. Kết quả đo sau triển khai phải được theo dõi để phát hiện **configuration drift** và xu hướng tác động thay đổi theo tải.

## 6. Ví dụ tính toán: thêm ba lớp vào API điểm số

Một `Score API` đã có TLS nhưng cần tăng cường xác thực dịch vụ, kiểm tra quyền đối tượng và phát hiện lạm dụng. Nhóm triển khai thử nghiệm ba bổ sung: mTLS giữa các dịch vụ, phân quyền đối tượng dựa trên policy service và rule chống lạm dụng tại Gateway. Các con số sau **hoàn toàn là dữ liệu giả định cho học tập**, đo trong môi trường cùng quy mô và workload đại diện.

| Chỉ số | Baseline | Sau tất cả lớp mới | Chênh lệch |
| --- | ---: | ---: | ---: |
| p50 latency | 72 ms | 85 ms | +13 ms |
| p95 latency | 180 ms | 240 ms | +60 ms (**+33,3%**) |
| p99 latency | 410 ms | 620 ms | +210 ms (**+51,2%**) |
| Thông lượng tối đa khi giữ SLO đã đặt | 900 request/s | 780 request/s | −120 request/s (**−13,3%**) |
| Tỷ lệ lỗi vận hành trên request hợp lệ | 0,20% | 0,35% | +0,15 **điểm phần trăm** |
| CPU time trên request hợp lệ | 6,0 ms | 7,2 ms | +1,2 ms (**+20%**) |

Các metric không cùng một phép toán: **điểm phần trăm** là chênh lệch tuyệt đối của tỷ lệ; từ 0,20% lên 0,35% là tăng tương đối 75%, nhưng chênh lệch là 0,15 điểm phần trăm. “Thông lượng tối đa khi giữ SLO” không bằng tổng số request nhận vào nếu hệ thống từ chối hoặc timeout nhiều yêu cầu.

Ví dụ tính tỷ lệ thay đổi của p95:

```text
Delta p95 = 240 ms - 180 ms = 60 ms
Relative change = 60 / 180 * 100% = 33.3%
```

Để hiểu chênh lệch, tracing cho thấy nhiều request chờ kết nối tới policy service, trong khi kiểm tra chữ ký mTLS thường nhỏ hơn thời gian đợi kết nối. Nhóm nên thử giảm network hop, tái sử dụng kết nối, tối ưu policy evaluator và tăng năng lực service. **Không nên tắt kiểm tra quyền đối tượng** để phục hồi p95 nếu đây là kiểm soát bắt buộc của security objective.

### 6.1. Đo kết quả bảo mật cùng lúc

Trong một tập kiểm thử có nhãn, có **20.000 yêu cầu hợp lệ** và **400 yêu cầu tấn công mô phỏng**; sau khi bật rule:

- **90/20.000 yêu cầu hợp lệ** bị chặn nhầm → tỷ lệ false positive trên yêu cầu hợp lệ là **0,45%**.
- **380/400 yêu cầu tấn công thử** được phát hiện/chặn → recall trên **bộ kiểm thử này** là **95%**.
- Precision tính theo các trường hợp bị chặn trong tập thử là `380 / (380 + 90) ≈ 80,9%`.

Những số này cho phép thảo luận cả hiệu quả chặn và ảnh hưởng người dùng. Tuy nhiên, tỷ lệ tấn công trong một bộ test tổng hợp thường khác traffic ngoài thực tế; **precision đo trên bộ test không thể tự động áp sang production**. Hãy phân tích 90 trường hợp bị chặn nhầm theo loại client, hành vi và rule; phân tích 20 trường hợp tấn công lọt qua để nâng chất lượng rule.

### 6.2. Quyết định tối ưu nào nên ưu tiên?

Giả sử yêu cầu nghiệp vụ đặt p95 **không vượt 220 ms** ở tải mục tiêu và mục tiêu bảo mật bắt buộc là ngăn truy cập điểm chéo tenant. Khi số liệu sau triển khai đạt p95 240 ms, thiết kế mới **chưa đạt mục tiêu vận hành**, dù đã cải thiện phòng vệ. Cần điều tra đường chờ policy, tối ưu hoặc tăng năng lực, kiểm tra lại trong cùng điều kiện. Nếu không đủ để đạt SLO, nhóm phải thay đổi thiết kế, điều chỉnh kế hoạch phát hành hoặc thực hiện quyết định rủi ro có thẩm quyền; không nên coi tắt phân quyền là giải pháp thông thường.

Ưu tiên cải tiến nơi giảm chi phí mà giữ kiểm soát:

1. Giảm request lặp tới policy engine, tối ưu quy tắc và truy vấn dữ liệu.
2. Tái sử dụng kết nối và giảm số handshake khi kiến trúc cho phép.
3. Cân nhắc cache quyết định an toàn với khóa cache có đầy đủ user, tenant, resource, action, version chính sách và cơ chế thu hồi thích hợp.
4. Tách audit/event bất đồng bộ khỏi đường đồng bộ **chỉ khi vẫn bảo đảm yêu cầu không mất bằng chứng quan trọng**.
5. Cân chỉnh WAF/rate limit dựa trên false-positive và attack tests; không chỉ hạ mức cảnh báo để chỉ số đẹp hơn.
6. Bổ sung khả năng chịu tải và phương án dự phòng cho dependency dùng chung.

Nếu có nguy cơ quyền bị thu hồi nhưng cache vẫn cho phép, thời gian cache dài hơn có thể giảm latency nhưng **tăng cửa sổ truy cập trái quyền**. Quyết định phải đặt trong threat model, đo cả độ trễ thu hồi và cache invalidation.

## 7. Đo tác động riêng của các lớp bảo vệ

| Lớp | Tác động vận hành thường gặp | Tín hiệu ưu tiên đo | Khi tối ưu cần giữ điều gì? |
| --- | --- | --- | --- |
| **TLS / mTLS** | CPU handshake, chi phí cấp/đổi chứng chỉ, lỗi kết nối khi cert hết hạn | Handshake latency, reuse, certificate failures, thời gian rotation | Xác minh peer và chính sách giao thức; không bật bỏ kiểm tra chứng chỉ. |
| **WAF / chống bot / rate limit** | Chậm xử lý biên, từ chối nhầm, yêu cầu hỗ trợ | Quyết định theo rule, false-positive, challenge completion, 429, CPU | Khả năng chặn hành vi lạm dụng, tính đúng của ngưỡng và allowlist. |
| **Authentication / MFA** | Phụ thuộc IdP, thêm bước đăng nhập, lỗi phiên | Login success, thời gian MFA, token-validation latency, abandon rate | Danh tính được xác minh, quyền và xác thực mạnh cho hành động nhạy cảm. |
| **Authorization** | Policy evaluation, gọi dịch vụ ngoài, cache và invalidation | p95/p99 policy span, deny chính đáng, deny nhầm, lỗi/timeout, revocation lag | Phân quyền theo tài nguyên/tenant và fail securely. |
| **Network segmentation** | Quá trình mở kết nối, điều tra kết nối bị chặn, cấu hình phức tạp | Kết nối bị deny theo đường, service reachability, thời gian phát hiện lỗi | Đường mạng đúng nhu cầu, không mở toàn bộ mạng để sửa lỗi nhất thời. |
| **Mã hóa và KMS** | CPU, latency gọi KMS, giới hạn quota, rotation | Encrypt/decrypt rate, KMS latency, denied calls, key rotation/recovery | Quản lý khóa và tách quyền; không lưu khóa plaintext trong source. |
| **Audit logging / SIEM** | Log volume, network/queue, chi phí phân tích, nhiều cảnh báo | Event loss, queue age, storage cost, actionable alerts, triage time | Bằng chứng sự kiện quan trọng và bảo vệ dữ liệu nhạy cảm trong log. |
| **Backup / dữ liệu bất biến** | Chi phí lưu, thời gian backup/restore, quyền vận hành | Backup success, restore verification, RTO/RPO, dung lượng giữ | Khả năng phục hồi và chống sửa/xóa trái phép phù hợp rủi ro. |
| **Cô lập runtime** | Khả năng tương thích ứng dụng, công sức cấu hình, đôi khi thêm overhead | Lỗi cấp quyền, hiệu năng workload, số exception, quyền còn lại | Không tự mở privileged/root hoặc mount host không cần thiết. |

**Đo hiệu quả trong điều kiện của hệ thống**: không có một con số overhead cố định cho tất cả ứng dụng. Ví dụ TLS có thể gần như không đáng kể trong request dài nhưng chiếm phần lớn thời gian ở giao dịch nhỏ với handshake mới liên tục.

## 8. Thiết kế quan sát mà không tạo lỗ hổng mới

Telemetry là công cụ thiết yếu để đo tác động vận hành, nhưng trace, log và metric cũng có thể làm lộ tài khoản, token, dữ liệu cá nhân hoặc thông tin hạ tầng.

Một bộ tín hiệu nên có:

```text
http_requests_total{route,method,status_class}
http_request_duration_seconds_bucket{route,method}
security_decisions_total{control,decision,reason_class}
security_control_duration_seconds_bucket{control}
security_dependency_errors_total{control,error_class}
security_alerts_total{detector,severity,status}
security_event_queue_age_seconds
security_certificate_expiry_seconds
```

Đây là ví dụ tên metric theo phong cách Prometheus, **không phải schema bắt buộc**. Cần định nghĩa chính xác thế nào là `allowed`, `denied`, `challenge`, `error`, tránh nhãn có giá trị quá đa dạng như raw `user_id`, token, `email`, `file_id` hoặc URL chứa dữ liệu cá nhân; các nhãn đó vừa tăng cardinality vừa tạo nguy cơ lộ thông tin.

Để truy vết một yêu cầu, có thể dùng **correlation ID** không mang secret, gửi qua các thành phần và đưa vào audit có kiểm soát. Các span nên cho biết lớp nào chờ phụ thuộc hoặc timeout, nhưng **không ghi access token, mật khẩu, khóa bí mật, toàn bộ nội dung nhạy cảm hoặc header ủy quyền**. Phân quyền truy cập telemetry và thời hạn lưu cũng cần rõ ràng.

Có thể kết hợp:

- **Metrics** cho xu hướng, tỷ lệ và cảnh báo.
- **Tracing** cho đường thời gian của từng yêu cầu được lấy mẫu.
- **Audit logs** cho hành động an ninh và bằng chứng điều tra.
- **Synthetic checks** cho đường chức năng hợp lệ, đường trái quyền và tình trạng chứng chỉ/khóa.
- **Runbook/diễn tập** cho khả năng con người phản ứng trước các cảnh báo và lỗi phụ thuộc.

Nếu sampling trace chỉ lấy request thành công, dữ liệu p99 và lỗi của cơ chế phân quyền có thể bị đánh giá sai. Thiết kế sampling cần xem xét giữ đủ tín hiệu lỗi và trường hợp hiếm; số liệu trong dashboard phải nêu rõ mẫu đo.

## 9. Kiểm tra các tình huống lỗi và tương tác giữa các lớp

Một kiểm soát có thể đạt hiệu năng tốt trong bình thường nhưng gây lan sự cố khi một dependency chung bị lỗi. Vì vậy, thiết kế thử nghiệm **failure injection có kiểm soát** cần có phạm vi an toàn, người chịu trách nhiệm và tiêu chí dừng.

### 9.1. Kịch bản cần xem xét

| Kịch bản | Câu hỏi cần đo | Điều kiện an toàn cần giữ |
| --- | --- | --- |
| **Policy service timeout** | Lỗi request hợp lệ, retry, queue, tốc độ hồi phục? | Yêu cầu nhạy cảm không chuyển sang allow. |
| **KMS không sẵn sàng** | Tỷ lệ request cần giải mã thất bại, backlog và khả năng phục hồi? | Không dùng khóa hardcode hoặc plaintext fallback. |
| **IdP/certificate hết hạn** | Chức năng nào bị ảnh hưởng, khả năng failover và cảnh báo? | Không chấp nhận token/cert không hợp lệ. |
| **WAF chặn nhầm tăng cao** | Tỷ lệ giao dịch hợp lệ thất bại, nguồn traffic nào bị ảnh hưởng? | Rule được sửa theo bằng chứng, không mở toàn bộ đường vào. |
| **Audit pipeline nghẽn** | Mất event hay chậm, ảnh hưởng latency, giới hạn lưu tạm? | Tuân thủ yêu cầu ghi nhận sự kiện quan trọng đã được xác định. |
| **Thay đổi network policy** | Kết nối hợp lệ nào bị chặn, thời gian xử lý sự cố? | Phạm vi mạng còn giới hạn, rollback cấu hình có kiểm soát. |
| **Tấn công làm tăng tải** | CPU, queue, tỷ lệ yêu cầu hợp lệ thành công, khả năng cô lập? | Không hy sinh kiểm tra quyền và dữ liệu để hấp thụ tải. |

**Fail closed** có thể làm giảm availability của một thao tác nhạy cảm khi phụ thuộc bảo mật ngừng hoạt động. Đây là tác động cần đo và thiết kế giảm thiểu qua redundancy, timeout hợp lý, dự phòng, cơ chế thông báo và ưu tiên luồng ít rủi ro. Không thể coi việc trả `200 OK` sau khi bỏ xác minh quyền là cải thiện availability hợp lệ.

### 9.2. Tránh vòng lặp khuếch đại lỗi

Ví dụ ba lớp cùng retry một request lỗi KMS với 3 lần thử mỗi lớp có thể tạo tối đa **27 lần gọi** ở một đường xử lý nếu retry lồng nhau đúng kiểu đó. Hệ quả là làm KMS quá tải thêm và kéo dài timeout. Cần đặt **deadline end-to-end**, retry giới hạn với backoff/jitter phù hợp, thống nhất vị trí retry và quan sát tỷ lệ truy vấn bị lặp.

Số 27 chỉ là mô hình đơn giản `3 × 3 × 3`, không nói hệ thống nào cũng có đúng hành vi đó. Tracing phải kiểm tra đường retry thật và khả năng idempotent của thao tác trước khi áp dụng cơ chế thử lại.

## 10. Từ số liệu đến quyết định kiến trúc

Khi review một lớp mới, dùng cùng một bảng quyết định cho bảo mật và vận hành:

| Trường | Ví dụ câu hỏi |
| --- | --- |
| **Tài sản và đe dọa** | Lớp bảo vệ dữ liệu nào khỏi kiểu truy cập hay sự cố nào? |
| **Điều kiện an toàn bắt buộc** | Nếu lớp lỗi, yêu cầu trái quyền vẫn bị chặn ở đâu? |
| **Thành phần và owner** | Ai cấu hình, đo, điều tra và thu hồi ngoại lệ? |
| **Baseline và tải kiểm thử** | Đã đo ở môi trường, phiên bản, số lượng request và dữ liệu nào? |
| **Hiệu quả bảo mật** | Ca tấn công nào bị chặn; false-positive/false-negative có bằng chứng gì? |
| **Tác động người dùng** | p95/p99, request hợp lệ bị chặn nhầm, thời gian hoàn tất nghiệp vụ? |
| **Tác động vận hành** | CPU, storage/log, dependency, cảnh báo, giờ trực, hồi phục? |
| **Kiểu thất bại chung** | Hai lớp có phụ thuộc một service, cùng credential hay cùng policy sai không? |
| **Biện pháp cải thiện** | Có thể giảm network hop, tối ưu rule, giới hạn quyền hoặc tăng năng lực không? |
| **Rủi ro còn lại** | Điều gì chưa được chặn và ai có trách nhiệm quyết định chấp nhận? |

### 10.1. Mẫu tiêu chí chấp nhận

Ví dụ một tổ chức tự đặt (chỉ để minh họa):

- **Security gate:** truy cập trái quyền xuyên tenant bị từ chối trong tất cả các ca đã xác định; lỗi policy không dẫn đến allow; log không chứa secret.
- **Service gate:** p95 request hợp lệ không vượt 220 ms tại tải mục tiêu; p99 và tỷ lệ lỗi được báo cáo; không có retry storm khi policy service timeout.
- **Usability gate:** tỷ lệ yêu cầu hợp lệ bị rule chống lạm dụng từ chối nhầm nằm dưới ngưỡng do sản phẩm phê duyệt.
- **Operations gate:** cảnh báo quan trọng có owner và runbook; diễn tập thu hồi credential và khôi phục chứng minh hoạt động.
- **Evidence gate:** có kết quả test, dashboard, cấu hình và bản ghi review đáp ứng mô hình đe dọa.

Các ngưỡng phải dựa trên tính chất nghiệp vụ và mức rủi ro; không có “220 ms” hay “0,1% false-positive” áp dụng cho mọi dịch vụ. Nếu một gate chưa đạt, nêu rõ nguyên nhân và hành động khắc phục. Không dùng chỉ số tổng hợp đẹp để che một đường bảo mật quan trọng vẫn cho phép truy cập trái quyền.

## 11. Bài tập thực hành: đánh giá nhiều lớp cho hệ thống tải tài liệu

Một nền tảng học tập có `Document Gateway`, `Document API`, `Authorization Service`, `Document Store` và `Audit Collector`. Nhóm đang bổ sung kiểm tra quyền đối tượng, rate limit, audit theo yêu cầu và phân đoạn mạng để chặn việc tải tài liệu vượt quyền hoặc tải hàng loạt bất thường.

Dữ liệu đo giả định ở cùng một cấu hình máy, cùng loại request và tải thử nghiệm:

| Chỉ số | Trước bổ sung | Sau bổ sung |
| --- | ---: | ---: |
| p95 latency | 210 ms | 260 ms |
| p99 latency | 540 ms | 810 ms |
| Thông lượng đáp ứng SLO | 800 request/s | 690 request/s |
| Tỷ lệ lỗi vận hành trên request hợp lệ | 0,25% | 0,40% |
| Yêu cầu hợp lệ bị từ chối nhầm trong tập 10.000 | 0 | 45 |
| Tấn công mô phỏng bị chặn trong tập 200 | 70 | 190 |
| Cảnh báo/ngày | 6 | 30 |
| Cảnh báo cần xử lý/ngày | 3 | 6 |

**Yêu cầu:**

1. Tính chênh lệch tuyệt đối và tương đối của p95, p99, thông lượng và tỷ lệ lỗi.
2. Tính tỷ lệ từ chối nhầm của yêu cầu hợp lệ và tỷ lệ chặn tấn công **trong bộ thử nghiệm**.
3. So sánh tỷ lệ cảnh báo hữu ích trước/sau; chỉ rõ vì sao tỷ lệ thấp hơn chưa đủ để kết luận hệ thống phát hiện kém hơn.
4. Đề xuất telemetry tại hai trust boundary: Gateway → Document API và Document API → Authorization Service.
5. Viết một failure test khi Authorization Service không đáp ứng và một negative test truy cập tài liệu chéo tenant.
6. Nếu security objective yêu cầu phân quyền trên từng đối tượng, đề xuất tối ưu để đạt lại SLO mà không bỏ kiểm soát đó.

### Gợi ý đáp án và lập luận

- **p95:** tăng `260 - 210 = 50 ms`, tương đương `50/210 ≈ 23,8%`.
- **p99:** tăng `810 - 540 = 270 ms`, tương đương `270/540 = 50%`.
- **Thông lượng:** giảm `800 - 690 = 110 request/s`, tương đương `110/800 = 13,75%`.
- **Tỷ lệ lỗi:** tăng `0,40% - 0,25% = 0,15 điểm phần trăm` (tăng tương đối 60%).
- **Chặn nhầm trong tập hợp lệ:** `45/10.000 = 0,45%`.
- **Tỷ lệ chặn tấn công trên bộ thử:** trước `70/200 = 35%`; sau `190/200 = 95%`. Không suy rộng ngay sang tất cả kỹ thuật tấn công thực tế.
- **Cảnh báo hữu ích:** trước `3/6 = 50%`, sau `6/30 = 20%`. Cần xem nội dung, mức độ, khả năng phát hiện mới và thời gian triage; hệ thống mới có thể phát hiện thêm sự kiện cần xử lý dù tỷ lệ cảnh báo hữu ích giảm.

**Telemetry:** tại Gateway đo TLS/WAF/rate-limit decision, 429 và end-to-end latency; tại API → Authorization Service đo đánh giá policy, timeout, cache hit, quyền/tenant đã xác minh và quyết định allow/deny ở dạng không chứa dữ liệu cá nhân hay token. **Failure test:** khi policy service timeout, tải tài liệu nhạy cảm phải từ chối hoặc lỗi có kiểm soát và không có `allow` mặc định. **Negative test:** người dùng tenant A gọi `file_id` của tenant B phải bị từ chối dù đã xác thực.

Để tối ưu, phân tích trace và connection pool trước; giảm gọi policy lặp, tăng năng lực phụ thuộc, lựa chọn nơi kiểm tra đúng để tránh chuyển dữ liệu không cần, tối ưu policy evaluation, thiết kế cache theo yêu cầu thu hồi và rủi ro. Kiểm tra lại cả positive/negative/failure test sau mỗi thay đổi.

## 12. Checklist đo tác động vận hành trước khi triển khai

- [ ] Có threat scenario, tài sản và security objective rõ ràng cho từng lớp kiểm soát.
- [ ] Đã phân loại đường đồng bộ, bất đồng bộ và các trust boundary theo luồng dữ liệu thực tế.
- [ ] Có baseline cùng điều kiện tải, phiên bản, hạ tầng và độ nhạy dữ liệu đại diện.
- [ ] Đã đo end-to-end p50, p95, p99, tỷ lệ lỗi, throughput, CPU/RAM và queue theo loại request.
- [ ] Có metric/tracing riêng cho các lớp gây network hop, chờ policy, KMS, TLS handshake hoặc retry.
- [ ] Kiểm tra false-positive trên yêu cầu hợp lệ và khả năng chặn theo kịch bản tấn công có nhãn.
- [ ] Có số liệu về cảnh báo hữu ích, thời gian triage, thao tác cấp/thu hồi quyền và chi phí vận hành.
- [ ] Đã kiểm thử khi IdP/KMS/policy service/log pipeline lỗi; xử lý thất bại vẫn an toàn.
- [ ] Đã đánh giá điểm phụ thuộc chung, retry storm, cache stale và ảnh hưởng của timeout trên cả hệ thống.
- [ ] Telemetry không ghi token, secret, payload cá nhân không cần thiết hoặc nhãn có cardinality quá cao.
- [ ] Có tiêu chí chấp nhận bảo mật và vận hành riêng, owner cùng hành động khắc phục cho chỉ tiêu không đạt.
- [ ] Có kế hoạch rollout, theo dõi sau triển khai, kiểm tra drift và tái đánh giá khi tải hoặc kiến trúc thay đổi.

**Kết quả mong đợi:** mỗi quyết định thêm một lớp phòng vệ đều có **bằng chứng về rủi ro được giảm**, **số liệu về tác động lên hoạt động hợp lệ** và **kế hoạch kiểm soát lỗi/chi phí**. Tư duy đo lường giúp chọn các lớp bảo vệ bổ sung thực sự có giá trị, giữ đặc quyền tối thiểu và mặc định an toàn, đồng thời duy trì dịch vụ có thể vận hành và khôi phục khi một thành phần không hoạt động.
