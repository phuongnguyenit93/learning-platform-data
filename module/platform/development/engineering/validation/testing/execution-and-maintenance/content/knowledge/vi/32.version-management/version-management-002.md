# Liên kết yêu cầu, test case, automation và kết quả theo phiên bản

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, một kết quả kiểm thử chỉ có ý nghĩa khi nhóm biết chính xác phiên bản nào đã được kiểm tra, yêu cầu nào cần được xác minh, test case nào đại diện cho yêu cầu đó, automation nào đã thực thi test và bằng chứng nào được tạo ra. Nếu các liên kết này chỉ dựa trên tên file, branch hoặc một báo cáo tổng hợp, nhóm khó chứng minh một bản phát hành đáp ứng yêu cầu nào, khó xác định tác động khi yêu cầu thay đổi và dễ mất lịch sử khi test được sửa.

Quản lý truy vết theo phiên bản (versioned traceability) là việc duy trì các quan hệ có định danh và lịch sử giữa **requirement**, **test case**, **automation**, **test execution/result** và **release/build**. Mỗi quan hệ cần có phạm vi phiên bản rõ ràng để trả lời được: ở bản phát hành này, revision yêu cầu nào được áp dụng, test case revision nào xác minh nó, script automation nào chạy và kết quả nào là bằng chứng.

## 1. Vì sao cần liên kết theo phiên bản?

Các đối tượng kiểm thử thay đổi theo thời gian. Một yêu cầu có thể được làm rõ hoặc điều chỉnh; test case có thể được bổ sung bước hoặc thay đổi expected result; automation có thể được refactor; sản phẩm có thể phát hành nhiều build từ cùng một release version. Nếu chỉ lưu liên kết hiện tại, lịch sử của các lần phát hành trước sẽ bị thay thế và báo cáo cũ có thể không còn giải thích được.

Ví dụ, requirement `REQ-PAY-014` ban đầu quy định hệ thống chỉ ghi nhận một giao dịch khi nhận webhook thanh toán. Ở revision 2, yêu cầu bổ sung xử lý webhook đến trễ. Test case `TC-PAY-031` được cập nhật để bao gồm sự kiện trùng và sai thứ tự. Automation `AT-PAY-031` cũng thay đổi fixture và assertion. Nếu báo cáo của release 3.7 chỉ trỏ tới tên test hiện tại, người xem có thể nhầm rằng phiên bản cũ đã được xác minh bằng test mới.

Truy vết theo phiên bản giúp:

- Chứng minh phạm vi yêu cầu được xác minh cho từng release/build.
- Phát hiện requirement mới hoặc thay đổi chưa có test tương ứng.
- Xác định test case đã cũ so với revision yêu cầu đang áp dụng.
- Biết automation nào thực sự thực thi test case và dùng phiên bản script nào.
- Truy ngược từ kết quả fail tới requirement, test, commit và artifact liên quan.
- So sánh chất lượng giữa các release mà không ghi đè kết quả lịch sử.
- Hỗ trợ đánh giá tác động, regression, audit và quyết định phát hành.

## 2. Phân biệt các loại phiên bản

Không nên dùng một trường `version` cho tất cả đối tượng. Mỗi lớp có vòng đời riêng và cần định danh tương ứng.

| Loại phiên bản | Mô tả | Định danh nên lưu |
|---|---|---|
| Product/release version | Phiên bản sản phẩm được công bố hoặc dự kiến phát hành | `3.8.0`, release train hoặc release ID |
| Build/artifact version | Một bản build cụ thể được tạo từ mã nguồn và build inputs | Build ID, commit SHA, image digest, artifact checksum |
| Requirement revision | Phiên bản nội dung yêu cầu đã được review/đóng baseline | Requirement ID + revision hoặc immutable revision ID |
| Test case revision | Nội dung test case tại thời điểm xác minh | Test case ID + revision |
| Automation revision | Script, test code, fixture và cấu hình automation được dùng | Commit SHA hoặc automation package version |
| Test suite version | Tập test và manifest dùng trong một đợt chạy | Suite ID + manifest revision |
| Environment version | Tổ hợp OS, runtime, browser, database và dịch vụ phụ trợ | Environment ID + image/service digests |
| Test run/execution ID | Một lần thực thi cụ thể | Run ID, job ID, attempt ID |

Release version và build version không đồng nghĩa. Một release `3.8.0` có thể có nhiều build trong quá trình sửa lỗi trước khi phát hành. Ngược lại, nhiều service trong hệ thống phân tán có thể được triển khai với artifact version khác nhau trong cùng một release train. Báo cáo cần xác định đúng artifact thực tế được kiểm tra.

