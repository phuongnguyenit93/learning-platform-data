# So sánh máy vật lý, máy ảo và container theo ranh giới thực thi

Một ứng dụng có thể chạy trực tiếp trên máy chủ, trong một máy ảo hoặc trong container. Cả ba cách đều cung cấp CPU, bộ nhớ, lưu trữ và mạng cho chương trình, nhưng chúng tạo ranh giới thực thi ở những lớp khác nhau. Máy ảo mô phỏng một máy tính phần cứng để chạy hệ điều hành khách riêng. Container cô lập các tiến trình ở cấp hệ điều hành và thường dùng chung kernel với máy chủ. Máy vật lý cung cấp tài nguyên phần cứng thật, trên đó có thể chạy hệ điều hành trực tiếp hoặc một hypervisor.

Hiểu ranh giới này giúp giải thích vì sao máy ảo thường cô lập hệ điều hành tốt hơn container, vì sao container khởi động nhanh và có mật độ triển khai cao, cũng như vì sao một lỗi kernel có thể ảnh hưởng tới nhiều container cùng lúc. Đây là kiến thức nền tảng để lựa chọn cách triển khai, phân bổ tài nguyên, thiết kế bảo mật và chẩn đoán hiệu năng trong hệ thống hiện đại.

## 1. Ba khái niệm và ranh giới thực thi

### Máy vật lý

Máy vật lý (physical machine hoặc bare metal) là máy tính có CPU, RAM, thiết bị lưu trữ, bộ điều khiển mạng và các thiết bị phần cứng thật. Hệ điều hành chạy trên máy quản lý tiến trình, bộ nhớ, thiết bị và quyền truy cập tài nguyên. Ứng dụng chạy như tiến trình của hệ điều hành đó.

Nếu máy vật lý chạy Linux trực tiếp, các tiến trình ứng dụng sử dụng syscall của kernel Linux. Kernel điều phối CPU, ánh xạ bộ nhớ ảo sang bộ nhớ vật lý, quản lý file system và điều khiển thiết bị qua driver. Ứng dụng không nhất thiết truy cập phần cứng trực tiếp; hệ điều hành vẫn là lớp quản lý và bảo vệ chính.

Máy vật lý cũng có thể chạy một hypervisor trên phần cứng. Khi đó, phần cứng là nền tảng cho nhiều máy ảo. Vì vậy, “máy vật lý” mô tả nền tảng phần cứng, còn “máy ảo” và “container” mô tả các môi trường thực thi được tạo trên nền tảng đó.

### Máy ảo

Máy ảo (virtual machine — VM) là một môi trường máy tính được hypervisor cung cấp. Mỗi VM nhìn thấy một tập phần cứng ảo như CPU ảo (vCPU), RAM ảo, ổ đĩa ảo, card mạng ảo và firmware ảo. Bên trong VM có một hệ điều hành khách (guest OS) với kernel riêng.

Khi ứng dụng trong VM gọi syscall, syscall được xử lý bởi kernel của guest OS. Hypervisor phân chia hoặc ánh xạ tài nguyên phần cứng thật cho các VM và xử lý những thao tác cần ảo hóa. Một VM có thể chạy hệ điều hành khác với hệ điều hành quản lý của máy chủ, miễn là kiến trúc CPU và hypervisor hỗ trợ.

### Container

Container là một môi trường chạy tiến trình được cô lập bằng các cơ chế của kernel hệ điều hành. Trên Linux, các cơ chế quan trọng gồm namespaces để tạo góc nhìn riêng về tiến trình, mạng, mount, IPC và người dùng; cgroups để theo dõi và giới hạn mức dùng CPU, bộ nhớ, I/O và số tiến trình.

Container thường có filesystem root riêng và bộ thư viện, chương trình riêng, nhưng các tiến trình bên trong vẫn dùng kernel của máy chủ. Container không chứa một kernel Linux độc lập theo cách VM chứa guest OS. Vì thế, container image có thể đóng gói user space của ứng dụng nhưng vẫn cần kernel tương thích trên host.

### Sơ đồ các lớp

