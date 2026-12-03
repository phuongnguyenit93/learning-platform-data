# Nhận diện trách nhiệm bảo mật thuộc runtime, hệ điều hành và ứng dụng

Một chương trình chạy an toàn không chỉ phụ thuộc vào việc mã nguồn có ít lỗi hay không. Nó còn phụ thuộc vào cách runtime nạp và thực thi mã, cách hệ điều hành cô lập process và kiểm soát tài nguyên, cách ứng dụng xác thực người dùng và bảo vệ dữ liệu, cùng cách môi trường triển khai cấp quyền và cập nhật thành phần. Nếu một lớp được cấu hình đúng nhưng lớp khác có lỗ hổng, toàn hệ thống vẫn có thể bị xâm phạm.

Ví dụ, runtime có thể kiểm tra cấu trúc module trước khi thực thi, nhưng điều đó không tự xác minh người dùng có quyền đọc một bản ghi nghiệp vụ hay không. Hệ điều hành có thể ngăn process đọc bộ nhớ của process khác, nhưng không thể biết một người dùng hợp lệ có được phép xem hồ sơ của người dùng khác trong cùng ứng dụng hay không. Ứng dụng có thể kiểm tra quyền nghiệp vụ, nhưng nếu process chạy với quyền quản trị quá rộng thì một lỗi khai thác có thể gây ảnh hưởng lớn hơn dự kiến.

Vì vậy, cần phân biệt rõ trách nhiệm của **runtime**, **hệ điều hành**, **ứng dụng** và **môi trường triển khai**. Các lớp này bổ sung cho nhau và phải được thiết kế theo threat model, trust boundary và quyền thực tế mà từng thành phần nắm giữ.

Trong module **RUNTIME_FUNDAMENTALS**, bài này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Một runtime có thể là native runtime, managed execution VM, engine nhúng hoặc môi trường thực thi của một nền tảng. Không phải runtime nào cũng có verifier, garbage collector hay sandbox; trách nhiệm cụ thể phụ thuộc vào contract và cơ chế mà runtime thực sự cung cấp.

## 1. Bảo mật là trách nhiệm của nhiều lớp

### 1.1. Không có một lớp duy nhất bảo vệ toàn bộ hệ thống

Một hệ thống phần mềm thường gồm nhiều lớp:

~~~text
Người dùng / Client / Thành phần gọi
                 |
                 v
          Ứng dụng và API
     Identity, authorization, data rules
                 |
                 v
          Runtime / VM
    Load, verify, memory/runtime services
                 |
                 v
       Hệ điều hành và Kernel
    Process, memory, filesystem, network
                 |
                 v
       Host / Hypervisor / Hardware
     Isolation, device, firmware, capacity
                 |
                 v
       Deployment và Operations
    Config, secrets, images, updates, policy
~~~

Sơ đồ thể hiện các lớp trách nhiệm khái niệm. Một nền tảng có thể gộp hoặc tách một số thành phần, và ranh giới thực tế cần được xác định theo kiến trúc triển khai.

### 1.2. Defense in depth

**Defense in depth** là chiến lược dùng nhiều lớp kiểm soát độc lập hoặc bổ sung để giảm khả năng một lỗi đơn lẻ dẫn đến sự cố toàn hệ thống.

Ví dụ:

- Ứng dụng kiểm tra quyền truy cập bản ghi.
- Runtime giới hạn những API host mà module được phép gọi.
- OS chạy process bằng user không có quyền quản trị.
- Container giới hạn filesystem và resource.
- Network policy giới hạn kết nối ra ngoài.
- Deployment pipeline chỉ đưa artifact đã được xác minh vào production.

Nếu một kiểm soát bị bỏ qua, kiểm soát khác vẫn có thể giảm phạm vi ảnh hưởng. Tuy nhiên, nhiều lớp không có nghĩa là an toàn nếu tất cả cùng dựa vào một giả định sai hoặc cùng được quản lý bởi một credential bị lộ.

### 1.3. Shared responsibility

Trách nhiệm bảo mật được chia sẻ giữa nhà phát triển ứng dụng, nhà cung cấp runtime/OS, nhóm vận hành, nhà cung cấp hạ tầng và người quản trị. Cần xác định ai chịu trách nhiệm cho từng kiểm soát, ai cấu hình, ai giám sát và ai xử lý khi có sự cố.

Một thành phần được cung cấp bởi nền tảng không có nghĩa nhóm ứng dụng có thể bỏ qua việc cấu hình hoặc sử dụng đúng.

### 1.4. Security boundary và trust boundary

- **Security boundary** là ranh giới mà tại đó một cơ chế kiểm soát quyền hoặc cô lập được áp dụng.
- **Trust boundary** là ranh giới giữa các thành phần có mức độ tin cậy khác nhau, nơi dữ liệu hoặc lệnh đi qua cần được xác minh.

Ví dụ, dữ liệu từ network đi vào API là trust boundary; process của ứng dụng và kernel là security boundary; plugin bên thứ ba chạy trong cùng process là một trust boundary yếu nếu plugin có cùng quyền với host.

### 1.5. Không nhầm bảo mật với cô lập

Cô lập giới hạn khả năng một thành phần ảnh hưởng đến thành phần khác. Bảo mật rộng hơn: còn gồm xác thực, phân quyền, tính toàn vẹn, bí mật, audit, cập nhật và xử lý rủi ro.

Một process được cô lập tốt vẫn có thể trả dữ liệu sai cho người dùng hợp lệ. Một ứng dụng có authorization tốt vẫn có thể bị khai thác qua native code chạy với quyền process quá rộng.

## 2. Threat model và tài sản cần bảo vệ

### 2.1. Threat model là gì?

**Threat model** mô tả tài sản cần bảo vệ, đối thủ hoặc nguồn đe dọa, các đường tấn công, trust boundary và kiểm soát dự kiến. Nó giúp xác định lớp nào phải chịu trách nhiệm cho rủi ro nào.

Không thể chọn cơ chế cô lập hợp lý nếu chưa biết:

- Ai có thể cung cấp input hoặc code?
- Thành phần nào được tin cậy?
- Attacker có quyền user, process, container hay host?
- Dữ liệu nào nhạy cảm?
- Hậu quả nếu code chạy trái phép là gì?
- Những dịch vụ hoặc tài nguyên nào có thể bị truy cập?
- Hệ thống cần bảo vệ tính bí mật, toàn vẹn hay khả dụng ở mức nào?

