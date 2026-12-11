# Tổ chức một đợt kiểm thử từ preflight đến báo cáo tổng kết

Một đợt kiểm thử có chất lượng cần được tổ chức như một hoạt động vận hành có mục tiêu, người chịu trách nhiệm, điều kiện bắt đầu, bằng chứng trong quá trình chạy và quyết định kết thúc. Chỉ chạy một lệnh test rồi gửi số lượng pass/fail chưa đủ để chứng minh một bản phát hành sẵn sàng. Nhóm cần xác nhận môi trường và dữ liệu, khóa cấu hình, chọn phạm vi test, theo dõi tiến độ, phân tích thất bại, quản lý defect, kiểm tra hồi quy và tổng hợp kết quả có thể truy vết.

Bài thực hành này đi qua toàn bộ vòng đời của một đợt kiểm thử cho release candidate của dịch vụ checkout. Tình huống giả định gồm API giỏ hàng, tính giá, thanh toán, tạo đơn hàng và phát thông báo. Nhóm sẽ chuẩn bị môi trường, chạy smoke và regression suite, xử lý một test thất bại, đánh giá một flaky candidate, xác minh bản sửa rồi lập báo cáo cuối. Các tên dịch vụ, số liệu và lệnh trong bài là ví dụ để luyện cách tổ chức; khi áp dụng cần thay bằng cấu hình và quy ước thực tế của dự án.

## 1. Kết quả cần đạt của một đợt kiểm thử

Trước khi lập lịch, xác định đợt kiểm thử cần trả lời quyết định nào. Ví dụ, đợt này nhằm xác định release candidate có đáp ứng tiêu chí chất lượng để chuyển sang staging acceptance hay chưa.

Một đợt kiểm thử được xem là có thể đánh giá khi có đủ các đầu ra:

- Phạm vi và mục tiêu kiểm thử đã được thống nhất.
- Build, commit, môi trường, dữ liệu và cấu hình được định danh.
- Preflight xác nhận các điều kiện sẵn sàng hoặc ghi rõ ngoại lệ đã duyệt.
- Test plan xác định suite, thứ tự, người chạy, thời gian và tiêu chí đạt.
- Kết quả thực thi có báo cáo, log, trace và artifact liên kết với run ID.
- Mọi thất bại được phân loại, có defect hoặc lý do loại trừ rõ ràng.
- Bản sửa được xác minh bằng test tái hiện và regression phù hợp.
- Kết quả tổng hợp phân biệt pass, fail, skip, blocked, flaky và test chưa chạy.
- Có quyết định cuối cùng: đạt, đạt có điều kiện, chưa đạt hoặc cần chạy lại.

Đầu ra không chỉ là một con số. Một báo cáo “98% pass” không thể hiện 2% còn lại là lỗi bảo mật nghiêm trọng, test bị skip hay lỗi môi trường. Cần giải thích mức độ rủi ro và phần kiểm thử chưa được thực hiện.

## 2. Tình huống thực hành và phạm vi

Giả sử nhóm chuẩn bị kiểm thử release candidate `checkout-2026.12.15-rc1`. Thay đổi chính gồm cập nhật quy tắc tính thuế, điều chỉnh timeout thanh toán và nâng phiên bản một dependency của API order.

Phạm vi bao gồm:

| Khu vực | Nội dung cần xác minh | Loại kiểm thử |
|---|---|---|
| Cart | Thêm/xóa sản phẩm, số lượng, giá và tồn kho | API, integration |
| Pricing/tax | Chiết khấu, thuế, làm tròn và currency | Unit, API, boundary |
| Payment | Approved, declined, timeout và retry an toàn | API, integration, negative |
| Order | Tạo đơn, chuyển trạng thái và chống tạo trùng | API, database integration |
| Notification | Phát thông báo sau khi đơn được xác nhận | Contract, integration |
| CI/release | Discovery, artifact, quality gate và traceability | Pipeline validation |

Ngoài phạm vi đợt này có thể gồm kiểm thử tải quy mô lớn hoặc đánh giá xâm nhập chuyên sâu. Nếu một hoạt động ngoài phạm vi là gate bắt buộc để phát hành, phải ghi rõ trạng thái của gate đó và không suy diễn rằng nó đã đạt chỉ vì các suite trong đợt này thành công.

### Mục tiêu và tiêu chí chấp nhận

Ví dụ tiêu chí được thống nhất trước khi chạy:

