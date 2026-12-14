# Kiểm tra nội dung thay đổi khi nâng cấp thành phần

Trong module **DEVSECOPS_PIPELINE_SECURITY**, nâng cấp thư viện, package, action, plugin, image hoặc công cụ build làm thay đổi đầu vào được thực thi trong pipeline. Một bản nâng cấp có thể sửa lỗi và lỗ hổng, nhưng cũng có thể thêm mã mới, thay đổi hành vi, mở rộng quyền, kéo thêm dependency hoặc thay đổi cách build và phát hành artifact. Vì vậy, quyết định nâng cấp cần dựa trên nội dung thay đổi thực tế và tác động của nó tới pipeline, không chỉ dựa vào số phiên bản hoặc mô tả phát hành.

Review thay đổi giúp xác định phần mã nào được thêm, sửa hoặc xóa; dependency nào được kéo theo; API và cấu hình nào thay đổi; script cài đặt hoặc build có hành vi mới không; và thành phần có cần quyền hoặc kết nối mạng mới hay không. Quy trình này phải liên kết phiên bản cũ với phiên bản mới bằng định danh chính xác, kiểm tra nguồn phát hành, đánh giá rủi ro và lưu quyết định trước khi đưa phiên bản mới vào build hoặc production.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định chính xác phiên bản cũ, phiên bản mới và nguồn thay đổi của thành phần.
- Đọc release notes, changelog, source diff, package contents, lockfile diff và SBOM diff để tìm thay đổi có ý nghĩa.
- Nhận diện thay đổi về mã thực thi, dependency bắc cầu, script cài đặt, API, quyền, network và cấu hình.
- Đánh giá rủi ro bảo mật, tương thích và vận hành theo mức độ ảnh hưởng của thành phần trong pipeline.
- Xây dựng quy trình nâng cấp có review, kiểm thử, phê duyệt, rollout và rollback.
- Lưu bằng chứng về thay đổi, người đánh giá, kết quả kiểm thử và phiên bản được chấp nhận.

## 1. Vì sao phải review nội dung thay đổi?

Nâng cấp phiên bản không chỉ là thay một con số trong manifest. Nó thay đổi mã hoặc dữ liệu mà pipeline tin cậy để build, test, ký, publish hay deploy. Một thư viện có thể thêm một dependency mới; một action có thể thay đổi quyền truy cập token; một plugin build có thể tải binary từ nguồn khác; một container image có thể đổi base image hoặc user mặc định.

Các rủi ro thường gặp:

- **Mã thực thi mới:** thêm module, script, hook hoặc binary có thể chạy trong runner.
- **Thay đổi dependency:** một dependency bắc cầu mới có thể có lỗ hổng, maintainer khác hoặc hành vi không mong muốn.
- **Thay đổi quyền:** action/plugin yêu cầu thêm token scope, credential, filesystem mount hoặc quyền cloud.
- **Thay đổi network:** thành phần bắt đầu gọi endpoint mới, tải script hoặc gửi telemetry.
- **Thay đổi API/hành vi:** ứng dụng có thể xử lý dữ liệu khác, bỏ qua kiểm tra hoặc thay đổi mặc định bảo mật.
- **Thay đổi build/release:** script cài đặt, compiler flag, Dockerfile, entrypoint hoặc quy trình đóng gói thay đổi.
- **Thay đổi nguồn phát hành:** repository, maintainer, signing identity hoặc registry khác với trước.
- **Thay đổi không tương thích:** cấu hình cũ bị loại bỏ, schema thay đổi hoặc hành vi mặc định đổi.

Một bản nâng cấp có thể giảm rủi ro lỗ hổng nhưng đồng thời tạo ra rủi ro khác. Cần đánh giá tổng thể: lợi ích của bản sửa lỗi, nội dung mới, quyền được yêu cầu và tác động khi đưa vào pipeline.

## 2. Xác định đúng phạm vi phiên bản cần so sánh

Trước khi đọc diff, xác định chính xác hai đầu mút. So sánh sai tag, sai repository hoặc sai artifact có thể tạo cảm giác đã review trong khi nội dung thực tế được pipeline tải về khác với nội dung được kiểm tra.

Hồ sơ nâng cấp cần ghi:

- Tên chuẩn, hệ sinh thái, namespace và loại thành phần.
- Nguồn chính thức: repository, registry, nhà phát hành hoặc image registry.
- Phiên bản đang dùng và phiên bản đề xuất.
- Commit SHA/tag/digest tương ứng với từng phiên bản.
- File manifest/lockfile hoặc cấu hình pipeline đang tham chiếu thành phần.
- Artifact thực tế được phân phối, nếu khác source archive.
- Ngày phát hành và thông tin advisory/changelog liên quan.
- Owner đề xuất nâng cấp và hệ thống/pipeline chịu ảnh hưởng.