Nếu sản phẩm dùng Semantic Versioning, quy tắc MAJOR/MINOR/PATCH giúp diễn giải mức thay đổi API hoặc hành vi theo chính sách của dự án. Không mặc định mọi hệ thống đều dùng SemVer; hãy dùng release ID hoặc version scheme chính thức và lưu commit/artifact bất biến để phân biệt các bản build.

## 3. Mô hình truy vết từ yêu cầu đến kết quả

Chuỗi truy vết cơ bản gồm các đối tượng và quan hệ sau:

1. **Requirement:** yêu cầu hoặc tiêu chí chấp nhận cần xác minh.
2. **Test case:** tình huống, điều kiện, bước thực hiện và kết quả mong đợi dùng để kiểm tra requirement.
3. **Automation:** mã và cấu hình tự động thực thi một test case hoặc một phần của test case.
4. **Test execution:** lần chạy test trên một build và môi trường cụ thể.
5. **Test result/evidence:** trạng thái, log, report, screenshot, trace và artifact được tạo ra.
6. **Release/build baseline:** tập requirement, test, automation, cấu hình và artifact áp dụng cho phiên bản.

```mermaid
flowchart LR
    R[Requirement ID + revision] -->|verified by| T[Test case ID + revision]
    T -->|automated by| A[Automation ID + revision]
    T -->|executed as| X[Test execution]
    A --> X
    B[Release/build baseline] --> X
    E[Environment manifest] --> X
    X --> O[Test result + evidence]
    O -->|traces to| R
```

Quan hệ thường là nhiều-nhiều:

- Một requirement có thể được xác minh bởi nhiều test case ở các tầng khác nhau.
- Một test case có thể góp phần xác minh nhiều requirement nếu nội dung thật sự bao phủ từng yêu cầu.
- Một test case có thể có nhiều automation implementation, ví dụ chạy trên browser khác nhau hoặc có cả automated và manual execution.
- Một automation có thể thực thi một nhóm test case.
- Một test case có thể được chạy nhiều lần trên nhiều build, môi trường, shard và attempt.

Không nên ép quan hệ thành một cột đơn `requirement_id` trong file test nếu điều đó không thể hiện được mapping nhiều-nhiều hoặc lịch sử thay đổi. Có thể lưu mapping trong test management tool, metadata có phiên bản hoặc kho dữ liệu truy vết chuyên dụng.

## 4. Chuẩn hóa định danh

Định danh ổn định là nền tảng để nối dữ liệu từ nhiều công cụ. Tên hiển thị có thể đổi; ID cần được giữ hoặc có mapping thay thế.

Ví dụ quy ước:

| Đối tượng | Ví dụ ID | Quy tắc |
|---|---|---|
| Requirement | `REQ-PAY-014` | Không tái sử dụng ID cho yêu cầu khác |
| Requirement revision | `REQ-PAY-014@rev3` | Bất biến sau khi baseline |
| Test case | `TC-PAY-031` | Ổn định dù test được di chuyển file |
| Test case revision | `TC-PAY-031@rev5` | Chỉ đổi khi nội dung có thay đổi được quản lý |
| Automation | `AT-PAY-031` | Định danh implementation tự động |
| Automation revision | commit `a1b2c3d` hoặc package digest | Chỉ rõ mã automation thực tế đã chạy |
| Release | `REL-3.8.0` | ID release theo quy ước sản phẩm |
| Build | `build-8421` | Một artifact cụ thể, không chỉ tên branch |
| Test run | `RUN-2026-12-11-042` | Định danh duy nhất cho đợt thực thi |

Tránh dùng tên test hoặc đường dẫn file làm ID chính vì chúng có thể thay đổi khi refactor. Nếu hệ thống bên ngoài cấp ID riêng, lưu ID đó cùng ID nội bộ và nguồn phát hành ID. Không tạo lại ID cho một đối tượng chỉ vì chuyển công cụ quản lý.

## 5. Xây dựng baseline yêu cầu cho từng phiên bản

Trước khi lập kế hoạch test, xác định requirement revision áp dụng cho release. Một release baseline cần nêu:

- Requirement ID và revision được đưa vào phạm vi.
- Trạng thái phê duyệt của từng requirement.
- Release version và phạm vi module/service.
- Những thay đổi được chấp nhận sau khi baseline được tạo.
- Các requirement bị loại khỏi release và lý do.
- Người phê duyệt hoặc nguồn quản lý yêu cầu.

