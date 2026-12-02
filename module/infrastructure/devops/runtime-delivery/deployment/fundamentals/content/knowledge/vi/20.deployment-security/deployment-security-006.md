# Bảo vệ kho gói, kênh tải và nền tảng thực thi

Một ứng dụng có thể được viết và kiểm thử an toàn nhưng vẫn bị xâm phạm trong quá trình triển khai nếu artifact đến từ nguồn không đáng tin, gói phụ thuộc bị thay thế, kênh tải bị can thiệp hoặc runner thực thi pipeline bị chiếm quyền. Vì vậy, bảo mật triển khai phải bao phủ toàn bộ đường đi từ nơi lưu mã nguồn và package đến registry, kênh phân phối, máy build, controller và môi trường chạy.

Chuỗi cung ứng phần mềm (software supply chain) gồm các thành phần và quy trình tạo, lưu, chuyển, xác minh và thực thi phần mềm. Mỗi thành phần là một ranh giới tin cậy. Một image có digest cố định vẫn có thể không an toàn nếu được build từ source bị xâm phạm; một package được ký vẫn cần xác minh đúng signer và nguồn phát hành; một runner có quyền deploy rộng có thể làm lộ secret hoặc thay đổi production dù artifact hợp lệ.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bảo vệ kho gói, kênh tải và nền tảng thực thi giúp bảo đảm artifact được lấy từ nguồn đã phê duyệt, giữ nguyên tính toàn vẹn trong quá trình phân phối và chỉ được thực thi bởi danh tính cùng môi trường có quyền phù hợp.

## 1. Nhìn chuỗi cung ứng triển khai như một đường đi tin cậy

Một luồng triển khai điển hình có thể gồm:

1. Developer tạo thay đổi trong repository mã nguồn.
2. CI runner lấy source và dependency.
3. Build system tạo package, container image hoặc binary.
4. Artifact được kiểm tra, ký và đẩy lên package repository hoặc container registry.
5. Pipeline hoặc GitOps controller lấy artifact theo digest đã được phê duyệt.
6. Kênh tải truyền artifact đến môi trường đích.
7. Runtime platform xác minh và thực thi artifact.
8. Hệ thống ghi nhận release, nguồn gốc và trạng thái chạy.

~~~mermaid
flowchart TD
    SRC["Source repository"] --> CI["CI runner / build system"]
    DEP["Approved dependencies"] --> CI
    CI --> ART["Build artifact"]
    ART --> CHECK["Scan, test, sign, provenance"]
    CHECK --> REG["Package repository / registry"]
    REG --> DIST["Authenticated download channel"]
    DIST --> DEPLOY["Deployment controller / runner"]
    DEPLOY --> RUNTIME["Runtime platform"]
    RUNTIME --> OBS["Audit, metrics and runtime evidence"]
    CHECK -. "Trust metadata" .-> DEPLOY
    REG -. "Digest and signature" .-> DEPLOY
~~~

Mỗi mũi tên cần có câu trả lời cho ba câu hỏi:

- **Nguồn nào được phép cung cấp dữ liệu?** Ví dụ registry nội bộ hoặc repository đã được allowlist.
- **Làm sao xác minh dữ liệu không bị thay đổi?** Ví dụ digest, chữ ký và provenance.
- **Danh tính nào được phép truy cập hoặc thực thi?** Ví dụ workload identity, service account và quyền tối thiểu.

Không nên coi việc artifact tải thành công là bằng chứng nó đáng tin. Tải thành công chỉ xác nhận kết nối và quyền truy cập; tính toàn vẹn, nguồn gốc và mức độ an toàn cần được kiểm tra riêng.

## 2. Những mối đe dọa thường gặp

Các rủi ro trong chuỗi cung ứng triển khai thường xuất hiện ở những vị trí sau:

| Điểm rủi ro | Ví dụ | Tác động |
| --- | --- | --- |
| Package repository | Tài khoản publisher bị chiếm quyền hoặc package bị thay thế | Build lấy dependency độc hại |
| Container registry | Image tag bị ghi đè hoặc quyền push quá rộng | Production chạy image khác với image đã kiểm thử |
| Dependency resolution | Package name bị nhầm hoặc dependency confusion | Lấy nhầm package từ nguồn không tin cậy |
| Download channel | TLS bị cấu hình sai hoặc mirror không đáng tin | Artifact bị thay thế hoặc lộ dữ liệu |
| Build runner | Runner dùng chung bị tồn dư workspace hoặc bị chiếm quyền | Lộ secret, source và credential |
| Deployment credential | Token dài hạn có quyền cluster-admin | Kẻ tấn công có thể thay đổi môi trường |
| Cache/mirror | Cache bị đầu độc hoặc không kiểm tra digest | Artifact cũ hoặc sai nội dung được phân phối |
| Runtime platform | Node hoặc controller bị xâm phạm | Artifact hợp lệ vẫn bị chạy trong môi trường không tin cậy |

Một số sự cố có thể xảy ra mà không cần sửa mã nguồn của ứng dụng. Ví dụ, kẻ tấn công chiếm tài khoản registry rồi đẩy image mới dưới tag latest; pipeline vẫn pull thành công nhưng production nhận nội dung khác. Đây là lý do cần định danh artifact bất biến và xác minh chữ ký/digest.

## 3. Bảo vệ package repository và container registry

Package repository và container registry là nơi lưu trữ các thành phần được dùng để build hoặc chạy ứng dụng. Chúng cần được quản lý như hệ thống quan trọng của production.

### Phân vùng và kiểm soát nguồn package

- Dùng repository nội bộ hoặc proxy đã được quản lý cho dependency production.
- Phân biệt nguồn package được phép dùng với nguồn thử nghiệm.
- Chỉ cho phép publisher hoặc service account đã được phê duyệt ghi package.
- Hạn chế package namespace hoặc project theo team và service.
- Ngăn pipeline production tự ý tải dependency từ nguồn công cộng không kiểm soát.
- Lưu cấu hình repository và mirror trong hệ thống quản lý phiên bản.
- Kiểm tra package mới, package thay đổi owner hoặc package có nguồn gốc bất thường.

Với hệ sinh thái hỗ trợ lockfile, cần commit lockfile và sử dụng chế độ cài đặt tái lập để các lần build giải quyết cùng phiên bản dependency. Lockfile giúp cố định phiên bản, nhưng không tự chứng minh package đó an toàn; vẫn cần xác minh nguồn, checksum và policy.

### Quyền đọc và ghi

Tách quyền pull và push:

- Developer có thể pull package cần thiết nhưng không mặc nhiên có quyền publish package production.
- CI publisher chỉ được push vào repository/project mà pipeline đó sở hữu.
- Deployment controller chỉ cần quyền pull artifact.
- Tài khoản quản trị registry được bảo vệ riêng và chỉ dùng cho nhiệm vụ quản trị.
- Không dùng chung một credential có quyền đọc/ghi cho mọi pipeline.

Áp dụng least privilege theo repository, project, namespace, package name và action. Khi một service chỉ cần pull image, credential của nó không nên có quyền push hoặc xóa image.

### Immutability và retention

Với artifact đã phát hành, nên bật chính sách ngăn ghi đè hoặc xóa tùy tiện. Tag như stable, prod hoặc latest có thể hữu ích cho người dùng, nhưng không nên là định danh duy nhất trong manifest production.

Ưu tiên tham chiếu image bằng digest:

~~~yaml
image: registry.example.com/orders-api@sha256:4d3f...full-digest
~~~

Digest định danh nội dung artifact. Nếu nội dung thay đổi, digest thay đổi. Điều này giúp deployment dùng đúng image đã kiểm thử, kể cả khi tag được di chuyển sang một image khác.

Retention policy cần cân bằng khả năng khôi phục và chi phí lưu trữ. Giữ lại artifact của các release còn được phép rollback, đồng thời bảo vệ manifest, signature và provenance tương ứng. Không xóa image chỉ vì tag không còn được tham chiếu nếu release record vẫn cần nó.

## 4. Xác minh tính toàn vẹn bằng digest và checksum

