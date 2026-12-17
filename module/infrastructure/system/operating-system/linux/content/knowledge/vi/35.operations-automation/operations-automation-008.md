# Cấp phát cấu hình ban đầu bằng cloud-init

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt image hệ điều hành, dữ liệu cấp phát và cấu hình bên trong máy Linux.
- Giải thích vì sao SSH đã vào được nhưng quá trình chuẩn bị máy chưa chắc hoàn tất.
- Viết cloud-config để tạo tài khoản, cài gói bằng APT, ghi tệp và thực hiện kiểm tra ban đầu.
- Kiểm chứng một máy Ubuntu mới bằng trạng thái cloud-init, log và kết quả thực tế.
- Thử lại cấu hình trên máy dùng một lần mà không làm chạy lại tác vụ trên máy đang phục vụ người dùng.

Phạm vi thực hành là máy ảo Ubuntu 24.04 LTS do bạn quản lý. Bài không thay cấu hình mạng, không mở dịch vụ ra Internet và không phân vùng đĩa. Các lệnh dưới đây là hướng dẫn thực hành, không phải kết quả đã được chạy sẵn.

## 1. Cloud-init nằm ở đâu trong quy trình cấp phát?

Khi tạo mười máy chủ giống nhau, đăng nhập từng máy để thêm tài khoản, cài tiện ích và chép cấu hình vừa chậm vừa khó kiểm tra. Với cloud-init, bạn cung cấp một bản mô tả cấu hình cùng lúc tạo máy. Máy mới đọc dữ liệu này trong quá trình khởi động và thực hiện các bước chuẩn bị.

Một quy trình nên chia trách nhiệm rõ ràng:

| Thành phần | Trách nhiệm trong mô hình vận hành |
|---|---|
| Image Ubuntu | Hệ điều hành nền và phần mềm có sẵn |
| Công cụ cấp hạ tầng | Tạo VM, cấp CPU/RAM/đĩa, gắn mạng, truyền dữ liệu khởi tạo |
| Cloud-init bên trong VM | Chuẩn bị tài khoản, gói, tệp và các tác vụ bootstrap |
| Công cụ quản lý cấu hình hoặc triển khai | Duy trì thay đổi sau khi máy đã đi vào vận hành |
| Kiểm tra sẵn sàng | Quyết định máy có đáp ứng yêu cầu để nhận việc hay chưa |

**Bootstrap** là giai đoạn đưa một máy mới đến trạng thái tối thiểu có thể quản lý và sử dụng. Không nên dồn toàn bộ vòng đời ứng dụng vào một script khởi tạo dài: khi lỗi xảy ra ở cuối, bạn phải biết phần nào đã thực hiện và phần nào chưa.

Cloud-init cũng không thay cho bước cài Ubuntu từ ISO. Bài sử dụng cloud image đã có hệ điều hành và cloud-init. Tự động hóa trình cài đặt hệ điều hành là một lớp công việc khác.

## 2. Đầu vào: datasource, metadata và user-data

**Datasource** là cơ chế cloud-init dùng để nhận dữ liệu từ môi trường chạy. Dữ liệu có thể đến từ nền tảng đám mây hoặc một nguồn cục bộ phục vụ máy ảo.

Cần phân biệt:

- **Metadata**: thông tin của máy, chẳng hạn định danh instance và hostname.
- **User-data**: nội dung bạn giao cho cloud-init xử lý.
- **Vendor-data**: cấu hình mặc định do bên cung cấp nền tảng đưa vào.
- **Network configuration**: dữ liệu cấu hình mạng theo cơ chế của nền tảng.

