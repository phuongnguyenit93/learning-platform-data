# Từ thay đổi mã nguồn đến quyền tác động vào môi trường sản xuất

## Vì sao bảo mật pipeline là bảo mật quyền thay đổi hệ thống

Pipeline CI/CD thường được xem như một chuỗi bước tự động: lấy mã nguồn, chạy kiểm thử, đóng gói rồi triển khai. Cách nhìn đó bỏ qua một đặc điểm quan trọng: mỗi bước chạy bằng một danh tính, đọc một số dữ liệu và có một tập quyền nhất định. Khi pipeline có thể phát hành phần mềm hoặc thay đổi hạ tầng production, người kiểm soát được pipeline cũng có thể gián tiếp kiểm soát hệ thống đang chạy.

`DEVSECOPS_PIPELINE_SECURITY` tập trung bảo vệ toàn bộ chuỗi quyền đó. Phạm vi bao gồm mã nguồn và định nghĩa workflow, sự kiện kích hoạt, runner, dependency, secret, artifact, security gate và thao tác triển khai. Mục tiêu là bảo đảm một thay đổi chỉ có thể đi đến production khi nguồn gốc của nó được kiểm soát, quá trình tạo bản dựng diễn ra trong môi trường phù hợp, artifact được kiểm chứng và danh tính triển khai chỉ có đúng quyền cần thiết.

Có thể xem pipeline là một chuỗi chuyển giao niềm tin. Một commit được review không tự động làm cho workflow an toàn; workflow an toàn cũng không làm cho runner hoặc dependency đáng tin; artifact đã được ký cũng chưa đủ nếu hệ thống triển khai không kiểm tra chữ ký và nguồn gốc. Mỗi ranh giới cần có điều kiện kiểm soát riêng, và bằng chứng ở một bước phải được bước tiếp theo xác minh.

Sau bài học này, người đọc có thể:

- Mô tả đường đi từ thay đổi mã nguồn đến hành động trên production và xác định các ranh giới tin cậy trên đường đi đó.
- Phân biệt quyền của người đóng góp mã, workflow, runner, tài khoản truy cập registry và danh tính triển khai.
- Thiết kế quyền tối thiểu, runner cô lập và cách cấp credential ngắn hạn.
- Giải thích vai trò của SBOM, chữ ký, build provenance và kiểm tra artifact trước khi phát hành.
- Xây dựng security gate có chính sách rõ ràng và lưu được bằng chứng kiểm toán.

## 1. Theo dõi đường đi của quyền từ commit đến production

Một luồng phát hành điển hình có thể được mô tả như sau:

```mermaid
flowchart LR
    A[Thay đổi mã nguồn] --> B[Review và chính sách nhánh]
    B --> C[Workflow được kiểm soát]
    C --> D[Runner cô lập]
    D --> E[Dependency và credential tối thiểu]
    E --> F[Build artifact]
    F --> G[SBOM, provenance và chữ ký]
    G --> H[Security gate và xác minh artifact]
    H --> I[Phê duyệt và danh tính triển khai]
    I --> J[Môi trường production]
```

Ở mỗi bước, hãy đặt bốn câu hỏi:

1. **Ai hoặc thành phần nào có thể khởi tạo bước này?** Ví dụ: contributor mở pull request, maintainer merge mã, lịch chạy tự động hoặc người vận hành bấm chạy thủ công.
2. **Bước này tin dữ liệu nào?** Ví dụ: nội dung pull request, tham số workflow, package tải từ registry, cache, artifact hoặc thông tin môi trường.
3. **Bước này có quyền gì?** Ví dụ: đọc repository, ghi package, tạo release, đọc secret, lấy token OIDC hoặc thay đổi deployment.
4. **Bước tiếp theo kiểm chứng kết quả bằng cách nào?** Ví dụ: kiểm tra commit SHA, digest artifact, chữ ký, provenance, kết quả scan và phê duyệt môi trường.

Nếu một bước nhận đầu vào không đáng tin nhưng chạy với quyền production, ranh giới bảo mật đã bị đặt sai. Nếu runner build có thể tự cấp quyền triển khai, việc xâm nhập runner có thể biến thành triển khai trái phép. Nếu deployment tải lại dependency hoặc build lại mã thay vì dùng artifact đã kiểm tra, bằng chứng của lần build trước không còn mô tả chính xác thứ đang được phát hành.

