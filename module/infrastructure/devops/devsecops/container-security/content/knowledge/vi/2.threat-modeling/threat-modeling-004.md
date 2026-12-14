# Bề mặt tấn công của image, registry, runtime và host

Container giúp đóng gói và triển khai ứng dụng nhất quán, nhưng một workload không tồn tại độc lập: image được tạo từ mã nguồn và dependency, được chuyển qua registry, được điều phối bằng Kubernetes, cuối cùng chạy bằng container runtime trên host. Mỗi chặng có **giao diện**, **danh tính**, **quyền truy cập**, **dữ liệu** và **ranh giới tin cậy** riêng. Kẻ tấn công có thể bắt đầu ở một chặng và tận dụng cấu hình hoặc quyền ở chặng khác để đạt mục tiêu.

Trong chương **Mô hình đe dọa** của học phần **DEVSECOPS_CONTAINER_SECURITY**, bài này hướng dẫn nhận diện và phân tích bề mặt tấn công của bốn lớp: **image → registry → runtime → host**. Đây là nền tảng để quyết định vị trí áp dụng hardening image, vulnerability scanning, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Mục đích của threat modeling là chỉ ra *điểm nào có thể bị tác động, điều kiện nào khiến đường tấn công khả thi và hậu quả là gì*, sau đó tìm bằng chứng để kiểm tra các giả định.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tài sản**, **bề mặt tấn công**, **điểm xâm nhập**, **lỗ hổng**, **đường tấn công**, **ranh giới tin cậy** và **rủi ro**.
2. Nhận diện các điểm tiếp xúc với đối tượng không tin cậy ở image, registry, runtime và host; nêu rõ danh tính và đặc quyền tại mỗi điểm.
3. Mô tả đường tấn công liên lớp, ví dụ từ CI/registry đến cluster, hoặc từ ứng dụng trong Pod đến tài nguyên host.
4. Áp dụng STRIDE hoặc câu hỏi theo thuộc tính bí mật, toàn vẹn, sẵn sàng để tạo giả thuyết đe dọa có thể kiểm chứng.
5. Thu thập chứng cứ cấu hình theo cách an toàn và xây dựng **attack surface register** có owner, mức ưu tiên và kế hoạch kiểm soát.

## 1. Hiểu đúng về bề mặt tấn công

**Bề mặt tấn công (attack surface)** là tập hợp những giao diện, tài nguyên và cơ chế mà qua đó một chủ thể có thể tương tác với hệ thống để gây ảnh hưởng đến tính bí mật, toàn vẹn hoặc sẵn sàng của tài sản. Không phải mọi thành phần trong bề mặt tấn công đều đang có lỗ hổng.

Các khái niệm thường dễ nhầm:

| Khái niệm | Câu hỏi xác định | Ví dụ trong hệ thống container |
| --- | --- | --- |
| **Tài sản (asset)** | Cần bảo vệ điều gì? | Image sản xuất, registry token, dữ liệu đơn hàng, kubelet credential |
| **Bề mặt tấn công** | Đâu là nơi có thể tác động vào tài sản hoặc quyền liên quan? | API của registry, endpoint HTTP của Pod, socket runtime, hostPath mount |
| **Điểm xâm nhập (entry point)** | Đối tượng có thể bắt đầu tương tác từ đâu? | Public API, webhook CI, registry login, endpoint quản trị |
| **Ranh giới tin cậy** | Ở đâu có sự chuyển giao danh tính/quyền/quản trị? | CI → registry; registry → cluster; Pod → node; Pod → cloud API |
| **Lỗ hổng / sai cấu hình** | Điểm yếu nào giúp vượt qua giả định an toàn? | Token quá quyền; ứng dụng có lỗi RCE; Pod được chạy privileged |
| **Đường tấn công (attack path)** | Những bước có điều kiện nào nối điểm xâm nhập đến tài sản mục tiêu? | Chiếm CI credential → push image → workload triển khai image → truy cập secret |
| **Rủi ro** | Khả năng xảy ra và hậu quả trong bối cảnh thực tế là gì? | Mất toàn vẹn phát hành; lộ dữ liệu khách hàng; chiếm node |

**Ví dụ:** Cổng `443/TCP` của registry là một điểm tiếp xúc. Cổng mở không tự động là lỗ hổng; nguy cơ phụ thuộc cơ chế xác thực, phân quyền, giao thức, cách quản lý token, khả năng cập nhật artifact và quy trình triển khai. Tương tự, chạy process bằng `root` bên trong container **không đồng nghĩa đã chiếm được host**; tuy nhiên nó có thể tăng tác động khi kết hợp quyền kernel, mount hoặc lỗ hổng khác.

Một nhận định threat model tốt cần có **điều kiện** và **hệ quả**, chẳng hạn:

> Nếu tài khoản CI bị lộ có quyền push vào repository production, và cluster có thể tự động triển khai tag mà tài khoản này được phép thay đổi, thì kẻ tấn công có thể đưa artifact không được phê duyệt vào workload.

Nhận định trên **chưa khẳng định sự cố đã xảy ra**. Nó chỉ ra các điều kiện phải kiểm chứng: quyền token, cơ chế phát hành, quy tắc tag, digest và kiểm tra nguồn gốc tại thời điểm deploy.

### 1.1. Phân biệt bốn lớp và phạm vi của từng lớp

| Lớp | Chứa những gì? | Mối quan tâm cốt lõi |
| --- | --- | --- |
| **Image** | Manifest, layer, filesystem, binary, package, cấu hình mặc định, metadata build | **Nội dung và nguồn gốc:** chạy mã gì, có secret/điểm yếu nào được đóng gói? |
| **Registry** | Repository, tag/digest, API pull/push/delete, chính sách, token, metadata, replication | **Phân phối và quyền xuất bản:** ai có thể đưa, đổi, xóa, lấy artifact? |
| **Runtime** | Container process, namespace, capability, Pod spec, network, mount, identity và secrets đang dùng | **Quyền trong lúc chạy:** ứng dụng tương tác với cái gì, có thể đi đến đâu? |
| **Host** | Kernel, node OS, kubelet, container runtime daemon/CRI, socket, filesystem, device, host credential | **Ranh giới máy chủ:** nếu tác nhân chạm được host thì ảnh hưởng tới những workload nào? |

Các lớp liên quan nhưng không thay thế nhau: **image scan sạch không chứng minh cấu hình Pod an toàn**; **Pod chạy không đặc quyền không chứng minh registry được bảo vệ**; **registry có chữ ký hợp lệ cũng không tự động khắc phục lỗ hổng ứng dụng**.

## 2. Vẽ chuỗi cung ứng và các ranh giới tin cậy

Xem ví dụ giả định: nhóm phát triển đẩy code lên Git; CI build image `orders-api`, tạo SBOM và push registry; pipeline triển khai image tới Kubernetes; Pod phục vụ HTTP và gọi database. Cluster chạy trên các node Linux.

~~~mermaid
flowchart LR
    DEV["Developer / Git"] --> BUILD["CI / builder"]
    DEP["Base image / dependency"] --> BUILD
    BUILD -->|"push + metadata"| REG["Registry"]
    REG -->|"pull artifact"| K8S["Kubernetes / admission"]
    K8S -->|"create Pod"| RUN["Workload / container"]
    CLIENT["Client / API"] --> RUN
    RUN --> DB["Database / secrets / APIs"]
    RUN --> HOST["Node / runtime / kernel"]
    HOST --> CLOUD["Node IAM / cloud services"]
    MON["Monitoring / audit"] --- K8S
    MON --- RUN
    MON --- HOST
    classDef trust fill:#f4f6ff,stroke:#6676a8,stroke-dasharray: 6 4
    class BUILD,REG,K8S,RUN,HOST trust
~~~

Những đường có khả năng chuyển đổi **quyền tin cậy** cần đưa vào mô hình:

1. **Developer → CI:** từ quyền sửa mã sang quyền chạy tác vụ build và sử dụng credential phát hành.
2. **Dependency/base image → builder:** từ nội dung do bên ngoài hoặc nhóm khác kiểm soát sang artifact của tổ chức.
3. **CI → registry:** từ quyền của pipeline sang quyền tạo, sửa hoặc xóa artifact phân phối.
4. **Registry → cluster:** từ một artifact được lưu trữ sang **mã được thực thi** trên hạ tầng production.
5. **Ứng dụng/Internet → runtime:** từ dữ liệu hoặc request ít tin cậy sang tiến trình có quyền đọc dữ liệu và gọi dịch vụ.
6. **Container → host/API/cloud:** từ quyền workload sang tài nguyên có ảnh hưởng rộng hơn nếu lộ token, mount hoặc tồn tại lỗi cách ly.

Khi vẽ hệ thống thực, thêm các đường phụ như registry mirror, cache build, artifact signing service, GitOps controller, admission webhook, service mesh, log pipeline, backup và các node pool. **Đường không được vẽ vẫn có thể tồn tại**; cần đối chiếu với cấu hình, sơ đồ vận hành và chủ sở hữu.

## 3. Lớp image: nội dung được đóng gói và nguồn gốc của mã

Image được tạo bởi builder từ Dockerfile/Containerfile, build context, base image, package, mã nguồn, script và các thành phần tải từ bên ngoài. Image có thể chứa phần mềm dễ bị khai thác, mã độc được cài cắm, cấu hình không an toàn hoặc dữ liệu bí mật bị đóng gói ngoài ý muốn.

### 3.1. Các điểm tiếp xúc cần kiểm kê

| Điểm tiếp xúc | Điều kiện tạo ra nguy cơ | Hậu quả có thể xảy ra | Bằng chứng cần xem |
| --- | --- | --- | --- |
| **Base image** | Không rõ nhà phát hành, nguồn không tin cậy, tag bị thay đổi, base image thiếu bảo trì | Kéo vào thư viện/hành vi không mong muốn, khó truy xuất nguồn gốc | `FROM`, digest, nguồn image, cơ chế cập nhật |
| **Dependency** | Package từ kho không kiểm soát, typo-squatting, bản phát hành bị xâm phạm, lỗ hổng chưa được xử lý | Chạy mã phụ thuộc không tin cậy hoặc khai thác thư viện | Lockfile, SBOM, nguồn package, report scan |
| **Dockerfile/build scripts** | Download và thực thi nội dung từ mạng khi build; quyền build rộng | Thực thi mã trong runner hoặc tạo image chứa nội dung sai | `RUN`, `ADD`, URL tải, chính sách CI |
| **Build context và cache** | Đưa `.env`, khóa, file nội bộ vào context/layer hoặc cache chia sẻ | Rò rỉ credential/dữ liệu khi artifact hoặc cache bị truy cập | `.dockerignore`, Dockerfile, loại cache, quyền đọc |
| **Image layer và metadata** | Secret được COPY rồi xóa ở layer sau; token in trong lịch sử build/log | Secret còn lại trong layer/metadata hoặc log | Kiểm tra layer, history, build log đã xử lý an toàn |
| **Executable/config mặc định** | Process chạy root, công cụ debug không cần thiết, file có quyền ghi rộng | Tăng khả năng lạm dụng sau khi workload bị xâm nhập | `USER`, `ENTRYPOINT`, `CMD`, permission, package inventory |
| **Image provenance** | Không biết nguồn hoặc không thể đối chiếu build đã phê duyệt | Khó phát hiện artifact giả mạo hoặc build ngoài quy trình | Digest, chữ ký, attestation, identity build |

Tập tin `.dockerignore` có thể giảm dữ liệu đi vào build context; **nó không sửa được bí mật đã lưu trong Git** và không kiểm soát mọi đường rò rỉ thông qua script hay log. Tương tự, xóa file nhạy cảm ở một layer sau **không bảo đảm loại file khỏi các layer trước**.

Các chỉ dẫn như `RUN curl ... | sh`, tải artifact qua URL động hoặc cài package không cố định phiên bản mở thêm chuỗi phụ thuộc vào máy chủ và nội dung bên ngoài. Không phải mọi lệnh này là lỗ hổng, nhưng **đối tượng kiểm soát nội dung được thực thi** phải xuất hiện trong mô hình đe dọa.

### 3.2. Tag, digest, SBOM và scan giúp được gì?

- **Tag** là tên tham chiếu thuận tiện (ví dụ `v2.3.1` hoặc `stable`). Tùy registry và chính sách, tag có thể bị gán lại; không mặc định coi một tag là bất biến.
- **Digest** (ví dụ `sha256:...`) xác định nội dung artifact khi được kiểm tra theo đúng manifest. Pin digest giúp tránh việc tag bị đổi ngầm, nhưng **không chứng minh image sạch hoặc do bên được tin cậy tạo ra**.
- **SBOM** cho biết thành phần phần mềm được ghi nhận trong một bản build, hỗ trợ tìm phần mềm bị ảnh hưởng khi có cảnh báo mới. SBOM không bảo đảm phát hiện mọi mã độc, mọi dependency động hay mọi nguy cơ vận hành.
- **Vulnerability scan** tìm các điểm yếu đã được công cụ/cơ sở dữ liệu nhận diện. Kết quả phụ thuộc thời điểm scan, mức bao phủ, cấu hình, khả năng khai thác thực tế và cách triage. “Không có CVE được báo” không đồng nghĩa “không có đường tấn công”.
- **Chữ ký/provenance/attestation** có thể liên kết artifact với danh tính phát hành, thông tin build hoặc quy trình đã khai báo. Giá trị bảo mật phụ thuộc việc **kiểm chứng trên đường triển khai**, ràng buộc danh tính nhà phát hành và bảo vệ hệ thống/khóa ký.

Để giảm rủi ro ở lớp image, cân nhắc chọn nguồn base image có quy trình duy trì rõ ràng; cố định dependency theo chính sách; giữ build context nhỏ; dùng build secrets đúng cơ chế; tách build và runtime bằng multi-stage khi phù hợp; tránh đưa công cụ thừa vào runtime; chạy bằng danh tính không có đặc quyền nếu ứng dụng hỗ trợ; xuất SBOM và bằng chứng nguồn gốc; quét theo thay đổi và theo cảnh báo mới.

### 3.3. Ví dụ Dockerfile minh họa

Đoạn sau nhấn mạnh việc tách môi trường build khỏi runtime và chạy ứng dụng bằng UID không có đặc quyền. **Đây là ví dụ giả lập**, cần điều chỉnh đường dẫn ứng dụng, chứng chỉ CA, quyền ghi và **pin digest của base image đã xác minh** khi dùng trong hệ thống thật.

~~~dockerfile
# Minh họa: trong production hãy lựa chọn và pin base image bằng digest đáng tin cậy.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM scratch
COPY --from=build /out/orders-api /orders-api
USER 10001:10001
ENTRYPOINT ["/orders-api"]
~~~

**Điều cần kiểm chứng:** `scratch` phù hợp với binary tĩnh này hay không? Ứng dụng có cần CA certificate, timezone hoặc file tạm không? Build job có được dùng secret ở bước nào không? Quyền push của CI có giới hạn vào đúng repository? Binary cuối cùng có được đối chiếu với source, SBOM và digest đã được phê duyệt không?

Thêm `USER 10001` giúp giảm quyền mặc định trong container, nhưng quyền thực tế của workload còn phụ thuộc `securityContext`, mounts, capabilities, user namespace và quyền của node. Hardening image là một phần của mô hình nhiều lớp.

## 4. Lớp registry: quyền phân phối artifact có thể trở thành quyền thực thi mã

Container registry là dịch vụ lưu trữ/phân phối image và metadata. Bề mặt tấn công gồm API mạng, endpoint login, thông tin xác thực, quyền repository, thao tác tag/digest, giao diện quản trị, cơ chế replication, webhook, mirror và chính sách retention.

