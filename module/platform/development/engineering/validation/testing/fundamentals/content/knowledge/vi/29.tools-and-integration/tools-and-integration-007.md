# Quản lý phiên bản mã kiểm thử cùng mã sản phẩm

> **Chương:** Công cụ và tích hợp  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao mã kiểm thử phải được quản lý phiên bản cùng mã sản phẩm?

Một nhóm phát triển dịch vụ đặt vé. Commit mới thay đổi quy tắc giữ ghế từ thời hạn 10 phút thành 5 phút, đồng thời đổi response API từ `holdExpiresAt` sang `expiresAt`. Mã sản phẩm đã được cập nhật, nhưng test suite vẫn dùng fixture cũ, assertion cũ và schema cũ. CI báo đỏ. Một thành viên tạm tắt test để mở merge; một thành viên khác chạy test trên branch riêng và thấy xanh. Nhóm không còn biết kết quả nào phản ánh đúng build chuẩn bị phát hành.

Một vấn đề khác xuất hiện sau release: artifact production được build từ commit A, còn test report được tạo từ commit B. Báo cáo ghi “all tests passed” nhưng không chứng minh artifact đã phát hành được kiểm tra. Nếu không thể liên kết test, source, dependency, fixture, migration và artifact, nhóm không thể tái dựng bằng chứng chất lượng.

**Quản lý phiên bản mã kiểm thử cùng mã sản phẩm (versioning test code alongside product code)** là việc lưu trữ, thay đổi, review, gắn nhãn và truy xuất mã kiểm thử bằng quy trình quản lý phiên bản có thể liên kết với mã sản phẩm. Mục tiêu là bảo đảm mỗi kết quả test có thể trả lời: test nào đã chạy, trên source/build nào, với dependency và dữ liệu nào, bằng cấu hình nào, và artifact nào được tạo ra.

Mã kiểm thử là một phần của hệ thống kỹ thuật:
- Nó mô tả hành vi mà nhóm mong đợi.
- Nó phụ thuộc vào API, schema, fixture, test runner và môi trường.
- Nó cần review, lịch sử thay đổi, owner và quy tắc tương thích.
- Nó có thể lỗi, flaky, lỗi thời hoặc tạo kết quả sai.
- Nó phải có khả năng chạy lại để điều tra và tái lập bằng chứng.

Quản lý phiên bản test code giúp giữ test và sản phẩm đồng bộ, nhưng không tự động bảo đảm test tốt. Chất lượng còn phụ thuộc oracle, dữ liệu, độ ổn định, phạm vi và cách diễn giải kết quả.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích vì sao test code, fixture, contract và cấu hình test cần được quản lý phiên bản.
- Chọn cách tổ chức test trong monorepo hoặc repository riêng.
- Thiết kế layout repository giúp truy xuất test ownership và test scope.
- Liên kết test result với branch, commit SHA, build và release artifact.
- Quản lý branch, pull request, review và thay đổi test cùng thay đổi sản phẩm.
- Quản lý fixture, contract, dependency và database migration theo version.
- Theo dõi lịch sử flaky test, quarantine và quyết định khôi phục test.
- Gắn release tag và lưu CI artifact provenance.
- Tái lập kết quả test ở local và CI bằng môi trường, lệnh và dữ liệu xác định.
- Phát hiện các trường hợp test report không chứng minh được artifact được phát hành.

## 2. Những gì cần được version control?

Không chỉ file test source cần được quản lý phiên bản. Một test suite có thể phụ thuộc vào nhiều loại artifact.

| Thành phần | Ví dụ | Vì sao cần version |
|---|---|---|
| Test source | Unit, API, integration, UI tests | Lịch sử logic, assertion và phạm vi test. |
| Test configuration | Runner config, timeout, tags, environment mapping | Tái lập cách test được thực thi. |
| Dependency manifest | package manifest, build file | Biết phiên bản thư viện và runner. |
| Lockfile | npm/pnpm/yarn lock, Gradle lock khi dùng | Cố định dependency resolution. |
| Fixture/factory | Dữ liệu đặt vé, account, state | Tạo lại precondition của test. |
| Contract/schema | OpenAPI, event schema, consumer contract | Đồng bộ producer và consumer. |
| Migration test | Schema migration, seed migration | Xác minh nâng cấp dữ liệu. |
| Test helper | API client, page object, assertion helper | Biết thay đổi dùng chung ảnh hưởng test nào. |
| CI definition | Pipeline workflow, build/test scripts | Biết lệnh và điều kiện tạo report. |
| Test documentation | Runbook, ownership, test strategy | Giải thích cách chạy và trách nhiệm. |
| Baseline/snapshot | Visual baseline, performance baseline | Theo dõi thay đổi có kiểm soát. |

Không đưa mọi dữ liệu sinh ra vào Git. Test report, screenshot, trace và log thường là CI artifacts có retention policy; fixture nhỏ, contract và baseline được review có thể nằm trong repository. Dữ liệu lớn hoặc nhạy cảm cần kho lưu trữ và quyền truy cập phù hợp.

### 2.1. Phân biệt source với generated artifact

