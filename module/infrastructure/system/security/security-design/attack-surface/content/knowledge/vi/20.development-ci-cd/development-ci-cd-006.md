# Package registry

Package registry là dịch vụ lưu trữ, quản lý và phân phối package để ứng dụng, thư viện và công cụ build có thể khai báo, tải và sử dụng dependency. Registry có thể phục vụ nhiều hệ sinh thái như npm, PyPI, Maven, NuGet, RubyGems, Go modules, Cargo hoặc package của hệ điều hành. Một tổ chức có thể dùng public registry, private registry, registry proxy/cache hoặc mô hình kết hợp để phân phối package nội bộ và package từ bên ngoài.

Trong Development và CI/CD attack surface, package registry là một ranh giới tin cậy quan trọng của chuỗi cung ứng phần mềm. Một package độc hại hoặc bị thay thế có thể được tải vào máy developer, CI runner, build agent và cuối cùng xuất hiện trong ứng dụng production. Credential publish bị lộ có thể cho phép attacker phát hành phiên bản giả mạo dưới tên package nội bộ; cấu hình registry sai có thể khiến package private bị tải từ public registry hoặc làm lộ tên package nội bộ. Registry cũng lưu metadata về dự án, dependency, phiên bản và hoạt động phát hành, có thể tiết lộ cấu trúc hệ thống.

Bảo vệ package registry cần kiểm kê nguồn package và repository, phân biệt public/private scope, xác thực và giới hạn quyền publish/pull, bảo vệ quy trình phát hành, kiểm tra nguồn gốc và tính toàn vẹn package, quản lý dependency/lockfile, kiểm soát proxy/cache và giám sát thay đổi. Cần xem xét toàn bộ đường đi từ source và build pipeline đến registry, package manager và môi trường runtime.

## 1. Vai trò của package registry trong vòng đời phần mềm

Một luồng dependency và package release thường gồm:

1. Developer khai báo dependency trong manifest của dự án.
2. Package manager đọc cấu hình registry, version constraint và lockfile.
3. Client tải package trực tiếp hoặc qua proxy/cache.
4. CI cài dependency, chạy script build/test và tạo artifact.
5. Pipeline đóng gói package nội bộ hoặc sản phẩm.
6. Package được publish lên registry với version và metadata.
7. Các dự án hoặc môi trường khác tải package đã phát hành.
8. Dependency được cập nhật, thay thế hoặc gỡ bỏ theo lifecycle.
9. SBOM và release record liên kết package với sản phẩm sử dụng.

Mỗi bước có thể đưa mã hoặc dữ liệu từ một trust domain khác vào hệ thống. Registry có thể xác thực publisher, nhưng không tự chứng minh mã nguồn package an toàn. Package manager có thể xác minh checksum, nhưng checksum lấy từ metadata bị compromise không đủ chứng minh publisher đáng tin. CI có thể cài package từ registry nội bộ, nhưng registry proxy vẫn có thể chuyển tiếp nội dung từ upstream public.

## 2. Các loại registry và repository

| Loại | Mục đích | Điểm cần kiểm soát |
|---|---|---|
| Public registry | Phân phối package công khai cho cộng đồng | Publisher identity, package name, version và upstream trust |
| Private registry | Lưu package nội bộ hoặc package hạn chế | Authentication, namespace, access scope và metadata |
| Proxy registry | Chuyển tiếp request tới upstream registry | Upstream allowlist, cache integrity và policy |
| Group/virtual registry | Hợp nhất nhiều repository thành một endpoint | Thứ tự ưu tiên, routing và namespace collision |
| Hosted repository | Lưu package do tổ chức tự publish | Publish permission, version immutability và retention |
| Remote/cache repository | Cache package từ nguồn bên ngoài | Cache poisoning, freshness và nguồn gốc |
| OS package repository | Cung cấp package hệ điều hành | Repository signing, mirror và patch lifecycle |
| Artifact repository | Quản lý nhiều loại artifact, package và build output | Segmentation giữa package, container image và binary |

Một registry product có thể cung cấp nhiều loại repository trong cùng nền tảng. Cần ghi rõ repository nào hosted, proxy hay group; package manager đang trỏ tới endpoint nào; và request được route theo quy tắc nào. Không giả định endpoint tên internal chỉ trả package nội bộ.

## 3. Inventory và ownership

Mỗi registry, repository và namespace cần có owner, mục đích và phạm vi sử dụng rõ ràng.

