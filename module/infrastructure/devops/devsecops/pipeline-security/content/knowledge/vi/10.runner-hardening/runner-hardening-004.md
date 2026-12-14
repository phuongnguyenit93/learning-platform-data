# Đăng ký máy chạy, bảo vệ token đăng ký và kiểm soát máy giả mạo

Runner là máy hoặc môi trường thực thi các job CI/CD. Với self-hosted runner, tổ chức chịu trách nhiệm cấp phát máy, đăng ký runner với nền tảng CI, quản lý credential, cập nhật hệ điều hành và thu hồi runner khi không còn sử dụng. Quy trình đăng ký là một ranh giới tin cậy quan trọng: người hoặc hệ thống có thể đăng ký runner vào repository hay organization có thể đưa một môi trường thực thi mới vào hệ thống. Nếu token đăng ký bị lộ hoặc runner giả mạo được chấp nhận, job có thể chạy trên máy do kẻ tấn công kiểm soát và làm lộ secret, source code hoặc artifact.

Trong phần **Bảo vệ máy chạy** của module `DEVSECOPS_PIPELINE_SECURITY`, chủ đề này tập trung vào **đăng ký máy chạy, bảo vệ token đăng ký và kiểm soát máy giả mạo**. Phạm vi module bao gồm bảo vệ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Vì vậy, cần kiểm soát ai có thể tạo runner, token nào được dùng để đăng ký, runner thuộc nhóm nào, job nào được phép sử dụng runner và bằng chứng nào xác nhận máy thực thi là máy đã được cấp phát.

## 1. Runner và vòng đời đăng ký

Runner nhận job từ hệ thống CI, thực thi các bước được định nghĩa trong workflow rồi gửi trạng thái và kết quả về nền tảng. Có hai mô hình phổ biến:

- **Hosted runner:** nền tảng CI cấp và quản lý môi trường thực thi. Tổ chức chủ yếu cấu hình loại runner, quyền job và dữ liệu được truyền vào.
- **Self-hosted runner:** tổ chức tự cấp phát và vận hành máy hoặc container chạy runner agent. Mô hình này hữu ích khi cần phần cứng riêng, môi trường mạng đặc thù hoặc công cụ nội bộ, nhưng làm tăng trách nhiệm bảo vệ máy và credential.

Một vòng đời self-hosted runner thường gồm:

1. Người quản trị hoặc hệ thống provisioning được ủy quyền yêu cầu đăng ký runner trong phạm vi repository, organization hoặc enterprise.
2. Nền tảng phát hành token đăng ký hoặc cấu hình JIT (just-in-time) dành cho runner.
3. Máy được cấp phát nhận thông tin đăng ký qua kênh provisioning được bảo vệ.
4. Runner agent đăng ký với nền tảng và nhận danh tính/credential riêng để kết nối, nhận job và báo trạng thái.
5. Runner được đưa vào runner group và gắn nhãn để workflow đủ điều kiện chọn.
6. Runner thực thi job theo chính sách, sau đó được giữ lại có kiểm soát hoặc bị hủy đăng ký và loại bỏ.
7. Hệ thống kiểm toán ghi nhận người yêu cầu, máy, nhóm, job và thời điểm thu hồi.

```mermaid
flowchart TD
    A["Provisioning được phê duyệt"] --> B["Yêu cầu token/JIT config"]
    B --> C["Cấp máy sạch"]
    C --> D["Đăng ký runner"]
    D --> E["Gán runner group và labels"]
    E --> F["Nhận và chạy job"]
    F --> G{"Ephemeral?"}
    G -->|Có| H["Deregister và hủy máy"]
    G -->|Không| I["Làm sạch, cập nhật và tái xác nhận"]
    H --> J["Đối chiếu inventory và audit"]
    I --> J
```

Đăng ký không phải thao tác cài phần mềm thông thường. Nó tạo ra một danh tính thực thi được nền tảng công nhận. Vì vậy, quyền tạo runner cần được quản lý giống quyền cấp service account hoặc credential cho một workload.

## 2. Phân biệt token đăng ký và credential của runner

Cần phân biệt ít nhất ba loại thông tin xác thực:

| Loại | Mục đích | Cách bảo vệ |
|---|---|---|
| Credential quản trị/API | Cho phép hệ thống provisioning yêu cầu token hoặc cấu hình runner | Scope tối thiểu, lưu trong secret manager, chỉ cấp cho dịch vụ provisioning |
| Registration token hoặc JIT configuration | Cho phép một máy đăng ký runner trong phạm vi được chỉ định | Ngắn hạn, dùng đúng một lần hoặc theo cơ chế JIT của nền tảng, truyền trực tiếp và không lưu lâu |
| Credential/danh tính runner sau đăng ký | Cho phép runner agent xác thực với nền tảng để nhận job và gửi trạng thái | Lưu trên đúng máy, hạn chế người đọc, không sao chép sang image hoặc máy khác, thu hồi khi hủy runner |

Với GitHub Actions, registration token dành cho self-hosted runner có thời hạn ngắn (một giờ) và được dùng cho một lần đăng ký. Token có thể được tạo ở phạm vi repository, organization hoặc enterprise tùy quyền và API được sử dụng. Phạm vi token quyết định runner được đăng ký ở đâu; vì vậy, token organization/enterprise cần được bảo vệ nghiêm ngặt hơn token chỉ dành cho một repository.

Sau khi đăng ký, runner agent có credential riêng để xác thực với GitHub. Credential này khác với registration token và khác với `GITHUB_TOKEN` được cấp cho job. `GITHUB_TOKEN` phục vụ các thao tác của workflow/job; nó không phải token đăng ký máy chạy. Không dùng lẫn ba loại thông tin này trong script provisioning hoặc tài liệu vận hành.

Một số nền tảng có cơ chế JIT tạo cấu hình đăng ký cho runner dùng một lần. Cấu hình JIT vẫn là dữ liệu nhạy cảm: người có được nó có thể khởi tạo runner trong phạm vi được cho phép. Chỉ truyền cấu hình đến máy vừa được cấp phát và hủy dữ liệu nhạy cảm sau khi đăng ký hoàn tất.

## 3. Vì sao token đăng ký có thể bị lạm dụng?

Token đăng ký cho phép một máy mới gia nhập nhóm runner được nền tảng tin cậy. Nếu token bị lấy cắp, kẻ tấn công có thể tìm cách đăng ký một runner do họ kiểm soát. Nếu runner đó được gắn vào nhóm hoặc nhãn mà workflow đặc quyền sử dụng, nền tảng có thể gửi job chứa source, secret hoặc quyền truy cập hệ thống nội bộ đến máy giả mạo.

Các đường rủi ro phổ biến:

- Token được ghi vào log provisioning, output lệnh, shell history hoặc hệ thống giám sát.
- Token được đặt trong image VM/container, startup script, cloud-init hoặc metadata có thể đọc bởi người dùng khác.
- Token được lưu trong repository secret dùng chung cho nhiều workflow hoặc nhiều repository.
- Credential quản trị có quyền tạo runner quá rộng bị lộ, cho phép kẻ tấn công tự tạo registration token.
- Runner image hoặc máy provisioning bị xâm nhập, làm lộ token và credential sau đăng ký.
- Snapshot hoặc image được tạo từ runner đã đăng ký chứa credential của runner trước đó.
- Token được cấp ở cấp organization/enterprise trong khi job chỉ cần runner cho một repository.
- Quy trình decommission chỉ tắt máy nhưng không hủy đăng ký runner, để lại danh tính cũ trong inventory.

Token ngắn hạn làm giảm khoảng thời gian có thể sử dụng, nhưng không làm token vô hại. Nếu token bị lấy trong thời gian còn hiệu lực, nó vẫn có thể được dùng để đăng ký máy trái phép. Vì vậy, kiểm soát nơi token xuất hiện và phạm vi quyền quan trọng hơn việc chỉ dựa vào thời hạn.

## 4. Máy giả mạo và runner không được phép

Máy giả mạo (rogue runner) là runner được đăng ký hoặc vận hành mà không nằm trong quy trình cấp phát, kiểm soát và giám sát đã được tổ chức phê duyệt. Runner giả mạo có thể xuất hiện do token đăng ký bị lộ, tài khoản quản trị bị chiếm, quyền tạo runner quá rộng hoặc máy hợp lệ bị thay thế bằng image/host không còn đáng tin.

