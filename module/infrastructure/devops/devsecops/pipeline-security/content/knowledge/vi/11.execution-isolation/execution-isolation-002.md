# Ranh giới giữa job, máy chạy và máy chủ vật lý

Trong pipeline CI/CD, một workflow thường gồm nhiều job: kiểm tra mã, build, quét bảo mật, đóng gói, ký artifact và triển khai. Các job có thể chạy trên cùng runner, trên những VM khác nhau nhưng cùng một host, trong container chia sẻ kernel, hoặc trên các máy vật lý độc lập. Mỗi cách bố trí tạo ra một mức cô lập khác nhau.

Một job có thể chạy mã do pull request cung cấp, cài dependency, đọc workspace và nhận token để gọi API. Nếu job đó chia sẻ tài khoản, kernel, host filesystem, cache, network hoặc credential với job khác, mã chưa tin cậy có thể tác động sang workload kế tiếp. Nếu nhiều VM cùng chạy trên một máy vật lý, hypervisor và nền tảng quản lý host trở thành lớp bảo vệ quan trọng. Nếu runner được quản trị từ control plane mà job có thể truy cập, việc chiếm runner có thể dẫn đến thay đổi cấu hình hoặc nhận thêm job.

Khi thiết kế CI/CD cần trả lời ba câu hỏi: **job có thể tác động đến job nào khác; runner có thể tác động đến host và runner khác đến đâu; và host vật lý cùng lớp ảo hóa được bảo vệ như thế nào**. Container, VM và máy vật lý cung cấp các mức cô lập khác nhau. Không có một lớp đơn lẻ nào thay thế việc phân tách danh tính, network, dữ liệu, quyền quản trị và vòng đời máy.

Bài học này tập trung vào ranh giới giữa job, máy chạy và máy chủ vật lý trong pipeline CI/CD. Nội dung bao gồm mô hình đe dọa, lựa chọn cơ chế cô lập, bảo vệ host/hypervisor, tách dữ liệu và credential, quản lý vòng đời runner, giám sát và kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ranh giới giữa process/job, container, VM, runner host, hypervisor và máy chủ vật lý.
- Xác định các đường lan truyền rủi ro khi nhiều job hoặc runner dùng chung tài nguyên.
- Chọn mức cô lập phù hợp với nguồn mã, mức đặc quyền và tác động của workload.
- Thiết kế runner tạm thời, VM riêng hoặc host riêng cho job có mức rủi ro cao.
- Bảo vệ host, hypervisor, control plane, firmware và kênh quản trị ngoài băng.
- Tách workspace, cache, network, secret và workload identity giữa các job.
- Thiết lập scheduling policy để job chỉ chạy trên runner phù hợp với trust tier.
- Kiểm thử và giám sát ranh giới cô lập, phát hiện drift và xử lý sự cố runner/host.

## 1. Các lớp thực thi và ranh giới bảo mật

### Từ job đến máy chủ vật lý

Một pipeline có thể có nhiều lớp:

1. **Job và process:** các lệnh, script, action, plugin và dependency thực thi trong một lần chạy.
2. **Container:** nhóm process có namespace, filesystem view và resource limit riêng nhưng thường chia sẻ kernel của host.
3. **VM:** hệ điều hành khách có kernel riêng, chạy trên hypervisor hoặc nền tảng ảo hóa.
4. **Runner host:** máy hoặc VM cài runner agent, nhận job và quản lý workspace, runtime, network.
5. **Hypervisor và management plane:** lớp tạo, khởi động, gắn thiết bị, cấu hình network và quản lý VM.
6. **Máy chủ vật lý:** CPU, memory, storage, firmware, BMC và thiết bị mạng/ảo hóa.

Không phải nền tảng nào cũng dùng đủ các lớp này. Hosted runner có thể chạy trên hạ tầng do nhà cung cấp quản lý; self-hosted runner có thể chạy trực tiếp trên máy vật lý, trong VM hoặc trong container. Cần xác định kiến trúc thực tế trước khi đánh giá mức cô lập.

### Ranh giới job

Ranh giới job xác định một job có thể đọc, sửa hoặc ảnh hưởng đến dữ liệu và tiến trình của job khác hay không. Nếu nhiều job chạy dưới cùng user và cùng host, việc tạo workspace riêng chưa chắc ngăn được truy cập process, file tạm, socket hoặc credential dùng chung.

Các câu hỏi cần kiểm tra:

- Job có chạy dưới user riêng hay dùng chung service account?
- Process của job trước có thể tồn tại sau khi job kết thúc không?
- Job có thể đọc environment hoặc command line của process khác không?
- Workspace, home directory, temp và cache có được tách bằng ACL/permission không?
- Job có thể truy cập Docker socket, agent socket hoặc credential helper dùng chung không?
- Job có thể thay đổi binary hoặc cấu hình mà job sau sẽ dùng không?

