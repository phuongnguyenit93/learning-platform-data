# Lưu lịch sử thay đổi kỳ vọng, fixture và baseline

Một lần chạy test chỉ có thể được tái hiện và giải thích khi nhóm biết chính xác test đang dùng phiên bản yêu cầu nào, expected result nào, dữ liệu fixture nào và baseline nào để so sánh. Nếu expected được sửa trực tiếp sau khi test fail, fixture bị cập nhật không có lịch sử hoặc baseline mới ghi đè baseline cũ, nhóm sẽ khó phân biệt thay đổi sản phẩm hợp lệ với việc vô tình làm yếu tiêu chí kiểm thử.

**Lưu lịch sử thay đổi kỳ vọng, fixture và baseline** là việc quản lý phiên bản, nguồn gốc, trạng thái phê duyệt và quan hệ giữa các tài sản kiểm thử qua từng thay đổi. Mỗi lần chạy cần truy vết được test code, requirement revision, expected/oracle, fixture/data set, baseline, cấu hình và build đã tạo ra kết quả.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, lịch sử này hỗ trợ thực thi có thể tái lập, phân tích failure, regression testing, quản lý defect và bảo trì test suite trong CI/CD. Khi một kết quả thay đổi, nhóm có thể xác định thay đổi đến từ sản phẩm, yêu cầu, dữ liệu, oracle hay môi trường; sau đó cập nhật đúng tài sản và giữ lại bằng chứng của các phiên bản trước.

## 1. Vì sao phải quản lý phiên bản của test assets?

Test suite không chỉ gồm source code. Một lần chạy có thể phụ thuộc vào:

- Test code và thư viện/framework.
- Requirement, acceptance criteria và business rule.
- Expected result, assertion và test oracle.
- Fixture, seed data, data factory và snapshot.
- Golden file hoặc expected output.
- Performance/reliability baseline.
- Schema, contract và migration.
- Environment configuration, feature flag và dependency version.
- Test selection, tag và quality gate policy.

Nếu một trong các thành phần thay đổi mà không có version hoặc reference rõ, kết quả cũ có thể không còn tái tạo được. Ví dụ test report ghi PASS nhưng không lưu fixture revision; vài tuần sau dữ liệu được cập nhật, nhóm không thể xác định vì sao cùng test code lại cho actual khác.

Quản lý phiên bản giúp:

1. Tái hiện đúng điều kiện của một lần chạy cũ.
2. Phân biệt expected thay đổi có phê duyệt với việc sửa assertion để che defect.
3. Biết fixture nào tương thích với schema/build nào.
4. Phát hiện baseline drift và thay đổi ngoài ý muốn.
5. So sánh kết quả giữa release trên cùng cơ sở.
6. Truy vết defect về requirement, test data và artifact cụ thể.
7. Rollback hoặc khôi phục tài sản kiểm thử khi bản cập nhật gây sai lệch.
8. Giữ lịch sử quyết định mà không phải dựa vào trí nhớ của người tạo test.

## 2. Phân biệt các loại phiên bản

Không nên dùng một số version duy nhất để đại diện cho mọi tài sản. Mỗi thành phần có vòng đời và lý do thay đổi riêng:

| Thành phần | Phiên bản cần theo dõi | Ví dụ thay đổi |
|---|---|---|
| Requirement | ID và revision | Business rule được phê duyệt sửa |
| Acceptance criteria | ID và revision | Bổ sung điều kiện boundary |
| Expected result/oracle | Revision hoặc commit | Expected output thay đổi theo requirement |
| Test case | Test ID và revision | Thêm assertion hoặc thay precondition |
| Test code | Commit/tag/build | Refactor helper hoặc sửa assertion |
| Fixture definition | Fixture ID và version | Thêm field hoặc thay dữ liệu mẫu |
| Fixture dataset | Dataset ID, version, digest | Thay seed rows hoặc snapshot |
| Schema/contract | Schema/API version | Thêm field hoặc đổi enum |
| Golden baseline | Baseline ID/version | Chấp nhận output chuẩn mới |
| Performance baseline | Baseline ID và measurement profile | Cập nhật sau khi có benchmark hợp lệ |
| Environment/config | Config revision hoặc manifest | Thay runtime, feature flag hoặc dependency |
| Gate policy | Policy ID/version | Thay ngưỡng hoặc required test |

Một build có thể chứa nhiều phiên bản tài sản khác nhau. Report nên lưu một manifest tham chiếu đến từng phiên bản thay vì chỉ ghi một nhãn chung như test-suite-v5.

## 3. Phân biệt lịch sử với phiên bản hiện hành

**Phiên bản hiện hành** là tài sản được chọn cho một nhánh, release hoặc test plan tại một thời điểm. **Lịch sử phiên bản** ghi lại các trạng thái trước đó, ai thay đổi, lý do, phê duyệt và quan hệ với kết quả chạy.

Lưu lịch sử không chỉ là giữ các file cũ. Cần biết:

- Thay đổi gì?
- Thay đổi từ phiên bản nào sang phiên bản nào?
- Vì sao thay đổi?
- Requirement hoặc defect nào thúc đẩy thay đổi?
- Ai tạo và ai review?
- Từ build/release nào thay đổi có hiệu lực?
- Test run nào đã dùng phiên bản đó?

Nếu hệ thống chỉ lưu file mới nhất mà không có commit history, immutable artifact hoặc version record, việc khôi phục phiên bản cũ sẽ không đáng tin.

## 4. Nguyên tắc nguồn chuẩn cho expected result

Expected result phải được dẫn xuất từ nguồn có thẩm quyền như:

