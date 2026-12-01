# Kernel dùng chung và giới hạn cô lập của container so với máy ảo

> **Chương:** Nền tảng container hóa và lựa chọn mô hình triển khai

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, các lớp image, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để lựa chọn mô hình triển khai đúng, cần hiểu một đặc điểm kiến trúc quan trọng: **container Linux chia sẻ kernel với hệ điều hành đang chạy container, còn mỗi máy ảo thông thường có kernel của hệ điều hành khách riêng**.

Khác biệt này ảnh hưởng trực tiếp đến mức cô lập, bề mặt tấn công, cách quản lý tài nguyên và loại workload phù hợp. Container tạo ra môi trường thực thi riêng cho tiến trình, nhưng không tạo ra một kernel độc lập như máy ảo.

## 1. Container thực thi như thế nào?

Một container Linux về bản chất là một hoặc nhiều tiến trình chạy trên kernel Linux của máy chủ. Runtime như containerd, CRI-O hoặc Docker Engine chuẩn bị môi trường cho tiến trình bằng cách cấu hình filesystem, namespace, giới hạn tài nguyên và các chính sách bảo mật. Tiến trình vẫn gọi system call đến kernel đang quản lý máy chủ.

Image cung cấp root filesystem cho ứng dụng: chương trình, thư viện, cấu hình và các tệp cần thiết. Image thường được ghép từ nhiều layer. Khi tạo container, runtime dùng các layer đó làm nền và gắn thêm lớp ghi có thể thay đổi trong suốt vòng đời container. Những layer filesystem này giúp đóng gói và phân phối ứng dụng nhất quán; chúng không phải là một hệ điều hành khách có kernel riêng.

Có thể hình dung luồng thực thi trên Linux như sau:

```mermaid
flowchart TB
    HW["Phần cứng / máy chủ"]
    K["Linux kernel của host"]
    R["Container runtime"]
    subgraph C1["Container A"]
      P1["Tiến trình ứng dụng A"]
      F1["Root filesystem từ image A"]
      N1["Namespaces và chính sách riêng"]
    end
    subgraph C2["Container B"]
      P2["Tiến trình ứng dụng B"]
      F2["Root filesystem từ image B"]
      N2["Namespaces và chính sách riêng"]
    end
    HW --> K
    R --> K
    K --> P1
    K --> P2
    F1 --> P1
    F2 --> P2
    N1 -. cấu hình phạm vi nhìn thấy .-> P1
    N2 -. cấu hình phạm vi nhìn thấy .-> P2
```

Hai container có thể nhìn thấy các tiến trình, giao diện mạng, điểm gắn filesystem và tên host khác nhau. Tuy nhiên, các tiến trình đó vẫn được cùng kernel lập lịch và phục vụ system call. Đây là nền tảng giúp container khởi động nhanh và dùng tài nguyên hiệu quả, đồng thời cũng là giới hạn cô lập quan trọng nhất của mô hình.

## 2. Kernel dùng chung có ý nghĩa gì?

Kernel là thành phần trung tâm quản lý tiến trình, bộ nhớ, thiết bị, filesystem, mạng, quyền truy cập và system call. Trên máy Linux chạy container theo mô hình native:

- Host và các container dùng chung một phiên bản kernel đang hoạt động.
- Container không tự mang theo kernel riêng trong image.
- Khi ứng dụng trong container gọi system call, yêu cầu được xử lý bởi kernel của host.
- Một lỗi nghiêm trọng trong kernel có thể ảnh hưởng đến host và nhiều container cùng chạy trên kernel đó.
- Việc cập nhật kernel thường được thực hiện ở tầng host; cập nhật image ứng dụng không thay thế việc vá kernel.

Ví dụ, một image Alpine hoặc Ubuntu có thể cung cấp user space và thư viện khác nhau cho từng container. Nhưng nếu cả hai container cùng chạy trực tiếp trên một Linux host, chúng vẫn dựa vào kernel của host. Lệnh `uname -r` chạy trong container Linux native thường hiển thị phiên bản kernel mà host đang dùng.

```bash
# Trên Linux host
uname -r

# Trong một container Linux native
docker run --rm alpine uname -r
```

