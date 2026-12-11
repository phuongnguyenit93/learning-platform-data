# Liên kết defect với test, commit sửa lỗi và bằng chứng xác nhận

Một defect chỉ có thể được xem là xử lý hoàn tất khi nhóm trả lời được bốn câu hỏi: lỗi được phát hiện bởi test nào, thay đổi mã nguồn nào xử lý nguyên nhân, bản sửa đã có mặt trong build hoặc môi trường nào, và bằng chứng nào xác nhận lỗi đã được giải quyết. Nếu ticket chỉ chứa mô tả lỗi và trạng thái `Closed`, người đọc khó biết bản sửa nằm ở commit nào, test nào đã được chạy lại hoặc kết quả xác minh có thuộc đúng build hay không.

Liên kết defect với test, commit và bằng chứng tạo ra một chuỗi truy vết hai chiều từ phát hiện đến xác nhận. Chuỗi này hỗ trợ điều tra, review, kiểm toán thay đổi, đánh giá rủi ro phát hành và mở lại defect khi lỗi tái xuất hiện. Nó cũng giúp nhóm tìm các test liên quan khi một commit được thay đổi hoặc revert.

## 1. Mục tiêu của truy vết hai chiều

Truy vết không chỉ là dán URL ticket vào pull request. Mỗi liên kết cần thể hiện quan hệ cụ thể và có thể kiểm tra:

- Defect nào được phát hiện bởi test hoặc lần chạy nào?
- Test case nào tái hiện lỗi trước khi sửa?
- Pull request và commit nào thay đổi mã nguồn hoặc cấu hình?
- Commit đó được đưa vào build nào và triển khai đến môi trường nào?
- Test nào đã retest lỗi gốc và test nào đã chạy hồi quy?
- Artifact, report hoặc log nào chứng minh kết quả?
- Nếu lỗi quay lại, có thể lần ngược từ defect đến thay đổi và lần xác minh trước không?

Truy vết hai chiều nghĩa là có thể đi từ defect đến các test, commit, build và bằng chứng liên quan; đồng thời từ một test hoặc commit có thể tìm được defect, yêu cầu và lần xác minh chịu ảnh hưởng. Cần duy trì quan hệ ở cả hai phía, tránh tình trạng chỉ có link một chiều trong mô tả ticket.

## 2. Mô hình liên kết từ phát hiện đến xác nhận

Một chuỗi phổ biến có các thực thể sau:

```mermaid
flowchart LR
    T[Test case] --> R[Test run / attempt]
    R --> D[Defect]
    D --> P[Pull request]
    P --> C[Commit / change]
    C --> B[Build / artifact]
    B --> E[Deployment environment]
    E --> V[Retest and regression]
    V --> A[Verification evidence]
    A --> D
```

Quan hệ trong thực tế có thể là nhiều-nhiều. Một defect có thể được phát hiện bởi nhiều test; một pull request có thể sửa nhiều defect; một commit có thể được kiểm tra trong nhiều build; một build có thể được triển khai tới nhiều môi trường. Vì vậy, đừng lưu toàn bộ quan hệ trong một trường văn bản duy nhất. Hãy dùng ID ổn định, link hoặc record liên kết cho từng thực thể.

| Thực thể | Định danh nên lưu | Vai trò trong truy vết |
|---|---|---|
| Defect | Defect key/ID | Hồ sơ lỗi và quyết định xử lý |
| Test case | Test ID ổn định | Kịch bản có thể tái sử dụng để phát hiện hoặc xác minh lỗi |
| Test execution | Run ID, test execution ID, attempt | Một lần thực hiện cụ thể với cấu hình xác định |
| Pull request | PR/MR ID và URL | Thay đổi được review và thảo luận |
| Commit | Commit SHA đầy đủ | Nội dung mã nguồn bất biến được kiểm tra |
| Build | Build ID, artifact digest hoặc image digest | Gói phần mềm được tạo từ một nguồn mã cụ thể |
| Deployment | Deployment ID, môi trường, thời điểm | Nơi và thời điểm build được đưa vào sử dụng |
| Evidence | Artifact ID/URL, report, trace, screenshot | Bằng chứng retest và regression |

