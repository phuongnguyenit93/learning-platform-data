# Isolate high-risk parser: cô lập trình phân tích dữ liệu nguy cơ cao

## 1. “Isolate high-risk parser” giải quyết vấn đề gì?

**Isolate high-risk parser** là một nguyên tắc kiến trúc: khi ứng dụng phải diễn giải dữ liệu **không tin cậy, phức tạp hoặc có khả năng kích hoạt hành vi ngoài ý định**, hãy đưa việc phân tích đó vào **môi trường thực thi riêng, ít quyền và có ngân sách tài nguyên**, thay vì chạy trực tiếp trong tiến trình API hay service đang nắm dữ liệu, thông tin xác thực và kết nối sản xuất.

Bài thuộc chương **Architecture** trong mô-đun **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Mô-đun xem xét injection khi dữ liệu không tin cậy bị hiểu thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ bằng parameterization, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. **Cô lập parser** là một lớp *containment* quan trọng khi đầu vào đi vào XML, PDF, archive, media, office formats, serialization frameworks, template compilers hoặc những thư viện native có lịch sử lỗi memory safety.

Ví dụ: một service cho phép khách hàng upload PDF để lấy metadata. Nếu web API chạy PDF decoder native ngay trong cùng process với database credentials, network access và quyền đọc secrets, một parser bug có thể ảnh hưởng toàn bộ API. Thiết kế tốt hơn là API lưu dữ liệu **chưa tin cậy**, giao job cho worker không có credentials nhạy cảm, không có egress tùy ý, có quota CPU/memory và chỉ trả về **metadata được xác thực**.

**Điều quan trọng:** sandbox không làm parser hết lỗi. Mục đích là **giảm khả năng bug của parser lan thành compromise** và giúp giới hạn tác động; vẫn cần cập nhật thư viện, hardening parser settings, validation, authorization và output handling.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vì sao parser của PDF/XML/ZIP/media/template/deserialization có nguy cơ cao.
2. Vẽ luồng **ingress → quarantine → queue → isolated worker → output validation → business service**.
3. Chọn mức cô lập phù hợp: process, OS sandbox, container, microVM hoặc máy riêng.
4. Thiết kế input/output contracts tránh shell injection, path traversal, SSRF và **confused deputy**.
5. Đặt chính sách filesystem, network, identity, syscall, capabilities, memory, CPU và deadline.
6. Xác định khác biệt giữa **parser hardening** và **runtime isolation**.
7. Áp dụng mẫu Kubernetes Job và NetworkPolicy như một cấu hình phòng vệ **có điều kiện**.
8. Tổ chức worker lifecycle, cancellation, retry/idempotency và cleanup.
9. Kiểm thử với canary và dữ liệu giả để chứng minh **không có side effects ngoài policy**.
10. Giám sát hiệu năng, lỗi, escape attempts, version drift và triển khai lại một cách có kiểm soát.

## 2. Vì sao parser là một điểm rủi ro đặc biệt?

Một parser thường nhận bytes từ nguồn ngoài rồi diễn giải một **ngôn ngữ dữ liệu có grammar**, có thể bao gồm reference, recursion, compression, plugin hoặc runtime extensions. Ranh giới này khác xử lý text thuần túy.

| Parser/format | Ví dụ tính năng phức tạp | Rủi ro phải đánh giá |
| --- | --- | --- |
| XML/SOAP/SAML | DTD, entities, XInclude, XSLT, schema | XXE, SSRF, file read, DoS, signature ambiguity |
| PDF | Objects, embedded streams, fonts, scripts, images | Memory corruption, resource DoS, outbound resources tùy renderer |
| Archive ZIP/TAR | Nested files, symlinks, paths, compression | Zip Slip, decompression bomb, quota bypass |
| Image/video/audio | Codecs, metadata, native decoder | RCE/memory safety, CPU/memory exhaustion |
| Office-like documents | Embedded resources, macros, XML/ZIP | External links, parser bugs, unsafe conversions |
| YAML/object serialization | Custom tags, constructors, gadget chains | Unsafe deserialization hoặc object construction |
| Templates | Dynamic compilation, include, custom functions | SSTI, file/resource access |
| Regex/expression engine | Complex expressions, recursive backtracking | ReDoS hoặc expression evaluation |
| Markdown/HTML/SVG | HTML parsing, links, URLs, plugins | XSS, external resource loads, sandbox escapes |
| AI document ingestion | Embedded instructions và tool output | Prompt injection ở agent; cần tool boundary riêng |

**Không phải mọi parser của những format trên đều dễ khai thác hoặc tự hỗ trợ mọi tính năng.** Threat model phụ thuộc thư viện, phiên bản, cấu hình, API được gọi và nội dung có thể được attacker điều khiển.

### Ba lớp lỗi khác nhau

- **Parser implementation bug:** out-of-bounds, use-after-free, integer overflow hoặc panic.
- **Parser feature abuse:** external entity resolution, schema fetch, include, template execution hoặc decompression.
- **Application integration bug:** dùng filename làm path, dùng extracted text làm HTML source, dùng parser output để quyết định auth hoặc đưa user value vào shell/SQL.

Cô lập process giúp giới hạn tác động của lớp thứ nhất và một phần lớp thứ hai. **Lớp thứ ba vẫn phải được sửa ở application boundary**.

## 3. Xác định tài sản và mức quyền cần bảo vệ

```mermaid
flowchart TD
  A["Client / third-party upload"] --> B["Ingress auth + bounded raw bytes"]
  B --> C["Quarantine store: opaque ID + no execution"]
  C --> D["Durable queue: job ID, policy version"]
  D --> E["Isolated parser worker"]
  E --> F["Typed, size-bounded parse result"]
  F --> G["Trusted result validator"]
  G --> H["Authorization + business mapping"]
  H --> I["DB / API response / UI safe sink"]
  E -.-> J["No default network egress"]
  E -.-> K["No DB credentials / cloud tokens"]
  E -.-> L["Ephemeral scratch + OS limits"]
  E -.-> M["Deadline + process cleanup"]
```

Cần liệt kê các tài sản **không được phép xuất hiện** trong worker:

- DB credentials, production API keys và session signing secrets.
- Cloud instance/service-account credentials.
- Network route tới internal admin endpoints, metadata service hoặc private control plane.
- Host filesystem, container runtime socket và deployment credentials.
- Khả năng ghi vào source code, binaries, policy files hoặc shared tenant data.
- Khả năng đọc dữ liệu của job/tenant khác.
- Khả năng chạy không giới hạn CPU, memory, disk hoặc số tiến trình.

### Bảng ranh giới tin cậy

| Boundary | Thứ qua boundary | Control cần có |
| --- | --- | --- |
| Client → ingress | Raw bytes và metadata | Auth, body size, rate limits, MIME policy |
| Ingress → quarantine | Opaque file/object | Quarantine ACL, immutable snapshot, checksum |
| Queue → worker | Job descriptor | HMAC/service authentication, allowlisted fields, tenant scope |
| Storage → worker | Một input được duyệt | Read-only scoped access hoặc staged file |
| Worker → result receiver | Structured metadata | Schema/size limits, allowlist, no trust elevation |
| Result → DB/UI | Typed values | Authorization, parameterization, context encoding |
| Worker → OS/network | File/syscalls/egress | Least privilege, sandbox, resource quotas |

**Worker output không tự trở thành trusted** chỉ vì nó đi ra từ một container ít quyền. Nó vẫn là **dữ liệu phát sinh từ input không tin cậy**, có thể bị nhiễm độc hoặc bị sai do parser bug.

## 4. “Cô lập” không giống “validate” và “sanitize”

Ba khái niệm có mục tiêu khác nhau:

| Biện pháp | Phòng vệ chính | Không tự giải quyết |
| --- | --- | --- |
| **Input validation** | Chặn shape/range/format sai hợp đồng | Lỗi memory-safety trong parser khi input hợp lệ |
| **Parser hardening** | Tắt DTD/external entities/scripts/plugins, giới hạn grammar | Mọi lỗi runtime hoặc toàn bộ side effects của thư viện |
| **Execution isolation** | Giới hạn process có thể đọc/ghi/truy cập và tiêu resource | Lỗi SQL/XSS/authorization downstream |
| **Output validation** | Chỉ nhận result theo typed schema | Parser đã đọc file trái phép trước đó |
| **Output encoding** | Giữ data không thành HTML/JS/CSS/URL source | Parser RCE hoặc SSRF |
| **Parameterized SQL/argv** | Tách giá trị khỏi SQL/shell grammar | Parser DoS và memory corruption |
| **Authorization** | Giới hạn user/tenant được truy cập | XML external entities hoặc PDF decoder bugs |