Rủi ro đặc biệt nghiêm trọng khi runner group được dùng cho job triển khai hoặc ký artifact. Một runner giả mạo có thể:

- Đọc source code và artifact được job tải xuống.
- Thu thập secret, token OIDC hoặc credential được truyền vào job.
- Thay đổi kết quả build, test, package hoặc báo cáo kiểm tra.
- Chèn mã vào artifact trước khi upload.
- Truy cập mạng nội bộ hoặc cloud metadata nếu máy có đường mạng và quyền tương ứng.
- Giữ lại dữ liệu hoặc credential để dùng trong job khác nếu runner được tái sử dụng.

Runner hiển thị trạng thái đang kết nối không chứng minh máy đó an toàn. Tên runner và labels cũng không phải bằng chứng mật mã về danh tính máy. Chúng là metadata phục vụ quản lý và định tuyến. Một máy không được phê duyệt có thể được đặt tên hoặc gắn nhãn giống runner hợp lệ nếu quyền đăng ký và cấu hình cho phép.

## 5. Giới hạn ai có thể đăng ký runner

Quyền đăng ký cần được giới hạn theo nguyên tắc đặc quyền tối thiểu:

- Chỉ service account, GitHub App hoặc nhóm quản trị được ủy quyền mới có quyền tạo registration token/JIT configuration.
- Ưu tiên token hoặc quyền ở phạm vi repository nếu runner chỉ phục vụ một repository. Chỉ dùng phạm vi organization/enterprise khi có nhu cầu vận hành được xác định.
- Tách quyền quản lý runner khỏi quyền sửa workflow và quyền phê duyệt release nếu mô hình tổ chức cho phép.
- Không cấp credential quản trị API cho job kiểm thử, pull request hoặc workflow có thể chạy mã không tin cậy.
- Bảo vệ quy trình provisioning bằng phê duyệt, policy và audit log; mọi yêu cầu tạo runner phải gắn với một workload, repository và chủ sở hữu cụ thể.
- Giới hạn số runner, nhóm runner, loại máy và vùng mạng mà provisioning service có thể tạo.
- Thu hồi quyền quản trị và credential provisioning khi người hoặc hệ thống không còn nhiệm vụ.

Với GitHub Actions, quyền quản lý self-hosted runner được điều khiển ở cấp repository, organization hoặc enterprise. Người quản trị cần review ai có thể tạo runner, ai có thể thay đổi runner group và repository/workflow nào được phép sử dụng group. Không để mọi maintainer có quyền rộng hơn nhu cầu chỉ vì họ cần quản lý workflow.

## 6. Bảo vệ token trong quy trình provisioning

Token đăng ký nên được tạo ngay trước khi máy cần đăng ký. Quy trình an toàn thường có các bước:

1. Provisioning service xác thực bằng credential được quản lý tập trung, scope chỉ đủ để yêu cầu runner registration/JIT configuration.
2. Policy xác nhận repository hoặc organization, runner group, tên runner, loại máy và workload owner.
3. Hệ thống yêu cầu token/cấu hình có thời hạn ngắn.
4. Token được truyền qua kênh bảo mật trực tiếp đến máy mới, ví dụ kênh quản lý instance có xác thực và kiểm soát truy cập.
5. Script đăng ký không in token ra stdout/stderr, không ghi vào log, file cấu hình dùng chung hoặc image.
6. Sau khi đăng ký thành công, token tạm thời bị loại khỏi biến môi trường, bộ nhớ hoặc file tạm theo khả năng nền tảng.
7. Runner credential được bảo vệ trên máy và chỉ được đọc bởi tài khoản dịch vụ chạy runner.
8. Khi máy bị hủy, runner được deregister và credential bị xóa cùng máy; inventory được cập nhật.

Không truyền token qua command line nếu công cụ hoặc hệ điều hành có thể hiển thị tham số trong process list, audit hoặc log. Ưu tiên cơ chế secret injection được nền tảng hỗ trợ, file tạm có quyền truy cập hạn chế hoặc API JIT. Nếu buộc phải dùng biến môi trường, không bật debug trace và bảo đảm biến không bị ghi vào log.

