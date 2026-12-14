# Giới hạn của công cụ quét và cấu hình mặc định

> **Bối cảnh học tập:** Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container phải được xem xét xuyên suốt vòng đời *build → phân phối image → triển khai → vận hành → ứng phó sự cố*. Bài học này tập trung vào hai nguồn gây cảm giác an toàn sai: **kết quả quét “không có phát hiện”** và **các thiết lập mặc định bị mặc nhiên xem là an toàn**.

Một image vượt qua bước quét lỗ hổng vẫn có thể chạy với đặc quyền quá lớn, được cấp token Kubernetes không cần thiết hoặc ghi dữ liệu nhạy cảm vào log. Ngược lại, một image có cảnh báo CVE nghiêm trọng không tự động chứng minh rằng điểm yếu ấy có thể bị khai thác trong ứng dụng đang chạy. Công cụ quét cung cấp **bằng chứng có giới hạn**; quyết định bảo mật còn cần ngữ cảnh triển khai, chính sách và kiểm chứng thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt quét mã nguồn/Dockerfile, quét image và SBOM, quét cấu hình Kubernetes/IaC, kiểm tra registry và giám sát runtime; giải thích phần mù của từng cách tiếp cận.
2. Nhận diện nguy cơ từ các giá trị mặc định về user, Linux capabilities, seccomp, quyền nâng đặc quyền, filesystem, service account, mạng và chính sách admission.
3. Đọc kết quả CVE theo **ngữ cảnh sử dụng thực tế** thay vì chỉ đếm số lượng HIGH/CRITICAL; xác minh trường hợp false positive, false negative và bản vá backport.
4. Thiết kế chuỗi kiểm soát có khả năng kiểm chứng: xác định đúng đối tượng quét, đối chiếu với cấu hình thực chạy, đặt policy gate, xử lý ngoại lệ và quét lại theo thời gian.

## 2. Công cụ quét nhìn thấy gì?

Không tồn tại một lệnh `scan` duy nhất trả lời đầy đủ câu hỏi “workload này có an toàn không?”. Mỗi loại công cụ quan sát một lớp dữ liệu và thường hoạt động tại một thời điểm nhất định.

| Lớp kiểm tra | Ví dụ đối tượng/công cụ | Phát hiện điển hình | Điều **không** thể suy ra chỉ từ kết quả đó |
|---|---|---|---|
| Source, Dockerfile và dependency | SAST, Hadolint, secret scanner, công cụ SCA | Mẫu code đáng ngờ, base image cũ, lệnh build rủi ro, khóa bí mật xuất hiện trong repo, thư viện có CVE | Image cuối cùng thực sự chứa gì, cấu hình Pod có an toàn không, lỗ hổng có đi qua đường thực thi hay không |
| Image và SBOM | Trivy, Grype, Syft | Gói hệ điều hành/ngôn ngữ có thể nhận diện, CVE đã công bố, một số secret hoặc sai cấu hình trong image | Lỗi chưa có CVE, mã độc chưa được nhận diện, quyền của Pod, lưu lượng mạng được phép, hành vi runtime |
| Manifest Kubernetes và IaC | Trivy config, Checkov, Kubescape, kube-linter | `privileged: true`, thiếu `runAsNonRoot`, thiếu giới hạn tài nguyên, cấu hình quyền rộng, một số lỗi NetworkPolicy | Giá trị thực sau Helm/Kustomize/admission mutation, quyền RBAC hiệu lực, khả năng thực thi chính xác trên node |
| Registry và chuỗi cung ứng | Registry policy, xác minh chữ ký/attestation, kiểm tra provenance | Image có được ký/xác minh hay không, tag có bất biến không, quyền push/pull và bằng chứng về nguồn gốc | Phần mềm được ký chắc chắn không có lỗi; một chữ ký hợp lệ không thay thế việc đánh giá nội dung và người ký |
| Runtime và hạ tầng | Audit log, eBPF/Falco, EDR/CNAPP, chính sách kernel, telemetry Kubernetes | Tiến trình bất thường, hành vi file/network, một số dấu hiệu leo thang đặc quyền và truy cập trái phép | Toàn bộ hoạt động không quan sát được, tính vô hại của mọi tiến trình, độ tin cậy tuyệt đối của ảnh chụp từ thời điểm trước |

**Quy tắc đọc báo cáo:** Mỗi kết quả phải đi kèm ít nhất **đối tượng được quét, phiên bản công cụ và cơ sở dữ liệu, thời điểm, kiến trúc/OS, phạm vi scanner và cấu hình kiểm tra**. Báo cáo “0 finding” không có các thông tin đó chưa đủ để ra quyết định.

### Một ví dụ về sai lầm suy luận

