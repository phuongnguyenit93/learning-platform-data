# Tạo thay đổi có lỗi mới và theo dõi phản hồi trong pull request

Continuous inspection phát huy tác dụng khi nhóm quan sát được toàn bộ vòng đời của một thay đổi: developer tạo commit, mở pull request (PR), CI build và chạy test, scanner phân tích code, quality gate đánh giá kết quả, reviewer đọc phản hồi và tác giả cập nhật bản sửa. Bài thực hành này mô phỏng một thay đổi Java có lỗi biên, đưa nó qua PR để quan sát phản hồi, sau đó dùng test và bằng chứng từ CI để sửa lỗi.

Mục tiêu không chỉ là làm cho pipeline chuyển từ đỏ sang xanh. Người học cần biết check nào phát hiện lỗi, check nào chỉ cung cấp metric, finding nào thuộc mã mới, kết quả có gắn với đúng commit hay không và reviewer cần xem gì trước khi approve. Một lỗi logic nghiệp vụ có thể không được static analyzer phát hiện; test có assertion đúng mới chứng minh được hành vi mong đợi. Ngược lại, quality gate có thể phát hiện coverage hoặc maintainability không đạt ngay cả khi test hiện có vẫn pass.

Trong module **Continuous Inspection Fundamentals**, bài thực hành sử dụng rule, quality profile, quality gate và các measures như coverage, duplication, complexity trong quy trình commit/PR/CI. Thực hiện trên repository thử nghiệm hoặc branch cá nhân; không đưa lỗi có chủ đích vào nhánh phát hành hay môi trường production.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Tạo branch và một thay đổi mới có lỗi được kiểm soát.
- Viết hoặc đọc test cho trường hợp biên để hiểu lỗi.
- Commit và mở PR với mô tả có thể review.
- Theo dõi build, test, scanner và quality gate theo đúng commit SHA.
- Phân biệt test failure, scanner finding và gate failure.
- Đọc phản hồi tự động, xác định nguyên nhân và ưu tiên hành động.
- Sửa lỗi, push commit mới và xác minh CI chạy lại.
- Kiểm tra bằng chứng cuối cùng trước khi approve/merge.

## 2. Chuẩn bị môi trường thực hành

Cần có:

- Repository Java thử nghiệm có Gradle wrapper.
- JDK tương thích với cấu hình dự án.
- Git và tài khoản SCM có quyền tạo branch/PR.
- CI pipeline chạy build và test khi có PR.
- Scanner/quality gate đã được tích hợp nếu bài thực hành cần quan sát các kết quả đó.
- Một nhánh đích như `main` được bảo vệ theo chính sách của repository.

Nếu repository chưa tích hợp scanner, vẫn có thể thực hành phần Git, PR và test feedback. Phần scanner/gate có thể được mô phỏng bằng report của môi trường học tập; không tự giả định mọi repository đều có cùng rule hoặc threshold.

### 2.1. Xác nhận trạng thái ban đầu

Trước khi tạo thay đổi, kiểm tra workspace:

```bash
git status --short --branch
git branch --show-current
git log --oneline -5
```

Workspace nên sạch để diff chỉ chứa thay đổi của bài tập. Nếu đang có thay đổi cá nhân chưa commit, hãy bảo toàn chúng và dùng một checkout/worktree phù hợp theo quy trình của nhóm.

Kiểm tra build hiện tại:

```bash
./gradlew test
```

Ghi lại kết quả baseline: commit SHA, test count, thời gian chạy và trạng thái scanner/gate gần nhất nếu có. Baseline giúp phân biệt lỗi có sẵn với lỗi do PR mới tạo ra.

## 3. Tạo branch cho thay đổi mới

Cập nhật nhánh đích rồi tạo branch riêng:

```bash
git switch main
git pull --ff-only
git switch -c practice/inventory-boundary-bug
```

Tên branch chỉ là ví dụ. Dùng quy ước đặt tên của repository thực tế. Ghi lại base SHA trước khi sửa:

```bash
git rev-parse HEAD
```

Không làm trực tiếp trên `main` hoặc branch release. Việc cô lập thay đổi giúp dễ review, chạy CI và loại bỏ branch sau khi kết thúc bài tập.

## 4. Tạo thay đổi có lỗi: điều kiện biên của tồn kho