Vì vậy, cần phân biệt **quyền tạo artifact** với **quyền triển khai artifact**. Job build thường chỉ cần đọc mã, lấy dependency và ghi artifact vào khu vực staging. Job deploy mới cần quyền tác động vào một môi trường cụ thể. Hai job nên dùng danh tính, runner và phạm vi quyền riêng.

## 2. Nhận diện các ranh giới tin cậy

Ranh giới tin cậy xuất hiện ở nơi dữ liệu, danh tính hoặc quyền chuyển từ một miền kiểm soát sang miền khác. Bảng dưới đây là bản đồ ban đầu để đánh giá một pipeline.

| Ranh giới | Đầu vào hoặc rủi ro chính | Kiểm soát cần thiết |
|---|---|---|
| Repository và workflow | Commit, workflow YAML, script build, cấu hình release có thể bị thay đổi | Bảo vệ nhánh, review bắt buộc, CODEOWNERS cho workflow và chính sách, kiểm tra thay đổi trước khi merge |
| Sự kiện kích hoạt | Pull request từ fork, tag, webhook, lịch chạy hoặc tham số thủ công | Phân loại mức tin cậy của sự kiện, giới hạn quyền token, không cấp secret cho luồng không tin cậy |
| Control plane và runner | Workflow được điều phối trên máy thực thi có quyền truy cập dữ liệu hoặc mạng | Runner tạm thời, cô lập job, vá lỗi, giới hạn mạng và không lưu credential lâu dài |
| Dependency và package registry | Package bị chiếm quyền, dependency giả mạo, cache nhiễm bẩn hoặc nguồn package không được phép | Lockfile, phiên bản bất biến, registry được phép, kiểm tra chữ ký và quét dependency |
| Secret và danh tính máy | Token bị lộ qua log, tiến trình, biến môi trường hoặc runner bị chiếm | Credential ngắn hạn, secret manager, OIDC có ràng buộc, quyền tối thiểu và thu hồi được |
| Artifact và registry | Artifact bị thay thế, ghi đè hoặc không rõ commit đã tạo ra nó | Digest bất biến, phân quyền ghi/đọc, SBOM, provenance, chữ ký và xác minh trước phát hành |
| Môi trường triển khai | Tài khoản CI có thể thay đổi production hoặc vượt qua phê duyệt | Danh tính riêng cho từng môi trường, approval, policy gate, audit log và quyền triển khai giới hạn |

Không phải mọi pipeline đều có cùng số lượng ranh giới. Một hệ thống dùng runner do nhà cung cấp quản lý, registry riêng và nền tảng triển khai bên ngoài sẽ có các miền tin cậy khác với hệ thống tự vận hành runner và cluster. Hãy vẽ theo kiến trúc thực tế, ghi rõ chủ sở hữu của từng miền và xác định nơi credential đi qua.

## 3. Bảo vệ mã nguồn và định nghĩa workflow

Workflow là mã có khả năng thực thi. Người sửa workflow có thể thay đổi lệnh build, thêm bước gửi dữ liệu ra ngoài, nới quyền token hoặc gọi một action khác. Vì thế, workflow, script triển khai, Dockerfile, cấu hình IaC và các tệp policy có ảnh hưởng đến phát hành phải được quản lý như mã nhạy cảm.

### Kiểm soát thay đổi

- Bảo vệ nhánh chính bằng review bắt buộc, status check bắt buộc và quy tắc merge rõ ràng. Hạn chế quyền bypass; mọi ngoại lệ cần có người chịu trách nhiệm và dấu vết kiểm toán.
- Dùng `CODEOWNERS` hoặc cơ chế tương đương để yêu cầu người có trách nhiệm review thay đổi trong thư mục workflow, script build, cấu hình runner, release và deployment.
- Yêu cầu kiểm tra được thực thi từ cấu hình đáng tin cậy. Không để contributor có thể sửa workflow của chính pull request rồi tự thay đổi điều kiện để bỏ qua security gate.
- Ghi nhận commit SHA đã được review và dùng SHA đó làm định danh nguồn trong các bước build, tạo provenance và triển khai.
- Kiểm soát quyền tạo hoặc di chuyển tag phát hành. Tên tag có thể bị di chuyển; khi cần định danh bất biến, hãy ràng buộc release với commit SHA và digest artifact.

### Phân loại sự kiện kích hoạt

Pull request từ fork hoặc contributor chưa được tin cậy phải được xem là đầu vào không tin cậy. Nội dung mã, tên nhánh, tiêu đề pull request, tên file và tham số do người dùng cung cấp đều có thể chứa dữ liệu được thiết kế để tác động đến workflow.

