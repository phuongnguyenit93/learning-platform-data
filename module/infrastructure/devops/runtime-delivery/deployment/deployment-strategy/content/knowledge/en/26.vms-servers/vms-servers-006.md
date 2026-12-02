# Phân biệt thay thế toàn bộ máy với cập nhật ứng dụng tại chỗ

## 1. Hai cách đưa phiên bản mới lên máy chủ

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Với hệ thống chạy trên máy ảo (VM) hoặc máy chủ, một bản phát hành có thể được triển khai theo hai cách lớn:

- **Thay thế toàn bộ máy (machine replacement):** tạo máy mới từ image đã chuẩn bị, cài sẵn phiên bản ứng dụng và cấu hình nền tảng; đưa máy mới vào phục vụ rồi loại máy cũ khỏi pool.
- **Cập nhật ứng dụng tại chỗ (in-place application update):** giữ nguyên VM/host đang chạy, cập nhật package hoặc binary của ứng dụng, cấu hình cần thiết và restart/reload service trên chính máy đó.

Hai cách có thể cùng tạo ra phiên bản ứng dụng mới nhưng thay đổi khác nhau ở đơn vị triển khai. Machine replacement thay cả đơn vị compute và runtime environment. In-place update chỉ thay thành phần ứng dụng trên máy hiện hữu, giữ lại OS, VM identity, disk và phần lớn trạng thái máy.

Ví dụ, thay vì SSH vào 20 VM để cài package mới, nhóm vận hành có thể build một VM image chứa package đó, tạo 20 VM mới từ image và thay dần pool cũ. Ngược lại, nhóm có thể dùng Ansible, Systems Manager hoặc agent quản lý cấu hình để cập nhật package trên 20 VM đang chạy mà không thay VM.

Không có cách nào luôn tốt hơn. Machine replacement giúp môi trường nhất quán, dễ tái tạo và giảm drift tích lũy, nhưng cần thời gian và capacity để tạo máy mới. In-place update tận dụng máy hiện có, có thể tiết kiệm tài nguyên và nhanh với thay đổi nhỏ, nhưng dễ gặp trạng thái máy không đồng nhất, package conflict hoặc lỗi do cập nhật dở dang.

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa machine replacement và in-place application update.
2. Phân biệt thay ứng dụng với thay OS image hoặc patch OS.
3. Thiết kế image bất biến và quy trình tạo VM mới.
4. Cập nhật package/application an toàn trên máy đang phục vụ.
5. Chọn rolling replacement, blue-green hoặc in-place batch update.
6. Quản lý health check, load balancer draining và capacity.
7. Bảo đảm tương thích dữ liệu, session, disk và network identity.
8. Chọn phương án rollback phù hợp với từng cách triển khai.
9. So sánh downtime, tài nguyên, độ phức tạp và rủi ro vận hành.

## 2. Khái niệm và ranh giới của hai phương pháp

### 2.1. Thay thế toàn bộ máy

Machine replacement tạo một VM/instance mới từ một image hoặc template đã được version hóa. Image thường bao gồm:

- Hệ điều hành và bản vá đã được phê duyệt.
- Runtime và system packages.
- Agent giám sát, bảo mật và quản lý cấu hình.
- Binary/package của ứng dụng.
- Cấu hình nền tảng không chứa secret.
- Startup scripts hoặc systemd service definitions.
- Metadata và version information.

Quy trình điển hình:

1. Build image mới từ base image đã được kiểm tra.
2. Chạy test và scan image.
3. Tạo VM mới từ image.
4. Bootstrap các cấu hình theo môi trường và lấy secret từ secret manager.
5. Chờ ứng dụng startup, warm-up và health check.
6. Đăng ký VM mới với load balancer hoặc service discovery.
7. Chuyển traffic theo batch hoặc weight.
8. Drain VM cũ.
9. Xóa hoặc giữ VM cũ trong rollback window.

Máy cũ được giữ nguyên trong thời gian overlap nếu chiến lược yêu cầu. Khi VM mới đã phục vụ ổn định, máy cũ mới được terminate.

### 2.2. Cập nhật ứng dụng tại chỗ

In-place application update thay đổi phần mềm trên máy đang tồn tại. VM/host giữ lại:

- Instance identity hoặc hostname.
- OS và kernel hiện tại.
- Disk/volume đang gắn.
- Network interface và phần lớn network identity.
- Agent nền tảng và cấu hình máy hiện hữu.
- Một số cache hoặc dữ liệu cục bộ.

Quy trình điển hình:

1. Chọn batch máy cần cập nhật.
2. Kiểm tra health và capacity còn lại.
3. Drain máy khỏi load balancer.
4. Tải package/binary mới và xác minh checksum/signature.
5. Cài đặt vào đường dẫn hoặc release directory mới.
6. Cập nhật symlink/config/service definition.
7. Restart hoặc reload ứng dụng.
8. Chờ health check và smoke test.
9. Đưa máy trở lại pool.
10. Tiếp tục batch tiếp theo.

Nếu package manager hoặc script cài đặt thay đổi trực tiếp binary đang chạy, cần có cơ chế phục hồi khi cài đặt dở dang. Mô hình release directory và atomic symlink switch thường giúp chuyển phiên bản ứng dụng rõ ràng hơn.

