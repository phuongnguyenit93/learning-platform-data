# Quản lý ngân sách CPU, RAM, lưu trữ và thời lượng chạy

Mỗi lần chạy kiểm thử tiêu thụ tài nguyên của runner và các dịch vụ phụ trợ. Khi nhiều job chạy đồng thời, nhu cầu CPU, RAM, lưu trữ và thời gian có thể tăng nhanh, gây tranh chấp, timeout, test flaky hoặc làm chậm cả pipeline. Nếu không có ngân sách rõ ràng, một suite lớn hoặc một test bị treo có thể chiếm tài nguyên quá lâu và ảnh hưởng đến các nhóm khác.

Quản lý ngân sách tài nguyên là việc xác định mức sử dụng được phép, đo mức tiêu thụ thực tế, giới hạn tài nguyên và theo dõi sai lệch trong suốt vòng đời test run. Ngân sách cần gắn với mục tiêu kiểm thử và mức rủi ro: suite quan trọng phải có đủ tài nguyên để tạo kết quả đáng tin cậy, trong khi job không cần phản hồi nhanh không nên chiếm hết runner dành cho pull request.

## 1. Ngân sách tài nguyên trong kiểm thử là gì?

Ngân sách tài nguyên là giới hạn hoặc mục tiêu vận hành được xác định cho một phạm vi cụ thể, chẳng hạn một test case, một suite, một job CI, một runner hoặc toàn bộ test environment.

Bốn nhóm ngân sách chính:

| Ngân sách | Nội dung kiểm soát | Đơn vị thường dùng |
| --- | --- | --- |
| CPU | Số core/vCPU, CPU time, mức throttling và tải trung bình | core, millicore, CPU-second, % |
| RAM | Bộ nhớ đang sử dụng, peak working set, heap và nguy cơ OOM | MiB, GiB, % |
| Lưu trữ | Workspace, database tạm, cache, log, report và artifact | MiB, GiB, số file |
| Thời lượng chạy | Queue wait, setup, test execution và tổng thời gian phản hồi | giây, phút |

Một budget có thể là hard limit để hệ thống chặn job khi vượt ngưỡng, hoặc soft target để cảnh báo và điều tra. Cần phân biệt rõ hai loại. Hard limit bảo vệ runner khỏi cạn tài nguyên; soft target giúp nhóm phát hiện xu hướng tăng trước khi ảnh hưởng tới pipeline.

Ngân sách phải nêu rõ phạm vi, thời điểm đo, cách tính và hành động khi vượt ngưỡng. Ví dụ, giới hạn RAM cho một container test không đồng nghĩa với giới hạn RAM của toàn runner, vì database và service phụ trợ có thể chạy ở container khác.

## 2. Vì sao cần quản lý CPU, RAM, disk và thời lượng cùng nhau?

Các tài nguyên liên quan trực tiếp đến nhau. Tăng số worker có thể giảm wall-clock time nhưng làm tăng CPU, RAM và disk đồng thời. Giảm memory limit có thể tiết kiệm runner nhưng khiến JVM hoặc browser bị OOM. Giới hạn thời lượng quá thấp có thể tạo timeout giả khi runner đang bị throttling.

Các rủi ro thường gặp:

- CPU contention khiến test chậm không ổn định.
- CPU throttling kéo dài thời gian thực thi dù runner vẫn còn memory.
- RAM tăng dần do leak hoặc test không giải phóng browser/process.
- OOM làm job bị kill và report không đầy đủ.
- Workspace hoặc artifact đầy disk khiến test fail ở bước không liên quan.
- Nhiều database/container tạm cùng tồn tại làm cạn storage.
- Test bị treo giữ worker, lock hoặc connection pool.
- Concurrency vượt khả năng runner làm mọi job chậm hơn.
- Timeout không phân biệt test chậm với queue/setup chậm.

Do đó, không tối ưu một tài nguyên riêng lẻ. Cần quan sát đồng thời usage, thời lượng, tỷ lệ thất bại và chất lượng kết quả.

## 3. Xác định phạm vi ngân sách

