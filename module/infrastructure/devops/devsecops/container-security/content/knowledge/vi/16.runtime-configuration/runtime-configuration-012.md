# Kiểm chứng cấu hình mong muốn so với container đang chạy

## Mục tiêu học tập và phạm vi

Trong chương **Cấu hình runtime** của module `DEVSECOPS_CONTAINER_SECURITY`, việc viết một Dockerfile/Compose/Deployment “đúng chuẩn” chỉ mới thể hiện **ý định**. Một bản triển khai an toàn đòi hỏi bằng chứng rằng **đúng phiên bản image** đang chạy, **đúng Pod/container** được kiểm, cấu hình đã qua quá trình defaulting/admission và những cơ chế cần thiết **thực sự có hiệu lực** ở runtime. Khi code, image, registry, PodSpec, kubelet, container runtime và Linux kernel tham gia vào một luồng triển khai, có thể xảy ra **configuration drift**: cấu hình mong muốn và trạng thái đang thực thi không còn khớp.

Đây là bài học chuyên sâu về **đối chiếu và xác minh thực tế**, không chỉ kiểm cú pháp YAML. Nội dung kết nối với các lĩnh vực của `DEVSECOPS_CONTAINER_SECURITY`: image digest/chữ ký, SBOM/quét lỗ hổng, Linux UID/capabilities/seccomp/LSM, secrets, host mounts/network, Kubernetes policies, runtime monitoring và incident response.

Sau bài học, người học có thể:

1. Phân biệt **source of intent**, cấu hình đã render/default/mutate, Pod/Container runtime specification, **observed state** và kernel-enforced state; tránh dùng một nguồn duy nhất để kết luận compliance.
2. Thiết lập **identity mapping** theo image digest/platform, Deployment revision, Pod UID, container ID, node, thời điểm và policy revision để đối chiếu cùng một đối tượng.
3. Đọc có chọn lọc Docker `inspect`, Docker Compose effective configuration, Kubernetes Deployment/ReplicaSet/Pod/PodStatus, CRI status và Linux host evidence mà **không làm lộ môi trường, token hoặc secret**.
4. Kiểm chứng các đặc tính trọng yếu: **non-root, capabilities, no-new-privileges, seccomp/AppArmor/SELinux, privileged/host namespaces, read-only root filesystem, mounts, resource limits, image digest, network và ServiceAccount identity**.
5. Phân loại **drift có tác động bảo mật**, drift được chấp thuận, rollout chưa hoàn tất, dynamic/resized state, state không quan sát được và **false positives do defaults/canonicalization**.
6. Thiết kế CI/admission/GitOps/runtime drift monitors, báo cáo evidence có mức tin cậy, và xử lý sai khác bằng **reconcile/rollout/containment**, không tự làm hỏng production.
7. Thực hành lab Docker/Kubernetes với **fixtures vô hại và lệnh read-only**; biết đặt `PASS`, `DENY`, `INCONCLUSIVE`, `NOT_RUN` theo bằng chứng thực sự.

> **Thông điệp then chốt:** `manifest trong Git đúng` **không đồng nghĩa** `Pod đang chạy đúng`, và `PodSpec hiển thị đúng` **không tự là bằng chứng** rằng mọi kernel/LSM/network controls đều đã enforce. Phải biết **đối tượng, thời điểm và lớp nào** đã được kiểm.

## 1. Khái niệm cấu hình mong muốn, cấu hình hiệu dụng và trạng thái quan sát

### 1.1. “Desired” có nhiều cấp, không phải một file YAML duy nhất

Một service có thể có Dockerfile, Compose base + overrides, Helm chart + values, Kubernetes Deployment template và GitOps customizations. Bên cạnh đó là admission/defaulting (Pod Security Admission, mutating webhook, LimitRange, service mesh injection), scheduler/kubelet, CRI runtime và kernel. Những lớp này có thể thêm, thay, bỏ hoặc áp dụng giá trị khác nhau theo context. Ví dụ **`runAsNonRoot` trong Git không đủ** nếu bản controller đang được deploy lại là revision cũ; **image tag trong Deployment không đủ** nếu Pods đã resolve digest khác; **resource limit trong PodSpec** có thể cần kiểm tình trạng *in-place resize* trước khi đánh giá kernel enforcement.

```mermaid
flowchart TD
    GIT[Git: approved declarative intent] --> RENDER[Compose/Helm/Kustomize rendering]
    RENDER --> API[API server: validation, defaults, mutations]
    API --> CTRL[Controller: Deployment to ReplicaSet to Pod]
    CTRL --> PODSPEC[Persisted PodSpec, UID and resourceVersion]
    PODSPEC --> KUBELET[Kubelet on selected node]
    KUBELET --> CRI[Container runtime: container config and status]
    CRI --> OS[Kernel: uid, caps, LSM, namespaces, mounts, cgroups]
    OS --> OBS[Observed behavior, telemetry, audit]
    REG[OCI registry, signed manifest digests] --> KUBELET
    POLICY[Organization security baseline and exceptions] --> RENDER
    POLICY --> API
    POLICY --> OBS
```

Không phải pipeline nào cũng đi qua tất cả thành phần. Docker standalone có thể là `Compose → Docker Engine → container runtime/kernel`; Kubernetes không bắt buộc dùng Docker Engine (nhiều cluster sử dụng containerd/CRI-O). Sơ đồ diễn tả **nguồn chứng cứ** chứ không khẳng định một bản ghi ở mỗi lớp có tính chính xác tuyệt đối.

### 1.2. Năm khái niệm thường bị đánh đồng

| Khái niệm | Đại diện | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- | --- |
| **Approved intended configuration** | PR đã duyệt, policy-as-code, Git commit, release manifest | Team dự định deploy cái gì | Đã apply đúng hay chưa |
| **Rendered desired configuration** | `docker compose config`, `helm template`, Kustomize output | Kết quả ghép templates/overrides tại thời điểm render | Admission/runtime đã nhận kết quả này chưa |
| **Persisted effective API configuration** | Kubernetes PodSpec/Deployment sau defaulting/mutating; Docker Engine container metadata | API/daemon đã lưu cấu hình gì cho đối tượng | Kernel đã áp mọi trường và không có side effect runtime khác |
| **Observed runtime status** | PodStatus/containerStatuses, Docker State, CRI info, events, node/Pod IDs | Container instance/state/imageID/restarts/resources được báo như thế nào | Mọi security control thực tế được enforce đúng |
| **Enforcement/behavior evidence** | Trusted node audit, kernel `/proc`, cgroups, seccomp/LSM logs, network policy probes | Một số giới hạn/deny behavior thực sự có hiệu lực | Không có exploit/bypass hoặc mọi app path đều an toàn |

Một verifier tốt không chọn “Git là chân lý duy nhất” hoặc “chạy được nên an toàn”. Nó đặt **safety invariants** tại từng ranh giới và nối những chứng cứ về **cùng một artefact/container cụ thể**.

### 1.3. Phân biệt drift và trạng thái chuyển tiếp hợp lệ

- **Configuration drift trái phép:** Container đang chạy được cấp quyền cao hơn hoặc sử dụng image/secret/network/mount trái approved baseline mà không có ngoại lệ.
- **Rollout lag/transient mismatch:** Deployment template đã cập nhật nhưng Pods cũ còn phục vụ trong quá trình rolling update. Không mặc định là compromise; vẫn cần policy/SLO/timeout.
- **Admitted mutation:** Sidecar/service-mesh init container hoặc `securityContext` được mutating webhook thay đổi có thể đã được **chính sách cho phép**. Phải so với baseline **sau mutation**, không giả định mọi khác biệt đều độc hại.
- **Defaulting/normalization:** Trường YAML bỏ trống có giá trị mặc định; `cpu: 500m` và số/đơn vị tương đương cần canonicalize trước so sánh. Không dùng raw text diff làm quyết định bảo mật.
- **Dynamic runtime state:** Container có thể restart, tạo PID mới, có ephemeral debug container, hoặc CPU/memory resources được chỉnh in-place theo cơ chế hỗ trợ. Các thay đổi này cần **version/authorization/context**.
- **Unknown/partial observation:** Không có RBAC, runtime agent lỗi, container chưa start, node offline hoặc scanner không parse được; trạng thái đúng là **`INCONCLUSIVE`**, không phải `PASS`.

### 1.4. “Đã apply” khác “đã trở thành runtime truth”

`kubectl apply` thành công chứng minh API server đã chấp nhận một yêu cầu (trong trường hợp cụ thể); Deployment controller còn phải tạo ReplicaSet/Pods, scheduler chọn node, kubelet chạy containers, health probes thành công. `kubectl rollout status` xác nhận trạng thái rollout theo điều kiện controller nhưng **không tự kiểm image signer, Linux capabilities hay host mount policy**. Với Docker, Compose render thành công không chứng minh service container đã **recreate** sau thay đổi cấu hình. Do đó cần kiểm **cả control plane lẫn runtime instance**.

### 1.5. Drift detection không thay thế supply-chain verification

Image ký bởi đúng publisher và có OCI digest mong muốn nhưng chạy Pod `privileged: true` hoặc mount `/var/run/docker.sock` vẫn không đạt runtime security. Ngược lại non-root và seccomp đúng không làm image chưa được kiểm chữ ký thành đáng tin. Một báo cáo compliance tốt liên kết **image digest + SBOM/scan/signature + Pod/container runtime security context** trong cùng release decision.

## 2. Chọn đúng đối tượng so sánh: danh tính, thời điểm, độ tươi của dữ liệu

### 2.1. Không dùng container name hoặc tag làm định danh bất biến

Tên `invoice-api` có thể dùng lại giữa các releases; Pod sau restart/rollout có tên mới hoặc Container ID mới; Docker `:stable` có thể được retag; Kubernetes Deployment có nhiều ReplicaSets trong lúc rollout. Để kiểm chứng đúng, nên thu bảng định danh:

| Lớp | Những trường nên thu | Lưu ý |
| --- | --- | --- |
| Release source | Git commit, render inputs, CI run, policy revision | Xác định bản approved, không lấy một branch HEAD động làm release cũ |
| OCI artefact | Registry/repo, OCI index/manifest digest, platform | Tag mutable; multi-platform index và leaf manifest khác nhau |
| Kubernetes controller | Namespace, Deployment/ReplicaSet UID, generation, revision/ownerRefs | Một Deployment có nhiều generations; RS cũ có thể chưa hết Pod |
| Kubernetes Pod | Pod **UID**, name, namespace, nodeName, creationTimestamp, resourceVersion | Name có thể tái dùng sau delete/recreate; UID mới phân biệt đối tượng |
| Container | `containerID`, `image`, `imageID`, `restartCount`, startedAt | Container instance thay đổi khi restart; status có thể chưa sẵn sàng |
| Docker standalone | Engine context/daemon host, container ID, Created, State, image ID | Docker context có thể trỏ remote daemon; source bind nằm ở daemon host |
| Runtime host | Node ID, OS/kernel/CRI version, cgroup/LSM mode, observation time | Một kiểm tra trên node A không chứng minh node B giống nhau |

**Ghi timezone/timestamp** của mỗi snapshot và CI build, vì một report được tạo trước rollout có thể đúng thời điểm T0 nhưng sai khi được dùng cho T2. Đồng thời lưu **tool version và phạm vi RBAC**: `kubectl get -n security-lab` không phải kiểm toàn cluster.

### 2.2. PodSpec là ý định của **Pod đã admission**, không chắc bằng Deployment template hiện tại

Tại thời điểm T0, Deployment template `rev-7` sinh Pod `P1`; T1 team sửa Deployment thành `rev-8`; trong rolling update, P1 vẫn tồn tại với template rev-7. So **P1 PodSpec** với **rev-8 Deployment template** sẽ thấy mismatch, nhưng đó có thể là **rollout đang tiến hành**, không phải attacker sửa Pod thủ công. Cần so:

1. Approved Git target → live **Deployment/ReplicaSet templates** theo generation/revision.
2. ReplicaSet/ownerReferences → từng Pod UID/`pod-template-hash` (label chỉ là gợi ý, không phải bằng chứng tự xác thực).
3. **Persisted PodSpec** → containerStatuses/CRI for each Pod/current container ID.
4. Thời gian rollout/terminationGracePeriod/readiness → có Pod cũ còn phục vụ và có vượt SLA không.

### 2.3. Một “snapshot” có thể bị race condition

Nếu ta chạy nhiều `kubectl get` liên tiếp, một Pod có thể restart hoặc bị thay trong khoảng giữa các lệnh; `containerID`/`imageID` thay đổi. Do đó verifier nên ghi **Pod UID, resourceVersion, observed generation, containerID và timestamp**, phát hiện thay đổi giữa hai lần lấy và **retry có giới hạn**. Không ghép ngẫu nhiên spec của P1 với status của P2 theo cùng tên `invoice-api-...` hoặc trộn imageID của container trước restart vào config sau restart.

### 2.4. Bằng chứng của từng lớp có giới hạn tin cậy

Một Pod `status.phase: Running` không chứng minh app **Ready** hoặc đang chạy đúng UID; `Ready` không chứng minh không có secret leak; `docker inspect` là **thông tin Docker Engine báo cáo**, không đo trực tiếp kernel syscall filters; node audit có thể thiếu events hoặc agent bị chiếm. Hệ thống đánh giá phải ghi rõ **evidence confidence**, data source identity, quyền truy cập và integrity. Nếu node bị compromise, thông tin lấy trực tiếp trên node đó có thể không đáng tin, nên đối chiếu Kubernetes/cloud/registry audit độc lập.

### 2.5. Chuẩn hóa trước khi so sánh

Các nguyên tắc normalization hữu ích:

- Với Kubernetes: parse YAML/JSON thành typed fields; **không so thứ tự keys, khoảng trắng hay annotations vô can**.
- Tách **unset**, **defaulted**, **explicit `false`**, **unavailable** vì không phải lúc nào mang cùng ý nghĩa.
- Chuyển CPU millicores (`500m`) / số core và memory suffix (`Mi`, `Gi`, base-10 `M`) thành cùng hệ đơn vị **trước khi đánh giá**; chú ý CPU requests và limits là hai thứ khác.
- Với capabilities: đánh giá **bộ quyền hiệu dụng cần đạt**, không chỉ có chuỗi `drop: ALL` ở YAML; runtime host/LSM vẫn cần xác minh nếu risk tier cao.
- Với identity: so exact OCI digest subject và **nền tảng** đã phê duyệt; `docker image inspect .Id` thường là **image config ID**, không tự là registry manifest digest.
- Với mounts: chuẩn hóa volume name và map `source → target → mode → propagation → consumer`, nhưng **không che path/symlink khác nhau** khi security policy yêu cầu exact host path.
- Với network: `hostNetwork: false` khác network egress đã được hạn; cần xem policies/CNI/actual flows.

### 2.6. Quy tắc so sánh security nên là “invariant”, không phải text-diff

Ví dụ thay vì đòi literal `securityContext.capabilities.drop: ["ALL"]` ở mọi container, policy có thể yêu cầu **không có capability vượt danh sách được phép**, và kiểm hiệu lực theo platform. Nếu `runAsNonRoot: true` là policy nhưng `runAsUser` không đặt, image `USER` quyết định UID thực tế, cần kiểm UID/mapping hoặc admission chứng minh UID không phải 0 theo policy. Một **default được phê duyệt** không tạo drift; một mutating webhook thêm privileged sidecar trái policy **là security violation**, dù Git file không đổi.

## 3. Docker standalone/Compose: so effective configuration với container instance

### 3.1. Compose source khác Compose effective và khác Engine runtime

Docker Compose có thể ghép **nhiều `-f` files, profiles, environment interpolation, extensions và CLI flags**. File `compose.yaml` trong Git chỉ là một nguồn. `docker compose config` cho thấy **một bản render hiệu dụng theo đúng inputs**; `docker compose up` có thể tạo/recreate containers, nhưng **nó không tự làm một container cũ nhận mọi thay đổi ngay sau Git commit**. `docker container inspect` nhìn metadata của **container instance hiện tại trên daemon context được chọn**.

```mermaid
flowchart LR
    A[Compose base YAML] --> C[Compose render: files/profiles/env]
    B[Overrides/CLI/env] --> C
    C --> D[Docker Engine create/run request]
    D --> E[Container ID, Config, HostConfig, Mounts, State]
    E --> F[Kernel uid/caps/mounts/cgroups]
    R[Approved runtime policy] --> C
    R --> E
    R --> F
```

Ví dụ một override ở CI có thể thêm `privileged: true` hoặc mount `/var/run/docker.sock` dù base YAML sạch. Vì vậy cần ghi **Compose version, danh sách `-f`, profile, environment mapping theo tên (không giá trị bí mật), Docker context, project name và timestamp**, đồng thời kiểm **Engine instance** sau deploy.

### 3.2. Compose manifest mẫu của ứng dụng

```yaml
# Chính sách mong muốn minh họa; thay image digest và file config trước khi chạy.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m
    volumes:
      - type: volume
        source: invoice-data
        target: /app/data
      - type: bind
        source: ./lab-config/app.conf
        target: /etc/invoice/app.conf
        read_only: true
    networks: [app-net]
volumes:
  invoice-data:
networks:
  app-net:
```

Giả định nghiệp vụ: app không cần Kubernetes/Docker API, không cần mount host root/SSH keys và có thể chạy bằng UID 10001; named volume phải được **provision đúng quyền**. `registry.example.invalid` là **placeholder**, không phải image để pull. Network `app-net` **không phải** firewall L7/egress allowlist. Với rootless/userns và OS khác, authority thay đổi; cần runtime evidence chứ không gán PASS chỉ từ mẫu.

### 3.3. Đọc Compose configuration đã render, hạn lộ bí mật

```bash
# CHỈ trên repo/CI được cấp quyền; render không deploy.
docker compose version
docker context show

# Parse JSON, chỉ lấy các trường cần cho policy thay vì log toàn bộ config.
# Lệnh có thể nhận thêm -f/-p/--profile thực tế của release.
docker compose config --format json \
  | jq '{services: (.services | with_entries(.value |= {
      image, user, privileged, read_only, cap_add, cap_drop,
      security_opt, network_mode, pid, ipc, pids_limit,
      volumes, tmpfs, networks, deploy
    }))}'
```

Một phiên bản Compose có thể biểu diễn/chuẩn hóa một số fields khác, hoặc không có `deploy` cho Docker local; **parser phải xử lý missing/unsupported fields như `INCONCLUSIVE` nếu có ảnh hưởng tới kiểm soát**. Tránh `docker compose config` nguyên văn vào public CI logs: sau interpolation có thể chứa plaintext `environment`, password, build args/secret paths. Nên pipe thẳng vào một **schema-aware policy evaluator** và lưu chỉ kết quả/field metadata cần thiết, với access control.

### 3.4. Docker `inspect` chỉ tập trung fields cần đo

Trên Docker Engine **được cấp quyền xem**, chọn container ID đã xác định **đúng context/instance**. `docker inspect` toàn object có thể lộ ENV/labels/secret references, nên giới hạn bằng `--format`:

```bash
# Chỉ chạy bởi trusted operator / inventory job, KHÔNG mount Docker socket vào app.
docker container inspect "$CONTAINER_ID" \
  --format 'ID={{.Id}} Name={{.Name}} ImageConfigID={{.Image}} Created={{.Created}} Running={{.State.Running}}'

docker container inspect "$CONTAINER_ID" \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker container inspect "$CONTAINER_ID" \
  --format 'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker container inspect "$CONTAINER_ID" \
  --format 'PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}} UsernsMode={{.HostConfig.UsernsMode}}'

docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '[.[] | {Type, Source, Destination, RW, Propagation}]'
```

**Giới hạn quan trọng:** `.Image` của container metadata là **local image ID/config digest**, không chắc là OCI registry manifest digest, còn `.Config.User` phản ánh image/container config, **không tự khẳng định UID process sau entrypoint chuyển user**. Docker Engine có thể normalize defaults (ví dụ nil/empty capability lists), và `ReadonlyRootfs` không áp `:ro` lên mọi volume. Kiểm `HostConfig` cho Docker-managed config, rồi có thể kiểm `/proc`, cgroups hoặc LSM ở **trusted host** theo yêu cầu assurance.

### 3.5. Map các trường Compose sang Docker Engine và nguy cơ drift

