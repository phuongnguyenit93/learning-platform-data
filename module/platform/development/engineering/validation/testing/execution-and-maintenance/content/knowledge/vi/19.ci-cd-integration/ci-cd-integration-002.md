# Chạy theo pull request, nhánh chính, lịch hoặc yêu cầu thủ công

Một pipeline CI/CD có thể được khởi chạy bởi nhiều sự kiện trong vòng đời phát triển phần mềm. Pull request (PR) cần phản hồi nhanh trước khi hợp nhất; nhánh chính cần được kiểm tra sau mỗi lần cập nhật; lịch định kỳ giúp phát hiện vấn đề không xuất hiện trong các thay đổi hằng ngày; còn yêu cầu thủ công hỗ trợ điều tra, chạy lại hoặc thực hiện một tác vụ có chủ đích. Mỗi loại kích hoạt có thời điểm, phạm vi và mức độ tin cậy khác nhau.

Trong hoạt động tổ chức và vận hành kiểm thử, cấu hình trigger phải gắn với mục tiêu kiểm tra, dữ liệu, môi trường, bằng chứng và cách xử lý kết quả. Một pipeline tốt cho biết vì sao nó chạy, đang kiểm tra commit nào, dùng cấu hình nào và ai có thể sử dụng kết quả để quyết định hợp nhất hoặc phát hành.

## 1. Bốn cách kích hoạt thường gặp

| Trigger | Thời điểm chạy | Mục đích chính | Phạm vi kiểm tra phù hợp |
|---|---|---|---|
| Pull request | Khi PR được mở, cập nhật hoặc mở lại | Phản hồi trước khi hợp nhất thay đổi | Lint, build, unit test, integration test trọng yếu, kiểm tra bảo mật và chất lượng nhanh |
| Nhánh chính | Khi có commit hoặc merge vào nhánh chính | Xác nhận trạng thái tích hợp của sản phẩm | Toàn bộ test cần thiết, kiểm thử hồi quy, build artifact và bước chuẩn bị phát hành |
| Lịch định kỳ | Theo cron hoặc lịch do nền tảng quản lý | Tìm lỗi theo thời gian, dữ liệu, môi trường hoặc tương tác lâu dài | Regression suite mở rộng, kiểm thử tương thích, kiểm tra phụ thuộc và tác vụ bảo trì |
| Thủ công | Khi người dùng có quyền yêu cầu chạy | Điều tra, xác minh có mục tiêu hoặc vận hành có kiểm soát | Test suite, môi trường, phiên bản hoặc tác vụ được chọn qua đầu vào đã kiểm tra |

Các trigger có thể chạy cùng một workflow nhưng không nhất thiết phải chạy cùng một tập test. Cần chọn phạm vi dựa trên thời gian phản hồi, chi phí tài nguyên và mức rủi ro của thay đổi.

## 2. Chạy kiểm thử theo pull request

PR là điểm kiểm soát trước khi thay đổi được hợp nhất vào nhánh đích. Pipeline thường bắt đầu khi PR được mở, có commit mới hoặc được mở lại. Một số nền tảng còn hỗ trợ chạy khi PR chuyển sang trạng thái sẵn sàng review hoặc khi nhãn, trạng thái hay cuộc thảo luận thay đổi.

Một luồng PR thực tế thường gồm:

1. Lấy đúng commit của PR và thông tin nhánh đích.
2. Cài đặt dependency theo lockfile và dựng môi trường nhất quán.
3. Chạy kiểm tra tĩnh, build và nhóm test phản hồi nhanh.
4. Chạy các integration test cần thiết để kiểm tra hợp đồng giữa thành phần.
5. Thu thập log, báo cáo, coverage và artifact có liên quan.
6. Trả trạng thái thành công hoặc thất bại về PR để người review và quy tắc bảo vệ nhánh sử dụng.

