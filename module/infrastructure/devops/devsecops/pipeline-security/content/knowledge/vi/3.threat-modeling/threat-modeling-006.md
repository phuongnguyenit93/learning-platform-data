# Nguy cơ giả mạo, thay thế hoặc sửa gói phần mềm

## Vì sao gói phần mềm là một ranh giới tin cậy

Một ứng dụng thường không chỉ gồm mã do nhóm phát triển viết. Quá trình build còn tải thư viện trực tiếp và gián tiếp, công cụ biên dịch, plugin, action của CI, image nền và các gói được phân phối qua registry hoặc mirror. Mỗi thành phần có thể đưa mã vào quá trình build hoặc vào sản phẩm cuối cùng. Nếu một gói bị giả mạo, bị thay thế bằng phiên bản độc hại hoặc bị sửa sau khi nhóm đã kiểm tra, kẻ tấn công có thể đưa mã của mình vào phần mềm mà không cần sửa repository của ứng dụng.

Trong phạm vi `DEVSECOPS_PIPELINE_SECURITY`, việc bảo vệ pipeline CI/CD bao gồm kiểm soát nguồn mã và workflow, runner, dependency, secret, artifact phát hành, security gate và thao tác triển khai. Bài học này tập trung vào một câu hỏi cụ thể: **làm thế nào một gói phần mềm hoặc artifact có thể bị giả mạo, thay thế hay sửa đổi trên đường từ nguồn cung đến môi trường chạy, và làm thế nào phát hiện, ngăn chặn các đường tấn công đó?**

Gói phần mềm không đáng tin chỉ vì nó có tên quen thuộc, đến từ một registry thường dùng hoặc có phiên bản trông hợp lệ. Tên package và version là nhãn để tìm kiếm; chúng không tự chứng minh danh tính nhà phát hành hoặc nội dung byte được tải về. Ngược lại, một digest khớp chỉ chứng minh nội dung đang có giống nội dung đã được định danh bằng digest đó. Digest không tự chứng minh nội dung ban đầu là an toàn. Cần kết hợp danh tính nguồn, tính toàn vẹn, provenance, chữ ký, chính sách chấp nhận và xác minh tại nơi sử dụng.

Sau bài học này, người đọc có thể:

- Xác định tài sản, tác nhân, ranh giới tin cậy và đường đi của package/artifact trong pipeline.
- Phân biệt dependency confusion, typosquatting, chiếm quyền nhà phát hành, registry poisoning, cache poisoning và artifact substitution.
- Phân tích nguy cơ giả mạo hoặc sửa gói theo mô hình đe dọa có thể kiểm chứng.
- Chọn biện pháp kiểm soát phù hợp ở khâu khai báo dependency, tải gói, build, lưu trữ, ký và triển khai.
- Thiết kế security gate kiểm tra danh tính nguồn, digest, chữ ký, provenance và SBOM.
- Lập kế hoạch ứng phó khi phát hiện package hoặc artifact bị xâm phạm.

## 1. Phân biệt giả mạo, thay thế và sửa đổi gói

Các thuật ngữ này liên quan với nhau nhưng mô tả những kiểu tấn công khác nhau. Phân biệt chúng giúp xác định bằng chứng cần thu thập và nơi đặt kiểm soát.

| Kiểu đe dọa | Điều gì xảy ra | Dấu hiệu thường gặp |
|---|---|---|
| Giả mạo (spoofing) | Kẻ tấn công làm cho package hoặc nguồn tải trông giống một thành phần hợp lệ | Tên gần giống, namespace sai, repository giả, maintainer hoặc chữ ký không đúng danh tính kỳ vọng |
| Thay thế (substitution) | Một package/artifact khác được cung cấp thay cho nội dung mà pipeline dự định sử dụng | Tag trỏ sang digest khác, version bị ghi đè, dependency được phân giải từ registry không mong đợi |
| Sửa đổi (tampering) | Nội dung package hoặc artifact bị thay đổi trong lúc lưu trữ, truyền tải hoặc xử lý | Checksum không khớp, chữ ký lỗi, nội dung khác giữa các lần tải, file trong archive bị thêm hoặc thay |
| Đầu độc nguồn cung (supply-chain compromise) | Tài khoản, máy build, registry, công cụ hoặc dependency upstream bị xâm phạm | Bản phát hành có hành vi bất thường, nhiều downstream consumer bị ảnh hưởng, provenance hoặc quy trình phát hành thay đổi |
| Chiếm quyền phát hành (publisher compromise) | Tài khoản maintainer, token publish hoặc khóa ký bị đánh cắp | Phiên bản mới được phát hành trái quy trình hoặc được ký bởi danh tính bị lạm dụng |
| Đầu độc cache (cache poisoning) | Dữ liệu không tin cậy được đưa vào cache rồi được job khác sử dụng | Kết quả build thay đổi theo cache, artifact/cache được chia sẻ giữa job khác mức tin cậy |

Một cuộc tấn công có thể kết hợp nhiều kiểu. Ví dụ, kẻ tấn công chiếm tài khoản maintainer để phát hành phiên bản độc hại (publisher compromise), dùng tên và version quen thuộc để đánh lừa người dùng (spoofing), sau đó pipeline tự động tải phiên bản đó (substitution ở góc nhìn của consumer). Nếu cache lưu nội dung độc hại và tái sử dụng cho các build sau, sự cố còn lan qua cache.

