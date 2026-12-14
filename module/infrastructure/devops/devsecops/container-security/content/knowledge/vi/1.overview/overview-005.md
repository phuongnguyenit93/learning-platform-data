# Quan hệ giữa bảo mật ứng dụng, container, host và cụm

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Tư duy bảo mật container xuyên suốt thiết kế image, build, kiểm tra lỗ hổng, SBOM, phân phối qua registry, triển khai và chạy workload; đồng thời thực hành giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, quan sát runtime và ứng phó sự cố.  
> **Chương:** Tổng quan.  
> **Câu hỏi trung tâm:** Một ứng dụng chạy trong container trên Kubernetes được bảo vệ bởi những lớp nào, mỗi lớp kiểm soát điều gì, và điều gì xảy ra khi kẻ tấn công vượt qua một lớp?

## 1. Tình huống mở đầu: một lỗ hổng ứng dụng có thể trở thành sự cố cụm

Một công ty triển khai API đơn hàng trong container. Quy trình build tự động quét image, đẩy artifact vào registry nội bộ và triển khai thành các Pod trên Kubernetes. Khi rà soát, nhóm phát hiện:

- API có lỗi cho phép người dùng thực thi lệnh trong tiến trình ứng dụng.
- Container chạy với quyền root, có quyền ghi vào một volume chứa dữ liệu dùng chung.
- Pod tự động được gắn token của Kubernetes service account; tài khoản này có quyền đọc Secret vượt quá nhu cầu.
- Network giữa các namespace chưa được giới hạn theo vai trò.
- Node chứa Pod chưa cập nhật một số bản vá kernel và runtime quan trọng.
- Hệ thống giám sát chỉ thu thập log HTTP, chưa theo dõi hành vi bất thường của tiến trình/container.

Câu hỏi “ứng dụng có an toàn không?” trong trường hợp này quá hẹp. Kẻ tấn công có thể bắt đầu từ **lỗi mã ứng dụng**, sau đó lợi dụng **quyền trong container**, **danh tính và mạng của Pod**, tiếp cận **tài nguyên host**, hoặc gọi **API quản lý cụm**. Mỗi chặng là một cơ hội để phòng thủ ngăn chặn hoặc giới hạn ảnh hưởng.

**Bảo mật container hiệu quả là sự phối hợp các lớp kiểm soát liên tục**, từ code và dependency đến image, runtime, node, Kubernetes control plane và các dịch vụ mà ứng dụng được phép truy cập. Không lớp nào một mình bảo đảm an toàn cho toàn bộ hệ thống.

### Sau bài học, người học có thể

1. Giải thích bốn lớp bảo mật **ứng dụng → container → host/node → cụm** và mối liên hệ với chuỗi cung ứng image.
2. Xác định tài sản, danh tính, đường dữ liệu và ranh giới tin cậy giữa những lớp này.
3. Phân biệt lỗi ở ứng dụng, image, cấu hình Pod, kernel/node và Kubernetes control plane; chọn nơi khắc phục tương ứng.
4. Thiết kế kiểm soát theo nguyên tắc **quyền tối thiểu, giảm bề mặt tấn công, phân đoạn mạng, xác minh artifact và phòng thủ nhiều lớp**.
5. Đọc được một cấu hình Kubernetes minh họa và giải thích tại sao từng kiểm soát giảm rủi ro.
6. Phân tích đường tấn công xuyên lớp và lập danh sách bằng chứng cần thu thập khi nghi ngờ sự cố.

## 2. Bức tranh hệ thống: bốn lớp bảo mật và một chuỗi cung ứng

Một ứng dụng container trên Kubernetes thường có hai hướng cần bảo vệ song song:

- **Đường tạo và phân phối phần mềm:** mã nguồn → dependency → CI/build → image → registry → chính sách xác minh → triển khai.
- **Đường thực thi và truy cập dữ liệu:** client → API/ứng dụng → container/Pod → node → network/dịch vụ khác; Kubernetes control plane quản lý vòng đời và quyền tài nguyên.

Sơ đồ kết hợp:

```mermaid
flowchart TB
    SRC["Source code + dependencies"] --> CI["CI/CD build + test + scan + SBOM"]
    CI --> REG["Registry: image digest + provenance/chữ ký"]
    REG --> ADM["Admission / policy trước triển khai"]
    ADM --> POD

    USER["Người dùng / client"] --> EDGE["Ingress / Gateway / Load balancer"]
    EDGE --> APP

    subgraph CL["Kubernetes cluster"]
        CP["Control plane: API server, authn/authz, admission, etcd"]
        subgraph NODE["Worker node: kernel + kubelet + container runtime + CNI"]
            subgraph POD["Pod: danh tính, network namespace, volumes"]
                APP["Ứng dụng API"]
                CTR["Tiến trình container + filesystem + runtime policy"]
                APP --> CTR
            end
        end
        CP -. "Lập lịch, quản lý đối tượng" .-> NODE
    end
    POD --> DB[("Dịch vụ cơ sở dữ liệu")]
    POD -. "Nếu có quyền và token" .-> CP
    OBS["Log / metrics / runtime monitoring"] -. "Quan sát" .-> POD
    OBS -. "Quan sát" .-> NODE
    OBS -. "Audit" .-> CP
```

Sơ đồ là mô hình học tập, không biểu diễn mọi thành phần Kubernetes. Điều quan trọng là thấy **các giao diện và quyền nối các lớp**, vì tấn công thường di chuyển dọc theo những giao diện đó.

### 2.1. “Ứng dụng, container, host, cụm” có phải bốn vòng tròn cô lập tuyệt đối?

Không. Đây là **bốn phạm vi trách nhiệm bảo mật**, với nhiều cơ chế chồng lấn:

| Phạm vi | Những gì nằm trong phạm vi | Câu hỏi bảo mật chính |
|---|---|---|
| **Ứng dụng** | Endpoint, logic nghiệp vụ, xử lý input, authentication/authorization, thư viện, data access | Người dùng hoặc input không đáng tin có thể buộc ứng dụng làm gì? |
| **Container** | Image, tiến trình, UID/GID, capabilities, filesystem/mount, syscall policy, môi trường chạy | Nếu tiến trình bị chiếm quyền, nó còn có thể làm gì trong và ngoài container? |
| **Host / node** | Linux kernel, OS, kubelet, container runtime, CNI, storage, thiết bị, credential của node | Một tiến trình có thể ảnh hưởng tài nguyên chung của node hoặc các container khác đến đâu? |
| **Cụm (cluster)** | Kubernetes API, RBAC, admission, scheduling, namespace, policy, network, quản lý secrets, control plane | Danh tính nào được tạo/sửa/xóa tài nguyên nào và một sự cố có thể lan ra các namespace/node khác không? |

**Chuỗi cung ứng phần mềm** xuyên qua các phạm vi trên: image bị cấy mã trong CI có thể chạy trong container với quyền được cấp hợp lệ; một registry không được bảo vệ có thể làm hỏng kết quả hardening dù application code không thay đổi.

### 2.2. Tại sao gọi là “phòng thủ nhiều lớp”?

Giả sử một lỗi injection cho phép kẻ tấn công thực thi lệnh. Hệ thống có thể vẫn giảm thiệt hại nếu đồng thời:

1. API không chạy với quyền hệ thống cao.
2. Container không mount secrets hoặc host socket không cần thiết.
3. Profile seccomp và cơ chế MAC giới hạn hành vi.
4. Service account không có quyền sửa deployment hay đọc Secret.
5. Chính sách network chặn kết nối ra các hệ thống không liên quan.
6. Node được vá và ghi nhận hoạt động tiến trình bất thường.

Những lớp này **không sửa thay lỗi injection**, nhưng có thể ngăn sự cố đi xa hơn. Ngược lại, cấu hình Pod chặt chẽ cũng không thay thế xác thực đúng ở API: người dùng được phép truy cập vẫn có thể lợi dụng lỗi logic để đọc dữ liệu sai phạm vi.

## 3. Tư duy bằng tài sản, danh tính và ranh giới tin cậy

Trước khi chọn scanner hay Kubernetes policy, hãy xác định **tài sản** (cần bảo vệ gì), **chủ thể** (ai thực hiện thao tác), **quyền** (được làm gì), **giao diện** (thông qua đâu), **hậu quả** (nếu vượt quyền thì sao).

### 3.1. Các tài sản điển hình

