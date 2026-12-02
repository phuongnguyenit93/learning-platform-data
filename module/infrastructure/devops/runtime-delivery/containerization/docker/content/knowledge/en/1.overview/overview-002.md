# Container khác máy ảo ở cơ chế cách ly và phần nhân hệ điều hành

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **container Linux dùng chung nhân (kernel) của hệ điều hành đang chạy Docker Engine**, còn máy ảo thông thường có **nhân của hệ điều hành khách (guest kernel) riêng**.
- Phân biệt vai trò của **Linux namespaces**, **control groups (cgroups)** và lớp hệ thống tệp của container.
- Dự đoán điều gì xảy ra với tiến trình, mạng, tài nguyên và mức độ cách ly khi chạy nhiều container trên một máy.
- Giải thích đúng trường hợp Docker Desktop trên Windows/macOS và container Windows, tránh hiểu nhầm rằng container Linux chạy trực tiếp trên mọi loại kernel.
- Chọn container, máy ảo hoặc kết hợp cả hai theo yêu cầu triển khai và ranh giới tin cậy.

## 1. Hai mô hình giải quyết hai bài toán cách ly khác nhau

**Máy ảo (virtual machine, VM)** ảo hóa phần cứng: hypervisor cung cấp CPU, bộ nhớ, thiết bị và đĩa ảo cho một **hệ điều hành khách**. Hệ điều hành khách khởi động nhân của chính nó, quản lý tiến trình và cung cấp các lời gọi hệ thống cho ứng dụng bên trong VM.

**Container** theo mô hình Docker trên Linux là **cách ly ở mức hệ điều hành**: các ứng dụng vẫn chạy dưới dạng tiến trình Linux thông thường. Runtime cấu hình những góc nhìn tài nguyên khác nhau cho mỗi nhóm tiến trình và áp dụng giới hạn tài nguyên. Các tiến trình đó vẫn thực hiện lời gọi hệ thống tới **cùng một Linux kernel** đang chạy trên máy chủ Docker.

Hình dung trên một máy chủ Linux:

~~~mermaid
flowchart TB
    subgraph CON["Container: một Linux kernel"]
        direction TB
        CA["Container A<br/>App + thư viện + file"]
        CB["Container B<br/>App + thư viện + file"]
        CK["Linux kernel của host"]
        CA -->|"system calls"| CK
        CB -->|"system calls"| CK
    end
    subgraph VM["Máy ảo: mỗi VM có guest kernel"]
        direction TB
        VA["VM A<br/>App + guest OS + kernel A"]
        VB["VM B<br/>App + guest OS + kernel B"]
        HV["Hypervisor"]
        VA --> HV
        VB --> HV
    end
~~~

Sơ đồ lược bớt lớp phần cứng, tiến trình quản lý và các lớp mạng/đĩa để tập trung vào điểm khác biệt quyết định: **ranh giới kernel**. Container A và B có thể thấy hostname, cây tiến trình, giao diện mạng và thư mục gốc khác nhau, nhưng việc xử lý system call của chúng vẫn diễn ra trong cùng một kernel. Hai VM bình thường có thể chạy hai kernel và thậm chí hai hệ điều hành khách khác nhau nếu nền tảng ảo hóa hỗ trợ.

Một *Docker image* chứa những thành phần ứng dụng cần trong **user space**: chương trình, thư viện, runtime, cấu hình và các lớp hệ thống tệp. Image Linux **không cần chứa một Linux kernel để khởi động riêng**. Khi tạo container từ image, Docker Engine phối hợp với runtime (như containerd và runc trên Linux) để tạo, cấu hình và khởi chạy tiến trình có cách ly.

> **Nguyên tắc cần nhớ:** Container là các tiến trình có môi trường thực thi được cách ly; VM là một môi trường phần cứng ảo có thể khởi động hệ điều hành khách riêng.

## 2. Linux namespaces: mỗi container thấy một góc nhìn riêng

**Namespace** là cơ chế của Linux kernel làm cho một tiến trình chỉ nhìn thấy hoặc sử dụng một phạm vi nhất định của tài nguyên hệ thống. Những tiến trình thuộc các namespace khác nhau có thể nhận diện tài nguyên theo những cách khác nhau dù chúng nằm trên cùng host.