| Trường | Nội dung cần ghi |
|---|---|
| Registry ID | Định danh dịch vụ registry |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo hoặc định dạng khác |
| Repository | Hosted, proxy, group, remote hoặc virtual |
| Endpoint | Hostname, path và môi trường |
| Namespace/scope | Phạm vi tên package và organization |
| Owner | Nhóm platform hoặc nhóm quản lý package |
| Publisher | User, team, service account hoặc pipeline được phép publish |
| Consumer | Dự án, runner, developer và workload được phép pull |
| Upstream | Public registry hoặc nguồn package được tin cậy |
| Authentication | OIDC, token, API key, certificate hoặc workload identity |
| Permissions | Read, publish, delete, unpublish, manage và administer |
| Integrity controls | Lockfile, checksum, signature và provenance |
| Retention | Chính sách giữ version và metadata |
| Evidence | Audit log, approval, scan và review date |

Inventory phải bao gồm cả registry cấu hình trong package manager, build container, CI template, developer workstation và công cụ phát hành. Tích hợp registry tự phát hoặc cấu hình được thêm riêng trong một repository có thể bị bỏ sót nếu chỉ dựa trên danh sách nền tảng chính thức.

## 4. Threat model và trust boundary

Các actor và thành phần liên quan gồm developer, package maintainer, registry administrator, CI runner, package manager, proxy/cache, upstream registry và hệ thống phát hành. Một package có thể đi qua nhiều tổ chức trước khi được cài vào sản phẩm.

Các kịch bản cần đánh giá:

- Attacker chiếm tài khoản publisher và phát hành package độc hại.
- Package name gần giống package phổ biến được tạo để đánh lừa developer.
- Dependency confusion khiến package manager tải package public trùng tên package nội bộ.
- Registry proxy cache package độc hại hoặc phiên bản không đúng nguồn.
- CI runner bị xâm nhập và đánh cắp publish token.
- Package install script thực thi lệnh trong môi trường build có secret.
- Tag/version hoặc metadata bị thay đổi sau khi review.
- Lockfile không được commit hoặc bị cập nhật ngoài quy trình.
- Package private bị lộ metadata, tên hoặc source code.
- Credential có quyền publish/delete trên quá nhiều namespace.
- Package bị thu hồi nhưng vẫn tồn tại trong cache hoặc build artifact.
- Upstream package bị compromise sau khi sản phẩm đã phát hành.

Với mỗi kịch bản, xác định entry point, principal, package/version, nguồn tải, hành động được phép, tác động tới build/runtime và khả năng phát hiện. Đặc biệt xem xét trường hợp package registry và CI cùng dùng một trust domain hoặc một credential.

## 5. Namespace, scope và dependency confusion

Dependency confusion xảy ra khi hệ thống phân giải package chọn package từ nguồn không dự kiến, ví dụ package public có cùng tên hoặc version cao hơn package private. Kết quả có thể là cài mã do attacker kiểm soát trong build.

Các biện pháp:

- Dùng namespace hoặc scope riêng cho package nội bộ khi ecosystem hỗ trợ.
- Cấu hình package source rõ ràng theo namespace hoặc project.
- Không dựa vào thứ tự registry mơ hồ để phân giải package private.
- Dành tên package nội bộ trong public registry nếu cần giảm nguy cơ chiếm tên.
- Dùng allowlist registry và upstream.
- Pin version và commit lockfile.
- Kiểm tra package origin trong build log hoặc metadata.
- Không cho package private fallback sang public source ngoài ý muốn.
- Test cấu hình package manager trong môi trường CI giống production.

Cần hiểu quy tắc resolution của từng ecosystem. Một số package manager hỗ trợ scope mapping hoặc source mapping; một số dùng thứ tự source, priority hoặc cấu hình riêng. Không thể áp dụng cùng một giả định cho npm, Python, Maven, NuGet, Go hoặc Cargo.

Tên package nội bộ cũng có thể tiết lộ kiến trúc và tên dự án. Cần giới hạn metadata access và tránh publish nhầm package nội bộ ra public registry.

## 6. Authentication và phân quyền

Registry cần xác thực danh tính cho thao tác đọc, publish, xóa package, thay đổi metadata và quản trị repository. Quyền nên tách theo nhiệm vụ.

Các nguyên tắc:

- Developer chỉ publish vào namespace được giao nếu có nhu cầu.
- CI job chỉ publish package của project và release workflow tương ứng.
- Build/test runner chỉ cần quyền pull dependency.
- Consumer production chỉ cần đọc package đã được phê duyệt.
- Package administrator không mặc nhiên cần quyền đọc mọi package nhạy cảm.
- Tách quyền delete/unpublish khỏi quyền publish khi nền tảng hỗ trợ.
- Tách quyền quản lý user, repository, retention và signing key.
- Rà soát quyền kế thừa ở organization, project, group và repository.
- Bật MFA cho tài khoản tương tác có quyền publish hoặc admin.
- Thu hồi quyền của publisher và automation không còn hoạt động.

