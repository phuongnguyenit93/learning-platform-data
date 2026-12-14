# Chủ sở hữu mã cho cấu hình, thư viện dùng chung và chính sách

## Mục tiêu và phạm vi

Trong pipeline CI/CD, một thay đổi ở vài dòng cấu hình có thể quyết định mã nào được thực thi, job nào nhận secret, artifact nào được phát hành và ai được phép triển khai. Thư viện build dùng chung có thể ảnh hưởng tới hàng chục repository; một chính sách bảo mật có thể áp dụng cho toàn tổ chức. Vì vậy, bảo vệ kho mã cần xác định rõ ai chịu trách nhiệm xem xét từng loại thay đổi và cách yêu cầu phê duyệt được thực thi.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào việc thiết lập **chủ sở hữu mã (code ownership)** cho cấu hình, thư viện dùng chung và chính sách. Chủ sở hữu mã là cá nhân hoặc nhóm có trách nhiệm hiểu ngữ cảnh, đánh giá tác động và quyết định một thay đổi có đáp ứng tiêu chuẩn của thành phần họ phụ trách hay không. Cơ chế này tạo ranh giới review có thể kiểm chứng trong toàn bộ pipeline, từ workflow, script build và dependency đến policy-as-code, quy tắc phát hành và cấu hình triển khai.

Sau khi học, người học có thể:

- Phân loại các đường dẫn và thành phần cần có chủ sở hữu rõ ràng.
- Thiết kế ma trận ownership cho workflow, cấu hình, thư viện dùng chung và chính sách.
- Sử dụng CODEOWNERS hoặc cơ chế tương đương để tự động xác định người review.
- Kết hợp code ownership với bảo vệ nhánh, ruleset và yêu cầu phê duyệt bắt buộc.
- Thiết kế quy trình review nhiều chuyên môn khi thay đổi ảnh hưởng đến bảo mật và phát hành.
- Quản lý ownership cho thư viện dùng chung, policy-as-code và cấu hình có phạm vi toàn tổ chức.
- Kiểm chứng rằng thay đổi nhạy cảm không thể được hợp nhất hoặc phát hành khi thiếu phê duyệt cần thiết.

## 1. Vì sao cần chủ sở hữu mã?

### 1.1. Cấu hình cũng là mã có quyền tác động

Một repository không chỉ chứa mã ứng dụng. Nó còn chứa các tệp điều khiển cách mã được xây dựng, kiểm tra, đóng gói và triển khai:

- Workflow CI/CD và workflow tái sử dụng.
- Script build, test, release và deploy.
- Dockerfile, container build context và image definition.
- Cấu hình runner, cache, artifact và môi trường.
- Manifest dependency, lockfile và cấu hình registry.
- Infrastructure as Code (IaC) và policy kiểm soát hạ tầng.
- Cấu hình secret reference, workload identity và quyền truy cập.
- Quy tắc bảo vệ nhánh, kiểm tra bắt buộc và policy-as-code.
- Thư viện build, action nội bộ và template repository.

Một thay đổi trong các tệp này có thể làm thay đổi quyền hiệu lực của job, nguồn dependency, đích upload, điều kiện security gate hoặc danh tính được dùng khi deploy. Review bởi người chỉ hiểu logic ứng dụng có thể bỏ sót tác động ở lớp pipeline.

### 1.2. Ownership làm rõ trách nhiệm review

Khi không có ownership, một pull request nhạy cảm có thể được phê duyệt bởi người không biết thành phần đang làm gì. Ngược lại, nếu mọi thay đổi đều cần một nhóm trung tâm, nhóm đó có thể trở thành nút thắt và trì hoãn công việc hợp lệ.

Ownership tốt giúp trả lời:

- Ai hiểu thiết kế và rủi ro của thành phần?
- Ai có quyền đánh giá thay đổi trong phạm vi đó?
- Khi cần nhiều chuyên môn, nhóm nào phải cùng xem xét?
- Nếu chủ sở hữu chính vắng mặt, ai là người thay thế?
- Khi có sự cố hoặc thay đổi chính sách, ai chịu trách nhiệm điều phối?
- Bằng chứng nào chứng minh người phù hợp đã review và phê duyệt?

Ownership không đồng nghĩa một cá nhân phải tự viết, tự review và tự vận hành mọi thứ. Đây là cách phân định trách nhiệm chuyên môn và bảo đảm thay đổi được xem xét bởi người có năng lực phù hợp.

### 1.3. Liên hệ với ranh giới tin cậy và đặc quyền tối thiểu

Các tệp workflow, script và policy thường nằm trên đường biên giữa mã không tin cậy và hệ thống có quyền cao. Người có quyền thay đổi chúng có thể gián tiếp thay đổi:

- Quyền đọc hoặc ghi của job token.
- Secret và credential được đưa vào môi trường.
- Runner được chọn và tài nguyên mạng có thể truy cập.
- Action, plugin, image và dependency được thực thi.
- Artifact được ký, publish hoặc deploy.
- Điều kiện phê duyệt và security gate.

Do đó, ownership cần phản ánh mức ảnh hưởng của thành phần. Thay đổi workflow có quyền phát hành production cần được review bởi nhóm sở hữu nền tảng CI/CD và nhóm chịu trách nhiệm về bảo mật hoặc phát hành, theo chính sách của tổ chức.

## 2. Xác định phạm vi cần ownership

### 2.1. Lập danh mục theo chức năng và mức ảnh hưởng

Bắt đầu bằng cách phân loại tệp theo chức năng. Không chỉ dựa vào phần mở rộng hoặc tên thư mục; một script trong `tools/` có thể có quyền publish, trong khi một tệp YAML khác chỉ chứa cấu hình tài liệu.

