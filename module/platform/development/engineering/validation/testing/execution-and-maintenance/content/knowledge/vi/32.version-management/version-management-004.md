# Đồng bộ test với nhánh phát hành và bản vá

Một sản phẩm có thể được phát triển trên nhánh chính, đồng thời duy trì nhiều nhánh phát hành và tạo các bản vá cho phiên bản đã triển khai. Khi code thay đổi trên một nhánh, test liên quan cũng phải được đồng bộ đúng phiên bản. Nếu chỉ backport code mà bỏ test hồi quy, lỗi có thể quay lại trong bản vá tiếp theo. Nếu đưa test mới của nhánh chính sang một nhánh cũ mà không kiểm tra tương thích, test có thể không build hoặc kiểm tra một contract chưa tồn tại ở phiên bản đó.

Đồng bộ test với nhánh phát hành và bản vá là việc quản lý source test, fixture, cấu hình, dependency, test data và bằng chứng chạy theo đúng dòng phiên bản của sản phẩm. Mục tiêu là mỗi release hoặc patch có một bộ kiểm chứng phù hợp với code thực tế, có thể tái lập và truy vết được.

## 1. Vì sao phải đồng bộ test theo phiên bản?

Một nhánh phát hành thường đại diện cho một dòng sản phẩm đã ổn định. Nhánh chính tiếp tục nhận tính năng và thay đổi mới; nhánh release chỉ nhận các sửa lỗi đã được chọn; nhánh hotfix có thể được tạo để xử lý một vấn đề khẩn cấp trên phiên bản đang triển khai.

Nếu test không đi cùng các thay đổi đó, nhóm có thể gặp:
- Code được backport nhưng regression test không được backport.
- Test mới dùng API hoặc schema chỉ có trên nhánh chính.
- Fix trên release branch không được merge-forward về nhánh chính.
- Một test bị sửa trên main nhưng vẫn flaky trên release branch.
- Fixture hoặc migration của test không tương thích với database version cũ.
- CI chạy test bằng dependency mới hơn môi trường build của release.
- Bằng chứng của release candidate bị gắn nhầm với commit khác.
- Một patch được phát hành mà không có test xác nhận đúng lỗi đã sửa.

Đồng bộ tốt giúp nhóm biết test nào áp dụng cho phiên bản nào, test nào được thêm hoặc thay đổi bởi patch nào, và kết quả kiểm thử xác nhận chính xác artifact nào.

## 2. Các loại nhánh và mục đích kiểm thử

Tên nhánh phụ thuộc quy ước của repository. Điều quan trọng là xác định vai trò và chính sách nhận thay đổi.

| Loại nhánh | Mục đích | Kỳ vọng đối với test |
|---|---|---|
| Main/trunk | Phát triển tích hợp liên tục | Chứa test cho behavior hiện tại và thay đổi mới |
| Feature branch | Phát triển một tính năng hoặc thay đổi | Có test mới/sửa tương ứng với code của feature |
| Release branch | Ổn định một phiên bản chuẩn bị phát hành | Chỉ nhận test phù hợp với phạm vi release và fix được duyệt |
| Maintenance branch | Duy trì phiên bản đã phát hành | Giữ test tương thích với code, toolchain và dependency của dòng phiên bản |
| Hotfix branch | Sửa lỗi khẩn cấp trên một release cụ thể | Có regression test tái hiện lỗi và kiểm tra tác động liên quan |
| Support/LTS branch | Hỗ trợ dài hạn | Có bộ test và môi trường được pin theo vòng đời hỗ trợ |

Một repository có thể dùng release branch lâu dài, release tag bất biến hoặc maintenance branch theo từng phiên bản. Hãy tuân theo chính sách đã chọn và ghi rõ commit/tag làm mốc. Không suy luận phiên bản chỉ từ tên branch.

### 2.1. Phân biệt nhánh code và phiên bản test suite

Trong monorepo, test thường được version cùng source code. Checkout một commit sẽ checkout cả implementation lẫn test tại commit đó.

Trong mô hình test repository tách riêng, test suite có thể có version độc lập. Khi đó cần một mapping rõ ràng giữa:
- Product release/version.
- Product commit hoặc artifact build ID.
- Test suite tag/commit/version.
- Test framework và dependency set.
- Fixture/schema version.
- Environment profile và service versions.