Ví dụ:
- Source test: `booking-api.spec.ts`.
- Contract source: `booking-openapi.yaml`.
- Fixture source: `booking-fixtures.ts`.
- Generated test report: `junit.xml`.
- Generated coverage: `coverage/`.
- Screenshot/trace khi fail: CI artifact.

Source cần review và version control. Generated artifact cần được lưu theo build/run ID, checksum và retention; không nhất thiết commit vào repository.

## 3. Tổ chức repository: monorepo hay repository riêng?

Không có một cấu trúc duy nhất phù hợp mọi nhóm. Chọn cách tổ chức dựa trên ownership, tốc độ release, dependency, quyền truy cập và cách triển khai.

### 3.1. Monorepo

Mã sản phẩm và test cùng repository, có thể cùng commit hoặc cùng pull request.

Ưu điểm:
- Thay đổi API và test có thể review trong cùng PR.
- Commit SHA thể hiện đồng thời product/test source.
- Dễ chạy CI trên cùng checkout.
- Refactor contract có thể cập nhật consumer tests cùng lúc.
- Giảm nguy cơ test branch bị trôi khỏi product branch.

Giới hạn:
- Repository lớn có thể làm CI nặng.
- Team ownership cần được định nghĩa theo thư mục.
- Test suite có thể cần runner và dependency khác nhau.
- Release cadence khác nhau có thể gây phức tạp.

### 3.2. Repository test riêng

Test automation hoặc acceptance tests nằm ở repository riêng, gọi service hoặc ứng dụng đã deploy.

Ưu điểm:
- Test suite có thể có cadence và quyền truy cập riêng.
- Dễ quản lý test cross-service hoặc nhiều sản phẩm.
- Có thể kiểm tra nhiều release/version của một API.
- Tách biệt dependency của test runner khỏi product build.

Giới hạn:
- Cần pin product version hoặc environment build chính xác.
- Cần cơ chế tương thích contract.
- Commit test và commit sản phẩm không tự đồng bộ.
- Report phải lưu cả test repo SHA và product artifact digest.
- Dễ kiểm tra nhầm environment hoặc build nếu dùng endpoint mutable.

### 3.3. Hybrid

Một số test ở product repo:
- Unit, component, service, contract tests sát code.
- Migration tests.
- Smoke tests nội bộ.

Một số test ở test repo:
- Cross-service E2E.
- Consumer journey.
- Compatibility suite nhiều version.
- Performance/resilience suite độc lập.

Dù chọn cách nào, mỗi test run phải chỉ ra chính xác phiên bản của cả test source và product artifact.

## 4. Ví dụ repository layout

Một monorepo có thể tổ chức như sau:

~~~text
booking-platform/
├── services/
│   ├── booking-api/
│   │   ├── src/
│   │   ├── tests/
│   │   │   ├── unit/
│   │   │   ├── component/
│   │   │   └── integration/
│   │   └── migrations/
│   └── payment-adapter/
│       ├── src/
│       └── tests/
├── contracts/
│   ├── openapi/
│   ├── events/
│   └── consumer-pacts/
├── test-support/
│   ├── fixtures/
│   ├── factories/
│   ├── clients/
│   └── assertions/
├── e2e/
│   ├── api/
│   ├── ui/
│   └── journeys/
├── test-data/
│   ├── synthetic/
│   └── schemas/
├── scripts/
│   ├── test/
│   └── database/
├── .github/
│   └── workflows/
├── package.json
├── lockfile
└── README.md
~~~

Đây là ví dụ minh họa, không phải quy tắc bắt buộc. Một nhóm nhỏ có thể dùng cấu trúc đơn giản hơn. Điều quan trọng:
- Test liên quan gần component có owner rõ.
- Shared helper có contract và review.
- Contract source có version.
- Migration và migration tests được liên kết.
- E2E test chỉ rõ dependency và data setup.
- CI config có thể được review như code.

### 4.1. Tránh cấu trúc không rõ ownership

Một thư mục `tests/` khổng lồ chứa test của nhiều service có thể làm khó:
- Xác định người review.
- Tìm test liên quan tới thay đổi.
- Chạy đúng subset.
- Phân biệt fixture dùng chung và fixture riêng.
- Điều tra failure theo component.

Hãy tổ chức theo domain/component hoặc test layer với ownership được công bố.

## 5. Test ownership và trách nhiệm review

Mỗi test cần có owner chịu trách nhiệm về ý nghĩa và độ tin cậy. Owner không nhất thiết là người viết test ban đầu; đó là team hoặc vai trò chịu trách nhiệm duy trì.

### 5.1. Phân loại ownership

| Loại | Owner thường gặp | Trách nhiệm |
|---|---|---|
| Unit/component test | Team sở hữu component | Giữ test đúng khi refactor và đổi behavior. |
| API/contract test | Provider/consumer owners | Duy trì contract và compatibility. |
| Migration test | Database/schema owner | Xác minh nâng cấp và rollback strategy. |
| Shared fixture/helper | Test platform hoặc domain owner | Bảo đảm semantics dùng chung ổn định. |
| E2E journey | Product/domain team cùng QA | Giữ journey có giá trị nghiệp vụ. |
| CI pipeline | Build/platform engineering | Giữ pipeline, provenance và artifact retention. |
| Flaky/quarantined test | Owner test và triage owner | Điều tra, khắc phục và khôi phục. |