Với Git repository, xác minh tag hoặc release trỏ tới commit nào. Với container, so sánh image digest và metadata giữa hai bản. Với package registry, xác định đúng package name, namespace, version và integrity hash. Không dùng tên tag mutable làm bằng chứng duy nhất.

### So sánh từ phiên bản đang dùng, không chỉ từ phiên bản gần nhất

Nếu dự án đang dùng `1.2.0` và muốn nâng lên `1.5.0`, review phải bao gồm toàn bộ thay đổi từ `1.2.0` tới `1.5.0`, kể cả các phiên bản trung gian. Không chỉ đọc changelog của `1.5.0` nếu nó chỉ mô tả thay đổi từ `1.4.0`.

Nếu upstream không cung cấp diff liên tục hoặc release notes thiếu, lấy source/tag và package metadata từ nguồn được xác minh rồi tạo diff nội bộ. Ghi rõ khoảng phiên bản, commit đầu/cuối và phần không thể so sánh.

## 3. Đọc release notes và changelog có phê phán

Release notes và changelog là điểm bắt đầu tốt để hiểu ý định của nhà phát hành. Chúng có thể nêu bug fix, security fix, API change, dependency update, deprecation hoặc thay đổi hành vi. Tuy nhiên, đây là tài liệu do nhà phát hành viết và có thể không liệt kê mọi thay đổi trong mã.

Khi đọc release notes, tìm các mục:

- Security fixes, CVE, advisory và thay đổi liên quan tới xác thực/phân quyền.
- Breaking changes, deprecation và thay đổi API/schema.
- Dependency additions, removals, version bumps và thay đổi package manager.
- Thay đổi script cài đặt, build, test, release hoặc entrypoint.
- Thay đổi quyền, token scope, network endpoint, telemetry và dữ liệu thu thập.
- Thay đổi mặc định, cấu hình bảo mật và compatibility.
- Thay đổi maintainer, owner, repository, signing key hoặc quy trình phát hành.
- Known issues, rollback guidance và phiên bản được khuyến nghị.

Đối chiếu từng mục với source diff hoặc package contents khi có thể. Nếu release notes nói “internal refactor” nhưng diff thêm script tải binary hoặc mở quyền mới, phải review phần mã thực tế. Nếu changelog không ghi thay đổi bảo mật nhưng diff sửa authentication/authorization, cần đánh giá như thay đổi nhạy cảm.

Không xem việc không có changelog hoặc không có security notice là bằng chứng rằng bản nâng cấp không có rủi ro. Thiếu thông tin là một yếu tố cần ghi nhận trong quyết định.

## 4. Đọc source diff và lịch sử thay đổi

Source diff cho biết những dòng mã và file thực tế thay đổi giữa hai revision. Với thành phần có source công khai hoặc nội bộ, đây là một trong những bằng chứng quan trọng nhất để hiểu tác động của nâng cấp.

Ví dụ dùng Git để so sánh hai tag:

```bash
git fetch --tags origin
git diff --stat v1.2.0..v1.5.0
git diff --find-renames --find-copies v1.2.0..v1.5.0
git log --oneline --decorate v1.2.0..v1.5.0
```

Các tag trong ví dụ là chỗ giữ chỗ; cần xác minh chúng thuộc repository chính thức và trỏ tới commit được phê duyệt. `git diff --stat` giúp nhận diện phạm vi file, `git diff` hiển thị nội dung thay đổi, còn `git log` hỗ trợ lần theo commit và người đóng góp. Diff không thay thế việc xác minh chữ ký/tag hoặc nguồn phát hành.

### Ưu tiên review các vùng nhạy cảm

Khi diff lớn, bắt đầu từ các file có thể thay đổi hành vi bảo mật hoặc quyền thực thi:

- Authentication, authorization, session, token, certificate và cryptography.
- File cấu hình quyền, policy, role, capability và sandbox.
- Script cài đặt, lifecycle hook, build script, release script và entrypoint.
- Network client, URL, DNS, proxy, telemetry và upload/download.
- File xử lý secret, environment variable, credential helper và logging.
- Dockerfile, container entrypoint, base image và package installation.
- CI workflow, action metadata, reusable workflow và runner configuration.
- Dependency manifest, lockfile, generated code và binary được đóng gói.

Tìm các thay đổi làm giảm kiểm tra, bỏ qua lỗi, tắt TLS verification, mở wildcard, thêm quyền ghi/xóa hoặc chuyển dữ liệu ra ngoài. Đặc biệt chú ý code chạy khi cài đặt hoặc khi action hoàn tất, vì nó có thể thực thi trong runner dù không nằm ở đường xử lý chính.

### Không review chỉ dựa trên tên commit

