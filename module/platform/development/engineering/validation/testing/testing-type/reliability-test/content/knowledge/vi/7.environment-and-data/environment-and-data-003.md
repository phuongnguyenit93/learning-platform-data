# Tạo dependency bằng container hoặc hạ tầng tạm thời

Kiểm thử độ tin cậy cần những dependency có hành vi đủ gần với hệ thống thật để tạo ra lỗi và quan sát phản ứng có ý nghĩa. Một bài thử có thể cần database, cache, message broker, dịch vụ HTTP bên ngoài, object storage hoặc một cụm nhiều node. Nếu mỗi lần chạy dùng một cấu hình khác nhau, chia sẻ dữ liệu với bài thử khác hoặc phụ thuộc vào dịch vụ đang hoạt động bên ngoài, kết quả sẽ khó tái hiện và khó xác định nguyên nhân.

Container và hạ tầng tạm thời giúp tạo môi trường thử nghiệm theo yêu cầu, có cấu hình khai báo và vòng đời rõ ràng. Nhóm có thể khởi động các dependency cần thiết, chờ chúng sẵn sàng, nạp dữ liệu thử, chạy kịch bản, thu thập bằng chứng rồi hủy môi trường. Với một số bài kiểm thử, môi trường tạm thời có thể là một nhóm tài nguyên cloud hoặc một cụm chuyên dụng được tạo bằng Infrastructure as Code (IaC).

Tạo dependency bằng container không tự động làm môi trường giống production. Container thường phù hợp để kiểm tra giao thức, hành vi ứng dụng, timeout, retry, queue, cache và nhiều tình huống lỗi đơn lẻ. Các thử nghiệm cần xác minh độ bền lưu trữ thực, failover đa vùng, quorum, giới hạn dịch vụ cloud hoặc hành vi của dịch vụ được quản lý có thể cần hạ tầng gần production hơn. Cần chọn môi trường theo giả thuyết và giới hạn kết luận theo những gì môi trường thực sự mô phỏng được.

## 1. Vì sao cần dependency tạm thời?

Dependency tạm thời là một dịch vụ hoặc tài nguyên được tạo cho một lần chạy, một nhóm kiểm thử hoặc một khoảng thời gian có giới hạn. Sau khi hoàn tất, tài nguyên và dữ liệu thử được thu hồi theo quy trình.

Những lợi ích chính:

- **Tái hiện được:** phiên bản image, cấu hình, cổng, biến môi trường và dữ liệu khởi tạo được khai báo.
- **Cô lập:** bài thử có database, queue và cache riêng, hạn chế ảnh hưởng lẫn nhau.
- **Kiểm soát vòng đời:** có thể tạo, chờ sẵn sàng, kiểm thử, thu thập log và hủy trong một quy trình.
- **Tạo lỗi có chủ đích:** có thể dừng một container, giới hạn tài nguyên hoặc thay đổi đường mạng trong phạm vi được kiểm soát.
- **Giảm phụ thuộc môi trường dùng chung:** không cần chờ một dịch vụ thử nghiệm cố định hoặc chia sẻ dữ liệu với nhóm khác.
- **Dọn dẹp rõ ràng:** dữ liệu và tài nguyên thử nghiệm có thể bị xóa sau khi bằng chứng cần thiết đã được lưu.

Ví dụ, một bài kiểm thử checkout có thể khởi động database đơn hàng, Redis dùng làm cache, một broker và một HTTP stub đại diện cho cổng thanh toán. Bài thử tạo đơn hàng, làm cổng thanh toán chậm, quan sát timeout và retry, rồi kiểm tra trạng thái đơn hàng cùng sự kiện trong queue. Mỗi lần chạy bắt đầu với dữ liệu xác định để có thể so sánh kết quả.

## 2. Chọn loại môi trường theo mục tiêu kiểm thử

Không phải mọi dependency đều cần được tạo theo cùng một cách. Hãy chọn mức mô phỏng dựa trên điều cần chứng minh.

