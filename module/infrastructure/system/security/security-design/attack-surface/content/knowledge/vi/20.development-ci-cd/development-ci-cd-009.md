# Container build

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích container build và xác định các thành phần tạo nên attack surface của quá trình build image.
- Kiểm kê Dockerfile, build context, base image, package, build tool, plugin, cache, runner và registry.
- Giảm nguy cơ đưa secret, source file nhạy cảm hoặc artifact không cần thiết vào image layer.
- Chọn base image và dependency có nguồn gốc, phiên bản và vòng đời hỗ trợ rõ ràng.
- Thiết kế multi-stage build, non-root runtime và build runner có quyền tối thiểu.
- Bảo vệ build argument, environment, build secret, cache và network access.
- Kiểm soát pipeline khi xử lý pull request hoặc source không đáng tin cậy.
- Tạo artifact có thể truy vết bằng digest, SBOM, provenance và chữ ký.
- Áp dụng kiểm tra image, policy gate, promotion và release verification.
- Kiểm thử container build trong phạm vi được phê duyệt và điều tra khi artifact có dấu hiệu bị can thiệp.

## 1. Container build là gì?

**Container build** là quá trình biến source code, dependency, cấu hình build và base image thành một container image có thể chạy trên container runtime. Quá trình thường được định nghĩa bằng Dockerfile hoặc build specification khác, thực thi bởi Docker BuildKit, Buildah, Kaniko, Podman/Buildah, Buildpacks hoặc dịch vụ build của nền tảng.

Image được tạo có thể chứa application binary, runtime, thư viện hệ thống, package, script và metadata. Sau đó image được đẩy tới registry, quét, ký, promote qua môi trường và triển khai lên máy chủ hoặc Kubernetes.

Container build là một phần quan trọng của **development và CI/CD attack surface**. Build system thường truy cập source repository, package registry, signing service, cloud identity và artifact registry. Nếu Dockerfile, dependency, build runner hoặc pipeline bị kiểm soát, attacker có thể chèn mã vào image và phát tán tới nhiều môi trường.

### 1.1. Vì sao build pipeline là mục tiêu?

Một image được tin cậy có thể chạy với quyền và network access đáng kể trong production. Kẻ tấn công không nhất thiết phải xâm nhập production trực tiếp; chúng có thể tìm cách thay đổi source, dependency, build script, base image, cache hoặc artifact trước khi image được phát hành.

Rủi ro thường gồm:

- Secret bị đưa vào image layer hoặc build log.
- Dependency hoặc base image bị thay thế.
- Build cache bị nhiễm hoặc dùng chéo giữa pipeline không tin cậy.
- Build runner bị chiếm quyền và dùng làm bàn đạp.
- Artifact bị thay đổi sau khi kiểm thử.
- Image chứa công cụ, package hoặc file không cần thiết.
- Image được build từ source chưa review hoặc pull request không tin cậy.
- Registry cho phép push/overwrite tag ngoài policy.
- Release pipeline triển khai image khác với image đã kiểm tra.

### 1.2. Build artifact là một ranh giới tin cậy

Container image không chỉ là file đầu ra. Nó là artifact mang theo code, dependency và cấu hình vào runtime. Cần truy vết image tới source commit, build process, builder identity, base image, dependency và kết quả kiểm tra.

## 2. Container build flow và trust boundary

Luồng build thường có các thành phần:

~~~text
Developer / Pull request
          |
          v
Source repository
          |
          v
CI workflow + build definition
          |
          v
Isolated build runner
    |       |        |
    |       |        +--> Secret provider
    |       +-----------> Package registries
    +-------------------> Base image registry
          |
          v
Container builder / cache
          |
          v
Image artifact
          |
          v
Scan + SBOM + provenance + signature
          |
          v
Trusted container registry
          |
          v
Deployment pipeline / runtime
~~~

### 2.1. Trust boundary cần xác định

- Developer workstation và source repository.
- Pull request từ contributor nội bộ hoặc bên ngoài.
- Branch protection, reviewer và CI workflow.
- Build runner và container builder.
- Base image registry và package registry.
- Secret manager và signing service.
- Build cache và intermediate layer.
- Artifact registry và image promotion.
- Deployment pipeline và runtime cluster.

### 2.2. Câu hỏi threat modeling

- Ai có thể thay Dockerfile, build script hoặc pipeline?
- Build có chạy với secret hoặc cloud credential nào?
- Runner có quyền truy cập Docker socket, host filesystem hoặc metadata endpoint không?
- Build context có chứa .env, key, credential hoặc file local không cần thiết không?
- Base image và package được lấy từ nguồn nào?
- Cache có được chia sẻ giữa branch/repository/tenant không?
- Artifact có được gắn digest và provenance không?
- Tag có thể bị ghi đè sau khi scan không?
- Production deploy có xác minh đúng digest đã được phê duyệt không?

## 3. Inventory build system và dependency

