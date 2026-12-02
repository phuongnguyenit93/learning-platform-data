# Đánh giá tác động với release, snapshot và phụ thuộc còn sử dụng

> **Chương:** Chính sách lưu giữ  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Nội dung bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt release, snapshot, proxy cache và artifact phụ trợ theo vòng đời sử dụng.
2. Đánh giá ảnh hưởng của retention policy tới ứng dụng đang build, release đã triển khai, rollback và khả năng tái lập.
3. Xác định dependency còn được tham chiếu trước khi xóa artifact.
4. Thiết kế retention khác nhau cho hosted, proxy, group và các format.
5. Phân biệt xóa component/asset với reclaim dung lượng blob store.
6. Thực hiện dry run, review, backup và cleanup có kiểm soát.
7. Xử lý trường hợp package metadata, manifest, checksum hoặc dependency bắc cầu bị thiếu sau cleanup.

## 1. Retention là quyết định về vòng đời artifact

Retention policy xác định artifact nào cần được giữ, trong bao lâu, theo điều kiện nào và ai được phép loại bỏ. Mục tiêu không chỉ là giảm dung lượng lưu trữ. Một chính sách tốt phải cân bằng:

- **Khả năng tái lập:** build cũ còn tải được đúng dependency đã dùng không?
- **Rollback:** phiên bản đang chạy hoặc phiên bản được phép quay lại có còn artifact không?
- **Tuân thủ và audit:** release, bằng chứng ký, SBOM và hồ sơ phê duyệt được giữ đủ lâu không?
- **Chi phí:** blob store, backup và thời gian quản trị có nằm trong ngân sách không?
- **Bảo mật:** artifact dễ tổn thương, bị thu hồi hoặc không còn được phép sử dụng được xử lý ra sao?
- **Tính sẵn sàng:** cleanup có làm gián đoạn build, deploy hoặc consumer đang tải package không?

Không nên chọn retention chỉ dựa trên tuổi file hoặc dung lượng lớn. Artifact mới có thể không còn được dùng; artifact rất cũ vẫn có thể là dependency bắt buộc để tái tạo một release được hỗ trợ.

## 2. Phân loại artifact trước khi đặt chính sách

Trước tiên phân loại theo vai trò và cách consumer tham chiếu:

| Loại | Ví dụ | Rủi ro khi xóa |
| --- | --- | --- |
| Stable release | Maven release, npm version, NuGet package, wheel, Go module version | Không build lại, cài đặt hoặc rollback được release cũ |
| Snapshot/CI build | Maven SNAPSHOT, nightly build, preview package | Mất build thử nghiệm hoặc đầu vào của một nhánh đang hoạt động |
| Proxy cache | Artifact tải từ Maven Central, npm registry, PyPI upstream | Phải tải lại từ upstream; upstream có thể unavailable hoặc nội dung đã bị gỡ |
| Container image | OCI manifest, layer, tag/digest | Deployment/rollback thất bại nếu manifest hoặc layer không còn |
| Raw bundle | Agent installer, firmware, deployment archive | Consumer theo URL path có thể không còn tải được |
| Release evidence | SBOM, signature, provenance, checksum, manifest | Mất khả năng xác minh nguồn gốc và audit artifact |
| Metadata/index | Package metadata, version index, release manifest | Client có thể không khám phá hoặc resolve được asset |

Không gộp tất cả vào một quy tắc kiểu “xóa sau 90 ngày”. Stable release, snapshot, proxy cache và evidence có mục đích khác nhau nên cần retention class riêng.

## 3. Release, snapshot và build tạm

### 3.1. Stable release

Stable release có version mà consumer pin hoặc production đang dùng. Chỉ được xóa khi policy sản phẩm, hợp đồng hỗ trợ và dependency impact analysis cho phép.

Thông tin cần xác định trước khi xóa:
- Version nào vẫn được triển khai ở production/staging hoặc môi trường khách hàng?
- Release nào nằm trong rollback window hoặc LTS/support window?
- Artifact có cần cho forensic, audit, rebuild hoặc compliance không?
- Có bản sao lưu/replica đã xác minh và có thể khôi phục không?
- Có consumer pin theo coordinate/version hoặc image digest không?