| Loại môi trường | Cách sử dụng | Phù hợp với | Giới hạn cần hiểu |
|---|---|---|---|
| Container đơn lẻ | Chạy một dependency như database hoặc cache | Kiểm tra kết nối, schema, timeout và hành vi cơ bản | Không mô phỏng topology nhiều node hoặc dịch vụ cloud đầy đủ |
| Nhiều container bằng Compose | Tạo một nhóm dịch vụ có network và cấu hình chung | Kiểm tra luồng nhiều dependency và tích hợp | Tài nguyên và network vẫn cùng một máy hoặc môi trường host |
| Container do test framework quản lý | Tạo dependency theo vòng đời test suite | Tạo môi trường riêng cho từng suite, chạy song song | Phụ thuộc framework, image và cách quản lý cleanup |
| Hạ tầng tạm thời bằng IaC | Tạo network, database, queue, cluster hoặc dịch vụ cloud trong tài khoản thử nghiệm | Kiểm thử tích hợp với dịch vụ được quản lý, quyền truy cập và topology gần production | Tốn thời gian, chi phí và cần kiểm soát tài nguyên, quyền hạn |
| Môi trường chuyên dụng gần production | Dùng cụm hoặc vùng được dành riêng cho reliability test | Failover, quorum, replication, phục hồi và giới hạn nền tảng | Cần lịch vận hành, giám sát và kế hoạch thu hồi riêng |

### 2.1. Container đơn lẻ

Một container phù hợp khi mục tiêu chỉ liên quan đến một dependency. Ví dụ, kiểm tra ứng dụng xử lý đúng khi Redis từ chối kết nối hoặc PostgreSQL trả lỗi truy vấn. Môi trường đơn giản giúp giảm số biến và dễ xác định nguyên nhân.

### 2.2. Nhiều container

Compose hoặc một công cụ tương đương giúp khai báo nhiều dịch vụ cùng network. Ứng dụng có thể gọi database theo tên service, thay vì phụ thuộc vào địa chỉ IP thay đổi. Cách này phù hợp khi cần kiểm tra đường đi qua nhiều dependency và sự kiện bất đồng bộ.

### 2.3. Hạ tầng tạm thời

Một số thuộc tính không thể mô phỏng đầy đủ bằng container cục bộ, chẳng hạn database được quản lý, IAM, DNS private, network load balancer, vùng sẵn sàng, snapshot cloud hoặc cơ chế failover của nhà cung cấp. Khi cần xác minh các thuộc tính đó, có thể tạo một môi trường cloud riêng bằng IaC, gắn nhãn tài nguyên theo mã thử nghiệm, áp dụng ngân sách và lịch tự thu hồi.

Không nên tạo hạ tầng tạm thời chỉ vì công cụ cho phép. Trước hết cần xác định giả thuyết, loại bằng chứng cần thu thập và lý do môi trường đơn giản hơn không đủ để kiểm chứng.

## 3. Thiết kế topology dependency cho bài thử

Topology là cách các thành phần kết nối và phụ thuộc vào nhau. Bắt đầu từ luồng nghiệp vụ và chỉ đưa vào môi trường những dependency cần thiết để kiểm tra giả thuyết.

Ví dụ topology cho một luồng đặt hàng:

~~~mermaid
flowchart LR
    T[Test runner] --> A[Ứng dụng checkout]
    A --> DB[(Database)]
    A --> R[(Redis cache)]
    A --> Q[Message broker]
    A --> P[Payment stub]
    Q --> W[Worker]
    W --> N[Notification stub]
    W --> DB
~~~

Với mỗi node, ghi rõ:

- Vai trò và hành vi cần kiểm tra.
- Phiên bản phần mềm hoặc image.
- Cấu hình quan trọng: timeout, retry, persistence, replication hoặc authentication.
- Cổng và network alias mà ứng dụng sử dụng.
- Dữ liệu khởi tạo và cách reset.
- Health check hoặc phép kiểm tra readiness.
- Log, metrics và trace cần thu thập.
- Điều kiện dừng và cách thu hồi tài nguyên.

Giữ topology nhỏ nhất có thể mà vẫn kiểm tra được hành vi cần thiết. Một bài thử cache invalidation không cần dựng cả hệ thống thanh toán. Một bài thử outbox cần database và broker, nhưng có thể dùng worker nhỏ thay cho toàn bộ dịch vụ thông báo.

## 4. Khai báo dependency bằng container

Compose cho phép mô tả nhiều dịch vụ trong một file có thể lưu cùng mã nguồn. Ví dụ sau minh họa database, cache và một HTTP stub; các tag image chỉ là ví dụ, dự án thực tế nên pin phiên bản đã xác minh và cân nhắc pin digest để tăng khả năng tái lập.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: reliability_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: test_only_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d reliability_test"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks:
      - test_net

  cache:
    image: redis:7
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks:
      - test_net

  payment_stub:
    image: wiremock/wiremock:3
    networks:
      - test_net