Hai kết quả thường giống nhau trong trường hợp container dùng trực tiếp kernel Linux của host. Đây là phép kiểm tra minh họa, không phải một bài kiểm tra đầy đủ về mức cô lập.

Cần lưu ý môi trường desktop và môi trường ảo hóa. Trên macOS hoặc Windows, Docker Desktop thường chạy một máy ảo Linux làm môi trường backend; container Linux chia sẻ kernel của máy ảo Linux đó, chứ không chia sẻ kernel macOS hoặc Windows. Vì vậy, khi phân tích kiến trúc, phải xác định kernel mà runtime thực sự sử dụng.

## 3. Namespace và cgroups tạo ra ranh giới container ra sao?

Kernel dùng chung không có nghĩa mọi container đều nhìn thấy cùng một môi trường. Linux cung cấp các cơ chế cô lập ở cấp tiến trình. Runtime kết hợp các cơ chế này để tạo ra góc nhìn riêng cho từng container.

### 3.1. Namespaces giới hạn những gì tiến trình nhìn thấy

Namespace tạo ra các phạm vi riêng cho một nhóm tài nguyên. Tiến trình trong namespace chỉ nhìn thấy hoặc thao tác trên phần tài nguyên được kernel trình bày trong phạm vi đó, tùy loại namespace và cấu hình.

| Namespace | Phạm vi được cô lập | Ý nghĩa trong container |
|---|---|---|
| Mount | Các điểm gắn filesystem | Container có cây thư mục và mount riêng |
| PID | Không gian định danh tiến trình | Tiến trình có thể thấy PID 1 và các tiến trình thuộc namespace của mình |
| Network | Thiết bị mạng, địa chỉ, route, port và firewall liên quan | Container có network stack riêng hoặc được cấu hình chia sẻ |
| IPC | Cơ chế giao tiếp liên tiến trình | Hạn chế việc nhìn thấy và sử dụng một số tài nguyên IPC |
| UTS | Hostname và domain name | Có thể đặt hostname riêng cho container |
| User | UID/GID và ánh xạ định danh | Có thể ánh xạ root trong container sang UID không đặc quyền trên host |
| Cgroup | Góc nhìn về hệ thống phân cấp cgroup | Có thể giới hạn cách tiến trình nhìn thấy cây cgroup |
| Time | Một số đồng hồ hệ thống | Có thể tạo góc nhìn thời gian riêng trong các kernel hỗ trợ |

Namespace thay đổi phạm vi nhìn thấy và định danh tài nguyên. Nó không tạo một kernel mới, cũng không tự động bảo vệ mọi system call khỏi lỗi trong kernel.

### 3.2. Cgroups kiểm soát mức sử dụng tài nguyên

Control groups (cgroups) cho phép kernel phân nhóm tiến trình, theo dõi và áp dụng giới hạn tài nguyên. Runtime thường dùng cgroups để kiểm soát các container.

Các tài nguyên thường được quản lý gồm:

- **CPU:** giới hạn hoặc phân bổ thời gian CPU cho nhóm tiến trình.
- **Memory:** đặt giới hạn bộ nhớ và theo dõi mức sử dụng; vượt giới hạn có thể khiến tiến trình bị kernel kết thúc.
- **PIDs:** giới hạn số lượng tiến trình hoặc thread được tạo trong nhóm.
- **I/O:** kiểm soát băng thông hoặc mức ưu tiên I/O trên các thiết bị được hỗ trợ.

Cgroups giúp một container không dễ dàng chiếm toàn bộ tài nguyên của host, nhưng hiệu quả phụ thuộc vào giới hạn thực tế, phiên bản kernel, cấu hình runtime và loại tài nguyên. Cgroups là cơ chế quản lý tài nguyên, không phải ranh giới bảo mật tương đương một hypervisor. Một giới hạn CPU hoặc memory được đặt đúng không thể tự ngăn một khai thác kernel.

### 3.3. Các lớp bảo vệ bổ sung

Namespace và cgroups thường được kết hợp với những cơ chế khác:

- **Linux capabilities:** chia nhỏ quyền đặc biệt của root thành các nhóm quyền. Có thể loại bỏ những capability ứng dụng không cần, thay vì cấp toàn bộ quyền.
- **Seccomp:** lọc system call mà tiến trình được phép gọi. Profile phù hợp giúp thu hẹp bề mặt tấn công mà ứng dụng có thể tiếp cận.
- **Linux Security Modules (LSM):** các cơ chế như AppArmor hoặc SELinux áp dụng chính sách kiểm soát truy cập bổ sung.
- **User namespace:** ánh xạ UID/GID trong container sang định danh khác trên host, giúp giảm tác động khi tiến trình có quyền root bên trong container.
- **Filesystem chỉ đọc và mount có giới hạn:** giảm khả năng sửa đổi hệ thống tệp và ngăn container tiếp cận những đường dẫn nhạy cảm của host.
- **Chạy rootless:** chạy runtime hoặc container dưới tài khoản không đặc quyền khi kiến trúc và workload cho phép.

Mức cô lập thực tế là kết quả của toàn bộ cấu hình. Chỉ nhìn thấy một container đang chạy không đủ để kết luận nó đã được giới hạn quyền an toàn.

## 4. Giới hạn cô lập của container

Container cung cấp nhiều lớp phân tách hữu ích, nhưng vẫn có những giới hạn xuất phát từ việc dùng chung kernel và từ cấu hình triển khai.

### 4.1. Lỗ hổng kernel có thể vượt qua ranh giới container

Mọi container native trên cùng host đều phụ thuộc vào kernel đó. Nếu tiến trình khai thác được lỗ hổng kernel có thể truy cập từ container, kẻ tấn công có thể tìm cách vượt khỏi namespace hoặc leo thang quyền trên host. Khi đó, phạm vi ảnh hưởng có thể mở rộng sang những container khác.

Namespace làm giảm những gì tiến trình nhìn thấy; seccomp, capabilities và LSM giảm những thao tác được phép. Các lớp này giúp thu hẹp đường tấn công nhưng không loại bỏ rủi ro từ lỗi kernel. Vì vậy, host kernel cần được cập nhật bảo mật và cấu hình runtime cần được duy trì an toàn.

### 4.2. Quyền root trong container cần được kiểm soát

UID 0 trong container không mặc nhiên đồng nghĩa với quyền quản trị toàn bộ host. Tuy vậy, cũng không nên xem root trong container là vô hại. Tác động phụ thuộc vào user namespace, capabilities, các mount được cấp, chế độ privileged và những namespace mà container chia sẻ.

Một số cấu hình làm suy yếu đáng kể ranh giới cô lập:

- Chạy container với `--privileged`, khiến container nhận nhiều quyền và thiết bị hơn mức ứng dụng thông thường cần.
- Mount các thư mục nhạy cảm của host vào container với quyền ghi.
- Mount Docker socket hoặc socket điều khiển runtime vào container. Tiến trình có quyền điều khiển socket có thể yêu cầu runtime tạo workload với quyền rất cao trên host.
- Dùng chung host PID, network hoặc các namespace khác mà không có lý do rõ ràng.
- Cấp các Linux capabilities quá rộng.
- Chạy ứng dụng không cần thiết dưới UID 0.

Các tùy chọn này đôi khi được dùng cho tác vụ quản trị hoặc hệ thống đặc biệt. Chúng cần được đánh giá như quyền mở rộng của workload, không nên trở thành mặc định cho mọi container.

### 4.3. Tài nguyên và kernel vẫn là tài nguyên dùng chung

Các container cùng host cạnh tranh CPU, bộ nhớ, băng thông lưu trữ, băng thông mạng và các tài nguyên kernel. Cgroups giúp đặt giới hạn, nhưng cấu hình thiếu hoặc không phù hợp có thể gây ảnh hưởng dây chuyền: một container tiêu thụ quá nhiều bộ nhớ, tạo quá nhiều tiến trình hoặc tạo tải I/O lớn có thể làm giảm chất lượng dịch vụ của workload khác.

Một số tài nguyên và đường xử lý nằm ở kernel chung. Vì vậy, giới hạn tài nguyên cần được thiết kế cùng với giám sát, cảnh báo và kế hoạch dự phòng cho host. Không nên giả định mỗi container có một phần tài nguyên vật lý hoàn toàn độc lập.

### 4.4. Container phụ thuộc vào kernel mà host cung cấp

