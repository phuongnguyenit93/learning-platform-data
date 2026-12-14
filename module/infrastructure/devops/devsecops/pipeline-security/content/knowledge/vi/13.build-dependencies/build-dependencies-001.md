# Nguồn tải phụ thuộc là một phần ranh giới tin cậy

## Vì sao nguồn tải quyết định độ tin cậy của bản dựng

Một bản dựng phần mềm hiếm khi chỉ sử dụng mã nằm trong repository của ứng dụng. Trong quá trình build, package manager tải thư viện trực tiếp và bắc cầu; công cụ build tải plugin; workflow gọi action hoặc reusable workflow; container build dùng image nền; script bootstrap có thể tải binary; và compiler có thể tự tải thêm thành phần. Mỗi nguồn tải đều có khả năng đưa mã hoặc dữ liệu có ảnh hưởng đến artifact cuối cùng.

Vì vậy, nguồn tải phụ thuộc là một ranh giới tin cậy của pipeline CI/CD. Nếu một dependency được lấy từ registry không được phê duyệt, một mirror bị đầu độc, một repository Git không được xác minh hoặc một URL mutable, pipeline có thể thực thi mã ngoài dự kiến dù source code của ứng dụng không thay đổi. HTTPS bảo vệ kênh truyền đến endpoint, nhưng không chứng minh package tại endpoint an toàn, đúng nhà phát hành hoặc đúng nội dung đã được review.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần quản lý nguồn tải như một phần của chính sách bảo vệ mã nguồn, runner, dependency, secret và artifact. Pipeline phải biết dependency nào được phép đến từ registry nào, phiên bản và nội dung nào được chọn, ai có quyền publish, cách xác minh tính toàn vẹn và cách ngăn cache hoặc proxy làm thay đổi dữ liệu. Khi không thể xác minh nguồn hoặc nội dung, build cần dừng trước khi thực thi dependency hoặc phát hành artifact.

Sau bài học này, người đọc có thể:

- Phân loại nguồn tải dependency và các thành phần build theo ranh giới tin cậy.
- Phân biệt registry, proxy, mirror, repository Git, URL trực tiếp và cache.
- Thiết kế allowlist nguồn theo hệ sinh thái và namespace.
- Dùng version pinning, lockfile, digest, checksum và chữ ký đúng mục đích.
- Kiểm soát dependency trực tiếp, bắc cầu, plugin, action, toolchain và image nền.
- Hạn chế truy cập mạng của runner và phát hiện nguồn tải ngoài policy.
- Xây dựng quy trình review, cập nhật, lưu bằng chứng và ứng phó khi nguồn dependency bị xâm phạm.

## 1. Những gì được xem là build dependency?

Dependency của bản dựng rộng hơn thư viện mà mã ứng dụng import. Bất kỳ thành phần nào có thể ảnh hưởng đến quá trình tạo artifact đều cần được đưa vào inventory và threat model.

| Nhóm thành phần | Ví dụ | Rủi ro nếu nguồn không đáng tin |
|---|---|---|
| Dependency trực tiếp | Thư viện được khai báo trong manifest | Mã độc chạy khi import, build hoặc runtime |
| Dependency bắc cầu | Thư viện được dependency khác kéo vào | Thay đổi gián tiếp khó được reviewer nhận ra |
| Build plugin | Plugin Gradle/Maven, compiler extension, bundler plugin | Thực thi mã trong quá trình build |
| Package manager/tool | npm, pip, Maven, NuGet, Cargo, Go toolchain | Resolver hoặc installer có thể tải và chạy mã |
| CI action/workflow | Action, reusable workflow, task extension | Có thể đọc token, thay đổi workspace hoặc tạo artifact |
| Container image | Image build, service container, tool container | Môi trường build và binary nền có thể bị thay thế |
| Compiler/toolchain | Compiler, linker, SDK, JDK, Node, Python | Thay đổi output hoặc chèn mã vào artifact |
| Script bootstrap | Script cài công cụ, tải binary, cài certificate | Có thể tải nội dung mutable và thực thi trực tiếp |
| Git submodule/source dependency | Repository con, Git tag hoặc commit | Nguồn có thể bị đổi, xóa hoặc chuyển owner |
| OS package | Package hệ điều hành, system library | Có thể ảnh hưởng toolchain và môi trường runtime |
| Cache | Package cache, build cache, action cache | Nội dung cũ hoặc bị đầu độc được tái sử dụng |

Một dependency có thể không xuất hiện trong manifest ứng dụng nhưng vẫn ảnh hưởng bản dựng. Ví dụ, action checkout, compiler container, plugin kiểm tra mã, script tạo SBOM và image dùng trong integration test đều là thành phần của chuỗi cung ứng build.

### Dependency trực tiếp và bắc cầu

Dependency trực tiếp được nhóm khai báo có chủ đích. Dependency bắc cầu được resolver chọn thông qua dependency khác. Một package trực tiếp có thể kéo theo hàng chục package bắc cầu, và mỗi package có thể đến từ nguồn hoặc namespace khác nhau.

Inventory cần thể hiện tối thiểu:

- Tên package và hệ sinh thái.
- Phiên bản hoặc revision được chọn.
- Nguồn registry/repository thực tế.
- Digest hoặc checksum nếu có.
- Quan hệ trực tiếp/bắc cầu.
- Chủ sở hữu và mục đích sử dụng.
- License, trạng thái bảo trì và thông tin lỗ hổng.
- Bằng chứng chữ ký/provenance nếu hệ sinh thái hỗ trợ.