### 2.3. Không nhầm cập nhật ứng dụng với cập nhật OS

Cập nhật ứng dụng tại chỗ không đồng nghĩa cập nhật OS tại chỗ.

| Thay đổi | Ví dụ | Đơn vị thay đổi |
|---|---|---|
| In-place application update | Cài orders-api 2.4 lên VM hiện tại | Application package/process |
| In-place OS patch | Cập nhật kernel hoặc OpenSSL trên VM hiện tại | OS/package nền |
| Machine replacement | Tạo VM mới từ image chứa OS và app đã chuẩn hóa | Toàn bộ VM/instance |
| Container replacement | Tạo container mới từ image mới | Container runtime unit |

OS patch có thể cần reboot, ảnh hưởng kernel, driver hoặc thư viện dùng chung. Vì vậy, ngay cả khi chỉ định cập nhật ứng dụng, người vận hành vẫn phải biết package đó có kéo theo OS dependency hoặc yêu cầu reboot hay không.

## 3. So sánh nhanh

| Tiêu chí | Thay thế toàn bộ máy | Cập nhật ứng dụng tại chỗ |
|---|---|---|
| Đơn vị thay đổi | VM/instance mới | Package/process trên VM hiện tại |
| OS baseline | Có thể thay bằng image đã chuẩn hóa | Thường giữ nguyên |
| Tài nguyên tạm thời | Cần chạy máy cũ và mới cùng lúc | Thường dùng máy hiện có |
| Tính đồng nhất | Cao nếu image được build cùng pipeline | Có thể khác nhau do lịch sử từng máy |
| Tốc độ một máy | Chậm hơn do provisioning và bootstrap | Thường nhanh hơn nếu package nhỏ |
| Rollback | Chuyển traffic về máy cũ hoặc tạo lại image cũ | Cài lại package cũ hoặc chuyển release symlink |
| Rủi ro drift | Giảm khi thay máy theo image chuẩn | Tăng nếu quản lý package/config không chặt |
| Trạng thái máy | Mới, ít lịch sử tích lũy | Giữ cache, file và cấu hình cũ |
| Phù hợp | Fleet stateless, autoscaling, image-based ops | Máy có thời gian provision dài hoặc cần giữ identity |
| Yêu cầu | Image pipeline, capacity, bootstrap, network registration | Package management, orchestration, rollback tại host |

Machine replacement thường ưu tiên khả năng tái tạo và chuẩn hóa. In-place update thường ưu tiên tốc độ cập nhật trên fleet đang tồn tại và tránh chi phí tạo máy mới.

## 4. Machine replacement: tạo máy mới từ image đã chuẩn hóa

### 4.1. Golden image và immutable infrastructure

Golden image là image nền đã được tổ chức kiểm tra và phê duyệt. Nó có thể chứa OS, package nền, agent, runtime và ứng dụng. Một image tốt cần có:

- Base image được xác định bằng version hoặc digest.
- Danh sách package có version cố định.
- Security patch baseline.
- Không chứa credential hoặc secret dài hạn.
- Startup service và health endpoint.
- Logging/monitoring agent.
- Metadata ghi build ID, source commit và image version.
- Scan và test trước khi publish.

Immutable infrastructure là cách vận hành trong đó máy đã tạo không được sửa tùy tiện để trở thành một cấu hình khác. Khi cần thay đổi, build image mới và thay máy bằng instance mới. Việc sửa chữa khẩn cấp trực tiếp trên VM có thể cần thiết, nhưng phải được ghi nhận và đưa thay đổi trở lại image pipeline để tránh drift.

### 4.2. Quy trình tạo image

Một pipeline image có thể gồm:

~~~mermaid
flowchart TD
    A["Approved base image"] --> B["Install OS packages and runtime"]
    B --> C["Install application artifact"]
    C --> D["Apply hardening and agents"]
    D --> E["Run image tests and vulnerability scan"]
    E --> F{"All image gates pass?"}
    F -->|No| X["Reject image"]
    F -->|Yes| G["Publish immutable image version"]
    G --> H["Create replacement instances"]
    H --> I["Bootstrap environment-specific config"]
    I --> J["Health and smoke checks"]
    J --> K["Register and shift traffic"]
    K --> L["Drain and retire old instances"]
~~~

Image pipeline nên build artifact có thể tái lập. Nếu cùng source và build inputs nhưng image thay đổi không giải thích được, cần xác định nguyên nhân trước khi promote.

### 4.3. Không bake secret vào image

Image có thể được dùng ở nhiều environment và có thời hạn lưu lâu. Không đưa private key, database password, API token hoặc credential môi trường vào image.

Khi instance khởi động:

- Xác thực bằng instance role hoặc workload identity.
- Lấy secret từ secret manager.
- Nạp config theo environment.
- Ghi lại config version/reference.
- Không in secret vào startup log.

Nếu image bị chia sẻ hoặc lưu trong registry, secret bake-in làm tăng phạm vi rò rỉ và khiến việc rotation khó khăn.

### 4.4. Bootstrap phải idempotent

Bootstrap script có thể chạy lại khi VM khởi động hoặc khi provisioning retry. Nó cần:

- Kiểm tra trạng thái trước khi tạo tài nguyên.
- Không tạo user, file hoặc service trùng lặp.
- Có timeout và log theo từng bước.
- Không chạy migration destructive.
- Không tải artifact mutable không được xác minh.
- Phân loại lỗi retryable và non-retryable.