Trước khi đặt ngưỡng, xác định budget áp dụng ở đâu:

| Phạm vi | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Test case | Một test UI mở browser | Phát hiện test tiêu thụ bất thường |
| Test worker | Một process hoặc thread chạy test | Giới hạn mức tiêu thụ của worker |
| Test suite/job | Integration suite trong một CI job | Không để suite chiếm runner vô hạn |
| Runner | Máy hoặc container host chạy nhiều job | Bảo vệ tài nguyên dùng chung |
| Test environment | Database, broker, browser grid, service test | Ngăn dependency bị quá tải |
| Pipeline | Toàn bộ workflow của một commit | Giữ thời gian phản hồi trong mục tiêu |

Một job có thể có memory limit riêng, nhưng vẫn dùng chung database hoặc browser grid. Budget ở cấp job cần kết hợp quota của dependency và runner. Ghi rõ tài nguyên được tính riêng hay chia sẻ để tránh cộng nhầm hoặc bỏ sót.

## 4. Đo baseline trước khi đặt ngân sách

Không nên chọn giới hạn chỉ theo cảm tính. Thu thập dữ liệu từ các lần chạy đại diện trước khi đặt budget:

1. Chọn các suite đại diện cho unit, integration, API và UI/E2E.
2. Chạy trong điều kiện tải bình thường và tải cao dự kiến.
3. Ghi CPU usage, CPU time, throttling và số core thực dùng.
4. Ghi RAM trung bình, peak working set và thời điểm peak.
5. Ghi disk usage trước, trong và sau test; gồm workspace, temp và artifact.
6. Ghi queue wait, setup, execution và end-to-end duration.
7. Ghi concurrency, runner type, dataset và environment fingerprint.
8. Lặp lại đủ số lần để thấy biến thiên và các outlier.
9. Phân loại run thành pass, assertion failure, infrastructure failure, timeout hoặc OOM.
10. Chọn budget có headroom phù hợp với mức biến thiên quan sát được.

Nên phân tích P50, P90 và P95 thay vì chỉ lấy trung bình. Peak RAM và peak disk thường quan trọng hơn mức trung bình vì job có thể bị kill khi chạm hard limit trong thời gian ngắn.

Baseline chỉ có ý nghĩa khi test selection, dữ liệu, cấu hình và môi trường tương đối tương đồng. Khi thay runtime, browser hoặc dependency lớn, cần đo lại.

## 5. Quản lý ngân sách CPU

CPU budget mô tả mức xử lý mà test job được phép sử dụng và thời gian CPU thực tế đã tiêu thụ. Cần phân biệt:

- CPU capacity: số core/vCPU có thể cấp cho job.
- CPU utilization: tỷ lệ năng lực CPU đang được sử dụng.
- CPU time: tổng thời gian CPU thực sự chạy process.
- CPU throttling: thời gian process bị hạn chế do chạm quota.
- Wall-clock duration: thời gian thực tế từ lúc bắt đầu đến lúc kết thúc.

Một test chạy 60 giây wall-clock trên 2 core có thể tiêu thụ gần 120 CPU-second nếu cả hai core bận liên tục. Ngược lại, test chờ network 60 giây có thể chỉ tiêu thụ ít CPU.

Các thực hành:

- Đặt CPU request/limit theo profile của suite.
- Theo dõi throttling cùng wall-clock duration.
- Tránh cấp quá nhiều worker cho test phụ thuộc tuần tự.
- Giới hạn CPU cho job không cần phản hồi nhanh.
- Tách job CPU-heavy như load generation khỏi runner PR nếu chúng tranh chấp tài nguyên.
- Kiểm tra CPU steal hoặc noisy neighbor trên runner dùng chung.
- Theo dõi mức CPU của database, browser và service phụ trợ, không chỉ process test.

CPU limit quá thấp có thể kéo dài test và tạo timeout. CPU request quá cao có thể làm scheduler khó xếp job dù job thực tế không dùng hết tài nguyên. Cần điều chỉnh từ usage quan sát được và mục tiêu thời gian.

## 6. Quản lý ngân sách RAM

