# Cách ly bằng tiến trình, container và máy ảo có giới hạn khác nhau

Trong module `DEVSECOPS_PIPELINE_SECURITY`, runner thực thi mã nguồn, workflow, action, dependency và công cụ build trước khi tạo artifact phát hành. Mã chạy trong CI có thể đến từ pull request, package bên ngoài, script build hoặc plugin mà nhóm không kiểm soát hoàn toàn. Nếu nhiều job hoặc nhiều mức độ tin cậy cùng dùng một môi trường thực thi, mã của job này có thể tìm cách đọc dữ liệu, chiếm tài nguyên hoặc tác động đến job khác. Vì vậy, cách ly thực thi là một ranh giới bảo mật quan trọng trong pipeline.

Ba cơ chế thường gặp là **cách ly theo tiến trình**, **container** và **máy ảo (VM)**. Chúng có chi phí và mức bảo vệ khác nhau. Tiến trình thường chia sẻ kernel và không gian hệ thống của máy chủ; container bổ sung namespace, cgroup và cơ chế kiểm soát của kernel nhưng vẫn dùng chung kernel host; VM có kernel guest riêng và ranh giới ảo hóa phần cứng, thường phù hợp hơn khi cần cách ly workload có mức tin cậy khác nhau. Không cơ chế nào tự động bảo đảm an toàn nếu runner vẫn cấp secret quá rộng, mount tài nguyên nhạy cảm hoặc cho phép truy cập mạng không cần thiết.

## 1. Vì sao pipeline cần cách ly thực thi?

Một job CI có thể thực thi nhiều loại mã: script trong repository, test do contributor viết, package lifecycle hook, action/plugin bên ngoài, compiler extension, container entrypoint hoặc công cụ triển khai. Mã này có thể đọc những gì process thực thi được phép đọc, tạo process con, mở kết nối mạng và ghi dữ liệu vào những vị trí mà tài khoản chạy có quyền truy cập.

Nếu các workload khác mức tin cậy cùng chia sẻ môi trường, một job bị xâm nhập có thể:

- Đọc file cấu hình, token hoặc credential còn lại từ job trước.
- Đọc biến môi trường hoặc file secret được cấp cho process khác nếu quyền hệ điều hành cho phép.
- Thay đổi workspace, cache, executable hoặc công cụ được job tiếp theo sử dụng.
- Gửi dữ liệu ra ngoài qua network egress của runner.
- Tạo process nền, tiêu thụ CPU/bộ nhớ hoặc làm cạn tài nguyên của runner.
- Truy cập socket/container runtime hoặc dịch vụ quản trị trên host.
- Tìm cách thoát khỏi sandbox/container để tác động đến host và workload khác.
- Thay đổi artifact, report hoặc bằng chứng build trước khi upload.

Ví dụ, một pull request từ fork có thể chứa test script độc hại. Nếu script chạy dưới cùng tài khoản hệ điều hành với agent hoặc job phát hành, nó có thể tìm cách đọc workspace dùng chung hoặc credential mà job phát hành để lại. Nếu job chạy trong container nhưng được mount Docker socket của host, mã trong container có thể yêu cầu runtime tạo container khác với quyền rất cao. Nếu job chạy trong VM riêng, rủi ro đọc filesystem của host giảm đáng kể, nhưng vẫn phải kiểm soát credential, network, artifact và hypervisor.

Mục tiêu của cách ly là giới hạn **phạm vi quan sát**, **phạm vi thay đổi** và **khả năng tác động** của mã đang chạy. Một ranh giới tốt làm cho job chỉ nhìn thấy dữ liệu cần thiết, chỉ ghi được vào vùng được cấp và chỉ truy cập những dịch vụ phù hợp với nhiệm vụ.

## 2. Ba lớp cách ly và nền tảng bảo vệ

### Cách ly theo tiến trình

Process isolation dựa vào cơ chế phân quyền của hệ điều hành để tách các process. Mỗi process có thể chạy dưới user/group riêng, có quyền truy cập file, signal, IPC và network theo policy. Các cơ chế như UID/GID, file permission, process namespace, cgroup, job object hoặc sandbox policy có thể tăng mức cô lập.