Giả sử service có nhiệm vụ giữ chỗ số lượng hàng. Quy tắc nghiệp vụ là:

- Số lượng yêu cầu phải lớn hơn 0.
- Không được giữ chỗ nhiều hơn số lượng tồn kho.
- Được phép giữ chỗ đúng bằng số lượng tồn kho còn lại.

Phiên bản ban đầu có thể trông như sau:

```java
public final class InventoryService {

    public Reservation reserve(int requestedQuantity, int availableQuantity) {
        if (requestedQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Available quantity cannot be negative");
        }
        if (requestedQuantity > availableQuantity) {
            throw new InsufficientStockException();
        }
        return new Reservation(requestedQuantity);
    }
}
```

Để tạo lỗi có chủ đích trong branch thực hành, đổi điều kiện so sánh từ `>` thành `>=`:

```java
if (requestedQuantity >= availableQuantity) { // BUG: từ chối cả trường hợp vừa đủ tồn kho
    throw new InsufficientStockException();
}
```

Đây là lỗi off-by-one: khi `requestedQuantity` bằng `availableQuantity`, hệ thống từ chối một yêu cầu hợp lệ. Ví dụ yêu cầu 5 sản phẩm khi còn đúng 5 sản phẩm phải thành công, nhưng code lỗi lại ném `InsufficientStockException`.

### 4.1. Viết test hiện có nhưng chưa bao phủ biên

Giả sử test suite hiện tại có hai trường hợp:

```java
class InventoryServiceTest {

    private final InventoryService service = new InventoryService();

    @Test
    void reservesWhenRequestedQuantityIsBelowAvailableStock() {
        Reservation reservation = service.reserve(3, 5);

        assertEquals(3, reservation.quantity());
    }

    @Test
    void rejectsWhenRequestedQuantityExceedsAvailableStock() {
        assertThrows(
            InsufficientStockException.class,
            () -> service.reserve(6, 5)
        );
    }
}
```

Hai test này có thể pass dù lỗi `>=` vẫn tồn tại, vì chưa kiểm tra trường hợp bằng nhau. Đây là ví dụ về test suite chưa bao phủ một điều kiện biên quan trọng.

### 4.2. Chạy test sau khi tạo lỗi

```bash
./gradlew test
```

Nếu chỉ chạy các test hiện có, pipeline có thể vẫn xanh. Điều đó không chứng minh logic đúng; nó chỉ cho biết các trường hợp đã được kiểm tra đều pass. Ghi nhận kết quả này để so sánh khi bổ sung regression test.

## 5. Tạo commit và mở PR đầu tiên

Kiểm tra diff:

```bash
git diff --check
git diff
git status --short
```

Commit thay đổi lỗi có chủ đích:

```bash
git add src/main/java src/test/java
git commit -m "practice: add inventory reservation boundary change"
git push -u origin practice/inventory-boundary-bug
```

Điều chỉnh đường dẫn `git add` theo cấu trúc repository. Không dùng `git add .` nếu workspace có file khác ngoài bài tập.

Mở PR từ `practice/inventory-boundary-bug` vào `main`. Mô tả rõ đây là bài thực hành trên repository thử nghiệm và nêu quy tắc nghiệp vụ cần giữ. Ví dụ:

```markdown
## Mục tiêu
Thực hành theo dõi phản hồi continuous inspection cho một thay đổi Java.

## Thay đổi
- Điều chỉnh logic giữ chỗ tồn kho.
- Có chủ đích tạo lỗi điều kiện biên để quan sát phản hồi.

## Hành vi mong đợi
Yêu cầu bằng đúng số lượng tồn kho phải được chấp nhận.

## Cách kiểm thử
Gradle unit tests và các PR checks của repository.

## Lưu ý
Đây là thay đổi thực hành trên branch/repository thử nghiệm; chưa dùng để phát hành.
```

PR description phải giúp reviewer hiểu phạm vi và ý định. Không che giấu việc lỗi được tạo có chủ đích trong môi trường thực hành.

## 6. Theo dõi phản hồi đầu tiên trong PR

Sau khi mở PR, theo dõi từng check. Không chỉ nhìn tổng trạng thái xanh/đỏ.

