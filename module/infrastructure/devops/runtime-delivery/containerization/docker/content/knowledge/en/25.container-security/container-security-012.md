# Cập nhật hệ điều hành, daemon và image nền theo kế hoạch

Một nhóm phát hiện lỗ hổng bảo mật đã có bản vá trong thư viện hệ điều hành. Họ chạy `apt upgrade` trên máy Docker host, thấy gói host được cập nhật và đánh dấu tác vụ “đã xử lý”. Nhưng ứng dụng vẫn chạy trong image được build ba tháng trước, chứa bản thư viện cũ. Ở tình huống khác, nhóm build lại image từ base image đã vá nhưng trì hoãn cập nhật Docker Engine; lỗ hổng ở runtime/daemon trên host vẫn chưa được giải quyết. Có nơi nâng cấp daemon trực tiếp trên server đang chạy database, không có kế hoạch gián đoạn, rồi ngạc nhiên khi container bị ảnh hưởng.

Ba tình huống cho thấy **vá host OS, vá nền tảng Docker và vá nội dung image là ba chu kỳ thay đổi liên quan nhưng độc lập**. Không có lệnh `docker pull` hoặc `apt upgrade` đơn lẻ nào bảo đảm toàn bộ ngăn xếp đã an toàn. Các thay đổi còn phải được lên lịch, kiểm chứng tương thích, triển khai, quan sát và có phương án khôi phục.

Bài thuộc chương **Bảo mật container** của module Docker. Mục tiêu là biết tổ chức một chương trình cập nhật liên tục cho Linux/Windows/macOS host, Docker Engine/daemon, runtime, BuildKit/Compose/Docker Desktop và base images; áp dụng quản lý rủi ro, kiểm tra có bằng chứng, giảm thời gian phơi nhiễm và tránh cập nhật thiếu kiểm soát làm hỏng ứng dụng hoặc dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các lớp **host OS/kernel**, **Docker daemon/runtime**, **Docker Desktop**, **base image**, **application dependencies** và **container đang chạy**.
2. Giải thích tại sao cập nhật hệ điều hành host **không tự sửa package trong image cũ**, và build image mới **không tự vá kernel/daemon**.
3. Thu thập inventory phiên bản, nguồn package, base image digest, container image ID, SBOM và mức phơi nhiễm để chọn việc cần vá.
4. Xây lịch cập nhật thường kỳ và cơ chế **vá khẩn cấp theo rủi ro**, có owner, deadline, chấp thuận ngoại lệ và bằng chứng kiểm chứng.
5. Hiểu tác động của cập nhật kernel, Docker Engine, `containerd`, `runc`, Buildx/BuildKit, Compose và Docker Desktop; không dựa vào `live-restore` như cam kết zero downtime.
6. Dùng `docker build --pull --no-cache` đúng phạm vi, quản lý base digest và phát hành **container mới** từ image đã cập nhật.
7. Thiết kế quy trình staging/canary/maintenance window, healthcheck/readiness, sao lưu dữ liệu, rollback và giám sát sau cập nhật.
8. Thực hành một bản dựng thử nghiệm riêng biệt, kiểm tra base image, container runtime không đặc quyền và khả năng chạy mà không can thiệp daemon/host thật.

## 1. Bản đồ các lớp cần cập nhật

Một ứng dụng trong container chịu tác động của nhiều lớp phần mềm. Một lỗ hổng ở mỗi lớp có cách xử lý khác nhau:

```mermaid
flowchart TB
    H["Host OS + kernel + firmware / hypervisor"] --> D["Docker Engine / dockerd + containerd + runc"]
    D --> B["Buildx / BuildKit, Compose và image store"]
    B --> I["Image: base OS userspace + language runtime"]
    I --> A["Thư viện ứng dụng + source + config"]
    A --> C["Container đang chạy: image ID + mounts + privileges"]
    C --> S["DB/volumes/secrets + dịch vụ bên ngoài"]
```

Sơ đồ là **mô hình trách nhiệm**, không khẳng định mỗi thành phần đều chạy bên trong thành phần ngay trên nó. Ví dụ CLI Compose thường là công cụ điều khiển từ bên ngoài, còn BuildKit có thể có builder riêng.

| Lớp | Ví dụ thành phần | Cập nhật ở đâu? | Dấu hiệu cần xác minh |
| --- | --- | --- | --- |
| **Host OS/kernel** | Kernel Linux, networking, filesystem driver, cgroup, OpenSSL của host, systemd | Package manager/OS image và reboot khi cần | `uname -r`, OS package inventory, booted kernel, host tests |
| **Docker Engine** | `dockerd`, API/daemon, networking/storage integration | Package/release Docker Engine trên daemon host | `docker version`, daemon logs, service health |
| **Container runtime** | `containerd`, `runc`/OCI runtime, shim | Theo cách đóng gói của distro/Docker và dependency support | Package/runtime versions, runtime start/stop tests |
| **Tooling build/deploy** | Buildx, BuildKit, Docker Compose plugin | Plugin packages, builder image/container, CI image | `docker buildx version`, `docker compose version`, build/deploy tests |
| **Docker Desktop** | Desktop app/backend VM, embedded Engine, WSL integration | Cơ chế cập nhật Desktop được nhà cung cấp hỗ trợ | Desktop release notes, diagnostics, test file sharing/network |
| **Base image** | Alpine/Debian/Ubuntu userspace, Python/Node/JRE | Đổi tag/digest trong Dockerfile và rebuild | Base digest, OS/package versions, scan/SBOM |
| **App dependencies** | npm, pip, Maven, Go module, native libraries | Lockfile/manifest, rebuild/test | Dependency inventory, CI tests, scan |
| **Running containers** | Container đã được tạo từ image ID cũ | Recreate/rollout bằng image mới | Container `.Image`/image digest, health/smoke tests |
| **State và dịch vụ ngoài** | Database, proxy, object storage, secret manager | Quy trình riêng của sản phẩm/backend | Backup/restore, schema, compatibility, auth/TLS |

**Nguyên tắc:** mỗi lỗ hổng phải được đối chiếu với **thành phần thực sự chứa lỗi**. Một CVE của kernel không được sửa bằng việc cập nhật Alpine package trong container; một CVE của thư viện trong image không biến mất chỉ vì Linux host đã được reboot.

## 2. Linux container không mang một kernel độc lập

Trên Docker Engine Linux thông thường, các Linux containers dùng chung **kernel của host** thông qua namespaces, cgroups và cơ chế cách ly liên quan. Image Linux thường chứa **userspace** như shell, libc, ngôn ngữ runtime và các thư viện; nó không đóng gói một kernel riêng đang được chạy cho mỗi container.

Điều đó có nghĩa:

- Lỗi ở **kernel/driver** có thể ảnh hưởng nhiều container trên cùng host, kể cả image đã cập nhật.
- Bản vá kernel đã được cài trên đĩa nhưng hệ thống vẫn boot kernel cũ có thể **chưa có hiệu lực**; cần xác định cơ chế live patch hoặc reboot do nền tảng hỗ trợ.
- Cập nhật package như `openssl` hoặc `libc` **trong host** không làm thay package cùng tên **bên trong image bất biến**.
- Container đang chạy một process với thư viện đã được load có thể cần restart/recreate để sử dụng phiên bản đã cập nhật, tùy cách phần mềm được đóng gói.

### Docker Desktop là trường hợp có thêm lớp VM

Trên macOS/Windows, Linux containers thường chạy thông qua Linux backend/VM của Docker Desktop. Khi đó phải cân nhắc **OS máy người dùng**, **Desktop/VM/WSL backend**, **Engine bên trong** và **image container**. Vá Windows/macOS không đồng nghĩa mọi thành phần Linux backend hoặc base image trong container đã cập nhật.

Với Windows containers, kernel và tương thích host/image còn phụ thuộc cơ chế cách ly Windows và phiên bản Windows; không áp dụng nguyên xi ví dụ Linux package manager của bài này.

## 3. Một bản cập nhật chỉ được xem là hoàn tất khi có bằng chứng

“Đã nâng cấp” có thể mang ít nhất bốn nghĩa khác nhau:

1. **Bản vá có sẵn:** vendor đã công bố fix.
2. **Bản vá đã được tải/cài:** package hoặc image mới tồn tại ở host/registry.
3. **Workload đang dùng bản mới:** daemon đã chạy phiên bản mới, host đã boot kernel phù hợp, containers đã được recreate bằng image đã phê duyệt.
4. **Đã xác minh an toàn vận hành:** kiểm thử chức năng, bảo mật, dữ liệu, logging và traffic pass sau rollout.

Không nên đóng ticket chỉ vì một lệnh trả exit code 0. Có thể image mới đã được pull nhưng service đang chạy image ID cũ; hoặc Docker Engine package đã nâng cấp nhưng daemon không khởi động đúng.

### Bảng bằng chứng

| Câu hỏi | Bằng chứng khả dụng |
| --- | --- |
| Máy nào được vá? | Host/VM inventory, environment, Docker context |
| Trước/sau OS/kernel là gì? | `/etc/os-release`, `uname -r`, package inventory, reboot record |
| Daemon/runtime nào đang hoạt động? | `docker version`, `docker info`, package/version metadata |
| Build nào đã tạo image? | Commit, Dockerfile, lockfiles, base digest, CI/build provenance |
| Image nào ở registry? | Repository + **manifest digest** của artifact đã đẩy |
| Container đang dùng image nào? | `docker inspect CONTAINER --format '{{.Image}}'`; đối chiếu image/digest đã phê duyệt |
| Vulnerability đã được xử lý? | Scan sau build + advisory + package version/fix state |
| Release hoạt động? | Healthcheck, API smoke test, latency/error rate, data checks |
| Có thể khôi phục? | Bản sao dữ liệu, artifact cũ, rollback procedure và restore test |