Không dùng một nhánh test duy nhất để kiểm tra mọi release nếu test suite phụ thuộc API hoặc schema thay đổi theo phiên bản. Cần pin test suite version hoặc duy trì compatibility matrix.

## 3. Xác định source of truth cho mỗi release

Trước khi đồng bộ test, xác định chính xác code và artifact cần kiểm tra:
- Release branch và commit SHA.
- Release tag nếu đã tạo.
- Build ID hoặc artifact digest.
- Base commit dùng để tạo release branch.
- Danh sách patch đã được đưa vào.
- Phiên bản JDK/runtime và build tool.
- Dependency lock/version catalog.
- Database schema/migration level.
- Test suite revision và test configuration.

Commit SHA là định danh source đáng tin cậy hơn tên branch. Branch có thể di chuyển sau merge hoặc rebase. Release tag nên được bảo vệ để không bị thay đổi sau khi phát hành.

### 3.1. Manifest của release

Một manifest đơn giản có thể ghi:
 
```yaml
release:
  version: "4.8.2"
  branch: release/4.8
  commit: 7ac91e2
  artifact_digest: "sha256:..."
test:
  suite_revision: 7ac91e2
  framework: "JUnit 5"
  profile: release
  fixture_version: "orders-fixtures-18"
environment:
  java: "21"
  database: "PostgreSQL 16"
  image_digest: "registry/test-runner@sha256:..."
validation:
  regression_run: "run-482-rc2"
  result: PASSED
```

Đây là cấu trúc minh họa. Giá trị thực phải lấy từ pipeline và artifact được tạo ra. Nếu test suite nằm ở repository khác, suite_revision phải trỏ đến commit/tag của repository test, không sao chép commit của product.

## 4. Quy tắc đồng bộ test khi tạo release branch

Khi cắt release branch, cần xác nhận test baseline đã đi cùng source:
1. Xác định commit base và thời điểm cut.
2. Kiểm tra các test mới của tính năng đã được merge vào base.
3. Chạy build và test discovery trên release branch.
4. Kiểm tra fixture, config và dependency có tương thích với phiên bản release.
5. Ghi test suite revision hoặc commit cùng release metadata.
6. Chạy baseline regression và lưu report.
7. Đóng băng hoặc bảo vệ branch theo chính sách release.
8. Mọi thay đổi test sau branch cut phải gắn với change/defect cụ thể.

Không mặc định mọi test trên main đều cần có trong release branch. Một test cho tính năng chưa được backport có thể không áp dụng. Ngược lại, test bảo vệ behavior chung vẫn cần được giữ nếu behavior đó tồn tại trên release.

### 4.1. Kiểm tra test discovery sau branch cut

Sau khi tạo branch, xác nhận:
- Test engine và provider vẫn discover đúng test.
- Tag/filter không vô tình loại test bắt buộc.
- Test resources và fixture được đóng gói.
- Build profile chọn đúng source set.
- Integration test gọi đúng endpoint/service version.
- Không có test mới tham chiếu class hoặc property chỉ tồn tại trên main.
- Test report có số lượng và danh sách test phù hợp baseline.

Một pipeline xanh nhưng không discover test là kết quả không hợp lệ. Lưu số test discovered, skipped, disabled và executed để so sánh giữa branch.

## 5. Backport code và regression test cùng nhau

Backport là đưa một thay đổi đã có trên nhánh khác vào nhánh release/maintenance. Khi backport một bug fix, thông thường cần đưa cả:
- Code sửa lỗi.
- Regression test chứng minh lỗi trước đây và hành vi sau fix.
- Fixture/test data cần thiết.
- Thay đổi config hoặc dependency cần để test chạy.
- Tài liệu hoặc metadata liên quan nếu quy trình yêu cầu.

Không chỉ cherry-pick code rồi dựa vào việc test trên main đã pass. Test trên main có thể không chạy trên release branch hoặc không kiểm tra đúng behavior của phiên bản cũ.

### 5.1. Quy trình backport có kiểm soát

1. Xác định commit fix và issue gốc.
2. Kiểm tra commit chứa test regression hay chưa.
3. Đánh giá test có tương thích với API/schema của release branch không.
4. Cherry-pick hoặc áp dụng thay đổi theo quy trình repository.
5. Giải quyết conflict cả trong source lẫn test.
6. Chạy test mới trên release branch.
7. Chạy regression suite theo impact analysis.
8. Lưu report và liên kết với patch/release candidate.
9. Merge-forward fix và test về main hoặc các nhánh đang hoạt động.
10. Kiểm tra không tạo test trùng hoặc bỏ sót ở các dòng phiên bản khác.

