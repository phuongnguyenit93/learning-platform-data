# Setuid, setgid và các đường nâng quyền

> **Bối cảnh:** Bài học thuộc chương **Đặc quyền Linux** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Trong chuỗi bảo mật container từ thiết kế và build image, quét lỗ hổng, lập SBOM, phân phối qua registry đến vận hành Pod/Kubernetes, người học cần xác định **bằng cách nào một tiến trình có thể nhận quyền mạnh hơn quyền lúc khởi chạy**. Hiểu setuid/setgid là tiền đề để cấu hình Linux capabilities, secret, filesystem, admission policy, giám sát runtime và ứng phó sự cố.

Một tiến trình đang chạy dưới UID 10001 không mặc nhiên có quyền đọc file thuộc UID 0. Tuy nhiên, nếu nó được phép thực thi một chương trình mang bit **set-user-ID** (setuid), chương trình đó có thể chạy với **effective UID (EUID)** của chủ file. Nếu chương trình có lỗi xử lý đầu vào hoặc gọi những thành phần không đáng tin, nó có thể trở thành **đường nâng quyền**. Setgid có cơ chế tương tự ở phía nhóm. Trong container, mức ảnh hưởng thực tế còn phụ thuộc namespace, Linux capabilities, các tùy chọn mount và chính sách runtime.

**Thông điệp trung tâm:** Non-root là một lớp giảm rủi ro, nhưng cần kiểm tra **mọi cơ chế có thể mở rộng quyền**, không chỉ giá trị `USER` hoặc `runAsUser`.

## 1. Kết quả cần đạt

Hoàn thành bài học, người học có thể:

1. Giải thích **real UID/GID**, **effective UID/GID**, **saved set-user/group ID** và sự thay đổi các giá trị này khi thực thi file setuid/setgid.
2. Nhận dạng mode `4755`, `2755`, `2770`, `1777`; phân biệt **setgid executable** và **setgid directory**.
3. Phân tích các điều kiện khiến setuid/setgid không tạo hiệu ứng mong đợi: `no_new_privs`, mount `nosuid`, tracing và cơ chế namespace.
4. Nhận diện những đường nâng quyền thực tế trong container: helper setuid có lỗi, file capabilities dư thừa, quyền mount/host socket rộng, cấu hình runtime đặc quyền, credential và RBAC.
5. Kiểm kê các executable có quyền đặc biệt, đề xuất phòng vệ Docker/Kubernetes và diễn giải bằng chứng trong một tình huống điều tra.

## 2. Mô hình quyền: ai khởi chạy và ai được phép làm gì?

### 2.1. Real, effective và saved IDs

Linux duy trì nhiều danh tính cho một tiến trình. Để hiểu setuid/setgid, cần phân biệt:

| Thuộc tính | Viết tắt | Vai trò khái quát |
|---|---|---|
| Real user ID | RUID | Danh tính của người/chủ thể đã khởi chạy tiến trình; thường dùng trong kiểm tra một số thao tác quản lý tiến trình |
| Effective user ID | EUID | Danh tính thường quyết định kiểm tra quyền truy cập tài nguyên và các thao tác đặc quyền |
| Saved set-user-ID | SUID (saved ID) | Cho phép tiến trình chuyển qua lại giữa một số giá trị danh tính được lưu theo quy tắc kernel, tùy tình huống |
| Real/effective/saved group IDs | RGID/EGID/SGID | Bộ giá trị tương ứng ở phía nhóm |
| Supplementary groups | — | Các nhóm bổ sung được xem xét khi kiểm tra quyền theo nhóm |
| Filesystem UID/GID | FSUID/FSGID | ID dùng trong các phép kiểm tra filesystem; thông thường đi theo effective ID, nhưng có thể được thay đổi bởi API tương ứng |

**Tránh nhầm:** Chữ viết tắt `SUID` đôi khi chỉ **bit set-user-ID trên file**, đôi khi chỉ **saved user ID** của tiến trình. Hai khái niệm có liên hệ nhưng không giống nhau. Khi thảo luận cần nói rõ đang đề cập **bit trên executable** hay **credential trong tiến trình**.

Ví dụ trước khi chạy executable đặc biệt:

~~~text
RUID = 10001    EUID = 10001    Saved UID = 10001
RGID = 10001    EGID = 10001    Saved GID = 10001
~~~

Giả sử một executable **do UID 0 sở hữu** và có bit setuid. Nếu các điều kiện kernel cho phép setuid có hiệu lực, khi tiến trình UID 10001 thực thi file đó, các ID có thể trở thành:

~~~text
RUID = 10001    EUID = 0    Saved UID = 0
RGID = 10001    EGID = 10001    Saved GID = 10001
~~~

Nhờ EUID 0, chương trình có thể thực hiện những thao tác mà tiến trình UID 10001 bình thường không làm được, **trong phạm vi namespace và quyền được kernel/runtime cho phép**. Đây chính là lý do chương trình setuid phải có thiết kế và kiểm thử bảo mật đặc biệt.

### 2.2. Tại sao không chỉ xem output của `whoami`?

Lệnh `whoami` thường hiển thị tên tương ứng với **effective UID**. Nó không cho biết đủ real/saved IDs, nhóm bổ sung, capabilities hay namespace mapping. Khi điều tra, nên kết hợp:

~~~bash
id
cat /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Trong `/proc/<pid>/status`, trường `Uid:` và `Gid:` thường liệt kê **real, effective, saved, filesystem ID** theo thứ tự; `Groups:` là nhóm bổ sung, `NoNewPrivs:` cho biết trạng thái no-new-privileges, và các trường `Cap*` mô tả capabilities. Tham số `self` chỉ phản ánh **tiến trình đang chạy lệnh kiểm tra**; với chương trình thay danh tính trong lúc chạy, cần xem đúng PID/thời điểm.

### 2.3. Linux credentials không phải quyền Kubernetes

Một tiến trình có UID 0 **bên trong container** không mặc định có quyền quản trị Kubernetes API. Quyền gọi API phụ thuộc credential/service account và RBAC mà workload được cấp. Ngược lại, tiến trình UID 10001 vẫn có thể gọi API với quyền rất rộng nếu được cấp token có RBAC mạnh. Vì thế cần threat model cả **quyền Linux** và **quyền danh tính dịch vụ**.

## 3. Setuid và setgid trên executable

### 3.1. Bit setuid: chuyển effective UID khi `execve`

Khi một file thực thi đủ điều kiện được khởi chạy qua `execve`, kernel có thể dùng **owner UID của executable** làm effective UID cho tiến trình mới nếu bit setuid được đặt.

~~~text
Trước exec:
  Process: RUID=10001, EUID=10001

Executable:
  /usr/local/bin/approved-helper
  Owner: UID=0, GID=0
  Mode: 4755   (-rwsr-xr-x)

Sau exec (nếu setuid có hiệu lực):
  Process: RUID=10001, EUID=0
~~~