**Đừng dùng chỉ tên tag** làm bằng chứng phiên bản: `latest` và nhiều tag phiên bản có thể thay đổi. Digest cho phép chỉ đúng nội dung artifact, nhưng digest **không tự chứng minh** nhà phát hành đáng tin, source sạch hay image không còn lỗ hổng.

## 4. Inventory: bắt đầu bằng quan sát, không phải sửa hệ thống

Trên **Linux Docker Engine host** mà bạn được phép quản trị, các lệnh **đọc-only** sau giúp xác định bối cảnh:

```bash
cat /etc/os-release
uname -r
docker context show
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} driver={{.Driver}} root={{.DockerRootDir}}'
docker compose version
docker buildx version

docker ps --format 'container={{.Names}} image={{.Image}} status={{.Status}}'
docker image ls --digests
```

Ở hệ thống có nhiều contexts, `docker version` có thể hiển thị **CLI version ở máy local** và **server/daemon version trên host khác**. Ghi lại cả hai; không suy rằng kết quả `uname -r` tại laptop CLI là kernel của **remote Docker daemon**.

### Đọc package inventory theo cách đã cài Engine

Ví dụ với Ubuntu/Debian host cài Docker từ kho chính thức của Docker:

```bash
dpkg-query -W \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

apt-cache policy docker-ce containerd.io
```

Không chạy mẫu trên mọi distro và không coi tên packages là phổ quát. Một máy dùng `docker.io` của distro, rootless installation, binary tarball, Docker Desktop hoặc package management khác sẽ có danh sách/gốc cập nhật khác.

### Với containers, ghi lại cấu hình quan trọng

```bash
docker inspect CONTAINER \
  --format 'image_id={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
docker inspect CONTAINER \
  --format 'mounts={{json .Mounts}}'
docker inspect CONTAINER \
  --format '{{json .State.Health}}'
```

Một số trường như `.State.Health` không tồn tại nếu image/container không có HEALTHCHECK. Lệnh inspect cũng có thể lộ metadata hoặc environment nhạy cảm khi in toàn bộ JSON; chỉ trích xuất các trường cần thiết.

**Không ghi toàn bộ secrets hoặc output chứa token vào hệ thống ticket công khai.** Inventory nên có owner, asset, release version, fix deadline và bằng chứng vừa đủ.

## 5. Phân loại rủi ro trước khi chọn bản vá

Không phải mọi CVE được trình quét báo cáo đều có cùng mức ưu tiên hoặc cùng hướng xử lý.

Một kế hoạch triage nên xét:

- **Mức độ tác động:** host escape, chiếm quyền daemon, RCE trong service, leo thang quyền, rò rỉ dữ liệu, denial-of-service.
- **Khả năng khai thác thực tế:** có khai thác công khai/đang bị khai thác, yêu cầu xác thực, cần quyền local hay có thể đi từ Internet?
- **Phạm vi phơi nhiễm:** internet-facing ingress, privileged container, shared host, registry/build runner, node production.
- **Package có thực sự được sử dụng?** Package tồn tại trong image không đồng nghĩa code path bị gọi. Đánh giá bằng SBOM, VEX/ảnh hưởng ứng dụng và evidence phù hợp.
- **Bản vá có sẵn?** Package version đã sửa, base image mới, runtime release, distro security backport hay biện pháp giảm thiểu tạm.
- **Rủi ro thay đổi:** kernel reboot, thay đổi daemon/storage driver, ABI/binary compatibility, migration database, khả năng rollback.
- **Mức độ quan trọng nghiệp vụ và SLA/SLO:** số lượng người dùng, dữ liệu, môi trường và khả năng giảm gián đoạn.

### Một ma trận ưu tiên thực hành

| Tình huống | Hướng xử lý thường hợp lý |
| --- | --- |
| Lỗi host/kernel hoặc runtime có khả năng container escape, đang bị khai thác | **Ưu tiên khẩn cấp**, giảm phơi nhiễm, lên lịch maintenance/canary sớm |
| RCE trong package runtime của API public, có fixed version | Nâng dependency/base, test và deploy thay container ngay theo ngưỡng rủi ro |
| Lỗ hổng chỉ nằm trong tool build ở CI nhưng build runner có quyền cao | Không bỏ qua: đánh giá quyền runner, access token, nguồn input và cập nhật builder |
| Package trong stage build không đi vào runtime image | Đánh giá riêng bề mặt build/CI, không tính như runtime finding nếu đã chứng minh không xuất hiện |
| CVE có patch backport từ distro nhưng scanner dựa vào version upstream | Kiểm tra advisory/vendor package revision và evidence trước khi coi còn lỗi |
| Chưa có fix được hỗ trợ | Áp dụng mitigation, hạn chế quyền/network, theo dõi advisory, đặt ngày xem xét lại |
| OS/base image hết hỗ trợ | Lên kế hoạch **chuyển sang dòng còn hỗ trợ**, không chỉ chạy upgrade cùng tag mãi |

**Không đánh đồng “số CVE giảm” với “rủi ro đã giảm đủ”.** Một container đặc quyền chứa một lỗ hổng nghiêm trọng có thể rủi ro hơn một ứng dụng chỉ có các findings ít khả năng khai thác.

## 6. Tổ chức cadence: định kỳ nhưng có đường xử lý khẩn cấp

Một chương trình patch management thực tế có hai vòng:

1. **Chu kỳ thường kỳ:** rà soát advisory, cập nhật base/dependencies, build lại, scan, test và triển khai vào cửa sổ bảo trì có dự báo.
2. **Chu kỳ khẩn:** phát hiện lỗ hổng đang bị khai thác hoặc tác động nghiêm trọng, kích hoạt nhóm xử lý, giảm phơi nhiễm ngay nếu cần, chuẩn bị fix và rollout có kiểm soát.

Ví dụ về **quy định nội bộ minh họa**, không phải SLA pháp lý hay con số bắt buộc:

| Loại thay đổi | Cadence minh họa | Điều kiện thay đổi ưu tiên |
| --- | --- | --- |
| OS packages có bản vá bảo mật | Rà soát hàng tuần, triển khai trong kỳ bảo trì | Host/kernel có khai thác thực tế → khẩn |
| Docker Engine/containerd/runc | Theo advisory/release notes và lịch maintenance | Daemon/runtime escape hoặc bypass isolation → khẩn |
| Docker Desktop dev fleet | Theo chính sách IT và release channel đã duyệt | Lỗ hổng nghiêm trọng tác động máy dev/CI |
| Base image và thư viện ứng dụng | Build/scan thường xuyên theo release, kiểm tra EOL | Fixed critical vulnerability trên service exposed |
| Buildx/BuildKit/Compose/CI runner | Theo release compatibility matrix | Build/release pipeline bị khai thác hoặc supply-chain advisory |
| EOL base OS/language runtime | Kế hoạch migration trước ngày ngừng hỗ trợ | Không còn fix cho rủi ro đang tồn tại |

Mỗi tổ chức cần xác định deadline theo rủi ro của mình. Đừng chuyển ví dụ “hàng tuần” thành cam kết vô điều kiện cho mọi hệ thống.

### Ticket cập nhật nên chứa gì?

```text
Change ID:
Asset/host/service owner:
Environment và failure domain:
CVE/advisory/release note liên quan:
Phiên bản hiện tại / phiên bản mục tiêu:
Image/OS/runtime digest hoặc package revision:
Phạm vi người dùng bị ảnh hưởng:
Data backup và rollback constraints:
Staging test và canary results:
Maintenance window, người trực, go/no-go:
Post-change verification:
Ngày đóng và bằng chứng:
```

Thiếu owner và bằng chứng sau deploy, một lịch patch dễ biến thành danh sách “đã tải về” chứ không phải chương trình giảm rủi ro.

## 7. Cập nhật hệ điều hành host: package và kernel

Với Linux host, cập nhật OS thường gồm bảo trì hệ thống, security packages, kernel, firmware và những thành phần host quan trọng đối với network/storage/container isolation.

### Trước khi cập nhật

1. Ghi **OS version, kernel đang boot, filesystem/storage driver, Docker Engine version**.
2. Đọc security advisories của distro/kernel/vendor và release notes.
3. Xác nhận storage capacity, backup và khả năng restore.
4. Đánh giá host là single node hay thành viên cluster; có đường rút traffic khỏi node không?
5. Kiểm tra tính tương thích giữa kernel mới với overlay filesystem, cgroup, iptables/nftables, network driver và kernel modules.
6. Chốt maintenance window, phương án console/SSH recovery và kỹ sư trực.
7. Kiểm chứng staging hoặc node canary tương đương trước production.

### Ví dụ quan sát gói trên Ubuntu/Debian

```bash
# LỆNH QUAN SÁT, không tự nâng cấp hệ thống:
cat /etc/os-release
uname -r
apt list --upgradable
```

