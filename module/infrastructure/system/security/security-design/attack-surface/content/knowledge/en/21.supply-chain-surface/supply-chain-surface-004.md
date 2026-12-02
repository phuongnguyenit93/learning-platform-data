# Build tool

Build tool là công cụ hoặc hệ thống tự động biến mã nguồn, dependency, cấu hình và tài nguyên thành artifact có thể chạy hoặc phân phối. Ví dụ gồm compiler, linker, package manager, build system, task runner, bundler, container builder và các công cụ như Maven, Gradle, npm, pnpm, Yarn, Bazel, Make, CMake, MSBuild, webpack, Vite, Docker BuildKit. Một build thường thực thi nhiều đoạn mã: plugin, lifecycle hook, compiler extension, generator, script trong repository và dependency được tải từ registry.

Trong quản lý supply-chain attack surface, build tool là một ranh giới thực thi có quyền cao. Nó đọc source code, truy cập dependency, sử dụng credential của CI, kết nối registry, ký artifact và đôi khi có quyền publish hoặc deploy. Nếu tool, plugin, wrapper, dependency hoặc build configuration bị thay đổi, kẻ tấn công có thể chèn mã vào artifact, đánh cắp secret trong runner, làm sai provenance hoặc phát tán bản build độc hại qua một quy trình tưởng như hợp lệ.

Mục tiêu là kiểm kê build toolchain và các thành phần mở rộng; xác minh nguồn và phiên bản; cô lập build; giới hạn identity, secret và network; bảo vệ dependency resolution, cache và artifact; tạo bằng chứng build có thể kiểm chứng; và giám sát mọi thay đổi. Inventory cần liên kết tool/version, wrapper, plugin, compiler, registry, runner image, repository, build identity, secret scope, cache, artifact và owner.

## 1. Build tool là gì?

Build tool điều phối các bước cần thiết để biến source thành một sản phẩm. Tùy hệ sinh thái, một build có thể gồm dependency resolution, code generation, compilation, transpilation, bundling, testing, packaging, image construction, signing và publishing.

Các nhóm thường gặp:

- **Compiler và toolchain:** compiler, linker, assembler, JDK, .NET SDK, Rust toolchain, Go toolchain và các bộ SDK nền tảng.
- **Build system:** Maven, Gradle, Bazel, Make, CMake, MSBuild và hệ thống mô tả dependency/task.
- **Package manager:** npm, pnpm, Yarn, pip, Poetry, uv, NuGet, Cargo, Composer và công cụ giải quyết dependency.
- **Bundler/task runner:** webpack, Vite, Rollup, esbuild, Gulp và công cụ đóng gói frontend.
- **Container builder:** Docker BuildKit, Buildah, Kaniko và công cụ tạo image.
- **Code generator:** protobuf compiler, OpenAPI generator, ORM generator và công cụ sinh mã.
- **Build extension:** plugin, compiler plugin, Gradle/Maven extension, npm lifecycle script và custom task.

Build tool có thể chạy trên laptop developer, self-hosted runner, hosted CI runner, container, VM hoặc build farm. Cần xác định cả binary được chạy lẫn môi trường và cấu hình khiến binary đó thực thi.

## 2. Build tool nằm ở đâu trong supply-chain attack surface?

Build tool nối source repository với dependency registry, CI identity, artifact store và release process:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Build executable | Compiler, package manager, task runner | Binary giả mạo, version lỗi thời |
| Wrapper/bootstrap | Tải hoặc chọn phiên bản tool | Download tampering, URL bị đổi |
| Build definition | Makefile, pom.xml, build.gradle, package scripts | Build logic độc hại |
| Plugin/extension | Mở rộng lifecycle hoặc compiler | Arbitrary code execution |
| Dependency resolver | Tải package và transitive dependency | Dependency confusion, malicious package |
| Registry/mirror | Phân phối package và toolchain | Registry compromise, namespace takeover |
| Build runner | Thực thi job | Runner persistence, cross-job leakage |
| Cache | Tái sử dụng dependency hoặc output | Cache poisoning, cross-tenant contamination |
| Credential provider | Cấp token, key và certificate | Secret theft, overprivilege |
| Artifact publisher | Upload package/image/binary | Unauthorized publish |
| Signing service | Ký artifact và provenance | Key misuse, false attestation |
| Build log | Ghi lệnh, output và metadata | Secret leakage, source disclosure |

Một dependency được tải trong lúc build có thể chạy script trước khi ứng dụng khởi động. Một plugin build có thể thực thi với quyền của runner. Vì vậy, build phase cần được xem như môi trường chạy code không hoàn toàn đáng tin.

## 3. Build lifecycle và các điểm thực thi mã

Build definition thường mô tả task graph hoặc lifecycle. Mỗi task có thể đọc file, chạy process, gọi network, ghi output hoặc thay đổi trạng thái. Rủi ro tăng khi build tự động thực thi code lấy từ pull request hoặc dependency chưa được xác minh.

Rà soát:

- Bước nào tải toolchain hoặc dependency?
- Bước nào thực thi script từ repository?
- Plugin nào chạy trước, trong hoặc sau compilation?
- Package manager có lifecycle hook như install, prepare, postinstall không?
- Code generator có chạy binary ngoài không?
- Test có khởi chạy service hoặc truy cập credential không?
- Task nào có thể publish artifact hoặc thay đổi release?
- Build có thể gọi lệnh shell hoặc truy cập filesystem tùy ý không?