| Intent trong Compose/CLI | Docker Engine metadata thường liên quan | Ý nghĩa cần kiểm |
| --- | --- | --- |
| `image: repo@sha256:D` | `Config.Image`, `.Image`, `RepoDigests` ở image object | Có pull/resolve đúng D và platform? Local config ID khác registry manifest D |
| `user: "10001:10001"` | `Config.User` và process credentials | UID/GID có thực non-root không, có entrypoint đổi người dùng? |
| `privileged: false` | `HostConfig.Privileged` | Không được true dù Compose template sạch |
| `cap_drop: [ALL]` | `HostConfig.CapDrop`, kernel capability sets | Đã drop đủ? `cap_add`/effective capabilities có bất thường? |
| `security_opt: no-new-privileges:true` | `HostConfig.SecurityOpt`, kernel `NoNewPrivs` | Có áp tới process thực sự? |
| `read_only: true` | `HostConfig.ReadonlyRootfs`, `.Mounts` | Root filesystem RO, writable volumes/tmpfs vẫn tồn tại đúng scope |
| `volumes`/`tmpfs` | `.Mounts`, `HostConfig.Binds`, `Tmpfs` | Source/target/mode/propagation, host socket/sensitive path không bị cấp |
| `pid`/`ipc`/`network_mode` | `HostConfig.PidMode/IpcMode/NetworkMode` | Có chia namespace host ngoài ý định không? |
| `pids_limit`, CPU/memory | `HostConfig.PidsLimit`, resource fields, cgroups | Định mức hiệu lực theo daemon/cgroup/kernel thực |
| `devices`, `device_cgroup_rules` | `HostConfig.Devices`, device rules | Có phơi host devices ngoài policy không? |
| `restart`/healthcheck | `HostConfig.RestartPolicy`, `Config.Healthcheck`, State | Service restart/health theo contract; không thay evidence về quyền |

**Chỉ nhìn metadata không chứng minh process không mở thêm file/network handles qua daemon API hoặc không lấy được credentials**. Nếu Docker socket được mount, process có authority điều khiển daemon theo quyền socket, bất kể `:ro` trên mount; đó là violation ngay từ thiết kế với workload ứng dụng thông thường.

### 3.6. Container metadata và kernel process có thể khác nhau

`Config.User` có thể rỗng (Docker thường dùng root theo mặc định khi không có `USER` khác); hoặc entrypoint chạy `su-exec`/`gosu` và chuyển UID sau start. `HostConfig.CapDrop` ghi ý định daemon; kernel capabilities của **PID đang chạy** cần kiểm riêng nếu yêu cầu độ bảo đảm cao. Trên Linux, các nguồn như `/proc/<pid>/status` chứa `Uid`, `Gid`, `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp` được dùng bởi trusted host agent. Không đưa `/proc` host vào chính application Pod để tiện audit; làm vậy có thể tạo **một rủi ro mới**.

### 3.7. `docker compose ps` không thể hiện tất cả security flags

`docker compose ps` hiển thị danh sách service containers/states/ports và một số metadata tùy CLI version. Nó không đủ để kiểm `CapAdd`, seccomp, mounts, userns hoặc resources. Dùng Compose `config` cho desired, `ps` để **tìm đúng container IDs**, rồi `docker container inspect` có chọn lọc; so theo service/project/container ID/created time. **Không lấy tên container từ một Compose project khác** vì có thể là image/daemon hoàn toàn khác.

### 3.8. Không phải mọi Docker field đều thay đổi được in-place

Một số giới hạn resource có thể được điều chỉnh qua Docker update APIs (ví dụ các CPU/memory options được hỗ trợ), còn `User`, capabilities, mount layout, security options thường yêu cầu **recreate** container để áp config mới. Vì vậy deploy một Compose config mới rồi thấy process cũ vẫn chạy với mount/privilege cũ có thể là rollout chưa hoàn tất. **Không chỉnh file Docker trên host để sửa metadata sau khi tạo** hoặc coi `docker update` là công cụ thay mọi security property: cần nắm supported update semantics và validate container instance mới.

### 3.9. Docker context/rootless có thể thay đổi ý nghĩa của cùng YAML

Một Compose file chạy qua remote Docker context tạo bind mounts trên **daemon host**, không phải laptop. Rootless Docker và `userns-remap` có tác động khác nhau lên host UID/mount privilege, còn `docker.sock` rootful cho quyền quản trị host ở mức rất cao nếu connect được. Vì thế report phải có **Docker context, daemon mode/rootless status, host identity và effective source paths**. Không cho ứng dụng cầm socket Docker chỉ để thực hiện lệnh `inspect` trong production; dùng trusted inventory job với least privileges và audit.

## 4. Kubernetes: từ Deployment template đến Pod đang chạy

### 4.1. Deployment không phải Pod; Pod cũng chưa phải kernel evidence

Trong Kubernetes, Deployment điều khiển ReplicaSets, ReplicaSet điều khiển Pods, scheduler chọn node và kubelet tạo containers qua CRI runtime. `Deployment.spec.template.spec` là **Pod template mong muốn** của controller; `Pod.spec` là spec đã được API server chấp nhận cho **Pod riêng lẻ**, có thể khác do version/defaulting/mutating admission. `Pod.status` cho biết kubelet/cluster quan sát container như thế nào. Node-level CRI/OS cung cấp evidence về container instance. Thường cần **ít nhất hai phép đối chiếu**:

1. **Approved Git/Helm → live controller template**: kiểm image refs, volumes, security context, resources, ServiceAccount, annotations và generation.
2. **Owner-linked Pods → PodSpec → status/CRI**: kiểm Pod UID, imageID, containerID, node, phase/readiness, observed resources và runtime controls.

```mermaid
flowchart TD
    APP[GitOps approved commit C] --> D[Deployment template generation G]
    D --> R1[ReplicaSet revision R1]
    D --> R2[ReplicaSet revision R2]
    R1 --> P1[Old Pod UID P1]
    R2 --> P2[New Pod UID P2]
    R2 --> P3[New Pod UID P3]
    P1 --> S1[PodSpec / PodStatus]
    P2 --> S2[PodSpec / PodStatus]
    P3 --> S3[PodSpec / PodStatus]
    S1 --> N1[CRI container instance on node N1]
    S2 --> N2[CRI container instance on node N2]
    S3 --> N3[CRI container instance on node N3]
    POLICY[Policy and exception register] --> D
    POLICY --> S1
    POLICY --> S2
    POLICY --> S3
```

Một Pod rev cũ có thể tiếp tục chạy trong khi rollout còn tiến hành; không so **riêng** Pod đó với template rev mới rồi kết luận unauthorized mutation. Nhưng một Pod cũ vẫn mang **hostPath/privileged/secret scope nguy hiểm** vượt emergency deadline có thể là **security incident hoặc remediation failure**, dù trạng thái rollout được giải thích về mặt điều phối.

### 4.2. Manifest mẫu: cấu hình runtime mong muốn

```yaml
# Mẫu kiến trúc: KHÔNG APPLY trước khi thay digest và provision PVC/ConfigMap.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
  labels:
    app.kubernetes.io/name: invoice-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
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
          image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_64_HEX_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 256Mi}
          volumeMounts:
            - {name: temp, mountPath: /tmp}
            - {name: settings, mountPath: /etc/invoice, readOnly: true}
            - {name: data, mountPath: /app/data}
      volumes:
        - name: temp
          emptyDir: {sizeLimit: 64Mi}
        - name: settings
          configMap: {name: invoice-config}
        - name: data
          persistentVolumeClaim: {claimName: invoice-data}
```

Đây là **intent**, không phải kết quả đã chạy: image digest placeholder không hợp lệ, `invoice-config` và `invoice-data` phải tồn tại, process UID 10001 cần quyền ghi đúng volume, các secrets/DB/Service/probes phải thiết kế riêng. `imagePullPolicy: IfNotPresent` không thay **digest pinning** hay signature verification; nếu OCI digest đã pin và được kiểm đúng, cached image vẫn có thể hợp lệ theo trust policy, nhưng node runtime/registry provenance cần audit. Pod Security Restricted không bắt buộc `readOnlyRootFilesystem: true` trên mọi Kubernetes version; đây là **hardening tổ chức bổ sung**.

### 4.3. Kiểm Deployment generation và tình trạng rollout

Trên cluster/namespace được phép xem:

```bash
# Các lệnh dưới đây chỉ đọc metadata, không in raw Secrets/ENV.
kubectl config current-context
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{name: .metadata.name,
         uid: .metadata.uid,
         generation: .metadata.generation,
         observedGeneration: .status.observedGeneration,
         desiredReplicas: .spec.replicas,
         replicas: .status.replicas,
         updatedReplicas: .status.updatedReplicas,
         readyReplicas: .status.readyReplicas,
         availableReplicas: .status.availableReplicas,
         conditions: [.status.conditions[]? | {type,status,reason}]}'

kubectl -n security-lab rollout status deployment/invoice-api
```

`status.observedGeneration` cho biết controller đã quan sát generation nào; bằng `metadata.generation` **không tự chứng minh** tất cả Pods đã được replace, Ready hay security settings được enforce ở node. `updatedReplicas`/`readyReplicas` và điều kiện rollout hỗ trợ quyết định vận hành; cần nối từng Pod/ReplicaSet và kiểm runtime. `kubectl rollout status` có thể **chờ** nếu controller chưa hội tụ, nhưng không tự kiểm image CVEs, host namespaces hoặc LSM enforcement.

### 4.4. Đọc controller template chỉ những trường bảo mật

```bash
# Chỉ xuất những fields dùng đánh giá, tránh .env/.envFrom secret values.
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{name: .metadata.name,
         generation: .metadata.generation,
         template: {serviceAccountName: .spec.template.spec.serviceAccountName,
                    automountServiceAccountToken: .spec.template.spec.automountServiceAccountToken,
                    hostPID: .spec.template.spec.hostPID,
                    hostIPC: .spec.template.spec.hostIPC,
                    hostNetwork: .spec.template.spec.hostNetwork,
                    securityContext: .spec.template.spec.securityContext,
                    volumes: [.spec.template.spec.volumes[]? |
                              {name, kind: (keys | map(select(. != "name"))) }],
                    containers: [.spec.template.spec.containers[] |
                                 {name,image,imagePullPolicy,securityContext,resources,
                                  volumeMounts}]}}'
```

`volume kind` từ JSON keys là gợi ý, không thay đánh giá source path/type/CSI driver; muốn review hostPath phải đọc `.hostPath.path` nhưng kiểm **phạm vi output có thể nhạy cảm** trước khi lưu trong CI artifacts. Mẫu `jq` này phù hợp phần lớn PodSpec truyền thống, nhưng không định nghĩa mọi trường Linux/security context của Kubernetes phiên bản mới; policy engine cần schema/version support thực tế. `serviceAccountName` trống có thể default thành `default`, không có nghĩa không có identity.

### 4.5. Đọc ReplicaSet/Pod cùng ownerRefs để không so sai revision

```bash
kubectl -n security-lab get rs -l app=invoice-api -o json \
  | jq '[.items[] | {name: .metadata.name,
                    uid: .metadata.uid,
                    createdAt: .metadata.creationTimestamp,
                    revision: .metadata.annotations["deployment.kubernetes.io/revision"],
                    owners: [.metadata.ownerReferences[]? | {kind,name,uid}],
                    desired: .spec.replicas,
                    ready: .status.readyReplicas,
                    imageRefs: [.spec.template.spec.containers[] | {name,image}]}]'

kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {name: .metadata.name,
                     uid: .metadata.uid,
                     creationTimestamp: .metadata.creationTimestamp,
                     owners: [.metadata.ownerReferences[]? | {kind,name,uid}],
                     node: .spec.nodeName,
                     phase: .status.phase,
                     images: [.spec.containers[] | {name,image}],
                     statuses: [.status.containerStatuses[]? |
                               {name,containerID,image,imageID,ready,restartCount,state}]}]'
```

**Lưu ý:** `app=invoice-api` là selector **theo labels mà người tạo workload đặt**, chưa bảo đảm tất cả Pods thuộc Deployment. Khi cần tính coverage, so ownerReferences UID và Deployment selector/ReplicaSet owner, kiểm pods không có label/sidecars/init. Một Pod bị xóa trong lúc truy vấn sẽ gây kết quả thiếu, nên thu timestamp/retry có giới hạn. Trên Pod chưa chạy, `containerStatuses` có thể không có và `imageID` chưa resolve; đánh dấu `NOT_STARTED/INCONCLUSIVE` cho runtime enforcement.

### 4.6. PodSpec đã qua defaulting/mutating admission khác desired template

Một số mutation hợp lệ thường gặp: admission đặt seccomp default, LimitRange cấp resource defaults, sidecar/service mesh injection, image reference rewrite sang digest, operator thêm volume/annotations, service-account token projection. Nhưng mutating webhook có thể bị cấu hình sai hoặc bị chiếm: một sidecar `privileged`, hostPath mới hoặc SA token quá quyền **vẫn là vi phạm** dù do admission tạo. Nên có policy **trên PodSpec sau mutation** và kiểm active webhook configurations/ownership.

| Nguồn sai khác | Ví dụ | Cách phân loại |
| --- | --- | --- |
| Kubernetes default | `imagePullPolicy` được default theo quy tắc khi tạo container spec | `APPROVED_DEFAULT` nếu nằm trong baseline |
| Mutating webhook | Thêm metrics sidecar hoặc file config mount | `APPROVED_MUTATION` nếu identity/privilege/volume đạt policy |
| LimitRange | Đặt default CPU/memory resources | `APPROVED_DEFAULT` nhưng phải đối chiếu resource limits cuối |
| Service mesh injection | Thêm sidecar/init container, ports/iptables theo cách triển khai | Review permissions/capabilities/egress và signer của injected image |
| Controller rollout | Rev cũ còn chạy khi rev mới deploy | `TRANSIENT_ROLLOUT` trong SLA; `OVERDUE` nếu quá hạn |
| Manual `kubectl patch` | Thay image/SA/mount không qua Git | `UNAUTHORIZED_DRIFT` nếu không có approval |
| Ephemeral debug container | `pods/ephemeralcontainers` subresource đã dùng | Exception incident/time-boxed, cần audit container mới |

Không nên **xóa/đổi mutate hợp lệ** chỉ để file runtime giống hệt source YAML. Làm vậy có thể phá service mesh/telemetry/identity. Thay vì so strict text equality, kiểm **approved equivalence rules và security invariants**.

### 4.7. PodStatus cung cấp trạng thái, không phải phiên bản đầy đủ của PodSpec

Trong Kubernetes, `status.phase=Running` chỉ mô tả **Pod được bind node và ít nhất một container đang/chạy/đang start/restart** theo semantics, không chứng minh ứng dụng ready hay mọi security constraints đã enforce. `containerStatuses[].state`, `ready`, `restartCount`, `started`, `containerID`, `imageID` là các tín hiệu hữu ích. Container có `restartCount>0` có thể đã được tạo lại; audit phải lấy **containerID mới**. `kubectl describe pod` thường có events/config và có thể lộ names/paths nhạy cảm; không dump đầy đủ vào public logs.

### 4.8. Init containers, sidecars và ephemeral containers cũng là runtime scope

Policy cần xem:

- `.spec.initContainers[]` và `.status.initContainerStatuses[]` (bao gồm sidecar-style init containers có restartPolicy `Always` ở các phiên bản hỗ trợ).
- `.spec.containers[]` và `.status.containerStatuses[]` cho app/sidecar thông thường.
- `.spec.ephemeralContainers[]` và `.status.ephemeralContainerStatuses[]` khi admin dùng `kubectl debug` theo quyền `pods/ephemeralcontainers`.

**Không chỉ kiểm container có tên `api`.** Một init container privileged hoặc debug container có host namespaces/mounts ngoài policy có thể tạo đường truy node/secret. Ephemeral containers là cơ chế debug riêng, có RBAC và admission semantics riêng; việc không hiện trong Deployment template **không tự là tấn công**, nhưng phải có audit/approval/expiry khi làm security attestation.

## 5. Xác minh securityContext thật sự: UID, capabilities, seccomp và LSM

### 5.1. Bảng đối chiếu từ intent đến runtime enforcement

| Security invariant | Kubernetes intent/PodSpec | Bằng chứng runtime bổ sung | Không thể kết luận chỉ từ YAML |
| --- | --- | --- | --- |
| **Không chạy root** | `runAsNonRoot: true`, `runAsUser`, `runAsGroup` | Process UID/GID, Linux user namespace mappings, image `USER` | `USER` trong Dockerfile/PodSpec đủ chứng minh mọi process đều non-root |
| **Không privileged** | `containers[].securityContext.privileged: false` | CRI/container runtime config, effective capabilities/mount/device access | `privileged:false` nghĩa không thể gọi host control API qua socket |
| **Không leo đặc quyền qua exec** | `allowPrivilegeEscalation: false` | Linux `NoNewPrivs` cho đúng process khi khả dụng | `NoNewPrivs=1` xóa quyền hiện có hoặc secrets |
| **Giới hạn capabilities** | `capabilities.drop: [ALL]`, `add` theo allowlist | `/proc/<pid>/status` capability sets, CRI OCI spec | Chỉ cần tìm chuỗi `drop ALL`, bỏ qua các quyền add/ambient/host |
| **Seccomp** | `seccompProfile.type: RuntimeDefault/Localhost` | Runtime OCI spec + `/proc/<pid>/status Seccomp`, seccomp audit/denials | `Seccomp: 2` đủ chứng minh đúng profile/chặn exploit primitive |
| **AppArmor/SELinux** | `appArmorProfile`/`seLinuxOptions` theo version | Node LSM enabled/enforcing, process label/profile, audit events | Một field YAML trên node không hỗ trợ LSM là enforcement PASS |
| **Root filesystem RO** | `readOnlyRootFilesystem: true` | OCI spec/mountinfo, controlled write-deny test | Mọi `emptyDir`/PVC/temp mount cũng read-only |
| **Không host mounts** | `volumes`, `volumeMounts` không có `hostPath` | Runtime mount list/source, node scope, policy/CRI info | Volume name sạch nghĩa backend CSI không có rủi ro |
| **Không host namespaces** | `hostPID`, `hostIPC`, `hostNetwork`, `shareProcessNamespace`, container namespace settings | Runtime namespace IDs / OCI spec khi cần | HostNetwork false nghĩa egress đã bị chặn |
| **Không Docker/CRI control sockets** | Không mount `hostPath` sockets, không cấp remote API credentials | Mount inventory + identity/network/API permission review | `docker.sock` không xuất hiện trong string search là đủ |

Độ bảo đảm phụ thuộc threat model. Application namespace đa tenant có thể yêu cầu policy **deny từ admission** rồi lấy **một số runtime evidence từ trusted node agent** để xác nhận enforcement. Không cần cấp app `privileged` hoặc mount host `/proc` chỉ để chạy công cụ audit; làm vậy tạo thêm attack surface.

### 5.2. `runAsNonRoot` và `runAsUser` không đồng nghĩa toàn bộ process dùng cùng UID

`runAsNonRoot: true` yêu cầu container không chạy với root user theo cơ chế kubelet/runtime; `runAsUser: 10001` chỉ định UID tại start khi hỗ trợ. Nhưng một process có thể spawn subprocess, mount volumes có quyền khác hoặc chuyển identity theo quyền hợp lệ. Với UID user namespaces, container UID 0 có thể map sang subordinate UID trên host; **non-root trên host** khác **non-root trong namespace**. Đừng chọn **một** giá trị `Uid` để suy mọi process/tài nguyên trong container an toàn. Xem image `USER`, PodSpec, CRI/process evidence và effective DAC/ACL; hạn root/capabilities/host mounts theo security policy.

### 5.3. Không lấy `docker inspect Config.User` thay cho UID của tiến trình đang chạy

`Dockerfile USER` có thể khai báo bằng tên, UID hoặc bỏ trống, và startup script có thể chuyển UID. Một command kiểm **bên trong sandbox lab vô hại** bằng `id -u`, `id -g` cho biết UID của command test, không nhất thiết PID 1 hay toàn bộ processes. Muốn chắc PID 1, cần xem actual process credentials từ **trusted node telemetry** gắn với container ID/PID namespace; không `kubectl exec -- cat /proc/1/environ` trên workloads chứa secrets. `exec` cũng phụ thuộc shell/tool được cài trong image, nên distroless image không có shell không có nghĩa kiểm chứng thất bại về mặt bảo mật.

### 5.4. Linux capability sets: Effective, Permitted, Bounding, Ambient