Checksum hoặc digest là giá trị được tính từ nội dung artifact bằng hàm băm mật mã. Khi tải artifact, hệ thống có thể tính lại digest và so sánh với giá trị được ghi nhận ở nguồn tin cậy.

Ví dụ:

~~~bash
sha256sum orders-api.tar
~~~

Kết quả chỉ có ý nghĩa nếu digest kỳ vọng được lấy từ một nguồn đáng tin cậy. Nếu artifact và file checksum được tải cùng từ một nguồn đã bị xâm phạm, kẻ tấn công có thể thay cả hai.

Nên liên kết digest với:

- Release ID và source commit.
- Build run ID và builder identity.
- Repository hoặc registry đã phê duyệt.
- Test report và security scan result.
- Signature và provenance.
- Môi trường đã kiểm thử hoặc đã triển khai.

Với container image, tham chiếu theo digest giúp cố định nội dung được pull. Với package archive hoặc binary, có thể dùng checksum trong release manifest đã được ký hoặc lưu trong hệ thống metadata tin cậy.

Digest xác nhận tính đồng nhất của nội dung, không tự xác nhận tác giả hoặc chất lượng bảo mật. Cần kết hợp chữ ký và policy để xác định ai tạo artifact và có được phép phát hành hay không.

## 5. Chữ ký artifact và xác minh signer

Chữ ký số giúp xác minh artifact hoặc metadata được tạo bởi danh tính sở hữu khóa ký và chưa bị thay đổi sau khi ký.

Một quy trình ký và xác minh cần:

1. Xác định danh tính signer hoặc workload identity được phép ký.
2. Giữ private key trong hệ thống quản lý khóa phù hợp, không đặt trong repository hoặc image.
3. Ký artifact hoặc metadata gắn với digest.
4. Lưu chữ ký và certificate/identity metadata cùng release record.
5. Xác minh chữ ký ở bước publish, promote hoặc admission trước khi thực thi.
6. Kiểm tra signer có thuộc allowlist và có quyền phát hành cho service/environment đó không.
7. Kiểm tra trạng thái thu hồi hoặc hết hạn của chứng thư theo chính sách.

Không phải chữ ký hợp lệ nào cũng đáng tin. Một package có thể được ký bởi một tài khoản hợp lệ nhưng tài khoản đó không có quyền phát hành cho production. Policy cần xác minh cả chữ ký lẫn danh tính, repository, project, source và môi trường được phép.

### Ký artifact và ký provenance

Có thể ký trực tiếp artifact hoặc ký một attestation/provenance mô tả cách artifact được tạo. Với container image, digest thường là điểm liên kết giữa image và metadata. Với package, có thể ký archive, manifest hoặc metadata theo cơ chế của hệ sinh thái.

Nếu artifact được repackage hoặc chỉnh sửa sau khi ký, digest sẽ thay đổi và chữ ký cũ không còn xác minh cho nội dung mới. Mọi bước biến đổi cần được ghi nhận và tạo metadata/chữ ký mới theo quy trình.

## 6. Provenance và SBOM

**Provenance** mô tả nguồn gốc và quá trình tạo artifact, ví dụ source repository, commit, builder, build parameters và dependency references. Nó giúp trả lời artifact được tạo từ đâu và bởi quy trình nào.

**SBOM (Software Bill of Materials)** là danh mục các thành phần phần mềm có trong artifact, chẳng hạn thư viện, package và phiên bản. SBOM hỗ trợ điều tra lỗ hổng, đánh giá license và xác định artifact bị ảnh hưởng khi dependency có vấn đề.

Provenance và SBOM không thay thế scan hoặc kiểm thử. Chúng cung cấp dữ liệu để policy và đội vận hành đánh giá artifact.

Một release record có thể liên kết:

- Artifact digest.
- Source commit và repository.
- Builder identity và pipeline run.
- Provenance/attestation.
- SBOM.
- Test và scan results.
- Signature và signer identity.
- Approval/change record.

### Policy ví dụ

Một policy admission có thể yêu cầu:

- Image phải đến từ registry đã phê duyệt.
- Image phải được tham chiếu bằng digest.
- Signature phải hợp lệ và signer nằm trong allowlist.
- Provenance phải chỉ ra repository và branch được phép.
- Build phải đến từ builder identity đã xác thực.
- Artifact phải có scan result còn hiệu lực và không vi phạm ngưỡng rủi ro.

Các điều kiện cụ thể phụ thuộc công nghệ và mức rủi ro. Policy cần có chế độ thử nghiệm, log lý do từ chối và quy trình xử lý ngoại lệ có thời hạn.

## 7. Bảo vệ kênh tải và truyền artifact

Artifact có thể đi qua Internet, VPN, private network, object storage, registry mirror hoặc proxy. Kênh tải cần bảo vệ tính bí mật khi cần và tính toàn vẹn trong mọi trường hợp.

Các nguyên tắc:

- Dùng HTTPS/TLS cho kết nối đến repository, registry và object storage.
- Xác minh hostname, certificate chain và thời hạn chứng thư.
- Không tắt certificate verification để xử lý lỗi kết nối.
- Dùng private endpoint hoặc mạng riêng khi yêu cầu bảo mật và kiến trúc cho phép.
- Hạn chế egress từ runner và cluster đến các host đã được phê duyệt.
- Xác thực danh tính cho cả download và upload.
- Dùng digest/signature để kiểm tra nội dung sau khi tải.
- Bảo vệ credential trong quá trình truyền và tránh ghi vào URL hoặc log.

TLS bảo vệ đường truyền giữa hai đầu kết nối, nhưng không chứng minh nội dung ở máy chủ là đúng artifact. Nếu registry bị xâm phạm, TLS vẫn có thể truyền nội dung độc hại một cách mã hóa. Vì vậy, cần cả TLS, xác minh digest và xác minh nguồn gốc.

### Proxy, mirror và cache

Mirror giúp giảm độ trễ và giảm phụ thuộc vào repository bên ngoài. Tuy nhiên, mirror trở thành một phần của chuỗi tin cậy:

- Chỉ đồng bộ từ nguồn đã xác thực.
- Kiểm tra digest hoặc signature sau khi mirror.
- Giữ metadata về nguồn ban đầu và thời điểm đồng bộ.
- Không cho phép client tùy ý ghi đè cache.
- Có retention và cơ chế xóa artifact bị thu hồi.
- Quan sát độ trễ đồng bộ để tránh lấy phiên bản cũ ngoài dự kiến.

Cache cần key và quyền phân vùng phù hợp. Cache dùng chung giữa tenant hoặc project có thể làm lộ package riêng tư hoặc trả nhầm nội dung nếu cấu hình sai.

## 8. Bảo vệ CI runner và build environment

CI runner thực thi code từ repository, chạy script build và thường có quyền truy cập source, dependency, registry hoặc secret. Vì vậy, runner là một mục tiêu có giá trị cao.

### Runner dùng một lần và cô lập

Với workload không tin cậy như pull request từ fork hoặc branch chưa được review:

- Ưu tiên runner ephemeral, tạo mới cho mỗi job hoặc nhóm job.
- Hủy workspace và môi trường sau khi job kết thúc.
- Không dùng chung host hoặc filesystem giữa job có mức tin cậy khác nhau.
- Chạy container/VM sandbox với quyền tối thiểu.
- Tắt privileged mode nếu không thật sự cần.
- Hạn chế mount Docker socket hoặc host filesystem.
- Tách runner build khỏi runner deploy production.
- Giới hạn network egress và quyền truy cập metadata service.

Runner lâu dài có thể giữ workspace, token hoặc process tồn dư sau job. Nếu phải dùng runner persistent, cần quy trình reset, patch, giám sát và kiểm tra isolation chặt chẽ.

### Bảo vệ pipeline definition

Pipeline YAML hoặc script build cũng là code có thể thực thi. Cần:

- Review thay đổi pipeline giống thay đổi ứng dụng.
- Bảo vệ branch và file cấu hình pipeline.
- Hạn chế ai có thể thay đổi runner label, secret mapping hoặc deployment command.
- Không cấp secret production cho job chạy trên pull request không tin cậy.
- Pin action/plugin/tool theo version hoặc digest phù hợp.
- Hạn chế script tải và chạy mã từ URL không xác định.
- Ghi nhận runner identity, job ID và source revision.

### Secret trong runner

Secret chỉ nên được cấp cho job cần dùng, ở thời điểm cần thiết và với thời hạn ngắn. Ưu tiên OIDC/workload identity để đổi lấy token tạm thời thay vì lưu access key dài hạn.

Không đưa secret vào command line, artifact, cache hoặc log. Masking log là biện pháp hỗ trợ, không bảo đảm mọi dạng encoding hoặc biến đổi đều được che. Cần thiết kế để secret không bị in ra ngay từ đầu.

## 9. Bảo vệ deployment controller và execution platform

Deployment controller, GitOps agent hoặc release runner có thể thay đổi workload trong môi trường đích. Nếu thành phần này bị xâm phạm, kẻ tấn công có thể triển khai image không được phép, thay đổi cấu hình hoặc truy cập secret.

Các kiểm soát cần có:

- Chạy controller bằng service account riêng.
- Giới hạn quyền RBAC theo namespace và resource cần quản lý.
- Không cấp cluster-admin mặc định.
- Bảo vệ token và credential dùng để đọc repository hoặc registry.
- Pin và xác minh image của controller.
- Cập nhật controller theo quy trình có kiểm thử.
- Hạn chế network egress/ingress đến endpoint cần thiết.
- Ghi audit cho thay đổi resource và thao tác sync.
- Phân tách quyền quản trị platform khỏi quyền deploy ứng dụng.

Với Kubernetes, nên kiểm tra cả quyền tạo Pod, sửa Deployment, tạo privileged container, mount hostPath, dùng hostNetwork và truy cập service account token. Một pipeline chỉ cần cập nhật Deployment của namespace orders không nên có quyền sửa admission policy hoặc secret của mọi namespace.

## 10. Admission policy và kiểm tra trước khi chạy

Admission control có thể chặn workload không đáp ứng chính sách trước khi được tạo hoặc cập nhật trong cluster.

Một policy bảo mật triển khai có thể kiểm tra:

- Image đến từ registry đã phê duyệt.
- Image được pin bằng digest.
- Signature/provenance đạt yêu cầu.
- Container không chạy privileged nếu không có ngoại lệ.
- Không mount hostPath nhạy cảm ngoài chính sách.
- Security context chỉ định user không đặc quyền khi phù hợp.
- Linux capabilities được giới hạn.
- Resource requests/limits có mặt theo tiêu chuẩn.
- Secret được tham chiếu từ nguồn quản lý phù hợp.
- Namespace và service account đúng phạm vi.

Admission policy nên được triển khai theo giai đoạn:

1. Audit/report để phát hiện workload hiện tại vi phạm.
2. Sửa manifest và cung cấp hướng dẫn cho team.
3. Enforce với policy rõ ràng.
4. Quản lý ngoại lệ qua owner, lý do, thời hạn và review.
5. Theo dõi policy denial để phát hiện thay đổi không mong muốn.

Nếu bật enforcement đột ngột trên cluster có workload cũ, có thể chặn cả deployment hợp lệ. Cần inventory và thử nghiệm trước khi áp dụng ở phạm vi rộng.

## 11. Kiểm soát quyền thực thi và danh tính workload

Một artifact hợp lệ vẫn có thể gây thiệt hại nếu chạy với quyền quá cao. Bảo mật execution platform cần giới hạn quyền của process sau khi container khởi động.

Một số nguyên tắc:

- Chạy process bằng user không đặc quyền khi có thể.
- Chỉ cấp Linux capabilities cần thiết.
- Tránh privileged container và host namespace.
- Dùng read-only root filesystem khi ứng dụng hỗ trợ.
- Giới hạn CPU, memory và ephemeral storage.
- Dùng seccomp, AppArmor hoặc SELinux theo nền tảng.
- Giới hạn service account token và quyền RBAC.
- Dùng network policy để giới hạn kết nối đến dependency.
- Không đưa secret không cần thiết vào container.
- Cập nhật base image và runtime theo chính sách.