Không dùng nội dung requirement hiện tại để diễn giải kết quả của release cũ nếu revision đã thay đổi. Khi yêu cầu thay đổi giữa hai release, tạo revision mới và đánh giá lại mapping/test cần cập nhật.

Ví dụ:

| Requirement | Revision trong 3.7.0 | Revision trong 3.8.0 | Thay đổi |
|---|---:|---:|---|
| `REQ-PAY-014` | 2 | 3 | Bổ sung xử lý webhook đến trễ |
| `REQ-PAY-021` | 1 | 1 | Không đổi |
| `REQ-PAY-026` | — | 1 | Yêu cầu mới cho đối soát |

Trong ví dụ, `REQ-PAY-026` không thuộc phạm vi release 3.7.0. Không được tính nó là thiếu test của release cũ nếu nó chưa tồn tại trong baseline; ngược lại, release 3.8.0 cần có mapping và kết quả phù hợp trước khi phát hành.

## 6. Liên kết requirement với test case

Mỗi mapping cần chỉ rõ test case xác minh yêu cầu nào và mức độ bao phủ ra sao. Không chỉ liên kết dựa trên tên gần giống.

Các loại quan hệ có thể dùng:

- `VERIFIES`: test trực tiếp xác minh requirement hoặc acceptance criterion.
- `PARTIALLY_VERIFIES`: test bao phủ một phần yêu cầu; cần mô tả phần còn thiếu.
- `SUPPORTS`: test hỗ trợ xác minh nhưng không phải bằng chứng duy nhất.
- `REGRESSION_FOR`: test được tạo để ngăn một defect lịch sử liên quan đến requirement.
- `NEGATIVE_COVERAGE`: test xác minh hành vi bị cấm, chẳng hạn user không có quyền không thể truy cập tài nguyên.

Với mỗi mapping, ghi thêm:

- Requirement ID và revision.
- Test case ID và revision.
- Quan hệ và phạm vi được bao phủ.
- Điều kiện áp dụng: module, môi trường, cấu hình hoặc persona.
- Trạng thái mapping: active, proposed, deprecated hoặc superseded.
- Người review và thời điểm hiệu lực.

Nếu một requirement có nhiều acceptance criteria, nên tách mapping ở mức criterion khi cần chứng minh từng tiêu chí. Một test tổng hợp có thể bao phủ nhiều tiêu chí, nhưng phải có bước/assertion đủ rõ để chỉ ra tiêu chí nào được xác minh.

## 7. Quản lý test case theo revision

Test case mô tả mục tiêu, tiền điều kiện, dữ liệu, bước thực hiện và expected result. Khi các phần này thay đổi, cần biết revision nào được dùng cho từng release.

Một test case nên có tối thiểu:

- ID và tên ổn định.
- Requirement/criterion được xác minh.
- Mục đích và rủi ro được bảo vệ.
- Preconditions, dữ liệu và trạng thái ban đầu.
- Steps hoặc hành động cần thực hiện.
- Expected result và side effect cần kiểm tra.
- Test level, môi trường và dependency.
- Owner, reviewer và revision.
- Trạng thái lifecycle: draft, active, deprecated hoặc retired.

Khi sửa test case, ghi lý do thay đổi và tác động tới mapping. Nếu expected result thay đổi do requirement revision mới, không âm thầm cập nhật test cũ; tạo revision mới và liên kết với requirement revision tương ứng. Nếu chỉ sửa lỗi chính tả hoặc metadata không ảnh hưởng hành vi, chính sách có thể cho phép cập nhật metadata mà không tạo revision nội dung mới, nhưng cần giữ lịch sử audit.

Không tái sử dụng test case ID cho một mục đích khác. Nếu test bị chia thành hai trường hợp, tạo ID mới cho các test mới và ghi quan hệ `split_from`; nếu hợp nhất, ghi `merged_from` để giữ lịch sử truy vết.

## 8. Liên kết test case với automation

Automation là implementation thực thi test case. Mapping cần cho biết automation có bao phủ toàn bộ test case hay chỉ một phần, chạy trên nền tảng nào và được duy trì ở đâu.

Một mapping automation nên có:

- Test case ID và revision mục tiêu.
- Automation ID và revision/commit.
- Framework, runner và entry point.
- Môi trường, browser, runtime hoặc service cần thiết.
- Phạm vi assertion được tự động hóa.
- Phần còn manual nếu test case chưa được tự động hóa hoàn toàn.
- Owner của automation và trạng thái active/deprecated.

