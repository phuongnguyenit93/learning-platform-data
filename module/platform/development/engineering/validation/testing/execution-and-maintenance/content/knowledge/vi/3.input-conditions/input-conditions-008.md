# Lưu bằng chứng preflight gắn với từng đợt chạy

Preflight là bước xác nhận các điều kiện đầu vào đã sẵn sàng trước khi thực thi kiểm thử. Một lần kiểm tra môi trường thành công chỉ có ý nghĩa khi nhóm biết nó được thực hiện cho đợt chạy nào, trên phiên bản nào, với dữ liệu và cấu hình nào, vào thời điểm nào. Vì vậy, bằng chứng preflight cần được lưu thành một phần của hồ sơ lần chạy, có định danh và liên kết rõ ràng với kết quả kiểm thử.

Trong vận hành kiểm thử, việc lưu bằng chứng theo cách này giúp nhóm trả lời những câu hỏi quan trọng: test đã chạy trên đúng build chưa, dịch vụ phụ thuộc có sẵn sàng không, dữ liệu có đúng trạng thái ban đầu không, cấu hình có khớp kịch bản không, và điều kiện môi trường có thay đổi giữa lúc kiểm tra với lúc test bắt đầu không? Khi một test thất bại, nhóm có thể dùng hồ sơ preflight để phân biệt lỗi sản phẩm với sự cố đầu vào, giảm thời gian điều tra và tái lập lần chạy.

## 1. Preflight và bằng chứng preflight là gì?

Preflight là tập kiểm tra được thực hiện trước khi một đợt kiểm thử bắt đầu. Tập kiểm tra này xác minh những điều kiện có thể ảnh hưởng đến tính hợp lệ của kết quả. Phạm vi có thể gồm phiên bản ứng dụng, khả năng truy cập dịch vụ, database, queue, cấu hình, feature flag, dữ liệu, tài khoản kiểm thử, runner, dung lượng lưu artifact và các phụ thuộc bên ngoài.

Bằng chứng preflight là bản ghi cho biết từng điều kiện đã được kiểm tra như thế nào và kết quả quan sát được là gì. Một dòng chữ “environment healthy” hoặc một ảnh chụp màn hình tổng quan thường không đủ. Bằng chứng có ích phải cho người khác biết:

- Điều kiện nào đã được kiểm tra và vì sao điều kiện đó quan trọng.
- Giá trị hoặc trạng thái mong đợi là gì.
- Giá trị hoặc trạng thái thực tế được quan sát là gì.
- Kiểm tra diễn ra vào thời điểm nào, trên thành phần nào và bởi runner nào.
- Công cụ, phiên bản script hoặc phương pháp nào tạo ra kết quả.
- Kết quả có đạt chính sách để bắt đầu test hay không.
- Log, response, trace hoặc artifact chi tiết nằm ở đâu.

Preflight không chứng minh toàn bộ hệ thống không có lỗi. Nó chỉ cung cấp bằng chứng rằng những điều kiện đầu vào đã định nghĩa được kiểm tra tại một thời điểm và cho ra kết quả cụ thể. Test vẫn phải xác minh hành vi sản phẩm theo tiêu chí chấp nhận.

### 1.1. Phân biệt preflight với health check

Health check thường trả lời một câu hỏi hẹp, chẳng hạn tiến trình có phản hồi hay endpoint có trả mã thành công hay không. Preflight cần xác minh điều kiện thực sự cần cho kịch bản kiểm thử.

Ví dụ, endpoint của dịch vụ thanh toán có thể trả lời health check nhưng tài khoản sandbox đã hết quyền giao dịch. Tương tự, database có thể chấp nhận kết nối nhưng schema chưa được cập nhật theo build đang kiểm thử. Một dịch vụ có trạng thái sống không đồng nghĩa luồng nghiệp vụ đã sẵn sàng.

Do đó, nên kết hợp các phép kiểm tra ở nhiều mức:

- **Mức hạ tầng:** runner, mạng, container, database, queue và storage có thể truy cập.
- **Mức ứng dụng:** đúng phiên bản đã triển khai, dịch vụ phụ thuộc đã sẵn sàng, cấu hình được nạp.
- **Mức nghiệp vụ:** tài khoản, dữ liệu, quyền và phụ thuộc đủ điều kiện cho kịch bản cụ thể.

Không phải mọi lần chạy đều cần kiểm tra nghiệp vụ sâu. Chọn kiểm tra theo những điều kiện có khả năng làm mất tính hợp lệ của kết quả.

### 1.2. Vì sao phải gắn bằng chứng với từng đợt chạy?

Môi trường có thể thay đổi theo thời gian. Một preflight chạy buổi sáng không chứng minh môi trường vẫn giữ nguyên khi pipeline chạy lại vào buổi chiều. Một lần chạy lại có thể dùng build mới, dữ liệu mới hoặc runner khác. Nếu nhóm chỉ lưu một báo cáo preflight chung cho cả ngày, rất khó biết báo cáo đó có đại diện cho lần chạy đang điều tra hay không.

Gắn bằng chứng theo từng đợt chạy giúp:

- Xác định chính xác điều kiện đầu vào của kết quả Pass hoặc Fail.
- So sánh hai lần chạy có cùng mã nguồn nhưng khác môi trường hoặc cấu hình.
- Chứng minh một quality gate đã được đáp ứng trước khi test bắt đầu.
- Phát hiện điều kiện thay đổi giữa preflight và thực thi.
- Truy vết retry, lần chạy lại, defect và quyết định chấp thuận ngoại lệ.
- Tái lập kết quả khi cần điều tra hoặc kiểm tra hồi quy.

Nguyên tắc là mỗi lần thực thi có một hồ sơ preflight riêng. Có thể tái sử dụng định nghĩa check, script và chính sách giữa nhiều lần chạy, nhưng kết quả quan sát được phải được ghi lại cho từng lần.

## 2. Xác định mô hình định danh và liên kết

