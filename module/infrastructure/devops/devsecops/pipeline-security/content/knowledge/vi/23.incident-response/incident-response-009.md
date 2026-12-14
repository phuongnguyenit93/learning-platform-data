# Kiểm tra hệ thống đã nhận hoặc đã triển khai gói bị ảnh hưởng

Khi phát hiện một package, container image hoặc artifact phát hành có dấu hiệu bị xâm nhập, việc thu hồi khỏi registry chỉ ngăn một phần hoạt động tiếp theo. Artifact có thể đã được tải xuống, sao chép sang mirror, lưu trong cache, cài lên máy chủ, đưa vào image khác hoặc triển khai vào nhiều môi trường. Một tag đã bị xóa không làm biến mất bản sao trên runner, cluster, máy chủ, registry vùng khác hoặc hệ thống của khách hàng. Nếu không xác định được consumer và deployment thực tế, tổ chức có thể tin rằng sự cố đã được xử lý trong khi artifact bị ảnh hưởng vẫn đang chạy.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, điều tra phải theo dấu artifact từ nơi tạo và lưu trữ đến mọi nơi đã nhận, cài đặt, tải, chạy hoặc đóng gói lại. Cần phân biệt các trạng thái: được publish, được pull, được lưu cache, được cài đặt, được nạp vào process và đang chạy. Mỗi trạng thái có bằng chứng và mức tác động khác nhau. Phạm vi ảnh hưởng phải được xây dựng từ digest bất biến, registry/audit log, deployment record, runtime inventory và các nguồn độc lập; không chỉ dựa vào tên package, tag hoặc một lần tìm kiếm log.

## 1. Mục tiêu điều tra và câu hỏi cần trả lời

Khi artifact bị xác định là không đáng tin cậy, đội ứng phó cần trả lời:

- Artifact chính xác nào bị ảnh hưởng? Package coordinate, version, digest, image manifest/index hoặc file hash nào?
- Artifact được tạo bởi run, workflow, builder và signer nào?
- Nó được publish ở registry nào, trong khoảng thời gian nào và bởi principal nào?
- Registry, mirror, proxy, cache hoặc artifact store nào đã nhận bản sao?
- Pipeline, repository, runner, job hoặc developer nào đã tải artifact?
- Artifact có được cài đặt, đưa vào image khác, đóng gói lại hoặc sử dụng làm đầu vào build không?
- Service, host, container, cluster, function, edge node hoặc môi trường nào đã triển khai digest đó?
- Artifact còn tồn tại ở đâu, có đang chạy hay đã được thay thế?
- Credential hoặc tài nguyên nào có thể bị truy cập trong lúc artifact được sử dụng?
- Bằng chứng nào xác nhận một hệ thống bị ảnh hưởng hoặc được loại khỏi phạm vi?
- Cần thu hồi, quarantine, rebuild, redeploy hoặc rollback ở đâu?

Kết quả điều tra cần là danh sách consumer/deployment có thể kiểm tra lại, trạng thái của từng đối tượng, bằng chứng hỗ trợ, owner và hành động tiếp theo. Không dừng ở một kết luận chung như “đã xóa package khỏi registry”.

## 2. Phân biệt các trạng thái tiêu thụ artifact

Một hệ thống tải artifact không nhất thiết đã thực thi nó. Ngược lại, một hệ thống không còn log pull có thể vẫn đang chạy bản đã tải trước đó.

| Trạng thái | Ý nghĩa | Bằng chứng thường dùng |
|---|---|---|
| Published | Artifact được upload hoặc phát hành | Registry audit, release event, package digest |
| Replicated | Artifact được copy sang mirror/region khác | Replication log, destination digest |
| Downloaded/Pulled | Client đã tải object | Registry access log, proxy log, CI job record |
| Cached | Bản sao được lưu ở cache/proxy/runner | Cache inventory, object metadata, runner/job evidence |
| Installed | Package được cài vào môi trường | Package manager database, image layer, deployment manifest |
| Embedded | Artifact được đưa vào package/image khác | SBOM, build materials, layer/file inventory |
| Loaded/Executed | Binary, library hoặc script đã được nạp/chạy | Runtime telemetry, process/module inventory, EDR |
| Deployed | Artifact được triển khai vào environment | Deployment controller, release record, cluster/host state |
| Active | Phiên bản bị ảnh hưởng vẫn đang phục vụ hoặc có thể được gọi | Runtime inventory, workload status, traffic/instance data |
| Removed/Replaced | Artifact đã được gỡ hoặc thay thế | Desired/actual state, package inventory, rollout evidence |