Không đánh dấu một test case là automated chỉ vì có một script liên quan. Script có thể chỉ kiểm tra setup hoặc một bước trung gian. Ghi tỷ lệ hoặc phạm vi tự động hóa theo criterion/step nếu cần, và chỉ tính là automated khi các kết quả quan trọng của test case được xác minh tự động.

Một test case có thể được thực thi thủ công ở phiên bản đầu, rồi được tự động hóa ở release sau. Lịch sử cần thể hiện thay đổi phương thức xác minh mà không làm mất kết quả manual cũ.

## 9. Liên kết kết quả với đúng phiên bản đã chạy

Kết quả test phải tham chiếu tới snapshot của các đầu vào thực tế. Một bản ghi kết quả tối thiểu nên liên kết:

- Release version và build/artifact ID.
- Commit SHA hoặc digest của source/artifact.
- Requirement ID/revision trong baseline.
- Test case ID/revision.
- Automation ID/revision nếu thực thi tự động.
- Test suite/manifest revision.
- Environment ID và phiên bản dịch vụ phụ trợ.
- Run ID, job ID, shard ID, attempt và timestamp.
- Status, duration, error/expected/actual và evidence references.

Không ghi đè kết quả lần đầu bằng retry hoặc kết quả của build mới. Mỗi execution/attempt là một bản ghi riêng. Kết quả tổng hợp cho release được tính từ các execution được chọn theo chính sách, nhưng report vẫn phải truy ngược được tới các lần thử gốc.

## 10. Phân biệt trạng thái test, kết quả execution và trạng thái requirement

Ba lớp trạng thái này trả lời các câu hỏi khác nhau:

| Lớp | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|
| Test case lifecycle | `DRAFT`, `ACTIVE`, `DEPRECATED`, `RETIRED` | Test case có được duy trì và sử dụng không? |
| Execution result | `PASSED`, `FAILED`, `BLOCKED`, `SKIPPED`, `NOT_RUN`, `INFRA_ERROR` | Một lần thực thi cụ thể có kết quả gì? |
| Requirement verification | `VERIFIED`, `FAILED`, `PARTIAL`, `NOT_VERIFIED`, `NOT_APPLICABLE` | Requirement trong baseline có được xác minh theo chính sách không? |

Một test case `ACTIVE` có thể fail trong một lần chạy. Một execution `PASSED` không tự động làm requirement `VERIFIED` nếu requirement có nhiều test bắt buộc và một test khác chưa chạy. Requirement `NOT_APPLICABLE` chỉ được dùng khi phạm vi và quyết định loại trừ đã được phê duyệt; không dùng nó để che test bị bỏ qua.

Nếu requirement được xác minh bởi nhiều test, cần có quy tắc tổng hợp: tất cả test bắt buộc phải pass, hoặc một tập test đại diện theo tiêu chí được định nghĩa. Quy tắc này cần nằm trong test plan/quality gate và được áp dụng nhất quán.

## 11. Mô hình dữ liệu truy vết tham khảo

Với hệ thống lớn, nên tách các thực thể và quan hệ thay vì lưu mọi thông tin trong một bảng hoặc file test.

| Thực thể | Khóa chính | Liên kết chính |
|---|---|---|
| `release_baseline` | `release_id` | Product version, scope, build/artifact manifest |
| `requirement_revision` | `requirement_revision_id` | Requirement ID, revision, approval state |
| `test_case_revision` | `test_case_revision_id` | Test case ID, revision, content snapshot |
| `requirement_test_link` | `link_id` | Requirement revision, test case revision, relation, scope |
| `automation_revision` | `automation_revision_id` | Automation ID, commit/package digest, framework |
| `test_automation_link` | `automation_link_id` | Test case revision, automation revision, coverage scope |
| `test_run` | `run_id` | Release/build, suite, environment, start/end time |
| `test_execution` | `execution_id` | Run, test case revision, automation revision, attempt, status |
| `evidence_artifact` | `artifact_id` | Execution, artifact type, immutable URI/checksum |

Các bảng mapping nên hỗ trợ nhiều-nhiều và có trạng thái hiệu lực. Ví dụ, một test case revision có thể được liên kết với hai requirement revision; một requirement revision có thể có nhiều test case. Khi mapping bị thay thế, đánh dấu superseded hoặc lưu `valid_to`, không xóa lịch sử.

### 11.1. Ví dụ bản ghi mapping

