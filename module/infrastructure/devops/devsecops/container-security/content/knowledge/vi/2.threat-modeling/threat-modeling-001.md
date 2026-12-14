# Xác định tài sản cần bảo vệ và dữ liệu nhạy cảm

Trong bảo mật container, câu hỏi đầu tiên của mô hình đe dọa (threat modeling) không phải là “kẻ tấn công sẽ dùng kỹ thuật nào?”, mà là **“điều gì có giá trị, đang nằm ở đâu, ai được phép sử dụng và hậu quả nếu nó bị truy cập, sửa đổi hoặc làm gián đoạn?”**. Trả lời rõ những câu hỏi này giúp nhóm DevSecOps phân bổ đúng công sức cho bảo mật image, pipeline CI/CD, registry, Pod/Kubernetes và hệ thống chạy ứng dụng.

Bài học thuộc chương **Mô hình đe dọa** của học phần **DEVSECOPS_CONTAINER_SECURITY**. Phạm vi bao trùm vòng đời container từ build, phân phối đến runtime, với trọng tâm là xác định **tài sản cần bảo vệ**, **dữ liệu nhạy cảm**, **đường đi của dữ liệu**, **ranh giới tin cậy** và **mức độ ưu tiên bảo vệ**. Các biện pháp như quét lỗ hổng, SBOM, giới hạn đặc quyền, secrets và quan sát runtime được xem là nguồn thông tin hoặc kiểm soát liên quan; bước này chưa thay thế việc phân tích kịch bản tấn công và thiết kế kiểm soát chi tiết ở các bài sau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tài sản (asset), dữ liệu nhạy cảm (sensitive data), bí mật xác thực (secret), danh tính và ranh giới tin cậy.
2. Lập danh mục tài sản ở các giai đoạn source → build → registry → deploy → runtime → sao lưu/thu hồi.
3. Xác định vị trí lưu trữ, đường truyền, thành phần được phép truy cập và vòng đời của từng loại dữ liệu.
4. Phân loại mức độ nhạy cảm và đánh giá hậu quả theo tính bí mật, toàn vẹn, sẵn sàng và khả năng xác minh nguồn gốc.
5. Tạo **asset register** có chủ sở hữu và bằng chứng, đủ làm đầu vào cho phân tích mối đe dọa và lựa chọn kiểm soát.

## 1. Nền tảng: tài sản nào thực sự cần bảo vệ?

**Tài sản** là mọi thứ mà việc mất, bị đọc trái phép, bị sửa đổi hoặc không thể sử dụng sẽ gây thiệt hại cho ứng dụng, tổ chức hoặc người dùng. Tài sản có thể là dữ liệu, mã nguồn, artifact, danh tính, cấu hình, quyền truy cập, hạ tầng và cả khả năng phục hồi dịch vụ.

**Dữ liệu nhạy cảm** là tập con dữ liệu cần kiểm soát truy cập hoặc xử lý đặc biệt vì tiết lộ, sửa đổi hay sử dụng sai mục đích sẽ gây hại. **Secret** là một dạng dữ liệu nhạy cảm đặc biệt dùng để chứng thực hoặc cấp quyền, chẳng hạn token, mật khẩu, khóa API, private key. Không phải tài sản nào cũng là dữ liệu nhạy cảm: một image công khai vẫn cần bảo vệ **tính toàn vẹn** để tránh bị thay thế; một dịch vụ đặt hàng vẫn cần bảo vệ **tính sẵn sàng** dù dữ liệu đầu vào không chứa secret.

Ví dụ:

| Đối tượng | Là tài sản? | Có thể là dữ liệu nhạy cảm? | Mối quan tâm chính |
| --- | --- | --- | --- |
| Source code của ứng dụng | Có | Có, nếu là mã nội bộ hoặc chứa thông tin kinh doanh | Rò rỉ logic, thay đổi mã, chèn backdoor |
| Image đã build | Có | Có thể có, nếu đóng gói file nội bộ hoặc làm lộ thông tin cấu trúc | Nguồn gốc, toàn vẹn, thành phần dễ bị tấn công |
| Khóa ký image hoặc artifact | Có | **Có, mức rất cao** | Giả mạo nguồn gốc artifact |
| Registry công khai | Có | Metadata hoặc image riêng tư có thể nhạy cảm | Đẩy/xóa/ghi đè artifact, gián đoạn phân phối |
| Dữ liệu cá nhân của khách hàng | Có | **Có** | Tiết lộ, sửa sai, lưu quá hạn |
| ServiceAccount của Pod | Có | Token gắn với danh tính là nhạy cảm | Leo thang quyền khi lộ token hoặc cấp quyền quá rộng |
| Nhật ký ứng dụng | Có | Có thể có IP, email, token, nội dung yêu cầu | Truy cập trái phép, lưu giữ, phục vụ điều tra |
| Năng lực chạy workload | Có | Không nhất thiết | Dừng dịch vụ, chiếm tài nguyên, mất khả dụng |

### 1.1. Đặt mục tiêu bảo mật cho từng tài sản

Không gán một nhãn “quan trọng” chung cho mọi tài sản. Hãy ghi hậu quả theo các thuộc tính:

- **Confidentiality — bí mật:** ai không được đọc? Ví dụ lộ token truy cập registry cho phép kéo image riêng tư.
- **Integrity — toàn vẹn:** ai không được thay đổi? Ví dụ image bị thay trong registry dẫn đến triển khai mã độc, dù image không chứa dữ liệu bí mật.
- **Availability — sẵn sàng:** tài sản có cần hiện diện đúng thời điểm không? Ví dụ registry hoặc DNS không hoạt động khiến autoscaling/pull image thất bại.
- **Authenticity/Provenance — xác thực nguồn gốc:** làm sao biết ai tạo hoặc phê duyệt artifact? Digest giúp đối chiếu nội dung; chữ ký và provenance có thể bổ sung khả năng xác thực nguồn gốc nếu được kiểm tra theo chính sách tin cậy phù hợp.
- **Auditability/Recoverability — truy vết và khôi phục:** có đủ log, bản sao lưu và khả năng đối chiếu để xác định sự cố, phục hồi chính xác không?

Hai tài sản cùng là file văn bản có thể có mục tiêu khác nhau: file cấu hình tính phí cần ưu tiên **toàn vẹn**, còn bản sao cơ sở dữ liệu khách hàng thường cần bảo vệ đồng thời **bí mật, toàn vẹn và khả năng khôi phục**.

## 2. Xác định phạm vi và ranh giới trước khi kiểm kê

Trước khi liệt kê tài sản, cần xác định **hệ thống được mô hình hóa**: một ứng dụng container, một namespace, một cluster, một pipeline phát hành hay toàn bộ nền tảng. Phạm vi hẹp có thể thực hiện nhanh nhưng phải ghi rõ các dịch vụ bên ngoài mà hệ thống phụ thuộc.

Trong một ứng dụng triển khai lên Kubernetes, phạm vi thực tế thường bao gồm:

| Giai đoạn / vùng | Nơi tài sản có thể tồn tại | Câu hỏi cần đặt |
| --- | --- | --- |
| Thiết kế và source | Máy lập trình, Git repository, package manager, cấu hình IaC | Ai được xem/sửa mã? Có secret trong lịch sử commit hoặc file mẫu không? |
| Build và kiểm thử | CI runner, build context, cache, artifact trung gian, CI log | Runner có quyền gì? Có dữ liệu hoặc secret bị đưa vào layer hay log không? |
| Phân phối | Container registry, tag, digest, chữ ký, SBOM, provenance | Ai được push, pull, delete? Tài khoản robot có phạm vi quyền nào? |
| Khai báo triển khai | GitOps repo, Helm values, manifests, admission, Kubernetes API | Ai được thay đổi image, ServiceAccount, volume và security context? |
| Runtime | Pod, container filesystem, memory, network, node, volume, secrets | Workload nào có thể tiếp cận dữ liệu nào? Nó có quyền lên node hoặc API không? |
| Quan sát và phục hồi | Log/trace/metrics, object storage, backup, snapshot, hệ thống cảnh báo | Có lộ payload hoặc token trong telemetry? Ai được tải backup? |

**Ranh giới tin cậy (trust boundary)** là điểm mà quyền quản trị, danh tính hoặc giả định về mức độ tin cậy thay đổi. Điển hình là từ developer sang CI, CI sang registry, registry sang cluster, Internet sang ingress, Pod sang database, Pod sang Kubernetes API, ứng dụng sang hệ thống logging bên thứ ba. Mỗi lần dữ liệu đi qua ranh giới này là một điểm cần ghi lại: ai xác thực, có mã hóa khi truyền hay không, có kiểm tra tính toàn vẹn hay không, có được ghi log hay lưu cache không?

Sơ đồ sau chỉ là ví dụ; ở một hệ thống cụ thể, đường đi thực tế phải được đối chiếu với cấu hình và người chịu trách nhiệm:

~~~mermaid
flowchart LR
    DEV["Developer / Git"] --> CI["CI runner / build"]
    CI --> REG["Container registry"]
    REG --> K8S["Cluster / admission"]
    K8S --> APP["Pod: shop-api"]
    USER["Người dùng"] --> IN["Ingress / API gateway"]
    IN --> APP
    APP --> DB["Database"]
    APP --> PAY["Payment API"]
    APP --> LOG["Log / trace backend"]
    K8S --> SEC["Kubernetes Secret / identity"]
    SEC --> APP
    classDef boundary stroke-dasharray: 5 5,stroke-width:2px
    class CI,REG,K8S,APP boundary
~~~

Chú ý: **image registry**, **dữ liệu khách hàng trong database**, **Secret của Kubernetes** và **log backend** có thể được quản trị bởi các nhóm khác nhau. Sở hữu chung một cluster không đồng nghĩa cùng một mức tin cậy hay cùng một quyền truy cập.

## 3. Danh mục tài sản theo vòng đời container

### 3.1. Tài sản của chuỗi cung ứng phần mềm

1. **Mã nguồn và dependency:** code, Dockerfile, script build, package lockfile, base image, package nội bộ. Kiểm kê repository, nhánh phát hành, nguồn dependency và ai có quyền merge.
2. **Hệ thống build:** CI runner, identity của pipeline, cache, log, artifact trung gian, biến cấu hình, quyền gọi registry và hệ thống triển khai. Build runner có thể là điểm nối giữa nhiều vùng tin cậy nên quyền của nó đặc biệt đáng chú ý.
3. **Image và metadata:** layer image, manifest, digest, tag, SBOM, vulnerability report, attestation/provenance, chữ ký. Các artifact này hỗ trợ kiểm soát toàn vẹn và truy xuất nguồn gốc; một số metadata cũng tiết lộ tên package nội bộ, đường dẫn build hoặc cấu trúc hệ thống.
4. **Thông tin xác thực phát hành:** token push registry, credentials CI, khóa ký, chứng chỉ, OIDC identity và quyền phát hành. Giá trị secret cần kiểm soát chặt; **đối tượng và phạm vi quyền** cũng phải được mô hình hóa như một tài sản.