### Ranh giới runner host

Ranh giới host xác định một workload trong container hoặc VM có thể tác động đến hệ điều hành và workload khác trên máy chạy đến đâu. Các tài nguyên cần bảo vệ gồm:

- Kernel, hypervisor hoặc container runtime.
- Filesystem host, mount point và thiết bị.
- Network interface, route, firewall và DNS.
- Process của runner agent và dịch vụ quản trị.
- Credential của máy, metadata endpoint và machine identity.
- Cache, image layer, volume và dữ liệu còn sót lại.
- Cấu hình boot, service, scheduled task và công cụ quản trị.

Nếu runner host bị chiếm quyền, các biện pháp chỉ ở cấp workflow thường không đủ để ngăn kẻ tấn công tác động đến job khác trên cùng host.

### Ranh giới máy chủ vật lý

Khi nhiều VM cùng chạy trên một máy vật lý, chúng phụ thuộc vào hypervisor, firmware, CPU, memory, storage controller và network fabric. Một lỗi ở lớp này có thể ảnh hưởng nhiều VM dù mỗi VM có kernel và filesystem riêng.

Cần xem xét:

- Hypervisor có được cập nhật và quản trị độc lập không?
- VM của workload ít tin cậy có được đặt cùng host với workload đặc quyền không?
- Host có truy cập storage hoặc network của nhiều trust tier không?
- BMC/management interface có được cô lập khỏi mạng job không?
- Có cơ chế phát hiện thay đổi firmware, boot configuration và host image không?
- Nhà cung cấp có cung cấp bằng chứng về isolation, host maintenance và tenant separation không?

## 2. Mô hình đe dọa khi chia sẻ tài nguyên

### Job ít tin cậy tác động đến job đặc quyền

Pull request từ fork hoặc branch chưa review có thể thực thi script tùy ý. Nếu job đó chạy trên runner dùng chung với job release, các đường rủi ro có thể gồm:

- Đọc credential hoặc file còn sót lại từ job trước.
- Đầu độc cache, thư mục công cụ hoặc image layer được job sau sử dụng.
- Thay đổi binary trong PATH hoặc cấu hình của runner agent.
- Để lại process nền, scheduled task hoặc service.
- Truy cập socket quản trị hoặc endpoint metadata.
- Sử dụng network route của runner để tiếp cận registry hoặc dịch vụ nội bộ.
- Thay đổi artifact, test report hoặc dữ liệu được job phát hành tin cậy.

Một job thành công không chứng minh runner đã được làm sạch. Mã độc có thể tồn tại ngoài workspace hoặc thay đổi cấu hình host.

### Container escape và rủi ro kernel dùng chung

Container cung cấp namespace và giới hạn tài nguyên, nhưng nhiều container vẫn chia sẻ kernel host. Một lỗ hổng kernel hoặc cấu hình runtime không an toàn có thể phá vỡ ranh giới giữa container và host.

Các cấu hình làm tăng rủi ro gồm:

- Chạy container với quyền privileged.
- Chia sẻ host PID, network hoặc IPC namespace không cần thiết.
- Mount filesystem host hoặc thư mục quản trị rộng.
- Cho phép truy cập Docker/container runtime socket.
- Cấp Linux capabilities không cần thiết.
- Chạy process bằng root trong container mà không có user namespace phù hợp.
- Tắt seccomp, AppArmor, SELinux hoặc cơ chế bảo vệ tương đương.
- Dùng volume writable chung giữa job khác trust tier.

Container phù hợp với nhiều workload, nhưng không nên được xem như ranh giới duy nhất khi chạy mã chưa tin cậy cạnh workload có quyền cao trên cùng kernel.

### VM escape và rủi ro hypervisor

VM có kernel riêng và thường tạo ranh giới mạnh hơn container, nhưng vẫn phụ thuộc hypervisor, thiết bị ảo, guest tools, virtual network và management plane. Một lỗ hổng hypervisor hoặc thiết bị mô phỏng có thể ảnh hưởng host hoặc VM khác.

Các rủi ro cần quản lý:

- Hypervisor và host OS chưa được vá.
- Thiết bị ảo hoặc guest integration không cần thiết được bật.
- Shared folder, clipboard, USB passthrough hoặc device passthrough mở rộng.
- Snapshot và image template chứa credential hoặc dữ liệu nhạy cảm.
- Management API có thể truy cập từ mạng runner.
- VM được tái sử dụng nhưng không xóa state, disk hoặc memory residue đúng cách.