```yaml
requirement_test_links:
  - link_id: LINK-PAY-014-TC031-R3
    requirement:
      id: REQ-PAY-014
      revision: 3
    test_case:
      id: TC-PAY-031
      revision: 5
    relation: VERIFIES
    coverage_scope:
      criteria: [AC-1, AC-2, AC-3]
      environments: [linux-node22, windows-node22]
    status: ACTIVE
    approved_by: qa-payments-lead
    valid_from_release: 3.8.0

test_automation_links:
  - automation_link_id: AUTO-LINK-031-5
    test_case:
      id: TC-PAY-031
      revision: 5
    automation:
      id: AT-PAY-031
      revision: a1b2c3d
    coverage_scope: [AC-1, AC-2, AC-3]
    framework: playwright
    status: ACTIVE
```

Đây là cấu trúc minh họa. Tên trường, taxonomy và cơ chế revision cần thống nhất với hệ thống quản lý thực tế. `valid_from_release` giúp xác định mapping bắt đầu áp dụng từ release nào; với mapping có thời hạn, cần thêm mốc kết thúc hoặc trạng thái superseded.

## 12. Ví dụ kết quả gắn với build và revision cụ thể

```json
{
  "run_id": "RUN-2026-12-11-042",
  "release": {
    "version": "3.8.0-rc.2",
    "build_id": "build-8421",
    "commit_sha": "a1b2c3d",
    "artifact_digest": "sha256:example-digest"
  },
  "requirement": {
    "id": "REQ-PAY-014",
    "revision": 3
  },
  "test_case": {
    "id": "TC-PAY-031",
    "revision": 5
  },
  "automation": {
    "id": "AT-PAY-031",
    "revision": "a1b2c3d"
  },
  "environment": {
    "id": "linux-node22-postgres16",
    "image_digest": "sha256:env-example"
  },
  "execution": {
    "attempt": 1,
    "status": "PASSED",
    "duration_ms": 1840,
    "started_at": "2026-12-11T03:14:32Z"
  },
  "evidence": [
    "reports/RUN-2026-12-11-042/payments/junit.xml",
    "traces/trace-example"
  ]
}
```

Bản ghi này giúp xác định chính xác requirement revision 3 được xác minh bởi test case revision 5, automation revision gắn với commit và artifact build 8421. Giá trị digest trong ví dụ chỉ là placeholder; trong hệ thống thật phải lưu checksum/digest thực tế hoặc tham chiếu bất biến tới artifact.

## 13. Quản lý baseline cho một release

Một release baseline nên được tạo khi phạm vi phát hành được chốt. Nó tập hợp:

- Release version, build candidate và commit/artifact manifest.
- Requirement revision được phê duyệt.
- Test case revision và mapping áp dụng.
- Automation revision và test suite manifest.
- Môi trường, cấu hình và dữ liệu kiểm thử được yêu cầu.
- Quality gate, test bắt buộc, ngoại lệ và quyết định phê duyệt.

Baseline không nhất thiết đóng băng toàn bộ repository. Nó đóng băng các định danh và revision cần thiết để giải thích kết quả. Nếu có thay đổi sau baseline, tạo revision hoặc baseline mới, ghi lý do và đánh giá lại test bị ảnh hưởng.

Với release candidate, có thể tạo nhiều build. Mỗi build cần có run và kết quả riêng; báo cáo phát hành cuối cùng phải nêu build/artifact chính xác được phê duyệt. Không lấy kết quả pass của build trước để chứng minh build sau nếu code, dependency hoặc cấu hình đã thay đổi.

## 14. Quy trình liên kết từ requirement tới test và automation

Một quy trình thực hiện từ lúc nhận yêu cầu:

1. **Đăng ký requirement:** cấp ID ổn định, revision, owner, acceptance criteria và trạng thái phê duyệt.
2. **Phân tích khả năng kiểm thử:** xác định điều kiện, dữ liệu, kết quả quan sát và rủi ro.
3. **Tạo test case:** cấp ID, revision, steps, expected result, test level và môi trường.
4. **Tạo mapping:** liên kết từng criterion với test case có khả năng xác minh.
5. **Review coverage:** xác định criterion chưa có test hoặc chỉ được bao phủ một phần.
6. **Tự động hóa:** liên kết test case với automation ID/revision và ghi phạm vi được tự động hóa.
7. **Tích hợp CI:** cấu hình trigger, môi trường, shard, artifact và quality gate.
8. **Tạo release baseline:** đóng băng requirement/test/automation revisions áp dụng.
9. **Thực thi và lưu kết quả:** mỗi run gắn build, môi trường, revision và evidence.
10. **Tổng hợp verification status:** tính trạng thái requirement và release theo quy tắc đã phê duyệt.