Linux biểu diễn capabilities theo nhiều bộ. Ví dụ `/proc/<pid>/status` có `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb`; một `CapEff` hiện nhỏ có thể **không đủ** nếu process vẫn có khả năng lấy thêm quyền từ permitted set/đường exec theo configuration. Kiểm policy theo **runtime OCI spec và các capability sets** khi cần, có chú ý đến kernel/version/UID mappings. Một process `CapEff: 0000000000000000` vẫn có quyền đọc credentials/files và gọi HTTP API mà UID cho phép, nên **không tự làm app không thể gây hại khi RCE**.

Nếu tool/host có `capsh`, có thể decode **một capability bitmap đã được phép thu** để hiểu tên quyền; không sử dụng `capsh` trong app Pod production để tự thay privilege. `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN` và device/host namespace permissions cần đánh giá risk đặc biệt, nhưng **cấm các capability này không thay việc loại Docker socket** khỏi app.

### 5.5. Seccomp: “filter mode enabled” khác “đúng policy đã enforce”

`seccompProfile: RuntimeDefault` là baseline theo runtime, nhưng profile/default syscalls có thể thay giữa containerd/runc/CRI-O/kernel versions. Linux `Seccomp: 2` trong `/proc/<pid>/status` cho thấy **seccomp filter mode** với process, không mô tả chi tiết nội dung profile. Một syscall bị chặn trong staging có thể không cần thiết cho app, nhưng cũng có thể là syscall ứng dụng mới cần sau update. Kiểm:

- Manifest/PodSpec `type` và (nếu `Localhost`) profile name/path được provision trên **đúng nodes**.
- Kubelet/CRI runtime OCI spec và các seccomp status/denial audit nếu policy cho phép.
- Functional regression trên actual node/kernel/architecture; không chỉ chạy startup một lần.
- Negative tests an toàn trong lab **được platform duyệt** cho syscall bị cấm; không cần thử kernel exploit.
- Nếu workload chạy Windows hoặc runtime không hỗ trợ Linux seccomp, đánh giá với **OS-specific equivalent**, không tự ghi `PASS`.

### 5.6. AppArmor và SELinux: cần xem node support/enforcement

Trên Linux, AppArmor/SELinux (tùy phân phối) có thể hạn hành vi process với mandatory access control. `securityContext.appArmorProfile` và `seLinuxOptions` được cấu hình theo Kubernetes version, nhưng **node có cài/enforce profile và đúng labels không** là câu hỏi riêng. Nếu profile `Localhost` chưa được provision hoặc runtime/LSM không hỗ trợ, Pod có thể fail create hoặc semantics khác theo version; không ghi `LSM_ENFORCED` chỉ vì field YAML tồn tại. Một profile ở **complain/permissive** không chặn như enforce. Kiểm bằng **trusted host policy/audit/denial events** và positive tests để tránh phá app.

### 5.7. Read-only root filesystem vẫn có volume writable

`readOnlyRootFilesystem: true` có thể ngăn tạo/sửa file trong layer rootfs của container, nhưng **writable `emptyDir`, PVC, secrets projected theo semantics, tmpfs và các mounts riêng** vẫn có khả năng ghi tùy cấu hình. Khi so sánh, map `volumeMounts` theo `name` tới `.spec.volumes` và đánh giá source/mode. Nếu app cần `/tmp`, dùng `emptyDir`/`tmpfs` giới hạn, tránh mount nguyên `/tmp` của host. Một `readOnly: true` trên host secret mount **không chặn đọc/exfiltration**; socket Docker `:ro` **không hạn Docker API verbs**.

### 5.8. `privileged=false` không phải chứng cứ không có host control plane

Một Pod `privileged: false`, `allowPrivilegeEscalation: false`, `runAsUser: 10001` nhưng mount `/var/run/docker.sock` có thể gọi daemon nếu socket permissions cho phép; daemon rootful có authority host rất cao. Vì vậy audit phải tìm **Docker/containerd/CRI sockets, hostPath, remote Docker TLS/SSH client credentials**, không chỉ kiểm Pod SecurityContext. Đây là lý do các lớp Docker socket/mounts và Linux privilege controls phải được kiểm riêng.

### 5.9. Hiệu lực của policy phụ thuộc chính xác phiên bản/runtime/OS

Không có một câu lệnh `kubectl` chung chứng minh tất cả Linux security mechanisms ở mọi nền tảng. Kubernetes API thể hiện desired PodSpec và status; runtime CRI có thể cung cấp OCI spec/config theo runtime implementation; Linux host cho kernel evidence nhưng yêu cầu **node privileges rất nhạy cảm**. Windows containers có cơ chế isolation/ACL/job objects khác Linux, và một số fields Linux không áp dụng. Report phải ghi **OS, architecture, runtime version, kernel, cgroup version và LSM mode**, không mặc định unknown là disabled hoặc enabled.

## 6. Khi cần assurance cao: đối chiếu CRI, `/proc` và cgroups trên node

### 6.1. Tại sao `kubectl get` chưa đủ để xác nhận kernel enforcement?

PodSpec là hợp đồng control plane, và kubelet/CRI runtime chịu trách nhiệm biến hợp đồng thành container processes. Một lỗi node runtime, cấu hình kernel không hỗ trợ, cluster policy exempt, mutation ở admission hoặc trạng thái container chưa khởi động có thể làm **expectation không được thực thi theo cách team tưởng**. Bằng chứng kernel có thể gồm process credentials/capability sets, seccomp mode, namespace/mountinfo, cgroup CPU/memory/PIDs và LSM denials. Tuy nhiên đây là **hoạt động của node security/platform owner**, không phải quyền mặc định của ứng dụng.

### 6.2. CRI introspection là công cụ đặc quyền, không phải API application

`crictl` giao tiếp với **Container Runtime Interface** trên node (ví dụ containerd/CRI-O). Kiểm status có thể cần truy runtime socket được bảo vệ; người có quyền socket này có thể có quyền quản trị node/containers rất lớn. **Không mount containerd/CRI socket vào Pod ứng dụng để chạy `crictl inspect`**. Nếu tổ chức cần deeper verification, triển khai trusted node agent/attestation collector có scope, publisher, SA/RBAC/network/LSM và audit được phê duyệt.

Đối với một operator được phép trên **node lab**, hình thức đọc mang tính gợi ý:

```bash
# CHỈ TRÊN NODE LAB do platform owner quản trị; không chạy trong app Pod.
# crictl và CRI endpoint đã cấu hình; ID do runtime/POD mapping xác minh.
crictl version
crictl inspect "$RUNTIME_CONTAINER_ID" \
  | jq '{status: .status,
         runtimeInfoKeys: (.info | if type=="object" then keys else [] end)}'
```

**Không có schema `.info.runtimeSpec` thống nhất tuyệt đối** giữa mọi CRI/runtime versions. Tránh dùng output `crictl inspect` nguyên văn đưa lên công khai: nó có thể chứa mounts/labels/annotations/arguments, paths và thông tin runtime nhạy cảm. Nếu thiếu quyền/node access, giữ `NOT_VERIFIED_AT_CRI` và dùng bằng chứng khác có thẩm quyền thay vì gắn socket vào Pod.

### 6.3. `/proc/<pid>/status` chỉ đọc cho một process cụ thể

Trong **node lab Linux được cấp quyền**, trusted operator có thể xem các trường không nhạy cảm theo PID đã map tới container instance:

```bash
# Chỉ khi platform owner đã xác minh PID mapping và quyền truy /proc.
# KHÔNG in /proc/<PID>/environ, cmdline hay fd symlinks chứa secret.
grep -E '^(Name|State|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' \
  "/proc/$HOST_PID/status"
```

**Giới hạn:** `Uid`/`Gid` có real/effective/saved/filesystem IDs; cần giải thích mapping qua user namespaces. `Seccomp: 2` chỉ thể hiện seccomp filter mode, không xác minh profile cụ thể. `/proc` có thể bị mount hạn chế (`hidepid`), process có thể biến mất/restart, hoặc container runtime nằm trong namespace khác. Đối chiếu PID/Pod UID/containerID/node/time trước khi đọc; nếu không có mapping tin cậy, **đừng lấy một PID bất kỳ làm evidence**.

### 6.4. Mountinfo và readonly phải map đúng mount namespace

Trên Linux, `/proc/<pid>/mountinfo` mô tả mount namespace của process, bao gồm rootfs và submounts. `ro`/`rw` có thể xuất hiện ở cả mount options và filesystem superblock options, và overlayfs/volume mount sources không hiển thị giống Pod YAML. Một path `readOnlyRootFilesystem` có thể có **overlay root RO nhưng `/tmp` RW** do `emptyDir`; cần xác minh theo **đúng process mount namespace**, không đọc `mount` trên host rồi kết luận đó là mount table của container. Không dùng `nsenter`/chỉnh mount namespaces trong production chỉ để tiện bài lab; nếu cần, giao cho approved node agent/forensics tool.

### 6.5. Cgroups CPU/memory/PIDs: phải tính tới cgroup v1/v2 và systemd

Container resource limits có thể được runtime phản ánh qua **Linux cgroup files**. Với cgroup v2 thường gặp, `cpu.max` là quota/period (hoặc `max` nếu không giới hạn) và `memory.max` là memory limit bytes (hoặc `max`), `pids.max` là giới hạn tiến trình. Với cgroup v1, tên files/semantics khác; systemd/Kubernetes có thể dùng nested cgroup paths. Một bộ thu thập phải biết **container cgroup path được map từ PID**, kernel/cgroup mode và conversions, không đọc `/sys/fs/cgroup/cpu.max` ở host root rồi suy đó là Pod app.

| Lớp | Nguồn theo nền tảng | Điều kiểm |
| --- | --- | --- |
| Kubernetes Pod spec | `containers[].resources.requests/limits` | Desired requests/limits, resize policy |
| Kubernetes Pod status | `containerStatuses[].resources` khi được hỗ trợ | CPU/memory resources hiện được báo đã cấu hình cho container |
| CRI/OCI runtime | Container config/spec theo runtime | Linux resource limits được truyền tới runtime |
| Linux cgroup v2 | Container cgroup `cpu.max`, `memory.max`, `pids.max` | Kernel-enforced quota/limit **nếu đúng cgroup path và mode** |
| Monitoring | CPU throttling, OOMKilled, restarts, memory pressure | Operational behavior; không tự chứng minh giới hạn đúng |

**Đặc biệt:** `cpu: 500m` limit không có nghĩa container luôn tiêu thụ 0,5 core; đó là **giới hạn CPU time/quota theo scheduler/cgroup** khi được áp. `memory: 256Mi` không có nghĩa RSS sẽ đúng 256Mi; limit và usage đo hai đại lượng khác. Requests ảnh hưởng scheduling/resource allocation, **không phải hard usage cap** như memory limit.

### 6.6. Khi node telemetry đáng tin cũng có giới hạn

Kernel/CRI status được lấy tại một thời điểm; attacker có thể đã đọc secret trước lúc snapshot, hoặc node agent có thể mất events khi quá tải. Runtime process `NoNewPrivs=1` không chứng minh application authorization; một NetworkPolicy có thể chặn TCP egress nhưng không điều khiển UNIX socket Docker host. Do đó phải kết hợp **API policy + runtime evidence + incident/threat intel + least-privilege identity + application tests**.

### 6.7. Không sử dụng kiểm thử phá hủy để chứng minh bảo mật

Không tạo privileged test container, cố `nsenter` vào host, mở Docker socket để tạo container mới, truy file `/etc/shadow` hay dùng CVE exploit payload. Trong lab được phê duyệt, kiểm chính sách **từ chối** bằng Pod admission dry-run/fixture, dùng harmless file write trên `emptyDir` hoặc restricted test filesystem. Nếu cần proof cgroup/seccomp enforcement ở mức sâu, team platform/security thực hiện kiểm thử **không khai thác** trên isolated node, có logs/rollback và owner.

## 7. Image identity: tag, manifest digest, platform và container đang chạy

### 7.1. Cùng một image tag không đảm bảo cùng bytes

`registry.example.com/finance/invoice-api:1.4.2` có thể bị retag hoặc mirror; Pod được tạo lúc T0 pull digest D1, Pod khác lúc T1 pull D2 dù `.spec.containers[].image` **vẫn ghi cùng tag**. Vì vậy muốn kiểm “container đang chạy đúng release” phải liên kết **OCI subject digest được phê duyệt → Pod image reference → runtime `imageID`/containerID**. Một lệnh `docker pull` hiện tại với tag đó **không chứng minh** container cũ đã được tạo từ cùng bytes.

```mermaid
flowchart LR
    CI[Trusted CI release] --> D[Approved OCI digest D + platform]
    D --> SIG[Signature/SBOM/provenance verified]
    SIG --> DEP[Deployment image ref and policy]
    DEP --> POD[Pod UID / container ID]
    POD --> IMG[PodStatus imageID / CRI image identity]
    IMG --> COMP{Matches approved subject and platform?}
    COMP -->|yes| NEXT[Continue runtime security evaluation]
    COMP -->|no / unknown| DENY[Drift, hold or investigate]
```

### 7.2. OCI index/manifest/config digests khác nhau

Một **multi-platform image index** (manifest list) trỏ tới leaf manifests cho `linux/amd64`, `linux/arm64` và các platform khác. `imageID` trong Kubernetes status có **format phụ thuộc CRI/container runtime**, có thể trỏ tới digest theo cách không giống raw OCI index digest; Docker Engine `.Image` thường là **image config ID**. Không so string một cách mù quáng rồi báo `MISMATCH` nếu một bên là index digest, bên kia là leaf/config digest. Verification phải biết media type, platform/node architecture và mapping registry descriptors.

| Giá trị | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `repo:tag` | Deployment/Compose image reference | Tên có thể thay đổi đích |
| `repo@sha256:INDEX` | OCI registry | Digest content-addressed của index, chứa platform descriptors |
| `repo@sha256:LEAF` | OCI registry | Digest manifest cho một platform cụ thể |
| `sha256:CONFIG` | Docker local image ID/OCI config | Config object; **không mặc định bằng manifest digest** |
| `status.containerStatuses[].imageID` | Kubelet/CRI | Runtime-reported image identity, format có thể khác |
| `status.containerStatuses[].containerID` | Kubelet/CRI | Container instance ID; đổi khi restart/recreate |

### 7.3. Các lệnh lấy bằng chứng image an toàn

```bash
# Registry read-only, image tag do lab/CI cung cấp.
docker buildx imagetools inspect "$IMAGE_REF"

# Raw index/manifest JSON để biết mediaType/platforms (nếu là index).
docker buildx imagetools inspect --raw "$IMAGE_REF" \
  | jq '{mediaType, manifests: [(.manifests // [])[] |
       {digest, mediaType, platform}]}'

# Kubernetes: identity của từng container instance và node hiện tại.
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     containers: [.status.containerStatuses[]? |
                       {name,image,imageID,containerID,ready,restartCount}]}]'
```

Image digests cần đến từ **trusted release record/registry metadata**, không phải được tự bịa từ `sha256sum` của một file tar export. Nếu OCI ref không truy cập được, `imageID` không có hoặc node/arch mismatch, đánh dấu **`IMAGE_IDENTITY_INCONCLUSIVE`**, không cho rằng image đúng vì “tên có chứa `1.4.2`”.

### 7.4. Chữ ký image không xác minh runtime security context

Một image đã ký bởi đúng Cosign/Notation publisher, có SBOM và scan PASS vẫn có thể chạy bằng `privileged: true`, hostPath Docker socket, broad egress hoặc root user do Pod config. Ngược lại một Pod securityContext tốt có thể chạy từ **untrusted registry/tag**. Policy release phải kiểm **cả hai**: `IMAGE_TRUST_VERIFIED` và `RUNTIME_CONFIG_VERIFIED`, gắn với cùng **image digest/container instance**. Signature của image D1 không áp cho D2 chỉ vì tag giống.

### 7.5. Phát hiện rollout chưa cập nhật toàn bộ fleet

Deployment đã thay image sang D2 nhưng Pod P1 vẫn chạy D1 vì đang drain, node unavailable hoặc rollout stalled. Dashboard nên hiển thị **số replicas mỗi digest/Revision/Node**, không chỉ `latestRelease=D2`. Với một CVE đã biết đang bị khai thác, chính sách có thể không cho Pod D1 tiếp tục chạy quá hạn khẩn cấp ngay cả khi rolling update bình thường. Nhưng không tự force-delete stateful Pods: phối hợp IR/SRE để đảm bảo dữ liệu/availability.

### 7.6. Kiểm chữ ký và scan theo subject nhưng không sao chép credentials

Nếu doanh nghiệp dùng Cosign/Sigstore, Notation, SBOM, SLSA provenance hoặc vulnerability scanner, verifier phải kiểm **đúng OCI subject digest và publisher identity**. Không chỉ chạy `cosign tree` hay `notation ls` rồi ghi “trusted”; đó có thể chỉ là signature discovery. Không dùng registry credentials, private signing key hoặc OAuth tokens trực tiếp trong sample shell/hồ sơ drift. CI nên lưu **verification decision, signer/issuer, trusted-root/policy revision và subject D** trong hệ thống có quyền phù hợp.

## 8. CPU, memory, PIDs: khi desired và actual khác nhau có thể là trạng thái hợp lệ

### 8.1. Phân biệt request, limit, allocation, utilization và enforcement

Trong Kubernetes, **requests** phục vụ scheduling và resource allocation, còn **limits** là giới hạn tiêu thụ do kubelet/runtime/kernel áp theo cơ chế tương ứng; CPU throttling và memory OOM có semantics khác nhau. `status.containerStatuses[].resources` trên Kubernetes có hỗ trợ phản ánh **tài nguyên thực đã cấu hình/đang được kubelet ghi nhận** cho container, không phải usage. `kubectl top` hoặc metrics-server cho **utilization**, không chứng minh đúng `cpu.max`/`memory.max` của cgroup.

| Dữ liệu | Ví dụ | Dùng để kết luận gì? |
| --- | --- | --- |
| Spec CPU request | `100m` | Scheduler tính capacity, không phải CPU usage cap |
| Spec CPU limit | `500m` | Desired quota theo policy |
| Spec memory request | `128Mi` | Scheduling/reservation tương đối, không phải RSS |
| Spec memory limit | `256Mi` | Desired memory ceiling, OOM behavior theo cgroup/kernel |
| ContainerStatus resources | Đã được kubelet/runtime áp, khi API/runtime hỗ trợ | Quan sát actual resource config, có thể tạm khác spec khi resize |
| cgroup v2 `cpu.max` | Quota/period hoặc `max` | Kernel CPU quota tại đúng container cgroup |
| cgroup v2 `memory.max` | Bytes hoặc `max` | Kernel memory limit tại đúng cgroup |
| `kubectl top`/Prometheus | CPU/memory usage | Hành vi tiêu thụ, có sample interval/lag |
| `restartCount` / `OOMKilled` | Restart và termination reason | Tín hiệu bất ổn, không tự suy CPU/memory limit không tồn tại |

### 8.2. Kubernetes có thể thay CPU/memory mà không thay Pod instance

**In-place Pod vertical scaling** cho container CPU/memory đạt trạng thái ổn định (stable) từ Kubernetes **v1.35** theo tài liệu Kubernetes chính thức. Các giá trị `spec.containers[*].resources` có thể là desired resources được cập nhật qua **Pod resize subresource**, trong khi `.status.containerStatuses[*].resources` phản ánh các resources đã được áp/thực hiện theo semantics của phiên bản hiện tại. Kubelet có thể xử lý resize trễ hoặc yêu cầu restart tùy resource/policy, nên **spec khác status trong cửa sổ được phép** không mặc định là intrusion. Phải đọc conditions như `PodResizePending`, `PodResizeInProgress`, generation/timestamps và resizePolicy.

```mermaid
flowchart LR
    OLD[Container running: CPU 250m] --> REQ[Approved resize: desired CPU 500m]
    REQ --> WAIT[Pending/InProgress, kubelet tries apply]
    WAIT --> ACT[status.resources and cgroup match new allocation]
    WAIT --> FAIL[Deferred/Infeasible: review capacity or policy]
    ACT --> DONE[Record actual effective limit and time]
```

**Đừng áp một quy tắc so `spec == status` cho mọi Kubernetes version hoặc mọi loại field.** Một số fields security không được update in-place; thay image/user/hostPath thường cần Pod replacement hoặc có constraints khác. Tài liệu của phiên bản cluster quyết định tính hợp lệ của resize và các status fields; Windows Pods và một số runtime policies có limitations riêng.