Tuy nhiên, các process trên cùng host vẫn chia sẻ kernel. Nếu chúng chạy dưới cùng tài khoản hoặc cùng quyền truy cập, process này có thể đọc file hoặc gửi tín hiệu đến process khác tùy cấu hình. Một process có quyền quản trị có thể vượt qua phần lớn giới hạn của process thông thường. Lỗ hổng kernel cũng có thể ảnh hưởng toàn bộ process trên máy.

Process isolation phù hợp để tách các thành phần tin cậy trong cùng một job hoặc giới hạn tài nguyên cho process, nhưng thường không đủ làm ranh giới chính giữa mã pull request không tin cậy và job phát hành có secret.

### Cách ly bằng container

Container thường sử dụng Linux namespaces để tách góc nhìn về process, network, mount, IPC, hostname và user; cgroups để giới hạn tài nguyên; cùng các cơ chế như capabilities, seccomp, AppArmor hoặc SELinux để giới hạn hành vi. Container đóng gói ứng dụng và dependency, giúp môi trường build nhất quán và dễ tái tạo.

Container không có kernel độc lập theo cách VM có kernel guest. Các container trên cùng host vẫn chia sẻ kernel host. Lỗ hổng kernel, cấu hình runtime sai, capability quá rộng, mount nhạy cảm hoặc socket quản trị bị lộ có thể làm suy yếu ranh giới container.

Container có thể là một lớp cách ly hữu ích khi được cấu hình chặt, nhưng không nên coi container mặc định là sandbox đủ mạnh cho mã hoàn toàn không tin cậy trên host có credential production.

### Cách ly bằng máy ảo

VM cung cấp phần cứng ảo và kernel guest riêng. Process trong guest tương tác với kernel của guest; hypervisor quản lý tài nguyên và ranh giới giữa guest với host. Điều này tạo thêm một lớp phân tách so với container dùng chung kernel.

VM thường phù hợp khi chạy mã không tin cậy, khi nhiều workload khác tenant cùng chia sẻ hạ tầng hoặc khi cần một host sạch cho mỗi job. Tuy vậy, VM vẫn có rủi ro từ hypervisor, thiết bị ảo, shared folder, clipboard, agent quản lý, network bridge, image nền và cấu hình host. VM không tự động ngăn rò rỉ secret nếu secret được đưa vào guest và mã trong guest có thể đọc chúng.

### Bảng so sánh

| Tiêu chí | Process | Container | VM |
|---|---|---|---|
| Kernel | Dùng chung kernel host | Dùng chung kernel host | Có kernel guest riêng |
| Ranh giới chính | User, permission, namespace/sandbox | Namespace, cgroup, capability và policy kernel | Hypervisor và phần cứng ảo |
| Khả năng cô lập mã không tin cậy | Thấp đến trung bình tùy sandbox | Trung bình; phụ thuộc cấu hình và kernel | Thường mạnh hơn hai cách còn lại |
| Khởi động | Nhanh | Nhanh | Chậm hơn, nhưng microVM có thể giảm thời gian |
| Chi phí tài nguyên | Thấp | Thấp đến trung bình | Cao hơn trong nhiều trường hợp |
| Tính nhất quán môi trường | Phụ thuộc host | Tốt nhờ image | Tốt nhờ VM image/snapshot |
| Rủi ro thoát ranh giới | Lỗ hổng kernel hoặc cấu hình user/process | Kernel, runtime, capability, mount, socket | Hypervisor, device emulation, agent và shared channel |
| Phù hợp | Tách process tin cậy, giới hạn tài nguyên | Build/test có kiểm soát, đóng gói toolchain | PR không tin cậy, workload đa tenant, job có rủi ro cao |

Mức bảo vệ thực tế phụ thuộc cấu hình. Một VM có shared folder ghi được và credential rộng có thể tạo đường rò rỉ rõ ràng; một container rootless với quyền tối thiểu có thể giảm rủi ro đáng kể so với container privileged. Hãy chọn lớp cách ly theo threat model và kiểm soát toàn bộ kênh vào/ra.