### 2.2. Tài sản

Tài sản có thể gồm:

- Dữ liệu người dùng và dữ liệu nghiệp vụ.
- Credential, token, private key và secret.
- Mã nguồn, binary, plugin và cấu hình.
- Runtime state, memory và file tạm.
- Database, storage và message queue.
- Network identity và service account.
- Audit log và bằng chứng vận hành.
- CPU, memory, thread, connection và dung lượng lưu trữ.

### 2.3. Threat source

Nguồn đe dọa không nhất thiết là người bên ngoài. Có thể là:

- Người dùng gửi input độc hại hoặc bất thường.
- Plugin hoặc module bên thứ ba bị xâm phạm.
- Dependency có lỗ hổng hoặc bị thay thế.
- Process khác cùng host.
- Credential bị lộ.
- Cấu hình sai hoặc thao tác vận hành nhầm.
- Lỗi nội bộ tạo ra quyền truy cập ngoài dự kiến.
- Dịch vụ bên ngoài bị xâm nhập hoặc mất an toàn.

### 2.4. Threat, vulnerability và risk

- **Threat** là nguồn hoặc tình huống có khả năng gây hại.
- **Vulnerability** là điểm yếu có thể bị khai thác hoặc dẫn đến hành vi không mong muốn.
- **Risk** kết hợp khả năng xảy ra và mức độ tác động trong một bối cảnh cụ thể.

Một lỗ hổng chỉ trở thành rủi ro thực tế khi có đường tiếp cận và điều kiện khai thác phù hợp. Ngược lại, một dependency tưởng như ít quan trọng vẫn có thể tạo rủi ro lớn nếu nó chạy với quyền cao hoặc xử lý dữ liệu nhạy cảm.

### 2.5. Threat model phải theo kiến trúc thực tế

Không thể lấy threat model của một ứng dụng đơn process áp nguyên vẹn cho hệ thống plugin, container hoặc nhiều service. Khi thêm native bridge, plugin, shared memory, remote service hoặc privileged helper, trust boundary thay đổi và cần đánh giá lại.

## 3. Trách nhiệm của runtime

### 3.1. Runtime quản lý môi trường thực thi

Runtime chịu trách nhiệm đối với những kiểm soát nằm trong phạm vi contract và implementation của nó. Tùy loại runtime, các trách nhiệm có thể gồm:

- Đọc và xác thực định dạng module.
- Kiểm tra instruction hoặc metadata trước khi thực thi.
- Quản lý execution state, frame và object.
- Cung cấp memory safety check nếu mô hình thực thi hỗ trợ.
- Thực thi quy tắc access hoặc capability của module.
- Quản lý exception, thread và runtime service.
- Kiểm soát cách module gọi host hoặc native interface.
- Áp dụng quota hoặc giới hạn ở cấp runtime nếu có.
- Cung cấp diagnostics về load, execution và security failure.

Không được giả định mọi runtime đều cung cấp tất cả các chức năng này. Một runtime chạy native binary có thể dựa nhiều vào OS và compiler; một managed VM có thể kiểm tra bytecode và quản lý object nhiều hơn.

### 3.2. Nạp và xác minh code

Nếu runtime có loader và verifier, nó có trách nhiệm:

- Kiểm tra format và version.
- Xác thực offset, length và reference.
- Từ chối instruction hoặc metadata không hợp lệ theo contract.
- Kiểm tra type/control-flow/access rule mà VM định nghĩa.
- Không đánh dấu module READY trước khi các bước bắt buộc hoàn tất.

Verification không chứng minh module không có lỗi logic hoặc không gây hại. Một module hợp lệ về cấu trúc vẫn có thể xóa dữ liệu nếu host cấp API cho phép.

### 3.3. Memory safety và execution safety

Một managed runtime có thể cung cấp bounds check, type check, object lifetime management hoặc memory isolation trong phạm vi heap của nó. Điều này có thể giảm một số lỗi truy cập bộ nhớ.

Nhưng các kiểm soát đó có thể không bao phủ:

- Native library.
- Unsafe memory region.
- Shared memory.
- Direct buffer hoặc memory mapping.
- Kernel driver.
- FFI hoặc host extension.
- Lỗi trong chính runtime hoặc JIT compiler.

Vì vậy, memory safety của managed code không đồng nghĩa toàn process memory-safe.

### 3.4. Host API và native bridge

Runtime thường cung cấp cách gọi OS, native library hoặc dịch vụ host. Runtime có thể kiểm soát:

- API nào được công bố.
- Kiểu dữ liệu và ABI boundary.
- Quy tắc ownership/lifetime.
- Thread context và callback.
- Capability hoặc permission cần có.
- Cách truyền lỗi và cancellation.

Nếu host bridge cấp một API quá rộng, module có thể thực hiện hành động ngoài ý muốn dù bytecode đã được verify.

### 3.5. Runtime isolation

Một số runtime hỗ trợ isolate, execution context, module sandbox hoặc capability restriction. Cần xác định chính xác:

- Isolate có chia sẻ heap không?
- Có chia sẻ process identity không?
- Có thể gọi native code không?
- Có được truy cập filesystem/network không?
- Có giới hạn CPU/memory không?
- Có thể escape qua host API không?
- Một isolate crash có làm dừng các isolate khác không?

Tên gọi sandbox hoặc isolate không đủ để kết luận mức bảo vệ. Phải đọc contract và kiểm tra các đường thoát thực tế.

### 3.6. Runtime update và vulnerability

Runtime là thành phần có thể chứa parser, verifier, JIT, GC, native bridge và network-facing service. Lỗi trong runtime có thể ảnh hưởng mọi ứng dụng dùng nó.

Nhà cung cấp runtime cần phát hành bản vá và thông tin tương thích; nhóm triển khai cần theo dõi version, cập nhật và kiểm thử artifact trên phiên bản được hỗ trợ.

## 4. Trách nhiệm của hệ điều hành và kernel

### 4.1. Process boundary

OS thường cung cấp process abstraction và memory protection để giới hạn một process truy cập bộ nhớ của process khác. Kernel cũng quản lý process identity, credential và quyền thực hiện syscall.

Process boundary là một lớp cô lập quan trọng, nhưng process vẫn có thể truy cập mọi tài nguyên mà identity và policy của nó cho phép.

### 4.2. Virtual memory và memory protection

