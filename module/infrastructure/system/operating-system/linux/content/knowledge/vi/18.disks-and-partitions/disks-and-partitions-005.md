# Định dạng phân vùng và gán nhãn, UUID

Một phân vùng có thể đã tồn tại trong bảng GPT nhưng chưa có hệ thống tệp để lưu tệp thông thường. Ngược lại, một phân vùng đã chứa ext4 chỉ cần đổi tên hiển thị thì không cần định dạng lại. Muốn thao tác đúng, trước hết phải phân biệt việc tạo hệ thống tệp với việc thay nhãn hoặc định danh của hệ thống tệp đó.

Bài học này dùng ext4 trên Ubuntu làm ví dụ chính. Bạn sẽ đọc trạng thái trước thao tác, hiểu lệnh định dạng, xác minh nhãn và UUID, rồi xem tác động khi các giá trị đó được dùng trong cấu hình. XFS và FAT được dùng để chỉ ra rằng công cụ, giới hạn nhãn và cách biểu diễn định danh không giống nhau giữa mọi hệ thống tệp.

## Mục tiêu và phạm vi

Sau bài học, bạn cần:

- Phân biệt bảng phân vùng, hệ thống tệp, điểm gắn và các lớp ánh xạ.
- Nhận diện đúng đối tượng trước một lệnh tạo hệ thống tệp.
- Tạo ext4 kèm nhãn và UUID mới trong một môi trường lab được phép.
- Đọc, đổi nhãn và hiểu cách đổi UUID ext4 mà không định dạng lại.
- Phân biệt `LABEL`/`UUID` với `PARTLABEL`/`PARTUUID`.
- Phát hiện nhãn hoặc UUID trùng sau clone và chọn cách xử lý có kế hoạch.
- Xác minh kết quả bằng dữ liệu trên đúng thiết bị, không chỉ nhìn tên node hoặc cache.

Phần thực hành bắt buộc chỉ đọc. Nhánh thao tác ghi dùng một phân vùng lab đã được cấp riêng, được xác nhận có thể ghi đè và không còn được sử dụng. Không chạy lệnh định dạng trên ổ hệ thống, ổ chứa dữ liệu chưa có kế hoạch xử lý hoặc một node chỉ được chọn vì điểm gắn đang trống.

Các tên node trong bài là ví dụ. Đặc biệt, `/dev/loop7p1` không phải thiết bị được mặc định dành cho bạn; loop device cũng có thể đang phục vụ ứng dụng hoặc dữ liệu thật. Chỉ dùng nhánh ghi khi đã xác định đúng đối tượng lab và nội dung nền của nó.

## 1. Bốn thao tác dễ bị gọi chung là “định dạng”

| Thao tác | Lớp thay đổi | Ví dụ kết quả |
|---|---|---|
| Tạo/sửa phân vùng | Metadata phân chia thiết bị | Tạo entry GPT với Start/End |
| Tạo hệ thống tệp | Nội dung vùng block được chọn | Tạo superblock, cấu trúc quản lý tệp, journal nếu có |
| Gán/đổi nhãn | Metadata nhận diện của lớp tương ứng | `LABEL=LABDATA` của ext4 |
| Gắn hệ thống tệp | Trạng thái sử dụng trong cây thư mục | Nội dung được dùng tại một điểm gắn |

Một lệnh `mkfs.ext4` không phải cách đổi tên một phân vùng GPT. Một lệnh đổi label ext4 cũng không tự gắn hệ thống tệp, không cấp quyền thư mục và không tạo bảng phân vùng.

Sơ đồ một trường hợp đơn giản:

```text
Đĩa /dev/vdb
  Bảng GPT
    Phân vùng /dev/vdb1
      Hệ thống tệp ext4
        LABEL và UUID của ext4
        Điểm gắn khi được sử dụng
```

Trong cấu hình phức tạp hơn:

```text
Phân vùng
  -> LUKS
    -> Volume được mở
      -> LVM
        -> Logical volume
          -> Hệ thống tệp
```

Đối tượng tạo hệ thống tệp là vùng block được thiết kế để chứa hệ thống tệp. Không áp lệnh lên lớp nền LUKS/LVM/RAID chỉ vì nó có dung lượng bằng với volume phía trên. Phải hiểu chuỗi phụ thuộc của chính máy.

### Tạo mới khác giữ dữ liệu

Tạo một hệ thống tệp mới ghi metadata mới và có thể thực hiện các thao tác khác theo công cụ/mặc định. Với vùng đã có dữ liệu, phải xem đó là thao tác có thể làm mất khả năng truy cập nội dung cũ. Không dùng `mkfs` để sửa một hệ thống tệp chưa gắn được.

Đổi nhãn hoặc UUID bằng công cụ phù hợp không phải tạo mới cấu trúc tệp. Tuy vậy, chúng vẫn là thao tác ghi metadata và có thể làm các tham chiếu trong cấu hình không còn đúng.

Không coi “chỉ đổi UUID” là không có tác động vận hành. Một dịch vụ dùng UUID cũ có thể không tìm thấy đúng volume ở lần khởi động hoặc gắn tiếp theo.

## 2. Nhận diện đối tượng trước khi chọn lệnh