Bootstrap kéo dài hoặc phụ thuộc vào network ngoài có thể làm instance launch chậm. Các package nền ổn định nên được bake vào image; config và secret thay đổi theo môi trường nên được inject lúc boot.

## 5. Rolling replacement trên fleet VM

### 5.1. Cách hoạt động

Rolling replacement thay một phần instance cũ bằng instance mới trong từng batch. Fleet vẫn duy trì capacity trong lúc chuyển đổi.

Ví dụ fleet có 12 VM:

1. Tạo 2 VM mới.
2. Chờ health và backend registration.
3. Chuyển traffic tới 2 VM mới.
4. Drain 2 VM cũ.
5. Terminate 2 VM cũ.
6. Lặp lại cho batch tiếp theo.

Số máy thay mỗi batch phụ thuộc capacity, startup duration, mức tải và khả năng phục hồi.

### 5.2. Instance refresh và autoscaling group

Nhiều cloud provider hỗ trợ cập nhật fleet theo launch template hoặc instance configuration mới. Instance refresh có thể thay instance theo tỷ lệ, kiểm tra health và giữ giới hạn số instance unavailable.

Các khái niệm cần cấu hình:

- Desired capacity.
- Minimum healthy percentage.
- Maximum healthy percentage hoặc surge capacity.
- Warm-up time.
- Health check type.
- Skip matching hoặc chỉ thay instance cũ hơn một version.
- Rollback policy nếu refresh fail.
- Checkpoint và bake time giữa các batch.

Tên trường và hành vi cụ thể phụ thuộc cloud provider. Cần đọc đúng contract của nền tảng đang dùng; không áp dụng một con số chung cho mọi autoscaling group.

### 5.3. Tính capacity khi thay máy

Giả sử service cần 10 VM để phục vụ peak traffic. Khi thay thế, nếu chỉ có 10 VM và dừng 2 máy cũ trước khi tạo máy mới, capacity có thể giảm xuống 8. Nếu tải peak đã sử dụng 85% capacity, việc mất 20% fleet có thể gây quá tải.

Cần tính:

- Capacity cần thiết cho peak traffic.
- Số VM cũ và mới cùng chạy.
- Startup và warm-up duration.
- Node/instance quota và subnet IP.
- Load balancer target quota.
- Database connection tăng khi VM mới khởi động.
- Autoscaler reaction time.
- Headroom cho zone/node failure.

### 5.4. Checkpoint và bake time

Checkpoint cho phép quan sát fleet sau mỗi batch trước khi tiếp tục. Bake time là khoảng thời gian quan sát instance mới sau khi chuyển traffic.

Một batch không nên được xem là thành công chỉ vì VM boot được. Cần kiểm tra:

- Instance health.
- Application health.
- Request success và latency.
- Dependency load.
- Business metric.
- Log/trace có lỗi mới.
- Instance mới có giữ ổn định sau khi nhận traffic.

Nếu gate fail, dừng batch tiếp theo và chọn rollback hoặc forward fix.

## 6. Blue-Green với hai fleet máy chủ

Blue-Green trên VM duy trì hai nhóm máy độc lập:

- Blue: fleet đang phục vụ.
- Green: fleet được tạo từ image mới.

Green được tạo, bootstrap và kiểm tra trước khi nhận traffic. Sau khi health và smoke test đạt, router chuyển traffic sang Green. Blue được giữ trong rollback window.

### 6.1. Luồng triển khai

1. Xác nhận Blue khỏe và đủ capacity.
2. Build/publish image Green.
3. Tạo fleet Green song song.
4. Nạp config và secret theo environment.
5. Chạy warm-up và synthetic tests.
6. Đăng ký Green với load balancer ở weight 0 hoặc phạm vi test.
7. Chuyển một phần traffic nếu policy cho phép.
8. Cutover traffic.
9. Quan sát stability window.
10. Giữ Blue cho rollback.
11. Dọn Blue sau khi release closure gate đạt.

### 6.2. Lợi ích và chi phí

Lợi ích:

- Có thể chuyển traffic nhanh về Blue.
- Tách biệt rõ hai image/fleet.
- Dễ xác minh artifact và cấu hình.
- Có thể chạy synthetic test trên Green trước cutover.
- Giữ được môi trường cũ để điều tra.

Chi phí:

- Cần capacity gần gấp đôi trong giai đoạn overlap.
- Cần quản lý hai pool và hai bộ health.
- Database/session/cache phải tương thích khi hai version cùng tồn tại.
- Cần đồng bộ config, secret và route policy.
- Có thể tốn chi phí giữ Blue trong rollback window.

Blue-Green phù hợp khi yêu cầu cutover nhanh và hệ thống có thể duy trì hai fleet song song.

## 7. In-place application update: cập nhật package trên máy đang chạy

### 7.1. Quản lý release directory

Một cách triển khai an toàn là cài mỗi phiên bản vào một thư mục riêng:

~~~text
/opt/orders-api/
  releases/
    2.3.0/
    2.4.0/
  current -> releases/2.4.0/
  shared/
    logs/
    uploads/
~~~

Quy trình:

1. Tải artifact phiên bản mới.
2. Kiểm tra chữ ký/checksum.
3. Giải nén vào release directory mới.
4. Nạp hoặc kiểm tra config tương thích.
5. Chạy validation hoặc self-test.
6. Drain host khỏi load balancer.
7. Chuyển symlink current sang release mới bằng thao tác atomic phù hợp hệ thống file.
8. Restart/reload service.
9. Chờ health và smoke test.
10. Đưa host trở lại pool.
11. Giữ release directory cũ trong rollback window.

Không ghi đè từng file binary đang được process sử dụng nếu có thể tránh. Cài vào directory riêng giúp nếu bước cài đặt lỗi, release đang chạy vẫn có thể tiếp tục cho tới lúc chuyển phiên bản.

### 7.2. Ví dụ systemd service

~~~ini
[Unit]
Description=Orders API
After=network-online.target
Wants=network-online.target

[Service]
User=orders
Group=orders
WorkingDirectory=/opt/orders-api/current
ExecStart=/opt/orders-api/current/bin/orders-api
Restart=on-failure
RestartSec=3
EnvironmentFile=/etc/orders-api/runtime.env

[Install]
WantedBy=multi-user.target
~~~

Service dùng symlink current để trỏ tới release active. Khi đổi phiên bản, có thể restart service để process mới dùng binary mới. Cấu hình cụ thể cần phù hợp với runtime và cách quản lý secret của tổ chức.

### 7.3. Cập nhật bằng package manager

Nếu ứng dụng được đóng gói thành RPM/DEB hoặc package tương tự:

- Kiểm tra repository và signing key.
- Pin version package.
- Xác minh dependency và conflict.
- Tải package trước khi drain nếu có thể.
- Cài đặt theo batch.
- Kiểm tra post-install script.
- Restart service theo kế hoạch.
- Kiểm tra package version thực tế sau update.

Package manager có thể chạy script trong lúc cài đặt. Script cần idempotent, có timeout và không phá trạng thái cũ trước khi package mới sẵn sàng.

### 7.4. Cập nhật qua configuration management

Ansible, Puppet, Chef, Salt hoặc công cụ tương đương có thể điều phối update trên fleet.

Ví dụ Ansible rút gọn:

~~~yaml
- name: Update orders-api package
  hosts: orders_api
  serial: 2
  become: true
  tasks:
    - name: Drain host from load balancer
      ansible.builtin.command:
        cmd: /usr/local/bin/lb-drain orders-api
      changed_when: true

    - name: Install approved application version
      ansible.builtin.package:
        name: orders-api
        state: present
        version: "2.4.0"

    - name: Restart application
      ansible.builtin.service:
        name: orders-api
        state: restarted

    - name: Wait for application health
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/readyz
        status_code: 200

    - name: Return host to load balancer
      ansible.builtin.command:
        cmd: /usr/local/bin/lb-enable orders-api
      changed_when: true
~~~

Đây là ví dụ khái niệm; module package và tham số version phụ thuộc OS và repository. Trong production, drain/enable nên dùng API hoặc module chuyên biệt có idempotency, không phụ thuộc vào shell command không kiểm soát. Cần có block/rescue để tránh host bị drain vĩnh viễn nếu một bước update thất bại.

### 7.5. Batch size và serial update

Không cập nhật tất cả host cùng lúc. Dùng batch để giới hạn blast radius:

- Một host cho dịch vụ critical hoặc ít replica.
- Hai tới ba host cho fleet nhỏ, tùy capacity.
- Tỷ lệ phần trăm cho fleet lớn.
- Dừng giữa batch để quan sát.
- Không bắt đầu batch mới nếu batch trước chưa qua health gate.

Batch size phải dựa trên capacity còn lại, không chỉ số lượng host.

## 8. Health check, draining và chuyển traffic

Machine replacement và in-place update đều cần kiểm soát traffic.

### 8.1. Health nhiều tầng

Cần phân biệt:

- Instance health: VM/host có hoạt động và network reachability không?
- OS health: disk, memory, CPU, filesystem và service manager có ổn không?
- Application health: process và endpoint có thể phục vụ không?
- Backend health: load balancer có đánh target healthy không?
- Business health: request nghiệp vụ có thành công không?

Một VM boot thành công không có nghĩa ứng dụng đã sẵn sàng. Một endpoint trả 200 cũng không chứng minh business flow đúng.

### 8.2. Drain trước khi cập nhật tại chỗ

Với in-place update, cần drain host khỏi load balancer trước khi restart application. Quy trình nên:

1. Ngừng phân phối request mới.
2. Chờ load balancer/gateway cập nhật.
3. Chờ request đang chạy hoàn tất.
4. Xử lý WebSocket/gRPC/HTTP2 connection dài.
5. Xác nhận active request count về mức an toàn.
6. Cài package và restart.
7. Chạy health/smoke test.
8. Enable host trở lại.

Nếu restart trước khi drain, request đang chạy có thể bị reset hoặc trả lỗi.

### 8.3. Drain khi thay máy

Với machine replacement:

- Đăng ký instance mới.
- Chờ target healthy.
- Chuyển traffic dần sang instance mới.
- Deregister instance cũ.
- Chờ deregistration delay và connection draining.
- Terminate máy cũ.