Không dùng một tài khoản publish chung cho toàn bộ dự án. Danh tính riêng giúp xác định package được phát hành bởi ai và thu hồi credential theo phạm vi nhỏ hơn khi có sự cố.

## 7. Token, API key và workload identity

Credential registry thường được lưu trong package manager config, CI secret, developer workstation hoặc environment của build agent. Token bị lộ có thể cho phép publish package giả mạo hoặc đọc package private.

Cần:

- Ưu tiên OIDC/workload identity và token ngắn hạn nếu registry hỗ trợ.
- Tạo token riêng cho từng pipeline, project và environment.
- Chỉ cấp read hoặc publish theo nhu cầu.
- Lưu token trong secret manager hoặc CI secret store được bảo vệ.
- Không hardcode token trong manifest, Dockerfile, source hoặc script.
- Không commit file cấu hình chứa credential.
- Mask secret trong log và hạn chế người đọc CI output.
- Đặt expiry, rotation và quy trình revoke.
- Tránh token cá nhân dài hạn trong runner dùng chung.
- Kiểm tra credential trong cache, artifact, backup và lịch sử commit.

Nếu package manager dùng file config như .npmrc, pip.conf, NuGet.Config hoặc Maven settings, cần kiểm soát quyền truy cập file và tránh đưa bản chứa secret vào repository. Dùng biến môi trường hoặc secret injection theo cách được công cụ hỗ trợ; xác minh chúng không bị in ra trong debug log.

## 8. Quyền publish và quy trình release

Publish package là hành động đưa mã có thể được nhiều dự án thực thi vào chuỗi cung ứng. Quyền này cần được quản lý như quyền phát hành phần mềm.

Quy trình tham khảo:

1. Source được review và merge vào branch được bảo vệ.
2. CI chạy test, lint, security scan và build trong runner được quản lý.
3. Pipeline xác định version và package metadata.
4. Package được tạo từ commit đã xác định.
5. Kiểm tra nội dung package, file được đóng gói và dependency.
6. Tạo checksum, SBOM và provenance nếu có.
7. Package được ký hoặc attestation theo policy.
8. Release approval xác nhận package và version.
9. Pipeline publish bằng identity ngắn hạn, có scope hẹp.
10. Registry audit ghi lại principal, version và thời điểm publish.

Không cho pull request từ fork hoặc source không tin cậy sử dụng secret publish. Tách job test với job release; chỉ job được bảo vệ mới nhận credential ghi. Với package quan trọng, yêu cầu approval độc lập trước khi publish hoặc promote.

## 9. Version immutability và quản lý metadata

Package version thường được coi là định danh release. Nếu cùng một version có thể bị thay nội dung, các dự án cài cùng version có thể nhận mã khác nhau theo thời điểm.

Cần:

- Bật immutable version hoặc prohibit redeploy nếu registry hỗ trợ.
- Không ghi đè package đã phát hành.
- Nếu cần sửa, phát hành version mới theo quy tắc ecosystem.
- Ghi checksum hoặc digest cho artifact.
- Lưu metadata release và commit source tương ứng.
- Hạn chế quyền unpublish/yank và yêu cầu approval.
- Audit thay đổi tag, version, metadata và retention.
- Bảo vệ package metadata khỏi bị sửa để thay đổi dependency hoặc download URL.
- Kiểm tra behavior khi package bị yank, delete hoặc deprecate.

Không phải ecosystem nào cũng có cùng semantics về version, yank, unpublish hoặc immutable artifact. Cần xác minh tính năng của registry và package manager cụ thể. Việc xóa version có thể phá build reproducibility và không xóa được các bản sao đã cache hoặc tải xuống.

## 10. Lockfile, checksum và reproducible installation

Lockfile ghi lại dependency resolution cụ thể, thường bao gồm version, source và integrity metadata. Nó giúp build lặp lại và giảm nguy cơ package manager tự chọn phiên bản khác ngoài review.

Nguyên tắc:

- Commit lockfile phù hợp với package manager và ứng dụng.
- Review mọi thay đổi dependency và lockfile.
- Dùng chế độ cài đặt frozen/locked trong CI.
- Kiểm tra checksum hoặc integrity field khi cài package.
- Không xóa lockfile để xử lý xung đột mà không review kết quả resolution mới.
- Pin dependency trực tiếp và kiểm soát dependency bắc cầu theo policy.
- Tránh version range quá rộng cho dependency quan trọng nếu không có update process.
- Ghi lại registry/source của package trong lockfile hoặc build evidence khi ecosystem hỗ trợ.
- Kiểm tra package manager version và cấu hình install giữa local và CI.