Điểm dễ nhầm: **tag image có thể được gán lại** tùy cấu hình registry. **Digest** xác định nội dung artifact để đối chiếu, nhưng chỉ riêng digest không chứng minh tác giả hay tính an toàn của image. Cần biết ai được phép xuất bản digest đó và hệ thống triển khai tin vào chứng cứ nào.

### 3.2. Tài sản của nền tảng điều phối và runtime

- **Control plane:** Kubernetes API, etcd, admission webhooks, cấu hình RBAC, chính sách và audit log. Đây là các điểm kiểm soát có thể ảnh hưởng nhiều workload.
- **Workload identity:** ServiceAccount, token được cấp cho Pod, workload identity liên kết với cloud IAM, tài khoản của operator/controller. Khả năng gọi Kubernetes API hoặc dịch vụ cloud phụ thuộc quyền thật sự được cấp, không chỉ phụ thuộc tên ServiceAccount.
- **Cấu hình triển khai:** Deployment, Pod spec, StatefulSet, Job/CronJob, Helm values, Kustomize patches, ConfigMap, Secret, network policy, volume và security context. Lỗi cấu hình có thể làm lộ cả dữ liệu lẫn quyền truy cập.
- **Node và runtime:** máy chủ, kubelet, container runtime, kernel, namespace, cgroups, host filesystem, socket runtime, volume cục bộ. Nếu workload được cấp đặc quyền quá lớn, vùng ảnh hưởng có thể vượt khỏi container.
- **Đường truyền:** Ingress/Gateway, Service, egress, DNS, service mesh, endpoint nội bộ và bên ngoài. Khai báo nơi dữ liệu được gửi đến giúp phát hiện lưu lượng tới bên không có quyền nhận dữ liệu.

**ConfigMap không được thiết kế để giữ secret.** Kubernetes Secret có mục đích lưu dữ liệu nhạy cảm nhưng giá trị trong trường dữ liệu thường chỉ được biểu diễn bằng base64 khi xuất ra YAML; **base64 không phải mã hóa**. Mức bảo vệ thực tế còn phụ thuộc RBAC, cấu hình mã hóa Secret khi lưu trong etcd, khả năng truy cập Pod/node, backup và log.

### 3.3. Tài sản nghiệp vụ và dữ liệu khi ứng dụng chạy

Không được dừng ở “chúng ta đã bảo vệ Pod”. Pod chỉ là nơi xử lý dữ liệu nghiệp vụ. Cần xác định:

- **Dữ liệu đầu vào:** thông tin tài khoản, đơn hàng, email, địa chỉ, mã định danh, file upload, payload webhook.
- **Dữ liệu xử lý:** kết quả tính tiền, quyền người dùng, bản ghi tạm, cache, session, hàng đợi, dữ liệu nằm trong bộ nhớ.
- **Dữ liệu lưu trữ:** database, persistent volume, object storage, snapshot, backup, bản sao phục vụ phân tích.
- **Dữ liệu đầu ra:** API response, báo cáo, log, trace, event, thông báo email, bản xuất CSV.
- **Khả năng cung cấp dịch vụ:** khả năng đặt hàng, xác nhận thanh toán, phục hồi sau sự cố, duy trì SLA/SLO.

Dữ liệu có thể tồn tại ở dạng **at rest** (lưu trữ), **in transit** (đang truyền) hoặc **in use** (được xử lý trong bộ nhớ/tiến trình). Một dữ liệu nhạy cảm thường đi qua nhiều trạng thái: nhận tại API, giải mã trong tiến trình, ghi vào database, tạo log/trace, nhân bản vào backup. Chỉ bảo vệ database là chưa đủ.

## 4. Nhận diện và phân loại dữ liệu nhạy cảm

Phân loại nhằm quyết định **ai được truy cập, được sao chép đi đâu, cần giữ bao lâu và hậu quả khi vi phạm**. Dùng hệ phân loại của tổ chức nếu đã có; dưới đây là một mẫu thực hành, không phải chuẩn pháp lý áp dụng cho mọi đơn vị.

| Mức tham khảo | Ví dụ trong hệ thống container | Cách hiểu khi lập mô hình |
| --- | --- | --- |
| **Công khai** | Tài liệu API công bố, image được phát hành công khai | Không cần giữ kín nội dung, nhưng vẫn phải bảo vệ tính toàn vẹn và nguồn gốc |
| **Nội bộ** | Tên namespace, sơ đồ dịch vụ, một phần telemetry, tài liệu vận hành | Chỉ người/nhóm được phép xem; khi kết hợp có thể tiết lộ topology |
| **Mật** | Source code chưa công bố, customer profile, dữ liệu đơn hàng, backup, báo cáo bảo mật nội bộ | Rò rỉ hoặc sửa đổi có thể ảnh hưởng khách hàng và hoạt động |
| **Hạn chế nghiêm ngặt** | Private key, token có quyền cao, credentials production, dữ liệu định danh rất nhạy cảm | Phạm vi người và workload được phép truy cập tối thiểu; cần kiểm soát vòng đời chặt |

Phân loại không dựa riêng vào **định dạng** hoặc **tên file**. Một chuỗi ngẫu nhiên có thể là token; file **config.json** có thể chứa password; một log trông “vô hại” có thể chứa URL ký sẵn, header Authorization hoặc địa chỉ IP gắn với người dùng. Ngược lại, một hostname công khai có thể không cần đánh dấu “mật”, dù vẫn là thông tin hữu ích cho kiểm kê kiến trúc.

### 4.1. Các nhóm dữ liệu cần rà soát có chủ đích