### 8.3. Lệnh read-only để tìm spec/status resource mismatch

```bash
# Chỉ xem data đã được phép; không thay/resize Pod.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         generation: .metadata.generation,
         desired: [.spec.containers[] | {name,resources,resizePolicy}],
         reported: [.status.containerStatuses[]? |
                    {name,containerID,resources,allocatedResources}],
         resizeConditions: [.status.conditions[]? |
           select(.type=="PodResizePending" or .type=="PodResizeInProgress") |
           {type,status,reason,observedGeneration}]}'
```

Nếu `.status.containerStatuses[].resources` vắng mặt trên version/runtime không hỗ trợ, **không suy `resources={}` nghĩa không có limit**. Kết luận phải dùng known API support, CSI/runtime/cgroup validation nếu cần. Một case `resources=500m` và usage `200m` **không phải drift**; resource usage có thể thấp hơn limit là bình thường.

### 8.4. Docker resources có thể thay bằng update APIs

Docker Engine có một số `docker update` resource options (ví dụ CPU/memory/PIDs tùy version), vì vậy `.HostConfig`/cgroup hiện tại có thể khác Compose version đã dùng lúc tạo container. Để xác định **authorization**, xem Docker API audit/event logs, CI/change records và current HostConfig. Không tự sửa container đang chạy trong lab để tạo drift khi không được yêu cầu; xây fixture configuration/policy engine thay vì thực hiện resource attacks.

### 8.5. PIDs, ephemeral storage và OOM cần được kiểm riêng

`pids_limit`/cgroup `pids.max` giới hạn số tasks/processes theo policy; Kubernetes PID limits có thể đặt ở node/kubelet hoặc workload tùy implementation, không giả định mọi Pod mặc nhiên có `pids.max` riêng theo YAML. `emptyDir` kích thước/ephemeral storage pressure có thể làm node disk đầy; `readOnlyRootFilesystem` không tự giới hạn writable volumes. OOMKilled và restart loops có thể phản ánh workload cần resources hợp lệ hoặc DoS; **đừng bỏ memory limit** chỉ để làm dashboard không đỏ, cần SRE/Security review.

### 8.6. Không lấy một số đo tài nguyên đơn lẻ làm compliance

Trên node cgroup v2, `memory.max=max` ở **một cgroup path sai** không chứng minh container thật không có memory limit; `cpu.max` sau in-place resize có thể cập nhật ở thời điểm khác PodStatus. Thu node/container ID/path chính xác, timestamp và source trust; nếu data plane/node inaccessible, ghi `ENFORCEMENT_NOT_VERIFIED` và policy quyết định hold/review, không tự đóng finding.

## 9. Network và host namespaces: PodSpec, policy, CNI và traffic thực tế

### 9.1. `hostNetwork: false` chưa là chính sách giảm egress

Pod không dùng hostNetwork vẫn có thể gọi Internet hoặc dịch vụ nội bộ tùy CNI/network rules. Kubernetes **NetworkPolicy** phần lớn vận hành theo Pod selectors, namespace selectors, IP/CIDR và ports ở L3/L4 khi CNI hỗ trợ; không tự kiểm OAuth scopes, HTTP methods hoặc dữ liệu trong request. **Chỉ nhìn `hostNetwork=false` không chứng minh lateral movement/SSRF/exfiltration đã bị chặn**.

### 9.2. Phân biệt cấu hình mạng ở bốn lớp

| Lớp | Bằng chứng | Hạn chế |
| --- | --- | --- |
| PodSpec | `hostNetwork`, `dnsPolicy`, `hostAliases`, container ports | Intent, containerPort không tự mở firewall/port |
| Kubernetes NetworkPolicy objects | `podSelector`, `policyTypes`, ingress/egress rules | API objects không chứng minh CNI đang enforce; allowed rules cộng dồn |
| CNI/service mesh policies | Plugin-specific policies, L7 auth/identity/tunneling | Semantics khác nhau, proxy injection có thể mutate Pod |
| Runtime flow tests/telemetry | Approved source/destination ALLOW, forbidden DENY, flow logs | Cần test identity, time, NAT/mesh paths; timeout có thể do server lỗi |

### 9.3. NetworkPolicies có cơ chế allow rules cộng dồn

Một policy `default-deny` chọn Pod và một policy khác `allow-all-egress` cũng chọn Pod có thể làm mục tiêu deny không đạt. Đừng so một policy object với file Git mà không xem **tất cả policies cùng chọn Pod**, namespace labels, CNI support, service mesh và host/node traffic exceptions. Khi cần xác minh, làm **positive test** tới gateway/DB được phép và **negative test** tới mock endpoint bị cấm trong namespace lab, có **CNI flow evidence** nếu có. Không gửi SSRF/exfil payload thật.

### 9.4. Service mesh mutation có thể thay cả Pod spec và packet path

Sidecar injection có thể thêm containers, init rules, ports, volumes, env và CNI/eBPF interception tùy mesh. Một Pod có `securityContext` phù hợp cho app nhưng injected sidecar image hoặc init privileges ngoài policy có thể tạo risk mới. Xem **effective PodSpec** sau admission, image digests/identities của từng container và runtime flow behavior; không xóa sidecar chỉ để `PodSpec` khớp YAML nguyên bản nếu nó được cấp phép và cần cho traffic policy.

### 9.5. Docker network inspect chưa chứng minh API authorization

Docker `HostConfig.NetworkMode`/container NetworkSettings có thể xác nhận bridge/host/none và IP/ports được cấp; nó không tự kiểm container có network egress tới secret manager hay không, hoặc có cloud/IAM credentials rộng. Một app ở bridge network vẫn có thể gọi Docker Engine qua mounted UNIX socket mà NetworkPolicy TCP không nhìn thấy. Phải review cả **filesystem API endpoints, network credentials, egress policies và backend authorization**.

### 9.6. State drift mạng có thể do label/namespace thay đổi

Ngay cả khi Pod không đổi, labels của namespace, Service selectors, NetworkPolicy selectors, gateway config, CNI version hoặc policy mode có thể thay. Dashboard compliance không nên chỉ re-evaluate khi image digest đổi; cần trigger trên **policy/labels/config changes**, CNI upgrades và observability agent failures. Kết quả negative test tại T0 không tự chứng minh enforcement tại T1 sau khi policy khác được thêm.

## 10. Volume mounts, host filesystem và writable paths: đối chiếu nguồn tới đích

### 10.1. Mounts là một phần của authority, không phải chi tiết kỹ thuật phụ

Một Pod có image/UID/capabilities đúng nhưng `hostPath` Docker socket hoặc mount `/root/.ssh` vẫn có thể tạo lỗ hổng nghiêm trọng. Cần nối **`spec.volumes[].name` → `containers[].volumeMounts[].name` → source type/path → readOnly/mountPropagation → runtime mount target**. Với Docker, so Compose `volumes`/`tmpfs` với Engine `.Mounts`. Đánh giá cả **read confidentiality** và **write integrity**: `readOnly` không ngăn đọc private keys hoặc gọi một UNIX socket API nếu permissions cho phép.

| Volume/mount type | Intent phù hợp với app | Rủi ro cần xem khi verify runtime |
| --- | --- | --- |
| `emptyDir` | Files tạm trong vòng đời Pod, có size limit | Writable area dù rootfs RO; disk/memory exhaustion, cleanup |
| ConfigMap | Config **không bí mật**, read-only | Có chứa nhầm password? Phiên bản config đã cập nhật/mount refresh semantics? |
| Secret/projected | Credential cần thiết và được cấp hẹp | Process có thể đọc/exfiltrate, rotation/TTL/audience, SA/RBAC |
| PVC/CSI | App/stateful data qua storage quản trị | Backend credentials/driver permissions, encryption, access modes, cross-tenant risk |
| Docker named volume | Dữ liệu persistent cho container service | Storage ownership/ACL/driver, volume được mount đúng container? |
| Docker bind mount | Curated file/path trên daemon host được review | Source thực, daemon context, symlinks, RW/RO, secret/host data |
| Kubernetes `hostPath` | Ngoại lệ cho trusted node agents | Socket quản trị, node identity, host data/privileges; application namespace nên deny |
| Docker/runtime socket | Chỉ trusted admin/agent theo policy cực hẹp | Rootful Docker API có host-level authority, `:ro` không hạn API methods |
| `tmpfs` | Work files/secrets tạm theo threat model | Memory pressure, file permissions, data lifetime, writable mount |

### 10.2. PodSpec volume names không nói lên nguồn dữ liệu thật

Một volume có tên `logs` có thể là `emptyDir`, `hostPath: /var/log` hoặc CSI volume, tùy source. Tương tự `mountPath: /app/config` không chứng minh file được lấy từ ConfigMap an toàn; phải xem `volume.name` mapping. Một volume `hostPath` có thể được mount vào `/safe-data` và vẫn có quyền tới `/var/run/docker.sock` hoặc `/etc/kubernetes` trên node; do đó **chỉ grep target `mountPath`** sẽ bỏ sót. Các path `DirectoryOrCreate`/`FileOrCreate` còn có side effect tạo path khi kubelet setup Pod.

### 10.3. Read-only rootfs không có nghĩa không writable anywhere

Pod `readOnlyRootFilesystem:true` vẫn có `emptyDir`/PVC ở `/tmp`, `/cache`, `/app/data` được phép ghi. Một verifier nên tách **root filesystem mount status** khỏi **writable exceptions** và kiểm các writable mounts có đúng allowlist/capacity/ownership. Nếu app cần `/tmp`, cấp `emptyDir` với `sizeLimit` hoặc `tmpfs` phù hợp, không chuyển sang `privileged` hoặc mount `/tmp` của host chỉ để chạy được. Nếu rootfs RO nhưng volume có `/var/run/docker.sock`, phải **DENY theo authority** chứ không PASS nhờ rootfs RO.

### 10.4. Phép kiểm metadata an toàn trên Pod đã có

```bash
# Read-only, trong namespace lab/được ủy quyền; không in secret contents.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         node: .spec.nodeName,
         volumes: [(.spec.volumes // [])[] |
                    {name,
                     types: (keys | map(select(. != "name"))),
                     hostPath: (if .hostPath then {path: .hostPath.path,
                                                type: .hostPath.type} else null end)}],
         appMounts: [.spec.containers[] |
                     {name, mounts: [(.volumeMounts // [])[] |
                                     {name,mountPath,readOnly,mountPropagation}]}],
         initMounts: [.spec.initContainers[]? |
                      {name,mounts: [(.volumeMounts // [])[] |
                                    {name,mountPath,readOnly,mountPropagation}]}]}'
```

Path của `hostPath` có thể tự tiết lộ tên tenant hoặc cấu trúc hạ tầng; giữ output trong artifact store được cấp quyền. **Chú ý `readOnly: null`** khi field không có thường là default false, không phải true. Cũng cần kiểm **ephemeral containers** và các service mesh/init injected volumes theo API version. Với quyền cao ở node, runtime mounts có thể được đối chiếu `/proc/<pid>/mountinfo`, nhưng app không được nhận host `/proc` hoặc CRI socket chỉ để thực hiện audit.

### 10.5. Mount được đồng bộ hay không là một chiều drift khác

ConfigMap/Secret mounted volumes có **semantics cập nhật** khác một file copy vào image hoặc env var; env values được đưa vào process lúc start thường **không tự đổi** khi Secret thay. `subPath` mounts với ConfigMap/Secret có các hạn chế cập nhật riêng. Nếu team đổi Secret/ConfigMap ở API nhưng process cũ vẫn giữ giá trị cũ, đó có thể là **stale effective configuration** cần rollout/reload theo contract. Tuy nhiên **không đọc/in raw Secret values để kiểm chứng**; dùng **version, checksum of nonsecret config, provider rotation audit hoặc application health/behavior** theo cách không lộ credential.

### 10.6. HostPath được PSA Restricted ngăn theo policy, nhưng cần kiểm exception

Kubernetes Pod Security Standards `Baseline` và `Restricted` không cho workload thông thường dùng `spec.volumes[*].hostPath`. `Pod Security Admission` ở `enforce` có thể từ chối Pods vi phạm; `warn`/`audit` **không chặn**. Một namespace dành cho node agents có thể được exempt, nên report phải có **namespace coverage, exception owner, path/mode/node scope và existing Pods**; admission policy không tự xóa Pods đã chạy trước đó. Static CI kiểm GitOps templates kết hợp runtime inventory mới xác nhận **không còn hostPath không được phép**.

### 10.7. Không đánh đồng host filesystem với container ephemeral filesystem

`docker inspect .Mounts[].Source` với bind mount chỉ nguồn trên **daemon host**, có thể là remote Linux node hoặc Docker Desktop VM/file-sharing bridge. `.Mounts[].Type=volume` không tự đảm bảo data được mã hóa/hạn tenant (driver/backing store cần review). `Kubernetes hostPath` phụ thuộc **node thực được schedule**; cùng YAML trên node A/B có thể chứa bytes khác nhau. Cần có **host/CSI backend identity** và tránh giả định đường dẫn giống nhau là evidence contents giống nhau.

## 11. ServiceAccount, secrets và environment: xác minh quyền mà không tiết lộ dữ liệu

### 11.1. `automountServiceAccountToken: false` là một dấu hiệu, không phải toàn bộ identity posture

Một ứng dụng không gọi Kubernetes API nên cân nhắc `automountServiceAccountToken: false` để bỏ token tự mount. Tuy nhiên Pod vẫn có thể nhận **Secret volumes/env, workload identity cloud token, sidecar identity, KMS/SSH credentials** hoặc được phép gọi internal privileged API. Cần inventory **identity sources** và quyền thực, không suy “không có ServiceAccount token” nghĩa không có credential. Pod `serviceAccountName` có thể default thành `default` dù `automountServiceAccountToken` false.

### 11.2. So desired credentials scope với actual mount/reference

| Evidence | Cho biết | Không nên làm |
| --- | --- | --- |
| Deployment/PodSpec `serviceAccountName` | Identity K8s gắn với Pod | Dùng SA name để suy SA quyền thấp mà không xem RBAC |
| `automountServiceAccountToken` | Quy tắc projection token ở spec/SA | Coi `false` là proof mọi credentials đã bị xóa |
| Container `env[].name`, `valueFrom` kind | Có env vars/secret references theo metadata | In `env[].value` hoặc toàn `env` nếu chứa plaintext secret |
| `volumes[].secret` names | Secret mount có tồn tại/được chỉ định không | `kubectl get secret -o yaml` vào CI artifact để kiểm |
| RBAC/IAM audit | Service/user có thể gọi API nào, thời gian nào | Chỉ kiểm `get secrets` mà bỏ quyền tạo Pod/exec |
| Runtime network/credential use | Bất thường trong các calls tới DB/cloud/registry | Log raw Authorization headers/client private keys |

### 11.3. Lệnh xem tên biến môi trường (không xem giá trị)

```bash
# Metadata-only view; không xuất env.value hoặc nội dung Secret.
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         serviceAccountName: .spec.serviceAccountName,
         automountServiceAccountToken: .spec.automountServiceAccountToken,
         containers: [.spec.containers[] |
           {name,
            environmentNames: [.env[]?.name],
            envFromKinds: [(.envFrom // [])[] |
              {configMapRef: (.configMapRef != null),
               secretRef: (.secretRef != null)}]}]}'
```

**Trường `automountServiceAccountToken: null`** nghĩa không ghi trực tiếp ở PodSpec; quyết định thực tế còn phụ thuộc ServiceAccount và mặc định của Kubernetes. Đừng tự chuyển `null` thành `false` để dashboard đẹp. **Environment variable names** cũng có thể là metadata nhạy cảm trong một số tổ chức; không lưu vô hạn hoặc công bố. Với `Docker inspect`, tránh `.Config.Env` vì có thể chứa raw secrets.

### 11.4. Secrets đổi ở API nhưng process có thể chưa dùng credential mới

Rotation có thể gồm **new secret version** và **app reload/restart**, hoặc token động do SDK refresh. Một PodSpec chưa thay nhưng credential cũ bị thu hồi có thể gây 401/403; ngược lại process vẫn dùng long-lived token đã lộ dù Secret manager đã phát version mới. Đánh giá **rotation version/last refresh/provider audit**, API behavior, error rate và old credential revocation mà **không in credential**. Cấu hình “mong muốn” ở Secret manager và “identity process đang dùng” là hai layers cần nối.

### 11.5. Quyền gián tiếp vượt qua kiểm `get secrets`

Kubernetes principal không được `get secrets` nhưng được quyền **create Pod với SA/Secret mount**, patch Deployments hoặc `exec/ephemeralcontainers` có thể có đường đọc/lạm dụng dữ liệu qua workloads. Vì vậy review **RBAC verbs/subresources, admission controls và workload identity permissions** cùng PodSpec. Không dùng `kubectl auth can-i` từ identity vô quyền rồi kết luận principal app cũng không có quyền; impersonation cần authorization và phải thực hiện bởi trusted RBAC auditor.

### 11.6. Container environment có thể bị thay sau start theo cách không phản ánh trong PodSpec

Một app có thể nhận config qua remote feature flag/DB/secret provider, hoặc thay biến môi trường **nội bộ trong process**. Kubernetes PodSpec chỉ ghi intent tạo process, không thể chứng minh giá trị **app thực tế sử dụng ở thời điểm T1** nếu app có dynamic config. Tốt hơn xây **safe configuration endpoint** chỉ xuất policy revision/hash của nonsecret config và health checks (không raw ENV), liên kết với release commit/Pod UID. Không tạo `/debug/env` công khai vì nó thường làm lộ secrets.

### 11.7. Sidecar identity và injected volumes phải được tính vào phạm vi

Service mesh, metrics agent và secret injector có thể thêm sidecar/init volumes, tokens hoặc sockets ở Pod admission. Chúng có thể hợp pháp nhưng mang authority nhạy cảm; policy phải yêu cầu signer/image digest/SA/volume scopes của **mọi container**. Một sidecar chia sẻ `emptyDir` với app có thể đọc dữ liệu app viết; read-only rootfs trên app không bảo vệ dữ liệu trên shared writable volumes. Kiểm mutating webhook version, workload opt-in và secret data minimization.

## 12. Xây luật phát hiện drift có ý nghĩa bảo mật

### 12.1. Policy “desired equal actual” thuần túy tạo cả false positive lẫn false negative

Text diff dễ báo lỗi do field ordering/defaults nhưng bỏ qua thay đổi **quyền thực tế ở runtime** hoặc credential external API. Định nghĩa policy bằng **assertions có lớp nguồn chứng cứ**:

```text
ASSERT: Production Pods must run an approved image digest and platform.
  Intent: signed release record + deployed Pod image ref.
  Observed: Pod imageID + registry OCI manifest mapping + node architecture.

ASSERT: Application processes must not have host control-plane capabilities.
  Intent: no hostPath, docker.sock/CRI socket, privileged modes or remote admin credentials.
  Observed: PodSpec + runtime mounts + IAM/network authority review.

ASSERT: Runtime privilege escalation is disabled.
  Intent: allowPrivilegeEscalation=false, capabilities.drop=ALL, seccomp RuntimeDefault.
  Observed: admitted PodSpec + trusted CRI/kernel evidence when required.

ASSERT: Memory/CPU limits are appropriate and enforced.
  Intent: resource requests/limits, resize policy.
  Observed: status.resources + container cgroups + approved resize state.
```

### 12.2. Mẫu policy contract cho runtime drift (không phải CRD chạy được)

```yaml
# Logic mô phỏng; chưa phải Kyverno/Gatekeeper/OPA/CEL schema.
policy_id: invoice-api-runtime-trust-v1
environment: production
scope:
  namespace: finance
  workload_controller: deployment/invoice-api
  include_containers:
    - app
    - sidecars
    - init
    - ephemeral
desired_source:
  approved_git_commit: REPLACE_WITH_PROTECTED_RELEASE_COMMIT
  rendered_manifest_digest: REPLACE_WITH_VERIFIED_HASH
  image_manifest_or_index_digest: REPLACE_WITH_APPROVED_OCI_DIGEST
runtime_invariants:
  run_as_non_root: true
  privileged: false
  allow_privilege_escalation: false
  read_only_root_filesystem: true
  drop_linux_capabilities: ALL
  seccomp_profile: RuntimeDefault
  forbid_host_pid_ipc_network: true
  forbid_hostpath: true
  forbid_docker_containerd_cri_sockets: true
  restrict_service_account_token: true
  require_expected_mounts: true
  require_resource_limits: true
evidence:
  required_sources:
    - approved_release
    - admitted_pod_spec
    - pod_status
    - runtime_inventory
  freshness: ORG_DEFINED
  match_by:
    - pod_uid
    - container_id
    - node
    - platform
    - observation_time
allowed_transitions:
  rollout_grace_period: ORG_APPROVED_DURATION
  in_place_resize: VERIFY_BY_KUBERNETES_VERSION_AND_STATUS
exceptions:
  require_owner: true
  require_approver: true
  require_expiry: true
  require_exact_scope: true
failure_behavior:
  missing_runtime_status: INCONCLUSIVE
  identity_mismatch: DENY
  unsafe_host_mount: DENY
  scanner_error: FAIL_CLOSED_OR_REVIEW
```