Một quy trình cập nhật **được quản trị viên cấp quyền** có thể dùng package manager theo tài liệu của distro, nhưng không tự chọn lệnh nâng cấp toàn bộ kernel/daemon trên host đang chạy. Cụ thể, `apt update` chỉ cập nhật danh sách package metadata, **không cài** các bản vá. Lệnh cài/nâng cấp phải được lập kế hoạch và kiểm tra dependency/impact.

### Kernel cập nhật khi nào mới có hiệu lực?

Thông thường, cài một kernel package mới **không làm kernel đang chạy thay ngay**. So sánh package được cài với:

```bash
uname -r
```

Sau maintenance reboot được phê duyệt, kiểm tra phiên bản **đang boot** và hoạt động của container, network, volumes, storage. Nếu nền tảng hỗ trợ **kernel live patching**, hãy xác minh bản vá cụ thể có được áp dụng và liệu vẫn cần reboot ở kỳ maintenance hay không.

**Không dùng việc build image mới để “vá” host kernel.** Các Linux containers trên daemon chịu tác động của kernel host.

## 8. Nâng Docker Engine, containerd và runc theo hệ thống package

Docker Engine không chỉ có một executable `docker`. Một bộ cài đặt thường có:

- Docker CLI: gửi yêu cầu từ người dùng.
- `dockerd`: daemon quản lý images, containers, networks, volumes và API.
- `containerd`, `runc` và các runtime/shim: tham gia tạo, quản lý và chạy containers.
- Buildx/BuildKit, Compose plugins: build/deploy workflow, có thể cần cập nhật riêng.
- Storage/image store, network components và daemon configuration tương ứng.

### Đọc release notes và kiểm tra tương thích

Trước khi nâng:

- Kiểm tra OS support, kiến trúc CPU và kernel minimums của phiên bản mục tiêu.
- Xem release notes về **API/version compatibility**, storage/image store, networking, rootless, daemon config và các deprecations.
- Xác nhận bản vá `containerd`/`runc` được cung cấp qua package nào trên **cách cài đặt hiện tại**.
- Xác định CLI và daemon có thể khác phiên bản trong một khoảng chuyển tiếp hay không; không mặc định mọi cặp đều tương thích vô hạn.
- Đối chiếu Buildx/Compose plugin và CI jobs sử dụng các APIs/flags mới.
- Kiểm tra khả năng rollback theo vendor; **downgrade sau khi metadata/storage thay đổi có thể không được hỗ trợ**.

### Ví dụ quy trình **được phê duyệt** trên Ubuntu cài Docker CE từ repo Docker

```bash
# READ-ONLY: xem các phiên bản có sẵn.
apt-cache policy docker-ce docker-ce-cli containerd.io
apt-cache policy docker-buildx-plugin docker-compose-plugin
```

Trong một maintenance window **do quản trị viên điều khiển**, tài liệu Docker Ubuntu mô tả việc nâng cấp theo gói:

```bash
# MINH HỌA BƯỚC THAY ĐỔI HỆ THỐNG; KHÔNG CHẠY TRÊN HOST
# ĐANG PHỤC VỤ TRAFFIC NẾU CHƯA CÓ KẾ HOẠCH VÀ CHẤP THUẬN.
sudo apt update
sudo apt install \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Lệnh trên có thể chọn **phiên bản mới nhất** từ repository cấu hình hiện tại và gây restart/gián đoạn. Với production, có thể cần **pin đúng version package** được duyệt thay vì nâng không giới hạn. Nó không phù hợp nếu máy dùng gói `docker.io` của distro, Docker Desktop, môi trường rootless khác hoặc hình thức cài đặt không dùng APT.

**Không sử dụng lệnh xóa cài đặt, dọn `/var/lib/docker` hay reset image store để “hoàn tất cập nhật”.** Dữ liệu container/volume cần được bảo vệ và giữ nguyên nếu kế hoạch không cho phép xóa.

## 9. Docker daemon restart và `live-restore`: hiểu giới hạn

Cập nhật daemon/host có thể làm gián đoạn quản trị containers hoặc ứng dụng. Docker cung cấp cơ chế **live restore** cho một số trường hợp để giữ containers standalone còn chạy khi daemon không sẵn sàng.

Ví dụ cấu hình daemon:

```json
{
  "live-restore": true
}
```

Đây chỉ là **nội dung cấu hình minh họa**, không phải lời khuyên ghi đè `daemon.json` hiện tại. Một số môi trường cho phép reload daemon configuration; việc bật cơ chế này phải được kiểm tra trước và triển khai theo change management.

### Những giới hạn bắt buộc ghi nhớ

- **Không áp dụng cho mọi loại nâng cấp:** tài liệu Docker giới hạn khả năng live-restore qua upgrade daemon ở những **patch releases tương thích**, không cam kết hoạt động khi nhảy major release.
- **Không cứu được host reboot/kernel reboot:** host dừng thì tiến trình container cũng dừng.
- **Không thay thế scheduler/HA:** container vẫn ở cùng host, không tự chuyển sang máy khác.
- **Daemon config có thay đổi nền tảng:** thay bridge IP, graph/storage driver hoặc những cấu hình quan trọng có thể làm daemon không kết nối lại được tới containers cũ.
- **Log pipe có giới hạn:** nếu daemon vắng mặt lâu và buffer ghi log đầy, app có thể bị chặn khi ghi stdout/stderr.
- **Không giống restart policy:** restart policy xử lý container/process theo chính sách; live-restore là cơ chế liên quan daemon availability, có điều kiện hỗ trợ riêng.
- **Swarm services không dùng live-restore theo cùng cách standalone containers**; điều phối phụ thuộc Swarm control plane.

Vì vậy, câu “đã bật live-restore thì nâng Docker Engine không downtime” là **khẳng định quá mức**. Hãy thử trên staging cùng loại daemon/Engine/storage và thiết kế maintenance plan cho trường hợp không giữ được container.

### Khi host phải reboot

Nếu service có yêu cầu availability, cần **rút traffic, drain, cập nhật từng node**, bảo đảm đủ replicas ở node khác và quan sát readiness. Với Compose trên **một host**, không có multi-host scheduler tự động; maintenance reboot sẽ ảnh hưởng các containers trên host đó.

## 10. Docker Desktop, Windows/macOS và WSL: đừng áp dụng recipe Linux native

Trong môi trường phát triển, Docker Desktop có hệ thống cập nhật của chính nó, bao gồm Desktop application, backend/Engine, các thành phần VM/integration và CLI plugins được đóng gói theo phiên bản.

Các bước hợp lý:

1. Xác định **Docker Desktop version**, host OS version, backend type và context.
2. Đọc Docker Desktop **release notes** và security advisories.
3. Kiểm tra Docker Desktop **Software updates/Check for updates** theo giao diện và policy IT hiện hành.
4. Backup dữ liệu quan trọng/volumes theo cách được hỗ trợ, đóng workloads cần bảo vệ trước khi ứng dụng/backend restart.
5. Cập nhật Desktop theo nguồn phân phối chính thức và yêu cầu quản trị tổ chức.
6. Kiểm tra Linux containers chạy được, port publishing, file sharing, WSL integration, proxy, VPN, certs và Buildx/Compose.
7. Đối chiếu base images của các ứng dụng: Desktop cập nhật **không tự rebuild** mọi image bạn đã tạo.

**Windows host và Linux VM có thể có nhịp cập nhật khác nhau.** Một lỗ hổng trong image Python/Alpine không được sửa chỉ vì Docker Desktop hiển thị bản mới.

### Remote daemon và Docker CLI

Khi CLI trên laptop trỏ đến server từ xa:

```bash
docker context show
docker version
```

Phiên bản **Client** thuộc máy dùng CLI, còn **Server** phản ánh Engine ở daemon endpoint. Đừng nâng cấp Docker Desktop trên laptop rồi kết luận daemon production ở server đã được vá.

Không mở Docker TCP API không xác thực để thực hiện patch automation. Docker daemon có quyền rất cao trên host; ưu tiên phương thức quản trị có xác thực, phân quyền, audit và network restriction.

## 11. Base image: bản vá mới chỉ xuất hiện khi rebuild image ứng dụng

Docker images bất biến ở mức artifact nội dung. Một image ứng dụng đã build từ base image cũ không tự biến đổi khi registry cập nhật tag của base.

Giả sử Dockerfile:

```dockerfile
FROM python:3.13-alpine
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

Khi publisher cập nhật tag `python:3.13-alpine` để chứa các package đã vá, image ứng dụng đang chạy **vẫn dùng các layers của lần build trước** cho tới khi bạn:

1. Pull/lấy base mới theo chính sách.
2. **Rebuild** image ứng dụng.
3. Scan/test image kết quả.
4. Push vào registry với reference/version được quản lý.
5. **Recreate/rollout** containers để dùng image mới.
6. Verify artifact thật đang chạy và quan sát sau triển khai.

### `docker pull` không cập nhật container đang chạy

```bash
docker pull python:3.13-alpine
```

Lệnh trên chỉ cập nhật image reference trong local image store. Nó **không** tự patch filesystem đang chạy của container app, không rebuild image app và không chuyển container cũ sang image ID mới.

Tương tự, `docker compose pull` tải service images nhưng **không tự deploy** container mới. Sau khi đã phê duyệt image, cần `docker compose up -d` hoặc workflow rollout khác để recreate theo image/config mục tiêu.