Lockfile không bảo đảm package an toàn. Nếu lockfile được tạo từ package độc hại hoặc checksum được lấy từ metadata đã bị compromise, build vẫn có thể tái lập một dependency không đáng tin cậy. Kết hợp lockfile với source verification, provenance, scanning và review.

## 11. Package signature, provenance và attestations

Package signature hoặc provenance cung cấp bằng chứng về nguồn gốc, builder và tính toàn vẹn artifact. Cách hỗ trợ khác nhau giữa ecosystem và registry.

Cần xác định:

- Artifact nào được ký: package archive, manifest hay digest.
- Identity nào được phép ký.
- Trust root, certificate issuer và key management.
- Signature có gắn đúng package name, version và digest không.
- Provenance xác định source repository, commit và build workflow nào.
- Attestation có được tạo trong runner đáng tin cậy không.
- Consumer kiểm tra chữ ký trước khi sử dụng bằng cách nào.
- Quy trình rotation, revocation và xử lý key compromise.
- Signature và provenance có được lưu cùng package khi mirror không.

Không chỉ kiểm tra rằng package “có chữ ký”. Cần xác minh signer identity, issuer, subject, digest và policy. Chữ ký hợp lệ chứng minh artifact được ký bởi một identity được chấp nhận và nội dung tương ứng chưa thay đổi sau khi ký; nó không chứng minh source không có lỗ hổng hoặc builder không bị compromise.

## 12. Package scanning và SBOM

Package scanning giúp phát hiện vulnerability, malware, secret, license issue và metadata bất thường. SBOM liệt kê thành phần để truy xuất package đang được sử dụng trong sản phẩm.

Có thể kiểm tra:

- CVE trong dependency trực tiếp và bắc cầu.
- Package bị đánh dấu malicious hoặc bị compromise.
- Package có maintainer hoặc release bất thường.
- Secret, private key hoặc file cấu hình nhạy cảm trong archive.
- License không phù hợp với policy.
- Package không còn được duy trì hoặc version đã hết hỗ trợ.
- Dependency trùng lặp hoặc không được sử dụng.
- Script cài đặt và executable được đóng gói.
- Metadata, entry point hoặc file path bất thường.

Scanning có thể có false positive/negative và không thay thế review source. Một package không có CVE vẫn có thể chứa logic độc hại. Cần kết hợp scanner với provenance, maintainer/source trust, code review, behavioral analysis và kiểm soát quyền của build sandbox.

Tạo SBOM cho release, liên kết với package digest và build record. Khi có CVE hoặc advisory mới, truy vấn SBOM để xác định package và sản phẩm bị ảnh hưởng.

## 13. Install script và code thực thi khi cài dependency

Một số ecosystem cho phép package chạy script khi cài đặt, build hoặc import. Script có thể thực thi trong môi trường developer hoặc CI với quyền của process cài đặt.

Cần:

- Xem xét lifecycle script và hook của package.
- Tắt hoặc hạn chế install script nếu dự án không cần.
- Chạy dependency installation trong sandbox không có quyền quản trị.
- Không cấp production secret cho job chỉ cài dependency hoặc chạy test không tin cậy.
- Giới hạn network egress của build runner.
- Review package mới có native binary hoặc script bất thường.
- Pin package manager và cấu hình execution behavior.
- Kiểm tra postinstall/preinstall/build hook và dependency bắc cầu.
- Theo dõi hành vi process và file thay đổi trong build khi phù hợp.

Không giả định package chỉ là dữ liệu tĩnh. Một package có thể thực thi mã trong lúc cài đặt trước khi ứng dụng được build. Cần bảo vệ runner và secret ngay cả khi pipeline không deploy production.

## 14. Proxy, mirror và cache registry

Proxy/cache giúp tăng tốc, giảm phụ thuộc trực tiếp vào Internet và chuẩn hóa nguồn dependency. Tuy nhiên, chúng tạo thêm điểm tin cậy và có thể lưu package lỗi thời hoặc độc hại.

Cần:

- Allowlist upstream registry và hostname.
- Xác minh TLS tới upstream.
- Tách cache public và package private.
- Áp dụng policy package name, namespace và version.
- Kiểm tra integrity metadata khi cache và phân phối.
- Có quy trình purge/quarantine package bị compromise.
- Theo dõi upstream, cache hit/miss và thay đổi metadata.
- Hạn chế quyền quản trị proxy và cấu hình routing.
- Định nghĩa freshness và thời hạn cache.
- Bảo vệ cache volume và backup.

