# Tạo và chỉnh sửa phân vùng bằng parted, fdisk hoặc công cụ đồ họa

Phân vùng xác định những khoảng địa chỉ trên một thiết bị lưu trữ. Tạo một phân vùng không tự tạo filesystem, còn mở rộng ranh giới phân vùng không tự làm filesystem bên trong lớn lên. Trước khi sử dụng parted, fdisk hoặc công cụ đồ họa, cần hiểu lớp nào đang thay đổi và thời điểm công cụ thực sự ghi xuống thiết bị.

Bài học hướng dẫn trên Ubuntu 24.04 LTS. Phần thực hành dùng **một image mới 2 GiB gắn qua loop**, hoàn toàn tách khỏi ổ hệ thống và chưa chứa filesystem. Bạn chọn một nhánh tạo phân vùng, sau đó đọc lại và chỉnh sửa đối tượng của bài. Các lệnh không được chuyển nguyên sang ổ SATA/NVMe đang chứa dữ liệu.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Lập kế hoạch Start, End, Size và vùng chưa phân bổ.
- Phân biệt tạo bảng phân vùng, tạo phân vùng và tạo filesystem.
- Tạo GPT với hai phân vùng bằng parted hoặc fdisk.
- Nhận biết bước chờ áp dụng và bước ghi trực tiếp của công cụ.
- Đổi tên GPT, mở rộng điểm cuối và xóa một phân vùng trống trong môi trường thực hành.
- Đối chiếu bảng trên thiết bị với trạng thái kernel đang thấy.
- Áp dụng cùng nguyên tắc khi dùng GParted.

Bài không format, mount hay tạo dữ liệu trong phân vùng. Nó cũng không thu nhỏ filesystem, di chuyển dữ liệu hoặc thay đổi partition của hệ điều hành đang chạy. Các tình huống có dữ liệu được giải thích để bạn biết khi nào cần quy trình riêng.

Trên ổ thật, tạo lại bảng hoặc sửa sai ranh giới có thể làm dữ liệu không truy cập được. Cần bản sao dữ liệu đã kiểm chứng và ánh xạ đúng ổ trước một tác vụ được giao. Bản sao bảng phân vùng chỉ lưu bố trí metadata, không thay cho sao lưu nội dung.

## 2. Phân biệt những thao tác có tên gần giống nhau

| Thao tác | Thay đổi chính | Không tự thực hiện |
|---|---|---|
| Tạo GPT/MBR | Tạo cấu trúc bảng mô tả phân vùng trên thiết bị. | Không giữ bố trí cũ như một phép chuyển đổi vô hại. |
| Tạo partition | Ghi một vùng Start–End và metadata của vùng đó. | Không tạo ext4/XFS chỉ vì đã chọn tên loại. |
| Đổi partition name | Đổi tên bản ghi GPT. | Không đổi nhãn filesystem hoặc mountpoint. |
| Đổi type/flag | Đổi cách bảng mô tả mục đích phân vùng. | Không cài bootloader hay tạo nội dung ESP/LVM/RAID. |
| Resize ranh giới | Đổi khoảng địa chỉ phân vùng. | Không bảo đảm filesystem đã khớp kích thước. |
| Move phân vùng | Thay vị trí bắt đầu, thường cần di chuyển dữ liệu. | Không tương đương chỉ sửa một số Start bằng tay. |
| Xóa partition | Bỏ bản ghi của phân vùng. | Không phải xóa an toàn mọi byte dữ liệu cũ. |

Trong parted, từ `mklabel` nói về disklabel, tức kiểu bảng phân vùng như gpt. Nó không phải lệnh đặt LABEL cho filesystem. Với GPT, tên được đặt qua `name` là PARTLABEL của partition, khác LABEL của nội dung bên trong.

Phần thực hành chọn GPT cho image mới. Không suy ra rằng phải đổi mọi đĩa hiện có sang GPT trước khi tạo thêm một partition. Nếu chỉ dùng vùng trống của một đĩa đang có bảng hợp lệ, không chạy mklabel lên cả đĩa.

## 3. Lập kế hoạch bằng tọa độ và đơn vị

### 3.1. Start và End là vị trí, Size là độ dài

Với sector đánh số từ 0 và End bao gồm sector cuối:

```text
Số sector = End - Start + 1
Số byte = Số sector × kích thước logical sector
```

Ví dụ Start=2048, End=1050623, logical sector=512 byte:

```text
1050623 - 2048 + 1 = 1048576 sector
1048576 × 512 = 536870912 byte = 512 MiB
```

Đừng nhập một kích thước mong muốn vào trường End nếu công cụ đang hỏi vị trí cuối. Ví dụ partition bắt đầu ở 513 MiB và muốn dài 1024 MiB thì ranh giới cuối nằm gần mốc 1537 MiB, không phải 1024 MiB.

### 3.2. Dùng đơn vị rõ ràng và đọc lại giá trị thực

```text
1 MiB = 1048576 byte
1 GiB = 1073741824 byte
2 GiB = 2147483648 byte
```

