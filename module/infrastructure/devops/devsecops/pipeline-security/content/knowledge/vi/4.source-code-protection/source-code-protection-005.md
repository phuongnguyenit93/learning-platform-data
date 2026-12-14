# Điều kiện kiểm tra bắt buộc và nhận diện đúng nguồn gửi trạng thái

## Vì sao trạng thái kiểm tra là một ranh giới bảo mật

Trước khi một thay đổi mã nguồn được hợp nhất, nhóm phát triển thường yêu cầu pipeline chạy kiểm thử, phân tích mã, quét dependency, kiểm tra cấu hình và đánh giá chính sách bảo mật. Kết quả được hiển thị dưới dạng status hoặc check trên commit/pull request. Một trạng thái màu xanh thường được hiểu là thay đổi đã đáp ứng điều kiện để merge.

Trạng thái đó thực chất là một tuyên bố do tài khoản hoặc hệ thống tích hợp gửi lên nền tảng quản lý mã nguồn. Nếu nền tảng chỉ kiểm tra tên check và trạng thái success mà không xác minh đúng nguồn gửi, một tác nhân có quyền ghi trạng thái có thể giả mạo kết quả. Một check có tên giống check bảo mật có thể được tạo bởi ứng dụng khác, workflow không đáng tin hoặc lần chạy gắn với commit khác. Quy tắc bảo vệ nhánh khi đó có thể hiển thị màu xanh dù kiểm tra thực sự chưa diễn ra.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, điều kiện kiểm tra bắt buộc là security gate nằm giữa thay đổi mã nguồn và quyền hợp nhất. Gate phải ràng buộc kết quả với đúng commit, đúng repository, đúng workflow hoặc ứng dụng CI được tin cậy, đúng loại kiểm tra và đúng chính sách. Việc nhận diện nguồn gửi trạng thái cũng là một phần của đặc quyền tối thiểu: chỉ danh tính CI được chỉ định mới có quyền báo cáo kết quả mà quy trình merge dựa vào.

Sau bài học này, người đọc có thể:

- Giải thích vai trò của required status checks và check runs trong bảo vệ nhánh.
- Phân biệt commit status, check run, check suite và kết quả workflow.
- Xác định nguồn phát trạng thái và ràng buộc check với đúng ứng dụng, commit SHA và repository.
- Nhận diện check spoofing, tên check trùng lặp, trạng thái cũ và kết quả gắn nhầm commit.
- Thiết kế gate fail-closed, kiểm soát quyền ghi trạng thái và bảo vệ workflow tạo ra kết quả.
- Kiểm toán việc cấu hình, thực thi, bỏ qua và phê duyệt ngoại lệ cho required checks.

## 1. Status check xác nhận điều gì?

Một status check là tín hiệu cho biết quy trình kiểm tra đã chạy và báo kết quả đối với một commit cụ thể. Các ví dụ thường gặp gồm:

- Unit test và integration test.
- Lint, format và kiểm tra kiểu dữ liệu.
- Static Application Security Testing (SAST).
- Software Composition Analysis (SCA) và kiểm tra license.
- Quét secret, cấu hình IaC và container image.
- Kiểm tra policy cho workflow, manifest, branch và release.
- Kiểm tra build provenance, chữ ký và yêu cầu phê duyệt.

Một trạng thái success chỉ có ý nghĩa khi biết rõ **ai gửi, gửi cho commit nào, check nào đã chạy, dùng cấu hình nào và kết quả có được tạo từ dữ liệu đáng tin hay không**. Trạng thái xanh không tự chứng minh mã an toàn, không chứng minh artifact đã được ký và không thay thế việc xác minh nguồn gốc bản dựng. Nó chỉ là một phần bằng chứng trong quyết định merge.

Hãy phân biệt ba đối tượng:

| Đối tượng | Ý nghĩa | Câu hỏi cần kiểm tra |
|---|---|---|
| Commit status | Trạng thái gắn với commit SHA và context, ví dụ ci/unit-tests | Context nào được cập nhật, ứng dụng/danh tính nào gửi, SHA nào nhận trạng thái? |
| Check run | Một lần chạy kiểm tra do ứng dụng tích hợp tạo, có tên, trạng thái và kết luận | App nào tạo check, check run thuộc repository và SHA nào, kết luận là gì? |
| Check suite/workflow run | Nhóm check hoặc lần chạy workflow bao gồm nhiều job | Workflow nào được thực thi, phiên bản cấu hình nào, các job bắt buộc có hoàn tất không? |