Nếu test cần viết lại để tương thích API cũ, ghi rõ khác biệt và bảo đảm assertion vẫn xác minh cùng invariant nghiệp vụ.

### 5.2. Ví dụ Git backport

```bash
git switch release/4.8
git pull --ff-only
git cherry-pick -x 7ac91e2
git status --short
```

Tùy repository, commit 7ac91e2 có thể chứa cả fix và test. Tùy chọn -x ghi lại nguồn commit trong message cherry-pick, hỗ trợ truy vết. Sau khi giải quyết conflict, kiểm tra staged diff trước khi tiếp tục và chạy đúng test trên release branch.

Không dùng ví dụ này thay cho quy trình bảo vệ branch hoặc review của tổ chức. Nếu commit gốc chứa thay đổi không liên quan, nên tách commit hoặc tạo backport commit đã được review.

## 6. Chọn giữa cherry-pick và merge

| Cách đồng bộ | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|
| Cherry-pick | Chọn một fix/test cụ thể để đưa sang release branch | Có thể tạo commit khác SHA; phải giữ traceability |
| Merge | Đồng bộ một tập thay đổi hoặc merge-forward theo chiến lược branch | Có thể kéo theo nhiều thay đổi ngoài phạm vi release |
| Rebase | Giữ lịch sử tuyến tính trên branch được phép rewrite | Không phù hợp với branch đã chia sẻ/bảo vệ nếu chính sách cấm rewrite |
| Manual port | Fix/test cần điều chỉnh cho API hoặc schema phiên bản cũ | Cần review để bảo đảm semantic behavior tương đương |
| Patch file | Áp dụng thay đổi nhỏ theo quy trình khẩn cấp | Dễ mất context; phải lưu nguồn và review đầy đủ |

Không có một chiến lược phù hợp cho mọi branch. Release branch được chia sẻ thường cần lịch sử ổn định; hotfix có thể dùng cherry-pick để chọn đúng commit. Dù chọn cách nào, phải ghi nguồn thay đổi và xác minh kết quả trên target branch.

## 7. Merge-forward sau hotfix

Khi hotfix được áp dụng lên release branch, thay đổi thường cần được đưa trở lại main và các nhánh bảo trì còn hoạt động. Nếu bỏ qua bước này, lỗi có thể xuất hiện lại trong phiên bản kế tiếp.

Một luồng khái niệm:
 
```mermaid
flowchart TD
    M[Main branch] --> R[Release branch]
    R --> H[Hotfix branch]
    H --> F[Fix code + regression test]
    F --> V[Validate target release]
    V --> P[Release patch]
    F --> MF[Merge-forward to main]
    MF --> N[Next release]
    P --> E[Evidence linked to patch]
```

Quy trình merge-forward:
1. Xác định commit hotfix đã được phát hành hoặc chấp thuận.
2. Merge/cherry-pick fix và regression test về main.
3. Xử lý conflict theo behavior hiện tại của main.
4. Chạy test regression tương ứng trên main.
5. Đồng bộ sang các release branch khác nếu fix áp dụng.
6. Ghi nhánh nào đã nhận thay đổi và nhánh nào không áp dụng.
7. Cập nhật defect/patch tracking để tránh backport lặp.

Nếu main đã có một fix tương đương được triển khai theo cách khác, không nhất thiết phải chép nguyên code. Tuy nhiên, cần xác minh regression test bảo vệ cùng invariant và ghi rõ commit tương ứng.

## 8. Đồng bộ test khi test cần API mới hoặc behavior khác nhau

Một test được viết trên main có thể gọi API chưa tồn tại ở release branch. Không nên ép test mới vào branch cũ bằng cách thêm workaround không có ý nghĩa.

Các lựa chọn:
- Viết test theo contract chung tồn tại ở cả hai phiên bản.
- Tách test theo version capability.
- Dùng adapter/helper có điều kiện theo phiên bản.
- Duy trì test source set riêng cho release line.
- Không backport test nếu behavior chưa tồn tại, nhưng ghi rõ lý do và test thay thế.
- Kiểm tra backward compatibility bằng contract test riêng.

### 8.1. Ma trận tương thích test