Với release bất biến, thông thường không ghi đè nội dung cùng version. Nếu một release bị thu hồi vì security issue, ưu tiên đánh dấu revoked/quarantined và chặn promotion/download theo quy trình; quyết định xóa phải cân nhắc khả năng điều tra và việc consumer cũ còn tham chiếu.

### 3.2. Snapshot và nightly build

Snapshot thường được cập nhật theo chu kỳ và không có cam kết ổn định như release. Có thể giữ snapshot gần đây theo số lượng hoặc thời gian, nhưng cần tránh xóa snapshot mà pipeline đang dùng làm đầu vào cho downstream build.

Ví dụ policy:

| Nhóm snapshot | Chính sách minh họa | Điều kiện bổ sung |
| --- | --- | --- |
| Pull request preview | Giữ 7–14 ngày | Không có release/deployment nào pin preview |
| Nightly integration | Giữ 30 ngày hoặc 20 bản gần nhất | Giữ bản gắn với incident/release candidate |
| Branch snapshot | Giữ theo vòng đời branch | Không xóa khi branch còn được hỗ trợ |
| Release candidate | Giữ hết release window và thời gian review | Có owner xác nhận kết quả cuối |

Đây là ví dụ để thiết kế, không phải retention mặc định của Nexus. Chọn thời gian theo tốc độ release, policy QA và nhu cầu điều tra của tổ chức.

### 3.3. CI artifact tạm

Build log, test report, package nội bộ tạm và artifact benchmark có thể có vòng đời ngắn. Tuy nhiên, nếu CI artifact được dùng làm bằng chứng release hoặc đầu vào promotion, hãy chuyển/lưu nó vào kho release evidence theo quy tắc có owner thay vì để một cleanup rule chung xóa mất.

## 4. Dependency còn sử dụng: điều kiện quan trọng nhất

Artifact không còn được tải trong vài tháng chưa chắc là artifact không còn được sử dụng. Consumer có thể đã cache dependency, triển khai lâu dài hoặc chỉ rollback khi sự cố xảy ra.

Dependency đang sử dụng có thể được nhận diện qua:

1. Release manifest hoặc SBOM của ứng dụng đã triển khai.
2. Lockfile và dependency graph của source branch còn được hỗ trợ.
3. Build manifest của pipeline trong thời gian retention.
4. Deployment inventory: version/container digest hiện đang chạy.
5. Release/rollback catalog và danh sách phiên bản còn được hỗ trợ.
6. Consumer access logs và download history, khi dữ liệu có sẵn.
7. Quan hệ package metadata hoặc dependency metadata theo format.

**Download gần đây không phải bằng chứng duy nhất về việc còn sử dụng.** Một artifact production có thể không được tải lại trong thời gian dài vì các node đã cache nó, nhưng vẫn cần giữ để rollback hoặc scale-out.

### 4.1. Reverse dependency impact

Trước khi xóa một library/package, phải hỏi ứng dụng hoặc release nào phụ thuộc vào nó. Đây là bài toán reverse dependency: từ artifact định xóa, tìm các consumer có dependency trực tiếp hoặc bắc cầu tới artifact đó.

Ví dụ:

~~~text
checkout-service:5.4.0
  └── platform-bom:3.2.0
       └── auth-client:2.1.7

admin-portal:8.6.0
  └── auth-client:2.1.7
~~~

Nếu xóa `auth-client:2.1.7`, cả hai release trên có thể không còn tái tạo được dependency graph, ngay cả khi artifact không được tải gần đây.

Nexus Search API có thể giúp tìm component/asset đang lưu; bản thân Search API không tự cung cấp một dependency graph hoàn chỉnh cho mọi format. Dependency inventory thường phải đến từ SBOM, lockfile, POM/package metadata, build manifest hoặc hệ thống catalog bên ngoài.

### 4.2. Tạo dependency impact report

Trước cleanup, lập bảng:

| Artifact dự kiến xóa | Consumer tham chiếu | Môi trường/version | Owner | Quyết định |
| --- | --- | --- | --- | --- |
| `auth-client:2.1.7` | checkout-service | Production 5.4.0 | Payments | Giữ |
| `auth-client:2.1.7` | admin-portal | Production 8.6.0 | Platform | Giữ |
| `preview-ui:0.9.0-rc.3` | Preview job đã hết hạn | Không còn deploy | Web team | Có thể xóa sau review |

Trường hợp không biết owner hoặc không thể xác định dependency, trạng thái nên là **unknown / hold**, không tự động chuyển thành eligible for deletion.

## 5. Repository type ảnh hưởng retention như thế nào?

| Repository type | Nội dung | Cách tiếp cận retention |
| --- | --- | --- |
| Hosted | Artifact tổ chức publish và sở hữu | Dựa trên release policy, support window, rollback, audit và dependency reachability |
| Proxy | Cache artifact từ upstream | Dựa trên cache policy, dung lượng, upstream availability và nhu cầu build/reproducibility |
| Group | Endpoint hợp nhất hosted/proxy | Không coi group là kho dữ liệu độc lập; đánh giá member repository thực sự lưu artifact |

Group repository thường không phải nơi lưu bản sao riêng của component member. Cleanup phải nhắm đúng hosted/proxy member chứa asset. Không chạy cleanup trên group như thể group là blob store riêng.

### 5.1. Hosted retention

Hosted repository là nguồn lưu artifact nội bộ. Phải phân biệt:
- Stable release đang hỗ trợ.
- Snapshot hoặc nightly build.
- Candidate/staging chưa được promote.
- Artifact bị thu hồi/quarantine.
- Evidence và metadata gắn với release.

Có thể tạo hosted repository riêng theo vòng đời để policy đơn giản hơn, ví dụ snapshots tách khỏi releases. Cần đánh giá ảnh hưởng đến client URL, group membership và quyền trước khi di chuyển.

### 5.2. Proxy cache retention

Proxy cache thường phục vụ tốc độ và khả năng hoạt động khi upstream chậm hoặc tạm unavailable. Xóa cache có thể khiến request kế tiếp phải tải lại từ upstream.

Trước khi giảm cache:
- Xác định upstream có đảm bảo giữ version đó không.
- Kiểm tra license/terms và quy tắc cache của upstream.
- Đánh giá nhu cầu build offline hoặc disaster recovery.
- Xem tần suất tải và dung lượng cache.
- Không xóa cache đang được consumer tải hoặc đang phục vụ build quan trọng.

Cache eviction không đồng nghĩa thu hồi một release nội bộ. Đừng áp dụng cùng retention target cho hosted release và proxy cache.

## 6. Cleanup policy và blob store compaction là hai việc khác nhau

Trong Nexus cần phân biệt hai giai đoạn:

| Hoạt động | Tác dụng | Kết quả |
| --- | --- | --- |
| Cleanup policy/task | Chọn component/asset phù hợp điều kiện và đánh dấu/xóa nội dung theo cơ chế Nexus | Artifact/component bị loại khỏi repository theo task behavior |
| Compact blob store | Thu hồi dung lượng vật lý từ blob store sau khi nội dung đã được xóa/không còn tham chiếu theo cơ chế lưu trữ | Dung lượng có thể được trả lại cho filesystem/object storage |

Chạy cleanup không nhất thiết làm dung lượng filesystem giảm ngay. Ngược lại, compact blob store không phải công cụ để chọn artifact nào nên bị xóa; nó xử lý storage sau các thao tác xóa/cleanup phù hợp.

Thứ tự và tên task cụ thể phụ thuộc Nexus version/blob store type. Xem tài liệu của đúng phiên bản và không chạy compaction như bước thay thế cleanup policy.

### 6.1. Cleanup policy không phải backup

Cleanup là hành động loại bỏ dữ liệu theo policy. Backup tạo bản sao có thể phục hồi. Nếu một policy chọn nhầm release, việc cleanup và compact có thể làm việc phục hồi khó hơn hoặc không thể thực hiện nếu bản backup không có.

Trước khi áp dụng rule destructive:
- Xác minh backup theo lịch và restore test.
- Chụp kết quả dry run/preview nếu version hỗ trợ.
- Lưu danh sách asset/component dự kiến bị tác động.
- Có người review cho release/evidence repository.
- Chạy ở phạm vi nhỏ trước.