- **Dữ liệu:** đơn hàng, thanh toán, thông tin cá nhân, log chứa dữ liệu nhạy cảm, bản sao lưu.
- **Secrets:** token API, mật khẩu DB, khóa ký, credential registry, khóa cloud, chứng chỉ TLS.
- **Artifact:** source code, lockfile, SBOM, image, digest, chữ ký, bản ghi provenance.
- **Hạ tầng:** node, kernel, container runtime, kubelet, overlay network, persistent volume.
- **Mặt phẳng quản lý:** Kubernetes API server, RBAC, admission controller, etcd, CI/CD controller.
- **Tính sẵn sàng và toàn vẹn:** khả năng phục vụ, dữ liệu đúng và khả năng khôi phục sau sự cố.

### 3.2. Chủ thể bảo mật không đồng nhất với tiến trình

Một yêu cầu có thể đi qua nhiều danh tính:

| Bối cảnh | Danh tính ví dụ | Quyền cần kiểm soát |
|---|---|---|
| Client gọi API | Người dùng hoặc dịch vụ gọi API | Quyền đối với đơn hàng, phương thức, tenant |
| Ứng dụng truy cập DB | DB user hoặc workload identity | Chỉ bảng, schema, thao tác cần thiết |
| Pod gọi Kubernetes API | Kubernetes service account | RBAC trên resources/verbs/namespaces cụ thể |
| Node giao tiếp control plane | Danh tính kubelet/node | Quyền node cần để vận hành Pod |
| CI build và phát hành | Tài khoản pipeline, credential registry | Đọc source, build, push artifact, triển khai có kiểm soát |
| Admin cụm | Người vận hành và tài khoản quản trị | Quyền cụm cao, cần xác thực, audit và cấp phát chặt |

Lỗi rất thường gặp là dùng **một tài khoản có quyền rộng cho nhiều mục đích**. Nếu API chỉ cần đọc cấu hình nội bộ nhưng token Pod lại có quyền liệt kê Secret cả cụm, lỗ hổng ứng dụng trở thành cơ hội đánh cắp dữ liệu ở lớp quản lý.

### 3.3. Ranh giới tin cậy là chỗ cần đặt kiểm soát

Một số ví dụ:

- **Internet → API:** xác thực, ủy quyền, validation, rate limit, TLS.
- **Code/dependency bên ngoài → pipeline:** xác minh nguồn, kiểm tra dependency, cô lập build secrets.
- **Pipeline → registry:** quyền push tối thiểu, ký và ghi provenance, audit.
- **Registry → cluster:** image digest, admission và chính sách tin cậy.
- **Ứng dụng → host kernel:** UID/GID, capabilities, seccomp, user namespace, cơ chế MAC và cập nhật kernel.
- **Pod → Kubernetes API:** service account token, RBAC, audit và network.
- **Pod → database:** danh tính DB, TLS, network policy, hạn chế SQL privileges.
- **Node → control plane:** chứng thực node, giới hạn quyền kubelet và bảo vệ credential.

**Quy tắc tư duy:** Một đường kết nối kỹ thuật chỉ an toàn khi danh tính, quyền, dữ liệu và khả năng xác minh tại điểm giao tiếp được kiểm soát phù hợp. Mã hóa kết nối không thay thế phân quyền; NetworkPolicy không thay thế xác thực; chữ ký image không thay thế đánh giá lỗ hổng.

## 4. Lớp ứng dụng: ngăn đầu vào không tin cậy trở thành hành động không được phép

**Bảo mật ứng dụng** bảo vệ logic và dữ liệu mà ứng dụng xử lý. Những lỗi ở lớp này tồn tại dù chương trình chạy trong container hay VM.

### 4.1. Các loại lỗi và biện pháp điển hình

| Vấn đề | Ví dụ | Biện pháp chính tại ứng dụng |
|---|---|---|
| **Broken authentication** | Token phiên không được xác minh chặt | Xác thực đúng, kiểm tra chữ ký/hạn dùng/audience, quản lý session |
| **Broken authorization / IDOR** | Người A đọc `/orders/42` của người B | Kiểm tra quyền trên **từng đối tượng**, từng thao tác; tenant isolation |
| **Injection** | Ghép input vào SQL hoặc shell command | Parameterized query, tránh shell, input validation đúng ngữ cảnh |
| **SSRF** | API fetch URL do client gửi và chạm internal endpoint | Allowlist đích phù hợp, URL parsing chặt, network egress restriction |
| **Insecure deserialization/parser** | File/tải liệu dẫn tới thực thi hành vi bất thường | Dùng parser an toàn, cập nhật thư viện, validate cấu trúc, sandbox nếu cần |
| **Secrets exposure** | Log in toàn bộ header Authorization | Redaction, kiểm soát logging, credential scope và rotation |
| **Lỗi logic nghiệp vụ** | Bỏ qua bước duyệt thanh toán | Kiểm soát trạng thái ở backend, kiểm thử điều kiện nghiệp vụ |
| **DoS ở tầng ứng dụng** | Gửi request tốn tài nguyên vô hạn | Giới hạn payload, timeout, quota, rate limit và cache phù hợp |

Ví dụ lỗi phân quyền: route `GET /orders/:id` đã xác thực người dùng nhưng truy vấn `SELECT * FROM orders WHERE id = ?` mà không kiểm tra `owner_id`/tenant. Dù image được ký, Pod chạy non-root và node có kernel mới, ứng dụng vẫn có thể trả dữ liệu của người khác. **Lớp container không thể tự hiểu quyền nghiệp vụ “đơn hàng này thuộc ai”.**

### 4.2. Ứng dụng cần giả định tài nguyên runtime có thể bị hạn chế

Để chạy tốt trong môi trường container hardening, ứng dụng nên được thiết kế ngay từ đầu để:

- Nghe cổng không đặc quyền khi khả thi, ví dụ 8080 thay vì yêu cầu root chỉ để bind cổng thấp.
- Không yêu cầu quyền ghi vào filesystem gốc; dùng vị trí ghi tạm chuyên biệt.
- Không giả định có `bash`, `curl`, trình biên dịch hoặc package manager trong image sản xuất.
- Tải secrets từ cơ chế được chỉ định, không chứa mặc định trong source/image.
- Xử lý tín hiệu dừng, timeout, retry và shutdown để Pod có thể được thay thế mà không mất dữ liệu.
- Log có cấu trúc, không ghi secrets, và cung cấp health endpoint không lộ thông tin nhạy cảm.
- Dùng identity riêng khi gọi DB/dịch vụ; không dùng credential quản trị cho các tác vụ bình thường.

Các quyết định thiết kế này giúp **các biện pháp ở lớp container khả thi**. Một ứng dụng luôn đòi root hoặc ghi vào `/etc` sẽ tạo áp lực nới policy của cluster.

### 4.3. Bảo mật trong CI/CD cũng bắt đầu từ ứng dụng

Phát hiện lỗi ở code và dependency càng sớm càng tốt:

- Review thiết kế, threat modeling cho các luồng nhạy cảm.
- Kiểm thử xác thực/ủy quyền theo đối tượng, tenant và vai trò.
- SAST khi phù hợp; dependency/SCA scan, lockfile và cảnh báo CVE.
- Kiểm tra secrets lộ trong source và lịch sử commit; thu hồi ngay credential nếu đã lộ.
- DAST và thử nghiệm hành vi trong môi trường kiểm soát.
- Sử dụng phiên bản thư viện còn được hỗ trợ và có quy trình cập nhật.

Đây là những đầu vào bảo mật cho image, nhưng bản thân **kết quả CI xanh không thể đảm bảo runtime an toàn**.

## 5. Lớp image/container: giới hạn thứ được phát hành và quyền tiến trình

Ở lớp container có hai phạm vi thường bị nhầm: **artifact được build** và **tiến trình thực sự chạy với cấu hình do orchestrator/runtime cấp**.

### 5.1. Image chứa những gì và vì sao phải kiểm tra?

Image thường chứa filesystem user space, ứng dụng, thư viện, metadata/entrypoint. Nó có thể chứa gói lỗi, công cụ không cần thiết, dependency giả mạo hoặc secrets bị vô tình thêm vào layer.

Những kiểm soát quan trọng:

1. Dùng base image có nguồn và vòng đời bảo trì rõ ràng.
2. Giảm thành phần image cuối (ví dụ multi-stage build, distroless khi phù hợp).
3. Pin phiên bản quan trọng, quản lý dependency và cập nhật định kỳ.
4. Tạo **SBOM** để liệt kê phần mềm; quét lỗ hổng đã biết, cấu hình và secrets.
5. Ghi nhận build provenance, ký và xác minh artifact theo chính sách.
6. Cấp quyền push/pull registry theo vai trò, tránh tag bị đẩy đè trái phép.
7. Triển khai theo **digest** đã xác minh, không chỉ dựa vào tag có thể thay đổi.

