# Xử lý gói bị nghi ngờ, thông tin xác thực bị lộ hoặc nguồn triển khai bị xâm nhập

Một sự cố bảo mật trong chuỗi triển khai có thể bắt đầu từ một package độc hại, một token bị lộ trong log, một tài khoản CI/CD bị chiếm quyền hoặc một commit không được phép trong repository cấu hình. Tác động không dừng ở pipeline: kẻ tấn công có thể thay đổi artifact, lấy secret, sửa manifest, triển khai workload trái phép hoặc duy trì quyền truy cập sau khi phiên bản bị nghi ngờ đã được gỡ bỏ.

Khi có dấu hiệu như vậy, ưu tiên là **ngăn thêm thay đổi không đáng tin cậy, bảo toàn bằng chứng, xác định phạm vi ảnh hưởng và khôi phục từ nguồn đã được xác minh**. Chỉ đổi image về phiên bản trước hoặc xóa commit đáng ngờ thường chưa đủ. Thông tin xác thực có thể vẫn còn hiệu lực, runner có thể đã bị cài persistence, package có thể đã đi vào nhiều artifact và workload đã chạy có thể đã tạo dữ liệu hoặc tác dụng phụ.

Bài học này trình bày cách ứng phó khi package bị nghi ngờ, credential bị lộ hoặc nguồn triển khai bị xâm nhập; cách phối hợp giữa nhóm phát triển, nền tảng, bảo mật và vận hành; cùng các điều kiện cần đạt trước khi mở lại pipeline và traffic.

## 1. Nhận diện ba nhóm sự cố

Ba nhóm sự cố có thể xuất hiện riêng lẻ hoặc cùng lúc:

- **Package hoặc artifact bị nghi ngờ:** dependency có phiên bản bất thường, package bị thay thế, image digest không khớp, chữ ký không hợp lệ, nguồn tải không đáng tin hoặc artifact có hành vi khác với bản đã kiểm thử.
- **Thông tin xác thực bị lộ:** token CI, deploy key, cloud credential, registry password, signing key, kubeconfig, secret của service account hoặc credential của nhà cung cấp bị đưa vào log, repository, image, ticket hay máy cá nhân.
- **Nguồn triển khai bị xâm nhập:** repository source hoặc GitOps bị sửa trái phép; branch protection bị vượt qua; pipeline definition, build script, deployment manifest hoặc runner bị thay đổi; tài khoản có quyền merge/deploy bị chiếm.

Dấu hiệu ban đầu có thể gồm:

- Artifact được phát hành từ pipeline hoặc builder không quen thuộc.
- Digest của image thay đổi dù tag và release version không đổi.
- Package lockfile hoặc dependency tree có thay đổi không được giải thích.
- Chữ ký, provenance hoặc attestation thiếu, sai hoặc đến từ identity không được phê duyệt.
- Pipeline chạy ngoài lịch, dùng runner lạ hoặc truy cập secret bất thường.
- Một commit thay đổi manifest, workflow, permission hoặc source URL mà không có yêu cầu tương ứng.
- Credential được sử dụng từ IP, runner, region hoặc thời điểm không bình thường.
- Workload mới, service account, key, webhook hoặc scheduled job xuất hiện ngoài quy trình.
- Log cho thấy quyền truy cập hoặc thao tác deploy không khớp với release record.

Một dấu hiệu đơn lẻ chưa phải lúc nào cũng chứng minh compromise. Tuy nhiên, khi có khả năng credential hoặc artifact đã bị kiểm soát, cần xử lý theo mức độ nghiêm trọng cho đến khi có bằng chứng loại trừ.

## 2. Phân loại mức độ và thiết lập người chỉ huy sự cố

Ngay khi phát hiện, chỉ định incident lead có quyền điều phối các nhóm liên quan. Với sự cố chuỗi triển khai, thường cần đại diện từ security, platform/DevOps, service owner, repository owner và người phụ trách dữ liệu hoặc nghiệp vụ nếu có side effect.

Phân loại theo các câu hỏi:

- Credential nào bị lộ và quyền của nó đến đâu?
- Artifact hoặc package nào bị ảnh hưởng; đã được phát hành, triển khai hoặc tải xuống ở đâu?
- Source repository, pipeline definition hay GitOps repository có bị sửa không?
- Runner hoặc builder có bị chiếm quyền và còn hoạt động không?
- Workload nào đang chạy artifact nghi ngờ?
- Có bằng chứng về truy cập trái phép, exfiltration hoặc thay đổi dữ liệu không?
- Hệ thống nào dùng chung credential, package hoặc signing identity?
- Sự cố có đang tiếp diễn hay đã được giới hạn?