Cần phân biệt **package dependency** với **artifact do pipeline tạo ra**. Dependency là đầu vào của build. Artifact là đầu ra được lưu trữ hoặc triển khai, chẳng hạn binary, container image, package ứng dụng, chart hay bundle frontend. Kẻ tấn công có thể nhắm vào một trong hai, hoặc sửa dependency để làm artifact cuối cùng bị cài mã độc. Vì vậy, kiểm tra dependency ở lúc tải không thay thế được xác minh artifact trước deploy.

## 2. Xác định tài sản, tác nhân và phạm vi tin cậy

Mô hình đe dọa bắt đầu bằng việc xác định điều cần bảo vệ và nơi có thể xảy ra thay đổi. Đừng bắt đầu bằng danh sách công cụ; hãy mô tả luồng thực tế của dự án.

### Tài sản cần bảo vệ

- **Định danh dependency:** tên, namespace/scope, phiên bản, source URL, revision, checksum và các quy tắc phân giải package.
- **Nội dung gói:** file trong archive, binary, script cài đặt, metadata, manifest và dependency bắc cầu.
- **Danh tính nhà phát hành:** tài khoản maintainer, token publish, khóa ký, danh tính workload và thông tin chứng thực.
- **Hệ thống cung cấp package:** registry công cộng, registry nội bộ, proxy, mirror, repository nguồn và hệ thống lưu trữ artifact.
- **Quy trình build:** workflow, runner, toolchain, cache, biến môi trường, tham số build và quyền truy cập mạng.
- **Bằng chứng nguồn gốc:** lockfile, checksum, chữ ký, SBOM, provenance, attestation, kết quả scan và phê duyệt.
- **Môi trường sử dụng:** registry phát hành, hệ thống deploy, cluster, máy chủ, ứng dụng và dữ liệu mà package có thể truy cập khi chạy.

### Tác nhân và năng lực

| Tác nhân | Năng lực có thể có | Mục tiêu thường nhắm đến |
|---|---|---|
| Người đóng góp không đáng tin | Tạo pull request, thay đổi manifest, script cài đặt hoặc tham số workflow | Khiến pipeline tải/chạy dependency hoặc mã do họ kiểm soát |
| Kẻ chiếm tài khoản maintainer | Phát hành phiên bản, sửa metadata, thay đổi repository hoặc quản lý release | Đưa bản độc hại vào nguồn cung hợp lệ |
| Kẻ kiểm soát package/registry trung gian | Thay phản hồi, đầu độc mirror/cache, chặn hoặc chuyển hướng tải | Cung cấp nội dung khác với nguồn mà nhóm kỳ vọng |
| Kẻ xâm nhập CI/runner | Đọc token, sửa file trong workspace, thay binary sau build hoặc can thiệp kết quả scan | Tạo artifact độc hại hoặc giả mạo bằng chứng |
| Kẻ xâm nhập registry artifact | Ghi đè tag, thay object, sửa metadata hoặc lạm dụng quyền xóa/ghi | Thay artifact đã được phê duyệt bằng nội dung khác |
| Tài khoản nội bộ bị lạm dụng | Dùng quyền hợp lệ để bỏ qua review, phát hành hoặc triển khai | Vượt qua quy trình kiểm soát và che giấu nguồn gốc |

Mô hình cần ghi rõ giả định về năng lực. Ví dụ: “kẻ tấn công có thể đăng package công khai nhưng không kiểm soát registry nội bộ”; hoặc “runner build có thể bị chiếm sau khi thực thi script dependency”. Giả định cụ thể giúp đánh giá liệu một biện pháp có thật sự ngăn được đường tấn công hay chỉ bảo vệ trước một đối thủ yếu hơn.

### Sơ đồ luồng dữ liệu và ranh giới

Một luồng phổ biến có thể mô tả như sau:

```mermaid
flowchart LR
    A[Manifest và lockfile trong repository] --> B[Package manager]
    B --> C[Registry, proxy hoặc mirror]
    C --> D[Runner tải và giải nén dependency]
    D --> E[Build và kiểm thử]
    E --> F[Artifact]
    F --> G[Registry artifact]
    G --> H[Security gate xác minh]
    H --> I[Deployment]
    I --> J[Môi trường chạy]
    K[Maintainer, token và khóa ký] --> C
    L[Workflow, runner và cache] --> D
    M[SBOM, provenance và chữ ký] --> H
```

Ở mỗi mũi tên, hãy ghi dữ liệu nào được chuyển, giao thức nào được dùng, danh tính nào được xác thực, quyền nào được sử dụng và bên nào có thể sửa dữ liệu. Một registry nội bộ có thể giảm phụ thuộc vào dịch vụ công cộng nhưng bản thân nó vẫn là ranh giới cần bảo vệ: quyền ghi, cơ chế đồng bộ, cache, tài khoản quản trị và log của registry đều có thể bị tấn công.

## 3. Các đường tấn công thường gặp

### Dependency confusion và namespace confusion

Dependency confusion xảy ra khi package manager phân giải một tên package nội bộ từ nguồn công cộng hoặc nguồn không được dự định. Ví dụ, nhóm có package nội bộ tên `billing-utils`, nhưng cấu hình registry không khóa namespace hoặc thứ tự nguồn. Kẻ tấn công công bố package công khai cùng tên với version cao hơn hoặc metadata khiến package manager chọn nhầm nguồn.

Namespace confusion rộng hơn vấn đề trùng tên đơn giản. Một hệ sinh thái có thể phân biệt package theo scope, group, repository, registry hoặc quy tắc ưu tiên. Nếu cấu hình không ràng buộc namespace với registry đáng tin, một package tương tự có thể được phân giải từ nơi khác.

Biện pháp kiểm soát:

- Dành namespace/scope riêng cho package nội bộ và cấu hình package manager chỉ lấy namespace đó từ registry nội bộ được phê duyệt.
- Thiết lập quy tắc nguồn theo từng nhóm package; tránh phụ thuộc vào thứ tự tìm kiếm ngầm định.
- Dùng registry proxy có chính sách allowlist, ghi log nguồn upstream và ngăn package nội bộ bị ghi đè từ nguồn công cộng.
- Kiểm tra nguồn thực tế được resolve trong build log hoặc metadata lockfile; không chỉ kiểm tra tên và version.
- Đăng ký/giữ chỗ namespace quan trọng ở các registry liên quan khi hệ sinh thái hỗ trợ.

### Typosquatting và package giả mạo

Kẻ tấn công phát hành package có tên gần giống package phổ biến, khác một ký tự, dấu gạch, cách viết hoặc namespace. Developer có thể gõ nhầm tên; script cài đặt có thể tham chiếu nhầm; hoặc tài liệu giả mạo hướng dẫn cài package sai. Package giả cũng có thể sao chép README và metadata của dự án thật để tạo cảm giác hợp lệ.

Biện pháp kiểm soát:

- Duy trì danh sách dependency được chấp thuận cho dự án nhạy cảm; review thay đổi manifest và lockfile.
- Kiểm tra repository nguồn, tổ chức sở hữu, lịch sử phát hành và maintainer trước khi thêm dependency mới.
- Dùng công cụ phát hiện package tương tự tên hoặc bất thường trong metadata, nhưng yêu cầu review người thật cho thay đổi có rủi ro.
- Tránh cài package trực tiếp theo hướng dẫn không được xác minh; không dùng tên package được cung cấp qua issue/comment không tin cậy.
- Ưu tiên package có lịch sử phát hành, quy trình bảo trì và kênh phân phối rõ ràng; đây là tín hiệu đánh giá, không phải bằng chứng an toàn tuyệt đối.

### Chiếm quyền tài khoản maintainer hoặc token phát hành

Tài khoản maintainer có quyền phát hành package là mục tiêu hấp dẫn. Kẻ tấn công có thể lấy mật khẩu, token CI, token publish hoặc khóa ký để phát hành phiên bản mới. Một bản phát hành như vậy có thể đến từ đúng namespace, đúng version pattern và registry hợp lệ nên kiểm tra tên package không phát hiện được.

Biện pháp kiểm soát:

- Bật MFA chống phishing cho tài khoản có quyền publish; quản lý quyền theo vai trò và rà soát thành viên định kỳ.
- Dùng token publish có thời hạn, scope giới hạn, có thể thu hồi; tránh token cá nhân dùng lâu dài trong workflow.
- Ưu tiên trusted publishing/workload identity khi registry hỗ trợ, với điều kiện ràng buộc repository, workflow, branch/tag và môi trường.
- Bảo vệ workflow phát hành bằng review, CODEOWNERS, tag protection và quyền chạy release tách biệt.
- Yêu cầu quy trình phê duyệt hoặc hai người kiểm soát đối với package có ảnh hưởng rộng hoặc bản phát hành đặc biệt nhạy cảm.
- Theo dõi thay đổi quyền maintainer, token mới, release ngoài lịch và thay đổi bất thường trong metadata.

### Registry, proxy và mirror bị đầu độc

Registry hoặc proxy có thể bị cấu hình sai, bị chiếm quyền quản trị, hoặc trả nội dung khác do cache sai. Mirror không đồng bộ đúng có thể giữ phiên bản cũ, phục vụ metadata mới với nội dung cũ, hoặc phân phối gói đã bị thay thế. Nếu pipeline chỉ tin vào việc tải qua HTTPS mà không kiểm tra nội dung và danh tính, nó vẫn có thể nhận package không đúng dự kiến từ một endpoint hợp lệ nhưng đã bị xâm phạm.

Biện pháp kiểm soát:

- Giới hạn ai có thể publish, xóa, ghi đè hoặc thay đổi proxy/mirror; tách quyền quản trị registry khỏi quyền deploy production.
- Dùng TLS để bảo vệ kênh truyền, đồng thời xác minh digest/chữ ký ở cấp package hoặc artifact.
- Bật audit log cho thao tác publish, delete, retag, thay đổi cấu hình upstream và quản lý quyền.
- Đồng bộ mirror có kiểm soát, ghi lại upstream, thời điểm đồng bộ và digest; có quy trình xử lý khi upstream thu hồi hoặc đánh dấu package độc hại.
- Cấu hình retention và immutable policy phù hợp cho version đã phát hành; kiểm soát việc xóa và tái tạo cùng version.
- Kiểm thử khả năng khôi phục registry từ nguồn đáng tin và xác minh lại nội dung sau khôi phục.

### Thay version hoặc ghi đè tag

Một manifest có thể chỉ định version như `1.4.2`, nhưng registry hoặc repository vẫn có thể cho phép nội dung tại version đó bị thay thế. Với container, tag như `stable` hoặc `latest` có thể trỏ đến digest mới. Với source dependency, branch hoặc tag Git có thể di chuyển. Vì thế, version string không phải lúc nào cũng là định danh nội dung bất biến.

Biện pháp kiểm soát:

- Khóa version và commit/revision cụ thể; với package manager hỗ trợ, ghi checksum hoặc hash nội dung trong lockfile.
- Dùng digest cho container image và artifact khi triển khai, thay vì chỉ dùng tag.
- Bật chính sách không ghi đè version đã phát hành; kiểm soát retag và xóa.
- So sánh digest đã phê duyệt với digest thực tế tại lúc deploy.
- Khi cập nhật dependency, tạo thay đổi manifest/lockfile qua pull request và review như thay đổi mã nguồn.