**Phân biệt:** SBOM giúp biết *có thành phần nào*; scanner giúp phát hiện *một số vấn đề đã biết*; chữ ký/provenance giúp đánh giá *nguồn gốc và tính toàn vẹn*; các thứ này **không tự chứng minh mã phần mềm an toàn**.

### 5.2. Runtime quyết định quyền nào được cấp

Ngay cả khi image đặt `USER 65532`, cấu hình chạy có thể thay đổi môi trường, volume và quyền. Ngược lại, image chạy với root mặc định có thể bị hạn chế bởi policy runtime phù hợp, miễn ứng dụng tương thích.

Các kiểm soát quan trọng:

| Kiểm soát | Mục đích | Hạn chế cần nhớ |
|---|---|---|
| `runAsNonRoot`, `runAsUser` | Chạy tiến trình với UID ít quyền | Chưa xử lý lỗi logic hoặc mọi khai thác kernel |
| `allowPrivilegeEscalation: false` | Ngăn một số cách tiến trình nâng quyền | Không thay thế seccomp, capability và host hardening |
| `capabilities.drop: ["ALL"]` | Loại bỏ capability bổ sung | Chỉ thêm từng capability khi có nhu cầu đã kiểm chứng |
| `seccompProfile: RuntimeDefault` | Hạn tập syscall được phép theo profile runtime | Syscall vẫn có thể được cho phép; kernel cần được vá |
| AppArmor/SELinux profile | Kiểm soát truy cập bắt buộc | Cần profile/chính sách được bật, tương thích workload |
| `readOnlyRootFilesystem: true` | Giảm nơi có thể sửa đổi trong rootfs | Writable volumes vẫn ghi được; cần cấp riêng và kiểm tra |
| Tránh `privileged`, host namespace, `hostPath` | Giảm tương tác với tài nguyên node | Workload hệ thống đặc biệt có thể cần ngoại lệ có kiểm soát |
| CPU/memory/PID limits | Giảm rủi ro chiếm tài nguyên | Không phải lớp chống mọi DoS hoặc container escape |

**Lưu ý:** Trên Linux, container thường chia sẻ kernel host. Namespaces tạo góc nhìn cô lập, cgroups giới hạn tài nguyên; chúng không tạo kernel mới. Quyền quá rộng, mount socket runtime hoặc lỗ hổng kernel có thể làm sự cố từ container ảnh hưởng node.

### 5.3. Một số sai lầm khi đóng gói image

**Lỗi 1: Secret từng nằm trong Dockerfile layer.**  
Chép `.env` vào image, rồi xóa bằng một lệnh `RUN` phía sau không bảo đảm secret biến mất khỏi layer trước. Cần không đưa secret vào build context/image từ đầu, dùng cơ chế build secret phù hợp và **thu hồi/rotate** nếu đã lộ.

**Lỗi 2: “Quét sạch CVE thì được chạy privileged.”**  
Quét lỗ hổng không đánh giá thay quyền runtime. Lỗi ứng dụng hoặc hình thức tấn công chưa có CVE vẫn có thể lợi dụng đặc quyền được cấp.

**Lỗi 3: Chỉ kiểm soát tag `prod`.**  
Nếu một tài khoản bị chiếm có quyền sửa tag, cùng tên tag có thể tham chiếu image khác. Digest giúp cố định nội dung; chữ ký và policy giúp xác minh nguồn gốc.

## 6. Lớp host/node: bảo vệ phần nền dùng chung

**Host** trong bối cảnh container Linux là máy hoặc VM Linux chạy tiến trình container và kernel mà chúng dùng chung. Trong Kubernetes, host thường là **worker node**. Một node có thể chứa nhiều Pod của nhiều ứng dụng, thậm chí nhiều đội.

### 6.1. Những thành phần nhạy cảm trên node

| Thành phần | Vai trò | Rủi ro nếu bị chiếm quyền |
|---|---|---|
| **Linux kernel** | Xử lý syscall, process, memory, network, filesystem, namespaces/cgroups | Tăng quyền hoặc vượt ranh giới container nếu có đường khai thác |
| **Container runtime / shim** | Tạo và quản lý vòng đời container | Lạm dụng runtime, thay đổi/điều khiển container, tiếp cận tài nguyên node |
| **Kubelet** | Nhận trạng thái mong muốn của Pod, giao tiếp control plane và runtime | Tác động workload trên node, lộ thông tin/danh tính liên quan |
| **CNI / network dataplane** | Kết nối Pod và thực thi network policy nếu hỗ trợ | Bỏ lọt/phá vỡ phân đoạn mạng, quan sát/chuyển hướng lưu lượng |
| **Filesystem / volumes / CSI** | Gắn dữ liệu cho workload | Truy cập hoặc phá hoại dữ liệu ngoài phạm vi được cấp |
| **Node credentials** | Chứng thực node/kubelet và truy cập tài nguyên | Có thể mở đường gọi API hoặc dịch vụ theo quyền tương ứng |
| **OS utilities / daemon** | Quản trị và vận hành host | Bề mặt tấn công và quyền host cần được giảm |

### 6.2. Vì sao node compromise có phạm vi lớn hơn một Pod?

Nếu kẻ tấn công thực sự chiếm đặc quyền quản trị của node, họ có thể có nhiều khả năng quan sát hoặc điều khiển các workload trên **cùng node**, truy cập dữ liệu/credential khả dụng tại node và tìm cơ hội mở rộng sang control plane qua danh tính được cấp.

Không được đồng nhất:

- **RCE trong tiến trình ứng dụng**: đã chiếm ứng dụng; chưa chứng minh có quyền node.
- **Container escape**: đã vượt một ranh giới dự kiến; cần xác định phạm vi thực tế.
- **Node compromise**: host bị chiếm quyền ở mức đáng kể; cần đánh giá tất cả workload và credential trên node.
- **Cluster compromise**: có quyền ảnh hưởng nhiều tài nguyên cụm; không tự động xảy ra mỗi khi một Pod bị chiếm.

Phân biệt chính xác giúp điều tra đúng phạm vi và tránh bỏ sót bước thu hồi credential.

### 6.3. Kiểm soát bảo mật node

- Dùng hệ điều hành node tối giản, chỉ bật dịch vụ cần thiết; hạn chế SSH/remote admin.
- Vá **kernel, container runtime, kubelet, CNI/CSI** và thành phần hệ thống theo quy trình bảo trì.
- Giảm quyền quản trị host; dùng cơ chế xác thực mạnh, audit và thay đổi có kiểm soát.
- Hạn chế Pod được chạy privileged, mount đường dẫn host, dùng `hostPID`/`hostNetwork` hoặc truy cập runtime socket.
- Quản lý image và workload hệ thống của node, xác minh nguồn khi có thể.
- Tách node pool hoặc runtime class cho workload khác mức tin cậy khi threat model yêu cầu.
- Theo dõi sự kiện process, filesystem, network, thay đổi kubelet/runtime và drift khỏi baseline.
- Có quy trình xoay node/cập nhật bản vá và kiểm tra kernel đang chạy sau khi thay.

**Cảnh báo tư duy:** Bản cập nhật kernel có thể đã được cài nhưng kernel đang chạy chưa chuyển sang bản mới nếu cần reboot/replace. Phải xác minh phiên bản/runtime trên node thực tế.

## 7. Lớp cụm Kubernetes: bảo vệ mặt phẳng quản lý và việc liên kết workload

Một cụm Kubernetes gồm **control plane** (quản lý trạng thái, chính sách, API) và các **worker node** (chạy workload). Sự an toàn của cụm phụ thuộc vào cả hai nhóm và những danh tính kết nối chúng.

### 7.1. Control plane kiểm soát điều gì?

| Thành phần/khái niệm | Chức năng | Vấn đề bảo mật |
|---|---|---|
| **API server** | Điểm vào quản lý đối tượng Kubernetes | Authentication, authorization, audit, admission, kết nối an toàn |
| **RBAC** | Cho phép thực hiện verbs trên resource/namespace nhất định | Tránh quyền wildcard, admin không cần thiết, RoleBinding sai phạm vi |
| **Admission controllers/policies** | Kiểm tra/biến đổi hoặc từ chối đối tượng được tạo/cập nhật | Chặn Pod rủi ro, yêu cầu thuộc tính image/chính sách deploy |
| **etcd** | Lưu trạng thái và tài nguyên cụm | Kiểm soát truy cập, encryption at rest khi cấu hình, backup/restore |
| **Scheduler** | Quyết định node phù hợp cho Pod | Scheduling constraints, tách workload theo mức tin cậy |
| **Service account** | Danh tính API gắn với workload | Giới hạn token, RBAC, thời hạn/audience và khả năng lộ |
| **Kubernetes namespace** | Phân nhóm đối tượng API, RBAC/quota/policy | Không phải ranh giới kernel; không mặc nhiên cô lập network |