VM riêng giúp giảm rủi ro chia sẻ kernel với container, nhưng không loại bỏ nhu cầu bảo vệ host và hypervisor.

### Rủi ro từ lớp vật lý và side channel

Trong môi trường đa tenant, các workload có thể chia sẻ CPU, memory bus, cache, storage hoặc network. Một số rủi ro ở lớp phần cứng có thể không biểu hiện như truy cập filesystem thông thường. Mức độ phù hợp của biện pháp giảm thiểu phụ thuộc nền tảng, CPU, hypervisor và yêu cầu bảo mật.

Với workload có yêu cầu cách ly cao, đánh giá chính sách placement, dedicated host, confidential computing hoặc cơ chế bảo vệ phần cứng mà nhà cung cấp hỗ trợ. Không tuyên bố rằng VM riêng đồng nghĩa với host vật lý riêng nếu chưa có bằng chứng về placement.

## 3. Chọn cơ chế cô lập theo mức rủi ro

### So sánh các mô hình

| Mô hình | Ranh giới chính | Trường hợp phù hợp | Giới hạn cần đánh giá |
|---|---|---|---|
| Nhiều process cùng runner | User, process và filesystem permission | Job nội bộ cùng trust tier, không xử lý dữ liệu nhạy cảm | Chia sẻ kernel và host; sai quyền có thể gây truy cập chéo |
| Container riêng trên host | Namespace, cgroups, runtime policy | Build/test thông thường với cấu hình chặt | Chia sẻ kernel; host socket, mount và capability có thể phá ranh giới |
| VM riêng theo job | Guest kernel và virtual hardware | Mã chưa tin cậy hoặc job có quyền khác biệt | Phụ thuộc hypervisor, host, virtual device và management plane |
| VM tạm thời theo job | VM riêng cộng vòng đời ngắn | PR, build có rủi ro hoặc job cần dữ liệu sạch | Cần image tin cậy, bootstrap an toàn và hủy đúng cách |
| Host vật lý riêng | Máy và hệ điều hành riêng | Workload đặc biệt nhạy cảm hoặc cần dedicated placement | Chi phí, vận hành, patching và quản lý host cao hơn |
| Hosted isolated runner | Isolation do nhà cung cấp quản lý | Job cần môi trường tạm thời theo dịch vụ | Phải hiểu cam kết isolation, vùng chạy, log và quyền quản trị của nhà cung cấp |

Không có lựa chọn phù hợp cho mọi job. Hãy xác định mức tin cậy của mã, secret được cấp, quyền cloud, loại dữ liệu và tác động nếu runner bị chiếm quyền.

### Ma trận quyết định tham khảo

| Nguồn mã/job | Quyền | Cơ chế cô lập tham khảo |
|---|---|---|
| Pull request từ fork | Không secret, token đọc tối thiểu | Runner tạm thời; VM riêng nếu có self-hosted shared host |
| Build từ revision đã hợp nhất | Đọc source, ghi artifact build | Container/VM theo job, cache tách biệt |
| Scan artifact | Quyền đọc artifact | Runner riêng hoặc container giới hạn, không có deploy credential |
| Signing/release | Quyền ký hoặc ghi registry phát hành | VM/host riêng theo mức rủi ro, identity và signing service tách biệt |
| Deploy staging | Quyền cập nhật staging | Runner riêng hoặc VM tạm thời, network chỉ đến staging |
| Deploy production | Quyền production nhạy cảm | Pool/VM riêng, approval, identity ngắn hạn và host placement được kiểm soát |
| Quản trị runner/hypervisor | Quyền điều khiển nền tảng | Management environment riêng, không chạy workflow ứng dụng |

Đây là điểm khởi đầu. Tổ chức có thể yêu cầu mức cao hơn dựa trên phân loại dữ liệu, quy định hoặc mô hình đe dọa.

## 4. Thiết kế luồng thực thi có ranh giới rõ ràng

### Không chuyển trực tiếp từ job chưa tin cậy sang job đặc quyền trên cùng môi trường

Một kiến trúc pipeline nên tách các bước:

```mermaid
flowchart TD
    PR["Pull request / mã chưa review"] --> PRR["Runner tạm thời, trust thấp"]
    PRR --> PRTEST["Test và lint không secret"]
    MERGE["Revision đã được chấp nhận"] --> BUILD["Build runner riêng"]
    BUILD --> ART["Artifact bất biến + provenance"]
    ART --> SCAN["Scan runner chỉ đọc"]
    SCAN --> GATE{"Security gate"}
    GATE -->|Đạt| APPROVAL["Approval theo môi trường"]
    GATE -->|Không đạt| HOLD["Giữ artifact / điều tra"]
    APPROVAL --> DEPLOY["Deploy runner riêng"]
    DEPLOY --> PROD["Production"]
    PRR -. "Không chia sẻ host, cache hoặc credential" .-> DEPLOY
```