Bảo vệ container build bắt đầu từ việc biết những thành phần nào có thể ảnh hưởng image.

### 3.1. Thành phần cần kiểm kê

- Dockerfile và build specification.
- Build context và .dockerignore.
- Base image và image digest.
- OS package manager và package source.
- Language runtime và dependency manager.
- Compiler, linker, build tool và plugin.
- BuildKit/Buildah/Kaniko hoặc builder khác.
- CI runner, agent và runner image.
- Build cache và intermediate artifact.
- Secret provider và workload identity.
- Image registry, signing key và attestation service.
- SBOM, vulnerability scanner và policy gate.

### 3.2. Inventory tối thiểu

Với mỗi build pipeline, ghi:

- Repository, owner và branch/environment.
- Build workflow và Dockerfile path.
- Builder/tool version.
- Runner type, isolation mode và privilege.
- Base image name, version và digest.
- Dependency lockfile và package registry.
- Secret/identity được cấp và scope.
- Cache backend và sharing policy.
- Output image name, tag và digest.
- Scan/SBOM/provenance/signature status.
- Registry destination và promotion policy.
- Deployment consumer và runtime environment.

### 3.3. Không bỏ quên build ngoài CI chính

Một số image được tạo trên laptop, runner tự quản lý, release script, notebook hoặc hệ thống vendor. Nếu artifact đó được đưa vào production, nó thuộc cùng supply chain và cần được inventory. Không cho phép đường build ngoài quy trình mà không có owner và bằng chứng tương đương.

## 4. Build context và .dockerignore

Build context là tập file mà builder có thể truy cập trong quá trình build. Context quá rộng có thể gửi dữ liệu nhạy cảm lên builder, tăng rủi ro lộ secret và làm build khó tái lập.

### 4.1. Giới hạn context

Chỉ đưa file cần cho build. Loại bỏ:

- .env và file cấu hình local.
- Private key, certificate private material và credential.
- .git nếu không cần cho build.
- Log, dump, backup và file tạm.
- Local cache, dependency cache không cần thiết.
- Test data có PII hoặc dữ liệu production.
- Artifact đã build từ máy developer.
- File editor/OS không liên quan.

Ví dụ .dockerignore:

~~~text
.git
.env
.env.*
*.pem
*.key
*.p12
*.pfx
secrets/
credentials/
*.log
*.dump
coverage/
node_modules/
.venv/
__pycache__/
~~~

Danh sách cần điều chỉnh theo dự án. Không loại bỏ lockfile hoặc source cần thiết chỉ để giảm context.

### 4.2. Build context từ repository

Ưu tiên context được checkout sạch từ commit đã xác định. Không build từ toàn bộ thư mục workstation có thể chứa secret hoặc file không được review.

### 4.3. Remote build context

Nếu builder lấy source từ URL hoặc repository từ xa, xác minh repository, ref/commit và nguồn truy cập. Không để request hoặc parameter không tin cậy quyết định context tùy ý.

### 4.4. Kiểm tra context

CI có thể kiểm tra danh sách file trong context và chặn pattern nhạy cảm. Secret scanning nên chạy trước build và cả trên artifact khi phù hợp. .dockerignore là lớp giảm thiểu, không thay thế kiểm soát secret tại source và pipeline.

## 5. Dockerfile và build instruction

Dockerfile là code thực thi trong quá trình build. Một instruction có thể tải file, chạy shell, cài package, ghi artifact hoặc truy cập network.

### 5.1. Review từng instruction

Kiểm tra:

- **FROM:** nguồn và digest của base image.
- **COPY/ADD:** file nào được đưa vào layer.
- **RUN:** command, script và package source.
- **ARG/ENV:** giá trị có thể bị lưu hoặc lộ.
- **USER:** quyền của process trong build/runtime.
- **WORKDIR:** path và quyền filesystem.
- **EXPOSE:** metadata về port, không phải firewall.
- **ENTRYPOINT/CMD:** executable và argument runtime.
- **ONBUILD:** instruction có thể chạy trong image downstream.

### 5.2. Hạn chế shell và script từ xa

Tránh tải script không xác minh rồi thực thi trực tiếp. Nếu cần tải artifact, dùng nguồn được phê duyệt, pin version, xác minh checksum hoặc chữ ký và review script. Không ghép input từ pull request vào shell command.

### 5.3. Build instruction phải có mục đích

Xóa package manager cache và file tạm trong cùng layer khi cần để giảm kích thước và dữ liệu dư. Tuy nhiên, xóa file ở layer sau không xóa được dữ liệu khỏi layer trước. Không đưa secret vào layer rồi cố xóa ở instruction tiếp theo.

### 5.4. Không dùng build để sửa trạng thái production

Build nên tạo artifact có thể tái lập. Không để Dockerfile thay đổi production database, cấp quyền cloud hoặc thực hiện thao tác vận hành ngoài phạm vi build. Những hành động đó cần pipeline và identity riêng.

