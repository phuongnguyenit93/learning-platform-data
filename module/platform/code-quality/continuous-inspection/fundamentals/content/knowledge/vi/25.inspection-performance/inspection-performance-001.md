# Đo thời gian build, kiểm thử, phân tích, truyền dữ liệu và chờ xử lý

Đánh giá chất lượng mã liên tục cần tạo phản hồi đủ nhanh để lập trình viên có thể sửa vấn đề ngay trong lúc làm việc. Một pipeline có thể build rất nhanh nhưng mất nhiều phút chạy test; scanner có thể phân tích xong tại runner nhưng report phải chờ truyền lên server; server có thể nhận report nhanh nhưng xếp hàng lâu trước khi tính Quality Gate. Nếu chỉ nhìn tổng thời gian pipeline, nhóm không biết giai đoạn nào đang làm chậm phản hồi.

Để cải thiện hiệu năng, cần đo riêng thời gian build, kiểm thử, phân tích, truyền dữ liệu và chờ xử lý; phân biệt thời gian thực thi với thời gian chờ; sau đó xác định đường găng (critical path) và tối ưu điểm nghẽn dựa trên dữ liệu. Mục tiêu là rút ngắn thời gian phản hồi mà vẫn giữ độ tin cậy của test, finding, coverage và Quality Gate.

## 1. Hiểu đúng thời gian của một pipeline

Thời gian pipeline không chỉ là tổng thời gian các lệnh chạy. Một lần chạy CI có thể bao gồm thời gian chờ runner, thời gian thực thi job, thời gian tải artifact, thời gian chờ server xử lý và thời gian chờ hệ thống SCM cập nhật trạng thái.

Các khái niệm cần phân biệt:

- **Queue time:** thời gian job/pipeline chờ runner hoặc tài nguyên thực thi.
- **Execution time:** thời gian một job hoặc công cụ thực sự chạy.
- **Wall-clock duration:** thời gian thực tế trôi qua từ lúc bắt đầu tới khi hoàn tất, bao gồm cả chờ.
- **CPU time:** thời gian CPU thực sự được tiến trình sử dụng; có thể thấp hơn wall-clock nếu tiến trình chờ I/O hoặc tài nguyên.
- **Transfer time:** thời gian đóng gói, tải lên, tải xuống và giải nén artifact/report.
- **Server processing time:** thời gian nền tảng nhận và xử lý report, tính measures và Quality Gate.
- **End-to-end feedback time:** thời gian từ khi commit/PR được gửi tới khi lập trình viên nhận được kết quả cuối.

Ví dụ, một job scanner có wall-clock duration 7 phút nhưng CPU time chỉ 2 phút. Phần còn lại có thể là thời gian khởi động JVM, tải plugin, chờ mạng, upload report hoặc đợi server. Chỉ tăng CPU cho runner chưa chắc cải thiện được toàn bộ thời gian này.

## 2. Chia pipeline thành các giai đoạn có thể đo

Nên định nghĩa các mốc đo nhất quán để mọi lần chạy có thể so sánh.

| Giai đoạn | Điểm bắt đầu/kết thúc | Dữ liệu nên thu |
|---|---|---|
| Checkout/prepare | Bắt đầu checkout tới khi source và toolchain sẵn sàng | Queue time, clone/fetch time, cache restore, setup JDK |
| Build | Bắt đầu compile/package tới khi build hoàn tất | Wall-clock, CPU, cache hit/miss, compiler task duration |
| Test | Bắt đầu test runner tới khi test kết thúc | Unit/integration duration, số test, retry, flaky/failure |
| Coverage/report generation | Bắt đầu instrument/aggregate tới khi report được tạo | Thời gian tạo report, kích thước, số file/line |
| Static analysis | Scanner bắt đầu xử lý source tới khi hoàn tất phân tích cục bộ | Scanner duration, source files, rules, memory, CPU |
| Data transfer | Bắt đầu đóng gói/upload tới khi server nhận report | Payload size, upload/download duration, retry, lỗi mạng |
| Server processing | Server nhận task tới khi analysis hoàn tất | Queue duration, compute duration, trạng thái task |
| Quality Gate wait | CI bắt đầu đợi tới khi nhận kết quả cuối | Thời gian chờ, số lần poll, webhook delay, timeout |
| PR feedback | Commit/PR được cập nhật tới khi check/annotation hiển thị | End-to-end feedback duration |