Kernel và phần cứng phối hợp ánh xạ địa chỉ ảo, đặt quyền trang nhớ và ngăn một số truy cập trái phép. Các quyền thường gồm đọc, ghi và thực thi, tùy kiến trúc.

Memory protection giảm khả năng một process tùy ý đọc/ghi bộ nhớ process khác, nhưng không bảo vệ ứng dụng khỏi mọi lỗi logic trong chính không gian địa chỉ của nó.

### 4.3. Filesystem permissions

OS kiểm tra quyền truy cập file và thư mục theo user, group, ACL, capability hoặc cơ chế nền tảng. Process không thể tự quyết định rằng một file hệ thống được phép ghi chỉ vì ứng dụng muốn ghi.

Tuy nhiên, nếu process chạy bằng tài khoản có quyền quá rộng, lỗi trong ứng dụng có thể sử dụng chính quyền đó. Vì vậy, vận hành cần least privilege.

### 4.4. Network controls

OS và hạ tầng có thể cung cấp firewall, routing, namespace, socket permission, packet filtering và network isolation. Chúng giới hạn đường kết nối ở tầng hệ thống.

Ứng dụng vẫn chịu trách nhiệm xác thực peer, kiểm tra dữ liệu giao thức, authorization cho thao tác và xử lý an toàn response.

### 4.5. Syscall boundary

Kernel thực thi các kiểm tra quyền tại system call và quản lý tài nguyên như process, file, socket, memory mapping và device. Runtime hoặc ứng dụng không nên coi việc ẩn một API trong giao diện là kiểm soát quyền; quyền thực tế cần được OS hoặc service kiểm tra tại boundary có thẩm quyền.

### 4.6. Resource limits

OS hoặc control group có thể giới hạn:

- CPU time hoặc CPU quota.
- Memory và address space.
- Số process/task.
- File descriptor/handle.
- Network và I/O.
- Disk quota hoặc storage access.

Những giới hạn này giúp containment và availability, nhưng không thay thế validation hoặc authorization nghiệp vụ.

### 4.7. Kernel và driver cũng cần được bảo vệ

Kernel, driver và privileged service có quyền cao. Một lỗi trong các thành phần này có thể vượt qua ranh giới process. Cần cập nhật OS, giới hạn driver/module không cần thiết và giảm quyền của service.

## 5. Trách nhiệm của ứng dụng

### 5.1. Ứng dụng hiểu ý nghĩa nghiệp vụ

Ứng dụng biết dữ liệu nào thuộc về ai, hành động nào được phép và trạng thái nào hợp lệ. Runtime hoặc OS thường không hiểu quy tắc nghiệp vụ này.

Ví dụ, OS có thể cho process đọc database socket, nhưng chỉ ứng dụng mới biết user hiện tại có được phép xem đơn hàng cụ thể hay không.

### 5.2. Input validation

Ứng dụng chịu trách nhiệm kiểm tra dữ liệu đầu vào theo contract nghiệp vụ:

- Kiểu và cấu trúc dữ liệu.
- Kích thước và giới hạn.
- Encoding và normalization.
- Giá trị hợp lệ và trạng thái.
- Quan hệ giữa các field.
- Quy tắc nghiệp vụ và invariant.

Runtime verifier có thể xác nhận bytecode hợp lệ, nhưng không biết một số tiền, trạng thái đơn hàng hoặc quyền sở hữu bản ghi có hợp lệ về nghiệp vụ hay không.

### 5.3. Authentication

**Authentication** xác minh danh tính của người dùng, process, service hoặc thiết bị. Ứng dụng thường tích hợp identity provider, kiểm tra token/certificate và duy trì identity context phù hợp.

Không được coi một user ID do client gửi lên là bằng chứng danh tính. Identity cần đến từ cơ chế xác thực được tin cậy.

### 5.4. Authorization

**Authorization** quyết định identity đã xác thực được phép thực hiện hành động nào trên tài nguyên nào trong ngữ cảnh nào.

Ứng dụng cần kiểm tra quyền tại thao tác nhạy cảm, ví dụ đọc bản ghi, thay đổi cấu hình, hoàn tiền hoặc xuất dữ liệu. Kiểm tra ở giao diện client không đủ vì request có thể được gửi trực tiếp đến API.

### 5.5. Business invariants

Ứng dụng phải bảo vệ invariant như:

- Người dùng chỉ truy cập dữ liệu thuộc phạm vi được phép.
- Một giao dịch không được áp dụng hai lần ngoài chính sách.
- Trạng thái nghiệp vụ chỉ chuyển theo các bước hợp lệ.
- Tổng tiền và hạn mức không vượt quy tắc.
- Một thao tác nhạy cảm phải có audit record nếu contract yêu cầu.

OS và runtime không thể tự suy ra những invariant này.

### 5.6. Error handling và safe defaults

Ứng dụng quyết định khi dependency hoặc security check thất bại thì reject, retry, degrade hay fail closed. Không nên mặc định cho phép khi không thể xác minh quyền hoặc trạng thái cần thiết.

Thông báo lỗi cho client cần đủ hữu ích nhưng không tiết lộ secret, stack nội bộ hoặc thông tin hệ thống nhạy cảm.

### 5.7. Data protection

Ứng dụng cần xác định dữ liệu nào nhạy cảm, dữ liệu nào được lưu, truyền, log hoặc cache. Nó phải áp dụng retention, redaction, encryption và access policy phù hợp với nghiệp vụ.

## 6. Trách nhiệm của môi trường triển khai và vận hành

### 6.1. Host và hypervisor

Đội hạ tầng hoặc nhà cung cấp chịu trách nhiệm cấu hình host, firmware, hypervisor và phần cứng ảo hóa trong phạm vi quản lý. Một system VM có thể cô lập guest OS, nhưng không tự sửa lỗi trong ứng dụng guest.

### 6.2. Container và orchestrator

Container platform có thể cấu hình:

- Namespace và cgroup.
- CPU/memory/PID limits.
- Filesystem mount và read-only root.
- Network policy.
- Service account và identity.
- Secret/config injection.
- Image provenance và rollout.

Container thường chia sẻ kernel host. Nó không tương đương một kernel riêng như system VM, và cấu hình container sai có thể làm giảm đáng kể ranh giới cô lập.

### 6.3. Deployment artifact

Pipeline triển khai chịu trách nhiệm đưa đúng artifact vào môi trường:

- Xác minh nguồn và integrity.
- Quản lý dependency và SBOM.
- Quét lỗ hổng theo policy.
- Ký hoặc xác minh chữ ký nếu hệ thống dùng.
- Kiểm soát quyền truy cập repository.
- Giữ traceability giữa source, build và release.