- Requirement và acceptance criteria đã phê duyệt.
- Business rule hoặc domain invariant.
- API/event contract.
- UX/accessibility specification.
- Security/privacy policy.
- NFR, SLA hoặc performance objective.
- Decision record có owner và ngày hiệu lực.

Khi nguồn chuẩn thay đổi, expected có thể cần cập nhật. Nhưng thay đổi phải giữ liên kết với revision nguồn. Không sửa expected chỉ vì actual hiện tại khác expected cũ.

Ví dụ:

~~~text
Requirement: REQ-ORDER-017
Revision: 4
Acceptance criterion: AC-ORDER-017-02
Expected revision: 3
Effective from: release 4.8
Change reference: CR-219
Approved by: order-domain-owner
~~~

Các ID và revision trên chỉ minh họa. Hệ thống thật cần dùng định danh từ công cụ quản lý requirement hoặc decision của tổ chức.

## 5. Quản lý thay đổi expected result

Khi expected thay đổi, thực hiện theo quy trình:

1. Xác định requirement/contract/decision đã thay đổi.
2. Ghi revision cũ và revision mới.
3. Mô tả behavior cũ và behavior mới.
4. Xác định test case, assertion, golden file và report bị ảnh hưởng.
5. Nhờ owner có thẩm quyền xác nhận expected mới.
6. Cập nhật test và dữ liệu liên quan.
7. Review diff để bảo đảm chỉ thay đổi cần thiết.
8. Chạy test trên build phù hợp.
9. Lưu evidence và effective release.
10. Giữ lịch sử expected cũ để giải thích các run trước.

Không cập nhật hàng loạt snapshot hoặc expected file chỉ vì pipeline báo khác biệt. Trước hết xác định actual có phản ánh behavior mới đã duyệt hay là defect.

## 6. Không trộn expected với actual

Expected là kết quả được xác định trước theo nguồn chuẩn; actual là kết quả quan sát từ lần chạy. Hai giá trị cần được lưu riêng.

Một report nên có:

- Expected value hoặc expected condition.
- Actual value.
- Oracle/source reference.
- Requirement revision.
- Test case revision.
- Build và environment.
- Evidence link.

Không dùng actual từ lần chạy mới làm expected mặc định cho lần sau. Đó là cách phổ biến khiến test tự chấp nhận defect và mất khả năng phát hiện regression.

Nếu cần cập nhật golden file, review thay đổi như một thay đổi test asset có ảnh hưởng tới tiêu chí pass/fail, không coi đó là thao tác làm sạch file.

## 7. Fixture là gì và cần version hóa phần nào?

Fixture là dữ liệu hoặc trạng thái được chuẩn bị để test có điều kiện đầu vào xác định. Fixture có thể là:

- Static seed data.
- Factory hoặc builder tạo entity.
- JSON/YAML/CSV resource.
- Database snapshot.
- File upload hoặc object storage sample.
- Mock/stub response.
- Event/message mẫu.
- Account, tenant hoặc permission setup.
- Dataset dùng cho performance hoặc migration.

Fixture definition và fixture instance là hai thứ khác nhau. Definition mô tả cách tạo dữ liệu; instance là dữ liệu thực được tạo cho một run. Cần version hóa definition và ghi nhận identity/digest của instance khi nó ảnh hưởng tới kết quả.

## 8. Fixture definition và fixture data

Ví dụ một fixture definition:

~~~yaml
fixture:
  id: order-paid-basic
  version: 3
  schema_version: order-v2
  purpose: verify successful order confirmation
  owner: order-test-team
  records:
    customer:
      status: ACTIVE
      tier: STANDARD
    order:
      status: PENDING_PAYMENT
      currency: VND
      total_minor_units: 120000
  cleanup: delete_by_run_namespace
~~~

Fixture này mô tả dữ liệu logic để tạo một order đang chờ thanh toán. Khi thay đổi currency, state hoặc schema, cần cập nhật version và đánh giá các test dùng fixture. Không sửa fixture dùng chung mà không biết các caller sẽ bị ảnh hưởng.

Fixture data có thể được sinh theo run ID hoặc test ID. Nếu dữ liệu sinh ra khác nhau giữa các lần chạy, ghi seed hoặc generation parameters để có thể tái tạo khi cần.

## 9. Quy tắc version cho fixture

Một quy ước version có thể dùng:

- **Major:** thay đổi không tương thích về schema hoặc semantics; test consumer cần cập nhật.
- **Minor:** thêm field hoặc scenario tương thích với consumer hiện có.
- **Patch:** sửa dữ liệu mẫu hoặc lỗi nhỏ mà không đổi semantics công khai.

Ví dụ fixture version 2.1.0 có thể bổ sung một optional attribute; version 3.0.0 thay đổi cách biểu diễn order status mà consumer cũ không còn hiểu.

Đây là quy ước đề xuất, không phải chuẩn bắt buộc. Tổ chức có thể dùng integer revision hoặc commit hash. Điều quan trọng là consumer biết phiên bản nào tương thích và thay đổi nào yêu cầu migration.

Không tăng version chỉ vì file được format lại nếu nội dung và semantics không đổi. Nhưng nếu sửa dữ liệu làm thay đổi expected outcome, phải ghi revision hoặc change record.

## 10. Fixture phải có owner và mục đích

Fixture dùng chung dễ trở thành tài sản không ai chịu trách nhiệm. Mỗi fixture quan trọng nên có:

- Fixture ID.
- Mục đích kiểm thử.
- Owner.
- Version và schema version.
- Test/suite consumer.
- Nguồn tạo hoặc nguồn dữ liệu.
- Preconditions và invariants.
- Cleanup policy.
- Classification/privacy level.
- Compatibility notes.