Có thể phân loại thực tế thành:

| Mức | Ví dụ | Phản ứng ban đầu |
|---|---|---|
| Nghi ngờ cần xác minh | Dependency mới bất thường nhưng chưa có dấu hiệu triển khai | Giữ artifact, kiểm tra provenance và nguồn |
| Đã lộ credential có phạm vi hẹp | Token test hoặc deploy credential giới hạn một môi trường | Thu hồi/rotate credential, kiểm tra audit |
| Có dấu hiệu pipeline hoặc source bị xâm nhập | Workflow bị sửa, runner có hành vi lạ | Tạm dừng đường deploy liên quan, cô lập runner và bảo toàn bằng chứng |
| Artifact độc hại đã phát hành hoặc chạy | Image/package không đáng tin đã vào production | Ngăn promotion, xác định workload, cô lập và lập kế hoạch phục hồi |
| Có truy cập trái phép hoặc ảnh hưởng dữ liệu | Secret bị dùng, dữ liệu bị đọc/sửa/xóa | Kích hoạt quy trình incident nghiêm trọng và phối hợp pháp lý/riêng tư theo chính sách |

Không trì hoãn việc chặn quyền truy cập đang bị lạm dụng chỉ để hoàn tất điều tra. Hãy phối hợp containment với việc bảo toàn log, snapshot và timeline để tránh làm mất bằng chứng cần thiết.

## 3. Ngăn pipeline tiếp tục phát hành artifact nghi ngờ

Khi có căn cứ hợp lý rằng chuỗi build/deploy không còn đáng tin, cần ngăn các bước tiếp theo phát tán thay đổi.

Các biện pháp có thể gồm:

1. Tạm dừng promotion hoặc release gate cho service và môi trường bị ảnh hưởng.
2. Chặn pipeline hoặc workflow có liên quan theo phạm vi cần thiết.
3. Đóng băng việc publish package/image nghi ngờ vào registry production.
4. Đánh dấu artifact và package bị nghi ngờ là quarantined hoặc blocked trong hệ thống quản lý.
5. Tạm ngừng auto-sync hoặc promotion GitOps cho ứng dụng bị ảnh hưởng nếu cần, theo runbook và có owner.
6. Giữ lại artifact, manifest, build log và metadata để điều tra; tránh xóa ngay.
7. Thông báo cho các nhóm đang dùng chung package, base image hoặc credential bị ảnh hưởng.

Không nên dừng toàn bộ hệ thống CI/CD nếu sự cố được giới hạn rõ và có thể cô lập một project hoặc identity. Nhưng cũng không được tiếp tục deploy từ builder, repository hoặc credential đang bị nghi ngờ chỉ vì pipeline vẫn trả mã thành công.

Nếu GitOps controller tiếp tục reconcile từ một repository bị xâm nhập, nó có thể triển khai lại nội dung độc hại. Cần bảo vệ nguồn desired state và quyết định có suspend reconciliation ở đúng phạm vi hay không. Sau khi nguồn được làm sạch, khôi phục đồng bộ theo revision đã xác minh.

## 4. Bảo toàn bằng chứng và dựng timeline

Trước khi xóa runner, package hoặc resource, hãy thu thập bằng chứng trong phạm vi cho phép. Mục tiêu là xác định điều gì đã xảy ra, trong khoảng thời gian nào, identity nào thực hiện và những tài nguyên nào bị ảnh hưởng.

Bằng chứng nên được bảo toàn gồm:

- Commit SHA, branch, tag, pull request và audit log của repository.
- Pipeline run ID, workflow revision, runner identity, job log và thời gian thực thi.
- Artifact digest, package name/version, registry path, manifest và chữ ký.
- Provenance/attestation, SBOM và kết quả scan đã có.
- Audit log của identity provider, secret manager, cloud, registry và cluster.
- Credential ID, scope, thời gian tạo, lần sử dụng và thời điểm thu hồi.
- Image/container metadata, deployment revision, Pod event và runtime log.
- Network flow, access log và sự kiện truy cập liên quan nếu hệ thống lưu.
- Snapshot hoặc bản sao forensic theo quy trình của tổ chức.