Các trạng thái này có thể chồng lấn. Ví dụ, image đã được pull và cache trên node, container đã được tạo nhưng chưa nhận traffic; hoặc package đã được cài nhưng service chưa restart nên process vẫn dùng library cũ trong bộ nhớ. Báo cáo phải nêu rõ mức xác nhận thay vì gộp tất cả thành “đã sử dụng”.

## 3. Xác định artifact bị ảnh hưởng bằng danh tính bất biến

Trước khi truy vấn consumer, xác định chính xác tập artifact liên quan:

- Package ecosystem, namespace, tên và version.
- Digest của package/archive/file cuối.
- OCI image digest của manifest hoặc index; nếu multi-architecture, ghi mapping tới digest từng platform manifest.
- Signature, provenance subject và signer identity.
- Source repository, commit SHA, workflow revision, run ID và attempt.
- Thời điểm đầu tiên và cuối cùng artifact có thể đã được publish.
- Tag hoặc alias từng trỏ tới digest đó.
- Các artifact dẫn xuất có thể chứa nội dung bị ảnh hưởng.

Không dùng tag như latest, stable hoặc release làm tiêu chí duy nhất. Tag có thể bị di chuyển và log hiện tại có thể chỉ hiển thị digest mới. Cần lấy lịch sử tag/manifest nếu registry hỗ trợ. Với package format không có digest registry, tính hash của file thực tế và đối chiếu release metadata.

Nếu sự cố liên quan một dependency, cần xác định package coordinate và phiên bản cụ thể, nhưng cũng tìm các bản rebuild, repack hoặc vendored copy chứa cùng code. Tên package có thể khác sau khi được nhúng vào sản phẩm khác; digest của toàn package dẫn xuất sẽ khác dù component bên trong vẫn bị ảnh hưởng.

## 4. Thiết lập khoảng thời gian điều tra

Chọn mốc bắt đầu theo bằng chứng cuối cùng xác nhận artifact hoặc signing identity còn đáng tin, không chỉ theo thời điểm phát hiện. Mốc kết thúc cần bao gồm thời gian quarantine, revoke và propagation của thay đổi tới các mirror/consumer.

Thu thập các mốc:

- Lần cuối builder, workflow hoặc signer được xác minh sạch.
- Thời điểm tạo artifact, ký, publish và thay đổi tag.
- Thời điểm đầu tiên có pull/download hoặc replication.
- Thời điểm phát hiện sự cố và bắt đầu containment.
- Thời điểm registry, mirror, proxy và cache ngừng phục vụ artifact.
- Thời điểm credential/session liên quan bị revoke.
- Thời điểm từng environment hoàn tất rollout thay thế.
- Thời điểm runtime inventory xác nhận digest mới hoặc không còn instance cũ.

Đồng bộ timestamp giữa CI, registry, cloud, cluster và endpoint telemetry. Ghi timezone, nguồn thời gian và sai lệch clock nếu có. Không kết luận thứ tự sự kiện chỉ bằng timestamp từ một runner nghi bị xâm nhập; đối chiếu với control plane và audit log độc lập.

## 5. Xây dựng đồ thị consumer và deployment

Điều tra hiệu quả cần liên kết producer, artifact, storage, consumer và runtime. Có thể biểu diễn quan hệ:

~~~mermaid
flowchart TD
    A["Source / build run"] --> B["Artifact digest"]
    B --> C["Primary registry"]
    C --> D["Mirror / proxy / cache"]
    C --> E["CI runner / downstream build"]
    D --> F["Cluster / host / function"]
    E --> G["Derived artifact"]
    G --> H["Release registry"]
    H --> I["Deployment controller"]
    I --> J["Runtime instance"]
    B --> K["Customer / external consumer"]