```text
Máy vật lý chạy ứng dụng trực tiếp
+--------------------------------------------------+
| Ứng dụng A        Ứng dụng B                      |
| Tiến trình        Tiến trình                      |
|------------------- Hệ điều hành / kernel ---------|
| CPU, RAM, ổ đĩa, thiết bị mạng thật               |
+--------------------------------------------------+

Máy vật lý chạy hypervisor và các VM
+--------------------------------------------------+
| VM 1                       | VM 2                 |
| Ứng dụng                   | Ứng dụng              |
| Guest OS + kernel riêng    | Guest OS + kernel riêng|
|----------------------------+----------------------|
|              Hypervisor / VMM                     |
| CPU, RAM, ổ đĩa, thiết bị mạng thật               |
+--------------------------------------------------+

Máy vật lý chạy các container
+--------------------------------------------------+
| Container A              | Container B           |
| Ứng dụng + user space    | Ứng dụng + user space |
| Namespace / cgroup       | Namespace / cgroup    |
|-------------------------- Kernel host -------------|
| CPU, RAM, ổ đĩa, thiết bị mạng thật               |
+--------------------------------------------------+
```

Sơ đồ đơn giản hóa kiến trúc. Trong triển khai thực tế, máy chủ có thể chạy nhiều lớp cùng lúc, chẳng hạn container nằm bên trong VM, hoặc một hypervisor có tiến trình quản lý chạy trong hệ điều hành host.

## 2. Hypervisor tạo và quản lý máy ảo

Hypervisor, còn gọi là virtual machine monitor (VMM), tạo môi trường phần cứng ảo và phân phối tài nguyên vật lý cho VM. Có hai kiểu kiến trúc thường được nhắc đến:

- **Type 1 (bare-metal):** hypervisor chạy trực tiếp trên phần cứng hoặc chiếm vai trò lớp quản lý nền tảng. Ví dụ triển khai gồm VMware ESXi và Microsoft Hyper-V. KVM được tích hợp sâu vào kernel Linux và thường được vận hành như nền tảng hypervisor Type 1.
- **Type 2 (hosted):** hypervisor chạy như phần mềm trên một hệ điều hành host thông thường. Ví dụ gồm VirtualBox và VMware Workstation.

Sự phân loại Type 1/Type 2 mô tả kiến trúc triển khai. Trong thực tế, một số sản phẩm có thành phần quản lý hoặc driver chạy ở nhiều lớp, nên không nên chỉ dựa vào tên sản phẩm để suy ra toàn bộ đường đi của I/O.

### CPU ảo

Hypervisor cấp một hoặc nhiều vCPU cho mỗi VM. Bộ lập lịch của hypervisor ánh xạ vCPU lên các CPU logic của máy thật. Một VM có 4 vCPU không có nghĩa nó sở hữu độc quyền 4 lõi vật lý; nhiều VM có thể tranh chấp CPU nếu tổng nhu cầu vượt năng lực host.

Các phần mở rộng ảo hóa của CPU như Intel VT-x và AMD-V giúp guest chạy nhiều lệnh trực tiếp trên CPU trong khi hypervisor vẫn kiểm soát các thao tác nhạy cảm. Điều này làm giảm chi phí mô phỏng phần cứng bằng phần mềm. Tuy nhiên, hiệu năng vẫn phụ thuộc số vCPU, mức tranh chấp, lịch chạy, cache và cách ứng dụng sử dụng CPU.

### Bộ nhớ ảo

Guest OS quản lý không gian địa chỉ ảo của tiến trình và ánh xạ chúng tới địa chỉ vật lý mà guest nhìn thấy. Hypervisor tiếp tục ánh xạ bộ nhớ vật lý của guest sang RAM thật của host. Phần cứng hỗ trợ dịch địa chỉ hai cấp, ví dụ EPT trên Intel hoặc NPT trên AMD, để giảm chi phí của quá trình này.