### Không “vá” production bằng `docker exec apt upgrade`

Việc chạy package manager **bên trong một container đang chạy** sửa writable layer riêng của container, dễ mất khi recreate và không thay artifact gốc trong registry. Nó còn có thể phá tính tái lập, audit và rollback.

Cách duy trì hợp đồng immutable infrastructure là **sửa Dockerfile/dependencies, rebuild, test, phát hành image mới, replace container**. Nếu có biện pháp khẩn tạm trong container, phải được ghi là ngoại lệ có thời hạn và được thay bằng image chính thức sớm; không coi đó là kết quả chuẩn.

## 12. `--pull` và `--no-cache` làm gì, không làm gì?

Docker phân biệt hai loại dữ liệu:

- **Base image cache:** một bản base image đã có trong local store.
- **Build instruction cache:** kết quả trung gian của các bước Dockerfile đã thực thi.

Thử với image lab:

```bash
docker build --pull --no-cache -t patch-lab:candidate .
```

Ý nghĩa:

| Tùy chọn | Tác động chính | Không được bảo đảm |
| --- | --- | --- |
| `--pull` | Kiểm tra/lấy phiên bản base image mới của tag đang tham chiếu | Không pin tag, không tự fix dependencies khác |
| `--no-cache` | Không dùng cache của các build steps theo cơ chế builder | Không bắt buộc base mới, không xóa mọi cache mounts và runtime volumes |
| Kết hợp hai tùy chọn | Rebuild toàn bộ steps với base được kiểm tra mới | Không chứng minh artifact byte-for-byte giống, không có CVE, không deploy |
| `--platform` | Chọn target platform khi build được hỗ trợ | Không kiểm thử thực tế trên mọi nền tảng |
| Pin `FROM ...@sha256:...` | Chọn đúng base artifact đã kiểm chứng | Không tự nhận bản vá nếu digest không được cập nhật |

**Có thể build nhiều lần mà image ID khác nhau vì metadata/timestamp/toolchain dù base digest không thay đổi.** Muốn biết base đã đổi, kiểm tra **digest/base metadata và dependency versions**, không chỉ so image ID của hai build ngẫu nhiên.

### Tag và digest cần quản lý cùng nhau

```dockerfile
# Ví dụ cú pháp, thay bằng digest thực sau khi xác minh:
FROM python:3.13-alpine@sha256:<DIGEST_DA_KIEM_CHUNG>
```

Digest giúp tránh thay đổi ngầm; nhược điểm là **bản vá mới không tự được kéo vào**. Cần automation như dependency update PRs, Docker Scout recommendations hoặc quy trình CI định kỳ để nâng digest có review, scan và test.

Không lấy chuỗi digest trong tài liệu mẫu làm đầu vào build thật. Digest có thể là index đa kiến trúc hoặc platform manifest; phải xác nhận target platforms phù hợp.

## 13. Cập nhật OS packages **bên trong image** đúng cách

Một Dockerfile dùng base Debian/Ubuntu có thể cài thêm packages bằng APT. Để tránh metadata apt cũ được tái sử dụng trong một layer riêng:

```dockerfile
# Minh họa cho image Debian/Ubuntu có apt; không dùng với Alpine.
FROM debian:stable-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Nguyên tắc:

- Kết hợp `apt-get update` và `apt-get install` trong cùng `RUN` khi dùng apt để tránh một lớp install dùng package indexes cũ do cache.
- Xóa apt package lists không cần dùng khi runtime để giảm image size.
- Tối thiểu hóa packages, bỏ compiler/debug tools khỏi runtime khi không cần.
- **Không cố nâng toàn bộ distro một cách mù quáng** trong Dockerfile production; lựa chọn base được hỗ trợ và chính sách package phải có review.
- Cập nhật base OS **không tự nâng** dependency của pip/npm/JAR được ghim ở lockfile.

Một Alpine base dùng `apk`, không dùng `apt-get`; distroless và scratch có thể **không chứa package manager**. Khi đó cách cập nhật chính thường là lấy một **base mới đã vá và rebuild** từ pipeline.

### Tránh “install latest” không kiểm soát

`RUN apk add some-package` hoặc `RUN apt-get install some-package` có thể chọn patch version mới theo thời gian. Điều đó có ích cho security patching nhưng làm kết quả build kém tái lập nếu không khóa repository snapshot/package version.

Lựa chọn giữa **tính mới** và **tính tái lập** không nhất thiết là hai cực đối lập: có thể khóa base và dependencies theo digest/version, rồi nâng chúng **có kế hoạch qua PR và CI**, giữ cả lịch sử thay đổi.

## 14. Base image, application runtime và multi-stage build

Nhiều lỗ hổng đến từ hơn một cấp:

- OS package như `libc`, `openssl`, `zlib`, CA bundle.
- Ngôn ngữ/runtime như Python, Node.js, JRE, .NET.
- Thư viện ứng dụng như npm, pip, Maven, Go modules.
- Build tools/compilers như GCC, Maven plugin hoặc các binary CI.

Một image ứng dụng có thể đã vá OS packages nhưng vẫn dùng thư viện ứng dụng có lỗ hổng; ngược lại lockfile mới không chữa được một CVE ở base OS.

### Multi-stage: quan sát stage nào mang lỗ hổng

```dockerfile
# Ví dụ ý tưởng, không dùng làm Dockerfile production nguyên xi.
FROM golang:1.27 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.23
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Build stage có Go toolchain và các công cụ, runtime stage chỉ có artifact và runtime OS. Việc thay base ở **build stage** và **runtime stage** có tác động khác nhau. Scanner của image runtime không nhất thiết báo mọi package tồn tại trong môi trường builder; nhưng builder vẫn là **bề mặt tấn công của chuỗi cung ứng** và cần cập nhật/hardening.

**Lưu ý:** ví dụ dùng tag ngôn ngữ/distro minh họa; phiên bản có thực, tình trạng hỗ trợ và tương thích với source phải được xác minh khi triển khai. Không giả định mọi binary CGO-disabled chạy được trên mọi kiến trúc/OS chỉ vì Dockerfile build được.

## 15. SBOM, quét lỗ hổng, provenance và chữ ký là bốn loại bằng chứng khác nhau

Một pipeline cập nhật đáng tin cậy nên có những dữ liệu sau:

| Bằng chứng | Trả lời điều gì? | Giới hạn |
| --- | --- | --- |
| **SBOM** | Image có những packages/components nào? | Không tự chứng minh package an toàn hay artifact được build đúng |
| **Vulnerability scan** | Thành phần nào khớp security advisories/CVEs được nhận biết? | Có false positives, advisory lag, fix/backport nuance |
| **Provenance/build attestation** | Image được build từ nguồn, builder và quy trình nào theo dữ liệu được khai báo? | Phải đánh giá độ tin cậy của identity và quy trình build |
| **Signature/verification** | Artifact/digest có được ký bởi danh tính được tin cậy theo policy? | Chữ ký không khẳng định image không lỗi |
| **Runtime inventory** | Containers đang chạy artifact nào? | Không tự xác định tất cả CVEs/khả năng khai thác |
| **Smoke/security tests** | Ứng dụng hoạt động và controls quan trọng còn đúng? | Không thể bảo đảm không còn lỗ hổng chưa biết |

### Công cụ quét: tùy môi trường và quyền

Ví dụ nếu Docker Scout plugin/entitlement được cài và chính sách tổ chức cho phép:

```bash
# Đánh giá image được chọn; yêu cầu Docker Scout phù hợp.
docker scout cves patch-lab:candidate
docker scout recommendations patch-lab:candidate
```

Các công cụ khác như Trivy, Grype/Syft có thể dùng theo policy doanh nghiệp; không mặc định chúng đã được cài.

**Cảnh báo dữ liệu:** công cụ quét cloud/SaaS có thể thu thập và gửi image metadata, bao gồm môi trường/labels hoặc thành phần của image, đến dịch vụ ngoài. Với image nội bộ, kiểm tra data governance, access và retention của công cụ trước khi quét.

### Vulnerability gating có phương pháp

Không nên dùng “mọi CVE ở mức High đều chặn mãi” như một quy tắc thiếu ngữ cảnh. Có thể kết hợp:

1. Chặn findings vượt ngưỡng rủi ro đã duyệt và **có fix khả dụng**.
2. Ưu tiên những lỗi đang được khai thác, đường truy cập internet, host escape và quyền cao.
3. Cho phép **ngoại lệ có owner, thời hạn, mitigation và bằng chứng** khi chưa có fix.
4. Rà soát lại ngoại lệ khi advisory/patch thay đổi.
5. Kiểm tra image thật trong registry **bằng digest** trước deploy.

Tổng số CVEs không phải một thước đo duy nhất cho an toàn.

## 16. Quy trình thay base image theo nhịp phát hành

Một chu kỳ cập nhật image điển hình:

```mermaid
flowchart TD
    A["Advisory / base image update"] --> B["Tạo change ticket + đánh giá mức độ"]
    B --> C["Chọn base tag/digest + dependency changes"]
    C --> D["Build trên CI/builder sạch"]
    D --> E["SBOM + vulnerability/policy + tests"]
    E --> F{"Policy đạt?"}
    F -->|"Không"| G["Sửa hoặc exception có owner"]
    G --> C
    F -->|"Có"| H["Push image + xác minh registry digest"]
    H --> I["Staging smoke/data/security tests"]
    I --> J{"Đủ điều kiện rollout?"}
    J -->|"Không"| K["Rollback candidate / sửa và build lại"]
    K --> C
    J -->|"Có"| L["Canary/rolling deployment theo khả năng nền tảng"]
    L --> M["Xác minh runtime digest, health, SLO"]
```