Tạo một timeline chuẩn hóa theo UTC hoặc timezone được quy định, ghi rõ nguồn thời gian. Lưu bản gốc ở nơi có quyền truy cập hạn chế; dùng bản sao để phân tích. Ghi checksum hoặc cơ chế integrity cho evidence bundle nếu quy trình nội bộ yêu cầu.

Không đưa secret nguyên văn vào incident ticket, chat hoặc báo cáo. Chỉ lưu định danh credential và tham chiếu đến secret manager. Nếu log chứa token, bảo vệ log như dữ liệu nhạy cảm và giới hạn quyền truy cập.

Không chạy dọn dẹp tự động, xóa image hoặc reset runner trước khi xác định cách bảo toàn bằng chứng. Nếu cần cô lập khẩn cấp, ghi nhận hành động, thời điểm và người thực hiện; ưu tiên snapshot hoặc export log nếu điều đó không làm chậm containment.

## 5. Xử lý credential bị lộ

Credential bị lộ phải được xem là có thể đã bị sao chép, kể cả khi chưa thấy lần sử dụng trái phép. Xóa dòng secret khỏi repository hoặc log không làm credential mất hiệu lực.

Quy trình xử lý:

1. Xác định loại credential, owner, scope, môi trường và tài nguyên nó có thể truy cập.
2. Xác định nơi credential xuất hiện: source history, log, artifact, variable, runner, terminal, ticket hoặc hệ thống bên ngoài.
3. Thu hồi hoặc vô hiệu hóa credential bị lộ theo cơ chế của issuer.
4. Kiểm tra audit log để tìm các lần sử dụng bất thường trước và sau thời điểm nghi ngờ.
5. Tạo credential thay thế bằng quy trình tin cậy, với scope tối thiểu và thời hạn phù hợp.
6. Cập nhật secret manager và các consumer cần thiết.
7. Xác minh service, pipeline và workload dùng credential mới.
8. Kiểm tra không còn nơi nào dùng credential cũ; xóa hoặc disable bản cũ sau khi xác nhận chuyển đổi.
9. Lưu audit và bằng chứng thu hồi.

Không chỉ rotate secret ở một pipeline nếu cùng credential được dùng trong nhiều environment, runner hoặc service. Cần lập danh sách phụ thuộc trước khi thay thế để tránh bỏ sót nơi vẫn có quyền truy cập. Với credential có quyền quản trị rộng, cân nhắc thu hồi ngay và xử lý gián đoạn có kiểm soát.

### Phân biệt các loại credential

| Loại | Ví dụ | Phạm vi cần kiểm tra |
|---|---|---|
| Source control | PAT, deploy key, app token | Repository, organization, quyền đọc/ghi, webhook |
| CI/CD | Runner token, pipeline variable, OIDC trust | Project, environment, workflow và job |
| Cloud | Access key, role session, service principal | Account/subscription, resource và quyền IAM |
| Container registry | Push/pull credential | Repository, namespace và quyền publish |
| Cluster | Kubeconfig, service account token | Cluster, namespace, RBAC và quyền deploy |
| Signing | Code-signing key, cosign identity/key | Artifact nào được ký, trust policy và key rotation |
| Secret backend | Vault token hoặc secret manager identity | Path, role, policy và lease |

Ưu tiên workload identity hoặc short-lived credentials thay cho secret tĩnh nếu nền tảng hỗ trợ. Với OIDC federation, kiểm tra subject, audience, issuer và điều kiện trust để một repository hoặc workflow khác không thể mượn identity deploy.

## 6. Credential rotation không kết thúc khi tạo secret mới

Sau khi tạo credential thay thế, cần kiểm tra đường sử dụng thực tế. Một số runner hoặc process giữ token trong memory; một số workload đọc secret khi khởi động; một số client cache credential đến khi hết hạn.

Cần xác định:

- Credential được nạp lúc startup hay đọc động.
- Có cần restart workload hoặc runner để nhận giá trị mới không.
- Token cũ có thể còn hiệu lực đến thời điểm nào.
- Có refresh token hoặc session tồn tại độc lập với credential ban đầu không.
- Có bản sao trong image layer, cache, artifact hoặc backup không.
- Các automation ngoài pipeline có đang sử dụng cùng credential không.

Với token có thời hạn, revoke token gốc có thể không thu hồi ngay session đã cấp, tùy issuer. Cần kiểm tra cơ chế revoke session, refresh token, signing key hoặc trust relationship. Với signing key bị lộ, cần đánh giá artifact đã ký trong khoảng thời gian nào và policy có còn tin cậy chữ ký đó không.