| Behavior/API | Release 4.7 | Release 4.8 | Main |
|---|---|---|---|
| Legacy order endpoint | Có | Có | Deprecated |
| New order response field | Không | Có | Có |
| New pricing rule | Không | Một phần | Có |
| Regression test cho legacy flow | Bắt buộc | Bắt buộc | Compatibility suite |
| Test cho field mới | Không áp dụng | Bắt buộc | Bắt buộc |

Bảng chỉ là ví dụ. Matrix thực tế nên được tạo từ API/schema capability và policy hỗ trợ từng version. Test không áp dụng phải được đánh dấu rõ, không bị hiểu nhầm là pass.

## 9. Đồng bộ fixture, schema và test data

Test code có thể tương thích nhưng fixture hoặc data migration lại không. Khi backport test, xem xét:
- Schema version và migration có trong release branch.
- Column, enum, index và constraint có tồn tại không.
- Seed script có dùng field mới không.
- Snapshot có được tạo từ phiên bản database tương thích không.
- Test data có dùng ID hoặc format chỉ có ở main không.
- Cleanup có an toàn với schema cũ không.
- Event payload hoặc serialized fixture có version đúng không.

Nếu test mới phụ thuộc schema mới, cần backport migration tương ứng nếu migration nằm trong phạm vi patch và được duyệt. Nếu không, viết test tương thích với schema release hoặc ghi rõ không áp dụng.

Không dùng snapshot từ main để kiểm tra release branch nếu snapshot chứa dữ liệu hoặc schema mới hơn. Điều đó có thể làm test pass giả hoặc fail do fixture không đúng phiên bản.

## 10. Pin dependency và toolchain theo dòng phát hành

Một release branch có thể dùng JDK, Maven/Gradle, test framework hoặc browser version khác main. Test phải được chạy với toolchain tương ứng.

Ghi và pin:
- JDK/runtime vendor và version.
- Maven/Gradle wrapper.
- Test framework và provider version.
- Plugin, annotation processor và code generator.
- Database/container image digest.
- Browser và driver version nếu UI test.
- Dependency lockfile/version catalog.
- OS/architecture nếu có khác biệt ảnh hưởng.
- Service image/version của dependency tích hợp.

Không nâng dependency của release branch chỉ để test build được nếu việc đó thay đổi phạm vi release ngoài kế hoạch. Đánh giá nâng cấp riêng và chạy compatibility regression.

### 10.1. Maven và Gradle

Maven wrapper:
 
```bash
./mvnw -version
./mvnw -pl order-service -Dtest=OrderServiceTest test
```

Gradle wrapper:
 
```bash
./gradlew --version
./gradlew :order-service:test --tests "com.example.OrderServiceTest"
```

Trên Windows dùng mvnw.cmd và gradlew.bat. Lưu wrapper version và JDK version cùng log. Không chỉ ghi phiên bản Maven/Gradle cài toàn cục nếu pipeline thực tế gọi wrapper.

## 11. Chính sách CI cho từng loại branch

Pipeline nên phản ánh rủi ro và mục đích của branch. Một feature branch có thể chạy test nhanh; release branch cần regression rộng hơn; hotfix branch cần tập trung vào defect đã sửa và các luồng có nguy cơ bị ảnh hưởng.

| Trigger/branch | Kiểm tra đề xuất |
|---|---|
| Pull request vào main | Unit, component, contract và impact-based regression |
| Merge vào main | Regression rộng hơn và integration smoke |
| Release branch update | Release regression, compatibility và migration checks |
| Hotfix branch | Regression test cho defect, impacted suite và smoke |
| Release candidate tag | Bộ kiểm thử phát hành, evidence đầy đủ và artifact pin |
| Maintenance branch | Test tương thích với toolchain/dependency của version đó |
| Scheduled validation | Full suite, compatibility matrix và test health |

Đây là gợi ý cấu trúc; phạm vi thực tế cần theo release policy và criticality của sản phẩm.

### 11.1. Không dùng một filter cho mọi branch

Test tag hoặc suite selector có thể khác theo release line. Tránh cấu hình một filter cố định làm test của branch cũ bị bỏ qua hoặc test mới chạy trên version không hỗ trợ.

Mỗi pipeline nên log:
- Branch, commit SHA và build ID.
- Test suite revision.
- Test selector/filter và phiên bản rule.
- Test discovered, executed, skipped và disabled.
- Runtime/dependency/environment.
- Gate result và exception nếu có.
- Artifact/report path.