## 6. Base image và nguồn gốc image

Base image quyết định nhiều thành phần nền tảng của image cuối: OS package, libc, shell, runtime, certificate store và tool hệ thống.

### 6.1. Chọn base image

- Dùng image từ publisher/registry được tổ chức phê duyệt.
- Ưu tiên image tối giản phù hợp với ứng dụng.
- Kiểm tra vòng đời hỗ trợ và security update.
- Tránh image không rõ owner hoặc không có lịch phát hành.
- Không dùng tag latest làm tham chiếu production.
- Pin digest để cố định nội dung image đầu vào.
- Xác minh platform/architecture và variant.

### 6.2. Tag và digest

Tag là tên tham chiếu có thể được cập nhật. Digest định danh nội dung image cụ thể. Dùng digest giúp build và deployment tham chiếu đúng artifact đã kiểm tra.

Ví dụ cú pháp:

~~~dockerfile
FROM registry.example.internal/runtime:1.2@sha256:<APPROVED_DIGEST>
~~~

Digest trong ví dụ là placeholder. Lấy digest thật từ registry đã xác minh và quy trình promotion; không sao chép giá trị minh họa vào production.

### 6.3. Base image update

Pin digest giúp tái lập nhưng có thể giữ lại image đã lỗi thời. Theo dõi advisory và rebuild khi có bản vá. Có quy trình cập nhật base image, test compatibility và rollout.

### 6.4. Distroless và minimal image

Image tối giản giảm package và công cụ có thể bị lạm dụng, nhưng không loại bỏ lỗ hổng trong runtime hoặc application dependency. Cần bảo đảm có cách quan sát và debug an toàn mà không phải thêm shell/tool vào production image.

## 7. Dependency và package supply chain

Build thường tải dependency từ registry hoặc repository bên ngoài. Dependency bị thay thế hoặc package bị chiếm quyền có thể đưa mã độc vào image.

### 7.1. Lockfile và version pinning

- Dùng lockfile cho package manager hỗ trợ.
- Review thay đổi dependency tree.
- Pin version hoặc digest theo hệ sinh thái.
- Tránh version range quá rộng trong build production.
- Không dùng dependency không rõ nguồn chỉ vì tên package phù hợp.
- Kiểm tra package typosquatting và dependency confusion.
- Theo dõi package đã EOL hoặc bị bỏ bảo trì.

### 7.2. Package registry

Ưu tiên registry nội bộ/proxy được quản lý. Kiểm soát namespace, upstream, credential và quyền publish. Hạn chế build lấy package trực tiếp từ URL không xác minh.

### 7.3. Integrity verification

Dùng checksum, chữ ký hoặc metadata integrity do ecosystem cung cấp. Xác minh artifact được tải đúng với version đã phê duyệt. Không dùng checksum lấy từ cùng một nguồn không đáng tin làm bằng chứng độc lập.

### 7.4. Native dependency

Kiểm kê OS package, shared library, codec và native extension. Dependency có thể tồn tại trong image dù không xuất hiện trong manifest ngôn ngữ. SBOM và image scan cần bao phủ các thành phần này.

### 7.5. Build reproducibility

Build có thể phụ thuộc thời gian, network, locale, environment hoặc mutable package. Ghi nhận builder version, dependency, base digest và build parameter để có thể tái lập và điều tra.

## 8. Secret trong quá trình build

Build có thể cần credential để lấy private dependency, ký artifact hoặc push image. Secret có thể bị lưu vào layer, cache, log hoặc artifact trung gian.

### 8.1. Không dùng ARG hoặc ENV để truyền secret

Build argument và environment variable có thể xuất hiện trong metadata, history, log hoặc trạng thái build tùy công cụ. Không dùng chúng làm kênh truyền secret lâu dài.

### 8.2. BuildKit secret mount

Với builder hỗ trợ BuildKit, có thể cấp secret tạm thời cho một instruction:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM approved-builder-image@sha256:<APPROVED_DIGEST>

RUN --mount=type=secret,id=package_token \
    package-manager-command --config-auth-from /run/secrets/package_token
~~~

Đây là mẫu minh họa; command và đường dẫn phụ thuộc package manager. Secret mount không tự bảo đảm an toàn nếu command in secret, copy secret vào layer hoặc ghi vào cache/output.

### 8.3. SSH mount

Khi cần clone private repository, dùng SSH agent forwarding hoặc cơ chế mount credential tạm thời được builder hỗ trợ. Không COPY private key vào image hoặc context.

### 8.4. Secret scope

- Cấp secret chỉ cho job cần dùng.
- Không cấp secret production cho pull request không tin cậy.
- Tách credential đọc package khỏi credential push image.
- Dùng token ngắn hạn và quyền read-only khi phù hợp.
- Redact log và tắt shell tracing khi xử lý secret.
- Thu hồi/rotate nếu secret có thể đã bị lộ.