Workload identity nên gắn với service account hoặc danh tính workload, có quyền truy cập đúng tài nguyên. Tránh nhúng cloud access key tĩnh vào image hoặc manifest.

## 12. Artifact promotion và xác minh ở mỗi chặng

Một artifact nên được xác minh ở các điểm quan trọng:

| Chặng | Kiểm tra |
| --- | --- |
| Sau build | Digest, build identity, source commit, test và scan result |
| Trước publish | Signature/provenance, repository đích và quyền publisher |
| Sau upload | Digest trong registry khớp digest build; metadata được lưu |
| Trước staging | Nguồn, signer, policy và target hợp lệ |
| Trước production | Cùng digest đã được kiểm thử, approval và config revision đúng |
| Admission/runtime | Registry allowlist, signature policy và security context |
| Sau triển khai | Release ID, image digest thực tế và workload identity đúng |

Việc kiểm tra lại ở nhiều chặng không phải lặp lại vô ích. Mỗi chặng có thể có ranh giới tin cậy khác nhau: artifact có thể bị xóa, thay tag, mirror sai hoặc được tham chiếu nhầm. Xác minh digest và metadata tại điểm sử dụng giúp phát hiện sai lệch trước khi thực thi.

## 13. Theo dõi và phản ứng khi artifact hoặc nguồn bị nghi ngờ

Nếu phát hiện package, image, signer hoặc runner có dấu hiệu bị xâm phạm, cần xử lý cả nguồn phát hành lẫn các artifact đã phân phối.

Quy trình ứng phó có thể gồm:

1. Xác định package/image/version/digest và khoảng thời gian bị ảnh hưởng.
2. Tạm dừng publish hoặc promotion từ nguồn nghi ngờ.
3. Thu hồi token, khóa hoặc credential có liên quan theo quy trình.
4. Đánh dấu artifact không còn được phép dùng; cập nhật policy/admission để chặn digest hoặc signer bị thu hồi.
5. Xác định workload đã pull hoặc đang chạy artifact bị ảnh hưởng.
6. Đánh giá log, provenance, SBOM, pipeline run và access history.
7. Build lại từ source và dependency đã xác minh, hoặc promote artifact sạch đã được kiểm chứng.
8. Triển khai bản thay thế và xác minh qua đường truy cập thực.
9. Kiểm tra secret có thể đã bị lộ và rotation theo phạm vi ảnh hưởng.
10. Lưu bằng chứng, thời điểm, quyết định và hành động khắc phục.

Không chỉ xóa tag hoặc package khỏi registry rồi coi sự cố đã kết thúc. Artifact có thể đã được cache, mirror, pull về node hoặc lưu trong backup. Cần xác định nơi đã nhận artifact và ngăn việc thực thi lại.

## 14. Ví dụ: bảo vệ orders API từ build đến production

Một nhóm phát hành orders API bằng container image:

1. Source code được merge qua pull request đã review.
2. CI chạy trên runner ephemeral, không cấp secret production cho job build.
3. Dependency được lấy từ repository nội bộ có lockfile và policy.
4. Build tạo image digest D.
5. CI chạy test, scan và tạo provenance/SBOM gắn với D.
6. Danh tính builder được xác minh; artifact được ký.
7. Publisher có quyền push vào repository orders-api, nhưng không có quyền quản trị registry.
8. Image được lưu trong registry immutable; manifest staging tham chiếu D.
9. GitOps controller dùng quyền pull để lấy D, admission policy xác minh registry, digest và signature.
10. Sau khi staging đạt, cùng digest D được promote sang production qua thay đổi cấu hình đã review.
11. Runtime chạy container với user không đặc quyền, resource limit và service account chỉ có quyền cần thiết.
12. Release record lưu digest, signer, provenance, config revision và kết quả xác minh.

Nếu phát hiện runner build bị xâm phạm, nhóm có thể truy vết artifact do runner đó tạo qua builder identity và provenance, chặn signer hoặc pipeline run liên quan, rồi đánh giá các release đã được promote.