RAM thường là giới hạn gây gián đoạn đột ngột. Khi container hoặc host vượt giới hạn, hệ điều hành có thể kill process. Một test runner có thể dùng memory cho heap, native memory, browser process, driver, buffer, fixture và dữ liệu đã tải.

Cần theo dõi:

- RSS/working set của process.
- Heap đã cấp và heap thực dùng nếu runtime có garbage collector.
- Native/off-heap memory.
- Peak memory của toàn container/job.
- Memory của service phụ trợ như database, broker và browser.
- OOM event, swap và memory pressure.

Các thực hành:

- Đặt memory request/limit đủ cho peak usage cộng headroom.
- Cấu hình heap runtime thấp hơn giới hạn container để còn chỗ cho native memory và process con.
- Đóng browser, connection, stream và executor sau test.
- Chia test data lớn thành batch khi phù hợp.
- Không giữ toàn bộ response, screenshot hoặc fixture lớn trong RAM nếu có thể xử lý theo luồng.
- Theo dõi memory theo thời gian để tìm leak.
- Dùng worker process riêng cho test có nguy cơ rò rỉ hoặc native crash.

Ví dụ, nếu container có giới hạn 2 GiB, không nên cấu hình JVM heap bằng đúng 2 GiB. JVM còn cần metaspace, thread stack, direct buffer và native memory. Giới hạn heap cần được tính cùng các khoản này và đo bằng workload thực tế.

## 7. Quản lý ngân sách lưu trữ

Disk usage có thể tăng từ nhiều nguồn:

- Source checkout và build output.
- Dependency cache và package cache.
- Database data directory và transaction log.
- Browser profile, download và screenshot.
- Temporary files, test fixture và generated data.
- Raw log, trace, video, coverage và report.
- Artifact được giữ lại sau khi job kết thúc.

Cần tách ephemeral storage dùng trong lúc chạy với artifact cần lưu sau khi hoàn tất. Workspace có thể được xóa sau job; report và evidence cần retention theo policy.

Các thực hành:

- Đặt quota cho workspace, temp directory và database volume.
- Dùng namespace hoặc volume riêng cho mỗi run.
- Dọn dữ liệu tạm theo lifecycle và bảo đảm cleanup chạy cả khi test fail.
- Giới hạn kích thước log, video và screenshot.
- Nén artifact trước khi upload khi có lợi.
- Đặt retention theo loại artifact và nhu cầu điều tra.
- Theo dõi cả dung lượng lẫn số lượng file/inode nếu hệ thống có giới hạn.
- Không để cache và artifact chiếm vùng disk dành cho database tạm.
- Cảnh báo khi free space xuống dưới ngưỡng an toàn.

Không xóa raw evidence cần thiết ngay khi test fail. Có thể áp dụng retention khác nhau cho pass và fail, nhưng cần phù hợp yêu cầu truy vết và điều tra defect.

## 8. Quản lý ngân sách thời lượng chạy

Thời lượng chạy cần được chia thành các phần để tránh áp dụng một timeout chung cho mọi vấn đề.

| Loại thời gian | Ý nghĩa | Budget nên áp dụng |
| --- | --- | --- |
| Queue wait | Chờ runner | Mục tiêu năng lực CI |
| Checkout/setup | Chuẩn bị source, dependency, service | Setup timeout hoặc SLO |
| Test case timeout | Giới hạn một test bị treo | Theo đặc tính test |
| Suite timeout | Giới hạn toàn bộ suite | Theo phạm vi và tầng |
| Job timeout | Giới hạn CI job | Bao gồm setup, test và cleanup |
| Pipeline feedback time | Từ CI nhận commit đến kết quả | SLO trải nghiệm developer |

Timeout của test case nên đủ dài cho behavior hợp lệ nhưng đủ ngắn để phát hiện treo. Suite timeout phải tính đến số test, parallelism, setup và cleanup. Job timeout cần có headroom để upload artifact và công bố report sau khi test kết thúc.

Không nên đặt timeout bằng đúng thời gian P95 quan sát được. Cần có headroom hợp lý, đồng thời theo dõi các run vượt target để điều tra. Nếu timeout xảy ra do queue hoặc runner throttling, tăng test timeout có thể che vấn đề gốc.