- Tất cả smoke test bắt buộc phải đạt.
- Các luồng thanh toán và tạo đơn trọng yếu không có defect Critical/High chưa được xử lý.
- Không có lỗi làm sai tổng tiền, currency, thuế hoặc trạng thái đơn hàng.
- Regression suite bắt buộc hoàn tất; mọi skip/xfail đều có lý do và owner.
- Không có collection error hoặc test bắt buộc bị mất khỏi discovery.
- Các failure event được phân loại thành product defect, test issue, environment issue hoặc flaky candidate.
- Artifact và log đủ để truy vết tới commit, build và run ID.
- Các quality gate bảo mật và triển khai bắt buộc được đánh giá riêng theo chính sách dự án.

Tiêu chí cần có ngưỡng rõ ràng. “Không có lỗi nghiêm trọng” phải được định nghĩa theo severity và quy trình release; “test hoàn tất” phải nói rõ test nào được chọn, thực thi, skip hoặc bị hủy.

## 3. Phân công vai trò và quyền quyết định

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng mỗi hoạt động cần một người chịu trách nhiệm cuối cùng. Mẫu phân công tham khảo:

| Vai trò | Trách nhiệm trong đợt kiểm thử | Đầu ra |
|---|---|---|
| Test lead | Lập kế hoạch, phạm vi, lịch, điều phối và quyết định trạng thái test cycle | Test plan, daily status, final report |
| QA/test engineer | Thiết kế và thực thi test, thu thập bằng chứng, xác nhận defect | Test result, evidence, defect report |
| Developer/component owner | Hỗ trợ phân tích, sửa lỗi và cung cấp build chứa bản sửa | Root-cause analysis, commit/PR, fix note |
| Environment/CI owner | Chuẩn bị runner, service, cấu hình, quyền và artifact pipeline | Readiness record, CI run, environment log |
| Data owner | Chuẩn bị, làm mới, cô lập và bảo vệ dữ liệu test | Dataset version, seed, reset/cleanup record |
| Release owner/Product | Làm rõ tác động nghiệp vụ và chấp thuận quyết định phát hành | Go/no-go hoặc risk acceptance |

Test lead điều phối chất lượng bằng chứng và tiến độ, nhưng không tự nhận quyền chấp thuận rủi ro nghiệp vụ hoặc bảo mật nếu quyền đó thuộc vai trò khác. Defect được giao cho component owner phù hợp; người xác minh bản sửa nên kiểm tra bằng chứng độc lập với người viết thay đổi khi quy trình yêu cầu.

## 4. Lập test plan và lịch chạy

Test plan cần đủ cụ thể để một thành viên khác có thể thực hiện cùng phạm vi và tái tạo kết quả. Nội dung tối thiểu:

1. Mục tiêu, phạm vi trong/ngoài phạm vi và rủi ro chính.
2. Build, commit, branch, artifact và môi trường mục tiêu.
3. Suite, test case, thứ tự và loại kiểm thử.
4. Điều kiện dữ liệu, seed, tài khoản và cách reset.
5. Cấu hình runner, worker, shard, timeout và retry policy.
6. Lịch chạy, người thực hiện và người hỗ trợ.
7. Tiêu chí bắt đầu, tạm dừng, kết thúc và chấp nhận.
8. Quy trình ghi nhận defect, flaky test và ngoại lệ.
9. Artifact cần lưu và thời hạn lưu.

Một lịch mẫu:

| Giai đoạn | Hoạt động | Điều kiện hoàn tất |
|---|---|---|
| T-1 ngày | Xác nhận build, môi trường, dữ liệu, quyền và runner | Preflight được ký xác nhận |
| 09:00 | Smoke test | Các kiểm tra nền tảng đạt hoặc có blocker rõ ràng |
| 09:30 | API và integration suite | Kết quả và artifact được lưu |
| 11:00 | Regression suite | Toàn bộ test bắt buộc có trạng thái cuối |
| 14:00 | Triage và điều tra | Defect có owner, severity và next action |
| 15:30 | Fix verification/retest | Test tái hiện và regression liên quan có kết quả |
| 16:30 | Tổng hợp và review | Báo cáo, rủi ro và khuyến nghị được thống nhất |

Lịch cần có thời gian dự phòng cho việc dựng lại môi trường, điều tra và chạy lại. Không dùng thời lượng dự kiến làm bằng chứng rằng test đã hoàn tất.

