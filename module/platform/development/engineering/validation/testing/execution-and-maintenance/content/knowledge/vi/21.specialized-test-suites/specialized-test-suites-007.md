# Tránh để các bộ kiểm thử tranh chấp môi trường hoặc dữ liệu

Trong CI/CD, nhiều bộ kiểm thử có thể chạy cùng lúc và dùng chung database, account, queue, thư mục, port hoặc môi trường staging. Khi một suite thay đổi trạng thái mà suite khác đang sử dụng, kết quả có thể sai lệch, timeout hoặc fail ngẫu nhiên.

Hiện tượng này gọi là resource contention hoặc test interference. Cần xác định suite nào được dùng tài nguyên nào, trong thời gian nào, với phạm vi chia sẻ nào và ai có quyền dọn dẹp.

## 1. Tranh chấp giữa các bộ kiểm thử

Tranh chấp xảy ra khi hai hay nhiều suite cùng sử dụng một tài nguyên có trạng thái thay đổi nhưng không có cơ chế cô lập hoặc điều phối phù hợp.

Ví dụ:

- API regression và migration test cùng sử dụng một database/schema; migration thay đổi bảng trong khi regression đang chạy.
- Hai UI suite đăng nhập bằng cùng một tài khoản; suite thứ nhất đăng xuất hoặc thay đổi giỏ hàng của suite thứ hai.
- Hai worker khởi động mock server trên cùng một port cố định.
- Integration test và performance test dùng chung queue; consumer của suite này lấy message của suite kia.
- Hai suite cùng tạo file có tên cố định trong một thư mục download.

Tranh chấp có thể khiến test đọc nhầm dữ liệu, nhận response không thuộc request của mình, kiểm tra trạng thái đã bị suite khác thay đổi hoặc đưa ra kết luận hiệu năng không chính xác.

## 2. Dấu hiệu nhận diện

| Dấu hiệu | Khả năng tranh chấp | Bằng chứng nên thu thập |
| --- | --- | --- |
| Test pass khi chạy riêng nhưng fail khi chạy cả pipeline | Shared data hoặc resource contention | Suite/job chạy đồng thời, run ID, resource identifier |
| Fail thay đổi theo thứ tự suite | Cleanup hoặc state mutation ảnh hưởng suite sau | Execution timeline, test order, audit log |
| Duplicate key hoặc record biến mất | Nhiều suite dùng chung namespace dữ liệu | SQL log, tenant/schema, record owner |
| Port đã được sử dụng | Nhiều worker bind cùng endpoint | Process ID, port mapping, startup log |
| Message bị xử lý bởi suite khác | Queue/topic/group dùng chung | Message ID, consumer group, correlation ID |
| UI test bị đăng xuất hoặc thấy dữ liệu lạ | Account, cookie hoặc browser profile dùng chung | Account ID, session ID, profile path |
| Timeout tăng khi nhiều suite chạy | CPU, RAM, DB pool, Grid hoặc service bị quá tải | Resource metrics và concurrency timeline |
| File report hoặc screenshot bị ghi đè | Artifact path không có namespace | Worker ID, file path, timestamp |

Để xác nhận, chạy từng suite riêng trong cùng môi trường, sau đó chạy đồng thời theo từng cặp có nghi vấn. Giữ nguyên commit, dữ liệu nền và cấu hình; chỉ thay đổi việc có hay không có suite đối chứng.

## 3. Phân loại tài nguyên có thể bị tranh chấp

| Nhóm | Ví dụ | Kiểu tranh chấp |
| --- | --- | --- |
| Compute | CPU, RAM, disk I/O, thread, process | Quá tải, scheduler chậm, timeout |
| Database | Database, schema, table, row, sequence, connection pool | Ghi đè dữ liệu, lock, migration xung đột |
| Identity | User, account, tenant, session, API credential | Đăng xuất, thay đổi quyền, trạng thái dùng chung |
| Browser/device | WebDriver session, profile, download path, device slot | Tab/cookie lẫn nhau, thiếu slot |
| Network | TCP port, proxy, DNS alias, mock endpoint | Bind conflict, route sai, response nhầm |
| Messaging | Queue, topic, consumer group, subscription | Consumer lấy message của suite khác |
| Filesystem | Temp file, report, screenshot, upload/download | Ghi đè, xóa nhầm, đọc file chưa hoàn tất |
| Service state | Cache, feature flag, rate limit, test stub | Suite khác làm thay đổi behavior |
| External sandbox | Payment sandbox, email inbox, cloud bucket | Dữ liệu trùng, quota hoặc trạng thái dùng chung |