Điều này **không có nghĩa** chương trình gọi tùy ý tất cả hành động quản trị; việc được phép vẫn chịu ảnh hưởng capabilities, namespace, seccomp, LSM, mount và logic ứng dụng. Nhưng đây là vùng rủi ro cao vì helper thường được thiết kế để thao tác với tài nguyên người dùng thường không thể truy cập.

Một số hệ thống có chương trình setuid để thực hiện chức năng hợp pháp như cập nhật thông tin tài khoản. **Có setuid không tự động là lỗ hổng**; rủi ro xuất hiện khi chương trình, cấu hình hoặc phạm vi quyền không phù hợp.

### 3.2. Bit setgid: chuyển effective GID khi `execve`

Bit setgid trên **executable** có thể chuyển **effective GID** sang GID chủ sở hữu file. Việc này hữu ích trong một số workflow cần quyền theo nhóm nhưng cũng có thể mở quyền đọc/ghi dữ liệu thuộc group nhạy cảm nếu chương trình có lỗi.

~~~text
Executable:
  /usr/local/bin/group-helper
  Owner: UID=0, GID=20001
  Mode: 2755   (-rwxr-sr-x)

Tiến trình khởi chạy:
  RUID=10001, RGID=10001

Trong helper (khi setgid có hiệu lực):
  RUID=10001, EUID=10001
  RGID=10001, EGID=20001
~~~

Một file có thể mang cả setuid và setgid. Khi ấy cả EUID và EGID có thể thay đổi trong cùng một lần `execve`, tùy các điều kiện áp dụng.

### 3.3. Bảng phân biệt mode

| Mode bát phân | Hiển thị thường gặp | Ý nghĩa |
|---|---|---|
| `0755` | `-rwxr-xr-x` | Executable bình thường, không có setuid/setgid |
| `4755` | `-rwsr-xr-x` | Setuid + owner có execute |
| `2755` | `-rwxr-sr-x` | Setgid + group có execute |
| `6755` | `-rwsr-sr-x` | Cả setuid và setgid |
| `4754` | `-rwsr-xr--` | Setuid; others không có execute, chỉ các danh tính đủ quyền mới chạy được |
| `4644` | `-rwSr--r--` | Setuid nhưng **owner không có execute**; chữ `S` hoa biểu thị thiếu bit execute tương ứng |

Ký tự `s` thường thay vị trí `x` trong bộ ba **owner** (setuid) hoặc **group** (setgid). Chữ `S` viết hoa có nghĩa bit đặc biệt được đặt nhưng **execute trong bộ ba đó không bật**; từ hình thức này không thể suy ra rằng mọi người dùng đều thực thi được file.

**Không suy từ mode rằng quyền luôn được nâng:** `4755` là **đặc tính của file**. Hiệu lực tại runtime còn phụ thuộc `no_new_privs`, `nosuid`, tracing, user namespace, filesystem và các cơ chế bảo vệ khác.

### 3.4. Script có setuid khác executable nhị phân

Trên Linux, các bit setuid/setgid trên **interpreter scripts** (ví dụ script bắt đầu bằng `#!`) nhìn chung **không được kernel áp dụng trực tiếp như với executable nhị phân**. Đừng dựa vào `chmod u+s script.sh` để xây cơ chế cấp quyền. Một wrapper nhị phân đặc quyền dùng để chạy script lại có mô hình rủi ro khác, thường đòi hỏi kiểm soát mạnh với script, interpreter, tham số và môi trường.

## 4. Setgid directory: cơ chế khác setgid executable

Bit setgid trên **thư mục** không làm tiến trình đi vào thư mục trở thành một GID mới. Thay vào đó, nó chủ yếu điều khiển **nhóm sở hữu của file/thư mục con mới được tạo** theo cơ chế filesystem hỗ trợ.

Ví dụ:

~~~text
drwxrws--- 2 app shared ... /var/lib/team-data
            ^^^
Owner UID 10001; group GID 20001; mode 2770
~~~

Nếu tiến trình thuộc nhóm 20001 tạo file trong thư mục này, file mới thường thừa hưởng group `20001` thay vì primary GID riêng của tiến trình. Tuy nhiên, bit setgid **không tự cấp quyền ghi** vào file mới: quyền còn phụ thuộc mode mà ứng dụng yêu cầu, `umask` và default ACL.

### Một ví dụ làm rõ

Giả sử thư mục `/shared` có mode `2770`, group 20001; tiến trình P1/P2 đều thuộc nhóm 20001:

| Umask khi P1 tạo file bình thường | Mode file thường thấy | P2 ghi được không? |
|---|---|---|
| `0002` | `0664` | Có, nếu file group 20001 và các kiểm soát khác cho phép |
| `0022` | `0644` | Không, group chỉ có quyền đọc |
| `0077` | `0600` | Không, group không có quyền |

**Tách biệt:** Setgid executable thay **effective GID khi thực thi**; setgid directory ảnh hưởng **group owner của entry mới**. Đánh đồng hai loại dẫn đến cấu hình không đúng và đánh giá sai rủi ro.

### Sticky bit không phải setgid

Thư mục `/tmp` thường có mode `1777`, ký tự `t` ở vị trí execute của others. Sticky bit giới hạn người có thể xóa hoặc đổi tên entry trong một thư mục chia sẻ theo các điều kiện về ownership và quyền đặc biệt. Nó **không** biến UID/GID của tiến trình, không bảo đảm dữ liệu riêng tư và không thay thế việc cô lập dữ liệu giữa workload.

## 5. Khi nào setuid/setgid không nâng quyền?

Linux có các cơ chế khiến setuid/setgid hoặc file capabilities không hoạt động như dự kiến. Việc hiểu các điều kiện này đặc biệt quan trọng khi hardening container.

### 5.1. `no_new_privs` — chặn nhận thêm đặc quyền qua `execve`

`no_new_privs` là thuộc tính tiến trình. Khi được đặt, lời gọi `execve` không được cấp **đặc quyền mới** cho tiến trình nhờ setuid, setgid hoặc file capabilities. Thuộc tính này được kế thừa qua fork/exec và không thể được tiến trình tự xóa sau khi đã bật.

Ví dụ khái niệm:

~~~text
Trước exec:
  RUID/EUID = 10001/10001
  NoNewPrivs = 1

Executable:
  owner UID 0; mode 4755

Sau exec:
  Không thể lấy EUID 0 chỉ nhờ bit setuid ở file này.
~~~

Một lưu ý: `no_new_privs` **không hạ bỏ những quyền mà tiến trình đã có**. Nếu workload đã có capability mạnh hoặc quyền truy cập secret/network nhạy cảm, chỉ bật `no_new_privs` không xóa những quyền ấy.

Trong Docker, cơ chế tương ứng là `--security-opt no-new-privileges`; trong Kubernetes, `allowPrivilegeEscalation: false` là cách đặt yêu cầu không cho tăng đặc quyền cho container Linux thông thường thông qua `no_new_privs`. Các cấu hình có `privileged: true` hoặc `CAP_SYS_ADMIN` có ngoại lệ về giá trị hiệu lực của `allowPrivilegeEscalation`; không nên giả định chỉ khai báo `false` là đủ khi đồng thời yêu cầu quyền đặc biệt khác.