### 6.4. Configuration và secrets

Nhóm vận hành cần quản lý:

- Environment variables và config file.
- Secret store và credential rotation.
- Certificate và key lifecycle.
- Network endpoint và trust store.
- Permission của file và volume.
- Debug mode và administrative interface.

Secret không nên được nhúng vào image hoặc ghi vào log. Quyền đọc secret phải được giới hạn theo service và mục đích.

### 6.5. Patching và vulnerability response

Runtime, OS, kernel, library và application đều cần quy trình cập nhật. Cần theo dõi advisory, xác định phiên bản bị ảnh hưởng, đánh giá exposure, triển khai bản vá và kiểm tra sau cập nhật.

Không cập nhật vì sợ thay đổi có thể kéo dài thời gian tồn tại của lỗ hổng. Ngược lại, cập nhật không kiểm thử có thể gây incompatibility hoặc downtime. Cần rollout có kiểm soát và khả năng rollback.

### 6.6. Monitoring và incident response

Vận hành cần phát hiện hành vi bất thường, lưu audit trail, quản lý alert và có quy trình cô lập/revoke credential/rollback khi xảy ra sự cố. Logging phải bảo vệ dữ liệu nhạy cảm và có retention phù hợp.

## 7. Authentication, authorization và identity boundary

### 7.1. Identity ở từng lớp

Một request có thể mang nhiều identity:

- Người dùng cuối.
- Process hoặc service account.
- Container workload identity.
- OS user/group.
- Database principal.
- Remote service identity.

Các identity này không tự đồng nhất. Một request của user A có thể được thực thi bởi service account của ứng dụng; ứng dụng cần giữ context của user A để áp dụng authorization nghiệp vụ.

### 7.2. Authentication không thay authorization

Xác thực thành công chỉ chứng minh một identity được nhận diện theo cơ chế đã chọn. Nó không chứng minh identity đó được phép thực hiện mọi hành động.

~~~text
Request
   |
   v
Authenticate identity
   |
   v
Authorize action + resource + context
   |
   +-- allowed --> Execute
   |
   +-- denied  --> Reject
~~~

### 7.3. Authorization tại nơi có thẩm quyền

Kiểm tra quyền nên được thực hiện ở server hoặc thành phần thực sự kiểm soát tài nguyên. Nếu database có row-level policy hoặc service downstream có authorization riêng, các lớp đó có thể bổ sung kiểm soát.

Không nên dựa vào client để quyết định user có quyền truy cập dữ liệu.

### 7.4. Confused deputy

**Confused deputy** xảy ra khi một thành phần có quyền cao thực hiện hành động thay cho caller mà không kiểm tra đúng authority của caller. Ví dụ, một service có quyền đọc mọi tenant nhận tenant ID từ request rồi trả dữ liệu mà không xác minh user có quyền với tenant đó.

Cần truyền identity/context có nguồn tin cậy và kiểm tra quyền cho đúng principal, resource và operation.

### 7.5. Service-to-service identity

Các service cần xác minh peer bằng credential hoặc workload identity phù hợp. Chỉ biết địa chỉ IP hoặc nằm trong cùng network không đủ để chứng minh service được phép gọi.

### 7.6. Credential lifetime

Token, certificate và session có lifetime. Cần expiry, rotation, revocation và xử lý khi credential bị lộ. Không giữ secret lâu hơn nhu cầu và không truyền qua boundary không cần thiết.

## 8. Capability và quyền tối thiểu

### 8.1. Capability

**Capability** là quyền hoặc token tham chiếu cho phép holder thực hiện một tập thao tác trên tài nguyên cụ thể. Capability có thể được biểu diễn bằng handle, object reference, token hoặc cơ chế của nền tảng.

Ví dụ, một module chỉ nhận handle đọc một thư mục cụ thể thay vì quyền truy cập toàn bộ filesystem.

### 8.2. Least privilege

**Principle of least privilege** yêu cầu mỗi thành phần chỉ có quyền tối thiểu cần thiết để thực hiện nhiệm vụ.

Áp dụng cho:

- OS user của process.
- Service account.
- Container capabilities.
- File và directory permissions.
- Network egress.
- Database role.
- Runtime host API.
- Plugin capability.

### 8.3. Capability khác permission toàn cục

Capability có thể giới hạn quyền theo từng tài nguyên hoặc thao tác, trong khi permission toàn cục có thể áp dụng rộng theo identity. Cả hai có thể kết hợp; capability không tự bảo đảm an toàn nếu token bị chia sẻ hoặc quyền quá rộng.

### 8.4. Permission inheritance

Process con có thể kế thừa user, group, environment, handle hoặc quyền từ process cha theo nền tảng. Khi tạo subprocess, cần chủ động giảm quyền và chỉ truyền những handle/secret cần thiết.

### 8.5. Privilege escalation

Privilege escalation là việc một thành phần đạt quyền cao hơn mức dự kiến. Nó có thể xuất phát từ lỗi cấu hình, binary có quyền đặc biệt, service account quá rộng, kernel vulnerability hoặc confused deputy.

Giảm rủi ro bằng cách giảm quyền mặc định, kiểm tra boundary, giới hạn helper có đặc quyền và audit các thao tác nhạy cảm.

## 9. Process isolation, container và virtual machine

### 9.1. Process isolation

Process riêng thường có address space và identity riêng. Đây là ranh giới mạnh hơn việc chỉ tách module trong cùng process, nhưng các process vẫn có thể chia sẻ filesystem, network, IPC hoặc quyền của cùng user.

### 9.2. Container isolation

Container thường dùng kernel host nhưng cô lập một số namespace và giới hạn tài nguyên. Container giúp đóng gói và phân tách workload, nhưng không phải ranh giới tuyệt đối trước kernel vulnerability hoặc cấu hình privileged.

### 9.3. System VM isolation

System VM cung cấp phần cứng ảo cho guest OS và thường có ranh giới hypervisor giữa guest và host. Nó có thể tăng mức cô lập so với container trong một số threat model, nhưng vẫn cần bảo vệ hypervisor, virtual device, guest OS và management plane.

### 9.4. Managed VM isolation

Managed execution VM có thể tách module hoặc isolate trong một process/runtime. Mức bảo vệ phụ thuộc việc chúng có chia sẻ address space, native API, heap, thread và host capability hay không.