Không nên chỉ kiểm tra manifest. Cần kiểm tra lockfile, dependency graph hoặc SBOM được tạo từ build thực tế để xác nhận resolver đã lấy đúng những gì được dự kiến.

## 2. Registry, proxy, mirror và repository nguồn

### Registry

Registry là dịch vụ lưu trữ và phân phối package. Ví dụ có thể là registry công cộng, registry riêng của tổ chức hoặc registry tích hợp với nền tảng phát triển. Registry quản lý tên package, namespace, version, metadata và nội dung archive.

Các câu hỏi cần trả lời:

- Ai có quyền publish, xóa, unpublish hoặc thay metadata?
- Registry có cho ghi đè cùng version hoặc tag không?
- Namespace nội bộ có được giữ chỗ và giới hạn nguồn không?
- Có audit log cho publish, delete, retag và thay đổi quyền không?
- Nội dung được xác minh bằng digest/chữ ký như thế nào?
- Có retention, replication và quy trình thu hồi package độc hại không?

Registry nội bộ có thể giảm phụ thuộc vào nguồn công cộng, nhưng không tự động đáng tin. Tài khoản quản trị, token publish, mirror upstream, cache và cấu hình truy cập của registry nội bộ đều cần bảo vệ.

### Proxy và mirror

Proxy package thường chuyển tiếp yêu cầu đến upstream, có thể cache nội dung và áp dụng chính sách. Mirror lưu bản sao package từ một nguồn khác để cải thiện độ sẵn sàng hoặc hiệu năng.

Rủi ro thường gặp:

- Proxy cho phép tải từ upstream bất kỳ thay vì danh sách đã phê duyệt.
- Mirror đồng bộ metadata và nội dung không nhất quán.
- Cache trả nội dung cũ hoặc đã bị thay thế.
- Cấu hình fallback khiến package nội bộ được lấy từ registry công cộng.
- Tài khoản quản trị proxy/mirror có thể thay đổi upstream hoặc bỏ qua policy.
- Log không lưu nguồn upstream thực tế và digest đã phân phối.

Proxy/mirror cần ghi lại nguồn upstream, thời điểm đồng bộ, package/version và digest. Với build phát hành, resolver nên xác minh nội dung nhận được khớp với lockfile hoặc digest đã được review, kể cả khi package được tải qua proxy.

### Repository Git và URL trực tiếp

Một số dependency được khai báo bằng Git URL, branch, tag hoặc commit. Một số build script tải binary hoặc archive trực tiếp từ URL. Các nguồn này có thể bỏ qua chính sách registry và lockfile của package manager.

Rủi ro:

- Branch hoặc tag có thể di chuyển sang commit khác.
- Repository có thể đổi owner, bị xóa hoặc bị chiếm quyền.
- URL trỏ đến bản phát hành mutable hoặc file bị thay thế.
- Redirect dẫn sang host khác ngoài dự kiến.
- Script tải binary rồi chạy mà không xác minh checksum/chữ ký.
- Git submodule hoặc nested repository kéo thêm nguồn không được review.

Ưu tiên commit SHA hoặc digest bất biến, kiểm tra repository owner, xác minh chữ ký/tag nếu có và lưu nguồn tải trong lockfile hoặc manifest được quản lý. Với URL trực tiếp, yêu cầu host allowlist, TLS, checksum/chữ ký và review thay đổi URL.

## 3. Nguồn tải là một ranh giới tin cậy

Luồng tải dependency có thể mô tả như sau:

```mermaid
flowchart LR
    A[Manifest and lockfile] --> B[Package manager / build tool]
    B --> C[Approved registry or proxy]
    C --> D[Package bytes and metadata]
    D --> E[Integrity and signature verification]
    E --> F[Isolated build runner]
    F --> G[Build artifact]
    H[Source allowlist and policy] --> B
    I[Audit and digest records] --> E
    J[Cache] --> B
```

Mỗi bước là một điểm có thể thay đổi dữ liệu:

1. Manifest có thể chỉ định package, version, registry hoặc URL.
2. Resolver quyết định nguồn thực tế và dependency graph.
3. Registry/proxy trả metadata và byte của package.
4. Package manager kiểm tra hash hoặc chữ ký theo cơ chế của hệ sinh thái.
5. Runner giải nén, cài đặt hoặc thực thi script.
6. Build tool sử dụng dependency để tạo artifact.
7. Artifact được lưu và chuyển sang các security gate tiếp theo.

Không nên coi việc manifest ghi đúng version là bằng chứng nguồn tải đúng. Resolver có thể chọn registry khác, metadata có thể bị thay đổi hoặc version có thể bị ghi đè. Cần xác minh cả **nguồn** và **nội dung**.

### Trust boundary theo từng nguồn

Một nguồn được phê duyệt cho package công khai không nhất thiết được phép phân phối package nội bộ. Một registry có quyền publish không nhất thiết được phép cấp dependency cho job production. Một mirror dùng cho build thử nghiệm có thể không phù hợp với release.

Phân vùng nguồn nên cân nhắc:

- Registry package nội bộ.
- Registry công cộng được proxy qua cổng kiểm soát.
- Registry phát hành artifact của tổ chức.
- Repository Git được phê duyệt.
- Kho toolchain và image nền.
- Cache theo trust class.
- URL bên ngoài chỉ được dùng theo ngoại lệ có review.

## 4. Allowlist nguồn và quy tắc namespace

Allowlist xác định nguồn nào được phép phân phối dependency cho một nhóm dự án hoặc package. Nó cần được thực thi ở resolver, proxy, network hoặc policy gate; một tài liệu liệt kê nguồn không tự chặn được tải.