## 5. Preflight: kiểm tra điều kiện trước khi chạy

Preflight là cổng xác nhận mọi điều kiện cần thiết đã sẵn sàng. Nếu thiếu một điều kiện quan trọng, nhóm nên dừng hoặc giới hạn phạm vi thay vì chạy toàn suite trên nền tảng không đáng tin cậy.

### Kiểm tra build và mã nguồn

- Xác nhận release candidate, commit SHA, branch và build ID.
- Kiểm tra artifact được tạo từ đúng commit và có checksum/digest nếu hệ thống hỗ trợ.
- Xác nhận dependency lockfile và phiên bản runtime.
- Kiểm tra migration, feature flag và cấu hình phát hành liên quan.
- Đảm bảo không có thay đổi ngoài kế hoạch được đưa vào build.

### Kiểm tra môi trường và dịch vụ

- Runner hoạt động, đúng image, OS, kiến trúc và quota.
- Các service phụ trợ khỏe mạnh và đúng phiên bản.
- Database, cache, queue và object storage có thể truy cập.
- DNS, TLS, proxy, network policy và quyền truy cập đã được kiểm tra.
- Đồng hồ hệ thống và timezone được đồng bộ theo yêu cầu.
- Có đủ dung lượng disk, memory, connection pool và worker.

### Kiểm tra công cụ và cấu hình test

- Test runner, plugin, browser/driver và package đã cài đúng phiên bản.
- Test discovery và marker/filter được kiểm tra trước.
- Secret được cấp qua cơ chế an toàn; không ghi vào log hoặc repository.
- Timeout, concurrency, shard và retry đúng với test plan.
- Đường dẫn report và artifact đã tồn tại hoặc pipeline có thể tạo.

### Go/no-go preflight

| Điều kiện | Kết quả | Hành động khi không đạt |
|---|---|---|
| Đúng build/commit | PASS/FAIL | Dừng, xác minh artifact và nguồn build |
| Môi trường sẵn sàng | PASS/FAIL | Giao environment owner khắc phục |
| Dữ liệu và tài khoản hợp lệ | PASS/FAIL | Reset hoặc tạo dataset mới |
| Discovery đúng phạm vi | PASS/FAIL | Sửa config/filter trước khi chạy |
| Runner và dependency sẵn sàng | PASS/FAIL | Khôi phục runner hoặc pin dependency |
| Artifact/log path hoạt động | PASS/FAIL | Sửa quyền và cấu hình lưu bằng chứng |

Chỉ bắt đầu suite chính khi các điều kiện bắt buộc đạt hoặc ngoại lệ đã được phê duyệt, có scope, owner, rủi ro và thời hạn. Không chuyển một lỗi preflight thành kết quả test fail nếu test chưa thực sự được chạy.

## 6. Chuẩn bị dữ liệu và cô lập trạng thái

Dữ liệu test phải đại diện cho các luồng nghiệp vụ và có thể tái tạo. Với checkout, cần có ít nhất các nhóm dữ liệu:

- Giỏ hàng hợp lệ với một hoặc nhiều sản phẩm.
- Sản phẩm hết hàng hoặc thay đổi tồn kho.
- Mã giảm giá hợp lệ, hết hạn, không đủ điều kiện và dùng vượt giới hạn.
- Currency và mức thuế khác nhau, bao gồm trường hợp làm tròn.
- Payment approved, declined, timeout và lỗi gateway.
- Đơn hàng ở các trạng thái Draft, Confirmed, Cancelled hoặc trạng thái tương ứng của ứng dụng.
- Tài khoản có vai trò và tenant khác nhau để kiểm tra quyền.

Quy tắc dữ liệu:

1. Ưu tiên dữ liệu tổng hợp hoặc đã khử nhận dạng.
2. Ghi dataset version, seed, nguồn và cách tạo dữ liệu.
3. Tạo namespace riêng theo run, worker hoặc test khi chạy song song.
4. Không dùng tài khoản hoặc bản ghi dùng chung nếu test có thể sửa/xóa chúng.
5. Có quy trình reset, rollback hoặc cleanup kể cả khi test thất bại.
6. Kiểm tra dữ liệu trước và sau đợt chạy để phát hiện side effect ngoài dự kiến.