Mỗi tài nguyên cần chính sách: dùng riêng, chia sẻ chỉ đọc, chia sẻ có khóa, cấp phát theo lease hoặc quản trị như dịch vụ dùng chung có quota.

## 4. Xác định ranh giới cô lập

| Phạm vi | Ví dụ | Mức cô lập |
| --- | --- | --- |
| Per test | Fixture và record riêng cho từng test case | Cao với dữ liệu test |
| Per test class | Database schema hoặc server dùng cho một class | Cô lập trong nhóm test |
| Per worker | Namespace, account hoặc browser profile riêng | Phù hợp với parallel execution |
| Per suite | Database/schema riêng cho một bộ kiểm thử | Tách các suite khỏi nhau |
| Per run | Environment và dataset riêng cho một lần CI run | Tái lập tốt, chi phí cao hơn |
| Shared environment | Một staging/database được nhiều suite dùng chung | Cần lease, lock, quota và lịch chạy |

Không cần tạo toàn bộ hạ tầng mới cho mọi test. Unit test có thể dùng object/fake riêng; integration test có thể dùng container hoặc schema riêng; UI test có thể dùng account và browser session riêng; performance test thường cần environment dành riêng để kết quả tải không bị nhiễu.

Phạm vi cô lập phải bao phủ tất cả trạng thái mà test có thể thay đổi. Tạo database riêng nhưng vẫn dùng chung account, queue hoặc cache có thể chưa đủ.

## 5. Namespace theo run, suite và worker

Khi tài nguyên không thể tạo riêng hoàn toàn, hãy đặt tên và phân vùng dữ liệu để nhiều suite không ghi đè nhau.

~~~text
environment / pipeline / run_id / suite_id / worker_id / test_id
~~~

Ví dụ:

~~~text
staging / nightly / run-8421 / api-regression / worker-03 / ORDER-014
~~~

Namespace nên có định dạng ổn định, giới hạn độ dài/ký tự, được tạo từ ID duy nhất của pipeline/run và truy ngược được tới suite/worker/test. Không chứa secret, email thật hoặc dữ liệu cá nhân. Đưa namespace vào log và artifact metadata; quy định TTL và cleanup theo owner.

Không dùng một giá trị cố định như test-user-1 hoặc order-100 cho mọi pipeline nếu nhiều run có thể hoạt động đồng thời. Nếu cần dữ liệu seed cố định, đặt nó trong database/schema riêng hoặc bảo đảm test chỉ đọc.

## 6. Cô lập database

| Chiến lược | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Database riêng | Mỗi run hoặc suite có database độc lập | Cần cô lập mạnh, tài nguyên cho phép |
| Schema riêng | Mỗi run/worker dùng schema riêng trong cùng database | Chia sẻ server nhưng tách object |
| Tenant riêng | Dữ liệu phân vùng theo tenant ID | Ứng dụng hỗ trợ multi-tenant |
| Namespace theo record | Mỗi test tạo ID riêng và truy vấn theo ID | Test nhỏ, database dùng chung |
| Transaction rollback | Thao tác test nằm trong transaction được rollback | Test đồng bộ, không side effect ngoài transaction |
| Snapshot/restore | Mỗi suite bắt đầu từ snapshot dữ liệu xác định | Dataset lớn hoặc trạng thái nền phức tạp |

Unit/repository test có thể dùng database in-memory hoặc container riêng. Integration test có thể dùng Testcontainers hoặc schema riêng theo worker. Migration test cần schema/database riêng vì thay đổi cấu trúc. End-to-end test cần namespace nghiệp vụ. Performance test nên dùng database được chuẩn bị riêng để tránh tải và dữ liệu từ suite khác làm sai kết quả.

### Giới hạn của transaction rollback