Vẽ task graph và gắn identity/network scope cho từng giai đoạn khi hệ thống hỗ trợ. Không giả định bước có tên “compile” chỉ thực hiện biên dịch; plugin và build script có thể thực hiện hành động tùy ý.

## 4. Build definition và build script

Build definition là mã có khả năng điều khiển quy trình build. Ví dụ gồm Makefile, build.gradle, settings.gradle, pom.xml, package.json scripts, CMakeLists.txt, Dockerfile, Bazel BUILD/WORKSPACE và YAML pipeline.

Kiểm soát:

- Đặt build definition trong version control và review như source code.
- Bảo vệ branch, CODEOWNERS hoặc cơ chế phê duyệt cho file build nhạy cảm.
- Review thay đổi wrapper, plugin, registry URL, publish target và signing step.
- Không chạy shell command được ghép từ input không tin cậy.
- Hạn chế dynamic download, eval, script interpreter và task tự sinh.
- Tách build/test khỏi publish/sign/deploy.
- Ghi nhận command, tool version và source commit của mỗi build.
- Kiểm tra thay đổi build file cùng với thay đổi dependency.

Một pull request chỉ sửa file cấu hình có thể thay đổi code nào được chạy và credential nào được sử dụng. Cần áp dụng cùng mức kiểm soát như thay đổi source có tác động bảo mật.

## 5. Toolchain integrity và version pinning

Build output phụ thuộc vào compiler, linker, SDK, runtime và hệ điều hành. Nếu toolchain thay đổi âm thầm, cùng một source có thể tạo artifact khác hoặc build bị chèn mã.

Nguyên tắc:

- Pin phiên bản toolchain và build tool trong project hoặc build image.
- Dùng checksum hoặc chữ ký để xác minh binary tải về.
- Ưu tiên nguồn phân phối chính thức hoặc mirror nội bộ được quản lý.
- Dùng immutable version/digest thay cho tag trôi nổi như latest.
- Ghi nhận version thực tế được sử dụng trong build metadata.
- Theo dõi vòng đời hỗ trợ, security advisory và bản vá.
- Hạn chế cài tool global không được kiểm soát trên runner.
- Rebuild runner image từ nguồn đã xác minh thay vì sửa thủ công lâu dài.

Pin version giúp tính nhất quán nhưng không chứng minh version đó an toàn. Cần cập nhật có kiểm soát khi có lỗ hổng và lưu lại lý do cho ngoại lệ.

## 6. Wrapper và bootstrap mechanism

Một số hệ sinh thái dùng wrapper để chọn phiên bản build tool và tải binary nếu máy chưa có. Wrapper giúp chuẩn hóa môi trường nhưng cũng là điểm bootstrap có quyền thực thi.

Rà soát:

- Wrapper script hoặc executable có nằm trong repository không?
- Wrapper version và distribution URL có được pin không?
- Checksum/signature của distribution có được xác minh không?
- Có thể thay URL bằng mirror ngoài tổ chức không?
- Wrapper có tải file qua HTTP hoặc bỏ qua TLS verification không?
- Ai có thể sửa wrapper properties hoặc bootstrap config?
- Wrapper có tự nâng cấp hoặc tải phiên bản không cố định không?

Với Gradle Wrapper, Maven Wrapper hoặc công cụ tương tự, quản lý cả wrapper binary/script và file cấu hình distribution. Không chỉ pin version trong file cấu hình rồi bỏ qua integrity của wrapper thực thi trước nó.

## 7. Plugin, extension và build-time code execution

Plugin thường có quyền tương đương tiến trình build: đọc source, environment, filesystem, network và credential có sẵn cho runner. Một plugin độc hại hoặc bị chiếm quyền có thể đánh cắp secret hoặc thay đổi artifact mà không cần khai thác ứng dụng runtime.

Kiểm soát:

- Duy trì allowlist plugin và extension được phê duyệt.
- Pin plugin version và nguồn registry.
- Kiểm tra publisher, maintainer, release history và security advisory.
- Review quyền và hành vi plugin; tránh extension không cần thiết.
- Không tải plugin từ URL tùy ý trong build.
- Chạy thử plugin mới trong môi trường cô lập, không có production secret.
- Ghi inventory plugin theo project và build environment.
- Thu hồi plugin khi không còn owner hoặc không còn được hỗ trợ.

Không xem plugin chính thức là an toàn tuyệt đối. Tài khoản maintainer, pipeline phát hành plugin hoặc dependency của plugin đều có thể bị compromise.

## 8. Dependency resolution và transitive dependency

Build tool thường tải dependency trực tiếp và transitive. Một package được khai báo rõ có thể kéo theo nhiều package khác, mỗi package có maintainer, registry, version và script riêng.

Rà soát:

- Dependency được khai báo trực tiếp ở đâu?
- Transitive dependency có được lock và review không?
- Resolver có dùng lockfile hay chỉ dùng version range?
- Có dependency từ Git URL, archive URL hoặc local path không?
- Registry nào được ưu tiên khi cùng tên package tồn tại ở nhiều nguồn?
- Có dependency không còn owner hoặc đã bị archive không?
- Có package không cần thiết được kéo vào build?
- Có kiểm tra license, CVE, malware và provenance không?