## 7. Thiết kế retention policy theo điều kiện

Một policy cần được mô tả bằng điều kiện rõ ràng, tránh câu chung chung như “xóa package cũ”.

| Thuộc tính | Ví dụ |
| --- | --- |
| Repository scope | `maven-snapshots`, `npm-preview`, `docker-ci` |
| Component/asset scope | Snapshot/prerelease hoặc package theo format |
| Age/last downloaded | Lớn hơn số ngày đã chọn |
| Component count | Giữ N version gần nhất theo component |
| Tag/version pattern | Snapshot, preview, nightly hoặc release channel |
| Exclusion | Version được pin bởi release manifest/rollback catalog |
| Owner/approval | Team chịu trách nhiệm và người duyệt ngoại lệ |
| Review period | Ngày đánh giá lại policy |

Không phải mọi cleanup policy condition đều có cho mọi format hoặc Nexus edition. Tham số như last downloaded, component age, asset age, tag/version pattern và component count cần kiểm tra theo UI/task của instance.

### 7.1. Dùng age và count cùng nhau

Ví dụ: giữ 20 snapshot gần nhất và không xóa snapshot dưới 14 ngày. Cách kết hợp điều kiện phụ thuộc semantics của cleanup task: các điều kiện có thể được nối bằng AND/OR hoặc áp dụng theo selector/action khác nhau. Đọc mô tả rule trong UI/tài liệu và thử trên tập dữ liệu lab để xác nhận chính xác tập kết quả.

Không suy luận rằng “giữ 20” đồng nghĩa giữ 20 bản mới nhất của toàn repository; có thể scope là theo component hoặc theo selector. Hãy kiểm tra bằng các component có nhiều version trong dry run.

### 7.2. Exclusion và allowlist

Release được hỗ trợ dài hạn, version đang triển khai, artifact dùng cho rollback hoặc release evidence có thể cần exclusion/allowlist. Tuy nhiên, allowlist không nên phụ thuộc vào tên file do người dùng tự đặt nếu tên đó có thể bị thay.

Quản lý ngoại lệ bằng manifest/catalog có owner và thời hạn; rà soát ngoại lệ hết hạn để tránh giữ artifact vô thời hạn mà không còn lý do.

## 8. Khác biệt theo format

Retention theo format cần hiểu đơn vị xóa và quan hệ metadata:

| Format | Cần xem xét | Rủi ro nếu xóa không đầy đủ |
| --- | --- | --- |
| Maven | Component có POM, JAR, classifier và checksum | Thiếu asset làm resolve hoặc build thất bại |
| npm | Package name/version, tarball và package metadata | Metadata còn nhưng tarball mất hoặc ngược lại |
| Docker/OCI | Tag, manifest, config và shared layers | Tag/manifest tham chiếu layer không còn; deployment/rollback lỗi |
| NuGet | Package ID/version, `.nupkg` và metadata/feed | Restore version cũ thất bại |
| PyPI | Project/version, wheel và sdist | Mất binary cho platform hoặc source distribution |
| Go | Module path/version, `.info`, `.mod`, `.zip` và checksum behavior | Module download hoặc version listing thất bại |
| Raw | File path, manifest, checksum, signature và consumer URL | URL cố định hoặc release manifest trỏ tới file đã xóa |

Với Docker/OCI, layer có thể được dùng chung bởi nhiều manifest. Reclaim blob phải dựa trên cơ chế reference/garbage collection được Nexus hỗ trợ; không xóa file layer trực tiếp từ filesystem.

Với Maven/npm/NuGet/PyPI/Go, nên đánh giá component/version và toàn bộ asset liên quan theo semantics của format. Không thao tác trực tiếp blob file để tạo retention.

## 9. Metadata, index và cache sau cleanup

Package manager thường cần metadata để khám phá version và tải asset. Sau cleanup, phải xác minh:

- Component/version không còn được hiển thị như thể có thể tải nếu asset đã bị xóa.
- Search API và UI phản ánh trạng thái mong muốn sau khi task hoàn tất.
- Group member không còn đưa nội dung không hợp lệ tới consumer.
- Package metadata/index/cache được cập nhật theo cơ chế format và repository.
- Client cache không làm kết quả thử nghiệm gây hiểu nhầm.