Commit message như “fix”, “cleanup”, “refactor” hoặc “security improvement” chỉ là mô tả. Đọc diff và kiểm tra ngữ cảnh của hàm được thay đổi. Một thay đổi nhỏ trong logic xác thực hoặc script release có thể có tác động lớn hơn hàng trăm dòng tài liệu.

## 5. Kiểm tra package contents và binary được phát hành

Source repository và package phát hành không phải lúc nào cũng giống nhau. Nhà phát hành có thể build, generate file, loại bỏ source, thêm binary hoặc chỉnh metadata trong quá trình đóng gói. Vì vậy, review source diff thôi chưa đủ nếu pipeline sử dụng package artifact.

Kiểm tra:

- Danh sách file trong package cũ và mới.
- File thực thi mới, script cài đặt, plugin, native library và binary được thêm.
- File bị xóa hoặc thay đổi quyền thực thi.
- Entry point, module export, startup script và metadata package.
- File cấu hình mặc định, certificate bundle, CA store và trust store.
- Generated code, minified bundle, vendored dependency và source map.
- Nội dung archive, symlink, đường dẫn bất thường và file ngoài phạm vi dự kiến.
- Kích thước package và các thay đổi lớn không được giải thích.

Nếu source diff không giải thích được binary/package mới, yêu cầu nhà phát hành cung cấp thông tin build hoặc provenance phù hợp. Không tự giả định package là kết quả trực tiếp của source tag.

### So sánh package archive

Có thể giải nén hai package vào hai thư mục riêng, tạo danh sách file và so sánh nội dung. Với archive, kiểm tra cả tên file, path, symlink và metadata, không chỉ so sánh tổng dung lượng.

```bash
mkdir old-package new-package
tar -xf component-old.tar.gz -C old-package
tar -xf component-new.tar.gz -C new-package
diff -ru old-package new-package
```

Chỉ chạy giải nén trong thư mục sandbox không chứa secret và dùng công cụ có khả năng xử lý archive an toàn. Trước khi giải nén, kiểm tra archive để từ chối đường dẫn tuyệt đối, `..`, symlink/hardlink vượt phạm vi hoặc số lượng file/kích thước bất thường. Không giải nén package chưa xác minh trên runner có quyền cao.

Với package định dạng đặc thù hoặc binary, dùng công cụ phù hợp để xem metadata, exported symbol, dependency và nội dung. Kết quả diff cần được liên kết với digest của package đã tải.

## 6. Review thay đổi dependency bắc cầu

Một thay đổi trực tiếp có thể kéo theo nhiều dependency bắc cầu. Ví dụ nâng một thư viện HTTP có thể thay đổi parser, TLS library, compression library hoặc một package thực thi script cài đặt. Nếu chỉ review dependency trực tiếp, có thể bỏ sót phần lớn thay đổi thực tế.

Khi nâng cấp:

- So sánh lockfile cũ và mới.
- Liệt kê dependency được thêm, xóa, thay version hoặc đổi nguồn.
- Xác định dependency bắc cầu được nâng theo và lý do thay đổi.
- Kiểm tra package mới có post-install/build script hoặc binary native không.
- Xem xét thay đổi license, maintainer, repository và trạng thái hỗ trợ.
- Chạy vulnerability scan trên cây dependency mới.
- Kiểm tra dependency confusion, namespace và registry source mapping.
- Xác minh digest/checksum hoặc chữ ký theo policy.

Ví dụ dùng các công cụ xem cây dependency:

```bash
npm ls --all
npm explain <package-name>
```

Với Maven:

```bash
mvn dependency:tree
```

Với Go:

```bash
go mod graph
go list -m all
```

Các lệnh này giúp xem cây dependency đã được resolve trong môi trường dự án. Cần chạy trong workspace sạch với lockfile/module metadata của revision tương ứng. So sánh output giữa hai phiên bản và đối chiếu với lockfile; không dựa vào cây dependency hiện tại để suy ra chính xác cây của phiên bản cũ.

### Đánh giá thay đổi cây dependency

| Thay đổi | Câu hỏi cần đặt ra |
|---|---|
| Thêm dependency mới | Package làm nhiệm vụ gì? Có thực sự cần không? Nguồn và maintainer có được chấp nhận không? |
| Nâng dependency bắc cầu | Có CVE/security fix hay thay đổi hành vi? Có API/ABI break không? |
| Xóa dependency | Có thay thế bằng mã mới hoặc dependency khác không? Có bỏ mất kiểm tra bảo mật không? |
| Đổi registry/URL | Vì sao nguồn thay đổi? Namespace và publisher có đúng không? |
| Thêm native binary | Binary được build ở đâu, cho nền tảng nào, có checksum/chữ ký/provenance không? |
| Thêm install script | Script chạy với quyền gì, truy cập mạng nào và ghi file ở đâu? |