Image có thể mang theo user space của một bản phân phối Linux, nhưng không thể tự mang một kernel Linux khác để thay thế kernel host trong container native. Workload cần kernel module riêng, phiên bản kernel đặc thù hoặc quyền truy cập phần cứng đặc biệt có thể không phù hợp với cách chạy container thông thường.

Đây là khác biệt quan trọng giữa image và máy ảo: image đóng gói môi trường ứng dụng; máy ảo có thể khởi động một hệ điều hành khách với kernel và cấu hình hệ thống riêng.

## 5. Máy ảo tạo ranh giới cô lập khác container như thế nào?

Máy ảo (virtual machine, VM) mô phỏng hoặc trình bày phần cứng ảo cho một hệ điều hành khách. Hypervisor quản lý việc chia sẻ CPU, bộ nhớ, thiết bị và các tài nguyên vật lý. Mỗi VM thông thường khởi động kernel của hệ điều hành khách riêng.

```mermaid
flowchart TB
    HW["Phần cứng vật lý"]
    H["Hypervisor"]
    subgraph VM1["Máy ảo A"]
      K1["Guest kernel A"]
      A["Ứng dụng và user space A"]
      K1 --> A
    end
    subgraph VM2["Máy ảo B"]
      K2["Guest kernel B"]
      B["Ứng dụng và user space B"]
      K2 --> B
    end
    HW --> H
    H --> K1
    H --> K2
```

Trong mô hình này, ứng dụng của VM A gửi system call đến guest kernel A; ứng dụng của VM B gửi system call đến guest kernel B. Hai VM có thể dùng các phiên bản kernel, bản phân phối và cấu hình hệ điều hành khác nhau. Hypervisor điều phối việc sử dụng phần cứng giữa các VM.

VM thường tạo ranh giới cô lập mạnh hơn container native vì workload có kernel khách riêng và được phân tách qua lớp ảo hóa. Tuy nhiên, VM không phải ranh giới tuyệt đối: lỗi hypervisor, cấu hình thiết bị ảo không an toàn, chia sẻ thư mục hoặc kênh điều khiển thiếu kiểm soát vẫn có thể tạo rủi ro. Host và hypervisor cũng cần được cập nhật, cấu hình và giám sát.

| Tiêu chí | Container Linux native | Máy ảo thông thường |
|---|---|---|
| Kernel | Dùng chung kernel của host | Mỗi VM có guest kernel riêng |
| Đơn vị đóng gói | Image chứa ứng dụng và user space | Đĩa máy ảo chứa hệ điều hành khách và ứng dụng |
| Khởi động | Thường nhanh vì khởi chạy tiến trình | Thường lâu hơn vì khởi động hệ điều hành khách |
| Mức sử dụng tài nguyên | Thường nhẹ hơn, mật độ triển khai cao | Có thêm chi phí cho guest OS và thiết bị ảo |
| Hệ điều hành | Phụ thuộc kernel host; user space có thể khác | Có thể chạy guest OS và kernel khác, trong phạm vi hypervisor hỗ trợ |
| Ranh giới cô lập | Dựa trên namespace, cgroups và các cơ chế bảo mật của kernel chung | Dựa trên ranh giới VM do hypervisor cung cấp |
| Tình huống phù hợp | Triển khai dịch vụ, mở rộng replica, môi trường phát triển nhất quán | Workload cần kernel riêng, hệ điều hành khác hoặc ranh giới VM rõ hơn |

So sánh trên mô tả mô hình phổ biến. Các công nghệ như microVM, sandbox runtime hoặc cơ chế cô lập tăng cường có thể thay đổi chi phí và ranh giới bảo mật cụ thể của từng giải pháp.

## 6. Chọn container hay máy ảo?

Quyết định nên dựa trên mức tin cậy của workload, yêu cầu kernel, mức cô lập, mật độ triển khai và năng lực vận hành.

**Container phù hợp khi:**

- Các dịch vụ thuộc cùng một tổ chức hoặc cùng miền tin cậy, có quy trình xây dựng và kiểm soát image rõ ràng.
- Ứng dụng cần đóng gói nhất quán giữa môi trường phát triển, kiểm thử và production.
- Cần khởi động nhanh, triển khai nhiều replica và tự động mở rộng.
- Workload có thể dùng kernel host và không cần quyền truy cập đặc biệt vào hệ thống.
- Nền tảng có thể áp dụng giới hạn tài nguyên, chính sách bảo mật và cập nhật host thường xuyên.