networks:
  test_net:
    driver: bridge
~~~

Đây là cấu hình minh họa cho môi trường thử nghiệm cục bộ. Mật khẩu chỉ dùng cho dữ liệu thử, không dùng thông tin xác thực production. Trong pipeline thật, cần pin phiên bản hoặc digest, lưu secret theo cơ chế của CI, giới hạn quyền và kiểm tra cấu hình image trước khi sử dụng.

### 4.1. Network và tên dịch vụ

Các container cùng network có thể gọi nhau qua tên service và cổng nội bộ. Ví dụ, ứng dụng có thể dùng hostname **db** và cổng database bên trong network. Đừng cấu hình ứng dụng gọi địa chỉ IP container cố định vì địa chỉ có thể thay đổi khi tạo lại.

Khi test runner chạy ngoài network container, cách kết nối có thể khác. Có thể publish cổng ra host và chọn cổng động để tránh xung đột giữa các lần chạy song song. Nếu test runner cũng chạy trong container, nên ưu tiên network nội bộ và chỉ mở cổng cần thiết.

### 4.2. Readiness và health check

Container ở trạng thái running chưa chắc dependency đã sẵn sàng. Database có thể đang khởi tạo schema, broker đang phục hồi log hoặc stub chưa nạp mapping. Cần chờ health check hoặc thực hiện phép kiểm tra readiness ở mức ứng dụng.

Không chỉ kiểm tra tiến trình còn sống. Readiness nên xác nhận thao tác cần cho bài test thực sự thực hiện được, ví dụ kết nối database và truy vấn đơn giản, publish/consume một message thử, hoặc gọi endpoint stub.

### 4.3. Startup order

Thứ tự khởi động không thay thế readiness. Một service có thể được tạo trước service khác nhưng vẫn chưa sẵn sàng nhận traffic. Ứng dụng nên có retry khởi động có giới hạn hoặc test harness chờ dependency sẵn sàng trước khi chạy kịch bản.

Tránh dùng sleep cố định dài như cách duy nhất để chờ. Thời gian khởi động thay đổi theo máy, tải và cache image. Poll một điều kiện readiness với timeout tổng thể rõ ràng sẽ đáng tin cậy hơn.

## 5. Quản lý phiên bản, cấu hình và tính tái lập

Một môi trường chỉ tái lập được khi các đầu vào quan trọng được kiểm soát:

- Image và phiên bản dependency.
- Phiên bản ứng dụng và schema migration.
- Cấu hình timeout, retry, pool, TTL và persistence.
- Biến môi trường không nhạy cảm và cách cấp secret thử nghiệm.
- Seed data, dữ liệu tham chiếu và thứ tự khởi tạo.
- Locale, timezone, encoding và clock assumptions.
- Network, cổng, DNS alias và giới hạn tài nguyên.
- Phiên bản test harness và kịch bản fault injection.

Không dùng tag image trôi nổi như **latest** cho một bài test cần tái hiện lâu dài. Khi image thay đổi mà không có thay đổi mã nguồn, hành vi dependency cũng có thể thay đổi. Pin phiên bản hoặc digest, đồng thời ghi lại cấu hình thực tế trong báo cáo.

Migration phải chạy trước khi test tạo traffic. Nếu test suite dùng schema khác với phiên bản ứng dụng đang chạy, lỗi có thể bị hiểu nhầm là lỗi độ tin cậy. Nên xác minh migration thành công, version schema và seed data trước khi bắt đầu đo baseline.

## 6. Readiness, liveness và kiểm tra khả năng sử dụng

Ba loại kiểm tra này trả lời những câu hỏi khác nhau:

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Liveness | Tiến trình còn sống và có thể tiếp tục chạy không? | Endpoint hoặc probe nội bộ xác nhận process không bị treo |
| Readiness | Thành phần đã sẵn sàng nhận công việc chưa? | Database chấp nhận truy vấn, broker đã sẵn sàng |
| Functional smoke check | Hành vi quan trọng có hoạt động đúng không? | Ghi rồi đọc một bản ghi thử, publish rồi consume một message |

Không nên đưa tất cả dependency vào liveness của ứng dụng nếu một dependency tạm thời lỗi sẽ khiến orchestrator liên tục restart toàn bộ ứng dụng. Cần phân biệt trạng thái process với khả năng phục vụ một chức năng cụ thể. Readiness có thể báo ứng dụng chưa nhận traffic mới trong khi liveness vẫn khỏe.