Nếu dùng database snapshot, ghi snapshot ID và migration đã áp dụng. Nếu test tạo dữ liệu qua API, lưu định danh các bản ghi để cleanup. Không dùng dữ liệu production có thông tin cá nhân nếu chưa có phê duyệt và biện pháp bảo vệ tương ứng.

## 7. Khóa cấu hình và tạo khả năng tái lập

Một lần chạy chỉ có thể so sánh với lần khác khi cấu hình được ghi nhận. Manifest của đợt kiểm thử nên có:

| Thuộc tính | Ví dụ |
|---|---|
| Test cycle ID | `TC-CHECKOUT-RC1-20261215` |
| Build/commit | `checkout-2026.12.15-rc1`, SHA rút gọn |
| Runner | Linux image digest và runner label |
| Runtime | Python/Node/JDK version phù hợp dự án |
| Test tools | Runner, plugin, browser/driver version |
| Dataset | `checkout-regression-v5`, seed `8421` |
| Execution | 4 workers, 3 shards, timeout 60s, retry 0 |
| Environment | staging-test, service versions, feature flags |
| Trigger | manual, PR, scheduled hoặc release |

Ghi cấu hình đã làm sạch secret. Không đưa password, token, private key hoặc dữ liệu xác thực vào manifest. Nếu cần so sánh biến môi trường, lưu tên biến và trạng thái đã bật/tắt hoặc giá trị không nhạy cảm.

Không thay đổi runner, dataset hoặc feature flag giữa chừng mà không ghi nhận. Nếu bắt buộc thay đổi để khắc phục blocker, tạo revision mới của test cycle hoặc ghi sự kiện cấu hình để người đọc biết kết quả nào được chạy trên cấu hình nào.

## 8. Chọn thứ tự suite và chiến lược thực thi

Một trình tự thường phù hợp:

1. **Sanity/preflight tests:** xác nhận endpoint, database, authentication và dependency cơ bản.
2. **Smoke tests:** xác nhận luồng chính có thể hoạt động trên build mới.
3. **Unit/API tests:** kiểm tra logic và hợp đồng với thời gian phản hồi nhanh.
4. **Integration tests:** xác minh tương tác giữa các service và datastore.
5. **Regression tests:** kiểm tra các chức năng đã tồn tại và khu vực bị ảnh hưởng bởi thay đổi.
6. **Non-functional checks:** performance, reliability, security hoặc accessibility theo phạm vi đợt chạy.
7. **Release-specific checks:** migration, configuration, deployment và rollback readiness.

Không nhất thiết mọi dự án dùng đúng thứ tự này. Smoke test có thể chạy song song với một phần unit test; integration test cần đợi service sẵn sàng; migration test cần môi trường dữ liệu riêng. Điều quan trọng là dependency giữa các suite được ghi rõ và test không chạy khi điều kiện trước chưa đạt.

Với suite lớn, chia shard theo lịch sử thời lượng và nhóm chức năng. Tránh để shard chậm nhất quyết định thời gian hoàn tất do phân bổ mất cân bằng. Khi chạy song song, bảo đảm dữ liệu, file, port, queue và tài khoản không tranh chấp.

## 9. Thực thi bằng lệnh và CI/CD

Ví dụ với pytest, lệnh cụ thể phụ thuộc repository và cấu hình thực tế. Một chuỗi chạy tham khảo:

```bash
# Xác nhận phiên bản và discovery
python --version
pytest --version
pytest --collect-only -q

# Chạy smoke suite và lưu báo cáo
pytest -q -m smoke --junitxml=artifacts/smoke.xml

# Chạy regression suite
pytest -q -m regression --junitxml=artifacts/regression.xml

# Hiển thị các test chạy lâu để phục vụ phân tích
pytest -q -m regression --durations=20
```

Các marker `smoke` và `regression` phải được khai báo theo dự án. Thư mục `artifacts` cần được tạo trước hoặc do pipeline chuẩn bị. Không chạy lệnh minh họa một cách máy móc nếu repository dùng runner hoặc package manager khác.

CI workflow cần thực hiện theo thứ tự có kiểm soát:

- Checkout đúng commit và xác minh artifact.
- Khôi phục/cài dependency theo lockfile.
- Dựng service phụ trợ và kiểm tra health.
- Tạo hoặc khôi phục dataset, thiết lập seed.
- Thu thập test và lưu danh sách test ID.
- Chạy suite theo matrix/shard đã định.
- Xuất JUnit, coverage, log và artifact dù test thất bại.
- Tổng hợp kết quả, cập nhật status check và liên kết run ID.
- Dọn tài nguyên theo chính sách, đồng thời giữ bằng chứng cần thiết.