Nếu load balancer có slow start, có thể tăng traffic tới instance mới dần sau khi target healthy. Slow start không thay thế startup/readiness; instance chưa đủ điều kiện vẫn phải nằm ngoài traffic pool.

### 8.4. Session và local state

Nếu session nằm trong memory của VM cũ, khi thay máy hoặc restart ứng dụng, user có thể bị mất session. Cần dùng shared session store, token stateless hoặc cơ chế chuyển state.

Các thành phần local khác:

- File upload.
- Cache.
- Temporary data.
- Local database.
- Job checkpoint.
- Queue offset.
- Certificate/private key.
- Machine-specific license.

Trước khi thay máy, xác định dữ liệu nào là ephemeral và dữ liệu nào phải được persist/replicate. Không dựa vào local disk của VM nếu quy trình replacement có thể terminate instance bất kỳ lúc nào.

## 9. Dữ liệu và trạng thái khi thay máy hoặc update tại chỗ

### 9.1. Stateless application

Machine replacement dễ nhất khi VM chỉ chứa binary, config runtime và cache có thể tạo lại. User state và business data nằm ở dịch vụ dùng chung hoặc storage bền vững.

Khi thay VM:

- Tạo máy mới.
- Nạp config/secret.
- Kết nối tới shared database/cache/broker.
- Warm-up.
- Chuyển traffic.
- Xóa máy cũ.

Nếu app giữ file hoặc session cục bộ, cần di chuyển hoặc externalize trước.

### 9.2. Stateful workload

Với database, queue broker hoặc ứng dụng có local persistent state, thay máy phức tạp hơn:

- Persistent volume có thể cần detach/attach.
- Replica phải đồng bộ trước khi promote.
- Cluster quorum cần đủ thành viên.
- Disk format có thể không tương thích với binary cũ.
- Host identity hoặc node ID có thể được lưu trong metadata.
- Failover có thể làm thay đổi leader/primary.

Không terminate VM stateful chỉ vì instance mới đã boot. Cần runbook riêng cho replication, backup, restore, failover và data integrity.

### 9.3. In-place update trên máy có local state

In-place update giữ disk và identity, có thể thuận tiện khi ứng dụng cần giữ local data. Tuy vậy, update binary vẫn có thể thay schema hoặc format của file cục bộ. Nếu phiên bản mới ghi format mà phiên bản cũ không đọc được, rollback package không đủ.

Cần:

- Backup hoặc snapshot trước thay đổi có rủi ro.
- Version hóa local data format.
- Đảm bảo binary cũ đọc được dữ liệu mới trong rollback window.
- Có migration hoặc converter.
- Kiểm tra consistency sau update.

### 9.4. Expand–migrate–contract

Khi database hoặc local data schema thay đổi, dùng quy trình tương thích:

1. Expand: thêm schema mới mà phiên bản cũ vẫn hoạt động.
2. Deploy code có thể đọc cả format cũ và mới.
3. Migrate/backfill dữ liệu theo batch.
4. Chuyển read/write sang format mới.
5. Quan sát và xác nhận không còn reader cũ.
6. Contract trong release sau khi hết rollback window.

Không chạy migration destructive trước khi mọi instance cũ đã được thay và phương án phục hồi đã được xác minh.

## 10. Rollback machine replacement

### 10.1. Route rollback về fleet cũ

Nếu fleet cũ vẫn tồn tại và healthy:

1. Dừng promotion.
2. Xác minh old fleet đủ capacity.
3. Chuyển traffic về old target group/pool.
4. Xác minh request mới đi tới fleet cũ.
5. Drain fleet mới.
6. Giữ fleet mới để điều tra.
7. Kiểm tra data/session compatibility.

Đây là cách nhanh trong Blue-Green hoặc rolling replacement nếu pool cũ chưa bị terminate.

### 10.2. Tạo lại từ image cũ

Nếu máy cũ đã bị xóa:

- Xác định image version/digest cũ.
- Khôi phục launch template hoặc instance template.
- Tạo VM mới từ image cũ.
- Nạp config và secret phù hợp.
- Chờ health và warm-up.
- Đăng ký target và chuyển traffic.
- Xác minh business flow.

Rollback theo cách này có thời gian provisioning tương tự một lần deploy mới. Cần giữ image và config revision đủ lâu.

### 10.3. Không rollback image khi dữ liệu không tương thích

Nếu image mới đã ghi schema hoặc state mà image cũ không đọc được, không nên tạo lại image cũ rồi đưa vào production ngay. Có thể cần roll forward, adapter hoặc data repair trước.

Machine rollback chỉ khôi phục runtime. Nó không tự phục hồi database, queue, session hoặc external side effect.

## 11. Rollback in-place application update

### 11.1. Package rollback

Nếu package manager hỗ trợ giữ version cũ, có thể cài lại package version trước. Cần kiểm tra:

- Package cũ còn trong repository/cache không?
- Dependency của package cũ còn khả dụng không?
- Post-install script có thể đảo ngược không?
- Service config còn tương thích không?
- Data format có tương thích không?

Không giả định package downgrade luôn an toàn. Một số package có migration script chỉ chạy theo chiều tiến.

### 11.2. Release directory rollback

Với layout versioned release:

1. Drain host.
2. Chuyển current symlink về release directory cũ.
3. Restart service.
4. Chờ readiness và smoke test.
5. Enable host.
6. Kiểm tra log và business metric.