**Điểm khác biệt của registry:** một tài khoản chỉ có quyền ghi vào đúng repository mà cluster tin tưởng có thể tạo tác động lớn, dù tài khoản đó không có quyền quản trị Kubernetes. Nếu pipeline deploy tự động tin vào nội dung registry, **quyền push artifact có thể trở thành khả năng ảnh hưởng đến mã production**.

### 4.1. Phân rã quyền và các hành động có thể bị lạm dụng

| Thao tác / bề mặt | Câu hỏi quan trọng | Rủi ro khi thiếu kiểm soát |
| --- | --- | --- |
| **Authentication** | Ai đăng nhập? Token nằm ở đâu, sống bao lâu, có thể thu hồi không? | Lộ credential gây truy cập dưới danh tính hợp lệ |
| **Pull** | Image nào được pull công khai, nội bộ hoặc theo namespace/tenant? | Lộ image riêng tư, metadata, dependency |
| **Push** | Ai được ghi vào repo/tag sản xuất? Có phân tách CI và developer không? | Phát hành image trái phép, thay artifact dự kiến triển khai |
| **Tag management** | Tag được phép thay đổi sau phát hành không? Có pin digest ở deploy không? | Một tag trỏ sang nội dung khác mà người triển khai không nhận ra |
| **Delete/retention** | Ai có thể xóa image/digest hoặc thiết lập lifecycle? | Mất khả dụng khi cần pull, rollback hoặc điều tra |
| **Admin/API/webhook** | Tài khoản và endpoint quản trị có giới hạn mạng/quyền không? | Thay chính sách, cấp quyền, làm gián đoạn phân phối |
| **Replication/mirror/cache** | Artifact và token được sao chép sang đâu, thuộc quyền quản trị của ai? | Mở rộng vùng phơi lộ, dữ liệu cũ tồn tại ở nhiều nơi |
| **Metadata/signature** | SBOM, chữ ký, provenance lưu ở đâu và được xác minh thế nào? | Người triển khai không phân biệt artifact được duyệt với artifact lạ |

Một **robot account** chỉ phục vụ pull không cần quyền push/delete. Pipeline build không cần quyền admin registry nếu chỉ xuất bản vào một repository. Nên tách identity build, release, scanner, runtime pull và administrator; ghi rõ **phạm vi quyền, nơi lưu token, thời hạn và người được phép xoay vòng**.

### 4.2. Những đường tấn công tiêu biểu

**Đường A — Thao túng artifact phát hành.** Kẻ tấn công chiếm được credential có quyền push, xuất bản image không được duyệt hoặc thay tag mà pipeline triển khai sử dụng. Điều kiện cần kiểm tra: quyền ghi, quy tắc tag, việc chọn image bằng digest, kiểm chứng chữ ký/provenance và hành vi GitOps/CD.

**Đường B — Lộ thông tin qua pull/metadata.** Repository hoặc endpoint metadata có quyền đọc quá rộng; image riêng tư hoặc SBOM chứa cấu trúc package nội bộ bị truy cập ngoài phạm vi. Điều kiện: chế độ public/private, access policy và nội dung thực của artifact.

**Đường C — Phá hoại tính sẵn sàng.** Xóa image hoặc gây lỗi registry khiến Pod mới không pull được, nhất là khi node chưa cache image hoặc đang scale/rollout. Điều kiện: retention/delete policy, repository replication, cache, khả năng phục hồi và kế hoạch rollback.

**Đường D — Đánh tráo niềm tin.** Có chữ ký nhưng cluster không kiểm tra; hoặc chỉ kiểm tra chữ ký mà không ràng buộc đúng identity, repository và workflow phát hành. Khi đó sự tồn tại của file chữ ký không tự động ngăn image trái phép.

### 4.3. Bảo vệ registry theo nhiều tầng

1. **Kênh truyền an toàn:** sử dụng TLS hợp lệ cho client/registry và bảo vệ endpoint quản trị.
2. **Least privilege:** giới hạn pull/push/delete theo repository, môi trường, danh tính và nhu cầu thực tế; không dùng chung token quyền cao.
3. **Credential lifecycle:** ưu tiên thông tin xác thực ngắn hạn/federated identity khi được hỗ trợ; bảo vệ secret trong CI; có quy trình rotate/revoke và audit.
4. **Artifact integrity:** cân nhắc tag immutability, pin digest, ký và kiểm tra nguồn gốc tại bước quyết định triển khai.
5. **Availability:** có chính sách retention đủ cho rollback, sao lưu/replication thích hợp, kiểm tra phục hồi và giám sát lỗi pull.
6. **Monitoring:** theo dõi đăng nhập bất thường, push vào repo production ngoài quy trình, thay tag, xóa artifact, biến động quyền, lỗi xác thực và đợt pull bất thường.

Không nên gộp **registry authentication** với **Kubernetes admission**. Registry kiểm soát người có thể thao tác trên artifact; admission hoặc chính sách triển khai quyết định artifact nào được phép chạy trên cluster. Cần kiểm soát ở cả hai đầu của ranh giới này.

## 5. Lớp runtime: tiến trình container tương tác với hệ thống lúc chạy

Runtime là nơi image trở thành tiến trình được cấp CPU, memory, network, filesystem và danh tính. Trong Kubernetes, Pod spec, ServiceAccount, admission, CNI, volume và các thiết lập Linux quyết định khả năng tương tác thực tế. Bề mặt tấn công lúc này có thể mở rộng từ ứng dụng HTTP sang dữ liệu nhạy cảm và hệ thống điều khiển cluster.

### 5.1. Các điểm tiếp xúc theo nhóm

| Nhóm runtime | Điểm có thể bị tác động | Điều kiện đáng điều tra |
| --- | --- | --- |
| **Ứng dụng/API** | HTTP, gRPC, queue consumer, file parser, webhook | Input không tin cậy, lỗi ứng dụng, chức năng quản trị bị lộ |
| **Process và identity** | UID/GID, capabilities, `allowPrivilegeEscalation`, setuid binary | Process chạy với đặc quyền vượt nhu cầu |
| **Kernel interface** | System call, namespace, procfs/sysfs, device | Không giới hạn syscall, cấp capability hoặc device không cần thiết |
| **Filesystem/mount** | Writable root filesystem, `emptyDir`, PVC, `hostPath`, runtime socket | Có thể ghi đè file, đọc dữ liệu khác hoặc chạm tài nguyên host |
| **Network** | Ingress, egress, DNS, API nội bộ, metadata service | Workload giao tiếp với đích ngoài phạm vi nghiệp vụ |
| **Workload identity** | ServiceAccount token, cloud workload identity, credentials mount/env | Token tồn tại và quyền được cấp rộng hơn nhu cầu |
| **Control plane/API** | Kubernetes API, CRD/controller, admission, exec/debug permissions | Danh tính có thể sửa tài nguyên, tạo Pod hoặc đọc secret |
| **Availability** | CPU/memory, tiến trình sinh con, I/O, storage quota | Một Pod làm cạn tài nguyên chung hoặc gây gián đoạn dịch vụ |
| **Observability** | stdout/stderr, trace, audit event, debug/session dump | Dữ liệu nhạy cảm bị ghi vào kênh có nhiều người được đọc |

Các quyền trong Pod và trong ứng dụng là **hai lớp khác nhau**. Pod có `runAsNonRoot: true` vẫn có thể làm lộ dữ liệu nếu endpoint có lỗi phân quyền; ứng dụng không có lỗi HTTP đã biết vẫn gặp rủi ro khi Pod được cấp host mount hoặc ServiceAccount quá quyền.

### 5.2. Namespace, capabilities, seccomp và LSM

Linux container dựa trên nhiều cơ chế:

- **Namespaces** tách các góc nhìn tài nguyên như PID, mount, network, IPC và user (nếu được cấu hình). Chúng không tự bảo đảm chặn mọi đường truy cập.
- **Cgroups** giới hạn/quản lý tài nguyên, hỗ trợ giảm tác động tiêu thụ CPU/memory; chúng không thay thế kiểm soát quyền truy cập dữ liệu.
- **Linux capabilities** tách một số khả năng vốn gắn với root. Cấp quá nhiều capability mở rộng tác động của tiến trình bị chiếm.
- **Seccomp** giới hạn system call theo profile, giảm giao diện kernel có thể sử dụng. `RuntimeDefault` là điểm khởi đầu thực tế khi runtime và ứng dụng hỗ trợ; chính sách quá chặt có thể gây lỗi tính năng.
- **SELinux/AppArmor** áp đặt kiểm soát truy cập bắt buộc theo cơ chế của host; tác dụng phụ thuộc cấu hình, profile, runtime và bản phân phối.
- **User namespaces/rootless** có thể ánh xạ danh tính trong container sang danh tính ít quyền hơn ở host. Không mặc định giả định tính năng đã bật trên mọi node và mọi runtime.

Điều quan trọng khi threat model là xác định **cơ chế nào thực sự được kích hoạt**, bởi **ai quản trị**, kiểm soát **phạm vi gì**, và có những ngoại lệ nào.

### 5.3. Các trường Pod spec liên quan trực tiếp tới bề mặt tấn công

| Trường / tính năng | Phần bề mặt thay đổi | Điểm cần phân tích |
| --- | --- | --- |
| `securityContext.privileged` | Mức quyền container với host/kernel | Chỉ cho phép khi có lý do rõ ràng và node/namespace phù hợp |
| `allowPrivilegeEscalation` | Khả năng tiến trình lấy thêm đặc quyền | `false` giúp áp dụng cơ chế ngăn tăng quyền của kernel trong điều kiện hỗ trợ |
| `capabilities.add/drop` | Những thao tác kernel được phép | Mặc định cân nhắc `drop: ["ALL"]`, chỉ thêm quyền thực sự cần |
| `seccompProfile.type` | Hệ thống syscall có thể sử dụng | Dùng profile phù hợp, kiểm tra tương thích; `Unconfined` tăng bề mặt |
| `runAsNonRoot`, `runAsUser` | Danh tính tiến trình | Giảm nguy cơ khi process bị chiếm; không đủ để thay kiểm soát khác |
| `readOnlyRootFilesystem` | Khả năng ghi root filesystem | Hạn chế sửa file trong image; cần volume cho thư mục buộc phải ghi |
| `hostNetwork`, `hostPID`, `hostIPC` | Chia sẻ namespace với host | Mở thêm khả năng quan sát/tương tác, cần lý do cụ thể |
| `hostPath`, device mounts | Tài nguyên node được gắn vào Pod | Nguy cơ truy cập file, socket hoặc thiết bị ngoài phạm vi workload |
| `automountServiceAccountToken` | Việc đưa API token vào Pod | Nếu app không dùng Kubernetes API, cân nhắc tắt auto-mount |
| `resources.requests/limits` | Chia sẻ CPU/memory | Hạn chế tác động gây cạn tài nguyên; phải phù hợp hành vi ứng dụng |

**Lưu ý:** Kubernetes Pod Security Standards có các mức *Privileged*, *Baseline* và *Restricted* với yêu cầu khác nhau. Admission theo các mức này giúp giảm sai cấu hình; chúng **không thay thế** RBAC, NetworkPolicy, quản lý secret, giám sát runtime và hardening node.

### 5.4. Manifest minh họa cách giảm bề mặt runtime

Manifest sau nhằm giải thích các trường cấu hình; image và hostname là ví dụ, **không phải workload sẵn sàng chạy production**. Kiểm tra khả năng chạy khi filesystem ở chế độ chỉ đọc, quyền UID và nhu cầu truy cập Kubernetes API trước khi áp dụng.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-example
  namespace: demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.test/platform/orders-api:example
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

Đánh giá mẫu cấu hình này từ góc nhìn threat model:

- **Giảm bề mặt:** process không chạy root, không được tự tăng đặc quyền, drop capabilities, áp dụng profile syscall mặc định của runtime và không tự mount ServiceAccount token.
- **Chưa được bảo đảm:** image có nguồn gốc đáng tin không; ứng dụng có lỗi xử lý request không; chính sách ingress/egress thế nào; node, CNI và control plane đã được bảo vệ chưa.
- **Phụ thuộc thực tế:** token có thể cần nếu ứng dụng được thiết kế gọi Kubernetes API; app có thể cần `emptyDir` cho `/tmp`; mức CPU/memory cần đo theo tải thực; bản production nên được triển khai theo digest và chính sách xác minh artifact.

### 5.5. Network, secrets và quyền Kubernetes API

**NetworkPolicy** có thể giới hạn giao tiếp giữa Pod và các đích theo khả năng CNI/plugin thực thi. Kubernetes không bảo đảm mọi cluster mặc định chặn ingress/egress. Một NetworkPolicy tạo ra nhưng không được plugin mạng hỗ trợ đúng cách sẽ không đem lại hiệu quả mong đợi. Khi đánh giá phải ghi **hướng lưu lượng**, **nguồn/đích**, DNS, dịch vụ bên ngoài và hành vi plugin mạng thực tế.

**Secrets** có thể được đưa vào Pod qua environment hoặc volume; cả hai đều đưa giá trị vào môi trường thực thi. Token có thể lộ qua application bug, debug, quyền đọc filesystem, env dump hoặc log. Tham chiếu tới `Secret` trong manifest không tự nói lên mức độ bảo vệ của giá trị bí mật. Cần kiểm tra RBAC, cách cấp secret, mã hóa khi lưu phù hợp, quyền node, chính sách rotate/revoke và các bản sao lưu.

**ServiceAccount** biểu thị danh tính workload; token và quyền RBAC quyết định workload có thể gọi Kubernetes API như thế nào. Quyền như tạo Pod, đọc Secret hoặc sửa Deployment có thể dẫn đến hậu quả lớn hơn tên quyền gợi ý tùy cấu hình và chính sách cluster. Phân tích đầy đủ cả quyền cấp trực tiếp, role binding và quan hệ với cloud IAM khi áp dụng.

### 5.6. Quan sát runtime và ứng phó

Những tín hiệu hữu ích gồm tiến trình bất thường được sinh bên trong container, thay đổi file trái quy trình, kết nối mạng tới đích ngoài dự kiến, truy cập hệ thống API không cần thiết, số lần auth thất bại, Pod chuyển sang privileged hoặc xuất hiện mount bất thường. Theo dõi ở tầng Kubernetes audit, runtime, network và ứng dụng để có ngữ cảnh.

Một cảnh báo “có shell trong Pod” chỉ có giá trị khi đối chiếu workload: một ứng dụng production tối giản thường không cần shell, trong khi Pod debug được cấp phép có thể có. Cần định nghĩa baseline, owner và quy trình phê duyệt ngoại lệ; bảo vệ log/telemetry khỏi bị sửa và tránh ghi secret hay dữ liệu cá nhân quá mức.

## 6. Lớp host: ranh giới bảo mật chung của nhiều container

Container dùng chung kernel của host Linux (trừ những mô hình sandbox/virtualization có lớp cách ly bổ sung). Vì vậy **kernel và dịch vụ quản lý node** là tài sản chung có phạm vi ảnh hưởng lớn. Một sai cấu hình mount hoặc điểm yếu ở runtime/node có thể làm thay đổi giới hạn mà người triển khai tưởng container đang có.

### 6.1. Bề mặt host đáng chú ý