| Check | Câu hỏi cần trả lời |
|---|---|
| Checkout/build | Runner có lấy đúng source SHA và build thành công không? |
| Unit tests | Test nào pass/fail? Assertion nào cho thấy lỗi? |
| Coverage | Report có được tạo và nhập đúng không? Phần mã mới đã được test chưa? |
| Static analysis | Có finding mới nào từ rule/profile đang bật không? |
| Quality gate | Điều kiện cụ thể nào đạt/không đạt? |
| PR review | Reviewer có phát hiện trường hợp nghiệp vụ chưa được test không? |
| Required checks | Tất cả check bắt buộc đã hoàn tất trên đúng commit chưa? |

### 6.1. Phân biệt ba loại phản hồi

**Test failure** cho biết một assertion không đạt hoặc test process gặp lỗi. Trong ví dụ này, nếu chưa có test bằng nhau, test suite có thể chưa phát hiện lỗi.

**Static analysis finding** là cảnh báo từ rule/analyzer, ví dụ code smell, security issue hoặc cấu trúc đáng xem xét. Static analyzer không nhất thiết hiểu được quy tắc tồn kho của ứng dụng, nên không thể giả định nó sẽ phát hiện lỗi `>=`.

**Quality gate failure** là kết quả một hoặc nhiều điều kiện gate không đạt. Gate có thể fail do coverage, issue severity, duplication hoặc metric khác. Gate không đồng nghĩa với test failure và cũng không nhất thiết là một finding đơn lẻ.

### 6.2. Xác minh kết quả gắn với đúng commit

Ghi lại:

- PR number/ID.
- Head commit SHA đang hiển thị trong PR.
- Commit SHA mà CI checkout.
- Pipeline/run ID và attempt.
- Scanner analysis task ID nếu có.
- Quality gate result của đúng task.

Nếu PR nhận commit mới trong lúc pipeline cũ đang chạy, kết quả cũ vẫn thuộc SHA cũ. Chờ check của head SHA mới; không dùng trạng thái của commit trước để approve revision hiện tại.

### 6.3. Đọc coverage đúng cách

Nếu gate kiểm tra coverage trên mã mới, xác minh JaCoCo XML hoặc report tương đương được tạo và scanner đã nhập. Coverage thấp có thể là tín hiệu test thiếu, nhưng cũng có thể do report path sai, bytecode/source mismatch hoặc baseline không đúng. Kiểm tra tính hợp lệ của report trước khi viết thêm test hoặc đổi threshold.

## 7. Bổ sung regression test để làm lộ lỗi

Sau khi quan sát PR đầu tiên, bổ sung test cho trường hợp số lượng yêu cầu bằng đúng số lượng tồn kho:

```java
@Test
void reservesWhenRequestedQuantityEqualsAvailableStock() {
    Reservation reservation = service.reserve(5, 5);

    assertEquals(5, reservation.quantity());
}
```

Chạy riêng test hoặc toàn bộ suite:

```bash
./gradlew test --tests '*InventoryServiceTest'
```

Với code lỗi dùng `>=`, test này sẽ thất bại vì `InsufficientStockException` được ném ra thay vì trả về reservation. Đây là bằng chứng cụ thể về lỗi logic.

### 7.1. Đọc failure output

Khi test fail, ghi nhận:

- Tên test thất bại.
- Expected behavior và actual behavior.
- Exception hoặc assertion message.
- Stack trace trỏ tới dòng code liên quan.
- Commit SHA đang được kiểm tra.

Không sửa test để chấp nhận hành vi sai. Test phải phản ánh quy tắc nghiệp vụ đã thống nhất.

### 7.2. Vì sao static analysis có thể không báo lỗi này?

Điều kiện `>=` là cú pháp Java hợp lệ và có thể phù hợp trong một số ngữ cảnh. Analyzer không biết mọi quy tắc nghiệp vụ của `InventoryService`. Vì vậy, lỗi chỉ được phát hiện khi có test hoặc review xác nhận điều kiện biên. Đây là lý do cần kết hợp static analysis với test design và human review.

## 8. Đọc quality gate và scanner feedback

Nếu pipeline có scanner, mở chi tiết analysis thay vì chỉ xem badge.

Ví dụ bảng kết quả giả định:

| Điều kiện | Threshold minh họa | Actual | Kết quả |
|---|---:|---:|---|
| New-code coverage | ≥ 80% | 72% | Fail |
| New-code duplication | ≤ 3% | 1,5% | Pass |
| New blocker issues | 0 | 0 | Pass |
| New critical issues | 0 | 0 | Pass |

Các ngưỡng trên chỉ để minh họa. Nếu coverage fail, kiểm tra report, phạm vi new code và test. Nếu duplication fail, xem clone locations và ý nghĩa nghiệp vụ. Nếu issue fail, mở rule, severity và code context.

Trong bài tập này, lỗi off-by-one có thể không tạo static finding. Nếu quality gate pass trong khi test chưa bao phủ trường hợp bằng nhau, điều đó cho thấy gate chỉ phản ánh những điều kiện đã cấu hình và dữ liệu được gửi. Reviewer vẫn phải đánh giá acceptance criteria và test gaps.

### 8.1. Nếu scanner không chạy do test fail

Một số pipeline đặt scanner sau test và dừng job khi test fail. Khi đó, PR sẽ hiển thị test failure trước; scanner chưa có kết quả mới. Không diễn giải trạng thái này là quality gate pass hoặc fail. Sửa test/code theo quy trình rồi để pipeline chạy lại.

### 8.2. Nếu scanner chạy độc lập

Một số pipeline tách test và static analysis thành job riêng. Scanner có thể hoàn tất dù test fail, nhưng coverage report có thể thiếu hoặc không hợp lệ. Phân biệt scanner execution status với quality gate result và kiểm tra report provenance.

## 9. Sửa lỗi bằng thay đổi nhỏ

Sau khi regression test chứng minh lỗi, sửa điều kiện:

```java
if (requestedQuantity > availableQuantity) {
    throw new InsufficientStockException();
}
```

Chỉ thay đổi toán tử từ `>=` thành `>`. Không cần viết lại toàn service để xử lý lỗi này.

Chạy lại test:

```bash
./gradlew test
```

Kết quả mong đợi:

- Yêu cầu nhỏ hơn tồn kho: pass.
- Yêu cầu bằng tồn kho: pass.
- Yêu cầu lớn hơn tồn kho: ném `InsufficientStockException` như mong đợi.
- Số lượng bằng 0 hoặc âm: bị từ chối theo contract.
- Số tồn kho âm: bị từ chối theo contract.

### 9.1. Kiểm tra diff sau khi sửa

```bash
git diff --check
git diff
git status --short
```

Đảm bảo diff chỉ chứa sửa lỗi và regression test liên quan. Nếu phát hiện thay đổi ngoài phạm vi, xác định nguồn gốc trước khi commit.

### 9.2. Commit bản sửa

```bash
git add src/main/java src/test/java
git commit -m "fix: allow reservation when stock exactly matches request"
git push
```

Push commit mới lên cùng branch PR. PR head SHA thay đổi, do đó các check bắt buộc cần chạy lại hoặc được xác nhận hợp lệ cho revision mới theo chính sách repository.

## 10. Theo dõi vòng phản hồi thứ hai

Sau khi push bản sửa:

1. Xác nhận PR hiển thị head SHA mới.
2. Chờ pipeline mới được tạo cho revision đó.
3. Kiểm tra build và toàn bộ unit tests.
4. Xác nhận regression test mới đã được thực thi.
5. Xác nhận coverage report được tạo từ build hiện tại.
6. Đọc scanner findings và quality gate của đúng analysis task.
7. Kiểm tra các review comment đã được trả lời.
8. Xem lại diff từ commit trước đến commit sửa lỗi.
9. Xác nhận required checks đều hoàn tất.

Nếu pipeline cũ hoàn tất sau pipeline mới, kết quả của nó vẫn gắn với SHA cũ. Không để trạng thái cũ ghi đè hoặc đại diện cho head mới.

### 10.1. So sánh trước và sau

| Bằng chứng | Trước khi sửa | Sau khi sửa |
|---|---|---|
| Source condition | `requestedQuantity >= availableQuantity` | `requestedQuantity > availableQuantity` |
| Test biên bằng nhau | Chưa có | Có regression test |
| Test result | Test hiện có có thể pass | Test biên và toàn suite pass |
| Coverage | Có thể thiếu nhánh/điều kiện biên | Report mới phản ánh test bổ sung |
| PR head SHA | Commit tạo lỗi | Commit sửa lỗi |
| Quality gate | Theo kết quả analysis trước sửa | Theo analysis task của commit mới |