Giả sử pipeline quét image `registry.example.org/team/api:1.4` và nhận được “0 CRITICAL”. Khi triển khai, Pod lại khai báo `privileged: true` và mount socket runtime của host. Báo cáo quét thư viện không nói gì về đặc quyền ấy. Nếu chỉ dựa vào màu xanh của pipeline, nhóm vận hành đã dùng bằng chứng ở **lớp image** để kết luận về **lớp runtime**.

Chiều ngược lại cũng cần thận trọng: cảnh báo HIGH đối với một gói hệ điều hành cần được xác minh theo bản phân phối, bản vá, khả năng ứng dụng sử dụng phần mã bị ảnh hưởng và mức phơi lộ. Việc chưa tìm thấy đường khai thác không cho phép bỏ qua cảnh báo; đó là lý do để **điều tra và ghi nhận** thay vì phán đoán.

## 3. Sáu giới hạn quan trọng của quét image và lỗ hổng

### 3.1. Chỉ nhận diện được những thành phần có đủ dấu vết

Công cụ thường xác định gói qua package database, lockfile, metadata, manifest và dấu hiệu trong filesystem. Điều đó tạo ra khoảng trống khi:

- Ứng dụng chứa thư viện **vendored**, mã biên dịch tĩnh, executable tự đóng gói hoặc file được sao chép không còn metadata.
- Các dependency được tải ở thời điểm chạy, nằm trong volume hoặc do hệ thống bên ngoài cung cấp.
- Image tối giản/`distroless` hoặc `scratch` không chứa trình quản lý gói; thiếu metadata không đồng nghĩa không có thành phần dễ tổn thương.
- Ứng dụng đa ngôn ngữ, các bundle JavaScript, plugin hoặc dependency gián tiếp không được công cụ đang dùng hỗ trợ đầy đủ.

**SBOM (Software Bill of Materials)** là danh mục thành phần có thể quan sát, không phải chứng thư rằng mọi byte thực thi đã được định danh. Nên tạo SBOM từ **artifact đã build** và, khi cần, đối chiếu với dependency lockfile và kết quả build. Cần lưu SBOM gắn với **digest image**, vì tag có thể được trỏ sang nội dung khác.

### 3.2. Cơ sở dữ liệu CVE luôn có độ trễ và vùng chưa biết

Scanner đối chiếu thành phần với nguồn advisory mà nó biết tại thời điểm chạy. Lỗ hổng chưa công bố, bản cập nhật advisory chưa đồng bộ hoặc những hệ sinh thái chưa được bao phủ có thể dẫn đến **false negative**. Ngược lại, quá trình khớp tên/phiên bản không chính xác có thể tạo **false positive**.

Một số bản phân phối Linux **backport bản vá** vào phiên bản package có số version nhìn bề ngoài cũ. Nếu chỉ so chuỗi version upstream, người kiểm tra dễ cho rằng vẫn tồn tại CVE. Hãy ưu tiên đối chiếu **advisory và trạng thái sửa lỗi của nhà cung cấp bản phân phối**; đừng tự kết luận dựa trên một số version trơ trọi.

Khi dùng cơ sở dữ liệu offline, kết quả còn phụ thuộc vào ngày đồng bộ dữ liệu. Scan đã xanh tuần trước có thể phát hiện CVE mới hôm nay dù digest image không đổi.

### 3.3. Mức độ nghiêm trọng khác với rủi ro trong môi trường thực

CVSS mô tả **mức độ nghiêm trọng theo đặc tính lỗ hổng**; đây không phải phép đo trực tiếp xác suất bị khai thác trong hệ thống của bạn. Khi phân loại ưu tiên, cần trả lời:

- Thành phần dễ tổn thương có thực sự nằm trong **image được triển khai** và đường thực thi liên quan không?
- Workload có nhận dữ liệu không tin cậy, phơi lộ Internet hoặc được truy cập từ mạng ít tin cậy không?
- Có thông tin **bị khai thác ngoài thực tế** (ví dụ CISA KEV), tín hiệu dự báo (ví dụ EPSS) hoặc exploit công khai đáng tin cậy không?
- Nếu bị khai thác, ảnh hưởng đến bí mật, dữ liệu, danh tính workload và quyền trong cluster đến mức nào?
- Có phiên bản đã vá, biện pháp ngăn chặn tạm thời và cách kiểm chứng hiệu lực của chúng không?

**Reachability analysis** có thể giúp hạ độ ưu tiên một cảnh báo khi đoạn mã không được gọi, nhưng phân tích tĩnh có thể bỏ sót reflection, dynamic loading và luồng gọi qua plugin. “Không chứng minh được reachable” cũng không đồng nghĩa “không thể reachable”.