| Nhóm | Nơi dễ xuất hiện | Dấu hiệu / câu hỏi nhận diện |
| --- | --- | --- |
| **Credentials và khóa** | Secret store, CI variables, env, volume mount, file cấu hình, shell history | Có cấp quyền truy cập không? Có thể thu hồi/xoay vòng không? |
| **Dữ liệu cá nhân** | Request/response, database, log, analytics, export, backup | Có gắn với một người trực tiếp hoặc gián tiếp không? |
| **Dữ liệu tài chính/nghiệp vụ** | Order, billing, payment callback, queue, event | Tiết lộ hoặc sửa đổi ảnh hưởng giao dịch thế nào? |
| **Dữ liệu hệ thống nội bộ** | SBOM, manifest, endpoint nội bộ, trace, lỗi stack | Có tiết lộ phiên bản, cấu trúc, quyền hay điểm yếu để khai thác không? |
| **Dữ liệu vận hành và điều tra** | Audit log, alert, snapshot, incident artifacts | Ai được xem, sửa hoặc xóa bằng chứng? Có chứa dữ liệu người dùng không? |

**Quy tắc quan trọng:** phân loại theo **ngữ cảnh và khả năng kết hợp**. Một request ID riêng lẻ có thể ít nhạy cảm; ghép request ID với trace chứa email và payload có thể tái xác định người dùng. Cần xem luồng dữ liệu và người nhận cuối cùng, không chỉ từng trường riêng biệt.

### 4.2. Phân biệt secret, reference tới secret và quyền của danh tính

Trong Pod spec, khai báo **tên** một Kubernetes Secret hoặc tên **key** trong Secret không tự động tiết lộ giá trị secret. Tuy nhiên tên đó vẫn có thể làm lộ cấu trúc nội bộ và cần được xem là metadata. Quyền đọc Secret hoặc quyền tạo Pod sử dụng Secret ở cùng namespace, tùy RBAC và chính sách áp dụng, cũng là rủi ro cần đánh giá.

Một ServiceAccount có thể không chứa một “mật khẩu” hiển thị trong file cấu hình, nhưng khi token hoặc quyền liên quan bị lạm dụng, hậu quả có thể lớn hơn lộ một cấu hình thông thường. Hãy kiểm kê riêng **(1) định danh, (2) thông tin xác thực, (3) quyền được cấp, (4) nơi có thể sử dụng quyền đó**.

## 5. Quy trình 7 bước xây dựng danh mục tài sản

### Bước 1 — Khoanh phạm vi và xác nhận người chịu trách nhiệm

Ghi tên ứng dụng/namespace, cluster/môi trường, pipeline, registry, database, hệ thống ngoài và các bên quản trị. Xác định **asset owner** (người chịu trách nhiệm nghiệp vụ/bảo mật) và **technical custodian** (người vận hành, quản lý kiểm soát); hai vai trò có thể khác nhau. Nếu chưa xác nhận được owner, ghi “chưa xác định” cùng việc cần theo dõi, không đoán.

### Bước 2 — Liệt kê tài sản bằng nhiều nguồn chứng cứ

Khảo sát có chọn lọc source/Dockerfile, CI configuration, registry, manifests/IaC, RBAC, secret manager, catalog database, lưu đồ API và cấu hình telemetry. Đối chiếu với người vận hành để tìm tài sản “ngoài tầm nhìn” như backup, môi trường thử nghiệm, log export, runner tự quản lý hoặc artifact tồn tại quá hạn.

Ưu tiên **metadata thay cho giá trị bí mật**. Ví dụ, cần biết secret tên nào được ứng dụng tham chiếu, ai sở hữu và cách xoay vòng; không cần sao chép mật khẩu thật vào bảng kiểm kê.

### Bước 3 — Vẽ luồng dữ liệu và các lần sao chép

Với mỗi luồng, ghi **nguồn → xử lý → đích**, loại dữ liệu, giao thức/kênh, danh tính thực hiện, nơi lưu tạm, môi trường nhận dữ liệu và ranh giới tin cậy. Đừng quên luồng thứ cấp: retry queue, dead-letter queue, cache, log, trace, báo cáo, backup và công cụ hỗ trợ khách hàng.

Mỗi bản sao làm tăng bề mặt tiếp xúc. Nếu API che bớt thông tin cá nhân ở response nhưng log ghi nguyên request body, dữ liệu vẫn có đường lộ khác.

### Bước 4 — Phân loại độ nhạy cảm và mục tiêu bảo mật

Xác định mức phân loại; ghi riêng hậu quả đối với bí mật, toàn vẹn, sẵn sàng và nguồn gốc. Nêu rõ yêu cầu kiểm soát như “chỉ workload X được đọc”, “chỉ pipeline phát hành được push”, “cần khôi phục trong thời hạn đã định”. Tránh các mô tả mơ hồ như “bảo mật cao”.

### Bước 5 — Ghi danh tính, quyền và ranh giới tin cậy

Với mỗi tài sản, xác định **principal** (người dùng, robot account, ServiceAccount, controller hoặc dịch vụ ngoài) được quyền đọc/ghi/xóa/triển khai. Ghi ranh giới giữa tenant, namespace, cluster, tài khoản cloud, nhà cung cấp và môi trường production/staging. Namespace là đơn vị tổ chức và phân quyền hữu ích, **không phải hàng rào an toàn tuyệt đối** khi quyền cluster/node bị cấp sai.

### Bước 6 — Đánh giá ảnh hưởng, ưu tiên và khoảng trống