## 3. Mô hình hóa ranh giới tin cậy của runner

Trước khi chọn cơ chế, xác định ai kiểm soát mã, dữ liệu và máy thực thi. Có thể chia workload thành các mức sau:

| Mức tin cậy | Ví dụ workload | Yêu cầu cách ly |
|---|---|---|
| Chưa tin cậy | Pull request từ fork, script do contributor cung cấp, package chưa kiểm duyệt | Runner/VM tạm thời, không secret, không truy cập mạng nội bộ nhạy cảm |
| Nội bộ có kiểm soát | Pull request đã qua review, test trên nhánh nội bộ | Container hoặc VM theo rủi ro; quyền đọc; cache riêng |
| Build tin cậy | Build từ commit đã hợp nhất vào nhánh bảo vệ | Runner sạch, toolchain đã kiểm soát, quyền tối thiểu, artifact có digest |
| Phát hành | Publish package/image, ký artifact, tạo provenance | Runner/VM chuyên biệt, danh tính ngắn hạn, quyền ghi hẹp, audit |
| Triển khai | Deploy staging/production | Runner chuyên dụng, role theo môi trường, approval và network allowlist |

Một job không nên được nâng mức tin cậy chỉ vì người khởi chạy có tài khoản hợp lệ. Nội dung pull request vẫn có thể do người khác kiểm soát; dependency vẫn có thể bị xâm nhập; action vẫn có thể chứa mã độc. Phân loại theo nguồn và trạng thái kiểm chứng của nội dung, không chỉ theo actor.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A[Pull request / dữ liệu chưa tin cậy] --> B[Runner hoặc VM tạm thời]
    B --> C[Build và test với quyền thấp]
    C --> D[Artifact/report chưa được tin cậy]
    D --> E[Xác minh run ID, commit và digest]
    E --> F[Job tin cậy trên runner riêng]
    F --> G[Security gate và provenance]
    G --> H[Publish hoặc ký với credential ngắn hạn]
    H --> I[Deploy job có môi trường và approval riêng]