## 3. Gắn test case và test run với defect

Test case và test run là hai khái niệm khác nhau. Test case mô tả kịch bản có thể được chạy nhiều lần; test run là một lần thực thi trên một build, môi trường và cấu hình cụ thể. Một defect nên liên kết với cả test case và lần chạy đã phát hiện lỗi.

Thông tin test case nên có:

- `test_id` ổn định qua các lần đổi tên hiển thị hoặc di chuyển file nếu runner hỗ trợ.
- Tên test và mô tả hành vi được kiểm tra.
- Yêu cầu, acceptance criteria hoặc luồng nghiệp vụ liên quan.
- Component, API, browser hoặc nền tảng nằm trong phạm vi.
- Vai trò của test: phát hiện lỗi, retest defect hay regression.

Thông tin test run nên có:

- `run_id`, `test_execution_id` và attempt/retry.
- Commit SHA, build ID, branch và pipeline/job URL.
- Môi trường, browser/version, OS, locale, timezone và feature flag liên quan.
- Thời điểm chạy, worker, shard, seed và dữ liệu fixture.
- Trạng thái test, expected/actual và reason code.
- Link tới JUnit/JSON report, log, trace, screenshot hoặc video.

Khi mở defect từ một test failure, tạo liên kết đến test case và lần chạy cụ thể. Nếu lỗi chỉ xảy ra trong một attempt rồi retry pass, giữ cả attempt fail và attempt pass. Kết quả pass sau retry không thay thế bằng chứng thất bại ban đầu.

Ví dụ phần thông tin kiểm thử trong ticket:

```text
Defect: QA-1842
Test ID: profile.save.unicode-name
Test execution ID: run-4821/profile.save.unicode-name/attempt-0
Run ID: run-4821
Commit under test: 4b82d3... (full SHA in CI metadata)
Build: web-staging-2026.12.11.4
Environment: staging
Browser: Safari 18.x / iOS
Result: fail
Failure phase: assertion
Evidence: artifact://run-4821/test-results/profile-save/trace.zip
```

Các ID trong ví dụ chỉ minh họa. Dùng ID và URL thực do hệ thống quản lý ticket, runner và CI cấp; không tự tạo một chuỗi trông giống link thật nếu không có tài nguyên tương ứng.

## 4. Liên kết defect với pull request và commit sửa lỗi

Pull request mô tả thay đổi và quy trình review; commit SHA nhận diện nội dung mã nguồn cụ thể. Cả hai đều cần được lưu vì PR có thể chứa nhiều commit, bị squash hoặc được cập nhật sau review.

Khi tạo PR sửa lỗi:

1. Đưa defect ID vào tiêu đề, mô tả hoặc metadata theo quy ước của repository.
2. Mô tả nguyên nhân đã xác nhận và cách thay đổi xử lý nguyên nhân đó.
3. Liệt kê test mới hoặc test được cập nhật để tái hiện lỗi trước bản sửa.
4. Nêu phạm vi regression dự kiến và rủi ro còn lại.
5. Liên kết ticket với PR/MR và ngược lại.
6. Sau khi merge, ghi commit SHA thực tế đã vào nhánh đích.

Ví dụ nội dung PR:

```text
Defect: QA-1842

Nguyên nhân:
Chuẩn hóa tên Unicode làm mất dấu trong một nhánh cập nhật hồ sơ.

Thay đổi:
- Giữ nguyên chuỗi Unicode trong bước chuẩn hóa.
- Bổ sung unit test cho tên có dấu.
- Bổ sung integration test cho API cập nhật hồ sơ.

Xác minh:
- Test profile.save.unicode-name
- Regression validation và profile API
- CI run: <URL của pipeline>
```