| Nhóm thành phần | Ví dụ đường dẫn | Rủi ro nếu thay đổi không được review đúng chuyên môn |
|---|---|---|
| Workflow CI/CD | `.github/workflows/` | Thay đổi trigger, quyền job, secret hoặc điều kiện phát hành |
| Action và workflow dùng chung | `.github/actions/`, `.github/workflows/reusable-*.yml` | Mở rộng quyền cho nhiều repository hoặc thực thi mã bên thứ ba |
| Script build và release | `scripts/build/`, `scripts/release/` | Thay đổi lệnh, nguồn đầu vào hoặc đích publish |
| Cấu hình container | `Dockerfile`, `containers/` | Thay đổi base image, quyền runtime hoặc nội dung image |
| Dependency | `package.json`, lockfile, manifest | Thêm nguồn mã, thay phiên bản hoặc chạy script cài đặt |
| Thư viện build | `build-logic/`, `buildSrc/`, plugin nội bộ | Ảnh hưởng hàng loạt dự án tiêu thụ |
| IaC và cấu hình triển khai | `infra/`, `deploy/`, `charts/` | Mở quyền cloud, thay đổi mạng hoặc triển khai sai môi trường |
| Chính sách bảo mật | `policies/`, `security/` | Nới lỏng kiểm soát hoặc tạo ngoại lệ quá rộng |
| Quy tắc repository | `.github/CODEOWNERS`, template, policy config | Làm suy yếu cơ chế review và bảo vệ nhánh |

Danh mục cần gắn với repository và hệ thống thực tế. Nếu cùng một thành phần được sinh tự động, xác định nguồn chuẩn (source of truth) và chủ sở hữu của cả nguồn lẫn quy trình sinh.

### 2.2. Phân loại theo mức độ nhạy cảm

Có thể dùng ba mức để bắt đầu:

- **Thông thường:** thay đổi có phạm vi hẹp, không tác động đến quyền, phát hành hoặc policy chung.
- **Quan trọng:** thay đổi workflow, build logic, dependency, runner hoặc cấu hình triển khai trong phạm vi một nhóm sản phẩm.
- **Nhạy cảm:** thay đổi quyền production, secret access, khóa ký, policy toàn tổ chức, security gate, trust policy hoặc cơ chế phê duyệt.

Mức độ nhạy cảm quyết định nhóm review và số phê duyệt cần có. Một tệp có thể thuộc nhiều mức tùy phần nội dung thay đổi. Ví dụ, thay đổi timeout của job có thể là thông thường; thay đổi `permissions` để cấp quyền ghi package có thể là nhạy cảm.

### 2.3. Ownership theo thành phần, không chỉ theo thư mục

Đường dẫn là cách tự động định tuyến review, nhưng rủi ro thường gắn với hành vi của thành phần. Một script có thể được gọi từ nhiều workflow; một policy có thể được import bởi nhiều repository; một thư viện dùng chung có thể tạo artifact cho nhiều nhóm.

Với mỗi thành phần, ghi lại:

- Mục đích và phạm vi sử dụng.
- Chủ sở hữu kỹ thuật và nhóm thay thế.
- Repository hoặc workflow tiêu thụ.
- Quyền và tài nguyên mà thành phần có thể sử dụng.
- Giao diện, đầu vào và đầu ra.
- Chính sách tương thích và phiên bản.
- Security gate và bằng chứng cần lưu.
- Quy trình xử lý sự cố và cập nhật khẩn cấp.

Nếu một thư viện được lưu ở repository riêng, ownership của repository đó phải phản ánh các nhóm tiêu thụ và người chịu trách nhiệm phát hành thư viện. Nếu thư viện được sao chép hoặc vendored vào nhiều nơi, cần có cách theo dõi nguồn và cập nhật để tránh các bản sao không còn được bảo trì.

## 3. Thiết kế mô hình ownership

### 3.1. Chọn chủ sở hữu phù hợp

Chủ sở hữu nên có đủ kiến thức và quyền hạn để đánh giá thay đổi. Các vai trò thường gặp:

| Thành phần | Chủ sở hữu chính | Nhóm có thể cần review bổ sung |
|---|---|---|
| Workflow và runner | CI/CD platform team | AppSec, nhóm vận hành |
| Script build và release | Build engineering | AppSec, release engineering |
| Thư viện build dùng chung | Nhóm phát triển thư viện | Đại diện nhóm tiêu thụ |
| Dependency policy | Supply chain security | Build platform, nhóm ngôn ngữ |
| IaC và cấu hình cloud | Cloud platform / infrastructure | Cloud security, SRE |
| Policy-as-code | Security engineering / policy owners | Platform, compliance |
| Quy tắc phát hành production | Release engineering | Service owner, security |
| CODEOWNERS và branch rules | Repository governance | Platform engineering |

Tên nhóm chỉ là ví dụ. Tổ chức cần dùng nhóm thực sự tồn tại và có quyền truy cập phù hợp.

Một chủ sở hữu có thể là team thay vì cá nhân để duy trì tính liên tục. Với thành phần có mức ảnh hưởng cao, nên có ít nhất một nhóm chính và một nhóm dự phòng. Tránh dùng một cá nhân duy nhất làm owner cho policy toàn tổ chức vì nghỉ phép, chuyển nhóm hoặc rời tổ chức có thể làm mọi thay đổi bị đình trệ.

### 3.2. Tách vai trò tác giả, reviewer và approver

Các vai trò cần được phân biệt:

- **Tác giả:** đề xuất thay đổi và cung cấp lý do, phạm vi, bằng chứng kiểm thử.
- **Code owner:** đánh giá tác động chuyên môn của thay đổi trong đường dẫn phụ trách.
- **Reviewer bảo mật:** đánh giá quyền, ranh giới tin cậy, secret, dependency và khả năng lạm dụng.
- **Approver:** người có thẩm quyền chấp nhận rủi ro hoặc cho phép thay đổi theo quy trình.
- **Maintainer:** chịu trách nhiệm vận hành và bảo trì thành phần sau khi hợp nhất.

Một người có thể giữ nhiều vai trò trong một nhóm nhỏ, nhưng với thay đổi nhạy cảm nên tránh để cùng một người đề xuất và tự phê duyệt toàn bộ. Quy tắc phân tách nhiệm vụ cần được phản ánh trong branch protection hoặc ruleset.