## 9. Lập budget theo loại test suite

Các tầng test có đặc tính tài nguyên khác nhau. Không dùng một profile duy nhất cho tất cả suite.

| Suite | Đặc tính thường gặp | Tài nguyên cần chú ý |
| --- | --- | --- |
| Unit | Nhiều test nhỏ, setup nhẹ | CPU, worker count, JVM/process overhead |
| Component | Khởi tạo module và fake dependency | RAM, fixture, parallelism |
| API integration | Service, database, network | RAM service, connection pool, disk data |
| UI/E2E | Browser, driver, screenshot/trace | RAM/browser, CPU, disk artifact, timeout |
| Performance/load | Tạo tải lớn có chủ đích | CPU/network/runner isolation, thời lượng |
| Full regression | Phạm vi rộng, nhiều suite | Queue, concurrency, tổng duration và artifact |

Ví dụ profile chỉ mang tính minh họa:

~~~yaml
profiles:
  unit:
    cpu_cores: 1
    memory_mib: 1024
    disk_gib: 2
    suite_timeout_minutes: 8
  api_integration:
    cpu_cores: 2
    memory_mib: 3072
    disk_gib: 5
    suite_timeout_minutes: 25
  ui_e2e:
    cpu_cores: 2
    memory_mib: 4096
    disk_gib: 8
    suite_timeout_minutes: 35
~~~

Các giá trị phải được hiệu chỉnh theo runner, runtime, test data và baseline thực tế. Chúng không phải định mức phổ quát. Profile cũng cần chỉ rõ CPU/RAM là request, limit hay mức tiêu thụ mục tiêu.

## 10. Tính concurrency theo tài nguyên sẵn có

Số job chạy đồng thời bị giới hạn bởi tài nguyên nhỏ nhất trong các nhóm CPU, RAM, disk và quota dependency.

Công thức tham khảo:

~~~text
CPU capacity = floor(usable CPU cores / CPU budget per job)
RAM capacity = floor(usable RAM / RAM budget per job)
Disk capacity = floor(usable ephemeral disk / disk budget per job)

Safe concurrency =
    min(CPU capacity, RAM capacity, Disk capacity, dependency quota)
~~~

Không nên phân bổ 100% tài nguyên danh nghĩa. Cần giữ headroom cho hệ điều hành, agent CI, cache, log collector và dao động workload. Ví dụ minh họa: runner có 4 CPU core và 8 GiB RAM. Nếu chỉ sử dụng tối đa 80% cho test job, usable capacity là 3,2 core và 6,4 GiB. Mỗi job dự kiến cần 1,5 core và 2 GiB; CPU cho phép 2 job, RAM cho phép 3 job. Nếu disk và dependency cũng cho phép ít nhất 2 job, concurrency an toàn ban đầu là 2.

Đây chỉ là ước lượng khởi đầu. Phải xác minh bằng tải thực tế vì peak usage có thể không xảy ra đồng thời, hoặc các job có thể có profile khác nhau. Theo dõi throttling, OOM, disk pressure và thời lượng sau khi tăng concurrency.

## 11. Phân bổ tài nguyên và cô lập job

Để một test không làm ảnh hưởng test khác:

- Dùng container hoặc process boundary cho từng job.
- Đặt CPU, memory và ephemeral storage request/limit.
- Tạo database/schema/tenant riêng theo run khi cần.
- Tách thư mục temp và artifact theo run ID.
- Giới hạn connection pool và worker trong dependency.
- Dọn process con và service sau khi kết thúc.
- Dùng runner pool riêng cho workload đặc biệt.
- Tránh nhiều job ghi vào cùng file hoặc account test.

Cô lập giúp giới hạn tác động của job lỗi, nhưng không loại bỏ hoàn toàn tranh chấp tài nguyên ở host, network hoặc dependency dùng chung. Cần theo dõi host-level metrics và service-level quota.

## 12. Quản lý tài nguyên trong test chạy song song