Trước khi thiết kế định dạng file, hãy thống nhất các định danh để tránh nhầm lẫn giữa một pipeline, một bộ test và các lần thử lại.

Một mô hình đơn giản có thể gồm:

| Định danh | Ý nghĩa | Ví dụ |
|---|---|---|
| Campaign hoặc release ID | Nhóm các hoạt động xác minh cùng mục tiêu phát hành. | release-2026.12 |
| Pipeline run ID | Một lần pipeline được kích hoạt. | ci-8421 |
| Test run ID | Một lần thực thi một tập kiểm thử cụ thể. | test-run-8421-checkout |
| Attempt ID | Một lần thử cụ thể của test run, kể cả retry. | attempt-02 |
| Preflight ID | Một lần chụp trạng thái đầu vào cho attempt. | preflight-8421-02 |

Tên thực tế phụ thuộc nền tảng CI/CD. Điều quan trọng là các ID không bị tái sử dụng cho những lần chạy khác nhau và có thể nối được từ báo cáo test về bằng chứng preflight.

### 2.1. Liên kết theo attempt

Một test run có thể có nhiều attempt do retry, chạy lại sau khi sửa dữ liệu hoặc thực thi lại sau khi môi trường được khôi phục. Mỗi attempt cần có preflight snapshot tương ứng.

Ví dụ:

~~~text
test-run-8421-checkout
  ├── attempt-01
  │     ├── preflight-8421-01: FAIL
  │     └── execution: NOT_STARTED
  └── attempt-02
        ├── preflight-8421-02: PASS
        └── execution: STARTED
~~~

Trong ví dụ này, attempt đầu tiên không đủ điều kiện để chạy test. Sau khi xử lý nguyên nhân, nhóm tạo attempt thứ hai và thực hiện preflight mới. Không sửa kết quả FAIL cũ thành PASS, vì như vậy sẽ làm mất lịch sử và khiến người đọc hiểu sai điều kiện của lần chạy đầu.

Nếu hệ thống CI tạo pipeline run ID mới cho mỗi lần retry, hãy lưu thêm quan hệ parent hoặc retry-of để nối các lần đó với nhau.

### 2.2. Liên kết bằng metadata thống nhất

Bằng chứng preflight, báo cáo test và artifact nên mang các trường liên kết chung:

- Campaign/release ID nếu có.
- Pipeline run ID.
- Test run ID và attempt ID.
- Preflight ID.
- Commit hoặc mã build.
- Tên môi trường và runner.
- Thời điểm bắt đầu theo chuẩn thời gian thống nhất.

Không dựa hoàn toàn vào tên file hoặc thư mục để liên kết. Tên có thể bị đổi, artifact có thể được di chuyển và nhiều pipeline có thể chạy đồng thời. Metadata có cấu trúc giúp hệ thống truy vấn và đối chiếu đáng tin cậy hơn.

## 3. Thiết kế danh mục kiểm tra preflight

Một check tốt phải có mục tiêu rõ, kết quả quan sát được và chính sách quyết định. Tránh các check chung chung như “kiểm tra môi trường” mà không nói cụ thể cần xác minh điều gì.

### 3.1. Nhóm điều kiện nên xem xét

| Nhóm | Ví dụ điều kiện | Bằng chứng phù hợp |
|---|---|---|
| Phiên bản sản phẩm | Build, commit, image digest hoặc release đúng mục tiêu. | Deployment metadata, API version response, image digest. |
| Dịch vụ phụ thuộc | API, database, queue, cache hoặc storage sẵn sàng. | Health/readiness response, connection result, dependency status. |
| Schema và migration | Schema tương thích với phiên bản ứng dụng. | Migration version, schema revision hoặc migration report. |
| Cấu hình | Config revision, endpoint và feature flag đúng kịch bản. | Config version, danh sách flag đã lọc, checksum cấu hình không chứa secret. |
| Dữ liệu | Fixture tồn tại, seed đúng phiên bản, dữ liệu có thể truy cập. | Dataset ID, seed version, số lượng bản ghi hoặc truy vấn xác minh đã làm sạch. |
| Tài khoản và quyền | Tài khoản kiểm thử hoạt động và có quyền cần thiết. | Kết quả kiểm tra quyền, role hoặc scope đã lược bỏ thông tin nhạy cảm. |
| Runner | Runtime, browser, driver, CPU, bộ nhớ và dung lượng phù hợp. | Runner image, phiên bản runtime, thông số tài nguyên và kết quả kiểm tra. |
| Thời gian | Đồng hồ, múi giờ và locale phù hợp với test. | Timestamp, timezone và locale thực tế. |
| Phụ thuộc ngoài | Sandbox hoặc dịch vụ đối tác có thể sử dụng. | Endpoint, trạng thái, mã phản hồi và request correlation ID. |
| Thu thập artifact | Runner ghi được log, report và trace vào nơi lưu quy định. | Kết quả ghi thử, URI artifact hoặc quyền truy cập đã xác minh. |

Danh mục cần phù hợp với loại kiểm thử. Test API có thể cần kiểm tra token scope và endpoint; test giao diện có thể cần xác minh browser version, viewport và driver; test hiệu năng có thể cần xác minh cấu hình tải, tài nguyên runner và trạng thái hệ thống dùng chung.

### 3.2. Định nghĩa từng check

Mỗi check nên có tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| Check ID | Định danh ổn định để theo dõi lịch sử và xu hướng. |
| Tên và mô tả | Cho biết điều kiện cần xác minh. |
| Phạm vi | Thành phần, môi trường hoặc test suite mà check áp dụng. |
| Mức độ | Blocking, warning hoặc informational. |
| Tiêu chí mong đợi | Giá trị, khoảng, phiên bản hoặc trạng thái được chấp nhận. |
| Phương pháp | Lệnh, API, truy vấn hoặc script thực hiện. |
| Timeout | Thời gian tối đa trước khi kết luận check không hoàn tất. |
| Nguồn dữ liệu | Endpoint, service, runner hoặc kho cấu hình được kiểm tra. |
| Owner | Nhóm chịu trách nhiệm khi check thất bại. |
| Phiên bản định nghĩa | Phiên bản script hoặc check catalog đã sử dụng. |