Không nên đánh đồng managed VM với system VM chỉ vì cùng dùng từ VM.

### 9.5. Bảng so sánh

| Cơ chế | Thường cô lập | Không tự bảo đảm |
|---|---|---|
| Module trong cùng process | Namespace/API theo runtime nếu có | Không truy cập memory hoặc quyền process |
| Managed isolate | Một số runtime state và API | Không escape qua native/host bridge |
| Process | Address space và process state | Không chia sẻ tài nguyên qua IPC/filesystem |
| Container | Namespace và resource theo kernel | Không có kernel riêng |
| System VM | Guest OS và virtual hardware boundary | Không loại bỏ hypervisor/guest vulnerability |

### 9.6. Chọn mức cô lập theo threat model

Code nội bộ đáng tin có thể chạy trong cùng process nếu boundary được thiết kế rõ. Plugin bên thứ ba có thể cần process riêng. Code không đáng tin hoặc multi-tenant có thể cần sandbox OS hoặc VM mạnh hơn. Không có một lựa chọn phù hợp cho mọi trường hợp.

## 10. Filesystem và bảo vệ dữ liệu

### 10.1. OS thực thi quyền filesystem

OS kiểm tra quyền mở, đọc, ghi, xóa và thực thi file theo identity và policy. Runtime có thể cung cấp API tiện dụng, nhưng quyền cuối cùng thường do OS hoặc storage provider kiểm soát.

### 10.2. Ứng dụng quyết định dữ liệu nào được truy cập

Ứng dụng cần xác định file nào thuộc user/tenant nào, thao tác nào được phép và dữ liệu nào cần mã hóa hoặc retention. Quyền filesystem của process không thay thế authorization nghiệp vụ.

### 10.3. Path traversal và symlink

Khi path đến từ input, ứng dụng phải ngăn truy cập ngoài vùng cho phép. Kiểm tra chuỗi path đơn giản không đủ vì symlink, mount và TOCTOU có thể thay đổi đối tượng thực tế.

### 10.4. Temporary files

Temp file có thể chứa dữ liệu nhạy cảm. Cần tạo an toàn, quyền hạn chế, cleanup, quota và tránh ghi secret vào path hoặc log.

### 10.5. Read-only deployment

Thư mục chứa executable và library nên read-only nếu ứng dụng không cần ghi. Data, cache, temp và log nên đặt ở vùng writable riêng. Điều này giảm khả năng attacker thay binary hoặc plugin qua quyền ghi của process.

### 10.6. Backup và recovery

Backup cần bảo vệ cả tính bí mật và toàn vẹn. Phải kiểm tra quyền truy cập, encryption, retention, khả năng restore và nguy cơ backup chứa credential hoặc dữ liệu đã xóa khỏi hệ thống chính.

## 11. Network security boundary

### 11.1. Network segmentation

OS, host firewall, container network và hạ tầng có thể giới hạn kết nối giữa các workload. Chỉ mở port và route cần thiết.

### 11.2. Application protocol security

Ứng dụng chịu trách nhiệm kiểm tra:

- Message framing và length.
- Encoding và schema.
- Authentication của peer.
- Authorization cho thao tác.
- Replay hoặc duplicate semantics nếu có.
- Timeout, rate limit và input size.

Firewall không thể xác định một request HTTP có hợp lệ về nghiệp vụ hay không.

### 11.3. TLS và identity

TLS có thể bảo vệ confidentiality và integrity trên đường truyền, đồng thời xác thực peer theo cấu hình. Nhưng TLS không tự chứng minh người dùng được phép đọc một record hoặc gọi một operation.

### 11.4. Egress control

Giới hạn kết nối outbound giúp giảm khả năng một process bị khai thác gọi đến endpoint tùy ý hoặc exfiltrate dữ liệu. Ứng dụng vẫn cần kiểm soát URL, redirect, DNS resolution và nội dung request nếu nhận destination từ user.

### 11.5. SSRF và confused network boundary

Nếu ứng dụng fetch URL do người dùng cung cấp, nó có thể bị lợi dụng để truy cập địa chỉ nội bộ hoặc metadata service. Cần allowlist destination, chặn dải địa chỉ không phù hợp, kiểm tra redirect và áp dụng network egress policy ở tầng hạ tầng.

## 12. Secrets, cryptography và key management

### 12.1. Secret là tài sản có vòng đời

Secret gồm password, API key, token, private key, database credential và certificate material. Cần kiểm soát:

- Nguồn cấp.
- Quyền đọc.
- Thời gian tồn tại.
- Rotation và revocation.
- Lưu trữ và truyền tải.
- Audit access.

### 12.2. Runtime không tự quản lý mọi secret

Runtime có thể cung cấp secure storage API hoặc secret provider integration, nhưng deployment/operations thường chịu trách nhiệm cấp secret và identity; ứng dụng chịu trách nhiệm chỉ sử dụng secret đúng mục đích và không làm lộ qua log/error.

### 12.3. Cryptography cần dùng đúng contract

Ứng dụng nên dùng thư viện mật mã được duy trì và API cấp cao phù hợp. Tránh tự thiết kế thuật toán, tự sinh random yếu hoặc hard-code key.

OS/hardware có thể cung cấp random source hoặc key protection; runtime có thể cung cấp API; ứng dụng vẫn phải chọn protocol, key lifecycle và cách xác minh.

### 12.4. Encryption at rest và in transit

- Encryption in transit bảo vệ dữ liệu khi truyền qua network.
- Encryption at rest bảo vệ dữ liệu lưu trữ theo threat model.

Mã hóa không thay thế authorization. Nếu process có quyền đọc plaintext và key, attacker chiếm process có thể vẫn lấy được dữ liệu.

### 12.5. Không ghi secret vào diagnostics

Log, trace, crash dump, environment snapshot và temp file có thể chứa secret. Cần redaction, access control, retention và quy trình chia sẻ bằng chứng an toàn.

## 13. Code loading, plugin và supply chain

### 13.1. Code là input có quyền thực thi

Executable, shared library, plugin, script hoặc module đều có thể thực hiện hành động trong quyền được cấp. Nạp code từ nguồn không tin cậy tương đương mở rộng trust boundary.

### 13.2. Runtime loader

Runtime chịu trách nhiệm kiểm tra format, dependency và interface trong phạm vi hỗ trợ. Nhưng việc module load thành công không chứng minh nguồn module đáng tin hoặc hành vi module an toàn.