**Máy ảo phù hợp khi:**

- Workload cần kernel hoặc hệ điều hành khách riêng.
- Cần phân tách các miền tin cậy mạnh hơn, chẳng hạn chạy mã không tin cậy hoặc workload của nhiều khách hàng độc lập.
- Ứng dụng cần cấu hình hệ thống, module kernel hoặc driver không phù hợp với kernel host.
- Chính sách bảo mật yêu cầu ranh giới VM và quy trình quản trị guest OS riêng.

**Kết hợp VM và container** là cách triển khai phổ biến. Hạ tầng có thể chạy nhiều VM để phân chia miền tin cậy hoặc nhóm máy chủ; bên trong mỗi VM, container runtime quản lý các dịch vụ. Cách này giữ được lợi ích đóng gói và điều phối của container, đồng thời tạo thêm một lớp phân tách ở cấp VM. Đổi lại, đội vận hành phải quản lý cả guest OS, kernel, hypervisor và nền tảng container.

Với mã không tin cậy, có thể cân nhắc VM chuyên dụng, microVM hoặc sandbox runtime như một lớp thực thi bổ sung. Việc chọn giải pháp cụ thể cần dựa trên mô hình đe dọa, mức tương thích ứng dụng và bằng chứng kiểm thử của nền tảng.

## 7. Thực hành giảm rủi ro khi chạy container

Một cấu hình an toàn bắt đầu từ nguyên tắc cấp đúng quyền và tài nguyên mà ứng dụng thực sự cần.

1. **Dùng image đáng tin cậy và có thể truy xuất nguồn gốc.** Ưu tiên image tối giản, cố định phiên bản hoặc digest, quét lỗ hổng và cập nhật dependency.
2. **Chạy bằng người dùng không đặc quyền.** Khai báo `USER` trong Dockerfile hoặc truyền UID/GID khi chạy container. Dùng user namespace hoặc rootless khi phù hợp.
3. **Giảm Linux capabilities.** Loại bỏ các capability mặc định mà ứng dụng không cần; chỉ cấp lại quyền cụ thể khi có yêu cầu đã được xác minh.
4. **Giữ seccomp và LSM ở chế độ bảo vệ.** Dùng profile phù hợp với workload; tránh vô hiệu hóa chính sách bảo mật để xử lý lỗi ứng dụng mà chưa tìm nguyên nhân.
5. **Hạn chế quyền ghi.** Dùng root filesystem chỉ đọc nếu ứng dụng hỗ trợ; chỉ mount volume cần thiết và cấp quyền ghi ở đúng đường dẫn.
6. **Không cấp quyền host tùy tiện.** Tránh `--privileged`, Docker socket, host PID/network và mount thư mục hệ thống của host nếu workload không có yêu cầu rõ ràng.
7. **Đặt giới hạn tài nguyên.** Cấu hình CPU, memory, PIDs và I/O phù hợp; giám sát mức dùng thực tế để điều chỉnh.
8. **Cập nhật host và runtime.** Theo dõi bản vá kernel, container runtime và nền tảng điều phối; có quy trình khởi động lại hoặc thay thế node sau cập nhật.
9. **Phân đoạn mạng và quản lý bí mật.** Chỉ mở kết nối cần thiết, giới hạn luồng giữa các dịch vụ và đưa secret vào cơ chế quản lý bí mật phù hợp thay vì đóng cứng trong image.
10. **Tăng mức cô lập cho workload rủi ro cao.** Đánh giá chạy workload trong VM, microVM hoặc sandbox runtime khi mã không đáng tin cậy hay ranh giới tenant cần mạnh hơn.

Ví dụ lệnh dưới đây minh họa một số giới hạn cơ bản khi chạy image ứng dụng bằng Docker:

```bash
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges:true --pids-limit=128 --memory=256m --cpus=1 --user=10001:10001 my-app:1.0
```