Host có thể cấp phát RAM cho VM theo cấu hình cố định hoặc dùng các kỹ thuật như ballooning và overcommit. Overcommit cho phép tổng RAM cấu hình cho các VM lớn hơn RAM vật lý, dựa trên giả định rằng không phải VM nào cũng sử dụng tối đa cùng lúc. Nếu giả định sai, host có thể phải thu hồi bộ nhớ, swap hoặc gặp áp lực bộ nhớ nghiêm trọng.

### Thiết bị và I/O ảo

Ổ đĩa VM thường là file hoặc vùng block được hypervisor trình bày như ổ đĩa ảo. Card mạng ảo kết nối VM tới virtual switch hoặc bridge. Driver paravirtualized như virtio cho phép guest trao đổi I/O với hypervisor qua giao diện tối ưu hơn thiết bị giả lập phần cứng cũ.

Trong một số trường hợp, thiết bị PCI có thể được chuyển trực tiếp cho VM qua cơ chế passthrough và IOMMU. Cách này giảm một số lớp xử lý I/O, nhưng có thể làm giảm tính linh hoạt khi di chuyển VM và cần cấu hình phần cứng, driver cùng nhóm cô lập DMA phù hợp.

## 3. Container cô lập tiến trình ở cấp hệ điều hành

Container không cần khởi động một kernel riêng cho mỗi môi trường. Runtime tạo các tiến trình với namespace, cgroup, filesystem và chính sách bảo mật thích hợp. Trên Linux, một số thành phần chính là:

| Cơ chế | Vai trò |
|---|---|
| PID namespace | Tạo góc nhìn riêng về cây tiến trình và PID |
| Network namespace | Tạo ngăn xếp mạng, interface, route và bảng cổng riêng |
| Mount namespace | Cô lập các điểm mount và góc nhìn filesystem |
| IPC namespace | Cô lập một số đối tượng giao tiếp liên tiến trình |
| UTS namespace | Cho phép tên host và domain name riêng |
| User namespace | Ánh xạ UID/GID trong container sang UID/GID trên host |
| cgroups | Theo dõi và giới hạn CPU, bộ nhớ, I/O và số tiến trình |
| Capabilities | Chia nhỏ quyền quản trị của tiến trình thay vì cấp toàn bộ quyền root |
| seccomp và LSM | Giới hạn syscall và áp dụng chính sách bảo mật như AppArmor hoặc SELinux |

Namespaces thay đổi những gì tiến trình nhìn thấy; cgroups kiểm soát lượng tài nguyên mà nhóm tiến trình có thể sử dụng. Hai cơ chế này bổ sung cho nhau. Chỉ tạo namespace không tự động giới hạn CPU hoặc RAM, và chỉ đặt cgroup không tạo ra góc nhìn tiến trình hay mạng riêng.

### Image, container và runtime

Container image là mẫu filesystem bất biến gồm các lớp (layer), thường chứa chương trình, thư viện và cấu hình mặc định. Khi khởi chạy image, runtime tạo container với lớp ghi riêng và cấu hình cô lập. Thay đổi trong lớp ghi của container thường mất khi container bị xóa; dữ liệu cần tồn tại lâu dài nên được lưu ở volume hoặc hệ thống lưu trữ bên ngoài.

Trong hệ sinh thái OCI, image format mô tả cách đóng gói image và runtime specification mô tả cấu hình thực thi. Công cụ như Docker thường cung cấp giao diện xây dựng, phân phối và chạy container; containerd quản lý vòng đời container; runc là một runtime cấp thấp có thể tạo tiến trình container theo cấu hình OCI. Các thành phần có thể khác nhau tùy nền tảng và phiên bản.

```text
Container image
  - ứng dụng
  - thư viện user space
  - cấu hình và metadata
          |
          v
Container runtime
  - tạo filesystem root
  - thiết lập namespace và cgroup
  - áp dụng capability / seccomp / LSM
          |
          v
Tiến trình container dùng kernel host
```

Container không phải một máy tính nhỏ có BIOS và kernel riêng. Về bản chất, nó là một hoặc nhiều tiến trình được hệ điều hành chạy với một tập ranh giới và chính sách riêng.

## 4. So sánh ranh giới thực thi và mức cô lập