Dùng lockfile và kiểm tra thay đổi lockfile trong code review. Lockfile giúp cố định graph nhưng không chứng minh package đáng tin; cần kết hợp nguồn, integrity hash, vulnerability scanning và policy.

## 9. Registry, mirror và namespace policy

Package registry là nguồn phân phối code và build tool. Registry có thể là public service, private repository hoặc mirror nội bộ. Cấu hình resolver quyết định package được lấy từ đâu.

Biện pháp:

- Ưu tiên registry nội bộ hoặc proxy có policy cho dependency production.
- Dùng namespace/scope riêng cho package nội bộ.
- Cấu hình explicit source theo package group thay vì fallback mơ hồ.
- Chặn package nội bộ bị resolve từ public registry ngoài ý muốn.
- Xác thực TLS và kiểm tra certificate của registry.
- Bảo vệ quyền publish, delete và ownership transfer.
- Hạn chế ai có thể thay registry URL hoặc repository priority.
- Lưu audit download/publish và thay đổi repository config.

Không cấu hình nhiều registry mà không xác định rõ precedence. Một dependency nội bộ có thể bị thay thế nếu resolver chọn package cùng tên từ nguồn không dự kiến.

## 10. Lockfile, integrity hash và reproducibility

Lockfile ghi lại phiên bản và thường cả integrity metadata của dependency graph. Build reproducible giúp xác định thay đổi đến từ source, dependency hay môi trường.

Thực hành:

- Commit lockfile cho ứng dụng và tool hỗ trợ.
- Review diff lockfile khi thêm hoặc cập nhật dependency.
- Dùng integrity hash/signature được resolver hỗ trợ.
- Tránh version range không kiểm soát cho dependency quan trọng.
- Dùng immutable artifact version và digest.
- Chuẩn hóa locale, timezone, environment và build timestamp nếu cần reproducibility.
- Ghi lại toolchain, source commit và dependency graph.
- So sánh artifact digest khi thực hiện independent rebuild phù hợp.

Reproducible build không tự chứng minh source an toàn; nó giúp kiểm tra tính nhất quán và phát hiện thay đổi ngoài dự kiến.

## 11. Package lifecycle scripts và install hooks

Một số package manager có thể thực thi script trong quá trình install, prepare, build hoặc publish. Script có thể chạy trước khi test và trong cùng process context có quyền đọc environment của runner.

Kiểm soát:

- Xác định package nào có lifecycle hook và hook nào thực sự cần.
- Tắt hoặc hạn chế install script theo policy khi hệ sinh thái hỗ trợ.
- Dùng chế độ install an toàn cho pull request không tin cậy.
- Không cấp production secret trong dependency installation.
- Review thay đổi script và package mới.
- Hạn chế network/file access của install process.
- Ghi nhận package script execution trong build log mà không lộ secret.
- Chạy dependency install trong sandbox riêng.

Không giả định lệnh cài package chỉ tải file. Với nhiều hệ sinh thái, package có thể thực thi mã trong quá trình cài đặt hoặc chuẩn bị build.

## 12. Build runner và môi trường thực thi

Runner thực thi build và thường có quyền truy cập source, cache, artifact, registry và credential. Runner dùng chung có thể tạo rủi ro rò rỉ giữa job hoặc giữa repository.

Rà soát:

- Runner là hosted, self-hosted, ephemeral hay persistent?
- Job khác nhau có thể chạy trên cùng host/user không?
- Workspace, process, container và temporary directory có được cleanup không?
- Có thể truy cập Docker socket, host filesystem hoặc metadata service không?
- Runner có quyền truy cập production network không?
- Ai có quyền đăng ký runner hoặc gán runner vào repository/project?
- Runner image có được patch và version hóa không?
- Có cơ chế hủy runner sau job hoặc sau khi xử lý code không tin cậy không?

Ưu tiên runner ephemeral cho build có source/dependency không tin cậy. Tách runner theo trust level và environment; không dùng runner có production secret cho pull request từ fork.

## 13. Isolation, sandbox và privilege

Build cần thực thi compiler và script nhưng không nhất thiết cần quyền quản trị host. Isolation giảm tác động khi dependency hoặc build step bị compromise.

Kiểm soát:

- Chạy dưới user không đặc quyền.
- Dùng container/VM sandbox hoặc build service có isolation theo job.
- Không mount host root, credential socket hoặc container runtime socket nếu không cần.
- Giới hạn Linux capabilities, seccomp, AppArmor/SELinux hoặc cơ chế tương đương.
- Dùng filesystem workspace riêng và dọn sạch sau build.
- Áp dụng CPU, memory, disk, process và execution-time limits.
- Tách build của fork/untrusted branch khỏi build release.
- Giới hạn quyền truy cập runner metadata và control API.

Container không tự động là sandbox đủ mạnh. Cần xem kernel sharing, privileged mode, hostPath, namespace, runtime socket và quyền của node.

## 14. CI identity và quyền của build job

Build job có thể nhận token từ CI platform, cloud workload identity, repository, registry hoặc signing service. Quyền của token quyết định blast radius khi build script bị chiếm.

Nguyên tắc:

- Dùng identity riêng theo repository, project, workflow và environment.
- Ưu tiên short-lived/federated credential thay cho long-lived token.
- Cấp read-only source/dependency access cho build thông thường.
- Tách build, publish, sign và deploy identity.
- Không cấp quyền admin organization cho runner.
- Hạn chế token permissions trong workflow/job declaration.
- Giới hạn thời gian và audience của OIDC token.
- Không chia sẻ credential giữa pull request và release job.
- Thu hồi identity không còn sử dụng và audit role assumption.

