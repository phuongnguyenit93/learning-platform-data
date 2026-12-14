# AppArmor và hồ sơ kiểm soát truy cập

> **Phạm vi bài học:** Chương **Chính sách kernel** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Trong chuỗi bảo mật container từ thiết kế và build image, quét lỗ hổng, SBOM, registry, triển khai Pod/Kubernetes đến giám sát runtime và ứng phó sự cố, **AppArmor** là một lớp giới hạn hành vi của tiến trình khi mã đã được thực thi. Bài học hướng dẫn tư duy thiết kế, quan sát, kiểm tra và vận hành **hồ sơ kiểm soát truy cập (profile)** theo nguyên tắc cấp quyền tối thiểu.

Một image có thể đã được ký, quét lỗ hổng và triển khai theo digest nhưng ứng dụng vẫn có thể bị chiếm quyền qua một lỗi xử lý đầu vào. Khi đó, câu hỏi không chỉ là “mã độc lọt vào bằng cách nào?” mà còn là **“tiến trình này được kernel cho phép đọc file nào, thực thi chương trình nào và thực hiện những hành động gì?”**. AppArmor giúp đặt giới hạn độc lập với logic của ứng dụng, nhưng chỉ bảo vệ những hành động mà policy và kernel thực sự kiểm soát.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích AppArmor là gì, cách một **Linux Security Module (LSM)** kiểm tra quyền và sự khác biệt giữa AppArmor với quyền Unix truyền thống, Linux capabilities, seccomp và kiểm soát mạng.
2. Phân biệt ba trạng thái thực tế của tiến trình: **enforce**, **complain** và **unconfined**; diễn giải vì sao “có AppArmor trên node” chưa chứng minh Pod đang được giới hạn.
3. Đọc những thành phần chính của một profile: tên, đường dẫn, quyền file, quy tắc thực thi, network/capability, `deny` và các `abstractions`.
4. Cấu hình profile trong Docker và Kubernetes bằng `RuntimeDefault` hoặc `Localhost`; hiểu yêu cầu tải profile trên node và tác động của Pod Security Admission.
5. Thu thập log từ chối, điều chỉnh policy, kiểm thử hành vi được phép/bị chặn, triển khai theo giai đoạn và ứng phó khi phát hiện dấu hiệu vi phạm.

## 2. Tình huống mở đầu: image hợp lệ nhưng ứng dụng đọc nhầm dữ liệu nhạy cảm

Nhóm vận hành dịch vụ `orders-api` trong container. Ứng dụng cần:

- Đọc executable và thư viện của chính mình.
- Đọc cấu hình `/etc/orders/config.yaml` và chứng chỉ CA.
- Đọc/ghi trạng thái tại `/var/lib/orders/`, ghi dữ liệu tạm tại `/tmp/orders/`.
- Kết nối tới các dịch vụ cần thiết để xử lý đơn hàng.

Ứng dụng **không** có nhu cầu đọc `/etc/shadow`, thực thi shell để xử lý đơn hàng, sửa cấu hình kernel, mount filesystem mới hoặc truy cập các thư mục host nhạy cảm.

Giả sử một lỗi xử lý đầu vào khiến tiến trình chạy lệnh hoặc mở file ngoài dự kiến. Việc chạy với UID 10001 làm giảm quyền, song **không biểu đạt được toàn bộ chính sách nghiệp vụ**: một file khác có thể vô tình được cấp quyền đọc, một volume có thể chứa dữ liệu thừa, hoặc process có quyền network rộng.

AppArmor có thể giúp giới hạn hành vi theo những gì profile khai báo. Tuy nhiên, nếu một hành động đã được cho phép (chẳng hạn kết nối mạng ra ngoài) hoặc profile không bao phủ loại tài nguyên đó, AppArmor không thể tự nhận diện mục đích xấu.

**Câu hỏi xuyên suốt bài:** Làm thế nào chứng minh rằng `orders-api` được bảo vệ bởi profile **đang có hiệu lực**, đủ chặt và không phá chức năng hợp lệ?

## 3. AppArmor là gì trong kiến trúc Linux?

### 3.1. Mandatory Access Control (MAC)

AppArmor là một cơ chế **Mandatory Access Control** thực thi qua **Linux Security Module**. Quyền Unix truyền thống (Discretionary Access Control, DAC) dựa vào UID/GID, owner, mode và ACL. AppArmor bổ sung một tập quy tắc bắt buộc áp dụng cho tiến trình được gắn profile.

Một thao tác chỉ thành công nếu **tất cả các cơ chế kiểm soát liên quan** cho phép. Ví dụ, AppArmor cho phép đọc `/etc/orders/config.yaml` nhưng quyền DAC không cho UID 10001 đọc file thì thao tác vẫn có thể bị từ chối. Ngược lại, file `0644` có thể đọc theo DAC nhưng vẫn bị AppArmor chặn theo profile.

~~~mermaid
flowchart LR
    A["Tiến trình orders-api"] --> B["System call mở/exec/truy cập tài nguyên"]
    B --> C{"Kernel kiểm tra quyền"}
    C --> D["DAC / UID / GID / ACL"]
    C --> E["AppArmor / LSM"]
    C --> F["Seccomp, capabilities, mount, chính sách khác"]
    D --> G{"Các điều kiện liên quan đều thỏa?"}
    E --> G
    F --> G
    G -->|"Có"| H["Thao tác được thực hiện"]
    G -->|"Không"| I["Trả lỗi hoặc chặn; có thể ghi audit"]
~~~

Sơ đồ trình bày ý tưởng **nhiều lớp kiểm soát**, không mô phỏng thứ tự nội bộ chính xác của mọi kernel hook. Các cơ chế có phạm vi khác nhau và không phải syscall nào cũng đi qua đầy đủ các bước như nhau.

### 3.2. AppArmor gắn với tiến trình, profile chứa policy

Một profile mô tả **những gì tiến trình được phép làm**: đọc/ghi những đường dẫn nào, thực thi executable theo cách nào, dùng capability hoặc loại network nào, v.v. Trên Linux hỗ trợ AppArmor, kernel thực thi policy đã được tải; các tiện ích user space như `apparmor_parser`, `aa-status`, `aa-logprof` giúp quản lý.

Đường dẫn cấu hình phổ biến trên nhiều hệ Linux là `/etc/apparmor.d/`. Đây là **vị trí lưu file cấu hình trên host**, không có nghĩa mọi container đều truy cập được thư mục ấy. File policy phải được parser tải vào kernel; chỉ đặt file vào thư mục mà chưa load chưa bảo đảm profile có hiệu lực.

### 3.3. AppArmor dựa nhiều vào đường dẫn

AppArmor thường diễn đạt quyền truy cập file qua **path patterns**, chẳng hạn:

~~~text
/etc/orders/config.yaml    # file cấu hình cụ thể
/opt/orders/**             # mọi cấp dưới /opt/orders
/var/lib/orders/*          # các mục ở một mức phù hợp pattern
~~~

Đây là điểm khiến profile tương đối dễ đọc theo nhu cầu ứng dụng. Tuy nhiên, các phép ánh xạ đường dẫn trong mount namespace, symlink, bind mount, hard link, tên file bị đổi và trạng thái filesystem có thể ảnh hưởng cách rule khớp. Vì vậy phải kiểm tra **đường dẫn mà kernel audit ghi nhận**, không dựa riêng vào đường dẫn trong source code.

### 3.4. AppArmor giới hạn gì và không giới hạn gì?

| Khía cạnh | AppArmor có thể hỗ trợ | Giới hạn cần nhớ |
|---|---|---|
| File và thư mục | Cho/không cho phép đọc, ghi, append, thực thi, mmap, lock theo rule | Phải khớp đúng path và thao tác; không tự phát hiện dữ liệu nhạy cảm |
| Thực thi chương trình | Giới hạn đường dẫn executable, quyết định giữ/đổi profile khi exec | Không bảo đảm chương trình được phép là không độc hại |
| Linux capabilities | Bổ sung policy cho những capability tiến trình được phép sử dụng | Không cấp thêm capability mà kernel/runtime chưa trao |
| Network | Có thể giới hạn một số họ socket/kiểu giao tiếp tùy phiên bản, cú pháp và kernel | Không thay thế NetworkPolicy/firewall/egress policy theo destination |
| Signal/ptrace/IPC | Một số loại hành động được kiểm soát theo các rule hỗ trợ | Không thể coi là kiểm soát hoàn chỉnh mọi IPC và hành vi ứng dụng |
| Mount | Có cú pháp policy cho một số thao tác mount trên hệ hỗ trợ | Phụ thuộc kernel, mount namespace và quyền cần thiết khác |
| Secret/Kubernetes API | Có thể chặn đường đọc file hoặc một số hành vi liên quan | Không hiểu RBAC, ý nghĩa token và “API nào hợp lệ” theo nghiệp vụ |
| CVE/SBOM | Giúp giảm ảnh hưởng của một số đường khai thác ở runtime | Không thay thế scanner CVE, SBOM, chữ ký, provenance hay bản vá |

## 4. Ba trạng thái hay bị nhầm: enforce, complain, unconfined

| Trạng thái | Hành vi điển hình | Mục đích | Rủi ro/ngộ nhận |
|---|---|---|---|
| **Enforce** | Các thao tác không được policy cho phép có thể bị từ chối và ghi audit | Bảo vệ workload đang chạy | Có profile nhưng rule quá rộng vẫn không chặn hành vi nguy hiểm |
| **Complain** | Các vi phạm thường được ghi nhận thay vì cưỡng chế từ chối; vẫn có các ngoại lệ và rule `deny` tường minh | Khám phá nhu cầu ứng dụng và điều chỉnh policy | Nhầm log “vi phạm” với bằng chứng thao tác đã bị chặn |
| **Unconfined** | Tiến trình không chịu các giới hạn của profile AppArmor đang xét | Dùng trong các trường hợp không có confinement tương ứng | Nhầm “AppArmor enabled trên node” với “mọi process đều confined” |

**Quan trọng:** Complain không phải chế độ an toàn để “bật lâu dài cho khỏi lỗi” đối với workload nhạy cảm. Một số rule từ chối tường minh vẫn có thể có hiệu lực hoặc tác động đến log tùy ngữ nghĩa; hãy đọc log và kiểm tra thực nghiệm, không dựa vào tên mode để kết luận đơn giản.

Các câu hỏi phải trả lời:

1. **Kernel** có bật AppArmor và đăng ký LSM phù hợp không?
2. **Profile** đã được tải vào kernel chưa, hiện enforce hay complain?
3. **Tiến trình thực** đang mang nhãn/profile gì?
4. **Rule** có kiểm soát chính xác thao tác và tài nguyên cần bảo vệ không?

Một câu trả lời “Có” ở bước (1) **không thay thế** các bước còn lại.

## 5. Cấu trúc và cú pháp cơ bản của AppArmor profile

### 5.1. Khung profile minh họa

Đây là **ví dụ để học cách đọc rule**, dùng một ứng dụng giả định có binary `/usr/local/bin/orders-api` và những đường dẫn dữ liệu cố định. Nó cần được chỉnh theo executable, thư viện, mount và phiên bản parser/runtime thật trước khi chạy:

~~~apparmor
#include <tunables/global>

profile orders-demo flags=(attach_disconnected,mediate_deleted) {
  #include <abstractions/base>

  # Cho phép executable ứng dụng được thực thi và giữ profile hiện tại.
  /usr/local/bin/orders-api ix,

  # Chương trình và cấu hình chỉ cần đọc.
  /opt/orders/** r,
  /etc/orders/config.yaml r,
  /etc/ssl/certs/** r,

  # Dữ liệu nghiệp vụ có thể đọc, ghi và khóa file.
  /var/lib/orders/** rwk,
  /tmp/orders/** rwk,

  # Chỉ minh họa socket TCP/IPv4 nếu được policy/runtime hỗ trợ.
  network inet stream,

  # Ví dụ từ chối truy cập một đường dẫn ngoài nhu cầu.
  deny /etc/shadow r,
}
~~~

Ý nghĩa:

- `#include <tunables/global>` nạp những khai báo/tunable thường dùng; `abstractions/base` cung cấp một số quyền nền phổ biến. **Include là quyền thực**, cần xem nội dung và version trên host để biết phạm vi thực sự.
- `profile orders-demo` đặt tên policy. Docker/Kubernetes có thể chọn **tên đã load** này cho tiến trình container; không nhất thiết dựa vào đường dẫn executable ở host.
- `flags=(attach_disconnected,mediate_deleted)` liên quan đến cách xử lý đường dẫn đặc biệt khi task/file bị ngắt kết nối hoặc đã xóa. Các flag phải được xem xét theo threat model và môi trường; **không phải mẹo bảo mật bắt buộc cho mọi ứng dụng**.
- `ix` cho phép thực thi executable và kế thừa profile hiện tại. Quyền thực thi phải được thiết kế cẩn thận, vì các kiểu `px`, `cx`, `ux` có ngữ nghĩa chuyển/thoát profile khác nhau.
- `r`, `w`, `k` lần lượt biểu diễn những nhóm quyền đọc, ghi và khóa file. App có thể cần thêm `m` để mmap nội dung thực thi hoặc quyền khác do thư viện/runtime sử dụng.
- `network inet stream` không đồng nghĩa “chỉ được kết nối tới database”. Cần chính sách egress riêng để giới hạn destination.
- `deny` mô tả từ chối tường minh. Với một số loại deny rule, audit có thể bị giảm hoặc bị suppress theo cấu hình; thiếu log không chứng minh không có deny.

**Ranh giới của mẫu:** Không khẳng định profile này là cấu hình tối thiểu đúng cho mọi executable. Ứng dụng động, JVM, Python, Node.js, thư viện libc, chứng chỉ, DNS, log, file tạm, socket và interpreter có những đường truy cập khác nhau. Không đưa mẫu lên production mà chưa quan sát/kiểm thử.

### 5.2. Các quyền file thường gặp

| Quyền/rule | Ý nghĩa khái quát | Ví dụ thận trọng |
|---|---|---|
| `r` | Đọc file hoặc thông tin liên quan | `/etc/orders/config.yaml r,` |
| `w` | Ghi/sửa, có thể bao gồm một số thao tác trên file theo ngữ nghĩa AppArmor | `/var/lib/orders/** rw,` |
| `a` | Ghi theo kiểu append trong phạm vi rule | Log append-only ở đường dẫn riêng khi ứng dụng phù hợp |
| `k` | Khóa file | Thư mục state có ứng dụng sử dụng file locking |
| `m` | Cho phép executable memory mapping khi phù hợp | Binary/shared library hợp lệ cần `PROT_EXEC` |
| `ix` | Execute và inherit profile hiện tại | Chạy binary ứng dụng trong cùng confinement |
| `px` / `Px` | Execute kèm chuyển sang profile rời, với khác biệt về xử lý môi trường thực thi | Chỉ dùng khi đã thiết kế profile đích |
| `cx` / `Cx` | Execute kèm chuyển sang child profile, có khác biệt xử lý môi trường | Bọc/helper có vai trò riêng |
| `ux` / `Ux` | Execute không confinement tương ứng; có khác biệt xử lý môi trường | Thường là **đường thoát policy nguy hiểm**, tránh với workload nhạy cảm |

Cú pháp quy tắc và kết hợp quyền có chi tiết theo AppArmor version. Đây là bảng định hướng học thuật, **không phải tham chiếu đầy đủ cho parser**. Khi tạo policy thật, kiểm tra manual và validate profile bằng `apparmor_parser` trên cùng phiên bản host sẽ thực thi.

### 5.3. Quy tắc thực thi quan trọng hơn vẻ ngoài của file mode

Giả sử ứng dụng được phép đọc `/bin/sh` nhưng không được phép **execute** nó; nếu không có exec rule tương ứng, việc cố thực thi shell có thể bị từ chối dù file có mode `0755` theo DAC. Ngược lại, thêm một quy tắc `/** ix,` có thể giúp ứng dụng khởi động dễ dàng hơn nhưng cấp quyền thực thi cho **rất nhiều binary ngoài nhu cầu**.

Đừng tự động thêm `/** rwmix,` để “fix hết denial”. Những wildcard quá rộng dễ làm profile mất giá trị và cho tiến trình ghi/execute trong vùng không nên được phép.

### 5.4. Wildcard và ranh giới đường dẫn

| Pattern | Ý nghĩa khái quát | Nguy cơ nếu dùng thiếu kiểm soát |
|---|---|---|
| `/etc/orders/config.yaml` | Một đường dẫn cụ thể | Có thể thiếu file phụ hoặc symlink thực tế cần thiết |
| `/opt/orders/*` | Các mục phù hợp ở một mức theo glob | Bỏ sót thư mục con, gây denial khi runtime đổi layout |
| `/opt/orders/**` | Nhiều mức dưới cây thư mục | Nếu cây có plugin/script được upload, phạm vi rộng hơn dự định |
| `/tmp/**` | Nhiều nội dung tạm | Kết hợp exec/write sai có thể làm vùng tạm trở thành điểm mở rộng hành vi |
| `owner /home/*/.config/** r,` | Rule điều kiện về ownership theo AppArmor | “Owner” không tự bảo vệ nếu credential/file ownership đã bị lạm dụng |

Hãy tách thư mục **code chỉ đọc**, **config**, **state được ghi**, **secret** và **temp**; cấp đúng quyền cho từng nhóm. Khi volume mount vào Pod, cần kiểm tra đường dẫn hiển thị trong ngữ cảnh AppArmor/namespace thực.

## 6. Những loại rule ngoài file cần hiểu

### 6.1. Capability

Linux capabilities như `CAP_NET_BIND_SERVICE` hoặc `CAP_SYS_ADMIN` do kernel/runtime quản lý. AppArmor có thể đặt thêm rule kiểm soát một số capability, nhưng **không tự cấp** capability cho tiến trình.

Ví dụ, khai báo một rule cho phép dùng `net_bind_service` trong AppArmor không giúp container bind cổng đặc quyền nếu capability tương ứng không được cấp trong bộ quyền hiệu lực và các điều kiện kernel khác không thỏa. Ở chiều ngược lại, container có capability rộng vẫn có thể bị AppArmor hạn chế.

Tư duy thực hành:

1. Bỏ capability không cần qua Docker `--cap-drop` hoặc Kubernetes `capabilities.drop`.
2. Chỉ cấp lại capability sau khi chứng minh nhu cầu.
3. Dùng AppArmor để bổ sung ranh giới về hành vi được phép.
4. Xác minh `CapEff`/`CapBnd` và sự kiện kernel thực tế.

### 6.2. Network

Profile có thể có network rule như `network inet stream,` cho socket TCP IPv4, tùy khả năng của kernel/parser và kiểu socket. Nhưng cú pháp này **không tự mô tả đầy đủ đích IP, cổng, tên miền hoặc mục tiêu nghiệp vụ**. Với Kubernetes, kết hợp NetworkPolicy (khi CNI hỗ trợ) hoặc lớp egress gateway/firewall phù hợp để quản lý **được kết nối tới đâu**.

**Ví dụ:** Cho phép TCP nói chung trong AppArmor vẫn có thể cho ứng dụng kết nối ra Internet nếu network routing/policy không chặn. AppArmor không có khả năng tự đọc ý đồ ứng dụng để phân biệt “gọi API thanh toán hợp lệ” và “gửi dữ liệu tới máy chủ lạ”.

### 6.3. Signal, ptrace, mount và các quy tắc đặc biệt

AppArmor hỗ trợ những loại rule bổ sung như signal, ptrace và mount tùy phiên bản. Chúng quan trọng khi ứng dụng có cơ chế giám sát tiến trình, debug hoặc cần thao tác namespace. Không mở rộng những quyền đó chỉ vì thấy log denial; trước tiên xác minh **ứng dụng bình thường có cần thao tác không**.

Một số hành động như mount còn cần capability phù hợp, được kernel cho phép và chịu kiểm tra namespace/mount option. Rule AppArmor cho phép **không đồng nghĩa** kernel chắc chắn thực hiện thao tác.

### 6.4. Abstractions và tunables

`abstractions/base` và các file include khác giúp tái sử dụng nhóm quyền cho ứng dụng, thư viện, DNS, SSL, người dùng... Tuy nhiên, chúng có thể thay đổi theo bản phân phối hoặc phiên bản AppArmor, và đôi khi chứa quyền rộng hơn nhu cầu ứng dụng.

Quy tắc vận hành: ghi lại **phiên bản profile nguồn, các include, parser version và host/kernel** đã kiểm thử. Không đánh giá chỉ nhìn phần file profile chính mà bỏ qua include mở rộng.

## 7. Phối hợp AppArmor với các lớp bảo mật container

| Cơ chế | Đơn vị kiểm soát chính | Ví dụ | Vì sao cần bổ sung AppArmor? |
|---|---|---|---|
| UID/GID, mode, ACL | Ai sở hữu và được quyền đọc/ghi file | UID 10001 không đọc `0600` root-owned | DAC không diễn tả đầy đủ phạm vi file/exec theo vai trò ứng dụng |
| Linux capabilities | Quyền kernel chia nhỏ | Bỏ `CAP_SYS_ADMIN` | Vẫn cần giới hạn những file/exec mà tiến trình truy cập được |
| Seccomp | Lọc **syscall** theo số và argument có thể kiểm tra | Hạn chế syscall không cần | Không diễn tả dễ dàng “chỉ đọc file `/etc/orders/config.yaml`” |
| AppArmor | Policy MAC gắn với tiến trình | Chặn đọc file ngoài phạm vi, kiểm soát exec | Không thay thế seccomp/capability/egress và việc quản lý secret |
| SELinux | MAC dựa trên label/type và policy | Phân tách domain/process/file theo nhãn | Thường chọn theo nền tảng, có cách cấu hình và vận hành khác |
| Read-only root filesystem | Hạn chế ghi vào rootfs container | `readOnlyRootFilesystem: true` | Vẫn có volume có thể ghi và quyền đọc/exec đáng hạn chế |
| NetworkPolicy/firewall | Đường kết nối ingress/egress | Chỉ cho phép tới backend cụ thể | Không quyết định tiến trình có thể đọc file nào trước khi gửi |
| Registry signature/provenance, SBOM, CVE scan | Nguồn gốc, thành phần và lỗ hổng của artifact | Xác minh digest và signer | Không chứng minh mã khi chạy sẽ không thực hiện hành vi trái phép |
| Admission/RBAC | Quyền tạo Pod và gọi Kubernetes API | Chặn Pod unconfined; giới hạn service account | Không thay thế kiểm tra filesystem/process ở kernel |

Các lớp khác nhau giải quyết những giả định khác nhau. Một tiến trình đã bị chiếm quyền có thể dùng **mọi hành vi mà cả hệ thống vẫn cho phép**; do đó giới hạn phải bám vào nhu cầu ứng dụng, còn pipeline phải kiểm soát nguồn gốc image và thay đổi policy.

## 8. Docker: AppArmor default và profile tùy chỉnh

### 8.1. Docker Engine dùng AppArmor như thế nào?

Trên host Linux bật AppArmor và Docker Engine hỗ trợ tích hợp, Docker thường sử dụng một profile mặc định có tên **`docker-default`** để giới hạn container thông thường. Runtime có thể tạo/tải policy mặc định theo cách riêng. **Tên và nội dung chính xác cần xác minh trên host**, vì hành vi có thể khác khi dùng rootless, runtime khác, cấu hình bảo mật bị thay đổi hoặc host không bật AppArmor.

Không nên suy luận rằng mọi container chạy với `docker-default` chỉ vì `aa-status` liệt kê profile đó. Cần xem **container/tiến trình cụ thể** có mang profile ấy không.

### 8.2. Kiểm tra trạng thái trên host (chỉ đọc)

Khi có quyền đọc thông tin kernel/host:

~~~bash
# Một số bản phân phối có tiện ích aa-status.
sudo aa-status

# Trạng thái module AppArmor trên một số hệ.
cat /sys/module/apparmor/parameters/enabled

# Danh sách LSM hoạt động (nếu kernel cung cấp interface).
cat /sys/kernel/security/lsm

# Profile được gắn với tiến trình hiện tại (khi interface có sẵn).
cat /proc/self/attr/current
~~~

Không phải mọi hệ thống đều có tất cả đường dẫn/tiện ích trên; thiếu output không tự chứng minh AppArmor bị tắt. Cần đối chiếu cấu hình kernel, AppArmor LSM, trình quản lý policy và trạng thái runtime.

Từ phía Docker:

~~~bash
# Quan sát profile mà Docker báo cho một container đã tồn tại.
docker inspect --format '{{.AppArmorProfile}}' <ten-hoac-id-container>

# Kiểm tra security options của Docker Engine.
docker info --format '{{json .SecurityOptions}}'
~~~

Các trường và khả năng truy vấn phụ thuộc phiên bản Docker. `AppArmorProfile` rỗng hoặc `unconfined` cần được điều tra theo host/runtime, không tự động diễn giải giống nhau ở mọi môi trường.

### 8.3. Tải profile do nhóm quản trị cung cấp

Trong một **host lab dùng riêng** có AppArmor và công cụ parser, người quản trị có thể lưu policy đã review ở `/etc/apparmor.d/orders-demo` và tải nó:

~~~bash
# Thực hiện sau khi đã tạo/review profile trên host lab.
sudo apparmor_parser -r /etc/apparmor.d/orders-demo
sudo aa-status
~~~

Tham số `-r` yêu cầu thay thế/reload profile đã tồn tại theo công cụ/parser. Trong thực tế, nên validate policy, dùng quy trình cấu hình quản lý tập trung và ghi lại version. **Không sửa hoặc reload profile của host production chỉ để thử bài học**.

Khi profile tên `orders-demo` đã được tải và phù hợp với ứng dụng thử nghiệm:

~~~bash
docker run --rm \
  --security-opt apparmor=orders-demo \
  --security-opt no-new-privileges \
  --cap-drop ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  registry.example.org/team/orders-api@sha256:<digest-da-duyet>
~~~

Đoạn lệnh là **mẫu cú pháp cấu hình**, không phải lệnh chạy ngay: cần thay digest placeholder và chuẩn bị quyền/mount phù hợp với ứng dụng. `--read-only` có thể làm ứng dụng không ghi được vào `/var/lib/orders` nếu chưa mount volume tại đúng path. AppArmor không tự cấp quyền ghi vào volume và **một policy hợp lệ chưa chắc phù hợp với image cụ thể**.

### 8.4. Rủi ro khi chọn `unconfined` để chữa lỗi

Nếu một ứng dụng báo lỗi do profile quá chặt, thay ngay profile bằng `unconfined` sẽ làm mất lớp phòng vệ MAC ở phạm vi ấy. Hãy phân biệt:

1. Thiếu quyền thật cho thao tác hợp lệ, có thể sửa bằng rule hẹp.
2. Lệnh/process bất thường đang cố làm điều không cần thiết; chính denial là tín hiệu hữu ích.
3. Lỗi phát sinh bởi DAC, seccomp, mount read-only, capability hoặc network chứ không phải AppArmor.

Tạm thời thu thập evidence trong **môi trường thử nghiệm có kiểm soát**; quay lại enforce và kiểm thử trước phát hành.

## 9. Kubernetes: AppArmor thông qua securityContext

### 9.1. `RuntimeDefault`

Kubernetes hỗ trợ trường `appArmorProfile` trong Linux `securityContext` để yêu cầu profile cho Pod/container. Với `RuntimeDefault`, container runtime lựa chọn profile mặc định của nó **nếu AppArmor được hỗ trợ và cấu hình phù hợp**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: demo
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: registry.example.org/team/orders-api@sha256:<digest-da-duyet>
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
        appArmorProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

Đây là cấu hình **minh họa**. Thay digest placeholder, bổ sung các trường chạy ứng dụng và volume nếu cần; profile mặc định **khác nhau giữa runtime/host**, không nên giả định containerd, CRI-O và Docker có cùng nội dung.

Nếu AppArmor không có trên node hoặc runtime không cung cấp profile phù hợp, hành vi khởi động/chấp nhận Pod phụ thuộc phiên bản Kubernetes/runtime và cấu hình thực tế. Một cấu hình YAML có `RuntimeDefault` **chưa đủ làm bằng chứng bảo vệ có hiệu lực**; cần kiểm tra các node dự kiến chạy workload và trạng thái tiến trình.

### 9.2. `Localhost` với profile cụ thể

Để áp một profile đã được quản trị trên node:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-local
  namespace: demo
spec:
  containers:
    - name: app
      image: registry.example.org/team/orders-api@sha256:<digest-da-duyet>
      securityContext:
        appArmorProfile:
          type: Localhost
          localhostProfile: orders-demo
~~~

`localhostProfile` tham chiếu **tên profile đã được tải vào kernel trên node**, không phải đường dẫn file bên trong image hay một policy được API server tự tạo. Muốn sử dụng trên nhiều worker node:

- Chuẩn bị và tải profile được kiểm soát phiên bản trên **mọi node có thể schedule Pod**, hoặc giới hạn scheduler vào node group đã chuẩn bị.
- Kiểm tra tên profile, cú pháp, trạng thái enforce và nội dung chính sách nhất quán giữa các node.
- Chú ý node autoscaling: node mới có thể chưa được cài profile. Quy trình bootstrapping/DaemonSet đặc quyền được thiết kế và thẩm định riêng; **không cho workload ứng dụng tự sửa policy host**.
- Nếu một node thiếu profile hoặc runtime không hỗ trợ, Pod có thể không khởi chạy đúng kỳ vọng. Thiết kế kiểm tra readiness và giám sát tình trạng này.

Đây là lý do `Localhost` đem lại độ kiểm soát cao hơn nhưng cũng tạo **nghĩa vụ quản lý vòng đời policy ở node**.

### 9.3. Chính sách ở cấp Pod và container

AppArmor profile có thể được khai báo tại Pod hoặc container security context, tùy API/version hỗ trợ. Khi có cả hai, khai báo ở container sẽ áp dụng cho container ấy theo quy tắc kế thừa. Với workload gồm nhiều container (app, sidecar, init container), cần xác định rõ **profile của từng loại container**.

Container sidecar thường có nhu cầu khác ứng dụng chính. Một profile rộng chỉ để hỗ trợ sidecar có thể vô tình làm yếu policy nếu áp chung cho tất cả container. Với profile `Localhost`, cần bảo đảm tất cả Pod/container được gắn **đúng tên profile** và chạy trên node đã load profile đó.

### 9.4. Tài liệu cũ dùng annotation

Một số ví dụ Kubernetes cũ biểu diễn AppArmor thông qua annotation dạng `container.apparmor.security.beta.kubernetes.io/<container-name>`. Trong những phiên bản hỗ trợ trường chính thức `appArmorProfile`, nên dùng cấu trúc API hiện hành và kiểm tra khả năng tương thích. Đừng ghép cả annotation cũ và trường mới với giá trị mâu thuẫn hoặc coi một file YAML cũ là bằng chứng cluster mới đang cưỡng chế đúng policy.

### 9.5. Pod Security Standards và AppArmor

Pod Security Standards ở các mức **Baseline/Restricted** kiểm soát những cấu hình AppArmor không phù hợp, đặc biệt các trường hợp yêu cầu `Unconfined` trong phạm vi áp dụng của policy. Tuy nhiên:

- Pod Security Admission chỉ có tác dụng khi được bật và cấu hình nhãn namespace/policy đúng.
- Baseline/Restricted không phân tích **nội dung chi tiết** của `orders-demo` để chứng minh least privilege.
- RuntimeDefault được cho phép **không tự chứng minh node đã bật AppArmor** hay profile mặc định bao phủ đường truy cập cần giới hạn.
- Với yêu cầu chặt, có thể bổ sung admission policy chỉ chấp nhận profile đã kiểm toán hoặc kiểm tra bổ sung ở tầng triển khai.

Điều cần kiểm chứng là **policy admission + profile thực tế + hành vi tiến trình**, không chỉ một YAML đẹp.

## 10. Workflow thiết kế profile theo nhu cầu ứng dụng

### Bước 1 — Xác định danh sách hành vi được phép

Ghi một “behavior contract” cho `orders-api`:

| Hành vi | Cần hay không? | Bằng chứng | Quy tắc ứng viên |
|---|---|---|---|
| Đọc binary, shared libs | Có | Process start, dynamic loader, strace ở lab | Quyền execute/`m`/`r` chính xác |
| Đọc cấu hình `/etc/orders/config.yaml` | Có | Cấu hình ứng dụng | Rule `r` cho file/path cụ thể |
| Ghi `/var/lib/orders/**` | Có | Kiểm thử chức năng ghi state | Rule `rwk` nếu app cần locking |
| Ghi `/tmp/orders/**` | Có thể | Trace tempfile và lifecycle | Chỉ cấp thư mục temp riêng |
| Chạy shell hoặc công cụ quản trị | Không trong path nghiệp vụ | Design review | Không thêm exec rule rộng |
| Đọc `/etc/shadow` | Không | Dữ liệu ngoài chức năng | Không cho quyền; có thể `deny` rõ mục đích |
| Thực hiện mount hoặc ptrace process khác | Không | Threat model/requirements | Không cấp capability/rule không cần |
| Gọi backend qua TCP | Có | Inventory service dependencies | Network rule phù hợp + network egress policy |
| Đọc secret của ứng dụng | Nếu có | Secret design | Hạn chế file access, rotation và Pod identity |

Hành vi “không cần” không tự suy ra phải có một dòng `deny` cho mọi path. **Profile whitelist chính xác** thường dễ duy trì hơn danh sách chặn vô tận; có thể dùng deny tường minh để diễn đạt một số ranh giới đặc biệt và xử lý audit theo chủ đích.

### Bước 2 — Tạo profile ban đầu từ nguồn tin cậy

Quản lý profile cùng mã hạ tầng hoặc kho chính sách có review:

- Ghi rõ owner của policy, ứng dụng, image digest hoặc release tương thích, node OS/AppArmor version.
- Bắt đầu từ rule tối thiểu và các include đã được thẩm định; tránh wildcard tràn lan.
- Chọn tên dễ truy vết theo ứng dụng/nhóm; tránh tái sử dụng một tên profile nhưng với nội dung khác nhau giữa các node.
- Review các quy tắc exec, capabilities, network, mount, ptrace, signal và các thư mục có dữ liệu nhạy cảm.
- Kiểm tra policy trước khi load; tổ chức cần cơ chế rollback và kiểm tra sau cập nhật.

### Bước 3 — Quan sát nhu cầu trong môi trường lab/staging

Trên host có AppArmor, công cụ như `aa-genprof` và `aa-logprof` có thể giúp thu thập log và gợi ý rule. Công cụ đó **không thể tự phân biệt thao tác hợp lệ với hành vi độc hại**, vì một thao tác xấu có thể xuất hiện trong log đúng lúc đang học policy.

Nguyên tắc:

1. Chạy test chức năng **bình thường và được kiểm soát**, bao gồm startup, healthcheck, shutdown, rotate log, chứng chỉ, reload config, restart và các luồng ít gặp.
2. Thu thập file path, operation, process, profile, thời điểm và tình huống dẫn đến sự kiện.
3. Xét từng đề xuất của công cụ bằng threat model. Không tự động chấp nhận tất cả rule trong log.
4. Thử các case tiêu cực: đọc file không cần, execute binary ngoài allowlist, dùng capability không được cấp.
5. Điều chỉnh rule hẹp và chạy test lại cho đến khi chức năng hợp lệ hoạt động **và hành vi cần chặn vẫn bị chặn**.

### Bước 4 — Chuyển sang enforce và rollout có kiểm soát

Sau giai đoạn quan sát, chuyển policy đã review sang enforce trong môi trường phù hợp, kiểm thử trên node/runtime chính thức và rollout từng phần. Giám sát:

- Tỷ lệ Pod khởi động thất bại, lỗi `permission denied` và readiness.
- Log AppArmor denial phân loại theo profile, executable, path, operation.
- Các request/transaction nghiệp vụ bị ảnh hưởng.
- Sự thay đổi image/runtime/dependency làm xuất hiện nhu cầu truy cập mới.

Một policy “không có denial” có thể quá rộng; một policy “có nhiều denial” có thể đang chặn đúng hành vi xấu **hoặc** đang phá chức năng. Cần đủ bằng chứng để phân loại.

## 11. Đọc và chẩn đoán log AppArmor

### 11.1. Ví dụ sự kiện denial

Một log kernel/audit trên host hỗ trợ AppArmor có thể có dạng gần như sau (chỉ minh họa):

~~~text
audit: type=1400 apparmor="DENIED" operation="open"
profile="orders-demo" name="/etc/shadow" pid=2468
comm="orders-api" requested_mask="r" denied_mask="r"
fsuid=10001 ouid=0
~~~

Đọc từng trường:

| Trường | Cách hiểu | Điều không suy ra |
|---|---|---|
| `apparmor="DENIED"` | AppArmor báo đã từ chối thao tác ở ngữ cảnh này | Không chứng minh đã có sự cố hoặc dữ liệu bị lấy |
| `profile="orders-demo"` | Profile liên quan đến decision | Không chứng minh policy hiện đã được rollout đúng trên mọi node |
| `operation="open"` | Loại thao tác bị kiểm tra | Không tự kể đầy đủ chuỗi lời gọi của ứng dụng |
| `name="/etc/shadow"` | Đường dẫn được báo trong ngữ cảnh audit | Không bảo đảm khớp nguyên văn path ở source code |
| `requested_mask="r"` | Quyền được yêu cầu | Không chứng minh quá trình đọc đã thành công |
| `denied_mask="r"` | Phần quyền bị từ chối | Không nói tất cả các cơ chế bảo vệ khác hoạt động thế nào |
| `fsuid=10001` | FSUID liên quan tới phép kiểm tra | Không thay thế toàn bộ RUID/EUID/GID/capability |

Các field log thực tế thay đổi theo kernel, AppArmor version và hệ thống audit. Trong complain mode, event có thể phản ánh hành vi **đã được cho qua nhưng ghi nhận**. Không gắn một ý nghĩa cứng cho mọi loại event mà không xem mode và rule.

### 11.2. Nguồn log và công cụ quan sát

Trên host lab Linux có quyền phù hợp:

~~~bash
# Trạng thái profile đang load và chế độ.
sudo aa-status

# Sự kiện kernel gần đây, lọc theo AppArmor.
sudo journalctl -k --since "30 minutes ago" | grep -i apparmor

# Nếu hệ thống dùng auditd, xem theo quy trình audit của host.
sudo ausearch -m AVC,USER_AVC -ts recent
~~~

Các nguồn và định dạng khác nhau theo bản phân phối. Có nơi AppArmor log đi vào kernel journal, có nơi qua auditd, syslog hoặc collector. Lệnh `ausearch` ở trên là ví dụ khi loại event được hệ thống ghi nhận; không phải mọi log AppArmor đều xuất hiện với cùng type. **Thiếu event có thể do coverage/retention/suppression**, không chứng minh hành vi không xảy ra.

### 11.3. Các nguyên nhân gây lỗi dễ nhầm với AppArmor

| Triệu chứng | Kiểm tra ban đầu | Vì sao cần phân biệt |
|---|---|---|
| `EACCES` khi mở file | AppArmor audit, UID/GID, ACL, traverse path, mount flags | DAC hoặc LSM khác có thể chặn dù AppArmor đã cho phép |
| `EPERM` khi mount/ptrace | CapEff, seccomp, AppArmor, namespace, kernel | Có thể do thiếu capability, không phải thiếu file rule |
| `EROFS` khi ghi | Rootfs và volume mount có read-only không | Thêm `w` vào profile không biến filesystem read-only thành ghi được |
| Binary không thực thi được | Mode `x`, AppArmor exec rule, mount `noexec`, loader | Một rule `ix` không chữa được đường dẫn executable sai |
| Pod không khởi động với `Localhost` | AppArmor có bật, profile có load trên đúng node, kubelet/runtime logs | Profile thiếu hoặc không tương thích khác với một DENIED của ứng dụng |
| Không có log nhưng phát hiện hành vi bất thường | Label profile, mode, audit policy, logging pipeline | Workload có thể unconfined hoặc rule quá rộng/không ghi log |

### 11.4. Quy trình điều tra một denial

1. **Ghi rõ hành vi:** Tiến trình/Pod/container nào, image digest nào, thời điểm nào, syscall/operation/path nào?
2. **Kiểm tra hiệu lực:** Node có AppArmor không; profile nào đang gắn; mode enforce/complain; rule/includes phiên bản nào?
3. **Đối chiếu chức năng:** Hành động có nằm trong behavior contract của ứng dụng không? Có liên quan đến một lần deploy hoặc dependency mới không?
4. **Phân biệt lớp chặn:** DAC, capabilities, mount, seccomp, LSM khác và AppArmor có thể gây lỗi tương tự.
5. **Chọn thay đổi nhỏ:** Nếu hợp lệ, cấp đúng path/quyền/exec rule; nếu bất thường, giữ deny và điều tra dấu hiệu mã độc, secret hoặc image bị thay đổi.
6. **Xác minh kép:** Thao tác hợp lệ thành công và hành vi ngoài phạm vi vẫn bị từ chối. Lưu ticket, diff policy và kết quả test.

## 12. Kiểm chứng profile thực chạy trong Kubernetes

### 12.1. Kiểm tra manifest và trạng thái Pod

Các lệnh **chỉ đọc**, sử dụng cluster/namespace mà bạn được phép kiểm tra:

~~~bash
kubectl get pod orders-api -n demo -o yaml
kubectl describe pod orders-api -n demo

# Nếu dùng securityContext ở cấp container.
kubectl get pod orders-api -n demo \
  -o jsonpath='{.spec.containers[0].securityContext.appArmorProfile.type}'
~~~

Khi Pod dùng cấu hình cấp Pod, đường dẫn JSONPath ở trên có thể rỗng **mà workload vẫn thừa hưởng profile cấp Pod**. Vì vậy cũng kiểm tra `.spec.securityContext.appArmorProfile`, những init container, sidecar và các mutation/admission thực tế. YAML/Pod spec chỉ chứng minh **yêu cầu cấu hình**, chưa chứng minh kernel đã enforce.

### 12.2. Kiểm tra profile của tiến trình

Trong một số môi trường Linux, profile AppArmor hiện tại xuất hiện ở:

~~~bash
# Chỉ khi image có công cụ cat và RBAC cho phép kubectl exec.
kubectl exec -n demo orders-api -c app -- cat /proc/1/attr/current
~~~

Output có thể hiển thị tên profile và chế độ, ví dụ `orders-demo (enforce)`. Nếu container không có shell/cat, hoặc `/proc` bị giới hạn, có thể kiểm tra bằng telemetry do runtime/node cung cấp; **không cài tool vào production image chỉ để quan sát**. Thông tin `/proc/1` là của tiến trình PID 1 trong PID namespace của container; nếu worker process chuyển profile, phải kiểm tra PID tương ứng.

### 12.3. Kiểm tra trên node

Chỉ admin của môi trường thử nghiệm mới cần thao tác tại node:

~~~bash
sudo aa-status
sudo journalctl -k --since "15 minutes ago" | grep -i apparmor
~~~

Liên kết node nơi Pod chạy, profile được load trên node ấy và event của đúng workload. Khi có nhiều node image/OS khác nhau, cần kiểm chứng **từng node pool**, nhất là sau autoscaling, nâng cấp kernel hoặc thay container runtime.

## 13. Lab an toàn: đọc policy và mô phỏng quyết định

Các bài tập dưới đây dùng dữ liệu giả và môi trường lab. Không tắt policy của host production hoặc áp policy chưa được kiểm thử vào workload đang phục vụ dữ liệu thật.

### Lab A — Đọc rule theo nhu cầu

Cho profile giả lập:

~~~apparmor
profile orders-mini {
  #include <abstractions/base>
  /usr/local/bin/orders-api ix,
  /etc/orders/config.yaml r,
  /var/lib/orders/** rw,
  /tmp/orders/** rw,
  deny /etc/shadow r,
}
~~~

Giả sử quy tắc include không cấp thêm quyền liên quan tới các tình huống hỏi, và thao tác đã thỏa DAC/capabilities/khác. Dự đoán:

| Hành động | AppArmor rule gợi ý kết quả | Vì sao |
|---|---|---|
| Đọc `/etc/orders/config.yaml` | Cho phép | Có `r` đúng file |
| Ghi `/etc/orders/config.yaml` | Từ chối | Chỉ có `r`, không có `w` |
| Ghi `/var/lib/orders/state.json` | Cho phép | Phù hợp `rw` dưới cây state |
| Đọc `/etc/shadow` | Từ chối | Có deny tường minh |
| Chạy `/bin/sh` | Từ chối nếu không có exec rule ở include/profile | Không được cho phép execute trong mô hình bài tập |
| Ghi `/tmp/orders/cache` | Cho phép | Rule cho phép ghi đúng cây temp |

**Đáp án có điều kiện:** “Cho phép theo rule” không đảm bảo syscall thành công; UID/GID, mount read-only, seccomp hoặc chính sách khác có thể vẫn chặn. Với profile thực, phải mở rộng các include trước khi kết luận thiếu exec rule.

### Lab B — Chẩn đoán lỗi không phải AppArmor

Tình huống: `orders-api` chạy UID 10001; profile cho phép `/var/lib/orders/** rwk,`. Ứng dụng vẫn báo:

~~~text
open("/var/lib/orders/state.db", write) -> EROFS
~~~

**Câu hỏi:** Có nên thêm `/** rwk,` vào profile?

**Gợi ý:** Không. `EROFS` trước hết gợi ý filesystem/mount read-only. Kiểm tra `readOnlyRootFilesystem`, `volumeMounts.readOnly`, cờ mount và đặc tính storage. Khi cần ghi state, thiết kế volume ghi riêng ở `/var/lib/orders`. AppArmor cho phép ghi không thể làm mount đọc thành mount ghi.

### Lab C — So sánh RuntimeDefault và Localhost

Nhóm có ba node:

~~~text
node-a: AppArmor enabled, profile orders-demo loaded in enforce
node-b: AppArmor enabled, profile orders-demo not loaded
node-c: AppArmor disabled
~~~

Hai Pod:

~~~text
Pod X: appArmorProfile.type: RuntimeDefault
Pod Y: appArmorProfile.type: Localhost
       appArmorProfile.localhostProfile: orders-demo
~~~

Hãy phân tích:

1. Với Pod Y, node nào **đã đáp ứng điều kiện profile được load**?
2. Có thể kết luận Pod X trên ba node sẽ được bảo vệ như nhau không?
3. Làm sao tổ chức bảo đảm Pod Y chỉ được schedule vào node đã chuẩn bị policy?
4. Khi autoscaler tạo node mới, điều kiện kiểm tra nào phải có trước khi đưa node vào phục vụ?

**Gợi ý:** Chỉ node-a được mô tả rõ có profile Localhost đã load ở enforce. RuntimeDefault phụ thuộc runtime/kernel, không suy ra cùng nội dung hoặc hiệu lực trên mọi node. Dùng image/node bootstrap được quản lý, inventory/version, taints/labels hoặc cơ chế scheduling phù hợp, admission và giám sát thực tế. Đừng dùng nhãn node tự khai như bằng chứng duy nhất nếu người không tin cậy có quyền sửa nhãn.

### Lab D — Trích xuất audit và phân loại

Cho các sự kiện giả lập:

~~~text
10:00 apparmor="DENIED" profile="orders-demo" operation="open" name="/etc/shadow" denied_mask="r"
10:03 apparmor="DENIED" profile="orders-demo" operation="open" name="/var/lib/orders/state.db" denied_mask="w"
10:05 apparmor="ALLOWED" profile="orders-demo" operation="open" name="/tmp/orders/cache" requested_mask="w"
~~~

**Câu hỏi:** Sự kiện nào đáng ưu tiên điều tra hành vi trái phép? Sự kiện nào có thể là policy chưa khớp nghiệp vụ? Dòng `ALLOWED` có nghĩa profile bảo vệ tốt không?

**Gợi ý:** Đọc `/etc/shadow` là ngoài behavior contract, nên điều tra process/input dù deny có thể đã chặn. Ghi state bị từ chối có thể do thiếu rule hoặc path mismatch, cần kiểm tra policy đã load, mode và runtime; nếu rule dự kiến cho phép `/var/lib/orders/**` thì có thể phiên bản policy thực không giống giả định. `ALLOWED` có thể xuất hiện trong complain/đường audit nhất định và chưa tự chứng minh mức độ bảo vệ; cần xác nhận mode và policy tổng thể.

### Lab E — Phân tích rủi ro của wildcard

So sánh hai ý tưởng:

~~~apparmor
# Policy A: diễn tả rõ thư mục ghi.
/var/lib/orders/** rwk,
/tmp/orders/** rwk,

# Policy B: quyền ghi rộng trong toàn bộ container.
/** rwk,
~~~

Nhóm nào bảo vệ tốt hơn một ứng dụng có nguy cơ bị chiếm quyền? Vì sao `readOnlyRootFilesystem: true` vẫn không làm Policy B trở thành lựa chọn tốt trên mọi volume?

**Gợi ý:** Policy A gần với principle of least privilege hơn, trong khi Policy B có thể cho ghi ở mọi mount còn ghi được. Root filesystem chỉ đọc không đồng nghĩa các volume, secret, socket hoặc path gắn thêm đều chỉ đọc. Cần kết hợp AppArmor, mount policy, quyền DAC và giới hạn runtime.

## 14. Những sai lầm phổ biến khi vận hành AppArmor

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Node bật AppArmor thì mọi Pod được bảo vệ.” | Phải xác minh profile/mode trên **tiến trình**, không chỉ trạng thái LSM của node. |
| “`RuntimeDefault` là một nội dung profile chuẩn giống hệt mọi runtime.” | Nội dung do runtime/host quyết định, có thể khác nhau giữa node và phiên bản. |
| “Có dòng `deny /etc/shadow r,` thì không thể lộ secret.” | Secret có thể ở path khác, env, API hoặc volume đã được cho đọc; cần quản lý secret và quyền ứng dụng. |
| “Complain mode cũng ngăn các vi phạm như enforce.” | Complain chủ yếu để quan sát; phải kiểm tra ngữ nghĩa các rule và chuyển enforce sau khi review. |
| “Không có log denial nghĩa là profile hoàn hảo.” | Policy có thể quá rộng, unconfined, audit bị thiếu hoặc một hành vi nguy hiểm vẫn được phép. |
| “Càng nhiều wildcard càng an toàn vì đỡ lỗi.” | Wildcard quá rộng mở rộng bề mặt hành vi được phép, làm policy mất ý nghĩa. |
| “AppArmor thay thế seccomp.” | AppArmor giới hạn hành vi/tài nguyên theo policy; seccomp lọc syscall, bổ sung cho nhau. |
| “AppArmor cho phép `r` thì chắc chắn đọc được.” | DAC, ACL, mount, LSM khác vẫn có thể chặn. |
| “Localhost profile nằm trong image.” | Profile phải được chuẩn bị/tải trên host/node theo cơ chế AppArmor và runtime hỗ trợ. |
| “Đổi YAML rồi là node đã enforce profile mới.” | Cần xác nhận node load đúng phiên bản, Pod thực chạy đúng profile và log/test hành vi. |
| “Để app hết lỗi, chuyển tạm mọi Pod production sang Unconfined.” | Giải quyết symptom bằng cách bỏ lớp bảo vệ, làm tăng rủi ro; phải điều tra và thêm rule hẹp. |
| “AppArmor đã chặn một syscall nên không cần ứng phó sự cố.” | Denial là tín hiệu; cần tìm nguồn hành vi, phạm vi workload, credential và dấu hiệu liên quan. |

## 15. Playbook phát hiện, cô lập và khôi phục

Giả sử giám sát phát hiện `orders-api` cố đọc file nhạy cảm trái behavior contract hoặc cố thực thi shell không được phép. Cách ứng phó:

1. **Ghi nhận và bảo toàn:** Lưu thời điểm, node, namespace, Pod UID, container ID, image digest, profile/mode, event AppArmor, process tree và log ứng dụng. Giữ bản policy đang load, include và build provenance để có thể tái hiện.
2. **Xác minh:** Xác định event là deny thật ở enforce hay event quan sát ở complain. Đối chiếu operation/path với yêu cầu nghiệp vụ và những thay đổi mới.
3. **Khoanh vùng:** Tìm Pod/container khác dùng cùng digest/profile, cùng node hoặc cùng dependency. Kiểm tra có mount secret/hostPath, RBAC và network egress nào có thể làm tăng tác động.
4. **Cô lập khi cần:** Hạn chế rollout/image nghi vấn, giới hạn network hoặc thay Pod bằng artifact đã kiểm chứng trong môi trường sạch; tuân theo playbook vận hành để tránh mất chứng cứ.
5. **Sửa gốc:** Nếu đây là hành vi bất thường, điều tra source, dependency, build/registry, runtime và credential; vá lỗi ứng dụng. Nếu là false positive về policy, thêm đúng rule tối thiểu sau review, không chuyển hàng loạt sang unconfined.
6. **Kiểm chứng:** Chạy test chức năng và test từ chối trên cluster/staging tương đương production. Kiểm tra mode enforce, profile theo PID, audit và behavior sau rollout.
7. **Hậu kiểm:** Cập nhật threat model, profile baseline, quy trình CI/CD, inventory node và lịch rà policy khi runtime/image đổi; lưu kết quả ứng phó để theo dõi cải tiến.

**Không bỏ qua bằng chứng thiếu:** Nếu log không đủ độ sâu để biết hành động đã thực hiện hay chưa, phải nêu rõ sự không chắc chắn thay vì khẳng định “không có xâm nhập”.

## 16. Checklist đánh giá một workload đã có AppArmor

- [ ] Kiểm tra AppArmor/LSM thực sự được bật trên **các node** có thể chạy workload.
- [ ] Xác minh profile **đang load** và mode enforce trên node, không chỉ tồn tại file trong `/etc/apparmor.d`.
- [ ] Xác minh từng Pod/container/init/sidecar dùng đúng profile và runtime đã áp profile.
- [ ] Với `Localhost`, có cơ chế phân phối policy nhất quán và kiểm chứng node mới sau autoscaling.
- [ ] Với `RuntimeDefault`, đã kiểm tra phạm vi policy và sự khác biệt giữa runtime/OS/node pool.
- [ ] Danh sách quyền file/exec/network/capability dựa trên behavior contract, tránh wildcard rộng không cần.
- [ ] Kiểm tra các include/abstractions, exec transitions và khả năng rời confinement.
- [ ] Giữ UID/GID non-root, `allowPrivilegeEscalation: false`, giảm capabilities, seccomp và filesystem/mount chỉ đọc khi phù hợp.
- [ ] Secret, service account, RBAC và egress được giới hạn độc lập; AppArmor không thay thế những kiểm soát này.
- [ ] Có test **được phép** và test **bị từ chối**, gồm luồng startup, reload, log rotate, lỗi, shutdown và thay đổi dependency.
- [ ] Có thu thập audit/journal với retention và correlation theo node, namespace, Pod, image digest, profile, thời điểm.
- [ ] Không chuyển complain/unconfined vào production để giải quyết một denial chưa được phân loại.
- [ ] Tất cả policy change qua review, versioning, rollout và rollback có thể kiểm toán.
- [ ] Có playbook xử lý denial đáng ngờ, liên kết với scan image/SBOM, registry provenance và giám sát runtime.

## 17. Tổng kết

**AppArmor là chính sách MAC ở lớp kernel gắn với tiến trình**, giúp giới hạn các thao tác mà mã chạy bên trong container có thể thực hiện. Giá trị thực của nó đến từ một profile **đúng nhu cầu, đúng runtime và thực sự được enforce**. Việc AppArmor xuất hiện trong danh sách LSM của node hay trong YAML của Pod chỉ là một phần của chuỗi bằng chứng.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, AppArmor bổ sung một lớp bảo vệ quan trọng sau các giai đoạn build và phân phối image: dù image đã được kiểm tra, một lỗi ứng dụng hoặc thành phần độc hại có thể vẫn xuất hiện khi chạy. Kết hợp **đúng UID/GID, capabilities tối thiểu, seccomp, filesystem/volume hợp lý, chính sách Kubernetes, quản lý secret, hạn chế egress và audit runtime** giúp giảm khả năng và phạm vi ảnh hưởng. Khi có event bị từ chối, điều tra theo **profile, thao tác, nguồn hành vi và bằng chứng** thay vì vô hiệu hóa confinement.

## Tài liệu tham khảo để đối chiếu khi triển khai

1. [AppArmor — Official Documentation](https://apparmor.net/): khái niệm, chính sách, kernel/user-space tooling và tài liệu theo phiên bản.
2. [AppArmor Wiki](https://gitlab.com/apparmor/apparmor/-/wikis/home): hệ sinh thái AppArmor, profile và hướng dẫn quản trị.
3. [Ubuntu — AppArmor](https://ubuntu.com/server/docs/security-apparmor): quản lý profile, enforce/complain, audit và công cụ trên hệ Ubuntu.
4. [Docker — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): tích hợp Docker Engine, `docker-default`, profile tùy chỉnh.
5. [Kubernetes — AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/): cấu hình `appArmorProfile`, `RuntimeDefault`, `Localhost` và kiểm thử.
6. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): triển khai profile kết hợp capabilities, seccomp, UID/GID.
7. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và chính sách đặc quyền.
8. [Linux kernel — AppArmor documentation](https://docs.kernel.org/admin-guide/LSM/apparmor.html): nền tảng LSM và hành vi tại kernel.
9. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản trị rủi ro container nhiều lớp.

> **Giới hạn áp dụng:** AppArmor là cơ chế của **Linux**; cú pháp và khả năng rule, trạng thái mặc định, cách load policy và thông tin audit phụ thuộc kernel, phiên bản AppArmor, bản phân phối, container runtime và Kubernetes. Cần kiểm chứng chính sách trong môi trường tương đương production và ghi rõ phiên bản/tình trạng enforce trước khi kết luận một workload được bảo vệ.