**Kubernetes namespace** không đồng nghĩa **Linux namespace**. Hai Pod ở hai namespace Kubernetes khác nhau vẫn có thể chạy trên cùng node và dùng chung kernel. Truyền thông mạng giữa namespace cũng **không bị chặn mặc định chỉ vì khác namespace**; cần chính sách tương ứng và CNI có thực thi.

### 7.2. Các chính sách thực sự hỗ trợ điều gì?

- **Pod Security Standards** mô tả các mức `Privileged`, `Baseline`, `Restricted`; **Pod Security Admission** là một cơ chế thực thi các tiêu chuẩn đó tại admission.
- **RBAC** giới hạn hành động đối với tài nguyên Kubernetes API; không thay thế quyền của ứng dụng với DB.
- **NetworkPolicy** giới hạn lưu lượng Pod ingress/egress theo khả năng implementation CNI; thường hoạt động theo IP/port/selector, **không tự mã hóa hay xác thực nội dung**.
- **ResourceQuota/LimitRange** giúp quản lý tài nguyên namespace; giới hạn tài nguyên không chứng minh workload không độc hại.
- **Admission policy về image** có thể giới hạn registry, digest hoặc yêu cầu chữ ký/provenance khi có giải pháp thực thi tương ứng.
- **Audit logging** cung cấp dấu vết thao tác quản lý; cần chính sách lưu trữ, bảo mật log và quan sát được các hoạt động đáng chú ý.

Không nên bật một policy rồi coi toàn bộ cluster đã được bảo vệ. Kẻ tấn công có thể khai thác giao diện ứng dụng, credential DB, đường network được cho phép hoặc hệ thống nằm ngoài phạm vi policy.

### 7.3. Khi ai đó có quyền tạo Pod, cần đặt câu hỏi gì?

Quyền tạo workload có thể dẫn đến những đường tác động khác nhau nếu chính sách yếu. Ví dụ, người dùng có quyền tạo Pod với cấu hình truy cập `hostPath` hoặc chạy privileged có thể có cơ hội tiếp cận tài nguyên node. Nếu được chỉ định service account có quyền rộng hoặc dùng chung secret, một Pod mới có thể tiếp cận danh tính không phù hợp.

Do đó, khi review RBAC không nên chỉ nhìn verb `create pods`; phải kết hợp **admission, security context, service account, mount, network và node scheduling** để hiểu hậu quả của quyền đó.

## 8. Các điểm giao giữa bốn lớp: nơi rủi ro thường đi qua

Bảng sau liên kết một sự kiện với từng lớp kiểm soát liên quan.

| Điểm giao | Điều có thể sai | Phòng thủ đa lớp |
|---|---|---|
| Client → API | Bypass authz, injection, SSRF | Kiểm tra nghiệp vụ, xác thực, validation, hạn tốc độ, egress policy |
| Code → CI build | Dependency độc hại, token lộ | Review, pin dependency, secret scan, bảo vệ runner và credential |
| Build → registry | Artifact bị đổi hoặc push trái phép | Quyền tối thiểu, digest, ký/provenance, audit |
| Registry → deployment | Tag bị thay sau kiểm tra | Pin digest, chính sách xác minh image trước deploy |
| Ứng dụng → filesystem | Đọc secret/ghi file ngoài yêu cầu | Non-root, read-only rootfs, volume có phạm vi, secret scoping |
| Ứng dụng → host kernel | Khai thác syscall hoặc quyền nguy hiểm | Seccomp, drop capabilities, MAC, user namespace, patching |
| Pod → Kubernetes API | Token bị đánh cắp/lạm dụng | Tắt automount nếu không dùng, RBAC tối thiểu, audit |
| Pod → Pod khác | Lateral movement, dò tìm dịch vụ | NetworkPolicy, mTLS/xác thực dịch vụ, phân tách danh tính |
| Pod → DB/cloud API | Lộ dữ liệu hoặc credential | Workload identity, TLS, DB ACL, network, secret rotation |
| Node → control plane | Lạm dụng danh tính node hoặc khai thác kênh quản lý | Bảo vệ credential node, cập nhật kubelet, RBAC và audit |

### 8.1. Quan hệ “quyền ứng dụng” và “quyền hạ tầng”

Giả sử `invoice-api` có DB credential chỉ được `SELECT` hóa đơn theo schema tương ứng. Kể cả người dùng API khai thác được RCE, họ chỉ có thể thực hiện những thao tác mà credential, network, OS và các kiểm soát khác cho phép. Nếu dùng tài khoản DB superuser, tác động sẽ lớn hơn nhiều.

Ngược lại, dù Pod không có quyền Kubernetes API, ứng dụng vẫn có thể truy cập DB qua network theo credential riêng. **Tắt token Kubernetes không chặn truy cập DB**. Mỗi danh tính phải được giới hạn tại đúng hệ thống mà nó gọi.

### 8.2. Quan hệ “secret” và “cơ chế vận chuyển secret”

Một secret có thể được đưa đến workload qua volume, environment variable, external secret manager hoặc cơ chế nhận dạng ngắn hạn. Những lựa chọn có rủi ro khác nhau, nhưng điểm chung là:

- Secret chỉ được cấp cho workload cần sử dụng.
- Không nhúng secrets vào image, source, build history hay log.
- Không trao quyền đọc secrets cho service account/nhóm không liên quan.
- Hạn chế ai có thể tạo/đọc/sửa Pod hoặc gắn volume chứa secret.
- Có kế hoạch rotate/revoke khi nghi ngờ lộ.
- Bảo vệ hệ thống quản lý secret và quyền gọi của ứng dụng.

Biến môi trường không đương nhiên an toàn hơn file mount; tiến trình có quyền thích hợp hoặc dữ liệu debug có thể làm lộ chúng. Cũng không nên coi việc Kubernetes Secret lưu dưới dạng đối tượng API đồng nghĩa đã được mã hóa ở trạng thái nghỉ: tính năng encryption at rest cần được cấu hình và quản lý theo nền tảng.

### 8.3. Quan hệ “network policy” và “định danh dịch vụ”

Một NetworkPolicy có thể cho `orders-api` kết nối TCP 5432 đến Pod DB cụ thể, nhưng điều này không xác minh rằng truy vấn được cấp đúng quyền hay máy nhận là dịch vụ được chứng thực. Bổ sung TLS phù hợp, danh tính dịch vụ và quyền ở cấp DB để có kiểm soát end-to-end.

Khi dùng service mesh, mTLS có thể xác thực/mã hóa liên lạc giữa workload theo cấu hình; mesh policy và NetworkPolicy có phạm vi khác nhau và phải cùng được quản trị.

## 9. Ba đường tấn công xuyên lớp và cách chặn

### 9.1. Kịch bản A: lỗi SSRF/RCE ở API, cố lan sang Kubernetes API

```mermaid
flowchart LR
    A["Client gửi input độc hại"] --> B["Lỗi API: SSRF hoặc RCE"]
    B --> C["Tiến trình trong container"]
    C --> D{"Có token API và quyền RBAC?"}
    D -->|"Không"| E["Đường lạm dụng API bị hạn chế"]
    D -->|"Có"| F["Thử gọi Kubernetes API"]
    F --> G{"RBAC/admission cho phép gì?"}
    G -->|"Quyền hẹp"| H["Giới hạn thao tác"]
    G -->|"Quyền rộng"| I["Có thể tác động thêm tài nguyên"]
```

**Cách phân tích đúng:**

1. **Lớp ứng dụng:** xác định lỗi SSRF hoặc RCE cụ thể; sửa gốc, thêm kiểm tra input và kiểm thử hồi quy.
2. **Lớp container:** ứng dụng chạy UID nào, có thể đọc token/secret, có shell, volume nhạy cảm hay không.
3. **Lớp cụm:** `automountServiceAccountToken` có bật, token được cấp audience/thời hạn nào, RBAC cho phép verbs/resources nào.
4. **Lớp network:** container có thể kết nối API endpoint hay đích nội bộ khác; điều này tác động khả năng khai thác, nhưng không thay thế RBAC.
5. **Giám sát:** đối chiếu audit log API, process tree, DNS/network events và request log để xác định điều đã xảy ra.

