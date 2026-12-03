# Đặc quyền tối thiểu và quyền truy cập tài nguyên

## 1. Vì sao runtime phải kiểm soát quyền truy cập?

Một chương trình có thể cần đọc file cấu hình, ghi log, mở socket, truy cập database, tạo process con hoặc dùng thiết bị. Mỗi thao tác tiêu thụ một quyền nhất định. Nếu process có toàn bộ quyền quản trị trong khi chỉ cần đọc một thư mục và lắng nghe trên một cổng, một lỗi trong chương trình có thể gây hậu quả lớn hơn nhiều so với chức năng thực tế.

**Đặc quyền tối thiểu (principle of least privilege)** yêu cầu mỗi thành phần chỉ nhận đúng quyền cần để hoàn thành nhiệm vụ, trong đúng phạm vi và khoảng thời gian cần thiết. Khi không có quyền rõ ràng, hành động nên bị từ chối theo nguyên tắc **deny by default**.

Quyền truy cập không chỉ là thuộc tính của tài khoản người dùng. Runtime và hệ điều hành phối hợp identity, credential, policy, handle, sandbox và resource boundary để quyết định một thao tác có được phép hay không.

Bài học thuộc chương **Bảo mật và cô lập** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là xác định chủ thể nào yêu cầu thao tác, tài nguyên nào được truy cập, policy nào cho phép và cách giới hạn thiệt hại nếu một thành phần bị lỗi hoặc bị xâm nhập.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Principal** | Chủ thể được nhận diện trong quyết định truy cập: user, process, service hoặc workload |
| **Identity** | Thông tin định danh chủ thể |
| **Credential** | Bằng chứng dùng để xác thực identity |
| **Privilege** | Mức quyền hoặc khả năng thực hiện thao tác |
| **Permission** | Quyền cụ thể trên tài nguyên hoặc hành động |
| **Policy** | Quy tắc quyết định thao tác nào được phép |
| **Least privilege** | Chỉ cấp quyền tối thiểu cần cho nhiệm vụ |
| **Deny by default** | Mặc định từ chối nếu không có rule cho phép rõ ràng |
| **Capability** | Token/handle mang quyền truy cập có phạm vi xác định |
| **Isolation** | Ngăn thành phần truy cập hoặc ảnh hưởng trái phép tới thành phần khác |
| **Sandbox** | Môi trường thực thi bị giới hạn capability và tài nguyên |
| **Audit** | Ghi nhận sự kiện truy cập để kiểm tra và điều tra |

## 2. Identity, authentication và authorization

Ba bước này giải quyết ba câu hỏi khác nhau:

1. **Identity:** chủ thể đang được nói tới là ai?
2. **Authentication:** bằng chứng nào xác nhận chủ thể đó?
3. **Authorization:** chủ thể đã xác thực có được phép thực hiện hành động này trên tài nguyên này không?

Ví dụ, một service xác thực thành công bằng workload identity. Điều đó không có nghĩa service được đọc mọi file hoặc truy vấn mọi database. Authorization vẫn phải kiểm tra quyền cụ thể.

Principal có thể là người dùng, process, service account, container, VM, plugin, remote client hoặc workload. Không nên đồng nhất process với user đăng nhập: process có thể chạy dưới service account, kế thừa token từ parent hoặc đại diện cho user khi gọi downstream.

Credential như password, certificate, access token hoặc key giúp chứng minh identity hay quyền được ủy quyền; chúng không tự động cho phép mọi thao tác. Token có thể chỉ có scope đọc một resource, chỉ dùng cho một audience hoặc hết hạn sau một khoảng thời gian.

## 3. Least privilege và deny by default

Để áp dụng least privilege, xác định thành phần cần làm gì, trên resource nào, trong phạm vi nào và trong bao lâu. Một service chỉ đọc cấu hình nên có quyền đọc file cụ thể, không cần quyền ghi toàn bộ thư mục hệ thống. Worker xử lý ảnh chỉ cần bucket input/output của job, không cần quyền quản trị storage account.

