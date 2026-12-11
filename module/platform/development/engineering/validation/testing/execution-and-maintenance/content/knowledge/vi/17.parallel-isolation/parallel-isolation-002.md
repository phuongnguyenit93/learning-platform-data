# Chọn mức song song theo tài nguyên và loại test

Chạy test song song có thể rút ngắn thời gian feedback, tăng mức sử dụng runner và giúp pipeline hoàn thành nhiều kiểm tra trong cùng một khoảng thời gian. Tuy nhiên, tăng số worker không đồng nghĩa thời gian chạy sẽ giảm tương ứng. Khi CPU, bộ nhớ, database connection pool, browser slot hoặc dịch vụ dùng chung đã bão hòa, thêm worker có thể làm toàn bộ suite chậm hơn và tăng flaky test.

**Chọn mức song song theo tài nguyên và loại test** là quyết định số lượng test được thực thi đồng thời, phạm vi chia việc và cách cô lập tài nguyên dựa trên đặc điểm của từng nhóm test. Mức song song phù hợp cần cân bằng throughput, thời gian hoàn thành, độ ổn định, chi phí runner và khả năng điều tra lỗi.

Bài học này hướng dẫn cách phân loại test theo mức tiêu thụ tài nguyên, xác định giới hạn đồng thời, chọn cấp độ parallelism trong Maven, Gradle và browser automation, cô lập dữ liệu và tài nguyên dùng chung, rồi điều chỉnh mức worker dựa trên số liệu thực tế.

Sau bài học, người học có thể:

- Phân biệt parallelism ở cấp test method, class, process, module, shard và browser worker.
- Ước lượng giới hạn song song từ CPU, RAM, connection pool, browser slot và rate limit.
- Chọn chiến lược riêng cho unit, integration, API, UI và async test.
- Cấu hình mức song song trong Maven Surefire/Failsafe, Gradle, JUnit và Playwright.
- Tránh nhân chồng số worker giữa build tool, test framework và CI.
- Cô lập test data, database, file, port, queue và tài khoản dùng chung.
- Nhận diện contention, race condition, deadlock và flaky test do chạy đồng thời.
- Tăng worker theo từng bước và đo throughput, latency, failure rate.
- Xác định test cần chạy tuần tự và quản lý nhóm serial có kiểm soát.
- Lưu cấu hình, metadata và bằng chứng để có thể tái lập kết quả CI.

## 1. Parallelism trong test suite là gì?

Parallelism là khả năng thực thi nhiều đơn vị công việc cùng thời điểm. Trong test suite, đơn vị đó có thể là test method, test class, JVM process, module, browser worker hoặc shard trong CI.

Mục tiêu thường là giảm wall-clock time: thời gian thực tế từ lúc bắt đầu tới khi toàn bộ suite kết thúc. Tổng CPU time có thể không giảm; đôi khi tăng do context switching, khởi tạo process và contention.

### 1.1. Phân biệt parallelism và concurrency

Hai khái niệm thường được dùng gần nhau:

- **Concurrency:** nhiều công việc cùng tiến triển trong một khoảng thời gian; chúng có thể luân phiên trên cùng CPU.
- **Parallelism:** nhiều công việc thực sự chạy đồng thời trên các core hoặc worker khác nhau.

Một test suite có thể concurrent nhưng không chạy song song thực sự nếu runner chỉ có một CPU core được cấp. Với I/O-bound test, nhiều worker vẫn có thể tiến triển tốt vì một số worker chờ network hoặc database trong khi worker khác tiếp tục.

### 1.2. Parallelism không tự tạo ra isolation

Chạy hai test đồng thời chỉ an toàn khi chúng không gây xung đột trên trạng thái dùng chung hoặc đã có cơ chế đồng bộ phù hợp.

Ví dụ:

- Test A tạo order `ORD-100`.
- Test B cũng dùng `ORD-100`.
- Test A cleanup order khi test B còn đang assertion.
- Test B thất bại dù logic sản phẩm đúng.

Vấn đề ở đây là dữ liệu dùng chung, không phải số worker. Trước khi tăng parallelism, cần xác định test nào độc lập và tài nguyên nào cần cô lập.

### 1.3. Wall-clock time và throughput

Giả sử 100 test mỗi test chạy 10 giây:

- Tuần tự lý tưởng: khoảng 1.000 giây.
- 4 worker lý tưởng: khoảng 250 giây.
- 8 worker lý tưởng: khoảng 125 giây.

Đây chỉ là giới hạn lý tưởng khi thời gian mỗi test tương đương và không có overhead hoặc contention. Thực tế có thể chậm hơn vì startup, database lock, network, queue và tài nguyên bị chia sẻ.

## 2. Các cấp độ chạy song song

Không phải mọi hệ thống build đều điều khiển parallelism ở cùng một tầng. Cần biết mỗi tầng tạo thêm bao nhiêu worker.

| Cấp độ | Đơn vị chạy đồng thời | Ví dụ | Điểm cần lưu ý |
|---|---|---|---|
| Test method | Nhiều method trong cùng test class | JUnit parallel execution | Shared field và lifecycle có thể xung đột |
| Test class | Nhiều class cùng chạy | JUnit/TestNG class parallelism | Static state và shared fixture |
| Test process | Nhiều JVM hoặc worker process | Maven fork, Gradle Test worker | Tốn RAM và thời gian startup |
| Module/project | Nhiều module cùng build | Maven reactor, Gradle parallel projects | Dependency và resource dùng chung |
| CI shard | Suite chia thành nhiều job | 4 CI jobs chạy từng nhóm test | Cần phân phối thời lượng và cô lập môi trường |
| Browser worker | Nhiều browser context/session | Playwright workers, Selenium Grid | Browser tốn CPU/RAM và session slot |
| Distributed worker | Nhiều runner hoặc agent | Test farm | Cần quản lý dữ liệu và hạ tầng dùng chung |

### 2.1. Parallelism trong cùng process

Framework có thể chạy nhiều test method hoặc class trên các thread trong cùng JVM. Cách này tránh chi phí tạo nhiều JVM nhưng đòi hỏi code test và fixture thread-safe.

Cần xem xét:

- Static mutable fields.
- Singleton bean có trạng thái mutable.
- Shared mock hoặc test server.
- File path cố định.
- In-memory database dùng chung.
- Test lifecycle tạo và xóa cùng fixture.

### 2.2. Parallelism bằng nhiều process