Quy trình có thể khác giữa Compose single-host và orchestrator. Những bước **registry digest verification**, tests và runtime validation vẫn quan trọng trong cả hai.

### Pin digest và tự động nâng digest không mâu thuẫn

- Digest pinning giúp **biết chính xác build dùng nội dung gì**.
- Automation tạo pull request khi nhà phát hành cập nhật base/tag.
- CI xây image với digest mới, scan/test và tạo artifact mới.
- Release/owner phê duyệt và rollout theo policy.

Nhờ vậy có tính tái lập và **vẫn có đường nhận security fixes** mà không phụ thuộc tag tự trôi một cách khó kiểm soát.

## 17. Staging, canary và rollout: thay đổi nhỏ trước, mở rộng sau

Đối với service quan trọng, không nên cập nhật đồng loạt mọi node/container từ image cũ sang image mới khi chưa có bằng chứng.

### Trước rollout

- Thử image mới trên architecture/OS/kernel tương tự production.
- Kiểm tra port, DNS, TLS, CA, filesystem permissions và read-only rootfs nếu áp dụng.
- Dùng dữ liệu test hoặc bản sao đã được bảo vệ để kiểm tra schema compatibility.
- Xác nhận hệ thống logging/metrics có thể thu nhận lỗi sau upgrade.
- Đảm bảo đủ dung lượng image layers, cache, volume và băng thông pull.
- Tạo backup dữ liệu bền vững và thử restore theo yêu cầu.
- Ghi phiên bản/digest **đang chạy** để rollback khi cần.
- Có tiêu chí go/no-go, thời gian quan sát và người trực.

### Rollout theo failure domain

Với nhiều hosts và ingress/orchestrator được quản lý:

1. Rút một instance/node khỏi luồng nhận request mới.
2. Cho hoàn tất requests đang xử lý khi hỗ trợ.
3. Cập nhật host hoặc triển khai container/image mới.
4. Đợi readiness/smoke tests đạt.
5. Đưa instance trở lại pool, theo dõi error/latency.
6. Lặp lại với phần còn lại; dừng nếu metrics vượt ngưỡng.

**Cần thiết kế thật:** bản thân Docker Compose trên một daemon không tự phân bố workloads qua nhiều hosts hoặc cung cấp đầy đủ rolling update controller. `docker compose up -d` có thể recreate containers, nhưng không cam kết zero downtime cho một service single-host.

### Khi chỉ có một host

Thường cần maintenance window hoặc một cơ chế chuyển tải sang host khác **đã triển khai trước**. Nếu cả API và DB đều chạy trên một host, reboot kernel có thể gây downtime dù ứng dụng có nhiều replicas trên chính host đó.

## 18. Cập nhật bằng Compose: image mới không tự có hiệu lực

Với service trỏ đến image từ registry:

```yaml
services:
  app:
    image: "registry.example.org/team/app@sha256:<RELEASE_DIGEST_DA_DUYET>"
    restart: unless-stopped
```

Đây là **mẫu cú pháp**; thay host/repository/digest bằng giá trị release thật. Không chạy nguyên văn placeholder.

Một workflow minh họa:

```bash
# Quan sát trước thay đổi.
docker compose config
docker compose ps --all
docker compose images

# Sau khi artifact đã được phê duyệt:
docker compose pull app
docker compose up -d --no-build --wait app

# Quan sát sau rollout.
docker compose ps
docker compose logs --tail 100 app
```

**Điều kiện:** lệnh `up --wait` cần phiên bản Compose hỗ trợ; nếu image không có healthcheck, trạng thái running có thể chưa chứng minh readiness nghiệp vụ. Cần smoke tests qua đường truy cập thật.

### `restart` không triển khai base image mới

Lệnh `docker compose restart app` stop/start **container hiện tại**, không thay image ID đã gắn lúc tạo. Nếu bạn sửa Dockerfile hoặc đổi image digest trong Compose, hãy **build/pull image, rồi recreate qua `up`** theo kế hoạch.

### `up --build` và `build --pull --no-cache` khác nhau

Với service có `build:`:

```bash
# Build image mới từ base được cập nhật.
docker compose build --pull --no-cache app

# Deploy từ image vừa build.
docker compose up -d --no-build --wait app
```

Không có nghĩa Compose đã kiểm tra vulnerability/attestation hoặc image được ký. Build, scan, registry verification và deployment là các bước riêng.

**Không dùng `docker compose down -v` để cập nhật image.** Tùy chọn `-v` có thể xóa dữ liệu volumes; cập nhật phần mềm và xóa dữ liệu là hai loại thay đổi khác nhau.

## 19. Backup, migration và rollback phải nằm trong cùng change plan

Một đợt cập nhật có thể tác động đến **schema dữ liệu, filesystem hoặc khả năng quay lại bản cũ**:

| Đối tượng | Cần backup/snapshot gì? | Giới hạn rollback |
| --- | --- | --- |
| Host OS/kernel | Snapshot/backup theo nhà cung cấp, config, boot entry | Downgrade kernel/OS cần quy trình OS, có thể phải reboot |
| Docker Engine/runtime | Daemon config, package inventory và **backup dữ liệu** theo policy | Downgrade có thể không hỗ trợ nếu storage metadata đã thay |
| Image ứng dụng | Digest/image cũ được giữ trong registry, release manifest | Rollback image không rollback schema/data |
| Database/volume | Backup nhất quán, restore test, migration/replication state | Dữ liệu có thể không tương thích với binary cũ |
| CI/build tooling | Builder config, policies, versions và cache strategy | Build cũ có thể phụ thuộc repo/registry không còn tồn tại |
| TLS/secret/config | Versioned config/secret references và quyền | Phải bảo đảm không khôi phục secret đã bị thu hồi hoặc lộ |

### Không coi downgrade là kế hoạch duy nhất

Nếu daemon nâng cấp làm thay đổi metadata nội bộ hoặc storage/image store, việc cài lại package version cũ **không nhất thiết khôi phục được hệ thống**. Recovery có thể phải dùng snapshot host hợp lệ, đưa workload sang node khác hoặc restore dữ liệu vào môi trường hỗ trợ.

Với database, một schema migration không backward-compatible có thể khiến ứng dụng cũ không đọc được dữ liệu. Do đó thay đổi image phải có kế hoạch **expand/contract migration**, compatibility window hoặc bản sao dữ liệu có thể phục hồi.

### Nhớ sự khác nhau giữa persistence và backup

Named volume giúp dữ liệu sống qua việc recreate container trên cùng backend. Nó **không tự bảo vệ** trước lỗi disk/host, ransomware, thao tác `down -v` hoặc migration gây hỏng dữ liệu.

## 20. Lab an toàn: dựng candidate mới, không nâng cấp máy thật

Bài thực hành này chỉ làm việc với **một image thử nghiệm và container ngắn hạn**. Không gọi package upgrade cho Docker host, không sửa `daemon.json`, không restart `dockerd`, không dùng `--privileged`, không mount Docker socket và không xóa volumes của project khác.

**Yêu cầu:** Docker Engine hoặc Docker Desktop đang chạy Linux containers; quyền pull image `alpine:3.23`; một thư mục lab trống; tên image `patch-lab:candidate` chưa được dùng cho công việc khác. Nếu trùng tên, đổi tag **chỉ trong các lệnh lab**. Với remote Docker context, image được build/run trên daemon đã chọn.

### 20.1. Kiểm tra phiên bản đang dùng

```bash
docker context show
docker version
docker buildx version
docker compose version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
```

Ghi lại thông tin phục vụ lab. Không cần quyền root trên host chỉ để đọc những kết quả này nếu tài khoản Docker đã được cấp quyền.

### 20.2. Tạo `probe.sh`

Trong thư mục lab trống, tạo:

```sh
#!/bin/sh
set -eu

printf 'base_os='
cat /etc/alpine-release

printf 'uid='
id -u

printf 'gid='
id -g

test -r /etc/os-release
echo "SMOKE_TEST=PASS"
```

Script chỉ đọc metadata OS và in UID/GID. Không truy cập mạng, không ghi dữ liệu bền vững, không chạy database.

### 20.3. Tạo Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
ARG BASE_IMAGE=alpine:3.23
FROM ${BASE_IMAGE}

COPY probe.sh /usr/local/bin/probe.sh
RUN chmod 0555 /usr/local/bin/probe.sh

USER 10001:10001
ENTRYPOINT ["/bin/sh", "/usr/local/bin/probe.sh"]
```

Ý nghĩa:

- `ARG BASE_IMAGE` cho phép đổi candidate base image có kiểm soát.
- `COPY` chỉ sao chép file `probe.sh`, không kéo toàn bộ thư mục local vào image.
- `USER 10001:10001` dùng numeric UID/GID không đặc quyền.
- `ENTRYPOINT` chạy một phép thử đơn giản; image không có shell server cần expose port.

Không dùng base image `latest` tùy ý khi phát hành thật. Lab dùng tag một dòng được hỗ trợ để dễ minh họa; production nên có digest policy.

### 20.4. Thêm `.dockerignore`

```dockerignore
.git
.env
.env.*
*.log
data/
secrets/
tmp/
```

Mục đích là loại file ngoài ý định khỏi build context, không để secret/log/dev state lọt vào image.

### 20.5. Build candidate với base được kiểm tra mới

```bash
docker build \
  --pull \
  --no-cache \
  --build-arg BASE_IMAGE=alpine:3.23 \
  -t patch-lab:candidate .