Không phải pipeline nào cũng có các bước riêng biệt. Ví dụ, scanner có thể tạo report và upload trong cùng một tiến trình; khi đó cần dùng log timestamp, scanner report hoặc telemetry của server để tách thời gian nếu công cụ cung cấp.

### Sơ đồ các mốc đo

```mermaid
flowchart TD
    A[Commit/PR được cập nhật] --> B[Queue và checkout]
    B --> C[Build]
    C --> D[Test]
    D --> E[Coverage và report]
    E --> F[Static analysis]
    F --> G[Đóng gói và upload]
    G --> H[Server queue]
    H --> I[Server processing]
    I --> J[Quality Gate]
    J --> K[PR check/feedback]
```

Trong pipeline thực tế, build, lint, unit test và một số scan có thể chạy song song. Sơ đồ trên mô tả quan hệ dữ liệu khái quát; nó không có nghĩa mọi bước luôn phải chạy tuần tự.

## 3. Đo thời gian đúng cách

### Dùng timestamp và định danh chung

Mỗi lần chạy nên có các định danh để liên kết số liệu:

- Pipeline/run ID.
- Job ID và stage.
- Repository/project.
- Commit SHA, branch và PR ID.
- Analysis ID hoặc task ID của nền tảng chất lượng nếu có.
- Tool name và version.
- Thời điểm bắt đầu, kết thúc và trạng thái.

Timestamp nên được ghi theo UTC hoặc định dạng có múi giờ. Khi đo khoảng thời gian trong cùng một tiến trình, ưu tiên đồng hồ monotonic do hệ thống hoặc công cụ đo cung cấp, vì đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh trong lúc chạy.

Không nên nối log chỉ dựa vào thứ tự dòng nếu job chạy song song hoặc log đến trễ. Hãy dùng run ID, job ID, commit SHA và timestamp để ghép dữ liệu.

### Đo wall-clock thay vì chỉ cộng CPU time

Người phát triển cảm nhận thời gian chờ từ lúc push tới khi có phản hồi. Vì vậy, wall-clock duration và end-to-end feedback time thường quan trọng hơn tổng CPU time. CPU time vẫn hữu ích để tìm bước tiêu thụ tài nguyên, nhưng không cho biết pipeline đang chờ runner, network hay server.

### Không trộn thời gian của các lần chạy khác nhau

Không nên lấy build duration của một run, test duration của run khác và server processing time của một analysis khác rồi cộng thành một pipeline giả định. Các mốc phải cùng run ID và revision. Nếu một job được retry, cần giữ cả thời gian lần đầu và thời gian retry để hiểu tổng trải nghiệm.

## 4. Đo từng giai đoạn cụ thể

### 4.1. Checkout và chuẩn bị môi trường

Thời gian chuẩn bị có thể gồm:

- Chờ runner.
- Clone repository và fetch Git history.
- Tải hoặc khôi phục cache dependency.
- Cài JDK, SDK, build tool hoặc scanner.
- Tải container image.
- Khởi động service phụ trợ cho integration test.

Nếu checkout chiếm phần lớn thời gian, hãy xem repository size, shallow/full history, số lượng submodule, network và cache. Tuy nhiên, không cắt Git history tùy tiện nếu scanner cần blame, merge base hoặc PR analysis. Cần giữ đủ metadata cho kết quả chính xác.

### 4.2. Build

Đo riêng compile, resource processing, code generation, packaging và các task/plugin build. Build chậm có thể do:

- Dependency resolve hoặc tải artifact.
- Build cache không hiệu quả.
- Compile nhiều module dù chỉ một module thay đổi.
- Code generation hoặc annotation processing.
- Plugin chạy nhiều lần hoặc cấu hình sai.
- CPU/RAM giới hạn hoặc GC quá nhiều.
- Build phụ thuộc network hoặc dịch vụ bên ngoài.