```

Artifact chuyển qua ranh giới cũng là dữ liệu không tin cậy cho đến khi xác minh. Không chạy script hoặc binary từ artifact của job PR trong job có quyền cao chỉ vì job trước báo thành công. Kiểm tra repository, run ID, commit SHA, digest, định dạng và policy trước khi sử dụng.

## 4. Process isolation: giới hạn quyền trong cùng hệ điều hành

Process isolation có hiệu quả nhất khi từng process chạy dưới identity riêng và chỉ nhận quyền cần thiết. Trong Linux, có thể dùng user/group riêng, file permission, namespaces, cgroups, seccomp và LSM policy. Trên Windows, có thể dùng service account riêng, job objects, restricted tokens, AppContainer hoặc cơ chế sandbox phù hợp.

Các biện pháp cơ bản:

- Không chạy toàn bộ runner agent và mọi build script dưới tài khoản root/Administrator.
- Tạo user riêng cho workload và hạn chế quyền đọc workspace, credential store và thư mục hệ thống.
- Dùng thư mục tạm riêng cho mỗi job; đặt permission chặt và xóa sau khi hoàn tất.
- Giới hạn CPU, memory, số process, file descriptor và thời gian chạy.
- Hạn chế signal/IPC giữa process không cùng workload.
- Không để process con kế thừa secret không cần thiết qua environment.
- Hạn chế quyền truy cập socket, device và service quản trị.
- Tắt shell tracing và debug output trong đoạn xử lý credential.

Không nên cho process không tin cậy chạy cùng UID với runner agent hoặc tiến trình giữ credential. Nếu chúng cùng UID, một số hệ điều hành cho phép đọc `/proc` hoặc truy cập tài nguyên của process cùng user tùy cấu hình. Cần kiểm tra quyền thực tế thay vì giả định process là ranh giới bảo mật chỉ vì có PID riêng.

Process isolation cũng có giới hạn khi build tool cần thực thi mã tùy ý. Một script chạy dưới user riêng vẫn có thể khai thác lỗ hổng kernel hoặc truy cập network được host cho phép. Nếu threat model có mã cố tình thoát sandbox, hãy dùng container/VM hoặc runner tạm thời với host riêng.

## 5. Container isolation: cấu hình mặc định an toàn

Container phù hợp để đóng gói toolchain và tách filesystem/process/network ở mức kernel. Khi chạy mã không hoàn toàn tin cậy, cấu hình container nên giảm quyền mặc định.

Các kiểm soát quan trọng:

1. **User không đặc quyền:** chạy bằng UID/GID riêng; ưu tiên rootless runtime hoặc user namespace mapping nếu khả dụng.
2. **Capabilities tối thiểu:** bỏ các Linux capabilities không cần; tránh `--privileged`.
3. **Read-only root filesystem:** chỉ mở vùng ghi tạm cần thiết, ví dụ `/tmp` hoặc output directory riêng.
4. **No new privileges:** ngăn process lấy thêm đặc quyền qua cơ chế setuid/file capability khi phù hợp.
5. **Seccomp và LSM:** áp dụng profile seccomp, AppArmor hoặc SELinux để giới hạn syscall và truy cập tài nguyên.
6. **Resource limits:** giới hạn CPU, memory, PIDs, I/O và thời gian chạy.
7. **Network policy:** tắt network nếu không cần; nếu cần, chỉ cho phép endpoint được phê duyệt.
8. **Mount tối thiểu:** không mount host root, Docker/container socket, thư mục home hoặc credential store.
9. **Image tin cậy:** pin digest, quét lỗ hổng, quản lý SBOM và cập nhật base image.
10. **Cleanup:** xóa container, volume và network tạm sau job; không để trạng thái tồn dư.

Ví dụ chạy một container build với quyền hạn chế trên Docker-compatible runtime:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=256 \
  --memory=2g \
  --cpus=2 \
  --network=none \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m \
  --mount type=bind,src="$PWD/source",dst=/workspace,readonly \
  --mount type=bind,src="$PWD/output",dst=/output \
  registry.example.com/ci-builder@sha256:APPROVED_IMAGE_DIGEST \
  /opt/ci/build.sh
```

Đây là ví dụ cấu hình minh họa; cần điều chỉnh UID/GID, đường dẫn, runtime và quyền ghi theo công cụ thực tế. Image digest là placeholder. `--network=none` chỉ phù hợp khi build không cần tải dependency hoặc đã chuẩn bị dependency trước. Nếu cần mạng, dùng network policy/egress proxy để cho phép registry cần thiết. Thư mục source được mount read-only, output là vùng ghi riêng. Không mount Docker socket hoặc thư mục host nhạy cảm vào container.

Các flag bảo vệ không thay thế việc đánh giá host. Nếu container runtime chạy privileged, user namespace bị tắt, host kernel lỗi thời hoặc container được cấp socket quản trị, lợi ích cách ly giảm mạnh. Với mã hoàn toàn không tin cậy, cân nhắc chạy container bên trong VM tạm thời để giảm rủi ro đối với host dùng chung.

## 6. VM isolation: tách kernel và host thực thi

VM cung cấp kernel guest riêng, giúp một job không trực tiếp chia sẻ kernel với job khác trên cùng hypervisor. Đây là lựa chọn phù hợp cho runner nhận mã từ nguồn không tin cậy, workload đa tenant hoặc job cần toolchain có quyền hệ thống riêng.

Một VM runner an toàn cần:

- Được tạo từ image đã kiểm tra, có version/digest và nguồn gốc rõ.
- Có instance identity riêng và credential chỉ được cấp trong thời gian job.
- Không dùng shared folder hoặc mount host có quyền ghi rộng.
- Không chia sẻ clipboard, USB passthrough hoặc thiết bị ảo không cần thiết.
- Giới hạn network interface và route; không cấp đường vào mạng production nếu không cần.
- Tắt hoặc giới hạn guest agent/management channel không cần thiết.
- Giới hạn quyền của hypervisor control plane và người có thể tạo/sửa VM.
- Hủy VM và disk tạm sau job; xử lý snapshot theo chính sách dữ liệu.
- Ghi lại VM image, instance ID, job ID, source revision và artifact digest.