```

Quan sát image:

```bash
docker image inspect patch-lab:candidate \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}'

docker history patch-lab:candidate

docker buildx imagetools inspect alpine:3.23
```

`imagetools inspect` hiển thị metadata manifest/index của image trên registry khi có kết nối/khả năng truy cập. Image tag và digest thực tế có thể thay đổi; **ghi nhận digest do registry trả về**, không copy một digest cố định từ ví dụ. `docker history` cho biết các bước image nhưng không phải chứng thực nguồn gốc.

### 20.6. Chạy thử dưới quyền hạn chế

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  patch-lab:candidate
```

Kỳ vọng output mang tính minh họa:

```text
base_os=<phiên bản Alpine đang có trong image>
uid=10001
gid=10001
SMOKE_TEST=PASS
```

Tại sao các tùy chọn này phù hợp lab?

- `--network none`: không cấp đường truy cập network cho smoke test.
- `--read-only`: thử image không cần ghi vào root filesystem.
- `--cap-drop ALL`: bỏ capabilities Linux không cần cho tác vụ đọc file.
- `no-new-privileges`: chặn việc cấp đặc quyền mới qua một số cơ chế thực thi.
- `--rm`: xóa container khi kết thúc, **không xóa image**.

**Không kết luận “an toàn tuyệt đối” chỉ từ việc test này pass.** Đây là smoke test về tương thích với privilege restrictions, không phải quét CVE, fuzzing, kiểm tra kernel hoặc chứng minh runtime không thể bị khai thác.

### 20.7. Tùy chọn: đối chiếu image nền trước/sau bản vá

Nếu nhóm đã có **digest cũ đã được phê duyệt và đang sử dụng** ở môi trường lab, có thể lưu thông tin của nó, rồi so với digest ứng viên mới. Không cần cố tình kéo một image đã biết có lỗ hổng nghiêm trọng chỉ để làm demo.

Các trường cần so:

```text
Base repository/tag:
Old base digest:
Candidate base digest:
OS package differences:
Target platforms (amd64/arm64/...):
Fixed CVEs/advisories:
App smoke/integration results:
Decision: approve / reject / exception
```

Chỉ image ID khác nhau không phải bằng chứng mọi package đã được vá; việc xác minh cần dựa vào base digest, package inventory và security advisories tương ứng.

### 20.8. Cleanup có phạm vi

Sau khi xác minh tag `patch-lab:candidate` thuộc đúng bài lab và không còn container nào dùng nó:

```bash
docker image rm patch-lab:candidate
```

Không chạy `docker system prune -a --volumes`, không dọn builder cache chung và không gỡ base image được ứng dụng khác sử dụng. Docker có thể giữ các layers còn được image khác tham chiếu; đó là behavior bình thường của image store.

## 21. Kiểm chứng sau khi nâng host/daemon ở môi trường staging

Lab trên chỉ kiểm tra image candidate. Nếu thực sự cập nhật host OS hoặc Docker Engine trên môi trường **được phê duyệt**, cần một danh sách kiểm chứng khác:

### Trước bảo trì

```bash
docker context show
docker version
docker info
docker ps -a
docker compose ls
docker system df -v
```

Lưu inventory ở nơi được bảo vệ và xem xét dữ liệu nhạy cảm. Lệnh `docker info` có thể hiển thị cấu hình/đường dẫn của daemon; không công bố nguyên output không kiểm soát.

### Sau bảo trì

```bash
# Trên chính Linux daemon host:
uname -r
cat /etc/os-release

# Từ CLI có context đúng:
docker version
docker info --format 'name={{.Name}} driver={{.Driver}}'
docker compose version
docker buildx version
docker ps --format 'name={{.Names}} image={{.Image}} status={{.Status}}'
```

Ngoài command-level verification, kiểm tra:

- Daemon start/stop containers, network DNS và published ports.
- Pull/build image qua registry, proxy/TLS và CA trust.
- Mounts/volumes, read/write permissions và rootless/user namespaces.
- Healthcheck/readiness, logs và metrics/alerts.
- App business smoke tests qua đúng ingress, bao gồm auth và database.
- Tính nhất quán dữ liệu và kết nối với các dịch vụ phụ thuộc.
- Phiên bản runtime/library patch thực sự được sử dụng.
- Không có lỗi kernel, storage driver, firewall hoặc containerd/runc bất thường.

Nếu sau cập nhật daemon mà `docker version` không kết nối server được, **không tự xóa image store/volumes**. Thu log service và kernel, kiểm tra config/version compatibility rồi dùng runbook phục hồi.

## 22. Phân biệt hai loại rollout cần lịch riêng

| Loại thay đổi | Đối tượng trực tiếp | Có thể cần restart/reboot gì? | Kết quả cần thấy |
| --- | --- | --- | --- |
| **Host OS userspace patch** | Packages trên daemon host | Process sử dụng package có thể phải restart; tùy bản vá | Host package/version đã đổi và process liên quan dùng bản mới |
| **Kernel/security module patch** | Kernel/driver/kernel modules | Thường cần reboot hoặc live patch hợp lệ | Host đang dùng kernel/fix đã xác minh |
| **Docker Engine/containerd/runc patch** | Daemon/runtime | Có thể restart daemon/process liên quan; downtime tùy cấu hình | Daemon version và container lifecycle tests pass |
| **Docker Desktop update** | Desktop app/backend VM/tooling | Có thể restart Desktop/VM; tác động file sharing/network | Desktop + engine/tool versions đúng, dev workloads pass |
| **Base image OS patch** | Image userspace layers | **Rebuild + redeploy/recreate container** | Container image digest và packages đã đổi |
| **Application dependency patch** | Dependency graph/source | Rebuild + redeploy/recreate | Dependency/lockfile versions và tests đạt |
| **CI builder/tooling patch** | Buildx/BuildKit/runner plugins | Có thể recreate builder hoặc job runner | Build output/policies/provenance còn đúng |

Một đợt “patch Tuesday” có thể bao gồm nhiều hàng trong bảng, nhưng **bằng chứng của hàng này không được dùng thay cho hàng khác**.

## 23. Khi có lỗ hổng đang bị khai thác: xử lý khẩn có kỷ luật

Nếu có advisory nghiêm trọng với bằng chứng đang bị khai thác:

1. **Xác định tài sản bị ảnh hưởng thực sự:** host kernel, daemon/runtime, image dependency, registry hay builder? Liệt kê owners.
2. **Giảm phơi nhiễm nếu chưa thể vá ngay:** tắt tính năng dễ bị khai thác, hạn chế ingress/egress, bỏ privileges dư thừa, cô lập runner hoặc node theo quy trình tổ chức.
3. **Xác minh bản vá:** vendor advisory, fixed versions, package revisions và tính tương thích của môi trường mục tiêu.
4. **Ưu tiên node canary/staging** với các test cần thiết, rút ngắn nhưng không bỏ các kiểm tra bảo vệ dữ liệu.
5. **Tổ chức rollout khẩn:** kế hoạch downtime/traffic drain, backup, người trực, phê duyệt change nếu bắt buộc, khả năng rollback.
6. **Ghi nhận runtime evidence:** host/daemon version, image digest, app health, scan kết quả, số máy đã và chưa vá.
7. **Đóng ngoại lệ có thời hạn:** nếu không thể vá một hệ thống, cần mitigation, owner, expiry và giám sát đặc biệt.
8. **Post-incident review:** tìm nguyên nhân chậm phát hiện, chậm rebuild hoặc deployment drift.

Không nên thực hiện một “fix nhanh” không rõ hậu quả như mở Docker daemon TCP không xác thực, thêm `--privileged` cho container hoặc xóa volumes chỉ để updater chạy thành công. Những thay đổi này có thể tăng rủi ro vượt lợi ích của bản vá.

## 24. Troubleshooting thường gặp