Đặt câu hỏi: lộ tài sản này ảnh hưởng bao nhiêu người/workload? Có quyền lan sang cluster hoặc môi trường khác không? Có thể phát hiện, thu hồi, khôi phục hay xoay vòng không? Có chứa dữ liệu cần tuân thủ chính sách nội bộ hoặc pháp lý áp dụng không? Đánh dấu phần nào chưa có bằng chứng thay vì mặc định là an toàn.

### Bước 7 — Xác minh và duy trì danh mục

Đối chiếu danh mục với manifest đã triển khai, pipeline, quyền thực tế và chủ sở hữu; phê duyệt các điểm chưa rõ. Cập nhật khi thêm dữ liệu, secret, image source, workload identity, vendor hoặc đường xuất log; đồng thời đưa việc rà soát vào quy trình thay đổi kiến trúc và ứng phó sự cố.

## 6. Mẫu asset register có thể sử dụng ngay

Một bảng hữu ích cần trả lời được **“tài sản ở đâu, ai chịu trách nhiệm, ai có quyền, đi qua ranh giới nào, rủi ro nào đáng ưu tiên và bằng chứng nằm ở đâu?”**

| Trường | Ý nghĩa |
| --- | --- |
| ID / tên | Mã ổn định để tham chiếu giữa threat model, backlog và incident |
| Owner / custodian | Chủ sở hữu nghiệp vụ và đầu mối kỹ thuật |
| Giai đoạn / vị trí | Build, registry, deployment, runtime, storage, telemetry, backup; nêu môi trường |
| Loại & phân loại | Image, secret, danh tính, dữ liệu nghiệp vụ, log… và mức nhạy cảm |
| Tác động bảo mật | Hậu quả khi mất bí mật, toàn vẹn, sẵn sàng hoặc nguồn gốc |
| Luồng và ranh giới | Nguồn, đích, giao thức, nơi dữ liệu bị sao chép / chuyển quyền quản trị |
| Chủ thể có quyền | Nhóm người, ServiceAccount, pipeline, vendor và quyền đọc/ghi/xóa |
| Kiểm soát / khoảng trống | Cơ chế hiện có và điều chưa được kiểm chứng |
| Vòng đời | Khi nào tạo, dùng, xoay vòng, lưu giữ, thu hồi và xóa |
| Chứng cứ / ngày xác minh | Manifest, cấu hình đã loại bỏ secret, tài liệu kiến trúc, kết quả review |

**Ví dụ rút gọn cho một hệ thống giả định:**

| ID | Tài sản | Nhạy cảm | Owner | Vị trí & ranh giới | Hậu quả chính |
| --- | --- | --- | --- | --- | --- |
| A-01 | Registry push identity | Hạn chế nghiêm ngặt | Platform team | CI → registry | Kẻ khác đẩy image giả mạo hoặc phá hỏng release |
| A-02 | Image shop-api và digest được duyệt | Nội bộ | App/Release team | Registry → cluster | Chạy nhầm mã hoặc mã chưa được phê duyệt |
| A-03 | DB credential cho shop-api | Hạn chế nghiêm ngặt | Data/Platform team | Secret store → Pod → database | Truy cập dữ liệu vượt quyền ứng dụng |
| A-04 | Hồ sơ và đơn hàng khách hàng | Mật | Product/Data team | API → Pod → DB → backup | Rò rỉ/sửa đổi dữ liệu nghiệp vụ |
| A-05 | ServiceAccount shop-api | Nội bộ; token là bí mật | Platform team | Pod → Kubernetes API (nếu dùng) | Lạm dụng quyền API nếu token lộ hoặc RBAC quá rộng |
| A-06 | Log/trace của shop-api | Mật nếu chứa dữ liệu người dùng | SRE/App team | Pod → telemetry backend | Lộ request, thông tin cá nhân hoặc dấu vết xác thực |

Mức phân loại và owner trong bảng là **giả định minh họa**, không phải đánh giá đã xác minh của một hệ thống thật. Bảng kiểm kê không nên chứa giá trị mật khẩu, token hay private key; chỉ lưu **tham chiếu an toàn** và metadata cần thiết.

## 7. Các vị trí dễ bỏ sót dữ liệu nhạy cảm trong container

### 7.1. Build context và image layer

Một lệnh sao chép quá rộng trong Dockerfile có thể đưa file cấu hình nội bộ hoặc secret vào build context, image hoặc cache. Nếu secret từng được ghi vào một layer rồi xóa ở layer sau, nội dung layer cũ vẫn có thể tồn tại trong artifact. File **.dockerignore** giúp giới hạn build context nhưng không thay thế secret management. **Build ARG** cũng không phải nơi phù hợp để giữ credential: giá trị có thể xuất hiện trong metadata hoặc log tùy cách build.

**Tài sản cần ghi:** đường dẫn build context, image/layer/cache, tài khoản truy cập cache, nguồn base image, file có thể bị copy, secret được CI cung cấp và quyền xuất artifact. Khi cần cung cấp secret lúc build, dùng cơ chế secret mount phù hợp của hệ thống build, tránh ghi ra layer và vẫn kiểm tra script có in secret ra log hay không.

### 7.2. Registry, SBOM và thông tin xuất bản

Registry có thể lưu image riêng tư, tag có thể bị cập nhật, thông tin artifact hoặc metadata chi tiết. SBOM có ích để kiểm kê package và hỗ trợ phân tích lỗ hổng, nhưng có thể tiết lộ tên thành phần nội bộ, cấu trúc dependency hoặc đường dẫn. Provenance có thể ghi thông tin build, repository hoặc runner. **Phân loại và giới hạn quyền xem theo nội dung thực**, không mặc định mọi SBOM đều bí mật hoặc mọi SBOM đều an toàn để công khai.

