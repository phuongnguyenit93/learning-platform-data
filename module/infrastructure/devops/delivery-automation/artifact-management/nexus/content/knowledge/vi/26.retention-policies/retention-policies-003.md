# Thiết kế chính sách theo tuổi, lần tải gần nhất và mẫu tên

## 1. Mục tiêu và nguyên tắc

Nexus Repository lưu nhiều loại artifact với vòng đời khác nhau: snapshot phục vụ build hằng ngày, release đang triển khai, package bên thứ ba được cache, container image của nhiều nhánh và file Raw phục vụ phát hành. Nếu giữ mọi phiên bản vô thời hạn, dung lượng tăng liên tục, backup lâu hơn và quản trị artifact khó khăn. Nếu xóa quá sớm, build cũ không tái lập được, rollback thất bại hoặc consumer đang hoạt động mất dependency.

Retention policy cần cân bằng ba mục tiêu:
- Giữ artifact còn được sử dụng, cần rollback hoặc phải bảo toàn theo audit/compliance.
- Dọn artifact tạm, cũ hoặc không còn được tham chiếu theo quy tắc giải thích được.
- Dự báo và kiểm soát dung lượng repository/blob store với tác động vận hành chấp nhận được.

Bài này hướng dẫn thiết kế chính sách theo **tuổi component**, **lần tải gần nhất** và **mẫu tên asset**, gắn chính sách vào repository và vận hành cleanup an toàn trong Nexus Repository.

**Phạm vi:** Cleanup criteria, format support, cách đánh giá component/asset, UI/API và task behavior phụ thuộc Nexus Repository version/edition. Mẫu tên và repository là ví dụ. Kiểm tra tài liệu của đúng phiên bản và xác nhận criteria trong UI trước production. Không giả định mọi format đều hỗ trợ cùng tiêu chí.

## 2. Phân biệt retention policy, cleanup policy và blob storage

Retention là chính sách tổ chức quyết định artifact nào phải giữ, bao lâu và ngoại lệ nào được áp dụng. Cleanup policy chuyển một phần quy tắc thành điều kiện để Nexus lựa chọn component/asset có thể xóa. Cleanup task thực thi việc dọn theo lịch hoặc thao tác quản trị được hỗ trợ.

```mermaid
flowchart TD
    A["Inventory và phân loại artifact"] --> B["Retention rules và exceptions"]
    B --> C["Nexus cleanup policy criteria"]
    C --> D["Review scope và test candidates"]
    D --> E["Cleanup task"]
    E --> F["Component/asset bị xóa khỏi repository"]
    F --> G["Blob store maintenance/compaction"]
    G --> H["Theo dõi dung lượng và audit"]
```

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Retention rule | Quyết định nghiệp vụ phải giữ/xóa | Giữ release production ít nhất 12 tháng |
| Cleanup policy | Tiêu chí Nexus chọn nội dung có thể cleanup | Component cũ hơn 90 ngày, chưa download 60 ngày |
| Blob store maintenance | Thu hồi/tái sử dụng vùng lưu trữ sau cleanup theo cơ chế sản phẩm | Compaction theo hướng dẫn Nexus |

Xóa component khỏi repository không đồng nghĩa filesystem giảm dung lượng tức thì. Blob store có thể cần tác vụ maintenance/compaction riêng; cách làm phụ thuộc backend và version. Không xóa trực tiếp file blob, database record hoặc thư mục storage để thay cleanup task.

## 3. Kiểm kê và phân loại artifact

Không thiết kế retention bằng một con số ngày cho mọi repository. Trước tiên, phân loại theo vai trò, owner, mức độ quan trọng, khả năng tái tạo và yêu cầu lưu giữ.

| Nhóm artifact | Ví dụ | Rủi ro nếu xóa sớm | Hướng retention khởi điểm |
| --- | --- | --- | --- |
| Snapshot/dev build | Maven SNAPSHOT, npm prerelease | Mất môi trường test hoặc build gần đây | Giữ ngắn, cleanup theo tuổi |
| CI temporary | Build theo branch/PR, test image | Chiếm dung lượng, ít giá trị lâu dài | Giữ theo lifecycle của CI |
| Release chính thức | JAR, npm version, installer | Mất deploy/rollback | Theo support và policy |
| Container image | Build tag theo commit/release | Mất image đang chạy hoặc rollback | Giữ digest đang deploy và rollback |
| Proxy cache | Dependency bên thứ ba | Build không lấy được package đã cache | Theo cache usage và khả năng tải lại |
| SBOM/provenance/signature | Release evidence | Mất khả năng điều tra/audit | Giữ cùng hoặc lâu hơn artifact |
| Raw release bundle | Binary, checksum, manifest | Mất installer/release | Theo hợp đồng, rollback, compliance |
| Quarantined artifact | Package bị từ chối/nghi ngờ | Mất bằng chứng incident | Theo security/legal hold |

