# Thiết lập điều kiện chạy tiếp hoặc dừng khi một stage thất bại

Một pipeline CI/CD thường gồm nhiều stage như build, unit test, integration test, security scan, đóng gói, deploy và smoke test. Khi một stage thất bại, pipeline phải quyết định những công việc nào được phép tiếp tục, công việc nào cần dừng và công việc nào vẫn phải chạy để thu thập bằng chứng hoặc dọn tài nguyên. Nếu mọi lỗi đều dừng toàn bộ pipeline, nhóm có thể mất test report và log cần thiết. Nếu mọi lỗi đều được bỏ qua, pipeline có thể triển khai một artifact không đạt chất lượng.

**Thiết lập điều kiện chạy tiếp hoặc dừng khi một stage thất bại** là thiết kế quy tắc điều phối pipeline dựa trên kết quả stage, quan hệ phụ thuộc, mức độ nghiêm trọng và mục tiêu của từng công việc. Quy tắc cần phân biệt failure có tính chặn release, failure chỉ mang tính cảnh báo, công việc hậu kiểm luôn phải chạy và các bước chỉ được thực hiện khi điều kiện an toàn được đáp ứng.

Bài học này trình bày cách mô hình hóa stage outcome, xây dựng dependency graph, áp dụng fail-fast và continue-on-error, giữ nguyên trạng thái lỗi khi chạy cleanup/report, xử lý retry/cancel/timeout, và thiết kế gate trước khi deploy. Các ví dụ minh họa với GitHub Actions, GitLab CI và Jenkins giúp chuyển chính sách thành cấu hình cụ thể.

Sau bài học, người học có thể:

- Phân biệt trạng thái success, failure, skipped, canceled, timed out, unstable và allowed failure.
- Thiết kế dependency graph và điều kiện chạy của từng stage/job.
- Chọn khi nào cần fail-fast, khi nào cần tiếp tục để thu thập bằng chứng.
- Dùng điều kiện always/finally/post để chạy cleanup, report và artifact upload.
- Dùng continue-on-error hoặc allow_failure có kiểm soát mà không che lỗi.
- Phân biệt retry một step, retry một job và rerun toàn pipeline.
- Thiết lập quality gate, security gate và deployment gate.
- Xử lý pipeline bị hủy, timeout hoặc mất runner.
- Thiết kế pipeline cho nhánh pull request, main branch và release.
- Kiểm thử các nhánh điều kiện để bảo đảm pipeline phản ứng đúng với từng failure.

## 1. Vì sao cần quy tắc chạy tiếp hoặc dừng?

Một stage thất bại có thể ảnh hưởng tới nhiều công việc phía sau. Ví dụ, nếu compile thất bại thì package không thể tạo hợp lệ; nhưng test report của một job khác đã hoàn tất vẫn cần được upload. Nếu lint thất bại, có thể vẫn muốn chạy unit test để cung cấp đầy đủ feedback cho pull request. Nếu integration test thất bại, deploy production phải bị chặn dù bước tạo artifact đã thành công.

Không có quy tắc rõ ràng sẽ dẫn đến hai nhóm rủi ro:

- **Dừng quá sớm:** mất log, test report, coverage, screenshot hoặc trace giúp điều tra nguyên nhân.
- **Tiếp tục quá rộng:** chạy test hoặc deploy trên artifact không hợp lệ, gây lãng phí tài nguyên hoặc rủi ro phát hành.

Quyết định phải dựa trên vai trò của stage, không chỉ dựa vào tên stage hoặc thứ tự trong file YAML.

### 1.1. Ví dụ pipeline có nhiều mục tiêu

Một pipeline có thể gồm:

1. Checkout source.
2. Compile/build.
3. Lint và static analysis.
4. Unit test.
5. Integration test.
6. Security scan.
7. Package artifact.
8. Upload test report và log.
9. Deploy staging.
10. Smoke test.
11. Promote production.
12. Gửi kết quả và cleanup.

Nếu lint và unit test độc lập, cả hai có thể chạy dù một bên fail để tạo feedback đầy đủ. Nếu build thất bại, integration test cần artifact đã compile nên phải skip. Upload report vẫn cần chạy nếu report đã tồn tại. Deploy phải bị chặn nếu quality gate không đạt.

### 1.2. Điều kiện chạy là một phần của chất lượng pipeline

Pipeline đáng tin cậy không chỉ xác định lệnh nào cần chạy mà còn xác định:

- Điều kiện bắt đầu của từng stage.
- Điều kiện tiếp tục sau failure.
- Điều kiện kết thúc pipeline.
- Công việc cần chạy khi thất bại hoặc bị hủy.
- Trạng thái cuối cùng cần báo cho branch protection hoặc release system.

Một pipeline có thể hoàn tất tất cả job nhưng vẫn phải kết luận FAILED. Hoàn thành orchestration không đồng nghĩa chất lượng đạt.

## 2. Mô hình trạng thái của stage và job

Trước khi viết điều kiện, cần thống nhất ý nghĩa trạng thái.

| Trạng thái | Ý nghĩa | Tác động thường gặp |
|---|---|---|
| SUCCESS/PASSED | Công việc hoàn tất và đạt điều kiện | Có thể mở khóa dependency |
| FAILED | Công việc chạy nhưng không đạt hoặc command trả lỗi | Chặn downstream phụ thuộc |
| SKIPPED | Không chạy vì điều kiện hoặc dependency không thỏa | Cần phân biệt skip có chủ đích và skip bất thường |
| CANCELED/ABORTED | Bị người dùng hoặc hệ thống dừng | Không được coi là pass |
| TIMED_OUT | Vượt thời gian cho phép | Thường là failure hoặc trạng thái riêng |
| UNSTABLE/WARN | Có vấn đề nhưng policy cho phép tiếp tục | Cần giữ warning và mức độ |
| ALLOWED_FAILURE | Failure được đánh dấu không chặn pipeline | Vẫn phải quan sát outcome thật |
| BLOCKED/WAITING | Chờ phê duyệt hoặc tài nguyên | Pipeline chưa hoàn tất |