Không đưa credential mới vào log để kiểm tra. Dùng identity audit, test kết nối không in secret và xác nhận quyền thực tế bằng thao tác tối thiểu.

## 7. Package hoặc artifact bị nghi ngờ: quarantine và xác minh nguồn gốc

Khi package hoặc image có dấu hiệu bất thường, không chỉ xóa phiên bản khỏi dependency file. Cần xác định artifact nào được tạo từ nó và đã đi đến môi trường nào.

Các bước ban đầu:

- Ghi lại package name, version, registry/source, digest và thời điểm tải.
- Đánh dấu package/artifact là nghi ngờ trong registry hoặc hệ thống quản lý release.
- Ngăn pipeline tiếp tục tải hoặc publish phiên bản đó.
- Xác định các build, image và release có chứa package.
- Lưu bản artifact và metadata cần thiết cho phân tích.
- Kiểm tra chữ ký, provenance, builder identity và nguồn dependency.
- Xác định package có thể bị thay thế sau khi build do tag mutable hoặc registry compromise không.

Với container image, dùng digest bất biến để nhận diện nội dung. Tag như latest hoặc version tag có thể bị trỏ sang digest khác; do đó tag không đủ để chứng minh image đang chạy là artifact đã kiểm thử.

Nếu package bị nghi ngờ có trong base image, cần lập danh sách mọi image kế thừa từ base đó. Nếu dependency được dùng trong nhiều service, mở rộng truy vết theo SBOM hoặc build metadata thay vì chỉ kiểm tra repository đầu tiên phát hiện.

Quarantine không có nghĩa xóa sạch bằng chứng. Giữ artifact trong kho cách ly có quyền hạn phù hợp, đồng thời chặn pull/deploy từ đường phân phối thông thường.

## 8. Xác minh chữ ký, provenance và SBOM

Ba loại bằng chứng hỗ trợ đánh giá chuỗi cung ứng:

- **Chữ ký artifact:** xác nhận artifact được ký bởi identity hoặc key được tin cậy và nội dung không thay đổi kể từ khi ký.
- **Provenance/attestation:** mô tả artifact được tạo từ source, builder, workflow và tham số nào.
- **SBOM:** liệt kê package và dependency có trong artifact theo định dạng được hỗ trợ.

Các bằng chứng này chỉ hữu ích khi trust policy được quản lý đúng. Chữ ký hợp lệ từ một key đã bị lộ không chứng minh artifact an toàn. Provenance được tạo bởi runner bị xâm nhập cũng không đủ tin cậy. SBOM có thể thiếu thành phần nếu build hoặc công cụ thu thập bị can thiệp.

Khi xác minh, cần kiểm tra:

1. Digest của artifact khớp chính xác với release record và image đang chạy.
2. Chữ ký được tạo bởi identity/key được phép cho repository, branch và workflow đó.
3. Provenance liên kết đúng source revision, builder và build parameters.
4. Builder là môi trường được kiểm soát và không có dấu hiệu compromise.
5. SBOM tương ứng đúng digest, không chỉ cùng tên tag.
6. Dependency được pin hoặc khóa theo quy trình; không có package lạ ngoài thay đổi được phê duyệt.
7. Kết quả scan và policy check đáp ứng tiêu chí phát hành.

Nếu signing key hoặc builder identity bị nghi ngờ, không dùng chữ ký cũ làm căn cứ duy nhất để tiếp tục deploy. Cần xác minh nguồn độc lập, rotate trust material theo kế hoạch và build lại trong môi trường đã được làm sạch.

## 9. Khi source repository hoặc GitOps repository bị xâm nhập

Nguồn triển khai có thể bị sửa theo nhiều cách: commit trái phép, force push, thay workflow, thêm dependency, đổi image reference, thay secret mapping, sửa RBAC hoặc thay policy reconcile.

Khi nghi ngờ repository bị xâm nhập:

- Bảo toàn audit log, commit graph, branch/tag và pull request.
- Xác định tài khoản, app token, deploy key hoặc bot đã thực hiện thay đổi.
- Kiểm tra branch protection, required review, CODEOWNERS và quyền bypass.
- Kiểm tra workflow file, reusable workflow, action version và script build/deploy.
- Kiểm tra manifest, Helm/Kustomize source, image digest, secret reference và RBAC.
- Kiểm tra webhook, deploy key và automation integration được thêm hoặc sửa.
- Tạm khóa merge/deploy theo phạm vi cho đến khi source of truth được xác minh.
- Tạo recovery commit từ revision tin cậy và qua review có kiểm soát.

