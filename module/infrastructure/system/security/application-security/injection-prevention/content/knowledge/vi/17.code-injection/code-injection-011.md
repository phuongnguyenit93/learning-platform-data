# Code execution least privilege: giới hạn đặc quyền khi phải thực thi mã

> **Chương:** Code injection  
> **Bài học:** Code execution least privilege  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **least privilege** trong bối cảnh thực thi mã và phân biệt phòng ngừa code injection với **giới hạn tác động khi thực thi đã xảy ra**.
2. Phân tích chuỗi quyền từ HTTP/API, application process, interpreter, worker, container/VM, hệ điều hành, filesystem, network, database đến dịch vụ bên ngoài.
3. Nhận diện những sink nguy hiểm như `eval`, `exec`, dynamic import, plugin loader, template evaluator và công cụ chạy lệnh; chọn cách loại bỏ hoặc thu hẹp tính năng trước khi nghĩ tới sandbox.
4. Thiết kế **capability/permission set tối thiểu** cho từng loại tác vụ, tenant và người dùng, thay vì cấp quyền chung của application server.
5. Áp dụng các lớp bảo vệ thực tế: tài khoản OS riêng, file permissions, process isolation, containers, seccomp, cgroups, network egress policy, token ngắn hạn, quotas và auditing.
6. Hiểu giới hạn của `shell=False`, `eval` với builtins bị loại bỏ, JavaScript `vm` và container thông thường; không nhầm các kỹ thuật này với một sandbox đáng tin cho mã đối kháng.
7. Kiểm thử **negative capabilities**: code chỉ được làm những việc đã cấp quyền và không thể truy cập secrets, file, network, process hay dữ liệu của tenant khác.

## 1. Code execution least privilege là gì?

**Code execution least privilege** là nguyên tắc chỉ cấp cho thành phần có thể thực thi mã **những quyền tối thiểu cần cho đúng tác vụ, trong thời gian tối thiểu và trên phạm vi tài nguyên tối thiểu**.

Đối tượng áp dụng có thể là:

- Application server chạy code do đội phát triển triển khai.
- Worker thực thi job nhận từ queue hoặc webhook.
- Process gọi executable/CLI từ backend.
- Plugin hoặc script do khách hàng/tích hợp cung cấp.
- Công cụ phân tích tài liệu có macro, template hoặc expression evaluator.
- Môi trường chạy notebook, code runner hoặc tác vụ sinh mã từ AI.
- Database routine hoặc hệ thống build/test chạy đoạn code từ repository.

Có hai tình huống cần phân biệt:

1. **Không có nhu cầu chạy mã không tin cậy.** Cách tốt nhất là không biến input thành code: dùng dữ liệu có schema, parser chỉ xử lý dữ liệu, query parameterization, allowlist và API có cấu trúc.
2. **Nghiệp vụ có nhu cầu chạy mã hoặc plugin có mức tin cậy thấp.** Phải có môi trường thực thi riêng, giới hạn quyền và đo lường hậu quả; không xem các phép kiểm tra string hoặc một tiến trình chạy chung là sandbox.

Least privilege làm giảm **blast radius** khi code injection, logic error hoặc supply-chain compromise xảy ra. Nó **không tự vá lỗ hổng injection**. Một interpreter có thể vẫn nhận cú pháp nguy hiểm, nhưng hệ thống được thiết kế để khả năng đọc bí mật, sửa dữ liệu hoặc truy cập hạ tầng bị thu hẹp tối đa.

## 2. Threat model: đầu vào nào có thể trở thành mã?

Trong một codebase, không chỉ `eval(request.body.code)` mới là điểm thực thi đáng chú ý.

| Nguồn/đường đi | Ví dụ | Sink hoặc quyền liên quan |
|---|---|---|
| HTTP form/JSON | Biểu thức điều kiện, đoạn code | `eval`, `Function`, `exec`, expression engine |
| File upload | Script, notebook, macro, tài liệu có nội dung thực thi | Interpreter, plugin hoặc converter |
| Database/queue | Config/script đã lưu từ trước | Job runner, dynamic module loader |
| Template | Mẫu email/report hoặc template người dùng tùy chỉnh | Template engine có quyền gọi function/object |
| Build/CI | Pull request, dependency, build script | Shell, package install scripts, test runner |
| LLM/agent output | Code fragment hoặc tool request do mô hình tạo | Code execution tool, shell, browser automation |
| Third-party plugin | Plugin package, callback hoặc dynamic import | Module loader, runtime và privileges |
| Data format | Payload của parser/deserializer có khả năng kích hoạt code | Unsafe deserialization hoặc custom hooks |

**Source** là nơi dữ liệu/logic chưa được tin cậy đi vào. **Sink** là nơi phần đó được diễn giải thành code hoặc thao tác có quyền.

Một thiết kế phải trả lời: *Nếu một đoạn mã trong thành phần này bị người tấn công kiểm soát hoàn toàn, nó có thể đọc, ghi, gửi đi và khởi chạy những gì?*

Đây là một giả định mạnh có chủ đích khi thiết kế isolation: không dựa vào niềm tin “mã không chứa từ khóa nguy hiểm” mà đánh giá **capability thực sự của runtime**.

## 3. Code injection khác OS command injection ở đâu?

**Code injection** xảy ra khi input trở thành code cho một môi trường thực thi, ví dụ JavaScript/Python interpreter, expression engine hoặc template engine mạnh. **OS command injection** là trường hợp đặc thù nơi chuỗi được shell/command interpreter hiểu như cú pháp.

Ví dụ code injection trong JavaScript:

```javascript
// Không an toàn: dữ liệu của client được đánh giá như JavaScript.
app.post("/calculate", (req, res) => {
  const result = eval(req.body.expression);
  res.json({ result });
});
```

Ví dụ OS command injection trong Python:

```python
# Không an toàn: một phần lệnh shell do client kiểm soát.
subprocess.run(
    "converter " + filename_from_request,
    shell=True
)
```

Hai ví dụ có interpreter khác nhau nhưng cùng nguyên nhân: **dữ liệu ngoài vượt trust boundary và trở thành cú pháp thực thi**.

**Phòng ngừa gốc:**

- Với bài toán tính toán: chỉ nhận phép toán/giá trị hữu hạn và tính bằng code ứng dụng, không `eval`.
- Với truy vấn: bind values và allowlist cấu trúc SQL/NoSQL/LDAP/XPath tương ứng.
- Với CLI: dùng executable cố định, argv riêng, kiểm soát option và quyền file.
- Với template: nội dung template do đội phát triển kiểm soát, biến dữ liệu không được kích hoạt những capability ngoài hợp đồng.

**Least privilege** là lớp sau đó: ngay cả khi còn lỗi ở sink, tiến trình không nên có quyền đọc secrets, sửa production DB hoặc truy cập toàn bộ network.

## 4. Quyền hiệu lực trải qua nhiều lớp