Tên trạng thái khác nhau theo CI platform. Ví dụ Jenkins có UNSTABLE, GitLab có allow_failure, còn GitHub Actions thể hiện outcome và conclusion ở step. Không nên giả định các platform dùng cùng semantics.

### 2.1. Failure khác với skipped

Một job bị skip vì điều kiện if không thỏa không có nghĩa job đó pass. Ví dụ integration test chỉ chạy khi có database service; nếu job setup database bị skip, integration test có thể bị skip theo dependency.

Trong report cần phân biệt:

- Skip theo thiết kế, ví dụ deploy production chỉ chạy trên release tag.
- Skip do upstream failure.
- Skip do cấu hình hoặc expression sai.
- Skip do người dùng chọn workflow option.

### 2.2. Failure khác với allowed failure

Allowed failure cho phép pipeline tiếp tục hoặc không đánh dấu toàn pipeline thất bại theo policy của nền tảng. Nhưng kết quả kỹ thuật của bước đó vẫn là failure.

Ví dụ security scan ở chế độ advisory có thể không chặn pull request, nhưng report vẫn cần thể hiện có finding. Không đổi tên kết quả thành success chỉ để pipeline xanh.

### 2.3. Outcome và conclusion

Một số nền tảng lưu cả kết quả thực tế của step và kết luận sau khi áp dụng continue-on-error. Khi dùng điều kiện, phải kiểm tra đúng trường:

- Outcome phản ánh lệnh đã chạy có thành công không.
- Conclusion có thể phản ánh trạng thái sau khi áp dụng policy cho phép lỗi.

Nếu dùng conclusion để kiểm tra failure đã được cho phép, pipeline có thể bỏ sót failure thực tế.

## 3. Xây dựng dependency graph

Dependency graph xác định stage nào cần kết quả từ stage nào. Đây là nền tảng để quyết định chạy tiếp hay dừng.

### 3.1. Dependency theo dữ liệu và artifact

Một stage cần output của stage trước phải có dependency rõ ràng.

Ví dụ:

- Unit test cần binary đã build.
- Integration test cần application package và database.
- Container scan cần image đã build.
- Deploy cần artifact đã được ký hoặc lưu trong registry.
- Smoke test cần deployment hoàn tất.

Nếu build thất bại, downstream cần artifact không thể chạy hợp lệ. Các job độc lập như lint hoặc kiểm tra cấu hình có thể vẫn chạy nếu source checkout thành công.

### 3.2. Dependency theo policy

Có stage phụ thuộc policy dù không phụ thuộc file output. Ví dụ:

- Deploy production phụ thuộc security gate.
- Promote release phụ thuộc approval.
- Publish package phụ thuộc version/tag policy.
- Migration phụ thuộc backup/pre-deploy check.

Những điều kiện này cần được thể hiện như dependency hoặc gate tường minh, không chỉ dựa vào thứ tự khai báo.

### 3.3. Ví dụ dependency graph

~~~mermaid
flowchart TD
    A[Checkout] --> B[Build]
    A --> C[Lint]
    B --> D[Unit tests]
    B --> E[Integration tests]
    B --> F[Package]
    D --> G[Quality gate]
    E --> G
    C --> G
    F --> H[Upload artifact]
    G --> I{Gate passed?}
    H --> I
    I -->|Yes| J[Deploy staging]
    I -->|No| K[Stop release path]
    J --> L[Smoke tests]
    L --> M{Smoke passed?}
    M -->|Yes| N[Promote]
    M -->|No| O[Rollback or hold]
    D --> P[Publish reports]
    E --> P
    C --> P
~~~

Sơ đồ minh họa các nhánh phụ thuộc. Trong cấu hình thật, report collection phải được thiết kế để vẫn chạy khi test job fail hoặc bị skip, trong giới hạn artifact đã được tạo.

### 3.4. Tránh dependency quá rộng

Nếu mọi job đều phụ thuộc trực tiếp vào một job tổng hợp, pipeline có thể bị tuần tự hóa không cần thiết. Chỉ tạo dependency khi có yêu cầu dữ liệu hoặc policy. Các công việc độc lập nên được phép chạy song song để rút ngắn feedback.

## 4. Fail-fast và continue-to-collect

Hai chiến lược chính có mục tiêu khác nhau.

### 4.1. Fail-fast

Fail-fast dừng sớm khi gặp lỗi khiến các bước tiếp theo không còn ý nghĩa hoặc không an toàn.

Phù hợp khi:

- Source không checkout được.
- Dependency không thể cài đặt.
- Compile thất bại và không có artifact để test.
- Migration prerequisite không đạt.
- Security gate nghiêm trọng bị vi phạm.
- Deploy precondition không đáp ứng.

Ưu điểm là tiết kiệm tài nguyên và tránh tạo trạng thái không hợp lệ. Nhược điểm là có thể mất feedback từ các kiểm tra độc lập nếu dependency được thiết kế quá rộng.

### 4.2. Continue-to-collect

Continue-to-collect cho phép các job độc lập tiếp tục để thu thập nhiều kết quả hơn dù một job thất bại.

Phù hợp khi:

- Lint và unit test độc lập.
- Nhiều test suite có thể chạy cùng source artifact.
- Security scan và license scan không phụ thuộc kết quả test.
- Report, log, screenshot và trace cần được upload sau failure.
- Cleanup hoặc notification cần chạy sau khi pipeline kết thúc.

Tiếp tục thu thập không có nghĩa cho phép release. Pipeline vẫn phải kết luận failure nếu gate bắt buộc không đạt.

### 4.3. Chọn chiến lược theo stage