Với Maven có thể dùng log thời gian của build/plugin hoặc profiler phù hợp. Với Gradle, Build Scan và task execution report có thể giúp xác định task tốn thời gian. Chỉ bật công cụ profiling phù hợp với chính sách dữ liệu của tổ chức; build scan có thể chứa metadata dự án.

### 4.3. Kiểm thử

Test thường là một phần đáng kể của thời gian phản hồi. Hãy tách:

- Unit test.
- Integration test.
- End-to-end test.
- Test khởi động service/container.
- Test retry hoặc test bị flaky.

Đo thời gian theo suite, module hoặc class để tìm nhóm test chậm. Đồng thời theo dõi số test, số lần retry và tỷ lệ flaky. Một test suite nhanh nhưng phải retry thường xuyên có thể làm thời gian phản hồi p90 xấu và giảm độ tin cậy.

Không tối ưu bằng cách bỏ test quan trọng khỏi required pipeline. Có thể chia test thành nhóm phản hồi nhanh và nhóm sâu hơn, nhưng cần giữ điều kiện bắt buộc phù hợp trước merge/release.

### 4.4. Coverage và tạo report

Coverage có thể cần instrument bytecode, hợp nhất dữ liệu từ nhiều test task, sinh XML/HTML và lọc source. Đo riêng thời gian test execution với thời gian report generation để xác định chi phí nằm ở đâu.

Kiểm tra:

- Report có được tạo nhiều lần không?
- Nhiều module có thể hợp nhất report song song hay không?
- Có đang sinh HTML report lớn dù CI chỉ cần XML không?
- Scanner có đọc nhầm report cũ từ cache không?
- Report có khớp commit SHA và source path không?

Không bỏ report bắt buộc để tiết kiệm thời gian nếu Quality Gate cần coverage. Nếu có thể, chỉ tạo định dạng cần thiết cho CI và lưu report chi tiết theo chính sách.

### 4.5. Static analysis và scanner

Thời gian phân tích phụ thuộc:

- Số lượng source file và kích thước codebase.
- Ngôn ngữ, rule set và độ phức tạp analyzer.
- Việc phân tích bytecode hoặc metadata build.
- Số lượng plugin và analyzer được bật.
- Cache analyzer và trạng thái warm/cold.
- CPU, memory, I/O và GC.
- Phạm vi source/test/exclusion.

Hãy ghi phiên bản scanner, analyzer và Quality Profile để so sánh công bằng. Nâng cấp analyzer có thể làm thời gian chạy thay đổi; đồng thời có thể phát hiện thêm issue nên không nên đánh giá nâng cấp chỉ bằng duration.

### 4.6. Truyền dữ liệu và upload report

Đo thời gian đóng gói, nén, upload, retry và xác nhận server nhận report. Payload lớn có thể do:

- Report HTML hoặc log không cần thiết.
- Artifact bị upload lặp ở nhiều job.
- Quá nhiều file generated hoặc source được đưa vào report.
- Scanner upload lại do retry hoặc lỗi kết nối.
- Network giữa runner và server có độ trễ hoặc băng thông thấp.

Chỉ loại bỏ dữ liệu không cần cho phân tích và audit. Không bỏ finding, coverage hoặc metadata revision bắt buộc chỉ để payload nhỏ hơn.

### 4.7. Chờ server xử lý và Quality Gate

Sau khi report được gửi, nền tảng chất lượng có thể đưa analysis task vào queue rồi xử lý bất đồng bộ. Thời gian chờ có thể bao gồm:

- Thời gian report chờ trong queue.
- Thời gian Compute Engine hoặc worker xử lý.
- Thời gian cập nhật database/measures/issues.
- Độ trễ webhook hoặc thời gian giữa các lần polling của CI.
- Thời gian CI chờ Quality Gate status cuối.