### Cache poisoning và dữ liệu build không đáng tin

Cache package, cache build, cache action và workspace có thể mang dữ liệu từ lần chạy trước sang lần chạy sau. Nếu job từ pull request không đáng tin có thể ghi cache mà job phát hành có đặc quyền sẽ đọc, dữ liệu độc hại có thể vượt qua ranh giới job. Cache bị khôi phục từ key quá rộng hoặc không gắn với lockfile cũng có thể đưa dependency cũ/khác vào build.

Biện pháp kiểm soát:

- Tách cache theo repository, nhánh và mức tin cậy; job không tin cậy không được ghi cache mà job phát hành dùng.
- Đưa lockfile hash, toolchain version và các tham số quan trọng vào cache key.
- Không xem cache là nguồn chân lý; xác minh integrity hoặc tái tải từ registry đáng tin khi build phát hành.
- Hạn chế quyền đọc/ghi cache và ghi nhận nguồn cache được khôi phục.
- Xóa hoặc cô lập cache khi có dấu hiệu xâm nhập; không tái sử dụng cache đáng ngờ trong điều tra.

### Sửa đổi trên runner hoặc sau bước kiểm tra

Một package có thể được tải và quét đúng, nhưng runner bị chiếm sau đó có thể sửa file trong workspace, thay binary, đổi kết quả scan hoặc tạo artifact khác. Nếu bước deploy chỉ tin trạng thái “scan passed” được truyền qua biến hoặc artifact do cùng runner kiểm soát, bằng chứng có thể bị giả mạo.

Biện pháp kiểm soát:

- Cô lập runner, dùng môi trường tạm thời, giới hạn quyền hệ điều hành và egress.
- Tách job build, ký/attest và deploy; cấp danh tính và credential riêng cho từng job.
- Tạo provenance từ builder có thể xác thực, gắn với digest thực tế của artifact.
- Ký hoặc attestation artifact bằng danh tính workload có ràng buộc; không để mã build không tin cậy truy cập khóa ký.
- Xác minh chữ ký, signer, provenance và digest ở hệ thống tiêu thụ độc lập trước khi triển khai.
- Bảo vệ log và kết quả gate khỏi quyền sửa của job đang được kiểm tra.

## 4. Dùng STRIDE để phân loại mối đe dọa

STRIDE là cách gợi ý các nhóm mối đe dọa theo thành phần hoặc luồng dữ liệu. Không cần ép mọi nhóm vào mọi hệ thống; hãy dùng nó để kiểm tra xem mô hình có bỏ sót kiểu rủi ro nào không.

| Nhóm STRIDE | Câu hỏi trong bối cảnh package/artifact | Ví dụ |
|---|---|---|
| Spoofing – giả mạo | Thành phần có thể giả danh package, namespace, maintainer hoặc builder không? | Package giả tên gần giống; workflow giả danh nguồn build đáng tin |
| Tampering – sửa đổi | Ai có thể thay nội dung package, metadata, lockfile, cache hoặc artifact? | Ghi đè version; sửa binary sau scan; thay manifest trong registry |
| Repudiation – chối bỏ | Có thể xác định ai phát hành, tải, ký, phê duyệt và triển khai không? | Registry thiếu audit log; chữ ký dùng chung không truy được danh tính |
| Information disclosure – lộ thông tin | Package/script có thể đọc secret hoặc dữ liệu nội bộ trong build không? | Lifecycle script đọc token registry hoặc biến môi trường |
| Denial of service – từ chối dịch vụ | Kẻ tấn công có thể ngăn tải dependency, phá cache hoặc làm registry không sẵn sàng không? | Xóa package quan trọng; làm hỏng mirror; tạo version gây lỗi resolver |
| Elevation of privilege – nâng quyền | Package hoặc job có thể dùng quyền của runner/deployer vượt mức cần thiết không? | Script cài đặt lấy credential cloud; dependency build chạy trong job có quyền production |

STRIDE không thay thế phân tích luồng dữ liệu hay đánh giá rủi ro. Một threat model tốt nối mỗi mối đe dọa với tài sản, điều kiện khai thác, tác động, biện pháp hiện có, bằng chứng và người chịu trách nhiệm.

## 5. Phân tích đường tấn công từ nguồn đến môi trường chạy

Hãy mô tả chuỗi sự kiện mà kẻ tấn công cần đạt được. Ví dụ dưới đây là một attack path giả định:

1. Kẻ tấn công kiểm soát một package upstream hoặc tạo package giả có tên gần giống dependency nội bộ.
2. Cấu hình resolver, namespace hoặc manifest khiến pipeline chọn package đó.
3. Runner tải package và thực thi script cài đặt hoặc mã của dependency trong lúc build/test.
4. Mã độc đọc token, sửa workspace, thay output hoặc tạo artifact có hành vi ẩn.
5. Pipeline tạo artifact và lưu vào registry mà không gắn hoặc không xác minh provenance.
6. Job deploy dùng tag có thể thay đổi hoặc tin kết quả gate do chính runner tạo.
7. Artifact độc hại được đưa vào staging/production và có thể truy cập tài nguyên theo quyền của ứng dụng.

Ở mỗi bước, hãy tìm một điểm chặn độc lập. Ví dụ: ràng buộc namespace ngăn bước 2; lockfile/hash và kiểm tra nguồn giảm khả năng thay package; runner không có secret giảm tác động bước 3; builder/provenance và chữ ký làm lộ thay đổi bước 4–5; deployment kiểm tra digest và policy chặn bước 6–7.

