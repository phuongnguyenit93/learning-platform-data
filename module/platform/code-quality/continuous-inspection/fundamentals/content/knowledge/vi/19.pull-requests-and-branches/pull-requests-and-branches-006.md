# Thiết lập kiểm tra bắt buộc theo chính sách repository

Pull request (PR) là điểm kiểm soát trước khi thay đổi được hợp nhất vào nhánh dùng chung. Để kết quả phân tích chất lượng mã thực sự bảo vệ repository, nhóm cần quy định rõ những kiểm tra nào phải hoàn tất, trạng thái nào được xem là đạt, ai có quyền phê duyệt và trường hợp nào được phép bỏ qua chính sách.

Một pipeline có thể chạy thành công nhưng PR vẫn chưa được bảo vệ nếu status check không được đánh dấu là bắt buộc. Ngược lại, nếu cấu hình bắt buộc một check có tên thay đổi liên tục hoặc workflow không chạy trên một loại PR, thay đổi có thể bị chặn vô thời hạn. Chính sách repository cần kết hợp kiểm tra tự động, review của con người, quyền hợp nhất và quy trình ngoại lệ có thể kiểm tra lại.

## Chính sách repository kiểm soát điều gì?

Chính sách repository là tập quy tắc xác định điều kiện để thay đổi được đưa vào các nhánh quan trọng như `main`, `develop` hoặc nhánh release. Tùy nền tảng quản lý mã nguồn, chính sách có thể được cấu hình bằng branch protection, repository ruleset, merge checks hoặc cơ chế tương đương.

Một chính sách PR thường có các thành phần:

- **Kiểm tra bắt buộc:** build, test, static analysis, coverage, Quality Gate và các kiểm tra bảo mật cần hoàn tất.
- **Review bắt buộc:** số lượng phê duyệt tối thiểu, reviewer chuyên môn hoặc người sở hữu mã.
- **Quy tắc cập nhật nhánh:** yêu cầu PR cập nhật với nhánh đích trước khi hợp nhất hoặc dùng merge queue.
- **Điều kiện hội thoại:** nhận xét cần giải quyết, review cần được xác nhận lại sau thay đổi quan trọng.
- **Quy tắc commit/hợp nhất:** giới hạn kiểu merge, yêu cầu chữ ký commit hoặc quy tắc khác nếu tổ chức áp dụng.
- **Quyền bypass:** ai được phép bỏ qua một điều kiện trong tình huống đặc biệt và cách lưu dấu vết.

Các nền tảng có tên gọi và khả năng khác nhau. Hãy kiểm tra tài liệu của nền tảng đang dùng để biết quy tắc nào áp dụng cho PR, push trực tiếp, tag hoặc merge queue. Không nên giả định một thiết lập branch protection có cùng hành vi trên mọi dịch vụ.

## Phân biệt pipeline, status check và Quality Gate

Ba thành phần này liên quan nhưng có vai trò riêng:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Pipeline/job** | Thực thi build, test, scanner và các bước kiểm tra. | Job `java-tests` chạy unit test và tạo coverage report. |
| **Status check** | Báo trạng thái của một commit hoặc PR cho nền tảng repository. | `quality/required` trả về success, failure, pending hoặc trạng thái tương đương. |
| **Quality Gate** | Đánh giá các điều kiện chất lượng dựa trên findings và metric. | Không có vulnerability nghiêm trọng mới; coverage mã mới đạt ngưỡng. |

Một pipeline chạy xong không tự động có nghĩa PR đã được bảo vệ. Kết quả cần được công bố thành status check mà chính sách repository nhận diện và yêu cầu. Tương tự, một status check có tên `quality/required` chỉ là tín hiệu; nó cần phản ánh đúng kết quả Quality Gate và không được trả thành công khi scanner lỗi hoặc thiếu dữ liệu bắt buộc.