### 5.2. CODEOWNERS hoặc quy tắc review

Có thể dùng file ownership của nền tảng Git để yêu cầu review từ đúng nhóm khi file trong một vùng thay đổi. Dù công cụ khác nhau, mục tiêu là:
- Test quan trọng có reviewer phù hợp.
- Shared fixture không bị sửa tùy tiện.
- Contract thay đổi có provider/consumer review.
- Migration được schema owner xem xét.
- CI pipeline changes được build owner review.

Không dùng ownership như một cách né review. Người tạo PR vẫn cần mô tả tác động và test evidence.

### 5.3. Test không có owner là test có nguy cơ mục nát

Dấu hiệu:
- Failure lặp lại không ai nhận.
- Test bị skip nhiều tuần.
- Fixture không còn tương thích.
- Assertion bị xóa mà không có giải thích.
- Không ai biết test bảo vệ requirement nào.

Đặt owner, review date và quy tắc escalation cho test critical.

## 6. Branch, commit và product/test alignment

**Branch** là dòng phát triển cô lập. **Commit** là snapshot thay đổi có định danh duy nhất trong lịch sử Git. **Commit SHA** cho phép truy xuất chính xác source state đã được kiểm tra.

### 6.1. Khi test nằm cùng repository

Trong monorepo, test và product có thể cùng commit:

~~~text
Commit 8f31a2c
├── services/booking-api/src/hold.ts
├── services/booking-api/tests/hold.spec.ts
├── contracts/openapi/booking.yaml
└── test-support/fixtures/booking.ts
~~~

Một PR cập nhật logic giữ ghế và test tương ứng. CI checkout commit đó, chạy test và gắn report với SHA `8f31a2c`.

Ưu điểm là reviewer nhìn thấy code và test thay đổi cùng nhau. Tuy nhiên, cần bảo đảm CI không vô tình checkout branch head mới hơn hoặc dùng artifact cũ.

### 6.2. Khi test ở repository riêng

Một test run cần ghi tối thiểu:
- Test repository URL/identity.
- Test commit SHA.
- Product image/package digest hoặc build ID.
- Environment/deployment ID.
- API/contract version.
- Test configuration version.

Ví dụ:

~~~json
{
  "testRepository": "booking-e2e",
  "testCommit": "4ac9d18",
  "productImage": "registry.example/booking-api@sha256:abc123...",
  "deploymentId": "qa-2026-0412",
  "contractVersion": "booking-api-v3",
  "environment": "qa"
}
~~~

Các giá trị chỉ minh họa. Report cần lưu định danh thực tế do CI/build system cung cấp.

### 6.3. Không dùng tên branch làm bằng chứng duy nhất

Tên `main`, `release/3.4` hoặc `latest` có thể thay đổi. Muốn tái lập, phải lưu commit SHA và artifact digest. Branch name chỉ là ngữ cảnh thuận tiện.

## 7. Pull request: thay đổi test cùng thay đổi behavior

Khi product behavior thay đổi, test liên quan cần được xem xét trong cùng một change set hoặc một kế hoạch liên kết rõ ràng.

PR nên trả lời:
- Behavior nào thay đổi?
- Requirement/contract nào được cập nhật?
- Test nào được thêm/sửa/xóa?
- Vì sao test cũ không còn đúng?
- Fixture/schema/migration có đổi không?
- Có test compatibility cho consumer cũ không?
- CI nào đã chạy và trên commit nào?
- Có risk hoặc rollout note nào?

### 7.1. Review test diff

Reviewer cần kiểm tra:
- Assertion có kiểm tra expected result đúng?
- Test có thực sự fail trước fix khi defect tồn tại không, nếu có thể xác minh?
- Test có phụ thuộc thời gian hoặc thứ tự?
- Fixture có state isolation?
- Mock có che behavior cần kiểm tra thật?
- Test có chạy đúng layer?
- Cleanup có an toàn?
- Có xóa hoặc skip test quan trọng không?

### 7.2. Khi test cần thay đổi trước product

Có thể có PR test-first hoặc contract-first:
1. Cập nhật contract/acceptance test theo requirement đã thống nhất.
2. Test mới có thể fail trên implementation hiện tại.
3. Product change được phát triển để đáp ứng contract.
4. CI chạy lại trên cùng branch/commit lineage.
5. Merge khi các gate được đáp ứng.

Test-first không có nghĩa chấp nhận test đỏ vô thời hạn. PR cần trạng thái và kế hoạch rõ.

## 8. Release branch và cherry-pick

Release branch thường nhận các fix đã chọn từ mainline. Khi cherry-pick product fix mà quên test hoặc fixture liên quan, branch release có thể chứa code mới nhưng test cũ.

Quy tắc thực hành:
- Product fix và test fix nên được liên kết cùng change/PR.
- Nếu cherry-pick riêng, ghi rõ commit liên quan và lý do.
- Xác minh commit test tương thích với product commit trên release branch.
- Chạy lại test trên release candidate sau khi merge/cherry-pick.
- Không dùng report từ mainline để tuyên bố release branch đã được xác minh.

