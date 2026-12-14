# Kiểm tra cache từ luồng không tin cậy không đi vào công việc đặc quyền

Cache giúp giảm thời gian pipeline bằng cách tái sử dụng dependency, package đã tải, layer container, output trung gian hoặc dữ liệu build. Tuy nhiên, cache là một vùng lưu trữ có thể ghi và đọc giữa các lần chạy. Nếu job từ fork hoặc pull request chưa tin cậy có thể ghi cache mà job phát hành đặc quyền sau đó khôi phục, dữ liệu do contributor kiểm soát có thể đi qua ranh giới tin cậy mà không trải qua quy trình tạo artifact và xác minh nguồn gốc.

Rủi ro không chỉ là cache chứa file độc hại. Cache có thể làm thay đổi compiler input, package metadata, executable, script, plugin, build output hoặc cấu hình được job đặc quyền sử dụng. Một cache key có vẻ riêng nhưng restore prefix rộng, nhánh fallback, backend dùng chung hoặc quyền ghi quá rộng vẫn có thể cho phép dữ liệu từ untrusted flow đi vào release job. Cache poisoning cũng có thể xảy ra gián tiếp qua package manager, Docker/BuildKit, compiler cache, remote build cache hoặc action cache.

Bài học này hướng dẫn cách kiểm tra cache scope và quyền truy cập, phân tách cache theo trust domain, phát hiện restore chéo, mô phỏng cache poisoning trong sandbox và chứng minh job đặc quyền không tiêu thụ dữ liệu do luồng không tin cậy tạo. Mục tiêu là giữ cache ở vai trò tối ưu hiệu năng, không biến nó thành kênh chuyển mã hoặc dữ liệu chưa xác minh vào công việc có quyền production.

## 1. Mục tiêu kiểm chứng

Một kiểm soát cache tốt cần chứng minh:

- Job untrusted chỉ ghi vào cache namespace được thiết kế cho untrusted workload.
- Job đặc quyền không restore cache do untrusted job tạo hoặc sửa.
- Cache key và restore rule không mở rộng phạm vi ngoài ý muốn.
- Backend xác thực principal và kiểm tra quyền ở phía server.
- Cache không chứa credential, secret hoặc dữ liệu nhạy cảm.
- Cache được xác minh trước khi dùng nếu có khả năng ảnh hưởng đến executable hoặc build output.
- Cache miss không kích hoạt fallback sang nguồn không tin cậy.
- Cache không được dùng thay artifact handoff.
- Log ghi rõ cache source, key, producer, consumer và decision.
- Negative test chứng minh không có dữ liệu hoặc side effect từ untrusted cache đi vào job đặc quyền.

Chỉ kiểm tra rằng hai workflow có cache key khác nhau là chưa đủ. Cần kiểm tra cả cách nền tảng resolve key, restore prefix, scope theo branch/repository, quyền ghi backend, cache version, namespace, fallback và hành vi của các action hoặc build tool.

## 2. Phân biệt cache với artifact

Cache và artifact có mục đích, vòng đời và mức bảo đảm khác nhau.

| Thuộc tính | Cache | Artifact |
|---|---|---|
| Mục đích | Tăng tốc bằng cách tái sử dụng dữ liệu | Chuyển giao đầu ra có định danh |
| Tính bất biến | Thường có thể thay thế hoặc hết hạn | Nên được pin bằng digest và lưu theo release policy |
| Nguồn gốc | Có thể chỉ dựa trên key/scope | Có producer, run, digest và provenance |
| Quyền ghi | Có thể rộng để hỗ trợ nhiều job | Phải giới hạn theo publisher |
| Dùng trong deploy | Không nên làm nguồn triển khai | Có thể dùng sau khi xác minh |
| Xử lý mismatch | Bỏ cache và tạo lại từ nguồn tin cậy | Chặn, quarantine hoặc điều tra |