Không nhúng token vào Dockerfile, VM image, golden image, template dùng chung, cloud-init có thể đọc công khai hoặc script lưu trong repository. Image chuẩn chỉ nên chứa runner software và cấu hình không nhạy cảm. Token và danh tính runner phải được tạo riêng cho từng instance khi khởi động.

## 7. Ưu tiên runner ephemeral hoặc JIT

Runner ephemeral được tạo cho một workload hoặc một job, sau đó bị hủy hoặc tự deregister. Cách này giảm khả năng credential, file tạm và dữ liệu từ job trước tồn tại sang job sau.

Với GitHub Actions, runner có thể được cấu hình ở chế độ ephemeral để chỉ nhận một job rồi tự gỡ đăng ký. JIT runner configuration cũng hỗ trợ tạo runner dùng một lần theo quy trình cấp phát. Dù dùng cơ chế nào, tổ chức vẫn cần hủy máy hoặc container sau khi job kết thúc; deregister khỏi GitHub không tự xóa disk, snapshot, log cục bộ hoặc volume gắn ngoài.

Các nguyên tắc vận hành:

- Mỗi instance có runner identity riêng, không clone credential từ một runner đã đăng ký.
- Tạo runner từ image chuẩn đã quét và ký/định danh theo quy trình phát hành image.
- Cấp token/JIT configuration đúng lúc, gắn với một runner cụ thể.
- Hủy máy sau job; xóa volume và workspace có thể chứa source, secret hoặc artifact.
- Không dùng chung cache hoặc filesystem giữa runner có mức độ tin cậy khác nhau nếu chưa có ranh giới truy cập rõ.
- Theo dõi việc runner có tự deregister đúng hạn và instance có thực sự bị hủy hay không.

Nếu phải dùng runner lâu dài, cần có quy trình hardening, patch, credential rotation, workspace cleanup, inventory reconciliation và kiểm tra định kỳ. Runner lâu dài nên được phân nhóm theo loại workload và không nên chạy job từ contributor không tin cậy.

## 8. Runner group, labels và quyền sử dụng runner

Runner group là một lớp kiểm soát truy cập giúp giới hạn repository hoặc workflow nào được phép sử dụng một tập runner. Labels dùng để chọn đặc tính của runner, chẳng hạn hệ điều hành, kiến trúc, toolchain hoặc loại workload.

Cần phân biệt:

- **Runner group** kiểm soát phạm vi sử dụng runner và có thể giới hạn repository/workflow được phép truy cập.
- **Labels** hỗ trợ định tuyến job đến runner phù hợp; chúng không thay thế quyền truy cập hoặc xác minh danh tính máy.
- **Environment protection** kiểm soát ai được triển khai và khi nào, trong khi runner group kiểm soát máy nào có thể nhận job.
- **Runner identity/inventory** giúp đối chiếu runner đang kết nối với máy đã được provisioning.

Không đặt runner production trong group mà repository công khai hoặc workflow không tin cậy có thể sử dụng. Với runner cấp organization, chỉ cho phép repository cần thiết truy cập group. Nếu nền tảng hỗ trợ giới hạn workflow cụ thể, cấu hình allowlist cho workflow phát hành đã được review.

Ví dụ workflow GitHub Actions chọn group runner production và yêu cầu label của môi trường Linux đã chuẩn hóa:

```yaml
name: deploy

on:
  push:
    branches: [main]

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    runs-on:
      group: production-deployers
      labels: linux-x64-ephemeral
    environment: production
    steps:
      - name: Verify release artifact
        run: ./ci/verify-release.sh

      - name: Deploy
        run: ./ci/deploy.sh
```

Ví dụ này chỉ minh họa cách chọn group và label. Nó không tự tạo runner ephemeral, không tự bảo vệ runner group và cũng không chứng minh runner là máy đã được phê duyệt. Cần cấu hình runner group ở cấp quản trị, giới hạn repository/workflow được sử dụng, provisioning runner theo quy trình đáng tin cậy và bảo đảm label chỉ được gán cho máy đã qua kiểm tra. Nếu dùng OIDC, trust policy của cloud phải ràng buộc đúng repository/ref/environment và role triển khai chỉ có quyền trên tài nguyên mục tiêu.

Không dùng label như `production` làm cơ chế bảo mật duy nhất. Người có quyền đăng ký runner có thể gắn label tùy ý. Ranh giới tin cậy phải đến từ runner group access, quyền đăng ký, kiểm soát provisioning và danh tính máy.

