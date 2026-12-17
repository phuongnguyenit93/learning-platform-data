# TRIM, discard và bảo trì ổ SSD bằng fstrim

## 1. Mục tiêu và phạm vi thực hành

Xóa một tệp làm filesystem biết vùng nào có thể tái sử dụng. Tuy nhiên, thiết bị hoặc storage bên dưới không nhất thiết biết ngay các địa chỉ khối đó đã hết giá trị đối với filesystem. TRIM/discard cung cấp một cách truyền thông tin này qua các lớp lưu trữ có hỗ trợ.

Sau bài này, bạn có thể:

- Phân biệt dung lượng trống của filesystem với thông tin giải phóng khối ở thiết bị.
- Giải thích discard khi mount và TRIM định kỳ bằng fstrim.
- Khảo sát khả năng discard qua cây thiết bị trên Ubuntu.
- Chạy một phép fstrim có mục tiêu khi môi trường đã phù hợp.
- Kiểm tra fstrim.timer, service và lịch sử thực thi.
- Diễn giải đúng số byte được báo và các giới hạn của phép thử.

Môi trường minh họa là Ubuntu 24.04 LTS, có sudo và systemd nếu thực hành phần timer. Có thể là máy dùng SSD trực tiếp hoặc VM với storage đã được cấu hình cho discard. Trong VM, kết quả ở guest không tự chứng minh ổ vật lý phía host đã xử lý lệnh như thế nào.

Bài bắt đầu bằng truy vấn chỉ đọc. Phép fstrim thật chỉ là nhánh tiếp theo khi đã xác định filesystem mục tiêu, trạng thái nguồn và chính sách lưu trữ. Không cần format, tạo dữ liệu rồi xóa hàng loạt, sửa fstab, mở khóa LUKS lại hoặc reboot để hoàn thành phần khảo sát.

Các lệnh là ví dụ cho Bash trong Ubuntu, chạy từng bước sau khi đọc kết quả. Không ghép mọi khối thành script tự động.

## 2. Vì sao xóa tệp chưa truyền đủ thông tin xuống SSD?

### 2.1. Filesystem quản lý không gian logic

Khi xóa tệp, filesystem cập nhật tên, tham chiếu và bản đồ cấp phát. Các block chỉ trở thành trống khi không còn tham chiếu cần giữ theo cơ chế của nó.

Có những trường hợp tên tệp mất nhưng block chưa được giải phóng:

- Tiến trình vẫn mở tệp đã unlink.
- Snapshot hoặc reflink còn tham chiếu extent.
- Ứng dụng chỉ đánh dấu dữ liệu không dùng trong file riêng của nó.
- Cơ chế giữ lịch sử hoặc backup bên trong volume còn cần phần dữ liệu đó.

Fstrim không quyết định thay filesystem rằng một tệp “không quan trọng”. Nó chỉ sử dụng thông tin vùng trống mà filesystem cung cấp.

Nếu df không tăng sau xóa, trước hết phải kiểm tra tham chiếu, snapshot, tệp còn mở và cách ứng dụng quản lý dữ liệu. Chạy TRIM không biến các block còn được cấp phát thành trống.

### 2.2. Thiết bị có cách quản lý riêng

SSD quản lý ánh xạ giữa địa chỉ khối mà hệ điều hành thấy và vùng nhớ flash phía trong. Việc dọn dẹp/tái sử dụng nội bộ không giống một filesystem xóa entry thư mục.

Discard thông báo một vùng địa chỉ không còn cần giữ nội dung theo lớp gửi lệnh. Thiết bị/storage có thể dùng thông tin đó để quản lý không gian, giảm công việc xử lý dữ liệu không cần thiết hoặc thu hồi cấp phát theo thiết kế.

Không suy ra rằng mọi byte được xóa vật lý ngay tại thời điểm lệnh hoàn tất. Thời điểm và cách xử lý phía dưới phụ thuộc thiết bị, firmware và toàn bộ stack.

### 2.3. TRIM, UNMAP, deallocate và discard

Trong giao tiếp và công cụ Linux, discard là khái niệm chung cho việc bỏ yêu cầu giữ một phạm vi block. Tùy giao thức, tài liệu có thể dùng tên như ATA TRIM, SCSI UNMAP hoặc deallocate trong NVMe.

Không phải đổi tên lệnh thành TRIM sẽ làm một tầng chưa hỗ trợ bỗng chuyển tiếp được yêu cầu. Điều cần kiểm tra là đường đi thực tế của discard.