~~~text
authorize(principal, action, resource):
    if explicit_deny_matches(...):
        return DENY
    if explicit_allow_matches(...):
        return ALLOW
    return DENY
~~~

Đây là mô hình minh họa; thứ tự xử lý allow/deny tùy policy engine. Nguyên tắc là không có quyền rõ ràng thì từ chối. Một tài nguyên mới được tạo không nên tự động mở cho mọi principal.

Quyền hẹp hơn làm giảm **blast radius**. Nếu process bị khai thác, attacker chỉ có thể sử dụng những quyền mà process đang nắm giữ hoặc chiếm được. Least privilege không loại bỏ bug hay compromise; nó giới hạn những gì lỗi có thể làm.

## 4. Resource, action và scope

Một quyết định authorization nên xét ít nhất:

~~~text
principal + action + resource + context -> decision
~~~

| Principal | Action | Resource | Quyết định minh họa |
|---|---|---|---|
| Image worker | Read | Input object của job hiện tại | Allow |
| Image worker | Write | Output prefix của job hiện tại | Allow |
| Image worker | Delete | Bucket production chung | Deny |
| Monitoring agent | Read | Metrics endpoint | Allow |
| Monitoring agent | Write | Application configuration | Deny |
| Guest process | Access | Host device chưa được gán | Deny |

Scope có thể giới hạn theo resource ID/path, tenant, project, environment, region, operation, request/job ID hoặc thời gian. Quyền `read` trên một bucket cụ thể hẹp hơn quyền quản trị toàn storage account.

Quyền đọc file không nhất thiết cho phép liệt kê thư mục chứa file. Quyền truy cập table không đồng nghĩa có quyền tạo database hoặc thay đổi role. Cần mô tả rõ action trên object và action quản trị namespace.

## 5. Các mô hình kiểm soát truy cập

### 5.1. DAC – Discretionary Access Control

Owner của tài nguyên có thể cấp quyền cho chủ thể khác trong giới hạn policy hệ thống, ví dụ owner cấp quyền đọc/ghi file cho user hoặc group. DAC linh hoạt nhưng quyền có thể lan rộng nếu owner cấp tiếp mà thiếu kiểm soát.

### 5.2. MAC – Mandatory Access Control

Policy tập trung và nhãn bảo mật quyết định truy cập; owner thường không thể tự ý thay đổi rule. Ví dụ, resource có classification label và principal có clearance tương ứng. MAC phù hợp môi trường cần policy nhất quán nhưng đòi hỏi mô hình nhãn rõ ràng.

### 5.3. RBAC – Role-Based Access Control

RBAC gán quyền cho role rồi gán principal vào role, ví dụ `operator`, `auditor`, `service-reader`. Cách này dễ quản trị theo chức năng, nhưng role quá rộng hoặc nhiều role cộng dồn có thể tạo effective permissions vượt nhu cầu.

### 5.4. ABAC – Attribute-Based Access Control

ABAC quyết định dựa trên thuộc tính của principal, resource, action và context. Ví dụ chỉ cho service đọc object thuộc tenant của request trong environment được chỉ định. Policy linh hoạt nhưng phụ thuộc độ tin cậy của attribute và cần khả năng giải thích quyết định.

### 5.5. Capability-based access

Capability là token/handle mang quyền thao tác cụ thể trên resource. Chủ thể chỉ sử dụng được những capability được trao. Mô hình này hữu ích cho sandbox, plugin và delegation; cần quản lý việc truyền, thu hồi và lifetime của capability.

| Mô hình | Cơ sở quyết định | Điểm cần kiểm soát |
|---|---|---|
| DAC | Owner và ACL | Quyền lan truyền |
| MAC | Classification và clearance | Mô hình nhãn |
| RBAC | Role membership | Role quá rộng |
| ABAC | Attributes và context | Attribute integrity/complexity |
| Capability | Token/handle có quyền cụ thể | Token lifetime/revocation |

Một hệ thống có thể kết hợp nhiều mô hình, chẳng hạn RBAC để gán role, ABAC để kiểm tra tenant/environment và capability để giới hạn thao tác cụ thể.