Không chỉnh trực tiếp metadata/index trong blob store. Dùng cleanup/task/API được Nexus hỗ trợ và xác minh bằng client thật.

## 10. Quy trình đánh giá và thực thi cleanup

Áp dụng một chu trình có kiểm soát:

~~~mermaid
flowchart TD
    A["Đề xuất retention rule"] --> B["Chốt scope/repository/format"]
    B --> C["Inventory candidate artifacts"]
    C --> D["Dependency + release impact analysis"]
    D --> E{"Có consumer/rollback/audit dependency?"}
    E -->|Có hoặc unknown| F["Exclude / Hold / xin owner review"]
    E -->|Không| G["Dry run / preview kết quả"]
    G --> H["Review danh sách và backup/restore readiness"]
    H --> I{"Được phê duyệt?"}
    I -->|Không| J["Điều chỉnh policy"]
    J --> A
    I -->|Có| K["Chạy cleanup trong maintenance window"]
    K --> L["Verify consumer và repository state"]
    L --> M["Compact blob store theo hướng dẫn"]
    M --> N["Ghi audit và review policy"]
~~~

### 10.1. Các bước chi tiết

1. **Scope:** ghi Nexus instance, repository, format và loại artifact.
2. **Inventory:** lấy danh sách candidate, version, last download nếu có, size, checksum và owner.
3. **Dependency graph:** đối chiếu SBOM, lockfile, release manifest, deployment inventory và rollback catalog.
4. **Exclusion:** đưa release đang hỗ trợ hoặc chưa xác định dependency vào hold.
5. **Dry run:** tạo danh sách cụ thể sẽ bị tác động; không chỉ đọc biểu thức rule.
6. **Approval:** repository owner, service owner và storage/security owner review theo mức tác động.
7. **Backup readiness:** xác minh backup phù hợp và quy trình restore.
8. **Execution:** chạy cleanup theo scope nhỏ, giờ ít tải và có người theo dõi.
9. **Verification:** thử resolve/download version được giữ, xác nhận version dự kiến xóa không còn được phân phối.
10. **Compaction:** thực hiện theo thứ tự/task được Sonatype hỗ trợ cho storage type.
11. **Audit:** ghi policy version, task run, actor, candidate count, reclaimed bytes và ngoại lệ.

### 10.2. Không chạy trực tiếp trên production khi chưa có preview

Trong lab, tạo fixture gồm release cũ, release mới, snapshot, package có nhiều asset và artifact được một test consumer pin. Kiểm tra rule chọn gì trước khi chuyển sang production.

Nếu Nexus version không cung cấp preview/dry-run cho điều kiện đang dùng, tạo báo cáo candidate độc lập bằng Search API/inventory và review thủ công. Báo cáo này chỉ hỗ trợ quyết định; nó không thay thế semantics thật của cleanup engine. Hạn chế thời gian giữa inventory và execution vì repository có thể thay đổi.

## 11. Tái lập release và rollback

Retention phải được đánh giá cùng chính sách hỗ trợ release:

- Giữ toàn bộ dependency cần cho release đang supported hoặc LTS theo cam kết.
- Giữ container image theo digest mà deployment inventory đang chạy.
- Giữ release evidence cùng thời hạn audit tương ứng.
- Giữ artifact và dependency trong rollback window sau khi deploy version mới.
- Giữ bản phát hành cuối trước migration lớn nếu cần rollback dữ liệu hoặc service.
- Với dependency từ proxy, cân nhắc lưu/host lại dependency quan trọng nếu upstream không bảo đảm lâu dài và policy cho phép.

### 11.1. Rebuild không nhất thiết tương đương rollback

Build lại từ source cùng tag nhưng dependency upstream đã thay đổi, bị xóa hoặc không còn tải được có thể tạo ra output khác hoặc không build được. Giữ artifact binary release giúp rollback chính xác; giữ source và lockfile hỗ trợ tái lập; giữ provenance/SBOM hỗ trợ chứng minh đầu vào.

Vì vậy cần phân biệt:

| Mục tiêu | Cần giữ |
| --- | --- |
| Redeploy đúng binary đã phê duyệt | Artifact release và digest |
| Rebuild từ source | Source revision, toolchain, dependency và build recipe |
| Rollback production | Artifact/container digest đang được hỗ trợ và cấu hình triển khai |
| Audit/compliance | Artifact, signature, provenance, SBOM, approval record |

Chỉ giữ JAR/container nhưng xóa toàn bộ evidence có thể làm giảm khả năng audit; chỉ giữ source mà xóa dependency cũng chưa chắc tái lập được build.

## 12. Bảo mật, quarantine và legal/security hold

Không phải artifact cần loại bỏ nào cũng nên xóa ngay. Với package có lỗ hổng nghiêm trọng, license violation hoặc nguồn gốc đáng ngờ:

1. Xác định version/digest bị ảnh hưởng.
2. Ngăn publish/promote/deploy mới theo policy.
3. Quarantine hoặc hạn chế quyền truy cập nếu Nexus/version/workflow hỗ trợ.
4. Giữ evidence cần cho incident response, gồm digest, provenance, SBOM và upload/audit logs.
5. Xác định consumer/deployment đang dùng artifact.
6. Thay thế bằng version đã khắc phục và cập nhật release metadata.
7. Chỉ xóa theo retention/legal policy sau khi incident owner phê duyệt.

Legal hold, investigation hold hoặc security hold phải được ưu tiên hơn cleanup age/count thông thường. Nếu cleanup engine không hiểu hold metadata, cần cơ chế exclusion bên ngoài đã được kiểm thử.

## 13. Theo dõi hiệu quả retention

Theo dõi trước/sau cleanup:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Candidate component/asset count | Quy mô dữ liệu dự kiến xóa |
| Excluded/held count | Artifact được giữ vì dependency hoặc owner review |
| Cleanup task result | Thành công, lỗi và thời gian chạy |
| Blob store logical size | Dung lượng nội dung theo repository/storage |
| Physical storage used | Dung lượng thực sau compaction |
| Restore test result | Khả năng phục hồi artifact/evidence |
| Consumer failures | Resolve/download failure sau cleanup |
| Re-download from proxy | Mức cache miss/upstream dependency sau eviction |
| Exceptions age | Số ngoại lệ lâu chưa review |

Không coi dung lượng vật lý giảm là chỉ số thành công duy nhất. Nếu cleanup tiết kiệm dung lượng nhưng làm build/rollback thất bại, policy đã gây thiệt hại.

### 13.1. Lập lịch và quyền chạy task

Cleanup task nên có owner, lịch, scope, thông báo và runbook. Tách quyền tạo/sửa policy, quyền chạy task và quyền quản trị repository theo nhiệm vụ. Không cho release pipeline thường xuyên quyền xóa artifact hàng loạt.

Thử policy trong sandbox hoặc repository pilot, ghi lại task configuration và version Nexus. Sau upgrade, regression test selector/condition vì tên, behavior hoặc hỗ trợ format có thể đổi.

## 14. Bài thực hành: retention cho Maven releases và snapshots

**Bối cảnh:** Nexus có `maven-releases`, `maven-snapshots` và `maven-public` group. Một số service production vẫn phụ thuộc vào release cũ; snapshot CI được tạo mỗi ngày.

### Nhiệm vụ A — xây dependency inventory
1. Chọn một component Maven release có nhiều version.
2. Thu thập POM/dependency tree và release manifest của các service đang hỗ trợ.
3. Xác định version nào xuất hiện trong production, staging hoặc rollback catalog.
4. Gắn owner cho từng consumer và ghi version/digest được tham chiếu.
5. Phân loại artifact không xác định được dependency là `hold`.

### Nhiệm vụ B — đề xuất retention
1. Đặt policy riêng cho `maven-releases` và `maven-snapshots`.
2. Với release, giữ các version supported/LTS/rollback và evidence cần audit.
3. Với snapshot, đề xuất age/count policy theo branch/build lifecycle.
4. Ghi exclusion/allowlist và ngày review ngoại lệ.
5. Giải thích ảnh hưởng khi proxy cache mất dependency upstream.