Có thể tổ chức nhiều job kỹ thuật rồi tổng hợp kết quả vào một check ổn định. Cách này giúp chính sách repository không phải thay đổi mỗi khi nhóm thêm một job phụ hoặc đổi cách chia pipeline. Tuy nhiên, check tổng hợp chỉ được thành công khi tất cả điều kiện bắt buộc đã đạt.

## Chọn những kiểm tra cần bắt buộc

Không nên biến mọi cảnh báo thành điều kiện chặn. Kiểm tra bắt buộc cần tập trung vào rủi ro mà nhóm không chấp nhận đưa vào nhánh đích, cùng những bằng chứng cần thiết để đưa ra quyết định.

Một bộ kiểm tra thường có thể gồm:

| Kiểm tra | Mục tiêu | Điều kiện đạt gợi ý |
|---|---|---|
| Build/compile | Xác nhận mã có thể biên dịch trong môi trường chuẩn. | Build thành công trên toolchain đã quy định. |
| Unit test bắt buộc | Kiểm tra hành vi ở mức thành phần. | Test được phát hiện, thực thi và đạt theo chính sách. |
| Integration/contract test | Kiểm tra tương tác giữa thành phần quan trọng. | Nhóm test cần thiết hoàn tất và đạt. |
| Static analysis | Phát hiện bug, vulnerability và code smell. | Phân tích hoàn tất; không có finding mới vượt mức chặn. |
| Coverage | Xác nhận thay đổi có bằng chứng test phù hợp. | Coverage report hợp lệ và metric mã mới đạt ngưỡng. |
| Duplication/complexity | Ngăn nợ kỹ thuật mới tăng vượt chính sách. | Điều kiện trên mã mới đạt hoặc finding cần review đã được xử lý. |
| Dependency/security scan | Phát hiện rủi ro trong thư viện và cấu hình. | Không có vấn đề mới thuộc mức phải chặn theo chính sách. |
| Policy/config validation | Kiểm tra thay đổi build, CI và cấu hình repository. | Cấu hình hợp lệ, không vô tình vô hiệu hóa bước bảo vệ. |

Nhóm cần xác định rõ phạm vi của từng check. Ví dụ, `unit-tests` có thể chỉ chạy trên một module, trong khi `integration-tests` chạy trên toàn hệ thống. Nếu check chỉ áp dụng cho một số thay đổi, workflow vẫn cần trả trạng thái có ý nghĩa cho những trường hợp không áp dụng, thay vì để status check bắt buộc ở trạng thái pending mãi.

### Dựa trên rủi ro để chọn mức bắt buộc

Các điều kiện liên quan đến tính đúng đắn và bảo mật thường cần mức chặn rõ ràng hơn các chỉ số bảo trì. Một vulnerability nghiêm trọng mới có thể là điều kiện bắt buộc; một code smell nhỏ có thể chỉ cần cảnh báo hoặc review. Coverage, duplication và complexity cần ngưỡng phù hợp với ngôn ngữ, module, baseline và mức rủi ro.

Với module xác thực, phân quyền, thanh toán hoặc dữ liệu nhạy cảm, có thể yêu cầu test chuyên biệt và reviewer có chuyên môn. Với module ít rủi ro, có thể dùng bộ kiểm tra nhẹ hơn nhưng vẫn phải bảo đảm build, test và các quy tắc chung của repository.

Không dùng tỷ lệ coverage cao làm bằng chứng duy nhất rằng mã an toàn. Test cần xác nhận hành vi và trường hợp biên; scanner cần chạy đúng phạm vi; reviewer cần đánh giá các quyết định thiết kế quan trọng.

## Thiết lập status check bắt buộc

Để một check bảo vệ PR, nền tảng repository phải nhận được trạng thái của nó và chính sách nhánh phải yêu cầu trạng thái đó. Các bước khái quát:

1. Chạy workflow trên mọi sự kiện PR thuộc phạm vi chính sách.
2. Công bố status check sau khi job liên quan hoàn tất.
3. Xác định tên/context ổn định mà nền tảng hiển thị.
4. Cấu hình nhánh được bảo vệ yêu cầu check đó trước khi hợp nhất.
5. Thử một PR cố ý làm check thất bại để xác nhận merge bị chặn.
6. Thử một PR đạt tất cả điều kiện để xác nhận trạng thái được công nhận.
7. Kiểm tra trạng thái khi job bị skip, timeout, cancelled hoặc không có dữ liệu.

### Dùng tên check ổn định

Nếu chính sách yêu cầu `quality-gate`, nhưng pipeline đổi tên thành `quality-gate-v2`, check cũ có thể không bao giờ được cập nhật. PR có thể bị chặn dù pipeline mới đã chạy thành công. Ngược lại, nếu nhiều job dùng cùng một tên check, nền tảng có thể hiển thị kết quả không rõ ràng hoặc nhận trạng thái từ job không dự kiến.

Hãy đặt tên check có chủ đích, tránh phụ thuộc vào tên động theo phiên bản hoặc tên nhánh. Với matrix build, có thể tạo một check tổng hợp có tên ổn định sau khi mọi nhánh matrix bắt buộc hoàn tất. Tên check cần được gắn với ứng dụng hoặc nguồn phát hành đáng tin nếu nền tảng hỗ trợ xác thực nguồn tạo trạng thái.

### Bảo đảm check không thể báo xanh khi thiếu dữ liệu

Một lỗi phổ biến là workflow chỉ tạo check khi có report. Nếu bước test bị skip hoặc scanner không chạy, status check có thể không xuất hiện. Tùy nền tảng, một check bắt buộc không xuất hiện có thể giữ PR ở trạng thái chờ, hoặc cấu hình workflow có thể vô tình không tạo rào cản như mong muốn.

Nên có bước tổng hợp luôn chạy sau các job cần thiết. Bước này đọc kết quả từng job và phân loại rõ:

- `success`: mọi điều kiện bắt buộc hoàn tất và đạt.
- `failure`: có test, build, analysis hoặc Quality Gate thất bại.
- `pending`: một job bắt buộc vẫn đang chạy.
- `cancelled` hoặc `superseded`: lần chạy không còn là kết quả cuối cho commit hiện tại.
- `not applicable`: điều kiện không áp dụng theo quy tắc đã định nghĩa và có trạng thái được nền tảng hỗ trợ.

Không tự chuyển `skipped`, `missing report` hoặc `analysis error` thành success. Nếu một điều kiện thực sự không áp dụng, hãy thể hiện rõ trong log và bảo đảm check tổng hợp chỉ bỏ qua điều kiện đó theo chính sách được review.

## Yêu cầu nhánh phải cập nhật với nhánh đích

Một PR có thể đạt mọi check trên nhánh nguồn, nhưng nhánh đích tiếp tục nhận commit mới làm thay đổi kết quả hợp nhất. Chính sách có thể yêu cầu PR phải up-to-date trước khi merge hoặc sử dụng merge queue để kiểm tra trên trạng thái kết hợp.

### Yêu cầu cập nhật trước khi hợp nhất

Khi bật yêu cầu nhánh nguồn phải cập nhật với nhánh đích, PR có thể cần merge/rebase nhánh đích rồi chạy lại các check. Cách này giúp kết quả phản ánh tương tác với phiên bản mới của target branch.

Ưu điểm là dễ hiểu và phù hợp với repository có lưu lượng thay đổi vừa phải. Hạn chế là nhiều PR cùng cập nhật main có thể phải rebase và chạy lại CI nhiều lần, làm tăng thời gian chờ.

### Merge queue hoặc cơ chế tích hợp hàng đợi