~~~

Mỗi cạnh cần có nguồn bằng chứng và thời điểm. Ví dụ, registry audit chứng minh một principal đã pull digest; deployment record chứng minh một controller đã yêu cầu triển khai; runtime inventory xác nhận digest thực tế đang chạy. Một pull log đơn lẻ không chứng minh package đã được cài đặt, còn một manifest mong muốn không chứng minh rollout đã hoàn tất.

Đồ thị cần đi theo cả hai hướng:

- Ngược về nguồn: artifact dẫn xuất được build từ package nào, image base nào, cache nào hoặc source nào?
- Xuôi tới consumer: digest đã được tải, copy, cài, triển khai hoặc phân phối đến đâu?

Khi một artifact được nhúng vào nhiều sản phẩm, truy vấn theo component/package metadata và SBOM để tìm các artifact dẫn xuất, không chỉ tìm digest gốc.

## 6. Nguồn dữ liệu cần thu thập

Không một hệ thống đơn lẻ có thể mô tả toàn bộ vòng đời artifact. Kết hợp các nguồn:

| Nguồn | Dữ liệu cần lấy | Giới hạn cần lưu ý |
|---|---|---|
| Primary registry | Push, pull, digest, tag, principal, delete, retention | Log có thể không lưu đầy đủ client hoặc bị giới hạn thời gian |
| Registry mirror/replica | Replication, destination digest, sync time | Có thể có replica offline hoặc trễ đồng bộ |
| Proxy/package manager | Download, cache hit, upstream, package coordinate | Log có thể chỉ ghi request, không ghi việc cài đặt |
| CI control plane | Run/job, workflow, runner, dependency fetch, artifact handoff | Không chứng minh artifact còn đang chạy |
| Build cache | Cache key, producer, consumer, object version | Cache có thể bị overwrite hoặc metadata thiếu |
| Artifact/release store | Upload, download, promotion, retention và digest | Consumer có thể đã tải bản sao ra ngoài |
| Deployment controller | Desired image/package, rollout, revision, environment | Desired state có thể khác actual state |
| Cluster/orchestrator | Pod/task/replica, image digest, node và thời gian | Workload ngắn hạn có thể đã kết thúc |
| Host/package inventory | Installed package, file hash, service version | Inventory có thể trễ hoặc không bao phủ file vendored |
| EDR/runtime telemetry | Process, module, image, file execution và network | Không phải môi trường nào cũng có telemetry đầy đủ |
| Cloud audit | Function, VM, image, deployment và resource changes | Cần liên kết resource ID với service thực tế |
| Customer/download portal | Download event, release channel, version/digest | Có thể cần phối hợp với bên nhận hoặc support channel |

Bảo toàn log trước khi retention job xóa. Ghi lại query, khoảng thời gian, nguồn, người thu thập, thời điểm export và checksum của evidence bundle. Không chỉnh sửa log gốc để chuẩn hóa; tạo bản phân tích riêng và giữ reference tới nguồn.

## 7. Tìm trong registry, mirror và proxy

Bắt đầu từ digest bị ảnh hưởng:

1. Tra cứu mọi repository/package coordinate có chứa digest đó.
2. Lấy lịch sử push, pull, retag, copy, delete và replication.
3. Xác định principal, client, source IP, region và thời điểm nếu có.
4. Liệt kê mirror, proxy, virtual repository và registry cache.
5. Kiểm tra object còn tồn tại trong manifest, retention, backup hoặc replica offline.
6. Tìm package/tag khác từng trỏ tới cùng digest.
7. Tìm các bản repackage hoặc multi-arch manifest liên quan.

Không giả định xóa tag đồng nghĩa xóa blob. Registry có thể giữ layer/blob dùng chung cho manifest khác, hoặc cache proxy có thể tiếp tục trả bản cũ. Quarantine phải được thực thi theo cơ chế registry/provider và kiểm tra lại bằng digest; xóa object chỉ thực hiện theo retention/incident policy sau khi đã bảo toàn bằng chứng và đánh giá phụ thuộc.