Trong GitHub, commit statuses và Checks API là hai cơ chế liên quan nhưng khác nhau. Commit status thường được nhận diện qua context; check run có tên, trạng thái, kết luận và liên kết với GitHub App tạo nó. GitHub Actions cũng hiển thị các job dưới dạng check runs. Nền tảng khác có thể dùng thuật ngữ và mô hình API khác, vì vậy khi tích hợp cần xác định chính xác đối tượng mà branch protection đang đánh giá.

Status/check gắn với **commit SHA cụ thể**, không phải một nhánh trừu tượng. Một lần chạy thành công cho commit A không tự động hợp lệ cho commit B, kể cả khi hai commit thuộc cùng pull request hoặc cùng tên nhánh. Khi pull request có commit mới, các điều kiện bắt buộc phải được đánh giá lại theo chính sách của nền tảng và cấu hình branch protection.

## 2. Required status checks và điều kiện merge

Required status checks là danh sách kết quả mà nền tảng phải nhận được trước khi cho phép merge vào nhánh được bảo vệ. Một chính sách có thể yêu cầu kiểm thử, quét bảo mật và một check tổng hợp. Các check này cần có tên ổn định, chủ sở hữu rõ ràng và quy tắc thành công được định nghĩa trước.

Ví dụ về bộ kiểm tra cần thiết:

| Check bắt buộc | Phạm vi xác minh | Điều kiện đạt |
|---|---|---|
| source-policy / workflow-review | Thay đổi workflow, script build và policy | Thay đổi nhạy cảm có review đúng owner |
| quality / unit-tests | Kiểm thử đơn vị trên commit ứng viên | Tất cả test bắt buộc hoàn tất thành công |
| security / sast | Phân tích mã nguồn | Không có phát hiện vượt ngưỡng chặn theo policy |
| security / dependency-review | Dependency trực tiếp và bắc cầu | Nguồn và thay đổi dependency được chấp thuận |
| pipeline / required-gate | Tổng hợp các điều kiện bắt buộc | Tất cả kết quả cần thiết hợp lệ trên cùng commit |

Không nên yêu cầu quá nhiều check trùng lặp hoặc không có người chịu trách nhiệm. Danh sách required checks cần thể hiện những điều kiện thực sự có thể ngăn thay đổi nguy hiểm được merge. Một check chỉ mang tính thông tin nên được phân biệt với check có quyền chặn merge.

### Chính sách strict và loose

Một số nền tảng, trong đó có GitHub branch protection, cung cấp lựa chọn yêu cầu nhánh pull request phải cập nhật với nhánh đích trước khi merge (strict) hoặc cho phép merge khi các check của commit hiện tại đạt dù nhánh đã chậm hơn nhánh đích (loose).

- **Strict:** yêu cầu cập nhật với nhánh cơ sở rồi chạy lại check trên commit mới nhất. Cách này giảm rủi ro merge thay đổi đã kiểm tra vào trạng thái code khác, nhưng có thể khiến check phải chạy lại khi nhánh cơ sở thay đổi thường xuyên.
- **Loose:** cho phép merge khi check của nhánh pull request đạt mà không nhất thiết phải cập nhật với nhánh cơ sở. Cách này giảm số lần chạy lại, nhưng có thể đưa thay đổi vào trạng thái tích hợp chưa được kiểm thử.
- **Merge queue:** khi nền tảng hỗ trợ, có thể kiểm tra commit hoặc merge group mà hệ thống xếp hàng dự kiến hợp nhất. Workflow phải lắng nghe đúng sự kiện của merge queue, chẳng hạn merge_group trong GitHub Actions, để các check bắt buộc chạy trên ứng viên tích hợp đó.

Chính sách cần phù hợp với tốc độ thay đổi và mức độ rủi ro của repository. Dù chọn cơ chế nào, check phải xác nhận đúng commit sẽ được merge hoặc đúng merge group mà nền tảng đang đánh giá.

## 3. Nhận diện đúng nguồn gửi trạng thái

Đây là điểm kiểm soát cốt lõi. Tên check không phải danh tính của check. Một chuỗi như security/sast có thể được nhiều workflow hoặc ứng dụng khác nhau gửi lên. Nếu branch protection chỉ tin rằng tên đó có trạng thái success, một nguồn không được phép có thể tạo kết quả cùng tên.

### Ràng buộc nguồn phát check