| Namespace | Tài nguyên được cách ly | Hiện tượng dễ quan sát trong container |
| --- | --- | --- |
| **PID** | Không gian mã số tiến trình và khả năng nhìn thấy tiến trình | Lệnh `ps` thường chỉ hiện các tiến trình thuộc container; tiến trình chính có thể mang PID 1 ở bên trong. |
| **Mount** | Danh sách điểm gắn hệ thống tệp | Thư mục `/` và các mount có thể khác với host và container khác. |
| **Network** | Giao diện mạng, địa chỉ IP, bảng định tuyến, cổng và nhiều tài nguyên mạng khác | Mỗi container trên mạng bridge thường có giao diện mạng và địa chỉ IP riêng. |
| **UTS** | Hostname và NIS domain name | Đổi hostname trong phạm vi được phép không nhất thiết đổi hostname của host. |
| **IPC** | Một số tài nguyên giao tiếp liên tiến trình | Hai container mặc định không tự động dùng chung toàn bộ tài nguyên IPC. |
| **User** | Ánh xạ user ID và group ID | UID 0 trong một user namespace có thể được ánh xạ thành UID không có đặc quyền ngoài host khi cấu hình phù hợp. |

Linux còn có các loại namespace khác, nhưng những loại trên là trọng tâm để hiểu Docker. **Việc một loại namespace tồn tại không đồng nghĩa nó luôn được tạo mới cho mọi container:** cách cấu hình runtime, chế độ chạy và tùy chọn như `--network=host` hay `--pid=host` có thể khiến container dùng chung namespace với host. User namespace cũng **không mặc nhiên được bật** trong mọi cách cài Docker.

### Ví dụ: tại sao PID 1 và hostname thay đổi được?

Giả sử host có hàng trăm tiến trình và tên `server-01`. Khi chạy một container thông thường:

~~~bash
docker run --rm -it --hostname lab-container alpine:3.21 sh
~~~

Trong terminal bên trong container, chạy:

~~~sh
hostname
ps
uname -r
~~~

- `hostname` thường trả về `lab-container`: namespace UTS tạo góc nhìn hostname riêng.
- `ps` chỉ liệt kê ít tiến trình thuộc PID namespace của container; tiến trình `sh` có thể là PID 1 trong ví dụ này. Trên host Linux, cùng tiến trình đó vẫn tồn tại và có thể mang một PID khác.
- `uname -r` trả về phiên bản **kernel đang thực thi tiến trình**. Nếu Docker Engine chạy trực tiếp trên Linux host, phiên bản này là phiên bản kernel của host; nó không phải kernel được đóng gói trong image Alpine.

Lệnh `exit` kết thúc shell và container sẽ được xóa vì có `--rm`. Các kết quả có thể khác đôi chút tùy phiên bản Docker, kernel và cách Docker Engine được triển khai.

**Namespace không tạo ra kernel mới.** Nó thay đổi góc nhìn hoặc phạm vi truy cập của tiến trình đối với tài nguyên do *cùng kernel* quản lý.

## 3. Cgroups: giới hạn tài nguyên, không phải nhân riêng

Nếu namespaces trả lời câu hỏi **“tiến trình thấy những gì?”**, thì **control groups (cgroups)** chủ yếu trả lời **“một nhóm tiến trình được dùng bao nhiêu tài nguyên và được theo dõi thế nào?”**.

Linux cgroups hỗ trợ theo dõi và kiểm soát những tài nguyên như CPU, bộ nhớ và số lượng tiến trình. Docker sử dụng khả năng của kernel để chuyển giới hạn khai báo tại dòng lệnh thành thiết lập phù hợp ở host.

Ví dụ chạy một container với giới hạn bộ nhớ, CPU và số tiến trình:

~~~bash
docker run -d --name demo-kernel --hostname container-demo \
  --memory=256m --cpus=0.5 --pids-limit=64 \
  alpine:3.21 sleep 300

docker exec demo-kernel sh -c 'hostname; uname -r; ps'
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' demo-kernel

docker rm -f demo-kernel
~~~