Parted coi đơn vị sector s và các đơn vị nhị phân như MiB/GiB là vị trí chính xác, khác các đơn vị thập phân có thể được xử lý với khoảng dung sai. Xem [tài liệu đơn vị của parted](https://man7.org/linux/man-pages/man8/parted.8.html).

Bài dùng sector chính xác để dễ đối chiếu phép tính. Điều đó chỉ đúng với loop được kiểm tra có logical sector 512 byte. Không mang nguyên các số sector sang thiết bị 4Kn hoặc topology khác.

### 3.3. Alignment và khoảng trống metadata

Với logical sector 512 byte, mốc 1 MiB tương ứng sector 2048. Các điểm bắt đầu của bài nằm trên ranh giới MiB. Công cụ còn có thể xét các giới hạn I/O của thiết bị; trên ổ thật cần theo topology thực tế thay vì quy tắc cylinder cũ.

GPT có metadata ở đầu và cuối thiết bị. Không yêu cầu một partition phủ từ sector 0 tới sector cuối của đĩa. Chừa chỗ cho metadata và kiểm tra vùng usable mà công cụ báo.

### 3.4. Sơ đồ ban đầu của bài

Image có 4194304 sector, mỗi sector 512 byte:

| Partition | Start sector | End sector | Độ dài | Vai trò trong bài |
|---|---:|---:|---:|---|
| 1 | 2048 | 1050623 | 512 MiB | Vùng trống để tập đổi tên/xóa. |
| 2 | 1050624 | 3147775 | 1024 MiB | Vùng trống để tập mở rộng điểm cuối. |
| Chưa phân bổ phía sau | Sau partition 2 tới vùng usable cuối | Theo GPT | Khoảng 511 MiB trước khi chỉnh | Dành cho bước mở rộng. |

Cả hai partition chưa có filesystem. Các tên lab-a và lab-b chỉ là tên GPT. Không bật esp, boot, lvm hay raid flag: bài đang luyện bố trí chung, chưa triển khai một hệ thống boot hoặc volume manager.

## 4. Biết lúc nào thay đổi được ghi

| Công cụ | Mô hình cần nhớ | Cách dừng khi chưa muốn ghi |
|---|---|---|
| parted | Lệnh thay đổi được thực hiện khi chạy; không có bước w chung để lưu sau cùng. | Chưa nhập lệnh thay đổi. Quit không hoàn tác các lệnh đã chạy. |
| fdisk tương tác | Thông thường chỉnh bảng trong bộ nhớ phiên, rồi ghi bằng w. | q thoát mà không ghi các chỉnh sửa đang chờ của phiên. |
| GParted | Nhiều thao tác partition được xếp vào hàng đợi rồi Apply. Một số thao tác, như tạo bảng mới, có hộp Apply riêng ghi ngay ở đó. | Undo/Clear chỉ loại thao tác còn chờ, không khôi phục mọi thay đổi đã áp dụng. |

Không coi mọi công cụ đồ họa có cùng cơ chế hoặc nút Undo luôn phục hồi dữ liệu. Đọc đúng hộp thoại và danh sách tác vụ trước bước ghi.

Không mở đồng thời parted, fdisk và GParted để cùng chỉnh một thiết bị. Mỗi công cụ có thể giữ góc nhìn khác về bảng; dùng lần lượt, đóng công cụ trước khi công cụ khác ghi.

## 5. Chuẩn bị image và loop riêng cho bài

### 5.1. Điều kiện môi trường

Dùng một VM Ubuntu có quyền sudo là phù hợp. Cần các công cụ đã có hoặc được chuẩn bị trong môi trường: mktemp, truncate, losetup, blockdev, lsblk, parted, fdisk, partprobe và udevadm. Nhánh đồ họa cần thêm GParted cùng phiên giao diện được quản lý phù hợp.

Nếu thiếu công cụ hoặc container không cho tạo loop, dừng phần thay đổi và dùng VM đủ điều kiện. Không chuyển sang chọn một ổ thật chỉ để tránh giới hạn môi trường.

Kiểm tra:

```bash
command -v parted fdisk losetup blockdev partprobe udevadm
parted --version
fdisk --version
df -h /var/tmp
```

Chạy lệnh trong một phiên Bash xuyên suốt. Các biến không tự tồn tại ở terminal mới; nếu mất phiên, phải khôi phục đường dẫn và kiểm chứng ánh xạ lại, không đoán số loop.

### 5.2. Tạo thư mục mới và image chưa có dữ liệu

```bash
labdir=$(mktemp -d /var/tmp/ubuntu-partition-lab.XXXXXX)
printf 'Thư mục bài: %s\n' "$labdir"
```

Chỉ tiếp tục khi lệnh thành công và đã tạo một thư mục riêng thật. Sau đó:

```bash
image="$labdir/disk.img"
truncate --size=2GiB "$image"
stat -c '%n %s bytes' "$image"
```

Kích thước logic cần là 2147483648 byte. truncate có thể tạo sparse file: kích thước logic không buộc bằng dung lượng đang chiếm trên filesystem. Nó không dự trữ chắc toàn bộ dung lượng cho các lần ghi sau. Xem [tài liệu truncate](https://manpages.debian.org/bookworm/coreutils/truncate.1.en.html).

Không chạy truncate lại lên một image đã chứa dữ liệu để “khởi tạo lại”. Đặc biệt không thay image bằng một node /dev. Thư mục mới giúp tách file bài này khỏi file có sẵn.

### 5.3. Gắn vào một loop chưa dùng

```bash
labdisk=$(sudo losetup --find --show --nooverlap --partscan "$image")
printf 'Loop được gán: %s\n' "$labdisk"
sudo losetup --list --output NAME,BACK-FILE,SIZELIMIT,OFFSET "$labdisk"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$labdisk"
```

Tên có thể là /dev/loop7 hoặc số khác. Không tự thay bằng /dev/loop0: Ubuntu có thể đang dùng các loop cho Snap hoặc tác vụ khác.

Losetup liên kết node loop với file nền; --partscan yêu cầu quét bảng lúc tạo ánh xạ và --nooverlap tránh tạo thêm ánh xạ độc lập cho cùng file theo cơ chế công cụ. Xem [tài liệu losetup](https://man7.org/linux/man-pages/man8/losetup.8.html).

Đối chiếu BACK-FILE đúng image vừa tạo, OFFSET=0, không có giới hạn kích thước bất ngờ, TYPE=loop và dung lượng 2 GiB. Ban đầu không có partition con, filesystem hoặc mount. Nếu không đúng, chưa sửa bảng.

### 5.4. Thêm kiểm tra đích cho các lệnh thay đổi

Định nghĩa trong chính Bash đang giữ các biến:

```bash
lab_target_ok() {
  local lab_backing lab_bytes lab_sector
  if [[ -z "${labdisk:-}" || -z "${image:-}" ]]; then
    printf 'Thiếu biến đích của bài.\n' >&2
    return 1
  fi
  if [[ ! "$labdisk" =~ ^/dev/loop[0-9]+$ || ! -b "$labdisk" ]]; then
    printf 'Đích không phải loop hợp lệ của bài.\n' >&2
    return 1
  fi
  lab_backing=$(sudo losetup --list --noheadings --raw --output BACK-FILE "$labdisk") || return 1
  lab_bytes=$(sudo blockdev --getsize64 "$labdisk") || return 1
  lab_sector=$(sudo blockdev --getss "$labdisk") || return 1
  if [[ "$lab_backing" != "$image" || "$lab_bytes" != 2147483648 || "$lab_sector" != 512 ]]; then
    printf 'Ánh xạ, dung lượng hoặc sector không đúng kế hoạch.\n' >&2
    return 1
  fi
}
lab_target_ok
```

Hàm chỉ trả thành công nếu các kiểm tra nhận diện của bài đạt. Đọc báo cáo losetup/lsblk ở bước trước vẫn bắt buộc; hàm chưa xác minh mọi cách thiết bị có thể đang được sử dụng.

Các tùy chọn getsize64 và getss của blockdev lần lượt đọc số byte và logical sector size; xem [tài liệu blockdev](https://man7.org/linux/man-pages/man8/blockdev.8.html). Lệnh ghi bên dưới có tiền tố `lab_target_ok &&` để không chạy khi kiểm tra đích thất bại.

## 6. Nhánh A — Tạo hai phân vùng bằng parted

Chỉ làm nhánh này trên loop mới chưa có bảng của bài. Nếu đã làm nhánh fdisk hoặc GParted, bỏ qua phần tạo lại bảng và chuyển sang bước đọc/xác minh.

### 6.1. Đọc trạng thái ban đầu

```bash
lab_target_ok && sudo parted "$labdisk" unit s print
```

Image trắng có thể báo chưa có disk label hợp lệ. Đây là kết quả phù hợp ở bước này; nó không phải tín hiệu cần chạy lệnh sửa trên một ổ thật khác.

Sau khi đã xác nhận đúng image trắng, tạo GPT:

```bash
lab_target_ok && sudo parted --script "$labdisk" mklabel gpt
```

Đây là lệnh ghi. `--script` không phải dry-run và không tạo vùng chờ để bấm Save. Không thêm `--fix` nhằm tự đồng ý với cảnh báo chưa hiểu.

Đọc lại:

```bash
sudo parted "$labdisk" unit s print free
```

Cần thấy Partition Table: gpt và vùng chưa phân bổ trong phần usable của loop. Nếu xuất hiện dữ liệu hoặc bố trí khác kế hoạch, dừng trước lệnh tiếp theo.

### 6.2. Tạo partition 1 và partition 2

```bash
lab_target_ok && sudo parted --script --align optimal "$labdisk" mkpart lab-a ext4 2048s 1050623s
```

Đọc lại bảng, xác nhận dòng 1 đúng Start/End:

```bash
sudo parted "$labdisk" unit s print free
```

Sau đó:

```bash
lab_target_ok && sudo parted --script --align optimal "$labdisk" mkpart lab-b ext4 1050624s 3147775s
```

Ở GPT, lab-a/lab-b là tên partition. Tham số ext4 cung cấp gợi ý loại partition phù hợp; lệnh mkpart không chạy mkfs.ext4 và không tạo filesystem ext4.

Vì chưa format, cột filesystem có thể trống sau khi tạo thành công. Đừng chạy thêm lệnh format chỉ để cột đó hiện ext4. Các thao tác partition và filesystem là những bước riêng.

### 6.3. Đối chiếu tọa độ và alignment

```bash
sudo parted "$labdisk" unit s print free
sudo parted "$labdisk" align-check optimal 1
sudo parted "$labdisk" align-check optimal 2
```

Ghi kết quả thật. Một loop image không đại diện đầy đủ topology I/O của SSD hoặc RAID thật; kết quả alignment của nó chỉ kiểm chứng bố trí trong môi trường bài.

Nếu công cụ báo không thể đáp ứng vị trí hoặc alignment, không tự chọn Ignore. Kiểm tra logical sector, dung lượng và các số đã nhập. Dùng print theo sector giúp phát hiện sai lệch mà bảng MiB làm tròn có thể che đi.

### 6.4. Đóng parted không hoàn tác

Các lệnh trên chạy từ shell và đã ghi từng bước. Nếu vào parted tương tác, `quit` chỉ thoát; nó không tương đương q của fdisk để bỏ toàn bộ chỉnh sửa chưa lưu.

Do đó, hãy in lại sau mỗi thay đổi. Nếu cần hủy một lượt thực hành đã làm sai trên image trắng, cách đơn giản là đóng công cụ, tháo đúng loop khi hết sử dụng và tạo một môi trường bài mới. Không biến việc thử lại thành lệnh mklabel trên một đích chưa xác nhận.

## 7. Nhánh B — Tạo bố trí tương tự bằng fdisk

Chọn nhánh này thay nhánh A trên một image/loop mới. fdisk hiện đại hỗ trợ GPT; nó không chỉ dành cho bảng MBR cũ.

### 7.1. Mở đúng đích và đọc trợ giúp

```bash
lab_target_ok && sudo fdisk --lock=yes "$labdisk"
```

Trong phiên tương tác:

| Lệnh | Vai trò |
|---|---|
| m | Hiện trợ giúp của phiên bản đang chạy. |
| p | In bảng trong trạng thái đang biên tập. |
| g | Tạo một bảng GPT mới trong phiên. |
| n | Thêm partition. |
| d | Bỏ một partition khỏi bảng đang biên tập. |
| t | Đổi loại partition, không format nội dung. |
| v | Kiểm tra tính nhất quán theo khả năng công cụ. |
| w | Ghi bảng rồi thoát. |
| q | Thoát, không ghi các chỉnh sửa đang chờ của phiên. |

Đọc prompt thật vì cách hỏi có thể khác khi các số mặc định đã được chọn tự động. Không dán một luồng phím cố định vào thiết bị chưa biết trạng thái.

fdisk hỗ trợ GPT/MBR và thường đề xuất vị trí có xét topology; lệnh dùng ký hiệu +size cho độ dài tương đối ở prompt cuối. Xem [tài liệu fdisk](https://man7.org/linux/man-pages/man8/fdisk.8.html).

### 7.2. Thêm hai partition theo kế hoạch

Trong image trắng của bài:

1. Nhập `g` để chọn bảng GPT mới.
2. Nhập `n` để thêm partition 1.
3. Nếu được hỏi số partition, chọn 1.
4. Ở First sector, nhập 2048.
5. Ở Last sector, nhập `+512M`.
6. Nhập `n` để thêm partition 2.
7. Nếu được hỏi số partition, chọn 2.
8. Ở First sector, nhập 1050624.
9. Ở Last sector, nhập `+1G`.
10. Nhập `p`, rồi `v` để xem lại.

Trong cú pháp fdisk của bài, +512M và +1G biểu diễn độ dài nhị phân tương ứng 512 MiB và 1 GiB. Không viết riêng 512 ở prompt Last sector rồi cho rằng đó là 512 MiB.

Bảng đang biên tập cần có:

```text
Partition 1: Start 2048,    End 1050623, Size 512 MiB
Partition 2: Start 1050624, End 3147775, Size 1 GiB
```

Tên GPT có thể chưa là lab-a/lab-b nếu chưa đặt; điều đó không ảnh hưởng kiểm chứng ranh giới ở nhánh này. Đổi tên có thể thực hành chung bằng parted sau khi thoát fdisk.

Trên image mới, cảnh báo phát hiện filesystem hoặc chữ ký cũ là điều không chờ đợi. Nếu có, chưa đồng ý xóa signature; kiểm tra lại bạn có thật đang ở image mới đúng đích hay không.

### 7.3. Quyết định ghi hoặc bỏ phiên

Nếu bảng chưa đúng, nhập q để bỏ các chỉnh sửa của phiên này. Nếu đã đối chiếu đúng và muốn hoàn tất nhánh, nhập w.

Sau khi w đã ghi, q ở một phiên sau không khôi phục bảng trước đó. Cũng không coi v thành công là chứng nhận dữ liệu được bảo toàn; v kiểm tra bảng, không kiểm tra nội dung filesystem chưa được tạo.

Đọc mọi cảnh báo sau w, nhất là thông báo kernel chưa nạp lại bảng. Bảng trên thiết bị có thể đã đổi ngay cả khi một bước cập nhật trạng thái hệ điều hành thất bại. Chưa chạy lại g hoặc w theo phản xạ.

## 8. Xác minh sau khi một nhánh đã ghi thành công

### 8.1. Đối chiếu bảng trên thiết bị với kernel

```bash
sudo fdisk --list "$labdisk"
sudo parted "$labdisk" unit s print free
lsblk -o NAME,PATH,TYPE,SIZE,START,FSTYPE,PARTLABEL,PARTUUID,MOUNTPOINTS "$labdisk"
```

Cần thấy hai partition theo sơ đồ. Cột FSTYPE trống là kết quả mong đợi vì chưa tạo filesystem. PARTUUID có thể có do GPT, nhưng UUID filesystem chưa có trong bài.

Nếu kernel chưa thấy node partition con dù bảng đã đúng trên image và loop không được sử dụng:

```bash
lab_target_ok && sudo partprobe "$labdisk"
sudo udevadm settle --timeout=10
```

partprobe báo cho kernel về thay đổi bảng phân vùng; nó không tạo filesystem, không sao lưu bảng và không tự xác nhận dữ liệu bên trong. Xem [tài liệu partprobe](https://man7.org/linux/man-pages/man8/partprobe.8.html).

Đọc lại lsblk sau đó. Nếu partprobe báo busy hoặc không cập nhật được, dừng việc ghi tiếp. Xác định tiến trình/công cụ đang giữ loop và quan hệ sử dụng thay vì ép bỏ kiểm tra. Trong môi trường bài, đóng ứng dụng đồ họa đang mở đích trước khi tiếp tục.

### 8.2. Kiểm tra node con theo tên thực

Với loop, tên partition thường là `/dev/loopNp1` và `/dev/loopNp2`. Không nối đơn giản chữ số 1 vào mọi tên đĩa:

```bash
part1="${labdisk}p1"
part2="${labdisk}p2"
ls -l -- "$part1" "$part2"
```

Cách ghép này chỉ dùng cho họ loop của bài đã xác nhận. Trên sda, cách đặt tên là sda1; NVMe có hậu tố p. Dùng PATH từ lsblk khi chuyển sang trường hợp khác.

### 8.3. Lưu bố trí trước khi chỉnh tiếp

Trên image vừa tạo đúng bố trí, lưu bảng dạng văn bản:

```bash
sudo sfdisk --dump "$labdisk" > "$labdir/before-edit.sfdisk"
cat "$labdir/before-edit.sfdisk"
```

Đọc tệp để xác nhận lệnh thành công, có đúng label và hai partition. Đây là bản mô tả để so sánh Start, Size, type và định danh; không chứa toàn bộ nội dung partition. sfdisk có cơ chế dump bố trí, được mô tả trong [tài liệu sfdisk](https://man7.org/linux/man-pages/man8/sfdisk.8.html).

Không thêm lệnh nhập lại dump như một cách Undo chung. Khôi phục bảng trên một thiết bị đã có nội dung hoặc ranh giới thay đổi cần đánh giá trạng thái thật và dữ liệu đã bị ghi sau đó.

## 9. Chỉnh sửa hai partition chưa có filesystem

Chỉ thực hiện nếu đúng loop của bài, không có mount, swap, volume phụ thuộc hoặc ứng dụng đang sử dụng các partition. Trong bài mới tạo, các partition chưa được format nên không cần unmount; vẫn đọc lsblk và swapon --show để xác nhận phạm vi không bị thay đổi.

### 9.1. Đặt hoặc đổi tên GPT

```bash
lab_target_ok && sudo parted --script "$labdisk" name 1 lab-a
lab_target_ok && sudo parted --script "$labdisk" name 2 lab-b
```

Đọc lại tên:

```bash
sudo parted "$labdisk" unit s print
```

Đây là tên bản ghi GPT. Nó không tạo filesystem label, không đổi PARTUUID theo mục đích lệnh và không mount nội dung vào thư mục có cùng tên.

### 9.2. Mở rộng điểm cuối partition 2 vào vùng liền sau

Kế hoạch mới giữ Start=1050624, đổi End từ 3147775 sang 4192255. Độ dài mới là:

```text
4192255 - 1050624 + 1 = 3141632 sector
3141632 × 512 byte = 1534 MiB
```

Có khoảng chưa phân bổ liền ngay sau partition 2 và trước phần metadata cuối. Sau khi xem print free:

```bash
lab_target_ok && sudo parted --script "$labdisk" resizepart 2 4192255s
```

Tham số sau số 2 là tọa độ End mới, không phải kích thước 4192255 sector. Start phải giữ nguyên. Kiểm tra:

```bash
sudo parted "$labdisk" unit s print free
lab_target_ok && sudo partprobe "$labdisk"
sudo udevadm settle --timeout=10
lsblk --bytes -o NAME,PATH,TYPE,SIZE,FSTYPE,PARTLABEL "$labdisk"
```

Partition 2 cần có 1608515584 byte, tương đương 1534 MiB. Image vẫn 2 GiB; bước này dùng phần chưa phân bổ sẵn bên trong image, không tăng kích thước file nền.

### 9.3. Xóa riêng partition 1 trống

Đây là bài tập tùy chọn sau khi đã ghi lại bảng và xác nhận partition 1 không có dữ liệu của người học. In bảng và kiểm tra đúng số trước:

```bash
sudo parted "$labdisk" unit s print
```

Nếu đúng đối tượng của bài:

```bash
lab_target_ok && sudo parted --script "$labdisk" rm 1
```

Đọc lại và đồng bộ kernel như trên. Partition 2 còn nguyên Start/End; vùng trước nó trở thành chưa phân bổ. Bạn không thể mở rộng partition 2 về phía trước bằng resizepart, vì lệnh đó chỉ thay End.

Xóa bản ghi không phải xóa an toàn nội dung. Trên một ổ có dữ liệu, thao tác này có thể làm dữ liệu mất khả năng truy cập dù một số byte vẫn còn. Không dùng kết luận “chưa xóa mọi byte” làm lý do coi xóa partition là thao tác dễ hoàn tác.

## 10. Nhánh C — Thực hiện bằng GParted

Đây là nhánh tạo thay cho A hoặc B trên một loop mới. Nếu image đã có các partition của bài, chỉ mở để quan sát; không tạo lại bảng. Đóng mọi phiên fdisk/parted đang biên tập trước khi dùng giao diện.

### 10.1. Giới hạn đúng thiết bị đang mở

Trong terminal giữ các biến của bài:

```bash
lab_target_ok && gparted "$labdisk"
```

Dùng cơ chế xác thực quản trị mà bản Ubuntu và phiên đồ họa cung cấp. Nếu không mở được ứng dụng với quyền phù hợp, giữ nguyên trạng thái và dùng một nhánh dòng lệnh, chưa đổi chính sách truy cập phiên đồ họa.

Trong GParted, xem Device Information và đối chiếu node loop, dung lượng 2 GiB với losetup ở terminal. Không chỉ nhìn vị trí của thiết bị trong hộp chọn. Tên loop của Ubuntu có thể bao gồm những đối tượng không thuộc bài.

### 10.2. Tạo bảng và hai vùng chưa format

Trên image mới:

1. Chọn Device → Create Partition Table, chọn gpt.
2. Đọc đúng node trong hộp thoại rồi Apply bảng mới.
3. Chọn vùng unallocated, tạo partition đầu với Free Space Preceding=1 MiB, New Size=512 MiB, alignment MiB.
4. Đặt Partition name=lab-a và File system=unformatted.
5. Thêm một partition tiếp theo dài 1024 MiB trong vùng trống liền sau, tên lab-b, cũng unformatted.
6. Đọc Pending Operations: chỉ có hai partition trống trên loop của bài.
7. Apply các thao tác đang chờ, đọc kết quả rồi đóng hộp tiến trình.

Trong GParted, unformatted tạo partition mà không ghi một filesystem. Tạo bảng mới có Apply ngay trong hộp riêng; còn nhiều thao tác partition được xếp hàng. Các chức năng này được mô tả trong [GParted Manual](https://gparted.org/display-doc.php?name=help-manual).

Không chọn cleared: đó là một yêu cầu khác có thể xóa chữ ký nội dung. Cũng không chọn ext4 như một bước mặc định ở GUI, vì nó có thể yêu cầu tạo filesystem thật, khác ví dụ mkpart có tham số ext4 ở parted.

Đối chiếu sector bằng công cụ đọc ở mục 8 sau khi GUI hoàn tất. Nếu GUI làm tròn ranh giới theo giao diện và bảng thực khác dự kiến, ghi số thật, chưa chạy lệnh chỉnh bằng các số giả định ở mục 9.

### 10.3. Sửa một thao tác đang chờ và sửa một thao tác đã áp dụng

Khi một yêu cầu mới còn trong Pending Operations, có thể Undo Last Operation hoặc Clear All Operations để bỏ yêu cầu chưa chạy. Làm một lần thử thêm một partition rồi Undo trước Apply giúp quan sát cơ chế này mà không ghi thêm bảng.

Khi Apply đã hoàn tất, Undo hàng đợi không khôi phục trạng thái cũ. Muốn sửa tiếp phải lập một thao tác mới và xét nội dung hiện tại. Nếu quá trình chạy bị lỗi, giữ Details và kiểm tra thực tế; một số bước trước có thể đã được thực hiện.

Không Force Cancel hoặc tắt máy như cách bỏ một thao tác đang di chuyển dữ liệu. GParted có quy trình hủy/hoàn tác nội bộ theo khả năng thao tác; can thiệp cưỡng bức có thể làm dữ liệu thiếu nhất quán. Với image trống của bài, cách học là giữ thao tác nhỏ và đọc kết quả từng bước.

### 10.4. Resize trong GUI: kiểm tra có move hay không

Nếu dùng Resize/Move để tăng partition 2:

- Giữ nguyên phần Free Space Preceding để không chuyển Start.
- Chỉ tăng phía cuối vào vùng unallocated liền sau.
- Đọc bản tóm tắt thao tác để phân biệt resize với move.
- Xác nhận đây là partition trống của bài trước Apply.

Không kéo phần giữa của hình partition theo thói quen nếu mục tiêu chỉ là tăng End. Với partition có dữ liệu, thao tác move có thể phải sao chép rất nhiều dữ liệu và cần điều kiện phục hồi riêng.

Không chạy GParted và lệnh resizepart đồng thời trên cùng loop. Chọn một công cụ cho bước sửa, đóng nó rồi dùng công cụ khác để đọc đối chiếu.

## 11. Nếu bên trong đã có filesystem hoặc volume

Các lệnh resize của bài được minh họa trên partition trống. Với dữ liệu thật, phải lập kế hoạch theo mọi lớp bên trong trước khi đổi ranh giới.

### 11.1. Mở rộng partition chưa phải mở rộng filesystem

Một chuỗi khái quát khi filesystem nằm trực tiếp trong partition:

```text
Xác nhận vùng liền sau đủ chỗ
            |
Mở rộng End của partition, giữ Start
            |
Kernel nhận được kích thước mới
            |
Dùng công cụ phù hợp để mở rộng filesystem
            |
Kiểm tra mount, dữ liệu và dung lượng ứng dụng thấy
```

Nếu có LUKS, LVM hoặc RAID ở giữa, còn có bước cập nhật kích thước của lớp đó theo bố trí thật. Không bỏ qua chúng bằng cách chạy resize2fs trực tiếp lên một partition LVM2_member.

Parted resizepart chỉ thay vị trí cuối của partition, không resize filesystem. Trình tự grow và shrink cần được tách rõ; xem [hướng dẫn GNU Parted về resizepart](https://www.gnu.org/software/parted/manual/parted.pdf#page=13).

Trong bài chưa có filesystem nên df không thể hiện thêm dung lượng sử dụng bên trong partition 2 sau khi tăng End. Điều đó bình thường. Không tạo filesystem mới lên dữ liệu đang có để “nhận phần dung lượng mới”.

### 11.2. Thu nhỏ cần xét phần bên trong trước

Với một filesystem hỗ trợ thu nhỏ, điều kiện khái quát là:

```text
Kiểm chứng dữ liệu và khả năng phục hồi
            |
Chuẩn bị trạng thái offline/điều kiện của filesystem
            |
Thu nhỏ nội dung/filesystem theo công cụ hỗ trợ
            |
Xác nhận kích thước thật và giới hạn an toàn
            |
Thu nhỏ lớp chứa bên ngoài theo đúng bố trí
```

Không cắt End trước chỉ vì df báo nhiều chỗ trống. Các block dữ liệu hoặc metadata vẫn có thể nằm ở vùng cuối. Dung lượng “đã dùng” không cho biết mọi block đang nằm ở đâu.

Khả năng thu nhỏ phụ thuộc filesystem và phiên bản công cụ. Với ext2/3/4, resize2fs có các điều kiện riêng và không chỉnh bảng partition; xem [tài liệu resize2fs](https://man7.org/linux/man-pages/man8/resize2fs.8.html). Với XFS, xfs_growfs là công cụ mở rộng filesystem đang mount, không phải một lệnh thu nhỏ partition chung; xem [tài liệu xfs_growfs](https://manpages.debian.org/bookworm/xfsprogs/xfs_growfs.8.en.html).

Bài không đưa ra một chuỗi shrink áp dụng chung cho mọi ext4/XFS/LUKS/LVM. Nếu công cụ không hỗ trợ loại thay đổi đang cần, phương án có thể là tạo đích mới rồi di chuyển dữ liệu bằng quy trình phù hợp, thay vì ép sửa ranh giới.

### 11.3. Thay Start khác với chỉ tăng End

Tăng End trong vùng trống liền sau có thể giữ mọi offset dữ liệu hiện có. Thay Start làm vị trí dữ liệu tương đối với đầu partition thay đổi.

Chỉ sửa Start trong bảng không tự chuyển các block filesystem. Kể cả xóa rồi tạo lại partition “cùng kích thước”, Start sai cũng có thể làm nội dung không truy cập được. Không dùng cách đó như bài resize nhập môn trên dữ liệu thật.

Nếu vùng trống nằm trước partition, giữa hai partition khác hoặc không liền kề, chưa có cơ sở để tăng End đơn giản. Cần một thiết kế khác; không di chuyển partition hệ điều hành vì chỉ thấy một khoảng unallocated trên hình.

### 11.4. Thiết bị đang dùng có nhiều dấu hiệu hơn mountpoint

Trước thay đổi một ổ thật, phải xem các partition và lớp con có đang là:

- Filesystem đang mount.
- Swap đang hoạt động.
- Thành viên LVM/RAID hoặc lớp mã hóa.
- Backing device của volume hay ứng dụng.
- Nguồn hệ điều hành hoặc boot.

Không có mountpoint trên một dòng lsblk chưa chứng minh đối tượng không dùng. Nếu việc thay đổi đòi hỏi offline, cần môi trường bảo trì phù hợp và kế hoạch truy cập lại. Không unmount root hoặc tắt swap đang quan trọng chỉ để làm công cụ hết báo busy.

## 12. Bảng trên thiết bị và góc nhìn kernel có thể khác nhau

Một công cụ đã ghi GPT vào image nhưng kernel chưa cập nhật partition nodes là hai trạng thái có thể cùng tồn tại. Không tự kết luận “lệnh chưa ghi gì” chỉ vì lsblk vẫn còn kích thước cũ.

| Nguồn kiểm tra | Chủ yếu dùng để đọc |
|---|---|
| parted print / fdisk --list | Bố trí trong bảng phân vùng trên đối tượng đích. |
| lsblk / node partition | Đối tượng và kích thước kernel đang biểu diễn. |
| Công cụ filesystem, findmnt, df | Nội dung và trạng thái filesystem ở lớp tương ứng. |

Khi các nguồn chưa khớp:

1. Giữ nguyên thông báo lỗi của lần ghi.
2. Xác nhận cùng một node, cùng image và cùng logical sector size.
3. Kiểm tra đối tượng có đang được dùng hay không.
4. Chỉ yêu cầu kernel nhận lại bảng trên đích đã xác nhận khi phù hợp.
5. Đọc lại trước khi chạy bất kỳ bước tạo filesystem hoặc sử dụng partition.

Một thông báo yêu cầu reboot trên ổ đang dùng không có nghĩa phải reboot ngay. Lập lịch và phương án phục hồi theo nhiệm vụ. Riêng loop trống của bài có thể đóng các công cụ và tháo/gắn lại có kiểm soát sau khi không còn sử dụng, nhưng phải lấy lại tên loop mới và kiểm tra ánh xạ từ đầu.

## 13. Kết thúc môi trường thực hành

### 13.1. Ghi trạng thái cuối

```bash
sudo parted "$labdisk" unit s print free
sudo fdisk --list "$labdisk"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,PARTLABEL,MOUNTPOINTS "$labdisk"
```

Ghi rõ đã làm nhánh nào và có làm bước xóa partition 1 hay không. Hai kết quả cuối khác nhau đều có thể hợp lệ nếu đúng phần thực hành được chọn.

Giữ image và before-edit.sfdisk nếu muốn so sánh sau. Bảng dump là mẫu trước chỉnh, còn image hiện chứa trạng thái sau chỉnh; đừng gọi cả hai là cùng một bản sao thời điểm.

### 13.2. Tháo riêng loop khi hết sử dụng

Đóng GParted/fdisk/parted, xác nhận không có mount, swap hay ứng dụng dùng partition của bài. Sau đó:

```bash
lab_target_ok && sudo losetup --detach "$labdisk"
sudo udevadm settle --timeout=10
sudo losetup --associated "$image"
```

Không dùng --detach-all. Các loop khác có thể thuộc Snap hoặc người dùng khác.

Không còn kết quả associated là một dấu hiệu ánh xạ đã được gỡ; nếu vẫn còn, kiểm tra trạng thái sử dụng thay vì xóa file nền ngay. Losetup có cơ chế tháo trì hoãn khi còn đối tượng được dùng, nên một lệnh detach trả về chưa thay thế việc xác nhận kết thúc.

Sau khi tháo, tên /dev/loopN có thể được cấp cho tác vụ khác. Không tiếp tục chạy lệnh partition bằng biến labdisk cũ. Muốn mở lại image, tạo ánh xạ mới, nhận tên mới và xác minh lại.

Các tệp bài có thể giữ để học tiếp. Bài không yêu cầu xóa thư mục hoặc image tự động; chỉ loại chúng khi bạn đã kiểm tra đúng đường dẫn và không còn cần bản ghi.

## 14. Các vướng mắc thường gặp

| Hiện tượng | Cách kiểm tra và xử lý trong phạm vi bài |
|---|---|
| Không tạo được loop trong container | Xác nhận quyền và hỗ trợ môi trường; dùng VM đủ điều kiện, chưa thay bằng ổ thật. |
| Kích thước image không đúng 2 GiB | Đọc stat và ánh xạ; chưa chạy các số sector của bài khi dung lượng khác. |
| BACK-FILE không đúng image | Dừng thao tác ghi; xác định lại biến và loop, không sửa bảng trên node đó. |
| parted báo unrecognised disk label lúc đầu | Có thể đúng với image mới trắng; chỉ mklabel sau khi xác nhận đúng image. |
| parted yêu cầu Fix bảng không như dự kiến | Chưa tự đồng ý; ghi cảnh báo và đối chiếu đích, kích thước, nguồn image. |
| Báo vị trí ngoài phạm vi hoặc chồng partition | In sector và free space, kiểm tra Start/End, sector size và các lệnh đã chạy. |
| FSTYPE trống sau mkpart | Bình thường trong bài chưa format; type hint không tạo filesystem. |
| fdisk p đã hiện bảng mới nhưng lsblk chưa có | Có thể mới là bảng trong bộ nhớ và chưa w; đọc trạng thái phiên. |
| fdisk w báo không nạp lại được bảng | Bảng có thể đã ghi; kiểm tra góc nhìn trên thiết bị và kernel, chưa ghi lại từ đầu. |
| Partition node chưa xuất hiện | Kiểm tra bảng thật, kết quả partprobe và udev; không tự mknod. |
| GParted báo pending operations | Yêu cầu đang chờ, chưa coi là đã hoàn tất; kiểm tra đích và từng thao tác. |
| GParted không cho resize | Kiểm tra nội dung, trạng thái dùng và khả năng phiên bản/công cụ hỗ trợ; không ép bằng sửa bảng thô. |
| Tăng partition nhưng df không tăng | Có thể chưa resize filesystem hoặc đang đọc sai lớp; bài không có filesystem nên df không áp dụng. |
| Có khoảng trống ở trước partition | Chưa thể dùng resizepart để dời Start; lập kế hoạch move riêng khi có nhu cầu. |
| Image sparse gặp lỗi thiếu chỗ khi ghi | Kiểm tra filesystem chứa image; chưa giả định kích thước logic đã dự trữ dung lượng thật. |
| Đã detach mà loop vẫn liên quan image | Có thể còn sử dụng hoặc tháo trì hoãn; xác minh trước khi coi tài nguyên đã kết thúc. |

Không dùng --force, --fix, xóa signature hoặc tạo lại bảng như cách chữa chung cho các thông báo trên. Một cảnh báo bất ngờ trên image mới thường là lý do quay lại kiểm tra đích và các bước đã thực hiện.

Nếu đã lỡ sửa sai một ổ có dữ liệu, dừng các thao tác ghi tiếp và giữ thông tin ranh giới/lệnh đã chạy để đánh giá phục hồi. Không tạo filesystem mới, tạo partition theo số đoán hoặc thử nhiều cách khôi phục liên tiếp trong khi chưa có kế hoạch dữ liệu.

## 15. Hồ sơ thực hành cần ghi lại

Không chỉ lưu ảnh chụp “có hai partition”. Ghi thông tin đủ để một người khác kiểm tra phép tính và phạm vi:

```text
Thời điểm, phiên bản Ubuntu/kernel:
Công cụ và nhánh tạo được chọn:

Đích bài:
  Đường dẫn thư mục riêng:
  Image:
  Kích thước logic theo byte:
  Loop đang gắn:
  BACK-FILE, OFFSET, SIZELIMIT:
  Logical sector size:
  Tình trạng sử dụng trước khi ghi:

Kế hoạch ban đầu:
  Kiểu bảng:
  Partition 1: Start, End, số sector, số byte
  Partition 2: Start, End, số sector, số byte

Bước ghi:
  Lệnh/nút ghi thực tế:
  Thông báo lỗi/cảnh báo:
  Bảng đọc lại trên thiết bị:
  Partition nodes/kích thước kernel thấy:

Chỉnh sửa:
  Tên đã đổi:
  Start/End trước và sau:
  Có xóa partition 1 trống hay không:
  FSTYPE và lý do chưa có filesystem:

Kết thúc:
  Bố trí cuối:
  Đường dẫn bản dump đối chiếu:
  Loop đã tháo hay còn sử dụng:
  Phần chưa thực hiện/chưa xác minh:
```

Một bước đang chờ trong GUI, một phiên fdisk thoát bằng q và một bảng đã ghi bằng w là ba kết quả khác nhau; ghi đúng kết quả thật. Không điền trước “đạt” cho một nhánh chưa thực hành.

Trong bài này, readback tốt gồm cả bảng phân vùng và trạng thái kernel sau khi cập nhật. Nó không kiểm tra nội dung người dùng vì chưa có filesystem. Nếu sau này thêm dữ liệu, tiêu chí xác minh phải mở rộng theo tác vụ đó.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Tính ranh giới**

Logical sector=512 byte. Partition có Start=2048 và End=1050623. Tính số sector, số byte và MiB. Vì sao công thức cần +1?

**Bài 2 — Vị trí cuối hay kích thước?**

Partition 2 bắt đầu ở mốc 513 MiB. Bạn muốn nó dài 1024 MiB. Nếu nhập End=1024 MiB trong parted thì có đúng mục tiêu không? Giải thích sự khác nhau với +1G ở prompt Last sector của fdisk.

**Bài 3 — Tạo bảng trên ổ đang có dữ liệu**

Một ổ GPT hiện có một partition dữ liệu và một vùng unallocated. Người học muốn tạo partition thứ hai nên định chạy mklabel gpt trước để “chọn GPT”. Vì sao đây là sai phạm vi?

**Bài 4 — Đã có ext4 chưa?**

Lệnh mkpart có tham số ext4 chạy thành công, PARTUUID xuất hiện nhưng FSTYPE trống. Người học cho rằng lệnh thất bại. Nêu kết luận đúng và thao tác nào bài này chưa yêu cầu.

**Bài 5 — Hủy ở ba công cụ**

So sánh các trường hợp:

1. Đã chạy mkpart trong parted, sau đó quit.
2. Đã thêm partition trong fdisk nhưng chưa w, sau đó q.
3. Đã thêm một tác vụ GParted vào hàng đợi, sau đó Undo trước Apply.
4. Đã Apply xong trong GParted, sau đó Clear All Operations.

Trường hợp nào có thể bỏ yêu cầu chưa ghi? Trường hợp nào không phải hoàn tác thay đổi đã áp dụng?

**Bài 6 — Kích thước mới của bài**

Partition 2 giữ Start=1050624 và tăng End lên 4192255. Tính độ dài mới theo sector, byte và MiB. Có cần đổi Start để lấy vùng chưa phân bổ ngay phía sau không?

**Bài 7 — File system đang dùng ít chỗ**

Partition có filesystem 1 GiB, df báo chỉ dùng 100 MiB. Có thể cắt partition xuống 200 MiB trước rồi mới sửa filesystem không? Cần xét gì thay vì chỉ lượng dữ liệu đã dùng?

**Bài 8 — Hai góc nhìn**

fdisk --list báo partition đã tăng, nhưng kernel/lsblk còn kích thước cũ và công cụ vừa báo device busy. Có nên chạy lại mklabel hoặc tạo partition mới cho lsblk thấy đúng không?

**Bài 9 — Tên GPT và nhãn nội dung**

Đổi tên GPT từ lab-b sang data có tự đổi LABEL ext4 hoặc mountpoint /srv/data không? Partition type “Linux filesystem” có chứng minh bên trong đã có ext4 không?

**Bài 10 — Vùng trống không liền kề**

Sau khi xóa partition 1, vùng chưa phân bổ nằm trước partition 2. Có thể dùng resizepart để lấy vùng đó bằng việc giữ End và đổi Start không? Nếu có dữ liệu bên trong, chỉ sửa Start có di chuyển dữ liệu không?

**Bài 11 — Tháo loop**

Thực hành xong, người học muốn dùng losetup --detach-all vì nhanh. Vì sao nên tháo theo node đã xác minh của bài? Sau detach, biến labdisk cũ có tiếp tục là danh tính chắc chắn của image không?

### Gợi ý đáp án

**Bài 1:** Có 1048576 sector, 536870912 byte và 512 MiB. Start và End đều bao gồm sector ở ranh giới, nên số phần tử trong đoạn bằng End − Start + 1.

**Bài 2:** Không. End là tọa độ tính từ đầu thiết bị; 1024 − 513 chỉ tạo một khoảng khoảng 511 MiB trước khi xét cách biểu diễn sector. Bài muốn ranh giới cuối ở mốc gần 1537 MiB. Fdisk cho phép +1G ở prompt cuối để diễn đạt độ dài tương đối 1 GiB trong cú pháp của nó; đọc lại bảng để xác nhận.

**Bài 3:** mklabel tạo lại cấu trúc bảng, có thể bỏ bố trí hiện có và làm dữ liệu mất đường truy cập. Ổ đã có GPT hợp lệ thì không cần chọn lại bằng mklabel; tác vụ phải nhắm vùng trống phù hợp, sau các bước nhận diện và bảo vệ dữ liệu.

**Bài 4:** mkpart tạo bản ghi partition với gợi ý type, chưa tạo filesystem. PARTUUID thuộc metadata GPT, còn FSTYPE trống là phù hợp với bài. Bài chưa yêu cầu mkfs hoặc mount; không format thêm chỉ để một cột xuất hiện.

**Bài 5:** Trường hợp 2 và 3 có thể bỏ chỉnh sửa/yêu cầu còn chờ của phiên đó. Trường hợp 1 đã thực thi mkpart nên quit không khôi phục. Trường hợp 4 không biến Clear thành hoàn tác dữ liệu đã Apply; nó chỉ xử lý hàng đợi còn lại.

**Bài 6:** Có 3141632 sector, 1608515584 byte, bằng 1534 MiB. Không đổi Start khi chỉ mở rộng vào vùng liền sau. Phần tăng là 510 MiB so với 1024 MiB ban đầu.

**Bài 7:** Không. Các block dữ liệu/metadata có thể nằm ở cuối, dù tổng lượng dùng thấp. Cần biết filesystem hỗ trợ shrink hay không, điều kiện offline, kích thước sau thu nhỏ được xác minh và mọi lớp volume. Thu nhỏ nội dung phù hợp trước rồi mới thu lớp chứa, không cắt trước theo lượng df.

**Bài 8:** Không. Bảng có thể đã ghi nhưng kernel chưa nhận lại do còn sử dụng. Giữ thông báo, xác định đối tượng dùng và cách cập nhật trong điều kiện bảo trì phù hợp. Tạo lại bảng không giải quyết nguyên nhân và có thể làm tình trạng xấu hơn.

**Bài 9:** Không. Tên GPT, nhãn filesystem và mountpoint là các lớp riêng. Partition type chỉ mô tả mục đích trong bảng, không thực hiện mkfs.ext4 và không kiểm chứng chữ ký bên trong.

**Bài 10:** Không. Resizepart thay End; vùng trống trước cần một thiết kế khác nếu thực sự muốn dùng. Chỉ sửa Start trong bảng không tự sao chép dữ liệu sang vị trí mới. Move có dữ liệu cần công cụ, hỗ trợ và kế hoạch riêng.

**Bài 11:** Detach-all có thể đụng các loop đang phục vụ tác vụ khác, gồm image và Snap. Tháo đúng loop của bài sau khi hết sử dụng, kiểm tra lại associated. Tên loop có thể được cấp lại nên biến cũ không phải cam kết danh tính sau khi tháo.

## 17. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Xác nhận image mới, node loop, dung lượng và logical sector đúng kế hoạch.
- Giải thích Start, End, Size và tính đúng số sector/byte.
- Tạo hai partition GPT qua một nhánh đã chọn, không chạy lại các nhánh tạo trên cùng bố trí.
- Nêu được bước ghi thật của parted, fdisk và GParted.
- Đọc lại ranh giới từ bảng và từ góc nhìn kernel sau cập nhật.
- Phân biệt PARTLABEL/PARTUUID với LABEL/UUID của filesystem.
- Đổi tên và mở rộng End của partition trống mà giữ nguyên Start.
- Giải thích vì sao tăng partition không tự tăng filesystem và shrink cần quy trình riêng.
- Nếu làm bước xóa, chỉ xóa đúng partition trống đã xác nhận và kiểm tra phần còn lại.
- Giữ bản mô tả bố trí trước chỉnh, nêu giới hạn của nó so với sao lưu dữ liệu.
- Đóng công cụ, tháo đúng loop và ghi trạng thái kết thúc mà không tác động tới ổ thật.