VM tạm thời (ephemeral VM) giúp giảm rủi ro tồn dư giữa các job. Mỗi job bắt đầu từ image sạch, nhận credential ngắn hạn và bị hủy sau khi hoàn tất. Nếu cần cache, lưu cache ở dịch vụ riêng có namespace và quyền kiểm soát; không dùng disk của VM cũ làm cache dùng chung giữa workload khác mức tin cậy.

VM cũng có giới hạn. Hypervisor và host kernel vẫn là nền tảng tin cậy; lỗ hổng virtualization hoặc cấu hình device sai có thể tạo đường thoát. Snapshot có thể chứa dữ liệu nhạy cảm; shared network và metadata service vẫn là kênh truy cập. Cần cập nhật hypervisor, bảo vệ control plane và kiểm soát image giống như các thành phần khác của pipeline.

## 7. So sánh lựa chọn theo workload CI/CD

Không có một loại cách ly duy nhất phù hợp mọi job. Chọn theo mức độ tin cậy của mã, quyền mà job cần và thiệt hại nếu ranh giới bị vượt qua.

| Workload | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| Lint/test trên mã nội bộ đã kiểm soát | Process riêng hoặc container | Quyền đọc, không secret; runner được quản lý và dọn sạch |
| Pull request từ fork | VM hoặc microVM tạm thời; container trong VM nếu cần | Mã chưa tin cậy; không secret và không truy cập mạng nội bộ |
| Build dependency phức tạp | Container hoặc VM | Cần môi trường tái lập; kiểm soát package source, cache và network |
| Build có quyền đọc source nội bộ | Container/VM tùy rủi ro | Credential đọc hẹp; workspace và cache riêng |
| Publish artifact | Runner/VM chuyên biệt hoặc container trong VM tin cậy | Có quyền ghi registry; image/toolchain đã kiểm duyệt, OIDC ngắn hạn |
| Ký artifact/provenance | Service ký tách biệt hoặc runner chuyên dụng | Bảo vệ key/identity; chỉ ký digest đã xác minh |
| Deploy production | Runner chuyên dụng/VM hoặc deployment controller | Quyền tác động production; network, approval và audit riêng |

Process isolation có thể đủ khi mọi process cùng thuộc một trust domain và không xử lý mã thù địch. Container phù hợp khi cần đóng gói và giới hạn workload, nhưng phải cấu hình kernel security và mount cẩn thận. VM nên được ưu tiên khi cần ranh giới mạnh hơn giữa workload khác tenant hoặc mã không tin cậy.

## 8. Cô lập theo job, runner pool và mức độ tin cậy

Một cách thiết kế thực tế là chia runner pool theo loại workload. Mỗi pool có image, quyền mạng, identity và chính sách cleanup riêng.

```mermaid
flowchart TB
    A[CI control plane] --> B{Loại sự kiện / trust level}
    B -->|Pull request từ fork| C[Ephemeral VM pool]
    B -->|Build nhánh bảo vệ| D[Trusted build pool]
    B -->|Publish / sign| E[Release pool]
    B -->|Deploy| F[Deployment pool]
    C --> G[Report/artifact chưa tin cậy]
    D --> H[Artifact có digest và provenance]
    E --> I[Registry đã xác minh]
    F --> J[Environment có approval]
    G --> K[Kiểm tra nguồn và tính toàn vẹn]
    H --> K
    K --> I
    I --> J
```

Các pool không nên chia sẻ quyền hoặc dữ liệu theo cách làm mất ranh giới. Runner PR không được truy cập release pool; runner release không nên chạy mã từ pull request; deployment pool chỉ nhận artifact theo digest đã được kiểm tra. Nếu nền tảng dùng runner group, giới hạn repository và workflow được phép sử dụng group. Labels chỉ giúp định tuyến; chúng không chứng minh máy thực thi là máy đã được phê duyệt.