```text
Người dùng/tenant
   |
   | API authorization
   v
Application process
   |  danh tính OS, secrets, environment, DB credentials
   |
   | job request đã kiểm tra
   v
Isolated execution worker
   |  UID/GID riêng, process limits, filesystem policy
   |
   | container / sandbox / microVM
   v
Runtime interpreter
   |  module imports, syscalls, filesystem, network
   |
   +----> database        (role + row/tenant authorization)
   +----> object storage  (scoped credential/prefix)
   +----> network         (egress allowlist/deny)
   +----> secrets         (phải vắng mặt nếu không cần)
   +----> artifacts/log   (output validation/encoding)
```

Một lớp có thể đúng nhưng lớp khác quá rộng:

- API chỉ cho user tạo báo cáo, nhưng worker có **credential quản trị DB**.
- Container chạy non-root, nhưng được mount **Docker socket** hoặc host filesystem.
- Worker không có outbound HTTP trực tiếp, nhưng nhận **cloud token** có quyền gọi dịch vụ khác.
- Pod có CPU limit, nhưng có thể đọc secret qua environment và gửi ra **DNS hoặc log**.
- Sandbox không có network, nhưng output được hệ thống tin cậy **thực thi lại** dưới quyền cao.

Do đó, least privilege phải được đánh giá **end-to-end**, không chỉ xem một flag `runAsNonRoot` hoặc một giá trị `uid`.

## 5. Phương pháp thiết kế theo capability

**Capability** là quyền cụ thể cho phép một tác vụ làm một hành động trên một tài nguyên. Có thể mô hình hóa dưới dạng:

```text
Capability = (subject, action, resource, conditions, duration)
```

Ví dụ:

| Tác vụ | Capability thật sự cần | Không nên có |
|---|---|---|
| Tính toán số học | CPU và bộ nhớ giới hạn; trả một kết quả nhỏ | Network, secrets, quyền ghi filesystem |
| Chuyển đổi ảnh | Đọc một object đầu vào, ghi artifact vào thư mục tạm | Toàn bộ bucket, database credential, host filesystem |
| Kiểm thử bài lập trình | Đọc test fixture, dùng CPU/memory theo quota | Token CI, SSH key, outbound network tùy ý |
| Generate report | Đọc dữ liệu được phép theo tenant, ghi một file xuất | DDL, quyền cập nhật mọi bảng, list toàn bộ object storage |
| Gửi email theo workflow | Quyền gửi tới tập địa chỉ hợp lệ, template và quota cụ thể | Truy cập mọi mailbox, quyền xóa dữ liệu |
| Plugin xử lý dữ liệu | API host cung cấp những hàm tối thiểu | `fs`/`process`/`child_process` toàn quyền |

Một capability được coi là tối thiểu khi nó có:

1. **Đúng chủ thể:** mỗi worker/job class có principal riêng, không dùng tài khoản admin chung.
2. **Đúng tài nguyên:** một file hoặc prefix được phép, không phải cả volume.
3. **Đúng hành động:** đọc không đồng nghĩa quyền sửa, ghi file output không đồng nghĩa xóa.
4. **Đúng thời gian:** token/session hết hạn khi job kết thúc.
5. **Đúng điều kiện:** tenant, role, trạng thái job, size limit, domain allowlist.
6. **Có thể thu hồi/kiểm toán:** không tồn tại credential lâu dài khó phân biệt.

Đừng trao một đối tượng như `appContext` cho code plugin rồi kỳ vọng nó không gọi các method khác. Chỉ cung cấp những khả năng **được thiết kế như API hẹp**.

## 6. Thứ tự ưu tiên: loại bỏ interpreter trước khi sandbox

Không nên bắt đầu bằng “làm sao chạy `eval` an toàn?”. Trước tiên hãy hỏi liệu tính năng có thật sự cần chạy code tùy ý không.

Ví dụ API tính toán được phép cộng/trừ:

```json
{
  "operation": "add",
  "left": 12,
  "right": 5
}
```

Server tự map operation:

```javascript
function calculate(request) {
  if (!request || typeof request !== "object" ||
      Array.isArray(request)) {
    throw new Error("Invalid request");
  }
  const keys = Object.keys(request);
  if (keys.length !== 3 ||
      !["operation", "left", "right"].every(
        key => Object.prototype.hasOwnProperty.call(request, key)
      )) {
    throw new Error("Unexpected input fields");
  }

  const { operation, left, right } = request;
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new Error("Operands must be finite numbers");
  }

  if (operation === "add") return left + right;
  if (operation === "subtract") return left - right;
  throw new Error("Unsupported operation");
}
```

Cách này **không cần eval**, không mở capability filesystem/network/process và giới hạn rõ semantics. Với bài toán phức tạp hơn, có thể xây AST/DSL cho phép một tập node được xác định sẵn, kiểm tra kiểu, độ sâu, số node và thời gian thực thi.

**Nếu đã có DSL đủ dùng, tránh bổ sung “advanced mode: raw JavaScript/Python”** chỉ vì thuận tiện cho một số người dùng. Raw code làm thay đổi đáng kể threat model và yêu cầu isolation.

## 7. Khi thực sự cần chạy mã của người dùng

Một hệ thống chấm bài, notebook service hoặc product automation có thể có nhu cầu thực thi code. Khi đó, nên tách đường đi như sau:

```text
Authenticated API
     |
     v
Policy check + quota + job manifest
     |
     v
Queue chứa ID và tham số có schema
     |
     v
Sandbox scheduler (principal ít quyền)
     |
     v
Ephemeral isolated runner
     |  no secrets / no host mounts / limited resources
     |  isolated FS / network deny unless needed
     v
Capture bounded result + exit classification
     |
     v
Validate output/artifacts + owner/tenant
     |
     v
Store result + destroy runner + revoke tokens
```

**Tối thiểu hóa môi trường thực thi:**

- Một job trên một môi trường có vòng đời rõ và được xóa sau khi hoàn tất.
- Tài khoản điều khiển runner chỉ có quyền tạo/hủy những runner cần thiết.
- Runner không nhận service-account token, SSH key, database admin credential hay biến môi trường từ API server nếu không cần.
- Network mặc định deny; nếu phải bật, chỉ mở destination/protocol theo đúng use case.
- Input chỉ được cấp bằng cơ chế read-only/one-time, output ghi vào vùng có quota.
- Chặn privileged mode, host networking, host PID/IPC, hostPath nhạy cảm và access tới container runtime socket.
- Giới hạn thời gian, CPU, bộ nhớ, số tiến trình và disk/output.
- Host nhận kết quả như **dữ liệu không tin cậy**, không tự thực thi lại hoặc cấp quyền từ nội dung output.

Đây là kiến trúc phòng vệ theo lớp. Đối với mã **có ý đồ tấn công**, container thông thường chia sẻ kernel với host, nên phải cân nhắc sandbox mạnh hơn (microVM/VM riêng hoặc hệ thống chuyên dụng) tùy risk assessment.