PR nên có phản hồi đủ nhanh để người viết thay đổi có thể xử lý lỗi trong cùng vòng review. Nếu regression suite lớn mất nhiều thời gian, có thể chạy tập smoke hoặc test theo vùng ảnh hưởng ở PR, sau đó chạy suite rộng hơn khi merge vào nhánh chính hoặc theo lịch. Việc chọn lọc phải có cơ sở: test quan trọng không được bỏ qua chỉ vì bộ lọc đường dẫn hoặc nhãn cấu hình sai.

**Các điểm cần chú ý khi chạy PR:**

- Xác định rõ pipeline kiểm tra commit của nhánh nguồn, merge commit tạm thời hay trạng thái hợp nhất giả lập. Kết quả từ các kiểu checkout khác nhau có ý nghĩa khác nhau.
- Khi PR được cập nhật, kết quả cũ phải được gắn với commit cũ; không dùng trạng thái đạt trước đó để đại diện cho commit mới.
- PR từ fork thường bị giới hạn quyền truy cập secret và token. Không cấp quyền ghi hoặc thông tin nhạy cảm cho mã chưa được tin cậy.
- Tránh chạy hai workflow tương đương cho cùng một PR nếu không có lý do. Ví dụ, một cấu hình vừa chạy `pull_request` vừa chạy `push` cho nhánh nguồn có thể tạo hai pipeline tốn tài nguyên.
- Các kiểm tra bắt buộc cần có tên trạng thái ổn định. Nếu workflow bị bỏ qua do lọc nhánh hoặc đường dẫn, trạng thái bắt buộc có thể không được tạo và PR bị chặn dù không có test nào thất bại.

Không nên dùng sự kiện dành cho ngữ cảnh tin cậy cao như `pull_request_target` để checkout và thực thi mã của PR chưa tin cậy với quyền ghi hoặc secret của repository. Nếu cần thao tác có quyền cao, hãy tách riêng phần xử lý metadata an toàn và phần thực thi mã PR trong môi trường hạn chế.

## 3. Chạy khi nhánh chính thay đổi

Nhánh chính là nơi tích hợp các thay đổi đã qua bước kiểm soát PR. Trigger `push` vào nhánh chính giúp xác minh trạng thái thực tế sau khi hợp nhất, vì kết quả của từng PR riêng lẻ chưa chắc phản ánh được tương tác giữa nhiều thay đổi.

Pipeline sau merge thường thực hiện build có thể phát hành, chạy regression suite phù hợp, tạo báo cáo và lưu artifact gắn với commit. Nếu quy trình có phát hành liên tục, kết quả kiểm thử của đúng artifact đó cần được liên kết với bước triển khai tiếp theo. Tránh build lại một artifact khác sau khi kiểm thử rồi mặc định rằng kết quả cũ vẫn áp dụng.

Nên cấu hình nhánh chính được bảo vệ bằng các điều kiện rõ ràng, ví dụ:

- PR phải được review theo chính sách của nhóm.
- Các status check bắt buộc phải đạt trên commit mới nhất.
- Không cho phép merge khi test hoặc kiểm tra chất lượng quan trọng đang thất bại.
- Chỉ tài khoản hoặc quy trình được cấp quyền mới được thay đổi quy tắc bảo vệ nhánh.

Với repository có nhiều nhánh ổn định, cần khai báo rõ nhánh nào được coi là nhánh chính hoặc nhánh phát hành. Không giả định mọi dự án đều dùng tên `main`; một số dự án có thể dùng tên khác hoặc nhiều nhánh được bảo trì song song.

## 4. Chạy theo lịch định kỳ

Lịch định kỳ giúp phát hiện vấn đề mà trigger theo commit không dễ nhận ra: dependency thay đổi ở upstream, chứng thư sắp hết hạn, dữ liệu kiểm thử tích lũy, rò rỉ tài nguyên, test không ổn định hoặc khác biệt theo thời gian. Một lịch có ích cần nêu rõ câu hỏi mà lần chạy đó phải trả lời.