Quan sát toàn cảnh:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,TRAN,MOUNTPOINTS
```

Sau đó xem nhóm nội dung:

```bash
lsblk -o NAME,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
```

Nếu tên cột không được hỗ trợ, xem `lsblk --help` và ghi giới hạn bản cài đặt. `lsblk` dùng thông tin sysfs/udev; quan hệ block không luôn là một-một và đầu ra mặc định có thể thay đổi. [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Một bản ghi chọn mục tiêu cần xác định:

- Máy và phạm vi đang thao tác: host, guest hay môi trường khác.
- Đĩa/volume nền và phân vùng hoặc volume đích.
- Dung lượng, định danh và lý do biết đây là đối tượng lab.
- Các lớp con/phụ thuộc và trạng thái sử dụng.
- Nội dung hiện có, nếu nhận diện được.
- Quyết định về dữ liệu cũ và đường phục hồi tương ứng.

Chỉ một dòng `/dev/sdb1` không đủ làm hồ sơ. Tên node có thể đổi theo thứ tự phát hiện hoặc kết nối. Nhãn, model và dung lượng cũng có thể trùng giữa hai thiết bị.

### Điểm gắn trống chưa chứng minh có thể định dạng

Một node có thể:

- Là swap đang hoạt động.
- Là thành phần của lớp LVM/RAID/mã hóa.
- Được ứng dụng dùng trực tiếp.
- Được gắn trong namespace khác.
- Chứa hệ thống tệp chưa gắn nhưng vẫn có dữ liệu quan trọng.

Có thể quan sát mount và swap hiện tại:

```bash
findmnt --output SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
```

Nếu chọn một nguồn đã biết, dùng cách hỏi rõ nguồn:

```bash
findmnt --source /dev/loop7p1
```

Thay node bằng mục tiêu thực. Không có kết quả ở phạm vi hiện tại chỉ cung cấp bằng chứng giới hạn; nó không thay việc xác minh các lớp và môi trường sử dụng khác. `findmnt` có các cách tra nguồn/điểm gắn riêng, nên ghi đúng câu hỏi đã dùng. [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Nếu đối tượng đang dùng, dừng nhánh tạo mới và lập kế hoạch giải phóng theo vai trò của nó. Không dùng tháo cưỡng bức hoặc vượt kiểm tra của công cụ để hoàn thành một ví dụ học tập.

## 3. Đọc nội dung và định danh trước thay đổi

Với một node đã xác minh, lệnh bổ sung để probe:

```bash
sudo blkid -p /dev/loop7p1
```

Đầu ra minh họa:

```text
/dev/loop7p1: LABEL="OLDLAB" UUID="11111111-2222-4333-8444-555555555555" TYPE="ext4" ...
```

Chế độ `-p` đọc metadata theo cách probe thấp, bỏ qua cache của blkid. Một số cách gọi không đặc quyền có thể trả thông tin cache chưa được xác minh. Giữ cả lỗi và trạng thái trả về khi điều tra nội dung không rõ. [blkid(8)](https://man7.org/linux/man-pages/man8/blkid.8.html).

Không có đầu ra không có nghĩa toàn bộ vùng đích rỗng hoặc chưa từng dùng. Có thể không nhận diện được, không đủ quyền, có signature xung đột hoặc đang chọn sai lớp.

Nếu nhận diện được ext4 và mục tiêu là đọc thông tin:

```bash
sudo tune2fs -l /dev/loop7p1
sudo e2label /dev/loop7p1
```

`tune2fs -l` xem tham số; `e2label` không có đối số nhãn mới chỉ in nhãn hiện tại. Không thêm tùy chọn sửa khi đang thu hồ sơ nền. [tune2fs(8)](https://man7.org/linux/man-pages/man8/tune2fs.8.html), [e2label(8)](https://man7.org/linux/man-pages/man8/e2label.8.html).

Những lệnh dành cho ext không dùng để phân tích tùy ý mọi node. Nếu lớp được nhận diện là XFS, FAT, LUKS hoặc thành phần volume, chọn công cụ và câu hỏi tương ứng.

### Ghi trạng thái trước làm cơ sở đối chiếu

```text
Đối tượng và lớp:
Kích thước:
Bảng/entry phân vùng liên quan:
TYPE hiện tại:
LABEL hiện tại:
UUID hiện tại:
PARTLABEL/PARTUUID, nếu có:
Tình trạng sử dụng đã kiểm tra:
Các tham chiếu cấu hình đã biết:
Kế hoạch đối với dữ liệu cũ:
```

Một bản ghi UUID cũ không phải bản sao dữ liệu. Ghi lại metadata giúp đối chiếu và cập nhật tham chiếu, nhưng không cho phép “hoàn tác định dạng” chỉ bằng cách đặt lại chuỗi UUID cũ.

## 4. Chọn hệ thống tệp và công cụ đúng

Trong bài, ext4 là ví dụ cho volume dữ liệu Linux. Lựa chọn thực tế phải theo hệ điều hành sẽ sử dụng, kiểu công việc, yêu cầu tính năng và khả năng công cụ/kernel ở các môi trường liên quan.

| Hệ thống tệp | Công cụ tạo thường dùng trên Ubuntu | Công cụ nhận diện/nhãn cần chọn đúng họ |
|---|---|---|
| ext4 | `mkfs.ext4` trong e2fsprogs | `e2label`, `tune2fs` |
| XFS | `mkfs.xfs` trong xfsprogs | `xfs_admin` theo chế độ được hỗ trợ |
| FAT | `mkfs.fat` trong dosfstools | `fatlabel` |
| Các loại khác | Công cụ riêng của loại đó | Tra giao diện và giới hạn riêng |

Bảng chỉ ánh xạ công cụ, không phải khuyến nghị chuyển mọi volume sang một loại cụ thể. Không định dạng một EFI System Partition đang dùng chỉ vì muốn thực hành FAT.

Lệnh `mkfs` chung là frontend gọi công cụ hệ thống tệp tương ứng; tài liệu hiện hành ưu tiên công cụ `mkfs.<loại>`. Dùng `mkfs.ext4` làm ý định rõ ràng hơn và tránh phụ thuộc loại mặc định. [mkfs(8)](https://man7.org/linux/man-pages/man8/mkfs.8.html).

### Tính tương thích gồm cả phiên bản tính năng

Một hệ thống tệp ext4 mới tạo có thể dùng các tính năng được mặc định bởi phiên bản e2fsprogs và cấu hình tạo tại máy. Kernel/công cụ cũ trong môi trường cứu hộ hoặc một máy khác phải hỗ trợ các tính năng đó.

Không tự tắt tính năng hoặc chọn một danh sách tùy chọn trên Internet nếu chưa có yêu cầu tương thích cụ thể. Ghi phiên bản công cụ tạo, môi trường sẽ đọc và phương án phục hồi.

Cũng không lấy `SIZE` của phân vùng làm dung lượng dữ liệu khả dụng sau định dạng. Metadata, journal, các vùng dành riêng và cách báo dung lượng của hệ thống tệp góp phần vào khác biệt đó.

## 5. Chuẩn bị một nhánh tạo ext4 trong lab

Để theo dõi ví dụ ghi, giả sử buổi thực hành đã cung cấp một phân vùng lab `512 MiB` trong một máy thử riêng, và người học đã xác nhận:

- Nó được dành riêng cho bài và cho phép tạo hệ thống tệp mới.
- Nội dung cũ, nếu có, đã được quyết định xử lý và không cần giữ trên mục tiêu này.
- Nó không được gắn, không dùng làm swap, không làm lớp nền đang hoạt động và không có tiến trình/quản lý khác đồng thời sử dụng.
- Đường nền của nó được xác định; không phải phân vùng hệ thống hoặc thiết bị ứng dụng khác.
- Bố cục phân vùng đã có sẵn và được phép giữ nguyên.

Ví dụ node được ghi trong hồ sơ là `/dev/loop7p1`, thuộc một ảnh lab do buổi thực hành quản lý. Điều kiện này là giả định để trình bày lệnh, không phải yêu cầu bạn tự chọn bất kỳ loop device đang có.

Nếu bạn chưa được cung cấp và xác minh mục tiêu như vậy, tiếp tục phần chỉ đọc và tình huống cuối bài. Không cần tạo/sửa phân vùng để hoàn thành mục tiêu học tập của bài này.

### Dùng một biến có tên rõ, vẫn phải xác minh giá trị

Trong đúng máy lab:

```bash
lab_target=/dev/loop7p1
printf 'Muc tieu lab: %s\n' "$lab_target"
lsblk -o NAME,TYPE,SIZE,FSTYPE,LABEL,UUID,MOUNTPOINTS "$lab_target"
```

Chỉ đặt giá trị sau khi nhận diện đúng đối tượng. Biến shell không làm thao tác an toàn nếu nội dung biến đã sai. Dấu nháy đôi giúp giữ đối số nguyên vẹn, không thay thế việc xác minh.

Có thể hỏi lớp block có tồn tại:

```bash
test -b "$lab_target"
```

Thành công chỉ nói đây là node block theo phép kiểm tra đó. Nó không chứng minh đúng mục tiêu, không dùng hoặc có thể ghi đè. Không ghép một điều kiện đơn giản này với một lệnh tạo rồi coi toàn bộ quyết định đã được tự động bảo đảm.

Trước một thao tác ghi, đối chiếu lại hồ sơ, cây phụ thuộc, trạng thái mount/swap và hoạt động quản lý liên quan. Nếu có một cảnh báo hoặc đối tượng không đúng dự kiến, dừng nhánh ghi để hiểu nguyên nhân.

## 6. Tạo ext4 kèm nhãn và UUID mới

Với các điều kiện lab đã thỏa mãn, lệnh tạo minh họa:

```bash
sudo mkfs.ext4 -L LABDATA -U random "$lab_target"
```

Ý nghĩa:

- `mkfs.ext4` tạo hệ thống tệp ext4 trên đúng vùng đích.
- `-L LABDATA` đặt nhãn hệ thống tệp là `LABDATA`.
- `-U random` yêu cầu một UUID ngẫu nhiên mới.
- `"$lab_target"` là đối tượng đã được xác minh trong lab.

Không chạy các lệnh tạo lặp lại chỉ để nhìn lại đầu ra. Mỗi lần tạo là một lần ghi cấu trúc mới; muốn xem trạng thái sau tạo, dùng các lệnh đọc.

Tài liệu mke2fs mô tả các tùy chọn `-L` và `-U` cùng việc lấy kích thước theo thiết bị khi không truyền kích thước riêng. Các mặc định còn phụ thuộc cấu hình/phần mềm tại máy. [mke2fs(8)](https://man7.org/linux/man-pages/man8/mke2fs.8.html).

### Lệnh không tự hỏi lại mọi quyết định quan trọng

Không phụ thuộc vào một hộp thoại xác nhận như hàng rào duy nhất. Một số tình huống công cụ sẽ ghi mà không có câu hỏi mà bạn kỳ vọng. Câu hỏi của công cụ, nếu có, là một tín hiệu cần đọc kỹ, không phải nơi bắt đầu xác định thiết bị.

Bài không dùng `-F` hoặc các tùy chọn cưỡng ép. Nếu công cụ từ chối vì đang dùng, có signature bất ngờ hoặc sai loại mục tiêu, xử lý nguyên nhân; không thêm force theo phản xạ.

Cũng không đưa `yes` hoặc một câu trả lời tự động vào lệnh để vượt thông báo. Một quy trình tự động hóa thật phải có quyết định và kiểm tra mục tiêu rõ từ trước, không thay bằng trả lời đồng ý cho mọi tình huống.

### Định dạng không phải xóa an toàn mọi byte

Tạo hệ thống tệp viết metadata và có thể thay đổi các vùng theo cơ chế của công cụ. Một số công cụ còn phát lệnh discard theo mặc định/khả năng thiết bị. Vì thế không hứa dữ liệu cũ còn có thể phục hồi sau format.

Ở chiều ngược lại, format cũng không phải quy trình chứng minh mọi byte cũ đã bị xóa không thể khôi phục. Nếu mục tiêu là tiêu hủy dữ liệu, phải dùng quy trình riêng theo phương tiện và yêu cầu đó.

Trong bài, quyết định cho phép ghi đè phải có trước lệnh. Không dựa vào khả năng “format nhanh chắc chỉ đổi vài byte” để xử lý một vùng còn dữ liệu cần giữ.

### Chế độ xem trước không phải giao diện chung cho mọi mkfs

`mke2fs -n` dùng để trình bày điều nó sẽ làm mà không thực sự tạo hệ thống tệp. XFS lại dùng `mkfs.xfs -N` cho mục đích xem tham số. Không chuyển một cờ giữa các công cụ rồi giả định vẫn là chạy thử. [mke2fs(8)](https://man7.org/linux/man-pages/man8/mke2fs.8.html), [mkfs.xfs(8)](https://man7.org/linux/man-pages/man8/mkfs.xfs.8.html).

Đầu ra xem trước cũng không xác nhận thiết bị không được dùng bởi tầng khác hoặc người dùng đã cho phép xóa dữ liệu. Nó mô phỏng phần tính toán của công cụ trong điều kiện đó, không thay hồ sơ mục tiêu.

Bài không yêu cầu chạy xem trước trên ổ đang dùng. Phần thực hành chỉ đọc chọn các công cụ nhận diện để tránh nhầm một builder với một lệnh chẩn đoán.

## 7. Xác minh sau tạo trước khi dùng định danh mới

Đọc trực tiếp mục tiêu đã định dạng:

```bash
sudo blkid -p "$lab_target"
sudo e2label "$lab_target"
sudo tune2fs -l "$lab_target"
```

Kiểm tra tối thiểu:

| Mục | Kết quả cần đối chiếu |
|---|---|
| Node và phạm vi | Vẫn là đối tượng lab đã chọn |
| Loại nội dung | Được nhận diện là ext4 theo lệnh đọc |
| Nhãn | Đúng `LABDATA`, không bị cắt/biến đổi ngoài dự kiến |
| UUID | Có giá trị mới hợp lệ, đã lưu vào hồ sơ |
| Kích thước/đặc tính | Phù hợp thiết kế và công cụ/môi trường sẽ dùng |
| Bảng phân vùng | Entry/vị trí vẫn là cấu trúc được giữ theo kế hoạch |

Một đầu ra minh họa:

```text
TYPE="ext4"
LABEL="LABDATA"
UUID="d67ad94c-f56b-4d5e-a0e7-89f9b26631e2"
```

UUID là ví dụ. Đừng chép nó làm định danh cho mọi máy lab hoặc tự cho rằng lệnh của bạn phải tạo đúng chuỗi đó.

### Dữ liệu mới trên đĩa và cache nhận diện

Sau thao tác, `lsblk` hoặc liên kết udev có thể chưa phản ánh ngay thông tin mới. Đọc bằng probe trực tiếp giúp đối chiếu; nếu cần, chờ hàng đợi sự kiện hiện tại:

```bash
udevadm settle --timeout=10
```

Lệnh này chờ xử lý sự kiện, không tự chứng minh một sự kiện refresh đã được tạo và không sửa metadata. Nếu thông tin còn khác nhau, xác định nguồn nào đang cache, thời điểm và node thật đang đọc. [udevadm(8)](https://man7.org/linux/man-pages/man8/udevadm.8.html).

Không định dạng thêm lần nữa để “cập nhật lsblk”. Một ảnh chụp chưa mới không phải lý do ghi lại hệ thống tệp.

### Đã tạo không có nghĩa đã gắn hoặc đã cấp quyền

`mkfs.ext4` thành công chưa tạo ra một đường dùng trong cây thư mục theo mong muốn của ứng dụng. Việc gắn, quyền sở hữu thư mục, dung lượng khả dụng và phép thử dữ liệu thuộc các bước tiếp theo.

Trong bài này, đủ để đọc đúng metadata mới và giải thích các bước còn thiếu. Nếu một buổi lab riêng có mount thử, dùng điểm gắn dành riêng và kiểm tra nguồn thực tế sau mount; không dùng một thư mục đang chứa dữ liệu quan trọng làm mục tiêu ngẫu nhiên.

Tạo ext4 trên một phân vùng dữ liệu cũng không cài bootloader hoặc làm máy khởi động được từ đó. Nhãn `ROOT` hay `BOOT` chỉ là chuỗi mô tả nếu chưa có kiến trúc sử dụng tương ứng.

## 8. Gán và đổi nhãn ext4 mà không tạo lại

`LABEL` là tên dễ đọc nằm trong metadata hệ thống tệp. Nó giúp con người nhận biết volume và có thể được dùng làm tham chiếu. Nó không bắt buộc duy nhất và không phải ranh giới bảo mật.

Đọc nhãn:

```bash
sudo e2label "$lab_target"
```

Trong nhánh lab đang không sử dụng, nếu mục tiêu chỉ là đổi `LABDATA` thành `LABARCHIVE`:

```bash
sudo e2label "$lab_target" LABARCHIVE
```

Sau đó đọc lại nhãn và UUID:

```bash
sudo e2label "$lab_target"
sudo blkid -p "$lab_target"
```

Nếu không có tác nhân khác, thao tác đổi nhãn này không có mục đích tạo UUID mới hoặc tạo lại dữ liệu. Xác minh UUID vẫn đúng giá trị đã ghi trước để phát hiện việc thực tế đã khác kế hoạch.

Có thể đặt nhãn ext bằng `tune2fs -L` nữa, nhưng chỉ cần chọn một công cụ cho một lần thay đổi. Không chạy cả hai vì tưởng chúng đặt hai loại label khác nhau. [e2label(8)](https://man7.org/linux/man-pages/man8/e2label.8.html).

### Giới hạn nhãn là số byte, không chỉ số ký tự nhìn thấy

Trường nhãn ext có giới hạn `16 byte`. Dùng tên ASCII ngắn như `LABDATA` giúp tránh mơ hồ về độ dài trong bài. Một chuỗi Unicode có ít ký tự nhìn thấy vẫn có thể dùng nhiều byte hơn.

Nhãn bị cắt có thể tạo trùng với một volume khác hoặc làm tham chiếu không còn đúng như dự tính. Luôn đọc lại kết quả, không chỉ tin rằng đối số được gõ đủ nghĩa là metadata được lưu y hệt.

Quy ước hữu ích cho bài lab:

```text
Tên ngắn, mô tả mục đích, dễ phân biệt.
Không chứa bí mật.
Hạn chế khoảng trắng và ký tự gây khó khi viết cấu hình.
Được ghi vào hồ sơ cùng UUID và lớp thiết bị.
```

Nhãn dễ đọc không thay bước xác minh mục tiêu. Một volume bị clone cũng có thể mang cùng nhãn với bản gốc.

## 9. UUID hệ thống tệp: đọc, tạo mới và thay đổi có lý do

UUID giúp nhận diện đối tượng mà không phụ thuộc trực tiếp vào tên node hiện tại. Với ext4, chuỗi thường có dạng `8-4-4-4-12` chữ số hexadecimal, biểu diễn định danh `128` bit. Tuy vậy, cột `UUID` của mọi hệ thống tệp không nhất thiết có cùng cấu trúc hoặc độ rộng.

UUID không phải mật khẩu, không mã hóa nội dung và không xác nhận danh tính người được phép truy cập. Nó là dữ liệu nhận diện, có thể được sao chép cùng metadata.

### Sinh chuỗi không đồng nghĩa gán cho thiết bị

Lệnh:

```bash
uuidgen --random
```

sinh và in một UUID. Nó không tự ghi giá trị đó vào ext4, bảng GPT hoặc tệp cấu hình. [uuidgen(1)](https://man7.org/linux/man-pages/man1/uuidgen.1.html).

Nếu cần một UUID được biết trước trong một quy trình triển khai, tạo chuỗi và kiểm tra chính sách không trùng, rồi truyền nó cho công cụ đúng lớp. Trong ví dụ cơ bản, `-U random` khi tạo ext4 đã đủ để yêu cầu UUID mới; không cần thêm một bước đổi UUID chỉ để “kích hoạt” nó.

Không tái dùng UUID mẫu trong tài liệu cho nhiều volume. Một quy trình dựng ảnh có chủ đích giữ định danh trong bản mẫu cần có bước phân biệt các bản triển khai theo kiến trúc của nó.

### Khi nào có thể cần đổi UUID?

Ví dụ một bản clone ext4 cần tồn tại đồng thời với bản gốc như hai volume độc lập. Khi đó phải đánh giá các định danh và tham chiếu, rồi quyết định thay trên đúng bản sao đã nhận diện.

Trước khi đổi, ghi UUID cũ, nhãn, node/lớp thật, trạng thái sử dụng và nơi tham chiếu. Trong bài, mọi thao tác đổi UUID được thực hiện offline trên hệ thống tệp lab không dùng; đây là lựa chọn quy trình để giảm phụ thuộc, không phải tuyên bố mọi thay đổi label của mọi filesystem luôn có cùng điều kiện kỹ thuật.

Ví dụ lệnh ghi ext4:

```bash
sudo tune2fs -U random "$lab_target"
```

`-U random` yêu cầu đặt một UUID mới cho hệ thống tệp ext. Đây là thay đổi metadata, không phải chỉ in một giá trị dự kiến. [tune2fs(8)](https://man7.org/linux/man-pages/man8/tune2fs.8.html).

Đọc lại:

```bash
sudo blkid -p "$lab_target"
sudo tune2fs -l "$lab_target"
```

Đối chiếu:

- UUID mới khác UUID cũ theo ý định.
- Label vẫn là giá trị đã chọn.
- TYPE vẫn đúng hệ thống tệp.
- Mục tiêu và các lớp liên quan không bị thay.
- Mọi tham chiếu cần đổi đã được đưa vào kế hoạch.

Nếu đổi UUID chỉ để tạo ảnh chụp trước/sau cho bài, chỉ thực hiện trên đối tượng lab. Không đổi trên root, boot hoặc một volume sản xuất để chứng minh bạn hiểu cú pháp.

### Giá trị cũ không còn tự tìm ra volume mới

Sau đổi, đường `/dev/disk/by-uuid/<uuid-cũ>` có thể không còn chỉ tới volume đó khi dữ liệu nhận diện cập nhật. Tham chiếu `UUID=<uuid-cũ>` sẽ không tự được đổi thành giá trị mới chỉ vì nội dung tệp vẫn nguyên.

Nếu có một volume khác vẫn giữ UUID cũ, tham chiếu cũ còn có thể chọn một đối tượng khác thay vì chỉ báo không tìm thấy. Vì vậy phải xác minh cả danh tính, không chỉ sự tồn tại của một kết quả tra cứu.

Đây là lý do chuẩn bị tham chiếu trước thay đổi quan trọng hơn việc chạy lệnh ngắn. Một chuỗi được ghi thành công chưa hoàn tất công việc quản lý định danh.

## 10. LABEL/UUID khác PARTLABEL/PARTUUID

Giả sử một phân vùng GPT chứa ext4:

```text
Đĩa có GPT:
  Disk GUID: D