## 8. Least privilege ở cấp hệ điều hành

Một process thông thường thừa hưởng nhiều quyền từ account và môi trường chạy:

- Quyền đọc/ghi theo UID, GID và permission/ACL.
- File descriptor và resource handle được parent mở sẵn.
- Biến môi trường, working directory, `PATH`.
- Process capabilities và các quyền kernel đặc biệt.
- Quyền network thông qua namespace/policy.
- Cơ chế truy cập token/key nằm trong home directory hoặc mount.

Thiết kế nên:

1. Chạy worker bằng **account chuyên dụng, không phải root/Administrator**.
2. Không tái sử dụng cùng UID/quyền rộng giữa các tenant không tin cậy nếu cần cách ly mạnh.
3. Tách thư mục input (chỉ đọc), workspace tạm và output; đặt permission đúng.
4. Đặt working directory và executable path do server quyết định; không cho input chọn `PATH`.
5. Không kế thừa file descriptors không cần thiết.
6. Thu hẹp OS capabilities và đặc quyền nâng quyền (ví dụ Linux no-new-privileges).
7. Hạn chế network, process creation, filesystem access theo cơ chế OS/sandbox thích hợp.
8. Dọn môi trường sau job và không tái sử dụng workspace chứa dữ liệu nhạy cảm.

**Chạy non-root là điều kiện quan trọng nhưng không phải đủ.** Một account non-root vẫn có thể đọc mọi tài nguyên mà account đó được cấp quyền hoặc truy cập dịch vụ mạng cùng vai trò.

## 9. Linux hardening: không cấp quyền qua syscall hay mount

Linux cung cấp nhiều lớp kiểm soát có mục đích khác nhau:

| Cơ chế | Giới hạn chủ đạo | Không tự giải quyết |
|---|---|---|
| UID/GID và file ACL | Quyền sở hữu file/process | App-level authorization, mọi bug kernel |
| Namespaces | Tách view process/mount/network/user… | Resource quotas và chính sách nghiệp vụ |
| cgroups | CPU, memory, process count, tài nguyên | Quyền đọc file hoặc quyền network |
| seccomp-BPF | Hạn chế tập system calls | Danh tính tenant, dữ liệu được phép |
| Linux capabilities | Tách những quyền đặc biệt của root | Lỗ hổng ở các tài nguyên non-root được phép |
| LSM như AppArmor/SELinux | Mandatory access control theo policy | Query/logic authorization trong app |
| Read-only filesystem | Hạn chế ghi vùng filesystem được mount | Đọc dữ liệu nhạy cảm, ghi vào mount khác |
| Network namespace/firewall | Giới hạn kết nối/egress | Exfil qua output/log hoặc kênh được cho phép |

Một ví dụ triển khai có thể kết hợp nhiều lớp: account không đặc quyền, capability drop, read-only image, tmpfs giới hạn, no-network, resource quotas và seccomp profile được kiểm thử. Không có một flag nào đủ chống mọi cách thoát sandbox.

Nếu môi trường có nguy cơ adversarial code execution cao, cần **isolation boundary được thiết kế chuyên biệt** và quy trình cập nhật kernel/runtime kịp thời, thay vì chỉ cấu hình vài option rồi tuyên bố “an toàn tuyệt đối”.

## 10. Container hardening: mẫu kiểm soát và giới hạn

Một container có thể được cấu hình để chạy một tác vụ ngắn, không cần network hoặc secrets.

```text
Container boundary
  - non-root UID/GID
  - root filesystem read-only
  - no Linux capabilities
  - no privilege escalation
  - no host mount / runtime socket
  - network disabled
  - tmpfs scratch with size quota
  - CPU, memory, PID and time limits
  - seccomp/LSM policy where supported
```

Ví dụ **minh họa cách khai báo khi dùng Docker CLI trong môi trường được quản trị**:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 256m \
  --cpus 1 \
  --pids-limit 64 \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  registry.example.invalid/sandbox-runner:reviewed \
  /app/runner --job /app/fixtures/safe-job.json
```

Đây là ví dụ **cấu hình hướng dẫn**, không phải lệnh production-ready: image/đường dẫn minh họa không tồn tại mặc định; trong triển khai thật phải có image được kiểm tra và pin digest, artifact đầu vào chỉ đọc, policy seccomp/LSM phù hợp, giới hạn log/output, quyền daemon và xử lý cleanup/timeout.

Một số điểm thường bị bỏ quên:

- Nếu account ứng dụng có quyền kết nối **Docker daemon socket**, nó có thể có đặc quyền rất lớn trên host tùy cấu hình. Không cấp socket cho mã không tin cậy.
- `--read-only` chỉ áp vào root filesystem; những mount/tmpfs khác vẫn có thể ghi.
- `--network none` hạn chế network của container, nhưng không ngăn việc đưa thông tin nhạy cảm ra **stdout/stderr/output artifact**.
- `--cap-drop ALL` không ngăn mọi hành động mà process non-root vốn có quyền.
- `--pids-limit` và cgroup memory limit cần phù hợp với workload, không thay timeout.
- Containers dùng kernel host; mã cố ý tấn công có thể yêu cầu microVM/VM mạnh hơn tùy threat model.

Không cho user tự chỉnh sửa flag Docker/Kubernetes hoặc mount volumes bằng JSON rồi coi container là sandbox: chính **orchestrator** phải kiểm soát cấu hình runner.

## 11. Kubernetes: Pod security context, service account và NetworkPolicy

Khi chạy code job trên Kubernetes, nhiều rủi ro xuất hiện từ **quyền của Pod** và những tài nguyên được tự động mount.

Ví dụ một phần cấu hình Pod cho một runner đã được kiểm soát:

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: runner
      image: registry.example.invalid/runner:reviewed
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "1"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "128Mi"
```

Đây là **đoạn spec minh họa**, chưa phải manifest Pod hoàn chỉnh. Triển khai thật cần image pin digest, security policy cấp cluster, quyền namespace và không có các mount/host features nhạy cảm.

Ví dụ NetworkPolicy mặc định **deny ingress và egress** cho những Pod có label `app=isolated-runner`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: runner-deny-network
spec:
  podSelector:
    matchLabels:
      app: isolated-runner
  policyTypes:
    - Ingress
    - Egress