Fixture không còn consumer có thể là ứng viên cleanup, nhưng cần kiểm tra reference trong test selection, CI job, release plan và tooling trước khi xóa.

## 11. Fixture bất biến và dữ liệu mutable

Fixture definition nên được xem như artifact có version. Một test run nên dùng một revision xác định, không bị thay đổi giữa chừng.

Đối với dữ liệu instance:

- Dùng namespace riêng cho run/worker/test.
- Không để test khác sửa chung record.
- Tạo dữ liệu qua factory hoặc seed có version.
- Ghi ID của dữ liệu đã tạo.
- Cleanup theo ownership.
- Không sửa fixture nền khi test đang chạy.

Nếu cần test state transition, tạo instance riêng cho scenario đó. Không dùng một record toàn cục cho nhiều test chỉ vì tiện.

## 12. Quản lý fixture theo schema và migration

Khi database schema hoặc API contract thay đổi, fixture có thể không còn hợp lệ:

- Field mới bắt buộc.
- Enum value bị đổi hoặc loại bỏ.
- Relationship hoặc foreign key thay đổi.
- Precision/currency representation đổi.
- Nullability hoặc default thay đổi.
- Event schema có version mới.
- Constraint hoặc unique key được bổ sung.

Mỗi fixture cần chỉ rõ schema/contract version tương thích. Khi migration, có thể cần:

1. Tạo fixture version mới.
2. Giữ fixture cũ cho release branch còn được hỗ trợ.
3. Viết adapter/migration nếu cần tái sử dụng dataset.
4. Chạy validation trên fixture mới.
5. Cập nhật consumer theo từng đợt.
6. Xóa fixture cũ sau khi không còn consumer.

Không thay đổi schema fixture dùng chung mà không chạy các test consumer hoặc xác định được phạm vi tương thích.

## 13. Dùng data factory thay vì sao chép fixture

Data factory giúp tạo dữ liệu theo mục tiêu và giảm các file gần giống nhau. Một factory tốt:

- Có input rõ ràng.
- Có default ổn định.
- Có seed hoặc deterministic identifier khi cần.
- Cho phép override các field liên quan.
- Không tạo side effect ẩn.
- Có version và test cho semantics quan trọng.
- Trả về resource ID để cleanup.

Ví dụ pseudocode:

~~~java
OrderFixture order = orderFactory
    .withFixtureVersion("3.1.0")
    .forRun(runId)
    .withStatus(PENDING_PAYMENT)
    .withCurrency("VND")
    .build();
~~~

Đây là API minh họa. Factory nên tạo dữ liệu độc lập theo run, đồng thời ghi metadata về fixture version và seed. Tránh factory có default thay đổi ngầm theo ngày, timezone hoặc environment.

## 14. Quản lý dữ liệu snapshot

Database snapshot hoặc dataset lớn có thể cần lưu ngoài Git. Khi đó cần manifest:

- Snapshot ID/version.
- Schema version.
- Source/environment đã tạo.
- Timestamp.
- Dataset size/record count.
- Checksum/digest.
- Storage location/reference.
- Access classification.
- Retention/expiry.
- Cách restore.

Không coi tên file hoặc URL là đủ để xác định snapshot. Digest giúp phát hiện nội dung đã bị thay đổi; storage reference cho phép tìm đúng artifact; restore procedure giúp xác nhận có thể sử dụng được.

Snapshot chứa dữ liệu nhạy cảm cần được làm sạch hoặc token hóa theo policy trước khi lưu/chia sẻ. Không đưa production dump có PII hoặc secret vào repository chỉ để test dễ hơn.

## 15. Baseline là gì?

Baseline là mốc chuẩn được chấp nhận để so sánh một kết quả mới. Baseline có thể là:

- Golden output hoặc snapshot.
- Ảnh giao diện được duyệt.
- Kết quả tính toán tham chiếu.
- Performance latency/throughput.
- Memory/resource profile.
- Reliability/error rate.
- Dataset checksum hoặc row count.
- Compatibility matrix.
- Metric chất lượng được phê duyệt.

Baseline phải có phạm vi và điều kiện đo. Một con số latency không có workload, runner, dataset và measurement window không phải baseline đủ tin cậy.

## 16. Phân biệt baseline với expected result

Expected result được suy ra từ requirement/contract cho một test. Baseline là mốc hoặc artifact dùng để so sánh, thường được tạo từ một phiên bản đã được review.

Ví dụ:

- Expected: response phải có status CONFIRMED và tổng tiền theo business rule.
- Baseline: golden response file đã được phê duyệt cho dataset và contract version cụ thể.
- Actual: response thu được từ lần chạy hiện tại.

Baseline có thể là một cách lưu expected, nhưng không phải mọi expected đều là baseline. Expected có thể được tính trực tiếp từ rule; baseline có thể đại diện cho output phức tạp cần so sánh.

Không cập nhật baseline chỉ để làm actual mới pass. Cần chứng minh thay đổi actual là behavior được phê duyệt hoặc thay đổi môi trường đo hợp lệ.

## 17. Version hóa golden file và snapshot baseline

Golden file thường được dùng cho:

- JSON/XML response.
- Rendered document.
- Screenshot/visual snapshot.
- Report output.
- Serialization format.
- Generated configuration.

Mỗi golden file nên có:

- Baseline ID/version.
- Test ID và requirement reference.
- Input fixture version.
- Product/build version tạo ra output.
- Tool/renderer version.
- Normalization rule.
- Approval record.
- Digest nếu lưu ngoài Git.