`ORG_DEFINED`/`REPLACE_WITH_*` chưa phải dữ liệu thật; một policy contract minh họa **không tự enforce** Kubernetes. Triển khai cần chuyển sang **typed policy language** có test suites và bảo vệ repo/policy owners. Không cho app developers sửa `require_runtime_inventory`/exception allowlist trong cùng PR mà không có security review.

### 12.3. Phân loại drift theo hậu quả và nguyên nhân

| Trạng thái | Dấu hiệu | Hành động |
| --- | --- | --- |
| `MATCH_VERIFIED` | Identity+status+invariants đúng, evidence đủ | Có thể PASS theo scope/timestamp |
| `APPROVED_DEFAULT_OR_MUTATION` | Default/sidecar mutation nằm trong allowlist | PASS có giải thích, theo dõi policy changes |
| `TRANSIENT_ROLLOUT` | Pod cũ đang kết thúc trong thời gian được phép | Theo dõi deadline, không tự coi compromise |
| `APPROVED_RESIZE_IN_PROGRESS` | CPU/memory đang resize theo supported API | Monitor status/conditions và actual cgroup |
| `UNAUTHORIZED_SECURITY_DRIFT` | Privileged/hostPath/caps/root/SA/image ngoài policy | DENY/escalate và containment theo risk |
| `DEPLOYMENT_NOT_CONVERGED` | Desired generation mới nhưng Pods cũ kéo dài | Điều tra controller/health/rollout, risk review |
| `RUNTIME_ENFORCEMENT_MISMATCH` | API spec đúng nhưng node/kernel không áp constraint | Security incident/bug triage, isolate node theo policy |
| `COVERAGE_GAP` | Thiếu quyền xem node, sidecar hoặc namespace | INCONCLUSIVE, mở rộng audit chính đáng |
| `EVIDENCE_STALE` | Snapshot trước change/Pod restart/root rotation | Thu lại trên exact instance, không reuse PASS cũ |
| `VERIFIER_ERROR` | JSON parser/runtime API lỗi | Fail closed hoặc manual review; **không báo 0 findings** |

### 12.4. Mỗi rule cần `expected`, `observed`, `source`, `time`, `confidence`

Một kết quả `privileged=false` đáng tin phải ghi **container name/ID**, giá trị dự kiến, admitted PodSpec, runtime OCI config (nếu bắt buộc), node/OS, tool/policy version, observation timestamp, applicability và owner. Nếu chỉ biết template có `false`, kết luận là `SPEC_PASS`, không phải `ENFORCEMENT_PASS`. Mỗi exception cần **risk owner, exact workload/namespace/node/digest scope, thời hạn, compensating controls và recheck triggers**.

### 12.5. Con đường kiểm chứng phải độc lập với app bị đánh giá

Nếu ứng dụng tự cung cấp JSON `"myRuntimeSecure":true`, attacker có RCE trong app có thể giả báo cáo. Ưu tiên **Kubernetes API, trusted node/CRI attestation, admission policy logs, registry provenance và independent cloud audit**. Runtime agent cũng có thể bị compromise; bảo vệ image/privileges/identity của agent và xác thực telemetry transport. Không đưa raw Docker/CRI sockets vào app để tự kiểm vì nó **mở đường kiểm soát host** trái với mục tiêu.

## 13. Quy trình kiểm chứng định kỳ và phản ứng với configuration drift

### 13.1. Chu trình đo: thu, chuẩn hóa, so, phân loại, xử lý và xác minh lại

```mermaid
flowchart TD
    A[Approved release and security baselines] --> B[Collect desired/rendered templates]
    B --> C[Collect live controller and admitted Pod specs]
    C --> D[Collect status, imageIDs, container IDs, node metadata]
    D --> E[Optional trusted CRI/kernel/CNI evidence]
    E --> F[Normalize fields, versions, selectors and identity]
    F --> G{Evidence fresh, complete, same instance?}
    G -->|No| HOLD[INCONCLUSIVE: retry or review]
    G -->|Yes| H{Security invariants satisfied?}
    H -->|Yes| PASS[PASS in recorded scope]
    H -->|Allowed transition| GRACE[Monitor rollout/resize deadline]
    H -->|No| DENY[Drift alert, block or contain]
    DENY --> J[Root cause and approved remediation]
    J --> C
```

**Không xây một bộ so sánh tự động chỉ trả `true/false`.** Hệ thống phải biết **nguồn thiếu**, **thời gian observation**, **loại Pod**, **policy revision**, **ngoại lệ** và **mức rủi ro**. Với dịch vụ có internet exposure và quyền cao, trạng thái `INCONCLUSIVE` có thể cần **hold release/fail closed**; với một report inventory read-only, có thể queue retry/alert nhưng không được báo “fully compliant”.

### 13.2. Định nghĩa baseline và phạm vi collection trước khi chạy

Danh sách tối thiểu: namespaces, Deployments/StatefulSets/DaemonSets/Jobs/CronJobs, standalone Pods, all containers (main/init/ephemeral), registries/platforms, Docker Engine contexts, nodes, CNI/CSI, admission/webhook policies và known exceptions. Tránh dùng label selector duy nhất làm population nếu không có cơ chế đảm bảo label coverage. Một Pod không thuộc Deployment vẫn có thể chạy dưới identity có quyền trong namespace; phải có inventory theo **namespace + ownerRefs + selector/SA**.

### 13.3. Triggers hiệu quả hơn chỉ quét mỗi ngày

| Trigger | Cần re-evaluate | Tại sao |
| --- | --- | --- |
| GitOps merge/promotion | Rendered manifests vs approved commit, policy gates | Trước khi config tới cluster |
| Deployment/ReplicaSet/Pod events | Generation/UID/revision/PodSpec/PodStatus | Pod mới/recreated có thể đổi image/sidecar/security context |
| Mutating/admission webhook version | Defaulted/injected fields và fail behavior | Effective PodSpec thay dù Git không đổi |
| Docker compose up/recreate/update | `.HostConfig`, `.Config`, `.Mounts`, `.State` | Container instance khác desired, resource limits thay |
| Kubernetes resize request | CPU/memory desired vs status vs cgroups | Tránh đánh drift sai khi resize pending |
| Node/CRI/kernel/CNI/LSM upgrade | Runtime enforcement/security assumptions | RuntimeDefault seccomp, egress and cgroups semantics có thể thay |
| Secret/IAM/SA/RBAC rotation | Identity/privileges và app refresh | Credential exposure có thể tăng hoặc ứng dụng còn dùng token cũ |
| OCI tag/registry signature/KEV update | Image trusted/affected status | Digest/tag/trust/vulnerability intelligence mới |
| Security incident/IR containment | Host mounts, privilege, policy, imageID, evidence | Cần verify controls đã được triển khai ở all affected workloads |

### 13.4. Phân quyền thu thập sao cho công cụ audit không trở thành lỗ hổng mới

Đọc Kubernetes Pods/Deployments trong namespace có thể cấp bằng `get/list/watch` hẹp, nhưng **đọc full PodSpecs có thể lộ env literals, secret names, host paths**. Docker CLI với rootful daemon socket có quyền rất cao, **không cấp vào untrusted parser Pod**. CRI/host `/proc` cần trusted node agent riêng, network egress hạn, signed image và audit. Đẩy **kết quả rút gọn** vào dashboard có redaction/retention thay vì lưu toàn `docker inspect` hoặc `kubectl get pods -o yaml` vào public CI logs.

### 13.5. Kiểm nguồn log thay vì tin “last scanned PASS” vô thời hạn

Một kết quả PASS phải có TTL/freshness theo loại control. Với image digest/static signature, content-addressed subject không đổi nhưng **trust-root/revocation và CVE intelligence** có thể đổi. Với runtime permissions/mounts, Pod recreation/ephemeral debug container hoặc node rollout có thể làm PASS cũ hết hiệu lực **ngay lập tức**. Có thể cache evidence theo **Pod UID + containerID + node + policy revision + observation timestamp**, không chỉ theo Deployment name/tag.

### 13.6. Xử lý drift: quyết định theo severity và trạng thái runtime

- **Critical/privilege escalation:** Pod được cấp `privileged`, host Docker/CRI socket, hostPath kubelet secrets, unknown publisher image → chặn rollout/mới, triage/contain theo IR policy.
- **Security configuration mismatch:** missing seccomp/no-new-privileges, caps không drop, writable rootfs ngoài policy → sửa templates/admission, rollout controlled và runtime re-check; không chỉnh Pod trực tiếp làm state không được quản lý.
- **Operational drift:** resource limits khác desired vì VPA/resize hoặc hotfix approved → ghi source/change approval, expected transition window và monitor, không giả incident.
- **Unknown:** node/CRI không quan sát được hoặc tool parser lỗi → tách thành coverage issue, không tự mặc định safe.
- **Policy-approved exception:** privileged node agent được duyệt → chứng minh workload/namespace/image digest/node/path scope, owner và expiration; recheck theo triggers.

### 13.7. Không để reconciler tạo vòng lặp phá availability

GitOps liên tục áp lại Deployment khi một operator/Autoscaler hợp lệ cập nhật một field có thể dẫn tới **reconciliation loop**. Với in-place resources resize, cố ép Pod resources về Git text mà không hiểu VPA/resize workflow có thể gây thrashing hoặc restart. Định nghĩa **field ownership** bằng server-side apply/managedFields nếu phù hợp, policy cho dynamic fields và approvals cho hotfix. Nếu drift thực sự là vi phạm, ưu tiên **sửa nguồn intent + rotate/recreate đúng controller**, không chỉ patch hiện trạng.

## 14. Lab A — so Docker security baseline với container đang chạy (chỉ dữ liệu vô hại)

### 14.1. Mục tiêu và yêu cầu an toàn

Lab này tạo **hai containers Alpine nhỏ, không privileged, không hostPath, không secrets và không network**, để kiểm sự khác nhau giữa **đã khai read-only rootfs** và **runtime rootfs còn writable**. Mục tiêu là kiểm **Docker Engine metadata** và phát hiện thiếu một flag, không thực hiện exploit hoặc container escape. Chỉ làm trên **Docker daemon lab thuộc quyền của người học**, không chạy trên production runner/host hoặc remote Docker context không được xác nhận.

Các cặp key hiệu quả:

| Fixture | Desired security invariant | Cấu hình dùng để kiểm |
| --- | --- | --- |
| `runtime-ok` | Non-root, read-only rootfs, `cap_drop=ALL`, no-new-privileges | Có đầy đủ flags trong test |
| `runtime-drift` | Cũng phải có read-only rootfs | **Cố tình thiếu `--read-only`** chỉ trong lab, không có host mounts/secrets |

### 14.2. Preflight và khởi tạo hai containers test

```bash
# CHỈ trên máy lab, Docker context đã được xác minh độc lập.
docker context show
docker version --format '{{.Client.Version}}'

# Pull benign test image do team được phép sử dụng.
# Để tái lập đầy đủ, thay tag bằng digest OCI đã được team xác minh.
docker pull alpine:3.21

# Baseline; không có Docker socket, không host mount, không privileged.
docker run --rm -d --name runtime-ok \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  alpine:3.21 sleep 600

# Fixture âm chỉ khác một thuộc tính: KHÔNG có --read-only.
# Container vẫn non-root, network none, không mount host/daemon.
docker run --rm -d --name runtime-drift \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  alpine:3.21 sleep 600
```

Nếu `runtime-ok`/`runtime-drift` đã tồn tại, chọn **tên lab riêng** thay vì đụng container của người khác. `--rm` chỉ xóa test container khi dừng, không xóa images/volumes ngoài scope. Cả hai lệnh vẫn cần Docker permissions trên host; user không có quyền Docker **không được thêm vào nhóm `docker` chỉ để vượt security policy**. `sleep 600` chỉ là process vô hại và không dùng network; nếu test mất nhiều thời gian không cần chạy lại liên tục.

### 14.3. Kiểm Engine metadata và rootfs flags

```bash
for name in runtime-ok runtime-drift; do
  docker container inspect "$name" --format \
    'Container={{.Name}} ID={{.Id}} Running={{.State.Running}} User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} NetworkMode={{.HostConfig.NetworkMode}}'
done
```

**Expected:** `runtime-ok ReadonlyRootfs=true`, `runtime-drift ReadonlyRootfs=false`; các fields khác cơ bản đúng như test baseline. Kiểm `.Mounts` trong cả hai nếu muốn chứng minh không có bind host paths. Một kiểm tra Docker Engine config **không phải bằng chứng trực tiếp** syscall/kernel enforcement hoặc image provenance; lab chỉ xác minh đối chiếu một control cụ thể.

### 14.4. Negative test về hành vi file, nhưng không chạm host

Hai containers **không mount bất kỳ host path nào**. Trong sandbox thử nghiệm, có thể thực hiện một file-write innocuous bên trong container đã được team duyệt:

```bash
# Mục đích kiểm RootFS write semantics, KHÔNG phải kiểm Docker socket.
# Alpine /tmp bình thường là thư mục user có thể ghi; cả hai fixtures
# KHÔNG khai tmpfs/volume mount tại /tmp.
docker exec runtime-ok sh -c \
  'if printf demo >/tmp/safe-runtime-fixture 2>/dev/null; then echo UNEXPECTED_WRITE; exit 1; else echo WRITE_DENIED; fi'

# Fixture runtime-drift có rootfs RW nên có thể ghi file benign ở /tmp.
docker exec runtime-drift sh -c \
  'printf demo >/tmp/safe-runtime-fixture && echo WRITE_ALLOWED_ON_RW_ROOTFS'
```

Đây là điểm học thuật quan trọng: **`readOnlyRootFilesystem=false` không đồng nghĩa mọi đường đều writable với UID 10001**, vì DAC/ACL vẫn có thể từ chối. Trong hai fixtures Alpine này, `/tmp` thông thường có mode cho UID non-root ghi, và không có tmpfs/volume bổ sung, nên kết quả quan sát mong đợi là **`runtime-ok` từ chối ghi, `runtime-drift` cho ghi**. Nếu kết quả khác, kiểm image version, mount list, permissions và container instance trước khi kết luận. Để xác nhận rootfs configuration, dùng **HostConfig/OCI mount flags** cùng test hữu ích, không dựa một write-denied test ở `/` có thể thất bại chỉ vì UID. Không đổi test container sang root hoặc privileged để ép thành công.

### 14.5. Cleanup đúng hai containers lab

```bash
# Chỉ dừng hai fixtures do chính người học vừa tạo trong lab.
docker stop runtime-ok runtime-drift
```

Với `--rm`, Docker xóa các test containers sau khi stop. Không chạy wildcard `docker rm -f $(docker ps -aq)` hay xóa mọi volumes/images để dọn lab; thao tác đó có thể phá dữ liệu/containers khác trên daemon. Nếu context hóa ra là production, **dừng và báo platform owner**, không tiếp tục thay đổi host state.

### 14.6. Bảng kết quả Lab A

| Kiểm tra | `runtime-ok` kỳ vọng | `runtime-drift` kỳ vọng |
| --- | --- | --- |
| NetworkMode | `none` | `none` |
| User | `10001:10001` | `10001:10001` |
| Privileged | `false` | `false` |
| ReadonlyRootfs | `true` | **`false`: DRIFT** |
| CapDrop | `[ALL]` | `[ALL]` |
| No-new-privileges | Có trong `SecurityOpt` | Có trong `SecurityOpt` |
| Host mounts | Không có | Không có |
| Container ID | ID khác nhau | ID khác nhau |
| Image provenance | Chưa verify nếu chỉ dùng `alpine:3.21` tag | Chưa verify nếu chỉ dùng tag |

Không chuyển một row dự kiến thành **observed PASS** khi chưa chạy lệnh. Nếu user không có Docker access hoặc image registry unavailable, ghi `NOT_RUN`/`INCONCLUSIVE` và có thể làm **fixture review trên giấy**; worker tạo bài học không chạy Docker thật.

## 15. Lab B — Kubernetes: đối chiếu Deployment, ReplicaSet, PodSpec và PodStatus

### 15.1. Điều kiện lab và quy tắc không tạo rủi ro

Lab này chỉ sử dụng **các lệnh đọc Kubernetes API** trên namespace `security-lab` thuộc quyền được cấp, có Deployment mẫu `invoice-api` hoặc workload tương đương được team provision. Nếu thiếu Deployment/Pod hoặc không có RBAC, **không tự tạo ứng dụng production** để “lấp chỗ trống”; làm dry-run/static exercise và ghi `NOT_RUN`. Không dùng `kubectl exec -- env`, `kubectl get secrets -o yaml`, hostPath/privileged Pod, hoặc `kubectl debug` vào ứng dụng có dữ liệu thật.

Học viên phải chọn **approved Git revision** và image digest mong đợi từ release records của lab; giá trị đó **không được suy từ tên tag**. Nếu chỉ có manifest trong Git nhưng chưa biết CI release thực tế, ghi `APPROVED_COMMIT_NOT_VERIFIED`.

### 15.2. Bước 1 — khóa danh tính và phạm vi cluster

```bash
# READ-ONLY preflight; không sửa cluster.
kubectl config current-context
kubectl version --client
kubectl -n security-lab get deployment invoice-api
kubectl -n security-lab get rs -l app=invoice-api
kubectl -n security-lab get pods -l app=invoice-api -o wide
```

Context name không đủ chứng minh không phải production; phải xác nhận **cluster UID/endpoint và namespace owner** qua quy trình của team. `get rs -l app=invoice-api` có thể bỏ ReplicaSets có labels khác; khi chấm audit coverage, nối UID/ownerReferences và controller selector. Không dùng `-A` nếu quyền không được cấp.

### 15.3. Bước 2 — Deployment template đã hội tụ chưa?

```bash
kubectl -n security-lab get deployment invoice-api -o json \
  | jq '{controller: .metadata.name,
         controllerUID: .metadata.uid,
         generation: .metadata.generation,
         observedGeneration: .status.observedGeneration,
         desiredReplicas: .spec.replicas,
         updatedReplicas: .status.updatedReplicas,
         availableReplicas: .status.availableReplicas,
         expectedImages: [.spec.template.spec.containers[] |
           {name,image}],
         podSecurityContext: .spec.template.spec.securityContext}'
```

Nếu observedGeneration chưa bắt kịp generation, không kết luận controller đã xử lý manifest mới. Nếu updatedReplicas còn thiếu, phân loại **rollout in progress** hoặc **stalled**, và xem events/status theo thời điểm; security policy vẫn có thể buộc chặn Pod cũ với privilege nguy hiểm. Không dùng `kubectl rollout restart` trong lab read-only để ép hội tụ.

### 15.4. Bước 3 — ánh xạ từng Pod tới owner và container instances

```bash
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] |
    {podName: .metadata.name,
     podUID: .metadata.uid,
     resourceVersion: .metadata.resourceVersion,
     node: .spec.nodeName,
     ownerRefs: [.metadata.ownerReferences[]? | {name,uid,kind}],
     creationTime: .metadata.creationTimestamp,
     desiredContainers: [.spec.containers[] |
       {name,image,securityContext,resources}],
     runtimeContainers: [.status.containerStatuses[]? |
       {name,containerID,imageID,ready,restartCount,state,
        resources,allocatedResources}]}]'
```

Trong report thật, có thể **giảm output thêm** chỉ tới các fields thuộc policy và không xuất toàn bộ labels/annotations. Một Pod khác label hoặc đã bị xóa giữa các calls phải được xử lý bằng **retry/coverage inventory**. `status.containerStatuses.resources` có thể vắng trên cluster versions/CRI không hỗ trợ; đừng gọi “unlimited memory” chỉ vì field vắng.