**Tài sản cần ghi:** repository image, quyền pull/push/delete, digest và chính sách pin image, chữ ký, khóa ký/identity, SBOM, provenance, retention, bản sao/replication và audit log.

### 7.3. Manifest, environment và volume

Khai báo trực tiếp password bằng giá trị rõ trong manifest, Helm values hoặc biến môi trường dễ khiến secret bị lưu trong Git, lịch sử triển khai, output công cụ hoặc log. Tham chiếu qua **secretKeyRef** giảm nhu cầu đặt giá trị rõ trong manifest, nhưng **secret vẫn được đưa vào môi trường tiến trình** khi Pod chạy và có thể bị lộ qua lỗi ứng dụng, debug dump hoặc quyền đọc không phù hợp. Mount Secret dưới dạng volume cũng cần kiểm soát người đọc và vòng đời.

Ngoài Secret, cần kiểm kê PersistentVolumeClaim, hostPath mount, runtime socket, projected ServiceAccount token và file tạm. Đặc biệt, quyền truy cập socket container runtime hoặc host filesystem có thể mở rộng ảnh hưởng vượt phạm vi Pod.

### 7.4. Runtime, mạng và telemetry

Dữ liệu nhạy cảm có thể xuất hiện ở HTTP header, request body, memory dump, /tmp, queue, cache, log stdout/stderr, trace attributes, hệ thống APM và các bản export. Telemetry có thể được gửi sang tài khoản hoặc nhà cung cấp khác; đó là một **ranh giới tin cậy mới**.

Cần hỏi: ứng dụng có log raw Authorization header không; có đưa PII vào label metric gây sao chép rộng không; ai đọc log production; dữ liệu được giữ bao lâu; cảnh báo và incident ticket có đính kèm payload thật không?

### 7.5. Backup, môi trường thử nghiệm và dữ liệu còn sót

Bản sao database, snapshot volume, export sự cố và dữ liệu được dùng lại ở môi trường staging thường có phạm vi quyền khác production. Secret đã được rotate không chắc đã biến mất khỏi log, image cũ, CI cache hoặc backup. Kiểm kê phải bao gồm **lưu giữ, sao chép, phục hồi thử và xóa/thu hồi**.

## 8. Tình huống xuyên suốt: ứng dụng shop-api trên Kubernetes

**Giả định:** nhóm phát triển có một pipeline build image từ Git, đẩy vào registry; cluster Kubernetes chạy Deployment **shop-api** tại namespace **demo**. Ứng dụng nhận đơn hàng qua Ingress, đọc/ghi PostgreSQL, gọi cổng thanh toán ngoài và gửi log đến hệ thống tập trung. Các tên và giá trị dưới đây đều là ví dụ giả lập.

Mẫu manifest rút gọn để **đọc và xác định tài sản**, không đại diện cho cấu hình hoàn chỉnh để chạy production:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      serviceAccountName: shop-api
      containers:
        - name: api
          image: registry.example.test/shop/api:v1.4.2
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db
                  key: password
            - name: PAYMENT_API_ENDPOINT
              value: https://payments.example.test/api
          ports:
            - containerPort: 8080
~~~

Từ mẫu này có thể xác định **ít nhất** các đối tượng sau: registry và image reference; Deployment/Pod; ServiceAccount **shop-api**; Secret **shop-db** (chỉ là tham chiếu, chưa biết giá trị); thông tin kết nối database; endpoint thanh toán ngoài; lưu lượng HTTP qua port 8080. Manifest **chưa cho biết** ai sở hữu từng tài sản, ServiceAccount có RBAC gì, Pod có gửi log chứa PII không, DB ở đâu và dữ liệu backup đi về đâu. Những chỗ này phải được xác minh bằng chứng khác.

| Luồng | Tài sản di chuyển | Ranh giới tin cậy | Câu hỏi cần xác minh |
| --- | --- | --- | --- |
| Git → CI → registry | Source, artifact, build identity, push credential | Quyền developer/CI/registry | Ai cho phép phát hành và sửa image reference? |
| Registry → cluster | Image, digest, thông tin nguồn gốc | Hạ tầng phân phối → môi trường chạy | Có ràng buộc digest/chính sách kiểm chứng artifact không? |
| Ingress → shop-api | Phiên đăng nhập, yêu cầu đặt hàng, PII | Mạng ngoài → workload | Dữ liệu nào được xác thực, xử lý và ghi log? |
| shop-api → PostgreSQL | Database credential, hồ sơ, đơn hàng | Pod → datastore | Danh tính ứng dụng có quyền tối thiểu không? |
| shop-api → Payment API | Token kết nối, thông tin giao dịch | Workload → nhà cung cấp ngoài | Gửi trường nào, có cần thiết và được bảo vệ khi truyền không? |
| shop-api → logging/backup | Event, trace, dữ liệu sao chép | Runtime → hệ thống vận hành/lưu trữ | Có lọc dữ liệu nhạy cảm, giới hạn quyền và retention không? |

### Biến kết quả kiểm kê thành phát biểu rủi ro có thể kiểm chứng

Không cần đoán một kỹ thuật khai thác cụ thể để thấy tài sản nào đáng chú ý. Với mỗi tài sản, dùng cấu trúc: **“Nếu [người/tiến trình không có quyền] có thể [đọc/sửa/xóa/sử dụng] [tài sản] tại [ranh giới], thì [hậu quả].”**