Với repository có nhiều PR đồng thời, merge queue có thể tạo một trạng thái thử nghiệm kết hợp thay đổi đang chờ với nhánh đích và chạy các kiểm tra trước khi hoàn tất merge. Điều này giảm tình trạng mỗi PR đều đạt riêng lẻ nhưng khi kết hợp lại gây lỗi.

Khi dùng merge queue, workflow phải hỗ trợ sự kiện hoặc ref thử nghiệm do nền tảng tạo ra. Status check bắt buộc cần được công bố cho đúng ref đó. Nếu workflow chỉ chạy trên `pull_request` thông thường mà bỏ qua sự kiện merge queue, hàng đợi có thể chờ vô hạn.

Chọn yêu cầu up-to-date hay merge queue dựa trên số lượng PR, thời gian CI, mức độ xung đột và khả năng hỗ trợ của nền tảng. Dù chọn cách nào, cần bảo đảm thay đổi được kiểm tra trên trạng thái thực tế sẽ được hợp nhất.

## Kết hợp review của con người với kiểm tra tự động

Kiểm tra tự động không thay thế review. Chính sách repository có thể yêu cầu:

- Ít nhất một hoặc nhiều approvals theo mức rủi ro.
- Review từ Code Owner đối với đường dẫn hoặc module quan trọng.
- Approval mới sau khi có commit thay đổi đáng kể.
- Giải quyết conversation/review thread trước khi merge.
- Reviewer chuyên môn cho thay đổi bảo mật, schema, migration hoặc kiến trúc.

### CODEOWNERS và quyền sở hữu mã

File hoặc cơ chế CODEOWNERS ánh xạ đường dẫn tới người/nhóm chịu trách nhiệm review. Ví dụ minh họa:

```text
# Pseudocode theo định dạng CODEOWNERS phổ biến.
/src/security/       @security-team
/payments/           @payments-team
/.github/workflows/  @platform-team
```

Tên team và cú pháp thực tế phụ thuộc nền tảng. Sau khi cấu hình, hãy xác minh các owner được nhận diện đúng, có quyền review và không bị vô hiệu hóa do cấu hình repository. Nếu một đường dẫn không có owner, cần quy định nhóm mặc định hoặc người chịu trách nhiệm điều phối.

### Approval cũ sau khi PR thay đổi

Nếu PR đã được phê duyệt rồi người viết thêm commit làm thay đổi logic, approval trước đó có thể không còn phù hợp. Chính sách có thể dismiss stale approvals hoặc yêu cầu review lại sau khi có commit mới. Điều này đặc biệt quan trọng khi thay đổi ảnh hưởng đến bảo mật, migration, API hoặc hành vi nghiệp vụ.

Không nên yêu cầu review lại cho mọi thay đổi vô nghĩa nếu nền tảng hỗ trợ phân biệt; nhưng cần bảo đảm người phê duyệt đã xem phiên bản mã cuối cùng được hợp nhất.

## Áp dụng chính sách cho từng loại nhánh

Không phải nhánh nào cũng cần cùng bộ quy tắc. Một mô hình thường gặp:

| Loại nhánh | Kiểm tra và quyền hợp nhất |
|---|---|
| `main`/nhánh mặc định | Chỉ nhận qua PR, build/test/Quality Gate bắt buộc, review tối thiểu và không cho push trực tiếp thông thường. |
| `develop`/integration | Build và test tích hợp, review theo chính sách nhóm, kiểm tra chất lượng mã mới. |
| `release/*` | Kiểm tra hồi quy, scan bảo mật, xác nhận version/artifact và giới hạn thay đổi trong phạm vi phát hành. |
| `hotfix/*` | Quy trình phản hồi nhanh nhưng vẫn giữ build/test tối thiểu, review có thẩm quyền và hậu kiểm sau sự cố. |
| Feature branch | Cho phép push trong phạm vi team; chạy kiểm tra nhanh và bắt buộc qua PR trước khi vào nhánh được bảo vệ. |