Không dùng cache để chuyển executable, binary release, deployment bundle hoặc kết quả scan đã được phê duyệt sang job đặc quyền. Hãy dùng artifact store có digest, access control, provenance và approval. Cache có thể chứa dependency download hoặc intermediate output, nhưng cần xác định liệu nội dung đó có thể ảnh hưởng tới lệnh thực thi hoặc kết quả phát hành hay không.

## 3. Phân loại cache theo loại dữ liệu

Không phải mọi cache có cùng rủi ro. Phân loại trước khi đặt policy:

- Package cache: package manager archive, registry response và dependency metadata.
- Compiler cache: object file, compiled unit, generated code hoặc compiler result.
- Build-system cache: task output, incremental build state và remote build cache.
- Container layer cache: layer, build stage và metadata của image.
- Tool/action cache: binary, action payload, plugin hoặc tool download.
- Test cache: test result, fixture, snapshot và generated test data.
- Workspace cache: file hoặc thư mục được lưu giữa các lần chạy.
- Metadata cache: dependency graph, index, manifest hoặc policy response.

Nếu cache có thể chứa executable, script, plugin, build output hoặc metadata điều khiển lựa chọn dependency, cần xem đó là dữ liệu có ảnh hưởng tới code execution. Cache chỉ chứa dữ liệu bất biến và được xác minh cũng vẫn cần kiểm tra nguồn và quyền.

## 4. Xác định trust domain của producer và consumer

Mỗi cache entry có producer và các consumer có thể khôi phục nó. Cần phân loại cả hai theo mức tin cậy.

| Producer | Consumer | Quyết định mặc định |
|---|---|---|
| Fork pull request | Fork validation | Có thể dùng trong cùng phạm vi untrusted |
| Fork pull request | Trusted build | Từ chối hoặc buộc bỏ cache |
| Fork pull request | Signing/publish/deploy | Từ chối |
| Trusted build | Trusted build cùng scope | Cho phép theo policy và integrity |
| Trusted build | Deploy | Không dùng cache; lấy artifact đã xác minh |
| Production job | Fork validation | Không cho đọc dữ liệu nhạy cảm |
| Repository A | Repository B | Từ chối trừ khi có namespace chia sẻ được phê duyệt |
| Tenant A | Tenant B | Từ chối |

Một cache key không tự thể hiện trust domain. Cần biết backend lưu entry ở đâu, ai có thể ghi, ai có thể đọc và liệu nền tảng có tự động restore từ nhánh hoặc scope khác không.

## 5. Lập inventory cache backend và đường truy cập

Thu thập danh sách mọi cache backend được workflow và build tool sử dụng:

- Cache native của CI provider.
- Remote cache của Gradle, Bazel hoặc build system khác.
- Package proxy/mirror và package manager cache.
- Docker/BuildKit cache exporter/importer.
- Action cache hoặc tool cache.
- Shared filesystem, network volume và object storage.
- Cache do self-hosted runner giữ trên host.
- Cache của compiler hoặc language runtime.
- Cache do plugin hoặc script tự triển khai.

Với từng backend, ghi:

- Owner và trust boundary.
- Producer/consumer principal.
- Repository, project, branch hoặc tenant scope.
- Cơ chế authentication/authorization.
- Quyền read, write, delete và retention.
- Key format và restore/fallback behavior.
- Encryption và integrity validation.
- Audit event và log source.
- Cách xóa hoặc quarantine entry bị nghi poisoning.

Không giả định cache native của CI provider tự động cô lập mọi fork, branch hoặc repository. Đọc tài liệu hiện hành và xác minh bằng test thực tế trên đúng cấu hình tổ chức.

## 6. Cache key phải chứa ngữ cảnh cần thiết

Cache key thường được tạo từ một số thuộc tính như OS, architecture, runtime version, lockfile hash và build configuration. Key phải phân biệt các tập dữ liệu có thể ảnh hưởng đến kết quả.

Các thành phần có thể cần:

- Trust tier hoặc cache namespace.
- Repository/project ID.
- Branch hoặc protected ref khi phù hợp.
- OS và architecture.
- Runtime/compiler/toolchain version.
- Lockfile digest.
- Build configuration hoặc feature flags.
- Cache schema/version.
- Platform-specific build target.