1. Nếu identity của pipeline bị dùng trái phép để **push image** lên repository production, kẻ khác có thể làm cluster nhận artifact không được phê duyệt. Cần xác minh phạm vi quyền push và cách workload chọn/kiểm chứng artifact.
2. Nếu Pod hoặc danh tính khác đọc được **DB credential**, dữ liệu đơn hàng có thể bị truy cập vượt quyền. Cần xác minh nơi secret được lưu, ai được đọc, quyền database và phương án rotate.
3. Nếu log backend ghi nguyên **request body** và nhiều nhóm có quyền đọc, PII có thể bị tiết lộ qua đường quan sát thay vì qua database. Cần kiểm tra chính sách log, redaction và retention.
4. Nếu **ServiceAccount token** của shop-api được mount dù ứng dụng không cần Kubernetes API, một sự cố chiếm quyền tiến trình có thể mở thêm đường truy cập API tùy RBAC. Cần xác minh nhu cầu sử dụng API, cấu hình mount token và quyền thực tế.

Đây là **giả thuyết có điều kiện** để ưu tiên điều tra; chỉ kết luận tồn tại lỗ hổng sau khi đối chiếu cấu hình và hành vi thực tế.

## 9. Bài thực hành: kiểm kê mà không sao chép secret thật

**Bối cảnh:** dùng manifest giả lập ở phần 8 hoặc một namespace thực hành đã được cho phép truy cập. Mục tiêu là thu thập **tên tài nguyên, tham chiếu và quyền**, không xuất giá trị Secret, dump environment của tiến trình hay copy dữ liệu khách hàng.

### Phần A — Liệt kê tài sản từ manifest

Đọc manifest và điền tối thiểu bảy mục: source/pipeline (nếu chưa có dữ liệu, ghi “cần xác minh”); image/registry; Deployment; ServiceAccount; tham chiếu Secret; database; Payment API; log backend. Đánh dấu item nào là **dữ liệu**, item nào là **danh tính/quyền**, item nào là **artifact/hạ tầng**.

Ghi câu hỏi chưa trả lời, ví dụ: “Registry có khóa tag không?”, “Có quyền đọc Secret nào cho ServiceAccount?”, “Dữ liệu PII có đi vào log không?”. Không tự giả định câu trả lời.

### Phần B — Kiểm tra metadata an toàn trên môi trường được phép

Các lệnh sau chỉ nhằm lấy tên tài nguyên, image reference và loại Secret; chỉ chạy khi có quyền đối với namespace tương ứng. Chúng **không yêu cầu in giá trị Secret**:

~~~bash
# Xem tên workload và image được khai báo.
kubectl -n demo get deployments \
  -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[*].image

# Xem tên ServiceAccount hiện có.
kubectl -n demo get serviceaccounts

# Xem tên Secret và loại Secret, không lấy trường data.
kubectl -n demo get secrets \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# Xem ServiceAccount tham chiếu trong template của Deployment.
kubectl -n demo get deployment shop-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

Các lệnh liệt kê là **bằng chứng một phần**, không chứng minh Secret an toàn hoặc quyền RBAC tối thiểu. Kết quả inventory vẫn có thể là metadata nhạy cảm; lưu ở nơi được phép và chỉ chia sẻ cho người cần biết. Nếu tổ chức không cho quyền xem tài nguyên thật, hãy thực hiện trên manifest mẫu.

### Phần C — Hoàn thành sổ tài sản

Sao chép bảng mẫu dưới đây vào tài liệu thực hành riêng theo quy trình của lớp/đội, **không đưa secret thật vào bài nộp**:

| ID | Tài sản | Loại / nhạy cảm | Owner | Nơi tồn tại | Luồng & người được truy cập | Hậu quả chính | Bằng chứng / thiếu thông tin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LAB-01 | Image shop-api | Artifact / nội bộ | Cần xác minh | Registry → cluster | CI push; cluster pull (cần xác minh) | Artifact bị thay đổi | Manifest có image tag; chưa rõ digest/chữ ký |
| LAB-02 | Tham chiếu shop-db | Secret / hạn chế nghiêm ngặt | Cần xác minh | Kubernetes Secret → Pod | shop-api đọc password | Lộ truy cập DB | Có secretKeyRef; chưa rõ RBAC/rotate |
| LAB-03 | ... | ... | ... | ... | ... | ... | ... |

**Yêu cầu đầu ra:** ít nhất 7 tài sản, 4 luồng dữ liệu, 3 ranh giới tin cậy, 3 mục “cần xác minh” và 2 phát biểu hậu quả theo mẫu “Nếu… thì…”. Một bảng đẹp nhưng không có owner, luồng và bằng chứng vẫn là bảng chưa đủ để threat model.

## 10. Ưu tiên tài sản để chuẩn bị phân tích đe dọa

Tài sản nhạy cảm nhất chưa chắc là tài sản cần xử lý đầu tiên: phải xét **khả năng tiếp cận**, **mức đặc quyền**, **phạm vi ảnh hưởng** và **khả năng khôi phục**. Dưới đây là một khung định tính để sắp xếp điều cần xác minh, không phải công thức chấm điểm rủi ro chính thức:

| Độ ưu tiên | Tình huống điển hình | Vì sao cần chú ý |
| --- | --- | --- |
| **Cấp thiết** | Khóa ký production, quyền push registry rộng, token có quyền cluster, backup PII có thể tải rộng | Có thể gây mất kiểm soát chuỗi cung ứng hoặc lộ dữ liệu quy mô lớn |
| **Cao** | DB credential dùng chung, log chứa PII có quá nhiều người xem, workload chạy đặc quyền | Ảnh hưởng dữ liệu hoặc cho phép lan sang tài nguyên khác |
| **Trung bình** | Metadata nội bộ để lộ topology, artifact staging thiếu inventory, thiếu owner | Giúp tấn công theo chuỗi hoặc gây khó phát hiện/ứng phó |
| **Theo dõi** | Tài liệu công khai đã xác minh, dữ liệu không nhạy cảm với phạm vi ảnh hưởng nhỏ | Vẫn cần bảo vệ toàn vẹn và theo dõi thay đổi |