### 13.3. Integrity và provenance

Pipeline và deployment nên xác minh:

- Artifact đến từ nguồn/build pipeline được phép.
- Hash hoặc chữ ký khớp.
- Dependency version và nguồn package.
- Build provenance và release identity.
- Module được phép nạp theo policy.

### 13.4. Dependency vulnerability

Dependency trực tiếp và gián tiếp đều có thể chứa lỗ hổng. Cần inventory/SBOM, theo dõi advisory, đánh giá khả năng bị khai thác và cập nhật có kiểm soát.

### 13.5. Plugin boundary

Nếu plugin chạy trong cùng process, nó thường có thể tác động đến memory và quyền của host tùy runtime/native boundary. ABI ổn định chỉ định cách tương tác; nó không phải sandbox.

Nếu plugin không đáng tin, nên cân nhắc process isolation, capability-limited IPC hoặc sandbox OS thay vì chỉ dựa vào interface API.

### 13.6. JIT và executable memory

JIT runtime tạo hoặc sửa native code trong lúc chạy. Cần xem xét code signing, memory protection, W^X policy, dynamic code restrictions và nguồn bytecode. JIT không tự làm code an toàn; lỗi trong compiler hoặc verifier có thể ảnh hưởng process.

## 14. Resource exhaustion và availability

### 14.1. Availability là một thuộc tính bảo mật

Một attacker có thể không cần đọc dữ liệu nếu có thể làm hệ thống không phục vụ được request. CPU, memory, thread, file descriptor, socket, disk và queue đều là mục tiêu của resource exhaustion.

### 14.2. Runtime controls

Runtime có thể cung cấp:

- Execution timeout.
- Instruction hoặc task budget.
- Heap quota.
- Stack limit.
- Module count limit.
- Cancellation.
- Queue hoặc worker policy.

Các kiểm soát này chỉ bao phủ tài nguyên mà runtime quản lý.

### 14.3. OS và deployment controls

OS/container có thể đặt CPU, memory, PID, file descriptor và disk limits. Network layer có thể áp rate limit hoặc connection policy.

### 14.4. Application controls

Ứng dụng cần giới hạn:

- Request size.
- Pagination và query complexity.
- Upload size.
- Retry count.
- Tenant quota.
- Concurrent operation.
- Timeout tổng thể.
- Expensive feature và background job.

### 14.5. Backpressure và load shedding

Khi không đủ capacity, hệ thống nên giảm tốc, từ chối hoặc trì hoãn công việc theo policy. Nhận vô hạn rồi để queue tăng có thể dẫn đến cascading failure.

### 14.6. Fairness và noisy neighbor

Trong multi-tenant system, một tenant có thể chiếm CPU, memory, connection hoặc queue. Quota và scheduling cần bảo vệ các tenant khác, đồng thời tránh để một tenant bị starvation.

## 15. Audit, logging và observability

### 15.1. Mỗi lớp quan sát một phần khác nhau

- Runtime có thể ghi nhận module load, verification failure, exception, JIT event và runtime resource.
- OS có thể ghi nhận process start/exit, permission denial, OOM kill và system audit event.
- Ứng dụng có thể ghi nhận identity, authorization decision, business operation và data access.
- Deployment platform có thể ghi nhận image, config change, rollout, secret access và policy violation.

Không một lớp log nào tự cung cấp toàn bộ câu chuyện.

### 15.2. Audit trail cho hành động nhạy cảm

Ứng dụng nên ghi nhận ai thực hiện hành động nào, trên tài nguyên nào, kết quả ra sao và correlation ID nào liên quan, theo yêu cầu bảo mật và privacy.

Audit log cần có integrity, access control và retention phù hợp. Không ghi password, token hoặc plaintext nhạy cảm nếu không cần.

### 15.3. Correlation giữa các lớp

Để điều tra, nên nối:

- Request/correlation ID.
- Process/container identity.
- Runtime/module identity.
- OS event hoặc service identity.
- Deployment version.
- Timestamp và sequence phù hợp.

Timestamp giữa các host có thể lệch; cần hiểu clock source và dùng trace/sequence để hỗ trợ dựng timeline.

### 15.4. Diagnostics không được trở thành đường rò rỉ

Debug endpoint, profiler, dump và log có thể tiết lộ cấu hình, dữ liệu hoặc secret. Chúng cần quyền truy cập hạn chế, thời gian bật có kiểm soát và retention phù hợp.

### 15.5. Incident response

Khi có sự cố, quy trình có thể gồm:

1. Xác định phạm vi và tài sản bị ảnh hưởng.
2. Cô lập workload hoặc thu hồi credential nếu cần.
3. Giữ lại bằng chứng an toàn.
4. Xác định runtime/OS/application/deployment layer liên quan.
5. Vá hoặc rollback thành phần.
6. Kiểm tra integrity và khôi phục dữ liệu.
7. Theo dõi tái phát và cập nhật threat model.

## 16. Shared responsibility matrix

| Kiểm soát | Runtime | OS/Kernel | Ứng dụng | Deployment/Operations |
|---|---|---|---|---|
| Nạp và kiểm tra module | Format, verifier, loader nếu có | Bảo vệ file/process và executable memory | Chọn nguồn code được phép | Cấp artifact, integrity và policy |
| Memory protection | Managed checks/heap policy nếu có | Virtual memory và page permissions | Tránh logic gây lộ dữ liệu | Cấu hình limit và isolation |
| Process identity | Có thể expose context | User, group, credential, token | Ánh xạ identity vào nghiệp vụ | Cấp service account và quyền |
| Authentication | API/helper nếu có | Cơ chế OS identity | Xác minh user/service | Identity provider và credential |
| Authorization | Module capability nếu có | File/socket/system permission | Quyền nghiệp vụ và data access | Role, policy và secret scope |
| Filesystem | Path/resource API | Permission, mount, handle | Path validation và data policy | Volume, ownership, read-only |
| Network | Runtime API/transport | Socket, firewall primitives | Protocol, peer auth, request policy | Segmentation, egress và TLS config |
| Secrets | Secure API nếu có | OS key store/permission | Không lộ và dùng đúng mục đích | Secret provisioning/rotation |
| Resource limits | VM/task/heap limits nếu có | CPU, memory, PID, FD | Request/tenant budget | Container quota và capacity |
| Updates | Runtime patch | OS/kernel patch | App/dependency patch | Rollout, verification, rollback |
| Audit | Runtime events | System audit | Identity và business events | Central collection/retention |