## 9. Hardening máy chạy sau khi đăng ký

Runner là môi trường thực thi mã từ repository và dependency. Ngay cả runner đăng ký đúng quy trình cũng có thể bị xâm nhập nếu hệ điều hành, dịch vụ hoặc cấu hình mạng yếu.

Các kiểm soát cơ bản:

- Dùng image hệ điều hành được duy trì, cập nhật bản vá và quét lỗ hổng định kỳ.
- Chạy runner agent dưới tài khoản riêng, không dùng tài khoản quản trị cho job thông thường.
- Tắt dịch vụ và package không cần thiết; giới hạn quyền truy cập filesystem.
- Không mount Docker socket, thư mục host hoặc credential máy chủ vào job nếu không có nhu cầu rõ ràng.
- Cô lập network; chỉ cho phép kết nối outbound đến endpoint cần thiết của CI, registry, artifact store và dịch vụ build.
- Không cho job không tin cậy truy cập cloud metadata, production network hoặc hệ thống quản trị runner.
- Dùng firewall/egress policy và DNS policy phù hợp; ghi log kết nối bất thường.
- Bảo vệ secret và runner credential bằng quyền filesystem, secret manager và cơ chế thu hồi.
- Làm sạch workspace, temporary directory và process sau mỗi job.
- Theo dõi runner version và cập nhật theo lịch bảo mật của nền tảng.

Với runner có quyền truy cập mạng nội bộ, cần coi runner là một workload có thể bị điều khiển bởi mã pipeline. Chỉ đưa vào subnet phù hợp, giới hạn route và credential; không để runner có quyền quản trị toàn bộ cluster hoặc cloud account.

## 10. Phát hiện runner giả mạo và đăng ký bất thường

Duy trì inventory có thể đối chiếu giữa nền tảng CI và hệ thống provisioning. Với mỗi runner, ghi nhận:

- Runner ID, tên, phạm vi repository/organization/enterprise và runner group.
- Labels, trạng thái kết nối, thời điểm đăng ký và lần kết nối cuối.
- Instance ID, image version/digest, vùng triển khai và chủ sở hữu workload.
- Danh tính hoặc service account đã yêu cầu registration token/JIT config.
- Thời điểm token được cấp, thời điểm runner đăng ký và thời điểm deregister.
- Job run ID, workflow, repository, ref và loại workload đã chạy.
- Trạng thái ephemeral, kết quả cleanup và thời điểm instance bị hủy.

Các dấu hiệu cần điều tra:

- Runner mới xuất hiện mà không có provisioning request tương ứng.
- Runner đăng ký ngoài khung thời gian triển khai hoặc từ vùng mạng bất thường.
- Runner có tên, label hoặc group không theo chuẩn; nhiều runner trùng tên hoặc cùng một identity xuất hiện ở máy khác.
- Runner production tồn tại lâu hơn thời hạn dự kiến hoặc không deregister sau job.
- Số lượng runner kết nối vượt xa desired capacity của autoscaler.
- Runner được thêm vào group có quyền truy cập repository/workflow nhạy cảm mà không có change review.
- Token đăng ký được yêu cầu với tần suất hoặc scope bất thường.
- Runner nhận job ngoài repository, ref hoặc workflow dự kiến.

Không dựa riêng vào tên hoặc label để xác nhận runner hợp lệ. Đối chiếu runner ID với instance ID và provisioning record. Nếu nền tảng hỗ trợ runner attestation hoặc xác minh danh tính máy, tích hợp kết quả đó vào policy. Nếu không có attestation, dùng kênh provisioning có xác thực, inventory và log độc lập để giảm rủi ro.

## 11. Ứng phó khi phát hiện token lộ hoặc runner giả mạo

Khi có dấu hiệu token đăng ký bị lộ hoặc runner không được phép xuất hiện:

1. **Ngăn runner nhận job mới:** vô hiệu hóa hoặc tạm thời gỡ runner khỏi group/queue phù hợp. Không để runner nghi vấn tiếp tục nhận workload nhạy cảm.
2. **Bảo toàn bằng chứng:** ghi lại runner ID, tên, group, labels, thời điểm đăng ký, actor, token request audit, instance ID, job run và log liên quan.
3. **Thu hồi đường đăng ký:** thu hẹp hoặc thu hồi credential quản trị/provisioning có thể đã bị lộ; kiểm tra token còn hiệu lực và quyền tạo runner.
4. **Cô lập máy:** chặn network theo quy trình ứng phó, giữ snapshot/log cần thiết để điều tra. Tránh chỉ xóa máy ngay khi chưa ghi nhận bằng chứng.
5. **Hủy runner và credential:** deregister runner, xóa credential runner, thu hồi quyền truy cập liên quan và loại bỏ instance sau khi bảo toàn bằng chứng.
6. **Đánh giá job đã chạy:** xác định secret, source, artifact, cache, network và cloud role mà runner đã truy cập. Xem xét mọi artifact do runner tạo là chưa đáng tin cho đến khi được xác minh.
7. **Luân chuyển secret và credential:** thu hồi token, cloud session hoặc secret có thể đã xuất hiện trong job; kiểm tra cloud audit log và hoạt động registry.
8. **Khôi phục từ image sạch:** tạo runner mới từ image chuẩn, cấp danh tính mới và chạy lại build/test/security gate.
9. **Sửa nguyên nhân:** điều chỉnh scope token, runner group, workflow allowlist, provisioning permissions, cleanup và cảnh báo.

Nếu runner giả mạo đã chạy job release, cần xác định artifact nào bị ảnh hưởng, so sánh digest/provenance với build tin cậy và xem xét dừng phát hành hoặc rollback theo quy trình của tổ chức. Không mặc nhiên tin kết quả test hoặc attestation được tạo từ một runner đã bị nghi ngờ nếu danh tính builder không còn đáng tin.

## 12. Checklist đăng ký và kiểm soát runner

- **Ủy quyền:** Ai được phép yêu cầu registration token/JIT configuration? Có giới hạn repository hoặc organization không?
- **Token:** Token có ngắn hạn, dùng đúng phạm vi và không nằm trong log, image, repository hoặc metadata công khai không?
- **Credential runner:** Credential sau đăng ký có gắn với một máy duy nhất và được bảo vệ khỏi sao chép không?
- **Provisioning:** Mỗi runner có instance ID, owner, image version và provisioning record không?
- **Ephemeral:** Runner có nhận đúng một job rồi deregister và hủy máy/volume không?
- **Runner group:** Chỉ repository và workflow được phê duyệt mới sử dụng group nhạy cảm?
- **Labels:** Labels có được xem là định tuyến, không phải ranh giới xác thực?
- **Untrusted code:** Pull request/fork có bị ngăn chạy trên runner chứa secret hoặc có quyền mạng nội bộ không?
- **Hardening:** Runner có patch, network isolation, tài khoản riêng, workspace cleanup và hạn chế Docker/socket không?
- **Inventory:** Có phát hiện runner mới, runner trùng lặp, runner tồn tại quá hạn và runner ngoài provisioning record không?
- **Audit:** Có thể nối token request, runner ID, instance ID, job run, artifact digest và deployment record không?
- **Incident response:** Có quy trình cô lập, bảo toàn bằng chứng, deregister, thu hồi credential và rebuild từ image sạch không?

Security gate hoặc policy quản trị nên chặn runner nếu không có provisioning record hợp lệ, runner group không được phép, image chưa được phê duyệt hoặc danh tính máy không khớp inventory. Job phát hành chỉ nên chạy trên runner thuộc group được bảo vệ và có trạng thái hardening đạt yêu cầu.

## Kết luận

Đăng ký runner tạo ra một danh tính thực thi mới trong hệ thống CI/CD, nên token đăng ký và quyền provisioning phải được bảo vệ như credential nhạy cảm. Hãy giới hạn người có thể tạo runner, cấp token ngắn hạn đúng phạm vi, không lưu token trong image hoặc log, gắn credential sau đăng ký với một máy duy nhất, ưu tiên runner ephemeral/JIT và kiểm soát quyền sử dụng qua runner group. Kết hợp inventory độc lập, audit log, hardening máy và quy trình ứng phó giúp phát hiện runner giả mạo trước khi chúng trở thành đường đưa mã hoặc credential ra khỏi pipeline.