| Thành phần host | Cách có thể bị chạm tới | Hậu quả nếu bị kiểm soát |
| --- | --- | --- |
| **Linux kernel** | Syscall từ container, module/driver, network stack | Phá vỡ cách ly, tác động nhiều tiến trình/workload |
| **Container runtime / CRI** | Socket/endpoint daemon, runtime shim, config | Tạo/điều khiển container, truy cập image, mount hoặc quyền host tùy endpoint |
| **Kubelet / node API** | Giao diện quản lý node, credential, cấu hình truy cập | Truy cập thông tin/điều khiển workload trên node tùy quyền |
| **Host filesystem** | `hostPath`, shared mount, log, config, file credential | Đọc/sửa file host, làm mất dấu vết hoặc tiếp cận bí mật |
| **Node identity / cloud IAM** | Metadata service, token trên node, provider integration | Sử dụng quyền cloud của node nếu có đường truy cập và quyền cho phép |
| **Node network** | `hostNetwork`, service port, CNI, DNS, egress | Quan sát/giao tiếp ngoài ranh giới ứng dụng dự kiến |
| **Thiết bị và kernel facilities** | `/dev`, procfs/sysfs, capability, privileged mode | Tác động tài nguyên hoặc ranh giới của host |
| **Hệ thống quản trị node** | SSH, patch agent, remote command, backup, monitoring agent | Chiếm đường quản trị, gián đoạn hoặc mất toàn vẹn node |

Một Pod có `hostPath` mount đến thư mục nhạy cảm có thể đọc hoặc sửa dữ liệu host **trong phạm vi quyền filesystem/mount được cấp**. Pod được mount socket runtime có thể có quyền thao tác rộng trên node tùy loại socket, policy và daemon. Đây là lý do cần nhận diện **đường từ workload lên node**, không chỉ kiểm tra container có đang chạy root hay không.

### 6.2. Phân biệt các mức chiếm quyền

Không nên dùng từ “container escape” cho mọi sự cố trong Pod:

1. **Compromise ứng dụng:** tác nhân điều khiển request hoặc logic của service, có thể đọc dữ liệu service được cấp.
2. **Compromise tiến trình/container:** tác nhân chạy lệnh dưới quyền của process bên trong container; phạm vi vẫn phụ thuộc namespace, capability, filesystem và token.
3. **Lạm dụng quyền được cấp:** tác nhân dùng ServiceAccount quá quyền, hostPath hoặc runtime socket mà Pod đã được cấu hình cho phép. Không nhất thiết cần khai thác lỗi thoát container.
4. **Phá vỡ cách ly/compromise node:** tác nhân vượt giới hạn thiết kế bằng lỗi kernel/runtime hoặc quyền host, từ đó có thể ảnh hưởng workload khác.
5. **Di chuyển sang cluster/cloud:** tác nhân tiếp tục sử dụng credential hoặc quyền được tìm thấy; bước này phụ thuộc RBAC, cloud IAM, network và chính sách cụ thể.

**Root trong container không mặc định là root trên host**. Tuy nhiên root trong container kết hợp chế độ privileged, quyền Linux mạnh, host namespaces, mount thiết bị/socket hoặc lỗ hổng kernel có thể làm phạm vi thiệt hại tăng đáng kể. Trong hệ thống nhiều tenant, cần đặc biệt chú ý việc workload khác nhau chia sẻ node.

### 6.3. Hạn chế bề mặt host

- Duy trì bản vá cho kernel, OS, kubelet, runtime và plugin mạng; giám sát trạng thái các node chưa được cập nhật theo quy trình kiểm soát thay đổi.
- Giới hạn người, hệ thống và workload có thể truy cập kubelet API, runtime socket, SSH và node management plane.
- Tránh cấp `privileged`, `hostPID`, `hostNetwork`, hostPath hoặc quyền thiết bị không cần thiết; quản lý ngoại lệ có owner và thời hạn.
- Bảo vệ credentials của node và cloud identity; phân tách quyền node/role theo nhu cầu, cân nhắc hạn chế đường truy cập metadata.
- Phân vùng node pool phù hợp mức tin cậy và loại workload; có thể cân nhắc sandbox runtime như gVisor/Kata Containers khi yêu cầu cách ly và mức tương thích cho phép.
- Đặt giám sát bất thường tại node/runtime và tập trung audit ra nơi có quyền bảo vệ riêng; chuẩn bị quy trình **cordon, cách ly, thu thập bằng chứng và thay mới node** khi cần.

Giải pháp sandbox tăng cường cách ly trong những kiến trúc nhất định nhưng **không loại bỏ nhu cầu** vá lỗ hổng ứng dụng, bảo vệ registry, RBAC hay quản lý secrets.

## 7. Xây dựng đường tấn công xuyên bốn lớp

Bề mặt riêng lẻ giúp nhận diện vị trí kiểm soát. **Đường tấn công** giúp hiểu vì sao một điểm yếu nhỏ có thể trở thành sự cố lớn khi các quyền nối tiếp nhau.

~~~mermaid
flowchart TD
    A["Lộ credential CI"] --> B{"Có quyền push production?"}
    B -->|Không| S1["Giới hạn tại CI / registry"]
    B -->|Có| C["Push image không được duyệt"]
    C --> D{"Cluster có kiểm chứng artifact?"}
    D -->|Có và từ chối| S2["Chặn tại deploy / admission"]
    D -->|Không hoặc bỏ qua| E["Image được chạy trong Pod"]
    E --> F{"Workload có quyền/secret nhạy cảm?"}
    F -->|Không| S3["Giới hạn phạm vi tác động"]
    F -->|Có| G["Có thể gây ảnh hưởng dữ liệu hoặc quyền"]
~~~

Sơ đồ là **giả thuyết có điều kiện**: muốn kết luận đường này khả thi phải xác minh từng nhánh. Không thể tự động suy ra “có quyền push” nghĩa là “chạy được image” vì có thể tồn tại bước phê duyệt, pin digest, signature verification hoặc policy khác.

### 7.1. Bốn chuỗi sự kiện để thực hành threat modeling

**Kịch bản 1 — Xâm phạm chuỗi cung ứng image**

- **Điểm khởi đầu:** dependency hoặc build script được điều khiển bởi nguồn ít tin cậy.
- **Điều kiện:** builder lấy nội dung không được kiểm chứng; pipeline vẫn xuất artifact và phát hành.
- **Tài sản bị đe dọa:** artifact production, credential build, dữ liệu mà workload được phép tiếp cận.
- **Cách xác minh:** source và lockfile, thay đổi dependency, quyền runner, build provenance, kết quả scan và kiểm tra artifact lúc deploy.
- **Lớp giảm thiểu:** nguồn dependency tin cậy, chính sách review, build isolation, quyền CI tối thiểu, SBOM, scanning và xác minh provenance.

**Kịch bản 2 — Thay image qua registry**

- **Điểm khởi đầu:** registry token hoặc tài khoản quản lý repository bị lạm dụng.
- **Điều kiện:** được phép push/đổi tag; pipeline deploy sử dụng nội dung được thay đổi mà thiếu chặn phù hợp.
- **Tài sản bị đe dọa:** tính toàn vẹn bản phát hành và những secrets/quyền của Pod được chạy.
- **Cách xác minh:** audit event registry, quyền token, chính sách bất biến tag, digest trong manifest, quy tắc ký/xác minh tại admission.
- **Lớp giảm thiểu:** tách quyền và danh tính, rotate token, pin digest, kiểm chứng artifact, cảnh báo push trái quy trình.

**Kịch bản 3 — Từ API lỗi đến quyền của Pod**

- **Điểm khởi đầu:** request đầu vào khai thác một lỗi logic/ứng dụng hoặc tính năng quản trị bị phơi lộ.
- **Điều kiện:** tiến trình bị chiếm có thể đọc credential, ghi dữ liệu, gọi mạng hoặc dùng ServiceAccount rộng quyền.
- **Tài sản bị đe dọa:** dữ liệu kinh doanh, API nội bộ, Kubernetes API, secrets.
- **Cách xác minh:** endpoint và quyền ứng dụng; Pod spec; RBAC; secrets mounts; kết nối egress; log và dấu vết runtime.
- **Lớp giảm thiểu:** sửa lỗi ứng dụng, danh tính ít quyền, giới hạn secrets, NetworkPolicy, seccomp/capabilities, detection.