Nếu output chứa timestamp, random ID hoặc field không deterministic, xác định normalization rõ. Không xóa field khỏi so sánh nếu field đó có ý nghĩa nghiệp vụ hoặc là dấu hiệu của defect.

## 18. Quy trình cập nhật golden baseline

Khi snapshot comparison fail:

1. Xác minh đúng build, fixture và tool version.
2. So sánh expected và actual ở mức field/pixel/structure.
3. Phân loại khác biệt: intended change, product defect, environment drift hoặc nondeterminism.
4. Tìm requirement/change request có phê duyệt nếu behavior dự kiến thay đổi.
5. Tạo baseline candidate mới, không ghi đè ngay baseline hiện hành.
6. Review diff với owner phù hợp.
7. Chạy test trên dữ liệu và môi trường xác định.
8. Approve candidate và gắn version/effective release.
9. Giữ baseline cũ trong history/retention.
10. Cập nhật test report và mapping.

Không dùng thao tác auto-accept tất cả snapshot mới trong CI. Công cụ có thể tạo candidate, nhưng người có thẩm quyền cần xác nhận thay đổi mong muốn.

## 19. Visual baseline và sai khác được phép

Visual regression baseline cần xác định:

- Viewport và device scale factor.
- Browser/engine và version.
- Font và font rendering.
- OS/container image.
- Locale/timezone.
- Data và state.
- Animation/transitions.
- Screenshot capture point.
- Pixel/region tolerance.

Hai ảnh có thể khác do anti-aliasing hoặc font rendering mà không phản ánh product regression. Tuy nhiên, tăng tolerance quá rộng có thể che mất layout defect. Tolerance cần được đo, review và áp dụng theo vùng hoặc loại nội dung khi phù hợp.

Không so sánh screenshot được chụp ở viewport, font hoặc browser khác baseline rồi kết luận sản phẩm sai. Ghi đủ môi trường để tái tạo.

## 20. Performance baseline cần điều kiện đo

Performance baseline nên lưu:

- Workload profile và request mix.
- Concurrency và arrival rate.
- Dataset size và fixture version.
- Runner/host CPU, memory và network.
- Runtime/JVM/browser/database version.
- Warm-up và cache state.
- Measurement duration và sample count.
- p50/p95/p99 latency.
- Throughput và error rate.
- Resource utilization.
- Baseline build và commit.

So sánh performance chỉ có ý nghĩa khi điều kiện đo tương đương hoặc có phương pháp chuẩn hóa. Nếu runner thay đổi, không nên cập nhật baseline chỉ vì số đo mới khác; cần chạy đối chứng hoặc hiệu chỉnh có bằng chứng.

## 21. Baseline thống kê và tolerance

Performance và reliability có biến thiên tự nhiên. Một lần đo đơn lẻ thường không đủ để xác định regression.

Một baseline có thể lưu:

- Số lần chạy.
- Median và percentile.
- Độ phân tán hoặc confidence interval.
- Outlier policy.
- Measurement window.
- Tolerance/regression threshold.
- Phương pháp so sánh.

Ví dụ policy minh họa:

~~~text
Metric: API p95 latency
Baseline median across accepted runs: 240 ms
Allowed regression: 10%
Workload: 150 requests/second, fixed request mix
Dataset: perf-orders-v4
Runner: perf-medium-v2
Decision: compare repeated runs and confidence range
~~~

Các con số chỉ minh họa. Ngưỡng phải dựa trên SLA/NFR và baseline được duyệt. Không áp dụng một tolerance chung cho mọi metric; error rate, throughput và memory có cách diễn giải khác nhau.

## 22. Baseline drift

Baseline drift là sự thay đổi dần của mốc so sánh mà không có quyết định rõ ràng. Nó có thể xảy ra khi:

- Mỗi lần fail lại cập nhật snapshot.
- Performance threshold được nới từng chút.
- Fixture thay đổi làm output khác.
- Browser/renderer version đổi nhưng baseline không được quản lý.
- Dataset benchmark thay đổi theo thời gian.
- Một người thay expected để phù hợp actual.

Để phát hiện drift:

1. Giữ lịch sử baseline và diff.
2. Ghi lý do, owner và approval cho từng revision.
3. Theo dõi metric theo thời gian.
4. So sánh với requirement/SLA hiện hành.
5. Không dùng baseline trước đó làm chuẩn duy nhất nếu nó đã lệch khỏi mục tiêu.

Baseline là công cụ đo, không phải định nghĩa chất lượng vĩnh viễn. Khi baseline cũ không còn đáp ứng requirement, phải hiệu chỉnh dựa trên nguồn chuẩn chứ không tiếp tục bảo vệ một con số lỗi thời.

## 23. Baseline drift và intended change

Một thay đổi có thể làm output khác baseline một cách hợp lệ:

- Requirement thay đổi.
- UX design được phê duyệt cập nhật.
- API contract thêm field.
- Thuật toán được thay đổi theo business rule mới.
- Performance được cải thiện và mục tiêu mới được duyệt.

Phân biệt:

| Loại khác biệt | Hành động |
|---|---|
| Intended behavior change đã phê duyệt | Tạo baseline candidate mới và cập nhật traceability |
| Product defect | Giữ baseline cũ, sửa sản phẩm |
| Environment drift | Khôi phục môi trường hoặc tạo baseline riêng nếu platform thay đổi hợp lệ |
| Nondeterministic output | Sửa nguồn không ổn định hoặc xác định tolerance/oracle |
| Requirement chưa rõ | Chờ owner quyết định; không tự accept baseline |