## 6. Quyền của process trong hệ điều hành

Khi process khởi chạy, OS gắn identity và credential vào nó. Tùy nền tảng, chúng có thể gồm user/group ID, effective identity, privilege/capability, access token, namespace, sandbox context và resource limit.

Process con thường kế thừa một phần environment, identity, handle và quyền từ parent. Khi tạo child process, cần xác định:

- User/group hoặc token nào được dùng.
- Environment nào được truyền.
- Handle nào được inherit.
- Working directory và file access.
- Network/device access.
- Resource limits và sandbox policy.

Nếu parent có quyền rộng rồi tạo child mà không giảm quyền, child có thể thừa hưởng authority không cần thiết. Một privileged helper nên cung cấp tập operation hẹp, kiểm tra input và xác thực caller; không nên trở thành cổng tùy ý để chạy lệnh với quyền quản trị.

## 7. Privilege escalation và drop privileges

**Privilege escalation** là tình huống principal đạt được quyền cao hơn policy dự định. Nguyên nhân có thể là lỗ hổng trong helper đặc quyền, credential bị lộ, file/config có quyền ghi quá rộng, inherited handle, plugin không tin cậy, sandbox sai cấu hình, confused deputy hoặc TOCTOU.

Một service có thể cần quyền cao trong bootstrap rồi hạ quyền trước khi xử lý request không tin cậy. Nhưng chỉ đổi user identity là chưa đủ nếu process vẫn giữ privileged handle, token, mount hoặc capability rộng. Cần kiểm kê mọi đường truy cập tài nguyên.

Nếu chỉ cần quyền cao trong một thao tác, hãy delegate quyền trong khoảng ngắn rồi thu hồi. Credential ngắn hạn và capability theo request giúp giảm thời gian attacker có thể sử dụng quyền bị lộ.

## 8. Ambient authority và confused deputy

**Ambient authority** là quyền code có thể dùng chỉ vì nó đang chạy trong process/context có quyền đó, dù caller không truyền capability rõ ràng. Ví dụ plugin được nạp vào process có quyền đọc mọi file; plugin gọi API file chung của host và truy cập path ngoài phạm vi chức năng.

**Confused deputy** xảy ra khi một thành phần có quyền cao thực hiện thao tác thay caller nhưng không kiểm tra caller có quyền trên resource cụ thể hay không. Ví dụ service có quyền ghi vào thư mục chia sẻ nhận path tùy ý từ client rồi dùng quyền của chính nó để ghi file mà không kiểm tra tenant/scope.

Giảm rủi ro bằng cách truyền capability hoặc resource reference đã authorize thay vì path tùy ý; gắn request với identity caller; kiểm tra quyền trên từng resource/action; giới hạn helper API; dùng credential theo tenant/job thay vì credential toàn cục; và audit actor gốc.

## 9. Quyền truy cập file và thư mục

File system thường có quyền đọc, ghi, execute/search và metadata ownership. Một service có thể chỉ cần đọc một file cấu hình, ghi log vào thư mục riêng và tạo file tạm trong vùng giới hạn; nó không cần quyền sửa executable hoặc secret của service khác.

Nếu API nhận path từ input, `../` hoặc symlink có thể khiến truy cập vượt khỏi thư mục dự định. Chỉ kiểm tra chuỗi prefix của path không đủ trong mọi tình huống vì canonicalization, symlink và race có thể đổi target.

**TOCTOU (time-of-check to time-of-use)** xảy ra khi chương trình kiểm tra path/permission ở thời điểm A nhưng object thay đổi trước khi dùng ở thời điểm B. Ví dụ, chương trình kiểm tra path an toàn rồi attacker thay symlink trước khi file được mở.

Thiết kế an toàn hơn là mở resource qua API có ràng buộc root/directory phù hợp, lấy handle tới object thực tế, xác minh metadata của handle và thực hiện thao tác qua chính handle đó. Cách này giảm khoảng cách giữa check và use.

## 10. Quyền truy cập network

Network privilege có thể cho phép kết nối endpoint cụ thể, lắng nghe port, truy cập subnet/service, dùng proxy hoặc gửi dữ liệu tới destination allowlist.