### 3.4. Quét trước khi deploy không biết Pod sẽ chạy như thế nào

Image là một phần của workload. Kubernetes có thể cấp thêm Linux capabilities, mount `hostPath`, service account token, volume chứa secret, quyền truy cập API và các cổng kết nối mà scanner image không thấy. Admission controller hoặc operator còn có thể **thêm/sửa** Pod sau khi manifest được commit.

Vì vậy cần phân biệt ba bằng chứng: **manifest trong Git**, **manifest đã render/admit** và **đối tượng đang chạy**. Kết quả của ba lớp có thể khác nhau.

### 3.5. Secret scanner không thể bảo đảm không có lộ lọt bí mật

Secret scanner thường dựa vào pattern và entropy. Nó có thể báo nhầm token giả dùng trong test và có thể bỏ sót secret bị mã hóa, chia nhỏ, sinh ở runtime hoặc được truyền từ hệ thống bên ngoài. Một kết quả âm tính không thay thế cho:

- Không đưa secret vào Dockerfile `ARG`/`ENV`, layer, build log hoặc image history.
- Cấp phát secret bằng cơ chế phù hợp, giới hạn quyền đọc, vòng đời và thời gian tồn tại.
- Kiểm tra log, file tạm, biến môi trường, crash dump và quyền của danh tính workload.
- Thu hồi/luân chuyển secret nếu đã lộ; chỉ xóa chuỗi khỏi commit gần nhất là chưa đủ.

### 3.6. Một lần quét không đánh giá được hành vi và sự thay đổi

Scanner chủ yếu đưa ra ảnh chụp của một artifact. Nó không tự chứng minh rằng tiến trình không đào tiền mã hóa, không gọi ra mạng lạ, không nạp plugin độc hại hoặc không bị cấu hình lại sau deploy. Runtime detection cũng có vùng mù: nguồn telemetry có thể thiếu, bị mất sự kiện hoặc không có mô hình nhận diện thích hợp.

Do đó cần **quét lại** khi có advisory mới, khi thay base image/dependency, và theo chu kỳ đối với các digest đang triển khai; đồng thời thu thập tín hiệu runtime và có quy trình xử lý cảnh báo.

## 4. Cấu hình mặc định: điểm xuất phát, không phải chính sách an toàn

“Mặc định” là kết quả của nhiều lớp: Dockerfile/base image, Docker/container runtime, kubelet, cấu hình cluster, namespace policy, admission và chart/operator. Các giá trị có thể khác nhau theo phiên bản và môi trường. Bảng dưới đây mô tả **nguy cơ khi không khai báo rõ yêu cầu bảo mật**, không khẳng định tất cả hệ thống đều có cùng giá trị mặc định.

| Thiết lập | Khi không khai báo hoặc mặc nhiên tin mặc định | Cách thể hiện chủ đích an toàn |
|---|---|---|
| `USER` trong image | Nếu base image chưa đặt `USER`, tiến trình thường chạy với UID 0 trong container. UID 0 không tự đồng nghĩa quyền root trên host nhưng làm tăng hậu quả khi kết hợp cấu hình yếu. | Đặt UID/GID không đặc quyền; kiểm tra quyền file, cổng và thư mục cần ghi. |
| `allowPrivilegeEscalation` | Nếu không đặt `false`, không thể coi đặc quyền leo thang đã bị ngăn; một số chế độ đặc quyền có thể khiến giá trị luôn có hiệu lực như `true`. | `allowPrivilegeEscalation: false` ở container, đồng thời kiểm tra privileged/capabilities và kernel. |
| `privileged` và Linux capabilities | `privileged` thường là `false`, nhưng tiến trình vẫn có thể được cấp một tập capability mặc định; không phải mọi capability đều cần cho ứng dụng. | Duy trì `privileged: false`, `capabilities.drop: ["ALL"]`, chỉ thêm lại capability đã chứng minh cần. |
| `seccompProfile` | Nếu Pod không chỉ rõ profile, hành vi phụ thuộc runtime và cấu hình `SeccompDefault` của kubelet; không thể suy ra chắc chắn đang áp dụng `RuntimeDefault`. | Khai báo `seccompProfile.type: RuntimeDefault` (hoặc profile localhost được quản trị); kiểm tra hỗ trợ ở node. |
| `readOnlyRootFilesystem` | Root filesystem thường có thể ghi nếu không đặt `true`; mã bị chiếm quyền có thể ghi thêm nội dung trong vùng đó. | Đặt `readOnlyRootFilesystem: true`; cấp các mount ghi riêng ở vị trí thực sự cần thiết. |
| `runAsNonRoot` | Không chỉ rõ thì Kubernetes không áp đặt yêu cầu chạy với UID khác 0 từ chính field này. | `runAsNonRoot: true` và UID/GID phù hợp; kiểm chứng image thực sự chạy được. |
| Service account token | Pod có thể tự động được mount token của service account, kể cả khi ứng dụng không cần gọi Kubernetes API. | `automountServiceAccountToken: false` nếu không cần; nếu cần, dùng danh tính/RBAC tối thiểu. |
| NetworkPolicy | Khi không có policy cô lập phù hợp, Pod thường được phép nhận/gửi lưu lượng theo mô hình mặc định của Kubernetes; việc thực thi policy phụ thuộc CNI. | Thiết lập chính sách ingress/egress theo nhu cầu và xác minh CNI thực thi. |
| Pod Security Admission | Không nên giả định namespace tự động áp mức `restricted`; cấu hình thực tế phụ thuộc nhãn namespace và admission settings. | Thiết lập, kiểm chứng và giám sát mức `enforce`/`audit`/`warn` thích hợp. |
| Image tag và registry | Tag là tên có thể đổi đích nếu registry không chặn; “private” chỉ giới hạn truy cập, không chứng minh nội dung đáng tin. | Triển khai theo digest, xác minh nguồn gốc/chữ ký theo policy và giới hạn quyền push. |