```

Với manifest này, mọi Pod **đúng label** trong namespace bị chọn sẽ bị áp chính sách deny theo hướng tương ứng nếu plugin mạng **thực thi NetworkPolicy đúng cách**. Những kết nối thật sự cần thiết, kể cả DNS, phải có policy allow hẹp được thiết kế riêng.

Điểm review:

- `runAsNonRoot` không ngăn được quyền API cloud/DB nếu token vẫn có trong Pod.
- `automountServiceAccountToken: false` giúp giảm việc nhận Kubernetes API token không cần thiết; xem cả projected volumes hoặc credential khác được khai báo.
- NetworkPolicy cần **CNI hỗ trợ thực thi**; không mặc định môi trường cluster nào cũng enforcement như nhau.
- `readOnlyRootFilesystem` không hạn chế các writable volume đã mount.
- Namespace, Pod admission, RBAC và quyền create privileged Pods của scheduler là các **quyền điều khiển quan trọng**.
- Nếu mã đối kháng thực sự được chạy trong cluster nhiều tenant, xem xét cách ly mạnh hơn bằng node pool riêng hoặc VM-based sandbox.

## 12. Một code sandbox không nên có secrets

Một lỗi phổ biến là cho code không tin cậy chạy trong process hoặc container có sẵn:

```text
DATABASE_URL
CLOUD_ACCESS_KEY
JWT_SIGNING_SECRET
SSH_PRIVATE_KEY
GITHUB_TOKEN
SERVICE_ACCOUNT_TOKEN
INTERNAL_API_KEY
```

Nếu interpreter bị điều khiển, mã có thể đọc biến môi trường, file mounted, metadata hoặc runtime object đã được cung cấp. Chặn từ khóa `process.env` hoặc `os.environ` trong source text không đủ: có nhiều đường đọc dữ liệu khác nhau.

Nguyên tắc:

1. **Không đưa secrets vào runner** trừ khi bản thân tác vụ bắt buộc cần chúng.
2. Nếu cần API access, cấp **credential có scope hẹp, thời hạn ngắn, ràng buộc job/tenant**, không dùng master credential.
3. Không truyền credential qua command-line arguments vì có thể lộ qua process inspection/logging.
4. Không mount home directory, token file hay credential cache của máy chủ.
5. Không cho runner truy cập metadata endpoint hoặc secret manager nếu không phải capability đã cho phép.
6. Tách key ký số/authentication, secrets của production và quyền deploy khỏi môi trường code runner.
7. Khi hủy job, thu hồi token và xóa workspace/artifact tạm theo chính sách.

**Secrets không có trong runner** là phòng vệ mạnh hơn việc “hy vọng mã lạ không gọi API đọc secrets”.

## 13. Least privilege đối với network và data exfiltration

Giới hạn network không chỉ là chặn kết nối Internet trực tiếp. Hãy xem xét:

- DNS, proxy, internal service mesh, metadata endpoints.
- Database và cache trong private network.
- Object storage endpoint và signed URLs.
- Các công cụ nhận URL, gọi webhook, load module/asset từ xa.
- Output channels như logs, job results, artifact upload.
- Tính năng redirect và các protocol ngoài HTTP(S).

Một job chỉ tạo kết quả số học thường **không cần network**. Một job chuyển đổi ảnh đọc object storage có thể chỉ cần **một API cấp input** và **một API ghi output đã giới hạn**, tốt nhất thông qua broker server thay vì trao quyền egress toàn bộ.

**Không mặc định rằng “không có egress” đồng nghĩa không thể tiết lộ dữ liệu.** Nếu runner được phép trả chuỗi dài vào một endpoint kết quả, nó có thể đưa dữ liệu nhạy cảm ra kênh đó nếu dữ liệu đã ở trong sandbox.

Các bước bổ sung:

- Đưa vào runner **chỉ dữ liệu tối thiểu**, có thể redaction trước.
- Giới hạn schema/kích thước output, log và artifact; validate tại broker.
- Tách tenant, dùng ACL trên artifact và retention ngắn.
- Nếu egress cần thiết, giới hạn destination, protocol, redirect và DNS theo năng lực triển khai.
- Quan sát egress anomalies, nhưng giám sát không thay chính sách chặn.

## 14. Filesystem: phạm vi đọc/ghi và artifact

Một code runner có thể không có quyền root nhưng vẫn đọc hoặc ghi dữ liệu nhạy cảm trong workspace được mount.

Thiết kế thư mục ví dụ:

```text
/runner/
  input/       # read-only, đúng job
  work/        # scratch quota, chỉ job hiện tại
  output/      # writable, chỉ artifact đã định
  tools/       # executable và dependency đáng tin, read-only
```

Yêu cầu:

- Input đúng user/tenant; không dùng thư mục chung cho nhiều job khi chưa có ACL và isolation.
- Output ghi vào thư mục do scheduler tạo, không nhận absolute path tùy ý từ code/request.
- Không mount `/var/run/docker.sock`, host `/etc`, service credential hoặc source repo chứa secret.
- Từ chối/kiểm soát symlink, hardlink, path traversal và đổi file giữa validate/open theo threat model.
- Dùng file handle/dirfd và sandbox policy nếu cần phòng chống race.
- Dọn scratch sau job; không tái sử dụng volumes mà không xóa dữ liệu cũ.
- Đối với file zip/tar đầu vào và output, kiểm soát path extraction, symlink và tổng kích thước sau giải nén.

**Read-only filesystem** bảo vệ khỏi một số dạng ghi, nhưng code vẫn có thể **đọc và gửi dữ liệu** mà process nhìn thấy, nên danh sách mount và quyền đọc rất quan trọng.

## 15. Database: DB role của code runner phải khác application admin

Một worker có thể được “sandbox” ở OS nhưng vẫn có credential kết nối database với quyền quá rộng. Khi đó, code injection có thể đổi dữ liệu bằng API hợp lệ thay vì cần thoát container.

Ví dụ nguyên tắc cấp quyền:

| Thành phần | DB capability cần thiết | Tránh |
|---|---|---|
| Search widget | Đọc các view đã công bố, query giới hạn tenant | `DROP`, `ALTER`, update |
| Report runner | Read-only theo tenant/role; giới hạn timeout/row | DB superuser, bypass RLS |
| Job cập nhật trạng thái | Một thao tác cập nhật hẹp, scope được kiểm tra | `UPDATE` mọi bảng |
| Plugin tùy biến | Không có DB credential; dùng broker API có quyền | Kết nối trực tiếp production DB |
| Migration runner | DDL qua pipeline chuyên biệt | Chạy DDL từ user-provided script trong request |

Một số cách triển khai:

- Database principal riêng theo tác vụ, không dùng cùng role cho app, migration, runner.
- View/stored procedure/row-level security khi phù hợp với DBMS, có kiểm tra owner/definer.
- Bind query values, allowlist cấu trúc động; least privilege **không thay SQLi prevention**.
- Connection pool và network path riêng, giới hạn query timeout, row count và concurrent connections.
- Không cho runner chạy arbitrary SQL chỉ vì dùng credential read-only: nó vẫn có thể đọc nhiều dữ liệu không cần thiết.

**Read-only không có nghĩa không nguy hiểm.** Quyền đọc dữ liệu nhạy cảm hoặc truy vấn rất nặng có thể gây rò rỉ và từ chối dịch vụ.

## 16. Python: không coi eval với builtins rỗng là sandbox

Một anti-pattern:

```python
# KHÔNG dùng để chạy Python không tin cậy.
result = eval(user_expression, {"__builtins__": {}})
```

Loại bỏ `__builtins__` trong một namespace không tạo ranh giới an toàn với một ngôn ngữ động có reflection, object model và nhiều đường truy cập runtime. Tương tự, tự blacklist từ khóa như `import`, `open`, `exec` có thể bỏ sót ngữ nghĩa khác và dễ bị bypass.

Nếu nghiệp vụ chỉ cần một biểu thức số học đơn giản, chọn:

1. Parser riêng có grammar hạn chế.
2. AST validator chỉ cho phép node và operator cụ thể.
3. Giới hạn số node, độ sâu, độ lớn số, thời gian/CPU.
4. Evaluator tự thực hiện phép toán trên dữ liệu đã validate, **không** chạy arbitrary Python AST/code object.

Ví dụ cho phép cộng/trừ số nguyên, không dùng `eval`:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Calc:
    op: str
    left: int
    right: int

def execute_calc(request: Calc) -> int:
    if type(request.left) is not int or type(request.right) is not int:
        raise ValueError("Operands must be integers")
    if not (-1_000_000 <= request.left <= 1_000_000):
        raise ValueError("Left operand out of range")
    if not (-1_000_000 <= request.right <= 1_000_000):
        raise ValueError("Right operand out of range")

    if request.op == "add":
        return request.left + request.right
    if request.op == "subtract":
        return request.left - request.right
    raise ValueError("Unsupported operation")
```