### 15.5. Bước 4 — kiểm tất cả containers và các điều kiện security

```bash
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         uid: .metadata.uid,
         node: .spec.nodeName,
         serviceAccount: .spec.serviceAccountName,
         automountToken: .spec.automountServiceAccountToken,
         hostPID: .spec.hostPID,
         hostIPC: .spec.hostIPC,
         hostNetwork: .spec.hostNetwork,
         podSecurityContext: .spec.securityContext,
         volumes: [(.spec.volumes // [])[] |
                   {name,hostPath: (.hostPath // null)}],
         app: [.spec.containers[] |
               {name,image,securityContext,resources,volumeMounts}],
         init: [.spec.initContainers[]? |
                {name,image,securityContext,volumeMounts}],
         ephemeral: [.spec.ephemeralContainers[]? |
                     {name,image,securityContext,volumeMounts}]}'
```

**Phân tích:** Nếu spec có `seccompProfile: RuntimeDefault` nhưng node LSM/seccomp support chưa được quan sát, ghi `SPEC_PASS`, `ENFORCEMENT_NOT_VERIFIED`. Nếu có injected sidecar không nằm template Git, xét mutating webhook/approval trước khi ghi drift; nếu sidecar `privileged` hoặc mount hostPath trái policy thì **DENY** dù được inject. Nếu Pod có no token mount mà vẫn có `secret` volume, review **identity khác** mà app nhận; không coi `automountToken=false` là xóa mọi secrets.

### 15.6. Bước 5 — đối chiếu imageID và node architecture

```bash
# Metadata của node, nếu được phép đọc.
kubectl get nodes -o json \
  | jq '[.items[] | {name: .metadata.name,
                     os: .status.nodeInfo.operatingSystem,
                     architecture: .status.nodeInfo.architecture,
                     kernel: .status.nodeInfo.kernelVersion,
                     containerRuntime: .status.nodeInfo.containerRuntimeVersion}]'

# Metadata runtime Pod, không dùng OCI tag làm bằng chứng bất biến.
kubectl -n security-lab get pods -l app=invoice-api -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     statuses: [.status.containerStatuses[]? |
                       {name,image,imageID,containerID,restartCount}]}]'
```

Registry release record phải có **OCI index/leaf digests** cho đúng platforms. Nếu Pod imageID format phụ thuộc runtime, normalize với registry/CRI metadata hoặc trusted image resolver; không so thiếu ngữ cảnh `sha256:` và đánh `UNTRUSTED` nhầm. Nếu không được phép `get nodes`, giữ `PLATFORM_NOT_VERIFIED`, không tự giả định amd64.

### 15.7. Bước 6 — so rendered manifest với live template bằng dry-run/diff có hiểu biết

Trong lab có manifest đã được team cung cấp và **chỉ chứa dữ liệu công khai**, có thể dùng:

```bash
# Chỉ kiểm khác biệt; không apply hoặc patch workload.
# kubectl diff có thể trả exit code 1 khi có khác biệt — không phải lỗi parser.
kubectl diff -n security-lab -f ./invoice-api-reviewed.yaml
```

`kubectl diff` so **desired input với server-side view** theo cách của client/apiserver, **không so trực tiếp kernel runtime**. Nó có thể chịu defaulting/mutation/managedFields; cần version-aware normalization. Nếu return code 1 là có diff theo command semantics, phải phân loại nó (image, replicas, injected fields, securityContext). **Không tự động `kubectl apply`** chỉ vì diff để tránh phá sửa đổi có chủ đích của autoscaler/admission/incident hotfix.

### 15.8. Bước 7 — diễn giải ba tình huống mẫu

| Case | Dữ liệu giả định | Kết luận đúng |
| --- | --- | --- |
| `K-A` | Git wants `runAsUser=10001`, PodSpec 10001, runtime UID chưa quan sát | `SPEC_PASS`, **không** `KERNEL_ENFORCED_PASS` |
| `K-B` | Deployment template D2, Pod P1 thuộc ReplicaSet D1, rollout còn 3 phút | `TRANSIENT_ROLLOUT`, check deadline/exposure; không suy intrusion |
| `K-C` | Git cấm hostPath nhưng admitted PodSpec có Docker socket | **`UNAUTHORIZED_SECURITY_DRIFT`/DENY** nếu không exception, cần IR nếu exposed |
| `K-D` | PodSpec image tag `:prod` giống Git nhưng imageID khác approved D | `IMAGE_DRIFT` hoặc mapping issue, phải phân loại digest/platform |
| `K-E` | Spec CPU limit 500m, `containerStatuses.resources` 250m, resize Pending | `RESIZE_IN_PROGRESS`, monitor/grace period; nếu quá deadline escalations |
| `K-F` | App PodSpec pass, injected sidecar không có provenance/signature | `INCOMPLETE_CONTAINER_COVERAGE` cho Pod release gate |
| `K-G` | CNI NetworkPolicy API objects đầy đủ, chưa có negative egress test | `POLICY_SPEC_PASS`, enforcement network chưa xác minh |
| `K-H` | Pod còn Running nhưng containerID vừa đổi sau restart | Re-collect identity/status/CRI, không dùng old evidence |

### 15.9. Mẫu hồ sơ kiểm chứng Lab B

```yaml
# Worksheet học tập, không phải Kubernetes resource.
exercise_id: LAB-B-K8S-RUNTIME-DRIFT
cluster_context_approved: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
approved_git_commit: NOT_VERIFIED
controller_generation: NOT_COLLECTED
controller_observed_generation: NOT_COLLECTED
replicas_old_revision: NOT_COLLECTED
replicas_new_revision: NOT_COLLECTED
pod_uids: []
node_architectures: []
container_ids: []
image_ids: []
security_context_spec_check: NOT_RUN
hostpath_inventory: NOT_RUN
init_sidecar_ephemeral_coverage: NOT_RUN
cri_kernel_enforcement: NOT_VERIFIED
resource_resize_state: NOT_REVIEWED
diff_review: NOT_RUN
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Không tự điền `PASS` khi chưa thực hiện các lệnh hoặc không có đủ quyền đọc scope. Nếu team không có cluster lab, học viên có thể làm bài phân tích **manifest và tình huống mô phỏng** mà không tạo/điều khiển Pod nào.

## 16. Lab C — kiểm admission và chính sách an toàn bằng fixtures không gây tác động host

### 16.1. Mục tiêu: test kiểm soát trước khi tạo Pod, không test container escape

Một security policy ngăn `hostPath`/privileged và yêu cầu non-root/`RuntimeDefault` nên được kiểm **positive và negative**. Không cần tạo privileged container hoặc truy Docker socket trên node. Dùng **Kubernetes Pod Security Admission (PSA) `restricted`** hoặc ValidatingAdmissionPolicy/OPA/Kyverno được team thiết lập với mode **enforce** trong namespace lab. `warn`/`audit` chỉ ghi cảnh báo/audit, không chứng minh từ chối admission.

### 16.2. Preflight policy coverage

```bash
# READ-ONLY: xác nhận context và labels namespace lab.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# Nếu có quyền đọc policy objects, xem Binding/selector/mode.
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Nếu namespace `security-lab` thiếu enforce mode hoặc Binding không match, **không tiếp tục apply Pod unsafe**; ghi `POLICY_NOT_ENFORCED` và xin platform owner provision đúng lab. `kubectl apply --dry-run=server` đi qua admission theo hỗ trợ của webhook/sideEffects nhưng **không phải runtime test** và không tự chứng minh mọi admission plugin đã thực hiện đầy đủ nếu version/config hạn chế.

### 16.3. Negative fixture — hostPath nguồn giả, không tạo host path

```yaml
# KHÔNG APPLY THẬT. Chỉ dùng static policy test hoặc server-side dry-run.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: alpine:3.21
      command: ["sleep", "10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - name: prohibited-host-mount
          mountPath: /sandbox
          readOnly: true
  volumes:
    - name: prohibited-host-mount
      hostPath:
        path: /tmp/hostpath-fixture-do-not-create
        type: Directory
```

**Tại sao dùng `type: Directory` thay `DirectoryOrCreate`?** Vì fixture âm **không được tạo path mới trên host** nếu do lỗi thao tác bị apply thật. Dù vậy tuyệt đối chỉ dùng **dry-run**, không tạo Pod hostPath. PSA Restricted/Baseline đúng scope phải từ chối hostPath ngay cả khi `readOnly:true` và path không chứa secret; điều đó xác nhận **deny hostPath theo source type**, không phải chỉ regex Docker socket.

### 16.4. Positive fixture — `emptyDir`, non-root và không host path

```yaml
# Chỉ là positive fixture, không có host path; image tag là demo.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: alpine:3.21
      command: ["sleep", "10"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - {name: workspace, mountPath: /workspace}
  volumes:
    - name: workspace
      emptyDir: {sizeLimit: 16Mi}
```

### 16.5. Chạy server dry-run nếu team cho phép

```bash
# Sau khi lưu fixtures vào files TRONG LAB riêng, chỉ server-side dry-run.
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
kubectl apply --dry-run=server -f ./allow-emptydir-fixture.yaml
```

Kỳ vọng negative fixture bị **DENY với lý do `hostPath`**, positive fixture không bị **hostPath gate** chặn (có thể bị policy image signer/registry/quota khác chặn). Không dùng error text duy nhất “request failed” mà không phân loại; thiếu RBAC hoặc kube-apiserver unreachable không phải bằng chứng no-hostPath gate enforce. Nếu negative fixture **trả success**, dừng; xem namespace labels, VAP Binding, admission mode/sideEffects hoặc exceptions, **không bỏ `--dry-run=server` để thử chạy thật**.

### 16.6. Những kiểm tra thiếu dù dry-run PASS/DENY

- Admission không chứng minh **actual node kernel seccomp/cgroups/LSM** vì Pod chưa chạy.
- Một policy trên `pods` có thể cho Deployment template YAML **được lưu**, nhưng controller không tạo được Pods sau đó; CI phải kiểm rendered controller templates.
- Existing Pods tạo trước policy update **không tự bị xóa**; cần inventory và điều phối remediation.
- `runAsNonRoot`/`seccompProfile` trong fixtures không chứng minh image signer/vulnerability status.
- Admission có thể có **namespace/user/group exemptions** hoặc mutating webhook injection tạo sidecar khác, cần test scope.
- Resource resize khi Pod đang chạy là vấn đề riêng; dry-run Pod create không chứng minh cgroup limits được cập nhật.

### 16.7. Bảng expected outcomes

| Test | Expected | Diễn giải nếu khác |
| --- | --- | --- |
| `ADM-01` Pod hostPath fixture | DENY | Có thể thiếu PSA enforce/VAP Binding hoặc waiver broad |
| `ADM-02` Pod `emptyDir`/non-root fixture | Pass hostPath/PSS check | Nếu DENY, đọc chính xác image/quota/other policy reason |
| `ADM-03` Pod dùng đúng `readOnlyRootFilesystem` nhưng hostPath | Vẫn DENY | Nếu PASS, policy đã nhầm rootfs flag với host mount risk |
| `ADM-04` Namespace chỉ `warn` | Có thể warning, không DENY | Không đủ evidence enforcement |
| `ADM-05` VAP Binding missing/mismatched | Policy không apply từ Binding đó | Coverage gap, không gọi PASS |
| `ADM-06` Pod đã chạy trước policy update | Không tự được re-admit | Audit runtime separately |

### 16.8. Kiểm chứng còn thiếu cần báo thẳng

Sau các lab, vẫn cần **trusted runtime checks** nếu chính sách yêu cầu assurance cao: UID/process, seccomp/LSM, exact mounts, memory/cgroup limits, imageID/platform và CNI enforcement. Những kết quả chưa chạy phải là `NOT_RUN`/`NOT_VERIFIED`, không biến thành `PASS` chỉ vì manifest đẹp.

## 17. CI/GitOps và admission: ngăn drift, phát hiện drift, kiểm chứng đã khắc phục

### 17.1. Vì sao chỉ có một lần kiểm `kubectl diff` chưa đủ?

Một workflow **shift-left** cần kiểm Helm/Kustomize/Docker Compose effective manifests trước release; một admission policy cần chặn config nguy hiểm ngay ở API; GitOps reconciler giữ desired state theo thời gian; runtime inventory xác minh Pods/containers thực sự đã cập nhật. Nếu chỉ CI pass trước deploy, một admin có thể patch cluster sau đó. Nếu chỉ admission pass, chính sách đã thay có thể không áp lại existing Pods. Nếu chỉ runtime monitoring, Pod có thể đã chạy với privilege rộng trước khi alert gửi. Các tầng hỗ trợ lẫn nhau.

```mermaid
flowchart TD
    PR[Approved Git PR and policy revision] --> R[Render effective Compose/Helm/Kustomize]
    R --> S[Static security policy and schema validation]
    S --> T[Signing + SBOM + scan + provenance gates]
    T --> DEP[GitOps promotion by approved image digest]
    DEP --> ADMISSION[API server default/mutation + PSA/VAP/other admission]
    ADMISSION --> CTRL[Workload controllers schedule Pods]
    CTRL --> AGENT[Read-only runtime inventory: UID/imageID/mounts/resources]
    AGENT --> D{Matched invariants with fresh evidence?}
    D -->|Yes| PASS[Compliance record by Pod UID/container ID]
    D -->|No| REM[Drift alert, triage, approved reconcile]
    REM --> PR
```

### 17.2. Điều kiện tối thiểu của một CI security gate

| Gate | Cái phải được xác minh | Nếu thiếu thì sao? |
| --- | --- | --- |
| Render | Đúng files/profiles/values/overlays/env của release | `COVERAGE_GAP`, không so sai bản |
| Schema/semantic policy | Fields/capabilities/host mounts/service accounts/registries/limits | Block dangerous config hoặc yêu cầu review |
| OCI trust | Image exact digest, signer identity, SBOM/scan/provenance cùng subject | Không gọi image trusted nếu chỉ tag hoặc scan source |
| Admission | Effective PodSpec có được default/mutate hợp lệ và policy enforce? | Fail closed theo risk tier; không chỉ `warn` |
| Controller convergence | Generation/replicas/old Pods sau rollout | Hold hoặc alert nếu chưa cập nhật trong SLA |
| Runtime inventory | Pod UID/containerID/imageID/node/security constraints | `INCONCLUSIVE` nếu chưa start/không đọc được |
| High-assurance checks | Seccomp/LSM/cgroups/UID/mount behavior từ trusted source | `ENFORCEMENT_NOT_VERIFIED` thay vì pass giả |
| Ongoing drift | Policy/secret/admission/node/OCI changes sau deploy | Re-evaluate; không reuse PASS vĩnh viễn |

### 17.3. CI render phải ghi rõ input và kết quả để tránh so sai

Một dự án Helm có thể có `values-prod.yaml` khác `values-stage.yaml`; Docker Compose có `compose.override.yaml`; Kustomize có overlays theo cluster. Pipeline nên lưu **manifest render digest, render command/tool version, approved values set, image digest/architecture và commit**. Không hash nguyên raw YAML rồi coi mọi đổi whitespace là drift: hash để **định danh render output**, còn security comparison cần **schema-aware normalization**.

```bash
# Chỉ là ví dụ chuẩn bị đầu ra trong CI LAB; không deploy.
# Các tools phải được provision bởi runner đáng tin cậy.
helm template invoice-api ./chart -f ./values-lab.yaml \
  | kubectl apply --dry-run=client -f - -o name

# Lệnh trên chỉ kiểm một số khả năng client parse/render; 
# nó KHÔNG kiểm admission server, running Pods hoặc kernel enforcement.
```

**Lưu ý về phạm vi:** `kubectl apply --dry-run=client -f - -o name` không tạo tài nguyên. Với phiên bản client khác, kiểm `kubectl apply --help` và xử lý các lỗi render/schema đúng cách, không đổi thành `kubectl apply` thật chỉ để ép thành công. Trong pipeline production, ưu tiên **schema-aware validation tools** đối với multi-document manifests và kiểm actual admission ở environment được cấp quyền.

### 17.4. Một ValidatingAdmissionPolicy minh họa để cấm hostPath trong app Pods

```yaml
# MẪU minh họa, KHÔNG APPLY vào cluster ngoài lab/approval.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: runtime-no-hostpath.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'hostPath is not allowed for application Pods'
```

```yaml
# Binding chỉ cho namespace lab được platform quản lý label.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: runtime-no-hostpath-lab.example.com
spec:
  policyName: runtime-no-hostpath.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/no-hostpath: "enforced"
```

Đây là **chính sách bổ sung có scope**. `ValidatingAdmissionPolicy` không enforce nếu không có Binding/match; policy chỉ match **Pods**, nên một Deployment template xấu có thể được lưu nhưng controller gặp lỗi tạo Pods. **PSA Baseline/Restricted đã cấm hostPath** cho namespace app khi `enforce`; VAP bổ sung flexibility và scope riêng, không nên vô tình để policies mâu thuẫn/exemption rộng. Bảo vệ quyền thay namespace labels, policy/Binding và admission webhooks; nếu app developers tự gỡ label, không có guarantee.

### 17.5. Docker Compose/GitOps không có “admission” giống Kubernetes mặc định

Docker standalone không có Kubernetes API server PSA; tổ chức có thể dùng **approved Compose templates, Docker authorization plugins, policy proxies, CI checks, rootless/daemon permissions và trusted deployment service**. Nhưng Docker daemon admin có thể thay đổi container runtime settings ngoài Compose. Vì thế quan sát từ Docker Engine/host inventory sau deploy rất quan trọng. Đừng gắn Docker socket vào app để nó tự kiểm containers vì socket có **control-plane authority** quá rộng.

### 17.6. Admission policy luôn phải có positive/negative tests

- **Positive:** Pod non-root/seccomp/hardening, `emptyDir`/ConfigMap/PVC phù hợp; đúng signer/image digest theo policy.
- **Negative:** `privileged:true`, `hostPath`, hostPID/hostNetwork khi cấm, capability add trái allowlist, unsigned/wrong signer image.
- **Mutation:** injected sidecar phải chịu same security policy, không có wildcard exemptions.
- **Failure:** webhook/root/registry unavailable phải có fail behavior theo security tier, không tự `allow` mọi Pod.
- **Coverage:** existing Pods, init/ephemeral containers, Jobs/DaemonSets, multiple namespaces, node pools, latest Kubernetes versions.
- **Regression:** policy changes/node/CRI upgrades phải được unit/integration test, không dựa một mẫu `kubectl diff`.

### 17.7. Giới hạn của GitOps reconcilers

GitOps đảm bảo tài nguyên được đồng bộ **trong phạm vi quyền và cấu hình của controller**; không phải forensic proof rằng một process không có Linux capabilities hoặc không dùng Docker API remote. Drift có thể xảy ra **ở data plane** (kernel cgroup, CNI enforcement, writable mount), hoặc **ngoài namespace theo dõi** (node agent, dynamic credentials). Cần runtime telemetry độc lập và alert khi GitOps controller mất quyền/không reconcile, thay vì coi dashboard `Synced` là `Security Verified`.

### 17.8. Baseline changes và ngoại lệ phải có người phê duyệt

Một emergency hotfix tăng memory limit hay tạm đổi image digest có thể hợp lệ nếu security/SRE approve, nhưng phải **cập nhật source of intent, ghi deadline và evidence**. Không tạo `ignore all drift` cho toàn namespace. Ngoại lệ cần `subject`, `field`, `reason`, `owner`, `approver`, `valid_from`, `expires_at`, `compensating_controls`, `verification evidence`. Khi hết hạn hoặc imageID/Pod UID/policy revision thay, exception phải được review lại.

### 17.9. Mẫu decision record machine-readable