Đối với runner tự quản lý, ưu tiên một VM/instance cho một job rồi hủy. Nếu cần giữ runner lâu dài, phân nhóm theo trust level, làm sạch workspace, xoay vòng credential và kiểm tra trạng thái trước khi nhận job tiếp theo. Không tái sử dụng một runner có quyền production cho pull request bên ngoài.

## 9. Kênh dữ liệu đi qua ranh giới cách ly

Ngay cả khi process hoặc container được cô lập, pipeline vẫn phải kiểm soát dữ liệu được chuyển qua các kênh chung.

**Workspace và volume.** Mount chỉ thư mục cần thiết. Source của job không tin cậy có thể được mount read-only nếu công cụ cho phép; output được ghi vào thư mục riêng. Không mount host root, home directory, secret store hoặc socket quản trị.

**Cache.** Cache là dữ liệu có thể được job khác đọc. Phân vùng theo repository, branch và trust level. Không cho PR từ fork ghi cache mà release job tin cậy đọc. Gắn cache key với toolchain/lockfile version và xác minh integrity khi sử dụng.

**Artifact.** Artifact từ job không tin cậy phải được xem là input chưa xác minh. Kiểm tra run ID, repository, commit SHA, digest, định dạng và policy trước khi chuyển vào job tin cậy. Không thực thi script hoặc binary từ artifact PR trong job có credential.

**Network.** Chỉ mở kết nối cần thiết. Runner test có thể cần registry dependency; runner deploy có thể cần endpoint môi trường đích. Không cấp mọi runner quyền truy cập metadata service, control plane, secret manager hoặc mạng production.

**Secret.** Không truyền secret qua output, file chia sẻ, cache hoặc artifact. Nếu job cần credential, cấp trực tiếp cho job đó với scope và thời hạn nhỏ nhất. Mã chạy trong cùng job có thể truy cập secret mà job nhận được; vì vậy không đặt action chưa tin cậy cạnh step nhận secret.

**Log.** Log có thể mang dữ liệu nhạy cảm từ process. Tắt debug/trace, tránh dump environment và che giá trị đã đăng ký. Không coi masking là biện pháp ngăn mã độc đọc hoặc gửi secret ra ngoài.

## 10. Ví dụ workflow tách PR không tin cậy khỏi job phát hành

Ví dụ khái niệm sau minh họa hai lớp khác nhau: job kiểm thử pull request chạy trên runner cô lập, chỉ đọc source và không nhận secret; job publish chỉ chạy từ tag release trên runner chuyên dụng, sau khi xác minh artifact. Cú pháp runner group, environment và permission cần điều chỉnh theo nền tảng CI/CD.

```yaml
name: isolated-ci

on:
  pull_request:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  pr-test:
    if: github.event_name == 'pull_request'
    runs-on: [self-hosted, ephemeral-pr]
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Test untrusted revision
        run: ./ci/test.sh

  release-build:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, trusted-release]
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build and verify
        run: ./ci/build-verify-and-attest.sh
      - name: Publish by digest
        run: ./ci/publish-by-digest.sh
```

`<APPROVED_FULL_COMMIT_SHA>` là placeholder phải thay bằng commit SHA đầy đủ đã review. Ví dụ không tự cấu hình runner ephemeral hoặc trust policy; quản trị viên phải tạo runner group riêng, giới hạn repository/workflow được phép dùng và bảo đảm runner PR thực sự bị hủy sau job. Job release cần được bảo vệ bằng tag rules, environment approval và OIDC trust policy theo repository/ref/workflow. Nếu workflow release dùng artifact từ job khác, cần xác minh digest và provenance trước khi publish.

Không dùng một nhãn runner duy nhất để biểu thị cả ephemeral và trusted. Runner group/permission, provisioning và image identity mới là các kiểm soát thực sự; label chỉ là tiêu chí định tuyến. Kiểm tra rằng người có thể mở pull request không thể tự gán job của họ vào runner release.

## 11. Rủi ro của Docker socket và container lồng nhau