Entry phân vùng:
  Type GUID: T
  Unique partition GUID / PARTUUID: P
  PARTLABEL: lab-part

Hệ thống tệp bên trong:
  TYPE: ext4
  UUID: F
  LABEL: LABDATA
```

`D`, `T`, `P`, `F` là ký hiệu giải thích, không phải UUID thật.

| Thay đổi | Lớp được nhắm tới | Điều không tự được đổi |
|---|---|---|
| Tạo lại ext4 trong cùng entry | Metadata hệ thống tệp | Không phải thao tác đổi GUID/tên GPT |
| `e2label` | Label ext | PARTLABEL |
| `tune2fs -U` | UUID ext | PARTUUID |
| Đổi tên/GUID entry bằng công cụ phân vùng | Metadata bảng | LABEL/UUID hệ thống tệp bên trong |
| Đổi tên node do phát hiện lại | Biểu diễn thiết bị trong hệ thống | Không tự tạo UUID mới trên đĩa |

Khi tạo ext4 trên một phân vùng đúng mục tiêu, entry GPT của đĩa nền được giữ theo kế hoạch nhưng dữ liệu trong vùng bị thay. Nếu lỡ tạo hệ thống tệp trên node toàn đĩa thay vì node phân vùng, hậu quả không nằm trong giả định đó; đây là lỗi mục tiêu, không phải cách “định dạng cùng một thứ”.

### Xem hai nhóm trường riêng

```bash
lsblk -o NAME,TYPE,PARTLABEL,PARTUUID
lsblk -o NAME,TYPE,FSTYPE,LABEL,UUID
```

Nếu cùng một đối tượng có cả `PARTUUID` và `UUID`, không cần chúng giống nhau. Chúng nhận diện hai lớp khác nhau.

Trên bảng MBR, Linux cũng có cách biểu diễn `PARTUUID` tương ứng kiểu bảng; thấy trường đó không chứng minh bảng là GPT. Với LUKS, LVM hoặc lớp quản lý khác, còn có các định danh riêng cần giữ theo đúng lớp.

Không đổi mọi chuỗi có tên UUID trong một storage stack khi chỉ cần phân biệt hai bản ext4. Mỗi lớp có quy trình và các tham chiếu riêng.

### Nhãn phân vùng không tự đặt loại nội dung

Một entry tên `EFI` chưa chứng minh là EFI System Partition đúng loại hoặc chứa FAT phù hợp. Một ext4 tên `BACKUP` chưa chứng minh có bản sao dữ liệu.

Khi đọc, xác định trường đang thấy thuộc bảng hay nội dung. Khi thay đổi, chọn đúng công cụ của lớp đó. Đây là cách tránh lệnh “đổi label” chạy thành một thao tác khác do nhầm thuật ngữ.

## 11. Nhãn trùng và UUID trùng sau clone

Clone ở mức block sao chép metadata cùng dữ liệu. Bản sao có thể giữ LABEL, UUID hệ thống tệp và, nếu clone toàn đĩa, cả định danh bảng/entry. Tên node khác không tự làm các định danh trên đĩa trở nên khác nhau.

Ví dụ:

```text
/dev/vdb1  ext4  LABEL=ARCHIVE  UUID=F
/dev/vdc1  ext4  LABEL=ARCHIVE  UUID=F
```

Hai node khác nhau nhưng cùng token `UUID=F`. Nếu chỉ chạy một lệnh tra “cho tôi thiết bị của F”, kết quả không đủ xác minh bản gốc/bản sao theo mục đích.

### Cách phát hiện theo một góc nhìn

Xem bảng có cột rõ:

```bash
lsblk -o NAME,TYPE,FSTYPE,LABEL,UUID,PARTUUID
```

Có thể tra tất cả kết quả của token đã biết, ví dụ chỉ đọc:

```bash
sudo blkid -t LABEL=ARCHIVE -o device
```

Một số chế độ lookup một kết quả hoặc các liên kết udev có thể chỉ trình bày một đường phù hợp. Không dùng một đường `by-uuid` hiện tồn tại để chứng minh không có volume khác cùng UUID.

Kết quả quét cũng có giới hạn theo đối tượng được thấy, cache và quyền. Với các ứng viên đã chọn, probe trực tiếp từng node và gắn với định danh nền để đối chiếu.

### Quy trình phân biệt bản sao độc lập

1. Xác định bản gốc và bản sao bằng dữ liệu ngoài token đang trùng.
2. Xác định hai bản có cần được thấy đồng thời không.
3. Lập kế hoạch thay đổi trên bản được chọn, đảm bảo không dùng.
4. Đổi UUID hệ thống tệp ở đúng lớp nếu kiến trúc cần.
5. Đổi label nếu cần tên phân biệt; đánh giá PARTUUID riêng khi clone toàn đĩa.
6. Cập nhật các tham chiếu thuộc bản được đổi.
7. Đọc lại từng đối tượng và kiểm tra phép tra sử dụng thực tế.

Không dùng UUID đang trùng làm đối số duy nhất để chọn mục tiêu cho chính lệnh đổi UUID. Trong thời điểm nhập nhằng đó, phải chọn bằng node/lớp đã được xác minh theo dữ kiện nền.

### Không phải mọi UUID nhìn lặp đều là bản sao sai

Một số hệ thống tệp nhiều thiết bị hoặc nhiều đường có thể được trình bày dưới nhiều node mà cùng một định danh hệ thống tệp có ý nghĩa thiết kế. Hai dòng trùng nhau cần được phân tích theo quan hệ, không tự động đổi một UUID cho từng dòng.

Bài dùng hai ext4 độc lập sau clone để minh họa vấn đề. Không chuyển quy tắc đó thành script “gặp UUID lặp thì sinh lại” cho mọi storage stack.

Nhãn trùng cũng không tự là lỗi dữ liệu. Nó là rủi ro nhập nhằng nếu người dùng/cấu hình dùng nhãn để chọn mục tiêu. Có thể giải quyết bằng quy ước tên, UUID đúng hoặc các cơ chế nhận diện phù hợp khác theo mục tiêu.

## 12. Các tham chiếu cần xem trước khi đổi

`/etc/fstab` có thể dùng `UUID=`, `LABEL=`, `PARTUUID=` hoặc `PARTLABEL=` tùy trường hợp. Những token này không tự thay nhau; chúng trỏ vào các lớp mà tên thể hiện. [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

Ví dụ chỉ để phân tích, không yêu cầu ghi tệp:

```fstab
UUID=d67ad94c-f56b-4d5e-a0e7-89f9b26631e2 /srv/lab ext4 defaults 0 2
```

Nếu chỉ đổi label ext4 mà UUID giữ nguyên, nguồn token ở dòng này vẫn dùng cùng UUID. Nếu đổi UUID của ext4, dòng còn giá trị cũ cần được đánh giá/cập nhật theo kế hoạch trước lần sử dụng tiếp theo.

Với dòng dùng label:

```fstab
LABEL=LABDATA /srv/lab ext4 defaults 0 2
```

đổi thành `LABARCHIVE` làm token `LABEL=LABDATA` không tự nhận ra tên mới. Nếu một volume khác có nhãn cũ, lỗi còn có thể là chọn nhầm nguồn.

### Không chỉ có fstab

Các tham chiếu có thể nằm trong mount unit, cấu hình ứng dụng, script sao lưu, quy tắc tự động gắn, thiết lập boot, initramfs hoặc công cụ triển khai. Với volume quan trọng, danh sách phải theo kiến trúc thật của máy.

Ví dụ một tham số `root=UUID=...` có ý nghĩa khác với đường mount dữ liệu trong một phiên hiện tại. Đổi UUID của root là thay đổi cần quy trình boot/phục hồi riêng; bài không thực hiện nhánh đó.

Nếu phải cập nhật initramfs, xác định công cụ quản lý tại máy; Ubuntu có thể dùng Dracut hoặc initramfs-tools theo phiên bản/cách cài. Không chạy một lệnh dựng ảnh chung chỉ vì vừa đổi UUID của một phân vùng lab không liên quan boot.

### Kiểm tra cấu hình và trạng thái là hai phần

Có thể xem nội dung fstab:

```bash
cat /etc/fstab
```

Hoặc xem góc nhìn đọc từ cấu hình:

```bash
findmnt --fstab --output SOURCE,TARGET,FSTYPE,OPTIONS
```

Các lệnh này không áp dụng mount. Nếu cần kiểm tra tệp sau một chỉnh sửa được phép ở công việc khác, dùng chế độ verify được bản cài đặt hỗ trợ, đồng thời đọc giới hạn của nó.

Không dùng `mount -a` làm lệnh “chỉ kiểm tra”: nó thực hiện các mount theo cấu hình và có thể chạm nguồn ngoài phạm vi bài. Một cấu hình đọc được chưa chứng minh quyền/thời điểm gắn sẽ đúng; cần xác nhận sử dụng trong kế hoạch riêng.

Trên systemd, sửa fstab có thể cần cập nhật trạng thái manager theo quy trình đó. Đừng biến một ví dụ nhãn/UUID thành yêu cầu thay fstab của máy thật khi bạn chỉ đang đọc bài.

## 13. XFS và FAT: cùng mục tiêu, giao diện khác

Không thực hiện lần lượt các lệnh trong bảng lên cùng một phân vùng. Chúng là các lựa chọn độc lập theo loại hệ thống tệp và mục tiêu đã thiết kế.

| Mục tiêu | ext4 | XFS | FAT |
|---|---|---|---|
| Tạo mới | `mkfs.ext4` | `mkfs.xfs` | `mkfs.fat` |
| Đặt nhãn lúc tạo | `-L NHAN` | `-L NHAN` | `-n NHAN` |
| Xem nhãn của loại phù hợp | `e2label device` | `xfs_admin -l device` | `fatlabel device` |
| Xem định danh kiểu công cụ | `tune2fs -l device` | `xfs_admin -u device` | `fatlabel -i device` |
| Thay metadata | Theo công cụ ext | Theo công cụ XFS và yêu cầu offline | Theo công cụ FAT, phân biệt label với volume ID |

`device` trong bảng là ký hiệu mục tiêu đã xác minh, không phải một đường dẫn để gõ nguyên.

### XFS

Ví dụ ý định tạo XFS với nhãn trên một mục tiêu lab **khác đã được xác minh để tạo mới**:

```bash
sudo mkfs.xfs -L LABXFS "$lab_target"
```

Đây là lệnh ghi tạo XFS, không phải cách đổi ext4 hiện tại sang XFS mà giữ tệp. Nếu `lab_target` đang chứa ext4 từ ví dụ trước, không chạy lệnh này như bước kế tiếp của cùng quy trình.

Với một hệ thống tệp XFS hiện có, `xfs_admin` có chế độ xem và chế độ đổi metadata. Tài liệu yêu cầu không sửa thiết bị đang được gắn bằng các chế độ sửa của công cụ này. Nhãn XFS có giới hạn riêng; dùng nhãn ASCII ngắn, tối đa `12` ký tự cho các ví dụ tương thích. [xfs_admin(8)](https://man7.org/linux/man-pages/man8/xfs_admin.8.html).

Một lệnh xem UUID của XFS không đồng nghĩa đổi UUID. Chú ý chữ hoa/thường của tùy chọn: `-u` là xem, `-U` là nhóm thao tác khác. Đọc tài liệu bản cài đặt thay vì suy ý nghĩa từ một công cụ ext.

XFS có quy tắc riêng khi gặp các bản có UUID trùng. Nếu mục tiêu là đọc một snapshot hay sử dụng một clone lâu dài, cần chọn quy trình phù hợp với mục tiêu ấy. Không dùng một tùy chọn bỏ kiểm tra định danh như cách thay thế mặc định cho quản lý bản sao.

### FAT

Ví dụ ý định tạo FAT32 với nhãn trên mục tiêu lab thích hợp:

```bash
sudo mkfs.fat -F 32 -n LABUSB "$lab_target"
```

`-F 32` ở công cụ FAT chọn biến thể FAT32, không có nghĩa giống `-F` của mke2fs. Dung lượng, sector/cluster và khả năng thiết bị phải phù hợp; không ép FAT32 trên mọi vùng chỉ vì có cờ này. [mkfs.fat(8)](https://man7.org/linux/man-pages/man8/mkfs.fat.8.html).

Lệnh này cũng là lựa chọn tạo mới độc lập, không phải bước chạy sau ext4/XFS. Không dùng nó lên EFI System Partition đang hoạt động để thực hành nhãn.

`fatlabel` phân biệt nhãn với volume ID. Nhãn có giới hạn `11 byte` và dùng chữ hoa ASCII trong ví dụ giúp tương thích; volume ID là giá trị `32` bit hexadecimal, không phải UUID `128` bit của ext4. [fatlabel(8)](https://man7.org/linux/man-pages/man8/fatlabel.8.html).

Vì vậy một FAT volume có thể hiện trong cột `UUID` theo dạng ngắn như:

```text
12AB-34CD
```

Không kết luận định danh đó bị lỗi chỉ vì không có dạng `8-4-4-4-12`. Cách biểu diễn phụ thuộc hệ thống tệp và công cụ nhận diện.

Không truyền trực tiếp một UUID do `uuidgen` sinh vào một tùy chọn chỉ nhận volume ID FAT `32` bit. Cùng được dùng như token nhận diện trong Linux không biến cấu trúc metadata của các hệ thống tệp thành giống nhau.

### Đừng tổng quát cờ lệnh

| Cờ/chuỗi | Tình huống dễ nhầm |
|---|---|
| `-L` | Có thể đặt label ở một công cụ, không phải tùy chọn chung của mọi lệnh |
| `-n` | mke2fs dùng cho không tạo; mkfs.fat dùng để đặt nhãn |
| `-N` | Có thể là xem trước của XFS, ý nghĩa khác chữ thường |
| `-F` | Force ở ext và chọn biến thể ở FAT là hai vai trò khác |
| `-U`/`-u` | Chữ hoa/thường có thể phân biệt thay đổi và xem |

Chọn công cụ theo `TYPE` đã xác minh rồi đọc đúng tài liệu. Một cờ đã an toàn để xem ở công cụ A không bảo đảm vẫn chỉ đọc ở công cụ B.

## 14. Những điều format và định danh không tự giải quyết

### Không sửa quyền truy cập thư mục

Tạo một ext4 mới hoặc đổi label không tự cấp quyền ghi cho mọi tài khoản. Sau khi gắn theo một quy trình khác, quyền thuộc hệ thống tệp và chính sách sử dụng cần được thiết lập cho đúng người/dịch vụ.

Một lỗi “Permission denied” khi ghi vào thư mục không phải lý do định dạng lại. Xác định nguồn mount, quyền và môi trường ứng dụng trước.

Với FAT, cách biểu diễn quyền trong Linux thường liên quan tùy chọn gắn và khả năng hệ thống tệp, khác metadata quyền kiểu Unix của ext4. Không chép cùng một phương án quyền cho mọi loại volume.

### Không thay đổi dung lượng phân vùng

Tạo hệ thống tệp trong một phân vùng giữ kích thước vùng block theo lựa chọn hiện tại; nó không tự mở rộng entry vào khoảng chưa chia phía sau.

Nếu volume logic lớn hơn nhưng hệ thống tệp vẫn nhỏ, cần quy trình resize đúng lớp. Chạy `mkfs` mới không phải cách mở rộng giữ dữ liệu.

Tương tự, `df` báo dung lượng khả dụng không bằng `lsblk SIZE` là chuyện cần hiểu theo lớp, không tự chứng minh mất sector. Các cấu trúc quản lý và chính sách dành riêng có vai trò riêng.

### Không xác nhận phần cứng khỏe

Một lần tạo thành công có thể cho thấy công cụ đã hoàn thành các bước ghi của nó, nhưng không kiểm tra mọi sector hoặc bảo đảm thiết bị ổn định lâu dài.

Nếu trong quá trình tạo có lỗi I/O, dừng lại và giữ đầu ra; không chạy lặp với nhiều hệ thống tệp rồi chọn cái ít lỗi nhất làm “sửa xong”. Chẩn đoán đường lưu trữ và phần cứng theo bằng chứng.

Không chạy kiểm tra ghi toàn ổ chỉ để làm bài nhãn/UUID. Đó là một phạm vi tác động khác.

### Không mã hóa và không xác thực nguồn

Label `CONFIDENTIAL` không bảo vệ nội dung. UUID khó trùng ngẫu nhiên không phải quyền truy cập. Muốn mã hóa hoặc xác thực dữ liệu cần cơ chế riêng.

Không đặt bí mật vào nhãn vì nhãn có thể được hiển thị cho người/công cụ quan sát thiết bị. Dùng nó để mô tả vai trò, không làm nơi lưu thông tin nhạy cảm.

### Không phục hồi bằng cách đặt lại chuỗi cũ

Nếu đã tạo mới và UUID từ `F1` thành `F2`, đặt lại `F1` không tái tạo metadata tệp cũ. Nó chỉ thay định danh của hệ thống tệp hiện tại theo công cụ.

Việc khôi phục từ một bản sao dữ liệu hoặc ảnh nhất quán thuộc kế hoạch phục hồi riêng. Không có lệnh “undo format” chung trong quy trình bài này.

## 15. Xác minh theo ba lớp kết quả

| Lớp | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| Metadata trên đối tượng | TYPE/LABEL/UUID mới là gì? | Probe đúng node, công cụ của hệ thống tệp |
| Nhận diện trong hệ thống | Token/đường liên kết hiện trỏ tới đâu? | Thông tin udev/lsblk và đối chiếu node thật |
| Cách sử dụng | Cấu hình/ứng dụng chọn đúng nguồn không? | Kiểm tra tham chiếu và phép sử dụng trong phạm vi được phép |

Một thay đổi có thể thành công ở lớp một nhưng chưa được phản ánh ở lớp hai ngay. Một cấu hình có thể dùng đúng token nhưng ứng dụng chưa có quyền ở lớp ba. Ghi trạng thái riêng, không gộp thành một nhãn “done”.

### Sau đổi label

Mẫu kết quả mong đợi cho phép đổi ext4 lab:

```text
Trước:
  TYPE=ext4, LABEL=LABDATA, UUID=F1, PARTUUID=P1