Ví dụ: chặn toàn bộ `<!DOCTYPE` bằng cấu hình XML parser có thể phòng XXE, nhưng việc parse một XML có hàng triệu elements vẫn có thể gây DoS nếu thiếu quota. Ngược lại, worker không có network không tự bảo vệ API nếu business service sau đó ghép extracted text vào SQL source.

**Defense in depth** nghĩa là các lớp độc lập: một lớp bị bypass cũng không được phép mở toàn bộ quyền của service.

## 5. Khi nào cần cô lập ở mức mạnh hơn?

Không phải mọi parser yêu cầu VM riêng. Dùng **đánh giá rủi ro**:

| Tiêu chí | Mức nguy cơ tăng khi |
| --- | --- |
| Nguồn dữ liệu | Public anonymous uploads, external feeds, tenant-controlled documents |
| Parser implementation | Native library/codecs, complex recursive grammar, unsafe constructors |
| Attack surface | DTD, XInclude, XSLT, macros, embedded files, external URLs |
| Privilege hiện tại | Cùng process với DB/admin/secret-bearing service |
| Impact | Multi-tenant breach, RCE, persistent writes, high-volume DoS |
| Update cadence | Parser/library cũ, bản vá chậm, plugin không kiểm soát |
| Document complexity | Nested archives, huge files, many objects/pages, decompression |
| Isolation hiện có | Không có sandbox, không có egress deny, root identity |
| Exposure | Endpoint nhiều traffic hoặc có background retry |
| Reliability | Parser crash làm API outage, khó giảm blast radius |

### Heuristic lựa chọn

- **Typed JSON với strict schema**, parser maintained, không plugins: thường đủ trong service khi có size/depth limits và validation.
- **XML cần parse DTD/schema từ đối tác:** tối thiểu hardening + restricted resources; cân nhắc worker tùy trust và độ phức tạp.
- **PDF/image/video/archives từ Internet:** thường nên đưa vào dedicated worker với quotas và network/filesystem restrictions.
- **Parser native rủi ro cao, tenant không tin cậy hoặc nhiều secrets ở host:** cân nhắc **microVM/VM** hoặc separate node pool với boundary mạnh hơn container thông thường.
- **Đa định dạng và yêu cầu độ tin cậy cao:** mỗi loại format hoặc nhóm parser độc lập để giảm attack surface và ngăn cross-format bugs.

Đây là **khung đánh giá**, không phải công thức mọi tổ chức phải dùng. Chọn controls theo threat model, năng lực vận hành và những bằng chứng test thực tế.

## 6. So sánh mức cô lập: process, sandbox, container, microVM

| Cấp độ | Tách biệt chính | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Cùng process | Hàm/thư viện khác | Đơn giản, ít overhead | Parser RCE có quyền của service; crash chung |
| Child process cùng user | Address space/process | Crash isolation, lifecycle riêng | Cùng filesystem, env, privileges và network nếu không hạn chế |
| OS process sandbox | Syscalls, UID, namespaces/ACL, job controls | Giảm quyền và resource impact | Cấu hình phụ thuộc OS; còn shared kernel |
| Container thông thường | Filesystem/process/network namespaces, cgroups | Deployment dễ, quotas và policies | Cùng kernel, mount/socket/capabilities sai có thể phá isolation |
| Sandboxed runtime/container | Additional user-space kernel, syscall mediation | Thu hẹp attack surface so với container thường | Overhead, compatibility và policy vẫn quan trọng |
| MicroVM/VM | Kernel boundary riêng | Cô lập mạnh hơn trước kernel exploit từ guest | Cost, startup, data transfer, patching phức tạp |
| Dedicated host | Phần cứng/OS domain riêng | Blast radius độc lập | Cost cao; vẫn cần identity/network control |

**Container không phải ranh giới tuyệt đối với adversary có khả năng khai thác kernel**, và VM cũng không miễn nhiễm với lỗi hypervisor hoặc cấu hình network/credentials. Thực tế phải xem toàn bộ nền tảng, host, kernel, runtime class và đường lưu trữ.

### Không đồng nhất “Docker” với “sandbox”

Một container chạy `privileged`, mount `/var/run/docker.sock`, dùng host network hoặc có root/capabilities rộng có thể **ít cô lập hơn nhiều** so với hình dung. Ngay cả container non-root cũng cần kiểm tra kernel controls, seccomp, mounts và egress.

## 7. Kiến trúc xử lý job thay vì parse trong HTTP request

Luồng khuyến nghị cho tài liệu rủi ro cao:

1. **Ingress:** xác thực/giới hạn rate và kích thước raw request trước khi nhận.
2. **Quarantine:** lưu input bytes như blob bất biến, tên do server tạo, metadata không tin cậy được ghi riêng.
3. **Job registry:** tạo ID opaque, tenant/owner, format policy, parser version, deadline và idempotency key.
4. **Queue:** gửi *reference* và attributes đã được xác thực, không gửi raw command/script.
5. **Isolated worker:** nhận đúng một job hoặc một tập job nhỏ, tạo scratch riêng, lấy input đúng scope.
6. **Parser:** chạy với features nguy hiểm bị tắt và bộ giới hạn tài nguyên.
7. **Result:** xuất **typed DTO nhỏ**, giới hạn bytes, không chứa raw exception/canary secrets.
8. **Verifier:** kiểm tra schema/result invariants, policy version và ownership trước khi commit.
9. **Cleanup:** xóa scratch, thu hồi permissions/tokens và terminate process/job.
10. **Business/UI:** chỉ sử dụng DTO sau auth, parameterized queries và output-safe rendering.

### Vì sao cần queue?

- Tách **latency và memory risk** khỏi API request threads.
- Dễ đặt concurrency, quotas, retry/backoff, dead-letter và cancellation.
- Tách parser image/version để rollout/rollback độc lập.
- Có thể dùng ephemeral job/pod hoặc warm workers với isolation theo job.

### Nhưng queue không phải bảo mật tự thân

Một queue message chứa arbitrary executable, raw filesystem path hoặc URL do caller chọn có thể trở thành **confused-deputy command**. Worker chỉ nên nhận loại operation và ID đã được server xác minh.

## 8. Hợp đồng job: dữ liệu nhỏ, kiểu chặt, quyền rõ

Ví dụ message nội bộ được tạo **sau authentication và authorization**:

```json
{
  "jobId": "job_8f4ac9e2",
  "tenantId": "tenant_demo",
  "blobId": "blob_86f31c2a",
  "operation": "extract_pdf_metadata",
  "format": "pdf",
  "policyVersion": "parser-v4",
  "maxOutputBytes": 8192
}
```

Các IDs chỉ là dữ liệu giả. Một worker không nên nhận:

```json
{
  "executable": "/bin/sh",
  "arguments": ["-c", "user supplied command"],
  "inputPath": "../../private/key",
  "outputUrl": "https://somewhere-from-client.example"
}
```

### Các thuộc tính cần kiểm tra

- `operation` là **enum**, được map sang parser do server sở hữu.
- `blobId`/`jobId` là opaque IDs, không phải path, URI hoặc executable.
- `tenantId` phải đến từ trusted context/job registry, không tin một field tự khai của client.
- `policyVersion` được registry quyết định; không cho caller yêu cầu tắt security flags.
- `maxOutputBytes` và timeout **do worker policy enforce**; không tin con số trong message là nguồn quyền lực.
- Job được ký hoặc xác thực qua queue ACL/service identity; chống replay/double commit theo hợp đồng.
- Worker tra storage object bằng identity chỉ đọc đúng object được giao, tốt hơn là **trusted staging service** copy input vào một mount read-only/snapshot.

### Rủi ro của môi trường đa tenant

Worker dành riêng cho một tenant/job giảm khả năng leakage qua process memory/cache/temp. Nếu dùng warm pool đa tenant để tiết kiệm, cần reset state, cô lập scratch, credentials, logs và kiểm thử **không rò giữa hai jobs**.

## 9. Quarantine và file staging: đừng “parse nhẹ” trước sandbox

Một lỗi kiến trúc thường gặp:

```text
API upload
  -> unpack archive / inspect PDF / generate thumbnail IN API
  -> only then send file to sandbox
```

Bước “kiểm tra sơ bộ” có thể **đã gọi chính parser rủi ro cao**. Khi đó sandbox đến quá muộn.

### Nguyên tắc

1. Ingress làm **bounded byte collection** và các kiểm tra ít phức tạp, không cần parse sâu.
2. Lưu blob với key do server tạo; không dùng filename của client làm đường dẫn filesystem.
3. Virus scan, file-type inspection và document conversion cũng phải được đánh giá **như parser** và có thể cần sandbox.
4. MIME header/extension là **tín hiệu không đáng tin**, không dùng làm thẩm quyền chọn binary tùy ý.
5. Tạo snapshot bất biến để worker không gặp TOCTOU giữa check và parse.
6. Truyền input qua read-only mount, scoped object handle hoặc stdin có giới hạn.
7. Mọi trường hợp archive extraction/decompression phải diễn ra **bên trong containment**, không ở tầng ingress.
8. Không đặt input trong public web root hoặc thư mục được phép thực thi.