Ví dụ:
- Main commit M1 sửa lỗi expiry.
- Test commit M2 thêm boundary case.
- Release branch nhận M1 nhưng bỏ M2.
- Build release có thể chạy nhưng không có regression test bảo vệ lỗi expiry.

Cần kiểm tra nội dung test thực sự có trong release branch, không chỉ nhìn lịch sử PR ở main.

## 9. Dependency và test runner cũng phải được pin

Test code có thể thay đổi behavior do phiên bản thư viện:
- Assertion library.
- Browser automation.
- HTTP client.
- Database driver.
- Mock server.
- Test container.
- Compiler/transpiler.
- Runtime và browser binary.

### 9.1. Manifest và lockfile

Manifest khai báo dependency mong muốn; lockfile ghi phiên bản đã được giải quyết cụ thể. Cần commit lockfile khi hệ sinh thái yêu cầu để CI và local dùng dependency nhất quán.

Ví dụ:

~~~json
{
  "scripts": {
    "test:unit": "vitest run",
    "test:api": "playwright test --project=api",
    "test:e2e": "playwright test --project=chromium"
  },
  "devDependencies": {
    "@playwright/test": "1.52.0",
    "vitest": "3.1.0"
  }
}
~~~

Phiên bản chỉ minh họa. Không copy phiên bản này như khuyến nghị cho mọi dự án; dùng version đã được dự án kiểm tra và lock.

### 9.2. Tránh dependency drift

- Không dùng version range rộng cho runner critical mà không có policy.
- Không để CI tự cập nhật browser binary không kiểm soát.
- Review lockfile diff.
- Ghi runtime/toolchain version.
- Có lịch cập nhật dependency.
- Chạy suite phù hợp sau khi nâng version.
- Tách lỗi do test runner update khỏi product defect.

## 10. Fixture, factory và test data theo phiên bản

Fixture là dữ liệu hoặc trạng thái được chuẩn bị để test chạy. Factory tạo dữ liệu theo tham số. Fixture và factory cũng là code có behavior và có thể gây lỗi.

Ví dụ fixture booking:

~~~typescript
type BookingFixture = {
  showId: string;
  seatId: string;
  customerId: string;
  status: "AVAILABLE" | "HELD" | "CONFIRMED";
};

function availableSeatFixture(
  suffix: string
): BookingFixture {
  return {
    showId: "SHOW-" + suffix,
    seatId: "A12",
    customerId: "CUSTOMER-" + suffix,
    status: "AVAILABLE"
  };
}
~~~

Khi schema thay đổi, fixture cần cập nhật cùng thay đổi hoặc có adapter tương thích rõ. Không để test tiếp tục tạo record thiếu field bắt buộc nhưng được database tự điền default không còn đúng với requirement.

### 10.1. Fixture cần có owner và version context

Ghi:
- Schema/API version mà fixture nhắm tới.
- Data state và preconditions.
- Nguồn synthetic data.
- Cách seed và cleanup.
- TTL hoặc lifecycle.
- Consumer tests sử dụng fixture.
- Thay đổi breaking và migration.

### 10.2. Tránh fixture mutable dùng chung

Nếu nhiều test cùng sửa một record, kết quả phụ thuộc thứ tự và chạy song song. Ưu tiên:
- Fixture immutable hoặc factory tạo record riêng.
- Namespace theo test/run.
- Cleanup theo owner.
- Reset state giữa test.
- Transaction rollback hoặc ephemeral environment khi phù hợp.

## 11. Contract và schema compatibility

API contract, event schema và consumer expectations cần được quản lý phiên bản. Một thay đổi schema có thể ảnh hưởng producer, consumer, fixture và test.

### 11.1. Thay đổi thường tương thích và breaking

| Thay đổi | Rủi ro tương thích |
|---|---|
| Thêm optional response field | Thường tương thích nếu consumer bỏ qua field lạ. |
| Thêm required request field | Có thể breaking với client cũ. |
| Xóa/đổi tên field | Thường breaking. |
| Đổi field type | Có thể breaking. |
| Thay enum hoặc error semantics | Có thể breaking. |
| Đổi default hoặc state transition | Có thể breaking dù schema không đổi. |
| Đổi event ordering/meaning | Có thể phá consumer logic. |

“Additive” không luôn đồng nghĩa an toàn. Consumer có thể dùng strict schema hoặc exhaustive enum handling. Phải kiểm tra compatibility policy thực tế.

### 11.2. Consumer/provider tests

- Consumer contract mô tả field và behavior nó cần.
- Provider verification kiểm tra service đáp ứng contract.
- Contract artifact được version và gắn với build.
- Breaking change cần migration/versioning strategy.
- Test old consumer với new provider khi cần.
- Không sửa contract file để làm test pass nếu chưa có approval của owner.

### 11.3. Contract drift

Contract drift xảy ra khi tài liệu/schema và behavior thật không còn khớp. Ví dụ OpenAPI vẫn nói expiry là 10 phút nhưng service đổi thành 5 phút. Cần:
- Review contract diff.
- Chạy contract tests.
- Đồng bộ consumer.
- Cập nhật fixture và documentation.
- Ghi version áp dụng.

## 12. Database migration và compatibility của test

Database schema có vòng đời riêng. Migration có thể thêm cột, đổi kiểu, tạo constraint, backfill hoặc xóa field. Test code phải tương thích với schema ở từng giai đoạn rollout.