Nếu registry không có lịch sử pull đầy đủ, đánh dấu khoảng trống dữ liệu và bổ sung proxy log, firewall/flow log, CI job logs, endpoint inventory hoặc runtime telemetry. Không báo “không có consumer” chỉ vì truy vấn registry trả về rỗng.

## 8. Tìm trong CI runner, downstream pipeline và build cache

Runner có thể đã tải package để build, test hoặc tạo artifact dẫn xuất. Tìm theo digest/package coordinate, run ID, job ID, repository và khoảng thời gian:

- Dependency download và package manager resolution log.
- Lockfile, SBOM, build materials và build provenance.
- Container base image hoặc image layer được dùng.
- Cache key, producer run và consumer run.
- Workspace, artifact handoff và output được upload.
- Workflow/action/plugin đã tải package hoặc gọi binary đó.
- Runner pool, host ID và machine identity đã thực thi job.

Phân biệt package chỉ được tải để phân tích với package có lifecycle script hoặc binary đã thực thi. Nếu package bị ảnh hưởng có thể chạy trong lúc install/build, đánh giá quyền của job tại thời điểm đó: secret có được expose, OIDC token có được cấp, network egress có mở và runner có được dùng chung không?

Cache và workspace cần được xem là nguồn bản sao riêng. Xác định cache object/version, namespace, key và consumer; không chỉ purge key hiện tại vì object cũ có thể tồn tại trong backend hoặc namespace khác. Khi runner nghi bị xâm nhập, quarantine hoặc reprovision theo runbook; không tiếp tục dùng workspace/cache cũ để tạo artifact tin cậy.

## 9. Tìm artifact dẫn xuất và dependency được vendored

Artifact gốc có thể đã được đóng gói vào một image, installer, archive hoặc ứng dụng lớn hơn. Digest toàn bộ sản phẩm dẫn xuất sẽ khác digest package ban đầu.

Tìm các quan hệ:

- SBOM của image/package dẫn xuất có component và version bị ảnh hưởng.
- Lockfile hoặc dependency tree có package coordinate đó.
- Build provenance liệt kê package như material.
- Container layer chứa file hoặc package tương ứng.
- Vendor directory, copied source, static library hoặc binary đã được link vào sản phẩm.
- Package nội bộ được rebuild từ source hoặc mirror của dependency bị ảnh hưởng.
- Artifact được ký/publish sau khi sử dụng dependency đó.

SBOM có thể không đầy đủ hoặc không nhận diện được component đã bị đổi tên/nhúng tĩnh. Kết hợp package inventory, file hash, source search và phân tích binary khi mức độ rủi ro yêu cầu. Ghi rõ phương pháp và giới hạn của kết quả.

Nếu artifact dẫn xuất đã được publish, tạo một nhánh điều tra riêng cho từng digest. Một component bị ảnh hưởng có thể kéo theo nhiều sản phẩm, release channel và environment khác nhau.

## 10. Xác định deployment thực tế, không chỉ desired state

Deployment record thường lưu image/tag mong muốn, nhưng môi trường thực tế có thể đã pull digest khác hoặc còn instance cũ trong rollout. Cần lấy trạng thái từ cả control plane và runtime:

- Deployment/controller revision và rollout history.
- Pod, task, replica set, VM, function version hoặc workload instance.
- Image digest thực tế của từng instance, không chỉ tag.
- Node/host ID, namespace, cluster, region và environment.
- Thời điểm instance được tạo, restart, scale hoặc kết thúc.
- Traffic/health status và service routing.
- Desired digest so với actual digest.
- Rollout status, failed replica, old replica và rollback event.

Trong Kubernetes hoặc nền tảng container tương tự, kiểm tra imageID/digest của container đang chạy và lịch sử rollout; trường image trong spec có thể là tag. Với VM hoặc package-based host, đối chiếu package database, file hash, service binary và process đang nạp. Với serverless, kiểm tra immutable function version và alias đang trỏ tới version nào.