Ranh giới cô lập quyết định thành phần nào được tách riêng và thành phần nào còn dùng chung. Đây là khác biệt quan trọng nhất khi so sánh ba mô hình.

| Thành phần | Máy vật lý chạy trực tiếp | Máy ảo | Container |
|---|---|---|---|
| Phần cứng | Phần cứng thật của máy | Phần cứng ảo do hypervisor trình bày | Phần cứng của host được kernel host quản lý |
| Kernel | Kernel của OS trên máy | Mỗi VM có guest kernel riêng | Dùng chung kernel host |
| User space | Cài trên OS của máy | User space riêng trong guest OS | User space riêng theo image/root filesystem |
| Tiến trình | Tiến trình của OS host | Tiến trình của guest OS | Tiến trình host được đặt trong namespace/cgroup |
| Ranh giới chính | OS và phần cứng của máy | Hypervisor và guest OS | Cơ chế cô lập của kernel host |
| Khởi động môi trường | Khởi động máy/OS | Khởi động guest OS | Tạo và khởi chạy tiến trình |
| Kernel khác nhau giữa workload | Có thể bằng cách cài OS khác khi khởi động máy | Có thể giữa các VM trên cùng host | Không theo cách độc lập trên cùng host |

Máy ảo tạo ranh giới ở lớp phần cứng ảo và hệ điều hành khách. Nếu một tiến trình trong VM làm hỏng guest kernel, các VM khác thường vẫn hoạt động vì chúng có kernel và bộ nhớ guest riêng, dù lỗi hypervisor hoặc phần cứng host vẫn có thể ảnh hưởng tất cả.

Container tạo ranh giới trong cùng một kernel. Nếu một tiến trình container bị lỗi, các tiến trình khác thường vẫn tiếp tục chạy. Nhưng lỗ hổng nghiêm trọng trong kernel host có thể vượt qua ranh giới container và ảnh hưởng các container khác hoặc host. Do đó, container thường cung cấp mức cô lập nhẹ hơn VM khi xét đến ranh giới kernel.

Máy vật lý chạy ứng dụng trực tiếp tránh lớp hypervisor cho workload đó, nhưng không có nghĩa mọi ứng dụng trên máy được cô lập mạnh. Các tiến trình vẫn phụ thuộc chính sách quyền, user, filesystem, network và kernel của cùng hệ điều hành. Nếu cần chia tách workload trên một máy vật lý, vẫn có thể kết hợp VM hoặc container.

## 5. Hiệu năng, mật độ và thời gian khởi động

Không có một thứ tự hiệu năng đúng cho mọi ứng dụng. Chi phí phụ thuộc CPU, bộ nhớ, I/O, driver, cấu hình và mức tranh chấp tài nguyên.

### CPU

Ứng dụng chạy trực tiếp trên OS thường tránh được lớp lập lịch vCPU của hypervisor. VM hiện đại có thể đạt hiệu năng CPU gần native nhờ hỗ trợ ảo hóa phần cứng. Container thường có chi phí CPU nhỏ vì syscall đi vào kernel host và không phải chuyển qua một guest kernel khác. Tuy nhiên, giới hạn CPU của cgroup và mức tranh chấp trên host vẫn ảnh hưởng thông lượng và độ trễ.

### Bộ nhớ

VM cần RAM cho guest OS, kernel, dịch vụ nền và ứng dụng. Một số bộ nhớ có thể được chia sẻ hoặc thu hồi tùy nền tảng, nhưng mỗi VM vẫn có chi phí vận hành hệ điều hành riêng. Container dùng chung kernel nên thường có mật độ cao hơn khi nhiều workload có nhu cầu vừa phải. Dù vậy, mỗi container vẫn tiêu thụ bộ nhớ cho tiến trình, page cache, filesystem và buffer; đặt giới hạn quá thấp có thể khiến tiến trình bị OOM kill.

### I/O và mạng

VM có thể chịu chi phí qua virtual device, virtual switch và đường xử lý I/O của hypervisor. Driver paravirtualized, offload và passthrough có thể giảm chi phí. Container thường dùng trực tiếp các đường I/O của kernel host, nhưng overlay filesystem, network namespace, virtual Ethernet pair, bridge hoặc overlay network vẫn có chi phí riêng.