Không chỉ revert commit đáng ngờ rồi xem như repository đã sạch. Kẻ tấn công có thể đã thêm persistence vào workflow, branch protection, bot, webhook hoặc runner; commit khác có thể đã thay đổi cùng một vùng. Cần review toàn bộ thay đổi trong cửa sổ bị ảnh hưởng và xác minh quyền truy cập.

Với GitOps, xác định controller đang theo dõi branch, tag hay commit nào. Nếu source đã bị sửa, controller có thể đã reconcile nội dung độc hại. Kiểm tra cả desired state trong Git và observed state trên cluster; hai nơi có thể khác nhau.

## 10. Runner và builder bị xâm nhập

Runner hoặc builder thường có quyền truy cập source, artifact registry, signing identity và deployment credential. Nếu runner bị kiểm soát, kẻ tấn công có thể thay đổi output hoặc lấy secret trong lúc job chạy.

Dấu hiệu cần kiểm tra:

- Runner mới hoặc runner không thuộc pool được phê duyệt.
- Image runner, toolchain hoặc base environment thay đổi bất thường.
- Job có bước tải và chạy script từ nguồn không xác định.
- Process, network connection hoặc scheduled task không thuộc workload chuẩn.
- Cache build hoặc workspace được chia sẻ không đúng trust boundary.
- Credential được đọc bởi job không cần quyền đó.
- Artifact được publish bởi runner identity khác với provenance mong đợi.

Biện pháp containment có thể gồm cô lập runner, thu hồi registration token, dừng job, thu hồi credential mà runner có thể truy cập và bảo toàn snapshot/log theo quy trình. Không tái sử dụng runner nghi ngờ cho build tin cậy chỉ bằng cách xóa workspace. Hãy tạo runner mới từ image và cấu hình đã xác minh, với identity và quyền được cấp lại.

Build cache có thể chứa output hoặc file bị can thiệp. Trong quá trình phục hồi, chỉ tái sử dụng cache khi nguồn gốc và integrity đã được xác minh; nếu không, build lại trong môi trường sạch và không chia sẻ cache với runner nghi ngờ.

## 11. Xác định phạm vi ảnh hưởng

Phạm vi sự cố thường rộng hơn artifact đầu tiên được phát hiện. Cần truy vết từ nguồn đến môi trường đích:

~~~text
Source repository / dependency
          |
          v
CI workflow and runner
          |
          v
Build output and provenance
          |
          v
Artifact/package registry
          |
          v
Release manifest / GitOps source
          |
          v
Deployment controller
          |
          v
Runtime workload and external services
~~~

Với từng mắt xích, xác định:

- Revision, version, digest hoặc identity liên quan.
- Khoảng thời gian có khả năng bị ảnh hưởng.
- Pipeline và environment đã sử dụng nó.
- Artifact nào được tạo hoặc kế thừa.
- Service, region, cluster, tenant hoặc workload đã triển khai.
- Credential nào có thể truy cập tài nguyên đó.
- Dữ liệu và side effect nào có thể đã phát sinh.

Dùng build metadata, SBOM, registry audit, deployment record và runtime inventory để dựng danh sách. Nếu thiếu provenance hoặc inventory, ghi rõ phần chưa thể xác minh và mở rộng điều tra theo giả định an toàn.

Không kết luận “không bị ảnh hưởng” chỉ vì không tìm thấy log. Log có thể thiếu, bị xóa hoặc không bao phủ toàn bộ cửa sổ. Phân biệt rõ confirmed affected, potentially affected và verified not affected.

## 12. Cô lập workload và bảo vệ dữ liệu đang chạy

Nếu artifact nghi ngờ đã chạy, cần quyết định có cô lập workload hay thay thế ngay. Cách xử lý phụ thuộc mức nguy hiểm, vai trò của workload và khả năng duy trì dịch vụ.

Các lựa chọn:

- Ngừng nhận traffic hoặc rút workload khỏi backend pool.
- Chặn egress đến các đích không cần thiết trong lúc điều tra.
- Tạm dừng worker hoặc consumer có thể tiếp tục side effect.
- Cô lập namespace, node hoặc workload theo phạm vi được phê duyệt.
- Thay image bằng artifact đã xác minh khi có phương án an toàn.
- Giữ một bản sao forensic và log cần thiết trước khi terminate nếu tình huống cho phép.