Với GitHub, khi cấu hình required status check, có thể chọn GitHub App dự kiến là nguồn tạo check đó. Khi expected source được thiết lập, nền tảng có thể yêu cầu check được gửi bởi App đã chọn. Nếu không chọn nguồn cụ thể, người dùng hoặc integration có quyền ghi phù hợp vào repository có thể có khả năng cập nhật trạng thái cho context tương ứng.

Cách cấu hình nên theo nguyên tắc:

1. Xác định chính xác ứng dụng CI tạo check bắt buộc: GitHub Actions, GitHub App của nhà cung cấp CI hoặc integration nội bộ.
2. Chọn expected source tương ứng khi nền tảng hỗ trợ.
3. Chỉ cấp quyền cần thiết để ứng dụng đó tạo check hoặc commit status.
4. Không cấp quyền ghi trạng thái cho workflow, bot hoặc người dùng không có trách nhiệm báo cáo kết quả.
5. Ghi lại App ID/installation hoặc danh tính tương đương trong cấu hình và hồ sơ kiểm toán.
6. Thử gửi một check cùng tên từ nguồn khác trong môi trường kiểm thử để xác nhận nó không thể thỏa mãn required check.

Nếu dùng GitHub App bên ngoài để tạo check runs, ứng dụng thường cần quyền Checks phù hợp, chẳng hạn checks: write. Nếu integration cập nhật commit statuses, nó cần quyền Statuses tương ứng, chẳng hạn statuses: write. Cấp quyền ở phạm vi repository cần thiết, rà soát installation và thu hồi quyền khi integration không còn sử dụng. Không cấp các quyền này cho mọi job CI chỉ vì một job trong hệ thống cần báo cáo trạng thái.

### Phân biệt danh tính App với danh tính người dùng

Một check được tạo bởi GitHub App thường mang danh tính App; một commit status có thể thể hiện actor hoặc integration tạo trạng thái. Không nên dùng tên tài khoản người chạy pipeline hoặc tên hiển thị của bot làm bằng chứng duy nhất. Tên hiển thị có thể thay đổi hoặc trùng lặp; cần dựa vào định danh ứng dụng, installation, repository và SHA theo cơ chế xác thực của nền tảng.

Với hệ thống CI tự xây dựng, cần có danh tính workload riêng để báo kết quả. Token hoặc credential dùng để gửi status phải được cấp cho service account/App đó, giới hạn repository và thời hạn. Người dùng thông thường và job chạy mã không tin cậy không nên có cùng credential.

## 4. Các kiểu giả mạo và sai lệch trạng thái

### Check spoofing: giả mạo check cùng tên

Một integration không đáng tin có quyền cập nhật commit status có thể gửi context trùng với required check và báo success. Nếu chính sách không ràng buộc nguồn, nền tảng có thể coi điều kiện đã đạt dù CI bảo mật thật chưa chạy.

Ví dụ: branch protection yêu cầu security / sast. Một script hoặc App khác tạo commit status cùng context với trạng thái success. Người review nhìn thấy check màu xanh và cho rằng SAST đã hoàn tất.

Kiểm soát: chọn expected source App, giới hạn quyền statuses: write/checks: write, dùng tên check rõ ràng và xác minh App ID hoặc nguồn gửi trong sự kiện. Tên check chỉ là khóa nhận diện nghiệp vụ, không phải cơ chế xác thực.

### Check name collision: trùng tên check

Hai workflow có thể tạo job cùng tên. Khi đó, branch protection hoặc người review khó xác định check nào là check có thẩm quyền. Một workflow kiểm thử đơn giản có thể vô tình tạo check trùng tên với workflow bảo mật.

Kiểm soát:

- Đặt tên duy nhất, có namespace theo nhóm và chức năng, ví dụ security / sast hoặc pipeline / required-gate.
- Tránh tái sử dụng tên job giống nhau trong nhiều workflow nếu nền tảng tổng hợp check theo tên.
- Duy trì danh mục required check có owner, workflow nguồn và expected App.
- Khi đổi tên check, cập nhật branch protection đồng thời và xác minh trên pull request thử nghiệm trước khi áp dụng rộng.

### Replay hoặc trạng thái cũ

Một kết quả success từ lần chạy trước có thể bị dùng nhầm cho commit mới nếu integration không ràng buộc trạng thái với SHA hoặc hệ thống nội bộ lưu kết quả theo branch thay vì commit. Một check xanh của nhánh main không chứng minh pull request hiện tại đã qua kiểm tra.

Kiểm soát:

- Gắn mọi check với repository ID và commit SHA cụ thể.
- Không tra cứu “lần chạy gần nhất của nhánh” để kết luận cho commit đang xét.
- Khi commit thay đổi, đánh giá lại các check bắt buộc theo SHA mới.
- Với webhook có thể được gửi lại, xác minh delivery/event ID và xử lý idempotent; không coi webhook cũ là một lần chạy mới.
- Nếu check có thời hạn hiệu lực, định nghĩa TTL và điều kiện chạy lại cho dữ liệu phụ thuộc thời gian như advisory hoặc policy.

### Báo trạng thái cho sai commit

Một CI có thể build merge ref, head SHA hoặc merge group SHA tùy sự kiện. Nếu integration gửi kết quả lên SHA khác với SHA branch protection đang đánh giá, check có thể không có tác dụng hoặc tạo cảm giác rằng commit đã được kiểm tra.

Kiểm soát:

- Xác định trường SHA chính xác cho từng trigger; không suy ra SHA từ tên branch.
- Lưu head SHA, base SHA và merge SHA trong log pipeline.
- Với pull request, phân biệt commit head do contributor tạo và merge commit tạm mà nền tảng dùng để thử tích hợp.
- Với merge queue, nhận diện đúng SHA của merge group và chạy check trên đối tượng đó.
- Trước khi báo success, xác minh SHA của artifact/test result trùng SHA được gửi trong status/check.

### Check bị bỏ qua hoặc chạy không đầy đủ

Một workflow có thể bị bỏ qua do path filter, branch filter hoặc điều kiện job. Nếu check bắt buộc không được tạo, nền tảng có thể giữ trạng thái pending và chặn merge. Trong một số trường hợp, job bị skip được xem là thành công theo quy tắc của nền tảng; điều này có thể nguy hiểm nếu điều kiện skip vô tình bỏ qua bước bảo mật cần thiết.

Kiểm soát:

- Đảm bảo một workflow hoặc job tổng hợp bắt buộc luôn được tạo cho pull request.
- Nếu một job có thể skip theo điều kiện, xác định rõ skip có được phép theo policy và lưu lý do.
- Không để một security check biến mất chỉ vì thay đổi file hoặc nhánh không khớp filter mà chưa đánh giá tác động.
- Phân biệt “không áp dụng” đã được policy chấp thuận với “không chạy được”, “không nhận được kết quả” hoặc “bị lỗi”.
- Khi check bắt buộc không chạy, gate phải thể hiện pending/fail hoặc yêu cầu xử lý rõ ràng, không tự suy diễn thành pass.

## 5. Bảo vệ workflow tạo ra trạng thái

Ràng buộc expected source chỉ chứng minh check đến từ App được chỉ định. Nó không tự chứng minh workflow hoặc cấu hình mà App đã thực thi là đáng tin. Nếu contributor có thể sửa workflow, script kiểm tra hoặc policy được dùng để tạo check, họ có thể làm cho chính App đáng tin báo kết quả sai.

Vì vậy, bảo vệ nguồn check phải đi cùng bảo vệ nguồn cấu hình:

- Quản lý workflow CI, script build, script scan, policy và file cấu hình runner như mã nhạy cảm.
- Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu owner review thay đổi trong thư mục workflow, script bảo mật và policy.
- Bảo vệ nhánh chính bằng required reviews, status checks và quy tắc merge; giới hạn quyền bypass.
- Dùng workflow hoặc CI App chạy logic kiểm tra từ cấu hình đáng tin cậy. Nếu cần kiểm tra mã trong pull request, phân tách rõ cấu hình kiểm tra tin cậy với mã ứng viên được thực thi.
- Không cấp secret hoặc token có quyền ghi trạng thái cho job chạy mã từ pull request không tin cậy.
- Không dùng pull_request_target để checkout/chạy mã pull request trong ngữ cảnh có secret hoặc quyền ghi của repository đích.
- Pin action, reusable workflow và tool bên ngoài theo revision bất biến khi có thể; review cập nhật dependency của pipeline.

Một thiết kế thường dùng là để CI App có quyền tạo check đọc commit và chạy kiểm tra trong runner cô lập. Job thực thi mã pull request chỉ có quyền tối thiểu và không có token báo cáo trạng thái đặc quyền. Một thành phần điều phối tin cậy nhận kết quả đã xác minh rồi mới cập nhật required check. Cần tránh để mã ứng viên có thể gọi trực tiếp API với credential của App điều phối.

## 6. Thiết kế quyền tối thiểu cho nguồn báo trạng thái