## 12. Chọn vùng hồi quy cho patch

Patch thường nhỏ về source nhưng có thể có blast radius lớn nếu sửa shared library, security logic, transaction hoặc schema.

Chọn vùng hồi quy dựa trên:
1. Defect gốc và cách tái hiện.
2. Code path đã thay đổi.
3. Caller/consumer và contract liên quan.
4. Dữ liệu và migration.
5. Config, feature flag và dependency.
6. Severity nếu lỗi tái xuất hiện.
7. Lịch sử regression của component.
8. Khả năng chạy full regression trên target branch.

Với hotfix, tối thiểu cần:
- Regression test chứng minh defect đã được sửa.
- Negative/boundary test cho điều kiện liên quan.
- Test consumer hoặc contract nếu API behavior đổi.
- Integration smoke cho luồng nghiệp vụ chính.
- Test tương thích với version cũ nếu patch thay đổi schema/protocol.

Nếu không thể chạy full suite trước khi phát hành, ghi rõ phần chưa chạy, lý do, rủi ro và kiểm tra bù. Không diễn giải một smoke test pass thành full regression pass.

## 13. Giữ test result gắn với đúng commit và artifact

Kết quả kiểm thử chỉ có giá trị khi có thể biết chính xác nó kiểm tra code nào.

Mỗi test run cần gắn:
- Product commit SHA.
- Test source commit SHA hoặc suite version.
- Build ID/artifact digest.
- Release/patch ID.
- Branch và trigger.
- Toolchain và dependency version.
- Test data/fixture version.
- Environment image/config.
- Test selection và report.
- Timestamp và attempt ID.

Nếu code thay đổi sau khi test chạy, kết quả cũ không tự động xác nhận commit mới. Cần chạy lại các kiểm tra bị ảnh hưởng hoặc xác minh thay đổi không tác động tới phạm vi đã test theo chính sách.

### 13.1. Test evidence cho release candidate

Release evidence nên chứa:
- Release candidate version và commit.
- Artifact digest.
- Test suite revision.
- Danh sách test đã chạy và trạng thái.
- Skipped/quarantined test cùng waiver ID nếu có.
- Regression scope và lý do chọn.
- Environment/toolchain.
- Defect còn mở và quyết định chấp nhận rủi ro.
- Test report, log và artifact cần thiết.
- Người phê duyệt release.

Giữ raw failure của từng attempt. Nếu retry pass, báo rõ fail-then-pass thay vì ghi pass sạch.

## 14. Xử lý conflict trong test khi backport

Conflict test thường phản ánh sự khác biệt về API, fixture, framework hoặc behavior giữa các version. Không giải quyết conflict bằng cách xóa assertion hoặc bỏ test để build xanh.

Quy trình:
1. Đọc test gốc và hiểu behavior nó bảo vệ.
2. So sánh implementation ở source branch và target branch.
3. Xác định khác biệt contract/API/schema.
4. Chọn cách port giữ invariant cần kiểm tra.
5. Cập nhật fixture hoặc adapter nếu cần.
6. Review assertion sau khi resolve.
7. Chạy test trên target branch.
8. Kiểm tra test vẫn fail nếu tái tạo defect (khi có thể xác minh).
9. Ghi rõ khác biệt so với test nguồn.

Nếu không thể giữ cùng assertion do behavior khác nhau theo version, tách test theo capability hoặc ghi điều kiện áp dụng. Không dùng conditional quá rộng khiến test âm thầm bỏ qua phần quan trọng.

## 15. Quản lý thay đổi test-only và test không còn áp dụng

Không phải mọi thay đổi test trên main đều cần backport. Ví dụ:
- Test cho tính năng mới chưa có trên release branch.
- Refactor helper chỉ dùng bởi test của module mới.
- Test mới phụ thuộc framework version chưa được chấp nhận trên release line.
- Test cho behavior đã bị loại khỏi phiên bản cũ.
- Test thay thế cho contract đã thay đổi sau release.

Quyết định không backport cũng cần traceability:
- Test/change ID.
- Branch/version không áp dụng.
- Lý do.
- Test hoặc kiểm soát thay thế.
- Người review/owner.
- Link tới release note hoặc issue nếu có.

Không bỏ qua test hồi quy của một fix chỉ vì nó nằm trong commit test-only. Test có thể là phần bằng chứng thiết yếu của patch.