| Stage | Khi upstream fail | Lý do |
|---|---|---|
| Checkout | Dừng các nhánh cần source | Không có input |
| Build/compile | Dừng test cần binary | Không có artifact hợp lệ |
| Lint | Có thể tiếp tục test độc lập | Cần feedback tổng hợp |
| Unit test | Có thể tiếp tục integration/security nếu input hợp lệ | Thu thập thêm kết quả |
| Integration test | Chặn release gate | Kiểm chứng hành vi tích hợp |
| Security scan | Tùy severity và policy | Có thể advisory hoặc blocking |
| Report upload | Cố gắng chạy luôn | Bảo toàn bằng chứng |
| Cleanup | Chạy khi an toàn và runner còn khả dụng | Thu hồi tài nguyên |
| Deploy | Dừng nếu gate không đạt | Tránh phát hành artifact lỗi |
| Rollback | Chỉ chạy khi deploy đã tạo thay đổi cần hoàn tác | Khôi phục trạng thái |
| Notification | Chạy sau khi có kết quả cuối | Báo trạng thái chính xác |

## 5. Phân loại failure theo mức độ

Không nên xử lý mọi lỗi như nhau. Một policy hữu ích phân loại theo tác động.

### 5.1. Blocking failure

Failure phải chặn downstream hoặc release:

- Build không tạo artifact.
- Unit/integration test bắt buộc thất bại.
- Security finding vượt ngưỡng blocking.
- Artifact signature hoặc provenance không hợp lệ.
- Deployment precondition thất bại.
- Smoke test sau deploy thất bại.

### 5.2. Advisory failure

Failure được phép tiếp tục theo policy nhưng phải hiển thị:

- Lint warning chưa đạt ngưỡng blocking.
- Coverage giảm nhẹ dưới ngưỡng cảnh báo.
- Performance regression chưa vượt ngưỡng release block.
- Dependency update check tạm thời lỗi.
- Non-blocking security scan trong giai đoạn thử nghiệm policy.

Advisory phải có owner, thời hạn và cách xử lý. Nếu không, continue-on-error sẽ biến thành cơ chế bỏ qua lỗi vĩnh viễn.

### 5.3. Infrastructure failure

Failure có thể do runner, network, registry, database hoặc service CI:

- Runner mất kết nối.
- Artifact registry tạm thời không sẵn sàng.
- Database service container không khởi động.
- Rate limit của dependency.
- Disk hết dung lượng.
- Timeout do tài nguyên runner.

Không tự động phân loại infrastructure failure là flaky. Cần log và metric để xác định nguyên nhân. Retry chỉ phù hợp khi thao tác có thể lặp lại an toàn.

### 5.4. Policy matrix

| Failure | Tiếp tục thu thập? | Chặn deploy? | Hành động |
|---|---|---|---|
| Build fail | Có thể chạy diagnostics độc lập | Có | Dừng job cần artifact |
| Unit test fail | Có | Có | Upload report, chặn gate |
| Lint warning | Có | Theo ngưỡng | Ghi advisory |
| Critical security finding | Có thể chạy report | Có | Chặn release, tạo finding |
| Optional scan timeout | Có | Theo policy | Retry có giới hạn hoặc advisory |
| Artifact upload fail | Cố gắng mirror/report | Có nếu artifact là điều kiện release | Báo evidence incomplete |
| Staging deploy fail | Chạy diagnostics | Có | Giữ hoặc cleanup deployment |
| Smoke test fail | Thu evidence và rollback nếu cần | Có | Không promote |
| Notification fail | Pipeline đã có kết quả | Không đổi kết quả chất lượng nếu notification được cấu hình non-blocking | Retry notification riêng và ghi lỗi gửi tin |

## 6. Điều kiện stage chạy dựa trên dependency

Điều kiện nên biểu đạt rõ yêu cầu của công việc.

### 6.1. Chạy khi tất cả dependency thành công

Đây là hành vi mặc định của nhiều CI platform: job downstream chỉ chạy nếu dependency bắt buộc thành công và điều kiện khác thỏa.

Ví dụ:

- Deploy chỉ chạy khi build, test, scan và package đều đạt.
- Promote chỉ chạy khi deploy staging và smoke test thành công.

### 6.2. Chạy khi một dependency thất bại

Một job diagnostics có thể cần chạy sau failure:

- Thu log container.
- Lấy trạng thái service.
- Upload test report.
- Tạo summary.
- Thu thập browser trace.

Job này cần điều kiện chạy bất kể kết quả dependency, nhưng vẫn phải kiểm tra input có tồn tại trước khi sử dụng.

### 6.3. Chạy khi có ít nhất một điều kiện đạt

Một số pipeline có nhiều nguồn artifact hoặc nhiều suite. Có thể chạy tổng hợp nếu ít nhất một report tồn tại. Tuy nhiên, cần ghi rõ report nào bị thiếu do upstream failure và report nào không áp dụng.

### 6.4. Dùng điều kiện tường minh cho release

Đừng để deploy dựa vào một điều kiện mơ hồ như “pipeline không bị canceled”. Release gate nên kiểm tra rõ:

- Build artifact đã tồn tại.
- Required test suite thành công.
- Security gate đạt.
- Artifact được ký/định danh.
- Branch/tag đúng.
- Approval đã được cấp nếu cần.
- Environment đang ở trạng thái cho phép deploy.

## 7. Cleanup, report và artifact phải chạy sau failure

Một lỗi phổ biến là đặt upload report ngay sau test job nhưng dùng điều kiện mặc định success. Khi test fail, upload cũng bị skip và bằng chứng biến mất.

### 7.1. Phân biệt cleanup với release work

| Công việc | Có thể chạy sau failure? | Điều kiện |
|---|---|---|
| Upload JUnit/XML report | Có | File report tồn tại |
| Upload screenshot/trace | Có | Artifact đã được tạo và được phép lưu |
| Thu container log | Có | Runner/service còn truy cập được |
| Dừng test container | Có | Cleanup an toàn |
| Xóa test namespace | Có | Xác định đúng owner |
| Gửi notification | Có | Có kết quả pipeline cuối |
| Deploy production | Không theo điều kiện always đơn thuần | Required gates đều pass |
| Promote release | Không | Approval và gate hợp lệ |