Rollback chỉ khôi phục những thay đổi nằm trong transaction đó. Nó không tự hoàn tác email đã gửi, message đã publish, file đã ghi, HTTP call tới service khác hoặc thao tác chạy trên connection khác. Nếu test gọi service bất đồng bộ, transaction của test có thể kết thúc trước khi worker xử lý. Cần xác định transaction scope và side effect nằm ngoài transaction.

## 7. Cô lập account, tenant và session

Tài khoản dùng chung có thể tạo tranh chấp khó nhận biết: suite này đổi password, cập nhật profile, thay role, thêm sản phẩm vào cart hoặc kết thúc session trong lúc suite khác đang kiểm tra.

Biện pháp:

- Tạo account riêng theo suite hoặc worker khi có thể.
- Dùng tenant riêng cho mỗi run nếu hệ thống hỗ trợ.
- Phân biệt account chỉ đọc với account có quyền thay đổi dữ liệu.
- Tạo session mới cho mỗi test flow và cleanup session theo owner.
- Không chia sẻ cookie jar hoặc browser profile giữa worker.
- Ghi account reference đã mask vào report để truy vết.
- Quản lý quota và giới hạn số account được tạo.

Nếu chỉ có một tài khoản đặc biệt, coi nó là tài nguyên độc quyền: cấp lease cho một suite trong một khoảng thời gian và không cho suite khác dùng đồng thời.

## 8. Cô lập browser và thiết bị

Browser session chứa trạng thái mutable: tab, URL, cookie, local storage, cache, permission, download và focus. Không chia sẻ một WebDriver instance hoặc browser profile cho các suite chạy đồng thời.

Nên cấp phát một WebDriver session cho mỗi test/worker theo thiết kế, user data directory riêng cho mỗi browser process, download directory riêng theo run/worker/test, device slot riêng trên device farm, account/tenant riêng cho flow có thay đổi trạng thái và artifact path có run ID/test ID.

Với Selenium Grid hoặc dịch vụ browser cloud, theo dõi số slot, queue time, session ID và timeout. Hai suite có thể không ghi đè cùng session nhưng vẫn tranh chấp capacity của Grid. Khi hết slot, job chờ lâu hoặc timeout trước khi browser được cấp.

Nếu tái sử dụng browser session để tiết kiệm thời gian, chỉ tái sử dụng trong phạm vi đã xác định và reset đầy đủ trạng thái giữa các test. Không tái sử dụng profile mutable giữa các suite độc lập.

## 9. Cô lập file và artifact

Các file tạm và report thường bị ghi đè vì nhiều suite dùng tên giống nhau như output.json, screenshot.png hoặc downloaded.csv.

~~~text
artifacts/
  run-8421/
    api-regression/
      worker-01/
        report.xml
        logs/
    ui-regression/
      worker-02/
        screenshot/
        downloads/
~~~

Mỗi run/suite/worker cần thư mục output riêng. Tên file có test ID hoặc attempt ID nếu có nhiều lần chạy. Không dùng wildcard cleanup ở thư mục cha có thể chứa artifact của suite khác. Chỉ xóa file do test hiện tại tạo hoặc thư mục được cấp riêng. Chờ download hoàn tất trước khi đọc file và ghi metadata owner/run ID.

Không dùng một thư mục temp chung rồi xóa toàn bộ khi teardown. Worker kết thúc sớm có thể xóa file mà suite khác vẫn đang đọc.

## 10. Cô lập port, mock server và network endpoint

Test server thường dùng port cố định như 8080 hoặc 9090. Khi nhiều worker khởi động cùng lúc, chỉ một process bind được port; process còn lại có thể fail hoặc vô tình gọi vào server của worker khác.

Ưu tiên dùng port động do OS cấp, lấy port thực tế sau khi server khởi động, gắn endpoint vào test context, tạo container/network namespace riêng khi cần, dùng service registry/port allocator nếu endpoint được chia sẻ và giải phóng port trong teardown theo owner.

Port động chỉ giải quyết xung đột bind trong host. Nếu test cần endpoint cố định được nhiều hệ thống gọi tới, cần cơ chế đăng ký và cấp phát endpoint có quản lý.

## 11. Cô lập queue, topic và message consumer

