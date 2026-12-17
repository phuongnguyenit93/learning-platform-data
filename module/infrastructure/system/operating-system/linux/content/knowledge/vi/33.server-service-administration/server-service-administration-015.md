# Bảo vệ lưu trữ dùng chung bằng kiểm soát chủ ghi và tránh mount đồng thời hệ thống tệp không hỗ trợ truy cập theo cụm

## Mục tiêu và phạm vi

Trong quản trị dịch vụ máy chủ Linux, việc hai máy Ubuntu cùng nhìn thấy một ổ đĩa không có nghĩa là cả hai được phép mount ổ đó. Bài học tập trung vào **chủ ghi của một hệ thống tệp trên thiết bị khối dùng chung**, đặc biệt là ext4 và XFS.

Sau bài học, bạn cần:

- Phân biệt chia sẻ tệp qua mạng với chia sẻ trực tiếp một thiết bị khối.
- Xác định bằng chứng cần có trước khi chuyển quyền sử dụng dữ liệu sang máy dự phòng.
- Nhận ra cấu hình tự mount, tự khởi động và thao tác khôi phục có thể phá vỡ cơ chế một chủ ghi.

Môi trường minh họa là Ubuntu Server 24.04 LTS. Các lệnh quan sát không tạo, format hay mount thiết bị. Không cần cố tình gây ghi đồng thời để kiểm chứng rủi ro. Tên máy, dịch vụ và định danh trong ví dụ đều là dữ liệu giả lập.

## 1. Nhìn thấy thiết bị khác với sở hữu hệ thống tệp

Một LUN là đơn vị lưu trữ logic mà hệ thống lưu trữ cung cấp cho máy chủ. Qua iSCSI hoặc Fibre Channel, nhiều máy có thể được cấp đường truy cập đến cùng LUN.

Có thể hình dung các lớp như sau:

```text
Ứng dụng
   |
Hệ thống tệp: ext4 hoặc XFS
   |
Thiết bị khối: phân vùng / LV / thiết bị multipath
   |
LUN dùng chung trên hệ thống lưu trữ
```

Quyền đọc, ghi của người dùng Linux nằm ở lớp tệp. Việc hai kernel cùng cập nhật cấu trúc trên đĩa là vấn đề khác. Đổi chủ sở hữu thư mục bằng `chown` hay giới hạn bằng `chmod` không quyết định máy chủ nào được sử dụng LUN.

**Chủ ghi** trong bài này là máy được cơ chế vận hành cho phép sử dụng độc quyền hệ thống tệp ở chế độ ghi. Với hệ thống tệp không hỗ trợ cụm, yêu cầu bảo vệ có thể viết:

```text
Tại mọi thời điểm:
  số máy được phép làm chủ ghi của cùng hệ thống tệp <= 1

Trước khi cấp quyền cho máy mới:
  phải xác nhận máy cũ đã nhả tài nguyên an toàn,
  hoặc đã bị ngăn truy cập bằng cơ chế cưỡng chế phù hợp.
```

Đếm ứng dụng đang chạy là chưa đủ. Một máy còn mount hệ thống tệp có thể vẫn giữ trạng thái, cache và công việc ghi chưa hoàn tất dù ứng dụng chính đã dừng.

### Vì sao ghi vào hai thư mục khác nhau vẫn nguy hiểm?

Hai kernel không chỉ sửa nội dung tệp riêng của ứng dụng. Chúng còn quản lý thông tin phân bổ dung lượng, inode và thư mục. Không có cơ chế phối hợp liên máy, nhận định về vùng trống của một máy có thể đã lỗi thời sau thao tác của máy kia.