Parallelism có thể giảm wall-clock duration nhưng làm tăng tổng mức sử dụng tài nguyên. Khi số worker tăng:

- Mỗi worker có thể tạo runtime, browser hoặc database connection riêng.
- RAM tăng theo số process và fixture được giữ.
- CPU contention làm từng test chạy lâu hơn.
- Database và API test environment có thể bị quá tải.
- Shared data có thể gây race condition hoặc flaky test.
- Log và artifact tăng theo số worker.

Tăng worker theo từng bước nhỏ. Đo thời gian hoàn tất, peak CPU/RAM, queue, disk, failure rate và resource saturation sau mỗi lần thay đổi. Không chọn worker count chỉ dựa trên số core; hãy xét RAM trên mỗi worker và quota của service phụ trợ.

Với test cần isolation, ưu tiên namespace và dữ liệu riêng. Nếu không thể chia sẻ dependency an toàn, giảm concurrency hoặc dùng pool riêng thay vì để test tranh chấp state.

## 13. Giới hạn tài nguyên trong container và CI

Các nền tảng container/CI cung cấp cơ chế giới hạn tài nguyên khác nhau. Ví dụ trong Kubernetes có CPU/memory requests và limits; trong Docker có CPU quota và memory limit; runner CI có thể có giới hạn theo máy hoặc theo job.

Nguyên tắc chung:

- Request mô tả tài nguyên cần để scheduler xếp job.
- Limit đặt mức tối đa mà container được phép sử dụng.
- CPU limit có thể gây throttling thay vì kill process.
- Memory limit có thể dẫn đến OOM kill.
- Ephemeral storage limit bảo vệ disk dùng chung.
- Job timeout giới hạn thời gian chạy ở tầng CI.

Ví dụ Kubernetes:

~~~yaml
resources:
  requests:
    cpu: "1000m"
    memory: "2Gi"
    ephemeral-storage: "3Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
    ephemeral-storage: "5Gi"
~~~

Ví dụ trên chỉ minh họa cấu trúc khai báo. Cần kiểm tra semantics và policy của cluster/runner thực tế. Một số hệ thống không áp dụng mọi loại limit hoặc có overhead riêng cho agent và sidecar.

## 14. Theo dõi usage và cảnh báo

Một dashboard resource budget nên ghi nhận:

| Metric | Ý nghĩa |
| --- | --- |
| CPU utilization | Mức CPU đang dùng |
| CPU throttled time | Thời gian bị hạn chế CPU |
| CPU seconds per test/job | CPU time tích lũy |
| Memory working set | RAM thực tế đang chiếm |
| Peak memory | Đỉnh RAM trong run |
| OOM events | Số lần bị kill do thiếu RAM |
| Disk used/free | Dung lượng đã dùng và còn trống |
| Workspace/artifact size | Dung lượng theo run |
| Job duration | Thời lượng wall-clock |
| Timeout count | Số run vượt thời gian |
| Concurrency | Số job chạy cùng lúc |
| Queue wait | Thời gian chờ tài nguyên |

Cảnh báo nên phân biệt warning và critical. Ví dụ warning khi RAM peak thường xuyên vượt 80% budget; critical khi gần chạm hard limit hoặc có OOM event. Ngưỡng phần trăm chỉ là ví dụ; hãy xác định theo headroom và hành vi thực tế của runner.

Gắn metric với run ID, suite, commit SHA, runner type và attempt. Với hệ thống time-series, tránh dùng commit SHA hoặc run ID làm label nếu cardinality quá lớn; lưu chúng trong log, trace hoặc event store và liên kết bằng reference.

## 15. Xử lý khi vượt ngân sách

Khi một job vượt budget, trước tiên phân loại nguyên nhân:

1. Workload tăng hợp lệ do test scope hoặc data set thay đổi.
2. Resource leak trong test, browser hoặc service.
3. Concurrency quá cao hoặc runner thiếu capacity.
4. Dependency chậm hoặc mất phản hồi.
5. Cache miss, disk đầy hoặc artifact quá lớn.
6. Test bị treo, deadlock hoặc retry không giới hạn.
7. Thay đổi runtime, browser hoặc framework làm usage tăng.