Không coi proxy nội bộ là nguồn package đáng tin chỉ vì nó nằm trong mạng riêng. Nếu proxy chuyển tiếp bất kỳ package public nào, rủi ro từ upstream vẫn tồn tại. Cần có policy nguồn và khả năng truy vết package về registry gốc.

## 15. CI/CD isolation và build environment

CI runner thường có quyền đọc source, tải dependency, truy cập artifact và đôi khi publish package. Nếu runner cài package độc hại trong khi giữ secret, script cài đặt có thể đánh cắp credential hoặc thay đổi build output.

Các biện pháp:

- Tách runner cho untrusted pull request và protected release.
- Không cấp publish token cho job test thông thường.
- Dùng ephemeral runner hoặc workspace sạch khi phù hợp.
- Giới hạn network egress tới registry và dependency endpoint cần thiết.
- Tách cache giữa project hoặc trust level.
- Bảo vệ build artifact và cache khỏi ghi đè từ job không tin cậy.
- Pin action, plugin, toolchain và package manager.
- Cấp secret ngay trước bước cần sử dụng và thu hồi sau job.
- Giới hạn quyền filesystem, process và container của runner.
- Ghi provenance từ builder identity và workflow được phê duyệt.

Cache dùng chung có thể làm package hoặc artifact do job ít tin cậy tạo ra được dùng trong release job. Cần phân tách cache theo project, branch/trust level và bảo vệ quyền ghi. Kiểm tra cache key, restore prefix và fallback behavior.

## 16. Dependency update và bot tự động

Dependency bot giúp phát hiện và đề xuất cập nhật package, nhưng PR tự động vẫn cần review và kiểm tra.

Cần:

- Chỉ nhận advisory/update từ nguồn được xác minh.
- Pin bot identity và giới hạn quyền tạo branch/PR.
- Không cho bot tự merge thay đổi có ảnh hưởng lớn nếu chưa qua policy.
- Chạy test, scan và license review cho dependency update.
- Review lockfile diff và package origin.
- Phân biệt patch/minor/major update theo risk policy.
- Giới hạn update vào package allowlist hoặc nhóm được giao.
- Theo dõi dependency bị abandoned hoặc maintainer thay đổi.
- Có rollback khi update gây lỗi hoặc tạo vulnerability.

Một update version mới không mặc nhiên an toàn hơn. Cần kiểm tra package owner, release provenance, advisory và thay đổi nội dung. Bot cũng là một identity trong chuỗi cung ứng và phải được bảo vệ như automation khác.

## 17. Package namespace và quyền sở hữu tên

Tên package là một tài sản trong hệ sinh thái. Attacker có thể lợi dụng typo, tên gần giống, tên bị bỏ trống hoặc namespace không được bảo vệ để phát hành package giả mạo.

Cần:

- Dùng organization/scope chính thức cho package nội bộ.
- Bảo vệ quyền sở hữu namespace.
- Đặt tên nhất quán và có quy trình cấp tên.
- Kiểm tra package name trước khi thêm dependency mới.
- Hạn chế publisher trong namespace quan trọng.
- Theo dõi package typosquatting hoặc package tương tự.
- Không để tên package nội bộ bị public publish ngoài ý muốn.
- Có quy trình transfer/retire package và domain ownership.
- Theo dõi thay đổi maintainer và quyền publish.

Package manager có thể resolve tên theo nhiều nguồn. Vì vậy, namespace protection phải đi cùng registry mapping, source priority và kiểm tra origin trong build.

## 18. Package metadata và archive safety

Package archive có thể chứa file ngoài dự kiến, path traversal, symlink, executable hoặc metadata khiến package manager xử lý khác với review.

Cần kiểm tra:

- File list và kích thước archive.
- Path traversal và đường dẫn tuyệt đối.
- Symlink trỏ ra ngoài thư mục cài đặt.
- File thực thi và binary không được khai báo.
- Package manifest, dependency declaration và entry point.
- Script lifecycle và plugin metadata.
- Compression ratio và archive bomb.
- Case sensitivity và Unicode normalization trong file path.
- File chứa secret hoặc dữ liệu nội bộ.
- Package content có khớp source/release artifact đã duyệt không.

Registry nên có giới hạn kích thước và kiểm tra định dạng theo khả năng nền tảng. Consumer cần xử lý archive an toàn và tránh giải nén với quyền cao hoặc vào thư mục dùng chung. Không chỉ dựa vào tên file hoặc MIME type do publisher khai báo.