Các pattern nhánh phải khớp với cách repository đặt tên thực tế. Tránh tạo quy tắc cho `release/*` nhưng nhóm lại dùng `releases/*`, khiến nhánh phát hành không được bảo vệ. Nếu nhiều ruleset cùng áp dụng, cần hiểu cách nền tảng kết hợp chúng và thử trên nhánh đại diện.

## Bảo vệ thay đổi cấu hình pipeline và chính sách

Một PR có thể sửa chính workflow đang kiểm tra nó, đổi Quality Profile, nới Quality Gate hoặc xóa bước scan. Vì vậy, các file cấu hình chất lượng cần được xem là tài sản có ảnh hưởng rộng.

Nhóm nên cân nhắc:

- Yêu cầu Code Owner hoặc reviewer platform cho thay đổi CI workflow, scanner config và branch policy.
- Kiểm tra syntax/lint của file pipeline và rule configuration.
- Dùng workflow reusable hoặc policy template được quản lý tập trung nếu phù hợp.
- Không cho PR tự tắt check bắt buộc hoặc sửa status tổng hợp để luôn trả success.
- Review thay đổi path filter, branch filter và điều kiện `if` vì chúng có thể khiến job không chạy.
- Ghi lại ai được quyền thay đổi ruleset hoặc branch protection.
- Kiểm tra định kỳ rằng danh sách required checks vẫn tồn tại và được phát ra bởi workflow dự kiến.

Nếu pipeline dùng điều kiện để bỏ qua test khi chỉ sửa tài liệu, cần chắc chắn PR không thể sửa cả workflow hoặc build script mà vẫn được coi là docs-only. Path filter cần tính tới file cấu hình, dependency và script có ảnh hưởng toàn repository.

## PR từ fork và nguồn không tin cậy

PR từ fork có thể chạy mã do người ngoài tổ chức đóng góp. Các workflow này không nên nhận secret hoặc token có quyền ghi chỉ để công bố status. Hãy dùng token quyền tối thiểu, runner phù hợp và tách job cần quyền cao khỏi job chạy mã không tin cậy.

Nếu một nền tảng không cho workflow từ fork cập nhật check hoặc truy cập secret theo cách thông thường, cần chọn cơ chế hỗ trợ an toàn của nền tảng. Không giải quyết bằng cách cấp token quản trị cho mọi PR. Cần thử riêng PR nội bộ, PR từ fork, PR do bot tạo và PR được cập nhật bởi người không có quyền write.

Các status check bắt buộc phải có cách hoàn tất cho từng loại PR thuộc phạm vi. Nếu workflow không được phép chạy vì chính sách bảo mật, cần có quy trình review hoặc workflow đáng tin cậy khác để xác nhận các điều kiện cần thiết. Không để một loại PR được hợp nhất mà không có kiểm tra tương đương.

## Quản lý bypass và ngoại lệ

Đôi khi cần bypass vì sự cố production, pipeline của nhà cung cấp đang gián đoạn hoặc có một ngoại lệ được phê duyệt. Bypass cần hẹp, có người chịu trách nhiệm và có dấu vết.

Một quyết định bypass nên ghi:

- Repository, nhánh, PR và commit được áp dụng.
- Check hoặc điều kiện nào chưa đạt.
- Lý do không thể chờ quy trình thông thường.
- Người phê duyệt và người thực hiện bypass.
- Rủi ro còn lại và biện pháp giảm thiểu.
- Việc kiểm tra bù phải thực hiện sau khi hợp nhất.
- Owner và thời hạn hoàn tất hậu kiểm.

Không nên cấp quyền bypass rộng cho toàn bộ developer nếu chỉ một số vai trò cần dùng trong tình huống khẩn cấp. Có thể yêu cầu nhiều người phê duyệt, giới hạn theo nhánh hoặc ghi nhận qua incident process tùy khả năng nền tảng.