**Lưu ý kỹ thuật:** Docker Engine thường cung cấp **default seccomp profile** khi chạy container theo cấu hình thông thường; điều đó không có nghĩa mọi Pod Kubernetes, runtime hoặc cluster tự có cùng profile. Để đánh giá một workload, hãy kiểm tra **môi trường thực thi cụ thể** thay vì suy đoán từ hành vi của máy phát triển.

### 4.1. “Chạy non-root” giải quyết được gì và chưa giải quyết được gì?

Chạy bằng UID không đặc quyền giảm quyền truy cập bên trong container, nhưng không tự hạn chế network egress, quyền API của service account, capability được bổ sung hoặc dữ liệu trên volume được mount. Một Pod có UID 10001 vẫn có thể gây thiệt hại nếu được cấp token có quyền sửa Secret toàn namespace. Bảo vệ hiệu quả cần **nhiều lớp giới hạn độc lập**.

### 4.2. “Filesystem chỉ đọc” có nghĩa tuyệt đối không thể ghi?

Không. `readOnlyRootFilesystem: true` làm phần root filesystem của container không thể ghi, nhưng ứng dụng vẫn có thể ghi vào volume hoặc mount được cấp quyền, chẳng hạn `emptyDir` ở `/tmp`. Nó cũng không ngăn yêu cầu mạng và hành vi độc hại chỉ cần bộ nhớ. Thiết kế cần định danh rõ thư mục ghi hợp lệ, giới hạn dung lượng/quyền và tránh mount path nhạy cảm từ host.

### 4.3. “Không thấy cờ nguy hiểm trong YAML” đã đủ chưa?

Chưa. YAML có thể là template Helm chưa được render, overlay Kustomize chưa được ghép, hoặc chỉ là Deployment được operator sửa ở runtime. Một field không xuất hiện cũng có thể được default theo API, admission, runtime. Cần kiểm tra **bản manifest thực được áp dụng**, namespace policy và Pod đã tạo, đồng thời xem xét cấu hình phía node/cluster khi phù hợp.

## 5. Quy trình đánh giá bằng chứng qua từng lớp

~~~mermaid
flowchart LR
    A["Source + Dockerfile"] --> B["Build image"]
    B --> C["Digest + SBOM"]
    C --> D["Quét CVE / secrets"]
    D --> E["Registry + nguồn gốc"]
    E --> F["Render cấu hình + policy"]
    F --> G["Admission / deploy"]
    G --> H["Xác minh Pod thực chạy"]
    H --> I["Runtime telemetry"]
    I --> J["Triage / vá / quét lại"]
    J -. "Cập nhật" .-> A
~~~

Sơ đồ là **chuỗi bằng chứng**, không phải lời hứa rằng mỗi giai đoạn phải có một sản phẩm khác nhau. Với mỗi mốc, xác định:

1. **Đúng artifact:** Image được quét có cùng digest với image chạy hay không? Với image đa kiến trúc, đã xem xét manifest/platform thực tế của node chưa?
2. **Đúng phạm vi:** Đã bật loại scanner cần thiết (vulnerability, secret, misconfiguration...) chưa? Trình quét có hỗ trợ hệ điều hành/ngôn ngữ/định dạng hiện dùng không?
3. **Đủ mới:** Tool, policy và nguồn advisory có cập nhật? Kết quả được sinh vào lúc nào?
4. **Có khả năng tái hiện:** Lưu digest, SBOM, phiên bản tool, command/config và báo cáo gốc; tránh chỉ lưu ảnh chụp số lượng finding.
5. **Đối chiếu runtime:** Bản render cuối, Pod securityContext, RBAC, admission policy, node runtime và lưu lượng mạng có khớp giả định bảo mật không?
6. **Có người chịu trách nhiệm:** Finding được gán owner, thời hạn xử lý, tiêu chí chấp nhận rủi ro và điều kiện quét lại hay chưa?