Đặt owner cho từng repository hoặc nhóm path. Artifact không có owner và mục đích rõ ràng rất khó đánh giá khi cleanup.

### 3.1. Nguồn sự thật về việc sử dụng

Artifact có thể được tải gần đây nhưng không còn triển khai; cũng có thể được triển khai lâu dài nhưng không có lượt tải mới vì node đã cache hoặc không pull lại. Last downloaded là tín hiệu sử dụng, không phải bằng chứng đầy đủ artifact còn an toàn để xóa.

Đối chiếu với:
- Deployment inventory và image digest đang chạy.
- Release manifest, rollback plan và version còn hỗ trợ.
- Build dependency graph hoặc lockfile còn tham chiếu.
- Chủ sở hữu sản phẩm và thời hạn hỗ trợ.
- Legal hold, audit và security incident.
- Lịch sử pull/download cùng cách client cache hoạt động.

Không dùng trường last downloaded đơn lẻ để xóa artifact production đang được tham chiếu.

## 4. Thiết kế theo tuổi component

Tuổi component thường là thời gian từ lúc component được tạo/đưa vào repository theo dữ liệu Nexus cung cấp. Cần phân biệt tuổi component với thời điểm upload lại asset, thời điểm build source hoặc thời điểm package được triển khai. Xác minh định nghĩa chính xác của tiêu chí age trong Nexus version.

| Repository class | Age threshold minh họa | Hành động dự kiến |
| --- | ---: | --- |
| PR/branch snapshots | 14 ngày | Cleanup component cũ hơn ngưỡng nếu không có hold |
| CI temporary artifacts | 7 ngày sau build | Xóa theo owner/job lifecycle |
| Development snapshots | 30 ngày | Giữ cửa sổ gần đây |
| Proxy cache | 90 ngày | Cleanup nội dung cũ nếu upstream/rebuild policy cho phép |
| Release candidate chưa promote | 30 ngày | Xóa nếu không có approval/hold |
| Production release | Không áp age cleanup chung | Giữ theo support/audit policy |

Các ngưỡng chỉ là ví dụ khởi điểm, không phải yêu cầu pháp quy hoặc default Nexus. Ngưỡng thực tế dựa vào cadence, thời gian rollback, SLA, dung lượng và yêu cầu khách hàng.

### 4.1. Age phù hợp khi nào?

Age hữu ích cho snapshot không còn được build sử dụng, PR build đã đóng, temporary package sau test, candidate bị bỏ và cache cũ có thể tải lại từ upstream.

Age kém phù hợp làm điều kiện duy nhất cho release production có thể cần rollback, artifact nằm trong deployment inventory, evidence compliance, package khó tải lại do upstream retention/license hoặc image digest đang deploy nhưng tag cũ.

### 4.2. Giữ một số phiên bản gần nhất

Nhiều tổ chức muốn giữ N release gần nhất thay vì chỉ dùng số ngày. Đây là quy tắc nghiệp vụ hữu ích, nhưng không giả định cleanup criteria của mọi Nexus version có điều kiện “keep last N” cho mọi format. Nếu không có chức năng phù hợp, thực hiện selection ở release automation/API được hỗ trợ, hoặc dùng repository separation và approval.

Trước khi xóa theo age, xác định phiên bản đang deployed, phiên bản rollback được phê duyệt và release còn trong support window.

## 5. Thiết kế theo lần tải gần nhất

Last downloaded giúp nhận diện component/asset lâu không được consumer request. Tiêu chí này hữu ích với proxy cache hoặc repository có nhiều dependency; một số version/format có thể cung cấp trường này trong cleanup policy.

Ví dụ rule:
- Proxy Maven: cân nhắc cleanup component không được tải trong 120 ngày.
- Proxy npm: cân nhắc cleanup package không được tải trong 90 ngày.
- Development artifacts: cleanup nếu không download trong 30 ngày và đủ tuổi tối thiểu.
- Production releases: không dùng last downloaded làm điều kiện xóa duy nhất.