Không phải mọi kiểm soát đều có thể chặn mọi đường tấn công. Hash trong lockfile giúp phát hiện nội dung khác với nội dung đã khóa, nhưng nếu attacker sửa đồng thời manifest/lockfile trong một pull request được merge thì hash mới có thể hợp lệ về mặt kỹ thuật. Vì thế, thay đổi lockfile cần review, dependency source cần được kiểm tra và policy cần đánh giá package mới. Chữ ký giúp xác thực danh tính ký, nhưng không bảo vệ nếu khóa hoặc danh tính ký bị lạm dụng. SBOM giúp biết thành phần nào có mặt, nhưng không tự ngăn package độc hại chạy.

## 6. Đánh giá rủi ro và ưu tiên xử lý

Đánh giá rủi ro cần xem xét ít nhất bốn yếu tố:

- **Khả năng khai thác:** attacker có thể đăng package, chiếm tài khoản, sửa registry hoặc tác động runner dễ đến mức nào?
- **Phạm vi tiếp cận:** package được dùng bởi một job thử nghiệm hay hàng trăm ứng dụng; có được cài tự động hay chỉ khi người dùng thao tác?
- **Quyền khi thực thi:** mã dependency chạy trong sandbox không có secret hay trong job có quyền ghi registry, đọc cloud token hoặc triển khai?
- **Tác động:** package có thể sửa artifact, lấy credential, truy cập dữ liệu, thay đổi hạ tầng hoặc làm gián đoạn phát hành đến mức nào?

Có thể dùng ma trận định tính để thống nhất thứ tự ưu tiên. Các mức phải được định nghĩa trong chính sách tổ chức; bảng này chỉ minh họa cách suy luận.

| Khả năng | Tác động | Ưu tiên xử lý gợi ý |
|---|---|---|
| Cao | Cao | Khẩn cấp: cô lập đường tải/chạy, thu hồi credential liên quan và xác minh artifact bị ảnh hưởng |
| Cao | Trung bình | Cao: thêm gate hoặc hạn chế quyền trước lần phát hành tiếp theo |
| Trung bình | Cao | Cao: kiểm soát nguồn, chữ ký/provenance và phê duyệt độc lập |
| Thấp | Cao | Điều tra giả định, giảm blast radius và chuẩn bị phát hiện/ứng phó |
| Thấp | Thấp | Theo dõi và xử lý theo chu kỳ quản lý dependency |

Đừng đánh giá một package chỉ bằng số CVE. Package không có CVE vẫn có thể độc hại hoặc bị giả mạo; package có CVE cũng cần đánh giá khả năng khai thác, đường gọi và phạm vi sử dụng. Đối với package thực thi script cài đặt hoặc được dùng trong công cụ build, quyền của runner thường làm thay đổi đáng kể mức tác động.

## 7. Thiết kế kiểm soát theo từng giai đoạn pipeline

### Trước khi dependency được chấp nhận

- Dùng manifest và lockfile được quản lý trong repository; review thay đổi thêm/xóa/nâng version.
- Xác minh tên, namespace, registry, repository nguồn và danh tính nhà phát hành.
- Đặt chính sách cho dependency mới: chủ sở hữu, mục đích, license, mức bảo trì, quy trình phát hành và khả năng thay thế.
- Kiểm tra dependency trực tiếp lẫn bắc cầu; lưu đồ thị dependency hoặc SBOM để biết package nào đi vào sản phẩm.
- Dùng allowlist/denylist có quy trình quản trị; ngoại lệ cần có lý do, người phê duyệt và thời hạn.

### Khi tải và giải nén package

- Dùng TLS và registry được phê duyệt; xác thực endpoint và cấu hình namespace rõ ràng.
- Xác minh checksum/integrity hoặc chữ ký theo khả năng của hệ sinh thái.
- Với package manager hỗ trợ hash lock, giữ hash trong lockfile và yêu cầu resolver kiểm tra nội dung.
- Kiểm soát script cài đặt, plugin và công cụ tải động; thực thi trong runner cô lập với quyền tối thiểu.
- Ghi lại nguồn package, version, digest, thời điểm tải và pipeline run ID.

### Trong quá trình build

- Pin toolchain và image build theo phiên bản/digest đã phê duyệt.
- Không dùng runner đặc quyền cho mã từ pull request không tin cậy.
- Tách cache theo miền tin cậy; kiểm tra key và nguồn dữ liệu cache.
- Giới hạn egress để dependency script không thể gửi dữ liệu tùy ý ra ngoài.
- Chạy SCA, malware scanning hoặc kiểm tra policy phù hợp; lưu kết quả cùng định danh build.
- Không cấp signing key, production secret hoặc quyền deploy cho job chỉ có nhiệm vụ biên dịch.

### Khi đóng gói và lưu artifact

- Tạo artifact từ commit đã review và ghi nhận commit SHA, workflow, builder, toolchain và dependency.
- Tính digest của artifact sau khi build; mọi báo cáo SBOM, scan và attestation cần gắn với digest đó.
- Dùng registry có phân quyền write/read/delete rõ ràng; hạn chế ghi đè version hoặc tag đã phát hành.
- Ký artifact hoặc provenance bằng danh tính có thể xác minh; khóa ký không được truy cập bởi mã dependency.
- Lưu artifact và bằng chứng trong vùng có kiểm soát truy cập, retention và audit log.

### Trước khi triển khai