Sau đổi label:
  TYPE=ext4, LABEL=LABARCHIVE, UUID=F1, PARTUUID=P1
```

Các ký hiệu là dữ kiện giải thích. Nếu UUID đổi ngoài dự kiến, xem lại câu lệnh, tác nhân và mục tiêu thay vì tiếp tục lấy trạng thái mới làm bình thường.

### Sau đổi UUID

```text
Trước:
  TYPE=ext4, LABEL=LABARCHIVE, UUID=F1, PARTUUID=P1

Sau đổi UUID:
  TYPE=ext4, LABEL=LABARCHIVE, UUID=F2, PARTUUID=P1
```

Phải lưu `F2` thực tế. Đừng suy ra rằng các cấu hình dùng `F1` đã cập nhật hoặc link cũ chắc chắn đã biến mất ở mọi nguồn cache.

Nếu một đối tượng khác còn dùng `F1`, kiểm tra token có thể tiếp tục trả về nó. Đây là lý do chỉ kiểm tra “tìm được UUID” chưa đủ; phải đối chiếu mục tiêu nền và đúng bản.

### Khi kiểm tra việc gắn trong một quy trình khác

Nếu một lab riêng có bước mount thử, sau đó đọc `findmnt` để xác nhận nguồn, điểm gắn và loại thực tế. Một đường thư mục tồn tại chưa chứng minh đã gắn đúng volume vào đó.

Không dùng mount để “chỉ xem label” khi các công cụ đọc metadata đã trả lời được câu hỏi. Gắn hệ thống tệp có tác động riêng tùy loại/trạng thái và nằm ngoài phần chỉ đọc của bài này.

### Ghi giới hạn của xác minh

Probe metadata thành công không thay kiểm tra toàn vẹn hệ thống tệp. Một lần mount thành công không kiểm tra mọi tệp. Một phép đọc thử cũng không chứng minh khả năng ghi hoặc phục hồi theo mục tiêu khác.

Chỉ thêm kiểm tra khi nó trả lời một câu hỏi cần thiết của công việc. Đối với bài nhãn/UUID, không mở rộng thành một lượt kiểm tra toàn storage nếu không có triệu chứng hoặc yêu cầu.

## 16. Hoàn tác đổi nhãn/UUID và phục hồi sau tạo mới

Trước một thay đổi trên hệ thống tệp hiện có, ghi rõ cái gì có thể trả lại bằng metadata và cái gì cần khôi phục dữ liệu.

| Thay đổi | Phương án có thể cần |
|---|---|
| Đổi label | Trả nhãn đã ghi nhận và các tham chiếu tương ứng |
| Đổi UUID | Trả định danh đã ghi nhận nếu đúng thiết kế, xử lý tham chiếu và trạng thái sử dụng |
| Tạo hệ thống tệp mới | Khôi phục từ nguồn dữ liệu/ảnh phù hợp nếu muốn trở lại nội dung trước |
| Đổi cấu hình tự động gắn | Trả cấu hình nguồn quản lý và xác minh trạng thái mới |
| Thay định danh sau clone | Giữ phân biệt bản gốc/bản sao, không tái tạo nhập nhằng đang xử lý |

Không tự trả UUID cũ nếu nó làm hai volume độc lập trùng trở lại. Hoàn tác phải xét mục tiêu vận hành hiện tại, không chỉ sao chép một chuỗi cũ.

Nếu chỉ đổi nhãn trong lab không dùng và muốn trả về `LABDATA`, dùng công cụ nhãn đúng loại và đọc lại. Nếu đã định dạng mới, đổi label/UUID về giá trị trước không trả lại dữ liệu.

Với volume boot/root hoặc storage dùng chung, không áp các lệnh lab để hoàn tác tự phát. Cần quy trình có kênh truy cập, thời điểm dừng dịch vụ và các lớp tham chiếu đầy đủ.

Một hồ sơ hoàn tác tối thiểu cần nêu đối tượng, TYPE, metadata trước, tham chiếu trước, trạng thái sử dụng yêu cầu, câu hỏi xác minh sau và giới hạn phục hồi dữ liệu.

## 17. Xử lý các kết quả không như dự kiến

| Tình huống | Điều cần kiểm tra trước | Điều nên tránh |
|---|---|---|
| Builder báo đang dùng | Mount, swap, holder và môi trường khác | Thêm force hoặc tháo cưỡng bức |
| TYPE không như dự kiến | Đúng node/lớp, lệnh thực tế và nguồn nhận diện | Format lại ngay để làm đầu ra khớp |
| LABEL bị cắt | Giới hạn byte/ký tự và encoding của loại | Giả định nhãn dài đã được giữ đủ |
| UUID hiện giống bản khác | Clone, multi-device/multipath và mục tiêu độc lập | Sinh UUID tự động cho mọi dòng lặp |
| lsblk chưa hiện giá trị mới | Độ mới udev/cache, probe đúng node | Chạy mkfs thêm lần nữa |
| Không có đầu ra blkid | Quyền, khả năng nhận diện, xung đột, trạng thái lỗi | Gọi vùng là trống và cho phép xóa |
| Tham chiếu cũ vẫn tìm được thiết bị | Có bản khác giữ token không | Coi một kết quả lookup là đúng bản |
| Sau đổi nhãn ứng dụng không tìm thấy | Ứng dụng dùng LABEL hay token nào | Định dạng lại vì nghĩ nhãn lỗi dữ liệu |
| Sau đổi UUID boot/mount lỗi | Tham chiếu cấu hình và thời điểm áp dụng | Đặt UUID ngẫu nhiên thêm lần nữa |
| Lệnh tạo có lỗi I/O | Đường thiết bị và log chính xác | Đổi hệ thống tệp để che lỗi |

Khi gặp một lỗi, lưu câu lệnh, mục tiêu, thời điểm và đầu ra liên quan. Đừng chỉ ghi “format không được”. Cần biết lỗi xảy ra trước khi ghi, trong khi tạo metadata hay ở bước nhận diện sau đó.

Một lệnh kết thúc lỗi không đảm bảo mục tiêu chưa bị thay đổi phần nào. Nếu builder đã bắt đầu ghi rồi gặp lỗi, giữ trạng thái và đánh giá trước khi tiếp tục. Không coi lỗi là một giao dịch tự khôi phục toàn bộ nội dung ban đầu.

## 18. Thực hành chỉ đọc: lập kế hoạch định dạng hoặc đổi định danh

Bài thực hành này không tạo hệ thống tệp và không đổi metadata. Dùng một đối tượng được phép quan sát hoặc bộ dữ liệu mẫu cuối bài.

### Bước 1: lập sơ đồ lớp

Từ `lsblk` và các nguồn phù hợp, vẽ chuỗi của đối tượng:

```text
Đĩa/volume nền
  -> Phân vùng, nếu có
    -> Lớp ánh xạ, nếu có
      -> Hệ thống tệp được chọn để khảo sát