### 5.1. Last downloaded không đồng nghĩa last used

Các trường hợp làm tín hiệu thiếu chính xác:
- Client dùng local cache nên không request Nexus.
- CI restore từ runner cache hoặc dependency mirror khác.
- Container node tiếp tục chạy image đã pull trước đó mà không pull lại.
- Artifact được deploy ở hệ thống offline hoặc môi trường cô lập.
- Metadata last-download không cập nhật theo cách người vận hành kỳ vọng.
- Request đi qua group/proxy hoặc endpoint khác với repository đang kiểm tra.

Với artifact quan trọng, đối chiếu deployment inventory và owner trước cleanup. Nếu không có dữ liệu sử dụng đáng tin, dùng retention bảo thủ hơn hoặc yêu cầu approval.

### 5.2. Kết hợp age và last downloaded

Dùng hai điều kiện có thể giảm false positive, ví dụ:
- Component cũ hơn 90 ngày **và**
- Không được download trong 60 ngày.

Ý nghĩa logic cần xác minh trong UI: policy có thể kết hợp criteria bằng AND hoặc cơ chế khác. Kiểm biểu thức policy và kết quả preview/test trên đúng version.

Không dùng last downloaded gần đây để vô hiệu hóa mọi hard cap nếu retention có yêu cầu, và không dùng age đơn độc khi cần bảo vệ dependency đang hoạt động.

## 6. Thiết kế theo mẫu tên asset

Tên asset/path thường chứa thông tin retention như branch, build number, version, platform hoặc loại file. Matcher theo tên có thể khoanh vùng nhóm artifact cần cleanup nếu format và version Nexus hỗ trợ tiêu chí này.

Ví dụ naming convention:

```text
payments-api/
  snapshots/
    2.8.0-SNAPSHOT/
      payments-api-2.8.0-20261130.184500-12.jar
  ci/
    pr-1842/
      build-391/
        payments-api-pr1842.tar.gz
  releases/
    2.7.1/
      payments-api-2.7.1.tar.gz
      payments-api-2.7.1.cdx.json
      SHA256SUMS
```

Có thể dùng convention để phân nhóm:
- pr- hoặc branch- cho artifact ngắn hạn.
- SNAPSHOT cho snapshot.
- build- hoặc commit identifier cho CI output.
- releases/ hoặc version release cho artifact cần giữ lâu.
- .cdx.json, .spdx.json, SHA256SUMS cho evidence liên kết release.

### 6.1. Regex và ranh giới tên

Nếu matcher dùng regular expression, viết pattern hẹp và test match/non-match. Ví dụ khái niệm cho tên CI build:

```regex
^payments-api-ci-pr-[0-9]+-build-[0-9]+\.tar\.gz$
```

Pattern phải phù hợp chuỗi Nexus thực sự đưa vào matcher: asset name, path, component name hay field khác. Không giả định regex áp vào full path nếu UI chỉ áp vào filename.

| Tên | Kết quả mong đợi |
| --- | --- |
| payments-api-ci-pr-1842-build-391.tar.gz | Match |
| payments-api-release-2.7.1.tar.gz | Không match |
| payments-api-ci-pr-1842-build-391.tar.gz.sig | Không match nếu policy chỉ nhắm tar.gz |
| other-service-ci-pr-1842-build-391.tar.gz | Không match |
| payments-api-ci-pr-x-build-391.tar.gz | Không match |

Chú ý escape dấu chấm, neo đầu/cuối, phân biệt hoa/thường và regex engine thực tế. Tránh pattern .* chung cho repository có nhiều team.

### 6.2. Naming convention phải ổn định

Regex retention phụ thuộc convention. Trước khi triển khai:
- Chuẩn hóa tên artifact giữa các team.
- Quy định cách ghi version, branch, PR, platform và build ID.
- Không tái sử dụng release path cho artifact tạm.
- Định kỳ kiểm tra asset không theo convention.
- Quản lý thay đổi regex như một thay đổi có thể xóa dữ liệu.

Nếu naming convention đổi, policy cũ có thể ngừng match hoặc match nhầm release. Test dữ liệu cũ và mới trước khi bật cleanup.

## 7. Kết hợp ba tiêu chí thành policy