Tiêu chí cần đủ cụ thể để hai người vận hành hiểu cùng một kết quả. Ví dụ, “database hoạt động” mơ hồ; “runner kết nối được database staging, đọc được schema revision X và thực hiện được truy vấn xác minh không ghi dữ liệu” có thể đánh giá rõ hơn.

### 3.3. Chọn check theo rủi ro

Không nên đưa mọi phép kiểm tra có thể nghĩ ra vào tất cả pipeline. Một danh mục quá lớn làm preflight chậm, tăng phụ thuộc và tạo thêm điểm lỗi. Chọn check dựa trên:

- Điều kiện có thể làm test không hợp lệ.
- Mức độ ảnh hưởng nếu điều kiện sai.
- Khả năng điều kiện thay đổi giữa các lần chạy.
- Khả năng phát hiện bằng tự động hóa.
- Chi phí và thời gian thực hiện check.
- Mức độ tin cậy của nguồn bằng chứng.

Có thể duy trì một nhóm check nền tảng dùng chung và các nhóm mở rộng theo suite. Ví dụ, mọi test đều xác minh build và khả năng lưu artifact; test thanh toán bổ sung kiểm tra sandbox và quyền tài khoản; test hiệu năng bổ sung kiểm tra cấu hình tải và tài nguyên.

## 4. Quy định tiêu chí sẵn sàng và trạng thái

Preflight cần đưa ra quyết định có thể giải thích: được phép bắt đầu, được phép bắt đầu có điều kiện hay phải dừng. Trạng thái tổng hợp không được che mất trạng thái của từng check.

Một bộ trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Check thực thi đầy đủ và đáp ứng tiêu chí. | Ghi nhận bằng chứng và tiếp tục theo chính sách. |
| WARN | Check hoàn tất nhưng có sai khác được chính sách cho phép. | Ghi lý do, đánh giá tác động và áp dụng quy tắc chấp thuận. |
| FAIL | Check hoàn tất nhưng điều kiện bắt buộc không đạt. | Chặn test run nếu check là blocking. |
| BLOCKED | Không thể đánh giá vì phụ thuộc chưa sẵn sàng hoặc quyền truy cập không đủ. | Xử lý điều kiện phụ thuộc rồi chạy preflight mới. |
| ERROR | Bản thân check lỗi, timeout hoặc không tạo được kết quả đáng tin cậy. | Điều tra check hoặc hạ tầng thực thi; không xem là PASS. |
| SKIPPED | Check được bỏ qua theo chính sách đã định. | Ghi lý do, người hoặc quy tắc cho phép và phạm vi ảnh hưởng. |

Phân biệt FAIL với ERROR rất quan trọng. Nếu check đọc phiên bản build thành công và phát hiện sai build, đó là FAIL. Nếu script kiểm tra bị crash trước khi đọc được phiên bản, đó là ERROR. Nếu API chưa sẵn sàng vì một dịch vụ phụ thuộc đang bảo trì, kết quả có thể là BLOCKED. Nhóm cần quy ước thống nhất và giữ nguyên ngữ nghĩa qua các công cụ.

### 4.1. Blocking và warning

Mỗi check nên được gán mức độ trước khi chạy. Ví dụ:

- Sai commit hoặc build mục tiêu: thường là blocking.
- Không truy cập được database cần thiết cho test: blocking.
- Artifact store không ghi được: thường là blocking vì nhóm sẽ mất khả năng truy vết.
- Một dashboard phụ không ảnh hưởng thực thi: có thể là warning.
- Một phụ thuộc tùy chọn không được dùng trong test suite: có thể là informational hoặc skipped theo chính sách.

Không hạ một check từ blocking xuống warning chỉ để pipeline xanh. Thay đổi mức độ phải có lý do, người chịu trách nhiệm, thời điểm hiệu lực và review phù hợp.

### 4.2. Quyết định trạng thái tổng thể

Có thể áp dụng quy tắc đơn giản:

- Có ít nhất một check blocking ở trạng thái FAIL, BLOCKED hoặc ERROR thì preflight không đạt điều kiện bắt đầu.
- Tất cả check blocking đều PASS và không có điều kiện bắt buộc khác bị thiếu thì preflight đủ điều kiện.
- Có WARN hoặc SKIPPED thì quyết định theo chính sách đã công bố, kèm thông tin ngoại lệ nếu cần.

Một check không chạy không được tự động xem là PASS. Nếu check bắt buộc bị bỏ qua do lỗi cấu hình pipeline, trạng thái tổng thể phải thể hiện rằng bằng chứng còn thiếu.

## 5. Thu thập bằng chứng theo một quy trình nhất quán

Quy trình thu thập nên tự động hóa tối đa để giảm thao tác thủ công và bảo đảm mỗi lần chạy có cùng cấu trúc.

### 5.1. Trình tự đề xuất

1. **Tạo định danh lần chạy:** sinh pipeline run ID, test run ID, attempt ID và preflight ID.
2. **Chụp metadata ban đầu:** ghi commit, build, suite revision, môi trường, runner và cấu hình có liên quan.
3. **Thực thi danh mục check:** chạy từng check với timeout, tiêu chí và phiên bản đã định nghĩa.
4. **Thu kết quả thô:** lưu response, log, mã thoát, thời lượng và thông tin lỗi cần thiết.
5. **Chuẩn hóa kết quả:** chuyển dữ liệu về schema thống nhất để báo cáo và truy vấn.
6. **Tổng hợp quyết định:** xác định preflight PASS, WARN hoặc trạng thái không đủ điều kiện theo chính sách.
7. **Lưu artifact và manifest:** tạo URI hoặc ID tham chiếu cho từng bằng chứng.
8. **Gắn liên kết với test run:** ghi preflight ID vào metadata của lần thực thi hoặc trạng thái không thực thi.
9. **Kiểm tra khả năng đọc lại:** xác nhận manifest và các artifact bắt buộc có thể truy cập.
10. **Cho phép hoặc chặn thực thi:** chỉ bắt đầu test khi quality gate đã được đáp ứng.