Nếu gõ trên **PowerShell**, hãy viết lệnh `docker run` trên **một dòng** hoặc sử dụng ký tự nối dòng của PowerShell thay cho dấu `\` trong ví dụ Bash ở trên.

Giải thích:

- `--memory=256m` yêu cầu giới hạn khoảng 256 MiB bộ nhớ; khi vượt giới hạn, tiến trình có thể bị xử lý bằng cơ chế hết bộ nhớ (OOM) của kernel.
- `--cpus=0.5` đặt hạn mức CPU tương đương khoảng một nửa khả năng của một CPU logic khi được xét trên chu kỳ điều tiết; **không** cấp một “nửa CPU vật lý” riêng.
- `--pids-limit=64` giới hạn số tác vụ được đếm bởi bộ điều khiển PIDs.
- `docker inspect` cho biết cấu hình Docker đã nhận. Việc thực thi giới hạn phụ thuộc hỗ trợ của Docker Engine, kernel và cgroups trên host.

**Cgroups không thay thế namespaces**: một container có thể thấy ít tiến trình nhưng vẫn tiêu tốn nhiều CPU nếu không bị giới hạn; hoặc có giới hạn CPU dù đang chia sẻ namespace mạng với host. Cũng không nên hiểu cgroups là ranh giới an ninh hoàn chỉnh: khả năng kiểm soát tài nguyên và khả năng chống khai thác lỗ hổng kernel là hai vấn đề khác nhau.

## 4. Hệ thống tệp và image: giống một máy riêng nhưng vẫn là tiến trình host

Container có một cây thư mục nhìn từ bên trong, thường được tạo từ các lớp image **chỉ đọc** cộng với một lớp có thể ghi cho container. Các trình điều khiển lưu trữ như OverlayFS có thể hợp nhất những lớp đó thành một góc nhìn hệ thống tệp.

Ví dụ, image ứng dụng có thể gồm:

~~~text
Image ứng dụng
├── Các lớp base image: tiện ích và thư viện user space
├── Các lớp cài runtime / package
└── Lớp chứa ứng dụng và cấu hình
        ↓ docker run
Container
├── Góc nhìn filesystem hợp nhất
└── Lớp ghi riêng của container
~~~

Một tiến trình trong container có thể thấy `/etc`, `/usr` và `/app` như thể nó có hệ thống tệp riêng. Điều đó **không chứng minh có hệ điều hành đầy đủ hay kernel riêng**: các tệp là user space; lời gọi như `open()` hoặc `mount()` vẫn do Linux kernel đang chạy xử lý theo quyền và namespace của tiến trình.

Cần phân biệt:

- **Lớp ghi của container**: thường mất khi container bị xóa, trừ khi dữ liệu đã được lưu ra ngoài.
- **Volume/bind mount**: dùng để cung cấp hoặc lưu dữ liệu bên ngoài vòng đời của lớp ghi container; cách chia sẻ và quyền truy cập do cấu hình mount quyết định.
- **Đĩa ảo của VM**: là thiết bị lưu trữ được trình bày cho hệ điều hành khách, nơi guest OS có thể quản lý hệ thống tệp của chính nó.

Vì vậy, việc hai container cùng dùng chung image base giúp tái sử dụng lớp image và tăng hiệu quả phân phối, nhưng các container vẫn có thể có cấu hình, tiến trình và lớp ghi độc lập.

## 5. Bảng so sánh container Linux và máy ảo

| Tiêu chí | Container Linux thông thường | Máy ảo thông thường |
| --- | --- | --- |
| **Đối tượng được ảo hóa/cách ly** | Các tiến trình, góc nhìn tài nguyên và giới hạn tài nguyên ở mức OS. | Phần cứng/thiết bị ảo cho một hệ điều hành khách. |
| **Kernel xử lý system call** | Dùng chung Linux kernel nơi Docker Engine thực sự chạy. | Guest kernel của từng VM xử lý lời gọi từ ứng dụng khách. |
| **Khởi động** | Chủ yếu tạo môi trường cách ly rồi chạy tiến trình ứng dụng. | Khởi động VM và hệ điều hành khách trước khi ứng dụng chạy. |
| **Chi phí tài nguyên thường gặp** | Thường nhẹ hơn và khởi chạy nhanh hơn vì không phải khởi động một guest kernel cho mỗi container. | Thường có chi phí bộ nhớ, lưu trữ và khởi động của mỗi guest OS. |
| **Mức độ cách ly** | Có namespace, cgroup và các cơ chế bảo vệ khác, nhưng chia sẻ bề mặt tấn công của kernel. | Ranh giới kernel riêng thường mạnh hơn trước lỗi của một guest, tùy hypervisor và cấu hình. |
| **Hệ điều hành** | Container Linux cần tương thích với Linux kernel đang cung cấp system call. | Có thể chạy các guest OS khác nhau nếu hypervisor và phần cứng hỗ trợ. |
| **Đóng gói ứng dụng** | Image, Dockerfile, registry; dễ tái tạo các lớp user space. | Image đĩa VM, cấu hình VM và bản cài guest OS. |
| **Quản trị và cập nhật** | Kernel được cập nhật ở môi trường host/VM chạy engine; các package trong image phải cập nhật riêng. | Cần quản lý hệ điều hành khách, kernel, package và cấu hình trong VM. |
| **Ứng dụng phù hợp** | Dịch vụ, job, quy trình CI/CD, microservices, môi trường thử nghiệm tái lập. | Cách ly tenant mạnh hơn, cần guest kernel/OS riêng, chạy hệ điều hành khác hoặc môi trường có chính sách VM. |

Các nhận định về “nhanh hơn”, “nhẹ hơn” và “cách ly mạnh hơn” là **xu hướng kiến trúc**, không phải cam kết tuyệt đối về hiệu năng hay an ninh cho mọi môi trường. Máy ảo có thể dùng kỹ thuật tối ưu bộ nhớ; container có thể gặp tải khởi động, mạng, I/O hoặc giới hạn khắt khe; cả hai đều cần hardening.

## 6. Điểm dễ nhầm: Docker Desktop và container trên Windows

Câu “container chia sẻ kernel của host” cần xác định **host nào đang thực thi container**.

### Trên máy Linux

Nếu Docker Engine chạy trực tiếp trên Linux, container Linux bình thường dùng chung **Linux kernel của máy đó**. Lệnh `uname -r` ở trong container thường báo cùng phiên bản kernel với host Linux. Image Ubuntu và image Alpine có user space khác nhau nhưng vẫn có thể chạy trên cùng kernel Linux.

### Trên macOS hoặc Windows với Docker Desktop

Kernel macOS và kernel Windows không cung cấp trực tiếp toàn bộ giao diện Linux kernel cho tiến trình Linux container. Vì vậy, Docker Desktop chạy workload Linux container bên trong một **môi trường Linux ảo hóa** (ví dụ sử dụng WSL 2 hoặc một VM Linux, tùy hệ điều hành và cấu hình).

~~~text
Máy người dùng Windows/macOS
└── Môi trường Linux ảo hóa của Docker Desktop
    ├── Linux kernel
    ├── Container A ──┐
    └── Container B ──┴── dùng chung Linux kernel bên trên
~~~

Khi chạy `uname -r` trong Linux container trên Docker Desktop, kết quả là kernel của môi trường Linux này, **không phải kernel Windows hay macOS**. Docker Desktop giúp trải nghiệm sử dụng lệnh Docker gần giống nhau, nhưng không loại bỏ nhu cầu có một Linux kernel thực sự.

### Với Windows containers

**Windows container ở chế độ process isolation** dùng chung kernel Windows của host tương thích. Windows còn cung cấp **Hyper-V isolation**, trong đó một môi trường ảo hóa riêng được dùng để tăng cách ly. Hai chế độ này không nên đồng nhất với mô hình Linux container thông thường.

Hệ quả thực hành: không thể kết luận một image Linux chạy trực tiếp trên Windows kernel chỉ vì lệnh `docker run` được gọi từ PowerShell. Tương tự, khả năng chạy image còn phụ thuộc kiến trúc CPU, ABI, phiên bản kernel và những tính năng kernel mà ứng dụng sử dụng.

## 7. Khác biệt về bảo mật: ranh giới tin cậy nằm ở đâu?

Sự khác biệt về kernel có tác động trực tiếp đến threat model.

**Container** sử dụng kernel chung. Nếu ứng dụng trong container khai thác được một lỗi kernel có liên quan, mức ảnh hưởng có thể vượt quá container. Docker mặc định kết hợp nhiều cơ chế giảm rủi ro: namespace, hạn chế Linux capabilities, seccomp, tùy nền tảng có AppArmor/SELinux và giới hạn tài nguyên. Hiệu lực cụ thể tùy môi trường và cấu hình.

**VM** có guest kernel riêng và hypervisor làm ranh giới giữa các guest; lỗi trong guest kernel thường có ranh giới lan truyền khác so với các container chia sẻ kernel, nhưng hypervisor, kênh I/O ảo hóa và cấu hình VM cũng có bề mặt tấn công.

Ví dụ một lệnh container để minh họa các quyền hạn chế:

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --network=none \
  --user=10001:10001 \
  alpine:3.21 sh -c 'id; uname -r'
~~~

Trong lệnh này, `--read-only` giảm khả năng ghi lên root filesystem; `--cap-drop=ALL` loại các Linux capabilities được cấp cho container; `--security-opt=no-new-privileges` ngăn tiến trình tăng đặc quyền qua những cơ chế như setuid khi thực thi; `--network=none` bỏ kết nối mạng thông thường; `--user` chạy ứng dụng bằng UID/GID khác 0. Đây là **minh họa defense in depth**, không phải công thức áp dụng nguyên xi cho mọi ứng dụng: dịch vụ có thể cần mạng, cổng, thư mục ghi hoặc capabilities cụ thể.

Ngược lại, các cấu hình như `--privileged`, chia sẻ namespace với host, gắn socket Docker của host (`/var/run/docker.sock`), hoặc mount đường dẫn nhạy cảm của host có thể làm suy yếu mạnh tính cách ly. **Root trong container** cũng không tự động có nghĩa là người dùng không có đặc quyền trên host: cần xem user namespace, capabilities và các cấu hình bảo vệ thực tế.

Nên đánh giá kết hợp: **ranh giới kernel**, quyền runtime, dữ liệu được mount, kết nối mạng, quyền truy cập Docker API, nguồn image và chính sách cập nhật bản vá. Chạy container bên trong VM là mô hình phổ biến khi muốn có hiệu quả đóng gói của container đồng thời có thêm ranh giới ảo hóa giữa các nhóm workload.

## 8. Quyết định dùng container, VM hay cả hai

| Tình huống | Hướng lựa chọn | Lý do |
| --- | --- | --- |
| Triển khai nhiều bản sao API Linux, build và phát hành thường xuyên | **Container** | Đóng gói cùng cấu hình user space, khởi tạo nhanh, thuận tiện scale và CI/CD. |
| Chạy hệ điều hành hoặc kernel khác với môi trường máy chủ | **VM** | Guest OS có kernel và môi trường hệ thống riêng; phù hợp khi tính năng phụ thuộc OS/kernel. |
| Chạy ứng dụng của nhiều bên với yêu cầu ranh giới cách ly mạnh | **VM hoặc container trong các VM tách biệt** | Giảm mức độ chia sẻ kernel giữa các bên, tùy mô hình đe dọa và yêu cầu vận hành. |
| Máy phát triển Windows/macOS cần chạy Linux container | **Docker Desktop với môi trường Linux ảo hóa** | Linux container vẫn cần Linux kernel. |
| Hệ thống gồm nhiều dịch vụ chạy trên cụm VM/cloud | **Kết hợp** | VM cung cấp lớp hạ tầng và ranh giới host; container cung cấp cách đóng gói, chạy và quản lý dịch vụ. |

Không nên lựa chọn chỉ theo mức độ nhẹ của image. Hãy hỏi: ứng dụng cần kernel/OS nào, ai có quyền chạy mã, các workload có cùng mức độ tin cậy không, dữ liệu nào được mount, cần giới hạn tài nguyên ra sao và ai chịu trách nhiệm vá kernel.

## 9. Những hiểu nhầm thường gặp

1. **“Mỗi Docker container là một máy Linux thu nhỏ.”** Sai về mặt kernel: container có thể có user space riêng nhưng không khởi động guest Linux kernel riêng trong mô hình thông thường.
2. **“Container thấy PID 1 nên đó là PID 1 của host.”** Sai: PID namespace có thể ánh xạ các số PID khác nhau cho cùng một tiến trình; host vẫn quản lý tiến trình đó.
3. **“Giới hạn CPU hoặc RAM tạo ra phần cứng ảo riêng.”** Sai: cgroups kiểm soát việc sử dụng tài nguyên dùng chung, không tạo CPU hay RAM vật lý mới.
4. **“Image Ubuntu bắt buộc host phải chạy Ubuntu.”** Sai: Linux user space Ubuntu có thể chạy trên một Linux kernel tương thích của distro khác, miễn đáp ứng kiến trúc và yêu cầu ứng dụng.
5. **“Docker Linux container chạy trực tiếp trên nhân Windows/macOS.”** Sai trong mô hình Docker Desktop thông thường: lớp Linux ảo hóa cung cấp kernel.
6. **“Container luôn an toàn như VM vì đã có namespace.”** Không có bảo đảm này. Mức cách ly phụ thuộc kernel chung, đặc quyền, chính sách và cấu hình; VM cũng cần hardening.
7. **“Xóa container sẽ xóa mọi dữ liệu của ứng dụng.”** Không nhất thiết: dữ liệu trong volume và bind mount có vòng đời khác với lớp ghi của container.

## 10. Bài tập suy luận

**Tình huống A.** Trên một Linux host chạy hai container: A dùng Alpine, B dùng Ubuntu. Bên trong A và B, lệnh `hostname` trả về hai tên khác nhau nhưng `uname -r` trả về cùng phiên bản Linux kernel. Có mâu thuẫn không?

*Gợi ý đáp án:* Không. Namespace UTS có thể cung cấp hostname riêng; Alpine và Ubuntu cung cấp user space khác nhau; hai container cùng dùng kernel của Linux host.

**Tình huống B.** Một container bị cấu hình `--memory=256m`, còn một VM có 2 GiB RAM ảo. Vì sao không thể kết luận container đang có “máy tính ảo 256 MiB”?

*Gợi ý đáp án:* `--memory` là giới hạn áp lên nhóm tiến trình bằng cgroups. VM được trình bày phần cứng ảo và có guest OS quản lý không gian bộ nhớ được cấp. Cả hai có giới hạn tài nguyên, nhưng cơ chế và ranh giới kernel khác nhau.

**Tình huống C.** Trên Windows chạy Docker Desktop, Linux container báo kernel Linux khi chạy `uname -r`. Điều này chứng minh Windows đang dùng Linux kernel làm kernel của Windows không?

*Gợi ý đáp án:* Không. Docker Desktop dùng môi trường Linux ảo hóa để chạy tiến trình Linux; hệ điều hành Windows vẫn có kernel của nó.

**Tình huống D.** Một ứng dụng không tin cậy cần quyền `--privileged` và mount nhiều thư mục của host. Có nên coi container mặc định là ranh giới bảo mật đủ mạnh?

*Gợi ý đáp án:* Không. Các đặc quyền và mount đó tăng khả năng tương tác với host, có thể phá vỡ những giả định cách ly. Cần xem lại quyền tối thiểu và đánh giá VM hoặc lớp cách ly bổ sung theo threat model.

## 11. Ghi nhớ để chuyển sang Docker Engine, image và Compose

Khi đọc Dockerfile, hãy nhớ bạn đang mô tả **những gì cần cho user space của ứng dụng**, không biên dịch một guest kernel cho từng container. Khi chạy `docker run` hoặc cấu hình Compose, hãy tách ba câu hỏi:

1. **Tiến trình nhìn thấy gì?** Namespace, filesystem, mount và mạng.
2. **Tiến trình được dùng bao nhiêu?** Cgroups và giới hạn CPU/RAM/PIDs.
3. **Tiến trình có thể làm gì với host và container khác?** User, capabilities, seccomp, cơ chế bảo vệ kernel, mount, Docker API và thiết lập mạng.

Điểm khác biệt nền tảng là: **container Linux thường chia sẻ một kernel Linux**, còn **VM thông thường sở hữu guest kernel riêng**. Hiểu chính xác điều này giúp chọn mô hình triển khai, xử lý lỗi tương thích OS, đặt giới hạn tài nguyên và đánh giá rủi ro bảo mật khi vận hành Docker.