Không coi PR đã được tạo hoặc merge là bằng chứng defect đã được sửa trong môi trường cần xác minh. PR có thể bị đóng mà không merge; commit có thể chưa được deploy; deployment có thể dùng một artifact khác. Chuỗi truy vết phải ghi rõ từng bước.

### Xử lý squash, rebase và cherry-pick

Commit SHA có thể thay đổi khi lịch sử được squash hoặc rebase. Hãy lưu SHA của commit thực sự nằm trong nhánh đích sau merge, không chỉ SHA tạm thời trên nhánh PR. Nếu bản sửa được backport hoặc cherry-pick sang nhánh release, lưu cả SHA gốc và SHA backport cùng quan hệ giữa chúng. Khi PR chứa nhiều defect, ghi rõ commit hoặc file thay đổi nào liên quan đến từng defect nếu có thể.

## 5. Nối commit với build và deployment

Commit chỉ chứng minh mã nguồn đã thay đổi. Để chứng minh bản sửa có mặt trong môi trường kiểm thử, cần liên kết commit với build và deployment cụ thể.

Metadata build nên gồm:

- Build ID hoặc pipeline run ID.
- Commit SHA đầy đủ và branch/tag nguồn.
- Artifact hoặc container image digest.
- Phiên bản dependency hoặc lockfile nếu cần tái lập.
- Thời điểm build và kết quả các bước CI.
- Link tới log build và artifact.

Metadata deployment nên gồm:

- Deployment ID.
- Build ID và artifact/image digest được triển khai.
- Môi trường đích, ví dụ test, staging hoặc production.
- Thời điểm bắt đầu/kết thúc và trạng thái triển khai.
- Cấu hình hoặc feature flag liên quan.
- Người hoặc automation khởi chạy deployment.

Đối chiếu artifact digest giúp tránh nhầm hai build cùng commit nhưng được tạo với cấu hình hoặc dependency khác nhau. Với hệ thống dùng image container, lưu image digest thay vì chỉ lưu tag có thể bị ghi đè. Nếu build được promote giữa các môi trường, giữ nguyên định danh artifact để chứng minh staging và production nhận cùng một gói đã kiểm tra.

## 6. Liên kết retest và regression evidence

Retest xác nhận lỗi gốc đã được sửa. Regression kiểm tra các chức năng liên quan không bị ảnh hưởng. Ticket cần phân biệt hai loại bằng chứng này.

### Bằng chứng retest

Tối thiểu ghi:

- Defect ID được xác minh.
- Test ID và test execution ID.
- Build/commit/artifact được kiểm tra.
- Môi trường và cấu hình thực thi.
- Kết quả, thời điểm, người hoặc job thực hiện.
- Expected/actual sau bản sửa.
- Link report và artifact liên quan.

### Bằng chứng regression

Ghi danh sách test liên quan đã chạy, trạng thái từng test và lý do nếu test không chạy. Phạm vi nên bao phủ component được sửa, luồng gọi đến component, API contract, browser/role có liên quan và các chức năng dễ chịu ảnh hưởng. Nếu có test `skipped`, `blocked` hoặc `aborted`, nêu rõ tác động của việc thiếu kết quả đó đến quyết định đóng defect.

Ví dụ bảng xác minh:

| Loại | Test ID | Build | Kết quả | Bằng chứng |
|---|---|---|---|---|
| Retest | `profile.save.unicode-name` | `web-stg-1842` | Pass | Report + trace |
| Regression | `profile.save.validation` | `web-stg-1842` | Pass | JUnit |
| Regression | `profile.search.unicode` | `web-stg-1842` | Pass | Report |
| Regression | `profile.edit.safari` | `web-stg-1842` | Blocked | Environment health check |