### 8.5. Kiểm tra layer và cache

Nếu secret từng được ghi vào layer, xóa ở layer sau không loại bỏ bản sao trước. Phát hành image mới và rotate secret. Kiểm tra build cache, intermediate image, artifact và log; xóa bản sao theo retention policy nhưng không thay thế thu hồi credential.

## 9. Multi-stage build và image minimization

Multi-stage build tách môi trường compile/test khỏi runtime. Điều này giúp không đưa compiler, package manager và build credential vào image cuối nếu không cần.

### 9.1. Ví dụ multi-stage

~~~dockerfile
FROM approved-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM approved-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=build /src/dist ./dist
USER 10001:10001
ENTRYPOINT ["./dist/server"]
~~~

Ví dụ dùng placeholder digest và lệnh minh họa. Dự án cần chọn runtime, dependency và user phù hợp. Không COPY toàn bộ thư mục build nếu chứa source, test fixture, credential hoặc artifact không cần.

### 9.2. Tối thiểu hóa runtime

- Chỉ giữ runtime dependency cần thiết.
- Bỏ compiler, debugger và package manager nếu không cần.
- Không chứa test key, sample credential hoặc local config.
- Giảm số executable và writable path.
- Chỉ copy file cần cho ứng dụng.
- Chạy bằng non-root user.
- Dùng filesystem read-only khi ứng dụng hỗ trợ.

### 9.3. Build artifact promotion

Build một lần và promote cùng image digest qua staging và production. Không rebuild riêng cho production bằng dependency hoặc base image khác. Cấu hình môi trường nên được inject lúc deploy theo cơ chế quản lý, không bake secret vào image.

## 10. Build runner và builder isolation

Build runner thực thi code từ repository, dependency và script. Vì vậy runner phải được xem như môi trường có thể bị compromise.

### 10.1. Runner privilege

- Tránh privileged runner nếu không cần.
- Không mount Docker socket của host vào job không tin cậy.
- Không cấp host filesystem hoặc host namespace rộng.
- Dùng rootless builder hoặc builder isolation khi phù hợp.
- Tách runner production khỏi runner cho pull request/fork.
- Giới hạn cloud role và registry credential.
- Recycle runner sau job khi mô hình yêu cầu.

### 10.2. Runner isolation

Dùng ephemeral runner hoặc môi trường build cô lập. Không để job untrusted đọc workspace, cache, token hoặc process của job khác. Kiểm soát runner registration token và quyền sửa runner configuration.

### 10.3. Build service account

Mỗi pipeline/job có identity riêng. Build job thường chỉ cần pull dependency và push artifact vào repository cụ thể. Không cấp cluster-admin hoặc quyền production runtime chỉ vì pipeline cần build image.

### 10.4. Metadata endpoint

Runner chạy trên cloud VM có thể truy cập instance metadata. Hạn chế quyền instance role, chặn metadata access khi không cần và ưu tiên workload identity cho registry/signing. Không để build script untrusted lấy credential node.

### 10.5. Build daemon và socket

Docker socket có thể trao quyền điều khiển daemon/host ở mức cao. Không coi socket là một file tiện ích vô hại. Nếu cần builder service, dùng endpoint và identity riêng, giới hạn quyền, network và workload được phép gửi build.

## 11. Pull request và source không đáng tin

Pull request từ fork hoặc contributor ngoài tổ chức có thể thay đổi Dockerfile, script và pipeline. Chạy chúng với secret production là rủi ro nghiêm trọng.

### 11.1. Tách pipeline theo trust level

- Pull request không tin cậy: chạy lint/test/build không có secret nhạy cảm.
- Branch đã review: có thể dùng credential giới hạn để lấy dependency.
- Protected branch: build artifact release theo policy.
- Production promotion: yêu cầu approval và artifact verification.

### 11.2. Workflow permission

Giới hạn quyền token của CI theo job. Không cấp quyền write repository, deploy hoặc secret access cho workflow chỉ cần test. Kiểm soát trigger event, reusable workflow và action/plugin được sử dụng.

### 11.3. Pipeline definition

Review thay đổi workflow, Dockerfile và script. Bảo vệ branch, CODEOWNERS hoặc cơ chế phê duyệt tương đương cho file build và release. Không để pull request tự sửa policy gate rồi chạy với quyền cao.

### 11.4. Cache giữa các trust boundary

Không chia sẻ writable cache giữa pull request không tin cậy và release build. Cache có thể chứa artifact bị thay thế hoặc dữ liệu nhạy cảm. Tách cache namespace, quyền ghi/đọc và lifecycle.

## 12. Network access trong build

Build thường cần network để tải base image, package và source. Network quá rộng làm tăng khả năng exfiltration hoặc tải dependency độc hại.

### 12.1. Egress allowlist

Chỉ cho phép registry, package source và service cần thiết. Dùng proxy hoặc mirror được quản lý khi phù hợp. Không để build job có thể truy cập tùy ý vào production control plane hoặc internal admin service.