Ví dụ về các lịch phù hợp:

| Tần suất | Ví dụ mục tiêu | Lưu ý vận hành |
|---|---|---|
| Hằng đêm | Chạy regression suite rộng trên môi trường kiểm thử | Theo dõi thời lượng, tải hệ thống và dữ liệu cần reset |
| Hằng tuần | Kiểm tra tương thích với dependency hoặc runtime mới | Ghi lại phiên bản được kiểm tra và thay đổi upstream |
| Trước kỳ phát hành | Chạy bộ test dài, kiểm thử nâng cấp và khôi phục | Đảm bảo môi trường gần với cấu hình phát hành |
| Theo giờ hoặc nhiều lần trong ngày | Smoke test dịch vụ đang chạy | Giới hạn tần suất, tránh tạo tải hoặc cảnh báo giả |

Lịch cron thường dùng múi giờ UTC trên nền tảng CI. Cần xác nhận múi giờ thực tế, nhất là khi nhóm vận hành theo giờ địa phương hoặc có thay đổi giờ mùa hè ở một số khu vực. Ví dụ `17 2 * * 1-5` biểu thị 02:17 UTC từ thứ Hai đến thứ Sáu nếu nền tảng diễn giải cron theo UTC.

Một số nền tảng có thể trì hoãn lịch khi hệ thống quá tải; lịch không phải cam kết rằng job sẽ bắt đầu chính xác đến từng phút. Với GitHub Actions, workflow theo `schedule` chạy trên phiên bản workflow ở nhánh mặc định. Vì vậy, cần đưa cấu hình lịch lên nhánh mặc định và kiểm tra quyền, runner cùng dependency của job định kỳ.

Lịch định kỳ cần có chủ sở hữu và cách xử lý khi thất bại. Nếu môi trường kiểm thử được dùng chung, hãy tránh để hai lịch dài cùng sửa một bộ dữ liệu. Dùng lock hoặc cơ chế giới hạn concurrency khi một tài nguyên chỉ có thể được kiểm tra bởi một run tại một thời điểm.

## 5. Chạy theo yêu cầu thủ công

Trigger thủ công phù hợp khi cần chạy lại một suite, kiểm tra một phiên bản cụ thể, xác minh sau khi sửa môi trường hoặc yêu cầu một tác vụ vận hành có kiểm soát. Người yêu cầu có thể chọn nhánh, suite, môi trường hoặc phạm vi kiểm tra tùy nền tảng.

Đầu vào thủ công cần được thiết kế như một giao diện vận hành:

- Chỉ cung cấp lựa chọn hợp lệ, ví dụ `smoke`, `regression` hoặc `security` thay vì nhận một chuỗi lệnh tùy ý.
- Có giá trị mặc định an toàn và mô tả rõ tác động của từng lựa chọn.
- Kiểm tra đầu vào trước khi dùng trong shell, truy vấn hoặc đường dẫn.
- Ghi nhận người yêu cầu, thời điểm, nhánh, commit, suite và môi trường đã chọn.
- Giới hạn quyền chạy trên môi trường nhạy cảm; yêu cầu phê duyệt khi tác vụ có thể thay đổi dữ liệu hoặc triển khai.
- Đảm bảo job có thể chạy lại mà không gây trùng dữ liệu hoặc tạo tác động ngoài dự kiến.

Chạy thủ công không tự động làm cho một hành động trở nên an toàn. Nút “Run” chỉ là cơ chế kích hoạt; quyền truy cập, phê duyệt môi trường, kiểm tra đầu vào và quy trình audit vẫn phải được cấu hình riêng. Với tác vụ triển khai hoặc thay đổi dữ liệu, cần phân biệt quyền yêu cầu chạy với quyền phê duyệt và quyền thực thi.

## 6. Ví dụ cấu hình kết hợp bốn trigger