### 7.2. Cleanup phải an toàn và có idempotency

Cleanup có thể được gọi nhiều lần do retry, rerun hoặc job termination. Nên thiết kế:

- Xóa theo run ID/test namespace.
- Không xóa resource ngoài ownership.
- Có thể chạy lại mà không gây lỗi phụ.
- Có timeout và log.
- Ghi orphan resource nếu cleanup không hoàn tất.

### 7.3. Luôn giữ lại failure gốc

Nếu test thất bại rồi cleanup cũng thất bại, kết quả chính vẫn phải phản ánh test failure. Ghi riêng cleanup failure để không làm mất nguyên nhân ban đầu.

Một report tốt thể hiện cả hai:

- Primary failure: integration test failed.
- Secondary failure: cleanup could not delete test namespace.

## 8. Retry và điều kiện tiếp tục

Retry có thể phục hồi lỗi tạm thời, nhưng cũng có thể làm mất dấu lỗi hoặc lặp side effect.

### 8.1. Khi nào retry phù hợp?

- Download dependency bị lỗi network tạm thời.
- Runner hoặc service gặp lỗi khởi tạo có thể phục hồi.
- API trả 429/503 và contract cho phép retry.
- Test infrastructure có transient error đã được nhận diện.

Không nên retry vô hạn hoặc retry lỗi deterministic như assertion sai, compile error, schema mismatch hoặc security policy violation.

### 8.2. Retry cần giới hạn

Một retry policy nên định nghĩa:

- Số attempt tối đa.
- Lỗi nào được retry.
- Backoff và jitter.
- Timeout mỗi attempt.
- Tổng thời gian retry.
- Điều kiện dừng.
- Cách giữ report của từng attempt.

Ví dụ:

~~~text
Attempt 1 -> transient network error
Wait with backoff
Attempt 2 -> transient network error
Wait with backoff
Attempt 3 -> success
Final status -> recovered, retry observed
~~~

Kết quả cuối có thể pass theo policy, nhưng cần lưu retry count để theo dõi độ ổn định.

### 8.3. Retry job có thể lặp side effect

Nếu deploy job đã thay đổi một phần environment rồi fail, retry toàn job có thể deploy lần nữa hoặc chạy migration trùng. Cần xác định idempotency của từng thao tác và trạng thái hiện tại trước khi retry.

### 8.4. Không dùng retry để làm xanh pipeline

Nếu một test pass sau retry, report vẫn cần cho biết lần đầu fail. Với test flaky, có thể đánh dấu flaky/recovered theo policy, nhưng không xóa failure history.

## 9. Timeout và cancellation

Failure do timeout và pipeline cancellation cần được xử lý riêng.

### 9.1. Timeout cấp step/job

Timeout có thể xảy ra ở:

- Lệnh build/test.
- Job chờ runner.
- Job chờ environment.
- Deploy chờ health check.
- Approval chờ người dùng.
- Artifact upload.

Đặt timeout phù hợp với SLA và phân biệt timeout của từng operation với timeout tổng pipeline.

### 9.2. Cancellation

Khi người dùng cancel pipeline hoặc một job bị cancel do upstream, không phải mọi công việc đều nên tiếp tục. Có thể cần chạy cleanup ngắn, nhưng không nên khởi động công việc nặng hoặc release mới.

Điều kiện always trên một số nền tảng có thể vẫn được đánh giá sau cancellation. Với cleanup, dùng điều kiện phù hợp để không bị hủy trước khi thu hồi tài nguyên nhưng cũng tránh job treo vô hạn.

### 9.3. Cleanup khi runner bị mất

Nếu runner process bị kill hoặc máy mất kết nối, finally/post hook có thể không chạy. Cần thêm TTL, lease hoặc scheduled janitor để dọn tài nguyên test mồ côi. Không phụ thuộc hoàn toàn vào cleanup trong cùng process.

## 10. Thiết lập quality gate

Quality gate là tập điều kiện quyết định pipeline có thể chuyển sang bước có rủi ro cao hơn hay không.

### 10.1. Ví dụ gate cho test

Có thể yêu cầu:

- Build thành công.
- Required unit test pass.
- Required integration test pass.
- Không có test failure chưa được chấp thuận.
- Coverage đạt ngưỡng.
- Test report được tạo và parse thành công.
- Không có flaky test vượt ngưỡng policy nếu tổ chức áp dụng.

### 10.2. Gate security và dependency

Gate có thể xét:

- Critical/high vulnerability.
- License policy.
- Secret scan.
- Container image scan.
- Artifact signature/provenance.
- Dependency policy.

Phân biệt scan không chạy, scan chạy nhưng không có finding, và scan bị lỗi hạ tầng. Không diễn giải “không có report” thành “không có vulnerability”.

### 10.3. Gate performance

Performance gate có thể dựa trên:

- p95/p99 latency.
- Error rate.
- Throughput.
- Resource utilization.
- Regression so với baseline.
- Ngưỡng theo endpoint hoặc workload.

Không dùng một số đo duy nhất nếu môi trường test không ổn định. Ghi rõ baseline, workload, runner size và độ tin cậy của phép đo.

### 10.4. Tách warning và blocking threshold

| Kết quả | Ngưỡng | Hành động |
|---|---|---|
| Coverage | Đạt ngưỡng tối thiểu | Pass |
| Coverage | Dưới ngưỡng cảnh báo | Warning, theo dõi |
| Coverage | Dưới ngưỡng bắt buộc | Fail gate |
| Security | Critical finding | Block |
| Security | Finding đã được miễn trừ hợp lệ | Pass with exception |
| Performance | Regression nhỏ | Advisory |
| Performance | Vượt ngưỡng release | Block |

Exception phải có lý do, owner và expiry; không để waiver tồn tại vô thời hạn.