Một job chỉ cần tải dependency không cần quyền publish package. Một job build pull request không nên nhận cloud credential có quyền deploy production.

## 15. Secret exposure trong build

Build process có thể làm lộ secret qua environment, command line, debug log, crash dump, artifact, cache hoặc test report.

Biện pháp:

- Không cấp secret nếu bước build không cần.
- Chỉ cấp secret ở bước cụ thể, sau khi code đã được tin cậy và phê duyệt.
- Mask log nhưng không dựa vào masking như lớp bảo vệ duy nhất.
- Không đưa secret vào compiler argument hoặc URL.
- Hạn chế dump environment, shell tracing và verbose debug.
- Dùng secret manager hoặc workload identity.
- Tách signing key khỏi runner; ưu tiên remote signing service.
- Không cache file chứa credential.
- Rotate/revoke ngay khi secret có khả năng bị đọc bởi build không tin cậy.

Masking có thể thất bại khi secret được encode, chia nhỏ, biến đổi hoặc xuất hiện trong file. Cách tốt nhất là không đưa secret vào môi trường không cần nó.

## 16. Pull request, fork và untrusted contribution

Build tự động trên pull request giúp phát hiện lỗi sớm nhưng có thể thực thi code do contributor kiểm soát. Build script, test, dependency hook và compiler plugin đều có thể đọc token được cấp cho job.

Thiết kế:

- Phân loại trigger: internal branch, trusted contributor, external fork và release.
- Không cấp write token, deploy credential hoặc signing key cho fork build.
- Chạy test untrusted trong runner ephemeral và network scope hẹp.
- Tách workflow có quyền publish khỏi workflow kiểm tra PR.
- Yêu cầu approval trước khi chạy job cần secret trên code chưa tin cậy.
- Không dùng artifact từ untrusted build làm release artifact nếu chưa kiểm tra.
- Giới hạn quyền comment/status update để tránh token bị lạm dụng.
- Review thay đổi workflow, build script và dependency manifest.

Không giả định người mở pull request là người duy nhất kiểm soát code; package hoặc submodule được tải trong build cũng có thể thay đổi hành vi.

## 17. Cache poisoning và cache isolation

Build cache giúp tăng tốc bằng cách tái sử dụng dependency, compiler output hoặc layer. Nếu cache key thiếu thành phần quan trọng hoặc cache được chia sẻ sai trust boundary, attacker có thể khiến build khác sử dụng output đã bị thay đổi.

Rà soát:

- Cache key có bao gồm toolchain, dependency lockfile, source và build configuration không?
- Cache có được chia sẻ giữa fork, branch, tenant hoặc project không?
- Ai có thể ghi cache và ai có thể đọc cache?
- Cache artifact có integrity metadata không?
- Có lưu credential, token hoặc private source trong cache không?
- Cache có retention và invalidation policy không?
- Có thể khôi phục cache từ untrusted job vào release job không?

Tách cache theo trust level và repository; không cho untrusted build ghi cache dùng bởi release build. Khi phát hiện poisoning, xóa cache liên quan và rebuild từ nguồn đã xác minh.

## 18. Artifact integrity và output handling

Artifact là kết quả mà downstream system sẽ chạy hoặc phân phối. Build có thể tạo binary, package, container image, installer, archive, static bundle hoặc generated source.

Kiểm soát:

- Ghi digest cho mọi artifact.
- Lưu artifact trong registry/store có access control và immutable retention phù hợp.
- Tách quyền upload, overwrite, delete và promote.
- Không cho build không tin cậy publish vào namespace production.
- Kiểm tra nội dung archive, file path và symlink trước khi extract.
- Quét malware/vulnerability và kiểm tra metadata.
- Liên kết artifact với source commit, toolchain và dependency graph.
- Không dùng lại artifact từ build khác nếu provenance không khớp.
- Promote cùng một artifact đã kiểm tra thay vì build lại không kiểm soát ở mỗi môi trường.

Artifact có thể bị thay thế sau khi build thành công. Bảo vệ registry, tag immutability, digest pinning và quyền promote là một phần của build integrity.

## 19. Provenance, attestation và build evidence

Provenance mô tả artifact được tạo từ source, dependency, builder và tham số nào. Attestation là bằng chứng có cấu trúc được ký hoặc xác thực để downstream verifier có thể kiểm tra.

Thông tin nên gắn với artifact:

- Source repository và commit digest.
- Build definition/workflow revision.
- Builder identity và runner image/version.
- Toolchain và build tool versions.
- Dependency lockfile hoặc dependency graph digest.
- Build parameters và environment được phép công khai.
- Artifact digest và thời gian tạo.
- Test, scan và policy result.
- Signing identity và attestation reference.

Áp dụng SLSA provenance hoặc chuẩn tương đương khi phù hợp. Kiểm tra attestation từ builder identity được tin cậy và xác minh subject digest khớp artifact đang promote. Chỉ có file provenance không đủ nếu attacker có thể tự tạo hoặc thay thế cả artifact lẫn bằng chứng.

## 20. Artifact signing và key management