## 16. Quản lý nhiều release line đồng thời

Khi duy trì nhiều phiên bản, cần có ma trận branch và trạng thái đồng bộ:

| Release line | Branch | Fix đã backport | Regression test | Validation |
|---|---|---|---|---|
| 4.7.x | release/4.7 | Có/Không | Có/Không | Run ID |
| 4.8.x | release/4.8 | Có/Không | Có/Không | Run ID |
| 5.0.x | release/5.0 | Có/Không | Có/Không | Run ID |
| Main | main | Có/Không | Có/Không | Run ID |

Bảng thực tế phải ghi trạng thái cụ thể, không để dấu chọn mơ hồ. Nếu một fix không áp dụng cho branch nào, ghi N/A cùng lý do và reviewer.

### 16.1. Theo dõi patch propagation

Với mỗi defect fix:
- Liệt kê các branch được yêu cầu nhận fix.
- Ghi commit nguồn và commit tương ứng trên từng branch.
- Ghi regression test commit hoặc test ID.
- Ghi conflict/porting decision.
- Ghi CI run và release version.
- Đánh dấu branch không áp dụng cùng lý do.
- Kiểm tra merge-forward đã hoàn tất.

Có thể dùng issue tracker hoặc patch manifest làm nguồn theo dõi. Không dựa vào trí nhớ hoặc tên commit message để biết patch đã tới đâu.

## 17. Chiến lược kiểm thử tương thích giữa các version

Khi sản phẩm hỗ trợ nhiều version API, schema hoặc client, cần test compatibility có chủ đích:
- Consumer cũ với producer mới.
- Consumer mới với producer cũ nếu được hỗ trợ.
- Database schema mới với application version cũ trong rollout.
- Application version mới với schema cũ trong giai đoạn deploy.
- Event producer/consumer theo schema version.
- Migration upgrade và rollback.
- Config defaults giữa release line.

Không phải mọi cặp version đều cần test. Chọn matrix theo compatibility policy và deployment order. Ghi rõ cặp nào được hỗ trợ, cặp nào không hỗ trợ và vì sao.

### 17.1. Ví dụ rollout schema

Nếu deployment dùng expand-and-contract:
1. Release đầu thêm field nullable hoặc cấu trúc tương thích.
2. Ứng dụng mới đọc/ghi theo quy tắc tương thích.
3. Backfill dữ liệu và xác minh.
4. Các consumer được nâng cấp.
5. Release sau mới loại bỏ field cũ.

Test phải bao phủ các trạng thái chuyển tiếp, không chỉ schema cuối cùng. Nếu release branch có thể chạy song song với main trong cùng database, cần test version combination theo deployment policy.

## 18. Quy trình phát hành patch từ đầu đến cuối

Một quy trình có thể áp dụng:

1. **Tiếp nhận defect:** gắn defect ID, severity và version bị ảnh hưởng.
2. **Tái hiện:** lưu command, data, config và evidence của lỗi.
3. **Xác định target:** chọn release branch/tag và commit nền.
4. **Viết regression test:** chứng minh lỗi trên target branch trước khi sửa nếu khả thi.
5. **Sửa code:** giữ phạm vi patch nhỏ và review được.
6. **Backport test:** đưa test và fixture phù hợp vào target branch.
7. **Chạy impacted regression:** test trực tiếp, consumer, contract và critical journey.
8. **Chạy release validation:** bổ sung migration/compatibility/security check theo rủi ro.
9. **Lưu evidence:** gắn kết quả với commit và artifact.
10. **Review và phê duyệt:** xác nhận test scope, known risk và release note.
11. **Tạo patch artifact:** pin commit, version và checksum.
12. **Merge-forward:** đưa fix/test về main và các release line liên quan.
13. **Theo dõi sau phát hành:** kiểm tra defect tái xuất hiện và cập nhật regression suite.