### 12.1. Migration cần được version control

Lưu:
- Migration source.
- Migration ordering/version.
- Schema baseline.
- Seed data version nếu có.
- Migration tests.
- Rollback/forward-fix strategy.
- Compatibility assumptions.

Không chỉnh sửa migration đã chạy trên môi trường chia sẻ nếu policy yêu cầu migration mới. Thay đổi lịch sử có thể làm các môi trường lệch nhau.

### 12.2. Expand-and-contract

Với thay đổi breaking, có thể dùng chiến lược nhiều bước:

1. **Expand:** thêm cột/field mới mà code cũ vẫn hoạt động.
2. Deploy code có thể đọc/ghi cả định dạng cũ và mới.
3. Backfill dữ liệu.
4. Chuyển consumer/producer sang field mới.
5. Xác minh không còn phụ thuộc field cũ.
6. **Contract:** xóa field cũ trong release sau khi an toàn.

Test cần bao phủ:
- Code cũ với schema expanded.
- Code mới với schema expanded.
- Backfill và dữ liệu cũ.
- Mixed-version deployment nếu có.
- Schema contract sau khi bỏ field cũ.

### 12.3. Migration test không chỉ kiểm tra script chạy xong

Kiểm tra:
- Schema sau migration.
- Data preservation.
- Constraint/index.
- Default/nullability.
- Backfill correctness.
- Transaction/locking và thời gian chạy.
- Application compatibility.
- Rollback hoặc forward recovery theo policy.

Không chạy migration destructive trên dữ liệu thật chỉ để thử. Dùng môi trường được kiểm soát và snapshot/backup phù hợp.

## 13. Flaky test history phải được lưu và quản lý

**Flaky test** là test có thể cho kết quả khác nhau khi chạy lại trong điều kiện được cho là tương đương, do timing, state, dependency hoặc test design không ổn định.

Lịch sử flaky giúp phân biệt:
- Product regression.
- Test defect.
- Environment issue.
- Infrastructure instability.
- Nondeterministic behavior cần điều tra.

### 13.1. Thông tin nên lưu

- Test ID/path.
- Commit SHA và product build.
- CI run ID.
- Kết quả lần chạy đầu.
- Kết quả retry.
- Browser/runner/environment.
- Error signature.
- Frequency/rate trong khoảng thời gian.
- Owner.
- Issue link.
- Quarantine date và lý do.
- Điều kiện khôi phục.

Không chỉ lưu kết quả cuối sau retry. Nếu lần đầu FAIL và retry PASS, lịch sử phải giữ cả hai.

### 13.2. Quarantine không phải xóa trách nhiệm

Có thể tạm quarantine test flaky để suite critical tiếp tục cung cấp tín hiệu đáng tin, nhưng cần:
- Owner rõ.
- Issue theo dõi.
- Risk assessment về behavior test bảo vệ.
- Deadline hoặc review date.
- Test thay thế nếu có.
- Điều kiện đưa lại vào gate.
- Không tính test quarantined là PASS.

Nếu test bảo vệ rủi ro cao, quarantine có thể tạo release gap cần escalation.

### 13.3. Không dùng retry để che flaky

Retry có thể giúp thu thập thêm bằng chứng hoặc giảm false alarm trong một policy có kiểm soát. Nhưng report cần hiển thị lần fail đầu, retry và kết quả cuối. Không tự động đổi trạng thái lần fail thành PASS mà không giữ lịch sử.

## 14. Release tag và phiên bản test đã được xác minh

Git tag thường dùng để đặt tên cho một commit phát hành. Release tag nên gắn với source state đã được kiểm tra và artifact đã được tạo từ state đó.

### 14.1. Tag cần trỏ tới commit cụ thể

Ví dụ:

~~~text
v3.4.0
  |
  v
Commit 8f31a2c
  ├── product source
  ├── test source
  ├── contracts
  ├── fixtures
  └── migrations
~~~

Nếu test code nằm repository riêng, release record cần tham chiếu cả:
- Product tag/commit.
- Test suite tag/commit.
- Contract version.
- Dependency lockfile.
- Artifact digest.
- CI run và evidence.

### 14.2. Tag bất biến theo policy

Sau khi release tag được công bố, không di chuyển tag sang commit khác. Nếu cần phát hành lại, tạo version/tag mới hoặc quy trình correction có audit. Tag có thể được ký nếu policy yêu cầu xác thực nguồn.

### 14.3. Release note cần liên kết test evidence

Release note hoặc release record nên chỉ ra:
- Build/tag.
- Commit SHA.
- Test suite version.
- Test result.
- Known issues.
- Migration version.
- Artifact digest.
- Approval/decision record.

Không dùng một tag `latest` hoặc branch head làm bằng chứng lịch sử.

## 15. CI artifact provenance: chứng minh artifact đến từ đâu

**Artifact provenance** là thông tin có thể kiểm chứng về nguồn và quy trình tạo ra một artifact: source commit, pipeline, builder, dependency, cấu hình và các bước build/test liên quan.

