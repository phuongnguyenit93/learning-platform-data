# Mount hệ thống từ live ISO và sửa cấu hình bằng chroot

## Mục tiêu bài học

Trong chương **Cứu hộ hệ thống** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn cách đưa cây thư mục của một bản Ubuntu đã cài vào môi trường live, sửa đúng một lỗi cấu hình rồi tháo các mount an toàn.

Sau bài học, bạn có thể:

- Phân biệt root filesystem của phiên live với root filesystem của hệ điều hành cần cứu.
- Xác định đúng phân vùng trước khi cho phép ghi.
- Giải thích vai trò của `chroot`, `/dev`, `/proc` và `/sys`.
- Sửa một UUID sai trong `/etc/fstab`, có bản sao và bước kiểm tra.
- Phân biệt “đã sửa được file” với “hệ điều hành đã khởi động và mount đúng”.

> **Phạm vi thực hành:** chỉ sử dụng máy ảo Ubuntu do bạn sở hữu hoặc được phép quản trị, có snapshot và dữ liệu giả lập. Không gắn ổ thật, raw-disk passthrough, thư mục chia sẻ hoặc volume của máy chủ vào VM. Bài không hướng dẫn vượt quyền truy cập, thay thông tin xác thực hay phá mã hóa.

## 1. Hai hệ thống cùng xuất hiện trong phiên cứu hộ

Live ISO cung cấp một Linux có thể hoạt động độc lập với bản Ubuntu trên đĩa ảo. Chọn chế độ dùng thử, chẳng hạn **Try Ubuntu**, thay vì cài đặt lại.

Khi phân vùng Ubuntu được mount tại `/mnt/rescue`, cần phân biệt:

| Đường dẫn trong terminal live | Thuộc hệ thống nào? |
|---|---|
| `/` | Root của môi trường live |
| `/etc/fstab` | Cấu hình của môi trường live |
| `/mnt/rescue` | Điểm đưa root filesystem đã cài vào cây thư mục live |
| `/mnt/rescue/etc/fstab` | File cấu hình trên đĩa ảo cần sửa |
| `/mnt/rescue/boot/efi` | Thư mục của bản đã cài; chưa chắc phân vùng EFI đã được mount |

Không suy ra rằng một thư mục đã có đúng nội dung chỉ vì nó tồn tại. Chẳng hạn, `/boot/efi` có thể là thư mục rỗng khi ESP chưa được mount.