Giới hạn ở đây nhằm kiểm soát **bài toán nhỏ** và minh họa DSL. Nếu hệ thống có kiểu số lớn, float, hàm hoặc phép toán phức tạp, cần thiết kế contract riêng thay vì bật Python eval.

## 17. Node.js: vm, Function và plugin sandbox không mặc nhiên an toàn

Một anti-pattern JavaScript:

```javascript
const result = new Function(
  "input",
  "return " + request.expression
)(request.value);
```

`Function` tạo function từ source text; nó là **code execution**, không phải parser dữ liệu. `eval` và dynamic module loading có những rủi ro tương tự khi source hoặc module ID được điều khiển bởi người ngoài.

Node.js có module `node:vm` để tạo các context thực thi JavaScript, nhưng **không nên coi nó là ranh giới bảo mật cho mã không tin cậy**, đặc biệt khi code có ý đồ tấn công và cùng process/runtime.

Nguyên tắc:

- Không cung cấp `require`/`process`/`fs`/`child_process` hoặc object host mạnh cho plugin chưa được tin cậy.
- Không dựa vào một object freeze hoặc một context VM thuần túy làm sandbox đối kháng.
- Tách worker ra process/VM/container theo threat model; cấp capability tối thiểu tại OS/orchestrator.
- Đừng cho plugin nhận token hoặc network nếu không cần.
- Xem mọi output/result của plugin như dữ liệu không tin cậy.

Một API plugin an toàn hơn có thể nhận **manifest dữ liệu** và cung cấp một tập thao tác nhỏ:

```json
{
  "pluginId": "format-summary",
  "inputArtifactId": "artifact-123",
  "options": {
    "style": "compact"
  }
}
```

Server phải kiểm tra `pluginId` từ allowlist, quyền caller với artifact, schema `options` và capability của plugin trước khi dispatch. Không cho người dùng gửi raw `modulePath` hoặc `code` rồi chạy trong application process chính.

## 18. Gọi subprocess: least privilege khác shell=False

Một ứng dụng cần dùng converter để chuyển đổi file nên có **executable cố định và argv rõ ràng**, trước cả khi áp sandbox.

```python
import os
import subprocess

CONVERTER = "/usr/local/bin/safe-converter"
WORKDIR = "/work/job"

def convert(input_path: str, output_path: str) -> None:
    argv = [
        CONVERTER,
        "--input", input_path,
        "--output", output_path
    ]

    subprocess.run(
        argv,
        shell=False,
        cwd=WORKDIR,
        env={
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
        },
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=10,
        check=True
    )
```

Đoạn này chỉ minh họa **cách khởi chạy**, chưa đủ thành implementation production. Trước khi gọi:

- `input_path` và `output_path` phải do server cấp dựa trên job/tenant đã xác thực; kiểm tra path/symlink và collision theo policy.
- Parser CLI của `safe-converter` phải được kiểm tra: có thể cần `--`, option form thích hợp hoặc input qua file descriptor, không cho giá trị trở thành option.
- Environment có thể cần bổ sung biến runtime cần thiết; cấu hình cố định phải được test theo OS.
- Không tùy tiện `check=True` nếu tool có exit code nghiệp vụ khác 0; phân loại theo contract.
- Phải quản lý output, timeout, partial files, signal và process tree theo rủi ro.
- **Quan trọng:** `subprocess.run` tự nó **không hạ đặc quyền**. Tiến trình con thừa hưởng quyền phù hợp của parent. Phải chạy ứng dụng/worker bằng account hạn chế hoặc thông qua scheduler có isolation.

Nếu executable nhận trực tiếp dữ liệu không tin cậy (file parser, image converter), ngay cả khi argv an toàn, bản thân parser đó có thể có lỗ hổng. Least privilege lúc này giới hạn tác động của việc thực thi mã phát sinh bên trong tool.

## 19. CI/CD và build pipelines: code từ pull request là code chưa tin cậy

Một repository public hoặc một hệ thống cho cộng tác viên gửi pull request có thể chạy tests, package scripts, code generators và build tools. Những bước đó là **code execution**.

Rủi ro thường gặp:

- Job chạy code PR nhưng có **token ghi repository, secrets deploy hoặc cloud credentials**.
- Job có thể publish artifact/release hoặc sửa branch.
- Script build có quyền trên runner dùng chung chứa cached credentials.
- Worker chạy privileged container hoặc có quyền host runtime.
- Event/workflow có semantics cho phép code từ fork tiếp cận privileged context.
- Một artifact từ build chưa tin cậy được pipeline deployment tin và thực thi lại dưới quyền cao.

Nguyên tắc triển khai:

1. Tách **CI chạy code chưa tin cậy** và **deployment job có secrets**.
2. Không cấp deploy credentials cho untrusted PR job.
3. Chỉ cấp token read-only và permissions cần thiết; hạn chế hoặc tắt credential persistence nếu không cần.
4. Chạy trên runner cô lập/ephemeral, không chia sẻ secrets qua workspace/cache.
5. Không checkout rồi thực thi code không tin cậy trong privileged workflow context.
6. Artifact được xác minh, ký/kiểm tra provenance theo nhu cầu trước khi dùng trong pipeline có quyền cao.
7. Workflow changes và package scripts phải được review như code có quyền thực thi.

**Không có flag chung bảo đảm an toàn cho mọi nhà cung cấp CI**. Cần hiểu event semantics, token permissions, secrets exposure và runner isolation của nền tảng đang dùng.