Với testing, provenance giúp trả lời:
- Artifact được build từ commit nào?
- Test code ở commit nào?
- Pipeline và runner image version nào?
- Dependency nào được resolve?
- Lệnh test nào đã chạy?
- Test report thuộc run nào?
- Artifact digest nào đã được kiểm tra?
- Artifact nào được deploy/phát hành?

### 15.1. Metadata tối thiểu cho một CI run

| Trường | Ví dụ |
|---|---|
| Run ID | ci-84521 |
| Product commit | 8f31a2c |
| Test commit | 8f31a2c hoặc 4ac9d18 |
| Branch/tag | release/3.4 |
| Builder/runner | ci-runner image digest |
| Toolchain | Runtime/compiler/test runner versions |
| Dependency | Lockfile digest |
| Test command | npm run test:api |
| Environment | qa-deployment-412 |
| Product artifact | image/package digest |
| Test result | JUnit/report artifact |
| Coverage | Report và metric scope |
| Timestamp | Start/end time |
| Approval | Gate/decision record |

### 15.2. Report phải gắn với đúng artifact

Nếu test chạy trên deployment QA của image digest A, còn production nhận digest B, không thể tuyên bố report đã kiểm tra B nếu không có bằng chứng B giống hệt A hoặc đã được test riêng.

Ưu tiên promotion cùng một immutable artifact qua các environment. Nếu build lại, ghi lại provenance mới và xác minh tương đương theo policy.

### 15.3. Test report cũng là artifact

Lưu:
- JUnit/XML hoặc format kết quả.
- Coverage report.
- Screenshot/video/trace khi fail.
- Console/network logs đã lọc.
- Environment manifest.
- Test data/fixture version.
- Commit và artifact references.

Đặt retention theo nhu cầu điều tra, compliance và dung lượng. Không lưu secret hoặc dữ liệu cá nhân ngoài policy.

## 16. CI pipeline cần chạy đúng source và đúng thứ tự

Một pipeline có thể gồm:

~~~text
Checkout exact commit
        |
        v
Resolve locked dependencies
        |
        v
Build product artifact
        |
        v
Run unit/component tests
        |
        v
Validate API/event contracts
        |
        v
Run migration and integration tests
        |
        v
Deploy immutable artifact to test environment
        |
        v
Run API/UI E2E and smoke tests
        |
        v
Collect reports, coverage and provenance
        |
        v
Evaluate gates and publish decision evidence
~~~

Thứ tự thực tế tùy hệ thống. Một số test chạy song song; một số cần artifact hoặc environment đã sẵn sàng. Điều quan trọng là pipeline phải lưu dependency và build identity cho từng job.

### 16.1. CI config là code

Pipeline definition cần:
- Review và version control.
- Owner.
- Version của action/plugin/runner khi có thể pin.
- Secret handling.
- Permission tối thiểu.
- Artifact retention.
- Failure handling.
- Cách tái chạy job.
- Cách liên kết run với commit và release.

Thay đổi pipeline có thể làm test không còn chạy dù test source không đổi. Vì vậy cần review pipeline changes như một thay đổi kỹ thuật có ảnh hưởng chất lượng.

## 17. Reproducibility: chạy lại được cùng điều kiện

**Reproducibility (khả năng tái lập)** là khả năng chạy lại một quy trình với các đầu vào, phiên bản và điều kiện được xác định để có kết quả có thể so sánh và giải thích.

Không phải mọi test phải cho cùng timestamp hoặc ID ngẫu nhiên. Nhưng test phải kiểm soát các nguồn biến động hoặc ghi nhận chúng đủ để điều tra.

### 17.1. Các yếu tố cần cố định hoặc ghi nhận

- Product commit/artifact digest.
- Test commit.
- Runtime/compiler/test runner.
- Dependency lockfile.
- Browser/container/OS image.
- Environment config.
- Feature flags.
- Locale/timezone.
- Clock hoặc time source.
- Random seed.
- Test data/fixture version.
- External service sandbox version/behavior.
- Test command và parameters.

### 17.2. Deterministic test

Một test deterministic cho cùng kết quả khi chạy lại trong điều kiện tương đương. Có thể hỗ trợ bằng:
- Fixed clock.
- Seeded random.
- Unique test data namespace.
- Controlled dependency response.
- Stable selectors.
- Wait theo condition thay vì sleep.
- Cleanup và isolation.
- Không phụ thuộc thứ tự test.

Không giả lập mọi dependency nếu mục tiêu là kiểm tra integration thật. Ghi rõ phần nào được thay thế và phần nào cần xác minh trên dependency thật.

### 17.3. Lệnh chạy cần được ghi lại

Ví dụ:

~~~bash
git checkout 8f31a2c
npm ci
npm run test:api -- --project=api
npm run test:e2e -- --project=chromium
~~~

Đây là lệnh minh họa cho một dự án Node. Dự án khác cần dùng đúng package manager và script đã version control. Không dùng npm install hoặc cập nhật dependency ngẫu nhiên khi mục tiêu là tái lập lockfile.

## 18. Khi test repo và product repo có cadence khác nhau

Với repository riêng, test suite có thể phát hành độc lập. Cần có compatibility matrix:

| Test suite version | Product version | Contract version | Trạng thái |
|---|---|---|---|
| tests 2.4 | service 3.3 | API v2 | Supported |
| tests 2.5 | service 3.4 | API v3 | Supported |
| tests 2.4 | service 3.4 | API v3 | Needs verification |
| tests 2.5 | service 3.2 | API v2 | Unknown |