```mermaid
flowchart TD
    A[Requirement được phê duyệt] --> B[Định danh và revision]
    B --> C[Viết test case và expected result]
    C --> D[Mapping requirement - test case]
    D --> E{Coverage đủ?}
    E -->|Chưa| F[Bổ sung test hoặc ghi nhận gap]
    F --> D
    E -->|Đủ| G[Liên kết automation và revision]
    G --> H[Tạo release baseline]
    H --> I[Chạy test trên build và môi trường]
    I --> J[Lưu result và evidence]
    J --> K[Tổng hợp requirement/release status]
    K --> L[Review quality gate và phê duyệt]
```

## 15. Quản lý thay đổi requirement và phân tích tác động

Khi requirement thay đổi, không chỉ cập nhật văn bản. Cần truy vấn các mapping để xác định:

- Test case nào đang xác minh revision cũ?
- Acceptance criterion nào đã thay đổi hoặc bị loại bỏ?
- Automation nào cần sửa do expected result hoặc dữ liệu thay đổi?
- Test nào cần thêm để bao phủ criterion mới?
- Release/build nào bị ảnh hưởng?
- Kết quả trước đây còn hợp lệ cho requirement revision mới hay không?

Kết quả cũ vẫn có giá trị đối với revision cũ trong baseline tương ứng. Không chuyển trạng thái kết quả lịch sử thành pass cho revision mới chỉ vì ID requirement không đổi.

Một bảng impact đơn giản:

| Thay đổi | Mapping cần review | Hành động |
|---|---|---|
| Thêm acceptance criterion | Requirement revision → test case | Bổ sung test hoặc mở rộng test hiện có |
| Thay expected behavior | Test case revision và automation | Cập nhật oracle, fixture và regression |
| Đổi API schema | Producer/consumer contract test | Chạy contract và kiểm tra tương thích |
| Thay data model/migration | Test case dữ liệu, repository và workflow | Chạy migration test và kiểm tra dữ liệu cũ |
| Đổi môi trường hỗ trợ | Test case và environment mapping | Bổ sung execution matrix |
| Loại bỏ requirement | Mapping, test và release baseline | Đánh dấu deprecated/retired sau phê duyệt |

## 16. Quản lý thay đổi test case và automation

Test case và automation có thể thay đổi độc lập. Ví dụ, test case không đổi nhưng script được refactor; hoặc test case thay đổi expected result và automation phải cập nhật theo.

Khi automation thay đổi, ghi:

- Commit/package revision và tool/framework version.
- Test case revision được thực thi.
- Fixture, test data và mock thay đổi.
- Môi trường và runner được hỗ trợ.
- Assertion hoặc bước kiểm tra nào thay đổi.
- Kết quả xác minh automation mới so với bản trước.

Nếu automation bị lỗi nhưng test case vẫn hợp lệ, không đánh dấu requirement là không còn cần kiểm thử. Có thể chuyển sang manual execution tạm thời nếu chính sách cho phép, ghi người thực hiện và bằng chứng. Nếu chỉ một phần test case được tự động hóa, report phải chỉ ra phần manual còn lại.

## 17. Tính coverage và verification status theo phiên bản

Không nên chỉ công bố một tỷ lệ “test coverage” không có mẫu số. Có thể theo dõi các chỉ số riêng:

**Requirement traceability coverage**:

\[
\frac{\text{Số requirement trong baseline có mapping tới test hợp lệ}}{\text{Tổng requirement áp dụng trong baseline}} \times 100\%
\]

Chỉ số này đo mức độ truy vết, không chứng minh test đã chạy hoặc pass.

**Requirement execution coverage**:

\[
\frac{\text{Số requirement có đủ execution theo kế hoạch}}{\text{Tổng requirement cần xác minh trong baseline}} \times 100\%
\]

Một requirement chỉ được tính đủ execution khi tất cả test/môi trường bắt buộc theo test plan đã có kết quả hợp lệ. Nếu policy yêu cầu một test đại diện, policy đó phải được định nghĩa trước.

**Requirement pass rate** có thể tính trên các requirement đã có kết luận cuối, theo quy tắc tổng hợp test của từng requirement. Cần báo riêng requirement fail, partial, blocked và not verified; không loại chúng khỏi báo cáo chỉ để tăng tỷ lệ.

**Automation coverage**:

\[
\frac{\text{Số test case đủ điều kiện được tự động hóa}}{\text{Tổng test case đủ điều kiện tự động hóa}} \times 100\%
\]