Quyền tạo check là quyền tác động đến quyết định merge. Hãy coi nó như quyền bảo mật cần quản lý riêng.

| Thành phần | Quyền thường cần | Quyền nên tránh |
|---|---|---|
| Job lint/test trên PR | Đọc mã và ghi output của job trong phạm vi CI | Ghi commit status tùy ý, ghi package phát hành, deploy production |
| Scanner bảo mật | Đọc mã và dependency, ghi report vào nơi được phép | Sửa branch protection, tự phê duyệt ngoại lệ, truy cập signing key |
| CI App/điều phối check | Tạo check run hoặc commit status cho repository được cài đặt | Quyền quản trị repository hoặc quyền ghi mã không cần thiết |
| Release workflow | Quyền phát hành artifact sau khi qua policy | Dùng chung token có quyền deploy mọi môi trường |
| Deployment identity | Quyền triển khai đúng ứng dụng/môi trường được giao | Ghi status tùy ý cho mọi repository hoặc sửa workflow nguồn |

Với GitHub Actions, khai báo quyền mặc định tối thiểu cho workflow giúp tránh token có quyền rộng:

```yaml
name: pull-request-quality

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  unit-tests:
    name: quality / unit-tests
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - name: Run unit tests
        run: ./scripts/test.sh
```

Ví dụ này chỉ minh họa job kiểm thử đọc mã và tạo check run do GitHub Actions quản lý. Không cần cấp checks: write hoặc statuses: write cho job chỉ chạy test nếu nó không tự gọi API để đăng trạng thái. Trong triển khai thật, thay placeholder bằng commit SHA đã được xác minh cho action và kiểm tra script được gọi có an toàn với mã pull request hay không.

Nếu dùng App ngoài để báo trạng thái, tách credential của App khỏi job thực thi mã. App chỉ được cài vào repository cần thiết và chỉ nhận quyền Checks hoặc Statuses phù hợp. Bí mật dùng để xác thực webhook phải được bảo vệ trong secret manager, xoay vòng được và không xuất hiện trong log.

## 7. Tạo một required gate tổng hợp có thể tin cậy

Một repository có nhiều workflow có thể gặp tình trạng một số check chỉ chạy khi điều kiện cụ thể đúng. Để branch protection có một điều kiện rõ ràng, có thể tạo một job tổng hợp luôn chạy và đánh giá kết quả các job cần thiết.

Ví dụ GitHub Actions dưới đây minh họa ý tưởng. Tên pipeline / required-gate là check duy nhất được yêu cầu trong branch protection; các job con cung cấp kết quả cho gate:

```yaml
name: pull-request-gates

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  unit-tests:
    name: quality / unit-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - run: ./scripts/test.sh

  security-scan:
    name: security / sast
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_COMMIT_SHA>
      - run: ./scripts/sast.sh

  required-gate:
    name: pipeline / required-gate
    if: always()
    needs: [unit-tests, security-scan]
    runs-on: ubuntu-latest
    steps:
      - name: Enforce required results
        shell: bash
        env:
          UNIT_TESTS_RESULT: ${{ needs.unit-tests.result }}
          SECURITY_SCAN_RESULT: ${{ needs.security-scan.result }}
        run: |
          test "$UNIT_TESTS_RESULT" = "success"
          test "$SECURITY_SCAN_RESULT" = "success"
```

Trong cấu hình thực tế, expression của GitHub Actions phải được viết theo cú pháp ${{ ... }}. Hai dòng env truyền kết quả job vào biến môi trường. Vì gate dùng if: always(), nó có thể chạy sau khi job phụ thuộc fail hoặc bị skip và quyết định không đạt nếu kết quả không phải success.

Nếu một job được phép skip theo policy, hãy mã hóa điều kiện đó rõ ràng trong gate, đồng thời ghi lý do. Không biến skipped thành pass mặc định. Một gate tổng hợp cũng cần được bảo vệ như workflow nhạy cảm và phải có tên ổn định, duy nhất.

Đối với workflow có path filter, thay vì để toàn bộ workflow biến mất, có thể chạy một workflow mỏng luôn tạo check tổng hợp, sau đó xác định các job nào thực sự áp dụng. Nếu không có kiểm tra nào áp dụng, gate phải ghi lại quyết định “không áp dụng” theo policy được phê duyệt. Điều này tránh nhầm lẫn giữa một kiểm tra hợp lệ không cần chạy và một kiểm tra bị mất kết quả.

## 8. Xác minh webhook và kết quả từ CI App