Một luồng kiểm thử pull request an toàn thường có các đặc điểm sau:

- Chỉ cấp quyền đọc repository và các quyền tối thiểu cần cho kiểm thử.
- Không đưa production secret, signing key hay credential ghi registry vào job.
- Chạy trên runner tạm thời, không dùng chung workspace hoặc tiến trình với job phát hành.
- Không tái sử dụng cache có thể ghi bởi luồng không tin cậy trong job phát hành có đặc quyền.
- Chỉ chuyển kết quả kiểm thử và artifact cần thiết qua một cơ chế có kiểm tra nguồn gốc.

Đặc biệt thận trọng với cơ chế tương đương `pull_request_target` trong GitHub Actions. Loại sự kiện này có thể chạy workflow trong ngữ cảnh quyền của repository đích. Nếu workflow checkout hoặc thực thi mã do pull request cung cấp trong khi giữ quyền hoặc secret của repository đích, contributor có thể khiến mã không tin cậy chạy trong ngữ cảnh đặc quyền. Chỉ dùng cơ chế đó khi đã tách biệt rõ phần xử lý metadata tin cậy khỏi phần thực thi mã pull request, và không checkout/chạy mã không tin cậy trong job có secret.

Không ghép trực tiếp dữ liệu sự kiện vào lệnh shell. Ví dụ, tiêu đề pull request hoặc tên nhánh có thể chứa ký tự điều khiển shell. Hãy truyền dữ liệu qua biến môi trường hoặc input đã được kiểm tra, quote đúng cách và chỉ chấp nhận tập giá trị hợp lệ. Việc một nền tảng che giá trị secret trong log không ngăn được script độc hại gửi secret ra mạng.

### Kiểm soát thành phần workflow được gọi

Action, plugin, reusable workflow và script bên ngoài là dependency của pipeline. Nếu tham chiếu theo tag có thể thay đổi, cùng một workflow có thể chạy mã khác nhau ở hai thời điểm. Với thành phần hỗ trợ, hãy pin theo commit SHA đầy đủ hoặc phiên bản bất biến; xác minh nguồn, review thay đổi và có quy trình cập nhật định kỳ. Dùng allowlist cho thành phần được phép và giới hạn quyền token ở cấp workflow/job thay vì cấp toàn repository.

Ví dụ cấu hình quyền theo nguyên tắc tối thiểu trong GitHub Actions:

```yaml
permissions:
  contents: read

jobs:
  test:
    permissions:
      contents: read
    # Job kiểm thử không cần quyền ghi package hay triển khai production.
```

Đây là ví dụ minh họa cho cách khai báo quyền; quyền cụ thể phải được điều chỉnh theo nhu cầu thật của từng job. Nếu một job cần phát hành token OIDC, chỉ cấp `id-token: write` cho đúng job cần nó. Tránh dùng quyền rộng mặc định hoặc `write-all` khi không có lý do rõ ràng.

## 4. Cô lập và giảm đặc quyền của runner

Runner là nơi lệnh từ workflow thực sự được thực thi. Khi một job chạy mã từ pull request, script cài dependency hoặc công cụ build, runner có thể bị kiểm soát bởi đầu vào độc hại. Do đó, runner phải được coi là một ranh giới bảo mật quan trọng, kể cả khi workflow đã qua review.

Các nguyên tắc vận hành chính:

- **Ưu tiên runner tạm thời:** tạo môi trường cho một job hoặc một nhóm job có cùng mức tin cậy, sau đó hủy môi trường và workspace. Không để tiến trình, file nhạy cảm hoặc credential tồn tại cho job kế tiếp.
- **Tách miền tin cậy:** job pull request, job build phát hành và job triển khai production nên chạy trên pool runner riêng. Nhãn runner chỉ giúp chọn máy; nhãn không tự tạo ra ranh giới bảo mật nếu contributor có thể yêu cầu một runner đặc quyền.
- **Giảm quyền hệ điều hành:** chạy bằng tài khoản không phải quản trị, giới hạn quyền truy cập file, process, container runtime và socket điều khiển. Không mount Docker socket hoặc thư mục nhạy cảm vào job không cần đến chúng.
- **Giới hạn kết nối mạng:** chỉ mở các đích cần thiết như source control, registry hoặc dịch vụ build. Egress không giới hạn khiến mã độc dễ gửi secret và dữ liệu nội bộ ra ngoài.
- **Quản lý bản vá và cấu hình:** cập nhật image runner, hệ điều hành, toolchain và agent; loại bỏ image cũ, tài khoản mặc định và dịch vụ không cần thiết.
- **Không lưu credential dài hạn trên runner:** cấp token ngắn hạn khi job cần, giới hạn audience và subject, thu hồi hoặc để token hết hạn nhanh.
- **Kiểm soát cache và workspace:** phân vùng cache theo repository, nhánh và mức tin cậy. Không cho job không tin cậy ghi cache mà job đặc quyền sẽ dùng lại nếu chưa có cơ chế xác minh.