Build tool có thể khởi chạy nhiều JVM/process để chạy test. Mỗi process có heap và static state riêng, giúp giảm một số xung đột trong memory. Tuy nhiên, chúng vẫn có thể chia sẻ database, filesystem, port, queue, browser grid và external API.

Tách process không đồng nghĩa cô lập toàn bộ môi trường.

### 2.3. Parallelism ở cấp CI shard

CI có thể chia suite thành nhiều job độc lập. Mỗi job nhận một phần test dựa trên tag, file list, package hoặc lịch sử duration.

Shard hữu ích khi một runner không đủ CPU/RAM hoặc suite quá lớn. Nhưng nếu mỗi job dùng chung một database hoặc account, các shard vẫn có thể xung đột. Cần namespace dữ liệu theo run và shard.

### 2.4. Parallelism lồng nhau

Một pipeline có thể đồng thời bật:

- 3 CI jobs.
- Mỗi job chạy 2 Maven forks.
- Mỗi fork chạy 4 test threads.

Tổng số test có khả năng chạy đồng thời có thể lên tới 24, chưa kể module/task parallelism. Nếu mỗi test lại mở browser hoặc gọi nhiều API, tải thực tế còn cao hơn.

Hãy lập sơ đồ các tầng worker trước khi tăng bất kỳ con số nào.

## 3. Phân loại test theo tài nguyên

Các nhóm test có đặc tính tài nguyên khác nhau. Một mức worker phù hợp cho unit test có thể quá cao cho browser test hoặc integration test dùng chung database.

| Loại test | Tài nguyên chính | Đặc điểm | Chiến lược thường phù hợp |
|---|---|---|---|
| Unit test thuần | CPU, heap nhỏ | Nhanh, ít I/O, ít trạng thái ngoài | Parallelism cao nếu test độc lập |
| Component test | CPU, process, local service | Có fixture và dependency giả lập | Parallel theo class/process sau khi cô lập fixture |
| Database integration | DB connections, locks, I/O | Có thể contention và transaction | Parallel vừa phải, dữ liệu/schema riêng |
| API integration | Network, DB pool, service quota | I/O-bound, có thể gọi dependency | Parallel theo rate limit và connection budget |
| Browser UI | CPU, RAM, browser session | Nặng, khởi tạo chậm | Worker giới hạn theo runner/Grid capacity |
| Async/message test | Queue, worker, DB, timing | Eventual consistency, consumer dùng chung | Parallel theo queue/namespace và correlation ID |
| Performance/load test | CPU, network, target capacity | Tạo tải có chủ đích | Điều khiển bằng load profile riêng, không dùng worker mặc định của suite |
| Test phụ thuộc trạng thái toàn cục | Shared account, singleton, global config | Dễ xung đột | Serial hoặc lock có phạm vi rõ |

### 3.1. Unit test

Unit test thuần thường phù hợp với mức song song cao vì không cần database hoặc browser. Tuy vậy, unit test vẫn có thể không thread-safe nếu:

- Sửa system property.
- Thay đổi default locale/timezone.
- Ghi vào file cố định.
- Sử dụng static mutable cache.
- Mock object được chia sẻ giữa test.
- Thay đổi global clock hoặc environment abstraction.

Đừng đánh giá mức an toàn chỉ dựa trên tên “unit test”. Kiểm tra side effect thực tế.

### 3.2. Database integration test

Database test có thể bị giới hạn bởi:

- Connection pool.
- Max connections của database.
- Row/table lock.
- Transaction duration.
- Disk I/O.
- Migration hoặc cleanup chạy đồng thời.
- Dữ liệu fixture trùng.

Có thể chạy song song nếu test dùng ID riêng và không khóa cùng tài nguyên quá lâu. Nếu nhiều test cập nhật cùng một hàng hoặc truncate cùng bảng, tăng worker thường làm contention tăng.

### 3.3. API integration test

API test thường chờ network và service response, nên có thể tận dụng concurrency. Nhưng cần tính đến:

- API rate limit.
- Connection pool của service.
- Thread pool phía server.
- Database phía sau.
- External sandbox quota.
- Retry/backoff.
- Queue backlog nếu API enqueue công việc.

Mức worker cần nằm trong ngân sách của cả runner và hệ thống đích. Một runner khỏe không có nghĩa staging API có thể chịu cùng mức tải.

### 3.4. Browser UI test

Browser test tiêu thụ đáng kể CPU và RAM. Mỗi browser session có thể tạo nhiều process, tab, renderer và GPU-related resource. Số worker phù hợp phụ thuộc browser, page complexity, video/trace recording và kích thước viewport.

Đối với Selenium Grid, giới hạn còn phụ thuộc số slot khả dụng trên node. Không cấu hình 10 worker nếu Grid chỉ có 4 session slot và các test phải chờ queue.

### 3.5. Async và message test

Async test có thể tạo message rồi chờ worker xử lý. Khi chạy song song, cần tách:

- Queue/topic hoặc routing key nếu test harness hỗ trợ.
- Correlation ID và job ID.
- Test data namespace.
- Consumer group hoặc subscription.
- Cleanup theo owner.

Nếu test đọc message đầu tiên từ queue chung, nó có thể nhận message của test khác. Đây là lỗi isolation dù worker không dùng chung thread.

## 4. Xác định giới hạn tài nguyên

Không nên chọn worker bằng cảm tính hoặc chỉ dựa trên số CPU. Mức song song an toàn thường bị giới hạn bởi tài nguyên nhỏ nhất trong chuỗi.

### 4.1. Các giới hạn cần đo

Ghi nhận ít nhất:

- CPU cores được cấp cho runner/container.
- RAM khả dụng và mức dùng đỉnh.
- Số browser session/slot.
- Database max connections và pool size.
- Connection count của mỗi test worker.
- API rate limit và quota.
- Queue throughput và consumer capacity.
- Số port/file lock/tài nguyên có thể cấp phát.
- Dung lượng và tốc độ upload artifact.

### 4.2. Công thức ước lượng worker ban đầu

Có thể ước lượng giới hạn theo từng tài nguyên:

\[
W_{safe} \leq \min(W_{CPU}, W_{RAM}, W_{DB}, W_{Browser}, W_{API}, W_{Other})
\]

Trong đó:

- \(W_{CPU}\): số worker phù hợp với CPU budget.
- \(W_{RAM}\): số worker phù hợp với RAM budget.
- \(W_{DB}\): số worker phù hợp với connection/lock budget.
- \(W_{Browser}\): số browser session khả dụng.
- \(W_{API}\): số worker không vượt rate limit.
- \(W_{Other}\): giới hạn của queue, port, filesystem hoặc dependency khác.