## 11. Điều kiện deploy, promote và rollback

Deploy là bước có tác động tới environment nên cần điều kiện rõ ràng.

### 11.1. Deploy staging

Có thể deploy staging khi:

- Build artifact tồn tại và đúng commit.
- Required test gate đạt.
- Artifact được lưu ở vị trí xác định.
- Environment lock hoặc deployment concurrency được cấp.
- Configuration/secret cần thiết sẵn sàng.
- Migration precondition đạt.

Nếu build hoặc test gate fail, deploy staging chỉ nên chạy nếu có mục tiêu chẩn đoán được phê duyệt và environment được cách ly.

### 11.2. Promote production

Production promotion thường yêu cầu:

- Staging deploy thành công.
- Smoke/acceptance test đạt.
- Security gate đạt.
- Artifact identity không thay đổi giữa staging và production.
- Approval được cấp nếu policy yêu cầu.
- Change window/environment lock hợp lệ.

Không rebuild artifact ở bước promote nếu mục tiêu là phát hành đúng artifact đã kiểm thử. Promote cùng artifact digest giúp giảm sai khác giữa môi trường.

### 11.3. Rollback

Rollback chỉ nên chạy khi có deployment đã thay đổi trạng thái cần khôi phục. Điều kiện cần xác định:

- Deploy đã bắt đầu hoặc hoàn tất tới mức nào.
- Version trước đó có sẵn không.
- Migration có tương thích rollback không.
- Data migration có cần forward-fix không.
- Health check nào kích hoạt rollback.
- Rollback thành công được xác minh ra sao.

Không đặt rollback trong một always chung nếu deploy chưa từng chạy; thay vào đó, dùng deployment state hoặc outcome cụ thể.

### 11.4. Smoke test fail sau deploy

Nếu smoke test fail:

1. Giữ lại log và deployment metadata.
2. Chặn promote.
3. Kiểm tra health và phạm vi ảnh hưởng.
4. Rollback hoặc giữ staging theo policy.
5. Xác minh version đang chạy sau rollback.
6. Báo kết quả kèm artifact và trace.

Không coi rollback thành công là smoke test pass. Pipeline vẫn cần phản ánh release candidate đã thất bại.

## 12. GitHub Actions: điều kiện chạy tiếp và dừng

GitHub Actions có điều kiện if, status check functions, job dependencies needs và continue-on-error. Mỗi cơ chế phục vụ mục đích khác nhau.

### 12.1. Mặc định theo dependency

Job có needs thường chỉ chạy khi dependency thành công, trừ khi điều kiện if thay đổi hành vi.

~~~yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B package

  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B test
~~~

Nếu build fail, unit-tests bị skip vì không có binary hợp lệ để chạy. Đây là fail-fast theo dependency.

### 12.2. Chạy report collection bất kể test failure

~~~yaml
  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B test
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: unit-test-reports
          path: target/surefire-reports/
          if-no-files-found: ignore
~~~

always() giúp bước upload được đánh giá ngay cả khi bước test trước đó fail hoặc bị skip. Tuy nhiên, cần kiểm tra đường dẫn và ghi nhận report không tồn tại; upload step pass không biến test job thành pass nếu test command đã fail.

### 12.3. Tiếp tục các job độc lập sau failure

~~~yaml
  lint:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: npm run lint

  integration-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B verify -Pintegration
~~~

Lint và integration test đều phụ thuộc build nhưng không nhất thiết phụ thuộc lẫn nhau. Nếu lint fail, integration test vẫn có thể chạy. Một gate tổng hợp sau đó sẽ quyết định kết quả cuối.

### 12.4. Gate tổng hợp

~~~yaml
  quality-gate:
    needs: [lint, unit-tests, integration-tests]
    if: needs.lint.result == 'success' && needs.unit-tests.result == 'success' && needs.integration-tests.result == 'success'
    runs-on: ubuntu-latest
    steps:
      - name: Confirm required jobs passed
        run: echo "All required jobs succeeded"

  deploy-staging:
    needs: quality-gate
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/deploy-staging.sh
~~~

Job gate chỉ chạy khi tất cả required job trả về success. Nếu một dependency fail hoặc bị skip, gate và deploy-staging bị skip; workflow vẫn giữ failure của required job ban đầu. Report collection cần là một job riêng có điều kiện always để không phụ thuộc vào gate này. Phải định nghĩa cách xử lý job bị skipped có chủ đích, không mặc định mọi skip đều là pass.

### 12.5. continue-on-error ở step

~~~yaml
      - name: Optional dependency audit
        id: audit
        continue-on-error: true
        run: ./scripts/optional-audit.sh
      - name: Report audit warning
        if: steps.audit.outcome == 'failure'
        run: echo "Optional audit failed; see logs"
~~~

continue-on-error cho phép workflow tiếp tục dù step fail. Dùng outcome để nhận biết command thực tế thất bại; conclusion có thể đã được chuyển thành success do continue-on-error.

Chỉ dùng cho kiểm tra advisory. Nếu audit là gate bắt buộc, không đặt continue-on-error.

### 12.6. Điều kiện failure, success và cancellation

GitHub Actions cung cấp status check functions như success(), failure(), cancelled() và always(). Có thể dùng để phân nhánh:

~~~yaml
      - name: Collect diagnostics after failure
        if: failure()
        run: ./scripts/collect-diagnostics.sh

      - name: Cleanup after non-canceled run
        if: ${{ !cancelled() }}
        run: ./scripts/cleanup-test-resources.sh
~~~

Cần kiểm tra behavior khi job bị canceled và thời gian cleanup. Không dùng always() cho deploy hoặc tác vụ có thể treo khi dependency thất bại/cancel.

## 13. GitLab CI: when, allow_failure và needs

GitLab CI dùng stages, needs, when và allow_failure để điều khiển pipeline.

### 13.1. Dừng theo stage mặc định