```mermaid
flowchart TD
    A["Sau patch vẫn có CVE / runtime lỗi"] --> B{"CVE thuộc lớp nào?"}
    B -->|"Host/kernel"| C["Kiểm tra OS package, booted kernel, advisory"]
    B -->|"Daemon/runtime"| D["Kiểm tra dockerd/containerd/runc package và service"]
    B -->|"Image/dependency"| E["Kiểm tra build inputs, base digest, scan và running image ID"]
    C --> F{"Bản vá đã có hiệu lực?"}
    D --> F
    E --> F
    F -->|"Không"| G["Hoàn tất update/reboot/recreate theo plan"]
    F -->|"Có"| H["Đối chiếu scanner, backport, package path, residual risk"]
    G --> I["Test health/data/security trên staging"]
    H --> I
    I --> J["Ghi bằng chứng/exception hoặc rollback"]
```

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
| --- | --- | --- |
| Host đã `apt upgrade` nhưng scanner image vẫn báo CVE | Host packages khác image userspace | Rebuild image từ base/dependency đã vá, scan artifact mới |
| `docker pull` base xong nhưng app vẫn dùng bản cũ | App image chưa rebuild, container chưa recreate | Dockerfile, image ID/digest của running container |
| `--no-cache` rồi base digest vẫn cũ | Base tag pin digest cũ, không dùng `--pull`, registry chưa có bản mới | Dockerfile `FROM`, registry manifest, advisory |
| Base digest đổi nhưng CVE vẫn còn | Thư viện app/transitive dependency chưa đổi hoặc fix chưa được phát hành | SBOM, package graph, scanner database/advisory |
| Scanner vẫn báo lỗi dù distro đã backport fix | Phiên bản upstream không phản ánh distro revision | Vendor advisory/security tracker và package release |
| `docker version` client mới nhưng daemon cũ | CLI và server ở hai máy/context khác nhau | `docker context show`, Client/Server versions |
| Docker Engine nâng xong không start | Daemon config cũ, dependencies, storage/network compatibility | Logs, release notes, package versions, rollback plan |
| Containers dừng khi nâng daemon | Live-restore không bật/không hỗ trợ tình huống đó | Daemon restart mode, policy, platform support |
| Container còn chạy nhưng logs bị chặn khi daemon lâu không có | Live-restore logging pipe có giới hạn | Daemon recovery/logging behavior; không coi zero downtime |
| Kernel package mới nhưng `uname -r` cũ | Chưa reboot hoặc live patch chưa có hiệu lực | Booted kernel, reboot plan, live patch status |
| Desktop đã cập nhật nhưng volume không thấy | Backend/VM/context hoặc data location đổi | Context, volumes metadata, Docker Desktop recovery/backup |
| Base nâng minor rồi app crash | ABI/runtime, native dependency, CA/path khác | Staging smoke, architecture, package/OS release notes |
| Nâng image nhưng DB schema lỗi | Migration thiếu hoặc không tương thích | Schema version, backup, migration/rollback |
| `docker compose restart` không dùng image mới | Restart container cũ | `docker compose up` sau build/pull theo kế hoạch |
| CI pass nhưng production lỗi | Network/secrets/cgroup/volume/kernel hoặc architecture khác | Runtime contract và staging tương đương |
| Mất kết nối tới registry khi update | Proxy/DNS/TLS/CA/firewall sai | Kiểm tra context, certificate, auth, mirror |
| Package update làm hết disk | Cache/layers mới, filesystem gần đầy | `df -h`/`df -i` trên host; `docker system df -v`; dọn có chọn lọc |
| Rollback image không khôi phục data | Schema/data migration không đảo ngược | Database backup/restore và compatibility policy |
| Scan có findings nhưng image runtime chưa có package | Package chỉ có ở build stage hoặc metadata khác | Scan đúng artifact/platform, SBOM, stage analysis |
| Hai nodes cùng tag nhưng image khác | Mutable tag, pull timing, registry mirror khác | Digest thực ở từng node và release manifest |

### Điều tra không phá dữ liệu

```bash
docker context show
docker version
docker info
docker compose config
docker compose ps --all
docker compose logs --tail 100 app
docker image ls --digests
docker system df -v
```

Các lệnh này chỉ giúp thu thập trạng thái; chọn đúng project/context và lọc secrets trước khi chia sẻ. **Không dùng `docker system prune --volumes` như phản xạ đầu tiên khi nâng cấp lỗi.**

## 25. Mẫu runbook cho một đợt cập nhật có kiểm soát

```text
CHANGE: SECURITY_PATCH_<RELEASE_ID>

1. DISCOVER
   - Host/service owners, OS/kernel/daemon/build tool versions
   - Image base digest, app dependencies, SBOM, running image ID
   - Vulnerability/advisory và mức phơi nhiễm

2. DECIDE
   - Fix target (host / daemon / runtime / base / app)
   - Version/digest đã chọn, support matrix
   - Deadline theo rủi ro và maintenance window
   - Thời gian gián đoạn dự kiến, người phê duyệt, người trực

3. PROTECT
   - Backup + restore test cho dữ liệu quan trọng
   - Giữ release artifact cũ; xác định rollback limitations
   - Xác nhận đủ capacity, network và đường quản trị thay thế

4. BUILD & TEST
   - Clean/reproducible build inputs, base update
   - SBOM/CVE/provenance/signature policy
   - Unit/integration/security tests, staging smoke
   - DB migration/backward compatibility

5. ROLL OUT
   - Canary hoặc maintenance theo failure domains
   - Drain traffic và apply update/recreate
   - Verify host kernel / daemon version / image digest

6. OBSERVE
   - Readiness, error rates, latency, logs, security alerts
   - Data consistency, storage và resource pressure
   - Quyết định go/no-go, rollback theo tiêu chí

7. CLOSE
   - Ghi bằng chứng trạng thái thực, exception có owner/expiry
   - Hẹn kiểm tra lại base/dependencies theo chu kỳ
```

Mẫu này áp dụng được cho quy mô nhỏ với Compose (có phần thủ công) hoặc cluster có automation. **Không có bước “nâng tất cả bất kể tình trạng”**. Đối tượng được vá, phạm vi ảnh hưởng và bằng chứng sau rollout phải rõ ràng.

## 26. Checklist nhanh trước, trong và sau bảo trì

### Trước khi đổi phiên bản

- [ ] Đã xác nhận host/daemon/Compose context **đúng môi trường**.
- [ ] Đã ghi OS/kernel, Engine/containerd/runc và plugins đang dùng.
- [ ] Đã biết image digest/base digest/lockfile và các CVEs liên quan.
- [ ] Đã kiểm tra ngày hết hỗ trợ của OS/base/runtime.
- [ ] Đã đọc advisories/release notes và compatibility/deprecation notes.
- [ ] Đã phân loại dữ liệu: named volumes, bind mounts, external DB, backup.
- [ ] Đã có backup **kiểm tra khôi phục được** khi thay đổi rủi ro.
- [ ] Đã có staging/canary và runbook maintenance/rollback.
- [ ] Đã xác định maintenance owner, thời gian, cảnh báo và người xác nhận.
- [ ] Đã kiểm tra capacity/disk/CPU/RAM/network và kế hoạch traffic drain.

### Trong triển khai

- [ ] Đã cập nhật **đúng lớp** bị ảnh hưởng: host, daemon/runtime, image/dependency.
- [ ] Base/digest và artifact được build từ nguồn đã review.
- [ ] Test/scan/policy đã chạy trên **artifact sẽ triển khai**.
- [ ] Dữ liệu nghiệp vụ không bị xóa khi recreate hoặc upgrade.
- [ ] Containers được recreate khi image/config thực sự đổi.
- [ ] Có cơ chế dừng rollout nếu health/SLO xấu đi.

### Sau triển khai

- [ ] Host đã boot kernel/fix mong đợi hoặc live patch được chứng minh.
- [ ] Docker daemon/runtime/tool version phản ánh bản đã nâng.
- [ ] Running container thực sự tham chiếu image mới đã phê duyệt.
- [ ] Healthcheck, ingress, TLS, DNS, volumes và app smoke tests pass.
- [ ] Scanner/SBOM/advisory xác nhận lỗi mục tiêu đã xử lý hoặc được chấp nhận rủi ro có hồ sơ.
- [ ] Logs/metrics/alerts không phát hiện regression.
- [ ] Change ticket có evidence, owner, date và lịch rà soát tiếp theo.

## 27. Những hiểu nhầm phổ biến

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Update Linux host thì packages trong image cũ tự được vá.” | **Sai** | Host OS và image userspace là hai lớp khác nhau |
| “Đổi base image là đã patch kernel.” | **Sai** | Linux containers dùng kernel host |
| “Pull image mới là container đang chạy tự nâng version.” | **Sai** | Phải recreate/rollout |
| “`docker compose restart` triển khai image mới.” | **Sai** | Restart container cũ, không đổi image ID |
| “`docker build --no-cache` luôn kéo base mới nhất.” | **Sai** | Cần `--pull` nếu dùng mutable base tag |
| “`--pull --no-cache` đảm bảo image byte-for-byte reproducible.” | **Sai** | Còn tag/dependencies/platform/timestamp/toolchain |
| “Pin digest là sẽ tự nhận security updates.” | **Sai** | Digest không đổi, phải nâng có kiểm soát |
| “Digest xác minh được nghĩa image sạch và được tin cậy.” | **Sai** | Digest chỉ xác định nội dung; cần trust/provenance/policy |
| “CVE High luôn đồng nghĩa có thể khai thác trực tiếp.” | **Sai** | Cần đánh giá context, reachability, fixed version, backport |
| “Không có CVE scan result nghĩa không có lỗ hổng.” | **Sai** | Có giới hạn tri thức/phạm vi scanner |
| “Bật `live-restore` thì mọi nâng cấp Docker không downtime.” | **Sai** | Có giới hạn release/config/logging, không bảo vệ reboot host |
| “Cập nhật Docker Desktop vá mọi Linux image trong máy.” | **Sai** | Image phải rebuild riêng |
| “Cập nhật Docker CLI là cập nhật remote daemon.” | **Sai** | CLI và daemon có thể ở hai máy |
| “Chạy `apt upgrade` trong running container là patch bền vững.” | **Sai** | Chỉ sửa writable layer riêng, mất tính tái lập |
| “Đã có named volume thì không cần backup trước upgrade.” | **Sai** | Volume không bảo vệ khỏi lỗi host/data/migration |
| “Rollback container cũng rollback database schema.” | **Sai** | Dữ liệu có vòng đời riêng |
| “Có ba replicas cùng host thì có HA khi reboot host.” | **Sai** | Cùng failure domain |
| “Một lệnh package update thành công là đã hoàn tất change.” | **Sai** | Cần running version, health, security và data verification |
| “Build stage không nằm trong runtime image nên không cần vá.” | **Sai** | Build pipeline vẫn là bề mặt supply chain |
| “Lệnh prune là bước bắt buộc khi update Docker Engine.” | **Sai** | Có thể phá dữ liệu/images cần giữ |