Đổi symlink chỉ thay binary được trỏ tới; config và data bên ngoài vẫn giữ trạng thái hiện tại. Cần xác minh code cũ tương thích với config/data hiện tại.

### 11.3. Update dở dang

Nếu update thất bại giữa chừng:

- Host vẫn ở trạng thái drained.
- Package manager có thể giữ lock hoặc transaction dở.
- Một phần file đã được thay.
- Service có thể không start.
- Config có thể đã được cập nhật nhưng binary chưa đổi.

Cần có transaction log, backup file hoặc release directory tách biệt để khôi phục. Không đưa host trở lại load balancer chỉ vì package command đã kết thúc; phải kiểm tra application health.

## 12. Bảo mật, drift và quản trị fleet

### 12.1. Machine replacement giảm drift tích lũy

Máy chạy lâu ngày có thể có:

- Package được cài thủ công.
- Config sửa trực tiếp.
- File tạm không được quản lý.
- Agent version khác nhau.
- Certificate hoặc credential cũ.
- Kernel/module khác baseline.

Tạo máy từ image chuẩn giúp loại bỏ nhiều khác biệt lịch sử. Tuy nhiên, nếu image pipeline không được kiểm soát, lỗi có thể được nhân bản ra toàn fleet.

### 12.2. In-place update cần kiểm kê trạng thái host

Trước khi update, inventory nên biết:

- OS version và patch level.
- Package version hiện tại.
- Application version.
- Config revision.
- Disk usage.
- Service health.
- Agent version.
- Host thuộc pool/zone nào.

Configuration management cần phát hiện drift và áp dụng trạng thái mong muốn nhất quán. Không nên dùng lệnh cài package thủ công rải rác trên fleet.

### 12.3. Supply chain và artifact verification

Cả hai cách đều cần:

- Artifact từ registry/repository tin cậy.
- Checksum hoặc signature verification.
- SBOM/provenance nếu policy yêu cầu.
- Dependency scan.
- Image/package retention.
- Build metadata.
- Audit log ai promote artifact nào.

Machine image cũng là artifact cần được ký/scan và giữ version. Package cài tại chỗ cũng phải được xác minh trước khi cài.

### 12.4. Quyền truy cập và secret

Không đưa SSH private key dùng chung vào image. Dùng instance role, short-lived credential, workload identity hoặc hệ thống quản lý secret. Với in-place update, agent quản lý host cần quyền tối thiểu để cài package và restart service.

Lệnh update không nên chạy bằng quyền rộng hơn cần thiết. Log phải che secret và không ghi environment file nhạy cảm.

## 13. So sánh downtime, tài nguyên và rủi ro

### 13.1. Downtime

Machine replacement có thể không downtime nếu có fleet overlap, load balancer và capacity đủ. Tuy nhiên, nếu chỉ có một VM hoặc Recreate toàn bộ fleet, downtime xảy ra trong thời gian tạo và warm-up máy mới.

In-place update có thể giảm số VM cần tạo, nhưng application thường phải restart. Nếu cập nhật từng host theo batch và còn đủ capacity, service vẫn có thể hoạt động. Với một máy duy nhất, restart application vẫn tạo gián đoạn.

### 13.2. Tài nguyên

Machine replacement cần tài nguyên overlap cho máy cũ và mới, cộng image storage, snapshot, IP và quota. Blue-Green có thể gần gấp đôi compute trong thời gian giữ hai fleet.

In-place update thường dùng compute hiện có nhưng cần tài nguyên staging package, disk space, cache và thời gian bảo trì. Nếu update tất cả host đồng thời, capacity phục vụ có thể giảm mạnh.

### 13.3. Rủi ro

Machine replacement giảm drift và giúp tái tạo môi trường, nhưng cần kiểm tra bootstrap, identity, network, disk và data migration. In-place update ít thay đổi hạ tầng hơn, nhưng có thể tạo trạng thái không đồng nhất giữa host và rollback phụ thuộc package/data compatibility.

| Rủi ro | Machine replacement | In-place application update |
|---|---|---|
| Image/package sai | Có thể lan ra nhiều VM mới | Có thể lan qua batch host |
| Bootstrap failure | Instance không hoàn tất startup | Ít bootstrap mới; update script có thể lỗi |
| Config drift | Thấp hơn nếu image/config pipeline chuẩn | Cao hơn nếu host có lịch sử sửa đổi |
| Local state loss | Cao nếu state không externalize | Thấp hơn vì giữ disk, nhưng package vẫn có thể đổi format |
| Rollback | Route về fleet cũ hoặc tạo lại image cũ | Downgrade package hoặc chuyển release directory |
| Capacity | Cần surge/overlap | Cần đủ capacity khi host bị drain |
| Host inconsistency | Thấp nếu cùng image | Có thể cao nếu update không đồng đều |

## 14. Chọn phương pháp theo bối cảnh

### 14.1. Ưu tiên machine replacement khi

- Ứng dụng stateless hoặc state đã được externalize.
- VM có thể được tạo lại nhanh.
- Autoscaling group/instance template được quản lý bằng code.
- Cần OS baseline và package đồng nhất.
- Fleet lớn, có thể thay theo batch.
- Muốn giảm drift và tránh sửa máy thủ công.
- Có đủ capacity để chạy overlap.