Bypass không biến check thất bại thành pass. Báo cáo cần giữ trạng thái thực và ghi rõ PR được hợp nhất theo ngoại lệ. Sau sự kiện, chạy lại kiểm tra phù hợp trên nhánh đích, xử lý findings và đóng hồ sơ ngoại lệ.

## Triển khai chính sách theo từng giai đoạn

Không nên bật đồng loạt một bộ quy tắc nghiêm ngặt trên mọi repository khi chưa biết check có hoạt động ổn định không. Có thể triển khai theo lộ trình:

1. **Khảo sát:** liệt kê nhánh quan trọng, pipeline hiện có, owner, thời gian CI và các trạng thái đang được công bố.
2. **Chọn check:** xác định build/test/analysis nào là bắt buộc theo rủi ro và khả năng vận hành.
3. **Ổn định tên và kết quả:** tạo status check tổng hợp, xử lý job skip/missing data và bảo đảm gắn đúng SHA.
4. **Chạy quan sát:** bật workflow và theo dõi kết quả nhưng chưa chặn merge, để phát hiện lỗi cấu hình và false positive.
5. **Thử trên repository đại diện:** kiểm tra PR bình thường, PR từ fork, PR chỉ sửa tài liệu, PR sửa workflow và PR có commit mới.
6. **Bật required checks:** áp dụng trên một nhánh hoặc nhóm repository thí điểm.
7. **Mở rộng:** thêm repository và nhánh sau khi owner, thời gian phản hồi và cơ chế hỗ trợ đã sẵn sàng.
8. **Rà soát định kỳ:** kiểm tra check không còn tồn tại, tên thay đổi, rule bị tắt, token quá quyền và bypass chưa được đóng.

Khi bật chế độ bắt buộc, cần thông báo cho developer biết check nào phải đạt, cách xem log và người liên hệ khi pipeline lỗi. Một chính sách không có hướng dẫn xử lý sẽ tạo ra hàng đợi PR bị chặn mà không giúp cải thiện chất lượng.

## Ví dụ cấu hình chính sách repository

Đoạn dưới đây mô tả ý tưởng bằng cấu trúc trung lập nền tảng, không phải cú pháp dùng trực tiếp:

```yaml
repository_policy:
  protected_branches:
    - pattern: main
      require_pull_request: true
      required_approvals: 2
      require_code_owner_review: true
      dismiss_stale_approvals: true
      require_conversation_resolution: true
      require_up_to_date_or_merge_queue: true
      required_status_checks:
        - build-and-tests
        - quality-gate
        - security-policy
      restrict_direct_push: true
      bypass:
        allowed_roles:
          - release-manager
        require_audit_record: true
```

Giá trị như hai approvals hoặc các tên check chỉ là ví dụ. Nhóm cần quyết định theo rủi ro, quy mô team và năng lực review. Một số nền tảng không hỗ trợ mọi thuộc tính hoặc có cách biểu diễn khác. Hãy cấu hình trong môi trường thử nghiệm và xác nhận bằng PR thực tế trước khi áp dụng rộng.

## Kiểm thử chính sách trước khi áp dụng

Một branch policy chỉ được coi là hoạt động khi nhóm chứng minh các trường hợp quan trọng:

| Trường hợp thử | Kết quả mong đợi |
|---|---|
| PR có đủ approvals và mọi check pass | Có thể merge nếu không còn điều kiện khác. |
| Build/test thất bại | Merge bị chặn và lý do hiển thị rõ. |
| Quality Gate thất bại vì finding mới nghiêm trọng | Merge bị chặn theo policy. |
| Coverage report thiếu | Check báo thiếu dữ liệu/failure, không tự pass. |
| PR có commit mới sau khi check xanh | Check của SHA mới phải chạy; trạng thái cũ không đủ. |
| Nhánh đích tiến lên | PR phải cập nhật hoặc được kiểm tra qua merge queue theo policy. |
| Thiếu Code Owner approval | Merge bị chặn nếu đường dẫn thuộc diện yêu cầu. |
| Conversation bắt buộc chưa giải quyết | Merge bị chặn. |
| PR từ fork | Check chạy theo cơ chế an toàn và không lộ secret. |
| PR chỉ sửa tài liệu | Các check được miễn theo quy tắc có kiểm soát; check tổng hợp vẫn trả trạng thái rõ. |
| PR sửa workflow hoặc branch policy | Có review chuyên môn và các check bảo vệ vẫn chạy. |
| Bypass khẩn cấp | Có audit record, người phê duyệt và hậu kiểm. |