Nếu preflight không đạt, pipeline vẫn cần lưu hồ sơ. Một lần chạy bị chặn cũng là một kết quả vận hành cần truy vết.

### 5.2. Lưu cả kết quả tổng hợp và kết quả từng check

Báo cáo tổng hợp giúp người đọc đánh giá nhanh, nhưng không thay thế bản ghi từng check. Mỗi check nên có:

- Check ID và tên.
- Trạng thái.
- Giá trị mong đợi và giá trị thực tế.
- Thời điểm bắt đầu/kết thúc hoặc thời lượng.
- Nguồn kiểm tra và runner.
- Mã phản hồi hoặc mã thoát nếu phù hợp.
- Thông báo lỗi đã làm sạch.
- URI đến log hoặc artifact chi tiết.
- Phiên bản check definition.

Ví dụ, kết quả tổng hợp có thể cho biết “preflight blocked vì database schema không tương thích”. Bản ghi chi tiết cần cho biết schema mong đợi, schema quan sát được, dịch vụ được truy vấn, thời điểm và log hỗ trợ.

### 5.3. Đồng bộ thời gian và ghi nhận thứ tự

Dùng timestamp có múi giờ hoặc chuẩn UTC để đối chiếu log từ nhiều dịch vụ. Ghi thời điểm bắt đầu và kết thúc của từng check, không chỉ thời điểm hoàn tất toàn bộ preflight. Nếu các check chạy song song, thời lượng và quan hệ thời gian giúp xác định chúng có quan sát cùng một trạng thái môi trường hay không.

Khi cần đo thời gian chờ trong cùng runner, có thể dùng đồng hồ đơn điệu để tính duration; timestamp UTC vẫn dùng để liên kết với hệ thống khác. Không dùng timestamp từ nhiều máy khác nhau để suy ra thứ tự tuyệt đối nếu đồng hồ chưa được đồng bộ.

### 5.4. Bằng chứng thô và bản ghi chuẩn hóa

Nên giữ hai lớp dữ liệu:

- **Bằng chứng thô:** log, response, report hoặc output gốc do công cụ tạo ra, được lưu an toàn.
- **Bản ghi chuẩn hóa:** trạng thái, tiêu chí, giá trị quan sát, timestamp và URI tham chiếu theo schema thống nhất.

Bằng chứng thô hỗ trợ điều tra sâu; bản ghi chuẩn hóa hỗ trợ dashboard, tìm kiếm, thống kê và so sánh giữa các lần chạy. Bản ghi chuẩn hóa cần trỏ tới đúng bằng chứng thô, tránh sao chép một lượng lớn nội dung vào nhiều nơi.

## 6. Ví dụ cấu trúc manifest preflight

Một manifest có thể lưu metadata và kết quả tổng hợp như sau:

~~~yaml
schema_version: "1.0"
campaign_id: "release-2026.12"
pipeline_run_id: "ci-8421"
test_run_id: "test-run-8421-checkout"
attempt_id: "attempt-02"
preflight_id: "preflight-8421-02"

target:
  service: "checkout"
  environment: "staging"
  commit: "<commit-sha>"
  build_id: "<build-id>"
  image_digest: "<image-digest>"
  test_suite_revision: "<suite-revision>"

executor:
  runner_id: "<runner-id>"
  runner_image: "<runner-image-digest>"
  runtime_version: "<runtime-version>"

preflight:
  definition_revision: "<preflight-catalog-revision>"
  started_at: "2026-12-11T02:10:00Z"
  completed_at: "2026-12-11T02:10:08Z"
  overall_status: "PASS"
  policy_revision: "<readiness-policy-revision>"

checks:
  - check_id: "APP_BUILD"
    status: "PASS"
    expected: "<target-build-id>"
    actual: "<observed-build-id>"
    duration_ms: 210
    evidence_uri: "<artifact-uri>"

  - check_id: "DB_SCHEMA"
    status: "PASS"
    expected: "<schema-revision>"
    actual: "<observed-schema-revision>"
    duration_ms: 480
    evidence_uri: "<artifact-uri>"

  - check_id: "ARTIFACT_WRITE"
    status: "PASS"
    expected: "writable"
    actual: "writable"
    duration_ms: 95
    evidence_uri: "<artifact-uri>"

artifacts:
  summary_uri: "<summary-uri>"
  raw_log_uri: "<raw-log-uri>"
  check_results_uri: "<check-results-uri>"

decision:
  eligible_to_start: true
  decided_at: "2026-12-11T02:10:08Z"
  policy_revision: "<readiness-policy-revision>"
~~~

Đây là ví dụ minh họa. Tên trường, định dạng timestamp, cách lưu URI và trạng thái phải được điều chỉnh theo nền tảng. Không ghi token, password, connection string có thông tin xác thực hoặc dữ liệu cá nhân vào manifest.

Một bản ghi chi tiết cho check có thể có cấu trúc:

~~~json
{
  "check_id": "DB_SCHEMA",
  "status": "FAIL",
  "severity": "BLOCKING",
  "target": "staging-checkout-db",
  "expected": {
    "schema_revision": "2026.12.4"
  },
  "actual": {
    "schema_revision": "2026.11.9"
  },
  "started_at": "2026-12-11T02:10:02Z",
  "completed_at": "2026-12-11T02:10:03Z",
  "duration_ms": 480,
  "executor": "runner-17",
  "definition_revision": "preflight-catalog-12",
  "message": "Observed schema revision does not match target build.",
  "evidence_uri": "<artifact-uri>"
}
~~~

Giá trị minh họa cho thấy một check có thể lưu rõ expected và actual. Khi điều tra, kỹ sư không cần suy luận từ một dòng log chung chung.

## 7. Bảo đảm bằng chứng đại diện cho đúng thời điểm thực thi