Nếu scanner upload xong nhanh nhưng pipeline còn chờ lâu, cần phân tích server queue và processing time thay vì tiếp tục tối ưu build. Khi server có nhiều project gửi report cùng lúc, queue có thể tăng dù từng analysis không nặng.

## 5. Phân biệt thời gian xử lý với thời gian chờ

Một giai đoạn có duration cao không nhất thiết dùng nhiều CPU. Hãy tách thành các loại thời gian khi công cụ cung cấp:

| Loại thời gian | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Queue wait | Job hoặc analysis task chờ được cấp tài nguyên | Runner capacity, server worker concurrency, lịch chạy |
| CPU processing | CPU usage cao trong lúc chạy | Thuật toán, số file, rule, số worker, tài nguyên |
| I/O wait | CPU thấp nhưng job chậm | Disk, filesystem, cache, artifact read/write |
| Network wait | Upload/download chậm hoặc retry | Băng thông, DNS, proxy, TLS, registry/server location |
| Polling delay | Server hoàn tất nhưng CI nhận kết quả muộn | Poll interval, webhook delivery, integration |
| Resource contention | Duration tăng khi nhiều job chạy cùng lúc | CPU/RAM/IO contention, concurrency limit |

Ví dụ, nếu server hoàn tất analysis sau 40 giây nhưng CI chỉ kiểm tra trạng thái mỗi 30 giây, CI có thể phát hiện kết quả muộn thêm gần một chu kỳ polling. Tăng tài nguyên server không giải quyết độ trễ do polling; cần dùng webhook hoặc interval phù hợp theo khả năng nền tảng.

## 6. Tính critical path khi có job chạy song song

Pipeline thường có nhiều job chạy đồng thời. Tổng thời gian pipeline không phải tổng duration của mọi job.

Ví dụ:

```text
Checkout (1 phút)
    |
    +--> Build (4 phút) --> Static analysis (3 phút) --+
    |                                                  |
    +--> Unit tests (6 phút) --> Coverage report (1 phút) +--> Upload (1 phút)
                                                       |
                                                       +--> Server wait (2 phút)
```

Trong ví dụ, build và unit test chạy song song. Nhánh unit test + coverage dài hơn nhánh build + analysis, nên nó chi phối thời điểm upload bắt đầu. Cải thiện static analysis 3 phút xuống 2 phút có thể không làm end-to-end time giảm nếu unit test vẫn là nhánh dài nhất.

### Cách xác định đường găng

1. Lấy start/end time của từng job và task.
2. Lấy quan hệ dependency giữa job, không chỉ thứ tự hiển thị trong UI.
3. Tính thời gian trên từng đường phụ thuộc.
4. Xác định đường có tổng thời gian dài nhất tới kết quả cuối.
5. Ưu tiên tối ưu task trên đường găng hoặc giảm thời gian chờ tài nguyên.
6. Đo lại sau thay đổi vì đường găng có thể chuyển sang nhánh khác.

Nếu job đang chờ runner, việc tối ưu code trong job chưa chắc giảm được thời gian pipeline. Nếu nhiều job độc lập chạy tuần tự do cấu hình dependency thừa, thay đổi graph có thể cải thiện đáng kể hơn nâng cấp CPU.

## 7. Thiết lập baseline và chỉ số hiệu năng

Không nên kết luận pipeline “chậm” chỉ từ một lần chạy. Build có thể thay đổi theo cache, tải runner, kích thước PR, số test và tải server.

Nên theo dõi:

- **Median (p50):** thời gian điển hình.
- **p90/p95:** trải nghiệm ở các lần chạy chậm hơn.
- **Maximum:** hữu ích để tìm outlier, nhưng nhạy với sự cố đơn lẻ.
- **Queue time:** thời gian chờ runner/server.
- **Stage duration:** duration của build, test, analysis, upload và gate wait.
- **End-to-end feedback time:** từ push tới kết quả cuối trên PR.
- **Failure/retry rate:** tỷ lệ job phải chạy lại hoặc thất bại do hạ tầng.
- **Resource usage:** CPU, memory, disk I/O, network và GC khi có thể đo.