Ví dụ cho thấy một test regression bị blocked. Người xác nhận cần quyết định liệu thiếu kiểm tra Safari có chấp nhận được hay cần chờ môi trường sẵn sàng trước khi đóng defect. Không được bỏ dòng đó khỏi báo cáo chỉ để tạo cảm giác toàn bộ regression đã pass.

## 7. Lưu bằng chứng theo cách có thể truy cập lại

Artifact phải được lưu ở nơi có quyền truy cập và thời hạn lưu phù hợp. Một URL tạm thời hoặc đường dẫn trên máy worker đã bị xóa không phải bằng chứng có thể truy vết lâu dài.

Các loại bằng chứng thường dùng:

- Test report JUnit/XML, JSON hoặc HTML.
- Log runner và log service liên quan.
- Trace trình duyệt, screenshot và video.
- Request/response metadata, request ID, correlation ID và trace ID.
- Build manifest, commit SHA và artifact digest.
- Deployment record và health check.
- Kết quả retest/regression có timestamp.

Mỗi artifact nên gắn với `run_id`, `test_execution_id` hoặc defect ID để tìm lại. Dùng tên ổn định, không ghi đè artifact của lần chạy trước và giữ lại bằng chứng thất bại ban đầu khi retry thành công. Với pipeline nhiều browser hoặc shard, tên artifact cần bao gồm job/browser/shard để tránh trùng lặp.

Thiết lập retention theo chính sách tổ chức và vòng đời defect. Ticket đang mở hoặc lỗi nghiêm trọng có thể cần giữ artifact lâu hơn lần chạy pull request thông thường. Nếu artifact sắp hết hạn, hãy lưu bản tham chiếu lâu dài hoặc ghi rõ hạn lưu để người xử lý kịp tải bằng chứng. Không lưu tràn lan mọi video và HAR vô thời hạn.

## 8. Mô hình record liên kết

Có thể lưu quan hệ truy vết trong ticket, hệ thống quản lý test hoặc metadata JSON. Ví dụ record tổng hợp:

```json
{
  "defect_id": "QA-1842",
  "test_links": [
    {
      "test_id": "profile.save.unicode-name",
      "test_execution_id": "run-4821/profile-save/attempt-0",
      "run_id": "run-4821",
      "role": "found-by",
      "status": "fail"
    },
    {
      "test_id": "profile.save.unicode-name",
      "test_execution_id": "run-4910/profile-save/attempt-0",
      "run_id": "run-4910",
      "role": "retest",
      "status": "pass"
    }
  ],
  "pull_requests": [
    {
      "id": "PR-731",
      "url": "<pull-request-url>",
      "merged_commit": "<full-commit-sha>"
    }
  ],
  "builds": [
    {
      "build_id": "web-stg-1842",
      "commit_sha": "<full-commit-sha>",
      "artifact_digest": "sha256:<digest>"
    }
  ],
  "deployments": [
    {
      "deployment_id": "deploy-stg-918",
      "environment": "staging",
      "build_id": "web-stg-1842"
    }
  ],
  "verification": {
    "status": "verified",
    "retest_evidence": ["<artifact-url>"],
    "regression_run_id": "run-4910"
  }
}
```

Đây là cấu trúc minh họa, không phải schema bắt buộc của một công cụ cụ thể. Các giá trị placeholder phải được thay bằng ID/URL thật do hệ thống tạo. Trong triển khai thực tế, có thể tách test run, PR, build và deployment thành các record riêng rồi liên kết bằng ID. Tránh sao chép metadata thủ công ở nhiều nơi nếu có thể tự động đồng bộ từ CI và hệ thống quản lý mã nguồn.

## 9. Quy trình thực hiện từ defect đến đóng

Một quy trình có thể áp dụng trong nhóm:

1. **Phát hiện:** test runner ghi test ID, run ID, attempt, commit, build, môi trường và artifact.
2. **Tạo defect:** ticket lưu bước tái hiện, expected/actual, severity/priority và link đến test execution thất bại.
3. **Triage:** xác nhận defect sản phẩm, component, owner và phạm vi ảnh hưởng.
4. **Sửa:** PR tham chiếu defect ID, mô tả nguyên nhân và test hồi quy được thêm hoặc cập nhật.
5. **Review/merge:** lưu PR ID và commit SHA thực tế sau merge hoặc cherry-pick.
6. **Build:** liên kết commit với build ID và artifact digest.
7. **Deploy:** ghi deployment ID, môi trường và build được triển khai.
8. **Retest:** chạy test đã phát hiện lỗi trên build mới, lưu kết quả và artifact.
9. **Regression:** chạy các test liên quan, lưu danh sách và trạng thái từng test.
10. **Xác nhận:** QA kiểm tra chuỗi liên kết và bằng chứng, chuyển defect sang Verified/Closed theo quy trình.

Nếu retest fail, defect quay lại trạng thái xử lý và liên kết với attempt mới. Nếu bản sửa được backport sang nhánh khác, tạo liên kết đến commit/build/deployment tương ứng cho từng nhánh. Không dùng bằng chứng từ staging để khẳng định production đã nhận cùng bản sửa nếu chưa đối chiếu build hoặc digest.

## 10. Tự động hóa liên kết trong CI/CD

Nhập thủ công mọi ID dễ dẫn đến thiếu hoặc sai liên kết. Có thể tự động hóa một phần:

- Lấy commit SHA, branch, PR number, pipeline ID và job ID từ biến môi trường CI.
- Đưa defect ID vào PR title/body hoặc commit metadata theo quy ước repository.
- Test reporter đính kèm `run_id`, `test_id`, `test_execution_id` và attempt vào JSON/JUnit hoặc metadata phụ.
- Pipeline xuất build manifest chứa commit SHA, artifact digest và build ID.
- Deployment job ghi build ID, digest, môi trường và deployment ID.
- Bước retest upload report và liên kết artifact vào defect hoặc hệ thống test management qua API được cấp quyền.
- Kiểm tra tự động trước khi đóng: có PR/commit, build đã triển khai và evidence retest/regression cần thiết.

Không để pipeline tự đóng defect chỉ vì job retest xanh nếu chưa kiểm tra đúng build, đúng môi trường và phạm vi regression. Automation có thể đề xuất trạng thái `Ready for Verification`; người có thẩm quyền xác nhận đóng khi đủ bằng chứng.

Nếu commit message dùng cú pháp tự động đóng ticket, hãy hiểu quy tắc của hệ thống quản lý mã nguồn và ticket. Một commit được merge vào nhánh mặc định không nhất thiết đồng nghĩa bản sửa đã được deploy hoặc xác minh. Có thể dùng liên kết PR mà không tự động đóng defect cho đến khi QA hoàn tất retest.

## 11. Bảo đảm chất lượng và tính toàn vẹn của liên kết

Liên kết sai hoặc lỗi thời có thể nguy hiểm hơn thiếu liên kết vì tạo cảm giác đã có bằng chứng. Định kỳ kiểm tra:

- Defect ID trong PR có tồn tại và đúng lỗi được xử lý không?
- Commit SHA có nằm trong build được đưa đi retest không?
- Artifact digest của deployment có khớp build đã kiểm tra không?
- Test execution có thuộc đúng run và đúng commit không?
- Report có đầy đủ trạng thái, timestamp và artifact không?
- URL artifact còn truy cập được và quyền đọc có phù hợp không?
- Defect đã đóng có retest pass và regression đủ phạm vi không?
- Nếu có retry, attempt fail ban đầu còn được lưu không?

Khi ticket bị chuyển, đổi project hoặc hệ thống lưu artifact thay đổi, cần cập nhật liên kết hoặc giữ redirect/reference. Tránh dùng đường dẫn cục bộ trên máy cá nhân. Ưu tiên ID ổn định và URL của hệ thống quản lý tập trung.

## 12. Bảo mật và quyền truy cập bằng chứng