Không tự khẳng định coverage hoặc gate chắc chắn pass sau khi sửa; đọc giá trị và trạng thái thực tế từ pipeline.

## 11. Reviewer nên phản hồi như thế nào?

Một review comment hữu ích mô tả hành vi, rủi ro và cách xác minh. Ví dụ:

> Khi `requestedQuantity` bằng `availableQuantity`, điều kiện `>=` vẫn ném `InsufficientStockException`. Theo quy tắc giữ chỗ, yêu cầu vừa đủ tồn kho phải thành công. Hãy đổi điều kiện để chỉ từ chối khi số lượng yêu cầu lớn hơn tồn kho và thêm test cho trường hợp bằng nhau.

Reviewer cần phân biệt:

- **Blocker/required change:** lỗi làm sai nghiệp vụ hoặc vi phạm policy bắt buộc.
- **Suggestion:** cải thiện readability không nhất thiết chặn merge.
- **Question:** cần tác giả giải thích contract hoặc assumption.
- **Accepted exception:** chỉ dùng khi có lý do và phê duyệt phù hợp.

Không yêu cầu tác giả sửa các finding đã được xác minh là false positive. Ngược lại, không hạ một lỗi nghiệp vụ rõ ràng thành suggestion chỉ để PR được merge nhanh.

## 12. Cấu hình CI tham khảo

Một GitHub Actions workflow đơn giản có thể chạy test và scanner trên PR:

```yaml
name: continuous-inspection

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout PR revision
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Run tests and coverage
        run: ./gradlew clean test jacocoTestReport

      - name: Run static analysis
        run: ./gradlew sonar
```

Đây là cấu hình minh họa. Cần pin action theo commit SHA nếu chính sách repository yêu cầu; dùng đúng JDK/Gradle version; cấu hình task graph để scanner chỉ chạy sau khi bytecode và report đã sẵn sàng; cung cấp token scanner theo trust policy của tổ chức. Không cấp secret có quyền cao cho mã PR không tin cậy. Một số scanner plugin dùng tên task khác hoặc yêu cầu bước riêng để chờ quality gate; hãy theo cấu hình thực tế.

### 12.1. Required checks và branch protection

Repository có thể yêu cầu các check như `verify` và quality gate status trước khi merge. Đảm bảo check gắn với đúng commit SHA, trạng thái pending/unknown không bị coi là pass và PR phải được review theo chính sách.

### 12.2. Chờ server xử lý analysis

Scanner upload thành công không nhất thiết đồng nghĩa quality gate đã được tính. Nếu server xử lý bất đồng bộ, CI cần chờ đúng analysis task ID đến trạng thái cuối rồi mới công bố gate. Không truy vấn một kết quả “latest” mơ hồ của project.

## 13. Ghi nhận kết quả thực hành

Sau khi hoàn tất, ghi lại các thông tin:

| Nội dung | Giá trị cần ghi |
|---|---|
| Repository/PR | Tên repository và PR ID |
| Base SHA | Commit nền trước khi tạo branch |
| Bug commit SHA | Commit chứa điều kiện `>=` |
| Fix commit SHA | Commit đổi điều kiện thành `>` |
| Regression test | Tên test cho trường hợp bằng tồn kho |
| CI run IDs | Các lần pipeline chạy trước/sau sửa |
| Test feedback | Test nào fail và thông báo gì |
| Scanner task IDs | Task phân tích tương ứng nếu có |
| Quality gate | Điều kiện pass/fail trước và sau |
| Review feedback | Comment chính và cách xử lý |
| Kết luận | Bằng chứng xác nhận lỗi đã được sửa |

Không ghi token, secret hoặc dữ liệu khách hàng vào báo cáo thực hành. Dùng SHA/run IDs và kết quả kỹ thuật cần thiết.

## 14. Bài tập mở rộng

Sau bài chính, có thể thực hiện các biến thể trên branch/repository thử nghiệm:

### Bài tập A: thiếu test nhưng code chưa có bug rõ