Một điểm dễ bị bỏ sót là môi trường có thể thay đổi sau khi preflight hoàn tất. Ví dụ, deployment mới được triển khai, feature flag thay đổi hoặc database bị reset trước khi test bắt đầu. Khi đó, bằng chứng preflight vẫn đúng tại thời điểm kiểm tra nhưng không còn đại diện cho môi trường mà test thực sự sử dụng.

### 7.1. Giới hạn tuổi của bằng chứng

Đặt thời hạn hiệu lực cho preflight dựa trên tốc độ thay đổi của môi trường và rủi ro của test. Một môi trường staging dùng chung có thể cần thời hạn ngắn hơn một môi trường cô lập, được tạo riêng cho pipeline.

Thời hạn không nên chỉ là một con số tùy ý. Hãy xem xét:

- Tần suất deployment hoặc thay đổi cấu hình.
- Mức độ chia sẻ môi trường giữa các pipeline.
- Khả năng thay đổi dữ liệu và phụ thuộc.
- Độ nhạy của test với trạng thái hệ thống.
- Thời gian từ lúc preflight kết thúc đến lúc test bắt đầu.

Nếu preflight hết hạn trước khi test bắt đầu, chạy lại các check bắt buộc và tạo snapshot mới.

### 7.2. Kiểm tra lại các giá trị dễ thay đổi

Với những điều kiện có thể thay đổi nhanh, có thể thực hiện xác minh nhẹ ngay trước test hoặc trong bước khởi tạo:

- Deployment revision vẫn là build mục tiêu.
- Feature flag quan trọng vẫn giữ giá trị đã ghi nhận.
- Dataset hoặc namespace vẫn đúng.
- Dịch vụ phụ thuộc vẫn sẵn sàng.
- Tài nguyên runner chưa vượt ngưỡng được phép.

Không cần chạy lại toàn bộ check nặng nếu một kiểm tra nhẹ có thể xác minh fingerprint hoặc revision. Nhưng nếu phát hiện khác biệt, phải đánh dấu snapshot cũ không còn phù hợp và áp dụng quy tắc chạy preflight mới.

### 7.3. Dùng fingerprint và revision

Khi không thể lưu toàn bộ cấu hình, ghi revision hoặc fingerprint được tạo theo cách an toàn. Ví dụ, có thể ghi config revision hoặc checksum của phần cấu hình không chứa secret. Khi so sánh, nhóm biết cấu hình có thay đổi mà không phải đưa nội dung bí mật vào artifact.

Fingerprint không thay thế bằng chứng chi tiết khi cần điều tra. Hãy lưu nguồn tham chiếu, thuật toán hoặc phiên bản cách tạo fingerprint để người vận hành hiểu giá trị đó đại diện cho điều gì.

### 7.4. Tránh race condition giữa preflight và test

Nếu nhiều pipeline dùng chung môi trường, có thể xảy ra tình huống một pipeline kiểm tra trạng thái rồi pipeline khác thay đổi môi trường trước khi test bắt đầu. Một số cách giảm rủi ro:

- Tạo môi trường riêng cho từng pipeline hoặc attempt.
- Dùng lease hoặc khóa có thời hạn khi cần độc quyền tài nguyên.
- Ghi deployment/config revision ngay trước khi thực thi.
- Gắn namespace dữ liệu theo run ID.
- Kiểm tra lại các điều kiện nhạy cảm ngay tại điểm bắt đầu test.

Không nên giữ khóa độc quyền lâu hơn cần thiết. Nếu dùng lease, phải có timeout và cơ chế giải phóng khi pipeline bị dừng.

## 8. Tích hợp preflight evidence vào CI/CD

Preflight chỉ tạo giá trị khi pipeline sử dụng kết quả của nó để đưa ra quyết định. Nếu pipeline luôn chạy test bất kể check thất bại, bằng chứng chỉ trở thành báo cáo sau sự cố.

Một luồng CI/CD tham khảo:

~~~text
Trigger pipeline
      |
      v
Create run and attempt IDs
      |
      v
Capture target metadata
      |
      v
Run preflight checks
      |
      v
Persist raw evidence and manifest
      |
      v
Evaluate readiness policy
      |
      +---- Not eligible ----> Mark blocked / notify owner
      |
      v
Verify evidence can be read
      |
      v
Start test execution
      |
      v
Attach preflight_id to test report
      |
      v
Publish linked run record
~~~

### 8.1. Tạo hồ sơ ngay cả khi test không chạy

Nếu preflight thất bại, pipeline phải lưu:

- Định danh test run và attempt.
- Các check đã chạy và chưa chạy.
- Kết quả, lý do và bằng chứng của check thất bại.
- Quyết định không bắt đầu test.
- Owner hoặc nhóm tiếp nhận xử lý.

Không tạo một báo cáo trống chỉ ghi “pipeline failed”. Hồ sơ này giúp nhóm nhận ra pipeline bị chặn bởi đầu vào và tránh hiểu nhầm rằng test case đã thực thi rồi thất bại.

### 8.2. Gắn preflight ID vào báo cáo test

Khi test bắt đầu, ghi preflight ID trong metadata của báo cáo, JUnit XML bổ sung properties, report JSON hoặc hệ thống quản lý test. Báo cáo cần có đường dẫn ngược đến manifest và các artifact chi tiết.

Nếu định dạng báo cáo chuẩn không cho phép thêm trường tùy chỉnh, có thể lưu một index record bên ngoài ánh xạ test run ID sang preflight ID. Điều quan trọng là liên kết phải bền vững và có thể truy vấn.

### 8.3. Kiểm tra việc lưu bằng chứng cũng là một quality gate

Nếu preflight đạt nhưng artifact store không lưu được manifest hoặc log bắt buộc, nhóm có thể mất khả năng truy vết. Vì vậy, cần có bước xác minh ghi và đọc lại những artifact thiết yếu trước khi cho phép test bắt đầu.