Runner tự lưu trữ (self-hosted) cần được đánh giá kỹ hơn vì thường có kết nối mạng nội bộ, quyền truy cập hệ thống và vòng đời dài. Nếu phải dùng, hãy đặt runner trong mạng phân đoạn, dùng máy/VM dùng một lần, giới hạn quyền truy cập, theo dõi hành vi và không chạy workload không tin cậy trên cùng pool với triển khai production. Việc xóa workspace sau job là cần thiết nhưng không đủ nếu tiến trình nền, image, cache hoặc credential còn tồn tại.

## 5. Quản lý dependency và nguồn cung phần mềm

Build thường tải hàng trăm hoặc hàng nghìn package trực tiếp và gián tiếp. Mỗi package là mã có thể được thực thi trong quá trình cài đặt, biên dịch hoặc kiểm thử. Rủi ro vì vậy không chỉ nằm ở lỗ hổng đã biết; nó còn gồm package bị chiếm quyền, tên package gần giống, dependency bị thay thế và registry trả về nội dung khác dự kiến.

Một chiến lược kiểm soát dependency nên kết hợp các lớp sau:

1. **Khóa phiên bản và nội dung:** duy trì lockfile, dùng phiên bản cụ thể và kiểm tra checksum/integrity khi hệ sinh thái hỗ trợ. Với dependency quan trọng, cân nhắc xác minh chữ ký hoặc nguồn phát hành.
2. **Giới hạn nguồn tải:** cấu hình registry được phê duyệt, kiểm soát namespace nội bộ và thứ tự ưu tiên nguồn. Tránh để package nội bộ có thể bị thay thế bởi package cùng tên từ registry công cộng.
3. **Kiểm tra dependency:** dùng SCA để phát hiện phiên bản có CVE, dependency lỗi thời và giấy phép không phù hợp. Xem xét cả dependency bắc cầu, vì mã dễ bị bỏ sót thường nằm sâu trong cây phụ thuộc.
4. **Đánh giá hành vi cài đặt:** chú ý lifecycle script, plugin build, compiler extension và công cụ được tải động. Chạy cài đặt trong runner cô lập, không có secret hoặc quyền ghi production.
5. **Tạo SBOM:** lập danh mục thành phần đã đi vào artifact, định danh phiên bản và nguồn tương ứng. SBOM cần gắn với digest artifact để người nhận biết chính xác nó mô tả bản dựng nào.
6. **Quản lý cache:** cache giúp tăng tốc nhưng cũng là kênh đưa dữ liệu giữa các lần chạy. Chỉ chia sẻ cache giữa các job có cùng mức tin cậy và có khóa cache phù hợp; cân nhắc xóa hoặc tái tạo cache khi nghi ngờ bị nhiễm.

Quét dependency không chứng minh package an toàn tuyệt đối. Kết quả quét phụ thuộc vào dữ liệu lỗ hổng, khả năng nhận diện package và cấu hình scanner. Với package chưa có CVE, vẫn cần kiểm soát nguồn, tính bất biến, quyền thực thi và hành vi bất thường.

## 6. Bảo vệ secret và danh tính của workload

Secret có thể là API key, token truy cập repository, mật khẩu registry, khóa ký hoặc credential để thay đổi hạ tầng. Nếu một job không tin cậy đọc được secret, mọi biện pháp che log đều không thể bảo đảm secret không bị lấy đi: mã độc có thể mã hóa hoặc gửi giá trị đó qua một kênh khác.

Hãy áp dụng các nguyên tắc sau:

- Không lưu secret trong repository, file cấu hình, image runner, log, artifact hoặc cache. Quét secret ở commit và trong lịch sử repository; khi phát hiện rò rỉ, thu hồi credential và đánh giá phạm vi đã bị truy cập.
- Không cấp secret cho pull request từ fork hoặc job thực thi mã chưa được tin cậy. Tách job kiểm thử công khai khỏi job cần credential nội bộ.
- Lấy secret từ secret manager khi thực sự cần, với quyền đọc theo từng workload và thời hạn ngắn. Tránh truyền secret qua nhiều job hoặc ghi nó vào file tồn tại sau khi job kết thúc.
- Tắt trace có thể in lệnh và biến môi trường nhạy cảm; kiểm soát output của công cụ bên thứ ba. Cơ chế masking chỉ là lớp giảm rò rỉ vô tình, không phải ranh giới chống mã độc.
- Dùng danh tính workload và federation OIDC để đổi danh tính CI thành credential ngắn hạn của cloud hoặc registry, khi nền tảng hỗ trợ.