## 19. Retention, deletion, yank và package lifecycle

Package có thể được giữ lâu để hỗ trợ build reproducibility, rollback và audit. Tuy nhiên, package độc hại hoặc vulnerable cần được quarantine hoặc ngăn sử dụng mới.

Cần xác định:

- Version nào được giữ và trong bao lâu.
- Ai có quyền yank, deprecate, unpublish hoặc delete.
- Version đã phát hành có immutable không.
- Cache và mirror xử lý version bị thu hồi ra sao.
- Build artifact và lockfile cũ có còn tham chiếu package không.
- SBOM, signature và provenance được giữ cùng thời gian không.
- Backup có giữ package đã xóa hoặc bị quarantine không.
- Legal hold hoặc preservation khi có incident.
- Quy trình thay thế package trong dự án đang dùng.

Xóa package khỏi registry không đồng nghĩa package đã biến mất khỏi cache, developer machine, artifact store hoặc production build. Cần tìm digest/version trong inventory và pipeline, chặn cài đặt mới, rebuild sản phẩm bị ảnh hưởng và giữ bằng chứng cần thiết.

## 20. Package publishing từ source và reproducible build

Để tăng khả năng truy xuất, package nên được tạo từ source commit đã xác định và build process có thể kiểm tra. Reproducible build có thể giúp so sánh artifact được tạo ở các môi trường hoặc thời điểm khác nhau.

Cần:

- Gắn package version với commit/tag source.
- Dùng build environment được quản lý và toolchain đã pin.
- Lưu build log, dependency lock và artifact digest.
- Tạo provenance và SBOM trong pipeline.
- Kiểm tra file được đóng gói so với danh sách cho phép.
- Tránh publish từ workstation cá nhân cho release quan trọng.
- Dùng protected workflow và approval.
- Giữ artifact build đã duyệt để promote thay vì build lại tùy tiện.
- Kiểm tra package được tạo từ source/tag dự kiến.
- Ghi nhận exception khi build không tái lập được.

Reproducible build không phải lúc nào cũng khả thi với mọi ecosystem hoặc dependency. Nếu không thể tái lập, cần ghi rõ yếu tố không xác định và bổ sung bằng chứng từ builder, source, signature và artifact inspection.

## 21. Developer workstation và package manager configuration

Developer workstation là một nơi package có thể được cài và thực thi trước khi CI kiểm tra. Cấu hình registry sai hoặc credential bị lưu trong profile có thể làm lộ package private.

Cần:

- Cung cấp package manager config chuẩn và được version control theo cách không chứa secret.
- Dùng SSO hoặc credential helper khi hỗ trợ.
- Tách registry mapping theo project và namespace.
- Không dùng global config rộng hơn nhu cầu.
- Không cho developer workstation giữ publish token production lâu dài.
- Cập nhật package manager và kiểm tra TLS.
- Bảo vệ local cache và credential store.
- Kiểm tra dependency trước khi chạy install script.
- Hướng dẫn xử lý package giả mạo và yêu cầu báo cáo.
- Không cài package từ URL/git source tùy ý trong dự án nhạy cảm nếu chưa review.

Tài liệu onboarding cần nêu registry chính thức, cách xác minh package, quy trình request namespace và cách báo cáo package đáng ngờ. Cấu hình local nên khớp với CI để tránh resolution khác nhau.

## 22. Logging, audit và phát hiện bất thường

Registry cần ghi nhận thao tác đọc, publish, xóa và thay đổi policy.

Các sự kiện nên audit:

- Authentication success/failure và token issuance.
- Package publish, version creation và metadata update.
- Yank, unpublish, delete hoặc retention change.
- Thay đổi publisher, maintainer, team và namespace.
- Thay đổi upstream, proxy route và cache policy.
- Thay đổi permission, public access và repository config.
- Package download hoặc access vào repository private.
- Signing, provenance và attestation event.
- Quarantine, restore và package promotion.
- Thay đổi webhook hoặc integration.

Cảnh báo ưu tiên:

- Publish package từ identity hoặc pipeline không thường lệ.
- Publish version mới ngoài release window.
- Thay đổi maintainer hoặc ownership bất ngờ.
- Package private xuất hiện trên public registry.
- Credential đọc package private từ nguồn không thường lệ.
- Package metadata hoặc download URL bị thay đổi.
- Nhiều package bị unpublish hoặc xóa hàng loạt.
- Proxy lấy package từ upstream không được duyệt.
- Package có tên gần giống dependency quan trọng.
- Build đột ngột cài package mới hoặc thay đổi registry source.