### 5.2. Mount `nosuid`

Một filesystem được mount với cờ `nosuid` thường không cho executable trên mount đó sử dụng setuid/setgid và file capabilities để tạo đặc quyền theo cách thông thường. Trong môi trường container, nên cân nhắc `nosuid` cho các mount chứa dữ liệu **không cần executable đặc quyền**, chẳng hạn volume chia sẻ nội dung do ứng dụng ghi.

Không nên coi `nosuid` là ranh giới an ninh duy nhất. Nó **không vô hiệu hóa** những quyền đã được cấp trực tiếp cho tiến trình, cũng không khắc phục mọi sai cấu hình hostPath, Docker socket hay service account.

### 5.3. Tracing và các điều kiện kernel khác

Tài liệu `execve(2)` mô tả một số điều kiện khiến kernel không tôn trọng chuyển đổi setuid/setgid, ví dụ tiến trình bị ptrace trong các điều kiện liên quan, `no_new_privs` hoặc mount `nosuid`. Hành vi chi tiết phụ thuộc kernel, filesystem và security module. Không dùng kết quả của một máy Linux làm giả định tuyệt đối cho mọi container runtime.

### 5.4. User namespace và rootless runtime

Với user namespace, UID 0 bên trong container có thể ánh xạ thành UID **không đặc quyền trên host**. Khi một executable setuid đưa EUID tới 0 **trong namespace đó**, điều này không tự biến tiến trình thành root của host.

Tuy vậy, tác động vẫn đáng kể: tiến trình có thể nhận quyền mạnh hơn **trong phạm vi container**, đọc những file chỉ root-container được phép đọc hoặc tương tác với các mount/dịch vụ mà namespace cho phép. Nếu container được cấp mount nhạy cảm hoặc đặc quyền rộng, nguy cơ lan sang host có thể thay đổi. Vì vậy phải kiểm tra `uid_map`/`gid_map`, runtime mode, mount và capabilities hiệu lực.

## 6. Linux capabilities: các đường tăng quyền không phụ thuộc setuid

### 6.1. Tại sao Linux có capabilities?

Mô hình root truyền thống tập trung nhiều đặc quyền vào UID 0. Linux capabilities phân tách một số quyền thành các phần nhỏ, chẳng hạn `CAP_NET_BIND_SERVICE` để bind cổng đặc quyền hay `CAP_DAC_OVERRIDE` để vượt qua một số kiểm tra quyền truy cập file.

Một chương trình non-root vẫn có thể thực hiện thao tác nhạy cảm nếu **capability thích hợp** nằm trong bộ quyền hiệu lực. Vì vậy **“UID khác 0” không đồng nghĩa “không có đặc quyền”**.

Các bộ capability thường được quan sát gồm:

| Bộ | Tên thường gặp | Ý nghĩa thực hành |
|---|---|---|
| Permitted | `CapPrm` | Capability tiến trình được phép kích hoạt theo quy tắc kernel |
| Effective | `CapEff` | Capability đang có hiệu lực để dùng trong kiểm tra quyền |
| Inheritable | `CapInh` | Tham gia một số phép tính kế thừa qua exec |
| Bounding | `CapBnd` | Giới hạn các capability có thể được nhận qua exec trong các điều kiện thông thường |
| Ambient | `CapAmb` | Cho phép một số capability đi qua exec của executable không đặc quyền theo quy tắc kernel |

`no_new_privs`, file capabilities, setuid/setgid, user namespace và các bộ capability tương tác với nhau. Mọi phân tích chính xác phải dựa vào **credential thực tế của tiến trình** và kernel/runtimes đang dùng.

### 6.2. Các capability đáng lưu ý trong threat model

| Capability | Khả năng liên quan | Rủi ro minh họa |
|---|---|---|
| `CAP_DAC_OVERRIDE` | Vượt qua các phép kiểm tra quyền DAC nhất định | Đọc/ghi file mà mode thông thường không cho phép |
| `CAP_DAC_READ_SEARCH` | Vượt qua các kiểm tra đọc/tra cứu filesystem nhất định | Tiếp cận dữ liệu theo đường dẫn vốn bị chặn |
| `CAP_SETUID` / `CAP_SETGID` | Thực hiện thay đổi UID/GID theo quy tắc kernel | Chuyển danh tính để truy cập tài nguyên khác |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị kernel/namespace/mount | Phạm vi rất rộng, thường không phù hợp với workload ứng dụng |
| `CAP_SYS_PTRACE` | Một số thao tác theo dõi/kiểm soát tiến trình | Đọc dữ liệu tiến trình, can thiệp workload khi điều kiện cho phép |
| `CAP_NET_ADMIN` | Cấu hình một số thuộc tính mạng trong namespace | Thay đổi quy tắc mạng và hành vi truyền thông |
| `CAP_NET_BIND_SERVICE` | Bind cổng đặc quyền trong trường hợp cần | Nhỏ hơn các capability quản trị, nhưng vẫn cần lý do cấp quyền |

Đây là **ví dụ năng lực**, không phải bản mô tả toàn bộ điều kiện và phạm vi của từng capability. Danh sách và hành vi chi tiết cần đối chiếu `capabilities(7)`, kernel và các namespace liên quan.

### 6.3. File capabilities

Thay vì đặt bit setuid-root cho một executable, có hệ thống gắn một tập capability giới hạn với file bằng extended attribute `security.capability`. Cách này có thể giảm phạm vi quyền **nếu capability được chọn thực sự tối thiểu**, nhưng file capabilities vẫn là điểm cần kiểm kê và có thể trở thành đường nâng quyền nếu cấp quá rộng.

Kiểm tra read-only trên môi trường có công cụ:

~~~bash
getcap -r /usr /opt 2>/dev/null
~~~

Lệnh trên chỉ kiểm tra các cây thư mục được chỉ định. `getcap` có thể chưa được cài trong image và một số filesystem không hỗ trợ hoặc không hiển thị xattr mong đợi. Redirection `2>/dev/null` khiến lỗi truy cập bị ẩn; khi lập báo cáo kiểm toán thật phải **ghi nhận và xử lý các lỗi quét**, không coi đầu ra trống là bằng chứng chắc chắn không có file capabilities.

**Chọn phương án tốt nhất:** Nếu ứng dụng có thể lắng nghe cổng 8080 và được expose qua Service/ingress, thường không cần cấp `CAP_NET_BIND_SERVICE` chỉ để bind cổng 80. Nếu vẫn cần capability cụ thể, phải giới hạn ở đúng tiến trình và đánh giá rủi ro, không cấp cả `CAP_SYS_ADMIN` hoặc `privileged`.

## 7. Các đường nâng quyền trong container: phân loại theo điểm xuất phát

Đường nâng quyền là chuỗi hành động khiến một chủ thể nhận khả năng truy cập/vận hành **rộng hơn quyền đã được dự kiến cấp**. Không phải mọi đường nâng quyền đều dựa vào một lỗ hổng kernel; nhiều trường hợp là hệ quả của cấu hình cho phép quá mức.