Với OIDC, việc chỉ bật quyền lấy token là chưa đủ. Nhà cung cấp đích phải kiểm tra các claim như issuer, audience, repository, branch/tag, workflow và environment theo nhu cầu. Ví dụ, vai trò triển khai production chỉ nên tin một repository, một workflow phát hành đã được review và một environment được bảo vệ. Không cấu hình một subject quá rộng cho phép mọi branch hoặc mọi workflow trong tổ chức nhận cùng quyền production.

Tách danh tính theo công việc: job build có thể ghi vào registry staging; job ký hoặc attestation chỉ được ký những artifact đáp ứng policy; job deploy chỉ được triển khai vào môi trường được giao. Nếu một token bị lộ, phạm vi thiệt hại khi đó bị giới hạn theo nhiệm vụ của job.

## 7. Bảo đảm artifact có nguồn gốc và không bị thay thế

Artifact là thứ thực sự được triển khai: binary, package, container image, bundle frontend, chart hoặc gói cấu hình. Tên và tag giúp con người tìm kiếm nhưng không đủ để chứng minh nội dung. Một tag như `latest` hoặc `release` có thể được cập nhật để trỏ đến nội dung khác. Digest mật mã của artifact cung cấp định danh nội dung ổn định hơn.

Một chuỗi kiểm chứng tốt gồm các thành phần:

- **Build một lần, phát hành nhiều môi trường:** build artifact một lần từ commit đã được chấp thuận, sau đó promote cùng digest qua staging và production. Không build lại ở mỗi môi trường vì kết quả có thể khác nhau.
- **Artifact bất biến:** lưu artifact trong registry có kiểm soát quyền ghi, hạn chế ghi đè và ghi nhận digest. Chỉ danh tính build được phép đẩy bản mới vào vùng staging; quyền xóa hoặc thay thế cần được kiểm soát riêng.
- **SBOM:** mô tả thành phần trong artifact, liên kết với digest cụ thể và lưu cùng hồ sơ phát hành.
- **Provenance:** ghi nhận artifact được tạo từ repository, commit, builder, workflow, tham số và dependency nào. Provenance giúp trả lời “artifact này được tạo ở đâu và bằng quy trình nào?”.
- **Chữ ký và attestation:** ký artifact hoặc tài liệu provenance bằng danh tính có thể xác minh. Attestation liên kết một tuyên bố (ví dụ kết quả build hoặc scan) với subject là digest artifact.
- **Xác minh tại nơi tiêu thụ:** hệ thống triển khai kiểm tra chữ ký, danh tính người ký, provenance, commit được phép, policy và digest trước khi tải hoặc chạy artifact.

Các khung như SLSA cung cấp cách diễn đạt mức độ bảo đảm của quy trình build và provenance. Chúng hữu ích để đánh giá builder, nguồn đầu vào và khả năng chống sửa đổi. Tuy nhiên, việc tạo một tệp provenance hoặc gắn nhãn “SLSA” không tự chứng minh quy trình đạt một mức cụ thể. Cần đánh giá builder thực tế, cách tạo attestation, danh tính ký và việc bên triển khai có xác minh các điều kiện đó hay không.

Chữ ký hợp lệ cũng không đồng nghĩa artifact tốt. Chữ ký chỉ cho biết nội dung được ký bởi danh tính tương ứng và không bị thay đổi kể từ lúc ký. Nếu danh tính ký bị cấp sai quyền, hoặc signer ký mọi artifact mà không kiểm tra nguồn, chữ ký vẫn có thể hợp lệ về mặt kỹ thuật nhưng không đáp ứng chính sách phát hành. Vì vậy, cần kiểm tra đồng thời chữ ký, danh tính signer, provenance, kết quả gate và digest.

## 8. Thiết kế security gate có ý nghĩa

Security gate là điều kiện chính sách quyết định một thay đổi hoặc artifact có được đi tiếp hay không. Một scanner chạy thành công chưa chắc là gate đạt: scanner có thể không phân tích được dự án, không có dữ liệu cập nhật hoặc chỉ báo cáo mà không chặn phát hành.