Nếu token không được mount, một đường tấn công sử dụng **chính token đó** bị cắt; điều này không chứng minh mọi đường đến API đã bị chặn, vì còn có thể tồn tại credential khác hoặc cấu hình sai ở lớp khác.

### 9.2. Kịch bản B: CI/registry bị chiếm, image độc hại được phát hành

```mermaid
flowchart LR
    CI["CI credential bị lộ"] --> PUSH["Push image trái phép"]
    PUSH --> REG["Registry + tag production"]
    REG --> D{"Deployment xác minh digest / provenance?"}
    D -->|"Có và kiểm tra khớp"| STOP["Từ chối artifact khác nguồn"]
    D -->|"Không"| RUN["Pod kéo image không mong muốn"]
    RUN --> IMPACT["Mã độc chạy với quyền được cấp cho Pod"]
```

Một image được đưa tới production qua đường có vẻ hợp lệ có thể né các bước review thủ công nếu pipeline chỉ tin tên tag. Các lớp phòng vệ cần phối hợp:

- Bảo vệ CI runner, quyền release, registry credential; sử dụng token ngắn hạn/phạm vi hẹp khi phù hợp.
- Tạo/đính kèm SBOM, kết quả quét và provenance cho đúng artifact.
- Ký image hoặc attestation; xác minh theo policy và danh tính issuer/độ tin cậy.
- Pin digest trong manifest thay vì tin vào tag di động.
- Hạn quyền runtime để **ngay cả image độc hại** cũng khó truy cập tài nguyên không cần thiết.
- Theo dõi audit sự kiện push, đổi tag, triển khai và hành vi mới ở runtime.

**Digest giúp biết đúng nội dung được tham chiếu**; chữ ký/provenance nhằm cung cấp căn cứ “nội dung này đến từ ai/quy trình nào”. Không có biện pháp nào tự chứng minh chương trình không chứa backdoor.

### 9.3. Kịch bản C: khai thác container ảnh hưởng node

Một ứng dụng bị chiếm quyền cố gọi syscall hoặc lợi dụng capability/mount để vượt phạm vi container. Nếu có đường khai thác kernel/runtime, phạm vi có thể chuyển từ Pod sang node.

Để hạn chế hậu quả:

- Không cấp `privileged` và các capability mạnh khi không thực sự cần.
- Không mount Docker/container runtime socket hoặc đường host nhạy cảm cho workload ứng dụng.
- Áp seccomp/MAC, non-root và user namespaces/rootless khi thích hợp.
- Cập nhật kernel/runtime; tách workload ít tin cậy theo node hoặc sandbox có ranh giới mạnh hơn khi threat model yêu cầu.
- Giám sát hoạt động tiến trình, ghi file nhạy cảm, API node và network thay đổi.
- Khi nghi ngờ node compromise, mở rộng điều tra sang **các workload cùng node**, credential và control plane liên quan.

Không nên đồng nhất “container bị RCE” với “node đã bị chiếm”. Xác định được **bước vượt ranh giới** và bằng chứng liên quan là điều cốt yếu trong phản ứng.

## 10. Ma trận kiểm soát: ai ngăn, ai phát hiện, ai khắc phục?

| Tình huống | Kiểm soát phòng ngừa | Phát hiện / bằng chứng | Điểm khắc phục chính |
|---|---|---|---|
| API lộ dữ liệu do IDOR | Authorization theo đối tượng/tenant | API access logs, test authz, audit nghiệp vụ | Code và data access layer |
| Thư viện user space có CVE | SCA, update dependency, base image tối giản | SBOM, image scan, CI kết quả | Source/Dockerfile và rebuild image |
| Image bị thay trong registry | Quyền registry, digest, signing, admission | Audit push/deploy, digest mismatch, provenance | CI/registry và deploy policy |
| Secret lộ trong image | Secret scanning, secure build secret | Image scan, audit repo và lịch sử build | Thu hồi secret, sửa build, phát hành lại |
| Pod privileged không cần thiết | Admission, PSS `Restricted`/`Baseline` phù hợp | Manifest audit, policy reports | Manifest và policy cụm |
| Pod có quyền đọc Secret diện rộng | RBAC tối thiểu, tắt token nếu không cần | API audit, service account mapping | Role/RoleBinding và service account |
| Pod kết nối trái phép tới dịch vụ khác | NetworkPolicy và authn/authz dịch vụ | Network flow logs, DNS, app logs | Network, workload identity, service permission |
| Lỗ hổng kernel node | Kernel/runtime patch, hạn syscall/privilege | Node inventory, vulnerability findings, EDR/runtime telemetry | Node OS/kernel/runtime |
| Kubelet/admin credential bị lạm dụng | IAM/RBAC, bảo vệ credential, audit | API audit, node/control-plane logs | Node/control plane, credential rotation |
| Dấu hiệu container escape | Runtime control, node isolation | Process/syscall/file/network events; evidence | Cô lập node, điều tra, rebuild/replace |

**Góc nhìn quan trọng:** Một phát hiện có thể có **nhiều chủ sở hữu**. Ví dụ, Pod đọc Secret không cần thiết thường cần nhóm ứng dụng bỏ dependency trên token, nhóm platform sửa RBAC/admission và nhóm security cập nhật phát hiện/giám sát.

## 11. Mẫu cấu hình minh họa: từ ứng dụng tới Pod

Ví dụ một `orders-api` chỉ cần xử lý HTTP trên cổng 8080 và kết nối tới DB qua quyền riêng. Manifest minh họa hạn chế nhiều đường tấn công. Đây là **mẫu học tập**: namespace/registry/digest phải được thay thế bằng giá trị thật và kiểm thử với ứng dụng.

### 11.1. Service account tách biệt với API Kubernetes

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-secure
automountServiceAccountToken: false
```

Không cấp Role/RoleBinding nếu ứng dụng không cần Kubernetes API. Thuộc tính `automountServiceAccountToken: false` ở service account giúp đặt mặc định phù hợp; cấu hình tại Pod có thể quy định riêng. Service account vẫn tồn tại như danh tính workload; việc không mount token tự động hạn chế khả năng lạm dụng token đó.

### 11.2. Deployment sử dụng quyền tối thiểu

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-secure
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Giá trị giả định; thay bằng digest SHA-256 thực sự.
          image: registry.example.com/orders/api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
```

**Cách đọc theo lớp:**

- **Ứng dụng:** phải hỗ trợ UID 65532, cổng 8080, rootfs read-only và thư mục ghi tạm; nếu không, cần điều chỉnh thiết kế ứng dụng.
- **Container:** dùng non-root, drop mọi capability bổ sung, chặn nâng quyền, seccomp profile và vùng ghi giới hạn.
- **Host:** kernel/runtime thực thi các giới hạn; chúng cần được vá và giám sát.
- **Cụm:** Deployment gắn service account riêng, không mount token, có requests/limits. Admission policy/RBAC quyết định ai có thể tạo hoặc sửa Deployment.

Lệnh YAML trên **chưa thể triển khai trực tiếp** vì `<verified-digest>` là placeholder và namespace/registry chỉ là ví dụ. Khi triển khai thực tế, tạo namespace, xác minh digest và image, cấu hình probes, TLS, secrets, topology, quota và chính sách phù hợp.

### 11.3. NetworkPolicy: giới hạn một mặt của đường truy cập

Từ chối mặc định ingress và egress cho Pod trong namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: orders-secure
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Nếu có chính sách này và CNI thực thi NetworkPolicy, các Pod được chọn sẽ cần **allow policy bổ sung** để nhận/gửi lưu lượng cần thiết. Không áp dụng ngay cho môi trường đang chạy mà chưa xác định đường vào API, DNS và DB, vì có thể làm gián đoạn ứng dụng.

Ví dụ cho phép Pod có nhãn `app: orders-api` nhận kết nối TCP/8080 từ Pod gateway trong cùng namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-gateway-to-orders
  namespace: orders-secure
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

Đây là **một ví dụ về ingress**, chưa đủ cho hệ thống đầy đủ. Nếu gateway ở namespace khác, cần thêm namespace selector phù hợp; nếu traffic tới qua ingress controller, phải xác định cách CNI nhìn thấy nguồn traffic. Egress tới DNS/DB cần chính sách riêng. Không suy ra chỉ từ YAML rằng CNI đã hỗ trợ hoặc thực thi đúng policy.

### 11.4. Bảng “kiểm soát đang thiếu gì?”