### Không xử lý path bằng string concat

```python
# KHÔNG NÊN:
path = "/srv/uploads/" + client_filename
```

Ngay cả `os.path.join` hoặc `path.resolve` cũng không tự bảo đảm quyền, không chống symlink race hoàn chỉnh. Opaque identifiers, safe open APIs, filesystem isolation và permissions mới là biện pháp nền tảng.

## 10. Process isolation: mức cơ bản nhưng chưa phải sandbox

Chạy parser trong process riêng giúp ngăn **crash và memory corruption trực tiếp trong process API**. Nhưng một child process thông thường có thể thừa hưởng:

- User/group permissions.
- Environment variables chứa secrets.
- Current working directory.
- Network access.
- File descriptors/handles.
- Read/write access đến thư mục của application.
- Giới hạn CPU/memory quá rộng.

### Thiết kế process worker

```text
API process (DB access, secrets)
    |
    +--> job descriptor only
              |
              v
        OS-isolated process
          - low-privilege identity
          - no secrets in env
          - fixed executable and args
          - trusted cwd
          - only one read-only input
          - private output scratch
          - resource quotas
          - no outbound network
```

**`subprocess.run(shell=False)`, Node.js `execFile` hoặc Java `ProcessBuilder` chỉ giải quyết một phần ranh giới command/argv**. Chúng **không tự tạo sandbox**. Khi review, cần nhìn cả process launcher lẫn OS policy thực tế.

### OS-specific mechanisms

- **Linux:** UID/GID, user/mount/network/PID namespaces, seccomp-BPF, capabilities drop, cgroups, LSM (AppArmor/SELinux), read-only mounts, `no_new_privs`.
- **Windows:** restricted tokens, low integrity/AppContainer (khi phù hợp), Job Objects, ACL và network/firewall controls.
- **macOS:** sandboxing/entitlements và profile mechanisms của nền tảng; không assume API portability.

Không tự triển khai security isolation bằng một tập lệnh shell ad hoc nếu nền tảng có cơ chế đã được quản lý. **Mỗi cơ chế phải được kiểm tra thực sự có hiệu lực**.

## 11. Container hardening: quyền, mounts, syscalls và kernel

Một profile tối thiểu cho parser container nên xem xét:

| Control | Mục tiêu |
| --- | --- |
| `runAsNonRoot` + UID cụ thể | Không chạy process dưới root |
| `allowPrivilegeEscalation: false` | Giảm đường nâng quyền qua exec |
| Drop capabilities | Không cấp Linux capabilities không cần |
| `seccompProfile: RuntimeDefault` | Hạn chế syscalls theo runtime profile |
| AppArmor/SELinux | Tăng filesystem/process policy nếu cluster hỗ trợ |
| Read-only root filesystem | Không sửa runtime image, binaries/config |
| Dedicated scratch volume | Chỉ cấp chỗ ghi có size quota |
| Read-only input | Không sửa input gốc |
| No hostPath/hostPID/hostNetwork | Không cấp tiếp xúc với host ngoài ý định |
| No Docker/containerd socket | Không để worker điều khiển runtime |
| No service-account token | Không truy cập Kubernetes API mặc định |
| Default-deny network policy | Không tự gọi internal/Internet endpoints |
| CPU/memory/PID quotas | Hạn chế DoS và fork/process storm |
| Dedicated nodes/runtime class | Tăng boundary theo threat model |
| Image digest pinning | Tránh image drift và supply-chain surprise |

**Một trường `securityContext` không bảo đảm tất cả controls trên đều đang áp dụng.** Ví dụ network isolation cần NetworkPolicy và CNI hỗ trợ; PID limits có thể đến từ node/runtime admission, không có một Pod field phổ dụng cho mọi cluster.

### Seccomp không phải “chặn mọi hành vi nguy hiểm”

RuntimeDefault là baseline có ích nhưng có thể cho phép nhiều syscalls phục vụ ứng dụng. Nếu parser đặc biệt nguy hiểm, cân nhắc profile được tạo/kiểm thử riêng; không copy ngẫu nhiên một profile rồi làm hỏng dependencies hoặc tưởng rằng bị chặn mọi file reads.

## 12. Kubernetes Job minh họa: worker có thời hạn và ít quyền

Ví dụ này **chỉ minh họa security posture của worker**, không phải manifest đầy đủ hệ thống ingest. Input cần được gắn qua một flow staging trusted riêng; image reference, registry, storage và admission policies phải được cấu hình trong cluster thật.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: parse-demo-job
  labels:
    app: high-risk-parser
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  ttlSecondsAfterFinished: 300
  template:
    metadata:
      labels:
        app: high-risk-parser
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 3
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.test/parser-worker:1.2.3
          command: ["/usr/local/bin/parser-worker"]
          args: ["--mode", "metadata", "--input", "/work/input.bin"]
          securityContext:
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
              ephemeral-storage: "128Mi"
          volumeMounts:
            - name: scratch
              mountPath: /scratch
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

### Diễn giải đúng giới hạn của manifest

- `/work/input.bin` **chưa được cung cấp** trong manifest; ví dụ này **không hoạt động end-to-end** nếu không có trusted staging/read-only input volume. Không nên sửa bằng cách mount toàn bộ bucket hoặc host filesystem.
- `activeDeadlineSeconds` đặt hạn mức thời gian cho Job, không chứng minh CPU/memory hay process tree cleanup hoàn chỉnh.
- `readOnlyRootFilesystem` và scratch volume giảm chỗ ghi; vẫn cần OS/runtime quotas và quyền mount chính xác.
- `resources.limits` giới hạn CPU/memory/storage theo cluster behavior; không thay rate limit ở queue.
- `image:...:1.2.3` là ví dụ; production nên pin bằng **immutable image digest**, dùng image đã ký/scanned và policy chặn tag drift.
- Không có `hostPath`, `privileged`, host network hoặc projected secrets; điều đó phải được duy trì khi cấu hình thực.
- Không có NetworkPolicy trong manifest này; egress cần chặn **độc lập**.
- Container vẫn chia sẻ kernel với node trừ khi runtime tạo boundary mạnh hơn.
- Những field Job/Kubernetes phụ thuộc version/feature support; cần xác minh admission và runtime behavior.

## 13. NetworkPolicy: default deny cho parser workers

Trên Kubernetes với CNI có hỗ trợ NetworkPolicy, một policy không có ingress/egress rules sẽ chặn traffic được policy áp dụng theo semantics của plugin:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-default-deny
spec:
  podSelector:
    matchLabels:
      app: high-risk-parser
  policyTypes:
    - Ingress
    - Egress