Một lỗi cấu hình phổ biến là mount `/var/run/docker.sock` hoặc socket của container runtime vào container build. Socket này thường cho phép client điều khiển daemon trên host. Nếu container có quyền truy cập socket, process bên trong có thể yêu cầu daemon tạo container mới, mount filesystem host hoặc thực hiện thao tác với quyền tương đương quản trị host tùy cấu hình.

Không coi việc chạy build trong container là cách ly nếu container có Docker socket hoặc quyền điều khiển runtime host. Nếu cần build image:

- Ưu tiên builder rootless hoặc dịch vụ build tách biệt với runner host.
- Nếu dùng Docker-in-Docker, chạy trong VM tạm thời hoặc môi trường được thiết kế cho workload đó; giới hạn quyền và network.
- Không cấp `--privileged` cho container chỉ để làm build hoạt động.
- Không mount host filesystem hoặc credential store.
- Tách quyền build image khỏi quyền publish image.
- Xác minh digest và provenance của image đầu ra.

Container lồng nhau có thể làm tăng bề mặt tấn công của kernel/runtime. Đánh giá cả container ngoài, container trong, daemon, socket, volume và network. Nếu build cần đặc quyền mà không thể giới hạn an toàn, chạy trên VM riêng có thể phù hợp hơn.

## 12. Cách ly tài nguyên và chống từ chối dịch vụ

Mã độc hoặc lỗi build có thể làm cạn CPU, memory, disk, process hoặc network. Cách ly cần giới hạn tài nguyên để một job không ảnh hưởng runner pool hoặc job khác.

Các giới hạn nên có:

- CPU quota và thời gian tối đa cho job.
- Memory limit và hành vi khi vượt giới hạn.
- PIDs/process limit để ngăn fork bomb.
- Disk quota, giới hạn workspace và dung lượng artifact.
- Network egress/connection limit phù hợp.
- Giới hạn log size và số lượng file đầu ra.
- Queue/concurrency limit để một repository không chiếm toàn bộ runner pool.
- Cleanup khi job timeout hoặc bị hủy, bao gồm process con và volume tạm.

Không chỉ dựa vào timeout của workflow. Một process con có thể tiếp tục chạy nếu runner agent không dọn process tree đúng cách. Kiểm tra cơ chế kill job, cgroup/job object, container cleanup và hủy VM. Theo dõi runner bị treo, disk tăng bất thường và job tạo quá nhiều process.

## 13. Kiểm tra và giám sát ranh giới cách ly

Một cấu hình sandbox được khai báo không đủ để chứng minh ranh giới đang có hiệu lực. Cần kiểm tra từ phía runner và từ hành vi của job.

Các bước xác minh:

1. Xác nhận job được gán đúng runner group, image và instance ID.
2. Kiểm tra user/UID, capabilities, namespaces, seccomp/LSM hoặc VM identity đang có hiệu lực.
3. Xác nhận filesystem mount chỉ gồm vùng được phép và không có socket/credential ngoài dự kiến.
4. Kiểm tra network route, DNS và egress bằng policy đã phê duyệt.
5. Kiểm tra giới hạn CPU, memory, PIDs, disk và timeout.
6. Chạy job thử nghiệm không secret để xác nhận không đọc được vùng host hoặc workspace khác.
7. Xác nhận process, container, volume và VM được dọn sau khi job kết thúc.
8. Kiểm tra log, runner inventory và audit event có thể liên kết với job ID/run ID.
9. Thử các trường hợp âm trong môi trường an toàn: runner không đúng group, image chưa phê duyệt hoặc artifact sai digest phải bị từ chối.

Không thử escape sandbox hoặc truy cập dữ liệu thật trên production runner để kiểm tra. Dùng môi trường test được phê duyệt, dữ liệu giả và các kiểm tra quyền có thể đảo ngược.