Log nên có principal, package name, version, digest, repository, source IP/workload, action, result và timestamp. Không ghi token hoặc credential. Gửi audit tới hệ thống độc lập và giữ retention phù hợp để điều tra khi registry admin bị compromise.

## 23. Kiểm thử bảo mật package registry

Kiểm thử cần xác minh cả quyền, package resolution và build behavior. Chỉ thực hiện trên repository, namespace và môi trường được phê duyệt.

Các nhóm kiểm tra:

1. **Authentication:** credential sai, hết hạn hoặc đã revoke không thể truy cập.
2. **Authorization:** publisher chỉ ghi vào namespace được giao; consumer chỉ đọc repository cần thiết.
3. **Public exposure:** package private và metadata nhạy cảm không thể truy cập anonymous.
4. **Namespace resolution:** package private không fallback sang public registry ngoài ý muốn.
5. **Dependency confusion:** kiểm tra cấu hình source mapping và package origin.
6. **Version immutability:** package đã phát hành không thể bị ghi đè ngoài policy.
7. **Integrity:** checksum/digest và signature được xác minh.
8. **Provenance:** source commit và builder identity được kiểm tra.
9. **Lockfile:** CI frozen install dùng đúng dependency đã review.
10. **Install script:** package script chạy trong sandbox không có secret không cần thiết.
11. **Proxy/cache:** upstream allowlist, cache và quarantine hoạt động đúng.
12. **Archive safety:** path, symlink, file size và nội dung archive được kiểm tra.
13. **Secret scanning:** token và private key không xuất hiện trong package.
14. **CI isolation:** job không tin cậy không thể publish hoặc sửa cache release.
15. **Retention/revocation:** package bị quarantine không được cài mới qua registry/cache theo policy.
16. **Audit:** publish, download, permission và metadata change được ghi nhận.

Lưu lại package/version/digest, identity, registry source, policy version và kết quả. Dùng package test không chứa dữ liệu thật; không thử publish package giả mạo lên public registry hoặc ảnh hưởng consumer ngoài phạm vi.

## 24. Incident response khi package hoặc registry bị compromise

Khi phát hiện package độc hại, credential publisher bị lộ hoặc registry bị thay đổi trái phép, cần xác định package và sản phẩm chịu ảnh hưởng.

Quy trình tham khảo:

1. Xác định registry, repository, package name, version, digest và thời điểm.
2. Bảo toàn package archive, metadata, signature, provenance, SBOM và audit log.
3. Quarantine hoặc chặn version bị nghi ngờ theo khả năng registry.
4. Thu hồi publisher token, API key, session và signing credential liên quan.
5. Kiểm tra thay đổi maintainer, ACL, namespace, upstream và proxy.
6. Tìm package/version trong lockfile, CI log, build artifact, SBOM và runtime image.
7. Xác định runner hoặc workstation đã cài package và secret có thể bị truy cập.
8. Rebuild sản phẩm từ dependency đã xác minh và builder sạch.
9. Phát hành package/version thay thế; cập nhật lockfile và deployment.
10. Kiểm tra cache, mirror và repository replica để tránh cài lại version bị thu hồi.
11. Đối soát source, digest và provenance của các release liên quan.
12. Cập nhật policy, alert, access review và quy trình publish.

Không chỉ xóa package khỏi registry rồi coi sự cố đã kết thúc. Package có thể đã được cache hoặc đóng gói vào sản phẩm. Cần đánh giá hành vi install script, credential exposure, build artifact và workload đã triển khai.

## 25. Chỉ số quản lý package registry

Có thể theo dõi:

- **Tỷ lệ registry/repository có owner:** đo mức độ quản lý tài sản.
- **Tỷ lệ private package dùng namespace được bảo vệ:** giảm dependency confusion.
- **Tỷ lệ publisher dùng identity riêng và token ngắn hạn:** giảm credential dùng chung.
- **Số publisher có quyền rộng hoặc quyền delete:** theo dõi đặc quyền.
- **Tỷ lệ release có lockfile, digest/checksum và provenance:** đo khả năng truy xuất.
- **Tỷ lệ package có SBOM và scan:** đo coverage thành phần.
- **Số package có vulnerability nghiêm trọng hoặc advisory mới:** theo dõi rủi ro dependency.
- **Tỷ lệ package install trong CI dùng frozen lockfile:** giảm resolution drift.
- **Tỷ lệ CI job không tin cậy bị tách khỏi publish secret:** đo isolation.
- **Số package/version bị quarantine hoặc yank:** theo dõi xử lý rủi ro.
- **Tỷ lệ proxy/cache có upstream allowlist và audit:** kiểm soát nguồn.
- **Thời gian thu hồi publisher credential và thay package bị compromise:** đo khả năng phản ứng.