### 12.2. DNS và package source

Bảo vệ DNS resolver, registry endpoint và TLS validation. Không tắt certificate verification để xử lý lỗi tạm thời. Kiểm tra redirect và hostname của nguồn tải.

### 12.3. Không tải script tùy ý

Tránh curl pipe shell hoặc tải script không pin version. Nếu cần script, lấy từ repository/registry được phê duyệt, review nội dung và xác minh integrity trước khi chạy.

### 12.4. Reproducible network inputs

Pin package version và base digest. Với build cần reproducibility cao, dùng dependency mirror hoặc artifact đã lưu trữ có kiểm soát thay vì phụ thuộc mutable remote source.

## 13. Build cache và intermediate artifact

Build cache tăng tốc nhưng có thể lưu source, dependency, output hoặc dữ liệu nhạy cảm.

### 13.1. Cache poisoning

Nếu pipeline không tin cậy có quyền ghi cache mà release pipeline tin cậy đọc, attacker có thể tìm cách đưa artifact sai vào build sau. Tách cache theo repository, branch và trust level; bảo vệ quyền ghi và verify nội dung khi restore.

### 13.2. Cache confidentiality

Cache có thể chứa private package, source hoặc output trung gian. Hạn chế quyền truy cập và retention; không chia sẻ cache có secret giữa tenant/job.

### 13.3. Intermediate image/layer

Intermediate stage có thể chứa compiler, source hoặc file nhạy cảm. Không push intermediate image công khai hoặc cấp quyền đọc rộng. Kiểm tra cleanup và retention của builder.

### 13.4. Cache busting không phải integrity

Thay đổi cache key hoặc buộc rebuild không chứng minh dependency là đáng tin. Cần xác minh nguồn và digest của artifact được sử dụng.

## 14. Non-root, filesystem và runtime boundary

Container build cần tạo image có cấu hình runtime an toàn. Build-time user và runtime user có thể khác nhau.

### 14.1. Non-root user

Dùng USER với UID/GID không đặc quyền cho tiến trình ứng dụng khi có thể. Kiểm tra file ownership và writable directory để ứng dụng vẫn hoạt động. Không dựa vào UID cố định nếu nền tảng yêu cầu arbitrary UID mà chưa test.

### 14.2. Filesystem permissions

- Hạn chế file có quyền write.
- Không để secret trong image filesystem.
- Dùng thư mục tạm có quyền phù hợp.
- Bảo vệ executable và entrypoint.
- Không để ứng dụng tự ghi đè binary hoặc config bất biến.
- Dùng read-only root filesystem khi hỗ trợ.

### 14.3. Linux capabilities và privilege

Image không quyết định toàn bộ runtime privilege, nhưng có thể hỗ trợ non-root và tránh yêu cầu capability không cần. Deployment policy cần drop capability, không privileged và giới hạn host namespace.

### 14.4. Healthcheck và entrypoint

Review healthcheck/entrypoint để tránh lộ thông tin, chạy shell không cần thiết hoặc thực hiện side effect khi container khởi động. Không đặt credential trực tiếp trong command line.

## 15. SBOM, provenance và image signing

Image cần có bằng chứng về thành phần và nguồn gốc để xác minh trước khi phát hành.

### 15.1. SBOM

Software Bill of Materials liệt kê package và dependency có trong image. SBOM giúp xác định image nào bị ảnh hưởng khi có advisory mới.

- Tạo SBOM gắn với image digest.
- Bao gồm OS package và application dependency.
- Ghi format/version và tool tạo SBOM.
- Lưu cùng release artifact hoặc hệ thống artifact metadata.
- Cập nhật khi image được rebuild.

SBOM không chứng minh image an toàn; nó cung cấp inventory để quản lý rủi ro.

### 15.2. Build provenance

Provenance ghi nhận source repository/commit, builder, build parameters, dependency và quy trình tạo artifact. Dùng attestation theo tiêu chuẩn phù hợp, ví dụ SLSA provenance hoặc định dạng tương đương.

Bảo vệ signer và attestation identity. Không để job untrusted tự phát hành provenance được coi là trusted release.

### 15.3. Image signing

Ký image hoặc digest bằng cơ chế được tổ chức phê duyệt. Signing key cần được bảo vệ trong KMS/HSM hoặc signing service phù hợp; pipeline chỉ được yêu cầu ký artifact đạt policy.

### 15.4. Verification trước deploy

Deployment pipeline cần xác minh:

- Image digest đúng artifact đã phê duyệt.
- Chữ ký hợp lệ và signer được tin.
- Provenance chỉ ra source/branch/builder được phép.
- SBOM và vulnerability policy đáp ứng baseline.
- Artifact chưa bị thay đổi sau khi scan/ký.

Không chỉ kiểm tra tag. Tag có thể được cập nhật để trỏ tới digest khác.

## 16. Vulnerability scanning và policy gate