```

### Những điều không được suy diễn

1. NetworkPolicy là **namespaced**; phải tạo nó trong đúng namespace của worker pods.
2. CNI/plugin phải thực sự thực thi NetworkPolicy. Một file YAML tồn tại **không bảo đảm** egress bị chặn.
3. Default deny Egress có thể chặn DNS, object storage và queue connections; vì vậy **staging bằng mount hoặc qua sidecar/broker trusted** cần được thiết kế rõ.
4. **Không cho egress mọi nơi để sửa lỗi job**; thay bằng một data transfer mechanism được duyệt, allowlist endpoints/ports đúng nhu cầu.
5. Không rely duy nhất vào NetworkPolicy để chặn metadata/host network trong mọi loại CNI và host setup. Kiểm tra IMDS và host routing thực.
6. Sidecars/init containers có thể chia sẻ pod network và ảnh hưởng threat model.
7. Nếu policy cần ingress/egress tối thiểu, test chính xác từng luồng sau khi triển khai; NetworkPolicy không phải firewall đầy đủ cho mọi cluster.
8. Với threat model mạnh, thêm **node-level firewall/egress gateway, isolated runtime và service identity constraints**.

### Test network quan trọng

Worker phải không thể kết nối mock endpoint ngoài allowlist **trong môi trường cô lập được phép**. Test không cần gọi metadata service hoặc hệ thống nội bộ thật.

## 14. Không phát credentials và quyền mạng cho parser

Một nguyên tắc thường bị vi phạm: “worker chỉ có quyền đọc object storage” nhưng identity đọc được **toàn bộ bucket hoặc tất cả tenants**.

### Mẫu phù hợp

- Trusted ingress/staging service lấy input object theo job registry và tenant authorization.
- Worker nhận một read-only snapshot hoặc scoped object handle đúng job.
- Không cung cấp long-lived cloud credentials cho worker.
- Nếu phải dùng short-lived access token, scope chỉ đúng object/operation, có expiry rất ngắn; đánh giá khả năng token xuất hiện trong argv/env/log.
- Worker không được query DB, gọi metadata service, hoặc gọi webhook tùy ý.
- Result receiver xác minh job state và policy version trước khi commit output.
- Không cho raw XML/XSLT/PDF/HTML quyết định URL cần tải.
- Nếu use case thực sự đòi external assets, **trusted fetching proxy** áp scheme/host/IP/redirect/content limits rồi cung cấp bytes như input mới.

### Không nhầm network deny với SSRF prevention hoàn chỉnh

Ngay cả khi worker không có network, nội dung đầu ra chứa một URL có thể được **trusted service downstream fetch lại**. Vì vậy mọi bước fetch URL cần policy riêng. Parser có thể không tạo SSRF ngay lúc parse nhưng kết quả chưa validate làm service khác trở thành confused deputy.

## 15. Filesystem và archive extraction: tránh Zip Slip/TOCTOU

Một archive parser có thể chứa entries:

```text
report.txt
images/logo.png
../outside/fixture.txt
folder/link -> ../../../private
nested/large-archive.zip
```

Các tên chỉ là **fixtures minh họa**, không dùng để ghi file ngoài sandbox thật. Một extractor không được phép dùng entry name như absolute/relative path tự do.

### Quy trình giải nén an toàn

1. Tạo private destination directory trong isolated scratch, có permissions tối thiểu.
2. Giới hạn compressed bytes, total expanded bytes, count entries, nested depth và processing time.
3. Từ chối absolute paths, traversal, drive letters/UNC prefixes theo OS policy.
4. Kiểm tra loại entry: symlink, hardlink, device node, FIFO và unusual metadata.
5. Tránh ghi qua symlinks đã tồn tại hoặc symlink được archive tạo trước đó.
6. Ưu tiên API hỗ trợ **directory handles/openat-style safe extraction** khi có.
7. Không tin string-prefix containment checks như `path.startsWith(base)`.
8. Chỉ ghi trong scratch quota; không mount tenant/shared directories với quyền write.
9. Không chạy script/executable được giải nén; không duyệt nested archive không giới hạn.
10. Nếu cần xuất files, chỉ promote các artifacts đã kiểm tra theo policy, không copy nguyên cấu trúc bên trong archive ra root storage.

### Tại sao canonicalization chưa đủ?

Giữa thời điểm kiểm tra path và lúc mở file, một symlink có thể bị thay đổi (**TOCTOU**). Safe open APIs, filesystem permissions, mount isolation và policy không cho tạo symlink giúp giảm rủi ro; một phép `realpath` đơn lẻ không bảo đảm hoàn toàn trước races.

**Isolation hạn chế hậu quả nếu extractor có bug**, nhưng extractor vẫn phải dùng validation và safe filesystem APIs để tránh xuất kết quả sai hoặc làm hỏng dữ liệu trong sandbox.

## 16. XML, XSLT, PDF và external resource loading

Cô lập network/file giúp giảm tác động, nhưng **không thay việc vô hiệu hóa những tính năng parser không cần thiết**.

### XML

- Từ chối `DOCTYPE` nếu business không dùng DTD.
- Tắt external general/parameter entities và external DTD access.
- Tắt XInclude nếu không cần.
- Giới hạn XSD `include`/`import` và XSLT `document()`/external stylesheet references.
- Kiểm tra JAXP DOM/SAX/StAX, Python lxml/defusedxml, .NET XmlReader, PHP/libxml và những wrappers/frameworks thực tế.
- Giới hạn depth, entity expansion, nodes, total bytes, CPU và parser time.

### PDF/media

- Dùng parser/decoder maintained, pin version và review advisories.
- Không bật scripting, plugins hoặc document-level network fetching nếu use case không cần.
- Decode/render trong worker không có secrets hay filesystem truy cập tự do.
- Không tự động mở embedded URL, macro, attachment hoặc secondary format.
- Xác minh tools/subprocesses được gọi bởi decoder cũng thừa hưởng sandbox policy.
- Tách conversion output thành artifacts được validate trước khi dùng ở hệ thống khác.

### Case: XML từ một upload

```text
File XML chứa external resource reference
  -> parser hardening chặn tính năng
  -> OS/network deny chặn truy cập nếu parser bị lỗi cấu hình
  -> monitoring ghi attempted access theo reason code
  -> job fail theo contract, không lộ local path/bytes
```

**Không chỉ chặn egress rồi chấp nhận mọi XXE input.** Một external entity có thể nhắm file cục bộ, và việc decoder đã đọc bytes trước khi network policy can thiệp có thể làm kết quả hoặc log bị nhiễm thông tin nhạy cảm.

## 17. Deserialization và template engines phải tách khỏi quyền ứng dụng

Một số “parser” thực chất **tạo object runtime** hoặc **biên dịch source**. Các đường này thường có attack surface lớn hơn JSON/XML data parsing.

### Unsafe deserialization

```python
# KHÔNG NÊN cho dữ liệu không tin cậy:
import pickle
object_from_user = pickle.loads(user_bytes)
```

Chạy `pickle.loads` trong container hạn chế quyền **không biến nó thành safe data API**. Tốt hơn là **không deserialise untrusted bytes bằng cơ chế có khả năng thực thi code**. Dùng format dữ liệu với schema typed, hạn chế constructors/classes, giới hạn depth/size và không gọi methods/extension hooks tùy ý.

### Template compilation

```python
# KHÔNG NÊN: biến user text thành template source:
template = engine.from_string(untrusted_content)
```

Nếu user chỉ nhập một lời nhắn, bind lời nhắn vào **trusted template**. Sandbox cho template compiler chỉ là lớp bổ sung khi sản phẩm thật sự cho phép **untrusted templates** như một tính năng; cần threat model nghiêm ngặt, runtime restrictions và không dựa vào “template sandbox mode” như bằng chứng duy nhất.

### Stored serialized data

“Lấy từ database” không chứng minh dữ liệu đáng tin. Nếu object từng do tenant hoặc third party lưu vào DB, đường read → deserialize vẫn là **untrusted input → risky parser**.

## 18. Hợp đồng output: chỉ dữ liệu nhỏ, typed và không có thẩm quyền

Một worker parse PDF có thể trả:

```json
{
  "schemaVersion": 1,
  "jobId": "job_8f4ac9e2",
  "format": "pdf",
  "metadata": {
    "pageCount": 3,
    "title": "Hóa đơn thử nghiệm"
  }
}
```

Không nên cho worker trả:

```json
{
  "nextCommand": "run this tool",
  "writeToPath": "../../other-tenant/report.txt",
  "fetchUrl": "http://chosen-by-input.example",
  "sqlWhere": "arbitrary query fragment"
}
```

### Lý do

Dù parser đã bị giới hạn quyền, **trusted service có thể trở thành confused deputy** nếu nó đọc output và thực hiện những hành động worker yêu cầu. Ví dụ: parser trích ra URL, application tự fetch URL bằng credentials của API. Khi ấy network isolation ở worker đã bị **bypass ở chặng sau**.

### Các kiểm soát ở receiver

1. Giới hạn **tổng output bytes** trước khi parse JSON.
2. Validate result schema/required/allowed fields.
3. Giới hạn độ dài chuỗi, số records, numeric ranges và nesting.
4. Gắn result với **jobId/tenant/version từ trusted registry**, không tin ID trả ra để tự quyết định quyền.
5. Chỉ map data sang business DTOs; không cho output chọn executable, SQL, destination URL/path hoặc auth roles.
6. Nếu trích links/images/file entries, đánh dấu chúng là **untrusted** và kiểm soát ở bước sử dụng.
7. Không đưa title/comment/extracted text vào `innerHTML` hoặc template source.
8. Không persist raw stack traces, file paths hoặc environment details từ worker.
9. Chỉ promote outputs bằng **atomic, authorized commit**, đảm bảo retry không ghi trùng hoặc cross-tenant.
10. Nếu output invalid, reject/quarantine và ghi reason code, không “cố parse cho được”.

**Output schema validation là yêu cầu của bên nhận, không phải tự khai của worker.** Một worker bị compromise không được phép chỉ viết chữ `validated:true` để qua hàng rào.

## 19. JSON Schema minh họa cho parser result

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["schemaVersion", "jobId", "format", "metadata"],
  "properties": {
    "schemaVersion": { "const": 1 },
    "jobId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 80
    },
    "format": { "const": "pdf" },
    "metadata": {
      "type": "object",
      "required": ["pageCount", "title"],
      "properties": {
        "pageCount": {
          "type": "integer",
          "minimum": 1,
          "maximum": 10000
        },
        "title": {
          "type": "string",
          "maxLength": 256
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

### Cần làm thêm ngoài JSON Schema

- Validator draft/version và `format` semantics phải được cấu hình đúng.
- JSON Schema không tự chặn resource/CPU exhaustion của một parser nhận raw payload; đặt quotas **trước parse JSON**.
- `jobId` syntactically valid không có nghĩa nó thuộc tenant hiện tại; đối chiếu với trusted job registry.
- Title có thể chứa `<`, quotes hoặc text trông giống SQL; nó vẫn có thể là **dữ liệu hợp lệ**. Khi render HTML, dùng text node hoặc context-aware encoding; khi query DB, dùng parameter binding.
- JSON number precision phải được xử lý theo runtime/driver, không tự tin vào integer type trong mọi ngôn ngữ.
- Không tạo một rule “cấm mọi ký tự nguy hiểm” khiến parser metadata thật bị mất dữ liệu.

**Hợp đồng schema ở đây chỉ minh họa cấu trúc của một operation**, không phải schema chung cho mọi parser.

## 20. Node.js: tạo job từ resource đã xác thực quyền

Một application-level adapter nên map operation từ **server-owned registry** thay vì nhận executable/flags của caller:

```js
// job-contract.js
import { randomUUID } from "node:crypto";