Nếu nhiều suite cùng consume một queue hoặc topic, một consumer có thể lấy message do suite khác tạo. Suite gửi message có thể không nhận được kết quả mong đợi; suite nhận message có thể xử lý payload không thuộc test của nó.

Các lựa chọn:

- Queue/topic riêng theo suite hoặc run.
- Consumer group riêng khi semantics của broker cho phép.
- Routing key hoặc tenant namespace riêng.
- Correlation ID và event ID riêng cho mỗi test flow.
- Message filter theo run/test ID ở test harness nếu phù hợp.
- Dead-letter queue và cleanup có scope.

Không chỉ dựa vào correlation ID để cô lập nếu consumer vẫn nhận và ack mọi message trên một queue chung. Correlation ID giúp phân loại và truy vết; nó không tự ngăn consumer lấy message của suite khác.

## 12. Điều phối tài nguyên bằng lease, lock và semaphore

Có tài nguyên không thể nhân bản dễ dàng: một thiết bị phần cứng, một staging duy nhất, một tài khoản admin đặc biệt hoặc một thiết bị mobile có giới hạn slot. Khi đó cần điều phối quyền sử dụng.

### Resource lease

Lease là quyền sử dụng tài nguyên trong một khoảng thời gian có giới hạn. Một lease nên chứa resource_id, owner_id, lease_id, acquired_at, expires_at, heartbeat/renewal policy và trạng thái release/revoke.

Quy trình:

1. Suite yêu cầu tài nguyên theo resource type và capacity.
2. Scheduler kiểm tra tài nguyên còn trống.
3. Scheduler cấp lease cho owner cụ thể.
4. Worker gia hạn lease theo heartbeat nếu vẫn cần tài nguyên.
5. Khi hoàn tất, worker release lease.
6. Nếu worker mất kết nối, lease hết hạn sau grace period và tài nguyên được thu hồi theo policy.

Không chỉ dựa vào timeout ngắn để thu hồi lease vì worker chậm có thể vẫn đang sử dụng tài nguyên. Với tài nguyên có side effect, cần fencing token hoặc generation number để chủ cũ không tiếp tục ghi sau khi lease đã được cấp cho chủ mới.

### Lock và semaphore

Lock phù hợp khi cần bảo vệ critical section hoặc tài nguyên chỉ cho một suite dùng tại một thời điểm. Lock phải có owner, timeout, cách release khi crash và cơ chế tránh deadlock. Lock trong JVM chỉ bảo vệ thread trong process đó; nhiều runner cần distributed lock hoặc scheduler tập trung.

Semaphore phù hợp khi tài nguyên có số slot hữu hạn, ví dụ tối đa năm browser session. Queue/scheduler phù hợp khi nhiều suite có thể chờ tới lượt.

Lease phù hợp với tài nguyên có thời gian sử dụng dài và cần heartbeat/renewal; lock phù hợp với vùng thao tác ngắn hoặc loại trừ lẫn nhau.

## 13. Quản lý quota và tải trên môi trường dùng chung

Không phải mọi tranh chấp đều do ghi đè state. Một số suite chỉ tiêu thụ quá nhiều capacity: CPU, RAM, connection pool, browser slot, API rate limit hoặc database IOPS.

Nên đặt quota theo suite: số worker tối đa, database connection tối đa, browser/device session tối đa, request rate/concurrency tới service ngoài, CPU/RAM limit, thời gian chạy, số account/tenant được tạo và dung lượng artifact/retention.

Performance/load test nên chạy trên môi trường dành riêng hoặc trong cửa sổ đã điều phối. Nếu chạy đồng thời với functional regression trên cùng service, tải tạo ra có thể làm timeout và tạo false failure. Nếu buộc phải dùng chung, ghi nhận tải nền và giới hạn concurrency để diễn giải kết quả đúng.

## 14. Môi trường ephemeral và container hóa

Ephemeral environment là môi trường được tạo cho một run hoặc suite, tồn tại trong thời gian ngắn rồi bị hủy. Nó giúp giảm shared state và tăng khả năng tái lập.

Ví dụ: database container theo run; service dependencies bằng Docker Compose/Testcontainers; namespace Kubernetes riêng cho pipeline; schema/tenant riêng trong database server dùng chung; mock server và queue riêng trong test harness.