## 24. Lưu test assets trong Git hay artifact storage?

Không phải tài sản nào cũng nên đặt trực tiếp trong Git:

| Loại tài sản | Cách lưu thường phù hợp |
|---|---|
| Test code, small fixture, expected JSON/YAML | Git |
| Fixture schema, factory, generator | Git |
| Small golden file | Git nếu diff và review có ích |
| Large database snapshot | Artifact/object storage có version và digest |
| Large visual/video corpus | Artifact storage hoặc specialized baseline store |
| Performance raw samples | Artifact storage; summary/manifest trong Git hoặc report |
| Sensitive dataset | Kho được kiểm soát truy cập, đã sanitize/tokenize |
| Test run report | CI artifact store có retention và immutable reference |

Git thuận tiện cho review và history nhưng không phù hợp với mọi binary/dataset lớn. External storage phải cung cấp immutable version/reference, checksum, retention và quyền truy cập. Không dùng URL trỏ tới file mutable rồi giả định nội dung sẽ luôn giống nhau.

## 25. Tạo manifest cho một lần chạy

Một run manifest liên kết các phiên bản cần thiết:

~~~yaml
test_run:
  run_id: run-8421
  product:
    version: 4.8.2-rc.3
    commit: a1b2c3d4
    artifact_digest: sha256:example-product
  tests:
    commit: e5f6a7b8
    suite_version: 6.2.0
  requirements:
    - id: REQ-ORDER-017
      revision: 4
  expected:
    - id: EXP-ORDER-017-02
      revision: 3
  fixtures:
    - id: order-paid-basic
      version: 3.1.0
      digest: sha256:example-fixture
  baselines:
    - id: api-order-response
      version: 5
      digest: sha256:example-baseline
  environment:
    image: test-runner-2026.12
    config_revision: cfg-104
  gate_policy:
    id: release-candidate-quality
    version: 3
~~~

Đây là schema minh họa, không phải định dạng chuẩn của mọi CI provider. Giá trị digest giả không dùng cho kiểm tra thật. Manifest thực cần trỏ tới artifact có thể truy cập, ghi đầy đủ phiên bản và được tạo tự động từ pipeline khi có thể.

## 26. Gắn phiên bản vào test report và defect

Report không nên chỉ ghi test name và pass/fail. Cần liên kết:

- Product build/commit/artifact digest.
- Test code commit/suite version.
- Requirement/AC revision.
- Expected/oracle revision.
- Fixture/dataset version và seed.
- Baseline ID/version/digest.
- Environment image/config revision.
- Dependency/browser/runtime version.
- Run/attempt ID và timestamp.
- Gate policy version.

Khi tạo defect, giữ nguyên manifest của run gây lỗi. Nếu developer sửa code và QA retest trên build khác, tạo một retest record mới; không thay metadata của lần chạy cũ.

## 27. Reproducibility: tái tạo đúng lần chạy cũ

Để tái tạo một failure, cần khôi phục đủ điều kiện:

1. Checkout đúng product commit/build.
2. Dùng đúng test code revision.
3. Khôi phục requirement/expected revision.
4. Lấy đúng fixture/dataset version và seed.
5. Dùng đúng schema/contract và migration state.
6. Khôi phục environment/config/feature flag.
7. Dùng đúng dependency/runtime/browser version khi liên quan.
8. Áp dụng baseline tương ứng.
9. Chạy đúng test selection và command.
10. Lưu run mới và so sánh với evidence cũ.

Nếu một thành phần không thể khôi phục, ghi rõ khác biệt và mức độ ảnh hưởng. Không tuyên bố tái hiện chính xác nếu chỉ chạy cùng test name trên build mới.

## 28. Deterministic fixture và seed

Random data có thể giúp mở rộng coverage nhưng cần ghi seed hoặc generation parameters để tái hiện:

- Random seed.
- Generator version.
- Input constraints.
- Locale/timezone.
- Clock source.
- Identity/namespace.
- Dataset revision.

Nếu seed được tạo mới mỗi run, lưu seed trong report trước khi test bắt đầu. Khi test fail, dùng lại seed đó để replay. Không ghi seed vào log nếu nó thực chất là secret hoặc token; seed test thông thường không nhạy cảm nhưng vẫn cần phân loại theo policy.

## 29. Version hóa test environment và dependencies

Fixture và baseline không thể tái lập nếu runtime thay đổi ngoài kiểm soát. Ghi:

- Container image digest hoặc immutable tag.
- OS/architecture.
- JDK/Node/Python/browser version.
- Database/queue/cache version.
- Test framework và plugin version.
- External service/sandbox version.
- Locale/timezone.
- Feature flag/config revision.

Pin dependency hoặc lockfile cho các test cần reproducibility. Cập nhật dependency cần review compatibility và chạy regression; không dùng tag mutable như latest làm bằng chứng duy nhất của môi trường.

Không nhất thiết giữ toàn bộ môi trường cũ vĩnh viễn. Xác định retention theo release support, compliance và nhu cầu điều tra. Với môi trường đã hết hỗ trợ, lưu manifest và ghi rõ không còn khả năng replay chính xác.

## 30. Branch, commit và pull request cho test assets

Thay đổi expected, fixture hoặc baseline nên đi qua version control:

- Tạo branch hoặc change riêng.
- Thay đổi asset cùng với test/requirement mapping liên quan.
- Giữ diff nhỏ và có thể review.
- Ghi change/defect/requirement ID.
- Có owner review theo loại tài sản.
- Chạy validation và consumer tests.
- Merge bằng commit có thể truy vết.
- Tag/release asset nếu được dùng ngoài repository.