Lệnh này yêu cầu filesystem gốc chỉ đọc, bỏ các Linux capabilities, ngăn tiến trình lấy thêm quyền qua cơ chế nâng quyền, giới hạn số PID, bộ nhớ, CPU và chạy dưới UID/GID không đặc quyền. Ứng dụng thực tế có thể cần một số capability, thư mục ghi, cổng hoặc quyền truy cập cụ thể; hãy cấp đúng phần cần thiết sau khi xác định yêu cầu. Các tùy chọn cũng cần được kiểm tra theo phiên bản runtime và nền tảng triển khai.

## 8. Cách kiểm tra và diễn giải ranh giới cô lập

Khi đánh giá một container, không nên chỉ kiểm tra trạng thái `running`. Cần xem cấu hình runtime và các quyền mà workload thực sự nhận được.

Một quy trình kiểm tra cơ bản có thể gồm:

- Xem image, command, user, mount, network và các tùy chọn bảo mật mà runtime áp dụng.
- Kiểm tra container có chạy privileged hay không, có chia sẻ namespace của host hay không, và có mount socket điều khiển runtime không.
- Xác nhận giới hạn CPU, memory, PIDs và I/O đã được áp dụng ở tầng cgroups.
- Xác nhận seccomp, AppArmor hoặc SELinux đang hoạt động theo chính sách dự kiến.
- Kiểm tra filesystem có quyền ghi ở đâu và secret được cung cấp bằng cách nào.
- Đối chiếu phiên bản kernel của host với chính sách cập nhật bảo mật của nền tảng.

Ví dụ, có thể dùng `docker inspect <container>` để xem cấu hình container. Kết quả cần được đọc theo từng trường và đối chiếu với cấu hình mong muốn; một trường cấu hình đơn lẻ không chứng minh toàn bộ hệ thống đã an toàn.

Khi kiểm tra `uname -r`, cần nhớ kết quả cho biết kernel mà môi trường container đang sử dụng. Trên Linux native, đó thường là kernel host. Trên Docker Desktop, đó thường là kernel của máy ảo Linux backend. Không nên diễn giải kết quả này như bằng chứng rằng container có kernel độc lập.

## 9. Những hiểu nhầm thường gặp

**“Mỗi container là một máy ảo nhỏ.”** Container có filesystem và góc nhìn tiến trình riêng, nhưng container Linux native không khởi động guest kernel riêng.

**“Container có root filesystem riêng nên filesystem hoàn toàn tách biệt.”** Root filesystem mặc định được tách theo cấu hình mount, nhưng bind mount hoặc volume có thể đưa dữ liệu của host vào container. Quyền truy cập phụ thuộc vào cách mount và quyền hệ thống tệp.

**“Cgroups bảo vệ container khỏi mọi tấn công.”** Cgroups chủ yếu quản lý và giới hạn tài nguyên. Chúng không thay thế namespace, seccomp, capabilities, LSM hay ranh giới hypervisor.

**“Root trong container luôn là root của host.”** Điều này không đúng trong mọi cấu hình, đặc biệt khi có user namespace. Tuy nhiên, root trong container vẫn có thể gây rủi ro lớn nếu được cấp quyền rộng, mount nhạy cảm hoặc chạy privileged.

**“VM an toàn tuyệt đối.”** VM có ranh giới riêng qua hypervisor và guest kernel, nhưng vẫn phụ thuộc vào bảo mật hypervisor, thiết bị ảo, kênh quản trị và cấu hình chia sẻ tài nguyên.

## 10. Kết luận

Container và máy ảo giải quyết hai nhu cầu liên quan nhưng khác nhau. Container đóng gói ứng dụng và tạo môi trường tiến trình riêng bằng các cơ chế của kernel chung; máy ảo cung cấp môi trường phần cứng ảo và guest kernel riêng. Kernel dùng chung giúp container nhẹ, nhanh và dễ mở rộng, nhưng khiến bảo mật của host kernel và cấu hình runtime trở thành yếu tố quyết định đối với mức cô lập.

Khi triển khai, hãy xác định workload thuộc miền tin cậy nào, có cần kernel riêng hay không, cần giới hạn tài nguyên ra sao và hậu quả sẽ thế nào nếu một tiến trình bị chiếm quyền. Dựa trên câu trả lời đó để chọn container, VM hoặc kết hợp cả hai, rồi kiểm chứng cấu hình thực tế của nền tảng.