### Allowlist theo hệ sinh thái

| Hệ sinh thái | Nguồn cần kiểm soát | Cơ chế cần rà soát |
|---|---|---|
| npm | Registry mặc định, scope registry, tarball URL | .npmrc, scope mapping, lockfile resolved/integrity |
| Python | Index chính, extra index, direct URL, wheel/source distribution | pip configuration, index policy, hash checking |
| Maven/Gradle | Repository declaration, plugin portal, repository order | settings/repository policy, dependency locking, verification metadata |
| NuGet | Package sources, source mapping | NuGet.Config, package source mapping, lock file |
| Cargo | Registry, Git dependency, source replacement | Cargo config, Cargo.lock, checksum |
| Go | Module proxy, checksum database, direct VCS | GOPROXY, GOSUMDB, go.sum, module version |
| Container | Registry, image tag/digest, base image | Registry allowlist, digest pinning, signature policy |
| GitHub Actions | Marketplace action, reusable workflow, Git repository | Repository allowlist, commit SHA pinning, workflow review |

Tên cấu hình và khả năng thực thi thay đổi theo phiên bản công cụ. Cần kiểm tra cấu hình thực tế mà runner sử dụng, bao gồm biến môi trường, file config trong home directory, command-line option và file cấu hình được repository cung cấp.

### Namespace nội bộ

Nếu tổ chức có package nội bộ, hãy dùng namespace/scope riêng và gắn namespace đó với registry nội bộ được phê duyệt. Không dựa vào việc package nội bộ “thường được tìm thấy trước” trong danh sách nhiều registry.

Ví dụ:

- Package thuộc scope `@company/*` chỉ được resolve từ registry nội bộ.
- Package công khai chỉ được lấy qua proxy đã kiểm tra.
- Không cho phép fallback sang registry công cộng khi registry nội bộ không tìm thấy package thuộc namespace nội bộ.
- Package có tên trùng hoặc gần giống package nội bộ phải được xử lý theo policy rõ ràng.
- Quyền publish namespace nội bộ chỉ cấp cho maintainer hoặc pipeline phát hành được phê duyệt.

### Dependency confusion

Dependency confusion xảy ra khi resolver lấy package nội bộ từ registry công cộng hoặc nguồn không được dự định. Điều này có thể xảy ra do source precedence, scope mapping hoặc fallback không chặt.

Kiểm soát:

- Khóa namespace nội bộ vào registry nội bộ.
- Dùng source mapping hoặc package source policy theo khả năng của package manager.
- Không cấu hình nhiều registry theo thứ tự ngầm định cho cùng namespace.
- Ghi lại registry thực tế được dùng cho mỗi package.
- Test trường hợp package nội bộ không tồn tại trong registry nội bộ; build phải fail thay vì lấy package công cộng cùng tên.
- Duy trì danh sách package nội bộ và owner để phát hiện tên chưa được đăng ký hoặc package mới bất thường.

## 5. Pinning phiên bản và tính bất biến

Version pinning giới hạn phiên bản dependency được resolver chọn. Nhưng version string không phải lúc nào cũng bảo đảm nội dung bất biến.

Ví dụ:

- Range version như `^2.4` hoặc `>=1.0` cho phép resolver chọn phiên bản khác trong các lần build.
- Tag như `latest`, `stable` hoặc branch như `main` có thể thay đổi.
- Package registry có thể cho phép ghi đè hoặc tái tạo cùng version.
- Git tag có thể bị di chuyển nếu repository không bảo vệ tag.
- Container tag có thể trỏ đến digest khác sau khi được cập nhật.

Đối với build phát hành, ưu tiên version chính xác, commit SHA hoặc digest bất biến. Nếu hệ sinh thái hỗ trợ, dùng lockfile để ghi lại dependency graph và checksum. Với container, tham chiếu image bằng digest khi cần bảo đảm nội dung cụ thể.

### Pinning theo mức độ

| Mức pin | Ví dụ | Bảo đảm và giới hạn |
|---|---|---|
| Version range | 2.x hoặc >=2.0 | Linh hoạt nhưng resolver có thể chọn nội dung mới |
| Exact version | 2.4.1 | Chọn version cụ thể; registry vẫn cần chống ghi đè |
| Commit/tag | Git tag v2.4.1 | Tag có thể di chuyển nếu không được bảo vệ |
| Commit SHA | Git commit hash | Định danh revision cụ thể; vẫn cần xác minh repository nguồn |
| Digest/hash | SHA-256/SHA-512 | Định danh byte; không tự chứng minh nguồn hoặc an toàn |
| Chữ ký | Signature của publisher/builder | Xác minh danh tính khóa ký và tính toàn vẹn; không chứng minh publisher không bị xâm phạm |

Pinning cần đi cùng quy trình cập nhật. Không nên khóa dependency vĩnh viễn rồi bỏ qua bản vá bảo mật. Thay đổi phiên bản cần được tạo thành pull request có review, cập nhật lockfile, chạy test và quét bảo mật.

## 6. Lockfile, checksum và integrity verification

Lockfile ghi lại phiên bản và thường cả dependency graph đã được resolver chọn. Một số lockfile lưu nguồn tải, checksum hoặc integrity hash. Nó giúp build tái tạo lựa chọn dependency và phát hiện nội dung khác với nội dung đã khóa.

Lockfile không tự bảo đảm:

- Nguồn registry đáng tin.
- Người tạo lockfile không bị xâm nhập.
- Dependency không có mã độc.
- Tất cả công cụ build đều được pin.
- Không có script tải dependency ngoài package manager.
- Lockfile không bị sửa cùng với manifest trong một pull request.