| Điểm kiểm soát | Tín hiệu cần đánh giá | Ví dụ điều kiện cho phép đi tiếp |
|---|---|---|
| Trước merge | Review, branch policy, kiểm tra workflow và secret | Có review hợp lệ; không có secret mới bị lộ; workflow nhạy cảm được owner chấp thuận |
| Trong build | SAST, kiểm tra cấu hình, dependency và license | Không có phát hiện vượt ngưỡng chính sách; scanner hoàn tất và báo cáo được lưu |
| Trước đóng gói | Container/IaC scan, cấu hình build và SBOM | Image/cấu hình đáp ứng baseline; SBOM gắn đúng commit và artifact |
| Trước phát hành | Digest, chữ ký, provenance, kết quả kiểm thử | Nguồn và builder được tin cậy; artifact đúng digest; attestation đủ và hợp lệ |
| Trước deploy | Approval, môi trường đích, quyền và policy runtime | Người/phê duyệt hợp lệ; digest được xác minh; danh tính deploy chỉ có quyền cần thiết |

Để gate đáng tin cậy:

- Định nghĩa rõ mức nghiêm trọng, phạm vi áp dụng, ngoại lệ được phép và chủ sở hữu quyết định. Không dùng một ngưỡng giống nhau cho mọi loại ứng dụng mà không xem xét bối cảnh khai thác và tác động.
- Phân biệt “không có phát hiện” với “không thể quét”. Scanner lỗi, thiếu dữ liệu hoặc không hỗ trợ định dạng cần tạo trạng thái không đạt hoặc yêu cầu xử lý rõ ràng; không được tự động chuyển thành pass.
- Lưu báo cáo và phiên bản công cụ/policy để có thể giải thích vì sao một lần phát hành được phép.
- Quản lý ngoại lệ có thời hạn, lý do, phạm vi, người phê duyệt và kế hoạch khắc phục. Ngoại lệ không nên trở thành đường vòng vĩnh viễn.
- Tránh tạo quá nhiều cảnh báo không hành động được. Theo dõi false positive, thời gian xử lý và số lần ngoại lệ để điều chỉnh rule mà vẫn giữ được mục tiêu bảo vệ.
- Áp dụng policy như code và review thay đổi policy. Người sửa policy không nên đồng thời có thể tự phê duyệt việc bỏ qua policy đó trong cùng một luồng.

Gate cần nằm ở nơi có thể thực thi quyết định. Nếu chỉ chạy scan và gửi báo cáo qua email nhưng registry hoặc hệ thống deploy vẫn chấp nhận artifact, scan đó chưa phải rào chắn phát hành.

## 9. Kiểm soát thao tác triển khai

Deployment là điểm pipeline sử dụng quyền tác động trực tiếp đến môi trường. Hãy coi quyền deploy là quyền đặc biệt và cấp theo từng môi trường, ứng dụng hoặc phạm vi tài nguyên.

- Dùng danh tính triển khai riêng, ngắn hạn và chỉ có quyền thay đổi tài nguyên cần thiết. Tách quyền đọc trạng thái, phát hành artifact và thay đổi hạ tầng.
- Đặt production sau environment protection hoặc cơ chế tương đương: phê duyệt bởi đúng nhóm, quy tắc thời gian hoặc điều kiện thay đổi nếu tổ chức yêu cầu.
- Bắt buộc xác minh digest, chữ ký, provenance và policy ngay trước khi triển khai. Không tin chỉ vì artifact xuất hiện trong registry nội bộ.
- Triển khai đúng artifact đã được kiểm thử. Ghi lại digest thực tế được đưa vào môi trường, commit nguồn và định danh lần chạy pipeline.
- Tách quyền phê duyệt khỏi quyền sửa workflow hoặc policy khi mức rủi ro yêu cầu kiểm soát độc lập.
- Ưu tiên chiến lược rollout có thể quan sát và dừng lại, như canary hoặc progressive delivery. Chuẩn bị phương án rollback về artifact đã biết và có thể xác minh.
- Ghi audit event cho người khởi tạo, người phê duyệt, danh tính máy, môi trường, artifact digest, kết quả policy và thời điểm triển khai.

Một pipeline an toàn không mặc định rằng job cuối cùng luôn đáng tin vì các job trước đó đã chạy màu xanh. Job deploy cần tự xác minh các bằng chứng mà nó dựa vào và từ chối artifact không đáp ứng chính sách, kể cả khi artifact được chuyển đến từ một job nội bộ.