Với một luồng nghiệp vụ, smoke check nên kiểm tra kết quả đầu cuối ở mức tối thiểu. Một database trả lời truy vấn **SELECT 1** chưa chứng minh migration đã chạy, quyền ghi đã đúng hoặc transaction nghiệp vụ có thể commit.

## 7. Dữ liệu thử nghiệm và trạng thái sạch

Dependency tạm thời cần dữ liệu thử có thể nhận diện và tạo lại. Dữ liệu ngẫu nhiên không có seed hoặc không có mã tương quan sẽ làm việc đối soát khó khăn.

Nguyên tắc thiết kế dữ liệu:

- Dùng ID riêng cho mỗi experiment và mỗi thực thể.
- Ghi lại seed, version và thời điểm tạo dữ liệu.
- Tách dữ liệu của từng suite hoặc worker khi chạy song song.
- Tạo dữ liệu ở mức đủ lớn để kiểm tra tải, nhưng không vượt giới hạn tài nguyên của môi trường.
- Có thể tạo lại từ đầu bằng migration và seed script có phiên bản.
- Không sao chép dữ liệu cá nhân hoặc bí mật production vào môi trường thử.
- Xác định quy tắc xóa dữ liệu sau khi đã lưu bằng chứng cần thiết.

Một cách tổ chức là gắn tiền tố experiment ID vào mã đơn hàng, event ID hoặc tenant thử. Khi bài test kết thúc, có thể truy vấn và đối soát chính xác các bản ghi phát sinh trong lần chạy đó.

### 7.1. Reset giữa các lần chạy

Reset dữ liệu có thể thực hiện bằng cách hủy container và volume, tạo database mới, xóa schema thử hoặc dùng transaction rollback tùy loại test. Cần chọn phương pháp không làm mất bằng chứng trước khi thu thập.

Đối với kiểm thử phục hồi, không reset ngay sau khi test pass. Trước tiên cần xuất log, metrics, trace, snapshot, danh sách event và kết quả đối soát. Sau đó mới thu hồi môi trường.

### 7.2. Cô lập khi chạy song song

Hai suite dùng chung database hoặc queue có thể làm sai kết quả của nhau. Ví dụ, một suite xóa queue trong khi suite khác đang đo backlog. Để cô lập:

- Tạo network và resource riêng cho mỗi suite hoặc experiment.
- Dùng database/schema/queue name riêng.
- Dùng cổng động nếu publish ra host.
- Đặt giới hạn concurrency để tránh tổng tải vượt năng lực máy.
- Không dùng chung volume chứa trạng thái giữa các bài test độc lập.

## 8. Quản lý persistence và vòng đời container

Container có thể bị xóa và tạo lại; dữ liệu trong writable layer không nên được xem là bản lưu bền vững. Cần xác định rõ dependency nào dùng dữ liệu tạm và dependency nào cần persistence để thử backup, restart hoặc recovery.

| Cách lưu | Đặc điểm | Dùng khi |
|---|---|---|
| Writable layer của container | Gắn với vòng đời container và mất khi container bị xóa | Dữ liệu tạm không cần giữ sau lần chạy |
| Anonymous volume | Tạo vùng lưu riêng, cần hiểu cách công cụ quản lý khi xóa | Dữ liệu dependency cần tồn tại qua restart container |
| Named volume | Có tên và vòng đời độc lập với container | Thử restart, snapshot hoặc persistence cục bộ |
| Bind mount | Gắn thư mục host vào container | Nạp fixture hoặc lấy artifact/log |
| Storage cloud tạm thời | Tài nguyên ngoài máy host | Thử snapshot, backup, restore hoặc dịch vụ được quản lý |

Đối với bài test durability, phải xác nhận dữ liệu có được lưu vào đúng loại storage cần kiểm tra. Nếu database chỉ ghi vào filesystem tạm của container, kết quả không chứng minh độ bền của volume production. Ngược lại, nếu mục tiêu là kiểm tra ứng dụng phục hồi khi container restart nhưng dữ liệu vẫn tồn tại trong volume, cần giữ volume qua thao tác restart và chỉ xóa khi đã hoàn tất đối soát.

Các lệnh minh họa với Docker Compose:

~~~bash
# Khởi động dependency trong file compose
docker compose up -d