Nên kiểm thử cả trạng thái thành công và thất bại. Chỉ thấy một PR xanh không chứng minh policy có thể chặn đúng khi điều kiện không đạt.

## Theo dõi sức khỏe của chính sách

Sau khi triển khai, theo dõi các chỉ số:

- Tỷ lệ PR có đủ required checks và report hợp lệ.
- Thời gian chờ từ lúc mở PR đến khi tất cả check hoàn tất.
- Tỷ lệ thất bại do lỗi mã, test, scanner, thiếu dữ liệu hoặc hạ tầng.
- Số PR bị chặn vì check không còn được phát ra hoặc tên/context bị thay đổi.
- Số lần bypass, lý do và thời gian hoàn tất hậu kiểm.
- Tỷ lệ finding mới được phát hiện trước merge.
- Số trường hợp stale approval hoặc thiếu Code Owner review.
- Tỷ lệ policy được áp dụng đúng trên nhánh/repository mục tiêu.

Không nên tối ưu chỉ bằng cách giảm số lần PR bị chặn. Nếu check bị bỏ khỏi policy hoặc ngưỡng được nới mà không có căn cứ, số PR xanh có thể tăng trong khi rủi ro cũng tăng. Hãy xem cùng kết quả test, findings, incident và audit thay đổi cấu hình.

## Checklist thiết lập kiểm tra bắt buộc

- [ ] Đã xác định nhánh cần bảo vệ và pattern khớp tên nhánh thực tế.
- [ ] Required checks phản ánh build, test, phân tích và Quality Gate cần thiết.
- [ ] Tên check ổn định, không trùng mơ hồ và được phát ra bởi workflow dự kiến.
- [ ] Check tổng hợp không pass khi job bắt buộc thất bại, bị skip sai hoặc thiếu dữ liệu.
- [ ] Kết quả gắn với đúng commit và PR mới nhất.
- [ ] Chính sách xử lý cập nhật nhánh hoặc merge queue đã được kiểm tra.
- [ ] Số approvals, Code Owner review và stale approval phù hợp với rủi ro.
- [ ] Thay đổi workflow, scanner và branch policy có reviewer chuyên môn.
- [ ] PR từ fork được xử lý an toàn với quyền tối thiểu và không lộ secret.
- [ ] Bypass được giới hạn, phê duyệt và lưu audit record.
- [ ] Các trường hợp pass, fail, skip, cancelled và missing report đã được thử.
- [ ] Có owner hỗ trợ khi check lỗi hoặc policy chặn PR ngoài dự kiến.
- [ ] Policy được rà soát định kỳ và có quy trình cập nhật.

Thiết lập kiểm tra bắt buộc theo chính sách repository biến kết quả CI và Quality Gate thành điều kiện hợp nhất có thể thực thi. Hãy chọn các check theo rủi ro, công bố status ổn định gắn với đúng commit, kết hợp review của Code Owner và yêu cầu nhánh cập nhật, đồng thời kiểm soát PR từ fork và quyền bypass. Khi chính sách được thử cả ở trạng thái đạt lẫn thất bại và có owner duy trì, repository có thể ngăn thay đổi không đạt chuẩn mà vẫn giữ quy trình review rõ ràng và vận hành được.