Cần cân bằng containment với tính liên tục của dịch vụ. Với workload xử lý thanh toán, dữ liệu hoặc message, dừng đột ngột có thể để lại transaction chưa rõ trạng thái. Hãy phối hợp với service owner để xác định drain, queue pause, idempotency và reconciliation.

Nếu có dấu hiệu exfiltration hoặc hoạt động trái phép đang tiếp diễn, ưu tiên chặn đường truy cập và bảo vệ dữ liệu theo quy trình incident nghiêm trọng. Ghi lại thay đổi network, policy và workload để có thể đánh giá tác động của containment.

## 13. Xây dựng lại từ nguồn tin cậy

Sau khi source, credential và builder được làm sạch, cần tạo artifact mới từ một chuỗi có thể xác minh. Không nên chỉ đổi tag hoặc copy lại artifact nghi ngờ sang registry khác.

Một quy trình rebuild đáng tin cậy:

1. Chọn source revision đã được xác minh qua review và audit.
2. Kiểm tra dependency manifest và lockfile; loại bỏ package bị nghi ngờ hoặc pin về phiên bản đã xác minh.
3. Dùng runner mới được tạo từ image chuẩn và cấu hình đã kiểm tra.
4. Cấp credential ngắn hạn, đúng scope và chỉ cho job cần thiết.
5. Build trong môi trường có kiểm soát; hạn chế network access và dependency nguồn ngoài.
6. Tạo SBOM, provenance và chữ ký bằng identity mới hoặc đã được xác minh.
7. Scan artifact và kiểm tra policy trước khi publish.
8. Publish theo digest bất biến và đánh dấu release cũ bị chặn.
9. Triển khai vào môi trường cô lập để kiểm thử.
10. Promotion theo release gate và theo dõi chặt chẽ sau khi mở traffic.

Nếu signing key bị lộ, phải xử lý trust policy và xác định artifact nào được ký trong cửa sổ rủi ro. Chữ ký mới cần được gắn với key/identity đã xác minh; việc ký lại artifact cũ không biến nội dung không đáng tin thành an toàn.

## 14. Khôi phục credential, source và quyền triển khai theo thứ tự

Các bước phục hồi cần tránh mở lại đường tấn công khi một lớp vẫn chưa sạch. Thứ tự cụ thể tùy sự cố, nhưng có thể dùng trình tự sau:

1. Cô lập hoặc thu hồi identity bị nghi ngờ.
2. Xác minh quyền truy cập và loại bỏ persistence trong source control, runner, webhook, bot và cloud identity.
3. Khôi phục repository từ revision tin cậy; bật lại branch protection, review và audit.
4. Tạo runner/builder sạch và xác minh toolchain.
5. Rotate credential và cập nhật consumer.
6. Xác minh registry, signing identity, provenance policy và artifact.
7. Tạo release mới từ nguồn tin cậy.
8. Cập nhật GitOps desired state bằng commit đã review.
9. Theo dõi reconciliation và xác minh workload thực tế.
10. Mở lại promotion theo từng môi trường và phạm vi nhỏ.
11. Đối soát dữ liệu, message và external side effects.
12. Chỉ khôi phục automation đầy đủ khi các gate bảo mật đạt.

Không bật lại quyền deploy rộng chỉ vì pipeline mới chạy thành công. Hãy kiểm tra danh sách principal, role, token, webhook và trust policy còn hiệu lực; loại bỏ quyền tạm được cấp trong incident nếu không còn cần.

## 15. Rollback không thay thế xử lý sự cố bảo mật

Rollback image hoặc revert commit có thể loại bỏ một phiên bản khỏi traffic, nhưng không chứng minh kẻ tấn công mất quyền truy cập hoặc hệ thống đã sạch.

Trước khi rollback, cần kiểm tra:

- Artifact cũ có thực sự đáng tin và digest đã được xác minh không?
- Binary cũ có tương thích với schema và dữ liệu hiện tại không?
- Secret hoặc token đã bị lộ có còn được dùng bởi phiên bản cũ không?
- Workload cũ có dùng chung runner, node, volume hoặc credential bị xâm nhập không?
- Side effect từ artifact nghi ngờ đã xảy ra chưa?
- GitOps controller có thể triển khai lại manifest độc hại không?
- Package hoặc base image bị nghi ngờ có nằm trong artifact cũ không?

Trong một số sự cố, rollback về bản cũ vẫn giữ nguyên dependency độc hại hoặc credential đã lộ. Khi đó cần rebuild, rotate secret, sửa source và xử lý dữ liệu song song. Có thể cần forward-fix thay vì quay lại một artifact không còn đáp ứng trust policy.