Ưu điểm là trạng thái ban đầu được kiểm soát, suite ít ảnh hưởng lẫn nhau, có thể gắn version image/config vào report và cleanup theo lifecycle của run. Giới hạn là tốn thời gian tạo môi trường, cần quota/quyền cloud/container, external service thật vẫn có thể là shared resource và snapshot/seed lớn có thể tốn dung lượng.

Không phải mọi test đều cần full environment mới. Có thể kết hợp unit test dùng fake, integration test dùng container, UI suite dùng tenant riêng và performance suite dùng staging chuyên dụng.

## 15. Setup và cleanup theo ownership

Mỗi suite nên biết chính xác tài nguyên nào do mình tạo và được phép xóa. Ownership phải được ghi lại thay vì suy đoán theo tên hoặc thời gian.

Quy trình:

1. Sinh run ID và suite ID.
2. Cấp namespace/resource lease.
3. Tạo fixture, account, schema, queue, file path hoặc browser profile.
4. Gắn owner metadata vào resource nếu hệ thống hỗ trợ.
5. Chạy test và ghi resource ID vào report.
6. Thu thập log/artifact trước khi cleanup.
7. Xóa đúng resource thuộc owner.
8. Release lease và ghi cleanup outcome.
9. Chạy janitor định kỳ để xử lý resource orphan đã hết TTL.

Cleanup cần idempotent: gọi nhiều lần không làm hỏng tài nguyên khác. Nếu resource đã bị xóa, thao tác cleanup có thể kết thúc an toàn. Nếu owner không khớp, cleanup phải từ chối thay vì xóa.

~~~text
owner = { run_id, suite_id, worker_id }
namespace = create_namespace(owner)

try:
    resources = provision_test_resources(namespace)
    attach_owner_metadata(resources, owner)
    execute_suite(resources)
finally:
    collect_evidence(resources, owner)
    delete_only_resources_owned_by(resources, owner)
    release_leases(owner)
~~~

Nếu process bị kill trước finally, janitor có thể dọn resource hết TTL dựa trên owner metadata và lease state. Không dùng janitor để xóa mọi resource có prefix chung nếu prefix đó có thể thuộc run còn hoạt động.

## 16. Chống cleanup race và resource orphan

Cleanup race xảy ra khi một suite bắt đầu dọn tài nguyên trong lúc suite khác vẫn đang sử dụng. Điều này thường do namespace dùng chung hoặc owner không được kiểm tra.

Để tránh:

- Không dùng chung namespace mutable giữa các suite độc lập.
- Chỉ cleanup resource có owner ID trùng với run/suite hiện tại.
- Kiểm tra lease còn hiệu lực trước khi xóa.
- Dùng TTL có grace period phù hợp với thời gian chạy thực tế.
- Không cleanup dựa duy nhất vào tên resource hoặc timestamp cũ.
- Ghi cleanup request/result và resource IDs vào log.
- Nếu resource có nhiều consumer, chờ tất cả owner release hoặc dùng reference count.

Resource orphan là tài nguyên còn tồn tại sau khi suite kết thúc bất thường. Dùng TTL và janitor có kiểm soát để thu hồi. Trước khi xóa, xác minh không có lease/heartbeat đang hoạt động và áp dụng policy bảo vệ dữ liệu cần giữ để điều tra.

## 17. Tích hợp quy tắc cô lập vào CI/CD

Pipeline cần coi resource provisioning và cleanup là một phần của lifecycle, không phải script phụ tùy chọn.

~~~mermaid
flowchart TD
    A[Create test run] --> B[Allocate namespace and leases]
    B --> C[Provision environment and data]
    C --> D[Readiness and ownership checks]
    D --> E[Run assigned test suites]
    E --> F[Collect reports and evidence]
    F --> G[Cleanup owned resources]
    G --> H[Release leases]
    H --> I[Publish final run summary]
    D -->|Not ready| X[Mark blocked and retain diagnostics]
    E -->|Worker lost| Y[Record attempt and apply retry policy]
    Y --> F
~~~