### Ghi nhận phạm vi quét thay vì chỉ ghi PASS/FAIL

Ví dụ metadata tối thiểu của một lần scan:

~~~yaml
artifact: registry.example.org/team/api@sha256:<digest-thuc-te>
platform: linux/amd64
scanner: trivy
scanner_version: "<phien-ban-da-chay>"
database_updated_at: "<thoi-diem-thuc-te>"
scanners_enabled: [vuln, secret]
scanned_at: "<thoi-diem-thuc-te>"
policy_version: "<ma-commit-hoac-version>"
result: "<duong-dan-bao-cao-json>"
~~~

Đây là **ví dụ trường dữ liệu lưu vết**, không phải định dạng đầu ra chính thức bắt buộc của Trivy. Dùng timestamp, phiên bản và digest lấy từ quá trình chạy thật; không điền bằng suy đoán.

## 6. Thực hành: cùng một workload, các phép quét trả lời những câu hỏi khác nhau

Giả sử nhóm có một ứng dụng HTTP Python đơn giản, đã chuẩn bị `app.py`, `requirements.txt` và file manifest Kubernetes. Ví dụ dưới đây minh họa cách tách bằng chứng; điều kiện trước là đã cài Docker, Trivy, Syft và Grype khi chạy các lệnh tương ứng. Giao diện CLI có thể thay đổi theo phiên bản, vì vậy nên đối chiếu `--help` của phiên bản trong môi trường thực hành.

### Bước 1 — Xem một Dockerfile có các thiếu sót thường gặp

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8080
CMD ["python", "app.py"]
~~~

Không thể khẳng định image này **có** CVE chỉ bằng cách nhìn Dockerfile. Tuy nhiên, ta thấy các vấn đề cần kiểm tra:

- Base image gắn với **tag** có thể thay đổi, chưa được pin theo digest.
- Không có `USER`; nếu base image không đổi user, ứng dụng chạy bằng UID 0.
- `COPY . .` có thể đưa nhầm file nhạy cảm hoặc artifact build vào image khi `.dockerignore` không đủ chặt.
- `pip install` phụ thuộc vào nội dung dependency file; thiếu version/hash lock làm giảm khả năng tái lập build.
- `EXPOSE 8080` chỉ là thông tin mô tả; **không** tự buộc ứng dụng phải lắng nghe cổng ấy và không tạo chính sách mạng.

Một bản cải thiện mẫu:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 app.py ./

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

Ví dụ này chỉ xử lý **một số** nguy cơ trong giai đoạn build và quyền runtime. Khi áp dụng thật, cần dùng dependency lock phù hợp (có thể kèm hash), chọn base image có nguồn gốc đáng tin và **pin digest đã kiểm chứng**. Việc thay tag thành digest không tự động cập nhật bản vá; phải có quy trình theo dõi và chủ động thay digest khi cần.

### Bước 2 — Build và quét image

~~~bash
docker build -t demo-api:lab .
mkdir -p reports

trivy image --scanners vuln,secret \
  --format json --output reports/image.json demo-api:lab

syft demo-api:lab -o cyclonedx-json=reports/sbom.cdx.json
grype sbom:reports/sbom.cdx.json
~~~

Hai công cụ phát hiện lỗ hổng có thể đưa ra số lượng finding khác nhau do nguồn advisory, cách định danh package và logic đối sánh. **Không** cộng các số đó thành “tổng số lỗ hổng chắc chắn có”; hãy đối chiếu theo package, CVE/advisory, distro, version và evidence.

Khi đưa image lên registry, nên quét **digest sẽ triển khai** thay vì chỉ tag cục bộ; nếu image đa nền tảng, cần xem xét biến thể kiến trúc thực sự chạy. SBOM được tạo ở bước này phản ánh những thành phần mà Syft xác định được trong image, không chứng minh rằng thành phần nào cũng đã được nhận diện.

### Bước 3 — Quét cấu hình chưa đồng nghĩa đã kiểm tra cấu hình hiệu lực

Một đoạn Pod **chỉ dùng để quét tĩnh, không triển khai**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scan-only
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        privileged: true
~~~

Quét đoạn trên bằng trình quét cấu hình có thể phát hiện `privileged: true` dù image chứa ít hoặc không có cảnh báo CVE. Lưu thành `k8s/scan-only.yaml` và chạy:

~~~bash
trivy config --format json \
  --output reports/config.json k8s/scan-only.yaml
~~~

Không nên áp dụng file thử nghiệm có đặc quyền cao này lên cluster dùng chung. Mục tiêu là quan sát sự khác biệt giữa **kiểm tra thành phần phần mềm** và **kiểm tra đặc quyền do cấu hình cấp**.

### Bước 4 — Đọc một Pod đã khai báo chính sách giảm đặc quyền

Ví dụ sau là mẫu để thảo luận/chỉnh cho ứng dụng thực; `<digest-thuc-te>` cần được thay bằng digest hợp lệ trước khi deploy:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-api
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
      image: registry.example.org/team/demo-api@sha256:<digest-thuc-te>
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
~~~

**Giải thích những gì mẫu này đạt được:**

- UID/GID 10001 và `runAsNonRoot` loại bỏ đường chạy bình thường dưới UID 0, nếu image và runtime tương thích.
- `allowPrivilegeEscalation: false`, `privileged: false` và bỏ toàn bộ capability mặc định tạo giới hạn rõ ràng hơn.
- `RuntimeDefault` yêu cầu profile seccomp do runtime cung cấp; không tự tương đương một danh sách syscall tùy chỉnh đã được kiểm toán.
- Root filesystem chỉ đọc, nhưng `/tmp` là `emptyDir` có thể ghi; nếu ứng dụng cần ghi ở nơi khác, phải thiết kế riêng thay vì bỏ hết giới hạn.
- Không tự mount service account token vì ví dụ không cần gọi Kubernetes API; với ứng dụng có nhu cầu thật, phải thay bằng danh tính và RBAC có phạm vi tối thiểu.
- Resource request/limit giúp điều tiết tài nguyên; nó **không** thay thế chính sách quyền hay kiểm soát lỗ hổng.

**Điều mẫu chưa giải quyết:** NetworkPolicy, quyền truy cập registry, image signature/provenance, chính sách admission, secret management, log và giám sát runtime. Cũng cần kiểm tra ứng dụng có thật sự chạy được với quyền và filesystem này, kể cả khi các scanner cho kết quả xanh.

### Bước 5 — Đối chiếu cấu hình thực chạy (khi có cluster thử nghiệm)

Sau khi thay digest hợp lệ, kiểm tra quyền và dùng môi trường thử nghiệm để triển khai, có thể xem tài nguyên được API server lưu:

~~~bash
kubectl get pod demo-api -o yaml
kubectl describe pod demo-api
~~~

Đọc kỹ `spec.securityContext`, `spec.containers[].securityContext`, `serviceAccountName`, thông tin image/digest và sự kiện từ admission/runtime. Lưu ý: đối tượng API không nhất thiết phản ánh **toàn bộ** cấu hình kernel, CNI hoặc process thực tế. Đối chiếu thêm với cấu hình node/runtime và telemetry khi cần. Nếu Pod không khởi động do quyền file, hãy sửa thiết kế quyền/mount thay vì tự động bật `privileged`.

## 7. Phân loại và xử lý finding có thể kiểm toán

Không dùng duy nhất “HIGH/CRITICAL” làm thứ tự sửa lỗi. Một quy trình triage thực tiễn có thể theo các bước:

1. **Xác minh danh tính:** CVE/advisory nào, package nào, OS/distro và version nào, nằm trong image/digest nào, scanner lấy bằng chứng từ đâu?
2. **Xác minh trạng thái bản vá:** Nhà cung cấp distro đã backport chưa? Có bản vá trong base image/dependency mới không? Có thông báo “not affected” hoặc VEX với bằng chứng đáng tin không?
3. **Ước lượng nguy cơ khai thác:** Workload có exposed, code path reachable, quyền nhạy cảm, dữ liệu quan trọng hoặc lối truy cập gián tiếp không? Tín hiệu KEV/EPSS có làm thay đổi ưu tiên không?
4. **Chọn biện pháp:** Cập nhật image/dependency, loại bỏ package không cần, thu hẹp mạng/RBAC/capabilities, dùng biện pháp tạm thời có thể kiểm chứng hoặc cô lập workload.
5. **Kiểm chứng sau sửa:** Build lại, tạo digest mới, quét lại, đối chiếu manifest và kiểm tra chức năng để bảo đảm biện pháp bảo mật không phá vỡ ứng dụng.
6. **Lưu quyết định:** Owner, hạn xử lý, lý do, bằng chứng, biện pháp bù trừ, ngày rà soát lại. Ngoại lệ phải có thời hạn và phạm vi cụ thể.