Hành động theo loại tài nguyên:

| Sự cố | Kiểm tra | Hành động |
| --- | --- | --- |
| CPU throttling | CPU quota, host load, parallelism | Điều chỉnh request/limit hoặc concurrency |
| RAM gần limit/OOM | Heap, native memory, process con, peak | Tìm leak, giảm worker hoặc tăng budget có căn cứ |
| Disk đầy | Workspace, temp, database, artifact, cache | Dọn đúng lifecycle, quota và retention |
| Timeout | Queue/setup/execution, dependency latency | Tách timeout theo stage, xử lý bottleneck |
| Runner overload | Concurrent jobs, host utilization | Điều tiết queue, scale runner hoặc phân pool |

Không tự động retry vô hạn khi vượt budget. Retry có thể làm tăng tải và che nguyên nhân. Giữ log, metric và artifact đủ để chẩn đoán; nếu job bị kill trước khi report, ghi rõ kết quả là incomplete hoặc infrastructure failure thay vì gán test assertion failure.

## 16. Timeout và thời lượng chạy có thể tái lập

Để timeout có ý nghĩa, cần ghi rõ nó áp dụng cho stage nào và dùng clock nào. Một test case timeout khác với suite timeout hoặc job timeout. Khi timeout xảy ra, report nên có:

- Run ID, commit SHA, suite và test ID.
- Timestamp bắt đầu và kết thúc.
- Timeout limit và stage áp dụng.
- Queue wait, setup và execution duration.
- CPU/RAM/disk gần thời điểm timeout.
- Dependency health và network error.
- Attempt history và retry reason.
- Artifact còn lại sau khi job bị dừng.

Dùng deadline truyền xuống các thao tác con để tránh một request hoặc polling loop chạy vượt tổng thời gian. Với test bất đồng bộ, polling nên có deadline rõ ràng thay vì sleep vô hạn. Cleanup cần có thời gian riêng để không bị bỏ dở sau khi test timeout.

## 17. Bảo vệ artifact và lưu trữ

Artifact là bằng chứng phục vụ điều tra, nhưng cũng tiêu thụ disk và chi phí lưu trữ. Cần phân loại:

- Raw test report và summary.
- Log phục vụ debug.
- Screenshot, browser trace và video.
- Dump database hoặc fixture snapshot.
- Coverage và profiling output.
- File tạm và build cache.

Đặt retention theo giá trị điều tra, yêu cầu audit và dung lượng. Có thể giữ lâu hơn với run fail hoặc release gate, nhưng không được để policy này làm đầy runner workspace. Upload artifact ra storage phù hợp và dọn bản local sau khi xác nhận upload thành công.

Không lưu secret, token hoặc dữ liệu cá nhân nhạy cảm trong artifact. Redact thông tin trước khi upload và giới hạn quyền đọc theo policy.

## 18. Tích hợp budget vào CI/CD

Budget nên được khai báo và review như một phần cấu hình pipeline:

- Gán profile tài nguyên theo suite.
- Đặt CPU/RAM/disk limit ở tầng runner/container hỗ trợ.
- Đặt timeout theo test, suite và job.
- Giới hạn concurrency theo capacity và dependency quota.
- Thu thập resource metrics cùng test report.
- Cảnh báo khi usage tiến gần budget.
- Chặn hoặc cách ly job vượt hard limit theo policy.
- Theo dõi thay đổi budget qua pull request.
- Đo trước/sau khi thay runtime, browser hoặc test framework.
- Báo cáo budget violation và owner chịu trách nhiệm.

Không nên để mỗi test tự đặt resource limit tùy ý. Dùng profile chuẩn có owner và ngoại lệ được review. Nếu suite cần budget cao hơn, ghi lý do, thời hạn và số liệu hỗ trợ.

## 19. Ví dụ budget cho một runner

Giả sử runner có 4 CPU core, 8 GiB RAM và 40 GiB ephemeral disk. Nhóm giữ lại 20% cho host, agent và dao động tải. Mỗi integration job dự kiến cần 1,5 core, 2 GiB RAM và 5 GiB disk.