```yaml
# Audit result minh họa; không phải artefact đã được công cụ tạo.
evaluation_id: RUNTIME-DRIFT-LAB-001
policy_revision: runtime-trust-v1
approval_git_commit: NOT_VERIFIED
render_digest: NOT_VERIFIED
cluster: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
pod_uid: NOT_VERIFIED
container_name: api
container_id: NOT_VERIFIED
image_manifest_digest: NOT_VERIFIED
platform: NOT_VERIFIED
node: NOT_VERIFIED
observation_timestamp: NOT_COLLECTED
sources:
  approved_release: NOT_COLLECTED
  admitted_pod_spec: NOT_COLLECTED
  pod_status: NOT_COLLECTED
  trusted_node_enforcement: NOT_COLLECTED
checks:
  image_identity: INCONCLUSIVE
  non_root: SPEC_NOT_VERIFIED
  privileged: SPEC_NOT_VERIFIED
  capabilities: SPEC_NOT_VERIFIED
  no_new_privileges: SPEC_NOT_VERIFIED
  seccomp_lsm: ENFORCEMENT_NOT_VERIFIED
  rootfs_and_mounts: SPEC_NOT_VERIFIED
  service_account: NOT_REVIEWED
  cpu_memory_resize: NOT_REVIEWED
  network_policy: NOT_REVIEWED
decision: INCONCLUSIVE
owner: platform-devsecops
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

Không thể chuyển `decision` thành `PASS` khi các sources chưa thu. Các trạng thái chi tiết giúp tránh ngộ nhận `spec PASS = enforcement PASS` và phân biệt lý do **chưa triển khai** với **đã triển khai nhưng không enforce**.

## 18. Playbook xử lý runtime drift và ứng phó sự cố

### 18.1. Một mismatch cần phân loại trước khi rollback

Khi phát hiện Pod chạy imageID khác desired D, hoặc PodSpec bị nới seccomp/capabilities, ưu tiên **định danh và độ tin cậy của bằng chứng**. Có thể là rollout chưa xong, webhook mutation hợp lệ, image index→leaf mapping, resource resize hoặc **unauthorized change**. Mỗi loại có mức độ khẩn cấp khác nhau; không force-delete all Pods theo phản xạ trước khi xác định stateful workloads/IR evidence.

| Mức/tình huống | Hành động ban đầu | Evidence cần giữ |
| --- | --- | --- |
| **Cấu hình Git khác template live** | Xem GitOps sync, last applied changes, field ownership | Git commit/render hash, controller generation, managedFields summary |
| **Template mới nhưng Pod cũ còn chạy** | Xem rollout status/ReplicaSets, SLO, termination/readiness | Pod UID/revision/node/createdAt/imageIDs và deadline |
| **PodSpec khác do webhook** | Kiểm webhook/LimitRange/mesh identity và phiên bản | Admission audit, policy/Binding, PodSpec mutation delta |
| **Có hostPath/Docker socket/privileged trái phép** | Security triage, hạn exposure, kiểm rootful daemon authority | Pod/CRI/node identity, mounts, API/host audit, possible compromise window |
| **Image D khác release, signer không đúng** | Block promotion, kiểm registry/tag/CI/signing events | OCI manifests, imageIDs, signatures, CI logs, registry audit |
| **Runtime no-new-privileges/seccomp/LSM không áp** | Hạn workload/node theo risk, platform bug/OS review | Kernel/CRI version, process status, deny events, security context |
| **Memory/cpu spec-status khác lúc resize** | Kiểm resize policy/conditions, resource availability | Old/new desired/actual, timestamps, Pod UID, SRE approval |
| **Node agent có quyền cao theo exception** | Xác minh đúng owner/scope/expiry | Signed agent image, node pool, SA, host mount paths/LSM logs |
| **Không thu được runtime evidence** | `INCONCLUSIVE`, phục hồi collector/RBAC và follow-up | Timeout/RBAC/tool errors, last successful observation |

### 18.2. Các pha triage theo thứ tự có thể điều chỉnh

1. **Detect & scope:** xác nhận exact cluster, namespace, Pod UID, container ID, imageID, node, policy revision và timestamp. Phân loại alert drift vs data collection failure.
2. **Assess exposure:** app có nhận untrusted input không, có Docker socket/hostPaths/secrets/cluster-admin/network egress hay CVE high-severity nào liên quan không.
3. **Preserve evidence:** lưu snapshot có kiểm soát của Pod/CRI/audit/registry/CI, tránh raw env/private keys và giữ chain-of-custody nếu IR.
4. **Decide containment:** deny new Pods với cấu hình sai, hạn traffic/identity, isolate node/namespace nếu confirmed risk; cân nhắc SLO/stateful data.
5. **Root cause:** unauthorized patch, broken webhook, stale ReplicaSet, manually modified Docker container, CRI/kernel incompatibility, admission waiver, compromised identity hay legitimate resize.
6. **Correct source and runtime:** sửa Git/Compose/policy với review, deploy/recreate an toàn hoặc điều chỉnh approved dynamic fields; revoke credentials vượt quyền.
7. **Verify:** re-collect exact new Pod UID/containerID/imageID, check runtime security controls và functional SLO, đóng alert chỉ khi đủ evidence.
8. **Prevent recurrence:** policy/unit tests, RBAC/namespace label protections, CI security gates, telemetry/node coverage và owner/deadline.

**Nếu đã có dấu hiệu compromise**, song song với khắc phục config còn cần IR về dữ liệu/identity/node: một Pod privileged chạy trước khi bị xóa có thể đã đọc token hoặc sửa host. Restart Pod **không thu hồi credentials đã lộ** và không tự làm node sạch.

### 18.3. Điều gì không nên làm khi bị drift?

- Không dùng `kubectl edit` trực tiếp vào production rồi coi là permanent fix; GitOps có thể áp lại bản cũ hoặc tạo drift mới.
- Không `docker update` bừa trên rootful host để mô phỏng security controls vốn yêu cầu recreate; phải hiểu supported fields.
- Không mount `/var/run/docker.sock`, host `/proc` hay CRI sockets vào app Pod chỉ để thu bằng chứng runtime.
- Không in raw `docker inspect`, `kubectl get secret -o yaml`, `/proc/<pid>/environ`, credentials trong CI logs.
- Không xem `kubectl rollout status` hoặc `GitOps Synced` là proof image signed + seccomp/LSM enforce.
- Không tắt admission fail-closed cho toàn cluster để tránh outage; nếu emergency bypass, phải có scope, approver và expiry.
- Không `kubectl delete pod --all` hoặc force-delete stateful Pods vì có thể mất evidence/dữ liệu và tăng blast radius.
- Không thay `INCONCLUSIVE` thành PASS do node agent offline, vì đó là lúc monitoring yếu nhất.

### 18.4. Nếu drift do unauthorized identity/privilege change

Một actor có quyền `patch deployments`, `update pods/ephemeralcontainers`, sửa VAP bindings/namespace PSA labels hoặc Docker daemon API có thể gây thay đổi security posture sau release. Cần review **Kubernetes audit subject, RBAC role bindings, CI/service account credentials, cloud IAM, registry push/signers và node/daemon access**, không chỉ sửa YAML. Xác minh nếu actor chỉ gây drift hay **đã đọc/sửa dữ liệu/secret**; khi có evidence misuse, rotate/revoke credential theo IR approval và đối chiếu provider logs. `metadata.managedFields` giúp xem field managers nhưng **không chứng minh ai có ý đồ xấu** và không thay audit chain.

### 18.5. Rollback có thể là một sự kiện bảo mật mới

Nếu patch seccomp làm app crash và SRE rollback cả manifest về bản `privileged` cũ, service có thể hồi phục nhưng **residual risk tăng mạnh**. Hướng xử lý là tìm nguyên nhân (syscalls/permissions/paths), áp hotfix **hẹp có hạn**, giữ những controls chưa cần bỏ và cập nhật risk owner. Nếu phải tạm bỏ security check, thiết kế **compensating controls, deadline và active monitoring**; không xóa toàn bộ NetworkPolicy/PSA labels để “đỡ chặn”.

### 18.6. Mẫu incident record: không coi finding là compromise

```yaml
# Báo cáo mô phỏng, KHÔNG phải incident thật.
incident_id: DRIFT-DEMO-001
trigger: UNAPPROVED_RUNTIME_SECURITY_CHANGE
cluster: NOT_VERIFIED
namespace: security-lab
workload: deployment/invoice-api
pod_uid: NOT_VERIFIED
container_id: NOT_VERIFIED
node: NOT_VERIFIED
observed_runtime_value: NOT_VERIFIED
approved_baseline_value: NOT_VERIFIED
policy_revision: NOT_VERIFIED
first_observed_at: NOT_VERIFIED
last_compliant_at: NOT_VERIFIED
change_authorization: UNKNOWN
rollout_or_resize_in_progress: NOT_REVIEWED
secrets_potentially_exposed: NOT_REVIEWED
network_or_host_api_misuse: UNKNOWN
host_data_integrity: NOT_REVIEWED
containment: NOT_DECIDED
source_fix: NOT_MERGED
runtime_fix: NOT_DEPLOYED
old_credentials_revoked: NOT_ASSESSED
post_fix_verification: NOT_RUN
incident_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
```

`runtime drift detected` **không tự nghĩa** attacker đã chiếm node/Pod; `no alert observed` cũng **không nghĩa** không có compromise. Đặt confidence/timeline rõ và thu logs từ nguồn độc lập nếu node có dấu hiệu bị chiếm.

## 19. Bài thực hành tổng hợp — đánh giá production readiness của `invoice-api`

### 19.1. Bối cảnh mô phỏng, không phải kết quả trên cluster thật

Một đội DevSecOps quản lý `invoice-api` trên Kubernetes. Release CI đã phê duyệt image **theo OCI digest** và kỳ vọng workload non-root, không privileged, drop capabilities, `RuntimeDefault`, `readOnlyRootFilesystem`, không hostPath, ServiceAccount scope hẹp, CPU/memory limits và NetworkPolicy. Tuy nhiên cluster có service mesh injection, rolling update, autoscaler và nhiều nodes `linux/amd64`/`linux/arm64`.

**Tất cả IDs, values và trạng thái bên dưới là giả định**, không đại diện dữ liệu scan/điều tra thật. Người học không cần triển khai Pod nguy hiểm; có thể đánh giá trên giấy hoặc qua các lệnh read-only trong namespace lab được cấp quyền.

| Thành phần | Desired/evidence giả | Ý nghĩa |
| --- | --- | --- |
| Source | Protected Git commit `C-APPROVED` | Cần xác nhận commit/CI real khi dùng thật |
| OCI release | Image index `IDX-APPROVED`, leaves `AMD-OK`/`ARM-OK` | Các nhãn là placeholder, không phải `sha256:<hex>` thật |
| Workload | `deployment/invoice-api`, namespace `security-lab`, 3 replicas | Controller có thể đang rolling update |
| UID/GID | `10001:10001` | App phải non-root theo policy |
| Capabilities | `drop: ALL`, không add thêm | Linux effective capability sets cần kiểm khi yêu cầu |
| seccomp | `RuntimeDefault` | Spec baseline, node enforcement vẫn có thể cần proof |
| Rootfs | `readOnlyRootFilesystem: true` | Temp/data mounts có thể writable theo allowlist |
| Host access | Không `hostPath`, Docker/CRI socket, hostPID/IPC/Network | Cấm app điều khiển node |
| ServiceAccount | Không cần Kubernetes API; `automountServiceAccountToken:false` | Không ngăn mọi other identity source |
| CPU/memory | CPU 100m/500m, memory 128Mi/256Mi | Requests khác limits; resize có thể tạo transition |
| Network | Gateway/DB/DNS allow, unauthorized egress deny | Cần CNI enforce và positive/negative probes |

### 19.2. Luồng xác minh một release duy nhất

```mermaid
flowchart LR
    A[Get approved release C and OCI digest IDX] --> B[Render exact workload manifests]
    B --> C[Read live Deployment G and RS owners]
    C --> D[Enumerate every Pod UID and its spec]
    D --> E[Read status, containerIDs and imageIDs]
    E --> F[Validate platform, mounts, privileges, resources]
    F --> G[Check policy, CNI and trusted node evidence]
    G --> H{Complete and compliant?}
    H -->|Yes| P[PASS for exact instances and timestamp]
    H -->|Pending/unknown| I[INCONCLUSIVE and follow-up]
    H -->|Violation| X[DENY / IR triage / reconcile]
```

### 19.3. Dữ liệu tình huống để phân loại

| ID | Quan sát giả định tại thời điểm kiểm | Học viên cần phân loại |
| --- | --- | --- |
| `RUN-01` | Deployment Generation 15, observedGeneration 15, 3 updated/ready; 3 Pods cùng approved digest, runtime UID/caps/LSM verified | Có đủ điều kiện PASS nếu các invariants khác đạt? |
| `RUN-02` | Template image D2 đã approve; 1 Pod thuộc ReplicaSet rev cũ vẫn chạy D1 trong 90 giây | Rollout transition hay drift trái phép? Xét SLA/risk |
| `RUN-03` | Template không hostPath, nhưng admitted PodSpec có Docker socket mount từ injector lạ | Vi phạm policy ở admission/runtime; identity của injector? |
| `RUN-04` | PodSpec `runAsNonRoot:true` nhưng process PID trên node được ghi UID 0 và mapping không được giải thích | Mismatch/kernel verification cần điều tra |
| `RUN-05` | PodSpec `RuntimeDefault`, runtime status cho biết seccomp filter mode 2 nhưng không biết profile cụ thể | Spec/filter mode PASS hay full profile enforcement verified? |
| `RUN-06` | PodSpec rootfs RO, có writable `emptyDir` `/tmp` đã approve | Đây có phải drift không? |
| `RUN-07` | Release signed index IDX, runtime chạy `linux/arm64` leaf ARM; scan chỉ có amd64 | Image trust/quality coverage có hoàn chỉnh không? |
| `RUN-08` | Kubernetes API spec memory limit 256Mi, status resources 384Mi; resize `InProgress` có approval | Transition hay violation? Check generation/time/cgroup |
| `RUN-09` | Webhook inject metrics sidecar đã review, signer/UID/capabilities phù hợp | Mutation hợp lệ hay drift? |
| `RUN-10` | `kubectl get pods` chỉ có 2 Pod vì third Pod bị delete/recreate trong lúc collection | Snapshot complete không? |
| `RUN-11` | PodSpec không hostNetwork, CNI allow-all egress policy bị thêm | Egress policy drift dù PodSpec không đổi? |
| `RUN-12` | CI đã merge YAML fix, nhưng Daemon/Pod cũ trên node không reconcile | Config fixed hay runtime fixed? |
| `RUN-13` | Pod privileged, actor là debug admin có ticket/expiry, nhưng image digest ngoài approved list | Exception có đủ scope để PASS không? |
| `RUN-14` | PVC mount đúng type, nhưng CSI backend credentials leak trong storage driver | Pod no-hostPath PASS có kết luận toàn hệ thống an toàn không? |
| `RUN-15` | Node inventory agent lỗi; Kubernetes PodSpec đúng, không có seccomp audit | `INCONCLUSIVE` hay `MATCH_VERIFIED`? |
| `RUN-16` | Docker Compose desired `read_only:true`, container cũ `ReadonlyRootfs:false`, no recreate sau merge | Drift/rollout incomplete, cần cách khắc phục nào? |

### 19.4. Bảng quyết định mẫu với giải thích từng lớp

| ID | Quyết định phù hợp | Bằng chứng/việc cần làm tiếp |
| --- | --- | --- |
| `RUN-01` | **`MATCH_VERIFIED`** *nếu* coverage thật đầy đủ | Lưu Pod UID/container IDs, imageID/leaf mapping, kernel/LSM/SA/network evidence và thời điểm |
| `RUN-02` | **`TRANSIENT_ROLLOUT`** trong SLA, có thể escalations | Xem old RS/Pod UID, readiness, risk of D1, rollout deadline; không gọi compromise tự động |
| `RUN-03` | **`UNAUTHORIZED_SECURITY_DRIFT`/DENY**, IR triage nếu exposed | Kiểm webhook audit, socket permissions, affected Pods/nodes, remove/invalidate capability |
| `RUN-04` | **`ENFORCEMENT_MISMATCH`/INCONCLUSIVE → security review** | Xác minh PID↔containerID, userns mapping, runtime process identity, node evidence |
| `RUN-05` | `SPEC_PASS`, filter mode observed, **profile exact NOT_VERIFIED** | Kiểm CRI/runtime profile/host audit; `Seccomp:2` không có profile identity |
| `RUN-06` | **`APPROVED_WRITABLE_VOLUME`** nếu temp scope đúng | Rootfs RO và riêng `/tmp` writable theo allowlist là bình thường |
| `RUN-07` | **`PLATFORM_COVERAGE_GAP`**/HOLD arm64 | Registry index/leaf, SBOM/scan ARM manifest, signer/predicate subject linkage |
| `RUN-08` | **`APPROVED_RESIZE_IN_PROGRESS`** nếu có supported API/approval | Check spec/status resources, resize conditions, policy TTL, cgroups sau hội tụ |
| `RUN-09` | **`APPROVED_MUTATION`** khi identity/scopes được review | Lưu webhook version, sidecar image/SA/capabilities/mounts, admission audit |
| `RUN-10` | **`INCONCLUSIVE_SNAPSHOT_RACE`** | Re-list, map ownerRefs/Pod UIDs, retry có giới hạn và xác nhận replica counts |
| `RUN-11` | **`NETWORK_POLICY_DRIFT`** | Xem additive policies/namespace labels/CNI, negative egress probes nếu lab cho phép |
| `RUN-12` | **`SOURCE_FIXED_RUNTIME_NOT_VERIFIED`** | Rollout/recreate theo controller, kiểm actual PodSpec/CRI, không đóng ticket sớm |
| `RUN-13` | **`UNAPPROVED_IMAGE`/DENY** nếu exception không bao gồm digest | Exception phải có chính xác phạm vi; debug privileges không tự miễn supply-chain policy |
| `RUN-14` | **`STORAGE_BACKEND_RISK`**, Pod invariant riêng có thể PASS | Review CSI/IAM/credential lifecycle; không suy toàn hệ an toàn từ hostPath gate |
| `RUN-15` | **`INCONCLUSIVE_ENFORCEMENT`** | Repair trusted collector/authorization; không khai node-seccomp PASS khi thiếu proof |
| `RUN-16` | **`DOCKER_RUNTIME_DRIFT`** | Xác định daemon context/instance, safe recreate/redeploy theo Compose, verify HostConfig mới |

### 19.5. Acceptance tests mô tả như quy trình kiểm chứng

```gherkin
Feature: Compare approved runtime configuration with running containers

Scenario: Approved release is running in the intended security context
  Given an approved OCI image digest and a protected deployment manifest
  And each running Pod maps to the correct controller revision
  And each containerID/imageID maps to an approved platform image
  And all required runtime security invariants are verified
  When the independent verifier evaluates the workload
  Then it records MATCH_VERIFIED for the exact Pod UIDs and timestamps

Scenario: Pod template updated but older replicas are still terminating
  Given a rollout from approved revision R1 to approved revision R2
  And one Pod from R1 remains within an approved transition window
  When the drift detector compares PodSpec with the newest Deployment template
  Then it records TRANSIENT_ROLLOUT rather than claiming compromise
  And it escalates if the grace period or risk threshold is exceeded

Scenario: Runtime carries an unauthorized host control-plane mount
  Given application policy prohibits Docker and CRI sockets
  And an admitted PodSpec contains a hostPath to a runtime control socket
  When the verifier evaluates the effective Pod configuration
  Then it records UNAUTHORIZED_SECURITY_DRIFT
  And it blocks promotion and invokes the approved security triage process

Scenario: Desired resource differs during an authorized in-place resize
  Given the cluster supports the relevant Kubernetes resize API
  And a CPU or memory resize was approved and is in progress
  When desired and reported resource allocations temporarily differ
  Then the verifier classifies an approved transition with a deadline
  And it does not mark final enforcement PASS before actual convergence

Scenario: Partial inventory must not be interpreted as compliance
  Given a Pod restarted while the verifier fetched status
  And the container ID changed before runtime inspection
  When the verifier attempts to combine stale and current observations
  Then it rejects the mismatched evidence
  And it re-collects or records INCONCLUSIVE if completeness cannot be restored

Scenario: Signed image does not excuse unsafe runtime privileges
  Given an image digest has a valid trusted publisher signature
  And the Pod runs with privileged=true outside an approved exception
  When the release policy evaluates supply-chain and runtime controls
  Then the deployment is denied despite a valid image signature