Ví dụ commit message:

~~~text
test(fixtures): add order schema v3 dataset
test(expected): align confirmation result with AC-ORDER-017 rev 4
test(baseline): approve checkout visual snapshot v6
~~~

Đây là ví dụ quy ước. Không bắt buộc dùng đúng prefix, nhưng commit cần mô tả loại asset và lý do thay đổi.

## 31. Review expected result thay đổi

Reviewer cần kiểm tra:

- Requirement revision có thật và đã được duyệt?
- Expected mới có phản ánh đúng requirement?
- Có thay đổi assertion làm yếu test không?
- Negative path và boundary có bị bỏ?
- Golden diff có hợp lý và đủ scope?
- Có cập nhật test data/fixture không?
- Các report/defect cũ có giữ nguyên metadata không?
- Effective build/release có được ghi?

Với behavior nghiệp vụ, cần domain/product owner. Với API schema, cần API owner. Với security baseline, cần security owner. Người sửa test không nên tự phê duyệt thay đổi risk cao nếu policy yêu cầu review độc lập.

## 32. Review fixture thay đổi

Fixture diff cần được review về semantics, không chỉ cú pháp:

- Field mới có đúng type và meaning?
- Default có làm thay đổi test consumer?
- Record có thỏa invariant và relationship?
- Dataset có còn đại diện cho scenario?
- Có dữ liệu nhạy cảm hoặc secret không?
- Cleanup có an toàn?
- Schema version có đúng?
- Fixture consumer nào cần cập nhật?

Nếu fixture được dùng bởi nhiều suite, chạy consumer tests hoặc dùng compatibility check. Không cập nhật fixture chung để giải quyết một test riêng nếu thay đổi đó làm các suite khác nhận dữ liệu khác.

## 33. Review baseline thay đổi

Baseline review cần phân biệt intended change với defect:

- Có requirement/change request hỗ trợ?
- Input fixture có đúng revision?
- Tool/browser/renderer có thay đổi không?
- Có normalization mới không?
- Diff có vùng nào ngoài scope không?
- Tolerance có bị nới quá mức?
- Performance measurement có cùng workload và runner?
- Người có thẩm quyền đã approve?

Không approve baseline chỉ vì diff nhỏ hoặc vì pipeline cần xanh. Một pixel hoặc field thay đổi có thể là tín hiệu của lỗi quan trọng tùy behavior.

## 34. Xử lý conflict khi nhiều nhánh cập nhật cùng asset

Conflict thường xảy ra khi nhiều nhánh sửa cùng expected, fixture hoặc golden file:

1. Xác định requirement revision và release target của từng nhánh.
2. Xác định thay đổi nào được phê duyệt và có effective date.
3. So sánh diff theo semantics, không chỉ merge text.
4. Kiểm tra fixture/schema compatibility.
5. Tạo baseline candidate kết hợp nếu hai thay đổi đều hợp lệ.
6. Chạy lại consumer tests trên kết quả merge.
7. Ghi decision và giữ history của cả hai change.

Không giải quyết conflict bằng cách chọn file mới nhất theo timestamp. Hai nhánh có thể đại diện cho requirement khác nhau hoặc release branch khác nhau.

## 35. Tương thích giữa phiên bản test asset và product

Một test suite có thể hỗ trợ nhiều phiên bản sản phẩm. Cần compatibility matrix:

| Test asset | Product 4.7 | Product 4.8 | Product 5.0 |
|---|---|---|---|
| Test suite 6.1 | Supported | Supported | Không xác định |
| Fixture schema v2 | Supported | Adapter required | Không hỗ trợ |
| Fixture schema v3 | Không hỗ trợ | Supported | Supported |
| API baseline v4 | Supported | Legacy contract | Không hỗ trợ |
| API baseline v5 | Không hỗ trợ | Current contract | Supported |

Bảng minh họa cho thấy không phải asset mới nhất luôn tương thích với mọi product version. CI cần chọn đúng fixture, expected và baseline cho branch/release đang kiểm thử.

Không cập nhật asset trên main rồi giả định release branch cũ sẽ tự tương thích. Giữ backport hoặc version pin khi cần hỗ trợ nhiều release.

## 36. Versioning và backward compatibility

Khi schema/contract thay đổi, xác định:

- Consumer cũ còn được hỗ trợ không?
- Field mới có optional hay required?
- Enum mới có làm consumer fail khi parse?
- Field bị xóa có được deprecate trước không?
- Fixture cũ có thể được chuyển đổi không?
- Baseline cũ còn cần cho release nào?
- Test suite nào cần chạy cho compatibility?

Test fixture versioning nên phản ánh compatibility thực tế. Một thay đổi được gọi là minor nhưng làm consumer cũ fail là versioning sai semantics.

## 37. Quản lý baseline theo release

Baseline có thể được gắn với:

- Product release.
- API contract version.
- Browser/renderer version.
- Performance environment profile.
- Dataset version.
- Locale/device matrix.

Một release mới có thể có baseline mới trong khi release cũ vẫn cần baseline cũ để xác minh hotfix. Không xóa baseline cũ chỉ vì baseline mới đã được tạo.

Khi release được hỗ trợ hết hạn, áp dụng retention policy và giữ tối thiểu manifest/decision cần thiết để audit. Artifact lớn có thể được archive hoặc chuyển storage tier, nhưng reference phải còn truy vết được trong thời hạn yêu cầu.

## 38. Retention và khả năng khôi phục

Retention cần dựa trên:

- Release support window.
- Defect investigation window.
- Compliance/audit requirements.
- Privacy/data retention policy.
- Chi phí storage.
- Khả năng tái tạo từ generator.