Nếu không thể tạo regression test trước khi fix do môi trường hoặc defect khó tái hiện, ghi lý do và bổ sung bằng chứng khác. Không tuyên bố test đã tái hiện defect nếu chưa quan sát được.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Backport code nhưng quên test | Lỗi có thể quay lại | Backport fix và regression test cùng nhau |
| Dùng test của main cho release cũ | Build fail hoặc kiểm tra contract không tồn tại | Kiểm tra API/schema compatibility |
| Không merge-forward hotfix | Lỗi tái xuất hiện ở phiên bản kế tiếp | Theo dõi patch propagation |
| Chỉ dùng branch name làm định danh | Không biết chính xác commit được test | Gắn SHA, artifact digest và suite revision |
| Dùng fixture từ version mới | Test sai trạng thái hoặc pass giả | Pin fixture/schema theo release |
| Dùng dependency mới trên release branch | Kết quả không phản ánh toolchain phát hành | Pin wrapper và dependency |
| Conflict bằng cách xóa assertion | Mất regression protection | Port test theo invariant nghiệp vụ |
| Filter bỏ test mà không ghi nhận | Gate xanh giả | Log discovered/executed/skipped |
| Không lưu first-attempt result | Retry che failure | Lưu mọi attempt riêng |
| Không ghi branch N/A | Không rõ vì sao fix không được backport | Ghi lý do và người review |
| Test report không gắn artifact | Không truy vết release evidence | Lưu commit và digest trong manifest |

## 20. Mẫu patch/test synchronization manifest

Manifest có thể ghi tình trạng patch trên nhiều nhánh:

```yaml
change:
  defect_id: BUG-4821
  fix_summary: Prevent duplicate order creation on retry
  source_branch: hotfix/4.8.2
  source_commit: 7ac91e2

targets:
  - branch: release/4.8
    product_commit: 2bf8410
    fix_commit: 7ac91e2
    regression_test: OrderRetryIdempotencyTest
    test_status: present
    validation_run: run-482-rc2
    result: passed

  - branch: main
    product_commit: 5d20a19
    fix_commit: 9c2d4ab
    regression_test: OrderRetryIdempotencyTest
    test_status: adapted
    validation_run: run-main-912
    result: passed

  - branch: release/4.7
    applicability: not-applicable
    reason: "Affected retry implementation was introduced in 4.8"
    reviewed_by: order-service-owner

evidence:
  artifact_digest: "sha256:..."
  test_suite_revision: "9c2d4ab"
  report: "artifacts/BUG-4821/regression-report.xml"
```

Đây là schema minh họa. Giá trị thực cần lấy từ Git, CI và release metadata. Nếu test được port thủ công, ghi commit mới và mô tả khác biệt; không gán source commit như thể hai commit giống nhau.

## 21. Checklist đồng bộ test với release và patch

**Branch và source**
- [ ] Đã xác định branch, commit SHA và release tag.
- [ ] Đã xác định product artifact/build ID.
- [ ] Đã ghi test suite revision hoặc version tương ứng.
- [ ] Đã kiểm tra test discovery và test selection trên target branch.
- [ ] Không có thay đổi source/test chưa được ghi nhận.

**Backport và merge-forward**
- [ ] Regression test đi cùng bug fix khi phù hợp.
- [ ] Test tương thích với API, schema và dependency của target branch.
- [ ] Conflict được giải quyết mà không xóa assertion quan trọng.
- [ ] Đã chạy test mới và impacted regression trên target branch.
- [ ] Hotfix đã được merge-forward về main/branch liên quan.
- [ ] Branch không áp dụng có lý do và reviewer.

**Environment và data**
- [ ] JDK, wrapper, framework và plugin được pin.
- [ ] Fixture, seed và schema đúng phiên bản.
- [ ] Dependency/service version được ghi.
- [ ] Test data và cleanup tương thích với release line.
- [ ] Environment/config được liên kết với run.

**Evidence và phát hành**
- [ ] Report gắn commit SHA, artifact digest và suite revision.
- [ ] Discovered/executed/skipped/quarantined được ghi.
- [ ] First-attempt failure và retry được phân biệt.
- [ ] Regression scope và phần chưa chạy được ghi rõ.
- [ ] Known risk, waiver và approval được liên kết.
- [ ] Patch propagation matrix được cập nhật.
- [ ] Artifact và evidence được lưu để truy vết.

Đồng bộ test với nhánh phát hành và bản vá giúp mỗi phiên bản được kiểm chứng bằng đúng source test, fixture, toolchain và dependency tương thích. Khi backport, cần đưa regression test phù hợp cùng fix; sau hotfix phải merge-forward hoặc ghi rõ lý do không áp dụng. Gắn test result với commit và artifact cụ thể, theo dõi patch trên từng release line và lưu evidence của mọi attempt để bảo đảm release có thể được xác minh và tái lập.