Ma trận này là khung phân công, không phải quy định cố định cho mọi tổ chức. Cần ghi rõ owner thực tế cho từng kiểm soát và kiểm tra xem có khoảng trống trách nhiệm hay không.

## 17. Ví dụ tổng hợp: host chạy plugin bên thứ ba

Một ứng dụng host cho phép nạp plugin để xử lý tài liệu do khách hàng gửi. Plugin được cung cấp bởi một nhà phát triển khác và có thể gọi một số dịch vụ của host.

### 17.1. Trust boundary

Các boundary chính:

- Client gửi tài liệu và yêu cầu.
- Host xác thực người dùng và kiểm tra quyền.
- Runtime nạp và thực thi plugin.
- Plugin gọi host API.
- Process truy cập filesystem và network qua OS.
- Deployment cấp identity, secret và resource limits.

### 17.2. Runtime responsibility

Runtime kiểm tra artifact format, version và bytecode theo contract. Nếu có isolate hoặc capability API, runtime chỉ cấp những thao tác plugin được phép dùng. Runtime cũng ghi nhận load failure và execution error.

### 17.3. OS responsibility

Host chạy bằng service account không có quyền quản trị. Filesystem chứa executable và plugin được bảo vệ; dữ liệu tạm nằm trong vùng riêng. Container hoặc process boundary giới hạn memory, CPU, file handle và network.

### 17.4. Application responsibility

Host xác thực user, kiểm tra quyền trên tài liệu và chỉ truyền dữ liệu plugin cần. API không cho plugin tự chọn đường dẫn tùy ý hoặc truy cập tenant khác. Host kiểm tra output trước khi lưu và audit hành động nhạy cảm.

### 17.5. Deployment responsibility

Pipeline xác minh nguồn plugin, version, signature hoặc integrity theo policy. Secret được cấp qua secret store; network egress chỉ mở đến dependency cần thiết; runtime và OS được cập nhật.

### 17.6. Khi plugin bị xâm phạm

Nếu plugin chạy trong cùng process với quyền của host, nó có thể có ảnh hưởng lớn dù API công khai nhỏ. Có thể cần chuyển plugin sang process riêng, giao tiếp qua IPC có schema và capability hẹp, đồng thời áp dụng OS sandbox.

Ví dụ cho thấy interface API, bytecode verification và process isolation là các kiểm soát khác nhau; không kiểm soát nào thay thế toàn bộ các lớp còn lại.

## 18. Chọn mức cô lập theo loại workload

| Workload | Mức kiểm soát thường cần xem xét |
|---|---|
| Code nội bộ đáng tin trong một ứng dụng | Runtime contract, least privilege của process, validation và secure configuration |
| Plugin từ nhà cung cấp | ABI/API boundary, integrity, capability hạn chế, process isolation tùy trust |
| Script hoặc module do user cung cấp | Sandbox có giới hạn tài nguyên, host API allowlist, process/OS isolation mạnh |
| Multi-tenant workload | Identity riêng, data authorization, quota, network/filesystem isolation |
| Helper có đặc quyền | Interface nhỏ, xác thực caller, audit, privilege separation |
| Job xử lý file không tin cậy | Parser an toàn, timeout, size limit, temp isolation và sandbox |
| Workload native hoặc driver | OS permissions, memory protection, code provenance và patching |

Đây là điểm xuất phát để đánh giá, không phải một cấu hình mặc định áp dụng cho mọi sản phẩm. Mức cô lập cần dựa vào khả năng code tác động đến tài sản và hậu quả nếu code bị khai thác.

## 19. Các lỗi phân định trách nhiệm thường gặp

| Nhận định sai | Vì sao sai | Trách nhiệm cần làm rõ |
|---|---|---|
| Runtime đã verify nên module an toàn | Verification chỉ kiểm tra tập quy tắc cụ thể | Runtime kiểm tra contract; ứng dụng giới hạn API và quyền |
| Process riêng là không thể truy cập dữ liệu khác | Process vẫn có quyền theo identity và IPC | OS permission và application authorization |
| Container là một OS riêng | Container thường chia sẻ kernel host | Deployment cấu hình namespace, quota và host security |
| TLS nghĩa là user được phép truy cập | TLS bảo vệ kênh và peer identity, không quyết định quyền nghiệp vụ | Ứng dụng authorization |
| User đã đăng nhập thì được gọi mọi API | Authentication không thay authorization | Ứng dụng kiểm tra action/resource/context |
| Plugin API nhỏ nghĩa là plugin bị cô lập | Plugin cùng process có thể có quyền process | Runtime capability hoặc process sandbox |
| GC sẽ giải phóng mọi tài nguyên an toàn | Native resource cần close/dispose theo lifetime | Runtime và ứng dụng quản lý resource |
| OS firewall ngăn mọi request nguy hiểm | Firewall không hiểu mọi semantics nghiệp vụ | Ứng dụng validate protocol và input |
| Secret trong environment luôn an toàn | Environment có thể bị kế thừa hoặc lộ qua diagnostics | Operations cấp secret; app bảo vệ usage/log |
| Cập nhật application là đủ | Runtime, OS và dependency cũng có lỗ hổng | Mỗi owner duy trì lớp mình quản lý |
| Log của runtime đủ điều tra mọi sự cố | Runtime không biết mọi business action hoặc OS event | Correlate runtime, OS, app và deployment logs |
| Nhiều lớp kiểm soát tự động tạo defense in depth | Các lớp có thể cùng phụ thuộc một giả định hoặc credential | Kiểm tra tính độc lập và coverage của controls |

## 20. Quy trình đánh giá trách nhiệm bảo mật

1. **Liệt kê tài sản.** Dữ liệu, credential, code, runtime state, service và resource.
2. **Vẽ trust boundary.** Client, application, runtime, OS, host, service và plugin.
3. **Xác định threat source.** User, code bên thứ ba, dependency, process khác hoặc operator error.
4. **Ghi security objective.** Confidentiality, integrity, availability, accountability.
5. **Phân lớp kiểm soát.** Runtime làm gì, OS làm gì, app làm gì, deployment làm gì?
6. **Xác định owner.** Ai triển khai, cấu hình, giám sát và vá?
7. **Kiểm tra quyền thực tế.** Identity, capability, filesystem, network và resource quota.
8. **Kiểm tra đường thoát.** FFI, native code, IPC, shared memory, plugin và privileged helper.
9. **Kiểm thử boundary.** Permission denial, malformed input, resource exhaustion và module không tin cậy.
10. **Kiểm tra observability.** Log/audit có đủ nối các lớp mà không lộ secret?
11. **Chuẩn bị response.** Revoke, isolate, patch, rollback và restore.
12. **Rà soát khi kiến trúc đổi.** Thêm runtime, plugin, container, service hoặc dependency đều có thể tạo boundary mới.