Quy tắc quản lý lockfile:

- Commit lockfile vào repository khi hệ sinh thái và loại dự án hỗ trợ.
- Review mọi thay đổi lockfile cùng manifest.
- Không tự động cập nhật lockfile để làm build xanh khi hash không khớp.
- Kiểm tra source URL và resolved registry trong lockfile.
- Dùng chế độ frozen/locked khi build phát hành để không tự giải quyết dependency mới.
- Xác minh integrity hash theo cơ chế của package manager.
- Ghi nhận version package manager và toolchain vì cách resolve có thể thay đổi theo phiên bản.
- Nếu lockfile không hỗ trợ hash hoặc source pinning, bổ sung kiểm soát ở proxy hoặc quy trình xác minh riêng.

### Hash và chữ ký không giống nhau

Hash/digest xác nhận byte nhận được khớp với giá trị kỳ vọng. Nếu attacker thay package nhưng không thể thay giá trị hash đã được review, integrity check sẽ phát hiện. Tuy nhiên, nếu attacker sửa cả package lẫn lockfile trong cùng thay đổi được chấp nhận, hash mới vẫn có thể khớp.

Chữ ký gắn nội dung hoặc metadata với khóa/danh tính ký. Verifier cần kiểm tra khóa thuộc publisher/builder được tin cậy và chữ ký bao phủ đúng nội dung. Chữ ký không chứng minh package không có lỗ hổng hoặc khóa không bị đánh cắp.

Một chuỗi kiểm tra mạnh hơn gồm: nguồn được allowlist, version/revision được pin, digest được xác minh, chữ ký được xác thực theo signer policy, provenance được kiểm tra và package được scan trước khi đưa vào build phát hành.

## 7. Kiểm soát dependency bắc cầu và script cài đặt

Dependency bắc cầu có thể thay đổi mà developer không trực tiếp sửa manifest. Một package có thể thêm dependency mới, đổi version hoặc thêm script cài đặt trong bản phát hành tiếp theo.

Cần kiểm soát:

- Sinh dependency graph/SBOM từ lockfile và build thực tế.
- Review thay đổi dependency bắc cầu khi cập nhật package trực tiếp.
- Theo dõi package mới xuất hiện trong graph và nguồn của chúng.
- Dùng policy về package mới, namespace, license, maintainer và trạng thái bảo trì.
- Quét lỗ hổng và malware theo mức rủi ro.
- Hạn chế hoặc kiểm soát lifecycle/install scripts.
- Chạy installer trong runner cô lập, không có secret và quyền tối thiểu.
- Không để package manager script truy cập cloud metadata hoặc production network.
- Lưu package archive hoặc digest phục vụ điều tra khi cần.

Install script có thể thực thi trong quá trình cài dependency. Nếu runner có token hoặc secret, mã trong script có thể đọc và gửi chúng ra ngoài. Với package manager hỗ trợ chế độ bỏ qua script, có thể dùng trong giai đoạn kiểm tra và chỉ cho phép script cần thiết sau khi review. Không bật/tắt script một cách máy móc nếu build cần chúng; hãy đánh giá package nào cần thực thi và quyền của môi trường.

## 8. Kiểm soát plugin, action và toolchain

### Build plugin

Plugin có thể chạy với quyền của build process và truy cập workspace, biến môi trường, file cấu hình hoặc network. Cần pin version, kiểm tra repository nguồn, chữ ký hoặc checksum, review thay đổi plugin và hạn chế plugin không cần thiết.

### CI action và reusable workflow

Action hoặc reusable workflow có thể truy cập token CI, secret và artifact theo permission của job. Pin action theo commit SHA khi có thể; review thay đổi và permission; giới hạn GITHUB_TOKEN hoặc token tương đương ở cấp job; không dùng action từ repository không rõ owner cho job có quyền ghi hoặc deploy.

Một tag version dễ đọc không nhất thiết bất biến. Nếu nền tảng hỗ trợ, dùng commit SHA và cập nhật có kiểm soát qua pull request. Với action composite hoặc script tải từ URL, kiểm tra cả dependency bên trong action.

### Compiler, SDK và base image

Toolchain có thể ảnh hưởng đến bytecode, binary, package metadata và security properties. Pin compiler/SDK version, image digest và build environment. Ghi nhận toolchain trong provenance; quét image; kiểm tra nguồn tải và chữ ký.

Không chỉ pin ứng dụng. Một build có thể thay đổi dù source commit không đổi nếu compiler image, system package, build plugin hoặc action được cập nhật.

### Script bootstrap và binary tải trực tiếp

Tránh mô hình tải script từ URL mutable rồi thực thi ngay. Nếu cần bootstrap:

- Dùng URL host allowlist.
- Pin version và digest.
- Xác minh chữ ký nếu publisher cung cấp.
- Lưu script trong repository hoặc artifact store được quản lý khi phù hợp.
- Review nội dung script và quyền cần thiết.
- Chạy trong runner sạch, không có secret không liên quan.
- Ghi lại nguồn, digest và thời điểm tải.

## 9. Proxy và mirror có kiểm soát

Proxy là điểm thực thi policy tốt vì có thể tập trung xác thực nguồn, cache, log và từ chối package không được phép. Tuy nhiên, proxy trở thành một thành phần có quyền cao trong supply chain và cần được bảo vệ tương ứng.

Một proxy đáng tin nên:

- Chỉ cho phép upstream đã phê duyệt theo hệ sinh thái.
- Ràng buộc namespace nội bộ với registry nội bộ.
- Ghi lại upstream thực tế, package/version và digest.
- Hạn chế ai được thay đổi cấu hình, cache và quyền publish.
- Chống ghi đè package/version đã được promote.
- Có audit log cho thay đổi metadata, xóa và đồng bộ.
- Kiểm tra TLS và xác minh upstream theo policy.
- Có quy trình quarantine package bị nghi độc hại.
- Hỗ trợ retention và khôi phục có kiểm chứng.
- Không cho client bỏ qua proxy để tải trực tiếp từ Internet nếu policy yêu cầu mọi tải phải qua proxy.

### Promotion giữa các repository

Một mô hình có thể dùng là tách cache/proxy upstream và repository release nội bộ:

1. Dependency mới được tải vào vùng intake.
2. Metadata, checksum, chữ ký, license và lỗ hổng được kiểm tra.
3. Package được chấp nhận sẽ được promote sang repository nội bộ ổn định.
4. Build phát hành chỉ đọc từ repository đã được promote.
5. Package bị thu hồi được quarantine và không tiếp tục phân phối.

Promotion không thay thế việc kiểm tra package. Nó tạo một điểm phê duyệt và nguồn phân phối có thể kiểm toán.

## 10. Network egress của runner

Nếu package manager được cấu hình dùng proxy nhưng runner vẫn có Internet egress tự do, script có thể bỏ qua proxy bằng URL trực tiếp hoặc công cụ tải khác. Vì vậy, policy nguồn tải cần được thực thi ở network layer khi phù hợp.

- Chỉ cho runner truy cập registry, proxy, source host và dịch vụ build cần thiết.
- Tách egress theo trust class: PR, internal build, release và deploy.
- Chặn truy cập trực tiếp đến registry không được phê duyệt.
- Kiểm soát DNS, redirect và proxy bypass.
- Chặn cloud metadata endpoint với job không cần.
- Theo dõi domain mới, IP bất thường, DNS tunnel và lưu lượng upload.
- Giới hạn outbound theo protocol/port và destination.
- Ghi nhận ngoại lệ egress, owner, lý do và thời hạn.

Network allowlist cần được quản lý như policy có review. Một hostname có thể dùng nhiều IP hoặc CDN; một IP có thể phục vụ nhiều tenant. Khi có thể, kết hợp DNS/proxy logs với TLS identity và cấu hình registry. Không mở egress toàn Internet chỉ vì một dependency mới chưa rõ nguồn.

## 11. Cache không phải nguồn tải đáng tin mặc định

Cache tăng tốc build nhưng có thể giữ nội dung từ nguồn cũ, sai hoặc bị đầu độc. Cache có thể được chia sẻ qua repository, branch, workflow, runner hoặc trust class.

Các rủi ro:

- Cache key không bao gồm lockfile hoặc toolchain version.
- Job PR ghi cache mà job release đọc.
- Cache được restore từ prefix quá rộng.
- Cache chứa binary hoặc executable đã bị thay đổi.
- Runner persistent giữ cache cục bộ sau khi host bị xâm nhập.
- Mirror/proxy cache không đồng bộ với metadata upstream.

Biện pháp:

- Tách cache theo repository và trust class.
- Không cho job không tin cậy ghi cache mà job đặc quyền sử dụng.
- Đưa lockfile hash, OS/architecture, toolchain và input quan trọng vào cache key.
- Xác minh integrity trước khi dùng cache cho build phát hành.
- Chỉ cache dữ liệu có thể tái tạo; không cache credential hoặc private key.
- Đặt quyền ghi/xóa và retention rõ ràng.
- Ghi lại cache writer, reader và key.
- Quarantine cache khi phát hiện digest bất thường hoặc nguồn bị xâm phạm.
- Có khả năng build lại không dùng cache để phục vụ điều tra.

Không nên coi cache hit là bằng chứng dependency đã được xác minh. Khi build phát hành, nội dung lấy từ cache vẫn cần đáp ứng integrity policy giống nội dung tải trực tiếp.

## 12. Build tái lập và build có kiểm soát nguồn

Build tái lập (reproducible build) là khả năng tạo cùng output từ cùng source, dependency và môi trường được xác định. Nó giúp phát hiện thay đổi không giải thích được giữa các lần build. Tuy nhiên, tái lập không tự chứng minh dependency ban đầu an toàn; một dependency độc hại có thể tạo ra output độc hại một cách tái lập.

Các yếu tố cần pin hoặc ghi nhận:

- Commit SHA của source.
- Dependency graph và lockfile.
- Registry/repository nguồn thực tế.
- Digest package và image.
- Compiler, SDK, build plugin và action.
- OS, architecture, locale, timezone và biến môi trường ảnh hưởng output.
- Build flags, feature flags và script.
- Cache policy và trạng thái cache.
- Phiên bản build tool và package manager.

### Hermetic build

Hermetic build giới hạn build vào tập input được khai báo và kiểm soát. Build không tự ý tải dependency mới từ Internet trong lúc chạy; mọi input cần thiết được cung cấp từ nguồn đã xác minh. Điều này làm giảm rủi ro network egress và giúp tái tạo kết quả.

Một quy trình build có kiểm soát có thể:

1. Resolve dependency trong bước intake được phép truy cập registry.
2. Lưu package/digest vào store nội bộ hoặc artifact input đã xác minh.
3. Chuyển sang build runner không có egress Internet.
4. Build từ source, dependency và toolchain đã pin.
5. Ghi provenance liên kết input với artifact digest.
6. So sánh output hoặc metadata với build trước khi policy yêu cầu.