## 20. LLM và tool execution: prompt injection có thể dẫn tới code execution

Nếu agent đọc tài liệu, email hoặc trang web không tin cậy, rồi được quyền gọi tool `run_code` hoặc `exec_shell`, nội dung trong nguồn dữ liệu có thể chứa chỉ thị nhằm kích hoạt hành động ngoài ý định.

Đường đi:

```text
Untrusted document / web page / RAG result
                    |
                    v
               LLM/agent
                    |
                    v
      Tool request / generated code
                    |
                    v
       Server-side policy/authorization
                    |
                    v
        Sandboxed execution worker
                    |
                    v
        Output/side effects validated
```

Các lớp kiểm soát:

- Không xem văn bản được truy xuất là chỉ thị có quyền cao.
- Tool chỉ nhận **schema và operation được phép**, không mặc định cho thực thi shell tùy ý.
- Server kiểm tra quyền actor, tenant, tài nguyên, mục tiêu và tham số trước tool call.
- Tool có quyền tối thiểu, timeout/quota và network/FS scope hẹp.
- Hành động có rủi ro cao cần cơ chế phê duyệt phù hợp; không để nội dung bên ngoài tự tạo quyền.
- Output của tool quay lại agent vẫn là dữ liệu không tin cậy và phải được xử lý theo sink tiếp theo.

**Prompt instruction filtering không thay sandbox**, cũng như container isolation không thay authorization trước khi agent gửi lệnh.

## 21. Mã được ủy quyền chạy vẫn có thể bị chèn mã ở sink thứ hai

Một worker có thể được phép chạy Python để xử lý dữ liệu nhưng sau đó sử dụng dữ liệu kết quả theo cách nguy hiểm:

```text
Untrusted user code
       |
       v
Sandbox trả JSON/CSV/HTML/text
       |
       v
Trusted application
       |
       +--> eval(result.expression)        # code injection vòng hai
       +--> SQL string concat             # SQL injection
       +--> shell command concat          # OS command injection
       +--> render as raw HTML            # XSS
       +--> trust as agent instructions   # prompt injection
```

Giới hạn quyền của runner chưa đủ nếu **broker đáng tin lại cấp quyền cho output**.

Do đó, cần:

- Định nghĩa schema output, loại dữ liệu, kích thước, encoding và field allowlist.
- Không eval/execute output, không tin raw HTML hoặc template string.
- Sử dụng parameterization và output encoding theo sink.
- Kiểm tra artifact path và content type, hạn chế archive traversal, file upload và nội dung active.
- Giữ provenance: kết quả của untrusted runner vẫn bị gắn mức tin cậy thấp.
- Không sử dụng kết quả như source policy hoặc quyết định cấp quyền mà không có validation server-side.

Điều này đặc biệt quan trọng với code runner đa tenant hoặc agent tự động hóa nhiều bước.

## 22. Tài nguyên: không để mã chạy vô hạn

Ngay cả khi runner không thể đọc secret hoặc truy cập network, mã chưa tin cậy có thể:

- Chạy vòng lặp vô hạn.
- Dùng CPU quá mức hoặc tạo nhiều thread/process.
- Chiếm toàn bộ memory.
- Ghi log/output cực lớn.
- Tạo file tạm chiếm disk.
- Mở quá nhiều file descriptors hoặc socket nếu không chặn.
- Cố treo bằng sleep, blocking IO hoặc child process không kết thúc.

Least privilege ở đây là **quyền sử dụng tài nguyên có hạn**:

| Tài nguyên | Biện pháp |
|---|---|
| CPU | Quota/time slices, tính chi phí từng job |
| Memory | Memory limit và OOM handling |
| PID/thread | Process count limit; hạn chế fork bomb |
| Time | Wall-clock timeout; cleanup process tree |
| Filesystem | Quota disk/temp, inode/size limits |
| Output | Giới hạn stdout/stderr bytes và artifact size |
| Network | Egress deny hoặc per-destination quotas |
| Concurrency | Per-user/tenant queue, slot và rate limit |
| Cost | Budget theo tenant, khả năng cancel và audit |

**Timeout ở API không bảo đảm child process đã chết.** Scheduler phải xử lý process tree/container lifecycle, các file tạm còn lại và tác động một phần sau timeout.

## 23. Quyền theo tenant: isolation phải tồn tại cả trước và sau sandbox

Một hệ thống multi-tenant có thể chạy code đúng isolation OS nhưng vẫn cấp dữ liệu đầu vào của tenant khác hoặc xuất artifact sai ACL.

Ví dụ chuỗi nghiệp vụ:

```text
Caller A
   |
   v
Authorization job + inputArtifactId
   |
   v
Broker lấy object thuộc tenant A
   |
   v
Ephemeral runner A
   |
   v
Output artifact tạm thuộc tenant A
   |
   v
Broker kiểm tra kết quả, gắn owner/ACL
   |
   v
Caller A chỉ nhận artifact của A
```

Test cần chứng minh:

- Caller A không thể chỉ định object hoặc job của tenant B.
- Runner không có shared volume giữa A và B.
- Token của job A không liệt kê/đọc object của B.
- Output/log/cache/artifact không bị tái sử dụng hoặc xem bởi B.
- Job ID và signed URL không tạo đường đọc chéo tenant.
- Khi runner lỗi hoặc bị hủy, dữ liệu không còn sót trong workspace được cấp lại.
- Việc **đổi tham số job** không thể nâng cấp quyền hoặc mở network tùy ý.

**Isolation nền tảng và authorization nghiệp vụ là hai lớp khác nhau.** Một file nằm trong container riêng nhưng được broker trả cho sai người vẫn là rò rỉ dữ liệu.

## 24. Kiểm thử least privilege bằng negative capabilities

Đừng chỉ kiểm tra rằng tác vụ hợp lệ chạy được. Cần kiểm tra **những hành động runner không được phép**.

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Code cố đọc biến môi trường bí mật không được cấp | Không thấy bí mật; không có token trong environment |
| Code cố truy cập file ngoài workspace | Bị OS/sandbox chặn |
| Code cố ghi vào root filesystem read-only | Bị từ chối, trừ mount được phép |
| Code cố ghi file output ngoài quota | Bị giới hạn; job lỗi có kiểm soát |
| Code cố mở kết nối outbound khi network deny | Kết nối không được thiết lập |
| Code cố truy cập metadata endpoint | Không tới được |
| Code cố sinh số lượng lớn process | Bị PID quota chặn/đóng job |
| Code chạy vòng lặp quá lâu | Timeout và cleanup |
| Code dùng quá nhiều memory | Memory quota kích hoạt; không làm hỏng host |
| Code cố đọc input của tenant khác | Không có mount/credential hoặc quyền truy cập |
| Code cố gọi API điều khiển orchestration | Không có token/socket hoặc RBAC không cho phép |
| Code trả HTML/script trong result | Broker coi là dữ liệu; output encode/sanitize phù hợp |
| Code ghi stdout chứa secret giả hoặc xuống dòng | Log redaction/encoding và giới hạn kích thước |
| Job lỗi sau khi ghi một phần artifact | Artifact chưa hoàn tất không được publish |
| Runner được tạo lại | Không kế thừa dữ liệu hoặc quyền job trước |