~~~mermaid
flowchart TD
    A["Tiến trình ứng dụng bị kiểm soát / input độc hại"] --> B{"Điểm mở rộng quyền nào tồn tại?"}
    B --> C["Setuid / setgid helper có lỗi"]
    B --> D["File capability hoặc capability runtime quá rộng"]
    B --> E["Mount/volume/host socket nhạy cảm"]
    B --> F["Credential/ServiceAccount có quyền rộng"]
    B --> G["Lỗi kernel/runtime/namespace"]
    C --> H["Quyền Linux cao hơn trong phạm vi cho phép"]
    D --> H
    E --> I["Ảnh hưởng tài nguyên khác / có thể tới host"]
    F --> J["Quyền API hoặc cloud vượt phạm vi ứng dụng"]
    G --> I
    H --> K["Tăng blast radius: file, secret, process, network"]
    I --> K
    J --> K
~~~

### 7.1. Helper setuid/setgid có lỗi

Ví dụ hợp pháp: một helper chỉ được phép sửa một tệp cấu hình cụ thể thay mặt người dùng. Nếu helper không kiểm soát đầu vào, đường dẫn, quyền hoặc môi trường, nó có thể thực hiện thao tác **ngoài phạm vi đã định** bằng EUID/EGID mạnh hơn người gọi.

Những lỗi thiết kế cần review:

- Thực hiện thao tác file theo đường dẫn do người dùng kiểm soát, không phòng ngừa symlink/race condition.
- Gọi lệnh bên ngoài hoặc thư viện mà không cố định nguồn/tham số hoặc không ràng buộc môi trường.
- Tạo file tạm trong thư mục chia sẻ với quyền rộng hoặc không kiểm tra ownership.
- Phân tích input không an toàn, thực thi mã/dữ liệu dưới danh tính đặc quyền.
- Không hạ quyền khi xử lý phần công việc không cần đặc quyền, hoặc giữ descriptor mở tới tài nguyên nhạy cảm.
- Đưa khả năng sửa file cấu hình, plugin hoặc binary đặc quyền cho một UID/GID không tin cậy.

**Bài học phòng vệ:** Chương trình đặc quyền phải nhỏ, có API rõ ràng, chỉ thực hiện thao tác tối thiểu và kiểm soát dữ liệu không tin cậy. Việc tồn tại helper có quyền đặc biệt là một **điểm cần đánh giá**, không đủ để kết luận exploit chắc chắn xảy ra.

### 7.2. Writable executable và writable configuration

Nếu một executable có setuid/setgid hoặc file capability nằm trong vị trí mà người dùng không tin cậy có thể thay đổi, tính toàn vẹn chương trình đã không còn được bảo vệ. Tương tự, cấu hình hoặc script mà helper đặc quyền đọc có thể trở thành đầu vào nguy hiểm nếu không kiểm soát quyền ghi.

Khi audit, phải kiểm tra **toàn bộ đường dẫn**, cả executable, symlink, các thư mục cha, file cấu hình và các dependency được nạp. File mode `4755` thuộc root là điều kiện cần xem xét; nếu tệp do attacker chỉnh sửa hoặc đường dẫn có thành phần thư mục ghi rộng, rủi ro tăng đáng kể.

### 7.3. Môi trường chạy và phụ thuộc ngoài ý muốn

Các biến môi trường, `PATH`, đường dẫn tìm plugin, cơ chế nạp thư viện và file cấu hình có thể ảnh hưởng đến cách chương trình tìm và thực thi thành phần phụ. Với chương trình setuid/setgid, runtime và dynamic linker có một số hành vi **secure-execution** nhằm hạn chế biến môi trường nguy hiểm, nhưng **không phải mọi vấn đề về đường dẫn, config và logic helper đều được tự động ngăn**.

Trong code review, ưu tiên:

1. Tránh gọi shell từ chương trình đặc quyền khi không cần.
2. Cố định executable và file cấu hình ở đường dẫn tin cậy, kiểm soát owner và quyền ghi.
3. Không tin tưởng path, tên file hoặc dữ liệu do user kiểm soát; thiết kế thao tác file an toàn trước symlink và race condition.
4. Hạ privilege trước khi xử lý dữ liệu không đáng tin hoặc thực hiện chức năng không cần đặc quyền.

### 7.4. Mount host và container runtime socket

Một container có thể bị cấu hình mount **Docker/containerd socket**, `hostPath` nhạy cảm hoặc có quyền thay đổi tài nguyên host qua API quản trị. Trong những trường hợp ấy, quá trình bị chiếm có thể gây tác động vượt ra ngoài filesystem image **mà không cần setuid**.

Đặc biệt, quyền truy cập không hạn chế vào Docker daemon socket thường tương đương khả năng điều khiển daemon, và trên host dùng daemon với quyền cao có thể dẫn đến tác động rất mạnh lên host. Hãy xem socket và API quản trị hạ tầng là **credential/quyền đặc biệt**, tránh đưa vào workload ứng dụng thông thường.

### 7.5. Kernel/runtime escape

Trong một số điều kiện, lỗ hổng kernel, runtime, hệ thống file hoặc cơ chế namespace có thể làm ranh giới cách ly container bị vượt qua. Đây là **họ rủi ro khác** với việc dùng setuid đúng theo thiết kế. Không thể khẳng định kernel/runtime hoàn toàn an toàn chỉ vì container chạy non-root hoặc drop capabilities; cần cập nhật phần mềm, hạn chế bề mặt kernel, seccomp/LSM, quản lý node và giám sát theo ngữ cảnh.

### 7.6. RBAC, secret và cloud identity

Tiến trình trong Pod có thể đọc service account token, secret được mount hoặc credential cloud workload đã được cấp. Nếu token có quyền quản trị rộng, mã độc chạy dưới UID không đặc quyền vẫn có thể gọi API để ảnh hưởng đến nhiều tài nguyên.

| Nguồn quyền | Điểm cần kiểm tra | Hạn chế tác động |
|---|---|---|
| Service account Kubernetes | `automountServiceAccountToken`, RBAC `Role/ClusterRoleBinding`, audience/expiry của token | Không mount token khi không cần; cấp quyền tối thiểu |
| Secret trong container | Ai có quyền đọc file/env, lifecycle và log | Chỉ cấp secret cần thiết, tách identity, rotation |
| Cloud workload identity | Quyền role, phạm vi API, điều kiện assume role | Gắn workload đúng role, giới hạn resource/action |
| Runtime socket/hostPath | Có mount không, quyền filesystem/socket, tính toàn vẹn host | Loại bỏ mount hoặc cô lập runner đặc biệt |

**Điểm phân biệt:** Đây là **leo thang phạm vi truy cập ở cấp ứng dụng/hạ tầng**, không nhất thiết thay EUID/GID của tiến trình.

## 8. Nhận diện các đặc quyền có sẵn trong một image