Ví dụ sau dùng GitHub Actions để minh họa cách một workflow có thể phản hồi với PR, commit vào `main`, lịch định kỳ và yêu cầu thủ công. Đây là cấu hình minh họa; tên lệnh, phiên bản runtime, dependency và suite phải được điều chỉnh theo repository thực tế.

```yaml
name: CI

on:
  pull_request:
    branches: [main]
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main]
  schedule:
    - cron: '17 2 * * 1-5'
  workflow_dispatch:
    inputs:
      suite:
        description: Test suite cần chạy
        required: true
        type: choice
        options:
          - smoke
          - regression
        default: smoke

permissions:
  contents: read

concurrency:
  group: ci-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Run selected suite
        env:
          TEST_SUITE: ${{ github.event_name == 'workflow_dispatch' && inputs.suite || 'regression' }}
        run: |
          if [ "$TEST_SUITE" = "smoke" ]; then
            pytest -m smoke
          else
            pytest
          fi

      - name: Upload test report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-report-${{ github.run_id }}-${{ github.run_attempt }}
          path: reports/
          if-no-files-found: ignore
```

Trong ví dụ:

- `pull_request.branches` lọc theo nhánh đích của PR, ở đây là `main`.
- `push.branches` chỉ chạy khi có push vào `main`.
- `schedule` chạy theo cron đã khai báo; trên GitHub Actions lịch được tính theo UTC.
- `workflow_dispatch` cung cấp lựa chọn suite cho lần chạy thủ công.
- Các lần chạy PR mới hơn trong cùng nhóm có thể hủy lần chạy PR cũ nhờ `concurrency`. Cấu hình này không tự hủy các lần chạy của nhánh chính hoặc lịch.
- Bước upload chạy với `if: always()` để cố gắng lưu báo cáo kể cả khi bước test thất bại. Artifact chỉ tồn tại nếu đường dẫn báo cáo được tạo và runner có thể tải lên.

Ví dụ dùng `regression` làm mặc định cho PR, push và lịch; lần chạy thủ công dùng suite do người yêu cầu chọn. Cần bảo đảm marker `smoke` tồn tại và có ý nghĩa trong cấu hình pytest của dự án. Nếu repository không có marker đó, thay bằng lệnh suite tương ứng.

## 7. Chọn phạm vi test và môi trường theo trigger

Không phải mọi trigger đều cần cùng một ma trận kiểm thử. Có thể thiết kế ma trận tham khảo sau:

| Trigger | Mức kiểm tra | Môi trường | Kết quả cần cung cấp |
|---|---|---|---|
| PR | Lint, build, unit và integration test trọng yếu | Runner cô lập, dữ liệu riêng cho run | Status check, log lỗi, báo cáo nhanh |
| Nhánh chính | Regression suite và build artifact | Môi trường tích hợp ổn định | Trạng thái commit, artifact, báo cáo và liên kết build |
| Lịch | Regression mở rộng, tương thích, kiểm tra độ bền | Môi trường kiểm thử được quản lý | Xu hướng, lịch sử lỗi, thời lượng và cảnh báo có chủ sở hữu |
| Thủ công | Suite hoặc kiểm tra được chọn | Môi trường được phép theo quyền người chạy | Thông tin người yêu cầu, đầu vào, commit và kết quả |

Khi chia suite, cần xác định nhóm test nào bắt buộc để bảo vệ merge hoặc phát hành. Các test bị loại khỏi PR phải có đường chạy thay thế, chẳng hạn chạy trên nhánh chính hoặc theo lịch với SLA xử lý rõ ràng. Một lỗi bảo mật hoặc lỗi hồi quy nghiêm trọng không nên chờ đến lịch hằng đêm nếu thay đổi đã có thể ảnh hưởng người dùng.