Với tài nguyên có thể ước lượng mức tiêu thụ mỗi worker:

\[
W_{RAM} = \left\lfloor \frac{M_{available}-M_{reserve}}{M_{worker,peak}} \right\rfloor
\]

\[
W_{CPU} = \left\lfloor \frac{C_{available}-C_{reserve}}{C_{worker,peak}} \right\rfloor
\]

Đây là ước lượng khởi đầu. Mức tiêu thụ không phải lúc nào cũng tuyến tính; cần benchmark và quan sát khi tăng tải.

### 4.3. Ví dụ tính giới hạn browser worker

Giả sử runner có:

- 8 vCPU.
- 16 GB RAM.
- Dành riêng 2 vCPU và 4 GB RAM cho OS, runner và artifact processing.
- Một browser worker dùng đỉnh khoảng 1,5 vCPU và 2,5 GB RAM.
- Selenium Grid có 3 slot trống dành cho job này.

Ước lượng:

- CPU budget còn 6 vCPU, tương đương tối đa 4 worker theo giả định.
- RAM budget còn 12 GB, tương đương tối đa 4 worker.
- Grid chỉ có 3 slot.

Giới hạn ban đầu là 3 worker vì Grid là nút thắt. Nên bắt đầu ở 2 hoặc 3 worker, đo thời gian, CPU/RAM và failure rate, rồi mới điều chỉnh.

### 4.4. Ví dụ tính database worker

Giả sử database cho phép tối đa 40 connections, các service khác cần giữ 10 connections, và mỗi integration worker có thể giữ 2 connection cùng lúc.

Ngân sách còn 30 connections:

\[
W_{DB} = \left\lfloor \frac{40-10}{2} \right\rfloor = 15
\]

Con số 15 chỉ là giới hạn connection thô. Nếu các test cập nhật cùng bảng hoặc giữ transaction dài, lock contention có thể khiến mức worker an toàn thấp hơn đáng kể. Connection pool của ứng dụng test và của database cũng cần được phân biệt.

### 4.5. Dành reserve cho hệ thống

Không cấp toàn bộ tài nguyên cho test worker. Runner còn cần:

- OS và agent CI.
- Build tool daemon.
- Browser driver hoặc Grid client.
- Log/trace/video encoding.
- Upload artifact.
- Database/queue local nếu chạy container.
- Các tiến trình phụ trợ.

Nếu CPU/RAM chạm giới hạn liên tục, test có thể timeout do runner bị starvation chứ không phải ứng dụng có defect.

## 5. Hiểu điểm bão hòa và lợi ích giảm dần

Khi tăng worker, throughput ban đầu thường tăng. Sau một ngưỡng, tài nguyên chung bão hòa và lợi ích giảm dần.

### 5.1. Đường cong throughput

Một ví dụ định tính:

~~~text
Throughput
  ^
  |                         ________
  |                    ____/
  |                ___/
  |            ___/
  |        ___/
  |    ___/
  |___/________________________________> Worker count
       tăng tốt    bão hòa    contention
~~~

Ở vùng đầu, thêm worker giúp khai thác CPU và I/O đang rảnh. Ở vùng bão hòa, worker phải chờ cùng database, lock hoặc browser slot. Ở vùng quá tải, throughput có thể giảm vì retry, timeout và context switching.

### 5.2. Dấu hiệu đã vượt ngưỡng

- CPU liên tục ở mức cao và test duration tăng.
- RAM gần giới hạn, xuất hiện GC pressure hoặc process bị kill.
- Database pool có connection wait, lock wait hoặc deadlock.
- API 429/503 tăng.
- Browser launch/session timeout.
- Queue backlog tăng nhanh hơn consumer xử lý.
- Test flaky tăng theo worker count.
- Tổng thời gian suite không giảm dù số worker tăng.

Không chỉ nhìn CPU trung bình. Hãy xem peak, p95/p99 và thời gian chờ của từng dependency.

### 5.3. So sánh theo nhiều mức worker

Chạy benchmark ở một số mức như 1, 2, 4 và 6 worker. Giữ nguyên commit, dữ liệu, runner size và test selection. So sánh:

- Wall-clock duration.
- Test throughput.
- p50/p95 test duration.
- Failure và retry rate.
- CPU/RAM peak.
- DB connection wait và lock.
- Browser session wait.
- Queue lag và API rate limit.
- Artifact size/upload duration.

Chọn điểm có thời gian tốt và độ ổn định chấp nhận được. Không nhất thiết chọn số worker lớn nhất.

## 6. Chọn mức song song theo loại test

Có thể bắt đầu bằng một ma trận riêng cho từng suite, sau đó hiệu chỉnh bằng số liệu thực tế.

| Nhóm | Mức khởi đầu gợi ý | Cấp độ ưu tiên | Điều kiện trước khi tăng |
|---|---:|---|---|
| Unit test thuần | 4-8 worker trên runner 8 vCPU | Method/class hoặc process | Không có global mutable state |
| Component test | 2-4 | Class/process | Fixture và mock server độc lập |
| DB integration | 2-4 | Process hoặc class | Namespace dữ liệu, pool và lock được kiểm soát |
| API integration | 2-6 | Process/shard | Rate limit và downstream capacity được xác nhận |
| Browser UI | 1-3 session trên runner trung bình | Browser worker | RAM, CPU và Grid slot còn đủ |
| Async/message | 1-4 | Worker theo namespace/queue | Correlation ID và consumer isolation |
| Test toàn cục/serial | 1 | Tuần tự | Lock hoặc môi trường độc lập chưa khả thi |

Các con số chỉ là điểm bắt đầu minh họa, không phải mặc định cho mọi dự án. Một runner 8 vCPU có thể chạy nhiều unit test hơn nhưng chỉ chạy một browser test nếu mỗi browser nặng hoặc môi trường có ít slot.

### 6.1. Unit test: tối ưu throughput

Nếu unit test độc lập và không dùng tài nguyên ngoài, có thể tăng song song tương đối cao. Tuy nhiên, khi test sửa system property hoặc static state, nên:

- Dùng fixture riêng cho mỗi test.
- Khôi phục global state trong teardown.
- Tránh phụ thuộc thứ tự.
- Không dùng tên file cố định.
- Dùng clock/configuration injection thay vì sửa global default.

### 6.2. Database integration: ưu tiên isolation trước worker

Trước khi tăng worker:

- Dùng unique key theo test/run.
- Tạo schema/database riêng theo worker nếu khả thi.
- Tránh truncate toàn bảng giữa suite.
- Hạn chế transaction kéo dài.
- Không để migration chạy đồng thời trên cùng schema.
- Kiểm tra connection pool và lock wait.

Nếu nhiều test cần cùng một tài khoản hoặc cùng một hàng dữ liệu, hãy cấp tài khoản riêng hoặc serial hóa đúng nhóm thao tác đó.

### 6.3. API integration: giới hạn theo hệ thống đích

API test có thể chạy nhiều worker khi mỗi request độc lập. Nhưng nếu gọi sandbox của bên thứ ba, rate limit có thể thấp hơn khả năng runner. Hãy:

- Đọc quota và retry policy.
- Tách tenant hoặc resource ID.
- Dùng mock server cho test không cần kiểm tra integration thật.
- Không để tất cả worker retry đồng thời sau 429.
- Dùng backoff có jitter khi phù hợp.
- Theo dõi rate-limit response.

### 6.4. Browser UI: giới hạn theo session

Mỗi worker nên sở hữu browser context/session riêng. Không chia sẻ cùng WebDriver instance giữa các thread. Với Playwright, mỗi worker/test cần context độc lập theo fixture. Với Selenium Grid, worker count không nên vượt slot khả dụng trừ khi chấp nhận queue wait có chủ đích.

Nếu recording video/trace bật cho mọi test, tính thêm CPU, RAM, disk và upload bandwidth.

### 6.5. Async test: chia namespace và correlation

Mỗi test nên có:

- Job ID hoặc operation ID riêng.
- Correlation ID riêng.
- Message key riêng.
- Test data riêng.
- Consumer/test subscription có filter.
- Cleanup theo owner.

Không đọc queue chung theo kiểu lấy message đầu tiên. Không xóa toàn bộ queue khi một test kết thúc nếu test khác còn đang dùng.

## 7. Tính worker budget tổng thể cho CI

Số worker trong một process không phải tổng số worker của pipeline. Hãy tính toàn bộ tầng orchestration.

### 7.1. Công thức worker lồng nhau

Một ước lượng đơn giản:

\[
W_{total} = W_{CI} \times W_{process} \times W_{thread}
\]

Nếu mỗi worker mở thêm browser session, số browser session có thể gần bằng số test đang chạy UI đồng thời. Với test có fan-out nhiều request, tải request còn cao hơn.

Công thức là ước lượng upper bound. Thực tế có thể thấp hơn do test scheduler, worker pool và giới hạn tài nguyên.

### 7.2. Ví dụ worker budget

Pipeline có:

- 2 CI shards.
- Mỗi shard chạy 2 JVM fork.
- Mỗi JVM bật 3 test thread.

Upper bound là 12 test cùng lúc. Nếu mỗi test mở một browser session, cần tới 12 browser slot. Nếu Grid chỉ có 6 slot, một phần test sẽ chờ và wall-clock có thể tăng.

Có thể chọn một trong các cách:

- Giảm thread count mỗi JVM.
- Giảm số fork.
- Giảm số shard.
- Dành browser suite thành pipeline riêng với worker budget nhỏ hơn.
- Dùng pool runner/Grid lớn hơn nếu chi phí được chấp nhận.

### 7.3. Tránh nhân chồng parallelism

Chỉ nên có một tầng điều khiển chính cho mỗi suite nếu có thể. Ví dụ:

- Unit suite: JUnit method parallelism, một JVM fork.
- DB integration: vài JVM fork, test method chạy tuần tự trong mỗi fork.
- Browser suite: Playwright worker count hoặc Selenium Grid slot.
- Multi-module build: giới hạn module parallelism nếu bên trong module đã có nhiều test worker.

Cấu hình nhiều tầng không sai, nhưng phải tính tổng budget và kiểm chứng bằng metric.

## 8. Cấu hình parallelism với Maven Surefire và Failsafe

Maven Surefire chạy unit test; Maven Failsafe thường được dùng cho integration test. Cấu hình fork và parallel execution cần phù hợp test provider và framework.

### 8.1. Điều khiển JVM fork

Ví dụ Surefire:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
  </configuration>
</plugin>
~~~

- `forkCount`: số JVM fork chạy test đồng thời.
- `reuseForks`: có tái sử dụng fork cho nhiều test class hay không.

Có thể dùng biểu thức dựa trên số core, nhưng cần nhớ số core mà container/CI thực sự cấp có thể khác máy local. Không dùng giá trị dựa trên host CPU nếu runner bị giới hạn CPU quota.

### 8.2. Phân biệt fork và parallel test execution

`forkCount` điều khiển số process JVM. Cấu hình parallel của JUnit hoặc TestNG điều khiển cách framework chạy test bên trong process.

Nếu đặt 2 fork và mỗi fork chạy 4 thread, có thể có khoảng 8 test cùng lúc. Hãy tính cả hai.

### 8.3. JUnit 5 parallel execution

JUnit Jupiter có thể bật parallel execution qua file `junit-platform.properties` trong test resources:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
junit.jupiter.execution.parallel.config.fixed.max-pool-size=4
~~~

Các property này điều khiển scheduler của JUnit Jupiter. Nếu test không thread-safe, có thể chọn `same_thread` ở default mode hoặc chỉ bật concurrency cho nhóm đã được xác nhận độc lập.

Có thể dùng `@Execution(ExecutionMode.SAME_THREAD)` cho class/method cần tuần tự và `@ResourceLock` để bảo vệ tài nguyên dùng chung trong JUnit Jupiter. Kiểm tra version JUnit và phạm vi resource lock được hỗ trợ.

### 8.4. TestNG parallelism

TestNG có thể điều khiển parallelism theo suite, test, class, method hoặc instance qua cấu hình suite. Chọn cấp độ hẹp nhất phù hợp với fixture.

Nếu dùng data provider parallel, mỗi invocation phải có dữ liệu độc lập. Không dùng object mutable chung nếu các invocation chạy đồng thời.

### 8.5. Failsafe integration tests

Cấu hình Failsafe tương tự Surefire về fork count:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
  </configuration>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Đừng bật cùng mức worker cho integration suite nếu database hoặc external environment không đủ capacity. Có thể đặt cấu hình riêng theo profile CI.

### 8.6. Maven reactor parallelism

Maven hỗ trợ chạy module song song bằng `-T`, ví dụ:

~~~bash
./mvnw -T 2C verify
~~~

`-T` điều khiển mức song song của reactor module. Nếu mỗi module lại chạy nhiều fork, tổng worker sẽ nhân lên. Không mặc định kết hợp `-T 2C` với `forkCount=1C` và JUnit parallelism cao mà không tính worker budget.