Nếu tổ chức có CI App hoặc service nội bộ nhận webhook từ nền tảng quản lý mã nguồn, việc xác minh nguồn không thể chỉ dựa vào payload JSON. Payload có thể được gửi lại, gửi sai repository hoặc bị giả mạo nếu webhook endpoint không kiểm tra chữ ký.

Một bộ xác minh webhook nên kiểm tra:

1. **Chữ ký webhook:** xác minh HMAC/signature theo cơ chế của nhà cung cấp, ví dụ header X-Hub-Signature-256 của GitHub với webhook secret được bảo vệ.
2. **Repository identity:** kiểm tra repository ID và owner/repository đúng với installation được phép; không chỉ dựa vào tên repository.
3. **App/installation identity:** kiểm tra App ID và installation ID đúng với integration đã đăng ký.
4. **Commit identity:** xác minh SHA trong event khớp với SHA mà pipeline đã chạy và SHA mà branch protection đang đánh giá.
5. **Check identity:** kiểm tra tên/context, check run ID, workflow hoặc loại check và App tạo ra nó.
6. **Kết quả:** chỉ chấp nhận kết luận hợp lệ theo policy; pending, cancelled, timed out hoặc thiếu dữ liệu không được hiểu là success.
7. **Tính mới và idempotency:** lưu delivery ID hoặc event ID, chống xử lý lặp ngoài ý muốn và kiểm soát webhook cũ được gửi lại.
8. **Audit:** ghi nhận ai gửi, App nào, repository/SHA nào, kết quả, thời điểm và phiên bản policy đã đánh giá.

Không log webhook secret, token truy cập hoặc dữ liệu nhạy cảm. Nếu xác minh thất bại, từ chối cập nhật required status và tạo cảnh báo có thể điều tra. Khi hệ thống nhận nhiều event cho cùng một check, cần xử lý theo trạng thái cuối cùng hợp lệ và không cho một event cũ ghi đè kết quả mới.

## 9. Xử lý kết quả fail, pending, skipped và neutral

Một gate an toàn phải định nghĩa trước cách xử lý mọi trạng thái có thể xuất hiện. Đừng chỉ quan tâm đến success.

| Kết quả | Ý nghĩa vận hành | Quyết định khuyến nghị |
|---|---|---|
| Success | Kiểm tra đã hoàn tất và đạt policy | Cho phép qua gate nếu nguồn, SHA và check identity hợp lệ |
| Failure/error | Kiểm tra hoàn tất nhưng không đạt hoặc gặp lỗi | Chặn merge, hiển thị lý do và yêu cầu xử lý |
| Pending/in progress | Kiểm tra chưa có kết luận cuối | Chờ; không cho merge |
| Skipped | Job không chạy do điều kiện hoặc phụ thuộc bị bỏ qua | Chỉ chấp nhận nếu policy cho phép rõ ràng và gate tổng hợp xác nhận |
| Neutral | Kết quả không mang tính pass/fail theo cơ chế của nền tảng | Chỉ chấp nhận nếu loại check và policy định nghĩa rõ |
| Cancelled/timed out | Kiểm tra bị hủy hoặc không hoàn tất trong thời gian cho phép | Không coi là success; chạy lại hoặc yêu cầu xử lý |
| Missing/unknown | Không nhận được check hoặc không xác định được nguồn/kết quả | Fail closed: chặn merge cho đến khi xác minh |

Trong GitHub, required checks có quy tắc về kết luận được chấp nhận, trong đó success, skipped hoặc neutral có thể được coi là đạt theo loại check và cấu hình. Vì vậy, nếu một job bảo mật có thể bị skip, phải bảo đảm logic điều kiện không cho phép bỏ qua kiểm tra bắt buộc một cách vô tình. Gate tổng hợp nên biến chính sách của nhóm thành một kết quả duy nhất, dễ kiểm toán.

Fail closed không có nghĩa là mọi lỗi hạ tầng phải chặn phát triển vô thời hạn. Có thể có quy trình break-glass, nhưng phải ghi người phê duyệt, lý do, phạm vi, thời hạn, rủi ro chấp nhận và yêu cầu kiểm tra bù sau đó. Không dùng một status success giả để vượt qua sự cố scanner hoặc CI.

## 10. Bảo vệ required checks trong branch protection và rulesets

Cấu hình branch protection/ruleset là một phần của chính sách bảo mật, vì nó quyết định check nào thực sự chặn merge. Chỉ những người có trách nhiệm mới nên sửa cấu hình này.