Dù mẫu đã hạn quyền container, vẫn cần những lớp khác:

| Việc còn phải làm | Vì sao cần |
|---|---|
| Kiểm thử authorization nghiệp vụ | Manifest không biết user nào được phép đọc đơn hàng nào |
| Quét image, SBOM, chữ ký/provenance | Security context không chứng minh artifact đáng tin |
| Quản lý secrets và DB role | Giảm quyền đối với dữ liệu ngoài container |
| RBAC và admission ở cụm | Giới hạn quyền tạo/chỉnh workload rủi ro |
| NetworkPolicy đầy đủ, TLS/mTLS nếu phù hợp | Giảm di chuyển ngang, bảo mật danh tính và dữ liệu trên đường truyền |
| Vá kernel/runtime/kubelet/CNI | Xử lý lỗi trong nền dùng chung |
| Runtime monitoring và incident response | Phát hiện sự cố vượt qua kiểm soát phòng ngừa |

## 12. Quy trình review bảo mật một workload theo bốn lớp

Một cuộc review hiệu quả bắt đầu từ **luồng hoạt động thực tế** thay vì kiểm tra tùy ý từng cấu hình.

### Bước 1. Vẽ đường dữ liệu và các danh tính

Ghi lại các thành phần: client, gateway, Pod, database, Kubernetes API, registry, CI/CD và node. Với từng kết nối, hỏi:

- Ai khởi tạo kết nối? Được xác thực bằng gì?
- Hành động nào được cho phép? Quyền có giới hạn theo resource/tenant/namespace?
- Có dữ liệu nhạy cảm hoặc secret nào di chuyển qua?
- Nếu đầu nguồn bị chiếm quyền, đích nào sẽ bị ảnh hưởng?

### Bước 2. Xác minh artifact sẽ được chạy

- Image có digest cụ thể không?
- Base image và dependency có nguồn rõ ràng không?
- Có SBOM, kết quả scan và chính sách xử lý lỗ hổng không?
- Có bằng chứng provenance/chữ ký nếu tổ chức yêu cầu không?
- Ai được push, đổi tag hoặc xóa image trong registry?

### Bước 3. Xác minh quyền và tài nguyên runtime

- Có chạy non-root, drop capabilities, seccomp và chặn nâng quyền không?
- Có sử dụng `privileged`, host namespaces, `hostPath` hoặc runtime socket không?
- Volume nào writable, ai có thể đọc dữ liệu?
- Pod dùng service account nào, token có được mount không?
- Container được giới hạn tài nguyên thế nào, có yêu cầu device hay syscall đặc biệt không?

### Bước 4. Kiểm tra network, dữ liệu và phân đoạn

- Ingress chỉ từ nguồn cần thiết? Egress chỉ đến đích cần thiết?
- CNI có thực thi NetworkPolicy không?
- Liên lạc nhạy cảm có xác thực/mã hóa đúng không?
- DB user có quyền tối thiểu? Secret có luân chuyển/thu hồi được?
- Workload khác mức tin cậy có nằm chung node không? Nếu có, đã đánh giá rủi ro chưa?

### Bước 5. Xác minh node và cụm

- Node/kernel/runtime có nằm trong vòng đời cập nhật không?
- Ai có quyền admin, tạo Pod, sửa RoleBinding hoặc đọc Secret?
- Namespace có Pod Security Admission phù hợp? Chính sách có được kiểm chứng?
- API audit/runtime events có đủ để biết điều gì đã xảy ra?
- Có quy trình cô lập Pod/node và khôi phục không?

**Kết quả mong đợi** là bảng quyết định gồm: rủi ro, asset bị ảnh hưởng, lớp kiểm soát hiện có, lỗ hổng còn lại, chủ sở hữu và bằng chứng kiểm tra. Một danh sách công cụ đã cài không thể thay thế kết quả này.

## 13. Kiểm tra cấu hình bằng các thao tác chỉ đọc

Trên **cluster thử nghiệm**, với tài khoản có quyền xem phù hợp, có thể khảo sát cấu hình:

```bash
# Xem Pod, node, namespace và service account được gán.
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl get serviceaccounts -n orders-secure

# Xem manifest Deployment và NetworkPolicy cụ thể.
kubectl get deployment orders-api -n orders-secure -o yaml
kubectl get networkpolicy -n orders-secure
kubectl describe pod <pod-name> -n orders-secure

# Xem thông tin node để đánh giá phiên bản và runtime.
kubectl describe node <node-name>
```

Trong tình huống điều tra quyền RBAC, với **quyền phù hợp**:

```bash
kubectl get role,rolebinding -n orders-secure
kubectl get clusterrolebinding

# Thử hỏi về quyền danh tính đang đăng nhập.
kubectl auth can-i list secrets -n orders-secure

# Chỉ khi có quyền impersonation được cấp, mới dùng --as để
# kiểm tra một service account cụ thể theo chính sách quản trị.
kubectl auth can-i get secrets -n orders-secure \
  --as=system:serviceaccount:orders-secure:orders-api
```

**Diễn giải cẩn thận:**

- Lệnh `kubectl auth can-i` với `--as` phụ thuộc quyền impersonation của tài khoản gọi; kết quả bị từ chối vì thiếu quyền này không chứng minh service account được mô phỏng không có quyền.
- `kubectl get deployment -o yaml` cho biết trạng thái cấu hình mong muốn; phải đối chiếu Pod thực tế, image digest/container ID và admission policy khi kiểm chứng triển khai.
- `kubectl get networkpolicy` cho biết đối tượng policy hiện có, **không tự chứng minh CNI đang thực thi chúng**. Cần thử lưu lượng có kiểm soát và kiểm tra implementation.
- `kubectl describe node` cung cấp một số thông tin node/kernel/container runtime theo trạng thái báo cáo; kiểm chứng bản vá và kernel đang chạy cần kết hợp inventory/quan sát từ node khi phù hợp.
- Không nên chạy lệnh thay đổi hoặc cô lập workload production chỉ để hoàn thành bài thực hành.

### Bài tập diễn giải kết quả

Giả sử kiểm tra có kết quả:

- Deployment dùng image theo digest.
- Pod có `runAsNonRoot: true` và `seccompProfile: RuntimeDefault`.
- Service account được gán Role chỉ đọc ConfigMap trong namespace.
- Namespace chưa có NetworkPolicy, còn service API có kết nối DB.

**Bạn có thể kết luận gì?** Một số giới hạn artifact/runtime/API đã được áp dụng. **Bạn chưa thể kết luận** ứng dụng chống IDOR, DB credential được giới hạn, network đủ phân đoạn, node đã vá, provenance được xác minh hoặc khả năng phát hiện sự cố đã hoàn chỉnh. Hãy ưu tiên kiểm tra luồng DB và điều kiện truy cập Pod giữa các namespace, đồng thời xác nhận môi trường và threat model.

## 14. Vai trò của các nhóm: trách nhiệm phối hợp, không đùn đẩy

| Nhóm/vai trò | Việc thường phải phụ trách | Minh chứng phối hợp |
|---|---|---|
| **Developer / application owner** | Logic authn/authz, dependency, input, secret usage, logging, nhu cầu quyền tối thiểu | Test bảo mật, threat model, danh sách dependency, manifest nhu cầu |
| **Platform/SRE/Kubernetes owner** | Node/kernel/runtime, admission, RBAC framework, CNI, registry integration, giám sát hạ tầng | Baseline node, chính sách cụm, audit, runbook rolling update |
| **Security/AppSec/DevSecOps** | Tiêu chuẩn, threat modeling, công cụ scan/policy, phân loại rủi ro, hỗ trợ điều tra | Tiêu chí release, policy as code, exception record, báo cáo rủi ro |
| **CI/CD / supply-chain owner** | Runner security, signing/provenance, credential build/push, bản ghi artifact | Build logs, digest, SBOM, attestations, kiểm tra nguồn |
| **Data/IAM owner** | DB roles, secrets, key management, cloud identities, rotation | Danh sách quyền và audit truy cập dữ liệu |
| **Incident response/on-call** | Nhận cảnh báo, xác định phạm vi, bảo toàn chứng cứ, cô lập và phục hồi | Timeline, quyết định xử lý, bằng chứng, postmortem |

Trách nhiệm cụ thể thay đổi theo tổ chức. Với **managed Kubernetes**, nhà cung cấp có thể vận hành một phần control plane hoặc node; đội sử dụng vẫn chịu trách nhiệm đối với workload, danh tính, network, dữ liệu và các cấu hình thuộc phạm vi họ quản lý. Phải đọc đúng mô hình chia sẻ trách nhiệm của nền tảng đang dùng.