Thêm một nhánh nghiệp vụ hợp lệ nhưng không thêm test. Quan sát coverage/new-code gate nếu project có cấu hình tương ứng. Sau đó viết test có assertion cho hành vi và so sánh report.

### Bài tập B: tạo duplication có kiểm soát

Thêm hai đoạn mapping tương tự trong hai method. Quan sát scanner có phát hiện clone theo rule/profile hiện tại không. Review xem có nên trích xuất abstraction hay hai đoạn có vòng đời nghiệp vụ khác nhau.

### Bài tập C: tạo complexity tăng

Thêm một số nhánh điều kiện vào method trong sandbox. Xem metric complexity và rule threshold. Refactor theo trách nhiệm, giữ test behavior và so sánh metric trước/sau.

### Bài tập D: quan sát stale check

Tạo commit mới trong khi pipeline cũ còn chạy. Ghi lại SHA của mỗi run và xác nhận kết quả cũ không được dùng làm trạng thái của PR head mới.

### Bài tập E: kiểm tra false positive

Chọn một finding trong sandbox, đọc rule và code context. Nếu xác minh không áp dụng, ghi lý do và dùng quy trình adjudication/exclusion hẹp theo policy; không tắt rule toàn project.

## 15. Tiêu chí hoàn thành bài thực hành

- [ ] Baseline branch và commit SHA được ghi nhận.
- [ ] Đã tạo branch riêng cho bài tập.
- [ ] Đã tạo thay đổi off-by-one có chủ đích trong code thử nghiệm.
- [ ] Đã xác định test hiện có chưa kiểm tra trường hợp bằng tồn kho.
- [ ] Đã commit và mở PR với mô tả rõ ràng.
- [ ] Đã đọc trạng thái build/test/scanner/gate thay vì chỉ nhìn tổng màu.
- [ ] Đã ghi PR head SHA và run/task IDs.
- [ ] Đã thêm regression test cho trường hợp biên.
- [ ] Đã quan sát test thất bại trên code lỗi.
- [ ] Đã sửa điều kiện và giữ nguyên contract nghiệp vụ.
- [ ] Đã chạy lại toàn bộ test suite.
- [ ] Đã push commit sửa lỗi và xác minh pipeline chạy trên SHA mới.
- [ ] Đã đọc scanner report và quality gate của đúng analysis task nếu có.
- [ ] Reviewer feedback đã được trả lời và phân loại.
- [ ] Required checks đạt và bằng chứng cuối cùng được ghi nhận.
- [ ] Branch thực hành được đóng/xóa theo quy trình sau khi hoàn tất.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Pull request (PR) | Yêu cầu tích hợp thay đổi từ source branch vào target branch |
| Regression test | Test ngăn lỗi đã phát hiện quay trở lại |
| Off-by-one error | Lỗi do điều kiện biên hoặc sai lệch một đơn vị |
| CI check | Một bước kiểm tra được thực thi tự động trên commit/PR |
| Static analysis | Phân tích source/bytecode theo rule mà không cần chạy toàn bộ ứng dụng |
| Quality profile | Tập rule và tham số áp dụng cho project/ngôn ngữ |
| Quality gate | Tập điều kiện đánh giá kết quả chất lượng |
| New-code coverage | Coverage trong phạm vi mã mới theo baseline của công cụ |
| Analysis task | Tác vụ server xử lý report scanner |
| Head SHA | Commit hiện tại trên nhánh nguồn của PR |
| Required status check | Check bắt buộc phải đạt trước khi merge |
| Human review | Đánh giá của reviewer về hành vi, thiết kế và rủi ro |

Bài thực hành kết thúc khi người học đã tạo một thay đổi có lỗi trong branch thử nghiệm, mở PR, theo dõi feedback theo đúng commit, bổ sung regression test, sửa nguyên nhân và xác minh lại toàn bộ check. Test chứng minh hành vi nghiệp vụ; scanner cung cấp findings và measures trong phạm vi rule/profile; quality gate áp dụng các điều kiện đã cấu hình; reviewer đánh giá những điều công cụ không thể tự kết luận. Khi phân biệt rõ các nguồn phản hồi và lưu lại bằng chứng trước/sau, nhóm có thể dùng PR như một vòng lặp continuous inspection thực sự thay vì chỉ xem CI là một đèn xanh hoặc đỏ.