### Khởi động và mật độ

Container thường khởi chạy nhanh vì runtime tạo tiến trình thay vì boot một hệ điều hành đầy đủ. VM phải khởi động firmware ảo, kernel guest và các dịch vụ hệ điều hành, nên thường mất nhiều thời gian và RAM hơn. Thời gian thực tế phụ thuộc image, ứng dụng, cache và nền tảng; không nên xem các con số benchmark của một môi trường là quy luật chung.

Máy vật lý chạy trực tiếp có thể đạt hiệu năng cao và tránh overhead ảo hóa, nhưng thường khó chia sẻ linh hoạt giữa nhiều workload độc lập. VM tạo ranh giới mạnh và hỗ trợ cấp phát tài nguyên theo máy. Container cho mật độ cao và triển khai nhanh, phù hợp với nhiều dịch vụ nhỏ hoặc workload cần co giãn nhanh.

## 6. Tính tương thích và khả năng di chuyển

VM đóng gói một hệ điều hành khách cùng ổ đĩa ảo và cấu hình phần cứng ảo. Điều này cho phép chuyển một VM giữa các máy chủ có hypervisor và kiến trúc tương thích. Live migration có thể chuyển trạng thái của VM đang chạy giữa các host, nhưng cần điều kiện phù hợp về CPU, mạng, lưu trữ và cấu hình hypervisor.

Container image đóng gói user space của ứng dụng, không đóng gói kernel host. Vì vậy, image có tính di động cao giữa các host có runtime tương thích và kernel đáp ứng yêu cầu của ứng dụng. Một image Linux cần kernel Linux phù hợp; không thể mặc nhiên chạy native trên kernel Windows chỉ vì image được đóng gói theo OCI. Nền tảng desktop có thể dùng VM Linux bên dưới để chạy Linux container.

Một số giới hạn tương thích cần lưu ý:

- Kiến trúc CPU phải tương thích hoặc có cơ chế giả lập phù hợp, ví dụ image `amd64` và host `arm64` không tự động tương đương.
- Ứng dụng container có thể phụ thuộc syscall, tính năng kernel hoặc module mà host không hỗ trợ.
- Ứng dụng cần kernel riêng, module kernel riêng hoặc quyền truy cập thiết bị đặc biệt thường phù hợp hơn khi đặt trong VM hoặc máy vật lý.
- VM có thể chạy nhiều bản phân phối hoặc phiên bản kernel khác nhau trên cùng host, miễn là hypervisor hỗ trợ guest đó.

## 7. Mạng và lưu trữ trong từng mô hình

### Mạng

Trên máy vật lý, ứng dụng sử dụng interface mạng mà hệ điều hành quản lý. Trong VM, card mạng ảo thường nối với virtual switch; hypervisor chuyển frame giữa VM, mạng ngoài và các VM khác theo cấu hình. Trong container, network namespace tạo interface và bảng route riêng. Runtime có thể nối container vào bridge qua cặp veth, gán địa chỉ IP, ánh xạ cổng hoặc tham gia overlay network.

Ví dụ, hai container có thể có cùng số cổng nội bộ vì chúng ở các network namespace khác nhau. Để truy cập từ bên ngoài, runtime hoặc nền tảng điều phối cần ánh xạ cổng host tới cổng container. Với VM, mỗi guest thường có địa chỉ MAC/IP của vNIC và chính sách mạng riêng trên virtual switch.

### Lưu trữ

Máy vật lý có thể dùng filesystem hoặc block device do OS quản lý. VM nhìn thấy ổ đĩa ảo; dữ liệu có thể nằm trong file image, logical volume hoặc storage backend từ xa. Snapshot VM ghi lại trạng thái đĩa tại một thời điểm, nhưng không mặc nhiên thay thế backup nhất quán với ứng dụng.

Container image thường bất biến trong lúc triển khai. Lớp ghi của container có vòng đời gắn với container, vì vậy dữ liệu quan trọng cần lưu ở volume, bind mount hoặc dịch vụ lưu trữ bên ngoài. Khi container được thay thế trong quá trình cập nhật, dữ liệu ngoài container vẫn có thể tồn tại nếu volume được quản lý đúng.