## 15. Ứng phó sự cố dựa trên lớp nào đã bị vượt qua

Khi có cảnh báo, hãy mô tả chính xác **điều đã quan sát** và **điều mới chỉ là giả thuyết**.

### 15.1. Từ dấu hiệu đến phạm vi

| Dấu hiệu ban đầu | Phạm vi điều tra ưu tiên | Bằng chứng nên thu thập |
|---|---|---|
| Đăng nhập bất thường/IDOR ở API | Ứng dụng, tài khoản user, dữ liệu truy cập | Access log, audit nghiệp vụ, request ID, permission decisions |
| Shell bất thường trong container | Ứng dụng, container/Pod, secrets và kết nối mạng của Pod | Process tree, runtime events, Pod metadata, image digest, network flows |
| Token service account bị dùng trái phép | Pod gốc, RBAC, tài nguyên API bị truy cập | Kubernetes audit, RoleBindings, token scope, thời gian sử dụng |
| Push image trái phép | CI, registry, credentials, deployments dùng digest đó | Registry audit, CI logs, manifest/digest, signature/provenance |
| Dấu hiệu container escape/node compromise | Node, workload cùng node, host credential, API liên quan | Kernel/runtime logs, node inventory, process/network telemetry, Pod placements |
| Sửa ClusterRoleBinding bất thường | Control plane/IAM, tài khoản thực hiện, ảnh hưởng cụm | API audit, thay đổi RBAC, identities, activity trên tài nguyên |

### 15.2. Quy trình phản ứng có kiểm soát

1. **Xác nhận và phân loại:** Ghi thời gian, tín hiệu, namespace, Pod, container ID, image digest, node, service account và mức ảnh hưởng quan sát được.
2. **Giữ bằng chứng:** Thu log và telemetry, Kubernetes events, bản manifest, RBAC liên quan, audit registry/CI và dấu vết network theo chính sách lưu trữ. Bảo vệ chứng cứ khỏi sửa đổi.
3. **Giảm thiểu lan rộng:** Cân nhắc chặn luồng mạng, tắt tài khoản/credential bị lộ, tạm dừng rollout, cách ly Pod/node theo playbook và yêu cầu tính sẵn sàng.
4. **Đánh giá ranh giới đã vượt:** Từ ứng dụng sang container? Từ container sang node? Từ token sang Kubernetes API? Không mở rộng hoặc thu hẹp phạm vi chỉ dựa vào suy đoán.
5. **Khắc phục nguyên nhân:** Sửa ứng dụng, thu hồi/rotate secrets, rebuild image từ nguồn sạch, cập nhật kernel/runtime, thay node hoặc sửa RBAC/admission/network policy.
6. **Khôi phục và kiểm chứng:** Triển khai artifact tin cậy, xác minh version/digest, quyền và hành vi; tiếp tục giám sát nguy cơ tái diễn.
7. **Hậu kiểm:** Cập nhật test, policy, detection rule, SBOM/inventory và quy trình on-call.

Không nên coi **xóa một Pod** là cách xử lý hoàn chỉnh. Kubernetes có thể tự tạo Pod khác từ cùng image/config rủi ro; credential bị lấy cắp và dữ liệu bị truy cập vẫn cần xử lý riêng.

### 15.3. Khi nào cần nâng phạm vi từ Pod lên node hoặc cụm?

Hãy nâng phạm vi điều tra khi có bằng chứng hay chỉ dấu đáng tin cậy về:

- Truy cập mount/socket/device của host vượt nhu cầu thông thường.
- Khai thác kernel/runtime hoặc tiến trình lạ ở phía node.
- Truy cập credential node/kubelet, các volume dùng chung hoặc workload khác.
- Thao tác API quản lý không tương ứng danh tính/ý định của Pod.
- Cảnh báo xuất hiện trên nhiều node, namespace hoặc control plane.

Đây là tiêu chí xác định **phạm vi cần khảo sát**, không phải kết luận rằng toàn bộ cụm đã bị chiếm.

## 16. Cách ưu tiên đầu tư khi tài nguyên bảo mật có hạn

Các biện pháp nên được sắp xếp theo rủi ro thực tế của workload, nhưng một thứ tự triển khai ban đầu có thể là:

| Giai đoạn | Việc làm đầu tiên | Vì sao có ích |
|---|---|---|
| **1. Hiểu mình đang chạy gì** | Inventory workload/node/image digest, asset và đường dữ liệu | Không thể bảo vệ đầy đủ thành phần chưa biết |
| **2. Đóng những quyền rõ ràng quá rộng** | Bỏ privileged/hostPath/socket không cần, RBAC tối thiểu, tắt token không dùng | Giảm hậu quả khi ứng dụng bị khai thác |
| **3. Bảo vệ artifact và build** | Kiểm soát registry/CI, scan, SBOM, digest và policy nguồn gốc | Giảm nguy cơ mã không tin cậy vào production |
| **4. Bảo vệ node và cụm** | Vá kernel/runtime, admission, NetworkPolicy, baseline OS, account audit | Giảm nguy cơ lan từ Pod ra hạ tầng |
| **5. Đo và phản ứng** | Runtime monitoring, API audit, phân công on-call, diễn tập | Phát hiện nhanh và giảm thời gian/phạm vi sự cố |
| **6. Liên tục cải thiện** | Threat modeling, QA policy, test hồi quy, cập nhật exceptions | Giữ kiểm soát phù hợp khi kiến trúc thay đổi |

Thứ tự không có nghĩa lỗi ứng dụng nghiêm trọng được phép chờ. Nếu có lỗ hổng đang bị khai thác hoặc secret đã lộ, cần xử lý theo mức độ khẩn cấp của sự cố.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Container cô lập tuyệt đối; lỗi ứng dụng không thể ảnh hưởng node.” | Container Linux chia sẻ kernel node; quyền/cấu hình/lỗ hổng quyết định khả năng vượt ranh giới. |
| “Ứng dụng đã được bảo vệ bởi NetworkPolicy nên không cần authorization.” | NetworkPolicy điều khiển luồng network, không biết user nào được đọc dữ liệu nghiệp vụ. |
| “Tạo namespace Kubernetes mới là đủ tách tenant.” | Namespace là phạm vi đối tượng API và policy; không tự tạo kernel riêng hoặc mặc nhiên chặn network. |
| “Image đã quét sạch CVE thì an toàn.” | Quét có giới hạn; không thay thế kiểm tra logic, cấu hình runtime, provenance và node. |
| “Mã hóa TLS thay thế phân quyền.” | TLS bảo vệ kênh truyền và có thể xác thực endpoint; vẫn phải kiểm tra quyền từng thao tác. |
| “Chữ ký image đồng nghĩa image không có malware.” | Chữ ký xác nhận nguồn/tính toàn vẹn theo cơ chế tin cậy, không chứng minh nội dung vô hại. |
| “Non-root xử lý mọi rủi ro container escape.” | Cần phối hợp capabilities, seccomp, MAC, mounts, user namespace, patching. |
| “Không mount service account token là không thể truy cập DB.” | DB dùng danh tính/credential và network riêng; hai quyền thuộc hai hệ thống khác nhau. |
| “Một Pod bị xâm nhập nghĩa là cụm bị xâm nhập.” | Cần bằng chứng đường lan từ Pod tới node/API/tài nguyên khác. |
| “Cập nhật image nghĩa là kernel node cũng được vá.” | Image chủ yếu chứa user space; kernel thực chạy thuộc môi trường node. |
| “Có audit log tức là đã có ứng phó sự cố.” | Cần cảnh báo, người xử lý, playbook, bằng chứng và kiểm tra khắc phục. |

## 18. Bài tập tình huống và đáp án định hướng

### Bài tập 1. Chọn đúng nơi sửa lỗi

Một scanner báo thư viện xử lý ảnh trong image có CVE. Đồng thời inventory phát hiện Linux kernel của một node cũ và service account của Pod có quyền `get secrets` trong mọi namespace.

**Hãy phân loại và đề xuất ba nhánh khắc phục độc lập:**

1. **Thư viện image:** cập nhật dependency/base image nếu cần, rebuild, quét lại, phát hành digest mới, triển khai.
2. **Kernel node:** đánh giá ảnh hưởng theo phiên bản và điều kiện khai thác, vá node/runtime và xác minh kernel thực chạy sau rollout/reboot khi cần.
3. **Quyền Kubernetes API:** thu hẹp Role/ClusterRoleBinding và phạm vi service account, tắt mount token nếu ứng dụng không cần API, kiểm tra audit.