```

Ghi rõ bạn có nhìn đủ phạm vi không. Nếu đang trong container hoặc chỉ có một tập node giới hạn, nêu giới hạn và không suy rằng host không sử dụng mục tiêu.

### Bước 2: ghi định danh từng lớp

Thu bảng kiểu:

| Đối tượng | Vai trò | TYPE | LABEL | UUID | PARTLABEL | PARTUUID |
|---|---|---|---|---|---|---|
| Đối tượng thực tế của bạn | Ghi theo sơ đồ | Giá trị thật | Giá trị thật | Giá trị thật | Nếu có | Nếu có |

Trường không có phải được ghi “không được cung cấp/không áp dụng” theo bối cảnh, không tự tạo giá trị mới.

Nếu đủ quyền và đã chọn đúng node, dùng probe trực tiếp để đối chiếu. Không chạy các công cụ sửa của họ filesystem chưa xác định.

### Bước 3: xác định mục tiêu bằng một câu

Chọn một mục tiêu giả định rõ:

- Tạo ext4 mới trên phân vùng lab được phép ghi đè.
- Chỉ đổi label của ext4 hiện có.
- Đổi UUID của một bản clone ext4 để dùng độc lập.
- Chỉ đọc metadata, chưa có lý do thay đổi.

Không chọn “làm cho đĩa dùng được” vì mục tiêu đó quá rộng để quyết định lệnh. Nếu chưa có thông tin về dữ liệu và trạng thái sử dụng, chọn thu thêm thông tin.

### Bước 4: viết lệnh dự kiến mà không chạy

Dựa trên mục tiêu, ghi tên công cụ và đối số dự kiến trong kế hoạch. Phân loại mỗi lệnh là đọc hoặc ghi, nêu tác động lên lớp nào.

Ví dụ một kế hoạch chỉ đổi label phải giải thích vì sao không cần chạy builder. Một kế hoạch tạo mới phải nói rõ dữ liệu cũ đã được xử lý bằng quyết định nào và cách nhận diện mục tiêu ngay trước thao tác.

Nếu mục tiêu là clone, không dùng token đang trùng làm cách chọn duy nhất cho lệnh ghi.

### Bước 5: đánh giá tham chiếu và kiểm tra sau

Đọc các cấu hình đã biết liên quan trong phạm vi được phép. Ghi chúng dùng `LABEL`, `UUID`, `PARTLABEL`, `PARTUUID` hay đường node. Không sửa các nguồn đó trong bài chỉ đọc.

Mẫu sản phẩm:

```text
Đối tượng và chuỗi lớp:
Lý do xác định đúng mục tiêu:
Trạng thái sử dụng đã biết:
Metadata hiện tại:
Mục tiêu giả định:
Công cụ/câu lệnh dự kiến, chưa chạy:
Metadata nào sẽ đổi:
Metadata nào cần giữ:
Nội dung dữ liệu bị ảnh hưởng thế nào:
Tham chiếu cần đánh giá:
Cách đọc lại trực tiếp:
Cách xác nhận ứng dụng chọn đúng nguồn:
Phương án trả metadata hoặc phục hồi dữ liệu:
Điều còn thiếu trước khi thực hiện:
```

Bài hoàn thành khi người khác hiểu bạn sẽ chọn lệnh nào và vì sao, biết phần nào đang thiếu và có thể kiểm tra kết quả. Không cần định dạng một thiết bị thật để chứng minh khả năng phân biệt các lớp.

## 19. Tình huống tự đối chiếu: chỉ cần đổi nhãn

Đây là ca giả định độc lập. Một máy Ubuntu lab có phân vùng GPT đã được xác minh, không dùng ở bất kỳ lớp nào trong thời gian thay đổi. Dữ liệu ext4 bên trong phải được giữ. Metadata ban đầu:

```text
Node hiện tại: /dev/vdb1
TYPE: ext4
LABEL: LABDATA
UUID: 11111111-2222-4333-8444-555555555555
PARTLABEL: lab-part
PARTUUID: aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee
```

Mục tiêu là đổi tên dễ đọc của hệ thống tệp thành `LABARCHIVE`. Cấu hình sử dụng đã được cung cấp đầy đủ cho ca: chỉ một dòng nguồn dùng UUID ext4 ban đầu; không có tham chiếu theo LABEL và không có tác nhân đổi khác.

```fstab
UUID=11111111-2222-4333-8444-555555555555 /srv/lab ext4 defaults 0 2
```

### Câu hỏi

1. Có cần chạy `mkfs.ext4` để đổi tên không?
2. Công cụ nào phù hợp với mục tiêu?
3. Sau đổi nhãn đúng kế hoạch, UUID và PARTUUID kỳ vọng thế nào?
4. PARTLABEL có tự đổi thành `LABARCHIVE` không?
5. Với đúng các dữ kiện đề, token nguồn của dòng fstab có cần đổi chỉ vì label thay không?
6. Đọc lại những trường nào để xác nhận?
7. Nếu ai đó đã chạy builder và tạo hệ thống tệp mới, đặt lại label cũ có phục hồi tệp trước đó không?

### Tự đối chiếu

Không cần và không nên tạo lại filesystem cho mục tiêu này. `e2label` trên đúng ext4 là công cụ phù hợp; `tune2fs -L` là một lựa chọn cùng lớp, nhưng không cần dùng cả hai.

Kết quả metadata kỳ vọng:

```text
TYPE: ext4
LABEL: LABARCHIVE
UUID: 11111111-2222-4333-8444-555555555555
PARTLABEL: lab-part
PARTUUID: aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee
```

PARTLABEL thuộc bảng GPT nên không tự đổi. Token nguồn fstab trong đề dùng UUID vẫn giữ nguyên; nhận định này chỉ dựa trên giả định đã cung cấp đầy đủ các tham chiếu. Trong ca thật vẫn phải tìm các nguồn sử dụng khác.

Đọc lại label, UUID, TYPE và đối chiếu định danh phân vùng/mục tiêu. Nếu builder đã tạo mới, trả label cũ không phục hồi cấu trúc tệp đã bị thay; cần đánh giá phục hồi dữ liệu theo kế hoạch riêng.

## 20. Tình huống tự đối chiếu: bản clone cần dùng độc lập

Ca này độc lập với ca đổi nhãn. Hai phân vùng ext4 là hai bản dữ liệu độc lập sau clone. Đề xác nhận chúng không phải các đường multipath hoặc thành phần của cùng một filesystem nhiều thiết bị.

```text
Bản gốc:
  Node hiện tại: /dev/vdb1
  LABEL: ARCHIVE
  UUID: 22222222-3333-4444-8555-666666666666