## 7. Đánh giá thay đổi API, hành vi và mặc định bảo mật

Một bản nâng cấp có thể giữ API tương thích nhưng thay đổi hành vi mặc định. Ví dụ, thư viện TLS có thể đổi cipher suite mặc định; parser có thể xử lý dữ liệu lỗi khác; client có thể bật retry; plugin có thể thay đổi cách xử lý environment variable.

Review cần xem:

- API public được thêm, xóa, đổi kiểu hoặc đổi semantics.
- Cấu hình mặc định và fallback khi thiếu tham số.
- Xử lý lỗi, timeout, retry, redirect và certificate validation.
- Authentication, authorization, permission và kiểm tra input.
- Serialization, parsing, escaping và xử lý dữ liệu không tin cậy.
- Threading, concurrency, transaction và thứ tự thực thi.
- Logging, telemetry, dữ liệu gửi ra ngoài và nội dung exception.
- Hành vi khi chạy trong CI, container, runner không có TTY hoặc môi trường offline.

Không chỉ tìm breaking change được nhà phát hành công bố. Một thay đổi không phá API vẫn có thể làm tăng quyền, mở network hoặc làm thay đổi security posture.

## 8. Kiểm tra thay đổi script cài đặt và build

Script cài đặt có thể chạy tự động trong quá trình resolve dependency hoặc build. Chúng thường có quyền truy cập workspace, environment, credential và network của job.

Đặc biệt review:

- `preinstall`, `install`, `postinstall`, `prepare` hoặc lifecycle hook tương tự.
- Script `setup.py`, build backend, plugin hook hoặc custom build step.
- Gradle/Maven plugin và script khởi tạo.
- Action `pre`/`post` hook, composite action và reusable workflow.
- Docker `RUN`, entrypoint và shell script tải binary.
- Script tự sửa PATH, trust store, proxy, shell profile hoặc cấu hình Git.
- Script tạo process nền, scheduled task hoặc thay đổi file ngoài workspace.

Với script mới hoặc thay đổi lớn, xác định chính xác lệnh được chạy, user/permission, working directory, network destination và file được đọc/ghi. Chạy thử trong runner sandbox không có secret production và giới hạn egress. Không kiểm thử package chưa xác minh trên máy phát triển có credential cá nhân hoặc runner release.

## 9. Review thay đổi quyền và hành vi của action/plugin

Action, plugin và công cụ CI có thể nhận token hoặc secret từ job. Một phiên bản mới có thể thêm permission, thay đổi input/output hoặc bắt đầu truy cập dịch vụ khác.

Kiểm tra:

- Permission được yêu cầu hoặc sử dụng: contents, packages, pull requests, deployments, id-token và quyền cloud tương đương.
- Secret hoặc environment variable mới được đọc.
- Network endpoint mới, telemetry hoặc dữ liệu gửi đi.
- Thay đổi cách xử lý token, masking và log.
- Thay đổi runner requirement, container image hoặc host mount.
- Thay đổi action metadata, composite steps và hook hậu xử lý.
- Thay đổi reusable workflow, ref hoặc dependency action khác.

Pin action/plugin theo commit SHA hoặc digest bất biến sau khi review. Nếu bản nâng cấp yêu cầu quyền rộng hơn, phải giải thích nhu cầu, giới hạn quyền tại job và đánh giá liệu có thể thay bằng API hoặc action khác ít quyền hơn.

Không chấp nhận việc nâng version tự động làm tăng `permissions` của toàn workflow hoặc thêm secret vào cấp workflow mà không có đánh giá riêng.

## 10. Đánh giá thay đổi container image và base image

Nâng cấp container image có thể thay đổi nhiều lớp: base OS, package hệ thống, runtime, entrypoint, user mặc định, certificate store, shell và công cụ tích hợp. Chỉ so sánh tag không đủ để hiểu thay đổi.

Review image upgrade nên gồm:

- So sánh digest cũ và mới; xác minh nguồn registry.
- So sánh image config: user, entrypoint, command, environment, exposed ports và healthcheck.
- So sánh layer/file system và package OS được cài đặt.
- Đối chiếu SBOM cũ/mới và package được thêm/xóa/nâng version.
- Kiểm tra CVE mới, CVE đã được sửa và trạng thái hỗ trợ của base image.
- Xem xét thay đổi quyền root, capability, filesystem path và startup behavior.
- Xác minh chữ ký/provenance của image mới nếu policy yêu cầu.
- Kiểm thử image trong sandbox trước khi cập nhật deployment manifest.

Ví dụ tham khảo:

```bash
docker image inspect registry.example.internal/team/service@sha256:<NEW_DIGEST>
docker history --no-trunc registry.example.internal/team/service@sha256:<NEW_DIGEST>
```