# Xem trạng thái và health của dịch vụ
docker compose ps

# Thu thập log trước khi thu hồi
docker compose logs --no-color > dependency-test.log

# Dừng và xóa container, network cùng volume do compose quản lý
docker compose down -v
~~~

Lệnh **docker compose down -v** có thể xóa dữ liệu volume thuộc project Compose. Chỉ dùng sau khi đã xác nhận đúng project thử nghiệm và đã lưu bằng chứng cần giữ. Không chạy lệnh dọn dẹp trên một project dùng chung hoặc môi trường không thuộc bài test.

## 9. Tạo dependency giả lập và stub có kiểm soát

Stub hoặc fake service mô phỏng hợp đồng của dependency bên ngoài. Nó hữu ích khi cần kiểm soát chính xác phản hồi, độ trễ, mã lỗi hoặc trạng thái giao dịch.

Một payment stub có thể cung cấp các chế độ:

- Trả thành công ngay.
- Trả lỗi tạm thời.
- Trả lỗi không thể retry.
- Chậm hơn timeout của client.
- Xử lý giao dịch nhưng làm mất response.
- Trả cùng kết quả khi nhận lại idempotency key.
- Trả trạng thái pending rồi chuyển sang settled khi được truy vấn.

Để stub hữu ích, cần giữ hợp đồng gần với dependency thật:

- Schema request/response và mã trạng thái.
- Quy tắc authentication ở mức cần kiểm thử.
- Idempotency và transaction ID.
- Timeout, retry và giới hạn rate.
- Các trạng thái trung gian và lỗi có thể xảy ra.

Stub không chứng minh nhà cung cấp thật hoạt động như vậy. Nó kiểm tra cách ứng dụng xử lý các phản hồi đã định nghĩa. Khi cần xác minh TLS, IAM, quota, latency hoặc failover của nhà cung cấp, cần một bài tích hợp trong môi trường được phép gọi dịch vụ thật hoặc môi trường sandbox chính thức.

## 10. Tạo lỗi trong môi trường container

Container giúp tạo một số fault có phạm vi rõ:

| Fault | Cách tạo ở môi trường thử | Điều cần quan sát |
|---|---|---|
| Dependency dừng | Dừng container dependency | Timeout, retry, readiness và phục hồi |
| Dependency khởi động chậm | Dùng entrypoint hoặc stub trì hoãn readiness | Startup retry và timeout tổng thể |
| HTTP phản hồi chậm | Cấu hình stub trì hoãn response | Latency, timeout, pool và retry |
| HTTP trả lỗi | Stub trả 5xx hoặc lỗi giao thức | Phân loại lỗi và fallback |
| Cache mất kết nối | Dừng container cache hoặc chặn đường kết nối | Tải lên nguồn, stale policy và circuit breaker |
| Consumer dừng | Dừng worker trong một điểm xử lý có kiểm soát | Redelivery, idempotency và backlog |
| Tài nguyên giới hạn | Đặt CPU hoặc memory limit cho container thử | Saturation, OOM, latency và hành vi từ chối |
| Network gián đoạn | Dùng công cụ mô phỏng mạng trong network thử nghiệm | Packet loss, latency, reset và thời gian phục hồi |

Không nên coi việc dừng một container là mô phỏng đầy đủ mọi dạng sự cố của dependency. Ví dụ, process exit khác với phản hồi chậm, node bị cô lập mạng, disk đầy hoặc replica lag. Hãy chọn fault theo hành vi cần kiểm tra và ghi rõ cách tạo để người khác có thể tái hiện.

### 10.1. Fault có thể quan sát và thu hồi

Mỗi fault cần có:

- Experiment ID và phạm vi tài nguyên.
- Thời điểm áp dụng và thời điểm gỡ.
- Cường độ và thời lượng.
- Cách xác nhận fault đang hoạt động.
- Điều kiện dừng nếu tác động lan ngoài phạm vi.
- Cách xác nhận hệ thống đã trở lại trạng thái ban đầu.

Nếu dùng proxy hoặc network fault tool, cấu hình phải giới hạn vào network thử nghiệm và được thu hồi sau bài test. Một rule còn sót có thể khiến các bài chạy sau thất bại khó giải thích.

## 11. Readiness và dependency startup trong CI

Pipeline kiểm thử nên quản lý lifecycle theo một thứ tự rõ ràng:

1. Chọn cấu hình và image đã pin.
2. Tạo network và dependency riêng.
3. Chờ health check và functional readiness.
4. Chạy migration và seed dữ liệu.
5. Khởi động ứng dụng hoặc test runner.
6. Xác nhận baseline trước khi tạo fault.
7. Chạy kịch bản và thu thập bằng chứng.
8. Gỡ fault, xác minh phục hồi và đối soát dữ liệu.
9. Xuất artifact và log.
10. Hủy dependency và tài nguyên tạm thời.

Nếu một bước thất bại, pipeline cần vẫn thực hiện cleanup trong cơ chế finally hoặc bước teardown tương đương. Cleanup không được làm mất log hoặc báo cáo cần cho điều tra.

Ví dụ pseudocode:

~~~text
experiment_id = create_unique_id()
environment = start_dependencies(config, experiment_id)

try:
    wait_until_ready(environment, startup_deadline)
    apply_schema_and_seed(environment, experiment_id)
    verify_baseline(environment)
    run_reliability_scenario(environment, experiment_id)
    remove_faults(environment)
    verify_service_and_data_recovery(environment)
finally:
    export_logs_metrics_and_test_results(environment, experiment_id)
    destroy_temporary_environment(environment)
~~~

Đây là luồng khái niệm, không phải API của một thư viện cụ thể. Khi triển khai, cần bảo đảm thao tác export chạy trước destroy và teardown có thể chạy ngay cả khi test ném lỗi hoặc timeout.

### 11.1. Không dùng sleep thay cho readiness

Một lệnh chờ cố định có thể quá ngắn trên máy chậm hoặc lãng phí trên máy nhanh. Dùng health check hoặc polling một thao tác chức năng với deadline. Nếu hết deadline, báo rõ dependency nào chưa sẵn sàng, lần kiểm tra cuối và log khởi động liên quan.

### 11.2. Giới hạn thời gian toàn pipeline

Đặt timeout riêng cho:

- Tạo tài nguyên.
- Dependency startup.
- Migration và seed.
- Kịch bản kiểm thử.
- Recovery và đối soát.
- Cleanup.

Timeout từng bước phải phù hợp với deadline toàn pipeline. Không để một dependency treo làm worker CI giữ tài nguyên vô thời hạn.

## 12. Hạ tầng tạm thời bằng IaC

Khi cần dịch vụ cloud hoặc topology nhiều node, dùng IaC để tạo tài nguyên có thể tái lập. Một stack tạm thời có thể gồm network, subnet, security group, database, cache, broker, service account và log sink.

Thiết kế nên có:

- **Naming:** gắn experiment ID vào tên hoặc tag tài nguyên.
- **Ownership:** ghi owner, mục đích và thời điểm hết hạn.
- **Least privilege:** quyền chỉ đủ tạo, quan sát và xóa tài nguyên thử.
- **Network boundary:** giới hạn ingress/egress vào môi trường cần thiết.
- **Budget:** giới hạn loại instance, dung lượng, thời gian và số lượng tài nguyên.
- **Secrets:** dùng secret manager hoặc danh tính tạm; không ghi secret vào repo hoặc log.
- **Observability:** bật metrics, logs, traces và audit phù hợp.
- **Cleanup:** có bước destroy và cơ chế phát hiện tài nguyên bị bỏ quên.

Không dùng tài khoản production hoặc dữ liệu production chỉ để tạo môi trường thử tiện lợi. Nếu cần kiểm tra một dịch vụ được quản lý, ưu tiên project, subscription hoặc account thử nghiệm có quyền và ngân sách riêng.

### 12.1. Drift và tính tái lập

Drift xảy ra khi hạ tầng thực tế khác với khai báo IaC do thay đổi thủ công hoặc cập nhật ngoài quy trình. Trước bài test, nên xác minh cấu hình thực tế tương ứng với version khai báo. Lưu commit hoặc version IaC cùng kết quả để có thể dựng lại môi trường sau này.

### 12.2. Tự động thu hồi

Tài nguyên tạm thời cần TTL hoặc lịch hết hạn, tag owner và cơ chế cleanup khi pipeline bị hủy. Tuy nhiên, TTL không thay thế việc kiểm tra teardown thành công. Báo cáo cần ghi lại tài nguyên nào được tạo, tài nguyên nào đã bị xóa và tài nguyên nào cần xử lý thủ công.

## 13. Giới hạn của container khi kiểm thử độ tin cậy