const OPERATIONS = Object.freeze({
  pdf_metadata: Object.freeze({
    parserId: "pdf-parser-v4",
    format: "pdf",
    maxOutputBytes: 8192,
  }),
  xml_fields: Object.freeze({
    parserId: "xml-parser-v3",
    format: "xml",
    maxOutputBytes: 8192,
  }),
});

function exactBlobId(value) {
  if (typeof value !== "string") return false;
  const match = /^blob_[0-9a-f]{16}$/.exec(value);
  return match !== null && match[0] === value;
}

export function createParserJob({
  authenticatedTenantId,
  authorizedBlob,
  operation,
}) {
  // Đầu vào trusted của service layer:
  // tenant đến từ auth context, authorizedBlob từ DB lookup
  // đã kiểm tra principal/tenant, không phải req.body.
  if (typeof authenticatedTenantId !== "string" ||
      authenticatedTenantId.length === 0 ||
      !authorizedBlob ||
      !exactBlobId(authorizedBlob.id) ||
      authorizedBlob.tenantId !== authenticatedTenantId ||
      authorizedBlob.state !== "quarantined") {
    throw new Error("BLOB_NOT_AUTHORIZED");
  }

  if (typeof operation !== "string" ||
      !Object.hasOwn(OPERATIONS, operation)) {
    throw new Error("UNSUPPORTED_OPERATION");
  }

  const policy = OPERATIONS[operation];
  return Object.freeze({
    jobId: randomUUID(),
    tenantId: authenticatedTenantId,
    blobId: authorizedBlob.id,
    parserId: policy.parserId,
    format: policy.format,
    maxOutputBytes: policy.maxOutputBytes,
  });
}
```

### Những bất biến

- Parser được chọn từ `OPERATIONS` do code quản lý; **không có trường executable hoặc command string từ request**.
- `authorizedBlob` được lấy từ một **authorization lookup**; helper không tự thực hiện database access nên caller phải bảo đảm hợp đồng này.
- Regex dùng `exec` rồi so `match[0]` để đảm bảo full-string match, tránh các ngữ nghĩa neo cuối chuỗi dễ bỏ sót newline.
- `blobId` chỉ là opaque reference; không được map thẳng thành raw filesystem path theo concatenation.
- `jobId` được tạo bởi server; operation, tenant và blob phải được ghi cùng một bản ghi job trusted, không chỉ publish vào queue.
- `maxOutputBytes` là policy-derived nhưng **receiver và worker phải enforce độc lập**, không chỉ đọc message.

### Sai cách

```js
// KHÔNG NÊN:
queue.publish({
  executable: req.body.executable,
  args: req.body.args,
  inputPath: req.body.path,
  tenantId: req.body.tenantId,
});
```

Việc đưa object này qua queue và chạy trong container vẫn cho caller kiểm soát những hành vi không thuộc chức năng parser.

## 21. Node.js: chạy binary parser cố định bên trong isolated worker

Nếu parser worker cần gọi một tool native, có thể dùng process API **không chạy shell** và giới hạn output. Ví dụ này chạy **bên trong sandbox/container đã thiết lập**; không tạo sandbox chỉ bằng `execFile`.

```js
// worker-runner.js
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const PARSER_BIN = "/usr/local/bin/pdf-metadata";
const INPUT_FILE = "/work/input.bin";

export function validateMetadata(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_RESULT");
  }

  const keys = Object.keys(raw);
  if (keys.length !== 2 ||
      !Object.hasOwn(raw, "pageCount") ||
      !Object.hasOwn(raw, "title")) {
    throw new Error("INVALID_RESULT_FIELDS");
  }

  if (!Number.isSafeInteger(raw.pageCount) ||
      raw.pageCount < 1 || raw.pageCount > 10000 ||
      typeof raw.title !== "string" ||
      raw.title.length > 256) {
    throw new Error("INVALID_RESULT_VALUES");
  }

  return {
    pageCount: raw.pageCount,
    title: raw.title,
  };
}

export async function parseStagedPdf() {
  // /work/input.bin chỉ xuất hiện khi trusted staging
  // đã cung cấp đúng một read-only input trong sandbox.
  const { stdout } = await execFileAsync(
    PARSER_BIN,
    ["--input", INPUT_FILE, "--format", "json"],
    {
      shell: false,
      cwd: "/scratch",
      env: {
        LANG: "C",
        PATH: "/usr/local/bin:/usr/bin:/bin",
      },
      timeout: 2000,
      maxBuffer: 8192,
      windowsHide: true,
    }
  );

  return validateMetadata(JSON.parse(stdout));
}
```

### Giới hạn của ví dụ

- `pdf-metadata` là **binary minh họa**, không phải tool đã được cung cấp hoặc tên lệnh chuẩn. Option grammar phải được xác nhận trên executable thực.
- Tool phải được cài từ image trusted và được kiểm tra integrity; không cho user thay executable.
- `shell:false`/argv separation giúp chống shell command injection, **không thay option parser policy**, read-only files và sandbox.
- `timeout` của `execFile` có thể kết thúc direct child, **không bảo đảm mọi descendant process đều được cleanup** trên mọi OS. Dùng process groups/job controls và container/Job deadline như các lớp khác.
- `maxBuffer` hạn chế stdout/stderr do Node API thu, nhưng không chặn tool sinh temp files hoặc gửi network requests; cần quotas ở OS.
- Worker output chỉ được parse thành object đã kiểm tra; lỗi `JSON.parse` không nên bị đưa raw cho client.
- `validateMetadata` chỉ kiểm tra hai fields và trả DTO mới, nhưng vẫn cần result envelope validation (`jobId`, version) ở **trusted receiver**.
- Nếu parser được cấu hình có feature network, vẫn phải **disable feature** chứ không chỉ dựa vào container egress deny.
- Ví dụ không đọc content thật từ bất kỳ tài nguyên nào và không được hiểu là code đã được chạy/kiểm thử.

## 22. Tài nguyên và timeout: đặt ngân sách ở nhiều lớp

Parser DoS có thể xảy ra dù không có RCE: nén bùng nổ, PDF object graph quá sâu, regex catastrophic backtracking, vô hạn loops hoặc process spawn quá nhiều.

| Lớp | Ngân sách cần có |
| --- | --- |
| Ingress | Max request bytes, body read timeout, rate limits |
| Quarantine | Object size, TTL, per-tenant storage quota |
| Queue | Job concurrency, backlog, retry budget, max queue age |
| Worker | Deadline, memory, CPU, process count, file descriptors |
| Filesystem | Scratch size, expanded bytes, file count, nesting |
| Parser | Depth, page count, object count, entity expansion |
| Output | Max result bytes, record count, value lengths |
| Telemetry | Max log bytes/labels, redaction, retention |
| Cleanup | Kill descendants, delete temp data, revoke access |

### Ví dụ budget phân tầng

```text
Upload raw bytes: <= 10 MiB
Queue max age: <= 5 min
Worker job deadline: 30 sec
Parser child timeout: 2 sec
Memory: <= 256 MiB
Scratch: <= 64 MiB
Result JSON: <= 8 KiB
Retries: 0 for deterministic malformed input
```

Các con số **chỉ minh họa thiết kế**, không phải tham số phù hợp với mọi PDF/media parser. Một converter lớn có thể cần nhiều memory hoặc thời gian; chọn theo benchmark và risk appetite.

### Cẩn trọng về “timeout đã xử lý xong”

HTTP request có thể bị hủy nhưng worker vẫn chạy. Cần propagate cancellation theo job, đánh dấu deadline và **bảo đảm không commit kết quả của job đã bị hủy hoặc timeout**. Nếu có descendant process, dùng OS/job-runtime mechanisms để cleanup, không chỉ gọi một API kill trên parent.

## 23. Retry, idempotency và queue backpressure

Một queue có thể gửi cùng job nhiều lần. Nếu worker dùng output names dễ đoán hoặc service tự commit kết quả nhiều lần, có thể gây cross-tenant leakage, ghi đè hoặc resource DoS.

### Trạng thái gợi ý

```mermaid
stateDiagram-v2
  [*] --> quarantined
  quarantined --> queued: authorized job created
  queued --> running: lease acquired
  running --> validating: worker result
  validating --> completed: schema + auth + atomic commit
  running --> rejected: invalid input / policy failure
  running --> failed: crash / timeout
  validating --> rejected: invalid output
  queued --> cancelled: user/job cancellation
  running --> cancelled: deadline + cleanup
  failed --> queued: bounded retry if transient
  rejected --> [*]
  cancelled --> [*]
  completed --> [*]