- Dùng digest bất biến để chọn artifact; không chỉ dựa vào tên tag hoặc version.
- Xác minh chữ ký, danh tính signer, provenance, commit nguồn, builder và policy phát hành.
- Đối chiếu SBOM với chính sách dependency và thông tin lỗ hổng mới nhất phù hợp.
- Xác minh artifact được deploy chính là artifact đã qua kiểm thử/gate, không build lại hoặc tải lại package không kiểm soát.
- Yêu cầu approval cho production theo mức rủi ro; lưu người phê duyệt và lý do ngoại lệ.
- Ghi digest thực tế triển khai và liên kết nó với pipeline run, environment và deployment event.

## 8. Hash, chữ ký, SBOM và provenance chứng minh điều gì?

Các bằng chứng này bổ sung cho nhau. Hiểu giới hạn của từng loại giúp tránh tạo cảm giác an toàn giả.

| Bằng chứng | Có thể hỗ trợ xác minh | Không tự chứng minh |
|---|---|---|
| Version/lockfile | Dependency dự kiến, phiên bản hoặc revision được chọn | Nhà phát hành đáng tin hoặc lockfile không bị sửa trái phép |
| Hash/digest | Nội dung nhận được khớp với digest đã biết | Nội dung an toàn hoặc digest được lấy từ nguồn đáng tin |
| Chữ ký | Nội dung/tuyên bố được ký bởi khóa hoặc danh tính tương ứng và không đổi sau khi ký | Người ký không bị xâm phạm, package không độc hại hoặc quy trình phát hành đạt chuẩn |
| SBOM | Thành phần, phiên bản và quan hệ dependency được khai báo trong artifact | SBOM đầy đủ/chính xác nếu quy trình tạo nó bị lỗi hoặc bị can thiệp |
| Provenance | Nguồn, builder, quy trình và tham số được tuyên bố cho artifact | Builder hoàn toàn an toàn nếu danh tính hoặc hạ tầng builder bị kiểm soát |
| Attestation | Tuyên bố có cấu trúc được liên kết với subject/digest và danh tính tạo | Tuyên bố đúng nếu producer không đáng tin hoặc consumer không kiểm tra policy |
| Audit log | Ai đã thực hiện hành động và khi nào, nếu log được bảo vệ | Không có hành động ngoài hệ thống ghi log hoặc log không bị sửa |

Một chuỗi kiểm chứng có ý nghĩa thường là: lockfile chỉ ra dependency dự kiến; resolver tải từ nguồn được phép; hash/chữ ký xác nhận nội dung; builder tạo artifact; provenance ghi nguồn và quy trình; SBOM mô tả thành phần; signer tạo attestation; deployment kiểm tra tất cả bằng chứng theo policy và dùng đúng digest.

Các tiêu chuẩn và công cụ như SLSA provenance, in-toto attestations, Sigstore/cosign hoặc định dạng SBOM SPDX/CycloneDX có thể hỗ trợ các phần của chuỗi này. Việc dùng tên tiêu chuẩn hay công cụ không tự tạo ra bảo đảm. Cần kiểm tra cấu hình signer, nguồn identity, builder, nội dung predicate, cách lưu bằng chứng và chính sách verifier ở nơi triển khai.

## 9. Ví dụ kiểm soát dependency và artifact

Ví dụ sau là **mã giả mô tả policy**, không phải cấu hình dùng trực tiếp cho một package manager hoặc CI cụ thể:

```yaml
dependency_policy:
  allowed_registries:
    - internal_registry
    - approved_public_proxy
  internal_namespaces:
    - "@company/*"
  require:
    - reviewed_manifest_and_lockfile
    - pinned_version_or_revision
    - integrity_hash_when_supported
    - source_recorded
  reject:
    - unapproved_registry
    - mutable_reference_for_release
    - unknown_package_namespace

build_policy:
  runner:
    trust_pool: isolated_release
    ephemeral: true
    production_secrets: false
  cache:
    share_with_untrusted_jobs: false
    key_includes_lockfile_hash: true
  outputs:
    - artifact_digest
    - sbom
    - build_provenance
    - signed_attestation

deployment_policy:
  require:
    - immutable_artifact_digest
    - signature_valid
    - signer_identity_approved
    - provenance_matches_source_and_builder
    - sbom_policy_passed
    - security_gate_passed
    - environment_approval
  deploy_by_digest: true
```

Mô hình trên đặt ra điều kiện kiểm tra ở ba thời điểm: dependency được resolve, artifact được tạo, và artifact được tiêu thụ. Một policy có ích phải được thực thi ở các điểm có thể từ chối hành động. Nếu chỉ sinh báo cáo mà registry/deployer vẫn chấp nhận mọi nội dung, policy chưa tạo ra rào chắn.

### Ví dụ lockfile có hash

Một số hệ sinh thái hỗ trợ lockfile lưu checksum hoặc hash để package manager xác minh nội dung tải về. Ví dụ khái niệm:

```text
package: example-library
version: 2.4.1
source: approved-registry
integrity: sha512-<expected-content-digest>
```

Khi tải package, công cụ so sánh nội dung với hash được khóa. Nếu khác, quá trình cài đặt phải thất bại hoặc yêu cầu xử lý rõ ràng. Không được tự động cập nhật hash chỉ để làm build xanh khi chưa xác minh nguyên nhân. Hash phải được review cùng thay đổi lockfile và lấy từ quy trình tin cậy. Cấu trúc trường và cách tính hash phụ thuộc package manager; ví dụ trên chỉ minh họa ý nghĩa.

### Ví dụ xác minh artifact theo digest