### Baseline phải so sánh cùng điều kiện

Khi so sánh trước/sau tối ưu, hãy kiểm soát hoặc ghi nhận:

- Cùng loại pipeline (PR, main branch, release).
- Cùng phạm vi module/source hoặc điều chỉnh theo kích thước thay đổi.
- Cùng phiên bản JDK, build tool, scanner và rule profile.
- Cache warm hay cold.
- Cùng loại runner hoặc ghi rõ khác biệt tài nguyên.
- Số lượng test và report.
- Tải server và queue tại thời điểm chạy.

Nếu không thể giữ mọi điều kiện giống nhau, hãy thu thập đủ mẫu và phân nhóm để tránh so sánh sai.

### Ví dụ bảng baseline

Các số liệu dưới đây chỉ minh họa cách ghi nhận:

| Giai đoạn | p50 trước | p90 trước | p50 sau | Ghi chú |
|---|---:|---:|---:|---|
| Checkout/prepare | 1m 20s | 2m 10s | 1m 05s | Cache dependency ổn định hơn |
| Build | 3m 40s | 5m 00s | 3m 35s | Không thay đổi đáng kể |
| Unit test | 5m 10s | 7m 30s | 4m 20s | Chia suite theo module và chạy song song |
| Coverage report | 55s | 1m 20s | 48s | Giảm report trung gian không cần thiết |
| Static analysis | 2m 30s | 3m 20s | 2m 25s | Cache analyzer được giữ ổn định |
| Upload | 35s | 1m 10s | 25s | Giảm artifact dư thừa |
| Server queue/compute | 1m 40s | 4m 00s | 1m 30s | Queue giảm ở giờ cao điểm |

Không cộng trực tiếp các p50/p90 của từng giai đoạn nếu chúng chạy song song. End-to-end duration cần được đo riêng trên từng run.

## 8. Tối ưu checkout, build và dependency resolution

Các biện pháp có thể cân nhắc:

- Dùng Maven/Gradle Wrapper để tránh tải build tool khác nhau mỗi lần.
- Cache dependency theo key chứa wrapper, lockfile và cấu hình liên quan.
- Dùng repository manager gần runner để giảm network latency.
- Tránh resolve dependency lặp trong nhiều job nếu có thể tái sử dụng artifact an toàn.
- Dùng build cache khi task có thể cache đúng và cache key phản ánh input.
- Chỉ build module cần thiết cho fast feedback nếu quan hệ phụ thuộc được hiểu rõ.
- Tách code generation hoặc task nặng để có thể quan sát duration riêng.
- Cấp tài nguyên runner phù hợp với profile thực tế.

### Cache cần được kiểm soát

Cache cũ hoặc sai key có thể làm kết quả không nhất quán. Cache key nên phản ánh các yếu tố ảnh hưởng như JDK, wrapper version, lockfile, plugin config và OS khi cần. Tách cache giữa nhánh tin cậy và pipeline từ fork nếu có rủi ro ghi cache không tin cậy.

Cache là cơ chế tăng tốc, không phải nguồn bảo đảm dependency đúng. Vẫn cần version pinning, dependency verification và khả năng build sạch khi cache bị xóa.

## 9. Tối ưu kiểm thử mà không làm giảm độ tin cậy

Test là phần quan trọng để bảo vệ thay đổi. Các hướng tối ưu:

- Phân loại unit, integration và end-to-end test.
- Chạy song song các test độc lập.
- Chia suite lớn thành shard cân bằng theo thời gian lịch sử.
- Loại bỏ setup/teardown dư thừa và tái sử dụng fixture an toàn.
- Dùng test container/service khởi động đúng nhu cầu, không khởi động lại không cần thiết.
- Tìm và sửa flaky test thay vì retry vô hạn.
- Chỉ chạy test liên quan trong fast feedback nếu dependency mapping đủ tin cậy.
- Vẫn chạy required test đầy đủ ở giai đoạn bắt buộc trước merge/release.