Với GitOps, mọi thay đổi phục hồi của resource được quản lý cần được phản ánh vào source of truth sau khi containment. Nếu chỉ sửa trực tiếp trên cluster, controller có thể reconcile trở lại nội dung không an toàn.

## 16. Kiểm tra dữ liệu và side effect sau compromise

Nếu credential hoặc artifact có thể đã bị sử dụng trái phép, cần đánh giá tác động ngoài phạm vi deploy:

- Database: truy vấn, thay đổi, export, tạo user hoặc quyền mới.
- Object storage: đọc, tải xuống, ghi đè hoặc xóa object.
- Message broker: publish, consume, purge hoặc tạo consumer lạ.
- Payment/email/webhook: giao dịch, thông báo hoặc hành động bên ngoài.
- Cloud control plane: tạo resource, thay đổi network, IAM hoặc snapshot.
- Identity provider: token, session, key, application registration hoặc role assignment.
- Secrets manager: secret được đọc, version mới hoặc policy bị sửa.

Đối với dữ liệu, phối hợp data owner và security để xác định phạm vi đọc/ghi trái phép, nhu cầu khôi phục và nghĩa vụ thông báo theo chính sách tổ chức. Không tự xóa hoặc sửa dữ liệu nghi ngờ trước khi bảo toàn bằng chứng và xác định tính nhất quán.

Với side effect, phân biệt yêu cầu đã gửi, provider đã chấp nhận và hành động đã hoàn tất. Dùng transaction reference, event ID hoặc correlation ID để đối soát. Compensation cần idempotent và được phê duyệt theo quy trình nghiệp vụ.

## 17. Điều kiện mở lại pipeline và promotion

Pipeline chỉ nên được mở lại khi có bằng chứng rằng đường triển khai đã đáng tin. Các release gate có thể gồm:

| Gate | Điều kiện cần xác nhận |
|---|---|
| Source integrity | Revision và workflow được review, branch protection và quyền truy cập đã khôi phục |
| Identity | Credential cũ đã thu hồi hoặc vô hiệu hóa; principal và trust policy được kiểm tra |
| Runner/builder | Môi trường build mới, image và toolchain được xác minh |
| Dependency | Package, lockfile, registry source và version được phê duyệt |
| Artifact | Digest, signature, provenance và SBOM đáp ứng policy |
| Deployment source | GitOps manifest/config revision là nguồn tin cậy |
| Runtime | Workload chạy đúng digest, không còn instance nghi ngờ |
| Data and side effects | Phạm vi ảnh hưởng được đối soát và kế hoạch bù trừ có owner |
| Monitoring | Audit, alert và telemetry hoạt động |
| Authorization | Quyền deploy được cấp lại tối thiểu và có audit |

Bắt đầu bằng môi trường cô lập hoặc staging, sau đó canary ở phạm vi nhỏ. Theo dõi các chỉ số bảo mật và vận hành cùng lúc. Không mở rộng production khi chưa xác minh được artifact đang chạy hoặc credential còn quyền rộng ngoài dự kiến.

## 18. Giao tiếp và phối hợp trong incident

Sự cố chuỗi cung ứng có thể ảnh hưởng nhiều nhóm và đối tác. Incident lead nên duy trì một nguồn thông tin cập nhật có kiểm soát, bao gồm:

- Sự kiện đã xác nhận và điều còn đang điều tra.
- Service, môi trường và artifact có khả năng bị ảnh hưởng.
- Hành động containment đã thực hiện và thời điểm.
- Ảnh hưởng đến availability, dữ liệu và người dùng.
- Quyết định deploy freeze, credential rotation và recovery.
- Owner cho từng nhánh công việc.
- Thời điểm cập nhật tiếp theo và tiêu chí kết thúc.

Phân biệt thông tin đã xác nhận với giả thuyết. Không chia sẻ credential, exploit detail không cần thiết hoặc dữ liệu cá nhân trong kênh rộng. Nếu có khả năng ảnh hưởng khách hàng, dữ liệu cá nhân hoặc nghĩa vụ hợp đồng, phối hợp với bộ phận chịu trách nhiệm theo chính sách thông báo của tổ chức.

Tránh để nhiều nhóm cùng thay đổi một credential, repository hoặc resource mà không có người điều phối. Ghi nhận người thực hiện và trạng thái để tránh rotate lặp, deploy chồng hoặc vô tình mở lại quyền đã thu hồi.