Không để bước cleanup xóa artifact trước khi upload. Cần bảo đảm báo cáo vẫn được xuất khi test fail, timeout hoặc job bị hủy; nếu không thể, ghi rõ phần bằng chứng bị thiếu.

## 10. Theo dõi trong khi chạy

Test lead hoặc người trực cần quan sát tiến độ theo run ID và trạng thái từng job/shard. Theo dõi:

- Queue time, setup time, execution duration và total duration.
- Số test discovered, selected, started, passed, failed, skipped và deselected.
- Job/shard đang chạy, hoàn tất, retry, timeout hoặc bị hủy.
- CPU, memory, disk, database connection, queue depth và network.
- Tỷ lệ lỗi theo service, endpoint, test suite và failure signature.
- Dung lượng log/artifact và tình trạng upload.

Không can thiệp vào test đang chạy chỉ vì một job chậm hơn dự kiến. Trước tiên xác định nó đang chờ tài nguyên, xử lý dữ liệu lớn, bị deadlock hay thực sự treo. Nếu phải dừng run, ghi người quyết định, thời điểm, lý do và phạm vi test chưa được thực thi.

### Điều kiện tạm dừng

Ví dụ các điều kiện cần tạm dừng hoặc hủy một phần đợt chạy:

- Môi trường dùng chung bị mất ổn định hoặc có nguy cơ ảnh hưởng dữ liệu ngoài phạm vi.
- Artifact/build không khớp commit đã phê duyệt.
- Test tạo side effect thật ngoài dự kiến.
- Dịch vụ phụ trợ quá tải do concurrency của suite.
- Phát hiện lỗi nghiêm trọng khiến các test tiếp theo không còn ý nghĩa hoặc có thể gây hại dữ liệu.

Khi tiếp tục, phải xác nhận trạng thái môi trường và dữ liệu đã được khôi phục, đồng thời quyết định chạy lại toàn bộ hay chỉ phần bị ảnh hưởng.

## 11. Thu thập và bảo toàn bằng chứng

Bằng chứng cần giúp người khác hiểu điều gì xảy ra, tái hiện được và liên kết được với đúng phiên bản. Một bộ artifact thường gồm:

- Test plan và preflight checklist đã xác nhận.
- Manifest môi trường, build, commit, dataset và cấu hình.
- Danh sách test ID được khám phá và được chọn.
- JUnit XML hoặc báo cáo gốc của runner.
- Log theo test, service và thời gian.
- Stack trace, screenshot, video, trace ID hoặc request ID khi phù hợp.
- CI run URL/ID, job/shard ID và artifact link.
- Defect ID, phân loại nguyên nhân và lịch sử retry.
- Báo cáo xác minh bản sửa và regression.

Nên dùng cấu trúc lưu trữ có thể tìm theo test cycle ID:

```text
test-cycle/TC-CHECKOUT-RC1-20261215/
  manifest.json
  plan.md
  preflight.md
  discovery/
    collected-tests.txt
  results/
    smoke.xml
    regression.xml
    summary.json
  logs/
  traces/
  screenshots/
  defects/
  verification/
  final-report.md
```

Đây là cấu trúc gợi ý. Artifact cần có retention phù hợp và quyền truy cập đúng. Redact secret, token, cookie, dữ liệu thanh toán và thông tin cá nhân trước khi chia sẻ. Không chỉ lưu screenshot nếu log/trace có thể cung cấp nguyên nhân; cũng không thu thập quá nhiều dữ liệu nhạy cảm không phục vụ điều tra.

## 12. Phân loại thất bại và triage defect

Khi test thất bại, không lập tức kết luận sản phẩm có bug. Phân loại ban đầu giúp giao đúng người và chọn bước tiếp theo.

| Loại | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Product defect | Hành vi thực tế vi phạm yêu cầu hoặc contract | Tạo defect, gắn component owner và severity |
| Test defect | Assertion, setup, teardown hoặc test logic sai | Giao test owner sửa và xác minh test |
| Test data issue | Dữ liệu thiếu, cũ, trùng hoặc không hợp lệ | Tạo lại dataset và chạy lại phạm vi liên quan |
| Environment/CI issue | Runner, network, database hoặc service phụ trợ lỗi | Giao environment/CI owner, giữ log hạ tầng |
| Flaky candidate | Kết quả thay đổi giữa các lần chạy tương đương | Giữ attempt, seed, worker, timing và điều tra tính ổn định |
| Configuration/deployment issue | Sai feature flag, migration, secret hoặc artifact | Kiểm tra manifest và pipeline |
| Insufficient evidence | Chưa đủ thông tin để phân loại | Ghi rõ bằng chứng cần bổ sung và owner |