Với container image, tag dễ đọc hữu ích cho vận hành, nhưng deployment nên tham chiếu digest bất biến sau khi xác minh. Quy trình minh họa:

1. Build image từ commit đã review.
2. Tính digest image và lưu artifact trong registry.
3. Tạo SBOM, provenance và chữ ký gắn với digest.
4. Security gate kiểm tra digest, chữ ký, signer, nguồn và policy.
5. Hệ thống deploy lấy đúng digest đã qua gate.
6. Audit record lưu digest thực tế chạy trong môi trường.

Nếu tag được cập nhật sau bước 4, deployment theo digest vẫn lấy đúng nội dung đã xác minh. Nếu chỉ triển khai theo tag, hệ thống có thể nhận nội dung khác với nội dung đã được gate.

## 10. Security gate cho package và artifact

Security gate nên có kết quả rõ ràng: pass, fail hoặc cần xử lý thủ công. “Không quét được”, “không có dữ liệu” hoặc “không xác định được nguồn” không tương đương với pass.

| Gate | Điều kiện kiểm tra | Khi không đạt |
|---|---|---|
| Dependency intake | Namespace, registry, version, repository và owner được chấp thuận | Chặn thêm dependency; yêu cầu xác minh nguồn |
| Lockfile review | Manifest/lockfile thay đổi có review; hash/revision hợp lệ | Không merge hoặc yêu cầu giải trình |
| Package integrity | Hash/chữ ký khớp; nguồn tải đúng policy | Dừng build, cách ly package và lưu bằng chứng |
| Build environment | Runner, toolchain, cache và quyền đáp ứng baseline | Không phát hành artifact từ build đó |
| Artifact provenance | Digest, commit, builder và workflow được liên kết | Từ chối ký hoặc phát hành |
| Release verification | Chữ ký và signer được chấp thuận; SBOM/provenance đạt policy | Không promote artifact |
| Deployment | Digest đúng, policy pass và approval hợp lệ | Từ chối triển khai, tạo audit event |

Để gate đáng tin cậy:

- Chỉ định rõ policy owner và người có quyền phê duyệt ngoại lệ.
- Lưu phiên bản policy, scanner, dữ liệu advisory và kết quả kiểm tra.
- Không để job build tự sửa kết quả gate hoặc tự cấp quyền bỏ qua gate.
- Dùng verifier độc lập tại registry hoặc deployment khi có thể.
- Ngoại lệ cần có phạm vi, lý do, thời hạn và kế hoạch khắc phục.
- Kiểm tra định kỳ rằng gate thật sự chặn được artifact sai digest, signer không hợp lệ hoặc provenance thiếu.

## 11. Tình huống phân tích: package nội bộ bị thay bằng package công khai

Giả sử nhóm phát triển có dependency nội bộ `@company/payment-rules`. Một thay đổi cấu hình package manager làm namespace `@company` không còn gắn riêng với registry nội bộ. Trong lần build tiếp theo, resolver có thể tìm package từ registry công cộng. Một bên ngoài đăng package cùng tên hoặc chiếm quyền tên chưa được giữ chỗ, rồi phát hành version được resolver chọn.

**Tài sản bị đe dọa:** mã thực thi trong build, token có thể truy cập từ runner, artifact ứng dụng và dữ liệu production mà ứng dụng xử lý.

**Đường tấn công:** cấu hình nguồn bị nới lỏng → resolver chọn sai registry → runner tải package không mong đợi → script cài đặt hoặc mã package chạy → artifact chứa thay đổi độc hại → gate không kiểm tra nguồn/digest → deployment chấp nhận artifact.

**Dấu hiệu cần tìm:** lockfile hoặc log resolver ghi nguồn registry khác; package metadata/repository thay đổi; version mới xuất hiện bất thường; script cài đặt mới; digest package không khớp; runner có kết nối egress lạ; artifact provenance thiếu hoặc ghi builder không đúng.

**Kiểm soát phòng ngừa:** gắn namespace nội bộ với registry nội bộ; review cấu hình package manager; lock version và hash; dùng proxy có allowlist; không cấp secret cho bước cài dependency; tách job build khỏi deploy; tạo provenance và xác minh artifact tại deploy.

**Ứng phó nếu đã xảy ra:** dừng phát hành liên quan; xác định khoảng thời gian và pipeline run bị ảnh hưởng; cách ly package và cache; thu hồi/rotate token có thể đã lộ; xác định artifact nào được build từ package đó; chặn digest bị ảnh hưởng; dựng lại từ commit và dependency đã xác minh; kiểm tra môi trường đã nhận artifact; thông báo cho chủ sở hữu ứng dụng và lưu bằng chứng điều tra.

Việc xóa package khỏi manifest hoặc gỡ version khỏi registry không đủ nếu artifact đã được build và triển khai. Cần truy vết digest từ build đến môi trường chạy để biết chính xác phạm vi ảnh hưởng.

## 12. Ứng phó khi nghi ngờ package hoặc artifact bị xâm phạm

Khi có tín hiệu bất thường, ưu tiên giữ bằng chứng và hạn chế lan rộng. Quy trình có thể gồm:

1. **Dừng luồng phát hành:** tạm ngăn promote/deploy artifact liên quan; khóa quyền ghi hoặc retag nếu nghi registry bị lạm dụng.
2. **Xác định phạm vi:** tìm package name, namespace, version, digest, source, pipeline run, commit, builder và các ứng dụng đã tiêu thụ.
3. **Cách ly nguồn:** chặn package hoặc registry endpoint bị nghi ngờ; cách ly cache; giữ bản sao package và metadata phục vụ điều tra.
4. **Bảo vệ danh tính:** thu hồi token publish, credential registry, khóa hoặc workload identity có khả năng bị lạm dụng; xoay vòng secret đã có thể bị đọc.
5. **Kiểm tra artifact:** so sánh digest, chữ ký, provenance và SBOM; xác định artifact được tạo từ dependency nào và có được triển khai ở đâu.
6. **Làm sạch và phát hành lại:** build từ nguồn đã xác minh trên runner sạch, dùng dependency/registry đáng tin và tạo bằng chứng mới.
7. **Khôi phục có kiểm soát:** triển khai digest đã xác minh, theo dõi hành vi và chuẩn bị rollback.
8. **Rút kinh nghiệm:** tìm nguyên nhân gốc, bổ sung gate, cập nhật threat model và kiểm tra các dự án dùng chung dependency hoặc runner.

Không xóa log, cache hoặc package nghi vấn trước khi thu thập bằng chứng cần thiết. Nếu cần gỡ package khỏi registry để ngăn tải mới, hãy bảo toàn bản sao, digest và metadata theo quy trình điều tra. Phối hợp với nhà cung cấp registry hoặc maintainer upstream khi sự cố nằm ngoài phạm vi kiểm soát nội bộ.

## 13. Những giả định sai thường làm mô hình đe dọa yếu đi

- **“HTTPS là đủ.”** TLS bảo vệ kênh truyền đến endpoint đã xác thực; nó không chứng minh endpoint hoặc package bên trong không bị xâm phạm.
- **“Tên và version khớp là đủ.”** Package có thể bị ghi đè, resolve từ registry khác hoặc được phát hành bởi tài khoản bị chiếm quyền.
- **“Lockfile luôn bảo vệ nội dung.”** Lockfile chỉ có tác dụng theo cơ chế của package manager và chỉ đáng tin nếu thay đổi lockfile được kiểm soát; attacker có thể sửa cả lockfile.
- **“Có chữ ký nghĩa là an toàn.”** Chữ ký cần gắn với danh tính và policy đáng tin; khóa ký hoặc tài khoản phát hành có thể bị lạm dụng.
- **“Có SBOM là đã kiểm soát dependency.”** SBOM là danh mục, không phải cơ chế ngăn chặn; nó có thể thiếu hoặc sai nếu quy trình tạo không đáng tin.
- **“Registry nội bộ không thể bị tấn công.”** Registry nội bộ vẫn có quyền quản trị, upstream, proxy, cache và credential cần bảo vệ.
- **“Scan pass nghĩa là artifact đã được kiểm tra.”** Cần xác nhận kết quả scan gắn với đúng digest được triển khai, không phải một artifact khác.
- **“Build lại sẽ giải quyết.”** Build lại từ cùng nguồn hoặc cache bị xâm phạm có thể tái tạo artifact độc hại. Cần làm sạch môi trường, xác minh nguồn và tái tạo bằng builder đáng tin.

## 14. Danh sách kiểm tra threat model

Khi review một pipeline hoặc package mới, hãy xác nhận:

- [ ] Đã liệt kê package trực tiếp, dependency bắc cầu, toolchain, action/plugin và image nền.
- [ ] Đã xác định registry/namespace hợp lệ cho từng nhóm package.
- [ ] Dependency mới và thay đổi lockfile có owner, review và lý do.
- [ ] Resolver không thể âm thầm lấy package nội bộ từ nguồn công cộng ngoài policy.
- [ ] Version/revision được pin; hash hoặc integrity được xác minh khi hệ sinh thái hỗ trợ.
- [ ] Registry/proxy/mirror có phân quyền, audit log và chính sách chống ghi đè phù hợp.
- [ ] Tài khoản maintainer, token publish và khóa ký được bảo vệ, giới hạn và có thể thu hồi.
- [ ] Runner tải/cài dependency được cô lập, không có secret hoặc quyền deploy không cần thiết.
- [ ] Cache được tách theo mức tin cậy và không truyền dữ liệu từ job không tin cậy sang job đặc quyền.
- [ ] Artifact có digest bất biến, SBOM và provenance gắn với đúng nội dung.
- [ ] Chữ ký được xác minh theo danh tính signer và policy tại nơi tiêu thụ.
- [ ] Deployment dùng digest đã qua gate và ghi nhận artifact thực tế chạy.
- [ ] Có thể truy vết package bị ảnh hưởng đến pipeline run và môi trường đã nhận artifact.
- [ ] Có quy trình dừng phát hành, thu hồi credential, cách ly cache và dựng lại từ nguồn đáng tin.

## Kết luận

Nguy cơ giả mạo, thay thế hoặc sửa gói phần mềm xuất hiện ở nhiều điểm: tên và namespace dependency, tài khoản maintainer, registry/proxy, lockfile, cache, runner, artifact registry và bước triển khai. Mô hình đe dọa cần nối các điểm đó thành một luồng có tài sản, tác nhân, quyền, ranh giới và bằng chứng rõ ràng.

Một pipeline có thể kiểm soát rủi ro khi nó biết package đến từ đâu, nội dung nào được tải, builder nào đã tạo artifact và digest nào thực sự được triển khai. Lockfile, hash, chữ ký, SBOM, provenance và audit log hỗ trợ các câu trả lời khác nhau; security gate phải kiểm tra chúng theo policy tại nơi có quyền chấp nhận hoặc từ chối. Khi một bằng chứng không có, không hợp lệ hoặc không khớp, phát hành cần dừng để xác minh.