### 14.2. Ưu tiên in-place update khi

- Host có identity hoặc thiết bị gắn kèm khó thay.
- Provisioning VM mất nhiều thời gian.
- Package update nhỏ và tương thích.
- Có local state cần giữ lại.
- Hệ thống không có đủ quota cho fleet overlap.
- Công cụ quản lý cấu hình và rollback tại host đã trưởng thành.
- Có thể drain từng host mà vẫn giữ capacity.

### 14.3. Cân nhắc phương án lai

Có thể dùng machine replacement cho OS/runtime nền và in-place update cho cấu hình hoặc package ít rủi ro trong cửa sổ vận hành ngắn. Tuy nhiên, nếu cập nhật package thường xuyên làm máy lệch khỏi golden image, cần cân nhắc rebuild image định kỳ để đưa fleet về baseline.

Một mô hình phổ biến:

- Build image mới hàng tuần hoặc khi có security patch quan trọng.
- Deploy application artifact mới theo release cadence.
- Với thay đổi nhỏ, dùng in-place package update theo batch.
- Theo chu kỳ, thay toàn bộ fleet bằng image đã chuẩn hóa.
- Dùng drift detection để phát hiện máy lệch baseline.

Mô hình lai cần xác định rõ source of truth cho OS, package, config và application. Nếu không, image pipeline và configuration management có thể liên tục ghi đè lẫn nhau.

## 15. Runbook thay thế máy an toàn

Trước khi bắt đầu:

- Xác định release ID, image version và fleet đích.
- Kiểm tra capacity, quota, subnet IP và load balancer limits.
- Xác minh image scan, signature và startup script.
- Kiểm tra config/secret references.
- Kiểm tra schema, session và local state compatibility.
- Xác nhận old fleet còn đủ capacity để rollback.
- Chuẩn bị dashboard, alert và rollback owner.

Trong khi thay:

1. Tạo một batch instance mới.
2. Chờ OS và application health.
3. Chạy synthetic test.
4. Đăng ký target và chờ healthy.
5. Chuyển traffic theo weight hoặc batch.
6. Quan sát error rate, latency, CPU, memory và dependency.
7. Drain instance cũ.
8. Chỉ terminate old instance sau khi drain hoàn tất.
9. Lặp lại.

Khi fail:

- Pause instance refresh hoặc batch tiếp theo.
- Đưa traffic về old fleet nếu tương thích.
- Giữ instance mới để thu thập bằng chứng.
- Kiểm tra bootstrap, image và config.
- Không xóa old fleet cho tới khi rollback window đóng.

## 16. Runbook cập nhật ứng dụng tại chỗ an toàn

Trước khi bắt đầu:

- Xác định package version và checksum/signature.
- Kiểm tra OS/package dependency.
- Xác minh rollback package hoặc release directory còn tồn tại.
- Kiểm tra disk space.
- Kiểm tra service health và host capacity.
- Kiểm tra data/config compatibility.
- Xác định batch và concurrency limit.

Với từng host:

1. Drain host khỏi load balancer.
2. Chờ request/connection đang chạy.
3. Tải package và verify artifact.
4. Cài vào release directory mới hoặc package transaction có kiểm soát.
5. Cập nhật config tương thích.
6. Restart/reload service.
7. Chờ readiness và chạy smoke test.
8. Xác minh package/application version.
9. Enable host trở lại.
10. Theo dõi metric trước khi chuyển batch tiếp theo.

Khi fail:

- Giữ host ở trạng thái drained.
- Thu thập log package manager và application.
- Chuyển về release directory/package version cũ nếu data compatibility cho phép.
- Restart và xác minh health.
- Nếu không thể phục hồi, thay host bằng image chuẩn hoặc cô lập host để điều tra.

## 17. Bài thực hành: so sánh thay VM và cập nhật tại chỗ

### Mục tiêu

Triển khai một fleet orders-api gồm 6 VM theo hai cách: thay thế VM từ image mới và cập nhật application package trên VM hiện tại. Người học phải đo thời gian, capacity, downtime, tính đồng nhất và khả năng rollback.

### Chuẩn bị

- Môi trường VM/cloud thử nghiệm hoặc local VM lab.
- 6 instance chạy orders-api V1.
- Load balancer hoặc reverse proxy.
- Image V1 và image V2.
- Package V1 và package V2.
- Configuration management tool.
- Health endpoint và synthetic request.
- Dashboard hoặc log theo host/version.
- Một database dùng chung với schema tương thích hai phiên bản.

### Kịch bản A — Machine replacement

1. Tạo image V2 chứa OS baseline, runtime và application V2.
2. Scan và kiểm tra image.
3. Tạo 2 VM mới từ image V2.
4. Nạp config/secret và chờ startup.
5. Chạy health và synthetic test.
6. Đưa VM mới vào load balancer.
7. Chuyển traffic từ 2 VM V1 sang 2 VM V2.
8. Drain và terminate 2 VM V1.
9. Lặp theo batch cho tới khi fleet chạy V2.
10. Ghi tổng thời gian, peak capacity và lỗi phát sinh.

### Kịch bản B — In-place application update