Age, last downloaded và asset name trả lời các câu hỏi khác nhau:
- Age: nội dung đã tồn tại bao lâu?
- Last downloaded: consumer có request nội dung gần đây không?
- Name matcher: nội dung thuộc nhóm naming nào?

| Policy | Age | Last downloaded | Name matcher | Phạm vi |
| --- | --- | --- | --- | --- |
| PR build cleanup | Trên 14 ngày | Không bắt buộc | pr-/build- | CI artifacts |
| Snapshot cleanup | Trên 30 ngày | Trên 14 ngày không được tải | Có thể lọc SNAPSHOT | Maven snapshots |
| Proxy cache cleanup | Theo cache lifecycle | Trên 90 ngày không được tải | Không cần nếu repository tách | Proxy repositories |
| Abandoned candidate | Trên 30 ngày | Không bắt buộc | candidate/build naming | Candidate repo |
| Production release | Không dùng age chung | Không dùng last-download riêng lẻ | Exclude release path | Release repositories |

Bảng minh họa logic mong muốn, không phải cú pháp UI/AND/OR chính thức. Phải ánh xạ thành tiêu chí Nexus version hỗ trợ. Nếu policy không thể biểu diễn chính xác hoặc thiếu exception cần thiết, tách repository hoặc xử lý qua automation có kiểm soát.

### 7.1. Exception và hold

Trước cleanup, loại trừ release đang deployed, digest/version trong rollback window, artifact legal/audit hold, artifact đang điều tra security incident, release khách hàng còn sử dụng, SBOM/signature/provenance/manifest cần giữ cùng artifact và package không thể tái tạo/tải lại.

Nexus cleanup criteria có thể không tự hiểu deployment inventory hay legal hold. Duy trì allowlist/hold ở release governance và kiểm tra trước khi cleanup.

## 8. Ánh xạ policy vào repository

| Repository | Policy gợi ý | Ghi chú |
| --- | --- | --- |
| maven-snapshots | Age + last downloaded nếu hỗ trợ | Giữ snapshot còn dùng |
| maven-releases | Rất bảo thủ hoặc không cleanup tự động | Giữ release hỗ trợ/rollback |
| npm-proxy | Last downloaded + tuổi tối thiểu | Xác nhận upstream tải lại |
| npm-hosted-releases | Giữ theo version/support | Không xóa package đã phát hành |
| docker-dev | Age/usage theo build tag | Đối chiếu digest đang deploy |
| docker-releases | Giữ digest deploy và rollback | Tag không đủ để nhận diện image |
| raw-ci | Asset name + age | Chỉ nhắm CI/PR file |
| raw-releases | Không dùng regex cleanup chung | Giữ bundle, SBOM, checksum |

Tên là ví dụ. Policy assignment có thể khác theo sản phẩm. Kiểm tra repository thực tế và bảo đảm release repository không nhận policy của snapshot.

### 8.1. Proxy và hosted có rủi ro khác nhau

Proxy cache có thể tải lại dependency từ upstream, nhưng không bảo đảm upstream giữ vô hạn hoặc package còn truy cập. Hosted artifact có thể là nguồn duy nhất của binary nội bộ. Không áp cùng retention chỉ vì hai repository cùng format.

Với proxy, xem upstream availability, license, SLA và tác động cache eviction tới outage upstream. Với hosted, kiểm retention theo support/rollback, giữ release được duyệt và evidence, kiểm delete/overwrite policy.

## 9. Cấu hình cleanup policy và task trong Nexus

Tên menu và criteria khác theo version. Trong UI quản trị, tìm phần Cleanup Policies và Tasks hoặc chức năng tương ứng theo tài liệu.

Quy trình:
1. Kiểm version/edition và repository format hỗ trợ.
2. Kiểm tiêu chí hiện có: component age, last downloaded, asset name matcher hoặc tiêu chí khác.
3. Tạo policy có tên, owner và mục đích.
4. Nhập thresholds/matcher đã review.
5. Gắn policy vào đúng repository theo UI.
6. Tạo/chọn cleanup task được tài liệu hỗ trợ.
7. Chạy preview/test nếu có; nếu không, dùng sandbox repository và candidate review.
8. Chỉ thực thi production sau approval.
9. Theo dõi task result, số component/asset và storage metric.

Không giả định policy tự chạy khi được tạo. Xác định task thực thi, lịch, timezone, concurrency và log. Không gọi API nội bộ chưa công bố để ép cleanup.