## 9. Cấu hình parallelism với Gradle

Gradle có nhiều tầng worker: parallel project execution, worker leases và test process fork.

### 9.1. maxParallelForks

Trong build script:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxParallelForks = 2
}
~~~

`maxParallelForks` là số test process tối đa cho một Test task. Mỗi process có JVM riêng. Giá trị phù hợp phụ thuộc RAM, CPU, test data và tài nguyên ngoài.

### 9.2. forkEvery

`forkEvery` xác định số test class tối đa chạy trong một test process trước khi Gradle tạo process mới. Giá trị mặc định 0 nghĩa là không giới hạn theo số class.

Dùng `forkEvery` để giảm ảnh hưởng của state bị rò giữa class hoặc memory leak đã biết, nhưng khởi tạo process thường xuyên làm tăng thời gian và tiêu thụ tài nguyên. Nó không thay thế việc sửa test có shared state.

### 9.3. JUnit Platform parallel execution trong Gradle

Nếu Gradle dùng JUnit Platform, có thể bật parallel execution bằng `junit-platform.properties` như phần Maven. Gradle `maxParallelForks` và JUnit thread parallelism là hai tầng riêng.

Ví dụ:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

Nếu mỗi fork cho phép 4 JUnit threads, một Test task có thể chạy tới khoảng 8 test đồng thời. Hãy đặt giới hạn tổng phù hợp với runner.

### 9.4. Gradle worker budget và project parallelism

Gradle hỗ trợ `--max-workers` để giới hạn số worker leases được dùng trong build và `--parallel` để bật parallel project execution khi phù hợp.

Ví dụ:

~~~bash
./gradlew --max-workers=4 --parallel test
~~~

`--max-workers` là giới hạn cấp build, không nên hiểu đơn giản là số test thread. Test task còn có `maxParallelForks`, và test framework có scheduler riêng. Theo dõi thực tế để tránh giả định rằng một tham số kiểm soát tất cả tầng.

### 9.5. Tách cấu hình theo task

Có thể dùng mức worker khác nhau cho unit và integration test:

~~~kotlin
tasks.named<Test>("test") {
    maxParallelForks = 4
}

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
}
~~~

Tên `integrationTest` cần tồn tại trong build. Nếu project dùng task custom khác, thay bằng đúng task đã khai báo.

## 10. Cấu hình browser automation

### 10.1. Playwright workers

Playwright Test dùng worker process để chạy test. Có thể cấu hình:

~~~typescript
import { defineConfig } from "@playwright/test";

export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  use: {
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure"
  }
});
~~~

`workers` giới hạn worker count. `fullyParallel` cho phép phân phối test ở mức granular hơn theo cấu hình runner. Số worker cần phù hợp CPU/RAM và browser capacity của runner.

Không mặc định dùng nhiều worker trên CI chỉ vì local máy có nhiều core. CI container có thể có quota nhỏ hơn.

### 10.2. Playwright isolation

Playwright Test thường tạo browser context riêng cho mỗi test thông qua fixture, giúp tách cookie và session. Tuy nhiên, test vẫn có thể chia sẻ backend data, account, queue và external services.

Mỗi test cần resource ID và data namespace riêng. Browser context độc lập không đồng nghĩa dữ liệu server độc lập.

### 10.3. Selenium Grid session capacity

Với Selenium Grid, số test chạy đồng thời bị giới hạn bởi slot/capacity của node. Cần theo dõi:

- Số slot tổng và slot khả dụng.
- Browser/version/platform capabilities.
- Session queue time.
- CPU/RAM trên node.
- Thời gian khởi tạo session.
- Session timeout và orphan session.

Mỗi test worker nên sở hữu WebDriver instance riêng. Không chia sẻ cùng driver giữa thread vì WebDriver không được thiết kế để nhiều thread điều khiển đồng thời một session.

### 10.4. Video và trace làm thay đổi tài nguyên

Ghi video, screenshot và trace có thể tăng CPU, disk I/O và upload time. Khi benchmark worker count, dùng cùng recording policy giữa các lượt thử. Nếu thay đổi policy, ghi rõ vì nó làm thay đổi workload.

## 11. Cô lập test data khi chạy song song

Isolation dữ liệu là điều kiện cốt lõi để test chạy đồng thời mà không ảnh hưởng nhau.

### 11.1. Unique identifier theo run và test

Dùng ID có namespace:

~~~text
run-1842-shard-02-test-create-order-01
~~~

Có thể tạo từ run ID, shard ID, test ID và random suffix. Không dùng một email, username hoặc order number cố định cho toàn suite.

### 11.2. Schema hoặc database riêng

Các lựa chọn:

- Database/container riêng cho mỗi CI job.
- Schema riêng cho mỗi shard.
- Tenant riêng cho mỗi worker.
- Prefix riêng cho dữ liệu test.
- Transaction rollback cho test in-process phù hợp.

Chọn theo khả năng hạ tầng. Schema riêng có thể giảm xung đột nhưng tăng chi phí migration và connection. Database riêng cho mỗi worker có thể tốn tài nguyên lớn.

### 11.3. Không cleanup dữ liệu toàn cục

Tránh lệnh truncate/delete toàn bảng trong teardown khi nhiều test đang chạy. Test A có thể xóa dữ liệu test B.

Cleanup cần xóa đúng resource do test tạo, dựa trên owner ID hoặc namespace. Nếu cleanup thất bại, ghi lại orphan resource và có job dọn theo TTL.

### 11.4. Seed dữ liệu có tính lặp lại

Fixture setup cần idempotent và xác định rõ owner. Nếu nhiều worker seed cùng key, có thể gặp duplicate key hoặc race. Có thể:

- Tạo fixture theo namespace riêng.
- Dùng upsert chỉ khi semantics được định nghĩa.
- Seed một lần ở cấp shard rồi chia read-only data.
- Dùng migration/setup lock khi thực sự cần một thao tác toàn cục.

Không dùng shared mutable fixture nếu test có thể cập nhật nó.

### 11.5. Transaction không tự cô lập mọi side effect

Rollback của test có thể không hoàn tác transaction riêng, request HTTP đã commit, message đã publish hoặc worker chạy ở thread khác. Với parallel test, cần kiểm tra side effect theo resource ID và cleanup riêng. Không dựa vào annotation transaction để giả định mọi test data biến mất.

## 12. Cô lập tài nguyên ngoài database

### 12.1. File và thư mục