## 8. Bảo mật và phạm vi ảnh hưởng khi có sự cố

Ranh giới thực thi cũng là một phần của mô hình đe dọa. Không mô hình nào tự động bảo đảm an toàn nếu cấu hình quyền, mạng, cập nhật và quản trị không phù hợp.

### Máy vật lý

Máy vật lý cung cấp khả năng kiểm soát phần cứng trực tiếp và có thể phù hợp với workload cần thiết bị đặc thù. Nhưng nếu nhiều ứng dụng dùng chung một OS, lỗ hổng kernel, quyền quản trị bị chiếm hoặc cấu hình sai có thể ảnh hưởng toàn bộ workload trên máy. Phân quyền người dùng, sandbox, MAC, cập nhật kernel và tách mạng vẫn rất quan trọng.

### Máy ảo

VM tách guest kernel và không gian bộ nhớ của từng máy. Một tiến trình có quyền root trong guest thông thường chỉ có quyền quản trị trong VM đó, không tự động có quyền root trên host. Tuy vậy, hypervisor là thành phần có đặc quyền cao; lỗ hổng escape, cấu hình passthrough sai hoặc chia sẻ thư mục/clipboard không an toàn có thể phá vỡ ranh giới dự kiến.

### Container

Container có thể chạy với user không đặc quyền, bỏ Linux capabilities không cần thiết, dùng seccomp, AppArmor/SELinux, filesystem read-only, giới hạn tài nguyên và mạng. Tránh chạy container với `--privileged`, mount socket điều khiển runtime hoặc bind mount các thư mục nhạy cảm của host nếu không thật sự cần. Nếu tiến trình trong container có quyền quá rộng, ranh giới namespace không đủ để bù lại cấu hình đó.

Container chia sẻ kernel nên kernel host là một miền tin cậy chung. Với workload không tin cậy hoặc nhiều tenant có mức tin cậy khác nhau, có thể đặt container trong VM để tạo thêm một lớp ranh giới. Các nền tảng như microVM hoặc sandbox runtime cũng nhằm tăng cô lập trong khi giữ trải nghiệm triển khai dạng container.

### Phạm vi ảnh hưởng

| Sự cố | Máy vật lý chạy trực tiếp | Máy ảo | Container |
|---|---|---|---|
| Ứng dụng bị crash | Tiến trình hoặc dịch vụ liên quan | Tiến trình trong guest | Tiến trình/container liên quan |
| Guest/host kernel crash | Kernel của máy dừng, ảnh hưởng workload trên máy | Guest kernel crash thường giới hạn trong VM đó | Kernel host crash có thể ảnh hưởng mọi container trên host |
| Hypervisor crash | Không có hypervisor nếu chạy trực tiếp | Có thể ảnh hưởng tất cả VM trên host | Nếu container chạy bên trong VM, có thể ảnh hưởng các container trong VM đó |
| Máy chủ vật lý mất điện | Workload trên máy dừng | Tất cả VM trên host dừng | Tất cả container trên host dừng |

Phân tách bằng VM không loại bỏ lỗi phần cứng hoặc hypervisor dùng chung. Phân tách bằng container không loại bỏ lỗi kernel dùng chung. Muốn chịu lỗi ở cấp máy, cần nhiều host, nhân bản dịch vụ, lưu trữ và mạng có khả năng chịu lỗi, cùng cơ chế phục hồi ở tầng ứng dụng.

## 9. Kết hợp VM và container

VM và container không loại trừ nhau. Một mô hình triển khai phổ biến là chạy một hypervisor trên máy vật lý, tạo VM cho từng miền quản trị hoặc tenant, sau đó chạy container bên trong từng VM.

```text
Máy chủ vật lý
  |
  +-- Hypervisor
        |
        +-- VM A: Linux guest kernel
        |     +-- Container dịch vụ API
        |     +-- Container worker
        |
        +-- VM B: Linux guest kernel
              +-- Container cơ sở dữ liệu
              +-- Container giám sát
```