**Kịch bản 4 — Từ workload sang host**

- **Điểm khởi đầu:** tác nhân kiểm soát tiến trình của một container.
- **Điều kiện:** Pod được cấp hostPath/socket, privileged, host namespace, quyền kernel mạnh hoặc có lỗ hổng cách ly tương ứng.
- **Tài sản bị đe dọa:** file/identity của node và có thể cả các workload trên cùng node.
- **Cách xác minh:** Pod spec đã deploy, quyền admission, cấu hình node/runtime, bản vá, Linux security profile, mapping workload-to-node.
- **Lớp giảm thiểu:** Pod Security Standards phù hợp, hardening node, cô lập node pool, hạn chế socket/mount, giám sát host và quy trình thay mới node.

Mỗi kịch bản đều phải kết thúc bằng câu hỏi **“điều kiện nào đã được xác minh, điều kiện nào còn giả định?”**. Phân biệt rõ giả thuyết, bằng chứng và phát hiện thực tế để tránh báo cáo sai.

### 7.2. Khác biệt giữa đường tấn công và danh sách lỗi

Ví dụ, các nhận xét “image chứa package có CVE”, “ServiceAccount có quyền tạo Pod”, “host đang cũ phiên bản” là **ba quan sát** riêng rẽ. Để chúng trở thành một đường tấn công, cần xác minh tác nhân có cách gọi được phần code dễ bị khai thác, tiến trình có thể lấy ServiceAccount token, quyền tạo Pod dẫn tới tài nguyên mong muốn, và có cách tiếp cận node hoặc các workload khác. Thiếu một điều kiện then chốt, chuỗi phải được sửa hoặc bỏ.

Tư duy này giúp tránh hai sai lệch:

1. **Phóng đại rủi ro:** ghép các phát hiện không liên quan như thể chúng tự động nối với nhau.
2. **Bỏ sót rủi ro:** chỉ xử lý một CVE mà không nhận ra credential CI, image phát hành và quyền Pod đang tạo thành chuỗi ảnh hưởng lớn.

## 8. Phân tích STRIDE theo lớp

STRIDE là một cách đặt câu hỏi có hệ thống, không phải công thức tự động chứng minh lỗ hổng. Có thể áp dụng cho từng thành phần và đường dữ liệu:

| Nhóm STRIDE | Image | Registry | Runtime | Host |
| --- | --- | --- | --- | --- |
| **S — Spoofing (giả mạo)** | Giả mạo nguồn package/build | Dùng credential hoặc identity xuất bản giả | Lạm dụng workload identity | Dùng danh tính quản trị node trái phép |
| **T — Tampering (sửa đổi)** | Sửa code/layer/manifest | Đổi tag, thay image, metadata | Sửa cấu hình hoặc file được mount | Sửa file/kubelet config/node agent |
| **R — Repudiation (chối bỏ)** | Thiếu log build/approval | Không có audit về push/delete | Không truy được người exec/đổi Pod | Thiếu audit quản trị host |
| **I — Information disclosure (lộ dữ liệu)** | Secret trong layer hoặc SBOM nhạy cảm | Image riêng tư bị pull trái phép | Lộ secret, PII qua log/network | Đọc file, token hoặc dữ liệu trên node |
| **D — Denial of service (từ chối dịch vụ)** | Artifact lỗi khiến startup fail | Xóa image/registry ngừng phục vụ | Gây cạn resource Pod hoặc endpoint | Cạn tài nguyên, lỗi kernel/kubelet |
| **E — Elevation of privilege (tăng quyền)** | Binary/setuid/cấu hình đặc quyền | Token push được dùng quá phạm vi | RBAC, capability, privileged, hostPath | Lỗi kernel/runtime, chiếm credential node |

STRIDE chỉ phát huy tác dụng khi gắn vào **đối tượng cụ thể** và **ranh giới cụ thể**. Ví dụ “Tampering ở registry” cần nói rõ repository nào, ai được push, cái gì thay đổi, bằng chứng có thể lấy từ đâu, cluster có chấp nhận artifact bị thay không.

## 9. Ưu tiên theo tính tiếp cận, đặc quyền và phạm vi ảnh hưởng

Không nên xếp hạng chỉ bằng số lượng CVE hoặc mức nghiêm trọng của scanner. Hãy cân nhắc đồng thời:

1. **Reachability — có thể tiếp cận:** điểm vào có mở với Internet, nội bộ, tenant khác hay chỉ với pipeline đã xác thực?
2. **Precondition — điều kiện khai thác:** cần đăng nhập, cần quyền sửa repo, hay chỉ cần gửi request? Điều kiện có hiện hữu không?
3. **Privilege — quyền đạt được:** từ chỉ đọc một image sang quyền push production, từ quyền ứng dụng sang quyền quản trị node.
4. **Blast radius — phạm vi ảnh hưởng:** một Pod, một namespace, nhiều workload trên node, toàn cluster hay tài khoản cloud.
5. **Impact — hậu quả:** mất bí mật, toàn vẹn, sẵn sàng, mất bằng chứng hoặc không thể phục hồi.
6. **Detectability/recovery — phát hiện và khôi phục:** có audit và rollback không, có rotate được credential không, có image sạch để tái triển khai không?

Mẫu xếp hạng định tính:

| Ưu tiên | Tình huống ví dụ | Lý do |
| --- | --- | --- |
| **Cấp thiết** | Credential push production bị lộ và deploy tự động không kiểm chứng artifact; Pod được mount runtime socket có thể bị truy cập từ API công khai | Dễ nối bề mặt thành đường tấn công tới tài sản giá trị cao |
| **Cao** | ServiceAccount có quyền rộng không cần thiết; container privileged không có kiểm soát ngoại lệ; host lâu không vá lỗ hổng ảnh hưởng runtime | Quyền hoặc phạm vi tác động lớn nếu xảy ra sự cố |
| **Trung bình** | Dùng tag mutable nhưng có bước phê duyệt thủ công và giám sát tốt; artifact nội bộ chưa gắn owner | Cần cải thiện kiểm soát, khả năng khai thác phụ thuộc điều kiện |
| **Theo dõi** | Component chỉ đọc/không nhạy cảm, mạng hạn chế, artifact đã xác minh và có đầy đủ audit | Vẫn cần đánh giá lại khi môi trường thay đổi |

Đây là **ví dụ minh họa**, không phải kết quả thẩm định của hệ thống thật. Đặc biệt, một phát hiện scanner ở package không được ứng dụng sử dụng theo đường dễ tiếp cận có thể có mức ưu tiên khác với lỗ hổng đang được khai thác trên endpoint public. Không tự suy luận “không có báo cáo CVE” là mức rủi ro thấp.

## 10. Quy trình lập attack surface register

Một bảng kiểm kê hữu ích phải phân biệt **vị trí bề mặt**, **đường vào**, **đặc quyền**, **ranh giới**, **tài sản**, **giả định** và **bằng chứng**.

### Bước 1 — Chọn một workload và phác thảo vòng đời

Chốt ứng dụng, môi trường, image repository, nguồn build, pipeline, registry, namespace, node pool và các hệ thống dữ liệu ngoài cluster. Ghi chủ sở hữu cho từng vùng. Đừng mặc định CI và Kubernetes do một nhóm quản trị.

### Bước 2 — Tìm entry point và danh tính

Liệt kê endpoint HTTP, webhook, API registry, kênh package, workflow có quyền push, Kubernetes API, operator/controller, debug/exec, kubelet/host management. Cùng một điểm vào phải ghi **ai có thể tới**, **cần xác thực không** và **đã được phân quyền thế nào**.

### Bước 3 — Vẽ ranh giới và nguồn dữ liệu không tin cậy

Vẽ source/build → registry → cluster → runtime → host, bổ sung network/secret/datastore/logging. Đánh dấu nơi dữ liệu ngoài hoặc artifact mới được **tin để thực thi** hay **cấp quyền**.