Bản sao:
  Node hiện tại: /dev/vdc1
  LABEL: ARCHIVE
  UUID: 22222222-3333-4444-8555-666666666666
```

Nhóm đã phân biệt gốc/sao bằng dữ liệu nền của hai ổ ảo và bản ghi tác vụ clone, không dùng LABEL/UUID đang trùng. Mục tiêu là giữ dữ liệu, dùng bản sao riêng tại `/srv/archive-copy` và giữ bản gốc như cũ.

Cả hai hệ thống tệp đã được xác nhận offline trong đợt thay đổi. Phạm vi ca chỉ clone phân vùng vào hai entry GPT khác nhau, nên PARTUUID đã được xác nhận khác nhau. Không có tham chiếu khác ngoài dòng cho bản gốc đang dùng UUID cũ và kế hoạch tạo tham chiếu mới cho bản sao.

### Câu hỏi

1. Vì sao node khác nhau chưa giải quyết được việc dùng `UUID=`?
2. Có nên chạy lệnh đổi bằng token `UUID=22222222-3333-4444-8555-666666666666` làm cách chọn duy nhất không?
3. Cần thay định danh ở đối tượng nào theo mục tiêu?
4. Có cần định dạng lại bản sao để nó có UUID khác không?
5. Label có thể được đổi riêng thế nào để dễ phân biệt?
6. Sau đổi, token cũ vẫn tra ra một volume có chứng minh bản sao còn giữ UUID cũ không?
7. Trong ca này có cần đổi PARTUUID vì đã đổi UUID ext4 không?
8. Cần xác minh những gì trước khi dùng bản sao theo tham chiếu mới?

### Tự đối chiếu

Hai node chỉ là hai đường hiện tại; token UUID vẫn giống nhau. Không dùng chính token đang trùng làm bộ chọn duy nhất cho lệnh ghi. Chọn bản sao bằng node/lớp đã được xác minh qua dữ liệu nền.

Theo mục tiêu, thay UUID ext4 của bản sao bằng công cụ phù hợp, giữ nguyên bản gốc. Không cần tạo lại filesystem để đổi UUID; tạo lại sẽ đi ngược yêu cầu giữ dữ liệu. Có thể đổi label bản sao thành tên ngắn khác như `ARCHIVE_COPY` bằng công cụ nhãn ext4.

Token cũ còn tra ra bản gốc là phù hợp với thiết kế; không từ một kết quả lookup đó suy ra bản sao chưa đổi. Phải probe từng đối tượng đúng danh tính.

Trong dữ kiện ca này, PARTUUID đã khác nhau và không thuộc thay đổi cần làm; đổi UUID ext4 không kéo theo việc phải đổi GUID entry. Nếu clone toàn đĩa ở một tình huống khác, cần đánh giá các định danh bảng riêng.

Trước sử dụng, ghi UUID mới thực tế của bản sao, đọc LABEL/TYPE, xác nhận gốc giữ metadata cũ, chuẩn bị tham chiếu cho bản sao và kiểm tra nguồn thực tế khi nó được dùng theo quy trình được phép.

## 21. Tình huống tự đối chiếu: cùng một cột UUID, hai định dạng

Ca độc lập gồm hai thiết bị đã xác định:

```text
A: TYPE=ext4, UUID=33333333-4444-4555-8666-777777777777
B: TYPE=vfat, UUID=12AB-34CD
```

Người mới cho rằng B “thiếu phần UUID”, muốn lấy một chuỗi từ `uuidgen` rồi dùng công cụ ext để sửa B. Đồng thời, người đó muốn dùng `mkfs.fat -n` như một chế độ chạy thử vì nhớ `mke2fs -n` không tạo hệ thống tệp.

### Câu hỏi

1. Chuỗi UUID ngắn của B có tự là bằng chứng lỗi không?
2. Tại sao không dùng công cụ ext để sửa metadata FAT?
3. `uuidgen` có tự đổi định danh của B không?
4. Cờ `-n` có ý nghĩa chung cho cả hai builder không?
5. Nên làm gì trước khi đề xuất thay đổi B?

### Tự đối chiếu

Định danh do libblkid trình bày phụ thuộc kiểu hệ thống tệp. FAT dùng volume ID `32` bit trong ngữ cảnh đã nêu nên dạng ngắn không tự là lỗi. Công cụ ext không phải công cụ metadata FAT.

`uuidgen` chỉ in một chuỗi mới, không gán vào B. Chuỗi `128` bit ấy cũng không tự phù hợp với một tùy chọn nhận ID FAT `32` bit.

`-n` của mke2fs và `-n` của mkfs.fat khác nghĩa; ở mkfs.fat nó dùng đặt volume name. Cần đọc đúng tài liệu, hiểu mục tiêu thay đổi và xác định có triệu chứng thật nào cần sửa. Nếu thiết bị đang hoạt động theo yêu cầu, không có lý do đổi chỉ để dạng UUID giống ext4.

## 22. Bảng nhớ nhanh trước một thao tác ghi

| Câu hỏi | Kết luận cần có |
|---|---|
| Tôi đang thay lớp nào? | Phân vùng, filesystem, label, UUID hay trạng thái mount |
| Mục tiêu đã được xác minh bằng gì? | Nhiều dữ kiện phù hợp, đúng máy, đúng node/lớp |
| Có cần giữ dữ liệu không? | Quyết định có trước builder; đổi nhãn không cần tạo lại |
| Đang có ai dùng vùng này? | Xem mount, swap, holder và phạm vi ngoài phiên hiện tại |
| Công cụ có đúng TYPE không? | Không dùng họ ext cho XFS/FAT hoặc lớp mã hóa |
| Label có hợp lệ và phân biệt được không? | Giới hạn byte/ký tự, đọc lại giá trị được lưu |
| UUID này thuộc lớp nào? | Không nhầm với PARTUUID hoặc định danh LUKS/LVM |
| Có clone/định danh trùng không? | Phân biệt đúng bản trước khi chọn lệnh ghi |
| Tham chiếu nào sẽ bị ảnh hưởng? | Fstab, unit, script, ứng dụng hoặc boot theo kiến trúc |
| Xác minh bằng nguồn nào? | Probe trực tiếp rồi đối chiếu nhận diện và sử dụng |
| Hoàn tác là trả metadata hay dữ liệu? | Kế hoạch phù hợp, không hứa undo format bằng UUID cũ |

Định dạng, nhãn và UUID trở nên dễ quản lý khi mỗi thao tác có mục tiêu rõ ở đúng lớp. Một quy trình hoàn chỉnh không dừng ở lệnh thành công: nó còn xác nhận metadata đã lưu, tham chiếu chọn đúng đối tượng và phạm vi dữ liệu được xử lý theo kế hoạch.