- **Ingress policy:** ai được kết nối vào service?
- **Egress policy:** service được kết nối ra những đâu?

Chỉ kiểm soát inbound không đủ nếu process bị xâm nhập vẫn gọi được mọi endpoint bên ngoài. Egress restriction giúp hạn chế data exfiltration và lateral movement.

IP đơn thuần không phải identity bền vững trong mọi môi trường. Có thể cần workload identity, certificate, mutual TLS hoặc service policy để xác thực peer và authorize operation. Nếu policy dùng hostname, cần xét DNS resolution, redirect và địa chỉ IP thay đổi để tránh check một destination rồi kết nối tới destination khác.

## 11. Quyền truy cập device và kernel interface

GPU, camera, microphone, USB, serial port và accelerator có thể truy cập dữ liệu nhạy cảm hoặc thực hiện hành động bên ngoài process. Least privilege nên chỉ cấp device cần thiết, giới hạn device node/API theo workload, tránh passthrough toàn bộ thiết bị khi chỉ cần một function, kiểm soát DMA/IOMMU và thu hồi handle khi workload kết thúc.

Một process không nên nhận quyền truy cập mọi device chỉ vì một module nhỏ cần camera hoặc GPU. Quyền quản trị thiết bị cũng nên tách khỏi quyền sử dụng thông thường.

## 12. Capability và handle như quyền truy cập cụ thể

Thay vì cho plugin quyền truy cập toàn bộ file system rồi truyền path, host có thể mở file đã authorize và chỉ truyền handle phù hợp. Trong object-capability model, chủ thể chỉ có thể tác động lên object mà nó có capability/reference tới.

Capability có thể được delegate ở phạm vi hẹp hơn. Tuy nhiên, capability đã copy có thể khó thu hồi. Một số thiết kế dùng indirection, generation/version, expiry hoặc revocation list để vô hiệu hóa quyền đã phát. Cần cân nhắc giữa khả năng thu hồi tức thời và chi phí kiểm tra mỗi lần dùng.

## 13. Sandbox và isolation boundary

Sandbox giới hạn quyền chương trình có thể sử dụng. Cơ chế có thể gồm:

- Giới hạn system call/API.
- Giới hạn filesystem view và network namespace.
- Giới hạn user/process namespace.
- CPU, memory, PID và I/O quota.
- Device allowlist.
- Hạn chế load module/native extension.
- Giới hạn IPC và handle inheritance.

~~~mermaid
flowchart TD
    A["Physical / cloud infrastructure"] --> B["Host OS and hypervisor"]
    B --> C["VM or container boundary"]
    C --> D["Process identity and OS policy"]
    D --> E["Runtime sandbox / capabilities"]
    E --> F["Application module"]
    F --> G["Specific resource handles"]
~~~

Sandbox cần threat model rõ. Một sandbox phù hợp để giảm thiệt hại từ plugin lỗi chưa chắc chống được attacker khai thác kernel/hypervisor. Shared folder, shared memory, clipboard, passthrough device, host socket và management agent đều có thể tạo đường giao tiếp qua boundary, nên mỗi đường cần policy riêng.

## 14. Giới hạn tài nguyên cũng là một phần của isolation

Một workload không cần quyền đọc file để vẫn gây ảnh hưởng workload khác. Nó có thể tiêu thụ CPU, memory, thread/PID, disk I/O, network bandwidth hoặc queue capacity.

Resource control có thể gồm CPU quota/weight, memory limit, PID/thread limit, descriptor limit, disk quota, I/O throttling, network rate, bounded queue, concurrency cap và execution deadline.

Availability là mục tiêu bảo mật: resource exhaustion có thể khiến service không phục vụ được người dùng hợp lệ. Quota và fair scheduling giảm noisy-neighbor effect. Tuy nhiên quota không thay thế authorization: quota giới hạn lượng dùng, còn authorization quyết định quyền truy cập resource/action.

## 15. Quyền tạm thời và vòng đời authority

Quyền truy cập cũng có lifecycle:

1. Tạo identity hoặc xác thực principal.
2. Cấp quyền/capability theo nhiệm vụ.
3. Sử dụng trong scope và thời hạn cho phép.
4. Delegate quyền hẹp hơn nếu cần.
5. Thu hồi khi job/request kết thúc hoặc credential hết hạn.
6. Audit các lần cấp, dùng và thu hồi.

**Just-in-time privilege** cấp quyền trong thời gian ngắn cho một thao tác được phê duyệt. **Short-lived credentials** giảm hậu quả khi bị lộ, nhưng cần xử lý refresh, clock skew và in-flight request. Thu hồi quyền có thể ngăn thao tác mới nhưng không nhất thiết hủy operation đang chạy; policy cần xác định chờ hoàn tất, cancel hay cho phép tới hết lease.

## 16. Quyền của plugin và extension

Plugin thường chạy trong cùng process với host nên có thể thừa hưởng quyền và memory access của host nếu không có sandbox. Host nên cấp capability theo chức năng: đọc input đã chọn, ghi output riêng, log qua interface, gọi service allowlist và dùng resource budget/deadline.

Host cần xác định plugin identity, version, trust level và capability được cấp. Plugin update không nên tự động được quyền rộng hơn chỉ vì giữ cùng tên.

Nếu plugin không đáng tin cậy, có thể chạy nó trong process hoặc VM riêng để dùng OS boundary thay vì chỉ dựa vào convention trong cùng process. Process boundary tăng chi phí IPC nhưng giảm khả năng plugin truy cập trực tiếp memory của host.

## 17. Quyền trong process tree và service-to-service

Một service có thể tạo child process hoặc gọi service khác. Authority không nên tự động lan truyền toàn bộ:

- Chỉ truyền environment cần thiết.
- Không inherit mọi handle.
- Dùng identity riêng cho child workload.
- Hạn chế token scope/audience.
- Cấp file/network capability theo nhiệm vụ.
- Giới hạn process creation và executable search path.
- Ghi nhận caller gốc khi service trung gian gọi downstream.

Nếu service A gọi service B thay mặt user, B cần biết actor gốc hoặc nhận delegation token có scope rõ. Nếu B chỉ thấy identity rộng của A, nó có thể trở thành confused deputy.

## 18. Audit và giải thích quyết định truy cập

Một audit event quan trọng nên ghi principal/identity, action, resource, decision allow/deny, policy/rule, context/version và request/correlation ID.

Log deny giúp phát hiện truy cập trái phép hoặc cấu hình thiếu quyền. Log allow cho thao tác nhạy cảm hỗ trợ điều tra khi credential bị lạm dụng. Không cần log mọi lần đọc thông thường nếu chi phí quá lớn; có thể chọn policy theo loại resource.

Không ghi raw token, password hoặc private key. Audit cần access control, integrity và retention. Policy engine nên giải thích rule nào thắng hoặc lý do deny để operator phân biệt lỗi permission hợp lệ với lỗi cấu hình, tránh cấp quyền rộng chỉ để “làm cho chạy”.

## 19. Ví dụ: worker chỉ được đọc input và ghi output của job

Giả sử image worker xử lý object thuộc job `J42`:

~~~text
principal: image-worker/J42