Không giữ dữ liệu nhạy cảm vô thời hạn chỉ vì đó là fixture cũ. Có thể giữ fixture definition và sanitized dataset trong khi xóa raw snapshot theo policy.

Trước khi xóa artifact:

1. Xác định owner và consumer.
2. Kiểm tra release còn được hỗ trợ.
3. Kiểm tra defect/audit đang mở.
4. Lưu manifest/digest nếu policy cho phép.
5. Archive hoặc xóa theo retention.
6. Cập nhật reference để không còn trỏ tới artifact đã xóa.

## 39. Kiểm tra integrity của test assets trong CI

Pipeline có thể kiểm tra:

- Manifest parse được.
- Mọi ID/version được resolve.
- Digest khớp nội dung tải về.
- Fixture schema validation pass.
- Golden baseline tồn tại.
- Requirement revision hợp lệ.
- Test code và fixture tương thích.
- Không có reference tới artifact đã hết hạn.
- Không có asset bị thay đổi ngoài commit được review.

Nếu digest mismatch, không dùng asset đó để chạy test. Nếu baseline hoặc fixture không resolve được, kết quả là blocked/inconclusive thay vì pass.

Không dùng checksum thay cho review semantics. Digest chứng minh nội dung không đổi so với reference, không chứng minh nội dung đúng hoặc được phê duyệt.

## 40. Phát hiện asset bị thay đổi ngoài quy trình

Các dấu hiệu:

- Golden file thay đổi nhưng không có change request.
- Fixture trên storage có digest khác manifest.
- Expected trong branch bị sửa sau khi pipeline chạy.
- Test report trỏ tới revision không tồn tại.
- Asset được tải bằng URL mutable.
- Baseline owner hoặc approval record bị thiếu.

Hành động:

1. Dừng sử dụng asset không xác minh được.
2. Giữ raw report và digest quan sát.
3. So sánh với repository/artifact history.
4. Xác định actor hoặc pipeline đã cập nhật nếu audit có dữ liệu.
5. Khôi phục revision được duyệt.
6. Tạo change record nếu cần cập nhật chính thức.

Không ghi đè bằng một bản copy khác mà không giữ evidence của nội dung sai lệch.

## 41. Ví dụ: cập nhật expected sau khi business rule thay đổi

Requirement cũ quy định đơn hàng được xác nhận khi payment provider trả trạng thái SUCCESS. Requirement mới yêu cầu chỉ xác nhận sau khi chữ ký callback được xác minh.

Quy trình:

1. Business/security owner phê duyệt requirement revision mới.
2. Test case liên quan được mapping tới revision mới.
3. Expected mới yêu cầu callback hợp lệ và chữ ký hợp lệ.
4. Fixture được bổ sung callback có chữ ký đúng và sai.
5. Negative test xác nhận callback sai không đổi order state.
6. Baseline response/event được cập nhật thành candidate.
7. Review expected, fixture và evidence.
8. Gắn effective release và giữ expected cũ cho run/release lịch sử.

Không chỉ đổi expected từ SUCCESS sang CONFIRMED rồi bỏ qua kiểm tra chữ ký. Thay đổi rule cần kéo theo scenario, fixture và traceability tương ứng.

## 42. Ví dụ: nâng schema fixture

Một service thêm field payment method vào order schema:

- Fixture v2 không có field mới.
- Fixture v3 có field theo schema mới.
- Product 4.8 chấp nhận v2 qua compatibility adapter.
- Product 5.0 yêu cầu v3.

CI cần chọn fixture phù hợp với product version. Test compatibility cho 4.8 phải xác nhận adapter hoạt động; test 5.0 phải xác nhận field bắt buộc. Không thay file fixture v2 tại chỗ vì sẽ làm release cũ mất khả năng replay.

## 43. Ví dụ: cập nhật performance baseline

Một release thay đổi runtime và runner image, kết quả p95 latency tăng 8%. Trước khi chấp nhận baseline mới:

1. Xác minh workload và dataset không đổi.
2. Chạy benchmark trên runner cũ và mới để tách ảnh hưởng môi trường.
3. So sánh nhiều lần chạy, không dựa vào một mẫu.
4. Đối chiếu SLA/NFR và error rate.
5. Xác định tăng latency do runtime, product code hay runner.
6. Nếu chấp nhận thay đổi, tạo baseline candidate và approval.
7. Ghi runner profile mới cùng effective date.

Không nâng baseline từ 240 ms lên 260 ms chỉ vì build mới đang đạt 260 ms. Cần xác định mức đó còn nằm trong mục tiêu và đã được owner chấp nhận.

## 44. Rollback expected, fixture hoặc baseline

Rollback cần giữ được lịch sử:

- Xác định revision hiện tại và revision đã được phê duyệt trước đó.
- Xác định test run/build nào bị ảnh hưởng.
- Khôi phục đúng asset version hoặc pin manifest.
- Chạy validation và consumer tests.
- Ghi lý do rollback và người quyết định.
- Giữ candidate sai lệch để điều tra nếu cần.
- Không xóa audit trail hoặc report cũ.

Nếu baseline mới đã được dùng trong release, rollback có thể làm report sau đó khác. Ghi rõ thời điểm effective và release nào tiếp tục dùng baseline cũ.

## 45. Quản lý asset deprecation

Trước khi xóa expected, fixture hoặc baseline cũ:

1. Đánh dấu deprecated và ghi replacement.
2. Xác định consumer còn sử dụng.
3. Xác định release branch còn cần.
4. Cho thời gian chuyển đổi theo policy.
5. Cảnh báo pipeline khi consumer dùng asset deprecated.
6. Xóa sau khi không còn reference và owner xác nhận.
7. Giữ history/manifest theo retention.