Không ghi mọi test vào cùng file như `result.json` hoặc `download.csv`. Tạo thư mục theo run/test/attempt. Dùng temporary directory và xóa đúng thư mục do test sở hữu.

### 12.2. Port và local server

Test khởi chạy local HTTP server không nên hardcode cùng port. Dùng port do hệ điều hành cấp hoặc cơ chế dynamic port. Sau test, đóng server và xác nhận process đã dừng.

Nếu port bị giữ bởi process cũ, test sau có thể kết nối nhầm server hoặc fail bind.

### 12.3. Tài khoản và session

Nếu test dùng account chung, một test đổi password/role hoặc logout có thể làm test khác fail. Cấp account riêng theo worker hoặc dùng fixture reset có lock.

Browser session riêng chỉ tách cookie/local storage; nó không tách trạng thái account trên server.

### 12.4. Queue và message broker

Dùng routing key, topic, subscription hoặc correlation ID riêng. Test chỉ đọc message của chính nó. Không purge queue dùng chung trong teardown.

Nếu consumer group được dùng chung, các test có thể chia nhau message ngoài ý muốn. Tạo group riêng theo run/test hoặc dùng test harness hỗ trợ lọc message.

### 12.5. Cache và singleton

Cache có thể giữ key trùng giữa test. Dùng namespace/prefix hoặc cache instance riêng. Với singleton service có state mutable, reset state đúng cách hoặc tạo instance riêng trong test context.

### 12.6. External API và sandbox

Sandbox thường có quota, account và dữ liệu dùng chung. Dùng idempotency key riêng, test account riêng, mock server cho test không cần gọi thật và giới hạn concurrency theo quota.

Không retry đồng loạt khi sandbox trả 429; cần backoff và giới hạn worker.

## 13. Test cần chạy tuần tự

Không phải test nào cũng nên parallel. Có thể cần serial khi test phụ thuộc trạng thái toàn cục hoặc tài nguyên không thể cô lập.

### 13.1. Dấu hiệu cần serial

- Test thay đổi system property hoặc default locale/timezone.
- Test dùng chung account có trạng thái mutable.
- Test cần migrate/reset database schema chung.
- Test điều khiển singleton server hoặc port cố định.
- Test phụ thuộc thứ tự hoặc trạng thái tạo bởi test trước.
- Test tương tác với thiết bị hoặc sandbox chỉ cho một session.
- Test có thao tác destructive trên môi trường dùng chung.

### 13.2. Serial không nên trở thành cách che lỗi isolation

Nếu một test chỉ pass khi chạy một mình, hãy tìm shared state và sửa nếu có thể. Đánh dấu serial chỉ khi có lý do kỹ thuật rõ và chưa thể cô lập hợp lý.

Ghi:

- Tên test/class/group.
- Tài nguyên gây xung đột.
- Lý do cần serial.
- Người/nhóm sở hữu.
- Điều kiện để bỏ serial.
- Ngày review lại.

### 13.3. Lock tài nguyên có phạm vi rõ

Có thể dùng resource lock của framework hoặc distributed lock cho tài nguyên dùng chung. Lock cần:

- Có key mô tả tài nguyên.
- Có timeout và lease phù hợp.
- Được release khi test kết thúc.
- Không giữ lâu hơn cần thiết.
- Có log khi phải chờ lock.

Lock quá rộng sẽ làm suite tuần tự hóa gần như toàn bộ. Lock quá hẹp không bảo vệ đúng tài nguyên.

## 14. Chia shard và cân bằng thời lượng

### 14.1. Chia đều số lượng test chưa chắc chia đều thời gian

Một shard có 100 unit test mỗi test 100 ms có thể chạy nhanh hơn shard có 10 UI test mỗi test 2 phút. Chia shard theo số lượng test sẽ tạo thời gian không cân bằng.

Ưu tiên dùng lịch sử duration hoặc nhóm test theo chi phí.

### 14.2. Các chiến lược phân shard

- **Round-robin:** phân test luân phiên giữa shard; đơn giản nhưng không cân bằng nếu duration khác nhau.
- **Duration-based:** dùng lịch sử thời gian để phân bổ workload gần bằng nhau.
- **By suite/tag:** tách unit, integration, UI hoặc smoke.
- **By module/package:** dễ quản lý ownership nhưng duration có thể lệch.
- **Dynamic scheduling:** worker lấy test tiếp theo từ queue cho đến khi hết.

### 14.3. Bảo đảm shard độc lập

Mỗi shard cần:

- Test selection không chồng lặp ngoài chủ đích.
- Namespace dữ liệu riêng.
- Artifact path riêng.
- Correlation ID/run metadata riêng.
- Cleanup chỉ tài nguyên thuộc shard.
- Kết quả được tổng hợp theo run ID.

Nếu một test được retry ở shard khác, cần giữ attempt và source run để truy vết.

## 15. Phát hiện flaky test do parallelism

### 15.1. So sánh serial và parallel

Nếu test pass khi chạy serial nhưng fail khi chạy parallel, nghi ngờ:

- Shared data.
- Race condition.
- Resource contention.
- Test order dependency.
- Timeout do runner quá tải.
- Shared account/cache/queue.
- Global state hoặc static field.

Chạy lại serial có thể giúp phân loại nhưng không tự chứng minh nguyên nhân. Hãy so sánh trace/log và trạng thái tài nguyên.

### 15.2. Phân biệt lỗi sản phẩm và lỗi môi trường test

Một lỗi chỉ xuất hiện khi concurrency cao có thể là:

- Race condition thật trong sản phẩm.
- Database lock hoặc deadlock do workload hợp lệ.
- Test fixture bị dùng chung.
- Runner thiếu tài nguyên.
- External sandbox rate limit.
- Timeout quá ngắn cho môi trường CI.

Cần xem stack trace, request timing, DB wait, worker metrics và test data trước khi gắn nhãn flaky.

### 15.3. Không dùng retry để che lỗi

Retry có thể giúp thu thập thêm bằng chứng nhưng không nên làm test pass giả. Lưu kết quả của từng attempt, failure đầu tiên và điều kiện worker count.

Nếu chỉ pass sau retry, ghi nhận flaky candidate và theo dõi. Không xóa lịch sử fail hoặc coi kết quả cuối pass là bằng chứng test ổn định.

## 16. Đo lường và điều chỉnh worker count

### 16.1. Thiết lập baseline serial

Chạy suite ở mức 1 worker để có baseline:

- Duration từng test.
- Tổng wall-clock.
- CPU/RAM.
- DB connections và lock.
- Browser startup/session time.
- Queue latency.
- Failure rate.