allow:
    read  -> input/J42/*
    write -> output/J42/*
    call  -> image-metadata-service/read

deny:
    delete -> any
    read   -> input/other-job/*
    write  -> production-config/*
    admin  -> storage-account
~~~

Worker không cần credential quản trị bucket. Host/orchestrator cấp capability tới input/output prefix của job. Khi job hoàn tất, capability hết hạn hoặc được thu hồi. Nếu worker bị khai thác, phạm vi ảnh hưởng vẫn được giới hạn với điều kiện policy và boundary thực thi đúng.

## 20. Quy trình thiết kế least privilege

1. Liệt kê principal: user, process, service, plugin và workload.
2. Liệt kê resource: file, network, database, device, process và remote service.
3. Liệt kê action: read, write, execute, create, delete, administer hoặc delegate.
4. Xác định permission tối thiểu cho từng nhiệm vụ.
5. Chọn mô hình policy: ACL, RBAC, ABAC hoặc capability.
6. Dùng deny-by-default và explicit allow.
7. Tách bootstrap/admin operation khỏi request handling.
8. Giảm quyền sau bootstrap và không inherit handle không cần thiết.
9. Giới hạn resource bằng quota, deadline và concurrency.
10. Thu hồi credential/capability khi scope kết thúc.
11. Audit allow/deny và kiểm tra provenance của authority.
12. Kiểm thử negative cases, cross-tenant access và privilege escalation paths.

Kiểm thử phải xác nhận principal khác tenant không đọc được dữ liệu; worker không truy cập path ngoài root; plugin không gọi host API chưa được cấp; child process không inherit secret/handle không cần; token hết hạn không mở request mới; và service không vượt quota bằng cách tạo thread/connection vô hạn.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Đăng nhập thành công nghĩa là được phép làm mọi thứ.” | Authentication xác nhận identity; authorization quyết định từng action/resource. |
| “Least privilege chỉ áp dụng cho user.” | Process, service, plugin và workload cũng cần quyền tối thiểu. |
| “Chạy dưới user không phải admin là đã an toàn.” | Process vẫn có thể giữ handle, token hoặc capability đặc quyền. |
| “Deny-by-default làm ứng dụng không dùng được.” | Cần explicit allow cho nhiệm vụ hợp lệ; deny mặc định tránh mở quyền ngoài ý muốn. |
| “Nhiều role nhỏ luôn có nghĩa quyền nhỏ.” | Role có thể cộng dồn thành effective permissions rộng. |
| “Capability chỉ là tên khác của pointer.” | Capability mang authority và policy; pointer thuần không tự bảo đảm quyền. |
| “Plugin cùng process được cô lập khỏi host.” | Plugin thường thừa hưởng quyền và memory access của process. |
| “Kiểm tra path rồi mở là an toàn.” | TOCTOU/symlink có thể đổi object giữa check và use. |
| “Chỉ cần chặn inbound network.” | Egress policy cũng cần để giới hạn kết nối ra ngoài. |
| “Quota thay thế authorization.” | Quota giới hạn lượng dùng; authorization kiểm soát quyền truy cập. |
| “Thu hồi token ngăn mọi operation ngay lập tức.” | In-flight operation có thể tiếp tục theo contract. |
| “Service trung gian có thể dùng quyền của chính nó thay user.” | Cần delegation và kiểm tra actor gốc để tránh confused deputy. |
| “VM/container bảo đảm isolation tuyệt đối.” | Host, kernel, hypervisor và shared resource vẫn thuộc trust boundary. |
| “Audit chỉ cần ghi username.” | Cần principal, action, resource, decision, context và correlation ID. |

## 22. Cách tư duy về đặc quyền tối thiểu

~~~text
              PRINCIPAL / IDENTITY
                      |
              REQUESTS AN ACTION
                      |
           ACTION + RESOURCE + CONTEXT
                      |
               AUTHORIZATION POLICY
                 /           \
              ALLOW          DENY
                |              |
        NARROW CAPABILITY   AUDIT / REJECT
                |
         USE WITHIN SCOPE
                |
       EXPIRE / REVOKE / RELEASE
                |
          AUDIT AND REVIEW
~~~

Đặc quyền tối thiểu giới hạn authority theo principal, action, resource, context và thời gian. Identity cho biết ai yêu cầu; credential xác thực chủ thể; authorization quyết định thao tác cụ thể; isolation và quota giới hạn ảnh hưởng khi thành phần vượt khỏi hành vi dự kiến.

Khi thiết kế runtime hoặc service, hãy xác định **process chạy với identity nào, quyền nào được kế thừa, tài nguyên nào được phép truy cập, policy được kiểm tra ở boundary nào, capability có scope/lifetime ra sao và quyền được thu hồi thế nào**. Deny-by-default, capability hẹp, giảm quyền sau bootstrap, audit có thể giải thích và kiểm thử negative cases giúp giới hạn blast radius trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