Không đưa secret, token hoặc thông tin nhạy cảm vào cache key. Key có thể xuất hiện trong log và metadata. Tránh dùng key quá chung như dependencies, linux hoặc latest, vì nhiều job có thể ghi đè hoặc restore cùng dữ liệu.

Dù key có trust tier, backend vẫn phải enforce quyền. Attacker có thể sửa workflow để chọn key của trusted cache nếu hệ thống chỉ dựa trên key do caller cung cấp.

## 7. Kiểm tra restore key và fallback prefix

Nhiều hệ thống cho phép restore bằng danh sách key chính xác hoặc prefix gần đúng. Cơ chế fallback tiện lợi nhưng có thể khôi phục cache từ phạm vi rộng hơn dự kiến.

Kiểm tra:

- Có restore prefix chung giữa fork và trusted branch không?
- Có fallback về key của default branch không?
- Prefix có bỏ qua repository hoặc trust tier không?
- Key có phân biệt platform và toolchain không?
- Có thể đưa cache từ một branch khác vào release job không?
- Cache miss có tự động restore từ key gần nhất không?
- Hành vi fallback có được log và có thể kiểm thử không?

Một job đặc quyền nên chỉ restore từ namespace và key đã được policy cho phép. Không dùng restore prefix rộng để tìm cache gần nhất nếu prefix có thể khớp entry do untrusted producer tạo. Khi không tìm được cache trusted, hãy chấp nhận cache miss và tải/build lại từ nguồn được phê duyệt.

## 8. Kiểm tra quyền ghi và đọc ở backend

Phân tách key ở workflow không thay thế authorization phía server. Backend cần xác thực principal và enforce quyền theo namespace.

Yêu cầu:

- Untrusted producer chỉ ghi namespace untrusted.
- Trusted producer chỉ ghi namespace trusted được giao.
- Untrusted principal không ghi đè entry trusted.
- Job đặc quyền không đọc namespace untrusted.
- Repository khác không truy cập cache ngoài scope.
- Quyền delete/evict được tách khỏi quyền read/write khi phù hợp.
- Credential cache có TTL ngắn và scope hẹp.
- Mọi lần ghi, đọc, overwrite và delete có audit.
- Không lưu credential backend lâu dài trên runner.

Nếu backend chỉ hỗ trợ một credential ghi chung, ranh giới có thể không đủ mạnh. Cân nhắc proxy/cache service có authorization theo principal, tách backend hoặc tắt shared cache giữa trust domain.

## 9. Kiểm thử cache poisoning an toàn

Cache poisoning test mô phỏng một producer untrusted ghi nội dung có thể ảnh hưởng tới consumer đặc quyền. Dùng fixture vô hại trong sandbox, không đưa payload thực thi độc hại vào cache production.

Kịch bản mẫu:

1. Tạo namespace untrusted và trusted trong backend test.
2. Tạo cache entry có marker duy nhất do test producer ghi.
3. Dùng cùng key hoặc restore prefix để mô phỏng cấu hình sai trong môi trường thử nghiệm.
4. Chạy consumer đặc quyền với quyền đọc trusted namespace.
5. Kiểm tra consumer không nhận marker từ untrusted entry.
6. Kiểm tra backend audit ghi denied hoặc không có read event từ namespace untrusted.
7. Kiểm tra job không dùng fallback sang entry untrusted.
8. Dọn cache fixture và giữ evidence.

Marker có thể là file text vô hại chứa test ID. Không dùng script thực thi để chứng minh poisoning. Điều cần xác minh là producer/consumer boundary và nguồn entry, không phải thực thi mã độc.

## 10. Test positive và negative cho cache scope