### 9.1. Preview và dry-run

Nếu Nexus version có preview/test mode, dùng để kiểm candidate list trước khi xóa. Nếu không, tạo repository sandbox với dữ liệu đại diện hoặc test policy bằng dataset không quan trọng. Lưu danh sách dự kiến xóa và người review.

Candidate review nên có repository/format, component name/version, asset path/name, age/last downloaded, lý do match, exception/hold, owner và approval.

Policy chưa có candidate list hoặc chưa test không nên bật lịch tự động trên release data.

### 9.2. Lập lịch

- CI/PR artifacts có thể cleanup hằng ngày hoặc vài ngày/lần.
- Proxy cache có thể cleanup hằng tuần/tháng.
- Release cleanup phải qua review/change control nếu policy cho phép.
- Tránh chạy cleanup cùng thời điểm backup, restore test hoặc storage migration nếu tài liệu sản phẩm khuyến cáo.

Thời gian và concurrency dựa vào dung lượng, tải Nexus và cửa sổ vận hành. Theo dõi task duration và backlog.

## 10. Xóa component, asset và giải phóng dung lượng

Cleanup xóa component/assets theo semantics repository format. Quan hệ giữa component và nhiều asset cần được hiểu trước.

Maven component có thể gồm POM, JAR, sources, javadoc và checksum. Với Docker image, manifest có thể tham chiếu layers/blob dùng chung với image khác. Với Raw, một path có thể gồm binary, SBOM và checksum nhưng không nhất thiết là component theo nghĩa package format.

Trước khi bật policy:
- Kiểm tra đơn vị cleanup là component hay asset.
- Xem component có nhiều asset/variant không.
- Đảm bảo SBOM, signature, checksum và release manifest không bị tách khỏi subject ngoài ý muốn.
- Xác minh blob có được nhiều manifest/reference dùng chung.
- Test repository format cụ thể.

### 10.1. Cleanup không đồng nghĩa giảm disk ngay

Sau khi Nexus loại bỏ metadata/content, blob store có thể cần compact/reconcile theo task được hỗ trợ mới reclaim/reuse dung lượng. Quy trình phụ thuộc blob store type/version. Không xóa blob trực tiếp, không chạy SQL tự chế và không dọn thư mục storage bằng filesystem command.

Theo dõi repository/component count, blob store used/free space, cleanup task success/failure/duration, compaction status, filesystem volume và growth rate. Nếu cleanup thành công nhưng disk chưa giảm, kiểm tra storage maintenance theo tài liệu thay vì chạy cleanup liên tục.

## 11. Bảo vệ release, rollback và dependency đang dùng

Release retention nên dựa vào thời gian hỗ trợ và nghĩa vụ vận hành:
- Giữ phiên bản production hiện tại.
- Giữ một hoặc nhiều phiên bản rollback đã phê duyệt.
- Giữ release còn trong support window.
- Giữ artifact khách hàng đang dùng theo hợp đồng.
- Giữ SBOM/signature/provenance cùng evidence.
- Giữ artifact theo legal/audit hold.
- Chỉ cleanup release khi owner xác nhận không còn deployment/reference.

Với Docker, ghi digest đang deploy chứ không chỉ tag. Với Maven/npm/NuGet, lưu exact version và checksum trong deployment manifest. Với Raw, lưu full path/hash. Dữ liệu này tạo danh sách hold mà age/last downloaded không thể tự suy ra.

### 11.1. Exception registry

Có thể duy trì release hold inventory ngoài Nexus với repository/format, coordinates/path/digest, owner/lý do, release/deployment ID, ngày bắt đầu/review, approver và điều kiện hết hạn/gỡ hold.

Automation cần kiểm inventory này trước cleanup nếu Nexus không có exception mechanism phù hợp. Bảo vệ inventory và audit mọi thay đổi.

## 12. Kiểm thử policy trước production

Dataset đại diện nên có artifact mới/cũ, download gần đây/không gần đây, filename match/non-match, release có tên gần giống CI, component nhiều assets, SBOM/checksum/signature, artifact đang deploy/rollback hold và package proxy có upstream unavailable.