Fstrim áp dụng cho **filesystem đang mount**, còn block layer và các lớp trung gian xử lý yêu cầu xuống thiết bị. Chức năng và mục tiêu SSD/thin storage được mô tả trong [fstrim](https://manpages.debian.org/bookworm/util-linux/fstrim.8.en.html).

## 3. Bốn việc khác nhau: xóa tệp, TRIM, resize và xóa an toàn

| Tác vụ | Thay đổi chính | Điều không tự được bảo đảm |
|---|---|---|
| Xóa tệp | Filesystem bỏ tham chiếu và có thể trả block vào danh sách trống. | Thiết bị bên dưới đã nhận discard hoặc nội dung không thể phục hồi. |
| Fstrim | Gửi các phạm vi trống của filesystem để discard theo hỗ trợ. | Tăng số byte trống trong df hoặc thu nhỏ kích thước volume. |
| Resize | Thay phạm vi dung lượng filesystem/lớp chứa theo quy trình riêng. | Thu hồi cấp phát vật lý ở mọi tầng hoặc xóa an toàn dữ liệu cũ. |
| Xóa an toàn theo chính sách | Xử lý dữ liệu/khóa/bản sao để đáp ứng mục tiêu tiêu hủy cụ thể. | Không thể thay bằng một con số verbose của fstrim. |

TRIM không phải công cụ defrag, fsck, backup hay phép chữa mọi trường hợp SSD chậm. Nó cũng không tạo thêm dung lượng vượt khả năng thiết bị đã cấp.

Nếu cần tiêu hủy dữ liệu hoặc bàn giao ổ, dùng quy trình phù hợp thiết bị và phạm vi bản sao. Không lấy “fstrim thành công” làm bằng chứng đạt yêu cầu xóa an toàn.

## 4. Hai cách truyền discard từ filesystem

### 4.1. Discard gắn với hoạt động filesystem

Một số filesystem có mount option discard, với chế độ xử lý tùy loại/phiên bản. Các block được giải phóng có thể được đưa xuống lớp dưới theo cơ chế đó.

Cách làm này có thể ảnh hưởng độ trễ hoặc I/O; không mặc định bật discard cho mọi nguồn chỉ vì nhãn SSD. Filesystem có cách triển khai khác nhau, nên không chuyển tùy chọn từ Btrfs sang ext4 theo thói quen.

Ví dụ Btrfs có discard đồng bộ và bất đồng bộ. Tài liệu nêu discard=async là mặc định từ kernel 6.2 khi thiết bị hỗ trợ; điều đó không có nghĩa mọi filesystem Linux có cùng mặc định. Xem [tùy chọn discard của Btrfs](https://btrfs.readthedocs.io/en/latest/btrfs-man5.html).

### 4.2. Fstrim theo lô, theo lịch

Fstrim hỏi filesystem về vùng trống tại thời điểm thực hiện, rồi yêu cầu discard các vùng phù hợp. Có thể chạy có mục tiêu hoặc theo danh sách nhiều filesystem.

Với nhiều máy trạm/máy chủ, lịch định kỳ cỡ tuần là điểm bắt đầu hợp lý để đánh giá; không cần chạy mỗi phút hoặc sau mỗi lần xóa tệp. Workload và chính sách storage có thể yêu cầu khác, nên phải quan sát tác động thực.

Chạy theo lịch giúp đặt tác vụ vào thời gian phù hợp, nhưng không biến TRIM thành miễn phí. Nó có thể tạo I/O hoặc ảnh hưởng các tác vụ cùng storage; cần biết lịch backup, snapshot và tải dịch vụ.

### 4.3. Hai cơ chế không bắt buộc loại trừ nhau

Có mount discard và timer cùng tồn tại không tự là lỗi. Tuy nhiên, không nên thêm cả hai chỉ để “chắc hơn” khi chưa biết chính sách hiện tại và lợi ích mong muốn.

Quyết định cần dựa trên:

- Filesystem và chế độ discard thực tế.
- Đường hỗ trợ qua các lớp.
- Độ trễ/tải được chấp nhận.
- Cơ chế quản lý hiện có của hệ điều hành hoặc đội vận hành.
- Phạm vi cần thu hồi và yêu cầu bảo mật.

Bài chỉ đọc mount options; không sửa fstab hoặc đổi chính sách discard của nguồn đang vận hành.

## 5. Đường discard phải đi qua toàn bộ stack

```text
Filesystem đang mount
        |
Block device mà filesystem dùng
        |
LVM / RAID / dm-crypt / driver, tùy bố trí
        |
Controller, cầu USB hoặc thiết bị ảo
        |
SSD / thin pool / storage phía sau
```

Trong một VM còn có driver guest, thiết bị ảo, định dạng image, datastore và chính sách host. Cây lsblk trong guest chỉ mô tả phần guest có thể nhìn thấy.

Một lớp không hỗ trợ hoặc đang chặn discard có thể làm yêu cầu không đến nơi cần thu hồi. Cũng có lớp xử lý thu hồi ngay trong nó mà không chuyển tiếp toàn bộ xuống thiết bị vật lý.

### 5.1. SSD vật lý khác thiết bị được guest trình bày

Cột ROTA bằng 0 thường gợi ý thiết bị được trình bày là không quay, nhưng không phải phép xác nhận vật lý hay bảo đảm TRIM hoạt động.

Một VM có thể báo ROTA=1 cho volume nằm trên SSD hoặc ROTA=0 cho thiết bị ảo theo cấu hình. USB bridge cũng có cách trình bày khả năng riêng.

Vì vậy dùng ROTA để bổ sung mô tả, không dùng nó làm cổng duy nhất cho quyết định chạy TRIM.

### 5.2. LUKS/dm-crypt có chính sách bảo mật

Lớp mã hóa có thể không cho discard đi qua theo mặc định hoặc cấu hình hiện tại. Cho phép discard có thể lộ mẫu cấp phát, vùng trống hoặc thông tin sử dụng qua lớp mã hóa.

Cryptsetup có lựa chọn allow-discards và cảnh báo ảnh hưởng bảo mật; cần đánh giá mô hình đe dọa trước khi bật. Không tự sửa crypttab hoặc mở lại volume chỉ để làm phép fstrim hết báo unsupported. Xem [cryptsetup-open trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-open.8.html).

Bài chỉ đọc trạng thái hiện tại. Nếu chính sách không cho phép discard qua mã hóa, “không bật trong bài” là kết quả hợp lệ, không phải lỗi cần vượt qua.

### 5.3. Thin provisioning và snapshot phía dưới

Trong thin storage, discard có thể giúp một lớp trả lại cấp phát không còn cần. Nhưng snapshot hoặc tham chiếu ở tầng khác có thể tiếp tục giữ block vật lý.

Không dự báo dung lượng host sẽ giảm đúng bằng lượng tệp xóa trong guest. Cần biết thin pool xử lý discard hay chuyển tiếp thế nào, các snapshot nào còn giữ tham chiếu và cách nền tảng báo sử dụng. Các tùy chọn xử lý ở device-mapper thin được mô tả trong [tài liệu kernel về thin provisioning](https://docs.kernel.org/admin-guide/device-mapper/thin-provisioning.html).

Fstrim không đổi dung lượng danh nghĩa của đĩa ảo. Một ổ guest 100 GiB vẫn có thể là 100 GiB sau khi storage vật lý thu hồi một phần cấp phát.

## 6. Khảo sát trên Ubuntu trước khi chạy

### 6.1. Ghi phiên bản và công cụ

```bash
cat /etc/os-release
uname -r
fstrim --version
lsblk --version
command -v fstrim findmnt lsblk
```

Nếu thiếu công cụ, ghi nhận môi trường và kiểm tra gói phù hợp của bản Ubuntu. Fstrim thuộc bộ util-linux; tên gói triển khai có thể được phân tách theo bản phân phối, nên không suy ra công cụ thiếu có nghĩa thiết bị không hỗ trợ.

Đọc trợ giúp của bản cài đặt:

```bash
fstrim --help
```

Chỉ dùng tùy chọn có trong phiên bản thực. Tài liệu upstream mới hơn có thể thêm tùy chọn mà Ubuntu nền của bài chưa có.

### 6.2. Đọc cây filesystem và khả năng discard

```bash
lsblk -o NAME,PATH,TYPE,SIZE,ROTA,FSTYPE,UUID,MOUNTPOINTS
lsblk --discard
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Lệnh --discard đọc khả năng mà kernel trình bày cho mỗi device. Tên cột/đơn vị nên đọc cùng trợ giúp; khi làm báo cáo tự động, chọn cột rõ thay vì phụ thuộc đầu ra mặc định. Xem [lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Những cột thường cần hiểu:

| Cột | Ý nghĩa thực hành |
|---|---|
| DISC-GRAN | Độ hạt discard được thiết bị/lớp hiện tại trình bày. |
| DISC-MAX | Giới hạn kích thước discard của lớp đó theo thông tin kernel. |
| DISC-ALN | Thông tin căn chỉnh discard nếu có. |
| DISC-ZERO | Thông tin liên quan việc đọc vùng đã discard trả zero; không phải chứng nhận xóa an toàn. |

DISC-MAX khác 0 gợi ý lớp có khả năng discard, không chứng minh đã có FITRIM thành công hoặc host đã thu hồi dung lượng. Giá trị 0 ở một lớp là dấu hiệu cần tìm hiểu đường hỗ trợ, không là lý do thử lệnh nguy hiểm hơn.

Một filesystem có thể dùng nhiều thiết bị hoặc đi qua mapping. Phải đọc cây, không chỉ chọn dòng có tên nvme hoặc ssd.

## 7. Chọn đúng mountpoint cho phép thử

### 7.1. Đường dẫn nằm trên filesystem không đồng nghĩa mountpoint riêng

Với một đường dẫn hiện có, so hai truy vấn:

```bash
findmnt --target /var -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint /var -o SOURCE,TARGET,FSTYPE,OPTIONS
```

--target có thể trả về root chứa /var; --mountpoint chỉ hỏi chính /var có phải điểm mount không. Không suy ra /var là volume riêng từ truy vấn đầu.

Phép fstrim dùng **điểm mount đã được xác nhận**, chẳng hạn / nếu filesystem cần bảo trì là root. Nó không nhận tên block device để thay cho mountpoint trong quy trình bài.

Đặt biến với giá trị thật sau khi đọc cây và xác định phạm vi:

```bash
trim_mount='<MOUNTPOINT_THAT_DA_XAC_NHAN>'
findmnt --mountpoint "$trim_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -hT -- "$trim_mount"
```

Thay placeholder trước khi chạy. Nếu không có kết quả đúng target hoặc source khác dự kiến, dừng trước phép trim thật.

### 7.2. Điều kiện trước khi tác động

Chỉ thực hiện fstrim thật khi:

- Bạn có quyền bảo trì chính filesystem và storage đó.
- Source/UUID/kiểu/target đã được đối chiếu.
- Filesystem đang mount trong trạng thái phù hợp, không có lỗi I/O hoặc recovery chưa xử lý.
- Đường discard và chính sách của lớp mã hóa/ảo hóa được hiểu đủ.
- Tải hiện tại và lịch bảo trì cho phép tác vụ tạo I/O.
- Không có tác vụ trim trùng đang chạy hoặc thay đổi layout cùng nguồn.

Fstrim là tác vụ online trên filesystem đang mount; **không unmount để chạy nó** như checker offline. Nếu nguồn chưa mount, bài không yêu cầu tự mount một ổ lạ chỉ để lấy kết quả.

Nếu có thiết bị lỗi, nguồn chuyển read-only ngoài dự kiến hoặc dữ liệu đang cần phục hồi, dừng nhánh bảo trì. Không dùng TRIM như phép sửa lỗi.

## 8. Dry-run: xem cách gọi, chưa chứng minh FITRIM hoạt động

Nếu fstrim --help của bản cài có --dry-run:

```bash
sudo fstrim --dry-run --verbose "$trim_mount"
dry_rc=$?
printf 'dry-run rc=%s\n' "$dry_rc"
```

Đọc đường dẫn và thông báo. Dry-run không gọi FITRIM ioctl, vì vậy nó không chứng minh filesystem/driver chấp nhận discard thực. Mã 0 ở đây chỉ là kết quả của chế độ không thực hiện bước đó, không là kết quả TRIM thật.

Không dùng con số hoặc dòng in của dry-run để báo SSD đã thu hồi dung lượng. Nếu tùy chọn không có ở bản thực, bỏ qua nhánh này sau khi ghi rõ, không thay bằng một lệnh block-level tưởng tương đương.

Trong bài, dry-run giúp phát hiện nhầm phạm vi/cách gọi và luyện đọc kết quả. Nó không thay phép thử thật khi mục tiêu là xác minh vận hành.

## 9. Thực hiện một phép fstrim có mục tiêu

### 9.1. Tạo chỗ giữ kết quả

Không cần tạo rồi xóa tệp lớn để “có gì đó cho TRIM”. Dùng trạng thái tự nhiên của filesystem.

```bash
umask 077
report_dir=$(mktemp -d /var/tmp/fstrim-check.XXXXXX)
printf 'Bao cao: %s\n' "$report_dir"

findmnt --mountpoint "$trim_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
lsblk --discard
```

Chỉ tiếp tục khi thư mục báo cáo mới được tạo thành công và target vẫn đúng. Ghi đường dẫn thật, phiên bản công cụ và bối cảnh tải; không chứa dữ liệu riêng không cần thiết.

### 9.2. Chạy thật, không che lỗi unsupported

Sau khi các điều kiện đã đạt:

```bash
trim_log="$report_dir/fstrim-target.txt"
test ! -e "$trim_log"

sudo fstrim --verbose "$trim_mount" >"$trim_log" 2>&1
trim_rc=$?
printf 'fstrim target rc=%s\n' "$trim_rc"
cat -- "$trim_log"
```

Chỉ chạy khi test cho thấy đích log chưa tồn tại. Lưu mã ngay sau fstrim trước cat hoặc lệnh khác; nếu dùng pipeline với tee, mã mặc định có thể là của tee, không phải của tác vụ cần đánh giá.

Không thêm --quiet-unsupported vào phép chẩn đoán đầu tiên. Tùy chọn đó hữu ích trong tự động hóa có chủ đích nhưng có thể làm lỗi thiếu hỗ trợ bị bỏ qua/điều chỉnh trạng thái trả về.

Đọc nguyên thông báo, source/target và thời điểm. Nếu sudo hoặc tạo log thất bại, chưa có bằng chứng FITRIM đã thực thi.

### 9.3. Ví dụ diễn giải, không phải số phải đạt

Ví dụ minh họa:

```text
/: 24 GiB (25769803776 bytes) trimmed
```

Không viết kết luận “SSD vừa có thêm 24 GiB dung lượng trống” từ dòng này. Nó mô tả số byte được báo cho discard tiềm năng qua đường filesystem/block stack, không phải đo lượng flash vật lý vừa được xóa hoặc số byte host chắc chắn trả lại.

Nếu máy có dữ liệu khác ví dụ hoặc không hỗ trợ, đầu ra khác là bình thường. Không xóa dữ liệu hay đổi cấu hình chỉ để đạt con số minh họa.

### 9.4. Sau phép thử

Đọc lại mount và log kernel nếu có cảnh báo:

```bash
findmnt --mountpoint "$trim_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -hT -- "$trim_mount"
sudo journalctl -k -b --no-pager
```

Mục tiêu là xác nhận nguồn vẫn đúng, không có lỗi storage mới liên quan và diễn giải đúng trạng thái. Df có thể không thay đổi đáng kể; đó không tự là dấu hiệu TRIM thất bại.

Bài không yêu cầu ghi thêm/xóa thêm dữ liệu hoặc chạy lặp để xem số byte về 0.

## 10. Đọc kết quả và giới hạn bằng chứng

### 10.1. Vì sao chạy lại có thể vẫn báo nhiều byte?

Các lần FITRIM có thể đề nghị discard lại những phạm vi trống giống nhau. Con số verbose không phải bộ đếm “block mới được trả kể từ lần trước”.

Vì vậy không cộng số byte của nhiều lần chạy rồi gọi tổng đó là dung lượng đã thu hồi. Cũng không kết luận thiết bị chưa trim chỉ vì lần thứ hai vẫn có số lớn.

Ý nghĩa báo cáo byte và việc block layer có thể điều chỉnh phạm vi được mô tả trong [fstrim upstream](https://man7.org/linux/man-pages/man8/fstrim.8.html).

### 10.2. Zero byte chưa đủ kết luận SSD hỏng

Zero có thể liên quan việc không có phạm vi đáp ứng điều kiện, trạng thái đã xử lý theo cơ chế filesystem hoặc các giới hạn được áp dụng. Cần đọc cùng lỗi/mã, mount, tùy chọn và hỗ trợ stack.

Không có một ngưỡng “phải trim được ít nhất 10 GiB” cho mọi máy. Dung lượng trống, layout, lần chạy trước và workload khác nhau.

### 10.3. Mã trả về có phạm vi

| Mã thường được tài liệu nêu | Cần hiểu trong ngữ cảnh |
|---|---|
| 0 | Lệnh hoàn tất theo chế độ/tùy chọn đã dùng; vẫn xem các nguồn bị bỏ qua. |
| 1 | Thất bại chung của phép gọi có mục tiêu hoặc điều kiện vận hành. |
| 32 | Trong chế độ nhiều filesystem, các phép thực hiện đều thất bại theo cách tổng hợp đó. |
| 64 | Trong chế độ nhiều filesystem, có nguồn thành công và có nguồn thất bại. |

Không áp mã của fsck vào fstrim. Khi dùng tùy chọn bỏ qua unsupported, dry-run hoặc danh sách có nguồn bị skip, cần báo rõ; “rc=0” một mình không chứng minh mọi filesystem đã được trim.

Đối chiếu mã với man page của bản cài và đầu ra chi tiết. Không đổi sang tùy chọn giấu lỗi để làm trạng thái xanh.

### 10.4. Bốn lớp bằng chứng nên báo riêng

| Lớp | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Lsblk trình bày discard capability | Kernel báo khả năng ở các device nhìn thấy. | FITRIM thật đã thành công. |
| Fstrim có mục tiêu thành công | Filesystem/đường gọi đã xử lý yêu cầu trong điều kiện hiện tại. | Tất cả storage vật lý đã xóa tức thì. |
| Timer/service có lịch và log | Cơ chế tự động có trạng thái/lần chạy được ghi nhận. | Mọi mount đều được bao phủ hoặc không có nguồn bị skip. |
| Chỉ số host/storage thay đổi | Có quan sát thu hồi ở tầng được đo theo cách tính của nó. | Xóa an toàn mọi bản dữ liệu hoặc hiệu năng luôn tăng. |

Một lớp không tự bao gồm mọi lớp dưới nó. Báo cáo trong VM nên nêu rõ có hay không quyền quan sát host.

## 11. Nhiều filesystem: phạm vi lớn cần đọc trước

Bài không dùng lệnh trim toàn máy làm phép thử đầu tiên.

- --all hoặc -a xét các filesystem đang mount theo cơ chế của công cụ.
- --fstab hoặc -A giới hạn theo thông tin cấu hình fstab và các quy tắc liên quan.
- --listed-in có thể đọc một danh sách nguồn dữ liệu theo thứ tự; không mặc định nó gộp tất cả tệp liệt kê.

Một filesystem không được mount chưa được trim chỉ vì có dòng fstab. Một nguồn ở mount namespace khác cũng không tự được bao phủ từ môi trường hiện tại.

Nếu cần xem dự kiến nhiều nguồn trong bản có hỗ trợ:

```bash
sudo fstrim --dry-run --all --verbose
```

Đây vẫn là dry-run, không là tác vụ thật. Sau khi hiểu phạm vi, một kế hoạch vận hành có thể dùng chế độ nhiều nguồn, nhưng phải đọc toàn bộ kết quả và các nguồn skip/unsupported.

Tùy chọn X-fstrim.notrim trong fstab có thể được cơ chế chọn nguồn từ fstab nhận biết. Không coi nó là một hàng rào cấm mọi cách gọi fstrim trực tiếp lên target. Bài không sửa fstab để thêm ngoại lệ; nếu cần loại trừ, kiểm tra đúng ExecStart/cách chọn nguồn của cơ chế thực.

## 12. Khảo sát fstrim.timer và fstrim.service

### 12.1. Timer đặt lịch, service thực thi

Trong systemd:

- fstrim.timer mô tả thời điểm kích hoạt.
- fstrim.service mô tả lệnh thực hiện và các điều kiện/quyền hạn.

Một timer active waiting không có nghĩa service đang chạy. Một oneshot service đã chạy xong có thể trở về inactive; đây có thể là trạng thái thành công bình thường, phải đọc Result và lịch sử.

Trước hết đọc unit thật trên máy:

```bash
systemctl cat fstrim.timer
systemctl cat fstrim.service
systemctl status fstrim.timer fstrim.service --no-pager
```

Systemctl cat giúp thấy file và drop-in đang có hiệu lực theo cách trình bày. Không suy unit trên mọi máy giống hệt mẫu upstream hay một ảnh chụp Ubuntu khác.

### 12.2. Đọc phạm vi trong service

Tìm ExecStart, Type và Condition. Mẫu upstream của util-linux 2.39.3 dùng một lệnh chọn nguồn theo danh sách fstab/mountinfo và có --quiet-unsupported; bản đóng gói hoặc quản trị viên có thể thay đổi.

Điểm cần trả lời từ máy thật:

1. Service trim một target hay nhiều target?
2. Nó đọc fstab, mountinfo hay một danh sách khác?
3. Có giấu/skip unsupported không?
4. Có điều kiện bỏ qua container hoặc môi trường initrd không?
5. Có drop-in thay lệnh hoặc chính sách không?

Không chạy systemctl start fstrim.service chỉ để “xem status”, vì start có thể kích hoạt tác vụ thật trên **nhiều filesystem** theo ExecStart. Bài thực hành có mục tiêu đã tách khỏi bước khảo sát service.

Mẫu tham khảo được cung cấp tại [fstrim.service của util-linux 2.39.3](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/sys-utils/fstrim.service.in).

### 12.3. Đọc lịch và độ trễ

```bash
systemctl is-enabled fstrim.timer
systemctl is-active fstrim.timer
systemctl list-timers --all fstrim.timer

systemctl show fstrim.timer   -p Unit -p ActiveState -p SubState   -p NextElapseUSecRealtime -p LastTriggerUSec
```

Phân biệt enabled với active:

- Enabled mô tả việc gắn lịch với target khởi động theo cấu hình.
- Active mô tả timer đang hoạt động trong phiên hiện tại.
- Last/Next và journal mô tả các mốc liên quan, không thay nội dung log thực thi.

Mẫu upstream có lịch weekly, AccuracySec và RandomizedDelaySec, nên không mặc định mọi máy chạy đúng một giờ cố định. Persistent giúp bù một lần bị lỡ khi timer không hoạt động, chịu ảnh hưởng độ trễ được cấu hình; nó không chạy lại mọi kỳ bị lỡ thành nhiều lần liên tiếp. Xem [systemd.timer 255](https://www.freedesktop.org/software/systemd/man/255/systemd.timer.html).

Mẫu upstream là ví dụ để đọc cấu hình, không phải lịch đã được xác nhận trên máy của bạn. Đọc [fstrim.timer util-linux 2.39.3](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/sys-utils/fstrim.timer) rồi đối chiếu unit local.

### 12.4. Lịch sử thực thi

```bash
sudo journalctl -u fstrim.service --since "14 days ago" --no-pager
systemctl show fstrim.service   -p Result -p ExecMainCode -p ExecMainStatus   -p ExecMainStartTimestamp -p ExecMainExitTimestamp
```

Đọc mốc thời gian và dòng riêng cho target cần quan sát. ExecMainStatus=0 không chứng minh toàn bộ ổ của máy đã được trim nếu service có điều kiện skip hoặc --quiet-unsupported.

Không có log có thể do chưa chạy, unit bị skip, journal không giữ đủ lịch sử hoặc bạn đang nhìn sai môi trường. Ghi chưa có bằng chứng, không tự quy thành timer hỏng.

Các lệnh xem và quản lý unit được mô tả trong [systemctl 255](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

## 13. Bật lịch khi phù hợp và tránh tạo tác vụ trùng

### 13.1. Giữ chính sách hiện có nếu đã đáp ứng

Nếu timer đang enabled, active và log chứng minh đúng các target cần bảo trì đã được xử lý theo lịch phù hợp, chưa có lý do tạo thêm cron job hay timer mới.

Nếu Btrfs đang dùng discard=async, vẫn phải xem nhu cầu và chính sách thực tế trước khi thay lịch. Không kết luận timer hiện có vô dụng chỉ từ một tùy chọn mount; cũng không thêm lịch chạy dày để bù cho điều chưa hiểu.

Nếu máy do tổ chức quản lý, lịch có thể được cấu hình tập trung. Ghi kết quả khảo sát và thay đổi trong đúng phạm vi được giao, không ghi đè unit gốc hay lịch của quản trị viên khác.

### 13.2. Nhánh bật timer có điều kiện

Chỉ dùng nhánh này khi:

- Unit tồn tại và nội dung/phạm vi của nó đã được đọc.
- Mọi target mà service sẽ xét đều phù hợp chính sách của máy.
- Không có cơ chế khác đã đáp ứng cùng nhu cầu theo kế hoạch.
- Trạng thái ban đầu đã được ghi để có thể hoàn tác.
- Có thể chấp nhận tác vụ được kích hoạt sớm nếu timer bù kỳ lỡ.

Khi đó:

```bash
sudo systemctl enable --now fstrim.timer
systemctl is-enabled fstrim.timer
systemctl is-active fstrim.timer
systemctl list-timers --all fstrim.timer
```

Enable --now vừa thiết lập hoạt động qua boot theo unit, vừa khởi động timer hiện tại. Nó không có nghĩa “chạy đúng một phép trim ngay bây giờ”, nhưng Persistent/các điều kiện lịch có thể khiến service sớm được gọi.

Nếu unit masked, missing hoặc bị chặn bởi chính sách, không tự unmask, tự tạo service hay sao chép một lệnh từ Internet vào unit mới. Xác định nguyên nhân và gói/cấu hình phù hợp trước.

Sau khi bật, kiểm tra lịch và journal sau một lần thực thi thật. Chưa có lần chạy thì báo “lịch đã hoạt động, chưa có bằng chứng thực thi mới”.

### 13.3. Hoàn tác thay đổi lịch của chính mình

Nếu ban đầu timer **disabled và inactive**, bạn chỉ bật để diễn tập và muốn trả về đúng trạng thái đó:

```bash
sudo systemctl disable --now fstrim.timer
systemctl is-enabled fstrim.timer
systemctl is-active fstrim.timer
```

Đây là nhánh có điều kiện theo bản ghi ban đầu. Nếu timer vốn enabled/active từ trước hoặc trạng thái khác, không dùng lệnh này như bước dọn chung.

Dừng timer không thu hồi discard đã gửi. Nó cũng không bảo đảm service đang được kích hoạt bởi cách khác đã dừng. Đọc trạng thái thay vì giết tác vụ bảo trì chỉ để làm phần hoàn tác có vẻ hoàn tất.

Bài không sửa unit/drop-in nên không cần daemon-reload chỉ vì enable/disable. Nếu có thay nội dung unit trong một nhiệm vụ quản trị khác, quy trình đọc lại và daemon-reload là tác vụ riêng.

## 14. Tùy chọn giới hạn phạm vi và chi phí

Phép thử mặc định của bài dùng cả filesystem mục tiêu theo thông tin vùng trống. Các tùy chọn nâng cao cần mục tiêu cụ thể:

| Tùy chọn | Câu hỏi cần trả lời trước khi dùng |
|---|---|
| --minimum | Có muốn bỏ qua các khoảng trống nhỏ hơn ngưỡng, chấp nhận không xử lý mọi khoảng không? |
| --offset | Bắt đầu tìm vùng trống từ vị trí byte nào trong filesystem? |
| --length | Xét phạm vi bao nhiêu byte sau offset, theo cú pháp phiên bản? |
| --types | Trong chế độ nhiều nguồn, loại filesystem nào được chọn/bỏ? |
| --quiet-unsupported | Có chủ đích bỏ qua thiếu hỗ trợ và đã có cách quan sát riêng không? |

Minimum không là số byte bắt buộc phải trim đạt được. Offset/length mô tả phạm vi tìm block trống trong filesystem, không phải chọn một tên tệp, một vùng file người dùng hay lệnh xóa sector trực tiếp.

Đơn vị cũng cần rõ: MiB và MB khác nhau. Không đưa con số offset từ bố trí phân vùng vào fstrim mà chưa hiểu nó được tính theo lớp nào.

Không có tham số chung bảo đảm giảm tác động trên mọi SSD. Khi cần thay ngưỡng hoặc lịch, đo độ trễ và tải thực rồi ghi lý do. Đừng giảm chất lượng quan sát bằng cách im lỗi trước khi chẩn đoán.

## 15. Fstrim khác với blkdiscard

Fstrim dựa trên filesystem để chọn các block trống. Blkdiscard tác động trực tiếp lên phạm vi sector của block device và mặc định có thể bao phủ toàn thiết bị; dữ liệu trong vùng bị discard có thể mất.

Do đó:

- Không thay mountpoint của fstrim bằng /dev/... rồi dùng blkdiscard khi gặp lỗi.
- Không dùng blkdiscard để “bảo trì mạnh hơn” một filesystem còn dữ liệu.
- Không dùng tùy chọn force để vượt kiểm tra nguồn đang sử dụng.
- Không thử công cụ block-level chỉ để xác nhận ổ hỗ trợ TRIM.

Sự khác biệt và cảnh báo mất dữ liệu được nêu trong [blkdiscard](https://man7.org/linux/man-pages/man8/blkdiscard.8.html).

Một phép fstrim hợp lệ không là lời mời chạy thêm công cụ bỏ toàn bộ sector. Bài không thực hành blkdiscard hoặc secure discard.

TRIM cũng có thể làm việc phục hồi các block đã được filesystem giải phóng khó hơn. Khi đang cần cứu tệp xóa nhầm, không kích hoạt tác vụ trim với suy nghĩ nó sẽ “sửa lại” thư mục.

## 16. Bảo trì SSD còn gồm những việc gì?

Fstrim là một phần của quản trị lưu trữ, không là điểm kiểm tra sức khỏe toàn bộ thiết bị.

Một quy trình vận hành cần theo dõi thêm:

- Dung lượng trống của filesystem và thin pool ở các tầng có liên quan.
- Lỗi I/O, mất kết nối, lỗi controller hoặc cảnh báo firmware.
- Chỉ số sức khỏe thiết bị theo công cụ/giao thức phù hợp.
- Tải ghi, độ trễ và ảnh hưởng của tác vụ bảo trì.
- Backup và phép thử phục hồi dữ liệu.
- Chính sách cập nhật firmware/phần mềm theo môi trường được hỗ trợ.

Không gọi một ổ “khỏe” chỉ vì fstrim trả 0; cũng không gọi nó “hỏng” chỉ vì VM/USB bridge không hỗ trợ discard.

Không cần ghi đầy ổ bằng zero, chạy defrag định kỳ hoặc tạo/xóa các tệp lớn để hỗ trợ bài. Những hành động đó tạo workload khác, có thể tăng ghi hoặc làm đầy storage mà không giải quyết đúng câu hỏi đường discard.

Nếu triệu chứng là SSD chậm, xác định bottleneck và tình trạng nguồn trước. TRIM không sửa thiếu RAM, nghẽn mạng, pool đầy, database chưa tối ưu hoặc lỗi thiết bị.

## 17. Xử lý lỗi theo bằng chứng

| Hiện tượng | Cần phân biệt | Hướng xử lý có phạm vi |
|---|---|---|
| Fstrim báo không phải mountpoint/không tìm thấy | Nhầm thư mục trong filesystem hoặc target đã đổi. | Đọc findmnt --mountpoint và source thật; chưa trim một nguồn khác để lấy kết quả. |
| Operation not permitted | Thiếu quyền/capability, container hoặc chính sách hệ thống. | Xác định môi trường và quyền bảo trì; không cấp đặc quyền rộng cho container chỉ để chạy bài. |
| Operation not supported | Filesystem, mapping, driver hoặc lớp dưới không hỗ trợ/không chuyển tiếp. | Vẽ stack, đọc capability từng lớp và tài liệu nền tảng; chưa bật discard qua mã hóa máy móc. |
| Có DISC-MAX nhưng FITRIM thất bại | Capability ở device khác với hỗ trợ filesystem/trạng thái hiện tại. | Đọc kiểu, mount, lỗi nguyên văn và lớp trung gian. |
| Timer enabled nhưng inactive | Đã thiết lập qua boot nhưng hiện chưa hoạt động, hoặc có điều kiện khác. | Đọc status, lịch và unit trước khi quyết định start. |
| Timer active waiting, service inactive | Có thể oneshot đã hoàn tất hoặc chưa đến kỳ. | Đọc Result, timestamp và journal, không kết luận thất bại chỉ từ inactive. |
| Service không chạy trong container | Điều kiện unit hoặc môi trường không phù hợp. | Quan sát ở host/VM đầy đủ; không xóa Condition chỉ để làm nó chạy. |
| Service success nhưng target không xuất hiện | Nguồn không trong danh sách, chưa mount, bị skip hoặc unsupported bị giấu. | Đọc ExecStart và cơ chế chọn nguồn, đối chiếu log từng target. |
| Fstrim báo nhiều byte nhưng df không tăng | TRIM không xóa thêm tệp hay tăng filesystem. | Đối chiếu mục tiêu; đây có thể là kết quả bình thường. |
| Guest báo thành công nhưng host không giảm sử dụng | Snapshot, backend, cấp phát/đo lường hoặc chính sách pass-through. | Đọc chỉ số đúng tầng và cấu hình nền tảng, không lặp trim liên tục. |
| Lần hai tiếp tục báo số byte lớn | Phạm vi trống có thể được báo lại. | Không cộng dồn như dung lượng mới; đọc ý nghĩa verbose. |
| Tác vụ tạo độ trễ cao | Thiết bị/workload hoặc tầng storage chịu tác động. | Ghi thời điểm, tải và điều chỉnh kế hoạch có số đo; không chạy thêm để thử may mắn. |
| Có I/O error hoặc filesystem chuyển read-only | Có sự cố lưu trữ cần xử lý. | Dừng nhánh bảo trì, bảo toàn dữ liệu và chẩn đoán nguồn. |

Khi chưa xác định được tầng chặn discard, ghi “chưa xác định” với dữ liệu đã đọc. Không thay một câu chưa biết bằng nhận định “SSD không hỗ trợ” nếu mới chỉ có đầu ra từ guest.

## 18. Tình huống để ra quyết định

### 18.1. Máy Ubuntu với ext4 trên SSD trực tiếp

**Dữ kiện:** Filesystem và nguồn đã xác định; capability phù hợp; không có lớp mã hóa chặn; fstrim có mục tiêu thành công; timer tuần đang hoạt động và log có target.

**Hành động hợp lý:** Ghi nhận cơ chế hiện có, tiếp tục theo dõi và giữ lịch đáp ứng workload. Chưa có căn cứ chạy mỗi ngày hoặc thêm cron trùng.

**Giới hạn:** Không kết luận từ một lần chạy rằng mọi bộ nhớ flash đã bị xóa vật lý hoặc tuổi thọ ổ đã được đo.

### 18.2. Root ext4 trên LUKS trong VM

**Dữ kiện:** Ổ virtual bên ngoài báo hỗ trợ discard; mapping mã hóa hiện không chuyển tiếp; fstrim báo unsupported.

**Hành động hợp lý:** Ghi vị trí nghi chặn trong stack và đánh giá chính sách mã hóa/host với người quản trị. Không tự đổi crypttab, mở lại root hoặc bật allow-discards trong bài.

**Giới hạn:** Không kết luận thiết bị vật lý không hỗ trợ; capability đã thấy chỉ là một lớp.

### 18.3. Btrfs có snapshot

**Dữ kiện:** Người dùng xóa tệp lớn nhưng snapshot còn giữ nó; df không thay đổi như mong đợi.

**Hành động hợp lý:** Kiểm tra chính sách snapshot và phân bổ, giải thích tham chiếu vẫn tồn tại. Không dùng fstrim để ép bỏ các extent đang được snapshot dùng.

**Giới hạn:** Xóa snapshot là một thay đổi retention/dữ liệu riêng, không được suy ra từ yêu cầu bảo trì TRIM.

### 18.4. Guest trim thành công trên thin storage

**Dữ kiện:** Fstrim báo phạm vi trống; host vẫn giữ snapshot; dung lượng datastore không giảm ngay.

**Hành động hợp lý:** Đối chiếu snapshot/backend và cách đo ở host, xác định tác vụ thu hồi mà nền tảng hỗ trợ. Giữ kết quả guest thành công là bằng chứng riêng.

**Giới hạn:** Không hứa host phải trả đúng số byte verbose và không thu nhỏ disk guest để “bù”.

### 18.5. USB SSD không chuyển tiếp discard

**Dữ kiện:** Ổ được gọi là SSD nhưng qua bridge hiện tại không có hỗ trợ hữu dụng trong hệ thống.

**Hành động hợp lý:** Đọc tài liệu đúng bridge/driver và môi trường. Có thể kết thúc khảo sát với “chưa hỗ trợ qua đường này”.

**Giới hạn:** Không dùng blkdiscard, tùy chọn force hoặc format để kiểm tra mạnh hơn. Thay bridge/driver là quyết định phần cứng/vận hành riêng.

## 19. Báo cáo thực hành có thể kiểm chứng

```text
Môi trường:
- Phiên bản Ubuntu/kernel/fstrim:
- Máy vật lý, VM hay container:
- Các lớp storage nhìn thấy và giới hạn quan sát host:
- Chính sách discard qua mã hóa/ảo hóa nếu có:

Mục tiêu:
- Mountpoint thật:
- Source, UUID, fstype và mount options:
- Capability discard đã đọc:
- Tải và điều kiện cho phép bảo trì:

Phép thử:
- Dry-run đã thực hiện/chưa thực hiện:
- Fstrim thật đã thực hiện/chưa thực hiện:
- Lệnh chính xác, thời điểm, mã trả về:
- Đường log và thông báo nguyên văn:
- Số byte được báo và cách diễn giải:
- Lỗi/cảnh báo còn lại:

Tự động hóa:
- Nội dung/nguồn unit và drop-in liên quan:
- ExecStart và phạm vi:
- Timer enabled/active, Last/Next:
- Journal của target cần kiểm tra:
- Đã thay trạng thái lịch hay chỉ quan sát:
- Trạng thái cuối so với ban đầu:

Kết luận:
- Lớp bằng chứng đã đạt:
- Điều chưa được chứng minh:
- Bước tiếp có căn cứ hoặc lý do dừng:
```

Cách ghi kết luận phù hợp:

> Target đã được xác định bằng findmnt và cây thiết bị. Fstrim có mục tiêu hoàn tất với mã 0; log ghi lượng discard tiềm năng. Timer/service đã được đọc và lịch hiện tại được ghi nhận. Chưa có số đo thu hồi tại host, không dùng kết quả làm chứng nhận xóa an toàn.

Chỉ ghi đúng những bước đã thực hiện. Nếu chỉ chạy dry-run hoặc nguồn unsupported, báo rõ thay vì dùng ví dụ này để mô tả một kết quả chưa có.

## 20. Bài tập tự kiểm tra

Các tình huống sau độc lập; không phải yêu cầu thay cấu hình trên máy của bạn.

1. Bạn xóa 20 GiB tệp rồi df tăng 20 GiB. Vì sao chưa đủ kết luận SSD đã nhận discard cho toàn bộ vùng đó?
2. Fstrim trả 24 GiB hai lần liên tiếp. Có được báo tổng 48 GiB mới thu hồi không? Giải thích.
3. Lsblk hiển thị ROTA=0 và DISC-MAX khác 0. Hai thông tin đó đã chứng minh FITRIM thật hoạt động và xóa an toàn chưa?
4. /var nằm trên root, không phải mountpoint riêng. Bạn muốn bảo trì filesystem chứa /var. Cần xác định target thật bằng cách nào?
5. Dry-run trả mã 0. Bước nào đã được bỏ qua và vì sao chưa thể báo TRIM thành công?
6. Fstrim báo unsupported trên ext4 bên trong LUKS. Có nên tự thêm allow-discards để hoàn thành bài không? Nêu điều cần đánh giá.
7. Fstrim.timer active waiting nhưng fstrim.service inactive sau một lần chạy. Đây có nhất thiết là lỗi không? Cần đọc bằng chứng gì?
8. Service dùng --quiet-unsupported và trả 0. Có thể kết luận mọi mounted filesystem đều đã trim không?
9. Btrfs còn snapshot của tệp đã xóa. Vì sao fstrim không nhất thiết thu hồi phần dung lượng tương ứng?
10. Guest fstrim thành công nhưng host có snapshot và không giảm cấp phát như dự kiến. Kết quả nào đã có và điều gì chưa được chứng minh?
11. Timer có Persistent=true. Máy tắt qua một kỳ lịch. Khi bật lại có được giả định tác vụ chỉ chờ đến tuần sau không? Nó có chạy một lần cho từng tuần bị lỡ không?
12. Bạn định thay fstrim bằng blkdiscard trên ổ đang có dữ liệu vì cho rằng công cụ block-level mạnh hơn. Phân tích sai lầm.
13. Timer đã enabled/active từ trước; bạn khảo sát xong định disable --now để dọn. Vì sao không đúng phạm vi?
14. TRIM có thể thay fsck, backup hoặc theo dõi lỗi SSD không? Nêu lý do.

## 21. Gợi ý tự đối chiếu

1. Df mô tả không gian trống ở filesystem. Các lớp dưới có thể chưa nhận, không hỗ trợ hoặc không chuyển tiếp discard; cần bằng chứng đường xử lý riêng.
2. Không. Các phạm vi trống có thể được báo lại, không phải bộ đếm byte mới. Con số verbose không đo lượng flash vật lý vừa xóa hoặc host chắc chắn trả.
3. Chưa. ROTA mô tả cách thiết bị được trình bày; capability gợi ý hỗ trợ ở lớp nhìn thấy. Cần phép thử thật và quan sát các lớp liên quan, đồng thời TRIM vẫn không là chứng nhận xóa an toàn.
4. Dùng findmnt --target /var để biết filesystem chứa nó và --mountpoint để phân biệt mount riêng. Nếu TARGET thật là /, xác minh root/source rồi mới chọn / trong kế hoạch bảo trì phù hợp.
5. FITRIM ioctl không được gọi. Dry-run giúp xem cách gọi/phạm vi nhưng không thử sự chấp nhận của filesystem/driver cho thao tác thật.
6. Không tự bật. Cần đánh giá stack, chính sách bảo mật làm lộ mẫu cấp phát, hỗ trợ host và quyền thay cấu hình. Có thể kết thúc bài với giới hạn được ghi rõ.
7. Không nhất thiết. Oneshot có thể hoàn tất rồi inactive trong khi timer chờ lần sau. Đọc Result, timestamp và journal để biết tác vụ có thực thi hay skip/thất bại.
8. Không. Có thể có nguồn không thuộc phạm vi, chưa mount hoặc bị bỏ qua/giấu lỗi thiếu hỗ trợ. Phải đọc ExecStart và log từng target cần bảo trì.
9. Extent còn được snapshot tham chiếu chưa phải vùng trống mà filesystem cho discard. TRIM không thay chính sách giữ snapshot.
10. Có bằng chứng phép gọi guest đã hoàn tất theo điều kiện hiện tại. Chưa chứng minh host trả dung lượng, thiết bị vật lý xóa ngay hoặc số byte thu hồi bằng số verbose.
11. Persistent có thể kích hoạt bù khi timer hoạt động trở lại, còn phụ thuộc độ trễ cấu hình. Không mặc định chờ tuần sau và không replay từng kỳ thành nhiều lần riêng.
12. Blkdiscard bỏ sector trực tiếp và có thể làm mất dữ liệu trong phạm vi, khác fstrim chọn block trống theo filesystem. Nó không là phép bảo trì nâng cấp hay cách chữa unsupported.
13. Bạn sẽ làm thay đổi cơ chế có sẵn của máy. Chỉ hoàn tác đúng thay đổi mình đã tạo dựa trên trạng thái ban đầu; khảo sát không tạo quyền tắt lịch đang vận hành.
14. Không. TRIM thông báo vùng trống; nó không sửa cấu trúc, giữ bản phục hồi hoặc chẩn đoán toàn bộ thiết bị. Cần các quy trình tương ứng cho từng mục tiêu.

## 22. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Phân biệt không gian filesystem đã giải phóng với discard ở lớp dưới.
- Vẽ đường đi của yêu cầu và chỉ ra giới hạn quan sát trong VM/container.
- Đọc capability, mountpoint, source và chính sách hiện tại.
- Phân biệt dry-run với phép FITRIM thật có mục tiêu.
- Diễn giải mã/log/số byte mà không khẳng định thu hồi vật lý hoặc xóa an toàn quá phạm vi.
- Đọc timer/service, nhận diện skip và tránh lịch trùng.
- Giữ hoặc hoàn tác đúng trạng thái lịch theo bản ghi ban đầu.
- Dừng có căn cứ khi nguồn lỗi, không hỗ trợ hoặc cần quyết định chính sách riêng.

Không cần thay cấu hình mã hóa hoặc tạo một kết quả trim lớn để hoàn thành mục tiêu. Kết quả cần đạt là hiểu cơ chế, quan sát đúng lớp và vận hành theo bằng chứng.