### Bước 4 — Gắn quyền thực tế và tài sản mục tiêu

Ở mỗi điểm, ghi danh tính, quyền pull/push/delete, RBAC, capability, mount, network, secret và host access; đồng thời nêu tài sản có thể bị đọc/sửa/xóa. Không ghi giá trị secret thật trong bảng.

### Bước 5 — Tạo giả thuyết đe dọa

Viết theo mẫu: **“Nếu [đối tượng] có thể [tác động vào điểm vào] và [điều kiện], thì [hành động vượt ranh giới] sẽ ảnh hưởng [tài sản/hậu quả].”** Tách điều đã xác minh và điều chỉ là giả định.

### Bước 6 — Kiểm tra kiểm soát và điểm thiếu bằng chứng

Đối chiếu policy của CI/registry, digest/chữ ký và admission; Pod security, RBAC/NetworkPolicy, secret handling, bản vá node, audit và giám sát. Chỉ ghi “đã kiểm soát” khi xác minh cách kiểm soát **được bật và được thực thi** trong môi trường liên quan.

### Bước 7 — Chọn ưu tiên và người xử lý

Ưu tiên đường tấn công có điểm tiếp cận dễ, quyền lớn, ảnh hưởng nhiều tài sản và thiếu khả năng khôi phục. Mỗi hành động cần owner, bằng chứng chấp nhận, thời hạn và cách thử nghiệm không gây ảnh hưởng production.

### Bước 8 — Rà soát khi có thay đổi

Lặp lại khi đổi base image, registry policy, CI workflow, Kubernetes version, node pool, ServiceAccount, CNI, volume, bên cung cấp hoặc đường ghi log. Bề mặt tấn công **biến đổi cùng kiến trúc** và không thể đóng sổ một lần.

### 10.1. Mẫu attack surface register

| Trường | Cách ghi |
| --- | --- |
| `ID`, `owner`, `môi trường` | Ai xác nhận và chịu trách nhiệm kiểm soát |
| `lớp`, `đối tượng`, `entry point` | Image/registry/runtime/host; endpoint hoặc tài nguyên cụ thể |
| `principal/quyền` | Ai chạm được, cần quyền gì, quyền hiện tại là gì |
| `trust boundary` | Từ vùng nào sang vùng nào, điều gì được tin cậy sau bước chuyển |
| `tài sản/hậu quả` | Dữ liệu, artifact, credential, khả dụng, khả năng sửa đổi |
| `điều kiện` | Các tiền đề để đường tấn công hoạt động |
| `kiểm soát/bằng chứng` | Cấu hình đã xác minh, audit, policy, report |
| `khoảng trống/ưu tiên` | Điều chưa biết, mức cần xử lý và lý do |
| `hành động/trạng thái` | Cách khắc phục/kiểm tra, người thực hiện, ngày rà soát |

## 11. Tình huống thực hành: orders-api

**Bối cảnh giả định:** `orders-api` là ứng dụng nhận đơn hàng từ Internet, chạy trong namespace `demo` trên Kubernetes. Git repository gọi CI build image và đẩy vào `registry.example.test`. Deployment dùng tag `release`; Pod gọi PostgreSQL và hệ thống thanh toán, gửi log về nền tảng tập trung. Nhóm chưa biết tag có được khóa, quyền push của CI có quá rộng, Pod có mount ServiceAccount token hay không, workload chạy trên node pool nào.

### 11.1. Lập danh mục sơ bộ

| ID | Lớp | Điểm tiếp xúc / tài sản | Giả thuyết đe dọa | Bằng chứng cần lấy |
| --- | --- | --- | --- | --- |
| AS-01 | Image | `FROM`, dependency, build context | Dependency không tin cậy hoặc secret bị đưa vào image | Dockerfile, lockfile, SBOM, cấu hình build |
| AS-02 | Registry | CI push token, tag `release` | Tài khoản có quyền ghi có thể thay artifact được chạy | Quyền repo, tag immutability, audit push, digest |
| AS-03 | Runtime | Public endpoint, container process | Input dẫn đến kiểm soát tiến trình, sau đó dùng quyền của Pod | Cấu hình app, Pod security context, log |
| AS-04 | Runtime | ServiceAccount, Secret, egress | Process dùng credential hoặc kết nối ngoài nhu cầu | RBAC, secret refs, egress policy |
| AS-05 | Host | hostPath, CRI socket, kubelet, node identity | Từ Pod mở rộng quyền tới host hoặc cloud | Pod spec, node hardening, quyền quản trị |
| AS-06 | Runtime/host | CPU, memory, registry và node capacity | Sự cố hoặc tác động có chủ ý gây mất khả dụng | Quota, requests/limits, sự kiện pull, SLO |

**Điểm cần tránh:** không kết luận AS-02 hoặc AS-05 “dễ bị khai thác” khi chưa có bằng chứng. Chúng là **giả thuyết để xác minh**. Quyền push bị giới hạn, triển khai pin digest, không có hostPath và admission phù hợp có thể làm các chuỗi tấn công giả định không còn khả thi.

### 11.2. Kiểm tra cấu hình bằng lệnh đọc, không in secrets

Trong môi trường đã được cho phép truy cập, có thể dùng những lệnh sau để thu thập **metadata**. Các lệnh không cần truy xuất giá trị Kubernetes Secret.

~~~bash
# Tên Deployment, image reference và ServiceAccount khai báo.
kubectl -n demo get deployments \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[*].image,SA:.spec.template.spec.serviceAccountName'

# Tên Pod, node và trạng thái chia sẻ network/PID namespace với host.
kubectl -n demo get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,HOST_NETWORK:.spec.hostNetwork,HOST_PID:.spec.hostPID'

# Chính sách mạng khai báo trong namespace (chưa chứng minh CNI thực thi).
kubectl -n demo get networkpolicies

# Xem các nhãn namespace, gồm nhãn Pod Security Admission nếu có.
kubectl get namespaces --show-labels

# Xác minh quyền của CHÍNH danh tính kubectl hiện tại trong namespace.
kubectl auth can-i create pods -n demo
~~~

**Giới hạn của chứng cứ:**

- Image reference thể hiện cấu hình khai báo, không tự chứng minh image đã được ký, được quét hay đúng digest đang chạy.
- Trường host namespace hiển thị có thể rỗng/`<none>` khi giá trị mặc định được dùng; cần giải thích theo API và manifest thực tế.
- `kubectl auth can-i` kiểm tra quyền của danh tính hiện đang gọi CLI, **không phải** quyền của ServiceAccount bên trong workload.
- Sự tồn tại của NetworkPolicy hoặc nhãn Pod Security Admission không tự bảo đảm chính sách đủ chặt và đang được thực thi; cần kiểm tra plugin, mode (`enforce`, `audit`, `warn`) và ngoại lệ.
- Dù chỉ xem metadata, kết quả có thể chứa thông tin cấu trúc hệ thống nội bộ. Lưu và chia sẻ theo quyền của tổ chức.

Tránh đưa vào báo cáo các lệnh hoặc output lấy nguyên giá trị `Secret.data`, token, private key, biến môi trường production hoặc nội dung request khách hàng. Nếu cần chứng minh việc secret đã được cấp, ghi **tên tham chiếu, chủ sở hữu, nguồn cấp và phạm vi quyền**.

### 11.3. Từ quan sát đến quyết định

Giả sử phát hiện:

1. Deployment dùng tag `release`, quyền push thuộc một token CI dùng chung.
2. Pod chạy process root, tự mount ServiceAccount token dù app không gọi Kubernetes API.
3. Một Pod vận hành khác trên cùng node cần quyền hostPath vì nhu cầu bảo trì.
4. Registry có log push nhưng chưa có quy trình đối chiếu artifact với release đã được phê duyệt.