Chữ ký giúp xác minh artifact được ký bởi identity được tin cậy và nội dung không bị thay đổi sau khi ký. Tuy nhiên, chữ ký không chứng minh code không có lỗ hổng; nó chứng minh nguồn ký và tính toàn vẹn theo trust model.

Nguyên tắc:

- Dùng signing identity riêng cho release và environment.
- Ưu tiên KMS/HSM hoặc remote signing service để private key không nằm trên runner.
- Giới hạn ai có thể yêu cầu ký và artifact nào được ký.
- Chỉ ký sau khi build/test/policy gate đạt.
- Ký artifact digest và provenance phù hợp.
- Có key rotation, revocation và trust root management.
- Kiểm tra chữ ký ở bước promote/deploy/install.
- Audit request signing, signer identity và artifact digest.

Không cấp private signing key lâu dài cho mọi build job. Nếu build script không tin cậy có thể đọc key, attacker có thể tạo artifact độc hại mang chữ ký hợp lệ.

## 21. Build reproducibility và hermetic build

Hermetic build cố gắng giới hạn input của build vào các dependency được khai báo và môi trường có thể xác định. Reproducible build hướng đến cùng input tạo ra output có thể so sánh hoặc giống nhau.

Lợi ích:

- Giảm phụ thuộc vào trạng thái máy runner.
- Hạn chế download ngẫu nhiên trong lúc build.
- Dễ truy vết thay đổi giữa hai artifact.
- Hỗ trợ independent rebuild và xác minh output.
- Giảm tác động của dependency hoặc toolchain bị thay đổi âm thầm.

Thực hành:

- Khai báo dependency và toolchain đầy đủ.
- Dùng mirror/artifact đã xác minh.
- Pin version và digest.
- Hạn chế network access trong bước compile nếu có thể.
- Chuẩn hóa timestamp, locale và build path khi phù hợp.
- Ghi lại input manifest và build environment.
- So sánh digest hoặc normalized output từ independent build.

Không phải mọi dự án đều đạt bit-for-bit reproducibility ngay. Ghi rõ yếu tố không xác định và cải thiện dần; không tuyên bố reproducible nếu chưa có kiểm chứng.

## 22. Network egress và dependency download

Build runner thường cần tải package, toolchain và gọi dịch vụ nội bộ. Network access quá rộng cho phép dependency hoặc build script gửi source, secret và artifact ra ngoài.

Rà soát:

- Registry và host nào cần được truy cập?
- Runner có outbound Internet tự do không?
- Có thể truy cập metadata, internal admin API hoặc production database không?
- Dependency có thể tải binary từ URL do package kiểm soát không?
- Proxy, DNS và certificate trust có được quản lý không?
- Egress log có ghi nhận destination bất thường không?
- Build có thể publish đến registry ngoài tổ chức không?

Ưu tiên allowlist registry, mirror và endpoint cần thiết; dùng egress proxy/firewall; chặn metadata và management network không cần thiết. Không để bước build tùy ý truy cập toàn bộ mạng nội bộ.

## 23. Compiler, code generator và toolchain extension

Compiler plugin, annotation processor, macro, code generator và transpiler có thể thực thi logic trong build. Generated code thường được xem như source tin cậy dù nó có thể bắt nguồn từ schema hoặc plugin bên ngoài.

Kiểm soát:

- Pin và review compiler plugin/annotation processor.
- Xác minh generator version và nguồn schema.
- Review generated diff khi generator hoặc schema thay đổi.
- Không chạy generator từ binary không xác minh.
- Giới hạn quyền filesystem/network của generator.
- Không cho input schema điều khiển path hoặc command tùy ý.
- Quét generated code như source thông thường.
- Ghi provenance của generator và input schema.

Không bỏ qua review generated code chỉ vì nó được tạo tự động. Một generator bị compromise có thể chèn backdoor vào mọi build downstream.

## 24. Container build và Dockerfile

Container build có thêm các lớp như base image, build stage, build argument, secret mount, layer cache và registry. Dockerfile có thể thực thi shell command và tải dependency.

Rà soát:

- Base image có nguồn, version và digest được pin không?
- Build stage có chứa compiler, package manager hoặc secret không?
- Secret có bị ghi vào image layer hoặc build history không?
- Build argument có vô tình chứa token không?
- Dockerfile có tải script qua curl/wget mà không xác minh không?
- Build context có bao gồm .git, secret file hoặc artifact không cần thiết không?
- Multi-stage build có loại bỏ compiler/cache/credential khỏi final image không?
- BuildKit secret mount hoặc cơ chế tương đương có được dùng đúng cách?
- Image được scan, ký và gắn provenance không?

Tệp .dockerignore giúp giảm build context nhưng không thay thế secret management. Không dùng ARG hoặc ENV như nơi lưu secret lâu dài; kiểm tra layer/history và build log.

## 25. Build artifact repository và package publishing

Package publish có thể làm một build trở thành nguồn phân phối cho nhiều consumer. Quyền publish và ownership namespace vì thế có tác động rộng.

Kiểm soát:

- Tách package namespace nội bộ và public.
- Hạn chế quyền publish theo package/project.
- Dùng protected release workflow và approval.
- Không cho pull request untrusted publish package.
- Bật immutable version hoặc chống overwrite khi nền tảng hỗ trợ.
- Verify package metadata, signature, digest và provenance.
- Bảo vệ token publish và tách khỏi dependency install token.
- Có quy trình yank/quarantine package độc hại và thông báo consumer.
- Theo dõi owner, maintainer và package transfer.