Với kho object storage, có thể xác minh object tồn tại, kích thước hợp lệ và quyền đọc phù hợp. Với hệ thống report nội bộ, xác minh record được tạo và có thể truy vấn theo run ID. Không cần tải lại artifact rất lớn nếu metadata và checksum đã đủ chứng minh tính toàn vẹn theo chính sách.

## 9. Xử lý preflight không đạt và chạy lại

Khi preflight không đạt, trước tiên xác định check nào thất bại và điều kiện nào cần khôi phục. Không chuyển ngay sang sửa test case nếu test chưa được thực thi.

### 9.1. Phân loại nguyên nhân

| Dấu hiệu | Nhóm nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Build quan sát khác build mục tiêu | Deployment hoặc pipeline chọn sai artifact. | Xác minh nguồn build, deployment revision và cấu hình job. |
| Database schema cũ | Migration chưa chạy hoặc môi trường chưa cập nhật. | Kiểm tra migration, triển khai đúng schema rồi chạy preflight mới. |
| API phụ thuộc timeout | Dịch vụ chưa sẵn sàng, mạng hoặc giới hạn tài nguyên. | Kiểm tra readiness, log và tình trạng phụ thuộc. |
| Tài khoản thiếu quyền | Credential hết hạn hoặc role/scope sai. | Cấp lại quyền theo quy trình, không ghi secret vào bằng chứng. |
| Fixture thiếu hoặc sai phiên bản | Seed chưa chạy, dữ liệu bị thay đổi hoặc test dùng sai dataset. | Khởi tạo dữ liệu theo phiên bản và tạo snapshot mới. |
| Không ghi được artifact | Storage lỗi, quyền ghi hoặc quota không đủ. | Khôi phục quyền hoặc dung lượng, xác minh khả năng đọc lại. |
| Check script lỗi | Lỗi công cụ, timeout hoặc phiên bản script không tương thích. | Điều tra check definition và runner; không coi kết quả là PASS. |

### 9.2. Không ghi đè lần kiểm tra trước

Sau khi khắc phục điều kiện, tạo attempt hoặc preflight ID mới theo quy ước. Lưu liên kết tới lần trước bằng trường retry-of hoặc supersedes nếu hệ thống hỗ trợ. Hồ sơ cũ vẫn cần được giữ theo chính sách lưu trữ để giải thích vì sao lần chạy ban đầu bị chặn.

Nếu một check được chạy lại riêng lẻ, ghi rõ đó là check retry và liên kết với snapshot gốc. Khi một phần điều kiện thay đổi, không ghép kết quả cũ và mới thành một snapshot tổng hợp mà không chỉ ra thời điểm và phiên bản của từng phần. Một manifest nên thể hiện rõ nó là ảnh chụp của một lần đánh giá cụ thể.

### 9.3. Khi nào cần mở defect?

Không phải mọi preflight failure đều là defect sản phẩm. Có thể phân loại thành:

- **Sự cố môi trường:** dịch vụ staging hoặc runner không sẵn sàng.
- **Lỗi cấu hình:** endpoint, feature flag hoặc revision không đúng.
- **Lỗi dữ liệu:** fixture hoặc seed không đáp ứng điều kiện.
- **Lỗi hạ tầng lưu trữ:** không thể lưu hoặc đọc artifact.
- **Lỗi công cụ preflight:** script hoặc check definition có lỗi.
- **Defect sản phẩm:** chỉ khi check thực sự xác minh một hành vi sản phẩm thuộc phạm vi và quan sát được vi phạm tiêu chí đã định.

Một defect cần có preflight ID, check ID, expected/actual, log, thời điểm, môi trường và các bước tái hiện. Nếu test chưa chạy, ghi rõ test execution chưa bắt đầu để tránh tạo ấn tượng rằng test case đã thất bại.

## 10. Bảo vệ, toàn vẹn và thời hạn lưu bằng chứng

Bằng chứng preflight có thể chứa thông tin về kiến trúc, endpoint nội bộ, cấu hình, quyền truy cập và trạng thái dữ liệu. Cần quản lý nó như dữ liệu vận hành có kiểm soát.

### 10.1. Không để lộ bí mật

Không lưu trực tiếp:

- Password, token, API key, private key hoặc cookie phiên.
- Connection string có thông tin xác thực.
- Header Authorization hoặc payload chứa bí mật.
- Dữ liệu cá nhân thật không cần thiết cho điều tra.
- Nội dung response có thông tin nhạy cảm không được phép lưu.

Hãy làm sạch log trước khi lưu, giới hạn trường dữ liệu được thu thập và kiểm tra cả artifact thô. Masking ở dashboard không đủ nếu file gốc vẫn chứa secret. Khi cần chứng minh quyền truy cập, lưu kết quả kiểm tra role/scope hoặc tham chiếu đến secret version, không lưu giá trị bí mật.

### 10.2. Phân quyền truy cập

Áp dụng quyền tối thiểu theo vai trò. Pipeline có quyền ghi artifact vào vùng của nó; kỹ sư được phân công có quyền đọc khi điều tra; người quản trị có quyền quản lý retention và chính sách. Không mở công khai artifact chỉ để tiện liên kết từ báo cáo.

Nếu dùng URI có chữ ký, thời hạn và phạm vi truy cập phải phù hợp với nhu cầu điều tra. Báo cáo lâu dài có thể giữ một artifact ID ổn định thay vì URL tạm thời đã hết hạn.

### 10.3. Bảo đảm tính toàn vẹn

Có thể lưu checksum, kích thước, content type và thời điểm tạo của artifact. Checksum giúp phát hiện file bị thay đổi hoặc hỏng trong quá trình truyền. Nếu cần yêu cầu kiểm toán cao hơn, dùng kho hỗ trợ versioning hoặc cơ chế append-only.

Không sửa nội dung bằng chứng gốc sau khi đã gắn với lần chạy. Nếu phát hiện metadata sai, tạo bản ghi hiệu chỉnh có người thực hiện, thời điểm và lý do; giữ lại lịch sử trước đó theo chính sách.