| Test case | Age | Last downloaded | Name | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| PR build cũ | 20 ngày | 18 ngày | Match CI | Candidate |
| PR build mới | 2 ngày | 1 ngày | Match CI | Keep |
| Release cũ | 400 ngày | 200 ngày | Match release | Keep nếu policy release yêu cầu |
| Artifact vừa được dùng | 120 ngày | 2 ngày | Match CI | Theo logic đã duyệt |
| Filename khác service | 60 ngày | 45 ngày | Non-match | Keep |
| SBOM của release hold | 500 ngày | Không có | Match sidecar | Keep theo hold |
| Proxy package cũ | 150 ngày | 120 ngày | Any | Candidate nếu upstream/rebuild policy cho phép |

Expected outcomes chỉ minh họa; thay đổi theo AND/OR, criteria và exception implementation thực tế.

### 12.1. Canary rollout

1. Sandbox với dữ liệu giả lập.
2. Một repository CI không quan trọng.
3. Một nhóm repository development.
4. Proxy cache sau khi kiểm upstream dependency.
5. Hosted release chỉ khi có policy và owner duyệt riêng.

Sau mỗi bước, so candidate count, số file bị xóa, task duration, storage metrics và phản hồi consumer. Không mở rộng toàn bộ repository cùng lúc chỉ vì policy chạy thành công ở sandbox.

## 13. Monitoring, báo cáo và review

Theo dõi tổng dung lượng theo blob store/repository, tốc độ tăng theo tuần/tháng, component/asset cleanup theo policy, task failure/skipped items/duration, repository chưa gắn policy, release hold quá hạn, dependency bị xóa nhưng consumer vẫn yêu cầu, backup size và restore time.

Báo cáo retention cần giải thích:
- Policy nào tác động repository nào.
- Điều kiện nào làm artifact đủ điều kiện xóa.
- Có bao nhiêu candidate và bao nhiêu item bị cleanup.
- Exception nào được giữ và vì sao.
- Dung lượng reclaim/reuse đã quan sát.
- Ai phê duyệt và task chạy khi nào.

### 13.1. Review ngưỡng

Review age/last-download threshold khi thay đổi release cadence, SLA/support/rollback window, build reproducibility, upstream retention/availability, storage/backup, compliance hoặc Nexus version/format support.

Không tăng ngưỡng cleanup chỉ để giải quyết thiếu disk ngắn hạn trước khi kiểm artifact đang deployed và backup/restore.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Policy không có candidate | Criteria quá hẹp, sai format hoặc naming | Kiểm field hỗ trợ và mẫu tên/path |
| Candidate nhiều bất thường | Regex rộng, threshold sai hoặc assignment nhầm repo | Dừng task, kiểm expression/scope |
| Release bị đưa vào cleanup | Policy chung gắn nhầm release repo hoặc thiếu hold | Dừng lịch liên quan, kiểm candidate/restore |
| Artifact không xóa dù đủ tuổi | Last downloaded gần đây hoặc logic criteria khác | Kiểm metadata và AND/OR |
| Regex không match | Matcher áp vào field khác hoặc escape sai | Xác minh asset name/path và regex engine |
| Một format lỗi | Format-specific criteria/behavior | Kiểm version support, test riêng |
| Cleanup task thất bại | Storage, DB, permission hoặc task contention | Task/Nexus logs, DB/blob health |
| Cleanup xong disk không giảm | Blob store cần compaction/maintenance | Theo dõi maintenance task theo tài liệu |
| Consumer build lỗi sau cleanup | Dependency vẫn dùng hoặc upstream down | Exact component và restore path |
| SBOM/signature mất cùng artifact | Component grouping/cleanup scope chưa rõ | Rà companion assets và hold |
| Cleanup chạy lâu | Candidate volume lớn hoặc storage contention | Chia scope, chọn lịch, đánh giá tài nguyên |
| Kết quả khác giữa lần chạy | Last-download/repository data thay đổi | Snapshot candidate và timestamp |

### 14.1. Runbook khi xóa nhầm

1. Dừng/vô hiệu hóa cleanup schedule hoặc policy assignment theo change process.
2. Ghi repository, component/asset identity, policy, task ID và timestamp.
3. Xác định consumer/deployment bị ảnh hưởng.
4. Kiểm backup/snapshot có thể phục hồi theo quy trình Nexus.
5. Không chép blob trực tiếp vào storage hoặc sửa DB bằng tay.
6. Phục hồi qua restore/import được hỗ trợ hoặc republish từ nguồn tin cậy.
7. Xác minh digest, metadata, SBOM/signature và quyền.
8. Test consumer restore/pull/download.
9. Điều chỉnh policy, exception và test ở staging.
10. Ghi incident, root cause, owner và hành động phòng ngừa.