## 19. Ví dụ: token CI bị lộ và package đáng ngờ đã vào production

Giả sử log của một pipeline vô tình chứa registry token có quyền đọc và publish package. Sau đó, một dependency xuất hiện phiên bản mới không nằm trong thay đổi đã review. Một image được build và triển khai lên staging, rồi promotion sang một phần production trước khi cảnh báo được phát hiện.

**Containment:**

1. Dừng promotion của release và các pipeline dùng token liên quan.
2. Thu hồi registry token; kiểm tra audit để xác định các lần pull/push bất thường.
3. Cô lập runner đã chạy job nghi ngờ và bảo toàn log, workspace metadata cùng image digest.
4. Quarantine package và image; chặn pipeline tải hoặc publish phiên bản đó.
5. Xác định các service, môi trường và image có chứa dependency.

**Điều tra:**

1. So sánh lockfile, source revision và build provenance với release được phê duyệt.
2. Kiểm tra runner, workflow và repository audit để tìm thay đổi trái phép.
3. Xác định token có được dùng để publish package hoặc sửa artifact khác không.
4. Kiểm tra workload đã chạy image nghi ngờ và các hành động truy cập registry/cloud liên quan.
5. Đánh dấu rõ phần đã xác nhận, phần có khả năng ảnh hưởng và phần chưa thể loại trừ.

**Phục hồi:**

1. Khôi phục source và dependency từ revision tin cậy.
2. Tạo runner sạch, cấp credential mới với quyền tối thiểu.
3. Rebuild artifact, tạo SBOM/provenance/chữ ký và kiểm tra digest.
4. Kiểm thử trong staging, xác minh schema và side effect.
5. Triển khai artifact tin cậy theo canary; thay thế workload nghi ngờ.
6. Đối soát dữ liệu, message và external calls trong cửa sổ bị ảnh hưởng.
7. Mở lại promotion khi source, identity, builder, artifact và runtime đều qua release gate.

Việc thay image trong production không tự xử lý token đã lộ hoặc package đã bị publish vào registry. Các lớp sự cố phải được xử lý song song và xác minh riêng.

## 20. Checklist xử lý sự cố bảo mật triển khai

Khi package, credential hoặc nguồn triển khai bị nghi ngờ, hãy xác nhận:

- [ ] Có incident lead và owner cho security, platform, source, service và data.
- [ ] Pipeline/promotion liên quan đã được giới hạn hoặc tạm dừng theo phạm vi.
- [ ] Artifact/package nghi ngờ được quarantine và không tiếp tục được phân phối.
- [ ] Bằng chứng source, pipeline, runner, registry, identity và runtime được bảo toàn.
- [ ] Credential bị lộ đã được định danh, thu hồi/rotate và kiểm tra audit.
- [ ] Các session, refresh token, deploy key và trust relationship liên quan đã được đánh giá.
- [ ] Repository, workflow, branch protection, webhook, bot và quyền bypass đã được kiểm tra.
- [ ] Runner/builder nghi ngờ được cô lập và thay bằng môi trường sạch đã xác minh.
- [ ] Phạm vi artifact, workload, region, tenant và dữ liệu bị ảnh hưởng được lập danh sách.
- [ ] Digest, signature, provenance, SBOM và dependency được xác minh từ nguồn tin cậy.
- [ ] Rollback được đánh giá cùng schema, dữ liệu, credential và side effect.
- [ ] Workload nghi ngờ được cô lập hoặc thay thế theo kế hoạch an toàn.
- [ ] Dữ liệu, message và external side effects được đối soát với owner nghiệp vụ.
- [ ] Source of truth GitOps được khôi phục và reconciliation được xác minh.
- [ ] Release gate bảo mật đạt trước khi mở lại pipeline và promotion.
- [ ] Recovery record và bài học sau sự cố được lưu, không chứa secret.

Sự cố bảo mật triển khai cần được xử lý như một vấn đề về niềm tin của toàn bộ chuỗi cung ứng. Package sạch không đủ nếu builder bị xâm nhập; artifact có chữ ký không đủ nếu signing identity đã bị lộ; commit revert không đủ nếu credential vẫn còn hiệu lực hoặc side effect đã xảy ra. Khôi phục chỉ đáng tin khi source, identity, runner, dependency, artifact, desired state và runtime đều được xác minh, còn dữ liệu và tác động bên ngoài đã được đối soát.