### 10.4. Quy định retention

Thời hạn lưu nên dựa trên:

- Mức độ quan trọng của release hoặc test run.
- Nhu cầu điều tra defect và incident.
- Yêu cầu hợp đồng, kiểm toán hoặc chính sách nội bộ.
- Dung lượng và chi phí lưu trữ.
- Rủi ro riêng tư và độ nhạy của dữ liệu.

Có thể giữ manifest và kết quả chuẩn hóa lâu hơn log chi tiết hoặc video lớn. Với release quan trọng, cân nhắc giữ lâu hơn theo chính sách. Khi hết hạn, xóa hoặc archive theo quy trình được kiểm soát; không để artifact nhạy cảm tồn tại vô thời hạn chỉ vì chưa có người dọn.

## 11. Tìm kiếm, so sánh và sử dụng bằng chứng khi điều tra

Bằng chứng chỉ hữu ích nếu nhóm có thể tìm thấy nó. Nên cho phép truy vấn theo test run ID, preflight ID, commit, build, môi trường, check ID, trạng thái và khoảng thời gian.

### 11.1. So sánh hai lần chạy

Khi hai lần chạy cùng commit cho kết quả khác nhau, so sánh:

1. Build ID và image digest.
2. Config revision và feature flag.
3. Dataset/seed version và trạng thái dữ liệu.
4. Schema revision và trạng thái migration.
5. Phiên bản runner, runtime, browser hoặc driver.
6. Trạng thái dịch vụ phụ thuộc và mã phản hồi.
7. Thời điểm, thời lượng và tài nguyên.
8. Những check bị bỏ qua, warning hoặc ngoại lệ được chấp thuận.

Diff nên tập trung vào các trường có thể ảnh hưởng đến kết quả. Không so sánh toàn bộ log theo kiểu văn bản nếu có thể chuẩn hóa các giá trị biến động trước.

### 11.2. Dùng bằng chứng để phân biệt lỗi test và lỗi môi trường

Nếu nhiều test không liên quan cùng thất bại và preflight cho thấy một dịch vụ dùng chung không sẵn sàng, đây là dấu hiệu cần điều tra môi trường. Nếu preflight đạt, build và dữ liệu đúng, nhưng một test luôn quan sát sai kết quả trong điều kiện ổn định, nhóm có thêm cơ sở điều tra sản phẩm hoặc test case.

Tuy nhiên, preflight PASS không loại trừ mọi vấn đề môi trường. Check có thể chưa bao phủ đúng phụ thuộc, hoặc trạng thái thay đổi sau khi kiểm tra. Hãy kết hợp bằng chứng preflight với log thực thi, trace, dữ liệu và thời điểm để kết luận.

### 11.3. Theo dõi xu hướng

Từ dữ liệu đã chuẩn hóa, nhóm có thể theo dõi:

- Tỷ lệ preflight đạt theo môi trường và theo check.
- Những check thường xuyên FAIL, BLOCKED hoặc ERROR.
- Thời gian preflight và check có thời lượng cao.
- Số test run bị chặn trước thực thi.
- Tỷ lệ artifact lưu thành công và đọc lại được.
- Số lần preflight hết hạn trước khi test bắt đầu.
- Số lần môi trường thay đổi giữa preflight và execution.
- Số ngoại lệ warning hoặc skipped còn hiệu lực.

Chỉ số cần đi kèm mẫu số, khoảng thời gian và cách tính. Ví dụ, tỷ lệ preflight đạt nên phân biệt số lần đánh giá hoàn tất với số lần bị lỗi công cụ; nếu gộp tất cả vào một tỷ lệ, nhóm có thể hiểu sai nguyên nhân.

## 12. Ví dụ thực tế: preflight cho kiểm thử thanh toán

Giả sử nhóm chuẩn bị chạy regression cho luồng thanh toán trên staging. Test cần build checkout mới, database schema tương thích, tài khoản sandbox có quyền tạo giao dịch, feature flag thanh toán đang bật và runner có thể lưu report.

**Tạo lần chạy:** Pipeline sinh test run ID, attempt ID và preflight ID. Metadata ghi nhận commit, build, môi trường, test suite revision và runner image.

**Kiểm tra build:** API metadata trả về build ID đúng mục tiêu. Kết quả PASS được lưu cùng response đã làm sạch và thời điểm truy vấn.

**Kiểm tra database:** Check schema phát hiện revision hiện tại cũ hơn revision yêu cầu. Kết quả FAIL với mức BLOCKING; manifest ghi expected và actual cùng log migration liên quan.

**Ra quyết định:** Pipeline không bắt đầu test thanh toán. Hồ sơ ghi execution status là NOT_STARTED và chỉ rõ check DB_SCHEMA làm gate thất bại. Nhóm vận hành cập nhật migration theo quy trình.

**Chạy lại:** Pipeline tạo attempt mới và preflight ID mới. Check schema giờ trả về revision phù hợp; các check tài khoản, feature flag, phụ thuộc và artifact store đều PASS. Manifest mới liên kết với attempt mới, còn hồ sơ FAIL ban đầu vẫn được giữ.

**Thực thi:** Test bắt đầu và báo cáo chứa preflight ID mới. Nếu test thất bại, kỹ sư có thể mở báo cáo, truy ngược tới snapshot điều kiện đầu vào và đối chiếu với log giao dịch.

Ví dụ cho thấy preflight không chỉ là một bước xanh/đỏ trong pipeline. Nó tạo bằng chứng có thể kiểm tra, giải thích vì sao test được phép bắt đầu và cung cấp ngữ cảnh để điều tra kết quả sau đó.

## 13. Checklist triển khai

### Trước khi thiết kế

- [ ] Xác định test suite và điều kiện đầu vào ảnh hưởng đến tính hợp lệ của nó.
- [ ] Phân loại check nền tảng và check theo từng loại test.
- [ ] Xác định expected value, phương pháp, timeout và owner cho từng check.
- [ ] Quy định mức blocking, warning và chính sách ngoại lệ.
- [ ] Thống nhất run ID, attempt ID và preflight ID.