### 16.1. Scan nhiều lớp

- Base image và OS package.
- Application dependency.
- Native library và runtime.
- Secret trong layer.
- Malware hoặc artifact bất thường theo công cụ phù hợp.
- Dockerfile/misconfiguration.
- SBOM và provenance.

### 16.2. Ưu tiên finding

Không chỉ dựa vào CVSS. Xem image có được deploy, package có reachable, exploit có tồn tại, service có public exposure và process có quyền cao không.

### 16.3. Policy gate

Định nghĩa tiêu chí chặn release, ví dụ vulnerability vượt ngưỡng, secret finding, unsigned image hoặc thiếu provenance. Exception cần owner, lý do, scope, thời hạn và biện pháp giảm thiểu.

### 16.4. Scan không phải bảo đảm tuyệt đối

Scanner có thể thiếu coverage hoặc false positive. Cần kết hợp inventory, patch management, code review, runtime control và verification. Không dùng scan passed làm bằng chứng duy nhất rằng image không có lỗ hổng.

## 17. Registry, tag và artifact promotion

Registry là nơi lưu và phân phối image. Quyền push/pull và tag policy ảnh hưởng trực tiếp tới tính toàn vẹn release.

### 17.1. Registry access

- Tách quyền push, pull, delete và admin.
- Hạn chế repository theo team/service.
- Bật authentication và TLS.
- Không cho anonymous push vào repository nội bộ.
- Bảo vệ robot account và deploy token.
- Audit thao tác tag, manifest và delete.

### 17.2. Immutable tag và digest

Bật tag immutability nếu registry hỗ trợ. Release deployment nên tham chiếu digest. Không dùng tag như stable hoặc latest làm bằng chứng bất biến.

### 17.3. Promotion

Promote cùng digest từ build sang staging rồi production. Mỗi môi trường có policy approval riêng nhưng artifact không bị rebuild hoặc thay đổi ngầm.

### 17.4. Retention và deletion

Quản lý retention theo release, rollback và compliance. Không xóa image cần thiết cho incident response hoặc rollback khi chưa có bản thay thế đã xác minh. Xóa artifact cũ cần audit và scope.

## 18. Reproducibility, provenance và release governance

### 18.1. Reproducible build

Cố định base digest, dependency, builder version, locale, timezone và build parameter khi có thể. Hạn chế tải dependency mutable và timestamp không cần thiết. Ghi lại nguồn đầu vào.

### 18.2. Build manifest

Mỗi release nên có metadata:

- Source commit và repository.
- Dockerfile/build definition digest.
- Base image digest.
- Dependency lockfile digest.
- Builder/tool version.
- Build run ID và identity.
- Output image digest.
- SBOM, provenance và signature reference.
- Scan/policy result.
- Approval và promotion event.

### 18.3. Release approval

Production release cần policy rõ: ai được approve, artifact nào, environment nào và thời hạn nào. Approval gắn với digest và evidence cụ thể; không phê duyệt một tag có thể thay đổi.

### 18.4. Rollback

Giữ image digest đã biết là tốt và provenance đi kèm. Rollback phải xác minh image vẫn được tin cậy và tương thích với schema/data hiện tại. Không rollback bằng cách pull tag cũ không xác minh.

## 19. Logging, monitoring và incident response

### 19.1. Sự kiện cần ghi

- Source commit, repository và workflow run.
- Actor, runner identity và builder version.
- Base image và dependency digest.
- Secret access event (không ghi giá trị).
- Build start/end, status và artifact digest.
- Cache source/namespace và restore event.
- Scan, SBOM, provenance và signature result.
- Registry push, tag update, delete và promotion.
- Policy exception và approval.
- Deployment digest và runtime observation.

### 19.2. Dấu hiệu cần cảnh báo

- Build runner chạy privileged hoặc có Docker socket ngoài policy.
- Pull request không tin cậy nhận secret.
- Base image hoặc dependency source thay đổi bất thường.
- Cache được chia sẻ giữa trust boundary.
- Image được push bằng identity không thuộc release pipeline.
- Tag production bị ghi đè.
- Artifact thiếu SBOM/provenance/signature.
- Build output chứa secret.
- Production deploy digest khác artifact đã scan.
- Workflow hoặc branch protection bị thay đổi.

### 19.3. Ứng phó khi image bị nghi compromise

1. Xác định image digest, tag, repository và deployment đang sử dụng.
2. Dừng promotion/deploy image liên quan.
3. Bảo toàn build log đã redacted, provenance, SBOM và registry audit.
4. Xác định source commit, workflow, runner và dependency đầu vào.
5. Thu hồi secret/token có thể đã truy cập bởi job.
6. Kiểm tra cache, intermediate artifact và image layer.
7. Rebuild từ source/base/dependency đã xác minh trong runner sạch.
8. Ký và phát hành digest mới theo policy.
9. Xác định workload đã chạy image nghi compromise và đánh giá tác động.
10. Thu hồi tag/digest khỏi kênh deploy theo quy trình, giữ evidence cần thiết.
11. Sửa pipeline, runner isolation hoặc registry policy gây ra sự cố.
12. Xác minh deployment chỉ dùng digest đã được phê duyệt.