| Tài nguyên | Tổng | Dành cho test (80%) | Mỗi job | Capacity ước lượng |
| --- | ---: | ---: | ---: | ---: |
| CPU | 4 core | 3,2 core | 1,5 core | 2 job |
| RAM | 8 GiB | 6,4 GiB | 2 GiB | 3 job |
| Disk | 40 GiB | 32 GiB | 5 GiB | 6 job |

CPU là giới hạn nhỏ nhất, do đó concurrency ban đầu không vượt quá 2 job. Trước khi áp dụng rộng, chạy thử ở concurrency 1 và 2, đo peak usage và thời gian. Nếu CPU throttling hoặc RAM peak tăng mạnh, điều chỉnh lại profile hoặc concurrency.

Ví dụ này chưa tính quota database, network và service phụ trợ. Nếu database chỉ chịu được hai integration job đồng thời, dependency quota cũng giới hạn concurrency ở mức 2. Nếu quota chỉ cho phép một job, concurrency thực tế phải là 1.

## 20. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đặt RAM bằng đúng heap size | Native memory và process con gây OOM | Chừa headroom và đo container peak |
| Dùng một timeout cho mọi suite | Test hợp lệ bị timeout hoặc test treo chiếm runner | Đặt timeout theo tầng và stage |
| Tăng worker chỉ dựa trên số CPU | RAM hoặc dependency bị quá tải | Tính capacity theo tài nguyên nhỏ nhất |
| Không đo disk tạm | Job fail khi ghi report hoặc database | Theo dõi workspace, temp và artifact |
| Retry job OOM liên tục | Tăng tải và không giải quyết leak | Điều tra peak memory và process |
| Dùng trung bình thay peak | Bỏ qua spike làm job bị kill | Theo dõi peak và percentile |
| Giới hạn CPU quá thấp | Throttling kéo dài duration | So sánh quota, CPU time và wall-clock |
| Xóa toàn bộ artifact khi job fail | Mất bằng chứng điều tra | Retention theo trạng thái và giá trị |
| Chạy load test chung runner PR | Làm sai metric và ảnh hưởng job khác | Tách pool hoặc lịch chạy |
| Đặt budget không có owner | Ngưỡng nhanh lỗi thời | Gắn owner và review định kỳ |

## 21. Checklist quản lý ngân sách tài nguyên

- [ ] Xác định budget ở cấp test, suite, job, runner và dependency.
- [ ] Đo baseline CPU, RAM, disk và thời lượng trên workload đại diện.
- [ ] Theo dõi peak usage, percentile và biến thiên giữa các lần chạy.
- [ ] Phân biệt CPU time với wall-clock duration.
- [ ] Có RAM headroom cho native memory và process con.
- [ ] Có quota cho workspace, temp, database và artifact.
- [ ] Đặt timeout riêng cho test case, suite, job và pipeline.
- [ ] Tính concurrency theo CPU, RAM, disk và dependency quota.
- [ ] Cô lập dữ liệu, process, volume và namespace giữa các run.
- [ ] Đo ảnh hưởng của parallelism đến duration và flaky rate.
- [ ] Có dashboard và cảnh báo cho throttling, OOM, disk pressure và timeout.
- [ ] Phân loại budget violation theo nguyên nhân.
- [ ] Giữ artifact cần thiết và xóa dữ liệu tạm đúng lifecycle.
- [ ] Version hóa budget profile và review ngoại lệ.
- [ ] Kiểm tra lại budget sau khi đổi runtime, framework, test data hoặc runner.

Quản lý ngân sách CPU, RAM, lưu trữ và thời lượng chạy giúp test suite sử dụng tài nguyên có kiểm soát, giảm tranh chấp và tạo kết quả ổn định. Khi budget được đo từ baseline, phân bổ theo đặc tính suite, giới hạn concurrency theo tài nguyên nhỏ nhất, theo dõi peak usage và tích hợp guardrail vào CI/CD, nhóm có thể giữ thời gian phản hồi trong mục tiêu mà không làm giảm độ bao phủ hoặc mất bằng chứng kiểm thử.