| Tình huống | Kết luận vội dễ mắc | Cách xử lý có căn cứ |
|---|---|---|
| Image scan báo HIGH trên thư viện OS | “Chắc chắn khai thác được” hoặc “chỉ là false positive” | Đối chiếu advisory của distro, bản vá backport, phạm vi ảnh hưởng và đường sử dụng |
| Báo cáo không có CVE nhưng Pod `privileged: true` | “Đã đạt chuẩn vì số CVE bằng 0” | Kiểm tra manifest/admission; loại bỏ đặc quyền và chứng minh ứng dụng vẫn hoạt động |
| Secret scanner không tìm thấy token | “Secret hoàn toàn an toàn” | Rà build log/layer, secret cấp ở runtime, RBAC, thời hạn token và cơ chế rotation |
| Tag `:latest` được quét một lần | “Deployment luôn dùng image mới và đã quét” | Lưu và xác minh digest đang triển khai; quét lại khi digest hoặc advisory thay đổi |
| Scanner khác nhau cho số finding khác nhau | “Chọn tool ít cảnh báo nhất” | So khớp evidence và nguồn advisory; xác định khoảng trống bao phủ |
| Workload `runAsNonRoot` nhưng có quyền gọi API mạnh | “Không thể leo thang quyền” | Đánh giá service account, RBAC và đường lấy secret/điều khiển workload khác |

### False positive, false negative và ngoại lệ

- **False positive:** Scanner gán lỗ hổng cho thành phần không bị ảnh hưởng, hoặc một check IaC hiểu thiếu bối cảnh. Cần bằng chứng kỹ thuật trước khi triệt cảnh báo.
- **False negative:** Thành phần hoặc hành vi rủi ro có thật nhưng công cụ không nhận diện. Đổi scanner hoặc quét lại không bảo đảm tìm ra mọi lỗi; cần review cấu hình, thử nghiệm, giám sát và threat modeling.
- **Ngoại lệ chấp nhận rủi ro:** Không tương đương false positive. Lỗ hổng có thể có thật nhưng chưa thể vá; khi ấy phải có chủ sở hữu, ảnh hưởng, biện pháp bù trừ và ngày hết hạn ngoại lệ.
- **VEX (Vulnerability Exploitability eXchange):** Có thể diễn đạt trạng thái bị ảnh hưởng/không bị ảnh hưởng và lý do cho một sản phẩm cụ thể. VEX hữu ích để triage khi có nguồn xác thực và phạm vi rõ; không nên coi mọi tuyên bố “not affected” là đúng mặc định.

## 8. Đưa kết quả quét vào CI/CD mà không tạo cảm giác an toàn giả

Policy gate nên kiểm tra những điều **đo được và có hành động đi kèm**. Ví dụ:

~~~bash
trivy image --scanners vuln \
  --severity HIGH,CRITICAL --exit-code 1 demo-api:lab
~~~

Trong ví dụ, exit code khác 0 có thể chặn bước pipeline khi finding thuộc mức đã chọn; đây chỉ là **một điều kiện của policy**, không phải tuyên bố image an toàn nếu lệnh thoát 0. Cũng cần kiểm tra scanner có chạy thành công không: lỗi tải DB, timeout hoặc không truy cập được registry **không được biến thành trạng thái PASS**.

Một cách thiết kế gate theo lớp:

| Thời điểm | Gate / bằng chứng gợi ý | Lỗi thiết kế nên tránh |
|---|---|---|
| Pull request | Lint Dockerfile, secret scan, SCA và policy IaC | Chỉ chạy trên nhánh chính, bỏ qua file cấu hình được generate |
| Build | SBOM và scan artifact với digest, kiểm tra dependency lock | Quét một tag cũ trong khi deploy digest khác |
| Push registry | Xác minh danh tính người push, chữ ký/attestation và policy lưu trữ | Coi image private hoặc có chữ ký là an toàn tuyệt đối |
| Deploy/admission | Policy bảo đảm Pod không privileged, quyền tối thiểu, nguồn image được phép | Chỉ quét YAML nguồn mà bỏ qua bản render và admission mutation |
| Vận hành | Quét lại digest đang chạy, giám sát process/network, alert và incident response | Cho rằng PASS lúc build vẫn còn nguyên giá trị nhiều tháng sau |

Khi lập chính sách chặn release, nên phân loại theo **mức phơi lộ, khả năng sửa lỗi và rủi ro thực tế**, không chỉ theo một ngưỡng CVSS. Nếu có ngoại lệ, phạm vi phải gắn với **CVE/advisory + package + digest/workload + thời hạn**, được phê duyệt và rà soát. Tránh ignore toàn bộ HIGH, tắt scanner mặc định hoặc cho phép pipeline tiếp tục trong mọi trường hợp scanner bị lỗi.