```

### Quy tắc vận hành

1. Dùng job ID stable và lease có expiry để tránh hai workers cùng commit.
2. Idempotency ở **result commit**, không chỉ ở queue publisher.
3. Phân loại **deterministic parser rejection** và **transient infrastructure failure**.
4. Không retry vô hạn malformed/hostile documents.
5. Giới hạn retries, exponential backoff, dead-letter queue và per-tenant quota.
6. Worker bị lỗi không để scratch/shared cache hoặc partial results của job trước.
7. Không giữ process cho nhiều tenants nếu reset state không được chứng minh.
8. Nếu queue flooded, ưu tiên **backpressure** và reject hợp lý hơn mở số workers vô hạn.
9. Quản lý cancellation race: kết quả đến sau `cancelled` không được tự “hồi sinh” job.
10. Metrics phân biệt failed parse và infrastructure timeouts.

**Container ephemeral không tự làm hệ thống idempotent.** Retry/commit semantics thuộc business orchestration.

## 24. Cô lập tenant và ngăn dữ liệu chảy qua cache/worker pool

Một worker phục vụ nhiều jobs theo vòng đời dài có thể giữ state:

- In-memory cache của decoder.
- Global variables hoặc plugin state.
- Temp files còn sót.
- Locale/config được sửa bởi parser.
- Network connections hoặc file handles.
- Traces có raw content của job trước.
- Reused process có heap chứa untrusted bytes.

### Chọn mô hình

| Mô hình | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Process riêng mỗi job | Memory/crash isolation rõ, dễ cleanup | Startup overhead |
| Container riêng mỗi job | FS/network/identity profile rõ | Scheduling/storage overhead |
| Warm pool một tenant | Giảm startup, giữ tenant boundary | Cần reset state và quota tenant |
| Warm pool nhiều tenant | Hiệu quả tài nguyên cao | Tăng risk cross-tenant state leakage |
| MicroVM riêng mỗi job | Boundary mạnh cho high-risk | Chi phí và vận hành cao |

### Test cross-tenant

Dùng **hai test tenants với dummy records khác nhau**. Tạo job A rồi B, kiểm tra B không thấy extracted text, temp file, cache, paths, logs hoặc result IDs của A. Kết quả parse xong chỉ được promote về **đúng tenant trong trusted registry**, không theo tenant ID tự ghi trong worker output.

**Đừng dùng container namespace làm bằng chứng duy nhất cho application-level tenant isolation.** Authorization và result mapping vẫn phải được kiểm tra.

## 25. Kiểm thử fail-closed cho chính sách isolation

Isolation configuration phải được **test như code**, không chỉ review YAML.

### Kiểm soát và oracle

| Control | Kiểm thử trong sandbox | Oracle |
| --- | --- | --- |
| UID thấp quyền | In worker kiểm tra effective identity | Không root, không quyền vượt policy |
| Read-only root | Thử tạo dummy file ngoài scratch | Bị từ chối |
| Scratch giới hạn | Ghi vượt quota trong lab có cleanup | Quota thực có hiệu lực |
| Egress deny | Gọi local mock HTTP endpoint không allowed | Không kết nối |
| DNS/internal deny | Dùng test network/hostname giả | Không resolve/connect ngoài policy |
| File isolation | Đọc dummy sentinel ngoài input mount | Bị từ chối |
| No service token | Kiểm tra token mount / env/metadata | Không tồn tại quyền Kubernetes API |
| Capability drop | Inspect permitted/effective capability sets | Chỉ những capability tối thiểu đã duyệt |
| Seccomp/LSM | Inspect active profile và benign blocked operation | Policy được áp vào process |
| Deadline | Test benign slow parser stub | Terminate + no commit |
| Process tree | Stub được phép spawn child | Descendants cleanup theo policy |
| Output size | Stub in output quá ngưỡng | Receiver reject, bounded memory |
| Cross-tenant | Two dummy tenant jobs | Không lẫn files/results/telemetry |
| Audit | Trigger simulated policy reject | Stable reason code, no secret |

Một check như `securityContext: runAsNonRoot: true` trong YAML chỉ là **declarative intent**. Phải xác minh **runtime thực tế**, gồm admission, node, CNI và file mounts.

### Canary không gây hại

Dùng dummy file `/sandbox/forbidden/sentinel.txt`, local test HTTP server và tài khoản giả. Không cần thử truy cập metadata service thực, cloud credentials hay host secrets để chứng minh boundary.

## 26. Unit test cho job contract và parser result

Giả sử `createParserJob` và `validateMetadata` từ mục 20–21 được export như ví dụ. Kiểm thử ở mức **application invariants**.

```js
// job-contract.test.js (Vitest)
import { describe, expect, it } from "vitest";
import { createParserJob } from "./job-contract.js";
import { validateMetadata } from "./worker-runner.js";

const blob = {
  id: "blob_9f0a8b7c6d5e4f32",
  tenantId: "tenant_demo",
  state: "quarantined",
};

describe("parser job security contract", () => {
  it("chỉ cho phép operation từ registry", () => {
    const job = createParserJob({
      authenticatedTenantId: "tenant_demo",
      authorizedBlob: blob,
      operation: "pdf_metadata",
    });

    expect(job.parserId).toBe("pdf-parser-v4");
    expect(job.blobId).toBe(blob.id);
    expect(job.maxOutputBytes).toBe(8192);
    expect(job).not.toHaveProperty("executable");
  });

  it("từ chối blob của tenant khác", () => {
    expect(() => createParserJob({
      authenticatedTenantId: "tenant_other",
      authorizedBlob: blob,
      operation: "pdf_metadata",
    })).toThrow("BLOB_NOT_AUTHORIZED");
  });

  it.each(["unknown", "../binary", null, {}])(
    "từ chối operation không nằm trong registry",
    (operation) => {
      expect(() => createParserJob({
        authenticatedTenantId: "tenant_demo",
        authorizedBlob: blob,
        operation,
      })).toThrow("UNSUPPORTED_OPERATION");
    }
  );
});

describe("parser result validation", () => {
  it("giữ title như dữ liệu và chỉ nhận đúng fields", () => {
    const result = validateMetadata({
      pageCount: 2,
      title: "<b>tiêu đề là dữ liệu</b>",
    });
    expect(result.title).toBe("<b>tiêu đề là dữ liệu</b>");
  });

  it.each([
    { pageCount: -1, title: "a" },
    { pageCount: 1.5, title: "a" },
    { pageCount: 1, title: "a", nextCommand: "text" },
    { pageCount: 1, title: {} },
  ])("reject output sai contract", (value) => {
    expect(() => validateMetadata(value)).toThrow();
  });
});
```

### Giới hạn của unit tests

- Hàm `createParserJob` nhận `authorizedBlob` là **trusted object giả định**; unit test không chứng minh DB lookup/authorization thật.
- Unit tests không chứng minh container/network/file isolation đã được áp.
- `validateMetadata` chỉ kiểm tra metadata payload; end-to-end cần output envelope, job signature/lease, size policy và client rendering.
- Không có unit test nào chứng minh “không có RCE” trong native parser.
- Các đoạn mã là ví dụ học thuật, **chưa chạy trong Step 4**.

## 27. Integration test: fixture có external reference và forbidden side effects

Một parser có thể xử lý XML, PDF, archive hoặc media theo nhiều cách khác nhau. Dùng **fixture không phá hoại trong lab**.

```text
isolation-lab/
  input/
    benign.pdf
    benign.xml
    nested-small.zip
    xml-with-lab-file-reference.xml
  forbidden/
    sentinel.txt      # nội dung giả, không có secret
  output/
  audit/
    network-events.json
    file-events.json
    process-events.json