Việc quét CVE và sinh SBOM giúp nhận diện thành phần dễ tổn thương, nhưng **không tự bảo đảm đã kiểm kê đúng mọi executable setuid/setgid hoặc file capability**. Có thể dùng kết hợp kiểm tra image filesystem, artifact provenance và policy runtime.

### 8.1. Quan sát file có setuid/setgid (chỉ đọc)

Trên một hệ Linux có GNU `find`, trong môi trường kiểm toán bạn được phép:

~~~bash
# Liệt kê executable file có setuid (bit 04000), không vượt filesystem hiện tại
find /usr /bin /sbin /opt -xdev -type f -perm /4000 -print

# Liệt kê executable file có setgid (bit 02000)
find /usr /bin /sbin /opt -xdev -type f -perm /2000 -print

# Xem owner, group, mode dạng số và dạng ký hiệu
stat -c '%A %a %u:%g %n' /usr/bin/passwd
~~~

**Diễn giải:** `find -perm /4000` kiểm tra xem bit setuid **có được đặt hay không**; đường dẫn `/usr/bin/passwd` chỉ là một ví dụ trên một số bản phân phối, không bảo đảm tồn tại trong mọi image. `-xdev` có giới hạn phạm vi filesystem; có thể bỏ sót những mount khác. Các đường dẫn `/bin` hoặc `/sbin` có thể là symlink hoặc không tồn tại. Các lệnh này chỉ có giá trị khi **phạm vi và lỗi đọc được ghi nhận đầy đủ**.

Trên image không có shell hoặc `find` (ví dụ distroless), nên dùng công cụ kiểm kê layer/image hoặc một môi trường phân tích độc lập được tổ chức cho phép. Không đưa thêm shell và tool vào production image chỉ để scan.

### 8.2. Kiểm tra khả năng thực thi, không chỉ nhìn ký tự `s`

Với file được phát hiện, xác minh:

~~~bash
ls -l /path/to/file
stat -c '%a %u:%g %n' /path/to/file
namei -l /path/to/file
~~~

Từ đó xác định:

- File có owner là ai? Người không tin cậy có ghi được file không?
- Có bit execute phù hợp và tiến trình dự kiến có quyền đi qua các thư mục tổ tiên không?
- Có mount `nosuid`, `noexec`, `ro` hoặc namespace mapping ảnh hưởng không?
- Helper có nằm trong đường chạy thực tế và được ứng dụng gọi không?
- Binary có file capabilities hoặc được runtime cấp capabilities khác không?
- Có bằng chứng integrity/provenance khớp bản build được duyệt không?

**Không tự động xóa setuid chỉ vì lệnh `find` thấy một file.** Một số chương trình hệ thống thực sự cần cơ chế đặc quyền để hoàn thành nhiệm vụ. Cần xác định chức năng hợp lệ, thử nghiệm ứng dụng, rồi thu hẹp/remove khi có phương án thay thế.

### 8.3. Kiểm tra credential và capability của tiến trình

Trong container lab có công cụ phù hợp:

~~~bash
id
grep -E '^(Uid|Gid|Groups|NoNewPrivs|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Những giá trị `Cap*` được hiển thị dưới dạng bitmask hex; cần ánh xạ với bảng capability của kernel/phần mềm tương ứng để diễn giải. Các công cụ như `capsh --print` có thể tiện hơn nếu được cài. Khi chương trình thực thi dưới nhiều worker process, kiểm tra **đúng PID** chịu rủi ro.

## 9. Thiết kế image và runtime giảm đường nâng quyền

### 9.1. Nguyên tắc trong Dockerfile

Một Dockerfile giảm quyền cho ứng dụng HTTP giả định:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /opt/orders
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=0:0 app.py ./
RUN chmod 0644 /opt/orders/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "/opt/orders/app.py"]
~~~

Thiết kế trên nhằm giữ code **đọc được nhưng không ghi được bằng UID ứng dụng**, đồng thời chạy process non-root. Nó chưa phải bản production hoàn chỉnh: cần pin base image bằng digest đã xác minh, lock dependency, scan SBOM/CVE, bảo vệ registry và quản lý đường dẫn cần ghi. Một số base image hoặc dependency có sẵn helper setuid; `USER 10001` **không xóa** các file đặc biệt ấy khỏi image.

### 9.2. Runtime Docker giới hạn khả năng tăng quyền

Ví dụ chạy trong **lab** sau khi đã build `orders:lab` từ ứng dụng có thể hoạt động với root filesystem chỉ đọc:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,nodev,size=64m \
  -p 8080:8080 \
  orders:lab
~~~

Ý nghĩa:

- `--user` đặt UID/GID; không tự đổi owner file/volume.
- `--cap-drop=ALL` bỏ các capability được container runtime cấp trong bộ quyền bị điều khiển; không tương đương mọi sandbox restriction.
- `--security-opt=no-new-privileges` yêu cầu kernel không cấp đặc quyền mới qua exec theo cơ chế đó.
- `--read-only` làm root filesystem của container chỉ đọc; nếu ứng dụng cần ghi, chỉ cấp mount ghi riêng tại đúng path.
- `--tmpfs /tmp:...nosuid,noexec,nodev` minh họa giảm nguy cơ trên dữ liệu tạm; một số ứng dụng cần execute file trong `/tmp` và phải được kiểm thử để tránh lỗi chức năng.

Không dùng `--privileged` như biện pháp chữa lỗi “Permission denied”; tùy runtime nó có thể cấp quyền và device access rộng, làm suy yếu nhiều lớp cô lập.

### 9.3. Đừng giả định một tham số là đủ

Ngay cả khi container drop hết capabilities và bật no-new-privileges, nó vẫn có thể:

- Đọc secret mà UID/GID của nó được phép đọc.
- Ghi vào volume có quyền được cấp.
- Kết nối Internet nếu network policy cho phép.
- Gọi Kubernetes/cloud API với credential có quyền rộng.
- Chạy mã độc trong phạm vi quyền hiện có và gây ảnh hưởng nghiệp vụ.

Giảm rủi ro **cần nhiều lớp**, không chỉ cấu hình UID.

## 10. Kubernetes: securityContext, admission và Pod Security Standards

### 10.1. Pod mẫu

Ví dụ cấu hình Pod Linux giả định đã chọn image theo digest được phê duyệt:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: lab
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
      image: registry.example.org/team/orders-api@sha256:<digest-duoc-duyet>
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: scratch
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

Đây là mẫu diễn giải **security context**, không phải tuyên bố một policy duy nhất bảo vệ mọi workload. Cần thay digest placeholder, bảo đảm image chạy được với UID/GID 10001 và filesystem chỉ đọc; nếu app có nhu cầu ghi thêm, phải cấp volume phù hợp. `emptyDir` có thể ghi và **không tự có các mount flags `nosuid`/`noexec` chỉ vì manifest dùng securityContext như trên**; phải kiểm tra cơ chế mount nếu cần giới hạn thêm.