Từ các giả định trên, không nên ghi “cluster đã bị xâm phạm”. Cách diễn đạt đúng là **chuỗi rủi ro có điều kiện**, ví dụ: *Nếu CI token bị dùng trái phép và quá trình triển khai chấp nhận tag có thể thay đổi mà không kiểm chứng, người dùng trái phép có thể ảnh hưởng nội dung chạy trên cluster*. Với thông tin về root, ServiceAccount và hostPath, cần đánh giá từng workload và ranh giới tương ứng, không tự kết luận rằng hostPath ở một Pod tạo ra quyền hostPath cho mọi Pod khác.

Hành động ưu tiên có thể là: tách và giới hạn quyền CI; ràng buộc artifact được phép deploy bằng digest và kiểm chứng nguồn gốc; tắt ServiceAccount token auto-mount cho ứng dụng không cần; chỉnh UID và `securityContext` sau khi thử nghiệm; rà soát ngoại lệ hostPath và phân vùng node pool. **Thứ tự cuối cùng** phải dựa trên quyền hiện có, độ tiếp cận, tác động và khả năng triển khai an toàn.

### 11.4. Bài tập đầu ra

Tạo một bảng gồm **tối thiểu 8 bề mặt**: ít nhất 2 cho image, 2 cho registry, 2 cho runtime và 2 cho host. Mỗi dòng phải có entry point, principal/quyền, tài sản liên quan, ranh giới, hậu quả, điều kiện và nguồn bằng chứng. Từ bảng, vẽ ít nhất **2 đường tấn công liên lớp**, có một điểm kiểm soát chặn ở mỗi đường. Ghi riêng các giả định chưa xác minh; không dùng kết quả scan đơn lẻ để kết luận rủi ro.

## 12. Bản đồ kiểm soát theo vị trí đe dọa

Mô hình đe dọa nên dẫn đến những hành động gắn với **điều kiện tấn công** thay vì danh sách công cụ chung:

| Tình huống cần giảm | Kiểm soát chính | Bằng chứng hiệu quả |
| --- | --- | --- |
| Đưa dependency/image không tin cậy vào build | Nguồn đáng tin, review thay đổi, lockfile, SBOM, scan, build isolation | Phát hiện thay đổi nguồn, provenance, kết quả scan và triage |
| Secret bị đóng gói vào image/cache | Giới hạn build context, secret mount đúng cơ chế, rà soát layer/log/cache | Kiểm tra artifact và log theo quy trình an toàn, không chép secret ra báo cáo |
| Push image trái phép | Least privilege cho CI/registry, xác thực mạnh, token ngắn hạn/rotate, audit | Lịch sử push hợp lệ, quyền repo, cảnh báo hành vi bất thường |
| Registry artifact bị thay để chạy trên cluster | Digest pinning, ký và xác minh identity/provenance, policy deploy | Kiểm tra đối chiếu artifact được triển khai với release được duyệt |
| Process trong Pod có quyền vượt nhu cầu | Non-root, cap drop, seccomp, LSM, read-only filesystem | Pod spec đã triển khai, admission result, kiểm thử tương thích |
| Pod truy cập tài nguyên không cần thiết | RBAC, NetworkPolicy, secret scope, tắt auto-mount token khi phù hợp | Quyền thực tế, luồng mạng và policy đang thực thi |
| Container ảnh hưởng host | Chặn privileged/hostPath/socket không cần thiết, node hardening, isolation | Policy exceptions, cấu hình node/runtime, audit |
| Thiếu dấu vết để điều tra | Registry/CI/Kubernetes audit, runtime events, đồng bộ thời gian, bảo vệ log | Sự kiện có correlation ID, khả năng truy lại thay đổi và diễn biến |
| Khó phục hồi khi xảy ra sự cố | Retention artifact, backup/rollback, image sạch, rotate credential, node replacement | Kiểm thử khôi phục và quy trình xử lý sự cố đã duyệt |

Một phòng thủ hiệu quả thường có **nhiều điểm chặn độc lập**. Ví dụ: credential CI bị lộ nhưng không được push vào repo production; nếu repo bị thay thì deployment vẫn chỉ chấp nhận digest đã duyệt; nếu Pod chứa code độc hại chạy được, quyền Kubernetes và egress của nó vẫn giới hạn. Các lớp này làm giảm khả năng một sai sót đơn lẻ kéo theo mất kiểm soát toàn hệ thống.

## 13. Câu hỏi tự kiểm tra

**1. Vì sao image scan sạch không chứng minh ứng dụng container an toàn?**  
*Đáp án:* công cụ scan có phạm vi và dữ liệu nhận diện hữu hạn; còn tồn tại lỗi ứng dụng, nguy cơ chuỗi cung ứng, cấu hình Pod, quyền mạng, Secret, host và các đường tấn công chưa được quan sát.

**2. Tag và digest khác nhau thế nào trong threat modeling?**  
*Đáp án:* tag là tên có thể thay đổi theo chính sách registry; digest gắn với nội dung artifact. Pin digest hỗ trợ chống đổi nội dung qua tag, còn nguồn gốc cần bằng chứng và cơ chế xác minh riêng.

**3. Một Pod chạy root có đồng nghĩa kẻ tấn công đã là root trên node không?**  
*Đáp án:* không. Phạm vi quyền còn phụ thuộc namespace, capabilities, privileged, mount, user namespace, cơ chế bảo vệ kernel và các lỗ hổng/sai cấu hình liên quan.

**4. Vì sao registry push token có thể quan trọng không kém Kubernetes credential?**  
*Đáp án:* nếu cluster triển khai artifact từ repository mà token có thể thay, quyền ghi registry có thể ảnh hưởng đến mã sẽ được chạy trong production. Cần xác minh chuỗi phát hành thực tế.

**5. Sự tồn tại của NetworkPolicy có chứng minh Pod bị chặn egress ngoài ý muốn không?**  
*Đáp án:* không. Phải xác minh selector, policy cho từng hướng, plugin CNI có thực thi và các ngoại lệ.

**6. “Có hostPath” có đủ để kết luận một container sẽ chiếm được host không?**  
*Đáp án:* không. Cần xác định đường mount, chế độ đọc/ghi, UID/quyền filesystem, mục tiêu được mount và khả năng truy cập thực tế.

**7. Khi nào một phát hiện trở thành đường tấn công có thể hành động?**  
*Đáp án:* khi xác định được điểm vào, điều kiện, danh tính/quyền, các ranh giới được vượt, tài sản chịu tác động, bằng chứng và kiểm soát giảm thiểu.

## 14. Tiêu chí hoàn thành của một threat model bề mặt tấn công

Trước khi chuyển sang phân tích sâu kịch bản tấn công hoặc chọn biện pháp bảo vệ, hãy tự xác nhận:

- Đã ghi rõ phạm vi ứng dụng, môi trường, cluster, registry, CI và owner tương ứng.
- Đã liệt kê bề mặt của **cả image, registry, runtime và host**, bao gồm cả các điểm không trực tiếp mở Internet.
- Có sơ đồ luồng artifact/dữ liệu và ranh giới tin cậy nơi quyền được chuyển giao.
- Đã nhận diện và giới hạn rõ danh tính với quyền push/pull, ServiceAccount/RBAC, secret, capabilities, mount, network và quyền node.
- Mỗi kịch bản có **tiền đề, đường đi, tác động và bằng chứng**; không đồng nhất giả định với lỗ hổng đã chứng minh.
- Có kiểm soát phòng ngừa, phát hiện và phục hồi gắn với từng đường tấn công; kiểm tra cơ chế đang thực thi thật.
- Có danh sách khoảng trống, mức ưu tiên, chủ sở hữu và điều kiện xem xét lại khi hệ thống thay đổi.

**Kết quả cần bàn giao:** sơ đồ ranh giới tin cậy, attack surface register, một số đường tấn công liên lớp và backlog xác minh/giảm thiểu có người chịu trách nhiệm. Với nền tảng này, nhóm DevSecOps có thể quyết định chính xác **bảo vệ cái gì, ở lớp nào và kiểm tra hiệu quả bằng chứng nào** trong toàn bộ vòng đời container.