### 3.3. Dùng ownership mặc định và ownership chuyên biệt

Một mô hình dễ bảo trì thường có:

1. Chủ sở hữu mặc định cho phần còn lại của repository.
2. Chủ sở hữu chuyên biệt cho workflow và script build.
3. Chủ sở hữu cho thư viện dùng chung.
4. Chủ sở hữu cho IaC, cấu hình triển khai và môi trường.
5. Chủ sở hữu cho policy và cấu hình bảo mật.
6. Chủ sở hữu cho chính tệp định nghĩa ownership.

Mẫu này giúp các đường dẫn nhạy cảm được định tuyến tới chuyên gia trong khi các tệp thông thường vẫn có người chịu trách nhiệm.

Tránh gán mọi thư mục cho một nhóm tổng quát. Ownership quá rộng khiến reviewer nhận nhiều yêu cầu không thuộc chuyên môn; ownership quá chi tiết tạo nhiều quy tắc khó hiểu và khó cập nhật.

### 3.4. Thiết lập người thay thế và thời gian phản hồi

Ownership chỉ hoạt động nếu có người phản hồi. Xác định:

- Nhóm dự phòng khi owner chính không sẵn sàng.
- Kênh hoặc quy trình yêu cầu review khẩn cấp.
- Thời gian phản hồi mục tiêu theo mức độ nhạy cảm.
- Cách xử lý khi không có reviewer đủ chuyên môn.
- Cách chuyển giao ownership khi nhóm hoặc thành phần thay đổi.
- Người chịu trách nhiệm rà soát danh sách owner định kỳ.

Không nên giải quyết tình trạng thiếu owner bằng cách bỏ yêu cầu review. Nếu không có người phù hợp, chuyển yêu cầu tới nhóm governance hoặc người chịu trách nhiệm rủi ro để chỉ định reviewer tạm thời có thẩm quyền.

## 4. CODEOWNERS và cơ chế định tuyến review

### 4.1. CODEOWNERS hoạt động như thế nào?

Nhiều nền tảng quản lý mã hỗ trợ tệp `CODEOWNERS` để ánh xạ đường dẫn tới người hoặc nhóm chịu trách nhiệm. Khi pull request thay đổi đường dẫn được khai báo, nền tảng có thể tự động yêu cầu review từ owner.

Với GitHub, tệp có thể đặt tại một trong các vị trí được nền tảng hỗ trợ như `.github/CODEOWNERS`, thư mục gốc hoặc `docs/`; nền tảng sử dụng tệp hợp lệ đầu tiên theo thứ tự tìm kiếm của mình. Hãy kiểm tra tài liệu và hành vi của nền tảng đang dùng trước khi chọn vị trí. Ví dụ dưới đây đặt tệp tại `.github/CODEOWNERS`.

CODEOWNERS giúp định tuyến yêu cầu review. Bản thân tệp không tự bảo đảm rằng pull request bị chặn khi chưa có phê duyệt. Cần cấu hình branch protection hoặc ruleset để yêu cầu phê duyệt từ code owner đối với nhánh được bảo vệ.

### 4.2. Ví dụ CODEOWNERS

Ví dụ sau minh họa một repository có nhóm sở hữu nền tảng CI/CD, thư viện build và chính sách bảo mật:

```text
# Owner mặc định cho repository
* @acme/service-maintainers

# Workflow và action có thể điều khiển quyền thực thi
/.github/workflows/ @acme/ci-platform
/.github/actions/ @acme/ci-platform

# Chính tệp ownership cần được bảo vệ
/.github/CODEOWNERS @acme/repository-governance

# Script build và release
/scripts/build/ @acme/build-platform
/scripts/release/ @acme/release-engineering

# Thư viện build và plugin nội bộ
/build-logic/ @acme/build-platform

# Chính sách bảo mật và dependency
/policies/ @acme/supply-chain-security
/security/ @acme/appsec

# Cấu hình hạ tầng và triển khai
/infra/ @acme/cloud-platform
/deploy/ @acme/release-engineering
```

Các handle trong ví dụ là placeholder. Khi áp dụng, thay bằng user hoặc team thực tế có quyền truy cập repository.

### 4.3. Thứ tự và phạm vi pattern

Trong CODEOWNERS của GitHub, pattern gần với cú pháp `.gitignore` nhưng có một số khác biệt; ví dụ, không hỗ trợ phủ định bằng `!` hoặc character ranges. Pattern phân biệt chữ hoa và chữ thường. Nếu nhiều dòng khớp cùng một đường dẫn, dòng khớp cuối cùng quyết định owner cuối cùng cho đường dẫn đó.

Do đó:

- Đặt quy tắc tổng quát trước, quy tắc chuyên biệt sau.
- Kiểm tra pattern với các đường dẫn thực tế, gồm file ở thư mục gốc và thư mục lồng nhau.
- Tránh giả định rằng pattern của một công cụ lint hoặc glob thư viện sẽ giống hoàn toàn CODEOWNERS.
- Không dùng pattern phủ định để cố gắng bỏ một tệp khỏi ownership nếu nền tảng không hỗ trợ.
- Kiểm tra trường hợp tên file có chữ hoa, dấu chấm hoặc thư mục lồng nhau.
- Xác nhận nhóm được gán có quyền phù hợp trong repository.

Một pattern rộng đặt sau pattern chuyên biệt có thể ghi đè owner mong muốn. Vì vậy, review thay đổi CODEOWNERS phải kiểm tra kết quả khớp cuối cùng, không chỉ đọc từng dòng riêng lẻ.

### 4.4. Bảo vệ chính tệp CODEOWNERS

Nếu bất kỳ người có quyền ghi nào cũng có thể sửa CODEOWNERS và xóa owner khỏi workflow hoặc policy, cơ chế ownership có thể bị vô hiệu hóa bằng chính thay đổi mà nó cần kiểm soát.