Các lệnh inspect/history cung cấp metadata và lịch sử layer ở mức công cụ hiển thị. Chúng không thay thế việc quét filesystem, so sánh SBOM hoặc xác minh chữ ký. Với image cũ và mới, thu thập cùng loại metadata để so sánh nhất quán.

## 11. So sánh SBOM và phân tích tác động

SBOM (Software Bill of Materials) mô tả các thành phần trong artifact hoặc phần mềm. So sánh SBOM trước và sau nâng cấp giúp nhận diện dependency mới, dependency bị loại bỏ và phiên bản thay đổi.

Khi so sánh:

- Dùng cùng định dạng/schema và cùng phương pháp tạo SBOM nếu có thể.
- Liên kết mỗi SBOM với digest artifact tương ứng.
- Chuẩn hóa định danh package (PURL/CPE hoặc định danh hệ sinh thái phù hợp).
- Phân biệt package mới, bị xóa, nâng version và thay nguồn.
- Kiểm tra dependency bắc cầu và thành phần native/bundled.
- Đối chiếu CVE/advisory theo phiên bản mới và exploitability trong cách sử dụng thực tế.
- Lưu cả SBOM cũ và mới để hỗ trợ truy vết.

SBOM có thể thiếu thành phần được tải động hoặc bị đóng gói không chuẩn. Không coi “không xuất hiện trong SBOM” là bằng chứng thành phần không tồn tại. Kết hợp SBOM với package manager tree, image scan, source diff và manifest build.

## 12. Đánh giá mức độ rủi ro của thay đổi

Không phải mọi diff đều có cùng mức ảnh hưởng. Có thể phân loại theo độ nhạy của thành phần, loại thay đổi, quyền thực thi và khả năng tác động tới môi trường production.

| Mức | Ví dụ | Cách xử lý tham khảo |
|---|---|---|
| Thấp | Sửa tài liệu, metadata không ảnh hưởng runtime, test-only change đã xác minh | Review thông thường, kiểm tra pipeline cơ bản. |
| Trung bình | Sửa bug trong logic ứng dụng, nâng dependency bắc cầu không nhạy cảm, thay đổi API tương thích | Review code, chạy test/scan và đánh giá compatibility. |
| Cao | Thay authentication, TLS, parser, install script, build plugin, action có token hoặc network mới | Reviewer có chuyên môn, sandbox, kiểm tra quyền/network và security gate bổ sung. |
| Rất cao | Thay trust store, signing logic, release workflow, credential handling, runner bootstrap hoặc deploy permission | Review độc lập, xác minh nguồn/phát hành, kiểm thử chuyên biệt và approval theo policy. |

Mức rủi ro cần xét cả vị trí sử dụng. Một thư viện parser có thể có rủi ro cao nếu xử lý dữ liệu không tin cậy; một plugin build có thể rất nhạy cảm vì chạy với quyền của runner; một thư viện chỉ được dùng trong test có thể ít tác động production hơn nhưng vẫn có thể lấy secret nếu job cấp secret rộng.

### Đánh giá lợi ích và rủi ro cùng lúc

Một bản nâng cấp có thể sửa CVE nghiêm trọng. Không nên trì hoãn vô thời hạn chỉ vì diff lớn; thay vào đó, ưu tiên review các vùng nhạy cảm, sử dụng release branch hoặc bản vá nhỏ nếu nhà phát hành cung cấp, và triển khai theo rollout có kiểm soát. Ngược lại, không nên tự động chấp nhận một bản mới chỉ vì nó giải quyết một CVE nếu bản mới thêm hành vi hoặc quyền không được chấp nhận.

## 13. Quy trình nâng cấp có kiểm soát

Một quy trình chuẩn giúp mọi nâng cấp có bằng chứng và người chịu trách nhiệm.

1. **Đề xuất:** ghi phiên bản hiện tại, phiên bản đích, lý do nâng cấp, nguồn và hệ thống bị ảnh hưởng.
2. **Xác minh phạm vi:** kiểm tra repository/registry, tag/commit/digest và package thực tế.
3. **Thu thập tài liệu:** đọc release notes, changelog, advisory, deprecation và compatibility notes.
4. **Review diff:** xem source, package contents, install/build scripts, action metadata, config và binary.
5. **Review dependency:** so lockfile, dependency tree và SBOM; xác định package mới/đổi nguồn.
6. **Đánh giá rủi ro:** phân loại thay đổi, quyền, network, dữ liệu và ảnh hưởng runtime.
7. **Kiểm thử:** chạy unit/integration/security test trong môi trường sandbox với cấu hình gần production nhưng không dùng dữ liệu/secret thật không cần thiết.
8. **Phê duyệt:** reviewer xác nhận bằng chứng và chấp nhận rủi ro còn lại; thay đổi nhạy cảm cần review độc lập.
9. **Triển khai thử:** cập nhật môi trường thấp hơn, quan sát metrics/log và xác minh artifact digest.
10. **Promote:** đưa đúng phiên bản/digest đã được duyệt sang môi trường tiếp theo.
11. **Theo dõi và rollback:** theo dõi lỗi, hiệu năng, cảnh báo và có kế hoạch quay lại phiên bản đã xác minh.
12. **Lưu hồ sơ:** lưu diff reference, digest, SBOM, test result, reviewer, approval và kết quả rollout.