Định nghĩa “đủ điều kiện” phải rõ. Một test manual do yêu cầu phần cứng hoặc đánh giá con người có thể không thuộc mẫu số; test chỉ tự động hóa setup nhưng chưa kiểm tra kết quả không được tính là automated hoàn chỉnh.

Khi tính theo module, release hoặc môi trường, dùng số lượng gốc và mẫu số cụ thể. Không lấy trung bình đơn giản các tỷ lệ module có quy mô khác nhau nếu mục tiêu là tỷ lệ toàn hệ thống.

## 18. Tổng hợp kết quả theo ma trận phiên bản

Với hệ thống có nhiều module hoặc môi trường, dùng ma trận để xem phạm vi và kết quả. Ví dụ:

| Requirement | Test case | Release 3.7.0 / Linux | Release 3.8.0 / Linux | Release 3.8.0 / Windows |
|---|---|---|---|
| `REQ-PAY-014@2` | `TC-PAY-031@4` | Passed | Superseded by rev 3 | Superseded by rev 3 |
| `REQ-PAY-014@3` | `TC-PAY-031@5` | Not in baseline | Passed | Failed |
| `REQ-PAY-021@1` | `TC-PAY-044@2` | Passed | Passed | Passed |
| `REQ-PAY-026@1` | `TC-PAY-052@1` | Not in baseline | Passed | Not run |

Ma trận này minh họa rằng kết quả phải gắn với requirement/test revision và môi trường. `Superseded` không phải kết quả test fail; nó cho biết mapping/revision cũ không còn là mapping áp dụng cho release mới. `Not in baseline` khác với `Not run`: trường hợp đầu không thuộc phạm vi, trường hợp sau thuộc phạm vi nhưng chưa có execution.

Trong báo cáo thật, mỗi ô cần liên kết tới run ID và evidence. Nếu có nhiều attempt, hiển thị trạng thái tổng hợp theo policy nhưng vẫn cho phép mở lịch sử lần chạy.

## 19. Quality gate dựa trên truy vết

Quality gate nên kiểm tra tính đầy đủ và tính hợp lệ của chuỗi truy vết, không chỉ số test pass.

Một số điều kiện có thể áp dụng:

- Tất cả requirement bắt buộc trong release baseline có revision được phê duyệt.
- Mỗi requirement bắt buộc có mapping tới test case active và mapping chưa bị superseded.
- Mọi criterion trọng yếu có bằng chứng xác minh hoặc ngoại lệ được phê duyệt.
- Test case được thực thi tham chiếu đúng revision.
- Automation result tham chiếu đúng automation revision và build/artifact.
- Môi trường, shard và test bắt buộc có report hợp lệ.
- Không có requirement trọng yếu ở trạng thái failed, blocked hoặc not verified ngoài chính sách.
- Các test bị quarantine/skip được hiển thị riêng với owner, lý do và thời hạn.
- Evidence được lưu bất biến hoặc có checksum/URI truy xuất được.

Nếu một requirement có mapping nhưng test chưa chạy, traceability coverage có thể 100% trong khi execution coverage chưa đạt. Gate cần kiểm tra hai điều kiện riêng. Nếu test pass nhưng chạy trên build khác build được phát hành, kết quả đó không chứng minh artifact cuối đã được xác minh.

## 20. Tổ chức bằng chứng và khả năng audit

Bằng chứng nên được lưu với metadata đủ để tái dựng kết quả:

- Run ID, execution ID và attempt.
- Requirement/test/automation revisions.
- Release version, build ID, commit SHA và artifact digest.
- Environment manifest, runner, runtime và service versions.
- Timestamp, timezone, status, duration và error details.
- Report gốc, log, trace, screenshot/video và test data reference.
- Người thực hiện hoặc automation identity.
- Quyết định review, ngoại lệ và phê duyệt.

Giữ artifact gốc theo chính sách lưu trữ. Nếu report được chuyển đổi hoặc tổng hợp, ghi phiên bản bộ chuyển đổi và liên kết về nguồn. Không lưu secret, token hoặc dữ liệu cá nhân không cần thiết trong traceability record; dùng reference an toàn và quyền truy cập theo vai trò.

Một kết quả chỉ có thể được audit khi người xem tìm được dữ liệu nguồn và hiểu điều kiện thực thi. Một dòng “Passed” trong dashboard mà không có build, revision và evidence không đủ để chứng minh release.

## 21. Quản lý hệ thống phân tán và nhiều service version

Với kiến trúc nhiều service, release có thể là một deployment manifest gồm nhiều artifact version. Ví dụ, frontend `web-5.4.1`, order service `orders-3.8.0` và payment service `payments-2.6.3` cùng được kiểm tra trong một đợt tích hợp.