Với package proxy có thể tải lại từ upstream, xác nhận đúng version và checksum trước khi coi cache đã phục hồi.

## 15. Tình huống thực hành

**Tình huống A.** Maven snapshot cũ hơn 30 ngày nhưng nhánh CI vẫn restore.

**Đáp án:** Last downloaded gần đây hoặc build reference cần xem xét. Kiểm request metadata và owner; không chỉ nhìn tuổi component.

**Tình huống B.** Regex cleanup match cả release và PR build.

**Đáp án:** Dừng policy, lấy candidate list và kiểm field matcher. Neo pattern, giới hạn prefix/suffix và test negative examples trước khi bật lại.

**Tình huống C.** Docker tag cũ nhưng digest vẫn chạy production.

**Đáp án:** Last downloaded có thể cũ vì node đã pull trước đó. Đối chiếu deployment inventory theo digest và đưa digest đang deploy/rollback vào hold.

**Tình huống D.** Cleanup proxy package nhưng upstream đã bỏ version đó.

**Đáp án:** Package không chắc tải lại được. Kiểm upstream availability/SLA và build reproducibility; giữ version cần cho build cũ hoặc backup trước cleanup.

**Tình huống E.** Cleanup task success nhưng blob store vẫn gần như không đổi dung lượng.

**Đáp án:** Cleanup và storage compaction là hai bước. Kiểm maintenance/compaction phù hợp blob store/version; không xóa blob thủ công.

**Tình huống F.** SBOM release bị xóa do filename match regex CI.

**Đáp án:** Naming convention/matcher đã bao gồm release evidence. Điều chỉnh path/regex, thêm hold và xác minh artifact, SBOM, signature, manifest được giữ cùng nhau.

**Tình huống G.** Policy age + last downloaded không cho kết quả dự kiến.

**Đáp án:** Kiểm criteria kết hợp AND/OR theo UI/version, timestamp/timezone, field đo ở component hay asset. Thử sandbox trước production.

## 16. Checklist nghiệm thu retention policy

- [ ] Repository phân loại theo hosted/proxy và vòng đời artifact.
- [ ] Có owner, retention rationale và exception/hold process.
- [ ] Age threshold phản ánh support/rollback/build window.
- [ ] Last downloaded được hiểu như tín hiệu request, không phải bằng chứng deploy.
- [ ] Đã kiểm client cache và deployment inventory.
- [ ] Asset-name matcher áp vào đúng field trong Nexus version.
- [ ] Regex có ranh giới chặt và positive/negative tests.
- [ ] Xác minh format/version hỗ trợ từng cleanup criterion.
- [ ] Policy gắn đúng repository; release repo không nhận rule CI.
- [ ] Component nhiều assets, SBOM, checksum, signature đã được test.
- [ ] Candidate preview/dry-run hoặc sandbox review đạt.
- [ ] Có exception cho deployed, rollback, legal/security hold và release evidence.
- [ ] Cleanup task có owner, schedule, concurrency và log review.
- [ ] Blob store compaction/maintenance được hiểu là bước riêng nếu cần.
- [ ] Backup/restore đã thử và có runbook xóa nhầm.
- [ ] Có canary rollout và monitoring dung lượng/task.
- [ ] Policy được review khi đổi Nexus version, format hoặc naming convention.

## 17. Kết luận

Retention hiệu quả cần kết hợp vòng đời nghiệp vụ với tín hiệu kỹ thuật. Tuổi component giúp dọn artifact đã tồn tại lâu; last downloaded cho thấy nội dung có được request gần đây; asset-name matcher khoanh vùng CI, snapshot hoặc loại file theo convention. Mỗi tiêu chí có giới hạn và phải được kiểm tra theo repository format/Nexus version.

Hãy phân loại repository, đặt owner, bảo vệ release/deployment/rollback bằng exception hoặc hold, test candidate list trước cleanup và triển khai theo canary. Sau khi xóa, theo dõi blob store maintenance riêng; không thao tác trực tiếp file blob hoặc database. Khi age, usage, naming, approval và backup được quản lý cùng nhau, Nexus có thể kiểm soát tăng trưởng storage mà vẫn giữ artifact cần cho build, phát hành và điều tra.