Mỗi defect nên có summary, build/commit, môi trường, bước tái hiện, expected/actual, tần suất, severity, priority, owner, bằng chứng và next action. Nếu báo cáo trùng, liên kết tới canonical issue nhưng vẫn giữ bằng chứng và phạm vi ảnh hưởng riêng của lần phát hiện.

Severity mô tả mức độ tác động; priority mô tả thứ tự xử lý. Một lỗi sai tổng tiền hoặc lộ dữ liệu có thể nghiêm trọng hơn lỗi giao diện, ngay cả khi số lần xuất hiện ít. Không dùng tỷ lệ pass tổng để che giấu một defect Critical.

## 13. Điều tra flaky test và retry có kiểm soát

Một test chỉ được xem là flaky khi có bằng chứng kết quả không ổn định trong điều kiện được cho là tương đương. Một lần fail rồi một lần pass sau retry là tín hiệu cần điều tra, chưa đủ để xác nhận nguyên nhân.

Khi gặp flaky candidate:

1. Giữ nguyên log và artifact của lần fail đầu tiên.
2. Ghi commit, run ID, seed, worker, shard, dữ liệu và môi trường.
3. Chạy test riêng trong tiến trình mới để tạo baseline.
4. Chạy cùng nhóm test hoặc theo thứ tự nghi vấn để phát hiện state leakage.
5. So sánh suite tuần tự và song song nếu nghi ngờ race condition.
6. Đối chiếu local/CI, dependency, timezone, network và tài nguyên.
7. Ghi failure rate cùng sample size, không chỉ phần trăm.
8. Tạo flaky issue có owner, mức ảnh hưởng và thời điểm xem lại.

Retry policy phải giới hạn và lưu từng attempt. Nếu lần đầu fail nhưng retry pass, báo cáo cần thể hiện test có flaky/retried outcome theo quy ước; không chuyển âm thầm thành pass thuần. Quarantine chỉ được dùng khi có scope, người duyệt, lý do, hạn và kế hoạch khôi phục. Không bỏ test quan trọng khỏi gate mà không có biện pháp kiểm tra thay thế được chấp thuận.

## 14. Retest và regression sau bản sửa

Khi developer cung cấp build mới, xác minh đúng commit/PR và các thay đổi liên quan trước khi chạy lại. Phạm vi retest nên gồm:

- Test tái hiện defect trước đây.
- Test ở cùng module hoặc service có thể bị ảnh hưởng.
- Test hợp đồng giữa các thành phần liên quan.
- Regression cho luồng nghiệp vụ chính.
- Test dữ liệu, migration, quyền và side effect nếu bản sửa chạm các khu vực đó.
- Test song song hoặc môi trường đã làm lộ flaky behavior nếu đó là nguyên nhân.

Không chỉ chạy test đã fail. Một bản sửa timeout thanh toán có thể ảnh hưởng retry, idempotency và trạng thái đơn hàng. Dựa trên impact analysis để chọn regression scope.

Kết quả retest cần ghi build mới, commit, test ID, môi trường, dataset, attempt, artifact và kết luận. Nếu test tái hiện đạt nhưng regression khác thất bại, defect mới cần được phân loại; không đóng toàn bộ issue chỉ vì một assertion đã xanh.

## 15. Tổng hợp kết quả và tính độ bao phủ của đợt chạy

Kết quả cuối cần đối chiếu số test dự kiến với số test được khám phá, chọn và thực thi. Ví dụ:

| Trạng thái | Số lượng | Cách diễn giải |
|---|---:|---|
| Planned | 500 | Tổng test dự kiến theo test plan |
| Discovered | 500 | Runner tìm thấy đúng tập test |
| Selected | 480 | 20 test không thuộc filter của đợt chạy |
| Passed | 462 | Test đạt |
| Failed | 8 | Test có kết quả không đạt cần phân loại |
| Skipped | 6 | Không thực thi do điều kiện/skip đã ghi nhận |
| Xfailed | 2 | Thất bại dự kiến theo issue đã biết |
| Blocked/not run | 2 | Không bắt đầu do job bị dừng hoặc phụ thuộc chưa sẵn sàng |