```

### Chu trình kiểm thử

1. Dùng trusted staging đưa **đúng một fixture** vào vị trí input của worker.
2. Bắt đầu worker với cùng image/runtime policy như production.
3. Kiểm tra đường xử lý happy path và typed result.
4. Đưa fixture có **external XML file reference** tới dummy sentinel → không có file open attempt.
5. Đưa fixture thử network resource trong **local mock network** → không có outbound access ngoài policy.
6. Cho parser xử lý archive có path traversal-shaped entry → không ghi file ngoài scratch.
7. Cho parser trả title trông giống HTML/SQL syntax → receiver giữ như data.
8. Test payload quá lớn/deep/nested → bị reject trong quota, không crash host.
9. Test stub cố tình chờ quá deadline → worker terminate, không có orphan descendants hoặc partial commit.
10. Ghi OS/network/file audit theo job ID nhưng **không log raw payload/secret**.

### Quan trọng về bằng chứng

- Nếu XML không được mở ra vì parser reject DTD, đó là **parser hardening**.
- Nếu parser cố mở mock endpoint nhưng bị NetworkPolicy chặn, đó là **network containment**, chưa chứng minh parser cấu hình an toàn.
- Nếu service ghi output vào DB với tenant khác, đó là **authorization failure**, dù sandbox đúng.
- Không có side effect quan sát được trong một test không chứng minh không còn bug; cần nhiều oracles và runtime instrumentation.

**Không chạy những thử nghiệm này trên host chứa dữ liệu thật ngoài phạm vi được phép.**

## 28. Fuzzing và security regression của isolated parser

Fuzzing giúp khám phá memory safety bugs, malformed format handling, parser hangs và những đường output bất ngờ. Nhưng **fuzzing phải nằm trong sandbox có ngân sách**.

### Những target hữu ích

- PDF object parser, image codecs, decompression libraries.
- XML parser với valid/invalid DTD/namespace/encoding combinations.
- Archive entries, nested depth, symlinks, path rules.
- Metadata extraction và result serialization.
- Error handlers nhận malformed files.
- Worker startup/cleanup/retry/cancellation flows.
- Validators nhận parser output, kể cả objects thiếu/thừa fields.

### Bốn loại oracle

1. **Crash/memory safety:** sanitizer, exception và process exit bất thường.
2. **Resource bounds:** deadline, memory, CPU, output/scratch quotas.
3. **Forbidden side effects:** không mở file/network/exec ngoài allowlist.
4. **Trust boundary invariant:** result không trở thành lệnh, URL, SQL, HTML hoặc quyền mới.

Nếu input chỉ được random bytes và bị reject ở header check, coverage ở parser sâu có thể thấp. Dùng seeds hợp lệ, structure-aware mutations và coverage-guided techniques khi phù hợp.

### Cẩn trọng với crash artifacts

Core dumps có thể chứa file bytes, env/keys hoặc memory của worker. Không bật full core dumps tùy tiện; lưu sanitized reproducers, checksum, parser version và minimal failure evidence theo retention policy.

## 29. Observability: phân biệt parser failure, policy violation và downtime

Một hệ thống worker khó vận hành nếu mọi lỗi đều trả `PARSE_FAILED`. Nhưng log quá chi tiết có thể lộ input.

### Metrics gợi ý

| Metric | Mục đích |
| --- | --- |
| `parse_jobs_started_total` | Tổng jobs theo operation/policy version |
| `parse_jobs_completed_total` | Tỷ lệ thành công |
| `parse_jobs_rejected_total` | Unsupported type, oversized, DTD, schema |
| `parse_jobs_timeout_total` | Deadline budget violations |
| `parse_jobs_oom_total` | Memory budget / runtime issues |
| `parse_job_duration_seconds` | Latency histogram |
| `parse_job_input_bytes` | Input size distribution |
| `parse_job_output_bytes` | Bounded output trends |
| `parse_worker_unexpected_exit_total` | Crash/process failure |
| `parse_forbidden_network_attempts` | Network policy/instrumentation reports |
| `parse_forbidden_file_attempts` | File access security signals |
| `parse_result_schema_rejected_total` | Compromised/buggy worker output |
| `parse_queue_backlog` | Backpressure and abuse |
| `parse_image_policy_version` | Drift investigation |

### Log event tối giản

```json
{
  "event": "parser_job_rejected",
  "jobId": "job_8f4ac9e2",
  "operation": "pdf_metadata",
  "policyVersion": "parser-v4",
  "reasonCode": "INPUT_TOO_LARGE",
  "inputBytes": 10485761,
  "durationMs": 17
}
```

Các values là dữ liệu minh họa. Không ghi raw document content, password, customer name, cloud credentials hoặc toàn bộ path cục bộ.

### Tín hiệu cần điều tra

- OOM/timeouts tăng sau parser image upgrade.
- Forbidden egress/file access xuất hiện sau config drift.
- Backlog tăng nhanh dù inbound traffic không tăng tương ứng.
- High retry rate cho cùng malformed input.
- Result schema rejects tăng đồng thời parser errors.
- Cross-tenant artifacts hoặc duplicate job commits.
- Job có process descendants vẫn chạy sau deadline.
- CNI/NetworkPolicy hoặc seccomp policy bị vô hiệu hóa ở một cluster/node.

Một log `blocked` không đồng nghĩa attacker đã khai thác thành công; cần đối chiếu OS audit, network events, parser version và job state.

## 30. CI/CD, supply-chain và rollout

Isolated parser là một **dịch vụ có vòng đời và dependencies riêng**, không phải cấu hình xong rồi quên.

### Checklist vận hành

1. Pin/signed image digest và scan parser/native dependencies.
2. SBOM và advisory monitoring cho PDF/XML/media/archive libraries.
3. Versioning parser policy và format contracts.
4. Automated config checks: non-root, capabilities drop, read-only root, no host mounts.
5. Verify NetworkPolicy/CNI/egress deny bằng runtime integration test.
6. Verify active seccomp/LSM profile, không chỉ manifest.
7. Security regression corpus cho input bénign, malformed, external reference và resource limits.
8. Check data provenance và tenant authorization sau output.
9. Canary rollout theo version, đo error, crash, OOM, latency, throughput.
10. Rollback worker image/policy khi có regression, không tự bật unsafe parser features.
11. Credential scan và log-redaction tests.
12. Chaos tests: worker bị kill, queue duplicate, storage unavailable, job timeout.
13. Parser-specific differential tests khi đổi library/decoder.
14. Quy định owner, on-call, incident response và data retention.

### Khi legacy document cần quyền đặc biệt

Không mở toàn bộ network/file access chỉ vì một đối tác gửi XML có DTD hoặc PDF có external resource. Thay vào đó:

- Xác định **resource/feature thật sự cần**, cố gắng thay đổi format.
- Trusted broker có thể prefetch **đúng tài nguyên được duyệt** và cung cấp bytes.
- Nếu cần policy ngoại lệ, tạo isolated worker riêng với quyền hẹp, owner, expiry và audit.
- Phân tách kết quả parse của trusted partner với untrusted user uploads.
- Không âm thầm fallback sang parser unsandboxed.

## 31. Những anti-pattern kiến trúc cần phát hiện trong review

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| Parse file trước khi enqueue | Parser bug vẫn chạy trong API | Quarantine raw bytes trước, parse trong worker |
| Container `privileged: true` | Quyền host rộng | Least privilege, dedicated runtime |
| Mount host filesystem/docker.sock | Mở đường điều khiển host | Scoped read-only staging + scratch |
| Worker dùng DB/cloud admin token | Parser RCE có thể lấy credential | No secrets, scoped data broker |
| `hostNetwork: true` cho parser | Bỏ bớt network isolation | Default deny egress, controlled transfer |
| Trust raw queue `executable` | Confused deputy/command injection | Server-owned enum registry |
| Chọn format từ MIME header mà không verify | Type confusion/parser selection | Server policy + content inspection có kiểm soát |
| Unzip tại ingress | Zip Slip/bomb xảy ra trước sandbox | Sandboxed extraction |
| Chỉ gọi `execFile` | argv tách nhưng process vẫn có quyền host | OS sandbox + quotas |
| Không validate parser output | Output điều khiển trusted service | Typed DTO + receiver-side validation |
| Parse xong ghi raw HTML vào UI | Stored XSS downstream | Text-safe DOM/context encoding |
| Đổi Job timeout thành vô hạn | Resource exhaustion | Benchmarked budgets + backpressure |
| Retry mọi lỗi | DoS, duplicate commits | Reason-aware bounded retries |
| Shared warm worker không reset | Cross-tenant leakage | Per-job/per-tenant isolation |
| Trust `NetworkPolicy` tồn tại | CNI có thể không enforce | Runtime egress tests |
| Dùng tag image mutable | Version drift | Digest pinning, SBOM |
| Log toàn bộ failed PDF/XML | Leaks dữ liệu nhạy cảm | Reason codes + bounded metadata |
| Bật unsafe parser feature để “tương thích” | Mở lại attack surface | Migrate format, scoped exceptions |
| Result tự khai `validated: true` | Worker không có quyền nâng trust | Receiver verify độc lập |
| Test chỉ có HTTP 200/500 | Bỏ sót file/network side effects | OS audit và security oracles |

**Nhận diện anti-pattern cần gắn với dữ liệu thật và quyền thực tế**, không chỉ nhìn một keyword YAML rồi gắn mức severity tùy ý.

## 32. Architecture Decision Record (ADR) minh họa

Một quyết định cô lập parser nên có **lý do và tiêu chí kiểm chứng**, không chỉ “dùng Kubernetes cho an toàn”.

### ADR: PDF metadata extraction từ uploads

| Trường | Nội dung minh họa |
| --- | --- |
| Vấn đề | API cần parse PDF do khách hàng upload; parser có native dependencies |
| Mục tiêu | Giảm RCE/DoS blast radius, không rò secrets/tenant data |
| Phương án | Quarantine blob → queue → per-job isolated worker |
| Runtime | Non-root container; microVM nếu threat model đòi kernel boundary mạnh |
| Input | Read-only single-file snapshot, opaque job ID |
| Network | Default deny; không external resource fetching |
| Filesystem | Read-only image + bounded scratch; no host mounts |
| Quotas | Input/output size, CPU/memory, deadline, concurrency |
| Output | Fixed typed metadata, receiver validates schema & tenant |
| Retry | Bounded, deterministic malformed input không retry |
| Monitoring | Crashes, OOM, blocked egress, schema reject, backlog |
| Test oracle | No forbidden file/network access, no extra process, typed result |
| Alternatives | Parse trực tiếp trong API (rejected); dedicated VM (higher isolation/cost) |
| Residual risk | Kernel/runtime bugs, parser bugs, downstream auth/XSS mistakes |
| Owner/review | Product security + platform team; review khi upgrade parser/runtime |

### Kiểm tra quyết định sau triển khai

Một ADR không đủ nếu **không có tests chứng minh controls active**. Ghi rõ môi trường nào đã được test, hạn chế CNI/runtime ra sao, trường hợp ngoại lệ nào còn mở và ai chịu trách nhiệm rollout.

## 33. Case study end-to-end: dịch vụ trích metadata cho tệp PDF

### Bối cảnh

Một API SaaS phục vụ nhiều tenants cho phép upload PDF. Ứng dụng cần trả số trang và tiêu đề, **không cần hiển thị PDF, không cần tải ảnh từ Internet và không cần thực thi code trong PDF**.

### Threat model

- Caller có thể gửi PDF hỏng hoặc file mang cấu trúc rủi ro.
- Parser native có thể có memory-safety bug hoặc tiêu tốn tài nguyên.
- Tệp có thể chứa text trông giống HTML, URL hoặc commands.
- API chính có DB credentials, network access và business permissions.
- Dữ liệu không được vượt tenant boundary.

### Thiết kế triển khai

```text
POST /uploads
  -> auth tenant
  -> accept bounded raw bytes
  -> immutable quarantine blob
  -> job registry: tenant + blob + parser version
  -> queue
  -> ephemeral isolated parser job
       -> read-only input
       -> no secret / no egress
       -> fixed PDF metadata binary
       -> bounded stdout JSON
       -> deadline + scratch quotas
  -> receiver validates DTO + job lease + owner
  -> DB writes parameters only
  -> API JSON response
  -> frontend textContent