Các điểm cần cấu hình và rà soát:

- Bật yêu cầu required status checks cho nhánh phát hành hoặc nhánh chính.
- Chọn đúng check name/context và expected source App nếu nền tảng hỗ trợ.
- Yêu cầu review phù hợp, bảo vệ nhánh và giới hạn quyền bypass.
- Bảo vệ workflow và policy tạo ra check bằng CODEOWNERS và review bắt buộc.
- Xem xét strict status checks hoặc merge queue để bảo đảm check gắn với trạng thái tích hợp dự kiến.
- Không để người gửi pull request tự thay đổi quy tắc merge hoặc tắt required check.
- Ghi lại người sửa ruleset, giá trị trước/sau, lý do và thời điểm.
- Kiểm tra cấu hình trên repository mới, repository fork và repository chuyển quyền sở hữu; tránh policy drift giữa các dự án.

Khi thay đổi tên check hoặc thay CI provider, cần cập nhật branch protection/ruleset có kiểm soát. Trong giai đoạn chuyển đổi, có thể yêu cầu cả check cũ và mới trong thời gian ngắn nếu kế hoạch migration quy định, nhưng phải xác định thời điểm gỡ check cũ. Không để check không còn được tạo nằm trong danh sách required vì nó sẽ giữ trạng thái pending và chặn merge.

## 11. Tình huống thực tế: check xanh được gửi từ nguồn không đúng

Giả sử repository yêu cầu security / dependency-review trước khi merge. CI chính thức là một GitHub App chuyên quét dependency. Một bot thử nghiệm khác có quyền cập nhật commit status trong repository. Bot đó gửi một status success với context trùng tên check bắt buộc dù không thực hiện dependency review.

**Tài sản bị đe dọa:** tính toàn vẹn của quyết định merge, dependency manifest/lockfile và quyền phát hành phần mềm từ nhánh chính.

**Đường tấn công:** bot có quyền ghi trạng thái → gửi context trùng tên → branch protection không ràng buộc nguồn → check được hiển thị success → pull request có thể đủ điều kiện merge dù CI chính thức chưa chạy.

**Dấu hiệu cần tìm:** App/actor tạo check khác với integration dự kiến; check run không có liên kết đến CI run; timestamp không khớp; SHA hoặc repository ID khác; log của CI chính thức không có lần chạy tương ứng.

**Kiểm soát phòng ngừa:** cấu hình expected source là App chính thức; thu hồi quyền status write của bot thử nghiệm; dùng check name duy nhất; yêu cầu App ID/installation và SHA hợp lệ; bảo vệ ruleset và workflow nguồn; kiểm thử việc gửi check giả trong repository thử nghiệm.

**Ứng phó nếu đã xảy ra:** tạm dừng merge; xác định pull request/commit đã dựa vào status giả; kiểm tra dependency và artifact được tạo từ commit đó; thu hồi credential hoặc quyền của bot; chạy lại required checks từ nguồn tin cậy; đánh giá commit đã merge và artifact đã phát hành; ghi nhận sự cố và cập nhật audit trail.

Không nên chỉ đổi tên check rồi tiếp tục. Cần xác định vì sao nguồn không đáng tin có quyền gửi trạng thái và liệu các commit trước đó có thể đã được merge dựa trên kết quả giả hay không.

## 12. Kiểm toán và giám sát vòng đời của required check

Một check có thể đúng ở thời điểm triển khai nhưng trở nên không đáng tin sau khi workflow, App hoặc policy thay đổi. Cần theo dõi vòng đời của nó.

Hồ sơ kiểm toán nên liên kết:

repository ID → pull request → head/base/merge SHA → check name/context → source App ID → workflow/run ID → conclusion → policy version → merge actor

Theo dõi các sự kiện:

- Required check được thêm, xóa, đổi tên hoặc đổi expected source.
- App được cài/gỡ, thay đổi permission hoặc thay installation scope.
- Token có quyền checks: write/statuses: write được cấp, xoay vòng hoặc thu hồi.
- Workflow nhạy cảm, CODEOWNERS, branch protection hoặc ruleset thay đổi.
- Check bị skip, pending kéo dài, timeout hoặc success không có CI run tương ứng.
- Status được gửi từ App/actor mới hoặc cho SHA không khớp với pull request.
- Người dùng bypass rule hoặc merge khi có ngoại lệ.