GNU `chroot` đổi root dùng để tra cứu đường dẫn rồi chạy chương trình trong cây thư mục đó. Vì vậy, sau khi vào chroot, `/etc/fstab` trỏ tới file mà phiên live nhìn thấy tại `/mnt/rescue/etc/fstab`. Tham khảo [GNU Coreutils: chroot](https://www.gnu.org/software/coreutils/manual/html_node/chroot-invocation.html).

```text
Máy ảo đang chạy kernel từ live ISO
|
+-- /                         root của phiên live
|
+-- /mnt/rescue               root filesystem của Ubuntu đã cài
    +-- etc/fstab             file cần sửa
    +-- usr/bin/bash          chương trình của bản đã cài
    +-- dev, proc, sys        được chuẩn bị trước khi chroot

Sau chroot:
    /etc/fstab  --> file trên root filesystem đã cài
    /bin/bash   --> chương trình trong bản đã cài
```

### Chroot không phải một lần khởi động Ubuntu

Chroot không tự khởi động kernel, tạo VM hay thay toàn bộ môi trường hệ thống. Trong bài này, kernel và các tiến trình của phiên live vẫn đang hoạt động. `uname -r` trong chroot không chứng minh rằng kernel trên đĩa đã boot thành công.

Chroot cũng không phải ranh giới bảo mật để chạy chương trình không tin cậy. Nó chủ yếu thay cách phân giải đường dẫn; không cung cấp đầy đủ cơ chế cô lập. Xem [Linux man-pages: chroot(2)](https://man7.org/linux/man-pages/man2/chroot.2.html).

## 2. Chuẩn bị và các điểm phải dừng

Dùng Ubuntu 24.04 LTS làm môi trường mẫu, với ISO cùng kiến trúc CPU và ưu tiên cùng bản phát hành với hệ thống đã cài. Máy ảo mẫu có root ext4 thông thường, không mã hóa, không LVM, không RAID và không có `/usr` hoặc `/boot` tách riêng.

Trước khi thao tác:

1. Tạo snapshot hoặc bản sao đĩa ảo có thể quay lui.
2. Ghi lại bản Ubuntu, bố cục phân vùng và triệu chứng lỗi.
3. Tắt máy ảo trước khi gắn ISO. Ngắt mạng ảo cho bài thực hành này.
4. Khởi động vào phiên live, không chọn cài đặt hay định dạng.
5. Đóng trình quản lý file nếu nó tự mở các phân vùng trên đĩa ảo.
6. Xác nhận không có thiết bị hay dữ liệu thật từ máy chủ được chuyển vào VM.

**Dừng quy trình** nếu gặp một trong các trường hợp:

- Không phân biệt được ổ ảo cần cứu với thiết bị khác.
- Bố cục đĩa khác giả định của bài hoặc có UUID trùng do gắn thêm bản clone.
- Thiết bị báo lỗi I/O, filesystem bị hỏng hoặc tự chuyển sang chỉ đọc.
- Phân vùng có kiểu `crypto_LUKS`, `LVM2_member`, RAID hoặc Btrfs nhiều subvolume mà bạn chưa có sơ đồ tương ứng.
- Đĩa ảo còn đang được một VM khác sử dụng để ghi.

Không thử đoán thiết bị, format lại, đổi UUID hay chạy sửa filesystem để “làm cho mount được”. Lỗi cấu hình và lỗi lưu trữ cần hai hướng xử lý khác nhau.

## 3. Một tình huống thực hành: UUID sai trong fstab

### Đề bài

Một VM Ubuntu vốn khởi động bình thường chuyển vào chế độ emergency sau khi người quản trị sửa `/etc/fstab`. Log trước đó cho thấy hệ thống không tìm thấy filesystem dành cho `/srv/lab-data`.

Bố cục **giả lập đã được người chuẩn bị bài xác nhận**:

| Phân vùng trong VM mẫu | Filesystem | Vai trò |
|---|---|---|
| `/dev/vda1` | vfat | EFI System Partition, mount tại `/boot/efi` khi boot bình thường |
| `/dev/vda2` | ext4 | Root của Ubuntu, bao gồm `/etc`, `/usr` và `/boot` |
| `/dev/vda3` | ext4 | Dữ liệu thực hành, mount tại `/srv/lab-data` |

UUID thật của filesystem dữ liệu trong tình huống:

```text
43d7c2ce-a6c6-4a2e-8e8c-40b1292c6fe2
```

Dòng đang bị sai, chỉ khác ký tự cuối:

```fstab
UUID=43d7c2ce-a6c6-4a2e-8e8c-40b1292c6fe0 /srv/lab-data ext4 defaults 0 2
```

Nhiệm vụ là sửa đúng UUID của dòng này. Không đổi các dòng khác, không thêm `nofail` để che lỗi, không sửa bootloader và không nâng cấp gói.

> Tên `/dev/vda2`, `/dev/vda3` và UUID trên chỉ là dữ kiện của VM mẫu. Máy ảo của bạn có thể dùng `/dev/sdaN` hoặc `/dev/nvme0n1pN`. Phải xác nhận từ kết quả thực tế trước khi thay tên thiết bị trong bất kỳ lệnh mount nào. Không chép UUID giả lập vào hệ thống khác.

### Quy ước vị trí chạy lệnh

Các bước 4–6 chạy ở **terminal live**. Bước 7 chạy **bên trong chroot**. Bước 8 quay về **terminal live**. Bước 9 chỉ chạy sau khi đã **boot từ đĩa ảo**.

Thực hiện từng nhóm nhỏ và kiểm tra kết quả. Nếu một lệnh mount báo lỗi, dừng tại đó, không tiếp tục chạy cả khối còn lại.

## 4. Nhận diện phân vùng và kiểm tra chỉ đọc

### 4.1. Đối chiếu thiết bị

Trong terminal live:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
sudo blkid /dev/vda2 /dev/vda3
```

Cột `MOUNTPOINTS` giúp nhận biết phân vùng đã bị môi trường desktop tự mount hay chưa. `lsblk` trình bày quan hệ thiết bị; không nên chỉ dựa vào kích thước để kết luận phân vùng root. Xem [tài liệu lsblk của util-linux](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Với đúng VM mẫu, cần xác nhận:

- Hai phân vùng được chỉ định đều là ext4.
- UUID thật của `/dev/vda3` khớp dữ kiện đề bài và khác UUID đang bị gõ sai.
- Root filesystem và phân vùng dữ liệu chưa được mount ở vị trí khác. Nếu đã tự mount, tháo đúng mountpoint đó trước rồi kiểm tra lại.
- Không có phân vùng ngoài phạm vi bài thực hành.

### 4.2. Mount root để quan sát

Tạo một điểm mount riêng trong môi trường live:

```bash
sudo mkdir -p /mnt/rescue
sudo mount -t ext4 -o ro,noload /dev/vda2 /mnt/rescue
findmnt --mountpoint /mnt/rescue --output SOURCE,TARGET,FSTYPE,OPTIONS
sudo cat /mnt/rescue/etc/os-release
sudo cat /mnt/rescue/etc/fstab
```

Dùng `ro,noload` ở lượt quan sát ext4 để tránh nạp và phát lại journal. Chỉ `ro` chưa nhất thiết ngăn journal replay. Ngược lại, bỏ replay trên filesystem chưa tháo sạch có thể làm nội dung quan sát thiếu nhất quán. Đây là bước nhận diện của bài có filesystem khỏe, không phải kỹ thuật sửa dữ liệu hỏng. Xem [các tùy chọn journal của ext4](https://manpages.ubuntu.com/manpages/noble/man5/ext4.5.html).

Đối chiếu cả hệ điều hành trong `os-release`, cấu trúc thư mục và các dòng mount. Nếu thấy nhầm hệ thống, chưa có quyền ghi nên có thể tháo mount và điều tra lại.

Nếu chỉ sửa một file văn bản, có thể sửa qua đường dẫn `/mnt/rescue/...` mà không cần chroot. Bài này dùng chroot để thực hành đường dẫn và công cụ của bản Ubuntu đã cài, đồng thời kiểm tra cấu hình ngay trong cây thư mục đích.

## 5. Chuyển sang quyền ghi và dựng đúng cây thư mục

Sau khi xác nhận đúng root và không có dấu hiệu hỏng filesystem, thoát mọi thư mục nằm dưới `/mnt/rescue`, tháo lượt mount quan sát rồi mount lại bình thường:

```bash
cd /
sudo umount /mnt/rescue
sudo mount -t ext4 -o rw /dev/vda2 /mnt/rescue
sudo mount --make-rprivate /mnt/rescue
findmnt --mountpoint /mnt/rescue --output SOURCE,TARGET,FSTYPE,OPTIONS
```

Tháo rồi mount lại giúp không mang tùy chọn `noload` của lượt quan sát vào phiên ghi. Lượt mount bình thường có thể thực hiện journal recovery; nếu xuất hiện lỗi, dừng thay vì cố tiếp tục sửa cấu hình.

Trong VM mẫu:

- Không mount phân vùng dữ liệu: chỉ cần UUID của nó để sửa cấu hình.
- Không mount ESP: bài không thay đổi `/boot/efi` hay bootloader.
- Không mount riêng `/boot` hoặc `/usr`: hai thư mục này nằm trên root theo giả định.

Với một bố cục khác, cần dựng các filesystem cần thiết bên dưới `/mnt/rescue` theo đúng sơ đồ trước khi dùng công cụ liên quan. Ví dụ, cập nhật initramfs trong khi bỏ quên `/boot` riêng có thể ghi vào thư mục nằm bên dưới điểm mount thay vì filesystem boot thật. Không áp dụng nguyên khối lệnh của bài này cho bố cục đó.

## 6. Cấp các giao diện cần thiết cho phiên chroot

Các công cụ kiểm tra thiết bị cần nhiều hơn nội dung file trên đĩa:

| Đường dẫn | Vai trò trong phiên này |
|---|---|
| `/dev` | Truy cập node thiết bị của VM, gồm các phân vùng cần đối chiếu |
| `/dev/pts` | Hỗ trợ pseudo-terminal; được mang theo khi rbind `/dev` |
| `/proc` | Giao diện thông tin tiến trình và kernel đang chạy |
| `/sys` | Giao diện thiết bị của kernel live trong VM |
| `/run` | Không bind trong bài sửa fstab ngoại tuyến này |

Kiểm tra rằng đây đúng là một cây Ubuntu đầy đủ:

```bash
sudo test -d /mnt/rescue/dev
sudo test -d /mnt/rescue/proc
sudo test -d /mnt/rescue/sys
sudo test -x /mnt/rescue/bin/bash
```

Các lệnh `test` thành công thường không in gì. Nếu có mã thoát khác 0, dừng kiểm tra lại root; không tạo các thư mục để che việc mount sai.

Tiếp tục trong terminal live:

```bash
sudo mount --rbind /dev /mnt/rescue/dev
sudo mount --make-rslave /mnt/rescue/dev

sudo mount --rbind /sys /mnt/rescue/sys
sudo mount --make-rslave /mnt/rescue/sys

sudo mount -t proc proc /mnt/rescue/proc

findmnt --submounts --mountpoint /mnt/rescue --output TARGET,SOURCE,FSTYPE
```

`--rbind` mang theo cả submount; `--make-rslave` ngăn sự kiện mount/unmount truyền ngược từ nhánh cứu hộ sang nhánh nguồn. `--make-rprivate` ở bước trước tách propagation của mount root đích. Đây không phải cách cô lập quyền truy cập thiết bị. Xem [mount(8): bind mount và propagation](https://man7.org/linux/man-pages/man8/mount.8.html).

Bài này không cần DNS, Internet, APT hoặc Snap. Không ghi đè `/etc/resolv.conf`, không bind `/run` hay khởi động dịch vụ để chuẩn bị cho các thao tác không thuộc mục tiêu.

## 7. Vào chroot, sửa tối thiểu và kiểm tra

### 7.1. Mở shell của bản đã cài

Trong terminal live:

```bash
sudo chroot /mnt/rescue /bin/bash --noprofile --norc
```

Từ đây, các lệnh sau chạy **trong chroot**, không thêm tiền tố `/mnt/rescue`:

```bash
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PS1='(rescue-installed) \w# '
id -u
cat /etc/os-release
cat /etc/fstab
```

Kết quả `id -u` phải là `0`. Đối chiếu lại nội dung Ubuntu và đúng dòng đang bị sai. Prompt có nhãn rõ ràng giúp tránh nhầm terminal, nhưng chỉ là nhãn, không thay thế việc kiểm tra file.

### 7.2. Sao lưu trước khi sửa

```bash
backup="/etc/fstab.rescue-$(date +%Y%m%d-%H%M%S).bak"
cp -a -- /etc/fstab "$backup"
printf 'Ban sao truoc khi sua: %s\n' "$backup"
```

Ghi lại tên bản sao. Đây là bản sao của **cấu hình lỗi ngay trước lần sửa**, phục vụ hoàn tác thao tác mới; không phải bản cấu hình tốt đã được xác nhận. Snapshot VM là điểm quay lui độc lập.

Mở file bằng trình soạn thảo đã có trong bản Ubuntu, chẳng hạn:

```bash
nano /etc/fstab
```

Chỉ sửa dòng `/srv/lab-data` thành:

```fstab
UUID=43d7c2ce-a6c6-4a2e-8e8c-40b1292c6fe2 /srv/lab-data ext4 defaults 0 2
```

Giữ nguyên các dòng root, EFI, swap và các mount khác. Dòng trên gồm nguồn, điểm mount, kiểu filesystem, tùy chọn, trường dump và thứ tự kiểm tra filesystem. UUID ở đây là UUID **filesystem**, không phải PARTUUID. Xem [định dạng fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

Không xóa dòng dữ liệu chỉ để máy boot được: ứng dụng có thể ghi nhầm vào thư mục trống trên root nếu filesystem dự kiến không còn được mount.

### 7.3. Kiểm tra thay đổi

```bash
diff -u -- "$backup" /etc/fstab
blkid /dev/vda3
findmnt --verify --verbose --tab-file /etc/fstab
printf 'Ma thoat kiem tra: %s\n' "$?"
```

Đối chiếu:

- `diff` chỉ cho thấy UUID của đúng một dòng được sửa. Mã thoát 1 của `diff` có nghĩa là hai file khác nhau, phù hợp với lần sửa có chủ đích này.
- UUID ở dòng mới khớp kết quả `blkid` của phân vùng dữ liệu, không phải UUID của root hoặc ESP.
- `/srv/lab-data` là thư mục có sẵn trong hệ thống đích.
- `findmnt --verify` không báo lỗi về dòng dữ liệu và không xuất hiện lỗi chưa giải thích được ở dòng khác.

`findmnt --verify` kiểm tra khả năng phân tích và sử dụng bảng mount; nó không thực hiện một lần boot thử và không chứng minh mọi filesystem chắc chắn mount thành công. Xem [findmnt(8), tùy chọn verify](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Không dùng `mount -a` làm phép thử trong phiên này, vì đó là thao tác mount thật trên kernel đang chạy, không chỉ đọc cấu hình. Cũng không chạy `reboot`, `systemctl restart`, nâng cấp kernel, `grub-install` hoặc `update-initramfs` trong bài sửa UUID này.

Nếu sửa nhầm thêm nội dung, trong cùng shell có thể khôi phục bằng `cp -a -- "$backup" /etc/fstab`, kiểm tra lại rồi sửa đúng phạm vi. Khôi phục bản sao lỗi không đồng nghĩa đã giải quyết nguyên nhân ban đầu.

Khi kiểm tra hoàn tất:

```bash
sync
exit
```

## 8. Thoát và tháo mount theo thứ tự ngược

Bạn đã trở lại **terminal live**. Đóng các shell chroot khác nếu có, đóng trình quản lý file đang mở thư mục đích rồi chuyển thư mục làm việc ra ngoài:

```bash
cd /
findmnt --submounts --mountpoint /mnt/rescue --output TARGET,SOURCE,FSTYPE

sudo umount /mnt/rescue/proc
sudo umount --recursive /mnt/rescue/sys
sudo umount --recursive /mnt/rescue/dev
sudo umount /mnt/rescue

findmnt --mountpoint /mnt/rescue
```

Tháo mount con trước root; các nhánh được rbind cần tháo cả submount. Lệnh cuối không hiển thị mount đích khi đã tháo xong, thường trả mã 1 vì không có kết quả phù hợp.

Nếu gặp `target is busy`, dừng và tìm shell, trình soạn thảo hoặc cửa sổ đang giữ file/thư mục. Không thêm `--force` hay `--lazy` chỉ để bỏ qua lỗi. Filesystem có thể còn được sử dụng dù không còn hiện tại đường dẫn sau lazy unmount. Tham khảo [umount(8)](https://man7.org/linux/man-pages/man8/umount.8.html).

Nếu chỉ hoàn thành một phần bước chuẩn bị, chỉ tháo các mount thực sự đã tạo, dựa trên cây `findmnt`. Không dùng `umount -a`, không tháo các đường dẫn nguồn `/dev`, `/sys`, `/proc` của phiên live và không xóa cây thư mục còn bind mount.

Chỉ sau khi các mount đã tháo sạch, khởi động lại VM từ môi trường live và bỏ ISO khỏi thứ tự boot khi phù hợp.

## 9. Xác minh sau khi boot từ đĩa ảo

Trong Ubuntu đã cài, kiểm tra:

```bash
findmnt --mountpoint /
findmnt --mountpoint /srv/lab-data --output SOURCE,TARGET,FSTYPE,OPTIONS
lsblk -o NAME,FSTYPE,UUID,MOUNTPOINTS
systemctl --failed
```

Một lần cứu hộ đạt mục tiêu khi:

1. VM boot từ đĩa ảo, không còn dừng vì UUID dữ liệu sai.
2. `/srv/lab-data` là một mountpoint thật, không chỉ là thư mục có thể truy cập.
3. Filesystem đang mount có đúng UUID được xác nhận.
4. Không còn mount unit thất bại liên quan tới tình huống; lỗi không liên quan cần ghi nhận riêng.

Nếu vẫn lỗi, giữ nguyên bằng chứng và thu hẹp lại: UUID đã đúng nhưng thiết bị có xuất hiện không, filesystem có mount được không, hay lỗi khởi động thuộc thành phần khác? Không lặp lại ngẫu nhiên các lệnh sửa bootloader.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Kiểm tra trước | Hành động phù hợp trong phạm vi bài |
|---|---|---|
| Không thấy `etc/fstab` dưới điểm mount | Đúng root hay chỉ là phân vùng dữ liệu? | Dừng, đối chiếu sơ đồ và `lsblk` |
| `chroot: ... /bin/bash: No such file or directory` | Shell, symlink, dynamic loader và `/usr` có đủ không? | Kiểm tra root và các filesystem cần thiết, không chép bừa thư viện từ ISO |
| `Exec format error` | ISO và hệ thống đích có cùng kiến trúc không? | Dùng môi trường cứu hộ phù hợp |
| Sửa file báo `Read-only file system` | Mount còn `ro` hay kernel phát hiện lỗi? | Đối chiếu trạng thái; nếu lỗi lưu trữ, dừng nhánh sửa cấu hình |
| `blkid` trong chroot không thấy thiết bị | `/dev`, `/proc`, `/sys` đã chuẩn bị đúng chưa? | Quay lại terminal live kiểm tra các mount đã tạo |
| `findmnt --verify` còn báo UUID không tồn tại | Có gõ nhầm, nhầm filesystem hoặc nhầm PARTUUID không? | So từng ký tự với kết quả đọc từ thiết bị đã xác nhận |
| Unmount báo busy | Còn shell chroot, file mở hoặc submount? | Đóng tác nhân giữ tài nguyên và tháo lại đúng nhánh |

Lệnh sửa cấu hình thành công không tự sửa được binary thiếu, filesystem hỏng hoặc sai kiến trúc. Những tình huống đó cần chẩn đoán riêng, không mở rộng thao tác ghi chỉ vì đang có shell root.

## 11. Tự kiểm tra

### Câu hỏi

1. Trước chroot, file nào cần sửa: `/etc/fstab` hay `/mnt/rescue/etc/fstab`?
2. Vì sao không cần mount ESP trong tình huống này?
3. Vì sao chroot không chứng minh kernel trên đĩa hoạt động?
4. Bản sao tạo ngay trước khi sửa có phải bản cấu hình tốt không?
5. Vì sao không kết luận thành công chỉ dựa vào `findmnt --verify`?
6. Nếu unmount báo busy, nên làm gì trước khi khởi động lại?

### Gợi ý tự đối chiếu

1. Trong live, dùng đường dẫn dưới `/mnt/rescue`; bên trong chroot, dùng `/etc/fstab`.
2. Chỉ sửa cấu hình mount dữ liệu, không ghi nội dung EFI hoặc bootloader.
3. Chroot chạy chương trình từ cây thư mục đích nhưng vẫn dùng kernel live.
4. Không. Nó bảo toàn trạng thái trước thay đổi mới để có thể hoàn tác.
5. Cần boot thật và xác nhận đúng filesystem ở đúng mountpoint.
6. Thoát mọi chroot, chuyển thư mục ra ngoài, đóng file/cửa sổ liên quan và kiểm tra mount con.

## Kết luận

Một quy trình cứu hộ có kiểm soát đi theo chuỗi: **xác định đúng đĩa ảo → quan sát trước khi ghi → dựng đúng cây mount → sửa tối thiểu có bản sao → kiểm tra → thoát và tháo mount → xác minh sau boot**.

Trong bài thực hành này, kết quả cần đạt chỉ là sửa đúng UUID của filesystem dữ liệu. Không cần biến một lỗi cấu hình đơn lẻ thành lần cài lại Linux, sửa bootloader hay nâng cấp toàn bộ hệ thống.