Không nên giảm coverage threshold, bỏ test hồi quy hoặc đánh dấu test skip chỉ để cải thiện số phút pipeline. Tối ưu phải giữ hoặc nâng chất lượng bằng chứng.

## 10. Tối ưu static analysis và scanner

Một số hướng có thể thử:

- Dùng scanner/plugin version ổn định và tương thích với build tool.
- Tránh chạy phân tích cùng một source revision nhiều lần trong cùng pipeline nếu không cần.
- Bảo đảm bytecode và report cần thiết đã được tạo trước khi scanner chạy.
- Cấu hình source/test/generated directories và exclusions chính xác.
- Loại khỏi phân tích những file sinh tự động hoặc vendor code theo chính sách, không loại mã nghiệp vụ chỉ vì có nhiều finding.
- Tận dụng cache analyzer khi sản phẩm hỗ trợ và cache được quản lý đúng.
- Chạy scan độc lập song song với test nếu không có dependency, nhưng tổng hợp chỉ sau khi mọi report bắt buộc sẵn sàng.
- Theo dõi thời gian theo ngôn ngữ, module hoặc analyzer để tìm rule/plugin tốn kém.

### Full analysis và PR analysis

Có thể có khác biệt giữa phân tích toàn bộ branch và phân tích PR/new code. Một số nền tảng tối ưu PR analysis bằng cách tập trung vào thay đổi, trong khi vẫn cần lịch sử hoặc dữ liệu nền từ branch chính.

Không nên tắt full analysis định kỳ chỉ vì PR analysis nhanh hơn. Full analysis giúp phát hiện thay đổi cấu hình, finding lịch sử và vấn đề ngoài diff. Hãy thiết kế lịch chạy phù hợp: phản hồi nhanh cho PR và phân tích đầy đủ theo chu kỳ hoặc trước release.

## 11. Tối ưu truyền report và artifact

Đo payload size cùng thời gian upload để biết vấn đề do dữ liệu hay network.

Biện pháp:

- Chỉ tạo report định dạng cần thiết cho scanner và audit.
- Tránh upload lại cùng artifact ở nhiều stage.
- Nén file lớn nếu nền tảng hỗ trợ và chi phí nén thấp hơn lợi ích truyền tải.
- Dùng storage/artifact registry gần runner và server.
- Kiểm tra DNS, proxy, TLS và retry khi upload bất thường.
- Giới hạn log debug không cần thiết, nhưng giữ log đủ để chẩn đoán.
- Đặt retention cho artifact theo mục đích thay vì giữ mọi file tạm vô thời hạn.

Không được giảm payload bằng cách bỏ report bắt buộc, finding, coverage hoặc revision metadata. Nếu report bị thiếu, Quality Gate có thể không đáng tin cậy dù pipeline chạy nhanh hơn.

## 12. Tối ưu hàng đợi và thời gian xử lý phía server

Khi nhiều pipeline cùng gửi report, nền tảng chất lượng có thể có queue. Cần phân biệt queue time với compute time.

### Nếu queue time cao

- Kiểm tra số lượng analysis được gửi đồng thời.
- Xem thời điểm cao điểm và lịch pipeline.
- Cân nhắc giãn lịch full analysis định kỳ.
- Kiểm tra giới hạn worker hoặc concurrency theo sản phẩm/edition.
- Tránh gửi analysis trùng cho cùng commit do retry hoặc cấu hình job lặp.

### Nếu compute time cao

- Kiểm tra kích thước project, số file và rule/analyzer đang bật.
- Xem log hoặc telemetry của server để xác định task tốn thời gian.
- Kiểm tra CPU, memory, garbage collection và database theo kiến trúc triển khai.
- Đánh giá plugin hoặc phiên bản analyzer mới làm thay đổi workload.
- Tối ưu cấu hình server theo tài liệu sản phẩm và tải thực tế.

Không nên tăng worker hoặc tài nguyên server theo cảm tính. Cần theo dõi queue depth, task duration, CPU/RAM và lỗi trước/sau thay đổi. Một server nhiều worker hơn nhưng thiếu CPU hoặc database capacity có thể làm contention tăng.