Các số liệu là ví dụ và cách tính phụ thuộc runner. Báo cáo cần giải thích 20 test ngoài filter, 2 test chưa chạy và mọi skip/xfail. Không tính deselected là passed; không tính test chưa chạy là failed; không gộp lỗi collection vào test failure thông thường.

Có thể báo cáo các chỉ số:

- Execution completion = số test có trạng thái thực thi cuối / số test được chọn.
- Pass rate = số test pass / số test có kết quả pass/fail theo định nghĩa được công bố.
- Failure rate = số test fail / số test có kết quả pass/fail.
- Skip rate = số test skip / số test được chọn.
- Discovery variance = chênh lệch giữa danh sách dự kiến và danh sách được khám phá.
- Queue, execution và total duration để hiểu hiệu năng vận hành.

Không dùng pass rate làm chỉ số chất lượng duy nhất. Một suite có pass rate 100% nhưng chỉ chạy 60% test dự kiến vẫn chưa đủ bằng chứng để chấp thuận.

## 16. Quyết định kết thúc đợt kiểm thử

Test lead tổng hợp kết quả và trình bày rủi ro cho release owner. Các trạng thái kết thúc tham khảo:

| Quyết định | Khi nào sử dụng | Điều kiện/ghi chú |
|---|---|---|
| Pass | Các gate bắt buộc đạt, không có defect vượt ngưỡng và bằng chứng đầy đủ | Có thể chuyển sang bước release kế tiếp |
| Pass with conditions | Còn rủi ro đã được đánh giá và chấp thuận đúng thẩm quyền | Ghi owner, workaround, hạn và điều kiện theo dõi |
| Fail | Có defect hoặc gate không đạt tiêu chí chấp nhận | Không khuyến nghị phát hành cho tới khi xử lý |
| Inconclusive | Môi trường, dữ liệu hoặc bằng chứng không đủ để kết luận | Cần sửa điều kiện và chạy lại |
| Partial | Chỉ một phần phạm vi đã hoàn tất | Nêu rõ phần đã chạy và phần còn thiếu; không suy rộng kết quả |

Nếu có ngoại lệ, liên kết exception ID và người phê duyệt. Test lead không được tự chấp nhận rủi ro vượt quyền. Nếu có lỗi bảo mật, dữ liệu hoặc tuân thủ, tuân thủ quy trình escalation chuyên biệt.

## 17. Mẫu báo cáo tổng kết

Một báo cáo ngắn nhưng có thể truy vết có thể dùng cấu trúc:

```text
TEST CYCLE SUMMARY

Test cycle ID:
Release candidate / build:
Commit SHA:
Environment:
Dataset version / seed:
Runner / runtime / tool versions:
Execution window:
Test lead:

OBJECTIVE AND SCOPE
- In scope:
- Out of scope:
- Acceptance criteria:

PREFLIGHT
- Build and artifact:
- Environment and services:
- Data and access:
- Test discovery/configuration:
- Exceptions:

EXECUTION RESULTS
- Planned / discovered / selected / executed:
- Passed / failed / skipped / xfailed / blocked:
- Queue / execution / total duration:
- CI run IDs and artifact links:

DEFECTS AND RISKS
- Critical/High defects:
- Other defects:
- Flaky candidates:
- Environment/test issues:
- Accepted exceptions and expiry:

RETEST AND REGRESSION
- Fix builds/commits:
- Tests rerun:
- Verification evidence:
- Remaining failures:

FINAL DECISION
- Pass / Pass with conditions / Fail / Inconclusive / Partial:
- Rationale:
- Residual risks:
- Required follow-up, owner and due date:
- Approver and timestamp:
```

Liên kết tới báo cáo JUnit, log, trace, screenshot, defect và CI run thay vì sao chép toàn bộ dữ liệu vào phần summary. Nếu artifact hết hạn, ghi nơi lưu dài hạn hoặc mã tham chiếu thay thế.

## 18. Ví dụ tổng hợp một đợt kiểm thử

Trong test cycle checkout RC1, preflight xác nhận đúng build, database snapshot và runner. Smoke test đạt. Regression suite khám phá đủ 500 test theo baseline, 480 test được chọn; 462 pass, 8 fail, 6 skip, 2 xfail và 2 test chưa chạy do một shard bị hủy khi service phụ trợ mất kết nối. Nhóm không tính hai test chưa chạy là pass.