Mặc định, khi job trong stage thất bại và không được cho phép failure, các stage sau có thể bị chặn. Điều này phù hợp cho build/test gate bắt buộc.

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build:
  stage: build
  script:
    - ./mvnw -B package

unit_tests:
  stage: test
  script:
    - ./mvnw -B test
~~~

### 13.2. Allow failure cho job advisory

~~~yaml
lint_advisory:
  stage: test
  script:
    - npm run lint
  allow_failure: true
~~~

Job được phép fail mà không chặn pipeline theo semantics của GitLab. Tuy nhiên, job vẫn có thể hiển thị warning/allowed failure. Dùng cho advisory có owner và kế hoạch xử lý.

### 13.3. Chạy job khi pipeline có failure

~~~yaml
collect_reports:
  stage: package
  when: always
  script:
    - ./scripts/collect-reports.sh
  artifacts:
    when: always
    paths:
      - reports/
      - logs/
~~~

when: always cho phép job được xem xét chạy bất kể trạng thái job trước đó, trong giới hạn cancellation và pipeline state của GitLab. artifacts: when: always yêu cầu lưu artifact ngay cả khi job script fail. Hai thiết lập phục vụ hai lớp khác nhau: chạy job và upload artifact.

### 13.4. Dependency DAG với needs

~~~yaml
unit_tests:
  stage: test
  needs: [build]
  script:
    - ./mvnw -B test

security_scan:
  stage: test
  needs: [build]
  script:
    - ./scripts/security-scan.sh

quality_gate:
  stage: package
  when: always
  needs:
    - unit_tests
    - security_scan
  script:
    - ./scripts/evaluate-quality-gate.sh
~~~

Khi dùng needs, pipeline có thể chạy job theo DAG thay vì chờ toàn bộ stage trước. Cần kiểm tra behavior khi dependency fail hoặc được allow_failure, và bảo đảm quality gate đọc đúng kết quả thực tế.

### 13.5. Manual job và approval

Manual job có thể dùng cho approval hoặc bước deploy. Cần phân biệt manual job optional với manual job blocking. Đặt allow_failure và when: manual đúng theo policy để pipeline không vô tình coi approval bắt buộc là bước tùy chọn.

## 14. Jenkins Declarative Pipeline: post, catchError và stage result

Jenkins có thể điều khiển tiếp tục và kết quả bằng post, catchError, warnError, when và stage result.

### 14.1. Post luôn chạy để thu thập bằng chứng

~~~groovy
pipeline {
  agent any
  stages {
    stage('Test') {
      steps {
        sh './mvnw -B verify'
      }
    }
  }
  post {
    always {
      junit testResults: 'target/surefire-reports/*.xml', allowEmptyResults: true
      archiveArtifacts artifacts: 'logs/**,screenshots/**',
                       allowEmptyArchive: true
    }
    failure {
      echo 'Pipeline failed; diagnostics were archived.'
    }
    cleanup {
      sh './scripts/cleanup-test-resources.sh'
    }
  }
}
~~~

post đặt công việc theo trạng thái pipeline. always thu thập report; failure xử lý khi pipeline thất bại; cleanup là nơi phù hợp cho cleanup theo cấu hình Declarative Pipeline. Nếu runner đã mất hoặc agent bị kill, post action vẫn có thể không hoàn tất.

### 14.2. Tiếp tục sau một stage advisory

~~~groovy
stage('Optional analysis') {
  steps {
    catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
      sh './scripts/optional-analysis.sh'
    }
  }
}
~~~

catchError có thể giữ pipeline chạy tiếp và đánh dấu stage UNSTABLE. Chọn buildResult và stageResult theo chính sách. Không đặt build result thành SUCCESS nếu lỗi đó thực chất phải chặn release.

Nếu advisory failure làm build thành UNSTABLE, stage deploy cần có điều kiện riêng để chỉ chạy khi kết quả build vẫn là SUCCESS. Không giả định pipeline tiếp tục đồng nghĩa release được phép.

### 14.3. Warn thay vì fail cho kiểm tra cảnh báo

~~~groovy
stage('Style advisory') {
  steps {
    warnError('Style check reported warnings') {
      sh 'npm run lint'
    }
  }
}
~~~

warnError giúp pipeline tiếp tục nhưng thể hiện trạng thái cảnh báo. Nếu lint là quality gate bắt buộc, chạy lệnh trực tiếp để stage fail và chặn downstream.

### 14.4. Điều kiện stage

Có thể dùng when để giới hạn stage theo branch, tag, parameter hoặc trạng thái. Điều kiện deploy phải dựa trên branch/tag và gate đã được xác minh; không dựa duy nhất vào việc một stage nào đó được skip.

## 15. Thiết kế pipeline cho pull request, main và release

Không phải mọi loại pipeline đều cần cùng policy.

### 15.1. Pull request

Mục tiêu là feedback nhanh và đủ:

- Build và unit test là blocking.
- Lint/static analysis có thể blocking hoặc advisory tùy policy.
- Integration test quan trọng chạy nếu hạ tầng sẵn sàng.
- Security scan chạy và hiển thị finding.
- Upload report luôn được cố gắng.
- Không deploy production.

Có thể chạy test độc lập song song để không dừng sớm sau lint failure, rồi dùng gate tổng hợp để chặn merge.

### 15.2. Main branch

Mục tiêu là xác minh tích hợp và tạo artifact có thể phát hành:

- Required test suite phải pass.
- Security và license gate theo policy.
- Artifact được version và lưu registry.
- Staging deploy chỉ chạy sau quality gate.
- Smoke test xác minh deployment.
- Report và notification được lưu.

### 15.3. Release pipeline

Release cần gate chặt:

- Artifact identity cố định.
- Signature/provenance hợp lệ.
- Required tests và security scan pass.
- Approval bắt buộc.
- Deployment concurrency/lock.
- Health check và smoke test.
- Rollback/hold khi health gate fail.
- Kết quả cuối cùng và evidence được lưu.