## 10. Nối các bằng chứng để kiểm toán được toàn bộ chuỗi

Khi có sự cố, nhóm vận hành cần trả lời nhanh: commit nào tạo ra bản đang chạy, ai review và merge, workflow nào đã thực thi, runner nào đã build, dependency nào được dùng, artifact có digest gì, ai phê duyệt và danh tính nào triển khai?

Để trả lời được, hãy liên kết các bản ghi bằng định danh ổn định:

`commit SHA → pipeline run ID → builder/workflow identity → artifact digest → attestation → approval → deployment event → environment`

Log cần có timestamp đồng bộ, actor, repository, ref, run ID, digest và kết quả policy. Bảo vệ log khỏi sửa/xóa bởi chính danh tính triển khai; lưu trữ theo thời hạn đáp ứng nhu cầu điều tra và kiểm toán. Tránh ghi giá trị secret hoặc dữ liệu nhạy cảm vào log. Việc lưu lại toàn bộ đầu ra của một job có thể hữu ích, nhưng phải có kiểm soát truy cập và lọc dữ liệu.

Ngoài log, nên theo dõi các dấu hiệu bất thường như runner mới xuất hiện, thay đổi workflow ngoài quy trình, token có phạm vi bất thường, package tải từ nguồn lạ, artifact bị ghi đè, gate bị bỏ qua hoặc deployment không gắn với pipeline run hợp lệ. Cảnh báo cần gắn với người chịu trách nhiệm và quy trình xử lý.

## 11. Tình huống thực tế: pull request tìm cách lấy secret

Giả sử một contributor mở pull request thay đổi script kiểm thử. Script được gọi tự động khi pull request đến. Trong một thiết kế yếu, job này dùng runner lâu dài, có token ghi package và đọc được secret của môi trường staging. Script có thể đọc biến môi trường hoặc file credential, rồi gửi dữ liệu ra ngoài. Dù pull request không được merge, secret đã có thể bị lộ.

Thiết kế an toàn xử lý tình huống theo nhiều lớp:

1. Sự kiện pull request được phân loại là không tin cậy; job chỉ có quyền đọc cần thiết và không nhận secret.
2. Job chạy trên runner tạm thời, tách khỏi pool phát hành và không dùng cache do job đặc quyền tạo.
3. Workflow không thực thi mã pull request trong ngữ cảnh có quyền repository đích hoặc production.
4. Các kiểm tra có thể chạy mà không cần credential; tác vụ cần quyền ghi được chuyển sang workflow phát hành sau khi thay đổi đã qua review và merge.
5. Job phát hành dùng danh tính OIDC có ràng buộc với repository, ref, workflow và environment; token chỉ tồn tại trong thời gian cần thiết.
6. Artifact được ký và gắn provenance; deployment kiểm tra bằng chứng và digest trước khi thay đổi production.

Nếu phát hiện secret đã bị lộ, cần thu hồi hoặc xoay vòng credential, xác định job và tài nguyên đã truy cập, kiểm tra log/egress, đánh giá artifact có bị thay đổi hay không và cập nhật policy để ngăn đường tấn công lặp lại. Chỉ xóa dòng secret khỏi log hoặc đóng pull request không xử lý được credential đã bị đánh cắp.

## 12. Ví dụ mô hình pipeline theo mức tin cậy

Đoạn cấu hình dưới đây là **mã giả để mô tả chính sách**, không phải cú pháp có thể chạy trực tiếp trên một nền tảng CI cụ thể. Khi triển khai, cần ánh xạ từng điều kiện sang cơ chế bảo vệ tương ứng của hệ thống CI, registry và nền tảng đích.

```yaml
pipeline:
  pull_request:
    trust: untrusted
    runner: ephemeral-isolated
    secrets: none
    permissions:
      source: read
      production: none

  build_after_merge:
    source: reviewed_commit_sha
    runner: isolated-release-pool
    permissions:
      source: read
      staging_artifact_registry: write
      production: none
    outputs:
      - immutable_artifact_digest
      - sbom
      - build_provenance

  attest:
    identity: short_lived_workload_identity
    require:
      - approved_builder
      - source_commit_recorded
      - artifact_digest_recorded
    outputs:
      - signed_attestation

  deploy_production:
    runner: isolated_deployment_pool
    identity: environment_scoped_deployer
    require:
      - protected_environment_approval
      - artifact_signature_valid
      - provenance_matches_reviewed_commit
      - security_policy_passed
    artifact: same_digest_as_build
    permissions:
      target_environment: minimum_required
```