Bảng minh họa cách ghi. Không suy ra tương thích chỉ từ số version gần nhau.

### 18.1. Compatibility policy

Nêu rõ:
- Test suite hỗ trợ product version nào.
- Contract version nào được chấp nhận.
- Thời gian duy trì version cũ.
- Điều kiện deprecate.
- Ai chịu trách nhiệm cập nhật.
- Cách kiểm tra khi provider release trước consumer.
- Cách kiểm tra khi test suite release trước product.

### 18.2. Không để test suite tự trôi theo latest

Nếu E2E repo luôn gọi `latest` environment, kết quả hôm nay có thể khác ngày mai dù test commit không đổi. Pin deployment ID hoặc artifact digest cho mỗi run và lưu lại.

## 19. Ví dụ workflow: thay đổi thời hạn giữ ghế

Giả sử requirement thay đổi thời hạn hold từ 10 phút thành 5 phút.

### 19.1. Cùng repository

1. Developer cập nhật requirement/contract nếu thời hạn là behavior công bố.
2. Cập nhật service logic.
3. Cập nhật unit tests cho boundary trước/đúng/sau 5 phút.
4. Cập nhật API tests và fixture.
5. Cập nhật migration nếu schema/state cần thay đổi.
6. Review product và test diff trong cùng PR.
7. CI chạy trên commit SHA của PR.
8. Merge tạo commit/tag release.
9. Release candidate được build và kiểm tra.
10. Test report gắn với artifact digest.

### 19.2. Test repository riêng

1. Product team công bố contract version mới.
2. Test owner cập nhật test suite/fixture tương thích.
3. Test suite commit SHA được gắn vào run.
4. Environment deploy đúng product artifact.
5. CI chạy suite đã pin với contract version.
6. Report lưu cả product digest và test SHA.
7. Release decision tham chiếu đúng run.

### 19.3. Bằng chứng cần có

- Product commit/build.
- Test commit.
- Contract version.
- Fixture/data version.
- Migration version.
- CI run ID.
- Test report.
- Coverage/risk report.
- Artifact digest.
- Release tag.

Nếu thiếu một phần, ghi rõ giới hạn thay vì tuyên bố toàn bộ release đã được xác minh.

## 20. Điều tra test failure bằng lịch sử phiên bản

Khi CI fail, đừng chỉ mở log mới nhất. Hãy so sánh:
- Commit product trước và sau.
- Commit test trước và sau.
- Dependency lockfile diff.
- Fixture/schema diff.
- Runner/browser image change.
- Pipeline definition change.
- Environment deployment change.
- Flaky history của test.
- Test report và artifact digest.

### 20.1. Cây chẩn đoán gợi ý

~~~text
Test failure
   |
   +-- Product code changed?
   |      +-- Yes: inspect product diff and behavior.
   |
   +-- Test code/fixture changed?
   |      +-- Yes: inspect assertion, setup and contract.
   |
   +-- Dependency/runner changed?
   |      +-- Yes: compare versions and reproduce.
   |
   +-- Environment/artifact changed?
   |      +-- Yes: verify deployment identity and config.
   |
   +-- Same inputs, different result?
          +-- Inspect flaky history, timing, shared state.
~~~

Một failure có thể do nhiều nguyên nhân cùng lúc. Giữ bằng chứng của lần fail đầu; không xóa lịch sử bằng cách chỉ lưu lần retry PASS.

## 21. Common mistakes khi version test code

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ version product code | Test thay đổi ngoài lịch sử hoặc không tái lập. | Version test source/config/fixture. |
| Test repo gọi latest | Không biết build đã được test. | Pin deployment ID/digest. |
| Branch name thay commit SHA | Branch di chuyển, không tái dựng được. | Lưu immutable SHA. |
| Merge product mà quên test | Behavior mới không có regression evidence. | Review test cùng PR hoặc liên kết change. |
| Cherry-pick thiếu test fix | Release branch không có test bảo vệ. | Liên kết commit và chạy lại trên release candidate. |
| Không commit lockfile | Dependency drift giữa local và CI. | Commit và review lockfile. |
| Fixture dùng chung mutable | Test phụ thuộc thứ tự và song song. | Factory/namespace/reset riêng. |
| Contract sửa để test xanh | Che breaking change. | Review contract với provider/consumer owner. |
| Sửa migration đã chạy | Environment lệch lịch sử schema. | Tạo migration mới theo policy. |
| Quarantine không owner | Test critical bị bỏ quên. | Owner, issue, expiry và restore criteria. |
| Chỉ lưu kết quả retry | Mất dấu flaky/failure ban đầu. | Lưu attempt history. |
| Report không gắn artifact | Không chứng minh artifact release đã được test. | Lưu digest và provenance. |
| Tag có thể bị di chuyển | Mất tính toàn vẹn lịch sử release. | Tag immutable và audit. |
| Không ghi môi trường | Khó tái hiện. | Lưu environment manifest. |
| Commit report/log chứa secret | Rò rỉ thông tin. | Artifact access control và masking. |