Gán chính tệp CODEOWNERS cho nhóm repository governance hoặc nhóm quản trị tin cậy. Kết hợp với branch protection để yêu cầu owner phê duyệt thay đổi của tệp này. Nếu nền tảng có ruleset hoặc quyền quản trị riêng, bảo vệ cả thay đổi cấu hình ruleset và quyền bypass.

Không để một thay đổi đồng thời:
- Xóa owner của thư mục nhạy cảm.
- Nới lỏng yêu cầu review.
- Sửa workflow để bỏ qua security gate.
- Hợp nhất thay đổi đó mà không có phê duyệt độc lập.

Các thay đổi này cần được xem là thay đổi policy nhạy cảm và review theo quy trình riêng.

### 4.5. Xác minh owner có thể nhận và thực hiện review

Một pattern hợp lệ về cú pháp vẫn có thể không hoạt động như mong muốn nếu team không có quyền repository hoặc thành viên không còn hoạt động.

Định kỳ kiểm tra:

- Team tồn tại và có quyền đọc hoặc ghi phù hợp.
- Thành viên có thể truy cập repository.
- Nhóm có ít nhất một reviewer đang hoạt động.
- Owner được tự động yêu cầu khi pull request thay đổi đường dẫn.
- Owner có thể xem diff và các bằng chứng cần thiết.
- Quy tắc yêu cầu approval thực sự chặn merge khi chưa đủ phê duyệt.
- Thành viên không thể bypass yêu cầu theo quyền ngoài dự kiến.

Nên có kiểm tra tự động hoặc báo cáo định kỳ để phát hiện owner không tồn tại, nhóm không có thành viên hoặc đường dẫn nhạy cảm chưa được gán.

## 5. Kết hợp ownership với bảo vệ nhánh và ruleset

### 5.1. Yêu cầu phê duyệt code owner

Để review có hiệu lực, cấu hình nhánh hoặc ruleset cần yêu cầu:

- Pull request thay vì push trực tiếp vào nhánh được bảo vệ.
- Số lượng approval tối thiểu theo mức rủi ro.
- Approval từ code owner cho các đường dẫn được quản lý.
- Các kiểm tra trạng thái bắt buộc phải thành công.
- Giải quyết conversation trước khi merge.
- Xem xét lại approval khi có commit mới làm thay đổi nội dung đã review.
- Giới hạn quyền bypass và ghi audit cho ngoại lệ.

Tên tùy chọn và hành vi khác nhau giữa các nền tảng. Với GitHub, có thể bật yêu cầu approval từ code owner trong branch protection hoặc ruleset; chỉ khai báo CODEOWNERS mà không bật yêu cầu này sẽ không tạo hàng rào merge bắt buộc.

### 5.2. Bảo vệ approval khỏi thay đổi sau review

Một approval chỉ có giá trị với nội dung reviewer đã xem. Nếu tác giả push thêm commit sau khi được duyệt, nền tảng cần có chính sách làm mất hiệu lực approval cũ hoặc yêu cầu phê duyệt lại theo quy tắc.

Đặc biệt chú ý khi thay đổi cuối cùng tác động đến:

- `permissions` của workflow.
- Danh sách secret hoặc môi trường được truy cập.
- Action, plugin hoặc image được sử dụng.
- Điều kiện phát hành hoặc deploy.
- Dependency và lockfile.
- Policy-as-code hoặc exception.
- CODEOWNERS và branch rules.

Review cần xem diff mới nhất, kết quả kiểm tra gắn với commit hiện tại và trạng thái phê duyệt cuối cùng. Không dựa vào approval được tạo trước khi thay đổi nhạy cảm được thêm vào pull request.

### 5.3. Quyền bypass và tài khoản quản trị

Một số nền tảng cho phép administrator hoặc role đặc biệt bỏ qua branch protection. Quyền này cần được giới hạn, giám sát và chỉ dùng trong trường hợp có quy trình khẩn cấp.

- Giảm số tài khoản có quyền bypass.
- Tách quyền quản trị repository khỏi quyền phát hành production nếu phù hợp.
- Ghi lý do, người phê duyệt và mã sự cố khi bypass.
- Yêu cầu review hậu kiểm cho thay đổi khẩn cấp.
- Kiểm tra định kỳ audit log để phát hiện bypass ngoài quy trình.
- Bảo vệ policy và ruleset khỏi việc tự sửa trong cùng pull request thông thường.

Nếu một tài khoản hoặc token có thể sửa CODEOWNERS, tắt yêu cầu approval và hợp nhất thay đổi, ownership trên giấy sẽ không bảo vệ được kho mã. Mô hình quyền quản trị cần được xem xét cùng với ownership.

### 5.4. Security gate và code ownership

Ownership quyết định ai cần review; security gate cung cấp bằng chứng kỹ thuật về chất lượng và rủi ro. Hai cơ chế bổ trợ nhau:

| Thành phần | Vai trò |
|---|---|
| CODEOWNERS | Định tuyến review tới người có trách nhiệm |
| Branch protection / ruleset | Buộc đáp ứng điều kiện review trước merge |
| Required status checks | Chặn merge khi kiểm tra bắt buộc thất bại |
| Security scanning | Phát hiện vấn đề mã nguồn, secret, dependency và cấu hình |
| Policy-as-code | Đánh giá thay đổi theo quy tắc đã định |
| Audit log | Lưu bằng chứng về người review, phê duyệt và bypass |

Không dùng approval của code owner để thay thế kiểm tra tự động. Ngược lại, kết quả scanner xanh không thay thế việc review tác động nghiệp vụ hoặc thay đổi quyền.

## 6. Ownership cho workflow và cấu hình pipeline

### 6.1. Workflow có quyền thực thi

Workflow quyết định sự kiện nào kích hoạt job, mã nào được chạy, job nhận quyền gì và artifact đi đâu. Vì vậy, owner cần hiểu:

- Trigger và điều kiện lọc.
- Quyền mặc định và quyền riêng của từng job.
- Secret và credential được cấp.
- Runner label, môi trường và network access.
- Action hoặc workflow tái sử dụng.
- Artifact, cache và registry.
- Security gate và điều kiện bypass.
- Phê duyệt môi trường và bước triển khai.

Một thay đổi chỉ sửa tên job có thể ít rủi ro; thay đổi `pull_request_target`, quyền token, secret inheritance hoặc runner có quyền cao cần review kỹ hơn. CODEOWNERS định tuyến theo đường dẫn, còn checklist review cần nhận diện nội dung nhạy cảm bên trong tệp.

### 6.2. Script build, release và deploy

Script thường là nơi thực thi logic mà workflow gọi. Owner cần kiểm tra:

- Đầu vào có thể đến từ pull request hoặc dữ liệu bên ngoài.
- Cách xử lý biến môi trường và lệnh shell.
- Dependency và công cụ được gọi.
- Quyền file, process và network.
- Credential có thể được đọc.
- Đích upload hoặc deploy.
- Cách xử lý lỗi, retry và cleanup.
- Tính tái lập và khả năng truy vết của build.

Nếu script build được nhiều workflow gọi, thay đổi có thể mở rộng ảnh hưởng vượt repository hiện tại. Yêu cầu reviewer đánh giá các caller quan trọng và kiểm tra hợp đồng đầu vào/đầu ra.

### 6.3. Cấu hình runner và môi trường

Cấu hình runner có thể thay đổi mức cô lập và quyền của mọi job được phân bổ vào đó. Owner cần hiểu:

- Runner dùng một lần hay tái sử dụng.
- Nhóm repository được phép sử dụng.
- Quyền truy cập mạng và hệ thống nội bộ.
- Volume, cache và workspace dùng chung.
- Docker socket hoặc container runtime.
- Credential của host và workload identity.
- Cơ chế cập nhật, cleanup và thu hồi runner.

Thay đổi runner label hoặc pool assignment có thể chuyển job không tin cậy sang máy có quyền cao. Vì vậy, owner cần xem cả luồng phân bổ job và chính sách trust của runner.

## 7. Ownership cho thư viện dùng chung

### 7.1. Vì sao thư viện dùng chung cần quy trình riêng?

Thư viện build, plugin, action và workflow tái sử dụng thường được nhiều repository tiêu thụ. Một thay đổi có thể tác động đến nhiều nhóm cùng lúc, kể cả nhóm không tham gia pull request.

Các rủi ro thường gặp:

- Thay đổi mặc định làm mở rộng quyền job.
- Thay đổi cách resolve dependency làm build không tái lập.
- Cập nhật action hoặc image không tương thích.
- Thay đổi script publish khiến artifact được ghi sai nơi.
- Thay đổi cache key làm lẫn dữ liệu giữa mức tin cậy.
- Thay đổi policy chung làm các repository mất security gate.
- Phiên bản mới phá vỡ quy trình release của consumer.

Owner của thư viện cần hiểu không chỉ mã nguồn mà còn cách consumer sử dụng thư viện, cam kết tương thích và quy trình phát hành.

### 7.2. Thiết lập hợp đồng với consumer

Mỗi thư viện dùng chung nên công bố:

- Mục đích và các trường hợp sử dụng được hỗ trợ.
- API hoặc input/output contract.
- Quyền cần thiết và dữ liệu được xử lý.
- Phiên bản tương thích và chính sách deprecation.
- Các thay đổi breaking.
- Cách kiểm thử và xác minh.
- Cách phát hành, ký và truy xuất provenance.
- Kênh báo lỗi và chủ sở hữu vận hành.

Consumer không nên phải đọc toàn bộ mã nguồn mới hiểu được thư viện sẽ sử dụng quyền nào. Hợp đồng cần nêu rõ nếu thư viện yêu cầu token, secret, network access hoặc quyền ghi.

### 7.3. Quy trình review và phát hành thư viện

Một quy trình phù hợp có thể gồm:

1. Tác giả mô tả mục tiêu, phạm vi ảnh hưởng và consumer dự kiến.
2. Code owner của thư viện review thiết kế, API và tính tương thích.
3. Platform hoặc security owner review nếu thay đổi quyền, credential, runner hoặc policy.
4. CI chạy unit test, integration test và kiểm tra tương thích với consumer đại diện.
5. Security gate kiểm tra dependency, secret, cấu hình và artifact.
6. Phiên bản được tạo theo quy tắc versioning và gắn với commit đã review.
7. Artifact được publish với digest và provenance.
8. Consumer cập nhật phiên bản qua pull request có review.

Không phát hành trực tiếp từ nhánh hoặc commit chưa được kiểm tra. Nếu thư viện có quyền ảnh hưởng tới pipeline phát hành, kiểm soát danh tính publisher và quyền ghi registry phải được quản lý riêng.

### 7.4. Kiểm tra tương thích và tác động lan truyền

Trước khi thay đổi thư viện dùng chung, xác định các consumer có thể bị ảnh hưởng. Có thể dùng:

- Danh sách repository đang import hoặc gọi thư viện.
- Kiểm thử contract và integration.
- Ma trận phiên bản runtime hoặc nền tảng được hỗ trợ.
- Kiểm tra thay đổi API và cấu hình mặc định.
- Changelog nêu rõ hành vi và quyền mới.
- Thử nghiệm canary với một nhóm consumer.
- Cơ chế rollback hoặc pin về phiên bản trước.

Không cần chạy toàn bộ ma trận consumer cho mọi thay đổi nhỏ, nhưng thay đổi quyền, cách xử lý secret, nguồn dependency hoặc hành vi phát hành cần phạm vi kiểm thử rộng hơn.

### 7.5. Tránh ownership tập trung tạo điểm nghẽn

Một nhóm nền tảng có thể sở hữu thư viện nhưng không phải là người duy nhất có thể đóng góp. Có thể cho phép nhóm tiêu thụ đề xuất thay đổi, trong khi owner thư viện chịu trách nhiệm review hợp đồng và phát hành.

Mô hình này cần:

- Quy tắc đóng góp rõ ràng.
- Reviewer dự phòng.
- SLA review theo mức ảnh hưởng.
- Quy trình deprecation.
- Kênh thông báo thay đổi.
- Danh sách consumer và chủ sở hữu của họ.

Ownership tập trung vào trách nhiệm bảo đảm chất lượng, không nhất thiết tập trung toàn bộ quyền tác giả.

## 8. Ownership cho policy-as-code và quy tắc bảo mật

### 8.1. Chính sách cũng cần owner chuyên môn

Policy-as-code có thể kiểm tra workflow, IaC, container, dependency, artifact provenance hoặc điều kiện triển khai. Thay đổi policy có thể làm kiểm soát nghiêm hơn hoặc nới lỏng hàng loạt.

Ví dụ:

- Quy tắc cấm image không có digest.
- Chính sách chỉ cho phép registry được phê duyệt.
- Quy tắc yêu cầu workload identity ngắn hạn.
- Điều kiện bắt buộc provenance trước deploy.
- Ngưỡng severity của dependency scanning.
- Quy tắc giới hạn quyền job.
- Danh sách ngoại lệ và thời hạn hiệu lực.

Owner cần hiểu mục tiêu kiểm soát, phạm vi áp dụng, false positive, cách xử lý ngoại lệ và tác động tới các nhóm tiêu thụ.

### 8.2. Tách người định nghĩa policy và người xin ngoại lệ

Nhóm sở hữu policy xác định tiêu chuẩn và cách đánh giá. Nhóm sản phẩm có thể yêu cầu ngoại lệ với lý do và thời hạn, nhưng không nên tự sửa policy chung để bỏ qua kiểm soát cho riêng mình.

Một ngoại lệ cần có:

- Thành phần và phạm vi áp dụng.
- Rủi ro được chấp nhận.
- Lý do nghiệp vụ.
- Biện pháp bù trừ.
- Người có thẩm quyền phê duyệt.
- Ngày hết hạn và điều kiện xem xét lại.
- Bằng chứng audit.

Ngoại lệ nên được biểu diễn rõ trong dữ liệu có cấu trúc, được owner policy review và có kiểm tra tự động về thời hạn. Tránh hardcode ngoại lệ vào rule tổng quát mà không có chủ sở hữu.

### 8.3. Kiểm thử policy trước khi áp dụng rộng

Một thay đổi policy cần kiểm tra cả trường hợp được phép và bị chặn:

- Bộ dữ liệu hợp lệ vẫn qua gate.
- Trường hợp vi phạm bị chặn.
- Ngoại lệ còn hiệu lực được xử lý đúng scope.
- Ngoại lệ hết hạn bị từ chối.
- Thay đổi không vô tình bỏ qua đường dẫn hoặc loại tài nguyên.
- Policy có kết quả ổn định với cùng đầu vào.
- Kết quả có thể giải thích và liên kết với phiên bản policy.

Với policy áp dụng toàn tổ chức, nên dùng môi trường thử nghiệm, chế độ audit hoặc triển khai theo nhóm trước khi bật chế độ enforce toàn diện. Owner cần phê duyệt thay đổi về logic và phạm vi enforcement.

### 8.4. Bảo vệ policy engine và nguồn policy

Policy engine chỉ đáng tin nếu nguồn policy, phiên bản và dữ liệu đầu vào được bảo vệ. Kiểm soát:

- Ai có quyền sửa policy repository.
- Ai có quyền phát hành policy bundle.
- Phiên bản policy nào được triển khai.
- Digest hoặc chữ ký của bundle.
- Danh tính workload nạp policy.
- Cách rollback khi policy gây gián đoạn.
- Log của quyết định allow/deny.

Không cho job thông thường có quyền tự thay đổi policy đang được dùng để kiểm tra chính job đó. Quyền publish policy bundle nên được tách khỏi quyền chạy kiểm thử và có review bắt buộc.

## 9. Quy trình review cho thay đổi nhạy cảm

### 9.1. Thông tin tác giả cần cung cấp

Một pull request thay đổi workflow, thư viện dùng chung hoặc policy nên nêu:

- Mục tiêu và lý do thay đổi.
- Đường dẫn và thành phần bị ảnh hưởng.
- Repository, workflow hoặc consumer chịu tác động.
- Quyền, secret, runner và tài nguyên thay đổi.
- Dependency, action hoặc image mới.
- Kết quả test và security scan.
- Rủi ro còn lại và cách rollback.
- Ngoại lệ được yêu cầu, nếu có.

Thông tin này giúp owner hiểu tác động mà không phải suy luận chỉ từ diff.

### 9.2. Checklist dành cho code owner

**Nguồn và tính toàn vẹn**

- Thay đổi có đến từ nhánh và tác giả phù hợp không?
- Workflow, action và image có được ghim vào phiên bản đã xác minh không?
- Dependency và lockfile có thay đổi ngoài mục đích không?
- Có script hoặc cấu hình mới được thực thi không?

**Quyền và ranh giới tin cậy**

- Job có nhận thêm quyền hoặc secret không?
- Runner có thay đổi trust level hoặc network access không?
- Có dữ liệu từ pull request được chuyển vào lệnh hoặc script không?
- Thành phần dùng chung có sử dụng quyền của service account không?
- Có đường gọi gián tiếp tới publish, ký hoặc deploy không?

**Security gate và phát hành**

- Required checks có còn được áp dụng?
- Có thể bỏ qua review hoặc gate bằng cấu hình mới không?
- Artifact có digest, provenance và quy trình ký phù hợp?
- Deployment có kiểm tra nguồn và phê duyệt không?
- Có bằng chứng audit và phương án rollback?

**Tác động và bảo trì**

- Consumer nào có thể bị ảnh hưởng?
- Có thay đổi breaking hoặc mặc định mới không?
- Có tài liệu, changelog và migration hướng dẫn?
- Có owner và reviewer dự phòng?
- Có kế hoạch cập nhật hoặc hết hạn ngoại lệ?