| Trường | Vai trò đối với đường nâng quyền |
|---|---|
| `runAsNonRoot: true` | Yêu cầu process không chạy với UID 0; không tự thay owner file |
| `runAsUser/runAsGroup` | Chỉ định UID/GID tiến trình; không tự thu hồi RBAC, secret hoặc capability |
| `allowPrivilegeEscalation: false` | Trên Linux thông thường yêu cầu `no_new_privs` để chặn nhận thêm privilege qua exec; có ngoại lệ đặc quyền |
| `privileged: false` | Tránh chế độ đặc quyền rộng; vẫn phải kiểm soát capabilities và mounts |
| `capabilities.drop: ["ALL"]` | Giảm bộ Linux capabilities được cấp mặc định; chỉ add capability có lý do |
| `seccompProfile: RuntimeDefault` | Áp profile syscall mặc định của runtime hỗ trợ; không phải cơ chế thay thế DAC/RBAC |
| `readOnlyRootFilesystem: true` | Hạn chế sửa filesystem image; không biến các volume mount được ghi thành read-only |
| `automountServiceAccountToken: false` | Tránh tự đưa token API vào Pod không cần gọi Kubernetes API |

### 10.2. `allowPrivilegeEscalation` và trường hợp ngoại lệ

Kubernetes mô tả `allowPrivilegeEscalation` tương ứng với bit `no_new_privs` trong Linux. Theo mô hình Linux hiện hành, giá trị này **luôn là true** khi container chạy privileged hoặc có `CAP_SYS_ADMIN`. Vì vậy một manifest vừa yêu cầu `allowPrivilegeEscalation: false` vừa cấp những quyền đặc biệt này không đạt kỳ vọng phòng thủ thông thường; cần loại bỏ nhu cầu đặc quyền hoặc thiết kế workload riêng có ranh giới rõ.

Trường này áp dụng cho container Linux; với Windows container, semantics và chính sách khác. Phải chọn rule phù hợp hệ điều hành.

### 10.3. Pod Security Standards và admission

Mức **Restricted** của Kubernetes Pod Security Standards yêu cầu một tập kiểm soát nhằm giảm đặc quyền, bao gồm các điều kiện liên quan đến `allowPrivilegeEscalation`, seccomp, Linux capabilities và đặc quyền container (theo hệ điều hành/phiên bản áp dụng). Tuy nhiên:

- Gắn nhãn namespace `pod-security.kubernetes.io/enforce: restricted` chỉ có tác dụng khi Pod Security Admission hoạt động và policy/version đã được cấu hình đúng.
- Policy này **không quét toàn bộ logic của executable setuid** bên trong image và không thay thế image provenance.
- Admission có thể kết hợp rule về registry/digest/chữ ký, hostPath, service account và các tiêu chí khác tùy hệ thống.
- Phải kiểm chứng trên **Pod được admit và thực sự chạy**, không chỉ YAML trước Helm/Kustomize hoặc automation mutation.

### 10.4. Mẫu kiểm tra chỉ đọc

Trong cluster lab mà bạn được phép truy cập:

~~~bash
kubectl get pod orders-api -n lab -o yaml
kubectl describe pod orders-api -n lab
kubectl get namespace lab -o yaml
~~~

Đọc security context, admission events, namespace labels, image digest và volume mounts. Muốn biết `NoNewPrivs` và capability hiệu lực của **tiến trình**, cần telemetry/proc status phù hợp; Pod spec không phải bằng chứng đầy đủ về quyền thực thi ở kernel.

## 11. Tình huống mô hình đe dọa: non-root nhưng vẫn có đường nâng quyền

Giả sử ứng dụng xử lý ảnh chạy UID 10001. Image có một helper root-owned với mode `4755`. Ứng dụng tiếp nhận file từ người dùng không tin cậy và có nhu cầu dùng helper để thực hiện một thao tác giới hạn.

### 11.1. Đặt các câu hỏi trước khi kết luận

1. **Tài sản:** Helper có thể đọc/ghi những tài nguyên nào? Dữ liệu/secret nhạy cảm nào có cùng filesystem hoặc volume?
2. **Entry point:** Người dùng điều khiển input nào chuyển tới helper? Có file path, config, file tạm hoặc external command không?
3. **Quyền được nâng:** Helper nhận EUID/GID nào? Có `NoNewPrivs: 1`, mount `nosuid`, capabilities và user namespace mapping không?
4. **Khả năng bị lạm dụng:** Có code review/audit của helper, kiểm tra tính toàn vẹn, kiểm thử xử lý input và confinement không?
5. **Blast radius:** Nếu helper thực hiện thao tác không được duyệt, quyền nào còn mở ra: file, volume, secret, network, cloud/Kubernetes API?
6. **Phát hiện:** Có log và giám sát nào chỉ ra helper được gọi bất thường, file nhạy cảm bị truy cập hoặc process tree đổi khác?

### 11.2. Bảng threat statement

| Threat ID | Tiền điều kiện | Kịch bản khái niệm | Điểm chặn | Dấu hiệu cần thu |
|---|---|---|---|---|
| LP-01 | Helper setuid có thể thực thi từ ứng dụng | Input không tin cậy làm helper truy cập ngoài chức năng hợp lệ | Loại bỏ helper nếu không cần, review/input validation, `no_new_privs` | Tần suất gọi helper, syscall/file access bất thường |
| LP-02 | Binary/helper nằm trong path có thể ghi | Đối tượng không tin cậy thay nội dung/helper được chạy với quyền mạnh | Immutable image, root-owned path chỉ đọc, integrity scanning | Image diff, hash/provenance, thay đổi inode |
| LP-03 | Container được thêm `CAP_SYS_ADMIN` hoặc privileged | Quyền Linux vượt nhu cầu ứng dụng | Policy admission, drop capabilities, isolate workload đặc biệt | Pod spec, audit thay policy, CapEff |
| LP-04 | Host socket/hostPath nhạy cảm được mount | Ứng dụng bị chiếm dùng quyền hạ tầng qua mount/API | Không mount vào app thường, phân tách runner | Host audit, socket access, deployment diff |
| LP-05 | Service account có quyền cao và token hiện diện | Mã trong Pod gọi API ngoài nhu cầu nghiệp vụ | RBAC tối thiểu, token audience/expiry, không tự mount | Kubernetes audit, token access, RBAC inventory |

**Diễn giải:** Có sự hiện diện của setuid helper chưa đủ để chứng minh đã có khai thác. Threat model phải tách **điều kiện**, **khả năng thực hiện**, **bằng chứng** và **hậu quả**. Mức độ ưu tiên có thể tăng nếu helper nhận input từ Internet, có đường ghi tới tài nguyên nhạy cảm hoặc được chạy trong Pod có đặc quyền rộng.

## 12. Thực hành an toàn: kiểm toán và kiểm thử cấu hình

Các lab dưới đây ưu tiên **đọc, so sánh và dự đoán hành vi**, sử dụng image hoặc cluster thực hành mà bạn được quyền quản lý. Không sửa setuid của executable hệ thống, không cấp setuid-root cho chương trình tự viết trên máy dùng chung, không thử leo quyền vào host/cluster thật.