## 28. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Xác định lớp.** Linux host có kernel CVE nghiêm trọng; ứng dụng dùng `alpine:3.23` mới nhất. Vì sao base image mới không đủ để kết luận lỗ hổng đã được sửa?

**Bài 2 – Image cũ.** Distro của host đã cập nhật OpenSSL, nhưng scan image API vẫn phát hiện OpenSSL có CVE. Bạn sẽ kiểm tra và cập nhật ở đâu?

**Bài 3 – CLI/daemon.** `docker version` hiển thị Client 29.x nhưng Server 28.x qua remote context. Có thể khẳng định daemon đã nâng lên 29.x không? Cần xem thêm điều gì?

**Bài 4 – Mutable tag.** `FROM python:3.13-alpine` được build hai lần cách nhau một tháng với `--pull --no-cache`. Image IDs khác nhau. Liệt kê ít nhất bốn nguyên nhân có thể và cách thu bằng chứng.

**Bài 5 – Digest pinning.** Team pin base bằng digest để bảo đảm tái lập nhưng suốt một năm không đổi digest. Rủi ro gì xảy ra? Hãy đề xuất một quy trình nhận bản vá mà vẫn review được thay đổi.

**Bài 6 – Docker daemon maintenance.** Production chạy Compose trên một Linux host; admin dự định nâng Engine và reboot kernel ngay giữa giờ cao điểm. Vì sao `live-restore` không phải giải pháp đủ? Cần tổ chức thế nào?

**Bài 7 – Application vulnerability.** Trình quét báo CVE trong dependency pip; `docker build --pull --no-cache` xong vẫn còn. Bạn sẽ kiểm tra điều gì trong lockfile và dependency graph?

**Bài 8 – Backport.** Scanner so package version upstream rồi báo CVE, nhưng distro advisory nói bản package đã được backport fix. Làm sao phân biệt false positive với rủi ro chưa xử lý?

**Bài 9 – Docker Desktop.** Người dùng Windows đã cập nhật Docker Desktop. Có thể tuyên bố containers Node đang dùng image cũ đã được vá dependency không? Vì sao?

**Bài 10 – Image deploy.** CI đã đẩy image có digest mới lên registry nhưng `docker compose restart api` trên server vẫn chạy image ID cũ. Lệnh/kiểm tra nào cần dùng?

**Bài 11 – Data/rollback.** App mới có DB migration chỉ hỗ trợ schema mới. Vì sao rollback image về digest cũ có thể không khôi phục service?

**Bài 12 – Risk priority.** Một lỗ hổng container escape trên shared host đang có exploit và một CVE thư viện chỉ trong build stage không thể truy cập network. Bạn ưu tiên điều gì và dựa trên bằng chứng nào?

**Bài 13 – Lab.** Lệnh `docker run --network none --read-only --cap-drop ALL --security-opt no-new-privileges ...` trả `SMOKE_TEST=PASS`. Điều này chứng minh gì? Không chứng minh gì?

**Bài 14 – Multi-host.** Dịch vụ có ba replicas trong Compose nhưng tất cả trên một node. Nếu phải reboot node để vá kernel, có thể cam kết không downtime không? Phương án kiến trúc nào cần thêm?

**Bài 15 – Quy trình.** Một đội đóng ticket ngay khi `apt install docker-ce` thành công. Hãy liệt kê tối thiểu sáu bằng chứng nên kiểm tra trước khi đóng.

**Bài 16 – Emergency patch.** Lỗ hổng OS runtime chưa có fix, nhưng service đang internet-facing. Nêu các biện pháp giảm phơi nhiễm và cách quản lý ngoại lệ tạm thời.

### Đáp án định hướng

1. CVE thuộc host kernel mà Linux container dùng chung. Phải cập nhật/fix kernel host, xác minh booted kernel/live patch và kiểm tra vận hành.
2. Kiểm tra SBOM/package và Dockerfile base image của API; rebuild base/app từ bản đã vá, scan lại và recreate containers.
3. Không. Client và Server độc lập; kiểm tra Docker context, daemon/server version, package origin và host được quản lý.
4. Mutable base tag/digest, dependency repo, build args, timestamp/toolchain, architecture hoặc builder khác. Ghi base manifest digest, lockfiles, platform và build provenance.
5. Pinned base không nhận fix mới. Dùng dependency update PR, security advisories/Scout, CI rebuild/scan/test và rollout digest mới.
6. Live-restore không bảo vệ kernel reboot, không bảo đảm qua mọi loại daemon upgrades. Cần maintenance, backup, traffic drain/host redundancy, compatibility test và recovery plan.
7. Pip lockfile có thể giữ vulnerable version; upgrade dependency và transitive graph, rebuild/test/scan, đối chiếu khả năng import/runtime.
8. Đọc distro security tracker/package revision và advisory fixed version, xác nhận scanner có nhận diện backport không, ghi evidence/exception đúng.
9. Không. Desktop update khác với immutable application images; phải cập nhật Node/base/dependencies, rebuild/redeploy và xác minh.
10. Pull/kiểm chứng registry digest, cập nhật Compose reference nếu cần, dùng `docker compose up -d` để recreate; inspect image ID/digest đang chạy.
11. Binary cũ có thể không tương thích schema mới; rollback cần kế hoạch migration backward-compatible hoặc restore data phù hợp.
12. Ưu tiên host escape có bằng chứng khai thác, mức phơi nhiễm và tác động lớn; build-stage finding vẫn cần đánh giá quyền/chuỗi cung ứng nhưng scope khác.
13. Chứng minh image chạy được với những runtime restrictions trong phép thử đơn giản, không chứng minh mọi CVE đã sửa, app production đúng hoặc kernel an toàn.
14. Không; cả ba cùng mất khi reboot. Cần replicas trên failure domains khác, ingress/load balancing và data strategy phù hợp.
15. Xác minh daemon đang chạy đúng version, kernel/OS fix nếu liên quan, container image version, health/ports/storage, logs, smoke tests, security scan và backup/rollback.
16. Hạn chế ingress/egress, tắt feature, giảm quyền, cô lập workload, giám sát; exception có owner, deadline, mitigation và rà soát khi có fix.

## Tài liệu tham khảo

- [Docker Docs – Building best practices](https://docs.docker.com/build/building/best-practices/): rebuild thường xuyên, `--pull`, `--no-cache` và pin base digest.
- [Docker Docs – Install/upgrade Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/): nguồn packages và quy trình nâng Engine theo repo được hỗ trợ.
- [Docker Docs – Live restore](https://docs.docker.com/engine/daemon/live-restore/): điều kiện, giới hạn khi nâng daemon, logging và Swarm.
- [Docker Docs – Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): phân biệt restart policy và live restore.
- [Docker Docs – Docker Desktop release notes](https://docs.docker.com/desktop/release-notes/): thay đổi và security fixes theo Desktop releases.
- [Docker Docs – Docker Desktop settings and maintenance](https://docs.docker.com/desktop/settings-and-maintenance/settings/): cập nhật Desktop qua giao diện/cấu hình.
- [Docker Docs – Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): triển khai image/config và xem containers.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): SBOM, CVE evaluation, base image recommendations và policy.
- [Docker Docs – Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): giảm đặc quyền daemon/containers và giới hạn hỗ trợ.
- [Docker Docs – Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): build context, dependency, multi-stage và image tối giản.

## Kết luận

**Cập nhật an toàn cho Docker là một chương trình thay đổi liên tục, không phải một lệnh nâng cấp.** Host OS/kernel, Docker Engine/containerd/runc, Desktop/BuildKit/Compose, base image và thư viện ứng dụng có vòng đời khác nhau. Bản vá chỉ có hiệu lực khi đúng thành phần đã thay, daemon/kernel hoặc container thật sự dùng phiên bản mới và ứng dụng vẫn đạt yêu cầu về sức khỏe, bảo mật và tính nhất quán dữ liệu.

Cần tổ chức inventory, vulnerability triage theo rủi ro, lịch thường kỳ và kênh vá khẩn; sau đó build từ đầu vào được kiểm soát, pin và nâng base digests qua quy trình review, scan/SBOM/test, staging/canary, rollout theo failure domain và kiểm chứng trạng thái runtime. Đặc biệt, **`--pull` không tự sửa container**, **`--no-cache` không vá kernel**, **`live-restore` không bảo đảm qua reboot**, và **rollback image không đồng nghĩa rollback dữ liệu**.

Khi mỗi change có owner, thời hạn, phiên bản mục tiêu, dữ liệu được bảo vệ, kế hoạch gián đoạn/khôi phục và bằng chứng sau triển khai, bạn có thể rút ngắn thời gian phơi nhiễm lỗ hổng mà vẫn kiểm soát chất lượng dịch vụ và an toàn chuỗi cung ứng.