User-data có nhiều định dạng. Trong bài này chỉ dùng **cloud-config**, nhận diện bằng dòng đầu `#cloud-config` và phần thân YAML. Tệp YAML hợp lệ chưa chắc đã dùng đúng các khóa cloud-init. [Tài liệu định dạng user-data](https://docs.cloud-init.io/en/latest/explanation/format/index.html), [kiểm tra cloud-config](https://docs.cloud-init.io/en/latest/howto/debug_user_data.html).

### NoCloud và định danh instance

NoCloud thích hợp cho môi trường lab hoặc hạ tầng tự quản lý. Với cách dùng ổ seed, đặt `user-data` và `meta-data` ở thư mục gốc của filesystem mang nhãn `CIDATA`; `network-config` là tệp tùy chọn. Hai tệp bắt buộc phải có, kể cả khi user-data rỗng.

`instance-id` trong metadata nên duy nhất cho mỗi máy mới. Nó không phải tên tệp cấu hình hay mã phiên bản ứng dụng. Giữ nguyên đĩa cũ rồi chỉ sửa seed không bảo đảm các tác vụ theo-instance sẽ chạy lại. [Datasource NoCloud](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html).

Trong ví dụ bên dưới, Multipass lo việc đưa dữ liệu vào VM. Bạn chỉ cần chuẩn bị một tệp user-data, không tự tạo seed ISO hay truy cập metadata endpoint.

## 3. Hiểu thứ tự khởi động trước khi viết lệnh

Cloud-init có năm giai đoạn:

| Giai đoạn | Ý nghĩa khái quát |
|---|---|
| Detect | Nhận diện môi trường và khả năng sử dụng datasource |
| Local | Tìm nguồn dữ liệu phù hợp, chuẩn bị cấu hình mạng ban đầu |
| Network | Xử lý dữ liệu khi mạng cần thiết đã lên |
| Config | Thực hiện nhóm module cấu hình |
| Final | Thực hiện các bước muộn như cài gói và script người dùng |

Truy cập được console hoặc SSH không đồng nghĩa Final đã xong. Không lấy việc đăng nhập thành công làm tín hiệu chuyển máy sang nhận tải. [Các giai đoạn boot](https://docs.cloud-init.io/en/latest/explanation/boot.html).

Một số khóa thường gặp:

| Khóa | Cách dùng |
|---|---|
| `users` | Khai báo tài khoản |
| `packages` | Khai báo gói cần cài |
| `package_update` | Cập nhật danh mục gói |
| `package_upgrade` | Cho phép nâng cấp các gói |
| `write_files` | Ghi tệp với nội dung, chủ sở hữu và quyền |
| `runcmd` | Khai báo lệnh cho lần khởi tạo instance |
| `bootcmd` | Lệnh sớm, mặc định có thể chạy mỗi lần boot |

`runcmd` tạo script ở Config, còn `scripts_user` thực thi nó tại Final. Dùng danh sách đối số để tránh diễn giải shell không cần thiết; chuyển hướng như `>` cần shell hoặc script riêng. `write_files` có thể ghi đè tệp hiện hữu; `defer: true` dùng khi phải chờ tài khoản hoặc gói xuất hiện. Tránh ghi tệp bootstrap vào `/tmp` vì có thể đụng cơ chế dọn tệp lúc boot. [Tham chiếu module](https://docs.cloud-init.io/en/latest/reference/modules.html).

## 4. Một ví dụ xuyên suốt: chuẩn bị máy kiểm tra vận hành

### 4.1. Yêu cầu và điều kiện

Tạo VM tên `linux-bootstrap-01` với các yêu cầu:

1. Ubuntu 24.04 LTS, 2 CPU, 2 GiB RAM và đĩa 8 GiB.
2. Múi giờ UTC.
3. Giữ tài khoản mặc định để Multipass quản lý; thêm tài khoản `auditops` không được cấp quyền sudo.
4. Cài `curl` từ kho APT của Ubuntu.
5. Ghi cấu hình mẫu và một script kiểm tra cục bộ.
6. Chỉ ghi dấu hoàn thành sau khi các kiểm tra trong script đều đạt.

Máy chủ điều khiển trong ví dụ là Ubuntu có Multipass hoạt động, hỗ trợ ảo hóa và có CLI `cloud-init` để kiểm tra schema. VM cần truy cập DNS và kho gói Ubuntu. Kiểm tra tài nguyên còn trống trước khi tạo máy; không dùng lại tên của VM chứa dữ liệu cần giữ.

Trên máy điều khiển, kiểm tra công cụ:

```bash
multipass version
cloud-init --version
multipass list
```

Nếu không có CLI kiểm tra schema trên máy điều khiển, dùng một máy Ubuntu kiểm định riêng có phiên bản cloud-init tương ứng image đích. Không chạy các lệnh khởi tạo cloud-init trên máy điều khiển chỉ để kiểm tra YAML.

### 4.2. Viết user-data

Tạo tệp UTF-8 tên `user-data.yaml` trên máy điều khiển với nguyên nội dung sau. Giữ dấu cách, không dùng tab để thụt lề.

```yaml
#cloud-config
preserve_hostname: false
hostname: linux-bootstrap-01
timezone: Etc/UTC

users:
  - default
  - name: auditops
    gecos: Local audit account
    shell: /bin/bash
    lock_passwd: true

ssh_pwauth: false

package_update: true
package_upgrade: false
packages:
  - curl

write_files:
  - path: /etc/ops-lab/bootstrap.conf
    owner: root:root
    permissions: '0644'
    content: |
      template=bootstrap-v1
      environment=lab

  - path: /usr/local/sbin/ops-bootstrap-check
    owner: root:root
    permissions: '0755'
    content: |
      #!/bin/sh
      set -eu
      umask 022

      command -v curl >/dev/null 2>&1
      getent passwd auditops >/dev/null
      test -r /etc/ops-lab/bootstrap.conf
      grep -qx 'template=bootstrap-v1' /etc/ops-lab/bootstrap.conf

      install -d -m 0755 /var/lib/ops-lab
      printf '%s\n' 'template=bootstrap-v1' 'checks=passed' \
        > /var/lib/ops-lab/bootstrap-ok

runcmd:
  - [/usr/local/sbin/ops-bootstrap-check]
```

Các lựa chọn trong cấu hình có chủ đích:

- `default` được giữ để không vô tình loại tài khoản mặc định khỏi quá trình tạo người dùng.
- `auditops` bị khóa đăng nhập bằng mật khẩu và không có khóa SSH trong ví dụ. Bạn kiểm tra nó qua tài khoản quản lý của VM; không cần đăng nhập trực tiếp bằng tài khoản này.
- Không gán nhóm `sudo`, không thêm quy tắc sudo và không cấp mật khẩu cho `auditops`.
- `ssh_pwauth: false` không phải cam kết đã chặn mọi cơ chế xác thực SSH. Nếu dùng ngoài lab, còn phải kiểm tra cấu hình sshd/PAM hiệu lực.
- `package_upgrade: false` giữ ví dụ tập trung vào cấp phát. Chính sách vá lỗi và nâng cấp LTS phải được tổ chức riêng.
- `set -eu` làm script dừng khi một kiểm tra thất bại hoặc dùng biến chưa đặt. Tệp đánh dấu chỉ được ghi ở cuối.
- Script ghi lại kết quả cố định, không nối thêm dữ liệu sau mỗi lần chạy thủ công.

Khóa mật khẩu không tự chặn xác thực bằng khóa công khai. Khi thực sự cần SSH cho một tài khoản vận hành, dùng `ssh_authorized_keys` với khóa công khai do bạn quản lý, không đưa khóa riêng vào user-data. [Ví dụ chính thức về người dùng và SSH](https://docs.cloud-init.io/en/latest/reference/examples.html#including-users-and-groups).

Tệp đánh dấu chỉ chứng minh những kiểm tra được viết trong script đã đạt tại thời điểm chạy. Nó chưa xác nhận DNS hoạt động, máy được vá đầy đủ hay một ứng dụng đã sẵn sàng.

### 4.3. Kiểm tra tĩnh trước khi cấp phát

Chạy trong thư mục chứa tệp:

```bash
cloud-init schema --config-file user-data.yaml --annotate
```

Sửa lỗi schema trước khi tiếp tục. Các lỗi thường gặp là thiếu dòng `#cloud-config`, sai thụt lề hoặc đặt khóa ở sai cấp. Quyền tệp dùng chuỗi như `'0755'`, tránh cách hiểu số khác nhau giữa các bộ đọc YAML.

Schema đạt không bảo đảm kho APT truy cập được hoặc script chạy thành công. Kiểm tra tĩnh phải đi cùng kiểm tra trên VM mới. Ưu tiên phiên bản trình kiểm tra tương ứng phiên bản cloud-init trong image đích. [Hướng dẫn xác minh user-data](https://docs.cloud-init.io/en/latest/howto/debug_user_data.html).

### 4.4. Tạo VM và chờ kết thúc

Chạy trên máy điều khiển:

```bash
multipass launch 24.04 \
  --name linux-bootstrap-01 \
  --cpus 2 \
  --memory 2G \
  --disk 8G \
  --cloud-init user-data.yaml
```

Multipass nhận cloud-config qua tùy chọn `--cloud-init`. Thực hành này không cần tạo thêm tệp metadata thủ công. [Chạy cloud-init với Multipass](https://docs.cloud-init.io/en/latest/howto/launch_multipass.html).

Sau đó chờ từ **bên ngoài** quá trình bootstrap:

```bash
multipass exec linux-bootstrap-01 -- sudo cloud-init status --wait --long
```

`--wait` chờ cloud-init hoàn tất. Không đặt chính lệnh chờ này trong `runcmd`: tác vụ sẽ chờ quá trình chứa nó kết thúc, tạo phụ thuộc vòng. Đây là hệ quả của việc `runcmd` đang chạy trong Final. [Cách chờ cloud-init](https://docs.cloud-init.io/en/latest/howto/wait_for_cloud_init.html).

Với các phiên bản hỗ trợ quy ước hiện hành, mã thoát của `status` là:

| Mã | Diễn giải |
|---|---|
| `0` | Cloud-init chạy không báo lỗi |
| `1` | Cloud-init gặp lỗi nghiêm trọng |
| `2` | Đã kết thúc nhưng có lỗi có thể phục hồi |

Không dùng `|| true` để bỏ qua kết quả trong pipeline cấp phát. Kiểm tra phiên bản và `cloud-init status --help` nếu gặp khác biệt giữa image. [Tham chiếu CLI](https://docs.cloud-init.io/en/latest/reference/cli.html#status).

### 4.5. Kiểm tra kết quả thực tế

Chạy trên máy điều khiển, từng lệnh sau được thực thi bên trong VM:

```bash
multipass exec linux-bootstrap-01 -- hostnamectl --static
multipass exec linux-bootstrap-01 -- timedatectl show --property=Timezone --value
multipass exec linux-bootstrap-01 -- id auditops
multipass exec linux-bootstrap-01 -- sudo passwd --status auditops
multipass exec linux-bootstrap-01 -- sudo -l -U auditops
multipass exec linux-bootstrap-01 -- dpkg-query -W curl
multipass exec linux-bootstrap-01 -- curl --version
multipass exec linux-bootstrap-01 -- cat /etc/ops-lab/bootstrap.conf
multipass exec linux-bootstrap-01 -- cat /var/lib/ops-lab/bootstrap-ok
multipass exec linux-bootstrap-01 -- stat -c '%U:%G %a %n' /usr/local/sbin/ops-bootstrap-check
```

Đối chiếu:

| Kiểm tra | Kết quả mong đợi trong lab |
|---|---|
| Hostname | `linux-bootstrap-01` |
| Timezone | `Etc/UTC` hoặc tên UTC tương đương |
| Tài khoản | `auditops` tồn tại, không thuộc nhóm sudo |
| Mật khẩu | Trạng thái khóa, thường ký hiệu `L` |
| Quyền sudo | Không được phép chạy lệnh qua sudo; lệnh kiểm tra có thể trả mã khác 0 |
| Gói | `curl` được cài, lệnh báo phiên bản |
| Tệp cấu hình | Có đúng hai dòng đã khai báo |
| Script | Chủ sở hữu `root:root`, quyền `755` |
| Dấu hoàn thành | Có hai dòng `template=bootstrap-v1` và `checks=passed` |

Nếu `curl` đã có sẵn trong image thì việc thấy gói tồn tại vẫn là kết quả hợp lệ; bạn không cần buộc cài lại để chứng minh bootstrap.

Xem thêm trạng thái chi tiết:

```bash
multipass exec linux-bootstrap-01 -- sudo cloud-init status --long
multipass exec linux-bootstrap-01 -- sudo cloud-init schema --system --annotate
```

Đừng chỉ đọc chữ `done`. Phiên bản mới có thể báo `degraded done` và cung cấp `errors`, `recoverable_errors`. Phải giải thích các cảnh báo còn lại trước khi chấp nhận máy. [Trạng thái cloud-init](https://docs.cloud-init.io/en/latest/howto/status.html).

### 4.6. Kiểm tra qua một lần khởi động lại

Trước khi reboot, ghi lại thời gian sửa tệp đánh dấu:

```bash
multipass exec linux-bootstrap-01 -- stat -c '%Y %n' /var/lib/ops-lab/bootstrap-ok
multipass restart linux-bootstrap-01
multipass exec linux-bootstrap-01 -- sudo cloud-init status --wait --long
multipass exec linux-bootstrap-01 -- stat -c '%Y %n' /var/lib/ops-lab/bootstrap-ok
```

Trong cùng instance, không chạy script bằng tay và không xóa cache, thời gian sửa tệp phải giữ nguyên. Đây là một bằng chứng rằng tác vụ `runcmd` không được thực hiện lại chỉ vì reboot.

Cloud-init dùng cache và định danh instance để phân biệt lần đầu với lần boot tiếp theo. Các module theo-instance và theo-boot có chu kỳ khác nhau; không kết luận rằng toàn bộ cloud-init chỉ chạy đúng một lần. [Cách xác định first boot](https://docs.cloud-init.io/en/latest/explanation/first_boot.html).

## 5. Chẩn đoán theo lớp

Khi cấu hình chưa đạt, giữ VM để lấy bằng chứng trước khi tạo lại. Không vừa thay user-data vừa sửa trực tiếp hàng loạt tệp trong VM, vì bạn sẽ không biết thay đổi nào giải quyết lỗi.

Vào shell của đúng máy lab:

```bash
multipass shell linux-bootstrap-01
```

Trong VM:

```bash
sudo cloud-init status --long
sudo tail -n 100 /var/log/cloud-init.log
sudo tail -n 100 /var/log/cloud-init-output.log
sudo journalctl -b -u cloud-final.service --no-pager
```

`cloud-init.log` và `cloud-init-output.log` là các nguồn log cloud-init chuẩn; lệnh journal ở đây tập trung vào Final. Bộ log thu thập còn có thể chứa user-data nên phải xử lý như dữ liệu nhạy cảm. [CLI và dữ liệu thu thập log](https://docs.cloud-init.io/en/latest/reference/cli.html#collect-logs).

| Biểu hiện | Lớp cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| Không có tệp cấu hình lẫn tài khoản | Dữ liệu có được truyền và nhận diện không? | Kiểm tra lệnh launch, schema, trạng thái datasource |
| YAML đạt nhưng cài gói lỗi | DNS, đường ra mạng, kho APT | Đọc thông báo tải gói, sửa kết nối hoặc nguồn gói rồi thử VM mới |
| Có tệp cấu hình nhưng không có dấu hoàn thành | Script kiểm tra ở Final | Đọc output, kiểm tra quyền script, tài khoản và gói |
| SSH/console vào được nhưng đang cài gói | Bootstrap còn chạy | Chờ có giới hạn theo quy trình, không đồng thời chạy APT khác |
| Sửa user-data nhưng reboot không áp dụng | Chu kỳ module và cache | Tạo instance mới để kiểm tra bản sửa |
| Máy hoàn tất nhưng có cảnh báo | Trạng thái suy giảm | Đọc lỗi có thể phục hồi, quyết định theo tiêu chí nghiệm thu |

Nếu cần so sánh với đầu vào thực nhận, quản trị viên có thể xem cục bộ `/var/lib/cloud/instance/user-data.txt`. Không in toàn bộ tệp này vào báo cáo chia sẻ hoặc hệ thống log chung. Chỉ trích phần cần thiết đã bỏ thông tin nhạy cảm.

## 6. Thử lại mà không làm hỏng máy đang dùng

### Phương án ưu tiên: instance lab mới

Sửa `user-data.yaml`, kiểm tra schema, rồi tạo một VM mới với tên khác. Nếu đổi hostname, cập nhật nó cho phù hợp tên máy mới. Giữ bản lỗi đủ lâu để đối chiếu log và kết quả.

Khi thực sự không cần giữ VM mẫu nữa, chạy trên máy điều khiển:

```bash
multipass delete --purge linux-bootstrap-01
```

Lệnh này xóa vĩnh viễn VM được chỉ định cùng dữ liệu bên trong. Kiểm tra đúng tên, lấy bản sao dữ liệu cần thiết và thoát phiên shell VM trước khi xóa. Không dùng thao tác xóa tất cả VM để dọn một bài lab.

### Vì sao không dùng clean như nút chạy lại?

`cloud-init clean` xóa trạng thái để các giai đoạn có thể chạy lại ở lần boot sau. Nó không hoàn tác tài khoản, gói và tác động của script đã chạy. Tùy chọn `--logs` còn xóa bằng chứng chẩn đoán. Không chạy clean/reboot trên máy vận hành để ép áp dụng một thay đổi nhỏ. [Lệnh clean](https://docs.cloud-init.io/en/latest/reference/cli.html#clean).

Với image mẫu dùng nhân bản, phải có quy trình chuẩn bị riêng: làm sạch trạng thái phù hợp, bảo đảm định danh máy mới và SSH host key riêng, rồi kiểm tra trên bản clone. Không chụp nguyên một máy đã dùng và cho rằng mọi máy sinh từ đó sẽ được coi là instance mới.

### Chu kỳ chạy không thay cho tính lặp an toàn

Một script có thể bị gọi lại bằng tay hoặc chạy trên bản clone. Vì vậy:

- Ghi trạng thái mong muốn thay vì nối lặp cùng một cấu hình.
- Kiểm tra điều kiện trước thao tác có tác động lớn.
- Không gộp định dạng đĩa, đổi mạng và triển khai ứng dụng vào một lệnh dài khó phục hồi.
- Tách lỗi từng bước, giữ mã thoát và chỉ tạo dấu hoàn thành sau khi kiểm tra đạt.
- Đưa công việc định kỳ sang systemd timer hoặc công cụ vận hành phù hợp, không ép nó vào `runcmd`.

Trong ví dụ, script chỉ kiểm tra cục bộ rồi ghi đè một tệp kết quả nhỏ. Tuy vậy, nó không phải bộ kiểm tra sẵn sàng tổng quát để dùng nguyên xi cho hệ thống thật.

## 7. Ranh giới bảo mật và quản lý thay đổi

User-data là đầu vào có thể thực hiện hành động với quyền cao. Chỉ dùng nội dung do nhóm quản trị kiểm soát và đã xem xét:

- Không nhúng mật khẩu rõ, khóa SSH riêng hoặc token dài hạn.
- Base64 chỉ là mã hóa biểu diễn, không bảo vệ bí mật.
- Không tải một script không kiểm chứng rồi chuyển thẳng cho shell chạy.
- Cấp quyền tối thiểu; không mặc định thêm mọi tài khoản vào sudo hoặc cấp sudo không mật khẩu.
- Nếu phải lấy bí mật lúc chạy, dùng cơ chế cấp danh tính và kho bí mật của hạ tầng, giới hạn quyền và thời gian sống.
- Hạn chế người đọc user-data, log, seed và bản sao VM.
- Lưu template không chứa bí mật trong hệ thống quản lý phiên bản; ghi image, phiên bản cloud-init và mã bản sửa đã kiểm định.

Về mạng, chọn rõ bên sở hữu cấu hình: nền tảng cấp phát, cloud-init hay quản trị viên duy trì Netplan. Không để nhiều bên cùng sửa một kết quả mạng mà không biết cấu hình nào sẽ được tạo lại. Bài này giữ mạng do Multipass cung cấp để tránh mất quyền truy cập.

APT trong lúc cấp phát phụ thuộc trạng thái kho tại thời điểm chạy. Muốn khả năng tái tạo cao hơn, ghi nhận phiên bản gói và image đã dùng; môi trường quan trọng có thể cần image đã kiểm định hoặc kho gói được kiểm soát. Không tự thêm nâng cấp toàn hệ thống hoặc nâng cấp LTS vào bootstrap nếu chưa có chính sách và cửa sổ bảo trì.

## 8. Tiêu chí nghiệm thu

Một bản cấu hình có thể đưa vào quy trình cấp phát khi:

- [ ] Được kiểm tra bằng schema phù hợp phiên bản image.
- [ ] Chạy trên một instance mới từ image đã xác định.
- [ ] Có thể giải thích trạng thái hoàn tất, lỗi và cảnh báo.
- [ ] Các yêu cầu tài khoản, gói, tệp và quyền đã được kiểm tra thực tế.
- [ ] Không dùng việc SSH thành công hoặc một tệp marker duy nhất làm toàn bộ tiêu chí.
- [ ] Reboot không lặp lại tác vụ chỉ dành cho lần cấp phát đầu.
- [ ] Không chứa bí mật hoặc quyền truy cập dư thừa.
- [ ] Có cách tạo lại máy từ template và giữ bằng chứng khi cấp phát lỗi.

**Ghi nhớ:** chuẩn bị dữ liệu trước khi tạo máy, chờ đúng quá trình kết thúc, rồi kiểm tra đúng trạng thái mong muốn. Khi template thay đổi, ưu tiên kiểm định bằng instance mới thay vì ép cloud-init chạy lại trên máy đã đi vào vận hành.