Khi chạy những kiểm thử này, dùng **fixtures vô hại và môi trường được cấp phép**. Không cần dùng lệnh tấn công thực tế vào production để chứng minh isolation.

### 24.1. Quan sát thật, không suy luận chỉ từ cấu hình

Một manifest có `readOnlyRootFilesystem` hoặc `automountServiceAccountToken: false` là **đầu vào cấu hình**, chưa phải bằng chứng enforcement trong mọi môi trường.

Nên xác minh bằng integration test:

- Runtime process đang chạy UID/GID nào.
- Có mount/token/secrets thực tế nào.
- NetworkPolicy có được enforce bởi CNI.
- Writable volumes và thư mục tạm có đúng quota.
- Các quyền cloud IAM/DB được truy cập qua credential thật.
- Hệ thống giữ quyền sau restart/deploy như đã thiết kế.

Cần tránh log nội dung secrets trong quá trình test. Kiểm tra **sự vắng mặt hoặc việc bị từ chối**, không in ra key để “xác nhận có secret”.

## 25. Case study: dịch vụ chạy mã để tạo biểu đồ

### Bối cảnh

Một ứng dụng cho phép người dùng gửi công thức hoặc code để tạo biểu đồ. Phiên bản ban đầu có API server nhận Python source rồi gọi `exec` ngay trong web process; process này có DB credential, object-storage token và network nội bộ.

### Vấn đề

```text
User-supplied code
        |
        v
exec() trong API process
        |
        +--> đọc biến môi trường DB/password
        +--> đọc file config/source/secrets
        +--> truy cập internal network
        +--> sửa database bằng credential ứng dụng
        +--> block event/request worker
```

Dù nhóm phát triển lọc vài từ khóa, Python là ngôn ngữ có khả năng reflection và nhiều đường thực thi. Đây không phải ranh giới bảo mật đáng tin.

### Thiết kế cải thiện mức 1: loại bỏ thực thi tùy ý

Nếu sản phẩm chỉ cần biểu đồ cơ bản, API nhận DSL:

```json
{
  "chartType": "bar",
  "xField": "month",
  "yField": "revenue",
  "aggregation": "sum"
}
```

Server validate field/operator, kiểm tra quyền dữ liệu rồi tự tính toán/vẽ biểu đồ. Không có tùy chọn raw Python trong request.

### Thiết kế cải thiện mức 2: nếu buộc phải hỗ trợ code

- API chỉ ghi code/job manifest vào queue và kiểm tra quyền/quota.
- Mỗi job chạy trong sandbox ephemeral được quản lý độc lập với web server.
- Runner không có DB credential hay cloud secret; broker chỉ cấp dữ liệu tối thiểu đã lọc.
- File input read-only, output vào scratch quota; không có host mounts, runtime socket hoặc egress tùy ý.
- CPU/memory/PID/wall-time/output bị giới hạn; runner bị hủy khi hoàn thành.
- Broker chỉ nhận file biểu đồ hợp lệ, kiểm tra kích thước/định dạng và xuất theo ACL tenant.
- Không hiển thị log/source/output như raw HTML; có output encoding và secret redaction phù hợp.
- Integration test chứng minh không truy cập được tài nguyên ngoài scope.

### Thực tế cần đánh đổi

Nếu cho người dùng chạy **Python tùy ý với thư viện bên thứ ba**, container isolation có thể không đủ cho threat model nhiều tenant đối kháng. Cân nhắc microVM/VM hoặc dịch vụ code sandbox chuyên dụng, cập nhật runtime và host, tách workload/node và đánh giá rủi ro escape.

**Bài học:** giải pháp đúng không phải “exec an toàn nhờ một regex” mà là **giảm tính năng đến mức cần thiết**, rồi giới hạn capability của từng thành phần trong kiến trúc.

## 26. Những hiểu nhầm thường gặp

### “Đã chạy non-root nên code injection không nguy hiểm”

Sai. Non-root vẫn có thể đọc những file, environment variables, token và dịch vụ mà account được phép. Phải kiểm tra toàn bộ capability.

### “Docker container tự động là sandbox an toàn cho mọi mã”

Sai. Container chia sẻ kernel host, có thể có mounted credentials, Docker socket, quyền network hoặc privileged mode. Threat model đối kháng có thể cần isolation mạnh hơn.

### “Bật readOnlyRootFilesystem là không thể ghi dữ liệu”

Sai. Writable volumes, tmpfs, network và output channels vẫn tồn tại. Cũng không ngăn đọc file nhạy cảm được mount.

### “Chặn Internet là không thể rò rỉ dữ liệu”

Sai. Data exfil có thể xảy ra qua artifact, logs, response hoặc kênh nội bộ đã được cho phép; input tối thiểu và output validation vẫn cần.

### “Bỏ __builtins__ trong eval là đã an toàn”

Sai. Đây không phải sandbox đáng tin cho Python không tin cậy. Ưu tiên DSL/parser có giới hạn hoặc isolation ngoài process khi thực sự cần code execution.

### “Node vm chạy trong context riêng nên đủ chống code đối kháng”

Sai. `node:vm` không được thiết kế như một security boundary đầy đủ cho code không tin cậy. Cần isolation đúng threat model.

### “Code injection chỉ cần lọc vài keyword nguy hiểm”

Sai. Ngôn ngữ có nhiều cách biểu diễn cùng hành động; blacklist ký tự/từ khóa không thể chứng minh sandbox an toàn. Giải pháp là không chạy raw code hoặc kiểm soát capability ở runtime.

### “Least privilege tự sửa được code injection”

Sai. Nó giảm phạm vi hậu quả, không thay việc tách dữ liệu khỏi cú pháp hoặc vá lỗ hổng thực thi code.

### “Một container không có quyền DB admin là đã đủ”

Chưa đủ. Credential read-only có thể đọc dữ liệu nhạy cảm; service account token, object storage, network, mounted files và output đều cần kiểm tra.

### “Runner bị timeout nghĩa là không có side effect”

Sai. Code có thể đã ghi artifact, gọi API hoặc spawn child trước khi bị hủy. Cần cleanup, idempotency và đối soát.

### “Code do agent/LLM sinh ra là đáng tin”

Sai. Kết quả mô hình hoặc tài liệu được truy xuất có thể chứa chỉ thị/cú pháp ngoài ý định. Tool phải có schema, authorization và sandbox; không nâng mức tin cậy của output.

## 27. Quy trình triển khai theo từng bước