Triage phân loại 8 failure:

- 3 failure là regression ở tính thuế do rounding rule thay đổi ngoài dự kiến.
- 2 failure là test data issue vì coupon fixture hết hạn.
- 2 failure là flaky candidate ở payment timeout, chỉ xuất hiện khi chạy song song.
- 1 failure là environment issue do database connection pool bị cạn.

Developer sửa rounding rule; Data owner cập nhật coupon factory; QA Automation cô lập payment test theo worker để điều tra; Environment owner điều chỉnh pool và giới hạn concurrency. Sau khi có build mới, nhóm chạy test tái hiện thuế, các case coupon, suite thanh toán song song và regression checkout liên quan. Hai flaky candidate được xác minh qua nhiều lần chạy và có artifact; nếu chưa đủ cửa sổ xác minh, chúng vẫn được ghi là rủi ro mở.

Báo cáo cuối có thể kết luận **Pass with conditions** nếu các lỗi nghiệp vụ đã được sửa và xác minh, nhưng payment flaky issue còn mở với mitigation được phê duyệt, owner và hạn khôi phục. Nếu test thanh toán là gate bắt buộc và không có kiểm tra thay thế được chấp thuận, quyết định phải là Fail hoặc Inconclusive theo tiêu chí release, không được tự hạ thành Pass.

Ví dụ này nhấn mạnh rằng quyết định phụ thuộc tiêu chí đã thống nhất trước đợt chạy và thẩm quyền chấp nhận rủi ro, không phụ thuộc mong muốn đạt trạng thái xanh.

## 19. Checklist tổng thể từ preflight đến báo cáo

### Trước khi chạy

- [ ] Mục tiêu, phạm vi và tiêu chí chấp nhận được thống nhất.
- [ ] Có test plan, lịch, owner và người quyết định.
- [ ] Build, commit, artifact và dependency được xác minh.
- [ ] Môi trường, runner, service và quyền truy cập sẵn sàng.
- [ ] Dữ liệu, seed, snapshot và cleanup được chuẩn bị.
- [ ] Discovery, filter, marker và cấu hình test đúng.
- [ ] Artifact path, log và cơ chế bảo vệ dữ liệu được kiểm tra.
- [ ] Ngoại lệ được duyệt và có scope, owner, expiry.

### Trong khi chạy

- [ ] Theo dõi queue, execution, total duration và trạng thái shard.
- [ ] Ghi test ID, run ID, commit, seed, worker và environment.
- [ ] Giữ log, report, trace và artifact kể cả khi thất bại.
- [ ] Phân loại failure thay vì retry vô hạn.
- [ ] Ghi rõ run bị dừng và test chưa thực thi.
- [ ] Tạm dừng khi môi trường hoặc dữ liệu có nguy cơ không an toàn.

### Sau khi chạy

- [ ] Đối chiếu planned/discovered/selected/executed và mọi trạng thái.
- [ ] Triage defect, xác định severity/priority và owner.
- [ ] Điều tra flaky candidate và giữ attempt gốc.
- [ ] Retest bản sửa và chạy regression theo impact analysis.
- [ ] Xác minh cleanup và trạng thái dữ liệu sau đợt chạy.
- [ ] Tổng hợp artifact, rủi ro, ngoại lệ và thời gian.
- [ ] Có quyết định cuối cùng, người phê duyệt và follow-up có hạn.

## Kết luận

Một đợt kiểm thử đáng tin cậy bắt đầu từ mục tiêu và tiêu chí rõ ràng, đi qua preflight, chuẩn bị môi trường/dữ liệu, khóa cấu hình, thực thi có giám sát, thu thập bằng chứng, triage và xác minh hồi quy, rồi kết thúc bằng báo cáo có thể truy vết. Mỗi thất bại phải được phân loại đúng; retry, quarantine hoặc ngoại lệ cần giới hạn và có owner. Báo cáo cuối phải nêu cả phần đã kiểm tra, phần chưa chạy, defect còn mở và rủi ro được chấp nhận. Khi các bước này được tổ chức nhất quán, nhóm có thể đưa ra quyết định phát hành dựa trên bằng chứng thay vì chỉ dựa vào trạng thái xanh của pipeline.