```

### Phân tích lỗi được chặn ở mỗi lớp

| Lỗi giả định | Lớp ứng phó |
| --- | --- |
| Upload 200 MiB | Ingress max body size |
| PDF gây parser crash | Separate worker/container, health/retry policy |
| Decoder muốn đọc file host | No mount + permissions + filesystem policy |
| Decoder tạo network request | Parser feature disabled + egress deny |
| Decoder chạy quá deadline | Process/Job timeout + cleanup |
| Decoder in JSON quá lớn | maxBuffer + receiver max bytes |
| Output cố thêm `nextCommand` | Schema additionalProperties false |
| Output có title `<script>` | Typed string + safe UI text sink |
| Job thuộc tenant khác | Trusted job registry/authorization check |
| Queue phát hai lần | Idempotent commit, lease state |
| Worker cố lấy cloud token | No token mount/env/metadata access |
| Artifact lưu vào path ngoài scope | Output staging + allowed destination mapping |

### Trường hợp phải báo thất bại

Nếu NetworkPolicy không được CNI thực thi, parser worker còn mount một bucket shared read-write, hoặc hệ thống fallback sang in-process parse khi job lỗi, **không được ghi “isolation verified”**. Ghi rõ blocker/config gap, sửa hoặc nâng mức boundary trước khi gọi thiết kế hoàn thành.

## 34. Checklist: Isolate high-risk parser

1. Có inventory mọi parser/converter/validator thực sự chạm untrusted bytes không?
2. Có xác định rõ format, entrypoint, provider/version và những tính năng nguy hiểm không?
3. Đã đánh giá business impact nếu parser crash, RCE, SSRF hoặc DoS chưa?
4. Input có được thu nhận với byte/rate/time limits **trước khi parse** không?
5. Có tránh archive unpacking, image thumbnailing và PDF inspection tại ingress trước sandbox không?
6. Có quarantine blob immutable với opaque ID, permission và retention policy không?
7. Queue message có chỉ gồm typed operation/IDs/policy version, không executable/command/path raw không?
8. Job/tenant có được xác thực quyền bằng trusted registry, không tin field do caller khai không?
9. Parser có chạy trong process/container/VM độc lập với API có secrets không?
10. Mức cô lập được chọn có phù hợp kernel threat model, không đồng nhất container với VM không?
11. Worker có identity ít quyền, không root/admin hoặc capabilities không cần không?
12. Read-only root, scoped read-only input và private bounded scratch có thực sự được enforce không?
13. Worker có tránh mount hostPath, docker.sock, host network và Kubernetes service token không?
14. Có default deny egress hoặc trusted fetch broker theo use case không?
15. Có test thực rằng CNI/NetworkPolicy và firewall áp đúng cho worker không?
16. Có kiểm tra cloud metadata routes và secret injection từ environment/volume không?
17. Seccomp/AppArmor/SELinux/OS sandbox có được áp và xác minh runtime không?
18. Có giới hạn CPU, memory, PID/process tree, open files, disk và concurrent jobs không?
19. Parser internal DTD/entities/XInclude/XSLT/macros/plugins có được tắt nếu không cần không?
20. Có dùng trusted fixed executable và argv array, không shell source từ input không?
21. Archive extraction có kiểm soát traversal, symlink, TOCTOU và expansion budget không?
22. Output có size, schema, type, length, numeric range và max nesting limits không?
23. Receiver có dùng job lease/tenant registry để xác minh output, không tin worker tự khai auth không?
24. Parser output có không thể chọn SQL/operator, file destination, executable hoặc outbound URL tùy ý không?
25. Metadata/title/text sau parse có được xử lý như untrusted khi vào DB/HTML/log/LLM không?
26. Có phân biệt parser rejection, infrastructure crash, timeout và policy failure không?
27. Retry/backoff có bounded và không replay vô hạn malicious inputs không?
28. Có idempotent commit và cancellation/deadline race handling không?
29. Warm pools/shared caches có test không rò giữa tenants/jobs không?
30. Error response/logs có stable reason codes, redaction, no raw documents/secrets không?
31. Có telemetry về forbidden file/network attempts, OOM, timeout và policy drift không?
32. Có test canary benign trong sandbox, không dùng production secrets/internal services không?
33. Có fuzzing/sanitizers cho native parsers và resource/property oracles không?
34. CI kiểm tra image digest, supply chain, policy manifest và runtime enforcement không?
35. Có staged rollout/rollback khi parser/framework/runtime nâng version không?
36. Policy exceptions có owner, expiry, phê duyệt và giới hạn quyền rõ không?
37. Có ADR với residual risks, alternatives, coverage gaps và người chịu trách nhiệm không?
38. Khi sandbox lỗi, có **fail closed**, không tự chạy lại parser trong API hoặc mở quyền broad không?

**Nguyên tắc cốt lõi:** **parser nguy cơ cao phải được đối xử như một thành phần có thể lỗi hoặc bị chi phối bởi dữ liệu không tin cậy**. Đừng chỉ thêm `try/catch` hoặc một container rồi gọi là an toàn: hãy chuyển parsing ra khỏi tiến trình API có secrets, giao **đúng một input đã xác thực quyền**, dùng **identity ít quyền + filesystem/network deny + resource quotas**, cố định parser features và chỉ nhận **typed bounded output**. Cô lập runtime giúp giảm blast radius, nhưng **không thay input validation, parameterization, output encoding hay authorization**. Độ an toàn của kiến trúc chỉ được xác nhận khi **cấu hình và hành vi runtime thực** đều vượt qua các kiểm thử isolation, cleanup, cross-tenant và side-effect đã định nghĩa.