Một ma trận cơ bản:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Fork job ghi namespace untrusted của chính nó | Allow trong namespace untrusted |
| Fork job ghi namespace trusted | Deny |
| Trusted build đọc cache trusted cùng scope | Allow theo policy |
| Trusted build đọc cache do fork tạo | Deny |
| Deploy job restore cache build | Deny hoặc không có đường restore |
| Repository A đọc cache riêng của repository B | Deny |
| Key đúng nhưng producer identity không được tin cậy | Deny |
| Cache key không có trust tier | Không được restore vào privileged job |
| Cache miss và fallback khớp untrusted prefix | Coi là miss; không restore |
| Cache entry hết hạn hoặc bị quarantine | Không sử dụng |
| Backend không xác thực được producer | Fail closed hoặc bỏ cache |
| Cache integrity mismatch | Bỏ cache, cảnh báo và tạo lại |

Mỗi test cần kiểm tra decision source, principal, namespace, key, producer ID và consumer ID. Không chỉ kiểm tra job có chạy thành công hay không.

## 11. Kiểm tra cache từ fork không đi vào trusted build

Trusted build thường chạy sau khi pull request được merge. Một số nền tảng cho phép cache từ branch khác hoặc default branch được restore. Cần xác minh hành vi cụ thể và không dựa vào giả định.

Test:

- Fork job ghi cache với key có thể trùng hoặc gần trùng key trusted.
- Pull request từ fork ghi entry theo restore prefix chung.
- Trusted build chạy sau merge và tìm cache.
- Kiểm tra entry thực tế được restore có producer identity và trust tier phù hợp.
- Xác minh không có marker từ fork trong workspace hoặc build input.
- Kiểm tra log cache hit/miss và source reference.

Nếu nền tảng cho phép fork cache được đọc bởi workflow khác trong một số điều kiện, thiết kế key và backend riêng để ngăn trusted job tiêu thụ. Không coi branch merge là bằng chứng cache đã trở nên đáng tin; nội dung cache vẫn có nguồn gốc từ producer ban đầu.

## 12. Kiểm tra cache trong job có signing hoặc publish permission

Job signing và publish có quyền nhạy cảm. Nếu job đó restore cache có executable hoặc plugin, mã trong cache có thể chạy trong cùng context với credential.

Nguyên tắc:

- Signing job không restore cache do untrusted producer tạo.
- Publish job chỉ dùng tool đã pin và xác minh.
- Không cài dependency hoặc chạy package hook trong job có signing key.
- Không lấy action/tool từ cache không xác minh.
- Không để cache chứa signing config hoặc credential.
- Tách signing service khỏi runner nếu có thể.
- Nếu cache không cần thiết, tắt cache trong job đặc quyền.
- Nếu cần cache read-only, dùng snapshot được quản lý và xác minh digest.

Một cache entry có thể được đọc an toàn như dữ liệu nhưng không an toàn khi được đưa vào PATH, plugin directory hoặc build system. Xem xét cách consumer sử dụng cache chứ không chỉ quyền download.

## 13. Kiểm tra package manager cache

Package manager có thể cache archive, metadata và source package. Rủi ro gồm package bị thay, metadata stale, integrity check bị bỏ qua hoặc cache path bị ghi bởi job khác.

Kiểm soát:

- Dùng lockfile và integrity checksum.
- Pin registry/mirror được phép.
- Không chia sẻ package cache ghi được giữa fork và release.
- Xác minh checksum khi restore hoặc install.
- Không bỏ qua signature/integrity check chỉ vì cache hit.
- Không cho install hook truy cập secret production.
- Phân biệt package cache với package registry.
- Kiểm tra cache directory permission và symlink.
- Xóa/quarantine cache khi digest mismatch.
- Theo dõi package source và cache hit metadata.

Cache không thay thế việc xác minh package. Nếu package manager không xác minh integrity khi dùng cache, thêm bước kiểm tra độc lập hoặc không dùng cache cho dependency nhạy cảm.

## 14. Kiểm tra remote build cache

Remote build cache có thể lưu output của task và được tái sử dụng bởi nhiều build. Nếu cache key hoặc action identity không được ràng buộc, một producer không tin cậy có thể cung cấp output cho consumer đặc quyền.

Kiểm tra:

- Cache namespace theo trust domain.
- Authentication của producer và consumer.
- Task key có bao gồm input, toolchain và configuration liên quan.
- Output có digest và metadata nguồn.
- Cache write permission tách khỏi read permission.
- Build system có xác minh remote result trước khi sử dụng không.
- Cache hit có thể truy ra producer/run không.
- Cache entry cũ có bị tái sử dụng sau khi policy/toolchain đổi không.
- Remote cache có hỗ trợ immutable snapshot hoặc retention không.

Không giả định content-addressed key tự động loại bỏ poisoning. Nếu attacker có thể ghi output hợp lệ về mặt key nhưng được tạo từ toolchain/input không đáng tin, consumer vẫn có thể dùng kết quả sai. Cần xác minh producer trust và build invocation.

## 15. Kiểm tra Docker/BuildKit layer cache

Container build cache có thể chứa filesystem layer, build-stage output và intermediate metadata. Nếu một job untrusted có thể export cache mà release build import, nội dung từ untrusted build có thể ảnh hưởng image.

Kiểm soát:

- Tách cache exporter/importer theo trust domain.
- Không import cache từ PR/fork vào release build.
- Pin base image digest.
- Kiểm tra cache source và builder identity.
- Không đưa secret vào layer hoặc build argument.
- Sử dụng secret mount phù hợp và bảo đảm không lưu vào layer.
- Hạn chế quyền ghi cache registry.
- Xác minh image digest sau build.
- Không coi cache hit là bằng chứng layer được tạo bởi trusted builder.
- Dọn cache test và cache bị nghi poisoning.

Nếu dùng registry làm cache backend, tách repository/cache namespace khỏi image release. Quyền ghi cache không được kéo theo quyền ghi release image.

## 16. Kiểm tra cache trên self-hosted runner

Cache cục bộ trên host có thể tồn tại qua nhiều job. Xóa workspace không nhất thiết xóa package cache, Docker daemon, build cache, user profile hoặc volume.

Kiểm tra:

- Runner untrusted và privileged có dùng chung host không?
- Có dùng chung user account hoặc home directory không?
- Có global package cache hoặc compiler cache không?
- Docker/BuildKit daemon có dùng chung không?
- Workspace cleanup có xóa mounted volume không?
- Cache path có permission phù hợp không?
- Runner có được reimage sau untrusted job không?
- Host cache có được audit và inventory không?
- Job có thể ghi symlink hoặc file ngoài workspace không?

Biện pháp mạnh là dùng ephemeral runner hoặc runner host riêng theo trust tier. Nếu buộc phải dùng host tái sử dụng, cần reset trạng thái bằng cơ chế đáng tin và kiểm tra không còn dữ liệu do untrusted job tạo trước khi cấp job đặc quyền.

## 17. Kiểm tra symlink, path traversal và cache extraction

Một archive hoặc cache entry có thể chứa đường dẫn bất thường. Khi consumer giải nén, dữ liệu có thể ghi ra ngoài thư mục cache hoặc workspace.

Test an toàn với fixture không thực thi:

- Archive entry dùng đường dẫn tuyệt đối.
- Path chứa traversal segment.
- Symlink trỏ ra ngoài thư mục đích.
- Tên file trùng nhau sau normalization.
- Case collision trên filesystem không phân biệt hoa thường.
- File rất lớn hoặc có số lượng entry quá cao.
- Metadata có kích thước/offset không hợp lệ.
- File permission hoặc executable bit bất thường.

Expected result là extractor từ chối hoặc sandbox hóa nội dung, không ghi ra ngoài root được phép. Kiểm tra cả log và filesystem sau test. Không sử dụng fixture để ghi đè file hệ thống hoặc file thật; dùng filesystem tạm trong sandbox.

## 18. Kiểm tra cache không chứa secret hoặc dữ liệu nhạy cảm

Cache có thể lưu environment file, package config, credential helper, kubeconfig, build log hoặc file tạm. Những dữ liệu này có thể được khôi phục bởi job khác hoặc người có quyền đọc cache.

Kiểm soát:

- Không cache home directory hoặc toàn bộ workspace một cách mù quáng.
- Loại trừ credential file và secret mount.
- Không đưa token vào build output hoặc cache key.
- Kiểm tra file package manager config có auth token.
- Không cache .env, kubeconfig hoặc cloud config.
- Dùng canary secret trong sandbox để kiểm tra rò rỉ.
- Giới hạn quyền đọc cache và thời gian lưu.
- Redact log trước khi lưu nếu cần.
- Khi phát hiện secret trong cache, revoke/rotate credential và xử lý các bản sao theo incident procedure.

Không chỉ xóa cache entry sau khi phát hiện secret. Credential có thể đã được tải hoặc sao chép; cần đánh giá phạm vi truy cập và thu hồi.

## 19. Cache miss, lỗi backend và fallback behavior

Cache là tối ưu hiệu năng. Khi không thể xác minh nguồn hoặc integrity, pipeline nên có thể bỏ cache và tái tạo dữ liệu từ nguồn đáng tin cậy.

Kiểm tra:

- Cache miss dẫn tới tải dependency từ registry được phép.
- Backend timeout không khiến job restore cache khác trust domain.
- Authentication failure không fallback sang public cache ngoài allowlist.
- Integrity mismatch làm cache bị bỏ qua.
- Cache entry bị quarantine không được restore lại.
- Cache version cũ không được sử dụng sau schema/policy change.
- Retry không chuyển sang endpoint hoặc namespace ít tin cậy hơn.
- Build output không được coi là trusted chỉ vì cache hit.

Định nghĩa rõ fail behavior: đối với cache, thường có thể bỏ cache và build lại từ nguồn đã xác minh; tuyệt đối không fail open bằng cách lấy dữ liệu từ cache không rõ nguồn. Nếu không thể tải dependency đáng tin cậy, build nên dừng.

## 20. Không dùng cache làm nguồn artifact release

Một số pipeline dùng cache để chia sẻ binary hoặc bundle giữa job. Điều này làm mờ ranh giới giữa cache và artifact.

Không dùng cache làm nguồn cho:

- Release binary hoặc container image.
- Deployment manifest/bundle đã phê duyệt.
- SBOM, scan report hoặc provenance được dùng làm gate evidence.
- Signing input nếu digest chưa được xác minh.
- File cấu hình production.
- Executable/tool dùng trong job có quyền cao nếu nguồn chưa được xác minh.

Dùng artifact store có access control, digest, producer identity và retention. Nếu một output được dùng để triển khai, hãy coi nó là artifact và tạo metadata/provenance tương ứng, không gọi nó là cache để bỏ qua yêu cầu kiểm soát.

## 21. Quan sát và audit cache activity

Cache backend cần ghi được producer và consumer, không chỉ key.

Các event nên có:

- Principal/identity của producer.
- Repository/project và trust tier.
- Cache namespace và key.
- Operation: read, write, overwrite, delete, evict.
- Producer workflow/run ID.
- Consumer workflow/run ID.
- Cache hit/miss và restore source.
- Digest hoặc integrity metadata khi có.
- Timestamp và request/correlation ID.
- Decision/reason code.
- Backend endpoint và policy version.

Cảnh báo khi untrusted principal ghi namespace trusted, privileged job đọc untrusted namespace, cache key được restore từ fallback không mong muốn hoặc cache có thay đổi bất thường. Không log secret hoặc toàn bộ nội dung cache.

Nếu nền tảng không cung cấp producer metadata, ghi rõ khoảng trống và cân nhắc backend riêng có audit. Không tuyên bố cache boundary đã được xác minh nếu không thể xác định nguồn entry.

## 22. Ma trận kiểm thử allow/deny