## 9. Ba tình huống tư duy thường gặp

**Tình huống A — “Quét sạch, cấu hình mở”:** Image báo 0 CVE nhưng Deployment sử dụng host network, hostPath nhạy cảm và service account có quyền sửa Deployment. Hành động phù hợp là **đánh giá cấu hình runtime/RBAC/host access**, sửa quyền, bổ sung policy admission và kiểm chứng lại; chạy thêm một scanner CVE không giải quyết vấn đề chính.

**Tình huống B — “CRITICAL nhưng chưa có bản vá”:** Một advisory có CVSS cao, không có fixed version cho distro đang dùng. Nhóm cần xác định component và đường bị ảnh hưởng, kiểm tra có khai thác ngoài thực tế không, giảm exposed surface, kiểm soát network và secret, mở ticket có owner cùng hạn rà soát. “Không có fix” không phải cơ sở để xóa finding.

**Tình huống C — “Manifest xanh, Pod khác kỳ vọng”:** Quét file Helm template trong repo không phát hiện lỗi, nhưng chart value ở production bật `privileged`. Bước đúng là render chart với **giá trị triển khai thực**, quét lại artifact đã render, so với đối tượng API và dùng admission policy để chặn sự sai lệch có thể kiểm soát.

Ba trường hợp cho thấy câu hỏi cần đặt là **“bằng chứng này kết luận được điều gì, với những giả định nào?”**.

## 10. Checklist kiểm tra trước khi công nhận một báo cáo “đạt”

- [ ] Xác định image **theo digest**, platform/kiến trúc và workload đang dùng image ấy.
- [ ] Ghi phiên bản scanner, nguồn advisory, thời gian quét, cờ cấu hình, tình trạng DB và **trạng thái thực thi thành công** của scanner.
- [ ] Kiểm tra phạm vi quét (OS package, language dependency, file, secret, config); ghi rõ phần chưa được hỗ trợ.
- [ ] So kết quả với SBOM/lockfile, xem xét thư viện tĩnh, vendored, dependency gián tiếp hoặc thành phần bổ sung ở runtime.
- [ ] Đối chiếu cảnh báo CVE với vendor advisory, bản vá backport, reachability, KEV/EPSS khi phù hợp và quyền của workload.
- [ ] Kiểm tra Dockerfile/base image, người dùng runtime, đặc quyền, capabilities, seccomp, filesystem, mount và service account.
- [ ] Quét bản manifest **đã render** và xác minh admission, namespace policy, RBAC, NetworkPolicy/CNI cùng Pod đang chạy.
- [ ] Xác minh quy tắc bảo vệ registry, nguồn gốc artifact và quyền push/pull; không dựa vào tag có thể thay đổi.
- [ ] Lưu báo cáo và quyết định triage; mọi ngoại lệ có owner, biện pháp giảm thiểu và hạn xem xét lại.
- [ ] Có kế hoạch cập nhật, quét lại image đã triển khai, phát hiện bất thường runtime và ứng phó sự cố.

## 11. Điểm cần ghi nhớ

**“Không phát hiện” khác “không tồn tại”.** Scanner chỉ quan sát các đối tượng, định dạng và dữ liệu nó hỗ trợ vào một thời điểm. Cấu hình mặc định cũng chỉ là trạng thái ban đầu, có thể khác nhau giữa môi trường phát triển, cluster và runtime. Trong bảo mật container, báo cáo quét có giá trị khi được kết nối với **digest chính xác, manifest thực, quyền hiệu lực, tín hiệu vận hành và quyết định xử lý có trách nhiệm**.

Đây là nền tảng để tiếp tục nghiên cứu hardening image, SBOM, bảo vệ registry, chính sách Pod/Kubernetes, quản lý secret, giám sát runtime và quy trình ứng phó sự cố ở các bài chuyên sâu của mô-đun.

## Tài liệu tham khảo để đối chiếu khi thực hành

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): mô hình rủi ro và hướng dẫn bảo mật container.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các mức `privileged`, `baseline` và `restricted`.
- [Kubernetes — Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): cách khai báo và kiểm tra seccomp ở workload.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): mô hình cô lập mạng và yêu cầu với CNI.
- [Docker Engine Security](https://docs.docker.com/engine/security/): kiến thức nền về quyền và cô lập container.
- [Trivy Documentation](https://trivy.dev/latest/docs/), [Syft](https://github.com/anchore/syft), [Grype](https://github.com/anchore/grype): phạm vi scanner và cú pháp thực hành theo phiên bản.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) và [FIRST EPSS](https://www.first.org/epss/): tín hiệu bổ sung để ưu tiên xử lý CVE.