1. **Kiểm kê sinks:** `eval`/`exec`/`Function`, dynamic import, template interpreter, unsafe deserializer, job runner, subprocess, SQL UDF và plugin hooks.
2. **Phân loại nguồn:** mã do team quản lý, dependency, người dùng, đối tác, CI PR, dữ liệu từ queue/DB và output agent.
3. **Bỏ mã động khi có thể:** thay bằng allowlisted operation, AST/DSL hoặc thư viện trực tiếp.
4. **Định nghĩa capabilities theo use case:** tài nguyên, hành động, principal, điều kiện và thời hạn.
5. **Tách thực thi:** không chạy code không tin cậy trong web/API process; dùng runner riêng với isolation phù hợp.
6. **Thu hẹp quyền OS/container:** non-root, read-only rootfs, không host mounts, capabilities drop, seccomp/LSM và network policy.
7. **Loại bỏ secrets:** không mount/token/env không cần; nếu có quyền, dùng credential ngắn hạn giới hạn phạm vi.
8. **Giới hạn tài nguyên:** CPU, memory, PID, disk, time, output và concurrency.
9. **Bảo vệ dữ liệu tenant:** kiểm tra input ownership trước runner; output ACL sau runner.
10. **Chặn injection ở ranh giới khác:** parameterization, allowlist SQL/LDAP/XPath, argv và output encoding.
11. **Test negative capabilities** trong sandbox theo runtime/OS thật, bao gồm các đường secret/file/network/DB.
12. **Giám sát:** audit job, request ID, hành động bị từ chối, quota hits, sandbox exceptions và cleanup failures; không log secrets.
13. **Cập nhật runtime và quyền:** review khi thay image, kernel, container runtime, IAM policy, plugin hoặc thư viện.
14. **Lặp lại threat modeling:** mỗi capability mới như network, filesystem writable hoặc module import có thể làm thay đổi toàn bộ đánh giá.

## 28. Checklist cho code review và kiểm thử

- [ ] Tính năng có thật sự cần chạy mã động không, hay có thể dùng DSL/operation whitelist?
- [ ] Đã tìm tất cả vị trí input có thể trở thành code, template, command hoặc plugin source?
- [ ] Không dùng regex/keyword blacklist như biện pháp chống code injection chính?
- [ ] Không chạy code không tin cậy trong cùng process với web/API server hoặc secrets?
- [ ] Mỗi loại job có **capability matrix** rõ: actor, action, resource, duration?
- [ ] Runner có UID/GID không đặc quyền và OS policy tối thiểu?
- [ ] Không cấp privileged mode, host mount nhạy cảm, Docker socket hoặc service token không cần?
- [ ] Filesystem/mounts chỉ có đúng input, scratch và output; read-only ở nơi thích hợp?
- [ ] Network mặc định deny và egress policy được kiểm thử enforcement thực tế?
- [ ] Secrets/DB/cloud credentials vắng mặt hoặc ngắn hạn, scoped đúng job?
- [ ] Database role và tenant authorization không bị hợp nhất với quyền của runner?
- [ ] Có resource limits cho CPU, memory, PID, disk, timeout, output và concurrency?
- [ ] Runner được cleanup đúng, không để process/grandchild hoặc file tạm sau timeout?
- [ ] Không coi `vm`, `eval` không builtins, container non-root hay `shell=False` là sandbox hoàn chỉnh?
- [ ] Có phân biệt code execution, OS command injection, argument injection và unsafe deserialization?
- [ ] Output và artifact từ runner vẫn được coi là không tin cậy; có schema/encoding/ACL?
- [ ] Test chứng minh secrets, host files, network, DB ngoài scope **không thể truy cập**?
- [ ] Có test multi-tenant, rollback/partial side effects, quotas và runner lifecycle?
- [ ] Có review CI permissions, runner isolation, untrusted PR code và deployment secrets?
- [ ] Có audit và cảnh báo theo mức độ nhạy cảm, không ghi raw tokens hoặc dữ liệu riêng tư vào log?
- [ ] Với mã đối kháng, đã đánh giá nhu cầu microVM/VM/sandbox chuyên dụng và patch policy?
- [ ] Những thay đổi capabilities, image, quyền hoặc egress đều phải kèm regression tests?

## 29. Liên hệ các nhóm injection trong module

Least privilege là lớp **giảm hậu quả** bổ trợ cho phòng vệ **đúng parser/ngữ cảnh**.

| Nhóm | Ngăn dữ liệu biến thành cú pháp | Giới hạn quyền khi có lỗi |
|---|---|---|
| **Code injection** | Bỏ `eval/exec`, dùng DSL/AST; không chạy raw code | Worker/process isolation, token/FS/network hạn chế |
| **OS command injection** | Truyền executable/argv; tránh shell string | OS account ít quyền, resource limits |
| **Argument injection** | Kiểm soát option/subcommand/response file | Không cho CLI truy cập file, network ngoài scope |
| **SQL injection** | Prepared statements/bind; allowlist identifier | DB role tối thiểu, RLS/tenant authorization |
| **NoSQL injection** | Schema/DSL filter, reject unexpected operator | Collection/field scope, network và role giới hạn |
| **LDAP injection** | Filter arguments/escape theo grammar, DN builder | LDAP bind account chỉ có quyền cần thiết |
| **XPath/XQuery injection** | Bind variable và query templates | XML document/collection access và engine capabilities |
| **Template injection** | Template đáng tin, data variable | Template engine ít capability, sandbox nếu cần |
| **XSS** | Output encoding theo HTML/DOM context | CSP và phân quyền phiên để giảm tác động |
| **Prompt injection** | Không nâng cấp nguồn dữ liệu thành instructions | Tool schema, server authorization, scoped execution |

Không dùng isolation để thay thế validation/query parameterization; cũng không xem việc dùng đúng parser API là đủ khi interpreter đang có quyền quản trị quá rộng.

## 30. Tổng kết

**Code execution least privilege** là tư duy thiết kế trong đó thành phần thực thi mã **chỉ có đúng quyền, dữ liệu và tài nguyên cần thiết cho một tác vụ**, với thời hạn ngắn, không có secrets hoặc đường truy cập dư thừa. Phòng vệ này đặc biệt quan trọng khi ứng dụng phải chạy plugin, script người dùng, code do agent sinh ra hoặc xử lý file có nguy cơ khai thác lỗi parser.

Thứ tự ưu tiên là: **loại bỏ code execution không cần thiết; giữ dữ liệu tách khỏi cú pháp; giới hạn capabilities khi buộc phải thực thi; xác minh negative permissions bằng test thực tế; và tiếp tục coi output là không tin cậy**. Một worker non-root hoặc container read-only là lớp bảo vệ hữu ích nhưng **không phải chứng nhận sandbox tuyệt đối**. Ranh giới an toàn phải bao trùm identity, filesystem, network, secrets, database, tenant, quotas và toàn bộ đường đi của dữ liệu.