Nên đặt cảnh báo cho thay đổi required check và nguồn gửi, vì đây là thay đổi làm biến đổi cơ chế kiểm soát merge. Log cần được lưu ở nơi mà integration báo trạng thái và người sửa ruleset không thể tự ý xóa dấu vết. Khi có nhiều repository, dùng baseline policy để phát hiện dự án thiếu required checks hoặc dùng nguồn check không được phê duyệt.

## 13. Lộ trình triển khai

Có thể triển khai kiểm soát theo thứ tự:

1. **Kiểm kê check hiện có:** thu thập tên/context, App tạo, repository, workflow, owner và nhánh áp dụng.
2. **Chọn check có quyền chặn merge:** loại bỏ check trùng lặp, lỗi thời hoặc chỉ mang tính thông tin khỏi danh sách required.
3. **Ràng buộc nguồn:** chọn expected source App; thu hồi quyền ghi trạng thái không cần thiết; xác minh App ID và installation.
4. **Bảo vệ cấu hình:** yêu cầu review workflow, script, CODEOWNERS và ruleset; giới hạn bypass.
5. **Ràng buộc commit:** xác nhận check được tạo trên đúng SHA, merge group và repository; không tái sử dụng kết quả của nhánh khác.
6. **Chuẩn hóa kết quả:** xử lý pending, skipped, neutral, timeout và missing; tạo required gate tổng hợp khi có nhiều job.
7. **Thử nghiệm giả mạo:** thử check cùng tên từ App không được phép, event sai SHA, webhook gửi lại và job bị skip.
8. **Kiểm toán định kỳ:** rà soát permission, App installation, required check list, log bypass và thay đổi policy.

Đo lường hiệu quả bằng các câu hỏi có thể kiểm chứng: một nguồn ngoài danh sách có thể làm check thành công không; một commit mới có thể kế thừa kết quả cũ không; một workflow bảo mật bị skip có thể vẫn cho merge không; và ai có thể sửa required checks? Nếu chưa trả lời được, ranh giới kiểm soát vẫn còn điểm mù.

## 14. Danh sách kiểm tra khi review

- [ ] Required checks được chọn dựa trên rủi ro và có owner rõ ràng.
- [ ] Mỗi check bắt buộc có tên/context duy nhất và ổn định.
- [ ] Expected source App được chọn khi nền tảng hỗ trợ.
- [ ] Chỉ integration có trách nhiệm mới có quyền tạo check/status.
- [ ] App ID, installation/repository scope và commit SHA được xác minh.
- [ ] Check gắn với đúng SHA mà branch protection hoặc merge queue đang đánh giá.
- [ ] Không dùng kết quả cũ theo branch thay cho kết quả của commit hiện tại.
- [ ] Workflow, script kiểm tra và policy có CODEOWNERS/review phù hợp.
- [ ] Job chạy mã không tin cậy không giữ credential báo trạng thái đặc quyền.
- [ ] pull_request_target không thực thi mã PR không tin cậy trong ngữ cảnh có secret/quyền ghi.
- [ ] Job tổng hợp luôn chạy và xử lý rõ fail, pending, skipped, neutral, timeout và missing.
- [ ] Workflow dùng path/branch filter không làm required check biến mất ngoài dự kiến.
- [ ] Merge queue được hỗ trợ bằng sự kiện và check trên đúng merge group khi sử dụng.
- [ ] Webhook được xác minh chữ ký, repository, App, SHA và delivery ID.
- [ ] Branch protection/ruleset có audit log và giới hạn quyền bypass.
- [ ] Có cảnh báo khi nguồn check, permission, workflow hoặc required check list thay đổi.
- [ ] Có quy trình xử lý khi phát hiện status giả và xác định các commit đã dựa vào nó.

## Kết luận

Required status checks chỉ bảo vệ được nhánh khi kết quả gắn với đúng commit và đến từ nguồn CI được tin cậy. Tên check là nhãn nhận diện; danh tính App hoặc integration, repository ID, commit SHA, workflow/run và policy mới tạo thành bằng chứng có thể kiểm tra. Bảo vệ nguồn gửi cần đi cùng bảo vệ workflow, giới hạn quyền ghi trạng thái, xử lý đúng các trạng thái không hoàn tất và kiểm toán thay đổi branch protection/rulesets.

Một check success không phải giấy chứng nhận an toàn cho toàn bộ phần mềm. Nó là một quyết định có điều kiện: đúng check, đúng nguồn, đúng commit, đúng quy trình và đúng policy. Khi các điều kiện đó được xác minh độc lập, required checks mới trở thành security gate đáng tin cậy trước khi mã nguồn được hợp nhất.