Baseline giúp phân biệt overhead vốn có với tác động của parallelism.

### 16.2. Tăng worker từng bước

Một quy trình thực tế:

1. Chạy ở 1 worker.
2. Tăng lên 2 worker.
3. So sánh duration và failure.
4. Tăng lên 4 nếu throughput còn cải thiện và tài nguyên còn dư.
5. Tiếp tục từng bước nhỏ.
6. Dừng khi throughput gần như không tăng hoặc failure/resource pressure tăng.
7. Chọn mức thấp hơn điểm bão hòa có reserve.

Không thay đổi đồng thời worker count, runner size, test selection và recording policy nếu muốn hiểu nguyên nhân khác biệt.

### 16.3. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Wall-clock duration | Tổng thời gian suite | Không giảm khi thêm worker |
| Throughput | Số test hoàn tất mỗi phút | Giảm sau khi tăng worker |
| p50/p95 duration | Phân bố thời gian test | p95 tăng mạnh |
| Failure và retry rate | Độ ổn định | Fail chỉ xuất hiện khi parallel |
| CPU/RAM peak | Mức tài nguyên đỉnh | OOM hoặc GC pressure |
| DB pool wait | Thời gian chờ connection | Pool exhaustion |
| Lock wait/deadlock | Contention database | Tăng theo worker |
| Browser session queue | Chờ slot | Worker idle trong khi đợi Grid |
| API 429/5xx | Tải vượt quota hoặc service capacity | Tăng theo concurrency |
| Queue lag | Độ trễ xử lý message | Tăng theo worker |
| Artifact upload time | Chi phí lưu bằng chứng | Pipeline chậm ở cuối |

### 16.4. Chọn mức tối ưu theo mục tiêu

Có thể tối ưu theo:

- Thời gian pipeline tối đa cho phép.
- Chi phí runner.
- Failure/flaky rate.
- Độ ổn định của dependency.
- Thời gian điều tra defect.
- SLA của feedback.

Không có một worker count tối ưu cho mọi branch và mọi suite. Smoke test có thể ưu tiên latency; nightly regression có thể ưu tiên throughput và độ bao phủ.

## 17. Ví dụ cấu hình theo loại test

Một repository có thể tách task/profile để áp dụng mức song song khác nhau.

### 17.1. Maven: unit nhanh, integration vừa phải

~~~xml
<profiles>
  <profile>
    <id>unit-ci</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <configuration>
            <forkCount>2</forkCount>
            <reuseForks>true</reuseForks>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>

  <profile>
    <id>integration-ci</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <configuration>
            <forkCount>1</forkCount>
            <reuseForks>true</reuseForks>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>
</profiles>
~~~

Đây là ví dụ minh họa cấu trúc profile. Cần hợp nhất với plugin execution hiện có của repository để tránh khai báo trùng hoặc override sai cấu hình.

### 17.2. Gradle: unit và integration tách worker

~~~kotlin
tasks.named<Test>("test") {
    maxParallelForks = 4
}

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
}
~~~

Task integrationTest cần được khai báo trước. Nếu integration test dùng chung database hoặc service quota, bắt đầu ở mức thấp và tăng sau khi đo.

### 17.3. Playwright: giới hạn browser worker trong CI

~~~typescript
export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0
});
~~~

Retry là cơ chế thu thập kết quả khi test không ổn định, không thay thế isolation. Cần giữ report của attempt đầu và theo dõi flaky rate.

### 17.4. JUnit: đánh dấu resource cần bảo vệ

JUnit Jupiter có thể dùng resource lock cho tài nguyên toàn cục:

~~~java
@ResourceLock(value = "system-properties")
class LocaleSensitiveTest {
    @Test
    void formatsDateUsingConfiguredLocale() {
        // Test thao tác trên global locale.
    }
}
~~~

Resource lock chỉ có tác dụng trong phạm vi scheduler JUnit tương ứng. Nó không phải distributed lock giữa nhiều JVM, CI shard hoặc runner khác nhau. Nếu tài nguyên được chia sẻ giữa process, cần cơ chế ở cấp hạ tầng hoặc namespace riêng.

## 18. Quy trình chọn mức song song

Có thể áp dụng quy trình sau cho từng test suite:

1. **Phân loại test:** unit, component, DB, API, UI, async và serial.
2. **Lập danh sách tài nguyên:** CPU, RAM, DB pool, browser slot, queue, API quota, port và file.
3. **Xác định isolation:** dữ liệu, account, schema, queue, cache và filesystem.
4. **Chọn tầng điều khiển:** method, class, process, module, shard hoặc browser worker.
5. **Tính worker budget:** xem xét tất cả tầng lồng nhau.
6. **Chạy baseline:** đo suite ở 1 worker.
7. **Tăng từng bước:** 2, 4, 6... theo capacity.
8. **Theo dõi contention:** CPU/RAM, DB wait, queue lag, session wait và API limit.
9. **Kiểm tra độ ổn định:** so sánh failure và retry theo từng worker count.
10. **Đánh dấu serial có lý do:** ghi owner và điều kiện review lại.
11. **Chốt cấu hình:** lưu config, runner size và worker count.
12. **Theo dõi định kỳ:** đo lại khi suite, dữ liệu hoặc hạ tầng thay đổi.

## 19. Bằng chứng và khả năng tái lập cấu hình song song

Khi một test fail chỉ trong môi trường parallel, cần lưu đủ ngữ cảnh để tái hiện đúng concurrency.

### 19.1. Metadata nên lưu

| Nhóm | Thông tin |
|---|---|
| Run | Run ID, shard ID, attempt, timestamp |
| Source | Commit, branch, build |
| Runner | CPU quota, RAM limit, OS, container size |
| Scheduler | Worker count ở CI, build tool, framework |
| Test | Test ID, class, tag, loại test |
| Resource | DB pool, browser slots, API quota, queue |
| Isolation | Namespace, schema, tenant, account reference |
| Timing | Start/end, queue wait, duration |
| Result | Status, retry, failure category |
| Evidence | Log, screenshot, trace, DB wait, artifact reference |

### 19.2. Ví dụ manifest

~~~yaml
run_id: PARALLEL-CI-1842
shard_id: shard-02
commit: 7f3a2c1
suite: database-integration
runner:
  cpu_quota: 8
  memory_limit_gb: 16
parallelism:
  ci_shards: 2
  maven_forks: 2
  junit_threads: 1
  effective_test_workers: 4