## 22. Bài tập thực hành: chứng minh test đã kiểm tra đúng release candidate

### Tình huống

Một nhóm phát hành booking-service 4.2.0:
- Product source được tag v4.2.0 tại commit P42.
- E2E test nằm ở repository riêng, commit hiện tại là T18.
- CI chạy test trên environment qa-latest.
- Trong lúc test, environment được deploy lại từ commit khác.
- Report cuối chỉ ghi “E2E: 312 passed”.
- Fixture booking dùng chung một account.
- Một test callback flaky: lần đầu FAIL, retry PASS.
- Database migration 042 thêm cột mới; chưa kiểm tra code version cũ chạy với schema mới.
- Release note chỉ ghi product tag, không ghi test suite version hoặc artifact digest.

### Yêu cầu

1. Liệt kê các bằng chứng còn thiếu để liên kết test với product artifact.
2. Đề xuất metadata tối thiểu cho test run.
3. Đề xuất cách pin environment và product image.
4. Xác định fixture nào cần tách hoặc tạo bằng factory.
5. Đề xuất cách ghi flaky history và quarantine nếu cần.
6. Xác định compatibility tests cho migration 042.
7. Đề xuất release tag và release record cần có.
8. Nêu cách tái lập test run từ commit cụ thể.
9. Xác định ai sở hữu test suite, fixture, contract và pipeline.
10. Viết điều kiện để report có thể được dùng làm evidence cho release 4.2.0.

### Gợi ý lời giải

- Thiếu product image digest, deployment ID, test repo SHA trong report, contract version, lockfile digest, runner/toolchain version và CI run ID.
- Pin product artifact P42 hoặc digest đã build; không dùng qa-latest.
- Không thay deployment trong lúc run; mỗi run dùng environment identity cố định.
- Fixture account và booking phải có namespace theo run/test, cleanup theo owner.
- Giữ cả first-attempt FAIL và retry PASS; tạo issue, owner, deadline và restore criteria nếu quarantine.
- Migration test cần xác minh schema expanded, data preservation và code cũ/new tương thích theo rollout strategy.
- Release record tham chiếu product tag, test suite tag/commit, contract, migration, artifact digest và report.
- Tái lập bằng checkout SHA, lockfile install, runner image, environment manifest, fixture version và command đã lưu.
- Owner được chỉ định cho từng vùng; thay đổi contract có provider/consumer review.
- Chỉ dùng report làm evidence khi xác định được artifact chính xác, test suite, môi trường, dependency, kết quả và giới hạn.

## 23. Checklist quản lý phiên bản test và product

**Repository và ownership**
- [ ] Test source/config/fixture/contract cần thiết nằm trong version control?
- [ ] Layout giúp xác định component và owner?
- [ ] Shared helper có owner và review?
- [ ] Test critical có trách nhiệm duy trì?
- [ ] CI definition được review như code?

**Branch và commit**
- [ ] Test run gắn với product commit SHA?
- [ ] Test repo SHA được lưu nếu tách repository?
- [ ] PR cập nhật test khi behavior thay đổi?
- [ ] Release branch có cả product fix và test liên quan?
- [ ] Cherry-pick được kiểm tra lại trên release candidate?
- [ ] Không dùng branch name/latest làm bằng chứng duy nhất?

**Compatibility và data**
- [ ] Dependency/runner/browser được pin?
- [ ] Lockfile được commit và review?
- [ ] Fixture có schema/version và lifecycle?
- [ ] Test data cô lập, synthetic và cleanup an toàn?
- [ ] Contract/provider/consumer compatibility được kiểm tra?
- [ ] Migration có test data preservation và mixed-version khi cần?
- [ ] Flaky history giữ cả first failure và retry?

**Release và provenance**
- [ ] Release tag trỏ commit cụ thể và immutable theo policy?
- [ ] Test suite version được ghi trong release record?
- [ ] CI report gắn run ID, product digest và test SHA?
- [ ] Runner, toolchain, dependency và environment được ghi?
- [ ] Artifact đã test là artifact được promote/phát hành?
- [ ] Evidence có retention và access control?
- [ ] Có thể tái lập run từ thông tin đã lưu?

## 24. Ghi nhớ

**Mã kiểm thử là một phần của hệ thống kỹ thuật và cần có lịch sử phiên bản, owner, review và khả năng tái lập như mã sản phẩm.** Lưu test source cùng product code khi điều đó giúp đồng bộ thay đổi; nếu tách repository, pin cả test commit lẫn product artifact. Quản lý fixture, contract, dependency, migration và pipeline theo version để kết quả không trôi theo môi trường hoặc `latest`.

Một test report chỉ có giá trị cho release khi truy xuất được test suite nào đã chạy trên product build nào, bằng runner/dependency/config nào và với dữ liệu nào. Giữ lịch sử flaky, không che failure bằng retry, dùng tag bất biến theo policy và lưu CI artifact provenance. Khi điều tra, so sánh product diff, test diff, fixture, contract, migration, dependency và environment.

Trước khi tuyên bố một release đã được kiểm thử, hãy hỏi: **“Tôi có thể checkout đúng test commit, xác định đúng product artifact, tái tạo dependency và môi trường, rồi giải thích vì sao report này thuộc chính artifact được phát hành không?”**