Giám sát các dấu hiệu bất thường như process chạy nền sau job, kết nối đến domain ngoài allowlist, truy cập metadata endpoint, thay đổi runner config, container privileged ngoài chính sách hoặc runner không được hủy đúng hạn. Ghi nhận runner ID, job ID, image digest, source revision và artifact digest để phục vụ điều tra.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi process riêng là ranh giới đủ mạnh cho mã thù địch | Process vẫn chia sẻ kernel và có thể dùng chung UID/tài nguyên | Dùng sandbox/container/VM theo threat model; tách user và quyền |
| Coi container có kernel riêng | Lỗ hổng kernel host ảnh hưởng mọi container | Vá host, giới hạn capability và cân nhắc VM cho workload không tin cậy |
| Chạy container privileged | Container có thể tác động sâu đến host | Bỏ privileged, drop capability và dùng rootless khi phù hợp |
| Mount Docker socket vào job PR | Mã PR có thể điều khiển daemon host | Không mount socket; dùng builder tách biệt hoặc VM |
| Dùng chung runner cho PR và release | Mã không tin cậy có thể tiếp cận dữ liệu/credential tồn dư | Tách runner pool, dùng ephemeral runner/VM |
| Cấp secret trong job chạy action bên thứ ba | Action có thể đọc secret qua environment/workspace | Tách job và cấp secret đúng bước cần thiết |
| Dùng shared folder/cache ghi được giữa host và guest | Dữ liệu có thể đi qua ranh giới không kiểm soát | Mount tối thiểu, phân vùng cache và xác minh artifact |
| Chỉ dựa vào label runner | Máy giả mạo có thể gắn label giống runner tin cậy | Kiểm soát runner group, provisioning và instance identity |
| Không giới hạn tài nguyên | Job lỗi/độc hại làm cạn runner pool | Cgroup/job object, quota, timeout và cleanup |
| Tin artifact chỉ vì job trước thành công | Artifact có thể bị thay đổi hoặc đến từ run khác | Kiểm tra run ID, commit SHA, digest và provenance |

## 15. Checklist lựa chọn và vận hành cách ly

- [ ] Đã phân loại mã và dữ liệu theo mức tin cậy: PR/fork, build tin cậy, publish và deploy.
- [ ] Đã chọn process, container hoặc VM theo rủi ro và khả năng tác động nếu ranh giới bị vượt qua.
- [ ] Process không tin cậy không chạy cùng UID hoặc quyền với runner agent/credential holder.
- [ ] Container dùng user không đặc quyền, capability tối thiểu, read-only rootfs và profile seccomp/LSM phù hợp.
- [ ] Không mount host root, Docker socket, credential store hoặc thư mục home không cần thiết.
- [ ] VM dùng image được kiểm soát, kernel guest riêng, network hạn chế và không có shared channel dư thừa.
- [ ] Runner PR, build, publish/sign và deploy được tách theo pool hoặc môi trường phù hợp.
- [ ] Runner/VM tạm thời được hủy cùng disk, volume và dữ liệu sau job.
- [ ] Cache, workspace, artifact và output được phân vùng; dữ liệu qua ranh giới được xác minh.
- [ ] Secret chỉ được cấp cho job cần dùng, với scope và thời hạn tối thiểu.
- [ ] Network egress, DNS, metadata service và endpoint nội bộ được giới hạn theo nhiệm vụ.
- [ ] CPU, memory, PIDs, disk, log và thời gian chạy có giới hạn.
- [ ] Có kiểm tra sau job để phát hiện process, volume hoặc credential tồn dư.
- [ ] Audit liên kết runner identity, image digest, job/run ID, source revision và artifact digest.
- [ ] Có quy trình cách ly runner, thu hồi credential và build lại artifact khi nghi ngờ escape hoặc compromise.

Process isolation, container và VM cung cấp các mức ranh giới khác nhau. Process tách quyền trong cùng kernel; container bổ sung namespace, giới hạn tài nguyên và policy nhưng vẫn chia sẻ kernel host; VM tách kernel guest qua hypervisor và thường phù hợp hơn cho mã không tin cậy hoặc workload khác tenant. Chọn đúng lớp chỉ là bước đầu: cần kết hợp quyền tối thiểu, runner tạm thời, network control, dữ liệu chuyển tiếp có xác minh và audit để ngăn một job bị xâm nhập ảnh hưởng đến các giai đoạn phát hành và triển khai.