## 21. Checklist trước khi đưa workload vào vận hành

- Threat model có xác định tài sản và trust boundary?
- Runtime thực sự cung cấp verifier, memory check hoặc sandbox nào?
- Có native bridge hoặc host API nào vượt qua managed boundary?
- Module/code được nạp từ nguồn nào và được xác minh ra sao?
- Process chạy bằng identity có quyền tối thiểu?
- Container hoặc VM được cấu hình với quota và isolation phù hợp?
- Filesystem và temp path có quyền hạn chế?
- Network egress và ingress chỉ mở cần thiết?
- Authentication và authorization được kiểm tra ở server?
- Data access có kiểm tra tenant/resource ownership?
- Secrets có nguồn cấp, rotation và revocation?
- Log, trace, dump và audit có tránh lộ dữ liệu nhạy cảm?
- Runtime, OS, dependency và application có lịch cập nhật?
- Resource exhaustion có timeout, quota, backpressure và load shedding?
- Plugin hoặc code không tin cậy có process boundary phù hợp?
- Có quy trình incident response, rollback và restore?
- Owner cho từng security control đã được chỉ định?

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao bảo mật là trách nhiệm của nhiều lớp?

**Trả lời:** Vì runtime, OS, ứng dụng và deployment kiểm soát những tài nguyên và quyết định khác nhau. Một lớp không hiểu hoặc không thể thực thi mọi quy tắc của lớp khác.

**Câu 2.** Runtime verifier có chứng minh module an toàn không?

**Trả lời:** Không. Verifier chỉ kiểm tra các quy tắc cụ thể như cấu trúc, type hoặc control flow; module vẫn có thể có logic gây hại hoặc dùng host API được cấp quá rộng.

**Câu 3.** OS process isolation bảo vệ điều gì?

**Trả lời:** Nó thường tách address space và process state, nhưng không tự quyết định quyền nghiệp vụ đối với dữ liệu hoặc service được process truy cập.

**Câu 4.** Vì sao ứng dụng phải chịu trách nhiệm authorization?

**Trả lời:** Ứng dụng hiểu identity, tài nguyên và quy tắc nghiệp vụ; OS thường chỉ thấy process identity và quyền hệ thống.

**Câu 5.** Authentication khác authorization thế nào?

**Trả lời:** Authentication xác minh danh tính; authorization quyết định danh tính đó được phép thực hiện hành động nào trên tài nguyên nào.

**Câu 6.** Capability và least privilege hỗ trợ nhau ra sao?

**Trả lời:** Capability cấp quyền cụ thể trên tài nguyên; least privilege yêu cầu chỉ cấp những quyền tối thiểu cần cho nhiệm vụ.

**Câu 7.** Container có tương đương system VM không?

**Trả lời:** Không. Container thường chia sẻ kernel host, còn system VM cung cấp phần cứng ảo và guest OS riêng.

**Câu 8.** Vì sao plugin chạy cùng process có thể nguy hiểm?

**Trả lời:** Plugin có thể tác động đến memory và quyền của process host tùy runtime/native boundary; interface nhỏ không tự tạo sandbox.

**Câu 9.** TLS có thay thế authorization không?

**Trả lời:** Không. TLS bảo vệ kênh và có thể xác thực peer; ứng dụng vẫn phải quyết định quyền truy cập nghiệp vụ.

**Câu 10.** Vì sao secret không nên được ghi vào log hoặc dump?

**Trả lời:** Log và dump thường được lưu, sao chép hoặc chia sẻ qua nhiều hệ thống; secret bị lộ có thể cho phép truy cập trái phép.

**Câu 11.** Ai chịu trách nhiệm cập nhật runtime và OS?

**Trả lời:** Tùy mô hình vận hành, nhà cung cấp phát hành bản vá và owner của môi trường triển khai chịu trách nhiệm theo dõi, áp dụng, kiểm thử và xác minh cập nhật.

**Câu 12.** Resource limit có phải chỉ là tối ưu hiệu năng?

**Trả lời:** Không. Quota và timeout còn hạn chế denial of service và containment tác động của workload bất thường.

**Câu 13.** Vì sao cần correlate log giữa runtime, OS và ứng dụng?

**Trả lời:** Mỗi lớp chỉ quan sát một phần sự kiện; correlation giúp dựng timeline và xác định boundary nơi lỗi hoặc hành động xảy ra.

**Câu 14.** Khi nào cần process isolation cho plugin?

**Trả lời:** Khi plugin không đủ tin cậy hoặc hậu quả nếu plugin bị khai thác vượt quá mức có thể chấp nhận trong cùng process; cần đánh giá thêm IPC, OS sandbox và capability.

## 23. Tóm lược tư duy

Runtime quản lý cách code được nạp, xác minh và thực thi trong phạm vi mà nó cung cấp. Hệ điều hành quản lý process identity, memory protection, filesystem, network và resource limits ở cấp hệ thống. Ứng dụng hiểu identity người dùng, quy tắc nghiệp vụ, input, authorization và dữ liệu cần bảo vệ. Deployment/operations chịu trách nhiệm cấu hình host, container, secrets, artifact, network policy, cập nhật và incident response.

Các lớp này không thay thế nhau. Bytecode verification không chứng minh logic an toàn; process isolation không thay authorization; TLS không chứng minh user có quyền; container không phải kernel riêng; ABI hoặc plugin interface không tự tạo sandbox. Cần xác định trust boundary, quyền thực tế và đường gọi native/host để biết một thành phần có thể tác động đến đâu.

Defense in depth hiệu quả khi mỗi lớp có kiểm soát phù hợp, owner rõ ràng và các kiểm soát bổ sung cho nhau. Hãy lập threat model, cấp least privilege, giới hạn tài nguyên, bảo vệ secret, kiểm tra code/dependency, audit hành động nhạy cảm và chuẩn bị cập nhật/phục hồi. Đây là nền tảng để nhận diện trách nhiệm bảo mật thuộc runtime, hệ điều hành và ứng dụng trong runtime của chương trình và phần mềm nói chung.