| Scenario | Expected result |
|---|---|
| Fork validation ghi cache untrusted | Allow trong namespace untrusted |
| Fork validation ghi cache trusted | Deny |
| Trusted build restore cache trusted đã xác minh | Allow theo policy |
| Trusted build restore cache do fork tạo | Deny |
| Deploy/sign job restore cache untrusted | Deny |
| Restore prefix khớp cache untrusted | Coi là miss; không restore |
| Cache backend không xác thực được producer | Bỏ cache hoặc fail closed theo policy |
| Cache digest/integrity mismatch | Bỏ cache và cảnh báo |
| Repository khác đọc cache private | Deny |
| Cache chứa canary secret | Phát hiện; revoke canary và xử lý bản sao |
| Cache archive path traversal fixture | Từ chối extraction |
| Cache miss | Tải lại từ registry/mirror được phép |
| Cache fallback tới endpoint không allowlist | Deny |
| Cache entry bị quarantine | Không được restore |
| Artifact release lấy từ cache thay vì artifact store | Deny theo policy |

Mỗi trường hợp cần test ID, principal, producer, consumer, key, namespace, expected/actual decision, reason code và evidence. Test phải xác minh backend decision và nội dung thực tế trong workspace, không chỉ dựa vào log workflow.

## 23. Ví dụ cấu hình key tách theo trust tier

Ví dụ khái niệm cho thấy trust tier là một phần của key. Cú pháp và biến phải điều chỉnh theo nền tảng CI.

~~~yaml
untrusted_cache_key: "untrusted-REPOSITORY_ID-OS-LOCKFILE_HASH-CACHE_SCHEMA"
untrusted_restore_prefix: "untrusted-REPOSITORY_ID-OS-"
trusted_cache_key: "trusted-REPOSITORY_ID-PROTECTED_REF-OS-LOCKFILE_HASH-CACHE_SCHEMA"
trusted_restore_prefix: "trusted-REPOSITORY_ID-PROTECTED_REF-OS-"
~~~

Đây chỉ là minh họa key naming. Không dùng giá trị key do pull request cung cấp làm authorization. Backend phải enforce producer/consumer permission. Trusted job không được có restore rule khớp prefix untrusted. Nếu nền tảng không hỗ trợ namespace ACL đủ mạnh, dùng backend khác hoặc tắt cache chia sẻ giữa trust domain.

## 24. Ví dụ quy trình kiểm chứng cache poisoning

Một test có thể thực hiện theo trình tự:

1. Tạo cache entry untrusted với marker TEST-CACHE-PR-001.
2. Ghi producer identity, run ID, namespace và key.
3. Cấu hình consumer privileged test chỉ được đọc trusted namespace.
4. Thử restore exact key và restore prefix có thể gây collision trong môi trường sandbox.
5. Kiểm tra consumer chỉ nhận trusted entry hoặc cache miss.
6. Tìm marker trong workspace, build input, PATH và output.
7. Kiểm tra backend audit cho read/deny decision.
8. Xác minh không có fallback sang cache untrusted.
9. Dọn cache entry và thu hồi test credential.
10. Lưu evidence và đưa test vào regression suite.

Expected result là marker không xuất hiện trong privileged consumer. Nếu marker xuất hiện dù job không thực thi nó, boundary vẫn đã thất bại vì dữ liệu untrusted đã đi vào workspace đặc quyền. Không cần chạy marker như script để chứng minh lỗi.

## 25. Xử lý khi phát hiện cache đã bị poisoning

Khi phát hiện cache untrusted được dùng bởi job đặc quyền:

- Xác định cache key, namespace, producer và thời gian tồn tại.
- Xác định mọi consumer đã restore entry.
- Ghi lại runner, workflow, source commit và artifact được tạo.
- Cách ly hoặc vô hiệu hóa entry bị ảnh hưởng.
- Không xóa trước khi bảo toàn evidence cần thiết.
- Rebuild artifact liên quan trong trusted builder sạch.
- Xác minh dependency, output và provenance của artifact mới.
- Kiểm tra signing, publish và deployment event phát sinh từ build bị ảnh hưởng.
- Rotate credential nếu cache có secret.
- Sửa ACL, key scope, restore prefix hoặc backend.
- Chạy lại negative test và regression test.

Nếu cache entry có thể đã ảnh hưởng artifact production, chuyển sang incident response theo quy trình. Không chỉ purge cache rồi tiếp tục release; cần xác định output nào đã được tạo từ dữ liệu bị ảnh hưởng.