Không coi rollout “complete” là bằng chứng mọi instance đã thay thế nếu autoscaling group, node offline, canary hoặc region phụ vẫn giữ phiên bản cũ. Kiểm tra theo từng cluster/region/replica và cả workload tạm thời.

## 11. Phân biệt đã tải, đã cài và đang chạy

Báo cáo phạm vi nên dùng các trạng thái có định nghĩa:

- **Đã nhận:** log xác nhận client hoặc storage đã tải object.
- **Đã cache:** có bằng chứng object nằm trong cache có thể được khôi phục.
- **Đã cài/nhúng:** package inventory, image layer hoặc SBOM cho thấy nội dung đã được đưa vào môi trường/sản phẩm.
- **Đã thực thi/nạp:** runtime/EDR/process evidence cho thấy mã đã chạy hoặc library đã được nạp.
- **Đang triển khai:** deployment controller hoặc actual runtime xác nhận instance hiện tại dùng digest/package bị ảnh hưởng.
- **Đã thay thế:** actual state xác nhận digest mới, không còn instance cũ trong phạm vi đã kiểm tra.

Một package có thể đã được tải nhưng chưa chạy; vẫn cần quarantine để ngăn sử dụng sau này. Một package đã được cài nhưng service chưa restart có thể chưa nạp binary mới. Một image có thể đã được pull trên node nhưng chưa tạo container. Ghi rõ các phân biệt này giúp quyết định containment chính xác.

## 12. Xử lý khi log thiếu hoặc không có bằng chứng consumer

Không có log không đồng nghĩa không có hoạt động. Nguyên nhân có thể là:

- Registry không bật pull audit hoặc chỉ lưu trong thời gian ngắn.
- Proxy/cache không gửi log tập trung.
- Runner ephemeral đã bị xóa.
- Workload đã scale down hoặc function version đã bị xóa.
- Package được copy qua máy trung gian hoặc kênh ngoài hệ thống.
- Clock lệch khiến query time window bỏ sót.
- Log bị sửa hoặc xóa trong sự cố.

Đánh giá chất lượng evidence theo nguồn, phạm vi, retention và khả năng chống sửa. Dùng nhiều nguồn độc lập để giảm khoảng trống. Nếu không thể chứng minh artifact chưa được sử dụng, phân loại phạm vi là chưa xác định và áp dụng containment tương ứng với mức độ rủi ro.

Không mở rộng kết luận “không bị ảnh hưởng” từ một hệ thống đã kiểm tra sang mọi môi trường. Báo cáo cần nêu hệ thống nào đã được kiểm tra, khoảng thời gian, nguồn dữ liệu và phần nào chưa thể xác minh.

## 13. Containment trong khi điều tra

Điều tra và containment có thể diễn ra song song:

1. Chặn promote/publish/deploy mới của digest và package liên quan.
2. Quarantine artifact trong registry/release store; vô hiệu hóa tag hoặc download channel theo policy.
3. Ngăn mirror/proxy/cache tiếp tục phục vụ object bị ảnh hưởng; xác minh hành động ở từng replica.
4. Chặn CI job restore cache hoặc cài dependency bị ảnh hưởng.
5. Cô lập runner hoặc host có dấu hiệu thực thi mã độc.
6. Thu hồi credential nếu artifact có thể đã chạy trong job có secret hoặc quyền cao.
7. Tạo danh sách deployment cần thay thế và gán owner theo service/environment.
8. Giữ bằng chứng và không xóa bản sao cần cho forensic trước khi có quyết định.

Không chỉ xóa tag hoặc file checksum rồi coi là đã chặn. Consumer có thể truy cập digest trực tiếp, layer blob, mirror hoặc local cache. Kiểm tra từng đường phân phối.

## 14. Ưu tiên xử lý theo trạng thái và mức độ tác động

Không phải mọi consumer có cùng mức rủi ro. Ưu tiên dựa trên việc artifact có đang chạy, quyền mà nó có, dữ liệu nó truy cập và khả năng lan truyền:

| Tình trạng | Mức chú ý | Hành động gợi ý |
|---|---|---|
| Đang chạy trên production hoặc có quyền truy cập secret/signing/deploy | Khẩn cấp | Contain, xác định digest thực tế, thay thế/rollback và kiểm tra credential |
| Đã triển khai ở staging hoặc môi trường có kết nối nội bộ quan trọng | Cao | Cô lập theo policy, thay thế và kiểm tra đường truy cập |
| Đã cài/nhúng trong artifact dẫn xuất chưa triển khai | Cao | Quarantine sản phẩm dẫn xuất, rebuild và phát hành lại |
| Đã tải/cache nhưng chưa có bằng chứng cài hoặc chạy | Cần xử lý | Purge/quarantine cache, chặn restore và kiểm tra runner |
| Chỉ có thể tải từ registry nhưng chưa thấy consumer | Chưa xác định | Chặn phân phối, mở rộng truy vấn log và ghi khoảng trống evidence |
| Artifact được chứng minh không chứa component bị ảnh hưởng | Có thể loại khỏi phạm vi | Lưu phương pháp, digest, inventory và người xác minh |

Không hạ mức chỉ vì chưa thấy traffic. Mã có thể chạy trong job định kỳ, khi scale, khi restart hoặc khi một nhánh chức năng được kích hoạt. Với runner/build artifact, việc thực thi có thể đã xảy ra ngay cả khi không có user traffic.

## 15. Thay thế hoặc rollback artifact trong môi trường đã triển khai

Khi xác định deployment bị ảnh hưởng:

1. Ghi digest thực tế đang chạy, instance ID, environment và thời điểm.
2. Chọn artifact thay thế đã được build từ source/materials tin cậy, có digest, provenance, chữ ký và security gate mới.
3. Xác minh approval cho digest và environment đích.
4. Triển khai theo digest bất biến, không dùng tag có thể bị di chuyển.
5. Theo dõi rollout và kiểm tra actual digest trên từng instance/region.
6. Xác nhận workload cũ đã dừng, process/library cũ đã được thay hoặc host đã được reprovision khi cần.
7. Ghi deployment record mới, reference tới incident và digest cũ/mới.
8. Chỉ gỡ quarantine hoặc khôi phục traffic theo quyết định của incident owner.

Rollback về bản trước chỉ an toàn nếu bản đó vẫn có provenance, chữ ký và policy hợp lệ, không bị ảnh hưởng bởi cùng sự cố và tương thích với dữ liệu hiện tại. Nếu không, build một bản sửa mới từ nguồn đã xác minh.

Với database migration hoặc thay đổi trạng thái không thể đảo ngược, phối hợp với owner ứng dụng để dùng quy trình forward-fix/restore có kiểm soát. Không rollback mù quáng chỉ để đưa version cũ trở lại.

## 16. Kiểm tra credential và dữ liệu có thể đã bị truy cập

Nếu artifact đã chạy trên runner, host hoặc workload có quyền, điều tra cần vượt ra ngoài câu hỏi package đã được cài hay chưa:

- Secret/environment variable nào có thể được process đọc?
- OIDC token hoặc cloud session nào được cấp trong thời gian đó?
- Runner có quyền ghi repository, registry, signing service hoặc deployment API không?
- Workload có thể truy cập cloud metadata, service account hoặc secret mount nào?
- Có outbound connection, API call hoặc truy cập dữ liệu bất thường không?
- Có cache, artifact hoặc log nào chứa dữ liệu nhạy cảm được tạo ra?

Thu hồi/rotate credential có nguy cơ ở issuer, kiểm tra session và audit log. Xóa token file khỏi host không thu hồi bản sao đã bị lấy. Nếu runner hoặc host không còn đáng tin cậy, xử lý theo runbook quarantine/reprovision tương ứng.

## 17. Evidence bundle và chain of custody

Mỗi kết luận về consumer/deployment phải có reference tới dữ liệu hỗ trợ. Evidence bundle nên chứa:

- Incident ID, người thu thập và thời điểm.
- Artifact coordinate, digest, signature và provenance reference.
- Khoảng thời gian điều tra và timezone.
- Query/source system, filter và kết quả export.
- Registry, mirror, proxy, cache và CI access records.
- Deployment desired/actual state và runtime inventory.
- SBOM/package inventory và artifact dẫn xuất.
- Credential/identity audit khi có khả năng bị truy cập.
- Checksum của file evidence, vị trí lưu và quyền truy cập.
- Kết luận, giới hạn dữ liệu và người review.

Giữ log gốc bất biến; phân tích trên bản sao. Hạn chế quyền truy cập evidence vì log có thể chứa tên nội bộ, thông tin khách hàng hoặc metadata nhạy cảm. Không đưa secret thô vào báo cáo. Ghi rõ nguồn nào độc lập với runner/host bị nghi ngờ và nguồn nào có thể bị ảnh hưởng.

## 18. Ví dụ truy vấn và đối soát

Ví dụ dưới đây là pseudocode truy vấn; tên bảng và API phụ thuộc nền tảng. Mục đích là truy vấn theo digest và liên kết các nguồn, không phải một câu lệnh chạy trực tiếp.

~~~sql
-- Registry: tìm consumer đã pull digest bị ảnh hưởng
SELECT principal, client, source_ip, event_time, repository, digest
FROM registry_access_events
WHERE digest = :affected_digest
  AND event_time BETWEEN :start_time AND :containment_time;

-- Deployment: tìm desired/actual workload tham chiếu digest
SELECT environment, cluster, namespace, workload, instance_id,
       desired_digest, actual_digest, observed_at
FROM deployment_inventory
WHERE desired_digest = :affected_digest
   OR actual_digest = :affected_digest;

-- CI: tìm job đã tải hoặc dùng package
SELECT repository_id, workflow_revision, run_id, attempt, job_id,
       runner_id, package_coordinate, package_digest, event_time
FROM ci_dependency_events
WHERE package_digest = :affected_digest
  AND event_time BETWEEN :start_time AND :containment_time;
~~~

Kết quả truy vấn chỉ có giá trị trong phạm vi dữ liệu được thu thập và retention của hệ thống. Cần kiểm tra phân trang, replica, region, timezone và cách registry biểu diễn digest. Nếu truy vấn theo package coordinate thay vì digest, có thể trả về nhiều version hoặc bỏ sót bản copy đã đổi tên.

## 19. Ví dụ bảng theo dõi consumer và deployment

Trong incident, duy trì một bảng có owner và trạng thái:

| Consumer/resource | Nguồn bằng chứng | Trạng thái xác minh | Hành động/owner |
|---|---|---|---|
| Registry chính | Push/pull audit theo digest | Đã nhận diện principal và thời điểm | Quarantine object / registry owner |
| Mirror khu vực | Replication event và digest đích | Chờ đối chiếu replica offline | Chặn sync / platform owner |
| CI runner pool | Dependency event và cache inventory | Đã tải; cần xác minh thực thi | Purge cache, kiểm tra runner / CI owner |
| Build downstream | Provenance và SBOM của artifact dẫn xuất | Có component liên quan | Rebuild / service owner |
| Production cluster | Actual image digest và rollout history | Đang chạy digest bị ảnh hưởng | Replace/rollback / SRE owner |
| Customer download | Portal log và support confirmation | Phạm vi chưa đầy đủ | Disable channel, phối hợp thông báo / release owner |

Các trạng thái như “chờ đối chiếu” hoặc “không đủ log” phải được giữ nguyên cho đến khi có bằng chứng. Không đánh dấu sạch chỉ để đóng incident.

## 20. Tiêu chí đóng phạm vi ảnh hưởng

Chỉ nên kết luận một hệ thống đã được xử lý khi:

- Digest bị ảnh hưởng đã được xác định và có lịch sử tag/manifest liên quan.
- Registry, mirror, proxy, cache và artifact store trong phạm vi đã được kiểm tra.
- Downstream pipeline và artifact dẫn xuất đã được rà soát theo dependency/materials.
- Deployment desired/actual state đã được đối chiếu ở từng environment/region.
- Instance cũ đã dừng hoặc được thay thế; không còn workload chưa kiểm tra trong phạm vi đã định.
- Credential/session có nguy cơ đã được revoke/rotate và audit log đã được xem xét.
- Artifact thay thế có digest, provenance, signature, SBOM và gate result hợp lệ.
- Consumer/customer ngoài tổ chức đã được đánh giá hoặc có kế hoạch phối hợp.
- Khoảng trống telemetry, retention và hệ thống chưa truy cập được được ghi rõ.
- Incident owner và reviewer chấp thuận phạm vi còn lại.