1. Giữ nguyên 6 VM V1.
2. Chuẩn bị package V2 và checksum.
3. Chọn batch 2 host.
4. Drain từng batch khỏi load balancer.
5. Cài package V2 và restart application.
6. Chờ health và smoke test.
7. Enable host trở lại.
8. Quan sát metric trước batch tiếp theo.
9. Lặp cho tới khi toàn fleet chạy V2.
10. Ghi thời gian cập nhật, số host lỗi và trạng thái package.

### Kịch bản C — Rollback

Với machine replacement:

1. Giữ old fleet hoặc old image trong rollback window.
2. Mô phỏng error rate tăng trên V2.
3. Chuyển traffic về V1 nếu old fleet còn healthy.
4. Nếu old fleet đã xóa, tạo lại từ image V1.
5. Xác minh data/session compatibility.

Với in-place update:

1. Mô phỏng package V2 làm service không Ready.
2. Giữ host ở trạng thái drained.
3. Chuyển symlink hoặc cài lại package V1.
4. Restart và xác minh health.
5. Nếu package downgrade không an toàn, cô lập host và thay bằng VM từ image V1.

### Bảng ghi kết quả

| Chỉ số | Machine replacement | In-place update |
|---|---|---|
| Thời gian chuẩn bị |  |  |
| Thời gian mỗi batch |  |  |
| Tổng thời gian rollout |  |  |
| Peak compute capacity |  |  |
| Số host/instance lỗi |  |  |
| Request lỗi trong rollout |  |  |
| Thời gian rollback |  |  |
| Host drift sau rollout |  |  |
| Local state/session ảnh hưởng |  |  |

### Câu hỏi phân tích

- Vì sao machine replacement dễ chuẩn hóa fleet hơn?
- Khi nào in-place update có lợi thế về thời gian hoặc tài nguyên?
- Nếu VM mới boot thành công nhưng application chưa Ready, có được đưa vào load balancer không?
- Vì sao cần giữ old fleet trong rollback window?
- In-place update thất bại giữa package transaction thì host nên ở trạng thái nào?
- Local disk, session và job checkpoint cần được xử lý ra sao khi thay VM?
- Vì sao rollback image cũ không đảm bảo database đã quay về?
- Khi nào nên dùng rolling replacement thay vì blue-green?
- Làm thế nào phát hiện host drift giữa các batch?
- Có thể kết hợp image rebuild định kỳ với in-place update như thế nào?

### Tiêu chí hoàn thành

- Giải thích đúng đơn vị thay đổi của hai phương pháp.
- Có image hoặc package được xác minh trước khi deploy.
- Có batch strategy và capacity plan.
- Health check và load balancer draining được thực hiện đúng.
- Có đo downtime/request error và rollout duration.
- Xử lý local state/session và database compatibility.
- Có rollback cho cả hai phương pháp.
- Có evidence cho image/package version trên từng host.
- Có báo cáo so sánh và khuyến nghị dựa trên dữ liệu lab.

## 18. Checklist lựa chọn và vận hành

- [ ] Xác định rõ thay đổi là application package, OS patch hay toàn bộ VM.
- [ ] Biết source of truth cho image, package, config và secret.
- [ ] Machine image có version/digest và metadata.
- [ ] Image không chứa secret.
- [ ] Bootstrap script idempotent và có timeout.
- [ ] Artifact package được ký hoặc checksum verify.
- [ ] Có inventory version và config trên từng host.
- [ ] Batch size dựa trên capacity còn lại.
- [ ] Có surge/quota/IP/load balancer capacity khi thay VM.
- [ ] Có load balancer drain trước khi restart application.
- [ ] Target mới healthy trước khi chuyển traffic.
- [ ] Có slow start/weight control nếu cần.
- [ ] Local state được externalize hoặc có kế hoạch migration.
- [ ] Database/event/session tương thích trong rollback window.
- [ ] Old image/package được giữ theo retention policy.
- [ ] Có rollback route, instance và package/config phù hợp.
- [ ] Có health, smoke và business verification.
- [ ] Có drift detection và audit cho thay đổi khẩn cấp.
- [ ] Có runbook dừng rollout khi gate fail.
- [ ] Có tiêu chí đóng rollback window và dọn tài nguyên cũ.

## 19. Tự đánh giá

Người học hoàn thành bài khi có thể chọn đúng phương pháp dựa trên trạng thái ứng dụng, tính chất VM, local data, capacity và yêu cầu phục hồi. Người học cần mô tả được từng bước từ chuẩn bị artifact, cập nhật máy, chuyển traffic, kiểm tra health tới rollback.

**Sai lầm cần tránh:** gọi mọi thay đổi trên VM là in-place application update; bake secret vào image; terminate old fleet trước khi new fleet healthy; cập nhật toàn bộ host đồng thời; restart ứng dụng trước khi drain; giả định rollback package sẽ đảo data migration; và để machine image cùng configuration management quản lý cùng một thành phần mà không có source of truth rõ.

Kết quả cuối cùng là khả năng phân biệt và vận hành hai cách triển khai: thay máy từ image đã chuẩn hóa để giảm drift và tăng khả năng tái tạo; hoặc cập nhật package trên máy hiện hữu để tận dụng fleet đang chạy. Cả hai đều cần artifact đáng tin cậy, batch có kiểm soát, health gate, quản lý state và một phương án phục hồi đã được diễn tập.