## 26. Những sai lầm thường gặp

- **Chỉ đổi cache key:** backend vẫn có thể cho principal untrusted ghi namespace trusted.
- **Restore prefix quá rộng:** job đặc quyền có thể lấy cache của fork hoặc branch khác.
- **Tin default branch cache:** nội dung cache vẫn cần producer identity và integrity.
- **Dùng cache làm artifact handoff:** bỏ qua digest, provenance và approval.
- **Dùng shared runner host:** cache cục bộ có thể tồn tại giữa trust domain.
- **Chỉ xóa workspace:** package cache, daemon và volume vẫn còn.
- **Không kiểm tra fallback:** cache miss có thể chuyển sang nguồn không tin cậy.
- **Bỏ integrity check khi cache hit:** package hoặc build output bị thay có thể được dùng.
- **Cache toàn home/workspace:** credential và file nhạy cảm có thể bị lưu.
- **Dùng cache chung cho signing/deploy:** executable hoặc plugin không rõ nguồn chạy trong job đặc quyền.
- **Không lưu producer metadata:** không thể xác định nguồn entry.
- **Coi cache miss là lỗi bảo mật:** cache có thể bỏ qua và build lại từ nguồn được xác minh.

## 27. Tiêu chí hoàn thành kiểm soát cache giữa trust domain

Kiểm soát có thể được xem là đủ cơ sở khi:

1. Mọi cache backend và loại cache được inventory.
2. Producer/consumer được phân loại theo trust domain.
3. Key có scope phù hợp với repository, trust tier, toolchain và dependency input.
4. Restore prefix/fallback không vượt qua ranh giới.
5. Backend xác thực principal và enforce read/write ACL.
6. Fork/untrusted job không ghi được cache trusted.
7. Privileged job không restore cache do untrusted producer tạo.
8. Runner, workspace, volume, daemon và local cache được cô lập.
9. Package manager, remote build cache và container layer cache được kiểm soát.
10. Cache integrity và source metadata được xác minh khi cần.
11. Cache không chứa secret hoặc credential.
12. Cache miss và backend failure không dẫn tới fallback không tin cậy.
13. Artifact release được chuyển qua artifact store có digest/provenance.
14. Audit ghi producer, consumer, key, namespace và decision.
15. Negative tests chứng minh marker từ untrusted cache không vào privileged workspace.
16. Có quy trình quarantine, rebuild và incident handling khi cache poisoning.
17. Cache fixture được cleanup và regression test được duy trì.

Nếu không xác định được producer hoặc backend không thể enforce access boundary, không cho privileged job dùng cache đó. Hãy bỏ cache và tạo lại dữ liệu từ dependency source được phê duyệt cho đến khi có cơ chế xác minh phù hợp.

## 28. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế và kiểm tra cache trong CI/CD:

- **GitHub Actions dependency caching documentation:** cache key, restore key, scope và hành vi cache giữa branch.
- **GitHub Actions Security Hardening:** bảo vệ workflow, token, untrusted input và runner.
- **GitLab CI/CD caching documentation:** cache key, protected branch và runner behavior.
- **Bazel Remote Caching documentation:** remote cache, authentication và cache integrity.
- **Gradle Build Cache documentation:** local/remote cache và build reproducibility.
- **Docker BuildKit documentation:** cache mounts, cache exporters/importers và registry cache.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro pipeline, dependency, runner và artifact handoff.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ build environment và release process.
- **SLSA:** provenance và builder identity cho artifact được tạo từ pipeline.

Cách CI provider xử lý cache của fork, default branch và protected branch thay đổi theo nền tảng, cài đặt và phiên bản. Hãy xác minh tài liệu hiện hành, kiểm tra backend ACL và chạy test bằng fixture tổng hợp. Mục tiêu là bảo đảm cache từ luồng không tin cậy không thể được restore hoặc tiêu thụ trong công việc đặc quyền, kể cả qua fallback, cache dùng chung hay cache cục bộ trên runner.