Không phải mọi dự án đều có thể hermetic hoàn toàn. Khi cần tải động, phải ghi rõ nguồn, giới hạn endpoint và xác minh digest. Mục tiêu là làm cho mọi input có thể quan sát và giải thích.

## 13. Quản lý cập nhật dependency

Không khóa dependency vĩnh viễn. Dependency cũ có thể chứa lỗ hổng, không còn được bảo trì hoặc mất hỗ trợ. Cập nhật cũng có thể đưa mã độc hoặc thay đổi nguồn.

Một quy trình cập nhật có kiểm soát:

1. Công cụ hoặc maintainer đề xuất version mới.
2. Kiểm tra nguồn, namespace, publisher và lịch sử phát hành.
3. Tạo thay đổi manifest và lockfile trong pull request.
4. Review dependency graph, nguồn registry và checksum thay đổi.
5. Chạy test, SCA, malware scan và policy gate.
6. Kiểm tra release note, breaking change, license và trạng thái bảo trì.
7. Merge sau khi review và required checks đạt.
8. Build lại từ commit đã review và xác minh digest/provenance.
9. Theo dõi advisory mới và có thể thu hồi version nếu upstream bị xâm phạm.

Dependency bot không thay thế review. Một bot có thể tự động tạo pull request, nhưng thay đổi nguồn, namespace, major version, Git URL hoặc script cài đặt cần được đánh giá theo mức rủi ro.

### Thay đổi cần review đặc biệt

- Thêm registry hoặc URL mới.
- Thêm package từ namespace chưa từng dùng.
- Thay package nội bộ bằng package công cộng hoặc ngược lại.
- Thay version pin bằng range.
- Xóa hoặc tái tạo lockfile.
- Thêm Git dependency, submodule hoặc binary tải trực tiếp.
- Thay plugin, action, reusable workflow, compiler hoặc base image.
- Thay proxy, mirror, source precedence hoặc cache policy.
- Thay checksum hoặc signature metadata.

## 14. Ví dụ policy nguồn tải

Ví dụ sau là **mã giả mô tả policy**, không phải cấu hình dùng trực tiếp cho một package manager:

```yaml
dependency_sources:
  internal_packages:
    namespaces:
      - "@company/*"
    registry: internal_registry
    fallback_to_public: false

  public_packages:
    registry: approved_proxy
    upstreams:
      - approved_public_registry
    direct_client_access: false

  git_dependencies:
    allowed_organizations:
      - company
    require:
      - immutable_commit_sha
      - reviewed_source_change

  toolchains:
    require:
      - approved_image_digest
      - pinned_tool_version
      - source_recorded

integrity:
  require_lockfile: true
  verify_hash_when_supported: true
  verify_signature_when_available: true
  reject_mutable_release_reference: true

build:
  network:
    dependency_intake: approved_sources_only
    build_phase: no_unapproved_egress
  cache:
    separate_trust_domains: true
    include_lockfile_hash: true
    untrusted_write_to_release_cache: false

audit:
  record:
    - package
    - version
    - source
    - digest
    - resolver
    - lockfile_revision
    - build_run_id
```

Policy chỉ có giá trị khi được chuyển thành enforcement tại package manager, proxy, network và CI gate. Nếu một bước build có thể dùng curl/wget hoặc công cụ khác để tải trực tiếp mà không bị kiểm soát, allowlist registry chưa bao phủ toàn bộ nguồn tải.

## 15. Ví dụ cấu hình package manager và lockfile

Các ví dụ dưới đây minh họa nguyên tắc, cần điều chỉnh theo hệ sinh thái và phiên bản công cụ thực tế.

### npm

Dùng scope registry cho package nội bộ và commit lockfile. Khi build CI, dùng chế độ cài đặt từ lockfile đã khóa để tránh tự thay đổi dependency graph. Kiểm tra trường resolved và integrity trong lockfile để xác nhận nguồn và nội dung.

```ini
@company:registry=https://packages.example.internal/npm/
registry=https://npm-proxy.example.internal/
always-auth=true
```

Không đặt token publish vào file config được commit. Credential đọc registry nên được cấp qua secret manager hoặc token job có scope read-only. Tách token publish khỏi job cài dependency.

### Python/pip

Dùng index nội bộ/proxy được phê duyệt và tránh cấu hình nhiều index không có source mapping rõ ràng cho package nội bộ. Khi phù hợp, yêu cầu hash checking cho dependency đã pin. Phân biệt wheel đã được build và source distribution có thể chạy build backend trong quá trình cài đặt.

```text
pip install --require-hashes -r requirements.txt
```

Chỉ dùng chế độ này khi requirements file chứa version pin và hash phù hợp cho mọi dependency được resolver cài. Không bỏ qua hash mismatch bằng cách tự cập nhật file mà chưa xác minh package.

### Go modules

Cấu hình proxy và checksum database theo policy tổ chức. Lockfile go.sum giúp xác minh module content đã được ghi nhận; GOPROXY và GOSUMDB ảnh hưởng nguồn tải và xác minh. Với module riêng, cấu hình private module pattern rõ ràng và kiểm soát quyền truy cập repository.

### Container image

Pin image nền theo digest thay vì chỉ tag mutable. Xác minh registry và chữ ký theo policy. Ghi digest của image build trong provenance để có thể tái tạo môi trường.

```text
FROM registry.example.internal/base/build-tools@sha256:<approved_digest>
```

Placeholder digest phải được thay bằng digest đã xác minh của image được phê duyệt. Không dùng digest tự chép từ một nguồn không xác thực.

## 16. Kiểm thử enforcement của nguồn tải

Cần kiểm thử rằng policy thực sự ngăn được nguồn ngoài allowlist. Một số test hữu ích:

| Test | Cách thực hiện trong môi trường thử nghiệm | Kết quả mong đợi |
|---|---|---|
| Registry không được phép | Thêm dependency trỏ đến registry ngoài allowlist | Resolver/proxy từ chối |
| Namespace nội bộ từ public | Làm package nội bộ không có ở registry nội bộ nhưng tồn tại ở registry công cộng thử nghiệm | Không fallback sang public |
| Version mutable | Tham chiếu tag hoặc branch có thể thay đổi trong build phát hành | Policy từ chối hoặc yêu cầu pin bất biến |
| Hash mismatch | Dùng fixture package có nội dung khác digest trong lockfile | Cài đặt thất bại |
| Signature không hợp lệ | Dùng package fixture ký bởi khóa không được tin cậy | Signature verification fail |
| URL redirect | Dùng URL thử nghiệm redirect đến host không allowlist | Request bị chặn |
| Cache cross-trust | Ghi cache bằng job untrusted rồi thử đọc từ release job | Không được phép |
| Direct network bypass | Thử tải từ host không được phép bằng công cụ khác package manager | Network/proxy policy chặn |
| Dependency bắc cầu mới | Cập nhật fixture package kéo thêm package ngoài policy | Gate từ chối |
| Lockfile thay đổi | Sửa nguồn hoặc hash mà không có review | Required check/review chặn |

Các test cần chạy trong sandbox, dùng package fixture và registry thử nghiệm. Không cố ý đưa package độc hại hoặc thay đổi nguồn production để kiểm tra. Test phải chứng minh cả resolver và network layer đều không cho bypass nếu policy yêu cầu kiểm soát tập trung.

## 17. Tình huống phân tích: package nội bộ bị lấy từ registry công cộng

Giả sử nhóm có thư viện nội bộ tên `@company/build-rules`. Package manager được cấu hình nhiều registry nhưng scope `@company` không được gắn chặt với registry nội bộ. Một lần thay đổi cấu hình làm resolver tìm package từ registry công cộng khi registry nội bộ không phản hồi.

Một package công khai cùng tên được phát hành với version cao hơn. Pipeline tải package đó, chạy install script trên runner và tiếp tục build. Job có token đọc registry và quyền truy cập mạng nội bộ, nên mã package có thể tìm cách lấy credential hoặc sửa artifact.

**Tài sản bị đe dọa:** dependency nội bộ, token registry, workspace build, artifact ứng dụng và các dịch vụ mà runner truy cập.

**Đường tấn công:** registry nội bộ lỗi hoặc không tìm thấy package → resolver fallback public → package cùng tên được chọn → install script chạy → artifact hoặc credential bị tác động → artifact được lưu mà không xác minh nguồn.

**Dấu hiệu cần tìm:** lockfile hoặc log resolver ghi registry công cộng; package metadata/repository khác dự kiến; digest thay đổi; install script mới; cache chứa package từ nguồn lạ; runner có network egress bất thường.

**Kiểm soát phòng ngừa:** khóa namespace nội bộ vào registry nội bộ; tắt fallback public; dùng proxy allowlist; lock version và integrity hash; review thay đổi lockfile; chạy installer trên runner không có secret; xác minh digest/provenance trước deploy.

**Ứng phó nếu đã xảy ra:** dừng build/release liên quan; quarantine package và cache; xác định pipeline run và artifact digest bị ảnh hưởng; thu hồi token có thể đã lộ; kiểm tra network/runner log; rebuild từ dependency đã xác minh trên runner sạch; xác định artifact đã được deploy ở đâu và xử lý theo incident process.

Không chỉ xóa package khỏi manifest. Artifact được tạo từ dependency sai có thể vẫn tồn tại trong registry hoặc môi trường chạy. Cần truy vết package/version/digest qua build và deployment.

## 18. Những giả định sai về nguồn tải

- **“HTTPS nghĩa là package an toàn.”** TLS bảo vệ kết nối; endpoint hoặc nội dung package vẫn có thể bị xâm phạm.
- **“Registry nội bộ luôn đáng tin.”** Registry nội bộ có tài khoản publish, proxy, mirror, cache và quản trị viên cần bảo vệ.
- **“Exact version là bất biến.”** Registry có thể cho ghi đè version nếu policy không chặn.
- **“Lockfile giải quyết mọi rủi ro.”** Lockfile không tự chứng minh nguồn, publisher hoặc nội dung an toàn.
- **“Hash khớp nghĩa là package an toàn.”** Hash chỉ so sánh byte với giá trị kỳ vọng; giá trị hash có thể bị thay cùng lockfile.
- **“Chữ ký nghĩa là publisher không bị xâm nhập.”** Chữ ký xác minh khóa/danh tính ký; khóa hoặc tài khoản phát hành vẫn có thể bị lạm dụng.
- **“Package manager là đường tải duy nhất.”** Script, action, plugin và tool có thể tải binary trực tiếp.
- **“Cache là dữ liệu đã được kiểm tra.”** Cache có thể đến từ job khác, key quá rộng hoặc nguồn đã bị đầu độc.
- **“Chỉ cần scan CVE.”** Package độc hại hoặc giả mạo có thể không có CVE.
- **“Build tái lập là build an toàn.”** Build có thể tái lập một dependency độc hại nếu input ban đầu không đáng tin.

## 19. Ứng phó khi nguồn dependency bị xâm phạm

Khi registry, publisher, proxy, mirror hoặc package bị nghi xâm phạm:

1. **Dừng nhận nguồn:** tạm chặn package/version/upstream liên quan và ngăn build mới tải nội dung đó.
2. **Giữ bằng chứng:** lưu package archive, metadata, digest, signature, upstream URL, cache record và audit log.
3. **Xác định phạm vi:** tìm repository, lockfile, build run, runner, artifact và môi trường đã tiêu thụ package.
4. **Cách ly cache:** quarantine cache/proxy object có thể chứa nội dung sai; không xóa bằng chứng trước khi thu thập.
5. **Thu hồi quyền:** revoke publisher token, registry credential, signing key hoặc service account bị ảnh hưởng.
6. **Kiểm tra runner:** tìm install script, process, file và network activity liên quan.
7. **Đánh giá artifact:** xác định digest được tạo từ dependency bị ảnh hưởng và nơi artifact đã được triển khai.
8. **Tái dựng:** build lại từ commit và dependency đã xác minh trên runner sạch, không dùng cache nghi vấn.
9. **Khôi phục:** chỉ promote artifact mới sau khi scan, provenance, signature và deployment gate pass.
10. **Cập nhật policy:** sửa allowlist, namespace mapping, proxy rule, lockfile review và cảnh báo.

Nếu upstream thông báo package bị thu hồi, cần đánh giá cả package đã được cache hoặc mirror trước thời điểm thu hồi. Việc package không còn xuất hiện ở registry công cộng không có nghĩa nội dung độc hại đã biến mất khỏi hệ thống nội bộ.

## 20. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Kiểm kê input build:** manifest, lockfile, dependency graph, plugin, action, toolchain, image, script và URL trực tiếp.
2. **Lập bản đồ nguồn:** registry, proxy, mirror, Git host, artifact store và cache; xác định owner và quyền publish.
3. **Phân vùng nguồn:** namespace nội bộ, public proxy, release registry, toolchain/image store và ngoại lệ.
4. **Khóa dependency:** version/revision, lockfile, checksum, digest và signature verification.
5. **Chặn đường tải ngoài policy:** package manager config, proxy enforcement và network egress.
6. **Tách cache:** trust domain, key theo lockfile/toolchain và quyền writer/reader.
7. **Bảo vệ installer:** runner cô lập, không có secret không cần thiết và hạn chế network.
8. **Tạo build có kiểm soát:** pin toolchain, ghi provenance và giảm tải động.
9. **Thêm test enforcement:** registry sai, fallback, hash mismatch, signature sai, URL redirect và cache cross-trust.
10. **Kiểm toán định kỳ:** rà soát package mới, nguồn mới, quyền publisher, proxy configuration và dependency drift.

Các chỉ số hữu ích gồm tỷ lệ dependency có nguồn được ghi nhận; tỷ lệ build phát hành dùng lockfile frozen; số lần resolver truy cập nguồn ngoài allowlist; số package nội bộ có namespace mapping; số cache cross-trust bị chặn; và thời gian thu hồi package bị xâm phạm.

## 21. Danh sách kiểm tra trước khi chấp nhận nguồn tải

- [ ] Đã kiểm kê dependency trực tiếp, bắc cầu, plugin, action, toolchain, image và script tải trực tiếp.
- [ ] Mỗi nguồn có owner, mục đích, registry/repository và quyền publish rõ ràng.
- [ ] Namespace nội bộ được gắn với registry nội bộ; không fallback public ngoài policy.
- [ ] Public dependency được lấy qua registry/proxy được phê duyệt.
- [ ] Git dependency dùng commit SHA hoặc revision bất biến và repository nguồn được xác minh.
- [ ] URL tải binary có host allowlist, version pin và checksum/chữ ký.
- [ ] Manifest và lockfile được review cùng nhau.
- [ ] Build phát hành dùng frozen/locked dependency resolution khi công cụ hỗ trợ.
- [ ] Hash/digest được xác minh và mismatch làm build fail.
- [ ] Chữ ký được kiểm tra theo signer policy khi có.
- [ ] Package manager, compiler, plugin, action và base image được pin.
- [ ] Install script chạy trên runner cô lập, không có secret không cần thiết.
- [ ] Proxy/mirror có audit log, retention, chống ghi đè và quy trình quarantine.
- [ ] Runner không thể bypass proxy hoặc tải trực tiếp nguồn ngoài policy.
- [ ] Cache được tách theo trust class và key gắn với lockfile/toolchain.
- [ ] Build phát hành có thể truy vết package source, version, digest và build run.
- [ ] SBOM/provenance phản ánh dependency được dùng trong build thực tế.
- [ ] Có test chứng minh registry sai, fallback, hash mismatch và direct network bypass bị chặn.
- [ ] Có quy trình thu hồi package, cache, credential và artifact khi upstream bị xâm phạm.

## Kết luận

Nguồn tải dependency quyết định thành phần nào được phép đi vào quá trình build. Registry, proxy, mirror, Git repository, URL trực tiếp, plugin, action, toolchain và cache đều nằm trong chuỗi tin cậy. Version pinning và lockfile giúp cố định lựa chọn; digest và chữ ký hỗ trợ xác minh nội dung và danh tính; allowlist và network policy giới hạn nguồn; proxy có kiểm soát tạo điểm thực thi và audit; runner cô lập giảm tác động khi dependency thực thi mã.

Một pipeline đáng tin cần biết package đến từ đâu, resolver đã chọn nguồn nào, nội dung nào được tải và ai có quyền thay đổi nguồn đó. Khi nguồn tải được review, pin, xác minh và kiểm toán trước khi dependency được thực thi, tổ chức giảm nguy cơ một thay đổi bên ngoài âm thầm đi vào artifact phát hành.