Không bỏ qua review vì dependency bot đã mở pull request tự động. Bot có thể giúp phát hiện version mới và tạo thay đổi, nhưng không thay thế đánh giá nội dung và quyết định chấp nhận.

## 14. Tổ chức review hiệu quả cho diff lớn

Diff nâng cấp framework hoặc runtime có thể chứa hàng nghìn file. Review cần có chiến lược để tập trung vào phần có tác động lớn mà vẫn giữ khả năng phát hiện thay đổi bất thường.

Thứ tự review gợi ý:

1. Xác minh nguồn và revision; loại trừ nhầm repository hoặc tag.
2. Xem tổng quan số file, kích thước diff, file binary và thay đổi dependency.
3. Đọc release notes và security advisory.
4. Tìm file mới, file bị xóa, script thực thi, workflow, Dockerfile và cấu hình quyền.
5. Review module authentication, crypto, parser, network, secret và logging.
6. So lockfile/SBOM và các dependency bắc cầu mới.
7. So package contents và binary nếu artifact khác source.
8. Chạy test và công cụ phân tích tự động để bổ sung cho review thủ công.
9. Ghi các phần chưa thể review, lý do và quyết định chấp nhận/không chấp nhận.

Có thể dùng công cụ diff và code search để tìm thay đổi nhạy cảm, nhưng không để kết quả tự động thay thế review ngữ cảnh. Ví dụ, một từ khóa `http` có thể xuất hiện trong test hoặc trong code gửi secret; cần xem luồng dữ liệu và quyền thực tế.

### Các dấu hiệu cần điều tra sâu

- File binary mới hoặc file thực thi được thêm mà không giải thích.
- Script cài đặt thay đổi cách tải hoặc chạy mã từ xa.
- Thêm endpoint, telemetry hoặc upload dữ liệu mới.
- Tắt TLS verification, chữ ký, certificate check hoặc security test.
- Thay đổi permission, role, token scope, runner label hoặc environment.
- Thêm dependency không liên quan tới chức năng được công bố.
- Thay đổi lockfile lớn bất thường so với thay đổi source.
- Thay đổi maintainer, owner, repository hoặc signing identity.
- File bị minify/generated khiến diff khó đọc mà không có source tương ứng.
- Thay đổi hành vi khi lỗi, timeout hoặc thiếu cấu hình.

## 15. Kiểm thử tương thích và bảo mật sau nâng cấp

Review diff cần được xác nhận bằng kiểm thử. Chọn test theo loại thay đổi thay vì chỉ chạy một bộ unit test chung.

| Loại thay đổi | Kiểm thử cần cân nhắc |
|---|---|
| API/schema | Contract test, integration test, backward compatibility và migration test. |
| Authentication/authorization | Negative access test, token scope, session expiry và permission boundary. |
| TLS/crypto | Certificate validation, protocol/cipher policy, key handling và test vector. |
| Parser/serialization | Fuzzing, malformed input, boundary case và regression corpus. |
| Dependency bắc cầu | Vulnerability scan, license scan, package tree và test tương thích. |
| Install/build script | Sandbox, network egress, filesystem diff, process/network observation. |
| Action/plugin | Permission review, secret exposure test, runner compatibility và post-hook test. |
| Container image | Image scan, SBOM diff, runtime smoke test, user/capability và entrypoint validation. |
| Release/deploy tool | Test promotion, digest verification, approval, rollback và audit event. |

Không đưa secret production hoặc dữ liệu production vào test chỉ để tăng độ giống môi trường thật. Dùng test credential có scope hẹp và dữ liệu giả lập; nếu cần kiểm tra tích hợp production, thực hiện theo quy trình được phê duyệt và tách khỏi pipeline PR.

## 16. Rollout, canary và rollback

Sau khi review và kiểm thử, triển khai phiên bản mới theo mức độ rủi ro. Với thư viện runtime hoặc image, có thể dùng canary hoặc một nhóm workload nhỏ trước khi rollout toàn bộ. Với action/plugin build, có thể thử trong một repository hoặc runner pool giới hạn.

Trước rollout:

- Lưu phiên bản và digest hiện tại để rollback.
- Xác định cấu hình/migration cần thay đổi và khả năng tương thích ngược.
- Định nghĩa metric, log và cảnh báo thành công/thất bại.
- Xác định ngưỡng dừng rollout và người có quyền quyết định.
- Kiểm tra phiên bản cũ còn được hỗ trợ và artifact cũ còn sẵn để khôi phục.
- Xác định tác động nếu package đã bị ghi đè hoặc migration không thể đảo ngược.

Rollback không luôn đơn giản là hạ version. Nếu bản mới đã thay đổi schema dữ liệu, format artifact, key/certificate hoặc state bên ngoài, cần kế hoạch migration/compensation. Không xóa bằng chứng của phiên bản mới; giữ log và digest để điều tra.

### Khi nào cần rollback hoặc dừng promotion

- Phát hiện hành vi truy cập dữ liệu/endpoint ngoài dự kiến.
- Security gate thất bại hoặc có advisory mới liên quan tới phiên bản.
- Digest/package contents không khớp với nội dung đã review.
- Tăng lỗi, latency, crash hoặc thay đổi hành vi vượt ngưỡng.
- Credential hoặc permission mới được sử dụng ngoài scope.
- Không thể chứng minh artifact đang triển khai chính là artifact đã được xác minh.

Nếu có dấu hiệu compromise, không chỉ rollback về phiên bản cũ mà cần điều tra cả credential, source và pipeline. Phiên bản cũ cũng có thể chứa lỗ hổng đã biết; quyết định rollback cần cân nhắc trạng thái rủi ro và phương án vá.

## 17. Mẫu hồ sơ review nâng cấp

Mỗi thay đổi nên có một hồ sơ ngắn gọn để người khác có thể hiểu tại sao phiên bản được chấp nhận.

```markdown
## Component upgrade review

- Component:
- Ecosystem / namespace:
- Source repository / registry:
- Current version + digest:
- Proposed version + digest:
- Upgrade reason:
- Release notes / advisory:
- Source diff / package diff reference:
- New, removed or changed dependencies:
- Install/build scripts changed:
- API, permission or network changes:
- SBOM / vulnerability / license findings:
- Tests performed and results:
- Risks and unresolved questions:
- Rollout and rollback plan:
- Reviewer / approver:
- Decision: approve / reject / exception
- Exception owner and expiry (if applicable):
```

Không đưa secret value hoặc credential vào hồ sơ. Các link, digest và report phải trỏ tới nguồn có quyền truy cập được kiểm soát. Nếu không thể xem source hoặc package diff, ghi rõ giới hạn và cân nhắc từ chối nâng cấp với thành phần có quyền thực thi cao.

## 18. Tự động hóa phát hiện và review thay đổi

Automation giúp thu thập diff, SBOM, advisory và test result nhưng cần giữ quyết định nhạy cảm trong policy có thể kiểm toán.

Có thể tự động:

- Mở pull request nâng dependency và cập nhật lockfile.
- Tạo changelog summary và liên kết compare giữa hai revision.
- Tạo SBOM trước/sau và báo cáo package được thêm/xóa/nâng version.
- Chạy vulnerability, license và malware scan.
- Phát hiện thay đổi permission, workflow, install script, network endpoint và file thực thi.
- Kiểm tra digest, chữ ký và provenance của phiên bản mới.
- Chạy test suite và build trong runner sandbox.
- Gắn label/risk tier dựa trên loại file và quyền thành phần.
- Yêu cầu CODEOWNER hoặc security reviewer khi thay đổi vùng nhạy cảm.

Không tự động merge hoặc publish chỉ vì version mới không có CVE được biết đến. Không có CVE không chứng minh code an toàn. Với action, plugin, compiler, signing tool hoặc thành phần có quyền cao, yêu cầu review nội dung và quyền thực tế theo policy.

### Quy tắc cho dependency bot

- Giới hạn bot vào việc tạo pull request và cập nhật file được cho phép.
- Không cấp quyền bypass branch protection hoặc deploy.
- Gắn rõ nguồn, version cũ/mới và lockfile diff.
- Không tự động merge thay đổi có install script, quyền mới hoặc dependency graph bất thường nếu chưa có review.
- Đặt lịch review và thời hạn xử lý security update theo mức độ nghiêm trọng.
- Ghi lại ai/automation đã chấp nhận thay đổi và pipeline nào đã sử dụng phiên bản mới.

## 19. Xử lý khi phát hiện bản nâng cấp đáng ngờ

Nếu diff có mã không giải thích được, package contents khác source, signer identity thay đổi hoặc dependency mới có dấu hiệu độc hại, dừng nâng cấp và giữ bằng chứng.