## 15. Những sai lầm thường gặp

**Dùng tag di động làm định danh production:** tag có thể bị ghi đè, khiến môi trường chạy nội dung khác với nội dung đã kiểm thử. Dùng digest bất biến.

**Tin rằng TLS chứng minh artifact an toàn:** TLS bảo vệ đường truyền, không xác minh nguồn gốc hoặc chất lượng artifact. Kết hợp digest, signature và provenance.

**Cho mọi pipeline quyền push và delete registry:** credential bị lộ có thể thay thế hoặc xóa artifact. Tách quyền pull, push và quản trị.

**Dùng chung runner cho pull request không tin cậy và deploy production:** code không tin cậy có thể truy cập workspace hoặc credential còn tồn dư. Cô lập runner và tách trust level.

**Lưu secret dài hạn trong biến pipeline:** secret có thể bị lộ qua log hoặc job độc hại. Ưu tiên token ngắn hạn và cấp theo job.

**Tin vào chữ ký mà không kiểm tra signer:** package có thể được ký bởi danh tính không được phép phát hành cho service hoặc môi trường. Xác minh identity và policy.

**Bỏ qua mirror/cache:** mirror sai hoặc cache bị đầu độc có thể phân phối nội dung không mong muốn. Kiểm tra digest và nguồn đồng bộ.

**Cấp cluster-admin cho deployment controller:** một lỗi trong controller hoặc repository có thể ảnh hưởng toàn cluster. Dùng RBAC tối thiểu.

**Chỉ scan lúc build:** artifact có thể được dùng lại nhiều tháng sau, khi lỗ hổng mới được công bố. Cần theo dõi SBOM và đánh giá lại artifact đang triển khai.

**Xóa artifact ngay sau release:** làm mất khả năng rollback và điều tra. Áp dụng retention theo vòng đời release và yêu cầu khôi phục.

## 16. Checklist bảo vệ kho gói, kênh tải và nền tảng thực thi

- [ ] Package và image chỉ lấy từ repository/registry được phê duyệt.
- [ ] Dependency được khóa phiên bản và nguồn; lockfile được kiểm tra.
- [ ] Quyền pull, push, delete và admin được tách biệt.
- [ ] Artifact release có digest bất biến và retention phù hợp.
- [ ] Digest được xác minh sau khi tải hoặc mirror.
- [ ] Signature và signer identity được kiểm tra theo policy.
- [ ] Provenance liên kết artifact với source, builder và pipeline run.
- [ ] SBOM và kết quả scan được lưu, có thể tra cứu theo digest.
- [ ] Download channel dùng TLS và xác minh certificate.
- [ ] Proxy/mirror/cache có nguồn đồng bộ, quyền và audit rõ ràng.
- [ ] Runner được cô lập, ưu tiên ephemeral và không dùng chung trust boundary.
- [ ] Secret chỉ cấp cho job cần thiết, ưu tiên workload identity/token ngắn hạn.
- [ ] Deployment controller có RBAC tối thiểu và image được xác minh.
- [ ] Admission policy kiểm tra registry, digest, signature và security context.
- [ ] Runtime chạy với quyền tối thiểu, network policy và resource limit phù hợp.
- [ ] Có quy trình thu hồi signer/artifact và xác định workload bị ảnh hưởng.
- [ ] Release record liên kết digest, provenance, approval, config revision và kết quả xác minh.

## Kết luận

Bảo vệ kho gói, kênh tải và nền tảng thực thi cần duy trì chuỗi tin cậy từ source và dependency đến artifact, registry, runner, controller và runtime. Digest giúp nhận diện nội dung; chữ ký và provenance giúp xác minh nguồn gốc; TLS bảo vệ đường truyền; quyền tối thiểu và runner isolation giảm phạm vi ảnh hưởng khi một thành phần bị xâm phạm. Khi các kiểm soát này được áp dụng xuyên suốt quá trình build, promotion và thực thi, đội triển khai có thể xác định rõ artifact nào được phép chạy, ai đã tạo ra nó và môi trường nào đã tiếp nhận nó.