### Nhiệm vụ C — mô phỏng cleanup
1. Tạo repository lab có release, snapshot và component nhiều asset.
2. Cấu hình cleanup policy candidate theo điều kiện đã chọn.
3. Chạy preview/dry run nếu phiên bản hỗ trợ; nếu không, lập candidate report độc lập.
4. Đối chiếu candidate với dependency inventory và rollback catalog.
5. Chạy cleanup trong lab.
6. Xác minh component/asset, Search API và Maven resolve sau cleanup.
7. Chạy blob store compaction theo hướng dẫn phiên bản và so logical/physical usage.

### Nhiệm vụ D — diễn tập rollback
1. Chọn một release được giữ và xác minh tải được qua group.
2. Khôi phục bản backup lab vào môi trường thử nghiệm cô lập.
3. Xác nhận artifact, metadata và evidence có thể dùng lại.
4. Ghi thời gian restore và những dependency ngoài Nexus còn cần.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository scope | Hosted/proxy/group và format |
| Retention class | Release, snapshot, proxy cache, evidence |
| Candidate count | Component/asset dự kiến bị tác động |
| Dependency analysis | SBOM/lockfile/POM/deployment references |
| Exclusions/holds | Version, lý do, owner và ngày review |
| Policy semantics | Selector/condition và AND/OR behavior đã xác minh |
| Dry run | Preview/report và người review |
| Execution | Task ID, thời gian, actor, result |
| Storage | Logical size và physical size trước/sau compact |
| Verification | Resolve/download, asset list và checksum |
| Recovery | Backup reference và restore test result |

### Câu hỏi tự đánh giá
1. Vì sao retention không thể chỉ dựa trên tuổi artifact?
2. Release và snapshot khác nhau về cam kết vòng đời như thế nào?
3. Vì sao download gần đây không phải cách duy nhất xác định artifact còn dùng?
4. Reverse dependency impact analysis cần những nguồn dữ liệu nào?
5. Khi không xác định được owner hoặc dependency, nên xử lý candidate ra sao?
6. Hosted, proxy và group có vai trò retention khác nhau thế nào?
7. Cleanup policy và blob store compaction khác nhau ở đâu?
8. Vì sao group không phải nơi lưu artifact độc lập cần cleanup riêng?
9. Vì sao một component có thể bị hỏng khi chỉ một asset bị xóa?
10. Docker tag, manifest và shared layer làm retention phức tạp ra sao?
11. Vì sao build lại không luôn tương đương redeploy binary release?
12. Cần xác minh những gì trước và sau khi thực hiện cleanup production?

## 15. Ghi nhớ

- **Retention phải tính đến dependency và khả năng rollback.** Artifact không được tải gần đây vẫn có thể đang được production, cache, release hoặc quy trình audit sử dụng.
- Phân loại stable release, snapshot/CI, proxy cache, container, Raw bundle và release evidence thành policy riêng.
- Trước khi xóa package, lập reverse dependency impact report từ SBOM, lockfile, POM/metadata, deployment inventory, release manifest và owner.
- Không xác định được consumer hoặc owner thì giữ ở trạng thái hold; không mặc định artifact đó an toàn để xóa.
- Hosted giữ artifact do tổ chức sở hữu; proxy cache có thể tải lại từ upstream; group là endpoint tổng hợp chứ không phải blob store độc lập.
- Cleanup policy chọn nội dung cần loại bỏ; blob store compaction thu hồi dung lượng vật lý sau đó. Hai hoạt động không thay thế nhau.
- Dùng dry run/preview, approval, backup/restore test, execution nhỏ và verification bằng package client sau cleanup.
- Giữ release và evidence theo support/audit window; xử lý security/legal hold trước cleanup thông thường.
- Đánh giá thành công bằng cả dung lượng, build/restore/rollback và consumer health, không chỉ số GB thu hồi.

## Tài liệu tham khảo

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)
- [Sonatype — Cleanup Tasks](https://help.sonatype.com/en/cleanup-tasks.html)
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)
- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)
- [CycloneDX — Specification](https://cyclonedx.org/specification/)
- [SPDX — Specification](https://spdx.github.io/spdx-spec/)