## 13. Polling, webhook và chờ Quality Gate

Nếu CI phải chờ analysis server xử lý xong, cơ chế nhận kết quả ảnh hưởng tới end-to-end time.

- **Polling:** CI hỏi trạng thái theo chu kỳ. Chu kỳ quá dài làm phản hồi trễ; quá ngắn tạo nhiều request không cần thiết.
- **Webhook:** server thông báo khi task hoàn tất. Cần bảo vệ endpoint, xác minh nguồn và xử lý sự kiện lặp hoặc đến sai thứ tự.
- **Scanner wait mode:** scanner hoặc integration chờ Quality Gate theo cơ chế có sẵn. Cần cấu hình timeout và phiên bản tương thích.

Khi chọn cơ chế, xem xét độ tin cậy, bảo mật, độ trễ và khả năng retry. Timeout không nên tự chuyển thành pass. Nếu server chưa trả kết quả, trạng thái cần được hiển thị là pending/unknown hoặc failure theo chính sách required check.

## 14. Ví dụ đo các giai đoạn trong pipeline

Ví dụ sau minh họa cách ghi timestamp và định danh cho từng bước. Cú pháp biến và lệnh cụ thể cần điều chỉnh theo CI platform:

```bash
set -eu

echo "run_id=${CI_PIPELINE_ID:-local}"
echo "commit_sha=$(git rev-parse HEAD)"

date -u +"checkout_ready_at=%Y-%m-%dT%H:%M:%SZ"
./mvnw -B -DskipTests compile
date -u +"build_finished_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B test
date -u +"tests_finished_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B jacoco:report
date -u +"coverage_report_ready_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B sonar:sonar
date -u +"scanner_command_finished_at=%Y-%m-%dT%H:%M:%SZ"
```

Đây là ví dụ minh họa cho timestamp thô, không phải cách đo chính xác nhất cho mọi hệ điều hành. `date` chỉ ghi mốc UTC; để tính duration đáng tin cậy, nên dùng timing của CI hoặc đồng hồ monotonic trong script. Ví dụ cũng tách lệnh compile/test/report để minh họa, nhưng dự án thực tế cần tránh build lặp và có thể dùng một lần `verify` đã cấu hình đầy đủ.

### Ví dụ bản ghi metric

```json
{
  "run_id": "ci-4812",
  "commit_sha": "4a9c21e",
  "stages": {
    "checkout_seconds": 42,
    "build_seconds": 185,
    "unit_test_seconds": 310,
    "coverage_report_seconds": 18,
    "scanner_seconds": 146,
    "upload_seconds": 21,
    "server_queue_seconds": 35,
    "server_compute_seconds": 54,
    "quality_gate_wait_seconds": 12
  },
  "end_to_end_seconds": 487
}
```

Số liệu chỉ minh họa. Trong thực tế, các stage có thể chạy song song nên không nhất thiết cộng duration của từng stage ra đúng `end_to_end_seconds`. Nên ghi start/end timestamp và dependency graph để tính critical path.

## 15. Ví dụ phân tích điểm nghẽn

Giả sử p90 end-to-end feedback time tăng từ 9 phút lên 15 phút trong hai tuần. Nhóm không nên lập tức tăng runner size. Hãy phân rã:

| Giai đoạn | Trước | Hiện tại | Nhận xét |
|---|---:|---:|---|
| Queue runner | 30s | 2m 40s | Runner thiếu capacity vào giờ cao điểm |
| Checkout/build | 2m 10s | 2m 20s | Tương đối ổn định |
| Unit test | 3m 30s | 4m 00s | Tăng nhẹ do test mới |
| Scanner/upload | 1m 40s | 1m 55s | Tăng nhẹ |
| Server queue/compute | 1m 10s | 3m 20s | Queue server tăng rõ |
| PR status update | 40s | 45s | Ổn định |