Không nên đánh giá an toàn chỉ bằng số CVE hoặc tỷ lệ package được scan. Cần kết hợp nguồn gốc, quyền publish, hành vi cài đặt, dependency resolution, build isolation và khả năng thay thế package đã bị compromise.

## 26. Sai lầm thường gặp

- **Chỉ tin registry nội bộ:** proxy vẫn có thể chuyển package từ upstream không tin cậy.
- **Không bảo vệ namespace:** package public trùng tên có thể được resolve thay package private.
- **Dùng token publish chung:** khó truy vết và thu hồi theo dự án.
- **Cấp quyền admin cho CI:** runner bị xâm nhập có thể thay đổi repository và package.
- **Không commit lockfile:** build có thể cài dependency khác nhau theo thời điểm.
- **Cho ghi đè version:** cùng version có thể chứa nội dung khác nhau.
- **Bỏ qua install script:** dependency có thể thực thi mã trong lúc cài.
- **Chỉ scan CVE:** bỏ sót malware, source compromise và hành vi độc hại.
- **Tin checksum mà không xác minh nguồn:** metadata checksum cũng có thể bị thay đổi.
- **Không kiểm tra package origin:** build có thể lấy nhầm registry hoặc namespace.
- **Dùng cache chung giữa trust level:** package do job không tin cậy ghi có thể đi vào release.
- **Xóa package mà không xử lý cache:** consumer vẫn có thể cài phiên bản bị thu hồi.
- **Publish từ máy cá nhân:** thiếu provenance và khó tái lập.
- **Không audit maintainer/ACL change:** attacker có thể chiếm ownership mà không bị phát hiện.
- **Bỏ qua package metadata và archive:** file hoặc script ngoài dự kiến có thể được cài.
- **Coi signature là bảo đảm an toàn:** signer hoặc builder có thể bị compromise.

## 27. Checklist thực hành

Khi thiết kế hoặc rà soát package registry, hãy kiểm tra:

- [ ] Registry, repository, proxy, namespace và endpoint đã được kiểm kê chưa?
- [ ] Mỗi package namespace có owner và quy trình cấp tên không?
- [ ] Public/private scope và anonymous access được cấu hình rõ ràng không?
- [ ] Package private có source mapping để tránh dependency confusion không?
- [ ] Publisher, consumer, admin và CI identity được tách theo least privilege không?
- [ ] Token/API key có scope, expiry, secret storage và rotation không?
- [ ] CI job không tin cậy không thể truy cập publish secret hoặc cache release không?
- [ ] Package version có immutable policy và digest/checksum không?
- [ ] Lockfile được commit, review và dùng chế độ frozen/locked trong CI không?
- [ ] Package source/origin được xác minh trong build không?
- [ ] Signature, provenance và SBOM được tạo và xác minh theo policy không?
- [ ] Dependency scan bao gồm vulnerability, malware, secret và license không?
- [ ] Install script được review và chạy trong môi trường có giới hạn không?
- [ ] Proxy/cache chỉ lấy từ upstream được duyệt và có quarantine/purge không?
- [ ] Package archive được kiểm tra path, symlink, kích thước và nội dung không?
- [ ] Publish được thực hiện từ protected workflow với approval phù hợp không?
- [ ] Retention, yank, unpublish và delete có owner, audit và quy trình không?
- [ ] Developer workstation và package manager config dùng endpoint chuẩn không?
- [ ] Audit ghi publish, download, metadata, permission và upstream change không?
- [ ] Có cảnh báo package name bất thường, maintainer change và publish ngoài lịch không?
- [ ] Có quy trình incident để quarantine, revoke credential, tìm dependency và rebuild không?
- [ ] Inventory liên kết package/version/digest với source, pipeline, release và sản phẩm sử dụng không?

Package registry là một mắt xích có ảnh hưởng rộng trong chuỗi cung ứng phần mềm vì package có thể được tải và thực thi trong nhiều dự án, pipeline và môi trường. Khi nguồn package được kiểm soát, namespace được bảo vệ, quyền publish/pull được giới hạn, version và lockfile được cố định, provenance và integrity được xác minh, install script chạy trong môi trường cô lập và audit bao phủ toàn bộ lifecycle, tổ chức có thể giảm nguy cơ dependency confusion, package giả mạo và mã độc đi vào quá trình build hoặc production.