Container thường chia sẻ kernel của host. Điều đó có nghĩa một số hành vi không giống máy hoặc dịch vụ độc lập:

- Lỗi kernel, filesystem hoặc network host có thể ảnh hưởng nhiều container cùng lúc.
- CPU và memory contention trên host có thể làm nhiễu kết quả latency.
- Network bridge không đại diện đầy đủ cho latency, routing và packet loss giữa vùng cloud.
- Volume cục bộ không chứng minh durability của storage phân tán hoặc dịch vụ backup.
- Một container database đơn lẻ không mô phỏng replication, quorum, leader election hoặc failover đa vùng.
- Restart container không giống mất toàn bộ availability zone.
- Container image của một broker không tự mô phỏng mọi giới hạn, quota và hành vi của dịch vụ broker được quản lý.

Do đó, hãy viết rõ phạm vi kết luận. Ví dụ:

- Có thể kết luận ứng dụng xử lý đúng khi database container từ chối kết nối.
- Chưa thể kết luận database cloud có thể failover trong RTO chỉ từ thử nghiệm đó.
- Có thể kết luận consumer chịu được message giao lại trong mô hình broker thử nghiệm.
- Chưa thể kết luận dịch vụ broker production bảo đảm durability nếu chưa kiểm tra cấu hình và loại lưu trữ thực tế.

Kết hợp nhiều cấp môi trường thường cho kết quả tốt: container cho kiểm thử lặp lại nhanh; hạ tầng tạm thời cho kiểm thử tích hợp và thuộc tính nền tảng; môi trường chuyên dụng cho failover hoặc recovery có phạm vi lớn.

## 14. Ma trận chọn môi trường

| Mục tiêu kiểm thử | Môi trường khuyến nghị | Bằng chứng chính |
|---|---|---|
| Timeout và retry khi dependency HTTP chậm | Container stub hoặc service ảo | Trace, latency, retry count và response |
| Cache miss và invalidation | Container cache cùng database | Version nguồn/cache, stale duration và tải nguồn |
| Queue redelivery và idempotency | Broker và consumer container | Event ID, delivery count và side effect |
| Migration và startup readiness | Database container | Health, schema version và smoke check |
| CPU/memory pressure ở một service | Container có resource limit | Saturation, OOM, latency và tỷ lệ lỗi |
| Database replication/failover | Cụm thử nghiệm nhiều node hoặc dịch vụ tương đương | Election timeline, replication lag và commit reconciliation |
| Backup/restore với RPO/RTO | Storage và database thử nghiệm gần production | Restore duration, data point và đối soát |
| Failover đa vùng hoặc cloud quota | Hạ tầng cloud tạm thời hoặc môi trường chuyên dụng | Routing, failover, RTO/RPO và audit |

Chọn môi trường đơn giản nhất có thể chứng minh giả thuyết, nhưng không suy rộng kết quả vượt quá phạm vi môi trường.

## 15. Ví dụ hoàn chỉnh: tạo dependency tạm thời cho checkout

Giả sử mục tiêu là kiểm tra checkout khi payment provider chậm và broker tạm ngừng tiêu thụ. Môi trường thử gồm:

- Database container lưu đơn hàng và outbox.
- Cache container giữ trạng thái tra cứu.
- Broker container nhận sự kiện.
- Payment stub có thể trả chậm hoặc mất response.
- Checkout app và worker.
- Test runner tạo giao dịch có ID duy nhất.

### 15.1. Khởi tạo

1. Tạo network và các container theo cấu hình đã pin.
2. Chờ database, cache và broker readiness.
3. Chạy migration và seed dữ liệu sản phẩm/tồn kho.
4. Nạp mapping cho payment stub.
5. Xác nhận checkout có thể tạo giao dịch thử và đọc trạng thái.
6. Ghi baseline về tỷ lệ thành công, latency, queue age và tài nguyên.

### 15.2. Tạo lỗi

1. Cấu hình payment stub trì hoãn response vượt timeout của checkout.
2. Gửi một nhóm giao dịch thử với idempotency key riêng.
3. Xác minh giao dịch chuyển sang trạng thái cần xác minh khi response không rõ.
4. Tạm dừng consumer trong khi checkout tiếp tục tạo một số đơn hợp lệ theo giới hạn.
5. Theo dõi outbox, broker backlog, queue age và latency checkout.

### 15.3. Phục hồi và đối soát