resources:
  database_pool_per_worker: 4
  data_namespace: run-1842-shard-02
  external_api_mode: sandbox
result:
  status: FAILED
  test_id: OrderRepositoryTest.concurrentUpdate
  attempt: 1
  failure_category: lock-timeout
evidence:
  test_report: surefire-report.xml
  log_ref: parallel-run-1842-shard-02
  db_wait_ref: db-metrics-1842
~~~

Đây là cấu trúc minh họa. Worker count thực tế cần tính từ scheduler đã cấu hình và số test thực sự chạy đồng thời; không chỉ sao chép giá trị cấu hình.

### 19.3. Ghi nhận effective concurrency

Giá trị config có thể khác số worker hoạt động thực tế vì:

- Test selection có ít test hơn worker.
- Worker đang chờ browser slot hoặc database connection.
- Build tool giới hạn worker leases.
- Một số test bị khóa serial.
- CI shard có thời lượng lệch nhau.

Nên lưu cả configured concurrency và observed peak concurrency nếu hệ thống đo được.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Tăng worker chỉ dựa trên CPU count | DB, RAM hoặc API bị quá tải | Tính giới hạn của mọi tài nguyên |
| Bật parallel ở nhiều tầng mà không tính tổng | Oversubscription | Tính worker lồng nhau |
| Chạy test cùng ID | Duplicate key và cleanup race | Namespace theo run/test |
| Dùng shared WebDriver | Thao tác chéo giữa test | Mỗi worker có session riêng |
| Cleanup toàn bảng | Xóa dữ liệu của test khác | Cleanup theo owner/namespace |
| Chia shard theo số test | Một shard chạy lâu hơn nhiều | Dùng duration history |
| Dùng retry để che race | Mất dấu hiệu lỗi | Lưu mọi attempt và điều tra isolation |
| Đánh dấu serial mọi test fail | Suite chậm và nguyên nhân bị che | Chỉ serial khi có lý do rõ |
| Chia sẻ queue chung không filter | Nhận nhầm message | Correlation ID và subscription riêng |
| Dùng chung account mutable | Session hoặc trạng thái chồng chéo | Account riêng hoặc lock |
| Bỏ qua video/trace overhead | Worker count benchmark sai | Giữ recording policy ổn định |
| Không đo p95 và resource wait | Chỉ nhìn average, bỏ sót tail latency | Theo dõi phân bố và wait metrics |

## 21. Checklist review cấu hình song song

### Tài nguyên và worker budget

- [ ] Đã ghi CPU quota và RAM limit thực tế của runner.
- [ ] Đã tính browser slot và database connection budget.
- [ ] Đã xem xét API quota, queue capacity và các dependency ngoài.
- [ ] Đã tính worker ở mọi tầng CI/build tool/framework.
- [ ] Có reserve cho OS, build daemon, browser và artifact upload.
- [ ] Worker count đã được benchmark theo từng mức.

### Isolation

- [ ] Test data có ID/namespace riêng.
- [ ] Cleanup chỉ xóa dữ liệu do test sở hữu.
- [ ] Database schema/tenant hoặc fixture không xung đột.
- [ ] File path và port không dùng chung ngoài chủ đích.
- [ ] Browser session riêng cho mỗi worker.
- [ ] Queue/message được lọc theo correlation hoặc test ID.
- [ ] Account/cache/global state có isolation hoặc lock.

### Độ ổn định và quan sát

- [ ] Có baseline serial để so sánh.
- [ ] Theo dõi wall-clock, throughput và p95.
- [ ] Theo dõi CPU/RAM peak, DB wait và API rate limit.
- [ ] Failure/retry được lưu theo attempt.
- [ ] Test serial có lý do, owner và thời điểm review.
- [ ] Config và observed concurrency được lưu trong manifest.
- [ ] Artifact và log có thể liên kết với shard/test/run.

## 22. Chỉ số vận hành chất lượng parallel test

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Suite wall-clock time | Thời gian hoàn thành toàn suite | Đánh giá tốc độ feedback |
| Test throughput | Số test hoàn tất mỗi phút | Xác định lợi ích khi tăng worker |
| Parallel efficiency | Throughput thực tế so với mức tăng worker lý tưởng | Nhận diện diminishing returns |
| p95 test duration | Thời gian của nhóm test chậm | Phát hiện contention và tail latency |
| Flaky rate by worker count | Tỷ lệ flaky theo mức song song | Xác định ngưỡng mất ổn định |
| CPU/RAM peak | Mức tài nguyên đỉnh | Phát hiện oversubscription |
| DB pool/lock wait | Mức chờ database | Điều chỉnh DB integration workers |
| Browser slot wait | Thời gian chờ browser session | Điều chỉnh UI workers/Grid capacity |
| API throttle rate | Tỷ lệ bị rate limit | Giới hạn API concurrency |
| Queue lag | Độ trễ xử lý message | Điều chỉnh worker/consumer |
| Cleanup residue | Dữ liệu test còn sót | Cải thiện namespace và cleanup |
| Serial test share | Tỷ lệ suite bị tuần tự hóa | Tìm cơ hội cô lập an toàn |

Không đánh giá thành công chỉ bằng việc suite chạy nhanh hơn. Nếu throughput tăng nhưng flaky rate, retry, cleanup residue hoặc thời gian điều tra cũng tăng, mức song song đó chưa chắc đem lại hiệu quả vận hành.

## 23. Nguyên tắc vận hành cần ghi nhớ

- Chọn parallelism theo loại test và nút thắt tài nguyên thực tế.
- Phân biệt method/thread, process, module, shard và browser worker.
- Tính tổng worker ở mọi tầng lồng nhau.
- Dành reserve cho runner, browser, logging và artifact upload.
- Cô lập dữ liệu và side effect trước khi tăng worker.
- Giới hạn DB/API/queue/browser theo capacity của hệ thống đích.
- Chỉ đánh dấu serial khi có lý do và kế hoạch review.
- Tăng worker từng bước, đo throughput, p95 và failure rate.
- Giữ riêng artifact và kết quả của từng attempt.
- Lưu configured và observed concurrency để tái lập lỗi.
- Không dùng retry hoặc timeout lớn để che race và contention.

Mức song song tốt là mức giúp suite hoàn thành nhanh hơn mà vẫn giữ được tính độc lập, khả năng tái lập và độ tin cậy của kết quả. Khi nhóm phân loại test, tính worker budget trên toàn pipeline, cô lập tài nguyên và điều chỉnh dựa trên metric, parallel execution sẽ cải thiện feedback mà không biến contention thành nguồn flaky test mới.