1. Không merge/publish phiên bản mới; nếu đã được dùng, dừng promotion các artifact liên quan.
2. Ghi lại source URL, package/version, digest, tag/commit và thời điểm tải.
3. Lưu diff, release notes, lockfile/SBOM trước-sau và kết quả chữ ký/provenance.
4. Xác minh repository, maintainer, release asset và thông báo từ nhà phát hành qua kênh độc lập.
5. Kiểm tra install/build script, network call, file mới và dependency bắc cầu.
6. Xác định pipeline/run/artifact nào đã sử dụng phiên bản nghi vấn.
7. Thu hồi credential nếu script có thể đã đọc secret; rà soát log và network egress.
8. Cách ly package trong mirror/registry nội bộ và thông báo owner liên quan theo quy trình sự cố.
9. Chọn phiên bản an toàn khác hoặc giữ phiên bản hiện tại theo đánh giá rủi ro.
10. Cập nhật policy/alert để ngăn cùng nguồn hoặc phiên bản được sử dụng lại ngoài ý muốn.

Nếu nghi ngờ nhà phát hành hoặc repository bị chiếm quyền, không chỉ tin phản hồi từ cùng kênh phát hành. Dùng nguồn liên hệ độc lập, thông tin transparency log, advisory hoặc kênh bảo mật chính thức để xác minh.

## 20. Chỉ số chất lượng quản lý nâng cấp

Theo dõi một số chỉ số giúp đánh giá quy trình review có hiệu quả:

- Tỷ lệ nâng cấp có source/package diff được lưu.
- Tỷ lệ dependency có lockfile và digest phù hợp.
- Tỷ lệ thay đổi nhạy cảm được review bởi owner/security reviewer.
- Số dependency mới không có owner hoặc nguồn phát hành rõ ràng.
- Số lần thay đổi permission, install script hoặc network endpoint được phát hiện.
- Số nâng cấp bị từ chối hoặc đưa vào quarantine.
- Thời gian xử lý security update theo mức độ nghiêm trọng.
- Tỷ lệ nâng cấp có SBOM trước/sau và kết quả vulnerability/license scan.
- Số lỗi production/rollback liên quan tới thay đổi dependency hoặc toolchain.
- Tỷ lệ hồ sơ nâng cấp có rollback plan và approver.

Không tối ưu tốc độ nâng cấp bằng cách bỏ qua review các thành phần có quyền thực thi hoặc quyền truy cập cao. Mục tiêu là rút ngắn thời gian xử lý mà vẫn giữ bằng chứng và quyết định có trách nhiệm.

## 21. Checklist kiểm tra nội dung thay đổi khi nâng cấp

- [ ] Đã xác định chính xác component, nguồn, namespace, phiên bản cũ/mới và digest/commit tương ứng.
- [ ] Đã đọc release notes, changelog, security advisory, deprecation và compatibility notes.
- [ ] Đã so source diff từ đúng revision cũ tới revision mới, không chỉ đọc commit message.
- [ ] Đã kiểm tra package contents, file thực thi, binary, entrypoint và metadata thay đổi.
- [ ] Đã review install/build script, lifecycle hook, action metadata và post hook.
- [ ] Đã so lockfile/dependency tree, bao gồm dependency bắc cầu và nguồn registry.
- [ ] Đã so SBOM trước/sau và đánh giá CVE, license, maintainer và trạng thái hỗ trợ.
- [ ] Đã kiểm tra API, behavior, default, authentication, authorization, TLS, logging và network change.
- [ ] Đã đánh giá permission, secret, runner requirement và resource access mới.
- [ ] Đã xác minh chữ ký/provenance/digest theo policy và xử lý rõ trường hợp thiếu bằng chứng.
- [ ] Đã chạy test tương ứng với loại thay đổi trong sandbox không có secret production không cần thiết.
- [ ] Đã phân loại rủi ro và có reviewer/approver phù hợp.
- [ ] Đã có kế hoạch rollout, giám sát, rollback và lưu phiên bản/digest cũ.
- [ ] Đã lưu diff reference, SBOM, test result, decision và owner trong hồ sơ nâng cấp.

Nếu một mục chưa đạt, ghi rõ thành phần, thay đổi chưa xác minh, pipeline chịu ảnh hưởng, người chịu trách nhiệm và điều kiện cần hoàn tất trước khi merge hoặc publish.

## Kết luận

Nâng cấp thành phần bên thứ ba cần được xem là một thay đổi trong chuỗi cung ứng phần mềm. Hãy xác định đúng hai phiên bản và nguồn, đọc changelog nhưng luôn đối chiếu source/package diff, kiểm tra dependency bắc cầu, script cài đặt, API, quyền và network. SBOM, chữ ký, provenance và security scan bổ sung bằng chứng cho review; kiểm thử sandbox và rollout có rollback xác nhận tác động thực tế. Khi mọi thay đổi được liên kết với digest, reviewer, kết quả kiểm tra và quyết định phê duyệt, pipeline có thể cập nhật thành phần kịp thời mà vẫn kiểm soát được rủi ro đối với source, runner và artifact phát hành.