Điểm cốt lõi của mô hình là job pull request không có secret; job build không có quyền production; bằng chứng được tạo cùng artifact; và job deploy phải có danh tính riêng, phê duyệt phù hợp, đồng thời xác minh đúng digest đã build. Một hệ thống có thể cần thêm job kiểm thử, ký, quét hoặc phát hành, nhưng mỗi job mới cần có mục đích và quyền được giải thích.

## 13. Lộ trình áp dụng trong một nhóm phát triển

Có thể cải thiện pipeline theo thứ tự sau, bắt đầu từ nơi quyền có thể gây tác động lớn nhất:

1. **Lập bản đồ quyền:** liệt kê workflow, trigger, runner, secret, registry, artifact và tài khoản deploy. Ghi lại job nào có thể ghi package hoặc thay đổi production.
2. **Khóa đường vào pipeline:** bật bảo vệ nhánh, review workflow, giới hạn quyền token và tách luồng pull request không tin cậy.
3. **Cô lập thực thi:** chuyển job nhạy cảm sang runner tạm thời, phân pool theo mức tin cậy, giới hạn mạng và loại credential lâu dài khỏi máy build.
4. **Kiểm soát dependency:** chuẩn hóa lockfile, registry, cache, SCA và SBOM; xử lý dependency có rủi ro theo chính sách.
5. **Tạo bằng chứng phát hành:** gắn digest, provenance và chữ ký với artifact; lưu thông tin builder và commit nguồn.
6. **Xác minh ở deployment:** dùng danh tính riêng theo môi trường, phê duyệt production và kiểm tra artifact trước khi triển khai.
7. **Kiểm toán và diễn tập:** kiểm tra khả năng truy vết commit đến môi trường, thử tình huống token bị lộ hoặc artifact bị thay thế, rồi cập nhật quy trình ứng phó.

Không nên đánh giá mức bảo vệ chỉ bằng số lượng công cụ đã tích hợp. Một pipeline có nhiều scanner nhưng token ghi production được cấp cho mọi pull request vẫn có rủi ro nghiêm trọng. Hãy đo bằng các điều kiện có thể kiểm chứng: job không cần quyền thì không có quyền; artifact phát hành truy được về commit và builder; deployment từ chối artifact không đủ bằng chứng; và mọi ngoại lệ đều có chủ sở hữu.

## 14. Danh sách kiểm tra khi review pipeline

- [ ] Nhánh phát hành và workflow nhạy cảm có review, owner và audit trail.
- [ ] Sự kiện không tin cậy không nhận secret hoặc quyền ghi không cần thiết.
- [ ] Action, reusable workflow và dependency được pin/kiểm soát nguồn.
- [ ] Runner được cô lập theo mức tin cậy, có vòng đời ngắn và không giữ credential sau job.
- [ ] Cache không tạo đường truyền dữ liệu từ job không tin cậy sang job đặc quyền.
- [ ] Secret được cấp đúng lúc, đúng workload, có thời hạn và phạm vi giới hạn.
- [ ] Job build, job ký và job deploy có danh tính cùng quyền tách biệt.
- [ ] Artifact có digest bất biến, SBOM và provenance phù hợp.
- [ ] Hệ thống deploy xác minh chữ ký, signer, provenance, policy và digest.
- [ ] Security gate phân biệt pass, fail và không thể kiểm tra; ngoại lệ có thời hạn.
- [ ] Production có cơ chế phê duyệt và audit event gắn với artifact thực tế.
- [ ] Có thể truy vết từ một deployment về commit, pipeline run, builder và người phê duyệt.

## Kết luận

Bảo vệ pipeline CI/CD là bảo vệ chuỗi quyền có thể biến một thay đổi mã nguồn thành hành động trên production. Kiểm soát mã nguồn và workflow xác định ai được phép thay đổi quy trình; runner và dependency quyết định mã nào được thực thi; quản lý secret giới hạn danh tính mà job có thể sử dụng; provenance và chữ ký chứng minh artifact được tạo ra như thế nào; security gate và xác minh deployment quyết định artifact nào được phép đi vào môi trường.

Khi từng ranh giới có quyền tối thiểu, đầu vào được phân loại theo mức tin cậy và bằng chứng được xác minh xuyên suốt, pipeline trở thành một đường phát hành có thể kiểm soát và kiểm toán. Khi đó, một lần chạy thành công mang ý nghĩa rõ ràng: đúng nguồn, đúng quy trình, đúng artifact và đúng quyền đã được cho phép.