Không cho phép advisory failure tự động trở thành blocking exception hoặc ngược lại mà không có policy.

## 16. Quản lý trạng thái cuối pipeline

Pipeline cần một kết quả tổng hợp dễ hiểu cho người dùng và hệ thống downstream.

### 16.1. Kết quả tổng hợp

Một quy tắc tham khảo:

| Điều kiện | Pipeline result |
|---|---|
| Tất cả required stage pass | SUCCESS |
| Có required stage fail | FAILURE |
| Chỉ có advisory failure được chấp thuận | SUCCESS hoặc UNSTABLE theo policy |
| Required stage bị skip ngoài dự kiến | FAILURE hoặc BLOCKED |
| Pipeline bị hủy | CANCELED |
| Chờ approval | WAITING/BLOCKED |
| Evidence upload fail nhưng test pass | Theo policy evidence; cần cảnh báo rõ |
| Deploy fail sau khi gate pass | FAILURE |

### 16.2. Không để report stage ghi đè trạng thái chính

Một stage tổng hợp hoặc notification có thể chạy thành công sau khi test fail. Kết quả pipeline vẫn phải là failure.

Nên giữ riêng:

- Kết quả từng stage.
- Kết quả quality gate.
- Kết quả artifact upload.
- Kết quả deploy/rollback.
- Kết quả tổng pipeline.

### 16.3. Summary dễ đọc

Summary nên thể hiện:

- Stage nào pass/fail/skipped/canceled.
- Failure nào blocking/advisory.
- Gate nào không đạt.
- Deploy có chạy hay không.
- Artifact/report nằm ở đâu.
- Retry nào đã xảy ra.
- Hành động tiếp theo cần thực hiện.

Không chỉ in “Pipeline failed”; cung cấp nguyên nhân và liên kết bằng chứng.

## 17. Kiểm thử chính quy tắc điều kiện pipeline

Điều kiện pipeline cũng cần được kiểm thử. Một expression sai có thể cho phép deploy sau failure hoặc skip report khi cần.

### 17.1. Xây dựng bảng scenario

| Scenario | Build | Unit | Security | Report | Deploy mong đợi |
|---|---|---|---|---|---|
| Tất cả pass | Pass | Pass | Pass | Chạy | Được phép |
| Build fail | Fail | Skip | Skip hoặc diagnostics | Chạy nếu có log | Chặn |
| Unit fail | Pass | Fail | Có thể tiếp tục | Chạy | Chặn |
| Advisory scan fail | Pass | Pass | Allowed failure | Chạy | Theo policy |
| Critical scan fail | Pass | Pass | Fail | Chạy | Chặn |
| Report upload fail | Pass | Pass | Pass | Fail | Theo evidence policy |
| Pipeline canceled | Đang chạy | Canceled | Canceled | Cleanup giới hạn | Không deploy |
| Smoke test fail | Pass | Pass | Pass | Chạy | Rollback/hold |

### 17.2. Kiểm tra từng nhánh

Có thể tạo test pipeline hoặc workflow thử nghiệm với command giả lập exit code:

~~~bash
# Mô phỏng một stage thất bại có chủ đích
exit 1
~~~

Không dùng command giả lập failure trong pipeline release thật. Dùng branch thử nghiệm, workflow test hoặc môi trường sandbox để xác minh điều kiện.

### 17.3. Kiểm tra skipped dependency

Tạo scenario trong đó một job được skip do branch condition và xác minh gate có xử lý đúng hay không. Một job required bị skip phải không được coi là pass nếu policy yêu cầu nó chạy.

### 17.4. Kiểm tra cancellation và timeout

Kiểm tra:

- Cancel trong lúc test đang chạy.
- Cancel trong lúc deploy.
- Timeout khi chờ environment.
- Agent mất kết nối.
- Cleanup có được chạy không.
- Orphan resource có được TTL janitor dọn không.

## 18. Quan sát, log và bằng chứng cho pipeline failure

Một pipeline có thể tiếp tục sau failure để thu thập evidence, nhưng evidence cần có cấu trúc.

### 18.1. Metadata nên lưu

| Trường | Mục đích |
|---|---|
| run_id | Nhận diện pipeline execution |
| commit/branch/tag | Phiên bản source |
| stage/job/step | Vị trí failure |
| attempt | Lần chạy/retry |
| runner | OS, image, CPU/RAM quota |
| start/end | Thời gian và timezone |
| exit_code | Kết quả command |
| outcome/conclusion | Kết quả thực tế và kết quả sau policy |
| dependency_results | Trạng thái upstream |
| artifact_refs | Log, report, trace, package |
| gate_decision | Pass/block/advisory và lý do |
| deployment_id | Deployment liên quan nếu có |

### 18.2. Ví dụ failure manifest

~~~yaml
run_id: CI-1842
commit: 7f3a2c1
branch: feature/checkout
pipeline_result: FAILURE
stages:
  build:
    status: SUCCESS
  unit_tests:
    status: FAILURE
    exit_code: 1
    attempt: 1
  security_scan:
    status: SUCCESS
  report_upload:
    status: SUCCESS
  deploy_staging:
    status: SKIPPED
quality_gate:
  result: BLOCKED
  reasons:
    - required_unit_tests_failed
evidence:
  junit_report: reports/junit.xml
  test_log: logs/unit-tests.log
  security_report: reports/security.json
~~~

Đây là cấu trúc minh họa. Giá trị cần được lấy từ lần chạy thật. Không ghi pipeline_result SUCCESS chỉ vì report_upload hoặc notification pass.

### 18.3. Liên kết với defect

Defect cần ghi:

- Pipeline run URL/ID.
- Commit và branch.
- Stage/job/step.
- Exit code và attempt.
- Expected/actual.
- Log/test report.
- Artifact hoặc deployment ID.
- Correlation ID nếu có.
- Policy gate đã chặn hay cho tiếp tục.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng always cho deploy | Deploy chạy dù upstream fail | Dùng required gate tường minh |
| Dùng continue-on-error cho required test | Pipeline xanh dù test fail | Chỉ áp dụng cho advisory |
| Upload report theo success mặc định | Mất report khi test fail | Dùng điều kiện always/artifact always |
| Nhầm allowed failure với pass thật | Che chất lượng kém | Lưu outcome và policy status riêng |
| Job downstream phụ thuộc quá rộng | Test độc lập bị skip | Thiết kế DAG theo dependency thật |
| Không kiểm tra skipped required job | Gate có thể pass thiếu test | Kiểm tra status và expected execution |
| Retry mọi loại lỗi | Lặp side effect và kéo dài pipeline | Retry theo error class và idempotency |
| Cleanup fail ghi đè failure chính | Triage sai nguyên nhân | Ghi primary và secondary failure |
| Không xử lý cancellation | Orphan resource | TTL, janitor và cleanup giới hạn |
| Gate chỉ kiểm tra job summary | Bỏ sót failure đã được cho phép | Đọc outcome thực tế |
| Promote artifact được build lại | Khác artifact đã test | Promote cùng digest |
| Không test expression pipeline | Release path có thể chạy sai | Test các failure scenario |

## 20. Checklist review điều kiện chạy tiếp hoặc dừng

### Dependency và gate

- [ ] Mỗi stage có dependency rõ ràng.
- [ ] Test độc lập có thể tiếp tục thu thập feedback khi phù hợp.
- [ ] Downstream cần artifact bị chặn nếu upstream build fail.
- [ ] Required test/security gate được định nghĩa.
- [ ] Deploy chỉ chạy khi toàn bộ điều kiện bắt buộc đạt.
- [ ] Required job bị skip không bị coi là pass.

### Failure handling

- [ ] Blocking và advisory failure được phân biệt.
- [ ] continue-on-error/allow_failure chỉ dùng có chủ đích.
- [ ] Outcome thực tế được giữ lại.
- [ ] Retry có giới hạn, backoff và điều kiện.
- [ ] Timeout và cancellation có policy.
- [ ] Cleanup/report chạy sau failure khi có thể.
- [ ] Cleanup failure không che failure chính.

### Artifact và release

- [ ] Report upload chạy cả khi test fail.
- [ ] Artifact missing được thể hiện rõ.
- [ ] Release dùng artifact identity đã kiểm thử.
- [ ] Approval và environment lock được kiểm tra.
- [ ] Smoke test fail chặn promote và kích hoạt rollback/hold theo policy.
- [ ] Kết quả rollback được xác minh riêng.

### Quan sát và tái lập

- [ ] Run ID, commit, stage, attempt và exit code được lưu.
- [ ] Dependency results và gate decision có lý do.
- [ ] Log/report/artifact được liên kết.
- [ ] Các nhánh fail/skip/cancel/timeout đã được kiểm thử.
- [ ] Summary phân biệt primary và secondary failure.

## 21. Chỉ số vận hành pipeline gating

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Pipeline failure rate | Tỷ lệ pipeline thất bại | Theo dõi độ ổn định tổng thể |
| Stage failure rate | Tỷ lệ lỗi theo stage | Tìm bottleneck và nhóm lỗi |
| Failure detection latency | Thời gian từ commit tới phát hiện failure | Đánh giá tốc độ feedback |
| Time to evidence | Thời gian để report/log sẵn sàng sau failure | Cải thiện artifact collection |
| Allowed failure count | Số failure được cho phép tiếp tục | Phát hiện advisory tích tụ |
| Required stage skip rate | Tỷ lệ required stage bị skip | Phát hiện expression/dependency sai |
| Retry recovery rate | Tỷ lệ retry phục hồi thành công | Đánh giá transient issue |
| Retry amplification | Tỷ lệ failure hoặc tải tăng do retry | Phát hiện retry storm |
| Artifact completeness | Tỷ lệ failure có đủ report/log | Đánh giá evidence path |
| Deploy blocked rate | Tỷ lệ release bị chặn bởi gate | Theo dõi chất lượng trước deploy |
| Rollback success rate | Tỷ lệ rollback hoàn tất và được xác minh | Đánh giá khả năng phục hồi |
| Gate override/waiver count | Số lần vượt gate theo ngoại lệ | Kiểm soát rủi ro và nợ chất lượng |

Không tối ưu pipeline chỉ theo tỷ lệ pass. Nếu pass rate tăng vì nhiều job được chuyển thành allowed failure, chất lượng có thể đang giảm. Đọc các chỉ số cùng gate decision, retry và waiver.

## 22. Nguyên tắc vận hành cần ghi nhớ

- Thiết kế dependency graph theo dữ liệu và policy thực tế.
- Fail-fast khi downstream không còn input hợp lệ hoặc không an toàn.
- Cho job độc lập tiếp tục khi cần thu thập feedback.
- Luôn cố gắng lưu report, log và artifact sau failure.
- Phân biệt failure, skipped, canceled, timeout và allowed failure.
- Không để always thay thế điều kiện release gate.
- Retry có giới hạn và chỉ áp dụng cho lỗi có thể phục hồi an toàn.
- Giữ failure gốc khi cleanup hoặc upload cũng gặp lỗi.
- Deploy/promote chỉ chạy khi required gates và approval đạt.
- Kiểm thử các nhánh fail, skip, cancel và timeout của workflow.
- Lưu stage result, attempt, gate reason và artifact reference.
- Theo dõi allowed failure và waiver để chúng không trở thành đường bỏ qua chất lượng.

Một pipeline tốt có thể tiếp tục đủ lâu để thu thập bằng chứng, nhưng chỉ đi tới release khi mọi điều kiện bắt buộc đã đạt. Khi dependency, failure policy, cleanup và deployment gate được mô hình hóa rõ ràng, pipeline vừa cung cấp feedback đầy đủ vừa bảo vệ chất lượng của artifact được phát hành.