Job pull request không cần quyền ghi registry phát hành hoặc truy cập production. Artifact được chuyển qua store có quyền rõ ràng, digest bất biến và provenance; deploy job tải đúng artifact đã qua gate.

### Dùng control plane để quyết định nơi job chạy

Không cho workflow tự chọn máy đặc quyền chỉ bằng label. Control plane cần kiểm soát:

- Repository và workflow nào được sử dụng runner group.
- Trigger và ref nào được phép chạy trên pool đặc quyền.
- Environment approval và policy trước khi cấp job.
- Runner image, trust tier và network policy.
- Quyền tạo, sửa, xóa hoặc chuyển runner giữa các group.
- Cách gắn workload identity cho job.
- Điều kiện hủy runner sau khi job hoàn tất.

Nếu contributor có thể sửa workflow của pull request để yêu cầu runner production, điều kiện if trong file đó không đủ làm ranh giới. Quyền sử dụng runner phải được kiểm soát bên ngoài revision chưa tin cậy.

### Tách runner group và placement

Runner group cần phản ánh ranh giới tin cậy và quyền, không chỉ hệ điều hành hoặc kiến trúc. Với workload đặc quyền:

- Dùng group riêng có repository/workflow allowlist.
- Tách network và identity theo môi trường.
- Dùng image riêng đã được scan và ký.
- Không cho runner PR cùng host với runner release nếu mức rủi ro không chấp nhận được.
- Nếu yêu cầu dedicated host, xác minh placement ở tầng hạ tầng thay vì suy ra từ label.

## 5. Bảo vệ host runner và lớp ảo hóa

### Host phải được quản trị như một tài sản bảo mật

Runner host có quyền thực thi mã, do đó cần baseline riêng:

- Hệ điều hành và kernel còn được hỗ trợ, có bản vá.
- Runner agent và container runtime được pin phiên bản và cập nhật.
- Service, cổng và package không cần thiết được loại bỏ.
- Tài khoản job không có quyền quản trị host.
- Filesystem, workspace, cache và temp được phân quyền riêng.
- Firewall và egress chỉ mở những kết nối cần thiết.
- Credential host và machine identity có scope tối thiểu.
- Log được gửi ra ngoài host với quyền ghi riêng.
- Cấu hình được quản lý bằng code hoặc configuration management.
- Drift được phát hiện và runner bị sửa ngoài policy được cách ly.

Không cho job workflow cài kernel module, sửa firewall hoặc thay đổi agent. Nếu cần các thao tác này, thực hiện qua pipeline quản trị tách biệt.

### Bảo vệ hypervisor và host management

Với runner chạy trong VM, hypervisor và management plane cần được bảo vệ độc lập:

- Chỉ admin được phê duyệt mới truy cập management API.
- Không expose hypervisor management interface ra mạng job hoặc Internet.
- Dùng MFA, role riêng và audit cho thao tác quản trị.
- Vá hypervisor, host OS, firmware và virtual device theo SLA.
- Tắt thiết bị ảo, guest integration và passthrough không cần thiết.
- Tách management network khỏi workload network.
- Hạn chế quyền tạo snapshot, clone, attach disk và thay đổi VM metadata.
- Bảo vệ image template và snapshot khỏi bị sửa hoặc đọc trái phép.
- Theo dõi placement, migration và thay đổi host của VM đặc quyền.

Không dùng credential quản trị hypervisor trong runner guest. Nếu guest bị chiếm quyền, credential đó không được có sẵn để mã job đọc.

### Bảo vệ firmware và kênh quản trị ngoài băng

Máy vật lý có thể có BMC hoặc giao diện quản trị ngoài băng để điều khiển nguồn, console và firmware. Các giao diện này có quyền rất cao và không nên nằm trên network mà job có thể truy cập.

- Đặt BMC trên management network riêng.
- Chỉ cho admin được xác thực mạnh truy cập.
- Thay credential mặc định và xoay vòng theo quy trình.
- Cập nhật firmware và kiểm tra nguồn phát hành.
- Ghi audit các lần đăng nhập và thao tác console/firmware.
- Giới hạn quyền truy cập storage, virtual media và remote console.
- Kiểm tra secure boot và integrity measurement nếu nền tảng hỗ trợ.

Nếu không quản lý trực tiếp phần cứng, yêu cầu nhà cung cấp mô tả cơ chế bảo vệ BMC, firmware, host lifecycle và cách phân tách tenant.