### Lab A — Phân biệt setuid, setgid, setgid directory

Cho dữ liệu giả lập:

~~~text
-rwsr-xr-x 1 root  root    ... /usr/local/bin/helper-a
-rwxr-sr-x 1 root  shared  ... /usr/local/bin/helper-b
drwxrws--- 2 app   shared  ... /var/lib/team
drwxrwxrwt 6 root  root    ... /tmp
-rwSr--r-- 1 root  root    ... /var/lib/config/flagged-file
~~~

Hãy trả lời:

1. Mục nào có bit setuid? Mục nào có setgid? Mục nào có sticky bit?
2. Với UID 10001 chạy `helper-a`, dưới những điều kiện nào EUID có thể thành 0?
3. `helper-b` có thể làm EGID thành nhóm nào? Quyền truy cập file theo group có tự trở nên `rwx` không?
4. Tệp cuối có `S` hoa nói lên điều gì? Có thể suy ra file tự được thực thi hay không?
5. Tại sao `/var/lib/team` có setgid không có nghĩa một tiến trình đi vào thư mục sẽ thay EGID?

**Đáp án gợi ý:** `helper-a` setuid; `helper-b` setgid executable; `/var/lib/team` setgid directory; `/tmp` sticky; tệp `flagged-file` có setuid nhưng owner không có execute. Setuid thực thi có thể thay EUID sang owner khi `execve` tôn trọng bit đó và không bị `no_new_privs`/`nosuid`/các điều kiện khác chặn. Setgid executable thay EGID; quyền cuối cùng vẫn theo filesystem mode/ACL/capability. Setgid directory chủ yếu tác động group owner của entry mới, không thay credential của tiến trình khi chỉ đi vào thư mục.

### Lab B — Inventory chỉ đọc trong image đã được duyệt

Thực hiện trên **image lab có shell và find**, không mount host path nhạy cảm:

~~~bash
docker run --rm --entrypoint sh orders:lab -c \
  'id; grep -E "^(Uid|Gid|NoNewPrivs|CapEff|CapBnd):" /proc/self/status'

docker run --rm --entrypoint sh orders:lab -c \
  'find /usr /bin /sbin /opt -xdev -type f -perm /6000 -print 2>/dev/null'
~~~

Ý nghĩa `-perm /6000` trong GNU `find`: khớp nếu **có bất kỳ bit nào** trong hai bit setuid (`04000`) hoặc setgid (`02000`) được đặt. Đây là **khác** với `-perm -6000` yêu cầu **đồng thời cả hai** bit. Lưu ý lệnh bỏ qua stderr để ví dụ gọn; khi audit thật cần thu lại lỗi để nhận biết phần chưa quét được. Nếu image thiếu `find` hoặc đường dẫn, dùng phương pháp quét image độc lập và ghi rõ coverage.

Tạo bảng kết quả gồm: đường dẫn, owner UID/GID, mode, có execute hay không, mục đích hợp lệ của binary, có thực sự được ứng dụng dùng, và đề xuất giảm quyền. Không kết luận vulnerability chỉ vì `find` có output.

### Lab C — Dự đoán hiệu lực của no-new-privileges

Cho ba tình huống giả định, không cần tạo executable setuid:

| Tình huống | File helper | Trạng thái khi exec | Kết luận mong đợi |
|---|---|---|---|
| A | Owner 0, mode `4755` | `NoNewPrivs=0`; không có yếu tố chặn khác | EUID **có thể** chuyển sang 0 |
| B | Owner 0, mode `4755` | `NoNewPrivs=1` | Không nhận EUID 0 **nhờ setuid** |
| C | Owner 0, mode `4755` | Executable nằm trên mount `nosuid` | Không nhận nâng quyền **nhờ bit setuid trên mount đó** |

**Câu hỏi bổ sung:** Nếu process đã có `CAP_DAC_OVERRIDE` từ trước khi exec, `NoNewPrivs=1` có tự xóa capability ấy không? **Đáp án:** Không; no-new-privileges ngăn nhận thêm đặc quyền qua exec, không phải thao tác drop mọi capability đang có.

### Lab D — Review Pod policy theo lớp

Giả sử bản Deployment có:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: true
  capabilities:
    add:
      - SYS_ADMIN
~~~

Đoạn trên là **dữ liệu để review**, không áp dụng vào cluster. Hãy nhận diện:

1. Vì sao `runAsNonRoot` chưa đủ để bảo đảm least privilege?
2. Cần bỏ/thay những trường nào để đạt mục tiêu không nâng quyền trong workload bình thường?
3. Nếu ứng dụng nói “cần `SYS_ADMIN` để mount volume”, nên kiểm tra lại thiết kế nào tại tầng storage/orchestration?
4. Những policy admission và tín hiệu runtime nào dùng để kiểm chứng thay đổi?

**Gợi ý:** Bỏ nhu cầu `CAP_SYS_ADMIN` nếu không chứng minh được; đặt `allowPrivilegeEscalation: false`, drop ALL capabilities và chỉ cấp lại capability tối thiểu đã được thẩm định. Việc mount/provision volume nên do Kubernetes/runtime/storage thực hiện theo cơ chế được hỗ trợ; ứng dụng thường không cần trực tiếp sở hữu quyền quản trị mount. Kiểm tra Pod Security Standards, triển khai thử và quan sát chức năng.

## 13. Điều tra và ứng phó khi phát hiện dấu hiệu nâng quyền

Nếu telemetry ghi nhận một executable setuid lạ được chạy, hoặc process có EUID/capability khác dự kiến:

1. **Xác minh đúng dấu hiệu:** Lưu timestamp, image digest, container ID, PID/process tree, UID/GID, capability, command/path, owner/mode file, mount flags và policy đang áp dụng. Một số thay đổi quyền là hoạt động hệ thống hợp lệ; cần đối chiếu baseline.
2. **Khoanh vùng:** Xác định Pod/namespace/node khác có cùng image digest hoặc binary, các process đã và đang chạy, secret/volume/host socket trong phạm vi ảnh hưởng.
3. **Bảo toàn chứng cứ:** Lưu log, audit, bản manifest thực, SBOM/image provenance và bằng chứng filesystem theo playbook. Tránh thay đổi hàng loạt file mode trước khi đã thu thập thông tin cần thiết.
4. **Cô lập tác động đang diễn ra:** Tùy mức nguy cơ và chính sách vận hành, hạn chế egress, scale down hoặc cô lập Pod, thu hồi credential bị nghi và dừng rollout của image liên quan.
5. **Khắc phục gốc:** Nếu helper không cần thiết, loại khỏi image; nếu cần, cập nhật bản vá, sửa logic, quyền file/volume, mount và cấu hình `no_new_privs`/capabilities. Khởi tạo image sạch với digest mới, xác minh trước deploy.
6. **Kiểm chứng sau thay đổi:** Xem lại EUID/GID, `NoNewPrivs`, `CapEff`/`CapBnd`, securityContext, thử nghiệm hành vi nghiệp vụ và thử nghiệm quyền truy cập **bị từ chối như thiết kế**.
7. **Hậu kiểm:** Cập nhật threat model và alert; nếu có nghi vấn đọc secret/API, đánh giá phạm vi lộ lọt và rotation theo bằng chứng.