Trước khi chạy, tạo run ID, namespace, resource lease và environment manifest. Khi chạy, truyền owner/run ID vào mọi suite và log. Khi report, gắn resource references và environment version. Khi kết thúc, thu thập evidence rồi cleanup đúng owner. Sau run, xác nhận lease được release và resource được dọn. Theo lịch, phát hiện orphan và quota leak.

Nếu một suite không lấy được resource lease, pipeline nên đánh dấu BLOCKED/QUEUED theo policy thay vì chạy trên tài nguyên chưa được cấp quyền.

## 18. Ví dụ: API regression và migration test cùng dùng database

Giả sử API regression đang xác minh luồng tạo đơn, còn migration test cần thay đổi schema. Cả hai dùng database staging và schema public.

Rủi ro gồm migration rename/drop column trong khi API test đang query, migration truncate dữ liệu test, API test tạo record trong lúc migration reset sequence hoặc teardown của migration xóa dữ liệu do API suite tạo.

Thiết kế tốt hơn:

1. Tạo schema riêng theo run cho API regression.
2. Migration test tạo database/schema ephemeral từ snapshot.
3. Nếu cần xác minh migration trên schema dùng chung, cấp lease độc quyền và tạm ngăn suite khác dùng schema đó.
4. Ghi schema version và migration revision trong report.
5. Cleanup theo owner; không reset schema chung trong lúc suite khác còn lease.

Nếu mục tiêu là kiểm tra upgrade trên dữ liệu đại diện, tạo snapshot riêng có version và dữ liệu đã được mask. Không dùng database live của regression suite làm fixture migration.

## 19. Ví dụ: nhiều UI suite dùng chung tài khoản

Hai UI suite chạy song song bằng cùng account. Suite A thêm sản phẩm vào cart; suite B kiểm tra cart trống. Suite B có thể fail dù ứng dụng hoạt động đúng.

Giải pháp là cấp account riêng theo suite/worker; nếu không thể nhân bản, cấp lease độc quyền; dùng cart/session namespace riêng nếu ứng dụng hỗ trợ; chỉ xóa cart trong account do suite sở hữu; tạo browser profile riêng và không chia sẻ cookie; ghi account reference đã mask, session ID và owner vào evidence.

Chỉ tạo browser session mới là chưa đủ nếu backend account vẫn dùng chung trạng thái cart.

## 20. Ví dụ: performance suite ảnh hưởng functional suite

Performance suite tạo hàng nghìn request tới staging trong khi functional suite đang chạy smoke test. Functional suite bắt đầu timeout; performance report lại có kết quả thấp hơn do job khác cũng tiêu thụ CPU và connection.

Có thể dùng environment riêng cho load test, lập lịch vào maintenance window, đặt quota/concurrency limit, theo dõi tải nền và dependency latency, ghi nhận các suite khác đang chạy. Không so sánh performance run nếu điều kiện tải nền khác nhau mà không nêu rõ.

Nếu không thể tránh dùng chung, xem kết quả là phép đo trong môi trường có tải hỗn hợp, không diễn giải như benchmark cô lập.

## 21. Resource manifest

Manifest giúp biết run đã yêu cầu và nhận được những tài nguyên nào:

~~~yaml
run_id: ci-8421
suite_id: api-regression
worker_id: worker-03
environment:
  image: api-test-env:2026.12
  database:
    engine: postgres
    version: pinned-version
    schema: test_ci8421_api_worker03
  messaging:
    queue: api-regression-ci8421-worker03
  browser:
    profile: null
resources:
  owner_id: ci-8421-api-regression-worker03
  lease_ids:
    - lease-db-schema-003
    - lease-api-sandbox-011
  expires_at: 2026-12-11T06:00:00Z
cleanup:
  policy: owner-only
  ttl_hours: 8
~~~

Đây là ví dụ minh họa. Không đưa password, token, private endpoint hoặc dữ liệu cá nhân vào manifest. Secret chỉ nên được tham chiếu từ secret manager theo quyền của job.