Hai điểm nghẽn chính là queue runner và server queue. Nhóm có thể phân tích lịch chạy, concurrency, số job gửi đồng thời và tải server. Tối ưu test 30 giây có thể hữu ích nhưng không giải quyết phần lớn mức tăng 6 phút.

Sau khi điều chỉnh, cần đo lại cùng nhóm pipeline và theo dõi cả p50/p90, queue depth, failure rate và chất lượng kết quả. Nếu duration giảm nhưng report thiếu hoặc gate không còn được chờ, đó không phải cải thiện hợp lệ.

## 16. Các sai lầm khi tối ưu hiệu năng kiểm tra

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chỉ nhìn tổng thời gian pipeline | Không biết giai đoạn nào gây chậm | Đo từng stage và queue/wait riêng |
| Cộng duration của job song song | Ước lượng sai end-to-end time | Dùng dependency graph và critical path |
| Chỉ đo một lần | Bị ảnh hưởng bởi cache, tải runner và outlier | Theo dõi p50/p90 qua nhiều lần chạy |
| Tăng CPU trước khi đo | Tăng chi phí nhưng không giải quyết network/queue | Phân loại CPU, I/O, network và wait |
| Tắt test hoặc rule để chạy nhanh | Mất bằng chứng và giảm chất lượng | Tối ưu execution, cache và concurrency an toàn |
| Dùng cache không kiểm soát | Có thể dùng artifact cũ hoặc sai revision | Cache key rõ, verification và clean build |
| Giảm report bằng cách bỏ coverage/finding | Quality Gate thiếu dữ liệu | Giảm file dư thừa nhưng giữ report bắt buộc |
| Poll server quá dày | Tăng tải mà không giảm đáng kể độ trễ | Dùng webhook hoặc interval hợp lý |
| Tăng server worker không đo tải | Có thể tạo contention CPU/database | Đo queue depth và compute resource trước |
| So sánh run khác điều kiện | Kết luận tối ưu sai | Chuẩn hóa runner, tool version, scope và cache state |

## 17. Checklist đo và tối ưu pipeline

- [ ] Có run ID, commit SHA, branch/PR và analysis ID để liên kết dữ liệu.
- [ ] Đo queue time và execution time riêng.
- [ ] Đo build, test, coverage/report generation và scanner riêng.
- [ ] Đo upload/transfer time, payload size và retry.
- [ ] Đo server queue, processing time và Quality Gate wait.
- [ ] Đo end-to-end feedback time từ push tới PR check cuối.
- [ ] Dùng timestamp có timezone và đồng hồ phù hợp để tính duration.
- [ ] Có baseline p50/p90 theo loại pipeline và quy mô thay đổi.
- [ ] Xác định critical path khi job chạy song song.
- [ ] Kiểm tra cache key và tính đúng của artifact được tái sử dụng.
- [ ] Giữ nguyên test, coverage, finding và metadata bắt buộc khi tối ưu.
- [ ] Phân biệt polling delay với server processing delay.
- [ ] Đo queue depth và tài nguyên server trước khi tăng concurrency.
- [ ] Chạy lại nhiều lần sau thay đổi và so sánh cùng điều kiện.
- [ ] Theo dõi failure rate, flaky test và tính đầy đủ của report cùng với duration.

## Kết luận

Muốn rút ngắn thời gian phản hồi của Continuous Inspection, nhóm cần nhìn pipeline như một chuỗi các giai đoạn có thể đo: chuẩn bị/checkout, build, test, coverage, static analysis, truyền report, server queue/processing và chờ Quality Gate. Tách wall-clock, CPU, queue và network time giúp tìm đúng điểm nghẽn; dependency graph giúp xác định critical path khi job chạy song song. Sau khi có baseline p50/p90 và metadata theo run/commit, nhóm có thể tối ưu cache, build, test, scanner, upload hoặc năng lực server theo bằng chứng. Hiệu năng chỉ được cải thiện thực sự khi thời gian phản hồi giảm mà report vẫn đầy đủ, kết quả vẫn gắn đúng revision và các kiểm tra chất lượng bắt buộc vẫn được thực hiện.