Không dùng cùng token cho đọc dependency và publish package. Token read-only bị lộ có tác động khác token có thể ghi đè release.

## 26. Build log, test report và temporary files

Build output thường chứa command, environment, compiler path, source path, dependency URL, test data và exception. Log có thể làm lộ secret hoặc cấu trúc nội bộ.

Nguyên tắc:

- Không dump environment hoặc shell trace có secret.
- Mask token và connection string; tránh truyền secret trong command line.
- Giới hạn quyền đọc log và test report.
- Đặt retention theo classification.
- Không upload workspace đầy đủ nếu chỉ cần artifact cụ thể.
- Xóa temporary file và credential sau job.
- Kiểm tra crash dump, coverage report và debug artifact.
- Redact private URL, user data và path nhạy cảm.
- Audit việc tải log/artifact từ job có quyền cao.

Masking không đảm bảo secret không bị lộ. Tránh đưa secret vào process và log ngay từ thiết kế.

## 27. Build cache, artifact cache và remote execution

Build farm hoặc remote cache có thể phục vụ nhiều repository và team. Đây là một ranh giới multi-tenant cần bảo vệ.

Rà soát:

- Cache namespace được phân tách theo tenant/repository/trust level không?
- Ai có quyền ghi, đọc, invalidate và xóa?
- Cache key có đầy đủ input và toolchain không?
- Remote execution worker có isolation và identity riêng không?
- Output có được xác minh digest trước khi sử dụng?
- Cache có thể chứa source code hoặc proprietary artifact không?
- Có retention, encryption và audit access không?
- Untrusted build có thể ghi cache dùng bởi release pipeline không?

Khi nghi ngờ cache poisoning, cô lập namespace, xóa entry bị ảnh hưởng và rebuild từ source/toolchain đã xác minh. Không promote artifact chỉ vì cache trả kết quả thành công.

## 28. Governance, policy-as-code và build gate

Build policy nên tự động kiểm tra các điều kiện quan trọng trước khi tạo hoặc publish artifact.

Ví dụ policy:

- Chỉ cho phép toolchain và runner image được phê duyệt.
- Không có dependency từ registry không được phép.
- Lockfile phải tồn tại và được cập nhật cùng manifest.
- Plugin mới cần owner/review.
- Build từ fork không được truy cập secret hoặc publish.
- Artifact phải có digest, scan result và provenance.
- Release cần signature từ signer được tin cậy.
- Container không dùng privileged build mode ngoài exception.
- Build definition và workflow change phải qua code review.

Policy cần có exception rõ owner, lý do, phạm vi, thời hạn và compensating control. Tránh rule chung chung làm mọi build pass chỉ vì có một scan report; cần kiểm tra kết quả và trust source.

## 29. Incident response cho build toolchain compromise

Khi phát hiện build tool, plugin, runner hoặc dependency bị compromise, cần xác định build nào bị ảnh hưởng và artifact nào đã được phân phối.

Quy trình:

1. Xác định tool/plugin/version, runner image, workflow và khoảng thời gian bị ảnh hưởng.
2. Pause publish/sign/deploy từ build environment nghi ngờ.
3. Bảo toàn build log, audit event, cache metadata, artifact digest và provenance.
4. Cô lập runner; thu hồi CI token, registry credential và secret có thể đã bị đọc.
5. Xác định source commit, dependency graph, build definition và artifact đã tạo.
6. Quarantine package/image/binary có liên quan; chặn promotion và download nếu cần.
7. Rebuild từ runner/toolchain sạch và dependency đã xác minh.
8. Revoke signing identity hoặc certificate nếu private key có thể bị lộ.
9. Xác minh artifact mới bằng digest, signature và provenance.
10. Xác định consumer/downstream deployment đã sử dụng artifact nghi ngờ.
11. Cập nhật policy, allowlist, cache, runner image và inventory.

Không chỉ nâng version tool rồi tiếp tục publish. Cần xác định artifact nào có thể bị thay đổi, secret nào đã hiện diện trên runner và signing key nào có thể bị truy cập.

## 30. Inventory cho build toolchain

Inventory nên liên kết build tool với repository, pipeline, runner, identity, registry và artifact.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Tool, project, repository, build job | Xác định tài sản |
| Toolchain | Tool/version, compiler, SDK, wrapper | Truy vết môi trường |
| Extension | Plugin, version, publisher, source | Quản lý code thực thi |
| Dependency | Manifest, lockfile, registry, graph digest | Quản lý dependency |
| Definition | Build file, workflow revision, owner | Kiểm soát logic build |
| Runner | Image/version, hosted/self-hosted, isolation | Đánh giá execution boundary |
| Identity | CI role, token scope, OIDC audience | Quản lý quyền |
| Secret | Vault reference, consumer, rotation date | Quản lý credential |
| Network | Registry allowlist, proxy, egress policy | Giới hạn kết nối |
| Cache | Namespace, writer/reader, retention | Kiểm soát cache integrity |
| Artifact | Type, digest, registry, signature | Bảo vệ output |
| Provenance | Source commit, builder, attestation reference | Chứng minh nguồn gốc |
| Governance | Approval, policy result, exception | Truy vết kiểm soát |
| Lifecycle | Support status, review date, owner | Quản lý vòng đời |
| Evidence | Scan, audit, test date, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
build_job_id: billing-api-release
repository: billing-api
environment: production-release
owner: billing-platform
toolchain:
  build_system: gradle
  version: pinned-version
  wrapper_integrity: verified
  jdk: pinned-version