### Khi thu thập

- [ ] Tạo định danh trước khi chạy check.
- [ ] Ghi build, commit, môi trường, cấu hình, dữ liệu và runner.
- [ ] Lưu kết quả từng check cùng expected/actual.
- [ ] Ghi timestamp, duration, phiên bản check và nguồn dữ liệu.
- [ ] Lưu log thô và manifest chuẩn hóa.
- [ ] Làm sạch secret và dữ liệu nhạy cảm trước khi lưu.
- [ ] Xác minh artifact có thể đọc lại.
- [ ] Gắn preflight ID vào test report hoặc hồ sơ test run.

### Trước khi bắt đầu test

- [ ] Tất cả check blocking đã đáp ứng chính sách.
- [ ] Warning hoặc skipped có lý do và phê duyệt nếu cần.
- [ ] Snapshot còn trong thời hạn hiệu lực.
- [ ] Build, config và dữ liệu vẫn đúng tại điểm bắt đầu.
- [ ] Bằng chứng và liên kết đã được lưu thành công.

### Khi xử lý thất bại

- [ ] Giữ nguyên hồ sơ preflight ban đầu.
- [ ] Phân biệt FAIL, BLOCKED và ERROR.
- [ ] Xác định owner cho check thất bại.
- [ ] Tạo attempt/preflight mới sau khi khắc phục.
- [ ] Ghi liên kết giữa các lần thử.
- [ ] Không đánh dấu test là Failed nếu test chưa thực thi.

### Bảo trì định kỳ

- [ ] Rà soát check lỗi thời hoặc trùng lặp.
- [ ] Cập nhật check definition có version và review.
- [ ] Theo dõi check thường xuyên chậm hoặc không ổn định.
- [ ] Kiểm tra retention, quyền truy cập và khả năng đọc artifact.
- [ ] Đánh giá lại thời hạn hiệu lực và điều kiện cần xác minh sát thời điểm chạy.

## 14. Những cách làm dễ làm mất giá trị bằng chứng

**Dùng một báo cáo preflight chung cho nhiều lần chạy.** Khi môi trường thay đổi, nhóm không biết báo cáo đại diện cho lần nào. Hãy tạo snapshot riêng cho từng attempt.

**Chỉ lưu trạng thái tổng thể.** Một kết quả FAIL không cho biết check nào thất bại hoặc expected/actual là gì. Lưu cả kết quả chi tiết từng check.

**Coi check lỗi là PASS mặc định.** Timeout hoặc lỗi script không chứng minh điều kiện đã đạt. Dùng ERROR hoặc trạng thái phù hợp và chặn theo chính sách.

**Ghi đè kết quả cũ sau khi chạy lại.** Việc này xóa lịch sử điều tra. Tạo ID mới và liên kết lần thử mới với lần cũ.

**Chụp ảnh màn hình nhưng không có metadata.** Ảnh không tự cho biết build, môi trường, thời điểm hay run ID. Đính kèm metadata và liên kết ảnh với check cụ thể.

**Chạy test dù bằng chứng chưa lưu được.** Nếu nhóm không thể đọc lại manifest hoặc artifact bắt buộc, khả năng truy vết của kết quả bị suy giảm. Đưa xác minh lưu trữ vào quality gate.

**Thu thập quá nhiều dữ liệu nhạy cảm.** Log đầy đủ nhưng chứa token hoặc dữ liệu cá nhân có thể tạo rủi ro lớn. Thu thập đúng trường cần thiết, làm sạch trước khi lưu và phân quyền đọc.

**Không xem xét thời gian giữa preflight và execution.** Snapshot cũ có thể không còn phản ánh môi trường. Đặt TTL và kiểm tra lại các giá trị dễ thay đổi.

## 15. Phân công trách nhiệm và vận hành lâu dài

Một quy trình preflight cần có owner ở cả ba lớp:

- **Owner của check:** định nghĩa điều kiện, expected value, timeout, cách thu bằng chứng và xử lý khi check thất bại.
- **Owner của nền tảng chạy:** duy trì runner, quyền truy cập, môi trường, artifact store và khả năng quan sát.
- **Owner của test suite:** xác định điều kiện đầu vào cần thiết, đánh giá warning/ngoại lệ và xác nhận preflight có đủ phạm vi cho suite.

Nhóm cần quy định ai có quyền thay đổi readiness policy, ai chấp thuận ngoại lệ và ai chịu trách nhiệm khi artifact không thể truy cập. Các thay đổi về check definition, mức độ blocking, TTL và schema nên được version hóa và review như thay đổi mã nguồn.

Định kỳ xem lại các check không còn phát hiện rủi ro, check tạo cảnh báo giả hoặc check có thời gian chạy quá dài. Một check chỉ nên tồn tại nếu nó cung cấp thông tin có thể hành động hoặc bảo vệ một điều kiện quan trọng. Khi loại bỏ hoặc thay đổi check, ghi nhận phiên bản chính sách để các lần chạy lịch sử vẫn được diễn giải đúng.

## Kết luận

Bằng chứng preflight cần gắn với đúng test run và attempt để phản ánh điều kiện đầu vào tại thời điểm thực thi. Một hồ sơ tốt có định danh, metadata, kết quả từng check, expected/actual, thời gian, phiên bản công cụ và liên kết tới artifact thô. Pipeline sử dụng hồ sơ đó để quyết định có cho phép test bắt đầu, đồng thời giữ lại bằng chứng ngay cả khi lần chạy bị chặn.

Khi các snapshot được lưu nhất quán, nhóm có thể so sánh môi trường giữa các lần chạy, xác định nguyên nhân đầu vào, tái lập điều kiện và truy vết defect. Điều này làm cho kết quả kiểm thử có cơ sở rõ ràng hơn và giúp quy trình vận hành được duy trì qua nhiều lần chạy, nhiều người thực hiện và nhiều phiên bản sản phẩm.