Trong trường hợp này, run cần lưu:

- Release/deployment manifest ID.
- Artifact digest của từng service.
- API/event schema version giữa các service.
- Test case và contract mapping cho producer/consumer.
- Environment và dependency versions.
- Kết quả test theo từng service pair hoặc workflow.

Không gắn kết quả chỉ với version của service đang được sửa. Một lỗi tích hợp có thể xuất phát từ tổ hợp version giữa producer và consumer. Ma trận compatibility cần thể hiện tổ hợp đã kiểm tra, tổ hợp được hỗ trợ và tổ hợp chưa được xác minh.

## 22. Báo cáo và dashboard truy vết

Một dashboard hữu ích nên hỗ trợ drill-down theo nhiều hướng:

1. **Theo release:** trạng thái requirement, test coverage, automation coverage, fail/blocked/not run và quality gate.
2. **Theo requirement:** revision, acceptance criteria, test case liên quan, kết quả và defect.
3. **Theo test case:** revision, automation mapping, lịch sử execution, môi trường và flaky/retry history.
4. **Theo automation:** commit/package revision, framework, runner, test case được thực thi và lỗi automation.
5. **Theo build/environment:** artifact, manifest, test matrix và kết quả từng lần chạy.
6. **Theo defect:** requirement bị ảnh hưởng, test hồi quy, build phát hiện và build xác minh bản sửa.

Nên hiển thị riêng các trạng thái `NOT_MAPPED`, `NOT_RUN`, `BLOCKED`, `FAILED`, `PARTIAL`, `PASSED`, `QUARANTINED` và `NOT_APPLICABLE`. Màu sắc có thể giúp phân biệt nhưng cần kèm nhãn chữ và định nghĩa.

## 23. Những sai lầm thường gặp

- Chỉ liên kết requirement với tên test mà không lưu revision.
- Dùng release version thay cho build ID hoặc commit SHA.
- Coi test case và automation là cùng một đối tượng.
- Ghi đè test result khi retry hoặc khi release mới chạy lại.
- Dùng requirement revision hiện tại để diễn giải release cũ.
- Tính test có mapping là test đã được thực thi.
- Tính một test case có script setup là đã tự động hóa hoàn toàn.
- Bỏ qua manual step còn lại trong test case.
- Không lưu environment manifest hoặc artifact digest.
- Gộp kết quả nhiều service version mà không giữ deployment manifest.
- Đếm `NOT_RUN`, `SKIPPED` hoặc `BLOCKED` như pass.
- Xóa mapping cũ khi test hoặc requirement bị thay thế.

## 24. Checklist quản lý truy vết theo phiên bản

- [ ] Release baseline xác định đúng requirement ID/revision và phạm vi áp dụng.
- [ ] Product version, build ID, commit và artifact digest được phân biệt.
- [ ] Requirement và test case có ID ổn định, revision bất biến sau baseline.
- [ ] Mỗi mapping nêu rõ quan hệ, criterion, scope và trạng thái hiệu lực.
- [ ] Test case mô tả precondition, dữ liệu, steps và expected result.
- [ ] Automation mapping chỉ rõ automation ID/revision và phần được tự động hóa.
- [ ] Manual step còn lại được thể hiện rõ nếu test chưa tự động hóa hoàn toàn.
- [ ] Mỗi execution tham chiếu đúng build, requirement/test revision và environment.
- [ ] Retry/attempt được lưu riêng; kết quả ban đầu không bị ghi đè.
- [ ] Requirement verification status được tổng hợp theo policy đã định.
- [ ] Traceability coverage, execution coverage và automation coverage được tính riêng.
- [ ] Quality gate kiểm tra mapping, execution và evidence đầy đủ.
- [ ] Mapping cũ được giữ lịch sử khi requirement/test thay đổi hoặc bị retire.
- [ ] Dashboard cho phép truy ngược từ release tới requirement, test, automation và artifact.
- [ ] Evidence được bảo vệ, có nguồn gốc và có thể truy xuất theo quyền.

Liên kết yêu cầu, test case, automation và kết quả theo phiên bản giúp nhóm chứng minh điều gì đã được kiểm tra trên đúng artifact phát hành. Khi mỗi đối tượng có định danh và revision riêng, mapping giữ lịch sử, execution gắn với build cùng môi trường và quality gate phân biệt mapping với kết quả thực thi, báo cáo kiểm thử sẽ có thể truy vết từ release về requirement và bằng chứng cụ thể mà không làm mất ngữ cảnh của các phiên bản trước.