Log, trace, screenshot, HAR và dữ liệu test có thể chứa token, cookie, email, thông tin cá nhân hoặc URL nội bộ. Khi liên kết artifact vào defect:

- Làm sạch secret và dữ liệu cá nhân trước khi upload.
- Không đưa token hoặc thông tin xác thực vào URL, tên artifact hay mô tả PR.
- Giới hạn quyền truy cập ticket và artifact theo vai trò.
- Dùng dữ liệu giả lập khi có thể và ghi rõ dữ liệu đã làm sạch.
- Đặt retention phù hợp, đặc biệt với artifact chứa thông tin nhạy cảm.
- Kiểm tra quyền truy cập của người xác minh để tránh link tồn tại nhưng không mở được.

Không đính kèm database dump hoặc toàn bộ request payload nếu chỉ cần một vài trường để tái hiện. Bằng chứng nên đủ để xác minh nhưng phải giới hạn dữ liệu được chia sẻ.

## 13. Chỉ số đánh giá khả năng truy vết

Có thể theo dõi chất lượng liên kết bằng các chỉ số:

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Defect-to-test coverage | Tỷ lệ defect có test ID và test execution phát hiện | Khả năng truy ngược về lần phát hiện |
| Defect-to-change coverage | Tỷ lệ defect đã sửa có PR/commit liên kết | Khả năng truy vết thay đổi mã nguồn |
| Fix-to-build coverage | Tỷ lệ commit sửa lỗi được liên kết với build và artifact | Khả năng xác định gói phần mềm chứa bản sửa |
| Verification evidence coverage | Tỷ lệ defect đóng có retest và regression evidence | Mức đầy đủ của bằng chứng xác nhận |
| Broken-link rate | Tỷ lệ link artifact/PR/build không truy cập được | Độ bền của hệ thống lưu trữ và liên kết |
| Reopen after close | Tỷ lệ defect mở lại sau khi đóng | Chất lượng sửa và xác minh |

Định nghĩa mẫu số rõ ràng. Ví dụ, defect chưa có bản sửa không nên bị tính là thiếu commit fix; defect bị rejected hoặc duplicate có thể được loại khỏi mẫu số của chỉ số fix-to-build nhưng vẫn cần lý do. Theo dõi xu hướng theo thời gian và theo nhóm, không dùng một chỉ số duy nhất để đánh giá chất lượng cá nhân.

## 14. Checklist trước khi đóng defect

- [ ] Defect liên kết với test case đã phát hiện lỗi.
- [ ] Có test execution/run ID và attempt của lần thất bại ban đầu.
- [ ] Ticket lưu môi trường, build, commit và bằng chứng phát hiện.
- [ ] PR tham chiếu đúng defect ID và mô tả nguyên nhân cùng cách sửa.
- [ ] Commit SHA sau merge được lưu; backport có liên kết riêng nếu có.
- [ ] Build ID và artifact/image digest xác định đúng gói chứa bản sửa.
- [ ] Deployment record chỉ rõ môi trường đã nhận build.
- [ ] Retest chạy trên đúng build và lưu expected/actual cùng report.
- [ ] Regression ghi danh sách test, trạng thái và lý do test chưa chạy.
- [ ] Artifact còn truy cập được, đúng quyền và chưa hết hạn lưu.
- [ ] Bằng chứng đã được làm sạch secret và dữ liệu cá nhân.
- [ ] Người có thẩm quyền đã xem xét chuỗi liên kết trước khi đóng.

Liên kết defect với test, commit sửa lỗi và bằng chứng xác nhận biến việc xử lý lỗi thành một chuỗi có thể kiểm chứng. Khi mỗi thực thể có ID ổn định, build và deployment được đối chiếu, retest/regression lưu artifact và quan hệ được duy trì hai chiều, nhóm có thể biết lỗi được phát hiện ở đâu, sửa trong thay đổi nào và được xác nhận bằng bằng chứng nào.