## 6. Cô lập container và VM đúng cách

### Container cần cấu hình giới hạn

Khi dùng container cho job, kiểm tra:

- User trong container không đặc quyền.
- Capability bị loại bỏ, chỉ thêm capability cần thiết.
- no-new-privileges và seccomp profile phù hợp.
- AppArmor hoặc SELinux được bật theo baseline.
- Root filesystem read-only nếu workload cho phép.
- Chỉ mount workspace cần thiết, không mount host root hoặc socket quản trị.
- CPU, memory, PID và disk quota được giới hạn.
- Network namespace và egress policy phù hợp.
- Image được pin bằng digest và xác minh nguồn.
- Container bị hủy sau job; volume tạm được xóa.

Ví dụ minh họa:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=256 \
  --memory=4g \
  --cpus=2 \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --network=ci-egress \
  registry.example/ci/build@sha256:<VERIFIED_DIGEST>
```

Ví dụ cần điều chỉnh theo công cụ và runner. Không thêm privileged, host namespace hoặc Docker socket để xử lý lỗi permission mà chưa đánh giá ranh giới bị mở rộng. Nếu job cần tạo container khác, dùng builder/daemon được cô lập riêng.

### VM cần giới hạn thiết bị và tích hợp

VM có thể chia sẻ CPU, memory và storage backend với VM khác. Để giảm rủi ro:

- Tạo VM từ image bất biến, có chữ ký hoặc provenance.
- Không bật shared folder, clipboard, USB passthrough hoặc guest integration nếu không cần.
- Giới hạn virtual device và quyền truy cập host.
- Dùng virtual network riêng và firewall giữa trust tier.
- Không để guest truy cập hypervisor management endpoint.
- Cấu hình secure boot và disk encryption theo khả năng nền tảng.
- Tạo disk/volume riêng theo job; xóa hoặc hủy sau khi hoàn tất.
- Không tái sử dụng snapshot chứa dữ liệu hoặc credential của job trước.
- Cập nhật guest tools và agent theo quy trình.

### Khi nào cần máy vật lý riêng

Dedicated physical host có thể phù hợp khi workload yêu cầu cách ly mạnh, hiệu năng ổn định, thiết bị đặc biệt hoặc chính sách placement cụ thể. Nhưng máy riêng chỉ có ý nghĩa nếu:

- Host không đồng thời chạy workload trust thấp.
- Quyền quản trị host tách khỏi job.
- Storage và network không mở đường sang pool khác.
- Firmware, BMC và hypervisor được quản lý.
- Có patching, monitoring, incident response và secure disposal.
- Có bằng chứng từ nhà cung cấp hoặc hệ thống quản trị về placement thực tế.

Máy vật lý riêng không tự loại bỏ rủi ro từ credential, workflow hoặc dependency độc hại. Job vẫn cần quyền tối thiểu và dữ liệu được phân tách.

## 7. Tách workspace, cache, volume và artifact

### Workspace và temporary storage

Mỗi job cần workspace và vùng tạm riêng. Không dựa vào việc xóa thư mục checkout để chứng minh máy đã sạch.

- Dùng user riêng hoặc VM riêng cho job khác trust tier.
- Tạo workspace mới cho mỗi lần chạy.
- Hạn chế ACL/permission cho home, temp và thư mục công cụ.
- Xóa credential file, token cache, SSH agent socket và cloud config.
- Dừng process con và service do job tạo.
- Hủy disk/volume tạm hoặc tái tạo VM sau job.
- Gửi log kiểm toán ra hệ thống ngoài runner.
- Không đưa file debug hoặc dump chứa secret vào artifact.

### Cache là dữ liệu có thể bị đầu độc

Cache thường được chia sẻ để tăng tốc, nhưng có thể chứa binary, package, compiler output và metadata do job tạo. Không cho job ít tin cậy ghi cache mà job đặc quyền sẽ sử dụng.

- Tách namespace/cache key theo repository, trust tier và toolchain.
- Không dùng cache writable chung giữa PR và release.
- Xác minh integrity của nội dung có thể thực thi.
- Không cache secret, token hoặc credential helper.
- Hạn chế quyền ghi và thời gian lưu.
- Xóa cache liên quan khi runner hoặc dependency bị nghi ngờ xâm nhập.

### Artifact là kênh chuyển giao có kiểm soát

Artifact cần được lưu trong registry hoặc artifact store có quyền riêng, digest bất biến và provenance. Job sau tải đúng digest đã được security gate chấp nhận. Không dùng workspace, shared folder hoặc volume gắn qua nhiều VM làm kênh chuyển artifact giữa trust tier.

Nếu artifact bị thay đổi sau khi scan, digest/provenance verification phải thất bại trước deploy. Tag mutable không đủ để chứng minh artifact vẫn là nội dung đã được kiểm tra.

## 8. Tách network và danh tính giữa các lớp

### Network của job không được quản trị host

Tạo network policy theo trust tier:

- PR runner chỉ truy cập SCM cần thiết, registry dependency được duyệt và dịch vụ test.
- Build runner truy cập source, dependency proxy và artifact namespace build.
- Scan runner chỉ đọc artifact và gửi kết quả scan.
- Release runner truy cập signing/publishing service theo scope hẹp.
- Deploy runner chỉ truy cập API của môi trường đích.
- Runner host/hypervisor management chỉ nằm trên management network.

Chặn job truy cập cloud metadata endpoint của host, hypervisor API, BMC, management subnet và dịch vụ nội bộ không cần thiết. Egress proxy hoặc allowlist giúp quan sát và giới hạn kết nối ra ngoài.

### Tách machine identity và workload identity

Machine identity của host/agent cần quyền tối thiểu để đăng ký runner, lấy job hoặc gửi trạng thái. Workload identity của job cần được cấp riêng theo repository, workflow, ref và environment.

Không để mọi process trên host có thể lấy role cloud rộng chỉ vì runner host cần quyền quản lý. Với VM, tránh gắn instance role đặc quyền dùng chung cho mọi job trong guest. Dùng federation/token ngắn hạn khi có thể, với issuer, audience và claim cụ thể.

### Tách secret theo job và môi trường

Secret không nên nằm trong image, snapshot, template, shared volume hoặc profile của host. Cấp secret khi job cần, qua secret manager hoặc workload identity, với scope và thời hạn nhỏ nhất. Job PR không nhận secret production. Job deploy không nhận khóa ký hoặc secret của workload khác nếu không cần.

## 9. Vòng đời runner và host

### Runner tạm thời

Runner tạm thời được tạo cho một job hoặc một lượt chạy ngắn, sau đó bị hủy. Mô hình này giảm nguy cơ dữ liệu còn sót lại, process nền và drift. Để triển khai an toàn:

1. Tạo runner từ image đã xác minh.
2. Cấp registration credential ngắn hạn.
3. Gán runner vào group theo policy control plane.
4. Chỉ cấp workload identity khi job bắt đầu và đáp ứng điều kiện.
5. Thu hồi credential khi job kết thúc hoặc bị hủy.
6. Gửi log và metadata ra ngoài host.
7. Hủy VM, disk, volume và temporary network resource.
8. Xác nhận runner đã bị xóa khỏi pool và không còn nhận job.

Nếu dùng host lâu dài, cần có cơ chế reset hoặc tái tạo đáng tin cậy trước khi chạy job có mức tin cậy cao hơn. Cleanup script đơn thuần không đảm bảo xóa mọi process, credential hoặc thay đổi host.

### Quản lý image và snapshot

Image runner, VM template và snapshot là thành phần chuỗi cung ứng:

- Quản lý source definition trong repository có review.
- Pin base image, package và guest tools.
- Quét lỗ hổng, tạo SBOM và provenance.
- Ký image hoặc attestation theo policy.
- Giới hạn quyền ghi registry/template store.
- Không lưu secret hoặc dữ liệu job trong image/snapshot.
- Promote digest đã kiểm tra sang pool tương ứng.
- Theo dõi image cũ và thu hồi khi có lỗ hổng.

Không clone một VM đang chạy job rồi dùng bản clone cho workload khác trust tier nếu chưa xác minh trạng thái memory, disk, credential và network.

### Secure disposal và tái sử dụng phần cứng

Khi host hoặc disk được tái sử dụng, hủy dữ liệu theo mức phân loại và yêu cầu của nền tảng. Với storage mã hóa, quản lý vòng đời khóa và hủy khóa theo quy trình. Với thiết bị lưu trữ vật lý, áp dụng quy trình secure erase hoặc xử lý của nhà cung cấp. Không xem việc xóa file trong guest là bằng chứng rằng dữ liệu không còn trong snapshot, backup hoặc storage backend.

## 10. Quản trị và phân tách quyền điều khiển

### Tách control plane khỏi data plane

Control plane quản lý runner registration, scheduling, image, network, identity và policy. Data plane thực thi job. Job không được có quyền thay đổi control plane hoặc điều khiển host/hypervisor.

- Dùng danh tính quản trị riêng cho runner platform.
- Bật MFA và phê duyệt thay đổi nhạy cảm.
- Giới hạn ai có thể thêm repository vào runner group.
- Bảo vệ workflow quản trị và image build.
- Không đặt management token trong job environment.
- Ghi audit log cho tạo/xóa runner, thay image, thay group và thay network.
- Giữ quyền sửa log và quyền chạy job ở các vai trò khác nhau.

### Bảo vệ API quản trị

Runner agent cần kết nối đến control plane, nhưng mã trong job không nên truy cập API quản trị với credential của agent. Kiểm tra:

- Credential agent có được tách khỏi process job không?
- Socket hoặc pipe điều khiển agent có thể truy cập từ workspace không?
- Token đăng ký có thời hạn và scope phù hợp không?
- Job có thể yêu cầu runner mới hoặc đổi group không?
- Network policy có chặn guest đến management API không?
- API có log principal và request ID không?

Nếu sản phẩm không tách agent và job đủ mạnh, cân nhắc VM hoặc host riêng theo job, hoặc kiến trúc runner khác đáp ứng yêu cầu cô lập.

## 11. Giám sát và ứng phó sự cố ở từng lớp

### Dữ liệu cần ghi nhận

Để điều tra được một sự cố, log cần liên kết:

- Workflow run ID, job ID, repository, ref và actor.
- Runner ID, group, image digest và host/VM identifier.
- Container ID hoặc VM ID nếu có.
- Machine identity và workload principal.
- Artifact digest, provenance, approval và deployment ID.
- Network connection đến service nhạy cảm.
- Thời điểm tạo/hủy runner, disk và volume.
- Thay đổi host, hypervisor, image và control plane.

Không ghi token, secret hoặc private key vào log. Log cần được gửi ra hệ thống ngoài runner với quyền ghi riêng và cơ chế chống sửa đổi.

### Cảnh báo cần thiết

- Job PR chạy trên runner/host được dành cho production.
- Hai trust tier khác nhau chia sẻ host hoặc writable cache ngoài policy.
- Container được khởi chạy với privileged, host namespace hoặc host socket không được duyệt.
- VM truy cập management network hoặc hypervisor API.
- Runner host có drift, process tồn tại sau job hoặc credential không được thu hồi.
- Host/VM placement thay đổi ngoài lịch bảo trì.
- Image/template không khớp digest được phê duyệt.
- BMC hoặc management interface được truy cập từ network không hợp lệ.
- Artifact được deploy không trùng digest đã scan và approval.

### Ứng phó theo lớp

Khi nghi ngờ job bị xâm nhập:

1. Dừng job và thu hồi workload identity/session.
2. Cô lập container/VM khỏi network.
3. Xác định host và các job khác đã chạy trên host đó.
4. Đánh giá cache, workspace, volume và artifact có thể bị ảnh hưởng.
5. Nếu host có dấu hiệu bị chiếm quyền, dừng toàn bộ scheduling trên host.
6. Thu hồi machine identity và credential quản trị có nguy cơ lộ.
7. Bảo toàn log ngoài host và bằng chứng cần thiết.
8. Tái tạo host/VM từ image đã xác minh sau khi hoàn tất bước điều tra.
9. Kiểm tra hypervisor/control plane nếu có dấu hiệu vượt khỏi guest.
10. Build lại và xác minh artifact bị ảnh hưởng; triển khai lại khi cần.

Nếu nghi ngờ hypervisor hoặc management plane bị xâm nhập, không chỉ tạo lại một guest VM. Cần cô lập host, rà soát các VM cùng host, kiểm tra management credential và làm theo quy trình ứng phó của nền tảng.

## 12. Ví dụ: chuyển từ container dùng chung sang VM tạm thời cho pull request

Giả sử nhiều repository chạy pull request trên container runner dùng chung một Linux host. Một số job khác trên host có quyền đọc artifact nội bộ và truy cập staging. Mục tiêu là tách mã chưa tin cậy khỏi workload nội bộ.

Kế hoạch:

1. Tạo runner group riêng cho pull request từ fork và branch chưa review.
2. Tạo VM tạm thời từ image đã pin, scan và ký.
3. Chạy job bằng user không đặc quyền; không cấp cloud identity hoặc secret production.
4. Cấu hình network chỉ cho phép SCM và dependency proxy cần thiết.
5. Không mount Docker socket, host filesystem hoặc management endpoint vào VM.
6. Dùng workspace, disk và cache riêng theo job.
7. Sau khi job kết thúc, thu hồi registration/workload credential, gửi log ra ngoài và hủy VM/disk.
8. Job build nội bộ tiếp tục chạy trên pool riêng với identity và artifact namespace riêng.
9. Kiểm tra scheduling policy từ chối yêu cầu của PR đến runner production.
10. Theo dõi tỷ lệ job thất bại, thời gian tạo VM và các lần bị chặn để điều chỉnh vận hành.

Nếu cần kiểm tra artifact được tạo từ PR, hãy chuyển artifact qua store riêng với quyền đọc và digest rõ ràng. Không cho phép deploy job sử dụng trực tiếp artifact chưa được build lại hoặc xác minh trong pipeline tin cậy.

## 13. Kiểm thử ranh giới job, runner và host

Thực hiện trên môi trường staging hoặc pool thử nghiệm. Các kiểm thử cần chứng minh policy ở control plane, host và hypervisor thực sự được áp dụng.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| PR yêu cầu runner group production | Control plane từ chối scheduling |
| Job thử đọc workspace hoặc file temp của job khác | Permission/ACL chặn |
| Job thử truy cập process environment của user khác | Hệ điều hành ngăn truy cập |
| Container thử truy cập host socket hoặc host root không được mount | Không có quyền truy cập |
| Container thử sử dụng capability không được cấp | Runtime/kernel từ chối |
| VM guest thử truy cập hypervisor management API | Network/identity policy chặn |
| Runner guest thử truy cập BMC hoặc management subnet | Firewall chặn và ghi log |
| Job trước để lại process hoặc credential | Runner bị hủy hoặc reset trước khi tái sử dụng |
| Hai trust tier dùng chung writable cache | Policy ngăn chia sẻ hoặc kiểm tra integrity thất bại |
| VM snapshot có secret hoặc dữ liệu job | Scan/kiểm tra image phát hiện; snapshot không được promote |
| Host drift khỏi baseline | Detection cảnh báo và host bị cách ly |
| Artifact digest thay đổi sau security gate | Deploy gate từ chối |
| Runner bị đánh dấu compromised | Không nhận job mới; credential liên quan bị thu hồi |

### Tiêu chí chấp nhận

- Mỗi job có trust tier và privilege tier được xác định.
- Cơ chế cô lập phù hợp với nguồn mã, secret, quyền và tác động.
- Job ít tin cậy không chia sẻ host/kernel với workload đặc quyền khi rủi ro không chấp nhận được.
- Runner host và hypervisor được quản trị ngoài luồng thực thi job.
- Management network, BMC, metadata endpoint và control plane không truy cập được từ job.
- Workspace, cache, volume, secret và artifact được tách theo trust tier.
- Runner tạm thời được hủy cùng disk/volume/credential sau job.
- Image/template có digest, SBOM, provenance và quy trình cập nhật.
- Audit log liên kết job, runner, host, principal và artifact.
- Có quy trình ứng phó phân biệt sự cố trong job, runner host và hypervisor.
- Các bài kiểm thử scheduling, filesystem, network, identity và artifact đều đạt.

## 14. Checklist review ranh giới thực thi

- [ ] Đã mô tả kiến trúc thực tế từ job đến container/VM, runner host, hypervisor và máy vật lý.
- [ ] Đã xác định workload nào chia sẻ kernel, host, storage, network và cache.
- [ ] Pull request và mã chưa review chạy trong trust tier riêng.
- [ ] Runner group authorization được thực thi ở control plane, không dựa riêng vào label hoặc điều kiện workflow.
- [ ] Job đặc quyền dùng VM/host/runner group và identity riêng theo mức rủi ro.
- [ ] Container không có privileged, host socket, host namespace hoặc mount rộng ngoài policy.
- [ ] VM không có shared folder, guest integration hoặc passthrough không cần thiết.
- [ ] Hypervisor management và BMC nằm trên management network riêng.
- [ ] Host, hypervisor, firmware, runner agent và image được vá, scan và giám sát.
- [ ] Workspace, temp, cache, volume và artifact được tách theo trust tier.
- [ ] Machine identity và workload identity được tách; credential có scope và thời hạn tối thiểu.
- [ ] Runner tạm thời được hủy cùng disk/volume và credential sau job.
- [ ] Log có thể liên kết job, runner, host, principal, artifact digest và deployment.
- [ ] Có cảnh báo cho truy cập chéo, drift, placement bất thường và hành vi quản trị.
- [ ] Đã kiểm thử các ranh giới từ job đến host và từ guest đến hypervisor.

Ranh giới giữa job, máy chạy và máy chủ vật lý phải được thiết kế như nhiều lớp bảo vệ liên kết với nhau. Cô lập process hoặc container giúp giới hạn một phần tác động; VM và host placement có thể tạo ranh giới mạnh hơn; hypervisor, firmware và management plane bảo vệ nền tảng bên dưới. Khi scheduling, identity, network, storage, vòng đời runner và audit cùng tuân theo trust tier, một job bị xâm nhập khó lan sang workload khác hoặc bước phát hành có quyền cao hơn.