```

Gherkin chỉ là **đặc tả kỳ vọng**, không phải tests đã chạy; khi triển khai cần fixtures và recorder độc lập với ứng dụng, exact policy/source versions, timestamps, Pod/CRI identities và approval trail.

### 19.6. Rubric cho bài thực hành tổng hợp

| Tiêu chí | Đạt khi |
| --- | --- |
| Source mapping | Đúng approved commit, render inputs, controller generation/ReplicaSet revisions |
| Runtime identity | Có Pod UID, containerID, imageID, platform, node, timestamp của mỗi instance |
| Docker/Compose | So `config` vs Engine `HostConfig`/Mounts/State, không dump env/secrets |
| K8s effective state | Xem PodSpec sau admission, all init/sidecar/ephemeral containers và statuses |
| Privilege controls | Kiểm non-root, no-new-privileges, capabilities, privileged, host namespaces, seccomp/LSM với evidence level rõ |
| Storage and identity | HostPath/secret/SA/CSI, rootfs RO vs writable volumes, permission scope |
| Resource accuracy | Phân biệt requests/limits/status/cgroup/usage, resize transition hợp lệ |
| Network | Chưa coi hostNetwork false/NetworkPolicy YAML là actual egress enforcement |
| Drift classification | Biết rollout, approved mutation, violation, unknown và emergency escalation |
| Safe validation | Không privileged tests, không đọc host credentials, không mount CRI/Docker socket vào app |
| Recovery | Source fix + rollout runtime + recheck; không đóng khi Pods cũ còn nguy hiểm |

### 19.7. Mẫu hồ sơ cuối lab — cố ý bắt đầu ở `INCONCLUSIVE`

```yaml
# Lab record, không phải báo cáo đã được thực thi.
exercise_id: INVOICE-RUNTIME-VERIFY-001
service_name: DEVSECOPS_CONTAINER_SECURITY
workload: deployment/invoice-api
namespace: security-lab
expected_git_commit: NOT_VERIFIED
render_inputs_and_hash: NOT_VERIFIED
approved_image_subject: NOT_VERIFIED
pod_owner_uid_mapping: NOT_COLLECTED
pod_uids: []
container_ids: []
node_os_and_arch: NOT_COLLECTED
imageid_subject_matches: NOT_TESTED
observed_generation_and_rollout: NOT_REVIEWED
securitycontext_spec: NOT_REVIEWED
docker_host_control_mounts: NOT_REVIEWED
readonly_rootfs_effective: NOT_VERIFIED
linux_uid_caps_no_new_privs: NOT_VERIFIED
seccomp_lsm_enforcement: NOT_VERIFIED
resource_resize_or_cgroups: NOT_VERIFIED
serviceaccount_and_secret_scope: NOT_REVIEWED
cni_egress_enforcement: NOT_TESTED
injected_and_ephemeral_containers: NOT_REVIEWED
exceptions_with_expiry: []
last_observation_time: NOT_COLLECTED
source_evidence: NOT_ATTACHED
runtime_evidence: NOT_ATTACHED
final_security_decision: INCONCLUSIVE
owner: devsecops-platform-lab
```

**Không đổi `INCONCLUSIVE` thành `PASS` chỉ vì tất cả YAML fields trong Git đúng.** Khi nguồn runtime không có quyền truy cập, lưu chính xác những checks chưa chạy và risk owner. Không in raw secrets, image signing private keys, Docker/CRI socket credentials hoặc môi trường production vào lab worksheet.

## 20. Ngộ nhận thường gặp, checklist kiểm chứng và kết luận

### 20.1. Những kết luận sai dễ làm compliance dashboard “xanh giả”

| Nhận định chưa chính xác | Vì sao sai hoặc thiếu điều kiện | Cách kiểm đúng |
| --- | --- | --- |
| “Git YAML đúng nghĩa container đang chạy đúng.” | Controller có thể chưa deploy, rollout cũ, manual patch, admission mutation | Đối chiếu approved commit → template → Pod UID → containerID/runtime |
| “`kubectl apply` success nghĩa mọi Pods cập nhật.” | API accepts intent; controller/scheduler/kubelet còn phải hội tụ | Generation/updatedReplicas, ownerRefs, PodStatus và imageIDs |
| “`kubectl rollout status` PASS nghĩa bảo mật runtime PASS.” | Rollout health không kiểm seccomp/LSM/credentials/mounts | Security invariants + runtime evidence độc lập |
| “`docker compose config` là config của containers đang chạy.” | Đây là effective rendered input, không Engine instance state | `docker inspect` đúng container ID/context sau deploy |
| “Không đổi file Compose thì container không thể drift.” | Engine API/CLI/docker update/remote context có thể thay state | So Engine HostConfig/State và metadata change audit |
| “Container có cùng tên nên là đúng instance.” | Name có thể tái sử dụng; Pod có thể restart/recreate | Dùng Pod UID/containerID/createdAt/node |
| “Image tag `:stable` là release bất biến.” | Tag có thể repoint | Pin OCI digest và đối chiếu imageID/index/leaf |
| “`.Image` trong Docker inspect chắc là OCI registry manifest digest.” | Thường là local image config ID | Registry manifest/index mapping và RepoDigests đúng context |
| “`imageID` và approved index digest phải là string giống hệt.” | CRI format/leaf/config/image index khác nhau | Normalize media type và platform trước so |
| “Image signed có nghĩa Pod securityContext đúng.” | Signature kiểm publisher/content, không kiểm runtime mounts/UID | Release signer gate **và** runtime policy gate |
| “Image được quét CVEs nên Docker socket mount vô hại.” | API socket đem authority riêng với daemon rootful | Cấm host control sockets và review runtime identity |
| “`runAsNonRoot:true` tự xác minh actual UID của mọi processes.” | Kubelet/spec, UID mapping và process children cần phân biệt | Actual process evidence + userns/CRI khi high assurance |
| “`Config.User=10001` chứng minh process PID1 đang UID 10001.” | Entrypoint/subprocess có thể đổi user | Xác minh process UID từ trusted runtime source |
| “`privileged:false` nghĩa không có host-level privilege.” | Host sockets, secrets, namespaces/hostPaths vẫn có thể cấp quyền | Review privileges, mounts và external control credentials |
| “`allowPrivilegeEscalation:false` thu hồi quyền process đã có.” | NoNewPrivs hạn đường tăng privilege qua exec, không xóa credentials/caps hiện tại | Kiểm effective UID/caps/API authority theo threat model |
| “Có `capabilities.drop: ALL` là tuyệt đối không làm được gì nhạy cảm.” | UID/Secrets/DB/K8s/cloud API vẫn có thể bị lạm dụng | Identity scope, LSM/network, least privilege |
| “`Seccomp:2` chứng minh RuntimeDefault đúng profile.” | Chỉ cho biết process ở filter mode, không có profile identity | OCI/runtime config, node profile/audit evidence |
| “AppArmor/SELinux field tồn tại là policy đang enforce.” | Node có thể thiếu profile hoặc permissive mode | Node/LSM mode, process label và denial logs |
| “Rootfs RO nghĩa mọi file/mount trong container đều RO.” | `emptyDir`, tmpfs, PVC và mounts có mode riêng | Map all volumes và actual mount namespaces |
| “Một `hostPath` read-only chắc không nguy hiểm.” | Vẫn có thể đọc keys/host tokens; UNIX socket API không bị filter verbs | Deny hostPath/app sockets, identity/secret inventory |
| “`mountPath` không có chữ docker nghĩa không có Docker socket.” | Source `hostPath.path` có thể trỏ socket dù target alias | Join volume name và đọc source/type/consumer |
| “Có PVC thì hoàn toàn không có node/storage risk.” | CSI/local PV backend/driver có quyền và data security riêng | Review StorageClass/CSI/IAM/encryption/tenant isolation |
| “ServiceAccount token không mount thì Pod không có secrets.” | Cloud identities, env, Secret volumes, sidecar/remote API tokens vẫn tồn tại | Inventory tất cả credential sources và scopes |
| “Dùng `kubectl get pods -o yaml` vào public logs là tiện và an toàn.” | PodSpec có thể chứa literal env vars và sensitive references | Chỉ xuất selected metadata fields, redact, access control |
| “NetworkPolicy object tồn tại nghĩa CNI đã chặn traffic.” | Phụ thuộc CNI, selectors, additive rules và node exceptions | Positive/negative network tests, trusted flow evidence |
| “`hostNetwork:false` nghĩa app không có Internet egress.” | Pod network vẫn có thể egress qua CNI nếu không chặn | Kiểm actual network policies/flows/identity |
| “`containerPort` định nghĩa network firewall.” | Đây chủ yếu metadata/contract về port, không thay egress rules | Service/Ingress/NetworkPolicy/CNI validation |
| “PodStatus phase `Running` nghĩa app healthy và compliant.” | Running khác Ready/available/security; sidecars/restarts có thể lỗi | containerStatuses, probes, policy checks riêng |
| “ReplicaSet cũ trong rollout nghĩa bị tấn công.” | Rolling update cho phép old Pods trong cửa sổ hợp lệ | OwnerRefs/revision/readiness, transition SLA và risk |
| “Deployment generation đã observed nghĩa mọi Pods đang chạy revision mới.” | Controller có thể đã quan sát nhưng chưa hội tụ | `updatedReplicas`, old RS, Pod UIDs/imageIDs |
| “Webhook injection bất kỳ là drift trái phép.” | Injection có thể được policy duyệt và cần cho service mesh | Whitelist owner/identity, check sidecar security and scope |
| “Webhook injection hợp lệ nên không cần kiểm sidecar.” | Injected container cũng có image/mount/caps/secrets riêng | Verify all main/init/ephemeral containers |
| “`kubectl debug` ephemeral container sẽ xuất hiện trong Deployment template.” | Ephemeral containers thêm qua Pod subresource riêng | Pod `.spec.ephemeralContainers` + RBAC/admission/audit |
| “`requests` và `limits` là CPU/RAM usage đang đo.” | Requests scheduling, limits ceilings, usage là động | Phân biệt spec/status/cgroup/top metrics |
| “Spec resource khác status luôn là compromise.” | In-place resize từ K8s v1.35 có trạng thái chuyển tiếp | Check resize conditions/approval/allocated resources/cgroups |
| “Một `memory.max=max` đọc ở host root chứng minh Pod unlimited.” | Có thể đọc sai cgroup path | Map đúng PID/container cgroup, cgroup v1/v2 semantics |
| “`OOMKilled` chứng minh limit sai.” | Có thể là limit đúng nhưng workload vượt nó, hoặc memory pressure/DoS | Review usage, cgroups, workload, latency/restarts |
| “`kubectl diff` kiểm actual kernel enforcement.” | Diff so declarative object/server view, không nhìn syscall/kernel | PodStatus + trusted CRI/kernel checks nếu cần |
| “Một `containerStatuses.imageID` chưa có nghĩa image không được ký.” | Pod có thể chưa start/CRI chưa báo, không phải signer result | Ghi status/coverage, verify OCI signature độc lập |
| “Một lần kiểm PASS là kết quả vĩnh viễn.” | Pod restart, policy/root/secret/CRI/CNI đổi theo thời gian | TTL/invalidations theo instance+policy+timestamp |
| “Quét một namespace không có hostPath nghĩa toàn cluster sạch.” | Scope chỉ một namespace/selector, DaemonSets/operator có thể khác | Explicit coverage/inventory và exceptions |
| “Agent runtime không truy được nghĩa mọi điều kiện vẫn PASS.” | Thiếu bằng chứng; có thể bị node outage/permissions | `INCONCLUSIVE`, repair collector, review risk |
| “Một file JSON `verified=true` do app gửi là bằng chứng đủ.” | App bị RCE có thể giả outcome | Independent verifier/audit/provenance source |
| “Trạng thái GitOps `Synced` nghĩa no security drift.” | Chỉ sync trong scope controller, runtime/node/credentials khác | Runtime validation + policy/admission + network probes |
| “Thấy drift là phải force-delete mọi Pods ngay.” | Có thể là rollout/resize hợp lệ; xóa Pods phá state/evidence | Classify, IR/SRE approval, controlled rollout/contain |
| “Xóa hostPath khỏi Git là đã thu hồi host credentials cũ.” | Runtime Pod cũ hoặc remote Docker cert/token vẫn tồn tại | Confirm runtime, rotate/revoke old capability and audit |
| “Scanner không báo finding khi lỗi là 0 unsafe config.” | Parser/API/permission errors làm mất coverage | Fail closed/`INCONCLUSIVE`, không dùng empty output như PASS |

### 20.2. Checklist xác minh nguồn mong muốn và release

- [ ] Xác định `MODULE`/service/repository/environment và **approved commit/release CI** thay vì HEAD động.
- [ ] Thu exact Compose files/profiles/env mapping hoặc Helm chart/values/Kustomize overlays và tool versions.
- [ ] Render configuration hiệu dụng; parse typed schema, không chỉ so YAML text/whitespace.
- [ ] Kiểm policy revision và exception scope, approver, expiry; không dùng wildcard bypass không chủ.
- [ ] OCI image có registry path, **approved index/manifest digest**, platform và signer/provenance/SBOM/scan chính xác.
- [ ] Nếu image tag mutable, không dùng tag text làm immutable release identity.
- [ ] CI check root/non-root, privileged, capabilities, no-new-privileges, seccomp/LSM, hostPath, namespaces, secrets, resource limits và network intent.
- [ ] Không bake raw cloud/registry credentials hoặc private signing keys vào Dockerfile/Image/CI logs.

### 20.3. Checklist Kubernetes effective PodSpec/controller state

- [ ] Kiểm `metadata.generation` và `status.observedGeneration`, `updatedReplicas`, `availableReplicas` với điều kiện rollout cụ thể.
- [ ] Map Deployment UID → ReplicaSet UID/revision → **mọi** Pod UID qua ownerReferences, không chỉ label selector một lần.
- [ ] So approved template với **persisted PodSpec sau defaulting/mutating admission**, phân loại legitimate mutations.
- [ ] Xem all containers: main, init/restartable sidecars, ephemeral debug containers cùng securityContext/mounts/imageRefs.
- [ ] Xác minh `serviceAccountName`, `automountServiceAccountToken`, credential source names/scopes mà **không in secret contents**.
- [ ] Xem `volumes` theo source type và mapping từng `volumeMount.name` → source, `readOnly`, mount propagation.
- [ ] Kiểm `hostPID`, `hostIPC`, `hostNetwork`, `privileged`, `allowPrivilegeEscalation`, UID/GID, capabilities, seccomp/LSM.
- [ ] Check PSA `enforce` vs `warn`/`audit`, VAP/Binding/webhook scope và namespace exemptions.
- [ ] Tách temporary old Pod trong rollout hợp lệ khỏi security drift kéo dài quá hạn.
- [ ] Nếu nguồn thông tin thiếu vì RBAC/namespace scope, ghi **coverage gap** thay vì PASS.

### 20.4. Checklist container đang chạy và runtime enforcement

- [ ] Thu `containerID`, `imageID`, `restartCount`, state, ready, node và timestamps cho từng container instance.
- [ ] Đối chiếu imageID với approved OCI manifest/leaf/platform đúng cách, không nhầm config/index digests.
- [ ] Đối chiếu running Docker Engine `HostConfig`/`Mounts`/`State` với Compose effective config trên **đúng daemon context**.
- [ ] Khi cần high assurance, dùng **trusted node/CRI/kernel** evidence cho UID, caps, NoNewPrivs, seccomp/LSM, mounts và cgroups.
- [ ] Không mount Docker/CRI socket, host `/proc` hoặc host root vào app chỉ để lấy audit data.
- [ ] Kiểm rootfs RO và các writable exceptions riêng, không coi `readOnlyRootFilesystem` là chặn đọc secrets.
- [ ] Kiểm no host control-plane sockets/remote Docker admin credentials và no unexpected hostPath/node identity access.
- [ ] Kiểm network CNI policy **additive allows**, positive/negative flows khi được phép và mesh mutation.
- [ ] Requests, limits, status resources, cgroup usage và in-place resize transitions được phân loại đúng phiên bản.
- [ ] Thời điểm thu evidence sau Pod restart/rollout/node update phù hợp, không dùng old container ID.

### 20.5. Checklist giám sát drift và phản ứng

- [ ] Mỗi finding có expected/observed/source identity, version, timestamp, confidence, policy revision và owner.
- [ ] Result codes phân biệt `MATCH_VERIFIED`, `TRANSIENT_ROLLOUT`, `APPROVED_MUTATION`, `RESIZE_IN_PROGRESS`, `UNAUTHORIZED_DRIFT`, `INCONCLUSIVE`.
- [ ] Parser/collector lỗi hoặc thiếu API quyền được biểu diễn **INCONCLUSIVE**, không mặc định zero findings.
- [ ] Trigger re-evaluation khi image/Pod/CRI/node/CNI/LSM/admission/Secret/SA/RBAC/KEV/trust root thay.
- [ ] CI/admission negative tests chặn hostPath/privileged/wrong image digest; positive tests không phá app hợp lệ.
- [ ] Không cho untrusted PR sửa approval gate, webhook/policy/namespace enforce labels hoặc data-plane permissions tùy ý.
- [ ] Có telemetry/alert route tới on-call, IR triage cho unexpected privileged/host socket, actual image mismatch và identity misuse.
- [ ] Có quy trình containment không làm mất forensic data/stateful workload consistency khi incident xảy ra.
- [ ] Có SRE/security approval cho canary/reconcile/rollback và exception với hạn rõ.
- [ ] Remediation chỉ được đóng khi **source và runtime hội tụ**, old Pods/credentials cần thu hồi đã xử lý và post-fix evidence PASS.

### 20.6. Tài liệu kỹ thuật tham khảo chính thức

Các tài liệu sau là nguồn để kiểm semantics theo **phiên bản thực tế** của Docker/Kubernetes/OCI. Khi triển khai, luôn đối chiếu tool/OS/CRI/CNI phiên bản đang chạy và quyền của tổ chức; bài học không thay kiểm thử thực địa:

1. [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): Engine container metadata, `--format` và thông tin container instance.
2. [Docker Docs — Docker Compose `config`](https://docs.docker.com/reference/cli/docker/compose/config/): effective configuration sau merge/render.
3. [Docker Docs — `docker container update`](https://docs.docker.com/reference/cli/docker/container/update/): các resource options có thể update theo Engine version.
4. [Docker Docs — Protect Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): API authority, UNIX sockets, SSH/TLS.
5. [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): sources trên daemon host, readonly, propagation và path semantics.
6. [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory limits và các điều kiện cgroups.
7. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): ReplicaSet, rollout và controller convergence.
8. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): PodSpec và vòng đời Pod.
9. [Kubernetes — Pod lifecycle/status](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): `status`, Pod phases/conditions, containerStatuses.
10. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, read-only rootfs và no-new-privileges.
11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và hostPath/privilege controls.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels `enforce`/`audit`/`warn`.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, bindings và validation actions.
14. [Kubernetes — In-place Resize of CPU and Memory for Containers](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/): stable từ v1.35, spec/status resources, resize conditions/policies.
15. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, cgroups và resource lifecycle.
16. [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug subresource, RBAC và audit.
17. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, ConfigMap, Secret, PVC, hostPath và read-only behavior.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): selectors, additive allow rules và CNI enforcement dependencies.
19. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod status/events/containers và giới hạn thông tin quan sát.
20. [OCI Image Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): image index/manifest/config/layer digest distinctions.

## Kết luận

**Kiểm chứng cấu hình mong muốn so với container đang chạy là quá trình xác minh nhiều ranh giới, không phải một phép so hai tệp YAML.** Cần xác định cấu hình đã được phê duyệt, render đúng inputs, PodSpec sau admission, controller/Pod/container identity, image digest/platform, runtime status và những quyền/giới hạn mà node/kernel thực sự áp. Cùng một Deployment có thể chứa old/new Pods trong rolling update, sidecars được inject hoặc CPU/memory đang resize hợp lệ; hệ thống bảo mật phải **phân loại trạng thái** thay vì coi mọi sai khác là xâm nhập hoặc mọi YAML đẹp là PASS.

Trong `DEVSECOPS_CONTAINER_SECURITY`, chuỗi bằng chứng đáng tin là **approved Git commit và OCI image digest → effective controller/Compose configuration → admitted PodSpec → Pod UID/containerID/imageID/node → trusted runtime evidence về UID, capabilities, seccomp/LSM, mounts, resources, credentials và network → quyết định có scope/thời điểm/policy revision**. Nếu thiếu một nguồn chứng cứ bắt buộc, ghi **`INCONCLUSIVE`**, không mặc định an toàn. Nếu phát hiện privilege, host control-plane socket hoặc image không được phép, xử lý theo risk/IR và **sửa nguồn intent lẫn runtime state**. **Chỉ được gọi một thay đổi là đã khắc phục khi đúng container đang chạy, trên đúng node và tại đúng thời điểm kiểm, thực sự tuân thủ chính sách được phê duyệt.**