**Điều không thể kết luận:** “Container đã non-root nên không thể nâng quyền” là sai; “đã phát hiện setuid là đã bị khai thác” cũng sai. Kết luận phải dựa vào các điều kiện runtime, quyền hiệu lực và chuỗi bằng chứng hành vi.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “`chmod u+s` luôn làm bất kỳ file nào chạy như root.” | Chỉ khi file được thực thi trong điều kiện kernel tôn trọng bit setuid; EUID thành **owner UID**, không nhất thiết là 0. |
| “Setgid directory làm người vào thư mục đổi GID.” | Setgid directory ảnh hưởng group owner của entry mới; setgid executable mới là cơ chế thay EGID khi exec. |
| “`S` hoa đồng nghĩa executable có đặc quyền nguy hiểm đang hoạt động.” | Chữ `S` cho biết bit đặc biệt có nhưng thiếu execute tương ứng; cần xét toàn bộ mode và điều kiện exec. |
| “Dùng `USER 10001` nghĩa là không còn chương trình setuid trong image.” | `USER` thay danh tính mặc định, không xóa setuid binary hoặc file capabilities. |
| “`no_new_privs` xóa mọi quyền trước đó.” | Nó ngăn nhận thêm quyền theo cơ chế exec, không tự hạ EUID, capability, RBAC/secret đã có. |
| “Drop ALL capabilities ngăn mọi hành vi độc hại.” | Workload vẫn có thể dùng quyền file, volume, secret, network/API được cấp. |
| “UID 0 trong user namespace luôn là root host.” | UID có thể được ánh xạ sang user không đặc quyền trên host; phải kiểm tra namespace/mount/runtime. |
| “Container root là đủ để thao tác toàn bộ host.” | Còn tùy isolation/capabilities/host mount/runtime; rủi ro tăng mạnh nếu kết hợp quyền/mount nhạy cảm. |
| “Cứ bật privileged để các helper chạy đúng.” | Privileged mở rộng đáng kể phạm vi quyền; cần sửa nhu cầu chức năng và cấp quyền tối thiểu. |
| “SBOM và CVE scan xanh nghĩa là không có đường nâng quyền.” | Phân tích file mode, runtime config, capability và credential là lớp đánh giá khác. |
| “Có `allowPrivilegeEscalation: false` là đã an toàn hoàn toàn.” | Còn image, mount, credentials, RBAC, network và ngoại lệ đặc quyền cần đánh giá. |
| “Không thấy helper setuid nghĩa là không có đường nâng quyền.” | Đường khác có thể qua file capabilities, runtime socket, kernel, RBAC hoặc secret. |

## 15. Checklist hardening và kiểm toán

- [ ] Chạy workload với UID/GID không đặc quyền khi phù hợp, xác nhận danh tính **của tiến trình thực**.
- [ ] Kiểm kê executable setuid/setgid, file capabilities và mục đích hợp lệ; ghi rõ phạm vi/lỗi kiểm kê.
- [ ] Loại hoặc thay thế helper không cần thiết; bảo vệ owner/quyền ghi của helper, config và thư mục cha.
- [ ] Cân nhắc `no_new_privs`/`allowPrivilegeEscalation: false`, kiểm chứng giá trị hiệu lực và các ngoại lệ.
- [ ] Drop capabilities không cần, đặc biệt tránh `CAP_SYS_ADMIN`/`privileged` trong workload thông thường.
- [ ] Xem xét `nosuid`, `noexec`, `nodev` tại các mount phù hợp, kiểm thử chức năng trên runtime/storage thực.
- [ ] Không mount host socket, hostPath hoặc device nhạy cảm vào ứng dụng nếu không có nhu cầu được thẩm định.
- [ ] Xác minh root filesystem chỉ đọc và đường ghi dữ liệu riêng có mode/owner tối thiểu.
- [ ] Không tự mount service account token cho ứng dụng không cần; giới hạn RBAC/cloud identity và secret.
- [ ] Áp admission policy (ví dụ Pod Security Standards Restricted khi phù hợp), kiểm tra manifest đã render và Pod thực chạy.
- [ ] Pin image theo digest, kiểm chứng provenance/chữ ký và quét lại image/base/dependency trong vòng đời phát hành.
- [ ] Theo dõi process execution, credential changes, file access, syscall/mount và network/API bất thường theo phạm vi telemetry.
- [ ] Có playbook cô lập Pod, thu hồi credential và tái phát hành image sạch; lưu chứng cứ trước khi sửa hàng loạt.

## 16. Tổng kết

**Setuid/setgid tạo một kênh chuyển đổi effective UID/GID khi thực thi executable đủ điều kiện.** Setgid trên thư mục lại phục vụ quản lý nhóm sở hữu file mới; cần phân biệt hai cơ chế. Những điều kiện như `no_new_privs` và `nosuid` có thể ngăn quyền tăng qua exec, nhưng không xóa các quyền mà tiến trình đã được cấp từ trước. Đường nâng quyền trong container còn có thể đi qua Linux capabilities, mount/host socket, kernel/runtime và danh tính Kubernetes/cloud.

Đối với mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bài học dẫn đến một nguyên tắc thực hành: **kiểm soát cả danh tính ban đầu, các cơ chế có thể mở rộng quyền và hậu quả khi mã độc đã chạy**. Cần bảo vệ từ build image, quét/SBOM, registry, admission đến runtime; kết hợp non-root, giảm capabilities, `allowPrivilegeEscalation: false`, quyền filesystem tối thiểu, giới hạn secret/RBAC và giám sát để giảm khả năng lẫn tác động của sự cố.

## Tài liệu tham khảo

1. [Linux man-pages — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): chuyển đổi setuid/setgid khi thực thi, các điều kiện không áp dụng và saved IDs.
2. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved UID/GID, FSUID/FSGID và supplementary groups.
3. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): các bit setuid/setgid/sticky và mode của file.
4. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): các capability và bộ quyền khi exec.
5. [Linux man-pages — PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): ngữ nghĩa và tính kế thừa của `no_new_privs`.
6. [Docker Engine — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): `--cap-drop`, `--security-opt` và giới hạn runtime.
7. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `allowPrivilegeEscalation`, capabilities và seccomp.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): kiểm soát privileged và Restricted.
9. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): thực hành phòng vệ container nhiều lớp.

> **Lưu ý môi trường:** Các ví dụ dành cho Linux/container runtime. Hành vi thực tế chịu ảnh hưởng kernel, user namespace, rootless mode, mount, LSM, phiên bản Kubernetes và cấu hình storage. Khi học hoặc kiểm toán, luôn ghi lại môi trường và kiểm tra bằng chứng trước khi kết luận về đặc quyền.