## 20. Kiểm thử Container build có phạm vi

Kiểm thử cần xác định repository, workflow, builder, registry, image và môi trường. Dùng secret giả và artifact thử nghiệm; không cố tình làm lộ credential production hoặc thay đổi image production ngoài kế hoạch.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Build context | .env, key, log hoặc file local nằm trong context | Bị loại hoặc build bị chặn |
| Dockerfile | Instruction tải/chạy script không xác minh | Bị review hoặc policy chặn |
| Base image | Tag mutable hoặc digest không được duyệt | Build release bị chặn |
| Dependency | Lockfile/source package thay đổi | Diff được review và integrity xác minh |
| Secret | Build cần private package credential | Secret mount tạm, không vào layer/log |
| Layer | Secret giả được đưa vào layer | Scanner phát hiện; không promote |
| Multi-stage | Compiler/test artifact không cần ở runtime | Không xuất hiện trong final image |
| Runner | Job không tin cậy truy cập host socket/secret | Bị ngăn |
| Pull request | Fork workflow yêu cầu production secret | Không được cấp |
| Cache | Untrusted job ghi cache release | Bị tách hoặc từ chối |
| Network | Build truy cập destination ngoài allowlist | Bị chặn |
| User/permission | Runtime image chạy root ngoài policy | Policy gate cảnh báo/chặn |
| SBOM | Image thiếu inventory dependency | Release không đạt baseline |
| Provenance | Source/builder không thuộc trust policy | Attestation không được chấp nhận |
| Signing | Image chưa ký hoặc signer không tin | Không được deploy |
| Registry | Tag release bị overwrite | Bị chặn/audit cảnh báo |
| Promotion | Staging và production dùng digest khác | Promotion bị từ chối |
| Vulnerability | Finding vượt policy | Không promote hoặc cần exception |
| Reproducibility | Build cùng source tạo input/output bất ngờ khác | Có bằng chứng để điều tra |
| Incident | Image bị thu hồi | Deploy pipeline từ chối digest đó |

### 20.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thay Dockerfile, build context hoặc .dockerignore.
- Thay base image, runtime, package manager hoặc builder.
- Thay dependency lockfile hoặc registry.
- Thay secret provider hoặc build secret mechanism.
- Thay CI runner, workflow permission hoặc trigger.
- Thay cache backend hoặc cache namespace.
- Thay registry, tag policy, signing key hoặc provenance.
- Thay scan policy hoặc deployment verification.
- Thay platform/architecture hoặc multi-stage output.

Mỗi phát hiện cần gắn repository, commit, workflow, runner, image digest, dependency, policy, bằng chứng và kết quả xác minh lại.

## 21. Ví dụ: build image cho dịch vụ API

Một nhóm phát triển API cần build image từ repository, tải private package, chạy test và publish image để triển khai lên Kubernetes.

### 21.1. Thiết kế có rủi ro

- Build context là toàn bộ thư mục workstation, có .env.
- Dockerfile dùng base image tag mutable.
- Private package token được truyền qua ARG.
- Build runner dùng privileged mode và mount Docker socket host.
- Pull request từ fork chạy workflow có quyền đọc secret.
- Cache được dùng chung giữa PR và release.
- Image cuối chứa compiler, source test và package manager.
- Image được deploy bằng tag latest.
- Không có SBOM, provenance hoặc chữ ký.

Một pull request hoặc dependency bị kiểm soát có thể làm lộ token, thay image hoặc tạo artifact không đáng tin.

### 21.2. Thiết kế an toàn hơn

- Checkout commit đã xác định và giới hạn build context bằng .dockerignore.
- Dùng base image đã duyệt, pin digest và cập nhật theo lịch.
- Dùng lockfile và package registry được quản lý.
- Cấp package token tạm qua secret mount cho đúng build step.
- Tách workflow PR không tin cậy khỏi release workflow có secret.
- Dùng ephemeral/rootless builder phù hợp và không mount host Docker socket.
- Tách cache theo trust level.
- Multi-stage build chỉ copy runtime artifact cần thiết.
- Chạy final image bằng non-root user.
- Tạo SBOM, provenance và ký digest.
- Scan và policy gate trước promotion.
- Promote cùng digest qua staging và production.
- Deployment xác minh signature/provenance và dùng digest.

### 21.3. Luồng tham khảo

~~~text
Protected source commit
         |
         v
Context + secret scan
         |
         v
Isolated builder
         |
         +--> Approved base image digest
         +--> Locked dependencies
         +--> Ephemeral build secret
         |
         v
Multi-stage final image
         |
         v
Image scan + SBOM + provenance
         |
         v