Với dữ liệu test, tạo namespace hoặc bộ dữ liệu riêng cho mỗi run khi có thể. Nếu nhiều workflow cùng dùng môi trường tích hợp, hãy kiểm soát việc reset, migration và dọn dữ liệu. Lưu ý rằng hủy workflow không đảm bảo mọi tiến trình con hoặc tài nguyên ngoài runner tự được dọn; cần teardown có timeout và cơ chế thu hồi tài nguyên bị bỏ lại.

## 8. Quản lý concurrency, retry và chạy lại

Nhiều trigger có thể xuất hiện gần nhau. Ví dụ, một PR được merge tạo ra push vào nhánh chính trong lúc lịch regression bắt đầu. Nếu cả hai chạy trên cùng môi trường, chúng có thể tranh chấp dữ liệu hoặc làm kết quả không thể diễn giải.

Các quyết định cần được ghi rõ:

- **Cho phép chạy đồng thời:** Phù hợp khi mỗi run có runner, dữ liệu và tài nguyên độc lập.
- **Hủy run cũ:** Phù hợp với PR liên tục được cập nhật, khi chỉ cần kết quả của commit mới nhất. Không áp dụng tùy tiện cho tác vụ triển khai hoặc tác vụ có side effect.
- **Xếp hàng hoặc khóa:** Phù hợp khi môi trường chỉ hỗ trợ một run tại một thời điểm. Khóa cần có thời hạn và cơ chế giải phóng khi run thất bại.
- **Retry:** Chỉ retry lỗi tạm thời có phân loại, có giới hạn số lần và lưu kết quả từng lần. Retry không được che giấu flaky test hoặc biến một lần đạt sau nhiều lần thất bại thành bằng chứng ổn định.
- **Re-run:** Khi chạy lại, ghi nhận run attempt và giữ liên kết tới lần chạy ban đầu để có thể so sánh log, artifact và điều kiện thực thi.

Đối với test flaky, lưu tỷ lệ thất bại, seed, worker, thời gian và cấu hình. Nếu tạm cách ly test để tránh chặn luồng làm việc, phải có defect, người phụ trách và thời hạn đưa test trở lại. Kết quả pipeline cần phân biệt test đạt, test thất bại, test bị bỏ qua và test không chạy được do hạ tầng.

## 9. Bảo mật và quyền thực thi

Pipeline được kích hoạt từ PR, lịch hoặc thao tác thủ công có thể chạy mã và truy cập tài nguyên. Phạm vi quyền nên theo nguyên tắc tối thiểu:

- Chỉ cấp quyền đọc repository cho job kiểm thử thông thường nếu không cần quyền cao hơn.
- Không đưa secret của môi trường phát hành vào job chạy mã PR chưa tin cậy.
- Dùng secret store hoặc cơ chế danh tính ngắn hạn của nền tảng; tránh ghi token vào log hoặc artifact.
- Kiểm tra đầu vào thủ công trước khi đưa vào shell, SQL, URL hoặc đường dẫn.
- Dùng environment protection hoặc cơ chế phê duyệt tương đương cho triển khai và thao tác nhạy cảm.
- Ghi lại ai yêu cầu, ai phê duyệt, commit nào được chạy và job nào đã thực hiện thay đổi.

Nếu job cần truy cập cloud, ưu tiên danh tính ngắn hạn và quyền giới hạn theo repository, nhánh hoặc môi trường. Không dùng cùng một credential quản trị cho mọi loại trigger.

## 10. Theo dõi kết quả và xử lý thất bại

Một pipeline có giá trị vận hành cần trả lời được: trigger nào khởi chạy, commit nào được kiểm tra, suite nào đã chạy, môi trường nào được sử dụng, test nào thất bại và artifact nằm ở đâu.

Nên lưu tối thiểu:

- Workflow/run ID, attempt, event/trigger, người yêu cầu nếu có và thời điểm bắt đầu.
- Commit SHA, nhánh nguồn/đích và phiên bản workflow.
- Runner, hệ điều hành, runtime, dependency lockfile và thông tin môi trường cần thiết.
- Danh sách test được chọn, số test đạt/thất bại/bỏ qua, thời lượng và retry.
- Log, stack trace, báo cáo, coverage và artifact có thời hạn lưu phù hợp.
- Defect hoặc incident liên quan, chủ sở hữu và trạng thái xử lý.

Khi pipeline thất bại, phân loại nguyên nhân trước khi quyết định hành động:

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi sản phẩm hoặc test | Assertion sai, build lỗi, regression | Chặn merge/phát hành theo chính sách; mở defect và gắn commit liên quan |
| Lỗi cấu hình pipeline | Sai biến, thiếu dependency, trigger lọc nhầm | Sửa workflow, xác minh lại trên từng loại trigger bị ảnh hưởng |
| Lỗi hạ tầng | Runner hết tài nguyên, dịch vụ kiểm thử không sẵn sàng | Thu thập log hạ tầng, khôi phục môi trường và chạy lại có kiểm soát |
| Lỗi dữ liệu hoặc phụ thuộc ngoài | Dữ liệu bẩn, API ngoài gián đoạn, giới hạn tốc độ | Ghi nhận trạng thái phụ thuộc, làm mới dữ liệu hoặc dùng dịch vụ giả lập phù hợp |
| Test không ổn định | Chỉ thất bại theo thứ tự, thời gian hoặc worker | Bảo toàn seed/log, tái hiện và xử lý như defect flaky test |

Không nên đánh dấu pipeline thành công chỉ vì job kết thúc mà không có test nào thực sự chạy. Cần phân biệt rõ `success`, `failure`, `cancelled`, `skipped` và `neutral` theo khả năng của nền tảng. Một workflow chạy theo lịch nhưng bị bỏ qua do điều kiện nhánh không thể được xem là đã kiểm tra regression.

## 11. Checklist thiết kế trigger CI/CD

- [ ] Mỗi trigger có mục đích, phạm vi test và chủ sở hữu rõ ràng.
- [ ] PR kiểm tra đúng commit và cập nhật status check cho commit mới nhất.
- [ ] Nhánh chính chạy kiểm tra tích hợp sau merge và lưu artifact gắn với commit.
- [ ] Lịch định kỳ có múi giờ, tần suất, giới hạn concurrency và chính sách xử lý thất bại.
- [ ] Trigger thủ công có đầu vào hợp lệ, mặc định an toàn và ghi nhận người yêu cầu.
- [ ] Quyền truy cập và secret được giới hạn theo loại trigger và môi trường.
- [ ] Bộ lọc nhánh/đường dẫn không làm thiếu status check bắt buộc.
- [ ] Dữ liệu và tài nguyên được cô lập hoặc khóa khi nhiều workflow chạy cùng lúc.
- [ ] Retry, hủy và re-run có giới hạn, có lý do và giữ lại bằng chứng.
- [ ] Log, báo cáo và artifact có định danh run, commit và thời hạn lưu phù hợp.
- [ ] Kết quả thất bại, bỏ qua và lỗi hạ tầng được phân biệt trong báo cáo.

## Kết luận

Pull request, nhánh chính, lịch định kỳ và yêu cầu thủ công phục vụ các điểm kiểm soát khác nhau trong vòng đời phần mềm. PR cung cấp phản hồi trước khi hợp nhất; nhánh chính xác nhận trạng thái sau tích hợp; lịch tìm vấn đề theo thời gian và môi trường; thao tác thủ công hỗ trợ kiểm tra có mục tiêu. Khi thiết kế trigger, cần đồng thời xác định phạm vi test, dữ liệu, quyền, concurrency, bằng chứng và cách xử lý thất bại. Nhờ đó, mỗi lần chạy CI/CD có thể giải thích được, tái lập và truy vết tới đúng thay đổi hoặc yêu cầu đã khởi chạy nó.