Mức ưu tiên **phải thay đổi theo môi trường**. Một token chỉ đọc một namespace thử nghiệm khác rất nhiều token có quyền sửa tài nguyên cluster. Một log có request ID khác với log ghi cả token truy cập và số tài khoản. Khi chưa biết quyền hoặc người đọc, ghi rõ **“chưa xác minh — có thể thay đổi mức ưu tiên”**.

Sau khi đã xác định tài sản, nhóm có thể liên kết chúng với kiểm soát tiếp theo: hardening Dockerfile và build secrets cho nguồn build; vulnerability scan/SBOM/provenance cho artifact; phân quyền và ký/kiểm chứng cho registry; RBAC, admission, Pod security, Linux capabilities và seccomp cho runtime; phân quyền egress, bảo vệ dữ liệu và giám sát/anomaly detection cho đường truyền và hoạt động chạy. **Không chọn kiểm soát chỉ vì công cụ sẵn có**; cần xác định trước tài sản và thất bại bảo mật nào đang được giảm thiểu.

## 11. Sai lầm thường gặp và cách tự kiểm tra

| Sai lầm | Cách sửa khi thực hiện threat model |
| --- | --- |
| “Dữ liệu chỉ nằm trong database.” | Theo đường đi từ input, memory, queue, log đến backup và export. |
| “Đưa password vào Kubernetes Secret là đã mã hóa an toàn.” | Phân biệt base64 với mã hóa; xác minh RBAC, mã hóa khi lưu, quyền của Pod và backup. |
| “Image không chứa PII nên không cần bảo vệ.” | Bảo vệ tính toàn vẹn, nguồn gốc và quyền phát hành image. |
| “Tag có cùng tên luôn chỉ cùng nội dung.” | Ghi digest và quy trình xác minh artifact; tag có thể thay đổi. |
| “Namespace đủ để cách ly mọi tài sản.” | Xét quyền cluster, node, shared volume, mạng và các principal vượt namespace. |
| “Secret không xuất hiện trong Git thì không bị lộ.” | Rà soát CI log, build layer/cache, runtime env, telemetry và snapshot. |
| “Ai sở hữu tài sản là hiển nhiên.” | Ghi owner/custodian và yêu cầu xác nhận; thiếu owner là một khoảng trống quản trị. |
| “Có inventory là đã có threat model hoàn chỉnh.” | Inventory mới là đầu vào; cần tiếp tục phân tích tác nhân, đường tấn công, điều kiện khai thác và kiểm soát. |

**Câu hỏi tự kiểm tra:**

1. Vì sao một image public vẫn là tài sản bảo mật?  
   **Gợi ý:** tác động đến toàn vẹn, nguồn gốc và tính sẵn sàng khi deploy.
2. Secret name trong manifest có tương đương secret value không?  
   **Đáp án:** không; nhưng tên là metadata và quyền lấy giá trị vẫn phải được kiểm kê.
3. Khi ứng dụng đã che PII ở API response, còn đường rò rỉ nào cần kiểm tra?  
   **Gợi ý:** log, trace, cache, database, backup, export, ticket điều tra.
4. Vì sao cần ghi riêng ServiceAccount, token và RBAC?  
   **Đáp án:** danh tính, thông tin chứng thực và quyền được cấp là các yếu tố khác nhau; hậu quả phụ thuộc phạm vi quyền thực tế.
5. Điều gì còn thiếu nếu bảng inventory chỉ có tên tài sản và độ nhạy cảm?  
   **Đáp án:** tối thiểu owner, vị trí, luồng, chủ thể có quyền, tác động, ranh giới và bằng chứng.

## 12. Tiêu chí hoàn thành và bàn giao sang bước phân tích tiếp theo

Một lần xác định tài sản có thể coi là đủ tốt để **bắt đầu** phân tích đe dọa khi đáp ứng các điểm sau:

- Đã thống nhất phạm vi hệ thống và nêu rõ phụ thuộc ngoài phạm vi.
- Có danh mục image, pipeline, registry, identity, cấu hình, dữ liệu nghiệp vụ, runtime, telemetry và backup phù hợp kiến trúc thực tế.
- Mỗi tài sản quan trọng có owner, vị trí, phân loại, mục tiêu bảo mật và người/workload được phép truy cập.
- Các luồng chứa secret hoặc dữ liệu cá nhân đã được gắn nguồn, đích, trạng thái lưu trữ và ranh giới tin cậy.
- Những giả định chưa có bằng chứng được ghi rõ; không lưu giá trị secret thật vào tài liệu threat model.
- Đã xác định nhóm tài sản cần ưu tiên xác minh hoặc bảo vệ, dựa trên hậu quả và quyền thực tế.
- Danh mục có ngày rà soát và cách cập nhật khi kiến trúc, image, pipeline hoặc quyền thay đổi.

**Kết quả cần giữ lại:** sơ đồ luồng dữ liệu, asset register, danh sách owner và các khoảng trống cần xác minh. Những đầu ra này cho phép bước threat modeling tiếp theo đặt câu hỏi có căn cứ: **ai có thể tác động vào tài sản nào, qua ranh giới nào và hậu quả cụ thể là gì?**