**Thông điệp:** Cùng một workload có thể đồng thời mang rủi ro **ứng dụng/image**, **node** và **cụm**; mỗi loại cần owner và cách xử lý khác nhau.

### Bài tập 2. Phân tích blast radius của RCE

Một Pod `upload-api` bị RCE. Nó chạy non-root, drop capabilities, không mount service account token, không dùng hostPath. Tuy nhiên egress vẫn mở và workload có quyền truy cập DB bằng credential có thể đọc toàn bộ hồ sơ khách hàng.

**Câu hỏi:** Có thể kết luận “không có rủi ro nghiêm trọng” không?

**Đáp án định hướng:** Không. Những giới hạn container/Kubernetes API làm giảm một số đường lan, nhưng **quyền DB và egress** vẫn là đường quan trọng. Cần giới hạn DB role theo nghiệp vụ, kiểm soát network, xác minh truy cập DB, rotate credential nếu bị lộ và sửa lỗi RCE. Phân tích container escape vẫn dựa vào bằng chứng, không chỉ dựa vào thông báo RCE.

### Bài tập 3. So sánh hai cấu hình

| Thuộc tính | Pod A | Pod B |
|---|---|---|
| Image | Từ registry tin cậy, có digest | Image có digest nhưng chưa xác minh nguồn |
| UID | Non-root | Root |
| Capabilities | Drop ALL | Giữ nhiều quyền |
| Service account token | Không tự mount | Tự mount, có quyền rộng |
| Network | Ingress/egress có policy | Mở rộng |
| Node | Kernel được duy trì | Node chưa có bản vá quan trọng |

**Câu hỏi:** Pod A có tuyệt đối an toàn hơn Pod B không?

**Đáp án định hướng:** Pod A có nhiều giới hạn hữu ích hơn theo bảng giả định, nhưng không thể kết luận “tuyệt đối”. Cần biết hành vi code, secret, data privilege, mức phơi bày, lỗ hổng và threat model. Với Pod B, rủi ro dễ thấy là nhiều lớp cùng yếu nên nếu ứng dụng bị chiếm, khả năng gây hậu quả sẽ lớn hơn.

### Bài tập 4. Xác định bằng chứng sau sự cố

Một cảnh báo ghi nhận container `billing-worker` khởi chạy một shell không nằm trong hành vi thường ngày, sau đó truy cập một địa chỉ IP lạ. SRE muốn xóa Pod ngay cho sạch.

**Hãy nêu bốn loại bằng chứng cần bảo toàn và hai việc khắc phục dài hạn.**

**Định hướng:**

- Thu process/runtime event và timestamp.
- Lưu Pod spec, namespace, node, container ID, image digest, danh tính/volumes.
- Lưu network/DNS telemetry, logs ứng dụng và Kubernetes audit phù hợp.
- Kiểm tra secrets/credential, đường truy cập DB và hoạt động liên quan trên node.
- Khắc phục: sửa điểm nhập ban đầu, thu hồi secret bị lộ, phát hành image đã xác minh; cập nhật seccomp/RBAC/network policy và detection phù hợp. Cô lập theo playbook, đồng thời cân nhắc bảo toàn bằng chứng trước thao tác phá hủy.

### Câu hỏi tự kiểm tra

**1. Vì sao một Container Registry an toàn vẫn chưa đảm bảo runtime an toàn?**  
Vì registry bảo vệ việc lưu/phân phối artifact; quyền container, node, mạng, API và logic ứng dụng được quyết định tại các lớp khác.

**2. Điểm khác biệt giữa RBAC Kubernetes và authorization nghiệp vụ là gì?**  
RBAC Kubernetes giới hạn thao tác trên tài nguyên Kubernetes API. Authorization nghiệp vụ quyết định ai được thực hiện hành động với dữ liệu/chức năng của ứng dụng.

**3. Vì sao không nên coi namespace Kubernetes là ranh giới đa thuê bao tuyệt đối?**  
Namespace không tạo kernel riêng và không mặc nhiên cô lập luồng mạng; cần quyền API, network, workload isolation và có thể node/VM riêng theo mức tin cậy.

**4. Khi một Pod bị chiếm quyền, tại sao phải xem service account và network?**  
Vì đây là các đường đi được phép để tiến trình tương tác với Kubernetes API và hệ thống khác; chúng quyết định khả năng di chuyển ngang hoặc lộ dữ liệu.

**5. Quyền sở hữu bản vá ở đâu nếu lỗ hổng thuộc Linux kernel node thay vì thư viện trong image?**  
Tại quy trình cập nhật OS/kernel/node tương ứng, do platform/node owner phối hợp; rebuild image không tự cập nhật kernel đang chạy.

## 19. Thuật ngữ cần nhớ

- **Defense in depth:** Phòng thủ nhiều lớp để một lỗi đơn lẻ khó gây hậu quả lớn.
- **Blast radius:** Phạm vi tác động tiềm năng khi một thành phần bị xâm nhập hoặc gặp sự cố.
- **Threat model:** Mô hình tài sản, chủ thể, đường tấn công, giả định tin cậy và biện pháp giảm thiểu.
- **Image / digest:** Artifact đóng gói phần mềm; digest định danh chính xác nội dung image.
- **SBOM:** Danh mục thành phần phần mềm để theo dõi dependency và hỗ trợ quản trị lỗ hổng.
- **Supply-chain security:** Bảo vệ nguồn, build, kiểm thử, ký, phân phối và triển khai artifact.
- **Least privilege:** Chỉ cấp những quyền thật sự cần cho thao tác cụ thể.
- **Security context:** Cấu hình quyền và đặc tính bảo mật tiến trình/container/Pod.
- **Namespace Linux:** Cơ chế kernel cô lập góc nhìn về tài nguyên.
- **Kubernetes namespace:** Phạm vi tổ chức tài nguyên API, policy và một số quy tắc phân quyền.
- **Service account:** Danh tính Kubernetes gắn với workload để gọi API theo quyền tương ứng.
- **RBAC:** Cơ chế phân quyền dựa trên vai trò cho Kubernetes API.
- **Admission:** Bước kiểm tra/chấp nhận đối tượng trước khi lưu/triển khai theo policy.
- **NetworkPolicy:** Đối tượng mô tả quy tắc network cho Pod, cần dataplane/CNI hỗ trợ thực thi.
- **Container escape:** Vượt ranh giới cô lập dự kiến của container để tương tác với tài nguyên bên ngoài phạm vi cho phép.
- **Runtime monitoring:** Quan sát và phát hiện hành vi container/host bất thường trong thời gian chạy.
- **Control plane / data plane:** Lớp quản lý trạng thái/điều khiển so với lớp thực thi và xử lý lưu lượng/workload.

## 20. Kết nối các lớp thành một nguyên tắc vận hành

Khi thiết kế hoặc review một hệ thống DevSecOps container, hãy hỏi theo trình tự:

1. **Ứng dụng có thể bị tác động ra sao?** Người dùng, input và lỗi logic nào là điểm nhập?
2. **Nếu ứng dụng bị chiếm, tiến trình được phép làm gì?** UID, filesystem, capabilities, seccomp, secret và network như thế nào?
3. **Nếu ranh giới container thất bại, node có được bảo vệ?** Kernel/runtime đã vá, có mount/host privilege nguy hiểm, các workload nào nằm cùng node?
4. **Nếu danh tính hay tài nguyên quản lý bị lạm dụng, cụm giới hạn được gì?** RBAC, admission, network policy, service account, audit và phân vùng tin cậy ra sao?
5. **Mã đang chạy có đúng thứ đã kiểm tra và có thể truy vết không?** SBOM, digest, registry permissions, provenance/signing, CI controls.
6. **Nếu phòng vệ bị vượt qua, ai biết và ai xử lý?** Runtime events, audit logs, owner, playbook, khả năng cô lập và khôi phục từ nguồn sạch.

**Bảo mật ứng dụng** ngăn lỗi nghiệp vụ và đầu vào độc hại. **Bảo mật container** hạn thứ được đóng gói và quyền của tiến trình. **Bảo mật host** giữ an toàn cho nền kernel/runtime dùng chung. **Bảo mật cụm** quyết định quyền điều phối, danh tính, mạng và chính sách giữa workload. Các lớp nối với nhau qua source, image, credential, syscall, mạng và API; vì thế phải được thiết kế, kiểm chứng và quan sát như **một hệ thống thống nhất** trong suốt vòng đời build → phân phối → chạy → ứng phó.