Journal giúp xử lý cập nhật khi hệ thống gặp sự cố; nó không tự biến hệ thống tệp thành nơi nhiều kernel cùng sở hữu. Chẳng hạn, tài liệu thiết kế ext4 mô tả journal nhằm bảo vệ tính nhất quán của metadata khi máy bị crash, không phải một bộ khóa phân tán. [Linux kernel: ext4 journal](https://docs.kernel.org/filesystems/ext4/journal.html)

## 2. Chọn đúng mô hình chia sẻ

| Mô hình | Máy khách truy cập gì? | Điều kiện quan trọng |
|---|---|---|
| ext4 hoặc XFS trên LUN trong mô hình active/passive | Thiết bị khối trực tiếp | Chỉ một máy sở hữu hệ thống tệp để ghi |
| NFS hoặc SMB | Tệp qua giao thức mạng | Máy khách không trực tiếp mount ext4/XFS phía máy chủ |
| Hệ thống tệp cụm, ví dụ GFS2 | Cùng thiết bị khối từ nhiều thành viên cụm | Có phối hợp khóa, cache và cơ chế cụm tương ứng |

ext4 và XFS thuộc nhóm hệ thống tệp cục bộ; hệ thống tệp trên đĩa dùng chung cần cơ chế kiểm soát đồng thời khác. Không được suy ra khả năng multi-writer chỉ từ việc SAN cho phép nhiều initiator truy cập. [Red Hat: các loại hệ thống tệp](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/managing_file_systems/overview-of-available-file-systems_managing-file-systems)

NFS là lựa chọn khác về kiến trúc: máy chủ xuất thư mục, máy khách dùng giao thức mạng để truy cập tệp. Một máy khách mount NFS không trở thành kernel thứ hai quản lý ext4 phía máy chủ. Dù vậy, các ứng dụng ghi cùng một tệp vẫn cần quy tắc khóa hoặc giao dịch phù hợp. [Ubuntu: NFS](https://ubuntu.com/server/docs/how-to/networking/install-nfs/)

Hệ thống tệp cụm không đơn giản là ext4 cộng thêm một dịch vụ giám sát. Ví dụ, GFS2 sử dụng glock và DLM để phối hợp cache giữa các nút. Tên GFS2 ở đây nhằm giải thích kiến trúc, không phải hướng dẫn cài cụm GFS2 trên mọi bản Ubuntu. Phải kiểm tra khả năng hỗ trợ của bản phân phối, kernel và toàn bộ tổ hợp lưu trữ trước khi chọn giải pháp. [Red Hat: GFS2 node locking](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/7/html/global_file_system_2/s1-ov-lockbounce)

Cũng cần phân biệt:

- Nhiều tiến trình trên **một kernel** dùng cùng hệ thống tệp không giống nhiều máy mount cùng LUN.
- Bind mount của một mount sẵn có không tạo một kernel quản lý đĩa độc lập.
- Đĩa của máy ảo đang được guest sử dụng không phải một đĩa “rảnh” để host mount sửa chữa.
- Nhân bản một LUN thành thiết bị độc lập khác với hai máy truy cập cùng LUN. Bản sao vẫn có thể trùng UUID, nên phải đối chiếu cả định danh lưu trữ.

## 3. Định danh đúng tài nguyên trước khi quyết định quyền ghi

Không lấy `/dev/sdb` làm danh tính dùng chung. Tên này có thể chỉ các ổ khác nhau trên hai máy hoặc thay đổi sau khởi động.

| Thông tin | Vai trò | Điều không chứng minh được |
|---|---|---|
| WWID và ánh xạ trên hệ thống lưu trữ | Nhận diện LUN, các đường đi tới nó | Máy nào hiện có quyền ghi |
| UUID hệ thống tệp | Nhận diện hệ thống tệp trong cấu hình | Bản sao không trùng UUID |
| Mount point | Vị trí truy cập trong một namespace | Máy khác không mount ở đường dẫn khác |
| Trạng thái cụm và fencing | Bằng chứng điều phối, cô lập nút | Dữ liệu ứng dụng chắc chắn còn nguyên |
| Nhật ký chuyển quyền | Ai được cấp quyền, khi nào, theo quy trình nào | Một bản ghi cũ vẫn đúng ở hiện tại |

Nếu dùng multipath, nhiều đường thiết bị có thể dẫn đến cùng một LUN. Cần dùng ánh xạ multipath đã xác minh, không mount từng đường `/dev/sdX` như những ổ riêng. **Multipath tạo dự phòng đường truyền, không cấp độc quyền ghi giữa các máy.** [Ubuntu: giới thiệu multipath](https://ubuntu.com/server/docs/explanation/intro-to/multipath/)

Một hồ sơ tài nguyên vận hành nên ghi ít nhất: LUN/WWID, UUID, loại hệ thống tệp, các máy được cấp truy cập, chủ điều phối, dịch vụ phụ thuộc và phương thức fencing. Hồ sơ cần được đối chiếu với trạng thái thực tế, không dùng như một “khóa” thay cho cơ chế kỹ thuật.

## 4. Ba lớp bảo vệ cần phối hợp

### 4.1. Điều phối: ai được phép chạy?

Chọn một đầu mối quản lý vòng đời tài nguyên. Với cụm Pacemaker, tài nguyên hệ thống tệp và ứng dụng phải được điều phối cùng nhau, không để một script riêng tự mount khi ping thất bại.

Các phụ thuộc điển hình:

```text
Khởi động:
  được phép sở hữu lưu trữ -> kích hoạt volume nếu có -> mount -> chạy ứng dụng

Dừng có kế hoạch:
  dừng ứng dụng -> unmount -> nhả volume/quyền sở hữu
```

Pacemaker hỗ trợ nhóm tài nguyên để đặt chúng cùng nút, khởi động theo thứ tự và dừng theo thứ tự ngược lại. Không clone tài nguyên mount ext4/XFS để nó chạy đồng thời trên các nút. Khả năng khai báo clone của công cụ không làm tài nguyên bên dưới trở thành multi-writer an toàn. [ClusterLabs: groups và clones](https://clusterlabs.org/projects/pacemaker/doc/3.0/Pacemaker_Explained/html/collective.html)

### 4.2. Quyết định cụm: phía nào được tiếp tục?

Quorum là cơ sở để cụm quyết định có đủ điều kiện tiếp tục quản lý tài nguyên hay không. Nó không phải bằng chứng vật lý rằng nút mất liên lạc đã ngừng ghi.

Pacemaker có chính sách xử lý mất quorum; tài liệu nêu mặc định `no-quorum-policy=stop`. Không đổi sang `ignore` chỉ để vượt qua sự cố mà chưa đánh giá kiến trúc cụm. Cụm hai nút cần thiết kế phiếu, phân vùng mạng và fencing rõ ràng, không lấy quy tắc “hai máy đều khỏe” thay cho thiết kế đó. [ClusterLabs: cluster options](https://clusterlabs.org/projects/pacemaker/doc/3.0/Pacemaker_Explained/html/cluster-options.html)

### 4.3. Cưỡng chế: máy cũ còn có thể ghi không?

Fencing ngăn một nút tiếp tục chạy tài nguyên, kể cả khi nó không phản hồi điều khiển cụm. Có thể thực hiện bằng nguồn điện hoặc chặn khả năng truy cập cần thiết tới tài nguyên. Một yêu cầu fencing đã gửi nhưng chưa xác nhận thành công không đủ để chuyển chủ ghi. [ClusterLabs: fencing](https://clusterlabs.org/projects/pacemaker/doc/3.0/Pacemaker_Explained/html/fencing.html)

Trong quy trình vận hành, cần hỏi:

- Cơ chế đang chặn đúng máy và đúng tài nguyên không?
- Nếu chặn ở lớp lưu trữ, mọi đường tới LUN đã được bao phủ chưa?
- Máy cũ có thể tự khởi động lại rồi lấy lại quyền truy cập ngoài điều phối không?
- Có bằng chứng độc lập xác nhận hành động đã hoàn tất không?

Mất ping, mất SSH, một cổng mạng bị ngắt hoặc một đường iSCSI mất kết nối đều không trả lời trọn vẹn các câu hỏi này. Khóa file cục bộ bằng `flock`, PID file hoặc biến `OWNER=node-b` cũng không cưỡng chế kernel trên máy kia.

Không đưa lệnh reservation/fencing chung để áp dụng mù quáng: phương thức chính xác phụ thuộc hệ thống lưu trữ, nền tảng ảo hóa và agent đã được kiểm chứng.

## 5. Không để tự động hóa cục bộ vượt quyền điều phối

Trên mỗi nút, rà soát các đường có thể đưa thiết bị vào sử dụng:

- `/etc/fstab`, mount unit và automount unit.
- Dịch vụ ứng dụng được enable khi boot.
- Timer, cron, script phục hồi, công cụ quản lý cấu hình.
- Container, máy ảo hoặc tiến trình truy cập thiết bị khối trực tiếp.
- Tự kích hoạt volume nếu sử dụng LVM.

Với tài nguyên do cụm sở hữu, không tạo thêm đường tự mount hoặc tự khởi động độc lập chỉ để “phòng cụm bị lỗi”.

Các tùy chọn thường bị hiểu sai:

| Cấu hình | Tác dụng liên quan | Không thay thế được |
|---|---|---|
| `_netdev` | Báo mount phụ thuộc mạng | Quyền sở hữu LUN |
| `noauto` | Không tự kéo mount vào target khởi động theo cách thông thường | Chặn một unit khác hoặc quản trị viên yêu cầu mount |
| `nofail` | Cho phép quá trình boot không phụ thuộc mount thành công | Kiểm tra dữ liệu trước khi chạy ứng dụng |
| `x-systemd.automount` | Tạo mount theo nhu cầu | Bầu chọn chủ ghi |

Đặc biệt, `noauto` không có tác dụng ngăn automount khi dùng cùng `x-systemd.automount`. Đây là hành vi của systemd, không phải cơ chế khóa cụm. [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)

Nếu mount thất bại mà ứng dụng vẫn ghi vào thư mục trống bên dưới, dữ liệu có thể rơi vào ổ hệ thống thay vì LUN. Kiểm tra sức khỏe phải xác nhận **đúng nguồn mount**, không chỉ kiểm tra thư mục tồn tại. Phụ thuộc mount cục bộ có ích nhưng không tự chứng minh nguồn đó là đúng LUN hoặc máy khác đã mất quyền ghi.

## 6. Ví dụ xuyên suốt: có được chuyển dịch vụ sang node-b?

### 6.1. Dữ kiện

Một dịch vụ ghi báo cáo có cấu hình giả lập:

| Thuộc tính | Giá trị |
|---|---|
| Hai máy | `node-a`, `node-b`, Ubuntu Server |
| Lưu trữ | Một LUN dùng chung, đã cấu hình multipath |
| Alias cục bộ đã được đối chiếu WWID | `/dev/mapper/shared_reports` |
| Hệ thống tệp | ext4 |
| UUID | `83dc6631-2c8b-4ace-89f8-6bc4596f24a0` |
| Mount point dự kiến | `/srv/reports` |
| Dịch vụ | `report-writer.service` |
| Điều phối | Pacemaker, tài nguyên hệ thống tệp và ứng dụng cùng một nhóm |
| Trạng thái trước sự cố | node-a là chủ ghi; node-b không mount LUN |

Sau đó mạng liên lạc cụm tới node-a bị mất. Node-b vẫn thấy LUN. Bài thực hành yêu cầu quyết định có được cho nhóm dịch vụ chạy trên node-b hay không.

**Giới hạn thực hành:** chỉ thu thập và đọc bằng chứng. Không chạy mount trên node-b, không tạo tệp thử trên LUN, không gây split-brain và không tự thực hiện fencing trên máy thật.

### 6.2. Quan sát trên máy đang truy cập được

Chạy các lệnh đọc trạng thái trong shell của host đã được cho phép:

```bash
hostnamectl --static

lsblk --output NAME,TYPE,SIZE,FSTYPE,UUID,WWN,MOUNTPOINTS

findmnt --kernel --list --output SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --kernel --mountpoint /srv/reports \
  --output SOURCE,TARGET,FSTYPE,OPTIONS

systemctl list-units --all --type=mount
systemctl list-units --all --type=automount
systemctl cat report-writer.service

sudo journalctl -k -b --no-pager -n 100
```

Nếu multipath đã được triển khai, xem thêm ánh xạ:

```bash
sudo multipath -ll
```

Không cài hoặc cấu hình lại multipath giữa bài quan sát. Đối chiếu kết quả với ánh xạ trên hệ thống lưu trữ và hồ sơ tài nguyên.

`lsblk` trình bày quan hệ thiết bị; cột `MOUNTPOINTS` có thể hiển thị nhiều mount point. `findmnt --mountpoint` tìm chính mount point chỉ định, khác với việc tìm hệ thống tệp chứa một đường dẫn bằng `--target`. Luôn chọn cột rõ ràng khi thu thập bằng chứng. [Ubuntu: lsblk](https://manpages.ubuntu.com/manpages/noble/man8/lsblk.8.html), [util-linux: findmnt](https://raw.githubusercontent.com/util-linux/util-linux/master/misc-utils/findmnt.8.adoc)

Nếu tìm chính mount point mà không có kết quả, điều đó chỉ phản ánh quan sát cục bộ. Mount namespace của container hoặc tiến trình khác có thể khác shell hiện tại; thiết bị cũng có thể được ứng dụng dùng trực tiếp mà không có mount point. Không dùng kết quả trống làm bằng chứng rằng toàn bộ cụm không còn người sử dụng.

### 6.3. Bộ bằng chứng giả lập để phân tích

Bảng dưới là dữ liệu bài tập, không phải đầu ra thực thi trên một hệ thống thật:

| Bằng chứng hiện tại | Kết quả |
|---|---|
| Thiết bị và UUID trên node-b | Khớp hồ sơ LUN báo cáo |
| `findmnt --mountpoint /srv/reports` trên node-b | Không có kết quả |
| Ứng dụng trên node-b | Chưa chạy |
| node-a qua mạng quản trị | Không truy cập được |
| Điều phối cụm | Trạng thái node-a chưa được xác định an toàn |
| Fencing node-a | Thất bại, chưa xác nhận cô lập |
| Bộ điều khiển lưu trữ | Chưa có bằng chứng quyền truy cập node-a đã bị thu hồi |

**Đề bài:** Người trực vận hành nói “node-b chưa mount nên có thể chuyển ngay”. Nhận định đó đúng hay sai? Còn thiếu điều kiện nào?

### 6.4. Tự đối chiếu

Nhận định đó **sai**. Nó chỉ loại trừ một mount đã quan sát trên node-b. Máy node-a có thể mất liên lạc với cụm nhưng vẫn chạy kernel, giữ mount và ghi qua mạng lưu trữ.

Quyết định an toàn là giữ nhóm dịch vụ dừng trên node-b. Không tạo một bản ghi thử để kiểm tra “có lỗi không”, vì chính lần thử có thể trở thành truy cập cạnh tranh.

Quy trình xử lý của người được phân quyền:

1. Xác nhận đúng node-a, đúng LUN và phương thức cô lập đã được phê duyệt.
2. Khắc phục đường fencing, rồi xác minh cô lập hoàn tất bằng bằng chứng từ nền tảng tương ứng.
3. Nếu dùng cô lập lưu trữ, xác nhận phạm vi bao phủ tất cả đường truy cập của node-a.
4. Chỉ khi điều kiện chuyển quyền được đáp ứng, để bộ điều phối thực hiện tiếp chuỗi sở hữu, mount và khởi động ứng dụng trên node-b.
5. Kiểm tra nguồn mount, loại hệ thống tệp, trạng thái ứng dụng và lỗi I/O. Giữ node-a ngoài quyền sử dụng dữ liệu khi đưa nó trở lại kiểm tra.

Không có bước “bỏ qua fencing cho nhanh”. Nếu không xác minh được bước 2 hoặc 3, kết quả đúng của quy trình là **chưa chuyển quyền**, dù dịch vụ tiếp tục gián đoạn.

### 6.5. Tiêu chí hoàn thành của cùng tình huống

| Hạng mục | Tiêu chí |
|---|---|
| Chủ ghi | Chỉ node-b được phép sở hữu tài nguyên |
| Máy cũ | Có bằng chứng đã bị cô lập; không tự lấy lại tài nguyên |
| Mount trên node-b | Đúng LUN/UUID, ext4, đúng mount point và chế độ dự kiến |
| Ứng dụng | Do đúng bộ điều phối quản lý, chỉ chạy sau mount |
| Dữ liệu | Kiểm tra theo cơ chế của ứng dụng, không chỉ dựa vào mount thành công |
| Hồ sơ | Ghi lại chuyển quyền, bằng chứng cô lập và trạng thái còn cần xử lý |

Bài tập kết thúc ở việc đánh giá bằng chứng. Lệnh chuyển quyền thực tế phải theo runbook của cụm và thiết bị, không suy ra từ tên alias trong ví dụ.

## 7. Chuyển có kế hoạch và chuyển sau sự cố khác nhau thế nào?

Vẫn với node-a và node-b ở trên:

- **Có kế hoạch:** bộ điều phối dừng ứng dụng ở node-a, xác nhận dừng, unmount thành công, nhả tài nguyên và bảo đảm node-a không tự lấy lại quyền. Sau đó mới cấp quyền cho node-b.
- **Sau sự cố:** không thể coi lời yêu cầu dừng hoặc việc mất liên lạc là xác nhận dừng. Phải giải quyết trạng thái không chắc chắn bằng cơ chế cô lập đã thiết kế trước.

Không dùng các dấu hiệu sau như giấy phép chuyển quyền:

- `sync` đã trả về: không ngăn các lần ghi mới.
- Dịch vụ báo stopped: chưa chứng minh mọi người dùng thiết bị đã dừng.
- `umount -l` thành công: gỡ khỏi cây đường dẫn không bảo đảm mọi tham chiếu đã hết.
- Lệnh unmount bị treo hoặc báo busy: đó là điều kiện cần xử lý, không phải lý do ép máy dự phòng mount.
- Chỉ một đường multipath bị ngắt: các đường khác có thể còn hoạt động.

Khi cụm đang quản lý tài nguyên, không tự mount ngoài cụm để chữa một thao tác tài nguyên thất bại. Cần giải quyết nguyên nhân và đưa trạng thái điều phối trở lại nhất quán.

## 8. Không xem mount chỉ đọc là lối tắt an toàn

Không mount bản gốc đang được máy khác ghi chỉ để kiểm tra dữ liệu.

Riêng ext4, tùy chọn `ro` vẫn có thể dẫn đến ghi khi replay journal. Tài liệu kernel nêu `ro,noload` để tránh việc đó, đồng thời cảnh báo bỏ replay sau lần tháo không sạch có thể để lại trạng thái không nhất quán. Tùy chọn này không cung cấp phối hợp cache giữa hai kernel và không biến dữ liệu đang thay đổi thành một ảnh chụp nhất quán. [Linux kernel: tùy chọn mount ext4](https://docs.kernel.org/admin-guide/ext4.html)

Muốn đọc phục vụ sao lưu hoặc phân tích, ưu tiên bản sao/snapshot tách biệt theo quy trình lưu trữ, có điểm nhất quán phù hợp với ứng dụng. Snapshot chụp được không đồng nghĩa dữ liệu ứng dụng đã nhất quán. Phải đối chiếu đúng thiết bị bản sao trước khi thao tác.

Không áp dụng `noload` của ext4 cho XFS. Tùy chọn phục hồi của từng hệ thống tệp có ý nghĩa riêng và không thay thế việc cô lập người ghi.

## 9. Nếu nghi đã có hai máy mount ghi

Mục tiêu đầu tiên là **ngừng cạnh tranh và bảo toàn khả năng khôi phục**, không cố làm cho cả hai cùng tiếp tục hoạt động.

1. Chặn các thao tác chuyển quyền tự động tiếp theo theo quy trình sự cố.
2. Người có thẩm quyền xác định, cô lập các nguồn ghi; tránh hành động riêng lẻ khiến một nút khác lại khởi động dịch vụ.
3. Lưu bằng chứng nhận diện thiết bị, trạng thái cụm, lịch sử mount và nhật ký lỗi trước khi chúng bị mất.
4. Sau khi đã kiểm soát người ghi, bảo toàn bản sao phục vụ khôi phục theo quy trình. Không sửa trực tiếp một cách thử-và-sai.
5. Đánh giá tính nhất quán hệ thống tệp và dữ liệu ứng dụng trên môi trường phù hợp; khôi phục từ bản sao lưu đã kiểm chứng khi cần.

Không chạy công cụ sửa hệ thống tệp trên volume còn được nút bất kỳ sử dụng. Tài liệu `e2fsck` cảnh báo việc chạy trên hệ thống tệp đang mount thường không an toàn; ngay cả trường hợp kiểm tra không ghi được cho phép thì kết quả trên hệ thống đang mount cũng không hợp lệ. [e2fsprogs: e2fsck](https://raw.githubusercontent.com/tytso/e2fsprogs/master/e2fsck/e2fsck.8.in)

Mount thành công sau sự cố không chứng minh dữ liệu nghiệp vụ đúng. Hệ thống tệp có thể truy cập được nhưng báo cáo vẫn thiếu, trùng hoặc sai nội dung. Cần kiểm tra cả lớp ứng dụng.

## 10. Checklist trước khi cho máy dự phòng sử dụng LUN

- [ ] Đã đối chiếu LUN/WWID và hệ thống tệp, không chỉ tên thiết bị.
- [ ] Đã xác định đây là chia sẻ khối hay chia sẻ tệp.
- [ ] ext4/XFS có đúng một chủ điều phối và không có đường tự mount cạnh tranh.
- [ ] Máy cũ đã nhả tài nguyên an toàn hoặc đã bị cô lập có xác nhận.
- [ ] Không có container, guest hoặc tiến trình khác còn sử dụng trực tiếp thiết bị.
- [ ] Tất cả đường lưu trữ liên quan đã được tính đến.
- [ ] Máy mới chỉ chạy ứng dụng sau khi xác minh đúng nguồn mount.
- [ ] Có kế hoạch đưa máy cũ trở lại mà không tự động giành quyền ghi.
- [ ] Có bằng chứng chuyển quyền và phương án kiểm tra/khôi phục dữ liệu.

**Quy tắc cần nhớ:** không suy từ “không thấy máy cũ” sang “máy cũ không còn ghi”. Với hệ thống tệp không hỗ trợ truy cập theo cụm, thiếu bằng chứng về quyền sở hữu là lý do dừng chuyển quyền, không phải lý do thử mount.