1. Gỡ độ trễ ở payment stub và tra cứu trạng thái các giao dịch pending.
2. Khởi động lại consumer và quan sát backlog giảm.
3. Xác minh mỗi event ID tạo tối đa một hiệu ứng nghiệp vụ.
4. Kiểm tra cache được invalidation hoặc cập nhật đến version mới.
5. Đối soát đơn hàng, thanh toán, outbox, broker và read model.
6. Ghi thời gian chức năng phục hồi, thời gian xả backlog và thời gian đối soát hoàn tất.
7. Xuất log, metrics, trace và báo cáo trước khi hủy môi trường.

### 15.4. Tiêu chí đạt minh họa

- Không có khoản thanh toán trùng cho một giao dịch logic.
- Không có đơn hàng được xác nhận khi trạng thái tồn kho hoặc thanh toán chưa đủ điều kiện.
- Sự kiện đã commit được lưu và xử lý sau khi broker/consumer phục hồi.
- Queue backlog được xả trong giới hạn thời gian đã đặt.
- Cache hội tụ trong stale limit và không ghi lùi version.
- Các giao dịch và sự kiện thử được đối soát đầy đủ.
- Tất cả mốc thời gian và bằng chứng được lưu trước khi teardown.

## 16. Thu thập bằng chứng và dọn dẹp an toàn

Trước khi hủy môi trường, cần xuất:

- Phiên bản image, cấu hình Compose/IaC và commit ứng dụng.
- Experiment ID, seed và danh sách thực thể thử.
- Log của từng dependency và ứng dụng.
- Metrics về latency, lỗi, CPU, memory, queue depth, event age và retry.
- Trace có correlation ID.
- Snapshot hoặc artifact dữ liệu cần để kiểm tra recovery.
- Timeline fault, impact, mitigation và recovery.
- Kết quả đối soát và kết luận theo tiêu chí đã đặt.

Sau khi lưu bằng chứng:

1. Gỡ fault injection và xác nhận không còn rule mạng hoặc proxy tạm.
2. Dừng ứng dụng và worker.
3. Thu hồi container, network, volume hoặc tài nguyên cloud đúng experiment ID.
4. Xác nhận không còn tài nguyên bị bỏ quên.
5. Kiểm tra pipeline teardown thành công và lưu kết quả.

Không xóa volume trước khi hoàn tất bài test cần restart, backup/restore hoặc đối soát. Không xóa log trước khi xuất artifact. Cleanup cần nhắm đúng tài nguyên của experiment, không dùng lệnh rộng trên môi trường dùng chung.

## 17. Checklist trước khi chạy

- [ ] Mục tiêu kiểm thử và giả thuyết đã xác định.
- [ ] Đã chọn loại môi trường phù hợp với thuộc tính cần chứng minh.
- [ ] Topology chỉ gồm dependency cần thiết và có sơ đồ kết nối.
- [ ] Image, phiên bản, cấu hình và IaC được pin hoặc version hóa.
- [ ] Network, cổng, DNS alias và secret thử nghiệm được kiểm soát.
- [ ] Health check và functional readiness được xác minh.
- [ ] Migration, seed data và experiment ID được chuẩn bị.
- [ ] Các suite chạy song song có resource và dữ liệu riêng.
- [ ] Persistence và vòng đời volume phù hợp với mục tiêu thử nghiệm.
- [ ] Fault injection có phạm vi, thời lượng, điều kiện dừng và cách gỡ.
- [ ] Log, metrics, trace và dữ liệu đối soát đã sẵn sàng.
- [ ] Giới hạn mô phỏng của container hoặc hạ tầng tạm được ghi rõ.
- [ ] Có timeout cho startup, test, recovery và cleanup.
- [ ] Bằng chứng được xuất trước khi hủy tài nguyên.
- [ ] Teardown xác nhận đã thu hồi đúng tài nguyên thử nghiệm.

Container và hạ tầng tạm thời tạo nền tảng có thể tái lập để kiểm tra dependency trong điều kiện kiểm soát. Độ tin cậy của môi trường phụ thuộc vào topology, phiên bản, readiness, dữ liệu, persistence và vòng đời được định nghĩa rõ. Khi chọn đúng cấp mô phỏng, thu thập đủ bằng chứng và ghi rõ giới hạn, nhóm có thể tái hiện lỗi, so sánh hành vi qua nhiều lần chạy và đánh giá khả năng phục hồi mà không nhầm kết quả của môi trường thử với bảo đảm của production.