Cách kết hợp này dùng VM để tách kernel và miền tin cậy, còn container để đóng gói ứng dụng, triển khai lặp lại và co giãn workload. VM có thể là đơn vị phân bổ tài nguyên và bảo vệ tenant; container là đơn vị triển khai dịch vụ.

Trong môi trường cloud, máy ảo thường là đơn vị cấp phát cho khách hàng, còn dịch vụ container hoặc Kubernetes điều phối container bên trong các VM worker. Kubernetes quản lý lịch chạy, trạng thái mong muốn, mạng dịch vụ và thay thế container khi lỗi; bản thân Kubernetes không phải hypervisor và không tạo một kernel riêng cho mỗi container.

## 10. Chọn mô hình theo yêu cầu

Việc chọn mô hình nên bắt đầu từ yêu cầu về ranh giới tin cậy, kernel, thiết bị, hiệu năng, mật độ và vận hành.

| Yêu cầu | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Cần kiểm soát thiết bị vật lý hoặc hiệu năng I/O đặc thù | Máy vật lý | Có thể truy cập và cấu hình phần cứng trực tiếp |
| Cần chạy nhiều hệ điều hành hoặc kernel khác nhau trên một host | Máy ảo | Mỗi VM có guest OS và kernel riêng |
| Cần cô lập workload giữa các miền tin cậy | Máy ảo, có thể kết hợp container | Ranh giới guest kernel độc lập hơn |
| Cần đóng gói dịch vụ và triển khai nhanh với mật độ cao | Container | Chia sẻ kernel, image nhẹ và khởi chạy tiến trình nhanh |
| Cần co giãn nhiều bản sao dịch vụ stateless | Container cùng bộ điều phối | Dễ thay thế, nhân bản và quản lý trạng thái mong muốn |
| Cần môi trường phát triển gần giống production | Container hoặc VM tùy kernel/phần cứng | Image hoặc VM template giúp chuẩn hóa môi trường |
| Cần chạy workload không tin cậy | VM hoặc sandbox tăng cường cô lập | Giảm phụ thuộc vào kernel dùng chung giữa tenant |

Một quy trình ra quyết định thực tế:

1. Xác định workload có cần kernel, module hoặc hệ điều hành riêng không. Nếu có, ưu tiên VM hoặc máy vật lý.
2. Xác định các workload có cùng mức tin cậy và có thể dùng chung kernel không. Nếu không, tạo ranh giới VM hoặc sandbox mạnh hơn.
3. Xác định yêu cầu thiết bị, độ trễ I/O và khả năng truy cập phần cứng. Nếu cần truy cập trực tiếp, xem xét bare metal hoặc passthrough có kiểm soát.
4. Đánh giá mật độ, tốc độ khởi chạy và khả năng triển khai lặp lại. Nếu cần nhiều dịch vụ nhỏ, container thường thuận tiện.
5. Xác định cách lưu dữ liệu, sao lưu, giám sát, cập nhật và phục hồi. Ranh giới thực thi không thay thế thiết kế vận hành.

## 11. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| Container là một VM nhỏ | Container thường là tiến trình được cô lập ở cấp OS và dùng chung kernel host |
| Mỗi VM sở hữu lõi CPU vật lý riêng | vCPU thường được hypervisor lập lịch lên CPU logic dùng chung |
| Container không có overhead | Container vẫn dùng bộ nhớ, filesystem, network stack và cơ chế giới hạn tài nguyên |
| VM luôn chậm hơn container rất nhiều | VM hiện đại có thể gần native; khác biệt tùy workload và cấu hình |
| Container image chứa kernel | Image thông thường chứa user space; kernel đến từ host hoặc VM đang chạy container |
| Xóa container sẽ xóa mọi dữ liệu liên quan | Volume hoặc storage ngoài container có thể tồn tại độc lập |
| Kubernetes là công nghệ ảo hóa phần cứng | Kubernetes điều phối container và workload; hypervisor mới tạo VM |
| VM bảo đảm an toàn tuyệt đối | Hypervisor, thiết bị passthrough, mạng và cấu hình quản trị vẫn có thể tạo đường vượt ranh giới |