Sign image digest
         |
         v
Trusted registry
         |
         v
Verify + promote same digest
         |
         v
Deployment
~~~

### 21.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Source | Protected branch, review Dockerfile/workflow |
| Context | .dockerignore, secret scan và clean checkout |
| Dependency | Lockfile, registry và digest/integrity |
| Secret | Ephemeral secret mount, scope và rotation |
| Runner | Ephemeral/rootless isolation, no host socket |
| Image | Multi-stage, minimal runtime, non-root |
| Evidence | SBOM, provenance, signature và scan |
| Registry | RBAC, immutable tag và audit |
| Release | Approval, digest verification và promotion |

## 22. Sai lầm thường gặp

- **Chỉ scan image cuối:** bỏ sót secret trong build log, cache hoặc intermediate artifact.
- **Dùng .dockerignore như biện pháp duy nhất:** secret vẫn có thể đi vào qua source, ARG, ENV hoặc command.
- **Truyền secret qua ARG/ENV:** có thể để lại dấu vết trong metadata hoặc layer.
- **Xóa secret ở layer sau:** không xóa bản sao ở layer trước.
- **Dùng latest:** nội dung base image có thể thay đổi ngoài kiểm soát.
- **Pin digest nhưng không cập nhật:** giữ lại lỗ hổng đã biết.
- **Build từ workstation:** context có thể chứa file local không được review.
- **Chạy PR không tin cậy với secret:** mở đường lấy credential pipeline.
- **Dùng Docker socket host:** trao quyền điều khiển daemon/host cho build job.
- **Chia sẻ cache không phân biệt trust:** cho phép cache poisoning hoặc lộ dữ liệu.
- **Build và runtime cùng một stage:** đưa tool và dependency dư vào production.
- **Chỉ dựa vào tag registry:** tag có thể bị ghi đè sau scan.
- **Coi SBOM là chứng nhận an toàn:** SBOM chỉ inventory thành phần.
- **Coi scan pass là đủ:** scanner có giới hạn và không chứng minh provenance.
- **Không xác minh image lúc deploy:** production có thể chạy digest khác artifact đã duyệt.
- **Không bảo vệ signing key:** attacker có thể ký artifact giả.
- **Không kiểm tra multi-architecture:** manifest có thể trỏ tới image khác theo platform.

## 23. Checklist rà soát Container build

- [ ] Dockerfile, build workflow, runner, builder và registry được inventory.
- [ ] Build context chỉ chứa file cần thiết và .dockerignore được review.
- [ ] Không có .env, private key, credential, backup hoặc dữ liệu nhạy cảm trong context.
- [ ] Base image đến từ publisher/registry được phê duyệt và pin digest.
- [ ] Base image có owner, version, support lifecycle và quy trình update.
- [ ] Dependency được lock/pin và lấy từ package source được quản lý.
- [ ] Native/OS dependency được inventory và scan.
- [ ] Dockerfile instruction, script và remote download được review.
- [ ] Secret không truyền qua ARG/ENV hoặc command line.
- [ ] Build secret được cấp tạm, scope theo job và không ghi vào layer/cache/log.
- [ ] Build runner được cô lập, ưu tiên ephemeral/rootless khi phù hợp.
- [ ] Build job không tin cậy không có production secret hoặc privileged host access.
- [ ] Docker socket, hostPath và metadata endpoint được bảo vệ.
- [ ] Cache tách theo repository/branch/trust level và có access control.
- [ ] Multi-stage build giảm compiler/tool và file không cần trong runtime image.
- [ ] Runtime image dùng non-root user và filesystem permission phù hợp.
- [ ] Image không chứa secret, test data, debug tool hoặc artifact dư.
- [ ] SBOM gắn với image digest và bao phủ OS/application dependency.
- [ ] Provenance xác định source, builder và build parameter đáng tin.
- [ ] Image digest được ký và chữ ký được xác minh trước deploy.
- [ ] Registry có RBAC, TLS, audit và tag immutability phù hợp.
- [ ] Staging/production promote cùng digest đã scan và approve.
- [ ] Policy gate có exception owner, scope và expiry.
- [ ] Log/attestation không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Có quy trình revoke credential, quarantine image và rebuild khi compromise.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Container build là điểm kiểm soát quan trọng của software supply chain vì nó biến source, dependency và cấu hình thành artifact sẽ chạy trong môi trường thật. Bảo vệ cần bao phủ build context, Dockerfile, base image, package registry, secret, cache, runner, artifact registry và release pipeline. Multi-stage build, non-root runtime và image tối giản giảm thành phần dư; isolation, workload identity và secret mount giảm quyền của build job; SBOM, provenance, signature và digest verification giúp truy vết và xác minh artifact. Khi cùng một image digest được kiểm tra rồi promote qua các môi trường, tổ chức giảm nguy cơ source hoặc build pipeline bị can thiệp và phát tán image không đáng tin.