## 22. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng chung record ID cho mọi suite | Ghi đè hoặc xóa dữ liệu lẫn nhau | Namespace theo run/suite/worker |
| Mỗi suite tự reset database chung | Suite khác mất dữ liệu giữa chừng | DB/schema riêng hoặc lease độc quyền |
| Chỉ cô lập browser, không cô lập account | Backend state vẫn bị chia sẻ | Account/tenant riêng hoặc lease |
| Dùng port cố định | Worker khởi động đồng thời bị bind conflict | Port động hoặc allocator |
| Chỉ thêm correlation ID cho queue chung | Consumer vẫn có thể lấy message của suite khác | Queue/routing/subscription isolation |
| Dùng chung thư mục artifact | Screenshot/report bị ghi đè | Output path có run/suite/worker ID |
| Cleanup theo prefix quá rộng | Xóa nhầm resource suite khác | Owner metadata và owner-only cleanup |
| TTL quá ngắn | Thu hồi resource khi suite vẫn chạy | Lease renewal và grace period |
| Không release lease khi hoàn tất | Tài nguyên bị giữ và suite khác phải chờ | Release trong teardown và janitor |
| Chạy load test cùng functional test mà không ghi nhận | Timeout và benchmark sai lệch | Environment riêng hoặc lịch/quota |

## 23. Checklist trước khi chạy nhiều suite đồng thời

- [ ] Đã lập danh mục database, account, browser, port, queue, file, cache và service dùng chung.
- [ ] Mỗi tài nguyên có chính sách share, isolate, lock hoặc lease.
- [ ] Run, suite, worker và test có định danh/namespace phù hợp.
- [ ] Dữ liệu test không dùng chung ID mutable giữa các suite độc lập.
- [ ] Database/schema hoặc tenant được cô lập; transaction rollback không bị xem là giải pháp cho mọi side effect.
- [ ] Browser session, profile, download path và device slot được cấp phát đúng.
- [ ] Queue/topic có routing hoặc subscription isolation; correlation ID được dùng cho truy vết.
- [ ] Port và mock endpoint không bị hard-code trùng giữa worker.
- [ ] CPU, RAM, connection pool, Grid slot và rate limit có quota.
- [ ] Lease có owner, expiry, heartbeat/renewal và release policy.
- [ ] Cleanup chỉ xóa resource do suite hiện tại sở hữu.
- [ ] Janitor có TTL, grace period và kiểm tra lease trước khi thu hồi orphan.
- [ ] Report lưu run/suite/worker ID, environment manifest và resource references.
- [ ] Performance suite không gây nhiễu benchmark hoặc functional suite ngoài kế hoạch.
- [ ] Có kiểm thử xác nhận hai suite chạy đồng thời không làm thay đổi kết quả của nhau.

## 24. Kiểm chứng khả năng chạy đồng thời mà không can thiệp lẫn nhau

Sau khi thiết kế cô lập, cần xác minh bằng một bài kiểm tra interference có chủ đích:

1. Chọn hai suite đại diện có nguy cơ chia sẻ tài nguyên.
2. Chạy từng suite riêng để lấy baseline.
3. Chạy hai suite đồng thời với cùng commit và dữ liệu được phân vùng theo policy.
4. Theo dõi resource owner, database record, queue message, account/session, file và port.
5. So sánh test outcome, thời gian và log với baseline.
6. Xác minh cleanup của suite A không xóa resource của suite B.
7. Lặp lại với nhiều worker hoặc run đồng thời hơn trong giới hạn quota.

Nếu kết quả thay đổi, hãy xác định đó là lỗi cô lập dữ liệu, tranh chấp capacity hay defect sản phẩm. Kiểm thử interference cần được chạy lại khi thay đổi scheduler, namespace format, resource provisioning hoặc cleanup logic.

Tránh để các bộ kiểm thử tranh chấp môi trường hoặc dữ liệu đòi hỏi xác định rõ tài nguyên nào được chia sẻ và ai sở hữu chúng. Namespace theo run/suite/worker, database và account riêng, browser/file/port/queue isolation, lease cho tài nguyên độc quyền, quota cho tài nguyên hữu hạn và cleanup theo owner giúp các suite hoạt động độc lập hơn. Khi pipeline ghi lại resource manifest và có bài kiểm tra interference, nhóm có thể chạy nhiều suite đồng thời mà vẫn giữ kết quả đáng tin cậy, có thể tái lập và truy vết.