Không thể chứng minh “không có consumer nào” nếu registry không lưu pull log và không có nguồn bổ sung. Trong trường hợp đó, ghi kết luận là phạm vi chưa xác định, nêu giả định và quyết định risk owner.

## 21. Phòng ngừa cho lần điều tra tiếp theo

Để truy vết nhanh hơn trong tương lai:

- Dùng digest bất biến trong promotion và deployment record.
- Bật registry audit cho push, pull, retag, delete và replication.
- Thu log từ proxy/cache và giữ metadata producer/consumer.
- Gắn run ID, attempt, repository ID, workflow revision và builder identity vào provenance.
- Lưu SBOM cho artifact cuối và liên kết component với digest.
- Duy trì inventory runtime/cluster/host theo digest thực tế.
- Gửi deployment event và registry event đến hệ thống log độc lập.
- Thiết lập retention đủ dài cho incident investigation.
- Theo dõi cache, mirror và artifact dẫn xuất như consumer riêng.
- Kiểm thử khả năng truy vấn ngược từ CVE/package tới service, deployment và owner.
- Ghi owner và contact cho từng registry, runner pool, cluster và release channel.

## 22. Checklist kiểm tra hệ thống đã nhận hoặc triển khai gói bị ảnh hưởng

- [ ] Artifact bị ảnh hưởng được xác định bằng package coordinate và digest bất biến.
- [ ] Khoảng thời gian điều tra dựa trên last-known-good và thời điểm containment.
- [ ] Primary registry, mirror, proxy, replica và backup được kiểm tra.
- [ ] Pull/download/cache event được truy vấn theo digest và principal.
- [ ] CI runner, downstream workflow, build cache và workspace được kiểm tra.
- [ ] Artifact dẫn xuất, vendored dependency, image layer và package lồng nhau được rà soát.
- [ ] Deployment desired state và actual runtime digest được đối chiếu.
- [ ] Instance, cluster, region, host, function và workload tạm thời được tính đến.
- [ ] Đã phân biệt downloaded, cached, installed, embedded, executed và active.
- [ ] Credential, token, session và tài nguyên có thể bị truy cập được đánh giá.
- [ ] Artifact bị ảnh hưởng đã được quarantine/chặn phân phối ở mọi đường liên quan.
- [ ] Artifact thay thế được build, scan, ký và xác minh theo digest mới.
- [ ] Rollout/redeploy/rollback được xác nhận bằng actual state, không chỉ job success.
- [ ] Evidence bundle có query, nguồn, timestamp, checksum, owner và giới hạn dữ liệu.
- [ ] Khoảng trống log hoặc consumer chưa xác định được ghi rõ và có risk owner.
- [ ] Incident chỉ đóng sau khi scope, credential, deployment và recovery được review.

## Kết luận

Thu hồi artifact khỏi registry không chứng minh mọi bản sao đã biến mất hoặc mọi workload đã được thay thế. Điều tra phải theo dấu digest qua registry, mirror, proxy, cache, runner, downstream build, artifact dẫn xuất và deployment runtime. Cần phân biệt đã tải, đã cài, đã nhúng, đã thực thi và đang chạy; đối chiếu desired state với digest thực tế trên từng instance. Khi log thiếu, ghi rõ giới hạn và không suy diễn rằng hệ thống sạch. Containment phải chặn mọi đường phân phối, quarantine bản sao liên quan, đánh giá credential có thể đã bị truy cập và triển khai artifact thay thế đã xác minh. Chỉ đóng incident khi có evidence cho phạm vi đã kiểm tra, actual state đã được xác nhận và các khoảng trống còn lại được risk owner chấp thuận.