### 9.3. Review nhiều chuyên môn

Một thay đổi có thể cần nhiều owner. Ví dụ, sửa workflow phát hành có thể cần:

- CI platform owner để đánh giá runner và quyền job.
- AppSec để đánh giá trust boundary và secret.
- Release engineering để đánh giá quy trình publish và deploy.
- Service owner để đánh giá ảnh hưởng tới ứng dụng.

Không nên mặc định một approval từ bất kỳ owner nào cũng thay thế được tất cả chuyên môn. Ruleset có thể yêu cầu số lượng approval hoặc nhóm review cụ thể; với các yêu cầu liên nhóm phức tạp, có thể dùng quy trình approval riêng hoặc policy check xác minh sự hiện diện của các phê duyệt cần thiết.

### 9.4. Phê duyệt khẩn cấp

Sự cố bảo mật có thể cần thay đổi nhanh. Quy trình khẩn cấp nên quy định:

- Ai có quyền yêu cầu và phê duyệt.
- Nhóm owner thay thế khi owner chính không sẵn sàng.
- Phạm vi thay đổi được phép.
- Security check tối thiểu không được bỏ.
- Cách ghi nhận lý do và bằng chứng.
- Thời hạn review hậu kiểm.
- Cách hoàn nguyên nếu thay đổi gây tác động phụ.

Khẩn cấp không nên trở thành nhãn chung để bỏ qua review. Bất kỳ bypass nào cũng cần có audit và hậu kiểm bởi owner phù hợp.

## 10. Duy trì ownership theo vòng đời

### 10.1. Rà soát định kỳ

Ownership thay đổi khi tổ chức, kiến trúc hoặc trách nhiệm vận hành thay đổi. Định kỳ kiểm tra:

- Owner còn tồn tại và hoạt động.
- Team có reviewer dự phòng.
- Quyền truy cập repository phù hợp.
- Đường dẫn mới đã được gán owner.
- Tệp nhạy cảm không bị rơi vào quy tắc mặc định quá rộng.
- Các workflow hoặc thư viện cũ đã được retire hoặc chuyển owner.
- Quy tắc branch protection và CODEOWNERS còn khớp.
- Ngoại lệ policy đã hết hạn hoặc cần gia hạn có phê duyệt.

Có thể kết hợp rà soát theo lịch với trigger khi có thay đổi nhân sự, repository mới hoặc kiến trúc pipeline mới.

### 10.2. Ownership cho tệp và thành phần được sinh tự động

Một số tệp được tạo từ template hoặc generator. Không nên chỉ gán owner cho tệp đầu ra nếu nguồn sinh mới là nơi quyết định nội dung.

Xác định:

- Template hoặc schema gốc.
- Generator và phiên bản.
- Repository chứa nguồn chuẩn.
- Người chịu trách nhiệm phát hành generator.
- Quy trình đồng bộ các repository tiêu thụ.
- Cách xác minh tệp đầu ra khớp với nguồn chuẩn.

Nếu người dùng sửa trực tiếp tệp được sinh, thay đổi có thể bị ghi đè ở lần generate tiếp theo. Ownership cần hướng review về nguồn chuẩn và quy trình tạo ra tệp.

### 10.3. Chuyển giao và ngừng sử dụng

Khi một thư viện, workflow hoặc policy chuyển sang nhóm khác:

1. Xác định owner mới và ngày chuyển giao.
2. Bàn giao tài liệu, dependency, consumer và quyền cần thiết.
3. Cập nhật CODEOWNERS và danh sách liên hệ.
4. Chuyển quyền publish, ký và vận hành theo nguyên tắc tối thiểu.
5. Kiểm tra branch rules và workflow liên quan.
6. Thông báo consumer nếu API hoặc trách nhiệm hỗ trợ thay đổi.
7. Xác minh owner cũ không còn quyền không cần thiết.

Khi ngừng sử dụng, loại bỏ trigger và quyền của thành phần, cập nhật consumer và lưu bằng chứng cần thiết. Không chỉ xóa thư mục mà bỏ quên service account, registry permission hoặc policy bundle vẫn còn hoạt động.

## 11. Kiểm chứng cơ chế ownership

### 11.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Workflow nhạy cảm không có owner | CODEOWNERS chuyên biệt | Mở PR thay đổi workflow thử | Đúng team được yêu cầu review |
| CODEOWNERS bị sửa để bỏ owner | Owner riêng cho CODEOWNERS và branch rule | Thử thay đổi owner của chính tệp | PR cần phê duyệt từ governance |
| Approval không bắt buộc | Branch protection / ruleset | Thử merge khi thiếu code owner approval | Merge bị chặn |
| Approval cũ còn hiệu lực sau commit mới | Dismiss stale approval hoặc yêu cầu approval mới nhất | Push thay đổi sau khi được duyệt | Approval cũ không đủ để merge |
| Team owner không còn hoạt động | Rà soát membership và quyền | Kiểm tra owner team và reviewer | Có owner hợp lệ, nhận được request |
| Thư viện dùng chung thay đổi breaking | Contract test và consumer review | Thay API trong branch thử | CI phát hiện hoặc yêu cầu approval phù hợp |
| Policy bị nới lỏng ngoài quy trình | Owner policy và test policy | Thử thay đổi rule hoặc exception | Review và policy check chặn thay đổi thiếu phê duyệt |
| Quyền bypass quá rộng | Giới hạn admin và audit | Kiểm tra ruleset, audit event | Bypass được giới hạn và truy vết |
| Tệp mới chưa được gán owner | Kiểm tra coverage ownership | Thêm đường dẫn nhạy cảm thử nghiệm | Báo lỗi hoặc yêu cầu bổ sung owner |

### 11.2. Kiểm tra coverage của ownership

Tạo danh sách đường dẫn nhạy cảm và xác minh từng đường dẫn có owner cụ thể. Không chỉ kiểm tra rằng tệp CODEOWNERS tồn tại.

Có thể thực hiện bằng cách:

- Liệt kê workflow, script release, policy, IaC và thư viện build.
- So khớp từng đường dẫn với pattern.
- Kiểm tra owner cuối cùng sau khi áp dụng thứ tự pattern.
- Xác minh team có quyền và thành viên đang hoạt động.
- Mở pull request thử trên repository kiểm tra.
- Xác nhận đúng owner được yêu cầu và merge bị chặn nếu thiếu approval.

Công cụ kiểm tra cần mô phỏng đúng cú pháp của nền tảng. Một script dùng glob thông thường có thể đưa ra kết quả khác với CODEOWNERS nếu khác quy tắc pattern hoặc thứ tự ưu tiên.

### 11.3. Kiểm tra quyền và đường bypass

Ownership có thể bị vô hiệu hóa nếu người có quyền quản trị có thể merge hoặc sửa ruleset mà không cần approval. Kiểm tra:

- Ai có quyền quản trị repository và tổ chức?
- Ai có thể sửa branch protection hoặc ruleset?
- Ai có thể bypass required review?
- Token automation có quyền merge hoặc thay đổi policy không?
- Có audit event cho thay đổi cấu hình và bypass không?
- Có quy trình hậu kiểm và thông báo cho owner không?

Kiểm tra bằng tài khoản thử nghiệm hoặc môi trường sandbox. Không cố tình bỏ qua policy trên nhánh production để chứng minh rủi ro.

## 12. Những sai lầm thường gặp

**Chỉ thêm CODEOWNERS mà không bật required review.** Nền tảng có thể yêu cầu owner review nhưng vẫn cho merge khi thiếu approval nếu branch rule không bắt buộc. Kiểm tra cả cơ chế định tuyến và cơ chế chặn.

**Dùng một nhóm owner cho mọi đường dẫn.** Reviewer không có đủ chuyên môn và nhóm trung tâm trở thành điểm nghẽn. Phân loại theo thành phần và mức ảnh hưởng.

**Không bảo vệ chính CODEOWNERS.** Người thay đổi có thể xóa owner khỏi tệp nhạy cảm. Gán ownership cho tệp này và bảo vệ branch rule.

**Coi approval là bằng chứng duy nhất.** Reviewer có thể không thấy commit cuối hoặc không có kết quả scanner. Kết hợp approval với required checks và yêu cầu review lại khi nội dung thay đổi.

**Gán owner cho người không có quyền repository.** Quy tắc có thể không tạo được yêu cầu review như dự kiến. Xác minh quyền và membership của team.

**Không có owner dự phòng.** Một người vắng mặt có thể làm dừng mọi thay đổi. Dùng team có nhiều reviewer và quy trình thay thế.

**Bỏ qua consumer của thư viện dùng chung.** Thay đổi có thể phá vỡ nhiều pipeline. Duy trì danh sách consumer, contract test và chính sách versioning.

**Cho nhóm sản phẩm tự sửa policy chung để bỏ qua gate.** Điều này tạo xung đột lợi ích. Tách owner policy khỏi người xin ngoại lệ và lưu thời hạn.

**Không kiểm tra quyền bypass.** Administrator hoặc token automation có thể vô hiệu hóa ownership. Giới hạn quyền và audit các lần sử dụng.

**Chỉ rà soát ownership khi có sự cố.** Owner không hoạt động hoặc đường dẫn mới không có owner có thể tồn tại lâu. Đặt lịch rà soát và kiểm tra tự động.

## 13. Danh sách tự kiểm tra

Trước khi áp dụng ownership cho repository hoặc thay đổi quy trình review, hãy xác nhận:

- [ ] Đã lập danh mục workflow, action, script build/release, IaC, dependency và policy.
- [ ] Đã phân loại đường dẫn theo chức năng và mức độ nhạy cảm.
- [ ] Mỗi thành phần quan trọng có owner kỹ thuật và nhóm dự phòng.
- [ ] Ownership phản ánh quyền và tác động thực tế của thành phần.
- [ ] CODEOWNERS hoặc cơ chế tương đương có pattern được kiểm tra theo cú pháp nền tảng.
- [ ] Quy tắc chuyên biệt được đặt đúng thứ tự và không bị pattern tổng quát ghi đè.
- [ ] Chính tệp CODEOWNERS và cấu hình branch rules có owner phù hợp.
- [ ] Team owner tồn tại, có quyền repository và reviewer đang hoạt động.
- [ ] Branch protection hoặc ruleset bắt buộc approval từ code owner.
- [ ] Approval được xem xét lại khi có commit mới theo chính sách.
- [ ] Required status checks và security gate vẫn bắt buộc.
- [ ] Quyền bypass được giới hạn, ghi audit và hậu kiểm.
- [ ] Thư viện dùng chung có contract, consumer list, versioning và quy trình phát hành.
- [ ] Policy-as-code có owner độc lập và quy trình ngoại lệ có thời hạn.
- [ ] Đã thử pull request để xác nhận đúng owner được yêu cầu và merge bị chặn khi thiếu approval.
- [ ] Có lịch rà soát ownership và quy trình chuyển giao khi nhóm hoặc thành phần thay đổi.

## Kết luận

Chủ sở hữu mã tạo ra trách nhiệm chuyên môn cho những thành phần quyết định cách pipeline thực thi, sử dụng quyền và phát hành artifact. CODEOWNERS giúp định tuyến review theo đường dẫn; branch protection và ruleset biến yêu cầu review thành điều kiện bắt buộc; ownership riêng cho thư viện dùng chung và policy-as-code giúp kiểm soát tác động lan rộng. Cơ chế chỉ đáng tin khi owner có năng lực, quyền truy cập và người thay thế phù hợp, đồng thời approval được gắn với đúng phiên bản thay đổi và không thể bị vô hiệu hóa bằng một đường bypass không kiểm soát. Khi ownership được duy trì và kiểm chứng thường xuyên, mỗi thay đổi nhạy cảm trong chuỗi CI/CD đều có người chịu trách nhiệm đánh giá và có bằng chứng để kiểm toán.