Không xóa asset ngay khi tạo version mới nếu các release cũ vẫn cần kiểm thử hoặc điều tra defect.

## 46. Troubleshooting versioned test assets

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cùng test code cho kết quả khác giữa hai run | Fixture hoặc config revision khác | So sánh run manifest, seed và environment |
| Expected thay đổi nhưng không có requirement change | Assertion bị cập nhật trực tiếp | Khôi phục expected đã duyệt và mở review |
| Snapshot không khớp sau khi đổi browser | Renderer/font/environment khác | Pin môi trường hoặc tạo baseline candidate riêng |
| Fixture mới làm suite cũ fail | Breaking schema/semantics change | Tạo major fixture version và compatibility adapter |
| Performance baseline dao động | Workload/runner/cache không đồng nhất | Chuẩn hóa profile và chạy nhiều mẫu |
| Report cũ không tái hiện được | Thiếu asset version hoặc artifact đã hết hạn | Bổ sung manifest/retention cho run mới |
| Digest mismatch | Artifact bị thay đổi hoặc tải nhầm | Invalidate asset, xác minh storage và khôi phục bản đúng |
| Golden file được accept hàng loạt | Auto-update không có review | Tạo candidate, review diff và approval |
| Release branch dùng fixture không tương thích | Version pin không đúng | Dùng compatibility matrix và lock asset |
| Fixture chứa dữ liệu nhạy cảm | Snapshot chưa sanitize | Ngừng chia sẻ, xử lý theo privacy policy và tạo dataset sạch |
| Không biết test nào dùng fixture | Thiếu consumer mapping | Lập inventory và thêm owner/traceability |
| Rollback làm report cũ đổi kết quả | Asset version không được pin | Khôi phục manifest theo run và version history |

## 47. Những anti-pattern cần tránh

- **Sửa expected để test pass:** hợp thức hóa behavior sai.
- **Ghi đè fixture dùng chung:** làm thay đổi điều kiện của nhiều suite mà không biết.
- **Dùng baseline mới nhất cho mọi release:** mất khả năng kiểm tra release cũ.
- **Lưu URL mutable thay cho version:** nội dung có thể đổi mà không có dấu vết.
- **Không lưu seed:** không tái tạo được random data failure.
- **Dùng production dump làm fixture:** rủi ro privacy và security.
- **Auto-accept golden snapshot:** chấp nhận defect vào baseline.
- **Coi checksum là phê duyệt:** integrity không chứng minh semantics đúng.
- **Gộp mọi asset version vào test suite version:** không biết thành phần nào thay đổi.
- **Không lưu environment manifest:** không phân biệt product drift với environment drift.
- **Xóa baseline cũ ngay khi có baseline mới:** mất khả năng replay.
- **Không có fixture owner:** asset lỗi thời hoặc thay đổi ngoài kiểm soát.
- **Thay dữ liệu mà không tăng revision:** consumer không biết semantics đã đổi.
- **Không kiểm tra compatibility:** release branch cũ không còn chạy được.
- **Cập nhật baseline theo một lần đo:** phản ứng với noise thay vì regression.

## 48. Checklist lưu lịch sử expected, fixture và baseline

**Expected và requirement**

- [ ] Expected liên kết với requirement/AC/contract ID và revision.
- [ ] Actual và expected được lưu riêng.
- [ ] Thay đổi expected có rationale, owner và approval.
- [ ] Effective release/build được ghi.
- [ ] Lịch sử expected cũ được giữ cho run/release cần hỗ trợ.

**Fixture và dữ liệu**

- [ ] Fixture có ID, version, schema version và owner.
- [ ] Definition và instance được phân biệt.
- [ ] Data factory có seed/parameters deterministic khi cần.
- [ ] Run/worker có namespace riêng và cleanup theo ownership.
- [ ] Snapshot có digest, storage reference, retention và restore procedure.
- [ ] Dữ liệu nhạy cảm được sanitize theo policy.

**Baseline**

- [ ] Baseline có scope, version, source và approval.
- [ ] Golden file có input fixture/tool version và normalization rule.
- [ ] Performance baseline có workload, runner, dataset và measurement profile.
- [ ] Tolerance được phê duyệt và có rationale.
- [ ] Candidate được review trước khi trở thành baseline hiện hành.
- [ ] Baseline cũ được giữ theo release/retention policy.

**Run provenance và vận hành**

- [ ] Run manifest ghi product/test/requirement/expected/fixture/baseline/environment/gate version.
- [ ] Artifact có immutable reference và digest khi phù hợp.
- [ ] CI xác minh integrity và compatibility trước khi chạy.
- [ ] Report và defect giữ manifest của lần chạy gốc.
- [ ] Rollback/deprecation có owner, effective date và audit history.
- [ ] Compatibility matrix được cập nhật cho release được hỗ trợ.

Lưu lịch sử thay đổi expected, fixture và baseline giúp mỗi kết quả test có thể được giải thích trong đúng bối cảnh đã tạo ra nó. Hãy version hóa từng loại tài sản theo vòng đời riêng, liên kết chúng bằng run manifest, giữ expected tách biệt với actual và chỉ cập nhật baseline sau khi xác minh thay đổi được phê duyệt. Khi fixture có schema/owner, artifact có digest và retention, còn CI kiểm tra provenance cùng compatibility, nhóm có thể tái hiện failure, so sánh release và bảo trì test suite mà không đánh mất bằng chứng của các lần chạy trước.