plugins:
  source: approved-plugin-repository
  versions_pinned: true
dependencies:
  lockfile: committed
  registry: internal-proxy
  graph_digest: recorded-in-build
runner:
  type: ephemeral
  image: approved-runner@sha256:approved-digest
  isolation: per-job
identity:
  build_role: source-and-dependency-read
  publish_role: separate-release-identity
  signing: remote-signer
network:
  egress: approved-registries-and-services
artifact:
  registry: internal-artifact-store
  immutable_digest: required
  provenance: required
governance:
  protected_release: true
  approval: required
lifecycle:
  review_date: recorded-in-evidence
```

Các giá trị chỉ minh họa. Không ghi token, private key hoặc secret vào inventory; dùng reference đến secret manager, CI platform và provenance store.

## 31. Kiểm thử build tool có phạm vi

Kiểm thử cần xác định repository, workflow, runner, toolchain, registry, artifact và identity. Dùng branch/project thử nghiệm và artifact không phát hành để tránh tác động production.

Kế hoạch nên ghi:

- Repository/project và branch nằm trong scope.
- Build job/workflow và trigger được phép.
- Toolchain, wrapper, plugin và dependency manifest liên quan.
- Runner type, image và network egress scope.
- CI identity/token scope; không đưa secret thật vào test.
- Registry/cache/artifact namespace thử nghiệm.
- Artifact signing/provenance flow được phép kiểm tra.
- Giới hạn concurrency, runtime và network.
- Các thao tác publish/deploy/production bị loại trừ.
- Điều kiện dừng, owner và rollback.
- Audit reference và evidence cần lưu.

Các bước xác minh an toàn:

1. Đối chiếu toolchain version, wrapper và runner image với inventory.
2. Kiểm tra build definition, workflow và plugin source/version.
3. Xác minh lockfile, registry precedence và dependency integrity.
4. Kiểm tra pull request/fork không nhận production secret hoặc publish permission.
5. Xác minh runner isolation, workspace cleanup và egress allowlist.
6. Kiểm tra token scope và tách build/publish/sign identity.
7. Xác minh cache isolation giữa untrusted build và release build.
8. Kiểm tra artifact digest, signature và provenance subject binding.
9. Đối chiếu log để bảo đảm không ghi secret hoặc payload nhạy cảm.
10. Thực hiện independent rebuild hoặc reproducibility check nếu phù hợp.
11. Kiểm tra policy gate, exception và audit.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không chạy mã thử độc hại trên runner production, không cố lấy secret thật và không publish artifact thử vào namespace release. Dùng canary secret không có quyền, registry sandbox và runner cô lập.

## 32. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên quyền của runner, khả năng thực thi code từ dependency, mức độ tin cậy của toolchain và khả năng phát tán artifact.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Tool integrity | Toolchain/wrapper có nguồn, version và checksum được xác minh không? |
| Extension | Plugin hoặc lifecycle script nào được thực thi? |
| Dependency | Registry, lockfile và transitive dependency có được kiểm soát không? |
| Runner privilege | Build process có quyền đọc secret, publish hoặc truy cập production không? |
| Isolation | Untrusted build có thể ảnh hưởng job/cache khác không? |
| Network | Build có egress tự do hoặc truy cập metadata/internal network không? |
| Cache | Cache có thể bị ghi bởi trust domain thấp hơn không? |
| Artifact | Digest, signature và provenance có được kiểm tra trước promotion không? |
| Identity | Build, publish, sign và deploy có identity tách biệt không? |
| Evidence | Có thể truy vết artifact về source, toolchain và builder không? |

Các trường hợp thường cần ưu tiên cao:

- Self-hosted runner persistent chạy pull request không tin cậy.
- Build script/plugin có quyền đọc production secret.
- Wrapper hoặc toolchain được tải mà không kiểm tra integrity.
- Dependency resolver có thể lấy package nội bộ từ public registry.
- Untrusted job có thể ghi cache được release pipeline sử dụng.
- Build identity có quyền publish hoặc deploy ngoài nhu cầu.
- Signing key nằm trực tiếp trên runner.
- Artifact được promote mà không kiểm tra digest/provenance.
- Runner có egress đến metadata hoặc management network không cần thiết.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ build dùng toolchain/runner image đã pin | Đo tính nhất quán |
| Tỷ lệ dependency có lockfile và integrity metadata | Đo dependency control |
| Số plugin/tool không có owner hoặc hết hỗ trợ | Theo dõi extension risk |
| Tỷ lệ runner ephemeral và isolated | Đo execution isolation |
| Tỷ lệ untrusted build không nhận secret | Đo pull request boundary |
| Số token build có quyền publish/deploy | Theo dõi overprivilege |
| Tỷ lệ artifact có digest, signature và provenance | Đo artifact assurance |
| Số cache access cross-trust-domain | Phát hiện cache isolation gap |
| Tỷ lệ build egress nằm trong allowlist | Đo network containment |
| Tỷ lệ release truy vết được về source/toolchain | Đo provenance coverage |
| Thời gian revoke runner/token sau incident | Đo containment readiness |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá build security chỉ bằng số CVE của dependency; cần xét cả build logic, runner, identity, cache và artifact integrity.

## 33. Ví dụ thực hành: bảo vệ build pipeline cho package nội bộ

Một nhóm phát triển package nội bộ dùng npm và Docker BuildKit. Pull request tự động chạy install, test và build trên self-hosted runner. Cùng một runner có token đọc registry, token publish package và quyền truy cập cloud. Cache được chia sẻ giữa pull request và release. Khi rà soát, nhóm phát hiện package lifecycle script có thể chạy trước test, token publish có trong environment toàn job và release pipeline dùng tag image có thể ghi đè.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| PR untrusted chạy trên runner persistent | Có thể để lại persistence hoặc đọc workspace job khác | Dùng ephemeral runner riêng cho PR |
| Install script chạy với token registry | Dependency có thể đọc credential | Không cấp secret trong install/test; giới hạn script |
| Publish token có trong toàn job | Build step bất kỳ có thể publish package | Tách publish job và identity |
| Cache dùng chung | PR có thể đầu độc cache release | Tách cache theo trust domain |
| Tag image mutable | Artifact có thể bị thay thế sau review | Promote theo digest và bật immutable policy |

Nhóm tách workflow PR khỏi release, chạy PR trên runner ephemeral không có secret, dùng lockfile và registry proxy, tắt lifecycle script không cần thiết, tách cache, publish identity và remote signer. Release chỉ chạy từ protected branch sau approval; artifact được gắn digest, signature và provenance. Kiểm thử staging xác nhận PR không thể đọc token publish, ghi cache release hoặc cập nhật package đã phát hành.

Ví dụ cho thấy một build pipeline có thể trở thành đường phát tán code độc hại dù ứng dụng runtime không có lỗ hổng. Bảo vệ cần bao phủ từ dependency resolution đến artifact promotion.

## 34. Sai lầm thường gặp

- **Chỉ scan source code:** bỏ sót plugin, build script, runner và toolchain.
- **Tin build thành công là build an toàn:** build có thể hoàn tất sau khi mã độc đã được chèn.
- **Dùng runner chung cho PR và release:** mở đường rò rỉ secret và cache.
- **Cấp secret cho toàn workflow:** mọi script/plugin có thể đọc secret.
- **Dùng một token cho install và publish:** tăng blast radius khi token bị lộ.
- **Không pin wrapper/plugin/toolchain:** build có thể tải code khác giữa các lần chạy.
- **Tin lockfile là đủ:** package đã lock vẫn có thể độc hại hoặc bị compromise.
- **Cho phép dependency script chạy tự do:** mở rộng code execution trong build.
- **Chia sẻ cache giữa trust domain:** có thể đưa output không tin cậy vào release.
- **Dùng tag mutable để phát hành:** artifact có thể bị thay thế mà tên không đổi.
- **Ký artifact bằng key trên runner:** build compromise có thể dẫn đến signing compromise.
- **Không kiểm tra provenance:** không xác minh artifact được tạo từ source và builder nào.
- **Cho runner truy cập mạng nội bộ rộng:** build script có thể dùng runner làm pivot.
- **Không bảo vệ workflow/build file:** thay đổi một file có thể thay toàn bộ quy trình.
- **Không truy vết consumer khi incident:** khó xác định package hoặc image nào cần thu hồi.

## 35. Checklist quản lý build tool

- [ ] Đã kiểm kê compiler, build system, package manager, wrapper, plugin và runner.
- [ ] Toolchain, wrapper, plugin và runner image được pin version/digest và xác minh nguồn.
- [ ] Build definition và workflow được version hóa, review và bảo vệ branch.
- [ ] Dependency graph có lockfile, integrity metadata và registry policy.
- [ ] Package nội bộ có namespace và source precedence rõ ràng.
- [ ] Lifecycle script, plugin và code generator được review/allowlist.
- [ ] Pull request/fork chạy trong runner ephemeral, không có production secret.
- [ ] Runner được cô lập, non-root và không mount host/runtime credential không cần thiết.
- [ ] CI identity được tách theo build, publish, sign và deploy.
- [ ] Secret chỉ được cấp ở bước cần thiết, qua secret manager và có rotation.
- [ ] Cache được phân tách theo repository/trust domain và có integrity policy.
- [ ] Network egress chỉ đến registry/service được phê duyệt.
- [ ] Build input, toolchain và output có thể truy vết.
- [ ] Artifact có digest bất biến, signature và provenance được xác minh.
- [ ] Signing key nằm ngoài runner hoặc được bảo vệ bằng KMS/HSM/remote signer.
- [ ] Container build bảo vệ base image, build context, layer và secret mount.
- [ ] Log, test report, temporary file và cache không chứa secret không cần thiết.
- [ ] Policy gate có exception owner, expiry và audit.
- [ ] Incident response bao gồm runner, cache, token, signing key và downstream artifact.
- [ ] Kiểm thử có scope, runner sandbox, canary secret và registry thử nghiệm.
- [ ] Inventory có owner, review date, support status và evidence.

Build tool là một thành phần có quyền thực thi mã và tạo artifact được tin cậy ở các bước downstream. Khi tổ chức kiểm soát toolchain, wrapper, plugin, dependency, runner, identity, secret, cache, network và provenance, build process có thể tạo ra artifact có nguồn gốc kiểm chứng được và giảm nguy cơ supply-chain compromise lan vào sản phẩm.