## 12. Quan sát và chẩn đoán tài nguyên

Khi một workload chậm hoặc bị dừng, cần quan sát đúng lớp tạo ranh giới:

- **Máy vật lý:** kiểm tra CPU, RAM, swap, I/O, nhiệt độ, lỗi thiết bị, driver và trạng thái kernel. Trên Linux có thể dùng `top`, `free`, `vmstat`, `iostat`, `dmesg` và công cụ giám sát phần cứng.
- **Máy ảo:** kiểm tra tài nguyên từ bên trong guest và từ hypervisor. Một VM có thể thấy CPU rảnh trong guest nhưng vẫn bị chờ vì host tranh chấp CPU; RAM guest còn trống không đồng nghĩa host còn đủ RAM để cấp phát. Theo dõi vCPU ready/steal time, ballooning, storage latency và network drops.
- **Container:** kiểm tra giới hạn và mức dùng thực tế của cgroup, trạng thái OOM, số tiến trình, filesystem layer và network namespace. Các lệnh như `docker stats`, `docker inspect` hoặc đọc thông tin cgroup trên Linux giúp xác định container bị giới hạn ở đâu.

Ví dụ, nếu một container liên tục bị OOM kill, hãy kiểm tra giới hạn memory và mức dùng của tiến trình trong cgroup. Tăng RAM của máy vật lý không chắc giải quyết được nếu container vẫn có memory limit thấp. Tương tự, tăng vCPU của VM không chắc cải thiện hiệu năng nếu host đang quá tải hoặc workload bị nghẽn I/O.

## 13. Tình huống tổng hợp

Một nhóm phát triển có ba workload: dịch vụ web, hệ thống phân tích cần kernel tùy biến và môi trường chạy mã do người dùng tải lên.

- Dịch vụ web gồm nhiều thành phần stateless, cần triển khai thường xuyên và tự động tăng/giảm số bản sao. Container trên một cụm VM worker là lựa chọn hợp lý: image giúp tái lập môi trường, bộ điều phối thay thế instance lỗi và VM cung cấp miền kernel riêng cho từng worker host.
- Hệ thống phân tích cần module kernel hoặc cấu hình kernel riêng. Đặt workload trong VM có guest OS phù hợp giúp nhóm tự quản lý kernel mà không thay đổi kernel host của các dịch vụ khác.
- Mã do người dùng tải lên có thể không đáng tin cậy. Chạy nó với quyền hạn chế trong container đơn thuần có thể chưa đủ nếu các tenant dùng chung kernel. Một VM hoặc sandbox tăng cường cô lập, giới hạn mạng và tài nguyên, cùng cơ chế hủy môi trường sau khi chạy sẽ tạo ranh giới phù hợp hơn.

Ba workload có thể cùng chạy trên một hạ tầng vật lý nhưng cần các ranh giới khác nhau. Quyết định kiến trúc không chỉ dựa vào tốc độ khởi động hay kích thước image; nó phải tính đến kernel, mức tin cậy, quyền truy cập thiết bị, phạm vi ảnh hưởng khi có lỗi và cách vận hành lâu dài.

## Kết luận

Máy vật lý là nền tảng phần cứng thật. Máy ảo dùng hypervisor để tạo phần cứng ảo và chạy guest OS với kernel riêng. Container dùng các cơ chế cô lập của hệ điều hành để chạy tiến trình với user space riêng nhưng thường chia sẻ kernel host. Khác biệt về ranh giới thực thi giải thích sự khác nhau về mức cô lập, tính tương thích, mật độ, hiệu năng và phạm vi ảnh hưởng khi có sự cố.

Hãy chọn máy vật lý khi cần kiểm soát phần cứng trực tiếp; chọn VM khi cần kernel và miền tin cậy riêng; chọn container khi cần đóng gói, triển khai nhanh và chia sẻ kernel là phù hợp. Trong nhiều hệ thống, kết hợp VM và container đem lại cân bằng giữa cô lập và hiệu quả vận hành.
